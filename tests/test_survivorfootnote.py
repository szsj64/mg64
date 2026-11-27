# -*- coding: utf-8 -*-
"""A footnote that is itself a roster, and of the people who came back.

Four documents of volume III print, at the foot of a page of victims, a second
numbered list under a sentence saying that these are the people from the same
place who survived -- "Iz Rume su pre\u017eiveli slede\u0107i logora\u0161i Jasenovca:".  In
the book the two lists are unmistakably different things: one is set in the
body, the other below the rule in footnote type.  ``pdftotext -layout`` keeps
neither the rule nor the type size, so all that is left of the distinction is
the numbering, and the footnote's entries read as more rows of the list above.

The consequence was not that anybody was recorded as dead -- the parser reads no
fate from these rows and this change asserts none -- but that each of the 73
inherited the *victim* list's running heading.  The survivors of Kon\u010danica
carried ``KON\u010cANICA``, which is where they came from and is also the caption
over that village's dead; Molovin's carried ``1942.`` off the deportation
column.  The record's own provenance field named a heading the row was not
printed under.

What is tested here is the two ends of the block, because the two ends are what
took the work.  :func:`linkkit.listparse._survivor_footnotes` opens it on three
conditions at once; :func:`linkkit.listparse.parse_document` closes it on the
records, at a page break or at the serial that resumes the victim list.  Prilog
9 needs the first and Prilog 13 the second, and neither test would do for the
other document.

Fixture entries are constructed: the repository quotes no real person's
record except the cases the paper itself names.
"""

from __future__ import annotations

import unittest
from types import SimpleNamespace

from linkkit import listparse


def _parse(lines, page_breaks=None):
    """Run a whole document through the real parser and return its people.

    The block is opened on the document's lines and closed on its records, so
    nothing short of the whole parser shows what it does.  ``book`` and
    ``segment`` are stood in for because the parser reads nothing from them but
    the labels it copies onto each record.  ``page_breaks`` is a list of line
    indices at which a new PDF page starts, which is how the parser is told
    where the foot of a page is.
    """
    book = SimpleNamespace(id="knjiga3", volume="III")
    seg = SimpleNamespace(key="test", number="14", series="prilog", chapter="",
                          title="Spisak \u017ertava", printed_page=1,
                          signature="Arhiv VII, a. NDH", start_pdf_page=1)
    recs, _report = listparse.parse_document(
        book, seg, lines, page_breaks or [len(lines)])
    return recs


def _flagged(recs):
    return [r for r in recs if "survivor_footnote" in r.flags]


#: Volume III's Prilog 14, the plainest case: the footnote runs to the end of
#: the document, so neither closing test is needed and only the opening is.
#: The layout is that of the exported ``row_raw``; the people are constructed.
PRILOG_14 = [
    "70. Luki\u0107 Milica         Ro\u0111ena 1909. godine u Grabovcima op\u0161tina Ruma,",
    "71. Luki\u0107 Vera           Ro\u0111ena 1930. godine u Grabovcima op\u0161tina Ruma,",
    " 72. Luki\u0107 Kata            Ro\u0111ena 1933. godine u Grabovcima op\u0161tina Ruma,",
    " 73. Luki\u0107 Milena          Ro\u0111ena 1936. godine u Grabovcima op\u0161tina Ruma,",
    " 74. \u0110okanovi\u0107 Radomir     Ro\u0111en 1923. godine u Grabovcima op\u0161tina Ruma,",
    "",
    "       2",
    "           Iz Rume su pre\u017eiveli slede\u0107i logora\u0161i Jasenovca:",
    "",
    " 1. Steinbacher Josip     Ro\u0111en 1911. godine u Rumi, uhap\u0161en u Rumi",
    "  2. Kali\u0107 Zorana          Ro\u0111ena 1926. godine u Rumi, uhap\u0161ena 1942.",
    "  3. Radojevi\u0107 Dragomii   Ro\u0111en 1928. godine u Ravnicama op\u0161tina Novi",
    "  4. Pavli\u0107 S. Vesna      Ro\u0111ena 1911. godine u Ravnicama op\u0161tina Novi",
    "  5. Milkovi\u0107 Ljubica     Ro\u0111ena 1934. godine u selu Poljanica op\u0161tina",
]

