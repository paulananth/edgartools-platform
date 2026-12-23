"""Configured mastering vocabulary; no source or entity choices in the engine."""
from pathlib import Path
import copy

from bezalel.rules import files

RELATIVE = Path("mastering/engine-v1.yaml")


def _selected_path(root=None):
    """An explicit catalog wins; partial authoring roots use the shipped build."""
    if root is not None: return Path(root) / RELATIVE
    selected = files.ROOT / RELATIVE
    if selected.is_file(): return selected
    shipped = files.BUNDLED if files.BUNDLED.is_dir() else files.INSTALL / "rules"
    return shipped / RELATIVE


def load(root=None):
    path = _selected_path(root)
    return _read(files.combined(path), path)


def _read(body, path):
    """The catalog (the core's settings and each ark's part), its entity types read from the code set it pins, in the rules
    folder it came from."""
    if isinstance(body, dict) and "kinds" in body:
        if not isinstance(body["kinds"], dict):
            raise ValueError("Mastering engine catalog pins its entity types as an RDM code set")
        body["kinds"] = [code["code"] for code in files.published_reference(body["kinds"], path.parents[1])]
    return _validate(body)


# A section no ark gives, empty.
DEFAULTS = {"kinds": [], "name_fields": [], "profiles": {}, "reference_tables": {}, "default_jurisdiction_table": None,
            "pair_comparisons": {}, "default_pair_comparison": None, "pair_passes": None}


def _validate(body):
    """The core names only the version; each section an ark gives is checked, and one no ark gives is empty."""
    if (not isinstance(body, dict) or set(body) - DEFAULTS.keys() - {"version"}
        or not isinstance(body.get("version"), str) or not body["version"]):
        raise ValueError("Mastering engine catalog must name its version and configured sections")
    named = body.get("name_fields", [])
    if (not isinstance(named, list) or any(not isinstance(field, str) or not field or field.strip() != field for field in named)
            or len(set(named)) != len(named)):
        raise ValueError("Mastering engine catalog names each name field once")
    entity_types = body.get("kinds", [])
    if "kinds" in body and (not isinstance(entity_types, list) or not entity_types
                            or not all(isinstance(k, str) and k.strip() == k and k for k in entity_types)
                            or len(set(entity_types)) != len(entity_types)):
        raise ValueError("Mastering engine catalog names distinct entity types")
    profiles = body.get("profiles", {})
    if (not isinstance(profiles, dict) or any(not isinstance(role, str) or not role or not isinstance(allowed, list)
        or not allowed or not all(isinstance(k, str) for k in allowed) or set(allowed) - set(entity_types)
        or len(set(allowed)) != len(allowed) for role, allowed in profiles.items())):
        raise ValueError("Mastering profile eligibility names configured entity types")
    references = body.get("reference_tables", {})
    if ({"reference_tables", "default_jurisdiction_table"} & set(body)) and (
        not isinstance(references, dict) or not references
        or any(not isinstance(alias, str) or not alias or not isinstance(spec, dict)
               or set(spec) != {"pin", "target_set", "match_type"}
               or any(not isinstance(value, str) or not value or value.strip() != value for value in spec.values())
               for alias, spec in references.items())
        or not isinstance(body.get("default_jurisdiction_table"), str)
        or body["default_jurisdiction_table"] not in references):
        raise ValueError("Mastering reference tables name pinned crosswalk selectors and a configured compatibility table")
    comparisons = body.get("pair_comparisons", {})
    if ({"pair_comparisons", "default_pair_comparison"} & set(body)) and (
        not isinstance(comparisons, dict) or not comparisons
        or any(not isinstance(alias, str) or not alias or alias.strip() != alias for alias in comparisons)
        or not isinstance(body.get("default_pair_comparison"), str)
        or body["default_pair_comparison"] not in comparisons):
        raise ValueError("Mastering pair comparison names configured selectors and a compatibility profile")
    for pair in comparisons.values():
        _validate_pair_comparison(pair, entity_types, references)
    if "pair_passes" in body:
        _validate_pair_passes(body["pair_passes"])
    return {**copy.deepcopy(DEFAULTS), **body}


COMPARES = {"overlap", "equal", "postal", "place"}
FLAG_TESTS = {"place_conflict", "held_by_another"}


