# Playwright in CI and at scale

Read this when wiring Playwright into a pipeline, sharding a slow suite, or isolating
users across parallel workers.

## GitHub Actions with sharding and merged report

```yaml
name: e2e
on: [pull_request]
jobs:
  e2e:
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        shard: [1/4, 2/4, 3/4, 4/4]
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: 22, cache: npm }
      - run: npm ci
      - run: npx playwright install --with-deps chromium
      - run: npx playwright test --shard=${{ matrix.shard }}
        env:
          E2E_USER: ${{ secrets.E2E_USER }}
          E2E_PASSWORD: ${{ secrets.E2E_PASSWORD }}
      - uses: actions/upload-artifact@v4
        if: ${{ !cancelled() }}
        with:
          name: blob-report-${{ strategy.job-index }}
          path: blob-report
          retention-days: 3

  merge-report:
    if: ${{ !cancelled() }}
    needs: [e2e]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with: { node-version: 22, cache: npm }
      - run: npm ci
      - uses: actions/download-artifact@v4
        with:
          path: all-blob-reports
          pattern: blob-report-*
          merge-multiple: true
      - run: npx playwright merge-reports --reporter html ./all-blob-reports
      - uses: actions/upload-artifact@v4
        with: { name: html-report, path: playwright-report, retention-days: 14 }
```

- Sharding splits by test (with `fullyParallel: true`) or by file (without). Without
  `fullyParallel`, one huge spec file pins a shard; split large files.
- The `blob` reporter must be configured for sharded runs (see the config in SKILL.md).
- Upload artifacts with `!cancelled()` so failed shards still publish traces.

## Docker for parity

Run tests inside the official image whose tag matches the installed
`@playwright/test` version, e.g. `mcr.microsoft.com/playwright:v<version>-noble`.
A mismatch between the package version and the image's browsers fails at launch.
Use the image when local and CI rendering must match, and always for screenshot tests.

## Caching browsers

Caching `~/.cache/ms-playwright` keyed on the Playwright version saves download time,
but system dependencies still need `install-deps` on fresh runners. Many teams skip the
cache and use the container image instead.

## One account per worker

When tests mutate user state (cart, settings), a shared storage state causes collisions
under parallel workers. Use a worker-scoped fixture:

```ts
import { test as base, type BrowserContext } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

export const test = base.extend<{}, { workerStorageState: string }>({
  storageState: ({ workerStorageState }, use) => use(workerStorageState),

  workerStorageState: [
    async ({ browser }, use) => {
      const id = test.info().parallelIndex;
      const file = path.resolve(test.info().project.outputDir, `.auth/${id}.json`);
      if (!fs.existsSync(file)) {
        const page = await browser.newPage({ storageState: undefined });
        const account = await createTestAccount(`e2e-worker-${id}`); // your API helper
        await page.goto("/login");
        await page.getByLabel("Email").fill(account.email);
        await page.getByLabel("Password").fill(account.password);
        await page.getByRole("button", { name: "Sign in" }).click();
        await page.waitForURL("/dashboard");
        await page.context().storageState({ path: file });
        await page.close();
      }
      await use(file);
    },
    { scope: "worker" },
  ],
});
```

`parallelIndex` is stable per worker slot, so accounts are reused across restarts.

## Flake budget

- Track the "flaky" count from the report per run. A test that is flaky twice in a week
  gets fixed or quarantined with `test.fixme()` plus a ticket, not left on retries.
- `--fail-on-flaky-tests` turns any flaky pass into a failure; use it on the main branch
  once the suite is clean.
- `--only-changed=origin/main` runs specs affected by changed files on PRs; keep a full
  run on main.

## Preview environments

Point `BASE_URL` at the preview deployment and drop `webServer` for that job. Wait for
the deployment's health endpoint before starting tests; do not rely on retries for a
cold start.
