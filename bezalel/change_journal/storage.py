"""Journal storage only: indexed reads and a restricted atomic insertion interface."""
from __future__ import annotations

import bezalel_control
import json

from sqlalchemy import BigInteger, Column, DateTime, LargeBinary, MetaData, Table, Text, and_, func, literal_column, select, text

from bezalel.control_contract import runs_on


def event_table(engine):
    name = engine.dialect.name
    runs_on("change_journal", name)
    return Table("journal_event", MetaData(),
        Column("id", BigInteger), Column("producer", Text), Column("event_key", Text),
        Column("key_hash", LargeBinary(32)), Column("run_id", Text), Column("source", Text), Column("feed", Text),
        Column("event_type", Text), Column("occurred_at", Text), Column("recorded_at", DateTime(timezone=True)),
        Column("canonical_body", Text), Column("canonical_hash", Text),
        schema="journal")


def readable_table(engine):
    event = event_table(engine)
    return Table("event_records", MetaData(),
        *(Column(c.name, c.type) for c in event.c), schema=event.schema)


def reader(engine):
    """A connection for a read: the journal's events never change, so no snapshot is needed and BEGIN and ROLLBACK
    around each read (half of the journal's statements on a hosted store) are not sent."""
    return engine.connect().execution_options(isolation_level="AUTOCOMMIT")


def transport_row(row):
    value = dict(row)
    value["recorded_at"] = value["recorded_at"].isoformat()
    return {key: value[key] for key in ("id", "canonical_body", "canonical_hash", "recorded_at")}


RECORD = "SELECT journal.record_event(:b,:h)"


def record_event(engine, body, content_hash):
    with engine.begin() as conn:
        conn.execute(text(RECORD), {"b": body, "h": content_hash})


def record_events(engine, items):
    """Every (body, content hash) in one transaction: a refused batch rolls back whole. Recording is idempotent,
    so a caller replays the rest singly."""
    if not items:
        return
    with engine.begin() as conn:
        # One statement for the file set: a hosted store costs a round trip a statement.
        conn.execute(text("SELECT journal.record_event(t.b,t.h) FROM unnest(CAST(:b AS text[]),CAST(:h AS text[])) AS t(b,h)"),
                     {"b": [body for body, _ in items], "h": [content_hash for _, content_hash in items]})


def key_condition(engine, table, producer, event_key):
    return and_(table.c.producer == producer, table.c.key_hash == bytes.fromhex(bezalel_control.hash_text(event_key)), table.c.event_key == event_key)


def get_event(engine, producer, event_key):
    table = readable_table(engine)
    with reader(engine) as conn:
        query = select(table).where(key_condition(engine, table, producer, event_key))
        row = conn.execute(query).mappings().first()
    return transport_row(row) if row else None


def get_events(engine, producer, event_keys):
    """{event_key: stored row} of the keys the journal holds: one read of up to 400 keys, one connection.
    The full key is compared here, as `found_events` does, so a hash collision names nothing."""
    table = readable_table(engine)
    wanted = list(dict.fromkeys(event_keys))
    found = {}
    with reader(engine) as conn:
        for start in range(0, len(wanted), 400):
            query = select(table).where(hashed_keys_condition(engine, table, producer, wanted[start:start+400]))
            for row in conn.execute(query).mappings():
                key = row["event_key"]
                if key in wanted: found[key] = transport_row(row)
    return found


def list_events(engine, *, source=None, feed=None, run_id=None, limit=100, after=0):
    table = readable_table(engine)
    query = select(table).where(table.c.id > after)
    for column, value in ((table.c.source, source), (table.c.feed, feed), (table.c.run_id, run_id)):
        if value is not None:
            query = query.where(column == value)
    with reader(engine) as conn:
        return [transport_row(row) for row in conn.execute(query.order_by(table.c.id).limit(limit)).mappings()]


def hashed_keys_condition(engine, table, producer, group):
    return and_(table.c.producer == producer,
                table.c.key_hash.in_([bytes.fromhex(bezalel_control.hash_text(key)) for key in group]))


def find_keys_statement(engine, producer, group):
    table = readable_table(engine)
    return select(table.c.event_key).where(hashed_keys_condition(engine, table, producer, group))


def found_events(engine, producer, keys):
    found = set()
    unique = list(dict.fromkeys(keys))
    # Bound driver parameters; each group uses the producer/key index.
    for start in range(0, len(unique), 400):
        with reader(engine) as conn:
            found.update(conn.execute(find_keys_statement(engine, producer, unique[start:start+400])).scalars())
    # The full original key is verified even in the theoretical case of a hash collision.
    return found.intersection(keys)


def key_prefixes(engine, producer, source, event_type, length):
    """{the first `length` characters of a source's event keys: a run that wrote one}, each prefix once."""
    table = readable_table(engine)
    prefix = func.substring(table.c.event_key, literal_column("1"), literal_column(str(int(length)))).label("prefix")
    each = select(prefix, table.c.run_id).where(
        table.c.source == source, table.c.producer == producer,
        table.c.event_type == event_type).subquery()
    query = select(each.c.prefix, func.min(each.c.run_id)).group_by(each.c.prefix)
    with reader(engine) as conn:
        return {key: str(run) for key, run in conn.execute(query)}


def event_status(engine, *, source=None, feed=None):
    table = readable_table(engine)
    query=select(func.count().label("events"),func.max(table.c.id).label("last_id"))
    for column,value in ((table.c.source,source),(table.c.feed,feed)):
        if value is not None: query=query.where(column==value)
    with reader(engine) as conn:
        counts=conn.execute(query).mappings().one()
    return {"database":engine.url.database,"events":counts["events"],"last_id":counts["last_id"],"source":source,"feed":feed}
