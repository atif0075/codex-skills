---
name: transactional-email
description: Sends transactional email (password resets, receipts, verification codes, alerts) from an app through Resend, Amazon SES v2 or Postmark - outbox-driven sending after commit, idempotency, React Email or MJML templates with plain-text parts, bounce and complaint webhooks feeding a suppression list, and SPF, DKIM and DMARC alignment that meets Gmail, Yahoo and Outlook sender rules. Use when adding email to a backend, emails land in spam, SES is stuck in sandbox, users get duplicate emails, or DNS records for a sending domain need checking.
license: MIT
---

# Transactional email

Done well means: an email is sent exactly once per business event and only after the
transaction that caused it commits, it renders in major clients with a text alternative,
bounces and complaints suppress future sends automatically, and the sending domain passes
SPF or DKIM with DMARC alignment so it reaches the inbox.

## Before changing anything

1. Read `AGENTS.md`, existing mail code (`rg -n "nodemailer|resend|SESv2|postmark|send_mail|ActionMailer" -S`),
   the job queue in use, and where secrets live.
2. Ask which provider and which sending domain are approved. Never send real email from
   a dev environment or to real customers during testing; use a local catcher.
3. Any step that sends to real recipients, changes production DNS, or requests SES
   production access is outward-facing: get explicit confirmation first.

## Provider choice

| Need | Default |
|---|---|
| Small team, fast setup, React templates | Resend |
| High volume, already on AWS, lowest cost | Amazon SES v2 (more setup: sandbox exit, configuration sets, SNS/EventBridge events) |
| Strict separation of transactional and broadcast mail, strong deliverability tooling | Postmark (message streams) |
| Portability across providers | Wrap the provider in one `sendEmail(message)` interface; keep templates provider-independent |

Keep marketing and transactional mail on separate streams or subdomains
(`notify.example.com` vs `news.example.com`) so a campaign's complaints cannot sink
password-reset delivery.

## Architecture

```
request -> DB transaction: write business row + email_outbox row (idempotency_key UNIQUE)
        -> commit
worker  -> claim outbox rows -> render template -> provider API (idempotency key) -> mark sent
webhook -> bounce / complaint / delivery events -> suppression list + metrics
```

- Never call the provider inside the request's database transaction: a rollback after a
  successful send emails the user about something that did not happen, and a slow
  provider holds the transaction open.
- The idempotency key derives from the business event (`password-reset:<token-id>`,
  `receipt:<order-id>`), so retries and duplicate jobs collapse to one email.
- Check the suppression list before sending; skip and record, do not error.

## Sending code

Resend:

```ts
import { Resend } from "resend";
const resend = new Resend(process.env.RESEND_API_KEY);

const { data, error } = await resend.emails.send(
  {
    from: "Acme <receipts@notify.acme.com>",
    to: [user.email],
    subject: `Receipt for order ${order.number}`,
    html,
    text,
    tags: [{ name: "category", value: "receipt" }],
  },
  { idempotencyKey: `receipt:${order.id}` },
);
if (error) throw new EmailSendError(error.name, error.message); // let the job retry
```

The idempotency option maps to Resend's `Idempotency-Key` header; on an SDK version
without it, call the REST API with that header or rely on the outbox alone.

Amazon SES v2:

```ts
import { SESv2Client, SendEmailCommand } from "@aws-sdk/client-sesv2";
const ses = new SESv2Client({});

await ses.send(new SendEmailCommand({
  FromEmailAddress: "Acme <receipts@notify.acme.com>",
  Destination: { ToAddresses: [user.email] },
  Content: { Simple: {
    Subject: { Data: subject, Charset: "UTF-8" },
    Body: { Html: { Data: html, Charset: "UTF-8" }, Text: { Data: text, Charset: "UTF-8" } },
  } },
  ConfigurationSetName: "transactional",   // routes bounce/complaint events
}));
```

Postmark: `client.sendEmail({ From, To, Subject, HtmlBody, TextBody, MessageStream: "outbound", Tag: "receipt" })`;
use a separate broadcast stream for anything non-transactional.

Retry policy: retry on network errors, 429 and 5xx with exponential backoff and jitter;
do not retry 4xx validation errors (bad address, unverified sender). SES has no
idempotency key, so the outbox row's `sent_at` plus the claim lock is what prevents
duplicates there.

