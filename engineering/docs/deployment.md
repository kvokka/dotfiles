---
type: Guide
title: Deployment of the dotfiles
description: Place a source file so that mise deploys it, resolve an edit made on the machine and remove a deployed file.
tags: [mise, dotfiles, deployment, templates]
---

# Deployment of the dotfiles

`dotfiles-apply` deploys what `~/.dotfiles` has checked out. Keep `master` there, because the host and the container share
that checkout. Use a `git worktree` for a feature branch and deploy its files with `dotfiles-apply -C <worktree>`.

## Edits on the machine

`dotfiles-apply` asks about a file you edited since the last deployment and about one that mise never wrote. In a file
that an application writes too, it asks about each key. It updates the rest without a question.

- **Take the edit into the repository:** the edit then counts as deployed. If you discard it in `~/.dotfiles` later, the
  next run removes it from the machine without a question.
- **Quit:** nothing gets deployed. The command lists the edits you already took and exits with status 3.

The diff hides the files with keys. `mise dot diff` prints them. **`mise dot apply`, and a `mise bootstrap` that deploys
the dotfiles, overwrite an edited file** with a warning alone. Never use `mise dot add --changed`. It also copies old files
over newer sources.

**Decision (owner, 2026-12-29):** `dotfiles-apply` asks, with the keys of chezmoi. **Why:** the owner sees conflicts and
skips the rest. **Reopen when:** mise itself asks about each file.

## Removed files

When you delete a source, the next run removes the deployed file and prints its path. It keeps a file you edited since and
one that mise never wrote, unless the content matches. It keeps every file when you skip an edit, pass a target, or
use `-C`.

**Decision (owner, 2026-12-29):** the removal doesn't ask. **Why:** edited files stay anyway. **Reopen when:** it
removes a file somebody still needed.

## The mise files

`home/dot-config/mise` lists tools, packages, daemons, and the target of each file.

| File | Applies to | Deploys |
| --- | --- | --- |
| `config.toml` | Every machine | `home/` |
| `config.linux.toml` | Linux | `linux/` |
| `config.macos.toml` | macOS | `macos/` |
| `config.devcontainer.toml` | The container | Daemons instead of files |
| `conf.d/hooks.toml` | Every machine and the pipelines of projects | Tools of the [Git hooks](hooks-and-checks.md) instead of files |

## File placement

- `dot-` at the start of a name becomes a dot.
- The suffix `.tera` marks a [template](https://mise.jdx.dev/dotfiles/content.html#templates). Add an entry with
  `mode = "template"` beside the entry of its folder. Use `{% if os() == "macos" %}` for lines of one platform.
- `merge/` contains keys for files that an application writes too. The deployment sets these keys and keeps the rest. A key
  removed from the source also goes from the file.
- Create a private folder in the hook `pre-dotfiles`. An entry with `permissions` alone comes too late for a folder that
  the same run creates.
