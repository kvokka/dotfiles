---
type: Guide
title: Disk guard
description: See what the disk guard deletes and why it holds a session, and keep files it must not remove.
tags: [container, disk, caches, agents]
---

# Disk guard

`/tmp` and the `home` volume share one disk, and agents can fill it within hours. The daemon
[`disk-guard`](../../linux/dot-config/docker-compose/local-dev/disk-guard) watches it. Find its percentages and periods at the top of the script.

**You can't restore what it removes from `/tmp`**, including uncommitted work in a checkout. Anything unused for a day
goes, and within hours when the disk fills up. Keep what must last outside `/tmp` and the package caches.

As the disk fills, the guard:

1. Removes unused items from `/tmp` sooner and more often.
2. Tells the session that takes the most how much it holds, and where.
3. Holds that session to commands that list and delete. Kills the agent command that writes the most, in any session.
4. Kills every agent command that writes much.

A killed or held agent reads the reason. The hold ends when the disk has room again, the session has cleaned up, or
another session takes more.

## What it keeps

The guard keeps or removes a folder in `/tmp`, or in `/tmp/agents/<session>`, as a whole. It keeps one if, within the
period, something inside changed or a process read a data file there. It also keeps one that a process has open. A listing of folders or a read of a symlink doesn't count. An idle session doesn't protect its files. The kernel may record a read once a
day alone, so a file can go hours after its last read.

**Decision (owner, 2026-12-31):** reading a symlink doesn't count as use. **Why:** a disk scan with `gdu` would keep
every unused file. **Reopen when:** a tool needs the link itself between commands.

## Inspect it

```sh
~/.config/docker-compose/local-dev/disk-guard --dry-run     # what a cleaning would remove now
~/.config/docker-compose/local-dev/disk-guard --dry-run 3   # what nobody used for three hours
pitchfork logs disk-guard                                   # what it removed, and whom it told, held or killed
```

- It blames a session for its `TMPDIR` (`/tmp/agents/<session>`) and for recent writes elsewhere. It passes over a
  session without a recent command, because nobody would answer.
- It never kills a terminal, and it doesn't tell or hold an agent started in one.
- Messages and holds need the plugin
  [session-hold](https://github.com/kvokka/kvokka-harness-plugins/tree/main/plugins/session-hold).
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
