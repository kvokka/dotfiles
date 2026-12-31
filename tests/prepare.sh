#!/usr/bin/env bash
# Installs what the tests in hk.pkl run and mise.toml can't declare. The Git hooks workflow calls it, and its next steps
# find the tools on PATH.
set -euo pipefail

sudo apt-get update -q
sudo apt-get install -yq authbind openssl zsh
# fnox only injects on 443. Allow the runner to bind that port on the fixture's loopback address alone.
origin="127.20.$((RANDOM % 254 + 1)).$((RANDOM % 254 + 1))"
sudo install -m 500 -o "$(id -u)" /dev/null "/etc/authbind/byaddr/$origin,443"
echo "AGENT_TEST_ORIGIN=$origin" >> "$GITHUB_ENV"
# `fnox-agent` and the Rust that builds it have their only pin in the configuration of the dotfiles. In mise.toml the
# build would take minutes: this one skips the optimization of a release, which a machine must keep.
# The workflow makes the global hooks the only global layer of mise, and mise ignores the source folder inside the
# checkout (miserc.toml). So a copy takes the place of that layer.
unset MISE_GLOBAL_CONFIG_FILE
export MISE_CONFIG_DIR=$RUNNER_TEMP/mise
cp -R home/dot-config/mise "$MISE_CONFIG_DIR"
cd "$RUNNER_TEMP" # away from mise.lock, which has no entry for these two
CARGO_PROFILE_RELEASE_OPT_LEVEL=0 mise install rust cargo:jdx/fnox
mise bin-paths rust cargo:jdx/fnox >> "$GITHUB_PATH"
