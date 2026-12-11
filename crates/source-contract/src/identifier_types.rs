//! Identifier types declared in `rules/identifiers/<name>.yaml`, checked and evaluated here for every caller.
//!
//! A declaration is one of two forms:
//! - a checked identifier: `parts` (each a length and the characters it may hold), its case, the values that stand
//!   for none, a check-digit family named as data-profiling names it, and an optional pad; the value is kept, or
//!   refused with the declaration's reason;
//! - an id made from words: `made_from` parts of the item, each read as words (NFKC, case fold, the runs of letters
//!   and digits) or as written (every space removed), and `hash`, the digest of the format name and the parts.
//!
//! No identifier is named in code: everything a type does is in its declaration.

use std::collections::HashMap;
use std::sync::{Arc, LazyLock, Mutex};

use regex::Regex;
use serde::Deserialize;
use serde_json::{json, Map, Value};
use sha2::{Digest, Sha256};
use unicode_general_category::{get_general_category, GeneralCategory as G};
use unicode_normalization::UnicodeNormalization;

use crate::casefold::CASEFOLD;

const KEYS: [&str; 14] = [
    "identifier", "version", "description", "parts", "case", "check_digit", "refuse_one_repeated_character",
    "stand_ins", "refuse_all_zeros", "pad", "refusal", "compared_as", "made_from", "hash",
];
const MADE_KEYS: [&str; 7] = ["identifier", "version", "description", "refusal", "made_from", "hash", "compared_as"];
const PART_KEYS: [&str; 4] = ["fields", "as", "joined_by", "when_empty"];

/// 0-9, then A-Z as 10-35; `*`, `@` and `#` as 36-38 (CUSIP's private placements).
fn char_value(ch: char) -> u64 {
    match ch {
        '0'..='9' => ch as u64 - '0' as u64,
        'A'..='Z' => ch as u64 - 'A' as u64 + 10,
        '*' => 36,
        '@' => 37,
        _ => 38,
    }
}

fn luhn_digits(digits: impl DoubleEndedIterator<Item = u64>) -> bool {
    let total: u64 = digits.rev().enumerate().map(|(i, d)| {
        let d = if i % 2 == 1 { d * 2 } else { d };
        if d > 9 { d - 9 } else { d }
    }).sum();
    total % 10 == 0
}

fn luhn(value: &str) -> bool {
    value.chars().all(|c| c.is_ascii_digit()) && luhn_digits(value.chars().map(char_value).collect::<Vec<_>>().into_iter())
}

fn luhn_letter_values(value: &str) -> bool {
    let total: u64 = value.chars().rev().enumerate().map(|(i, c)| {
        let d = char_value(c) * if i % 2 == 1 { 2 } else { 1 };
        d / 10 + d % 10
    }).sum();
    total % 10 == 0
}

fn luhn_letter_values_from_left(value: &str) -> bool {
    let chars: Vec<char> = value.chars().collect();
    let Some(last) = chars.last().filter(|c| c.is_ascii_digit()) else { return false };
    let total: u64 = chars[..chars.len() - 1].iter().enumerate().map(|(i, c)| {
        let d = char_value(*c) * if i % 2 == 1 { 2 } else { 1 };
        d / 10 + d % 10
    }).sum();
    (total + char_value(*last)) % 10 == 0
}

fn letter_digits(value: &str) -> String {
    value.chars().map(|c| char_value(c).to_string()).collect()
}

fn luhn_letter_digits(value: &str) -> bool {
    luhn_digits(letter_digits(value).chars().map(char_value).collect::<Vec<_>>().into_iter())
}

fn weighted_sum_1_3_1_7_3_9_1(value: &str) -> bool {
    const WEIGHTS: [u64; 7] = [1, 3, 1, 7, 3, 9, 1];
    let chars: Vec<char> = value.chars().collect();
    if chars.len() != WEIGHTS.len() || !chars[6].is_ascii_digit() {
        return false;
    }
    chars.iter().zip(WEIGHTS).map(|(c, w)| char_value(*c) * w).sum::<u64>() % 10 == 0
}

fn mod97_10(value: &str) -> bool {
    letter_digits(value).chars().fold(0u64, |acc, d| (acc * 10 + char_value(d)) % 97) == 1
}

fn mod11_2(value: &str) -> bool {
    value.chars().fold(0u64, |check, c| (2 * check + if c == 'X' { 10 } else { char_value(c) }) % 11) == 1
}

