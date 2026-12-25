---
name: merchant-of-record-payments
description: Integrates Paddle Billing or Lemon Squeezy as merchant of record for software and digital products - overlay or hosted checkout, passing your user ID through custom data, HMAC webhook verification, subscription state sync, customer portal links and sandbox testing. Use when selling SaaS or downloads internationally without handling sales tax or VAT yourself, choosing between Paddle, Lemon Squeezy and Stripe, wiring Paddle.js or Lemon.js checkout, or debugging Paddle-Signature or X-Signature webhook failures.
license: MIT
---

# Merchant of record payments (Paddle, Lemon Squeezy)

Done well means: the buyer pays the merchant of record (MoR), which handles tax and invoicing;
your app learns about every purchase and subscription change only from verified webhooks; each
event maps back to your user through custom data you set at checkout; and the flow has been run
end to end in the provider's sandbox or test mode.

Whether an MoR removes the user's own tax obligations depends on their jurisdiction and
contracts. Say that an accountant should confirm it; do not promise "no tax work".

## Decide first

| Situation | Choice |
|---|---|
| Selling software or digital goods worldwide, small team, no tax ops | MoR (Paddle or Lemon Squeezy) |
| Physical goods, marketplaces, or custom payment flows | Not an MoR; use `$stripe-payments` or `$stripe-connect` |
| Need the lowest fees and already handle tax (or use Stripe Tax) | Stripe directly, `$stripe-billing` |
| Mature B2B SaaS, invoicing, many currencies and localised prices | Paddle Billing |
| Indie product, downloads, licence keys, quick storefront | Lemon Squeezy |

Paddle Classic and Paddle Billing are different APIs. Check which one the account uses (Billing
uses IDs like `pri_...`, `sub_...`, `txn_...`); this skill targets Billing.

## Before writing code

1. Read `AGENTS.md`; find existing payment code, the user model and any `plan` fields.
2. Confirm which environment the keys belong to: Paddle sandbox (`sandbox-api.paddle.com`,
   client tokens starting `test_`) versus live (`api.paddle.com`); Lemon Squeezy test mode
   versus live store.
3. Store API keys and webhook secrets in env vars. Client-side tokens (Paddle client token)
   are public by design; API keys never reach the browser.
4. Live refunds, cancellations and price changes need explicit user confirmation.

Installing SDKs and calling provider APIs need network access; in a Codex sandbox, ask for
approval or stub the HTTP layer for tests.

## Workflow

- [ ] Create products and prices in the provider dashboard; put their IDs in config
- [ ] Checkout opens with your user ID in custom data and the customer email prefilled
- [ ] Webhook endpoint verifies the signature on the raw body, then dedupes by event ID
- [ ] Handler upserts a local subscription or order row keyed by the provider's ID
- [ ] Access checks read the local row
- [ ] Customer portal or update-payment link exposed in the app
- [ ] Sandbox run: purchase, renewal or simulated event, cancel, refund

## Paddle Billing

Checkout with Paddle.js:

```html
<script src="https://cdn.paddle.com/paddle/v2/paddle.js"></script>
<script>
  Paddle.Environment.set("sandbox");              // remove for live
  Paddle.Initialize({ token: "test_xxx" });       // client-side token
  function buy() {
    Paddle.Checkout.open({
      items: [{ priceId: "pri_01h...", quantity: 1 }],
      customer: { email: currentUser.email },
      customData: { userId: currentUser.id },      // returned on transaction and subscription
    });
  }
</script>
```

Webhook verification: header `Paddle-Signature: ts=1700000000;h1=<hex>`. The signed payload is
`ts + ":" + rawBody`, HMAC-SHA256 with the notification destination's secret key.

```ts
import { Paddle, Environment, EventName } from "@paddle/paddle-node-sdk";
const paddle = new Paddle(process.env.PADDLE_API_KEY!, { environment: Environment.sandbox });

app.post("/webhooks/paddle", express.raw({ type: "application/json" }), async (req, res) => {
  const signature = req.header("paddle-signature") ?? "";
  let event;
  try {
    event = await paddle.webhooks.unmarshal(req.body.toString(), process.env.PADDLE_WEBHOOK_SECRET!, signature);
  } catch {
    return res.sendStatus(400);
  }
  if (await seen(event.eventId)) return res.sendStatus(200);
  switch (event.eventType) {
    case EventName.SubscriptionCreated:
    case EventName.SubscriptionUpdated:
    case EventName.SubscriptionCanceled:
      await upsertSubscription(event.data);       // status, items, next_billed_at, custom_data
      break;
    case EventName.TransactionCompleted:
      await recordPayment(event.data);
      break;
  }
  res.sendStatus(200);
});
```

