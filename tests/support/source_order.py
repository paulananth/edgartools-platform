"""What the committed source sequence says an order must be, read from rules/source-sequence.yaml."""
from edgar_warehouse.rules import files


def declared() -> dict[str, dict]:
    """Each source's entry of the committed sequence."""
    return files.combined(files.ROOT / "source-sequence.yaml")["sources"]


def committed_sources() -> set[str]:
    return {path.parent.name for path in files.sources_root().glob("*/source.yaml")}


def unmet(order: list[str], sources: set[str] | None = None) -> list[str]:
    """The `requires` and `after` of the sequence an order breaks (each must come before the source that names it,
    when both are in the order), and any listed source it repeats or lacks."""
    entries, wanted = declared(), committed_sources() if sources is None else sources
    broken = [f"{name} is ordered {order.count(name)} times" for name in wanted if order.count(name) != 1]
    broken += [f"{name} is not a committed source" for name in order if name not in wanted]
    for name in order:
        for earlier in (*entries[name].get("requires", []), *entries[name].get("after", [])):
            if earlier in order and order.index(earlier) > order.index(name):
                broken.append(f"{earlier} must come before {name}")
    return broken
