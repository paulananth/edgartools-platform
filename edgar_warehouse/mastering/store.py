"""Every database statement of mastering. The merge never sees SQL, and the two engines differ here only."""

from __future__ import annotations

import io
import json
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path

from . import master_row

BLOCK = 2000
LOCK_CLASS = 74821  # the advisory-lock class of the store; a merge's kind lock is LOCK_CLASS + 1
SCAN_FROM = 50_000  # a lookup of this many keys or more reads the table in one streamed pass; fewer probe it by key (a probe is a
# random read a key: 2,000 keys cost 300 to 630 ms on the hosted store, and a whole table streams at 150,000 rows a second)
CLAIMS = 2000  # the most identifier values one batch claims beside other merges of its kind; more merge alone
WRITTEN = ("master", "file", "delivery", "identifier", "record", "name_key", "review", "withheld", "deferred",
           "lookup", "lookup_progress", "profile")



def read_values(record: dict):
    """The (namespace, value) pairs a record states as identifiers or reads as cross references."""
    for ns, vs in {**(record.get("cross_references") or {}), **(record.get("identifiers") or {})}.items():
        for v in (vs if isinstance(vs, list) else [vs]):
            if v:
                yield ns, v

class NotQuiet(RuntimeError):
    """Another session is merging: the whole store, and any reader that resumes from a change number, waits for a quiet store."""


class Contended(Exception):
    """A merge beside others of its kind met what only a merge alone may do; it is rolled back and merged alone."""


def marks(items) -> str:
    return ",".join(["%s"] * len(items))


def blocks(items):
    items = list(items)
    for at in range(0, len(items), BLOCK):
        yield items[at:at + BLOCK]


