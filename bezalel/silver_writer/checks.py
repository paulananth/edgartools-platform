"""A silver table's data quality checks, run on each delivery as it lands
(rebuild priorities ticket 105).

A spec may list `dq_checks`. Each names its `id`, its `check` and the columns it
reads, why it exists (`why`), and what a failure does (`on_fail`):
- `flag`: the row lands, and the landing report counts it under the check's id, so nothing is lost;
- `exception`: the row is not landed, and the landing report counts it.

The checks:
- `identifier`: a column's value is a declared identifier type
  (`rules/identifiers/<type>.yaml`): its shape, stand-ins and check digit;
- `in_set`: a column's value is one of the listed values;
- `one_value`: rows sharing a value of `per` hold one value of `column`
  (a level of a hierarchy has one parent). Within the delivery, a row is
  flagged when its value is not the group's most common one; when two values
  are equally common, every row of the group is. It holds only within one
  delivery: split a part into several deliveries and each is checked alone;
- `not_after`: `column` is not after `later` (a start is not after its end); both
  columns are `DATE`, `TIMESTAMP` or `BIGINT` of one type; an empty value passes;
- `reason_if_empty`: `column` is empty exactly when `reason` (a `VARCHAR` column)
  is filled: an empty value with no reason, and a value beside a reason, both fail
  (ticket 175; a blank reason is none). It is the one check that reads an empty value;
- `parts_sum`: the `parts` (two or more number columns) add up to `total` (a whole number or a decimal in text),
  give or take `tolerance` (the same, not below zero: a filer's rounding is not a breach). An empty part counts as
  nothing, and a row whose parts are all empty or all zero passes: nothing was split;
- `at_least` and `at_most`: `column` (a number column) is not below `minimum`, or not above `maximum` (a whole number
  or a decimal in text);
- `not_null`: `column` (a column that may be empty) is filled. It is the second check that reads an empty value;
  a column that cannot be empty already refuses one, so the check is refused there;
- `unique`: the `columns` (one or more) never repeat a combination within the delivery; the first row of a
  combination passes and each later one fails; a row with an empty part passes. Columns that are the table's
  whole key already hold it, so the check is refused there;
- `pattern`: `column` (a `VARCHAR` column) matches the whole of `regex`, a regular expression that compiles.
`in_set` reads a text column (`VARCHAR`, listed values are text) or a `BIGINT`
column (listed values are whole numbers; every integer is `BIGINT`), compared as delivered; no check reads a
nested column. An empty value passes every check but `reason_if_empty` and `not_null`: whether a column may be empty
is its `nullable`. A snapshot table takes no `exception` check: a row kept
out of its delivery would be deleted from the table.

The landing report gives, for each check, the rows that failed it (a row
may fail several), and the rows flagged and refused in all.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
import re
from typing import Callable, NamedTuple

from bezalel.control_contract import Blocked

ON_FAIL = ("flag", "exception")
ORDERED = ("DATE", "TIMESTAMP", "BIGINT")  # the types `not_after` compares
TEXT, WHOLE = "VARCHAR", "BIGINT"  # the types `in_set` reads: text, or a whole number (every integer is BIGINT)


def _number(logical: str) -> bool:
    """A column of whole numbers or exact decimals, the columns `parts_sum` and `at_least` read."""
    return logical == WHOLE or logical.upper().replace(" ", "").startswith("DECIMAL(")


def _bound(item: dict, key: str) -> Decimal:
    """A check's whole number or decimal in text (never a float), refused with Blocked when it is neither."""
    value = item[key]
    if type(value) is int or isinstance(value, str):
        try:
            found = Decimal(value)
            if found.is_finite():
                return found
        except InvalidOperation:
            pass
    raise Blocked(f"Check {item['id']}: {key} is a whole number or a decimal in text, not {value!r}")


