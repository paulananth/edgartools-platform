//! Strict-to-loose one-to-one pairing of two record sets, pass by pass.
//!
//! Each pass compares the name and a list of address parts; it takes only the records no earlier pass paired, and
//! pairs a left record with a right one only when the left agrees with exactly one right record and that record with
//! exactly one left record. What an address is, what each part compares and how, and which flags a pair carries are
//! the vocabulary the rules declare (`rules/mastering/engine-v1.<ark>.yaml`, `pair_passes`); no source is named here.

use std::collections::{BTreeMap, BTreeSet, HashMap};

use indexmap::IndexMap;
use serde::Deserialize;
use serde_json::{json, Map, Value};

use crate::matching_values::{places_agree, places_conflict, postal_codes_agree};

#[derive(Deserialize)]
struct Address {
    /// The fields whose lines are the address's street lines, in order; the first line is the key's street.
    lines: Vec<String>,
    postcode: String,
    /// How many characters of the postcode the address key keeps.
    postcode_key_length: u64,
    country: String,
}

#[derive(Deserialize)]
#[serde(rename_all = "snake_case")]
enum Comparison {
    /// The two addresses share a street line.
    Overlap,
    /// The field is filled on the left and the same on both sides.
    Equal,
    /// The postcodes agree in the two addresses' countries.
    Postal,
    /// The two places agree (a code, or a country and a code within it).
    Place,
}

#[derive(Deserialize)]
struct Part {
    compare: Comparison,
    #[serde(default)]
    field: Option<String>,
}

#[derive(Deserialize)]
#[serde(rename_all = "snake_case")]
enum FlagTest {
    /// The two records' places conflict, judged against the left record's country.
    PlaceConflict,
    /// Another left record holds the name, or more than one eligible right record does.
    HeldByAnother,
}

#[derive(Deserialize)]
struct Flag {
    test: FlagTest,
    #[serde(default)]
    field: Option<String>,
}

#[derive(Deserialize)]
struct Vocabulary {
    address: Address,
    /// The address fields an address more than `over_shared` records use keeps.
    over_shared_keeps: Vec<String>,
    parts: IndexMap<String, Part>,
    flags: IndexMap<String, Flag>,
}

#[derive(Deserialize)]
struct Pass {
    pass: String,
    /// None: the name alone; empty: the country alone; a part given as a list agrees when any one of them does.
    compare: Option<Vec<Value>>,
}

/// A left record: its id, its name key, the address it matches on, its own values a part falls back to (a
/// jurisdiction) and the country a place conflict is judged against.
#[derive(Deserialize)]
struct Left {
    id: String,
    key: String,
    #[serde(default)]
    address: Map<String, Value>,
    #[serde(default)]
    values: Map<String, Value>,
    #[serde(default)]
    country: Option<String>,
}

/// A right record: its id, the name keys it holds, its address and values, whether it may pair, and what the answer
/// carries of it.
#[derive(Deserialize)]
struct Right {
    id: String,
    keys: Vec<String>,
    #[serde(default)]
    address: Map<String, Value>,
    #[serde(default)]
    values: Map<String, Value>,
    eligible: bool,
    last_update: String,
    legal: String,
}

#[derive(Deserialize)]
struct Command {
    vocabulary: Vocabulary,
    passes: Vec<Pass>,
    over_shared: u64,
    /// The name the paired right id is written under.
    answer: String,
    lefts: Vec<Left>,
    rights: Vec<Right>,
    /// The right publication's addresses, counted by key; the left records' own addresses are added here.
    #[serde(default)]
    address_counts: Vec<(Value, u64)>,
}

/// A value as text: none, an empty text, false, zero, a mapping or a list is none.
fn text(value: Option<&Value>) -> Option<String> {
    match value? {
        Value::String(s) if !s.is_empty() => Some(s.clone()),
        Value::Number(n) if n.as_f64() != Some(0.0) => Some(n.to_string()),
        Value::Bool(true) => Some("True".into()),
        _ => None,
    }
}

struct Place<'a> {
    address: &'a Map<String, Value>,
    lines: BTreeSet<String>,
    key: Option<Value>,
}

fn place<'a>(address: &'a Map<String, Value>, vocabulary: &Vocabulary) -> Place<'a> {
    let lines: Vec<String> = vocabulary.address.lines.iter()
        .flat_map(|field| text(address.get(field)).unwrap_or_default().split('\n').map(String::from).collect::<Vec<_>>())
        .filter(|line| !line.is_empty())
        .collect();
    let key = lines.first().map(|first| {
        let postcode: String = text(address.get(&vocabulary.address.postcode)).unwrap_or_default()
            .chars().take(vocabulary.address.postcode_key_length as usize).collect();
        json!([first, postcode, text(address.get(&vocabulary.address.country)).unwrap_or_default()])
    });
    Place { address, lines: lines.into_iter().collect(), key }
}

