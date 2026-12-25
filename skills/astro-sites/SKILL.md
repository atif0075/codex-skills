---
name: astro-sites
description: Builds Astro 5 and 6 sites - content collections with the Content Layer (glob and file loaders, Zod schemas from astro/zod, render()), islands with the right client directive, server islands with server:defer, per-page prerendering versus on-demand rendering, actions, astro:env, images and adapters for Node, Vercel, Netlify and Cloudflare. Use when creating an Astro blog, docs or marketing site, adding a framework component, moving content into collections, upgrading from older content APIs, or deciding what renders statically versus on request.
license: MIT
---

# Astro sites

Done well means: pages ship zero JavaScript unless an island needs it, every island uses
the laziest client directive that still works, content is typed through collection
schemas so a bad frontmatter field fails the build, and only the routes that need
per-request data render on demand.

## Inspect first

1. Read `AGENTS.md`, `package.json` (`astro` major; v6 requires Node 22.12+) and
   `astro.config.mjs`: `output`, `adapter`, `integrations`, `site`, `env`.
2. Find the collections config: `src/content.config.ts` (Content Layer, v5+). A
   `src/content/config.ts` file means the legacy API, which Astro 6 removed.
3. Check which UI frameworks are installed (`@astrojs/react`, `vue`, `svelte`, `solid-js`,
   `preact`). Do not add a second framework for one widget.

## Content collections

```ts
// src/content.config.ts
import { defineCollection, reference } from "astro:content";
import { glob, file } from "astro/loaders";
import { z } from "astro/zod";

const blog = defineCollection({
  loader: glob({ pattern: "**/*.{md,mdx}", base: "./src/content/blog" }),
  schema: ({ image }) =>
    z.object({
      title: z.string().max(90),
      description: z.string().max(160),
      pubDate: z.coerce.date(),
      updated: z.coerce.date().optional(),
      draft: z.boolean().default(false),
      cover: image().optional(),
      author: reference("authors"),
      tags: z.array(z.string()).default([]),
    }),
});

const authors = defineCollection({
  loader: file("src/data/authors.json"),
  schema: z.object({ name: z.string(), url: z.url().optional() }),
});

export const collections = { blog, authors };
```

```astro
---
// src/pages/blog/[...id].astro
import { getCollection, getEntry, render } from "astro:content";
import Layout from "../../layouts/Post.astro";

export async function getStaticPaths() {
  const posts = await getCollection("blog", ({ data }) => import.meta.env.DEV || !data.draft);
  return posts.map((post) => ({ params: { id: post.id }, props: { post } }));
}
const { post } = Astro.props;
const author = await getEntry(post.data.author);
const { Content, headings } = await render(post);
---
<Layout title={post.data.title} description={post.data.description}>
  <p>By {author?.data.name}</p>
  <Content />
</Layout>
```

- Entries have `id` (path-based for `glob`), not `slug`. Use `render(entry)`, not
  `entry.render()`.
- Import `z` from `astro/zod` (Astro 6 uses Zod 4: `z.email()`, `z.url()`). Older
  projects import it from `astro:content`, which still works but is deprecated.
- `getCollection` order is not guaranteed; sort explicitly (`b.data.pubDate - a.data.pubDate`).
- Custom loaders can pull from a CMS or API at build time. For content that must be fresh
  per request, use live collections (`src/live.config.ts`, `getLiveCollection`), which
  require on-demand rendering.

## Islands

| Component needs | Directive |
|---|---|
| No interactivity | none (renders to HTML, ships no JS) |
| Interactive immediately above the fold (nav menu, search box) | `client:load` |
| Interactive but not urgent (chat widget, cookie banner) | `client:idle` |
| Below the fold (comments, carousel) | `client:visible` |
| Only on some viewports (mobile menu) | `client:media="(max-width: 768px)"` |
| Cannot render on the server (uses `window` at import) | `client:only="react"` |

```astro
<SearchBox client:load placeholder="Search docs" />
<Comments client:visible postId={post.id} />
```

