"""Fail when the context AutoOntology is given states a rule, a term, a question or a metric twice. It reads the declarations and changes nothing."""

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


def metrics(node):
    """Every metric of a semantic model as (name, table, formula), its spaces taken out."""
    if isinstance(node, dict):
        if "metrics" in node and "source" in node:
            for each in node["metrics"]:
                yield each["name"], ".".join(map(str, node["source"]["identifier"])), squeezed(each["expression"]["sql"]), each.get("description", "")
        for value in node.values():
            yield from metrics(value)
    elif isinstance(node, list):
        for each in node:
            yield from metrics(each)


# a formula that divides or takes a median gives a figure that cannot be added up again
NOT_ADDITIVE = re.compile(r"/|percentile_cont")


def added_up(formula, description):
    return NOT_ADDITIVE.search(re.sub(r"'[^']*'", "", formula)) and "never add" not in description.casefold()


# the words that tell a query writer how a figure adds up: across everything, across holders only, or never
SAYS_HOW = re.compile(r"\b(never add|adds? across|add the positions)")


def squeezed(text):
    return re.sub(r"\s+", "", text).casefold()


def metric_findings(models, rules):
    """A metric is the one place its formula is written."""
    declared = [each for model in models for each in metrics(model)]
    named = Counter(name for name, *_ in declared)
    formulas = {}
    for name, table, formula, _ in declared:
        formulas.setdefault((table, formula), []).append(name)
    return ([f"metric named twice: {name}" for name, times in named.items() if times > 1]
            + [f"one formula under two names: {', '.join(names)}" for names in formulas.values() if len(names) > 1]
            + [f"a rule repeats the formula of the metric: {name}" for name, _, formula, _ in declared
               if any(formula in squeezed(rule) for rule in rules)]
            + [f"a ratio or median that does not say it is never added: {name}" for name, _, formula, said in declared if added_up(formula, said)]
            + [f"a metric that does not say how it adds up: {name}" for name, _, formula, said in declared
               if not SAYS_HOW.search(said.casefold()) and not added_up(formula, said)])


def findings(models, questions=()):
    """One line for each rule, term, question and metric that is stated twice."""
    seen, twice = [], []
    for model in models:
        for text in instructions(model):
            for line in text.splitlines():
                rule = " ".join(line.strip().removeprefix("- ").split()).casefold()
                if rule in seen and rule not in twice:
                    twice.append(rule)
                seen.append(rule)
    asked = Counter(" ".join(each["question"].split()).casefold() for each in questions)
    return ([f"stated twice: {rule}" for rule in twice if rule] + defined_twice(dict.fromkeys(seen)) + metric_findings(models, seen)
            + [f"asked twice: {words}" for words, times in asked.items() if times > 1])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--views", type=Path, required=True, action="append", help="A semantic views declaration; repeat for more")
    parser.add_argument("--questions", type=Path, action="append", default=[], help="A declared question file; repeat for more")
    args = parser.parse_args(argv)
    found = findings([yaml.safe_load(path.read_text()) for path in args.views],
                     [each for path in args.questions for each in yaml.safe_load(path.read_text())["ontology_questions"]])
    print("\n".join(found) if found else "Each fact, rule, term, question and metric once")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
