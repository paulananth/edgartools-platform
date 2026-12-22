"""A target's processing identity holds what that target reads and nothing else: a change it reads processes its files
again, and any other change (another target's rules, a word that describes a column, an engine setting its load never
takes) processes none. Invented sources only."""

import copy

import pytest

from bezalel.mdm import changed_files
from bezalel.rules import files

READ = {"format": "json", "tables": {"visit": {"columns": {"visit_id": {"path": "id"}, "definition": {"path": "text"}}}}}
SPEC = {"table": "visit", "why": "Each visit.", "definition": "One visit.", "grain": "one visit", "key": ["visit_id"],
        "columns": [{"name": "visit_id", "type": "VARCHAR", "nullable": False, "definition": "Its id.",
                     "source": "id", "sensitivity": "none"}],
        "links": None, "time": {"as_at": "loaded_at"}, "partition": None, "load_mode": "append",
        "dq_checks": [{"id": "id_filled", "check": "not_null", "column": "visit_id", "on_fail": "flag", "why": "Joins."}]}


def _step(name, operation, requires=(), **more):
    return {"name": name, "operation": operation, "requires": list(requires), "key": "{unit}", "leases": ["a"],
            "checks": ["c"], **more}


VISITS = [_step("read", "source.read", units={"slices": {"bytes": 10}}, input={"contract": "visits.yaml", "files": "*.json"}),
          _step("land", "silver.land", ["read"], input={"keys": {"table": "visit", "silver": "visit"}}),
          _step("record", "journal.record", ["land"])]
PEOPLE = [_step("read", "source.read", input={"files": "*.json"}),
          _step("join", "source.combine", ["read"], input={"contract": "join.yaml", "readings": {"rows": {"all": "read"}}}),
          _step("prepare", "mdm.prepare", ["join"], input={"keys": {"table": "person", "dataset": "clinic.person"}}),
          _step("merge", "mastering.merge", ["prepare"])]
CONTRACT = {"provider": "Clinic", "semantics": "patch", "schema_version": "1",
            "adapter": {"kind": "person", "identifier_formats": {"badge": "badge"}},
            "quality": {"version": "1", "dq_checks": [{"id": "name", "test": "present@1", "value": "fields.name"}]}}
SOURCE = {"source": "clinic", "owner": "desk", "certified": {"date": "2026-01-01"}, "read": READ,
          "execution": {"profile": "source.read", "workers": 1, "max_artifacts": 9},
          "bookkeeping": {"targets": {"visits": {}, "people": {}}},
          "dataset_contracts": {"clinic.person": {"contract": CONTRACT}, "clinic.other": {"contract": CONTRACT}}}
CATALOG = {"version": "engine-1", "kinds": ["company", "person"], "profiles": {"adviser": ["person"]},
           "master_search": {"weight": 1}, "detail_lookups": {"kind": "security"}, "pair_passes": {"parts": {}},
           "default_pair_comparison": "names", "pair_comparisons": {"names": {"eligibility_kind": "company"}}}
POLICY = {"reference_pins": {}, "kinds": {"person": {"rules": [{"rule_id": "r", "source": "clinic.person"}]},
                                          "company": {"rules": [{"rule_id": "c", "source": "clinic.other"}]}}}
TYPES = {"badge": {"identifier": "badge", "version": 1, "description": "A badge.", "parts": [{"length": 4}]},
         "plate": {"identifier": "plate", "version": 1, "parts": [{"length": 7}]}}


@pytest.fixture
def clinic(tmp_path, monkeypatch):
    """The invented source as its rules are now; `identity` is one target's under them."""
    monkeypatch.setattr(files, "sources_root", lambda *_: tmp_path)
    (tmp_path / "clinic").mkdir()

    class Clinic:
        source, visits, join, spec = map(copy.deepcopy, (SOURCE, {"read": READ, "execution": {"workers": 1}},
                                                         {"combine": {"tables": {"person": {}}}}, SPEC))
        steps = copy.deepcopy({"visits": VISITS, "people": PEOPLE})
        catalog, policy, types = map(copy.deepcopy, (CATALOG, POLICY, TYPES))

        def identity(self, target):
            (tmp_path / "clinic" / "silver-visit.yaml").write_text(files.dumps(self.spec))
            contracts = {"visits": {"visits.yaml": self.visits},
                         "people": {"source.yaml": self.source, "join.yaml": self.join}}[target]
            dataset = "clinic.person" if target == "people" else ""
            rules = changed_files.rules_read("clinic", self.steps[target], contracts, self.source, dataset)
            shared = changed_files.read_inputs(rules, self.policy, self.catalog, dataset, types=self.types)
            return changed_files.identity(rules, "p" * 64, shared)

        def moved(self, change):
            before = {target: self.identity(target) for target in self.steps}
            change(self)
            return {target for target in self.steps if self.identity(target) != before[target]}
    return Clinic()


