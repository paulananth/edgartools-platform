"""A silver table's data quality checks, run on each delivery as it lands
(rebuild priorities ticket 105).

A spec may list `dq_checks`. Each names its `id`, its `check` and the columns it
reads, why it exists (`why`), and what a failure does (`on_fail`):
- `flag`: the row lands, and the landing report counts it under the check's id, so nothing is lost;
- `exception`: the row is not landed, and the landing report counts it.

The checks:
- `identifier`: a column's value is a declared identifier type
  (`rules/identifiers/<type>.yaml`): its shape and check digit. `refused_as` (`format` or `checksum`) narrows the
  check to values refused for that reason, so a wrong shape and a wrong check digit are counted apart; `stand_ins`
  lists words the check passes (counted by `stand_in`);
- `stand_in`: `column` (a `VARCHAR` column) holds none of `values`, the words a filer writes for "no value";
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
- `out_of_scale`: in the series of rows that share `within` (columns; an empty one is a value of its own), in the order of
  `order` (a `BIGINT` column), a value of `column` (a number column) is not `times` (above 1) or more its two nearest
  values (`side: above`), nor they it (`side: below`): an amount filed in the wrong unit, K or KK. Sizes are compared,
  whatever the sign. An empty value, a zero and a row with an empty `order` are passed over. The nearest are the one
  before and the one after; `ends: true` also judges the first and the last value, by the two beside it. It holds
  within one delivery;
- `not_null`: `column` (a column that may be empty) is filled. It is the second check that reads an empty value;
  a column that cannot be empty already refuses one, so the check is refused there;
- `unique`: the `columns` (one or more) never repeat a combination within the delivery; the first row of a
  combination passes and each later one fails; a row with an empty part passes. Columns that are the table's
  whole key already hold it, so the check is refused there;
- `pattern`: `column` (a `VARCHAR` column) matches the whole of `regex`, a regular expression that compiles;
- `row_count`: the delivery holds from `minimum` to `maximum` rows (whole numbers). A delivery outside that fails every
  row of it. An empty delivery has no row to fail: whether a table may be empty is its `may_be_empty`;
- `newest`: the newest value of `column` (`DATE` or `TIMESTAMP`) is at most `days` (a whole number) before the
  delivery's date, which is the clock unless the caller passes one; otherwise every row of the delivery fails. A
  delivery with no value of the column passes (`not_null` reads that).
A check on the whole delivery (`row_count`, `newest`) takes `flag` only: it cannot keep one row out.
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
from datetime import date, datetime, time, timezone
from decimal import Decimal, InvalidOperation
import re
from typing import Callable, NamedTuple

from bezalel.control_contract import Blocked

ON_FAIL = ("flag", "exception")
ORDERED = ("DATE", "TIMESTAMP", "BIGINT")  # the types `not_after` compares
ISO_MOMENT = re.compile(r"(\d{4}-\d{2}-\d{2}|\d{8}|\d{4}-?W\d{2}(?:-?\d)?)(?:[Tt ](.+))?")  # a day, and the time after it if one is given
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
    keys = "; ".join(f"{name}: {', '.join(sorted(found.arguments))}"
                     + (f" (optional {', '.join(sorted(found.optional))})" if found.optional else "")
                     for name, found in TEST_TYPES.items())
    for item in spec.get("dq_checks") or []:
        test_type = item.get("check") if isinstance(item, dict) else None
        base = {"id", "check", "why", "on_fail"}
        found = TEST_TYPES.get(test_type)
        if found is None or not base | found.arguments <= set(item) <= base | found.arguments | found.optional:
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
    _column_in(item, types, (TEXT, WHOLE, "BOOLEAN"), f"a {TEXT}, a {WHOLE} or a BOOLEAN column")
    kept = {WHOLE: int, "BOOLEAN": bool}.get(types[item["column"]], str)
    if not isinstance(item["values"], list) or not item["values"] or not all(type(v) is kept for v in item["values"]):
        raise Blocked(f"Check {item['id']}: values lists the allowed values, "
                      f"as {({int: 'whole numbers', bool: 'true or false'}.get(kept, 'text'))} to match the column")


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
    if item.get("refused_as", "format") not in ("format", "checksum"):
        raise Blocked(f"Check {item['id']}: refused_as is format or checksum, not {item['refused_as']!r}")
    if item.get("refused_as") == "checksum" and TYPES[item["type"]].checksum_reason is None:
        raise Blocked(f"Check {item['id']}: identifier type {item['type']} has no check digit to refuse")
    if "stand_ins" in item:
        _words(item, "stand_ins")


def _words(item: dict, key: str) -> None:
    if not isinstance(item[key], list) or not item[key] or not all(isinstance(w, str) and w.strip() for w in item[key]):
        raise Blocked(f"Check {item['id']}: {key} lists words, as text")


def _valid_stand_in(item: dict, spec: dict, names: list[str], types: dict[str, str]) -> None:
    _column_in(item, types, (TEXT,), f"a {TEXT} column")
    _words(item, "values")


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


def _valid_out_of_scale(item: dict, spec: dict, names: list[str], types: dict[str, str]) -> None:
    within = item["within"]
    if not _number(types[item["column"]]):
        raise Blocked(f"Check {item['id']}: out_of_scale reads a number column, not {item['column']} ({types[item['column']]})")
    if not isinstance(within, list) or not within or len(set(within)) != len(within) or not set(within) <= set(names):
        raise Blocked(f"Check {item['id']}: within lists one or more columns of the spec, each once")
    if types.get(item["order"]) != WHOLE:
        raise Blocked(f"Check {item['id']}: order names a {WHOLE} column of the spec, not {item['order']!r}")
    if _bound(item, "times") <= 1:
        raise Blocked(f"Check {item['id']}: times is above 1")
    if item["side"] not in ("above", "below"):
        raise Blocked(f"Check {item['id']}: side is above or below, not {item['side']!r}")
    if type(item.get("ends", False)) is not bool:
        raise Blocked(f"Check {item['id']}: ends is true or false")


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


def run(spec: dict, rows: list[dict], today: date | None = None) -> tuple[list[dict], dict]:
    """The delivery's rows without the rows an exception refuses, and the count of rows each check flagged or refused.
    `today` is the delivery's date, which `newest` measures against; the clock when none is given."""
    checks = spec.get("dq_checks") or []
    if not checks:
        return rows, {}
    today = today or datetime.now(timezone.utc).date()
    failed: list[list[str]] = [[] for _ in rows]
    counts: dict[str, int] = {}
    for item in checks:
        fails = TEST_TYPES[item["check"]].fails(item, rows, today)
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


