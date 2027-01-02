"""What of a folder is in use, for disk-guard beside it (engineering/docs/disk-guard.md of the dotfiles).

The environment of a process holds secrets. Nothing here prints or returns what a process shows, only the paths of the
trees the caller asked about.
"""

import os
import re
import stat
import subprocess
from pathlib import Path

PROC = Path("/proc")
DAY = 86400
UNSEEN_READS = DAY  # with `relatime` the kernel records a read, then none for so long unless the file changes
STARTUP = 60  # seconds in which a program makes the temporary files it keeps while it runs
SESSION = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
SEARCH_RULES = {".gitignore", ".ignore", ".rgignore", ".fdignore"}
EDGE = re.compile(r"[^\w.-]")  # what may follow a path in a list, a command or a sentence


def untouched(tree, since):
    """The bytes of a tree nobody touched after `since`, as far as the kernel tells, and the files of which somebody
    may have read after it unrecorded. None if it was touched. A disk scan can read directories and symlinks without
    reading any data. A tree with a file of another user, a closed folder or another file system stays."""
    size, unsure, device, left = 0, [], os.lstat(tree.parent).st_dev, [tree]
    while left:
        path = left.pop()
        try:
            info = os.lstat(path)
            folder = stat.S_ISDIR(info.st_mode)
            changed = max(info.st_mtime, info.st_ctime)
            if changed > since:
                return None
            # Searching a checkout reads its ignore rules without using the files it contains.
            rule = os.path.basename(path) in SEARCH_RULES or str(path).endswith("/.git/info/exclude")
            if not (folder or rule or stat.S_ISLNK(info.st_mode)):
                if info.st_atime > since:
                    return None
                # A read after a change is always recorded, so only the second one can be missing.
                if info.st_atime > max(changed, since - UNSEEN_READS):
                    unsure.append(path)
            if info.st_uid != os.getuid():
                return None
            if folder:
                if info.st_dev != device:
                    return None
                left.extend(entry.path for entry in os.scandir(path))
        except OSError:
            return None  # closed, or it just went away and someone is at work beside it
        size += info.st_blocks * 512
    return size, unsure


def watch(files):
    """Make the kernel record the next read of each file: it does so after any change, even to the same permissions.
    The change also starts the wait of `untouched` again."""
    for file in files:
        os.chmod(file, stat.S_IMODE(os.lstat(file).st_mode))


def shown(process):
    """All that a process shows of the files it uses. One of another user shows its arguments alone."""
    parts, links = [], [process / name for name in ("cwd", "root", "exe")]
    try:
        links += (process / "fd").iterdir()
    except OSError:
        pass  # closed, or it ended
    for link in links:
        try:
            parts.append(os.readlink(link))
        except OSError:
            continue
    for name in ("maps", "cmdline", "environ"):
        try:
            parts.append(os.fsdecode((process / name).read_bytes()))
        except OSError:
            continue
    return "\0".join((*parts, ""))


def in_use(trees):
    """Those of the trees that a process uses. It uses a tree if it works, maps, listens or has a file open there, or if
    its arguments or environment name the tree. The folder of a session is in use while a process names the session."""
    names = {str(tree) for tree in trees}
    sessions = {tree.name: str(tree) for tree in trees if re.fullmatch(SESSION, tree.name)}
    root = os.path.commonpath([tree.parent for tree in trees])
    longest, start, used = max(map(len, names)), re.compile(re.escape(f"{root}/")), set()

    def read(text):
        for found in start.finditer(text):
            path = text[found.start():found.start() + longest + 1]
            used.update(name for edge in EDGE.finditer(path, len(found[0])) if (name := path[:edge.start()]) in names)
        used.update(tree for session, tree in sessions.items() if session in text)

    for process in PROC.glob("[0-9]*"):
        read(shown(process))
    read(os.fsdecode((PROC / "net/unix").read_bytes()))
    return used


def starts():
    """When each running process started. Those of other users show it too."""
    boot = int(re.search(r"^btime (\d+)", (PROC / "stat").read_text(), re.M)[1])
    times = []
    for process in PROC.glob("[0-9]*"):
        try:
            fields = (process / "stat").read_text(errors="replace").rsplit(")", 1)[1].split()
        except OSError:
            continue
        times.append(boot + int(fields[19]) / os.sysconf("SC_CLK_TCK"))
    return times


def from_startup(tree, times):
    """Whether the tree appeared while a process that still runs was starting. Then it may be its own, with a path only
    its memory or a file of settings holds."""
    # os.stat does not tell the birth of a file before Python 3.15.
    born = subprocess.run(["stat", "--format=%W", "--", tree], check=False, capture_output=True, text=True).stdout
    return any(-2 <= int(born or 0) - time <= STARTUP for time in times)
