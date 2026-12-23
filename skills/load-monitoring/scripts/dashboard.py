"""The load monitor dashboard, built from the design tokens: every colour and threshold comes from `design`, every panel
says in its description which interaction it carries and what a reading means. Pushed by `monitoring.py`; never edited by hand."""
from urllib.parse import quote

import design

UID = "load-monitor"
SOURCE = {"type": "prometheus", "uid": "prometheus"}
# The lanes take one row a subpipeline: the load has about a hundred subpipelines, so the panel is tall enough for them to read.
LANES_H = 80
LANES_Y_AFTER = 4 + LANES_H  # the panels under the lanes start here


def steps(*limits_colours) -> dict:
    return {"mode": "absolute", "steps": [{"color": colour, "value": value} for value, colour in limits_colours]}


def target(expr: str, ref: str = "A", legend: str = "", fmt: str = "time_series", instant: bool = False) -> dict:
    return {"datasource": SOURCE, "expr": expr, "refId": ref, "legendFormat": legend, "format": fmt, "instant": instant,
            "range": not instant}


def subpipeline_series(name: str, selector: str = "", at: str = "") -> str:
    """Read the current series and normalize stored samples to the same labels."""
    if name == design.LANE_OCCUPANCY_METRIC:
        current = f'{name}{{subpipeline!=""}}{at}'
        previous = f'{name}{{step!=""}}{at}'
    else:
        current = f"{name}{selector}{at}"
        previous = f"{name.replace('load_subpipeline', 'load_step', 1)}{selector}{at}"
    if name != "load_subpipelines":
        previous = f'label_replace(label_replace({previous}, "subpipeline", "$1", "step", "(.+)"), "step", "", "step", ".*")'
    return f"({current} or {previous})"


def stat(title: str, description: str, expr: str, x: int, thresholds: dict, unit: str = "none", decimals: int = 0,
         graph: str = "area", links: list | None = None) -> dict:
    return {"type": "stat", "title": title, "description": description, "datasource": SOURCE,
            "gridPos": {"h": 4, "w": 3, "x": x, "y": 0}, "targets": [target(expr, legend=title)],
            "fieldConfig": {"defaults": {"thresholds": thresholds, "color": {"mode": "thresholds"}, "unit": unit,
                                         "decimals": decimals, "mappings": [], "links": links or [], "displayName": title}, "overrides": []},
            "options": {"colorMode": "background", "graphMode": graph, "textMode": "value", "justifyMode": "center",
                        "reduceOptions": {"calcs": ["lastNotNull"], "values": False}}}


def counted(name: str) -> str:
    """The number of subpipelines in a filter's states."""
    counts = subpipeline_series("load_subpipelines", f'{{state=~"{design.FILTER[name]}"}}')
    return f"sum({counts}) or vector(0)"


def shows(name: str) -> list[dict]:
    """A click on the tile filters the lanes to the tile's states; the other settings and the time range stay."""
    pattern = quote(design.FILTER[name], safe="")
    return [{"title": f"Show {name.lower()} on the lanes", "oneClick": True,
             "url": f"/d/{UID}/load-monitor?var-state={pattern}&${{__url_time_range}}"}]


def header() -> list[dict]:
    d = design
    zero_green = lambda colour: steps((None, d.GREEN), (1, colour))
    click = " Click it to show only those subpipelines on the lanes; pick All in the Subpipelines list at the top to see every subpipeline again."
    return [
        stat("Done", "Whole subpipelines finished: it stays 0 until the first one ends, and Done % in Running now shows how far each is. The number ticks up when a subpipeline ends; its block stays green on the lanes below." + click,
             counted("Done"), 0, steps((None, d.NEUTRAL), (1, d.GREEN)), links=shows("Done")),
        stat("Running", "Subpipelines with a process now: progressing, stalled or locked." + click,
             counted("Running"), 3, steps((None, d.NEUTRAL), (1, d.ORANGE)), links=shows("Running")),
        stat("Failed", "Subpipelines the scheduler gave up on. Any is red: a retry cannot change a repeated failure." + click,
             counted("Failed"), 6, zero_green(d.RED), graph="none", links=shows("Failed")),
        stat("Stalled or locked", "Running subpipelines with no sign of work, or waiting on database locks. Red from one." + click,
             counted("Stalled or locked"), 9, zero_green(d.RED), graph="none", links=shows("Stalled or locked")),
        stat("Lock waiters", "Sessions waiting on database locks: one is normal (amber), three is the scheduler's limit (red).",
             "max(load_lock_waiters)", 12, steps((None, d.GREEN), (d.LOCK_WAITERS[0], d.AMBER), (d.LOCK_WAITERS[1], d.RED)), graph="none"),
        stat("Memory free", "Share of memory free. Short under a quarter (amber), pressed under a tenth (red): admission holds subpipelines back.",
             "max(load_machine_memory_free_ratio)", 15,
             steps((None, d.RED), (d.MEMORY_FREE[0], d.AMBER), (d.MEMORY_FREE[1], d.GREEN)), unit="percentunit"),
        stat("Workers running", "The workers of the running subpipelines, every lane together. It should sit at the worker limit beside it while "
             "subpipelines wait: a lower number with subpipelines waiting means the limit is not being used.",
             "sum(load_workers_running) or vector(0)", 18, steps((None, d.NEUTRAL), (1, d.GREEN))),
        stat("Worker limit", "The workers the load may hold at once (data-operations `worker_budget`). The tile shows the number only; what sets it (store, "
             "memory or vcpu) is the `limit` label of `load_worker_budget` in Prometheus. More workers need more of that limit; the "
             "store's rows a minute below say whether the ones running pay.",
             "max(load_worker_budget)", 21, steps((None, d.NEUTRAL)), graph="none"),
    ]


