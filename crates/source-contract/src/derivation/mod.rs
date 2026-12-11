//! A silver table built from other silver tables, evaluated from its spec's `build` (the grammar is described in
//! `edgar_warehouse/silver_writer/derived.py`). The caller reads the tables the build declares, one partition at a time
//! (`partition`, a column every read holds), and lands the rows this returns; no SQL is written from the declaration.
//!
//! A partition is evaluated alone, so a build may not compare rows of two partitions: joining two partitioned sources
//! equates their partition column, a partitioned grouping and window keep it, a subquery over a partitioned source
//! correlates on it, and every partitioned step gives it as a column of the same name. The steps that read only values
//! and lookups are evaluated once.
//!
//! The semantics are SQL's (PostgreSQL's where stores differ): an empty value makes a comparison empty, `and` and `or`
//! are three-valued, ascending order puts empty values last and descending first, ties keep the order rows arrive in
//! (each read in its key's order), whole numbers are 64-bit and refuse to overflow, a whole number divided by a whole
//! number drops its remainder, and a decimal is exact (a quotient keeps `QUOTIENT_PLACES`). A choice (`coalesce`, `case`,
//! `lag`, `lead`) has its branches' common type: a whole number beside a decimal is a decimal whichever branch a row
//! takes; a recursive step's columns have its `start`'s types.

pub mod value;

use std::collections::{HashMap, HashSet};
use std::rc::Rc;

use regex::Regex;
use serde_json::{json, Value as J};

pub use value::{Dec, T, V};

const ARITHMETIC: [&str; 4] = ["add", "sub", "mul", "div"];
const COMPARE: [&str; 6] = ["eq", "ne", "lt", "le", "gt", "ge"];
const AGGREGATES: [&str; 5] = ["sum", "min", "max", "count", "count_distinct"];
const WINDOWS: [&str; 8] = ["row_number", "rank", "lag", "lead", "sum", "min", "max", "count"];
/// The operations that take one expression.
const UNARY: [&str; 7] = ["not", "is_null", "abs", "ln", "exp", "month", "year"];
const QUERY_KEYS: [&str; 7] = ["from", "columns", "join", "where", "group_by", "having", "distinct"];
/// A recursive step that has not stopped after this many rounds is refused, not run on.
const MAX_ROUNDS: usize = 10_000;

type Result<X> = std::result::Result<X, String>;

#[derive(Clone, Debug)]
pub struct Relation {
    pub columns: Rc<Vec<String>>,
    pub rows: Vec<Vec<V>>,
}

/// A build ready to evaluate one partition after another.
pub struct Derivation {
    build: J,
    partition: String,
    reads: Vec<(String, Vec<(String, T)>)>,
    /// Each read's declared column count and the places of the columns it sends.
    declared: Vec<(usize, Vec<usize>)>,
    /// The other tables built from the same steps (`also`): each its select, read in place like `build`'s.
    also: J,
    /// Each table's columns and key places: the build's own table first, then each of `also` in order.
    tables: Vec<(Vec<(String, T)>, Vec<usize>)>,
    constants: HashMap<String, Rc<Relation>>,
    scalars: HashMap<String, V>,
    partitioned_steps: Vec<usize>,
    /// The addresses of `build`'s whole-number branches that give a decimal (`Checker::choose`).
    promoted: HashSet<usize>,
    /// Each pattern `matches` names, compiled when the build is checked, by its text.
    patterns: HashMap<String, Regex>,
}

// --- checking the declaration ------------------------------------------------------------------------------------

/// What an expression gives, as far as a choice between branches needs: SQL gives `coalesce`, `case` and `lag` their
/// branches' common type, so a whole number beside a decimal is a decimal whichever branch a row takes.
#[derive(Clone, Copy, Debug, PartialEq)]
enum Kind {
    Empty,
    Whole,
    Decimal,
    Other,
}

impl Kind {
    fn of(logical: &T) -> Kind {
        match logical {
            T::Int => Kind::Whole,
            T::Dec(_) => Kind::Decimal,
            _ => Kind::Other,
        }
    }

    fn common(self, other: Kind) -> Kind {
        match (self, other) {
            (Kind::Empty, k) | (k, Kind::Empty) => k,
            (a, b) if a == b => a,
            (Kind::Whole, Kind::Decimal) | (Kind::Decimal, Kind::Whole) => Kind::Decimal,
            _ => Kind::Other,
        }
    }
}

#[derive(Clone)]
struct Source {
    columns: Vec<String>,
    kinds: Vec<Kind>,
    partitioned: bool,
}

#[derive(Clone)]
struct Alias {
    name: String,
    source: String,
    columns: Vec<String>,
    kinds: Vec<Kind>,
    partitioned: bool,
    outer: bool,
}

/// A query's output columns, their kinds, and whether it reads a partitioned source.
struct Checked {
    columns: Vec<String>,
    kinds: Vec<Kind>,
    partitioned: bool,
}

/// The address of a node of the build, which stays put while the build is held (its nodes live on the heap).
fn address(node: &J) -> usize {
    node as *const J as usize
}

struct Checker<'a> {
    sources: HashMap<String, Source>,
    scalars: HashMap<String, Kind>,
    /// The whole-number branches of a choice whose common type is a decimal: each evaluates to a decimal.
    promoted: HashSet<usize>,
    patterns: HashMap<String, Regex>,
    used: HashSet<String>,
    /// Each source's columns the build names, by source.
    named: HashMap<String, HashSet<String>>,
    partition: &'a str,
}

fn name_ok(name: &str) -> bool {
    let mut chars = name.chars();
    matches!(chars.next(), Some(c) if c.is_ascii_lowercase() || c == '_')
        && name.chars().all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == '_')
        && name.len() <= 63
}

fn op(node: &J) -> Option<(&str, &J)> {
    let map = node.as_object()?;
    if map.len() != 1 {
        return None;
    }
    map.iter().next().map(|(k, v)| (k.as_str(), v))
}

fn list(node: &J) -> &[J] {
    node.as_array().map(|v| v.as_slice()).unwrap_or(&[])
}

/// The query's output columns, name and expression, in order.
fn columns(query: &J) -> Result<Vec<(&str, &J)>> {
    let found: Vec<(&str, &J)> = list(&query["columns"]).iter()
        .filter_map(|c| c.as_object().filter(|m| m.len() == 1).and_then(|m| m.iter().next()))
        .map(|(k, v)| (k.as_str(), v))
        .collect();
    let names: HashSet<&str> = found.iter().map(|(n, _)| *n).collect();
    if found.is_empty() || found.len() != list(&query["columns"]).len() || names.len() != found.len()
        || !found.iter().all(|(n, _)| name_ok(n))
    {
        return Err("A query's columns are a list, each entry one output column's lower-case name and its expression, each named once".into());
    }
    Ok(found)
}

/// The expressions `and` joins at the top of `node` (the node itself when it is no `and`).
fn conjuncts(node: &J) -> Vec<&J> {
    match op(node) {
        Some(("and", args)) => list(args).iter().flat_map(conjuncts).collect(),
        _ => vec![node],
    }
}

/// `alias.column` split, for a column reference.
fn reference(node: &J) -> Option<(&str, &str)> {
    node.as_str().and_then(|s| s.split_once('.'))
}

fn has_aggregate(node: &J) -> bool {
    match op(node) {
        Some(("exists" | "in" | "window", _)) => false,
        Some((name, _)) if AGGREGATES.contains(&name) => true,
        Some((name, arg)) => {
            let mut found = false;
            walk_children(name, arg, &mut |child| found |= has_aggregate(child));
            found
        }
        None => false,
    }
}

fn windows_in<'j>(node: &'j J, out: &mut Vec<&'j J>) {
    match op(node) {
        Some(("window", _)) => out.push(node),
        Some(("exists" | "in", _)) => {}
        Some((name, arg)) => walk_children(name, arg, &mut |child| windows_in(child, out)),
        None => {}
    }
}

/// The expressions operation `name` computes from (a subquery is none of them).
fn walk_children<'j>(name: &str, arg: &'j J, visit: &mut dyn FnMut(&'j J)) {
    match name {
        "decimal" | "text" | "exists" => {}
        "count" if arg == "*" => {}
        n if UNARY.contains(&n) || AGGREGATES.contains(&n) => visit(arg),
        "case" => {
            list(&arg["when"]).iter().flat_map(list).for_each(&mut *visit);
            visit(arg.get("else").unwrap_or(&J::Null));
        }
        "window" => {
            list(&arg["args"]).iter().chain(list(&arg["partition_by"])).for_each(&mut *visit);
            list(&arg["order_by"]).iter().filter_map(op).for_each(|(_, by)| visit(by));
        }
        "in" => list(arg).iter().take(1).for_each(visit),
        _ => list(arg).iter().for_each(visit),
    }
}

