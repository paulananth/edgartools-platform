"""Provider capture refuses to open a connection without authority."""

from functools import partial

import httpx
import pytest

from bezalel.workers import provider_transport as transport


URL = 'https://data.sec.gov/submissions/CIK0000000001.json'


def client(monkeypatch, handler):
    real = httpx.Client
    monkeypatch.setattr(transport.httpx, 'Client', partial(real, transport=httpx.MockTransport(handler)))


def fetch(**kwargs):
    return transport.fetch(URL, 'test test@example.com', max_bytes=16,
                           requests_per_second=9, **kwargs)


def test_authority_failure_never_gets(monkeypatch):
    calls = []
    client(monkeypatch, lambda request: calls.append(request) or httpx.Response(200))
    def denied():
        raise RuntimeError('authority unavailable')
    with pytest.raises(RuntimeError):
        fetch(before_request=denied)
    assert calls == []


@pytest.mark.parametrize('status', [403, 429, 503])
def test_a_refused_request_names_the_status_the_provider_gave(monkeypatch, status):
    client(monkeypatch, lambda request: httpx.Response(status))
    with pytest.raises(ValueError, match=f'answered {status}'):
        fetch(before_request=lambda: None)
