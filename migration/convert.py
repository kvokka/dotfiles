#!/usr/bin/env python3
"""Build the mise layout of the dotfiles from the chezmoi source: convert.py OUTPUT_DIRECTORY [CHECKOUT]

CHECKOUT is the one whose homedir/ is converted, by default the one this file lies in.

The overlay holds what a person wrote for mise; everything else is derived from homedir/, so the layout can be built
again after any change there. README.md beside this file describes the result.
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
OVERLAY = HERE / "overlay"

# homedir/.chezmoiignore as folders: a target below one of these paths goes to that platform alone.
LINUX = (
    ".agents/skills/epic", ".agents/skills/review-loop", ".cargo", ".claude", ".config/docker-compose/local-dev/cg-cmd", ".config/docker-compose/local-dev/disk-guard",
    ".config/docker-compose/local-dev/nono-denials", ".config/lesskey", ".config/mbx", ".config/nono", ".config/ru",
    ".config/t3-workflows",
    ".config/zshrc.d/260-t3.zsh", ".config/zshrc.d/950-cg-cmd.zsh", ".gemini", ".t3/zsh",
)
MACOS = (".config/gh/hosts.yml", ".docker/config.json", ".orbstack", "Library")
# Codex links to these from ~/.agents/skills on every platform.
SHARED = tuple(f".claude/skills/{name}" for name in ("grilling", "project-bootstrap"))
# What mise has no use for.
DROPPED = (".oh-my-zsh/custom/completions/_chezmoi",)
# Written by hand in the overlay.
CODEX = {".codex/config.toml": "codex", ".t3/codex-coder/config.toml": "codex-coder"}
OVERLAID = (
    ".config/lesskey", ".gemini/antigravity-cli/settings.json", ".t3/userdata/settings.json",
    ".t3/userdata/secrets/text-generator-Y3VzdG9t-YXBpS2V5.bin",
    ".t3/userdata/secrets/usage-limit-source-Y2xpcHJveHk.bin",
)

ATTRIBUTE = re.compile(r"(private|exact|executable|modify|symlink)_")
FNOX = r'{% set \1 = exec(command="fnox get \2 </dev/null 2>/dev/null || true") -%}'
# chezmoi's Go templates to mise's Tera, for the forms homedir/ uses. A form not listed here fails the build.
TERA = [(re.compile(pattern, re.S), text) for pattern, text in (
    (r'\{\{-? /\*(.*?)\*/ -?\}\}\n?', r""),
    (r'\{\{ template "(?:coder/)?([\w.-]+)" \. -\}\}\n?', r'{% include "parts/\1" %}'),
    (r'\{\{-? \$(\w+) := includeTemplate "fnox-get" "(\w+)" -\}\}', FNOX),
    (r'\{\{ if \$(\w+) \}\}\{\{ \$\1 \}\}\{\{ end \}\}', r"{{ \1 }}"),
    (r'\{\{ \$(\w+) := eq \.chezmoi\.os "linux" -\}\}', r'{% set \1 = os() == "linux" -%}'),
    (r'\{\{ \$(\w+) := ternary ("[^"]+") ("[^"]+") \$(\w+) -\}\}', r"{% set \1 = \2 if \4 else \3 -%}"),
    (r'\{\{ \$(\w+) := joinPath \.chezmoi\.homeDir "([^"]+)" -\}\}', r'{% set \1 = env.HOME ~ "/\2" -%}'),
    (r'\{\{(-?) if \$(\w+) (-?)\}\}', r"{%\1 if \2 \3%}"),
    (r'\{\{(-?) if eq \.chezmoi\.os "linux" (-?)\}\}', r'{%\1 if os() == "linux" \2%}'),
    (r'\{\{(-?) if eq \.chezmoi\.os "darwin" (-?)\}\}', r'{%\1 if os() == "macos" \2%}'),
    (r'\{\{(-?) if \.personal (-?)\}\}', r'{%\1 if vars.personal == "true" \2%}'),
    (r'\{\{(-?) if \.ephemeral (-?)\}\}', r'{%\1 if vars.personal != "true" \2%}'),
    (r'\{\{(-?) else if and \(\.headless\) \(or \(eq \.github_login "kvokka"\) \(\(eq \.github_login "kvokka-agent"\)\) \) (-?)\}\}',
     r'{%\1 elif vars.github_login in ["kvokka", "kvokka-agent"] \2%}'),
    (r'\{\{(-?) else (-?)\}\}', r"{%\1 else \2%}"),
    (r'\n\{\{(-?) range \.zshPlugins (-?)\}\}\n  \{\{ \. \}\}', "\0"),
    (r'\{\{(-?) end (-?)\}\}', r"{%\1 endif \2%}"),
    (r'\{\{ joinPath \.chezmoi\.homeDir "([^"]+)" \| toJson \}\}', r'"{{ env.HOME }}/\1"'),
    (r'\{\{ joinPath \.chezmoi\.homeDir "([^"]+)" \}\}', r"{{ env.HOME }}/\1"),
    (r'\{\{ \.my_cli_llm_proxy\.(\w+) \| quote \}\}', r'"{{ vars.proxy_\1 }}"'),
    (r'\{\{ \.chezmoi\.homeDir \}\}', r"{{ env.HOME }}"),
    (r'\{\{ \.chezmoi\.workingTree \}\}', r"{{ env.HOME }}/.dotfiles"),
    (r'\{\{ \.chezmoi\.username \}\}', r"{{ vars.username }}"),
    (r'\{\{ \.(name|email|github_login|owner_language) \}\}', r"{{ vars.\1 }}"),
    (r'\{\{ \.(owner_language) \| toJson \}\}', r"{{ vars.\1 | json_encode }}"),
    (r'\{\{ \$(\w+) \}\}', r"{{ \1 }}"),
)]


def below(target, paths):
    return any(target == path or target.startswith(path + "/") for path in paths)


def group_of(target):
    if below(target, SHARED):
        return "home"
    return "linux" if below(target, LINUX) else "macos" if below(target, MACOS) else "home"


def parse(name):
    attributes = set()
    while match := ATTRIBUTE.match(name):
        attributes.add(match[1])
        name = name[match.end():]
    return attributes, "." + name[4:] if name.startswith("dot_") else name


def tera(text, name, data=None):
    for pattern, replacement in TERA:
        text = pattern.sub(replacement, text)
    if "\0" in text:  # the list of zsh plugins becomes plain text
        plugins = re.findall(r'^  - "([\w-]+)"$', data.read_text(), re.M)
        text = re.sub("\0\n\\{%- endif %\\}", "\n" + "\n".join(f"  {plugin}" for plugin in plugins), text)
    left = re.search(r'\{\{-? *(?:[.$/]|if |end|range|with|template|include|joinPath|eq )[^\n]*|\0', text)
    if left:
        sys.exit(f"{name}: no translation for {left[0]!r}")
    return text


def codex(text, target):
    """The keys of a Codex config: its template up to the tables Codex writes, then the ones pinned there."""
    ours, tables = text.split("{{- /* The tables Codex writes", 1)
    head = ""
    if "$catalog" in ours:
        default = re.search(r'\$release := ("[^"]+")', ours)[1]
        path = re.search(r'\$catalog := joinPath \.chezmoi\.homeDir ("[^"]+")', ours)[1]
        head = (f'{{% set catalog = env.HOME ~ "/" ~ {path} -%}}\n'
                "{% if catalog is file %}{% set market = read_json(path=catalog) %}{% else %}{% set market = {\"plugins\": []} %}{% endif -%}\n"
                f'{{% set releases = [p.source.ref for p in market.plugins if p.name == "hyperframes"] -%}}\n'
                f"{{% set release = [...releases, {default}] | first -%}}\n")
        ours = re.sub(r"\{\{- \$release :=.*?\{\{- end \}\}\n", "\n", ours, flags=re.S)
        ours = ours.replace("{{ $release | quote }}", '"{{ release }}"')
    projects = re.findall(r'"([^"]+)"', re.search(r"range list (.*?) \}\}\{\{ \$_ := set \$projects", tables)[1])
    pinned = re.findall(r'"(\w+:\d+:\d+)" "(sha256:\w+)"', tables)
    pinned = pinned or [("pre_tool_use:0:0", re.search(r'"(sha256:\w+)"', tables)[1])]
    text = head + tera(ours, target).rstrip("\n") + "\n\n# Codex adds its own entries to these tables.\n"
    for project in projects:
        text += f'[projects."{{{{ env.HOME }}}}/{project}"]\ntrust_level = "trusted"\n\n'
    text += "# The hash is of the declaration of the hook above alone: change both together (`hooks/list` of the app-server).\n"
    return text + "\n".join(
        f'[hooks.state."{{{{ env.HOME }}}}/{target}:{event}"]\ntrusted_hash = "{digest}"\n' for event, digest in pinned)


def convert(out, checkout=HERE.parent):
    homedir = Path(checkout) / "homedir"
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} is not empty")
    shutil.copytree(OVERLAY, out, dirs_exist_ok=True)
    entries = {"home": [], "linux": [], "macos": []}
    listing = subprocess.run(["git", "-c", "safe.directory=*", "ls-files", "-z", "."], cwd=homedir, check=True, capture_output=True)
    for path in filter(None, listing.stdout.decode().split("\0")):
        source, parts = homedir / path, PurePosixPath(path).parts
        if parts[0] == ".chezmoitemplates":
            if parts[-1] != "fnox-get":
                (out / "parts").mkdir(exist_ok=True)
                (out / "parts" / parts[-1]).write_text(tera(source.read_text(), path))
            continue
        if parts[0].startswith(".chezmoi"):
            continue
        parsed = [parse(part) for part in parts]
        attributes = parsed[-1][0]
        target = "/".join(name for _, name in parsed)
        template = target.endswith(".tmpl")
        target = target.removesuffix(".tmpl")
        if target in CODEX:
            (out / "merge" / f"{CODEX[target]}.toml.tera").write_text(codex(source.read_text(), target))
            continue
        if below(target, DROPPED) or target in OVERLAID:
            continue
        if "modify" in attributes:
            sys.exit(f"{path}: a file merged by chezmoi needs an entry and a source in the overlay")
        group = group_of(target)
        file = out / group / "/".join("dot-" + n[1:] if n.startswith(".") else n for n in target.split("/"))
        file.parent.mkdir(parents=True, exist_ok=True)
        if "symlink" in attributes:
            file.symlink_to(source.read_text().strip())
            continue
        entry = ['mode = "template"'] if template else []
        if "private" in attributes:
            entry = entry or ['mode = "copy"']
            entry.append('permissions = "0600"')
        if template and "fnox-get" in source.read_text():
            entry.append("requires_tools = true")  # a new machine has no fnox before
        if entry:
            entries[group].append(f'"~/{target}" = {{ {", ".join(entry)} }}')
        if template:
            file = file.with_name(file.name + ".tera")
            file.write_text(tera(source.read_text(), path, homedir / ".chezmoidata.yaml"))
        else:
            shutil.copyfile(source, file)
        file.chmod(0o755 if "executable" in attributes else 0o644)
    miserc = out / "home/dot-config/mise/miserc.toml"
    miserc.write_text(miserc.read_text().replace("homedir/dot_config", "home/dot-config"))
    for group, name in (("home", "mise.toml"), ("linux", "mise.linux.toml"), ("macos", "mise.macos.toml")):
        with (out / name).open("a") as config:
            config.write("".join(line + "\n" for line in sorted(entries[group])))


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    convert(*map(Path, sys.argv[1:]))
