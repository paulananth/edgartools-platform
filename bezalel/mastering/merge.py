"""One file of records into masters: the engine's rules around plain lookups, in one transaction."""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from uuid import uuid4

from bezalel.mastering import quoted, store as stored
from bezalel.mastering.store import Contended, read_values
from bezalel.mdm.activation import activated
from bezalel.mdm import matching
from bezalel.mdm.evidence import PROFILE_ENTITY_TYPES
from bezalel.mdm.identifier_types import COMPARISONS
from bezalel.mdm.primitives import prepare_matching_value
from bezalel.mdm.store import identifier_values
from bezalel.mdm.withholding import given
from bezalel.rules.source_engine import (
    current_record_views,
    link_matching_records,
    plan_record_matches,
    prepare_current_records,
    prepare_master_records,
)

ENTITY_TYPES = {role: sorted(entity_types) for role, entity_types in PROFILE_ENTITY_TYPES.items()}
WAITING = "binding_required"
CONFLICT = "conflicting_identifiers"
EXACT = "exact"
NAME_ID = "name_id"  # the cross reference an exact-name rule keys on unless it names another


@dataclass(frozen=True)
class Settings:
    policy: dict
    policy_digest: str
    entity_type: str
    as_of: str


def file_key(records: list[dict], settings: "Settings") -> str:
    """A file is done under the rules it was merged under: the same records merged under other rules are a new file."""
    return hashlib.sha256((settings.policy_digest + "".join(sorted(r["assertion_id"] for r in records))).encode()).hexdigest()


def first(value):
    return value[0] if isinstance(value, list) else value


def reference_of(record: dict, namespace: str) -> str | None:
    return first((record.get("cross_references") or {}).get(namespace))


def role_of(namespace: str) -> str:
    """The name-key role of a cross reference: the name id keeps its stored role, any other is its own namespace."""
    return EXACT if namespace == NAME_ID else namespace


def _entity_type_rules(settings: "Settings") -> list[dict]:
    """Use the same empty-map default as policy validation."""
    return (settings.policy.get("kinds") or {}).get(settings.entity_type, {}).get("rules") or []


def exact_namespaces(settings: "Settings") -> list[str]:
    """Every cross reference a rule of this kind finds a record by: an exact-name rule's, or a quoted identifier."""
    rules = _entity_type_rules(settings)
    return sorted({NAME_ID, *(r.get("cross_reference", NAME_ID) for r in rules
                   if r.get("family") in (matching.EXACT_NAME_FAMILY, matching.QUOTED_FAMILY))})


def name_keys(record: dict, namespaces=(NAME_ID,)) -> list[tuple]:
    """The right id the waterfall pass paired the record with (where the pair comparison keeps it), and its exact name
    ids, so a name match is a lookup."""
    comparison = matching.comparison_profile({})
    found = ((record.get("provenance") or {}).get("matching") or {}).get(comparison["name_count_field"]) or {}
    paired = (found.get(comparison["waterfall_field"]) or {}).get(comparison["waterfall_identifier_field"])
    exact = [(role_of(ns), reference_of(record, ns)) for ns in namespaces]
    return [(role, value, record["subject"]) for role, value in (("cascade", paired), *exact)
            if isinstance(value, str) and value]


def apply_pairs(store, settings: Settings, source_code: str, pairs: dict[str, dict], *, source_records=None,
                comparison: dict | None = None) -> dict:
    """Retain the waterfall answer on the selected original assertions and merge its lookup keys. `comparison` is the
    pair comparison the answer was made by (the default one unless named).

    An unchanged pair and its evidence need no replay; a later publication's changed evidence
    is retained even when its lookup key is already present.
    """
    comparison = comparison or matching.comparison_profile({})
    answer, namespace = comparison["waterfall_identifier_field"], comparison["identifier_namespace"]
    held = {(subject, value) for value, subject in store.rows("select value,subject from record_name_key where role='cascade'")}
    changed = []
    if source_records is None:
        source_records = [json.loads(text) if isinstance(text, str) else text for (text,) in
                          store.rows("select body from source_record where source_code=%s", [source_code])]
        selected = {r["assertion_id"] for r in current_record_views(source_records, settings.as_of).values()}
        source_records = [r for r in source_records if r["assertion_id"] in selected]
    for record in source_records:
        if record["source_code"] != source_code or record["kind"] != settings.entity_type:
            raise ValueError("A pair application uses only the selected source and entity type")
        pair = pairs.get(record["record_key"])
        if pair:
            expected = {"version": comparison["waterfall_version"], **pair}
            existing = (((record.get("provenance") or {}).get("matching") or {}).get("name_count") or {}).get("cascade")
            if (record["subject"], pair[answer]) in held and existing == expected:
                continue
            matching_ = record.setdefault("provenance", {}).setdefault("matching", {})
            found = matching_.get("name_count") or {}
            matching_["name_count"] = {**found, "cascade": expected}
            changed.append(record)
    if not changed:
        return {"records": 0}
    # Pair evidence, lookup keys and released waiters are one transaction. A retry must never
    # see a finished pair whose waiting-record release failed after a separate commit.
    return merge_file(store, settings, changed, again=True, record_updates=changed,
                      release_identifiers={(namespace, pairs[r["record_key"]][answer]) for r in changed})


