# Codex skills

892 free, MIT-licensed Agent Skills for [OpenAI Codex](https://developers.openai.com/codex/skills). Each is one `SKILL.md` playbook for one job, with a workflow, real commands, known pitfalls and a way to check the result.

Browse them with full documentation at **[codexskills.dev](https://codexskills.dev/)**.

## Install

Pick the skills you need rather than the whole folder: Codex reads every installed skill's name and description.

```bash
# One or more skills, for every project on this machine
curl -fsSL https://codexskills.dev/install.sh | sh -s -- systematic-debugging code-review

# Into the current repository's .agents/skills/, to commit for your team
curl -fsSL https://codexskills.dev/install.sh | sh -s -- --project code-review
```

Or copy a folder from [`skills/`](skills/) into `~/.agents/skills/` or your repository's `.agents/skills/`. Run `/skills` in Codex to check it loaded.

New to this? Read [how to install Codex skills](https://codexskills.dev/guides/install-codex-skills/) or [write your first one](https://codexskills.dev/guides/write-your-first-codex-skill/).

## Skills

- [Codex Mastery](#codex-mastery) (34)
- [Engineering Workflow](#engineering-workflow) (44)
- [Frontend](#frontend) (51)
- [Backend & APIs](#backend--apis) (52)
- [Languages](#languages) (44)
- [Mobile & Desktop](#mobile--desktop) (28)
- [Databases](#databases) (38)
- [Data & Analytics](#data--analytics) (34)
- [AI & LLM Engineering](#ai--llm-engineering) (53)
- [DevOps & Infrastructure](#devops--infrastructure) (41)
- [Cloud Platforms](#cloud-platforms) (39)
- [Security](#security) (45)
- [Testing & QA](#testing--qa) (32)
- [Performance](#performance) (20)
- [Architecture](#architecture) (26)
- [Documents & Office](#documents--office) (31)
- [Design & UX](#design--ux) (30)
- [Writing & Docs](#writing--docs) (25)
- [Growth & SEO](#growth--seo) (33)
- [Product Management](#product-management) (22)
- [Research](#research) (15)
- [Integrations](#integrations) (38)
- [Automation & Scripting](#automation--scripting) (26)
- [Game Development](#game-development) (20)
- [Embedded & IoT](#embedded--iot) (15)
- [Web3 & Smart Contracts](#web3--smart-contracts) (14)
- [Observability & SRE](#observability--sre) (21)
- [Business & Operations](#business--operations) (21)

### Codex Mastery

Skills about Codex itself: writing AGENTS.md files that keep the agent on your conventions, tuning config.toml profiles, choosing sandbox and approval modes, wiring MCP servers, running codex exec in CI, authoring and packaging new skills, and keeping long or parallel sessions productive. Install these first if you want Codex to configure and extend itself well.

| Skill | What it does | Docs |
|---|---|---|
| [`agent-handoff-notes`](skills/agent-handoff-notes/SKILL.md) | Long tasks that survive any context reset | [page](https://codexskills.dev/skills/codex/agent-handoff-notes/) |
| [`agentic-pr-workflow`](skills/agentic-pr-workflow/SKILL.md) | Agent PRs with evidence, not just claims | [page](https://codexskills.dev/skills/codex/agentic-pr-workflow/) |
| [`agents-md-authoring`](skills/agents-md-authoring/SKILL.md) | Short, verified project rules Codex follows | [page](https://codexskills.dev/skills/codex/agents-md-authoring/) |
| [`agents-md-monorepo`](skills/agents-md-monorepo/SKILL.md) | Root rules once, package rules where they apply | [page](https://codexskills.dev/skills/codex/agents-md-monorepo/) |
| [`codex-cloud-environments`](skills/codex-cloud-environments/SKILL.md) | Cloud tasks that start ready to run tests | [page](https://codexskills.dev/skills/codex/codex-cloud-environments/) |
| [`codex-code-review`](skills/codex-code-review/SKILL.md) | Few findings, each one verified | [page](https://codexskills.dev/skills/codex/codex-code-review/) |
| [`codex-config-toml`](skills/codex-config-toml/SKILL.md) | Every setting in the right layer, verified | [page](https://codexskills.dev/skills/codex/codex-config-toml/) |
| [`codex-context-budget`](skills/codex-context-budget/SKILL.md) | Spend the context window on the task, not the preamble | [page](https://codexskills.dev/skills/codex/codex-context-budget/) |
| [`codex-cost-control`](skills/codex-cost-control/SKILL.md) | Know tokens per task, then cut the waste | [page](https://codexskills.dev/skills/codex/codex-cost-control/) |
| [`codex-custom-prompts`](skills/codex-custom-prompts/SKILL.md) | Turn repeated requests into one-word commands | [page](https://codexskills.dev/skills/codex/codex-custom-prompts/) |
| [`codex-exec-ci`](skills/codex-exec-ci/SKILL.md) | Headless Codex runs you can gate and audit | [page](https://codexskills.dev/skills/codex/codex-exec-ci/) |
| [`codex-github-action`](skills/codex-github-action/SKILL.md) | Codex in workflows without leaking the key | [page](https://codexskills.dev/skills/codex/codex-github-action/) |
| [`codex-ide-extension`](skills/codex-ide-extension/SKILL.md) | Hand Codex the code you are already looking at | [page](https://codexskills.dev/skills/codex/codex-ide-extension/) |
| [`codex-mcp-servers`](skills/codex-mcp-servers/SKILL.md) | Connect tools to Codex, scoped and debuggable | [page](https://codexskills.dev/skills/codex/codex-mcp-servers/) |
| [`codex-migration-guide`](skills/codex-migration-guide/SKILL.md) | Bring your agent setup over without losing rules | [page](https://codexskills.dev/skills/codex/codex-migration-guide/) |
| [`codex-model-selection`](skills/codex-model-selection/SKILL.md) | The lightest model and effort that still passes | [page](https://codexskills.dev/skills/codex/codex-model-selection/) |
| [`codex-output-schemas`](skills/codex-output-schemas/SKILL.md) | JSON results your pipeline can actually trust | [page](https://codexskills.dev/skills/codex/codex-output-schemas/) |
| [`codex-parallel-worktrees`](skills/codex-parallel-worktrees/SKILL.md) | One checkout per agent, zero collisions | [page](https://codexskills.dev/skills/codex/codex-parallel-worktrees/) |
| [`codex-plugin-packaging`](skills/codex-plugin-packaging/SKILL.md) | Ship skills and MCP servers as one install | [page](https://codexskills.dev/skills/codex/codex-plugin-packaging/) |
| [`codex-profiles`](skills/codex-profiles/SKILL.md) | Switch Codex presets with one flag | [page](https://codexskills.dev/skills/codex/codex-profiles/) |
| [`codex-prompting-patterns`](skills/codex-prompting-patterns/SKILL.md) | Outcome, context, limits, proof: one pass | [page](https://codexskills.dev/skills/codex/codex-prompting-patterns/) |
| [`codex-sandbox-approvals`](skills/codex-sandbox-approvals/SKILL.md) | The narrowest boundary that still finishes the job | [page](https://codexskills.dev/skills/codex/codex-sandbox-approvals/) |
| [`codex-sdk-automation`](skills/codex-sdk-automation/SKILL.md) | Drive Codex from TypeScript with real guardrails | [page](https://codexskills.dev/skills/codex/codex-sdk-automation/) |
| [`codex-security-hardening`](skills/codex-security-hardening/SKILL.md) | Least privilege for your coding agent | [page](https://codexskills.dev/skills/codex/codex-security-hardening/) |
| [`codex-session-resume`](skills/codex-session-resume/SKILL.md) | Pick up exactly where the last run stopped | [page](https://codexskills.dev/skills/codex/codex-session-resume/) |
| [`codex-task-decomposition`](skills/codex-task-decomposition/SKILL.md) | Big changes as small, green, reviewable steps | [page](https://codexskills.dev/skills/codex/codex-task-decomposition/) |
| [`codex-team-rollout`](skills/codex-team-rollout/SKILL.md) | Same rules and guardrails for every engineer | [page](https://codexskills.dev/skills/codex/codex-team-rollout/) |
| [`codex-troubleshooting`](skills/codex-troubleshooting/SKILL.md) | From cryptic Codex error to named root cause | [page](https://codexskills.dev/skills/codex/codex-troubleshooting/) |
| [`long-running-agent-tasks`](skills/long-running-agent-tasks/SKILL.md) | Hours of autonomy, milestone by verified milestone | [page](https://codexskills.dev/skills/codex/long-running-agent-tasks/) |
| [`mcp-server-builder`](skills/mcp-server-builder/SKILL.md) | Tools an agent picks right the first time | [page](https://codexskills.dev/skills/codex/mcp-server-builder/) |
| [`skill-authoring`](skills/skill-authoring/SKILL.md) | From repeated prompt to a skill that triggers | [page](https://codexskills.dev/skills/codex/skill-authoring/) |
| [`skill-description-tuning`](skills/skill-description-tuning/SKILL.md) | Make skills fire on cue, and only then | [page](https://codexskills.dev/skills/codex/skill-description-tuning/) |
| [`skill-evals`](skills/skill-evals/SKILL.md) | Prove a skill triggers when it should, and only then | [page](https://codexskills.dev/skills/codex/skill-evals/) |
| [`skill-scripts-packaging`](skills/skill-scripts-packaging/SKILL.md) | Helper scripts and files that earn their place | [page](https://codexskills.dev/skills/codex/skill-scripts-packaging/) |

### Engineering Workflow

Skills that shape how Codex works rather than what it builds: reproducing bugs before patching, test-driven loops, atomic commits and Conventional Commits, pull requests reviewers can approve, code review with severity labels, safe refactors, dependency upgrades, git history repair, codemods and onboarding into an unfamiliar codebase.

| Skill | What it does | Docs |
|---|---|---|
| [`biome-setup`](skills/biome-setup/SKILL.md) | Swap ESLint and Prettier for Biome, knowing what you lose | [page](https://codexskills.dev/skills/workflow/biome-setup/) |
| [`changelog-writing`](skills/changelog-writing/SKILL.md) | Entries users can act on, not commit subjects | [page](https://codexskills.dev/skills/workflow/changelog-writing/) |
| [`code-archaeology`](skills/code-archaeology/SKILL.md) | Find the commit, PR and reason behind any line | [category](https://codexskills.dev/skills/workflow/) |
| [`code-comments`](skills/code-comments/SKILL.md) | Keep the why, delete the what | [category](https://codexskills.dev/skills/workflow/) |
| [`code-review`](skills/code-review/SKILL.md) | Find the 3 a.m. bug before the naming nits | [page](https://codexskills.dev/skills/workflow/code-review/) |
| [`codebase-onboarding`](skills/codebase-onboarding/SKILL.md) | Answer how this repo works with file paths, not guesses | [page](https://codexskills.dev/skills/workflow/codebase-onboarding/) |
| [`codemods`](skills/codemods/SKILL.md) | Change 500 files with code you can rerun | [category](https://codexskills.dev/skills/workflow/) |
| [`codeowners-setup`](skills/codeowners-setup/SKILL.md) | Route every PR to the team that owns the code | [page](https://codexskills.dev/skills/workflow/codeowners-setup/) |
| [`conventional-commits`](skills/conventional-commits/SKILL.md) | Commit types your release tooling can trust | [page](https://codexskills.dev/skills/workflow/conventional-commits/) |
| [`dead-code-removal`](skills/dead-code-removal/SKILL.md) | Delete unused code with evidence, not hope | [page](https://codexskills.dev/skills/workflow/dead-code-removal/) |
| [`dependency-upgrades`](skills/dependency-upgrades/SKILL.md) | One major at a time, changelog read first | [page](https://codexskills.dev/skills/workflow/dependency-upgrades/) |
| [`engineering-handbook-generator`](skills/engineering-handbook-generator/SKILL.md) | A handbook built from your repo and real practice, with a drift check in CI | [category](https://codexskills.dev/skills/workflow/) |
| [`error-handling-patterns`](skills/error-handling-patterns/SKILL.md) | Typed errors, one boundary, nothing swallowed | [page](https://codexskills.dev/skills/workflow/error-handling-patterns/) |
| [`eslint-setup`](skills/eslint-setup/SKILL.md) | Flat config that lints the files you think it does | [page](https://codexskills.dev/skills/workflow/eslint-setup/) |
| [`feature-flag-cleanup-program`](skills/feature-flag-cleanup-program/SKILL.md) | Stale feature flags found, removed safely, and kept from piling up again | [category](https://codexskills.dev/skills/workflow/) |
| [`feature-flags`](skills/feature-flags/SKILL.md) | Ship dark, roll out slowly, delete the flag after | [category](https://codexskills.dev/skills/workflow/) |
| [`git-bisect`](skills/git-bisect/SKILL.md) | Name the commit that broke it, in log2(n) runs | [category](https://codexskills.dev/skills/workflow/) |
| [`git-commit-hygiene`](skills/git-commit-hygiene/SKILL.md) | Atomic commits a reviewer can read in order | [page](https://codexskills.dev/skills/workflow/git-commit-hygiene/) |
| [`git-history-surgery`](skills/git-history-surgery/SKILL.md) | Rewrite history with a backup and a proof | [page](https://codexskills.dev/skills/workflow/git-history-surgery/) |
| [`git-worktrees`](skills/git-worktrees/SKILL.md) | Two branches checked out at once, no stashing | [category](https://codexskills.dev/skills/workflow/) |
| [`hotfix-process`](skills/hotfix-process/SKILL.md) | Smallest safe fix, from the deployed tag, ported everywhere | [page](https://codexskills.dev/skills/workflow/hotfix-process/) |
| [`implementation-planning`](skills/implementation-planning/SKILL.md) | A plan grounded in real files, approved before coding | [page](https://codexskills.dev/skills/workflow/implementation-planning/) |
| [`legacy-code-characterization`](skills/legacy-code-characterization/SKILL.md) | Pin what old code does before you touch it | [category](https://codexskills.dev/skills/workflow/) |
| [`merge-conflict-resolution`](skills/merge-conflict-resolution/SKILL.md) | Keep both intents, not just one side's text | [category](https://codexskills.dev/skills/workflow/) |
| [`minimal-repro-cases`](skills/minimal-repro-cases/SKILL.md) | Shrink any bug to one file a maintainer will run | [category](https://codexskills.dev/skills/workflow/) |
| [`monorepo-tooling`](skills/monorepo-tooling/SKILL.md) | Cache hits you can trust, CI that builds only what changed | [category](https://codexskills.dev/skills/workflow/) |
| [`naming-conventions`](skills/naming-conventions/SKILL.md) | Names a reader can predict without opening the file | [page](https://codexskills.dev/skills/workflow/naming-conventions/) |
| [`pre-commit-hooks`](skills/pre-commit-hooks/SKILL.md) | Hooks that fix staged files in seconds, not minutes | [category](https://codexskills.dev/skills/workflow/) |
| [`pull-request-writing`](skills/pull-request-writing/SKILL.md) | PR descriptions reviewers can approve fast | [page](https://codexskills.dev/skills/workflow/pull-request-writing/) |
| [`regex-crafting`](skills/regex-crafting/SKILL.md) | Regexes with test tables and no catastrophic backtracking | [category](https://codexskills.dev/skills/workflow/) |
| [`release-management`](skills/release-management/SKILL.md) | Tag the tested commit and write rollback first | [category](https://codexskills.dev/skills/workflow/) |
| [`release-notes-pipeline`](skills/release-notes-pipeline/SKILL.md) | Readable release notes for every audience, generated and checked in CI | [category](https://codexskills.dev/skills/workflow/) |
| [`review-feedback-response`](skills/review-feedback-response/SKILL.md) | Close every thread, open no new ones | [page](https://codexskills.dev/skills/workflow/review-feedback-response/) |
| [`root-cause-analysis`](skills/root-cause-analysis/SKILL.md) | Five whys that branch, and actions that bite | [category](https://codexskills.dev/skills/workflow/) |
| [`ruff-setup`](skills/ruff-setup/SKILL.md) | One pinned Ruff in place of flake8, Black and isort | [page](https://codexskills.dev/skills/workflow/ruff-setup/) |
| [`safe-refactoring`](skills/safe-refactoring/SKILL.md) | Small green steps, zero behaviour change | [page](https://codexskills.dev/skills/workflow/safe-refactoring/) |
| [`semantic-versioning`](skills/semantic-versioning/SKILL.md) | Major, minor or patch, decided against the real API | [page](https://codexskills.dev/skills/workflow/semantic-versioning/) |
| [`spec-to-code`](skills/spec-to-code/SKILL.md) | Every requirement traced to code and a test | [category](https://codexskills.dev/skills/workflow/) |
| [`stacked-pull-requests`](skills/stacked-pull-requests/SKILL.md) | Small dependent PRs that merge bottom-up cleanly | [page](https://codexskills.dev/skills/workflow/stacked-pull-requests/) |
| [`systematic-debugging`](skills/systematic-debugging/SKILL.md) | Explain the bug before you change a line | [page](https://codexskills.dev/skills/workflow/systematic-debugging/) |
| [`tech-debt-ledger`](skills/tech-debt-ledger/SKILL.md) | Turn tech debt complaints into a ranked, evidence-backed plan leaders can fund | [category](https://codexskills.dev/skills/workflow/) |
| [`technical-debt-triage`](skills/technical-debt-triage/SKILL.md) | Rank debt by the interest it charges every month | [category](https://codexskills.dev/skills/workflow/) |
| [`test-driven-development`](skills/test-driven-development/SKILL.md) | See it fail for the right reason, then pass | [page](https://codexskills.dev/skills/workflow/test-driven-development/) |
| [`trunk-based-development`](skills/trunk-based-development/SKILL.md) | Merge daily, keep main releasable, revert first | [category](https://codexskills.dev/skills/workflow/) |

### Frontend

Skills that encode current frontend practice: React 19 and Server Components, the Next.js App Router and its caching model, TanStack, Vue 3 and Nuxt 4, Svelte 5 runes, Angular signals, Astro, Tailwind CSS v4, modern CSS layout and animation, Three.js, accessibility audits against WCAG 2.2 and the tooling that ships it all.

| Skill | What it does | Docs |
|---|---|---|
| [`angular-signals`](skills/angular-signals/SKILL.md) | Computed over effects, ready for zoneless | [page](https://codexskills.dev/skills/frontend/angular-signals/) |
| [`angular-standalone-migration`](skills/angular-standalone-migration/SKILL.md) | Retire NgModules one green build at a time | [category](https://codexskills.dev/skills/frontend/) |
| [`aria-patterns`](skills/aria-patterns/SKILL.md) | Widgets screen readers announce correctly | [category](https://codexskills.dev/skills/frontend/) |
| [`astro-sites`](skills/astro-sites/SKILL.md) | Static by default, islands only where they earn it | [category](https://codexskills.dev/skills/frontend/) |
| [`browser-storage`](skills/browser-storage/SKILL.md) | The right store for every byte you keep client-side | [category](https://codexskills.dev/skills/frontend/) |
| [`chrome-extensions`](skills/chrome-extensions/SKILL.md) | Manifest V3 extensions that survive the service worker | [category](https://codexskills.dev/skills/frontend/) |
| [`css-animations`](skills/css-animations/SKILL.md) | Smooth motion with zero JavaScript | [category](https://codexskills.dev/skills/frontend/) |
| [`css-architecture`](skills/css-architecture/SKILL.md) | Let layers decide the cascade, not selector weight | [category](https://codexskills.dev/skills/frontend/) |
| [`d3-visualizations`](skills/d3-visualizations/SKILL.md) | Bespoke charts with honest scales and keyed joins | [category](https://codexskills.dev/skills/frontend/) |
| [`frontend-error-handling`](skills/frontend-error-handling/SKILL.md) | No white screens, no silent failures, no retry storms | [category](https://codexskills.dev/skills/frontend/) |
| [`frontend-i18n`](skills/frontend-i18n/SKILL.md) | Plurals, RTL and locale URLs done properly | [category](https://codexskills.dev/skills/frontend/) |
| [`gsap-animations`](skills/gsap-animations/SKILL.md) | Scroll storytelling without leaks or jank | [category](https://codexskills.dev/skills/frontend/) |
| [`htmx-patterns`](skills/htmx-patterns/SKILL.md) | Server-rendered interactivity without a SPA | [category](https://codexskills.dev/skills/frontend/) |
| [`lit-web-components`](skills/lit-web-components/SKILL.md) | Custom elements that work in every framework | [category](https://codexskills.dev/skills/frontend/) |
| [`micro-frontends`](skills/micro-frontends/SKILL.md) | Split the frontend only when teams truly need it | [category](https://codexskills.dev/skills/frontend/) |
| [`modern-css-layout`](skills/modern-css-layout/SKILL.md) | Components that fit any slot, pages that never overflow | [page](https://codexskills.dev/skills/frontend/modern-css-layout/) |
| [`motion-animations`](skills/motion-animations/SKILL.md) | Exit animations that actually play | [page](https://codexskills.dev/skills/frontend/motion-animations/) |
| [`nextjs-app-router`](skills/nextjs-app-router/SKILL.md) | Folders, boundaries and handlers that behave as expected | [page](https://codexskills.dev/skills/frontend/nextjs-app-router/) |
| [`nextjs-caching`](skills/nextjs-caching/SKILL.md) | Every cached value gets a lifetime, a tag and an owner | [page](https://codexskills.dev/skills/frontend/nextjs-caching/) |
| [`nextjs-pages-to-app-migration`](skills/nextjs-pages-to-app-migration/SKILL.md) | Move route by route and ship after each one | [category](https://codexskills.dev/skills/frontend/) |
| [`nextjs-server-actions`](skills/nextjs-server-actions/SKILL.md) | Treat every action as a public POST endpoint | [page](https://codexskills.dev/skills/frontend/nextjs-server-actions/) |
| [`nuxt-4`](skills/nuxt-4/SKILL.md) | Fetch once, render per route, hydrate clean | [page](https://codexskills.dev/skills/frontend/nuxt-4/) |
| [`pinia-state`](skills/pinia-state/SKILL.md) | Small stores, reactive reads, real tests | [category](https://codexskills.dev/skills/frontend/) |
| [`pwa-service-workers`](skills/pwa-service-workers/SKILL.md) | Installable, offline-ready, and safe to update | [category](https://codexskills.dev/skills/frontend/) |
| [`radix-ui`](skills/radix-ui/SKILL.md) | Accessible behavior, your own styling | [page](https://codexskills.dev/skills/frontend/radix-ui/) |
| [`react-19-patterns`](skills/react-19-patterns/SKILL.md) | Let Actions own pending, errors and reset | [page](https://codexskills.dev/skills/frontend/react-19-patterns/) |
| [`react-hook-form-zod`](skills/react-hook-form-zod/SKILL.md) | One schema, typed fields, errors on the right input | [category](https://codexskills.dev/skills/frontend/) |
| [`react-performance`](skills/react-performance/SKILL.md) | Profile the interaction, then fix the fan-out | [page](https://codexskills.dev/skills/frontend/react-performance/) |
| [`react-router-v7`](skills/react-router-v7/SKILL.md) | Loaders, actions and fetchers the framework way | [category](https://codexskills.dev/skills/frontend/) |
| [`react-server-components`](skills/react-server-components/SKILL.md) | Put the client boundary at the smallest leaf | [category](https://codexskills.dev/skills/frontend/) |
| [`react-three-fiber`](skills/react-three-fiber/SKILL.md) | 3D in React without re-rendering every frame | [category](https://codexskills.dev/skills/frontend/) |
| [`redux-toolkit`](skills/redux-toolkit/SKILL.md) | Slices, typed hooks and RTK Query without legacy boilerplate | [category](https://codexskills.dev/skills/frontend/) |
| [`responsive-images`](skills/responsive-images/SKILL.md) | The right bytes for every screen | [category](https://codexskills.dev/skills/frontend/) |
| [`shadcn-ui`](skills/shadcn-ui/SKILL.md) | Own your components, theme them with tokens | [page](https://codexskills.dev/skills/frontend/shadcn-ui/) |
| [`solidjs`](skills/solidjs/SKILL.md) | Run components once, update only what changed | [page](https://codexskills.dev/skills/frontend/solidjs/) |
| [`storybook-stories`](skills/storybook-stories/SKILL.md) | Stories that document and test every state | [category](https://codexskills.dev/skills/frontend/) |
| [`svelte-5-runes`](skills/svelte-5-runes/SKILL.md) | Derive state, reserve effects for the outside world | [category](https://codexskills.dev/skills/frontend/) |
| [`sveltekit`](skills/sveltekit/SKILL.md) | Server loads, real forms, the right adapter | [page](https://codexskills.dev/skills/frontend/sveltekit/) |
| [`tailwind-v4`](skills/tailwind-v4/SKILL.md) | Config in CSS, upgrade without visual drift | [page](https://codexskills.dev/skills/frontend/tailwind-v4/) |
| [`tanstack-query`](skills/tanstack-query/SKILL.md) | Exact keys, deliberate staleTime, honest mutations | [category](https://codexskills.dev/skills/frontend/) |
| [`tanstack-router`](skills/tanstack-router/SKILL.md) | URLs, search params and loaders that type-check | [category](https://codexskills.dev/skills/frontend/) |
| [`tanstack-start`](skills/tanstack-start/SKILL.md) | Server functions that validate, loaders that stay portable | [category](https://codexskills.dev/skills/frontend/) |
| [`threejs-scenes`](skills/threejs-scenes/SKILL.md) | Correct colors, steady frames, no GPU leaks | [page](https://codexskills.dev/skills/frontend/threejs-scenes/) |
| [`typescript-react-types`](skills/typescript-react-types/SKILL.md) | Props that reject misuse and never need a cast | [category](https://codexskills.dev/skills/frontend/) |
| [`view-transitions`](skills/view-transitions/SKILL.md) | Native page morphs that degrade cleanly | [category](https://codexskills.dev/skills/frontend/) |
| [`vite-config`](skills/vite-config/SKILL.md) | A vite.config.ts where every line earns its place | [category](https://codexskills.dev/skills/frontend/) |
| [`vue-3-composition`](skills/vue-3-composition/SKILL.md) | Script setup components that never lose reactivity | [page](https://codexskills.dev/skills/frontend/vue-3-composition/) |
| [`wcag-accessibility-audit`](skills/wcag-accessibility-audit/SKILL.md) | Findings mapped to criteria, with fixes | [page](https://codexskills.dev/skills/frontend/wcag-accessibility-audit/) |
| [`web-font-loading`](skills/web-font-loading/SKILL.md) | Fast fonts, zero layout shift on swap | [category](https://codexskills.dev/skills/frontend/) |
| [`webpack-to-vite`](skills/webpack-to-vite/SKILL.md) | Leave Create React App without breaking prod | [category](https://codexskills.dev/skills/frontend/) |
| [`zustand-state`](skills/zustand-state/SKILL.md) | Small stores, narrow selectors, versioned persistence | [category](https://codexskills.dev/skills/frontend/) |

### Backend & APIs

Skills for building services that behave under load: REST, GraphQL and gRPC design, OpenAPI-first workflows, idempotency, pagination and rate limits, webhooks in both directions, background jobs, realtime connections, authentication, and framework playbooks for Express, Fastify, NestJS, FastAPI, Django, Rails, Laravel, Spring Boot, Go, Axum and ASP.NET Core.

| Skill | What it does | Docs |
|---|---|---|
| [`api-pagination`](skills/api-pagination/SKILL.md) | Every row once, page 10,000 as fast as page 1 | [category](https://codexskills.dev/skills/backend/) |
| [`api-rate-limiting`](skills/api-rate-limiting/SKILL.md) | Fair limits that hold under concurrency | [category](https://codexskills.dev/skills/backend/) |
| [`api-versioning`](skills/api-versioning/SKILL.md) | Break APIs rarely, retire old versions on schedule | [page](https://codexskills.dev/skills/backend/api-versioning/) |
| [`api-versioning-deprecation-program`](skills/api-versioning-deprecation-program/SKILL.md) | Retire an old API version on schedule, with every consumer accounted for | [category](https://codexskills.dev/skills/backend/) |
| [`aspnet-core`](skills/aspnet-core/SKILL.md) | Typed results, honest DI lifetimes, lean EF Core | [category](https://codexskills.dev/skills/backend/) |
| [`auth-libraries`](skills/auth-libraries/SKILL.md) | Pick the right auth stack, then wire it safely | [page](https://codexskills.dev/skills/backend/auth-libraries/) |
| [`background-jobs`](skills/background-jobs/SKILL.md) | Jobs that survive retries, crashes and deploys | [page](https://codexskills.dev/skills/backend/background-jobs/) |
| [`bun-runtime`](skills/bun-runtime/SKILL.md) | Adopt Bun without surprise Node fallbacks | [category](https://codexskills.dev/skills/backend/) |
| [`cron-scheduling`](skills/cron-scheduling/SKILL.md) | Scheduled jobs that run once, on time, visibly | [category](https://codexskills.dev/skills/backend/) |
| [`deno-apps`](skills/deno-apps/SKILL.md) | Scoped permissions instead of -A everywhere | [category](https://codexskills.dev/skills/backend/) |
| [`django-apps`](skills/django-apps/SKILL.md) | Django apps with real constraints and safe settings | [page](https://codexskills.dev/skills/backend/django-apps/) |
| [`django-rest-framework`](skills/django-rest-framework/SKILL.md) | DRF endpoints scoped, paginated and N+1 free | [category](https://codexskills.dev/skills/backend/) |
| [`express-api`](skills/express-api/SKILL.md) | Express services with one error path and typed input | [category](https://codexskills.dev/skills/backend/) |
| [`fastapi-services`](skills/fastapi-services/SKILL.md) | Thin routes, typed dependencies, no blocked loop | [page](https://codexskills.dev/skills/backend/fastapi-services/) |
| [`fastify-api`](skills/fastify-api/SKILL.md) | Schema-first Fastify with deliberate encapsulation | [category](https://codexskills.dev/skills/backend/) |
| [`file-uploads`](skills/file-uploads/SKILL.md) | Size-capped, sniffed, scanned before anyone sees it | [category](https://codexskills.dev/skills/backend/) |
| [`flask-apps`](skills/flask-apps/SKILL.md) | From one app.py to a testable Flask factory | [category](https://codexskills.dev/skills/backend/) |
| [`full-text-search`](skills/full-text-search/SKILL.md) | Relevant results, an index that never drifts | [category](https://codexskills.dev/skills/backend/) |
| [`go-gin-api`](skills/go-gin-api/SKILL.md) | Bind, validate and abort the way Gin expects | [page](https://codexskills.dev/skills/backend/go-gin-api/) |
| [`go-http-services`](skills/go-http-services/SKILL.md) | Stdlib routing, real timeouts, clean shutdown | [category](https://codexskills.dev/skills/backend/) |
| [`graphql-federation`](skills/graphql-federation/SKILL.md) | One owner per field across every subgraph | [page](https://codexskills.dev/skills/backend/graphql-federation/) |
| [`graphql-resolvers`](skills/graphql-resolvers/SKILL.md) | Constant query counts and auth on every path | [category](https://codexskills.dev/skills/backend/) |
| [`graphql-schema-design`](skills/graphql-schema-design/SKILL.md) | Nullability, connections and typed errors on purpose | [category](https://codexskills.dev/skills/backend/) |
| [`grpc-services`](skills/grpc-services/SKILL.md) | Protos that evolve, calls that always have deadlines | [category](https://codexskills.dev/skills/backend/) |
| [`hono-edge-api`](skills/hono-edge-api/SKILL.md) | One typed Hono app for Workers, Bun, Deno and Node | [category](https://codexskills.dev/skills/backend/) |
| [`idempotency-keys`](skills/idempotency-keys/SKILL.md) | Retries that never double charge | [page](https://codexskills.dev/skills/backend/idempotency-keys/) |
| [`input-validation`](skills/input-validation/SKILL.md) | Parse untrusted data once, at the edge | [page](https://codexskills.dev/skills/backend/input-validation/) |
| [`jwt-auth`](skills/jwt-auth/SKILL.md) | Short-lived access, rotating refresh, no surprises | [category](https://codexskills.dev/skills/backend/) |
| [`ktor-server`](skills/ktor-server/SKILL.md) | Kotlin APIs with plugins that tests can swap | [category](https://codexskills.dev/skills/backend/) |
| [`laravel-apps`](skills/laravel-apps/SKILL.md) | Laravel 12 features with policies, strict models and queues | [page](https://codexskills.dev/skills/backend/laravel-apps/) |
| [`multi-tenancy`](skills/multi-tenancy/SKILL.md) | One customer never sees another's data | [category](https://codexskills.dev/skills/backend/) |
| [`nestjs-modules`](skills/nestjs-modules/SKILL.md) | Clean module graphs and DI that tests can swap | [category](https://codexskills.dev/skills/backend/) |
| [`node-streams`](skills/node-streams/SKILL.md) | Flat memory for files of any size | [category](https://codexskills.dev/skills/backend/) |
| [`oauth2-oidc`](skills/oauth2-oidc/SKILL.md) | SSO logins that validate every hop | [category](https://codexskills.dev/skills/backend/) |
| [`openapi-first`](skills/openapi-first/SKILL.md) | The spec leads, the server proves it matches | [page](https://codexskills.dev/skills/backend/openapi-first/) |
| [`phoenix-elixir`](skills/phoenix-elixir/SKILL.md) | Contexts, streams and PubSub without data leaks | [category](https://codexskills.dev/skills/backend/) |
| [`problem-details-errors`](skills/problem-details-errors/SKILL.md) | One error shape clients can branch on | [page](https://codexskills.dev/skills/backend/problem-details-errors/) |
| [`rabbitmq-messaging`](skills/rabbitmq-messaging/SKILL.md) | Confirmed publishes, acked work, no poison loops | [page](https://codexskills.dev/skills/backend/rabbitmq-messaging/) |
| [`rails-apps`](skills/rails-apps/SKILL.md) | Omakase Rails: REST, Hotwire and Solid Queue done right | [category](https://codexskills.dev/skills/backend/) |
| [`redis-caching`](skills/redis-caching/SKILL.md) | Faster reads without stale or leaked data | [category](https://codexskills.dev/skills/backend/) |
| [`rest-api-design`](skills/rest-api-design/SKILL.md) | Endpoints clients can predict before reading docs | [page](https://codexskills.dev/skills/backend/rest-api-design/) |
| [`rust-axum`](skills/rust-axum/SKILL.md) | Extractors, state and tower layers that compile | [category](https://codexskills.dev/skills/backend/) |
| [`server-sent-events`](skills/server-sent-events/SKILL.md) | Live HTTP streams that no proxy can buffer | [page](https://codexskills.dev/skills/backend/server-sent-events/) |
| [`session-auth`](skills/session-auth/SKILL.md) | Revocable logins behind a locked-down cookie | [category](https://codexskills.dev/skills/backend/) |
| [`spring-boot`](skills/spring-boot/SKILL.md) | Typed config, thin controllers, fast test slices | [page](https://codexskills.dev/skills/backend/spring-boot/) |
| [`symfony-apps`](skills/symfony-apps/SKILL.md) | Autowired services, clean Doctrine, reliable Messenger | [category](https://codexskills.dev/skills/backend/) |
| [`temporal-workflows`](skills/temporal-workflows/SKILL.md) | Durable flows that replay cleanly after every deploy | [page](https://codexskills.dev/skills/backend/temporal-workflows/) |
| [`transactional-email`](skills/transactional-email/SKILL.md) | Sent once, after commit, into the inbox | [category](https://codexskills.dev/skills/backend/) |
| [`trpc-apis`](skills/trpc-apis/SKILL.md) | End-to-end types without leaking data or auth | [category](https://codexskills.dev/skills/backend/) |
| [`webhook-delivery`](skills/webhook-delivery/SKILL.md) | Send signed webhooks that never get lost | [page](https://codexskills.dev/skills/backend/webhook-delivery/) |
| [`webhook-receivers`](skills/webhook-receivers/SKILL.md) | Verify, store, ack fast, process exactly once | [category](https://codexskills.dev/skills/backend/) |
| [`websockets-realtime`](skills/websockets-realtime/SKILL.md) | Sockets that survive proxies, deploys and replicas | [category](https://codexskills.dev/skills/backend/) |

### Languages

Language-level skills that make Codex write idiomatic code instead of translated code: typed Python with uv, strict TypeScript and hard type errors, Go concurrency, Rust ownership and async, modern Java and Kotlin, Swift 6 concurrency, C# 13, Ruby, PHP 8, Elixir, C++23, Zig and safe shell scripting.

| Skill | What it does | Docs |
|---|---|---|
| [`bash-scripting`](skills/bash-scripting/SKILL.md) | Shell scripts that stop on errors and survive spaces | [category](https://codexskills.dev/skills/languages/) |
| [`c-memory-safety`](skills/c-memory-safety/SKILL.md) | Reproduce under ASan, fix the cause, kill the pattern | [page](https://codexskills.dev/skills/languages/c-memory-safety/) |
| [`cmake-builds`](skills/cmake-builds/SKILL.md) | Target-based CMake that configures the same everywhere | [category](https://codexskills.dev/skills/languages/) |
| [`cpp-modern`](skills/cpp-modern/SKILL.md) | C++20/23 with clear ownership and zero raw deletes | [category](https://codexskills.dev/skills/languages/) |
| [`csharp-modern`](skills/csharp-modern/SKILL.md) | Nullable on, boilerplate off, analyzers enforcing it | [category](https://codexskills.dev/skills/languages/) |
| [`dart-idioms`](skills/dart-idioms/SKILL.md) | Sealed types, patterns and null safety without bangs | [category](https://codexskills.dev/skills/languages/) |
| [`elixir-otp`](skills/elixir-otp/SKILL.md) | Processes only where state and failure need them | [category](https://codexskills.dev/skills/languages/) |
| [`go-concurrency`](skills/go-concurrency/SKILL.md) | Every goroutine has an owner and an exit | [category](https://codexskills.dev/skills/languages/) |
| [`go-idioms`](skills/go-idioms/SKILL.md) | Go that reads like Go, not Java in disguise | [category](https://codexskills.dev/skills/languages/) |
| [`go-modules`](skills/go-modules/SKILL.md) | Clean go.mod, honest versions, no laptop paths | [page](https://codexskills.dev/skills/languages/go-modules/) |
| [`haskell-basics`](skills/haskell-basics/SKILL.md) | Haskell that builds clean and has no partial functions | [category](https://codexskills.dev/skills/languages/) |
| [`java-21-features`](skills/java-21-features/SKILL.md) | Records, sealed switches and virtual threads done right | [category](https://codexskills.dev/skills/languages/) |
| [`javascript-modern`](skills/javascript-modern/SKILL.md) | Newer built-ins, checked against your real targets | [page](https://codexskills.dev/skills/languages/javascript-modern/) |
| [`kotlin-coroutines`](skills/kotlin-coroutines/SKILL.md) | Structured concurrency that cancels cleanly | [page](https://codexskills.dev/skills/languages/kotlin-coroutines/) |
| [`kotlin-idioms`](skills/kotlin-idioms/SKILL.md) | Kotlin that stops reading like Java | [category](https://codexskills.dev/skills/languages/) |
| [`lua-scripting`](skills/lua-scripting/SKILL.md) | Lua for Neovim, embedding and scripting hosts | [category](https://codexskills.dev/skills/languages/) |
| [`maven-gradle-builds`](skills/maven-gradle-builds/SKILL.md) | Reproducible JVM builds with explained versions | [category](https://codexskills.dev/skills/languages/) |
| [`node-esm-migration`](skills/node-esm-migration/SKILL.md) | From require to import without breaking consumers | [page](https://codexskills.dev/skills/languages/node-esm-migration/) |
| [`php-8-modern`](skills/php-8-modern/SKILL.md) | Typed, enum-driven PHP that PHPStan trusts | [category](https://codexskills.dev/skills/languages/) |
| [`powershell-scripting`](skills/powershell-scripting/SKILL.md) | pwsh scripts that stop on errors and honour -WhatIf | [category](https://codexskills.dev/skills/languages/) |
| [`pydantic-v2`](skills/pydantic-v2/SKILL.md) | Validate once at the edge, trust it everywhere | [page](https://codexskills.dev/skills/languages/pydantic-v2/) |
| [`python-asyncio`](skills/python-asyncio/SKILL.md) | Concurrency that cancels cleanly and never blocks | [category](https://codexskills.dev/skills/languages/) |
| [`python-cli-tools`](skills/python-cli-tools/SKILL.md) | Command-line tools that pipe, script and install cleanly | [category](https://codexskills.dev/skills/languages/) |
| [`python-dependency-upgrade-program`](skills/python-dependency-upgrade-program/SKILL.md) | New Python and framework majors, shipped in safe waves with green-CI evidence | [category](https://codexskills.dev/skills/languages/) |
| [`python-modern-idioms`](skills/python-modern-idioms/SKILL.md) | Pythonic rewrites your minimum version can run | [category](https://codexskills.dev/skills/languages/) |
| [`python-typing`](skills/python-typing/SKILL.md) | Strict type checks without drowning in Any | [page](https://codexskills.dev/skills/languages/python-typing/) |
| [`ruby-idioms`](skills/ruby-idioms/SKILL.md) | Ruby that reads like Ruby, not translated Java | [category](https://codexskills.dev/skills/languages/) |
| [`rust-cargo-workspaces`](skills/rust-cargo-workspaces/SKILL.md) | One lockfile, additive features, ordered releases | [category](https://codexskills.dev/skills/languages/) |
| [`rust-clap-cli`](skills/rust-clap-cli/SKILL.md) | Scriptable Rust CLIs that never panic on a pipe | [category](https://codexskills.dev/skills/languages/) |
| [`rust-error-handling`](skills/rust-error-handling/SKILL.md) | Typed errors for callers, full context for humans | [category](https://codexskills.dev/skills/languages/) |
| [`rust-ownership`](skills/rust-ownership/SKILL.md) | Satisfy the borrow checker without cloning everything | [category](https://codexskills.dev/skills/languages/) |
| [`rust-tokio-async`](skills/rust-tokio-async/SKILL.md) | Tasks that start, stop and cancel on purpose | [category](https://codexskills.dev/skills/languages/) |
| [`rust-unsafe-review`](skills/rust-unsafe-review/SKILL.md) | Prove every unsafe block or flag it | [category](https://codexskills.dev/skills/languages/) |
| [`rust-wasm`](skills/rust-wasm/SKILL.md) | Coarse-grained Wasm modules that stay small | [category](https://codexskills.dev/skills/languages/) |
| [`scala-3`](skills/scala-3/SKILL.md) | Givens, enums and opaque types, migrated safely | [category](https://codexskills.dev/skills/languages/) |
| [`swift-concurrency`](skills/swift-concurrency/SKILL.md) | Swift 6 strict concurrency without unchecked escapes | [page](https://codexskills.dev/skills/languages/swift-concurrency/) |
| [`swift-package-manager`](skills/swift-package-manager/SKILL.md) | Package.swift that builds clean on every platform | [category](https://codexskills.dev/skills/languages/) |
| [`typescript-declaration-files`](skills/typescript-declaration-files/SKILL.md) | Types that match the runtime and resolve everywhere | [category](https://codexskills.dev/skills/languages/) |
| [`typescript-generics`](skills/typescript-generics/SKILL.md) | Types callers never have to spell out | [category](https://codexskills.dev/skills/languages/) |
| [`typescript-strict-mode`](skills/typescript-strict-mode/SKILL.md) | Strict on, without a thousand non-null assertions | [category](https://codexskills.dev/skills/languages/) |
| [`typescript-strict-rollout`](skills/typescript-strict-rollout/SKILL.md) | strict and noUncheckedIndexedAccess on through a ratchet, not a big-bang PR | [category](https://codexskills.dev/skills/languages/) |
| [`typescript-type-errors`](skills/typescript-type-errors/SKILL.md) | Decode the error, fix the cause, skip the any | [page](https://codexskills.dev/skills/languages/typescript-type-errors/) |
| [`uv-python-packaging`](skills/uv-python-packaging/SKILL.md) | One lockfile from laptop to Docker to PyPI | [page](https://codexskills.dev/skills/languages/uv-python-packaging/) |
| [`zig-programming`](skills/zig-programming/SKILL.md) | Zig for the compiler you have, leak-free | [page](https://codexskills.dev/skills/languages/zig-programming/) |

### Mobile & Desktop

Skills for shipping apps people install: Expo and React Native, Flutter state management, SwiftUI and SwiftData, Jetpack Compose and Android architecture, Kotlin Multiplatform, push notifications, deep links, in-app purchases, store releases, plus Electron, Tauri and macOS desktop distribution.

| Skill | What it does | Docs |
|---|---|---|
| [`android-architecture`](skills/android-architecture/SKILL.md) | ViewModel, Hilt and Room wired the testable way | [category](https://codexskills.dev/skills/mobile/) |
| [`android-jetpack-compose`](skills/android-jetpack-compose/SKILL.md) | Stateless screens, keyed effects, stable lists | [category](https://codexskills.dev/skills/mobile/) |
| [`android-play-release`](skills/android-play-release/SKILL.md) | Bundles that pass Play checks on first upload | [category](https://codexskills.dev/skills/mobile/) |
| [`capacitor-apps`](skills/capacitor-apps/SKILL.md) | Ship the web app natively without forking it | [page](https://codexskills.dev/skills/mobile/capacitor-apps/) |
| [`desktop-app-distribution`](skills/desktop-app-distribution/SKILL.md) | No Gatekeeper or SmartScreen surprises | [page](https://codexskills.dev/skills/mobile/desktop-app-distribution/) |
| [`electron-apps`](skills/electron-apps/SKILL.md) | Treat the renderer like a hostile web page | [category](https://codexskills.dev/skills/mobile/) |
| [`expo-eas-builds`](skills/expo-eas-builds/SKILL.md) | Ship binaries and OTA updates that match | [category](https://codexskills.dev/skills/mobile/) |
| [`expo-router`](skills/expo-router/SKILL.md) | Routes you can read straight from the file tree | [category](https://codexskills.dev/skills/mobile/) |
| [`flutter-apps`](skills/flutter-apps/SKILL.md) | Small widgets, one theme, typed native calls | [page](https://codexskills.dev/skills/mobile/flutter-apps/) |
| [`flutter-state-management`](skills/flutter-state-management/SKILL.md) | Riverpod or Bloc, picked once and done right | [category](https://codexskills.dev/skills/mobile/) |
| [`in-app-purchases`](skills/in-app-purchases/SKILL.md) | The server decides who paid, not the device | [category](https://codexskills.dev/skills/mobile/) |
| [`ios-app-store-release`](skills/ios-app-store-release/SKILL.md) | From archive to phased release, no surprises | [category](https://codexskills.dev/skills/mobile/) |
| [`ios-widgets`](skills/ios-widgets/SKILL.md) | Widgets that are fresh without burning budget | [page](https://codexskills.dev/skills/mobile/ios-widgets/) |
| [`kotlin-multiplatform`](skills/kotlin-multiplatform/SKILL.md) | Share the logic, keep the platforms honest | [page](https://codexskills.dev/skills/mobile/kotlin-multiplatform/) |
| [`macos-appkit`](skills/macos-appkit/SKILL.md) | Real Mac apps: menus, sandbox, notarized | [category](https://codexskills.dev/skills/mobile/) |
| [`mobile-accessibility`](skills/mobile-accessibility/SKILL.md) | Every core task, eyes closed, text at 200% | [page](https://codexskills.dev/skills/mobile/mobile-accessibility/) |
| [`mobile-app-architecture`](skills/mobile-app-architecture/SKILL.md) | Structure sized to the app, enforced by the build | [category](https://codexskills.dev/skills/mobile/) |
| [`mobile-ci-fastlane`](skills/mobile-ci-fastlane/SKILL.md) | Signed builds from a clean runner, every time | [category](https://codexskills.dev/skills/mobile/) |
| [`mobile-deep-links`](skills/mobile-deep-links/SKILL.md) | Links that open the app, not the browser | [page](https://codexskills.dev/skills/mobile/mobile-deep-links/) |
| [`mobile-offline-sync`](skills/mobile-offline-sync/SKILL.md) | Edits survive tunnels, crashes and two devices | [category](https://codexskills.dev/skills/mobile/) |
| [`mobile-push-notifications`](skills/mobile-push-notifications/SKILL.md) | Pushes that arrive, tokens that stay clean | [page](https://codexskills.dev/skills/mobile/mobile-push-notifications/) |
| [`react-native-expo`](skills/react-native-expo/SKILL.md) | Native apps you can regenerate from config | [category](https://codexskills.dev/skills/mobile/) |
| [`react-native-performance`](skills/react-native-performance/SKILL.md) | Measured fixes for jank and slow starts | [category](https://codexskills.dev/skills/mobile/) |
| [`swiftdata`](skills/swiftdata/SKILL.md) | Persistence that survives every app update | [category](https://codexskills.dev/skills/mobile/) |
| [`swiftui-navigation`](skills/swiftui-navigation/SKILL.md) | Navigation as data you can set from a URL | [category](https://codexskills.dev/skills/mobile/) |
| [`swiftui-views`](skills/swiftui-views/SKILL.md) | One owner per state, views that adapt | [category](https://codexskills.dev/skills/mobile/) |
| [`tauri-apps`](skills/tauri-apps/SKILL.md) | Small binaries, smallest possible permissions | [page](https://codexskills.dev/skills/mobile/tauri-apps/) |
| [`uikit-to-swiftui`](skills/uikit-to-swiftui/SKILL.md) | Migrate screen by screen while still shipping | [category](https://codexskills.dev/skills/mobile/) |

### Databases

Skills for data that has to stay correct and fast: PostgreSQL indexing, query tuning, RLS and partitioning, zero-downtime migrations, MySQL and SQLite in production, ORMs such as Prisma, Drizzle, SQLAlchemy and Active Record, plus MongoDB, Redis, DynamoDB, ClickHouse, Supabase and Firestore.

| Skill | What it does | Docs |
|---|---|---|
| [`active-record-performance`](skills/active-record-performance/SKILL.md) | Faster Rails queries, proven with numbers | [category](https://codexskills.dev/skills/databases/) |
| [`cassandra-data-modeling`](skills/cassandra-data-modeling/SKILL.md) | One partition per query, no surprises at scale | [category](https://codexskills.dev/skills/databases/) |
| [`clickhouse-analytics`](skills/clickhouse-analytics/SKILL.md) | Sorting keys and rollups that read fewer granules | [category](https://codexskills.dev/skills/databases/) |
| [`connection-pooling`](skills/connection-pooling/SKILL.md) | Fit every pool inside max_connections | [category](https://codexskills.dev/skills/databases/) |
| [`data-backfills`](skills/data-backfills/SKILL.md) | Touch 80 million rows without anyone noticing | [category](https://codexskills.dev/skills/databases/) |
| [`database-observability`](skills/database-observability/SKILL.md) | Know which query, table or slot is hurting you | [category](https://codexskills.dev/skills/databases/) |
| [`database-seeding`](skills/database-seeding/SKILL.md) | Rerunnable seeds that look like production | [category](https://codexskills.dev/skills/databases/) |
| [`database-transactions`](skills/database-transactions/SKILL.md) | Stop lost updates, write skew and deadlocks | [category](https://codexskills.dev/skills/databases/) |
| [`django-orm-performance`](skills/django-orm-performance/SKILL.md) | Measure the queryset, then fix the actual cause | [category](https://codexskills.dev/skills/databases/) |
| [`drizzle-orm`](skills/drizzle-orm/SKILL.md) | TypeScript schema in, reviewed SQL migrations out | [page](https://codexskills.dev/skills/databases/drizzle-orm/) |
| [`dynamodb-single-table`](skills/dynamodb-single-table/SKILL.md) | Every access pattern is one Query, checked by script | [category](https://codexskills.dev/skills/databases/) |
| [`elasticsearch-mappings`](skills/elasticsearch-mappings/SKILL.md) | Change mappings without taking search down | [category](https://codexskills.dev/skills/databases/) |
| [`firebase-firestore`](skills/firebase-firestore/SKILL.md) | Predictable reads, tested rules, versioned indexes | [page](https://codexskills.dev/skills/databases/firebase-firestore/) |
| [`kysely-query-builder`](skills/kysely-query-builder/SKILL.md) | SQL you would write by hand, checked by tsc | [category](https://codexskills.dev/skills/databases/) |
| [`libsql-turso`](skills/libsql-turso/SKILL.md) | Local-speed reads with a remote SQLite primary | [category](https://codexskills.dev/skills/databases/) |
| [`mongodb-aggregation`](skills/mongodb-aggregation/SKILL.md) | Pipelines that hit indexes and stay under limits | [category](https://codexskills.dev/skills/databases/) |
| [`mongodb-schema-design`](skills/mongodb-schema-design/SKILL.md) | Model documents from the queries they serve | [category](https://codexskills.dev/skills/databases/) |
| [`mysql-online-schema-change`](skills/mysql-online-schema-change/SKILL.md) | ALTER huge MySQL tables while traffic flows | [page](https://codexskills.dev/skills/databases/mysql-online-schema-change/) |
| [`mysql-tuning`](skills/mysql-tuning/SKILL.md) | InnoDB-aware indexes, plans and settings | [category](https://codexskills.dev/skills/databases/) |
| [`n-plus-one-queries`](skills/n-plus-one-queries/SKILL.md) | Constant query counts, whatever the page size | [category](https://codexskills.dev/skills/databases/) |
| [`neo4j-graph`](skills/neo4j-graph/SKILL.md) | Graph models built from the questions you ask | [category](https://codexskills.dev/skills/databases/) |
| [`postgres-backup-restore`](skills/postgres-backup-restore/SKILL.md) | Backups proven by a timed restore drill | [category](https://codexskills.dev/skills/databases/) |
| [`postgres-indexing`](skills/postgres-indexing/SKILL.md) | Index from query plans, not hunches | [category](https://codexskills.dev/skills/databases/) |
| [`postgres-jsonb`](skills/postgres-jsonb/SKILL.md) | Flexible JSON without slow, unindexed queries | [category](https://codexskills.dev/skills/databases/) |
| [`postgres-partitioning`](skills/postgres-partitioning/SKILL.md) | Retention by DROP TABLE, not by DELETE | [page](https://codexskills.dev/skills/databases/postgres-partitioning/) |
| [`postgres-query-tuning`](skills/postgres-query-tuning/SKILL.md) | Read the plan, fix the estimate, then measure | [page](https://codexskills.dev/skills/databases/postgres-query-tuning/) |
| [`postgres-row-level-security`](skills/postgres-row-level-security/SKILL.md) | Tenant isolation that holds when a WHERE is forgotten | [page](https://codexskills.dev/skills/databases/postgres-row-level-security/) |
| [`postgres-schema-design`](skills/postgres-schema-design/SKILL.md) | Make invalid rows impossible to insert | [category](https://codexskills.dev/skills/databases/) |
| [`prisma-orm`](skills/prisma-orm/SKILL.md) | Reviewed migrations, lean queries, Prisma 7 ready | [page](https://codexskills.dev/skills/databases/prisma-orm/) |
| [`redis-data-structures`](skills/redis-data-structures/SKILL.md) | The right Redis type, key and expiry per job | [category](https://codexskills.dev/skills/databases/) |
| [`serverless-postgres`](skills/serverless-postgres/SKILL.md) | Pooled at runtime, direct for migrations, branched per PR | [page](https://codexskills.dev/skills/databases/serverless-postgres/) |
| [`sql-query-review`](skills/sql-query-review/SKILL.md) | Catch fan-out, NULL and injection bugs before merge | [page](https://codexskills.dev/skills/databases/sql-query-review/) |
| [`sql-window-functions`](skills/sql-window-functions/SKILL.md) | Rankings and running totals that are actually right | [category](https://codexskills.dev/skills/databases/) |
| [`sqlalchemy-2`](skills/sqlalchemy-2/SKILL.md) | Typed models, scoped sessions, lazy loads that raise | [page](https://codexskills.dev/skills/databases/sqlalchemy-2/) |
| [`sqlite-production`](skills/sqlite-production/SKILL.md) | WAL, short writes and backups that restore | [category](https://codexskills.dev/skills/databases/) |
| [`supabase-backend`](skills/supabase-backend/SKILL.md) | Migrations, RLS and auth checks that hold up | [category](https://codexskills.dev/skills/databases/) |
| [`timescaledb`](skills/timescaledb/SKILL.md) | Hypertables that stay fast after a billion rows | [page](https://codexskills.dev/skills/databases/timescaledb/) |
| [`zero-downtime-migrations`](skills/zero-downtime-migrations/SKILL.md) | Change big tables without a lock-queue outage | [page](https://codexskills.dev/skills/databases/zero-downtime-migrations/) |

### Data & Analytics

Skills for data engineering and analysis: pandas and Polars wrangling, DuckDB on Parquet, dbt models and tests, Airflow, Dagster and Prefect pipelines, Spark and Kafka, warehouse modeling, data quality gates, experiment analysis, dashboards, notebooks and geospatial work.

| Skill | What it does | Docs |
|---|---|---|
| [`ab-test-analysis`](skills/ab-test-analysis/SKILL.md) | SRM check first, intervals over p-values | [category](https://codexskills.dev/skills/data/) |
| [`airflow-dags`](skills/airflow-dags/SKILL.md) | DAGs you can rerun for any date without fear | [category](https://codexskills.dev/skills/data/) |
| [`bi-dashboards`](skills/bi-dashboards/SKILL.md) | Dashboards that answer questions people asked | [category](https://codexskills.dev/skills/data/) |
| [`bigquery-optimization`](skills/bigquery-optimization/SKILL.md) | Scan gigabytes, not terabytes | [category](https://codexskills.dev/skills/data/) |
| [`cdc-debezium`](skills/cdc-debezium/SKILL.md) | Every insert, update and delete, in order | [page](https://codexskills.dev/skills/data/cdc-debezium/) |
| [`csv-data-ingest`](skills/csv-data-ingest/SKILL.md) | Every row loads typed or is quarantined | [page](https://codexskills.dev/skills/data/csv-data-ingest/) |
| [`dagster-pipelines`](skills/dagster-pipelines/SKILL.md) | Model data products, not task chains | [page](https://codexskills.dev/skills/data/dagster-pipelines/) |
| [`data-cleaning`](skills/data-cleaning/SKILL.md) | Every fix logged, nothing deleted silently | [category](https://codexskills.dev/skills/data/) |
| [`data-pipeline-testing`](skills/data-pipeline-testing/SKILL.md) | Prove the pipeline before it touches prod data | [category](https://codexskills.dev/skills/data/) |
| [`data-quality-checks`](skills/data-quality-checks/SKILL.md) | Stop bad data before the dashboard sees it | [category](https://codexskills.dev/skills/data/) |
| [`data-quality-contracts`](skills/data-quality-contracts/SKILL.md) | Stop upstream changes from silently breaking your warehouse and dashboards | [category](https://codexskills.dev/skills/data/) |
| [`dbt-models`](skills/dbt-models/SKILL.md) | Incremental models that stay correct on run 100 | [page](https://codexskills.dev/skills/data/dbt-models/) |
| [`dbt-testing`](skills/dbt-testing/SKILL.md) | Guard the grain, not every column | [category](https://codexskills.dev/skills/data/) |
| [`dimensional-modeling`](skills/dimensional-modeling/SKILL.md) | Star schemas with one grain and honest totals | [page](https://codexskills.dev/skills/data/dimensional-modeling/) |
| [`duckdb-analytics`](skills/duckdb-analytics/SKILL.md) | SQL straight over Parquet and CSV, no load step | [page](https://codexskills.dev/skills/data/duckdb-analytics/) |
| [`etl-pipeline-design`](skills/etl-pipeline-design/SKILL.md) | Pipelines you can rerun, backfill and trust | [category](https://codexskills.dev/skills/data/) |
| [`executive-kpi-dashboard`](skills/executive-kpi-dashboard/SKILL.md) | A one-screen leadership dashboard tied to goals, trusted and used weekly | [category](https://codexskills.dev/skills/data/) |
| [`exploratory-data-analysis`](skills/exploratory-data-analysis/SKILL.md) | Findings with evidence, not forty histograms | [category](https://codexskills.dev/skills/data/) |
| [`forecasting-pipeline`](skills/forecasting-pipeline/SKILL.md) | A backtested business forecast with honest intervals, retraining and monitoring | [category](https://codexskills.dev/skills/data/) |
| [`geospatial-analysis`](skills/geospatial-analysis/SKILL.md) | Right CRS, valid geometry, honest spatial joins | [category](https://codexskills.dev/skills/data/) |
| [`jupyter-notebooks`](skills/jupyter-notebooks/SKILL.md) | Notebooks that rerun from a clean kernel | [page](https://codexskills.dev/skills/data/jupyter-notebooks/) |
| [`kafka-streaming`](skills/kafka-streaming/SKILL.md) | No lost messages, no surprise duplicates | [page](https://codexskills.dev/skills/data/kafka-streaming/) |
| [`lakehouse-iceberg`](skills/lakehouse-iceberg/SKILL.md) | Right-sized files, bounded snapshots, one catalog | [category](https://codexskills.dev/skills/data/) |
| [`matplotlib-charts`](skills/matplotlib-charts/SKILL.md) | Figures that read clearly at printed size | [category](https://codexskills.dev/skills/data/) |
| [`metrics-layer-design`](skills/metrics-layer-design/SKILL.md) | One agreed definition per company metric, served from a tested semantic layer | [category](https://codexskills.dev/skills/data/) |
| [`pandas-wrangling`](skills/pandas-wrangling/SKILL.md) | Joins that never silently duplicate rows | [category](https://codexskills.dev/skills/data/) |
| [`polars-dataframes`](skills/polars-dataframes/SKILL.md) | Lazy, multi-core DataFrames without pandas habits | [page](https://codexskills.dev/skills/data/polars-dataframes/) |
| [`prefect-flows`](skills/prefect-flows/SKILL.md) | Turn a Python script into a reliable scheduled flow | [category](https://codexskills.dev/skills/data/) |
| [`pyspark-jobs`](skills/pyspark-jobs/SKILL.md) | Fix the straggler task, not the cluster size | [category](https://codexskills.dev/skills/data/) |
| [`r-tidyverse`](skills/r-tidyverse/SKILL.md) | R analysis that reruns from a clean session | [category](https://codexskills.dev/skills/data/) |
| [`snowflake-sql`](skills/snowflake-sql/SKILL.md) | Faster queries and a smaller credit bill | [category](https://codexskills.dev/skills/data/) |
| [`sql-for-analytics`](skills/sql-for-analytics/SKILL.md) | Funnels, cohorts and retention you can defend | [category](https://codexskills.dev/skills/data/) |
| [`streamlit-apps`](skills/streamlit-apps/SKILL.md) | Fast reruns, deliberate state, tested pages | [category](https://codexskills.dev/skills/data/) |
| [`time-series-analysis`](skills/time-series-analysis/SKILL.md) | Seasonality first, then trends and anomalies | [category](https://codexskills.dev/skills/data/) |

### AI & LLM Engineering

Skills for building with models rather than just calling them: the OpenAI Responses API, Agents SDK, Realtime voice and Structured Outputs, RAG pipelines with chunking, hybrid search and evaluation, agent tool design and memory, prompt-injection defenses, evals, fine-tuning, and running local models with Ollama, vLLM and llama.cpp.

| Skill | What it does | Docs |
|---|---|---|
| [`agent-memory`](skills/agent-memory/SKILL.md) | Remember what matters, forget on request | [category](https://codexskills.dev/skills/ai/) |
| [`agent-tool-design`](skills/agent-tool-design/SKILL.md) | Tools a model picks right and calls right first time | [category](https://codexskills.dev/skills/ai/) |
| [`ai-agent-evaluation`](skills/ai-agent-evaluation/SKILL.md) | Judge agents by end state, reliability and cost | [category](https://codexskills.dev/skills/ai/) |
| [`ai-chat-interface`](skills/ai-chat-interface/SKILL.md) | Chat UIs that stream, stop and recover cleanly | [page](https://codexskills.dev/skills/ai/ai-chat-interface/) |
| [`ai-content-moderation`](skills/ai-content-moderation/SKILL.md) | Policy first, thresholds second, humans in the loop | [category](https://codexskills.dev/skills/ai/) |
| [`assistants-to-responses-migration`](skills/assistants-to-responses-migration/SKILL.md) | Get off the shut-down Assistants API safely | [category](https://codexskills.dev/skills/ai/) |
| [`computer-vision-yolo`](skills/computer-vision-yolo/SKILL.md) | Custom detectors that survive the edge device | [category](https://codexskills.dev/skills/ai/) |
| [`document-ai-ocr`](skills/document-ai-ocr/SKILL.md) | Route each page, keep confidences, review the doubtful | [page](https://codexskills.dev/skills/ai/document-ai-ocr/) |
| [`feature-engineering`](skills/feature-engineering/SKILL.md) | Features that only know the past | [category](https://codexskills.dev/skills/ai/) |
| [`gemini-api`](skills/gemini-api/SKILL.md) | Gemini integrations on the current SDK and API | [page](https://codexskills.dev/skills/ai/gemini-api/) |
| [`huggingface-transformers`](skills/huggingface-transformers/SKILL.md) | Load, prompt and batch Hub models without surprises | [category](https://codexskills.dev/skills/ai/) |
| [`hybrid-search-reranking`](skills/hybrid-search-reranking/SKILL.md) | BM25 plus vectors, fused by rank and proven on qrels | [category](https://codexskills.dev/skills/ai/) |
| [`langchain-apps`](skills/langchain-apps/SKILL.md) | LangChain 1.x chains and agents that stay testable | [page](https://codexskills.dev/skills/ai/langchain-apps/) |
| [`langgraph-agents`](skills/langgraph-agents/SKILL.md) | State graphs that pause, resume and survive crashes | [page](https://codexskills.dev/skills/ai/langgraph-agents/) |
| [`llama-cpp-gguf`](skills/llama-cpp-gguf/SKILL.md) | Pick the quant by perplexity, not folklore | [page](https://codexskills.dev/skills/ai/llama-cpp-gguf/) |
| [`llamaindex-rag`](skills/llamaindex-rag/SKILL.md) | Incremental ingestion and answers that show sources | [category](https://codexskills.dev/skills/ai/) |
| [`llm-classification`](skills/llm-classification/SKILL.md) | Labels you can trust, with confidence that means something | [category](https://codexskills.dev/skills/ai/) |
| [`llm-evals`](skills/llm-evals/SKILL.md) | Ship prompt changes on numbers, not vibes | [page](https://codexskills.dev/skills/ai/llm-evals/) |
| [`llm-observability`](skills/llm-observability/SKILL.md) | Trace any answer back to prompt, context and cost | [page](https://codexskills.dev/skills/ai/llm-observability/) |
| [`llm-streaming`](skills/llm-streaming/SKILL.md) | Tokens that arrive live and stop when asked | [category](https://codexskills.dev/skills/ai/) |
| [`lora-fine-tuning`](skills/lora-fine-tuning/SKILL.md) | QLoRA a 7B model on one GPU and prove it helped | [category](https://codexskills.dev/skills/ai/) |
| [`ml-experiment-tracking`](skills/ml-experiment-tracking/SKILL.md) | Every number traceable to one reproducible run | [category](https://codexskills.dev/skills/ai/) |
| [`ml-model-deployment`](skills/ml-model-deployment/SKILL.md) | From notebook pickle to a model API you can roll back | [page](https://codexskills.dev/skills/ai/ml-model-deployment/) |
| [`model-quantization`](skills/model-quantization/SKILL.md) | Smaller, faster models with the quality loss measured | [page](https://codexskills.dev/skills/ai/model-quantization/) |
| [`multi-agent-orchestration`](skills/multi-agent-orchestration/SKILL.md) | More agents only when the eval says it pays | [category](https://codexskills.dev/skills/ai/) |
| [`ollama-local-llms`](skills/ollama-local-llms/SKILL.md) | Local models with the context you think you have | [category](https://codexskills.dev/skills/ai/) |
| [`openai-agents-sdk`](skills/openai-agents-sdk/SKILL.md) | Few agents, bounded runs, guardrails that block | [page](https://codexskills.dev/skills/ai/openai-agents-sdk/) |
| [`openai-batch-api`](skills/openai-batch-api/SKILL.md) | Half-price bulk inference that rejoins cleanly | [category](https://codexskills.dev/skills/ai/) |
| [`openai-embeddings`](skills/openai-embeddings/SKILL.md) | One vector space, measured, never mixed | [page](https://codexskills.dev/skills/ai/openai-embeddings/) |
| [`openai-fine-tuning`](skills/openai-fine-tuning/SKILL.md) | Fine-tune GPT-4.1 only when evals prove it pays | [category](https://codexskills.dev/skills/ai/) |
| [`openai-function-calling`](skills/openai-function-calling/SKILL.md) | Tool loops that finish and fail gracefully | [page](https://codexskills.dev/skills/ai/openai-function-calling/) |
| [`openai-image-generation`](skills/openai-image-generation/SKILL.md) | Generate, mask, iterate and store images | [page](https://codexskills.dev/skills/ai/openai-image-generation/) |
| [`openai-realtime-voice`](skills/openai-realtime-voice/SKILL.md) | Voice agents that know when to stop talking | [page](https://codexskills.dev/skills/ai/openai-realtime-voice/) |
| [`openai-responses-api`](skills/openai-responses-api/SKILL.md) | Typed output items, deliberate state, clean streams | [page](https://codexskills.dev/skills/ai/openai-responses-api/) |
| [`openai-structured-outputs`](skills/openai-structured-outputs/SKILL.md) | Typed JSON from the model, every time | [page](https://codexskills.dev/skills/ai/openai-structured-outputs/) |
| [`pgvector-search`](skills/pgvector-search/SKILL.md) | HNSW that uses the index and returns a full page | [category](https://codexskills.dev/skills/ai/) |
| [`prompt-caching-cost`](skills/prompt-caching-cost/SKILL.md) | Lower the LLM bill without lowering quality | [page](https://codexskills.dev/skills/ai/prompt-caching-cost/) |
| [`prompt-engineering`](skills/prompt-engineering/SKILL.md) | Versioned prompts, changed one eval at a time | [category](https://codexskills.dev/skills/ai/) |
| [`prompt-injection-defense`](skills/prompt-injection-defense/SKILL.md) | Assume the text is hostile; make it not matter | [page](https://codexskills.dev/skills/ai/prompt-injection-defense/) |
| [`pytorch-training`](skills/pytorch-training/SKILL.md) | Overfit one batch, then scale to eight GPUs | [category](https://codexskills.dev/skills/ai/) |
| [`rag-chunking`](skills/rag-chunking/SKILL.md) | Chunks that follow structure and stand alone | [category](https://codexskills.dev/skills/ai/) |
| [`rag-evaluation`](skills/rag-evaluation/SKILL.md) | Know whether retrieval or generation failed | [page](https://codexskills.dev/skills/ai/rag-evaluation/) |
| [`rag-pipelines`](skills/rag-pipelines/SKILL.md) | Grounded answers with citations that resolve | [page](https://codexskills.dev/skills/ai/rag-pipelines/) |
| [`scikit-learn-pipelines`](skills/scikit-learn-pipelines/SKILL.md) | Cross-validation scores you can believe | [category](https://codexskills.dev/skills/ai/) |
| [`semantic-caching`](skills/semantic-caching/SKILL.md) | Cut LLM spend without serving wrong answers | [category](https://codexskills.dev/skills/ai/) |
| [`speech-to-text`](skills/speech-to-text/SKILL.md) | Transcripts with speakers, timestamps and a WER | [category](https://codexskills.dev/skills/ai/) |
| [`structured-extraction`](skills/structured-extraction/SKILL.md) | JSON from messy text, with evidence and per-field scores | [category](https://codexskills.dev/skills/ai/) |
| [`synthetic-data-generation`](skills/synthetic-data-generation/SKILL.md) | Test and eval data with coverage you chose | [category](https://codexskills.dev/skills/ai/) |
| [`text-to-speech`](skills/text-to-speech/SKILL.md) | Natural narration with names pronounced right | [page](https://codexskills.dev/skills/ai/text-to-speech/) |
| [`time-series-forecasting`](skills/time-series-forecasting/SKILL.md) | Beat seasonal naive in a backtest, or do not ship | [page](https://codexskills.dev/skills/ai/time-series-forecasting/) |
| [`vector-databases`](skills/vector-databases/SKILL.md) | Pick the store from numbers, then plan the re-embed | [category](https://codexskills.dev/skills/ai/) |
| [`vercel-ai-sdk`](skills/vercel-ai-sdk/SKILL.md) | Streaming chat and tools that match your ai version | [page](https://codexskills.dev/skills/ai/vercel-ai-sdk/) |
| [`vllm-serving`](skills/vllm-serving/SKILL.md) | Size KV cache from traffic, then benchmark it | [category](https://codexskills.dev/skills/ai/) |

### DevOps & Infrastructure

Skills for shipping and running software: Dockerfiles and Compose, Kubernetes manifests, Helm and debugging, GitOps with Argo CD, Terraform, OpenTofu and Pulumi, GitHub Actions and GitLab CI that are fast and locked down, deployment strategies, secrets, reverse proxies and reproducible environments.

| Skill | What it does | Docs |
|---|---|---|
| [`ansible-playbooks`](skills/ansible-playbooks/SKILL.md) | Second run reports changed=0, every time | [page](https://codexskills.dev/skills/devops/ansible-playbooks/) |
| [`argocd-gitops`](skills/argocd-gitops/SKILL.md) | Promote by commit, roll back by revert | [category](https://codexskills.dev/skills/devops/) |
| [`backup-disaster-recovery`](skills/backup-disaster-recovery/SKILL.md) | A backup counts once it has been restored | [category](https://codexskills.dev/skills/devops/) |
| [`caddy-server`](skills/caddy-server/SKILL.md) | HTTPS by default, a Caddyfile you can read | [category](https://codexskills.dev/skills/devops/) |
| [`ci-speedup`](skills/ci-speedup/SKILL.md) | Measure the critical path, then cut it | [category](https://codexskills.dev/skills/devops/) |
| [`container-build-overhaul`](skills/container-build-overhaul/SKILL.md) | Smaller, faster, non-root images with an SBOM and fewer CVEs, measured | [category](https://codexskills.dev/skills/devops/) |
| [`container-registries`](skills/container-registries/SKILL.md) | Immutable tags, digest deploys, safe cleanup | [category](https://codexskills.dev/skills/devops/) |
| [`deployment-strategies`](skills/deployment-strategies/SKILL.md) | Ship to 5% first, roll back in a minute | [page](https://codexskills.dev/skills/devops/deployment-strategies/) |
| [`devcontainers`](skills/devcontainers/SKILL.md) | Clone, open, tests pass, same as CI | [category](https://codexskills.dev/skills/devops/) |
| [`dns-configuration`](skills/dns-configuration/SKILL.md) | DNS changes checked at the source, not the cache | [category](https://codexskills.dev/skills/devops/) |
| [`docker-compose-dev`](skills/docker-compose-dev/SKILL.md) | One command up, every service healthy | [page](https://codexskills.dev/skills/devops/docker-compose-dev/) |
| [`docker-image-slimming`](skills/docker-image-slimming/SKILL.md) | Cut gigabytes from images without breaking them | [page](https://codexskills.dev/skills/devops/docker-image-slimming/) |
| [`docker-networking`](skills/docker-networking/SKILL.md) | Find the broken hop between containers fast | [category](https://codexskills.dev/skills/devops/) |
| [`dockerfile-best-practices`](skills/dockerfile-best-practices/SKILL.md) | Small, cached, non-root images that stop on SIGTERM | [page](https://codexskills.dev/skills/devops/dockerfile-best-practices/) |
| [`github-actions-security`](skills/github-actions-security/SKILL.md) | Read-only tokens, SHA pins, no injected titles | [page](https://codexskills.dev/skills/devops/github-actions-security/) |
| [`github-actions-workflows`](skills/github-actions-workflows/SKILL.md) | Fast PR signal, shared pipelines, guarded deploys | [page](https://codexskills.dev/skills/devops/github-actions-workflows/) |
| [`gitlab-ci`](skills/gitlab-ci/SKILL.md) | One pipeline per push, gated deploys, warm caches | [category](https://codexskills.dev/skills/devops/) |
| [`helm-charts`](skills/helm-charts/SKILL.md) | Charts that fail on bad values, not in the cluster | [category](https://codexskills.dev/skills/devops/) |
| [`infrastructure-drift`](skills/infrastructure-drift/SKILL.md) | Catch console changes before the next apply does | [category](https://codexskills.dev/skills/devops/) |
| [`jenkins-pipelines`](skills/jenkins-pipelines/SKILL.md) | Declarative Jenkinsfiles that stay boring | [page](https://codexskills.dev/skills/devops/jenkins-pipelines/) |
| [`kamal-deploys`](skills/kamal-deploys/SKILL.md) | Zero-downtime container deploys to your own servers | [category](https://codexskills.dev/skills/devops/) |
| [`kubernetes-autoscaling`](skills/kubernetes-autoscaling/SKILL.md) | Right-size first, then scale on the real bottleneck | [category](https://codexskills.dev/skills/devops/) |
| [`kubernetes-debugging`](skills/kubernetes-debugging/SKILL.md) | Root cause from events and exit codes, not restarts | [category](https://codexskills.dev/skills/devops/) |
| [`kubernetes-manifests`](skills/kubernetes-manifests/SKILL.md) | Deployments that survive rollouts and node drains | [page](https://codexskills.dev/skills/devops/kubernetes-manifests/) |
| [`kubernetes-security`](skills/kubernetes-security/SKILL.md) | Restricted pods, least RBAC, default-deny networks | [page](https://codexskills.dev/skills/devops/kubernetes-security/) |
| [`kustomize-overlays`](skills/kustomize-overlays/SKILL.md) | One base, thin overlays, rendered diffs for every env | [category](https://codexskills.dev/skills/devops/) |
| [`linux-server-hardening`](skills/linux-server-hardening/SKILL.md) | Lock down a VPS without locking yourself out | [page](https://codexskills.dev/skills/devops/linux-server-hardening/) |
| [`makefiles-taskfiles`](skills/makefiles-taskfiles/SKILL.md) | One command to list, run and trust every task | [page](https://codexskills.dev/skills/devops/makefiles-taskfiles/) |
| [`nginx-config`](skills/nginx-config/SKILL.md) | Right headers, right slashes, nginx -t first | [category](https://codexskills.dev/skills/devops/) |
| [`nix-flakes`](skills/nix-flakes/SKILL.md) | One pinned toolchain from laptop to CI | [page](https://codexskills.dev/skills/devops/nix-flakes/) |
| [`opentofu`](skills/opentofu/SKILL.md) | Terraform to tofu with a no-change plan as proof | [category](https://codexskills.dev/skills/devops/) |
| [`platform-engineering`](skills/platform-engineering/SKILL.md) | Golden paths first, the developer portal second | [category](https://codexskills.dev/skills/devops/) |
| [`preview-environments`](skills/preview-environments/SKILL.md) | A live URL per PR, gone when the PR closes | [category](https://codexskills.dev/skills/devops/) |
| [`pulumi-iac`](skills/pulumi-iac/SKILL.md) | Typed infrastructure code with no surprise replaces | [category](https://codexskills.dev/skills/devops/) |
| [`release-automation`](skills/release-automation/SKILL.md) | Versions, changelogs and publishes nobody types | [category](https://codexskills.dev/skills/devops/) |
| [`secrets-management`](skills/secrets-management/SKILL.md) | No plaintext keys, rotation you have rehearsed | [page](https://codexskills.dev/skills/devops/secrets-management/) |
| [`service-mesh-istio`](skills/service-mesh-istio/SKILL.md) | Adopt a mesh for a reason, roll it out safely | [category](https://codexskills.dev/skills/devops/) |
| [`systemd-services`](skills/systemd-services/SKILL.md) | Units that restart sanely and score well on security | [category](https://codexskills.dev/skills/devops/) |
| [`terraform-modules`](skills/terraform-modules/SKILL.md) | Small typed interfaces, refactors with zero destroys | [page](https://codexskills.dev/skills/devops/terraform-modules/) |
| [`terraform-state`](skills/terraform-state/SKILL.md) | Imports, moves and lock fixes with a backup first | [category](https://codexskills.dev/skills/devops/) |
| [`tls-certificates`](skills/tls-certificates/SKILL.md) | Certificates that renew themselves and never surprise you | [category](https://codexskills.dev/skills/devops/) |

### Cloud Platforms

Skills for the platforms you deploy to: AWS CDK, Lambda, IAM, S3, ECS and cost control, Google Cloud Run and GKE, Azure Functions and Bicep, Cloudflare Workers, Pages, D1, R2 and Durable Objects, Vercel, Netlify, Fly.io and plain VPS deploys, plus CDN caching and FinOps.

| Skill | What it does | Docs |
|---|---|---|
| [`aws-api-gateway`](skills/aws-api-gateway/SKILL.md) | Pick the right API type, then lock every route | [category](https://codexskills.dev/skills/cloud/) |
| [`aws-cdk`](skills/aws-cdk/SKILL.md) | Infrastructure code that never replaces your database | [page](https://codexskills.dev/skills/cloud/aws-cdk/) |
| [`aws-cloudfront`](skills/aws-cloudfront/SKILL.md) | High hit ratios without stale deploys | [page](https://codexskills.dev/skills/cloud/aws-cloudfront/) |
| [`aws-cost-optimization`](skills/aws-cost-optimization/SKILL.md) | Every saving traced to a line on the bill | [category](https://codexskills.dev/skills/cloud/) |
| [`aws-ecs-fargate`](skills/aws-ecs-fargate/SKILL.md) | Container deploys that roll themselves back | [category](https://codexskills.dev/skills/cloud/) |
| [`aws-eventbridge`](skills/aws-eventbridge/SKILL.md) | Event routing with tested patterns and no lost events | [category](https://codexskills.dev/skills/cloud/) |
| [`aws-iam-policies`](skills/aws-iam-policies/SKILL.md) | Least privilege you can prove, not promise | [category](https://codexskills.dev/skills/cloud/) |
| [`aws-lambda`](skills/aws-lambda/SKILL.md) | Faster cold starts, no reprocessed batches | [category](https://codexskills.dev/skills/cloud/) |
| [`aws-rds-aurora`](skills/aws-rds-aurora/SKILL.md) | Failovers, upgrades and restores you have rehearsed | [category](https://codexskills.dev/skills/cloud/) |
| [`aws-s3`](skills/aws-s3/SKILL.md) | Private buckets, direct uploads, bounded storage bills | [category](https://codexskills.dev/skills/cloud/) |
| [`aws-sam`](skills/aws-sam/SKILL.md) | Local invokes, reviewed change sets, canary releases | [category](https://codexskills.dev/skills/cloud/) |
| [`aws-sqs-sns`](skills/aws-sqs-sns/SKILL.md) | Queues that never lose or double-charge | [page](https://codexskills.dev/skills/cloud/aws-sqs-sns/) |
| [`aws-step-functions`](skills/aws-step-functions/SKILL.md) | Workflows where every failure has somewhere to go | [category](https://codexskills.dev/skills/cloud/) |
| [`azure-app-service`](skills/azure-app-service/SKILL.md) | Ship through the staging slot, never around it | [category](https://codexskills.dev/skills/cloud/) |
| [`azure-bicep`](skills/azure-bicep/SKILL.md) | Typed templates, a what-if before every deploy | [category](https://codexskills.dev/skills/cloud/) |
| [`azure-entra-id`](skills/azure-entra-id/SKILL.md) | Right OAuth flow, zero client secrets | [category](https://codexskills.dev/skills/cloud/) |
| [`azure-functions`](skills/azure-functions/SKILL.md) | Triggers, bindings and durable workflows done right | [page](https://codexskills.dev/skills/cloud/azure-functions/) |
| [`cdn-caching`](skills/cdn-caching/SKILL.md) | High hit ratios without leaking anyone's page | [category](https://codexskills.dev/skills/cloud/) |
| [`cloud-finops`](skills/cloud-finops/SKILL.md) | Give every cloud dollar an owner and a trend | [category](https://codexskills.dev/skills/cloud/) |
| [`cloudflare-d1`](skills/cloudflare-d1/SKILL.md) | SQLite at the edge, migrated and indexed properly | [page](https://codexskills.dev/skills/cloud/cloudflare-d1/) |
| [`cloudflare-durable-objects`](skills/cloudflare-durable-objects/SKILL.md) | One object per room, state that survives eviction | [page](https://codexskills.dev/skills/cloud/cloudflare-durable-objects/) |
| [`cloudflare-kv-queues`](skills/cloudflare-kv-queues/SKILL.md) | Stop treating KV like a database | [category](https://codexskills.dev/skills/cloud/) |
| [`cloudflare-pages`](skills/cloudflare-pages/SKILL.md) | Headers and redirects that actually apply | [page](https://codexskills.dev/skills/cloud/cloudflare-pages/) |
| [`cloudflare-r2`](skills/cloudflare-r2/SKILL.md) | Zero-egress storage with uploads locked down | [category](https://codexskills.dev/skills/cloud/) |
| [`cloudflare-workers`](skills/cloudflare-workers/SKILL.md) | Edge code that respects the isolate model | [category](https://codexskills.dev/skills/cloud/) |
| [`digitalocean-apps`](skills/digitalocean-apps/SKILL.md) | App specs in git, databases behind trusted sources | [category](https://codexskills.dev/skills/cloud/) |
| [`edge-functions`](skills/edge-functions/SKILL.md) | Run at the edge only what belongs there | [category](https://codexskills.dev/skills/cloud/) |
| [`firebase-hosting`](skills/firebase-hosting/SKILL.md) | Static sites, API rewrites and preview channels | [page](https://codexskills.dev/skills/cloud/firebase-hosting/) |
| [`fly-io`](skills/fly-io/SKILL.md) | Machines, volumes and regions without surprises | [page](https://codexskills.dev/skills/cloud/fly-io/) |
| [`gcp-cloud-functions`](skills/gcp-cloud-functions/SKILL.md) | Event handlers that survive at-least-once delivery | [category](https://codexskills.dev/skills/cloud/) |
| [`gcp-cloud-run`](skills/gcp-cloud-run/SKILL.md) | Private by default, scaled on purpose | [page](https://codexskills.dev/skills/cloud/gcp-cloud-run/) |
| [`gcp-gke`](skills/gcp-gke/SKILL.md) | Autopilot clusters that upgrade without drama | [category](https://codexskills.dev/skills/cloud/) |
| [`gcp-iam`](skills/gcp-iam/SKILL.md) | Least privilege without JSON key files | [category](https://codexskills.dev/skills/cloud/) |
| [`multi-cloud-strategy`](skills/multi-cloud-strategy/SKILL.md) | Pay for portability only where it buys something | [category](https://codexskills.dev/skills/cloud/) |
| [`netlify-deploys`](skills/netlify-deploys/SKILL.md) | Redirects that fire and previews that stay isolated | [category](https://codexskills.dev/skills/cloud/) |
| [`paas-deploys`](skills/paas-deploys/SKILL.md) | Your whole PaaS stack declared in the repo | [page](https://codexskills.dev/skills/cloud/paas-deploys/) |
| [`sst-apps`](skills/sst-apps/SKILL.md) | TypeScript infrastructure with links, not hardcoded ARNs | [page](https://codexskills.dev/skills/cloud/sst-apps/) |
| [`vercel-deployment`](skills/vercel-deployment/SKILL.md) | Previews, env scopes and one-command rollbacks | [page](https://codexskills.dev/skills/cloud/vercel-deployment/) |
| [`vps-deploys`](skills/vps-deploys/SKILL.md) | One server, done properly, with tested backups | [category](https://codexskills.dev/skills/cloud/) |

### Security

Skills for defensive security and authorized testing: OWASP Top 10 and API reviews, penetration testing methodology with scope and rules of engagement, threat modeling, SAST with Semgrep and CodeQL, dependency, container and secret scanning, web hardening such as CSP and security headers, incident response and audit reports.

| Skill | What it does | Docs |
|---|---|---|
| [`active-directory-assessment`](skills/active-directory-assessment/SKILL.md) | Fewer, longer paths to Domain Admins | [category](https://codexskills.dev/skills/security/) |
| [`api-security-testing`](skills/api-security-testing/SKILL.md) | Prove BOLA with two tokens | [page](https://codexskills.dev/skills/security/api-security-testing/) |
| [`authentication-security`](skills/authentication-security/SKILL.md) | Close every side door into the account | [page](https://codexskills.dev/skills/security/authentication-security/) |
| [`bug-bounty-reporting`](skills/bug-bounty-reporting/SKILL.md) | Reports triagers reproduce in five minutes | [page](https://codexskills.dev/skills/security/bug-bounty-reporting/) |
| [`burp-suite-workflows`](skills/burp-suite-workflows/SKILL.md) | Repeater and Intruder, one variable at a time | [page](https://codexskills.dev/skills/security/burp-suite-workflows/) |
| [`cloud-security-posture`](skills/cloud-security-posture/SKILL.md) | Rank by exposure, fix the top ten | [category](https://codexskills.dev/skills/security/) |
| [`codeql-analysis`](skills/codeql-analysis/SKILL.md) | Taint tracking source to sink | [category](https://codexskills.dev/skills/security/) |
| [`container-scanning`](skills/container-scanning/SKILL.md) | Fix the base, not one CVE at a time | [page](https://codexskills.dev/skills/security/container-scanning/) |
| [`content-security-policy`](skills/content-security-policy/SKILL.md) | Strict CSP without breaking checkout | [category](https://codexskills.dev/skills/security/) |
| [`cors-configuration`](skills/cors-configuration/SKILL.md) | Fix the CORS error without opening the API | [category](https://codexskills.dev/skills/security/) |
| [`cryptography-usage`](skills/cryptography-usage/SKILL.md) | Right primitive, right library, nothing homemade | [category](https://codexskills.dev/skills/security/) |
| [`csrf-protection`](skills/csrf-protection/SKILL.md) | Forged requests die at the middleware | [category](https://codexskills.dev/skills/security/) |
| [`ctf-crypto-challenges`](skills/ctf-crypto-challenges/SKILL.md) | Name the broken assumption, script the solve | [page](https://codexskills.dev/skills/security/ctf-crypto-challenges/) |
| [`ctf-web-challenges`](skills/ctf-web-challenges/SKILL.md) | Understand the app, then find the intended bug | [page](https://codexskills.dev/skills/security/ctf-web-challenges/) |
| [`dependency-scanning`](skills/dependency-scanning/SKILL.md) | Triage CVEs to fixes, not alert counts | [page](https://codexskills.dev/skills/security/dependency-scanning/) |
| [`file-upload-security`](skills/file-upload-security/SKILL.md) | Uploads that never run, render or overflow | [category](https://codexskills.dev/skills/security/) |
| [`gdpr-privacy-engineering`](skills/gdpr-privacy-engineering/SKILL.md) | Know every copy of personal data, and delete it | [page](https://codexskills.dev/skills/security/gdpr-privacy-engineering/) |
| [`incident-response`](skills/incident-response/SKILL.md) | Contain fast, keep the evidence, mind the clock | [page](https://codexskills.dev/skills/security/incident-response/) |
| [`log-forensics`](skills/log-forensics/SKILL.md) | Every conclusion backed by a log line | [category](https://codexskills.dev/skills/security/) |
| [`malware-triage`](skills/malware-triage/SKILL.md) | A safe verdict without ever running it | [category](https://codexskills.dev/skills/security/) |
| [`mobile-app-security`](skills/mobile-app-security/SKILL.md) | Treat the app binary as attacker-owned | [category](https://codexskills.dev/skills/security/) |
| [`nmap-scanning`](skills/nmap-scanning/SKILL.md) | Right flags, honest reading of output | [page](https://codexskills.dev/skills/security/nmap-scanning/) |
| [`oauth-security-review`](skills/oauth-security-review/SKILL.md) | Catch the takeover before it ships | [category](https://codexskills.dev/skills/security/) |
| [`owasp-top-10-review`](skills/owasp-top-10-review/SKILL.md) | Find real OWASP bugs at file:line | [page](https://codexskills.dev/skills/security/owasp-top-10-review/) |
| [`password-storage`](skills/password-storage/SKILL.md) | Argon2id now, legacy MD5 rows gone for good | [page](https://codexskills.dev/skills/security/password-storage/) |
| [`pentest-methodology`](skills/pentest-methodology/SKILL.md) | Scope, exploit, document, report | [page](https://codexskills.dev/skills/security/pentest-methodology/) |
| [`recon-osint`](skills/recon-osint/SKILL.md) | Turn a target into a scoped inventory | [category](https://codexskills.dev/skills/security/) |
| [`secret-scanning`](skills/secret-scanning/SKILL.md) | Rotate first, then purge history | [page](https://codexskills.dev/skills/security/secret-scanning/) |
| [`secrets-in-ci`](skills/secrets-in-ci/SKILL.md) | Short-lived OIDC over long-lived keys | [category](https://codexskills.dev/skills/security/) |
| [`secure-code-review`](skills/secure-code-review/SKILL.md) | Security review of a diff, done right | [page](https://codexskills.dev/skills/security/secure-code-review/) |
| [`security-audit-report`](skills/security-audit-report/SKILL.md) | Findings an engineer can fix and an exec can read | [page](https://codexskills.dev/skills/security/security-audit-report/) |
| [`security-headers`](skills/security-headers/SKILL.md) | Every response, every header, one layer | [category](https://codexskills.dev/skills/security/) |
| [`security-logging`](skills/security-logging/SKILL.md) | Logs that answer who, what, where, when | [category](https://codexskills.dev/skills/security/) |
| [`semgrep-sast`](skills/semgrep-sast/SKILL.md) | A ruleset you trust, gated on new bugs | [page](https://codexskills.dev/skills/security/semgrep-sast/) |
| [`soc2-controls`](skills/soc2-controls/SKILL.md) | Controls systems enforce, evidence that pulls itself | [category](https://codexskills.dev/skills/security/) |
| [`sql-injection-prevention`](skills/sql-injection-prevention/SKILL.md) | Bind every value, allowlist every column | [category](https://codexskills.dev/skills/security/) |
| [`ssrf-prevention`](skills/ssrf-prevention/SKILL.md) | Check the IP you connect to, not the URL | [category](https://codexskills.dev/skills/security/) |
| [`supply-chain-security`](skills/supply-chain-security/SKILL.md) | Install what you reviewed, ship what you can prove | [page](https://codexskills.dev/skills/security/supply-chain-security/) |
| [`threat-modeling`](skills/threat-modeling/SKILL.md) | STRIDE threats tied to real data flows | [page](https://codexskills.dev/skills/security/threat-modeling/) |
| [`tls-hardening`](skills/tls-hardening/SKILL.md) | TLS 1.2+ with AEAD only, proven by a scan | [category](https://codexskills.dev/skills/security/) |
| [`token-security`](skills/token-security/SKILL.md) | Keys you can detect, scope, rotate and kill | [category](https://codexskills.dev/skills/security/) |
| [`vulnerability-disclosure`](skills/vulnerability-disclosure/SKILL.md) | Be easy to report to, and answer on time | [category](https://codexskills.dev/skills/security/) |
| [`waf-rules`](skills/waf-rules/SKILL.md) | Count first, block later, except narrowly | [page](https://codexskills.dev/skills/security/waf-rules/) |
| [`web-app-pentest`](skills/web-app-pentest/SKILL.md) | WSTG coverage with an evidence trail | [page](https://codexskills.dev/skills/security/web-app-pentest/) |
| [`xss-prevention`](skills/xss-prevention/SKILL.md) | Encode for the sink, not for the input | [category](https://codexskills.dev/skills/security/) |

### Testing & QA

Skills for tests that catch real bugs and stay green for the right reasons: unit test design, Vitest, Jest, pytest, Go and JUnit suites, Playwright and Cypress end-to-end tests, API and contract testing, load tests with k6, mutation and property-based testing, flaky test triage and CI test selection.

| Skill | What it does | Docs |
|---|---|---|
| [`accessibility-testing`](skills/accessibility-testing/SKILL.md) | axe in CI, humans for what axe cannot see | [category](https://codexskills.dev/skills/testing/) |
| [`api-mocking-msw`](skills/api-mocking-msw/SKILL.md) | Mock the network, not your fetch client | [category](https://codexskills.dev/skills/testing/) |
| [`api-testing`](skills/api-testing/SKILL.md) | Every status a client must handle, checked over HTTP | [page](https://codexskills.dev/skills/testing/api-testing/) |
| [`benchmark-testing`](skills/benchmark-testing/SKILL.md) | Prove it is faster, with error bars | [page](https://codexskills.dev/skills/testing/benchmark-testing/) |
| [`chaos-engineering`](skills/chaos-engineering/SKILL.md) | Break it on purpose, with a hypothesis | [category](https://codexskills.dev/skills/testing/) |
| [`contract-testing`](skills/contract-testing/SKILL.md) | Catch cross-service breakage before either side deploys | [page](https://codexskills.dev/skills/testing/contract-testing/) |
| [`coverage-analysis`](skills/coverage-analysis/SKILL.md) | Gate the diff, ratchet the total, read the gaps | [category](https://codexskills.dev/skills/testing/) |
| [`cypress-e2e`](skills/cypress-e2e/SKILL.md) | Aliased intercepts and cached sessions, no fixed waits | [category](https://codexskills.dev/skills/testing/) |
| [`flaky-test-triage`](skills/flaky-test-triage/SKILL.md) | Name the cause, prove the fix, retire the retry | [page](https://codexskills.dev/skills/testing/flaky-test-triage/) |
| [`fuzz-testing`](skills/fuzz-testing/SKILL.md) | Throw a million inputs at your parser first | [page](https://codexskills.dev/skills/testing/fuzz-testing/) |
| [`go-testing`](skills/go-testing/SKILL.md) | Table tests, race-clean, runnable one case at a time | [category](https://codexskills.dev/skills/testing/) |
| [`integration-testing`](skills/integration-testing/SKILL.md) | Test the seams where production actually breaks | [category](https://codexskills.dev/skills/testing/) |
| [`jest-testing`](skills/jest-testing/SKILL.md) | Mocks that reset, timers that advance, Jest that exits | [category](https://codexskills.dev/skills/testing/) |
| [`junit-5`](skills/junit-5/SKILL.md) | Jupiter tests that are discovered, strict and fluent | [category](https://codexskills.dev/skills/testing/) |
| [`load-testing`](skills/load-testing/SKILL.md) | Answer a capacity question, not just draw a chart | [page](https://codexskills.dev/skills/testing/load-testing/) |
| [`mobile-e2e-testing`](skills/mobile-e2e-testing/SKILL.md) | Few journeys, stable ids, green on every run | [category](https://codexskills.dev/skills/testing/) |
| [`mutation-testing`](skills/mutation-testing/SKILL.md) | Find the bugs your green test suite would ship | [page](https://codexskills.dev/skills/testing/mutation-testing/) |
| [`playwright-e2e`](skills/playwright-e2e/SKILL.md) | Role locators, one login, a trace for every flake | [page](https://codexskills.dev/skills/testing/playwright-e2e/) |
| [`property-based-testing`](skills/property-based-testing/SKILL.md) | State the rule, let the library hunt the counterexample | [category](https://codexskills.dev/skills/testing/) |
| [`pytest-testing`](skills/pytest-testing/SKILL.md) | Fixtures scoped right, cases named, suites parallel | [page](https://codexskills.dev/skills/testing/pytest-testing/) |
| [`react-testing-library`](skills/react-testing-library/SKILL.md) | Find it by role, click it like a user | [page](https://codexskills.dev/skills/testing/react-testing-library/) |
| [`rspec-testing`](skills/rspec-testing/SKILL.md) | Specs that read as sentences and skip needless rows | [category](https://codexskills.dev/skills/testing/) |
| [`selenium-webdriver`](skills/selenium-webdriver/SKILL.md) | Explicit waits, stable locators, a pinned Grid | [page](https://codexskills.dev/skills/testing/selenium-webdriver/) |
| [`snapshot-testing`](skills/snapshot-testing/SKILL.md) | Snapshots small enough to actually review | [category](https://codexskills.dev/skills/testing/) |
| [`test-data-factories`](skills/test-data-factories/SKILL.md) | Valid by default, special only where it matters | [category](https://codexskills.dev/skills/testing/) |
| [`test-impact-analysis`](skills/test-impact-analysis/SKILL.md) | Run the tests a change can break, nothing more | [page](https://codexskills.dev/skills/testing/test-impact-analysis/) |
| [`test-plan-writing`](skills/test-plan-writing/SKILL.md) | A QA plan ranked by risk, not by habit | [category](https://codexskills.dev/skills/testing/) |
| [`test-strategy`](skills/test-strategy/SKILL.md) | Pick the test mix from risks, not diagrams | [page](https://codexskills.dev/skills/testing/test-strategy/) |
| [`testcontainers`](skills/testcontainers/SKILL.md) | Test against real Postgres, not a lookalike | [page](https://codexskills.dev/skills/testing/testcontainers/) |
| [`unit-testing-patterns`](skills/unit-testing-patterns/SKILL.md) | Tests that survive refactors and fail for one reason | [page](https://codexskills.dev/skills/testing/unit-testing-patterns/) |
| [`visual-regression-testing`](skills/visual-regression-testing/SKILL.md) | Every pixel diff is real, every baseline reviewed | [category](https://codexskills.dev/skills/testing/) |
| [`vitest-testing`](skills/vitest-testing/SKILL.md) | Hoisted mocks, named projects, real-browser tests | [page](https://codexskills.dev/skills/testing/vitest-testing/) |

### Performance

Skills for making software measurably faster: Core Web Vitals and Lighthouse, bundle and image weight, React render profiling, CPU and heap profiling for Node, Python, Go and the JVM, flame graphs, memory leaks, HTTP caching, latency budgets and regression gates in CI.

| Skill | What it does | Docs |
|---|---|---|
| [`bundle-size-reduction`](skills/bundle-size-reduction/SKILL.md) | Find the kilobytes that matter and cut them | [page](https://codexskills.dev/skills/performance/bundle-size-reduction/) |
| [`code-splitting`](skills/code-splitting/SKILL.md) | Load each route's code, prefetch the next one | [category](https://codexskills.dev/skills/performance/) |
| [`core-web-vitals`](skills/core-web-vitals/SKILL.md) | Fix the LCP, INP or CLS phase that actually dominates | [page](https://codexskills.dev/skills/performance/core-web-vitals/) |
| [`database-performance-triage`](skills/database-performance-triage/SKILL.md) | Is it the query, the pool, the locks or the app? | [category](https://codexskills.dev/skills/performance/) |
| [`flamegraphs`](skills/flamegraphs/SKILL.md) | Sampled stacks, real symbols, the wide frame named | [page](https://codexskills.dev/skills/performance/flamegraphs/) |
| [`go-pprof`](skills/go-pprof/SKILL.md) | Right profile, right line, benchstat proof | [category](https://codexskills.dev/skills/performance/) |
| [`http-caching`](skills/http-caching/SKILL.md) | Cache assets for a year, HTML for zero seconds | [category](https://codexskills.dev/skills/performance/) |
| [`image-optimization`](skills/image-optimization/SKILL.md) | Smaller images, same pixels, faster hero | [category](https://codexskills.dev/skills/performance/) |
| [`jvm-tuning`](skills/jvm-tuning/SKILL.md) | Collector, heap size, logs: short flags, real data | [page](https://codexskills.dev/skills/performance/jvm-tuning/) |
| [`latency-budgets`](skills/latency-budgets/SKILL.md) | Split p99 across every hop, then set timeouts | [category](https://codexskills.dev/skills/performance/) |
| [`lighthouse-audits`](skills/lighthouse-audits/SKILL.md) | Median-of-five runs and CI assertions that hold | [page](https://codexskills.dev/skills/performance/lighthouse-audits/) |
| [`memory-leak-hunting`](skills/memory-leak-hunting/SKILL.md) | Snapshot, repeat, compare, follow the retainer | [category](https://codexskills.dev/skills/performance/) |
| [`node-profiling`](skills/node-profiling/SKILL.md) | Classify the slowdown, then profile the right thing | [category](https://codexskills.dev/skills/performance/) |
| [`performance-budgets`](skills/performance-budgets/SKILL.md) | Regression gates that fail for real, not for noise | [category](https://codexskills.dev/skills/performance/) |
| [`python-profiling`](skills/python-profiling/SKILL.md) | cProfile, py-spy or memray: the right one first | [page](https://codexskills.dev/skills/performance/python-profiling/) |
| [`react-render-profiling`](skills/react-render-profiling/SKILL.md) | Record the lag, read why it rendered, fix that | [category](https://codexskills.dev/skills/performance/) |
| [`rum-monitoring`](skills/rum-monitoring/SKILL.md) | Field Web Vitals that point at the culprit | [category](https://codexskills.dev/skills/performance/) |
| [`third-party-scripts`](skills/third-party-scripts/SKILL.md) | Price every tag, then load it only when needed | [category](https://codexskills.dev/skills/performance/) |
| [`ttfb-optimization`](skills/ttfb-optimization/SKILL.md) | Split server response time, then cut the big slice | [category](https://codexskills.dev/skills/performance/) |
| [`web-workers`](skills/web-workers/SKILL.md) | Heavy work off the main thread, UI stays responsive | [category](https://codexskills.dev/skills/performance/) |

### Architecture

Skills for decisions that outlive the sprint: architecture decision records, system design reviews, C4 and Mermaid diagrams, domain-driven design, hexagonal and modular-monolith structure, event-driven systems with sagas and outboxes, resilience patterns, capacity planning and incremental migrations.

| Skill | What it does | Docs |
|---|---|---|
| [`adr-backfill`](skills/adr-backfill/SKILL.md) | Recover the decisions your codebase already made and write them down as ADRs | [category](https://codexskills.dev/skills/architecture/) |
| [`api-design-review`](skills/api-design-review/SKILL.md) | Catch contract mistakes before the first client | [category](https://codexskills.dev/skills/architecture/) |
| [`api-gateway-patterns`](skills/api-gateway-patterns/SKILL.md) | A thin edge that never turns into a monolith | [category](https://codexskills.dev/skills/architecture/) |
| [`architecture-decision-records`](skills/architecture-decision-records/SKILL.md) | Record why you chose it, not just what | [page](https://codexskills.dev/skills/architecture/architecture-decision-records/) |
| [`c4-architecture-diagrams`](skills/c4-architecture-diagrams/SKILL.md) | Context, container and component views as code | [category](https://codexskills.dev/skills/architecture/) |
| [`caching-architecture`](skills/caching-architecture/SKILL.md) | Caches with owners, limits and no surprises | [category](https://codexskills.dev/skills/architecture/) |
| [`capacity-planning`](skills/capacity-planning/SKILL.md) | Know which resource runs out first, and when | [category](https://codexskills.dev/skills/architecture/) |
| [`clean-architecture`](skills/clean-architecture/SKILL.md) | The dependency rule, minus the ceremony | [page](https://codexskills.dev/skills/architecture/clean-architecture/) |
| [`dependency-injection`](skills/dependency-injection/SKILL.md) | Constructor wiring that makes tests trivial | [category](https://codexskills.dev/skills/architecture/) |
| [`design-docs-rfcs`](skills/design-docs-rfcs/SKILL.md) | Docs reviewers can approve after one read | [page](https://codexskills.dev/skills/architecture/design-docs-rfcs/) |
| [`design-patterns`](skills/design-patterns/SKILL.md) | Use a pattern only when change demands it | [page](https://codexskills.dev/skills/architecture/design-patterns/) |
| [`distributed-locks`](skills/distributed-locks/SKILL.md) | Leases, fencing tokens, or no lock at all | [category](https://codexskills.dev/skills/architecture/) |
| [`domain-driven-design`](skills/domain-driven-design/SKILL.md) | Model the business rules where they belong | [category](https://codexskills.dev/skills/architecture/) |
| [`event-driven-architecture`](skills/event-driven-architecture/SKILL.md) | Events that survive duplicates, reordering and failure | [page](https://codexskills.dev/skills/architecture/event-driven-architecture/) |
| [`event-sourcing-cqrs`](skills/event-sourcing-cqrs/SKILL.md) | Append-only truth, rebuildable read models | [category](https://codexskills.dev/skills/architecture/) |
| [`hexagonal-architecture`](skills/hexagonal-architecture/SKILL.md) | Keep frameworks and vendors out of your core | [page](https://codexskills.dev/skills/architecture/hexagonal-architecture/) |
| [`mermaid-diagrams`](skills/mermaid-diagrams/SKILL.md) | Diagrams from real code that render first time | [page](https://codexskills.dev/skills/architecture/mermaid-diagrams/) |
| [`microservice-boundaries`](skills/microservice-boundaries/SKILL.md) | Cut services where change and data actually split | [category](https://codexskills.dev/skills/architecture/) |
| [`modular-monolith`](skills/modular-monolith/SKILL.md) | Service-grade boundaries in one deployable | [category](https://codexskills.dev/skills/architecture/) |
| [`multi-region-architecture`](skills/multi-region-architecture/SKILL.md) | Survive a region outage with numbers to prove it | [page](https://codexskills.dev/skills/architecture/multi-region-architecture/) |
| [`outbox-pattern`](skills/outbox-pattern/SKILL.md) | Publish if and only if the transaction committed | [category](https://codexskills.dev/skills/architecture/) |
| [`resilience-patterns`](skills/resilience-patterns/SKILL.md) | Stop one slow dependency from taking you down | [category](https://codexskills.dev/skills/architecture/) |
| [`saga-pattern`](skills/saga-pattern/SKILL.md) | Multi-service transactions that undo themselves | [category](https://codexskills.dev/skills/architecture/) |
| [`strangler-fig-migration`](skills/strangler-fig-migration/SKILL.md) | Replace legacy one slice at a time, reversibly | [page](https://codexskills.dev/skills/architecture/strangler-fig-migration/) |
| [`system-design-review`](skills/system-design-review/SKILL.md) | Find what breaks first, with the math to prove it | [category](https://codexskills.dev/skills/architecture/) |
| [`twelve-factor-apps`](skills/twelve-factor-apps/SKILL.md) | One build, any environment, kill it anytime | [category](https://codexskills.dev/skills/architecture/) |

### Documents & Office

Skills for the files people actually exchange: reading, generating and filling PDFs, Word .docx documents with styles and tracked changes, Excel .xlsx workbooks with real formulas and pivots, PowerPoint .pptx decks, document conversion with Pandoc, LaTeX and Typst, OCR, redaction and Google Docs and Sheets automation.

| Skill | What it does | Docs |
|---|---|---|
| [`csv-processing`](skills/csv-processing/SKILL.md) | Big, messy CSVs cleaned without losing a digit | [category](https://codexskills.dev/skills/documents/) |
| [`developer-portal-launch`](skills/developer-portal-launch/SKILL.md) | A developer portal built around the first successful call, with TTFC measured | [category](https://codexskills.dev/skills/documents/) |
| [`document-conversion`](skills/document-conversion/SKILL.md) | Format conversions that never drop content silently | [page](https://codexskills.dev/skills/documents/document-conversion/) |
| [`document-redaction`](skills/document-redaction/SKILL.md) | Remove the text, not just paint over it | [category](https://codexskills.dev/skills/documents/) |
| [`docx-documents`](skills/docx-documents/SKILL.md) | Word files built on styles, not hacks | [page](https://codexskills.dev/skills/documents/docx-documents/) |
| [`docx-templates`](skills/docx-templates/SKILL.md) | Business owns the layout, code owns the data | [page](https://codexskills.dev/skills/documents/docx-templates/) |
| [`epub-ebooks`](skills/epub-ebooks/SKILL.md) | Ebooks that pass EPUBCheck the first time | [category](https://codexskills.dev/skills/documents/) |
| [`excel-charts-pivots`](skills/excel-charts-pivots/SKILL.md) | Native charts and pivots that reconcile to the data | [category](https://codexskills.dev/skills/documents/) |
| [`excel-formulas`](skills/excel-formulas/SKILL.md) | Formulas that survive missing keys and new rows | [page](https://codexskills.dev/skills/documents/excel-formulas/) |
| [`form-data-extraction`](skills/form-data-extraction/SKILL.md) | Invoice fields as validated JSON, not guesses | [page](https://codexskills.dev/skills/documents/form-data-extraction/) |
| [`google-docs-automation`](skills/google-docs-automation/SKILL.md) | Template copies in, finished Docs and Slides out | [category](https://codexskills.dev/skills/documents/) |
| [`google-sheets-automation`](skills/google-sheets-automation/SKILL.md) | Batched, idempotent syncs that survive quotas | [page](https://codexskills.dev/skills/documents/google-sheets-automation/) |
| [`html-to-pdf`](skills/html-to-pdf/SKILL.md) | Print CSS and Chromium, no surprise blank pages | [category](https://codexskills.dev/skills/documents/) |
| [`invoice-generation`](skills/invoice-generation/SKILL.md) | Invoices whose totals add up to the cent | [category](https://codexskills.dev/skills/documents/) |
| [`latex-documents`](skills/latex-documents/SKILL.md) | One-command LaTeX builds with zero undefined refs | [category](https://codexskills.dev/skills/documents/) |
| [`mail-merge`](skills/mail-merge/SKILL.md) | Spreadsheet in, proofed letters out, nothing skipped | [category](https://codexskills.dev/skills/documents/) |
| [`markdown-documents`](skills/markdown-documents/SKILL.md) | Markdown that renders right everywhere it lands | [page](https://codexskills.dev/skills/documents/markdown-documents/) |
| [`ocr-documents`](skills/ocr-documents/SKILL.md) | Searchable scans with measured, not assumed, accuracy | [page](https://codexskills.dev/skills/documents/ocr-documents/) |
| [`pdf-accessibility`](skills/pdf-accessibility/SKILL.md) | Tagged PDFs that pass PDF/UA and real readers | [page](https://codexskills.dev/skills/documents/pdf-accessibility/) |
| [`pdf-forms`](skills/pdf-forms/SKILL.md) | Fill any AcroForm so every viewer shows it | [page](https://codexskills.dev/skills/documents/pdf-forms/) |
| [`pdf-generation`](skills/pdf-generation/SKILL.md) | Data in, print-ready PDF out, every time | [page](https://codexskills.dev/skills/documents/pdf-generation/) |
| [`pdf-merge-split`](skills/pdf-merge-split/SKILL.md) | Right pages, right order, right size | [category](https://codexskills.dev/skills/documents/) |
| [`pdf-processing`](skills/pdf-processing/SKILL.md) | Get clean text and tables out of any PDF | [page](https://codexskills.dev/skills/documents/pdf-processing/) |
| [`pptx-presentations`](skills/pptx-presentations/SKILL.md) | Template-true slides with charts you can edit | [page](https://codexskills.dev/skills/documents/pptx-presentations/) |
| [`report-generation`](skills/report-generation/SKILL.md) | Charts, numbers and prose from one source of truth | [page](https://codexskills.dev/skills/documents/report-generation/) |
| [`resume-builder`](skills/resume-builder/SKILL.md) | ATS-proof resumes from one honest source file | [category](https://codexskills.dev/skills/documents/) |
| [`slide-deck-design`](skills/slide-deck-design/SKILL.md) | Titles that tell the story on their own | [category](https://codexskills.dev/skills/documents/) |
| [`spreadsheet-auditing`](skills/spreadsheet-auditing/SKILL.md) | Find the broken formula before the board does | [page](https://codexskills.dev/skills/documents/spreadsheet-auditing/) |
| [`typst-documents`](skills/typst-documents/SKILL.md) | Typst templates that compile fast and warning-free | [page](https://codexskills.dev/skills/documents/typst-documents/) |
| [`word-tracked-changes`](skills/word-tracked-changes/SKILL.md) | Redlines Word opens without a repair prompt | [page](https://codexskills.dev/skills/documents/word-tracked-changes/) |
| [`xlsx-spreadsheets`](skills/xlsx-spreadsheets/SKILL.md) | Workbooks with live formulas that open clean | [page](https://codexskills.dev/skills/documents/xlsx-spreadsheets/) |

### Design & UX

Skills for interfaces that look intentional: a method for distinctive frontend design, UI critiques, design systems and tokens, Figma-to-code handoff, color and type systems, layout grids, landing pages and dashboards, form UX, motion, dark mode, SVG logos and illustrations, and email templates that render everywhere.

| Skill | What it does | Docs |
|---|---|---|
| [`brand-guidelines`](skills/brand-guidelines/SKILL.md) | A brand book anyone can follow without asking | [page](https://codexskills.dev/skills/design/brand-guidelines/) |
| [`color-contrast-accessibility`](skills/color-contrast-accessibility/SKILL.md) | Measured ratios for every color pair you ship | [category](https://codexskills.dev/skills/design/) |
| [`color-systems`](skills/color-systems/SKILL.md) | Even OKLCH ramps, semantic roles, contrast that passes | [category](https://codexskills.dev/skills/design/) |
| [`dark-mode-theming`](skills/dark-mode-theming/SKILL.md) | Right theme on first paint, designed not inverted | [page](https://codexskills.dev/skills/design/dark-mode-theming/) |
| [`dashboard-design`](skills/dashboard-design/SKILL.md) | Answer the top questions in ten seconds | [page](https://codexskills.dev/skills/design/dashboard-design/) |
| [`data-visualization-design`](skills/data-visualization-design/SKILL.md) | Charts that state their point in five seconds | [category](https://codexskills.dev/skills/design/) |
| [`design-handoff`](skills/design-handoff/SKILL.md) | Specs engineers can build without a meeting | [category](https://codexskills.dev/skills/design/) |
| [`design-systems`](skills/design-systems/SKILL.md) | A shared UI library teams actually adopt | [category](https://codexskills.dev/skills/design/) |
| [`design-tokens`](skills/design-tokens/SKILL.md) | Name roles once, theme every platform from one source | [page](https://codexskills.dev/skills/design/design-tokens/) |
| [`email-template-design`](skills/email-template-design/SKILL.md) | HTML email that survives Outlook and dark mode | [category](https://codexskills.dev/skills/design/) |
| [`figma-to-code`](skills/figma-to-code/SKILL.md) | Match the frame using your own components and tokens | [category](https://codexskills.dev/skills/design/) |
| [`form-ux`](skills/form-ux/SKILL.md) | Forms people finish on the first try | [category](https://codexskills.dev/skills/design/) |
| [`frontend-design`](skills/frontend-design/SKILL.md) | Interfaces with a point of view, not a template | [page](https://codexskills.dev/skills/design/frontend-design/) |
| [`generative-art`](skills/generative-art/SKILL.md) | Seeded algorithms that make keepers, not demos | [category](https://codexskills.dev/skills/design/) |
| [`icon-systems`](skills/icon-systems/SKILL.md) | One icon family, crisp, themed and labelled | [page](https://codexskills.dev/skills/design/icon-systems/) |
| [`landing-page-design`](skills/landing-page-design/SKILL.md) | Every section answers the visitor's next question | [page](https://codexskills.dev/skills/design/landing-page-design/) |
| [`layout-grids`](skills/layout-grids/SKILL.md) | One spacing scale, edges that line up | [category](https://codexskills.dev/skills/design/) |
| [`micro-interactions`](skills/micro-interactions/SKILL.md) | Feedback that answers did-it-work in 100 ms | [category](https://codexskills.dev/skills/design/) |
| [`mobile-ui-patterns`](skills/mobile-ui-patterns/SKILL.md) | Thumb-first screens that respect the platform | [page](https://codexskills.dev/skills/design/mobile-ui-patterns/) |
| [`motion-design-principles`](skills/motion-design-principles/SKILL.md) | UI motion that explains, then gets out of the way | [page](https://codexskills.dev/skills/design/motion-design-principles/) |
| [`onboarding-empty-states`](skills/onboarding-empty-states/SKILL.md) | From signup to first value in fewer steps | [page](https://codexskills.dev/skills/design/onboarding-empty-states/) |
| [`responsive-design`](skills/responsive-design/SKILL.md) | Layouts that hold at every width, not three | [category](https://codexskills.dev/skills/design/) |
| [`svg-illustration`](skills/svg-illustration/SKILL.md) | Hand-written SVG art you can still edit later | [category](https://codexskills.dev/skills/design/) |
| [`svg-logo-design`](skills/svg-logo-design/SKILL.md) | Marks that hold up at 16px and on a billboard | [category](https://codexskills.dev/skills/design/) |
| [`typography-systems`](skills/typography-systems/SKILL.md) | A short named type scale that reads well at any width | [page](https://codexskills.dev/skills/design/typography-systems/) |
| [`ui-copy-states`](skills/ui-copy-states/SKILL.md) | No blank screens, vague errors or mute buttons | [category](https://codexskills.dev/skills/design/) |
| [`ui-design-review`](skills/ui-design-review/SKILL.md) | Critique backed by screenshots and measurements | [page](https://codexskills.dev/skills/design/ui-design-review/) |
| [`usability-heuristics`](skills/usability-heuristics/SKILL.md) | Nielsen-based UX audits with evidence and fixes | [category](https://codexskills.dev/skills/design/) |
| [`user-flows`](skills/user-flows/SKILL.md) | Map every path, not just the happy one | [category](https://codexskills.dev/skills/design/) |
| [`wireframing`](skills/wireframing/SKILL.md) | Settle structure before anyone argues about color | [category](https://codexskills.dev/skills/design/) |

### Writing & Docs

Skills for words that do a job: technical writing, READMEs that get people running, API references, docs-as-code sites, Diataxis structure, runbooks, release notes, postmortems, proposals, error messages and CLI help text, plus copy editing and plain-language rewrites.

| Skill | What it does | Docs |
|---|---|---|
| [`academic-writing`](skills/academic-writing/SKILL.md) | One clear contribution, every claim backed | [page](https://codexskills.dev/skills/writing/academic-writing/) |
| [`api-documentation`](skills/api-documentation/SKILL.md) | Reference from the spec, guides from real calls | [category](https://codexskills.dev/skills/writing/) |
| [`blog-post-writing`](skills/blog-post-writing/SKILL.md) | One idea, real evidence, nothing confidential | [page](https://codexskills.dev/skills/writing/blog-post-writing/) |
| [`changelog-to-announcement`](skills/changelog-to-announcement/SKILL.md) | From commit-speak to a launch people care about | [category](https://codexskills.dev/skills/writing/) |
| [`cli-help-text`](skills/cli-help-text/SKILL.md) | A --help screen users can copy from | [category](https://codexskills.dev/skills/writing/) |
| [`copy-editing`](skills/copy-editing/SKILL.md) | Tighter text that still sounds like the author | [category](https://codexskills.dev/skills/writing/) |
| [`diataxis-docs`](skills/diataxis-docs/SKILL.md) | One page, one reader need | [category](https://codexskills.dev/skills/writing/) |
| [`docs-as-code`](skills/docs-as-code/SKILL.md) | Docs that ship in the same PR as the code | [category](https://codexskills.dev/skills/writing/) |
| [`docstrings`](skills/docstrings/SKILL.md) | Document the contract, not the signature | [category](https://codexskills.dev/skills/writing/) |
| [`documentation-audit`](skills/documentation-audit/SKILL.md) | Find the wrong docs before the broken links | [category](https://codexskills.dev/skills/writing/) |
| [`error-messages`](skills/error-messages/SKILL.md) | What happened, why, and what to do next | [category](https://codexskills.dev/skills/writing/) |
| [`ghostwriting-voice`](skills/ghostwriting-voice/SKILL.md) | Sound like the author, from their own samples | [category](https://codexskills.dev/skills/writing/) |
| [`grant-writing`](skills/grant-writing/SKILL.md) | Compliant, reviewer-ready proposals you still author | [category](https://codexskills.dev/skills/writing/) |
| [`localization-workflow`](skills/localization-workflow/SKILL.md) | Strings in, translations back, no broken placeholders | [category](https://codexskills.dev/skills/writing/) |
| [`meeting-notes`](skills/meeting-notes/SKILL.md) | Decisions and owners first, no invented commitments | [category](https://codexskills.dev/skills/writing/) |
| [`plain-language`](skills/plain-language/SKILL.md) | Understood on the first read by anyone | [page](https://codexskills.dev/skills/writing/plain-language/) |
| [`postmortem-writing`](skills/postmortem-writing/SKILL.md) | Outage write-ups that change something | [page](https://codexskills.dev/skills/writing/postmortem-writing/) |
| [`professional-email`](skills/professional-email/SKILL.md) | The ask in line one, the right tone, nothing sent unseen | [page](https://codexskills.dev/skills/writing/professional-email/) |
| [`proposal-writing`](skills/proposal-writing/SKILL.md) | Business cases a busy executive can approve | [category](https://codexskills.dev/skills/writing/) |
| [`readme-writing`](skills/readme-writing/SKILL.md) | From repo page to first result in five minutes | [page](https://codexskills.dev/skills/writing/readme-writing/) |
| [`release-notes`](skills/release-notes/SKILL.md) | Say what changed for the user, breaking first | [page](https://codexskills.dev/skills/writing/release-notes/) |
| [`runbooks`](skills/runbooks/SKILL.md) | Procedures a tired on-call engineer can follow | [category](https://codexskills.dev/skills/writing/) |
| [`style-guide-creation`](skills/style-guide-creation/SKILL.md) | A short house style that a linter enforces | [page](https://codexskills.dev/skills/writing/style-guide-creation/) |
| [`technical-writing`](skills/technical-writing/SKILL.md) | Lead with the answer, prove every claim | [category](https://codexskills.dev/skills/writing/) |
| [`tutorial-writing`](skills/tutorial-writing/SKILL.md) | Tutorials tested from a clean machine, step by step | [category](https://codexskills.dev/skills/writing/) |

### Growth & SEO

Skills for getting found and converting: technical SEO audits, on-page optimization, keyword research, JSON-LD schema, programmatic SEO without thin pages, AI search visibility, Search Console and GA4 analysis, PostHog, conversion optimization, A/B tests, landing page copy, email and launch playbooks.

| Skill | What it does | Docs |
|---|---|---|
| [`ab-testing`](skills/ab-testing/SKILL.md) | Size it, check SRM, then trust the readout | [page](https://codexskills.dev/skills/marketing/ab-testing/) |
| [`ad-copy`](skills/ad-copy/SKILL.md) | Variants that differ in idea, not in synonyms | [category](https://codexskills.dev/skills/marketing/) |
| [`ai-search-optimization`](skills/ai-search-optimization/SKILL.md) | Get cited by answer engines without tricks | [page](https://codexskills.dev/skills/marketing/ai-search-optimization/) |
| [`app-store-optimization`](skills/app-store-optimization/SKILL.md) | Every indexed character earning its place | [page](https://codexskills.dev/skills/marketing/app-store-optimization/) |
| [`brand-voice`](skills/brand-voice/SKILL.md) | A voice guide made of examples, enforced by lint | [page](https://codexskills.dev/skills/marketing/brand-voice/) |
| [`cold-email-outreach`](skills/cold-email-outreach/SKILL.md) | Small, researched, compliant B2B outreach | [category](https://codexskills.dev/skills/marketing/) |
| [`competitor-analysis`](skills/competitor-analysis/SKILL.md) | Sourced rival research that ends in decisions | [category](https://codexskills.dev/skills/marketing/) |
| [`content-briefs`](skills/content-briefs/SKILL.md) | Briefs that tell writers what the SERP is missing | [page](https://codexskills.dev/skills/marketing/content-briefs/) |
| [`conversion-rate-optimization`](skills/conversion-rate-optimization/SKILL.md) | Find the leak before rewriting the hero | [category](https://codexskills.dev/skills/marketing/) |
| [`email-marketing`](skills/email-marketing/SKILL.md) | Lifecycle email that lands in the inbox | [category](https://codexskills.dev/skills/marketing/) |
| [`ga4-analytics`](skills/ga4-analytics/SKILL.md) | Events that fire once and match your backend | [category](https://codexskills.dev/skills/marketing/) |
| [`google-search-console`](skills/google-search-console/SKILL.md) | Explain the drop, then find the next clicks | [page](https://codexskills.dev/skills/marketing/google-search-console/) |
| [`hreflang-international-seo`](skills/hreflang-international-seo/SKILL.md) | The right country version in every market | [category](https://codexskills.dev/skills/marketing/) |
| [`internal-linking`](skills/internal-linking/SKILL.md) | Route crawlers and readers to the pages that matter | [page](https://codexskills.dev/skills/marketing/internal-linking/) |
| [`keyword-research`](skills/keyword-research/SKILL.md) | A keyword map with one page per intent | [page](https://codexskills.dev/skills/marketing/keyword-research/) |
| [`landing-page-copy`](skills/landing-page-copy/SKILL.md) | Headlines a competitor could not reuse | [page](https://codexskills.dev/skills/marketing/landing-page-copy/) |
| [`launch-week-playbook`](skills/launch-week-playbook/SKILL.md) | Ship a developer launch week that stays up, follows the rules, and gets measured | [category](https://codexskills.dev/skills/marketing/) |
| [`local-seo`](skills/local-seo/SKILL.md) | Win the map pack without breaking Google's rules | [category](https://codexskills.dev/skills/marketing/) |
| [`newsletter-growth`](skills/newsletter-growth/SKILL.md) | Grow net active readers, not the send count | [category](https://codexskills.dev/skills/marketing/) |
| [`nextjs-seo`](skills/nextjs-seo/SKILL.md) | Metadata, sitemaps and canonicals the App Router way | [page](https://codexskills.dev/skills/marketing/nextjs-seo/) |
| [`on-page-seo`](skills/on-page-seo/SKILL.md) | Make one page the best answer for one query | [page](https://codexskills.dev/skills/marketing/on-page-seo/) |
| [`posthog-analytics`](skills/posthog-analytics/SKILL.md) | One person per user, flags without flicker | [category](https://codexskills.dev/skills/marketing/) |
| [`pricing-page`](skills/pricing-page/SKILL.md) | Pick a plan in ten seconds, pay what you saw | [category](https://codexskills.dev/skills/marketing/) |
| [`product-launch`](skills/product-launch/SKILL.md) | Product Hunt and Show HN without the cringe | [page](https://codexskills.dev/skills/marketing/product-launch/) |
| [`programmatic-seo`](skills/programmatic-seo/SKILL.md) | Thousands of pages, none of them thin | [page](https://codexskills.dev/skills/marketing/programmatic-seo/) |
| [`referral-programs`](skills/referral-programs/SKILL.md) | Reward real customers, not signup farms | [category](https://codexskills.dev/skills/marketing/) |
| [`schema-markup`](skills/schema-markup/SKILL.md) | JSON-LD that matches the page and passes Google | [page](https://codexskills.dev/skills/marketing/schema-markup/) |
| [`seo-content-writing`](skills/seo-content-writing/SKILL.md) | Articles that answer first and prove experience | [category](https://codexskills.dev/skills/marketing/) |
| [`seo-migrations`](skills/seo-migrations/SKILL.md) | Move the site, keep the rankings | [category](https://codexskills.dev/skills/marketing/) |
| [`sitemaps-robots`](skills/sitemaps-robots/SKILL.md) | Crawl rules Google actually reads the way you meant | [category](https://codexskills.dev/skills/marketing/) |
| [`social-media-content`](skills/social-media-content/SKILL.md) | One idea, written natively for each network | [category](https://codexskills.dev/skills/marketing/) |
| [`technical-seo-audit`](skills/technical-seo-audit/SKILL.md) | Find what stops Google indexing your pages | [page](https://codexskills.dev/skills/marketing/technical-seo-audit/) |
| [`utm-attribution`](skills/utm-attribution/SKILL.md) | One lowercase convention, zero Unassigned traffic | [category](https://codexskills.dev/skills/marketing/) |

### Product Management

Skills for the product side of building software: PRDs engineers can build from, user stories with acceptance criteria, outcome roadmaps and OKRs, honest prioritization, metric trees, customer interviews and jobs-to-be-done, MVP scoping, tracking plans and go-to-market plans.

| Skill | What it does | Docs |
|---|---|---|
| [`acceptance-criteria`](skills/acceptance-criteria/SKILL.md) | Given/When/Then that testers cannot argue over | [category](https://codexskills.dev/skills/product/) |
| [`aha-moment-discovery`](skills/aha-moment-discovery/SKILL.md) | Find the early behaviour that predicts retention and aim onboarding at it | [category](https://codexskills.dev/skills/product/) |
| [`analytics-tracking-plan`](skills/analytics-tracking-plan/SKILL.md) | One event taxonomy, enforced in code | [page](https://codexskills.dev/skills/product/analytics-tracking-plan/) |
| [`beta-programs`](skills/beta-programs/SKILL.md) | Betas with exit criteria, not endless soft launches | [category](https://codexskills.dev/skills/product/) |
| [`competitive-teardown`](skills/competitive-teardown/SKILL.md) | Same task, both products, every claim sourced | [page](https://codexskills.dev/skills/product/competitive-teardown/) |
| [`customer-interviews`](skills/customer-interviews/SKILL.md) | Ask about last Tuesday, not someday | [category](https://codexskills.dev/skills/product/) |
| [`feature-specs`](skills/feature-specs/SKILL.md) | One page with every state decided | [category](https://codexskills.dev/skills/product/) |
| [`feedback-triage`](skills/feedback-triage/SKILL.md) | Turn feature requests into ranked customer problems | [category](https://codexskills.dev/skills/product/) |
| [`go-to-market-plan`](skills/go-to-market-plan/SKILL.md) | Launch sized to the change, every task owned | [page](https://codexskills.dev/skills/product/go-to-market-plan/) |
| [`jobs-to-be-done`](skills/jobs-to-be-done/SKILL.md) | Find the progress customers hire you for | [category](https://codexskills.dev/skills/product/) |
| [`mvp-scoping`](skills/mvp-scoping/SKILL.md) | Test the assumption that could kill it, nothing more | [page](https://codexskills.dev/skills/product/mvp-scoping/) |
| [`okr-writing`](skills/okr-writing/SKILL.md) | Key results that measure outcomes, not to-do lists | [category](https://codexskills.dev/skills/product/) |
| [`prd-writing`](skills/prd-writing/SKILL.md) | Requirements an engineer can estimate on first read | [page](https://codexskills.dev/skills/product/prd-writing/) |
| [`pricing-strategy`](skills/pricing-strategy/SKILL.md) | Price on the value metric, backed by WTP data | [page](https://codexskills.dev/skills/product/pricing-strategy/) |
| [`prioritization-frameworks`](skills/prioritization-frameworks/SKILL.md) | RICE, WSJF and Kano scores you can defend | [category](https://codexskills.dev/skills/product/) |
| [`product-analytics-rollout`](skills/product-analytics-rollout/SKILL.md) | A typed, tested, governed analytics plan your code cannot drift from | [category](https://codexskills.dev/skills/product/) |
| [`product-discovery`](skills/product-discovery/SKILL.md) | Test the riskiest assumption before writing code | [category](https://codexskills.dev/skills/product/) |
| [`product-metrics`](skills/product-metrics/SKILL.md) | A north star, a metric tree and unarguable definitions | [category](https://codexskills.dev/skills/product/) |
| [`roadmap-planning`](skills/roadmap-planning/SKILL.md) | Problems and metrics on the roadmap, not feature dates | [page](https://codexskills.dev/skills/product/roadmap-planning/) |
| [`sprint-planning`](skills/sprint-planning/SKILL.md) | Commit to the low end of real velocity | [category](https://codexskills.dev/skills/product/) |
| [`user-research-synthesis`](skills/user-research-synthesis/SKILL.md) | Insights traceable to the people who said them | [category](https://codexskills.dev/skills/product/) |
| [`user-stories`](skills/user-stories/SKILL.md) | Thin vertical slices a team can finish in a sprint | [category](https://codexskills.dev/skills/product/) |

### Research

Skills for careful research: multi-source deep research with citations, literature and systematic reviews, critical paper reading, fact-checking against primary sources, market sizing, survey design, technology evaluations with scored matrices and technical due diligence.

| Skill | What it does | Docs |
|---|---|---|
| [`benchmark-comparisons`](skills/benchmark-comparisons/SKILL.md) | X vs Y results a maintainer would call fair | [category](https://codexskills.dev/skills/research/) |
| [`citation-management`](skills/citation-management/SKILL.md) | One clean .bib, zero broken citations | [page](https://codexskills.dev/skills/research/citation-management/) |
| [`competitive-intelligence`](skills/competitive-intelligence/SKILL.md) | A dated record of every competitor move | [category](https://codexskills.dev/skills/research/) |
| [`deep-research`](skills/deep-research/SKILL.md) | Cited answers with confidence, not confident guesses | [page](https://codexskills.dev/skills/research/deep-research/) |
| [`fact-checking`](skills/fact-checking/SKILL.md) | Trace every claim back to where it started | [category](https://codexskills.dev/skills/research/) |
| [`literature-review`](skills/literature-review/SKILL.md) | Themes and gaps, not a pile of paper summaries | [page](https://codexskills.dev/skills/research/literature-review/) |
| [`market-research`](skills/market-research/SKILL.md) | TAM you can defend line by line | [category](https://codexskills.dev/skills/research/) |
| [`paper-reading`](skills/paper-reading/SKILL.md) | What the paper claims vs what it proves | [category](https://codexskills.dev/skills/research/) |
| [`patent-search`](skills/patent-search/SKILL.md) | Prior art your patent attorney can use | [category](https://codexskills.dev/skills/research/) |
| [`research-synthesis`](skills/research-synthesis/SKILL.md) | From a pile of findings to one defensible call | [category](https://codexskills.dev/skills/research/) |
| [`survey-design`](skills/survey-design/SKILL.md) | Questions that measure one thing, honestly | [category](https://codexskills.dev/skills/research/) |
| [`systematic-review`](skills/systematic-review/SKILL.md) | PRISMA rigor from protocol to flow diagram | [category](https://codexskills.dev/skills/research/) |
| [`technical-due-diligence`](skills/technical-due-diligence/SKILL.md) | Know what the codebase costs before you sign | [page](https://codexskills.dev/skills/research/technical-due-diligence/) |
| [`technology-evaluation`](skills/technology-evaluation/SKILL.md) | Pick the library your on-call team will thank you for | [category](https://codexskills.dev/skills/research/) |
| [`trend-analysis`](skills/trend-analysis/SKILL.md) | Tell a real trend from a hype spike | [category](https://codexskills.dev/skills/research/) |

### Integrations

Skills for wiring products to the services they depend on: Stripe payments, billing and Connect, Slack, Discord and Telegram bots, GitHub API and Apps, Linear, Jira and Notion, Google Workspace and Microsoft Graph, Salesforce and HubSpot, Shopify and WordPress, maps, calendars and e-signatures.

| Skill | What it does | Docs |
|---|---|---|
| [`airtable-api`](skills/airtable-api/SKILL.md) | Upsert ten at a time and never trip the 30s penalty | [category](https://codexskills.dev/skills/integrations/) |
| [`algolia-search`](skills/algolia-search/SKILL.md) | Relevance settings in git, zero-downtime reindexes | [category](https://codexskills.dev/skills/integrations/) |
| [`calendar-integrations`](skills/calendar-integrations/SKILL.md) | Events at the right time, in every calendar app | [category](https://codexskills.dev/skills/integrations/) |
| [`clerk-auth`](skills/clerk-auth/SKILL.md) | Clerk sign-in with checks where the data lives | [category](https://codexskills.dev/skills/integrations/) |
| [`discord-bots`](skills/discord-bots/SKILL.md) | Slash commands that always answer in time | [page](https://codexskills.dev/skills/integrations/discord-bots/) |
| [`docusign-esign`](skills/docusign-esign/SKILL.md) | Contracts signed in-app, status from verified webhooks | [category](https://codexskills.dev/skills/integrations/) |
| [`firebase-auth`](skills/firebase-auth/SKILL.md) | Verified tokens, claims-based roles, emulator-tested | [page](https://codexskills.dev/skills/integrations/firebase-auth/) |
| [`github-api`](skills/github-api/SKILL.md) | Paginate to the end, stay under every rate limit | [category](https://codexskills.dev/skills/integrations/) |
| [`github-apps`](skills/github-apps/SKILL.md) | Least-privilege bots with short-lived tokens | [category](https://codexskills.dev/skills/integrations/) |
| [`gmail-api`](skills/gmail-api/SKILL.md) | Inbox bots that reply in-thread and sync by history | [category](https://codexskills.dev/skills/integrations/) |
| [`google-drive-api`](skills/google-drive-api/SKILL.md) | Upload, export and sync Drive files by ID | [category](https://codexskills.dev/skills/integrations/) |
| [`google-workspace-apis`](skills/google-workspace-apis/SKILL.md) | Right principal, smallest scope, no stray keys | [page](https://codexskills.dev/skills/integrations/google-workspace-apis/) |
| [`headless-cms`](skills/headless-cms/SKILL.md) | Typed content, instant publish, safe previews | [page](https://codexskills.dev/skills/integrations/headless-cms/) |
| [`hubspot-api`](skills/hubspot-api/SKILL.md) | CRM syncs that upsert, associate and never duplicate | [category](https://codexskills.dev/skills/integrations/) |
| [`jira-automation`](skills/jira-automation/SKILL.md) | Bulk-edit Jira safely, from JQL to proof | [page](https://codexskills.dev/skills/integrations/jira-automation/) |
| [`linear-api`](skills/linear-api/SKILL.md) | Sync issues into Linear without duplicates or loops | [category](https://codexskills.dev/skills/integrations/) |
| [`maps-integration`](skills/maps-integration/SKILL.md) | Fast maps, restricted keys, coordinates the right way round | [category](https://codexskills.dev/skills/integrations/) |
| [`merchant-of-record-payments`](skills/merchant-of-record-payments/SKILL.md) | Sell worldwide and let the MoR handle the VAT | [page](https://codexskills.dev/skills/integrations/merchant-of-record-payments/) |
| [`microsoft-graph`](skills/microsoft-graph/SKILL.md) | Outlook, Teams and OneDrive with least privilege | [page](https://codexskills.dev/skills/integrations/microsoft-graph/) |
| [`notion-api`](skills/notion-api/SKILL.md) | Sync with Notion databases without 404 surprises | [category](https://codexskills.dev/skills/integrations/) |
| [`oauth-integrations`](skills/oauth-integrations/SKILL.md) | Connect accounts once, refresh tokens without races | [page](https://codexskills.dev/skills/integrations/oauth-integrations/) |
| [`openapi-client-generation`](skills/openapi-client-generation/SKILL.md) | Typed clients from the spec, regenerated in one command | [page](https://codexskills.dev/skills/integrations/openapi-client-generation/) |
| [`paypal-integration`](skills/paypal-integration/SKILL.md) | Server-side PayPal orders that capture exactly once | [page](https://codexskills.dev/skills/integrations/paypal-integration/) |
| [`plaid-integration`](skills/plaid-integration/SKILL.md) | Bank connections that sync cleanly and stay connected | [category](https://codexskills.dev/skills/integrations/) |
| [`salesforce-api`](skills/salesforce-api/SKILL.md) | Upsert by external ID, bulk-load without burning limits | [category](https://codexskills.dev/skills/integrations/) |
| [`segment-cdp`](skills/segment-cdp/SKILL.md) | One event plan, clean identity, every destination | [category](https://codexskills.dev/skills/integrations/) |
| [`sentry-integration`](skills/sentry-integration/SKILL.md) | Readable stack traces from every production build | [category](https://codexskills.dev/skills/integrations/) |
| [`shopify-apps`](skills/shopify-apps/SKILL.md) | Admin GraphQL, verified webhooks, safe deploys | [category](https://codexskills.dev/skills/integrations/) |
| [`slack-bots`](skills/slack-bots/SKILL.md) | Ack in three seconds, do the work afterwards | [category](https://codexskills.dev/skills/integrations/) |
| [`stripe-billing`](skills/stripe-billing/SKILL.md) | Subscriptions that never drift from Stripe | [page](https://codexskills.dev/skills/integrations/stripe-billing/) |
| [`stripe-connect`](skills/stripe-connect/SKILL.md) | Marketplace payouts with a traceable money trail | [category](https://codexskills.dev/skills/integrations/) |
| [`stripe-payments`](skills/stripe-payments/SKILL.md) | Charge once, fulfil once, from a verified webhook | [category](https://codexskills.dev/skills/integrations/) |
| [`telegram-bots`](skills/telegram-bots/SKILL.md) | Webhooks, keyboards and broadcasts that stay unbanned | [category](https://codexskills.dev/skills/integrations/) |
| [`twilio-sms`](skills/twilio-sms/SKILL.md) | Registered senders, signed webhooks, no pumping bills | [category](https://codexskills.dev/skills/integrations/) |
| [`webhook-testing-tools`](skills/webhook-testing-tools/SKILL.md) | Real events on localhost, signed replays in CI | [category](https://codexskills.dev/skills/integrations/) |
| [`whatsapp-business-api`](skills/whatsapp-business-api/SKILL.md) | Templates outside 24 hours, free-form inside | [category](https://codexskills.dev/skills/integrations/) |
| [`wordpress-plugins`](skills/wordpress-plugins/SKILL.md) | Blocks and plugins that pass PHPCS and Plugin Check | [category](https://codexskills.dev/skills/integrations/) |
| [`zoom-api`](skills/zoom-api/SKILL.md) | Create meetings and trust every Zoom webhook | [category](https://codexskills.dev/skills/integrations/) |

### Automation & Scripting

Skills for automating the repetitive parts of work: polite web scraping, Playwright browser automation, n8n, Zapier and Make, command-line tools people enjoy using, batch image, audio and video processing with ffmpeg, mailbox and file automations, macOS and Windows scripting, and dotfiles.

| Skill | What it does | Docs |
|---|---|---|
| [`api-polling-workers`](skills/api-polling-workers/SKILL.md) | Poll APIs without gaps, repeats or 429 storms | [category](https://codexskills.dev/skills/automation/) |
| [`applescript-macos`](skills/applescript-macos/SKILL.md) | Script Mac apps through dictionaries, not clicks | [category](https://codexskills.dev/skills/automation/) |
| [`audio-processing`](skills/audio-processing/SKILL.md) | Measured loudness and clean speech, every episode | [category](https://codexskills.dev/skills/automation/) |
| [`browser-automation`](skills/browser-automation/SKILL.md) | Automate web chores without storing passwords | [category](https://codexskills.dev/skills/automation/) |
| [`cli-tool-building`](skills/cli-tool-building/SKILL.md) | Node CLIs that run from npx and never hang in CI | [category](https://codexskills.dev/skills/automation/) |
| [`data-sync-jobs`](skills/data-sync-jobs/SKILL.md) | Sync SaaS data without duplicates or drift | [category](https://codexskills.dev/skills/automation/) |
| [`desktop-file-watchers`](skills/desktop-file-watchers/SKILL.md) | Process each dropped file once, fully written | [category](https://codexskills.dev/skills/automation/) |
| [`dotfiles-management`](skills/dotfiles-management/SKILL.md) | New laptop to ready shell in one command | [page](https://codexskills.dev/skills/automation/dotfiles-management/) |
| [`ffmpeg-video`](skills/ffmpeg-video/SKILL.md) | Convert, cut and subtitle video with one-pass ffmpeg | [category](https://codexskills.dev/skills/automation/) |
| [`file-organization`](skills/file-organization/SKILL.md) | Rename and dedupe thousands of files, reversibly | [category](https://codexskills.dev/skills/automation/) |
| [`github-actions-automation`](skills/github-actions-automation/SKILL.md) | Repo housekeeping bots with least privilege | [category](https://codexskills.dev/skills/automation/) |
| [`image-batch-processing`](skills/image-batch-processing/SKILL.md) | Resize a thousand photos without one sideways | [category](https://codexskills.dev/skills/automation/) |
| [`imap-email-automation`](skills/imap-email-automation/SKILL.md) | Process every email exactly once, delete nothing | [page](https://codexskills.dev/skills/automation/imap-email-automation/) |
| [`n8n-workflows`](skills/n8n-workflows/SKILL.md) | n8n flows that fail loudly and deploy cleanly | [category](https://codexskills.dev/skills/automation/) |
| [`office-macros`](skills/office-macros/SKILL.md) | VBA and Office Scripts that finish in seconds | [category](https://codexskills.dev/skills/automation/) |
| [`pdf-batch-workflows`](skills/pdf-batch-workflows/SKILL.md) | OCR and stamp thousands of PDFs, resumably | [category](https://codexskills.dev/skills/automation/) |
| [`python-automation-scripts`](skills/python-automation-scripts/SKILL.md) | Scripts that are safe to run twice, and at 3 a.m. | [category](https://codexskills.dev/skills/automation/) |
| [`rss-feed-monitoring`](skills/rss-feed-monitoring/SKILL.md) | One alert per new item, zero for timestamp churn | [page](https://codexskills.dev/skills/automation/rss-feed-monitoring/) |
| [`runbook-automation-program`](skills/runbook-automation-program/SKILL.md) | Turn repetitive on-call runbooks into tested, dry-runnable, audited scripts | [category](https://codexskills.dev/skills/automation/) |
| [`scheduled-reports`](skills/scheduled-reports/SKILL.md) | Recurring reports that send once, on the right day | [category](https://codexskills.dev/skills/automation/) |
| [`screenshot-automation`](skills/screenshot-automation/SKILL.md) | Same page, same pixels, every run | [category](https://codexskills.dev/skills/automation/) |
| [`spreadsheet-automation`](skills/spreadsheet-automation/SKILL.md) | Turn the Monday copy-paste into one command | [category](https://codexskills.dev/skills/automation/) |
| [`web-scraping`](skills/web-scraping/SKILL.md) | Scrapers that stay polite and survive layout changes | [category](https://codexskills.dev/skills/automation/) |
| [`windows-automation`](skills/windows-automation/SKILL.md) | Hotkeys and scheduled scripts that never click blind | [category](https://codexskills.dev/skills/automation/) |
| [`youtube-data-api`](skills/youtube-data-api/SKILL.md) | Channel automation that fits in 10,000 units | [page](https://codexskills.dev/skills/automation/youtube-data-api/) |
| [`zapier-make`](skills/zapier-make/SKILL.md) | No-code flows that do not double-fire | [category](https://codexskills.dev/skills/automation/) |

### Game Development

Skills for building games: Unity C# and performance, Godot 4 with GDScript or C#, Unreal basics, Phaser, PixiJS and Babylon.js on the web, game loops and ECS, multiplayer netcode, physics, procedural generation, shaders, game AI and save systems, plus Roblox Luau and Bevy.

| Skill | What it does | Docs |
|---|---|---|
| [`babylonjs`](skills/babylonjs/SKILL.md) | Web 3D that loads lean and holds its frame rate | [page](https://codexskills.dev/skills/gamedev/babylonjs/) |
| [`bevy-engine`](skills/bevy-engine/SKILL.md) | Rust ECS games that compile on your Bevy version | [category](https://codexskills.dev/skills/gamedev/) |
| [`ecs-architecture`](skills/ecs-architecture/SKILL.md) | Data-only components, single-purpose systems | [category](https://codexskills.dev/skills/gamedev/) |
| [`game-ai`](skills/game-ai/SKILL.md) | Enemies that read well and stay on budget | [page](https://codexskills.dev/skills/gamedev/game-ai/) |
| [`game-loop-architecture`](skills/game-loop-architecture/SKILL.md) | Fixed ticks, smooth frames, no spiral of death | [page](https://codexskills.dev/skills/gamedev/game-loop-architecture/) |
| [`game-physics`](skills/game-physics/SKILL.md) | No tunnelling, no jitter, controllers that feel right | [page](https://codexskills.dev/skills/gamedev/game-physics/) |
| [`game-save-systems`](skills/game-save-systems/SKILL.md) | Saves that survive crashes and patches | [page](https://codexskills.dev/skills/gamedev/game-save-systems/) |
| [`game-ui`](skills/game-ui/SKILL.md) | Menus that work with a controller in hand | [category](https://codexskills.dev/skills/gamedev/) |
| [`glsl-shaders`](skills/glsl-shaders/SKILL.md) | Shaders that compile on phones and look right | [page](https://codexskills.dev/skills/gamedev/glsl-shaders/) |
| [`godot-csharp`](skills/godot-csharp/SKILL.md) | Godot with .NET, minus the generator surprises | [page](https://codexskills.dev/skills/gamedev/godot-csharp/) |
| [`godot-gdscript`](skills/godot-gdscript/SKILL.md) | Typed scripts, small scenes, signals up | [category](https://codexskills.dev/skills/gamedev/) |
| [`multiplayer-netcode`](skills/multiplayer-netcode/SKILL.md) | Instant local feel, server-decided outcomes | [page](https://codexskills.dev/skills/gamedev/multiplayer-netcode/) |
| [`phaser-games`](skills/phaser-games/SKILL.md) | Clean scenes, pooled sprites, crisp pixels | [category](https://codexskills.dev/skills/gamedev/) |
| [`pixijs-graphics`](skills/pixijs-graphics/SKILL.md) | Batch-friendly 2D scenes that stay at 60 FPS | [category](https://codexskills.dev/skills/gamedev/) |
| [`procedural-generation`](skills/procedural-generation/SKILL.md) | Seeded worlds that are always playable | [page](https://codexskills.dev/skills/gamedev/procedural-generation/) |
| [`pygame-games`](skills/pygame-games/SKILL.md) | Python 2D games that run the same on every PC | [page](https://codexskills.dev/skills/gamedev/pygame-games/) |
| [`roblox-luau`](skills/roblox-luau/SKILL.md) | Exploit-proof remotes and saves that never vanish | [page](https://codexskills.dev/skills/gamedev/roblox-luau/) |
| [`unity-csharp`](skills/unity-csharp/SKILL.md) | Components that designers can tune, not rewrite | [category](https://codexskills.dev/skills/gamedev/) |
| [`unity-performance`](skills/unity-performance/SKILL.md) | Name the bottleneck before touching the code | [category](https://codexskills.dev/skills/gamedev/) |
| [`unreal-engine`](skills/unreal-engine/SKILL.md) | Right class, right side of the network | [category](https://codexskills.dev/skills/gamedev/) |

### Embedded & IoT

Skills for code that runs on hardware: Arduino sketches, ESP32 firmware with deep sleep and OTA, Raspberry Pi projects, MicroPython, Zephyr and FreeRTOS, embedded C and Rust, STM32 HAL, MQTT and BLE devices, Home Assistant automations and KiCad basics.

| Skill | What it does | Docs |
|---|---|---|
| [`arduino-sketches`](skills/arduino-sketches/SKILL.md) | Sketches that run for weeks, not minutes | [page](https://codexskills.dev/skills/embedded/arduino-sketches/) |
| [`ble-devices`](skills/ble-devices/SKILL.md) | GATT profiles phones actually reconnect to | [category](https://codexskills.dev/skills/embedded/) |
| [`embedded-c`](skills/embedded-c/SKILL.md) | volatile, ISRs and memory budgets done right | [category](https://codexskills.dev/skills/embedded/) |
| [`embedded-rust`](skills/embedded-rust/SKILL.md) | Async firmware in Rust without the yak shaving | [page](https://codexskills.dev/skills/embedded/embedded-rust/) |
| [`esp32-firmware`](skills/esp32-firmware/SKILL.md) | Reconnect, sleep and update without a cable | [page](https://codexskills.dev/skills/embedded/esp32-firmware/) |
| [`firmware-ota`](skills/firmware-ota/SKILL.md) | Updates that cannot brick the device | [category](https://codexskills.dev/skills/embedded/) |
| [`freertos`](skills/freertos/SKILL.md) | Task tables, not priority guesswork | [page](https://codexskills.dev/skills/embedded/freertos/) |
| [`home-assistant`](skills/home-assistant/SKILL.md) | Automations that fire once, at the right time | [page](https://codexskills.dev/skills/embedded/home-assistant/) |
| [`kicad-pcb`](skills/kicad-pcb/SKILL.md) | Catch the wrong footprint before you pay for boards | [page](https://codexskills.dev/skills/embedded/kicad-pcb/) |
| [`micropython`](skills/micropython/SKILL.md) | Python on a Pico that never needs a reflash | [category](https://codexskills.dev/skills/embedded/) |
| [`mqtt-iot`](skills/mqtt-iot/SKILL.md) | Topics, QoS and ACLs that scale past ten devices | [category](https://codexskills.dev/skills/embedded/) |
| [`platformio`](skills/platformio/SKILL.md) | Pinned firmware builds with tests that run in seconds | [page](https://codexskills.dev/skills/embedded/platformio/) |
| [`raspberry-pi`](skills/raspberry-pi/SKILL.md) | Pi projects that boot, restart and survive power cuts | [category](https://codexskills.dev/skills/embedded/) |
| [`stm32-hal`](skills/stm32-hal/SKILL.md) | Regenerate the .ioc without losing a line | [category](https://codexskills.dev/skills/embedded/) |
| [`zephyr-rtos`](skills/zephyr-rtos/SKILL.md) | Devicetree and Kconfig instead of hard-coded pins | [category](https://codexskills.dev/skills/embedded/) |

### Web3 & Smart Contracts

Skills for smart contract development with security first: Solidity patterns, Foundry tests with fuzzing and invariants, Hardhat projects, audit checklists, gas optimization, upgradeable proxies, token standards, viem and wagmi frontends, Solana Anchor programs and Move.

| Skill | What it does | Docs |
|---|---|---|
| [`account-abstraction`](skills/account-abstraction/SKILL.md) | Gasless, batched transactions that bundlers accept | [category](https://codexskills.dev/skills/web3/) |
| [`chainlink-oracles`](skills/chainlink-oracles/SKILL.md) | Treat every oracle answer as untrusted input | [page](https://codexskills.dev/skills/web3/chainlink-oracles/) |
| [`erc-token-standards`](skills/erc-token-standards/SKILL.md) | ERC-20, 721 and 1155 composed from audited parts | [page](https://codexskills.dev/skills/web3/erc-token-standards/) |
| [`foundry-testing`](skills/foundry-testing/SKILL.md) | Fuzz the math, run the invariants, pin the fork | [category](https://codexskills.dev/skills/web3/) |
| [`gas-optimization`](skills/gas-optimization/SKILL.md) | Cut storage costs first, prove every saving | [category](https://codexskills.dev/skills/web3/) |
| [`hardhat-projects`](skills/hardhat-projects/SKILL.md) | Config, deploy and verify without leaking a key | [category](https://codexskills.dev/skills/web3/) |
| [`move-language`](skills/move-language/SKILL.md) | Minimal abilities, explicit capabilities, tested aborts | [page](https://codexskills.dev/skills/web3/move-language/) |
| [`smart-contract-audit`](skills/smart-contract-audit/SKILL.md) | Every finding comes with a failing test | [category](https://codexskills.dev/skills/web3/) |
| [`solana-anchor`](skills/solana-anchor/SKILL.md) | Validate every account the attacker hands you | [category](https://codexskills.dev/skills/web3/) |
| [`solidity-contracts`](skills/solidity-contracts/SKILL.md) | Write contracts as if there is no second release | [category](https://codexskills.dev/skills/web3/) |
| [`thegraph-subgraphs`](skills/thegraph-subgraphs/SKILL.md) | Index contract events into queries that stay fast | [category](https://codexskills.dev/skills/web3/) |
| [`upgradeable-contracts`](skills/upgradeable-contracts/SKILL.md) | Upgrade proxies without corrupting storage | [category](https://codexskills.dev/skills/web3/) |
| [`viem-wagmi`](skills/viem-wagmi/SKILL.md) | Typed contract calls that simulate before they sign | [page](https://codexskills.dev/skills/web3/viem-wagmi/) |
| [`wallet-integration`](skills/wallet-integration/SKILL.md) | Connect, switch and sign without confusing users | [category](https://codexskills.dev/skills/web3/) |

### Observability & SRE

Skills for knowing what production is doing: structured logging, OpenTelemetry instrumentation, Prometheus metrics and Grafana dashboards, symptom-based alerts and SLO burn rates, Sentry and Datadog workflows, tracing across services, health checks, on-call practice and running incidents calmly.

| Skill | What it does | Docs |
|---|---|---|
| [`alerting-rules`](skills/alerting-rules/SKILL.md) | Pages that mean users are hurting, nothing else | [category](https://codexskills.dev/skills/observability/) |
| [`aws-cloudwatch`](skills/aws-cloudwatch/SKILL.md) | Logs Insights, honest alarms, smaller bills | [category](https://codexskills.dev/skills/observability/) |
| [`datadog-apm`](skills/datadog-apm/SKILL.md) | Linked traces and logs, monitors in code, sane bills | [category](https://codexskills.dev/skills/observability/) |
| [`distributed-tracing`](skills/distributed-tracing/SKILL.md) | From slow p99 to the exact span responsible | [category](https://codexskills.dev/skills/observability/) |
| [`elk-stack`](skills/elk-stack/SKILL.md) | Data streams, sane shards and fields you can query | [category](https://codexskills.dev/skills/observability/) |
| [`grafana-dashboards`](skills/grafana-dashboards/SKILL.md) | Panels that answer the on-call question in 30 seconds | [category](https://codexskills.dev/skills/observability/) |
| [`health-checks`](skills/health-checks/SKILL.md) | Probes that heal instead of causing outages | [page](https://codexskills.dev/skills/observability/health-checks/) |
| [`incident-command`](skills/incident-command/SKILL.md) | One commander, clear roles, updates on the clock | [page](https://codexskills.dev/skills/observability/incident-command/) |
| [`incident-trend-analysis`](skills/incident-trend-analysis/SKILL.md) | Turn a year of incidents into a ranked reliability roadmap backed by the data | [category](https://codexskills.dev/skills/observability/) |
| [`kubernetes-observability`](skills/kubernetes-observability/SKILL.md) | Cluster monitoring that scrapes, alerts and scales | [category](https://codexskills.dev/skills/observability/) |
| [`loki-logs`](skills/loki-logs/SKILL.md) | Few labels, filter first, parse last | [page](https://codexskills.dev/skills/observability/loki-logs/) |
| [`metrics-cardinality`](skills/metrics-cardinality/SKILL.md) | Find the label that is eating your metrics bill | [category](https://codexskills.dev/skills/observability/) |
| [`on-call-practices`](skills/on-call-practices/SKILL.md) | Rotations people can sustain and pages that land | [category](https://codexskills.dev/skills/observability/) |
| [`opentelemetry`](skills/opentelemetry/SKILL.md) | One connected trace per request, vendor-neutral | [page](https://codexskills.dev/skills/observability/opentelemetry/) |
| [`production-debugging`](skills/production-debugging/SKILL.md) | Find the fault in live systems without adding a new one | [category](https://codexskills.dev/skills/observability/) |
| [`prometheus-metrics`](skills/prometheus-metrics/SKILL.md) | Metrics with units, bounded labels and honest PromQL | [page](https://codexskills.dev/skills/observability/prometheus-metrics/) |
| [`sentry-error-tracking`](skills/sentry-error-tracking/SKILL.md) | Turn a noisy Sentry stream into a fix list | [category](https://codexskills.dev/skills/observability/) |
| [`slo-error-budgets`](skills/slo-error-budgets/SKILL.md) | Targets users feel, alerts on burn rate | [page](https://codexskills.dev/skills/observability/slo-error-budgets/) |
| [`structured-logging`](skills/structured-logging/SKILL.md) | JSON logs you can query, correlate and trust | [category](https://codexskills.dev/skills/observability/) |
| [`synthetic-monitoring`](skills/synthetic-monitoring/SKILL.md) | Prove login and checkout work, every five minutes | [category](https://codexskills.dev/skills/observability/) |
| [`uptime-monitoring`](skills/uptime-monitoring/SKILL.md) | Know before customers do, from outside your network | [category](https://codexskills.dev/skills/observability/) |

### Business & Operations

Skills for running the business around the code: startup financial models and SaaS metrics, pitch decks and business plans, contract and privacy-policy checklists (not legal advice), job descriptions and interview loops, onboarding, project management, SOPs, support macros, proposals and decision memos.

| Skill | What it does | Docs |
|---|---|---|
| [`budget-tracking`](skills/budget-tracking/SKILL.md) | Every variance explained, owned and forecast | [category](https://codexskills.dev/skills/business/) |
| [`business-plan`](skills/business-plan/SKILL.md) | A plan short enough to update monthly | [page](https://codexskills.dev/skills/business/business-plan/) |
| [`contract-review-checklist`](skills/contract-review-checklist/SKILL.md) | Know what you are signing before counsel does | [category](https://codexskills.dev/skills/business/) |
| [`customer-success-playbooks`](skills/customer-success-playbooks/SKILL.md) | Health scores that would have predicted churn | [category](https://codexskills.dev/skills/business/) |
| [`customer-support-macros`](skills/customer-support-macros/SKILL.md) | Canned replies that do not sound canned | [page](https://codexskills.dev/skills/business/customer-support-macros/) |
| [`decision-memos`](skills/decision-memos/SKILL.md) | One page, one decider, one clear ask | [category](https://codexskills.dev/skills/business/) |
| [`employee-onboarding`](skills/employee-onboarding/SKILL.md) | First PR in week one, not week four | [category](https://codexskills.dev/skills/business/) |
| [`financial-modeling`](skills/financial-modeling/SKILL.md) | Runway you can trace back to one input | [page](https://codexskills.dev/skills/business/financial-modeling/) |
| [`freelance-operations`](skills/freelance-operations/SKILL.md) | Quotes, contracts and invoices that get paid | [category](https://codexskills.dev/skills/business/) |
| [`job-descriptions`](skills/job-descriptions/SKILL.md) | Postings that say what the job really is | [category](https://codexskills.dev/skills/business/) |
| [`meeting-facilitation`](skills/meeting-facilitation/SKILL.md) | Agendas built around outcomes, not topics | [page](https://codexskills.dev/skills/business/meeting-facilitation/) |
| [`okr-reviews`](skills/okr-reviews/SKILL.md) | Score the quarter on evidence, not effort | [category](https://codexskills.dev/skills/business/) |
| [`pitch-deck`](skills/pitch-deck/SKILL.md) | One claim per slide, numbers that agree | [page](https://codexskills.dev/skills/business/pitch-deck/) |
| [`privacy-policy-drafting`](skills/privacy-policy-drafting/SKILL.md) | A policy that matches what the code collects | [category](https://codexskills.dev/skills/business/) |
| [`project-management`](skills/project-management/SKILL.md) | Plans, RACI and status that match reality | [category](https://codexskills.dev/skills/business/) |
| [`saas-metrics`](skills/saas-metrics/SKILL.md) | MRR bridges that reconcile to the penny | [page](https://codexskills.dev/skills/business/saas-metrics/) |
| [`sales-proposals`](skills/sales-proposals/SKILL.md) | Win the deal without losing the margin | [category](https://codexskills.dev/skills/business/) |
| [`sop-writing`](skills/sop-writing/SKILL.md) | Procedures a new hire can follow alone | [category](https://codexskills.dev/skills/business/) |
| [`technical-interviews`](skills/technical-interviews/SKILL.md) | Interview loops that predict the job | [category](https://codexskills.dev/skills/business/) |
| [`technical-proposal-and-estimate`](skills/technical-proposal-and-estimate/SKILL.md) | A client-ready proposal with ranges you can defend, not a gut number | [category](https://codexskills.dev/skills/business/) |
| [`vendor-evaluation`](skills/vendor-evaluation/SKILL.md) | Vendor picks you can defend a year later | [category](https://codexskills.dev/skills/business/) |

## Corrections and requests

Found a wrong command or an outdated version? Open an issue here or email hello@codexskills.dev. Skills are drafted with AI assistance and maintained by Atif M..

## License

MIT, see [LICENSE](LICENSE). Not affiliated with OpenAI. "OpenAI" and "Codex" are trademarks of OpenAI.
