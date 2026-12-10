"""The standard line items' map, `sources/sec.company-facts/line-items.yaml`, read and checked whole: every code is the
pinned code set's, with its period, and every entry, computed entry and term holds to its grammar. The build that
chooses each company's figures is `company_line_item`'s spec, evaluated by the engine; this module reads the map the
measures and the tests read, and its crosswalk to the code set. The rulings are `skills/company-financials/SKILL.md`.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from edgar_warehouse.control_contract import Blocked
from edgar_warehouse.rules import files


MAP = files.sources_root() / "sec.company-facts" / "line-items.yaml"
PUBLISHED = files.ROOT / "reference" / "published"
TAXONOMIES = ("us-gaap", "ifrs-full")
NO_CONCEPT = "no concept filed"

_CONCEPT = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,199}")
_WORDS = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ,.()-]{0,99}")


@dataclass(frozen=True)
class Term:
    """One term of a computed value: the first present of `concepts` (taxonomy,
    concept), or another line item's value; `optional` counts as nothing when absent."""
    concepts: tuple[tuple[str, str], ...] = ()
    line_item: str | None = None
    optional: bool = False


@dataclass(frozen=True)
class Entry:
    """One entry of a line item's list: a concept, or a computed sum or difference."""
    flags: tuple[str, ...]
    concept: tuple[str, str] | None = None
    match: str = "close"
    as_of: str = "period"  # or "report": the copy filed in the year's own annual report, at its own date
    computed: str | None = None
    terms: tuple[Term, ...] = ()


@dataclass(frozen=True)
class LineItems:
    version: str
    code_set: dict
    period: dict[str, str]  # each code's period: duration or instant (the code set's property)
    lists: dict[str, dict[str, tuple[Entry, ...]]]
    larger_total_check: dict[str, str]  # line item -> the flag when another entry is larger
    split_places: int  # the decimal places of a figure put on the latest share basis

    def stages(self) -> list[list[str]]:
        """The line items in order of what they read: a stage reads line items of earlier stages only."""
        reads = {code: {t.line_item for lst in lists.values() for e in lst for t in e.terms if t.line_item}
                 for code, lists in self.lists.items()}
        done: list[str] = []
        out = []
        while len(done) < len(reads):
            ready = [c for c in reads if c not in done and reads[c] <= set(done)]
            if not ready:
                raise Blocked(f"line items read each other in a cycle: {sorted(set(reads) - set(done))}")
            out.append(ready)
            done += ready
        return out


def published(code_set: str, version: str) -> list[dict]:
    folder = PUBLISHED / code_set / version
    data = (folder / "canonical.jsonl").read_bytes()
    if hashlib.sha256(data).hexdigest() != json.loads((folder / "pin.json").read_text())["sha256"]:
        raise Blocked(f"{code_set} {version} differs from its pin")
    return [json.loads(line) for line in data.decode().splitlines()]


def _concept(row: dict, taxonomy: str) -> tuple[str, str]:
    """A row's concept, in its `concept_taxonomy` (`dei`, a cover-page concept) or the list's own taxonomy."""
    name, of = row.get("concept"), row.get("concept_taxonomy", taxonomy)
    if not isinstance(name, str) or not _CONCEPT.fullmatch(name):
        raise Blocked(f"not a concept name: {row!r}")
    if of not in (taxonomy, "dei"):
        raise Blocked(f"a concept is the list's own taxonomy's, or dei's (a cover-page concept): {row!r}")
    return of, name


def words(text) -> str:
    if not isinstance(text, str) or not _WORDS.fullmatch(text):
        raise Blocked(f"a flag is plain words: {text!r}")
    return text


def _rows(body: dict, name: str, allowed: set[str]) -> list[dict]:
    rows = body.get(name) or []
    for row in rows:
        if not isinstance(row, dict) or not set(row) <= allowed:
            raise Blocked(f"a row of {name} names only {sorted(allowed)}: {row!r}")
        if not isinstance(row.get("optional", False), bool):
            raise Blocked(f"optional is true or false: {row!r}")
    return rows


def _keyed(rows: list[dict], key: str, name: str) -> dict:
    """Each row by its `key`, each key once."""
    found = {}
    for row in rows:
        if row.get(key) in found:
            raise Blocked(f"{name} names {row.get(key)!r} once")
        found[row.get(key)] = row
    return found


_PLACE = {"line_item", "taxonomy", "position"}


def _terms(rows: list[dict], code: str, taxonomy: str, position: int, codes: set[str]) -> tuple[Term, ...]:
    """A computed entry's terms, in `term` order, each the first present of its choices."""
    mine = [r for r in rows if (r["line_item"], r["taxonomy"], r["position"]) == (code, taxonomy, position)]
    numbers = sorted({r.get("term") for r in mine})
    if not mine or numbers != list(range(1, len(numbers) + 1)):
        raise Blocked(f"a computed entry of {code} {taxonomy} {position} numbers its terms 1, 2, ...: {numbers}")
    terms = []
    for number in numbers:
        choices = sorted((r for r in mine if r["term"] == number), key=lambda r: r.get("choice") or 0)
        if [r.get("choice") for r in choices] != list(range(1, len(choices) + 1)):
            raise Blocked(f"term {number} of {code} {taxonomy} {position} numbers its choices 1, 2, ...")
        optional = {bool(r.get("optional")) for r in choices}
        if len(optional) != 1:
            raise Blocked(f"term {number} of {code} {taxonomy} {position} is optional on every choice or none")
        refs = [r.get("line_item_ref") for r in choices if r.get("line_item_ref")]
        if refs:
            if len(choices) != 1 or "concept" in choices[0]:
                raise Blocked(f"a term reads one line item, or concepts: {choices!r}")
            if refs[0] not in codes:
                raise Blocked(f"a term names an unknown line item: {refs[0]!r}")
            terms.append(Term(line_item=refs[0], optional=optional.pop()))
        else:
            terms.append(Term(concepts=tuple(_concept(r, taxonomy) for r in choices), optional=optional.pop()))
    if terms[0].optional:
        raise Blocked("a computed entry's first term is required: a sum of optional terms alone is never a value")
    if all(t.line_item for t in terms):
        raise Blocked("a computed entry reads at least one fact: it names that fact's filing")
    return tuple(terms)


