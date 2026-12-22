//! The part of the merge policy that acts on one source's files.
//!
//! The Change Journal skips a file already processed under the same processing identity. That identity must change
//! when something that decides how the source's records are read or merged changes, and not when anything else does:
//! a new rule of another source, or a section the source never reads, processes none of its files again (operator,
//! 2026-12-13: "unless the rule again is included in other fingerprints that is also a bad design"). The slice holds,
//! per identity kind that has a rule of the source:
//! - the kind's own settings (its normalizers, the shared lists its rules take, and its field defaults, whose ranking
//!   of sources stops at the source: one ranked below it never wins over its values), and
//! - the source's rules, with their activations, and
//! - the identifier contracts those rules search or that name the source as an issuer, each naming no other issuer.
//!
//! No other section of the policy is in it, nor the kind's version, which is a label. A reference pin joins the
//! identity as a shared input where what the target reads names it (`changed_files.read_inputs`).
use serde_json::{Map, Value};
use std::collections::BTreeSet;

fn namespaces_of(rule: &Value) -> BTreeSet<String> {
    rule.get("when")
        .and_then(Value::as_array)
        .into_iter()
        .flatten()
        .filter_map(|test| test.get("args")?.get("namespace")?.as_str())
        .map(str::to_owned)
        .collect()
}

fn names_source(contract: &Value, source: &str) -> bool {
    contract
        .get("sources")
        .and_then(Value::as_array)
        .is_some_and(|sources| sources.iter().any(|s| s.as_str() == Some(source)))
}

/// The field defaults with their ranking of sources cut after `source`; whole when it does not rank the source.
fn ranked_to(defaults: &Value, source: &str) -> Value {
    let mut out = defaults.clone();
    if let Some(sources) = out.get_mut("sources").and_then(Value::as_array_mut) {
        if let Some(rank) = sources.iter().position(|s| s.as_str() == Some(source)) {
            sources.truncate(rank + 1);
        }
    }
    out
}

/// The identifier contract with, of its issuers, only `source`.
fn issued_by(contract: &Value, source: &str) -> Value {
    let mut out = contract.clone();
    if let Some(sources) = out.get_mut("sources").and_then(Value::as_array_mut) {
        sources.retain(|s| s.as_str() == Some(source));
    }
    out
}

/// The slice of `policy` for the files of dataset `source` (a Dataset Contract code such as `openfigi.security.v4`).
pub fn source_policy_slice(policy: &Value, source: &str) -> Value {
    let mut out = Map::new();
    let Some(body) = policy.as_object() else {
        return Value::Object(out);
    };
    let mut kinds = Map::new();
    let mut selected = BTreeSet::new();
    for (kind, block) in body
        .get("kinds")
        .and_then(Value::as_object)
        .into_iter()
        .flatten()
    {
        let rules: Vec<Value> = block
            .get("rules")
            .and_then(Value::as_array)
            .into_iter()
            .flatten()
            .filter(|rule| rule.get("source").and_then(Value::as_str) == Some(source))
            .cloned()
            .collect();
        if rules.is_empty() {
            continue;
        }
        let searched: BTreeSet<String> = rules.iter().flat_map(namespaces_of).collect();
        let mut part = Map::new();
        for (key, value) in block.as_object().into_iter().flatten() {
            match key.as_str() {
                "rules" | "identifiers" | "version" => {}
                "defaults" => {
                    part.insert(key.clone(), ranked_to(value, source));
                }
                _ => {
                    part.insert(key.clone(), value.clone());
                }
            }
        }
        let contracts: Map<String, Value> = block
            .get("identifiers")
            .and_then(Value::as_object)
            .into_iter()
            .flatten()
            .filter(|(namespace, contract)| {
                searched.contains(*namespace) || names_source(contract, source)
            })
            .map(|(namespace, contract)| (namespace.clone(), issued_by(contract, source)))
            .collect();
        part.insert("identifiers".into(), Value::Object(contracts));
        for rule in &rules {
            if let Some(id) = rule.get("rule_id").and_then(Value::as_str) {
                selected.insert((kind.clone(), id.to_owned()));
            }
        }
        part.insert("rules".into(), Value::Array(rules));
        kinds.insert(kind.clone(), Value::Object(part));
    }
    out.insert("kinds".into(), Value::Object(kinds));
    let active: Vec<Value> = body
        .get("automatic_rules")
        .and_then(Value::as_array)
        .into_iter()
        .flatten()
        .filter(|entry| {
            let kind = entry
                .get("kind")
                .and_then(Value::as_str)
                .unwrap_or_default();
            let id = entry
                .get("rule_id")
                .and_then(Value::as_str)
                .unwrap_or_default();
            selected.contains(&(kind.to_owned(), id.to_owned()))
        })
        .cloned()
        .collect();
    out.insert("automatic_rules".into(), Value::Array(active));
    Value::Object(out)
}

