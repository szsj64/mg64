# -*- coding: utf-8 -*-
"""Orientation is a named, recorded, reversible setting, not a
run-time patch that could not be undone and that nothing recorded."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from unittest import mock

from analysis import link_all, runner
from analysis.paths import Paths


class TheSetting(unittest.TestCase):

    def test_published_by_default(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("JRL_ORIENTATION", None)
            self.assertEqual(link_all.orientation(), "published")
            self.assertEqual(tuple(link_all.crossref_pair("miletic", "jms")), ("miletic", "jms"))
            self.assertEqual(tuple(link_all.crossref_pair("znaci", "jms")), ("jms", "znaci"))

    def test_reversed_and_back_in_one_process(self):
        with mock.patch.dict(os.environ, {"JRL_ORIENTATION": "reversed"}):
            self.assertEqual(tuple(link_all.crossref_pair("miletic", "jms")), ("jms", "miletic"))
            self.assertEqual(tuple(link_all.crossref_pair("znaci", "mg64")), ("mg64", "znaci"))
            names = {l.name for l in link_all.linkages()}
            self.assertIn("jms__miletic", names)
            self.assertIn("jms__mg64", names)           # the principal one is unchanged
            self.assertIsNone(link_all._check_orientation("jms__miletic", 83837, 14140))
        self.assertEqual(tuple(link_all.crossref_pair("miletic", "jms")), ("miletic", "jms"))
        with self.assertRaises(SystemExit):
            link_all._check_orientation("mg64__jms", 657101, 83837)

    def test_a_bad_value_is_refused(self):
        with mock.patch.dict(os.environ, {"JRL_ORIENTATION": "sideways"}):
            with self.assertRaises(SystemExit):
                link_all.orientation()

    def test_the_same_linkages_either_way(self):
        published = {tuple(sorted((l.left, l.right))) for l in link_all.linkages()}
        with mock.patch.dict(os.environ, {"JRL_ORIENTATION": "reversed"}):
            reversed_ = {tuple(sorted((l.left, l.right))) for l in link_all.linkages()}
        self.assertEqual(published, reversed_)


class TheBuildRemembersIt(unittest.TestCase):

    def _build(self, recorded):
        tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(tmp, "analysis"))
        prov = {"code_digest": "x"}
        if recorded:
            prov["orientation"] = recorded
        with open(os.path.join(tmp, "analysis", "link_all_stats.json"), "w") as fh:
            json.dump({"_provenance": prov}, fh)
        return Paths(tmp)

    def test_a_mismatch_stops_the_run(self):
        paths = self._build("reversed")
        with mock.patch.dict(os.environ, {"JRL_ORIENTATION": "published"}):
            with self.assertRaises(SystemExit) as caught:
                runner.check_orientation_of_build(paths)
        self.assertIn("JRL_ORIENTATION=reversed", str(caught.exception))
        with mock.patch.dict(os.environ, {"JRL_ORIENTATION": "reversed"}):
            runner.check_orientation_of_build(paths)      # matches: fine

    def test_an_old_build_counts_as_published(self):
        paths = self._build(None)
        with mock.patch.dict(os.environ, {"JRL_ORIENTATION": "published"}):
            runner.check_orientation_of_build(paths)
        with mock.patch.dict(os.environ, {"JRL_ORIENTATION": "reversed"}):
            with self.assertRaises(SystemExit):
                runner.check_orientation_of_build(paths)

    def test_a_reversed_linkage_is_never_written_into_the_real_build(self):
        with mock.patch.dict(os.environ, {"JRL_ORIENTATION": "reversed"}):
            os.environ.pop("JRL_BUILD", None)
            with self.assertRaises(SystemExit) as caught:
                link_all.main([])
        self.assertIn("never written into the real build", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
