# -*- coding: utf-8 -*-
"""Which of the two printed name tokens is the surname.

The surname is the field every linkage in this study blocks on, so a roster
read in the wrong order does not merely record a person oddly: it removes them
from the comparison entirely, silently and without any field looking wrong.
:func:`linkkit.listparse._fix_name_order` decides the question from the
patronymic ending, per row, and falls back to the document only where the row
itself says nothing.  Where the ending is silent on both fields -- which is the
normal case for Croatian, Hungarian and German surnames -- it can also read the
*case*, but only in a document that has been shown to mark its surnames that
way.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.  Where a comment
cites a volume and document number, it names where the *shape* of the rows
was seen; the names are invented.
"""

from __future__ import annotations

import unittest

from linkkit import listparse
from linkkit.schema import Person


def order(names, expect_document_reversed=None):
    """Run the fixer over ``(surname, given_name)`` pairs as first split."""
    recs = [Person(surname=s, given_name=g) for s, g in names]
    doc = listparse._fix_name_order(recs)
    if expect_document_reversed is not None:
        assert doc is expect_document_reversed, doc
    return [(p.surname, p.given_name) for p in recs]


#: Volume III's Prilog 13, which sets both orders on one page: thirteen entries
#: of one family given-name-first, then from item 39 surname-first.
PRILOG_13 = [("Lazar", "Vukmirovi\u0107"), ("Stana", "Vukmirovi\u0107"),
             ("Mila", "Vukmirovi\u0107"), ("\u0110uja", "Vukmirovi\u0107"),
             ("Sima", "Vukmirovi\u0107"), ("Joka", "Vukmirovi\u0107"),
             ("Banji\u0107", "Vera"), ("Kuli\u0161i\u0107", "Bo\u017eo"),
             ("Ranki\u0107", "Sredoja"), ("Tadi\u0107", "Ranko"),
             ("Li\u010danac", "Mitar"), ("Hor\u017eak", "Vinko"),
             ("Maruka", "Petar")]


class OnePageTwoOrders(unittest.TestCase):
    """The case a single verdict for the document cannot get right."""

    def test_both_halves_come_out_surname_first(self):
        out = order(PRILOG_13)
        self.assertEqual(out[:3], [("Vukmirovi\u0107", "Lazar"),
                                   ("Vukmirovi\u0107", "Stana"),
                                   ("Vukmirovi\u0107", "Mila")])
        self.assertEqual(out[6:10], [("Banji\u0107", "Vera"), ("Kuli\u0161i\u0107", "Bo\u017eo"),
                                     ("Ranki\u0107", "Sredoja"), ("Tadi\u0107", "Ranko")])

    def test_a_row_whose_own_ending_says_nothing_follows_the_document(self):
        """"Li\u010danac Mitar" and "Maruka Petar" carry the ending on neither
        side.  The document reads surname-first, and so do they."""
        out = order(PRILOG_13, expect_document_reversed=False)
        self.assertEqual(out[10], ("Li\u010danac", "Mitar"))
        self.assertEqual(out[12], ("Maruka", "Petar"))


class ListsPrintedGivenNameFirst(unittest.TestCase):
    """Volume II's Br. 277 and volume I's Br. 138, which the document-wide
    margin was too wide to catch: their surnames are swapped one row at a
    time whether or not the document as a whole crosses the threshold."""

    def test_the_rows_the_document_rule_left_reversed(self):
        for given, surname in (("Martin", "Rako\u010devi\u0107"),
                               ("Ilija", "Ljubo\u0161evi\u0107"),
                               ("Ru\u017ea", "Mati\u0161i\u0107"),
                               ("Jula", "Bo\u017eanovi\u0107"),
                               ("D\u017eemila", "Hamzabegovi\u0107")):
            with self.subTest(given=given):
                self.assertEqual(order([(given, surname)]),
                                 [(surname, given)])


class ListsPrintedSurnameFirst(unittest.TestCase):
    """The commoner case, which must not move."""

    def test_an_ordinary_roster_is_left_as_printed(self):
        names = [("Simonovi\u0107", "Petar"), ("Stojanovi\u0107", "Mara"),
                 ("Pardo", "Moric"), ("Engel", "Leo")]
        self.assertEqual(order(names, expect_document_reversed=False), names)

    def test_a_surname_first_row_inside_a_reversed_list_is_kept(self):
        """Prilog 15 sets a woman (here "Mi\u0111enovi\u0107 Staka") and four of her family
        surname-first inside a list that is otherwise given-name-first.  The
        blanket document swap reversed them; the row-level reading does not."""
        names = ([("Anka", "Mrki\u0107"), ("Matija", "Rabi\u0107"),
                  ("Milan", "Doljanovi\u0107"), ("Joca", "Bara\u0161ki"),
                  ("Ivan", "Tomi\u010devi\u0107"), ("Mara", "Kosti\u0107"),
                  ("Pero", "Pili\u0107"), ("Sava", "Bari\u0107"),
                  ("Ilija", "Rosi\u0107"), ("Nada", "Teki\u0107")]
                 + [("Mi\u0111enovi\u0107", "Staka"), ("Mi\u0111enovi\u0107", "Du\u0161anka")])
        out = order(names, expect_document_reversed=True)
        self.assertEqual(out[0], ("Mrki\u0107", "Anka"))
        self.assertEqual(out[-2:], [("Mi\u0111enovi\u0107", "Staka"),
                                    ("Mi\u0111enovi\u0107", "Du\u0161anka")])

    def test_a_name_with_the_ending_on_both_sides_is_left_alone(self):
        """"Ili\u0107 Mati\u0107" says nothing about its own order, so it takes the
        document's -- and a document of such rows has no order to give."""
        names = [("Ili\u0107", "Mati\u0107"), ("Nikoli\u0107", "Petrovi\u0107")]
        self.assertEqual(order(names, expect_document_reversed=False), names)


