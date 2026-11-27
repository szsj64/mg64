# -*- coding: utf-8 -*-
"""Statistics that say what an agreement rate is worth, and what a ratio is not.

Three quantities are pinned here.  All three were added because a raw figure
already published alongside them can be read exactly backward without one.

:func:`analysis.triangulate.expected_agreement` and
:func:`analysis.triangulate.cohens_kappa` answer "the two principal lists agree
about the fate of every person they both name" -- a rate of 100% that is worth
nothing, because both are lists of people who died and neither has any other
verdict to give.  The test that matters most below is therefore the degenerate
one: chance agreement must come out at 1.0 and the coefficient must come out
undefined, not zero and not one.

:func:`analysis.age_heaping.ratio_null_floor` answers the same kind of question
about the heaping ratio, which does not sit at 1.0 when nothing is heaped.  A
Herfindahl sum computed from a sample is biased upward; the smoothed sum it is
divided by is much less so; the quotient therefore exceeds 1 for a reason that
has nothing to do with terminal digits, and by an amount that grows as the
source shrinks.

A fourth thing pinned here is not a statistic but a relation between three of
them.  :mod:`analysis.triangulate` reports the place-of-death agreement rate
under three readings at once -- the folded string, the locality and the Jasenovac
sites -- and printing them as one block asserts that they nest.  The last
class below asserts it instead.
"""

from __future__ import annotations

import unittest
from collections import Counter

from analysis import age_heaping, triangulate
from linkkit import campplace


class ExpectedAgreement(unittest.TestCase):
    """What chance alone would have produced, from the two marginals."""

    def test_a_dataset_with_one_verdict_agrees_by_chance_always(self):
        """The case the whole statistic exists for.

        Both lists say "died" about everyone, so chance reproduces their
        agreement in full and the observed 100% is not evidence of anything.
        """
        both_say_died = (Counter({"died": 400}), Counter({"died": 400}))
        self.assertEqual(triangulate.expected_agreement(*both_say_died), 1.0)

    def test_two_balanced_verdicts_agree_by_chance_half_the_time(self):
        self.assertAlmostEqual(
            triangulate.expected_agreement(Counter({"d": 50, "s": 50}),
                                           Counter({"d": 50, "s": 50})),
            0.5)

    def test_disjoint_marginals_never_agree_by_chance(self):
        """No value is available to both, so the cross product is empty."""
        self.assertEqual(
            triangulate.expected_agreement(Counter({"d": 10}),
                                           Counter({"s": 10})),
            0.0)

    def test_the_marginals_are_not_required_to_match_in_size(self):
        """They are counts over the same people, so they always will in
        practice; the function must not silently depend on it."""
        self.assertAlmostEqual(
            triangulate.expected_agreement(Counter({"d": 3, "s": 1}),
                                           Counter({"d": 1, "s": 1})),
            0.75 * 0.5 + 0.25 * 0.5)

    def test_nothing_to_compare_gives_no_answer(self):
        self.assertIsNone(triangulate.expected_agreement(Counter(), Counter()))
        self.assertIsNone(
            triangulate.expected_agreement(Counter({"d": 1}), Counter()))


class Kappa(unittest.TestCase):
    """Agreement above chance, and the one case where there is no answer."""

    def test_complete_chance_agreement_leaves_the_coefficient_undefined(self):
        """``None``, never 0.0.

        Zero would say the sources agreed no more than chance, which is a
        finding.  ``None`` says the question could not be asked, which is the
        truth: with one verdict available, disagreement was impossible.
        """
        self.assertIsNone(triangulate.cohens_kappa(1.0, 1.0))

    def test_perfect_agreement_against_even_marginals_is_one(self):
        self.assertEqual(triangulate.cohens_kappa(1.0, 0.5), 1.0)

    def test_agreement_exactly_at_chance_is_zero(self):
        self.assertEqual(triangulate.cohens_kappa(0.5, 0.5), 0.0)

    def test_agreement_worse_than_chance_is_negative(self):
        self.assertEqual(triangulate.cohens_kappa(0.25, 0.5), -0.5)

    def test_a_skewed_marginal_drives_it_down_while_the_rate_stays_high(self):
        """The paradox the report is required to warn about.

        95% observed agreement is a high rate by any reading, but where chance
        alone would have produced 90% of it the excess is small.  Both numbers
        are printed beside each other precisely because neither is the answer.
        """
        self.assertEqual(triangulate.cohens_kappa(0.95, 0.90), 0.5)

    def test_a_missing_input_gives_no_answer(self):
        self.assertIsNone(triangulate.cohens_kappa(None, 0.5))
        self.assertIsNone(triangulate.cohens_kappa(0.9, None))


