//! A derived build evaluated by the engine, one partition at a time: every operation of the grammar with its answer
//! written out, SQL's empty values and order, exact numbers, and the refusals that keep partitions apart. Every name
//! and number is invented.

use serde_json::{json, Value};
use source_contract::derivation::{check_build, Derivation};

/// A read `part` (partitioned by `pair_key`) with a whole-number line and a decimal amount.
fn plan(build: Value, columns: Value) -> String {
    let mut build = build;
    build["partition"] = json!("pair_key");
    let names: Vec<Value> = columns.as_array().unwrap().iter().map(|c| c["name"].clone()).collect();
    json!({
        "build": build,
        "reads": {"part": [{"name": "pair_key", "type": "VARCHAR"}, {"name": "line", "type": "BIGINT"},
                           {"name": "amount", "type": "DECIMAL(20,4)"}, {"name": "day", "type": "DATE"}]},
        "columns": columns,
        "key": names,
    }).to_string()
}

/// The build's own table's rows for one partition (the first of `evaluate_tables`).
fn own(derivation: &Derivation, partition: &str) -> Result<String, String> {
    derivation.evaluate_tables(partition).map(|tables| serde_json::from_str::<Value>(&tables).unwrap()[0].to_string())
}

fn rows(part: Value) -> Value {
    json!({"part": part})
}

/// One partition's rows: (line, amount, day).
fn part() -> Value {
    json!([["a", 1, "10.5000", "2020-01-01"], ["a", 2, "-2.2500", "2020-03-01"], ["a", 3, null, "2020-02-01"],
           ["a", 4, "10.5000", null]])
}

/// The rows a select of `column` over `part` gives, one value a line.
fn each(expression: Value, kind: &str) -> Vec<Value> {
    let build = json!({"reads": ["part"], "steps": [], "select": {
        "from": {"source": "part", "as": "p"},
        "columns": [{"pair_key": "p.pair_key"}, {"line": "p.line"}, {"value": expression}]}});
    let columns = json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "line", "type": "BIGINT"}, {"name": "value", "type": kind}]);
    let derivation = Derivation::new(&plan(build, columns)).unwrap();
    let out: Value = serde_json::from_str(&own(&derivation, &rows(part()).to_string()).unwrap()).unwrap();
    out.as_array().unwrap().iter().map(|r| r[2].clone()).collect()
}

fn one(expression: Value, kind: &str) -> Value {
    each(expression, kind)[0].clone()
}

fn refused(build: Value, columns: Value) -> String {
    match Derivation::new(&plan(build, columns)) {
        Ok(_) => panic!("the build was not refused"),
        Err(e) => e,
    }
}

const D: &str = "DECIMAL(30,10)";

#[test]
fn arithmetic_is_exact_and_whole_numbers_stay_whole() {
    assert_eq!(one(json!({"add": ["p.amount", {"decimal": "0.25"}]}), D), json!("10.7500000000"));
    assert_eq!(one(json!({"sub": ["p.line", 3]}), "BIGINT"), json!(-2));
    assert_eq!(one(json!({"mul": ["p.amount", "p.amount", 2]}), D), json!("220.5000000000"));
    assert_eq!(one(json!({"div": [7, 2]}), "BIGINT"), json!(3)); // a whole number divided by one drops its remainder
    assert_eq!(one(json!({"div": [{"decimal": "1"}, 3]}), D), json!("0.3333333333"));
    assert_eq!(one(json!({"div": [{"decimal": "2"}, 3]}), D), json!("0.6666666667")); // half away from zero
    assert_eq!(each(json!({"add": ["p.amount", 1]}), D)[2], Value::Null); // an empty operand empties the result
}

#[test]
fn an_overflow_or_a_division_by_zero_stops_the_build() {
    let overflow = json!({"mul": [9223372036854775807i64, 2]});
    let build = json!({"reads": ["part"], "steps": [], "select": {"from": {"source": "part", "as": "p"},
        "columns": [{"pair_key": "p.pair_key"}, {"value": overflow}]}});
    let derivation = Derivation::new(&plan(build, json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "value", "type": "BIGINT"}]))).unwrap();
    assert!(own(&derivation, &rows(part()).to_string()).unwrap_err().contains("overflows"));
    let build = json!({"reads": ["part"], "steps": [], "select": {"from": {"source": "part", "as": "p"},
        "columns": [{"pair_key": "p.pair_key"}, {"value": {"div": ["p.amount", 0]}}]}});
    let derivation = Derivation::new(&plan(build, json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "value", "type": D}]))).unwrap();
    assert!(own(&derivation, &rows(part()).to_string()).unwrap_err().contains("division by zero"));
}

#[test]
fn comparisons_and_logic_are_three_valued() {
    let flag = |condition: Value| each(json!({"case": {"when": [[condition, {"text": "yes"}]], "else": {"text": "no"}}}), "VARCHAR");
    assert_eq!(flag(json!({"gt": ["p.amount", 0]})), vec![json!("yes"), json!("no"), json!("no"), json!("yes")]);
    assert_eq!(flag(json!({"eq": ["p.amount", {"decimal": "10.5"}]}))[0], json!("yes")); // 10.5000 is 10.5
    assert_eq!(flag(json!({"ne": ["p.line", 2]}))[1], json!("no"));
    assert_eq!(flag(json!({"le": ["p.line", 2]}))[1], json!("yes"));
    assert_eq!(flag(json!({"ge": ["p.line", 3]}))[1], json!("no"));
    assert_eq!(flag(json!({"lt": ["p.day", "p.day"]}))[0], json!("no"));
    // An empty amount: `gt` is empty, `or true` is true, `and false` is false, `not` stays empty.
    let three = |op: Value| each(json!({"case": {"when": [[op, 1]], "else": 0}}), "BIGINT")[2].clone();
    assert_eq!(three(json!({"or": [{"gt": ["p.amount", 0]}, true]})), json!(1));
    assert_eq!(three(json!({"and": [{"gt": ["p.amount", 0]}, false]})), json!(0));
    assert_eq!(three(json!({"and": [{"gt": ["p.amount", 0]}, true]})), json!(0));
    assert_eq!(each(json!({"not": {"gt": ["p.amount", 0]}}), "BOOLEAN")[2], Value::Null);
    assert_eq!(each(json!({"is_null": "p.amount"}), "BOOLEAN"), vec![json!(false), json!(false), json!(true), json!(false)]);
}