def _entry(row: dict, terms: list[dict], codes: set[str], match: dict[str, str]) -> Entry:
    code, taxonomy, position = row["line_item"], row["taxonomy"], row["position"]
    if "computed" in row:
        if row["computed"] not in ("sum", "difference"):
            raise Blocked(f"a computed entry is a sum or a difference of terms: {row!r}")
        return Entry(flags=("computed",) + ((words(row["flag"]),) if row.get("flag") else ()),
                     computed=row["computed"], terms=_terms(terms, code, taxonomy, position, codes))
    if "flag" in row and "kind" in row:
        raise Blocked(f"an entry carries a flag or a kind, not both: {row!r}")
    as_of = row.get("as_of", "period")
    if as_of not in ("period", "report"):
        raise Blocked(f"as_of is period or report: {as_of!r}")
    if "flag" in row:
        flag = words(row["flag"])
        if flag not in match:
            raise Blocked(f"a flag with no match type: {flag!r}")
        return Entry(flags=(flag,), concept=_concept(row, taxonomy), match=match[flag], as_of=as_of)
    flags = (f"kind: {words(row['kind'])}",) if "kind" in row else ()
    return Entry(flags=flags, concept=_concept(row, taxonomy), as_of=as_of)


def parse(body: dict) -> LineItems:
    """The map, checked whole: every code is the pinned code set's, in both taxonomies, with its period."""
    pin = body["code_set"]
    period = {row["code"]: row["properties"]["period"] for row in published(pin["code_set"], pin["version"])}
    held = {c: r.get("period") for c, r in _keyed(_rows(body, "periods", {"line_item", "period"}), "line_item", "periods").items()}
    if held != period:
        raise Blocked("the map names exactly the code set's codes, each with its period")
    codes = set(period)
    match = {}
    for row in _keyed(_rows(body, "flags", {"flag", "match"}), "flag", "flags").values():
        if row.get("match") not in ("broad", "narrow", "close"):
            raise Blocked(f"a flag's match is broad, narrow or close: {row!r}")
        match[words(row["flag"])] = row["match"]
    entries = (_rows(body, "entries", _PLACE | {"concept", "concept_taxonomy", "flag", "kind", "as_of"})
               + _rows(body, "computed_entries", _PLACE | {"computed", "flag"}))
    terms = _rows(body, "terms", _PLACE | {"term", "choice", "optional", "concept", "concept_taxonomy", "line_item_ref"})
    for row in (*entries, *terms):
        if not _PLACE <= set(row) or row["line_item"] not in codes or row["taxonomy"] not in TAXONOMIES:
            raise Blocked(f"a row names a line item of the code set, its taxonomy and its position: {row!r}")
    lists = {}
    for code in held:  # in the order periods lists them
        lists[code] = {}
        for taxonomy in TAXONOMIES:
            mine = sorted((r for r in entries if (r["line_item"], r["taxonomy"]) == (code, taxonomy)),
                          key=lambda r: r["position"])
            if [r["position"] for r in mine] != list(range(1, len(mine) + 1)):
                raise Blocked(f"{code} {taxonomy}: positions are 1, 2, ... in order")
            lists[code][taxonomy] = tuple(_entry(r, terms, codes, match) for r in mine)
        if period[code] != "instant" and any(e.as_of == "report" for lst in lists[code].values() for e in lst):
            raise Blocked(f"{code}: as_of report reads a balance at its own date, so only an instant line item")
    places = {(r["line_item"], r["taxonomy"], r["position"]) for r in entries if "computed" in r}
    stray = [r for r in terms if (r["line_item"], r["taxonomy"], r["position"]) not in places]
    if stray:
        raise Blocked(f"a term belongs to a computed entry: {stray[0]!r}")
    checks = {}
    for row in _keyed(_rows(body, "larger_total_check", {"line_item", "flag"}), "line_item", "larger_total_check").values():
        if row.get("line_item") not in codes:
            raise Blocked("larger_total_check names line items")
        checks[row["line_item"]] = words(row["flag"])
    places = body.get("split_places")
    if not isinstance(places, int) or isinstance(places, bool) or not 0 <= places <= 30:
        raise Blocked(f"split_places is a whole number of decimal places: {places!r}")
    items = LineItems(words(body["version"]), pin, period, lists, checks, places)
    if len(items.stages()) > 2:
        raise Blocked("a term names only a line item that names none: company_line_item's build reads them in two passes")
    return items


def load(path: Path = MAP) -> LineItems:
    import yaml

    return parse(yaml.safe_load(path.read_text()))


def crosswalk_of(items: LineItems) -> dict[tuple[str, str, str], str]:
    """Each (line item, taxonomy, concept) the map tries as the line item itself,
    with its match type. A computed value's terms are inputs, not mappings, so
    they stay in the map only."""
    return {(code, *e.concept): e.match for code, lists in items.lists.items()
            for t in TAXONOMIES for e in lists[t] if e.concept}
