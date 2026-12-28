#!/bin/sh
# Set up this machine from the mise layout: install.sh [option of `mise bootstrap`...]
# Refuses to touch an existing ~/.dotfiles.
set -eu

here="$(cd "$(dirname "$0")" && pwd)"
checkout="$HOME/.dotfiles"
if [ -e "$checkout" ]; then
  echo "$checkout exists: this trial sets up empty machines only" >&2
  exit 1
fi

PATH="$HOME/.local/bin:$PATH"
export PATH
[ -x "$HOME/.local/bin/mise" ] || curl -fsSL https://mise.run | sh

mise exec python@3.15 -- python3 "$here/convert.py" "$checkout"
for config in "$checkout"/mise*.toml; do
  mise trust --quiet "$config"
done

# The packages, users and repositories of a bootstrap are in ~/.config/mise, and mise reads them before it deploys
# files. So this folder goes first, alone: with ~/.oh-my-zsh deployed too, its clone would find the folder taken.
mise -C "$checkout" dot apply --yes "$HOME/.config/mise"
mise -C "$checkout" bootstrap --yes "$@"
