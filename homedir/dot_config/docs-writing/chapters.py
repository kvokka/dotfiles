"""Check the source paths mdBook read from SUMMARY.md before rendering."""

import json
import sys
from pathlib import Path


def chapters(items):
    for item in items:
        if chapter := item.get("Chapter"):
            if source := chapter["source_path"]:
                yield Path(source)
            yield from chapters(chapter["sub_items"])


context, book = json.load(sys.stdin)
root = Path(context["root"]) / context["config"]["book"]["src"]
listed = list(chapters(book["items"]))
if not listed or listed[0] != Path("index.md"):
    sys.exit("List index.md first in SUMMARY.md.")
pages = {page.relative_to(root) for page in root.rglob("*.md") if page.is_file()}
missing = pages.difference(listed, {Path("SUMMARY.md")})
if missing:
    sys.exit("\n".join(f"List {page} in SUMMARY.md." for page in sorted(missing)))
json.dump(book, sys.stdout)
