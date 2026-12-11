"""The waterfall pass: the left source's records read from the store, the right source's from its whole
publication, paired one to one pass by pass, by the default pair comparison (ticket 202, step A). Invented names
only."""
from collections import Counter

import pytest

from edgar_warehouse.mdm import waterfall_passes, waterfall
from edgar_warehouse.mdm.catalog import CATALOG
from edgar_warehouse.mdm.store import Conflict

ADDRESS = {"street": "1 Example Way", "city": "Exampleton", "postcode": "12345", "country": "US"}
PASSES = [{"pass": "name and street", "compare": ["street", "city", "postcode"], "rule_id": "r1"},
          {"pass": "name only", "compare": None, "rule_id": "r2"}]
COMPARISON = CATALOG["pair_comparisons"][CATALOG["default_pair_comparison"]]
LEFT, RIGHT = "normalize_text@sec-legal-form-kept-v1", "normalize_text@legal-form-kept-v1"


def spec(over_shared=10):
    return {"passes": PASSES, "over_shared": over_shared, "comparison": COMPARISON,
            "left_normalizer": LEFT, "right_normalizer": RIGHT}


def key(name):
    return waterfall_passes.normalizer(RIGHT)(name)


def sec_record(cik, name, address=ADDRESS):
    return waterfall_passes.record(cik, {"name": name, "state_of_incorporation": "DE"},
                          {"address": address, "business_country": "US"}, None, {"cik": cik})


def entity(lei, *names, address=ADDRESS, eligible=True):
    keys = frozenset(key(n) for n in names)
    return waterfall_passes.Right(lei, keys, waterfall_passes.place(address), "US-DE", eligible, "2026-01-01",
                                  legal=key(names[0]))


def test_filers_come_from_the_stored_company_records():
    [filer] = waterfall.lefts_from_records([sec_record("0000000001", "Alpha Widgets Inc")], spec())

    assert filer.id == "0000000001"
    assert filer.key == "ALPHA WIDGETS INC"
    assert filer.place.key == ("1 Example Way", "12345", "US")


def test_a_name_held_by_one_filer_and_one_entity_binds_in_the_first_pass_that_agrees():
    filers = waterfall.lefts_from_records([sec_record("0000000001", "Alpha Widgets Inc")], spec())

    pairs = waterfall.assignments(filers, [entity("LEI-A", "Alpha Widgets Inc")], spec(), right_addresses=Counter())

    assert pairs["0000000001"]["lei"] == "LEI-A" and pairs["0000000001"]["pass"] == "name and street"


def test_a_name_two_filers_share_binds_neither():
    filers = waterfall.lefts_from_records([sec_record("0000000001", "Alpha Widgets Inc"),
                                            sec_record("0000000002", "Alpha Widgets Inc")], spec())

    pairs = waterfall.assignments(filers, [entity("LEI-A", "Alpha Widgets Inc")], spec(), right_addresses=Counter())

    assert pairs == {}


def test_the_gleif_address_counts_join_the_filers_when_an_address_is_over_shared():
    # An address more than `over_shared` entities use is compared by its country only, so the street pass
    # no longer tells two places apart: the shared GLEIF count is part of the answer.
    other = {**ADDRESS, "street": "9 Elsewhere Road"}
    filers = waterfall.lefts_from_records([sec_record("0000000001", "Alpha Widgets Inc", other)], spec())
    gleif = Counter({("1 Example Way", "12345", "US"): 50})

    pairs = waterfall.assignments(filers, [entity("LEI-A", "Alpha Widgets Inc")], spec(3), right_addresses=gleif)

    assert pairs["0000000001"]["pass"] == "name only"


def test_the_pass_pairs_each_filer_with_its_entity_and_a_shared_name_binds_neither_filer():
    filers = waterfall.lefts_from_records([
        sec_record("0000000001", "Alpha Widgets Inc"),
        sec_record("0000000002", "Beta Gadgets Inc", {**ADDRESS, "street": "2 Other Street"}),
        sec_record("0000000003", "Gamma Tools Inc"),
        sec_record("0000000004", "Gamma Tools Inc")], spec())
    entities = [entity("LEI-A", "Alpha Widgets Inc"), entity("LEI-B", "Beta Gadgets Inc"),
                entity("LEI-G", "Gamma Tools Inc")]
    gleif = Counter({("1 Example Way", "12345", "US"): 4})

    new = waterfall.assignments(filers, entities, spec(), right_addresses=gleif)

    assert {cik: pair["lei"] for cik, pair in new.items()} == {"0000000001": "LEI-A", "0000000002": "LEI-B"}


class FakeStore:
    """A store that answers only a query handed the source code it holds records for."""

    def __init__(self, source_code, rows):
        self.source_code, self.rows_given = source_code, rows

    def rows(self, sql, values=()):
        return self.rows_given if list(values) == [self.source_code] else []


