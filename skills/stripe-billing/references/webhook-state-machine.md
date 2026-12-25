# Stripe Billing webhook state machine

Read this when wiring the subscription webhook handler or when the database disagrees with
Stripe. The rule underneath every row: treat the event as a signal, re-fetch the object, and
write the current state. Never apply event payloads as deltas.

## Event to action

| Event | When it fires | Action in your app |
|---|---|---|
| `checkout.session.completed` (mode subscription) | Customer finished Checkout | Link `customer` and `subscription` IDs to the account, then sync the subscription. Do not grant access from this event alone |
| `customer.subscription.created` | Subscription object exists (may be `incomplete` or `trialing`) | Sync |
| `customer.subscription.updated` | Status, items, quantity, cancel flags, trial or period changed | Sync. Inspect `data.previous_attributes` only for analytics or emails |
| `customer.subscription.deleted` | Subscription ended (immediately or at period end) | Sync; status becomes `canceled`; revoke access |
| `customer.subscription.trial_will_end` | Three days before trial end | Remind the customer; nudge to add a payment method |
| `customer.subscription.paused` / `resumed` | Pause collection or trial-end pause | Sync; access follows status |
| `invoice.created` | Draft invoice for a renewal (about one hour before finalising) | Optional: add one-off invoice items |
| `invoice.finalized` | Invoice locked and ready to pay | Optional: store hosted invoice URL |
| `invoice.paid` | Payment succeeded (also for zero-amount invoices) | Record payment, extend access to the item period end |
| `invoice.payment_failed` | A charge attempt failed | Notify, show banner with portal link; keep access during retries |
| `invoice.payment_action_required` | Card needs 3DS or other action | Send the `hosted_invoice_url` to the customer |
| `invoice.upcoming` | Days before renewal (configurable) | Apply scheduled downgrades, send renewal notices |
| `invoice.marked_uncollectible` | Final dunning action marked it uncollectible | Revoke or limit access per policy |
| `customer.updated` | Default payment method or details changed | Usually nothing; useful to clear a failed-payment banner |
| `charge.dispute.created` | Chargeback opened | Alert a human; consider suspending the account |

## Status transitions to expect

```text
(checkout) -> incomplete --pay--> active
                       \--23h, no payment--> incomplete_expired
(checkout with trial) -> trialing --trial ends, paid--> active
                                 \--no payment method--> paused | canceled (per trial_settings)
active --renewal fails--> past_due --retry succeeds--> active
                                  \--retries exhausted--> canceled | unpaid (per Billing settings)
active --cancel_at_period_end, period ends--> canceled
```

## Ordering and duplicates

- `invoice.paid` can arrive before `customer.subscription.updated` for the same renewal.
  Because the handler re-fetches the subscription, order does not matter.
- Store processed `event.id` values with a unique constraint and skip repeats.
- If the handler crashes after writing, the retry re-syncs to the same state: idempotent.
- Lock per customer (row lock or advisory lock) if two events for one customer can run
  concurrently in your worker pool.

## Invoice fields that moved in basil API versions

On `2025-03-31.basil` and later, check field locations against your pinned version before
reading them: subscription billing periods are on subscription items, and the invoice's link to
its subscription is under the invoice's parent details rather than a top-level `subscription`
field. When unsure, retrieve the object with the CLI (`stripe invoices retrieve in_...`) and read
the actual shape instead of guessing.

## Drift repair job

Run nightly or on demand:

1. List subscriptions changed recently: `stripe.subscriptions.list({ status: 'all', created: { gte } })`
   with auto-pagination, or iterate your own accounts with a non-null subscription ID.
2. For each, run the same `syncSubscription` used by the webhook.
3. Log every row whose stored status differed; a non-zero count means a webhook path is broken.