fn mod11_10(value: &str) -> bool {
    value.chars().fold(5u64, |check, c| ((if check == 0 { 10 } else { check } * 2) % 11 + char_value(c)) % 10) == 1
}

fn mod37_36(value: &str) -> bool {
    value.chars().fold(18u64, |check, c| ((if check == 0 { 36 } else { check } * 2) % 37 + char_value(c)) % 36) == 1
}

const DAMM: [[u8; 10]; 10] = [
    [0, 3, 1, 7, 5, 9, 8, 6, 4, 2], [7, 0, 9, 2, 1, 5, 4, 8, 6, 3], [4, 2, 0, 6, 8, 7, 1, 3, 5, 9],
    [1, 7, 5, 0, 9, 8, 3, 4, 2, 6], [6, 1, 2, 3, 0, 4, 5, 9, 7, 8], [3, 6, 7, 4, 2, 0, 9, 5, 8, 1],
    [5, 8, 6, 9, 7, 2, 0, 1, 3, 4], [8, 9, 4, 5, 3, 6, 2, 0, 1, 7], [9, 4, 3, 8, 6, 1, 7, 2, 0, 5],
    [2, 5, 8, 1, 4, 3, 6, 7, 9, 0],
];

fn damm(value: &str) -> bool {
    value.chars().fold(0u8, |interim, c| DAMM[interim as usize][char_value(c) as usize]) == 0
}

type Family = fn(&str) -> bool;
const DIGITS: &str = "0123456789";
const LETTERS: &str = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";

/// Each family by its data-profiling name, with the characters it reads beyond digits (a declaration whose parts
/// allow any other is refused, so a value never reaches a family that cannot read it).
fn family(name: &str) -> Option<(Family, String)> {
    let alnum = format!("{DIGITS}{LETTERS}");
    Some(match name {
        "mod 97-10" => (mod97_10 as Family, alnum),
        "mod 11-2" => (mod11_2, format!("{DIGITS}X")),
        "mod 11-10" => (mod11_10, DIGITS.into()),
        "mod 37-36" => (mod37_36, alnum),
        "luhn" => (luhn, DIGITS.into()),
        "luhn over letter values" => (luhn_letter_values, format!("{alnum}*@#")),
        "luhn over letter digits" => (luhn_letter_digits, alnum),
        "luhn over letter values from the left" => (luhn_letter_values_from_left, alnum),
        "damm" => (damm, DIGITS.into()),
        "weighted sum 1 3 1 7 3 9 1 mod 10" => (weighted_sum_1_3_1_7_3_9_1, alnum),
        _ => return None,
    })
}

/// How a matching rule compares two values of a type: trimmed, upper-cased when asked, only the kept characters
/// (all of them when none are listed; `decimal_digits` keeps a decimal digit of any script), and the leading zeros
/// dropped when asked.
#[derive(Clone, Debug, Default, Deserialize)]
pub(crate) struct Comparison {
    #[serde(default)]
    pub upper: bool,
    #[serde(default)]
    pub keep: Option<String>,
    #[serde(default)]
    pub decimal_digits: bool,
    #[serde(default)]
    pub drop_leading_zeros: bool,
}

impl Comparison {
    pub(crate) fn prepare(&self, text: &str) -> String {
        let trimmed = text.trim_matches(crate::text_transform::whitespace);
        let cased = if self.upper { crate::matching_values::prepare_uppercase(trimmed) } else { trimmed.into() };
        let kept: String = match &self.keep {
            Some(keep) => cased
                .chars()
                .filter(|c| keep.contains(*c) || (self.decimal_digits && get_general_category(*c) == G::DecimalNumber))
                .collect(),
            None => cased,
        };
        if self.drop_leading_zeros { kept.trim_start_matches('0').into() } else { kept }
    }
}

struct Checked {
    shape: Regex,
    upper: bool,
    family: Option<Family>,
    refuse_runs: bool,
    refuse_zeros: bool,
    stand_ins: Vec<String>,
    pad: Option<(char, usize)>,
}

struct MadePart {
    fields: Vec<String>,
    words: bool,
    joined_by: String,
    no_id_when_empty: bool,
}

enum Form {
    Checked(Checked),
    Made(Vec<MadePart>),
}

pub(crate) struct Declared {
    format: String,
    refusal: String,
    form: Form,
    summary: Value,
}

