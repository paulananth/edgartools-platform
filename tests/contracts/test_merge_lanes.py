"""A merge unit deals its batches, and the replay of the batches already merged, out to its lanes; invented numbers only."""
import os
import time
from pathlib import Path

from bezalel.workers import mastering_merge


def square(base: int, share: list[int], offset: int) -> dict:
    """What a lane answers for its share: each position's square plus the offset, and the process that did it."""
    return {position: {"value": position * position + base + offset, "process": os.getpid()} for position in share}


def meeting(folder: str, share: list[int], offset: int) -> dict:
    """Like `square`, but a lane leaves when every lane has arrived, so no lane can take another's share."""
    (Path(folder) / str(os.getpid())).touch()
    deadline = time.monotonic() + 60
    while len(list(Path(folder).iterdir())) < 3 and time.monotonic() < deadline:
        time.sleep(0.05)
    base = 100
    return {position: {"value": position * position + base + offset, "process": os.getpid()} for position in share}


def test_each_lane_answers_its_share_and_the_answers_are_joined(tmp_path):
    answers = mastering_merge._in_lanes(meeting, (str(tmp_path),), list(range(10)), 3, (5,))

    assert {position: answer["value"] for position, answer in answers.items()} == {p: p * p + 105 for p in range(10)}
    assert os.getpid() not in {answer["process"] for answer in answers.values()}  # the shares ran in lane processes
    assert len({answer["process"] for answer in answers.values()}) == 3


def test_one_lane_or_one_item_stays_in_this_process():
    for items, lanes in (([4, 7, 9], 1), ([4], 8)):
        answers = mastering_merge._in_lanes(square, (0,), items, lanes, (0,))

        assert {answer["process"] for answer in answers.values()} == {os.getpid()}
        assert sorted(answers) == items


def test_no_items_gives_no_answers_and_starts_no_process():
    assert mastering_merge._in_lanes(square, (0,), [], 4, (0,)) == {}
