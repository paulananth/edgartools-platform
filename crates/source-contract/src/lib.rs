//! The configured source engine (mastering to-do 15).
//!
//! A rules-file contract says how to read one artifact: its format and
//! container, the document checks that fail it, the tables it yields, each
//! table's columns, and the record checks that set a record aside. The grammar
//! grew from `docs/specs/source-contract/spec.md` §8. Python calls this
//! through `bezalel/rules/source_engine.py`; nothing else does.
//!
//! - A failed artifact is a `Rejected`, with a stable `code`.
//! - A record a check refuses with `on_fail: defer` is `Deferred`, with the
//!   `reason` the rules file names and its raw record.
//! - A `custom` step is a named function the caller registers. The contract
//!   is refused when it loads if a step it names has none.
//!
//! Every read is bounded by the contract's limits (artifact bytes, ZIP member
//! bytes, records); one over a limit fails closed. An artifact is read whole
//! into memory up to those limits: records are not streamed.

mod formats;
mod html;
pub mod json_sequence;
pub mod xml_sequence;
pub mod delimited_sequence;
mod integer;
mod reference;
mod lookup_sets;
mod value;
mod join;
mod context;
mod parallel;
mod matrix;
mod nest;
mod iteration;
mod predicate;
mod json_text;
mod text_transform;
pub mod reduction;
pub mod derivation;
pub mod survivorship;
pub mod readings;
mod record_values;
pub mod field_values;
pub mod relationships;
pub mod relationship_types;
pub mod identity;
pub mod decisions;
pub mod master_records;
pub mod matching_values;
pub mod record_tests;
mod casefold;
pub mod identifier_types;
pub mod record_matches;
pub mod record_pairs;
pub mod pair_passes;
#[cfg(feature = "python")]
mod python;
#[cfg(feature = "python")]
mod combination;
mod tree;
mod xml;

use std::collections::BTreeMap;
use std::fmt;
use std::fs;
use std::path::Path;

use chrono::{DateTime, NaiveDate, NaiveDateTime, SecondsFormat, Utc};
use serde_yaml::Value;

use crate::tree::{Child, El, ScalarKind};
pub use crate::tree::Raw;
use crate::xml::{parse_xml, strip_control_chars};

#[derive(Clone, Debug, PartialEq)]
pub enum Val {
    Null,
    Int(i64),
    UInt(u64),
    List(Vec<Val>),
    Map(BTreeMap<String, Val>),
    Bool(bool),
    Float(f64),
    Str(String),
}

/// A failed artifact, or a contract refused when it loads (`code: contract`).
#[derive(Clone, Debug, PartialEq)]
pub struct Rejected {
    pub code: String,
    pub detail: String,
}

impl Rejected {
    pub fn new(code: &str, detail: impl ToString) -> Self {
        Self { code: code.to_string(), detail: detail.to_string() }
    }
}

impl fmt::Display for Rejected {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}: {}", self.code, self.detail)
    }
}

impl std::error::Error for Rejected {}

pub type Step = Box<dyn Fn(&Val) -> Result<Val, String> + Send + Sync>;
pub type Steps = BTreeMap<String, Step>;
pub type Row = BTreeMap<String, Val>;
/// Named sets the caller supplies for `in_lookup` checks, `member` and
/// `member_value` (an approved scope, or a key's values).
pub type Lookups = BTreeMap<String, LookupSet>;
pub use lookup_sets::LookupSet;

/// A record set aside by a check, with the rules file's reason.
#[derive(Clone, Debug, PartialEq)]
pub struct Deferred {
    pub table: String,
    pub ordinal: i64,
    pub reason: String,
    pub raw: Raw,
}

#[derive(Clone, Debug, Default, PartialEq)]
pub struct Reading {
    pub tables: BTreeMap<String, Vec<Row>>,
    pub deferred: Vec<Deferred>,
}

const FORMATS: [&str; 6] = ["xml", "json", "jsonl", "csv", "tsv", "html"];
const PRIMITIVES: [&str; 29] = ["found", "first_found", "ordinal", "text", "number", "integer", "date", "const", "steps", "custom", "context", "lookup", "value", "object", "coalesce", "choose", "test", "equal", "overlap", "contains", "join", "member", "member_value", "project", "recover", "transform", "sequence", "concat", "pluck"];
const CHECKS: [&str; 7] = ["required", "in_set", "in_lookup", "absent", "count", "before", "identifier"];

struct Limits {
    max_bytes: u64,
    max_member_bytes: u64,
    max_records: usize,
}

pub struct Engine {
    read: Value,
    steps: Steps,
    limits: Limits,
    text_recipes: Vec<text_transform::Recipe>,
    text_recipe_indices: std::collections::HashMap<usize, usize>,
    json_integer: bool,
    json_python_text: bool,
    json_iteration_order: bool,
}

fn contract_error(detail: impl ToString) -> Rejected {
    Rejected::new("contract", detail)
}

/// An immutable indexed scope validated once for a stream, before any rows.
/// Its borrowed sets cannot change while projection is in progress.
pub struct LookupProjection<'a> {
    engine: &'a Engine,
    lookups: &'a Lookups,
}

impl LookupProjection<'_> {
    pub fn read_json_value(&self, value: serde_json::Value, context: &Row) -> Result<Reading, Rejected> {
        self.engine.project_json_value(value, self.lookups, context)
    }
}

impl Engine {
    fn text_recipe(&self, transforms: &Value) -> &text_transform::Recipe {
        &self.text_recipes[self.text_recipe_indices[&(transforms as *const Value as usize)]]
    }
    pub fn prepare_json_projection<'a>(&'a self, lookups: &'a Lookups) -> Result<LookupProjection<'a>, Rejected> {
        lookup_sets::check(&self.read, lookups)?;
        self.validate_json_projection()?;
        Ok(LookupProjection { engine: self, lookups })
    }
    pub fn load(contract_yaml: &Path, steps: Steps) -> Result<Self, Rejected> {
        let text = fs::read_to_string(contract_yaml).map_err(contract_error)?;
        Self::from_yaml(&text, steps)
    }

    /// A contract as YAML (or JSON), refused now if anything in it is unknown.
    pub fn from_yaml(text: &str, steps: Steps) -> Result<Self, Rejected> {
        let contract: Value = serde_yaml::from_str(text).map_err(contract_error)?;
        let read = contract.get("read").ok_or_else(|| contract_error("contract has no read"))?.clone();
        validate(&read, &steps).map_err(contract_error)?;
        let limit = |name: &str, default: u64| {
            read.get("limits").and_then(|l| l.get(name)).and_then(Value::as_u64).unwrap_or(default)
        };
        let max_bytes = limit("max_bytes", 512 << 20);
        let limits = Limits {
            max_bytes,
            max_member_bytes: limit("max_member_bytes", max_bytes),
            max_records: limit("max_records", 10_000_000) as usize,
        };
        // Walk expressions only: literal/reference data must never become code.
        fn collect(expr: &Value, recipes: &mut Vec<text_transform::Recipe>,
                   unique: &mut std::collections::HashMap<Value, usize>,
                   indices: &mut std::collections::HashMap<usize, usize>) -> Result<(), Rejected> {
            if let Some(transforms) = expr.get("text").or_else(|| expr.get("transform")).or_else(|| expr.get("found")).or_else(|| expr.get("first_found")).and_then(|args| args.get("transforms")) {
                let index = if let Some(index) = unique.get(transforms) { *index } else {
                    let mut operations = 0;
                    let mut regexes = 0;
                    for value in unique.keys().chain(std::iter::once(transforms)) {
                        let (count, regex_count) = text_transform::cost(value);
                        operations += count;
                        regexes += regex_count;
                    }
                    if unique.len() >= 128 || operations > 1024 || regexes > 128 {
                        return Err(contract_error("text transforms contract exceeds 128 recipes, 1024 operations or 128 regexes"));
                    }
                    let index = recipes.len();
                    recipes.push(text_transform::Recipe::compile(transforms).map_err(contract_error)?);
                    unique.insert(transforms.clone(), index);
                    index
                };
                // Values inside the owned immutable YAML mappings keep their
                // addresses when Engine moves. Identity avoids re-hashing the
                // whole recipe for every field of every streamed record; no
                // pointer is dereferenced and no external expression is used.
                indices.insert(transforms as *const Value as usize, index);
            }
            for child in expression_children(expr) { collect(child, recipes, unique, indices)?; }
            Ok(())
        }
        let mut text_recipes = Vec::new();
        let mut text_recipe_indices = std::collections::HashMap::new();
        let mut unique = std::collections::HashMap::new();
        for expr in read_expressions(&read) { collect(expr, &mut text_recipes, &mut unique, &mut text_recipe_indices)?; }
        // The immutable expression tree determines JSON preservation once.
        // Re-walking every expression for each streamed record makes larger
        // configured projections proportional to records * contract size.
        let json_integer = uses_integer(&read);
        let json_python_text = uses_python_text(&read);
        let json_iteration_order = uses_iteration_order(&read);
        Ok(Self { read, steps, limits, text_recipes, text_recipe_indices, json_integer, json_python_text, json_iteration_order })
    }

    pub fn read(&self, bytes: &[u8], lookups: &Lookups) -> Result<Reading, Rejected> {
        self.read_with_context(bytes, lookups, &Row::new())
    }

    /// Validate caller facts even when a framed source contains no records.
    pub fn validate_context(&self, values: &Row) -> Result<(), Rejected> {
        context::check(&self.read, values)
    }

