"""Run the private acceptance suite without forwarding its logs or the runner's credentials."""

import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from dotfiles import REPOSITORY, run_isolated

CLIENTS = ("codex", "claude")
VERSION = r"[0-9]+\.[0-9]+\.[0-9]+"
TOON = "github:Dicklesworthstone/toon_rust"
CASES = {
    "fork": "A full fork inherits every required law once and gets a child index.",
    "none": "A fresh child gets every required law once without parent history.",
    "compact": "Manual compaction repairs a missing part before the first request.",
    "auto": "Automatic compaction delivers a complete new assignment before the first request.",
    "schema": "Unreadable history triggers a visible warning and full delivery.",
    "custom": "A custom agent named fork gets a fresh assignment.",
    "late": "A late parent result triggers full delivery even with inherited history.",
    "trust": "Both Codex homes list every configured hook as enabled and trusted.",
    "startup": "Claude passes the coder startup message and plugin context to the model.",
}
OBSERVED = {
    "copies": "The child's first input had the wrong number of copies of a required law.",
    "parent": "The first parent request lacked an exact single copy of each required law.",
    "child": "The child index was missing.",
    "history": "The child received the wrong history mode.",
    "warning": "The native or model warning was missing.",
    "delivery": "The first request after compaction lacked a complete new delivery.",
    "missing": "The expected session state or request was absent.",
    "assertion": "The scenario assertion failed.",
    "protocol": "The native client closed or rejected the trial protocol.",
    "trust": "The trusted hook list did not match the declarations in the two Codex homes.",
    "startup": "Claude did not deliver both the startup message and plugin context.",
}


def scenarios(client):
    return CASES.keys() - ({"custom", "late", "startup"} if client == "codex" else {"trust"})


def checked_checkout(folder, sha):
    def git(*args):
        return run_isolated(["git", *args], cwd=folder, timeout=10, check=True).stdout.strip()

    if not re.fullmatch("[0-9a-f]{40}", sha) or git("rev-parse", "HEAD") != sha or git("status", "--porcelain"):
        raise RuntimeError("wrong revision or dirty checkout")


def tools(file):
    return tomllib.loads((REPOSITORY / "home/dot-config/mise" / file).read_text())["tools"]


def install(home, client):
    # Outside the project and its lockfile. A fresh HOME also excludes mise's remote version cache.
    env = {"PATH": os.environ["PATH"], "HOME": str(home)}

    def mise(*args):
        return run_isolated(["mise", *args], env=env, cwd=home, check=True, timeout=90).stdout.strip()

    version = mise("latest", client, "--minimum-release-age", "0d")
    if not re.fullmatch(VERSION, version):
        raise RuntimeError("no stable version")
    selected = {client: f"{client}@{version}", "toon": f"{TOON}@{tools('config.toml')[TOON]}"}
    mise("install", "--minimum-release-age", "0d", *selected.values())
    directory = home / "bin"
    directory.mkdir()
    for name, spec in selected.items():
        (directory / name).symlink_to(mise("which", name, "--tool", spec))
    for name in ("mise", "python3", "yq", "git"):
        binary = shutil.which(name)
        if not binary:
            raise FileNotFoundError(name)
        (directory / name).symlink_to(binary)
    if not all(os.access(file, os.X_OK) for file in directory.iterdir()):
        raise RuntimeError("missing executable")
    return version, f"{directory}:/usr/bin:/bin"


def isolated(args, path, budget):
    with tempfile.TemporaryDirectory() as folder:
        env = {"HOME": folder, "PATH": path, "TEST_BUDGET_SECONDS": str(budget)}
        if os.environ.get("GITHUB_ACTIONS"):
            args = ["sudo", "-n", "unshare", "--net", "--", "tests/harness-network.sh",
                    *(f"{key}={value}" for key, value in env.items()), *args]
            env = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin"}
        return run_isolated(args, env=env, cwd=REPOSITORY, timeout=budget)


