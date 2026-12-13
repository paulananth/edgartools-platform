"""Invented Silver inputs and expressions used by the storage matrix."""

import copy


PART = {
    "table": "pair_part",
    "grain": "one row per pair and line",
    "why": "The invented rows a derived table reads.",
    "columns": [{"name": "pair_key", "type": "VARCHAR", "nullable": False},
                {"name": "line", "type": "BIGINT", "nullable": False},
                {"name": "amount", "type": "DECIMAL(20,4)", "nullable": False}],
    "key": ["pair_key", "line"],
    "links": [],
    "holds_no_master": True,
    "time": {"as_of": None, "as_at": "loaded_at", "event_time": None},
    "partition": [],
    "load_mode": "append",
}


SPEC = {
    "table": "pair_total",
    "definition": "Each kept pair's total, scaled.",
    "grain": "one row per pair",
    "why": "An invented derived table.",
    "columns": [{"name": "pair_key", "type": "VARCHAR", "nullable": False},
                {"name": "total", "type": "DECIMAL(20,4)", "nullable": False}],
    "key": ["pair_key"],
    "links": [],
    "holds_no_master": True,
    "time": {"as_of": None, "as_at": "loaded_at", "event_time": None},
    "partition": [],
    "load_mode": "snapshot",
    "build": {
        "reads": ["pair_part"],
        "partition": "pair_key",
        "values": {
            "scale": {"type": "DECIMAL(10,4)", "value": "1.5"},
            "kept": {"columns": [{"name": "pair_key", "type": "VARCHAR"}], "rows": [["a"], ["b"]]},
        },
        "steps": [{"name": "summed", "query": {
            "from": {"source": "pair_part", "as": "p"},
            "group_by": ["p.pair_key"],
            "columns": [{"pair_key": "p.pair_key"}, {"amount": {"sum": "p.amount"}}]}}],
        "select": {
            "from": {"source": "summed", "as": "s"},
            "join": [{"source": "kept", "as": "k", "on": {"eq": ["s.pair_key", "k.pair_key"]}}],
            "columns": [{"pair_key": "s.pair_key"}, {"total": {"mul": ["s.amount", "scale"]}}]},
    },
}

ARITHMETIC = ("add", "sub", "mul", "div")
COMPARE = ("eq", "ne", "lt", "le", "gt", "ge")
WINDOWS = ("row_number", "rank", "lag", "lead", "sum", "min", "max", "count")


def changed(**build) -> dict:
    spec = copy.deepcopy(SPEC)
    spec["build"].update(copy.deepcopy(build))
    return spec


def select(**query) -> dict:
    return changed(select={**copy.deepcopy(SPEC["build"]["select"]), **query})


OPERATIONS = {
    **{op: {op: ["s.amount", 2]} for op in ARITHMETIC},
    **{op: {"case": {"when": [[{op: ["s.amount", 2]}, 1]], "else": 0}} for op in COMPARE},
    "and": {"case": {"when": [[{"and": [True, {"gt": ["s.amount", 0]}]}, 1]], "else": 0}},
    "or": {"case": {"when": [[{"or": [False, {"gt": ["s.amount", 0]}]}, 1]], "else": 0}},
    "not": {"case": {"when": [[{"not": {"is_null": "s.amount"}}, 1]], "else": 0}},
    "decimal": {"decimal": "0.25"},
    "text": {"cast": [{"text": "7"}, "DECIMAL(20,4)"]},
    "abs": {"abs": "s.amount"},
    "ln": {"ln": "s.amount"},
    "exp": {"exp": "s.amount"},
    "round": {"round": ["s.amount", 2]},
    "coalesce": {"coalesce": ["s.amount", 0]},
    "exists": {"case": {"when": [[{"exists": {"from": {"source": "kept", "as": "e"},
                                             "where": {"eq": ["e.pair_key", "s.pair_key"]}, "columns": [{"x": 1}]}}, 1]],
                        "else": 0}},
    "in": {"case": {"when": [[{"in": ["s.pair_key", {"from": {"source": "kept", "as": "e"},
                                                       "columns": [{"pair_key": "e.pair_key"}]}]}, 1]], "else": 0}},
    "add_days and between": {"case": {"when": [[{"between": [
        {"add_days": [{"cast": [{"text": "2020-01-01"}, "DATE"]}, 400]},
        {"cast": [{"text": "2020-01-01"}, "DATE"]}, {"cast": [{"text": "2022-01-01"}, "DATE"]}]}, 1]], "else": 0}},
    "like": {"case": {"when": [[{"like": [{"cast": ["s.amount", "VARCHAR"]}, {"text": "6%"}]}, 1]], "else": 0}},
    "matches": {"case": {"when": [[{"matches": [{"cast": ["s.amount", "VARCHAR"]}, {"text": "6[.]0+"}]}, 1]], "else": 0}},
    "concat": {"cast": [{"concat": [{"text": "1"}, {"cast": [{"cast": ["s.amount", "BIGINT"]}, "VARCHAR"]}]}, "DECIMAL(20,4)"]},
    "days_between": {"days_between": [{"cast": [{"text": "2020-01-01"}, "DATE"]}, {"cast": [{"text": "2020-03-01"}, "DATE"]}]},
    "month": {"month": {"cast": [{"text": "2020-03-01"}, "DATE"]}},
    "year": {"year": {"cast": [{"text": "2020-03-01"}, "DATE"]}},
    **{f"window {fn}": {"window": {"function": fn, "args": [] if fn in ("row_number", "rank") else ["s.amount"],
                                   "partition_by": ["s.pair_key"], "order_by": [{"desc": "s.amount"}]}}
       for fn in WINDOWS},
}


def operation(name: str) -> dict:
    """SPEC with the table's total given by one operation over each kept pair's summed amount."""
    spec = select(columns=[{"pair_key": "s.pair_key"}, {"total": OPERATIONS[name]}])
    del spec["build"]["values"]["scale"]  # no longer read
    return spec


def aggregate(name: str) -> dict:
    """SPEC with each pair's amount summed by one aggregate."""
    spec = changed()
    spec["build"]["steps"][0]["query"]["columns"][1] = {"amount": {name: "p.amount"}}
    return spec
