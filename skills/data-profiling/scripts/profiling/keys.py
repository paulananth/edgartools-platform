"""Keys and links between parts.

- Unique keys are exact: one column, else the smallest combination of up to
  three columns, never an approximate count.
- A link (inclusion dependency) from column F to a key column P holds when
  sigma = |F ∩ P| / |F| ≥ 0.9 over distinct values (Zhang et al. 2010). Each kept
  link is scored with the Rostin rules that need no training (coverage, value
  length, name similarity) and Zhang's randomness: a real foreign key's values
  are spread evenly over the key's ordered values, a coincidence is not.
- A part read as a sample has its key candidates read again in full.
"""

from __future__ import annotations

import itertools
from difflib import SequenceMatcher

from .identifiers import dense_sequence, identifier_shaped, real_value_sql
from .inputs import PARENT, POSITION, ROW, Part, sql_name, full_values
from .profile import FLOATS, is_integer, is_temporal, is_text
from .sensitivity import words

THETA = 0.9
MAX_KEY_COLUMNS = 3
MAX_COMBINATION_COLUMNS = 12
RANDOMNESS = 0.7  # 1 - KS distance; below this a link must also be named alike


def _candidates(columns: list[dict]) -> list[dict]:
    """Columns that may be part of a found key: never empty, not a name, not a float measure.

    A name (several words) is never a found key; see names.name_basis for a key designed on one.
    """
    from .names import is_name
    return [c for c in columns if not c["structure"] and c["fill"] == 1.0 and c["distinct"] > 1
            and not is_name(c) and c.get("tokens", 0) <= 2.0 and c["type"] not in FLOATS]


def unique_keys(con, part: str, columns: list[dict]) -> list[list[str]]:
    """Every unique single column; else the smallest unique combinations (up to three columns)."""
    rows = columns[0]["rows"] if columns else 0
    candidates = _candidates(columns)
    single = [[c["name"]] for c in candidates if c["distinct"] == rows]
    if single or not rows:
        return single
    order = {c["name"]: i for i, c in enumerate(columns)}
    pool = sorted(sorted(candidates, key=lambda c: -c["distinct"])[:MAX_COMBINATION_COLUMNS],
                  key=lambda c: order[c["name"]])
    for size in range(2, MAX_KEY_COLUMNS + 1):
        found = []
        for combo in itertools.combinations(pool, size):
            if any(set(k) <= {c["name"] for c in combo} for k in found):
                continue
            names = [c["name"] for c in combo]
            distinct = con.execute(f"SELECT count(*) FROM (SELECT DISTINCT {', '.join(map(sql_name, names))} "
                                   f"FROM {sql_name(part)})").fetchone()[0]
            if distinct == rows:
                found.append(names)
        if found:
            return found
    return []


def confirm_sampled(con, part: Part, keys: list[list[str]], columns: list[dict]) -> dict:
    """For a sampled part: read its identifier-like single-column keys in full, in one pass.

    Only identifier-shaped or integer columns are read (a unique name in a sample
    is not a key). The full values are kept as a table `<part>#<column>` so links
    are tested against every value, not only the sample.
    """
    profiles = {c["name"]: c for c in columns}
    wanted = [k[0] for k in keys if len(k) == 1 and (identifier_shaped(profiles[k[0]]) or is_integer(profiles[k[0]]))]
    if not wanted:
        return {}
    evidence = {}
    for column, (values, rows, nulls) in full_values(part, wanted, con).items():
        table = sql_name(f"{part.name}#{column}")
        # One statement for every value (row-by-row inserts take hours on millions of values).
        con.execute(f"CREATE TABLE {table} AS SELECT unnest(?::VARCHAR[]) AS v", [[str(v) for v in values]])
        evidence[column] = {"rows": rows, "null_rows": nulls, "distinct": len(values),
                            "unique": len(values) == rows and nulls == 0, "scan": "full"}
    return evidence


def _compatible(f: dict, p: dict) -> bool:
    if is_integer(f) and is_integer(p):
        return True
    if is_temporal(f) and is_temporal(p):
        return True
    if is_text(f) and is_text(p):
        return f["shape"] == p["shape"] or (
            f["min_length"] >= p["min_length"] and f["max_length"] <= p["max_length"]
            and f["shape_share"] >= 0.9 and p["shape_share"] >= 0.9)
    # A number stored as text in one part and as a number in the other.
    return (is_integer(f) and is_text(p) and (p["shape"] or "").strip("9") == "") or \
        (is_integer(p) and is_text(f) and (f["shape"] or "").strip("9") == "")


def _names(part: str, column: str) -> bool:
    """The column's name holds the part's name (letters and digits only, any case)."""
    squash = lambda s: "".join(ch for ch in s.lower() if ch.isalnum())
    return bool(squash(part)) and squash(part) in squash(column)


