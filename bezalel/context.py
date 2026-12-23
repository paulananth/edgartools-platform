"""`bezalel context`: small, self-explaining answers for agents.

Profiling ticket 05; `docs/specs/agent-context/spec.md` §3. One command reads
MDM's context through read-only connections and answers in JSON of at most
8 KB: names first, what the thing is, where each value came from, and what an
agent can ask next. It names no identifier or relationship type, and no entity type
beyond MDM's own storage (companies keep their own versioned table): the entity types
come from MDM, their meanings from RDM code set `entity-types`.

A subject that is no master entity type and not `relationship` is a code set: it is
read from RDM (`bezalel/rdm/context.py`, the rdm schema of the data database). The
subject `silver` is a silver table's spec (`bezalel/silver_writer/context.py`,
the silver schema of the data database).
"""

from __future__ import annotations

import argparse
import json
import re
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime

LIMIT_BYTES = 8192
MAX_HOPS = 3
# The most links one relationship answer walks before it stops and says so.
WALK_CAP = 1000
# A string longer than this is clipped in an answer, and the answer says so.
CLIP = 1000
RELATED_INLINE = 10
SEARCH_MAX = 20
PROG = "bezalel context"


class ContextError(Exception):
    """What was wrong, and the command that would work."""

    def __init__(self, message: str, command: str):
        super().__init__(message)
        self.command = command


def register(subparsers: argparse._SubParsersAction) -> None:
    parser = subparsers.add_parser(
        "context",
        help="Read context for an agent: an entity, its relationships, or a code, as JSON of at most 8 KB",
        description=(
            "Look up a master entity by its id or by <namespace>:<value>, list an "
            "entity's relationships, or look up a code of a code set (or search its labels). Read only. "
            "Answers are JSON of at most 8 KB; follow next_step."
        ),
    )
    parser.add_argument("subject", help="A master entity type (company, person, ...), 'relationship', 'silver', or a code set")
    parser.add_argument("key", nargs="?", help="An entity id, <namespace>:<value> for an identifier, or a code")
    parser.add_argument("--search", help="Words to find in a code set's labels, in place of a code")
    parser.add_argument("--limit", type=int, default=5, help=f"How many search matches (1-{SEARCH_MAX})")
    parser.add_argument("--as-of", help="Business time, for relationships and code sets (ISO time with a zone)")
    parser.add_argument("--as-at", help="Recording time, for code sets (ISO time with a zone)")
    parser.add_argument("--hops", type=int, default=1, help=f"Relationships: how far to walk (1-{MAX_HOPS})")
    parser.add_argument("--type", dest="relationship_type", default="", help="Relationships: one type only")
    parser.add_argument("--detail", choices=("brief", "full"), default="brief")
    parser.add_argument("--page", help="The next_page token of an earlier answer")
    parser.set_defaults(handler=_handle)


@dataclass(frozen=True)
class Store:
    """Where one kind of subject is read: its login's variable, whether that
    login reads as MDM's application role, and how to check the store."""

    name: str
    variable: str
    application_role: bool
    check: str
    reader: str  # module:class, imported only when used


# One entry per store (GoF consult, ticket 05 RDM part): silver specs add one.
STORES = {
    "MDM": Store("MDM", "mdm", True, "bezalel mdm init", "bezalel.context:Context"),
    "RDM": Store("RDM", "rdm", False, "bezalel rdm init", "bezalel.rdm.context:CodeContext"),
    "SILVER": Store("silver", "silver", False, "bezalel silver init",
                    "bezalel.silver_writer.context:TableContext"),
}


def store_for(subject: str) -> Store:
    """A master entity type or `relationship` is MDM's, `silver` is the silver schema's; any other subject is a code set."""
    from bezalel.rules.files import context_subjects

    if subject == "silver":
        return STORES["SILVER"]
    return STORES["MDM" if subject in context_subjects() else "RDM"]