fn text<'a>(body: &'a Map<String, Value>, key: &str) -> Option<&'a str> {
    body.get(key).and_then(Value::as_str)
}

/// A part's characters (`digits`, `letters` for A-Z, or one character): the characters it allows, and its class.
fn characters(list: Option<&Value>, what: &str) -> Result<(String, String), String> {
    let list = list.and_then(Value::as_array).filter(|l| !l.is_empty())
        .ok_or(format!("{what} lists the characters it may hold"))?;
    let (mut allowed, mut class) = (String::new(), String::from("["));
    for c in list {
        match c.as_str() {
            Some("digits") => { allowed.push_str(DIGITS); class.push_str("0-9"); }
            Some("letters") => { allowed.push_str(LETTERS); class.push_str("A-Z"); }
            Some(one) if one.chars().count() == 1 => { allowed.push_str(one); class.push_str(&regex::escape(one)); }
            _ => return Err(format!("{what}: a character is digits, letters or one character, not {c}")),
        }
    }
    class.push(']');
    Ok((allowed, class))
}

/// A declaration's `compared_as`: its `case`, the `characters` kept (`decimal digits` keeps a decimal digit of any
/// script) and whether the `leading_zeros` are `kept` or `dropped`.
fn comparison(c: &Map<String, Value>, where_: &str) -> Result<Comparison, String> {
    if let Some(k) = c.keys().find(|k| !["case", "characters", "leading_zeros"].contains(&k.as_str())) {
        return Err(format!("{where_}: `compared_as` holds case, characters and leading_zeros, not {k}"));
    }
    let drop_leading_zeros = match text(c, "leading_zeros") {
        None if !c.contains_key("leading_zeros") => false,
        Some("kept") => false,
        Some("dropped") => true,
        _ => return Err(format!("{where_}: compared_as `leading_zeros` is kept or dropped")),
    };
    let (keep, decimal_digits) = match c.get("characters") {
        None => (None, false),
        Some(Value::Array(list)) => {
            let decimal = Value::from("decimal digits");
            let rest: Vec<Value> = list.iter().filter(|v| **v != decimal).cloned().collect();
            let found = rest.len() < list.len();
            let keep = if found && rest.is_empty() {
                String::new()
            } else {
                characters(Some(&Value::Array(rest)), &format!("{where_}: compared_as"))?.0
            };
            (Some(keep), found)
        }
        other => (Some(characters(other, &format!("{where_}: compared_as"))?.0), false),
    };
    Ok(Comparison { upper: case_upper(c, "case", false, where_)?, keep, decimal_digits, drop_leading_zeros })
}

fn case_upper(body: &Map<String, Value>, key: &str, default: bool, where_: &str) -> Result<bool, String> {
    match text(body, key) {
        None if !body.contains_key(key) => Ok(default),
        Some("upper") => Ok(true),
        Some("as filed") => Ok(false),
        _ => Err(format!("{where_}: `{key}` is upper or as filed")),
    }
}