def lanes() -> dict:
    mappings = {str(code): {"text": name, "color": colour, "index": code} for name, code, colour, _ in design.STATES}
    state = subpipeline_series("load_subpipeline_state")
    at_end = subpipeline_series("load_subpipeline_info", '{state=~"${state:raw}"}', " @ end()")
    return {"type": "state-timeline", "title": "Lanes", "datasource": SOURCE,
            "description": "One row a subpipeline, grouped by source; the Subpipelines list at the top (or a click on a tile) keeps only the subpipelines "
                           "whose state at the end of the time range is the one chosen. A subpipeline is grey while it is not running, orange while it "
                           "works, green when it is done, grey again once the whole load is complete, red when it failed, stalled or locked. A change of colour is the event; hover a bar for the subpipeline and its state. "
                           + " ".join(f"{name}: {meaning}." for name, _, _, meaning in design.STATES),
            "gridPos": {"h": LANES_H, "w": 24, "x": 0, "y": 4},
            "targets": [target(f"{state} and on (subpipeline) {at_end}",
                               legend="{{source}} · {{subpipeline}}")],
            "fieldConfig": {"defaults": {"mappings": [{"type": "value", "options": mappings}], "color": {"mode": "fixed"},
                                         "custom": {"fillOpacity": 85, "lineWidth": 0}}, "overrides": []},
            "options": {"mergeValues": True, "showValue": "never", "alignValue": "center", "rowHeight": 0.85,
                        "legend": {"showLegend": False}, "tooltip": {"mode": "single", "sort": "none"}}}


def table(title: str, description: str, targets: list[dict], rename: dict, y: int, x: int, w: int, overrides=(),
          merge: bool = True) -> dict:
    """A table of instant readings: the scrape's own labels and the time are hidden, the rest renamed for the operator."""
    hidden = {"Time": True, "__name__": True, "state": True, "instance": True, "job": True, "Value": not merge}
    subpipelines_ = ([{"id": "joinByField", "options": {"byField": "subpipeline", "mode": "outer"}}] if merge else []) + [
        {"id": "organize", "options": {"excludeByName": hidden, "renameByName": rename}}]
    return {"type": "table", "title": title, "description": description, "datasource": SOURCE,
            "gridPos": {"h": 10, "w": w, "x": x, "y": y}, "targets": targets, "transformations": subpipelines_,
            "fieldConfig": {"defaults": {"custom": {"cellOptions": {"type": "auto"}}}, "overrides": list(overrides)},
            "options": {"showHeader": True, "cellHeight": "sm"}}


def colored(field: str, thresholds: dict, unit: str = "none") -> dict:
    return {"matcher": {"id": "byName", "options": field},
            "properties": [{"id": "thresholds", "value": thresholds}, {"id": "unit", "value": unit},
                           {"id": "custom.cellOptions", "value": {"type": "color-background"}}]}


