# -*- coding: utf-8 -*-
"""What the two result figures take out of the stats files.

The drawing is not tested here and is not worth testing: a scatter plot either
looks right or it does not, and no assertion catches a label sitting on top of
a marker.  What is worth pinning is the step before the drawing, where a
figure decides which rows exist, what order they come in and what number goes
on each one -- because that is where a figure can quietly say something the
analysis did not.

Three properties are held.  The first is that a disagreement rate is the
complement of the agreement rate the analysis published, and nothing else: a
figure that computed its own place comparison would be a second implementation
of the study's main result, and the two would drift.  The second is that a pair
with nothing to compare is left out rather than drawn at zero, because zero
disagreements out of zero comparisons is not agreement.  The third is that the
row order is total, since :mod:`figures.make_all` checks that every figure is
byte-identical across two runs and a tie broken by dictionary order would fail
that check only occasionally, which is the worst way for it to fail.

Fixtures are built here rather than loaded from a build, so the tests run on a
checkout with no data -- which is the state the repository is published in.
"""

from __future__ import annotations

import unittest

from figures import (contradictions, heaping_indices, sensitivity, survival,
                     tiers, verdicts)


def _pair(comparable=100, agree_pct=90.0, locality_pct=80.0,
          fate_comparable=100, fate_agree=100):
    return {
        "place_comparable": comparable,
        "place_agreement_pct": agree_pct,
        "place_agreement_on_the_locality_pct": locality_pct,
        "fate_comparable": fate_comparable,
        "fate_agree": fate_agree,
        "fate_differ": fate_comparable - fate_agree,
    }


class ContradictionRows(unittest.TestCase):
    """:func:`figures.contradictions.rows`."""

    def test_a_rate_is_the_complement_of_the_published_agreement(self):
        """The figure subtracts; it does not compare places itself."""
        (row,) = contradictions.rows(
            {"per_dataset_pair": {"a__b": _pair(agree_pct=93.79,
                                                locality_pct=90.99)}})
        self.assertAlmostEqual(row[2], 6.21, places=6)
        self.assertAlmostEqual(row[3], 9.01, places=6)

    def test_the_camp_system_rate_is_never_the_worse_of_the_two(self):
        """The wider reading can only convert a disagreement into an
        agreement, so its disagreement rate cannot exceed the strict one.  If
        this ever fails, the two readings have been swapped somewhere."""
        rows = contradictions.rows({"per_dataset_pair": {
            "a__b": _pair(agree_pct=93.79, locality_pct=90.99),
            "c__d": _pair(agree_pct=100.0, locality_pct=100.0),
        }})
        for row in rows:
            with self.subTest(pair=row[0]):
                self.assertLessEqual(row[2], row[3])

    def test_a_pair_with_nothing_to_compare_is_left_out(self):
        """Not drawn at zero.  Six of the twenty-five pairs name no place in
        common -- Pizzuti's records carry none -- and a row at zero would put
        them among the pairs that genuinely never conflict."""
        rows = contradictions.rows({"per_dataset_pair": {
            "a__b": _pair(comparable=0, agree_pct=0.0, locality_pct=0.0),
            "c__d": _pair(),
        }})
        self.assertEqual([r[0] for r in rows], ["c__d"])

    def test_fate_disagreements_are_the_two_published_counts_subtracted(self):
        (row,) = contradictions.rows({"per_dataset_pair": {
            "a__b": _pair(fate_comparable=2764, fate_agree=2684)}})
        self.assertEqual(row[4], 2764)
        self.assertEqual(row[5], 80)

    def test_the_order_is_total_so_the_figure_reproduces(self):
        """Two pairs with the same strict rate must come out in the same order
        every time, or ``make_all --check`` fails intermittently."""
        block = {name: _pair() for name in ("z__a", "a__z", "m__m")}
        first = contradictions.rows({"per_dataset_pair": block})
        second = contradictions.rows(
            {"per_dataset_pair": dict(reversed(list(block.items())))})
        self.assertEqual([r[0] for r in first], [r[0] for r in second])
        self.assertEqual([r[0] for r in first], ["a__z", "m__m", "z__a"])

    def test_the_worst_pair_is_drawn_first(self):
        rows = contradictions.rows({"per_dataset_pair": {
            "mild": _pair(agree_pct=99.0, locality_pct=98.0),
            "severe": _pair(agree_pct=40.0, locality_pct=20.0),
        }})
        self.assertEqual([r[0] for r in rows], ["severe", "mild"])

    def test_an_unknown_source_still_gets_a_row_label(self):
        """A source added later must show up as an unlabeled row rather than
        not show up."""
        self.assertEqual(contradictions.pair_label("jms__mg64"),
                         "Jasenovac list \u2013 1964 register")
        self.assertIn("newsource", contradictions.pair_label("newsource__jms"))


