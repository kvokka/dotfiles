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
# Ubuntu forbids the user namespace of agent-sandbox to programs without an AppArmor profile.
sudo sysctl -qw kernel.apparmor_restrict_unprivileged_userns=0
