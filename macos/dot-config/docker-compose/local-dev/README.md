# Local dev compose

The devcontainer replacement.

These files and the `dc` commands (`zshrc.d/110-local-dev.zsh`) go to macOS
alone, the host of the container. What the container runs of its own (`cg-cmd`,
`disk-guard`, `nono-denials`) is in the folder `linux` of the dotfiles and reads
this page in the mounted checkout. The owner chose this to keep what goes to
every machine short. Reopen this when a Linux machine is to be the host.

The host `~/.dotfiles` is bind-mounted at `~/.dotfiles` inside the container,
and `entrypoint.sh` bootstraps from it: the container applies the same
checkout the host does and clones nothing. It is mounted outside `~/.local` on purpose: docker creates
the parent directories of a nested bind mount inside the `home` volume as
root, which would break mise writing to `~/.local/bin` and `~/.local/share`.

The `home` volume outlives the container, the root filesystem does not. So the
`console` runs `mise bootstrap` once in each new container (`dcupb`,
`up --force-recreate`): it installs the apt packages, accounts and `/etc` files
again. It deploys the dotfiles on a new volume alone, since a checkout in the
middle of an edit must not reach a home that works. The marker `/var/lib/dotfiles-bootstrapped` lives in the
container, so a restart does not repeat it. The services of the profiles wait for
it. Only `console` sets `DOTFILES_BOOTSTRAP_CONTAINER`, since they share its
volume and must not bootstrap beside it; `dcr` turns it off for its throwaway
container.

`dcup` returns before that work is done. `dce` waits for it and shows its log,
then opens the shell. If the bootstrap failed, `dce` says so and opens the shell
all the same.

## Several environments

An environment is a container with volumes of its own, chosen by its name. The
name is the container's hostname, the name T3 shows, and the one its T3
identity is saved under (`~/.t3/README.md`, "Environments and new volumes").
Without a choice it is `MacDevContainer`.

The owner chose the environment name for the prompt because a task can have
its own environment across repositories. Oh My Posh reads the hostname
directly and shows it in lowercase, even over SSH without Docker access.
Revisit this if services within one environment need distinct labels.

```sh
dcenv Second 1   # the dc commands of this shell act on Second, its ports start with 1
dcupb            # create it
dce              # a shell in it
dcenv            # back to MacDevContainer
```

- **Another host** needs no port prefix. To give it its own default, put
  `export DEV_ENV=<name>` into `~/.config/zshrc.d/000-dev-env.zsh`, which
  the dotfiles leave alone.
- **A second environment on one host** needs a prefix, one digit from 1 to 5: T3
  is then at `localhost:13773`, sshd at `ssh -p 12222 docker-container`. Only
  `console` has prefixed ports. Run the services of the profiles in one
  environment at a time.
- A name holds letters, digits and hyphens, and two names must differ in more
  than capitals. The volumes of `Second` are `local-dev-second_*`.
- `dcwipe` and `dcrebuild` delete the volumes of the chosen environment alone.
  Its uncommitted work in `~/proj/work` goes with them.
- **Without the SSH keys** in `~/.secrets/ssh` of the host, `dc` says which are
  missing and the container gets empty ones. It runs without what they open: the
  secrets of fnox, a saved T3 identity, SSH from the host. After adding a key,
  run `dcup`.

## Ports for agents

`console` publishes ports 6100 to 6299 for whatever an agent wants to show on
the host. Nothing else here uses them. The server must listen on `0.0.0.0`: one
bound to the container's `127.0.0.1` cannot be reached from outside. On the host
port 6100 is `localhost:6100`, in an environment with the prefix 1
`localhost:16100`. The container knows the prefix as `HOST_PORT_PREFIX`.

The host publishes the range on its own `127.0.0.1`, because such servers rarely
ask for a password. Other machines in the network do not reach them.

## A command that runs away

Every process of the container shares its memory and CPU, so one process tree
that runs away (a tool that keeps starting itself, a leak) starves T3 and gets
the other agents killed. A command of an agent is therefore limited and
killed alone, and a terminal is limited as a whole.

`console` starts with `writable-cgroups`, and `entrypoint.sh` makes two
cgroups at each start: `main` for PID 1 and all it starts (T3, the agents),
`cmd` for the commands and the terminals, each in a group of its own there.
The groups under `cmd` share a part of the RAM; `main` keeps the rest, and
when they run out the kernel kills among them alone. `main` gets half of the
CPU against all of `cmd`, however many processes run there.

`cg-cmd` makes the group, limited in memory, swap and the number of processes
and threads; the values are at the top of it, the share of all groups in
`entrypoint.sh`. What comes to it:

