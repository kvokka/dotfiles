---
type: Guide
title: Limits of agent commands
description: Find out why a command in the container ended with status 137, and inspect the memory and process limits.
tags: [container, cgroups, memory, agents]
---

# Limits of agent commands

A process tree that keeps starting itself or leaks memory would starve T3 and the other agents. The container limits each agent command and each terminal and kills it alone.

| What happened | Agent command | Terminal |
| --- | --- | --- |
| Out of memory | The kernel kills the whole tree | The kernel kills the largest process |
| Limit of processes and threads | `cg-cmd` kills the whole tree | A fork fails |
| Afterwards | Status 137. Stderr names the limit and the processes of the tree. The session continues. | The shell continues |

Never repeat a killed command unchanged. Stderr names the cause. For a limit of the command, find what kept growing. If all
commands together used up the memory, try again later. After a kill by the [disk guard](disk-guard.md), delete files first.

## How it works

`entrypoint.sh` creates two cgroups. `main` contains T3 and the agents and gets at least half of the CPU. `cmd` contains
a group for each command and terminal, which share a part of the memory. Find the values at the top of
[`cg-cmd`](../../linux/dot-config/docker-compose/local-dev/cg-cmd) and in
[`entrypoint.sh`](../../macos/dot-config/docker-compose/local-dev/entrypoint.sh).

- **Claude Code** runs each Bash command and hook through `cg-cmd` (`CLAUDE_CODE_SHELL_PREFIX`).
- **Codex** has no such setting. `ZDOTDIR` points to `~/.t3/zsh`, whose `.zshenv` restarts the shell of a tool call
  through `cg-cmd`.
- **Terminals** join a group through [`950-cg-cmd.zsh`](../../linux/dot-config/zshrc.d/950-cg-cmd.zsh), together with
  everything started there.

Processes that a command leaves behind keep its limits until they end. The daemon `t3` moves itself into `main`.

Without writable cgroups, such as on macOS or in another sandbox, commands run without limits.

## Inspect the groups

```sh
cat /sys/fs/cgroup/cmd/*/memory.events
```

`memory.peak`, `pids.peak`, and `cgroup.procs` lie beside it.
