#!/usr/bin/env bash
# Tries bubblewrap with a list of closed paths in a throwaway container. It mounts no file of this machine except the
# kernel's tracing folder, read-only, and removes the container afterwards.
#
#   tests/probe/run.sh            in a personal shell. It calls docker through sudo.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
docker=$(mise which docker 2>/dev/null || command -v docker)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# Docker's own profile plus the calls that bubblewrap needs.
curl -fsSL --retry 3 --max-time 60 -o "$work/default.json" \
  https://raw.githubusercontent.com/moby/profiles/seccomp/v0.3.0/seccomp/default.json
python3 -I - "$work" <<'PY'
import json, sys
from pathlib import Path
work = Path(sys.argv[1])
profile = json.loads((work / "default.json").read_text())
profile["syscalls"].insert(0, {"names": ["clone", "clone3", "mount", "pivot_root", "umount2", "unshare"], "action": "SCMP_ACT_ALLOW"})
(work / "narrow.json").write_text(json.dumps(profile))
PY

status=1
for seccomp in "$work/narrow.json" unconfined; do
  echo "== seccomp: ${seccomp##*/}"
  options=(--rm -i --cap-add BPF --cap-add PERFMON --security-opt "seccomp=$seccomp" --security-opt apparmor=unconfined
    -v /home/ubuntu -v /sys/kernel/tracing:/sys/kernel/tracing:ro)
  if [[ ${WRITABLE_CGROUPS:-1} == 1 ]]; then options+=(--security-opt writable-cgroups=true); fi
  if timeout 600 sudo "$docker" run "${options[@]}" ubuntu:26.04 bash -c '
    cat > /tmp/inside.py
    export DEBIAN_FRONTEND=noninteractive
    { apt-get update -q && apt-get install -yq --no-install-recommends bubblewrap bpftrace python3 openssh-client git procps sudo; } \
      > /tmp/apt.log 2>&1 || { tail -20 /tmp/apt.log; exit 1; }
    echo "ubuntu ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/ubuntu
    exec python3 -B /tmp/inside.py' < "$here/inside.py"; then
    status=0
    break
  fi
done
exit "$status"
