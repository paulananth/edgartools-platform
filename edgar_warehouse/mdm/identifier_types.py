"""Identifier types declared as rules, not code: `rules/identifiers/<name>.yaml`.

The engine checks each declaration and keeps or refuses a value by it, for every caller (a Dataset Contract's
formats, matching, quality and silver checks, and a source contract's `identifier` check); this module reads the
files and asks it. No identifier is written in code.

- A checked identifier (`parts`) gives the format `<name>` and the normalizer `normalize_identifier@<name>-v<version>`
  a matching rule compares with (`compared_as`).
- An id made from words (`made_from`) gives the format `<name>@<version>`, and the version is in the id's text.

A changed declaration is a new version: its normalizer and its id get a new name.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


class DeclarationError(ValueError):
    """A declaration this build cannot run as written."""


def _engine(command: dict) -> dict:
    from edgar_warehouse.rules.source_engine import identifier_types

    return identifier_types(command)


def _plain(item):
    """A value the engine reads: JSON's own types pass; any other is written as Python writes it."""
    if item is None or isinstance(item, (str, bool, int, float)):
        return item
    if isinstance(item, dict):
        return {str(k): _plain(v) for k, v in item.items()}
    if isinstance(item, (list, tuple)):
        return [_plain(v) for v in item]
    return str(item)


@dataclass(frozen=True)
class IdentifierType:
    name: str
    version: int
    declaration: dict = field(repr=False)
    format: str
    refusal_reason: str
    checksum_reason: str | None
    normalizer_name: str | None
    # How a matching rule compares two values: {"upper": bool, "keep": characters or None, "decimal_digits": bool,
    # "drop_leading_zeros": bool}.
    compared_as: dict | None
    family: str | None
    length: int
    pattern: str | None

    def refusal(self, item) -> tuple[str | None, str | None]:
        """The value as kept, and the reason it is refused (None when it is not); an empty kept value is no id."""
        answer = _engine({"action": "format_identifier", "declaration": self.declaration, "value": _plain(item)})
        return answer["value"], answer["refusal"]

    def normalize(self, item) -> str:
        from edgar_warehouse.rules.source_engine import apply_record_rules

        return apply_record_rules({
            "action": "prepare_matching_value", "name": self.normalizer_name,
            "value": item, "normalizers": {self.normalizer_name: self.compared_as},
        })


def declared(body: dict, name: str) -> IdentifierType:
    """One declaration, checked by the engine; a declaration this build cannot run is refused."""
    if body.get("identifier") != name:
        raise DeclarationError(f"rules/identifiers/{name}.yaml: `identifier` is the file's name")
    try:
        found = _engine({"action": "check_identifier", "declaration": body})
    except ValueError as error:
        raise DeclarationError(str(error)) from None
    return IdentifierType(
        name=name, version=body["version"], declaration=body, format=found["format"],
        refusal_reason=found["refusal"], checksum_reason=found["checksum_refusal"],
        normalizer_name=found["normalizer"], compared_as=found["compared_as"], family=found["family"],
        length=found["length"], pattern=found["pattern"],
    )


def load(root: Path | None = None) -> dict[str, IdentifierType]:
    """The rules root's declarations (`EDGAR_RULES_ROOT`, read once at import:
    a trial with its own rules folder sets it, since a declaration is a
    format and a normalizer for the whole process, not for one policy)."""
    from edgar_warehouse.rules import files

    return {name: declared(body, name) for name, body in files.identifiers(root).items()}


TYPES = load()
# What each declared normalizer does, as the engine's matching reads it.
COMPARISONS = {kind.normalizer_name: kind.compared_as for kind in TYPES.values() if kind.normalizer_name}