/// A column the grouped query reads outside its aggregates and its group_by expressions: SQL refuses it.
fn ungrouped<'j>(node: &'j J, by: &[J]) -> Option<&'j str> {
    if by.contains(node) {
        return None;
    }
    if let Some(text) = node.as_str().filter(|t| t.contains('.')) {
        return Some(text);
    }
    match op(node) {
        Some((name, _)) if AGGREGATES.contains(&name) => None,
        Some((name, arg)) => {
            let mut found = None;
            walk_children(name, arg, &mut |child| { if found.is_none() { found = ungrouped(child, by); } });
            found
        }
        None => None,
    }
}

impl<'a> Checker<'a> {
    fn partition_of(&self, node: &J, aliases: &[Alias], outer: bool) -> bool {
        matches!(reference(node), Some((alias, column)) if column == self.partition
            && aliases.iter().any(|a| a.name == alias && a.partitioned && a.outer == outer))
    }

    fn query(&mut self, query: &J, outer: &[Alias], subquery: bool) -> Result<Checked> {
        let map = query.as_object().ok_or("A query is a mapping")?;
        if !map.contains_key("from") || !map.contains_key("columns") || map.keys().any(|k| !QUERY_KEYS.contains(&k.as_str())) {
            return Err(format!("A query holds from and columns (and optionally join, where, group_by, having, distinct): {query}"));
        }
        let mut aliases: Vec<Alias> = outer.iter().map(|a| Alias { outer: true, ..a.clone() }).collect();
        let mut local: Vec<Alias> = Vec::new();
        let mut items = vec![&query["from"]];
        items.extend(list(&query["join"]));
        for (index, item) in items.iter().enumerate() {
            let source = item["source"].as_str().unwrap_or_default();
            let alias = item["as"].as_str().unwrap_or_default();
            let allowed: &[&str] = if index == 0 { &["source", "as"] } else { &["source", "as", "on", "left"] };
            let keys_ok = item.as_object().is_some_and(|m| m.keys().all(|k| allowed.contains(&k.as_str())))
                && (index == 0 || item.get("on").is_some())
                && item.get("left").map_or(true, J::is_boolean);
            if !keys_ok {
                return Err(format!("A source holds source and as, and a join on (and may say left: true): {item}"));
            }
            let found = self.sources.get(source).cloned()
                .ok_or_else(|| format!("A query reads {source:?}, which is none of the build's reads, values, lookups or earlier steps"))?;
            if !name_ok(alias) || local.iter().any(|a| a.name == alias) {
                return Err(format!("A query names each alias once: {alias:?}"));
            }
            self.used.insert(source.to_string());
            let entry = Alias { name: alias.to_string(), source: source.to_string(), columns: found.columns, kinds: found.kinds,
                                partitioned: found.partitioned, outer: false };
            aliases.retain(|a| a.name != alias);
            aliases.push(entry.clone());
            local.push(entry);
        }
        let partitioned = local.iter().any(|a| a.partitioned);
        // Joining a partitioned source to an earlier one equates their partition column.
        for (index, item) in items.iter().enumerate().skip(1) {
            let scope: Vec<Alias> = aliases.iter().filter(|a| a.outer || local[..=index].iter().any(|l| l.name == a.name)).cloned().collect();
            self.expression(&item["on"], &scope)?;
            let this = &local[index];
            if this.partitioned && item["on"] == J::Bool(true) {
                return Err(format!("Join {}: on: true joins a values table or lookup, never a partitioned source", this.name));
            }
            if this.partitioned && item["left"] == J::Bool(true) && !local[..index].iter().any(|a| a.partitioned) {
                return Err(format!("Join {}: a left join keeps every row of what it joins, so the rows it joins are read from a partitioned source", this.name));
            }
            if this.partitioned && local[..index].iter().any(|a| a.partitioned) {
                let tied = conjuncts(&item["on"]).iter().any(|c| match op(c) {
                    Some(("eq", args)) if list(args).len() == 2 => {
                        let (a, b) = (&list(args)[0], &list(args)[1]);
                        let ends = |x: &J, y: &J| reference(x) == Some((this.name.as_str(), self.partition))
                            && matches!(reference(y), Some((other, column)) if column == self.partition
                                && local[..index].iter().any(|l| l.name == other && l.partitioned));
                        ends(a, b) || ends(b, a)
                    }
                    _ => false,
                });
                if !tied {
                    return Err(format!("Join {} reads a partitioned source: its on equates {}.{} with an earlier partitioned source's", this.name, this.name, self.partition));
                }
            }
        }
        for part in ["where", "having"] {
            if let Some(node) = query.get(part) {
                self.expression(node, &aliases)?;
            }
        }
        if query.get("distinct").is_some_and(|d| d != &J::Bool(true)) {
            return Err("distinct is true, or left out".into());
        }
        for node in list(&query["group_by"]) {
            self.expression(node, &aliases)?;
        }
        let found = columns(query)?;
        let mut kinds = Vec::with_capacity(found.len());
        for (_, node) in &found {
            kinds.push(self.expression(node, &aliases)?);
        }
        let grouped = !list(&query["group_by"]).is_empty()
            || found.iter().any(|(_, n)| has_aggregate(n)) || query.get("having").is_some_and(has_aggregate);
        let mut windows = Vec::new();
        found.iter().for_each(|(_, n)| windows_in(n, &mut windows));
        if grouped && !windows.is_empty() {
            return Err("A query that groups computes no window: group in one step and window in the next".into());
        }
        if query.get("having").is_some() && !grouped {
            return Err("having keeps the groups of a query that groups: it names group_by or an aggregate".into());
        }
        if grouped {
            let by = list(&query["group_by"]);
            let outside = found.iter().map(|(_, n)| *n).chain(query.get("having")).find_map(|n| ungrouped(n, by));
            if let Some(column) = outside {
                return Err(format!("{column} is read outside an aggregate in a query that groups: group by it, or aggregate it"));
            }
        }
        if partitioned {
            if grouped && !list(&query["group_by"]).iter().any(|g| self.partition_of(g, &aliases, false)) {
                return Err(format!("A query over a partitioned source groups by its {}", self.partition));
            }
            for window in &windows {
                let by = list(&window["window"]["partition_by"]);
                if !by.iter().any(|p| self.partition_of(p, &aliases, false)) {
                    return Err(format!("A window over a partitioned source is partitioned by its {}", self.partition));
                }
            }
            if subquery {
                let anchored = query.get("where").map_or(false, |w| conjuncts(w).iter().any(|c| match op(c) {
                    Some(("eq", args)) if list(args).len() == 2 => {
                        let (a, b) = (&list(args)[0], &list(args)[1]);
                        (self.partition_of(a, &aliases, false) && self.partition_of(b, &aliases, true))
                            || (self.partition_of(b, &aliases, false) && self.partition_of(a, &aliases, true))
                    }
                    _ => false,
                }));
                if !anchored {
                    return Err(format!("A subquery over a partitioned source equates its {0} with the outer query's {0} in its where", self.partition));
                }
            } else if !found.iter().any(|(name, node)| *name == self.partition && self.partition_of(node, &aliases, false)) {
                return Err(format!("A query over a partitioned source gives its {0} as the column {0}", self.partition));
            }
        }
        Ok(Checked { columns: found.iter().map(|(n, _)| n.to_string()).collect(), kinds, partitioned })
    }

    /// The common kind of a choice's branches; a whole-number branch of a decimal choice is marked to give a decimal.
    fn choose(&mut self, branches: &[(&J, Kind)]) -> Kind {
        let kind = branches.iter().fold(Kind::Empty, |k, (_, b)| k.common(*b));
        if kind == Kind::Decimal {
            self.promoted.extend(branches.iter().filter(|(_, b)| *b == Kind::Whole).map(|(n, _)| address(n)));
        }
        kind
    }