class Store:
    dialect = ""
    ignore = ""
    conflict_nothing = ""
    can_share = False  # whether merges of one kind may run side by side on this engine

    def __init__(self, connection):
        self.connection = connection
        self.cursor = connection.cursor()
        self.staged: list[tuple] = []  # the file being merged: (assertion_id, subject, source_code, source_key, lei, body)
        self.changed: set[str] = set()  # the golden records this transaction wrote
        self.number: int | None = None  # this transaction's change number, taken at its first write
        self.shared: str | None = None  # the kind this transaction merges beside others of it, if it does
        self.minted: set[str] = set()  # the golden records this transaction created: no other merge can touch them

    def commit(self) -> None:
        self.number = None
        self.changed.clear()
        self.shared = None
        self.minted.clear()
        try:
            self.connection.commit()
        finally:
            self.release_locks()

    def rollback(self) -> None:
        self.number = None
        self.changed.clear()
        self.shared = None
        self.minted.clear()
        try:
            self.connection.rollback()
        finally:
            self.release_locks()

    def take_number(self) -> int:
        """This transaction's change number: taken once, at its first write, from a counter no merge holds. Each golden record
        is written once, with it. Numbers are not in commit order and a rolled-back merge leaves a gap, so a reader that
        resumes from a number reads a quiet store (`quiet`)."""
        if self.number is None:
            self.number = self.next_number()
        return self.number

    def next_number(self) -> int:
        raise NotImplementedError

    def quiet(self) -> bool:
        """Whether no other session is merging: every number up to the highest is then committed."""
        raise NotImplementedError

    def close(self) -> None:
        self.release_locks()
        self.connection.close()

    def rows(self, sql: str, values=()) -> list[tuple]:
        self.cursor.execute(sql, list(values))
        return list(self.cursor.fetchall())

    def insert(self, table: str, columns: tuple, rows: list) -> None:
        for block in blocks(rows):
            one = "(" + marks(columns) + ")"
            self.cursor.execute(f"insert {self.ignore} into {table}({','.join(columns)}) values "
                                + ",".join([one] * len(block)) + self.conflict_nothing,
                                [value for row in block for value in row])

    def take_lock(self, kind: str | None = None, *, shared: bool = False) -> None:
        """A merge takes its kind's lock only, so merges of two kinds run together. Of one kind, merges that only join
        existing golden records share the kind's lock and run side by side (`shared`); one that creates or merges golden
        records holds it alone. With no kind, the whole store (`clear`): it refuses while any merge is open and holds the
        store lock against another clear. The database frees a lock when its holder commits or dies. There is no lock table."""
        if kind is None:
            if not self.quiet():
                raise NotQuiet("A merge is running: clear the store when no load runs")
            self.lock_store()
            return
        self.lock_kind(kind, shared=shared)
        self.shared = kind if shared else None

    def lock_masters(self, entities) -> None:
        """Beside other merges of its kind: hold these golden records until commit, so two merges that change one
        read each other's members in turn. A golden record not stored yet is one only a merge alone creates."""
        if not self.shared:
            return
        wanted = sorted(set(entities) - self.minted)  # one this merge created is not stored for others to hold
        held = set()
        for block in blocks(wanted):
            held.update(r[0] for r in self.rows(f"select entity_id from mastering_master where entity_id in ({marks(block)}) "
                                                "order by entity_id for update", block))
        if held != set(wanted):
            raise Contended("a golden record this merge would create")

    def claim_identifiers(self, rows: list) -> None:
        """Beside other merges of its kind: the identifier values this merge gives a golden record that does not hold
        them yet are locked until commit, then read again. One that another golden record of the kind holds is a
        decision for a merge alone."""
        if not self.shared or not rows:
            return
        wanted = defaultdict(set)
        for namespace, value, _ in rows:
            wanted[namespace].add(value)
        stored = set(self.holders(wanted))
        new = sorted({row for row in rows if tuple(row) not in stored})
        if not new:
            return
        if len({(n, v) for n, v, _ in new}) > CLAIMS:
            raise Contended("more identifier values than one merge claims beside others")
        self.lock_values(sorted({f"{n}:{v}" for n, v, _ in new}))
        wanted = defaultdict(set)
        for namespace, value, _ in new:
            wanted[namespace].add(value)
        others = {(n, v, e) for n, v, e in self.holders(wanted)} - set(new)
        kinds = self.kinds({e for _, _, e in others})
        if any(kinds.get(e) == self.shared for _, _, e in others):
            raise Contended("an identifier another golden record of this kind holds")

    def lock_values(self, values: list[str]) -> None:
        raise NotImplementedError

    def lock_store(self) -> None:
        raise NotImplementedError

    def lock_kind(self, kind: str, *, shared: bool = False) -> None:
        raise NotImplementedError

    def release_locks(self) -> None:
        return

    def file_done(self, key: str) -> bool:
        return bool(self.rows("select 1 from mastering_file where file_key=%s", [key]))

    def done_files(self, keys) -> dict:
        found = {}
        for block in blocks(keys):
            found.update(self.rows(f"select file_key,records from mastering_file where file_key in ({marks(block)})", block))
        return found

    def known_assertions(self, ids) -> set:
        """Which of these assertions the store already holds."""
        found = set()
        for block in blocks(sorted(set(ids))):
            found.update(row[0] for row in self.rows(
                f"select assertion_id from mastering_record where assertion_id in ({marks(block)})", block))
        return found

    def add_delivery(self, key: str, rows: list) -> None:
        """What one file delivered, by source: its records, how many the store already held, and its set-asides.
        A file delivered again keeps its first count."""
        have = {row[0] for row in self.rows("select source_code from mastering_delivery where file_key=%s", [key])}
        fresh = [(key, source, *counts) for source, *counts in rows if source not in have]
        if fresh:
            self.insert("mastering_delivery", ("file_key", "source_code", "records", "repeated", "deferred"), fresh)

    def finish_file(self, key: str, records: int) -> None:
        self.cursor.execute("insert into mastering_file(file_key,records) values (%s,%s)", [key, records])

    def last_file(self) -> int:
        return self.rows("select coalesce(max(changed_file),0) from mastering_master")[0][0]

    def load_stage(self, records: list, name_keys: list) -> None:
        """The file's records stay in memory for its merge; only its name keys are written."""
        self.staged = list(records)
        if name_keys:  # in order, so two merges writing shared keys wait for each other without a deadlock
            self.insert("mastering_name_key", ("role", "value", "subject"), sorted(name_keys))

    def holders(self, wanted: dict) -> list[tuple]:
        """Who holds each wanted identifier: {namespace: values}."""
        found = []
        for namespace, values in wanted.items():
            for block in blocks(sorted(set(values))):
                found += self.rows("select distinct namespace,value,entity_id from mastering_identifier "
                                   f"where namespace=%s and value in ({marks(block)})", [namespace, *block])
        return found

    def identifiers_of(self, entities, namespaces) -> dict:
        """The values each golden record holds of the given identifiers: {entity: {namespace: {values}}}."""
        found = defaultdict(lambda: defaultdict(set))
        for block in blocks(sorted(entities)):
            for entity, namespace, value in self.rows(
                    "select entity_id,namespace,value from mastering_identifier "
                    f"where namespace in ({marks(namespaces)}) and entity_id in ({marks(block)})", [*namespaces, *block]):
                found[entity][namespace].add(value)
        return found

    def waiting_record(self, subject: str) -> dict | None:
        """The stored body of a record that has no golden record yet (it waits in a review), or None."""
        found = self.rows("select body from mastering_record where subject=%s and entity_id is null", [subject])
        return json.loads(found[0][0]) if found else None

    def has_open_review(self, subject: str, reason: str) -> bool:
        return bool(self.rows("select 1 from mastering_review where subject=%s and reason=%s and open_review=1",
                              [subject, reason]))

    def bind_record(self, subject: str, entity: str, body: dict | None = None) -> None:
        """Give a waiting record its golden record, and its body when a steward changed it."""
        self.cursor.execute("update mastering_record set entity_id=%s,bound_id=%s where subject=%s and entity_id is null",
                            [entity, entity, subject])
        if body is not None:
            self.cursor.execute("update mastering_record set body=%s where subject=%s", [json.dumps(body), subject])

    def kinds(self, entities) -> dict:
        """The entity type of each golden record, read from its column."""
        found = {}
        for block in blocks(sorted(entities)):
            found.update(self.rows(f"select entity_id,kind from mastering_master where entity_id in ({marks(block)})", block))
        return found

    def add_identifiers(self, rows: list) -> None:
        if rows:
            self.claim_identifiers(rows)
            self.insert("mastering_identifier", ("namespace", "value", "entity_id"), rows)

    scans = False  # whether this engine streams a table (`stream`); one that does not probes by key

    def stream(self, sql: str, values=()):
        """The rows of one query as they arrive, never all held at once."""
        raise NotImplementedError

    def bound(self, subjects) -> dict:
        subjects = list(subjects)
        if self.scans and len(subjects) >= SCAN_FROM:
            wanted = set(subjects)
            return {subject: entity for subject, entity in self.stream(
                "select subject,entity_id from mastering_record where entity_id is not null") if subject in wanted}
        found = {}
        for block in blocks(subjects):
            found.update(self.rows("select subject,entity_id from mastering_record "
                                   f"where entity_id is not null and subject in ({marks(block)})", block))
        return found

    def bindings(self) -> list[tuple]:
        """(source code, source key, kind, master) of every source record that has its golden record now: what a
        silver row joins to find its master. A merged-away master's records already point to its survivor."""
        return self.rows("select distinct r.source_code,r.source_key,m.kind,r.entity_id from mastering_record r "
                         "join mastering_master m on m.entity_id=r.entity_id")

    held_back_from = "from mastering_deferred where reason like 'classification%%'"
    held_back_select = f"select source_code,reason,body {held_back_from}"

    def held_back_sources(self) -> list[str]:
        """The source codes of the records a classification rule held back."""
        return [code for (code,) in self.rows(f"select distinct source_code {self.held_back_from}")]

    def held_back(self, paths) -> Iterator:
        """(source code, reason, body) of every record a classification rule held back by its verdict: the Set Aside
        records. `paths` are the raw record's paths the caller reads (an engine may send only those, as JSON)."""
        return self.stream(self.held_back_select) if self.scans else iter(self.rows(self.held_back_select))

    def members_bound(self, entities) -> dict:
        found = {}
        for block in blocks(entities):
            found.update(self.rows(f"select subject,entity_id from mastering_record where entity_id in ({marks(block)})", block))
        return found

    def member_bodies(self, entities) -> list[str]:
        found = []
        for block in blocks(entities):
            found += [row[0] for row in self.rows(f"select body from mastering_record where entity_id in ({marks(block)})", block)]
        return found

    def oldest(self, entities) -> list[str]:
        return [row[0] for row in self.rows(f"select entity_id from mastering_master where entity_id in ({marks(entities)}) "
                                            "order by created_at,entity_id", list(entities))]

    def repoint(self, keep: str, gone: str) -> None:
        held = self.rows("select namespace,value from mastering_identifier where entity_id=%s", [gone])
        self.cursor.execute("delete from mastering_identifier where entity_id=%s", [gone])
        self.add_identifiers([(namespace, value, keep) for namespace, value in held])
        self.cursor.execute("update mastering_record set entity_id=%s where entity_id=%s", [keep, gone])

    def named(self, role: str, values: list) -> list[tuple]:
        """(value, subject, source, master) of the stored records under each name key."""
        found = []
        for block in blocks(values):
            found += self.rows("select k.value,r.subject,r.source_code,r.entity_id from mastering_name_key k "
                               f"join mastering_record r on r.subject=k.subject where k.role=%s and k.value in ({marks(block)})",
                               [role, *block])
        return found

    def split(self, keep: str, gone: str) -> list[tuple]:
        """A merged-away master's records return to it: a record keeps the master it was first bound to."""
        self.cursor.execute("update mastering_record set entity_id=%s where entity_id=%s and bound_id=%s", [gone, keep, gone])
        self.cursor.execute("delete from mastering_identifier where entity_id=%s", [keep])
        return self.rows("select subject,entity_id,body from mastering_record where entity_id in (%s,%s)", [keep, gone])

    def name_pairs(self, role: str, holder_source: str, source: str, holders: list) -> list[tuple]:
        """(candidate, holder) bodies: a waiting candidate with a holder of this file, then a candidate of this file."""
        found = set()
        asked = set(holders)
        held_here = defaultdict(list)  # holders of this file, by subject
        for _, subject, held_source, _, _, body in self.staged:
            if held_source == holder_source:
                held_here[subject].append(body)
        if holders:
            keys = []
            for block in blocks(sorted(s for s in held_here if s in asked)):
                keys += self.rows(f"select subject,value from mastering_name_key where role=%s and subject in ({marks(block)})",
                                  [role, *block])
            waiting = defaultdict(list)  # waiting candidates of the other source, by the value they carry
            for block in blocks(sorted({value for _, value in keys})):
                for lei, body in self.rows("select lei,body from mastering_record where entity_id is null and source_code=%s "
                                           f"and lei in ({marks(block)})", [source, *block]):
                    waiting[lei].append(body)
            found.update((candidate, body) for subject, value in keys for candidate in waiting[value]
                         for body in held_here[subject])
        here = [(lei, body) for _, _, candidate_source, _, lei, body in self.staged if candidate_source == source and lei is not None]
        keys = []
        for block in blocks(sorted({lei for lei, _ in here})):
            keys += self.rows(f"select value,subject from mastering_name_key where role=%s and value in ({marks(block)})",
                              [role, *block])
        by_value = defaultdict(set)
        for value, subject in keys:
            by_value[value].add(subject)
        stored = defaultdict(list)  # holders already stored, by subject
        for block in blocks(sorted({subject for _, subject in keys})):
            for subject, body in self.rows("select subject,body from mastering_record where source_code=%s "
                                           f"and subject in ({marks(block)})", [holder_source, *block]):
                stored[subject].append(body)
        for lei, candidate in here:
            for subject in by_value[lei]:
                found.update((candidate, body) for body in [*held_here[subject], *stored[subject]])
        return list(found)

    def lei_held(self, entities) -> dict:
        held = defaultdict(set)
        for entity, value in self.rows("select entity_id,value from mastering_identifier where namespace='lei' "
                                       f"and entity_id in ({marks(entities)})", list(entities)):
            held[entity].add(value)
        return held

    def save_records(self, bound: dict) -> None:
        """The file's records with their masters, in one write. Older rows of the same subjects follow."""
        self.insert("mastering_record", ("assertion_id", "subject", "entity_id", "bound_id", "source_code", "source_key", "lei", "body"),
                    [(assertion, subject, bound.get(subject), bound.get(subject), source, key, lei, body)
                     for assertion, subject, source, key, lei, body in self.staged])
        older = []
        for block in blocks(sorted(bound)):
            older += [(bound[subject], assertion) for assertion, subject, entity in self.rows(
                "select assertion_id,subject,entity_id from mastering_record "
                f"where subject in ({marks(block)})", block) if entity != bound[subject]]
        # One statement a block, never one a row: a row costs a round trip, and a load that binds records stored
        # before their golden record existed has an older row for every record of the batch.
        for block in blocks(older):
            golden = "case assertion_id " + "when %s then %s " * len(block) + "end"
            pairs = [value for entity, assertion in block for value in (assertion, entity)]
            self.cursor.execute(f"update mastering_record set bound_id=coalesce(bound_id,{golden}),entity_id={golden} "
                                f"where assertion_id in ({marks(block)})",
                                [*pairs, *pairs, *(assertion for _, assertion in block)])

    def update_records(self, records: list[tuple[str, str]]) -> None:
        """Retain newly computed matching evidence on the same source assertion, under the file lock."""
        self.cursor.executemany("update mastering_record set body=%s where assertion_id=%s",
                                [(body, assertion_id) for assertion_id, body in records])

    def add_decision(self, body: dict, left, right) -> None:
        self.insert("mastering_decision", ("decision_id", "operation", "left_id", "right_id", "body"),
                    [(body["decision_id"], body["operation"], left, right, json.dumps(body))])

    def add_binds(self, decisions: list[dict]) -> None:
        """The bind decisions of a file: one row per source record bound, read as the decision at its time (a later
        merge moves the record, and `mastering_record` holds where it is now). A replay writes nothing twice."""
        self.insert("mastering_decision", ("decision_id", "operation", "left_id", "right_id", "body"),
                    [(d["decision_id"], "bind", d["subject"], d["entity_id"], json.dumps(d, separators=(",", ":")))
                     for d in decisions])

    def decisions_about(self, entities) -> list[dict]:
        return [json.loads(row[0]) for row in self.rows(
            "select body from mastering_decision where operation in ('merge','exclude','reverse') "
            f"and (left_id in ({marks(entities)}) or right_id in ({marks(entities)}))", [*entities, *entities])]

    def merges(self) -> list[tuple]:
        return self.rows("select decision_id,left_id,right_id from mastering_decision where operation='merge' "
                         "and decision_id not in (select right_id from mastering_decision where operation='reverse')")

    def overrides(self, subjects) -> list[dict]:
        found = []
        for block in blocks(subjects):
            found += [json.loads(row[0]) for row in self.rows(
                f"select d.body from mastering_decision d where d.operation='override' and d.left_id in ({marks(block)}) "
                "and d.decision_id not in (select right_id from mastering_decision where operation='revoke')", block)]
        return found

    def add_withheld(self, rows: list) -> None:
        if rows:
            self.insert("mastering_withheld", ("subject", "namespace", "raw"), rows)

    def withheld(self, subjects) -> dict:
        found = defaultdict(list)
        for block in blocks(subjects):
            for subject, namespace, raw in self.rows(
                    f"select subject,namespace,raw from mastering_withheld where subject in ({marks(block)})", block):
                found[subject].append({"namespace": namespace, "raw": raw})
        return dict(found)

    def in_review(self, subjects, *, except_reason: str) -> set:
        """The subjects with an open review for any reason but `except_reason`: a record an earlier rule sent to a
        data steward is not joined or created for by a later one."""
        found = set()
        for block in blocks(subjects):
            found.update(r[0] for r in self.rows(
                f"select subject from mastering_review where open_review=1 and reason<>%s and subject in ({marks(block)})",
                [except_reason, *block]))
        return found

    def close_reviews(self, reason: str, subjects) -> None:
        for block in blocks(subjects):
            self.cursor.execute(f"update mastering_review set open_review=0 where reason=%s and subject in ({marks(block)})", [reason, *block])
            self.cursor.execute(f"delete from mastering_name_key where role='waiting' and subject in ({marks(block)})", block)

    # A record that waits is findable by the identifiers it states: role `waiting` of `mastering_name_key`, value
    # `<namespace>:<value>`, and one `:` row for a record that states none (so it is indexed once).
    def index_waiting(self, records: list[dict]) -> None:
        """A waiting record is found by the identifiers it states and by the cross references it reads (lookup only: a golden
        record that holds or gives up that value changes what its rules find)."""
        rows = {("waiting", f"{ns}:{v}"[:64], r["subject"]) for r in records for ns, v in read_values(r)}
        rows |= {("waiting", ":", r["subject"]) for r in records}
        if rows:
            self.insert("mastering_name_key", ("role", "value", "subject"), sorted(rows))

    def waiting_for(self, arrived) -> list[dict]:
        """The waiting records that state an identifier a golden record now holds: `arrived` is {(namespace, value)}."""
        subjects = set()
        for block in blocks(sorted(f"{namespace}:{value}" for namespace, value in arrived)):
            subjects.update(r[0] for r in self.rows(
                f"select distinct subject from mastering_name_key where role='waiting' and value in ({marks(block)})", block))
        subjects = sorted(subjects)
        found = []
        for block in blocks(subjects):
            found += [json.loads(b) for (b,) in self.rows(
                f"select body from mastering_record where entity_id is null and subject in ({marks(block)})", block)]
        return found

    def open_reviews(self, reason: str, rows: list) -> None:
        rows = list(dict(rows).items())  # one review per (subject, reason): two rows of a subject in one command is an error, and the last assertion wins as it would one by one
        for block in blocks(rows):
            self.cursor.execute("insert into mastering_review(subject,reason,assertion_id,open_review) values "
                                + ",".join(["(%s,%s,%s,1)"] * len(block)) + self.review_upsert,
                                [value for subject, assertion in block for value in (subject, reason, assertion)])

    def add_deferred(self, rows: list) -> None:
        if rows:
            self.insert("mastering_deferred", ("deferred_id", "source_code", "reason", "blocking", "body"), rows)

    def write_masters(self, rows: list) -> None:
        """Golden records (entity id, the body survivorship gave), written or changed: the columns a reader selects by, each
        profile as a row and the rest as text (master_row). Each is written once, with the transaction's change number."""
        number = self.take_number()
        split = [(entity, *master_row.split(body)) for entity, body in rows]
        columns = ("entity_id", *master_row.COLUMNS, "body")
        for block in blocks(split):
            one = "(" + ",".join(["%s"] * len(columns)) + ",%s)"
            self.cursor.execute(f"insert into mastering_master({','.join(columns)},changed_file) values "
                                + ",".join([one] * len(block)) + self.master_upsert,
                                [value for entity, held, _, text in block
                                 for value in (entity, *(held[c] for c in master_row.COLUMNS), text, number)])
            entities = [entity for entity, *_ in block]
            self.cursor.execute(f"delete from mastering_profile where entity_id in ({marks(entities)})", entities)
            profiles = [(entity, position, p.get("profile_id"), p.get("role"), p.get("valid_from"), p.get("valid_to"),
                         json.dumps(p, sort_keys=True, separators=(",", ":")))
                        for entity, _, held_profiles, _ in block for position, p in enumerate(held_profiles)]
            self.insert("mastering_profile", ("entity_id", "position", "profile_id", "role", "valid_from", "valid_to", "body"), profiles)
        self.changed.update(entity for entity, _ in rows)

    def keep_identifiers(self, held: dict) -> set:
        """Delete each master's identifier rows that its new body no longer holds, so the table stays the authority;
        answer the (namespace, value) pairs it deleted."""
        dropped = set()
        for block in blocks(sorted(held)):
            for namespace, value, entity in self.rows(
                    f"select namespace,value,entity_id from mastering_identifier where entity_id in ({marks(block)})", block):
                if (namespace, value) not in held[entity]:
                    self.cursor.execute("delete from mastering_identifier where namespace=%s and value=%s and entity_id=%s",
                                        [namespace, value, entity])
                    dropped.add((namespace, value))
        return dropped

    def assembled(self, rows: list) -> dict:
        """Whole golden records, from rows of (entity id, the columns in order, text), put back together with their
        identifiers, members and profiles (master_row.assemble)."""
        entities = [row[0] for row in rows]
        identifiers, subjects, profiles = defaultdict(lambda: defaultdict(list)), defaultdict(list), defaultdict(list)
        for block in blocks(entities):
            for namespace, value, entity in self.rows(
                    f"select namespace,value,entity_id from mastering_identifier where entity_id in ({marks(block)})", block):
                identifiers[entity][namespace].append(value)
            for subject, entity in self.rows(
                    f"select subject,entity_id from mastering_record where entity_id in ({marks(block)})", block):
                subjects[entity].append(subject)
            for entity, body in self.rows(f"select entity_id,body from mastering_profile where entity_id in ({marks(block)}) "
                                          "order by entity_id,position", block):
                profiles[entity].append(json.loads(body))
        return {entity: master_row.assemble(entity, dict(zip(master_row.COLUMNS, values)), text,
                                            {ns: v for ns, v in identifiers[entity].items()}, sorted(set(subjects[entity])),
                                            profiles[entity])
                for entity, *values, text in rows}

    def changes(self, since: int, after: str = "", limit: int = 1000) -> list[tuple]:
        """One page of what changed after a reader's checkpoint: (file, master id, body)."""
        page = (f"select changed_file,entity_id,{','.join(master_row.COLUMNS)},body from mastering_master where {{}} "
                "order by changed_file,entity_id limit %s")
        rows = self.rows(page.format("changed_file=%s and entity_id>%s"), [since, after, limit]) if after else []
        if len(rows) < limit:
            rows += self.rows(page.format("changed_file>%s"), [since, limit - len(rows)])
        bodies = self.assembled([row[1:] for row in rows])
        return [(row[0], row[1], json.dumps(bodies[row[1]])) for row in rows]

    linked_select = "select subject,body from mastering_record where body like %s"

    def linked_records(self):
        """The subject and the stored text of every record that states a link, as they arrive: Rust reads the text, Python
        never parses it."""
        values = ['%"relationships":[{%']
        return self.stream(self.linked_select, values) if self.scans else iter(self.rows(self.linked_select, values))

    def master_states(self, entities) -> dict:
        """What a link reads of each golden record: its kind and status columns and its profile rows, never its text."""
        found = {}
        entities = list(entities)
        if self.scans and len(entities) >= SCAN_FROM:
            wanted = set(entities)
            for entity, kind, status in self.stream("select entity_id,kind,status from mastering_master"):
                if entity in wanted:
                    found[entity] = {"kind": kind, "status": status, "profiles": []}
            for entity, body in self.stream("select entity_id,body from mastering_profile order by entity_id,position"):
                if entity in found:
                    found[entity]["profiles"].append(json.loads(body))
            return {entity: {k: v for k, v in state.items() if v is not None} for entity, state in found.items()}
        for block in blocks(entities):
            for entity, kind, status in self.rows(
                    f"select entity_id,kind,status from mastering_master where entity_id in ({marks(block)})", block):
                found[entity] = {"kind": kind, "status": status, "profiles": []}
            for entity, body in self.rows(f"select entity_id,body from mastering_profile where entity_id in ({marks(block)}) "
                                          "order by entity_id,position", block):
                found[entity]["profiles"].append(json.loads(body))
        return {entity: {k: v for k, v in state.items() if v is not None} for entity, state in found.items()}

    def master_bodies(self, entities) -> dict:
        found = {}
        for block in blocks(entities):
            found.update(self.assembled(self.rows(
                f"select entity_id,{','.join(master_row.COLUMNS)},body from mastering_master where entity_id in ({marks(block)})", block)))
        return found

    def cross_referenced(self, entities) -> list[tuple]:
        """Each master's member records that carry a cross-reference: (master id, record body)."""
        found = []
        for block in blocks(entities):
            found += self.rows("select entity_id,body from mastering_record where body like %s "
                               f"and entity_id in ({marks(block)})", ['%"cross_references":{"%', *block])
        return found

    def lookup_progress(self, pin: str) -> tuple:
        """Where the lookups built under `pin` have reached: (changed file, last master id)."""
        found = self.rows("select changed_file,entity_id from mastering_lookup_progress where pin=%s", [pin])
        return found[0] if found else (-1, "")

    def save_lookups(self, pin: str, entities: list, rows: list, reached: tuple) -> None:
        for block in blocks(entities):
            self.cursor.execute(f"delete from mastering_lookup where entity_id in ({marks(block)})", block)
        self.bulk("mastering_lookup", ("token", "entity_id"), rows)
        self.cursor.execute("delete from mastering_lookup_progress where pin=%s", [pin])
        self.cursor.execute("insert into mastering_lookup_progress(pin,changed_file,entity_id) values (%s,%s,%s)",
                            [pin, *reached])

    def masters_containing(self, text: str, limit: int) -> list:
        """Masters whose stored text holds this, up to the limit."""
        like = text.replace("|", "||").replace("%", "|%").replace("_", "|_")
        rows = self.rows(f"select entity_id,{','.join(master_row.COLUMNS)},body from mastering_master "
                         "where lower(body) like %s escape '|' limit %s", [f"%{like}%", limit])
        bodies = self.assembled(rows)
        return [(row[0], json.dumps(bodies[row[0]])) for row in rows]

    def holding_all(self, tokens: list) -> list[str]:
        """The masters holding every token."""
        tokens = sorted(set(tokens))
        return [row[0] for row in self.rows(
            f"select entity_id from mastering_lookup where token in ({marks(tokens)}) "
            "group by entity_id having count(*)=%s order by entity_id", [*tokens, len(tokens)])]

    def records_named(self, assertions) -> dict:
        """Each named record's source and key: {assertion id: (source code, record key)}."""
        found = {}
        for block in blocks(assertions):
            found.update((assertion, (source, json.loads(body)["record_key"])) for assertion, source, body in self.rows(
                f"select assertion_id,source_code,body from mastering_record where assertion_id in ({marks(block)})", block))
        return found

    def master_file(self, entity: str) -> int:
        return self.rows("select changed_file from mastering_master where entity_id=%s", [entity])[0][0]

    def identifier_holders(self, namespace: str, values) -> list[str]:
        return list(dict.fromkeys(entity for _, entity in self.holders_by_value(namespace, values)))

    def holders_by_value(self, namespace: str, values) -> list[tuple[str, str]]:
        """Each (value, master) pair of the identifier `namespace`, for the values asked."""
        return [(value, entity) for value, entity in self.rows(
            f"select distinct value,entity_id from mastering_identifier where namespace=%s and value in ({marks(values)})",
            [namespace, *values])]

    def totals(self) -> dict:
        masters = self.rows("select count(distinct entity_id) from mastering_record where entity_id is not null")[0][0]
        waiting = self.rows("select count(*) from mastering_review where reason=%s and open_review=1", ["binding_required"])[0][0]
        return {"masters": masters, "waiting": waiting, "set_aside": self.rows("select count(*) from mastering_deferred")[0][0]}


