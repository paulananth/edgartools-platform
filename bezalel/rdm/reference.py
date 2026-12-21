"""The reference views: one per published code set, in the `reference` schema beside RDM, so a reader names the code set it
means and reads its one published version, never RDM's own tables. The list is Gold's (`code_set_views`); the owner makes
the views at `rdm init`, again after each publish."""

from __future__ import annotations

import sqlalchemy as sa

SCHEMA = "reference"


def reference_views(engine, items: list[dict]) -> list[str]:
    """Make the schema and a view for each code set listed, replacing one that exists so its grants stay, and drop the
    view of a code set no longer listed, in one transaction; answer the views it holds."""
    if not items:  # an unassembled rules folder lists none: dropping every view on that would empty the reference data
        raise ValueError("The rules hold no published code set: assemble them before rdm init")
    wanted = {item["name"]: item for item in items}
    with engine.begin() as owner:
        owner.execute(sa.schema.CreateSchema(SCHEMA, if_not_exists=True))
        quote = engine.dialect.identifier_preparer.quote
        for name in set(sa.inspect(owner).get_view_names(schema=SCHEMA)) - set(wanted):
            owner.exec_driver_sql(f"DROP VIEW {quote(SCHEMA)}.{quote(name)}")
        for name, item in sorted(wanted.items()):
            schema, table = item["source"].split(".", 1)
            source = sa.table(table, *(sa.column(c) for c in ["code_set", "version", *item["columns"]]), schema=schema)
            body = sa.select(*(source.c[c] for c in item["columns"])).where(
                source.c.code_set == item["code_set"], source.c.version == item["version"])
            owner.exec_driver_sql(f"CREATE OR REPLACE VIEW {quote(SCHEMA)}.{quote(name)} AS "
                                  f"{body.compile(dialect=engine.dialect, compile_kwargs={'literal_binds': True})}")
    return sorted(wanted)