def trial(ep, client, version, case, path, budget):
    if case == "trust":
        args = ["tests/test_coder_profiles.py", "CoderProfile.test_codex_trusts_the_hooks_of_its_configs"]
    elif case == "startup":
        args = ["tests/harness_claude.py", ep]
    else:
        args = [ep / "tests/t3_trial/native_delivery.py", client, case]
    result = isolated(["python3", "-B", *args], path, budget)
    if case not in ("trust", "startup"):
        if f"{client} {version} {case}" not in result.stdout.splitlines():
            return "setup"
        if result.returncode == 0:
            if case in ("compact", "auto"):
                return "ok" if "parts after compaction" in result.stdout else "incomplete"
            copies = 2 if case in ("late", "schema") else 1
            if not result.stdout.strip().endswith(f" {copies} copies"):
                return "incomplete"
    if result.returncode == 0:
        return "ok"
    # Only classify known contract failures. Never forward private messages, prompts or tracebacks.
    line = result.stderr.strip().rpartition("\n")[2]
    if case == "trust" and "AssertionError" in result.stderr:
        return "trust"
    if line.startswith("AssertionError"):
        if case == "startup":
            return "startup"
        for token, reason in (("hook provenance.", "copies"), ("Missing law", "parent"),
                              ("Missing child", "child"), ("history mode", "history"),
                              ("Missing EP warning", "warning"), ("after compaction", "delivery")):
            if token in line:
                return reason
        return "assertion"
    if line.startswith(("StopIteration", "ValueError: not enough values to unpack", "IndexError: list index")):
        return "missing"
    if line.startswith(("App Server ", "Codex closed", "Codex requested")):
        return "protocol"
    return "setup"


def check(ep, client, seed, budget):
    failures = []
    failed = False
    stage = "installation"
    try:
        with tempfile.TemporaryDirectory() as folder:
            version, path = install(Path(folder), client)
            stage = "installed version"
            result = isolated([client, "--version"], path, budget)
            if result.returncode or not re.fullmatch(rf"(?:codex-cli )?{re.escape(version)}(?: \(Claude Code\))?",
                                                     result.stdout.strip()):
                raise RuntimeError("installed version mismatch")
            pin = tools("config.linux.toml")[client]
            if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){0,2}", pin):
                raise RuntimeError("unknown version selector")
            inside = version == pin or version.startswith(pin + ".")
            print(client, version, "within" if inside else "OUTSIDE", "Linux selector", pin, flush=True)
            cases = sorted(scenarios(client))
            random.Random(seed).shuffle(cases)
            for case in cases:
                stage = case
                try:
                    status = trial(ep, client, version, case, path, budget)
                    if status in OBSERVED:
                        repeat = trial(ep, client, version, case, path, budget)
                        if repeat == status:
                            failures.append([client, version, case, status])
                        else:
                            status = "inconsistent"
                except subprocess.TimeoutExpired:
                    status = "timeout"
                print(client, version, case, status, flush=True)
                failed |= status != "ok"
    except (OSError, RuntimeError, subprocess.SubprocessError, UnicodeError) as error:
        detail = type(error).__name__
        if isinstance(error, subprocess.CalledProcessError):
            detail += f" {error.cmd[0]} {error.cmd[1]} exit {error.returncode}"
        elif isinstance(error, RuntimeError):
            detail = str(error)
        print(client, stage, "infrastructure failure", detail, file=sys.stderr)
        failed = True
    return failed, failures


def main():
    ep = REPOSITORY.parent / "principles"
    revisions = [(REPOSITORY, os.environ["GITHUB_SHA"]), (ep, os.environ["EP_REVISION"])]
    for folder, sha in revisions:
        checked_checkout(folder, sha)
    seed = int(os.environ.get("TEST_SEED") or random.SystemRandom().getrandbits(32))
    print("seed", seed, "dotfiles", revisions[0][1], "EP", revisions[1][1], flush=True)
    with ThreadPoolExecutor(max_workers=len(CLIENTS)) as pool:
        results = list(pool.map(lambda client: check(ep, client, seed, int(os.environ["TEST_BUDGET_SECONDS"])), CLIENTS))
    for folder, sha in revisions:
        checked_checkout(folder, sha)
    failures = [row for _, rows in results for row in rows]
    if failures:
        with open(os.environ["GITHUB_OUTPUT"], "a") as output:
            print("failures=" + json.dumps(failures), file=output)
    return int(any(failed for failed, _ in results))


if __name__ == "__main__":
    sys.exit(main())