impl Declared {
    /// One declaration, checked; a declaration this build cannot run is refused with what to change.
    pub(crate) fn new(declaration: &Value) -> Result<Self, String> {
        // A key written as null holds nothing, as an absent key does.
        let body: Map<String, Value> = declaration.as_object().ok_or("a declaration is a mapping")?
            .iter().filter(|(_, v)| !v.is_null()).map(|(k, v)| (k.clone(), v.clone())).collect();
        let body = &body;
        let name = text(body, "identifier").filter(|n| !n.is_empty()).ok_or("a declaration names its `identifier`")?;
        let where_ = format!("rules/identifiers/{name}.yaml");
        let made = body.contains_key("made_from");
        let allowed: &[&str] = if made { &MADE_KEYS } else { &KEYS };
        let mut unknown: Vec<&str> = body.keys().map(String::as_str).filter(|k| !allowed.contains(k)).collect();
        unknown.sort();
        if !unknown.is_empty() {
            return Err(format!("{where_}: unknown keys {unknown:?}"));
        }
        let version = body.get("version").and_then(Value::as_u64).filter(|v| *v >= 1)
            .ok_or(format!("{where_}: `version` is a whole number from 1"))?;
        let refusal = match body.get("refusal") {
            None => format!("invalid_{name}"),
            Some(Value::String(r)) if !r.is_empty() => r.clone(),
            _ => return Err(format!("{where_}: `refusal` is the reason a refused value is set aside")),
        };
        let compared = match body.get("compared_as") {
            None => None,
            Some(Value::Object(c)) => Some(comparison(c, &where_)?),
            _ => return Err(format!("{where_}: `compared_as` is a mapping")),
        };
        if made {
            if compared.is_some() {
                return Err(format!("{where_}: an id made from words has no `compared_as`"));
            }
            if text(body, "hash") != Some("sha256") {
                return Err(format!("{where_}: `hash` is sha256"));
            }
            let parts = body.get("made_from").and_then(Value::as_array).filter(|p| !p.is_empty())
                .ok_or(format!("{where_}: `made_from` lists the parts the id is made from"))?;
            let mut made_parts = Vec::new();
            for part in parts {
                let part = part.as_object().ok_or(format!("{where_}: a made_from part is a mapping"))?;
                if let Some(k) = part.keys().find(|k| !PART_KEYS.contains(&k.as_str())) {
                    return Err(format!("{where_}: unknown made_from key {k}"));
                }
                let fields = match part.get("fields") {
                    None => Vec::new(),
                    Some(Value::Array(list)) if !list.is_empty() && list.iter().all(|f| f.as_str().is_some_and(|f| !f.is_empty())) => {
                        list.iter().map(|f| f.as_str().unwrap().to_string()).collect()
                    }
                    _ => return Err(format!("{where_}: `fields` lists the item's fields this part reads")),
                };
                let words = match text(part, "as") {
                    Some("words") => true,
                    Some("written") => false,
                    _ => return Err(format!("{where_}: a part is read `as` words or written")),
                };
                let joined_by = match part.get("joined_by") {
                    None => String::new(),
                    Some(Value::String(j)) => j.clone(),
                    _ => return Err(format!("{where_}: `joined_by` is the text between words")),
                };
                let no_id_when_empty = match text(part, "when_empty") {
                    None | Some("refuse") => false,
                    Some("no id") => true,
                    _ => return Err(format!("{where_}: `when_empty` is refuse or no id")),
                };
                made_parts.push(MadePart { fields, words, joined_by, no_id_when_empty });
            }
            let format = format!("{name}@{version}");
            let summary = json!({"format": format, "refusal": refusal, "checksum_refusal": null,
                                 "normalizer": null, "compared_as": null, "family": null, "length": 0, "pattern": null});
            return Ok(Self { format, refusal, form: Form::Made(made_parts), summary });
        }
        let parts = body.get("parts").and_then(Value::as_array).filter(|p| !p.is_empty())
            .ok_or(format!("{where_}: `parts` lists the identifier's parts"))?;
        let (mut pattern, mut allowed, mut longest_total) = (String::new(), String::new(), 0usize);
        for part in parts {
            let length = part.get("length").and_then(Value::as_u64).filter(|l| *l >= 1)
                .ok_or(format!("{where_}: each part has a `length` from 1"))?;
            let longest = match part.get("longest") {
                None => length,
                Some(l) => l.as_u64().filter(|l| *l >= length)
                    .ok_or(format!("{where_}: `longest` is a whole number, not below `length`"))?,
            };
            let (chars, class) = characters(part.get("characters"), &format!("{where_}: a part"))?;
            pattern.push_str(&class);
            pattern.push_str(&if longest == length { format!("{{{length}}}") } else { format!("{{{length},{longest}}}") });
            allowed.push_str(&chars);
            longest_total += longest as usize;
        }
        let upper = case_upper(body, "case", false, &where_)?;
        let family_name = match body.get("check_digit") {
            None => None,
            Some(Value::String(f)) => Some(f.clone()),
            _ => return Err(format!("{where_}: `check_digit` names a family")),
        };
        let family_fn = match &family_name {
            None => None,
            Some(f) => {
                let (run, reads) = family(f).ok_or(format!("{where_}: unknown check-digit family {f:?}"))?;
                let mut cannot: Vec<char> = allowed.chars().filter(|c| !reads.contains(*c)).collect();
                cannot.sort();
                cannot.dedup();
                if !cannot.is_empty() {
                    return Err(format!("{where_}: {f} cannot read {:?}", cannot.into_iter().collect::<String>()));
                }
                Some(run)
            }
        };
        let stand_ins = match body.get("stand_ins") {
            None => Vec::new(),
            Some(Value::Array(list)) if list.iter().all(|v| v.as_str().is_some_and(|v| !v.is_empty())) => list
                .iter()
                .map(|v| Comparison { upper, ..Comparison::default() }.prepare(v.as_str().unwrap()))
                .collect(),
            _ => return Err(format!("{where_}: `stand_ins` lists the values written for none")),
        };
        let flag = |key: &str| -> Result<bool, String> {
            match body.get(key) {
                None => Ok(false),
                Some(Value::Bool(b)) => Ok(*b),
                _ => Err(format!("{where_}: `{key}` is true or false")),
            }
        };
        let pad = match body.get("pad") {
            None => None,
            Some(Value::String(p)) if p.chars().count() == 1 => Some((p.chars().next().unwrap(), longest_total)),
            _ => return Err(format!("{where_}: `pad` is the one character a short value is left-padded with")),
        };
        let shape = Regex::new(&format!("^(?:{pattern})$")).map_err(|e| format!("{where_}: {e}"))?;
        let c = compared.unwrap_or(Comparison { upper, ..Comparison::default() });
        let summary = json!({
            "format": name, "refusal": refusal, "checksum_refusal": format!("{refusal}_checksum"),
            "normalizer": format!("normalize_identifier@{name}-v{version}"),
            "compared_as": {"upper": c.upper, "keep": c.keep, "decimal_digits": c.decimal_digits,
                            "drop_leading_zeros": c.drop_leading_zeros},
            "family": family_name, "length": longest_total, "pattern": pattern,
        });
        Ok(Self {
            format: name.into(),
            refusal,
            form: Form::Checked(Checked {
                shape, upper, family: family_fn, refuse_runs: flag("refuse_one_repeated_character")?,
                refuse_zeros: flag("refuse_all_zeros")?, stand_ins, pad,
            }),
            summary,
        })
    }