    /// Caller facts never replace document fields or parsing configuration.
    pub fn read_with_context(&self, bytes: &[u8], lookups: &Lookups, context: &Row) -> Result<Reading, Rejected> {
        context::check(&self.read, context)?;
        lookup_sets::check(&self.read, lookups)?;
        if bytes.len() as u64 > self.limits.max_bytes {
            return Err(Rejected::new("limit_exceeded", format!("the artifact is over {} bytes", self.limits.max_bytes)));
        }
        let (member, filled) = match setting(&self.read, "container") {
            Some("zip") => {
                let pattern = setting(&self.read, "member");
                let Some(member) = formats::zip_member_if_present(bytes, self.limits.max_member_bytes, pattern)? else {
                    // An archive without the member is a quarter with no rows of that table, when the contract says so.
                    if self.read.get("optional").and_then(Value::as_bool) == Some(true) {
                        return Ok(self.empty());
                    }
                    return Err(Rejected::new("zip_members", format!("no member matches {}", pattern.unwrap_or_default())));
                };
                let zipped = !context::from_zip(&self.read).is_empty();
                (member, if zipped { Some(context::fill_from_zip(&self.read, context, bytes, self.limits.max_member_bytes)?) } else { None })
            }
            Some("sgml") => {
                // `validate` refused a container sgml without both tags.
                let envelope = &self.read["envelope"];
                let envelope = formats::Envelope {
                    start: setting(envelope, "start").expect("validate requires envelope.start"),
                    header: setting(envelope, "header").expect("validate requires envelope.header"),
                };
                let (xml, header) = formats::sgml_document(bytes, self.limits.max_member_bytes, setting(&self.read, "member"), &envelope)?;
                (xml, Some(context::fill_from_header(&self.read, context, &header)?))
            }
            _ => (Vec::new(), None),
        };
        let bytes = if setting(&self.read, "container").is_some() { &member[..] } else { bytes };
        let document = self.document(bytes)?;
        self.read_document(&document, lookups, filled.as_ref().unwrap_or(context))
    }

    /// Project a validated framed JSON record through the ordinary configured
    /// interpreter. Input size follows the worker's typed Python JSON policy.
    pub fn read_json_value(&self, value: serde_json::Value, lookups: &Lookups, context: &Row) -> Result<Reading, Rejected> {
        context::check(&self.read, context)?;
        self.prepare_json_projection(lookups)?.read_json_value(value, context)
    }

    fn project_json_value(&self, value: serde_json::Value, lookups: &Lookups, context: &Row) -> Result<Reading, Rejected> {
        context::check(&self.read, context)?;
        if json_sequence::encoded_len(&value, json_sequence::RecordEncoding::Python)? as u64 > self.limits.max_bytes {
            return Err(Rejected::new("limit_exceeded", format!("the artifact is over {} bytes", self.limits.max_bytes)));
        }
        let document = formats::json_value(value, self.json_integer, self.json_python_text || self.json_iteration_order);
        self.read_document(&document, lookups, context)
    }

    pub(crate) fn validate_json_projection(&self) -> Result<(), Rejected> {
        if setting(&self.read, "format") != Some("json") || self.read.get("container").is_some() {
            return Err(Rejected::new("contract", "framed JSON projection requires json without a container"));
        }
        // A framed record's numbers were parsed before the engine sees them, so
        // their exact digits are gone: keeping decimals as text needs the whole document.
        if uses_feature(&self.read, |expr| expr.get("value").and_then(|v| v.get("decimals")).and_then(Value::as_str) == Some("text")) {
            return Err(Rejected::new("contract", "value decimals: text needs a whole-document read"));
        }
        Ok(())
    }

    /// A reading of every declared table with no rows.
    fn empty(&self) -> Reading {
        let tables = self.read.get("tables").and_then(Value::as_mapping).into_iter().flatten();
        Reading { tables: tables.filter_map(|(name, _)| name.as_str().map(|n| (n.to_owned(), Vec::new()))).collect(), deferred: Vec::new() }
    }

    fn read_document(&self, document: &El, lookups: &Lookups, context: &Row) -> Result<Reading, Rejected> {
        for assertion in self.read.get("assertions").and_then(Value::as_sequence).into_iter().flatten() {
            match eval(self, context, lookups, &document, &document, 1, &assertion["test"])? {
                Val::Bool(true) => {},
                Val::Bool(false) | Val::Null => return Err(Rejected::new("assertion_failed", setting(assertion, "reason").unwrap())),
                _ => return Err(Rejected::new("assertion_condition", "a document assertion must return boolean or null")),
            }
        }
        for path in self.read.get("require").and_then(Value::as_sequence).into_iter().flatten() {
            let path = path.as_str().unwrap_or_default();
            match lookup(&document, path)? {
                Found::Missing => return Err(Rejected::new("missing_required", format!("{path} is missing"))),
                Found::List(_) => return Err(Rejected::new("repeated_path", format!("{path} is repeated"))),
                Found::El(_) | Found::Text(_, _, _) => {}
            }
        }
        let mut reading = Reading::default();
        let tables = self.read.get("tables").and_then(Value::as_mapping).into_iter().flatten();
        for (name, table) in tables {
            let name = name.as_str().unwrap_or_default().to_string();
            let expanded;
            let (items, count) = if table.get("each").is_some_and(|each| each.is_mapping()) {
                let count;
                (expanded, count) = iteration::rows(self, context, lookups, &document, &table["each"], self.limits.max_records, context::take(table, context))?;
                (expanded.iter().collect::<Vec<_>>(), count)
            } else {
                let items = items_of(&document, setting(table, "each").unwrap_or("."))?;
                let count = items.len();
                (items, count)
            };
            if count > self.limits.max_records {
                return Err(Rejected::new("limit_exceeded", format!("{name} has more than {} records", self.limits.max_records)));
            }
            self.check_count(&document, &name, count)?;
            let rows = reading.tables.entry(name.clone()).or_default();
            let mut selected = 0;
            for (index, item) in items.into_iter().take(context::take(table, context)).enumerate() {
                if item.wrong_width {
                    reading.deferred.push(Deferred { table: name.clone(), ordinal: index as i64 + 1, reason: "wrong_width".into(), raw: item.raw() });
                    continue;
                }
                if let Some(select) = table.get("select") {
                    match eval(self, context, lookups, &document, item, index as i64 + 1, select)? {
                        Val::Bool(true) => {}, Val::Bool(false) | Val::Null => continue,
                        _ => return Err(Rejected::new("select_condition", "Selection must be boolean or null")),
                    }
                }
                selected += 1;
                let column_ordinal = if setting(table, "ordinal") == Some("selected") { selected } else { index as i64 + 1 };
                let mut record = Record { column_ordinal, engine: self, context, lookups, document: &document, item, ordinal: index as i64 + 1, table, values: Row::new() };
                if let Some(reason) = record.failed_check(lookups)? {
                    reading.deferred.push(Deferred { table: name.clone(), ordinal: record.ordinal, reason, raw: item.raw() });
                    continue;
                }
                for column in table.get("columns").and_then(Value::as_mapping).into_iter().flatten().map(|(c, _)| c) {
                    record.column(column.as_str().unwrap_or_default())?;
                }
                rows.push(record.values);
            }
            check_key(&name, table, rows)?;
        }
        Ok(reading)
    }

    fn document(&self, bytes: &[u8]) -> Result<El, Rejected> {
        let max_records = self.limits.max_records;
        let set_aside = self.read.get("on_wrong_width").is_some();
        match setting(&self.read, "format").unwrap_or_default() {
            "json" => formats::json(bytes, self.json_integer, self.json_python_text || self.json_iteration_order),
            "jsonl" => formats::jsonl(bytes, max_records, self.json_integer, self.json_python_text),
            "csv" => formats::csv(&formats::decode(bytes, &encodings(&self.read))?, max_records, set_aside),
            "tsv" => formats::tsv(&formats::decode(bytes, &encodings(&self.read))?, max_records, set_aside),
            "html" => html::html(&formats::decode(bytes, &encodings(&self.read))?, max_records),
            _ => {
                let parsed = match parse_xml(bytes) {
                    Err(error)
                        if error.code == "malformed"
                            && setting(&self.read, "on_parse_error") == Some("retry_without_control_chars") =>
                    {
                        parse_xml(&strip_control_chars(bytes))
                    }
                    other => other,
                }?;
                if let Some(root) = setting(&self.read, "root") {
                    if parsed.root != root {
                        return Err(Rejected::new("wrong_root", format!("root {} is not {root}", parsed.root)));
                    }
                }
                if let Some(namespace) = setting(&self.read, "namespace") {
                    if parsed.namespace.as_deref() != Some(namespace) {
                        return Err(Rejected::new("wrong_namespace", format!("namespace {:?} is not {namespace}", parsed.namespace)));
                    }
                }
                Ok(parsed.el)
            }
        }
    }

    /// A stated record count must equal the records the table reads.
    fn check_count(&self, document: &El, table: &str, count: usize) -> Result<(), Rejected> {
        let Some(rule) = self.read.get("record_count") else { return Ok(()) };
        if setting(rule, "table") != Some(table) {
            return Ok(());
        }
        let path = setting(rule, "path").unwrap_or_default();
        let stated = match lookup(document, path)? {
            Found::Text(text, _, _) => text.trim().parse::<usize>().ok(),
            _ => None,
        };
        if stated != Some(count) {
            return Err(Rejected::new("record_count", format!("{path} states {stated:?}, the file holds {count}")));
        }
        Ok(())
    }
}

/// Child calls only: literal const/default/reference data is never executable.
pub(crate) fn expression_children(expr: &Value) -> Vec<&Value> {
    let mut children = Vec::new();
    for call in ["lookup", "member", "member_value"] {
        if let Some(key) = expr.get(call).and_then(|args| args.get("key")) { children.push(key); }
    }
    if let Some(steps) = expr.get("steps").and_then(Value::as_sequence) { children.extend(steps); }
    for call in ["sequence", "concat"] {
        if let Some(values) = expr.get(call).and_then(Value::as_sequence) { children.extend(values); }
    }
    if let Some(inputs) = expr.get("custom").and_then(|args| args.get("inputs")).and_then(Value::as_mapping) {
        children.extend(inputs.values());
    }
    if let Some(fields) = expr.get("object").and_then(|args| args.get("fields")).and_then(Value::as_mapping) {
        children.extend(fields.values());
    }
    if let Some(base) = expr.get("object").and_then(|args| args.get("base")) { children.push(base); }
    if let Some(values) = expr.get("coalesce").and_then(|args| args.get("values")).and_then(Value::as_sequence) {
        children.extend(values);
    }
    if let Some(args) = expr.get("choose") {
        for key in ["condition", "then", "else"] {
            if let Some(child) = args.get(key) { children.push(child); }
        }
    }
    for call in ["equal", "overlap", "contains"] {
        if let Some(args) = expr.get(call) {
            for key in ["left", "right"] {
                if let Some(child) = args.get(key) { children.push(child); }
            }
        }
    }
    for name in ["project", "recover", "transform", "pluck"] {
        if let Some(args) = expr.get(name) {
            for key in ["value", "then", "fallback"] {
                if let Some(child) = args.get(key) { children.push(child); }
            }
        }
    }
    children
}

