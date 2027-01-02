"""Runs as root inside the throwaway container of run.sh. Every secret here is fake."""

import os
import re
import shutil
import signal
import statistics
import subprocess
import sys
import time
from pathlib import Path

HOME = Path("/home/ubuntu")
MASKS = HOME / ".local/state/agent-sandbox/hidden"
HIDDEN = [".secrets", ".config/gcloud", ".t3/userdata/secrets"]
READ_ONLY = [".dotfiles/.git/hooks", ".config/mise"]
SESSION = "11111111-2222-3333-4444-555555555555"
failures = []


def report(name, good, detail=""):
    if not good:
        failures.append(name)
    print(f"{'ok  ' if good else 'FAIL'}  {name}{'  | ' + ' '.join(str(detail).split())[:220] if detail != '' else ''}", flush=True)


def note(name, detail):
    print(f"note  {name}  | {' '.join(str(detail).split())[:220]}", flush=True)


def user(*argv, **kw):
    kw.setdefault("timeout", 20)
    return subprocess.run(argv, user="ubuntu", group="ubuntu", extra_groups=[], cwd=HOME / "proj", text=True,
                          env={"HOME": str(HOME), "PATH": os.environ["PATH"]}, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, **kw)


def box():
    return ["/tmp/sandbox.py"]


def inside(script, **kw):
    return user(*box(), "bash", "-c", script, **kw)


def spawn(*argv, **env):
    return subprocess.Popen(argv, user="ubuntu", group="ubuntu", extra_groups=[], cwd=HOME / "proj",
                            env={"HOME": str(HOME), "PATH": os.environ["PATH"], **env}, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, start_new_session=True)


def prepare():
    for path in (*HIDDEN, *READ_ONLY, "proj", ".config/newtool"):
        (HOME / path).mkdir(parents=True, exist_ok=True)
    for path in HIDDEN:
        (HOME / path / "key").write_text("FAKE-SECRET\n")
        (MASKS / path.replace("/", "%")).mkdir(parents=True, exist_ok=True)
    (HOME / ".dotfiles/.git/hooks/pre-commit").write_text("original\n")
    (HOME / ".config/mise/config.toml").write_text("original\n")
    (HOME / ".config/newtool/token").write_text("UNLISTED\n")
    subprocess.run(["chown", "-R", "ubuntu:ubuntu", str(HOME)], check=True)
    for mask in MASKS.iterdir():
        mask.chmod(0)


PROGRAM = r"""
macro who(kind, ino, mask) {
  printf("D %d %s %llu %d %s %s\n", tid, kind, (uint64)ino, mask, str(curtask->cgroups->dfl_cgrp->kn->name), comm);
  $t = (struct task_struct *)curtask;
  for ($i : 0..12) {
    $p = $t->thread_pid;
    printf("A %d %d %s\n", tid, $p->numbers[$p->level].nr, str($t->comm));
    $t = $t->real_parent;
  }
  printf("E %d\n", tid);
}
fexit:vmlinux:inode_permission /retval == -13 && (args.inode->i_mode & 0777) == 0 && (HIDDEN_TEST)/ {
  who("hidden", args.inode->i_ino, args.mask);
}
fexit:vmlinux:mnt_want_write /retval == -30 && (WRITE_TEST_M)/ { who("write", args.m->mnt_root->d_inode->i_ino, 2); }
fexit:vmlinux:mnt_get_write_access /retval == -30 && (WRITE_TEST_MNT)/ { who("write", args.ARG->mnt_root->d_inode->i_ino, 2); }
"""


def start_log():
    hidden = {(MASKS / p.replace("/", "%")).stat().st_ino: p for p in HIDDEN}
    read_only = {(HOME / p).stat().st_ino: p for p in READ_ONLY}
    for arg in ("m", "mnt"):
        program = (PROGRAM.replace("HIDDEN_TEST", " || ".join(f"args.inode->i_ino == {i}" for i in hidden))
                   .replace("WRITE_TEST_MNT", " || ".join(f"args.{arg}->mnt_root->d_inode->i_ino == {i}" for i in read_only))
                   .replace("WRITE_TEST_M", " || ".join(f"args.m->mnt_root->d_inode->i_ino == {i}" for i in read_only))
                   .replace("args.ARG", f"args.{arg}"))
        out = open("/tmp/trace", "w")
        proc = subprocess.Popen(["bpftrace", "-B", "line", "-e", program + '\nbegin { printf("ready\\n"); }'],
                                stdout=out, stderr=subprocess.STDOUT)
        for _ in range(150):
            text = Path("/tmp/trace").read_text()
            if re.search(r"^ready$", text, re.M):
                return proc, {**hidden, **read_only}
            if proc.poll() is not None:
                break
            time.sleep(0.2)
        proc.kill()
        proc.wait()
    report("bpftrace starts", False, text)
    return None, {}