def set_aside(store, records: list[dict], quiet: dict) -> None:
    """Records no rule may master: kept with their review, blocking unless the source says otherwise."""
    store.add_deferred([(r["deferred_id"], r["source_code"], r["reason"],
                         0 if r["reason"] in quiet.get(r["source_code"], ()) else 1, json.dumps(r)) for r in records])


RETRY = {"40P01", "40001"}  # a deadlock or a serialization failure: PostgreSQL rolled the merge back


def merge_file(store, settings: Settings, records: list[dict], *, again: bool = False,
               deferred: list[dict] = (), quiet: dict | None = None, record_updates=(), release_identifiers=()) -> dict:
    """Merge one file, or nothing if it is done. `again` delivers a finished file a second time. A file of new records
    first merges beside the other merges of its entity type; one that would create or merge golden records, or meets another
    merge on a golden record or identifier, is rolled back and merged alone. A batch that holds more identifier values than one merge
    may claim beside others is cut first (`_parts`). Every result names the files it wrote, `files`: one, or one a part, and `alone`:
    how many parts merged alone, by the reason (`Contended`'s message)."""
    shareable = records and not (again or record_updates or release_identifiers)
    if shareable:
        parts = _parts(records, stored.CLAIMS)
        if len(parts) > 1:
            return _merge_parts(store, settings, parts, deferred, quiet)
        try:
            made = _merge_file(store, settings, records, again, deferred, quiet, record_updates, release_identifiers,
                               shared=True)
        except Contended as exc:
            made, alone = None, {str(exc): 1}  # the reason this part merges alone, counted for the worker's report
        if made is not None:
            return {**made, "alone": {}, "files": [{"file": made["file"], "records": len(records)}]}
    else:
        alone = {}
    made = _merge_file(store, settings, records, again, deferred, quiet, record_updates, release_identifiers, shared=False)
    return {**made, "alone": alone, "files": [{"file": made["file"], "records": len(records)}]}


def _parts(records: list[dict], cap: int) -> list[list[dict]]:
    """The batch cut, in order, into parts that each hold at most `cap` distinct identifier values, the most one merge claims
    beside others of its entity type. The cut is a pure function of the records, so a rerun cuts the same parts and finds each one's
    file done. A record that alone holds more than `cap` is a part of its own, and merges alone as before."""
    parts, current, claimed = [], [], set()
    for record in records:
        values = {(namespace, value) for namespace, held in (record.get("identifiers") or {}).items()
                  for value in identifier_values(held)}
        new = values - claimed
        if current and len(claimed) + len(new) > cap:
            parts.append(current)
            current, claimed, new = [], set(), values
        current.append(record)
        claimed |= new
    if current:
        parts.append(current)
    return parts


def _merge_parts(store, settings: Settings, parts: list[list[dict]], deferred, quiet) -> dict:
    """A batch that would claim more identifier values than one merge may claim beside others used to merge alone, holding the
    entity type's lock while a worker computed. Each part is its own file and transaction and merges beside the others of its entity type; the
    set-aside records go with the first. The result names every part's file, which is what a receipt holds."""
    # Each call cuts its part again and gets one part back: a part holds at most the cap by construction, and a record over it
    # is a part of its own, so the recursion ends at once.
    made = [merge_file(store, settings, part, deferred=deferred if number == 0 else (), quiet=quiet)
            for number, part in enumerate(parts)]
    totals, alone = Counter(), Counter()
    for one in made:
        totals.update({key: value for key, value in one.items() if isinstance(value, int) and not isinstance(value, bool)})
        alone.update(one["alone"])
    return {"file": made[0]["file"], "skipped": all(one["skipped"] for one in made), **totals, "alone": dict(alone),
            "files": [{"file": one["file"], "records": len(part)} for one, part in zip(made, parts)]}


def _merge_file(store, settings, records, again, deferred, quiet, record_updates, release_identifiers, *,
                shared: bool) -> dict:
    key = file_key([*records, *({"assertion_id": r["deferred_id"]} for r in deferred)], settings)
    try:
        store.take_lock(settings.entity_type, shared=shared)
        if store.file_done(key) and not again:
            store.commit()
            return {"file": key, "skipped": True}
        # A derived pair must remain on the stored holder when its other end arrives in a later file.
        # Keep its evidence and the resulting lookup keys in the same locked transaction.
        if record_updates:
            store.update_records([(r["assertion_id"], json.dumps(r, separators=(",", ":"))) for r in record_updates])
        delivery = _delivery(store, records, deferred)
        set_aside(store, list(deferred), quiet or {})
        arrived: set = set(release_identifiers)
        counts = _merge(store, settings, records, key, again, arrived) if records else {"records": 0}
        # A file of only set-aside records has no entity type and nothing arrived: nothing waits for it.
        tried: set = set()
        counts["released"] = _release_waiting(store, settings, set(arrived), tried) if records else 0
        store.add_delivery(key, delivery)
        if not records:
            store.finish_file(key, 0)
        written = set(store.changed)
        store.commit()
    except BaseException as exc:
        store.rollback()
        if shared and getattr(exc, "pgcode", None) in RETRY:
            raise Contended("rolled back beside another merge of its entity type") from exc
        raise
    if shared:
        counts["released"] += _wake(store, settings, records, arrived, tried, written)
    return {"file": key, "skipped": False, **counts}


