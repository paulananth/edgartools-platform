"""What a load's quality checks say, by data quality dimension. It reads the results the run already kept and runs no
check; a dimension no check measured on a table is "not measured", never a pass."""
from __future__ import annotations

from collections import defaultdict

from bezalel.mdm.quality import DIMENSIONS as MASTER_CHECKS
from bezalel.silver_writer.checks import TEST_TYPES

DIMENSIONS = ("completeness", "validity", "consistency", "uniqueness", "timeliness", "accuracy")


def dimension_of(kind: str) -> str:
    """The dimension a check's type measures; a type this platform does not have is refused."""
    return TEST_TYPES[kind].dimension if kind in TEST_TYPES else MASTER_CHECKS[kind]


def by_dimension(summaries: list[dict]) -> dict:
    """{table: {dimension: {"checks", "checked", "failed", "unknown"}, or None}} from runs' quality summaries. A master
    check's table is its source."""
    totals: dict = defaultdict(lambda: defaultdict(lambda: {"checks": set(), "checked": 0, "failed": 0, "unknown": 0}))
    for summary in summaries:
        for result in summary.get("results") or []:
            total = totals[result["table"]][dimension_of(result["kind"])]
            total["checks"].add(result["check"])
            total["checked"] += result["rows_checked"]
            total["failed"] += result["rows_failed"]
            total["unknown"] += result["rows_checked"] if result["status"] == "unknown" else result.get("rows_unknown", 0)
    return {table: {dimension: ({**found[dimension], "checks": len(found[dimension]["checks"])}
                                if dimension in found else None) for dimension in DIMENSIONS}
            for table, found in sorted(totals.items())}


def lines(audit: dict, filled: dict) -> list[str]:
    """The audit as one line a table and dimension. `filled`: {table: (rows, {column: values filled})}."""
    said = []
    for table, dimensions in audit.items():
        for dimension, total in dimensions.items():
            if total is None:
                result = "not measured"
            else:
                result = (f"{total['failed']:,} of {total['checked']:,} failed, {total['checks']} checks"
                          + (f", {total['unknown']:,} unknown" if total["unknown"] else ""))
            if dimension == "completeness" and table in filled:
                rows, columns = filled[table]
                gaps = sorted((count / rows, column) for column, count in columns.items() if rows and count < rows)
                result += f"; {len(columns) - len(gaps)} of {len(columns)} columns full in {rows:,} rows"
                if gaps:
                    result += ", least filled " + ", ".join(f"{column} {share:.1%}" for share, column in gaps[:3])
            said.append(f"{table}\t{dimension}\t{result}")
    return said
