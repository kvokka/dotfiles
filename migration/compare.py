#!/usr/bin/env python3
"""Deploy the dotfiles with chezmoi and with mise into the same home and compare: an empty one and a used one.

Needs chezmoi and mise on PATH. The homes are temporary. fnox is a stand-in that answers with made-up keys. Linux
renders a container and macOS the owner's laptop. The exit status is 1 when the results differ beyond EXPECTED.
"""

import difflib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPOSITORY = HERE.parent
# What the tools and this script leave in a home beside the dotfiles.
IGNORED = (".dotfiles", ".cache", "Library/Caches", ".local/share/mise", ".local/state")
EXPECTED = {
    ".config/gh": "chezmoi creates the folder of a file it ignores",
    ".docker": "chezmoi creates the folder of a file it ignores",
    "Library": "chezmoi creates the folder of a file it ignores",
    "Library/Application Support": "chezmoi creates the folder of a file it ignores",
    ".oh-my-zsh/custom/completions": "completions of chezmoi",
    ".oh-my-zsh/custom/completions/_chezmoi": "completions of chezmoi",
    ".config/mise/conf.d": "oh-my-zsh as Git clones, in place of chezmoi's archives",
    ".config/mise/conf.d/oh-my-zsh.toml": "oh-my-zsh as Git clones, in place of chezmoi's archives",
    ".config/mise/conf.d/dock.toml": "the Dock, in place of a script of chezmoi",
    ".config/mise/conf.d/dotfiles-repos.toml": "oh-my-zsh as Git clones, in place of chezmoi's archives",
    ".config/mise/miserc.toml": "names the folder of the sources",
    ".local/bin/dotfiles-apply": "asks about each file, as chezmoi does",
}
# What applications wrote before into the used home: both tools must keep it.
APPLICATION_FILES = {
    ".codex/config.toml": '''model = "chosen-in-codex"
[projects."/work/app"]
trust_level = "trusted"
[hooks.state."plugin@market:hooks/hooks.json:stop:0:0"]
trusted_hash = "sha256:aa"
''',
    ".codex/.tmp/marketplaces/kvokka-harness-plugins/.claude-plugin/marketplace.json":
        '{"plugins": [{"name": "other"}, {"name": "hyperframes", "source": {"ref": "v9.9.9"}}]}',
    ".t3/codex-coder/config.toml": '[projects."/work/app"]\ntrust_level = "untrusted"\n',
    ".t3/userdata/settings.json": json.dumps({
        "projectOverrides": {"a": 1}, "providerInstances": {"mine": {"driver": "codex"}}, "idleCompaction": "on",
        "providerModelPreferences": {"codex": {"hiddenModels": ["hidden-in-t3"]},
                                     "claudeAgent": {"hiddenModels": ["claude-opus-5-6", "hidden-too"]}}}),
    ".gemini/antigravity-cli/settings.json": '{"model": "chosen-in-agy", "own": true}',
}


def run(home, tools, *command, **options):
    env = {"HOME": str(home), "PATH": f"{tools}:/usr/bin:/bin", "USER": "ubuntu", "LANG": "C.UTF-8",
           "RUNNER_VERSION": "1"}  # as in CI: no daemons of the container
    result = subprocess.run(command, env=env, cwd=home, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            timeout=300, **options)
    if result.returncode:
        sys.exit(f"{' '.join(map(str, command))} exited with {result.returncode}\n{result.stdout}")
    return result.stdout


def new_home(home, used):
    home.mkdir()
    for name, text in APPLICATION_FILES.items() if used else ():
        (home / name).parent.mkdir(parents=True, exist_ok=True)
        (home / name).write_text(text)
        (home / name).chmod(0o600 if name.endswith(".toml") else 0o644)
    (home / ".oh-my-zsh/custom/plugins/atuin").mkdir(parents=True)
    (home / ".oh-my-zsh/custom/completions").mkdir()