class HeapingRatioNullFloor(unittest.TestCase):
    """The heaping ratio does not start at 1.0, and the floor moves with n."""

    def test_the_floor_is_above_one_for_any_finite_sample(self):
        self.assertGreater(age_heaping.ratio_null_floor(0.014, 2814), 1.0)

    def test_it_falls_as_the_source_grows(self):
        """Which is why it is negligible for the register and not for the
        smallest compilations."""
        small = age_heaping.ratio_null_floor(0.0176, 1625)
        large = age_heaping.ratio_null_floor(0.0191, 643317)
        self.assertGreater(small, large)
        self.assertAlmostEqual(large, 1.0, places=3)

    def test_it_reproduces_the_published_figures(self):
        """The observed collision rates and sample sizes of the three smallest
        sources, against the floors the report prints for them.

        These are the sources whose published ratios -- 1.181, 1.036 and 1.014
        -- are close enough to their own floors that no claim about heaping is
        built on them anywhere in the package.
        """
        self.assertEqual(age_heaping.ratio_null_floor(0.017576, 1625), 1.0309)
        self.assertEqual(age_heaping.ratio_null_floor(0.014012, 2814), 1.0224)
        self.assertEqual(age_heaping.ratio_null_floor(0.012438, 7849), 1.0091)

    def test_no_sample_and_no_rate_give_no_floor(self):
        self.assertIsNone(age_heaping.ratio_null_floor(0.02, 0))
        self.assertIsNone(age_heaping.ratio_null_floor(None, 100))
        self.assertIsNone(age_heaping.ratio_null_floor(0.0, 100))


class TheThreeReadingsOfPlaceAgreementAreNested(unittest.TestCase):
    """Why :mod:`analysis.triangulate` can print three place figures at once.

    It compares the same set of places three ways -- as printed once folded,
    as localities, and as the Jasenovac sites -- and reports all three side by side.
    That is only honest if they nest: each reading must accept everything the
    stricter one below it accepts.  If they did not, the three numbers would
    not be three readings of one comparison but three different comparisons,
    and putting them in one block would mislead.

    The nesting is a property of the functions, not an accident of the corpus,
    so it is asserted here on constructed cases rather than measured.  It is
    also the reason the headline could only ever move upward when the
    Jasenovac-sites reading became the headline, which is a claim the paper makes.
    """

    #: Sets of places as a person's sources might state them.  Chosen to fall
    #: in each of the four possible bands: identical strings; the same locality
    #: written differently; different sites of the one complex; and a real
    #: geographic difference.
    CASES = (
        ("Jasenovac", "Jasenovac"),
        ("Jasenovac", "jasenovac"),
        ("Sutjeska", "na Sutjesci"),
        ("Sanski Most", "Umci, Sanski Most"),
        ("Jasenovac", "Stara Gradiska"),
        ("Mlaka", "Krapje"),
        ("Jasenovac", "Stara Gradiska", "Mlaka"),
        ("Jasenovac", "Auschwitz"),
        ("Jasenovac", "N.gradiska"),
        ("Sisak", "Sarajevo"),
    )

    def _readings(self, places):
        folded = len({campplace.fold_place(p) for p in places}) == 1
        locality = triangulate._all_compatible(places)
        camp = triangulate._all_agree_for_the_camp_system(places)
        return folded, locality, camp

    def test_folded_implies_locality_implies_camp_system(self):
        for places in self.CASES:
            with self.subTest(places=places):
                folded, locality, camp = self._readings(places)
                if folded:
                    self.assertTrue(locality)
                if locality:
                    self.assertTrue(camp)

    def test_each_band_is_actually_occupied(self):
        """Otherwise the test above would pass on a degenerate fixture set."""
        bands = {self._readings(places) for places in self.CASES}
        self.assertIn((True, True, True), bands)    # the same string
        self.assertIn((False, True, True), bands)   # the same locality
        self.assertIn((False, False, True), bands)  # the Jasenovac sites
        self.assertIn((False, False, False), bands)  # a real difference

    def test_the_complex_is_what_separates_the_two_wider_readings(self):
        """The rescued band, named: two sites of the one system.

        These are the people counted under
        ``both_name_the_camp_system_but_different_localities_within_it``.
        """
        for places in (("Jasenovac", "Stara Gradiska"),
                       ("Mlaka", "Krapje"),
                       ("Jasenovac", "Stara Gradiska", "Mlaka")):
            with self.subTest(places=places):
                self.assertFalse(triangulate._all_compatible(places))
                self.assertTrue(
                    triangulate._all_agree_for_the_camp_system(places))

    def test_a_group_is_judged_pairwise_so_one_outsider_breaks_it(self):
        """Three sources, two of them among the Jasenovac sites and one not.

        The person is a disagreement under every reading.  Both helpers take
        all pairs, so a single source naming a place outside the system cannot
        be outvoted by the two that name places inside it -- which is the
        neutral behavior: the analysis does not decide which source is right.
        """
        places = ("Jasenovac", "Stara Gradiska", "Auschwitz")
        self.assertFalse(triangulate._all_compatible(places))
        self.assertFalse(triangulate._all_agree_for_the_camp_system(places))


if __name__ == "__main__":
    unittest.main()