def check(spec: dict, names: list[str]) -> None:
    """A spec's checks, refused with Blocked unless each can run on its columns."""
    from .spec import silver_type  # spec.py checks a spec through this module

    seen = set()
    types = {c["name"]: c["type"] for c in spec["columns"]}
    keys = "; ".join(f"{name}: {', '.join(sorted(found.arguments))}" for name, found in TEST_TYPES.items())
    for item in spec.get("dq_checks") or []:
        test_type = item.get("check") if isinstance(item, dict) else None
        if test_type not in TEST_TYPES or set(item) != TEST_TYPES[test_type].arguments | {"id", "check", "why", "on_fail"}:
            raise Blocked(f"A silver check is one of {sorted(TEST_TYPES)} with id, why, on_fail and its own keys "
                          f"({keys}): {item!r}")
        if not isinstance(item["id"], str) or not item["id"] or item["id"] in seen:
            raise Blocked(f"Each silver check has its own id: {item['id']!r}")
        seen.add(item["id"])
        if item["on_fail"] not in ON_FAIL:
            raise Blocked(f"Check {item['id']}: on_fail is one of {ON_FAIL}")
        if item["on_fail"] == "exception" and spec["load_mode"] == "snapshot":
            raise Blocked(f"Check {item['id']}: a snapshot table takes no exception check; "
                          "a row kept out of a delivery would be deleted")
        if not isinstance(item["why"], str) or not item["why"].strip():
            raise Blocked(f"Check {item['id']}: why is plain words")
        for role in ("column", "per", "later", "reason"):
            if role in item and item[role] not in names:
                raise Blocked(f"Check {item['id']}: {role} names a column of the spec: {item[role]!r}")
            if role in item and silver_type(types[item[role]]) == "json":
                raise Blocked(f"Check {item['id']}: {item[role]} holds nested values, which no check reads")
        TEST_TYPES[test_type].validate(item, spec, names, types)


def _column_in(item: dict, types: dict[str, str], allowed: tuple[str, ...], what: str) -> None:
    if types[item["column"]] not in allowed:
        raise Blocked(f"Check {item['id']}: {item['check']} reads {what}, not {item['column']} ({types[item['column']]})")


def _valid_in_set(item: dict, spec: dict, names: list[str], types: dict[str, str]) -> None:
    _column_in(item, types, (TEXT, WHOLE), f"a {TEXT} or a {WHOLE} column")
    kept = int if types[item["column"]] == WHOLE else str
    if not isinstance(item["values"], list) or not item["values"] or not all(type(v) is kept for v in item["values"]):
        raise Blocked(f"Check {item['id']}: values lists the allowed values, "
                      f"as {'whole numbers' if kept is int else 'text'} to match the column")


def _valid_one_value(item: dict, spec: dict, names: list[str], types: dict[str, str]) -> None:
    return None


def _valid_not_after(item: dict, spec: dict, names: list[str], types: dict[str, str]) -> None:
    first, second = types[item["column"]], types[item["later"]]
    if first != second or first not in ORDERED:
        raise Blocked(f"Check {item['id']}: not_after reads two columns of the same type, a date, timestamp or "
                      f"whole-number type, not {item['column']} ({first}) and {item['later']} ({second})")


def _valid_reason_if_empty(item: dict, spec: dict, names: list[str], types: dict[str, str]) -> None:
    if types[item["reason"]] != TEXT:
        raise Blocked(f"Check {item['id']}: the reason column {item['reason']} is {TEXT}, not {types[item['reason']]}")


def _valid_identifier(item: dict, spec: dict, names: list[str], types: dict[str, str]) -> None:
    from bezalel.mdm.identifier_types import TYPES

    if item["type"] not in TYPES:
        raise Blocked(f"Check {item['id']}: no identifier type {item['type']!r} in rules/identifiers")


def _valid_parts_sum(item: dict, spec: dict, names: list[str], types: dict[str, str]) -> None:
    parts = item["parts"]
    if not isinstance(parts, list) or len(parts) < 2:
        raise Blocked(f"Check {item['id']}: parts lists at least two columns")
    if len(set(parts)) != len(parts):
        raise Blocked(f"Check {item['id']}: parts names a column twice")
    for part in parts:
        if part not in names:
            raise Blocked(f"Check {item['id']}: parts names a column of the spec: {part!r}")
        if not _number(types[part]):
            raise Blocked(f"Check {item['id']}: parts reads number columns, not {part} ({types[part]})")
    _bound(item, "total")
    if _bound(item, "tolerance") < 0:
        raise Blocked(f"Check {item['id']}: tolerance is not below zero")


