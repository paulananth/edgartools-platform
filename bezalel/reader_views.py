"""A schema of views for a reader of the stores: the schema holds exactly the views it is given. The reference views and
the master views are made this way, so a reader names what it means and never reads a store's own tables."""

from __future__ import annotations

import sqlalchemy as sa

from bezalel.control_contract import sets_up


def replace_every(column, pattern: str, replacement: str):
    """`column` with every match of `pattern` replaced, whatever its case; `replacement` names a group as `\\1`."""
    return column.regexp_replace(pattern, replacement, flags="gi")  # a store's own flags: they live here


def set_views(engine, schema: str, selects: dict) -> list[str]:
    """Make the schema if it is missing and a view for each select, replacing one that exists so its grants stay, and drop
    a view it holds that is not listed, in one transaction; answer the views it holds."""
    sets_up(engine, schema)
    with engine.begin() as owner:
        held = sa.inspect(owner)
        if not held.has_schema(schema):  # a group that owns the schema may not make one, even one that exists
            owner.execute(sa.schema.CreateSchema(schema))
        quote = engine.dialect.identifier_preparer.quote
        for name in set(held.get_view_names(schema=schema)) - set(selects):
            owner.exec_driver_sql(f"DROP VIEW {quote(schema)}.{quote(name)}")
        for name, body in sorted(selects.items()):
            owner.exec_driver_sql(f"CREATE OR REPLACE VIEW {quote(schema)}.{quote(name)} AS "
                                  f"{body.compile(dialect=engine.dialect, compile_kwargs={'literal_binds': True})}")
    return sorted(selects)
