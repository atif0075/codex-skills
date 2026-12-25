# Store notifications to entitlement changes

Read this when writing the server endpoint that receives App Store Server Notifications V2
or Google Play Real-time Developer Notifications (RTDN).

## Handler skeleton (both stores)

1. Authenticate the message.
   - Apple: the body is `{"signedPayload": "<JWS>"}`. Verify the JWS certificate chain to
     Apple's root with the App Store Server Library (`SignedDataVerifier` or the equivalent
     in your language), and check `bundleId` and `environment` (Sandbox / Production).
   - Google: RTDN arrives through Cloud Pub/Sub. Use a push subscription with an
     authenticated push (OIDC token) and verify the token's audience and service account,
     or pull from a subscription with your own credentials. The `data` field is base64 JSON.
2. Deduplicate: Apple `notificationUUID`; Pub/Sub `messageId`. Store processed IDs.
3. Identify the subscription or purchase: Apple `originalTransactionId` from the decoded
   `signedTransactionInfo`; Google `purchaseToken` (+ `subscriptionId` or `sku`).
4. Re-fetch authoritative state:
   - Apple: App Store Server API `Get All Subscription Statuses` (subscriptions) or
     `Get Transaction Info` (one-time).
   - Google: `purchases.subscriptionsv2.get` or `purchases.products.get`.
5. Recompute the entitlement row from that state and save it in one transaction.
6. Respond 200 quickly. Apple retries failed deliveries several times over a few days;
   Pub/Sub redelivers until acknowledged. Long work goes to a job queue.

## Apple: notification types that change access

| notificationType (subtype) | Meaning | Entitlement |
|---|---|---|
| `SUBSCRIBED` (`INITIAL_BUY`, `RESUBSCRIBE`) | New or returning subscriber | active until `expiresDate` |
| `DID_RENEW` | Renewed, including after billing recovery | active, extend expiry |
| `DID_FAIL_TO_RENEW` (`GRACE_PERIOD`) | Payment failed, grace period on | grace: keep access until grace end |
| `DID_FAIL_TO_RENEW` (no subtype) | Payment failed, no grace | billing_retry: remove access, prompt to fix payment |
| `GRACE_PERIOD_EXPIRED` | Grace ended without recovery | billing_retry or expired |
| `EXPIRED` (`VOLUNTARY`, `BILLING_RETRY`, `PRICE_INCREASE`, `PRODUCT_NOT_FOR_SALE`) | Ended | expired |
| `DID_CHANGE_RENEWAL_STATUS` (`AUTO_RENEW_DISABLED`) | User cancelled; access continues to expiry | no change now; win-back candidate |
| `DID_CHANGE_RENEWAL_PREF` | Upgrade/downgrade/crossgrade scheduled or applied | update product at next renewal or now for upgrades |
| `REFUND` | Apple refunded a transaction | revoke what that transaction granted |
| `REVOKE` | Family Sharing access removed | revoke for that family member |
| `REFUND_REVERSED` | Refund undone | restore |
| `CONSUMPTION_REQUEST` | Apple asks for consumption data on a refund request | optionally send consumption info (with user consent) |
| `RENEWAL_EXTENDED` | You extended the renewal date | extend expiry |
| `OFFER_REDEEMED`, `PRICE_INCREASE` | Informational | usually no change |
| `TEST` | Your test request | log only |

Subscription status values from `Get All Subscription Statuses`: 1 active, 2 expired,
3 billing retry, 4 grace period, 5 revoked. Map grace (4) to access and billing retry (3)
to no access.

Treat unknown types as "re-fetch and recompute"; Apple adds new types over time.

## Google: RTDN payloads

The decoded message contains one of `subscriptionNotification`,
`oneTimeProductNotification`, `voidedPurchaseNotification` or `testNotification`.

Common `subscriptionNotification.notificationType` values:

| Value | Name | Entitlement after re-fetch |
|---|---|---|
| 1 | `SUBSCRIPTION_RECOVERED` | active |
| 2 | `SUBSCRIPTION_RENEWED` | active, new expiry |
| 3 | `SUBSCRIPTION_CANCELED` | active until expiry |
| 4 | `SUBSCRIPTION_PURCHASED` | active; acknowledge if not yet acknowledged |
| 5 | `SUBSCRIPTION_ON_HOLD` | no access (account hold) |
| 6 | `SUBSCRIPTION_IN_GRACE_PERIOD` | access (grace) |
| 7 | `SUBSCRIPTION_RESTARTED` | active |
| 9 | `SUBSCRIPTION_DEFERRED` | extend expiry |
| 10 | `SUBSCRIPTION_PAUSED` | no access while paused |
| 11 | `SUBSCRIPTION_PAUSE_SCHEDULE_CHANGED` | no change now |
| 12 | `SUBSCRIPTION_REVOKED` | revoke immediately |
| 13 | `SUBSCRIPTION_EXPIRED` | expired |

More types exist and new ones are added; never switch only on this table. The
`subscriptionsv2.get` response has `subscriptionState` (`SUBSCRIPTION_STATE_ACTIVE`,
`_IN_GRACE_PERIOD`, `_ON_HOLD`, `_PAUSED`, `_CANCELED`, `_EXPIRED`,
`_PENDING_PURCHASE_CANCELED`, ...) and per-line-item `expiryTime`; derive access from those.

`oneTimeProductNotification`: purchased or canceled. On purchased, verify with
`purchases.products.get`, grant, then acknowledge or consume.

`voidedPurchaseNotification`: a refund or chargeback. Revoke what that `purchaseToken`
granted; for consumables, decide whether to claw back balance (product decision).

## Linking store records to users

- Apple: set `appAccountToken` (a UUID you store per user) at purchase; it appears in the
  transaction and notifications.
- Google: set `obfuscatedAccountId` at purchase; read it from the purchase resource.
- Purchases without a token (made before login, or restored on a new account) need a claim
  step: the client sends the transaction or purchase token after login and the server
  links it if no other user owns it. Decide what happens on a conflict (support ticket,
  move, or refuse) and write it down.
