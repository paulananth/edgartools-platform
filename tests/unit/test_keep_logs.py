"""The AWS load task's keeper: every log line reaches the task's log, with addresses hidden, and the task ends when its run does."""

from __future__ import annotations

import sys
import threading
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "skills" / "data-operations" / "scripts"))
import keep_logs  # noqa: E402


@pytest.fixture
def followed(tmp_path):
    """A follower of a logs folder and an error log, and the lines it has sent."""
    logs, errors, sent = tmp_path / "logs", tmp_path / "load-errors.log", []
    logs.mkdir()
    return logs, errors, sent, keep_logs.Follower(logs, errors, say=sent.append)


def add(path: Path, text: str) -> None:
    with path.open("a") as handle:
        handle.write(text)


def test_each_whole_line_is_sent_once_under_its_files_name_and_the_unfinished_one_at_the_end(followed):
    logs, errors, sent, follower = followed
    add(logs / "chain-r.log", "first\nsec")
    follower.pass_over()
    assert sent == ["chain-r.log: first"]
    add(logs / "chain-r.log", "ond\n")
    add(errors, "an error\nlast words")
    follower.pass_over()
    follower.finish()
    assert sent == ["chain-r.log: first", "chain-r.log: second", "load-errors.log: an error", "load-errors.log: last words"]


def test_no_database_address_or_secret_is_sent(followed):
    _, errors, sent, follower = followed
    add(errors, 'OperationalError: connection to server at "db.invalid" (10.1.2.3), port 5432 failed\n'
                "postgresql://u:pw1@db.invalid/x password=pw2\n")
    follower.finish()
    for hidden in ("db.invalid", "10.1.2.3", "pw1", "pw2"):
        assert hidden not in "\n".join(sent)
    assert "OperationalError" in sent[0] and "port 5432 failed" in sent[0]


def test_a_rotated_file_is_read_to_its_end_before_the_new_one(followed):
    _, errors, sent, follower = followed
    add(errors, "one\n")
    follower.pass_over()
    add(errors, "two, written just before the rotation\n")
    errors.rename(errors.with_name(errors.name + ".1"))
    add(errors, "three\n")
    follower.pass_over()
    assert [line.split(": ", 1)[1] for line in sent] == ["one", "two, written just before the rotation", "three"]


def test_a_rewritten_file_is_read_from_its_start(followed):
    logs, _, sent, follower = followed
    (logs / "chain-r-step.log").write_text("the first attempt, a long line\n")
    follower.pass_over()
    (logs / "chain-r-step.log").write_text("again\n")
    follower.pass_over()
    assert sent[-1] == "chain-r-step.log: again"


class StepFunctions:
    """`describe_execution` as boto3 answers it: a status, or an error."""

    def __init__(self, *answers):
        self.answers = list(answers)

    def describe_execution(self, executionArn):
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return {"status": answer}


def test_the_run_is_over_only_after_two_looks_in_a_row_say_so():
    run = keep_logs.Run("arn", StepFunctions("RUNNING", "ABORTED", ConnectionError(), "ABORTED", "ABORTED"), every=0)
    assert [run.over() for _ in range(5)] == [False, False, False, False, True]


def test_an_over_run_ends_the_keeper_which_sends_what_is_left(followed):
    logs, _, sent, follower = followed
    add(logs / "chain-r.log", "unfinished")
    assert keep_logs.keep(follower, threading.Event(), 3600, over=lambda: True) == "over"
    assert sent == ["chain-r.log: unfinished"]


def test_the_keeper_ends_at_its_bound_and_on_a_stop(followed):
    _, _, _, follower = followed
    assert keep_logs.keep(follower, threading.Event(), 0) == "bound"
    stop = threading.Event()
    stop.set()
    assert keep_logs.keep(follower, stop, 3600) == "stopped"


class Store:
    def __init__(self):
        self.put = {}

    def put_object(self, Bucket, Key, Body):  # noqa: N803 the client's own argument names
        self.put[(Bucket, Key)] = Body


def test_the_run_documents_are_kept_in_the_bucket_under_their_own_paths(tmp_path):
    (tmp_path / "load" / "src").mkdir(parents=True)
    (tmp_path / "load" / "src" / "report.json").write_bytes(b"{}")
    (tmp_path / "frozen.json").write_bytes(b"[]")
    store = Store()
    keep_logs.keep_documents(tmp_path, "s3://invented-bucket/load/manifests", store)
    assert store.put == {("invented-bucket", "load/manifests/load/src/report.json"): b"{}",
                         ("invented-bucket", "load/manifests/frozen.json"): b"[]"}