    /// The value as kept, or the reason it is refused; an empty value with no refusal is "no id".
    pub(crate) fn format(&self, item: &Value) -> Result<String, String> {
        match &self.form {
            Form::Checked(c) => {
                let value = Comparison { upper: c.upper, ..Comparison::default() }.prepare(&python_text(item).unwrap_or_default());
                if !c.shape.is_match(&value)
                    || c.stand_ins.contains(&value)
                    || (c.refuse_runs && value.chars().all(|ch| Some(ch) == value.chars().next()))
                    || (c.refuse_zeros && value.chars().all(|ch| ch == '0'))
                {
                    return Err(self.refusal.clone());
                }
                if let Some(check) = c.family {
                    if !check(&value) {
                        return Err(format!("{}_checksum", self.refusal));
                    }
                }
                Ok(match c.pad {
                    Some((pad, width)) => {
                        let short = width.saturating_sub(value.chars().count());
                        std::iter::repeat_n(pad, short).chain(value.chars()).collect()
                    }
                    None => value,
                })
            }
            Form::Made(parts) => {
                let mut texts = Vec::with_capacity(parts.len());
                for part in parts {
                    let pieces: Vec<String> = if part.fields.is_empty() {
                        vec![python_text(item).ok_or_else(|| self.refusal.clone())?]
                    } else {
                        let object = item.as_object().ok_or_else(|| self.refusal.clone())?;
                        part.fields.iter().map(|f| field_text(object.get(f))).collect::<Option<_>>()
                            .ok_or_else(|| self.refusal.clone())?
                    };
                    let joined = if part.words {
                        pieces.iter().flat_map(|p| words(p)).collect::<Vec<_>>().join(&part.joined_by)
                    } else {
                        pieces.concat().chars().filter(|c| !crate::text_transform::whitespace(*c)).collect()
                    };
                    texts.push((joined, part.no_id_when_empty));
                }
                if texts.iter().any(|(t, no_id)| t.is_empty() && !no_id) {
                    return Err(self.refusal.clone());
                }
                if texts.iter().any(|(t, _)| t.is_empty()) {
                    return Ok(String::new());
                }
                let mut text = self.format.clone();
                for (t, _) in &texts {
                    text.push('\u{1f}');
                    text.push_str(t);
                }
                Ok(Sha256::digest(text.as_bytes()).iter().map(|b| format!("{b:02x}")).collect())
            }
        }
    }
}

