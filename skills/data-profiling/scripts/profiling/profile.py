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
# Formats a separated value may be a date or a time in; such a value is never an identifier.
DATE_FORMATS = ["%m/%d/%Y", "%d/%m/%Y", "%Y/%m/%d", "%Y-%m-%d", "%m-%d-%Y", "%d-%m-%Y", "%Y-%m-%dT%H:%M",
                "%Y-%m-%d %H:%M", "%H:%M", "%H:%M:%S", "%m/%d/%y", "%Y%m%d"]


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
            f"ORDER BY 1 DESC LIMIT 1), (SELECT count(try_strptime({text}, {DATE_FORMATS})) FROM {t})").fetchone()
        profile.update({"prefix_share": round(prefix_count / measured, 6), "pattern_temporal_share": round(dated / measured, 6)})
    if kind == "VARCHAR":
        profile.update(_written_dates(con, t, text, real, measured))
    if kind == "VARCHAR" and (modal_shape or "").startswith("9999-99-99"):
        # Dates written in more than one format: count what reads as a timestamp at all.
        converts = con.execute(f"SELECT count(TRY_CAST({c} AS TIMESTAMP)) FROM {t}").fetchone()[0]
        profile["temporal_share"] = round(converts / non_null, 6)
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


def _written_dates(con, t: str, text: str, real: str, measured: int) -> dict:
    """The formats a text column's values are written in, when every value is a date; ISO is judged by shape."""
    forms = [f for f in date_formats.FORMATS if f not in ("%Y-%m-%d", date_formats.EIGHT_DIGITS)]
    read = "coalesce(" + ", ".join(
        f"CASE WHEN year(try_strptime({text}, '{f}')) >= 1000 THEN 1 END" for f in forms) + ")"
    any_format = f"count(*) FILTER (WHERE {read} = 1 OR TRY_CAST({text} AS DATE) IS NOT NULL)"
    # One value first: a column that is not dates costs one row, not a pass.
    probe = f"(SELECT * FROM {t} WHERE {real} LIMIT 1)"
    if not con.execute(f"SELECT {any_format} FROM {probe}").fetchone()[0]:
        return {}
    if con.execute(f"SELECT {any_format} FROM {t} WHERE {real}").fetchone()[0] != measured:
        return {}
    counts = con.execute("SELECT " + ", ".join(
        f"count(*) FILTER (WHERE year(try_strptime({text}, '{f}')) >= 1000)" for f in forms)
        + f" FROM {t} WHERE {real}").fetchone()
    every = [f for f, n in zip(forms, counts) if n == measured]
    used = every or [f for f, n in zip(forms, counts) if n]
    if not used:  # ISO spellings alone
        return {}
    if len(every) == 1 and not date_formats.two_digit_year(every[0]):
        return {"date_formats": every}
    if len(every) > 1:
        doubt = f"every value reads as {' and as '.join(every)}: which is meant (day or month first)?"
    elif every:
        doubt = f"the year has two digits ({every[0]}): which century?"
    else:
        doubt = "the values are written in more than one format: which does the source document?"
    return {"date_formats": used, "date_question": doubt}


def logical_type(profile: dict) -> str:
    """The type a full read proves: text whose every value is a date (or a timestamp) is a date."""
    if profile["type"] == "VARCHAR" and profile.get("date_formats"):
        return "TIMESTAMP" if any(map(date_formats.has_time, profile["date_formats"])) else "DATE"
    if profile["type"] == "VARCHAR" and profile["shape_share"] == 1.0 and profile["fill"] > 0:
        if profile["shape"] == "9999-99-99":
            return "DATE"
        if profile["shape"] in {"9999-99-99A99:99:99", "9999-99-99 99:99:99"}:
            return "TIMESTAMP"
    if profile["type"] == "VARCHAR" and profile.get("temporal_share") == 1.0:
        return "TIMESTAMP"  # one column written with and without fractions of a second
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
