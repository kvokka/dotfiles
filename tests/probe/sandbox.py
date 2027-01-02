#!/usr/bin/python3 -I
"""Trial launcher: closes the listed folders to one client and replaces itself with it, so the pid stays the same."""

import ctypes
import os
import sys
from pathlib import Path

HOME = Path.home()
MASKS = HOME / ".local/state/agent-sandbox/hidden"
HIDDEN = [".secrets", ".config/gcloud", ".t3/userdata/secrets"]
READ_ONLY = [".dotfiles/.git/hooks", ".config/mise"]
# linux/mount.h and linux/prctl.h
MS_RDONLY, MS_REMOUNT, MS_BIND, MS_REC, MS_SLAVE, PR_SET_NO_NEW_PRIVS = 1, 32, 4096, 16384, 1 << 19, 38
libc = ctypes.CDLL(None, use_errno=True)


def call(name, *args):
    if getattr(libc, name)(*args):
        code = ctypes.get_errno()
        raise OSError(code, f"{name}: {os.strerror(code)}", str(args))


def bind(source, target):
    call("mount", os.fsencode(source), os.fsencode(target), None, MS_BIND, None)
    # A user namespace may not clear nosuid, nodev and noexec of the mount below.
    kept = os.statvfs(target).f_flag & 0b1110
    call("mount", None, os.fsencode(target), None, MS_BIND | MS_REMOUNT | MS_RDONLY | kept, None)


uid, gid = os.getuid(), os.getgid()
os.unshare(os.CLONE_NEWUSER | os.CLONE_NEWNS)
Path("/proc/self/setgroups").write_text("deny")
Path("/proc/self/uid_map").write_text(f"{uid} {uid} 1")
Path("/proc/self/gid_map").write_text(f"{gid} {gid} 1")
call("mount", None, b"/", None, MS_REC | MS_SLAVE, None)
for path in HIDDEN:
    bind(MASKS / path.replace("/", "%"), HOME / path)
for path in READ_ONLY:
    bind(HOME / path, HOME / path)
call("prctl", PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)
os.execvp(sys.argv[1], sys.argv[1:])  # exec drops the capabilities of the namespace
