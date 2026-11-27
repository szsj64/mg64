# -*- coding: utf-8 -*-
"""Reading the alternative-readings field, which is a compound and not a string.

:mod:`linkkit.keys` states its own contract in its module docstring: every
collapse here "is applied *symmetrically to both sides*.  That is the only
property that makes these collapses safe: they may lose information, but they
cannot favor one source over the other."  Two of the bugs recorded in this
module broke exactly that contract, and both did so in the direction that
*manufactures* corroboration, which is the direction a reader should worry
about.  Both are pinned below.
"""

from __future__ import annotations

import unittest

from analysis import link_all
from analysis.link_all import PRINCIPAL_CONFIG
from linkkit import config, keys


def _rec(alt: str) -> dict:
    return {"alt_text": alt}


#: The published configuration, and the one these tests use wherever a fold is
#: involved.  It matters which: a bare :class:`LinkConfig` has
#: ``prepare_names=False``, so ``father_fold`` is the identity on diacritics and
#: the ``Đemal``/``demal`` case below cannot arise under it.  Testing the
#: default would therefore have passed while saying nothing about any published
#: number.  (Writing this file is how that was noticed.)
CFG = PRINCIPAL_CONFIG


#: The entry the comment on :data:`keys._ALT_BOUNDARY` quotes verbatim:
#: "a source sigil, a name, a year, a fate and a page reference all sit in one
#: string, separated by punctuation".
#:
#: This is the field of record ``jms/000000``, copied exactly.  It was a
#: paraphrase until this test was written -- the third entry was quoted as
#: ``NH-BOŠ=471``, dropping the ``*1917`` reading -- and a worked example that
#: has been tidied is a worked example nobody can check against the source.
#: The bare form does occur (``jms/074177`` reads ``NH-BOŠ=463``); it is simply
#: not what this record says.
ENTRY = ("SZSJ64*\u0110EMAL,1917,UBIJEN; BI.64*\u0110EMAL,1917,UBIJEN=780; "
         "NH-BO\u0160*1917=471; SUB-SA=1")


class AltStatesNeedsAWholeField(unittest.TestCase):
    """The one-letter father's name that was matching a page number.

    "56,232 of the 1964 register's records carry a father's name that
    :func:`father_key` reduces to a single letter, and a one-letter value is a
    substring of almost any text.  ``g`` was matching ``b\u0161-grb=422``, a
    page reference, and the pair was recorded as corroborated on the father's
    name."

    The docstring on :data:`keys._ALT_BOUNDARY` splits that 56,232 into the
    4,417 genuine initials and the 51,815 records whose father's name is the
    unrecorded marker ``Nn``.  Only the fold makes the second group one letter
    long, so the fold is pinned here rather than left to be re-derived: if
    ``prepare_name`` ever stopped reducing a doubled letter, the sentence in
    the paper would quietly become false.
    """

    def test_the_unrecorded_marker_folds_to_one_letter(self):
        """Why 51,815 of the 56,232 are not abbreviations at all.

        ``Nn`` is the register's marker for a father it does not record.  Folded
        as a name it collapses to "n" -- the same key as a genuine initial N --
        so matched as a name it is a father called "n".  It is read as
        unknown BEFORE folding (:mod:`linkkit.unknown`), so the marker gives
        no key while the genuine initial still does.  The assertion below is
        that the two are distinguishable.
        """
        self.assertEqual(keys.father_key({"father_name": "Nn"}, CFG), "")
        self.assertEqual(keys.father_key({"father_name": "N"}, CFG), "n")

    def test_the_page_reference_that_was_being_read_as_a_fathers_name(self):
        rec = _rec("szsj64*ivan,1917,ubijen; b\u0161-grb=422")
        self.assertFalse(keys.alt_states(rec, "g"))

    def test_a_value_occupying_a_whole_field_is_stated(self):
        self.assertTrue(keys.alt_states(_rec("szsj64*g,1917,ubijen"), "g"))

    def test_a_value_inside_a_longer_word_is_not(self):
        self.assertFalse(keys.alt_states(_rec("szsj64*grgur"), "g"))
        self.assertFalse(keys.alt_states(_rec("szsj64*jakov"), "jako"))

    def test_punctuation_is_a_boundary_and_a_letter_is_not(self):
        self.assertTrue(keys.alt_states(_rec("a;ivan;b"), "ivan"))
        self.assertTrue(keys.alt_states(_rec("szsj64*ivan,1917"), "ivan"))
        self.assertFalse(keys.alt_states(_rec("szsj64*ivanovic"), "ivan"))

    def test_an_empty_value_states_nothing(self):
        """A record with no father's name must not corroborate on one."""
        self.assertFalse(keys.alt_states(_rec(ENTRY.lower()), ""))

    def test_an_empty_field_states_nothing(self):
        self.assertFalse(keys.alt_states(_rec(""), "ivan"))
        self.assertFalse(keys.alt_states({}, "ivan"))