def together(one: dict, other: dict) -> dict:
    """Two deliveries' reports of one table's checks as one report: every count summed."""
    return {"checks": {name: {**found, "rows_failed": found["rows_failed"] + other["checks"][name]["rows_failed"]}
                       for name, found in one["checks"].items()},
            **{count: one[count] + other[count] for count in ("rows_checked", "rows_flagged", "rows_refused")}}


def _identifier(item: dict, rows: list[dict], today: date) -> list[int]:
    from bezalel.mdm.identifier_types import TYPES

    kind = TYPES[item["type"]]
    passed, only = set(item.get("stand_ins") or ()), item.get("refused_as")
    out = []
    for n, row in enumerate(rows):
        value = row.get(item["column"])
        if _empty(value) or str(value).strip() in passed:
            continue
        reason = kind.refusal(value)[1]
        if reason is not None and (only is None or (reason == kind.checksum_reason) == (only == "checksum")):
            out.append(n)
    return out


def _stand_in(item: dict, rows: list[dict], today: date) -> list[int]:
    words = set(item["values"])
    return [n for n, row in enumerate(rows) if not _empty(row.get(item["column"])) and str(row[item["column"]]).strip() in words]


def _in_set(item: dict, rows: list[dict], today: date) -> list[int]:
    allowed = set(item["values"])
    return [n for n, row in enumerate(rows) if not _empty(row.get(item["column"])) and row[item["column"]] not in allowed]


def _one_value(item: dict, rows: list[dict], today: date) -> list[int]:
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


def _not_after(item: dict, rows: list[dict], today: date) -> list[int]:
    out = []
    for n, row in enumerate(rows):
        first, second = row.get(item["column"]), row.get(item["later"])
        if _empty(first) or _empty(second):
            continue
        first, second = _ordered(first, second)
        if first > second:
            out.append(n)
    return out


