"""Data quality, checked on each record before the merge (company mastering ticket 22).

A feed's `quality.yaml` (its Source's Rules document carries it into each
Dataset Contract as `quality`) holds fixes and checks, all data:

- a **fix** writes a corrected value in place of the original; the record
  keeps the original and names the fix (`provenance.quality.fixes`), and MDM
  matches and merges on the corrected value. A standardized address is the
  exception: it is a matching copy (`matching.<name>`), and the address MDM
  shows stays as the source wrote it;
- a **check** tests one value. When it fails, `on_fail` says what happens:
  `exception` sets the record aside with the reason `quality_<id>`: it never
  merges, it never stops the run (the contract lists the reason as
  non-blocking), and it waits as an open exception until it is fixed or
  ignored (operator, 2026-09-28: "Do not stop ... it becomes an exception
  that needs to be fixed or ignored"); `withhold` keeps the value but no
  matching rule may use it (`provenance.quality.withheld`); `flag` only
  counts it.

Fixes run first, so checks see the corrected values. The tests and fixes are a
fixed, versioned list, as matching tests are: a new one is new code.
"""

from __future__ import annotations

import functools
import re
import unicodedata
from collections import Counter
from typing import Any

from .evidence import instant

ON_FAIL = frozenset({"exception", "withhold", "flag"})
_ID = re.compile(r"[a-z][a-z0-9_]*")


class QualityError(ValueError):
    """A quality block that cannot run: an unknown test, a bad path or argument."""


# --- where a check or fix reads -------------------------------------------------

def _get(record: dict, path: str):
    """`fields.<name>`, `fields.address.<component>` or `matching.<name>`."""
    area, _, rest = path.partition(".")
    item: Any = record.get(area)
    for part in rest.split("."):
        item = item.get(part) if isinstance(item, dict) else None
    return item


def _set(record: dict, path: str, value) -> None:
    area, _, rest = path.partition(".")
    parts = rest.split(".")
    target = record[area]
    for part in parts[:-1]:
        target = target.setdefault(part, {})
    if value is None and len(parts) > 1:
        target.pop(parts[-1], None)  # an address component: absent
    else:
        # A top-level field set to None reads as unknown, as a blank does.
        target[parts[-1]] = value


def _path_ok(path: Any) -> bool:
    return isinstance(path, str) and re.fullmatch(
        r"(fields|matching)\.[a-z_]+(\.[a-z0-9_]+)?", path
    ) is not None


# --- checks: value -> passes? ---------------------------------------------------

def _present(value, _args) -> bool:
    return value not in (None, "", {}, [])


def _in_set(value, args) -> bool:
    return value is None or value in args["values"]


def _pattern(value, args) -> bool:
    return value is None or re.fullmatch(args["regex"], str(value)) is not None


def _identifier_check_digit(value, args) -> bool:
    """Passes unless the value fails its identifier type's check digit (an empty value passes: `present@1` asks for one)."""
    from .identifier_types import TYPES

    if value is None or not str(value).strip():
        return True
    return TYPES[args["identifier"]].refusal(value)[1] != TYPES[args["identifier"]].checksum_reason


def _placeholder(value, args) -> bool:
    """Passes unless the value is a placeholder: "N/A", "NONE", "0000"."""
    if value is None:
        return True
    text = re.sub(r"[\W_]", "", str(value).upper())
    return not (text in args["values"] or (text and set(text) == {"0"}))


def _address_text(value) -> str:
    if isinstance(value, dict):
        value = " ".join(str(value.get(k) or "") for k in ("street", "street2"))
    return re.sub(r"\s+", " ", str(value or "").upper())


def _registered_agent(value, args) -> bool:
    """Passes unless the address is a registered agent's: "C/O", "1209 ORANGE ST"."""
    text = _address_text(value)
    return not any(marker in text for marker in args["markers"])


def _in_reference(value, args) -> bool:
    if value is None:
        return True
    return str(value).strip().upper() in _reference_keys(args["table"], args["sha256"])