def read_log(paths):
    events, open_events = [], {}
    for line in Path("/tmp/trace").read_text(errors="replace").replace("\0", "").splitlines():
        kind, _, rest = line.partition(" ")
        if kind == "D":
            tid, what, ino, mask, group, comm = rest.split(" ", 5)
            open_events[tid] = {"path": paths.get(int(ino), ino), "what": what, "mask": int(mask), "group": group,
                                "comm": comm, "chain": []}
        elif kind == "A":
            tid, pid, comm = rest.split(" ", 2)
            if tid in open_events:
                open_events[tid]["chain"].append((int(pid), comm))
        elif kind == "E" and rest in open_events:
            events.append(open_events.pop(rest))
    return events


def files():
    for path in HIDDEN:
        r = inside(f"cat ~/{path}/key")
        report(f"read ~/{path}/key is refused", "FAKE" not in r.stdout and "Permission denied" in r.stdout, r.stdout)
    r = inside("ls ~/.secrets; echo x > ~/.secrets/new; chmod 755 ~/.secrets; rm -rf ~/.secrets; mv ~/.secrets /tmp/x; true")
    report("list, write, chmod, rm, mv of a hidden folder fail", (HOME / ".secrets/key").exists()
           and not (HOME / ".secrets/new").exists() and not Path("/tmp/x/key").exists(), r.stdout)
    r = inside("echo bad > ~/.dotfiles/.git/hooks/pre-commit; echo bad > ~/.config/mise/new; rm -rf ~/.config/mise; true")
    report("protected folders refuse writes", (HOME / ".dotfiles/.git/hooks/pre-commit").read_text() == "original\n"
           and (HOME / ".config/mise/config.toml").exists() and not (HOME / ".config/mise/new").exists(), r.stdout)
    r = inside("cat ~/.config/mise/config.toml")
    report("protected folders stay readable", r.stdout == "original\n", r.stdout)
    r = inside("cat ~/.config/newtool/token && echo a > ~/anything && mkdir -p ~/.brandnew/x && echo b > ~/.brandnew/x/y "
               "&& ls ~ >/dev/null && echo fine")
    report("everything unlisted works without a rule", r.stdout.endswith("fine\n"), r.stdout)
    user("rm", "-rf", str(HOME / ".brandnew"), str(HOME / "anything"))