#: Volume III's Prilog 9, the seam that only the page break can cut.  The
#: footnote's last survivor is numbered 13 and the first victim overleaf is
#: numbered 14, so read as figures the two lists join without a mark.  The
#: fourteenth survivor of the printed footnote, "Hrovat (ili Horvat)", is left out
#: below: the parser reads no record from it in the corpus either, its name cell
#: being a query rather than a name, and quoting it here would test that instead.
PRILOG_9 = [
    " 7. Kodri\u010d An\u017ee iz Brd pri Hrasniku,",
    " 8. Zorman Tine, \u017eupnik iz Sv. Barbare v. Halozah,",
    "11. Pe\u010dnik Lovro, \u017eeljezni\u010dar iz Kr\u0161kog,",
    "12. Rus Peter iz Sv. Magdalene pri Mariboru,",
    "",
    "    1",
    "      Spomen podru\u010dje Jasenovac",
    "    2",
    "     Logora\u0161i koncentracionog logora Jasenovac koji su na neki na\u010din pre\u017eiveli:",
    "     1. Kozel Matej iz Postojne,",
    "     2. Kova\u010dnik in\u017e. Gregor iz Frankolova pri Celju,",
    "     3. Vrtov\u0161ek Rudi, tesar iz \u0160entjura pri Celju,",
    "     4. Ferli\u010d Stane iz Dobrne pri Celju,",
    "     5. Kranjec Luka \u017eivi u Zagrebu,",
    "     6. Ro\u017ei\u010d Zdenko, kroja\u010d \u017eivi u Zagrebu,",
    "     7. Lipov\u0161ek Bogo iz Slovenske Bistrice,",
    "     8. Senekar dr. Mila (ili Milka) pedijatar iz             (?)",
    "     9. Kokalj Viktor iz Maribora,",
    "    10. Pavlin\u010di\u0107 Karel Gotovlje br. 125",
    "    11. Debevec Bojan iz Ajdov\u0161\u010dine,",
    "    12. \u0160u\u0161tar Vinko, medicinski radnik iz Ljubljane,",
    "    13. Bizjak dr. Jakob, prof. iz okolice Ptuja",
    "14. Kerin Stane iz Slovenske Bistrice,",
    "15. Volk Andrej iz Maribora,",
    "16. Kopa\u010d Matija iz Maribora,",
]

#: Where the page break falls in :data:`PRILOG_9`: "14. Kerin" opens PDF page 647
#: and everything above it is the foot of 646.
PRILOG_9_BREAK = 22

