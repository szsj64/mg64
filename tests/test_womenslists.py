# -*- coding: utf-8 -*-
"""The two women's rosters, where the three-token name cell reads backward.

Miletić's commonest three-token name has the shape of "Radaković Jove Mirko" -- surname,
father in the genitive, given name -- and :func:`linkkit.tables.split_name`
reads it by the ending: Serbo-Croatian genitives of masculine given names
finish in -a or -e, so a middle token in that shape is the father.

Two documents invert it.  Volume II's Br. 351 and volume III's Br. 146 set
cells shaped like "Tarač Marija Neđo" and "Ambru Maja Risto": surname, the
woman, her father in the nominative.  No test on the cell can tell the two conventions apart, because a
feminine given name in the nominative has exactly the ending a masculine one
has in the genitive -- Marija, Hava, Ružice and Aiše are indistinguishable in
shape from Jove, Petra and Mate.  Read by the genitive rule, all 122 rows of
those two lists came out with a man's name in ``given_name`` and a de-inflected
woman's name in ``father_name``: "Hav" for Hava, "Hadžir" for Hadžira, "Marije"
for Marija -- patronymics that are in no language and on no page, standing in
the two fields the linkage reads first.

What settles it is the editor's own title, which says the roster is of women:
*Spisak od 99 žena upućenih iz logora Stara Gradiška*.  That is the same kind
of evidence :func:`linkkit.tables.camps_from_title` and
:func:`linkkit.listparse.expected_count` already read, and it is a fact about
the printing rather than about the scan, which is the standing constraint on
every rule in this parser.

Four things are worth pinning rather than trusting.

*The title reader is right about the whole corpus.*  Ten of the ninety-seven
documents name women in their titles; seven are rosters of women and three are
the editor's formula for a mixed transport, "ljudi, žena i dece".  Reading one
of those three as a women's list would invert names that are correct now.

*The comma outranks the title.*  Miletić's usual practice is to set the father
off with one, and four of the seven women's rosters do -- "Pelošević Anka,
Rudolf" -- and always parsed correctly.  The convention here must not touch them.

*A broken word is not a third token.*  The scan splits a surname like
*Milkov* into "Mil kov", and a rule that reads the middle token as a given
name would hand out "kov" in place of Zora.

*The reading is flagged but not withdrawn.*  It replaced an unflagged reading
made on weaker evidence, so counting it as a doubtful parse would be backward.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.  The cells keep the
shapes the two documents print (and the women's given names, which carry the
grammar); surnames and fathers are invented.
"""

from __future__ import annotations

import unittest

from linkkit import tables
from sources import miletic