    /// Check one expression and give its kind.
    fn expression(&mut self, node: &J, aliases: &[Alias]) -> Result<Kind> {
        match node {
            J::Null => return Ok(Kind::Empty),
            J::Bool(_) => return Ok(Kind::Other),
            J::Number(n) if n.is_i64() => return Ok(Kind::Whole),
            J::String(text) => {
                if let Some((alias, column)) = text.split_once('.') {
                    let found = aliases.iter().rev().find(|a| a.name == alias)
                        .ok_or_else(|| format!("{text:?} names alias {alias:?}, which the query does not read"))?;
                    let at = found.columns.iter().position(|c| c == column)
                        .ok_or_else(|| format!("{text:?}: {alias} holds {:?}", found.columns))?;
                    self.named.entry(found.source.clone()).or_default().insert(column.to_string());
                    return Ok(found.kinds[at]);
                }
                let kind = *self.scalars.get(text)
                    .ok_or_else(|| format!("{text:?} is no single value of the build: a column is written alias.column"))?;
                self.used.insert(text.clone());
                return Ok(kind);
            }
            _ => {}
        }
        let (name, arg) = op(node).ok_or_else(|| format!("An expression is a column, a value, or one operation: {node}"))?;
        let args = list(arg);
        let count = |n: usize, what: &str| -> Result<()> {
            if arg.as_array().is_some_and(|a| a.len() == n) { Ok(()) } else { Err(what.to_string()) }
        };
        Ok(match name {
            "decimal" => {
                if !arg.as_str().is_some_and(|t| Dec::parse(t).is_ok()) {
                    return Err(format!("decimal is a finite number written as text, {{decimal: '0.02'}}: {arg}"));
                }
                Kind::Decimal
            }
            "text" => {
                if !arg.is_string() {
                    return Err("text is written as text".into());
                }
                Kind::Other
            }
            n if ARITHMETIC.contains(&n) || ["and", "or", "coalesce"].contains(&n) => {
                if args.len() < 2 {
                    return Err(format!("{n} takes two or more expressions"));
                }
                let mut branches = Vec::with_capacity(args.len());
                for a in args { branches.push((a, self.expression(a, aliases)?)); }
                match n {
                    "and" | "or" => Kind::Other,
                    "coalesce" => self.choose(&branches),
                    _ => branches.iter().fold(Kind::Empty, |k, (_, b)| k.common(*b)),
                }
            }
            "add_days" => { count(2, "add_days takes a date and a number of days")?; for a in args { self.expression(a, aliases)?; } Kind::Other }
            "days_between" => { count(2, "days_between takes two dates")?; for a in args { self.expression(a, aliases)?; } Kind::Whole }
            "like" => { count(2, "like takes a text and a pattern")?; for a in args { self.expression(a, aliases)?; } Kind::Other }
            "matches" => {
                // A full match of a pattern written in the build, compiled once here: a pattern that does not compile
                // refuses the build, never a partition.
                let pattern = args.get(1).and_then(|p| p.get("text")).and_then(J::as_str).filter(|_| args.len() == 2)
                    .ok_or("matches takes a text and a pattern written as text, {text: '...'}")?;
                // The pattern alone compiles first: one that closes the group around it (`x)|(y`) would match part of a text.
                let compiled = Regex::new(pattern).and_then(|_| Regex::new(&format!(r"\A(?:{pattern})\z")))
                    .map_err(|e| format!("matches' pattern {pattern} is no pattern: {e}"))?;
                self.patterns.insert(pattern.to_string(), compiled);
                self.expression(&args[0], aliases)?;
                Kind::Other
            }
            "concat" => {
                if args.len() < 2 {
                    return Err("concat takes two or more expressions".into());
                }
                for a in args { self.expression(a, aliases)?; }
                Kind::Other
            }
            "between" => { count(3, "between takes a value, a low and a high")?; for a in args { self.expression(a, aliases)?; } Kind::Other }
            n if COMPARE.contains(&n) || n == "round" => {
                count(2, &format!("{n} takes two expressions"))?;
                for a in args { self.expression(a, aliases)?; }
                if n == "round" { Kind::Decimal } else { Kind::Other }
            }
            n if UNARY.contains(&n) || AGGREGATES.contains(&n) => {
                let inner = if n == "count" && arg == "*" { Kind::Whole } else { self.expression(arg, aliases)? };
                match n {
                    "abs" | "min" | "max" => inner,
                    "ln" | "exp" | "sum" => Kind::Decimal,
                    "count" | "count_distinct" | "month" | "year" => Kind::Whole,
                    _ => Kind::Other,
                }
            }
            "cast" => {
                if args.len() != 2 || !args[1].is_string() {
                    return Err("cast takes an expression and a logical type".into());
                }
                let logical = T::parse(args[1].as_str().unwrap())?;
                self.expression(&args[0], aliases)?;
                Kind::of(&logical)
            }
            "case" => {
                let map = arg.as_object().filter(|m| m.keys().all(|k| k == "when" || k == "else"));
                let whens = map.map(|_| list(&arg["when"])).unwrap_or(&[]);
                if whens.is_empty() || !whens.iter().all(|w| w.as_array().is_some_and(|p| p.len() == 2)) {
                    return Err("case holds when (a list of [condition, value]) and optionally else".into());
                }
                let mut branches = Vec::with_capacity(whens.len() + 1);
                for pair in whens {
                    let pair = list(pair);
                    self.expression(&pair[0], aliases)?;
                    branches.push((&pair[1], self.expression(&pair[1], aliases)?));
                }
                let otherwise = arg.get("else").unwrap_or(&J::Null);
                branches.push((otherwise, self.expression(otherwise, aliases)?));
                self.choose(&branches)
            }
            "window" => {
                let map = arg.as_object();
                let function = arg["function"].as_str().unwrap_or_default();
                if map.is_none() || !WINDOWS.contains(&function)
                    || map.unwrap().keys().any(|k| !["function", "args", "partition_by", "order_by"].contains(&k.as_str()))
                {
                    return Err(format!("window holds function (one of {WINDOWS:?}), args, partition_by and order_by"));
                }
                let mut given = Vec::new();
                for a in list(&arg["args"]) { given.push((a, self.expression(a, aliases)?)); }
                for a in list(&arg["partition_by"]) { self.expression(a, aliases)?; }
                for order in list(&arg["order_by"]) {
                    match op(order) {
                        Some(("asc" | "desc", by)) => { self.expression(by, aliases)?; }
                        _ => return Err("An order is {asc: expression} or {desc: expression}".into()),
                    }
                }
                let first = given.first().map_or(Kind::Empty, |(_, k)| *k);
                match function {
                    "row_number" | "rank" | "count" => Kind::Whole,
                    "sum" => Kind::Decimal,
                    // lag and lead give their value, or their default when no row is there.
                    "lag" | "lead" => {
                        let branches: Vec<(&J, Kind)> = given.iter().enumerate().filter(|(i, _)| *i != 1).map(|(_, b)| *b).collect();
                        self.choose(&branches)
                    }
                    _ => first,
                }
            }
            "exists" => { self.query(arg, aliases, true)?; Kind::Other }
            "in" => {
                if args.len() != 2 || self.query(&args[1], aliases, true)?.columns.len() != 1 {
                    return Err("in takes an expression and a query of one column".into());
                }
                self.expression(&args[0], aliases)?;
                Kind::Other
            }
            other => return Err(format!("{other:?} is no operation a build knows")),
        })
    }
}

fn typed_columns(columns: &J, what: &str, read: bool) -> Result<Vec<(String, T)>> {
    list(columns).iter().map(|c| {
        let name = c["name"].as_str().filter(|n| name_ok(n)).ok_or_else(|| format!("{what}: a column holds its name and type"))?;
        let logical = c["type"].as_str().unwrap_or_default();
        Ok((name.to_string(), if read { T::parse_read(logical) } else { T::parse(logical)? }))
    }).collect()
}

// --- evaluating ----------------------------------------------------------------------------------------------------

struct Slot {
    alias: String,
    offset: usize,
    columns: Rc<Vec<String>>,
}

struct Ctx<'a> {
    slots: &'a [Slot],
    row: &'a [V],
    outer: Option<&'a Ctx<'a>>,
    group: Option<&'a [Vec<V>]>,
    windows: Option<&'a HashMap<usize, V>>,
}

impl<'a> Ctx<'a> {
    fn column(&self, alias: &str, column: &str) -> Result<V> {
        if let Some(slot) = self.slots.iter().rev().find(|s| s.alias == alias) {
            let at = slot.columns.iter().position(|c| c == column)
                .ok_or_else(|| format!("{alias}.{column}: {alias} holds {:?}", slot.columns))?;
            return Ok(self.row.get(slot.offset + at).cloned().unwrap_or(V::Null));
        }
        match self.outer {
            Some(outer) => outer.column(alias, column),
            None => Err(format!("{alias}.{column} names an alias the query does not read")),
        }
    }
}

fn truth(value: &V) -> Result<Option<bool>> {
    match value {
        V::Null => Ok(None),
        V::Bool(b) => Ok(Some(*b)),
        _ => Err("A condition is true, false or empty".into()),
    }
}