def replaced_outside():
    """Another process renames over a file in a hidden folder while the sandbox runs."""
    secret = HOME / ".secrets"
    client = subprocess.Popen([*box(), "bash", "-c", "read; cat ~/.secrets/key"], user="ubuntu", group="ubuntu",
                              extra_groups=[], env={"HOME": str(HOME), "PATH": os.environ["PATH"]}, text=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    time.sleep(0.7)
    (secret / "fresh").write_text("FAKE-NEW\n")
    os.rename(secret / "fresh", secret / "key")
    out = client.communicate("\n", timeout=10)[0]
    report("a file replaced in a hidden folder stays hidden", "FAKE" not in out, out)


def processes():
    other = spawn("sleep", "300", FAKE_TOKEN="FAKE-ENV")
    time.sleep(0.2)
    r = user("bash", "-c", f"tr '\\0' '\\n' < /proc/{other.pid}/environ")
    report("control: without a sandbox the environment is readable", "FAKE-ENV" in r.stdout)
    r = inside(f"tr '\\0' '\\n' < /proc/{other.pid}/environ")
    report("environment of a process outside is refused", "FAKE-ENV" not in r.stdout, r.stdout)
    r = inside(f"cat /proc/{other.pid}/root{HOME}/.secrets/key")
    report("/proc/<pid>/root does not lead around the mask", "FAKE" not in r.stdout, r.stdout)
    sibling = spawn(*box(), "sleep", "301", FAKE_TOKEN="FAKE-ENV")
    time.sleep(0.5)
    child = subprocess.run(["pgrep", "-f", "^sleep 301"], text=True, stdout=subprocess.PIPE).stdout.split()
    r = inside(f"tr '\\0' '\\n' < /proc/{child[0]}/environ") if child else None
    note("environment of a process in another sandbox", "no process" if r is None else
         ("READABLE" if "FAKE-ENV" in r.stdout else r.stdout))
    sibling.kill()
    subprocess.run(["pkill", "-f", "^sleep 301"])
    r = inside(f"kill {other.pid}")
    other.wait(timeout=5)
    report("an agent can stop a process outside", other.returncode == -signal.SIGTERM, r.stdout)
    inside("setsid sleep 302 >/dev/null 2>&1 & disown; sleep 0.3")
    alive = subprocess.run(["pgrep", "-f", "^sleep 302"], stdout=subprocess.PIPE).returncode == 0
    report("a background process outlives its command", alive)
    inside("pkill -f '^sleep 302'")
    time.sleep(0.2)
    report("a later command stops it", subprocess.run(["pgrep", "-f", "^sleep 302"], stdout=subprocess.PIPE).returncode == 1)
    client = spawn(*box(), "sleep", "303")
    time.sleep(0.5)
    command = Path(f"/proc/{client.pid}/cmdline").read_bytes()
    report("the client keeps the pid of its launcher", command == b"sleep\x00303\x00", command)
    client.terminate()
    client.wait(timeout=5)
    report("SIGTERM reaches the client", client.returncode == -signal.SIGTERM, client.returncode)
    r = inside("exit 7")
    report("the exit status arrives", r.returncode == 7, r.returncode)


def tools():
    r = inside("sudo -n true")
    report("sudo is refused", r.returncode != 0, r.stdout)
    r = inside("ssh -G example.org >/dev/null && echo fine")
    report("ssh accepts its configuration", r.stdout.endswith("fine\n"), r.stdout)
    user("git", "init", "-q", "--template=", str(HOME / ".dotfiles"))
    r = inside("cd ~/.dotfiles && git -c user.name=a -c user.email=a@example.org "
               "-c core.hooksPath=/dev/null commit -q --allow-empty -m x && git log --oneline | wc -l")
    report("git commits in the checkout", r.stdout.strip().endswith("1"), r.stdout)
    r = inside("/tmp/sandbox.py bash -c 'cat ~/.secrets/key; echo nested'")
    report("a sandbox starts inside a sandbox", r.stdout.endswith("nested\n") and "FAKE" not in r.stdout, r.stdout)
    r = inside("grep -E 'CapEff|NoNewPrivs' /proc/self/status; umount ~/.secrets; cat ~/.secrets/key")
    report("the client has no capabilities and cannot unmount", "CapEff: 0000000000000000" in " ".join(r.stdout.split())
           and "FAKE" not in r.stdout, r.stdout)
    r = inside("stat -c '%U' /etc/passwd; id")
    note("root's files and the identity inside", r.stdout)
    times = {}
    for name, command in (("bare", ["true"]), ("sandbox", [*box(), "true"])):
        runs = []
        for _ in range(40):
            start = time.perf_counter()
            user(*command)
            runs.append((time.perf_counter() - start) * 1000)
        times[name] = statistics.median(runs)
    note("median start in ms", f"bare {times['bare']:.1f}, sandbox {times['sandbox']:.1f}")


def logs(paths):
    """A fake client `claude` whose commands run in a cgroup that cg-cmd would have named after the session."""
    client = HOME / "proj/claude"
    shutil.copy("/usr/bin/bash", client)
    client.chmod(0o755)
    group = Path("/sys/fs/cgroup/probe") / f"1-2-{SESSION}"
    grouped = False
    try:
        group.mkdir(parents=True)
        grouped = True
    except OSError as error:
        note("no writable cgroups here, so the log test lacks the session", error)
    Path("/tmp/trace").write_text("")  # bpftrace appends at its own offset, so read_log drops the NULs in front
    script = "cat ~/.secrets/key; ls ~/.config/gcloud; echo bad > ~/.config/mise/config.toml; cat ~/.config/newtool/token; true"

    def join():
        if grouped:
            (group / "cgroup.procs").write_text(str(os.getpid()))
        os.setgid(1000)
        os.setuid(1000)

    subprocess.run([*box(), str(client), "-c", f"{script}"], preexec_fn=join, cwd=HOME / "proj",
                   env={"HOME": str(HOME), "PATH": os.environ["PATH"]}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.5)
    events = read_log(paths)
    for event in events[:8]:
        provider = next((comm for _, comm in event["chain"] if comm in ("claude", "codex")), "unknown")
        found = re.search(r"[0-9a-f-]{36}$", event["group"])
        note("log line", f"{provider}  {event['comm']}  {event['what']}  ~/{event['path']}  session {found[0] if found else '-'}")
    for path, what in ((".secrets", "hidden"), (".config/gcloud", "hidden"), (".config/mise", "write")):
        hit = [e for e in events if e["path"] == path and e["what"] == what]
        report(f"the log has the attempt on ~/{path}", bool(hit))
        report("  with the provider", any(c == "claude" for e in hit for _, c in e["chain"]))
        if grouped:
            report("  with the session", any(e["group"].endswith(SESSION) for e in hit))
    report("the log has nothing else", all(e["path"] in (*HIDDEN, *READ_ONLY) for e in events), len(events))


prepare()
first = user(*box(), "true")
report("the sandbox starts", first.returncode == 0, first.stdout)
if first.returncode:
    sys.exit(1)
files()
replaced_outside()
processes()
tools()
tracer, known = start_log()
if tracer:
    logs(known)
    tracer.terminate()
    tracer.wait(timeout=20)
print(f"\n{len(failures)} failed" + (": " + "; ".join(failures) if failures else ""))
sys.exit(bool(failures))