def _names_other(other: str, own: str, column: str) -> bool:
    """The column names the other part, not only as a piece of its own part's name
    (product_category_id names product_category, not product)."""
    squash = lambda s: "".join(ch for ch in s.lower() if ch.isalnum())
    return _names(other, column) and squash(other) not in squash(own)


def name_similarity(f_part: str, f: str, p_part: str, p: str) -> float:
    """Rostin rule 7: similar column names (or the key's part named in the column)."""
    fw, pw = set(words(f)), set(words(p)) | set(words(p_part.rsplit(".", 1)[-1]))
    overlap = len(fw & pw) / len(fw | set(words(p))) if fw else 0.0
    return round(max(overlap, SequenceMatcher(None, f.lower(), p.lower()).ratio()), 3)


def _source(part: str, column: str, confirmed: dict) -> str:
    """The values of a key column: all of them for a sampled part, else the view."""
    if column in confirmed.get(part, {}):
        return f"SELECT v FROM {sql_name(part + '#' + column)}"
    return f"SELECT CAST({sql_name(column)} AS VARCHAR) v FROM {sql_name(part)}"


def inclusion(con, f_part: str, f: str, p_part: str, p: str, confirmed: dict, as_number: bool = False) -> dict:
    """sigma, coverage and randomness of F's distinct values within P's.

    With `as_number`, digit strings compare as numbers: `0000001750` stored as
    text in one part is `1750` stored as a number in another.
    """
    norm = (lambda e: f"CAST(TRY_CAST({e} AS HUGEINT) AS VARCHAR)") if as_number else (lambda e: e)
    sql = f"""
        WITH fv AS (SELECT DISTINCT {norm(f"CAST({sql_name(f)} AS VARCHAR)")} v FROM {sql_name(f_part)}
                    WHERE {sql_name(f)} IS NOT NULL),
             pv AS (SELECT DISTINCT {norm("v")} v FROM ({_source(p_part, p, confirmed)}) WHERE v IS NOT NULL),
             ranked AS (SELECT v, (row_number() OVER (ORDER BY TRY_CAST(v AS DOUBLE) NULLS LAST, v) - 0.5)
                               / count(*) OVER () r FROM pv),
             hit AS (SELECT ranked.r FROM fv JOIN ranked USING (v)),
             cdf AS (SELECT r, row_number() OVER (ORDER BY r) / count(*) OVER () c FROM hit),
             ks AS (SELECT max(abs(c - r)) d FROM cdf)
        SELECT (SELECT count(*) FROM fv), (SELECT count(*) FROM pv), (SELECT count(*) FROM hit), (SELECT d FROM ks)"""
    f_distinct, p_distinct, hits, ks = con.execute(sql).fetchone()
    return {"sigma": round(hits / f_distinct, 6) if f_distinct else 0.0,
            "coverage": round(hits / p_distinct, 6) if p_distinct else 0.0,
            "randomness": round(1 - float(ks), 3) if ks is not None else 0.0,
            "from_distinct": f_distinct, "to_distinct": p_distinct}


def links(con, profiles: dict[str, list[dict]], keys: dict[str, list[list[str]]], parts: dict[str, Part],
          confirmed: dict) -> list[dict]:
    """Every column F that points at a single-column key P of another (or the same) part."""
    found = []
    targets = [(p_part, k[0]) for p_part, ks in keys.items() for k in ks if len(k) == 1]
    for f_part, columns in profiles.items():
        for f in columns:
            if f["structure"] or f["distinct"] < 2 or f["type"] in FLOATS | {"BOOLEAN"} \
                    or f.get("tokens", 0) > 2.0:
                continue
            for p_part, p_name in targets:
                if (f_part, f["name"]) == (p_part, p_name):
                    continue
                p = next(c for c in profiles[p_part] if c["name"] == p_name)
                if not _compatible(f, p):
                    continue
                if parts[p_part].scan == "full" and f["distinct"] > p["distinct"] / THETA:
                    continue
                measured = inclusion(con, f_part, f["name"], p_part, p_name, confirmed,
                                     as_number=is_integer(f) != is_integer(p))
                if measured["sigma"] < THETA:
                    continue
                named = name_similarity(f_part, f["name"], p_part, p_name)
                # A dense counter (1..n) contains every small number: such a link must be named alike.
                if measured["randomness"] < RANDOMNESS and named < 0.6:
                    continue
                if dense_sequence(p) and named < 0.6 and measured["randomness"] < 0.9:
                    continue
                # A part's own counter key (1..n) named for its own part, inside another part's key
                # (category ids 1..4 among product ids), is a coincidence of counting. A key named for
                # the other part (an extension table's person_id → person) is a link.
                if [f["name"]] in keys.get(f_part, []) and dense_sequence(f) \
                        and _names(f_part, f["name"]) and not _names_other(p_part, f_part, f["name"]):
                    continue
                f_unique = f["unique"] == 1.0 and f["fill"] == 1.0
                found.append({
                    "from": {"part": f_part, "columns": [f["name"]]},
                    "to": {"part": p_part, "columns": [p_name]},
                    "inclusion": measured["sigma"],
                    "cardinality": "1:1" if f_unique else "N:1",
                    "evidence": {"test": "inclusion+rostin+zhang", "coverage": measured["coverage"],
                                 "randomness": measured["randomness"], "name_similarity": named,
                                 "score": round((measured["sigma"] + measured["randomness"] + named) / 3, 3),
                                 "scan": "full" if parts[p_part].scan == "full" or p_name in confirmed.get(p_part, {})
                                 else "sampled"},
                })
    return _best_per_column(found)