def running_table() -> dict:
    d = design
    exprs = [("load_subpipeline_attempt", "Attempt"), ("load_subpipeline_workers", "Workers"), ("load_subpipeline_done_percent", "Done %"), ("load_subpipeline_elapsed_minutes", "Elapsed min"),
             ("load_subpipeline_bound_minutes", "Bound min"), ("load_subpipeline_log_age_minutes", "Log age min"),
             ("load_subpipeline_cpu_percent", "CPU %"), ("load_subpipeline_memory_mb", "Memory MB"), ("load_subpipeline_rows_per_minute", "Rows/min"),
             ("load_subpipeline_cause", "Why")]
    targets = [target(subpipeline_series(e), chr(65 + i), fmt="table", instant=True) for i, (e, _) in enumerate(exprs)]
    rename = {f"Value #{chr(65 + i)}": name for i, (_, name) in enumerate(exprs[:-1])}
    rename.update({"lane": "Lane", "subpipeline": "Subpipeline", "cause": "Why"})
    panel = table("Running now", "Each running subpipeline. Done % is how far it is through all its deliveries. Attempt 2 or more means a restart. Log age turns amber at ten minutes and "
                 "red at twenty: the first sign of a stall. A subpipeline with no CPU, no session of its own working and a silent log is stalled. Why is the last of the subpipeline's five whys.",
                 targets, rename, LANES_Y_AFTER, 0, 14,
                 [colored("Log age min", steps((None, d.GREEN), (d.LOG_AGE_MINUTES[0], d.AMBER), (d.LOG_AGE_MINUTES[1], d.RED))),
                  colored("Attempt", steps((None, d.GREEN), (2, d.AMBER)))])
    # The join suffixes each reading's own lane and where columns with its position: one row a subpipeline keeps the first.
    options = panel["transformations"][-1]["options"]
    options["excludeByName"].update({f"{label} {n}": True for label in ("lane", "where") for n in range(2, len(exprs) + 1)})
    options["renameByName"].update({"lane 1": "Lane", "where 1": "where"})
    options["excludeByName"][f"Value #{chr(64 + len(exprs))}"] = True  # the cause's own value is always 1: its label is the column
    return panel


def waiting_table() -> dict:
    panel = table("Waiting for", "Each subpipeline that has not started and the subpipeline it waits for. A subpipeline waits only for what the rules "
                 "declare; an empty cell means it is ready and waits for a free lane.",
                 [target(subpipeline_series("load_subpipeline_info", '{state="waiting",lane="-"}'), fmt="table", instant=True)],
                 {"subpipeline": "Subpipeline", "source": "Source", "waits_for": "Waits for"}, LANES_Y_AFTER, 14, 10, merge=False)
    panel["transformations"][-1]["options"]["excludeByName"]["lane"] = True  # a subpipeline not started has no lane
    return panel


def whys_table() -> dict:
    """The five whys of every running subpipeline that is not progressing: what it shows, why, and what that waits on, down to the cause."""
    panel = table("Why a subpipeline is not working", "The five whys of each running subpipeline that is stalled or locked, each read from the subpipeline's own "
                  "sessions, CPU and log: the symptom, its database sessions, its latest statement, what it waits on, and the cause. A "
                  "line that says not measured names what would measure it. Empty while every running subpipeline works.",
                  [target(subpipeline_series("load_subpipeline_why"), fmt="table", instant=True)],
                  {"lane": "Lane", "subpipeline": "Subpipeline", "number": "Why #", "why": "Because"}, LANES_Y_AFTER + 10, 0, 24, merge=False)
    panel["gridPos"]["h"] = 9
    panel["transformations"].append({"id": "sortBy", "options": {"sort": [{"field": "Subpipeline"}, {"field": "Why #"}]}})
    return panel


def rate() -> dict:
    return {"type": "timeseries", "title": "Rows written a minute", "datasource": SOURCE,
            "description": "Rows written to each store a minute, counted when a transaction commits. A flat line while subpipelines "
                           "run is the stall to look for; the colour of a subpipeline's block says which.",
            "gridPos": {"h": 8, "w": 24, "x": 0, "y": LANES_Y_AFTER + 19}, "targets": [target("load_store_rows_per_minute", legend="{{store}}")],
            "fieldConfig": {"defaults": {"custom": {"fillOpacity": 20, "lineWidth": 2, "spanNulls": True}, "unit": "none"}, "overrides": []},
            "options": {"legend": {"displayMode": "list", "placement": "bottom"}, "tooltip": {"mode": "multi"}}}


def trend(title: str, description: str, targets: list[dict], x: int, unit: str) -> dict:
    """A line chart of the machine or the database over the time range, one third of the width, under the lane board."""
    return {"type": "timeseries", "title": title, "datasource": SOURCE, "description": description,
            "gridPos": {"h": 9, "w": 8, "x": x, "y": LANES_Y_AFTER + 37}, "targets": targets,
            "fieldConfig": {"defaults": {"custom": {"fillOpacity": 10, "lineWidth": 2, "spanNulls": True}, "unit": unit, "min": 0}, "overrides": []},
            "options": {"legend": {"displayMode": "list", "placement": "bottom"}, "tooltip": {"mode": "multi"}}}


