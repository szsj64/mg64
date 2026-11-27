# -*- coding: utf-8 -*-
"""The audit's other direction: what the printed line held and the record does not.

Every other figure :mod:`analysis.validate_parse` reports is a precision
figure -- of the values the parser took, how many are on the page -- and a
parser that read one word of every line, correctly, would score a hundred per
cent on all of them.  The coverage measure is the answer to "ninety-five per
cent of what", and because it is an upper bound rather than a measurement the
exact shape of the bound is what has to be pinned down: which words of a line
count, and what it takes for a record to account for one.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import unittest
from collections import Counter

from analysis import validate_parse as vp


class WhichWordsOfALineCount(unittest.TestCase):
    """:func:`analysis.validate_parse.line_words`."""

    def test_a_line_is_folded_before_it_is_split(self):
        self.assertEqual(vp.line_words("Babarovi\u0107 Slavko"),
                         ["babarovic", "slavko"])

    def test_numbers_are_words_because_a_line_states_them(self):
        """The years, ages and registration numbers a roster prints are as
        much of its information as its names, and a measure that dropped them
        would be silent about the fields most often left unread."""
        self.assertEqual(vp.line_words("ro\u0111en 1888, uhi\u0107en 1942."),
                         ["roden", "1888", "uhicen", "1942"])

    def test_single_characters_are_not_counted_at_all(self):
        """Neither as found nor as missing.

        The compositors of these volumes letter-spaced a name for emphasis and
        the OCR keeps the spacing, so the surname of ``miletic/knjiga1/
        main-221/L16.0`` reached this module as separate characters (the
        fixture below is constructed in the same shape).  Counting them as
        words would charge the parser with a miss for every letter of a
        surname it read correctly; there is no way to tell a spaced letter
        from a list bullet or a stray mark by looking at the character.
        """
        self.assertEqual(vp.line_words("1) F a b i j a n i \u0107 Antun"),
                         ["antun"])


class WhatItTakesToAccountForAWord(unittest.TestCase):
    """:func:`analysis.validate_parse.accounted`."""

    def test_the_line_prints_a_case_the_record_does_not(self):
        """The three-character allowance, in the direction this measure needs
        it: the roster prints ``u Prhovu`` and the record states ``Prhovo``."""
        self.assertTrue(vp.accounted("prhovu", ["prhovo"]))

    def test_an_unrelated_word_is_not_accounted_for(self):
        self.assertFalse(vp.accounted("agronom", ["antun", "fabijanic"]))

    def test_a_short_word_gets_no_allowance(self):
        """The stem never falls below three characters, so the prepositions
        and abbreviations that make up much of the residue -- ``iz``, ``ul``,
        ``kom`` -- have to appear as themselves."""
        self.assertFalse(vp.accounted("iz", ["ivan"]))
        self.assertFalse(vp.accounted("kom", ["koza"]))

    def test_a_year_must_match_exactly(self):
        """A number is not inflected.  Allowing the stem would let a record
        that states 1940 account for a line that prints 1942, which is a
        misreading and is the thing this measure is for."""
        self.assertFalse(vp.accounted("1942", ["1940"]))
        self.assertTrue(vp.accounted("1942", ["1942"]))

    def test_a_word_is_sought_anywhere_in_a_value(self):
        """Values are compared whole, so a place stated as two words accounts
        for either of them."""
        self.assertTrue(vp.accounted("brusnica", ["vel. brusnica"]))


class WhichValuesMayAccountForAWord(unittest.TestCase):
    """:func:`analysis.validate_parse.stated_values`, and the reason the two
    pools are kept apart: a word only the second accounts for was read after
    all, and the study's canonical schema merely has no column for it."""

    def _record(self):
        return {"surname": "Fabijani\u0107", "name": "Antun",
                "death_place": "Stara Gradi\u0161ka",
                "extra": {"occupation": "agronom", "age": "31",
                          "document_title": "Popis uhi\u0107enika iz Priedora",
                          "row_raw": "1) Fabijani\u0107 Antun, agronom"}}

    def test_the_audited_pool_is_the_canonical_fields_alone(self):
        audited, _ = vp.stated_values(self._record(), "miletic")
        self.assertIn("fabijanic", audited)
        self.assertIn("stara gradiska", audited)
        self.assertNotIn("agronom", audited)

    def test_the_second_pool_adds_what_was_read_from_the_same_line(self):
        _, kept = vp.stated_values(self._record(), "miletic")
        self.assertIn("agronom", kept)
        self.assertTrue(vp.accounted("agronom", kept))

    def test_the_document_heading_may_not_account_for_a_line(self):
        """``document_title`` travels on every record of a document and was
        read from its heading, not from the row.  Letting it into the pool
        would credit the parser with reading a word it never looked at -- and
        here it would silently account for ``Priedora``, which the parser did
        in fact leave on the page."""
        _, kept = vp.stated_values(self._record(), "miletic")
        self.assertFalse(vp.accounted("priedora", kept))

    def test_the_row_text_itself_is_never_in_the_pool(self):
        """It is the thing being covered.  If it were also doing the covering
        every line would come out at a hundred percent."""
        _, kept = vp.stated_values(self._record(), "miletic")
        self.assertNotIn("miletic", vp.LINE_TEXT["miletic"])
        self.assertFalse(any("row_raw" in value for value in kept))


