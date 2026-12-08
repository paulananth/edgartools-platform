"""The standard line items (ticket 46): `sources/sec.company-facts/line-items.yaml`
read once, and the one SQL query that builds silver's `company_line_item` from the
facts in silver's `company_fact` (operator, 2026-10-28: "SQL over silver").

For each company and fiscal year (Compustat FYEAR of the annual period's end), each
line item takes the first entry of its list, in the year's taxonomy, that has a
value; an entry reads a concept's latest-filed copy for exactly that period. A
missing line item is a row with an empty value and its reason. A share count or a
per-share figure is put on the share basis of the latest filing: a stock split is a
filing that restates share counts by a whole ratio (`split_steps`), and a copy filed
before it is multiplied, or divided, by the ratios of the splits filed after it. The rulings are
`skills/company-financials/SKILL.md`; the answer key (ticket 44) checks the result.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from edgar_warehouse.control_contract import Blocked
from edgar_warehouse.rules import files

from . import sql
from .sql import lit as _lit, values as _values

MAP = files.sources_root() / "sec.company-facts" / "line-items.yaml"
PUBLISHED = files.ROOT / "reference" / "published"
TAXONOMIES = ("us-gaap", "ifrs-full")
ANNUAL_REPORTS = ("10-K", "20-F", "40-F")
NO_CONCEPT = "no concept filed"

# How a flagged concept relates to its line item, as SKOS mapping relations:
# broad when it holds more than the line item, narrow when less, close when it
# is the same figure read another way. A new flag needs its line here.
FLAG_MATCH = {
    "includes NCI": "broad", "includes software and intangibles": "broad",
    "includes intangibles and other assets": "broad", "includes restricted cash": "broad",
    "includes other finance costs": "broad", "includes impairment": "broad",
    "continuing operations": "narrow", "excludes amortization": "narrow",
    "excludes amortisation": "narrow", "cash only": "narrow", "cover-page date": "close",
}
# The latest-filed copy first; within one filing, its most-used unit (its reporting currency), then the unit's text.
_LATEST = 'f.filed DESC, f.accession_number DESC, u.uses DESC, f.unit COLLATE "C"'
# A split restates share counts by one of these ratios, new shares to old, within SPLIT_TOLERANCE.
SPLIT_RATIOS = (*((n, 1) for n in (*range(2, 11), 12, 15, 20, 25, 30, 40, 50, 100)), (3, 2), (5, 4), (5, 2), (4, 3))
SPLIT_RATIOS += tuple((old, new) for new, old in SPLIT_RATIOS)
SPLIT_TOLERANCE = "0.02"
# A filing restating this many share counts by one ratio is a split; one fewer when the filer also states the ratio.
SPLIT_FACTS = 3
SPLIT_TAGS = ("StockholdersEquityNoteStockSplitConversionRatio1", "StockholdersEquityNoteStockSplitConversionRatio")
SPLIT_TAG_DAYS = 400
SPLIT_PLACES = 10  # the decimal places of company_line_item.value: a ratio such as 3 does not divide evenly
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


def _concept(name, taxonomy: str) -> tuple[str, str]:
    """A concept's taxonomy and name; `dei:` names a cover-page concept."""
    taxonomy, name = ("dei", name[4:]) if isinstance(name, str) and name.startswith("dei:") else (taxonomy, name)
    if not isinstance(name, str) or not _CONCEPT.fullmatch(name):
        raise Blocked(f"not a concept name: {name!r}")
    return taxonomy, name


def words(text) -> str:
    if not isinstance(text, str) or not _WORDS.fullmatch(text):
        raise Blocked(f"a flag is plain words: {text!r}")
    return text