def _wake(store, settings: Settings, records: list[dict], arrived: set, tried: set, written: set) -> int:
    """After a merge beside others of its entity type, the waits neither could see: a record this merge left waiting for an
    identifier another merge gave a golden record meanwhile, and one another merge left waiting for an identifier this
    merge gave. Each looks once, and only what it finds is merged again, alone."""
    waits = _waiting_sources(settings)
    if not waits:
        return 0
    try:
        wanted = defaultdict(set)
        for r in records:
            if r["source_code"] in waits:
                for namespace, value in read_values(r):
                    wanted[namespace].add(value)
        came = {(n, v) for n, v, e in store.holders(wanted) if e not in written} if wanted else set()
        look = arrived | came
        ready = [r for r in store.waiting_for(look) if r["subject"] not in tried] if look else []
        if not ready:
            store.commit()
            return 0
        store.take_lock(settings.entity_type)
        released = _release_waiting(store, settings, look)
        store.commit()
        return released
    except BaseException:
        store.rollback()
        raise


def _release_waiting(store, settings: Settings, arrived: set, tried: set | None = None) -> int:
    """A record that waits for a golden record to hold an identifier moves to it when this file gives one. Nothing waits
    forever for what has arrived (operator, 2026-11-10): the records that state an arrived identifier are merged again,
    each once, and what that gives its golden records releases the next, until none is left to try."""
    waits = sorted(_waiting_sources(settings))
    if not waits:
        return 0
    tried = set() if tried is None else tried
    released = 0
    while arrived:
        ready = [r for r in store.waiting_for(arrived) if r["subject"] not in tried and r["source_code"] in waits
                 and r["kind"] == settings.entity_type]
        if not ready:
            break
        tried.update(r["subject"] for r in ready)
        arrived = set()
        store.close_reviews(CONFLICT, [r["subject"] for r in ready])  # decided again: the rule reopens it where it still conflicts
        _merge(store, settings, ready, file_key(ready, settings), True, arrived)
        released += len(store.bound([r["subject"] for r in ready]))
    return released


def _delivery(store, records: list[dict], deferred) -> list[tuple]:
    """(source, records, already held, set aside) for what this file delivers, so a source's records can be reconciled.
    A record is already held when the store has it, or an earlier record of this file is the same assertion."""
    held = store.known_assertions(r["assertion_id"] for r in records)
    seen, delivered, repeated, aside = set(), Counter(), Counter(), Counter()
    for r in records:
        delivered[r["source_code"]] += 1
        if r["assertion_id"] in held or r["assertion_id"] in seen:
            repeated[r["source_code"]] += 1
        seen.add(r["assertion_id"])
    for r in deferred:
        aside[r["source_code"]] += 1
    return [(source, delivered[source], repeated[source], aside[source])
            for source in sorted({*delivered, *aside})]


def check_source_priorities(policy: dict, records: list[dict]) -> None:
    """An entity type's fill rule must name every source of that entity type among its records.

    A policy may be registered before a later source arrives, but once that source's records do, a source
    the rule leaves out fails the file, instead of silently dropping all of its fields."""
    present = defaultdict(set)
    for record in records:
        present[record["kind"]].add(record["source_code"])
    for entity_type, block in sorted((policy.get("kinds") or {}).items()):
        defaults = block.get("defaults")
        if defaults and (missing := present[entity_type] - set(defaults.get("sources", []))):
            raise ValueError(f"{entity_type} policy has no source priority for: " + ", ".join(sorted(missing)))


def join_refusal(store, settings: Settings, left: str, right: str) -> str | None:
    """Why a steward may not join these two golden records, or None."""
    masters = store.master_bodies([left, right])
    if len(masters) < 2:
        return "already one" if left == right and masters else "no such master"
    if any(body.get("status") == "alias" for body in masters.values()):
        return "already one" if _canonical(masters, left) == _canonical(masters, right) else "a merged-away master"
    if len({body["kind"] for body in masters.values()}) > 1:
        return "different entity types"
    held = quoted._Masters(store, settings, {left, right})
    if held.kept_apart(left, right):
        return "a steward split or excluded this pair"
    if differ := held.differ_on(left, right):
        return f"two values of {', '.join(sorted(differ))}"
    return None


def _canonical(masters: dict, entity: str) -> str:
    return masters[entity].get("canonical_id") or entity