#: Volume III's Prilog 13, where the footnote sits in the middle of a page and
#: the victim list picks its own numbering back up underneath it.  Both columns
#: of the two-panel page are kept, because the footnote is set across both and
#: three of its seven people are in the right-hand one.
#:
#: Kept at length on purpose, with the page's column geometry exact and the
#: names constructed.  The column geometry is resolved from the rows
#: themselves, so a handful of lines is not enough to find the second panel at
#: all, and a fixture that did not find it would assert four survivors and pass
#: while proving nothing about the three in the right-hand column.
PRILOG_13 = [
    " 6.   Radoni\u0107 S i m e M i r a                   1887            3 0 . Kosani\u0107 R. Jovan                     1929",
    " 7.   Radoni\u0107 Rista Savka                       1928            3 1 . Kosani\u0107 G . Kaja                     1879",
    " 8.   Radoni\u0107 Pere D a r a                      1922            3 2 . Kosani\u0107 R. V u k a n                 1875",
    " 9.   Radoni\u0107 D a r e d e t e                   1940            33. Kosani\u0107 J. Kosa                        1880",
    "10.   Vidakovi\u0107 Marka Danica                    1898            34. Kosani\u0107 J. D a r k o                   1873",
    "11.   Vidakovi\u0107 Marka Ljuba                     1929            3 5 . Kosani\u0107 J. S t e v o                 1900",
    "12.   Vidakovi\u0107 Marka Jovka                     1926            36. Kosani\u0107 J. V u k a n                   1904",
    "13.   Mr\u0111a Lazara M i k a                       1926            37. Kosani\u0107 P. Radmila                     1930",
    "14.   Mr\u0111a Lazara Ranko                         1923            38. Kosani\u0107 P. Z o r a n k a               1933",
    "15.   Vasili\u0107 M a r k a Danka                   1892            39. Kosani\u0107 M. P e r o                     1882",
    "16.   Vasili\u0107 Mirka Branko                      1887            4 0 . Kosani\u0107 N. Milojka                   1884",
    "17.   Vasili\u0107 Lazara B r a n o                  1925            4 1 . Kosani\u0107 S. B r a n k o               1932",
    "18.   Vasili\u0107 Lazara Radovan                    1927            4 2 . Kosani\u0107 F. J e l a                   1885",
    "19.   Ra\u0161i\u0107 Milice Joka                         1940            4 1 Kosani\u0107 M. Senka                       1903",
    "20.   Ra\u0161i\u0107 M i l e Stanka                      1910            4 4 . Kosani\u0107 T. Rade                      1919",
    "21.   Ra\u0161i\u0107 S. D a r k a                        1931            4 5 . Kosani\u0107 T. Simeun                    1919",
    "22.   Ra\u0161i\u0107 S. Dragana                          1933            4 6 . Kosani\u0107 S. S t a n k a               1919",
    "23.   Ra\u0161i\u0107 S. V e r a                          1935            4 7 . Kosani\u0107 S. R a d e                   1930",
    "24.   Vidakovi\u0107 Marka Milunka                   1928            4 8 . Kosani\u0107 F - B o g d a n              1899",
    "",
    "",
    "         1",
    "             Iz logora su se vratili, o d n o s n o pre\u017eiveli slede\u010di me\u0161tani Molovina:",
    "   vratili se                                   godina           vratili se                              godine",
    "1. Ra\u0161i\u0107 Mile Stanka                             1944.        5. Vidakovi\u0107 Marka Milunka                  1944.",
    "2. Ra\u0161i\u0107 S. D a r k a                            1944.        6. Vidakovi\u0107 Marka Lazar                    1944.",
    "3. Ra\u0161i\u0107 S. Dragana                              1944.        7. Milosavljevi\u0107 V. R a d o j k a           1945.",
    "4. Ra\u0161i\u0107 S. V e r a                              1944.",
    " 4 9 . Kosanie D. Vukosava             1910    112. Kosani\u0107 Lj. Smilka                   1887",
    " 50. Kosanie D . Pera                  1874    113. Kosani\u0107 M. M i l o \u0161                 1887",
    " 51. Kosani\u0107 D. Milojka                1926    114. Kosani\u0107 D . V e s n a                1878",
    " 5 2 . Kosanie D. Kaja                 1930    115. Kosani\u0107 G . M a r t a                1890",
    " 5 3 . Kosani\u0107 D. Radmila              1840    116. Kosani\u0107 Lj. J e l i s a v a          1908",
    " 54. Kosani\u0107 F. Rajko                  1886    117. Kosani\u0107 LJ. Rajko                    1918",
    " 55. Kosani\u0107 \u010c. Danka                  1886    118. Kosani\u0107 Lj. Stojna                   1925",
]


class TheFootnoteIsFoundAndItsPeopleKeptApart(unittest.TestCase):
    """Prilog 14: the opening, and what it does and does not change."""

    def test_the_survivors_carry_the_footnote_heading(self):
        recs = _parse(PRILOG_14)
        flagged = _flagged(recs)
        self.assertEqual(len(flagged), 5)
        for r in flagged:
            self.assertEqual(
                r.list_context,
                "Iz Rume su pre\u017eiveli slede\u0107i logora\u0161i Jasenovca:")

    def test_the_victims_above_it_are_untouched(self):
        recs = _parse(PRILOG_14)
        above = [r for r in recs if r.serial and r.serial >= 70]
        self.assertEqual(len(above), 5)
        for r in above:
            self.assertNotIn("survivor_footnote", r.flags)

    def test_no_fate_is_asserted(self):
        """The heading says these people survived; the rows do not.

        Reading a fate off the heading would be reading it off the document's
        layout rather than off the person's line, and it would move the fate
        counts :mod:`analysis.triangulate` publishes.  The flag records where
        the row stands and stops there.
        """
        for r in _flagged(_parse(PRILOG_14)):
            self.assertFalse(r.fate, r.row_raw)


