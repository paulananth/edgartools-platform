"""Column profile of one part: exact counts, shapes, lengths and top values.

Queries group and order by position, never by an alias a data column could shadow.

Uniqueness and distinct counts are exact (`count(DISTINCT ...)`), never the
approximate counts of DuckDB's SUMMARIZE.
"""

from __future__ import annotations

import duckdb

from . import date_formats
from .identifiers import stand_in_sql
from .inputs import PARENT, POSITION, ROW, sql_name

STRUCTURE = (ROW, PARENT, POSITION)  # columns the input step adds
INTEGERS = {"TINYINT", "SMALLINT", "INTEGER", "BIGINT", "HUGEINT", "UBIGINT", "UINTEGER", "USMALLINT", "UTINYINT"}
FLOATS = {"DOUBLE", "FLOAT"}
TEMPORAL = {"DATE", "TIMESTAMP", "TIMESTAMP WITH TIME ZONE"}
TOP = 5
QUANTILES = 20  # a number's or date's distribution: 21 points, 0%, 5%, ..., 100%
CATEGORIES = 200  # a code's distribution: the shares of its 200 commonest values, the rest as "other"


def shape(expression: str) -> str:
    """SQL for a value's character-class shape: A upper, a lower, 9 digit, others kept."""
    return (f"regexp_replace(regexp_replace(regexp_replace({expression}, '[A-Z]', 'A', 'g'), "
            "'[a-z]', 'a', 'g'), '[0-9]', '9', 'g')")


def pattern(shape_expression: str) -> str:
    """SQL for a shape's pattern: each run of one class collapsed (`9-99999` and
    `9-999` are both `9-9`)."""
    return f"regexp_replace(regexp_replace(regexp_replace({shape_expression}, '9+', '9', 'g'), 'A+', 'A', 'g'), 'a+', 'a', 'g')"


SEPARATORS = "-/_:"  # a pattern holding one may be a number issued under a prefix
_PREFIX = f"^[^{SEPARATORS}]*"  # the text before the first separator ("-" first in the class, so literal)
# A separated value in a date or a time is never an identifier.
TIME_FORMATS = ["%H:%M", "%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"]


def columns(con: duckdb.DuckDBPyConnection, part: str) -> list[dict]:
    """One profile per column of `part`, in table order."""
    described = con.execute(f"DESCRIBE {sql_name(part)}").fetchall()
    rows = con.execute(f"SELECT count(*) FROM {sql_name(part)}").fetchone()[0]
    return [column(con, part, name, kind, rows) for name, kind, *_ in described]