/// Inspect expressions, never literal reference rows or const/default values.
fn uses_feature(read: &Value, predicate: fn(&Value) -> bool) -> bool {
    fn in_expression(expr: &Value, predicate: fn(&Value) -> bool) -> bool {
        predicate(expr) || expression_children(expr).into_iter().any(|child| in_expression(child, predicate))
    }
    read_expressions(read).into_iter().any(|expr| in_expression(expr, predicate))
}

pub(crate) fn assertion_expressions(read: &Value) -> Vec<&Value> {
    read.get("assertions").and_then(Value::as_sequence).into_iter().flatten().filter_map(|a| a.get("test")).collect()
}

fn read_expressions(read: &Value) -> Vec<&Value> {
    let mut result = assertion_expressions(read);
    for table in read.get("tables").and_then(Value::as_mapping).into_iter().flat_map(|tables| tables.values()) {
        result.extend(table_expressions(table));
    }
    result
}

pub(crate) fn table_expressions(table: &Value) -> Vec<&Value> {
    let mut result: Vec<_> = table.get("columns").and_then(Value::as_mapping).into_iter().flat_map(|m| m.values()).collect();
    if let Some(select) = table.get("select") { result.push(select); }
    if let Some(each) = table.get("each") { result.extend(iteration::expressions(each)); }
    result
}

fn uses_iteration_order(read: &Value) -> bool {
    read.get("tables").and_then(Value::as_mapping).into_iter().flat_map(|m| m.values())
        .any(|table| table.get("each").is_some_and(iteration::needs_order))
}

/// The precise numeric path is used only by an opted-in integer expression.
fn uses_integer(read: &Value) -> bool {
    uses_feature(read, |expr| expr.get("integer").is_some() || expr.get("value").is_some())
}

/// The encodings a contract declares, in the order they are tried: one name, or a list.
fn encodings(read: &Value) -> Vec<String> {
    match read.get("encoding") {
        None => vec!["utf-8".into()],
        Some(Value::String(one)) => vec![one.clone()],
        Some(Value::Sequence(many)) => many.iter().map(|e| e.as_str().unwrap_or_default().to_string()).collect(),
        Some(_) => Vec::new(),
    }
}

fn setting<'a>(value: &'a Value, name: &str) -> Option<&'a str> {
    value.get(name).and_then(Value::as_str)
}

fn uses_python_text(read: &Value) -> bool {
    uses_feature(read, |expr| ["text", "date"].iter().any(|name| expr.get(*name).is_some_and(|args| setting(args, "coerce") == Some("python"))))
}

/// A table that declares a key holds each key once in one source extract. The refusal names the table and the key
/// columns, never a value. Only kept rows count: a row its checks set aside is not in the table.
fn check_key(name: &str, table: &Value, rows: &[Row]) -> Result<(), Rejected> {
    let Some(columns) = table.get("key").and_then(Value::as_sequence) else { return Ok(()) };
    let columns: Vec<&str> = columns.iter().filter_map(Value::as_str).collect();
    let mut seen = std::collections::HashSet::with_capacity(rows.len());
    for row in rows {
        let key: Vec<String> = columns.iter().map(|c| format!("{:?}", row.get(*c))).collect();
        if !seen.insert(key) {
            return Err(Rejected::new("repeated_key", format!("{name}: key [{}] repeats", columns.join(", "))));
        }
    }
    Ok(())
}

fn validate_coerce(args: &Value) -> Result<(), String> {
    if args.get("coerce").is_some_and(|value| !matches!(value.as_str(), Some("scalar" | "python"))) {
        return Err("coerce is scalar or python".into());
    }
    Ok(())
}

/// Everything a contract names must exist now, not partway through a read.
fn validate(read: &Value, steps: &Steps) -> Result<(), String> {
    context::validate(read)?;
    lookup_sets::validate(read)?;
    reference::validate(read)?;
    let format = setting(read, "format").ok_or("read.format is missing")?;
    if !FORMATS.contains(&format) {
        return Err(format!("format {format} is not read"));
    }
    if uses_feature(read, |expr| expr.get("value").is_some()) && !matches!(format, "json" | "jsonl") {
        return Err("value requires JSON or JSON Lines".into());
    }
    if uses_python_text(read) && !matches!(format, "json" | "jsonl") {
        return Err("Python text coercion requires JSON or JSON Lines".into());
    }
    for name in ["root", "namespace"] {
        if read.get(name).is_some_and(|value| value.as_str().is_none()) {
            return Err(format!("read.{name} must be text"));
        }
    }
    if let Some(retry) = read.get("on_parse_error") {
        if retry.as_str() != Some("retry_without_control_chars") || format != "xml" {
            return Err("on_parse_error is retry_without_control_chars for XML only".into());
        }
    }
    if let Some(choice) = read.get("on_wrong_width") {
        if choice.as_str() != Some("set_aside") || !matches!(format, "csv" | "tsv") {
            return Err("on_wrong_width is set_aside for CSV or TSV only".into());
        }
    }
    if let Some(limits) = read.get("limits") {
        let limits = limits.as_mapping().ok_or("read.limits must be a mapping")?;
        for (name, value) in limits {
            if !matches!(name.as_str(), Some("max_bytes" | "max_member_bytes" | "max_records"))
                || !value.as_u64().is_some_and(|n| n > 0 && n <= usize::MAX as u64) {
                return Err("limits name positive integer max_bytes, max_member_bytes or max_records".into());
            }
        }
    }
    if read.get("require").is_some_and(|value| value.as_sequence().is_none()) {
        return Err("read.require must be a list".into());
    }
    if let Some(assertions) = read.get("assertions") {
        let assertions = assertions.as_sequence().filter(|s| s.len() <= 32).ok_or("read.assertions is a list of at most 32 assertions")?;
        for assertion in assertions {
            let args = assertion.as_mapping().filter(|m| m.len() == 2).ok_or("a document assertion names test and reason only")?;
            if args.keys().any(|k| !matches!(k.as_str(), Some("test" | "reason"))) {
                return Err("a document assertion names test and reason only".into());
            }
            if !setting(assertion, "reason").is_some_and(|s| !s.is_empty() && s.len() <= 4096) {
                return Err("an assertion reason is nonempty text of at most 4096 bytes".into());
            }
            validate_expr(assertion.get("test").ok_or("an assertion names no test")?, steps)?;
        }
    }
    if let Some(container) = read.get("container") {
        match container.as_str() {
            Some("zip") => {}
            // An SGML submission's document is read as XML.
            Some("sgml") if format == "xml" => {}
            Some("sgml") => return Err("container sgml holds an XML document: it needs format xml".into()),
            _ => return Err(format!("container {container:?} is not read")),
        }
    }
    // An SGML submission names the tags its envelope opens with: the file's and its header block's.
    let tag = |name: &str| setting(&read["envelope"], name)
        .is_some_and(|t| (1..=64).contains(&t.len()) && t.bytes().all(|b| b.is_ascii_uppercase() || b.is_ascii_digit() || b == b'-'));
    let envelope = read.get("envelope");
    if (setting(read, "container") == Some("sgml")) != envelope.is_some()
        || envelope.is_some_and(|e| e.as_mapping().is_none_or(|m| m.len() != 2) || !tag("start") || !tag("header"))
    {
        return Err("container sgml names its envelope, {start, header}: the tags (capitals, digits, hyphens) its file and header block open with".into());
    }
    if let Some(optional) = read.get("optional") {
        if optional.as_bool().is_none() || setting(read, "container") != Some("zip") || read.get("member").is_none() {
            return Err("read.optional is true or false, for a ZIP member chosen by name".into());
        }
    }
    if let Some(member) = read.get("member") {
        if !matches!(setting(read, "container"), Some("zip" | "sgml")) {
            return Err("read.member chooses a ZIP member or an SGML document: it needs container zip or sgml".into());
        }
        if !member.as_str().is_some_and(|m| !m.is_empty() && m.len() <= 256) {
            return Err("read.member is a member name pattern of 1 to 256 bytes".into());
        }
    }
    if read.get("encoding").is_some() {
        let named = encodings(read);
        let fits = !named.is_empty() && named.len() <= 2 && named.iter().all(|e| formats::ENCODINGS.contains(&e.as_str()))
            && (named.len() == 1 || (named[0] == "utf-8" && named[1] != "utf-8"));
        if !fits || !matches!(format, "csv" | "tsv" | "html") {
            return Err(format!(
                "read.encoding is one of {:?}, or [utf-8, <another>] (UTF-8 when the bytes are UTF-8), for CSV, TSV or HTML",
                formats::ENCODINGS
            ));
        }
    }
    for path in read.get("require").and_then(Value::as_sequence).into_iter().flatten() {
        check_path(path.as_str().ok_or("a required path is not a string")?)?;
    }
    if let Some(rule) = read.get("record_count") {
        check_path(setting(rule, "path").ok_or("record_count names no path")?)?;
        setting(rule, "table").ok_or("record_count names no table")?;
    }
    let tables = read.get("tables").and_then(Value::as_mapping).ok_or("read.tables is missing")?;
    if let Some(rule) = read.get("record_count") {
        let name = setting(rule, "table").ok_or("record_count names no table")?;
        if !tables.contains_key(Value::String(name.into())) {
            return Err(format!("record_count names unknown table {name}"));
        }
    }
    for (name, table) in tables {
        if let Some(each) = table.get("each") {
            if each.is_mapping() {
                iteration::validate(each, format, steps, 0)?;
            } else if each.as_str().is_none() {
                return Err("table.each must be text or one iteration call".into());
            }
        }
        if let Some(select) = table.get("select") { validate_expr(select, steps)?; }
        if table.get("ordinal").is_some_and(|v| !matches!(v.as_str(), Some("source" | "selected"))) { return Err("table.ordinal is source or selected".into()); }
        if table.get("checks").is_some() {
            return Err("a table lists its DQ checks under dq_checks".into());
        }
        if table.get("dq_checks").is_some_and(|value| value.as_sequence().is_none()) {
            return Err("table.dq_checks must be a list".into());
        }
        if let Some(each) = setting(table, "each") {
            check_path(each)?;
        }
        let name = name.as_str().ok_or("a table name is not a string")?;
        let columns = table.get("columns").and_then(Value::as_mapping).ok_or(format!("{name}: columns are missing"))?;
        for (column, expr) in columns {
            column.as_str().ok_or("a column name is not a string")?;
            validate_expr(expr, steps)?;
        }
        let known = |column: &str| columns.contains_key(Value::String(column.into()));
        if let Some(key) = table.get("key") {
            let parts = key.as_sequence().ok_or(format!("{name}: key is a list of columns"))?;
            if parts.is_empty() { return Err(format!("{name}: key names no column")); }
            for part in parts {
                let column = part.as_str().ok_or(format!("{name}: key is a list of columns"))?;
                if !known(column) { return Err(format!("{name}: key names unknown column {column}")); }
            }
        }
        for check in table.get("dq_checks").and_then(Value::as_sequence).into_iter().flatten() {
            let kind = setting(check, "check").ok_or("a check has no check")?;
            if !CHECKS.contains(&kind) {
                return Err(format!("check {kind} is not known"));
            }
            if !matches!(setting(check, "on_fail"), Some("defer" | "reject")) {
                return Err(format!("check {kind}: on_fail is defer or reject"));
            }
            if kind == "identifier" {
                identifier_declaration(check)?;
            } else if setting(check, "reason").is_none() {
                return Err(format!("check {kind} names no reason"));
            }
            if let Some(when) = check.get("when") {
                if setting(when, "column").or(setting(when, "path")).is_none() || when.get("equals").is_none() {
                    return Err(format!("check {kind}: when names a column or path and equals"));
                }
            }
            for path in [Some(check), check.get("when")].into_iter().flatten().filter_map(|c| setting(c, "path")) {
                check_path(path)?;
            }
            let when_column = check.get("when").and_then(|w| setting(w, "column"));
            for column in [setting(check, "column"), setting(check, "until"), when_column].into_iter().flatten() {
                if !known(column) {
                    return Err(format!("check {kind}: {column} is not a column of {name}"));
                }
            }
            let subject = setting(check, "column").or(setting(check, "path"));
            let complete = match kind {
                "in_set" => subject.is_some() && check.get("values").and_then(Value::as_sequence).is_some(),
                "in_lookup" => {
                    let named = read.get("lookup_sets").and_then(|sets| sets.get(setting(check, "lookup").unwrap_or_default()));
                    if named.and_then(|spec| spec.get("pairs")).is_some() {
                        return Err("check in_lookup needs a membership set, not a pair set".into());
                    }
                    subject.is_some() && setting(check, "lookup").is_some()
                }
                "count" => setting(check, "path").is_some() && check.get("equals").and_then(Value::as_u64).is_some(),
                "before" => setting(check, "column").is_some() && setting(check, "until").is_some(),
                _ => subject.is_some(),
            };
            if !complete {
                return Err(format!("check {kind} is missing an argument"));
            }
        }
    }
    Ok(())
}

