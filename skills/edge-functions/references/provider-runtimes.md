# Edge runtimes by provider

Limits change with plans and releases. Treat the magnitudes below as a guide for design
decisions and confirm exact numbers in the provider's current limits page before relying
on them. If network is unavailable in the sandbox, say which numbers were not re-checked.

## Comparison

| Runtime | Engine | Entry point | CPU budget (magnitude) | Node APIs | Placement control |
|---|---|---|---|---|---|
| Cloudflare Workers | V8 isolates (workerd) | `export default { fetch(req, env, ctx) }` | ~10 ms free; paid defaults to tens of seconds, configurable via `limits.cpu_ms` | Many via `nodejs_compat` flag | Smart Placement (`"placement": { "mode": "smart" }`) moves execution near back ends |
| Vercel Routing Middleware / Edge runtime | V8 isolates | `middleware.ts` / `proxy.ts` (Next.js 16 renames middleware to proxy), or `export const runtime = "edge"` | Must start responding within seconds; can stream longer | Subset; Vercel now recommends the Node.js runtime for most functions | Function region (`preferredRegion`, `regions`) for Node functions |
| Netlify Edge Functions | Deno | `export default async (req, context) => ...` in `netlify/edge-functions`, `export const config = { path: "/x" }` | ~50 ms CPU | Deno plus `node:` specifiers for many modules | None; runs at the nearest edge |
| Deno Deploy | Deno | `Deno.serve(handler)` | Plan dependent | `node:` built-ins and npm specifiers | Region selection per project |
| Supabase Edge Functions | Deno | `Deno.serve(async (req) => ...)` in `supabase/functions/<name>/index.ts` | Seconds of CPU, longer wall clock | `npm:` and `node:` specifiers | Can be pinned to the project region via header or invoke option |
| CloudFront Functions | Restricted JS runtime | `function handler(event) { ... }` | Sub-millisecond; no network calls, tiny code size | None | Runs at every edge location |
| Lambda@Edge | Node.js / Python Lambda | Lambda handler on viewer or origin events | Seconds (viewer events shorter than origin events) | Full Node | Regional edge caches; deployed from us-east-1, no environment variables |
| Fastly Compute | WebAssembly (JS, Rust, Go) | Fetch event handler compiled to Wasm | Plan dependent | None (Wasm) | Runs at Fastly POPs |

## Picking per route

- Pure header and URL manipulation on a CloudFront distribution: CloudFront Functions,
  not Lambda@Edge. Use Lambda@Edge only for network calls or body access.
- Next.js on Vercel: keep routing middleware thin (matcher limited, no DB calls); put data
  work in Node.js functions in the database region.
- Netlify sites: Edge Functions for geo, auth gates and rewrites in front of static or
  cached pages; regular Functions for anything that queries a database repeatedly.
- Supabase projects: Edge Functions are fine for webhooks and light APIs; for heavy work
  call a regional service or a database function.
- Cloudflare: Workers can be both edge and "near the data" with Smart Placement, and
  Durable Objects give strongly consistent state at a chosen location.

## Local testing commands

```bash
npx wrangler dev                       # Cloudflare Workers in workerd locally
netlify dev                            # Netlify Edge Functions via a local Deno runtime
vercel dev                             # Vercel, approximate for edge routes
supabase functions serve <name>        # Supabase Edge Functions locally (needs Docker)
deno test --allow-net                  # Deno Deploy code and shared Web-standard handlers
```

Unit-test the shared `(Request) => Response` core with the runtime's own test runner
where possible (`@cloudflare/vitest-pool-workers`, `deno test`), because Node test
runners hide missing-API failures.

## Environment variables and secrets

| Runtime | Read | Set |
|---|---|---|
| Cloudflare Workers | `env.MY_SECRET` (binding) | `wrangler secret put MY_SECRET` |
| Vercel | `process.env.MY_SECRET` | `vercel env add` |
| Netlify Edge | `Netlify.env.get("MY_SECRET")` | `netlify env:set` |
| Deno Deploy / Supabase | `Deno.env.get("MY_SECRET")` | Dashboard, or `supabase secrets set` |
| CloudFront Functions | Not supported; use KeyValueStore for config | `aws cloudfront-keyvaluestore` APIs |
| Lambda@Edge | Not supported; bake config in or fetch from SSM at cold start | Deploy-time |