#[test]
fn values_casts_and_functions() {
    assert_eq!(one(json!({"decimal": "0.02"}), "DECIMAL(10,4)"), json!("0.0200"));
    assert_eq!(one(json!({"text": "x"}), "VARCHAR"), json!("x"));
    assert_eq!(each(json!({"abs": "p.amount"}), D)[1], json!("2.2500000000"));
    assert_eq!(one(json!({"round": [{"decimal": "2.345"}, 2]}), D), json!("2.3500000000"));
    assert_eq!(one(json!({"round": [{"decimal": "-2.345"}, 2]}), D), json!("-2.3500000000"));
    assert_eq!(one(json!({"round": [{"decimal": "1250"}, -2]}), D), json!("1300.0000000000"));
    assert_eq!(each(json!({"coalesce": ["p.amount", 0]}), D)[2], json!("0.0000000000"));
    assert_eq!(one(json!({"cast": [{"text": "7"}, "DECIMAL(20,4)"]}), "DECIMAL(20,4)"), json!("7.0000"));
    assert_eq!(one(json!({"cast": [{"decimal": "2.5"}, "BIGINT"]}), "BIGINT"), json!(3));
    assert_eq!(one(json!({"cast": ["p.amount", "VARCHAR"]}), "VARCHAR"), json!("10.5000"));
    assert_eq!(one(json!({"add_days": ["p.day", 400]}), "DATE"), json!("2021-02-04"));
    let between = each(json!({"between": ["p.day", {"cast": [{"text": "2020-01-01"}, "DATE"]}, {"cast": [{"text": "2020-02-01"}, "DATE"]}]}), "BOOLEAN");
    assert_eq!(between, vec![json!(true), json!(false), json!(true), Value::Null]);
    assert_eq!(one(json!({"case": {"when": [[false, 1]]}}), "BIGINT"), Value::Null);
}

#[test]
fn a_choice_between_a_decimal_and_a_whole_number_is_a_decimal() {
    // As in SQL, the type of coalesce, case and lag is their branches' common type, whichever branch a row takes: the
    // empty amount (line 3) takes the whole number 1, which divides as the decimal 1.
    let third = |choice: Value| each(json!({"div": [choice, 3]}), D);
    assert_eq!(third(json!({"coalesce": ["p.amount", 1]}))[2], json!("0.3333333333"));
    assert_eq!(third(json!({"case": {"when": [[{"eq": ["p.line", 3]}, 1]], "else": "p.amount"}}))[2], json!("0.3333333333"));
    assert_eq!(third(json!({"window": {"function": "lag", "args": ["p.amount", 1, 1], "partition_by": ["p.pair_key"],
                                       "order_by": [{"asc": "p.line"}]}}))[0], json!("0.3333333333"));
    // Through a step: its column is a decimal, so the select divides it as one.
    let build = json!({"reads": ["part"], "steps": [{"name": "chosen", "query": {"from": {"source": "part", "as": "p"},
            "columns": [{"pair_key": "p.pair_key"}, {"line": "p.line"}, {"value": {"coalesce": ["p.amount", 1]}}]}}],
        "select": {"from": {"source": "chosen", "as": "c"},
                   "columns": [{"pair_key": "c.pair_key"}, {"line": "c.line"}, {"value": {"div": ["c.value", 3]}}]}});
    let columns = json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "line", "type": "BIGINT"}, {"name": "value", "type": D}]);
    let out: Value = serde_json::from_str(&own(&Derivation::new(&plan(build, columns)).unwrap(), &rows(part()).to_string()).unwrap()).unwrap();
    assert_eq!(out[2][2], json!("0.3333333333"));
    // A recursive step's column has start's type, as in SQL: then giving a decimal where start gives a whole number is
    // refused, and start cast to a decimal counts on in halves.
    let halves = |start: Value| json!({"reads": ["part"], "steps": [{"name": "halves", "recursive": {
        "start": {"from": {"source": "part", "as": "p"}, "where": {"eq": ["p.line", 1]}, "columns": [{"pair_key": "p.pair_key"}, {"n": start}]},
        "then": {"from": {"source": "halves", "as": "h"}, "where": {"lt": ["h.n", 2]},
                 "columns": [{"pair_key": "h.pair_key"}, {"n": {"add": ["h.n", {"decimal": "0.5"}]}}]}}}],
        "select": {"from": {"source": "halves", "as": "h"}, "columns": [{"pair_key": "h.pair_key"}, {"n": {"div": ["h.n", 2]}}]}});
    let columns = json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "n", "type": "DECIMAL(10,2)"}]);
    assert!(refused(halves(json!(1)), columns.clone()).contains("then gives n a decimal where start gives a whole number"));
    let derivation = Derivation::new(&plan(halves(json!({"cast": [1, "DECIMAL(10,2)"]})), columns)).unwrap();
    assert_eq!(own(&derivation, &rows(part()).to_string()).unwrap(), r#"[["a","0.50"],["a","0.75"],["a","1.00"]]"#);
    // then's whole number under start's decimal is a decimal: 2 / 3 is 0.6667, not 0.
    let build = json!({"reads": ["part"], "steps": [{"name": "steps", "recursive": {
        "start": {"from": {"source": "part", "as": "p"}, "where": {"eq": ["p.line", 1]},
                  "columns": [{"pair_key": "p.pair_key"}, {"n": {"cast": [1, "DECIMAL(10,2)"]}}]},
        "then": {"from": {"source": "steps", "as": "s"}, "where": {"lt": ["s.n", 2]}, "columns": [{"pair_key": "s.pair_key"}, {"n": 2}]}}}],
        "select": {"from": {"source": "steps", "as": "s"}, "columns": [{"pair_key": "s.pair_key"}, {"n": {"div": ["s.n", 3]}}]}});
    let derivation = Derivation::new(&plan(build, json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "n", "type": "DECIMAL(10,4)"}]))).unwrap();
    assert_eq!(own(&derivation, &rows(part()).to_string()).unwrap(), r#"[["a","0.3333"],["a","0.6667"]]"#);
    // Two whole numbers stay whole: their quotient drops its remainder.
    assert_eq!(each(json!({"div": [{"coalesce": ["p.line", 1]}, 3]}), "BIGINT")[0], json!(0));
}

