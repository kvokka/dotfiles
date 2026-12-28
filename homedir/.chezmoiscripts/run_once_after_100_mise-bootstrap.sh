#!/usr/bin/env sh

set -eu

# sh, not zsh: `mise bootstrap` installs zsh in this same run.
#
# This runs after apply, not before: `mise bootstrap` reads
# ~/.config/mise/config.toml, and chezmoi writes that file during apply. Run
# before apply, mise sees an empty config, reports "all tools are installed"
# and installs nothing.

if [ ! -x "$HOME/.local/bin/mise" ]; then
  echo "==> Installing mise..."
  curl -fsSL https://mise.run | sh
fi

PATH="$HOME/.local/bin:$PATH"
export PATH

# An installed mise older than the `min_version` of a config file fails every
# command that loads the config, `mise bootstrap` included. Only a self-update
# gets past it, and it works before the config loads. It names the version,
# because without one both the installer above and the update skip a release
# that is too young.
if ! refusal="$(NO_COLOR=1 mise ls 2>&1 >/dev/null)"; then
  version="$(printf '%s\n' "$refusal" | sed -n 's/.*mise version \([0-9.]*\) is required.*/\1/p' | head -n 1)"
  # shellcheck disable=SC2086 # no version, no argument
  mise self-update --yes $version
fi

MISE_JOBS="$(getconf _NPROCESSORS_ONLN 2>/dev/null || nproc)"
export MISE_JOBS

# DOTFILES_BOOTSTRAP_SKIP carries `mise bootstrap --skip` parts, and
# DOTFILES_BOOTSTRAP_TOOLS the tools to install when `tools` is one of them.
# CI sets both for its light run.
if [ -n "${DOTFILES_BOOTSTRAP_SKIP:-}" ]; then
  mise bootstrap --yes --skip "$DOTFILES_BOOTSTRAP_SKIP"
else
  mise bootstrap --yes
fi

if [ -n "${DOTFILES_BOOTSTRAP_TOOLS:-}" ]; then
  # shellcheck disable=SC2086 # DOTFILES_BOOTSTRAP_TOOLS is a list of tools
  mise install $DOTFILES_BOOTSTRAP_TOOLS
  mise reshim
fi
