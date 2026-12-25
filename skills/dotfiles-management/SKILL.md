---
name: dotfiles-management
description: Manages dotfiles and new-machine setup with chezmoi (templates, per-OS differences, password-manager secrets, run_onchange scripts) or GNU Stow and bare git repos, plus idempotent bootstrap scripts, Brewfiles and macOS defaults - always diffing before applying and scanning for leaked secrets before pushing. Use when the user wants to version their shell and editor config, set up a new laptop from a repo, share config between macOS and Linux, migrate from Stow or a bare repo to chezmoi, or remove a token committed to dotfiles.
license: MIT
---

# Dotfiles management

Done well means: a fresh machine reaches a working setup with one command, applying twice
changes nothing, machine differences live in templates rather than forked copies, no
secret is stored in the repo, and nothing in the home directory is overwritten without a
diff the user has seen.

## Pick the approach

| Need | Choose |
|---|---|
| Several machines or OSes, secrets, per-host differences | chezmoi (default) |
| One OS, plain files, minimal tooling, symlinks are fine | GNU Stow |
| Already using a bare git repo and happy with it | Keep it; add a bootstrap script |
| Full declarative system config, reproducible packages | Nix and home-manager: `$nix-flakes` |
| Project-specific dev environment | `$devcontainers`, not dotfiles |

## Codex and the home directory

Dotfiles target `$HOME`, which is outside the workspace. Open the source repo
(`~/.local/share/chezmoi` or `~/dotfiles`) as the workspace and edit there. Commands that
write to `$HOME` (`chezmoi apply`, `stow`, bootstrap scripts, `defaults write`) need
sandbox approval and the user's explicit go-ahead after they have seen the diff. Package
installs (`brew bundle`, `apt`) need network.

## Workflow

```
- [ ] 1. Inventory: which files matter (shell, git, editor, ssh config, terminal, tools)
- [ ] 2. Find machine differences (OS, work vs personal, hostname) and secrets
- [ ] 3. Choose the tool (table above); add files to the source repo
- [ ] 4. Template the differences; move secrets to a password manager or encryption
- [ ] 5. Scan the repo for secrets (bundled script) before the first commit
- [ ] 6. Show the diff; apply only after the user confirms
- [ ] 7. Write bootstrap for a new machine; test it in a VM or container
```

## chezmoi essentials

```bash
chezmoi init                               # creates ~/.local/share/chezmoi (a git repo)
chezmoi add ~/.zshrc ~/.gitconfig          # copies into source state as dot_zshrc, dot_gitconfig
chezmoi add --template ~/.gitconfig        # store as dot_gitconfig.tmpl
chezmoi diff                               # what apply would change in $HOME
chezmoi apply --dry-run --verbose          # same, explicit
chezmoi apply                              # after the user approves the diff
chezmoi init --apply <github-user>         # new machine: clone <github-user>/dotfiles and apply
```

Source-state names encode attributes: `dot_` (leading dot), `private_` (0600/0700),
`executable_`, `symlink_`, `encrypted_`, `.tmpl` suffix (template), and script prefixes
`run_once_`, `run_onchange_`, optionally with `before_` or `after_`.

Template machine differences instead of keeping copies:

```text
# dot_gitconfig.tmpl
[user]
    name = {{ .name }}
    email = {{ .email }}
{{- if eq .chezmoi.os "darwin" }}
[credential]
    helper = osxkeychain
{{- end }}
```

Ask for per-machine values once, on `chezmoi init`, with `.chezmoi.toml.tmpl` in the source
root:

```text
{{- $email := promptStringOnce . "email" "Git email" -}}
{{- $work := promptBoolOnce . "work" "Work machine" -}}
[data]
    name = "Your Name"
    email = {{ $email | quote }}
    work = {{ $work }}
```

Keep repo-only files out of `$HOME` with `.chezmoiignore` (it is a template too):

```text
README.md
AGENTS.md
scripts/
{{- if ne .chezmoi.os "darwin" }}
Library/
.config/karabiner/
{{- end }}
```

Without the first lines, chezmoi creates `~/README.md` and `~/AGENTS.md` on apply.

## Secrets

Never commit tokens, private keys or passwords, even in a private repo. Options, best first:

1. Password manager lookup at apply time: `{{ onepasswordRead "op://Personal/GitHub/token" }}`,
   or the Bitwarden, pass, keyring and other template functions chezmoi supports. The
   repo stores only the reference.
2. Encrypted files: `chezmoi add --encrypt ~/.ssh/config` with `age` configured; the age
   identity itself stays out of the repo.
3. Environment loading at shell start from the OS keychain
   (`security find-generic-password -s name -w` on macOS).

