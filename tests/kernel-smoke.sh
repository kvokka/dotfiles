#!/usr/bin/env bash
# Tries the sandbox of the agents and the log of their attempts on the kernel of this machine, in a throwaway container
# with fake secrets. Run it in a personal shell of the container after an update of OrbStack. It calls docker through sudo.
set -euo pipefail
repository=$(cd "$(dirname "$0")/.." && pwd)
docker=$(mise which docker 2> /dev/null || command -v docker)
options=(--rm --init -i --cap-add BPF --cap-add PERFMON --security-opt writable-cgroups=true --security-opt apparmor=unconfined
  --security-opt "seccomp=$repository/macos/dot-config/docker-compose/local-dev/seccomp.json"
  -v /home/ubuntu -v /sys/kernel/tracing:/sys/kernel/tracing:ro)
timeout 300 sudo "$docker" run "${options[@]}" ubuntu:26.04 bash -c '
  set -e
  mkdir -p /home/ubuntu/.config/docker-compose/local-dev
  tar -xC /home/ubuntu/.config/docker-compose/local-dev
  export DEBIAN_FRONTEND=noninteractive
  { apt-get update -q && apt-get install -yq --no-install-recommends bpftrace python3 procps sudo; } > /tmp/apt.log 2>&1 ||
    { tail -20 /tmp/apt.log; exit 1; }
  echo "ubuntu ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/ubuntu
  uname -r
  exec python3 -B /home/ubuntu/.config/docker-compose/local-dev/kernel_smoke.py' \
  < <(tar -c -C "$repository/tests" kernel_smoke.py \
    -C "$repository/linux/dot-config/docker-compose/local-dev" agent-sandbox agent-denials cg-cmd sandbox.toml)
