"""Typed relationship projection from immutable source endpoints."""

from __future__ import annotations

from .evidence import ENTITY_TYPES, instant
from bezalel.rules.source_engine import prepare_relationship_periods, prepare_relationships



def types_of(policy: dict) -> dict:
    """The relationship types a policy masters: the RDM code set it pins under
    `relationships` (ticket 132), read and checked by the Rust engine. A policy
    pinning none masters no link: each reported one goes to review."""
    from bezalel.rules import files
    from bezalel.rules.source_engine import prepare_relationship_types
    from .evidence import ENTITY_TYPES
    from .store import Conflict

    section = policy.get("relationships")
    if section is None:
        return {}
    if not isinstance(section, dict) or set(section) != {"pin"}:
        raise Conflict("The policy pins no relationship types")
    pin = (policy.get("reference_pins") or {}).get(section["pin"])
    if not isinstance(pin, dict):
        raise Conflict(f"The policy pins no reference data named {section['pin']}")
    try:
        return prepare_relationship_types(files.published_reference(pin), sorted(ENTITY_TYPES))
    except (ValueError, files.RulesFileError) as error:
        raise Conflict(str(error)) from None


# Waiting for another record does not require a steward decision.
WAITING = {"unresolved_endpoint", "unresolved_endpoint_identity"}


def fold_sightings(sightings: list[dict]) -> tuple[list[dict], list[dict]]:
    """Preserve the caller interface while Rust prepares relationship periods."""
    return prepare_relationship_periods(sightings)


def project(
    claims: dict, state, entities: dict, as_of: str, types: dict,
) -> tuple[list[dict], list[dict]]:
    """One Rust relationship calculation for every selected database."""
    return prepare_relationships({
        "claims": claims,
        "bindings": state.bindings,
        "canonical": state.canonical,
        "records": entities,
        "types": types,
        "as_of": as_of,
        "clock": instant(as_of).isoformat(),
        "kinds": sorted(ENTITY_TYPES),
    })