fn validate_expr(expr: &Value, steps: &Steps) -> Result<(), String> {
    let map = expr.as_mapping().filter(|m| m.len() == 1).ok_or("a column expression must be exactly one call")?;
    let (name, args) = map.iter().next().unwrap();
    let name = name.as_str().ok_or("a primitive name is not a string")?;
    if !PRIMITIVES.contains(&name) {
        return Err(format!("primitive {name} is not known"));
    }
    match name {
        "sequence" | "concat" => {
            let values = args.as_sequence().filter(|v| v.len() <= 128).ok_or(format!("{name} has at most 128 expressions"))?;
            for value in values { validate_expr(value, steps)?; }
        }
        "project" => {
            let map = args.as_mapping().filter(|m| m.len() == 2).ok_or("project requires value and then")?;
            if map.keys().any(|k| !matches!(k.as_str(), Some("value" | "then"))) { return Err("project requires value and then only".into()); }
            validate_expr(&args["value"], steps)?;
            validate_expr(&args["then"], steps)?;
        }
        "recover" => {
            let map = args.as_mapping().filter(|m| m.len() == 3).ok_or("recover requires value, codes and fallback")?;
            if map.keys().any(|k| !matches!(k.as_str(), Some("value" | "codes" | "fallback"))) { return Err("recover has unknown arguments".into()); }
            let codes = args["codes"].as_sequence().filter(|v| !v.is_empty() && v.len() <= 2).ok_or("recover codes names data-shape refusals")?;
            if codes.iter().any(|v| !matches!(v.as_str(), Some("value_type" | "join_shape"))) { return Err("recover catches only value_type and join_shape".into()); }
            validate_expr(&args["value"], steps)?;
            validate_expr(&args["fallback"], steps)?;
        }
        "pluck" => {
            let map = args.as_mapping().filter(|m| m.len() == 2).ok_or("pluck requires value and fields")?;
            if map.keys().any(|k| !matches!(k.as_str(), Some("value" | "fields"))) {
                return Err("pluck requires value and fields only".into());
            }
            validate_expr(&args["value"], steps)?;
            args.get("fields").and_then(Value::as_sequence)
                .filter(|f| (1..=16).contains(&f.len()) && f.iter().all(|n| n.as_str().is_some_and(|n| !n.is_empty()))
                    && f.iter().collect::<std::collections::HashSet<_>>().len() == f.len())
                .ok_or("pluck fields are 1 to 16 different names")?;
        }
        "transform" => {
            let map = args.as_mapping().filter(|m| m.len() == 2).ok_or("transform requires value and transforms")?;
            if map.keys().any(|k| !matches!(k.as_str(), Some("value" | "transforms"))) { return Err("transform requires value and transforms only".into()); }
            validate_expr(&args["value"], steps)?;
            text_transform::Recipe::compile(&args["transforms"])?;
        }
        "equal" | "overlap" | "contains" => {
            let map = args.as_mapping().filter(|m| m.len() == 2)
                .ok_or(format!("{name} requires left and right expressions"))?;
            if map.keys().any(|k| !matches!(k.as_str(), Some("left" | "right"))) {
                return Err(format!("{name} requires only left and right expressions"));
            }
            for key in ["left", "right"] {
                validate_expr(args.get(key).ok_or(format!("{name} requires left and right expressions"))?, steps)?;
            }
        }
        "test" => predicate::validate(args)?,
        "join" => join::validate(args)?,
        "steps" => {
            for step in args.as_sequence().ok_or("steps must be a list")? {
                validate_expr(step, steps)?;
            }
        }
        "custom" => {
            let step = setting(args, "step").ok_or("custom names no step")?;
            if !steps.contains_key(step) {
                return Err(format!("no value step {step}"));
            }
            let inputs = args.get("inputs").and_then(Value::as_mapping);
            if inputs.is_some_and(|i| i.len() != 1) {
                return Err(format!("step {step} is called with one input"));
            }
            for (_, input) in inputs.into_iter().flatten() {
                validate_expr(input, steps)?;
            }
        }
        "found" | "first_found" => {
            let map = args.as_mapping().ok_or(format!("{name} takes a mapping"))?;
            let allowed: &[&str] = if name == "found" { &["path", "from", "transforms"] } else { &["path", "from", "transforms", "within"] };
            if map.keys().any(|k| !k.as_str().is_some_and(|k| allowed.contains(&k))) { return Err(format!("{name} has an unknown argument")); }
            if args.get("from").is_some_and(|v| !matches!(v.as_str(), Some("document" | "item"))) { return Err(format!("{name} from is document or item")); }
            check_path(setting(args, "path").ok_or(format!("{name} names no path"))?)?;
            if args.get("transforms").and_then(Value::as_sequence).is_none() { return Err(format!("{name} requires transforms")); }
            if args.get("within").is_some_and(|v| !v.as_u64().is_some_and(|n| (1..=10_000).contains(&n))) {
                return Err("first_found within is 1 to 10000".into());
            }
        }
        "text" => {
            validate_coerce(args)?;
            if args.get("case").is_some_and(|v| !matches!(v.as_str(), Some("upper" | "lower" | "preserve"))) {
                return Err("text case is upper, lower or preserve".into());
            }
            let path = setting(args, "path").ok_or("text names no path")?;
            // `member` reads the record's one key whose name is exactly this path (a CSV header with a dot in it).
            if args.get("path_mode").is_some_and(|v| !matches!(v.as_str(), Some("tree" | "literal" | "member"))) {
                return Err("text path_mode is tree, literal or member".into());
            }
            if setting(args, "path_mode") != Some("member") {
                check_path(path)?;
            }
            if let Some(values) = args.get("null_if") {
                let values = values.as_sequence().ok_or("text null_if must be a list")?;
                if values.iter().any(|value| value.as_str().is_none()) {
                    return Err("text null_if entries must be strings".into());
                }
            }
            if args.get("trim").is_some_and(|value| value.as_bool().is_none()) {
                return Err("text trim must be a boolean".into());
            }
            if args.get("ignore_case").is_some_and(|value| value.as_bool().is_none()) {
                return Err("text ignore_case must be a boolean".into());
            }
            if args.get("ignore_case").is_some() && args.get("null_if").is_none() {
                return Err("text ignore_case requires null_if".into());
            }
        }
        "coalesce" => {
            let map = args.as_mapping().filter(|m| m.len() == 2).ok_or("coalesce requires values and skip only")?;
            let values = map.get(Value::String("values".into())).and_then(Value::as_sequence)
                .filter(|v| !v.is_empty() && v.len() <= 16).ok_or("coalesce values has 1..16 expressions")?;
            if !matches!(setting(args, "skip"), Some("null" | "falsey")) { return Err("coalesce skip is quoted null or falsey".into()); }
            for value in values { validate_expr(value, steps)?; }
        }
        "choose" => {
            let map = args.as_mapping().filter(|m| m.len() == 3).ok_or("choose requires condition, then and else only")?;
            for key in ["condition", "then", "else"] {
                validate_expr(map.get(Value::String(key.into())).ok_or("choose requires condition, then and else")?, steps)?;
            }
        }
        "object" => {
            let args = args.as_mapping().filter(|m| !m.is_empty() && m.len() <= 4).ok_or("object requires fields with optional base and null policies")?;
            if args.keys().any(|k| !matches!(k.as_str(),Some("fields" | "base" | "omit_nulls" | "null_if_empty"))) { return Err("object has an unknown argument".into()); }
            for key in ["omit_nulls", "null_if_empty"] {
                if args.get(Value::String(key.into())).is_some_and(|v| v.as_bool().is_none()) { return Err("object null policies are booleans".into()); }
            }
            if let Some(base) = args.get(Value::String("base".into())) { validate_expr(base,steps)?; }
            let fields = args.get(Value::String("fields".into())).and_then(Value::as_mapping)
                .filter(|m| m.len() <= 128).ok_or("object fields is a mapping of at most 128 entries")?;
            for (name, expr) in fields {
                if !name.as_str().is_some_and(|name| !name.is_empty() && name.len() <= 128) {
                    return Err("object field names are nonempty text of at most 128 bytes".into());
                }
                validate_expr(expr, steps)?;
            }
        }
        "value" => value::validate(args)?,
        "member" => {
            lookup_sets::validate_call(args)?;
            validate_expr(&args["key"], steps)?;
        }
        "member_value" => {
            lookup_sets::validate_value_call(args)?;
            validate_expr(&args["key"], steps)?;
        }
        "lookup" => {
            reference::validate_call(args)?;
            validate_expr(&args["key"], steps)?;
        }
        "integer" => {
            check_path(setting(args, "path").ok_or("integer names no path")?)?;
            integer::validate(args)?;
        }
        "number" => check_path(setting(args, "path").ok_or("number names no path")?)?,
        "date" => {
            validate_coerce(args)?;
            check_path(setting(args, "path").ok_or("date names no path")?)?;
            let kind = setting(args, "kind").unwrap_or("instant");
            if !matches!(kind, "instant" | "calendar") || args.get("kind").is_some_and(|v| v.as_str().is_none()) {
                return Err("date kind must be instant or calendar".into());
            }
            if let Some(suffix) = args.get("basic_suffix") {
                if kind != "calendar" || !matches!(suffix.as_str(), Some("reject" | "ignore")) {
                    return Err("date basic_suffix requires calendar and reject or ignore".into());
                }
            }
            if let Some(prefix) = args.get("prefix_length") {
                if kind != "calendar" || !prefix.as_u64().is_some_and(|n| (1..=32).contains(&n)) {
                    return Err("date prefix_length requires calendar and an integer 1..32".into());
                }
            }
            if let Some(format) = args.get("format") {
                let formats = date_formats(format);
                if kind != "calendar" || formats.is_empty() || !formats.iter().all(|f| declared_date_shape(f))
                    || args.get("basic_suffix").is_some()
                {
                    return Err("date format requires calendar, no basic_suffix, and a day, a month and a year".into());
                }
            }
            if let Some(stands) = args.get("null_if") {
                if kind != "calendar" || !stands.as_sequence().is_some_and(|v| v.iter().all(|s| s.as_str().is_some())) {
                    return Err("date null_if requires calendar and a list of strings".into());
                }
            }
            if let Some(policy) = args.get("on_invalid") {
                if kind != "calendar" || !(policy.is_null() || matches!(policy.as_str(), Some("error" | "null"))) {
                    return Err("date on_invalid requires calendar and error or null".into());
                }
            }
        }
        _ => {}
    }
    Ok(())
}