class AltStatesFoldsBothSides(unittest.TestCase):
    """The asymmetry that made a preserved reading unusable.

    An alternative-readings test that compares a diacritic-folded father's
    name against unfolded text breaks it.  ``Đemal`` folds to ``demal``, the
    field says ``đemal``, and the reading the Jasenovac list preserved
    precisely so that it could be used is silently unusable.
    """

    def test_the_reading_that_was_silently_unusable(self):
        fold = keys.father_fold(CFG)
        self.assertTrue(keys.alt_states(_rec(ENTRY.lower()), "demal", fold))

    def test_without_the_fold_it_is_not_found(self):
        """Why passing ``fold`` "is not optional politeness"."""
        self.assertFalse(keys.alt_states(_rec(ENTRY.lower()), "demal"))

    def test_the_fold_is_the_one_the_key_itself_uses(self):
        """:func:`father_fold` exists so the two cannot drift apart."""
        fold = keys.father_fold(CFG)
        self.assertEqual(fold("\u0110emal"),
                         keys.father_key({"father_name": "\u0110emal"}, CFG))

    def test_the_symmetry_holds_under_a_configuration_that_folds_nothing(self):
        """The contract is symmetry, not folding: under ``prepare_names=False``
        neither side is folded, and the unfolded spelling is the one found."""
        plain = config.LinkConfig()
        self.assertFalse(plain.prepare_names)
        fold = keys.father_fold(plain)
        self.assertTrue(keys.alt_states(_rec(ENTRY.lower()), "\u0111emal", fold))
        self.assertFalse(keys.alt_states(_rec(ENTRY.lower()), "demal", fold))


class AltStatesYearIsLooser(unittest.TestCase):
    """A digit boundary, not a word boundary -- and why that is still a test.

    "A four-digit year is specific enough that a letter beside it does not make
    it a different year, and the field runs a year into the following word
    often enough to matter ... What the digit boundary still refuses is the
    reading that made the looser test worthless: ``1917`` inside the record
    count ``=19171``."
    """

    def test_a_year_run_into_the_following_word_is_still_stated(self):
        rec = _rec("szsj64*1943koprivna po\u017ee\u0161ka")
        self.assertTrue(keys.alt_states_year(rec, 1943))

    def test_a_year_inside_a_longer_number_is_not(self):
        self.assertFalse(keys.alt_states_year(_rec("nh-bo\u0161=19171"), 1917))
        self.assertFalse(keys.alt_states_year(_rec("=11917"), 1917))

    def test_the_year_the_entry_actually_states(self):
        self.assertTrue(keys.alt_states_year(_rec(ENTRY.lower()), 1917))
        self.assertFalse(keys.alt_states_year(_rec(ENTRY.lower()), 1918))

    def test_a_four_digit_page_reference_is_read_as_a_year(self):
        """The known limitation, asserted rather than hidden.

        ``=NNN`` is a page reference in this notation (see the worked entry in
        :mod:`sources.jms`), and the digit boundary does not distinguish one
        from a year.  The measurement is in the comment on
        :func:`keys.alt_states_year`: one record in 83,837 states its own birth
        year *only* as a page reference, and it forms no published pair.  The
        test exists so that the number is tested rather than trusted.
        """
        self.assertTrue(keys.alt_states_year(_rec("up-43=1926"), 1926))

    def test_it_is_not_repaired_by_refusing_an_equals_sign(self):
        """Why the obvious tightening was not applied: the source uses ``=``
        where ``*`` was meant.  ``IZ=JOZEF,1922`` is a genuine reading, so a
        rule refusing ``=`` would discard evidence to remove one artifact."""
        self.assertTrue(keys.alt_states_year(_rec("iz=jozef,1922=4-14/09"), 1922))

    def test_an_empty_field_states_no_year(self):
        self.assertFalse(keys.alt_states_year(_rec(""), 1917))


class StatedFields(unittest.TestCase):
    """"It is emptiness after folding that counts."" """

    def test_a_dash_is_not_a_stated_fathers_name(self):
        cfg = config.LinkConfig()
        self.assertNotIn("father_name",
                         keys.stated_fields({"father_name": "-"}, cfg))

    def test_the_fields_are_reported_in_the_documented_order(self):
        cfg = config.LinkConfig()
        rec = {"father_name": "Jakov", "birth_year": "1917",
               "birth_place": "Sisak"}
        self.assertEqual(keys.stated_fields(rec, cfg),
                         keys.CORROBORATING_FIELDS)

    def test_a_record_stating_nothing_states_nothing(self):
        self.assertEqual(keys.stated_fields({}, config.LinkConfig()), ())


