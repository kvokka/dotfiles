# Local dev compose

This compose file runs the development container on a Mac and replaces the devcontainer.

```sh
dcupb   # build the image and start the container
dce     # wait for its setup, then open a shell in it
```

These files and the [`dc` commands](../../zshrc.d/110-local-dev.zsh) go to macOS alone, the host of the container.
The programs for the container (`cg-cmd`, `disk-guard`, `nono-denials`) come from
the [`linux` folder](../../../../linux/dot-config/docker-compose/local-dev) of the dotfiles.
Their comments refer to this page in the mounted checkout.
The owner chose this split to limit what every machine receives. Reopen it when a Linux machine becomes the host.

Compose mounts the host's `~/.dotfiles` at `~/.dotfiles` in the container, and `entrypoint.sh` bootstraps from it.
The container applies the same checkout as the host and clones nothing. Keep the mount outside `~/.local`.
Docker creates the parent directories of a nested bind mount inside the `home` volume as root,
which would stop mise from writing to `~/.local/bin` and `~/.local/share`.

The `home` volume remains when Docker replaces the container, but the root filesystem doesn't.
The `console` service runs `mise bootstrap` once in each new container (`dcupb`, `up --force-recreate`)
to install the apt packages, accounts, and `/etc` files again.

- **Dotfiles:** the bootstrap deploys them on a new volume alone. A checkout in the middle of an edit must not
  overwrite a working home. A failed first bootstrap leaves the mark `~/.config/dotfiles-unfinished`,
  and the next start deploys them again.
- **Restarts:** the marker `/var/lib/dotfiles-bootstrapped` in the container prevents a second bootstrap.
  The services of the profiles wait for it.
- **Other containers:** they share the volume of `console` and must not bootstrap beside it.
  `console` alone sets `DOTFILES_BOOTSTRAP_CONTAINER`, and `dcr` turns it off for its throwaway container.

`dcup` returns before the bootstrap ends. `dce` waits for it, shows its log, and then opens the shell.
After a failed bootstrap it reports the failure and opens the shell anyway. Without a running container it stops and
says so.

## Named environments

