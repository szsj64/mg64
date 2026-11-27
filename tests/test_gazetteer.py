# -*- coding: utf-8 -*-
"""The reviewed gazetteer behind the comparison of places."""

import unittest

from linkkit import campplace


class TheGazetteer(unittest.TestCase):

    def test_a_place_inside_another_does_not_disagree(self):
        for inner, outer in (("Maksimir", "Zagreb"), ("Dotrščina", "Zagreb"),
                             ("logor Rižarna", "Trst"), ("Auschwitz", "Poljska")):
            with self.subTest(inner=inner):
                self.assertTrue(campplace.places_compatible(inner, outer))
                self.assertTrue(campplace.places_compatible(outer, inner))

    def test_containment_is_transitive(self):
        # Dotrščina lies in Maksimir, which lies in Zagreb
        self.assertTrue(campplace._gazetteer_agrees("Dotrščina", "Zagreb"))

    def test_spellings_are_one_place(self):
        for a, b in (("Dolža", "Dolže"), ("Frkošić", "Farkašić"), ("D.sjeničak", "Donji Sjeničak")):
            with self.subTest(a=a):
                self.assertTrue(campplace.places_compatible(a, b))

    def test_what_was_not_merged_still_differs(self):
        for a, b in (("Patrija", "Kozara"), ("Zagreb", "Sisak"), ("Pecka", "Perna"),
                     ("Danica", "Jadovno"), ("Njemačka", "Auschwitz")):
            with self.subTest(a=a):
                self.assertFalse(campplace.places_compatible(a, b))

    def test_siblings_inside_one_city_are_not_merged(self):
        # both lie in Zagreb, but neither lies inside the other
        self.assertFalse(campplace._gazetteer_agrees("Maksimir", "Rakov Potok"))


if __name__ == "__main__":
    unittest.main()
