"""The code says Bezalel. The only `edgartools` names in the package are the catalog's live resource names."""

from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2] / "bezalel"
LIVE_RESOURCE_FILES = {"rules/catalog.py", "hosted_store_clear_preview.py"}  # the catalog service; the hosted instance


def test_only_live_resource_names_keep_the_old_product_name():
    found = sorted(str(path.relative_to(PACKAGE)) for path in PACKAGE.rglob("*.py")
                   if "edgartools" in path.read_text(encoding="utf-8").lower())
    assert found == sorted(LIVE_RESOURCE_FILES)