def _term(raw, taxonomy: str, codes: set[str]) -> Term:
    if isinstance(raw, str):
        return Term(concepts=(_concept(raw, taxonomy),))
    if isinstance(raw, dict) and set(raw) == {"optional"}:
        inner = _term(raw["optional"], taxonomy, codes)
        if inner.optional:
            raise Blocked("an optional term is not optional twice")
        return Term(inner.concepts, inner.line_item, optional=True)
    if isinstance(raw, dict) and set(raw) == {"first_of"} and isinstance(raw["first_of"], list) and raw["first_of"]:
        return Term(concepts=tuple(_concept(c, taxonomy) for c in raw["first_of"]))
    if isinstance(raw, dict) and set(raw) == {"line_item"}:
        if raw["line_item"] not in codes:
            raise Blocked(f"a term names an unknown line item: {raw['line_item']!r}")
        return Term(line_item=raw["line_item"])
    raise Blocked(f"a term is a concept, first_of, line_item or optional: {raw!r}")


def _entry(raw, taxonomy: str, codes: set[str]) -> Entry:
    if isinstance(raw, str):
        return Entry(flags=(), concept=_concept(raw, taxonomy))
    if not isinstance(raw, dict):
        raise Blocked(f"an entry is a concept or a mapping: {raw!r}")
    if "concept" in raw and set(raw) - {"as_of"} in ({"concept", "flag"}, {"concept", "kind"}):
        as_of = raw.get("as_of", "period")
        if as_of not in ("period", "report"):
            raise Blocked(f"as_of is period or report: {as_of!r}")
        if "flag" in raw:
            flag = words(raw["flag"])
            if flag not in FLAG_MATCH:
                raise Blocked(f"a flag with no match type: {flag!r}")
            return Entry(flags=(flag,), concept=_concept(raw["concept"], taxonomy), match=FLAG_MATCH[flag],
                         as_of=as_of)
        return Entry(flags=(f"kind: {words(raw['kind'])}",), concept=_concept(raw["concept"], taxonomy),
                     as_of=as_of)
    if "computed" in raw and set(raw) <= {"computed", "terms", "flag"}:
        if raw["computed"] not in ("sum", "difference") or not isinstance(raw.get("terms"), list) or not raw["terms"]:
            raise Blocked(f"a computed entry is a sum or a difference of terms: {raw!r}")
        terms = tuple(_term(t, taxonomy, codes) for t in raw["terms"])
        if terms[0].optional:
            raise Blocked("a computed entry's first term is required: a sum of optional terms alone is never a value")
        if all(t.line_item for t in terms):
            raise Blocked("a computed entry reads at least one fact: it names that fact's filing")
        return Entry(flags=("computed",) + ((words(raw["flag"]),) if "flag" in raw else ()),
                     computed=raw["computed"], terms=terms)
    raise Blocked(f"an entry is a concept, {{concept, flag}}, {{concept, kind}} or {{computed, terms, flag}}: {raw!r}")


def parse(body: dict) -> LineItems:
    """The map, checked whole: every code is the pinned code set's, in both taxonomies."""
    pin = body["code_set"]
    period = {row["code"]: row["properties"]["period"] for row in published(pin["code_set"], pin["version"])}
    if set(body["line_items"]) != set(period):
        raise Blocked("the map names exactly the code set's codes")
    codes = set(period)
    lists = {}
    for code, raw in body["line_items"].items():
        if set(raw) != set(TAXONOMIES):
            raise Blocked(f"{code} lists {TAXONOMIES} both")
        lists[code] = {t: tuple(_entry(e, t, codes) for e in raw[t]) for t in TAXONOMIES}
        if period[code] != "instant" and any(e.as_of == "report" for lst in lists[code].values() for e in lst):
            raise Blocked(f"{code}: as_of report reads a balance at its own date, so only an instant line item")
    checks = body.get("larger_total_check") or {}
    if not set(checks) <= codes:
        raise Blocked("larger_total_check names line items")
    items = LineItems(words(body["version"]), pin, period, lists, {c: words(f) for c, f in checks.items()})
    items.stages()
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


# --- the query ---------------------------------------------------------------------

def _flags(flags) -> str:
    return "ARRAY[" + ", ".join(_lit(f) for f in flags) + "]::text[]" if flags else "ARRAY[]::text[]"


def query(items: LineItems, source: str = "silver.company_fact") -> str:
    """One SQL statement (PostgreSQL) over `source`, giving every row of
    `company_line_item`: one per company, line item and fiscal year."""
    return sql.query(*_steps(items, source))