SCHEMA = "mdm"  # PostgreSQL: the mastering tables live in MDM's own schema, never in `public` (operator, 2026-11-21: "mdm schema never use public")


class Postgres(Store):
    dialect = "postgresql"
    can_share = True
    conflict_nothing = " on conflict do nothing"
    master_upsert = (" on conflict(entity_id) do update set body=excluded.body,kind=excluded.kind,status=excluded.status,"
                     "canonical_id=excluded.canonical_id,policy_digest=excluded.policy_digest,kind_version=excluded.kind_version,"
                     "changed_file=excluded.changed_file where (mastering_master.body,mastering_master.kind,mastering_master.status,"
                     "mastering_master.canonical_id,mastering_master.policy_digest,mastering_master.kind_version) is distinct from "
                     "(excluded.body,excluded.kind,excluded.status,excluded.canonical_id,excluded.policy_digest,excluded.kind_version)")
    review_upsert = " on conflict(subject,reason) do update set assertion_id=excluded.assertion_id,open_review=1"

    scans = True

    def held_back_snapshot(self) -> None:
        """Read deferred identity and any needed bodies from the same snapshot."""
        self.cursor.execute("set transaction isolation level repeatable read read only")

    def held_back_digest(self) -> str:
        """Hash content-addressed deferred identities. The tuple version also detects a corrected stored row."""
        return self.rows(
            f"""with groups as (
                select left(md5(deferred_id), 2) as bucket,
                       encode(sha256(convert_to(string_agg(
                           json_build_array(deferred_id, source_code, reason, xmin::text)::text, ''
                           order by deferred_id collate "C"), 'UTF8')), 'hex') as digest
                {self.held_back_from}
                group by left(md5(deferred_id), 2)
            )
            select encode(sha256(convert_to(coalesce(string_agg(digest, '' order by bucket collate "C"), ''),
                                           'UTF8')), 'hex') from groups"""
        )[0][0]

    # Every table a link is calculated from, each row named by its key.
    LINK_INPUTS = (("mastering_record", "assertion_id"), ("mastering_master", "entity_id"),
                   ("mastering_profile", "entity_id || '/' || position"))

    def links_input_digest(self) -> str:
        """What the links are calculated from, as one digest: for each table a link reads, its row count and the sum of a
        hash of each row's key and version (`xmin`, which a changed or rewritten row takes anew). The sum is order-free,
        so the database reads each table once and sorts nothing."""
        from edgar_warehouse.control_contract import digest

        return digest([self.rows(f"select count(*), coalesce(sum(hashtextextended(({key}) || xmin::text, 0)::numeric), 0)::text "
                                 f"from {table}")[0] for table, key in self.LINK_INPUTS])

    def held_back(self, paths) -> Iterator:
        """Each held-back body cut in the database to its Probable Kind and the raw record's `paths`: a body's bulk (the
        whole filing as read) never crosses the network."""
        tree: dict = {}
        for path in paths:
            parts = path.split(".")
            if not all(part and part.lower() != "null" and all(ch.isalnum() or ch in "_$" for ch in part) for part in parts):
                return super().held_back(paths)  # a path the cut cannot name safely: the whole body
            node = tree
            for part in parts[:-1]:
                node = node.setdefault(part, {})
                if node is None:
                    break
            else:
                node[parts[-1]] = None

        def cut(node: dict, at: list[str]) -> str:
            return "json_build_object(" + ", ".join(
                f"'{name}', " + (cut(child, at + [name]) if isinstance(child, dict) else
                                 "b.raw_record#>'{" + ",".join([*at, name]) + "}'")
                for name, child in node.items()) + ")"

        raw = cut(tree, []) if tree else "'{}'::json"
        # Extract the raw record once so each identifier path searches only that record.
        return self.stream(
            f"select source_code, reason, json_build_object('probable_kind', b.probable_kind, 'raw_record', {raw})::text "
            "from (select source_code, reason, body " + self.held_back_from + ") held "
            "cross join lateral json_to_record(held.body::json) as b(probable_kind json, raw_record json)"
        )

    # Expand the stored JSON once to select the identity, revision and links. Read only those fields across the network.
    linked_select = (
        "select r.subject, json_build_object('assertion_id', b.assertion_id, 'subject', b.subject, "
        "'source_code', b.source_code, 'record_key', b.record_key, 'publication_key', b.publication_key, "
        "'revision', b.revision, 'mapping_version', b.mapping_version, 'effective_at', b.effective_at, "
        "'kind', b.kind, 'fields', '{}'::json, 'identifiers', 'null'::json, 'profiles', '[]'::json, "
        "'relationships', b.relationships)::text "
        "from mastering_record r cross join lateral json_to_record(r.body::json) as b("
        "assertion_id json, subject json, source_code json, record_key json, publication_key json, "
        "revision json, mapping_version json, effective_at json, kind json, relationships json) "
        "where r.body like %s"
    )

    def stream(self, sql: str, values=()):
        with self.connection.cursor(name="mastering_scan") as cursor:  # a server-side cursor: the rows arrive 50,000 at a time
            cursor.itersize = 50_000
            cursor.execute(sql, list(values))
            yield from cursor

    def bulk(self, table: str, columns: tuple, rows: list) -> None:
        def clean(value):
            return "\\N" if value is None else value.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n")
        text = io.StringIO("".join("\t".join(clean(value) for value in row) + "\n" for row in rows))
        self.cursor.copy_expert(f"copy {table}({','.join(columns)}) from stdin", text)

    def lock_store(self) -> None:
        self.rows("select pg_advisory_xact_lock(%s, 1)", [LOCK_CLASS])

    def lock_kind(self, kind: str, *, shared: bool = False) -> None:
        name = "pg_advisory_xact_lock_shared" if shared else "pg_advisory_xact_lock"
        self.rows(f"select {name}(%s, hashtext(%s))", [LOCK_CLASS + 1, kind])

    def lock_values(self, values: list[str]) -> None:
        for block in blocks(values):
            self.rows("select pg_advisory_xact_lock(%s, hashtext(v)) from (select unnest(%s::text[]) v order by 1) s",
                      [LOCK_CLASS + 2, block])

    def next_number(self) -> int:
        return self.rows("select nextval('mastering_number')")[0][0]

    def quiet(self) -> bool:
        """No other session holds a kind lock (pg_locks; this session's own locks are left out)."""
        return not self.rows("select 1 from pg_locks where locktype='advisory' and classid::bigint=%s and granted "
                             "and pid<>pg_backend_pid() limit 1", [LOCK_CLASS + 1])