def _best_per_column(found: list[dict]) -> list[dict]:
    """A column that points at several keys keeps the best-scored one, plus any equally named."""
    best: dict[tuple, dict] = {}
    for link in found:
        source = (link["from"]["part"], link["from"]["columns"][0])
        if source not in best or link["evidence"]["score"] > best[source]["evidence"]["score"]:
            best[source] = link
    return sorted(best.values(), key=lambda l: (l["from"]["part"], l["from"]["columns"]))


def composite_links(con, profiles: dict[str, list[dict]], keys: dict[str, list[list[str]]]) -> list[dict]:
    """A part holding every column of another part's composite key, by name."""
    found = []
    for p_part, ks in keys.items():
        for key in [k for k in ks if len(k) > 1]:
            for f_part, columns in profiles.items():
                if f_part == p_part or not set(key) <= {c["name"] for c in columns}:
                    continue
                cols = ", ".join(map(sql_name, key))
                text = ", ".join(f"CAST({sql_name(c)} AS VARCHAR)" for c in key)  # one part reads a column as a number, another as text
                f_rows, hits = con.execute(
                    f"SELECT count(*), count(*) FILTER (WHERE ({text}) IN (SELECT ({text}) FROM {sql_name(p_part)})) "
                    f"FROM (SELECT DISTINCT {cols} FROM {sql_name(f_part)})").fetchone()
                sigma = hits / f_rows if f_rows else 0.0
                if sigma < THETA:
                    continue
                unique = con.execute(f"SELECT count(*) = count(DISTINCT ({cols})) FROM {sql_name(f_part)}").fetchone()[0]
                found.append({"from": {"part": f_part, "columns": key}, "to": {"part": p_part, "columns": key},
                              "inclusion": round(sigma, 6), "cardinality": "1:1" if unique else "N:1",
                              "evidence": {"test": "composite inclusion, same names", "scan": "full"}})
    return found


def child_links(parts: dict[str, Part]) -> list[dict]:
    """A child part made from a list points at its parent row: always N:1, always complete."""
    return [{"from": {"part": name, "columns": [PARENT]}, "to": {"part": part.parent, "columns": [ROW]},
             "inclusion": 1.0, "cardinality": "N:1",
             "evidence": {"test": "nested list in the parent record", "scan": part.scan}}
            for name, part in sorted(parts.items()) if part.parent]


def plain_values(columns: list[dict]) -> bool:
    """A child part made from a list of plain values (its one data column is `value`)."""
    return [c["name"] for c in columns if not c["structure"]] == ["value"]


def unique_within_parent(con, part: str, columns: list[dict]) -> str | None:
    """A column of a child part whose values never repeat inside one parent record."""
    rows = columns[0]["rows"] if columns else 0
    for c in sorted(_candidates(columns), key=lambda c: -c["distinct"]):
        distinct = con.execute(f"SELECT count(*) FROM (SELECT DISTINCT {PARENT}, {sql_name(c['name'])} "
                               f"FROM {sql_name(part)})").fetchone()[0]
        if distinct == rows:
            return c["name"]
    return None


