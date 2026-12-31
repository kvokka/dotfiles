#!/usr/bin/env bash
# Installs what the tests in hk.pkl run and the tools of the global hooks lack. The Git hooks workflow calls it, and its
# next steps find the tools on PATH.
set -euo pipefail

tools=(bun codex jq npm:mcp-proxy fnox gh rust cargo:jdx/fnox nono oh-my-posh rumdl)
sudo apt-get update -q
sudo apt-get install -yq authbind openssl zsh
# fnox only injects on 443. Allow the runner to bind that port on the fixture's loopback address alone.
origin="127.20.$((RANDOM % 254 + 1)).$((RANDOM % 254 + 1))"
sudo install -m 500 -o "$(id -u)" /dev/null "/etc/authbind/byaddr/$origin,443"
echo "AGENT_TEST_ORIGIN=$origin" >> "$GITHUB_ENV"
# The workflow makes the global hooks the only global layer of mise. These tools are in the other files of its folder, and
# mise ignores that folder inside the checkout (miserc.toml).
unset MISE_GLOBAL_CONFIG_FILE
export MISE_CONFIG_DIR=$RUNNER_TEMP/mise
cp -R home/dot-config/mise "$MISE_CONFIG_DIR"
# The hooks exercise the locally built fnox proxy. Skip release optimization on the CI runner.
CARGO_PROFILE_RELEASE_OPT_LEVEL=0 mise install "${tools[@]}"
mise bin-paths "${tools[@]}" >> "$GITHUB_PATH"