/// One record being read: its columns, worked out once each, when a check or
/// the row first needs them, so checks run in the order the rules file gives.
struct Record<'a> {
    engine: &'a Engine,
    context: &'a Row,
    lookups: &'a Lookups,
    document: &'a El,
    item: &'a El,
    ordinal: i64,
    column_ordinal: i64,
    table: &'a Value,
    values: Row,
}

impl Record<'_> {
    fn column(&mut self, name: &str) -> Result<Val, Rejected> {
        if let Some(value) = self.values.get(name) {
            return Ok(value.clone());
        }
        let expr = self.table.get("columns").and_then(|c| c.get(name)).ok_or_else(|| contract_error(name))?;
        let value = eval(self.engine, self.context, self.lookups, self.document, self.item, self.column_ordinal, expr)?;
        self.values.insert(name.to_string(), value.clone());
        Ok(value)
    }

    fn subject(&mut self, check: &Value) -> Result<Val, Rejected> {
        if let Some(column) = setting(check, "column") {
            return self.column(column);
        }
        Ok(match lookup(self.item, setting(check, "path").unwrap_or_default())? {
            Found::Text(text, _, _) => Val::Str(text.trim().to_string()),
            Found::Missing => Val::Null,
            Found::El(_) | Found::List(_) => Val::Str(String::new()),
        })
    }

    /// The reason the first failing check gives, if it defers; an error if
    /// it rejects the artifact.
    fn failed_check(&mut self, lookups: &Lookups) -> Result<Option<String>, Rejected> {
        let table = self.table;
        for check in table.get("dq_checks").and_then(Value::as_sequence).into_iter().flatten() {
            if let Some(when) = check.get("when") {
                if as_text(&self.subject(when)?) != as_text(&yaml_val(when.get("equals"))) {
                    continue;
                }
            }
            let kind = setting(check, "check").unwrap_or_default();
            let refusal: Option<String>;
            let failure = match kind {
                "identifier" => {
                    let value = match self.subject(check)? {
                        Val::Null => serde_json::Value::Null,
                        other => serde_json::Value::String(as_text(&other).unwrap_or_default()),
                    };
                    let declared = identifier_declaration(check).map_err(contract_error)?;
                    refusal = declared.format(&value).err();
                    refusal.as_deref()
                }
                "count" => {
                    let path = setting(check, "path").unwrap_or_default();
                    let found = match lookup(self.item, path)? {
                        Found::Missing => 0,
                        Found::List(rows) => rows.len() as u64,
                        Found::El(_) | Found::Text(_, _, _) => 1,
                    };
                    (Some(found) != check.get("equals").and_then(Value::as_u64)).then_some("")
                }
                "absent" => {
                    let present = match setting(check, "column") {
                        Some(_) => self.subject(check)? != Val::Null,
                        None => !matches!(lookup(self.item, setting(check, "path").unwrap_or_default())?, Found::Missing),
                    };
                    present.then_some("")
                }
                "before" => {
                    let start = self.column(setting(check, "column").unwrap_or_default())?;
                    let until = self.column(setting(check, "until").unwrap_or_default())?;
                    match (start, until) {
                        (Val::Str(a), Val::Str(b)) => (instant(&a)? >= instant(&b)?).then_some(""),
                        _ => None,
                    }
                }
                "required" | "in_set" | "in_lookup" => {
                    let text = as_text(&self.subject(check)?);
                    let held = match kind {
                        "required" => text.is_some(),
                        "in_set" => text.is_some_and(|t| {
                            check
                                .get("values")
                                .and_then(Value::as_sequence)
                                .into_iter()
                                .flatten()
                                .any(|v| as_text(&yaml_val(Some(v))).as_deref() == Some(t.as_str()))
                        }),
                        _ => {
                            let name = setting(check, "lookup").unwrap_or_default();
                            let set = lookups
                                .get(name)
                                .ok_or_else(|| Rejected::new("missing_lookup", format!("the caller gave no {name}")))?;
                            match text { Some(t) => set.contains(&t)?, None => false }
                        }
                    };
                    (!held).then_some("")
                }
                other => return Err(contract_error(format!("check {other} is not known"))),
            };
            let Some(own) = failure else { continue };
            let reason = setting(check, "reason").unwrap_or(own).to_string();
            if setting(check, "on_fail") == Some("reject") {
                return Err(Rejected::new("check_failed", format!("record {} of the table: {reason}", self.ordinal)));
            }
            return Ok(Some(reason));
        }
        Ok(None)
    }
}

/// The declared identifier type an `identifier` check names, which the caller attaches as `declaration`.
fn identifier_declaration(check: &Value) -> Result<std::sync::Arc<identifier_types::Declared>, String> {
    let name = setting(check, "identifier").ok_or("check identifier names its identifier")?;
    let declaration = check.get("declaration").ok_or(format!("check identifier: no declaration of {name}"))?;
    let declaration = serde_json::to_value(declaration).map_err(|e| e.to_string())?;
    identifier_types::declared(&declaration)
}

fn instant(text: &str) -> Result<DateTime<Utc>, Rejected> {
    DateTime::parse_from_rfc3339(text.trim())
        .map(|t| t.with_timezone(&Utc))
        .map_err(|e| Rejected::new("invalid_value", format!("{text} is not a date with a time zone: {e}")))
}

fn date_formats(format: &Value) -> Vec<&str> {
    match format {
        Value::String(one) => vec![one],
        Value::Sequence(many) if many.iter().all(|f| f.as_str().is_some()) => many.iter().filter_map(Value::as_str).collect(),
        _ => Vec::new(),
    }
}

/// A day, a month and a year, and only specifiers whose value is kept in what is returned.
fn declared_date_shape(format: &str) -> bool {
    let bare = format.replace(".%f", "");
    let specifiers: Vec<char> = bare.split('%').skip(1).filter_map(|part| part.chars().next()).collect();
    specifiers.iter().all(|c| "YymbBdHIMSpz".contains(*c))
        && specifiers.iter().any(|c| "Yy".contains(*c))
        && specifiers.contains(&'d')
        && specifiers.iter().any(|c| "mbB".contains(*c))
}