def column(con, part: str, name: str, kind: str, rows: int) -> dict:
    c, t = sql_name(name), sql_name(part)
    text = f"CAST({c} AS VARCHAR)"
    nested = kind.endswith("]") or kind.startswith(("STRUCT", "MAP", "JSON"))
    if nested:
        text = f"CAST(to_json({c}) AS VARCHAR)"
    non_null, distinct, min_len, max_len = con.execute(
        f"SELECT count({c}), count(DISTINCT {text}), min(length({text})), max(length({text})) FROM {t}").fetchone()
    profile = {
        "name": name, "type": kind, "rows": rows, "non_null": non_null,
        "fill": round(non_null / rows, 6) if rows else 0.0,
        "distinct": distinct,
        "unique": round(distinct / non_null, 6) if non_null else 0.0,
        "min_length": min_len, "max_length": max_len,
        "structure": name in STRUCTURE,
    }
    if not non_null:
        return {**profile, "top": [], "shape": None, "shape_share": 0.0, "length_share": 0.0, "tokens": 0.0,
                "pattern": None, "pattern_share": 0.0}
    # Shape, length and pattern are measured over real values: an identifier column's stand-ins for
    # "no value" ("N/A", "000000000") are counted apart and do not make it look like two formats.
    stand_ins = con.execute(f"SELECT count(*) FROM {t} WHERE {c} IS NOT NULL AND {stand_in_sql(text)}").fetchone()[0] \
        if kind == "VARCHAR" else 0  # a number is a value, never a stand-in
    real = f"{c} IS NOT NULL AND NOT {stand_in_sql(text)}" if stand_ins else f"{c} IS NOT NULL"
    measured = non_null - stand_ins
    if not measured:
        return {**profile, "top": [], "shape": None, "shape_share": 0.0, "length_share": 0.0, "tokens": 0.0,
                "pattern": None, "pattern_share": 0.0, "stand_in_rows": stand_ins}
    # The pattern comes from the shapes' counts, not another pass over the rows.
    modal_shape, shape_count, modal_pattern, pattern_count = con.execute(
        f"WITH s AS (SELECT {shape(text)} AS s, count(*) AS n FROM {t} WHERE {real} GROUP BY 1), "
        f"p AS (SELECT {pattern('s')} AS p, sum(n) AS n FROM s GROUP BY 1) "
        "SELECT * FROM (SELECT s, n FROM s ORDER BY n DESC, s LIMIT 1), (SELECT p, n FROM p ORDER BY n DESC, p LIMIT 1)"
    ).fetchone()
    length_count = con.execute(
        f"SELECT count(*) FROM {t} WHERE {real} GROUP BY length({text}) ORDER BY 1 DESC LIMIT 1").fetchone()[0]
    tokens = con.execute(
        f"SELECT avg(len(string_split(trim({text}), ' '))) FROM {t} WHERE {c} IS NOT NULL").fetchone()[0]
    top = con.execute(
        f"SELECT {text}, count(*) FROM {t} WHERE {c} IS NOT NULL GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT {TOP}").fetchall()
    profile.update({
        "shape": modal_shape, "shape_share": round(shape_count / measured, 6),
        "length_share": round(length_count / measured, 6),
        "pattern": modal_pattern, "pattern_share": round(pattern_count / measured, 6),
        "stand_in_rows": stand_ins,
        "tokens": round(float(tokens), 3),
        "top": [{"value": v, "rows": n} for v, n in top],
    })
    if kind == "VARCHAR" and pattern_count >= 0.99 * measured and any(s in modal_pattern for s in SEPARATORS):
        # A separated pattern: is the part before the first separator one prefix, and is
        # the value a date or a time written without padding?
        prefix_count, dated = con.execute(
            f"SELECT (SELECT count(*) FROM {t} WHERE {real} GROUP BY regexp_extract({text}, '{_PREFIX}') "
            f"ORDER BY 1 DESC LIMIT 1), (SELECT count(try_strptime({text}, {date_formats.candidates(name) + TIME_FORMATS})) FROM {t})").fetchone()
        profile.update({"prefix_share": round(prefix_count / measured, 6), "pattern_temporal_share": round(dated / measured, 6)})
    if kind == "VARCHAR" or (kind in INTEGERS and date_formats.named_date(name)):
        profile.update(_written_dates(con, t, text, real, measured, name))
    if kind == "VARCHAR" and (modal_shape or "").startswith("9999-99-99"):
        # Dates written in more than one format: count what reads as a timestamp at all.
        converts = con.execute(f"SELECT count(TRY_CAST({c} AS TIMESTAMP)) FROM {t}").fetchone()[0]
        profile["temporal_share"] = round(converts / non_null, 6)
        zoned = con.execute(f"SELECT count(*) FILTER (WHERE regexp_matches({c}, ':[0-9]{{2}}.*(Z|[+-][0-9]{{2}}:?[0-9]{{2}})$')) "
                            f"FROM {t}").fetchone()[0]
        profile["zoned_share"] = round(zoned / non_null, 6)
    if kind in INTEGERS | FLOATS | TEMPORAL or kind.startswith("DECIMAL"):
        low, high = con.execute(f"SELECT CAST(min({c}) AS VARCHAR), CAST(max({c}) AS VARCHAR) FROM {t}").fetchone()
        profile.update({"min": low, "max": high})
    if kind in INTEGERS | FLOATS or kind.startswith("DECIMAL"):
        zeros, negatives = con.execute(
            f"SELECT count(*) FILTER (WHERE {c} = 0), count(*) FILTER (WHERE {c} < 0) FROM {t}").fetchone()
        profile.update({"zero_rows": zeros, "negative_rows": negatives})
        if kind in FLOATS or kind.startswith("DECIMAL"):
            places = con.execute(
                f"SELECT max(length(split_part(rtrim(rtrim(CAST({c} AS VARCHAR), '0'), '.'), '.', 2))) "
                f"FROM {t} WHERE {c} IS NOT NULL AND position('.' IN CAST({c} AS VARCHAR)) > 0").fetchone()[0]
            profile["decimal_places"] = int(places or 0)
    return profile


def _written_dates(con, t: str, text: str, real: str, measured: int, name: str) -> dict:
    """The formats a text column's values are written in, when every value is a date."""
    forms = date_formats.candidates(name)

    def read(some: list[str]) -> str:  # whether a value is a date in one of these, or in ISO
        return "(" + " OR ".join(f"year(try_strptime({text}, '{f}')) >= 1000" for f in some) + \
            f" OR regexp_matches({text}, '{date_formats.ISO_TIME.pattern}'))"

    # One value first: a column that is not dates costs one row, not a pass.
    probe = f"(SELECT * FROM {t} WHERE {real} LIMIT 1)"
    if not con.execute(f"SELECT count(*) FILTER (WHERE {read(forms)}) FROM {probe}").fetchone()[0]:
        return {}
    if con.execute(f"SELECT count(*) FILTER (WHERE {read(forms)}) FROM {t} WHERE {real}").fetchone()[0] != measured:
        return {}
    counts = con.execute("SELECT " + ", ".join(
        f"count(*) FILTER (WHERE year(try_strptime({text}, '{f}')) >= 1000), "
        f"min(year(try_strptime({text}, '{f}'))) FILTER (WHERE {date_formats.real_year_sql(text, f)}), "
        f"max(year(try_strptime({text}, '{f}'))) FILTER (WHERE {date_formats.real_year_sql(text, f)})" for f in forms)
        + f" FROM {t} WHERE {real}").fetchone()
    used = {f: counts[3 * i + 1:3 * i + 3] for i, f in enumerate(forms) if counts[3 * i]}
    if not used:  # ISO with a time alone
        return {}
    orders = [o for o in ("DMY", "MDY") if con.execute(
        f"SELECT count(*) FILTER (WHERE {read([f for f in used if date_formats.order(f) in (None, o)] or ['%Y-%m-%d'])}) "
        f"FROM {t} WHERE {real}").fetchone()[0] == measured]
    years = [int(y) for first_last in used.values() for y in first_last if y is not None]
    return {"date_formats": list(used), "date_orders": orders, "date_years": (min(years), max(years)) if years else None}


