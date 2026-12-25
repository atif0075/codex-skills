---
name: frontend-error-handling
description: Makes web frontends fail gracefully - a typed fetch layer that treats non-2xx as errors, timeouts with AbortSignal, retries with backoff only for safe requests, React error boundaries (react-error-boundary, Next.js error.tsx), Vue errorHandler, global unhandledrejection capture, stale-chunk reload after deploys, and user-facing error states with recovery actions, reported to monitoring with context and without PII. Use when the app shows white screens, swallows failed requests, retries storms, or when adding error reporting to a React, Next.js, Vue or Svelte app.
license: MIT
---

# Frontend error handling

Done well: no failure produces a blank screen, every error a user sees says what
happened and offers a next step, transient failures recover on their own without
hammering the server, and every unexpected error reaches monitoring once, with enough
context to reproduce and no personal data.

## Inventory first

1. Read `AGENTS.md`; find the HTTP client (fetch wrapper, axios, ky, TanStack Query,
   RTK Query), the framework, and any monitoring SDK (`@sentry/*`, Datadog RUM, etc.).
2. Search for current handling and its gaps:

```bash
rg -n "catch\s*\(\s*\w*\s*\)\s*\{\s*\}" src            # empty catches
rg -n "\.catch\(\(\)\s*=>\s*(null|undefined|\{\s*\})\)" src
rg -n "fetch\(" src | rg -v "res.ok|response.ok"         # fetch without status checks (rough)
rg -n "ErrorBoundary|error\.tsx|errorHandler|onErrorCaptured" src app
```

3. List the failure classes the app actually meets and decide a response per class
   (table below) before writing code.

## Error taxonomy and responses

| Class | Examples | User sees | Retry? | Report? |
|---|---|---|---|---|
| Network / offline | `TypeError: Failed to fetch`, `navigator.onLine` false | "You're offline. We'll retry when you're back." | Yes, on reconnect | No (expected) |
| Timeout | `AbortSignal.timeout` fired | "This is taking longer than usual" + Retry | Yes, idempotent only | If frequent |
| 400 / 422 validation | Bad input | Field-level messages | No | No |
| 401 | Session expired | Redirect to sign-in, preserve return URL and draft | After re-auth | No |
| 403 | Missing permission | Explain and offer request-access path | No | Maybe |
| 404 | Deleted or wrong id | Not-found state with navigation | No | Only if from an internal link |
| 409 / 412 | Conflict, stale version | Show both versions or reload prompt | No | No |
| 429 | Rate limited | Wait message | Yes, honour `Retry-After` | If frequent |
| 5xx | Server bug or outage | Generic failure with Retry and support reference id | Yes, bounded, idempotent only | Server side does; client adds context |
| Render / runtime bug | `TypeError` in component | Boundary fallback for that region | Reset on navigation | Yes, always |
| Stale chunk after deploy | `ChunkLoadError`, failed dynamic import | Silent reload once | Reload | Count only |

## A fetch layer that tells the truth

`fetch` resolves on 404 and 500. Wrap it once:

```ts
export class HttpError extends Error {
  constructor(public status: number, public body: unknown, public requestId?: string) {
    super(`HTTP ${status}`);
    this.name = 'HttpError';
  }
}

type Opts = RequestInit & { timeoutMs?: number; retries?: number };

const IDEMPOTENT = new Set(['GET', 'HEAD', 'OPTIONS', 'PUT', 'DELETE']);
const RETRYABLE = (s: number) => s === 408 || s === 429 || s >= 500;
const sleep = (ms: number, signal?: AbortSignal) =>
  new Promise<void>((res, rej) => {
    const t = setTimeout(res, ms);
    signal?.addEventListener('abort', () => { clearTimeout(t); rej(signal.reason); }, { once: true });
  });

export async function http<T>(url: string, { timeoutMs = 10_000, retries = 2, ...init }: Opts = {}): Promise<T> {
  const method = (init.method ?? 'GET').toUpperCase();
  const canRetry = IDEMPOTENT.has(method) || new Headers(init.headers).has('Idempotency-Key');
  for (let attempt = 0; ; attempt++) {
    const signal = init.signal
      ? AbortSignal.any([init.signal, AbortSignal.timeout(timeoutMs)])
      : AbortSignal.timeout(timeoutMs);
    try {
      const res = await fetch(url, { ...init, signal });
      if (res.ok) return (res.status === 204 ? undefined : await res.json()) as T;
      const body = await res.json().catch(() => null);
      const err = new HttpError(res.status, body, res.headers.get('x-request-id') ?? undefined);
      if (!canRetry || !RETRYABLE(res.status) || attempt >= retries) throw err;
      const retryAfter = Number(res.headers.get('retry-after'));
      await sleep(retryAfter > 0 ? retryAfter * 1000 : backoff(attempt), init.signal ?? undefined);
    } catch (e) {
      if (e instanceof HttpError) throw e;
      if (init.signal?.aborted) throw e;                 // caller cancelled: never retry
      if (!canRetry || attempt >= retries) throw e;      // network error or timeout
      await sleep(backoff(attempt), init.signal ?? undefined);
    }
  }
}

// Full jitter: random between 0 and 500ms * 2^attempt, capped at 8s
const backoff = (attempt: number) => Math.random() * Math.min(8000, 500 * 2 ** attempt);
```