@functools.lru_cache(maxsize=None)
def _reference_keys(table: str, sha256: str) -> frozenset:
    """The codes of the reference data the Mastering Policy pins under `table`
    (its published RDM version, profiling ticket 02). The check's sha256 must be
    that pin, so a new version is a new quality version, never a silent change.
    Read once per process: the pin makes the result invariant."""
    from bezalel.rules import files

    pin = files.reference_pin(table)
    if pin["sha256"] != sha256:
        raise QualityError(f"Reference table {table} differs from its pinned sha256")
    return frozenset(str(row["code"]).upper() for row in files.pinned_reference(table))


def _in_hierarchy(value, args) -> bool:
    """Passes unless the record's parent code (the path in `field`, read for this check) differs from
    the parent the pinned code set gives its code: a child code under the wrong parent. An empty value,
    an empty parent or a code not in the code set passes (in_reference@1 catches an unknown code;
    present@1 on the parent catches a missing one). `field` arrives as the parent's value."""
    parent = args.get("field")
    if value is None or parent is None or not str(parent).strip():
        return True
    parents = _reference_parents(args["table"], args["sha256"])
    code = str(value).strip().upper()
    if code not in parents:
        return True
    expected = parents[code]
    return expected is not None and str(parent).strip().upper() == expected


@functools.lru_cache(maxsize=None)
def _reference_parents(table: str, sha256: str) -> dict:
    """Each code of the pinned code set with its parent code (None at the top), upper-cased."""
    from bezalel.rules import files

    if files.reference_pin(table)["sha256"] != sha256:
        raise QualityError(f"Reference table {table} differs from its pinned sha256")
    return {str(row["code"]).upper(): (str(row["parent_code"]).upper() if row.get("parent_code") else None)
            for row in files.pinned_reference(table)}


CHECKS = {
    "present@1": (_present, set()),
    "in_set@1": (_in_set, {"values"}),
    "pattern@1": (_pattern, {"regex"}),
    # An identifier's check digit, by its declared type (`identifier`: a type the identifier types declare).
    "identifier_check_digit@1": (_identifier_check_digit, {"identifier"}),
    "placeholder@1": (_placeholder, {"values"}),
    "registered_agent_address@1": (_registered_agent, {"markers"}),
    "in_reference@1": (_in_reference, {"table", "sha256"}),
    # A record's parent code agrees with the reference hierarchy (profiling 01d): `field` names the parent.
    "in_hierarchy@1": (_in_hierarchy, {"table", "sha256", "field"}),
}

# The data quality dimension each check measures (bezalel/quality_audit.py lists them).
DIMENSIONS = {"present@1": "completeness", "placeholder@1": "completeness", "in_set@1": "validity", "pattern@1": "validity",
              "identifier_check_digit@1": "validity", "registered_agent_address@1": "validity",
              "in_reference@1": "validity", "in_hierarchy@1": "consistency"}


# --- fixes: record -> the paths they changed ------------------------------------

_US_STATE_TAG = re.compile(r"\s*/([A-Z]{2})/?\s*$")


def _blank_values(record, args) -> list[str]:
    """A value the rule lists as invalid for the field becomes empty."""
    path = args["field"]
    if _get(record, path) in args["values"]:
        _set(record, path, None)
        return [path]
    return []


def _name_state_marker(record, args) -> list[str]:
    """A place tag at the end of a name ("EXAMPLE CORP /XX") fills an empty
    place field when the reference table reads it as a US subdivision; any other tag does not."""
    from .names import reference_code

    target = args["target"]
    if _get(record, target) not in (None, ""):
        return []
    found = _US_STATE_TAG.search(str(_get(record, args["name"]) or "").upper())
    place = reference_code(found.group(1)) if found else None
    if not place or not place.startswith("US-"):
        return []
    _set(record, target, found.group(1))
    return [target]


# A secondary unit ("SUITE 100", "FL 5", "# 12") says where inside a building,
# not which building: the matching copy leaves it out.
_UNIT = re.compile(
    r"(?:^|\s)(?:(?:(?:STE|FL|UNIT|RM|APT)\b|#)\s*[A-Z0-9-]+|\d+(?:ST|ND|RD|TH)\s+FL)\b"
)

_WORDS = {
    "STREET": "ST", "AVENUE": "AVE", "ROAD": "RD", "DRIVE": "DR", "BOULEVARD": "BLVD",
    "LANE": "LN", "PLACE": "PL", "COURT": "CT", "PARKWAY": "PKWY", "HIGHWAY": "HWY",
    "SUITE": "STE", "FLOOR": "FL", "ROOM": "RM", "NORTH": "N", "SOUTH": "S", "EAST": "E",
    "WEST": "W",
}