class TheTitleSaysWhoIsOnTheList(unittest.TestCase):
    """:func:`tables.is_women_only_list`, over the whole printed vocabulary."""

    #: The seven titles in the corpus that describe a roster of women, quoted
    #: as the edition's table of contents prints them.  Two words carry it
    #: between them -- ``žena`` and ``logorašica`` -- and these are every
    #: document either reaches.
    WOMENS_LISTS = (
        "Spisak od 50 \u017eena upu\u0107enih iz koncentracionog logora Stara "
        "Gradi\u0161ka u logor Jasenovac",
        "Spisak od 99 \u017eena upu\u0107enih iz logora Stara Gradi\u0161ka",
        "Spisak \u017eena logora\u0161ica koje su iz logora Stara Gradi\u0161ka "
        "preba\u010dene u koncentracioni logor Jasenovac",
        "Spisak od deset \u017eena logora\u0161ica koje su iz logora Stara "
        "Gradi\u0161ka preba\u010dene u koncentracioni logor Jasenovac",
        "Spisak logora\u0161ica logora Stara Gradi\u0161ka kojima je za mesec-dva "
        "isticalo izdr\u017eavanje kazne u logoru",
        "Spisak logora\u0161ica logora Stara Gradi\u0161ka kojima je istekao rok "
        "izdr-\u017eavanja kazne u logoru",
        "Dnevni izve\u0161taji logora Stara Gradi\u0161ka o brojnom stanju \u017eena "
        "u logoru",
    )

    #: The three that name women inside the editor's formula for a mixed
    #: transport.  A list of men, women and children is not a women's list, and
    #: reading one as such would invert names that are read correctly now.
    MIXED_TRANSPORTS = (
        "Zahtev da se 60 Jevreja (ljudi, \u017eena i dece) smeste u logor",
        "Nalog da se upu\u0107uje u logor 19 (ljudi, \u017eena i dece) Srba",
        "Spisak od 180 ljudi, \u017eena i dece Jevreja predlo\u017eenih za logor",
    )

    def test_a_roster_of_women_is_recognized(self):
        for title in self.WOMENS_LISTS:
            with self.subTest(title=title[:40]):
                self.assertTrue(tables.is_women_only_list(title))

    def test_a_mixed_transport_is_not_one(self):
        for title in self.MIXED_TRANSPORTS:
            with self.subTest(title=title[:40]):
                self.assertFalse(tables.is_women_only_list(title))

    def test_an_ordinary_roster_is_not_one(self):
        for title in ("Spisak od 1189 logora\u0161a koncentracionog logora "
                      "Jasenovac",
                      "Spisak od 132 logora\u0161a kroja\u010da u koncentracionom "
                      "logoru Jasenovac",
                      "Spisak od 889 lica sa podru\u010dja op\u0161tine Daruvar koji "
                      "su ubijeni u koncentracionom logoru Jasenovac",
                      ""):
            with self.subTest(title=title[:40]):
                self.assertFalse(tables.is_women_only_list(title))

    def test_the_masculine_logoras_does_not_match_the_feminine(self):
        """``logoraš`` is the commonest word in these titles and ``logorašica``
        is its feminine, so the pattern has to reach the second without
        reaching the first.  Fifty-odd rosters turn on the difference."""
        self.assertFalse(tables.is_women_only_list("Spisak logora\u0161a"))
        self.assertTrue(tables.is_women_only_list("Spisak logora\u0161ica"))

    def test_zenica_is_a_town_and_not_a_woman(self):
        """Why ``žen`` requires its caron where ``logorašica`` does not.

        Every rule in this parser is meant to survive a re-scan, which normally
        argues for accepting the diacritic-stripped spelling.  Here the
        stripped spelling is a word: *Zenica* is a Bosnian town these volumes
        name.  ``logorasica`` collides with nothing and is admitted; ``zena``
        collides and is not, and the cost of refusing it is a document read the
        way it was read before.
        """
        self.assertFalse(tables.is_women_only_list("Transport iz Zenice"))
        self.assertTrue(
            tables.is_women_only_list("Spisak logorasica logora Stara Gradiska"))


class TheWomansNameComesBeforeHerFathers(unittest.TestCase):
    """The convention itself, on the cells the two documents actually print."""

    def test_the_middle_token_is_the_woman(self):
        for raw, surname, given, father in (
                ("Tara\u010d Marija Ne\u0111o", "Tara\u010d", "Marija", "Ne\u0111o"),
                ("Hasanovi\u0107 Hava Mujo", "Hasanovi\u0107", "Hava", "Mujo"),
                ("Selki\u0107 Had\u017eira Red\u017eep", "Selki\u0107", "Had\u017eira", "Red\u017eep"),
                ("Mehi\u0107 Ai\u0161e Hamid", "Mehi\u0107", "Ai\u0161e", "Hamid"),
                ("Ma\u010di\u0107 Ru\u017eice Stjepan", "Ma\u010di\u0107", "Ru\u017eice", "Stjepan"),
                ("Ambru Maja Risto", "Ambru", "Maja", "Risto"),
                ("Rad\u017eek Ljubica Vido", "Rad\u017eek", "Ljubica", "Vido")):
            with self.subTest(raw=raw):
                out = tables.split_name(raw, women_only=True)
                self.assertEqual(out["surname"], surname)
                self.assertEqual(out["given_name"], given)
                self.assertEqual(out["father_name"], father)

    def test_the_same_cells_read_the_other_way_without_the_title(self):
        """The bug, stated as the behavior that is still correct elsewhere.

        These are not cells the genitive rule got wrong by accident: it fires
        on them, and on a roster of men firing on them is the right answer.
        The rule is unchanged and this is what it still does.
        """
        out = tables.split_name("Hasanovi\u0107 Hava Mujo")
        self.assertEqual(out["given_name"], "Mujo")
        self.assertEqual(out["father_name"], "Hava")

    def test_every_row_says_it_was_read_this_way(self):
        out = tables.split_name("Tara\u010d Marija Ne\u0111o", women_only=True)
        self.assertIn("name_order_from_womens_list", out["flags"])
        self.assertNotIn("name_order_from_womens_list",
                         tables.split_name("Tara\u010d Marija Ne\u0111o")["flags"])

    def test_a_name_of_two_tokens_is_untouched(self):
        """Most rows of both documents print only the two names, and the
        convention has nothing to say about them."""
        for raw in ("Tali\u0107 Fanika", "Mrkovi\u0107 Mal\u010da"):
            with self.subTest(raw=raw):
                a = tables.split_name(raw)
                b = tables.split_name(raw, women_only=True)
                self.assertEqual(a, b)


