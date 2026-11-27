# -*- coding: utf-8 -*-
"""Numbered lines that name nobody.

A numbered row is the cleanest evidence :mod:`linkkit.listparse` has that a
line is a person, and three things in these volumes are numbered without being
people: a printed form's fields, a paragraph of running text, and the archival
citation the edition sets at the foot of every document.  Each has its own
predicate, and each predicate is a statement about what the compositor set --
a colon, a sentence, an archive's name -- rather than about what the scanner
made of it, so a better OCR of the same pages reaches the same verdict.

The cost of getting these wrong is asymmetric and both directions are tested
below.  Too loose and the corpus gains people who never existed, who then
carry a document's registration number and date down every dittoed row beneath
them.  Too tight and it silently loses people who did.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import unittest

from linkkit import listparse


class PrintedFormFields(unittest.TestCase):
    """Volume III's Br. 160, a death certificate set out as a numbered list.

    Eleven of its twenty fields reached the name splitter and were exported as
    people surnamed *zanimanje:*, *Punodobna*, *Nasljednici*.  The test is the
    colon the compositor set between a label and its value.
    """

    def test_the_fields_of_the_death_certificate(self):
        for text in ("Ime i prezime umrloga: Gavrani\u0107 Zvonimir",
                     "zanimanje: Bravar",
                     "godine \u017eivota: 27 godina",
                     "Stanovao: Filipovi\u0107ev Prilaz",
                     "Dr\u017eavljanstvo: NDH",
                     "Punodobna djeca:",
                     "Malodobna djeca:",
                     "Ima li znatnih tereta:"):
            with self.subTest(text=text):
                self.assertTrue(listparse._is_field_label(text), text)

    def test_the_editorial_footnote_that_opens_objavljeno(self):
        self.assertTrue(listparse._is_field_label(
            "Objavljeno: Ljubo Boban, Izvje\u0161taji dr fra Dominika Mandi\u0107a"))

    def test_a_printed_name_carries_no_colon(self):
        """Including the forms these rosters really do print -- a patronymic, a
        title, a maiden name, a name in capitals."""
        for name in ("Gavrani\u0107 Zvonimir", "Kalaba Moric, Jakoba",
                     "dr Ilija Jakovljevi\u0107", "Justina r. Kolman",
                     "FURDEK Katica", "Bo\u017eanovi\u0107 Jula"):
            with self.subTest(name=name):
                self.assertFalse(listparse._is_field_label(name), name)


class TheDocumentsOwnCitation(unittest.TestCase):
    """The provenance footnote, which is a digit and a space away from a row.

    Ten documents of volume I exported it as a person called *Arhiv VII*.  The
    signature must *begin* the line, after the footnote marker: the pattern is
    permissive about what follows an archive's name, so an unanchored test
    would also reject a roster line that mentioned one of these holdings.
    """

    def test_the_citations_as_the_edition_prints_them(self):
        for line in ("1 Arhiv VII, a. NDH, k. 163, reg. br. 5/10.",
                     "1 Arhiv VII, a. NDH, k. 172/9, reg. br. 3 / 1 .",
                     "1 Arhiv VII, a. NDH, k. 197, reg. br. 4/28",
                     "2 JIM, reg. br. 2505",
                     "Arhiv Hrvatske, ZKRZ, GUZ 2235/45"):
            with self.subTest(line=line):
                self.assertTrue(listparse._is_source_footnote(line), line)

    def test_a_roster_row_that_merely_mentions_an_archive(self):
        """What the anchoring buys.  A person is printed first on these lines,
        so the citation cannot be what the line is."""
        for line in ("12. Arhi\u0107 Vinko  1908  Zagreb",
                     "7. Jakovljevi\u0107 Ilija, Arhiv VII k. 12",
                     "3. Muzej Danilo  1911  Sarajevo"):
            with self.subTest(line=line):
                self.assertFalse(listparse._is_source_footnote(line), line)

    def test_an_ordinary_numbered_person_is_not_a_footnote(self):
        for line in ("1 Gavrani\u0107 Zvonimir  27  Zagreb",
                     "1. Kalaba Moric, Jakoba",
                     "65  Goja  \u201e  20"):
            with self.subTest(line=line):
                self.assertFalse(listparse._is_source_footnote(line), line)

    def test_the_other_form_the_provenance_note_takes(self):
        """Where a document was reprinted rather than read from a holding, the
        same footnote in the same place names the publication instead."""
        for line in ("1 Objavljeno: L j u b o Boban, Izvje\u0161taji dr fra "
                     "Dominika Mandi\u0107a jugoslovenskoj izbjegli\u010dkoj vladi",
                     "3  Objavljeno : Zbornik NOR-a, tom V, knj. 12"):
            with self.subTest(line=line):
                self.assertTrue(listparse._is_source_footnote(line), line)

    def test_a_person_whose_row_says_something_was_published(self):
        """The word alone is not the note.  It has to open the line, after the
        marker, or a row annotated with it would go with the apparatus."""
        self.assertFalse(listparse._is_source_footnote(
            "4. Boban Ljubo, urednik, djelo objavljeno: 1983"))


class WhatCountsAsEvidenceThatADocumentIsAList(unittest.TestCase):
    """A line already known not to be a row must not argue that there are rows.

    :func:`listparse.looks_like_list` admits a document on two numbers, the
    count of candidate rows and their share of the body, and neither may
    include the provenance footnote -- which :func:`listparse._build_person`
    throws away.  Counting it, two documents of volume I were admitted on that evidence
    and on nothing else, and between them they contributed six records and not
    one person: Br. 112 is a letter whose only candidate rows are its own
    footnotes, and Br. 229 is a decision about one man whose rows are the list
    of offices it was to be copied to.

    Both directions are tested.  The footnote must stop counting, and every
    other line on the page must go on counting -- a document is not made to
    disappear by printing a citation under it.
    """

    #: Br. 229 as the edition sets it, cut to the lines that matter: the
    #: distribution list the parser read as people, and the citation beneath.
    ODLUKA = [
        "O tome obaviest:",
        "      1. Predlaga\u010du Zup. red. obi. u Banja Luci",
        "      2. Izvr\u0161iocu               \u201e",
        "      3. Logoru u Jasenovac uz 1 primjerak priedloga",
        "     4. Uredu II. radi o\u010devidnosti",
        "     5. Ovouredskoj pismari            \u201e",
        "     6. Stranci",
        "",
        "     1   Arhiv VII, a. NDH, k. 163, reg. br. 5/10.",
    ]

    def test_the_citation_is_not_counted_among_the_rows(self):
        found = listparse.find_rows(self.ODLUKA).lines
        self.assertNotIn("Arhiv VII", " ".join(line for _, line in found))

    def test_the_rest_of_the_page_still_counts(self):
        """The six items are still read as rows.  Nothing here claims they are
        not people -- only that the citation is not one of them."""
        self.assertEqual([1, 2, 3, 4, 5, 6],
                         [i for i, _ in listparse.find_rows(self.ODLUKA).lines])

    def test_a_letter_whose_only_rows_are_its_footnotes(self):
        """Br. 112.  Discounting footnote 1 leaves four candidates, which is
        below the five a list must have, so the document is not read as one."""
        letter = [
            "     Ilija Jakovljevi\u01073 je u koncentracionom logoru u Jasenovcu.",
            "",
            "      1 Objavljeno: L j u b o Boban, Izvje\u0161taji dr fra Dominika "
            "Mandi\u0107a jugosloven-",
            "",
            "      3 Biv\u0161i urednik Hrvatskog dnevnika HSS.",
            "",
            "      4 Stanko.",
            "",
            "      5 Antun.",
            "",
            "      6 Jozo.",
        ]
        self.assertEqual(4, len(listparse.find_rows(letter).lines))
        ok, _ = listparse.looks_like_list(
            letter, "Izvod iz izve\u0161taja da se Ilija Jakovljevi\u0107 nalazi "
                    "u koncentracionom logoru Jasenovac")
        self.assertFalse(ok)

    def test_a_short_roster_is_not_dismissed_by_its_own_citation(self):
        """The other direction.  Five names and a citation are still a list;
        it is the citation that goes, not the document."""
        roster = [
            "     1. Ba\u0161i\u0107 Vito,       1906   Zagreb",
            "     2. Ba\u0161i\u0107 Milojka,    1913   Zagreb",
            "     3. Buzi\u0107 Fatima,     1921   B. Luka",
            "     4. Buzi\u0107 Ismet,      1924   B. Luka",
            "     5. Dragi\u010di\u0107 Jovo,    1897   Prijedor",
            "",
            "     1  Arhiv VII, a. NDH, k. 164, reg. br. 37/3.",
        ]
        self.assertEqual(5, len(listparse.find_rows(roster).lines))
        ok, why = listparse.looks_like_list(roster, "Spisak od pet loga\u0161a")
        self.assertTrue(ok, why)


if __name__ == "__main__":
    unittest.main()