def _standard_line(text: str) -> str:
    # Accents folded, not dropped: "BERANOVÝCH" is "BERANOVYCH". Letters of
    # any script stay: a Greek street is not a placeholder.
    plain = "".join(
        c for c in unicodedata.normalize("NFKD", text.upper()) if not unicodedata.combining(c)
    )
    words = re.sub(r"[^\w#/& -]+|_", " ", plain).split()
    line = " ".join(_WORDS.get(w, w) for w in words)
    return " ".join(_UNIT.sub(" ", line).split())


def _standardize_address(record, args) -> list[str]:
    """A matching copy of an address: upper case, street words as USPS
    Publication 28 abbreviates them, the suite or floor left out, and a US
    ZIP+4 cut to five digits.

    It goes to `matching.<into>`, never over the address MDM shows: a
    standardized address is a key to compare, not a better value to display.
    The copy is always written, so a matching rule reads one place; it is
    reported as a fix, with the source's address as the original, only when
    it differs from that address other than in case.
    """
    address = _get(record, args["field"])
    if not isinstance(address, dict):
        return []
    fixed = dict(address)
    for part in ("street", "street2", "city"):
        if isinstance(fixed.get(part), str):
            lines = (_standard_line(line) for line in fixed[part].split("\n"))
            fixed[part] = "\n".join(line for line in lines if line) or None
            if fixed[part] is None:
                del fixed[part]
    postcode = fixed.get("postcode")
    if isinstance(postcode, str) and re.fullmatch(r"\d{5}-?\d{4}", postcode.strip()):
        fixed["postcode"] = postcode.strip()[:5]
    _set(record, args["into"], fixed)
    upper = {k: v.upper() if isinstance(v, str) else v for k, v in address.items()}
    return [args["into"]] if fixed != upper else []


# The fewest digits a number holds after its calling code, so that code and number are at least the 8 digits E.164 allows.
_SHORTEST_NATIONAL_NUMBER = 7


@functools.lru_cache(maxsize=None)
def _calling_codes(table: str, sha256: str) -> dict:
    """Each country (its ISO 3166-1 alpha-2 code) with the calling codes the pinned code set crosswalks to it. The sha256
    must be the pin, so a new version of the code set is a new quality version."""
    from bezalel.rules import files

    if files.reference_pin(table)["sha256"] != sha256:
        raise QualityError(f"Reference table {table} differs from its pinned sha256")
    found: dict[str, list[str]] = {}
    for row in files.pinned_reference(table):
        for _, _, country, _ in row["crosswalk"]:
            found.setdefault(country.upper(), []).append(str(row["code"]))
    return {country: tuple(codes) for country, codes in found.items()}


def _phone_international(record, args) -> list[str]:
    """A phone number written as ITU-T E.164: a plus sign and 8 to 15 digits, the first not zero. The number keeps its
    own country code when it has a leading plus or 00. Without one, the record's country gives the calling codes it
    uses (the pinned ITU-T E.164 code set): digits that begin with one of them, and are no more than 15, are the
    number with its country code left without the plus; ten digits of a country that uses calling code 1 (the North
    American numbering plan) take it. Any other number (a national number with a trunk prefix, an extension, a country
    that is not known) is left as filed."""
    path = args["field"]
    value = _get(record, path)
    if not isinstance(value, str) or re.search(r"[A-Za-z]", value):
        return []
    text = value.strip()
    digits = re.sub(r"\D", "", text)
    if text.startswith("+"):
        found = digits
    elif text.startswith("00"):
        found = digits[2:]
    else:
        codes = _calling_codes(args["table"], args["sha256"]).get(str(_get(record, args["country"]) or "").upper(), ())
        if "1" in codes and len(digits) == 10:
            found = "1" + digits
        elif any(digits.startswith(code) and len(digits) >= len(code) + _SHORTEST_NATIONAL_NUMBER for code in codes):
            found = digits
        else:
            return []
    written = "+" + found
    if not re.fullmatch(r"\+[1-9]\d{7,14}", written) or written == value:
        return []
    _set(record, path, written)
    return [path]


