# Local dev compose

The devcontainer replacement.

The host `~/.dotfiles` (the chezmoi source) is bind-mounted at `~/.dotfiles`
inside the container, and `entrypoint.sh` passes it as `--source` to the
chezmoi one-liner: the container applies the same checkout the host does and
clones nothing. It is mounted outside `~/.local` on purpose: docker creates
the parent directories of a nested bind mount inside the `home` volume as
root, which would break mise writing to `~/.local/bin` and `~/.local/share`.

The `home` volume outlives the container, the root filesystem does not. A
fresh volume gets the dotfiles, and chezmoi's `run_once` script runs
`mise bootstrap`. A new `console` container on an existing volume
(`dcupb`, `up --force-recreate`) runs `mise bootstrap` once more for the apt
packages, accounts and `/etc` files it lost: the marker
`/var/lib/dotfiles-bootstrapped` lives in the container, so a restart or
`chezmoi apply` does not repeat it. Only `console` sets
`DOTFILES_BOOTSTRAP_CONTAINER`; `dcr` turns it off for its throwaway
container.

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

- The agents T3 starts. Where the tree is there, the daemon `t3`
  (`mise/config.devcontainer.toml`) starts the server with two variables,
  which every agent inherits. `CLAUDE_CODE_SHELL_PREFIX` is `cg-cmd`, so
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
- A container without the tree runs as it did: the daemon sets no variable,
  a terminal stays where it is, and `cg-cmd`, called all the same or from a
  sandbox that forbids writing the tree, runs the command as it is.
- None of this reaches macOS: `.chezmoiignore` leaves `cg-cmd`, the terminal's
  snippet and `~/.t3/zsh` out there.
- What goes on in a group: `cat /sys/fs/cgroup/cmd/*/memory.events`, and
  `memory.peak`, `pids.peak`, `cgroup.procs` next to it.