class HeapingIndexRows(unittest.TestCase):
    """:func:`figures.heaping_indices.rows` and :func:`~.areas`."""

    def test_a_source_with_no_index_is_named_rather_than_dropped(self):
        """Romano's roster carries no birth year at all.  The figure prints a
        line saying so, which it can only do if this function reports it."""
        drawn, omitted = heaping_indices.rows({"sources": {
            "jms": {"myers_index": 7.6, "whipple_index": 125.1,
                    "birth_years_in_window": 78493},
            "romano": {"myers_index": None, "whipple_index": None,
                       "birth_years_in_window": 0},
        }})
        self.assertEqual([r[0] for r in drawn], ["jms"])
        self.assertEqual(omitted, ["romano"])

    def test_a_missing_index_is_as_disqualifying_as_two(self):
        drawn, omitted = heaping_indices.rows({"sources": {
            "half": {"myers_index": 3.0, "whipple_index": None,
                     "birth_years_in_window": 500}}})
        self.assertEqual(drawn, [])
        self.assertEqual(omitted, ["half"])

    def test_area_and_not_radius_tracks_the_count(self):
        """Four times the birth years is four times the ink.  Interpolating on
        the count itself would make the 1964 register's marker eight times the
        area it should be beside Miletic's."""
        small, mid, large = heaping_indices.areas([100, 400, 1600])
        span = heaping_indices.MAX_AREA - heaping_indices.MIN_AREA
        self.assertAlmostEqual(small, heaping_indices.MIN_AREA)
        self.assertAlmostEqual(large, heaping_indices.MAX_AREA)
        self.assertAlmostEqual(mid, heaping_indices.MIN_AREA + span / 3.0)

    def test_equal_counts_do_not_divide_by_zero(self):
        self.assertEqual(heaping_indices.areas([7, 7, 7]),
                         [heaping_indices.MIN_AREA] * 3)

    def test_every_source_the_figure_can_draw_has_a_label_offset(self):
        """The offsets were set by looking at the drawn figure, so they are
        data and can fall out of step with the sources; a source without one
        is drawn with a default that may sit on top of its neighbor."""
        from figures import base
        for source in heaping_indices.LABEL_OFFSETS:
            with self.subTest(source=source):
                self.assertIn(source, base.SOURCE_SHORT)


def _variant(pairs, differ):
    # the figure's right panel draws the RATE; a stand-in rate,
    # distinct per variant, is enough to test that it is copied, not computed
    return {"pairs": pairs,
            "place_comparison": {"the_register_names_another_place": differ},
            "the_register_names_another_place_pct_of_those": differ / 100}


class SensitivityCurve(unittest.TestCase):
    """:func:`figures.sensitivity.curve` and :func:`~.ablations`."""

    STATS = {"variants": {
        "base": _variant(43379, 1800),
        "birth_year_tolerance_1": _variant(44238, 2231),
        "birth_year_tolerance_2": _variant(44760, 2493),
        "birth_year_tolerance_3": _variant(45097, 2675),
        "birth_year_tolerance_4": _variant(45338, 2817),
        "birth_year_tolerance_5": _variant(45529, 2923),
        "no_name_normalization": _variant(41329, 1714),
        "blanks_forgiven_on_the_list_side": _variant(45790, 2036),
        "no_empty_fields": _variant(35921, 1291),
        "no_alternative_readings": _variant(35411, 1420),
        "names_within_one_edit": _variant(47000, 2500),
    }}

    def test_the_curve_is_the_published_counts_in_tolerance_order(self):
        """The figure copies; it does not re-run a linkage."""
        points = sensitivity.curve(self.STATS)
        self.assertEqual([p[0] for p in points], [0, 1, 2, 3, 4, 5])
        self.assertEqual(points[0], (0, 43379, 18.0))
        self.assertEqual(points[5], (5, 45529, 29.23))

    def test_a_missing_variant_is_an_error_not_a_hole(self):
        """A tolerance curve with a silent gap reads as a smaller effect."""
        stats = {"variants": dict(self.STATS["variants"])}
        del stats["variants"]["birth_year_tolerance_3"]
        with self.assertRaises(KeyError):
            sensitivity.curve(stats)

    def test_the_ablations_come_out_in_declared_order(self):
        """The order is data, not dictionary order, so two runs agree."""
        rows = sensitivity.ablations(self.STATS)
        self.assertEqual([r[1] for r in rows],
                         [label for _, _, label in sensitivity.ABLATIONS])
        self.assertEqual(rows[1][2:], (45790, 20.36))
        self.assertEqual(rows[2][2:], (35921, 12.91))


