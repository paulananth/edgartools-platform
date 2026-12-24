"""The reference views: one per published code set, in the `reference` schema beside RDM, so a reader names the code set it
means and reads its published codes, never RDM's own tables. The list is Gold's (`code_set_views`). A publish keeps one
version of a code set in `rdm.published_code`, so a view follows each publish; `bezalel rdm reference` is run again when a
code set is added or retired."""

from __future__ import annotations

import sqlalchemy as sa

from bezalel.reader_views import set_views

SCHEMA = "reference"


def reference_views(engine, items: list[dict]) -> list[str]:
    """A view for each code set listed, and none for one no longer listed; answer the views the schema holds."""
    if not items:  # an unassembled rules folder lists none: dropping every view on that would empty the reference data
        raise ValueError("The rules hold no published code set: assemble them before making the reference views")
    selects = {}
    for item in items:
        schema, table = item["source"].split(".", 1)
        source = sa.table(table, *(sa.column(c) for c in ["code_set", *item["columns"]]), schema=schema)
        selects[item["name"]] = sa.select(*(source.c[c] for c in item["columns"])).where(source.c.code_set == item["code_set"])
    return set_views(engine, SCHEMA, selects)
