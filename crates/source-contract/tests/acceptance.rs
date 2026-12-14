//! The engine's acceptance suite (mastering to-do 15).
//!
//! Codex's research probes (`docs/research/configuration-replacement-results-2026-10-02.md`)
//! showed what the prototype got wrong. Each counterexample that blocked a
//! replacement is turned around here: the engine keeps CDATA, fails closed on
//! a bad document, sets aside a record its checks refuse, reads JSON and runs
//! a declared custom step.

use std::collections::{BTreeMap, BTreeSet};
use std::io::Write;
use std::path::PathBuf;

use source_contract::{Engine, Lookups, Raw, Reading, Rejected, Steps, Val};

const CODE_1: &str = "EXAMPLEREGISTRY00106";
const CODE_2: &str = "EXAMPLEREGISTRY00203";

fn fixtures() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures")
}

fn engine() -> Engine {
    Engine::load(&fixtures().join("registry.yaml"), Steps::new()).unwrap()
}

fn fixture() -> String {
    std::fs::read_to_string(fixtures().join("registry-two-records.xml")).unwrap()
}

fn scope(codes: &[&str]) -> Lookups {
    BTreeMap::from([(
        "eligible_codes".to_string(),
        codes.iter().map(|l| l.to_string()).collect::<BTreeSet<_>>().into(),
    )])
}

fn read(xml: &str) -> Result<Reading, Rejected> {
    engine().read(xml.as_bytes(), &scope(&[CODE_1, CODE_2]))
}

fn rejected(xml: &str) -> String {
    read(xml).unwrap_err().code
}

fn configured(yaml: &str, steps: Steps) -> Result<Engine, Rejected> {
    Engine::from_yaml(yaml, steps)
}

#[test]
fn projects_both_namespaced_registry_rows_as_the_golden_file_says() {
    let reading = read(&fixture()).unwrap();
    let rows = &reading.tables["registry_record"];
    let golden: serde_json::Value =
        serde_json::from_str(&std::fs::read_to_string(fixtures().join("rust_scalar_expected.json")).unwrap())
            .unwrap();
    let expected = golden.as_array().unwrap();
    assert_eq!(rows.len(), expected.len());
    for (actual, expected) in rows.iter().zip(expected) {
        for (key, value) in expected.as_object().unwrap() {
            let value = match value {
                serde_json::Value::Null => Val::Null,
                serde_json::Value::String(text) => Val::Str(text.clone()),
                serde_json::Value::Number(n) => Val::Int(n.as_i64().unwrap()),
                other => panic!("unexpected golden scalar: {other:?}"),
            };
            assert_eq!(actual[key], value, "{key}");
        }
    }
    assert_eq!(rows[0]["language"], Val::Str("en".into()));
    assert!(reading.deferred.is_empty());
}

#[test]
fn cdata_is_kept() {
    let xml = fixture().replace(
        "<reg:LegalName>Example Limited</reg:LegalName>",
        "<reg:LegalName><![CDATA[Café Limited]]></reg:LegalName>",
    );
    assert_eq!(read(&xml).unwrap().tables["registry_record"][1]["name"], Val::Str("Café Limited".into()));
}

#[test]
fn a_bad_document_fails_closed() {
    let xml = fixture();
    let header_start = xml.find("  <reg:Header>").unwrap();
    let header_end = xml.find("  </reg:Header>").unwrap() + "  </reg:Header>".len();
    let cases = [
        (xml.replace("reg:RegistryData", "reg:OtherData"), "wrong_root"),
        ("<RegistryData><Records></RegistryData>".to_string(), "malformed"),
        (xml.replace("urn:example:registry", "urn:wrong"), "wrong_namespace"),
        (xml.replace("<?xml version=\"1.0\" encoding=\"UTF-8\"?>", "<!DOCTYPE RegistryData []>"), "dtd"),
        (format!("{}{}", &xml[..header_start], &xml[header_end..]), "missing_required"),
        (xml.replace("<reg:RecordCount>2</reg:RecordCount>", "<reg:RecordCount>999</reg:RecordCount>"), "record_count"),
        (
            xml.replace(
                "<reg:RecordCount>2</reg:RecordCount>",
                "<reg:RecordCount>2</reg:RecordCount><reg:RecordCount>2</reg:RecordCount>",
            ),
            "repeated_path",
        ),
        (
            xml.replace(&format!("<reg:Code>{CODE_1}</reg:Code>"), &format!("<reg:Code>{CODE_1}</reg:Code><reg:Code>{CODE_2}</reg:Code>")),
            "repeated_path",
        ),
        ("<!DOCTYPE x [<!ENTITY e \"boom\">]><RegistryData>&e;</RegistryData>".to_string(), "dtd"),
    ];
    for (bad, code) in cases {
        assert_eq!(rejected(&bad), code, "{bad}");
    }
}

