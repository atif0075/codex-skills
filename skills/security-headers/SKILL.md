---
name: security-headers
description: Audits and sets HTTP security response headers - Strict-Transport-Security and HSTS preload, X-Content-Type-Options, Referrer-Policy, Permissions-Policy, Cross-Origin-Opener-Policy, Cross-Origin-Embedder-Policy, Cross-Origin-Resource-Policy, frame protection and cache headers - in nginx, Caddy, Express, Django, Rails, Spring, Next.js or a CDN. Includes a standard-library header audit script. Use when hardening a site's headers, fixing a scanner finding, enabling cross-origin isolation for SharedArrayBuffer, or reviewing HSTS before preload.
license: MIT
---

# Security headers

Done well means: every HTML and API response carries the right headers from one place
in the stack, HSTS is rolled out in stages so it cannot lock users out, and the result is
checked with a real request against every response type (HTML, API, static file, error
page, redirect).

## Inspect first

1. Find where headers are set today; often several layers fight each other:

```bash
rg -n -i "strict-transport|x-frame-options|x-content-type|referrer-policy|permissions-policy|cross-origin-(opener|embedder|resource)|add_header|helmet|SECURE_HSTS|headers\(\)" -g '!node_modules'
```

2. Check the deployed or local response, including redirects and errors:

```bash
python3 scripts/audit_headers.py https://localhost:8443/ https://localhost:8443/api/health https://localhost:8443/does-not-exist
```

The script does not follow redirects (a 3xx is checked for HSTS and disclosure, and its
target is printed), prints every security header with a verdict (`ok`, `weak`,
`missing`, `remove`, `duplicate`), and exits 1 if anything needs fixing. It needs network access to the target; against a local dev server that is usually
available even in a sandbox. Use `--insecure` for self-signed local certificates.

## Target values

| Header | Recommended value | Notes |
|---|---|---|
| `Strict-Transport-Security` | `max-age=63072000; includeSubDomains; preload` | HTTPS responses only. Stage it (below) |
| `Content-Security-Policy` | Strict nonce/hash policy | Separate workflow: `$content-security-policy` |
| `X-Content-Type-Options` | `nosniff` | All responses |
| `Referrer-Policy` | `strict-origin-when-cross-origin` (or `no-referrer` on pages with tokens in URLs) | |
| `Permissions-Policy` | `camera=(), microphone=(), geolocation=(), payment=(), usb=()` | Allow only features the app uses, e.g. `camera=(self)` |
| `Cross-Origin-Opener-Policy` | `same-origin` | `same-origin-allow-popups` if OAuth or payment popups need `window.opener` |
| `Cross-Origin-Resource-Policy` | `same-origin` for private assets/APIs, `cross-origin` for public CDN assets | |
| `Cross-Origin-Embedder-Policy` | `require-corp` or `credentialless` | Only when you need cross-origin isolation |
| Frame protection | CSP `frame-ancestors 'self'` plus `X-Frame-Options: DENY` or `SAMEORIGIN` for old browsers | |
| `Cache-Control` | `no-store` on authenticated pages and API responses with personal data | |
| `Clear-Site-Data` | `"cache", "cookies", "storage"` on the logout response | |

Remove or neutralise:

| Header | Action |
|---|---|
| `X-Powered-By`, detailed `Server`, `X-AspNet-Version` | Remove (version disclosure) |
| `X-XSS-Protection` | Remove or set `0`; the old filter introduced vulnerabilities |
| `Expect-CT`, `Public-Key-Pins` | Remove; obsolete |
| `Access-Control-Allow-Origin: *` on authenticated APIs | Fix with `$cors-configuration` |

## HSTS rollout

HSTS is sticky in browsers for `max-age` seconds, and the preload list is compiled into
browsers; removal takes months. Stage it:

```
- [ ] Every subdomain serves valid HTTPS (inventory DNS first: internal tools, mail, legacy hosts)
- [ ] max-age=300 for a day; watch for broken subdomains
- [ ] max-age=86400 with includeSubDomains for a week
- [ ] max-age=31536000 (or 63072000) with includeSubDomains
- [ ] Only then add preload and submit at hstspreload.org (requires max-age >= 31536000,
      includeSubDomains, preload, and an HTTP->HTTPS redirect on the apex)
```

