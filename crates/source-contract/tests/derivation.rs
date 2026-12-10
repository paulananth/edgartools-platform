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
    let out: Value = serde_json::from_str(&derivation.evaluate(&rows(part()).to_string()).unwrap()).unwrap();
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
    assert!(derivation.evaluate(&rows(part()).to_string()).unwrap_err().contains("overflows"));
    let build = json!({"reads": ["part"], "steps": [], "select": {"from": {"source": "part", "as": "p"},
        "columns": [{"pair_key": "p.pair_key"}, {"value": {"div": ["p.amount", 0]}}]}});
    let derivation = Derivation::new(&plan(build, json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "value", "type": D}]))).unwrap();
    assert!(derivation.evaluate(&rows(part()).to_string()).unwrap_err().contains("division by zero"));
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

fn grouped(columns: Value, kinds: Value, part_rows: Value) -> Value {
    let build = json!({"reads": ["part"], "steps": [], "select": {"from": {"source": "part", "as": "p"},
        "group_by": ["p.pair_key"], "columns": columns}});
    let derivation = Derivation::new(&plan(build, kinds)).unwrap();
    serde_json::from_str(&derivation.evaluate(&rows(part_rows).to_string()).unwrap()).unwrap()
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
    assert_eq!(derivation.evaluate(&rows(part()).to_string()).unwrap(), "[]");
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
    serde_json::from_str(&derivation.evaluate(&rows(part()).to_string()).unwrap()).unwrap()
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
    assert_eq!(derivation.evaluate(&rows(part()).to_string()).unwrap(), r#"[["a",1],["a",2],["a",3]]"#);
}

#[test]
fn each_partition_is_evaluated_alone_and_values_once() {
    let build = json!({"reads": ["part"], "values": {"scale": {"type": "DECIMAL(10,4)", "value": "2"}},
        "steps": [{"name": "doubled", "query": {"from": {"source": "part", "as": "p"}, "group_by": ["p.pair_key"],
                   "columns": [{"pair_key": "p.pair_key"}, {"total": {"mul": [{"sum": "p.amount"}, "scale"]}}]}}],
        "select": {"from": {"source": "doubled", "as": "d"}, "columns": [{"pair_key": "d.pair_key"}, {"total": "d.total"}]}});
    let derivation = Derivation::new(&plan(build, json!([{"name": "pair_key", "type": "VARCHAR"}, {"name": "total", "type": "DECIMAL(20,4)"}]))).unwrap();
    assert_eq!(derivation.evaluate(&rows(part()).to_string()).unwrap(), r#"[["a","37.5000"]]"#);
    assert_eq!(derivation.evaluate(&rows(json!([["b", 1, "1", "2020-01-01"]])).to_string()).unwrap(), r#"[["b","2.0000"]]"#);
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
