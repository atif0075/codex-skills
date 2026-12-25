# Publishing channels

Read in Phase 5. Every command here changes something visible; run them after review, or let
CI run them with a draft or preview step.

## CHANGELOG.md

```bash
python3 scripts/release_notes.py --from v1.8.0 --to v1.9.0 --prs prs.json \
  --audience developer --version 1.9.0 --prepend CHANGELOG.md            # dry run: prints the section
python3 scripts/release_notes.py ... --prepend CHANGELOG.md --write      # writes
git diff CHANGELOG.md
```

`--prepend` keeps the file's top `# Title` and any intro paragraphs, then inserts the new
section before the first `## ` heading. Commit the change in the release PR, not directly to
the default branch.

## GitHub Releases

```bash
gh release create v1.9.0 --draft --title "v1.9.0" --notes-file notes-customer.md
gh release edit v1.9.0 --draft=false          # after review, by the release owner
gh release view v1.9.0 --web
```

GitHub's built-in generator (`gh release create v1.9.0 --generate-notes`) uses
`.github/release.yml` to group PRs by label:

```yaml
# .github/release.yml
changelog:
  exclude:
    labels: [skip-changelog, no-release-note]
    authors: [dependabot, renovate]
  categories:
    - title: Breaking changes
      labels: [breaking-change]
    - title: New features
      labels: [type:feature, enhancement]
    - title: Bug fixes
      labels: [type:bug, bug]
    - title: Other changes
      labels: ["*"]
```

It lists PR titles, which suits a developer audience. Use it for developer notes if the team
prefers, and this pipeline for customer and JSON outputs. Do not use both for the same text.

## GitLab Releases

```bash
glab release create v1.9.0 --notes-file notes-customer.md --name "v1.9.0"
```

## Docs site changelog

| Docs tool | How |
|---|---|
| Docusaurus | Add `changelog/2026-10-28-v1-9-0.md` with front matter (`title`, `date`) under a blog-type plugin instance, or append to a `changelog.md` page |
| Mintlify | Add an `<Update label="v1.9.0" description="2026-10-28">` block to the changelog page |
| MkDocs | Prepend to `docs/changelog.md` |
| Static site with data files | Commit `whats-new.json` to the data directory and render it |

Generate the file in CI and open a PR in the docs repo rather than pushing directly:

```bash
gh pr create --repo org/docs --head release-notes/v1.9.0 --title "Changelog: v1.9.0" --body "Generated from v1.8.0..v1.9.0"
```

## In-app "what's new"

Publish `whats-new.json` as a release asset or to the app's CDN/config service. The app
fetches it, filters by the user's current version, and shows unseen items. Keep the contract
in `references/rewrite-rules.md` stable; add fields, never rename.

## RSS / Atom

Many customers subscribe to changelogs. Docusaurus blog instances emit feeds; for static
sites, generate an Atom feed from `whats-new.json` at build time.

## Announcements

Email, blog posts and social posts are drafted from the customer notes. Hand off to
`$changelog-to-announcement` for drafting; the user reviews and sends.

## Rollback

If a release is pulled, mark the GitHub Release as pre-release or delete the draft, revert the
CHANGELOG commit, and remove the version from the JSON feed. Keep the tag unless the release
owner decides otherwise.