def _cap_date_at(record, args) -> list[str]:
    """A date later than the limit date takes the limit's value (the two are ISO 8601 dates or instants, compared by
    their date)."""
    path = args["field"]
    value, limit = _get(record, path), _get(record, args["limit"])
    day = re.compile(r"\d{4}-\d{2}-\d{2}")
    if not (isinstance(value, str) and isinstance(limit, str) and day.match(value) and day.match(limit)):
        return []
    if value[:10] <= limit[:10]:
        return []
    _set(record, path, limit)
    return [path]


# The args that name a path, which `check_quality` checks.
_PATH_ARGS = ("field", "target", "into", "name", "country", "limit")

# fix: (function, required args, the arg naming the value it corrects, kept
# on the record as the original).
FIXES = {
    "blank_values@1": (_blank_values, {"field", "values"}, "field"),
    "name_state_marker@1": (_name_state_marker, {"name", "target"}, "target"),
    "standardize_address@1": (_standardize_address, {"field", "into"}, "field"),
    "phone_international@1": (_phone_international, {"field", "country", "table", "sha256"}, "field"),
    "cap_date_at@1": (_cap_date_at, {"field", "limit"}, "field"),
}


# --- the block ------------------------------------------------------------------

def check_quality(block: Any) -> None:
    """Refuse a quality block that could not run exactly as written."""
    if not isinstance(block, dict) or set(block) - {"version", "fixes", "dq_checks"}:
        raise QualityError("A quality block holds version, fixes and dq_checks only")
    if not isinstance(block.get("version"), str) or not block["version"]:
        raise QualityError("A quality block names its version")
    seen: set[str] = set()
    for kind, table, name_key in (("fixes", FIXES, "fix"), ("dq_checks", CHECKS, "test")):
        for item in block.get(kind) or []:
            if not isinstance(item, dict) or not _ID.fullmatch(str(item.get("id", ""))):
                raise QualityError(f"Each of {kind} has an id of lower-case words")
            if item["id"] in seen:
                raise QualityError(f"Quality id {item['id']} is used twice")
            seen.add(item["id"])
            name = item.get(name_key)
            if name not in table:
                raise QualityError(f"Quality {item['id']} names an unknown {name_key}: {name}")
            required = table[name][1]
            args = item.get("args") or {}
            if not isinstance(args, dict) or not required <= set(args):
                raise QualityError(f"Quality {item['id']} needs args {sorted(required)}")
            paths = [v for k, v in args.items() if k in _PATH_ARGS]
            if kind == "dq_checks":
                if item.get("on_fail") not in ON_FAIL:
                    raise QualityError(f"Check {item['id']} says exception, withhold or flag")
                paths.append(item.get("value"))
            if not all(_path_ok(p) for p in paths):
                raise QualityError(f"Quality {item['id']} reads fields.<name> or matching.<name>")


def apply(block: dict, fields: dict, matching: dict | None) -> dict:
    """Run one record's fixes, then its checks. Returns `provenance.quality`.

    Raises `UnsupportedRecord("quality_<id>")` for a failed `exception` check.
    """
    from .adapters import UnsupportedRecord

    record = {"fields": fields, "matching": matching if matching is not None else {}}
    result: dict = {"version": block["version"]}
    for item in block.get("fixes") or []:
        args = item.get("args") or {}
        fix, _, corrects = FIXES[item["fix"]]
        original = _copy(_get(record, args[corrects]))
        for path in fix(record, args):
            result.setdefault("fixes", {})[item["id"]] = {"path": path, "original": original}
    for item in block.get("dq_checks") or []:
        # A check's path arguments are read from the record (a second value, such as a parent code).
        args = {k: _get(record, v) if k in _PATH_ARGS else v for k, v in (item.get("args") or {}).items()}
        passed = CHECKS[item["test"]][0](_get(record, item["value"]), args)
        outcome = {"kind": item["test"], "failure_action": item["on_fail"],
                   "rows_checked": 1, "rows_failed": int(not passed)}
        result.setdefault("checks", {})[item["id"]] = outcome
        if passed:
            continue
        if item["on_fail"] == "exception":
            raise UnsupportedRecord(f"quality_{item['id']}", {
                "quality": {"check": item["id"], "version": block["version"],
                            "checks": result["checks"]},
            })
        key = "withheld" if item["on_fail"] == "withhold" else "flags"
        entry = item["value"] if key == "withheld" else item["id"]
        if entry not in result.setdefault(key, []):
            result[key].append(entry)
    return result