class TheFootnoteEndsWhereThePageDoes(unittest.TestCase):
    """Prilog 9: the closure no reading of the numbers could find."""

    def test_thirteen_survivors_and_no_more(self):
        recs = _parse(PRILOG_9, [PRILOG_9_BREAK, len(PRILOG_9)])
        self.assertEqual(len(_flagged(recs)), 13)

    def test_the_victim_overleaf_is_not_one_of_them(self):
        """13 then 14 is a perfect increment and the wrong reading of it."""
        recs = _parse(PRILOG_9, [PRILOG_9_BREAK, len(PRILOG_9)])
        kerin = [r for r in recs if r.surname.startswith("Kerin")]
        self.assertEqual(len(kerin), 1)
        self.assertNotIn("survivor_footnote", kerin[0].flags)

    def test_the_heading_is_the_sentence_and_not_the_marker_above_it(self):
        """Two markers stand over this block, and the second is the heading.

        The first belongs to a provenance note -- "Spomen podru\u010dje Jasenovac" --
        and taking the earlier of the two would have stored that instead.
        """
        for r in _flagged(_parse(PRILOG_9, [PRILOG_9_BREAK, len(PRILOG_9)])):
            self.assertEqual(
                r.list_context,
                "Logora\u0161i koncentracionog logora Jasenovac koji su na neki "
                "na\u010din pre\u017eiveli:")


class TheFootnoteEndsWhereTheVictimListResumes(unittest.TestCase):
    """Prilog 13: a footnote in the middle of a page, and both its columns."""

    def test_seven_survivors_across_the_two_panels(self):
        recs = _parse(PRILOG_13)
        self.assertEqual(len(_flagged(recs)), 7)

    def test_both_panels_of_the_page_are_read(self):
        """The right-hand column's three are found only because the block is
        opened again for each panel: the rows are walked panel by panel, so
        panel 1 arrives at the footnote's first line long after panel 0 has
        left it, and a block held across the two would already be closed.
        """
        flagged = _flagged(_parse(PRILOG_13))
        self.assertEqual(sorted({r.panel for r in flagged}), [0, 1])
        self.assertEqual(sorted(r.serial for r in flagged), [1, 2, 3, 4, 5, 6, 7])

    def test_the_column_captions_are_not_part_of_the_heading(self):
        """The heading runs down to the last colon and stops.

        Between this footnote's sentence and its first row stand the pair of
        captions the table repeats over each panel, "vratili se / godina".
        """
        for r in _flagged(_parse(PRILOG_13)):
            self.assertEqual(
                r.list_context,
                "Iz logora su se vratili, o d n o s n o pre\u017eiveli slede\u010di "
                "me\u0161tani Molovina:")

    def test_the_row_that_resumes_the_victim_numbering_is_not_flagged(self):
        recs = _parse(PRILOG_13)
        for r in recs:
            if r.serial and r.serial >= 49:
                self.assertNotIn("survivor_footnote", r.flags, r.row_raw)


class ARestartAloneIsNotAFootnote(unittest.TestCase):
    """The condition that keeps volume III's Br. 190 out.

    That document is a daily headcount whose arrivals, releases and deaths are
    three sub-lists each restarting at 1 under a footnote marker, and every one
    of the three would have been read as a survivor footnote on the numbering
    alone.  The sentence over the rows is what tells them apart, and none of
    Br. 190's says anybody survived.
    """

    LIST = [
        "3. Gavrili\u0107 Milan            Zagreb                1942.",
        "4. Gavrili\u0107 Ana              Zagreb                1942.",
        "5. Bulj Dragan               Sisak                 1942.",
        "6. Bulj Marija               Sisak                 1942.",
        "",
        "     1",
        "       Stanje na dan 14. IV 1942. godine:",
        "",
        "1. \u0110uri\u010devi\u0107 Jovan           Banja Luka            1942.",
        "2. \u0110uri\u010devi\u0107 Stana           Banja Luka            1942.",
        "3. \u0110uri\u010devi\u0107 Mile            Banja Luka            1942.",
    ]

    def test_nothing_is_flagged(self):
        self.assertEqual(_flagged(_parse(self.LIST)), [])


if __name__ == "__main__":                                # pragma: no cover
    unittest.main()
