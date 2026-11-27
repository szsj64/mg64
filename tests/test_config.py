# -*- coding: utf-8 -*-
"""The configuration label, which names every result file and every reported run.

:meth:`linkkit.config.LinkConfig.label` is not cosmetic.  It goes into file
names and into the manuscript, so it is how a reader identifies which rule
produced which number, and a label that describes a setting the run did not use
is a false statement about the method in the one place a reader checks it.

That is what these tests exist to prevent, and one such statement was found.
``fs_levels`` reaches the comparison vector only through the fuzzy branch of
:func:`linkkit.fellegisunter.compute_comparison_vector`; with ``fuzzy_method`` unset
every field is scored agree/disagree.  No analysis in this study sets a fuzzy
method, so the setting is inert throughout -- yet the label appended ``L3``
unconditionally, announcing three agreement levels for a run that used two.
"""

from __future__ import annotations

import unittest

from analysis.link_all import PRINCIPAL_CONFIG


class FellegiSunterLabel(unittest.TestCase):
    """The levels tag appears exactly when the levels can take effect."""

    def test_a_binary_run_does_not_advertise_three_levels(self):
        """The bug.  Every Fellegi--Sunter run this package can perform is
        binary, so this is the label every one of them would have carried."""
        label = PRINCIPAL_CONFIG.but(fs_mode=True).label()
        self.assertNotIn("L3", label)
        self.assertIn("u8l2", label)

    def test_a_fuzzy_run_does_advertise_them(self):
        """Because there the setting decides how a partial score is cut into
        bands, and two runs differing only in it are different rules."""
        self.assertIn(
            "L3", PRINCIPAL_CONFIG.but(fs_mode=True, fuzzy_method="jwd").label())

    def test_the_level_count_is_the_one_reported(self):
        self.assertIn(
            "L5",
            PRINCIPAL_CONFIG.but(fs_mode=True, fuzzy_method="jwd",
                                 fs_levels=5).label())

    def test_the_published_label_is_untouched(self):
        """The principal linkage does not run in Fellegi--Sunter mode at all,
        so none of the above may move the label the paper quotes.

        The ``_all`` tag is not one of them.  It is ``match_all``, adopted for
        the principal linkage, and it belongs in the label for the
        reason :meth:`LinkConfig.label` gives: every setting that changes *which
        pairs come out* must appear there, or two different runs are reported
        under one name.  This assertion moved with the configuration; what it
        still guards is that no Fellegi--Sunter setting has joined it.
        """
        # "_ini" is allow_initial_father_name, tagged for
        # the same reason as "_all".
        self.assertEqual(PRINCIPAL_CONFIG.label(), "exact_M0_alt_all_ini")
        self.assertNotIn("u8l2", PRINCIPAL_CONFIG.label())
        self.assertNotIn("L", PRINCIPAL_CONFIG.label().replace("_all", "").replace("_ini", ""))

    def test_the_thresholds_still_distinguish_two_runs(self):
        """The tag they share must not have swallowed them."""
        self.assertNotEqual(
            PRINCIPAL_CONFIG.but(fs_mode=True, fs_upper=9.0).label(),
            PRINCIPAL_CONFIG.but(fs_mode=True, fs_upper=8.0).label())


if __name__ == "__main__":
    unittest.main()
