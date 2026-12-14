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
- `at_least`: `column` (a number column) is not below `minimum` (a whole number or a decimal in text).
`in_set` reads a text column (`VARCHAR`, listed values are text) or a `BIGINT`
column (listed values are whole numbers; every integer is `BIGINT`), compared as delivered; no check reads a
nested column. An empty value passes every check: whether a column may be empty
is its `nullable`. A snapshot table takes no `exception` check: a row kept
out of its delivery would be deleted from the table.

The landing report gives, for each check, the rows that failed it (a row
may fail several), and the rows flagged and refused in all.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from typing import Callable

from bezalel.control_contract import Blocked

ON_FAIL = ("flag", "exception")
# Each check and the keys it takes beside id, check, why and on_fail.
ARGUMENTS = {"identifier": {"column", "type"}, "in_set": {"column", "values"}, "one_value": {"column", "per"},
             "not_after": {"column", "later"}, "reason_if_empty": {"column", "reason"},
             "parts_sum": {"parts", "total", "tolerance"}, "at_least": {"column", "minimum"}}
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
    keys = "; ".join(f"{kind}: {', '.join(sorted(args))}" for kind, args in ARGUMENTS.items())
    for item in spec.get("dq_checks") or []:
        kind = item.get("check") if isinstance(item, dict) else None
        if kind not in ARGUMENTS or set(item) != ARGUMENTS[kind] | {"id", "check", "why", "on_fail"}:
            raise Blocked(f"A silver check is one of {sorted(ARGUMENTS)} with id, why, on_fail and its own keys "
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
        if kind == "parts_sum":
            _parts_sum(item, names, types)
        for role in ("column", "per", "later", "reason"):
            if role in item and item[role] not in names:
                raise Blocked(f"Check {item['id']}: {role} names a column of the spec: {item[role]!r}")
            if role in item and kind == "in_set" and types[item[role]] not in (TEXT, WHOLE):
                raise Blocked(f"Check {item['id']}: in_set reads a {TEXT} or a {WHOLE} column, not {item[role]} "
                              f"({types[item[role]]})")
            if role in item and silver_type(types[item[role]]) == "json":
                raise Blocked(f"Check {item['id']}: {item[role]} holds nested values, which no check reads")
        if kind == "not_after":
            first, second = types[item["column"]], types[item["later"]]
            if first != second or first not in ORDERED:
                raise Blocked(f"Check {item['id']}: not_after reads two columns of the same type, a date, timestamp or "
                              f"whole-number type, not {item['column']} ({first}) and {item['later']} ({second})")
        if kind == "at_least":
            _bound(item, "minimum")
            if not _number(types[item["column"]]):
                raise Blocked(f"Check {item['id']}: at_least reads a number column, not {item['column']} "
                              f"({types[item['column']]})")
        if kind == "reason_if_empty" and types[item["reason"]] != TEXT:
            raise Blocked(f"Check {item['id']}: the reason column {item['reason']} is {TEXT}, not {types[item['reason']]}")
        if kind == "identifier":
            from bezalel.mdm.identifier_types import TYPES

            if item["type"] not in TYPES:
                raise Blocked(f"Check {item['id']}: no identifier type {item['type']!r} in rules/identifiers")
        if kind == "in_set":
            whole = types.get(item["column"]) == WHOLE
            kept = int if whole else str
            if (not isinstance(item["values"], list) or not item["values"]
                    or not all(type(v) is kept for v in item["values"])):
                raise Blocked(f"Check {item['id']}: values lists the allowed values, "
                              f"as {'whole numbers' if whole else 'text'} to match the column")


def _parts_sum(item: dict, names: list[str], types: dict[str, str]) -> None:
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


def run(spec: dict, rows: list[dict]) -> tuple[list[dict], dict]:
    """The delivery's rows without the rows an exception refuses, and the count of rows each check flagged or refused."""
    checks = spec.get("dq_checks") or []
    if not checks:
        return rows, {}
    failed: list[list[str]] = [[] for _ in rows]
    counts: dict[str, int] = {}
    for item in checks:
        fails = _FAILS[item["check"]](item, rows)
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


def _empty(value) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


_FAILS: dict[str, Callable[[dict, list[dict]], list[int]]] = {
    "identifier": _identifier, "in_set": _in_set, "one_value": _one_value, "not_after": _not_after,
    "reason_if_empty": _reason_if_empty, "parts_sum": _parts_sum_fails, "at_least": _at_least}