/// A value read in one declared format: a date, or a date and time with its fraction and time zone kept.
fn declared_date(text: &str, format: &str) -> Option<String> {
    let format = format.replace(".%f", "%.f");
    let real = |year: i32| (1000..=9999).contains(&year); // `%Y` would read `26` as the year 26
    if format.contains("%z") {
        let text = text.strip_suffix('Z').map_or_else(|| text.to_string(), |local| format!("{local}+00:00"));
        let at = DateTime::parse_from_str(&text, &format).ok().filter(|at| real(chrono::Datelike::year(at)))?;
        Some(at.format("%Y-%m-%dT%H:%M:%S%.f%:z").to_string())
    } else if format.contains("%H") || format.contains("%I") {
        let at = NaiveDateTime::parse_from_str(text, &format).ok().filter(|at| real(chrono::Datelike::year(at)))?;
        Some(at.format("%Y-%m-%dT%H:%M:%S%.f").to_string())
    } else {
        let date = NaiveDate::parse_from_str(text, &format).ok().filter(|date| real(chrono::Datelike::year(date)))?;
        Some(date.format("%Y-%m-%d").to_string())
    }
}

/// ISO calendar dates accepted by Python date.fromisoformat, including
/// basic and week dates. No whitespace trimming or timezone interpretation.
fn calendar_date(text: &str, args: &Value) -> Result<Val, Rejected> {
    let prefix = args.get("prefix_length").and_then(Value::as_u64);
    let text: String = match prefix {
        Some(count) => text.chars().take(count as usize).collect(),
        None => text.to_string(),
    };
    // Python 3.12 accepts a ten-character input with an eight-character
    // basic calendar/week date followed by two ignored characters. This
    // compatibility exception must be declared; strict ISO is the default.
    let text = if setting(args, "basic_suffix") == Some("ignore") && text.is_ascii() && text.len() == 10 {
        let basic: String = text.chars().take(8).collect();
        let bytes = basic.as_bytes();
        if bytes.len() == 8 && (bytes.iter().all(u8::is_ascii_digit)
            || (bytes[4] == b'W' && bytes.iter().enumerate().all(|(i, b)| i == 4 || b.is_ascii_digit()))) {
            basic
        } else { text }
    } else { text };
    let shaped = match text.as_bytes() {
        bytes if bytes.len() == 10 && bytes[4] == b'-' && bytes[7] == b'-'
            && bytes.iter().enumerate().all(|(i, b)| i == 4 || i == 7 || b.is_ascii_digit()) => Some("%Y-%m-%d"),
        bytes if bytes.len() == 8 && bytes.iter().all(u8::is_ascii_digit) => Some("%Y%m%d"),
        bytes if bytes.len() == 10 && bytes[4..6] == *b"-W" && bytes[8] == b'-'
            && bytes.iter().enumerate().all(|(i, b)| (4..=5).contains(&i) || i == 8 || b.is_ascii_digit()) => Some("%G-W%V-%u"),
        bytes if bytes.len() == 8 && bytes[4] == b'W'
            && bytes.iter().enumerate().all(|(i, b)| i == 4 || b.is_ascii_digit()) => Some("%GW%V%u"),
        _ => None,
    };
    if let Some(format) = args.get("format") {
        let text = text.trim();
        let stands = args.get("null_if").and_then(Value::as_sequence);
        if text.is_empty() || stands.is_some_and(|v| v.iter().any(|s| s.as_str() == Some(text))) {
            return Ok(yaml_val(args.get("default")));
        }
        return match date_formats(format).iter().find_map(|f| declared_date(text, f)) {
            Some(read) => Ok(Val::Str(read)),
            None if args.get("on_invalid").is_some_and(|v| v.is_null() || v.as_str() == Some("null")) => Ok(Val::Null),
            None => Err(Rejected::new("invalid_value", "not a date in a declared shape")),
        };
    }
    let parsed = if let Some(format) = shaped {
        NaiveDate::parse_from_str(&text, format).ok()
    } else if text.len() == 8 && text.as_bytes()[4..6] == *b"-W"
        && text.bytes().enumerate().all(|(i, b)| (4..=5).contains(&i) || b.is_ascii_digit()) {
        NaiveDate::parse_from_str(&format!("{text}-1"), "%G-W%V-%u").ok()
    } else if text.len() == 7 && text.as_bytes()[4] == b'W'
        && text.bytes().enumerate().all(|(i, b)| i == 4 || b.is_ascii_digit()) {
        NaiveDate::parse_from_str(&format!("{text}1"), "%GW%V%u").ok()
    } else {
        None
    };
    match parsed.filter(|date| chrono::Datelike::year(date) >= 1 && chrono::Datelike::year(date) <= 9999) {
        Some(date) => Ok(Val::Str(date.format("%Y-%m-%d").to_string())),
        None if args.get("on_invalid").is_some_and(|v| v.is_null() || v.as_str() == Some("null")) => Ok(Val::Null),
        None => Err(Rejected::new("invalid_value", "not an ISO calendar date")),
    }
}

/// A value as text, for comparing it with the text a rules file lists: a
/// whole number reads `1`, not `1.0`; null and an empty string are no value.
fn as_text(value: &Val) -> Option<String> {
    match value {
        Val::Null => None,
        Val::Str(text) if text.is_empty() => None,
        Val::Str(text) => Some(text.clone()),
        Val::Int(i) => Some(i.to_string()),
        Val::UInt(i) => Some(i.to_string()),
        Val::List(_) | Val::Map(_) => None,
        Val::Bool(b) => Some(b.to_string()),
        Val::Float(f) if f.fract() == 0.0 && f.abs() < 1e15 => Some(format!("{}", *f as i64)),
        Val::Float(f) => Some(f.to_string()),
    }
}

fn items_of<'a>(document: &'a El, each: &str) -> Result<Vec<&'a El>, Rejected> {
    if each == "." {
        return Ok(vec![document]);
    }
    match lookup(document, each)? {
        Found::El(el) => Ok(vec![el]),
        Found::List(rows) => Ok(rows),
        Found::Missing => Ok(Vec::new()),
        Found::Text(_, _, _) => Err(Rejected::new("invalid_path", format!("each {each} landed on text"))),
    }
}

enum Found<'a> {
    Missing,
    El(&'a El),
    List(Vec<&'a El>),
    Text(String, ScalarKind, Option<&'a str>),
}

fn lookup<'a>(start: &'a El, path: &str) -> Result<Found<'a>, Rejected> {
    lookup_value(start, path, false)
}

/// Existing text readers treat an empty array as absent. Integer conversion
/// retains it as a structured value so its explicit invalid policy applies.
fn lookup_value<'a>(start: &'a El, path: &str, keep_empty_arrays: bool) -> Result<Found<'a>, Rejected> {
    lookup_inner(start, path, keep_empty_arrays, false, false)
}

pub(crate) fn lookup_shape<'a>(start: &'a El, path: &str) -> Result<Found<'a>, Rejected> {
    lookup_inner(start, path, true, true, false)
}

pub(crate) fn lookup_literal<'a>(start: &'a El, path: &str) -> Result<Found<'a>, Rejected> {
    lookup_inner(start, path, true, true, true)
}

fn lookup_inner<'a>(start: &'a El, path: &str, keep_empty_arrays: bool, keep_null: bool, literal: bool) -> Result<Found<'a>, Rejected> {
    if path == "." {
        return Ok(Found::El(start));
    }
    let mut current = Found::El(start);
    for (index, segment) in segments(path).iter().enumerate() {
        let (key, filter) = match segment.split_once('[') {
            Some((key, rest)) => (key, rest.strip_suffix(']').and_then(|f| f.split_once('='))),
            None => (segment.as_str(), None),
        };
        current = match current {
            Found::List(_) if literal => Found::Missing,
            Found::List(_) => {
                return Err(Rejected::new(
                    "repeated_path",
                    format!("path {path} crosses a repeating group at segment {index}; use each"),
                ));
            }
            Found::Missing => Found::Missing,
            Found::Text(_, _, _) if key == "$" && !literal => current,
            Found::Text(_, _, _) => Found::Missing,
            Found::El(el) if literal && el.scalar => Found::Missing,
            Found::El(el) if key == "$" && !(keep_null && el.children.contains_key(key)) => el.text.clone().map_or(Found::Missing, |text| Found::Text(text, el.kind, el.exact_number.as_deref())),
            Found::El(el) if key.starts_with('@') && !(keep_null && el.children.contains_key(key)) => el.attrs.get(key).cloned().map_or(Found::Missing, |text| Found::Text(text, ScalarKind::Text, None)),
            Found::El(el) => {
                let rows: Vec<&El> = match el.children.get(key) {
                    None => Vec::new(),
                    Some(Child::One(child)) => vec![child],
                    Some(Child::Many(rows)) => rows.iter().collect(),
                };
                let rows = match filter {
                    // `Name[sub.path=VALUE]` keeps the ones whose value matches.
                    Some((sub, wanted)) => {
                        let mut kept = Vec::new();
                        for row in rows {
                            if matches!(lookup(row, sub)?, Found::Text(text, _, _) if text.trim() == wanted) {
                                kept.push(row);
                            }
                        }
                        kept
                    }
                    None => rows,
                };
                match (rows.len(), el.children.get(key), filter) {
                    (0, Some(Child::Many(_)), None) if keep_empty_arrays => Found::List(rows),
                    (0, _, _) => Found::Missing,
                    (_, Some(Child::Many(_)), None) => Found::List(rows),
                    (1, _, _) => Found::El(rows[0]),
                    _ => Found::List(rows),
                }
            }
        };
    }
    // A JSON scalar or a CSV cell is its value.
    Ok(match current {
        Found::El(el) if el.scalar && !(keep_null && el.text.is_none()) => el.text.clone().map_or(Found::Missing, |text| Found::Text(text, el.kind, el.exact_number.as_deref())),
        other => other,
    })
}

