#!/usr/bin/env python3
"""Send every line of a load's log files to this process's output, each under its file's name, with database addresses and
secrets hidden.

    python keep_logs.py --logs <folder> --errors <load-errors.log> --hours <N>

The AWS load task's disk ends with the task, so this is how a load's log reaches CloudWatch. Each file is read on from where
it was left; a rotated file is read to its end before the new one, and a rewritten one from its start. On a stop (TERM) it
sends what is left, a last line with no newline too.

It is the task's essential container, so the task ends when it does: after `--hours`, or once the run execution that
RUN_EXECUTION names is over (an aborted execution stops no task by itself). A task is billed while it runs.
"""
from __future__ import annotations

import argparse
import os
import signal
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # load_jobs sits beside this file

from load_jobs import redact  # noqa: E402

EVERY_SECONDS = 5
LOOK_SECONDS = 60  # between two looks at the run execution
OVER_LOOKS = 2  # looks in a row that find it over: the run stops its own task first
READ_BYTES = 1024**2  # one read of a file, so a large file is not held whole


class Run:
    """The run execution that started this task. Only an answer that it is no longer running counts: a failed look
    never ends a load."""

    def __init__(self, execution: str, client, every: float = LOOK_SECONDS):
        self.execution, self.client, self.every = execution, client, every
        self.looked, self.ended = time.monotonic(), 0

    def over(self) -> bool:
        if time.monotonic() - self.looked < self.every:
            return False
        self.looked = time.monotonic()
        try:
            status = self.client.describe_execution(executionArn=self.execution)["status"]
        except Exception as error:  # noqa: BLE001  the next look asks again
            print(f"the run execution could not be read: {type(error).__name__}", flush=True)
            status = "RUNNING"
        self.ended = 0 if status == "RUNNING" else self.ended + 1
        return self.ended >= OVER_LOOKS


class Follower:
    """The log files being followed, each with its open file and the start of a line still being written."""

    def __init__(self, logs: Path, errors: Path, say=print):
        self.logs, self.errors, self.say = logs, errors, say
        self.open: dict[Path, tuple[object, bytes]] = {}

    def files(self) -> list[Path]:
        found = sorted(self.logs.iterdir()) if self.logs.is_dir() else []
        return [path for path in [*found, self.errors] if path.is_file()]

    def send(self, name: str, line: bytes) -> None:
        self.say(f"{name}: {redact(line.decode(errors='replace'))}")

    def read(self, path: Path, handle, partial: bytes) -> bytes:
        """Send every whole line the file holds past where it was left; return the unfinished one."""
        while data := handle.read(READ_BYTES):
            *lines, partial = (partial + data).split(b"\n")
            for line in lines:
                self.send(path.name, line)
        return partial

    def follow(self, path: Path) -> None:
        handle, partial = self.open.get(path) or (path.open("rb"), b"")
        held = os.fstat(handle.fileno())
        if held.st_size < handle.tell():  # rewritten: a step's next attempt starts its log again
            handle.seek(0)
            partial = b""
        partial = self.read(path, handle, partial)
        if path.stat().st_ino != held.st_ino:  # rotated: the old file is read out, the new one is next
            if partial:
                self.send(path.name, partial)
            handle.close()
            handle, partial = path.open("rb"), b""
            partial = self.read(path, handle, partial)
        self.open[path] = (handle, partial)

    def pass_over(self) -> None:
        for path in self.files():
            try:
                self.follow(path)
            except OSError:  # gone or renamed between the listing and the read: the next pass reads it
                continue

    def finish(self) -> None:
        self.pass_over()
        for path, (handle, partial) in self.open.items():
            if partial:
                self.send(path.name, partial)
            handle.close()
        self.open.clear()


def keep(follower: Follower, stop: threading.Event, seconds: float, *, over=lambda: False,
         every: float = EVERY_SECONDS) -> str:
    """Follow until stopped, until `seconds` pass or until the run is over, then send what is left. Says which."""
    end = time.monotonic() + seconds
    why = "stopped"
    while not stop.is_set():
        follower.pass_over()
        if time.monotonic() >= end:
            why = "bound"
            break
        if over():
            why = "over"
            break
        pause(stop, every)
    follower.finish()
    return why


def pause(stop: threading.Event, seconds: float) -> None:
    """Sleep, ending soon after a stop. The stop is set by a signal handler, so this takes none of the event's locks."""
    end = time.monotonic() + seconds
    while not stop.is_set() and time.monotonic() < end:
        time.sleep(0.2)


def keep_documents(folder: Path, destination: str, client) -> None:
    """Put each file under `folder` in the bucket at `destination`, under its own path: the task's disk ends with the task."""
    bucket, _, prefix = destination.removeprefix("s3://").partition("/")
    for path in sorted(folder.rglob("*")):
        if path.is_file():
            client.put_object(Bucket=bucket, Key=f"{prefix}/{path.relative_to(folder).as_posix()}", Body=path.read_bytes())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--logs", required=True, type=Path)
    parser.add_argument("--errors", required=True, type=Path)
    parser.add_argument("--hours", required=True, type=int)
    parser.add_argument("--documents", type=Path, help="the folder of the run documents")
    parser.add_argument("--documents-to", help="the bucket address the run documents are put under when the task ends")
    args = parser.parse_args(argv)
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    follower = Follower(args.logs, args.errors, say=lambda line: print(line, flush=True))
    over = lambda: False  # a task started by hand has no run execution: its bound ends it
    if execution := os.environ.get("RUN_EXECUTION"):
        import boto3

        over = Run(execution, boto3.client("stepfunctions")).over
    why = keep(follower, stop, args.hours * 3600, over=over)
    if why == "bound":
        print(f"the load task reached its bound of {args.hours} hours: stopping", flush=True)
    if why == "over":
        print("the run execution that started this task is over: stopping", flush=True)
    if args.documents and args.documents_to:
        import boto3

        keep_documents(args.documents, args.documents_to, boto3.client("s3"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