def statements(items: LineItems, source: str = "silver.company_fact") -> list[str]:
    """The same query, run as one statement with its planner steered (`sql.steered`)."""
    return sql.steered(*_steps(items, source))


def _source(source: str) -> str:
    if not re.fullmatch(r"[a-z_][a-z0-9_]*(\.[a-z_][a-z0-9_]*)?", source):
        raise Blocked(f"the facts are read from a table name: {source!r}")
    return source


def split_steps(source: str) -> list[tuple[str, str]]:
    """The steps finding each stock split (`split`): a filing that restates at least SPLIT_FACTS of a company's share
    counts by one ratio of SPLIT_RATIOS, or one fewer when a ratio the filer states (SPLIT_TAGS) agrees, filed within
    SPLIT_TAG_DAYS. A later filing restating a copy filed before an earlier split of that ratio sees that split again,
    and is no split of its own."""
    tolerance, tags = SPLIT_TOLERANCE, ", ".join(map(_lit, SPLIT_TAGS))
    ratios = [(f"{new}::bigint", f"{old}::bigint") for new, old in SPLIT_RATIOS]

    def agreed(alias: str) -> str:
        return f"({alias}.restated_facts >= {SPLIT_FACTS} OR ({alias}.restated_facts >= {SPLIT_FACTS - 1} AND {alias}.tagged))"

    return [
        ("split_ratio", _values("new_shares, old_shares", ratios, "0::bigint, 0::bigint")),
        # Each share count with the copy of the same period filed before it.
        ("restated", f"""
  SELECT * FROM (
    SELECT company_key, accession_number, filed, value,
           lag(value) OVER w AS prior_value, lag(filed) OVER w AS prior_filed
    FROM {source} WHERE unit = 'shares' AND value > 0
    WINDOW w AS (PARTITION BY company_key, taxonomy, concept, period ORDER BY filed, accession_number)) x
  WHERE prior_value IS NOT NULL AND filed > prior_filed AND value <> prior_value"""),
        ("split_candidate", f"""
  SELECT r.company_key, r.accession_number, min(r.filed) AS filed, s.new_shares, s.old_shares,
         count(*) AS restated_facts, max(r.prior_filed) AS last_old_filed
  FROM restated r JOIN split_ratio s
    ON abs(r.value * s.old_shares - r.prior_value * s.new_shares) <= {tolerance} * r.prior_value * s.new_shares
  GROUP BY r.company_key, r.accession_number, s.new_shares, s.old_shares"""),
        ("split_tagged", f"""
  SELECT c.*, EXISTS (
    SELECT 1 FROM {source} t
    WHERE t.company_key = c.company_key AND t.concept IN ({tags}) AND t.value > 0
      AND t.filed BETWEEN c.last_old_filed AND c.filed + {SPLIT_TAG_DAYS}
      AND (abs(t.value * c.old_shares - c.new_shares) <= {tolerance} * c.new_shares
           OR abs(t.value * c.new_shares - c.old_shares) <= {tolerance} * c.old_shares)) AS tagged
  FROM split_candidate c"""),
        ("split", f"""
  SELECT c.* FROM split_tagged c
  WHERE {agreed('c')}
    AND NOT EXISTS (SELECT 1 FROM split_tagged e
                    WHERE e.company_key = c.company_key AND e.new_shares = c.new_shares AND e.old_shares = c.old_shares
                      AND e.filed < c.filed AND e.filed > c.last_old_filed
                      AND {agreed('e')})"""),
        # Each split with the product of its ratio and those of every later split: the factor of a copy filed before it.
        ("split_ranked", """
  SELECT company_key, filed, new_shares, old_shares,
         row_number() OVER (PARTITION BY company_key ORDER BY filed DESC, accession_number DESC) AS rank
  FROM split"""),
        ("split_cumulative", """
  SELECT company_key, filed, new_shares::numeric AS cumulative_new, old_shares::numeric AS cumulative_old, rank
  FROM split_ranked WHERE rank = 1
  UNION ALL
  SELECT s.company_key, s.filed, c.cumulative_new * s.new_shares, c.cumulative_old * s.old_shares, s.rank
  FROM split_cumulative c JOIN split_ranked s ON s.company_key = c.company_key AND s.rank = c.rank + 1"""),
    ]