def join_masters(store, settings: Settings, left: str, right: str, verdict_of) -> str | None:
    """A steward's join in one transaction: refused as `join_refusal` says, else the older survives with both masters'
    records and identifiers, and its values are chosen again. `verdict_of(keep, gone)` gives the decision."""
    try:
        store.take_lock(settings.entity_type)
        if refused := join_refusal(store, settings, left, right):
            store.rollback()
            return refused
        keep = store.oldest([left, right])[0]
        gone = right if keep == left else left
        merge_masters(store, settings, verdict_of(keep, gone), keep, gone, True)
        _write_masters(store, settings, [keep], Counter())
        store.commit()
        return None
    except BaseException:
        store.rollback()
        raise


def refuse_if_split(store, merge_id: str, keep: str, gone: str) -> None:
    if any(d["operation"] == "reverse" and d["target"] == merge_id for d in store.decisions_about([keep, gone])):
        raise ValueError(f"Merge {merge_id} was already split")


def split_merge(store, settings: Settings, keep: str, gone: str, verdict: dict) -> dict:
    """Undo one merge in one transaction: the records return to the master they were first bound to, the
    reversal is stored, and both masters' records are merged again so each holds its own identifiers."""
    try:
        store.take_lock(settings.entity_type)
        refuse_if_split(store, verdict["target"], keep, gone)
        rows = [(subject, entity, json.loads(body)) for subject, entity, body in store.split(keep, gone)]
        made_by = {d["decision_id"]: d.get("rule_id") for d in store.decisions_about([keep, gone])}[verdict["target"]]
        for rule in quoted.rules_of(settings):
            if rule["rule_id"] == made_by:
                _return_later_records(store, settings, rule, rows, gone)
        records = [record for _, _, record in rows]
        store.add_decision(verdict, keep, gone)
        counts = _merge(store, settings, records, file_key(records, settings), True)
        store.commit()
        return counts
    except BaseException:
        store.rollback()
        raise


def _return_later_records(store, settings: Settings, rule: dict, rows: list[tuple], gone: str) -> None:
    """After a quoted-identifier merge is split, a record that joined later goes back with the master it names: by the rule's own
    identifier, or by another identifier of that master's when no record staying behind states one of its own. It gives way on
    a value a staying record states, and a staying record on a value the returning master states, so no value is on two masters."""
    contracts = settings.policy["kinds"][settings.entity_type]["identifiers"]
    withheld = store.withheld(sorted({subject for subject, _, _ in rows}))
    stated = defaultdict(dict)  # {record: {(namespace, compared value): the value as filed}}
    for subject, _, record in rows:
        gave_way = {(w["namespace"], w["raw"]) for w in withheld.get(subject, ())}
        for namespace, values in record["identifiers"].items():
            for value in identifier_values(values):
                if (namespace, value) not in gave_way:
                    form = prepare_matching_value(contracts[namespace]["normalizer"], value)
                    stated[subject][(namespace, form)] = value
    returned = {subject for subject, entity, _ in rows if entity == gone}
    theirs = {value for s in returned for value in stated[s]}
    later = {s: stated[s].keys() & theirs for s in stated if s not in returned}
    kept = {value for s, shared in later.items() if not shared for value in stated[s]}
    back = {s for s, shared in later.items() if shared and (any(n == rule["identifier"] for n, _ in shared) or not stated[s].keys() & kept)}
    store.rebind(sorted(back), gone)
    store.add_withheld([(s, namespace, raw) for s in sorted(back) for (namespace, form), raw in stated[s].items()
                        if (namespace, form) in kept])
    store.add_withheld([(s, key[0], stated[s][key]) for s in sorted(later.keys() - back) for key in sorted(later[s])])


def _merge(store, settings: Settings, records: list[dict], key: str, again: bool, arrived: set | None = None) -> dict:
    """One file of records into golden records. `arrived` collects the identifiers its golden records now hold or gave up."""
    check_source_priorities(settings.policy, records)
    matched_by = _name_matched_namespaces(settings)
    store.load_stage([(r["assertion_id"], r["subject"], r["source_code"], r["record_key"],
                       first(r["identifiers"].get(matched_by.get(r["source_code"]))),
                       json.dumps(r, separators=(",", ":"))) for r in records],
                     list({k for r in records for k in name_keys(r, exact_namespaces(settings))}))
    subjects = sorted({r["subject"] for r in records})
    bound = store.bound(subjects)
    counts = Counter()
    binds = []  # the judgements of this file: name matches (step 6); an identifier join writes none
    survivors = _match_identifiers(store, settings, records, bound, counts, binds)
    named = _match_names(store, settings, records, bound, counts, binds)
    bound.update(named)
    exact = _match_exact_names(store, settings, records, bound, counts, binds)
    bound.update(exact)
    named |= exact
    waits = _waiting_sources(settings)
    waiting = [r for r in records if r["source_code"] in waits and r["subject"] not in bound]
    store.open_reviews(WAITING, [(r["subject"], r["assertion_id"]) for r in waiting])
    store.index_waiting(waiting)
    # Another source's record no rule could place says why too (step 6), unless a review already does.
    placing = {rule["source"] for rule in _entity_type_rules(settings) if activated(settings.policy, settings.entity_type, rule, "bind")}
    unplaced = {r["subject"]: r["assertion_id"] for r in records if r["source_code"] in placing - waits and r["subject"] not in bound}
    explained = store.in_review(unplaced, except_reason=WAITING)
    store.open_reviews(WAITING, [(s, a) for s, a in unplaced.items() if s not in explained])
    store.close_reviews(WAITING, sorted(explained))  # a later delivery's reason replaces it
    held = {s: bound[s] for s in subjects if s in bound} | named
    store.close_reviews(WAITING, sorted(held))  # a record that found its golden record no longer waits
    store.close_reviews(CONFLICT, sorted(held))  # nor conflicts
    store.save_records(held)
    store.add_binds(binds)
    touched = set(held.values()) | survivors
    if touched:
        found = _write_masters(store, settings, sorted(touched), counts)
        joined = _match_quoted(store, settings, records, counts)
        if joined:
            found |= _write_masters(store, settings, sorted(joined), counts)
        if arrived is not None:
            arrived.update(found)
    if not (again and store.file_done(key)):
        store.finish_file(key, len(records))
    return {"records": len(records), **counts}