#[test]
fn records_the_checks_refuse_are_set_aside_with_the_readers_reasons() {
    let deletion = "</reg:Entity><reg:Extension><reg:Deletion>true</reg:Deletion></reg:Extension>";
    let cases = [
        (fixture().replacen(CODE_1, "NOT-A-CODE", 1), "invalid_registry_code"),
        (fixture().replacen(CODE_1, "EXAMPLEREGISTRY00107", 1), "invalid_registry_code_checksum"),
        (fixture().replacen("</reg:Entity>", deletion, 1), "deletion_flag"),
        (
            fixture().replacen(
                "<reg:EntityCategory>GENERAL</reg:EntityCategory>",
                "<reg:EntityCategory>UNKNOWN</reg:EntityCategory>",
                1,
            ),
            "invalid_identity_kind",
        ),
    ];
    for (xml, reason) in cases {
        let reading = read(&xml).unwrap();
        assert_eq!(reading.tables["registry_record"].len(), 1, "{reason}");
        let set_aside = &reading.deferred[0];
        assert_eq!((set_aside.table.as_str(), set_aside.ordinal, set_aside.reason.as_str()),
                   ("registry_record", 1, reason));
    }
    // The raw record is kept the way the Python readers shape it.
    let reading = engine().read(fixture().as_bytes(), &scope(&[CODE_2])).unwrap();
    let Raw::Map(raw) = &reading.deferred[0].raw else { panic!("raw record") };
    assert_eq!(reading.deferred[0].reason, "outside_approved_company_scope");
    assert_eq!(raw["Code"], Raw::Map(BTreeMap::from([("$".to_string(), Raw::Text(CODE_1.into()))])));
}

#[test]
fn a_lookup_the_caller_does_not_supply_fails_closed() {
    assert_eq!(engine().read(fixture().as_bytes(), &Lookups::new()).unwrap_err().code, "missing_lookup");
}