SES starts in sandbox (verified recipients only, low daily quota). Requesting production
access is a manual console or support request that the account owner submits.

## Templates

- Build with React Email (`@react-email/components`, `render()` to HTML and
  `render(..., { plainText: true })` for text) or MJML. Both produce table-based HTML that
  survives Outlook.
- Always send a text part. Keep the HTML under ~100 KB; Gmail clips larger messages.
- Escape user-provided values; templates are an HTML injection surface.
- Absolute HTTPS URLs for links and images; no JavaScript, forms or external CSS.
- Put the action and any code near the top; preview text (the first visible line) shows
  in the inbox list.
- Links with tokens (reset, magic link) are single-use and short-lived (15-60 minutes),
  and the email should say so.

## Authentication and DNS

| Record | Where | Purpose |
|---|---|---|
| SPF `TXT v=spf1 include:<provider> -all` | Return-path / MAIL FROM domain (often a provider subdomain) | Authorizes sending IPs |
| DKIM (CNAME or TXT from the provider) | `<selector>._domainkey.notify.acme.com` | Signs messages with your domain |
| DMARC `TXT v=DMARC1; p=none; rua=mailto:...` | `_dmarc.acme.com` (covers subdomains unless `sp=` overrides) | Requires SPF or DKIM aligned with the visible From domain |
| Custom MAIL FROM / return path | Provider setting plus MX and SPF | Makes SPF align with your domain |

Mailbox-provider sender rules (Gmail and Yahoo since 2024, Outlook.com since 2025) for
bulk senders: SPF and DKIM pass, DMARC published (at least `p=none`) with From alignment,
one-click unsubscribe on marketing mail, and spam complaint rate kept under 0.3%
(aim for under 0.1%) in Google Postmaster Tools. Transactional mail is not exempt from
authentication.

Check records with the bundled linter (it needs network for `--domain`; offline, paste the
record text):

```bash
python3 scripts/check_email_dns.py --domain acme.com
python3 scripts/check_email_dns.py --spf "v=spf1 include:amazonses.com -all" \
  --dmarc "v=DMARC1; p=none; rua=mailto:dmarc@acme.com"
```

It flags multiple SPF records, more than 10 top-level lookups, `+all`, missing DMARC
policy or reporting address, and exits 1 on errors. Move DMARC from `p=none` to
`quarantine` then `reject` only after aggregate reports show all legitimate senders pass.
DNS edits are production changes: propose the exact records and let the user apply them.

## Bounces, complaints and suppression

- Subscribe to provider events: Resend webhooks (signed; verify the signature), SES
  configuration-set event destinations (SNS or EventBridge), Postmark bounce and spam
  complaint webhooks.
- Hard bounce or complaint: add the address to your suppression table and stop sending.
  Soft bounce: retry per provider behaviour; suppress after repeated failures.
- Verify webhook signatures and make handlers idempotent (events can repeat).
- Track delivery, bounce and complaint rates per category; alert when bounces exceed ~2%
  or complaints exceed 0.1%.

## Local development and tests

- Run Mailpit (`docker run -p 1025:1025 -p 8025:8025 axllent/mailpit`) and point SMTP
  there, or use the provider's test addresses (Resend `delivered@resend.dev`, SES mailbox
  simulator `success@simulator.amazonses.com`).
- Unit-test rendering: snapshot the text part, assert links are absolute and the token is present.
- Integration-test the outbox: two identical events produce one outbox row and one send.

## Checklist

- [ ] Outbox row written in the same transaction; worker sends after commit
- [ ] Idempotency key per business event; suppression checked before send
- [ ] HTML plus text, escaped variables, absolute links, size under 100 KB
- [ ] SPF, DKIM, DMARC aligned on the sending subdomain; linter clean
- [ ] Bounce and complaint webhooks verified and wired to suppression
- [ ] No real sends from dev or CI; production sends and DNS changes confirmed by the user

## Gotchas

- `noreply@` addresses irritate users and hide replies about problems; use a monitored
  reply-to for receipts and support-related mail.
- Changing the From domain resets reputation; warm up gradually.
- Link-tracking redirects on a shared provider domain can trip spam filters; use a custom
  tracking domain or turn tracking off for security emails.
- Logging full email bodies stores reset tokens and personal data in logs.
