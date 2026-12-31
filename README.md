# dotfiles

The dotfiles of one owner, deployed with [mise](https://mise.jdx.dev/dotfiles.html).

## Installation

```bash
git clone https://github.com/kvokka/dotfiles.git ~/.dotfiles
mkdir -p ~/.config && cp -R ~/.dotfiles/home/dot-config/mise ~/.config/
curl -fsSL https://mise.run | sh
~/.local/bin/mise bootstrap --yes
```

`mise bootstrap` does the rest: packages, files, tools and system settings.

## Daily use

| Task | Command |
| --- | --- |
| Deploy a change, with a question about each file edited on the machine | `dotfiles-apply` |
| Deploy one file or folder | `dotfiles-apply ~/.config/zed` |
| Install what the configs added, after `dotfiles-apply` | `mise bootstrap --skip dotfiles` |
| See what would change | `mise dot diff` |

Nothing in `~/.dotfiles` counts on a machine before `dotfiles-apply` deploys it. With a mistake in the mise files it
stops and changes nothing. `mise dot apply` and a `mise bootstrap` that deploys the dotfiles have no such check, and they
overwrite a file edited on the machine with a warning alone.

`dotfiles-apply` says nothing about a file that still holds what mise wrote. It asks about a file, or a key in a file an
application writes too, that was edited since, or that mise has no record of writing. The owner chose this and the keys
of chezmoi, so that an update asks only about conflicts. Reopen this when mise itself asks about each file.

It can also take the edit back into the repository. After that the edit counts as deployed: if you then discard it in
`~/.dotfiles`, the next run removes it from the machine without a question. The diff hides the files that hold keys, which
`mise dot diff` prints. Never use `mise dot add --changed`: it also copies old files over newer sources.

`dotfiles-apply` removes a deployed file whose source is gone and names it. mise finds these in its record of what it
wrote, so a file of your own stays, and so does one edited since. A file of yours that already held the same content
counts as deployed. Nothing is removed while an edit is skipped, for a single target or with `-C`. The owner chose
removal without a question, because mise keeps what was edited. Reopen this if it removes a file somebody still needed.

## One set of mise files

`home/dot-config/mise` holds everything mise knows: tools, packages, daemons, and which file goes where. It is deployed
to `~/.config/mise` like any other folder.

| File | Counts on | Files it deploys |
| --- | --- | --- |
| `config.toml` | every machine | `home/` |
| `config.linux.toml` | Linux | `linux/` |
| `config.macos.toml` | macOS | `macos/` |
| `config.devcontainer.toml` | the container | none, it adds the daemons |
| `conf.d/hooks.toml` | every machine and the CI of the projects | none, it holds the tools of the [Git hooks](#git-hooks) |

## Where a file goes

- `dot-` at the start of a name becomes a dot. So no source can have a name that starts with `dot-` itself.
- A name that ends in `.tera` is a [template](https://mise.jdx.dev/dotfiles/content.html#templates) and needs an entry
  with `mode = "template"` beside its folder. `{% if os() == "macos" %}` covers a file that differs in a few lines.
- `merge/` holds the keys for files that an application writes too, such as the config of Codex. mise sets these keys and
  leaves the rest. A key that leaves the source leaves the file.
- A private folder needs the hook `pre-dotfiles`. An entry with `permissions` alone comes too late for a folder that the
  same run creates.
- mise compares the content of a file and not its executable bit. `dotfiles-apply` sets the bit, `mise dot apply` does not.

## Git hooks

[hk](https://hk.jdx.dev) checks every commit of every repository on the machine:

- `home/dot-config/hk/config.pkl` holds the hooks for all of them. hk adds the `hk.pkl` of a repository to it by itself.
- `home/dot-config/mise/conf.d/hooks.toml` holds the tools these hooks run. mise adds the tools of the project.
- `home/dot-config/git/hooks` is the `core.hooksPath` of Git. It starts hk through mise, also in a repository without an
  `hk.pkl`, which hk alone would leave unchecked.

Keep warnings visible even when a check passes. Gitleaks logs warnings and errors. This repository's tests omit the
routine success report in hooks and keep both output streams. A failed check prints its diagnostics and blocks the commit.

The global set is an extra of this machine. No project depends on it. A project declares hk and every program that its own
hooks call in its `mise.toml`, even if `hooks.toml` has them too: the owner's rule is that a dependency is explicit. Its
`hk.pkl` holds its own hooks alone, so the global ones keep one copy. On a machine without the dotfiles they first run in
CI, Gitleaks among them.

```pkl
amends "hk:/Config.pkl"
import "hk:/Builtins.pkl"

steps {
  ["ruff"] = Builtins.ruff
}
```

A step or a tool of the same name replaces the global one. That is how a project narrows a hook, for example with an
`exclude` for its test data. `hk check --all` runs both sets over the whole tree, `hk fix --all` also repairs it.

CI gets the same global set from this repository: `HK_CONFIG_DIR` names the folder of `config.pkl`, and
`MISE_GLOBAL_CONFIG_FILE` names `hooks.toml`. The [shared workflow](https://github.com/kvokka/gh-workflows#git-hooks) does
that for every project from a pinned commit. This repository calls it with the commit under test, so a pull request that
changes the global set is checked with the changed one.

The owner chose what is in the global set: links and prose stay out, since the checks of each project read them, and so
do ruff, rumdl and the limit of lines, whose rules differ by project. Repositories that still have only a
`.pre-commit-config.yaml` get the global set alone. The owner accepted that their own hooks no longer run on a commit.

## Updates of the tools

[Renovate](renovate.json) opens the pull requests: one for the tools of the Git hooks, one for the other mise tools, each
major version apart. It keeps the short versions, leaves `latest` alone and waits as long for a release as mise does
(`minimum_release_age` in `config.toml`). What it shares with the other repositories is in the
[preset](https://github.com/kvokka/gh-workflows#renovate-preset).

A comment on each pull request lists the known vulnerabilities of all these tools and of the actions, as `mise audit`
reports them. The [shared workflow](https://github.com/kvokka/gh-workflows#laws-and-documentation) writes it, together with
the changes to the laws and decisions in `engineering/`. The owner chose that it informs and never blocks, and that no
scanner is added beside what mise and Renovate have. Renovate itself reports no advisory for a program from GitHub
releases. Reopen the choice when an advisory was missed.

## Codex plugin hooks

The dotfiles install [codex-trusted](home/dot-local/bin/codex-trusted) at
`~/.local/bin/codex-trusted`. The owner keeps it here because the same command
serves standalone Codex and other clients. It works without T3 or a plugin
marketplace checkout. Revisit it when Codex supports equivalent trust rules.

Interactive zsh routes `codex` and `cod` through the launcher. In other shells, use
[`agent-codex` in the container](home/dot-t3/README.md#agent-credentials) or `codex-trusted` on macOS.
The launcher needs Python
3.11 or newer on Unix, the native `codex` on PATH or in `CODEX_TRUSTED_REAL`, and
GitHub CLI with read access to the pinned repositories.

Each Codex home has a private `trusted-marketplaces.toml`. The [main profile](linux/dot-codex/trusted-marketplaces.toml)
and [coder profile](home/dot-t3/codex-coder/trusted-marketplaces.toml)
have separate lists. For each `plugin@marketplace`, `repository` pins the GitHub
name and ID. Check the ID with `gh api repos/OWNER/REPO --jq .id`. When a
repository moves, update the source URL and the pin together.

`hooks_sha256` pins the exact bytes of the reviewed `hooks/hooks.json`.
Review the commands, matchers and events before updating this digest.
Even a formatting change needs a new digest. The publisher can still
update the programs those commands call, so review who can publish to `main`.
The launcher leaves disabled hooks off and preserves existing approvals.

The launcher checks for new and changed hooks at startup and after successful
`plugin add` and `plugin marketplace upgrade` commands. For stdio app-server
clients it also checks before answering `hooks/list`, starting, resuming or
forking a thread and starting each turn. Deploy the launcher and policies
together between sessions. Restart clients that still run the previous launcher.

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

## Secrets

Personal zsh keeps `fnox activate` for project settings. The owner chose
[`env = "exec"`](home/dot-config/fnox/config.toml) so adding a GitHub token or another key
does not give it to every program. Name each consumer's keys explicitly, for example
`fnox exec --only SERVICE_TOKEN -- my-command`. Its children inherit the value.
Use `fnox set --global --env exec NAME` when adding a personal credential.
A project-wide `env = true` can override the global default. Rotation keeps the explicit setting.
Use `env = true` on an individual project entry only when every command there needs it.

In a personal shell, `ag`, `aicommit2` and `cli_llm_proxy_models` request the model provider key.
On Linux, Git calls its HTTPS credential helper outside zsh. Both the helper and the zsh
function run `github-cli` so only `gh` and its children receive the agent profile's GitHub token.
The explicit fnox config path keeps a project from substituting a key with the same name.
mise asks for its own token when it contacts GitHub. Atuin login and tokscale submission
each request their own credentials. See [agent credentials](home/dot-t3/README.md#agent-credentials)
for the container clients.

On migration, close old shells and sessions and restart the container after deployment.
An existing shell or pitchfork supervisor can still pass its old environment to children.
Check running workflows before stopping T3.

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
container, and the entrypoint bootstraps from it on a new volume. Host and container share one checkout: edit it on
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