#[test]
fn json_records_are_read_with_the_same_paths() {
    let e = configured(
        "read:\n  format: json\n  tables:\n    rows:\n      each: records\n      columns:\n        registry_code: { text: { path: Code.$ } }\n        lang: { text: { path: Entity.LegalName.@lang } }\n        n: { number: { path: n } }\n",
        Steps::new(),
    )
    .unwrap();
    let reading = e
        .read(br#"{"records":[{"Code":{"$":"A"},"Entity":{"LegalName":{"@lang":"en","$":"X"}},"n":2},{"Code":{"$":"B"}}]}"#, &Lookups::new())
        .unwrap();
    let rows = &reading.tables["rows"];
    assert_eq!((rows[0]["registry_code"].clone(), rows[0]["lang"].clone(), rows[0]["n"].clone()),
               (Val::Str("A".into()), Val::Str("en".into()), Val::Float(2.0)));
    assert_eq!(rows[1]["registry_code"], Val::Str("B".into()));
    assert_eq!(e.read(b"{\"records\": [", &Lookups::new()).unwrap_err().code, "malformed");
}

#[test]
fn jsonl_and_csv_read_one_record_per_line() {
    let jsonl = configured(
        "read:\n  format: jsonl\n  tables:\n    rows:\n      each: record\n      columns:\n        a: { text: { path: a } }\n",
        Steps::new(),
    )
    .unwrap();
    let rows = jsonl.read(b"{\"a\":\"x\"}\n\n{\"a\":\"y\"}\n", &Lookups::new()).unwrap().tables["rows"].clone();
    assert_eq!(rows.iter().map(|r| r["a"].clone()).collect::<Vec<_>>(), [Val::Str("x".into()), Val::Str("y".into())]);
    let csv = configured(
        "read:\n  format: csv\n  tables:\n    rows:\n      each: record\n      columns:\n        a: { text: { path: a } }\n        b: { number: { path: b } }\n",
        Steps::new(),
    )
    .unwrap();
    let rows = csv.read(b"a,b\n\"x, y\",1\nz,\n", &Lookups::new()).unwrap().tables["rows"].clone();
    assert_eq!(rows[0]["a"], Val::Str("x, y".into()));
    assert_eq!((rows[1]["a"].clone(), rows[1]["b"].clone()), (Val::Str("z".into()), Val::Null));
    assert_eq!(csv.read(b"a,b\n1,2,3\n", &Lookups::new()).unwrap_err().code, "malformed");
}

#[test]
fn a_reading_that_sets_aside_a_wrong_width_row_reads_the_others() {
    let contract = |format: &str, option: &str| {
        format!("read:\n  format: {format}\n{option}  tables:\n    rows:\n      each: record\n      columns:\n        a: {{ text: {{ path: a }} }}\n    names:\n      each: record\n      columns:\n        b: {{ text: {{ path: b }} }}\n")
    };
    let bytes = b"a,b\nx,1\nshort\nz,2\nw,3,4\n";
    // Without the option, one row of the wrong width refuses the whole file.
    let strict = configured(&contract("csv", ""), Steps::new()).unwrap();
    assert_eq!(strict.read(bytes, &Lookups::new()).unwrap_err().code, "malformed");
    let lenient = configured(&contract("csv", "  on_wrong_width: set_aside\n"), Steps::new()).unwrap();
    let reading = lenient.read(bytes, &Lookups::new()).unwrap();
    let a: Vec<_> = reading.tables["rows"].iter().map(|r| r["a"].clone()).collect();
    assert_eq!(a, [Val::Str("x".into()), Val::Str("z".into())]);
    assert_eq!(reading.tables["names"].len(), 2);
    // Each table of the reading sets aside the short row (2) and the long one (4), by ordinal.
    let aside: Vec<_> = reading.deferred.iter().map(|d| (d.table.as_str(), d.ordinal, d.reason.as_str())).collect();
    assert_eq!(aside, [("rows", 2, "wrong_width"), ("rows", 4, "wrong_width"), ("names", 2, "wrong_width"), ("names", 4, "wrong_width")]);
    // A quote left open swallows the lines after it into one short record: that is not one bad row, so it refuses.
    assert_eq!(lenient.read(b"a,b\nx,1\n\"y,2\nz,3\n", &Lookups::new()).unwrap_err().code, "malformed");
    assert_eq!(lenient.read(b"a,b\nx,1\n\"y,2\nz,3\nw,4\n", &Lookups::new()).unwrap_err().code, "malformed");
    let tsv = configured(&contract("tsv", "  on_wrong_width: set_aside\n"), Steps::new()).unwrap();
    assert_eq!(tsv.read(b"a\tb\nx\t1\nshort\n", &Lookups::new()).unwrap().deferred.len(), 2);
    // Only CSV and TSV have a width, and set_aside is the only choice.
    assert!(configured(&contract("jsonl", "  on_wrong_width: set_aside\n"), Steps::new()).is_err());
    assert!(configured(&contract("csv", "  on_wrong_width: skip\n"), Steps::new()).is_err());
}

#[test]
fn tsv_reads_as_csv_does_with_tabs_and_no_quoting() {
    let contract = |format: &str| {
        format!("read:\n  format: {format}\n  tables:\n    rows:\n      each: record\n      columns:\n        a: {{ text: {{ path: a }} }}\n        b: {{ number: {{ path: b }} }}\n")
    };
    let csv = configured(&contract("csv"), Steps::new()).unwrap();
    let tsv = configured(&contract("tsv"), Steps::new()).unwrap();
    let from_csv = csv.read(b"a,b\nx y,1\nz,\n", &Lookups::new()).unwrap();
    let from_tsv = tsv.read(b"a\tb\nx y\t1\nz\t\n", &Lookups::new()).unwrap();
    assert_eq!(from_csv, from_tsv); // the same rows, the same types
    // A quote mark is an ordinary character: a tab never occurs inside a value.
    let quoted = tsv.read(b"a\tb\nsay \"x\" and \"y\t2\n", &Lookups::new()).unwrap();
    assert_eq!(quoted.tables["rows"][0]["a"], Val::Str("say \"x\" and \"y".into()));
    assert_eq!(tsv.read(b"a\tb\n1\t2\t3\n", &Lookups::new()).unwrap_err().code, "malformed");
    let encoded = contract("tsv").replace("read:\n", "read:\n  encoding: windows-1252\n");
    let e = configured(&encoded, Steps::new()).unwrap();
    assert_eq!(e.read(b"a\tb\nSOCI\xC9T\xC9\t1\n", &Lookups::new()).unwrap().tables["rows"][0]["a"], Val::Str("SOCI\u{c9}T\u{c9}".into()));
    let zip = "read:\n  format: tsv\n  container: zip\n  member: \"B*.tsv\"\n  limits: { max_bytes: 100000, max_member_bytes: 1000 }\n  tables:\n    rows:\n      each: record\n      columns:\n        a: { text: { path: a } }\n";
    let z = configured(zip, Steps::new()).unwrap();
    let many = zipped(&[("A.tsv", "a\nx\n"), ("B.tsv", "a\ny\n")]);
    assert_eq!(z.read(&many, &Lookups::new()).unwrap().tables["rows"][0]["a"], Val::Str("y".into()));
}

fn zipped(members: &[(&str, &str)]) -> Vec<u8> {
    let mut out = std::io::Cursor::new(Vec::new());
    let mut zip = zip::ZipWriter::new(&mut out);
    for (name, body) in members {
        zip.start_file(*name, zip::write::SimpleFileOptions::default()).unwrap();
        zip.write_all(body.as_bytes()).unwrap();
    }
    zip.finish().unwrap();
    out.into_inner()
}

#[test]
fn a_zip_holds_exactly_one_member_within_its_bound() {
    let contract = |max: usize| {
        format!("read:\n  format: jsonl\n  container: zip\n  limits: {{ max_bytes: 100000, max_member_bytes: {max} }}\n  tables:\n    rows:\n      each: record\n      columns:\n        a: {{ text: {{ path: a }} }}\n")
    };
    let e = configured(&contract(1000), Steps::new()).unwrap();
    let one = zipped(&[("a.jsonl", "{\"a\":\"x\"}\n")]);
    assert_eq!(e.read(&one, &Lookups::new()).unwrap().tables["rows"][0]["a"], Val::Str("x".into()));
    let two = zipped(&[("a.jsonl", "{}"), ("b.jsonl", "{}")]);
    assert_eq!(e.read(&two, &Lookups::new()).unwrap_err().code, "zip_members");
    let small = configured(&contract(4), Steps::new()).unwrap();
    assert_eq!(small.read(&one, &Lookups::new()).unwrap_err().code, "limit_exceeded");
    assert_eq!(e.read(b"not a zip", &Lookups::new()).unwrap_err().code, "malformed");
}

#[test]
fn an_optional_zip_member_that_is_absent_reads_as_no_rows_and_any_other_failure_stays_an_error() {
    let contract = |optional: &str| {
        format!("read:\n  format: tsv\n  container: zip\n  member: \"B*.tsv\"\n{optional}  limits: {{ max_bytes: 100000, max_member_bytes: 1000 }}\n  tables:\n    rows:\n      each: record\n      columns:\n        a: {{ text: {{ path: a }} }}\n")
    };
    let without = zipped(&[("A.tsv", "a\nx\n")]);
    let required = configured(&contract(""), Steps::new()).unwrap();
    assert_eq!(required.read(&without, &Lookups::new()).unwrap_err().code, "zip_members");
    let optional = configured(&contract("  optional: true\n"), Steps::new()).unwrap();
    assert!(optional.read(&without, &Lookups::new()).unwrap().tables["rows"].is_empty());
    let present = zipped(&[("B.tsv", "a\ny\n")]);
    assert_eq!(optional.read(&present, &Lookups::new()).unwrap().tables["rows"][0]["a"], Val::Str("y".into()));
    let two = zipped(&[("B1.tsv", "a\nx\n"), ("B2.tsv", "a\ny\n")]);
    assert_eq!(optional.read(&two, &Lookups::new()).unwrap_err().code, "zip_members");
    assert_eq!(optional.read(b"not a zip", &Lookups::new()).unwrap_err().code, "malformed");
    let no_container = "read:\n  format: tsv\n  optional: true\n  tables:\n    rows:\n      each: record\n      columns:\n        a: { text: { path: a } }\n";
    assert!(configured(no_container, Steps::new()).is_err());
    assert!(configured(&contract("  optional: \"yes\"\n"), Steps::new()).is_err());
}

#[test]
fn limits_on_bytes_and_records_fail_closed() {
    let e = configured(
        "read:\n  format: jsonl\n  limits: { max_bytes: 30, max_records: 2 }\n  tables:\n    rows:\n      each: record\n      columns:\n        a: { text: { path: a } }\n",
        Steps::new(),
    )
    .unwrap();
    assert_eq!(e.read(b"{}\n{}\n{}\n", &Lookups::new()).unwrap_err().code, "limit_exceeded");
    assert_eq!(e.read(&[b' '; 31], &Lookups::new()).unwrap_err().code, "limit_exceeded");
}

#[test]
fn dates_counts_and_order_are_checked_per_record() {
    let e = configured(
        r#"read:
  format: json
  tables:
    links:
      each: records
      columns:
        start: { date: { path: Period.Start.$ } }
        end: { date: { path: Period.End.$ } }
      dq_checks:
        - { check: count, path: Period, equals: 1, on_fail: defer, reason: ambiguous_relationship_period }
        - { check: required, column: start, on_fail: defer, reason: invalid_relationship_interval }
        - { check: before, column: start, until: end, on_fail: defer, reason: invalid_relationship_interval }
"#,
        Steps::new(),
    )
    .unwrap();
    let reading = e
        .read(
            br#"{"records":[
              {"Period":{"Start":{"$":"2020-01-01T05:00:00+05:00"}}},
              {"Period":[{"Start":{"$":"2020-01-01T00:00:00Z"}},{"Start":{"$":"2021-01-01T00:00:00Z"}}]},
              {"Period":{"Start":{"$":"2021-01-01T00:00:00Z"},"End":{"$":"2020-01-01T00:00:00Z"}}}
            ]}"#,
            &Lookups::new(),
        )
        .unwrap();
    assert_eq!(reading.tables["links"][0]["start"], Val::Str("2020-01-01T00:00:00+00:00".into()));
    assert_eq!(reading.tables["links"][0]["end"], Val::Null);
    assert_eq!(
        reading.deferred.iter().map(|d| (d.ordinal, d.reason.as_str())).collect::<Vec<_>>(),
        [(2, "ambiguous_relationship_period"), (3, "invalid_relationship_interval")]
    );
    let bad = e.read(br#"{"records":[{"Period":{"Start":{"$":"2020-01-01"}}}]}"#, &Lookups::new());
    assert_eq!(bad.unwrap_err().code, "invalid_value");
}

