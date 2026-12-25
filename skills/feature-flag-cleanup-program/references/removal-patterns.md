# Dead-branch removal patterns

Read in Phase 4. The rule for every pattern: inline the kept branch exactly, delete the dead
branch and everything only it used, and keep a test that proves the kept behaviour.

## Before touching code: the kept-branch record

```text
flag: new-checkout            provider: production, export 2026-10-20
served: true (fallthrough, no rules, no targets)       owner: team-payments (confirmed in PAY-123)
kept branch: flag == true      in-code defaults found: false (web), false (api)
```

The in-code defaults matter for the provider cleanup order (Phase 5): if any deployed code has a
default that differs from the kept branch, the flag must not be deleted in the provider until
that code is gone.

## Conditionals

```ts
// before
if (await flags.variation('new-checkout', user, false)) {
  return renderNewCheckout(cart);
} else {
  return renderLegacyCheckout(cart);
}

// after (kept: true)
return renderNewCheckout(cart);
```

Then search for `renderLegacyCheckout` and everything it alone used; delete it in the same PR if
nothing else references it. Linters (`no-unused-vars`, `unused imports`, `ruff F401`, `go vet`,
the compiler) will point at leftovers.

Negated checks and early returns:

```python
# before
if not flags.is_enabled("search-v2", ctx):
    return legacy_search(q)
return search_v2(q)

# after (kept: true)
return search_v2(q)
```

Compound conditions: simplify with the flag replaced by its constant value, then remove the
now-redundant part. `if flag and user.is_beta` with kept `true` becomes `if user.is_beta`; with
kept `false` the whole block is dead.

## React and other UI code

```tsx
// before
const { newCheckout } = useFlags();
return newCheckout ? <CheckoutV2 cart={cart} /> : <Checkout cart={cart} />;

// after
return <CheckoutV2 cart={cart} />;
```

Remove the hook call if no other flag is read in the component. Watch for:

- Hooks called only in the dead branch: removing them changes hook order only if they were
  conditional already (which was a bug); verify the component still follows the rules of hooks.
- CSS modules, translation keys, images and analytics events used only by the dead branch.
- Storybook stories and visual regression baselines for the removed variant.

## Configuration objects and routing

```js
// before
const routes = [
  { path: '/checkout', component: flags.newCheckout ? CheckoutV2 : Checkout },
  ...(flags.newCheckout ? [{ path: '/checkout/review', component: Review }] : []),
];
// after
const routes = [
  { path: '/checkout', component: CheckoutV2 },
  { path: '/checkout/review', component: Review },
];
```

## Backend endpoints and data

- Endpoints only reachable when the flag is off: remove the route, the handler, its tests, and any
  API docs entry. Check access logs for traffic first; clients may call it directly.
- Dual writes or migrations gated by a flag: removing the flag that turned on the new write path
  is safe only after the backfill is complete and verified; removing the old write path may need a
  database migration (drop column) as a separate, later PR. Never combine the flag removal and a
  destructive migration.
- Background jobs that check a flag: remove the check, and confirm the scheduler config does not
  reference a job that only ran when the flag was off.

## Experiments

Multivariate flags (`getTreatment` returning `'control' | 'variant_a' | 'variant_b'`): keep only the
winning branch. Remove experiment exposure logging (`trackExposure`, analytics events) tied to that
experiment, unless the analytics team wants it kept for historic dashboards; ask.

## Tests

| Test kind | Action |
|---|---|
| Test of the kept branch with the flag mocked to the kept value | Remove the mock; keep the test |
| Test of the dead branch | Delete |
| Parametrized test over both flag values | Keep only the kept case; drop the parameter |
| Test asserting the flag is evaluated (call counts on the client mock) | Delete |
| Fixtures and mock flag sets containing the key | Remove the key |

Add a test for the kept behaviour first if none exists, and see it pass before the removal commit.

## Mechanical removal at scale

For dozens of call sites, a codemod is safer than hand edits:

- JS/TS: a jscodeshift or ts-morph transform that replaces the flag call with the literal kept value,
  followed by a dead-code elimination pass (the compiler and linter flag the unreachable branches;
  some teams use Piranha-style tools built for exactly this).
- Python: a `libcst` transform with the same idea.

Keep the codemod output in its own commit, then a second commit for hand cleanup.
`$dead-code-removal` has more on finding what the removed branch left unused.

## Pull request description template

```text
Remove flag `new-checkout` (kept: true)

Provider: production served `true` to 100% since 2026-03-02 (export 2026-10-20, owner team-payments, PAY-123)
References removed: 14 (web 9, api 5); exclusive code removed: Checkout.tsx, legacy-checkout.css, 2 i18n keys
Tests: kept-branch test checkout.spec.ts::"places an order" passes before and after
Provider cleanup: archive after this ships to web and api (no mobile references)
```
