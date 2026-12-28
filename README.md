# dotfiles

The dotfiles of one owner, deployed with [mise](https://mise.jdx.dev/dotfiles.html).

## Installation

```bash
git clone https://github.com/kvokka/dotfiles.git ~/.dotfiles && sh ~/.dotfiles/install.sh
```

`install.sh` installs mise, writes the files and runs `mise bootstrap` for the packages, tools and system settings.
Options after its name go to `mise bootstrap`, such as `--skip packages`.

## Daily use

| Task | Command |
| --- | --- |
| Deploy a change, with the diff of each file and a question | `dotfiles-apply` |
| Deploy one file or folder | `dotfiles-apply ~/.config/zed` |
| Deploy without questions, as a script does | `mise -C ~/.dotfiles dot apply --yes` |
| See what would change | `mise -C ~/.dotfiles dot diff` |
| Install what the configs added | `mise bootstrap` |
| Remove deployed files whose source is gone | `mise -C ~/.dotfiles dot apply --prune` |

`dotfiles-apply` can also take an edit made on the machine back into the repository. It hides the files that hold keys,
which `mise dot diff` prints. Never use `mise dot add --changed`: it also copies old files over newer sources.

## Where a file goes

| Folder | Config | Deployed on |
| --- | --- | --- |
| `home/` | `mise.toml` | every machine |
| `linux/` | `mise.linux.toml` | Linux |
| `macos/` | `mise.macos.toml` | macOS |

- `dot-` at the start of a name becomes a dot. So no source can have a name that starts with `dot-` itself.
- A name that ends in `.tera` is a [template](https://mise.jdx.dev/dotfiles/content.html#templates) and needs an entry
  with `mode = "template"` in the config of its folder. `{% if os() == "macos" %}` covers a file that differs in a few
  lines. `parts/` holds the text that several templates include.
- `merge/` holds the keys for files that an application writes too, such as the config of Codex. mise sets these keys and
  leaves the rest. A key that leaves the source leaves the file.
- `~/.config/mise` splits packages, tools and daemons in the same way: `config.toml`, `config.linux.toml`,
  `config.macos.toml`. `config.devcontainer.toml` adds the daemons of the container.
- A private folder needs the hook `pre-dotfiles` in the config of its folder. An entry with `permissions` alone comes too
  late for a folder that the same run creates.
- mise compares the content of a file and not its executable bit. `dotfiles-apply` sets the bit, `mise dot apply` does not.

### One machine

`mise.local.toml` beside `mise.toml` stays out of Git and sets what is different on a machine:

```toml
[vars]
email = "me@example.com"
personal = "true"
```

`personal` selects the owner's own keys. By default only the owner's laptop has it, by its host name.

## Codex plugin hooks

The dotfiles install [codex-trusted](home/dot-local/bin/codex-trusted) at
`~/.local/bin/codex-trusted`. The owner keeps it here because the same command
serves standalone Codex and other clients. It works without T3 or a plugin
marketplace checkout. Revisit it when Codex supports equivalent trust rules.

Interactive zsh routes `codex` and `cod` through the launcher. In other shells,
run `~/.local/bin/codex-trusted` with your usual Codex arguments. It needs Python
3.11 or newer on Unix, the native `codex` on PATH or in `CODEX_TRUSTED_REAL`, and
GitHub CLI with read access to the pinned repositories.

Each Codex home has a private `trusted-marketplaces.toml`. The [main profile](home/dot-codex/trusted-marketplaces.toml)
and [coder profile](home/dot-t3/codex-coder/trusted-marketplaces.toml)
have separate lists. Each entry authorizes all enabled hooks of one
`plugin@marketplace`, including new commands. Review who can publish to
`main` and check the repository ID with `gh api repos/OWNER/REPO --jq .id`.
Update both the source URL and the pin when a repository moves.

The launcher checks for new and changed hooks at startup and after successful
`plugin add` and `plugin marketplace upgrade` commands. For stdio app-server
clients it also checks before starting, resuming or forking a thread and before
each turn. A running CLI may need reopening after an external update.

- Use a full HTTPS GitHub checkout of `main`, local plugin entries in the
  marketplace and `hooks/hooks.json`. The launcher checks the repository ID,
  the GitHub-verified tip of `main`, the catalog, the installed files and the
  Codex fingerprint. A root plugin can include the clone's Git metadata.
- The launcher records verified revisions in `.verified-plugin-revisions.json`
  in the active Codex home to reject rollbacks and divergent history. Protect
  the launcher, configuration, account and runtime from other writers.
- On refusal, check GitHub access, the commit signature and the installed files.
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

### Secrets

- Use fnox and [config.toml](./home/dot-config/fnox/config.toml)

## Packages

`mise bootstrap` converges everything a machine needs: system packages, macOS
defaults, the login shell and the tool runtimes of `[tools]`.

On macOS mise asks for sudo when it creates `/opt/homebrew` and when a cask
ships a `pkg` installer. Pre-set it with

```bash
export SUDO_PASSWORD="your_password_here"
```

## Local dev container

`~/.config/docker-compose/local-dev/docker-compose.yml` mounts the host `~/.dotfiles` at the same path inside the
container, and the entrypoint runs `install.sh` from it on a new volume. Host and container share one checkout: edit it on
either side, run `dotfiles-apply` on the side that should pick the change up. Both sides push to the upstream repository:
the container as the `kvokka-agent` collaborator, whose rewrite or deletion of `master` the repository ruleset refuses.

`dotfiles-apply` deploys the branch checked out in `~/.dotfiles` on both sides: keep `master` checked out there and put
feature branches in `git worktree`s. `dotfiles-apply -C <worktree>` deploys the files of a worktree.

## CI

By default CI runs in **light mode** — only mise and the tools the smoke test
needs are installed; `mise bootstrap` skips `[bootstrap.packages]` and the rest
of the tool runtimes. This keeps everyday pushes fast.

To run a **full installation** (identical to a real machine setup), either:

- Push the `full` tag at the commit:

```bash
git tag full
git push origin master --tags
```

  The tag push is its own CI run, and that run is the full one.

- Or trigger manually via GitHub Actions → "Run workflow" with the `full` checkbox.

After a full run you can delete the tag so it doesn't carry over:

```bash
git push origin :refs/tags/full
git tag -d full
```

## License

MIT