#[test]
fn text_patterns_joined_text_and_the_parts_of_a_date() {
    let text = |t: &str| json!({"text": t});
    let like = |a: Value, b: Value| one(json!({"like": [a, b]}), "BOOLEAN");
    assert_eq!(like(text("10-K/A"), text("10-K/%")), json!(true));
    assert_eq!(like(text("10-K"), text("10-K/%")), json!(false));
    assert_eq!(like(text("10-K"), text("10-K")), json!(true)); // no wildcard: the same text
    assert_eq!(like(text("USD/shares"), text("%/shares")), json!(true));
    assert_eq!(like(text("abc"), text("a_c")), json!(true)); // _ is one character
    assert_eq!(like(text("ac"), text("a_c")), json!(false));
    assert_eq!(like(text("ABC"), text("abc")), json!(false)); // case counts
    assert_eq!(like(Value::Null, text("%")), Value::Null);
    assert_eq!(like(text("50%"), text(r"50\%")), json!(true)); // a backslash makes the next character itself
    assert_eq!(like(text("500"), text(r"50\%")), json!(false));
    assert_eq!(like(text(""), text("")), json!(true));
    assert_eq!(one(json!({"concat": [text("dei"), text(":"), text("Shares")]}), "VARCHAR"), json!("dei:Shares"));
    assert_eq!(one(json!({"concat": [text("dei"), Value::Null, text(":")]}), "VARCHAR"), json!("dei:")); // as SQL's concat(), an empty value is skipped
    // days: 2020 is a leap year, so January 1 to March 1 is 31 + 29 days.
    let since_new_year = each(json!({"days_between": [{"cast": [text("2020-01-01"), "DATE"]}, "p.day"]}), "BIGINT");
    assert_eq!(since_new_year, vec![json!(0), json!(60), json!(31), Value::Null]);
    assert_eq!(each(json!({"month": "p.day"}), "BIGINT"), vec![json!(1), json!(3), json!(2), Value::Null]);
    assert_eq!(each(json!({"year": "p.day"}), "BIGINT"), vec![json!(2020), json!(2020), json!(2020), Value::Null]);
}

#[test]
fn a_union_step_keeps_every_row_of_each_query() {
    let union = |branches: Value| json!({"reads": ["part"], "steps": [{"name": "both", "union": branches}],
        "select": {"from": {"source": "both", "as": "b"}, "columns": [{"pair_key": "b.pair_key"}, {"n": {"div": ["b.n", 2]}}]}});
    let early = json!({"from": {"source": "part", "as": "p"}, "where": {"le": ["p.line", 2]}, "columns": [{"pair_key": "p.pair_key"}, {"n": "p.line"}]});
    let half = json!({"from": {"source": "part", "as": "p"}, "where": {"eq": ["p.line", 4]},
                      "columns": [{"pair_key": "p.pair_key"}, {"n": {"decimal": "0.5"}}]});
    let columns = json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "n", "type": "DECIMAL(10,2)"}]);
    // A whole number beside a decimal is a decimal: 1 / 2 is 0.50, not 0.
    let derivation = Derivation::new(&plan(union(json!([early, half])), columns.clone())).unwrap();
    assert_eq!(own(&derivation, &rows(part()).to_string()).unwrap(), r#"[["a","0.25"],["a","0.50"],["a","1.00"]]"#);
    // Every row of each query, a repeated one too.
    let twice = Derivation::new(&plan(union(json!([early, early])), columns.clone())).unwrap();
    let out: Value = serde_json::from_str(&own(&twice, &rows(part()).to_string()).unwrap()).unwrap();
    assert_eq!(out.as_array().unwrap().len(), 4);
    let other = json!({"from": {"source": "part", "as": "p"}, "columns": [{"pair_key": "p.pair_key"}, {"m": "p.line"}]});
    assert!(refused(union(json!([early, other])), columns.clone()).contains("each query of a union gives the same columns"));
    assert!(refused(union(json!([early])), columns.clone()).contains("a union joins two or more queries"));
    let named = json!({"from": {"source": "part", "as": "p"}, "columns": [{"pair_key": "p.pair_key"}, {"n": "p.pair_key"}]});
    assert!(refused(union(json!([early, named])), columns.clone()).contains("n is a number in one query of the union and not in another"));
    let build = json!({"reads": ["part"], "values": {"kept": {"columns": [{"name": "line", "type": "BIGINT"}], "rows": [[1]]}},
        "steps": [{"name": "both", "union": [early,
            {"from": {"source": "kept", "as": "k"}, "columns": [{"pair_key": {"text": "a"}}, {"n": "k.line"}]}]}],
        "select": {"from": {"source": "both", "as": "b"}, "columns": [{"pair_key": "b.pair_key"}, {"n": "b.n"}]}});
    assert!(refused(build, columns).contains("every query of a union reads a partitioned source, or none does"));
}

fn grouped(columns: Value, kinds: Value, part_rows: Value) -> Value {
    let build = json!({"reads": ["part"], "steps": [], "select": {"from": {"source": "part", "as": "p"},
        "group_by": ["p.pair_key"], "columns": columns}});
    let derivation = Derivation::new(&plan(build, kinds)).unwrap();
    serde_json::from_str(&own(&derivation, &rows(part_rows).to_string()).unwrap()).unwrap()
}

#[test]
fn aggregates_skip_empty_values() {
    let out = grouped(
        json!([{"pair_key": "p.pair_key"}, {"total": {"sum": "p.amount"}}, {"low": {"min": "p.amount"}}, {"high": {"max": "p.day"}},
               {"rows": {"count": "*"}}, {"amounts": {"count": "p.amount"}}, {"kinds": {"count_distinct": "p.amount"}}]),
        json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "total", "type": D}, {"name": "low", "type": D},
               {"name": "high", "type": "DATE"}, {"name": "rows", "type": "BIGINT"}, {"name": "amounts", "type": "BIGINT"},
               {"name": "kinds", "type": "BIGINT"}]),
        part());
    assert_eq!(out, json!([["a", "18.7500000000", "-2.2500000000", "2020-03-01", 4, 3, 2]]));
}