def test_the_stored_company_records_become_filers_whether_the_body_is_text_or_already_parsed():
    import json
    store = FakeStore("sec.company.v1", [(json.dumps(sec_record("0000000001", "Alpha Widgets Inc")),),
                                         (sec_record("0000000002", "Beta Gadgets Inc"),)])

    filers = waterfall.stored_lefts(store, "sec.company.v1", spec())

    assert [f.id for f in filers] == ["0000000001", "0000000002"]
    assert waterfall.stored_lefts(store, "another.source", spec()) == []  # only the asked source's records


def gleif_tables(*legal_names, address=ADDRESS, copies=1):
    """The whole-publication reading's tables for invented entities (one legal name each)."""
    rows = []
    for number, name in enumerate(legal_names):
        legal = key(name)
        rows.append({"key": legal, "lei": f"LEI-{number}", "updated": "2026-01-01", "source_index": number,
                     "cascade": {"legal": legal, "lei": f"LEI-{number}", "place": address, "jurisdiction": "US-DE",
                                 "eligible": True, "last_update": "2026-01-01"}})
    return {"a_legal": rows, "b_other": [], "c_transliterated": [],
            "d_addresses": [{"street": address["street"], "postcode": address["postcode"],
                             "country": address["country"]}] * copies}


def test_folding_keeps_the_entities_that_hold_a_wanted_name_and_counts_every_address():
    wanted = {key("Alpha Widgets Inc")}
    counts = Counter()

    legal, other, entities = waterfall.fold_reading(
        [gleif_tables("Alpha Widgets Inc", "Unrelated Holdings Inc", copies=2)], names_wanted=wanted,
        address_counts=counts, identifier="lei")

    assert [e.id for e in entities] == ["LEI-0"]  # the entity that holds no wanted name is not a candidate
    assert legal == {key("Alpha Widgets Inc"): {"LEI-0": "2026-01-01"},
                     key("Unrelated Holdings Inc"): {"LEI-1": "2026-01-01"}}
    assert counts == Counter({("1 Example Way", "12345", "US"): 2})


def test_the_pass_over_a_publication_pairs_the_stored_filers_with_its_entities():
    filers = waterfall.lefts_from_records([sec_record("0000000001", "Alpha Widgets Inc"),
                                            sec_record("0000000002", "Beta Gadgets Inc")], spec())

    pairs = waterfall.over_publication(filers, [gleif_tables("Alpha Widgets Inc", "Beta Gadgets Inc")], spec())

    assert {cik: pair["lei"] for cik, pair in pairs.items()} == {"0000000001": "LEI-0", "0000000002": "LEI-1"}


class FakeOpened:
    """Stands for `source_readings.OpenedExtract`: one archive, a `wanted` lookup and the tables of one chunk."""

    def __init__(self, tables, wanted, records=1, contract=None):
        self.contract, self.artifacts = contract, [{"record_count": records, "input": {"sha256": "a" * 64}}]
        self._tables, self._wanted = tables, wanted

    def lookup_sets(self, _):
        return {"wanted": self._wanted}

    def chunks(self):
        yield 0, 0, {"tables": self._tables}, 0


def serve(monkeypatch, wanted, records=1):
    from edgar_warehouse.rules import files as rules_files
    tables = gleif_tables("Alpha Widgets Inc")
    monkeypatch.setattr(waterfall.source_readings, "OpenedExtract",
                        lambda *a, **k: FakeOpened(tables, wanted, records, rules_files.load(waterfall.reading_path(spec()))))


def test_declared_pairs_read_the_publication_for_the_names_of_the_stored_records(monkeypatch):
    filers = waterfall.lefts_from_records([sec_record("0000000001", "Alpha Widgets Inc")], spec())
    serve(monkeypatch, waterfall.wanted_names(filers))

    publication, found = waterfall.declared_pairs(filers, {}, None, 1, spec())

    assert publication["record_count"] == 1 and publication["archive_sha256"] == "a" * 64
    assert {cik: pair["lei"] for cik, pair in found.items()} == {"0000000001": "LEI-0"}


def test_a_reading_that_projected_other_names_is_refused(monkeypatch):
    filers = waterfall.lefts_from_records([sec_record("0000000001", "Alpha Widgets Inc")], spec())
    serve(monkeypatch, {"someone else"})

    with pytest.raises(Conflict, match="other names"):
        waterfall.declared_pairs(filers, {}, None, 1, spec())


def test_a_reading_the_pair_comparison_does_not_name_is_refused(monkeypatch):
    filers = waterfall.lefts_from_records([sec_record("0000000001", "Alpha Widgets Inc")], spec())
    monkeypatch.setattr(waterfall.source_readings, "OpenedExtract",
                        lambda *a, **k: FakeOpened(gleif_tables("Alpha Widgets Inc"), waterfall.wanted_names(filers),
                                                   1, {"another": "recipe"}))

    with pytest.raises(Conflict, match="was not made by"):
        waterfall.declared_pairs(filers, {}, None, 1, spec())