#[test]
fn a_check_can_reject_the_whole_artifact() {
    let e = configured(
        "read:\n  format: jsonl\n  tables:\n    rows:\n      each: record\n      columns:\n        a: { text: { path: a } }\n      dq_checks:\n        - { check: required, column: a, on_fail: reject, reason: missing_a }\n",
        Steps::new(),
    )
    .unwrap();
    let error = e.read(b"{\"a\":\"x\"}\n{}\n", &Lookups::new()).unwrap_err();
    assert_eq!((error.code.as_str(), error.detail.contains("missing_a")), ("check_failed", true));
}

#[test]
fn a_table_lists_its_dq_checks_under_dq_checks_only() {
    let contract = |key: &str| {
        format!("read:\n  format: jsonl\n  tables:\n    rows:\n      each: record\n      columns:\n        a: {{ text: {{ path: a }} }}\n      {key}:\n        - {{ check: required, column: a, on_fail: reject, reason: missing_a }}\n")
    };
    let e = configured(&contract("dq_checks"), Steps::new()).unwrap();
    assert_eq!(e.read(b"{}\n", &Lookups::new()).unwrap_err().code, "check_failed");
    assert_eq!(configured(&contract("checks"), Steps::new()).err().unwrap().code, "contract");
}

#[test]
fn a_custom_step_runs_and_a_missing_one_fails_when_the_contract_loads() {
    let yaml = "read:\n  format: xml\n  root: RegistryData\n  tables:\n    rows:\n      each: Records.Record\n      columns:\n        registry_code: { custom: { step: lower@1, inputs: { value: { text: { path: Code.$ } } } } }\n";
    let error = configured(yaml, Steps::new()).err().unwrap();
    assert_eq!((error.code.as_str(), error.detail.as_str()), ("contract", "no value step lower@1"));
    let mut steps = Steps::new();
    steps.insert(
        "lower@1".into(),
        Box::new(|v: &Val| match v {
            Val::Str(text) => Ok(Val::Str(text.to_lowercase())),
            other => Ok(other.clone()),
        }),
    );
    let reading = configured(yaml, steps).unwrap().read(fixture().as_bytes(), &Lookups::new()).unwrap();
    assert_eq!(reading.tables["rows"][1]["registry_code"], Val::Str(CODE_2.to_lowercase()));
}