def snapshot(home):
    found = {}
    for path in home.rglob("*"):
        name = str(path.relative_to(home))
        if name in IGNORED or name.startswith(tuple(f"{i}/" for i in IGNORED)):
            continue
        mode = path.lstat().st_mode
        if path.is_symlink():
            found[name] = ("link", os.readlink(path))
        else:
            found[name] = (oct(stat.S_IMODE(mode)), None if path.is_dir() else path.read_bytes())
    return found


def as_t3_writes(item):
    """T3 adds `sensitive` to its settings itself. mise pins it too, and chezmoi takes it away at every apply."""
    return {key: value for key, value in item.items() if (key, value) != ("sensitive", False)}


def same(name, one, other):
    """Files that applications write too may differ in layout, never in what they say."""
    if one == other:
        return True
    if name in APPLICATION_FILES:
        load = tomllib.loads if name.endswith(".toml") else lambda text: json.loads(text, object_hook=as_t3_writes)
        return one[0] == other[0] and load(one[1].decode()) == load(other[1].decode())
    return False


def compare(used):
    personal = sys.platform == "darwin"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        root = Path(directory).resolve()
        home, tools, checkout = root / "home", root / "tools", root / "home/.dotfiles"
        tools.mkdir()
        for tool in ("chezmoi", "mise"):
            binary = shutil.which(tool)
            if not binary:
                sys.exit(f"{tool} is not on PATH")
            (tools / tool).symlink_to(binary)
        (tools / "fnox").write_text('#!/bin/sh\n[ "$1" = get ] && echo "made-up-$2"\n')
        (tools / "fnox").chmod(0o755)

        data = {"name": "kvokka", "email": "kvokka@yahoo.com", "github_login": "kvokka",
                "ephemeral": not personal, "headless": not personal, "personal": personal}
        (root / "chezmoi.json").write_text(json.dumps({"data": data, "umask": 0o022}))
        new_home(home, used)
        shutil.copytree(REPOSITORY / "homedir", checkout / "homedir", symlinks=True)
        shutil.copy(REPOSITORY / ".chezmoiroot", checkout)
        run(home, tools, "git", "init", "--quiet", checkout)
        run(home, tools, "chezmoi", "--source", checkout, "--config", root / "chezmoi.json", "apply", "--force",
            "--exclude=externals,scripts")
        before = snapshot(home)
        shutil.rmtree(home)

        new_home(home, used)
        subprocess.run([sys.executable, HERE / "convert.py", checkout], check=True)
        (checkout / "mise.local.toml").write_text(f'[vars]\npersonal = "{str(personal).lower()}"\n')
        for config in checkout.glob("mise*.toml"):
            run(home, tools, "mise", "trust", "--quiet", config)
        run(home, tools, "mise", "-C", checkout, "dot", "apply", "--yes", home / ".config/mise")
        run(home, tools, "mise", "-C", checkout, "dot", "apply", "--yes")
        after = snapshot(home)
        again = run(home, tools, "mise", "-C", checkout, "dot", "diff")

    unexpected = 0
    for name in sorted(before.keys() | after.keys()):
        one, other = before.get(name), after.get(name)
        if one and other and same(name, one, other):
            continue
        what = "only chezmoi" if not other else "only mise" if not one else "differs"
        if name in EXPECTED:
            print(f"expected: {what}: {name} ({EXPECTED[name]})")
            continue
        unexpected += 1
        print(f"UNEXPECTED: {what}: {name}")
        if one and other and one[0] != other[0]:
            print(f"  {one[0]} with chezmoi, {other[0]} with mise")
        if one and other and isinstance(one[1], bytes) and isinstance(other[1], bytes) and one[1] != other[1]:
            lines = [text.decode(errors="replace").splitlines() for text in (one[1], other[1])]
            print("\n".join(list(difflib.unified_diff(*lines, "chezmoi", "mise", lineterm=""))[:40]))
    if "differs" in again:
        unexpected += 1
        print(f"UNEXPECTED: mise would change its own result again\n{again}")
    print(f"{'used' if used else 'empty'} home: {len(before)} paths with chezmoi, {len(after)} with mise, {unexpected} unexpected")
    return unexpected


if __name__ == "__main__":
    sys.exit(1 if compare(used=False) + compare(used=True) else 0)
