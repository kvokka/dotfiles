# A terminal of the container is limited as a whole, as one command of an agent is
# (~/.dotfiles/macos/dot-config/docker-compose/local-dev/README.md, "A command that runs away"):
# what runs away in it takes neither T3 nor the agents down. Only the first shell of a terminal, which starts in `main`;
# a shell with a command (`zsh -i -c`, as PID 1 is) is no terminal.
if [[ -o interactive && -z $ZSH_EXECUTION_STRING && -w /sys/fs/cgroup/cmd && $(< /proc/self/cgroup) == 0::/main ]]; then
  ~/.config/docker-compose/local-dev/cg-cmd
fi