- The agents T3 starts. The daemon `t3` (`mise/config.devcontainer.toml`)
  starts the server with two variables, which every agent inherits. `CLAUDE_CODE_SHELL_PREFIX` is `cg-cmd`, so
  Claude Code runs every Bash command and every hook through it. Codex has no
  such setting: `ZDOTDIR` is `~/.t3/zsh`, whose `.zshenv` starts the shell of
  a Codex tool call (`CODEX_TOOL_CALL_ID`) over through `cg-cmd`.
- A terminal: `zshrc.d/950-cg-cmd.zsh` puts its first interactive shell, and so
  all that is started there, an agent outside T3 among it, into one group.

The kernel kills the whole tree of a command over its memory, and `cg-cmd`
kills one that reaches the limit of tasks. The agent then reads on stderr
which limit it was and what the tree was made of, with status 137, and its
session goes on. Nothing waits outside a terminal to tell that: there the
kernel kills the largest process, a fork at the limit of tasks fails, and the
shell stays.

- Processes a command leaves behind stay in its group, under the same limits,
  until they end. T3 is no such process: its daemon puts itself into `main`,
  wherever its supervisor was started.
- The entrypoint is copied into the image, so a change of it needs `dcupb`; so
  does the first start with the tree.
- Without the tree, or in a sandbox that forbids writing it, `cg-cmd` runs a
  command with no group and no limits, and a terminal stays where it is.
- None of this reaches macOS: `cg-cmd`, the terminal's snippet and
  `~/.t3/zsh` are in the folder `linux` of the dotfiles.
- What goes on in a group: `cat /sys/fs/cgroup/cmd/*/memory.events`, and
  `memory.peak`, `pids.peak`, `cgroup.procs` next to it.

## A disk that fills up

The container's `/tmp` and the `home` volume share one disk, and agents can fill
it within hours. The daemon `disk-guard` (`mise/config.devcontainer.toml`) looks
at it every few seconds:

| Disk in use | What happens |
| --- | --- |
| any | A folder of `/tmp` goes once nobody touched it for 24 hours and no process uses it. |
| 80% | The same after 3 hours. |
| 85% | The session that takes the most reads how much it holds, and where. |
| 90% | That session can only list and delete. The command that writes the most is killed and its agent reads why. |
| 95% | Every agent's command that writes much is killed. |

A held session goes on once the disk is below 85%, once it has cleaned up, or
once another one takes more. Its message says so.

**What goes from `/tmp` cannot be restored**, uncommitted work in a checkout
there included. A folder goes or stays as a whole: one recently changed or read
file keeps it. Between two commands no process uses an agent's folder, so one
that waits for the owner longer than that loses it. The kernel renews the time
a file was read about once a day, so a folder that is only read, with nothing
that keeps it open, can go hours after the last read. Everything outside `/tmp`
stays, apart from the caches below.

- `~/.config/docker-compose/local-dev/disk-guard --dry-run` lists what a cleaning
  would remove now, `--dry-run 3` what lies unused for 3 hours. `pitchfork logs disk-guard` has what went and
  whom it told, held or killed. The limits are at the top of the script.

- `cg-cmd` puts the session into the name of a command's cgroup and gives each
  session its own `TMPDIR`, `/tmp/agents/<session>`. By both the guard tells who
  takes the space. What a session writes elsewhere counts for 10 minutes. A
  session without a command in that time is not blamed: nobody would answer.

- A terminal is never killed, and an agent started in one is neither told, held
  nor killed.

