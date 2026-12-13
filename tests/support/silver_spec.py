"""An invented visit table specification for Silver storage tests."""




def a_spec(**more):
    base = {
        "table": "visit",
        "grain": "one row per visit_id",
        "columns": [
            {"name": "visit_id", "type": "BIGINT", "nullable": False, "definition": None,
             "source": "visit.visit_id", "sensitivity": "none"},
            {"name": "member_id", "type": "VARCHAR", "nullable": True, "definition": None,
             "source": "visit.member_id", "sensitivity": "none"},
            {"name": "amount", "type": "DECIMAL(18,2)", "nullable": True, "definition": "What was paid.",
             "source": "visit.amount", "sensitivity": "none"},
            {"name": "visited_on", "type": "DATE", "nullable": True, "definition": None,
             "source": "visit.visited_on", "sensitivity": "none"},
            {"name": "tags", "type": "VARCHAR[]", "nullable": True, "definition": None,
             "source": "visit.tags", "sensitivity": "none"},
        ],
        "key": ["visit_id"],
        "links": [{"columns": ["member_id"], "kinds": ["person"], "source_code": "fixture.members",
                   "to_part": "member", "source_key": "member_id",
                   "inclusion": 1.0}],
        "time": {"as_of": None, "as_at": "loaded_at", "event_time": "visited_on"},
        "partition": ["visited_on"],
        "load_mode": "append",
        "why": "events are appended and never changed",
    }
    return {**base, **more}