Customer portal: create an authenticated link server-side with
`POST /customers/{customer_id}/portal-sessions` and redirect; do not build your own card form.
Plan changes: `PATCH /subscriptions/{id}` with new `items` and an explicit `proration_billing_mode`
(for example `prorated_immediately`), previewed first with `PATCH /subscriptions/{id}/preview`.

## Lemon Squeezy

Checkout: either a store checkout URL with custom data in the query string, or an API-created
checkout. Load Lemon.js for the overlay.

```text
https://<store>.lemonsqueezy.com/buy/<variant-uuid>?checkout[email]=a@b.com&checkout[custom][user_id]=123&embed=1
```

```ts
// API-created checkout (JSON:API)
const res = await fetch("https://api.lemonsqueezy.com/v1/checkouts", {
  method: "POST",
  headers: {
    Authorization: `Bearer ${process.env.LEMONSQUEEZY_API_KEY}`,
    Accept: "application/vnd.api+json",
    "Content-Type": "application/vnd.api+json",
  },
  body: JSON.stringify({
    data: {
      type: "checkouts",
      attributes: { checkout_data: { email: user.email, custom: { user_id: String(user.id) } } },
      relationships: {
        store: { data: { type: "stores", id: STORE_ID } },
        variant: { data: { type: "variants", id: VARIANT_ID } },
      },
    },
  }),
});
const url = (await res.json()).data.attributes.url;
```

Webhook verification: header `X-Signature` is the hex HMAC-SHA256 of the raw body with the
webhook signing secret. The event name is in `X-Event-Name` and `meta.event_name`; your custom
data comes back in `meta.custom_data`.

```ts
import crypto from "node:crypto";
const digest = crypto.createHmac("sha256", process.env.LS_WEBHOOK_SECRET!).update(rawBody).digest("hex");
const sig = req.header("x-signature") ?? "";
const ok = sig.length === digest.length && crypto.timingSafeEqual(Buffer.from(digest), Buffer.from(sig));
```

Handle `order_created`, `subscription_created`, `subscription_updated`,
`subscription_payment_success`, `subscription_payment_failed`, `subscription_cancelled` and
`subscription_expired`. The subscription's `urls.customer_portal` and
`urls.update_payment_method` give signed links for self-service; they expire, so fetch fresh ones.

## Offline signature check

When a webhook keeps failing, save the exact received body and header, then run:

```bash
WEBHOOK_SECRET=... python3 scripts/verify_webhook.py paddle --body body.json --signature 'ts=...;h1=...' --max-age 300
WEBHOOK_SECRET=... python3 scripts/verify_webhook.py lemonsqueezy --body body.json --signature '<x-signature>'
python3 scripts/verify_webhook.py --self-test
```

If the script says the signature is valid but your server rejects it, your framework altered
the body before verification. If the script also fails, the secret is wrong (sandbox versus live,
or a rotated secret).

## Gotchas

- Verifying a parsed-and-restringified body: whitespace changes, the HMAC fails.
- Relying on the checkout success callback for access: closed tabs and ad blockers lose it.
- Missing custom data: without `userId` in the event you must match by email, which breaks when
  buyers use a different address. Always set it.
- Lemon Squeezy subscription `status` values include `on_trial`, `active`, `paused`,
  `past_due`, `unpaid`, `cancelled`, `expired`; `cancelled` still has access until `ends_at`.
- Paddle `subscription.canceled` may arrive at the end of the period when cancellation was
  scheduled; read `scheduled_change` on updates to show "cancels on" dates.
- Prices shown in your own UI can differ from checkout because the MoR adds local tax and
  currency; use the provider's price preview APIs or show "plus applicable tax".
- Test-mode events in a live database: Lemon Squeezy marks them with `meta.test_mode`; reject or
  separate them.

## Verification

- Sandbox purchase creates exactly one local row tied to the right user via custom data.
- Re-sending the same webhook from the dashboard leaves the row unchanged.
- Cancelling in the portal updates the local row (access ends at the right date).
- `scripts/verify_webhook.py` validates a captured payload with the deployed secret.

## Report template

```markdown
**Provider:** Paddle Billing (sandbox) | Lemon Squeezy (test mode)
**Checkout:** Paddle.js overlay, customData.userId set; prices pri_... in config/billing.ts
**Webhooks:** POST /webhooks/paddle, raw-body HMAC verified, deduped by event_id
**State:** subscriptions table (provider_id, status, next_billed_at, cancel_at)
**Tested:** purchase, resend, plan change preview, cancel via portal
**Needs user/accountant:** tax position confirmation, live keys, payout settings
```
