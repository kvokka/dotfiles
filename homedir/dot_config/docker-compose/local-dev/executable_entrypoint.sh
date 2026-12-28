#!/usr/bin/env sh

# $HOME is the `home` volume and outlives the container; the root filesystem is
# new in every container. A fresh volume gets the dotfiles, and chezmoi's
# run_once script runs `mise bootstrap`. That apply had no fnox yet, so T3's
# settings are applied again with the keys fnox holds; its variables are set in
# ~/.zshenv. A new console container on an old
# volume (`up --build`, `up --force-recreate`) has lost what the bootstrap put
# outside $HOME (apt packages, accounts, /etc files), while chezmoi's state in
# the volume says the script ran: so the console bootstraps once per container,
# marked outside the volume. `chezmoi apply` and a restart never bootstrap.
# Only the console sets DOTFILES_BOOTSTRAP_CONTAINER: the other services wait
# for the dotfiles (wait-for-ready) and need no system packages.
bootstrapped=/var/lib/dotfiles-bootstrapped

# A command of an agent and a terminal each run in a cgroup of their own under
# `cmd` (cg-cmd, next to this file in the dotfiles); everything else lives in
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
if grep -q '^cgroup /sys/fs/cgroup cgroup2 rw' /proc/mounts; then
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

if [ ! -f "$HOME/.local/.dotfiles-applied" ]; then
  sh -c "cd $HOME && $(curl -fsLS get.chezmoi.io/lb)" -- init --apply --force --purge-binary --source "$HOME/.dotfiles" kvokka &&
    { zsh -c '"$HOME/.local/bin/mise" exec -- chezmoi apply --force "$HOME/.t3/userdata"' || echo "T3 goes on without the keys of fnox" >&2; } &&
    touch "$HOME/.local/.dotfiles-applied" &&
    sudo touch "$bootstrapped"
elif [ "${DOTFILES_BOOTSTRAP_CONTAINER:-}" = true ] && [ ! -f "$bootstrapped" ]; then
  # The tasks of the bootstrap call mise by its name.
  PATH="$HOME/.local/bin:$PATH" "$HOME/.local/bin/mise" bootstrap --yes && sudo touch "$bootstrapped"
fi

# # Use this block for mitmproxy, #mitmproxy
# sudo cp .devcontainer/proxy/mitmproxy/mitmproxy-ca-cert.pem /usr/local/share/ca-certificates/mitmproxy-ca-cert.crt
# sudo update-ca-certificates
# export NODE_EXTRA_CA_CERTS=/etc/ssl/certs/ca-certificates.crt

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