def choose_record_key(part: str, keys: list[list[str]], columns: list[dict], incoming: list[dict],
                      parent_key: list[str] | None, within: str | None = None, name: dict | None = None) -> dict:
    """The record key: a found key the other parts point at, else a designed one."""
    pointed = {tuple(l["to"]["columns"]) for l in incoming if l["to"]["part"] == part}
    order = {c["name"]: i for i, c in enumerate(columns)}

    def rank(key):
        named = any(w in {"id", "key", "code", "number", "no"} for c in key for w in words(c))
        return (len(key), -(tuple(key) in pointed), -named, [order.get(c, 0) for c in key])

    if keys:
        best = min(keys, key=rank)
        return {"columns": best, "found": True, "design": None, "rule": None,
                "alternatives": [k for k in keys if k != best]}
    if parent_key is not None and within:
        return {"columns": [*parent_key, within], "found": True, "design": None,
                "rule": f"{within} is unique within each parent record; with the parent's key it is unique",
                "alternatives": []}
    if parent_key is not None:
        return {"columns": [*parent_key, POSITION], "found": False, "design": "natural_composite",
                "rule": "the parent's record key plus the place in its list", "alternatives": []}
    if name is not None:
        from .names import NORMALIZATION
        return {"columns": ["record_id"], "found": False, "design": "surrogate", "basis": [name["column"]],
                "rule": f"a durable id given when a record first appears, kept in a key map looked up by "
                        f"sha256(part, 0x1F, normalized {name['column']}); a rename or variant is kept as an alias of "
                        f"the same id, so the key never changes (operator: same record: durable key). "
                        f"{NORMALIZATION}",
                "alternatives": [], "evidence_extra": name["evidence"]}
    usable = [c["name"] for c in _candidates(columns)]
    return {"columns": ["record_id"], "found": False, "design": "surrogate",
            "rule": "a durable id given when a record first appears and kept in a key map, so it never changes; "
                    f"the operator chooses which columns identify a record (candidates: {', '.join(usable) or 'none'})",
            "alternatives": []}


def _as_text(e: str) -> str:
    """A key value as text, digits compared as numbers (`0001750` and 1750 are one), as `inclusion` does."""
    text = f"trim(CAST({e} AS VARCHAR))"
    return f"coalesce(CAST(TRY_CAST({text} AS HUGEINT) AS VARCHAR), {text})"


def pairing(con, a_part: str, a: str, b_part: str, b: str, on: list[tuple[str, str]] | None = None) -> dict:
    """How two identifiers of one entity pair, counted over distinct (A, B) pairs, blanks and stand-ins
    left out: A's values with one B, with several, with none; B's values with several A (a matching
    rule on B would merge those A); pairs one to one both ways; and pairs where one value holds the
    other.

    `on`: B sits in another part that links to A's part by these (B-part column, A-part column)
    pairs, so a row of B's part pairs with the A-part row it links to. Counts only, never values."""
    a_col = f"a_rows.{sql_name(a)}"
    b_col = f"{'b_rows' if on else 'a_rows'}.{sql_name(b)}"
    source = f"{sql_name(a_part)} a_rows" if not on else (
        f"{sql_name(b_part)} b_rows JOIN {sql_name(a_part)} a_rows ON "
        + " AND ".join(f"{_as_text(f'b_rows.{sql_name(f)}')} = {_as_text(f'a_rows.{sql_name(t)}')}" for f, t in on))
    sql = f"""
        WITH pairs AS (SELECT DISTINCT trim(CAST({a_col} AS VARCHAR)) a, trim(CAST({b_col} AS VARCHAR)) b
                       FROM {source} WHERE {real_value_sql(a_col)} AND {real_value_sql(b_col)}),
             a_all AS (SELECT DISTINCT trim(CAST({sql_name(a)} AS VARCHAR)) a FROM {sql_name(a_part)}
                       WHERE {real_value_sql(sql_name(a))}),
             per_a AS (SELECT a, count(*) n FROM pairs GROUP BY a),
             per_b AS (SELECT b, count(*) n FROM pairs GROUP BY b)
        SELECT (SELECT count(*) FROM a_all), (SELECT count(*) FROM per_b), (SELECT count(*) FROM pairs),
               (SELECT count(*) FROM per_a WHERE n = 1), (SELECT count(*) FROM per_a WHERE n > 1),
               (SELECT count(*) FROM a_all WHERE NOT EXISTS (SELECT 1 FROM per_a WHERE per_a.a = a_all.a)),
               (SELECT count(*) FROM per_b WHERE n > 1),
               (SELECT count(*) FROM pairs JOIN per_a USING (a) JOIN per_b USING (b) WHERE per_a.n = 1 AND per_b.n = 1),
               (SELECT count(*) FROM pairs WHERE strpos(b, a) > 0 OR strpos(a, b) > 0)"""
    (a_values, b_values, distinct_pairs, a_one, a_several, a_none, b_several, one_to_one,
     contained) = con.execute(sql).fetchone()
    return {"with": b, **({"part": b_part, "via": [{"from": f, "to": t} for f, t in on]} if on else {}),
            "a_values": a_values, "b_values": b_values, "distinct_pairs": distinct_pairs,
            "a_with_one_b": a_one, "a_with_several_b": a_several, "a_without_b": a_none,
            "b_with_several_a": b_several, "one_to_one": one_to_one, "one_holds_the_other": contained}