Run the bundled scanner on the source directory before every push:

```bash
python3 scripts/scan_dotfiles_secrets.py ~/.local/share/chezmoi
python3 scripts/scan_dotfiles_secrets.py ~/dotfiles --allow 'example|changeme'
```

It masks values in its output, skips `.git`, ignores template and command-substitution
lookups, and exits 1 when it finds anything. If a real secret was already pushed: rotate it
first (the history is compromised), then rewrite history with `$git-history-surgery`;
force-pushing the rewrite needs the user's confirmation.

## Packages and OS settings via run_onchange

```bash
# run_onchange_before_install-packages.sh.tmpl
#!/bin/sh
set -eu
{{ if eq .chezmoi.os "darwin" -}}
# Brewfile hash: {{ include "Brewfile" | sha256sum }}
brew bundle --file="{{ .chezmoi.sourceDir }}/Brewfile"
{{ else if eq .chezmoi.os "linux" -}}
sudo apt-get update && sudo apt-get install -y zsh git ripgrep fzf
{{ end -}}
```

The embedded hash makes chezmoi rerun the script only when the Brewfile changes. Add
`Brewfile` to `.chezmoiignore` so it is not copied to `$HOME`. Generate it from a machine
with `brew bundle dump --file=Brewfile --force`, then prune what the user does not want.

macOS defaults belong in a `run_once_` or `run_onchange_` script, one setting per line with
a comment, followed by restarting the affected app (`killall Finder`). Each line must be
safe to rerun.

## GNU Stow alternative

```bash
# layout: ~/dotfiles/zsh/.zshrc, ~/dotfiles/git/.gitconfig (one folder per package)
cd ~/dotfiles
stow -n -v -t ~ zsh git        # dry run: shows links it would create and conflicts
stow -t ~ zsh git              # create symlinks after approval
stow -D -t ~ zsh               # remove that package's links
```

- Conflicts (a real `~/.zshrc` already exists) stop Stow. Back the file up and move it into
  the package by hand. `--adopt` does this automatically but overwrites the repo's version
  with the machine's file; use it only on a clean git tree and review `git diff` afterwards.
- Stow has no templating or secrets support; per-machine differences need separate packages
  or `[ -f ~/.zshrc.local ] && . ~/.zshrc.local` includes.

## Bootstrap a new machine

```bash
#!/bin/sh
# bootstrap.sh - safe to run more than once
set -eu
if [ "$(uname)" = Darwin ] && ! command -v brew >/dev/null 2>&1; then
  echo "Install Homebrew first: https://brew.sh" >&2; exit 1
fi
command -v chezmoi >/dev/null 2>&1 || brew install chezmoi
chezmoi init "${DOTFILES_REPO:?set DOTFILES_REPO}"
chezmoi diff | ${PAGER:-less}
printf 'Apply these changes to %s? [y/N] ' "$HOME"; read -r ok
[ "$ok" = y ] && chezmoi apply
```

Avoid `curl ... | sh` installers inside bootstrap without showing the user the URL first;
pin and verify where possible.

## Gotchas

- Editing `~/.zshrc` directly instead of the source file means the next `apply` reverts it.
  Use `chezmoi edit --apply ~/.zshrc`, or `chezmoi re-add` to pull local edits back.
- Templates fail on machines missing a data key; use `promptStringOnce` or
  `{{ .key | default "x" }}` guards.
- `private_` matters for `~/.ssh` and `~/.gnupg`; SSH refuses keys and configs with loose
  permissions.
- Shell startup time: dotfiles that call slow commands (`brew --prefix`, `nvm`) on every
  shell add seconds. Cache results or lazy-load; measure with `time zsh -i -c exit`.
- Line endings and paths on Windows: chezmoi supports Windows, but templates need
  `.chezmoi.os "windows"` branches; do not assume `~/.config` everywhere.

## Verification

- `chezmoi diff` is empty right after `apply` (idempotent), and `chezmoi doctor` reports no
  errors.
- Secret scanner exits 0 on the source directory.
- Fresh-machine test: run bootstrap in a container or VM (for Linux, a `debian` container
  with the repo mounted), then open a new shell and check the prompt, aliases and git
  identity.

## Handover

```markdown
**Tool:** chezmoi, source ~/.local/share/chezmoi -> github.com/<user>/dotfiles (private)
**Managed:** zsh, git, nvim, ssh config (private_), ghostty, Brewfile
**Per-machine:** email and work flag prompted once; macOS-only Library/ ignored on Linux
**Secrets:** 1Password references only; scanner clean
**New machine:** `sh bootstrap.sh` (asks before applying)
```