/// A scalar's text (null `None`, true `True`, false `False`, a number as written); a list or a mapping has none.
fn python_text(item: &Value) -> Option<String> {
    match item {
        Value::String(s) => Some(s.clone()),
        Value::Null => Some("None".into()),
        Value::Bool(true) => Some("True".into()),
        Value::Bool(false) => Some("False".into()),
        Value::Number(n) => Some(n.to_string()),
        Value::Array(_) | Value::Object(_) => None,
    }
}

/// A field of the item: absent, empty or false reads as no text.
fn field_text(field: Option<&Value>) -> Option<String> {
    match field {
        None | Some(Value::Null) | Some(Value::Bool(false)) => Some(String::new()),
        Some(Value::String(s)) => Some(s.clone()),
        Some(Value::Number(n)) if n.as_f64() == Some(0.0) => Some(String::new()),
        Some(Value::Array(a)) if a.is_empty() => Some(String::new()),
        Some(Value::Object(o)) if o.is_empty() => Some(String::new()),
        Some(other) => python_text(other),
    }
}

fn letter_or_number(c: char) -> bool {
    matches!(get_general_category(c), G::UppercaseLetter | G::LowercaseLetter | G::TitlecaseLetter
        | G::ModifierLetter | G::OtherLetter | G::DecimalNumber | G::LetterNumber | G::OtherNumber)
}

/// Words: NFKC, full case folding, NFKC again, then every run of letters and digits.
pub(crate) fn words(text: &str) -> Vec<String> {
    let once: String = text.nfkc().collect();
    let mut folded = String::with_capacity(once.len());
    for c in once.chars() {
        match CASEFOLD.binary_search_by_key(&c, |(from, _)| *from) {
            Ok(i) => folded.push_str(CASEFOLD[i].1),
            Err(_) => folded.push(c),
        }
    }
    let again: String = folded.nfkc().collect();
    again.split(|c: char| !letter_or_number(c)).filter(|t| !t.is_empty()).map(String::from).collect()
}

static DECLARED: LazyLock<Mutex<HashMap<String, Arc<Declared>>>> = LazyLock::new(|| Mutex::new(HashMap::new()));

/// The checked declaration, read once per distinct declaration.
pub(crate) fn declared(declaration: &Value) -> Result<Arc<Declared>, String> {
    let key = declaration.to_string();
    if let Some(found) = DECLARED.lock().unwrap().get(&key) {
        return Ok(found.clone());
    }
    let made = Arc::new(Declared::new(declaration)?);
    DECLARED.lock().unwrap().insert(key, made.clone());
    Ok(made)
}