#[test]
fn having_keeps_the_groups_it_names() {
    let build = json!({"reads": ["part"], "steps": [], "select": {"from": {"source": "part", "as": "p"},
        "group_by": ["p.pair_key"], "having": {"gt": [{"count": "*"}, 9]}, "columns": [{"pair_key": "p.pair_key"}]}});
    let derivation = Derivation::new(&plan(build, json!([{"name": "pair_key", "type": "VARCHAR"}]))).unwrap();
    assert_eq!(own(&derivation, &rows(part()).to_string()).unwrap(), "[]");
}

fn window(function: &str, args: Value, order: Value) -> Vec<Value> {
    each(json!({"window": {"function": function, "args": args, "partition_by": ["p.pair_key"], "order_by": order}}),
         if ["row_number", "rank", "count"].contains(&function) { "BIGINT" } else { D })
}

#[test]
fn windows_order_empty_values_last_ascending_and_first_descending() {
    // lines 1..4 by amount ascending: 2 (-2.25), 1 and 4 (10.5, a tie kept in arriving order), 3 (empty, last)
    assert_eq!(window("row_number", json!([]), json!([{"asc": "p.amount"}])), vec![json!(2), json!(1), json!(4), json!(3)]);
    assert_eq!(window("rank", json!([]), json!([{"asc": "p.amount"}])), vec![json!(2), json!(1), json!(4), json!(2)]);
    assert_eq!(window("row_number", json!([]), json!([{"desc": "p.amount"}])), vec![json!(2), json!(4), json!(1), json!(3)]);
    assert_eq!(window("lag", json!(["p.amount"]), json!([{"asc": "p.line"}])),
               vec![Value::Null, json!("10.5000000000"), json!("-2.2500000000"), Value::Null]);
    assert_eq!(window("lead", json!(["p.amount", 2, {"decimal": "0"}]), json!([{"asc": "p.line"}])),
               vec![Value::Null, json!("10.5000000000"), json!("0.0000000000"), json!("0.0000000000")]);
    // A running total counts every peer: the two 10.5 rows end together.
    assert_eq!(window("sum", json!(["p.amount"]), json!([{"asc": "p.amount"}])),
               vec![json!("18.7500000000"), json!("-2.2500000000"), json!("18.7500000000"), json!("18.7500000000")]);
    assert_eq!(window("count", json!(["p.amount"]), json!([])), vec![json!(3); 4]);
    assert_eq!(window("min", json!(["p.amount"]), json!([])), vec![json!("-2.2500000000"); 4]);
    assert_eq!(window("max", json!(["p.line"]), json!([{"asc": "p.line"}])), vec![json!("1.0000000000"), json!("2.0000000000"), json!("3.0000000000"), json!("4.0000000000")]);
}

fn with_kept(select: Value, kinds: Value) -> Value {
    let mut build = json!({"reads": ["part"], "steps": [], "select": select});
    if select.to_string().contains("\"source\":\"kept\"") {
        build["values"] = json!({"kept": {"columns": [{"name": "line", "type": "BIGINT"}], "rows": [[1], [3], [9]]}});
    }
    let derivation = Derivation::new(&plan(build, kinds)).unwrap();
    serde_json::from_str(&own(&derivation, &rows(part()).to_string()).unwrap()).unwrap()
}

#[test]
fn joins_subqueries_and_distinct() {
    let kinds = json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "line", "type": "BIGINT"}, {"name": "kept", "type": "BIGINT"}]);
    let inner = with_kept(json!({"from": {"source": "part", "as": "p"},
        "join": [{"source": "kept", "as": "k", "on": {"eq": ["k.line", "p.line"]}}],
        "columns": [{"pair_key": "p.pair_key"}, {"line": "p.line"}, {"kept": "k.line"}]}), kinds.clone());
    assert_eq!(inner, json!([["a", 1, 1], ["a", 3, 3]]));
    let left = with_kept(json!({"from": {"source": "part", "as": "p"},
        "join": [{"source": "kept", "as": "k", "on": {"eq": ["k.line", "p.line"]}, "left": true}],
        "columns": [{"pair_key": "p.pair_key"}, {"line": "p.line"}, {"kept": "k.line"}]}), kinds.clone());
    assert_eq!(left, json!([["a", 1, 1], ["a", 2, null], ["a", 3, 3], ["a", 4, null]]));
    let cross = with_kept(json!({"from": {"source": "part", "as": "p"},
        "join": [{"source": "kept", "as": "k", "on": true}], "where": {"eq": ["p.line", 2]},
        "columns": [{"pair_key": "p.pair_key"}, {"line": "p.line"}, {"kept": "k.line"}]}), json!([
            {"name": "pair_key", "type": "VARCHAR"}, {"name": "line", "type": "BIGINT"}, {"name": "kept", "type": "BIGINT"}]));
    assert_eq!(cross.as_array().unwrap().len(), 3);
    let flagged = |condition: Value| with_kept(json!({"from": {"source": "part", "as": "p"},
        "columns": [{"pair_key": "p.pair_key"}, {"line": "p.line"}, {"kept": {"case": {"when": [[condition, 1]], "else": 0}}}]}), kinds.clone());
    let lines = |out: Value| out.as_array().unwrap().iter().map(|r| r[2].clone()).collect::<Vec<_>>();
    assert_eq!(lines(flagged(json!({"in": ["p.line", {"from": {"source": "kept", "as": "k"}, "columns": [{"line": "k.line"}]}]}))),
               vec![json!(1), json!(0), json!(1), json!(0)]);
    assert_eq!(lines(flagged(json!({"exists": {"from": {"source": "part", "as": "q"},
        "where": {"and": [{"eq": ["q.pair_key", "p.pair_key"]}, {"gt": ["q.line", "p.line"]}]}, "columns": [{"x": 1}]}}))),
               vec![json!(1), json!(1), json!(1), json!(0)]);
    let distinct = with_kept(json!({"from": {"source": "part", "as": "p"}, "distinct": true,
        "columns": [{"pair_key": "p.pair_key"}, {"amount": "p.amount"}]}),
        json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "amount", "type": "DECIMAL(20,4)"}]));
    assert_eq!(distinct.as_array().unwrap().len(), 3); // 10.5 twice, -2.25, empty
}

