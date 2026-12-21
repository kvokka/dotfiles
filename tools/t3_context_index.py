"""Source discovery and validation for the T3 navigation CLI."""

import json
import os
import re
import subprocess
import tomllib
from collections import defaultdict
from pathlib import Path

WORKFLOWS = Path("homedir/dot_t3/workflows")
BOOTSTRAP = Path("homedir/dot_claude/skills/project-bootstrap")
TEMPLATES = Path("homedir/.chezmoitemplates")
READING = Path("engineering/reading.toml")
SCOPE = (
    "--",
    READING,
    WORKFLOWS,
    BOOTSTRAP,
    WORKFLOWS.parent / "README.md",
    WORKFLOWS.parent / "claude-coder",
    WORKFLOWS.parent / "codex-coder",
    TEMPLATES / "coder",
    Path("homedir/dot_agents/skills/docs-writing"),
    Path("homedir/dot_claude/skills/docs-writing"),
)
RULE = """id: modules
language: JavaScript
severity: hint
rule:
  any:
    - kind: string
      inside:
        field: source
        any:
          - kind: import_statement
          - kind: export_statement
    - kind: string
      inside:
        kind: arguments
        inside:
          pattern: import($SOURCE)
    - kind: export_statement
"""


def run(*cmd):
    try:
        return subprocess.check_output(cmd, text=True).rstrip()
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from error


def versions(root):
    path = root / "lib/versions.mjs"
    if path.is_file():
        for line in path.read_text().splitlines():
            if line.startswith("export const versions = "):
                return line.removeprefix("export const versions = ")
    return ""


def modules(paths):
    # Read syntax without executing a workflow or loading an installed module.
    imports, exports = defaultdict(dict), defaultdict(dict)
    matches = run(
        "ast-grep", "scan", "--inline-rules", RULE, "--json=stream", WORKFLOWS
    )
    for row in matches.splitlines():
        match = json.loads(row)
        path = Path(match["file"]).relative_to(WORKFLOWS)
        line = match["range"]["start"]["line"] + 1
        text = match["text"]
        if text.startswith("export"):
            name = re.match(
                r"export\s+(?:async\s+)?(?:const|function|class)\s+([$\w]+)", text
            )
            if name:
                exports[path][name[1]] = line
        elif text[1:].startswith(("./", "../")):
            target = Path(os.path.normpath(path.parent / text[1:-1]))
            imports[path][target] = min(line, imports[path].get(target, line))
    for path, source in paths.items():
        if path.suffix == ".tmpl":
            for n, line in enumerate(source.read_text().splitlines(), 1):
                for target in re.findall(r'{{-?\s*template\s+"(coder/[^"]+)"', line):
                    imports[path].setdefault(TEMPLATES / target, n)
    return imports, exports


def review_links(evidence, key=None, *, check=False):
    record = WORKFLOWS / "reviews.md"
    if not record.is_file():
        print("Missing review record:", record)
        return
    for n, line in enumerate(record.read_text().splitlines(), 1):
        row = re.match(r"\| ([^|]+) \| \[([^\]]+)\]", line)
        links = {
            short(Path(os.path.normpath(WORKFLOWS / target)))
            for link in re.findall(r"\]\(([^)]+)\)", line)
            if (target := link.split("#")[0]) and "://" not in target
        }
        if check:
            if (
                line.startswith("|")
                and not re.match(r"\|\s*((Outcome|Decision)\s*\||:?-+)", line)
                and not row
            ):
                raise SystemExit(f"{record}:{n} cannot index this decision")
            for target in sorted(links - evidence.keys()):
                raise SystemExit(f"{record}:{n} unindexed evidence {target}")
        elif row and ((key and key in line.casefold()) or links.intersection(evidence)):
            print(f"reviews.md:{n} [{row[1]}] {row[2]}")


def short(path):
    return path.relative_to(WORKFLOWS) if path.is_relative_to(WORKFLOWS) else path


def inventory():
    raw = run(
        "git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", *SCOPE
    )
    return {short(p): p for p in map(Path, raw.split("\0")[:-1]) if p.is_file()}


def check_map(paths, imports):
    """Compare the index with the checkout and Node's parser without evaluating modules."""
    if not any(
        Path(rule["read"]) == WORKFLOWS / "reviews.md"
        and set(map(Path, rule["edit"])) == {WORKFLOWS, BOOTSTRAP}
        and rule.get("sourceExtensions", False) is False
        for rule in tomllib.loads(READING.read_text())["rules"]
    ):
        raise SystemExit(f"{READING} and the navigation roots disagree")
    for root in SCOPE[1:]:
        if not any(p.is_relative_to(root) for p in paths.values()):
            raise SystemExit(f"{root} missing from the map")
    for required in (BOOTSTRAP / "SKILL.md", Path("reviews.md")):
        if required not in paths:
            raise SystemExit(f"{required} missing from the map")
    review_links(paths, check=True)

    sources = []
    entries = set()
    for path in sorted(paths):
        if path.parts[0] == "homedir":
            continue
        if path.suffix in (".ts", ".mts", ".cjs"):
            raise SystemExit(f"{path} needs a parser in tools/t3_context_index.py")
        if path.suffix not in (".js", ".mjs"):
            continue
        if kind(path) == "Tests" and not (
            path.parent == Path("lib") and path.name.endswith(".test.mjs")
        ):
            raise SystemExit(f"{path} is outside the CI test glob")
        if len(path.parts) == 1:
            entries.add(path.stem)
        sources.append(path)
    declared = set(re.findall(r'([\w-]+)"?\s*:\s*\d+', versions(WORKFLOWS)))
    if not entries or entries != declared:
        raise SystemExit(
            f"lib/versions.mjs and workflow entry points disagree: {sorted(entries ^ declared)}"
        )

    # Node supplies an independent list of static imports and re-exports.
    requests = run(
        "node",
        "--experimental-vm-modules",
        "-e",
        """
        const {readFileSync} = require("node:fs");
        const {SourceTextModule} = require("node:vm");
        for (const file of process.argv.slice(1)) {
          const mod = new SourceTextModule(readFileSync(file, "utf8"), {identifier: file});
          console.log(JSON.stringify(mod.moduleRequests.map(req => req.specifier)));
        }
    """,
        *(paths[p] for p in sources),
    )
    for path, row in zip(sources, requests.splitlines(), strict=True):
        for spec in json.loads(row):
            if (
                spec.startswith(("./", "../"))
                and Path(os.path.normpath(path.parent / spec)) not in imports[path]
            ):
                raise SystemExit(f"{path} missing import in map: {spec}")
    for path, targets in imports.items():
        for target, line in targets.items():
            if target not in paths:
                raise SystemExit(f"{path}:{line} unindexed import {target}")


def kind(path):
    if path.parts[0] == "homedir":
        return "Bootstrap and profiles"
    if ".test." in path.name:
        return "Tests"
    if path.suffix in (".mjs", ".js"):
        return "Code"
    if path.suffix == ".md":
        return "Docs and prompts"
    return "Scripts and configuration"