class WhatTheCommaAndTheInitialStillDecide(unittest.TestCase):
    """The two forms that outrank the title, and why each does."""

    def test_a_comma_settles_the_father_and_the_title_is_not_consulted(self):
        """Four of the seven women's rosters print the comma and were always
        read correctly.  Volume II's Br. 329 and volume III's Br. 147, 191 and
        211 are those four, and this convention must not disturb them."""
        for raw, given, father in (
                ("Pelo\u0161evi\u0107 Anka, Rudolf,", "Anka", "Rudolf"),
                ("Kanu\u0161i\u0107 Dragica, Oskar", "Dragica", "Oskar"),
                ("Zdravkovi\u0107 Mira, Sakib,", "Mira", "Sakib"),
                ("Mirkovi\u0107 Marica, Mijo,", "Marica", "Mijo")):
            with self.subTest(raw=raw):
                out = tables.split_name(raw, women_only=True)
                self.assertEqual(out["given_name"], given)
                self.assertEqual(out["father_name"], father)
                self.assertNotIn("name_order_from_womens_list", out["flags"])

    def test_a_fathers_initial_outranks_the_title(self):
        """An abbreviation is a fact about the token; the title is a fact about
        the document, and the more particular evidence wins.  Nothing in the
        corpus tests this -- neither affected roster abbreviates a father -- so
        it is fixed here rather than left to the order the branches happen to
        be written in."""
        out = tables.split_name("Bijelski S. Mara", women_only=True)
        self.assertEqual(out["surname"], "Bijelski")
        self.assertEqual(out["father_initial"], "S")
        self.assertEqual(out["given_name"], "Mara")
        self.assertIsNone(out["father_name"])

    def test_a_patronymic_in_parentheses_outranks_the_title(self):
        """The edition's own mark for a father, and it leaves two tokens
        behind, which is a form this convention never sees."""
        out = tables.split_name("Puli\u0107 Ana (Marka)", women_only=True)
        self.assertEqual(out["given_name"], "Ana")
        self.assertEqual(out["father_name"], "Marka")


class ABrokenWordIsNotAThirdToken(unittest.TestCase):
    """The guard that keeps the convention off a cell the scan split."""

    def test_a_lower_case_fragment_is_refused(self):
        """Volume III's Br. 192 has a two-token cell of this shape, here
        *Milkov Zora*, which the scan reads as "Mil kov Zora".  Three tokens,
        and the convention would give out "kov" as the woman's given name in
        place of Zora.  A printer setting a woman's
        name and her father's capitalizes both.
        """
        out = tables.split_name("Mil kov Zora", women_only=True)
        self.assertNotIn("name_order_from_womens_list", out["flags"])
        self.assertEqual(out["given_name"], "Zora")

    def test_a_re_scan_that_joins_the_word_needs_nothing_from_here(self):
        out = tables.split_name("Milkov Zora", women_only=True)
        self.assertEqual((out["surname"], out["given_name"]),
                         ("Milkov", "Zora"))

    def test_the_guard_is_the_one_the_genitive_rule_already_applies(self):
        """Stated as the equality it is, so that the two cannot drift apart:
        the genitive rule refuses an uncapitalized middle token too, and for
        the same reason."""
        self.assertFalse(tables._is_genitive("kov"))
        self.assertTrue(tables._is_genitive("Jove"))


class TheReadingIsShownButNotDistrusted(unittest.TestCase):
    """Why the flag is in neither of :mod:`sources.miletic`'s two sets."""

    def test_it_is_not_an_inferred_flag(self):
        """It replaced an unflagged reading made on weaker evidence.

        Both readings decide which printed token goes in which field and
        neither composes a character.  The one this replaced was reached from
        the shape of a token; this one is reached from a sentence the editor
        printed.  Listing it would make the better-evidenced reading the one
        the audit distrusts and leave the worse one counted as clean.
        """
        self.assertNotIn("name_order_from_womens_list", miletic.INFERRED_FLAGS)

    def test_it_is_not_a_rejected_flag(self):
        """Nothing was rejected: every token the cell printed is exported, in
        a field, exactly as printed."""
        self.assertNotIn("name_order_from_womens_list", miletic.REJECTED_FLAGS)

    def test_the_name_order_flag_it_resembles_is_an_inferred_one(self):
        """The contrast that makes the decision above a decision.

        ``name_order_reversed`` does look like the same thing and *is* listed,
        because it is a verdict reached by counting -- a margin over a
        document's rows, or an ending on one field of one row.
        """
        self.assertIn("name_order_reversed", miletic.INFERRED_FLAGS)


if __name__ == "__main__":
    unittest.main()
