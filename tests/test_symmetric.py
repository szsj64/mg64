# -*- coding: utf-8 -*-
"""Symmetric blank tolerance, the corroboration it earns, and the site list.

Three rules, pinned here because each of
them moves published figures and each has a failure mode that would not raise:

1. **A blank is forgiven on EITHER record.**  Forgiving only the left-hand
   record's silence rejects a record that states a birth place for meeting one
   that says nothing, and makes the result depend on which source the
   pipeline puts on the left.

2. **A pair's corroboration is the fields BOTH records state**
   (:func:`linkkit.keys.compared_fields`).  Under a one-sided rule the left
   record's stated fields were exactly the compared ones; under a symmetric rule
   they are not, and tiering from one side would report corroboration for a
   field that met a blank and was never compared.

3. **The boundary of the Jasenovac sites is a data file** (``linkkit/camp_places.txt``),
   defaulting to the L64 site list.  It is a declared, replaceable choice.
"""

from __future__ import annotations

import os
import tempfile
import unittest

from analysis.link_all import PRINCIPAL_CONFIG
from linkkit import campplace, keys, linkage


def _rec(father="", year="", place=""):
    return {"father_name": father, "birth_year": year, "birth_place": place}


def _place(left, right, config):
    return linkage._field_verdict(
        _rec(place=left), _rec(place=right), config,
        reader=lambda r: keys.birth_place_key(r),
        allow_empty=config.allow_empty_birth_place,
        allow_alternative=False, fuzzy=False)[0]


def _year(left, right, config):
    return linkage._year_verdict(_rec(year=left), _rec(year=right), config)[0]


TOLERANT = PRINCIPAL_CONFIG
STRICT = PRINCIPAL_CONFIG.but(allow_empty_father_name=False,
                              allow_empty_birth_year=False,
                              allow_empty_birth_place=False)


class BlankToleranceIsSymmetric(unittest.TestCase):

    def test_a_right_hand_blank_is_now_forgiven(self):
        """The change.  Under the old rule this was the one rejection."""
        self.assertTrue(_place("Zagreb", "", TOLERANT))
        self.assertTrue(_year("1901", "", TOLERANT))

    def test_a_left_hand_blank_is_still_forgiven(self):
        self.assertTrue(_place("", "Zagreb", TOLERANT))
        self.assertTrue(_year("", "1901", TOLERANT))

    def test_orientation_no_longer_decides(self):
        """Swapping the two records never changes the verdict."""
        for a, b in (("Zagreb", ""), ("", "Zagreb"), ("Zagreb", "Split"),
                     ("", ""), ("Zagreb", "Zagreb")):
            self.assertEqual(_place(a, b, TOLERANT), _place(b, a, TOLERANT), (a, b))
        for a, b in (("1901", ""), ("", "1901"), ("1901", "1902"), ("", "")):
            self.assertEqual(_year(a, b, TOLERANT), _year(b, a, TOLERANT), (a, b))

    def test_a_real_disagreement_is_still_a_disagreement(self):
        self.assertFalse(_place("Zagreb", "Split", TOLERANT))
        self.assertFalse(_year("1901", "1902", TOLERANT))

    def test_switching_tolerance_off_forgives_neither_side(self):
        """What the no_empty_fields sensitivity variant means now."""
        self.assertFalse(_place("Zagreb", "", STRICT))
        self.assertFalse(_place("", "Zagreb", STRICT))
        self.assertFalse(_year("1901", "", STRICT))
        self.assertFalse(_year("", "1901", STRICT))


class CorroborationCountsWhatBothRecordsState(unittest.TestCase):

    def test_a_field_one_side_leaves_blank_earns_nothing(self):
        left = _rec("Ivan", "1901", "Sisak")
        right = _rec("Ivan", "", "Sisak")
        self.assertEqual(keys.compared_fields(left, right, TOLERANT),
                         ("father_name", "birth_place"))

    def test_it_is_symmetric(self):
        a, b = _rec("Ivan", "1901", ""), _rec("", "1901", "Sisak")
        self.assertEqual(keys.compared_fields(a, b, TOLERANT),
                         keys.compared_fields(b, a, TOLERANT))

    def test_a_record_level_count_is_still_available_and_different(self):
        """stated_fields answers "what does this record say" and is kept for
        the callers that ask exactly that; it must not be used to tier a pair."""
        left = _rec("Ivan", "1901", "Sisak")
        right = _rec("", "", "")
        self.assertEqual(len(keys.stated_fields(left, TOLERANT)), 3)
        self.assertEqual(keys.compared_fields(left, right, TOLERANT), ())

    def test_it_agrees_with_the_workbook(self):
        """export.pairbook has always shown both-sides corroboration as the
        intersection of each side's stated fields; the tiers must match it."""
        left, right = _rec("Ivan", "1901", ""), _rec("Ivan", "", "Sisak")
        both = tuple(f for f in keys.stated_fields(left, TOLERANT)
                     if f in keys.stated_fields(right, TOLERANT))
        self.assertEqual(both, keys.compared_fields(left, right, TOLERANT))


