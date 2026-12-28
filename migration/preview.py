#!/usr/bin/env python3
"""Report what the move from chezmoi to mise would change on this machine. Changes nothing.

Needs chezmoi and mise on PATH and the dotfiles in ~/.dotfiles. Both tools read copies of their state in a temporary
folder. Values that look like secrets are masked, still read the report before you pass it on. Exit status: 0 the
report is complete, 1 it is not.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from importlib.machinery import SourceFileLoader
from pathlib import Path

import compare
import convert

HERE = Path(__file__).resolve().parent
HOME = Path.home()
CHECKOUT = HOME / ".dotfiles"
APPLY = SourceFileLoader("dotfiles_apply", str(HERE / "overlay/home/dot-local/bin/dotfiles-apply"))
MASKS = (
    # what stands behind a telling name
    (re.compile(r'''(?i)((?:token|secret|passw(?:or)?d|api_?key|private_?key|credential|auth)\w*["']?\s*[:=]\s*["']?)[^\s"',}]{6,}'''), r"\1<masked>"),
    # what tells itself: tokens of GitHub, Slack, AWS, Google and the model providers, JSON web tokens
    (re.compile(r"\b(?:gh[a-z]_|github_pat_|sk-|xox[a-z]-|AKIA|AIza|ya29\.|eyJ|AGE-SECRET-KEY-)[\w.\-]{8,}"), "<masked>"),
    (re.compile(r"(://[^/\s:@]+:)[^@\s]+@"), r"\1<masked>@"),
)


def mask(text):
    for pattern, replacement in MASKS:
        text = pattern.sub(replacement, text)
    return text


def hide(line):
    """The name in a line and whether it has a value."""
    match = re.match(r"""([+-])(\s*["']?[\w.-]{1,60}["']?\s*[:=])?\s*(.*)""", line)
    sign, name, value = match.groups()
    return f"{sign}{name or ''} {'<empty>' if not value.strip(' ,;\"' + chr(39)) else '<a value>'}"


def load(loader):
    from importlib.util import module_from_spec, spec_from_loader
    sys.dont_write_bytecode = True
    module = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


class Report:
    def __init__(self):
        self.incomplete = False

    def title(self, text):
        print(f"\n## {text}\n")

    def items(self, items, none="Nothing."):
        for item in items:
            print(f"- {mask(item)}")
        if not items:
            print(none)

    def diff(self, change, secret):
        print(f"### {change.target}\n")
        if change.target.startswith(secret):
            print("Holds a secret. The lines that differ, without their values:\n")
            print("\n".join(["```diff", *(hide(line) for line in change.lines if line[:1] in "+-"), "```", ""]))
            return
        gone, come = (sorted(line[1:] for line in change.lines if line[:1] == sign and line[1:].strip()) for sign in "-+")
        if gone and gone == come:
            print("The same lines in another order.\n")
            return
        lines = [mask(line) for line in change.lines]
        print("\n".join(["```diff", *lines[:60], *([f"... {len(lines) - 60} more lines"] if len(lines) > 60 else []), "```", ""]))


class Machine:
    """Both tools on this machine, with everything they would write moved into a temporary folder."""

    def __init__(self, folder):
        self.folder, self.layout, self.errors = folder, folder / "layout", []
        # The tools stay where they are: a template that calls fnox finds it there and nowhere else.
        self.env = os.environ | {f"MISE_{kind}_DIR": str(folder / kind.lower()) for kind in ("STATE", "CACHE")}
        self.env |= {"MISE_TRUSTED_CONFIG_PATHS": str(self.layout), "NO_COLOR": "1", "MISE_YES": "0"}
        self.env.pop("MISE_ENV", None)  # of the shell; miserc.toml of the new config sets it
        self.state = folder / "chezmoistate.boltdb"
        live = HOME / ".config/chezmoi/chezmoistate.boltdb"
        if live.exists():
            shutil.copy(live, self.state)

    def run(self, *command, env=None):
        try:
            result = subprocess.run(command, env=env or self.env, cwd=HOME, stdin=subprocess.DEVNULL,
                                    capture_output=True, text=True, timeout=120)
        except subprocess.TimeoutExpired:
            self.errors.append(f"`{' '.join(command[:1] + command[3:])}` took longer than two minutes")
            return ""
        if result.returncode:
            self.errors.append(f"`{' '.join(command[:1] + command[3:])}` failed: {result.stderr.strip()[-1500:]}")
        return result.stdout

    def mise(self, *arguments):
        return self.run("mise", "-C", str(self.layout), *arguments)

    def plan(self, *skip):
        # It would write wrappers of commands beside the tools.
        return self.run("mise", "-C", str(self.layout), "bootstrap", "--dry-run", "--skip", ",".join(skip),
                        env=self.env | {"MISE_DATA_DIR": str(self.folder / "data")})

    def chezmoi(self, *arguments):
        return self.run("chezmoi", "--persistent-state", str(self.state), "--cache", str(self.folder / "chezmoi"),
                        *arguments)

    def use_new_config(self):
        """mise reads ~/.config/mise as the move would leave it."""
        home = self.folder / "home"
        home.mkdir()
        # The tools of the real home are out of reach there, and no template of this folder needs one.
        self.run("mise", "-C", str(self.layout), "dot", "apply", "--yes", str(home / ".config/mise"),
                 env=self.env | {"HOME": str(home), "MISE_CONFIG_DIR": str(home / ".config/mise")})
        for config in (home / ".config/mise").rglob("*.toml"):
            config.write_text(config.read_text().replace(str(home), str(HOME)))
        self.env |= {"MISE_CONFIG_DIR": str(home / ".config/mise")}
        self.env["MISE_TRUSTED_CONFIG_PATHS"] += f":{home}"


def keys(machine):
    """Whether a template reads each key of fnox. One it cannot read renders as if fnox had none."""
    names = sorted({name for file in machine.layout.rglob("*.tera") for name in re.findall(r"fnox get (\w+)", file.read_text())})
    target = machine.folder / "keys"
    (machine.layout / "keys.tera").write_text("".join(
        f'{name} {{{{ exec(command="fnox get {name} </dev/null 2>/dev/null || true") | length }}}}\n' for name in names))
    (machine.layout / "mise.local.toml").write_text(f'[dotfiles]\n"{target}" = {{ source = "keys.tera", mode = "template" }}\n')
    found = dict(re.findall(r"^\+(\w+) (\d+)$", machine.mise("dot", "diff", str(target)), re.M))
    return [f"{name}: {'read' if int(found.get(name, 0)) else 'NOT READ, what needs it goes without'}" for name in names]


def said(value, path=""):
    """What a JSON or TOML file says, one entry per value."""
    if isinstance(value, dict):
        return {k: v for name, item in value.items() for k, v in said(item, f"{path}{name} / ").items()}
    return {path.removesuffix(" / "): json.dumps(value, ensure_ascii=False, sort_keys=True)}


def in_content(name, text):
    """What chezmoi would change in a file it shares with an application, apart from the order."""
    parse = tomllib.loads if name.endswith(".toml") else json.loads
    old, new = said(parse(Path(HOME, name[2:]).read_text())), said(parse(text))
    return [f"{sign}{key} = {value}" for key in sorted(old.keys() | new.keys()) if old.get(key) != new.get(key)
            for sign, value in (("-", old.get(key)), ("+", new.get(key))) if value is not None]


def blockers(machine):
    found = []
    shell = HOME / ".oh-my-zsh"
    if shell.is_dir() and not (shell / ".git").exists():
        found.append("~/.oh-my-zsh is not a Git clone: it has to be moved away before the first bootstrap")
        custom = shell / "custom"
        ours = {"plugins/" + name for name in ("atuin", "claude-code", "zsh-autosuggestions", "zsh-syntax-highlighting", "example")}
        kept = [p for p in (*custom.glob("*.zsh"), *custom.glob("plugins/*"), *custom.glob("themes/*"), *custom.glob("completions/*"))
                if str(p.relative_to(custom)) not in ours and p.name not in ("example.zsh", "example.zsh-theme", "_chezmoi")]
        found += [f"~/{p.relative_to(HOME)} is in no source: it would go with the old folder" for p in sorted(kept)]
    dock = machine.layout / "macos/dot-config/mise/conf.d/dock.toml"
    if sys.platform == "darwin" and dock.exists():
        for app in tomllib.loads(dock.read_text())["bootstrap"]["settings"]["macos"]["dock"]["apps"]:
            if not Path(app).exists():
                found.append(f"{app} is in the list of the Dock and not installed: the bootstrap would stop")
    return found


def data_differences(machine):
    theirs = json.loads(machine.chezmoi("data", "--format", "json") or "{}")
    ours = json.loads(machine.mise("vars", "--json") or "{}")
    if not theirs or not ours:
        return []
    pairs = {key: str(theirs.get(key)) for key in ("name", "email", "github_login", "owner_language")}
    pairs["personal"] = str(theirs.get("personal")).lower()
    proxy = theirs.get("my_cli_llm_proxy", {})
    pairs |= {"proxy_host": proxy.get("host"), "proxy_url": proxy.get("url")}
    return [f"{key}: {value} with chezmoi, {ours.get(key)} with mise" for key, value in pairs.items() if value != ours.get(key)]


def main():
    report, apply = Report(), load(APPLY)
    for tool in ("mise", "chezmoi"):
        if not shutil.which(tool):
            sys.exit(f"{tool} is not on PATH")
    if not (CHECKOUT / "homedir").is_dir():
        sys.exit(f"{CHECKOUT} holds no homedir/")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        machine = Machine(Path(directory).resolve())
        needed = tomllib.loads((HERE / "overlay/mise.toml").read_text())["min_version"]
        version = machine.run("mise", "--version", env=machine.env | {"MISE_CONFIG_DIR": directory}).split()[0]
        if [int(n) for n in version.split(".")] < [int(n) for n in needed.split(".")]:
            sys.exit(f"mise {version} is too old for the preview: run `mise self-update {needed}` first")
        head = subprocess.run(["git", "-C", CHECKOUT, "log", "-1", "--format=%h %s"], capture_output=True, text=True).stdout.strip()
        convert.convert(machine.layout, CHECKOUT)
        machine.use_new_config()

        print("# What the move to mise would change here")
        report.title("Machine")
        report.items([f"{sys.platform}, mise {version}, {machine.chezmoi('--version').split(',')[0]}", f"~/.dotfiles at {head}"])

        # Two letters and a path: what changed since chezmoi last wrote the file, and what it would do now.
        status = {line[3:]: line[:2] for line in machine.chezmoi("status", "--exclude=externals,scripts").splitlines()}
        today = {f"~/{name}" for name, letters in status.items() if letters[1] != " "}
        edited = {f"~/{name}" for name, letters in status.items() if letters[0] == "M"}
        changes = apply.parse(machine.mise("dot", "diff"))
        apply.add_modes(changes, machine.layout)
        stops = blockers(machine)
        # mise ends its plan at these, and the report names them already.
        left_out = [part for part, sign in (("repos", "Git clone"), ("macos-defaults", "list of the Dock"))
                    if any(sign in stop for stop in stops)]
        plan = machine.plan("tools", *left_out)
        expected = {f"~/{name}": why for name, why in compare.EXPECTED.items()}
        expected["~/.cache/terraform/plugin-cache/.keep"] = "made by mise today too"

        report.title("Stops the move until it is dealt with")
        stops += [f"{c.target}: {' '.join(line for line in c.lines if '--force' in line or 'type differs' in line)}" for c in changes if c.force]
        report.items(stops)
        report.title("The machine is described differently")
        report.items(data_differences(machine))

        report.title("Keys of fnox in the templates of mise")
        report.items(keys(machine))

        mine = [c for c in changes if c.target in edited]
        report.title("Changed since chezmoi wrote them, by hand or by an application: the first apply would overwrite this")
        for change in mine:
            report.diff(change, apply.SECRET)
        if not mine:
            print("Nothing.")
        moved = [c for c in changes if c.target not in today | edited and c.target not in expected]
        report.title("Changed by the move alone, and not on purpose")
        for change in moved:
            report.diff(change, apply.SECRET)
        if not moved:
            print("Nothing.")
        report.title("Changed by chezmoi and not by mise")
        found = {c.target for c in changes}
        # A folder has no content: chezmoi reports its permissions, which a hook of mise sets.
        missed = sorted(name for name in today - found - expected.keys() if not Path(apply.path(name)).is_dir()
                        and not any(target.startswith(name + "/") for target in found))
        for name in missed:
            change = apply.Change(name)
            if name[2:] in compare.APPLICATION_FILES:
                change.lines = in_content(name, machine.chezmoi("cat", apply.path(name)))
                if change.lines:
                    report.diff(change, apply.SECRET)
                else:
                    print(f"### {name}\n\nOnly the order.\n")
                continue
            text = machine.chezmoi("diff", "--no-pager", "--color=false", "--use-builtin-diff", apply.path(name))
            change.lines = [line for line in text.splitlines() if not re.match(r"diff --git |index |--- |\+\+\+ ", line)]
            report.diff(change, apply.SECRET)
        if not missed:
            print("Nothing.")
        report.title("Changed by both, as `chezmoi apply` would today")
        report.items(sorted(c.target for c in changes if c.target in today - edited))
        report.title("Changed on purpose")
        report.items(sorted(f"{c.target}: {expected[c.target]}" for c in changes if c.target in expected))

        report.title("What a bootstrap would do besides the files")
        if left_out:
            print(f"Without {' and '.join(left_out)}, which something above stops.\n")
        noise = re.compile(r"(render|edit|cp|cp -r|chmod|write inline content to) |mise bootstrap: (dotfile|tools skipped)|\s*$")
        print("\n".join(["```text", *(mask(line) for line in plan.splitlines() if not noise.match(line)), "```"]))
        if machine.errors:
            report.title("The report is incomplete")
            report.items([error.replace(directory, "<temporary>") for error in machine.errors])
    return 1 if machine.errors else 0


if __name__ == "__main__":
    sys.exit(main())
