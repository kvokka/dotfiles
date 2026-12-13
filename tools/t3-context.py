"""Read-only navigation for this project's T3 workflows. Run from the repository root.

Paths are relative to homedir/dot_t3/workflows unless they start with homedir/.
Use a path or a unique filename. With ast-grep the graph follows relative JS imports, re-exports
and literal import() calls in the current checkout. Computed paths and runtime
calls between workflows need separate inspection. Add --all for unabridged lists.
"""

import argparse
import json
import os
import re
import subprocess
from collections import defaultdict
from pathlib import Path

WORKFLOWS = Path("homedir/dot_t3/workflows")
BOOTSTRAP = Path("homedir/dot_claude/skills/project-bootstrap")
SCOPE = (
    "--",
    WORKFLOWS,
    BOOTSTRAP,
    WORKFLOWS.parent / "claude-coder",
    WORKFLOWS.parent / "codex-coder",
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


def files(root):
    return {p.relative_to(root): p for p in root.rglob("*") if p.is_file()}


def report(label, items, limit=6):
    values = list(items)
    if not values:
        return
    if args.all:
        limit = len(values)
    more = f" … (+{len(values) - limit})" if len(values) > limit else ""
    print(f"{label} ({len(values)})  {', '.join(map(str, values[:limit]))}{more}")


def disk(source, installed):
    print(f"{source} ↔ {installed}")
    if not installed.is_dir():
        print("  Installed directory missing")
        return
    a, b = files(source), files(installed)
    changed = sorted(
        k for k in a.keys() & b.keys() if a[k].read_bytes() != b[k].read_bytes()
    )
    if not changed and a.keys() == b.keys():
        print("  Identical on disk")
    report("  Different", changed)
    report("  Source only", sorted(a.keys() - b.keys()))
    report("  Installed only", sorted(b.keys() - a.keys()))


def environment():
    home = Path(os.environ.get("T3CODE_HOME", Path.home() / ".t3"))
    installed = Path(os.environ.get("T3CODE_WORKFLOWS", home / "workflows"))
    print(
        run("t3", "--version"),
        "  mise",
        Path(run("mise", "which", "t3")).resolve(),
        "  Node",
        run("node", "--version"),
    )
    print("Files on disk only. The running server may have other definitions.")
    disk(WORKFLOWS, installed)
    disk(BOOTSTRAP, Path.home() / ".claude/skills/project-bootstrap")
    for label, root in [("Source", WORKFLOWS), ("Installed", installed)]:
        versions = root / "lib/versions.mjs"
        if versions.is_file():
            for line in versions.read_text().splitlines():
                if line.startswith("export const versions"):
                    print(label, line.removeprefix("export const versions = "))
    report("Entry points", sorted(p.name for p in WORKFLOWS.glob("*.mjs")))
    print(
        "Checks  .github/workflows/t3-workflows.yaml  |  node --test homedir/dot_t3/workflows/lib/*.test.mjs"
    )


def modules():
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
    return imports, exports


def review_links(evidence, key=None):
    record = WORKFLOWS / "reviews.md"
    if not record.is_file():
        print("Missing review record:", record)
        return
    for n, line in enumerate(record.read_text().splitlines(), 1):
        row = re.match(r"\| ([^|]+) \| \[([^\]]+)\]", line)
        if row and (
            (key and key in line.casefold()) or any(f"]({p})" in line for p in evidence)
        ):
            print(f"reviews.md:{n} [{row[1]}] {row[2]}")


def short(path):
    return path.relative_to(WORKFLOWS) if path.is_relative_to(WORKFLOWS) else path


def inventory():
    raw = run(
        "git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", *SCOPE
    )
    return {short(p): p for p in map(Path, raw.split("\0")[:-1]) if p.is_file()}


def select(name, paths):
    path = short(Path(name))
    if path in paths:
        return path
    matches = sorted(p for p in paths if p.name == name)
    if len(matches) == 1:
        return matches[0]
    if matches:
        raise SystemExit(
            f"Ambiguous file {name!r}. Use one of {', '.join(map(str, matches))}"
        )
    raise SystemExit(f"No matching file {name!r}. See --map.")


def changes(base):
    raw = run("git", "diff", "--no-renames", "--name-status", "-z", base, *SCOPE)
    tokens = iter(raw.split("\0")[:-1])
    delta = {
        short(Path(path)): status for status, path in zip(tokens, tokens, strict=True)
    }
    for path in run(
        "git", "ls-files", "--others", "--exclude-standard", "-z", *SCOPE
    ).split("\0")[:-1]:
        delta[short(Path(path))] = "?"
    print(f"Changes since {base[:10]} to working tree")
    if not delta:
        print("No changes in scope.")
    for status in sorted(set(delta.values())):
        print(status, ", ".join(str(p) for p in sorted(delta) if delta[p] == status))
    return set(delta)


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


def overview(paths, imports):
    groups = defaultdict(list)
    for path in sorted(paths):
        category = kind(path)
        if path.parent == Path(".") and category == "Code":
            if imports[path]:
                report(f"{path} imports", sorted(imports[path]))
            else:
                print(f"{path} (no local imports)")
        else:
            groups[path.parent, category].append(path.name)
    for (folder, category), names in sorted(groups.items()):
        limit = len(names) if category == "Code" else 6
        report(f"{folder} {category}", names, limit)


def impact(selected, imports, recursive):
    # Walk backwards one hop at a time. Keep one shortest path per importer even in cycles.
    seen = set(selected)
    frontier = selected
    depth = 0
    while frontier:
        depth += 1
        callers, tests = [], []
        following = set()
        for path in sorted(imports.keys() - seen):
            deps = imports[path]
            targets = deps.keys() & frontier
            if not targets:
                continue
            target = min(targets, key=lambda p: (deps[p], p))
            ref = f"{path}:{deps[target]}"
            if recursive and len(frontier) > 1:
                ref += f" → {target}"
            (tests if kind(path) == "Tests" else callers).append(ref)
            following.add(path)
        label = f"Hop {depth} " if recursive else ""
        report(label + "Consumers", callers)
        report(label + "Test imports", tests)
        seen.update(following)
        if not recursive:
            break
        frontier = following
    if seen == selected:
        print("No literal importers found.")
    return seen


def describe(selected, imports, exports, paths):
    dependencies = set()
    for path in sorted(selected):
        print(path)
        dependencies.update(imports[path])
        report(
            "Exports",
            (
                f"{name}:{line}"
                for name, line in sorted(
                    exports[path].items(), key=lambda pair: pair[1]
                )
            ),
            12,
        )
        if path.suffix == ".md":
            headings = (
                f"{n} {line.lstrip('# ')}"
                for n, line in enumerate(paths[path].read_text().splitlines(), 1)
                if line.startswith(("# ", "## "))
            )
            report("Headings", headings)
    report("Imports", sorted(dependencies - selected), 10)
    return impact(selected, imports, False)


def references(paths, query):
    hits = {}
    for path, file in sorted(paths.items()):
        if file.suffix not in (
            ".md",
            ".mjs",
            ".js",
            ".py",
            ".yaml",
            ".toml",
            ".tmpl",
            ".json",
        ):
            continue
        lines = [
            str(n)
            for n, line in enumerate(file.read_text().splitlines(), 1)
            if query in line.casefold()
        ]
        if lines:
            shown = lines if args.all else lines[:3]
            hits[path] = f"{path}:{','.join(shown)}" + (
                "…" if len(shown) < len(lines) else ""
            )
    return hits


def focus(term, imports, exports, paths):
    key = term.casefold()
    hits = references(paths, key)
    selected = {
        p
        for p in paths
        if p.suffix in (".mjs", ".js")
        and key in (p.name.casefold(), p.stem.casefold(), str(p).casefold())
    }
    if not selected:
        selected = {
            p for p in exports if any(key == name.casefold() for name in exports[p])
        }
    groups = defaultdict(list)
    for p in hits:
        groups[kind(p)].append(p)
    if not selected and len(groups["Code"]) == 1:
        selected = set(groups["Code"])
    evidence = set(groups["Tests"])
    if selected:
        evidence.update(describe(selected, imports, exports, paths))
    else:
        report(
            "Matching exports",
            (
                f"{p}:{n} {name}"
                for p in sorted(exports)
                for name, n in sorted(exports[p].items())
                if key in name.casefold()
            ),
        )
    print(f"Literal matches for {term!r}")
    for category, matches in sorted(groups.items()):
        report(category, (hits[p] for p in matches))
    review_links(evidence, key)
    if not (selected or hits):
        raise SystemExit("No matching module, export or text. Try a shorter term.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("term", nargs="?", help="module, export or literal text")
    mode.add_argument(
        "--map",
        action="store_true",
        help="list entry points, modules, tests and documents",
    )
    mode.add_argument(
        "--files",
        nargs="+",
        metavar="FILE",
        help="combine exports, dependencies and direct consumers",
    )
    mode.add_argument(
        "--impact", metavar="FILE", help="trace consumers and tests by import distance"
    )
    mode.add_argument(
        "--since",
        metavar="REF",
        help="compare a commit to the working tree and trace consumers",
    )
    parser.add_argument(
        "--env",
        action="store_true",
        help="include CLI versions and installed file differences",
    )
    parser.add_argument("--all", action="store_true", help="show every match and path")
    args = parser.parse_args()
    if not WORKFLOWS.is_dir() or not BOOTSTRAP.is_dir():
        parser.error(
            "Run from the repository root with workflows and project-bootstrap checked out."
        )
    print("HEAD", run("git", "rev-parse", "--short", "HEAD"))
    navigation = args.term or args.map or args.files or args.impact or args.since
    if args.env or not navigation:
        environment()
    if not navigation:
        report(
            "Working tree",
            run(
                "git", "--no-optional-locks", "status", "--short", "-uall", *SCOPE
            ).splitlines(),
        )
    else:
        print(f"Paths relative to {WORKFLOWS} except homedir/.")
        paths = inventory()
        imports, exports = modules()
        if args.map:
            overview(paths, imports)
        elif args.term:
            focus(args.term, imports, exports, paths)
        elif args.files:
            selected = {select(name, paths) for name in args.files}
            review_links(describe(selected, imports, exports, paths))
        else:
            if args.since:
                base = run(
                    "git",
                    "rev-parse",
                    "--verify",
                    "--end-of-options",
                    args.since + "^{commit}",
                )
                selected = changes(base)
            else:
                selected = {select(args.impact, paths)}
                print("Impact of", *selected)
            if selected:
                review_links(impact(selected, imports, True))
