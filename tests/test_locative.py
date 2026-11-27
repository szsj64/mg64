# -*- coding: utf-8 -*-
"""A variant birth place written in the locative after the list's "born" marker.

The case is Stanko Nick: the Jasenovac list's entry reads ``ROĐ.U ZAGREBU`` among its variant readings, and the
whole-word test could not see ``zagrebu`` as ``zagreb``.
"""

import unittest

from analysis import link_all
from linkkit import keys
from linkkit.linkage import link_records


class TheForms(unittest.TestCase):

    def test_the_common_declensions(self):
        cases = {"zagreb": "zagrebu", "sarajevo": "sarajevu", "visoko": "visokom",
                 "sisak": "sisku", "brestovac": "brestovcu", "rijeka": "rijeci",
                 "novska": "novskoj", "kostajnica": "kostajnici",
                 "slavonski brod": "slavonskom brodu"}
        for place, form in cases.items():
            with self.subTest(place=place):
                self.assertIn(form, keys.locative_forms(place))

    def test_nothing_for_nothing(self):
        self.assertEqual(keys.locative_forms(""), ())


class OnlyAfterTheBornMarker(unittest.TestCase):

    def test_born_in(self):
        for text in ("ABH-ASUBNOR-VS*ROĐ.U ZAGREBU", "SUB-BN*ROĐ. U ZAGREBU=3",
                     "X*ROĐEN U ZAGREBU", "x*rođena u zagrebu"):
            with self.subTest(text=text):
                self.assertTrue(keys.states_born_in({"alt_text": text}, "zagreb"))

    def test_a_death_place_in_the_locative_is_not_a_birth_place(self):
        for text in ("X*UBIJEN U ZAGREBU", "X*U ZAGREBU", "X*ZAGREBU"):
            with self.subTest(text=text):
                self.assertFalse(keys.states_born_in({"alt_text": text}, "zagreb"))

    def test_another_place_or_a_longer_word(self):
        rec = {"alt_text": "X*ROĐ.U ZAGREBU"}
        self.assertFalse(keys.states_born_in(rec, "sarajevo"))
        self.assertFalse(keys.states_born_in({"alt_text": "X*ROĐ.U ZAGREBUŠKI"}, "zagreb"))
        self.assertFalse(keys.states_born_in(rec, ""))


class InTheLinkage(unittest.TestCase):

    def _rec(self, rid, place, alt=""):
        return {"record_id": rid, "source": "t", "name": "Stanko Nick", "surname": "",
                "father_name": "", "birth_year": "1935", "birth_place": place,
                "death_place": "", "death_year": "", "fate": "", "alt_text": alt,
                "extra": {}}

    def test_the_pair_forms_through_a_variant_and_is_flagged(self):
        left = self._rec("a/1", "Visoko", "ABH-ASUBNOR-VS*ROĐ.U ZAGREBU")
        right = self._rec("b/1", "Zagreb")
        links = link_records([left], [right], link_all.PRINCIPAL_CONFIG).links
        self.assertEqual(len(links), 1)
        self.assertIn("birth_place", links[0].via_alternative)

    def test_not_without_variant_readings(self):
        cfg = link_all.PRINCIPAL_CONFIG.but(allow_alternative_birth_place=False)
        left = self._rec("a/1", "Visoko", "ABH-ASUBNOR-VS*ROĐ.U ZAGREBU")
        right = self._rec("b/1", "Zagreb")
        self.assertEqual(link_records([left], [right], cfg).links, [])


if __name__ == "__main__":
    unittest.main()