def _valid_bound(key: str) -> Callable:
    def valid(item: dict, spec: dict, names: list[str], types: dict[str, str]) -> None:
        _bound(item, key)
        if not _number(types[item["column"]]):
            raise Blocked(f"Check {item['id']}: {item['check']} reads a number column, not {item['column']} "
                          f"({types[item['column']]})")
    return valid


def _valid_not_null(item: dict, spec: dict, names: list[str], types: dict[str, str]) -> None:
    held = next(c for c in spec["columns"] if c["name"] == item["column"])
    if not held.get("nullable", True):
        raise Blocked(f"Check {item['id']}: {item['column']} cannot be empty, so the table already refuses an empty "
                      "value and the check would only restate that")


def _valid_unique(item: dict, spec: dict, names: list[str], types: dict[str, str]) -> None:
    columns = item["columns"]
    if not isinstance(columns, list) or not columns:
        raise Blocked(f"Check {item['id']}: columns lists one or more columns")
    if len(set(columns)) != len(columns):
        raise Blocked(f"Check {item['id']}: columns names a column twice")
    for column in columns:
        if column not in names:
            raise Blocked(f"Check {item['id']}: columns names a column of the spec: {column!r}")
    if set(columns) == set(spec.get("key") or []):
        raise Blocked(f"Check {item['id']}: columns are the table's whole key, which the table already holds unique")


def _valid_pattern(item: dict, spec: dict, names: list[str], types: dict[str, str]) -> None:
    _column_in(item, types, (TEXT,), f"a {TEXT} column")
    try:
        re.compile(item["regex"])
    except (re.error, TypeError):
        raise Blocked(f"Check {item['id']}: regex is a regular expression that compiles, not {item['regex']!r}") from None


def run(spec: dict, rows: list[dict]) -> tuple[list[dict], dict]:
    """The delivery's rows without the rows an exception refuses, and the count of rows each check flagged or refused."""
    checks = spec.get("dq_checks") or []
    if not checks:
        return rows, {}
    failed: list[list[str]] = [[] for _ in rows]
    counts: dict[str, int] = {}
    for item in checks:
        fails = TEST_TYPES[item["check"]].fails(item, rows)
        counts[item["id"]] = len(fails)
        for number in fails:
            failed[number].append(item["id"])
    refusing = {c["id"] for c in checks if c["on_fail"] == "exception"}
    refused_rows = [bool(refusing.intersection(ids)) for ids in failed]
    kept = [row for row, gone in zip(rows, refused_rows) if not gone]
    flagged = sum(1 for ids, gone in zip(failed, refused_rows) if ids and not gone)
    report = {"checks": {c["id"]: {"on_fail": c["on_fail"], "rows_failed": counts[c["id"]]} for c in checks},
              "rows_checked": len(rows), "rows_flagged": flagged, "rows_refused": sum(refused_rows)}
    return kept, report


def _identifier(item: dict, rows: list[dict]) -> list[int]:
    from bezalel.mdm.identifier_types import TYPES

    kind = TYPES[item["type"]]
    return [n for n, row in enumerate(rows) if not _empty(row.get(item["column"]))
            and kind.refusal(row[item["column"]])[1] is not None]


def _in_set(item: dict, rows: list[dict]) -> list[int]:
    allowed = set(item["values"])
    return [n for n, row in enumerate(rows) if not _empty(row.get(item["column"])) and row[item["column"]] not in allowed]


def _one_value(item: dict, rows: list[dict]) -> list[int]:
    groups: dict[object, list[int]] = defaultdict(list)
    for n, row in enumerate(rows):
        if not _empty(row.get(item["per"])) and not _empty(row.get(item["column"])):
            groups[row[item["per"]]].append(n)
    out = []
    for members in groups.values():
        values = Counter(rows[n][item["column"]] for n in members)
        if len(values) < 2:
            continue
        (top, most), (_, second) = values.most_common(2)
        out += members if most == second else [n for n in members if rows[n][item["column"]] != top]
    return sorted(out)