- Props passed to islands are serialized: no functions, no class instances. Pass data,
  and define event handlers inside the island.
- Islands do not share React context with each other. Share state through a small store
  (nanostores) or URL, not a provider wrapping the page.
- Prefer a plain `<script>` in an `.astro` component for small behaviour (toggle,
  copy button); it is bundled and deduplicated without a framework runtime.

## Static, on-demand and server islands

Default `output: 'static'` prerenders everything. Add an adapter to render some routes
on demand:

```astro
---
// src/pages/account.astro
export const prerender = false;   // this route renders per request
const user = Astro.locals.user;
if (!user) return Astro.redirect("/login");
---
```

Server islands keep a page static and cached while deferring one personalised part:

```astro
<ProductDetails product={product} />
<UserCartSummary server:defer>
  <p slot="fallback">Loading your cart...</p>
</UserCartSummary>
```

| Page content | Strategy |
|---|---|
| Same for everyone, changes on deploy | prerendered (default) |
| Same for everyone except a small personalised block | prerendered + `server:defer` island |
| Different per user or per request throughout | `prerender = false` |
| Mostly dynamic app | `output: 'server'` and opt pages back in with `prerender = true` |

Server islands and `prerender = false` both need an adapter. Props to a server island are
encrypted into the URL; keep them small.

## Actions, env and images

```ts
// src/actions/index.ts
import { defineAction, ActionError } from "astro:actions";
import { z } from "astro/zod";

export const server = {
  subscribe: defineAction({
    accept: "form",
    input: z.object({ email: z.email() }),
    handler: async ({ email }, ctx) => {
      if (await isRateLimited(ctx.clientAddress)) throw new ActionError({ code: "TOO_MANY_REQUESTS" });
      await addSubscriber(email);
      return { ok: true };
    },
  }),
};
```

- Call from a form (`<form method="POST" action={actions.subscribe}>`) on an on-demand page,
  or from client code with `const { data, error } = await actions.subscribe(formData)`.
- Declare env vars in `astro.config.mjs` with `env.schema` and `envField` (`context:
  'server', access: 'secret'`), then import from `astro:env/server`. Secrets never go in
  `PUBLIC_*` vars.
- Use `<Image />` / `<Picture />` from `astro:assets` with local imports or `image()`
  schema fields; remote images need `image.domains` or `image.remotePatterns` in config.
  Always set `alt`.
- Page transitions: `<ClientRouter />` from `astro:transitions` (the old
  `<ViewTransitions />` name is removed in v6).

## Adapters

```bash
npx astro add node      # or vercel, netlify, cloudflare; needs network
```

`@astrojs/node` needs `mode: 'standalone'` (own server) or `'middleware'` (inside
Express/Fastify). Adding or switching an adapter edits config; deploying is
outward-facing, so build locally and ask before any deploy command.

## Upgrading to Astro 6

```
- [ ] Node 22.12+ locally and in CI
- [ ] npx @astrojs/upgrade                       (needs network)
- [ ] Move src/content/config.ts to src/content.config.ts with loaders; slug -> id,
      entry.render() -> render(entry), getEntryBySlug -> getEntry
- [ ] z from astro/zod; z.string().email() -> z.email(); check .default() types
- [ ] <ViewTransitions /> -> <ClientRouter />; Astro.glob -> import.meta.glob
- [ ] Bump adapters to their matching major; re-read Cloudflare adapter notes
- [ ] astro check && astro build; diff the dist/ route list against before
```

## Verification

```bash
npx astro check            # types, collection schemas, .astro templates
npx astro build && npx astro preview
```

- Inspect `dist/`: static pages exist as HTML; count JS files and confirm pages without
  islands ship none.
- Lighthouse or DevTools Network on a key page: only the islands you intended hydrate.
- Introduce an invalid frontmatter value in a scratch copy; the build must fail with the
  field name.

## Output

Report collections and their schemas, pages and their render strategy (static,
on-demand, server island), islands with directives, required env vars, and the adapter.