#[test]
fn an_unknown_primitive_or_check_fails_when_the_contract_loads() {
    // Grouping stays in code (Company preparation): it is no primitive.
    for yaml in [
        "read:\n  format: xml\n  tables:\n    g:\n      each: a\n      columns:\n        grouped: { group_by: { field: Code.$ } }\n",
        "read:\n  format: xml\n  tables:\n    g:\n      each: a\n      columns: {}\n      dq_checks:\n        - { check: matches, column: a, on_fail: defer, reason: x }\n",
        "read:\n  format: xml\n  tables:\n    g:\n      each: a\n      columns: {}\n      dq_checks:\n        - { check: required, column: a, on_fail: shrug, reason: x }\n",
        "read:\n  format: parquet\n  tables: {}\n",
    ] {
        assert_eq!(configured(yaml, Steps::new()).err().unwrap().code, "contract", "{yaml}");
    }
}

#[test]
fn a_path_selects_from_a_list_and_a_check_can_apply_only_when_a_value_holds() {
    // A source lists a relationship's periods by type; the gates read the one
    // RELATIONSHIP_PERIOD, and an INACTIVE link must state its end.
    let e = configured(
        r#"read:
  format: json
  tables:
    links:
      each: records
      columns:
        status: { text: { path: Status.$ } }
        start: { date: { path: "Periods.Period[PeriodType.$=RELATIONSHIP_PERIOD].Start.$" } }
        end: { date: { path: "Periods.Period[PeriodType.$=RELATIONSHIP_PERIOD].End.$" } }
      dq_checks:
        - { check: count, path: "Periods.Period[PeriodType.$=RELATIONSHIP_PERIOD]", equals: 1, on_fail: defer, reason: ambiguous_relationship_period }
        - { check: required, column: end, when: { column: status, equals: INACTIVE }, on_fail: defer, reason: invalid_relationship_status_interval }
"#,
        Steps::new(),
    )
    .unwrap();
    let period = |kind: &str, start: &str| format!(r#"{{"PeriodType":{{"$":"{kind}"}},"Start":{{"$":"{start}"}}}}"#);
    let accounting = period("ACCOUNTING_PERIOD", "2019-01-01T00:00:00Z");
    let relationship = period("RELATIONSHIP_PERIOD", "2020-01-01T00:00:00Z");
    let records = format!(
        r#"{{"records":[
          {{"Status":{{"$":"ACTIVE"}},"Periods":{{"Period":[{accounting},{relationship}]}}}},
          {{"Status":{{"$":"ACTIVE"}},"Periods":{{"Period":[{relationship},{relationship}]}}}},
          {{"Status":{{"$":"INACTIVE"}},"Periods":{{"Period":{relationship}}}}},
          {{"Status":{{"$":"ACTIVE"}},"Periods":{{"Period":{accounting}}}}}
        ]}}"#
    );
    let reading = e.read(records.as_bytes(), &Lookups::new()).unwrap();
    assert_eq!(reading.tables["links"][0]["start"], Val::Str("2020-01-01T00:00:00+00:00".into()));
    assert_eq!(
        reading.deferred.iter().map(|d| (d.ordinal, d.reason.as_str())).collect::<Vec<_>>(),
        [(2, "ambiguous_relationship_period"), (3, "invalid_relationship_status_interval"),
         (4, "ambiguous_relationship_period")]
    );
}

