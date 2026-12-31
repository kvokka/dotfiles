# The dotfiles

One owner's settings, tools, and services, deployed with [mise](https://mise.jdx.dev/dotfiles.html).

## Installation

You need Git, curl, and an account that can use `sudo`. The last command installs the packages, files, tools, and system
settings.

```bash
git clone https://github.com/kvokka/dotfiles.git ~/.dotfiles
mkdir -p ~/.config && cp -R ~/.dotfiles/home/dot-config/mise ~/.config/
curl -fsSL https://mise.run | sh
~/.local/bin/mise bootstrap --yes
```

## Daily use

| Task | Command |
| --- | --- |
| Deploy a change and answer for each file edited on the machine | `dotfiles-apply` |
| Deploy one file or folder | `dotfiles-apply ~/.config/zed` |
| Install what the configuration added, after `dotfiles-apply` | `mise bootstrap --skip dotfiles` |
| See what would change | `mise dot diff` |

A change in `~/.dotfiles` reaches the machine when `dotfiles-apply` deploys it. If the mise files contain a mistake,
the command stops before it changes the machine. `mise dot apply` and a `mise bootstrap` that deploys the dotfiles
skip this check. Both overwrite a file you edited on the machine and print a warning.

### Conflicts with edits on the machine

`dotfiles-apply` updates a file without a question while it still has the content that mise wrote. It asks about a file you
edited since and about a file that mise has no record of writing. In a file that an application writes too, it asks about
each key. The owner chose these questions and the keys of chezmoi to see conflicts and skip the rest. Reopen this when
mise itself asks about each file.

- **Take the edit into the repository.** The edit then counts as deployed. If you later discard it in `~/.dotfiles`, the
  next run removes it from the machine without a question.
- **Quit.** `dotfiles-apply` stops before it deploys anything. It lists the edits you already took into the repository and
  exits with status 3.

The diff hides the files with keys, which `mise dot diff` prints. Never use `mise dot add --changed`, because it also
copies old files over newer sources.

### Removed files

When you delete a source, `dotfiles-apply` removes the deployed file and prints its path. It keeps a file you edited since
and a file that mise never wrote. A file of yours with identical content counts as deployed. `dotfiles-apply` keeps
every file when you skip an edit, pass a target, or use `-C`.

The owner chose removal without a question because mise keeps the edited files. Reopen this if it removes a file somebody
still needed.

## The mise files

`home/dot-config/mise` lists the tools, packages, and daemons, and where each file goes. The dotfiles deploy it to
`~/.config/mise` like any other folder.