def _handle(args: argparse.Namespace) -> int:
    import importlib

    store = store_for(args.subject)
    try:
        engine = _engine(store, args.subject)
        try:
            module, name = store.reader.split(":")
            answer = getattr(importlib.import_module(module), name)(engine).answer(args)
        finally:
            engine.dispose()
        code = 0
    except ContextError as error:
        answer, code = {"error": str(error), "try": error.command}, 2
    except Exception as error:  # noqa: BLE001 - a driver message can carry the database address
        answer = {
            "error": f"The {store.name} database could not be read ({type(error).__name__}).",
            "try": f"Check that the loader file is sourced and that {store.name} is initialized ({store.check}).",
        }
        code = 1
    print(json.dumps(answer, ensure_ascii=False))
    return code


def _engine(store: Store = STORES["MDM"], subject: str | None = None):
    import os

    from sqlalchemy import event

    from bezalel.database_connections import store_engine

    from bezalel.database_connections import configured, url_variable

    if not configured(store.variable):
        if store.name == "RDM" and subject:  # a misspelled entity type lands here too
            from bezalel.rules.files import context_subjects

            entity_types = context_subjects() - {"relationship"}

            raise ContextError(f"{subject!r} is not a master entity type ({', '.join(sorted(entity_types))}) or 'relationship'; "
                               f"as a code set it is read from RDM, and {url_variable(store.variable)} is not set.",
                               f"Source the loader file (a login that may read RDM), or name an entity type.")
        raise ContextError(f"{url_variable(store.variable)} is not set.",
                           f"Source the loader file (a login that may read {store.name}), then run the command again.")
    engine = store_engine(store.variable,
        runtime_role=os.environ.get("MDM_APPLICATION_ROLE", "application") if store.application_role else None)

    @event.listens_for(engine, "connect")
    def read_only(dbapi_connection, _):
        with dbapi_connection.cursor() as cursor:
            cursor.execute("SET SESSION TRANSACTION READ ONLY" if engine.dialect.name == "mysql"
                           else "SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
        dbapi_connection.commit()

    return engine


def definitions() -> dict:
    """Each kind's plain words: its code's definition in RDM code set entity-types."""
    from bezalel.rules import files

    return {"kinds": {code["code"]: code["definition"] for code in files.entity_types()}}


def relationship_definitions() -> dict:
    """Each relationship type's plain words: its code's definition in the RDM code set the policy pins (ticket 132)."""
    from bezalel.rules import files

    return {row["code"]: row["definition"] for row in files.pinned_reference("mdm-relationship-types")
            if row["parent_code"] is None}


def parse_time(value: str, flag: str, command: str) -> datetime:
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        moment = None
    if moment is None or moment.tzinfo is None:
        raise ContextError(f"{flag} needs an ISO time with a zone, not {value!r}.", f"{command} {flag} 2026-01-31T00:00:00+00:00")
    return moment.astimezone(UTC)


def page_offset(page: str | None) -> int:
    if page is None:
        return 0
    match = re.fullmatch(r"p(\d{1,6})", page)
    if not match:
        raise ContextError(f"--page {page!r} is not a next_page token.", "Pass the next_page value of the earlier answer, as given.")
    return int(match.group(1))


def _clip(value):
    if isinstance(value, str) and len(value) > CLIP:
        return value[:CLIP] + "…", True
    if isinstance(value, dict):
        clipped = False
        result = {}
        for key, item in value.items():
            result[key], cut = _clip(item)
            clipped |= cut
        return result, clipped
    if isinstance(value, list):
        pairs = [_clip(item) for item in value]
        return [p[0] for p in pairs], any(p[1] for p in pairs)
    return value, False


def _size(answer: dict) -> int:
    return len(json.dumps(answer, ensure_ascii=False).encode("utf-8"))


def fit(answer: dict, list_key: str, offset: int, command: str, view: str = "golden_record WHERE entity_id = '<id>'") -> dict:
    """Cut the answer's one long list at a whole item so it stays within 8 KB.

    `command` is the command that asks for the next page, without --page.
    """
    answer, clipped = _clip(answer)
    if clipped:
        answer["clipped"] = True
    items = answer[list_key]
    if offset > len(items):
        raise ContextError(f"Page p{offset} is past the end ({len(items)} items).", command)
    rest = items[offset:]

    def page(n):
        more = offset + n < len(items)
        shown = {**answer, list_key: rest[:n], "truncated": more or answer.get("truncated", False),
                 "next_page": f"p{offset + n}" if more else None}
        if more:
            shown["next_step"] = f"{command} --page p{offset + n}"
        return shown

    low, high = 0, len(rest)
    while low < high:
        middle = (low + high + 1) // 2
        if _size(page(middle)) <= LIMIT_BYTES:
            low = middle
        else:
            high = middle - 1
    result = page(low)
    if _size(result) > LIMIT_BYTES or (low == 0 and rest):
        # A page with no item would point at itself: say so rather than loop.
        raise ContextError("The answer does not fit in 8 KB.",
                           f"Query the view instead, e.g. SELECT * FROM {view}.")
    return result


class Context:
    def __init__(self, engine):
        self.engine = engine

    @contextmanager
    def _store(self):
        from bezalel.mastering.store import open_store

        store = open_store(self.engine)
        try:
            yield store
        finally:
            store.rollback()
            store.close()

    @contextmanager
    def _silver(self):
        engine = _engine(STORES["SILVER"])
        try:
            with engine.connect() as connection:
                yield connection
        finally:
            engine.dispose()

    def answer(self, args: argparse.Namespace) -> dict:
        from bezalel.mdm.evidence import ENTITY_TYPES

        if args.as_at:
            raise ContextError("MDM keeps current masters, so --as-at reads code sets only.",
                               f"{PROG} {args.subject} {args.key or ''}".rstrip())
        if args.subject == "relationship":
            return self.relationships(args)
        if args.subject not in ENTITY_TYPES:
            raise ContextError(
                f"{args.subject!r} is not a master entity type. Entity types: {', '.join(sorted(ENTITY_TYPES))}, or 'relationship'.",
                f"{PROG} {sorted(ENTITY_TYPES)[0]} <namespace>:<value>",
            )
        if args.as_of:
            raise ContextError("MDM keeps current masters, so --as-of reads relationships only.",
                               f"{PROG} relationship {args.key or '<entity_id>'} --as-of {args.as_of}")
        if args.search is not None:
            raise ContextError("--search reads code sets only. Find a master by an identifier, or by name through "
                               "AutoOntology (the auto-ontology-product-query skill).", f"{PROG} {args.subject} <namespace>:<value>")
        if not args.key:
            raise ContextError(f"Name the {args.subject}: an entity id or <namespace>:<value>.", f"{PROG} {args.subject} <namespace>:<value>")
        return self.entity(args)

    # -- Entities ------------------------------------------------------------

    def _resolve(self, store, entity_type: str | None, key: str) -> str:
        """The entity a key names: an id, or the one entity carrying an identifier."""
        from bezalel.mastering import reads
        from bezalel.rules import files

        if ":" not in key:
            return key
        namespace, value = key.split(":", 1)
        found = reads.carriers(store, files.policy(), entity_type, namespace, value)
        if not found:
            raise ContextError(f"No {entity_type or 'entity'} carries {namespace}:{value}.",
                               f"{PROG} {entity_type or 'company'} <entity_id>")
        if len(found) > 1:
            names = self._names(store, list(found))
            listed = "; ".join(f"{names.get(i, {}).get('name') or '(no name)'} ({i})" for i in sorted(found))
            raise ContextError(
                f"{namespace}:{value} is carried by {len(found)} entities: {listed}. Pick one by its id.",
                f"{PROG} {entity_type or 'relationship'} {sorted(found)[0]}",
            )
        return next(iter(found))

    @staticmethod
    def _names(store, ids: list[str]) -> dict:
        return {key: {"name": _name(body), "kind": body["kind"]} for key, body in store.master_bodies(ids).items()}

    def entity(self, args: argparse.Namespace) -> dict:
        from bezalel.mastering import reads

        with self._store() as store, self._silver() as silver:
            entity_id = self._resolve(store, args.subject, args.key)
            try:
                body = reads.master(store, entity_id)
            except KeyError:
                raise ContextError(f"No {args.subject} {entity_id} in MDM.", f"{PROG} {args.subject} <namespace>:<value>") from None
            if body["kind"] != args.subject:
                raise ContextError(f"{entity_id} is a {body['kind']}, not a {args.subject}.", f"{PROG} {body['kind']} {entity_id}")
            canonical = body["entity_id"]
            records = [json.loads(record) for record in store.member_bodies([canonical])]
            splits = reads.splits_of(store, canonical)
            changed = store.master_file(canonical)
            related, related_count, cut = self._walk(store, silver, canonical, 1, self._at(args), "", RELATED_INLINE)
        full = args.detail == "full"
        fields = []
        for name, field in sorted(body.get("fields", {}).items()):
            if field.get("cleared"):
                continue
            item = {"field": name, "value": field.get("value"), "source": field["winner"].get("source_code")}
            if full:
                item["record_key"] = field["winner"].get("record_key")
                item["effective_at"] = field["winner"].get("effective_at")
            fields.append(item)
        cross_references: dict[str, set] = {}
        sources: dict[str, set] = {}
        for record in records:
            sources.setdefault(record["source_code"], set()).add(record["record_key"])
            for namespace, value in (record.get("cross_references") or {}).items():
                cross_references.setdefault(namespace, set()).add(value)
        answer = {
            "name": _name(body),
            "kind": body["kind"],
            "key": args.key,
            "entity_id": canonical,
            "status": body.get("status"),
            "definition": definitions().get("kinds", {}).get(body["kind"], ""),
            "fields": fields,
            "identifiers": body.get("identifiers", {}),
            "cross_references": {k: sorted(v) for k, v in sorted(cross_references.items())},
            "sources": {k: sorted(v) for k, v in sorted(sources.items())} if full else sorted(sources),
            "trust": {"file": changed, "policy_digest": _policy_digest(body), "status": body.get("status")},
        }
        if canonical != entity_id:
            answer["merged_from"] = entity_id
        if splits:  # a steward split a consolidation of this master; the pair is a Match Exclusion (ticket 142)
            answer["splits"] = splits
        answer["related"] = [_brief_link(link) for link in related]
        answer["related_count"] = f"{related_count}+" if cut else related_count
        answer["truncated"] = False
        answer["next_page"] = None
        answer["next_step"] = f"{PROG} relationship {canonical}" + (" --detail full" if not full else "")
        command = f"{PROG} {args.subject} {args.key}" + (f" --detail {args.detail}" if args.detail else "")
        return fit(answer, "fields", page_offset(args.page), command)

    # -- Relationships -------------------------------------------------------

    @staticmethod
    def _at(args) -> datetime:
        return parse_time(args.as_of, "--as-of", f"{PROG} {args.subject} {args.key}") if args.as_of else datetime.now(UTC)

    def _walk(self, store, silver, start: str, hops: int, at: datetime, relationship_type: str, cap: int):
        """The links around one entity, both directions, up to `hops` away. A link counts when one of its
        periods holds at `at`; a calculated one with no periods always counts. Returns (links, count, cut)."""
        from bezalel.mastering.links import around

        seen_entities, seen_links, links = {start}, set(), []
        frontier, cut = [start], False
        for depth in range(1, hops + 1):
            if not frontier:
                break
            rows = [body for body in around(silver, frontier, relationship_type)
                    if _period(body, at) is not None or body["derived"] and not body["periods"]]
            following = []
            for body in rows[:cap - len(links) + 1]:
                relationship_id = body["relationship_id"]
                if relationship_id in seen_links:
                    continue
                if len(links) >= cap:
                    cut = True
                    break
                seen_links.add(relationship_id)
                links.append({"depth": depth, "relationship_id": relationship_id, "body": body})
                for end in (body["source_id"], body["target_id"]):
                    if end not in seen_entities:
                        seen_entities.add(end)
                        following.append(end)
            if cut:
                break
            frontier = following
        names = self._names(store, sorted({e for link in links for e in (link["body"]["source_id"], link["body"]["target_id"])}))
        for link in links:
            body = link["body"]
            link["from"] = {**names.get(body["source_id"], {"name": None, "kind": None}), "entity_id": body["source_id"]}
            link["to"] = {**names.get(body["target_id"], {"name": None, "kind": None}), "entity_id": body["target_id"]}
            link["period"] = _period(body, at)
        links.sort(key=lambda l: (l["depth"], l["body"]["type"], l["from"]["name"] or "", l["to"]["name"] or "", l["relationship_id"]))
        return links, len(links), cut

    def relationships(self, args: argparse.Namespace) -> dict:
        from bezalel.mastering import reads

        if not args.key:
            raise ContextError("Name the entity: its id or <namespace>:<value>.", f"{PROG} relationship <entity_id>")
        if not 1 <= args.hops <= MAX_HOPS:
            raise ContextError(f"--hops is 1 to {MAX_HOPS}.", f"{PROG} relationship {args.key} --hops 1")
        at = self._at(args)
        full = args.detail == "full"
        with self._store() as store, self._silver() as silver:
            try:
                entity_id = reads.master(store, self._resolve(store, None, args.key))["entity_id"]
            except KeyError:
                raise ContextError(f"No entity {args.key} in MDM.", f"{PROG} relationship <namespace>:<value>") from None
            names = self._names(store, [entity_id])
            links, count, cut = self._walk(store, silver, entity_id, args.hops, at, args.relationship_type, WALK_CAP)
            trust = {"file": store.last_file()}
            if full:
                _attach_sources(store, links)
        types = relationship_definitions()
        related = [_full_link(link) if full else _brief_link(link) for link in links]
        answer = {
            "name": names[entity_id]["name"],
            "kind": names[entity_id]["kind"],
            "key": args.key,
            "entity_id": entity_id,
            "at": at.isoformat(),
            "hops": args.hops,
            "definitions": {t: types.get(t, "") for t in sorted({link["body"]["type"] for link in links})},
            "related": related,
            "related_count": f"{count}+" if cut else count,
            "trust": trust,
            "truncated": cut,
            "next_page": None,
            "next_step": (f"Over {WALK_CAP} links: narrow it with --type <TYPE> or --hops 1, or query silver.relationship."
                          if cut else f"{PROG} <kind> <entity_id> for any entity listed"),
        }
        command = f"{PROG} relationship {args.key} --hops {args.hops}" + "".join(
            f" --{flag} {value}" for flag, value in (("type", args.relationship_type), ("as-of", args.as_of),
                                                     ("detail", args.detail)) if value)
        return fit(answer, "related", page_offset(args.page), command)


def _name(body: dict):
    from bezalel.mdm.catalog import CATALOG

    values = (body.get("fields", {}).get(field, {}).get("value") for field in CATALOG["name_fields"])
    return next((value for value in values if value), None)


def _period(body: dict, at: datetime) -> dict | None:
    for period in body.get("periods", []):
        start, end = period.get("valid_from"), period.get("valid_to")
        if start and datetime.fromisoformat(start) <= at and (end is None or datetime.fromisoformat(end) > at):
            return period
    return None


def _brief_link(link: dict) -> dict:
    body = link["body"]
    item = {"depth": link["depth"], "type": body.get("type"),
            "from": {"name": link["from"]["name"], "entity_id": link["from"]["entity_id"]},
            "to": {"name": link["to"]["name"], "entity_id": link["to"]["entity_id"]}}
    if body.get("capacity"):
        item["role"] = body["capacity"]
    if body.get("derived"):
        item["derived"] = True
    item["basis"] = "calculated" if body.get("derived") else "stated"
    return item


def _full_link(link: dict) -> dict:
    body, period = link["body"], link["period"] or {}
    return {**_brief_link(link), "relationship_id": link["relationship_id"],
            "from": link["from"], "to": link["to"], "scope": body.get("scope"),
            "valid_from": period.get("valid_from"), "valid_to": period.get("valid_to"),
            "valid_from_basis": period.get("valid_from_basis"), "last_seen": body.get("last_seen"),
            "sources": link.get("sources", []),
            # A succession that ended it; the chain a calculated link walked.
            **{key: period[key] for key in ("ended_by", "path") if period.get(key)}}


def _policy_digest(body: dict) -> str | None:
    """The matching rules a master's fields were chosen under."""
    return next((field["policy_digest"] for field in body.get("fields", {}).values() if field.get("policy_digest")), None)


def _attach_sources(store, links: list[dict]) -> None:
    """Each link's stating records (source code and record key)."""
    named = store.records_named({assertion for link in links for assertion in link["body"]["evidence"]})
    for link in links:
        stated = {named[assertion] for assertion in link["body"]["evidence"] if assertion in named}
        link["sources"] = [{"source_code": code, "record_key": key} for code, key in sorted(stated)]