def split_query(source: str = "silver.company_fact") -> str:
    """Every row of `company_split`."""
    steps = [step for step in split_steps(_source(source)) if step[0] not in ("split_ranked", "split_cumulative")]
    return sql.query(steps, """SELECT company_key, accession_number, filed, new_shares, old_shares, restated_facts,
       last_old_filed, tagged FROM split ORDER BY company_key, filed""")


def _adjusted(raw: str) -> str:
    """The copies of `raw` on today's share basis: a share count times, and a per-share figure divided by, the
    cumulative ratio of the nearest split filed after the copy (of two filed that day, the one whose ratio includes
    both), rounded to the figure column's SPLIT_PLACES; with what was filed and the ratio used."""
    return f"""
  SELECT DISTINCT ON (r.company_key, r.fiscal_year, r.taxonomy, r.concept, r.kind) r.*,
         CASE WHEN s.cumulative_new IS NULL THEN r.value_as_filed
              WHEN r.unit = 'shares' THEN round(r.value_as_filed * s.cumulative_new / s.cumulative_old, {SPLIT_PLACES})
              ELSE round(r.value_as_filed * s.cumulative_old / s.cumulative_new, {SPLIT_PLACES}) END AS value,
         CAST(s.cumulative_new AS bigint) AS split_new_shares, CAST(s.cumulative_old AS bigint) AS split_old_shares
  FROM {raw} r
  LEFT JOIN split_cumulative s ON s.company_key = r.company_key AND s.filed > r.filed
        AND (r.unit = 'shares' OR r.unit LIKE '%/shares')
  ORDER BY r.company_key, r.fiscal_year, r.taxonomy, r.concept, r.kind, s.filed, s.rank DESC"""


