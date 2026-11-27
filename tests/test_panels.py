# -*- coding: utf-8 -*-
"""Two lists printed side by side, and the one number they need not carry.

A panel boundary is the difference between reading a page and inventing people
from it.  Where two nominal lists are set in parallel columns and the boundary
is missed, every printed line is read as one row, so the surname comes from the
person on the left and the given name from the person on the right: volume I's
Br. 7 sets twenty Jews beside thirty Serbs, and unsplit it yielded twenty-six
records, none of whom existed, in place of the fifty who did.

:func:`tables.detect_panels` finds the numbered case from the running index.
The cases below are for the second test, :func:`tables._name_panels`, which
finds the *unnumbered* case from the names -- and, just as importantly, for the
tables it must leave whole.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import unittest

from linkkit import tables


def panels(lines):
    return tables.detect_panels([tables.tokenize(l) for l in lines])


# Volume I, Br. 7, as the scan sets it out: no running number anywhere, and
# nothing on the page but two columns of complete names.  The layout is the
# page's; the names are constructed.
BR_7 = [
    " Arnold Marko                        Avramić Svetozar",
    "Dr Ljudevit Dörfler                  Đekić Vladimir",
    "Makso Dörfler                        Babrić Gojko",
    "Milan Ehrenhalter                    Bakula Milić",
    "Fleiner Izidor                       Cetina Nikola",
    "Fleiner Josip                        Crnobrk Branko",
    "Fleiner dr. Zlatko                   Kežić Dušan",
    "Hirt Branko                          Gulić Adam",
    "Lindmayer Jakob                      Kurić Dragan",
    "Mayr Benjamin                        Krajinović Ljuban",
    "Pleško Oto                           Lekić Borislav",
    "Popper dr. Rudolf                    Mendić Jovo",
]


class AnUnnumberedPageOfTwoNameColumns(unittest.TestCase):
    """The five documents the second test was written for."""

    def test_the_two_columns_are_reported_as_two_panels(self):
        spans = panels(BR_7)
        self.assertEqual(2, len(spans))

    def test_the_boundary_leaves_each_name_whole(self):
        """A midpoint would cut "Lindmayer Jakob" from "Kurić Dragan" in the
        wrong place; the boundary sits just left of the right-hand column."""
        (lo1, hi1), (lo2, hi2) = panels(BR_7)
        self.assertEqual(0, lo1)
        self.assertTrue(hi1 <= 37 and lo2 <= 37,
                        "the right-hand column starts at character 37")
        self.assertTrue(hi1 > 20, "the left-hand names run past character 20")


class TheTablesItMustNotCutInHalf(unittest.TestCase):
    """Every column has to be a column of complete names, or the page is one
    table.  These are the shapes that rule."""

    def test_a_roster_with_any_other_field_is_left_whole(self):
        """Volume III's rosters print a year and a place beside the name.  A
        year column is not a name column, so the page is not split."""
        lines = ["Ivošević Zlata       1918    Sarajevo",
                 "Kalinić Bosiljka     1910    Banjaluka",
                 "Vitezić Jela         1922    Sarajevo",
                 "Simunić Slava        1909    Osijek",
                 "Kosovac Ljubica      1914    Topusko",
                 "Gvozdenac Draga      1917    Brdo",
                 "Vidoni Cecilija      1905    Osijek",
                 "Strauss Ružica       1913    Bankovci",
                 "Mikulić Paulina      1906    Topusko",
                 "Krivokapić Slavica   1920    Banjaluka"]
        self.assertEqual(1, len(panels(lines)))

    def test_a_surname_and_given_name_set_in_two_columns_is_one_table(self):
        """The case the rule could most easily have destroyed.  A column of
        bare given names is a single capitalized word, which types as a place
        and not as a name, so the two columns are not two panels."""
        lines = ["Abazi             Albert",
                 "Alagić            Haim",
                 "Bašić             Nisim",
                 "Dabić             Santo",
                 "Fabijan           Jakob",
                 "Kalaba            Isak",
                 "Lelas             Mamo",
                 "Mrkonja           David",
                 "Petrak            Rafael",
                 "Sertić            Jozef"]
        self.assertEqual(1, len(panels(lines)))

    def test_two_name_columns_printed_close_together_are_one_row(self):
        """A name and a father's name a few characters apart are two fields of
        one line, not two sub-tables: panels are physically separate."""
        lines = [l.replace(" " * 21, "  ") for l in
                 ["Arnold Marko" + " " * 21 + "Avramić Svetozar"] * 12]
        self.assertEqual(1, len(panels(lines)))


class TheNumberedCaseIsUnchanged(unittest.TestCase):
    """The running index remains the primary evidence; the name test is only
    consulted where it finds nothing."""

    def test_a_page_with_two_running_indexes_still_splits_on_them(self):
        lines = ["%2d.  Abazić S. Albert   572      %2d.  Dabić M. Santo   466"
                 % (i, i + 15) for i in range(1, 16)]
        self.assertEqual(2, len(panels(lines)))

    def test_a_single_numbered_roster_is_one_panel(self):
        lines = ["%2d.  Abazić S. Albert   572" % i for i in range(1, 16)]
        self.assertEqual(1, len(panels(lines)))


class TheLastPageOfATwoColumnTable(unittest.TestCase):
    """A table does not stop being two columns because its last page is short.

    Panels are found page by page, and the evidence a page must supply is
    :data:`tables.PANEL_MIN_ROWS` rows.  That bar is right for a page asked in
    isolation and wrong for the last page of a table whose earlier pages have
    already answered the question, and the last page of a table is exactly what
    tends to be short.  Seven documents in the corpus have pages that disagree
    about the panel count and in every one of the seven it is the short page
    that disagrees; five of them were losing people to it -- volume I's Br. 7
    and Br. 145, volume II's Br. 293 and Br. 351, volume III's Br. 90 -- and
    twenty-one people came back when the bar was relaxed for them.

    :func:`linkkit.listparse.parse_document` does the relaxing, because only it
    knows what the document's other pages found.  What is tested here is the
    two properties that make that safe: the lower bar finds the split on a page
    of three or four rows, and it is still a bar -- it does not split a page
    that has no second column.
    """

    #: Volume II's Br. 293, the six rows of roster left over for its last page
    #: (the layout and OCR damage are the page's; the names are constructed).
    BR_293_LAST = [
        "  Katica SRDAR                                Mira GRDlC (crna)",
        "  Ankica PAVLIN, sestra pok. Tome             Bara ClPAN (seljakinja",
        "  Zorka CIGLAR                                uhapšena u veljači)",
        "  Marija FRKAS                                Anica ZlVANOVIĆ",
        "  Zlatko BREZAR, profesor                     Jagoda MRAK, Gradiška",
        "  Stjepan KOLAR, adv. pripravnik              Žarko MANOJLOVIĆ",
    ]

    def test_six_rows_are_too_few_at_the_full_bar(self):
        """The defect, stated as the parser saw it.  Unsplit, each printed line
        was one record: "Katica SRDAR Mira GRDlC" was filed under the
        surname of the woman on the right, and the woman on the left was lost.
        """
        self.assertEqual(1, len(panels(self.BR_293_LAST)))

    def test_the_same_six_rows_split_at_the_continued_bar(self):
        spans = tables.detect_panels(
            [tables.tokenize(l) for l in self.BR_293_LAST],
            min_rows=tables.PANEL_MIN_ROWS_CONTINUED)
        self.assertEqual(2, len(spans))
        (_, hi1), (lo2, _) = spans
        self.assertTrue(hi1 <= 46 and lo2 <= 46,
                        "the right-hand column starts at character 46")
        self.assertTrue(hi1 > 31,
                        "'Ankica PAVLIN, sestra pok. Tome' must stay whole")

    def test_the_boundary_is_read_off_the_short_page_itself(self):
        """Not carried over from the page that proved the split, which is what
        makes this safe.  Volume III's Br. 90 sets its boundary at column 52 on
        the short page and at column 33 on the page that proved it; carrying 33
        onto the short page would move the left-hand man's camp registration
        number onto the right-hand man.
        """
        # The four cells stand at characters 4, 46, 56 and 94, which is where
        # Br. 90 prints them, and the registration numbers are the ones it
        # prints: a camp number is issued once and does not count upward, which
        # is why its column is not mistaken for the second panel's index.
        def line(i, left_no, right_no):
            out = " " * 4 + "%d. Abazić S. Albert" % i
            out += " " * (46 - len(out)) + str(left_no)
            out += " " * (56 - len(out)) + "%d. Kabalin A. Leon" % (i + 4)
            return out + " " * (94 - len(out)) + str(right_no)

        rows = [tables.tokenize(line(i, lo, hi)) for i, lo, hi in
                ((1, 572, 511), (2, 643, 636), (3, 512, 569), (4, 513, 567))]
        spans = tables.detect_panels(
            rows, min_rows=tables.PANEL_MIN_ROWS_CONTINUED)
        self.assertEqual(2, len(spans))
        (_, hi1), _ = spans
        self.assertTrue(46 < hi1 <= 56,
                        "572 belongs to Abazić, so the boundary is right of it")

    def test_the_lower_bar_is_still_a_bar(self):
        """A short page with one column of names is not split by the relaxed
        reading either.  This is what keeps volume II's Br. 293 from cutting up
        its own letter: the date line, the officers named in the body and the
        caption under the facsimile all stay whole.
        """
        for lines in (["  Katica SRDAR", "  Zorka CIGLAR", "  Marija FRKAS"],
                      ["             Nadsatnika          MATANlC Berislava",
                       "             Satnika             MILAKOVlC Vladimira",
                       "             Narednika           MARKOTlC Ivana i"]):
            with self.subTest(lines=lines[0]):
                self.assertEqual(1, len(tables.detect_panels(
                    [tables.tokenize(l) for l in lines],
                    min_rows=tables.PANEL_MIN_ROWS_CONTINUED)))

    def test_the_relaxed_bar_is_the_support_a_column_already_needs(self):
        """Three is not a free parameter: it is what `_cluster_positions` asks
        for before it will call a run of cells a column.  Below three there is
        no column to find a boundary in, so the two must agree."""
        self.assertEqual(3, tables.PANEL_MIN_ROWS_CONTINUED)
        self.assertEqual(8, tables.PANEL_MIN_ROWS)
        self.assertEqual(
            2, len(tables._cluster_positions(
                [tables.tokenize(l) for l in self.BR_293_LAST[:3]],
                tol=5, min_support=tables.PANEL_MIN_ROWS_CONTINUED)))


if __name__ == "__main__":
    unittest.main()
