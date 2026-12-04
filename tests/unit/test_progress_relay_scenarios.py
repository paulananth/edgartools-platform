"""One scenario per event the agent progress relay can emit, and per way it refuses to report progress.

Each scenario plays a sequence of Prometheus answers through the relay's own functions and asserts the exact lines
an agent would receive. Events are listed in the order the relay checks them.
"""
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills/load-monitoring/scripts"
sys.path.insert(0, str(SCRIPTS))
RUN = "demo-run"
RUN_HASH = "5e09562eab856465261e35c5fbf0b4e0874cafa93c19e5729b225f3f6fbc453b"  # run_fingerprint("demo-run")
OTHER_HASH = "0" * 64
STATES = ("done", "progressing", "stalled", "locked", "waiting", "failed")


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


relay = load("progress_relay")


def line(text):
    return f"LOAD_PROGRESS {RUN}: {text}"


def subpipeline(lane, name, state, attempt=1, bundles=None):
    return {"lane": lane, "name": name, "state": state, "attempt": attempt, "bundles": bundles}


def sample(name, value, **labels):
    return {"metric": {"__name__": name, **labels}, "value": [0, str(value)]}


def body(subpipelines, *, complete=0, up=1, run_hash=RUN_HASH, extra_run_hashes=(), age=3, total=None, extra_done=0):
    """A Prometheus response shaped like the exporter's metrics; load_subpipelines counts follow the subpipelines listed."""
    total = len(subpipelines) if total is None else total
    counts = {state: sum(1 for s in subpipelines if s["state"] == state) for state in STATES}
    counts["done"] += extra_done
    result = []
    if up is not None:
        result.append(sample("load_monitor_up", up))
    if age is not None:
        result.append(sample("load_monitor_snapshot_age_seconds", age))
    if run_hash is not None:
        result.append(sample("load_monitor_run_info", 1, run_hash=run_hash))
    result += [sample("load_monitor_run_info", 1, run_hash=other) for other in extra_run_hashes]
    result += [sample("load_subpipelines_total", total), sample("load_complete", complete)]
    result += [sample("load_subpipelines", counts[state], state=state) for state in STATES]
    for s in subpipelines:
        who = {"lane": s["lane"], "subpipeline": s["name"]}
        result.append(sample("load_subpipeline_info", 1, state=s["state"], waits_for="", **who))
        result.append(sample("load_subpipeline_attempt", s["attempt"], **who))
        if s["bundles"] is not None:
            done, bundle_total = s["bundles"]
            result.append(sample("load_subpipeline_bundles_completed", done, **who))
            if bundle_total is not None:
                result.append(sample("load_subpipeline_bundles_total", bundle_total, **who))
    return {"status": "success", "data": {"result": result}}


def ok(subpipelines, **kwargs):
    return (200, body(subpipelines, **kwargs))


def play(*answers):
    """Feed answers through the relay as stream() does; returns the lines each answer produced."""
    progress = relay.ProgressRelay(RUN)
    produced = []
    for answer in answers:
        def api(method, path, answer=answer):
            if isinstance(answer, Exception):
                raise answer
            return answer
        try:
            events = progress.observe(relay.fetch_metrics(api))
        except relay.RelayUnavailable as exc:
            events = progress._unavailable(str(exc))
        produced.append(events)
    return produced


# ── Start: the first reading ─────────────────────────────────────────────────────────────────────────────────────

def test_start_reports_the_summary_with_failed_and_waiting_counts():
    subpipelines = [subpipeline("A", "a1", "done"), subpipeline("B", "b1", "progressing", bundles=(2, 10)), subpipeline("C", "c1", "waiting"),
             subpipeline("D", "d1", "failed")]
    (first,) = play(ok(subpipelines))
    assert first == [line("1/4 subpipelines complete; 1 active, 1 waiting, 1 failed; B/b1 bundles 2/10.")]


def test_start_on_a_finished_load_reports_only_completion_and_stops():
    (first,) = play(ok([subpipeline("A", "a1", "done")], complete=1))
    assert first == [line("COMPLETE — 1/1 subpipelines complete.")]


