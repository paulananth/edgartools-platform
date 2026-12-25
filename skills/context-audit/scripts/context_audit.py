"""Fail when the context AutoOntology is given states a rule, a term or a question twice. It reads the declarations and changes nothing."""

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

import yaml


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


# a rule line that says what something is: "term: ...", "term = ...", "a term is ...", "term means ..."
DEFINES = re.compile(r"^(?:(?:a|an|the) )?(.+?)(?:: | = | is | means )")


def defined_twice(rules):
    """A term two lines define: a reader cannot tell which holds."""
    terms = Counter(found.group(1).strip('"') for found in map(DEFINES.match, rules) if found)
    return [f"defined twice, qualify each: {term}" for term, times in terms.items() if times > 1]


def findings(models, questions=()):
    """One line for each rule stated twice, each term defined twice and each question declared twice."""
    seen, twice = [], []
    for model in models:
        for text in instructions(model):
            for line in text.splitlines():
                rule = " ".join(line.strip().removeprefix("- ").split()).casefold()
                if rule in seen and rule not in twice:
                    twice.append(rule)
                seen.append(rule)
    asked = Counter(" ".join(each["question"].split()).casefold() for each in questions)
    return ([f"stated twice: {rule}" for rule in twice if rule] + defined_twice(dict.fromkeys(seen))
            + [f"asked twice: {words}" for words, times in asked.items() if times > 1])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--views", type=Path, required=True, action="append", help="A semantic views declaration; repeat for more")
    parser.add_argument("--questions", type=Path, action="append", default=[], help="A declared question file; repeat for more")
    args = parser.parse_args(argv)
    found = findings([yaml.safe_load(path.read_text()) for path in args.views],
                     [each for path in args.questions for each in yaml.safe_load(path.read_text())["ontology_questions"]])
    print("\n".join(found) if found else "Each fact, rule, term and question once")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