// Review findings (three-axis review, 2026-10-02).

#[test]
fn numbers_compare_as_the_text_a_rules_file_writes() {
    let e = configured(
        r#"read:
  format: jsonl
  tables:
    rows:
      each: record
      columns:
        v: { number: { path: v } }
        n: { text: { path: n } }
      dq_checks:
        - { check: in_set, column: v, values: [1, 2], on_fail: defer, reason: not_one_or_two }
        - { check: required, column: n, when: { column: v, equals: 1 }, on_fail: defer, reason: one_needs_n }
"#,
        Steps::new(),
    )
    .unwrap();
    let reading = e.read(b"{\"v\":1,\"n\":\"x\"}\n{\"v\":1}\n{\"v\":2}\n{\"v\":3}\n", &Lookups::new()).unwrap();
    assert_eq!(
        reading.deferred.iter().map(|d| (d.ordinal, d.reason.as_str())).collect::<Vec<_>>(),
        [(2, "one_needs_n"), (4, "not_one_or_two")]
    );
}

#[test]
fn a_broken_path_is_refused_when_the_contract_loads() {
    for path in ["b[@k].$", "x[k=v]y", "a..b", "a[=v]"] {
        let yaml = format!("read:\n  format: json\n  tables:\n    t:\n      each: r\n      columns:\n        c: {{ text: {{ path: \"{path}\" }} }}\n");
        assert_eq!(configured(&yaml, Steps::new()).err().unwrap().code, "contract", "{path}");
    }
}