def test_start_lists_at_most_three_active_bundles_and_counts_the_rest():
    subpipelines = [subpipeline(lane, f"s{i}", "progressing", bundles=(1, 10)) for i, lane in enumerate("ABCD", 1)]
    (first,) = play(ok(subpipelines))
    assert first == [line("0/4 subpipelines complete; 4 active, 0 waiting, 0 failed; A/s1 bundles 1/10; B/s2 bundles 1/10; "
                          "C/s3 bundles 1/10; 1 more active subpipelines.")]


def test_start_with_nothing_active_reports_the_summary_alone():
    (first,) = play(ok([subpipeline("A", "a1", "waiting"), subpipeline("B", "b1", "waiting")]))
    assert first == [line("0/2 subpipelines complete; 0 active, 2 waiting, 0 failed.")]


# ── Unchanged readings ───────────────────────────────────────────────────────────────────────────────────────────

def test_an_unchanged_reading_produces_no_line():
    subpipelines = [subpipeline("A", "a1", "progressing"), subpipeline("B", "b1", "waiting")]
    assert play(ok(subpipelines), ok(subpipelines))[1] == []


# ── A subpipeline's state changes: one scenario per state the relay names ───────────────────────────────────────────────

STATE_CHANGES = [
    # (target state, the change line, the summary after it, the state A starts in)
    ("done", "A/a1 completed", "1/2 subpipelines complete; 1 active, 0 waiting, 0 failed", "waiting"),
    ("failed", "A/a1 failed", "0/2 subpipelines complete; 1 active, 0 waiting, 1 failed", "waiting"),
    ("stalled", "A/a1 stalled", "0/2 subpipelines complete; 2 active, 0 waiting, 0 failed", "waiting"),
    ("locked", "A/a1 blocked on a lock", "0/2 subpipelines complete; 2 active, 0 waiting, 0 failed", "waiting"),
    ("progressing", "A/a1 running", "0/2 subpipelines complete; 2 active, 0 waiting, 0 failed", "waiting"),
    ("waiting", "A/a1 waiting", "0/2 subpipelines complete; 1 active, 1 waiting, 0 failed", "progressing"),
    ("retrying", "A/a1 state: retrying", "0/2 subpipelines complete; 1 active, 0 waiting, 0 failed", "waiting"),
]


@pytest.mark.parametrize("target, change, summary, start", STATE_CHANGES, ids=[c[0] for c in STATE_CHANGES])
def test_a_subpipeline_changing_to_each_state_is_named_with_the_summary(target, change, summary, start):
    before = [subpipeline("A", "a1", start), subpipeline("B", "b1", "progressing")]
    after = [subpipeline("A", "a1", target), subpipeline("B", "b1", "progressing")]
    _, events = play(ok(before), ok(after))
    assert events == [line(f"{change}; {summary}.")]


def test_a_subpipeline_without_a_lane_is_labelled_by_its_name_alone():
    before = [subpipeline("", "x1", "waiting")]
    after = [subpipeline("", "x1", "progressing")]
    _, events = play(ok(before), ok(after))
    assert events == [line("x1 running; 0/1 subpipelines complete; 1 active, 0 waiting, 0 failed.")]


def test_two_subpipelines_changing_in_one_reading_are_both_named_in_subpipeline_order():
    before = [subpipeline("A", "a1", "progressing"), subpipeline("B", "b1", "waiting")]
    after = [subpipeline("A", "a1", "stalled"), subpipeline("B", "b1", "progressing")]
    _, events = play(ok(before), ok(after))
    assert events == [line("A/a1 stalled; B/b1 running; 0/2 subpipelines complete; 2 active, 0 waiting, 0 failed.")]


# ── Restarts: a subpipeline's attempt counter ───────────────────────────────────────────────────────────────────────────

def test_a_higher_attempt_number_is_reported_as_a_restart_even_when_the_state_is_unchanged():
    before = [subpipeline("A", "a1", "progressing", attempt=1), subpipeline("B", "b1", "progressing")]
    after = [subpipeline("A", "a1", "progressing", attempt=2), subpipeline("B", "b1", "progressing")]
    _, events = play(ok(before), ok(after))
    assert events == [line("A/a1 restarted (attempt 2); 0/2 subpipelines complete; 2 active, 0 waiting, 0 failed.")]


