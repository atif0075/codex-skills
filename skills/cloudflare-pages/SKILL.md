---
name: cloudflare-pages
description: Deploys static and full-stack sites to Cloudflare Pages - Git-connected builds and Direct Upload with wrangler pages deploy, preview deployments per branch, _headers and _redirects files, Pages Functions in the functions directory with middleware and bindings, _routes.json, custom domains, and when to move to Workers with static assets instead. Use when deploying a site to Pages, adding security headers or redirects, writing a Pages Function or middleware, protecting preview URLs, or debugging rules that do not apply.
license: MIT
---

# Cloudflare Pages

Done well means: the build output directory is correct and reproducible, `_headers` and
`_redirects` pass the bundled linter and live in that output directory, Functions run only
on routes that need them, preview deployments are not publicly indexable, and production
changes ship only from the production branch.

## Pages or Workers with static assets?

Cloudflare now steers new full-stack projects toward Workers with static assets; Pages
remains supported and is still the simplest path for Git-connected static sites.

| Situation | Choose |
|---|---|
| Static site or SPA, Git push to deploy, per-branch previews | Pages |
| Existing Pages project with Functions | Stay on Pages unless you need a Workers-only feature |
| New app needing Durable Objects, Queues consumers, cron, or fine-grained config | Workers with `assets` (see `cloudflare-workers`) |
| Framework adapter defaults to Workers (recent Astro, Next via OpenNext, etc.) | Follow the adapter's default |

## Inspect first

1. Read `AGENTS.md`, `package.json` scripts and the framework config to learn the build
   command and output directory (`dist`, `build`, `out`, `.svelte-kit/cloudflare`).
2. Check for a Pages config (`wrangler.toml` / `wrangler.jsonc` with `pages_build_output_dir`)
   and whether the project is Git-connected or Direct Upload:

```bash
npx wrangler pages project list                  # needs network and auth
npx wrangler pages deployment list --project-name=shop-site
```

A Direct Upload project cannot later be switched to Git integration; you would create a new
project. Ask before creating one.

## Configuration

```toml
# wrangler.toml for a Pages project
name = "shop-site"
pages_build_output_dir = "./dist"
compatibility_date = "2026-10-01"
compatibility_flags = ["nodejs_compat"]

[[kv_namespaces]]
binding = "SESSIONS"
id = "<kv-id>"

[env.production.vars]
API_ORIGIN = "https://api.example.com"
```

When this file exists it is the source of truth for bindings; dashboard edits to the same
settings are overridden. Build settings (command, Node version via `NODE_VERSION` or
`.node-version`) stay in the dashboard or CI.

## Deploy

Git-connected: push to the production branch for production, any other branch for a
preview at `<branch>.<project>.pages.dev` plus a unique `<hash>.<project>.pages.dev` URL.

Direct Upload from CI:

```bash
npm ci && npm run build
python3 scripts/check_pages_rules.py dist
npx wrangler pages deploy dist --project-name=shop-site --branch="$BRANCH"
```

`--branch=main` (or whatever the production branch is) publishes to production. Treat that
as a production deploy: confirm with the user unless it runs from the agreed CI pipeline.
Rollback is a dashboard action (or API call) on a previous deployment; note its ID first.

## _headers

Must sit in the build output directory (copy it from `public/` or `static/`).

```
/*
  X-Content-Type-Options: nosniff
  Referrer-Policy: strict-origin-when-cross-origin
  Permissions-Policy: camera=(), microphone=(), geolocation=()
  Strict-Transport-Security: max-age=31536000; includeSubDomains

/assets/*
  Cache-Control: public, max-age=31536000, immutable

https://:project.pages.dev/*
  X-Robots-Tag: noindex

/embed/*
  ! X-Frame-Options
```

- Applies only to static asset responses. Responses produced by Pages Functions do not get
  these headers; set them in code or middleware.
- Multiple matching rules merge; the same header from two rules is joined with a comma.
- The `*.pages.dev` rule keeps preview and default hostnames out of search indexes.
- CSP is easier to iterate on as `Content-Security-Policy-Report-Only` first.

## _redirects

```
/home              /                      301
/blog/*            /posts/:splat          301
/docs/:version/*   /v/:version/:splat     302
/app/*             /app/index.html        200
```

