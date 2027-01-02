---
type: Guide
title: Git hooks, checks and updates
description: Add a hook to one project or to all, run the checks of this repository and start a full installation in CI.
tags: [git, hooks, hk, ci, renovate]
---

# Git hooks, checks and updates

The hook manager [hk](https://hk.jdx.dev) checks each commit in every repository on the machine. Git reads `home/dot-config/git/hooks` as
`core.hooksPath`, and those scripts start hk through mise. When a repository has an `hk.pkl`, hk runs both sets.

| Set | Hooks | Tools |
| --- | --- | --- |
| Global | `home/dot-config/hk/config.pkl` | `home/dot-config/mise/conf.d/hooks.toml` |
| Project | Its `hk.pkl` | Its `mise.toml` |

## Hooks of a project

Declare hk and every program your hooks call in the project's `mise.toml`, even if `hooks.toml` lists them too. By the
owner's rule, a project works without the dotfiles. Leave the global hooks out of its `hk.pkl`:

```pkl
amends "hk:/Config.pkl"
import "hk:/Builtins.pkl"

steps {
  ["ruff"] = Builtins.ruff
}
```

A step or tool of the same name replaces the global one. Use this to add an `exclude` for test data. `hk check --all` runs both sets on
all files, and `hk fix --all` also repairs them. A repository that still uses `.pre-commit-config.yaml` gets the global set
alone.

On pull requests, the [shared workflow](https://github.com/kvokka/gh-workflows#git-hooks) takes the global set from a pinned
commit of this repository, by the paths of `config.pkl` and `hooks.toml`. This repository passes its own commit.

**Decision (owner, 2026-12-29):** the global set leaves out prose, links, ruff, rumdl, and the limit of lines. **Why:**
each project checks its own prose, and the other rules differ between projects.

## Checks of this repository

| Command | Runs |
| --- | --- |
| `mise run check` | All checks, within `CI_BUDGET_SECONDS` |
| `mise run lint` | Both sets of hooks, with the tests |
| `mise run docs` | Vale for the prose and Lychee for the local links |

Each suite runs its tests in a random order and stops a test after `TEST_BUDGET_SECONDS`. To repeat an order, take the printed seed and run `TEST_SEED=<seed> mise exec -- python3 -B tests/<suite>.py`. A suite that passes shows its warnings and leaves out the rest.

## Continuous integration

The workflows run when a pull request opens or leaves draft. To check a fix, turn it into a draft and mark it ready again.

| Workflow | Runs |
| --- | --- |
| `hooks` | Both sets of hooks on every file, with the tests |
| `ci` | An installation of mise and the files in an empty home, then `tests/smoke.sh`, and the [agent sandbox](sandbox.md#log-of-attempts) on a real kernel |
| `Laws and documentation` | The check of the prose, and a comment with changes to `engineering/` and known vulnerabilities |

To install everything as on a real machine, choose **Run workflow** on the
[workflow page](https://github.com/kvokka/dotfiles/actions/workflows/ci.yaml), or push the tag `full`. Delete the tag
afterwards, or the next push of it fails:

```sh
git tag full && git push origin full
git push origin :refs/tags/full && git tag -d full
```

## Tool updates

[Renovate](../../renovate.json) opens one pull request for the tools of the Git hooks and one for the other mise tools, and
separates major versions. It waits as long for a release as `minimum_release_age` in `config.toml`. Homebrew packages stay
at `latest`, the one version Homebrew offers. The
[preset](https://github.com/kvokka/gh-workflows#renovate-preset) contains the rules that all repositories share.

**Decision (owner, 2026-12-30):** a comment lists the known vulnerabilities from `mise audit`. It never blocks, and no
other scanner runs. **Why:** the updates of Renovate can't report an advisory for a program from GitHub releases.
**Reopen when:** somebody misses an advisory.