class TheGivenNameThatEndsLikeASurname(unittest.TestCase):
    """Moric, the Sephardi form of Moritz, borne by many men in these volumes.

    It ends in a bare ``-ic``, which is what the OCR leaves of ``-i\u0107``.  Read
    as a surname ending it turned rows like "Pardo Moric" -- printed surname first --
    into 122 people surnamed *Moric*, one in every seven rows the rule moved.
    The row-level test therefore requires the diacritic.
    """

    def test_the_names_as_the_rosters_print_them(self):
        for surname, given in (("Pardo", "Moric"), ("Finci", "Moric"),
                               ("Konforti", "Moric"), ("Kalderon", "Moric"),
                               ("Ma\u0161ijah", "Moric"), ("Navon", "Moric")):
            with self.subTest(surname=surname):
                self.assertEqual(order([(surname, given)]), [(surname, given)])

    def test_the_ending_with_its_diacritic_still_decides(self):
        self.assertEqual(order([("Mara", "Simonovi\u0107")]),
                         [("Simonovi\u0107", "Mara")])

    def test_the_document_vote_still_counts_the_flattened_spelling(self):
        """The majority is where the OCR-flattened endings are wanted: a list
        scanned without its diacritics must still be seen to be reversed."""
        names = [("Anka", "Mrkic"), ("Matija", "Rabic"), ("Milan", "Doljanovic"),
                 ("Ivan", "Tomicevic"), ("Mara", "Kostic"), ("Pero", "Pilic"),
                 ("Sava", "Baric"), ("Ilija", "Rosic"), ("Nada", "Tekic"),
                 ("Joca", "Baraski"), ("Duka", "Ruvinovic")]
        out = order(names, expect_document_reversed=True)
        self.assertEqual(out[0], ("Mrkic", "Anka"))


#: Volume II's Br. 293, which marks the surname by setting it in capitals and
#: prints it second.  Two of these rows carry a patronymic ending as well, and
#: eleven do not: the ending sees a tenth of the list and the case sees all of
#: it.  ``KOPClC`` and ``BARTOLOVlC`` are how the scan would return "KOP\u010cI\u0106"
#: and "BARTOLOVI\u0106", the I read as a lowercase l -- the reason a majority of
#: the letters has to be enough.  The rows keep Br. 293's shapes, OCR damage
#: included; the names are constructed.
BR_293 = [("Jelka", "FERENC"), ("Vera", "GRABO"), ("\u0110oko", "BAK\u010cI\u0106"),
          ("Slavica", "KOPClC"), ("Marija", "BARTOLOVlC"), ("Marica", "HALASY"),
          ("Kata", "VOJAK"), ("Ru\u017eica", "FAJNER"), ("Zdenka", "HUTKO"),
          ("Man\u0111a", "VARGEK"), ("Ankica", "TOLDI"), ("Danica", "VUKiCEViC")]