- Format: `source destination [status]`, default 302. Supported: 301, 302, 303, 307, 308,
  and 200 for rewrites to a path inside the site.
- First matching rule wins; put specific rules before wildcards.
- Limits: 2,000 static and 100 dynamic rules. For thousands of redirects or domain-level
  redirects use Bulk Redirects on the zone.
- Requests handled by Functions skip `_redirects`; implement those redirects in the Function
  or exclude the route from Functions.
- SPAs: if there is no `404.html`, Pages already serves `index.html` for unknown paths;
  a catch-all `/* /index.html 200` is usually unnecessary.

Run the linter before every deploy:

```bash
python3 scripts/check_pages_rules.py dist   # exit 1 on syntax errors, bad codes, external 200s, over-limit counts
```

## Pages Functions

File-based routing under `functions/` at the project root:

| File | Route |
|---|---|
| `functions/api/health.ts` | `/api/health` |
| `functions/api/products/[id].ts` | `/api/products/:id` (`context.params.id`) |
| `functions/api/files/[[path]].ts` | `/api/files/*` (`context.params.path` is an array) |
| `functions/_middleware.ts` | Runs before every Function and static asset below it |

```ts
// functions/api/products/[id].ts
interface Env { DB: D1Database }

export const onRequestGet: PagesFunction<Env> = async ({ params, env }) => {
  const row = await env.DB.prepare("SELECT id, name, price FROM products WHERE id = ?1")
    .bind(params.id).first();
  return row ? Response.json(row) : new Response("not found", { status: 404 });
};
```

```ts
// functions/_middleware.ts
export const onRequest: PagesFunction = async ({ request, next }) => {
  const res = await next();
  const out = new Response(res.body, res);
  out.headers.set("X-Content-Type-Options", "nosniff");
  if (new URL(request.url).pathname.startsWith("/api/")) out.headers.set("Cache-Control", "no-store");
  return out;
};
```

Every request that hits a Function is a billable Functions invocation. Limit them with
`_routes.json` in the output directory (generated automatically for many frameworks):

```json
{ "version": 1, "include": ["/api/*"], "exclude": ["/api/public/*"] }
```

Up to 100 combined include/exclude rules; exclude wins over include.

Local dev: `npx wrangler pages dev dist` (or `-- npm run dev` style proxy for frameworks).
Generate binding types with `npx wrangler types`.

## Preview protection

- Preview URLs are public by default. Protect them with Cloudflare Access on the project's
  preview deployments setting if the branch contains unreleased or private content.
- Preview builds can use different env vars and bindings (`[env.preview]`); never point
  previews at production databases unless the user insists.

## Custom domains

Add domains in the project (dashboard or API). Apex domains require the zone to be on
Cloudflare; subdomains can use a CNAME to `<project>.pages.dev` but must also be added to
the project, or requests fail with a 522. Redirect `www` to apex (or the reverse) with a
zone redirect rule rather than `_redirects`.

## Gotchas

- `_headers`/`_redirects` in the repo root instead of the output folder are silently ignored.
- Max 25 MiB per file and a cap on file count per deployment (about 20,000 on Free); large
  media belongs in R2.
- A framework adapter may emit `_worker.js` (advanced mode), which disables the
  `functions/` directory.
- Build cache and Node version differences between local and Pages builds explain most
  "works locally" failures; pin `NODE_VERSION`.
- Environment variable changes apply to the next deployment, not the current one.

## Verification

```bash
python3 scripts/check_pages_rules.py dist
curl -sI https://shop.example.com/ | grep -iE 'strict-transport|x-content-type'
curl -sI https://shop.example.com/blog/hello | grep -i '^location'
curl -sI https://<hash>.shop-site.pages.dev/ | grep -i x-robots-tag
```

- Headers appear on static responses; Function responses carry headers set in middleware.
- Each redirect returns the expected status and `Location`.
- Preview hostname returns `X-Robots-Tag: noindex` or an Access login.

## Report template

```markdown
**Project:** shop-site (Git-connected, production branch main, output dist)
**Rules:** _headers 4 rules, _redirects 12 static / 3 dynamic, linter clean
**Functions:** /api/* only via _routes.json; middleware adds security headers
**Previews:** Access-protected, noindex on *.pages.dev
**Deployed:** deployment <id> to production; previous <id> kept for rollback
```
