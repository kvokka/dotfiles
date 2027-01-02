---
type: Guide
title: Agent sandbox
description: Find out why an agent gets a permission error, close or open a path for the agents and see what they tried to reach.
tags: [container, sandbox, permissions, agents]
---

# Agent sandbox

In the container, each Claude or Codex session and each T3 terminal sees the whole home folder except for a short list of
paths. The list covers native tools, hooks, and subagents too, and a session can't lift it.

[`sandbox.toml`](../../linux/dot-config/docker-compose/local-dev/sandbox.toml) lists the paths:

| List | Effect | An agent sees |
| --- | --- | --- |
| `hidden` | Nobody in the session can read or write them | `Permission denied` |
| `open` | Exceptions directly in a hidden folder | |
| `read_only` | Code and settings that later run outside the sandbox | `Read-only file system` |

The part `[session]` covers all of them. The part `[coder]` closes the state of T3, the daemons and the proxy as well. A
coder instance sets `AGENT_SANDBOX=coder` for it.

**Decision (owner, 2027-01-02):** close a list of sensitive paths and leave the rest open. This replaces the lists of
allowed paths for nono. **Why:** the allowed paths never ended and stopped ordinary work. **Reopen when:** untrusted code
enters the container.

**A new secret stays open to every agent until you list it.** When you add a tool that saves a login, add its folder to
`hidden`.

## Change the list

1. Add the path to `hidden` or `read_only`. Name a folder rather than a file in it, because a program that replaces a
   hidden file uncovers it.
2. Run `mise exec -- python3 -B tests/test_agent_sandbox.py`. Without user namespaces it skips its tests, as in a session
   of an agent. CI always runs them.
3. Deploy with `dotfiles-apply` and start a new session. A running one keeps its list, but loses a single
   file that a deployment replaces.

A path that doesn't exist yet stays open until the next session starts.

## Log of attempts

Each refusal goes to `~/.local/state/agent-sandbox/denials.log`, except an attempt to replace,
move or delete a listed path itself. That fails with `Device or resource busy` and leaves no line.

```text
2026-01-02 10:20:30  codex     cat              open   ~/.config/gcloud  (session <id>)
2026-01-02 10:20:41  codex     codex            write  ~/.config/mise  (T3 thread <id>)
```

The columns are the time, the provider, the program, the operation and the entry of the list.

**Decision (owner, 2027-01-02):** the log must name the session and the provider. The file within a hidden folder can
stay out of it. **Why:** the session has a log of its own. **Reopen when:** that log doesn't show the file.

- Claude and every shell command have the ID of their session. A native tool of Codex has the T3 thread, or `client PID`
  outside T3.
- The collector writes one line a minute for the same process, operation and entry.
- A hidden folder with an open part, such as `~/.t3/userdata/secrets`, answers `No such file or directory` for other names
  in it. The log shows an attempt to list the folder alone.
- The file moves to `denials.log.1` at 5 MiB. Chats can read both files, and coders neither.

The daemon `agent-denials` reads the refusals from the kernel with `bpftrace`, for which `console` has the capabilities
`BPF` and `PERFMON`. CI tries it on the kernel of its runner. After an update of OrbStack, try it on yours in a personal
shell:

```sh
tests/kernel-smoke.sh   # ends with `0 failed`
```

## How it works

[`agent-sandbox`](../../linux/dot-config/docker-compose/local-dev/agent-sandbox) gives the client a user and a mount
namespace of its own. There it covers each hidden path with an empty stand-in, makes the `read_only` paths read-only, and
then becomes the client. If a step fails, the client doesn't start.