def _steps(items: LineItems, source: str) -> tuple[list[tuple[str, str]], str]:
    source = _source(source)
    kind = {code: "instant" if p == "instant" else "annual" for code, p in items.period.items()}
    direct, terms, computed = [], [], []
    for code, lists in items.lists.items():
        for taxonomy in TAXONOMIES:
            for position, entry in enumerate(lists[taxonomy], 1):
                key = [_lit(code), _lit(taxonomy), f"{position}::bigint"]
                if entry.concept:
                    direct.append((*key, _lit(entry.concept[0]), _lit(entry.concept[1]), _lit(kind[code]),
                                   _flags(entry.flags), _lit(entry.as_of)))
                    continue
                computed.append((*key, _flags(entry.flags)))
                for number, term in enumerate(entry.terms, 1):
                    sign = "-1::bigint" if entry.computed == "difference" and number > 1 else "1::bigint"
                    for choice, (term_taxonomy, concept) in enumerate(term.concepts or [(None, None)], 1):
                        terms.append((*key, f"{number}::bigint", f"{choice}::bigint", sign, "true" if term.optional else "false",
                                      _lit(term_taxonomy), _lit(concept), _lit(term.line_item), _lit(kind[code])))
    named = sorted({e.concept for lists in items.lists.values() for lst in lists.values() for e in lst if e.concept}
                   | {c for lists in items.lists.values() for lst in lists.values() for e in lst
                      for t in e.terms for c in t.concepts})
    entry_columns = "line_item, taxonomy, position"
    ctes = [
        ("entry", f"""{_values(entry_columns + ", concept_taxonomy, concept, kind, flags, as_of", direct,
                                "NULL::text, NULL::text, 0::bigint, NULL::text, NULL::text, NULL::text, NULL::text[], NULL::text")}"""),
        ("computed_entry", f"""{_values(entry_columns + ", flags", computed,
                                         "NULL::text, NULL::text, 0::bigint, NULL::text[]")}"""),
        ("term", f"""{_values(entry_columns + ", term, choice, sign, optional, concept_taxonomy, concept, line_item_ref, kind",
                              terms, "NULL::text, NULL::text, 0::bigint, 0::bigint, 0::bigint, 0::bigint, false, NULL::text, NULL::text, NULL::text, NULL::text")}"""),
        ("named(taxonomy, concept)", f"""VALUES {", ".join(f"({_lit(t)}, {_lit(c)})" for t, c in named)}"""),
        # Each fact with its period's kind: an instant, or an annual period of 364-371 days (ticket 35).
        ("typed_fact", f"""
  SELECT f.company_key, f.taxonomy, f.concept, f.unit, f.currency, f.period_start, f.period_end, f.value,
         f.accession_number, f.filed, f.form,
         CASE WHEN f.period_start IS NULL THEN 'instant'
              WHEN {sql.annual('f.period_start', 'f.period_end')} THEN 'annual' END AS kind
  FROM {source} f"""),
        ("annual", """SELECT * FROM typed_fact WHERE kind = 'annual' AND taxonomy IN ('us-gaap', 'ifrs-full')"""),
        # Each annual report's own period: the annual period it files the most facts for, the later on a tie.
        ("report_end", f"""
  SELECT DISTINCT ON (company_key, accession_number) company_key, accession_number, period_end
  FROM annual WHERE split_part(form, '/', 1) IN ({", ".join(map(_lit, ANNUAL_REPORTS))})
  GROUP BY company_key, accession_number, period_end
  ORDER BY company_key, accession_number, count(*) DESC, period_end DESC"""),
        # Each fiscal year (Compustat FYEAR: an end in January to May is the previous year's): the latest
        # end an annual report covers as its own year, else the latest end (ticket 35).
        ("year_end", f"""
  SELECT DISTINCT ON (a.company_key, a.fiscal_year) a.company_key, a.fiscal_year, a.period_end
  FROM (SELECT DISTINCT company_key, period_end,
               {sql.fiscal_year('period_end')} AS fiscal_year
        FROM annual) a
  LEFT JOIN (SELECT DISTINCT company_key, period_end FROM report_end) r
         ON r.company_key = a.company_key AND r.period_end = a.period_end
  ORDER BY a.company_key, a.fiscal_year, (r.period_end IS NOT NULL) DESC, a.period_end DESC"""),
        # The year's taxonomy: the one most facts use in the latest filing holding an annual fact
        # ending that day (ticket 42); us-gaap on a tie.
        ("fiscal", """
  SELECT DISTINCT ON (y.company_key, y.fiscal_year) y.company_key, y.fiscal_year, y.period_end, a.taxonomy
  FROM year_end y JOIN annual a ON a.company_key = y.company_key AND a.period_end = y.period_end
  GROUP BY y.company_key, y.fiscal_year, y.period_end, a.filed, a.accession_number, a.taxonomy
  ORDER BY y.company_key, y.fiscal_year, a.filed DESC, a.accession_number DESC, count(*) DESC,
           (a.taxonomy = 'us-gaap') DESC"""),
        # Each filing's units, by how many facts use them: a copy filed in two units keeps the one its
        # filing uses most (its reporting currency; ticket 42 never converts), then the unit's text.
        ("filing_unit", """SELECT company_key, accession_number, unit, count(*) AS uses FROM typed_fact GROUP BY 1, 2, 3"""),
        *split_steps(source),
        # Each named concept's latest-filed copy for a year's exact period.
        ("latest_filed", f"""
  SELECT DISTINCT ON (f.company_key, y.fiscal_year, f.taxonomy, f.concept, f.kind)
         y.fiscal_year, f.company_key, f.taxonomy, f.concept, f.kind, f.unit, f.currency, f.period_start,
         f.value AS value_as_filed, f.accession_number, f.filed
  FROM typed_fact f
  JOIN named n ON n.taxonomy = f.taxonomy AND n.concept = f.concept
  JOIN year_end y ON y.company_key = f.company_key AND y.period_end = f.period_end
  JOIN filing_unit u ON u.company_key = f.company_key AND u.accession_number = f.accession_number AND u.unit = f.unit
  WHERE f.kind IS NOT NULL
  ORDER BY f.company_key, y.fiscal_year, f.taxonomy, f.concept, f.kind, {_LATEST}, f.period_start DESC"""),
        ("latest_copy", _adjusted("latest_filed")),
        # Each named concept's copy filed in the annual report covering a year as its own, at its own date.
        ("report_filed", f"""
  SELECT DISTINCT ON (f.company_key, y.fiscal_year, f.taxonomy, f.concept, f.kind)
         y.fiscal_year, f.company_key, f.taxonomy, f.concept, f.kind, f.unit, f.currency, f.period_end,
         f.value AS value_as_filed, f.accession_number, f.filed
  FROM typed_fact f
  JOIN named n ON n.taxonomy = f.taxonomy AND n.concept = f.concept
  JOIN report_end r ON r.company_key = f.company_key AND r.accession_number = f.accession_number
  JOIN fiscal y ON y.company_key = f.company_key AND y.period_end = r.period_end
  JOIN filing_unit u ON u.company_key = f.company_key AND u.accession_number = f.accession_number AND u.unit = f.unit
  WHERE f.kind IS NOT NULL
  ORDER BY f.company_key, y.fiscal_year, f.taxonomy, f.concept, f.kind, {_LATEST}, f.period_end DESC"""),
        ("report_copy", _adjusted("report_filed")),
        ("direct", """
  SELECT y.company_key, y.fiscal_year, e.line_item, e.position, c.value, c.unit, c.currency, c.period_start,
         -- a concept of another taxonomy than the year's names it, as the map does (dei:...)
         CASE WHEN c.taxonomy = y.taxonomy THEN c.concept ELSE c.taxonomy || ':' || c.concept END AS concept,
         c.accession_number, c.filed, e.flags, NULL::jsonb AS inputs,
         c.value_as_filed, c.split_new_shares, c.split_old_shares
  FROM fiscal y JOIN entry e ON e.taxonomy = y.taxonomy AND e.as_of = 'period'
  JOIN latest_copy c ON c.company_key = y.company_key AND c.fiscal_year = y.fiscal_year
             AND c.taxonomy = e.concept_taxonomy AND c.concept = e.concept AND c.kind = e.kind
  UNION ALL
  -- a figure at its own date, filed in the annual report that covers this year as its own (a cover page)
  SELECT y.company_key, y.fiscal_year, e.line_item, e.position, c.value, c.unit, c.currency, NULL::date,
         CASE WHEN c.taxonomy = y.taxonomy THEN c.concept ELSE c.taxonomy || ':' || c.concept END,
         c.accession_number, c.filed, e.flags,
         jsonb_build_array(jsonb_build_object('concept', c.taxonomy || ':' || c.concept, 'accession_number', c.accession_number,
                                              'filed', c.filed::text, 'value', c.value::text, 'date', c.period_end::text)),
         c.value_as_filed, c.split_new_shares, c.split_old_shares
  FROM fiscal y JOIN entry e ON e.taxonomy = y.taxonomy AND e.as_of = 'report'
  JOIN report_copy c ON c.company_key = y.company_key AND c.fiscal_year = y.fiscal_year
             AND c.taxonomy = e.concept_taxonomy AND c.concept = e.concept AND c.kind = e.kind"""),
        # Each fact term's value: the first present of its concepts.
        ("fact_term", """
  SELECT DISTINCT ON (y.company_key, y.fiscal_year, t.line_item, t.position, t.term)
         y.company_key, y.fiscal_year, t.line_item, t.position, t.term, c.value, c.unit, c.currency,
         c.period_start, c.concept, c.accession_number, c.filed
  FROM fiscal y JOIN term t ON t.taxonomy = y.taxonomy AND t.concept IS NOT NULL
  JOIN latest_copy c ON c.company_key = y.company_key AND c.fiscal_year = y.fiscal_year
             AND c.taxonomy = t.concept_taxonomy AND c.concept = t.concept AND c.kind = t.kind
  ORDER BY y.company_key, y.fiscal_year, t.line_item, t.position, t.term, t.choice"""),
    ]
    chosen = []
    for stage, codes in enumerate(items.stages()):
        earlier = " UNION ALL ".join(f"SELECT * FROM chosen_{s}" for s in range(stage)) or (
            "SELECT * FROM direct WHERE false")
        inside = ", ".join(map(_lit, codes))
        ctes.append((f"term_{stage}", f"""
  SELECT y.company_key, y.fiscal_year, y.taxonomy, t.line_item, t.position, t.term, t.sign, t.optional,
         COALESCE(f.value, l.value) AS value, COALESCE(f.unit, l.unit) AS unit,
         COALESCE(f.currency, l.currency) AS currency, f.period_start, f.concept, f.accession_number, f.filed,
         t.line_item_ref
  FROM fiscal y JOIN term t ON t.taxonomy = y.taxonomy AND t.choice = 1 AND t.line_item IN ({inside})
  LEFT JOIN fact_term f ON f.company_key = y.company_key AND f.fiscal_year = y.fiscal_year
        AND f.line_item = t.line_item AND f.position = t.position AND f.term = t.term
  LEFT JOIN ({earlier}) l ON t.line_item_ref IS NOT NULL AND l.company_key = y.company_key
        AND l.fiscal_year = y.fiscal_year AND l.line_item = t.line_item_ref AND l.value IS NOT NULL"""))
        # A computed entry: every required term present, one unit; it names its first fact term's filing.
        ctes.append((f"computed_{stage}", f"""
  SELECT v.company_key, v.fiscal_year, v.line_item, v.position, sum(v.sign * v.value) AS value,
         min(v.unit) AS unit, min(v.currency) AS currency,
         (array_agg(v.period_start ORDER BY v.term) FILTER (WHERE v.accession_number IS NOT NULL))[1] AS period_start,
         'computed' AS concept,
         (array_agg(v.accession_number ORDER BY v.term) FILTER (WHERE v.accession_number IS NOT NULL))[1] AS accession_number,
         (array_agg(v.filed ORDER BY v.term) FILTER (WHERE v.accession_number IS NOT NULL))[1] AS filed,
         e.flags,
         jsonb_agg(jsonb_strip_nulls(jsonb_build_object('concept', v.concept, 'line_item', v.line_item_ref,
             'accession_number', v.accession_number, 'filed', v.filed::text, 'value', v.value::text, 'term', v.term)) ORDER BY v.term)
             FILTER (WHERE v.value IS NOT NULL) AS inputs,
         NULL::numeric AS value_as_filed, NULL::bigint AS split_new_shares, NULL::bigint AS split_old_shares
  FROM term_{stage} v JOIN computed_entry e
    ON e.line_item = v.line_item AND e.taxonomy = v.taxonomy AND e.position = v.position
  GROUP BY v.company_key, v.fiscal_year, v.line_item, v.position, e.flags
  HAVING bool_and(v.value IS NOT NULL OR v.optional) AND count(DISTINCT v.unit) = 1"""))
        ctes.append((f"chosen_{stage}", f"""
  SELECT DISTINCT ON (company_key, fiscal_year, line_item) * FROM (
    SELECT * FROM direct WHERE line_item IN ({inside})
    UNION ALL SELECT * FROM computed_{stage}) x
  ORDER BY company_key, fiscal_year, line_item, position"""))
        chosen.append(f"SELECT * FROM chosen_{stage}")
    ctes.append(("chosen", " UNION ALL ".join(chosen)))
    checks = [(_lit(code), _lit(flag)) for code, flag in items.larger_total_check.items()]
    ctes.append(("larger_total_check", f"""{_values("line_item, flag", checks, "NULL::text, NULL::text")}"""))
    # A chosen figure smaller than another total of its list (an unflagged concept), same period and unit.
    ctes.append(("larger", """
  SELECT DISTINCT c.company_key, c.fiscal_year, c.line_item, k.flag
  FROM chosen c JOIN larger_total_check k ON k.line_item = c.line_item
  JOIN direct d ON d.company_key = c.company_key AND d.fiscal_year = c.fiscal_year
              AND d.line_item = c.line_item AND d.unit = c.unit AND d.value > c.value
              AND cardinality(d.flags) = 0"""))
    codes = ", ".join(f"({_lit(c)}, {_lit(kind[c])})" for c in items.lists)
    return ctes, f"""SELECT y.company_key, i.line_item, y.fiscal_year,
       CASE WHEN i.kind = 'annual' THEN c.period_start END AS period_start, y.period_end,
       c.value, c.value_as_filed, c.split_new_shares, c.split_old_shares,
       c.unit, c.currency, y.taxonomy, c.concept, c.inputs, c.accession_number, c.filed,
       to_jsonb(COALESCE(c.flags, ARRAY[]::text[]) || CASE WHEN g.flag IS NULL THEN ARRAY[]::text[]
                                                         ELSE ARRAY[g.flag] END) AS flags,
       CASE WHEN c.value IS NULL THEN {_lit(NO_CONCEPT)} END AS null_reason,
       {_lit(items.version)} AS rule_version
FROM fiscal y CROSS JOIN (VALUES {codes}) AS i(line_item, kind)
LEFT JOIN chosen c ON c.company_key = y.company_key AND c.fiscal_year = y.fiscal_year AND c.line_item = i.line_item
LEFT JOIN larger g ON g.company_key = y.company_key AND g.fiscal_year = y.fiscal_year AND g.line_item = i.line_item
ORDER BY y.company_key, i.line_item, y.fiscal_year"""