fn whole(value: &V, what: &str) -> Result<i64> {
    match value {
        V::Int(i) => Ok(*i),
        V::Dec(d) if d.normal().places == 0 => d.whole().ok_or_else(|| format!("{what} overflows")),
        _ => Err(format!("{what} is a whole number")),
    }
}

fn arithmetic(name: &str, a: V, b: V) -> Result<V> {
    if a.is_null() || b.is_null() {
        return Ok(V::Null);
    }
    let overflow = || "a whole number overflows 64 bits".to_string();
    if let (V::Int(x), V::Int(y)) = (&a, &b) {
        return Ok(V::Int(match name {
            "add" => x.checked_add(*y).ok_or_else(overflow)?,
            "sub" => x.checked_sub(*y).ok_or_else(overflow)?,
            "mul" => x.checked_mul(*y).ok_or_else(overflow)?,
            _ => {
                if *y == 0 { return Err("division by zero".into()); }
                x.checked_div(*y).ok_or_else(overflow)?
            }
        }));
    }
    let (x, y) = match (a.as_dec(), b.as_dec()) {
        (Some(x), Some(y)) => (x, y),
        _ => return Err(format!("{name} takes numbers")),
    };
    Ok(V::Dec(match name {
        "add" => x.add(&y),
        "sub" => x.sub(&y),
        "mul" => x.mul(&y),
        _ => x.div(&y)?,
    }))
}

fn compare(name: &str, a: &V, b: &V) -> Result<V> {
    if a.is_null() || b.is_null() {
        return Ok(V::Null);
    }
    let order = a.compare(b)?;
    use std::cmp::Ordering::*;
    Ok(V::Bool(match name {
        "eq" => order == Equal,
        "ne" => order != Equal,
        "lt" => order == Less,
        "le" => order != Greater,
        "gt" => order == Greater,
        _ => order != Less,
    }))
}

/// SQL order of two values: empty values last when ascending, first when descending.
fn order(a: &V, b: &V, descending: bool) -> std::cmp::Ordering {
    use std::cmp::Ordering::*;
    let found = match (a.is_null(), b.is_null()) {
        (true, true) => Equal,
        (true, false) => Greater,
        (false, true) => Less,
        _ => a.compare(b).unwrap_or(Equal),
    };
    if descending { found.reverse() } else { found }
}

fn key_of(values: &[V]) -> String {
    let mut out = String::new();
    values.iter().for_each(|v| v.key(&mut out));
    out
}

struct Run<'a> {
    sources: &'a HashMap<String, Rc<Relation>>,
    scalars: &'a HashMap<String, V>,
    promoted: &'a HashSet<usize>,
    patterns: &'a HashMap<String, Regex>,
}

impl<'a> Run<'a> {
    fn source(&self, name: &str) -> Result<Rc<Relation>> {
        self.sources.get(name).cloned().ok_or_else(|| format!("{name} is no source of the build"))
    }

    fn query(&self, query: &J, outer: Option<&Ctx>) -> Result<Relation> {
        let first = self.source(query["from"]["source"].as_str().unwrap_or_default())?;
        let mut slots = vec![Slot { alias: query["from"]["as"].as_str().unwrap_or_default().to_string(), offset: 0, columns: first.columns.clone() }];
        let mut width = first.columns.len();
        let mut rows: Vec<Vec<V>> = first.rows.clone();
        for item in list(&query["join"]) {
            let right = self.source(item["source"].as_str().unwrap_or_default())?;
            let alias = item["as"].as_str().unwrap_or_default().to_string();
            slots.push(Slot { alias: alias.clone(), offset: width, columns: right.columns.clone() });
            let left_join = item["left"].as_bool().unwrap_or(false);
            let on = &item["on"];
            // Equalities between the new source's columns and earlier columns pick each row's candidates by hash.
            let mut pairs: Vec<(usize, &J)> = Vec::new();
            for c in conjuncts(on) {
                if let Some(("eq", args)) = op(c) {
                    let args = list(args);
                    if args.len() != 2 { continue; }
                    for (mine, theirs) in [(&args[0], &args[1]), (&args[1], &args[0])] {
                        if let (Some((a, col)), Some((b, _))) = (reference(mine), reference(theirs)) {
                            if a == alias && b != alias && slots[..slots.len() - 1].iter().any(|s| s.alias == b) {
                                if let Some(at) = right.columns.iter().position(|x| x == col) {
                                    pairs.push((at, theirs));
                                    break;
                                }
                            }
                        }
                    }
                }
            }
            let index: Option<HashMap<String, Vec<usize>>> = (!pairs.is_empty()).then(|| {
                let mut found: HashMap<String, Vec<usize>> = HashMap::new();
                for (i, row) in right.rows.iter().enumerate() {
                    let values: Vec<V> = pairs.iter().map(|(at, _)| row[*at].clone()).collect();
                    if values.iter().any(V::is_null) { continue; }
                    found.entry(key_of(&values)).or_default().push(i);
                }
                found
            });
            let nulls = vec![V::Null; right.columns.len()];
            let mut joined = Vec::new();
            for left in rows {
                let ctx = Ctx { slots: &slots[..slots.len() - 1], row: &left, outer, group: None, windows: None };
                let candidates: Vec<usize> = match &index {
                    Some(index) => {
                        let values = pairs.iter().map(|(_, e)| self.expression(e, &ctx)).collect::<Result<Vec<V>>>()?;
                        if values.iter().any(V::is_null) { Vec::new() } else { index.get(&key_of(&values)).cloned().unwrap_or_default() }
                    }
                    None => (0..right.rows.len()).collect(),
                };
                let mut matched = false;
                for i in candidates {
                    let mut row = left.clone();
                    row.extend(right.rows[i].iter().cloned());
                    let ctx = Ctx { slots: &slots, row: &row, outer, group: None, windows: None };
                    if truth(&self.expression(on, &ctx)?)? == Some(true) {
                        joined.push(row);
                        matched = true;
                    }
                }
                if !matched && left_join {
                    let mut row = left;
                    row.extend(nulls.iter().cloned());
                    joined.push(row);
                }
            }
            rows = joined;
            width += right.columns.len();
        }
        if let Some(condition) = query.get("where") {
            let mut kept = Vec::with_capacity(rows.len());
            for row in rows {
                let ctx = Ctx { slots: &slots, row: &row, outer, group: None, windows: None };
                if truth(&self.expression(condition, &ctx)?)? == Some(true) {
                    kept.push(row);
                }
            }
            rows = kept;
        }
        let found = columns(query)?;
        let names: Rc<Vec<String>> = Rc::new(found.iter().map(|(n, _)| n.to_string()).collect());
        let grouped = !list(&query["group_by"]).is_empty()
            || found.iter().any(|(_, n)| has_aggregate(n)) || query.get("having").is_some_and(has_aggregate);
        let mut out = Vec::new();
        if grouped {
            let by = list(&query["group_by"]);
            let mut order: Vec<String> = Vec::new();
            let mut groups: HashMap<String, Vec<Vec<V>>> = HashMap::new();
            for row in rows {
                let ctx = Ctx { slots: &slots, row: &row, outer, group: None, windows: None };
                let key = key_of(&by.iter().map(|e| self.expression(e, &ctx)).collect::<Result<Vec<V>>>()?);
                if !groups.contains_key(&key) { order.push(key.clone()); }
                groups.entry(key).or_default().push(row);
            }
            if by.is_empty() && order.is_empty() {
                order.push(String::new());
                groups.insert(String::new(), Vec::new());
            }
            let empty = vec![V::Null; width];
            for key in order {
                let members = &groups[&key];
                let ctx = Ctx { slots: &slots, row: members.first().unwrap_or(&empty), outer, group: Some(members), windows: None };
                if let Some(having) = query.get("having") {
                    if truth(&self.expression(having, &ctx)?)? != Some(true) { continue; }
                }
                out.push(found.iter().map(|(_, e)| self.expression(e, &ctx)).collect::<Result<Vec<V>>>()?);
            }
        } else {
            let mut nodes = Vec::new();
            found.iter().for_each(|(_, n)| windows_in(n, &mut nodes));
            let computed = self.windows(&nodes, &rows, &slots, outer)?;
            for (i, row) in rows.iter().enumerate() {
                let ctx = Ctx { slots: &slots, row, outer, group: None, windows: computed.get(i) };
                out.push(found.iter().map(|(_, e)| self.expression(e, &ctx)).collect::<Result<Vec<V>>>()?);
            }
        }
        if query.get("distinct") == Some(&J::Bool(true)) {
            let mut seen = HashSet::new();
            out.retain(|row| seen.insert(key_of(row)));
        }
        Ok(Relation { columns: names, rows: out })
    }