class VerdictRows(unittest.TestCase):
    """:func:`figures.verdicts.rows`."""

    def test_the_inventory_order_is_kept_and_a_stranger_is_appended(self):
        stats = {"per_source": {
            "cendo": {"verdicts": {"agrees_camp": 1669}, "pairs_checked": 1669},
            "miletic": {"verdicts": {"agrees_camp": 2418}, "pairs_checked": 2418},
            "newsource": {"verdicts": {"agrees_camp": 1}, "pairs_checked": 1},
        }}
        out = verdicts.rows(stats)
        self.assertEqual([s for s, _v, _t in out],
                         ["miletic", "cendo", "newsource"])
        self.assertEqual(out[1][1], {"agrees_camp": 1669})
        self.assertEqual(out[1][2], 1669)          # the published total, printed


class TierBars(unittest.TestCase):
    """:func:`figures.tiers.tiers` and :func:`~.alternative`."""

    STATS = {
        "corroboration": {"fields_the_list_stated_and_the_linkage_agreed_on":
                          {"0": 47, "1": 731, "2": 6832, "3": 35769}},
        "linkage": {"pairs": 43379,
                    "pairs_resting_on_an_alternative_reading": 8448},
    }

    def test_best_tier_first_and_counts_as_published(self):
        self.assertEqual(tiers.tiers(self.STATS),
                         [("3", 35769), ("2", 6832), ("1", 731), ("0", 47)])

    def test_the_alternative_split_is_two_published_numbers(self):
        self.assertEqual(tiers.alternative(self.STATS), (8448, 43379))


class SurvivalRows(unittest.TestCase):
    """:func:`figures.survival.rows`."""

    def test_principal_lists_first_and_counts_copied(self):
        stats = {"survival_statements_by_dataset": {
            "cendo": {"records": 18126, "states_a_survival": 2482,
                      "states_a_death": 12341, "states_neither": 3303},
            "jms": {"records": 83837, "states_a_survival": 0,
                    "states_a_death": 82061, "states_neither": 1776},
        }}
        out = survival.rows(stats)
        self.assertEqual([s for s, _, _ in out], ["jms", "cendo"])
        self.assertEqual(out[1][1], 18126)
        self.assertEqual(out[1][2]["states_a_survival"], 2482)


class RegisteredWithTheDriver(unittest.TestCase):
    """Both figures have to be in :data:`figures.make_all.FIGURES`.

    A figure module nobody calls is a figure that is not redrawn when the
    numbers move, and the paper then prints an image from an older build than
    its own text.  There is no discovery by globbing, so this is the check.
    """

    def test_both_result_figures_are_registered(self):
        from figures import make_all
        self.assertIn("contradictions", make_all.FIGURES)
        self.assertIn("heaping_indices", make_all.FIGURES)
        self.assertIn("sensitivity", make_all.FIGURES)
        self.assertIn("verdicts", make_all.FIGURES)
        self.assertIn("tiers", make_all.FIGURES)
        self.assertIn("survival", make_all.FIGURES)

    def test_each_declares_the_analysis_it_reads(self):
        from figures import make_all
        self.assertEqual(make_all.FIGURES["contradictions"], ("triangulate",))
        self.assertEqual(make_all.FIGURES["heaping_indices"], ("age_heaping",))
        self.assertEqual(make_all.FIGURES["sensitivity"], ("sensitivity",))
        self.assertEqual(make_all.FIGURES["verdicts"], ("verifiability",))
        self.assertEqual(make_all.FIGURES["tiers"], ("aggregate",))
        self.assertEqual(make_all.FIGURES["survival"], ("triangulate",))


if __name__ == "__main__":
    unittest.main()
