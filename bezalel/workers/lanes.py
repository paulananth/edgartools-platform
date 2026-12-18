"""Work dealt out to processes: each takes every n-th item in turn, so each gets a share of every stretch of the work."""
from __future__ import annotations


def spread(work: list, count: int) -> list[list]:
    """The work dealt out to `count` processes in turn."""
    return [work[turn::count] for turn in range(count)]


def in_lanes(task, before: tuple, items: list, lanes: int, after: tuple = ()) -> list:
    """`task(*before, share, *after)` for each share of the items dealt out to the lanes, one process a share when
    there is more than one (spawned: a process shares no connection with this one); each share's answer, in turn."""
    from concurrent.futures import ProcessPoolExecutor
    from multiprocessing import get_context

    shares = [share for share in spread(items, max(1, min(lanes, len(items)))) if share]
    if len(shares) <= 1:
        return [task(*before, share, *after) for share in shares]
    with ProcessPoolExecutor(len(shares), mp_context=get_context("spawn")) as pool:
        return [part.result() for part in [pool.submit(task, *before, share, *after) for share in shares]]
