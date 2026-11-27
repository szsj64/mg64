# -*- coding: utf-8 -*-
"""Two records that both say nothing about a birth year agree.

The birth year is the only corroborating field compared arithmetically rather
than by string equality, and until the change these tests pin, it was the only
one where mutual silence was *not* agreement: ``_field_verdict`` tests
``left == right`` first and two empty strings are equal, so father's name and
birth place agreed when both were blank, while ``_year_verdict`` had no such
test and two blanks were rejected.

The asymmetry was invisible in the published run -- the study's configuration
sets ``allow_empty_birth_year=True``, so a blank left-hand year was accepted
anyway -- and showed only where blank tolerance is switched off, which is the
``no_empty_fields`` sensitivity variant. It is pinned here because an
invisible difference is exactly the kind that comes back.

Two properties are tested together because one depends on the other. The
equality test in ``_year_verdict`` is safe only while
:func:`linkkit.records.birth_year_int` keeps its contract that *not stated* is
``0`` and no stated value is ever ``0``; if a four-digit sentinel could survive
that function, ``abs(0 - 0) <= tolerance`` would read two silences as a year
two records agree on.
"""

from __future__ import annotations

import unittest

from analysis.link_all import PRINCIPAL_CONFIG
from linkkit import keys, linkage, records


def _rec(year: str, father: str = "", place: str = "") -> dict:
    return {"birth_year": year, "father_name": father, "birth_place": place}


class BirthYearIsNotStatedOutsideItsRange(unittest.TestCase):
    """``birth_year_int``'s contract: 0 means not stated, nothing else is 0."""

    def test_a_plain_year_survives(self):
        self.assertEqual(records.birth_year_int(_rec("1901")), 1901)

    def test_the_earliest_and_latest_the_corpus_holds_survive(self):
        # hbl covers several centuries of Croatian biography and states 1500;
        # zbl states 1984. Neither may be read as a sentinel.
        self.assertEqual(records.birth_year_int(_rec("1500")), 1500)
        self.assertEqual(records.birth_year_int(_rec("1984")), 1984)

    def test_a_four_digit_sentinel_is_not_stated(self):
        self.assertEqual(records.birth_year_int(_rec("9999")), 0)
        self.assertEqual(records.birth_year_int(_rec("0000")), 0)
        self.assertEqual(records.birth_year_int(_rec("0500")), 0)

    def test_anything_that_is_not_four_digits_is_not_stated(self):
        for value in ("", "194", "19411", "n.d.", "?"):
            self.assertEqual(records.birth_year_int(_rec(value)), 0, value)

    def test_the_range_is_wide_enough_to_convert_nothing_real(self):
        low, high = records.YEAR_RANGE
        self.assertLess(low, 1500)
        self.assertGreater(high, 1984)


class TwoUnstatedYearsAgree(unittest.TestCase):
    """And do so whether or not a blank on the left is tolerated."""

    TOLERATED = PRINCIPAL_CONFIG
    STRICT = PRINCIPAL_CONFIG.but(allow_empty_birth_year=False)

    def _verdict(self, left, right, config):
        return linkage._year_verdict(_rec(left), _rec(right), config)[0]

    def test_both_blank_agree_under_either_setting(self):
        for config in (self.TOLERATED, self.STRICT):
            self.assertTrue(self._verdict("", "", config))

    def test_a_stated_year_against_a_blank_is_still_rejected(self):
        # The permissive reading is about mutual silence only. A record that
        # speaks against one that does not is the case allow_empty governs,
        # and it is governed the same way birth place governs it.
        self.assertFalse(self._verdict("1901", "", self.STRICT))
        self.assertFalse(self._verdict("", "1901", self.STRICT))

    def test_the_left_blank_is_still_forgiven_when_configured(self):
        self.assertTrue(self._verdict("", "1901", self.TOLERATED))

    def test_two_different_stated_years_still_disagree(self):
        self.assertFalse(self._verdict("1901", "1902", self.TOLERATED))

    def test_a_sentinel_cannot_agree_with_a_real_year(self):
        # 9999 is read as not stated, so this is blank against 1901, not a
        # year comparison; under the strict setting it must be rejected.
        self.assertFalse(self._verdict("9999", "1901", self.STRICT))


class SilenceEarnsNoCorroboration(unittest.TestCase):
    """The property that makes the permissive reading safe."""

    def test_an_unstated_year_is_not_a_stated_field(self):
        stated = keys.stated_fields(_rec(""), PRINCIPAL_CONFIG)
        self.assertNotIn("birth_year", stated)

    def test_a_pair_formed_on_two_silences_gets_no_credit_for_them(self):
        blank = _rec("", father="", place="")
        self.assertTrue(linkage._year_verdict(blank, blank, PRINCIPAL_CONFIG)[0])
        self.assertEqual(keys.stated_fields(blank, PRINCIPAL_CONFIG), ())


class TheYearNowBehavesLikeTheBirthPlace(unittest.TestCase):
    """The point of the change, stated as a comparison."""

    STRICT = PRINCIPAL_CONFIG.but(
        allow_empty_birth_year=False, allow_empty_birth_place=False)

    def _place(self, left, right):
        return linkage._field_verdict(
            {"birth_place": left}, {"birth_place": right}, self.STRICT,
            reader=lambda r: keys.birth_place_key(r),
            allow_empty=False, allow_alternative=False, fuzzy=False)[0]

    def _year(self, left, right):
        return linkage._year_verdict(_rec(left), _rec(right), self.STRICT)[0]

    def test_mutual_silence_is_agreement_for_both_fields(self):
        self.assertEqual(self._place("", ""), self._year("", ""))
        self.assertTrue(self._year("", ""))

    def test_speech_against_silence_is_rejected_by_both(self):
        self.assertEqual(self._place("Zagreb", ""), self._year("1901", ""))
        self.assertFalse(self._year("1901", ""))


if __name__ == "__main__":
    unittest.main()