    /// Each window expression's value for each row, by the expression's address.
    fn windows(&self, nodes: &[&J], rows: &[Vec<V>], slots: &[Slot], outer: Option<&Ctx>) -> Result<Vec<HashMap<usize, V>>> {
        let mut found: Vec<HashMap<usize, V>> = vec![HashMap::new(); if nodes.is_empty() { 0 } else { rows.len() }];
        for node in nodes {
            let spec = &node["window"];
            let function = spec["function"].as_str().unwrap_or_default();
            let orders: Vec<(&J, bool)> = list(&spec["order_by"]).iter()
                .filter_map(op).map(|(dir, by)| (by, dir == "desc")).collect();
            let mut parts: HashMap<String, Vec<usize>> = HashMap::new();
            let mut part_order = Vec::new();
            let mut sort_keys: Vec<Vec<V>> = Vec::with_capacity(rows.len());
            for (i, row) in rows.iter().enumerate() {
                let ctx = Ctx { slots, row, outer, group: None, windows: None };
                let part = key_of(&list(&spec["partition_by"]).iter().map(|e| self.expression(e, &ctx)).collect::<Result<Vec<V>>>()?);
                if !parts.contains_key(&part) { part_order.push(part.clone()); }
                parts.entry(part).or_default().push(i);
                sort_keys.push(orders.iter().map(|(e, _)| self.expression(e, &ctx)).collect::<Result<Vec<V>>>()?);
            }
            // Values an order cannot compare are refused here, so the sort below never meets one.
            for k in 0..orders.len() {
                let mut present = sort_keys.iter().map(|keys| &keys[k]).filter(|v| !v.is_null());
                if let Some(first) = present.next() {
                    for other in present { first.compare(other)?; }
                }
            }
            let compare_rows = |a: usize, b: usize| {
                for (k, (_, descending)) in orders.iter().enumerate() {
                    let found = order(&sort_keys[a][k], &sort_keys[b][k], *descending);
                    if found != std::cmp::Ordering::Equal { return found; }
                }
                std::cmp::Ordering::Equal
            };
            let key = address(node);
            for part in part_order {
                let mut members = parts.remove(&part).unwrap();
                members.sort_by(|a, b| compare_rows(*a, *b)); // stable: ties keep their arriving order
                let arg = |i: usize, n: usize| -> Result<V> {
                    let ctx = Ctx { slots, row: &rows[i], outer, group: None, windows: None };
                    list(&spec["args"]).get(n).map_or(Ok(V::Null), |e| self.expression(e, &ctx))
                };
                // The last position of each row's peers (rows its order cannot tell apart).
                let mut peer_end = vec![0usize; members.len()];
                let mut start = 0;
                for p in 0..members.len() {
                    if p + 1 == members.len() || compare_rows(members[p], members[p + 1]) != std::cmp::Ordering::Equal {
                        for q in start..=p { peer_end[q] = p; }
                        start = p + 1;
                    }
                }
                let ordered = !orders.is_empty();
                let mut rank = 1i64;
                for (p, &i) in members.iter().enumerate() {
                    if p > 0 && compare_rows(members[p - 1], i) != std::cmp::Ordering::Equal { rank = p as i64 + 1; }
                    let value = match function {
                        "row_number" => V::Int(p as i64 + 1),
                        "rank" => V::Int(rank),
                        "lag" | "lead" => {
                            let given = if list(&spec["args"]).len() > 1 { arg(i, 1)? } else { V::Int(1) };
                            if given.is_null() { found[i].insert(key, V::Null); continue; }
                            let offset = whole(&given, "A lag or lead offset")?;
                            let at = if function == "lag" { p as i64 - offset } else { p as i64 + offset };
                            if at >= 0 && (at as usize) < members.len() { arg(members[at as usize], 0)? } else { arg(i, 2)? }
                        }
                        aggregate => {
                            let end = if ordered { peer_end[p] } else { members.len() - 1 };
                            let values = members[..=end].iter().map(|&m| arg(m, 0)).collect::<Result<Vec<V>>>()?;
                            let counted = list(&spec["args"]).is_empty();
                            fold(aggregate, &values, counted)?
                        }
                    };
                    found[i].insert(key, value);
                }
            }
        }
        Ok(found)
    }

    /// An expression's value; a whole-number branch of a decimal choice gives a decimal.
    fn expression(&self, node: &J, ctx: &Ctx) -> Result<V> {
        let value = self.value(node, ctx)?;
        Ok(match value {
            V::Int(i) if self.promoted.contains(&address(node)) => V::Dec(Dec::from_int(i)),
            other => other,
        })
    }

    fn value(&self, node: &J, ctx: &Ctx) -> Result<V> {
        match node {
            J::Null => return Ok(V::Null),
            J::Bool(b) => return Ok(V::Bool(*b)),
            J::Number(n) => return n.as_i64().map(V::Int).ok_or_else(|| format!("{n} is no whole number")),
            J::String(text) => {
                return match text.split_once('.') {
                    Some((alias, column)) => ctx.column(alias, column),
                    None => self.scalars.get(text).cloned().ok_or_else(|| format!("{text:?} is no single value of the build")),
                };
            }
            _ => {}
        }
        let (name, arg) = op(node).ok_or_else(|| format!("An expression is a column, a value, or one operation: {node}"))?;
        let args = list(arg);
        let at = |i: usize| self.expression(&args[i], ctx);
        Ok(match name {
            "decimal" => V::Dec(Dec::parse(arg.as_str().unwrap_or_default())?),
            "text" => V::Text(arg.as_str().unwrap_or_default().to_string()),
            n if ARITHMETIC.contains(&n) => {
                let mut out = at(0)?;
                for i in 1..args.len() { out = arithmetic(n, out, at(i)?)?; }
                out
            }
            n if COMPARE.contains(&n) => compare(n, &at(0)?, &at(1)?)?,
            "and" | "or" => {
                let stop = name == "or";
                let mut empty = false;
                for a in args {
                    match truth(&self.expression(a, ctx)?)? {
                        Some(b) if b == stop => return Ok(V::Bool(stop)),
                        None => empty = true,
                        _ => {}
                    }
                }
                if empty { V::Null } else { V::Bool(!stop) }
            }
            "not" => match truth(&self.expression(arg, ctx)?)? { Some(b) => V::Bool(!b), None => V::Null },
            "is_null" => V::Bool(self.expression(arg, ctx)?.is_null()),
            "ln" | "exp" => match self.expression(arg, ctx)? {
                V::Null => V::Null,
                value => {
                    let number = value.as_dec().ok_or_else(|| format!("{name} takes a number"))?;
                    V::Dec(if name == "ln" { number.ln()? } else { number.exp() })
                }
            },
            "abs" => match self.expression(arg, ctx)? {
                V::Int(i) => V::Int(i.checked_abs().ok_or("a whole number overflows 64 bits")?),
                V::Dec(d) => V::Dec(d.abs()),
                V::Null => V::Null,
                _ => return Err("abs takes a number".into()),
            },
            "round" => match (at(0)?, at(1)?) {
                (V::Null, _) | (_, V::Null) => V::Null,
                (value, places) => {
                    let places = whole(&places, "round's places")?;
                    V::Dec(value.as_dec().ok_or("round takes a number")?.round(places))
                }
            },
            "coalesce" => {
                for a in args {
                    let v = self.expression(a, ctx)?;
                    if !v.is_null() { return Ok(v); }
                }
                V::Null
            }
            "cast" => self.expression(&args[0], ctx)?.cast(&T::parse(args[1].as_str().unwrap_or_default())?)?,
            "case" => {
                for pair in list(&arg["when"]) {
                    let pair = list(pair);
                    if truth(&self.expression(&pair[0], ctx)?)? == Some(true) {
                        return self.expression(&pair[1], ctx);
                    }
                }
                self.expression(arg.get("else").unwrap_or(&J::Null), ctx)?
            }
            "matches" => match at(0)? {
                V::Null => V::Null,
                V::Text(text) => V::Bool(self.patterns[args[1]["text"].as_str().unwrap_or_default()].is_match(&text)),
                _ => return Err("matches takes a text".into()),
            },
            "like" => match (at(0)?, at(1)?) {
                (V::Null, _) | (_, V::Null) => V::Null,
                (V::Text(text), V::Text(pattern)) => V::Bool(like(&text.chars().collect::<Vec<_>>(), &pattern.chars().collect::<Vec<_>>())),
                _ => return Err("like takes a text and a text pattern".into()),
            },
            "concat" => {
                // As SQL's concat(): an empty value adds nothing.
                let mut out = String::new();
                for i in 0..args.len() {
                    if let V::Text(text) = at(i)?.cast(&T::Text)? { out.push_str(&text); }
                }
                V::Text(out)
            }
            "days_between" => match (at(0)?, at(1)?) {
                (V::Null, _) | (_, V::Null) => V::Null,
                (V::Date(start), V::Date(end)) => V::Int((end - start).num_days()),
                _ => return Err("days_between takes two dates".into()),
            },
            "month" | "year" => {
                use chrono::Datelike;
                let day = match self.expression(arg, ctx)? {
                    V::Null => return Ok(V::Null),
                    V::Date(d) => d,
                    V::Timestamp(t) => t.date(),
                    _ => return Err(format!("{name} takes a date or a timestamp")),
                };
                V::Int(if name == "month" { i64::from(day.month()) } else { i64::from(day.year()) })
            }
            "add_days" => match (at(0)?, at(1)?) {
                (V::Null, _) | (_, V::Null) => V::Null,
                (day, days) => {
                    let days = chrono::Duration::try_days(whole(&days, "add_days' days")?).ok_or("add_days' days out of range")?;
                    match day {
                        V::Date(d) => V::Date(d.checked_add_signed(days).ok_or("a date out of range")?),
                        V::Timestamp(t) => V::Timestamp(t.checked_add_signed(days).ok_or("a timestamp out of range")?),
                        _ => return Err("add_days takes a date".into()),
                    }
                }
            },
            "between" => {
                let (value, low, high) = (at(0)?, at(1)?, at(2)?);
                let parts = [compare("ge", &value, &low)?, compare("le", &value, &high)?];
                match (truth(&parts[0])?, truth(&parts[1])?) {
                    (Some(false), _) | (_, Some(false)) => V::Bool(false),
                    (Some(true), Some(true)) => V::Bool(true),
                    _ => V::Null,
                }
            }
            n if AGGREGATES.contains(&n) => {
                let group = ctx.group.ok_or_else(|| format!("{n} is an aggregate, used in a query that groups"))?;
                if n == "count" && arg == "*" {
                    return Ok(V::Int(group.len() as i64));
                }
                let values = group.iter().map(|row| {
                    let inner = Ctx { slots: ctx.slots, row, outer: ctx.outer, group: None, windows: None };
                    self.expression(arg, &inner)
                }).collect::<Result<Vec<V>>>()?;
                fold(n, &values, false)?
            }
            "window" => ctx.windows.and_then(|w| w.get(&address(node))).cloned()
                .ok_or("A window is computed in the query that names it")?,
            "exists" => V::Bool(!self.query(arg, Some(ctx))?.rows.is_empty()),
            "in" => {
                let value = at(0)?;
                let rows = self.query(&args[1], Some(ctx))?.rows;
                if rows.is_empty() { return Ok(V::Bool(false)); }
                if value.is_null() { return Ok(V::Null); }
                let mut empty = false;
                for row in rows {
                    match truth(&compare("eq", &value, &row[0])?)? {
                        Some(true) => return Ok(V::Bool(true)),
                        None => empty = true,
                        _ => {}
                    }
                }
                if empty { V::Null } else { V::Bool(false) }
            }
            other => return Err(format!("{other:?} is no operation a build knows")),
        })
    }
}

