#!/usr/bin/env bash
# Checks an installation by tests/install.sh: every part is in place, and so is the launcher of Codex.
set -euo pipefail

cd "$HOME"
mise --version
mise bootstrap status
mise dot status --missing
test -x .local/bin/codex-trusted
cmp .dotfiles/home/dot-local/bin/codex-trusted .local/bin/codex-trusted
test -L .claude.json
test -f .claude/.config.json
test .claude.json -ef .claude/.config.json
