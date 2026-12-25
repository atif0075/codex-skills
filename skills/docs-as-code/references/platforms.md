# Platform notes: Docusaurus, Starlight, Mintlify, MkDocs

Read only the section for the platform in use. Versions move quickly; check the project's
lockfile and the platform's release notes before copying a config key, and prefer the
pinned version in `package.json` over `@latest`.

## Docusaurus 3

Scaffold (network): `npx create-docusaurus@latest website classic --typescript`

Key config in `docusaurus.config.ts`:

```ts
import type { Config } from '@docusaurus/types';

const config: Config = {
  title: 'Acme Docs',
  url: 'https://docs.acme.dev',
  baseUrl: '/',
  onBrokenLinks: 'throw',
  onBrokenAnchors: 'throw',
  markdown: {
    format: 'detect',              // .md parsed as CommonMark, .mdx as MDX
    hooks: { onBrokenMarkdownLinks: 'throw' },
  },
  presets: [
    ['classic', {
      docs: {
        routeBasePath: '/',          // docs-only site
        sidebarPath: './sidebars.ts',
        editUrl: 'https://github.com/acme/acme/edit/main/website/',
        versions: { current: { label: 'Next', banner: 'unreleased' } },
      },
      blog: false,
    }],
  ],
};
export default config;
```

- Older 3.x releases accept `onBrokenMarkdownLinks` at the top level; recent 3.x versions
  deprecate that in favour of `markdown.hooks.onBrokenMarkdownLinks`. Use whichever the
  installed version documents; the build warns if you pick the deprecated one.
- `markdown.format: 'detect'` avoids MDX parsing errors in plain `.md` files that contain
  `<` or `{`.
- Versioning: `npm run docusaurus docs:version 2.0` copies `docs/` to
  `versioned_docs/version-2.0/` and the sidebar to `versioned_sidebars/`. Edits to old
  versions go in those folders, not in `docs/`.
- Redirects: `@docusaurus/plugin-client-redirects` with `redirects: [{ from, to }]`.
  Client-side only; set server redirects too if the host supports them.
- Search: Algolia DocSearch (apply for the free program for open source) or a local
  search plugin for private or small sites.
- Build output: `build/`. Preview locally with `npm run serve`.

## Astro Starlight

Scaffold (network): `npm create astro@latest -- --template starlight`

```js
// astro.config.mjs
import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';
import starlightLinksValidator from 'starlight-links-validator';

export default defineConfig({
  site: 'https://docs.acme.dev',
  integrations: [
    starlight({
      title: 'Acme Docs',
      editLink: { baseUrl: 'https://github.com/acme/acme/edit/main/' },
      plugins: [starlightLinksValidator()],
      sidebar: [
        { label: 'Start here', items: ['getting-started', 'installation'] },
        { label: 'Guides', autogenerate: { directory: 'guides' } },
        { label: 'Reference', autogenerate: { directory: 'reference' } },
      ],
    }),
  ],
});
```

```ts
// src/content.config.ts
import { defineCollection } from 'astro:content';
import { docsLoader } from '@astrojs/starlight/loaders';
import { docsSchema } from '@astrojs/starlight/schema';

export const collections = {
  docs: defineCollection({ loader: docsLoader(), schema: docsSchema() }),
};
```

- Content lives in `src/content/docs/`; the file path is the URL.
- Search: Pagefind runs at build time, nothing to configure. It only indexes the built
  site, so `astro dev` shows no search results; test with `astro build && astro preview`.
- `starlight-links-validator` (community plugin, install it) fails the build on broken
  internal links and anchors.
- Versioning: none built in. Options are a community plugin, separate deployments per
  major on subdomains, or a single latest site.
- Redirects: `redirects` in `astro.config.mjs` (Astro core).
- Build output: `dist/`.

## Mintlify

Install the CLI (network): `npm i -g mint`. The older `mintlify` package name is legacy.

```bash
mint dev             # local preview at localhost:3000
mint broken-links    # internal link check; run from the folder containing docs.json
```

`docs.json` replaced `mint.json` as the config file. Minimal shape:

```json
{
  "$schema": "https://mintlify.com/docs.json",
  "theme": "mint",
  "name": "Acme",
  "colors": { "primary": "#0F766E" },
  "navigation": {
    "groups": [
      { "group": "Get started", "pages": ["index", "quickstart"] },
      { "group": "API reference", "openapi": "openapi.json" }
    ]
  }
}
```

- Pages are `.mdx` with frontmatter (`title`, `description`). Page paths in `navigation`
  omit the extension.
- OpenAPI: point a group or tab at the spec to generate endpoint pages with a playground.
  Pair with the api-documentation skill for spec quality.
- Versions: `navigation.versions` arrays, each with its own groups.
- Deployment happens through Mintlify's GitHub app on push; CI in your repo should still
  run `mint broken-links` on PRs. A folder with a Python `.venv` inside the docs root can
  confuse the CLI; keep docs in their own directory.
- Some features (custom domains on certain plans, analytics, AI assistant) depend on the
  paid tier. Confirm with the user before relying on them.

## MkDocs (escape hatch)

For Python projects already using it:

```bash
pip install mkdocs-material          # or the project's pinned docs requirements
mkdocs serve
mkdocs build --strict                # warnings (broken links, missing nav files) fail the build
```

- `validation:` options in `mkdocs.yml` (MkDocs 1.6+) control how strictly links, anchors
  and nav entries are checked.
- Versioning with `mike` (`mike deploy 2.0 latest --update-aliases`) publishes each
  version to a `gh-pages` branch; this pushes to the remote, so confirm before running it.
- Check the current maintenance status of the theme you rely on before starting a new
  site on it; prefer the platforms above for greenfield projects.
