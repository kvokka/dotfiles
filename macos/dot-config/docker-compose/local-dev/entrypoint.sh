#!/usr/bin/env sh

# $HOME is the `home` volume and outlives the container; the root filesystem is
# new in every container and has none of what a bootstrap puts outside $HOME (apt
# packages, accounts, /etc files). So the console bootstraps once per container and
# marks it outside the volume. On an old volume it leaves the dotfiles alone: the
# checkout may be in the middle of an edit, and that must not reach a home that
# works. A mark in the volume shows a home whose first bootstrap has not succeeded:
# the next start deploys the dotfiles there again. The other services share the volume and need no system packages: they wait
# for the console (docker-compose.yml) and leave DOTFILES_BOOTSTRAP_CONTAINER unset.
bootstrapped=/var/lib/dotfiles-bootstrapped
unfinished=$HOME/.config/dotfiles-unfinished

# A command of an agent and a terminal each run in a cgroup of their own under
# `cmd` (cg-cmd, in the folder `linux` of the dotfiles); everything else lives in
# `main`: PID 1 and what it starts, T3, the agents (docker puts an exec next to
# PID 1). The kernel lets a cgroup hand controllers to its children only while
# it holds no process itself, hence the move out of the root. The groups under
# `cmd` share two thirds of the RAM, so `main` keeps the rest whatever they do,
# and the kernel kills for that limit among them alone. With the cpu
# controller a cgroup is one party to the CPU however many processes it holds:
# `main` gets half of it against all of `cmd`. ubuntu creates the groups under
# `cmd` and moves its processes there, and a daemon back into `main`; the
# shared limit is root's. The tree is writable only with `writable-cgroups` of
# the compose file, which the console alone has.
if grep -Eq '^[^ ]+ /sys/fs/cgroup cgroup2 ([^ ,]+,)*rw(,| )' /proc/mounts; then
  sudo sh -ec '
    cd /sys/fs/cgroup
    mkdir main cmd
    for pid in $(cat cgroup.procs); do echo "$pid" > main/cgroup.procs || :; done 2>/dev/null
    echo "+cpu +memory +pids" > cgroup.subtree_control
    echo "+cpu +memory +pids" > cmd/cgroup.subtree_control
    awk "/MemTotal/ { printf \"%d\", \$2 * 1024 / 3 * 2 }" /proc/meminfo > cmd/memory.max
    chown ubuntu cgroup.procs main/cgroup.procs cmd cmd/cgroup.procs
  '
fi

bootstrap() {
  installer=$(curl -fsSL --retry 3 --max-time 60 https://mise.run) &&
    printf '%s\n' "$installer" | sh &&
    "$HOME/.local/bin/mise" bootstrap --yes "$@" &&
    rm -f "$unfinished" &&
    sudo touch "$bootstrapped"
}

new_container() {
  [ "${DOTFILES_BOOTSTRAP_CONTAINER:-}" = true ] && [ ! -f "$bootstrapped" ]
}
if new_container && [ -e "$HOME/.config/mise" ] && [ ! -e "$unfinished" ]; then
  bootstrap --skip dotfiles
elif new_container; then
  mkdir -p "$HOME/.config/mise"
  touch "$unfinished"
  cp -R "$HOME/.dotfiles/home/dot-config/mise/." "$HOME/.config/mise/"
  bootstrap
fi

if [ $# -eq 0 ]; then
    # No command was given → just start an interactive shell (e.g. `docker run -it` or compose without `command:`)
    exec zsh -l -i
else
    # Command was given (e.g. `tail -f /dev/null`, `python app.py`, `npm start`, …)
    # The trick `zsh -c 'exec "$@"' _ "$@"` makes zsh:
    #   1. source .zshenv → .zprofile → .zshrc (because of -l -i)
    #   2. then replace itself with the original command + all its arguments
    exec zsh -l -i -c 'exec "$@"' _ "$@"
fi