def _ordered(first, second) -> tuple:
    """Two delivered values as they order: as days when either is a day (a date, YYYY-MM-DD or YYYYMMDD), as moments
    when both carry a time after one (T or a space between; a time without a zone is UTC), as amounts when both read as
    numbers, else as text. A number delivered as a number is an amount."""
    try:
        moments = _moment(first), _moment(second)
    except ValueError:
        pass
    else:
        return tuple(m.date() for m in moments) if _is_day(first) or _is_day(second) else moments
    try:
        return _decimal(first), _decimal(second)
    except InvalidOperation:
        return str(first), str(second)


def _is_day(value) -> bool:
    return not isinstance(value, datetime) and (isinstance(value, date) or not ISO_MOMENT.fullmatch(str(value).strip())[2])


def _reason_if_empty(item: dict, rows: list[dict], today: date) -> list[int]:
    return [n for n, row in enumerate(rows) if _empty(row.get(item["column"])) == _empty(row.get(item["reason"]))]


def _decimal(value) -> Decimal:
    return value if isinstance(value, Decimal) else Decimal(str(value).strip())


def _parts_sum_fails(item: dict, rows: list[dict], today: date) -> list[int]:
    total, tolerance = _bound(item, "total"), _bound(item, "tolerance")
    out = []
    for n, row in enumerate(rows):
        parts = [_decimal(row[p]) for p in item["parts"] if not _empty(row.get(p))]
        if any(parts) and abs(sum(parts) - total) > tolerance:
            out.append(n)
    return out


def _at_least(item: dict, rows: list[dict], today: date) -> list[int]:
    floor = _bound(item, "minimum")
    return [n for n, row in enumerate(rows) if not _empty(row.get(item["column"])) and _decimal(row[item["column"]]) < floor]


def _at_most(item: dict, rows: list[dict], today: date) -> list[int]:
    ceiling = _bound(item, "maximum")
    return [n for n, row in enumerate(rows) if not _empty(row.get(item["column"])) and _decimal(row[item["column"]]) > ceiling]


def _out_of_scale(item: dict, rows: list[dict], today: date) -> list[int]:
    series: dict[tuple, list[tuple]] = defaultdict(list)
    for n, row in enumerate(rows):
        if _empty(row.get(item["order"])) or _empty(row.get(item["column"])):
            continue
        if size := abs(_decimal(row[item["column"]])):
            series[tuple(row.get(column) for column in item["within"])].append((int(row[item["order"]]), n, size))
    times, above, ends = _bound(item, "times"), item["side"] == "above", item.get("ends", False)
    out = []
    for steps in series.values():
        steps.sort()
        last = len(steps) - 1
        if last < 2:
            continue
        for at, (_, n, size) in enumerate(steps):
            if at in (0, last) and not ends:
                continue
            first = min(max(at - 1, 0), last - 2)  # the three values that hold this one and its two nearest
            nearest = [steps[near][2] for near in range(first, first + 3) if near != at]
            if size >= times * max(nearest) if above else size * times <= min(nearest):
                out.append(n)
    return sorted(out)


def _not_null(item: dict, rows: list[dict], today: date) -> list[int]:
    return [n for n, row in enumerate(rows) if _empty(row.get(item["column"]))]


def _unique(item: dict, rows: list[dict], today: date) -> list[int]:
    seen, out = set(), []
    for n, row in enumerate(rows):
        combination = tuple(row.get(column) for column in item["columns"])
        if any(_empty(part) for part in combination):
            continue
        if combination in seen:
            out.append(n)
        seen.add(combination)
    return out


def _pattern(item: dict, rows: list[dict], today: date) -> list[int]:
    found = re.compile(item["regex"])
    return [n for n, row in enumerate(rows)
            if not _empty(row.get(item["column"])) and not found.fullmatch(str(row[item["column"]]))]


def _row_count(item: dict, rows: list[dict], today: date) -> list[int]:
    """The delivery as a whole: when it holds too few or too many rows, every row of it fails. An empty delivery has no
    row to count; whether a table may be empty is its `may_be_empty`."""
    return list(range(len(rows))) if rows and not item["minimum"] <= len(rows) <= item["maximum"] else []