/// The digest of that slice, for the processing identity.
pub fn source_policy_digest(policy: &str, source: &str) -> Result<String, String> {
    crate::digest_json(&source_policy_slice_text(policy, source)?)
}

/// That slice as JSON text, for what it names (a reference pin, an identifier type).
pub fn source_policy_slice_text(policy: &str, source: &str) -> Result<String, String> {
    let policy: Value = serde_json::from_str(policy).map_err(|_| "Invalid policy".to_string())?;
    Ok(source_policy_slice(&policy, source).to_string())
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn policy() -> Value {
        json!({
            "version": "a-name",
            "required_consumers": ["journal"],
            "bars": {"classification": 0.95},
            "lists": {"legal_forms": ["inc"]},
            "reference_pins": {"place-codes": {"code_set": "place-codes", "version": "1", "sha256": "a"}},
            "relationships": {"pin": "link-types"},
            "kinds": {
                "security": {
                    "version": "security-v1",
                    "defaults": {"sources": ["alpha", "beta"]},
                    "rules": [
                        {"rule_id": "alpha-code", "version": "1", "source": "alpha", "when": [{"args": {"namespace": "code"}}]},
                        {"rule_id": "beta-code", "version": "1", "source": "beta", "when": [{"args": {"namespace": "code"}}]},
                        {"rule_id": "beta-listing", "version": "1", "source": "beta", "when": [{"args": {"namespace": "listing"}}]}
                    ],
                    "identifiers": {
                        "code": {"sources": ["alpha", "beta"], "claim": {"forward": 1}},
                        "listing": {"sources": ["beta"], "claim": {"forward": 1}},
                        "symbol": {"sources": ["alpha"]}
                    }
                },
                "company": {"rules": [{"rule_id": "registry-id", "version": "1", "source": "gamma"}], "identifiers": {}}
            },
            "automatic_rules": [
                {"kind": "security", "rule_id": "alpha-code", "rule_version": "1"},
                {"kind": "security", "rule_id": "beta-code", "rule_version": "1"},
                {"kind": "company", "rule_id": "registry-id", "rule_version": "1"}
            ]
        })
    }

    fn digest(policy: &Value, source: &str) -> String {
        source_policy_digest(&policy.to_string(), source).unwrap()
    }

    #[test]
    fn the_slice_holds_only_the_sources_rules_activations_and_contracts() {
        let slice = source_policy_slice(&policy(), "alpha");
        assert_eq!(slice.as_object().unwrap().keys().collect::<Vec<_>>(), ["automatic_rules", "kinds"]);
        let kinds = slice["kinds"].as_object().unwrap();
        assert_eq!(kinds.keys().collect::<Vec<_>>(), ["security"]); // no rule of alpha in company
        let security = &kinds["security"];
        let rules: Vec<_> = security["rules"]
            .as_array()
            .unwrap()
            .iter()
            .map(|r| r["rule_id"].as_str().unwrap())
            .collect();
        assert_eq!(rules, ["alpha-code"]);
        let contracts: Vec<_> = security["identifiers"]
            .as_object()
            .unwrap()
            .keys()
            .collect();
        assert_eq!(contracts, ["code", "symbol"]); // code is searched, symbol names alpha as an issuer, listing is neither
        assert_eq!(slice["automatic_rules"].as_array().unwrap().len(), 1);
    }

    #[test]
    fn a_change_to_another_sources_rule_does_not_change_the_identity() {
        let before = digest(&policy(), "alpha");
        let mut changed = policy();
        changed["kinds"]["security"]["rules"][1]["version"] = json!("2"); // beta-code
        changed["kinds"]["security"]["identifiers"]["listing"]["claim"]["forward"] = json!(2);
        changed["kinds"]["company"]["rules"][0]["version"] = json!("2");
        assert_eq!(digest(&changed, "alpha"), before);
        assert_ne!(digest(&changed, "beta"), digest(&policy(), "beta")); // but beta's own identity moves
    }

    #[test]
    fn a_change_to_the_sources_own_rule_contract_or_defaults_changes_it() {
        let before = digest(&policy(), "alpha");
        let mut own = policy();
        own["kinds"]["security"]["rules"][0]["version"] = json!("2");
        assert_ne!(digest(&own, "alpha"), before);
        let mut contract = policy();
        contract["kinds"]["security"]["identifiers"]["code"]["claim"]["forward"] = json!(2);
        assert_ne!(digest(&contract, "alpha"), before); // a contract it searches
        let mut defaults = policy();
        defaults["kinds"]["security"]["defaults"]["sources"] = json!(["beta", "alpha"]);
        assert_ne!(digest(&defaults, "alpha"), before); // the kind's field defaults
    }

    #[test]
    fn a_new_source_ranked_below_moves_no_source_above_it_and_neither_does_the_kinds_version() {
        let mut changed = policy();
        let security = &mut changed["kinds"]["security"];
        security["version"] = json!("security-v2");
        security["defaults"]["sources"] = json!(["alpha", "beta", "delta"]);
        security["identifiers"]["code"]["sources"] = json!(["alpha", "beta", "delta"]);
        for source in ["alpha", "beta", "gamma"] {
            assert_eq!(digest(&changed, source), digest(&policy(), source), "a new source moved {source}");
        }
    }

    #[test]
    fn a_source_that_stops_issuing_an_identifier_changes_its_identity() {
        let mut changed = policy();
        changed["kinds"]["security"]["identifiers"]["code"]["sources"] = json!(["beta"]);
        assert_ne!(digest(&changed, "alpha"), digest(&policy(), "alpha"));
        assert_eq!(digest(&changed, "beta"), digest(&policy(), "beta"));
    }

    #[test]
    fn a_section_outside_the_kinds_is_no_part_of_any_sources_identity() {
        // A shared list reaches a kind as its own copy, a reference pin as a shared input the source's rules name,
        // and the name, the consumers and the relationship types are read by no file's processing.
        for (section, value) in [
            ("version", json!("another-name")),
            ("required_consumers", json!(["journal", "export"])),
            ("bars", json!({"classification": 0.9})),
            ("lists", json!({"legal_forms": ["inc", "llc"]})),
            ("reference_pins", json!({"place-codes": {"code_set": "place-codes", "version": "2", "sha256": "b"}})),
            ("relationships", json!({"pin": "other-types"})),
        ] {
            let mut changed = policy();
            changed[section] = value;
            for source in ["alpha", "beta", "gamma"] {
                assert_eq!(digest(&changed, source), digest(&policy(), source), "{section} moved {source}");
            }
        }
    }

    #[test]
    fn a_source_with_no_rule_gets_an_empty_slice() {
        let slice = source_policy_slice(&policy(), "nobody");
        assert!(slice["kinds"].as_object().unwrap().is_empty());
        assert!(slice["automatic_rules"].as_array().unwrap().is_empty());
        assert_eq!(digest(&policy(), "nobody"), digest(&policy(), "nobody2"));
    }

    #[test]
    fn a_policy_that_is_not_json_is_refused() {
        assert!(source_policy_digest("{", "alpha").is_err());
    }
}
