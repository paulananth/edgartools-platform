"""One way the SEC is asked for a document, for every capture: which failures are asked again, after how long, and when a run
stops. A refusal (403) or a missing file (404) is never asked again."""

import io
import time

from bezalel.workers import provider_transport as transport

# Seconds waited before each new ask after the SEC's server failed or was busy (no answer, an empty one, 429 or 5xx): one such
# answer would otherwise leave a whole date to capture again.
WAITS = (5, 15, 45, 120)
DOWN = 3  # a server that fails on this many documents in a row is down, not stuck on one


def passing(status: int | None) -> bool:
    return status is None or status == 429 or 500 <= status <= 599


def get(url: str, identity: str, rate: int, approved: list[str], allowed: list[str], *,
        before_request=lambda: None, wait=time.sleep) -> bytes | None:
    """The document at an approved address, at most `rate` requests a second; None for a 404."""
    for seconds in (*WAITS, None):
        body = io.BytesIO()
        try:
            answer = transport.fetch(transport.approved_url(url, approved, allowed), identity, max_bytes=None,
                                     requests_per_second=rate, before_request=before_request, absent_ok=True, sink=body)
            if answer.status != 404 and not body.getvalue():  # it has the document and gave none of it
                raise transport.Unanswered("The provider answered with an empty document")
        except transport.Unanswered as failed:
            if seconds is None or not passing(failed.status):
                raise
            wait(seconds)
            continue
        return None if answer.status == 404 else body.getvalue()