def _rules(settings: Settings) -> list[dict]:
    return [rule for entity_type, rule in matching.active_rules(settings.policy) if entity_type == settings.entity_type]


def _name_matched_namespaces(settings: Settings) -> dict[str, str]:
    """For each source a name rule joins, the identifier its pair comparison finds the source's waiting records by.
    The Stage keeps one such value a record, so two rules that join one source by different identifiers are refused."""
    found = defaultdict(set)
    for rule in _rules(settings):
        found[rule["source"]].add(matching.comparison_profile(rule)["identifier_namespace"])
    if clash := {source: sorted(names) for source, names in found.items() if len(names) > 1}:
        raise ValueError(f"Name rules join one source by different identifiers: {clash}")
    return {source: names.pop() for source, names in found.items()}


def merge_masters(store, settings: Settings, decision: dict, keep: str, gone: str, stored: bool) -> None:
    """Two golden records become one: the older keeps the other's identifiers and records, the other stays as an
    alias, and the decision is written. A rule and a data steward merge the same way."""
    store.repoint(keep, gone)
    if stored:
        alias = {"entity_id": gone, "kind": settings.entity_type, "canonical_id": keep, "status": "alias"}
        store.write_masters([(gone, alias)])
    store.add_decision(decision, keep, gone)


def _name_paired(store, settings: Settings, records) -> list[str]:
    """The records of this file that a name rule holds a pair for. The engine lets such a record wait for the rule and
    never create a master, since the pair says it is one that exists."""
    paired = set()
    for rule in _rules(settings):
        holders = sorted(r["subject"] for r in records if r["source_code"] == rule["holder_source"])
        paired.update(json.loads(candidate)["subject"] for candidate, _ in store.name_pairs(
            "cascade", rule["holder_source"], rule["source"], holders))
    return sorted(paired & {r["subject"] for r in records})


def _match_identifiers(store, settings: Settings, records, bound: dict, counts: Counter, binds: list) -> set:
    known = [r["subject"] for r in records if r["subject"] in bound]
    plan = plan_record_matches({
        "policy": settings.policy, "assertions": records, "decisions": [], "identities": [], "bound": known,
        "bound_entities": {s: bound[s] for s in known}, "withheld": store.withheld(known), "released": [],
        "normalizers": COMPARISONS})
    if not plan["applicable"]:
        return set()
    wanted = defaultdict(set)
    for items in plan["applicable"].values():
        for item in items:
            wanted[item["namespace"]].add(item["value"])
    found = defaultdict(dict)
    held = store.holders(wanted)
    entity_types = store.entity_types({entity for _, _, entity in held})
    for namespace, value, entity in held:
        if entity_types.get(entity) == settings.entity_type:  # a record joins only golden records of its own entity type
            found[(namespace, value)][entity] = settings.entity_type
    counts.update(_hold_conflicts(store, settings, plan, records, found))
    _hold_guarded(store, settings, plan, records, found)
    reached = set()
    for items in plan["applicable"].values():
        hit = {e for item in items for e in found.get((item["namespace"], item["value"]), {})}
        if len(hit) > 1:
            reached |= hit
    made = link_matching_records({
        "plan": plan, "found": [{"namespace": n, "value": v, "records": r} for (n, v), r in found.items()],
        "suspended": [], "newest": {entity_type: None for entity_type in plan["kinds"]},
        "new_ids": [str(uuid4()) for _ in plan["applicable"]], "refused": [], "as_of": settings.as_of,
        "consolidations": store.decisions_about(sorted(reached)) if reached else [],
        "name_paired": _name_paired(store, settings, records)})
    if store.shared and any(d["operation"] == "merge" for d in made["decisions"]):
        raise Contended("a merge of golden records")  # creating needs no lock of the entity type: its identifiers are claimed
    store.minted.update(identity["entity_id"] for identity in made["identities"])
    moved, survivors = {}, set()

    def live(entity):
        while entity in moved:
            entity = moved[entity]
        return entity

    for decision in made["decisions"]:
        if decision["operation"] == "merge":
            left, right = live(decision["left"]), live(decision["right"])
            if left == right:
                continue
            stored = store.oldest([left, right])
            keep = stored[0] if stored else min(left, right)
            gone = right if keep == left else left
            merge_masters(store, settings, decision, keep, gone, gone in stored)
            moved[gone] = keep
            survivors.discard(gone)
            survivors.add(keep)
            counts["merges"] += 1
    for subject, entity in list(bound.items()):
        bound[subject] = live(entity)
    for decision in made["decisions"]:
        if decision["operation"] == "bind":
            # A join by an identifier is no judgement: the record's own `bound_id` says where it went (operator,
            # 2026-11-10: "Yes, stop the plain ones"). Only name matches, conflicts and a steward's bind are decisions.
            bound[decision["subject"]] = live(decision["entity_id"])
            store.add_withheld([(decision["subject"], w["namespace"], w["raw"]) for w in decision.get("withheld") or ()])
    for review in made["reviews"]:
        counts[review["reason"]] += 1
        if review.get("subject"):
            store.open_reviews(review["reason"], [(review["subject"], review.get("assertion_id"))])
    return survivors


