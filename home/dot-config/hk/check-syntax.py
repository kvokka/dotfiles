#!/usr/bin/env python3
"""Parse each JSON, TOML and XML file named on the command line. Exit status: 0 all are valid, 1 one is not."""

import json
import sys
import tomllib
from pathlib import Path
from xml.parsers import expat


def unique(pairs):
    seen = set()
    for key, _ in pairs:
        if key in seen:
            raise ValueError(f"duplicate key {key!r}")
        seen.add(key)


PARSERS = {
    ".json": lambda data: json.loads(data, object_pairs_hook=unique),
    ".toml": lambda data: tomllib.loads(data.decode()),
    ".xml": lambda data: expat.ParserCreate().Parse(data, True),
}

failed = False
for name in sys.argv[1:]:
    path = Path(name)
    try:
        PARSERS[path.suffix](path.read_bytes())
    except (ValueError, expat.ExpatError) as error:
        print(f"{name}: {error}", file=sys.stderr)
        failed = True
sys.exit(failed)