class AltTextIsReturnedRaw(unittest.TestCase):
    """The distinction the docstring insists on, because a caller depends on it.

    :mod:`analysis.declared_provenance` "reads the source sigla out of it", so
    :func:`alt_text` must not fold or strip; a caller asking whether the field
    *states a value* "must go through :func:`alt_states`, which is not the same
    question".
    """

    def test_the_sigla_survive(self):
        self.assertIn("szsj64", keys.alt_text(_rec(ENTRY)))
        self.assertIn("nh-bo\u0161", keys.alt_text(_rec(ENTRY)))

    def test_it_only_lower_cases(self):
        self.assertEqual(keys.alt_text(_rec(ENTRY)), ENTRY.lower())


class TheBlockANamelessRecordFallsInto(unittest.TestCase):
    """Records with no letters in the name, and the one block they share.

    :func:`keys.blocking_key` folds such a record to an empty key, so all of
    them in a source land together.  The comparison count inside a block is the
    product of the two sides, which makes an unbounded block the way a blocking
    design degrades -- so the property is pinned here rather than left to be
    rediscovered.  That it costs nothing in this study is a fact about the
    data, published by :mod:`analysis.dq_audit` as the "no name" fault with its
    "in a link" column beside it, and not a fact about this function.
    """

    def test_a_nameless_record_folds_to_an_empty_key(self):
        self.assertEqual(("",), keys.blocking_key(
            {"surname": "", "given_name": ""}, CFG))

    def test_nameless_records_all_share_the_one_block(self):
        """The property that would matter if a principal list ever had these."""
        blank = {"surname": "", "given_name": ""}
        dashes = {"surname": "-", "given_name": "-"}
        self.assertEqual(keys.blocking_key(blank, CFG),
                         keys.blocking_key(dashes, CFG))

    def test_a_name_of_digits_is_not_in_that_block(self):
        """Why the audit's count and the size of the empty block differ.

        "No letters" is the audit's test; :func:`block_token` keeps digits, so
        a name of ``5370`` is nameless by that test and still blocks alone.
        The two counts differ by exactly this kind of record, and a reader
        reconciling them needs the difference to be a stated property.
        """
        key = keys.blocking_key({"surname": "5370", "given_name": ""}, CFG)
        self.assertNotEqual(("",), key)
        self.assertIn("5370", key[0])


class TheOrientationGuard(unittest.TestCase):
    """That the sparser source really is required to be on the left.

    ``allow_empty_*`` forgives a blank on the left record only, so orientation
    decides which pairs exist.  It was enforced by nothing but the order of the
    arguments in :func:`analysis.link_all.linkages` until this guard was added,
    and a silent reversal has already happened once in this package's history.
    """

    def test_the_configured_linkages_all_put_a_smaller_source_on_the_left(self):
        """Cheap, and it is the whole rule as the run enforces it."""
        for name, left_n, right_n in (("jms__mg64", 83837, 657101),
                                      ("auschwitz__jms", 65280, 83837),
                                      ("zbl__mg64", 3586, 657101),
                                      ("jms__znaci", 83837, 139861),
                                      ("znaci__mg64", 139861, 657101)):
            with self.subTest(linkage=name):
                self.assertIsNone(link_all._check_orientation(
                    name, left_n, right_n))

    def test_a_reversed_linkage_stops_the_run(self):
        """It must fail loudly.  A reversal that merely produced fewer pairs
        would be indistinguishable from a source having got smaller."""
        with self.assertRaises(SystemExit) as caught:
            link_all._check_orientation("mg64__jms", 657101, 83837)
        self.assertIn("sparser source goes on the left", str(caught.exception))

    def test_equal_sized_sources_are_allowed(self):
        """The guard tests for the wrong order, not for a strict inequality:
        two sources of the same size do not identify a wrong orientation."""
        self.assertIsNone(link_all._check_orientation("a__b", 100, 100))

    def test_every_configured_linkage_is_named_left_then_right(self):
        """The guard reads its counts from the pair the name is built from, so
        the two must not be able to drift apart."""
        for link in link_all.linkages():
            with self.subTest(linkage=link.name):
                self.assertEqual(f"{link.left}__{link.right}", link.name)


if __name__ == "__main__":
    unittest.main()