/// A path is dot-separated names; a name may carry one `[sub.path=VALUE]`
/// filter. Anything else is refused when the contract loads.
fn check_path(path: &str) -> Result<(), String> {
    if path == "." { return Ok(()) }
    for segment in segments(path) {
        let Some((name, rest)) = segment.split_once('[') else {
            if segment.is_empty() || segment.contains(']') {
                return Err(format!("path {path} has an empty or broken segment"));
            }
            continue;
        };
        let filter = rest.strip_suffix(']').and_then(|f| f.split_once('='));
        match filter {
            Some((sub, value)) if !name.is_empty() && !sub.is_empty() && !value.contains(['[', ']']) => check_path(sub)?,
            _ => return Err(format!("path {path}: a filter is written name[sub.path=VALUE]")),
        }
    }
    Ok(())
}

/// A path's segments, split on dots outside a `[filter]`.
fn segments(path: &str) -> Vec<String> {
    let mut out = vec![String::new()];
    let mut depth = 0;
    for c in path.chars() {
        match c {
            '[' => depth += 1,
            ']' => depth -= 1,
            '.' if depth == 0 => {
                out.push(String::new());
                continue;
            }
            _ => {}
        }
        out.last_mut().unwrap().push(c);
    }
    out
}

fn falsey(value: &Val) -> bool {
    match value {
        Val::Null => true,
        Val::Bool(v) => !v,
        Val::Int(v) => *v == 0,
        Val::UInt(v) => *v == 0,
        Val::Float(v) => *v == 0.0,
        Val::Str(v) => v.is_empty(),
        Val::List(v) => v.is_empty(),
        Val::Map(v) => v.is_empty(),
    }
}

fn projected_node(depth: usize, budget: &mut (usize, usize)) -> Result<(), Rejected> {
    budget.0 += 1;
    if depth > 64 || budget.0 > 100_000 || budget.1 > 1_048_576 {
        return Err(Rejected::new("projection_limit", "project exceeds depth, node or text budget"));
    }
    Ok(())
}

fn projected_tree(value: Val, depth: usize, budget: &mut (usize, usize)) -> Result<El, Rejected> {
    use tree::{Child, ScalarKind};
    projected_node(depth, budget)?;
    let scalar = |text: String, kind: ScalarKind, budget: &mut (usize, usize)| {
        budget.1 += text.len();
        El { exact_number: (kind == ScalarKind::Number).then(|| text.clone()), kind, ..El::scalar(Some(text)) }
    };
    let result = match value {
        Val::Null => El::scalar(None),
        Val::Str(value) => scalar(value, ScalarKind::Text, budget),
        Val::Bool(value) => scalar(value.to_string(), ScalarKind::Boolean, budget),
        Val::Int(value) => scalar(value.to_string(), ScalarKind::Number, budget),
        Val::UInt(value) => scalar(value.to_string(), ScalarKind::Number, budget),
        Val::Float(value) => scalar(format!("{value:?}"), ScalarKind::Number, budget),
        Val::List(values) => {
            let mut el = El { array: true, ..El::default() };
            let items = values.into_iter().map(|v| projected_tree(v, depth + 1, budget)).collect::<Result<Vec<_>, _>>()?;
            el.children.insert("item".into(), Child::Many(items));
            el
        }
        Val::Map(values) => {
            let mut el = El { json_keys: Some(values.keys().cloned().collect()), ..El::default() };
            for (key, value) in values {
                budget.1 += key.len();
                match value {
                    Val::Str(value) if key == "$" => { projected_node(depth + 1, budget)?; budget.1 += value.len(); el.text = Some(value); }
                    Val::Str(value) if key.starts_with('@') => { projected_node(depth + 1, budget)?; budget.1 += value.len(); el.attrs.insert(key, value); }
                    Val::List(values) => {
                        projected_node(depth + 1, budget)?;
                        let items = values.into_iter().map(|v| projected_tree(v, depth + 2, budget)).collect::<Result<Vec<_>, _>>()?;
                        el.children.insert(key, Child::Many(items));
                    }
                    value => { el.children.insert(key, Child::One(projected_tree(value, depth + 1, budget)?)); }
                }
            }
            el
        }
    };
    if budget.1 > 1_048_576 { return Err(Rejected::new("projection_limit", "project exceeds text budget")); }
    Ok(result)
}

