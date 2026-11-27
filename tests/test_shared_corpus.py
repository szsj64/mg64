# -*- coding: utf-8 -*-
"""One load per run_all: a Corpus reading through the shared
store must report exactly what it would have loaded itself."""

from __future__ import annotations

import unittest

from analysis import corpus as C
from analysis.paths import Paths


class TheView(unittest.TestCase):

    def setUp(self):
        C.open_shared(Paths(None))
        self.addCleanup(C.close_shared)

    def _loaded(self, corpus, key, value, tally=None):
        corpus._cache[key] = value
        if tally is not None:
            corpus.tallies[key] = tally

    def test_a_second_corpus_sees_only_what_it_asks_for(self):
        first = C.Corpus(Paths(None))
        self._loaded(first, "jms", [{"a": 1}])
        self._loaded(first, "romano", [{"b": 2}], tally={"x": 3})
        second = C.Corpus(Paths(None))
        self.assertEqual(second.counts(), {})          # nothing asked for yet
        self.assertEqual(second.fingerprints(), {})
        self.assertIn("romano", second._cache)          # asked: pulled
        self.assertEqual(second.counts(), {"romano": 1})
        self.assertEqual(second.tallies, {"romano": {"x": 3}})
        self.assertIs(second._cache["romano"], first._cache["romano"])

    def test_fingerprints_are_not_shared(self):
        first = C.Corpus(Paths(None))
        self._loaded(first, "jms", [{"a": 1}])
        fp = first.fingerprints()["jms"]
        second = C.Corpus(Paths(None))
        second._cache.get("jms")
        self.assertNotIn("_fingerprint_jms", dict(second._cache))
        self.assertEqual(second.fingerprints()["jms"], fp)

    def test_a_mutation_shows_in_the_next_fingerprint(self):
        first = C.Corpus(Paths(None))
        self._loaded(first, "jms", [{"a": 1}])
        fp = first.fingerprints()["jms"]
        first._cache["jms"][0]["a"] = 2           # an analysis altering its input
        second = C.Corpus(Paths(None))
        second._cache.get("jms")
        self.assertNotEqual(second.fingerprints()["jms"], fp)

    def test_another_build_root_is_not_shared(self):
        first = C.Corpus(Paths(None))
        self._loaded(first, "jms", [{"a": 1}])
        other = C.Corpus(Paths("/nonexistent/other_build"))
        self.assertNotIn("jms", other._cache)

    def test_a_derived_key_brings_what_it_was_derived_from(self):
        first = C.Corpus(Paths(None))
        for key in ("jms", "mg64", "romano", "_father_lexicon", "_romano_converted"):
            self._loaded(first, key, [{"k": key}])
        second = C.Corpus(Paths(None))
        self.assertIn("_romano_converted", second._cache)
        self.assertEqual(set(second.counts()), {"jms", "mg64", "romano"})

    def test_closed_means_plain(self):
        C.close_shared()
        corpus = C.Corpus(Paths(None))
        self.assertIs(type(corpus._cache), dict)


if __name__ == "__main__":
    unittest.main()