#[test]
fn a_recursive_step_reads_its_own_rows_until_none_come() {
    let build = json!({"reads": ["part"], "steps": [{"name": "counted", "recursive": {
        "start": {"from": {"source": "part", "as": "p"}, "where": {"eq": ["p.line", 1]}, "columns": [{"pair_key": "p.pair_key"}, {"n": 1}]},
        "then": {"from": {"source": "counted", "as": "c"}, "where": {"lt": ["c.n", 3]},
                 "columns": [{"pair_key": "c.pair_key"}, {"n": {"add": ["c.n", 1]}}]}}}],
        "select": {"from": {"source": "counted", "as": "c"}, "columns": [{"pair_key": "c.pair_key"}, {"n": "c.n"}]}});
    let derivation = Derivation::new(&plan(build, json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "n", "type": "BIGINT"}]))).unwrap();
    assert_eq!(own(&derivation, &rows(part()).to_string()).unwrap(), r#"[["a",1],["a",2],["a",3]]"#);
}

#[test]
fn each_partition_is_evaluated_alone_and_values_once() {
    let build = json!({"reads": ["part"], "values": {"scale": {"type": "DECIMAL(10,4)", "value": "2"}},
        "steps": [{"name": "doubled", "query": {"from": {"source": "part", "as": "p"}, "group_by": ["p.pair_key"],
                   "columns": [{"pair_key": "p.pair_key"}, {"total": {"mul": [{"sum": "p.amount"}, "scale"]}}]}}],
        "select": {"from": {"source": "doubled", "as": "d"}, "columns": [{"pair_key": "d.pair_key"}, {"total": "d.total"}]}});
    let derivation = Derivation::new(&plan(build, json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "total", "type": "DECIMAL(20,4)"}]))).unwrap();
    assert_eq!(own(&derivation, &rows(part()).to_string()).unwrap(), r#"[["a","37.5000"]]"#);
    assert_eq!(own(&derivation, &rows(json!([["b", 1, "1", "2020-01-01"]])).to_string()).unwrap(), r#"[["b","2.0000"]]"#);
}

fn kinds() -> Value {
    json!([{"name": "pair_key", "type": "VARCHAR"}])
}

#[test]
fn a_build_that_would_compare_two_partitions_is_refused() {
    let base = |query: Value| json!({"reads": ["part"], "steps": [], "select": query});
    let join = base(json!({"from": {"source": "part", "as": "p"}, "join": [{"source": "part", "as": "q", "on": {"eq": ["q.line", "p.line"]}}],
        "columns": [{"pair_key": "p.pair_key"}]}));
    assert!(refused(join, kinds()).contains("equates q.pair_key"));
    let group = base(json!({"from": {"source": "part", "as": "p"}, "group_by": ["p.line"], "columns": [{"pair_key": {"max": "p.pair_key"}}]}));
    assert!(refused(group, kinds()).contains("groups by its pair_key"));
    let total = base(json!({"from": {"source": "part", "as": "p"}, "columns": [{"pair_key": {"max": "p.pair_key"}}]}));
    assert!(refused(total, kinds()).contains("groups by its pair_key"));
    let window = base(json!({"from": {"source": "part", "as": "p"}, "columns": [{"pair_key": "p.pair_key"},
        {"n": {"window": {"function": "row_number", "order_by": [{"asc": "p.line"}]}}}]}));
    assert!(refused(window, json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "n", "type": "BIGINT"}])).contains("partitioned by its pair_key"));
    let loose = base(json!({"from": {"source": "part", "as": "p"}, "where": {"exists": {"from": {"source": "part", "as": "q"},
        "where": {"gt": ["q.line", "p.line"]}, "columns": [{"x": 1}]}}, "columns": [{"pair_key": "p.pair_key"}]}));
    assert!(refused(loose, kinds()).contains("equates its pair_key"));
    let renamed = base(json!({"from": {"source": "part", "as": "p"}, "columns": [{"pair_key": {"text": "x"}}]}));
    assert!(refused(renamed, kinds()).contains("gives its pair_key"));
    let constant = json!({"reads": ["part"], "values": {"v": {"columns": [{"name": "pair_key", "type": "VARCHAR"}], "rows": [["x"]]}},
        "steps": [{"name": "s", "query": {"from": {"source": "part", "as": "p"}, "columns": [{"pair_key": "p.pair_key"}]}}],
        "select": {"from": {"source": "v", "as": "v"}, "columns": [{"pair_key": "v.pair_key"}]}});
    assert!(refused(constant, kinds()).contains("select reads a partitioned source"));
}

#[test]
fn a_build_beyond_its_declaration_or_its_grammar_is_refused() {
    let select = |columns: Value| json!({"reads": ["part"], "steps": [], "select": {"from": {"source": "part", "as": "p"}, "columns": columns}});
    let two = json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "v", "type": D}]);
    assert!(refused(select(json!([{"pair_key": "p.pair_key"}, {"v": {"sql": "1"}}])), two.clone()).contains("no operation"));
    assert!(refused(select(json!([{"pair_key": "p.pair_key"}, {"v": 1.5}])), two.clone()).contains("a column, a value, or one operation"));
    assert!(refused(select(json!([{"pair_key": "p.pair_key"}, {"v": "x.amount"}])), two.clone()).contains("alias \"x\""));
    assert!(refused(select(json!([{"pair_key": "p.pair_key"}, {"v": "p.missing"}])), two.clone()).contains("p holds"));
    assert!(refused(select(json!([{"pair_key": "p.pair_key"}, {"v": {"decimal": "NaN"}}])), two.clone()).contains("finite number"));
    assert!(refused(select(json!([{"pair_key": "p.pair_key"}])), two.clone()).contains("the table's columns are"));
    let unused = json!({"reads": ["part"], "values": {"spare": {"type": "BIGINT", "value": 1}}, "steps": [],
        "select": {"from": {"source": "part", "as": "p"}, "columns": [{"pair_key": "p.pair_key"}]}});
    assert!(refused(unused, kinds()).contains("never reads"));
    let float = json!({"reads": ["part"], "values": {"v": {"type": "DECIMAL(10,4)", "value": 1.5}}, "steps": [],
        "select": {"from": {"source": "part", "as": "p"}, "columns": [{"pair_key": "p.pair_key"}, {"v": "v"}]}});
    assert!(refused(float, two.clone()).contains("Value v"));
    let floating = json!({"reads": ["part"], "values": {"v": {"type": "DOUBLE", "value": "1"}}, "steps": [],
        "select": {"from": {"source": "part", "as": "p"}, "columns": [{"pair_key": "p.pair_key"}, {"v": "v"}]}});
    assert!(refused(floating, two).contains("No derived type"));
    assert!(check_build(&plan(json!({"reads": ["part"], "steps": [], "select": {"from": {"source": "part", "as": "p"},
        "columns": [{"pair_key": "p.pair_key"}]}}), kinds())).is_ok());
}