class TheSiteListIsADeclaredEditableChoice(unittest.TestCase):

    def test_the_file_exists_beside_the_module(self):
        self.assertTrue(os.path.isfile(campplace._PLACES_FILE))

    def test_the_default_is_the_l64_table_and_its_spellings(self):
        self.assertEqual(len(campplace._COMPLEX_FORMS), 31)  # 28, and three Lukić spellings
        for site in ("mlaka", "dubica", "jablanac", "draksenic", "uskoci",
                     "crkveni bok", "strug", "dubicke krecane", "prosara",
                     "kosutarica", "bacinske krecane", "krapje", "ustica",
                     "brocice", "novska,brocice"):
            self.assertIn(site, campplace._COMPLEX_FORMS)

    def test_bare_gradina_is_not_in_the_default(self):
        """The L64 table lists only the qualified form, which the Jasenovac
        rule already accepts."""
        self.assertNotIn("gradina", campplace._COMPLEX_FORMS)
        self.assertFalse(campplace.is_camp_place("Gradina"))
        self.assertTrue(campplace.is_camp_place("Gradina kod Jasenovca"))

    def test_natural_spelling_and_comments_are_accepted(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False,
                                         encoding="utf-8") as fh:
            fh.write("# a comment\n\nDubičke krečane   # with a trailing note\n"
                     "Kreč.dubica hr.\n  KOŠUTARICA  \n# gradina\n")
            path = fh.name
        try:
            forms = campplace._load_complex_forms(path)
        finally:
            os.unlink(path)
        self.assertEqual(forms, frozenset({"dubicke krecane", "krec.dubica hr",
                                           "kosutarica"}))

    def test_an_empty_list_is_the_two_camps_reading(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False,
                                         encoding="utf-8") as fh:
            fh.write("# nothing\n")
            path = fh.name
        try:
            self.assertEqual(campplace._load_complex_forms(path), frozenset())
        finally:
            os.unlink(path)

    def test_homonyms_are_still_excluded(self):
        for place in ("Suha Mlaka", "Bosanska Dubica", "Jablanica", "Bosanska Gradiška"):
            self.assertFalse(campplace.is_camp_place(place), place)


if __name__ == "__main__":
    unittest.main()


class LeftOnlyForgivenessForTheSensitivityRow(unittest.TestCase):
    """``empty_forgiven_on_left_only``: the one sensitivity row that forgives
    only the Jasenovac list's blanks."""

    def _verdict(self, left, right, **kw):
        from analysis.link_all import PRINCIPAL_CONFIG
        from linkkit import keys, linkage
        cfg = PRINCIPAL_CONFIG.but(**kw)
        return linkage._field_verdict(
            left, right, cfg, lambda r: keys.birth_place_key(r),
            True, False, False)[0]

    def test_a_blank_on_the_right_is_refused(self):
        self.assertFalse(self._verdict({"birth_place": "Zagreb"},
                                       {"birth_place": "Nepoznato"},
                                       empty_forgiven_on_left_only=True))

    def test_a_blank_on_the_left_is_still_forgiven(self):
        self.assertTrue(self._verdict({"birth_place": ""},
                                      {"birth_place": "Zagreb"},
                                      empty_forgiven_on_left_only=True))

    def test_the_published_rule_forgives_both(self):
        self.assertTrue(self._verdict({"birth_place": "Zagreb"},
                                      {"birth_place": "Nepoznato"}))

    def test_it_gets_its_own_label(self):
        from analysis.link_all import PRINCIPAL_CONFIG
        self.assertIn("leftblank",
                      PRINCIPAL_CONFIG.but(empty_forgiven_on_left_only=True).label())
        self.assertNotIn("leftblank", PRINCIPAL_CONFIG.label())