class TheLexiconsAreNotMeasured(unittest.TestCase):
    """A statement about their text, not about their parse.

    What they carry is the whole biographical article, of which two dates and
    two places are all this study takes.  Coverage of it would measure the
    genre of the source.
    """

    def test_only_the_sources_that_carry_one_printed_line(self):
        self.assertEqual(sorted(vp.LINE_TEXT), ["miletic", "romano", "znaci"])
        for source in ("hbl", "zbl"):
            self.assertIn(source, vp.PAGE_TEXT)
            self.assertNotIn(source, vp.LINE_TEXT)

    def test_every_measured_source_carries_page_text_to_measure(self):
        """The second measure is a subset of the first by construction: a
        source whose printed line is not carried has no line to account for.
        """
        for source in vp.LINE_TEXT:
            self.assertIn(source, vp.PAGE_TEXT)


class CountingOneLine(unittest.TestCase):
    """:func:`analysis.validate_parse._cover_line`, which does the tallying."""

    def _run(self, rec, printed):
        coverage = {"lines": 0, "words": 0, "in_audited_field": 0,
                    "in_some_value": 0}
        uncovered: Counter = Counter()
        least: list = []
        vp._cover_line(rec, "miletic", printed, "r/1", coverage, uncovered,
                       least)
        return coverage, uncovered, least

    def test_a_word_read_into_a_field_beyond_the_schema_is_separated(self):
        rec = {"surname": "Fabijani\u0107", "name": "Antun",
               "extra": {"occupation": "agronom"}}
        coverage, uncovered, _ = self._run(rec, "Fabijani\u0107 Antun agronom")
        self.assertEqual(coverage["words"], 3)
        self.assertEqual(coverage["in_audited_field"], 2)
        self.assertEqual(coverage["in_some_value"], 3)
        self.assertEqual(uncovered, {})

    def test_what_nothing_accounts_for_is_named_not_merely_counted(self):
        """The leftover words are what make the figure readable: a reader can
        see that most of the residue is furniture and that a place name in it
        is not."""
        rec = {"surname": "Mehmedi\u0107", "name": "Muharem", "extra": {}}
        coverage, uncovered, _ = self._run(
            rec, "Mehmedi\u0107 Muharem, ro\u0111en 1888, iz Priedora")
        self.assertEqual(coverage["in_some_value"], 2)
        self.assertEqual(sorted(uncovered), ["1888", "iz", "priedora", "roden"])

    def test_a_short_line_is_never_held_up_as_an_example(self):
        """A three-word line at two thirds is one leftover word and says
        nothing, so the examples are drawn only from lines long enough for a
        share to mean something."""
        rec = {"surname": "Pavlek", "extra": {}}
        _, _, least = self._run(rec, "Pavlek Moric zagreb")
        self.assertEqual(least, [])

    def test_a_long_line_is_recorded_with_its_share(self):
        rec = {"surname": "Pavlek", "extra": {}}
        _, _, least = self._run(
            rec, "Pavlek Moric iz Zagreba, ro\u0111en 1904")
        self.assertEqual(len(least), 1)
        share, record_id, line = least[0]
        self.assertEqual(record_id, "r/1")
        self.assertAlmostEqual(share, 1 / 6)
        self.assertIn("Moric", line)

    def test_an_empty_line_is_not_a_line(self):
        rec = {"surname": "Pavlek", "extra": {}}
        coverage, _, _ = self._run(rec, "  ,  ")
        self.assertEqual(coverage["lines"], 0)


if __name__ == "__main__":
    unittest.main()
