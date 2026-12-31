#!/usr/bin/env bash
# Installs the dotfiles of this checkout by the commands of README.md. Only for the empty home of a CI job. SKIP names
# the parts of `mise bootstrap` to leave out.
set -euo pipefail

echo "Skipped parts: ${SKIP:-none}"
cp -a "$GITHUB_WORKSPACE" "$HOME/.dotfiles"
mkdir -p "$HOME/.config"
cp -R "$HOME/.dotfiles/home/dot-config/mise" "$HOME/.config/"
installer=$(curl -fsSL --retry 3 --max-time 60 https://mise.run)
printf '%s\n' "$installer" | sh
cd "$HOME" # mise.toml of the checkout is for its checks
"$HOME/.local/bin/mise" bootstrap --yes ${SKIP:+"--skip=$SKIP"}
echo "$HOME/.local/bin" >> "$GITHUB_PATH"
