# -*- coding: utf-8 -*-
"""The bit-parallel edit distance equals the dynamic program it replaced:
exhaustively on short strings, and on random long ones."""

from __future__ import annotations

import itertools
import random
import unittest

from linkkit.compare import _levenshtein_dp, levenshtein_distance


class TheSameDistance(unittest.TestCase):

    def test_exhaustive_short_strings(self):
        words = ["".join(p) for n in range(0, 6)
                 for p in itertools.product("abč", repeat=n)]
        for a in words:
            for b in words:
                if levenshtein_distance(a, b) != _levenshtein_dp(a, b):
                    self.fail(f"{a!r} {b!r}")

    def test_random_long_strings_and_unicode(self):
        rnd = random.Random(20260929)
        alphabet = "aeiounmrstlkvjčćšžđ -ЈОВАН"
        for _ in range(20000):
            a = "".join(rnd.choice(alphabet) for _ in range(rnd.randint(0, 90)))
            b = "".join(rnd.choice(alphabet) for _ in range(rnd.randint(0, 90)))
            self.assertEqual(levenshtein_distance(a, b), _levenshtein_dp(a, b), (a, b))

    def test_known_values(self):
        for a, b, d in (("", "", 0), ("", "abc", 3), ("kitten", "sitting", 3),
                        ("flaw", "lawn", 2), ("mihajlo", "mihailo", 1),
                        ("x" * 70, "x" * 69 + "y", 1)):
            self.assertEqual(levenshtein_distance(a, b), d)
            self.assertEqual(levenshtein_distance(b, a), d)


if __name__ == "__main__":
    unittest.main()