Preload submission affects every subdomain permanently for practical purposes: confirm
with the user before adding `preload` or submitting.

## Cross-origin isolation

Needed for `SharedArrayBuffer`, high-resolution timers and some WebAssembly threading:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

Every cross-origin subresource must then send `Cross-Origin-Resource-Policy: cross-origin`
or be loaded with CORS (`crossorigin` attribute). If third-party images or iframes cannot
comply, use `COEP: credentialless`. Check `self.crossOriginIsolated === true` in the
browser console to confirm.

## Where to set them

Set headers in one layer, preferably the edge or reverse proxy for static values and the
app for per-response values (CSP nonces, Cache-Control).

nginx (`always` adds the header on 4xx/5xx too):

```nginx
server {
    add_header Strict-Transport-Security "max-age=63072000; includeSubDomains" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    add_header Permissions-Policy "camera=(), microphone=(), geolocation=()" always;
    add_header Cross-Origin-Opener-Policy "same-origin" always;
    add_header X-Frame-Options "DENY" always;
    server_tokens off;
    proxy_hide_header X-Powered-By;
}
```

nginx trap: any `add_header` inside a `location` block discards all inherited
`add_header` lines from the server block. Put the set in an `include` file and include
it in each location that adds its own headers.

Caddy: a `header` directive block in the site; `-Server` removes the Server header.

Express: `helmet()` sets sane defaults (including a basic CSP you will want to replace);
configure `hsts`, `referrerPolicy`, and `crossOriginEmbedderPolicy` explicitly.

Django: `SECURE_HSTS_SECONDS`, `SECURE_HSTS_INCLUDE_SUBDOMAINS`, `SECURE_HSTS_PRELOAD`,
`SECURE_CONTENT_TYPE_NOSNIFF`, `SECURE_REFERRER_POLICY`,
`SECURE_CROSS_ORIGIN_OPENER_POLICY`, `X_FRAME_OPTIONS = "DENY"`, via
`SecurityMiddleware`. Behind a TLS-terminating proxy also set
`SECURE_PROXY_SSL_HEADER`, or HSTS is never sent.

Rails: `config.force_ssl = true` (sets HSTS), `config.ssl_options = { hsts: { subdomains: true, preload: false, expires: 2.years } }`,
`config.action_dispatch.default_headers` for the rest.

Next.js: `headers()` in `next.config.js` for static values; middleware for per-request.

Spring Security: `http.headers(h -> h.httpStrictTransportSecurity(...).referrerPolicy(...).permissionsPolicyHeader(...))`.

## Workflow

```
- [ ] 1. Run the audit script against HTML, API, static, error and redirect URLs
- [ ] 2. Choose one layer to own each header; remove duplicates elsewhere
- [ ] 3. Add missing headers; start HSTS at a short max-age
- [ ] 4. Remove disclosure and obsolete headers
- [ ] 5. Re-run the audit; check error pages and static assets specifically
- [ ] 6. Test the app in a browser: logins, OAuth popups, embeds, file downloads
```

## Verification

- `scripts/audit_headers.py` exits 0 for every representative URL.
- No duplicates: the script flags any security header sent twice (two CSP or HSTS
  headers from app and proxy are a bug; browsers enforce both CSPs).
- Browser DevTools > Network > a response > Headers shows the same values the script saw
  (a CDN may add or strip headers).
- Functional smoke test: OAuth popups still close and return (COOP), third-party embeds
  still load (CORP/COEP), downloads still open.

## Output template

```markdown
## Security headers: <host>
| Header | Before | After | Set in |
|---|---|---|---|
| Strict-Transport-Security | missing | max-age=86400; includeSubDomains (stage 2 of 4) | nginx |
URLs checked: <list>   Audit script: pass/fail
Pending: HSTS increase on <date>, preload decision (needs user confirmation)
```

## Gotchas

- HSTS sent over plain HTTP is ignored; it must be on the HTTPS response.
- `includeSubDomains` on the apex breaks any HTTP-only subdomain, including ones you
  forgot (printers, legacy admin tools).
- Headers set only on `200` responses leave error pages frameable and sniffable.
- `X-Frame-Options: ALLOW-FROM` is unsupported in modern browsers; use `frame-ancestors`.
- COOP `same-origin` breaks OAuth and payment flows that rely on `window.opener`.
