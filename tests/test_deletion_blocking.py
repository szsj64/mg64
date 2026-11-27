# -*- coding: utf-8 -*-
"""Deletion-neighborhood blocking for the one-edit sensitivity row.

The row allows the folded names to differ by one Levenshtein edit.  Blocking it
on sorted initials makes blocks of tens of thousands and does not finish in fifty
minutes; blocking on each name and its one-letter deletions finishes in
minutes.  These tests pin the one property that makes the swap legitimate:
no pair within one edit is lost.
"""

import itertools
import random
import unittest

from linkkit import compare, keys
from linkkit.config import LinkConfig


def _cfg():
    return LinkConfig(fuzzy_method="ld", fuzzy_threshold=1, deletion_blocking=True)


def _rec(name):
    surname, given = name.split(" ", 1)
    return {"surname": surname, "name": given}


def _all_keys(rec, cfg):
    return {keys.blocking_key(rec, cfg), *keys.alternate_blocking_keys(rec, cfg)}


class EveryPairWithinOneEditMeets(unittest.TestCase):

    def test_on_random_names_against_brute_force(self):
        rng = random.Random(64)
        alphabet = "abdeikmnorsv"
        names = set()
        while len(names) < 300:
            s = "".join(rng.choice(alphabet) for _ in range(rng.randint(3, 6)))
            g = "".join(rng.choice(alphabet) for _ in range(rng.randint(3, 5)))
            names.add(f"{s} {g}")
            # and a one-edit neighbor of it, so that close pairs exist
            w = list(f"{s} {g}"); i = rng.randrange(len(w))
            if w[i] != " ":
                w[i] = rng.choice(alphabet)
                names.add("".join(w))
        cfg = _cfg()
        recs = [_rec(n) for n in sorted(names)]
        ks = [_all_keys(r, cfg) for r in recs]
        close = 0
        for (a, ka), (b, kb) in itertools.combinations(zip(recs, ks), 2):
            d = compare.compute_name_score(keys.name_key(a, cfg), keys.name_key(b, cfg), "ld")
            if d <= 1:
                close += 1
                self.assertTrue(ka & kb, (a, b))
        self.assertGreater(close, 100)

    def test_an_edit_on_the_first_letter_meets(self):
        # which the initials blocking cannot find
        cfg = _cfg()
        self.assertTrue(_all_keys(_rec("Kovač Ivan"), cfg) & _all_keys(_rec("Covač Ivan"), cfg))

    def test_the_label_says_so(self):
        self.assertTrue(_cfg().label().endswith("_del"))

    def test_refused_where_it_would_be_incomplete(self):
        with self.assertRaises(ValueError):
            LinkConfig(fuzzy_method="ld", fuzzy_threshold=2, deletion_blocking=True)
        with self.assertRaises(ValueError):
            LinkConfig(fuzzy_method=compare.JARO_WINKLER, deletion_blocking=True)


if __name__ == "__main__":
    unittest.main()