def test_a_restart_and_a_state_change_in_one_reading_list_the_restart_first():
    before = [subpipeline("A", "a1", "progressing", attempt=1), subpipeline("B", "b1", "progressing")]
    after = [subpipeline("A", "a1", "stalled", attempt=2), subpipeline("B", "b1", "progressing")]
    _, events = play(ok(before), ok(after))
    assert events == [line("A/a1 restarted (attempt 2); A/a1 stalled; 0/2 subpipelines complete; 2 active, 0 waiting, 0 failed.")]


def test_the_same_attempt_again_is_not_a_restart():
    subpipelines = [subpipeline("A", "a1", "progressing", attempt=3)]
    assert play(ok(subpipelines), ok(subpipelines))[1] == []


def test_a_lower_attempt_number_is_not_reported():
    before = [subpipeline("A", "a1", "progressing", attempt=2)]
    after = [subpipeline("A", "a1", "progressing", attempt=1)]
    assert play(ok(before), ok(after))[1] == []


# ── Bundles: a named subpipeline's completed bundles, reported at a threshold of 5% of its total ───────────────────────

def bundle_base(bundles):
    return [subpipeline("A", "a1", "done"), subpipeline("B", "b1", "progressing", bundles=bundles)]


def test_bundles_below_the_threshold_are_not_reported_until_five_percent_of_the_total_is_reached():
    _, below, reached = play(ok(bundle_base((2, 100))), ok(bundle_base((6, 100))), ok(bundle_base((7, 100))))
    assert below == []
    assert reached == [line("B/b1 bundles 7/100; 1/2 subpipelines complete; 1 active, 0 waiting, 0 failed.")]


def test_the_final_bundle_is_reported_even_when_it_is_a_small_subpipeline():
    _, final = play(ok(bundle_base((98, 100))), ok(bundle_base((100, 100))))
    assert final == [line("B/b1 bundles 100/100; 1/2 subpipelines complete; 1 active, 0 waiting, 0 failed.")]


def test_a_small_total_reports_every_bundle_because_the_threshold_is_one():
    _, one_more = play(ok(bundle_base((3, 10))), ok(bundle_base((4, 10))))
    assert one_more == [line("B/b1 bundles 4/10; 1/2 subpipelines complete; 1 active, 0 waiting, 0 failed.")]


def test_a_bundle_count_that_goes_down_is_not_reported():
    _, lower = play(ok(bundle_base((7, 100))), ok(bundle_base((6, 100))))
    assert lower == []


def test_a_bundle_without_a_stated_total_is_not_reported():
    assert play(ok(bundle_base((2, None))), ok(bundle_base((9, None))))[1] == []


# ── Subpipelines complete: the done count moving without a state line ───────────────────────────────────────────────────

def test_a_done_count_that_moves_without_a_subpipeline_state_change_is_reported_once_in_the_summary():
    before = [subpipeline("A", "a1", "progressing"), subpipeline("B", "b1", "waiting")]
    _, events = play(ok(before), ok(before, extra_done=1))
    assert events == [line("1/2 subpipelines complete; 1 active, 1 waiting, 0 failed.")]


# ── Completion ──────────────────────────────────────────────────────────────────────────────────────────────────

def test_completion_arrives_alone_even_when_subpipelines_changed_in_the_same_reading():
    before = [subpipeline("A", "a1", "progressing"), subpipeline("B", "b1", "progressing")]
    after = [subpipeline("A", "a1", "done"), subpipeline("B", "b1", "done")]
    _, events = play(ok(before), ok(after, complete=1))
    assert events == [line("COMPLETE — 2/2 subpipelines complete.")]


def test_completion_is_reported_once():
    done = [subpipeline("A", "a1", "done")]
    _, first, second = play(ok([subpipeline("A", "a1", "progressing")]), ok(done, complete=1), ok(done, complete=1))
    assert first == [line("COMPLETE — 1/1 subpipelines complete.")]
    assert second == []


# ── Status unavailable: each reason the relay refuses to report progress ──────────────────────────────────────

def unavailable(reason):
    return [line(f"status unavailable — {reason}.")]


def test_an_exporter_with_no_healthy_reading_is_unavailable():
    assert play(ok([subpipeline("A", "a1", "progressing")], up=0))[0] == unavailable("the exporter has no healthy reading")


def test_an_exporter_that_does_not_report_up_at_all_is_unavailable():
    assert play(ok([subpipeline("A", "a1", "progressing")], up=None))[0] == unavailable("the exporter has no healthy reading")