def _match_quoted(store, settings: Settings, records, counts: Counter) -> set:
    """The masters left by merging those a quoted identifier shows to be one (`quoted.settle`). Their records, identifiers and
    masters are written first, so either record may arrive last."""
    survivors: set = set()

    def merge_pair(decision, left, right):
        if store.shared:
            raise Contended("a merge of golden records")
        keep = store.oldest([left, right])[0]
        gone = right if keep == left else left
        merge_masters(store, settings, decision, keep, gone, True)
        survivors.discard(gone)
        survivors.add(keep)
        return keep, gone

    merged, reviewed = quoted.settle(store, settings, records, merge_pair)
    counts.update({"merges": merged, quoted.REVIEW: reviewed})
    return survivors


def _hold_conflicts(store, settings: Settings, plan: dict, records, found: dict) -> Counter:
    """A record whose identifier finds a golden record that holds another value of an identifier its contract names under
    `conflicts_with`, or whose file-mate states another value, joins nothing and goes to review (step 4)."""
    contracts = ((settings.policy.get("kinds") or {}).get(settings.entity_type) or {}).get("identifiers") or {}
    agree = {namespace: contract["conflicts_with"] for namespace, contract in contracts.items() if contract.get("conflicts_with")}
    held_by = {}
    if agree:
        wanted = {entity for (namespace, _), holders in found.items() if namespace in agree for entity in holders}
        held_by = store.identifiers_of(wanted, sorted({n for names in agree.values() for n in names}))
    stated = {r["subject"]: r for r in records}
    values = lambda ids: {str(v).upper() for v in (ids if isinstance(ids, list) else [ids]) if v}
    seen, counts = defaultdict(list), Counter()  # what the records of this file that went on already state, per value
    for subject in sorted(plan["applicable"]):
        mine = {n: values(stated[subject]["identifiers"].get(n)) for names in agree.values() for n in names}
        keys = [(item["namespace"], item["value"]) for item in plan["applicable"][subject] if item["namespace"] in agree]
        peers = {key: [held_by.get(entity, {}) for entity in found.get(key, {})] + seen[key] for key in keys}
        clash = {key[0] for key in keys for peer in peers[key] for n in agree[key[0]]
                 if mine[n] and peer.get(n) and not mine[n] & peer[n]}
        if clash:
            store.open_reviews("conflicting_identifiers", [(subject, stated[subject]["assertion_id"])])
            counts["conflicting_identifiers"] += 1
            del plan["applicable"][subject]
            continue
        for key in keys:
            seen[key].append(mine)
    return counts


def _hold_guarded(store, settings: Settings, plan: dict, records, found: dict) -> None:
    """A rule with a `name_guard` does not join a record to a golden record that holds a record of a guarded source, none of
    which has the record's name in the guard's normalizer. The record joins by its other identifiers, and the value it gave
    way on is withheld, so no golden record it makes holds it."""
    guards = {rule["rule_id"]: rule["name_guard"] for rule in _entity_type_rules(settings) if rule.get("name_guard")}
    guarded = [(subject, item, guards[item["rule"]["rule_id"]], set(found.get((item["namespace"], item["value"]), {})))
               for subject, items in plan["applicable"].items() for item in items if item["rule"]["rule_id"] in guards]
    entities = {entity for *_, holders in guarded for entity in holders}
    if not entities:
        return
    views = current_record_views([json.loads(body) for body in store.member_bodies(sorted(entities))], settings.as_of)
    of = store.bound(sorted(views))
    theirs = defaultdict(list)
    for subject, view in views.items():
        theirs[of[subject]].append(view)
    stated = {r["subject"]: r for r in records}

    def key(record, normalizer):
        name = (record["fields"].get("name") or {}).get("value")
        return prepare_matching_value(normalizer, name) if name else None

    for subject, item, guard, holders in guarded:
        mine = key(stated[subject], guard["key"])
        names = [{key(view, guard["key"]) for view in theirs[entity] if view["source_code"] in guard["sources"]} for entity in holders]
        if any(held and mine not in held for held in names):
            plan["applicable"][subject] = [other for other in plan["applicable"][subject] if other is not item]
            store.add_withheld([(subject, item["namespace"], item["raw"])])