- The guard leaves its word in `~/.local/state/disk-guard/sessions`. The plugin
  [session-hold](https://github.com/kvokka/kvokka-harness-plugins/tree/main/plugins/session-hold)
  passes it to the agent. Without the plugin a session is neither told nor held.
  The rest works.

- Once a week the package caches are pruned, after 30 minutes in which no agent
  started a command and none was at work, and with no install running. A busy
  week goes without.
  - `uv` and `bun` prune their own.
  - `~/.npm` loses downloads and programs of `npx` that are 7 days old. npm
    downloads again what it misses.
  - `pnpm` and `aube` prune their stores themselves: a project's `node_modules`
    may be links into them, and only they know the projects.

  The dotfiles install neither npm, pnpm nor aube. The owner wants what they
  leave cleaned all the same, since side projects and passing tools bring them.

- Without the cgroup tree nothing is killed and no cache is pruned.

The owner chose this on 2026-12-27, after agents had put 70 GB into `/tmp` in half
a day, and allowed the removal by age there. Ready tools fell short. Those that
clean by age look at single files and take apart a checkout in use, or wait for
days. `fullstop`, a disk guard for agents, holds every agent alike. The owner
wanted the one that fills the disk to answer for it, and no systemd. Killing was
chosen over freezing because a frozen command tells its agent nothing. Reopen
when an established tool can tell the sessions apart.

## What a command may touch

`cg-cmd` runs a command of an agent under [nono](https://nono.sh/docs/llms.txt),
with the cgroup tree or without it. nono makes the kernel (Landlock) refuse
every path its profile does not list, `~/.config/nono/profiles/agent-cmd.json`:
the project folders, `/tmp` and the caches can be written, the tools and their
configs read. SSH keys, the credential files of the clients, `sudo` and the
rest of `~` are closed, and variables that hold keys are dropped. It guards
against accidents. It does not stop an attacker, who has the docker socket.

**The switch** is the variable `NONO_PROFILE` of a provider instance. Without it
`cg-cmd` runs the command without nono.

- `claude-coder` has it, in `env` of `~/.t3/claude-coder/settings.json`. The
  `SessionStart` hook there tells the agent what `Permission denied` means.
- The main Claude: the same variable and hook in `~/.claude/settings.json`.
- `codex-coder` has it, in its `environment` in T3's settings
  (`dot_t3/private_userdata/modify_settings.json`). The same `SessionStart` hook
  is in `~/.t3/codex-coder/config.toml`, with its trust hash.
- The main Codex: the variable in the `environment` of an instance `codex` in
  T3's settings, the hook and its hash in `~/.codex/config.toml`.
- The main clients start workflow runs with `t3 workflow`, which reads
  `~/.t3/userdata`, and that is closed. Settle this before their turn.

With `NONO_PROFILE` set, a command fails with nono's error when the binary is
missing or the profile is broken. It never runs bare. The hooks and MCP servers
of a Claude plugin (`CLAUDE_PLUGIN_ROOT`) and a terminal run without nono: a
plugin keeps its state in places closed to a command. Hooks of a settings file
run under it.

**What was refused** is in `~/.local/state/nono-denials/denials.log`, a line for
each refusal, also of one the program kept to itself:

```text
2026-01-02 10:20:30  codex   python3          read       ~/.config/gcloud/active_config  (in ~/proj/work/sample, session <id>)
```

- The kernel alone knows of a refusal, so the daemon `nono-denials` asks it, with
  `bpftrace` under sudo. For that the console has the capabilities `BPF` and
  `PERFMON` and the folder `/sys/kernel/tracing`; a change of these needs `dcupb`.
  Whoever has sudo in the container can use them. A command under nono has not.
- nono's own record does not do: it needs `nono run` with
  `security.capability_elevation`, and then a process left in the background can
  open no file once its command has ended.
- `cg-cmd` writes down the session of each command. For Claude it is the thread of
  T3, for Codex its own thread, whose file is in `~/.t3/codex-coder/sessions`.
- A folder above the one a command runs in, listed by zsh, is left out: `pwd -P`
  does that and works without.
- A file that could not be created shows as its folder (`create in`). A refusal a
  command repeats is logged once a minute. Refusals to read another process
  (`/proc/<pid>/environ`) are left out.
- At 5 MB the log becomes `denials.log.1`. The daemon's own errors:
  `pitchfork logs nono-denials`.

**A refusal of ordinary work is a bug** as serious as a hole. Ask nono which
rule it was, add the narrowest path to the profile with its reason, and run
`python3 tests/test_cg_cmd.py`:

```sh
nono why --profile agent-cmd --op read --path ~/some/path
```

`[ -r file ]` and `stat` do not show Landlock's answer. Only a real read does.

The owner's decisions:

- **Commands are wrapped, not the whole agent.** The guard before this one
  refused 75 commands and none of them rightly, so the narrow step comes first.
  Reopen when commands have run for a while without false refusals.
- **The docker socket stays open**, although a container started through it can
  reach everything. Closing it needs `nono run` with
  `linux.af_unix_mediation: "pathname"`: about 23 ms and an audit file per
  command, against 7 ms. Reopen when that cost falls or the goal becomes to stop
  an attacker.
- **Repositories use HTTPS remotes and the SSH keys stay closed**, so no command
  can read a key. On Linux `~/.config/git/config` turns a GitHub SSH remote into
  HTTPS, and `gh` gives the token. Reopen when a repository can be reached over
  SSH alone.
- **Dependency caches are shared.** The owner accepts the risk that a workflow
  outside nono may build with a dependency an agent modified. The container
  already isolates the environment. Inside it, autonomy and stable builds take
  priority over defending against hostile code. The sandbox keeps accidental
  or one-off changes out of the owner's tools and settings.
  Revisit sharing if untrusted code enters this environment or cache changes
  cause builds to interfere with one another.
- **Agents share their own mise installations.** Under nono, `mise install`
  puts missing tools and shims in `~/.cache/agent-mise` (`MISE_DATA_DIR`).
  It finds the owner's versions through `MISE_SHARED_INSTALL_DIRS`. Docker
  mounts `~/.local/share/mise/installs` from the same `home` volume read-only
  at `/opt/mise-shared`. Updates are visible immediately and agents cannot
  overwrite tools that run outside nono. Revisit the mount if mise can detect
  Landlock's write restrictions when it updates version links.
- **Project tools belong in the project's `mise.toml`.** Pin an `npm:`,
  `pipx:`, `go:` or `cargo:` tool under `[tools]` and run `mise install` or
  `mise exec -- <command>`. Include `rust` for a Cargo build. The project
  selects the tools, so the agent needs no global install or help from the
  owner. Revisit this if a project needs a tool mise cannot install.

Commands share the container's npm, Bun, pnpm, Go, uv and Cargo caches.
`cg-cmd` creates missing directories before nono resolves its grants.
Nothing cleans them on a schedule.

**Rust builds** go through [mbx](https://mr-boxington.jdx.dev)
(`[wrappers.cargo]` in `~/.config/mise/config.linux.toml`), for the owner and
for agents alike. A build reuses what another worktree compiled. `target` is a
link into `~/.cache/mbx`, which agents may write too, so a build outside nono
can restore what an agent compiled.

- `mbx` removes the build of a deleted worktree, one unused for 7 days
  (`~/.config/mbx/config.toml`), and the oldest above a share of the disk. It
  does so after a build and every hour (`[daemons.mbx-gc]`).
- A `target` from before mbx joins on the next build in its checkout. Until
  then nothing collects it. `mbx adopt <checkout>` moves it without a build.
- `mbx gc --dry-run` shows what would go and `mbx cache stats` what is there.

The owner chose mbx over a disk scanner that ran as root, because mbx also makes
the builds faster. What else fills the disk is the work of
[disk-guard](#a-disk-that-fills-up).

The agent's `CARGO_HOME` is `~/.cargo/agent`. `cg-cmd` links its `registry`,
`git` and both package locks to the owner's. Cargo keeps separate binaries and usage
databases. A project can build, test and prepare a package inside nono.
Run a project's publishing step outside nono with the owner's Cargo
credentials. The sandbox has no access to the owner's credentials files
or registry tokens. Rust toolchains and uv-managed Python interpreters may
download again because they live outside mise's shared installs.

Docker needs the subdirectory before the entrypoint runs. The Dockerfile
creates it as `ubuntu` for an empty volume. If an interrupted setup left a
nonempty home without it, run `mkdir -p ~/.local/share/mise/installs` as
`ubuntu` in the old container first. Run `dotfiles-apply` and `dcupb` on the
host to pick up the mount and image. With an existing home, run
`dc exec console dotfiles-apply` to update the nono profile too.

`claude-coder` came first, by the agent's proposal, to meet false refusals in
one instance before all of them. The owner chose `codex-coder` as the next one.

What stays outside or does not work:

- Claude's Read, Edit and Write, Codex's `apply_patch` and plugin hooks, and MCP
  servers do not pass through `cg-cmd`.
- What a workflow runs itself does not either, in the environment of the T3 server,
  with `gcloud` and every key: a project's `ci` and stand scripts of `t3.json`, and
  the `checks` a coder asks for. A session gets the output. This is how a workflow
  reaches a cloud without opening it to a session.
- `sudo` fails.
- `gcloud` fails: its folder holds tokens. So does `firebase` with the user's
  `~/.config/configstore`: a test gives it a `HOME` or an `XDG_CONFIG_HOME` of its
  own. A nested `claude -p` or `codex exec` finds neither its credentials nor its
  keys. The workflows start none.
- `t3 workflow` and a query of T3's database (`~/.t3/userdata/statev2.sqlite`)
  fail: that folder is closed. The main clients, which run without nono, can read it.
- `/proc/<pid>/environ` of a process an earlier command started cannot be read.
- The keys of fnox do not reach a command, `GITHUB_TOKEN` apart: the variables are
  dropped, and `fnox get` cannot read the key that decrypts them. `fnox exec`
  still runs its command, without the values. `fnox list` works by the owner's
  choice, so an agent can name the variable it lacks. A project that needs one
  gets it by name from the owner, not by opening the pattern.
- `terraform` and `tofu` reach Google Cloud only with `GOOGLE_OAUTH_ACCESS_TOKEN`
  set for them, since `gcloud`, which prints that token, is closed.
- In a worktree of `~/.dotfiles`, `git config`, `git gc`, deleting a branch and
  saving the upstream of `push -u` are refused. `git commit` and `git rebase`
  print `Unable to create … packed-refs.lock` and succeed: what git may not do is
  drop a leftover ref that is not there.
- `lsof -ti tcp:PORT` finds nothing. Use a PID file or `pkill -f`.
- A program with a Landlock ruleset of its own cannot rename or link between
  folders (`EXDEV`) unless it handles `LANDLOCK_ACCESS_FS_REFER` and allows it.
