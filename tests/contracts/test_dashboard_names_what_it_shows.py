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


def test_a_tile_reads_one_series_so_it_shows_one_number():
    """A range holds an older series beside the current one (a label that changed, or a fallback with no labels): a tile
    that does not add them shows one number for each."""
    tiles = [panel for panel in dashboard.build()["panels"] if panel["type"] == "stat"]
    several = [tile["title"] for tile in tiles if not tile["targets"][0]["expr"].lstrip().startswith(("sum(", "max("))]
    assert several == []


def test_running_now_joins_its_readings_into_one_row_a_subpipeline():
    """The readings carry different labels (the store on rows a minute, the cause on Why): a merge of frames with different
    labels leaves one row for each reading, so the table joins them on the subpipeline."""
    panel = next(p for p in dashboard.build()["panels"] if p["title"] == "Running now")
    join = panel["transformations"][0]
    assert (join["id"], join["options"]["byField"], join["options"]["mode"]) == ("joinByField", "subpipeline", "outer")


def test_running_now_shows_why_once_as_the_cause_text():
    """Why is a label of the cause series; the series' own value is always 1 and is no column."""
    panel = next(p for p in dashboard.build()["panels"] if p["title"] == "Running now")
    organize = panel["transformations"][-1]["options"]
    shown = [name for key, name in organize["renameByName"].items() if not organize["excludeByName"].get(key)]
    cause_value = f"Value #{chr(64 + len(panel['targets']))}"  # the cause is the last query of the table
    assert shown.count("Why") == 1 and organize["renameByName"]["cause"] == "Why"
    assert organize["excludeByName"][cause_value] is True
