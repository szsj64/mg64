# -*- coding: utf-8 -*-
"""Every stats file fingerprints the records it was computed from.

The code digest cannot see the data.  A fix to the CENDO table extractor,
which sits outside the digest, changed 6,565 records while the digest and
every record count stayed the same.  These tests pin the guard against
that: :meth:`analysis.corpus.Corpus.fingerprints`.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import copy
import unittest

from analysis import corpus as corpus_module


def _corpus_with(records):
    c = corpus_module.Corpus.__new__(corpus_module.Corpus)
    c._cache = {"cendo": records}
    c.tallies = {}
    return c


RECORDS = [
    {"record_id": "cendo/90001", "name": "Oskar", "birth_year": "1896",
     "death_place": "", "extra": {"community": "Zagreb"}},
    {"record_id": "cendo/90002", "name": "Zlatko", "birth_year": "1907",
     "death_place": "", "extra": {"community": "Zagreb"}},
]


class Fingerprints(unittest.TestCase):

    def test_it_is_stable(self):
        self.assertEqual(_corpus_with(RECORDS).fingerprints(),
                         _corpus_with(copy.deepcopy(RECORDS)).fingerprints())

    def test_the_cendo_defect_changes_it_though_the_count_does_not(self):
        """The old extraction: the birth year in the death-place field."""
        broken = copy.deepcopy(RECORDS)
        broken[0]["birth_year"], broken[0]["death_place"] = "", "1896"
        good, bad = _corpus_with(RECORDS), _corpus_with(broken)
        self.assertEqual(good.counts(), bad.counts())
        self.assertNotEqual(good.fingerprints(), bad.fingerprints())

    def test_record_order_counts(self):
        self.assertNotEqual(_corpus_with(RECORDS).fingerprints(),
                            _corpus_with(RECORDS[::-1]).fingerprints())

    def test_it_never_loads_anything(self):
        self.assertEqual(_corpus_with([]).fingerprints()["cendo"],
                         _corpus_with([]).fingerprints()["cendo"])
        c = _corpus_with(RECORDS)
        self.assertEqual(set(c.fingerprints()), {"cendo"})


if __name__ == "__main__":
    unittest.main()
