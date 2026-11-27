# -*- coding: utf-8 -*-
"""Reading a table's own printed column captions.

Two hundred of the Miletić rosters print no header and are parsed entirely by
voting over the shape of their cells.  Thirty-one print one, and where they do
it is the only statement the document makes about what each column holds --
which of two name columns is the father's, whether a place is where the person
was born or where they last lived, whether a column of two-digit numbers is an
age or a year.  No vote over cell shapes can answer any of those.

The cases here are the pages the rules were written against, named by volume
and document number so that a failure can be taken back to a scan.  They fall
into three groups: reading a caption line into cells, turning captions into
column types, and the guard that makes a caption fall when the column beneath
it says something else.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import unittest
from types import SimpleNamespace

from linkkit import listparse, tables


class ACaptionLineIsSplitLikeADataRow(unittest.TestCase):
    """:func:`tables.tokenize_caption`, and the one thing it does differently."""

    def texts(self, line):
        return [c.text for c in tables.tokenize_caption(line)]

    def test_a_caption_broken_by_wide_word_spacing_is_put_back_together(self):
        """Volume III, Br. 21: "Ime   i   prezime" is one heading, not three.

        Split as a data row it becomes three cells, two of which are then
        assigned to the column to its right -- which is how the roster's
        "Mjesto" column came to be declared a name column and its ages a year
        of birth.
        """
        self.assertEqual(
            ["Red.", "Ime i prezime", "Mjesto", "God.", "Spol", "O p a s k a"],
            self.texts("Red.          Ime   i   prezime           Mjesto"
                       "     God.     Spol          O p a s k a"))

    def test_two_headings_a_few_spaces_apart_stay_two_headings(self):
        """Volume I, Br. 223 sets "Ime i prezime" and "Vjera" three spaces apart.

        This is why the conjunction is the rule and a wider gap is not: no
        single gap reads both this line and the one above.
        """
        self.assertEqual(["Ime i prezime", "Vjera", "odakle je", "Opazka"],
                         self.texts("             Ime i prezime   Vjera"
                                    "                           odakle je         Opazka"))

    def test_nothing_else_about_the_line_is_touched(self):
        self.assertEqual(["Ime d prezime", "Odakle", "Zanimanje"],
                         self.texts("Ime d prezime                           "
                                    "Odakle                  Zanimanje"))


class WhatACaptionSaysTheColumnHolds(unittest.TestCase):
    """:func:`tables.header_types`: captions in, one type per column out."""

    def types(self, *rows, n_cols=None):
        rows = [dict(enumerate(r)) for r in rows]
        return tables.header_types(rows, n_cols or max(len(r) for r in rows))

    def test_the_ordering_of_the_rules_is_what_reads_the_overlaps(self):
        """Each of these contains a word an earlier rule would have claimed.

        "Ime oca i majke" contains "Ime"; "Godina rođenja" contains "rođenja";
        "Matič. broj" and "Kuće broj" both end in "broj".  Read in any other
        order they come out as a name, a birth place and two running numbers.
        """
        self.assertEqual(
            ["name", "father", "year", "regno", "other", "serial"],
            self.types(["Prezime i ime", "Ime oca i majke", "Godina ro\u0111enja",
                        "Mati\u010d. broj", "Ku\u0107e broj", "Red. br."]))

    def test_a_birth_place_and_a_last_residence_are_told_apart(self):
        """The distinction the vote cannot make: both columns hold place names."""
        self.assertEqual(["place", "origin"],
                         self.types(["Rodno mjesto", "Zadnji boravak"]))
        self.assertEqual(["place", "origin"],
                         self.types(["Mjesto ro\u0111enja", "Iz mjesta"]))

    def test_a_caption_set_over_two_lines_is_read_from_either_line(self):
        """Volume III, Br. 35 sets "Tek./broj" and "Rodno mjesto/zavičajnost"."""
        self.assertEqual(["serial", "year", "place"],
                         self.types(["Tek.", "Dan, mjes.", "Rodno mjesto"],
                                    ["broj", "god. rod.", "zavi\u010dajnost"]))

    def test_a_letter_spaced_caption_is_closed_up_first(self):
        self.assertEqual(["other"], self.types(["O p a s k a"]))

    def test_a_caption_with_no_rule_leaves_the_column_to_the_vote(self):
        self.assertEqual([None], self.types(["Grupa"]))

    def test_a_mothers_name_is_dropped_rather_than_filed_as_a_fathers(self):
        """There is no field for it, and "father" is the nearest wrong answer."""
        self.assertEqual(["other"], self.types(["Ime majke"]))

    def test_two_running_numbers_mean_the_header_spans_two_tables(self):
        """Volume III, Br. 90 prints its table twice side by side.

        When the panel split misses, one header runs across both halves and
        both say "Prezime i ime"; read as one row, one of the two people on the
        line is lost.  Nothing is declared and the vote handles the page.
        """
        self.assertEqual(
            [None] * 4,
            self.types(["Red. br.", "Prezime i ime", "Redni broj", "Prezime i ime"]))


class ACaptionFallsWhenItsColumnContradictsIt(unittest.TestCase):
    """:func:`tables._caption_stands`, the guard on a misplaced caption.

    A header set over several lines, or a header the scan has shifted, comes to
    rest over the wrong column, and the caption is then a confident statement
    about a column it does not label.  The test is one-sided: a caption falls
    only when the column positively contradicts it.
    """

    def column(self, *values):
        return [{0: v} for v in values]

    def test_a_year_caption_over_a_column_of_ages_falls(self):
        """Volume I, Br. 157: "Godina ... starosti" lands over the ages."""
        self.assertFalse(tables._caption_stands(
            self.column("31 g.", "28", "44", "19"), 0, "year"))

    def test_a_year_caption_over_a_column_of_years_stands(self):
        self.assertTrue(tables._caption_stands(
            self.column("1901.", "1888", "1913. g."), 0, "year"))

    def test_a_place_caption_over_a_column_of_figures_falls(self):
        """Volume I, Br. 223: "odakle je" lands over the ages."""
        self.assertFalse(tables._caption_stands(
            self.column("65", "18", "40", "27"), 0, "origin"))

    def test_a_nationality_caption_over_a_column_that_never_repeats_falls(self):
        """Volume III, Prilog 2: the remarks column comes to rest under "Narod.".

        A nationality is drawn from a vocabulary of two or three words.  A
        column of dates and one-off remarks is not one however it is captioned,
        and taking it would have stated a nationality for fifty-eight people
        that the page does not.
        """
        self.assertFalse(tables._caption_stands(
            self.column("12. XII 1943", "Umro u Splitu", "31.1 Jaroslav",
                        "Dugogodi\u0161nji pre-", "11.3.44 Jasenovac", "batinanja",
                        "12. X 1943", "Krapina"), 0, "nationality"))

    def test_a_nationality_caption_over_a_column_that_repeats_stands(self):
        self.assertTrue(tables._caption_stands(
            self.column("srpska", "srpska", "srpska", "hrv."), 0, "nationality"))

    def test_a_column_that_states_nothing_leaves_its_caption_standing(self):
        """Whole columns of these tables are repeat marks and nothing else."""
        self.assertTrue(tables._caption_stands(
            self.column("\u201e", "\u201e", "", "\u00bb"), 0, "year"))


class ADeclaredTypeOutranksTheVote(unittest.TestCase):
    """:func:`tables.type_columns` with a declaration, and its repairs."""

    def test_the_caption_wins_where_the_vote_would_have_said_otherwise(self):
        """A column of two-digit numbers is voted a number of some kind.

        Which kind is a guess -- one cell cannot tell an age from a running
        number from a registration number -- and the caption is not.
        """
        table = [{0: "1", 1: "31"}, {0: "2", 1: "28"}, {0: "3", 1: "44"}]
        self.assertEqual(["serial", "regno"], tables.type_columns(table, 2))
        self.assertEqual(["serial", "age"],
                         tables.type_columns(table, 2, ["serial", "age"]))

    def test_a_declared_column_is_left_alone_by_the_repair_rules(self):
        """The second running number is normally demoted; a declared one is not."""
        table = [{0: "1", 1: "101"}, {0: "2", 1: "102"}, {0: "3", 1: "103"}]
        self.assertEqual(["serial", "regno"],
                         tables.type_columns(table, 2, [None, "regno"]))


class ACellInAPlaceColumnStillHasToLookLikeAPlace(unittest.TestCase):
    """:func:`tables.looks_like_place`, the validity test the place fields lacked.

    Typing a column, by vote or by caption, says nothing about any individual
    cell of it, and the two place fields were the only typed fields with no
    test of their own.  The values below are the ones the export actually
    carried: 82 birth places and 214 last residences that were not places.
    """

    def test_the_repeat_mark_debris_that_was_being_stored_as_a_place(self):
        for cell in ("tt", "i\u00bb", "\u00bb>", "\u2014 \u201e \u2014", "11", "St", "JI",
                     "ff", "\u2014\u201e\u2014", "$9", "~~ li", "\u00b0 Ii", "..."):
            with self.subTest(cell=cell):
                self.assertFalse(tables.looks_like_place(cell), cell)

    def test_a_lower_case_occupation_one_column_too_far_left(self):
        """Volume III, Br. 35 sets these under "Zadnji boravak"."""
        for cell in ("kroja\u010d", "postolar", "\u0111ak", "agronom", "kovinotokar"):
            with self.subTest(cell=cell):
                self.assertFalse(tables.looks_like_place(cell), cell)

    def test_the_short_real_places_a_length_rule_would_have_lost(self):
        for cell in ("Bar", "Be\u010d", "Fo\u010da", "Pale", "Zgb.", "Wien", "Trst",
                     "Doboj", "Klju\u010d", "Zid.", "Maja"):
            with self.subTest(cell=cell):
                self.assertTrue(tables.looks_like_place(cell), cell)

    def test_the_three_values_that_an_anchored_rule_destroyed(self):
        """Why this is a search and not :data:`tables._NAMEISH`.

        Anchoring the pattern cleared two more cells and took these with them:
        the leader dots that ran to the column, and the slash of *na*.
        """
        for cell in (". . . Daruvar", "Brodn/S", "Hum n/Sutli Zagreb"):
            with self.subTest(cell=cell):
                self.assertTrue(tables.looks_like_place(cell), cell)

    def test_a_blank_cell_states_no_place(self):
        self.assertFalse(tables.looks_like_place(""))
        self.assertFalse(tables.looks_like_place(None))


class APlaceColumnLeftOfTheNameIsNotABirthPlace(unittest.TestCase):
    """The shape test above passes and the value is still not a birth place.

    A birth place is printed *after* the name.  Every list in these volumes
    sets the line as running number, then name, then the particulars, and
    nothing is set before the name but the number that counts the lines and
    the mark that repeats the one above.  A lone capitalized word standing to
    the left of the name is therefore something else -- and it is shaped
    exactly like a place, so :func:`tables.looks_like_place` passes it and the
    column vote calls the column ``place``.  Neither can see where on the line
    the cell was set; :func:`listparse._stands_left_of_the_name` is what asks.

    Two documents in the corpus print that shape, thirty-eight rows between
    them, and not one of the thirty-eight states a place.  Volume II's Br. 293
    is a letter whose body lists the officers the partisans offered in
    exchange, each man's rank set in the genitive against his name; volume
    III's Br. 205 is a daily strength return that counts women by religion and
    sets *Rimokatolici*, *Grkokatolici* and *Muslimani* in the same position.

    The value is withheld and flagged rather than guessed at, and the column is
    **not** retyped, which is the whole of the difference between this rule and
    the one it replaced.  Retyping changes which cells the row builder reads
    and so which rows survive: demoting the column in Br. 205 admits fourteen
    rows of a statistical table as people, which is a worse fabrication than
    the one it cures.  Refusing the field leaves every other decision about the
    row exactly as it was -- in Br. 205 that means the document stays out of
    the corpus, as it already does.

    The excerpt below is eight rows because :func:`tables.detect_panels` asks
    for eight before it will call a run of lines a panel at all: a four-, five-
    or six-row fixture yields no layout, so it would pass every assertion here
    without a ``place`` column ever having been typed.  Br. 293 itself prints
    only four rows that carry a rank, and finds its columns because the rest of
    the page is a list too; quoting those four alone reproduces the wording and
    not the structure, which is the half that is under test.  So the excerpt
    regularizes the page instead: a rank in the genitive governs the names set
    under it, and here each governed name is written out against its own rank,
    which states what the page states and gives the eight aligned rows the
    detector needs.  The column gaps are the printed ones, widened to a fixed
    stop so the alignment does not depend on the scan.
    """

    #: Br. 293's officers, each against the rank that governs him on the page
    #: (ranks and layout as printed; the names are constructed).
    ROWS = [
        ("Nadsatnika", "MATANlC", "Berislava"),
        ("Nadsatnika", "BEGIO", "Iva"),
        ("Satnika", "MILAKOVlC", "Vladimira"),
        ("Satnika", "KUFRINlC", "Josipa"),
        ("Nadporu\u010dnika", "GALOVlC", "Rudolfa"),
        ("Nadporu\u010dnika", "BOTRlC", "Antuna"),
        ("Nadporu\u010dnika", "STAMBlC", "Kruna"),
        ("Poru\u010dnika", "SOKOLlC", "Branka"),
    ]

    LINES = ["     %-16s%s %s" % row for row in ROWS]

    #: The same eight men with the same eight cells in the other order: a real
    #: place of birth, set where a roster sets it.  Nothing but the position
    #: differs, which is what makes it the control.
    MIRRORED = [
        "     %s %-18s%s" % (surname, given, place)
        for (_, surname, given), place in
        zip(ROWS, ["Zagreb", "Sisak", "Karlovac", "Osijek", "Vara\u017edin",
                   "Bjelovar", "Split", "Rijeka"])
    ]

    def _parse(self, lines=None):
        lines = self.LINES if lines is None else lines
        book = SimpleNamespace(id="knjiga2", volume="II")
        seg = SimpleNamespace(key="main-293", number="293", series="main",
                              chapter="", title="Izve\u0161taj o pregovorima sa "
                              "partizanskim predstavnicima o razmeni "
                              "zarobljenika", printed_page=670,
                              signature="Arhiv VII", start_pdf_page=1)
        return listparse.parse_document(book, seg, lines, [len(lines)])

    def test_the_excerpt_reproduces_the_documents_own_columns(self):
        """Asserted first, because everything below is about what the parser
        does with a ``place`` column standing left of a ``name`` column, and a
        fixture that failed to produce one would pass every other test here
        while testing nothing."""
        _, report = self._parse()
        self.assertEqual([b["types"] for b in report["layout"]],
                         [["place", "name"]])

    def test_no_officer_is_given_his_rank_as_a_place_of_birth(self):
        people, _ = self._parse()
        self.assertEqual(len(people), len(self.ROWS))
        for p in people:
            with self.subTest(name=p.surname):
                self.assertIsNone(p.birth_place)

    def test_the_names_themselves_are_read_exactly_as_before(self):
        """The rule touches one field.  Nothing about how the row was read,
        split or kept may move with it."""
        people, _ = self._parse()
        self.assertEqual([(p.surname, p.given_name) for p in people],
                         [(surname, given) for _, surname, given in self.ROWS])

    def test_the_withheld_value_is_declared(self):
        people, _ = self._parse()
        for p in people:
            with self.subTest(name=p.surname):
                self.assertIn("place_column_left_of_the_name", p.flags)

    def test_the_printed_line_still_carries_the_rank(self):
        """Withholding a field never loses what the page printed."""
        people, _ = self._parse()
        self.assertEqual([p.row_raw.split()[0] for p in people],
                         [rank for rank, _, _ in self.ROWS])

    def test_the_same_cells_in_the_other_order_are_read_as_places(self):
        """The control, and the reason the test is on position and not on the
        value: eight rows that differ from the eight above only in where the
        lone capitalized word was set keep every one of their places, and none
        of them is flagged."""
        people, report = self._parse(self.MIRRORED)
        self.assertEqual([b["types"] for b in report["layout"]],
                         [["name", "place"]])
        self.assertEqual([p.birth_place for p in people],
                         ["Zagreb", "Sisak", "Karlovac", "Osijek",
                          "Vara\u017edin", "Bjelovar", "Split", "Rijeka"])
        for p in people:
            with self.subTest(name=p.surname):
                self.assertNotIn("place_column_left_of_the_name", p.flags)

    def test_a_place_printed_after_the_name_is_untouched(self):
        """The same statement asked of the helper directly, for the column
        orders the corpus prints that the two fixtures above do not."""
        self.assertTrue(
            listparse._stands_left_of_the_name(["place", "name"], "place"))
        self.assertFalse(
            listparse._stands_left_of_the_name(["name", "place"], "place"))
        self.assertFalse(
            listparse._stands_left_of_the_name(["serial", "name", "place"],
                                               "place"))

    def test_a_row_that_prints_only_one_of_the_two_is_not_asked(self):
        """False is the honest answer where the row states no name: there is
        nothing for the value to stand before or after."""
        self.assertFalse(listparse._stands_left_of_the_name(["place"], "place"))
        self.assertFalse(listparse._stands_left_of_the_name(["name"], "place"))
        self.assertFalse(listparse._stands_left_of_the_name(None, "place"))
        self.assertFalse(listparse._stands_left_of_the_name([], "place"))


class ACellInAnOccupationColumnStillHasToLookLikeATrade(unittest.TestCase):
    """:func:`tables.looks_like_occupation`, the last column to get the test.

    It was the one that needed it most.  ``cell_type`` sends every unplaced
    lower-case cell to ``occupation``, so the type is a catch-all rather than a
    recognized shape, and a column carried by a couple of votes hands that
    catch-all to every cell beneath it.  276 of the corpus's 1,174 stated trades
    were not trades.
    """

    def test_volume_iis_br_355_which_is_the_case_the_test_was_written_for(self):
        """The compositor set *grupa III.* once and a repeat mark under it; the
        scan turned two of those marks into a lower-case ``n``, and two votes
        for the catch-all beat the one vote for ``group``.  Fifty-eight men were
        exported with the trade *grupa III.*"""
        self.assertFalse(tables.looks_like_occupation("grupa III."))
        self.assertEqual(tables.cell_type("grupa III."), "group")

    def test_the_scanner_debris_a_column_vote_handed_a_trade_to(self):
        for cell in ("...", "\u201e VI.", "C", "M", "D", "' I.", "\u2014 \u201e \u2014",
                     "\u2022. \u2022", "1\u00bb", "\u00ab t", "(?)", "\u00bb>", "If"):
            with self.subTest(cell=cell):
                self.assertFalse(tables.looks_like_occupation(cell), cell)

    def test_the_repeat_marks_that_are_a_lower_case_letter_or_two(self):
        """These are the ones the type test alone cannot see: a lower-case cell
        is what ``cell_type`` calls an occupation, so ``c`` and ``n`` and ``li``
        arrived as trades for 65 people.  The length floor is what stops them,
        and ``đak`` is what it is set against."""
        for cell in ("c", "n", "li", "ff", "ti", "u", "i\u00bb", "t>", "a", "ft", "f>"):
            with self.subTest(cell=cell):
                self.assertFalse(tables.looks_like_occupation(cell), cell)
        self.assertTrue(tables.looks_like_occupation("\u0111ak"))

    def test_the_neighboring_fields_a_shifted_column_put_here(self):
        """Volume I's Br. 048 puts a place in it, Br. 223 a patronymic --
        neither is a trade, and both would have been exported as one."""
        for cell in ("Jas.", "Zgb", "Mitrovica", "Peru\u0161i\u0107", "Maglaj",
                     "Lukin", "Spasoje", "Save", "Jure", "katolik", "11"):
            with self.subTest(cell=cell):
                self.assertFalse(tables.looks_like_occupation(cell), cell)

    def test_the_trades_these_volumes_really_print(self):
        for cell in ("trgovac", "priv. \u010dinovnik", "doma\u0107ica", "kroja\u010d",
                     "postolar", "\u0111ak", "agronom", "kovinotokar", "ratar",
                     "zidar", "bez zanimanja", "u\u010denik"):
            with self.subTest(cell=cell):
                self.assertTrue(tables.looks_like_occupation(cell), cell)

    def test_a_trade_this_study_has_never_heard_of_still_passes(self):
        """Why the catch-all is kept rather than replaced by a vocabulary: the
        test refuses cells that read as something *else*, never cells it merely
        fails to recognize, so no closed list of trades has to be maintained
        and no unfamiliar one is silently dropped."""
        for cell in ("pu\u0161kar", "sedlarski pomo\u0107nik", "gruntovni\u010dar",
                     "abadzija", "\u0107ilimarka"):
            with self.subTest(cell=cell):
                self.assertTrue(tables.looks_like_occupation(cell), cell)

    def test_the_eleven_real_occupations_this_costs(self):
        """Stated rather than hidden.  Every one is withheld for something
        printed in front of the word or over its first letter -- a capital, an
        editorial bracket, a leader glyph the scan glued on, or a break
        mid-word -- and each is the price of the 253 correct rejections beside
        them.  The withheld value is still in ``row_raw``."""
        for cell in ("Priv. \u010din.", "Ak. slik.", "Mg. ph.", "U\u010denica",
                     "[priv.] \u010dinovnik", "\u00bbbrija\u010d", "\u2014 fotograf",
                     "\u2014 priv. \u010dinovnik", ". . . dnik", ". . . namje\u0161."):
            with self.subTest(cell=cell):
                self.assertFalse(tables.looks_like_occupation(cell), cell)

    def test_a_blank_cell_states_no_trade(self):
        self.assertFalse(tables.looks_like_occupation(""))
        self.assertFalse(tables.looks_like_occupation("   "))
        self.assertFalse(tables.looks_like_occupation(None))


class Br355EndToEnd(unittest.TestCase):
    """The same case driven through :func:`linkkit.listparse.parse_document`.

    The unit tests above are about one cell.  This is about what the vote does
    with a whole column of them, which is where the damage was: the group
    reaches the record from a column of its own, and the ditto column beside
    it -- the word *grupa*, written once and repeated -- must not arrive as a
    trade for all fifty-eight men.

    The lines are set with the column gaps the edition prints, because
    :func:`tables.tokenize` splits on runs of two or more spaces and a version
    of them squeezed to single spaces would not be seen as rows at all.
    """

    LINES = [
        "  1. Alagi\u0107 Hamdo, Be\u0107ir,               grupa III.",
        "  2. Abaza Albert, Salam ona               \u201e   I.",
        "  3. Abazi Haim, Alberta                   \u201e  II.",
        "  4. Abaza Je\u0161ua, Izaka                    \u201e   IXa",
        "  5. Abaza Leon, Salamona                  \u201e   I.",
        "  6. Abaza Salamon, Izaka                  n   IXb.",
        "  7. Abaza Santo, Izaka                    n   IV.",
        "  8. Antoni\u0107 Simo, Milana                  \u201e   V.",
        "  9. A\u010di\u0107 Lazar, Jovana                    \u201e III.",
        " 10. A\u010di\u0107 Dimitrije, \u0110or\u0111in                \u201e  IV.",
    ]

    def _parse(self):
        book = SimpleNamespace(id="knjiga2", volume="II")
        seg = SimpleNamespace(key="main-355", number="355", series="main",
                              chapter="", title="Popis zato\u010denika logora "
                              "Jasenovac", printed_page=789,
                              signature="Arhiv VII", start_pdf_page=1)
        recs, _ = listparse.parse_document(book, seg, self.LINES,
                                           [len(self.LINES)])
        return recs

    def test_no_one_is_given_grupa_iii_as_a_trade(self):
        people = self._parse()
        self.assertTrue(people)
        for p in people:
            with self.subTest(name=p.surname):
                self.assertIsNone(p.occupation)

    def test_nothing_is_withheld_here_so_nothing_is_flagged(self):
        """The harm above could be averted by rejecting the column and saying
        so, flagging every record
        ``occupation_column_not_an_occupation``.  None is flagged, and the
        reason is a better one: the column is not a rejected occupation column,
        it is a recognized *repeat* column.  The width of
        :func:`tables.ditto_vocabulary` lets the two rows the scanner set as
        ``n`` join the seven it set as the printed mark, at which point the
        column holds one caption and nine marks -- a shape with nothing in it
        to file and so nothing to withhold.  A flag is a statement that the
        edition printed a value this study would not export; where the edition
        printed a repeat mark, there was never a value, and claiming one was
        withheld would overstate what the page lost.
        """
        for p in self._parse():
            with self.subTest(name=p.surname):
                self.assertNotIn("occupation_column_not_an_occupation",
                                 p.flags)

    def test_the_group_itself_is_still_read_from_its_own_column(self):
        """Withholding the ditto column costs nothing, which is why nothing is
        refiled: every man's own group is printed one column to the right and
        arrives there.  The first row is the exception the page itself
        makes -- it prints *grupa III.* as a single cell and so has no second
        column -- and it is read correctly too, because a column read as
        repeats leaves the one cell that is not a repeat to be read on its own
        terms.  All ten men have the group the page gives them.
        """
        groups = [p.work_group for p in self._parse()]
        self.assertEqual(groups, ["III", "I", "II", "IXa", "I",
                                  "IXb", "IV", "V", "III", "IV"])

    def test_the_words_are_still_in_the_transcribed_line(self):
        self.assertIn("grupa III.", self._parse()[0].row_raw)


if __name__ == "__main__":
    unittest.main()
