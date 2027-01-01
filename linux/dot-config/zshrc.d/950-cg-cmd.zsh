# Limits a terminal as a whole (engineering/docs/command-limits.md). Only the first shell of a terminal, which starts in `main`;
# a shell with a command (`zsh -i -c`, as PID 1 is) is no terminal.
if [[ -o interactive && -z $ZSH_EXECUTION_STRING && -w /sys/fs/cgroup/cmd && $(< /proc/self/cgroup) == 0::/main ]]; then
  ~/.config/docker-compose/local-dev/cg-cmd
fi
