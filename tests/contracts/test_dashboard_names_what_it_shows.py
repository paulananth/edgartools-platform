"""A hover on a Grafana panel names each line by what it is, never by the query behind it: a series with no legend takes
its formula as its name."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills" / "load-monitoring" / "scripts"))

import dashboard  # noqa: E402


def test_every_chart_and_tile_series_has_a_name_that_is_not_its_formula():
    unnamed = []
    for panel in dashboard.build()["panels"]:
        if panel["type"] == "table":
            continue
        for query in panel["targets"]:
            if not query["legendFormat"]:
                unnamed.append(panel["title"])
    assert unnamed == []


def test_a_tile_is_named_by_its_title():
    tiles = [panel for panel in dashboard.build()["panels"] if panel["type"] == "stat"]
    assert tiles and all(tile["fieldConfig"]["defaults"]["displayName"] == tile["title"] for tile in tiles)
