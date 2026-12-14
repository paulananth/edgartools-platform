"""A load's check counts, sent to the catalog as the load ends.

The loader of a run at grain `run` holds the silver landing receipts it wrote; each carries the rows every check
failed. `publish` turns them into the catalog's results, sends them as each rule's latest result, and names every rule
of the loaded tables that has none. A catalog that is not configured or not reachable is a note: the catalog describes
the load and never decides it.
"""

from __future__ import annotations

import os
from pathlib import Path

from bezalel.bookkeeping.clean.quality import catalog_results

from . import catalog


def publish(root: Path, summary: dict, tables: set[str], environ=None, connect=None) -> dict:
    """`{"sent": results sent, "missing": rules of `tables` with no result, "certified_failing": each failing rule of a
    Certified dataset with its failure action and row count, "certified_missing": the rules of a Certified dataset with
    no result, "note": why nothing was sent}`."""
    environ = os.environ if environ is None else environ
    results = catalog_results(summary)
    plan = catalog.plan(Path(root))
    registered = {case["name"] for case in plan["quality_cases"]
                  if any(case["name"].startswith(table + ".") for table in tables)}
    signed_off = set(plan.get("certified_tables") or [])
    failing = sorted(({"rule": f"{r['table']}.{r['check']}", "failure_action": r["failure_action"],
                       "rows_failed": r["rows_failed"]} for r in summary["results"]
                      if r["table"] in signed_off and r["rows_failed"]), key=lambda item: item["rule"])
    missing = sorted(registered - set(results))
    answer = {"sent": 0, "missing": missing, "certified_failing": failing,
              "certified_missing": [name for name in missing if name.partition(".")[0] in signed_off]}
    url, token = environ.get("OPENMETADATA_URL"), environ.get("OPENMETADATA_TOKEN")
    if not url or not token:
        return {**answer, "note": "not published: no catalog address and token configured"}
    try:
        answer["sent"] = catalog.publish_results(plan, (connect or catalog.connect)(url, token), results)
    except (catalog.CatalogError, OSError) as error:
        answer["note"] = f"not published: {type(error).__name__}"
    return answer