def resources() -> list[dict]:
    """The compute's CPU and memory, and the database's connections and locks: what limits the lanes when a lane stands idle."""
    return [
        trend("CPU", "The load task's CPU. The first line is the share of its cores the loader's processes use (every subpipeline's CPU added up); "
              "the second is the machine's load per core, where the top of the scale means every core is busy and above it processes queue for one. "
              "Both at the top mean the compute is the limit: more lanes need a bigger task. Hover a point for each line's value; the time range "
              "at the top sets the span.",
              [target("sum(load_subpipeline_cpu_percent) / (max(load_machine_cores) * 100)", legend="loader processes, share of cores"),
               target("load_machine_load_per_core", "B", "machine load per core")], 0, "percentunit"),
        trend("Memory", "What the loader's processes hold, every subpipeline added up, against the memory the task has free (the tile above "
              "shows the free share, coloured by the load's own limits). Hover a point for each line's value; the time range at the top sets the span.",
              [target("sum(load_subpipeline_memory_mb)", legend="loader processes"),
               target("avg(load_subpipeline_memory_mb)", "B", "average a subpipeline")], 8, "decmbytes"),
        trend("Database", "The hosted instance as the diagnostic login sees it: connections against its limit, sessions working now, and "
              "sessions waiting on a lock (the Lock waiters tile's reading, coloured by the scheduler's own limit). Connections near the connection-limit "
              "line hold the load back. Hover a point for each line's value; the time range at the top sets the span.",
              [target("load_database_connections", legend="connections"), target("load_database_max_connections", "B", "connection limit"),
               target("load_database_active_sessions", "C", "active sessions"), target("load_lock_waiters", "D", "waiting on locks")], 16, "none"),
    ]


def annotations() -> list[dict]:
    def note(name: str, colour: str, expr: str, title: str, text: str = "{{subpipeline}} ({{source}})") -> dict:
        return {"datasource": SOURCE, "enable": True, "name": name, "iconColor": colour, "expr": expr, "step": "30s",
                "titleFormat": title, "textFormat": text}
    attempt = subpipeline_series("load_subpipeline_attempt")
    state = subpipeline_series("load_subpipeline_state")
    return [note("Restarts", design.AMBER, f"changes({attempt}[1m:15s]) > 0", "Attempt restarted", "{{subpipeline}} (lane {{lane}})"),
            note("Failures", design.RED, f"(changes({state}[1m:15s]) > 0) and ({state} == {design.CODE['failed']})", "Subpipeline failed"),
            note("Load complete", design.GREEN, "(changes(load_complete[1m]) > 0) and (load_complete == 1)", "Load complete",
                 "every subpipeline has finished; the lanes are grey until the next load")]


def filter_variable() -> dict:
    """The Subpipelines list: each filter of the design tokens, All first and chosen when the board opens."""
    options = [{"text": name, "value": pattern, "selected": name == "All"} for name, pattern in design.FILTERS]
    return {"name": "state", "label": "Subpipelines", "type": "custom", "hide": 0, "multi": False, "includeAll": False,
            "query": ",".join(f"{name} : {pattern}" for name, pattern in design.FILTERS),
            "options": options, "current": {"text": "All", "value": design.FILTER["All"]}}


def lane_board() -> dict:
    """One row per occupied lane, read at the end of the time range."""
    return table("Lanes in use now",
                 "One row per occupied lane: a lane holds only a subpipeline admitted to run.",
                 [target(subpipeline_series(design.LANE_OCCUPANCY_METRIC, at=" @ end()"), fmt="table", instant=True)],
                 {"lane": "Lane", "subpipeline": "Subpipeline", "source": "Source"},
                 LANES_Y_AFTER + 27, 0, 24, merge=False)


def build() -> dict:
    return {"uid": UID, "title": "Load monitor", "tags": ["load", "monitoring"], "timezone": "America/New_York",
            "refresh": "10s", "time": {"from": "now-6h", "to": "now"}, "schemaVersion": 39, "editable": False,
            "graphTooltip": 1, "annotations": {"list": annotations()}, "templating": {"list": [filter_variable()]},
            "panels": [*header(), lanes(), running_table(), waiting_table(), whys_table(), rate(), lane_board(), *resources()],
            "description": "Is the load healthy, and why is a subpipeline not running? Colour carries the answer: read the lanes, "
                           "then the stat strip. Built from skills/load-monitoring."}