#[test]
fn a_repeated_required_path_fails_closed() {
    let xml = fixture().replace(
        "<reg:ContentDate>2026-10-01T00:00:00Z</reg:ContentDate>",
        "<reg:ContentDate>2026-10-01T00:00:00Z</reg:ContentDate><reg:ContentDate>2026-10-01T00:00:00Z</reg:ContentDate>",
    );
    assert_eq!(rejected(&xml), "repeated_path");
}

#[test]
fn dates_read_as_python_writes_them() {
    let e = configured("read:\n  format: jsonl\n  tables:\n    t:\n      each: record\n      columns:\n        d: { date: { path: d } }\n", Steps::new()).unwrap();
    let rows = e.read(b"{\"d\":\"2024-01-02T03:04:05.5-05:00\"}\n{\"d\":\"2024-01-02T03:04:05Z\"}\n", &Lookups::new()).unwrap().tables["t"].clone();
    // datetime.fromisoformat(...).astimezone(UTC).isoformat()
    assert_eq!(rows[0]["d"], Val::Str("2024-01-02T08:04:05.500000+00:00".into()));
    assert_eq!(rows[1]["d"], Val::Str("2024-01-02T03:04:05+00:00".into()));
}

#[test]
fn a_zip_of_many_tables_reads_the_one_member_its_pattern_names() {
    let contract = "read:\n  format: csv\n  container: zip\n  member: \"Table_B_*.csv\"\n  limits: { max_bytes: 100000, max_member_bytes: 1000 }\n  tables:\n    rows:\n      each: record\n      columns:\n        a: { text: { path: a } }\n";
    let e = configured(contract, Steps::new()).unwrap();
    let many = zipped(&[("Table_A_2026.csv", "a\nx\n"), ("Table_B_2026.csv", "a\ny\n"), ("notes.txt", "")]);
    assert_eq!(e.read(&many, &Lookups::new()).unwrap().tables["rows"][0]["a"], Val::Str("y".into()));
    let none = zipped(&[("Table_A_2026.csv", "a\nx\n")]);
    assert_eq!(e.read(&none, &Lookups::new()).unwrap_err().code, "zip_members");
    let two = zipped(&[("Table_B_1.csv", "a\nx\n"), ("Table_B_2.csv", "a\ny\n")]);
    assert_eq!(e.read(&two, &Lookups::new()).unwrap_err().code, "zip_members");
    let without = contract.replace("  container: zip\n", "");
    assert!(configured(&without, Steps::new()).is_err()); // a member needs a ZIP container
}