/// What a comparison reads: the address's field, else the record's own field of that name.
fn read(place: &Place, record: &Map<String, Value>, field: &str) -> Option<String> {
    text(place.address.get(field)).or_else(|| text(record.get(field)))
}

struct Side<'a> {
    place: Place<'a>,
    record: &'a Map<String, Value>,
    over_shared: bool,
}

impl Side<'_> {
    fn value(&self, field: &str, vocabulary: &Vocabulary) -> Option<String> {
        if self.over_shared && !vocabulary.over_shared_keeps.iter().any(|kept| kept == field) {
            return text(self.record.get(field));
        }
        read(&self.place, self.record, field)
    }

    fn lines(&self) -> Option<&BTreeSet<String>> {
        (!self.over_shared).then_some(&self.place.lines)
    }
}

fn part_agrees(name: &str, left: &Side, right: &Side, vocabulary: &Vocabulary) -> Result<bool, String> {
    let part = vocabulary.parts.get(name).ok_or(format!("A pass compares an unknown address part: {name}"))?;
    let field = || part.field.as_deref().ok_or(format!("Address part {name} names no field"));
    let country = &vocabulary.address.country;
    Ok(match part.compare {
        Comparison::Overlap => match (left.lines(), right.lines()) {
            (Some(l), Some(r)) => !l.is_disjoint(r),
            _ => false,
        },
        Comparison::Equal => {
            let f = field()?;
            left.value(f, vocabulary).is_some_and(|l| Some(l) == right.value(f, vocabulary))
        }
        Comparison::Postal => {
            let f = field()?;
            postal_codes_agree(
                &left.value(f, vocabulary).unwrap_or_default(), left.value(country, vocabulary).as_deref(),
                &right.value(f, vocabulary).unwrap_or_default(), right.value(country, vocabulary).as_deref(),
            )
        }
        Comparison::Place => {
            let f = field()?;
            places_agree(left.value(f, vocabulary).as_deref(), right.value(f, vocabulary).as_deref())
        }
    })
}

fn agrees(left: &Side, right: &Side, compare: &Option<Vec<Value>>, vocabulary: &Vocabulary) -> Result<bool, String> {
    let Some(compare) = compare else { return Ok(true) };
    let country = &vocabulary.address.country;
    let left_country = left.value(country, vocabulary);
    if left_country.is_none() || left_country != right.value(country, vocabulary) {
        return Ok(false);
    }
    for part in compare {
        let any: Vec<&str> = match part {
            Value::String(one) => vec![one.as_str()],
            Value::Array(list) => list.iter().filter_map(Value::as_str).collect(),
            _ => return Err("A pass part is a name or a list of names".into()),
        };
        let mut agreed = false;
        for one in any {
            if part_agrees(one, left, right, vocabulary)? {
                agreed = true;
                break;
            }
        }
        if !agreed {
            return Ok(false);
        }
    }
    Ok(true)
}

/// Each record's side, by id: its place, its values, and whether its address is over-shared.
fn sides<'a>(places: Vec<(&'a str, Place<'a>, &'a Map<String, Value>)>, shared: &dyn Fn(&Place) -> bool)
    -> BTreeMap<&'a str, Side<'a>> {
    places.into_iter().map(|(id, p, record)| (id, Side { over_shared: shared(&p), place: p, record })).collect()
}