- Never retry POST without an idempotency key: a timeout does not mean the server did
  not process it.
- If the app uses TanStack Query or RTK Query, configure retry there instead
  (`retry: (count, err) => ...`) and keep the wrapper's `retries: 0` to avoid multiplying.
- Distinguish user cancellation (AbortError from your signal) from timeouts
  (`TimeoutError`) and do not show an error for cancellations.

## Boundaries for render errors

React (with `react-error-boundary`):

```tsx
import { ErrorBoundary, type FallbackProps } from 'react-error-boundary';

function SectionFallback({ error, resetErrorBoundary }: FallbackProps) {
  return (
    <div role="alert">
      <p>This section couldn't load.</p>
      <button onClick={resetErrorBoundary}>Try again</button>
    </div>
  );
}

<ErrorBoundary FallbackComponent={SectionFallback} resetKeys={[location.pathname]}
  onError={(error, info) => report(error, { componentStack: info.componentStack })}>
  <RevenueChart />
</ErrorBoundary>
```

- Place boundaries per independent region (widget, panel, route), plus one at the root.
  One root boundary turns any widget bug into a full-page failure.
- Boundaries do not catch errors in event handlers, timers or async code. Catch those
  locally, or push them into the boundary with `useErrorBoundary().showBoundary(err)`.
- React 19 `createRoot(el, { onCaughtError, onUncaughtError, onRecoverableError })` is
  the single place to report all React errors; avoid double reporting from `onError` too.
- Next.js App Router: `error.tsx` (must be a client component, receives `error` and
  `reset`) per route segment, `global-error.tsx` for the root layout, `not-found.tsx` for 404s.
  Server errors arrive with a `digest` instead of the message in production: show the
  digest as the support reference.
- Vue: `app.config.errorHandler = (err, instance, info) => report(err, { info })` plus
  `onErrorCaptured` in layout components for regional fallbacks. SvelteKit: `+error.svelte`
  and `handleError` hooks.

## Global nets

```ts
window.addEventListener('error', (e) => report(e.error ?? e.message, { source: 'window.error' }));
window.addEventListener('unhandledrejection', (e) => report(e.reason, { source: 'unhandledrejection' }));

// Vite apps: stale chunks after a deploy
window.addEventListener('vite:preloadError', (event) => {
  if (sessionStorage.getItem('reloaded-for-chunk')) return;   // avoid reload loops
  sessionStorage.setItem('reloaded-for-chunk', '1');
  event.preventDefault();
  window.location.reload();
});
```

For webpack, catch `ChunkLoadError` in the lazy-import wrapper and apply the same
reload-once rule. Keep old asset files on the CDN for a while after deploys so most users
never hit this.

## Reporting

- Use the project's SDK (Sentry, Datadog, etc.); setup belongs to `$sentry-integration`.
  This skill decides what to report and with which context.
- Attach: release/version, route, user id (opaque, not email), feature flags, request id
  from the failing response, and the action the user took.
- Scrub: tokens, emails, form contents, query strings with personal data. Use the SDK's
  `beforeSend` hook to drop or redact.
- Do not report expected errors (validation, 401, offline). Noise hides real bugs and
  costs quota.
- Upload source maps to the monitoring service at build time; never serve them publicly
  unless that is a deliberate choice.

## User-facing messages

- Say what happened in plain words, what the user can do, and keep their input.
  "We couldn't save your changes. Check your connection and try again." beats "Error 500".
- Show a reference id (request id or digest) for support on unexpected failures.
- Put errors near the cause: field errors inline, region errors in the region, only
  app-wide failures as a page.
- Announce with `role="alert"` (or a polite live region for background failures) and
  move focus to the error summary after a failed form submit.

## Gotchas

- `catch (e) { console.error(e) }` in production is a swallowed error.
- `await res.json()` on an error page (HTML 502 from a proxy) throws a SyntaxError that
  hides the real status; read the status first.
- Retrying in three layers (axios interceptor, query library, service worker) turns one
  outage into a retry storm.
- An error boundary whose fallback itself throws unmounts the whole tree up to the next boundary.
- Showing raw `error.message` from the server can leak internals; map to safe copy.

## Verification

- [ ] DevTools offline mode, a throttled "Slow 3G" request, and a blocked URL each show the intended state
- [ ] Mock 401, 403, 404, 409, 429 (with Retry-After) and 500 responses (MSW or a proxy) and check UI + retry counts in the network tab
- [ ] Throw inside one widget: only its region shows the fallback and "Try again" recovers
- [ ] Deploy a new build while a tab is open, navigate to a lazy route: one silent reload
- [ ] The monitoring service receives one event per unexpected error, with release and route, and no PII