#[test]
fn a_csv_declared_windows_1252_reads_its_letters_and_refuses_an_undefined_byte() {
    let contract = |encoding: &str| format!("read:\n  format: csv\n  encoding: {encoding}\n  tables:\n    rows:\n      each: record\n      columns:\n        name: {{ text: {{ path: name }} }}\n");
    let e = configured(&contract("windows-1252"), Steps::new()).unwrap();
    let rows = e.read(b"name\nSOCI\xC9T\xC9 G\xC9N\xC9RALE \x96 \x80\n", &Lookups::new()).unwrap();
    assert_eq!(rows.tables["rows"][0]["name"], Val::Str("SOCIÉTÉ GÉNÉRALE – €".into()));
    assert_eq!(e.read(b"name\nA\x81B\n", &Lookups::new()).unwrap_err().code, "encoding");
    let utf8 = configured(&contract("utf-8"), Steps::new()).unwrap();
    assert_eq!(utf8.read(b"name\nSOCI\xC9T\xC9\n", &Lookups::new()).unwrap_err().code, "malformed"); // never guessed
    assert!(configured(&contract("latin-9"), Steps::new()).is_err());
    let either = configured(&contract("[utf-8, windows-1252]"), Steps::new()).unwrap();
    assert_eq!(either.read(b"name\nSOCI\xC9T\xC9\n", &Lookups::new()).unwrap().tables["rows"][0]["name"], Val::Str("SOCIÉTÉ".into()));
    assert_eq!(either.read("name\nSOCIÉTÉ\n".as_bytes(), &Lookups::new()).unwrap().tables["rows"][0]["name"], Val::Str("SOCIÉTÉ".into()));
    assert!(configured(&contract("[windows-1252, utf-8]"), Steps::new()).is_err()); // UTF-8 is tried first or not at all
    assert!(configured(&contract("[utf-8, utf-8]"), Steps::new()).is_err());
    let json = "read:\n  format: jsonl\n  encoding: windows-1252\n  tables:\n    rows:\n      each: record\n      columns:\n        a: { text: { path: a } }\n";
    assert!(configured(json, Steps::new()).is_err()); // declared for CSV only
}

#[test]
fn a_chosen_member_keeps_its_bound_and_any_format_can_be_chosen() {
    let contract = |max: usize| format!("read:\n  format: jsonl\n  container: zip\n  member: \"b*.jsonl\"\n  limits: {{ max_bytes: 100000, max_member_bytes: {max} }}\n  tables:\n    rows:\n      each: record\n      columns:\n        a: {{ text: {{ path: a }} }}\n");
    let archive = zipped(&[("a.jsonl", "{\"a\":\"x\"}\n"), ("b.jsonl", "{\"a\":\"y\"}\n")]);
    let e = configured(&contract(1000), Steps::new()).unwrap();
    assert_eq!(e.read(&archive, &Lookups::new()).unwrap().tables["rows"][0]["a"], Val::Str("y".into()));
    let small = configured(&contract(4), Steps::new()).unwrap();
    assert_eq!(small.read(&archive, &Lookups::new()).unwrap_err().code, "limit_exceeded");
}

#[test]
fn every_byte_windows_1252_leaves_undefined_refuses_and_a_bad_declaration_never_loads() {
    let contract = |encoding: &str| format!("read:\n  format: csv\n  encoding: {encoding}\n  tables:\n    rows:\n      each: record\n      columns:\n        name: {{ text: {{ path: name }} }}\n");
    for list in ["windows-1252", "[utf-8, windows-1252]"] {
        let e = configured(&contract(list), Steps::new()).unwrap();
        for byte in [0x81u8, 0x8D, 0x8F, 0x90, 0x9D] {
            let body = [b"name\nA".as_slice(), &[byte], b"\n"].concat();
            assert_eq!(e.read(&body, &Lookups::new()).unwrap_err().code, "encoding", "{list} 0x{byte:02X}");
        }
    }
    for bad in ["[]", "[utf-8, 5]", "{ a: 1 }", "[utf-8, windows-1252, utf-8]"] {
        assert!(configured(&contract(bad), Steps::new()).is_err(), "{bad}");
    }
}