def test_a_reading_with_no_run_identity_is_refused_as_another_run():
    reason = "Prometheus is not serving this run; refusing mismatched progress"
    assert play(ok([subpipeline("A", "a1", "progressing")], run_hash=None))[0] == unavailable(reason)


def test_a_reading_for_another_run_is_refused():
    reason = "Prometheus is not serving this run; refusing mismatched progress"
    assert play(ok([subpipeline("A", "a1", "progressing")], run_hash=OTHER_HASH))[0] == unavailable(reason)


def test_a_reading_that_serves_two_runs_at_once_is_refused():
    reason = "Prometheus is not serving this run; refusing mismatched progress"
    assert play(ok([subpipeline("A", "a1", "progressing")], extra_run_hashes=[OTHER_HASH]))[0] == unavailable(reason)


def test_a_snapshot_with_no_age_is_stale():
    assert play(ok([subpipeline("A", "a1", "progressing")], age=None))[0] == unavailable("the exporter snapshot is stale")


def test_a_snapshot_from_the_future_is_stale():
    assert play(ok([subpipeline("A", "a1", "progressing")], age=-1))[0] == unavailable("the exporter snapshot is stale")


def test_a_snapshot_exactly_at_the_age_limit_is_still_read():
    (first,) = play(ok([subpipeline("A", "a1", "progressing")], age=90))
    assert first == [line("0/1 subpipelines complete; 1 active, 0 waiting, 0 failed.")]


def test_a_snapshot_past_the_age_limit_is_stale():
    assert play(ok([subpipeline("A", "a1", "progressing")], age=91))[0] == unavailable("the exporter snapshot is stale")


def test_an_unreachable_prometheus_is_unavailable():
    assert play(OSError("connection refused"))[0] == unavailable("Prometheus is unreachable")


def test_an_http_error_from_prometheus_is_unavailable():
    assert play((500, {}))[0] == unavailable("Prometheus is unreachable")


def test_a_non_json_reply_from_prometheus_is_unavailable():
    assert play((200, "not a dict"))[0] == unavailable("Prometheus is unreachable")


def test_a_value_error_while_reading_prometheus_is_unavailable():
    assert play(ValueError("bad json"))[0] == unavailable("Prometheus is unreachable")


def test_a_failed_prometheus_query_is_unavailable():
    assert play((200, {"status": "error"}))[0] == unavailable("Prometheus query failed")


def test_a_reply_without_a_result_list_is_unavailable():
    assert play((200, {"status": "success", "data": {}}))[0] == unavailable("Prometheus returned no metric vector")


def test_a_sample_without_a_value_is_unavailable():
    broken = {"status": "success", "data": {"result": [{"metric": {"__name__": "load_monitor_up"}}]}}
    assert play((200, broken))[0] == unavailable("Prometheus returned an invalid metric sample")


def test_an_outage_is_reported_once_and_a_second_outage_after_recovery_is_reported_again():
    subpipelines = [subpipeline("A", "a1", "progressing")]
    start, first, silent, restored, second = play(
        ok(subpipelines), OSError("down"), OSError("down"), ok(subpipelines), OSError("down"))
    assert start and first == unavailable("Prometheus is unreachable")
    assert silent == []
    assert restored == [line("monitoring restored; 0/1 subpipelines complete; 1 active, 0 waiting, 0 failed.")]
    assert second == unavailable("Prometheus is unreachable")


# ── Recovery: what the agent hears when monitoring returns ──────────────────────────────────────────────────────

def test_a_subpipeline_change_during_an_outage_is_summarised_on_recovery_not_replayed():
    before = [subpipeline("A", "a1", "progressing"), subpipeline("B", "b1", "progressing")]
    after = [subpipeline("A", "a1", "done"), subpipeline("B", "b1", "progressing")]
    _, _, restored = play(ok(before), OSError("down"), ok(after))
    assert restored == [line("monitoring restored; 1/2 subpipelines complete; 1 active, 0 waiting, 0 failed.")]


def test_a_finished_load_seen_on_recovery_reports_completion_not_a_restore():
    subpipelines = [subpipeline("A", "a1", "progressing")]
    done = [subpipeline("A", "a1", "done")]
    _, _, final = play(ok(subpipelines), OSError("down"), ok(done, complete=1))
    assert final == [line("COMPLETE — 1/1 subpipelines complete.")]