TABLES = ("company_line_item", "company_line_item_input")


def build_splits(silver_engine, sink) -> dict:
    """Land `company_split`: every stock split found in `company_fact`."""
    from sqlalchemy import text

    from edgar_warehouse.silver_writer.writer import land

    with silver_engine.connect() as conn, conn.begin():
        rows = [dict(r._mapping) for r in conn.execute(text(split_query()))]
    return land(sink, "company_split", rows)


def straight(rows: list[dict], checks: frozenset = frozenset({"revenue quality check"})) -> dict[str, list[dict]]:
    """The query's rows as the silver tables hold them: each figure's flag words as columns, and each figure's
    trace (a JSON list the query builds, never stored) as one row per input. `checks` is the data-quality
    wording the map gives its larger-total check."""
    figures, inputs = [], []
    for row in rows:
        figure = {k: v for k, v in row.items() if k not in ("flags", "inputs")}
        basis, kind = [], None
        for word in row["flags"]:
            if word.startswith("kind: "):
                kind = word[len("kind: "):]
            elif word != "computed" and word not in checks:
                basis.append(word)
        if len(basis) > 1:
            raise Blocked(f"{row['line_item']} carries more than one basis wording: {basis}")
        figure |= {"computed": "computed" in row["flags"], "basis": basis[0] if basis else None, "industry_kind": kind,
                   "revenue_quality_check": bool(checks & set(row["flags"]))}
        figures.append(figure)
        for term in row["inputs"] or []:
            inputs.append({"company_key": row["company_key"], "line_item": row["line_item"],
                           "fiscal_year": row["fiscal_year"], "position": term.get("term", 1),
                           "concept": term.get("concept"),
                           "line_item_ref": term.get("line_item"), "accession_number": term.get("accession_number"),
                           "filed": term.get("filed"),
                           "value": term["value"], "as_of": term.get("date")})
    return {"company_line_item": figures, "company_line_item_input": inputs}


def build(silver_engine, sink, items: LineItems | None = None, table: str = "company_line_item") -> dict:
    """Run the query on silver and land one of its tables through the writer: the figures, or their inputs."""
    from sqlalchemy import text

    from edgar_warehouse.silver_writer.writer import land

    if table not in TABLES:
        raise Blocked(f"the line items build {TABLES}: {table!r}")
    items = items or load()
    with silver_engine.connect() as conn, conn.begin():
        *steps, final = statements(items)
        for step in steps:
            conn.execute(text(step))
        rows = [dict(r._mapping) for r in conn.execute(text(final))]
    return land(sink, table, straight(rows, frozenset(items.larger_total_check.values()))[table])
