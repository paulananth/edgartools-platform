"""A capture asks again after an answer that says the provider's server failed or is busy, and stops at once on a refusal."""
import importlib.util
import sys
from functools import partial
from pathlib import Path

import httpx
import pytest

from bezalel.workers import provider_transport as transport

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("sec_daily_capture", ROOT / "scripts/ops/sec_daily_capture.py")
daily = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = daily
spec.loader.exec_module(daily)

URL = "https://www.sec.gov/Archives/edgar/data/9000001/000900000126000001/index.json"


EMPTY = "empty"


def answered(status):
    return httpx.Response(200, content=b"") if status == EMPTY else httpx.Response(status, content=b"{}")


def asking(monkeypatch, statuses):
    """A GET whose provider gives these statuses in turn, the last one from then on (`EMPTY`: a 200 with no body); and the waits
    it took."""
    answers, waits = list(statuses), []
    real = httpx.Client
    monkeypatch.setattr(transport.httpx, "Client", partial(real, transport=httpx.MockTransport(
        lambda request: answered(answers.pop(0) if len(answers) > 1 else answers[0]))))
    return daily.sec_get("invented invented@example.com", 9, source="sec.thirteenf.securities", wait=waits.append), waits


@pytest.mark.parametrize("failed", [429, 500, 502, 503, 504, 507, 599])
def test_a_server_error_or_busy_answer_is_asked_again(monkeypatch, failed):
    get, waits = asking(monkeypatch, [failed, failed, 200])
    assert get(URL) == b"{}"
    assert len(waits) == 2


def test_a_refusal_stops_at_once(monkeypatch):
    get, waits = asking(monkeypatch, [403])
    with pytest.raises(ValueError, match="answered 403"):
        get(URL)
    assert waits == []


def test_a_server_that_keeps_failing_stops_the_date_after_its_waits(monkeypatch):
    get, waits = asking(monkeypatch, [504])
    with pytest.raises(ValueError, match="answered 504"):
        get(URL)
    assert waits == [5, 15, 45, 120]


def test_no_answer_is_asked_again(monkeypatch):
    tries = []

    def answer(request):
        tries.append(request)
        if len(tries) == 1:
            raise httpx.ConnectError("invented")
        return httpx.Response(200, content=b"{}")

    monkeypatch.setattr(transport.httpx, "Client", partial(httpx.Client, transport=httpx.MockTransport(answer)))
    waits = []
    assert daily.sec_get("invented invented@example.com", 9, source="sec.thirteenf.securities", wait=waits.append)(URL) == b"{}"
    assert waits == [5]


def test_a_missing_file_is_none_and_not_asked_again(monkeypatch):
    get, waits = asking(monkeypatch, [404])
    assert get(URL) is None
    assert waits == []


def test_an_empty_answer_is_asked_again(monkeypatch):
    get, waits = asking(monkeypatch, [EMPTY, 200])
    assert get(URL) == b"{}"
    assert waits == [5]


def test_a_document_that_stays_empty_stops_the_date_and_is_never_a_missing_one(monkeypatch):
    get, waits = asking(monkeypatch, [EMPTY])
    with pytest.raises(transport.Unanswered, match="empty document"):
        get(URL)
    assert waits == [5, 15, 45, 120]