def _at(where, *path, value):
    def change(clinic):
        place = getattr(clinic, where)
        for part in path[:-1]:
            place = place[part]
        place[path[-1]] = value
    return change


@pytest.mark.parametrize("change,moves", [
    (_at("visits", "read", "format", value="xml"), "visits"),
    (_at("visits", "read", "tables", "visit", "columns", "definition", "path", value="words"), "visits"),
    (_at("spec", "columns", 0, "type", value="BIGINT"), "visits"),
    (_at("spec", "load_mode", value="upsert"), "visits"),
    (_at("spec", "dq_checks", 0, "on_fail", value="exception"), "visits"),
    (_at("steps", "visits", 0, "input", "files", value="*.xml"), "visits"),
    (_at("source", "read", "format", value="xml"), "people"),
    (_at("join", "combine", "tables", value={}), "people"),
    (_at("source", "dataset_contracts", "clinic.person", "contract", "adapter", "kind", value="company"), "people"),
    (_at("source", "dataset_contracts", "clinic.person", "contract", "quality", "dq_checks", value=[]), "people"),
    (_at("catalog", "profiles", value={}), "people"),
    (_at("catalog", "a_later_section", value=1), "people"),
    (_at("types", "badge", "parts", 0, "length", value=5), "people"),
], ids=["read contract", "a column named definition", "column type", "load mode", "silver check", "step's files",
        "source.yaml's own read", "combine contract", "dataset contract", "quality rule", "engine setting",
        "engine setting no one has listed", "identifier type"])
def test_what_a_target_reads_moves_that_target_alone(clinic, change, moves):
    assert clinic.moved(change) == {moves}


@pytest.mark.parametrize("change", [
    _at("spec", "why", value="Another reason."),
    _at("spec", "definition", value="One visit"),
    _at("spec", "columns", 0, "definition", value="The id."),
    _at("spec", "columns", 0, "sensitivity", value="personal"),
    _at("spec", "dq_checks", 0, "why", value="It joins."),
    _at("spec", "indexes", value=[["visit_id"]]),
    _at("source", "owner", value="another-desk"),
    _at("source", "certified", value={"date": "2026-02-02"}),
    _at("source", "execution", "workers", value=2),
    _at("visits", "read", "limits", value={"max_bytes": 10}),
    _at("source", "bookkeeping", "targets", value={"visits": {}, "people": {}, "a_new_one": {}}),
    _at("source", "dataset_contracts", "clinic.other", "contract", value={}),
    _at("source", "dataset_contracts", "clinic.person", "contract", value={**CONTRACT, "semantics": "other words"}),
    _at("steps", "visits", 0, "units", value={"slices": {"bytes": 20}}),
    _at("catalog", "master_search", value={"weight": 2}),
    _at("catalog", "detail_lookups", value={}),
    _at("catalog", "pair_passes", value={"parts": {"street": {}}}),
    _at("types", "plate", "parts", 0, "length", value=8),
    _at("types", "badge", "description", value="Another word."),
], ids=["why", "table words", "column words", "sensitivity", "check words", "index", "owner", "certification", "workers", "read limit",
        "another target", "another dataset", "contract words", "slice size", "search setting", "lookup setting",
        "another kind's pair setting", "an identifier type no one names", "identifier words"])
def test_what_no_target_reads_moves_none(clinic, change):
    assert clinic.moved(change) == set()


def test_a_kind_its_pair_comparison_applies_to_reads_the_pair_settings(clinic):
    clinic.policy["kinds"]["company"]["rules"][0]["source"] = "clinic.person"
    assert clinic.moved(_at("catalog", "pair_passes", value={"parts": {"street": {}}})) == {"people"}


@pytest.mark.parametrize("handle", ["normalize_identifier@plate-v1", "plate@1"])
def test_a_type_named_through_its_normalizer_or_format_is_read(clinic, handle):
    clinic.visits["read"]["tables"]["visit"]["columns"]["visit_id"]["format"] = handle
    assert clinic.moved(_at("types", "plate", "parts", 0, "length", value=8)) == {"visits"}


def test_a_derived_table_moves_no_target_since_its_build_names_what_it_rebuilds(clinic):
    derive = _step("derive", "silver.derive", ["land"], input={"keys": {"silver": "visit_count", "reads": "visit"}})
    assert clinic.moved(lambda c: c.steps["visits"].append(derive)) == set()


def test_a_landing_whose_table_has_no_spec_is_refused(clinic):
    clinic.steps["visits"][1]["input"]["keys"]["silver"] = "visitor"
    with pytest.raises(ValueError, match="visitor"):
        clinic.identity("visits")


def test_a_contract_section_no_one_has_placed_is_refused(clinic):
    clinic.visits["reshape"] = {}
    with pytest.raises(ValueError, match="reshape"):
        clinic.identity("visits")
