# -*- coding: utf-8 -*-
"""Independent pieces of an analysis, computed in forked worker processes.

    from analysis import parallel
    results = parallel.map_in_order(work, jobs)

Added 2026-09-29 (the refactor's phase 1).  Several analyses repeat one
independent computation many times -- ``link_all`` forms 27 linkages,
``sensitivity`` re-links the principal pair of lists once per variant -- and
each of those is a pure function of data the parent has already loaded.  A
forked worker inherits that data without copying it, so the only thing that
travels between processes is the job's position and its result.

What is guaranteed, and why it is enough:

* the results come back **in the order of the jobs**, whichever worker
  finished first, so a caller that reports them in order reports exactly what
  a serial run would;
* ``work`` is called with the job's index into a list the workers inherited,
  never with the job itself, so nothing large is pickled on the way out;
* ``JRL_WORKERS=1`` (or a single job) runs everything serially in this
  process, as before -- for debugging, and so that nothing depends on
  multiprocessing being available.

Nothing here decides a number.  The equivalence gate (``tools.equivalence``)
is what shows that a parallel build equals a serial one.
"""

from __future__ import annotations

import os
from typing import Callable, List, Sequence, TypeVar

T = TypeVar("T")
R = TypeVar("R")

_WORK: List = []


def workers() -> int:
    """How many processes work at once (environment ``JRL_WORKERS``, default 4).

    Four, not the core count: every worker holds its own copy of whatever it
    touches, and the register alone is several hundred megabytes once a worker
    has written to its pages.
    """
    try:
        return max(1, int(os.environ.get("JRL_WORKERS", "4")))
    except ValueError:
        return 4


def _call(index: int):
    work, jobs = _WORK
    return index, work(jobs[index])


def map_in_order(work: Callable[[T], R], jobs: Sequence[T]) -> List[R]:
    """``[work(job) for job in jobs]``, computed by forked workers."""
    global _WORK
    jobs = list(jobs)
    if workers() == 1 or len(jobs) < 2:
        return [work(job) for job in jobs]
    import multiprocessing
    _WORK = [work, jobs]
    try:
        context = multiprocessing.get_context("fork")
        with context.Pool(min(workers(), len(jobs))) as pool:
            done = dict(pool.imap_unordered(_call, range(len(jobs))))
    finally:
        _WORK = []
    return [done[i] for i in range(len(jobs))]
