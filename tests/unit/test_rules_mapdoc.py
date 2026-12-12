"""Rules skill ticket 11: the Mapping Document, a spreadsheet held equal to the rules."""

from __future__ import annotations

import hashlib
import shutil
from argparse import Namespace

import pytest

from edgar_warehouse.rules import files, mapdoc


def test_every_committed_mapping_document_equals_its_rules():
    """A workbook that differs from the rules it is generated from fails here:
    a steward's change must become rules, or be regenerated away, before it
    merges. Fix with `edgar-warehouse rules mapdoc write`."""
    for path, (_, sheets, _) in mapdoc.documents().items():
        assert mapdoc.differences(path, sheets) == [], path


def test_every_configured_source_kind_and_pipeline_has_a_workbook():
    root = files.ROOT
    expected = {p.parent.name for p in files.sources_root(root).glob("*/source.yaml")}
    expected |= {p.parent.name for p in (root / "pipelines").glob("*/pipeline.yaml")}
    expected |= set(files.policy(root)["kinds"])
    if files.policy(root).get("relationships"):
        expected.add("relationships")
    assert {name for name, _, _ in mapdoc.documents(root).values()} == expected


@pytest.fixture
def rules_copy(tmp_path):
    root = tmp_path / "rules"
    shutil.copytree(files.ROOT, root)
    shutil.copytree(files.sources_root(), root.parent / "sources")
    return root


def _write_all(root):
    for path, (_, sheets, sources) in mapdoc.documents(root).items():
        mapdoc.write(path, sheets, sources)
    return mapdoc.documents(root)


def _edit(path, change):
    from openpyxl import load_workbook

    book = load_workbook(path)
    change(book)
    book.save(path)


def test_a_steward_change_is_reported_cell_by_cell(rules_copy):
    found = _write_all(rules_copy)
    path = rules_copy.parent / "sources" / "gleif" / "MAPPING.xlsx"

    def change(book):
        book["Critical data elements"].append(["gleif.level1.v1", "address", "The value is filled", "Exception", ""])
        book["Identifiers"]["B2"] = "lei_code"

    _edit(path, change)
    lines = mapdoc.differences(path, found[path][1])
    assert lines == [
        "Critical data elements row 3: added in the workbook: gleif.level1.v1 | address | The value is filled | Exception",
        'Identifiers row 2 (gleif.level1.v1), Identifier: rules say "lei", workbook says "lei_code"',
    ]


@pytest.mark.usefixtures("use_mini_rules")
def test_one_row_inserted_is_one_line_not_every_row_below_it(rules_copy):
    found = _write_all(rules_copy)
    path = rules_copy / "merge" / "kinds" / "company.xlsx"
    _edit(path, lambda book: book["Classification"].insert_rows(3))
    _edit(path, lambda book: [book["Classification"].cell(3, 1, "new-rule")])
    assert mapdoc.differences(path, found[path][1]) == [
        "Classification row 3: added in the workbook: new-rule"
    ]


@pytest.mark.usefixtures("use_mini_rules")
def test_notes_are_kept_when_the_workbook_is_regenerated(rules_copy):
    found = _write_all(rules_copy)
    path = rules_copy / "merge" / "kinds" / "company.xlsx"
    _edit(path, lambda book: book[mapdoc.NOTES].append(
        ["Rank SEC first for names", "Preferred sources", "a steward", "2026-09-28"]))
    _, sheets, sources = found[path]
    mapdoc.write(path, sheets, sources)
    assert ["Rank SEC first for names", "Preferred sources", "a steward", "2026-09-28"] in (
        mapdoc.read(path)[mapdoc.NOTES])
    assert mapdoc.differences(path, sheets) == []


def test_a_new_workbook_keeps_the_decisions_the_rules_comments_hold(rules_copy):
    found = mapdoc.documents(rules_copy)
    path = rules_copy.parent / "sources" / "sec.company" / "MAPPING.xlsx"
    path.unlink(missing_ok=True)
    _, sheets, sources = found[path]
    mapdoc.write(path, sheets, sources)
    notes = mapdoc.read(path)[mapdoc.NOTES]
    assert notes[0] == mapdoc.NOTES_HEADER
    assert any(row[1] == "source.yaml: identifiers" and "EIN" in row[0] for row in notes)


def test_regenerating_unchanged_rules_writes_the_same_file(rules_copy):
    path, (_, sheets, sources) = next(iter(mapdoc.documents(rules_copy).items()))
    mapdoc.write(path, sheets, sources)
    first = hashlib.sha256(path.read_bytes()).hexdigest()
    mapdoc.write(path, sheets, sources)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == first


def test_text_that_looks_like_a_formula_stays_text(tmp_path):
    path = tmp_path / "x.xlsx"
    mapdoc.write(path, {"Sheet": [["What"], ["=1+1"]]})
    assert mapdoc.read(path)["Sheet"] == [["What"], ["=1+1"]]


