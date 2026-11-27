# -*- coding: utf-8 -*-
"""What a list's own title promises, and when that is not a promise.

Miletić titles most of his rosters with their own count -- "Spisak od 3.205
logoraša ...".  That gives the parser a check nothing else does: an independent
statement, made by the editor, of how many rows the pages below should hold.
:func:`linkkit.listparse.expected_count` reads it, and the difference between
it and the rows recovered was for a time the only recall evidence the project
had.  The volume III name register has since been brought to bear as well --
:func:`analysis.validate_parse.register_recall` -- which does not make this
check redundant but does make it checkable: two independent measurements of the
same quantity that now have to agree.

A check is only worth having if a shortfall it reports is a shortfall.  Two
kinds of title state a number that is true and is not the number of rows, and
neither may be counted as a parse failure:

``prilog-011``
    "Spisak od **oko** 1.016 Jevreja i Roma sa područja Vinkovaca".  The
    document prints twenty-one rows, one per *family*, with a "Broj članova"
    column in which two entries stand for 254 and 700 people.  The edition is
    estimating a population and says so.  Measured against a row count it
    supplied 1,003 of the corpus's entire 1,914-name shortfall -- more than
    half of the evidence, from a document that could never have printed 1,016
    rows.

``prilog-005``
    "Spisak od 50 porodica (127 lica) sela Čenkova".  Fifty families is right;
    127 is the number of names printed, in two columns.

The cases here are those two, the titles they must not be confused with, and
the guards that were already in place.
"""

from __future__ import annotations

import unittest

from linkkit.listparse import expected_count


class TheOrdinaryCaseIsUnchanged(unittest.TestCase):
    """Every form of count the three volumes actually print."""

    CASES = [
        ("Spisak od 1189 logora\u0161a koncentracionog logora Jasenovac", 1189),
        ("SPISAK OD 3.205 logora\u0161a koncentracionog logora Jasenovac", 3205),
        ("Spisak 29 Srba iz sela oko Slavonskog Broda koje predla\u017eu "
         "za logor", 29),
        ("Popis 553 logora\u0161a", 553),
        # knjiga1 main-188, the one document that inflects the list word.  It
        # is two lists printed together, hence the plural.
        ("Spiskovi 1.008 lica upu\u0107eni u koncentracioni logor Jasenovac",
         1008),
    ]

    def test_the_title_is_read(self):
        for title, expected in self.CASES:
            with self.subTest(title=title[:44]):
                self.assertEqual(expected_count(title), expected)


class AHedgedCountIsNotAPromise(unittest.TestCase):
    """The word has to stand in front of the number to mean "about"."""

    def test_prilog_011_is_withheld(self):
        self.assertIsNone(expected_count(
            "Spisak od oko 1.016 Jevreja i Roma sa podru\u010dja Vinkovaca "
            "koji su ubijeni u koncentracionom logoru Jasenovac"))

    def test_every_hedge_is_recognized(self):
        for hedge in ("oko", "pribli\u017eno", "najmanje", "preko",
                      "vi\u0161e od"):
            with self.subTest(hedge=hedge):
                self.assertIsNone(expected_count(f"Spisak od {hedge} 400 lica"))

    def test_oko_meaning_around_does_not_withhold(self):
        """knjiga3 main-105 is a list of 29, and the villages are *around*
        Slavonski Brod.  A rule that read the word anywhere in the title would
        throw this count away."""
        self.assertEqual(expected_count(
            "Spisak 29 Srba iz sela oko Slavonskog Broda koje predla\u017eu "
            "za logor"), 29)


class FamiliesAndPeopleAreDifferentUnits(unittest.TestCase):
    """The parenthesis wins, because the rows are people."""

    def test_prilog_005_gives_the_people(self):
        self.assertEqual(expected_count(
            "Spisak od 50 porodica (127 lica) sela \u010cenkova koji su "
            "nestali u koncentracionom logoru Jasenovac"), 127)

    def test_the_croatian_word_is_read_too(self):
        self.assertEqual(
            expected_count("Spisak od 50 obitelji (127 lica) sela X"), 127)

    def test_a_bare_family_count_is_left_alone(self):
        """Without the parenthesis there is nothing better to offer, and 50 is
        what the title says."""
        self.assertEqual(expected_count("Spisak od 50 porodica sela X"), 50)


class TheGuardsThatWereAlreadyThere(unittest.TestCase):
    """Restated as cases so that a change to the constants is felt."""

    def test_a_year_is_not_a_count(self):
        self.assertIsNone(expected_count("Spisak 1942 logora\u0161a"))

    def test_a_list_of_one_is_not_believed(self):
        self.assertIsNone(expected_count("Spisak 1 logora\u0161a"))

    def test_a_numeral_not_attached_to_a_list_word_is_ignored(self):
        """knjiga1 main-007 is a decision about fifty people, not a list of
        them, and it prints no rows to compare a count against."""
        self.assertIsNone(expected_count(
            "Odluka da se 20 Jevreja i 30 Srba uputi u koncentracioni "
            "logor Gospi\u0107"))

    def test_a_list_word_after_the_number_reaches_nothing(self):
        """knjiga3 main-009 ends "prema prilo\u017eenom spisku"; the 14 belongs to
        the sentence, not to a list."""
        self.assertIsNone(expected_count(
            "Obave\u0161tenje o upu\u0107ivanju 14 lica u koncentracioni logor "
            "Gospi\u0107 prema prilo\u017eenom spisku"))

    def test_a_serial_range_is_not_a_count(self):
        """knjiga3 main-124 numbers its rows 81 to 104 and prints 24 of them.
        The gap between the list word and the numeral is too wide to cross."""
        self.assertIsNone(expected_count(
            "Nepotpun spisak logora\u0161a (od rednog broja 81 do 104) "
            "koncentracionog logora Jasenovac"))

    def test_a_title_with_no_number_gives_nothing(self):
        self.assertIsNone(expected_count(
            "Spisak logora\u0161a koncentracionog logora Jasenovac"))


if __name__ == "__main__":
    unittest.main()
