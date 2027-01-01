---
type: Guide
title: Disk guard
description: See what the disk guard deletes and why it stops commands, and keep files it must not remove.
tags: [container, disk, caches, agents]
---

# Disk guard

`/tmp` and the `home` volume share one disk, and agents can fill it within hours. The daemon
[`disk-guard`](../../linux/dot-config/docker-compose/local-dev/disk-guard) watches it. Find its percentages and periods at the top of the script.

**You can't restore what it removes from `/tmp`**, including uncommitted work in a checkout. Anything unused for a day
goes, and within hours when the disk fills up. Keep what must last outside `/tmp` and the package caches.

As the disk fills, the guard:

1. Removes unused items from `/tmp` sooner and more often.
2. Writes a warning for the session that takes the most space.
3. Writes a hold for that session and kills the agent command that writes the most, in any session.
4. Kills every agent command that writes much.

The agent sees why the guard killed its command. The [session plugin](agent-plugins.md) is off in all four profiles,
so agents get no advance warning and can still start new commands.

## What it keeps

The guard keeps or removes a folder in `/tmp`, or in `/tmp/agents/<session>`, as a whole. It keeps one if, within the
period, something inside changed or a process read a data file there. It also keeps one that a process has open.
An idle session and a directory listing don't protect files. The kernel may record a read once a day alone, so a file
can go hours after its last read.

**Decision (owner, 2027-01-02):** ignore reads of `.gitignore`, `.git/info/exclude`, `.ignore`, `.rgignore` and
`.fdignore`. **Why:** a search reads these rules in unused folders, while a read of a model can mean a program still
needs it. **Reopen when:** another search tool reads other rules.

**Decision (owner, 2026-12-31):** reading a symlink doesn't count as use. **Why:** a disk scan with `gdu` would keep
every unused file. **Reopen when:** a tool needs the link itself between commands.

## Updates and timing

**Decision (owner, 2027-01-02):** when `dotfiles-apply` replaces the guard, mise restarts the running daemon and the
next sweep stays on schedule. **Why:** an update must take effect without a manual restart or an extra sweep.
**Reopen when:** the guard can load changes while it runs.

The guard saves the start of each sweep in `~/.local/state/disk-guard/cleaned`. On the first upgrade it uses the end
of the last sweep in the Pitchfork log. Without either record, or if a sweep is due, it sweeps on startup.
The interval still changes with disk use.

**Decision (owner, 2027-01-02):** keep the guard's startup messages in `pitchfork logs disk-guard` and show restart
errors during deployment. **Why:** a sweep at startup can fill the terminal with the names of removed files.
**Reopen when:** a successful restart needs action from the operator.

## Inspect it

```sh
~/.config/docker-compose/local-dev/disk-guard --dry-run     # what a cleaning would remove now
~/.config/docker-compose/local-dev/disk-guard --dry-run 3   # what nobody used for three hours
pitchfork logs disk-guard                                   # removals, warnings, holds and killed commands
```

- It blames a session for its `TMPDIR` (`/tmp/agents/<session>`) and for recent writes elsewhere. It passes over a
  session without a recent command, because nobody would answer.
- It never kills a terminal, and it doesn't tell or hold an agent started in one.
- The log entries `told` and `held` mean the guard wrote a `.note` or `.hold` file in `~/.local/state/disk-guard/sessions`.
  Only [session-hold](https://github.com/kvokka/kvokka-harness-plugins/tree/main/plugins/session-hold) delivers the
  warning or limits shell commands to listing and cleanup. The guard lifts the hold when the disk has room again,
  the session has cleaned up, or another session takes more.
- Without the [cgroups](command-limits.md) it neither kills commands nor prunes caches.

## Package caches

Once a week, after a pause in which no agent worked and no installation ran, the guard prunes the caches of uv, Bun, npm,
pnpm, and aube. Without a pause it leaves them alone. From `~/.npm` it removes what nobody used for a week. The tools pnpm and aube prune their own stores, because nothing else knows which projects link into them.

**Decision (owner, 2026-12-27):** also clean up after npm, pnpm, and aube, which the dotfiles don't install. **Why:**
side projects and passing tools bring them.

## Decision on the guard

**Decision (owner, 2026-12-27):** the guard removes old items from `/tmp` and stops the agent that fills the disk.
**Why:** agents wrote 70 GB in half a day. Other cleaners take apart a checkout in use, wait for days, need systemd, or
stop every agent alike. The guard kills a command, because a frozen one tells its agent nothing. **Reopen when:** an
established tool can tell the sessions apart.
