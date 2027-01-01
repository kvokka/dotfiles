#!/usr/bin/env bash
# GitHub's Ubuntu runner. Bring up loopback, then drop privileges before starting any client.
set -euo pipefail

ip link set lo up
exec setpriv --reuid="$SUDO_UID" --regid="$SUDO_GID" --clear-groups --no-new-privs env -i "$@"
