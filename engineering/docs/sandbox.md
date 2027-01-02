---
type: Guide
title: Agent sandbox
description: Find out why a command of an agent gets a permission error, open a path for it and see what the sandbox refuses.
tags: [container, nono, landlock, permissions, agents]
---

# Agent sandbox

The sandbox [nono](https://nono.sh/docs/llms.txt) restricts each Claude or Codex session in the container with Landlock,
including native tools, hooks, and subagents.

| Profile | Used by | Opens |
| --- | --- | --- |
| [`agent-cmd`](../../linux/dot-config/nono/profiles/agent-cmd.json) | Shell commands of both coders | Projects, tools, shared caches |
| [`agent-session`](../../linux/dot-config/nono/profiles/agent-session.json) | Both coder clients and their plugin hooks | Also client state, cgroups, and the state of the guards |
| [`agent-interactive`](../../linux/dot-config/nono/profiles/agent-interactive.json) | Personal Claude and Codex chats, T3 terminals | Also the [local T3 CLI](t3-server.md#cli-in-agent-sessions), read access to [daemon logs](#daemon-logs), the [refusal log](#fix-a-refusal), [T3 settings](t3-server.md#settings), [secret cards](#t3-secret-cards) and the proxy settings to launch a client |

Each profile inherits the previous one. A coder instance sets `NONO_PROFILE=agent-cmd`, and `cg-cmd` applies it to each
shell command. A missing binary or an invalid profile stops the launch.

## T3 secret cards

**Decision (owner, 2027-01-01):** Interactive sessions can read the files of **all threads** in
`~/.t3/userdata/secrets/files`. **Why:** T3 puts every answer to `request_secret` with `delivery: "file"` in that folder.
**Reopen when:** T3 can [separate the files by thread](https://github.com/pingdotgg/t3code/discussions/70426).

The files hold the values in plain text. Pass the file to the command that needs it and keep the value out of logs.
Coder sessions have no access. `cg-cmd` creates the folder before Landlock starts, even before the first card.
After you deploy the profile, start a new session. The T3 server can keep running.

## Fix a refusal

**Treat a refusal of ordinary work as a bug**, as serious as a hole.

1. Find the refusal in `~/.local/state/nono-denials/denials.log`:

   ```text
   2026-01-02 10:20:30  codex   agent-cmd   python3   read   ~/.config/gcloud/active_config  (in ~/proj/work/sample, session <id>)
   ```

   The columns are the time, agent, profile, program, operation and path.

2. Ask nono which rule of that profile caused it:

   ```sh
   nono why --profile agent-cmd --op read --path ~/some/path
   ```

3. Add the narrowest path to the profile, with its reason in a comment.

4. Run `mise exec -- python3 -B tests/test_cg_cmd.py`. `dotfiles-apply` deploys the profile.

`[ -r file ]` and `stat` don't show Landlock's answer. Read the file to test access.

**Decision (owner, 2027-01-02):** Interactive sessions can read the active log of all sessions. **Why:** Agents can
diagnose refusals themselves. They can't write the log or read the archive. Coders can't read either file.

After `dotfiles-apply` replaces the collector, mise restarts it if it was running. Start a new chat for the new
permissions and client registration. Rotation keeps the active file open to that chat. The previous log goes to
`denials.log.1`. For errors of the collector, see [daemon logs](#daemon-logs).

`cg-cmd` registers clients, T3 terminals and shell commands with their profiles. `agent-request` does it for the
[T3 CLI](t3-server.md#cli-in-agent-sessions), whose agent is `t3`. Interactive commands use the same profile as the client.
A sandbox that started before the deployment has the profile `unknown`.
When a test or tool starts its own sandbox, the collector follows the enclosing Landlock layers to the nearest
registered session. Look for the T3 thread, Claude's session ID or the Codex command's own thread.

A client can start before its first chat and serve several threads. For a line with only `client PID`, look for
that PID on nearby command lines with a session ID. The client alone can't identify a thread. An
`unregistered sandbox PID` means no layer matched the current or previous registration file.

**Decision (owner, 2027-01-02):** Log a Landlock refusal only when the system call fails with a permission error.
**Why:** A shell can open an existing pipe through `/dev/fd` with `O_CREAT` even when Landlock refuses creation.

The collector matches each check to the result on the same thread. It keeps `EACCES`, `EPERM` and the `EXDEV` that
Landlock can return for a move or link between folders. A later check in one call replaces the earlier one, except
that a move can report both folders. Checks without a matching system call result stay out of the log.

**Decision (owner, 2027-01-02):** The log lists what nono refused and shows the profile. It leaves out what programs
expect to fail. **Why:** Nobody finds a real refusal among hundreds of harmless ones. **Reopen when:** a refusal that
broke something is missing from the log.

The log shows only the rights the sandbox lacks. For a failed file creation it shows the folder. It groups repeats in
the same sandbox by minute and omits:

- Refusals by a sandbox that a program puts on itself inside nono, such as a test that forbids itself to delete a file.
  What nono refuses to that program stays in the log.
- Attempts to list a closed folder that holds open ones, such as `~`, `~/.config` or `~/.t3`. Runtimes and tools do that
  on the way to their settings and go on without the list. A script that needs such a list gets an error but no line in
  the log. Commands for listing, such as `ls` and `find`, still get a line.
- Other [known probes](../../linux/dot-config/docker-compose/local-dev/nono-denials), such as naming a thread in `/proc`
  or opening the Pitchfork logs for writing before reading them.

When a harmless refusal repeats, open the path in the profile or turn the attempt off at its source first. Add a probe
only if neither works.

The daemon reads refusals from the kernel with `bpftrace`, so `console` has the capabilities `BPF` and `PERFMON`. The
record of nono itself needs `nono run`, under which a background process loses access once its command has ended.

## Daemon logs

In an interactive Claude or Codex chat or a T3 terminal, run `pitchfork logs nono-denials -n 20` from a project under
`$HOME`. Pitchfork finds short names through the mise configuration registered for that folder. Start a new session
after deployment or if Pitchfork replaces its registry.

The interactive profile grants read access to the registry and the logs of **all daemons**. Check the output for
private data before sharing it. Coders have neither grant.

Pitchfork looks for its supervisor in a separate state directory in these sessions. Use a personal shell outside the
sandbox for `pitchfork list`, `pitchfork status` and daemon control. In a chat, `available` can mean the daemon is running.

## Claude state

**Decision (owner, 2027-01-02):** On Linux, link `~/.claude.json` to `~/.claude/.config.json` at deployment.
**Why:** The bare Claude binary, interactive chats and coders need one file and one lock.
**Reopen when:** Claude stops choosing that file first.

Close Claude before the first deployment. The [mise hook](../../home/dot-config/mise/claude-state) moves the
contents of a regular `~/.claude.json` or `~/.claude/.claude.json` into the private file and replaces each source
with a link. On a new machine it starts with an empty JSON object. If copies differ, the hook leaves them intact.
Reconcile them privately, keep the result at `~/.claude/.config.json`, move the other copies aside and repeat the
deployment.

Claude Code 2.1.358 locks and replaces the file inside the writable `~/.claude` directory. With the file in the
home directory, `Bun Pool` could neither create the lock nor write temporary files there.

## Claude core dumps

**Decision (owner, 2027-01-02):** Set `/proc/self/coredump_filter` to zero before Claude enters Landlock.
**Why:** Its commands inherit the mask, while a file grant for the launcher covers only its own process.

Inside a T3 terminal, Landlock can already block the write. Then `cg-cmd` sets Claude's hard limit on core files to zero.
If the kernel pipes dumps to a program, it ignores that limit. On those hosts `cg-cmd` sets the mask before the T3
terminal enters Landlock, so all programs in that terminal inherit it. Open a new terminal after deployment.
If the mask still can't be set there, Claude stops. The log omits Claude and zsh writes to their own filter only
when `cg-cmd` saw a zero mask.

## Refused to a coder command

| Command | Effect | Instead |
| --- | --- | --- |
| `sudo`, nested `claude -p` or `codex exec`, workflow CLI | Fails | |
| `gcloud` | Fails, its folder contains tokens | |
| `terraform`, `tofu` | Can't reach Google Cloud | Set `GOOGLE_OAUTH_ACCESS_TOKEN` for them |
| `firebase` | Fails with the user's `~/.config/configstore` | Give the test its own `HOME` or `XDG_CONFIG_HOME` |
| `lsof -ti tcp:PORT` | Finds nothing | Save the process ID to a file or use `pkill -f` |
| Reading the T3 database, the key of fnox, or the environment of another process | Fails | |
| Publishing a crate | No registry token | Run that step outside nono |
| `git config`, `git gc`, `git branch -d` in a worktree of `~/.dotfiles` | Fails | |
| `git push -u` there | Pushes, but can't save the upstream | |
| `git commit`, `git rebase` there | Prints `Unable to create … packed-refs.lock` and succeeds | |

A program with its own Landlock ruleset can't rename or link between folders (`EXDEV`) unless it handles
`LANDLOCK_ACCESS_FS_REFER`.

Workflows run their own steps outside nono and can show the output to a session. Keep credentials out of it.

## Tools and caches

- **Project tools:** pin them in the project's `mise.toml` and run `mise install`. Under nono, mise installs into
  `~/.cache/agent-mise` and finds the owner's versions in `/opt/mise-shared`, a mount without write access.
- **Caches:** all commands share those of npm, Bun, pnpm, Go, uv, and Cargo. The
  [disk guard](disk-guard.md#package-caches) prunes them except those of Go and Cargo.
- **Cargo:** agents use `~/.cargo/agent` as `CARGO_HOME`. Its `registry`, `git`, and locks link to the owner's. Rust
  toolchains and the Python versions of uv can download again.

### Rust builds

The build cache [mbx](https://mr-boxington.jdx.dev) wraps Cargo and reuses what another worktree compiled. `target`
links into `~/.cache/mbx`. The cache removes the build of a deleted or long unused worktree and the oldest ones when
they take too much disk ([settings](../../linux/dot-config/mbx/config.toml)).

- `mbx gc --dry-run` shows what it would remove, and `mbx cache stats` what it holds.
- `mbx adopt <checkout>` takes over a `target` from before mbx. The next build there does the same.

## Decisions

- **Decision (owner, 2027-01-02):** commands can write to `~/.hyperframes` and read the marketplaces that Codex clones
  into `.tmp/marketplaces`. **Why:** HyperFrames keeps its settings and running previews in its folder, and mise reads the
  `mise.toml` of every checkout it has seen. **Reopen when:** either folder holds credentials or code that runs outside
  the sandbox.
- **Decision (owner, 2026-12-30):** the sandbox covers the whole session. **Why:** an accidental read of the age key or
  a local edit of the installed configuration must fail, also through native tools. Change the dotfiles instead. Shared
  caches and processes of the same user stay outside this guarantee. **Reopen when:** untrusted code needs isolation.
- **Decision (owner, 2026-12-31):** agents exchange files with the host in `~/proj/share/out/`, and nowhere else in
  `~/proj/share`. **Why:** both sides have it at the same path. The launcher refuses symlinks there, because nono would
  open their target. **Reopen when:** the mount moves.
- **Decision (owner, 2026-12-23):** agents can use the docker socket, although a container started through it can reach
  everything. **Why:** agents start containers on the host. Closing it needs `nono run`, which takes about 23 ms per
  command instead of seven and writes an audit file for each. **Reopen when:** that cost falls, or the goal becomes to
  stop a malicious user.
- **Decision (owner, 2026-12-23):** HTTPS remotes for Git, and closed SSH keys. **Why:** no command can read a key. On
  Linux, Git rewrites GitHub's SSH remotes to HTTPS and `gh` gives the token. **Reopen when:** a repository accepts SSH
  alone.
- **Decision (owner, 2026-12-24):** agents and builds outside nono share the dependency caches and compiled Rust output, although an agent can change both. **Why:** the container isolates already. Inside it, autonomy and stable builds matter more
  than hostile code. **Reopen when:** untrusted code enters the container, or cache changes make builds disturb one
  another.
- **Decision (owner, 2026-12-24):** agents have their own mise installations and read the owner's. **Why:** they can't
  overwrite tools that run outside nono. **Reopen when:** mise detects Landlock's restrictions as it updates version
  links.
- **Decision (owner, 2026-12-24):** tools of a project belong in its `mise.toml`. **Why:** an agent doesn't need a
  global installation or help from the owner. **Reopen when:** a project needs a tool mise can't install.
- **Decision (owner, 2026-12-26):** mbx instead of a disk scanner that ran as root. **Why:** mbx also makes the builds
  faster.
