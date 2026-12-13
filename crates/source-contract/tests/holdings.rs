use std::path::PathBuf;

use source_contract::{Engine, Lookups, Steps, Val};

fn engine() -> Engine {
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("contracts/holdings/contract.yaml");
    Engine::load(&path, Steps::new()).unwrap()
}

fn fixture() -> String {
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("contracts/holdings/fixtures/one-row.xml");
    String::from_utf8(std::fs::read(path).unwrap()).unwrap()
}

#[test]
fn one_holding_row_matches_the_contract_case() {
    let tables = engine().read(fixture().as_bytes(), &Lookups::new()).unwrap().tables;
    let rows = &tables["holding"];
    assert_eq!(rows.len(), 1);
    let row = &rows[0];
    assert_eq!(row["holding_index"], Val::Int(1));
    assert_eq!(row["security_code"], Val::Str("000000AA0".into()));
    assert_eq!(row["issuer_name"], Val::Str("EXAMPLE CORP".into()));
    assert_eq!(row["security_title"], Val::Str("COM".into()));
    assert_eq!(row["quantity"], Val::Float(1200.0));
    assert_eq!(row["quantity_type"], Val::Str("SH".into()));
    assert_eq!(row["market_value"], Val::Float(34_500.0));
    assert_eq!(row["discretion"], Val::Str("SOLE".into()));
    assert_eq!(row["votes_sole"], Val::Float(700.0));
    assert_eq!(row["votes_none"], Val::Float(0.0));
    assert_eq!(row["option_kind"], Val::Null);
}

#[test]
fn a_different_root_is_rejected() {
    let bytes = br#"<otherReport><holding><securityCode>1</securityCode></holding></otherReport>"#;
    assert_eq!(engine().read(bytes, &Lookups::new()).unwrap_err().code, "wrong_root");
}

#[test]
fn the_literal_title_none_is_null() {
    let bytes = br#"<?xml version="1.0"?>
        <holdingsReport xmlns="urn:example:holdings">
          <holding>
            <issuerName>ACME</issuerName>
            <securityTitle>None</securityTitle>
            <securityCode>111111111</securityCode>
            <value>10</value>
            <amount><quantity>2</quantity><quantityType>SH</quantityType></amount>
          </holding>
        </holdingsReport>"#;
    let tables = engine().read(bytes, &Lookups::new()).unwrap().tables;
    assert_eq!(tables["holding"][0]["security_title"], Val::Null);
}

#[test]
fn text_null_if_is_configured_and_runs_without_custom_steps() {
    let xml = fixture()
        .replace("000000AA0", " None ")
        .replace("EXAMPLE CORP", " NaN ")
        .replace("<ns1:securityTitle>COM</ns1:securityTitle>", "<ns1:securityTitle>   </ns1:securityTitle>");
    let tables = engine().read(xml.as_bytes(), &Lookups::new()).unwrap().tables;
    let row = &tables["holding"][0];
    assert_eq!(row["security_code"], Val::Null);
    assert_eq!(row["issuer_name"], Val::Null);
    assert_eq!(row["security_title"], Val::Null);
}

#[test]
fn text_null_if_rejects_a_non_list_configuration() {
    let contract = include_str!("../contracts/holdings/contract.yaml");
    let malformed = contract.replace("null_if: [\"\", \"none\", \"nan\"]", "null_if: none");
    let error = Engine::from_yaml(&malformed, Steps::new()).err().unwrap();
    assert_eq!(error.detail, "text null_if must be a list");
}