| File | Applies to | Deploys |
| --- | --- | --- |
| `config.toml` | Every machine | `home/` |
| `config.linux.toml` | Linux | `linux/` |
| `config.macos.toml` | macOS | `macos/` |
| `config.devcontainer.toml` | The container | Daemons instead of files |
| `conf.d/hooks.toml` | Every machine and the pipelines of the projects | The tools of the [Git hooks](#git-hooks) instead of files |

## File placement

- `dot-` at the start of a name becomes a dot. You can't deploy a file whose own name starts with `dot-`.
- A name with the suffix `.tera` marks a [template](https://mise.jdx.dev/dotfiles/content.html#templates). Add an entry
  with `mode = "template"` beside the entry of its folder. Use `{% if os() == "macos" %}` when some lines differ
  between platforms.
- `merge/` contains keys for files that an application writes too, such as the configuration of Codex. The deployment sets
  these keys and keeps the rest. When you remove a key from the source, the next run removes it from the file.
- Create a private folder in the hook `pre-dotfiles`. An entry with `permissions` alone comes too late for a folder that
  the same run creates.
- `dotfiles-apply` lets mise apply the file permissions it reports. If mise omits a change to the executable bit,
  `dotfiles-apply` sets the bit.

## Git hooks

The hook manager [hk](https://hk.jdx.dev) checks each commit in every repository on the machine:

- `home/dot-config/hk/config.pkl` defines the global hooks. When a repository has an `hk.pkl`, hk runs both sets.
- `home/dot-config/mise/conf.d/hooks.toml` lists the tools of the global hooks. The `mise.toml` of a project adds its own.
- `home/dot-config/git/hooks` starts hk through mise. Git reads this folder as `core.hooksPath`, so the global hooks also
  run in a repository without an `hk.pkl`.

Keep warnings visible even when a check passes. Gitleaks logs warnings and errors. The tests of this repository leave out
the report of a success and print both output streams. A failed check prints its diagnostics and blocks the commit.

### Hooks of a project

Declare hk and every program your hooks call in the `mise.toml` of the project, even if `hooks.toml` lists them too.
By the owner's rule, a project declares each dependency and works without the dotfiles. Leave the global hooks out of
the `hk.pkl` of the project:

```pkl
amends "hk:/Config.pkl"
import "hk:/Builtins.pkl"

steps {
  ["ruff"] = Builtins.ruff
}
```

A step or a tool with the same name replaces the global one. Use this to narrow a hook, such as with an `exclude` for test
data. `hk check --all` runs both sets on all files, and `hk fix --all` also repairs them.

On a machine without the dotfiles, the global hooks run first on the pull request. The
[shared workflow](https://github.com/kvokka/gh-workflows#git-hooks) takes them from a pinned commit of this repository. It
points `HK_CONFIG_DIR` to the folder of `config.pkl` and `MISE_GLOBAL_CONFIG_FILE` to `hooks.toml`. This repository passes
its own commit, and a pull request that changes the global hooks runs the changed ones.

The owner chose the contents of the global set. It leaves out prose and links, which each project checks itself. It also
leaves out ruff, rumdl, and the limit of lines, because their rules differ between projects. A repository that still
uses `.pre-commit-config.yaml` gets the global set alone. The owner accepted that hooks from that file no longer run.

### Checks of this repository

The root [`mise.toml`](mise.toml) lists the programs of the checks. A test compares its versions with those the dotfiles
install.

| Command | Runs |
| --- | --- |
| `mise run check` | All checks, within `CI_BUDGET_SECONDS` |
| `mise run lint` | The global hooks of the checkout and those of `hk.pkl`, with the tests |
| `mise run docs` | Vale for the prose and Lychee for the local links |

Each suite prints a seed and runs its tests in a random order. It stops a test after `TEST_BUDGET_SECONDS`. To repeat an
order, run `TEST_SEED=<seed> mise exec -- python3 -B tests/<suite>.py`.

## Tool updates

[Renovate](renovate.json) opens a pull request for the tools of the Git hooks and another for the remaining mise tools. It
separates each major version. It keeps short versions short and waits as long for a release as mise does, which
`minimum_release_age` in `config.toml` sets. Homebrew packages stay at `latest`, because Homebrew offers the current
version alone. The [preset](https://github.com/kvokka/gh-workflows#renovate-preset) contains the rules that all repositories share.

A comment on each pull request lists the known vulnerabilities of these tools and of the actions, as `mise audit` reports
them. The [shared workflow](https://github.com/kvokka/gh-workflows#laws-and-documentation) writes it, together with the
changes to the laws and decisions in `engineering/`. The owner chose a comment that informs and never blocks, and no scanner
besides mise and Renovate. Renovate can't report an advisory for a program from GitHub releases. Reopen the choice when
somebody misses an advisory.

## Codex plugin hooks

The launcher [codex-trusted](home/dot-local/bin/codex-trusted) approves the hooks of the plugins you trust, after it
verifies them. The dotfiles install it at `~/.local/bin/codex-trusted`. The owner keeps it here because the same command
serves standalone Codex and other clients. It works without T3 or a checkout of the plugin marketplace.
Revisit it when Codex supports such trust rules itself.

Interactive zsh routes `codex` and `cod` through the launcher. In other shells, use
[`agent-codex` in the container](home/dot-t3/README.md#agent-credentials) or `codex-trusted` on macOS.
The launcher needs:

- Python 3.11 or later on Unix
- The native `codex` on `PATH` or in `CODEX_TRUSTED_REAL`
- GitHub CLI with read access to the pinned repositories

Each Codex home has a private `trusted-marketplaces.toml`. The [main profile](linux/dot-codex/trusted-marketplaces.toml)
and the [coder profile](home/dot-t3/codex-coder/trusted-marketplaces.toml) have separate lists. Each entry authorizes all
enabled hooks of one `plugin@marketplace`, including new commands. Review who can publish to `main` and check the
repository ID with `gh api repos/OWNER/REPO --jq .id`. When a repository moves, update both its address and the pin.

The launcher looks for new and changed hooks at startup and after a successful `plugin add` or
`plugin marketplace upgrade`. For a client of the app server over stdio, it also checks before each of these requests:

- An answer to `hooks/list`
- The start, resumption, or fork of a thread
- The start of a turn

After an update from outside, reopen a running command-line session.

- **Requirements for a plugin.** Use a full HTTPS checkout of `main` from GitHub, local plugin entries in the
  marketplace, and `hooks/hooks.json`. The launcher checks the repository ID, the tip of `main` that GitHub verified, the
  catalog, the installed files, and the Codex fingerprint. A root plugin can include the Git metadata of the clone.
- **Protection from rollbacks.** The launcher records verified revisions in `.verified-plugin-revisions.json` in the
  active Codex home. It rejects an older revision and a divergent history. Protect the launcher, configuration, account,
  and runtime from other writers.
- **After a refusal.** Check GitHub access, the commit signature, and the installed files. If you find unexpected files,
  links, or generated runtime files, reinstall a clean copy. In zsh, use `command codex` and `/hooks` for a manual review.
  Removing a pin doesn't revoke past approvals.

Tested with Codex 0.180.0. To check the launcher with a synthetic publisher and app server, run
`mise exec -- python3 -B tests/test_codex_trusted.py`.

## Key with a passphrase

Save the passphrase of the Secure Shell key in the macOS keychain once:

```bash
ssh-add --apple-use-keychain ~/.secrets/ssh/id_rsa
```

## Secrets

Personal zsh runs `fnox activate` for the settings of a project. The owner chose
[`env = "exec"`](home/dot-config/fnox/config.toml) to keep a new GitHub token or key away from programs that don't need it.
List the keys of each consumer explicitly, as in `fnox exec --only SERVICE_TOKEN -- my-command`. Its children inherit the
value.

- Add a personal credential with `fnox set --global --env exec NAME`. A rotation keeps this setting.
- A project-wide `env = true` can override the global default. Set `env = true` on one entry of a project when every
  command there needs the key.

A Git hook checks without a decryption key that age encrypted every secret in the file for the recipients of its provider.

| Consumer | Credential |
| --- | --- |
| `ag`, `aicommit2`, and `cli_llm_proxy_models` in a personal shell | The key of the model provider |
| `gh` and the HTTPS credential helper of Git on Linux | The GitHub token of the agent profile, through `github-cli` |
| `mise`, when it contacts GitHub | A GitHub token of its own |
| The sign-in to Atuin and the submission of tokscale | Their own credentials |

`github-cli` gives the token to `gh` and its children alone. It passes the explicit path of the fnox configuration, so that
a project can't substitute a key with the same name. For the clients in the container, see
[agent credentials](home/dot-t3/README.md#agent-credentials).

An open shell or the pitchfork supervisor can still pass an old environment to its children. After you deploy a change of
the secrets, close old shells and sessions and restart the container. Check for running workflows before you stop T3.

## Packages

`mise bootstrap` installs the system packages and the tools of `[tools]`. It also sets the macOS defaults and the default
shell.

On macOS, mise asks for the `sudo` password when it creates `/opt/homebrew` and when a cask runs a `pkg` installer.
Set it in advance with:

```bash
export SUDO_PASSWORD="your_password_here"
```

## Local dev container

The host and the container share one checkout. `~/.config/docker-compose/local-dev/docker-compose.yml` mounts the host
`~/.dotfiles` at the same path, and the entrypoint bootstraps a new volume from it. Edit the checkout on either side and run
`dotfiles-apply` on the side that needs the change.

Both sides push to the upstream repository. The container pushes as the collaborator `kvokka-agent`. A ruleset of the
repository stops it from rewriting or deleting `master`.

`dotfiles-apply` deploys the branch that `~/.dotfiles` has checked out. Keep `master` there and use a `git worktree` for a
feature branch. `dotfiles-apply -C <worktree>` deploys the files of a worktree.

For the environments, limits, and sandbox, see the
[guide to the container](macos/dot-config/docker-compose/local-dev/README.md).

## Continuous integration

The workflows run when a pull request opens or leaves draft. To check a fix, turn the pull request into a draft and mark it
as ready again.

| Workflow | Runs |
| --- | --- |
| `hooks` | The global Git hooks and those of this repository on every file, with the tests |
| `ci` | An installation in an empty home by `tests/install.sh` and a check of the result by `tests/smoke.sh` |
| `Laws and documentation` | The check of the prose, and a comment with the changes to `engineering/` and the [known vulnerabilities](#tool-updates) |

On a pull request, `ci` installs mise and the files. It skips the system packages, the default shell, the tools, and the
task that needs them. To install everything as on a real machine, push the tag `full`:

```sh
git tag full
git push origin full
```

You can also open the [workflow](https://github.com/kvokka/dotfiles/actions/workflows/ci.yaml) and choose **Run workflow**.

Delete the tag after the run, or the next push of it fails:

```sh
git push origin :refs/tags/full
git tag -d full
```

## License

See the [license](LICENSE).