def _match_names(store, settings: Settings, records, bound: dict, counts: Counter, binds: list) -> dict:
    named, values = {}, {}
    for rule in _rules(settings):
        holders = sorted(r["subject"] for r in records if r["source_code"] == rule["holder_source"])
        pairs = [(json.loads(c), json.loads(h)) for c, h in store.name_pairs(
            "cascade", rule["holder_source"], rule["source"], holders)]
        current = current_record_views([side for pair in pairs for side in pair], settings.as_of)
        pairs = list({(c["subject"], h["subject"]): (current[c["subject"]], current[h["subject"]])
                      for c, h in pairs if c["subject"] in current and h["subject"] in current}.values())
        involved = {side["subject"] for pair in pairs for side in pair}
        bound.update(store.bound(sorted(involved - set(bound))))
        pairs = [(c, h) for c, h in pairs if c["subject"] not in bound and c["subject"] not in named and h["subject"] in bound]
        if not pairs:
            continue
        namespace = matching.comparison_profile(rule)["identifier_namespace"]
        reach, value, candidates = defaultdict(set), {}, {}
        for (candidate, holder), (passed, flagged) in zip(
                pairs, matching.compare_candidate_records(rule, [(h, c) for c, h in pairs]), strict=True):
            if passed:
                reach[candidate["subject"]].add(bound[holder["subject"]])
                candidates[candidate["subject"]] = candidate
                value[candidate["subject"]] = first(candidate["identifiers"][namespace])
            elif flagged:
                counts["cascade_flagged_pair"] += 1
        store.lock_masters({e for found in reach.values() for e in found})  # read their identifiers as another merge left them
        held = {entity: found[namespace] for entity, found in store.identifiers_of(
            {e for found in reach.values() for e in found}, [namespace]).items()} if reach else {}
        vetoes = any(test["primitive"] == matching.HELD_IDENTIFIER_TEST for test in rule["when"])
        for subject, found in reach.items():
            if len(found) > 1:
                counts["ambiguous_name_match"] += 1
                continue
            entity = next(iter(found))
            if vetoes and held.get(entity, set()) - {value[subject]}:
                continue
            held.setdefault(entity, set()).add(value[subject])
            named[subject], values[subject] = entity, (namespace, value[subject])
            binds.append(_bind_decision(settings, rule, subject, candidates[subject].get("assertion_id"), entity,
                                        f"name_match {namespace}"))
    store.add_identifiers([(*values[s], e) for s, e in named.items()])
    return named


def _waiting_sources(settings: Settings) -> set[str]:
    """The sources of every switched-on rule of this kind, of any family, that leaves a record waiting when nothing is found."""
    return {rule["source"] for rule in _entity_type_rules(settings)
            if rule.get("on_no_match") == "wait" and activated(settings.policy, settings.entity_type, rule, "bind")}


def _exact_rules(settings: Settings) -> list[dict]:
    return [rule for rule in _entity_type_rules(settings)
            if rule.get("family") == matching.EXACT_NAME_FAMILY and activated(settings.policy, settings.entity_type, rule, "bind")]


def _match_exact_names(store, settings: Settings, records, bound: dict, counts: Counter, binds: list) -> dict:
    """A waiting record joins the one master holding its name id; several send it to review. With none, a rule
    that mints (`on_no_match: mint`) creates one golden record for the name, which the source's later records join."""
    rules = _exact_rules(settings)
    if not rules:
        return {}
    named = {}
    for rule in rules:
        namespace = rule.get("cross_reference", NAME_ID)
        here = {r["subject"]: r for r in records if reference_of(r, namespace)}
        if not here:
            continue
        held = store.in_review(here, except_reason=WAITING)  # asked once for the batch, never once a record
        here = {k: v for k, v in here.items() if k not in held}
        if not here:
            continue
        members = {(reference_of(r, namespace), r["subject"], r["source_code"], None) for r in here.values()}
        members.update(store.named(role_of(namespace), sorted({reference_of(r, namespace) for r in here.values()})))
        mints = rule.get("on_no_match") == "mint"
        holders = {*rule["holder_sources"], *([rule["source"]] if mints else [])}
        holding, waiting, created = defaultdict(set), {}, {}
        for value, subject, source, entity in members:
            entity = entity or bound.get(subject) or named.get(subject)  # an earlier rule's join, in this batch
            if entity and source in holders:
                holding[value].add(entity)
            elif not entity and source == rule["source"] and subject not in named:
                waiting[subject] = value
        for subject, value in waiting.items():
            found = holding[value]
            if len(found) == 1:
                named[subject] = next(iter(found))
                binds.append(_bind_decision(settings, rule, subject, (here.get(subject) or {}).get("assertion_id"), named[subject], f"exact_name {namespace}"))
            elif found:
                counts["ambiguous_name_match"] += 1
                store.open_reviews("ambiguous_name_match", [(subject, (here.get(subject) or {}).get("assertion_id"))])
            elif mints:
                named[subject] = created.setdefault(value, str(uuid4()))
                binds.append(_bind_decision(settings, rule, subject, (here.get(subject) or {}).get("assertion_id"), named[subject], f"exact_name {namespace} created"))
    if store.shared and named:
        raise Contended("a join by exact name")
    return named