/// SQL's LIKE: `%` matches any run of characters, `_` one character, a backslash makes the next character itself, and
/// everything else matches itself (case counts).
fn like(text: &[char], pattern: &[char]) -> bool {
    // Each pattern position: None for `%`, Some(None) for `_`, Some(Some(c)) for the character c.
    let mut parts: Vec<Option<Option<char>>> = Vec::with_capacity(pattern.len());
    let mut chars = pattern.iter();
    while let Some(c) = chars.next() {
        parts.push(match c {
            '%' => None,
            '_' => Some(None),
            '\\' => Some(Some(*chars.next().unwrap_or(&'\\'))),
            other => Some(Some(*other)),
        });
    }
    // can[j]: the text read so far matches the first j parts of the pattern.
    let mut can = vec![false; parts.len() + 1];
    can[0] = true;
    for j in 1..=parts.len() { can[j] = can[j - 1] && parts[j - 1].is_none(); }
    for c in text {
        let mut next = vec![false; parts.len() + 1];
        for j in 1..=parts.len() {
            next[j] = match parts[j - 1] {
                None => next[j - 1] || can[j],
                Some(None) => can[j - 1],
                Some(Some(p)) => can[j - 1] && p == *c,
            };
        }
        can = next;
    }
    can[parts.len()]
}

/// An aggregate over values (empty values are skipped; `counted` counts rows instead).
fn fold(name: &str, values: &[V], counted: bool) -> Result<V> {
    let present: Vec<&V> = values.iter().filter(|v| !v.is_null()).collect();
    Ok(match name {
        "count" => V::Int(if counted { values.len() } else { present.len() } as i64),
        "count_distinct" => V::Int(present.iter().map(|v| key_of(std::slice::from_ref(*v))).collect::<HashSet<_>>().len() as i64),
        "sum" => {
            // SQL's sum of whole numbers is an exact decimal: it neither overflows nor divides as a whole number.
            let mut total: Option<Dec> = None;
            for v in present {
                let number = v.as_dec().ok_or("sum takes numbers")?;
                total = Some(match total { None => number, Some(sum) => sum.add(&number) });
            }
            total.map_or(V::Null, V::Dec)
        }
        _ => {
            let mut best: Option<&V> = None;
            for v in present {
                let better = match best {
                    None => true,
                    Some(b) => {
                        let found = v.compare(b)?;
                        if name == "min" { found == std::cmp::Ordering::Less } else { found == std::cmp::Ordering::Greater }
                    }
                };
                if better { best = Some(v); }
            }
            best.cloned().unwrap_or(V::Null)
        }
    })
}