def _newest(item: dict, rows: list[dict], today: date) -> list[int]:
    """The delivery as a whole: when the newest value of the column is older than `days` before `today`, every row fails."""
    found = [_day(row[item["column"]]) for row in rows if not _empty(row.get(item["column"]))]
    return list(range(len(rows))) if found and (today - max(found)).days > item["days"] else []


def _moment(value) -> datetime:
    if isinstance(value, datetime):
        moment = value
    elif isinstance(value, date):
        moment = datetime.combine(value, time())
    elif isinstance(value, str) and ISO_MOMENT.fullmatch(value.strip()):
        moment = datetime.fromisoformat(value.strip())
    else:
        raise ValueError("not a date or a time")
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _day(value) -> date:
    return value.date() if isinstance(value, datetime) else value if isinstance(value, date) else date.fromisoformat(str(value).strip()[:10])


def _empty(value) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _whole(item: dict, key: str) -> int:
    if type(item[key]) is not int or item[key] < 0:
        raise Blocked(f"Check {item['id']}: {key} is a whole number, not below zero: {item[key]!r}")
    return item[key]


def _of_the_delivery(item: dict) -> None:
    if item["on_fail"] == "exception":
        raise Blocked(f"Check {item['id']}: {item['check']} judges the whole delivery, so it cannot keep one row out; "
                      "use flag")


def _valid_row_count(item: dict, spec: dict, names: list[str], types: dict[str, str]) -> None:
    _of_the_delivery(item)
    if _whole(item, "minimum") > _whole(item, "maximum"):
        raise Blocked(f"Check {item['id']}: minimum is not above maximum")


def _valid_newest(item: dict, spec: dict, names: list[str], types: dict[str, str]) -> None:
    _of_the_delivery(item)
    _column_in(item, types, ("DATE", "TIMESTAMP"), "a DATE or a TIMESTAMP column")
    _whole(item, "days")


class TestType(NamedTuple):
    """One test type: the data quality dimension it measures (bezalel/quality_audit.py lists them); the keys it takes beside
    id, check, why and on_fail; what refuses it on a spec; and the rows it fails."""
    dimension: str
    arguments: frozenset
    validate: Callable[[dict, dict, list[str], dict[str, str]], None]
    fails: Callable[[dict, list[dict], date], list[int]]
    optional: frozenset = frozenset()


TEST_TYPES: dict[str, TestType] = {
    "identifier": TestType("validity", frozenset({"column", "type"}), _valid_identifier, _identifier,
                           frozenset({"refused_as", "stand_ins"})),
    "stand_in": TestType("completeness", frozenset({"column", "values"}), _valid_stand_in, _stand_in),
    "in_set": TestType("validity", frozenset({"column", "values"}), _valid_in_set, _in_set),
    "one_value": TestType("consistency", frozenset({"column", "per"}), _valid_one_value, _one_value),
    "not_after": TestType("consistency", frozenset({"column", "later"}), _valid_not_after, _not_after),
    "reason_if_empty": TestType("completeness", frozenset({"column", "reason"}), _valid_reason_if_empty, _reason_if_empty),
    "parts_sum": TestType("consistency", frozenset({"parts", "total", "tolerance"}), _valid_parts_sum, _parts_sum_fails),
    "at_least": TestType("validity", frozenset({"column", "minimum"}), _valid_bound("minimum"), _at_least),
    "at_most": TestType("validity", frozenset({"column", "maximum"}), _valid_bound("maximum"), _at_most),
    "out_of_scale": TestType("consistency", frozenset({"column", "within", "order", "times", "side"}), _valid_out_of_scale, _out_of_scale,
                             frozenset({"ends"})),
    "not_null": TestType("completeness", frozenset({"column"}), _valid_not_null, _not_null),
    "unique": TestType("uniqueness", frozenset({"columns"}), _valid_unique, _unique),
    "pattern": TestType("validity", frozenset({"column", "regex"}), _valid_pattern, _pattern),
    "row_count": TestType("completeness", frozenset({"minimum", "maximum"}), _valid_row_count, _row_count),
    "newest": TestType("timeliness", frozenset({"column", "days"}), _valid_newest, _newest),
}