/// `{"action": "check_identifier", "declaration": {...}}` gives what the declaration provides;
/// `{"action": "format_identifier", "declaration": {...}, "value": ...}` gives `{"value", "refusal"}`.
pub fn apply(raw: &str) -> Result<String, String> {
    let command: Value = serde_json::from_str(raw).map_err(|_| "Invalid identifier inputs")?;
    let declaration = declared(command.get("declaration").ok_or("an identifier command names its declaration")?)?;
    Ok(match command.get("action").and_then(Value::as_str) {
        Some("check_identifier") => declaration.summary.to_string(),
        Some("format_identifier") => match declaration.format(command.get("value").unwrap_or(&Value::Null)) {
            Ok(value) => json!({"value": value, "refusal": null}),
            Err(refusal) => json!({"value": null, "refusal": refusal}),
        }
        .to_string(),
        _ => return Err("an identifier command is check_identifier or format_identifier".into()),
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn format(declaration: Value, value: Value) -> Result<String, String> {
        Declared::new(&declaration)?.format(&value)
    }

    #[test]
    fn a_short_value_is_padded_and_all_zeros_refused() {
        let d = json!({"identifier": "example_number", "version": 1, "refusal": "invalid_number", "pad": "0",
                       "refuse_all_zeros": true, "parts": [{"length": 1, "longest": 6, "characters": ["digits"]}]});
        assert_eq!(format(d.clone(), json!(" 42 ")), Ok("000042".into()));
        assert_eq!(format(d.clone(), json!("000")), Err("invalid_number".into()));
        assert_eq!(format(d.clone(), json!("1234567")), Err("invalid_number".into()));
        assert_eq!(format(d, json!("12a")), Err("invalid_number".into()));
    }

    #[test]
    fn mod_97_10_over_letter_values() {
        // "AB12" read as 101112; 81 makes 10111281 one more than a multiple of 97.
        let d = json!({"identifier": "example_code", "version": 1, "check_digit": "mod 97-10",
                       "parts": [{"length": 4, "characters": ["digits", "letters"]}, {"length": 2, "characters": ["digits"]}]});
        assert_eq!(format(d.clone(), json!("AB1281")), Ok("AB1281".into()));
        assert_eq!(format(d.clone(), json!("AB1282")), Err("invalid_example_code_checksum".into()));
        assert_eq!(format(d, json!("ab1281")), Err("invalid_example_code".into()));
    }

    #[test]
    fn compared_as_keeps_only_the_listed_characters() {
        let c = Comparison { upper: true, keep: Some(format!("{DIGITS}{LETTERS}")), ..Comparison::default() };
        assert_eq!(c.prepare(" ab-12 c "), "AB12C");
    }

    #[test]
    fn compared_as_keeps_any_decimal_digit_and_may_drop_leading_zeros() {
        let declared = |compared: Value| {
            comparison(compared.as_object().unwrap(), "rules/identifiers/x.yaml")
        };
        let kept = declared(json!({"characters": ["decimal digits"]})).unwrap();
        assert_eq!(kept.prepare(" 00-0123 "), "000123");
        assert_eq!(kept.prepare("\u{663}\u{662}x"), "\u{663}\u{662}");
        let dropped = declared(json!({"characters": ["decimal digits"], "leading_zeros": "dropped"})).unwrap();
        assert_eq!(dropped.prepare("000105958"), "105958");
        assert_eq!(dropped.prepare("8-0129"), "80129");
        assert!(declared(json!({"leading_zeros": "sometimes"})).unwrap_err().contains("kept or dropped"));
    }

    #[test]
    fn an_id_made_from_words() {
        let d = json!({"identifier": "example_id", "version": 2, "refusal": "invalid_example", "hash": "sha256",
                       "made_from": [{"fields": ["name"], "as": "words", "joined_by": " "},
                                     {"fields": ["city", "country"], "as": "words", "joined_by": " ", "when_empty": "no id"}]});
        let expected: String = Sha256::digest("example_id@2\u{1f}strasse one\u{1f}paris fr".as_bytes())
            .iter().map(|b| format!("{b:02x}")).collect();
        assert_eq!(format(d.clone(), json!({"name": "STRAẞE-One", "city": "Paris", "country": "FR"})), Ok(expected));
        assert_eq!(format(d.clone(), json!({"name": "Only"})), Ok(String::new()));
        assert_eq!(format(d.clone(), json!({"name": "--", "city": "Paris"})), Err("invalid_example".into()));
        assert_eq!(format(d, json!("not an object")), Err("invalid_example".into()));
    }

    #[test]
    fn a_written_part_drops_every_space() {
        let d = json!({"identifier": "example_pair", "version": 1, "hash": "sha256",
                       "made_from": [{"fields": ["code"], "as": "written"}, {"fields": ["symbol"], "as": "words"}]});
        let expected: String = Sha256::digest("example_pair@1\u{1f}0012\u{1f}abc".as_bytes())
            .iter().map(|b| format!("{b:02x}")).collect();
        assert_eq!(format(d, json!({"code": " 00 12 ", "symbol": "a.b c"})), Ok(expected));
    }

    #[test]
    fn a_combining_mark_ends_a_word() {
        // A combining mark is neither a letter nor a digit, so it ends a word.
        assert_eq!(words("\u{915}\u{93f}\u{916}"), vec!["\u{915}".to_string(), "\u{916}".to_string()]);
        assert_eq!(words("ẞig_X"), vec!["ssig".to_string(), "x".to_string()]);
    }

    #[test]
    fn a_declaration_it_cannot_run_is_refused() {
        let bad = json!({"identifier": "x", "version": 1, "check_digit": "luhn",
                         "parts": [{"length": 2, "characters": ["letters"]}]});
        assert!(Declared::new(&bad).err().unwrap().contains("cannot read"));
        let unknown = json!({"identifier": "x", "version": 1, "parts": [{"length": 1, "characters": ["digits"]}], "other": 1});
        assert!(Declared::new(&unknown).err().unwrap().contains("unknown keys"));
        let made = json!({"identifier": "x", "version": 1, "hash": "md5", "made_from": [{"as": "words"}]});
        assert!(Declared::new(&made).err().unwrap().contains("sha256"));
    }
}