class MySQL(Store):
    dialect = "mysql"
    ignore = "ignore"
    master_upsert = (" as new on duplicate key update changed_file=if(mastering_master.body=new.body and mastering_master.kind<=>new.kind"
                     " and mastering_master.status<=>new.status and mastering_master.canonical_id<=>new.canonical_id"
                     " and mastering_master.policy_digest<=>new.policy_digest and mastering_master.kind_version<=>new.kind_version,"
                     "mastering_master.changed_file,new.changed_file),body=new.body,kind=new.kind,status=new.status,"
                     "canonical_id=new.canonical_id,policy_digest=new.policy_digest,kind_version=new.kind_version")
    review_upsert = " as new on duplicate key update assertion_id=new.assertion_id,open_review=1"
    def __init__(self, connection):
        super().__init__(connection)
        self.held: list[str] = []
        # Each statement reads what is committed, as on PostgreSQL: a number is read after its lock is held.
        self.cursor.execute("set session transaction isolation level read committed")

    def bulk(self, table: str, columns: tuple, rows: list) -> None:
        self.insert(table, columns, rows)

    def _acquire(self, name: str, timeout: int) -> bool:
        got = self.rows("select get_lock(%s, %s)", [name, timeout])[0][0]
        if int(got or 0) != 1:
            return False
        self.held.append(name)
        return True

    def lock_store(self) -> None:
        if not self._acquire("mastering-store", 86400):
            raise TimeoutError("Mastering store lock was not acquired")

    def lock_kind(self, kind: str, *, shared: bool = False) -> None:
        if shared:
            raise ValueError("MySQL merges one kind at a time")
        if not self._acquire(f"mastering-kind-{kind}", 86400):
            raise TimeoutError(f"Mastering lock for {kind} was not acquired")

    def next_number(self) -> int:
        """An auto-increment row: the counter is allocated outside the transaction, so no merge holds it."""
        self.cursor.execute("insert into mastering_number() values ()")
        return self.rows("select last_insert_id()")[0][0]

    def quiet(self) -> bool:
        """No other session holds the kind lock of any kind the policy names (`is_used_lock` is the holder's connection;
        this session's own locks are left out)."""
        from edgar_warehouse.rules import files

        mine = self.rows("select connection_id()")[0][0]
        for kind in files.policy()["kinds"]:
            holder = self.rows("select is_used_lock(%s)", [f"mastering-kind-{kind}"])[0][0]
            if holder not in (None, mine):
                return False
        return True

    def release_locks(self) -> None:
        for name in self.held:
            self.cursor.execute("select release_lock(%s)", [name])
        self.held.clear()


