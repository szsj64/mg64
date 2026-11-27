# -*- coding: utf-8 -*-
"""analysis.parallel: results in job order, and serial when asked."""

from __future__ import annotations

import os
import time
import unittest
from unittest import mock

from analysis import parallel


def _slow_for_early_jobs(n):
    time.sleep(0.05 * (5 - n) if n < 5 else 0)   # early jobs finish LAST
    return n * n, os.getpid()


class InOrder(unittest.TestCase):

    def test_results_follow_the_jobs_not_the_finish(self):
        with mock.patch.dict(os.environ, {"JRL_WORKERS": "4"}):
            out = parallel.map_in_order(_slow_for_early_jobs, range(12))
        self.assertEqual([v for v, _pid in out], [n * n for n in range(12)])
        self.assertGreater(len({pid for _v, pid in out}), 1)   # really in workers

    def test_serial_when_one_worker(self):
        with mock.patch.dict(os.environ, {"JRL_WORKERS": "1"}):
            out = parallel.map_in_order(_slow_for_early_jobs, range(4))
        self.assertEqual({pid for _v, pid in out}, {os.getpid()})

    def test_closures_are_fine(self):
        big = list(range(100000))                     # inherited, never pickled
        with mock.patch.dict(os.environ, {"JRL_WORKERS": "3"}):
            out = parallel.map_in_order(lambda i: big[i] + 1, [5, 7, 9])
        self.assertEqual(out, [6, 8, 10])

    def test_a_bad_setting_falls_back(self):
        with mock.patch.dict(os.environ, {"JRL_WORKERS": "lots"}):
            self.assertEqual(parallel.workers(), 4)
        with mock.patch.dict(os.environ, {"JRL_WORKERS": "0"}):
            self.assertEqual(parallel.workers(), 1)

    def test_an_error_in_a_worker_is_raised(self):
        def boom(i):
            if i == 2:
                raise ValueError("job 2")
            return i
        with mock.patch.dict(os.environ, {"JRL_WORKERS": "2"}):
            with self.assertRaises(ValueError):
                parallel.map_in_order(boom, range(4))


if __name__ == "__main__":
    unittest.main()
