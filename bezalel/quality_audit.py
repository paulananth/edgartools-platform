"""What a load's quality checks say, by data quality dimension. It reads the results the runs kept and runs no check; a
dimension no check result measured on a table is "not measured", never a pass."""
from __future__ import annotations

from collections import defaultdict

from bezalel.mdm.quality import DIMENSIONS as MASTER_CHECKS
from bezalel.silver_writer.checks import TEST_TYPES

DIMENSIONS = ("completeness", "validity", "consistency", "uniqueness", "timeliness", "accuracy")


def dimension_of(kind: str) -> str:
    """The dimension a check's type measures; a type this platform does not have is refused."""
    return TEST_TYPES[kind].dimension if kind in TEST_TYPES else MASTER_CHECKS[kind]


def by_dimension(summaries: list[dict], tables=()) -> dict:
    """{table: {dimension: {"checks", "checked", "failed", "unknown"}, or None}} from runs' quality summaries, with every
    one of `tables` whether or not a check measured it. A master check's table is its source. `unknown` counts the rows
    a check says it could not decide."""
    totals: dict = defaultdict(lambda: defaultdict(lambda: {"checks": set(), "checked": 0, "failed": 0, "unknown": 0}))
    for table in tables:
        totals[table]
    for summary in summaries:
        for result in summary.get("results") or []:
            total = totals[result["table"]][dimension_of(result["kind"])]
            total["checks"].add(result["check"])
            total["checked"] += result["rows_checked"]
            total["failed"] += result["rows_failed"]
            total["unknown"] += result.get("rows_unknown", 0)
    return {table: {dimension: ({**found[dimension], "checks": len(found[dimension]["checks"])}
                                if dimension in found else None) for dimension in DIMENSIONS}
            for table, found in sorted(totals.items())}


def silver_tables(rules: dict, target: str) -> dict[str, str]:
    """{silver table: the operation that writes it} for a target, from the rules document a run froze. The step's table
    is read here: a validated configuration no longer holds a step's input."""
    steps = rules["bookkeeping"]["targets"][target]["steps"]
    return {name: step["operation"] for step in steps if step["operation"] in ("silver.land", "silver.derive")
            if (name := ((step.get("input") or {}).get("keys") or {}).get("silver"))}


def lines(audit: dict, derived=()) -> list[str]:
    """The audit as one line a table and dimension. A count is of row checks: a row two checks test counts twice. A
    table in `derived` is built after its rows land, and its check results are not kept."""
    said = []
    for table, dimensions in audit.items():
        unmeasured = "results not kept" if table in derived else "not measured"
        for dimension, total in dimensions.items():
            if total is None:
                result = unmeasured
            elif not total["checked"]:  # a check that tested no row measured nothing
                result = unmeasured + (f", {total['unknown']:,} unknown" if total["unknown"] else "")
            else:
                result = (f"{total['failed']:,} of {total['checked']:,} row checks failed, {total['checks']} checks"
                          + (f", {total['unknown']:,} unknown" if total["unknown"] else ""))
            said.append(f"{table}\t{dimension}\t{result}")
    return said


def filled_line(table: str, counted) -> str:
    """How full a silver table's columns are: `counted` is (rows, {column: values filled}), or why it was not counted."""
    if isinstance(counted, str):
        return f"{table}\tcolumns\tnot counted: {counted}"
    rows, columns = counted
    if not rows:  # an empty table measured no column
        return f"{table}\tcolumns\tnot measured: no rows"
    gaps = sorted((count, column) for column, count in columns.items() if count < rows)
    result = f"{len(columns) - len(gaps)} of {len(columns)} columns full in {rows:,} rows"
    if gaps:
        result += ", least filled " + ", ".join(f"{column} {count:,} of {rows:,}" for count, column in gaps[:3])
    return f"{table}\tcolumns\t{result}"