An environment consists of a container and its own volumes. You choose it by name.
The container uses the name as its hostname, T3 shows it, and the T3 identity uses it as its key
([Environments and new volumes](../../../../home/dot-t3/README.md#environments-and-new-volumes)).
Without a choice, the name defaults to `MacDevContainer`.

The owner chose the environment name for the prompt because a task can have
its own environment across repositories. `oh-my-posh` reads the hostname
directly and shows it in lowercase, even over SSH without Docker access.
Revisit this if services within one environment need distinct labels.

```sh
dcenv Second 1   # the dc commands of this shell act on Second, its ports start with 1
dcupb            # create it
dce              # a shell in it
dcenv            # back to MacDevContainer
```

- **Another host** doesn't need a port prefix. To give it its own default, put
  `export DEV_ENV=<name>` into `~/.config/zshrc.d/000-dev-env.zsh`. The dotfiles leave that file alone.
- **A second environment on one host** needs a prefix, one digit from 1 to 5. With the prefix 1, T3 listens
  at `localhost:13773` and sshd at `ssh -p 12222 docker-container`. The prefix applies to `console` alone.
  Run the services of the profiles in one environment at a time.
- **Names** contain letters, digits, and hyphens. Names that differ in capitals alone conflict.
  The volumes of `Second` match `local-dev-second_*`.
- **Deletion:** `dcwipe` and `dcrebuild` delete the volumes of the chosen environment alone.
  That includes its uncommitted work in `~/proj/work`.
- **Without the SSH keys** in `~/.secrets/ssh` of the host, `dc` names the missing ones and the container gets
  empty files. It then runs without the secrets of fnox and without a saved T3 identity, and the host can't connect
  over SSH. After adding a key, run `dcup`.

## Ports for agents

`console` publishes ports 6100 to 6299 for servers that an agent starts for the host. The other services leave
them free. The server must listen on `0.0.0.0` because the host can't connect to the container's `127.0.0.1`.
Port 6100 becomes `localhost:6100` on the host, or `localhost:16100` in an environment with the prefix 1.
The container gets the prefix as `HOST_PORT_PREFIX`.

Most such servers don't ask for a password. For that reason the host publishes the range on its own `127.0.0.1`,
and other machines in the network can't connect to them.

## A command that runs away

All processes in the container share its memory and CPU. A process tree can run away when a tool keeps starting
itself or leaks memory. It would starve T3 and get the other agents killed. To prevent that, the container limits
each agent command and kills it alone. It limits a terminal as a whole.

`console` starts with `writable-cgroups`. On a writable cgroup v2 mount at `/sys/fs/cgroup`, `entrypoint.sh`
creates two groups:

| Group | Processes | Memory | CPU |
| --- | --- | --- | --- |
| `main` | Process 1 and all it starts, such as T3 and the agents | The rest of the RAM | Half when both compete, whatever the number of processes in `cmd` |
| `cmd` | Commands and terminals, each in its own group | A shared part of the RAM. When it runs out, the kernel kills inside `cmd` alone. | The other half |

`cg-cmd` creates the group for each command or terminal. It limits memory, swap, and the number of processes and
threads. Find these values at the top of `cg-cmd` and the share of all groups in `entrypoint.sh`.

- **Agents that T3 starts:** the daemon `t3` in the
  [container's mise configuration](../../../../home/dot-config/mise/config.devcontainer.toml) runs `t3-server`.
  That script starts the server with two variables that every agent inherits. `CLAUDE_CODE_SHELL_PREFIX` names
  `cg-cmd`, and Claude Code runs every Bash command and every hook through it. Codex lacks such a setting.
  For Codex, `ZDOTDIR` points to `~/.t3/zsh`. The `.zshenv` there restarts the shell of a Codex tool call
  (`CODEX_TOOL_CALL_ID`) through `cg-cmd`.
- **Terminals:** `zshrc.d/950-cg-cmd.zsh` puts the first interactive shell of a terminal into one group.
  Everything started there joins it, including an agent outside T3.

When a command exceeds its memory, the kernel kills its whole tree. When it reaches the limit of processes and
threads, `cg-cmd` kills the tree. The agent then reads on stderr which limit applied and which processes
the tree contained. The command returns status 137 and the session continues.

A terminal has no such observer outside it. The kernel kills its largest process, or a fork fails at the limit
of processes and threads. The shell continues in both cases.

- Processes that a command leaves behind remain in its group, under the same limits, until they end. T3 avoids
  this: its daemon moves itself into `main`, wherever its supervisor started.
- The image contains a copy of the entrypoint. Run `dcupb` after changing it and for the first start with the groups.
- Without the groups, or in a sandbox that forbids writing them, `cg-cmd` runs a command without limits.
  A terminal then remains in its original group.
- macOS gets none of this. `cg-cmd`, the terminal's snippet, and `~/.t3/zsh` come from the `linux` folder of
  the dotfiles.
- To inspect the groups, run `cat /sys/fs/cgroup/cmd/*/memory.events`. See `memory.peak`, `pids.peak`, and
  `cgroup.procs` next to it.

## A disk that fills up

The container's `/tmp` and the `home` volume share one disk, and agents can fill it within hours. The daemon
`disk-guard` in the [container's mise configuration](../../../../home/dot-config/mise/config.devcontainer.toml)
checks it every 10 seconds:

| Disk in use | Effect |
| --- | --- |
| Any | Every six hours the guard removes items in `/tmp` unused for 24 hours. |
| 80% | Every five minutes it removes items unused for three hours. |
| 85% | It tells the session that takes the most how much it holds, and where. |
| 90% | It limits that session to commands that list and delete. It kills the command that writes the most and tells its agent why. |
| 95% | It kills every agent command that writes much. |

A held session continues once the disk drops below 85%, once it has cleaned up, or once another session takes more.
Its message says so.

**You can't restore what the guard removes from `/tmp`**, including uncommitted work in a checkout there.
The guard checks each item directly inside `/tmp/agents/<session>` on its own. The age of an empty session folder
counts from its last change.

The guard keeps or removes a folder as a whole. Any of these keeps it:

- A process uses a file in it, including through a memory map.
- Something inside it changed within the period in the table.
- A process read a data file in it within that period. Listing directories and reading symlinks don't count.

The owner chose this so that a disk scan with `gdu` can't keep unused files.
Revisit this if a tool needs the link itself between commands.

An idle session alone can't keep a model between commands. The kernel may update the last read time no more than
once a day, and the guard can remove a file hours after a read. Keep data you need across long pauses outside `/tmp`
and the caches below.

- **Inspection:** `~/.config/docker-compose/local-dev/disk-guard --dry-run` lists what a cleaning would remove now.
  `--dry-run 3` lists what nobody used for three hours. `pitchfork logs disk-guard` shows what the guard removed
  and which sessions it told, held, or killed. Find the limits at the top of the script.
- **Attribution:** `cg-cmd` puts the session into the name of a command's cgroup and gives each session its own
  `TMPDIR`, `/tmp/agents/<session>`. Both tell the guard who takes the space. The guard also counts what a
  session wrote elsewhere in the last 10 minutes. It doesn't blame a session without a command in that time
  because nobody would answer.
- **Terminals:** the guard never kills a terminal. It doesn't tell, hold, or kill an agent started in one.
- **Messages:** the guard writes them to `~/.local/state/disk-guard/sessions`. The plugin
  [session-hold](https://github.com/kvokka/kvokka-harness-plugins/tree/main/plugins/session-hold)
  passes them to the agent. Without the plugin, messages and holds don't work. The rest does.
- **Without the cgroup groups** the guard neither kills commands nor prunes caches.

Once a week the guard prunes the package caches. It waits for 30 minutes in which no agent started a command or did
any work, and for running installations to end. Without such a pause it leaves the caches alone.

- `uv` and `bun` prune their own caches.
- `~/.npm` loses downloads and programs of `npx` that nobody used for seven days. The npm client downloads missing
  files again.
- `pnpm` and `aube` prune their stores themselves. A project's `node_modules` may contain links into them,
  and no other tool knows the projects.

The dotfiles don't install npm, pnpm, or aube. The owner asked to clean up after them all the same, since side
projects and passing tools bring them.

The owner chose this guard on 2026-12-27, after agents had put 70 GB into `/tmp` in half a day, and allowed the
removal by age there. Existing tools didn't fit. Those that clean by age look at single files and take apart a
checkout in use, or wait for days. `fullstop`, a disk guard for agents, stops every agent alike. The owner asked for
a guard that stops the agent responsible and doesn't need systemd. It kills a command instead of freezing it because
a frozen command tells its agent nothing. Reopen this when an established tool can tell the sessions apart.

## Command permissions

The sandbox [nono](https://nono.sh/docs/llms.txt) uses Landlock to restrict a whole Claude or Codex session,
including native tools, plugin hooks, background jobs, and subagents. Each profile inherits the previous one.

| Profile | Used by | What it opens |
| --- | --- | --- |
| `agent-cmd` | Shell commands of both coders | Projects, tools, shared caches and separate install directories |
| `agent-session` | Both coder clients and their plugin hooks | Client state, cgroups, disk-guard markers and command records |
| `agent-interactive` | Personal Claude and Codex chats and T3 terminals | The local T3 CLI and the proxy settings needed to launch another client |

`cg-cmd --session` prepares the writable directories before nono resolves the grants.
Both coder instances set `NONO_PROFILE=agent-cmd`. For their shell commands `cg-cmd` applies that
narrower profile to keep client state private. Their `SessionStart` hooks explain refusals.
A missing binary or invalid profile stops the launch. T3 terminals skip Atuin to keep personal
history and its key private. See [agent credentials](../../../../home/dot-t3/README.md#agent-credentials).

**Refusal log.** Read it in `~/.local/state/nono-denials/denials.log`. Each refusal gets a line, even when
the program didn't report it:

```text
2026-01-02 10:20:30  codex   python3          read       ~/.config/gcloud/active_config  (in ~/proj/work/sample, session <id>)
```

- The kernel alone knows of a refusal. The daemon `nono-denials` asks it with `bpftrace` under sudo. For that,
  `console` has the capabilities `BPF` and `PERFMON` and the folder `/sys/kernel/tracing`. Run `dcupb` after
  changing them. Anyone with sudo in the container can use them. A command under nono doesn't have sudo.
- The record that nono itself offers can't replace this log. It needs `nono run` with
  `security.capability_elevation`. A process left in the background then can't open files once its command has ended.
- `cg-cmd` records the session of each command. For Claude it records the T3 thread. For Codex it records
  Codex's own thread, with its file in `~/.t3/codex-coder/sessions`.
- The log omits a parent of the working folder when zsh lists it. `pwd -P` does that and works without access.
- When a command couldn't create a file, the log shows the folder (`create in`). It records a repeated refusal once a
  minute. It omits refusals to read another process (`/proc/<pid>/environ`).
- At 5 MB the log becomes `denials.log.1`. For the daemon's own errors, run `pitchfork logs nono-denials`.

**Treat a refusal of ordinary work as a bug**, as serious as a hole. Ask nono which rule caused it, add the narrowest
path to the profile with its reason, and run `mise exec -- python3 -B tests/test_cg_cmd.py`:

```sh
nono why --profile agent-cmd --op read --path ~/some/path
```

`[ -r file ]` and `stat` don't show Landlock's answer. Read the file to test access.

The owner's decisions:

- **Keep the guard on the entire session.** The owner asked that accidental reads of the age key and
  local edits of the installed configuration fail, including through native tools. Put a
  reproducible change in the dotfiles instead. Revisit the boundary if untrusted code needs
  isolation. Shared caches and processes with the same user ID remain outside that guarantee.
- **Exchange files with the host in `~/proj/share/out/`.** The owner chose this folder for
  Claude and Codex because Compose mounts `~/proj/share/` at the same path on both sides.
  The launcher creates `out` before a new session starts. Agents can read and change files
  there and nowhere else in the mount. The launcher refuses to start if it finds a symlink at
  `share` or `out` because nono would grant access to its target. Revisit the path if the mount moves.
- **Leave the docker socket open.** Interactive agents need it to start containers on the host.
  A container started through it can reach everything. Closing it needs `nono run` with
  `linux.af_unix_mediation: "pathname"`. That takes about 23 ms per command instead of seven and writes an audit
  file for each. Reopen this when that cost falls or the goal changes to stopping a malicious user.
- **Use HTTPS remotes and close the SSH keys.** This prevents commands from reading a key. On Linux `~/.config/git/config`
  turns a GitHub SSH remote into HTTPS, and `gh` gives the token. Reopen this when a repository accepts SSH alone.
- **Share the dependency caches.** The owner accepts the risk that a workflow
  outside nono may build with a dependency an agent modified. The container
  already isolates the environment. Inside it, autonomy and stable builds take
  priority over protection from hostile code. The sandbox keeps accidental
  or one-off changes out of the owner's tools and settings.
  Revisit sharing if untrusted code enters this environment or cache changes
  cause builds to interfere with one another.
- **Agents share their own mise installations.** Under nono, `mise install`
  puts missing tools and shims in `~/.cache/agent-mise` (`MISE_DATA_DIR`).
  It finds the owner's versions through `MISE_SHARED_INSTALL_DIRS`. Docker
  mounts `~/.local/share/mise/installs` from the same `home` volume
  at `/opt/mise-shared` without write access. Agents see updates at once and can't
  overwrite tools that run outside nono. Revisit the mount if mise can detect
  Landlock's write restrictions when it updates version links.
- **Project tools belong in the project's `mise.toml`.** Pin an `npm:`,
  `pipx:`, `go:` or `cargo:` tool under `[tools]` and run `mise install` or
  `mise exec -- <command>`. For a Cargo build, include `rust`. The project then
  selects the tools, and the agent doesn't need a global install or help from the
  owner. Revisit this if a project needs a tool mise can't install.

Commands share the container's npm, Bun, pnpm, Go, uv, and Cargo caches.
`cg-cmd` creates missing directories before nono resolves its grants.
[The disk guard](#a-disk-that-fills-up) prunes the npm, Bun, pnpm, and uv caches. No schedule covers the Go and
Cargo caches.

**Rust builds** go through [mbx](https://mr-boxington.jdx.dev), both the owner's and the agents'
(`[wrappers.cargo]` in `~/.config/mise/config.linux.toml`). A build reuses what another worktree compiled.
`target` links into `~/.cache/mbx`. Agents can write there too, and a build outside nono can restore what an agent
compiled.

- `mbx` removes the build of a deleted worktree and one unused for seven days (`~/.config/mbx/config.toml`).
  When builds exceed a share of the disk, it removes the oldest. It does so after a build and every hour
  (`[daemons.mbx-gc]`).
- A `target` from before mbx joins on the next build in its checkout. Until then mbx doesn't collect it.
  `mbx adopt <checkout>` moves it without a build.
- `mbx gc --dry-run` shows what mbx would remove, and `mbx cache stats` shows the current contents.

The owner chose mbx over a disk scanner that ran as root, because mbx also makes
the builds faster. [The disk guard](#a-disk-that-fills-up) handles everything else that fills the disk.

Agents use `~/.cargo/agent` as `CARGO_HOME`. `cg-cmd` links its `registry`,
`git` and both package locks to the owner's. Cargo keeps separate binaries and usage
databases. A project can build, test, and prepare a package inside nono.
Run a project's publishing step outside nono with the owner's Cargo
credentials. The sandbox has no access to the owner's credentials files
or registry tokens. Rust toolchains and uv-managed Python interpreters may
download again because mise's shared installs don't include them.

Docker needs the subdirectory `~/.local/share/mise/installs` before the entrypoint runs. The Dockerfile
creates it as `ubuntu` for an empty volume. If an interrupted setup left a
nonempty home without it, run `mkdir -p ~/.local/share/mise/installs` as
`ubuntu` in the old container first. Run `dotfiles-apply` and `dcupb` on the
host to pick up the mount and image. With an existing home, run
`dc exec console dotfiles-apply` to update the nono profile too.

Workflows run their own steps outside nono. A stand or check can show its output to a session.
Keep credentials out of that output.

Limits of coder commands:

- `sudo` fails.
- `gcloud` fails because its folder contains tokens.
- `firebase` fails with the user's `~/.config/configstore`. Give a test its own `HOME` or `XDG_CONFIG_HOME`.
- A nested `claude -p` or `codex exec` finds neither its credentials nor its keys. The workflows don't start either.
- Commands can't open the T3 database or the workflow CLI.
- A command can't read another session's process environment or the key that decrypts fnox values.
- `terraform` and `tofu` need `GOOGLE_OAUTH_ACCESS_TOKEN` to reach Google Cloud. Set it for them, since
  commands can't use `gcloud`, which prints that token.
- In a worktree of `~/.dotfiles`, nono refuses `git config`, `git gc`, deleting a branch, and
  saving the upstream of `push -u`. `git commit` and `git rebase`
  print `Unable to create … packed-refs.lock` and succeed. Git fails there to drop a leftover ref that doesn't exist.
- `lsof -ti tcp:PORT` finds nothing. Save the process ID to a file or use `pkill -f`.
- A program with its own Landlock ruleset can't rename or link between
  folders (`EXDEV`) unless it handles `LANDLOCK_ACCESS_FS_REFER` and grants it.
