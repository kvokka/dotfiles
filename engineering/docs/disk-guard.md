---
type: Guide
title: Disk guard
description: See what the disk guard deletes and why it holds a session, and keep files it must not remove.
tags: [container, disk, caches, agents]
---

# Disk guard

`/tmp` and the `home` volume share one disk, and agents can fill it within hours. The daemon
[`disk-guard`](../../linux/dot-config/docker-compose/local-dev/disk-guard) watches it. Find its percentages and periods at the top of the script.

**You can't restore what it removes from `/tmp`**, including uncommitted work in a checkout. What no running program uses
goes after a day, and within hours when the disk fills up. Keep what must last outside `/tmp` and the package caches.

As the disk fills, the guard:

1. Removes unused items from `/tmp` sooner and more often.
2. Tells the session that takes the most how much it holds, and where.
3. Holds that session to commands that list and delete. Kills the agent command that writes the most, in any session.
4. Kills every agent command that writes much.

From 90% on it also tells the [pager](pager.md), as it does when a daemon floods the logs.

A killed or held agent reads the reason. The hold ends when the disk has room again, the session has cleaned up, or
another session takes more.

## Session hook

**Decision (owner, 2027-01-02):** keep [`disk-guard-hook`](../../linux/dot-config/docker-compose/local-dev/disk-guard-hook)
beside the daemon and enable it in Claude Code, Codex and both T3 coder profiles. **Why:** warnings and holds belong to
the disk guard and work independently of T3 workflows. **Reopen when:** another daemon needs the same hook.

The guard writes files in `~/.local/state/disk-guard/sessions` under the session ID. Claude subagents share that ID.
For a Codex subagent the hook also checks its own thread ID.

- `PostToolUse` delivers the text of a `.note` once and deletes the file.
- `PreToolUse` checks Bash commands while a `.hold` exists. It lets the agent inspect files and clean up. It leaves
  other tools and running commands alone. It checks shell words and operators, so it can't tell what an option like
  `find -exec` runs.

On Linux, `claude-coder` inherits both events from the [Claude settings](../../linux/dot-claude/settings.json). Each Codex profile [trusts its own declarations](mcp-servers.md#changes-to-a-clients-configuration).

## What it keeps

The guard keeps or removes a folder in `/tmp`, or in `/tmp/agents/<session>`, as a whole. It keeps one if, within the
period, something inside changed or a process read a data file there. An idle session and a directory listing don't
protect files.

**Decision (owner, 2027-01-02):** the guard leaves alone what a running program uses, whichever program it is. **Why:**
it removed the certificate of the agents' proxy while the proxy ran, and every agent lost HTTPS. **Reopen when:** the
disk fills up with what these rules keep.

[`disk_guard_use.py`](../../linux/dot-config/docker-compose/local-dev/disk_guard_use.py) decides what is in use. It keeps:

- What a process works in, has open, maps or listens on, and what its arguments or environment name.
- What appeared within a minute after the start of a process that still runs. Its memory alone may hold the path.
- The scratchpad of a Claude session while a process names the session.
- A file somebody may have read unnoticed. After one read the kernel records no other for a day, unless the file changes.
  On a full disk the guard sets the same permissions again, so that the kernel records the next read, and waits another
  three hours. Otherwise it waits the day.
- Anything below 1 MB for a full day, even on a full disk, because it frees no room.

It can't know of a closed file that nothing read or changed for the whole period and only the memory or settings of a
program name. Of a process of another user, such as `sshd`, it sees the arguments and the start alone. Keep such files
outside `/tmp`.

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
~/.config/docker-compose/local-dev/disk-guard --dry-run 3   # the same on a full disk
pitchfork logs disk-guard                                   # what it removed, and whom it told, held or killed
```

Run `--dry-run` in a terminal of your own, because the sandbox of an agent hides most processes. `watched` and
`watched_gb` count what waits because of a possible read.

- It blames a session for its `TMPDIR` (`/tmp/agents/<session>`) and for recent writes elsewhere. It passes over a
  session without a recent command, because nobody would answer.
- It never kills a terminal, and it doesn't tell or hold an agent started in one.
- Without the [cgroups](command-limits.md) it neither kills commands nor prunes caches.

## Daemon logs

Pitchfork keeps the output of all daemons in `~/.local/state/pitchfork/logs/logs.db`. Two limits cover every daemon,
including those you add later:

- Once an hour Pitchfork drops all but the newest lines of each daemon and returns the space to the disk. Set
  `line_retention` in its [settings](../../home/dot-config/pitchfork/config.toml). `dotfiles-apply` passes a new value to
  the running supervisor.
- Every few seconds the guard checks the size of all logs together. Above `LOGS_FULL` **it deletes the whole log of the
  daemon that wrote most of the last lines**. You can't restore it. The daemon keeps running, and
  `pitchfork logs disk-guard` shows `event=logs-cleared` with its name. If that repeats, fix or stop the daemon.

`event=logs-not-cleared` means that the disk has too little room. SQLite can write more than twice the size of the
logs before it frees anything. Free some space, or delete the rows in small batches. **Never start Pitchfork's hourly
cleanup on logs larger than a third of the free space**, because it deletes everything in one step too.

**Decision (owner, 2027-01-02):** no daemon may fill the disk with its output, even if it breaks and never stops writing.
**Why:** warnings of one daemon took 80 GB in a morning. **Reopen when:** Pitchfork limits logs by size itself.

## Package caches

Once a week, after a pause in which no agent worked and no installation ran, the guard prunes the caches of uv, Bun, npm,
pnpm, and aube. Without a pause it leaves them alone. If a running program uses or names a cache, the guard skips it
until the next week and logs `prune-postponed`. From `~/.npm` it removes what nobody used for a week. The tools pnpm and
aube prune their own stores, because nothing else knows which projects link into them.

**Decision (owner, 2026-12-27):** also clean up after npm, pnpm, and aube, which the dotfiles don't install. **Why:**
side projects and passing tools bring them.

## Decision on the guard

**Decision (owner, 2026-12-27):** the guard removes old items from `/tmp` and stops the agent that fills the disk.
**Why:** agents wrote 70 GB in half a day. Other cleaners take apart a checkout in use, wait for days, need systemd, or
stop every agent alike. The guard kills a command, because a frozen one tells its agent nothing. **Reopen when:** an
established tool can tell the sessions apart.
