# -*- coding: utf-8 -*-
"""Table 4's two disagreement columns read the death place exactly
as the review tool does, and the fate as the contradictions figure does."""

import itertools
import unittest

from analysis import link_all
from export import pairbook


class _PairSet:
    def __init__(self, pairs):
        self._pairs = pairs

    def resolve(self, left, right):
        for a, b in self._pairs:
            yield a, b, None


def _rec(place="", fate=""):
    return {"death_place": place, "fate": fate, "circumstances": ""}


class TheyAgreeWithTheReviewTool(unittest.TestCase):

    PLACES = ("", "Jasenovac", "Stara Gradiška", "Mlaka", "Sisak", "Zagreb",
              "ZAGREB", "Jadovno", "nepoznato")

    def test_every_combination(self):
        for lp, rp in itertools.product(self.PLACES, repeat=2):
            with self.subTest(left=lp, right=rp):
                # both records state a death, as the two principal lists do
                a, b = _rec(lp, "ubijen"), _rec(rp, "ubijen")
                expected = pairbook.relation(a, b) in pairbook.DIFFERING
                places, _fates = link_all.death_disagreements(
                    _PairSet([(a, b)]), [], [])
                self.assertEqual(places, int(expected))


class APresenceIsNotADeath(unittest.TestCase):
    """A roster's camp is where the person was held: it names a
    place of death only when the record states a death, by fate or year."""

    def test_a_camp_without_a_stated_death_compares_nothing(self):
        pairs = [(_rec("Jasenovac"), _rec("Sisak", "ubijen"))]
        self.assertEqual(link_all.death_comparison(pairs)["places_comparable"], 0)

    def test_a_death_year_states_a_death(self):
        held = dict(_rec("Jasenovac"), death_year="1942")
        pairs = [(held, _rec("Sisak", "ubijen"))]
        self.assertEqual(link_all.death_comparison(pairs)["places_differ"], 1)

    def test_the_principal_lists_are_lists_of_the_dead(self):
        listed = dict(_rec("Jasenovac"), source="jms")
        pairs = [(listed, dict(_rec("Sisak"), source="mg64"))]
        self.assertEqual(link_all.death_comparison(pairs)["places_differ"], 1)

    def test_a_place_elsewhere_is_a_place_either_way(self):
        pairs = [(_rec("Jadovno"), _rec("Jasenovac", "ubijen"))]
        self.assertEqual(link_all.death_comparison(pairs)["places_differ"], 1)


class TheFates(unittest.TestCase):

    def test_died_against_survived_only(self):
        pairs = [(_rec(fate="ubijen"), _rec(fate="preživio")),
                 (_rec(fate="ubijen"), _rec(fate="umro")),
                 (_rec(fate="ubijen"), _rec(fate=""))]
        self.assertEqual(link_all.death_disagreements(_PairSet(pairs), [], [])[1], 1)


if __name__ == "__main__":
    unittest.main()