def settle_dates(parts: list[list[dict]]) -> None:
    """Settle each date column's doubt by the other dates of its part, then of the whole input."""
    def evidence(c: dict) -> dict | None:
        if "date_formats" in c:
            return {"formats": c["date_formats"], "orders": c["date_orders"], "years": c["date_years"]}
        if c["type"] in TEMPORAL and c.get("min"):  # typed by its file or its database: ISO
            years = [int(c[k][:4]) for k in ("min", "max") if c[k][:4].isdigit()]
            if len(years) == 2 and all(date_formats.real_year(y) for y in years):
                return {"formats": ["%Y-%m-%d"], "orders": [], "years": tuple(years)}
        return None

    dated = [[c for c in columns if evidence(c)] for columns in parts]
    everywhere = [(c, evidence(c)) for columns in dated for c in columns]
    settled = []
    for columns in dated:
        for c in columns:
            if "date_formats" not in c:
                continue
            formats, how, question = date_formats.settle(evidence(c), [evidence(o) for o in columns if o is not c])
            if question:
                formats, how, question = date_formats.settle(evidence(c), [e for o, e in everywhere if o is not c])
            settled.append((c, formats, how, question))
    for c, formats, how, question in settled:  # after every column is read, so evidence is never a guess's own
        c["date_formats"] = formats
        if how:
            c["date_settled_by"] = how
        if question:
            c["date_question"] = question


def logical_type(profile: dict) -> str:
    """The type a full read proves: text whose every value is a date (or a timestamp) is a date."""
    if profile.get("date_formats"):
        if any("%z" in f for f in profile["date_formats"]):
            return "TIMESTAMP WITH TIME ZONE"
        return "TIMESTAMP" if any(map(date_formats.has_time, profile["date_formats"])) else "DATE"
    if profile["type"] == "VARCHAR" and profile["shape_share"] == 1.0 and profile["fill"] > 0:
        if profile["shape"] == "9999-99-99":
            return "DATE"
        if profile["shape"] in {"9999-99-99A99:99:99", "9999-99-99 99:99:99"}:
            return "TIMESTAMP"
    if profile["type"] == "VARCHAR" and profile.get("temporal_share") == 1.0:
        # One column written with and without fractions of a second, or with a time zone.
        return "TIMESTAMP WITH TIME ZONE" if profile.get("zoned_share") == 1.0 else "TIMESTAMP"
    return profile["type"]


def is_integer(profile: dict) -> bool:
    return profile["type"] in INTEGERS


def is_temporal(profile: dict) -> bool:
    return profile["type"] in TEMPORAL or profile.get("temporal_share", 0) >= 0.99


def is_numeric(profile: dict) -> bool:
    return is_integer(profile) or profile["type"] in FLOATS or profile["type"].startswith("DECIMAL")


def is_text(profile: dict) -> bool:
    return profile["type"] == "VARCHAR"


def distribution(con, part: str, profile: dict, code: bool) -> dict | None:
    """What a column's values look like, for compare to measure drift against:
    a code's value shares (its commonest CATEGORIES values, the rest as other),
    or a number's or date's quantiles (dates as epoch seconds). None for any other column."""
    c, t = sql_name(profile["name"]), sql_name(part)
    if not profile["non_null"] or profile["structure"]:
        return None
    if code:
        text = f"CAST({c} AS VARCHAR)"
        rows = con.execute(f"SELECT {text}, count(*) FROM {t} WHERE {c} IS NOT NULL "
                           f"GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT {CATEGORIES}").fetchall()
        shares = {v: round(n / profile["non_null"], 6) for v, n in rows}
        return {"kind": "categories", "shares": shares,
                "other": round(max(0.0, 1 - sum(n for _, n in rows) / profile["non_null"]), 6)}
    if is_numeric(profile):
        value = f"CAST({c} AS DOUBLE)"
    elif profile["type"] == "TIMESTAMP WITH TIME ZONE":
        value = f"epoch({c})"  # its own instant, whatever the session's time zone
    elif is_temporal(profile):
        value = f"epoch(TRY_CAST({c} AS TIMESTAMP))"
    else:
        return None
    points = [i / QUANTILES for i in range(QUANTILES + 1)]
    found = con.execute(f"SELECT quantile_cont({value}, {points}) FROM {t} "
                        f"WHERE {value} IS NOT NULL AND isfinite({value})").fetchone()[0]
    return {"kind": "quantiles", "points": [round(float(q), 6) for q in found]} if found else None