impl Derivation {
    /// Check the plan and evaluate what does not depend on a partition. The plan holds `build` (its values read in),
    /// `partition`, `reads` (each read's columns, name and type), `lookups` (each lookup's rows, key first), `columns`
    /// (the table's, name and type) and `key` (the table's key columns).
    pub fn new(plan: &str) -> Result<Self> {
        let plan: J = serde_json::from_str(plan).map_err(|e| format!("A derivation plan is JSON: {e}"))?;
        let build = plan["build"].clone();
        let also = plan.get("also").cloned().unwrap_or(J::Array(Vec::new()));
        let map = build.as_object().ok_or("A build is a mapping")?;
        let allowed = ["reads", "steps", "select", "values", "lookups", "partition", "steps_of", "refusals"];
        if !["reads", "steps", "select"].iter().all(|k| map.contains_key(*k)) || map.keys().any(|k| !allowed.contains(&k.as_str()))
            || map.get("steps_of").is_some_and(|s| !s["table"].as_str().is_some_and(name_ok) || !s["select"].is_object()
                || s.as_object().is_some_and(|m| m.len() != 2))
        {
            return Err("A build holds reads, steps and select (and optionally values, lookups, partition, refusals and steps_of, the table whose steps it takes and that table's select)".into());
        }
        let partition = build["partition"].as_str().or(plan["partition"].as_str()).filter(|p| name_ok(p))
            .ok_or("A build names its partition: the column every read holds, each partition evaluated alone")?.to_string();
        let mut checker = Checker { sources: HashMap::new(), scalars: HashMap::new(), promoted: HashSet::new(), patterns: HashMap::new(), used: HashSet::new(),
                                    named: HashMap::new(), partition: &partition };
        let mut taken = HashSet::new();
        let mut claim = |name: &str| -> Result<()> {
            if !name_ok(name) || !taken.insert(name.to_string()) {
                return Err(format!("A build names {name:?} once: a read, a value, a lookup and a step each have their own lower-case name"));
            }
            Ok(())
        };
        let read_names: Vec<String> = list(&build["reads"]).iter().filter_map(|r| r.as_str().map(String::from)).collect();
        if read_names.is_empty() || read_names.len() != list(&build["reads"]).len() {
            return Err("A build reads one or more silver tables, each named once".into());
        }
        let mut reads = Vec::new();
        for name in &read_names {
            claim(name)?;
            let columns = typed_columns(&plan["reads"][name], &format!("Read {name}"), true)?;
            if columns.is_empty() {
                return Err(format!("Read {name}: the plan names its columns"));
            }
            if !columns.iter().any(|(c, _)| *c == partition) {
                return Err(format!("Read {name} holds no {partition}, the build's partition"));
            }
            checker.sources.insert(name.clone(), Source { columns: columns.iter().map(|(c, _)| c.clone()).collect(),
                                                          kinds: columns.iter().map(|(_, t)| Kind::of(t)).collect(), partitioned: true });
            reads.push((name.clone(), columns));
        }
        let mut constants: HashMap<String, Rc<Relation>> = HashMap::new();
        let mut scalars: HashMap<String, V> = HashMap::new();
        for (name, value) in build["values"].as_object().into_iter().flatten() {
            claim(name)?;
            if value.get("from").is_some() {
                return Err(format!("Value {name} is read from its file when the spec file is read: register the spec from its file"));
            }
            if let Some(kind) = value.get("type") {
                let kind = T::parse(kind.as_str().unwrap_or_default())?;
                scalars.insert(name.clone(), V::from_json(&value["value"], &kind).map_err(|e| format!("Value {name}: {e}"))?);
                checker.scalars.insert(name.clone(), Kind::of(&kind));
            } else {
                let columns = typed_columns(&value["columns"], &format!("Value {name}"), false)?;
                if columns.is_empty() || value.as_object().is_some_and(|m| m.keys().any(|k| k != "columns" && k != "rows")) {
                    return Err(format!("Value {name} holds type and value, or columns and rows"));
                }
                let rows = list(&value["rows"]).iter().map(|row| {
                    let cells = list(row);
                    if cells.len() != columns.len() {
                        return Err(format!("Value {name}: a row holds one cell a column"));
                    }
                    cells.iter().zip(&columns).map(|(c, (_, t))| V::from_json(c, t).map_err(|e| format!("Value {name}: {e}"))).collect()
                }).collect::<Result<Vec<Vec<V>>>>()?;
                let names: Vec<String> = columns.iter().map(|(c, _)| c.clone()).collect();
                let kinds = columns.iter().map(|(_, t)| Kind::of(t)).collect();
                checker.sources.insert(name.clone(), Source { columns: names.clone(), kinds, partitioned: false });
                constants.insert(name.clone(), Rc::new(Relation { columns: Rc::new(names), rows }));
            }
        }
        for (name, lookup) in build["lookups"].as_object().into_iter().flatten() {
            claim(name)?;
            let fields: Vec<String> = list(&lookup["fields"]).iter().filter_map(|f| f.as_str().map(String::from)).collect();
            if fields.is_empty() || fields.iter().any(|f| f == "key" || !name_ok(f)) || !read_names.iter().any(|r| Some(r.as_str()) == lookup["keys"]["table"].as_str()) {
                return Err(format!("Lookup {name}: fields names the master's fields, and keys a table the build reads"));
            }
            let mut names = vec!["key".to_string()];
            names.extend(fields.iter().cloned());
            let rows = list(&plan["lookups"][name]).iter().map(|row| {
                let cells = list(row);
                if cells.len() != names.len() {
                    return Err(format!("Lookup {name}: a row holds the key and each field"));
                }
                cells.iter().map(|c| V::from_json(c, &T::Text)).collect()
            }).collect::<Result<Vec<Vec<V>>>>()?;
            checker.sources.insert(name.clone(), Source { columns: names.clone(), kinds: vec![Kind::Other; names.len()], partitioned: false });
            constants.insert(name.clone(), Rc::new(Relation { columns: Rc::new(names), rows }));
        }
        let steps = build["steps"].as_array().ok_or("A build's steps are a list")?;
        let mut partitioned_steps = Vec::new();
        for (index, step) in steps.iter().enumerate() {
            let name = step["name"].as_str().unwrap_or_default();
            claim(name)?;
            let found = if let Some(query) = step.get("query") {
                checker.query(query, &[], false)?
            } else if let Some(recursive) = step.get("recursive") {
                let start = checker.query(&recursive["start"], &[], false)?;
                checker.sources.insert(name.to_string(), Source { columns: start.columns.clone(), kinds: start.kinds.clone(), partitioned: start.partitioned });
                let then = checker.query(&recursive["then"], &[], false)?;
                if then.columns != start.columns {
                    return Err(format!("Step {name}: then gives the columns start gives, {:?}", start.columns));
                }
                if then.partitioned && !start.partitioned {
                    return Err(format!("Step {name}: then reads a partitioned source, so start does too (its rows would repeat in every partition)"));
                }
                // As in SQL, a recursive step's columns have start's types: then's whole number under start's decimal
                // is a decimal, and then's decimal under start's whole number is refused.
                let then_nodes = columns(&recursive["then"])?;
                for (((column, first), next), (_, node)) in start.columns.iter().zip(&start.kinds).zip(&then.kinds).zip(then_nodes) {
                    if *first == Kind::Whole && *next == Kind::Decimal {
                        return Err(format!("Step {name}: then gives {column} a decimal where start gives a whole number: cast start's {column} to a DECIMAL(p,s)"));
                    }
                    if *first == Kind::Decimal && *next == Kind::Whole {
                        checker.promoted.insert(address(node));
                    }
                }
                Checked { partitioned: start.partitioned || then.partitioned, ..start }
            } else if let Some(union) = step.get("union") {
                let queries = list(union);
                if queries.len() < 2 {
                    return Err(format!("Step {name}: a union joins two or more queries"));
                }
                let checked = queries.iter().map(|q| checker.query(q, &[], false)).collect::<Result<Vec<Checked>>>()?;
                let first = &checked[0];
                if checked.iter().any(|c| c.columns != first.columns) {
                    return Err(format!("Step {name}: each query of a union gives the same columns, {:?}", first.columns));
                }
                if checked.iter().any(|c| c.partitioned != first.partitioned) {
                    return Err(format!("Step {name}: every query of a union reads a partitioned source, or none does (its constant rows would repeat in every partition)"));
                }
                // A union's column has its queries' common type, as a choice has its branches'.
                let mut kinds = Vec::with_capacity(first.columns.len());
                for at in 0..first.columns.len() {
                    let nodes = queries.iter().map(|q| columns(q).map(|c| c[at].1)).collect::<Result<Vec<&J>>>()?;
                    let branches: Vec<(&J, Kind)> = nodes.into_iter().zip(checked.iter().map(|c| c.kinds[at])).collect();
                    let numbers = branches.iter().any(|(_, k)| matches!(k, Kind::Whole | Kind::Decimal));
                    if numbers && branches.iter().any(|(_, k)| *k == Kind::Other) {
                        return Err(format!("Step {name}: {} is a number in one query of the union and not in another", first.columns[at]));
                    }
                    kinds.push(checker.choose(&branches));
                }
                Checked { columns: first.columns.clone(), kinds, partitioned: first.partitioned }
            } else {
                return Err(format!("Step {name} holds a query, a union, or recursive (start and then)"));
            };
            let partitioned = found.partitioned;
            checker.sources.insert(name.to_string(), Source { columns: found.columns, kinds: found.kinds, partitioned });
            if partitioned { partitioned_steps.push(index); }
        }
        let Checked { columns: selected, partitioned, .. } = checker.query(&build["select"], &[], false)?;
        if !partitioned {
            return Err("The select reads a partitioned source: a table of values alone is no derived table".into());
        }
        let mut tables = vec![table_of(&plan["columns"], &plan["key"], selected, "The table")?];
        // Each other table built from these steps (`also`): its select reads them as the build's own does.
        let others = also.as_array().ok_or("also lists the other tables built from these steps")?;
        for (index, other) in others.iter().enumerate() {
            let what = format!("Table {} of also", index + 1);
            if !other.as_object().is_some_and(|m| m.len() == 4 && ["table", "select", "columns", "key"].iter().all(|k| m.contains_key(*k)))
                || !other["table"].as_str().is_some_and(name_ok) {
                return Err(format!("{what} holds its table's name, select, columns and key"));
            }
            let Checked { columns: selected, partitioned, .. } = checker.query(&other["select"], &[], false)?;
            if !partitioned {
                return Err(format!("{what}: its select reads a partitioned source"));
            }
            tables.push(table_of(&other["columns"], &other["key"], selected, &what)?);
        }
        // A build that takes another table's steps (steps_of) carries that table's select, checked here: what only it
        // reads is no leftover of this build.
        if let Some(other) = map.get("steps_of") {
            checker.query(&other["select"], &[], false)?;
        }
        // Each refusal reads the values and the steps over them alone, so it is evaluated once each time the build is
        // made (at registration, by the rules check and before a run), never in a partition.
        let refusals = build.get("refusals").map_or(Some(&[][..]), |r| r.as_array().map(Vec::as_slice))
            .ok_or("A build's refusals are a list")?;
        for (index, refusal) in refusals.iter().enumerate() {
            if !refusal.as_object().is_some_and(|m| m.len() == 2) || !refusal["refuse"].as_str().is_some_and(|w| !w.trim().is_empty())
                || !refusal["query"].is_object() {
                return Err("A refusal holds refuse, the words it refuses with, and query, the rows it refuses".into());
            }
            if checker.query(&refusal["query"], &[], false)?.partitioned {
                return Err(format!("Refusal {} reads values alone, never a read: its rows are the same for every partition", index + 1));
            }
        }
        let mut unused: Vec<String> = read_names.iter().cloned()
            .chain(build["values"].as_object().into_iter().flatten().map(|(k, _)| k.clone()))
            .chain(build["lookups"].as_object().into_iter().flatten().map(|(k, _)| k.clone()))
            .filter(|n| !checker.used.contains(n)).collect();
        if !unused.is_empty() {
            unused.sort();
            return Err(format!("A build declares what it never reads: {unused:?}"));
        }
        // A read sends only the columns the build names (and its partition), in the read's order; a row of every
        // declared column is taken too.
        let mut declared = Vec::new();
        for (name, columns) in reads.iter_mut() {
            let named = checker.named.get(name.as_str()).cloned().unwrap_or_default();
            let kept: Vec<usize> = columns.iter().enumerate().filter(|(_, (c, _))| *c == partition || named.contains(c)).map(|(i, _)| i).collect();
            declared.push((columns.len(), kept.clone()));
            *columns = kept.iter().map(|&i| columns[i].clone()).collect();
        }
        let (promoted, patterns) = (checker.promoted, checker.patterns);
        let mut derivation = Derivation { build, partition, reads, declared, also, tables, constants, scalars, partitioned_steps, promoted,
                                          patterns };
        derivation.evaluate_constants()?;
        derivation.refuse()?;
        Ok(derivation)
    }