def test_the_sheets_say_what_the_rules_say():
    found = {name: sheets for name, sheets, _ in mapdoc.documents().values()}
    sec = found["sec.company"]
    assert ["sec.company.v1", "cik", "cik", "sec_cik", "Yes", "Only with a new dataset code",
            "mdm.sec.company.v1.contract.adapter.identifiers.cik"] in sec["Identifiers"]
    assert [row[1] for row in sec["Critical data elements"][1:]] == ["name"]
    assert ["company", "name", "sec.company.v1, gleif.level1.v1, iapd.adv.filings.v2, iapd.adv.custodians.v1, sec.nport.registrant.v2, sec.ncen.adviser.v1, sec.ncen.registrant.v1", "sec.company.v1",
            "Sources' rank", "each source's merge.yaml company.rank"] in sec["Who wins"]
    kind = found["company"]
    assert [row[1] for row in kind["Matching rules"][1:]] == [
        "company-cik",
        "sec-gleif-name-city-or-postcode", "sec-gleif-name-jurisdiction", "gleif-lei", "gleif-issuer-lei",
        "iapd-adv-crd", "iapd-adv-cik", "iapd-adv-custodian-lei", "iapd-adv-custodian-bd", "iapd-adv-custodian-name",
        "iapd-adv-custodian-name-form", "iapd-adv-custodian-name-place",
        "nport-registrant-cik", "nport-registrant-lei", "ncen-adviser-crd", "ncen-registrant-cik"]
    assert "Exactly one Company holds that CIK" in kind["Matching rules"][1][5]
    rows = {row[1]: row for row in kind["Matching rules"][1:]}
    assert "Exactly one Company holds that CIK" in rows["nport-registrant-cik"][5]
    assert "the country, city or postcode" in rows["sec-gleif-name-city-or-postcode"][5]
    assert "The Company holds no other value of the identifier this rule matches" in rows["sec-gleif-name-city-or-postcode"][5]
    assert ["jurisdiction", "gleif.level1.v1", "gleif.level1.v1", "Sources' rank",
            "each source's merge.yaml company.rank"] in kind["Who wins each field"]
    assert kind["Classification"]
    # Platform validation 06a: a GLEIF link starts at its child's Level 1 record, read from
    # the GLEIF record as published (L6), not from a row the older reader built.
    links = [row[2:5] for row in found["gleif"]["Fields"] if row[0] == "gleif.relationships.v1"]
    assert ["from", "RelationshipRecord.Relationship.StartNode.NodeID.$", "Link from gleif.level1.v1"] in links
    assert ["to", "RelationshipRecord.Relationship.EndNode.NodeID.$", "Link to gleif.level1.v1"] in links
    # A link's own rules, with the reason each sets the record aside with (rebuild ticket 10).
    owner = [row[2:5] for row in found["sec.ownership"]["Fields"] if row[1] == "relationship EMPLOYED_BY"]
    assert ["ends", "relationship_end_missing", "Sets the record aside when the link names no end"] in owner
    assert ["interval", "invalid_relationship_interval",
            "Sets the record aside when the link has no start, or ends before it starts"] in owner


def test_a_condition_names_its_own_kind_and_reads_a_ceiling_of_none():
    # Ticket 16, item 10: the identifier words named "Company" for every kind,
    # and a ceiling with no floor (max_count: 0) read "at least  of the list".
    found = {name: sheets for name, sheets, _ in mapdoc.documents().values()}
    security = " ".join(row[5] for row in found["security"]["Matching rules"][1:])
    assert "Security holds" in security and "Company" not in security
    steps = " ".join(row[6] for row in found["company"]["Classification"][1:])
    # Phase 1 (ticket 204) dropped the Company steps that read a ceiling of none and a floor of one, so the renderer
    # is tested on made conditions, and the Company steps still read without an empty floor.
    ceiling = mapdoc._conditions([{"primitive": "values_overlap@1", "args": {"field": "forms", "values": "bdc_election",
                                                                            "max_count": 0}}], "company")
    floor = mapdoc._conditions([{"primitive": "values_overlap@1", "args": {"field": "forms", "values": "form_10",
                                                                          "min_count": 1}}], "company")
    assert "forms holds none of the list bdc_election" in ceiling and "at least 1 of the list" in floor
    assert "at least  " not in steps and "at least  " not in ceiling
    passes = " ".join(row[5] for row in found["company"]["Matching rules"][1:])
    assert "Refused flags: none" in passes and "Refused flags: ;" not in passes


@pytest.mark.parametrize("bounds, words", [
    ({"min_count": 1}, "at least 1"), ({"min_count": 1, "max_count": 3}, "at least 1 and at most 3"),
    ({"min_count": 1, "max_count": 1}, "exactly 1"), ({"max_count": 2}, "at most 2"),
    ({"min_count": 0, "max_count": 2}, "at most 2"), ({"max_count": 0}, "none")])
