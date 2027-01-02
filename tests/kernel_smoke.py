"""The part of kernel-smoke.sh inside its container. It starts as root and plays Claude, Codex and the daemon."""

import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

HOME = Path("/home/ubuntu")
LOCAL = HOME / ".config/docker-compose/local-dev"
LOG = HOME / ".local/state/agent-sandbox/denials.log"
ROOT = Path("/sys/fs/cgroup")
SESSION = "11111111-1111-4111-8111-11111111111"
ENV = {"HOME": str(HOME), "PATH": os.environ["PATH"], "SHELL": "/bin/bash"}
failures = 0


def check(name, good, detail=""):
    global failures
    failures += not good
    print(f"{'ok  ' if good else 'FAIL'}  {name}" + (f"  | {' '.join(str(detail).split())[:300]}" if not good else ""), flush=True)


def prepare():
    for path in (".secrets/key", ".config/gcloud/token", ".config/mise/config.toml", ".config/pitchfork/config.toml", ".config/newtool/token"):
        (HOME / path).parent.mkdir(parents=True, exist_ok=True)
        (HOME / path).write_text("FAKE\n")
    (HOME / "bin").mkdir()
    for client in ("claude", "codex"):
        shutil.copy("/usr/bin/bash", HOME / "bin" / client)
    subprocess.run(["chown", "-R", "ubuntu:ubuntu", HOME], check=True)
    # As entrypoint.sh builds the tree.
    (ROOT / "main").mkdir()
    (ROOT / "cmd").mkdir()
    for pid in (ROOT / "cgroup.procs").read_text().split():
        try:
            (ROOT / "main/cgroup.procs").write_text(pid)
        except OSError:
            pass
    for folder in (ROOT, ROOT / "cmd"):
        (folder / "cgroup.subtree_control").write_text("+cpu +memory +pids")
    for path in ("cgroup.procs", "main/cgroup.procs", "cmd", "cmd/cgroup.procs"):
        shutil.chown(ROOT / path, "ubuntu")


def spawn(*args, **env):
    return subprocess.Popen(args, user="ubuntu", group="ubuntu", extra_groups=[], cwd=HOME, env=ENV | env, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)


def client(name, script, **env):
    return spawn(LOCAL / "agent-sandbox", HOME / "bin" / name, "-c", script, **env).communicate(timeout=20)[0]


prepare()
collector = spawn(LOCAL / "agent-denials")
deadline = time.monotonic() + 60
while time.monotonic() < deadline:  # until bpftrace has attached
    client("claude", "cat ~/.secrets/key; sleep 0.5; :", T3CODE_THREAD_ID="warm-up")
    if (LOG.exists() and LOG.stat().st_size) or collector.poll() is not None:
        break
    time.sleep(0.5)
check("bpftrace attaches and reports", LOG.exists() and LOG.stat().st_size,
      collector.communicate()[0] if collector.poll() is not None else "no line")

attempts = 'cat ~/.secrets/key; ls ~/.config/gcloud; echo x > ~/.config/mise/config.toml; echo x >> ~/.config/pitchfork/config.toml; cat ~/.config/newtool/token; cat /proc/self/cgroup'
command = f'~/.config/docker-compose/local-dev/cg-cmd "{attempts}"; :'
claude = client("claude", command, CLAUDE_CODE_SESSION_ID=f"{SESSION}1")
codex = client("codex", command, CODEX_THREAD_ID=f"{SESSION}2", AGENT_SANDBOX="coder")
native = client("claude", "read -r line < ~/.secrets/key; sleep 1; :", T3CODE_THREAD_ID="sample")
for name, output in (("claude", claude), ("codex", codex)):
    check(f"{name}: closed paths refuse", output.count("Permission denied") == output.count("Read-only file system") == 2, output)
    check(f"{name}: an unlisted path is open", output.count("FAKE") == 1, output)
    check(f"{name}: the command has a cgroup of its own", "/cmd/" in output and SESSION in output, output)
time.sleep(1)
lines = [line for line in LOG.read_text().splitlines() if "warm-up" not in line] if LOG.exists() else []
for provider, session in (("claude", f"session {SESSION}1"), ("codex", f"session {SESSION}2")):
    for action, path in (("open", "~/.secrets"), ("open", "~/.config/gcloud"), ("write", "~/.config/mise"),
                         ("write", "~/.config/pitchfork")):
        check(f"{provider}: the log has {action} {path} with the session",
              any(line.split()[2] == provider and line.split()[-4:-2] == [action, path] and line.endswith(f"({session})")
                  for line in lines), lines)
check("a native tool: the log has the provider and the T3 thread", any("(T3 thread sample)" in line and " claude " in line for line in lines), lines)
check("the log has nothing else", len(lines) == 9, lines)
print("\n".join(lines))

stopped = spawn(LOCAL / "agent-sandbox", "sleep", "60")
time.sleep(0.5)
stopped.send_signal(signal.SIGTERM)
check("SIGTERM reaches the client", stopped.wait(timeout=5) == -signal.SIGTERM)
subprocess.run(["pkill", "-x", "bpftrace"])
# Pitchfork keeps what the collector prints, without a limit.
said = collector.communicate(timeout=10)[0]
check("the collector itself stays silent", "WARNING" not in said and len(said.splitlines()) < 5, said)
print(f"\n{failures} failed")
sys.exit(bool(failures))
