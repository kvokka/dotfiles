#!/bin/sh
# Set up this machine from the checkout this file lies in: install.sh [option of `mise bootstrap`...]
set -eu

checkout="$(cd "$(dirname "$0")" && pwd)"
version="$(sed -n 's/^min_version = "\(.*\)"$/\1/p' "$checkout/mise.toml")"
PATH="$HOME/.local/bin:$PATH"
MISE_JOBS="$(getconf _NPROCESSORS_ONLN)"
export PATH MISE_JOBS

# Both commands name the version: without one they skip a release that is too young, and the configs refuse an older one.
if [ ! -x "$HOME/.local/bin/mise" ]; then
  curl -fsSL https://mise.run | MISE_VERSION="v$version" sh
elif ! (cd "$checkout" && mise trust --quiet mise.toml && mise ls) >/dev/null 2>&1; then
  mise self-update --yes "$version"
fi
for config in "$checkout"/mise*.toml; do
  mise trust --quiet "$config"
done

# mise reads the packages, users and repositories of a bootstrap from ~/.config/mise before it deploys files. So this
# folder goes first, alone: with ~/.oh-my-zsh deployed too, its clone would find the folder taken.
mise -C "$checkout" dot apply --yes "$HOME/.config/mise"
exec mise -C "$checkout" bootstrap --yes "$@"