def _not_after(item: dict, rows: list[dict]) -> list[int]:
    out = []
    for n, row in enumerate(rows):
        first, second = row.get(item["column"]), row.get(item["later"])
        if _empty(first) or _empty(second):
            continue
        if type(first) is not type(second):  # a date delivered as text beside a date: compare their ISO forms
            first, second = str(first), str(second)
        if first > second:
            out.append(n)
    return out


def _reason_if_empty(item: dict, rows: list[dict]) -> list[int]:
    return [n for n, row in enumerate(rows) if _empty(row.get(item["column"])) == _empty(row.get(item["reason"]))]


def _decimal(value) -> Decimal:
    return value if isinstance(value, Decimal) else Decimal(str(value).strip())


def _parts_sum_fails(item: dict, rows: list[dict]) -> list[int]:
    total, tolerance = _bound(item, "total"), _bound(item, "tolerance")
    out = []
    for n, row in enumerate(rows):
        parts = [_decimal(row[p]) for p in item["parts"] if not _empty(row.get(p))]
        if any(parts) and abs(sum(parts) - total) > tolerance:
            out.append(n)
    return out


def _at_least(item: dict, rows: list[dict]) -> list[int]:
    floor = _bound(item, "minimum")
    return [n for n, row in enumerate(rows) if not _empty(row.get(item["column"])) and _decimal(row[item["column"]]) < floor]


def _at_most(item: dict, rows: list[dict]) -> list[int]:
    ceiling = _bound(item, "maximum")
    return [n for n, row in enumerate(rows) if not _empty(row.get(item["column"])) and _decimal(row[item["column"]]) > ceiling]


def _not_null(item: dict, rows: list[dict]) -> list[int]:
    return [n for n, row in enumerate(rows) if _empty(row.get(item["column"]))]


def _unique(item: dict, rows: list[dict]) -> list[int]:
    seen, out = set(), []
    for n, row in enumerate(rows):
        combination = tuple(row.get(column) for column in item["columns"])
        if any(_empty(part) for part in combination):
            continue
        if combination in seen:
            out.append(n)
        seen.add(combination)
    return out


def _pattern(item: dict, rows: list[dict]) -> list[int]:
    found = re.compile(item["regex"])
    return [n for n, row in enumerate(rows)
            if not _empty(row.get(item["column"])) and not found.fullmatch(str(row[item["column"]]))]


def _empty(value) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


class TestType(NamedTuple):
    """One test type: the keys it takes beside id, check, why and on_fail; what refuses it on a spec; and the rows it fails."""
    arguments: frozenset
    validate: Callable[[dict, dict, list[str], dict[str, str]], None]
    fails: Callable[[dict, list[dict]], list[int]]


TEST_TYPES: dict[str, TestType] = {
    "identifier": TestType(frozenset({"column", "type"}), _valid_identifier, _identifier),
    "in_set": TestType(frozenset({"column", "values"}), _valid_in_set, _in_set),
    "one_value": TestType(frozenset({"column", "per"}), _valid_one_value, _one_value),
    "not_after": TestType(frozenset({"column", "later"}), _valid_not_after, _not_after),
    "reason_if_empty": TestType(frozenset({"column", "reason"}), _valid_reason_if_empty, _reason_if_empty),
    "parts_sum": TestType(frozenset({"parts", "total", "tolerance"}), _valid_parts_sum, _parts_sum_fails),
    "at_least": TestType(frozenset({"column", "minimum"}), _valid_bound("minimum"), _at_least),
    "at_most": TestType(frozenset({"column", "maximum"}), _valid_bound("maximum"), _at_most),
    "not_null": TestType(frozenset({"column"}), _valid_not_null, _not_null),
    "unique": TestType(frozenset({"columns"}), _valid_unique, _unique),
    "pattern": TestType(frozenset({"column", "regex"}), _valid_pattern, _pattern),
}