pub fn pair_passes(raw: &str) -> Result<String, String> {
    let command: Command = serde_json::from_str(raw).map_err(|e| format!("Invalid pair passes: {e}"))?;
    let vocabulary = &command.vocabulary;
    // One record per id, the last given (as a map keyed by id keeps it).
    let lefts: BTreeMap<&str, &Left> = command.lefts.iter().map(|l| (l.id.as_str(), l)).collect();
    let rights: BTreeMap<&str, &Right> = command.rights.iter().map(|r| (r.id.as_str(), r)).collect();
    let left_places: Vec<(&str, Place, &Map<String, Value>)> =
        lefts.iter().map(|(id, l)| (*id, place(&l.address, vocabulary), &l.values)).collect();
    let right_places: Vec<(&str, Place, &Map<String, Value>)> =
        rights.iter().map(|(id, r)| (*id, place(&r.address, vocabulary), &r.values)).collect();
    let mut counts: HashMap<String, u64> = HashMap::new();
    for (key, n) in &command.address_counts {
        *counts.entry(key.to_string()).or_default() += n;
    }
    // Every left record given counts its address, one given twice counts twice.
    for l in &command.lefts {
        if let Some(key) = place(&l.address, vocabulary).key {
            *counts.entry(key.to_string()).or_default() += 1;
        }
    }
    let shared = |p: &Place| p.key.as_ref().is_some_and(|k| counts.get(&k.to_string()).copied().unwrap_or(0) > command.over_shared);
    let left_sides = sides(left_places, &shared);
    let right_sides = sides(right_places, &shared);
    let mut by_key: HashMap<&str, usize> = HashMap::new();
    for l in lefts.values() {
        *by_key.entry(l.key.as_str()).or_default() += 1;
    }
    let mut holders: HashMap<&str, BTreeSet<&str>> = HashMap::new();
    for r in rights.values() {
        for key in &r.keys {
            holders.entry(key.as_str()).or_default().insert(r.id.as_str());
        }
    }
    let mut found: BTreeMap<&str, Value> = BTreeMap::new();
    let mut taken: BTreeSet<&str> = BTreeSet::new();
    for step in &command.passes {
        let mut proposals: BTreeMap<&str, BTreeSet<&str>> = BTreeMap::new();
        let mut claims: HashMap<&str, BTreeSet<&str>> = HashMap::new();
        for (left_id, l) in &lefts {
            if found.contains_key(left_id) || l.key.is_empty() {
                continue;
            }
            for right_id in holders.get(l.key.as_str()).into_iter().flatten() {
                if taken.contains(right_id) || !rights[right_id].eligible {
                    continue;
                }
                if agrees(&left_sides[left_id], &right_sides[right_id], &step.compare, vocabulary)? {
                    proposals.entry(left_id).or_default().insert(right_id);
                    claims.entry(right_id).or_default().insert(left_id);
                }
            }
        }
        for (left_id, right_ids) in proposals {
            let mut only = right_ids.iter();
            let (Some(&right_id), None) = (only.next(), only.next()) else { continue };
            if claims[right_id].len() != 1 {
                continue;
            }
            let (l, r) = (lefts[left_id], rights[right_id]);
            let mut flags = Vec::new();
            for (name, flag) in &vocabulary.flags {
                let raised = match flag.test {
                    FlagTest::PlaceConflict => {
                        let field = flag.field.as_deref().ok_or(format!("Flag {name} names no field"))?;
                        places_conflict(text(l.values.get(field)).as_deref(), text(r.values.get(field)).as_deref(),
                                        l.country.as_deref())
                    }
                    FlagTest::HeldByAnother => {
                        by_key[l.key.as_str()] > 1
                            || holders[l.key.as_str()].iter().filter(|h| rights[*h].eligible).count() > 1
                    }
                };
                if raised {
                    flags.push(name.clone());
                }
            }
            let mut answer = Map::new();
            answer.insert(command.answer.clone(), json!(r.id));
            answer.insert("last_update".into(), json!(r.last_update));
            answer.insert("pass".into(), json!(step.pass));
            answer.insert("flags".into(), json!(flags));
            answer.insert("key".into(), json!(l.key));
            answer.insert("via".into(), json!(if r.legal == l.key { "legal name" } else { "other name" }));
            found.insert(left_id, Value::Object(answer));
            taken.insert(right_id);
        }
    }
    serde_json::to_string(&found).map_err(|e| e.to_string())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn vocabulary() -> Value {
        json!({
            "address": {"lines": ["street", "street2"], "postcode": "postcode", "postcode_key_length": 5,
                        "country": "country"},
            "over_shared_keeps": ["country"],
            "parts": {"street": {"compare": "overlap"}, "city": {"compare": "equal", "field": "city"},
                      "postcode": {"compare": "postal", "field": "postcode"},
                      "jurisdiction": {"compare": "place", "field": "jurisdiction"}},
            "flags": {"place conflicts": {"test": "place_conflict", "field": "jurisdiction"},
                      "held by another": {"test": "held_by_another"}},
        })
    }

    const HOME: &str = r#"{"street": "1 MAIN ST", "city": "AUSTIN", "postcode": "78701", "country": "US"}"#;

    fn address(change: Value) -> Value {
        let mut a: Map<String, Value> = serde_json::from_str(HOME).unwrap();
        for (k, v) in change.as_object().unwrap() {
            a.insert(k.clone(), v.clone());
        }
        Value::Object(a)
    }

    fn left(id: &str, key: &str, a: Value, jurisdiction: &str) -> Value {
        json!({"id": id, "key": key, "address": a, "values": {"jurisdiction": jurisdiction}, "country": "US"})
    }

    fn right(id: &str, keys: &[&str], a: Value, jurisdiction: &str, eligible: bool) -> Value {
        json!({"id": id, "keys": keys, "address": a, "values": {"jurisdiction": jurisdiction}, "eligible": eligible,
               "last_update": "2026-09-01", "legal": keys[0]})
    }

    fn run(lefts: Value, rights: Value, counts: Value) -> Value {
        let passes = json!([
            {"pass": "full address", "compare": ["street", "city", "postcode"]},
            {"pass": "postcode", "compare": ["postcode"]},
            {"pass": "country", "compare": []},
            {"pass": "name alone", "compare": null},
        ]);
        let command = json!({"vocabulary": vocabulary(), "passes": passes, "over_shared": 25, "answer": "ref",
                             "lefts": lefts, "rights": rights, "address_counts": counts});
        serde_json::from_str(&pair_passes(&command.to_string()).unwrap()).unwrap()
    }

    #[test]
    fn the_strictest_agreeing_pass_pairs_and_a_later_pass_takes_what_it_left() {
        let far = address(json!({"street": "9 ELM ST", "city": "DALLAS"}));
        let found = run(
            json!([left("1", "ACME", address(json!({})), "US-DE"), left("2", "BETA", address(json!({})), "US-DE")]),
            json!([right("R1", &["ACME"], address(json!({})), "US-DE", true), right("R2", &["BETA"], far, "US-DE", true)]),
            json!([]),
        );
        assert_eq!(found["1"], json!({"ref": "R1", "last_update": "2026-09-01", "pass": "full address", "flags": [],
                                      "key": "ACME", "via": "legal name"}));
        assert_eq!(found["2"]["pass"], "postcode");
    }

    #[test]
    fn two_left_records_agreeing_with_one_right_record_pair_neither() {
        let a = address(json!({}));
        let found = run(json!([left("1", "ACME", a.clone(), "US-DE"), left("2", "ACME", a.clone(), "US-DE")]),
                        json!([right("R1", &["ACME"], a, "US-DE", true)]), json!([]));
        assert_eq!(found, json!({}));
    }

    #[test]
    fn an_over_shared_address_is_compared_by_its_country_only() {
        let a = address(json!({}));
        let found = run(json!([left("1", "ACME", a.clone(), "US-DE")]), json!([right("R1", &["ACME"], a, "US-DE", true)]),
                        json!([[["1 MAIN ST", "78701", "US"], 25]]));
        assert_eq!(found["1"]["pass"], "country");
    }

    #[test]
    fn a_conflicting_place_and_a_name_held_by_another_are_flagged() {
        let a = address(json!({}));
        let elsewhere = address(json!({"street": "5 OAK AVE", "city": "RENO", "postcode": "89501"}));
        let found = run(
            json!([left("1", "ACME", a.clone(), "US-IL"), left("2", "ACME", elsewhere.clone(), "US-DE")]),
            json!([right("R1", &["ACME"], a, "US-DE", true), right("R2", &["ACME", "ACME HOLDINGS"], elsewhere, "US-DE", true)]),
            json!([]),
        );
        assert_eq!(found["1"]["flags"], json!(["place conflicts", "held by another"]));
        assert_eq!(found["2"]["flags"], json!(["held by another"]));
        assert_eq!(found["2"]["ref"], "R2");
    }

    #[test]
    fn an_ineligible_right_record_never_pairs() {
        let a = address(json!({}));
        let found = run(json!([left("1", "ACME", a.clone(), "US-DE")]), json!([right("R1", &["ACME"], a, "US-DE", false)]),
                        json!([]));
        assert_eq!(found, json!({}));
    }

    #[test]
    fn a_declared_part_is_compared_with_no_new_code() {
        // A part declared beside the others: the region, compared as equal text.
        let mut v = vocabulary();
        v["parts"]["region"] = json!({"compare": "equal", "field": "region"});
        let a = address(json!({"region": "TX"}));
        let command = json!({"vocabulary": v, "passes": [{"pass": "region", "compare": ["region"]}], "over_shared": 25,
                             "answer": "ref", "lefts": [left("1", "ACME", a.clone(), "US-DE")],
                             "rights": [right("R1", &["ACME"], address(json!({"region": "OK"})), "US-DE", true)]});
        assert_eq!(pair_passes(&command.to_string()).unwrap(), "{}");
        let mut command = command;
        command["rights"][0]["address"] = a;
        let found: Value = serde_json::from_str(&pair_passes(&command.to_string()).unwrap()).unwrap();
        assert_eq!(found["1"]["pass"], "region");
    }

    #[test]
    fn an_unknown_part_is_refused() {
        let a = address(json!({}));
        let command = json!({"vocabulary": vocabulary(), "passes": [{"pass": "x", "compare": ["moon"]}], "over_shared": 25,
                             "answer": "ref", "lefts": [left("1", "ACME", a.clone(), "US-DE")],
                             "rights": [right("R1", &["ACME"], a, "US-DE", true)]});
        assert!(pair_passes(&command.to_string()).unwrap_err().contains("unknown address part: moon"));
    }
}