/// The error evaluating `expression` over `part` gives.
fn failed(expression: Value, kind: &str) -> String {
    let build = json!({"reads": ["part"], "steps": [], "select": {"from": {"source": "part", "as": "p"},
        "columns": [{"pair_key": "p.pair_key"}, {"value": expression}]}});
    let derivation = Derivation::new(&plan(build, json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "value", "type": kind}]))).unwrap();
    own(&derivation, &rows(part()).to_string()).unwrap_err()
}

#[test]
fn numbers_dates_and_text_answer_as_sql_does() {
    // A sum of whole numbers is exact, so dividing it keeps the fraction: lines 1 to 4 sum to 10, over 4 rows.
    let mean = grouped(json!([{"pair_key": "p.pair_key"}, {"mean": {"div": [{"sum": "p.line"}, {"count": "*"}]}}]),
                       json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "mean", "type": D}]), part());
    assert_eq!(mean, json!([["a", "2.5000000000"]]));
    assert_eq!(one(json!({"cast": [{"round": [{"decimal": "1.5"}, 3]}, "VARCHAR"]}), "VARCHAR"), json!("1.500"));
    assert_eq!(one(json!({"round": [{"ln": {"decimal": "10"}}, 10]}), D), json!("2.3025850930"));
    assert_eq!(one(json!({"round": [{"exp": 1}, 10]}), D), json!("2.7182818285"));
    assert_eq!(one(json!({"ln": 1}), D), json!("0.0000000000"));
    assert_eq!(each(json!({"exp": "p.amount"}), D)[2], Value::Null);
    assert!(failed(json!({"ln": 0}), D).contains("not above zero"));
    assert_eq!(one(json!({"cast": [{"cast": ["p.day", "TIMESTAMP"]}, "VARCHAR"]}), "VARCHAR"), json!("2020-01-01 00:00:00"));
    assert!(failed(json!({"cast": [{"decimal": "123.45"}, "DECIMAL(4,2)"]}), "DECIMAL(4,2)").contains("overflows DECIMAL(4,2)"));
    assert!(failed(json!({"add_days": ["p.day", 9223372036854775807i64]}), "DATE").contains("out of range"));
    // A lag whose offset is empty is empty.
    assert_eq!(window("lag", json!(["p.amount", null]), json!([{"asc": "p.line"}])), vec![Value::Null; 4]);
    // An order over values of two kinds is refused, not taken as a tie.
    let mixed = json!({"case": {"when": [[{"eq": ["p.line", 1]}, {"text": "x"}]], "else": "p.line"}});
    assert!(failed(json!({"window": {"function": "row_number", "partition_by": ["p.pair_key"], "order_by": [{"asc": mixed}]}}), "BIGINT")
        .contains("cannot be compared"));
}

#[test]
fn a_date_joins_the_timestamp_of_its_midnight() {
    let build = json!({"reads": ["part"], "values": {"midnights": {"columns": [{"name": "at", "type": "TIMESTAMP"}], "rows": [["2020-01-01T00:00:00"], ["2020-02-01T00:00:01"]]}},
        "steps": [], "select": {"from": {"source": "part", "as": "p"}, "join": [{"source": "midnights", "as": "m", "on": {"eq": ["m.at", "p.day"]}}],
        "columns": [{"pair_key": "p.pair_key"}, {"line": "p.line"}]}});
    let derivation = Derivation::new(&plan(build, json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "line", "type": "BIGINT"}]))).unwrap();
    assert_eq!(own(&derivation, &rows(part()).to_string()).unwrap(), r#"[["a",1]]"#);
}

#[test]
fn in_over_no_rows_is_false_even_for_an_empty_value() {
    let kinds = json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "line", "type": "BIGINT"}, {"name": "kept", "type": "BIGINT"}]);
    let flagged = |condition: Value| with_kept(json!({"from": {"source": "part", "as": "p"},
        "columns": [{"pair_key": "p.pair_key"}, {"line": "p.line"}, {"kept": {"case": {"when": [[condition, 1]], "else": 0}}}]}), kinds.clone());
    let none = json!({"from": {"source": "kept", "as": "k"}, "where": {"eq": ["k.line", 0]}, "columns": [{"line": "k.line"}]});
    let some = json!({"from": {"source": "kept", "as": "k"}, "columns": [{"line": "k.line"}]});
    let lines = |out: Value| out.as_array().unwrap().iter().map(|r| r[2].clone()).collect::<Vec<_>>();
    assert_eq!(lines(flagged(json!({"not": {"in": [null, none]}}))), vec![json!(1); 4]);
    assert_eq!(lines(flagged(json!({"not": {"in": [null, some]}}))), vec![json!(0); 4]); // empty: neither kept nor not
}