class WhenTheCapitalsAreTheOnlyMark(unittest.TestCase):
    """Br. 293: the surname is second and nothing but its case says so.

    These are Croatian and Hungarian family names -- Ferenc, Halasy, Vojak,
    Toldi -- so the patronymic ending reaches almost none of them, and the
    document-wide ending vote does not reach the list at all.  Without the case
    the whole roster is filed under its given names.
    """

    def test_the_list_comes_out_surname_first(self):
        out = order(BR_293, expect_document_reversed=False)
        self.assertEqual(out[:3], [("FERENC", "Jelka"), ("GRABO", "Vera"),
                                   ("BAK\u010cI\u0106", "\u0110oko")])
        self.assertEqual(out[5:8], [("HALASY", "Marica"), ("VOJAK", "Kata"),
                                    ("FAJNER", "Ru\u017eica")])

    def test_a_capital_lost_to_the_scan_does_not_lose_the_row(self):
        out = order(BR_293)
        self.assertEqual(out[3], ("KOPClC", "Slavica"))
        self.assertEqual(out[4], ("BARTOLOVlC", "Marija"))
        self.assertEqual(out[11], ("VUKiCEViC", "Danica"))

    def test_the_ending_still_outranks_the_case(self):
        """"Juri\u0107 MILAN" is printed surname-first and shouted at; the ending
        is a fact about the name and the case a fact about one typesetter."""
        out = order(BR_293 + [("Juri\u0107", "MILAN")])
        self.assertEqual(out[-1], ("Juri\u0107", "MILAN"))

    def test_a_row_with_no_capitals_at_all_is_left_where_it_is(self):
        """These are the rows whose surname never reached a name field --
        "Zdravko BOROVIC \u2014 Jasenovac" was cut at the dash \u2014 and swapping them
        would put a camp into the field the linkage blocks on."""
        out = order(BR_293 + [("Zdravko", "Jasenovac")])
        self.assertEqual(out[-1], ("Zdravko", "Jasenovac"))

    def test_a_roman_numeral_is_not_a_shouted_surname(self):
        """A column that spills leaves the month standing in a name field."""
        out = order(BR_293 + [("Petar", "IX"), ("Mara", "VII")])
        self.assertEqual(out[-2:], [("Petar", "IX"), ("Mara", "VII")])

    def test_the_swaps_are_declared(self):
        recs = [Person(surname=s, given_name=g) for s, g in BR_293]
        listparse._fix_name_order(recs)
        self.assertTrue(all("name_order_reversed" in p.flags for p in recs))


class WhenBothFieldsAreShouted(unittest.TestCase):
    """Volume I's Br. 103 and Br. 180 set the whole line in capitals.

    Case then distinguishes nothing, the two sides tie, and the margin that
    decides whether a document marks by case keeps these lists out.  They are
    printed surname-first, and a case rule without that margin reverses them.
    """

    BOTH = [("MIHOLlC", "FRANJO"), ("KRU\u0160lC", "VIDA"),
            ("BREZAK", "IVAN"), ("BAKA\u010c", "ROZA"), ("ZAVREK", "MATO"),
            ("JELEN", "ALBIN"), ("VOJAK", "KATA"), ("MRAK", "JELKA"),
            ("TOMAK", "VALENT"), ("BEKER", "\u0160TEFANIJA"),
            ("MESAR", "\u0160TEFICA"), ("VARGEK", "MAN\u0110A")]

    def test_nothing_moves(self):
        self.assertEqual(order(self.BOTH, expect_document_reversed=False),
                         self.BOTH)


class WhatCountsAsCapitals(unittest.TestCase):
    """:func:`linkkit.listparse._set_in_capitals` on its own."""

    def test_a_shouted_surname(self):
        for token in ("FERENC", "GRABO", "BAK\u010cI\u0106", "HALASY", "KOPClC",
                      "BARTOLOVlC", "VUKiCEViC", "BOGDANOViC", "SlMEK"):
            with self.subTest(token=token):
                self.assertTrue(listparse._set_in_capitals(token))

    def test_an_ordinary_name(self):
        for token in ("Katica", "\u0110uro", "Ru\u017eica", "Jasenovac", "bravar",
                      "Man\u0111a", "krojna\u010dica"):
            with self.subTest(token=token):
                self.assertFalse(listparse._set_in_capitals(token))

    def test_a_month_set_in_roman(self):
        for token in ("IX", "VII", "XII", "III", "LIC", "CIV"):
            with self.subTest(token=token):
                self.assertFalse(listparse._set_in_capitals(token))

    def test_a_single_letter_says_nothing(self):
        """Em-dash cuts leave "C" and "V" standing alone in a name field."""
        for token in ("", "C", "V", "\u0110", "M."):
            with self.subTest(token=token):
                self.assertFalse(listparse._set_in_capitals(token))


class WhatIsRecorded(unittest.TestCase):

    def test_every_swapped_row_says_so(self):
        recs = [Person(surname="Jula", given_name="Bo\u017eanovi\u0107"),
                Person(surname="Nikoli\u0107", given_name="Petar")]
        listparse._fix_name_order(recs)
        self.assertIn("name_order_reversed", recs[0].flags)
        self.assertNotIn("name_order_reversed", recs[1].flags)

    def test_a_row_missing_one_of_the_two_follows_the_document(self):
        recs = [Person(surname=s, given_name=g) for s, g in
                [("Anka", "Mrki\u0107"), ("Matija", "Rabi\u0107"),
                 ("Milan", "Doljanovi\u0107"), ("Joca", "Bara\u0161ki"),
                 ("Ivan", "Tomi\u010devi\u0107"), ("Mara", "Kosti\u0107"),
                 ("Pero", "Pili\u0107"), ("Sava", "Bari\u0107"),
                 ("Ilija", "Rosi\u0107"), ("Nada", "Teki\u0107")]]
        lone = Person(surname="Rakovi\u0107", given_name=None)
        recs.append(lone)
        self.assertTrue(listparse._fix_name_order(recs))
        self.assertEqual((lone.surname, lone.given_name), (None, "Rakovi\u0107"))


if __name__ == "__main__":
    unittest.main()
