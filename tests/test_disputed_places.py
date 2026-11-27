# -*- coding: utf-8 -*-
"""The places named where linked records disagree.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

import unittest
from collections import Counter, defaultdict

from analysis import triangulate as t


def _rec(place, fate="ubijen", source="cendo"):
    return {"death_place": place, "fate": fate, "circumstances": "", "source": source}


class TheTally(unittest.TestCase):

    def setUp(self):
        self.tally, self.printed, self.differing = defaultdict(Counter), defaultdict(Counter), Counter()

    def test_the_three_scopes(self):
        pair = [(_rec("Sisak"), _rec("Zagreb"))]
        t._tally_disputes("jms", "mg64", pair, self.tally, self.printed, self.differing)
        t._tally_disputes("mg64", "cendo", pair, self.tally, self.printed, self.differing)
        t._tally_disputes("cendo", "zbl", pair, self.tally, self.printed, self.differing)
        self.assertEqual(self.differing["all_pairs_of_sources"], 3)
        self.assertEqual(self.differing["without_the_jasenovac_list"], 2)
        self.assertEqual(self.differing["without_either_principal_list"], 1)

    def test_a_pair_that_agrees_is_not_counted(self):
        t._tally_disputes("cendo", "zbl", [(_rec("Sisak"), _rec("SISAK"))],
                          self.tally, self.printed, self.differing)
        self.assertEqual(sum(self.differing.values()), 0)

    def test_the_sites_count_as_one_place(self):
        t._tally_disputes("cendo", "zbl", [(_rec("Stara Gradiška"), _rec("Sisak"))],
                          self.tally, self.printed, self.differing)
        self.assertEqual(self.tally["all_pairs_of_sources"]["the Jasenovac sites"], 1)

    def test_reviewed_spellings_merge_and_others_do_not(self):
        t._tally_disputes("cendo", "zbl", [(_rec("Aušvic"), _rec("Sisak")),
                                           (_rec("Oświęcim"), _rec("Zagreb")),
                                           (_rec("Nemački logor"), _rec("Sisak"))],
                          self.tally, self.printed, self.differing)
        scope = self.tally["all_pairs_of_sources"]
        self.assertEqual(scope["Auschwitz"], 2)
        self.assertEqual(scope["nemacki logor"], 1)

    def test_the_report_shows_the_merged_name_and_the_printed_form(self):
        t._tally_disputes("cendo", "zbl", [(_rec("Aušvic"), _rec("Sisak"))],
                          self.tally, self.printed, self.differing)
        rows = t.disputed_places(self.tally, self.printed, self.differing)
        shown = {r["place"] for r in rows["all_pairs_of_sources"]["most_named"]}
        self.assertEqual(shown, {"Auschwitz", "Sisak"})


class TheRate(unittest.TestCase):
    """A place named often is not thereby a place disputed often."""

    def test_the_rate_has_the_pairs_naming_the_place_as_denominator(self):
        tally, printed, differing = defaultdict(Counter), defaultdict(Counter), Counter()
        comparable, residue = defaultdict(Counter), {
            "by_pair_of_sources": Counter(), "the_sites_against": Counter(),
            "rests_on": defaultdict(Counter),
            "the_sites_against_by_pair": defaultdict(Counter),
            "rests_on_where_the_sites_are_named": defaultdict(Counter)}
        pairs = [(_rec("Jasenovac"), _rec("Jasenovac"))] * 3 + \
                [(_rec("Jasenovac"), _rec("Aušvic"))]
        t._tally_disputes("cendo", "auschwitz", pairs, tally, printed, differing,
                          comparable, residue)
        out = t.disputed_places(tally, printed, differing, comparable=comparable,
                                residue=residue)
        rows = {r["place"]: r for r in out["without_either_principal_list"]["most_named"]}
        self.assertEqual(rows["the Jasenovac sites"]["dispute_rate_pct"], 25.0)
        self.assertEqual(rows["Auschwitz"]["dispute_rate_pct"], 100.0)
        self.assertEqual(out["without_either_principal_list_the_sites_against"],
                         {"Auschwitz": 1})
        self.assertEqual(out["without_either_principal_list_by_pair_of_sources"],
                         {"cendo__auschwitz": 1})
        self.assertIn("cendo__auschwitz",
                      out["without_either_principal_list_fields_each_pair_rests_on"])
        self.assertEqual(
            out["without_either_principal_list_the_sites_against_by_pair_of_sources"],
            {"cendo__auschwitz": {"Auschwitz": 1}})


if __name__ == "__main__":
    unittest.main()
