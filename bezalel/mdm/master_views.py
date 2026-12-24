"""The master views: how a reader that is not Gold reads MDM (data-modeling GOLD.md, "The masters reach a reader the
same way"). In the `master` schema:

- one view per entity type Gold lists as a dimension: each canonical master once, with its name;
- `identifier`: every identifier a master holds, one row per value, filed under the surviving id;
- `cross_reference`: the source key each master is known by in a source, under the surviving id;
- one view for each Gold fact link whose column is a masked identifier: the fact's own key and the master's id, since a
  masked value joins to nothing.

A masked identifier shows the mask as an identifier's value and inside a name, and a source key that may hold one is left
out. `bezalel mdm views` makes them again when the list changes."""

from __future__ import annotations

import sqlalchemy as sa

from bezalel.mdm import identifier_types
from bezalel.reader_views import replace_every, set_views

SCHEMA = "master"

_master = sa.table("golden_record", *map(sa.column, ["entity_id", "entity_type", "status", "canonical_id", "body"]), schema="mdm")
_identifier = sa.table("golden_record_identifier", *map(sa.column, ["namespace", "value", "entity_id"]), schema="mdm")
_binding = sa.table("master_binding", *map(sa.column, ["source_code", "source_key", "entity_type", "master_id"]), schema="silver")


def _text(value: str):
    return sa.literal(value, sa.String)


def _name(master, config: dict):
    """The first of the name fields the master holds, with a masked identifier written into it replaced."""
    body = sa.cast(master.c.body, sa.JSON)
    path = config["master"]["name_value_path"]
    name = sa.func.coalesce(*(body[tuple(path.format(field=field).split("."))].as_string()
                              for field in config["master"]["name_fields"]))
    hidden = (config.get("masked_in_names") or {}).get("kinds")
    if not hidden:
        return name
    patterns = "|".join(identifier_types.load()[n].pattern for n in config["masked_identifiers"])
    masked = replace_every(name, f"(^|[^0-9A-Za-z])({patterns})([^0-9A-Za-z]|$)", rf"\1{config['mask']}\3")
    return sa.case((master.c.entity_type.in_([_text(kind) for kind in hidden]), masked), else_=name)


def _surviving(source, filed_id):
    """`source` joined to the master that survives the one its `filed_id` names: (the join, that master)."""
    filed, master = _master.alias("filed"), _master.alias("master")
    return source.join(filed, filed.c.entity_id == filed_id).join(master, master.c.entity_id == filed.c.canonical_id), master


def _identifiers(config: dict):
    held = _identifier
    joined, master = _surviving(held, held.c.entity_id)
    hidden = [_text(n) for n in [*config["masked_identifiers"], *config.get("masked_in_master_views", [])]]
    value = sa.case((held.c.namespace.in_(hidden), _text(config["mask"])), else_=held.c.value)
    # distinct: one value filed under a master and under an id merged into it is one identifier of the master
    return sa.select(master.c.entity_id, master.c.entity_type, held.c.namespace.label("identifier_type"),
                     value.label("value")).select_from(joined).distinct()


def _cross_reference(config: dict):
    joined, master = _surviving(_binding, _binding.c.master_id)
    body = sa.select(_binding.c.source_code, _binding.c.source_key, master.c.entity_type, master.c.entity_id).select_from(joined)
    hidden = (config.get("masked_source_keys") or {}).get("kinds")
    return body.where(master.c.entity_type.not_in([_text(kind) for kind in hidden])) if hidden else body


def _masked_links(config: dict) -> dict:
    """A view per fact link by source key whose key a reader cannot use: the column is masked, or `cross_reference`
    leaves out its entity type's keys. Each gives the fact's own key and the surviving master's id."""
    hidden_keys = set((config.get("masked_source_keys") or {}).get("kinds", []))
    views = {}
    for fact in (item for item in config["objects"] if item["kind"] == "fact"):
        schema, table = fact["source"].split(".", 1)
        for link in fact.get("links", []):
            masked = [*config["masked_identifiers"], *fact.get("masked", [])]
            if not link.get("source_code") or not (link["column"] in masked or hidden_keys & set(link["kinds"])):
                continue
            rows = sa.table(table, *map(sa.column, [*fact["key"], link["column"]]), schema=schema)
            bound = sa.and_(_binding.c.source_code == _text(link["source_code"]), _binding.c.source_key == rows.c[link["column"]])
            joined, master = _surviving(rows.join(_binding, bound), _binding.c.master_id)
            named = [table, link["role"], link["kinds"][0]]
            if link["role"] == link["kinds"][0]:
                named.pop()
            views["_".join(named)] = sa.select(
                *(rows.c[k] for k in fact["key"]), master.c.entity_id).select_from(joined)
    return views


def selects(config: dict) -> dict:
    """Every master view's select, by view name, from Gold's assembled configuration."""
    views = {}
    for item in config.get("objects", []):
        if item["kind"] != "dimension":
            continue
        kind = item["master_kind"]
        master = _master.alias("master")
        views[kind] = sa.select(master.c.entity_id, _name(master, config).label("name"), master.c.status).where(
            master.c.entity_type == _text(kind), master.c.canonical_id == master.c.entity_id)
    if not views:  # an unassembled rules folder lists none: dropping every view on that would empty the masters
        raise ValueError("The rules hold no master dimension: assemble them before making the master views")
    return views | {"identifier": _identifiers(config), "cross_reference": _cross_reference(config)} | _masked_links(config)


def master_views(engine, config: dict) -> list[str]:
    """Make the master views; answer the views the schema holds."""
    return set_views(engine, SCHEMA, selects(config))
