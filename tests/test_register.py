# -*- coding: utf-8 -*-
"""Reading the printed name index at the back of Miletić's volume III.

:mod:`acquire.miletic.register` recovers a three-column index from a layout
dump.  Nothing in the linkage depends on it; what depends on it is the recall
estimate, and a recall estimate is worth exactly as much as the inventory it is
measured against.  Two kinds of error would spoil it silently rather than
loudly, and both are pinned here:

  * an entry read but stripped of its page numbers, which makes a name that
    the parse *did* find look unlocatable, and
  * a page citation invented out of a number that was never a page -- a
    running head, or a "range" that is really OCR damage -- which sends the
    estimate looking for a name on a page it was never on.

The module's own regression is pinned too: the cell pattern once carried a
look-behind requiring three spaces before a fragment, which discarded every
wrapped continuation set fewer than three columns in.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import unittest

from acquire.miletic import register as R


class Sections(unittest.TestCase):
    """Finding the three parts, and knowing where the last one stops."""

    #: A miniature of the printed arrangement: three headed parts followed by
    #: the errata, one page each, in the shape ``split_pages`` delivers them.
    PAGES = [
        "                 REGISTAR LI\u010cNIH IMENA\n"
        "                        Knjiga I\n"
        "Abazovi\u0107 Rudolf \u2014 122\n",
        "Bakoti\u0107 Ivo \u2014 130\n",
        "                 REGISTAR LI\u010cNIH IMENA\n"
        "                        Knjiga II\n"
        "Abazovi\u0107 \u0160imun \u2014 792\n",
        "                 REGISTAR LI\u010cNIH IMENA\n"
        "                        Knjiga III\n"
        "Cvitkovi\u0107 Dara \u2014 355\n",
        "\u017daneti\u0107 Mile \u2014 30\n",
        "                        ISPRAVKE\n"
        "Strana      Red               Stoji\n",
    ]

    def test_the_three_parts_are_found_with_their_volumes(self):
        got = R.sections(self.PAGES)
        self.assertEqual([(v, a) for v, a, _ in got],
                         [("I", 1), ("II", 3), ("III", 4)])

    def test_a_part_runs_up_to_the_next_heading(self):
        """Part I is two pages, not one: the index continues under the
        heading and onto the page after it."""
        self.assertEqual(R.sections(self.PAGES)[0], ("I", 1, 2))

    def test_the_last_part_stops_before_the_errata(self):
        """Nothing pins a page number here.  The index ends at the next
        page-opening heading set in capitals, which in this volume is
        ISPRAVKE; a pinned page would break on the next re-extraction."""
        self.assertEqual(R.sections(self.PAGES)[-1], ("III", 4, 5))

    def test_the_last_part_runs_to_the_end_when_nothing_follows_it(self):
        self.assertEqual(R.sections(self.PAGES[:5])[-1], ("III", 4, 5))

    def test_a_heading_without_a_readable_volume_line_is_recorded_not_guessed(self):
        """An entry whose pages point at an unknown volume is worse than no
        entry, so the volume is left as None for the report to raise rather
        than inherited from the part before."""
        pages = ["REGISTAR LI\u010cNIH IMENA\nKnj1ga 1\nAbazovi\u0107 Rudolf \u2014 122\n"]
        self.assertEqual(R.sections(pages)[0][0], None)

    def test_a_mention_inside_the_index_is_not_a_new_part(self):
        """The heading has to open its page and be followed by a volume line;
        a name that happens to be shouted in the OCR is not a part."""
        pages = ["Abazovi\u0107 Rudolf \u2014 122\nREGISTAR LI\u010cNIH IMENA\nKnjiga I\n"]
        self.assertEqual(R.sections(pages), [])


class Columns(unittest.TestCase):
    """Which of the three printed columns a fragment belongs to."""

    def test_the_cuts_sit_in_the_gutters(self):
        for offset, column in ((0, 0), (24, 0), (25, 1), (29, 1), (52, 1),
                               (53, 2), (87, 2)):
            with self.subTest(offset=offset):
                self.assertEqual(R._column_of(offset), column)

    def test_a_line_of_three_entries_splits_into_three(self):
        line = ("An\u017eli\u0107 Josip \u2014 197           "
                "Arseni\u0107 M. Davor \u2014 197      "
                "Antunovi\u0107 Teodor \u2014 91")
        self.assertEqual([c for c, _ in R.cells(line, skip_heading=False)],
                         [0, 1, 2])

    def test_two_spaces_inside_an_entry_do_not_split_it(self):
        """The gap around the dash, and after a comma, is two spaces; the
        gutter is more.  A three-space rule is what tells them apart."""
        cell = R.cells("Antoli\u0107 Milo\u0161  \u2014  238, 377", skip_heading=False)
        self.assertEqual(len(cell), 1)


class HeadingAndRunningHead(unittest.TestCase):
    """What is thrown away before the entries are read."""

    def test_the_heading_and_its_volume_line_are_not_entries(self):
        page = ("        REGISTAR LI\u010cNIH IMENA\n"
                "             Knjiga I\n"
                "Abazovi\u0107 Rudolf \u2014 122\n")
        self.assertEqual([f for _, f in R.cells(page, skip_heading=True)],
                         ["Abazovi\u0107 Rudolf \u2014 122"])

    def test_a_bare_page_number_at_the_top_is_not_a_page_citation(self):
        """No index page in this scan has a running head that survived OCR,
        but one that did would be attached to the entry below it as an extra
        page -- a wrong citation, not a missing one."""
        page = "   712\nAbazovi\u0107 Rudolf \u2014 122\n"
        entries = R.entries_from_cells(R.cells(page, skip_heading=False))
        self.assertEqual(R.split_entry(entries[0][1])["pages"], [122])


class RejoiningWrappedEntries(unittest.TestCase):
    """The three rules that turn fragments back into entries."""

    def test_a_continuation_beginning_with_a_digit_joins_the_entry_above(self):
        cells = [(0, "Arseni\u0107 S. Hrvoje \u2014 121,"), (0, "197")]
        self.assertEqual(R.entries_from_cells(cells),
                         [(0, "Arseni\u0107 S. Hrvoje \u2014 121, 197")])

    def test_a_continuation_beginning_with_a_dash_joins_it_too(self):
        """Volume I sets ``Altarac Salamon Kalmoi`` over two lines with its
        only page, ``-62``, alone on the second."""
        cells = [(0, "Altarac Salamon Kalmoi"), (0, "-62")]
        joined = R.entries_from_cells(cells)[0][1]
        self.assertEqual(R.split_entry(joined)["pages"], [62])

    def test_a_word_broken_by_a_hyphen_is_rejoined_without_a_space(self):
        cells = [(0, "Zelenovi\u0107 Jele-"), (0, "na \u2014 355")]
        self.assertEqual(R.entries_from_cells(cells)[0][1],
                         "Zelenovi\u0107 Jelena \u2014 355")

    def test_a_fragment_beginning_with_a_letter_starts_a_new_entry(self):
        cells = [(0, "Abazovi\u0107 Rudolf \u2014 122"), (0, "Abazovi\u0107 Avdo 121, 189")]
        self.assertEqual(len(R.entries_from_cells(cells)), 2)

    def test_the_columns_are_kept_apart(self):
        """Reading straight down the page would splice the foot of column one
        onto the head of column two and lose both entries."""
        cells = [(0, "Abazovi\u0107 Rudolf \u2014 122"), (1, "197"), (2, "Antoli\u0107 \u2014 91")]
        got = R.entries_from_cells(cells)
        self.assertEqual([c for c, _ in got], [0, 1, 2])
        self.assertEqual(got[1][1], "197")

    def test_the_known_residual_failure_is_a_missing_page_not_a_wrong_one(self):
        """An entry wrapping onto a line that begins with a letter is read as
        two entries; the tail keeps the pages and the head keeps none.  That
        is why the report counts entries with no page at all -- it is the
        measurable trace of this, and it must stay visible rather than being
        papered over with a guess about which entry the pages belong to."""
        cells = [(0, "Neki\u0107 Milica (II)"), (0, "Mara \u2014 355")]
        got = R.entries_from_cells(cells)
        self.assertEqual(len(got), 2)
        self.assertEqual(R.split_entry(got[0][1])["pages"], [])


class SplittingAnEntry(unittest.TestCase):
    """Where the name stops and the page list begins."""

    def test_the_ordinary_entry(self):
        got = R.split_entry("Abazovi\u0107 Josip \u2014 121, 138")
        self.assertEqual((got["surname"], got["given_name"], got["pages"]),
                         ("Abazovi\u0107", "Josip", [121, 138]))

    def test_the_name_ends_at_the_first_digit_not_at_the_dash(self):
        """The OCR does not always deliver the dash: ``Abazovi\u0107 Avdo 121, 189``
        is printed with one and extracted without."""
        got = R.split_entry("Abazovi\u0107 Avdo 121, 189")
        self.assertEqual(got["name"], "Abazovi\u0107 Avdo")
        self.assertEqual(got["pages"], [121, 189])

    def test_the_separators_the_scan_produces_are_stripped_from_the_name(self):
        for raw, name in (("Ajti\u0107 Dimitrije \u2022\u2014 91", "Ajti\u0107 Dimitrije"),
                          ("\u0160terbenc dr Albert \u2014 < 122",
                           "\u0160terbenc dr Albert"),
                          ("Mihovili\u0107 Marko.\u2014 887", "Mihovili\u0107 Marko")):
            with self.subTest(raw=raw):
                self.assertEqual(R.split_entry(raw)["name"], name)

    def test_an_initial_or_a_qualifier_stays_in_the_given_name(self):
        """Only the first token is taken as the surname, because that is what
        the index is alphabetized on; nothing else can be told apart by shape."""
        for raw, surname, given in (
                ("Arseni\u0107 M. Davor \u2014 197", "Arseni\u0107", "M. Davor"),
                ("Gr\u00fcnfeld ing. Armin \u2014 122", "Gr\u00fcnfeld", "ing. Armin"),
                ("Neki\u0107 Milica (IV) \u2014 355", "Neki\u0107", "Milica (IV)")):
            with self.subTest(raw=raw):
                got = R.split_entry(raw)
                self.assertEqual((got["surname"], got["given_name"]),
                                 (surname, given))

    def test_a_one_word_entry_is_all_surname(self):
        got = R.split_entry("Hribar \u2014 1107")
        self.assertEqual((got["surname"], got["given_name"]), ("Hribar", ""))

    def test_a_range_is_expanded_to_every_page_it_covers(self):
        """``1111--1113`` means three pages.  Keeping only the endpoints would
        make the middle page unsearchable."""
        self.assertEqual(R.split_entry("Dabi\u0107 Jakob \u2014 1111\u20141113")["pages"],
                         [1111, 1112, 1113])

    def test_the_dash_between_the_name_and_the_pages_is_not_a_range(self):
        """It is told apart by what precedes it: a letter, not a digit."""
        self.assertEqual(R.split_entry("Dabi\u0107 Jakob \u2014 1111")["pages"], [1111])

    def test_a_backward_or_enormous_range_is_not_expanded(self):
        """OCR damage, not a range.  Both endpoints are kept as citations and
        nothing is invented between them."""
        for raw, pages in (("A B \u2014 500\u2014499", [499, 500]),
                           ("A B \u2014 30\u20144639", [30, 4639])):
            with self.subTest(raw=raw):
                self.assertEqual(R.split_entry(raw)["pages"], pages)

    def test_a_repeated_page_is_cited_once(self):
        self.assertEqual(R.split_entry("A B \u2014 91, 91, 92")["pages"], [91, 92])

    def test_the_entry_is_kept_verbatim(self):
        """The name is a reconstruction; what was printed is not, and a reader
        checking a doubtful split has to be able to see it."""
        raw = "\u0106osi\u0107 vidi Grguri\u0107 Ante"
        self.assertEqual(R.split_entry(raw)["entry"], raw)


class TheLookBehindRegression(unittest.TestCase):
    """The bug the :data:`register.CELL` comment records.

    An earlier pattern required three spaces *before* a fragment as well as
    after it, which threw away every wrapped continuation set fewer than three
    columns in -- and a thrown-away continuation is a page number that never
    reaches the index.
    """

    def test_a_continuation_indented_by_two_is_still_read(self):
        self.assertEqual([f for _, f in R.cells("  362, 421", skip_heading=False)],
                         ["362, 421"])

    def test_a_fragment_flush_with_the_column_edge_is_still_read(self):
        """A continuation set flush left, with no gap in front of it at all.
        It is taken on a second line because a bare number on a page's *first*
        line is a running head, and is dropped for that reason."""
        page = "Abazovi\u0107 Rudolf \u2014 121,\n197\n"
        self.assertEqual([f for _, f in R.cells(page, skip_heading=False)],
                         ["Abazovi\u0107 Rudolf \u2014 121,", "197"])


if __name__ == "__main__":
    unittest.main()