def _bind_decision(settings: Settings, rule: dict, subject: str, assertion_id, entity: str, reason: str) -> dict:
    """The decision a name rule made, in the shape the identifier rules return: the rule and its version, the source
    record it used and its outcome. The id covers those and not the policy digest, so a replay under a new policy
    writes the same decision once."""
    core = {"operation": "bind", "actor": f"rule:{rule['rule_id']}@{rule['version']}", "reason": reason,
            "at": settings.as_of, "subject": subject, "entity_id": entity, "evidence": [assertion_id],
            "rule_id": rule["rule_id"], "rule_version": rule["version"]}
    return {**core, "decision_id": hashlib.sha256(json.dumps(core, sort_keys=True).encode()).hexdigest(),
            "policy_digest": settings.policy_digest}


def _held_elsewhere(store, settings: Settings, entities: list, claims: dict, bindings: dict, withheld: dict) -> dict:
    """An identifier its contract declares `held_once` stays on one golden record, however it arrives: {record: the
    values to leave out of its golden record}. The oldest of those that hold it keeps it, else the oldest of those whose
    current records state it. A golden record being written holds it only if its records still state it. Decided at each
    write and never stored, so a value its holder stops stating is free again, except for a record whose join already
    withheld it."""
    contracts = settings.policy["kinds"][settings.entity_type]["identifiers"]
    gave_way = {subject: {(w["namespace"], w["raw"]) for w in rows} for subject, rows in withheld.items()}
    stating = defaultdict(list)  # {(namespace, value): [(golden record, record)]}
    for subject, claim in claims.items():
        for namespace, contract in contracts.items():
            if contract.get("held_once"):
                for value in given(gave_way, subject, namespace, claim["identifiers"].get(namespace)):
                    stating[(namespace, value)].append((bindings[subject], subject))
    wanted = defaultdict(set)
    for namespace, value in stating:
        wanted[namespace].add(value)
    holding = defaultdict(set)
    for namespace, value, entity in store.holders(wanted):
        holding[(namespace, value)].add(entity)
    written, left_out = set(entities), defaultdict(list)
    for (namespace, value), claimants in stating.items():
        mine, stored = {entity for entity, _ in claimants}, holding[(namespace, value)]
        among = (stored - written) | (stored & mine) or mine
        if len(among | mine) < 2:
            continue
        keeper = (store.oldest(sorted(among)) or sorted(among))[0]
        for entity, subject in claimants:
            if entity != keeper:
                left_out[subject].append({"namespace": namespace, "raw": value})
    return left_out


def _write_masters(store, settings: Settings, entities: list, counts: Counter) -> set:
    store.lock_masters(entities)  # beside another merge: its members, once it commits, are read in
    records = [json.loads(body) for body in store.member_bodies(entities)]
    bindings = store.members_bound(entities)
    subjects = sorted({r["subject"] for r in records})
    claims = prepare_current_records(records, settings.as_of, set())
    identities = {e: {"entity_id": e, "kind": settings.entity_type, "published_at": settings.as_of} for e in entities}
    withheld = store.withheld(subjects)
    for subject, rows in _held_elsewhere(store, settings, entities, claims, bindings, withheld).items():
        withheld[subject] = [*withheld.get(subject, ()), *rows]
    masters, reviews, _ = prepare_master_records({
        "identities": identities, "canonical": {e: e for e in entities}, "bindings": bindings, "quarantined": {},
        "claims": claims, "policy": settings.policy, "overrides": store.overrides(subjects), "decisions": [],
        "as_of": settings.as_of, "policy_digest": settings.policy_digest, "withheld": withheld,
        "profile_kinds": ENTITY_TYPES, "normalizers": COMPARISONS})
    for review in reviews:
        counts[str(review.get("reason"))] += 1
    store.write_masters(list(masters.items()))
    dropped = store.keep_identifiers({e: {(namespace, value) for namespace, values in body["identifiers"].items() for value in values}
                                      for e, body in masters.items()})
    held = sorted({(namespace, value, e) for e, body in masters.items()
                   for namespace, values in body["identifiers"].items() for value in values})
    store.add_identifiers(held)
    return {(namespace, value) for namespace, value, _ in held} | dropped  # what a golden record now holds or gave up changed for those who read it
