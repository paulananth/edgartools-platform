"""What a run's check counts say of its source's rules, for the load's log.

Nothing is sent to the catalog here: the run keeps its counts, and the finished load publishes them
(`rules catalog publish --bookkeeping-run`).
"""

from __future__ import annotations

from pathlib import Path

from bezalel.bookkeeping.clean.quality import catalog_results

from . import files, inventory


def report(root: Path, source: str, summary: dict, tables: set[str]) -> dict:
    """`{"missing": rules of `tables` with no result, "certified_failing": each failing rule of a Certified dataset with
    its failure action and row count, "certified_missing": the rules of a Certified dataset with no result}`."""
    dataset = inventory.dataset(files.sources_root(Path(root)) / source / "source.yaml")
    rules = [rule for table in dataset["tables"] for rule in table["quality_rules"]]
    rules += [rule for held in dataset["mastered_quality_rules"].values() for rule in held]
    registered = {rule["case"] for rule in rules if any(rule["case"].startswith(table + ".") for table in tables)}
    signed_off = set((dataset["certified"] or {}).get("tables") or [])
    failing = sorted(({"rule": f"{r['table']}.{r['check']}", "failure_action": r["failure_action"],
                       "rows_failed": r["rows_failed"]} for r in summary["results"]
                      if r["table"] in signed_off and r["rows_failed"]), key=lambda item: item["rule"])
    missing = sorted(registered - set(catalog_results(summary)))
    return {"missing": missing, "certified_failing": failing,
            "certified_missing": [name for name in missing if name.partition(".")[0] in signed_off]}