#[test]
fn a_query_sql_would_refuse_or_that_would_repeat_rows_in_every_partition_is_refused() {
    let base = |query: Value| json!({"reads": ["part"], "steps": [], "select": query});
    let two = json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "line", "type": "BIGINT"}]);
    let loose = base(json!({"from": {"source": "part", "as": "p"}, "group_by": ["p.pair_key"], "columns": [{"pair_key": "p.pair_key"}, {"line": "p.line"}]}));
    assert!(refused(loose, two.clone()).contains("p.line is read outside an aggregate"));
    let having = base(json!({"from": {"source": "part", "as": "p"}, "having": {"gt": ["p.line", 1]}, "columns": [{"pair_key": "p.pair_key"}]}));
    assert!(refused(having, kinds()).contains("having keeps the groups"));
    // An aggregate or a window inside a one-expression operation is found.
    let total = base(json!({"from": {"source": "part", "as": "p"}, "columns": [{"pair_key": {"max": "p.pair_key"}}, {"line": {"abs": {"sum": "p.line"}}}]}));
    assert!(refused(total, two.clone()).contains("groups by its pair_key"));
    let window = base(json!({"from": {"source": "part", "as": "p"}, "columns": [{"pair_key": "p.pair_key"},
        {"line": {"abs": {"window": {"function": "row_number", "order_by": [{"asc": "p.line"}]}}}}]}));
    assert!(refused(window, two.clone()).contains("partitioned by its pair_key"));
    let kept = json!({"kept": {"columns": [{"name": "line", "type": "BIGINT"}], "rows": [[1]]}});
    let left = json!({"reads": ["part"], "values": kept, "steps": [], "select": {"from": {"source": "kept", "as": "k"},
        "join": [{"source": "part", "as": "p", "on": {"eq": ["p.line", "k.line"]}, "left": true}],
        "columns": [{"pair_key": "p.pair_key"}, {"line": "k.line"}]}});
    assert!(refused(left, two.clone()).contains("left join"));
    let cross = json!({"reads": ["part"], "values": kept, "steps": [], "select": {"from": {"source": "kept", "as": "k"},
        "join": [{"source": "part", "as": "p", "on": true}], "columns": [{"pair_key": "p.pair_key"}, {"line": "k.line"}]}});
    assert!(refused(cross, two.clone()).contains("on: true"));
    let recursive = json!({"reads": ["part"], "values": {"seed": {"columns": [{"name": "pair_key", "type": "VARCHAR"}], "rows": [["a"]]}},
        "steps": [{"name": "grown", "recursive": {
            "start": {"from": {"source": "seed", "as": "s"}, "columns": [{"pair_key": "s.pair_key"}]},
            "then": {"from": {"source": "grown", "as": "g"}, "join": [{"source": "part", "as": "p", "on": {"eq": ["p.pair_key", "g.pair_key"]}}],
                     "where": {"eq": ["p.line", 9]}, "columns": [{"pair_key": "p.pair_key"}]}}}],
        "select": {"from": {"source": "grown", "as": "g"}, "columns": [{"pair_key": "g.pair_key"}]}});
    assert!(refused(recursive, kinds()).contains("start does too"));
}


#[test]
fn a_build_that_takes_another_s_steps_may_leave_their_declarations_unread() {
    // The steps declare `kept`, which only the other table's select reads.
    let build = |taken: bool| {
        let mut build = json!({"reads": ["part"], "values": {"kept": {"columns": [{"name": "line", "type": "BIGINT"}], "rows": [[1]]}},
            "steps": [{"name": "lines", "query": {"from": {"source": "part", "as": "p"}, "columns": [{"pair_key": "p.pair_key"}, {"line": "p.line"}]}}],
            "select": {"from": {"source": "lines", "as": "l"}, "group_by": ["l.pair_key"],
                       "columns": [{"pair_key": "l.pair_key"}, {"n": {"count": "*"}}]}});
        if taken {
            // The other table's select, which reads `kept`.
            build["steps_of"] = json!({"table": "pair_lines", "select": {"from": {"source": "lines", "as": "l"},
                "join": [{"source": "kept", "as": "k", "on": {"eq": ["k.line", "l.line"]}}],
                "columns": [{"pair_key": "l.pair_key"}, {"line": "l.line"}]}});
        }
        build
    };
    let columns = json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "n", "type": "BIGINT"}]);
    assert!(refused(build(false), columns.clone()).contains("A build declares what it never reads"));
    let derivation = Derivation::new(&plan(build(true), columns.clone())).unwrap();
    assert_eq!(own(&derivation, &rows(part()).to_string()).unwrap(), r#"[["a",4]]"#);
    // steps_of names the other select, which is checked: it cannot excuse a declaration nothing reads.
    let mut idle = build(true);
    idle["steps_of"]["select"]["join"] = json!([]);
    assert!(refused(idle, columns.clone()).contains("A build declares what it never reads"));
    let mut wrong = build(true);
    wrong["steps_of"]["select"]["columns"] = json!([{"pair_key": "l.pair_key"}, {"line": "l.lien"}]);
    assert!(refused(wrong, columns.clone()).contains("l.lien"));
    let mut bare = build(true);
    bare["steps_of"] = json!("pair_lines");
    assert!(refused(bare, columns).contains("steps_of, the table whose steps it takes and that table's select"));
}