def _names(value) -> bool:
    return isinstance(value, str) and bool(value) and value.strip() == value


def _validate_pair_passes(vocabulary):
    """The waterfall's vocabulary: an address, the parts a pass may compare, what an over-shared address keeps, and
    the flags a pair carries (each part and flag by a comparison or test the engine runs)."""
    address = vocabulary.get("address") if isinstance(vocabulary, dict) else None
    if (not isinstance(vocabulary, dict) or set(vocabulary) != {"address", "over_shared_keeps", "parts", "flags"}
        or not isinstance(address, dict) or set(address) != {"lines", "postcode", "postcode_key_length", "country"}
        or not isinstance(address["lines"], list) or not address["lines"] or not all(map(_names, address["lines"]))
        or not _names(address["postcode"]) or not _names(address["country"])
        or type(address["postcode_key_length"]) is not int or address["postcode_key_length"] < 1
        or not isinstance(vocabulary["over_shared_keeps"], list) or not all(map(_names, vocabulary["over_shared_keeps"]))
        or not isinstance(vocabulary["parts"], dict) or not vocabulary["parts"]
        or any(not _names(name) or not isinstance(part, dict) or part.get("compare") not in COMPARES
               or set(part) - {"compare", "field"} or (part["compare"] != "overlap") != _names(part.get("field"))
               for name, part in vocabulary["parts"].items())
        or not isinstance(vocabulary["flags"], dict)
        or any(not _names(name) or not isinstance(flag, dict) or flag.get("test") not in FLAG_TESTS
               or set(flag) - {"test", "field"} or (flag["test"] == "place_conflict") != _names(flag.get("field"))
               for name, flag in vocabulary["flags"].items())):
        raise ValueError("The waterfall's vocabulary declares an address, its parts, what an over-shared address keeps "
                         "and its flags, each by a comparison or test the engine runs")


def _validate_pair_comparison(pair, entity_types, references):
    text_fields = {"name_field", "identifier_namespace", "name_count_field", "waterfall_field", "waterfall_identifier_field",
                   "eligibility_kind", "status_field", "registration_status_field", "left_country_field",
                   "right_last_update_field", "eligibility_test", "name_count_reading", "waterfall_version"}
    list_fields = {"eligibility_categories", "left_address_fields", "right_address_fields"}
    optional = {"left_jurisdiction_field", "right_jurisdiction_field"}  # the fields a `jurisdiction` part compares
    if isinstance(pair, dict) and "left_jurisdiction_table" in pair:
        if pair["left_jurisdiction_table"] not in references:
            raise ValueError("Mastering pair comparison reads its left jurisdiction through a configured reference table")
        pair = {k: v for k, v in pair.items() if k != "left_jurisdiction_table"}
    if (not isinstance(pair, dict) or not (text_fields | list_fields) <= set(pair) <= text_fields | list_fields | optional
        or any(not isinstance(pair[key], str) or not pair[key] or pair[key].strip() != pair[key]
               for key in text_fields | (optional & set(pair)))
        or (optional & set(pair) and optional - set(pair))
        or pair["eligibility_kind"] not in entity_types
        or any(not isinstance(pair[key], list) or not pair[key]
               or any(not isinstance(value, str) or not value or value.strip() != value for value in pair[key])
               or len(set(pair[key])) != len(pair[key]) for key in list_fields)):
        raise ValueError("Mastering pair comparison requires configured record selectors and eligibility")


def _snapshot(path):
    return {part.resolve(): part.read_bytes() for part in files.part_files(path)}


LOADED_PATH = _selected_path().resolve()
LOADED = _snapshot(LOADED_PATH)
CATALOG = _read(files.combined(LOADED_PATH), LOADED_PATH)


def assert_current():
    """A running process cannot adopt a different catalog under an old snapshot."""
    if _selected_path().resolve() != LOADED_PATH or _snapshot(LOADED_PATH) != LOADED:
        raise ValueError("Mastering engine catalog changed after loading; start a new qualified execution")


assert_current()  # the parts read are the parts snapshotted


def paths():
    """The catalog's files: the core's and each ark's part."""
    assert_current()
    return list(LOADED)