- The client keeps the process ID, so a signal from T3 ends it. Under `bubblewrap` the client outlived that signal.
- `sudo` fails, and no command can read the environment of a process outside the session.
- A client in a T3 terminal keeps the sandbox of the terminal.
- The container needs [its own seccomp profile](container.md#seccomp-profile).

On 2027-01-02 the sandbox added 13 ms to the start of a session on OrbStack 7.3.7, in the trial before the change. A command
in it starts at the usual speed.

## T3 secret cards

**Decision (owner, 2027-01-01):** Interactive sessions can read the files of **all threads** in
`~/.t3/userdata/secrets/files`. **Why:** T3 puts every answer to `request_secret` with `delivery: "file"` in that folder.
**Reopen when:** T3 can [separate the files by thread](https://github.com/pingdotgg/t3code/discussions/70426).

The files hold the values in plain text. Pass the file to the command that needs it and keep the value out of logs.
Coder sessions have no access.

## Daemon logs

In an interactive Claude or Codex chat or a T3 terminal, run `pitchfork logs agent-denials -n 20` from a project under
`$HOME`. Pitchfork finds short names through the mise configuration registered for that folder.

A chat can read the logs of **all daemons**. Check the output for private data before sharing it. Coders can't read them.

**Decision (owner, 2027-01-02):** hide the socket of Pitchfork from every agent. **Why:** a restart of T3 by mistake ends
the running turns.

Use a personal shell for `pitchfork list` and daemon control. In a T3 terminal, mise tries to reach the socket after each
change of the directory. It then prints `daemon session enter failed`, which you can ignore. The log leaves that out.

## Claude state

**Decision (owner, 2027-01-02):** On Linux, link `~/.claude.json` to `~/.claude/.config.json` at deployment.
**Why:** The bare Claude binary, interactive chats and coders need one file and one lock.
**Reopen when:** Claude stops choosing that file first.

Close Claude before the first deployment. The [mise hook](../../home/dot-config/mise/claude-state) moves the
contents of a regular `~/.claude.json` or `~/.claude/.claude.json` into the private file and replaces each source
with a link. On a new machine it starts with an empty JSON object. If copies differ, the hook leaves them intact.
Reconcile them privately, keep the result at `~/.claude/.config.json`, move the other copies aside and repeat the
deployment.

## What fails in a session

| Command | Effect | Instead |
| --- | --- | --- |
| `sudo`, `docker` | Fails | Ask the owner |
| `gcloud` | Fails, its folder contains tokens | |
| `terraform`, `tofu` | Can't reach Google Cloud | Set `GOOGLE_OAUTH_ACCESS_TOKEN` for them |
| `firebase` | Fails with the user's `~/.config/configstore` | Give the test its own `HOME` or `XDG_CONFIG_HOME` |
| `cargo publish` | No registry token | Run that step outside the sandbox |
| `mise use -g`, a change of a listed setting | Fails | Change the dotfiles |
| `git config` in a worktree of `~/.dotfiles` | Fails | |
| `git push -u`, `git branch -d` there | Works, but prints `could not write config` | |
| `t3 workflow`, the T3 database, the key of fnox | Fails for a coder alone | |

Workflows run their own steps outside the sandbox and can show the output to a session. Keep credentials out of it.

The login of a client in `~/.claude` or `~/.codex` stays open to its commands, because the client itself reads it there.

## Tools and caches

**Decision (owner, 2027-01-02):** agents share the tools, caches and browsers of the owner. **Why:** the sandbox guards
against accidents, not attacks, and a second set only fills the disk. **Reopen when:** untrusted code enters the container.

- **Project tools:** pin them in the project's `mise.toml` and run `mise install`. Other projects and the owner then reuse
  the version.
- **An upgrade or removal reaches everyone.** `mise upgrade` of T3 also [restarts its server](t3-server.md#update-or-restart).
- **Cargo:** `~/.cargo` is open except for `credentials.toml`. Builds and searches work, and `cargo publish` fails.
- **Programs in `~/.local/bin`** belong to the dotfiles, so `uv tool install` fails. Use `mise use pipx:<tool>` in the project.
- The [disk guard](disk-guard.md#package-caches) prunes the caches except those of Go and Cargo.

### Rust builds

The build cache [mbx](https://mr-boxington.jdx.dev) wraps Cargo and reuses what another worktree compiled. `target`
links into `~/.cache/mbx`. The cache removes the build of a deleted or long unused worktree and the oldest ones when
they take too much disk ([settings](../../linux/dot-config/mbx/config.toml)).

- `mbx gc --dry-run` shows what it would remove, and `mbx cache stats` what it holds.
- `mbx adopt <checkout>` takes over a `target` from before mbx. The next build there does the same.

## Decisions

- **Decision (owner, 2026-12-30):** the sandbox covers the whole session. **Why:** an accidental read of the age key or
  a local edit of the installed configuration must fail, also through native tools. Shared caches and processes of the same
  user stay outside this guarantee. **Reopen when:** untrusted code needs isolation.
- **Decision (owner, 2026-12-31):** agents exchange files with the host in `~/proj/share/out/`, and nowhere else in
  `~/proj/share`. **Why:** both sides have it at the same path. The launcher refuses symlinks there, because one would
  open its target. **Reopen when:** the mount moves.
- **Decision (owner, 2027-01-02):** agents get neither Docker nor `sudo`. The socket stays for the owner. **Why:** a
  container started through it can reach everything, and the agents don't need one. This replaces the decision of
  2026-12-23 to leave the socket open.
- **Decision (owner, 2026-12-23):** HTTPS remotes for Git, and closed SSH keys. **Why:** no command can read a key. On
  Linux, Git rewrites GitHub's SSH remotes to HTTPS and `gh` gives the token. **Reopen when:** a repository accepts SSH
  alone.
- **Decision (owner, 2026-12-24):** tools of a project belong in its `mise.toml`. **Why:** an agent doesn't need a
  global installation or help from the owner. **Reopen when:** a project needs a tool mise can't install.
- **Decision (owner, 2026-12-26):** mbx instead of a disk scanner that ran as root. **Why:** mbx also makes the builds
  faster.