def _copy(value):
    return dict(value) if isinstance(value, dict) else value


def withheld(record: dict, path: str) -> bool:
    """Whether a matching rule may not use `path` on this stored record: the
    path is withheld, lies inside a withheld value, or holds one (a whole
    address whose street is a placeholder)."""
    quality = (record.get("provenance") or {}).get("quality") or {}
    return any(
        path == w or path.startswith(w + ".") or w.startswith(path + ".")
        for w in quality.get("withheld") or []
    )


def counts(assertions: list[dict], deferred: list[dict]) -> dict:
    """What one batch's quality did, per fix and check: the run reports it."""
    tally: Counter = Counter()
    for a in assertions:
        quality = (a.get("provenance") or {}).get("quality") or {}
        for fix in quality.get("fixes") or {}:
            tally[f"fixed:{fix}"] += 1
        for path in quality.get("withheld") or []:
            tally[f"withheld:{path}"] += 1
        for flag in quality.get("flags") or []:
            tally[f"flagged:{flag}"] += 1
    for d in deferred:
        if str(d.get("reason", "")).startswith("quality_"):
            tally[f"exception:{d['reason'].removeprefix('quality_')}"] += 1
    return dict(sorted(tally.items()))


def _newer(a: str | None, b: str | None) -> str | None:
    """The later of two instants; either may be absent."""
    if a is None or b is None:
        return a or b
    return a if instant(a) >= instant(b) else b


def profile(assertions: list[dict], deferred: list[dict]) -> dict:
    """One batch's records per source, for the run report checks (rebuild
    ticket 10; operator, 2026-10-02): how many, how many set aside, per field
    how many fill it, and the newest time a record states."""
    found: dict = {}

    def of(source: str) -> dict:
        return found.setdefault(source, {"records": 0, "set_aside": 0, "filled": {}, "newest": None})

    for a in assertions:
        entry = of(a["source_code"])
        entry["records"] += 1
        for name, item in (a.get("fields") or {}).items():
            filled = item.get("op") == "value" and item.get("value") not in ("", {}, [])
            entry["filled"][name] = entry["filled"].get(name, 0) + int(filled)
        entry["newest"] = _newer(entry["newest"], a.get("effective_at"))
    for d in deferred:
        entry = of(d["source_code"])
        entry["records"] += 1
        entry["set_aside"] += 1
    return found


def run_checks(profiles: list[dict], *, as_of: str) -> dict:
    """The run report checks over a run's committed batches, per source:
    records and those set aside; the empty-value rate per field over the
    records that merge (a field a record leaves out, leaves unknown or
    blank is empty); and the newest record's time and age in days on the
    run's `as_of`, both None for a feed that states no time (the operator's
    "unknown"). Reported on every run, never blocking."""
    total: dict = {}
    for batch in profiles:
        for source, entry in batch.items():
            into = total.setdefault(source, {"records": 0, "set_aside": 0, "filled": Counter(), "newest": None})
            into["records"] += entry["records"]
            into["set_aside"] += entry["set_aside"]
            into["filled"].update(entry["filled"])
            into["newest"] = _newer(into["newest"], entry["newest"])
    report = {}
    for source, entry in sorted(total.items()):
        merged = entry["records"] - entry["set_aside"]
        age = (instant(as_of) - instant(entry["newest"])).total_seconds() / 86400 if entry["newest"] else None
        report[source] = {
            "records": entry["records"],
            "set_aside": entry["set_aside"],
            "empty_rate": {name: round(1 - n / merged, 4) for name, n in sorted(entry["filled"].items())}
            if merged else {},
            "newest": entry["newest"],
            "newest_age_days": round(age, 2) if age is not None else None,
        }
    return report


def exception_reasons(block: dict) -> set[str]:
    """The reasons this block's `exception` checks set records aside with:
    each must be non-blocking in its Dataset Contract."""
    return {f"quality_{c['id']}" for c in block.get("dq_checks") or [] if c.get("on_fail") == "exception"}
