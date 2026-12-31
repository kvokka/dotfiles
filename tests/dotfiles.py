"""Deploy a copy of the dotfiles with the real mise into a home of a test."""

import os
import shutil
import signal
import subprocess
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]
# The values of a machine that is nobody's.
MACHINE = """[vars]
name = "sample"
email = "sample@example.invalid"
github_login = "sample"
proxy_host = "https://example.invalid"
proxy_url = "https://example.invalid/v1"
"""


def run_isolated(args, **kwargs):
    """Keep interactive shells, including those a launcher starts, off the Git client's controlling terminal."""
    stdin, timeout, check = kwargs.pop("input", None), kwargs.pop("timeout", None), kwargs.pop("check", False)
    kwargs.setdefault("stdin", None if stdin is None else subprocess.PIPE)
    process = subprocess.Popen(args, start_new_session=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               **kwargs)
    try:
        output, errors = process.communicate(stdin, timeout=timeout)
    except BaseException:
        kill(process)
        raise
    if check and process.returncode:
        raise subprocess.CalledProcessError(process.returncode, args, output, errors)
    return subprocess.CompletedProcess(args, process.returncode, output, errors)


def kill(process):
    """Stop a process started in a session of its own, with all it started there, and close its pipes."""
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.communicate()


class Dotfiles:
    def __init__(self, home):
        self.home, checkout = home, home / ".dotfiles"
        for folder in ("home", "linux", "macos", "merge"):
            shutil.copytree(REPOSITORY / folder, checkout / folder, symlinks=True)
        config = home / ".config/mise"
        shutil.copytree(checkout / "home/dot-config/mise", config)
        (config / "config.local.toml").write_text(MACHINE)
        # As in CI: without the daemons of the container.
        self.env = {"HOME": str(home), "PATH": os.environ["PATH"], "RUNNER_VERSION": "1"}

    def deploy(self, *targets):
        """Deploy these targets, or everything, and return the text of the first if it is a file."""
        paths = [str(self.home / target) for target in targets]
        subprocess.run(["mise", "dot", "apply", "--yes", *paths], cwd=self.home, env=self.env,
                       check=True, capture_output=True, text=True, timeout=20)
        return Path(paths[0]).read_text() if paths and Path(paths[0]).is_file() else None
