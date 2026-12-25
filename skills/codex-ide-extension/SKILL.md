---
name: codex-ide-extension
description: Works effectively with the Codex IDE extension in VS Code, Cursor and Windsurf (and Codex in JetBrains and Xcode), covering editor context (selections, open files, /ide-context, Add to Codex Thread), local versus cloud and worktree runs, in-editor diff review, /review, chatgpt.* editor settings, shared config.toml, WSL on Windows and keybindings. Use when the user works with Codex inside an editor, asks how to give Codex the code they are looking at, review its edits in place, delegate from the IDE to the cloud, or fix extension settings.
license: MIT
---

# Codex in the editor

IDE work is done well when Codex gets exactly the code the developer is looking at,
edits land as small reviewable diffs with a git checkpoint on each side, and longer work
is moved to a worktree or the cloud instead of blocking the editor.

## Setup checklist

```
- [ ] Extension installed: VS Code, Cursor, Windsurf, VS Code Insiders use openai.chatgpt
- [ ] Signed in (ChatGPT account or API key) and the correct workspace selected
- [ ] Workspace folder is inside the git repo (not a parent folder holding many repos)
- [ ] Project trusted, otherwise project .codex/config.toml, hooks and rules are skipped
- [ ] Windows: repos in WSL2 -> chatgpt.runCodexInWindowsSubsystemForLinux = true
- [ ] Git working tree clean before the first task
```

JetBrains IDEs: open AI Chat and select Codex. Xcode: open the coding assistant, start a
chat and choose Codex. The rest of this skill describes the VS Code-family extension.

## Two settings layers

| Layer | Where | Controls |
|---|---|---|
| Codex settings | `~/.codex/config.toml` plus trusted project `.codex/config.toml` (gear icon > Codex Settings > Open config.toml) | Model, reasoning effort, sandbox, approvals, MCP servers; shared with the CLI |
| Editor settings | VS Code settings, keys `chatgpt.*` | Extension behaviour inside the editor |

Useful editor settings:

| Key | Default | Use |
|---|---|---|
| `chatgpt.followUpQueueMode` | `queue` | `steer` sends mid-run messages into the current run; Cmd/Ctrl+Shift+Enter inverts once |
| `chatgpt.composerEnterBehavior` | `enter` | `cmdIfMultiline` to stop accidental sends of long prompts |
| `chatgpt.reviewDelivery` | `inline` | `detached` runs `/review` in a separate chat |
| `chatgpt.commentCodeLensEnabled` | `true` | CodeLens above `TODO` comments that hands them to Codex |
| `chatgpt.openOnStartup` | `false` | Focus the Codex sidebar on start |
| `chatgpt.runCodexInWindowsSubsystemForLinux` | `false` | Run the agent in WSL2 (reloads the window) |

Leave `chatgpt.cliExecutable` unset unless you develop Codex itself.

To make citations in Codex output open in the right editor, set `file_opener` in
`config.toml` (`vscode`, `vscode-insiders`, `windsurf`, `cursor` or `none`).

## Give Codex the right context

| Want Codex to see | Do |
|---|---|
| A specific function or block | Select it, run **Add to Codex Thread** (`chatgpt.addToThread`) |
| A whole file | `chatgpt.addFileToThread`, or reference it from the composer |
| Whatever is open and selected, automatically | Leave IDE context on; `/ide-context` toggles it |
| Nothing from the editor (avoid bias) | Turn IDE context off with `/ide-context` |
| Editor context from a terminal TUI session | `/ide` in the Codex CLI |

Prompt pattern for selection-based work:

```text
Write unit tests for the selected function. Follow the conventions in the
nearest existing *.test.ts file. Cover the empty-input and timeout branches.
Run only this test file and report the result.
```

Close unrelated tabs before a task when automatic context is on; open files are
context too.

## Workflow for an edit

1. Checkpoint: `git status` clean, or commit/stash.
2. Choose where it runs: `/local` (default), `/worktree` (separate checkout, keeps your
   editor tree untouched), or `/cloud` with `/cloud-environment` for long jobs.
3. Prompt with the selection, the constraint and the done-criteria.
4. Review the diff in the editor: read the summary, open each changed file, keep only
   the hunks you want.
5. Run the project's checks yourself or ask Codex to (`npm test`, `pytest -q`).
6. Run `/review` for a second pass against uncommitted changes or a base branch.
7. Commit. Repeat with a new checkpoint for the next change.

## Commands worth binding

Assign keys via Preferences: Open Keyboard Shortcuts, search the command id.

| Command id | Default | Action |
|---|---|---|
| `chatgpt.newChat` | Cmd+N / Ctrl+N (in Codex) | New chat |
| `chatgpt.addToThread` | none | Add selection to current chat |
| `chatgpt.addFileToThread` | none | Add current file |
| `chatgpt.openSidebar` | none | Open the Codex sidebar |
| `chatgpt.openCommandMenu` | none | Codex command menu |
| `chatgpt.newCodexPanel` | none | Extra Codex panel |

IDE slash commands include `/model`, `/reasoning`, `/plan`, `/goal`, `/review`,
`/compact`, `/status` (chat id, context use, rate limits), `/fork`, `/side`,
`/worktree`, `/local`, `/cloud`, `/mcp`, `/init` and `/fast` when the model offers it.

## Delegating to the cloud

Plan locally with full editor context, then click the cloud icon under the composer (or
`/cloud`), pick an environment, and send the next prompt; the cloud chat carries the
conversation and local changes. Cloud agent phases are offline unless the environment
enables internet access. Pull the result locally to test before merging.

## Gotchas

- Opening a parent folder that contains several repositories (no `.git` of its own)
  means Codex finds no project root: it reads `AGENTS.md` only from that folder and
  misses each repo's instructions. Open the repository itself, or set
  `project_root_markers` if the repo uses another VCS marker.
- The extension and CLI share `config.toml`; a profile or `-c` flag used in the
  terminal does not apply to editor chats.
- Plugins are not available in the IDE extension; skills and MCP servers are.
- The review pane reflects git state, so it shows changes Codex did not make. Commit
  before delegating to see only Codex's edits.
- In workspace-write, `.git` is read-only: Codex asks for approval to commit. Approve
  deliberately or commit yourself.
- On Windows without WSL mode, the agent runs with native Windows sandbox semantics;
  repos living in WSL should use the WSL setting.
- Two chats editing the same files in the same window overwrite each other; use
  `/worktree` for the second one.

## Verification

- `/status` in the IDE shows the expected model, context use and chat id.
- Selected code appears in the chat context chip before sending.
- The final diff touches only the files the prompt allowed, and the project's checks
  pass.
