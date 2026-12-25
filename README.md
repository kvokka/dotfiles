# dotfiles

Template dotfiles repository, managed with [chezmoi](https://chezmoi.io/).

## Installation

```bash
sh -c "$(curl -fsLS get.chezmoi.io/lb)" -- init --apply --force --purge-binary --source ~/.dotfiles kvokka
```

The chezmoi source lives in `~/.dotfiles` instead of the default
`~/.local/share/chezmoi`: `init` clones the repository there when the
directory holds no git repository, and skips the clone otherwise. `--source`
is persisted into `~/.config/chezmoi/chezmoi.yaml`, so later `chezmoi apply`,
`chezmoi diff` and `chezmoi cd` need no flag.

With connected terminal in process you will be asked:

```plaintext
headless install? [bool] # if this machine does not have a screen and keyboard; t/f, default: false
ephemeral install? [bool] # if this machine is ephemeral, e.g. a cloud or VM instance; t/f, default: false
name: # GitHub username, default: kvokka
email: # GitHub email, default: kvokka@yahoo.com
```

## Moving from chezmoi to mise

The goal is to deploy the dotfiles with [`mise dotfiles`](https://mise.jdx.dev/dotfiles.html) and drop chezmoi.
chezmoi stays until the move is comfortable. A trial showed that mise can deploy most of the files here as they are.
These requests to mise block the rest:

* [Symlinks in a `copy` group](https://github.com/jdx/mise/issues/17558): a link to a directory or to a missing path
  fails the whole apply, and a link to a file becomes a regular file. Affects the skills shared with Codex, the cargo
  cache links and the `commit-msg` hook.
* [Keys removed from a merge source](https://github.com/jdx/mise/discussions/17559) stay in the target. A plugin
  retired from the Codex config would stay enabled on every machine.
* [Dotfiles that need a tool](https://github.com/jdx/mise/discussions/17560): `mise bootstrap` applies dotfiles before
  it installs tools, so the T3 keys from fnox need a second pass.
* [`exec()` in a template](https://github.com/jdx/mise/issues/17561) does not find mise's tools. `mise exec -- fnox`
  gets around it.
* [One path inside a group](https://github.com/jdx/mise/discussions/17562) cannot be applied or compared. The container
  entrypoint and the coder profile tests rely on that.
* [Shared template parts](https://github.com/jdx/mise/discussions/17563): `include` finds no files. `session.md` is
  shared by the Claude and Codex instructions.

Review the move when mise answers these requests. Remove an entry once a mise release covers it.

## Codex plugin hooks

Chezmoi installs [codex-trusted](homedir/dot_local/bin/executable_codex-trusted) at
`~/.local/bin/codex-trusted`. The owner keeps it here because the same command
serves standalone Codex and other clients. It works without T3 or a plugin
marketplace checkout. Revisit it when Codex supports equivalent trust rules.

Interactive zsh routes `codex` and `cod` through the launcher. In other shells,
run `~/.local/bin/codex-trusted` with your usual Codex arguments. It needs Python
3.11 or newer on Unix, the native `codex` on PATH or in `CODEX_TRUSTED_REAL`, and
GitHub CLI with read access to the pinned repositories.

Each Codex home has a private `trusted-marketplaces.toml`. The [main profile](homedir/dot_codex/private_trusted-marketplaces.toml)
and [coder profile](homedir/dot_t3/codex-coder/private_trusted-marketplaces.toml)
have separate lists. Each entry authorizes all enabled hooks of one
`plugin@marketplace`, including new commands. Review who can publish to
`main` and check the repository ID with `gh api repos/OWNER/REPO --jq .id`.
Update both the source URL and the pin when a repository moves.

The launcher checks for new and changed hooks at startup and after successful
`plugin add` and `plugin marketplace upgrade` commands. For stdio app-server
clients it also checks before starting, resuming or forking a thread and before
each turn. A running CLI may need reopening after an external update.

* Use a full HTTPS GitHub checkout of `main`, local plugin entries in the
  marketplace and `hooks/hooks.json`. The launcher checks the repository ID,
  the GitHub-verified tip of `main`, the catalog, the installed files and the
  Codex fingerprint. A root plugin can include the clone's Git metadata.
* The launcher records verified revisions in `.verified-plugin-revisions.json`
  in the active Codex home to reject rollbacks and divergent history. Protect
  the launcher, configuration, account and runtime from other writers.
* On refusal, check GitHub access, the commit signature and the installed files.
  Reinstall a clean copy for unexpected files, links or generated runtime files.
  In zsh, use `command codex` and `/hooks` for manual review. Removing a pin
  leaves past approvals intact.

Tested with Codex 0.180.0. Run `python3 -B tests/test_codex_trusted.py` to
check the launcher with a synthetic publisher and app-server.

## SSH with passphrase

```bash
# run it once to save the key in keychain
ssh-add --apple-use-keychain ~/.secrets/ssh/id_rsa
```

### Extras

* `personal` setting is responsible for extra tools installation and should be patched
with the actual hostname

### Secrets (optional)

* Use fnox and [config.toml](./homedir/dot_config/fnox/config.toml)

## Packages

`mise bootstrap` converges everything a machine needs: system packages, macOS
defaults, the login shell and the tool runtimes of `[tools]`.

On macOS mise asks for sudo when it creates `/opt/homebrew` and when a cask
ships a `pkg` installer. Pre-set it with

```bash
export SUDO_PASSWORD="your_password_here"
```

## Local dev container

`~/.config/docker-compose/local-dev/docker-compose.yml` mounts the host
`~/.dotfiles` at the same path inside the container, and the entrypoint runs
the install command above against it. Host and container share one checkout:
edit it on either side, run `chezmoi apply` on the side that should pick the
change up. Both sides push to the upstream repository: the container as the
`kvokka-agent` collaborator, whose rewrite or deletion of `master` the
repository ruleset refuses.

`chezmoi apply` reflects the branch checked out in `~/.dotfiles` on both sides:
keep `master` checked out there and put feature branches in `git worktree`s.

## CI

By default CI runs in **light mode** — only mise and the tools the smoke test
needs are installed; `mise bootstrap` skips `[bootstrap.packages]` and the rest
of the tool runtimes. This keeps everyday pushes fast.

To run a **full installation** (identical to a real machine setup), either:

* Push the `full` tag at the commit:

```bash
git tag full
git push origin master --tags
```

  The tag push is its own CI run, and that run is the full one.

* Or trigger manually via GitHub Actions → "Run workflow" with the `full` checkbox.

After a full run you can delete the tag so it doesn't carry over:

```bash
git push origin :refs/tags/full
git tag -d full
```

## License

MIT
