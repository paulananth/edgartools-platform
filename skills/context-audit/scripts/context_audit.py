"""Fail when the context AutoOntology is given holds a fact twice or states a rule twice. It reads the declarations and changes nothing."""

import argparse
import json
import sys
from pathlib import Path

import yaml


def sources_of(path):
    return json.loads(Path(path).read_text())["sources"]


def instructions(node):
    """Every `instructions` text of a semantic model, wherever it sits."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "instructions" and isinstance(value, str):
                yield value
            else:
                yield from instructions(value)
    elif isinstance(node, list):
        for each in node:
            yield from instructions(each)


def findings(sources, models):
    """One line for each copy of a table and each rule stated twice. A table the reader is not granted (`withheld`) is shown once,
    by its view."""
    found = [f"{view} repeats {shown['of']}: one fact, one copy"
             for source in sources for view, shown in source.get("latest", {}).items()]
    seen, twice = set(), []
    for model in models:
        for text in instructions(model):
            for line in text.splitlines():
                rule = " ".join(line.strip().removeprefix("- ").split()).casefold()
                if rule in seen and rule not in twice:
                    twice.append(rule)
                seen.add(rule)
    return found + [f"stated twice: {rule}" for rule in twice if rule]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, required=True, help="The catalog sources AutoOntology reads (JSON)")
    parser.add_argument("--views", type=Path, required=True, action="append", help="A semantic views declaration; repeat for more")
    args = parser.parse_args(argv)
    found = findings(sources_of(args.sources), [yaml.safe_load(path.read_text()) for path in args.views])
    print("\n".join(found) if found else "Each fact once, each rule once")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