    /// Refused when a refusal's query gives a row: its words and that row's columns.
    fn refuse(&self) -> Result<()> {
        let run = Run { sources: &self.constants, scalars: &self.scalars, promoted: &self.promoted, patterns: &self.patterns };
        for refusal in list(&self.build["refusals"]) {
            let found = run.query(&refusal["query"], None)?;
            if let Some(row) = found.rows.first() {
                let named: serde_json::Map<String, J> = found.columns.iter().cloned().zip(row.iter().map(V::to_json)).collect();
                return Err(format!("{}: {}", refusal["refuse"].as_str().unwrap_or_default(), J::Object(named)));
            }
        }
        Ok(())
    }

    fn evaluate_step(&self, step: &J, sources: &mut HashMap<String, Rc<Relation>>) -> Result<()> {
        let name = step["name"].as_str().unwrap_or_default().to_string();
        let relation = if let Some(query) = step.get("query") {
            Run { sources, scalars: &self.scalars, promoted: &self.promoted, patterns: &self.patterns }.query(query, None)?
        } else if let Some(union) = step.get("union") {
            let run = Run { sources, scalars: &self.scalars, promoted: &self.promoted, patterns: &self.patterns };
            let mut parts = list(union).iter().map(|q| run.query(q, None));
            let mut all = parts.next().ok_or("A union joins two or more queries")??;
            for part in parts { all.rows.extend(part?.rows); }
            all
        } else {
            let recursive = &step["recursive"];
            let start = Run { sources, scalars: &self.scalars, promoted: &self.promoted, patterns: &self.patterns }.query(&recursive["start"], None)?;
            let mut all = start.rows.clone();
            let mut working = start.rows;
            let mut rounds = 0;
            while !working.is_empty() {
                rounds += 1;
                if rounds > MAX_ROUNDS {
                    return Err(format!("Step {name} has not stopped after {MAX_ROUNDS} rounds"));
                }
                sources.insert(name.clone(), Rc::new(Relation { columns: start.columns.clone(), rows: working }));
                working = Run { sources, scalars: &self.scalars, promoted: &self.promoted, patterns: &self.patterns }.query(&recursive["then"], None)?.rows;
                all.extend(working.iter().cloned());
            }
            Relation { columns: start.columns, rows: all }
        };
        sources.insert(name, Rc::new(relation));
        Ok(())
    }

    fn evaluate_constants(&mut self) -> Result<()> {
        // The steps are read in place, never copied: a promoted branch is known by its address in `build`.
        let mut sources = self.constants.clone();
        for (index, step) in list(&self.build["steps"]).iter().enumerate() {
            if !self.partitioned_steps.contains(&index) {
                self.evaluate_step(step, &mut sources)?;
            }
        }
        self.constants = sources;
        Ok(())
    }

    /// Every table's rows for one partition, from one evaluation of the steps: the build's own table first, then each of
    /// `also`, each sorted by its key. `partition` holds each read's rows, each row its cells in the read's column order,
    /// in the read's key order.
    pub fn evaluate_tables(&self, partition: &str) -> Result<String> {
        Ok(J::Array(self.evaluate_rows(partition)?.into_iter().map(rows_json).collect()).to_string())
    }

    fn evaluate_rows(&self, partition: &str) -> Result<Vec<Vec<Vec<V>>>> {
        let given: J = serde_json::from_str(partition).map_err(|e| format!("A partition is JSON: {e}"))?;
        let mut sources = self.constants.clone();
        for ((name, columns), (all, kept)) in self.reads.iter().zip(&self.declared) {
            let rows = list(&given[name]).iter().map(|row| {
                let sent = list(row);
                let picked: Vec<&J>;
                let cells: &[J] = if sent.len() == columns.len() {
                    sent
                } else if sent.len() == *all {
                    picked = kept.iter().map(|&i| &sent[i]).collect();
                    return picked.into_iter().zip(columns).map(|(c, (column, t))| V::from_json(c, t).map_err(|e| format!("{name}.{column}: {e}"))).collect();
                } else {
                    return Err(format!("Read {name}: a row holds one cell a column sent"));
                };
                cells.iter().zip(columns).map(|(c, (column, t))| V::from_json(c, t).map_err(|e| format!("{name}.{column}: {e}"))).collect()
            }).collect::<Result<Vec<Vec<V>>>>()?;
            let names = Rc::new(columns.iter().map(|(c, _)| c.clone()).collect());
            sources.insert(name.clone(), Rc::new(Relation { columns: names, rows }));
        }
        let steps = list(&self.build["steps"]);
        for index in &self.partitioned_steps {
            self.evaluate_step(&steps[*index], &mut sources)?;
        }
        let run = Run { sources: &sources, scalars: &self.scalars, promoted: &self.promoted, patterns: &self.patterns };
        let selects = std::iter::once(&self.build["select"]).chain(list(&self.also).iter().map(|other| &other["select"]));
        selects.zip(&self.tables).map(|(select, (output, key))| {
            let mut rows = run.query(select, None)?.rows.into_iter().map(|row| {
                row.iter().zip(output).map(|(v, (column, t))| v.cast(t).map_err(|e| format!("Column {column}: {e}"))).collect()
            }).collect::<Result<Vec<Vec<V>>>>()?;
            rows.sort_by(|a, b| {
                for &k in key {
                    let found = order(&a[k], &b[k], false);
                    if found != std::cmp::Ordering::Equal { return found; }
                }
                std::cmp::Ordering::Equal
            });
            Ok(rows)
        }).collect()
    }

    /// The column every read is partitioned by.
    pub fn partition(&self) -> &str {
        &self.partition
    }

    /// Each read's columns a partition sends, in order: the ones the build names, and the partition.
    pub fn read_columns(&self) -> Vec<(String, Vec<String>)> {
        self.reads.iter().map(|(name, columns)| (name.clone(), columns.iter().map(|(c, _)| c.clone()).collect())).collect()
    }
}

/// A table's columns and the places of its key columns, its select giving exactly those columns in order.
fn table_of(columns: &J, key: &J, selected: Vec<String>, what: &str) -> Result<(Vec<(String, T)>, Vec<usize>)> {
    let output = typed_columns(columns, what, true)?;
    if selected != output.iter().map(|(c, _)| c.clone()).collect::<Vec<_>>() {
        return Err(format!("{what}: the select gives the table's columns, in order: the table's columns are {:?}", output.iter().map(|(c, _)| c).collect::<Vec<_>>()));
    }
    let key = list(key).iter().map(|k| {
        let k = k.as_str().unwrap_or_default();
        output.iter().position(|(c, _)| c == k).ok_or_else(|| format!("{what}: the key column {k:?} is none of its columns"))
    }).collect::<Result<Vec<usize>>>()?;
    Ok((output, key))
}

fn rows_json(rows: Vec<Vec<V>>) -> J {
    J::Array(rows.into_iter().map(|row| J::Array(row.iter().map(V::to_json).collect())).collect())
}

/// Check a plan without evaluating it.
pub fn check_build(plan: &str) -> Result<String> {
    Derivation::new(plan).map(|d| json!({"partition": d.partition}).to_string())
}
