"""A temporary renewal outage can recover, and lost authority stops work."""

from __future__ import annotations

import threading

from edgar_warehouse.workers import __main__ as runner, control
from tests.support.patching import checked

ENVELOPE = {"heartbeat_seconds": 0.01, "claim": {"proof": [{"expires_at": "x"}], "step": "s", "key": "k"}}
PATIENCE = 30  # a test that is going to fail waits this long for an event that never comes


def counting(monkeypatch, behaviour, until):
    """Replace `control.renew` with `behaviour(call_number, envelope)`; the event is set at call number `until`."""
    reached, calls = threading.Event(), []

    def renew(envelope):
        calls.append(1)
        try:
            return behaviour(len(calls), envelope)
        finally:
            if len(calls) >= until:
                reached.set()

    checked(monkeypatch, control, "renew", renew)
    return reached


def test_a_renewal_that_cannot_reach_bookkeeping_is_tried_again(monkeypatch):
    def drop_first(n, envelope):
        if n == 1:
            raise RuntimeError("SSL connection has been closed unexpectedly")
        return envelope

    reached = counting(monkeypatch, drop_first, until=3)
    with runner.Renewal(dict(ENVELOPE)) as renewal:
        assert reached.wait(PATIENCE), "the heartbeat never tried again"
    assert renewal.error is None and not renewal.lost and renewal.renewed >= 2


def test_a_refused_lease_stops_the_work_at_once(monkeypatch):
    def refuse(n, envelope):
        raise RuntimeError("(psycopg2.errors.RaiseException) Stale lease")

    counting(monkeypatch, refuse, until=1)
    work_that_would_run_on, stopped = threading.Event(), False
    try:
        with runner.Renewal(dict(ENVELOPE)) as renewal:
            work_that_would_run_on.wait(PATIENCE)  # the refusal interrupts this wait
    except KeyboardInterrupt:
        stopped = True
    assert stopped, "the work ran on after its lease was refused"
    assert renewal.lost and "Stale lease" in str(renewal.error) and renewal.renewed == 0
    assert renewal.state().startswith("renewal failed ") and "(0 renewals)" in renewal.state()