fn eval(engine: &Engine, context: &Row, lookups: &Lookups, document: &El, item: &El, ordinal: i64, expr: &Value) -> Result<Val, Rejected> {
    let (name, args) = expr.as_mapping().and_then(|m| m.iter().next()).ok_or_else(|| contract_error("expression"))?;
    match name.as_str().unwrap_or_default() {
        "concat" => {
            // One text from its parts (ticket 94): text as it is, an integer in decimal;
            // a null part makes the whole null, so a key never loses a part.
            let mut out = String::new();
            for part in args.as_sequence().unwrap() {
                let text = match eval(engine, context, lookups, document, item, ordinal, part)? {
                    Val::Null => return Ok(Val::Null),
                    Val::Str(text) => text,
                    Val::Int(number) => number.to_string(),
                    Val::UInt(number) => number.to_string(),
                    _ => return Err(Rejected::new("value_type", "concat joins text and integers")),
                };
                if text.len() > (1024 * 1024usize).saturating_sub(out.len()) {
                    return Err(Rejected::new("concat_limit", "concat exceeds 1048576 bytes"));
                }
                out.push_str(&text);
            }
            Ok(Val::Str(out))
        }
        "sequence" => args.as_sequence().unwrap().iter().map(|value|
            eval(engine, context, lookups, document, item, ordinal, value)).collect::<Result<Vec<_>, _>>().map(Val::List),
        "project" => {
            let value = eval(engine, context, lookups, document, item, ordinal, &args["value"])?;
            let mut budget = (0usize, 0usize);
            let projected = projected_tree(value, 0, &mut budget)?;
            eval(engine, context, lookups, &projected, &projected, ordinal, &args["then"])
        }
        "pluck" => {
            // The named fields of each object in a list, as one list of text (ticket 95).
            let fields: Vec<&str> = args["fields"].as_sequence().unwrap().iter().filter_map(Value::as_str).collect();
            match eval(engine, context, lookups, document, item, ordinal, &args["value"])? {
                Val::Null => Ok(Val::Null),
                Val::List(items) => {
                    let mut out = Vec::new();
                    for item in items {
                        let Val::Map(object) = item else {
                            return Err(Rejected::new("value_type", "pluck reads a list of objects"));
                        };
                        for field in &fields {
                            match object.get(*field) {
                                None | Some(Val::Null) => {}
                                Some(Val::Str(text)) => out.push(Val::Str(text.clone())),
                                Some(_) => return Err(Rejected::new("value_type", "pluck takes text fields")),
                            }
                        }
                        if out.len() > 100_000 {
                            return Err(Rejected::new("pluck_limit", "pluck gives at most 100000 values"));
                        }
                    }
                    Ok(Val::List(out))
                }
                _ => Err(Rejected::new("value_type", "pluck reads a list of objects")),
            }
        }
        "recover" => match eval(engine, context, lookups, document, item, ordinal, &args["value"]) {
            Err(error) if args["codes"].as_sequence().unwrap().iter().any(|v| v.as_str() == Some(error.code.as_str())) =>
                eval(engine, context, lookups, document, item, ordinal, &args["fallback"]),
            result => result,
        },
        "transform" => match eval(engine, context, lookups, document, item, ordinal, &args["value"])? {
            Val::Null => Ok(Val::Null),
            Val::Str(value) => Ok(Val::Str(engine.text_recipe(&args["transforms"]).apply(value)?)),
            _ => Err(Rejected::new("value_type", "transform requires text or null")),
        },
        "equal" => {
            let left = eval(engine, context, lookups, document, item, ordinal, &args["left"])?;
            let right = eval(engine, context, lookups, document, item, ordinal, &args["right"])?;
            Ok(Val::Bool(left == right))
        }
        "contains" => {
            // Whether the left text holds the right one; null when either is null.
            let left = eval(engine, context, lookups, document, item, ordinal, &args["left"])?;
            let right = eval(engine, context, lookups, document, item, ordinal, &args["right"])?;
            match (left, right) {
                (Val::Null, _) | (_, Val::Null) => Ok(Val::Null),
                (Val::Str(left), Val::Str(right)) => Ok(Val::Bool(left.contains(&right))),
                _ => Err(Rejected::new("value_type", "contains compares two texts")),
            }
        }
        "overlap" => {
            // Two lists of text share a value (ticket 93); null when either is null.
            let texts = |value: Val| -> Result<Option<Vec<String>>, Rejected> {
                match value {
                    Val::Null => Ok(None),
                    Val::List(items) if items.iter().all(|item| matches!(item, Val::Str(_))) =>
                        Ok(Some(items.into_iter().filter_map(|item| match item { Val::Str(text) => Some(text), _ => None }).collect())),
                    _ => Err(Rejected::new("value_type", "overlap compares lists of text")),
                }
            };
            let left = texts(eval(engine, context, lookups, document, item, ordinal, &args["left"])?)?;
            let right = texts(eval(engine, context, lookups, document, item, ordinal, &args["right"])?)?;
            Ok(match (left, right) {
                (Some(left), Some(right)) => {
                    let left: std::collections::BTreeSet<_> = left.into_iter().collect();
                    Val::Bool(right.iter().any(|value| left.contains(value)))
                }
                _ => Val::Null,
            })
        }
        "member" => {
            let key = eval(engine, context, lookups, document, item, ordinal, &args["key"])?;
            lookup_sets::member(lookups, setting(args,"lookup").unwrap(), &key)
        }
        "member_value" => {
            let key = eval(engine, context, lookups, document, item, ordinal, &args["key"])?;
            lookup_sets::member_value(lookups, setting(args,"lookup").unwrap(), &key, setting(args,"on_many").unwrap())
        }
        "ordinal" => Ok(Val::Int(ordinal)),
        // Whether the text at a path, run through the transforms, is not empty.
        "found" => {
            let recipe = engine.text_recipe(&args["transforms"]);
            Ok(Val::Bool(match text_at(scope(document, item, args), args)? {
                Some(text) => !recipe.apply(text.trim().to_string())?.is_empty(),
                None => false,
            }))
        }
        // The first nonempty result of the transforms over the texts at a path, in order (at most `within`
        // of them): one value from many blocks of a page.
        "first_found" => {
            let recipe = engine.text_recipe(&args["transforms"]);
            let within = args.get("within").and_then(Value::as_u64).unwrap_or(10_000) as usize;
            let start = scope(document, item, args);
            let path = setting(args, "path").unwrap_or_default();
            let found = lookup(start, path)?;
            let texts: Vec<&str> = match &found {
                Found::List(rows) => rows.iter().filter_map(|el| el.text.as_deref()).collect(),
                Found::El(el) => el.text.as_deref().into_iter().collect(),
                Found::Text(text, _, _) => vec![text.as_str()],
                Found::Missing => Vec::new(),
            };
            for text in texts.into_iter().take(within) {
                let result = recipe.apply(text.trim().to_string())?;
                if !result.is_empty() { return Ok(Val::Str(result)); }
            }
            Ok(Val::Null)
        }
        "test" => predicate::read(if setting(args, "from") == Some("document") { document } else { item }, args),
        "context" => Ok(context.get(setting(args, "name").unwrap()).unwrap().clone()),
        "const" => Ok(yaml_val(args.get("value"))),
        "text" => {
            let trim = args.get("trim").and_then(Value::as_bool).unwrap_or(true);
            let value = match text_at(scope(document, item, args), args)? {
                Some(text) => Val::Str(if trim { text.trim().to_string() } else { text }),
                None => yaml_val(args.get("default")),
            };
            let value = match value {
                Val::Str(text) => Val::Str(match setting(args, "case").unwrap_or("preserve") {
                    "upper" => text.to_uppercase(), "lower" => text.to_lowercase(), _ => text,
                }),
                other => other,
            };
            let value = match (value, args.get("transforms")) {
                (Val::Str(text), Some(transforms)) => Val::Str(engine.text_recipe(transforms).apply(text)?),
                (other, _) => other,
            };
            let Val::Str(text) = &value else { return Ok(value) };
            let Some(null_if) = args.get("null_if").and_then(Value::as_sequence) else { return Ok(value) };
            let text = if trim { text.trim() } else { text.as_str() };
            let ignore_case = args.get("ignore_case").and_then(Value::as_bool).unwrap_or(false);
            let matches = null_if.iter().filter_map(Value::as_str).any(|token| {
                let token = if trim { token.trim() } else { token };
                if ignore_case { text.eq_ignore_ascii_case(token) } else { text == token }
            });
            Ok(if matches { Val::Null } else { Val::Str(text.to_string()) })
        }
        "coalesce" => {
            for expr in args["values"].as_sequence().unwrap() {
                let value = eval(engine, context, lookups, document, item, ordinal, expr)?;
                let skipped = if setting(args, "skip") == Some("null") { matches!(value, Val::Null) } else { falsey(&value) };
                if !skipped { return Ok(value); }
            }
            Ok(Val::Null)
        }
        "choose" => {
            let branch = match eval(engine, context, lookups, document, item, ordinal, &args["condition"])? {
                Val::Bool(true) => "then",
                Val::Bool(false) | Val::Null => "else",
                _ => return Err(Rejected::new("choose_condition", "choose condition must be boolean or null")),
            };
            eval(engine, context, lookups, document, item, ordinal, &args[branch])
        }
        "object" => {
            let mut fields = match args.get("base") {
                Some(base) => match eval(engine,context,lookups,document,item,ordinal,base)? {
                    Val::Map(fields) => fields,
                    _ => return Err(Rejected::new("object_base", "object base must be an object")),
                },
                None => BTreeMap::new(),
            };
            for (name, expr) in args["fields"].as_mapping().unwrap() {
                if fields.contains_key(name.as_str().unwrap()) {
                    return Err(Rejected::new("object_field_conflict", "object fields collide with base"));
                }
                let value = eval(engine, context, lookups, document, item, ordinal, expr)?;
                if value != Val::Null || args["omit_nulls"].as_bool() != Some(true) { fields.insert(name.as_str().unwrap().to_string(), value); }
            }
            if fields.is_empty() && args["null_if_empty"].as_bool() == Some(true) { Ok(Val::Null) } else { Ok(Val::Map(fields)) }
        }
        "value" => value::read(scope(document, item, args), args),
        "join" => join::read(scope(document, item, args), args, setting(&engine.read, "format") == Some("xml")),
        "lookup" => {
            let key = eval(engine, context, lookups, document, item, ordinal, &args["key"])?;
            reference::read(&engine.read, args, &key)
        }
        "integer" => match lookup_value(scope(document, item, args), setting(args, "path").unwrap_or_default(), true)? {
            Found::Missing => Ok(integer::default(args)),
            Found::Text(text, kind, exact) => integer::read(exact.unwrap_or(&text), kind, args),
            _ => integer::invalid(args),
        },
        "number" => {
            let default = yaml_val(args.get("default"));
            Ok(match text_at(scope(document, item, args), args)? {
                Some(text) if !text.trim().is_empty() => text.trim().parse::<f64>().map(Val::Float).unwrap_or(default),
                _ => default,
            })
        }
        "date" if setting(args, "kind") == Some("calendar") => match text_at(scope(document, item, args), args)? {
            Some(text) if !text.is_empty() => calendar_date(&text, args),
            _ => Ok(yaml_val(args.get("default"))),
        },
        "date" => match text_at(scope(document, item, args), args)? {
            Some(text) if !text.trim().is_empty() => {
                {
                // As Python's `isoformat`: seconds, or six fractional digits.
                let at = instant(&text)?;
                let digits = if at.timestamp_subsec_nanos() == 0 { SecondsFormat::Secs } else { SecondsFormat::Micros };
                Ok(Val::Str(at.to_rfc3339_opts(digits, false)))
            }
            }
            _ => Ok(yaml_val(args.get("default"))),
        },
        "steps" => {
            let mut value = Val::Null;
            for step in args.as_sequence().into_iter().flatten() {
                value = eval(engine, context, lookups, document, item, ordinal, step)?;
            }
            Ok(value)
        }
        "custom" => {
            let step = setting(args, "step").unwrap_or_default();
            let function = engine.steps.get(step).ok_or_else(|| contract_error(format!("no value step {step}")))?;
            let mut input = Val::Null;
            for (_, expr) in args.get("inputs").and_then(Value::as_mapping).into_iter().flatten() {
                input = eval(engine, context, lookups, document, item, ordinal, expr)?;
            }
            function(&input).map_err(|e| Rejected::new("step_failed", format!("step {step}: {e}")))
        }
        other => Err(contract_error(format!("primitive {other} is not known"))),
    }
}

fn scope<'a>(document: &'a El, item: &'a El, args: &Value) -> &'a El {
    if setting(args, "from") == Some("document") { document } else { item }
}

fn text_at(start: &El, args: &Value) -> Result<Option<String>, Rejected> {
    let path = setting(args, "path").unwrap_or_default();
    if setting(args, "path_mode") == Some("member") {
        return Ok(match start.children.get(path) {
            Some(tree::Child::One(el)) if el.scalar => el.text.clone(),
            _ => None,
        });
    }
    if setting(args, "coerce") == Some("python") {
        return match lookup_value(start, path, true)? {
            Found::Missing => Ok(None),
            Found::Text(text, kind, exact) => json_text::scalar(&text, kind, exact).map(Some),
            Found::El(el) => json_text::value(el),
            Found::List(rows) => json_text::list(rows).map(Some),
        };
    }
    match lookup(start, path)? {
        Found::Missing => Ok(None),
        Found::Text(text, _, _) => Ok(Some(text)),
        Found::El(_) | Found::List(_) => Err(Rejected::new("invalid_path", format!("path {path} does not end at a value"))),
    }
}

fn yaml_val(value: Option<&Value>) -> Val {
    match value {
        None | Some(Value::Null) => Val::Null,
        Some(Value::Bool(b)) => Val::Str(b.to_string()),
        Some(Value::Number(number)) => number
            .as_i64()
            .map(Val::Int)
            .or_else(|| number.as_f64().map(Val::Float))
            .unwrap_or(Val::Null),
        Some(Value::String(text)) => Val::Str(text.clone()),
        Some(_) => Val::Null,
    }
}

#[cfg(test)]
mod declared_date_format {
    use super::{calendar_date, Val, Value};

    fn read(text: &str) -> Option<String> {
        let args: Value = serde_yaml::from_str("{format: '%d-%b-%Y'}").unwrap();
        match calendar_date(text, &args) {
            Ok(Val::Str(date)) => Some(date),
            _ => None,
        }
    }

    #[test]
    fn a_date_written_with_a_month_name_is_read_as_a_date() {
        assert_eq!(read("31-MAR-2026").as_deref(), Some("2026-03-31"));
    }

    #[test]
    fn a_time_keeps_its_fraction_and_its_time_zone() {
        let args: Value = serde_yaml::from_str("{format: ['%d/%m/%Y %H:%M:%S.%f', '%d/%m/%Y %H:%M:%S%z']}").unwrap();
        let read = |text| match calendar_date(text, &args) { Ok(Val::Str(at)) => at, _ => "refused".to_string() };
        assert_eq!(read("31/03/2026 14:05:09.123"), "2026-03-31T14:05:09.123");
        assert_eq!(read("31/03/2026 14:05:09-0400"), "2026-03-31T14:05:09-04:00");
        assert_eq!(read("31/03/2026 14:05:09Z"), "2026-03-31T14:05:09+00:00");
    }

    #[test]
    fn a_two_digit_year_and_a_day_that_does_not_exist_are_refused() {
        assert_eq!(read("01-JAN-26"), None);
        assert_eq!(read("31-FEB-2026"), None);
    }
}
