"""Start agent-sandbox in a home of a test."""

import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

from dotfiles import REPOSITORY, run_isolated

LOCAL = Path(".config/docker-compose/local-dev")
SOURCE = REPOSITORY / "linux/dot-config/docker-compose/local-dev"


def refused():
    """Why this machine can't run the sandbox. In CI the tests run anyway and fail, because tests/prepare.sh allows it."""
    if sys.platform != "linux":
        return "the sandbox is Linux only"
    probe = [sys.executable, "-c", "import os; os.unshare(os.CLONE_NEWUSER | os.CLONE_NEWNS)"]
    if not os.environ.get("CI") and subprocess.run(probe, capture_output=True).returncode:
        return "this container predates seccomp.json. Recreate it with `dcupb` on the host"
    return ""


needs_sandbox = unittest.skipIf(refused(), refused())


def install(home):
    """Put the launcher and its list where the dotfiles deploy them."""
    target = home / LOCAL
    target.mkdir(parents=True, exist_ok=True)
    for name in ("agent-sandbox", "sandbox.toml"):
        shutil.copy(SOURCE / name, target / name)
    return target / "agent-sandbox"


def run(home, *args, coder=False, **kwargs):
    env = {"HOME": str(home), "PATH": os.environ["PATH"], "AGENT_SANDBOX": "coder" if coder else ""}
    kwargs.setdefault("timeout", 5)
    return run_isolated([home / LOCAL / "agent-sandbox", *args], env=env | kwargs.pop("env", {}),
                        cwd=kwargs.pop("cwd", home), **kwargs)