def open_store(engine) -> Store:
    selected = {"postgresql": Postgres, "mysql": MySQL}.get(engine.dialect.name)
    if selected is None:
        raise ValueError("Mastering supports PostgreSQL and MySQL")
    opened = selected(engine.raw_connection())
    if engine.dialect.name == "postgresql":
        opened.cursor.execute(f"set search_path to {SCHEMA}")
        opened.connection.commit()  # a session setting, kept past later rollbacks
    return opened


def install(engine, *, runtime_role: str) -> None:
    """Create the tables, drop any mastering table the code no longer uses, then let the runtime merge
    without changing structure or decisions."""
    source = (Path(__file__).parent / "schema" / f"{engine.dialect.name}.sql").read_text()
    grantee = f'"{runtime_role}"' if engine.dialect.name == "postgresql" else f"'{runtime_role}'@'%%'"
    schema = "current_schema()" if engine.dialect.name == "postgresql" else "database()"
    used = {f"mastering_{name}" for name in (*WRITTEN, "decision", *(("number",) if engine.dialect.name == "mysql" else ()))}
    with engine.begin() as conn:
        if engine.dialect.name == "postgresql":
            conn.exec_driver_sql(f"create schema if not exists {SCHEMA}")
            conn.exec_driver_sql(f"set local search_path to {SCHEMA}")
            conn.exec_driver_sql(f'grant usage on schema {SCHEMA} to {grantee}')
        for statement in source.split(";"):
            if statement.strip():
                conn.exec_driver_sql(statement)
        present = conn.exec_driver_sql(f"select table_name from information_schema.tables where table_schema={schema}")
        for (name,) in present.fetchall():
            if name.startswith("mastering_") and name not in used:
                conn.exec_driver_sql(f"drop table {name}")
        for name in WRITTEN:
            conn.exec_driver_sql(f"grant select,insert,update,delete on mastering_{name} to {grantee}")
        if engine.dialect.name == "postgresql":
            conn.exec_driver_sql(f"grant usage,select on sequence mastering_number to {grantee}")  # the change counter
        else:
            conn.exec_driver_sql(f"grant select,insert on mastering_number to {grantee}")
        conn.exec_driver_sql(f"grant select,insert on mastering_decision to {grantee}")
