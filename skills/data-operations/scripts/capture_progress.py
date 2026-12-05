"""Flushed, counts-only events for the daily capture log."""
from __future__ import annotations

import json
import re
import sys
from time import monotonic
from typing import Callable


class CaptureProgress:
    def __init__(self, source: str):
        self.source = source if re.fullmatch(r"[a-zA-Z0-9_.-]{1,80}", source) else "unknown"
        self.started = monotonic()
        self.requests = 0
        self.next_sample = self.started

    def emit(self, event: str, **counts: int) -> None:
        print("CAPTURE_EVENT " + json.dumps({"source": self.source, "event": event, "requests": self.requests,
                                             "elapsed_s": int(monotonic() - self.started), **counts}),
              file=sys.stderr, flush=True)

    def request(self) -> None:
        self.requests += 1
        now = monotonic()
        if now >= self.next_sample:
            self.emit("progress")
            self.next_sample = now + 60

    def run(self, work: Callable[[CaptureProgress], int]) -> int:
        self.emit("started")
        try:
            result = work(self)
        except KeyboardInterrupt:
            self.emit("cancelled")
            raise
        except Exception:
            self.emit("failed")
            raise
        self.emit("failed" if result else "finished", exit_code=result)
        return result
