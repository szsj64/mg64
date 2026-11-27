# -*- coding: utf-8 -*-
"""The probabilistic cross-check's parameters, and the guard that reads them.

The Fellegi--Sunter model in :mod:`linkkit.fellegisunter` creates and withdraws
no published pair; it is a second opinion on a linkage decided by a rule.  That
makes its own diagnostics easy to leave untested, and one of them is easy to get
wrong for exactly that reason.

:func:`linkkit.fellegisunter.label_switched_fields` is the guard that says when
expectation-maximization has come back with its two latent classes exchanged,
so that "match" is fitted to the non-matches and every weight for the affected
field has the wrong sign.  It reads the estimation table
:func:`linkkit.fellegisunter.format_estimation` prints.  Those two functions
disagreed about what the number after the slash meant: the printer writes the
highest level *index* there, the reader took it for the *count* of levels and
subtracted one, and so examined the disagreement row.  Since a correctly
labeled field has m below u on that row by definition, the guard reported
every ordinary field as switched -- it fired on all fifteen of the study's
linkages, including one whose printed table shows the father's name at m=0.874
against u=0.016 at agreement.

The tests below therefore pin the round trip rather than the reader alone: the
lines fed to the guard are the ones the printer produces, so the two cannot
drift apart again without a failure here.  The first case is built from the
principal linkage's real published parameters.
"""

from __future__ import annotations

import unittest

from linkkit import fellegisunter


#: The principal linkage's estimated parameters, copied from the estimation
#: table printed in ``fs_crossref_report.txt``.  ``name`` is included with its
#: degenerate m = u = 1.0 at agreement because that is what blocking on the
#: folded name produces, and because a field sitting exactly on the boundary is
#: the one most likely to be classified wrongly by a test written with the
#: wrong inequality.
PRINCIPAL = {
    "father": {0: (0.125935, 0.984397), 1: (0.874065, 0.015603)},
    "name":   {0: (0.000000, 0.000000), 1: (1.000000, 1.000000)},
    "place":  {0: (0.260989, 0.880058), 1: (0.739011, 0.119942)},
    "year":   {0: (0.216088, 0.981746), 1: (0.783912, 0.018254)},
}


def render(parameters):
    """The estimation lines the printer would write for ``parameters``.

    Goes through :func:`format_estimation` on purpose.  Hand-writing the lines
    in the test would let the printer's format change without any test noticing
    that the reader no longer understands it, which is the precise failure
    being guarded against.
    """
    m_probs = {(field, level): m
               for field, levels in parameters.items()
               for level, (m, _u) in levels.items()}
    u_probs = {(field, level): u
               for field, levels in parameters.items()
               for level, (_m, u) in levels.items()}
    field_levels = {field: len(levels) for field, levels in parameters.items()}
    return fellegisunter.format_estimation(m_probs, u_probs, field_levels)


class TheLevelNumberingIsAgreedBetweenPrinterAndReader(unittest.TestCase):
    """What the two numbers around the slash mean."""

    def test_a_two_level_field_prints_indices_zero_and_one_out_of_one(self):
        """The fact both functions have to share.

        ``0/1`` and ``1/1``: the denominator is the largest index, so it
        repeats on both lines and never equals the number of rows.
        """
        lines = render({"year": PRINCIPAL["year"]})
        self.assertEqual(
            ["year level 0/1: m=0.216088, u=0.981746, weight=-2.1837",
             "year level 1/1: m=0.783912, u=0.018254, weight=+5.4244"],
            lines)

    def test_the_reader_takes_the_last_line_of_a_field_as_agreement(self):
        """Stated as a property rather than by index arithmetic.

        Agreement is the highest level, the printer emits levels in ascending
        order, so the row the guard must judge on is the last one it sees for
        that field.  Making the last row the switched one must be what changes
        the verdict, and making the first row switched must not.
        """
        switched_at_the_top = {"year": {0: (0.2, 0.9), 1: (0.1, 0.8)}}
        switched_at_the_bottom = {"year": {0: (0.9, 0.2), 1: (0.8, 0.1)}}
        self.assertEqual(
            ["year"], fellegisunter.label_switched_fields(
                render(switched_at_the_top)))
        self.assertEqual(
            [], fellegisunter.label_switched_fields(
                render(switched_at_the_bottom)))


class TheGuardOnTheStudysOwnParameters(unittest.TestCase):
    """The case that was being reported wrongly."""

    def test_the_principal_linkage_has_no_switched_field(self):
        """The regression test, in the form the bug took.

        Every one of the three corroborating fields is fitted the right way
        round -- m far above u at agreement -- and a guard reading the wrong row
        names all three.  If it names any of them, it is reading the wrong row.
        """
        self.assertEqual([], fellegisunter.label_switched_fields(
            render(PRINCIPAL)))

    def test_a_degenerate_field_is_not_reported_as_switched(self):
        """m equal to u is not m below u.

        The blocking key sits here: the names agree within a block by
        construction, so ``name`` comes out at 1.0 against 1.0.  It carries no
        evidence and its weight is zero, but it is not evidence with the sign
        reversed, and a guard using a non-strict comparison would name it in
        every linkage for ever.
        """
        self.assertEqual([], fellegisunter.label_switched_fields(
            render({"name": PRINCIPAL["name"]})))

    def test_a_genuinely_switched_field_is_still_caught(self):
        """The guard has to keep working after being made less eager.

        One field of the principal set is inverted and nothing else touched.
        Only that field may be named: a fix that silenced the false positives
        by silencing the function would pass every test above and fail this.
        """
        inverted = dict(PRINCIPAL)
        inverted["place"] = {0: (0.739011, 0.119942), 1: (0.260989, 0.880058)}
        self.assertEqual(["place"], fellegisunter.label_switched_fields(
            render(inverted)))

    def test_several_switched_fields_come_back_sorted_by_name(self):
        """The report prints this list, so its order has to be stable.

        Dictionary iteration order would otherwise follow whatever order the
        estimator happened to fill its parameters in, and two runs of the same
        data could print the same finding two ways.
        """
        inverted = {field: {0: levels[1], 1: levels[0]}
                    for field, levels in PRINCIPAL.items()}
        self.assertEqual(["father", "place", "year"],
                         fellegisunter.label_switched_fields(render(inverted)))


class TheScoreUsesTheSameLevelKeys(unittest.TestCase):
    """That the parameters a run loads are the ones a run scores with."""

    def test_a_fully_agreeing_pair_scores_the_sum_of_the_agreement_weights(self):
        """Ties the printed weights to the number a pair actually gets.

        The three corroborating agreement weights in the printed table are
        +5.8078, +2.6233 and +5.4244, and the name's is zero. A pair agreeing
        on all four must score their sum, which is what puts it above the 8.0
        endorsement threshold; if the scorer indexed levels differently from
        the printer it would silently score the disagreement row instead.
        """
        m_probs = {(field, level): m
                   for field, levels in PRINCIPAL.items()
                   for level, (m, _u) in levels.items()}
        u_probs = {(field, level): u
                   for field, levels in PRINCIPAL.items()
                   for level, (_m, u) in levels.items()}
        vector = [(field, 1, 2) for field in sorted(PRINCIPAL)]
        self.assertAlmostEqual(
            5.8078 + 0.0 + 2.6233 + 5.4244,
            fellegisunter.score(vector, m_probs, u_probs), places=3)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
