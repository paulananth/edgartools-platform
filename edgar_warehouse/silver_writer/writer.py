"""Land one delivery of a part into its registered silver table.

Each row keeps the source's own key for every link. A row finds its master by a join on the
kind's view in the MDM schema (`<kind>_record`, or `<kind>_identifier_holder` for an identifier
link), so no id is looked up or written here and a master merged later still resolves.

A spec's data quality checks run on the delivery first (`checks.py`): a
flagged row lands with the ids of the checks it failed in its `quality`
column, and a row an exception refuses does not land.

A delivery is held in memory (the sink copies it in bounded chunks); a part too large
for that is landed in several deliveries.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterable


from edgar_warehouse.control_contract import Blocked

from . import checks
from . import results as quality_results
from .sink import Sink


def land(sink: Sink, table: str, records: Iterable[dict], results: Path | None = None, *,
         record_quality_results: bool = True, within: dict[str, list] | None = None) -> dict:
    """Write records into a registered table: fields are the spec's columns (a field the spec
    does not name is refused). A master is found by a join on a view, so no id is looked up or written.
    `within` ({key column: values}) delivers a snapshot for those partitions only: their rows become the records, the
    other partitions' rows stay, and a record outside them is refused. A value is compared as its text."""
    spec = sink.spec(table)
    names = {c["name"] for c in spec["columns"]}
    if within is not None:
        if spec["load_mode"] != "snapshot":
            raise Blocked(f"silver.{table}: only a snapshot is delivered within partitions")
        if len(within) != 1 or not set(within) <= set(spec["key"]):
            raise Blocked(f"silver.{table}: a delivery within partitions names one of its key columns and its values")
        if not list(*within.values()) or None in list(*within.values()):
            raise Blocked(f"silver.{table}: a delivery within partitions names each partition, never an empty one")
    (column, values), = within.items() if within is not None else ((None, ()),)
    allowed = {str(v) for v in values}

    def known() -> Iterable[dict]:
        for number, record in enumerate(records, 1):
            if unknown := set(record) - names:
                raise Blocked(f"Record {number} holds fields silver.{table} does not name: {sorted(unknown)}")
            if column is not None and str(record.get(column)) not in allowed:
                raise Blocked(f"Record {number} of silver.{table} is outside the partitions delivered ({column})")
            yield record

    # A check reads the whole delivery; a table with none is written as its records arrive.
    rows, quality = checks.run(spec, list(known())) if spec.get("checks") else (known(), {})
    results = (results or os.environ.get(quality_results.ENVIRONMENT)) if record_quality_results else None
    if quality and results:
        quality_results.record(Path(results), table, quality)
    result = sink.write(spec, rows, within)
    return {**result, **({"quality": quality} if quality else {})}
