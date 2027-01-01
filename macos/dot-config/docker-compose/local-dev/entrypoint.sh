#!/usr/bin/env sh

# Bootstraps each new container once, the dotfiles on a new volume alone (engineering/docs/container.md).
# The first mark lies outside the `home` volume and goes with the container. The second lies in it.
bootstrapped=/var/lib/dotfiles-bootstrapped
unfinished=$HOME/.config/dotfiles-unfinished

# The cgroups `main` and `cmd` (engineering/docs/command-limits.md). A cgroup hands controllers to its children only
# while it holds no process itself, hence the move out of the root. ubuntu creates the groups under `cmd` and moves
# processes; the shared limit stays root's. Only `writable-cgroups` of the compose file makes the tree writable.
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