#[test]
fn every_table_built_from_the_same_steps_comes_from_one_evaluation() {
    let build = json!({"reads": ["part"], "partition": "pair_key",
        "steps": [{"name": "kept", "query": {"from": {"source": "part", "as": "p"}, "where": {"not": {"is_null": "p.amount"}},
                   "columns": [{"pair_key": "p.pair_key"}, {"line": "p.line"}, {"amount": "p.amount"}]}}],
        "select": {"from": {"source": "kept", "as": "k"}, "columns": [{"pair_key": "k.pair_key"}, {"line": "k.line"}]}});
    let other = |select: Value, columns: Value| json!({"table": "halves", "select": select, "columns": columns, "key": ["pair_key", "half"]});
    let halves = json!({"from": {"source": "kept", "as": "k"},
                        "columns": [{"pair_key": "k.pair_key"}, {"half": {"div": ["k.amount", 2]}}]});
    let half_columns = json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "half", "type": D}]);
    let with = |also: Value| {
        let mut planned: Value = serde_json::from_str(&plan(build.clone(), json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "line", "type": "BIGINT"}]))).unwrap();
        planned["also"] = also;
        planned.to_string()
    };
    let derivation = Derivation::new(&with(json!([other(halves.clone(), half_columns.clone())]))).unwrap();
    // The build's own table first, then each of also, each sorted by its own key.
    assert_eq!(derivation.evaluate_tables(&rows(part()).to_string()).unwrap(),
               r#"[[["a",1],["a",2],["a",4]],[["a","-1.1250000000"],["a","5.2500000000"],["a","5.2500000000"]]]"#);
    assert_eq!(own(&derivation, &rows(part()).to_string()).unwrap(), r#"[["a",1],["a",2],["a",4]]"#);
    // A whole number beside a decimal in another table's select is a decimal, as in the build's own.
    let choice = json!({"from": {"source": "kept", "as": "k"},
                        "columns": [{"pair_key": "k.pair_key"}, {"half": {"div": [{"coalesce": ["k.line", "k.amount"]}, 2]}}]});
    let promoted = Derivation::new(&with(json!([other(choice, half_columns.clone())]))).unwrap();
    let tables: Value = serde_json::from_str(&promoted.evaluate_tables(&rows(part()).to_string()).unwrap()).unwrap();
    assert_eq!(tables[1], json!([["a", "0.5000000000"], ["a", "1.0000000000"], ["a", "2.0000000000"]]));
    // Each other table is checked as the build's own is.
    let wrong = |also: Value| match Derivation::new(&with(also)) { Ok(_) => panic!("not refused"), Err(e) => e };
    assert!(wrong(json!([other(halves.clone(), json!([{"name": "pair_key", "type": "VARCHAR"}]))])).contains("the select gives the table's columns"));
    assert!(wrong(json!([other(json!({"from": {"source": "kept", "as": "k"}, "columns": [{"pair_key": "k.pair_key"}, {"half": "k.missing"}]}),
                               half_columns.clone())])).contains("missing"));
    assert!(wrong(json!([{"table": "halves", "select": halves}])).contains("holds its table's name, select, columns and key"));
}

/// A build whose values hold line items and terms, with one refusal: a term names a line item the values hold.
fn refusing(terms: Value, refusal_from: &str) -> String {
    let unknown = json!({"from": {"source": refusal_from, "as": "t"},
        "where": {"not": {"exists": {"from": {"source": "item", "as": "i"}, "where": {"eq": ["i.code", "t.ref"]},
                                     "columns": [{"code": "i.code"}]}}},
        "columns": [{"code": "t.code"}, {"ref": "t.ref"}]});
    let build = json!({"reads": ["part"],
        "values": {"item": {"columns": [{"name": "code", "type": "VARCHAR"}], "rows": [["revenue"], ["assets"]]},
                   "term": {"columns": [{"name": "code", "type": "VARCHAR"}, {"name": "ref", "type": "VARCHAR"}], "rows": terms}},
        "steps": [{"name": "named", "query": {"from": {"source": "term", "as": "t"}, "columns": [{"code": "t.code"}, {"ref": "t.ref"}]}}],
        "refusals": [{"refuse": "a term names an unknown line item", "query": unknown}],
        "select": {"from": {"source": "part", "as": "p"}, "columns": [{"pair_key": "p.pair_key"}, {"line": "p.line"}]}});
    let columns = json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "line", "type": "BIGINT"}]);
    match Derivation::new(&plan(build, columns)) {
        Ok(_) => "ok".into(),
        Err(e) => e,
    }
}

#[test]
fn a_refusal_over_the_values_refuses_the_build_naming_its_first_row() {
    assert_eq!(refusing(json!([["equity", "revenue"], ["margin", "assets"]]), "term"), "ok");
    // The refusal reads `item` alone, and `named` (a step over values): neither is a declaration the build never reads.
    assert_eq!(refusing(json!([["equity", "revenue"], ["margin", "asset"], ["cash", "revnue"]]), "named"),
               r#"a term names an unknown line item: {"code":"margin","ref":"asset"}"#);
}

#[test]
fn a_refusal_reads_values_alone_and_says_what_it_refuses() {
    let with = |refusal: Value| json!({"reads": ["part"], "steps": [], "refusals": [refusal],
        "select": {"from": {"source": "part", "as": "p"}, "columns": [{"pair_key": "p.pair_key"}]}});
    let columns = json!([{"name": "pair_key", "type": "VARCHAR"}]);
    let over_part = json!({"from": {"source": "part", "as": "p"}, "where": {"lt": ["p.line", 0]},
                            "columns": [{"pair_key": "p.pair_key"}, {"line": "p.line"}]});
    assert!(refused(with(json!({"refuse": "a line is never negative", "query": over_part})), columns.clone())
        .contains("Refusal 1 reads values alone, never a read: its rows are the same for every partition"));
    for refusal in [json!({"query": over_part}), json!({"refuse": " ", "query": over_part}), json!({"refuse": "no query"})] {
        assert!(refused(with(refusal), columns.clone()).contains("A refusal holds refuse, the words it refuses with, and query"));
    }
}

#[test]
fn a_text_matches_a_literal_pattern_whole_and_a_pattern_that_is_no_literal_or_does_not_compile_is_refused() {
    let text = |t: &str| json!({"text": t});
    let matches = |a: Value, pattern: &str| one(json!({"matches": [a, text(pattern)]}), "BOOLEAN");
    assert_eq!(matches(text("gross_margin"), "[a-z][a-z0-9_]{0,59}"), json!(true));
    assert_eq!(matches(text("Gross_margin"), "[a-z][a-z0-9_]{0,59}"), json!(false)); // case counts
    assert_eq!(matches(text("gross_margin!"), "[a-z_]*"), json!(false)); // the whole text, not a part of it
    assert_eq!(matches(text("ab"), "a|ab"), json!(true)); // each alternative is the whole text
    assert_eq!(matches(text("xab"), "a|ab"), json!(false));
    assert_eq!(matches(text("abc\n"), "abc"), json!(false)); // a line's end is no end of the text
    assert_eq!(matches(text(""), "a*"), json!(true));
    assert_eq!(matches(Value::Null, "a*"), Value::Null);
    let with = |expression: Value| json!({"reads": ["part"], "steps": [], "select": {"from": {"source": "part", "as": "p"},
        "columns": [{"pair_key": "p.pair_key"}, {"ok": expression}]}});
    let columns = json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "ok", "type": "BOOLEAN"}]);
    assert!(refused(with(json!({"matches": [text("a"), "p.pair_key"]})), columns.clone())
        .contains("matches takes a text and a pattern written as text, {text: '...'}"));
    assert!(refused(with(json!({"matches": [text("a")]})), columns.clone())
        .contains("matches takes a text and a pattern written as text, {text: '...'}"));
    assert!(refused(with(json!({"matches": [text("a"), text("[a-")]})), columns.clone()).contains("matches' pattern [a- is no pattern"));
    assert!(refused(with(json!({"matches": [text("xy"), text("x)|(y")]})), columns).contains("matches' pattern x)|(y is no pattern"));
}
