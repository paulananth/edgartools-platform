"""A steward's two decisions on golden records: join two that are one thing, and split a consolidation.

`join` takes pairs of master ids, one transaction a pair. A split of a consolidation returns both masters, and the pair
becomes a Match Exclusion.

`split` names the merge by its decision id, records who split it and why, and writes it as one transaction.
Without `confirm` it reports what it would do and writes nothing."""

from __future__ import annotations

import json
from collections import Counter

from bezalel.mdm.evidence import decision, instant

from . import merge


def reversal(merge_decision: dict, *, actor: str, reason: str, at: str) -> dict:
    """The decision that splits a merge: a `reverse` naming it, signed and reasoned."""
    if not actor.strip() or not reason.strip():
        raise ValueError("A split says who made it (--by) and why (--reason)")
    if instant(at) <= instant(merge_decision["at"]):
        raise ValueError("A split is later than the merge it splits")
    return decision("reverse", actor=actor.strip(), reason=reason.strip(), at=at, target=merge_decision["decision_id"])


def join(store, settings_of, *, pairs: list[tuple[str, str]], actor: str, reason: str, at: str,
         confirm: bool = False) -> dict:
    """Preview or write the joins of these pairs. The report holds counts only."""
    if not actor.strip() or not reason.strip():
        raise ValueError("A join says who made it (--by) and why (--reason)")
    joined, refused = 0, Counter()
    into: dict = {}  # a master an earlier pair took in -> the one it went into, so a preview counts as a write does

    def now(entity: str) -> str:
        while entity in into:
            entity = into[entity]
        return entity

    for left, right in pairs:
        left, right = now(left), now(right)
        found = store.entity_types([left, right])
        store.rollback()
        settings = settings_of(found.get(left) or found.get(right)) if found else None
        older = store.oldest([left, right]) if settings is not None else []
        store.rollback()
        if settings is None:
            why = "no such master"
        elif confirm:
            why = merge.join_masters(store, settings, left, right, lambda keep, gone: decision(
                "merge", actor=actor.strip(), reason=reason.strip(), at=at, left=keep, right=gone, evidence=[],
                depends_on=[]))
        else:
            why = merge.join_refusal(store, settings, left, right)
            store.rollback()
        if why:
            refused[why] += 1
        else:
            joined += 1
            into[right if older[0] == left else left] = older[0]
    return {"pairs": len(pairs), "joined": joined, "refused": dict(refused), "written": bool(confirm)}


def split(store, settings_of, *, merge_id: str, actor: str, reason: str, at: str, confirm: bool = False) -> dict:
    """Preview or write the split of one merge. `settings_of(kind)` gives the merge settings of the masters' kind."""
    found = store.rows("select left_id,right_id,body from match_decision where decision_id=%s and operation='merge'",
                       [merge_id])
    store.rollback()
    if not found:
        raise ValueError(f"MDM holds no merge {merge_id}")
    keep, gone, body = found[0]
    merge.refuse_if_split(store, merge_id, keep, gone)
    store.rollback()
    verdict = reversal(json.loads(body), actor=actor, reason=reason, at=at)
    report = {"merge": merge_id, "left": keep, "right": gone, "decision": verdict["decision_id"], "by": verdict["actor"],
              "reason": verdict["reason"], "at": verdict["at"], "written": bool(confirm),
              "effect": "Both masters return, with their listings and links; the pair becomes a Match Exclusion: "
                        "a later record reaching both never merges them again."}
    if confirm:
        entity_type = store.master_bodies([keep])[keep]["kind"]
        store.rollback()
        merge.split_merge(store, settings_of(entity_type), keep, gone, verdict)
    return report