def test_a_count_reads_as_its_bounds(bounds, words):
    assert mapdoc._count(bounds) == words


def test_every_link_rule_has_plain_words():
    from edgar_warehouse.mdm.adapters import LINK_RULE_NAMES

    assert tuple(mapdoc.LINK_RULES) == LINK_RULE_NAMES


def test_every_quality_test_and_fix_has_plain_words():
    from edgar_warehouse.mdm.quality import CHECKS, FIXES

    assert set(mapdoc.QUALITY_WORDS) == set(CHECKS) | set(FIXES)


def test_every_condition_the_rules_use_has_plain_words():
    used = set()
    for rules in files.policy()["kinds"].values():
        for rule in rules["rules"]:
            used |= {w["primitive"] for w in rule.get("when") or []}
            used |= {w["primitive"] for s in rule.get("steps") or [] for w in s.get("when") or []}
    assert used <= set(mapdoc.CONDITION_WORDS)


def test_a_long_list_shows_as_a_count_and_every_cell_is_text():
    assert mapdoc._text(list(range(13))) == "13 values (see the rules file)"
    assert mapdoc._text(["A", "B"]) == "A, B"
    assert mapdoc._text(3) == "3"


def test_only_selects_by_source_or_kind_name(capsys):
    from edgar_warehouse.rules.cli import _mapdoc

    args = Namespace(root=str(files.ROOT), action="check")
    assert _mapdoc(Namespace(**vars(args), only="kinds")) == 2
    assert _mapdoc(Namespace(**vars(args), only="gleif")) == 0


def test_a_field_with_its_own_rule_shows_its_own_winner(rules_copy):
    """Rules skill ticket 12: the merge engine takes a rule per field
    (`fields.<name>`), so the workbook shows it, and a steward's change to
    it is reported."""
    kind_file = rules_copy / "merge" / "kinds" / "company.yaml"
    body = files.load(kind_file)
    body["fields"] = {"address": {"sources": ["gleif.level1.v1", "sec.company.v1"]}}
    kind_file.write_text(files.dumps(body), encoding="utf-8")
    found = _write_all(rules_copy)
    by_name = {name: sheets for name, sheets, _ in found.values()}
    assert ["address", "gleif.level1.v1, sec.company.v1", "gleif.level1.v1", "Its own rule",
            "merge/kinds/company.yaml fields.address"] in by_name["company"]["Who wins each field"]
    assert ["name", "sec.company.v1, gleif.level1.v1, iapd.adv.filings.v2, iapd.adv.custodians.v1, sec.nport.registrant.v2, sec.ncen.adviser.v1, sec.ncen.registrant.v1", "sec.company.v1", "Sources' rank",
            "each source's merge.yaml company.rank"] in by_name["company"]["Who wins each field"]
    assert ["company", "address", "gleif.level1.v1, sec.company.v1", "gleif.level1.v1",
            "Its own rule", "merge/kinds/company.yaml fields.address"] in by_name["gleif"]["Who wins"]
    path = rules_copy / "merge" / "kinds" / "company.xlsx"
    rows = found[path][1]["Who wins each field"]
    row = next(i for i, r in enumerate(rows) if r[0] == "address") + 1
    _edit(path, lambda book: book["Who wins each field"].cell(row, 3, "sec.company.v1"))
    assert mapdoc.differences(path, found[path][1]) == [
        f'Who wins each field row {row} (address), Winner: rules say "gleif.level1.v1", '
        'workbook says "sec.company.v1"'
    ]


def test_a_field_rule_without_its_own_order_says_the_order_is_the_default(rules_copy):
    kind_file = rules_copy / "merge" / "kinds" / "company.yaml"
    body = files.load(kind_file)
    body["fields"] = {"name": {"max_age_days": 400}}
    kind_file.write_text(files.dumps(body), encoding="utf-8")
    sheets = {name: s for name, s, _ in mapdoc.documents(rules_copy).values()}["company"]
    assert ["name", "sec.company.v1, gleif.level1.v1, iapd.adv.filings.v2, iapd.adv.custodians.v1, sec.nport.registrant.v2, sec.ncen.adviser.v1, sec.ncen.registrant.v1", "sec.company.v1",
            "Its own rule (max_age_days: 400), order from the sources' rank",
            "merge/kinds/company.yaml fields.name; each source's merge.yaml company.rank"] in (
        sheets["Who wins each field"])


def test_a_field_with_no_one_source_path_is_refused_not_shown_wrong():
    # Issue 20 L7: the Fields sheet reads each path from the reading; a value
    # computed another way (a constant, a choice) has no one path to show.
    assert mapdoc.paths({"value": {"path": "a.b"}}) == [("", "a.b")]
    assert mapdoc.paths({"join": {"path": "lines"}}) == [("", "lines (lines)")]
    with pytest.raises(ValueError, match="cannot show a source path"):
        mapdoc.paths({"const": "x"})
