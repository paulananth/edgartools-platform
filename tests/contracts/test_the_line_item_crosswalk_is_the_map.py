"""The published crosswalk of `financial-line-items` names the concepts the line-item map tries for each line item. The concepts
a computed value is worked from stay in the map."""
import json
from pathlib import Path

import yaml

FINANCE = Path(__file__).resolve().parents[2] / "arks/finance"


def test_the_newest_crosswalk_names_exactly_the_concepts_the_map_tries():
    newest = max((FINANCE / "rules/reference/published/financial-line-items").iterdir(), key=lambda folder: int(folder.name))
    rows = [json.loads(line) for line in (newest / "canonical.jsonl").read_text().splitlines()]
    published = {(row["code"], taxonomy, concept) for row in rows for taxonomy, _, concept, _ in row["crosswalk"]}
    entries = yaml.safe_load((FINANCE / "sources/sec.company-facts/line-items.yaml").read_text())["entries"]
    tried = {(entry["line_item"], entry.get("concept_taxonomy", entry["taxonomy"]), entry["concept"]) for entry in entries}
    assert published == tried
