# -*- coding: utf-8 -*-
"""Where a person last lived, carried without being mistaken for where born.

Sixteen documents state a last residence, 1,480 records in all, and until
now none of it reached the canonical record: the parser read it into
``origin_place`` and :func:`sources.miletic.to_record` dropped it.  It is
carried in ``extra`` now, and the two things this must not do are what the
classes below test.

It must not become a **birthplace**.  The captions that produce it -- *Odakle*,
*Iz mjesta*, *Zadnji boravak* -- ask where a person came from, and not one of
them asks where the person was born.  A source stating a residence and a source
stating a birthplace that happen to name the same town do not thereby agree
about anything, and merging the fields would manufacture exactly that agreement.

It must not be read as **one kind of evidence** when it is three.  A value from
a captioned column is the page saying something about this person.  A value read
out of a prose sentence -- "iz Zagreba" -- is also about the person, but the
construction governs the genitive, so it is not in the form every column prints
and cannot be compared with one until it is.  Which cell the sentence was set in
makes no difference to that and so none to the label: Br. 103 sets it in the
trade column and Br. 248 and Br. 277 inside the name cell, and all three are the
same statement in the same case.  A value from a locality heading is
one string repeated down a list, the same relation ``death_place`` has to the
document title.  ``origin_place_source`` says which of the three, and it is set
from a parser flag rather than by comparing the value with ``list_context``,
because a residence column may of course print the locality the heading names.

And a heading must not be read as a **place** merely because it is a heading.
Two guards were missing.  Without the first, 52 people were recorded as having
last lived in ``KATOLICI II GRUPA`` or ``JURKOVI\u010c ANTE``; without the second,
826 inherited a caption, a letterhead or a dateline, 565 of them from the single
word ``SPISAK`` printed over Br. 188's table.  Both tests are on the document
rather than on the string, for the reason given in
:class:`AHeadingIsNotAlwaysAPlace` and in
:class:`ADocumentHasToSectionItsListByLocality`.

Fixture entries are constructed: the repository quotes no real person's
record except the cases the paper itself names.
"""

from __future__ import annotations

import unittest
from types import SimpleNamespace

from linkkit import listparse, tables
from sources import miletic


def _parse(lines, title="Spisak"):
    """Run a whole document through the real parser and return its people.

    Whole-parser because the thing under test is which of two branches assigns
    the field, and the heading that drives one of them is only in force once the
    parser has read it off a line of its own several rows earlier.
    """
    book = SimpleNamespace(id="knjiga3", volume="III")
    seg = SimpleNamespace(key="test", number="12", series="prilog", chapter="",
                          title=title, printed_page=680,
                          signature="", start_pdf_page=1)
    recs, _report = listparse.parse_document(book, seg, lines, [len(lines)])
    return recs


#: Prilog 12 as the page sets it: villages in capitals on lines of their own,
#: with numbered rows of name, father's name, birth year, nationality and year
#: of death printed under each.  The page's layout is kept exactly and the names
#: are constructed; the layout matters because a heading
#: only takes effect if the parser recognizes the line as one, and the parser
#: looks for headings *inside* the list only -- above the first row it would be
#: reading the document's own title and attaching it to everybody.  Two
#: localities, so that the test can see the second replace the first rather than
#: merely see one value appear.
#:
#: The two rows above the first village are the page's, not scaffolding: Prilog
#: 12 prints thirteen names before it names its first locality, and they matter
#: twice over.  They put the first village *inside* the list, where the parser
#: can see it -- with the village on the very first line there is only one
#: heading in the document and `_sections_by_locality` rightly refuses it -- and
#: they are the case of a row that stands under no heading at all, which must
#: come out with an empty residence rather than the village printed below it.
TWO_VILLAGES = [
    "  1. Radovi\u0107 Mile Jovo               1876. g.    Srbin    ubijen       1942.",
    "  2. Radovi\u0107 Jovo Petar              1901. g.    Srbin                 1942.",
    "",
    "DARUVAR:",
    "  1. Stankovi\u0107 Vaso Dragan            1880. g.    Srbin    ubijen       1942.",
    "  2. Luk\u0161i\u0107 Jovana \u0110oko               1882. g.                          1942.",
    "",
    "PAKRANI:",
    "  1. Bulat Lazara Mirko               1891. g.                          1942.",
    "  2. \u0160ijakovi\u0107 Marka Gojo              1907. g.                          1941.",
]


class TheHeadingFillsTheResidence(unittest.TestCase):
    """Everyone printed under the village is recorded as coming from it."""

    def test_the_value_reaches_the_record(self):
        recs = _parse(TWO_VILLAGES)
        got = {r.surname: r.origin_place for r in recs}
        self.assertEqual(got.get("Bulat"), "PAKRANI")
        self.assertEqual(got.get("\u0160ijakovi\u0107"), "PAKRANI")

    def test_the_second_heading_replaces_the_first(self):
        """The value follows the page, and does not run past its own section."""
        recs = _parse(TWO_VILLAGES)
        got = {r.surname: r.origin_place for r in recs}
        self.assertNotEqual(got.get("Bulat"), "DARUVAR")

    def test_the_route_is_flagged(self):
        recs = _parse(TWO_VILLAGES)
        under = [r for r in recs if r.origin_place]
        self.assertTrue(under)
        for rec in under:
            self.assertIn("origin_place_from_heading", rec.flags)


def _under(heading, has_origin_column):
    """Build one person standing under ``heading`` and return their residence.

    Driven at :func:`linkkit.listparse._build_person` rather than through a
    document, because the guard under test is a single fact about the table --
    whether it has a residence column -- and reaching it through the parser
    would mean writing a fixture long enough for the column vote to come out
    right, which would be testing the column typer instead.
    """
    book = SimpleNamespace(id="knjiga1", volume="I")
    seg = SimpleNamespace(key="test", number="48", series="main", chapter="",
                          title="Spisak", printed_page=1,
                          signature="", start_pdf_page=1)
    person = listparse._build_person(
        book, seg, 0, 1, 1, [tables.Cell(0, "Kala\u0161 Ivan")],
        {"name": "Kala\u0161 Ivan"}, 0, heading, None, {}, has_origin_column)
    return person.origin_place


class AHeadingIsNotAlwaysAPlace(unittest.TestCase):
    """The guard on the fallback, and why it is on the table.

    The origin *column* has always been checked against
    :func:`linkkit.tables.looks_like_place`; the heading was checked against
    nothing, which is backward -- the column carries a printed caption saying
    it holds residences and the heading says nothing at all -- so every section
    heading that was not a locality became one.  Volume I's Br. 48 groups its
    dead by religion and arrival batch, and 45 people were recorded as having
    last lived in a place called ``KATOLICI II GRUPA``.
    """

    def test_a_non_place_heading_does_not_become_a_residence(self):
        self.assertIsNone(_under("KATOLICI II GRUPA", True))

    def test_a_family_name_read_as_a_heading_does_not_either(self):
        """Prilog 11's six, and the reason a re-scan can only help.

        The scan collapsed that document's ``PREZIME OBITELJI`` column into
        stacked lines, so a family name came to stand alone and was read as a
        heading.  The document does print a residence column, so the guard
        catches it; and a scan that reads the name column correctly stops
        manufacturing the heading in the first place.
        """
        self.assertIsNone(_under("JURKOVI\u010c ANTE", True))

    def test_a_locality_heading_still_fills_a_document_without_a_column(self):
        """The guard is about the table, not about the heading.

        No test on the string can do this work: ``looks_like_place`` passes
        ``KATOLICI II GRUPA`` -- it asks only for a capitalized word of three
        letters -- and ``cell_type`` rejects it but also rejects the real
        two-word villages this corpus prints.  What separates the cases is
        whether the table asked every person the question already.
        """
        self.assertEqual(_under("DARUVAR", False), "DARUVAR")

    def test_the_same_heading_is_declined_where_the_table_asks_the_question(self):
        """The two answers differ on the table alone, the heading held fixed."""
        self.assertEqual(_under("DARUVAR", False), "DARUVAR")
        self.assertIsNone(_under("DARUVAR", True))


#: Br. 188's shape: the word printed over the table, and nothing else standing
#: alone in capitals anywhere in the list.  On the page it is repeated at the
#: head of each of the six village lists it gathers; here once is enough, since
#: what the parser counts is distinct headings and not printed lines.
ONE_CAPTION = [
    "  1. Radovi\u0107 Mile Jovo               1876. g.    Srbin    ubijen       1942.",
    "",
    "SPISAK",
    "  2. Bulat Lazara Mirko               1891. g.                          1942.",
    "  3. \u0160ijakovi\u0107 Marka Gojo             1907. g.                          1941.",
]

#: Br. 293's shape: two sections, the addressee's city and the caption.  The
#: first would pass every test this parser has -- Zagreb is a city, and people
#: did come from it -- and the document still says nothing about where any of
#: these four lived.
A_CITY_AND_A_CAPTION = [
    "  1. Radovi\u0107 Mile Jovo               1876. g.    Srbin    ubijen       1942.",
    "",
    "ZAGREB",
    "  2. Bulat Lazara Mirko               1891. g.                          1942.",
    "",
    "POPIS",
    "  3. \u0160ijakovi\u0107 Marka Gojo             1907. g.                          1941.",
]


class ADocumentHasToSectionItsListByLocality(unittest.TestCase):
    """The guard that decides whether any heading in the document is a place.

    A line standing alone in capitals is a heading to this parser, and a
    letterhead, an addressee, a caption and a signature block are all lines
    standing alone in capitals.  Twelve documents were inheriting one of those:
    826 of the 1,253 residences the fallback produced were the document talking
    about itself, and one document's 427 were localities.  What tells the two
    apart is not the string -- ``BANJA LUKA`` is a city, and it is Br. 224's
    dateline -- but whether the document divides its list into sections at all.
    """

    def test_a_caption_over_the_whole_list_is_not_a_residence(self):
        """Br. 188, and the largest single fault this fixed: 565 people."""
        recs = _parse(ONE_CAPTION)
        self.assertTrue(recs)
        self.assertEqual([r.origin_place for r in recs], [None] * len(recs))

    def test_a_section_called_list_refuses_the_document_whole(self):
        """Br. 293, and why the second test is not redundant.

        Two sections, so the first test passes.  But a list one of whose
        sections is called *List* is not divided by locality, and the city in
        the other section is the addressee's, so it goes with it.
        """
        recs = _parse(A_CITY_AND_A_CAPTION)
        self.assertTrue(recs)
        self.assertEqual([r.origin_place for r in recs], [None] * len(recs))

    def test_two_villages_are_enough(self):
        """The cost of the first test, and the size of it.

        Two localities are a sectioned list and are read as one.  A list divided
        into exactly *one* locality would be refused, because nothing on the
        page distinguishes it from a caption; no document in this corpus is of
        that shape, and this test is what says where the line falls.
        """
        recs = _parse(TWO_VILLAGES)
        self.assertEqual({r.origin_place for r in recs},
                         {None, "DARUVAR", "PAKRANI"})

    def test_a_row_under_no_heading_gets_no_residence(self):
        """The rows Prilog 12 prints before it names its first village."""
        first = _parse(TWO_VILLAGES)[0]
        self.assertIsNone(first.origin_place)


class WhatCountsAsASection(unittest.TestCase):
    """The arithmetic of :func:`linkkit.listparse._sections_by_locality`.

    Driven on line maps rather than on pages, because what is under test is
    which headings have rows of their own -- a question about positions -- and
    a page fixture would answer it only through whatever else the parser did
    with the page.
    """

    def test_one_heading_does_not_section_a_list(self):
        self.assertFalse(listparse._sections_by_locality(
            {10: "SPISAK"}, [5, 11, 12, 13]))

    def test_two_headings_with_rows_of_their_own_do(self):
        self.assertTrue(listparse._sections_by_locality(
            {10: "DARUVAR", 20: "PAKRANI"}, [5, 11, 12, 21, 22]))

    def test_an_address_block_counts_once(self):
        """Br. 224's three lines, of which only the last reaches a row.

        The parser lets each heading overwrite the one before it, so of a block
        of lines with no row between them only the last is ever in force.  Here
        that leaves one section, which is not a sectioned list.
        """
        self.assertFalse(listparse._sections_by_locality(
            {10: "ZA\u0160TITNOM REDARSTVU ZA VELIKU ZUPU SANA I LUKU",
             11: "I GRAD BANJA LUKU",
             12: "BANJA LUKA"}, [5, 13, 14, 15]))

    def test_a_heading_below_the_last_row_sections_nothing(self):
        """Prilog 13's caption stands three rows from the end of the list."""
        self.assertFalse(listparse._sections_by_locality(
            {10: "DARUVAR", 30: "SPISAK"}, [11, 12, 13]))

    def test_a_date_heading_is_not_a_section_but_is_a_boundary(self):
        """It is not a locality, and the parser lets it end the one above.

        So a village with only a date line between it and its rows has no rows
        of its own, and the document is left with one section rather than two.
        """
        self.assertFalse(listparse._sections_by_locality(
            {10: "DARUVAR", 11: "29. IX 41.", 20: "PAKRANI"}, [12, 13, 21]))

    def test_the_genre_word_is_tested_on_the_first_word(self):
        """A caption names its genre first, and then says what of."""
        self.assertTrue(listparse._names_a_document("SPISAK"))
        self.assertTrue(listparse._names_a_document(
            "POPIS ZATO\u010cENIKA LOGORA JASENOVAC"))
        self.assertTrue(listparse._names_a_document("OVLA\u0160\u0106ENJE"))
        self.assertFalse(listparse._names_a_document("DARUVAR"))
        self.assertFalse(listparse._names_a_document("BASTAJSKI BR\u0110ANI"))

    def test_every_entry_is_one_upper_case_word(self):
        """Otherwise it is in the vocabulary and can never be matched by it.

        ``_names_a_document`` upper-cases the first word of the heading and
        looks it up, so an entry of two words, or one carrying a lower-case
        letter, would sit in the set doing nothing and the hole would be
        invisible.
        """
        for word in listparse._DOCUMENT_WORDS:
            self.assertEqual(word.split(), [word])
            self.assertEqual(word, word.upper())


def _prose(sentence):
    """Read one of Br. 103's sentence-rows and return the person built from it.

    That document sets its rows as prose in the occupation column -- "58 god.
    star, iz Zagreba, o\u017eenjen" -- so the sentence is handed in as the typed
    ``occupation`` cell, which is where the parser finds it.
    """
    book = SimpleNamespace(id="knjiga1", volume="I")
    seg = SimpleNamespace(key="test", number="103", series="main", chapter="",
                          title="Spisak", printed_page=1,
                          signature="", start_pdf_page=1)
    return listparse._build_person(
        book, seg, 0, 1, 1,
        [tables.Cell(0, "Kala\u0161 Ivan"), tables.Cell(30, sentence)],
        {"name": "Kala\u0161 Ivan", "occupation": sentence},
        0, None, None, {}, False)


class ThePlaceIsReadOutOfASentence(unittest.TestCase):
    """Br. 103 prints no columns; it prints sentences, and 54 name a place.

    The preposition is the whole of the test, because it is what the compositor
    set.  Everything else about the clause -- where it ends, whether the value
    is a place at all, whether it is a place *name* -- is decided afterward.
    """

    def test_the_place_reaches_the_field(self):
        p = _prose("58 god. star, iz Zagreba, o\u017eenjen")
        self.assertEqual(p.origin_place, "Zagreba")

    def test_the_route_is_flagged(self):
        p = _prose("58 god. star, iz Zagreba, o\u017eenjen")
        self.assertIn("origin_place_from_prose_row", p.flags)

    def test_the_clause_ends_where_the_compositor_ended_it(self):
        """Cut on punctuation, not at the first space.

        The corpus prints two-word and three-word villages in this position, so
        stopping at the space would truncate them; what follows the comma is the
        marital status, or the cart and horses the man was traveling with.
        """
        self.assertEqual(_prose("iz Resni\u010dke Trnave, neo\u017eenjen").origin_place,
                         "Resni\u010dke Trnave")
        self.assertEqual(_prose("iz Klo\u0161tar Ivani\u0107a; kola i konji").origin_place,
                         "Klo\u0161tar Ivani\u0107a")

    def test_the_age_in_the_same_sentence_is_still_read(self):
        """The two reads share a sentence and must not disturb each other."""
        p = _prose("58 god. star, iz Zagreba, o\u017eenjen")
        self.assertEqual(p.age, "58")
        self.assertEqual(p.origin_place, "Zagreba")


class TheProseValueIsAGenitive(unittest.TestCase):
    """"iz Zagreba" is *from Zagreb*, and the place is Zagreb.

    What is stored is the printed genitive, because converting it would be
    inventing a form -- the converter this module has is built for personal
    names and turns Fo\u010da into "Fo\u010d".  So ``origin_place_nom`` is left empty
    for these rather than filled with something wrong, and a consumer that reads
    ``_nom`` because it wants one comparable form across all ten sources gets
    nothing instead of a bad answer.
    """

    def test_no_nominative_is_manufactured(self):
        # Unset, which the export writes out as an empty cell.
        self.assertIsNone(_prose("iz Zagreba, o\u017eenjen").origin_place_nom)

    def test_a_column_value_still_gets_one(self):
        """The genitive is peculiar to the sentence, not to the field."""
        book = SimpleNamespace(id="knjiga3", volume="III")
        seg = SimpleNamespace(key="test", number="12", series="prilog",
                              chapter="", title="Spisak", printed_page=1,
                              signature="", start_pdf_page=1)
        p = listparse._build_person(
            book, seg, 0, 1, 1, [tables.Cell(0, "Kala\u0161 Ivan")],
            {"name": "Kala\u0161 Ivan", "origin": "Nijemci"},
            0, None, None, {}, True)
        self.assertEqual(p.origin_place_nom, "Nijemci")

    def test_the_label_says_prose(self):
        rec = miletic.to_record({"record_id": "8", "origin_place": "Zagreba",
                                 "flags": "origin_place_from_prose_row"})
        self.assertEqual(rec["extra"]["origin_place_source"], "prose")

    def test_the_label_says_prose_for_the_name_cell_route_too(self):
        """Both cells a sentence can be set in are one kind of statement.

        What the label has to tell a consumer is what sort of thing the value
        is and what form it is in, and Br. 248's name cell and Br. 103's trade
        column give the same answer to both questions.  Calling the second one
        ``column`` -- which is what leaving it out of the set would do -- says
        the value is in the nominative when it is not.
        """
        rec = miletic.to_record({"record_id": "9", "origin_place": "Zemuna",
                                 "flags": "origin_place_from_name_cell"})
        self.assertEqual(rec["extra"]["origin_place_source"], "prose")

    def test_every_genitive_route_is_listed_in_one_place(self):
        """The set the parser withholds ``_nom`` on is the set the label reads.

        Two modules have to agree about which routes deliver a genitive, and a
        third route added to the parser without being listed would be published
        as a nominative.  Sharing the set is what makes that impossible.
        """
        for flag in listparse._GENITIVE_ORIGIN_FLAGS:
            with self.subTest(flag=flag):
                rec = miletic.to_record({"record_id": "10",
                                         "origin_place": "Zemuna",
                                         "flags": flag})
                self.assertEqual(rec["extra"]["origin_place_source"], "prose")


class TheClauseStopsBeforeTheFigures(unittest.TestCase):
    """A place name has no figures in it, and the comma is not always there.

    :data:`linkkit.listparse._INLINE_ORIGIN` runs to the next comma because
    that is where the compositor ended the clause -- but volume III's Prilog 14
    sets no comma between the place and the year it goes on to give: "oteran iz
    R u m e 1942. godine, streljan".  Fourteen people were about to be recorded
    as having lived in a place called "Rume 1942. godine", which
    :func:`linkkit.tables.looks_like_place` passes on the strength of the
    capital at its front.

    Cutting at the first word with a figure in it is a fact about place names
    rather than about this scan, so a re-OCR does not change it.
    """

    def test_a_year_printed_after_the_place_is_not_part_of_it(self):
        start, place = listparse._inline_origin(
            "oteran iz Rume 1942. godine, streljan")
        self.assertEqual(place, "Rume")
        self.assertIsNotNone(start)

    def test_the_line_break_case_from_the_same_document(self):
        """"oterana iz Rume 1942. godine za Jase-": the printed line ran out
        before the comma did, so there is no comma to stop at at all."""
        _, place = listparse._inline_origin(
            "oterana iz Rume 1942. godine za Jase-")
        self.assertEqual(place, "Rume")

    def test_the_multi_word_villages_are_not_truncated(self):
        """The cut is on figures, not on the second word."""
        for clause, want in (("iz Resni\u010dke Trnave, neo\u017eenjen",
                              "Resni\u010dke Trnave"),
                             ("iz Turske Dubrave", "Turske Dubrave"),
                             ("iz Bos. Gradi\u0161ke", "Bos. Gradi\u0161ke")):
            with self.subTest(clause=clause):
                self.assertEqual(listparse._inline_origin(clause)[1], want)

    def test_a_clause_that_is_all_figures_names_nothing(self):
        self.assertEqual(listparse._inline_origin("iz 1942. godine"),
                         (None, None))

    def test_the_offset_is_where_the_preposition_begins(self):
        """The caller cuts the sentence there, so it has to be the word and not
        the place: the two are not the same position."""
        sentence = "Simonovi\u010d Branko, 27 god., iz Zemuna"
        start, _ = listparse._inline_origin(sentence)
        self.assertEqual(sentence[start:], "iz Zemuna")

    def test_a_rejected_clause_offers_no_offset_to_cut_at(self):
        """Nothing is thrown away on the strength of a match that was not good
        enough to store."""
        self.assertEqual(
            listparse._inline_origin("iz neustanovljenog mjesta u Bosni"),
            (None, None))


class TheSentenceIsNotAlwaysNamingAPlace(unittest.TestCase):
    """Two ways this construction appears without a residence behind it."""

    def test_a_refusal_to_name_a_place_is_declined(self):
        """Br. 248 prints "iz neustanovljenog mjesta u Bosni".

        *From an unestablished place in Bosnia* is the document saying it does
        not know, and it would pass ``looks_like_place`` on the strength of the
        capital in "Bosni" at the end of the clause.  A proper noun is set with
        a capital at its front, and requiring one declines the refusal while
        keeping every place these documents actually name.
        """
        self.assertIsNone(
            _prose("iz neustanovljenog mjesta u Bosni").origin_place)

    def test_an_ocr_misreading_of_the_preposition_is_not_matched(self):
        """And deliberately so.

        Three of Br. 103's sentences have the scan reading *iz* as "dz" or
        "ilz".  Matching those spellings would key the parse to the defects of
        one scan; a re-OCR that reads the preposition correctly picks the rows
        up with no change here, which is the whole point of testing for what
        was printed rather than for what this scan produced.
        """
        self.assertIsNone(_prose("58 god. star, dz Korit-na").origin_place)
        self.assertIsNone(_prose("60 god. star, ilz Vrap\u010da").origin_place)


class ItIsNotABirthplace(unittest.TestCase):
    """The one merge that must never happen."""

    def test_the_canonical_birth_place_stays_empty(self):
        row = {"record_id": "1", "given_name": "Ranko", "surname": "Stefanovi\u0107",
               "origin_place": "PUKLICA", "flags": "origin_place_from_heading"}
        rec = miletic.to_record(row)
        self.assertEqual(rec["birth_place"], "")
        self.assertEqual(rec["extra"]["origin_place"], "PUKLICA")

    def test_a_stated_birthplace_is_not_overwritten_by_a_residence(self):
        """Both fields carry, and they carry separately.

        A person born in one town and living in another is the ordinary case,
        not an anomaly, and the record has to be able to say so.
        """
        row = {"record_id": "2", "given_name": "Petar", "surname": "Bjeli\u0107",
               "birth_place": "Fo\u010da", "origin_place": "PUKLICA", "flags": ""}
        rec = miletic.to_record(row)
        self.assertEqual(rec["birth_place"], "Fo\u010da")
        self.assertEqual(rec["extra"]["origin_place"], "PUKLICA")


class TheTwoRoutesAreDistinguished(unittest.TestCase):
    """A repeated heading is not testimony about a person."""

    def test_a_heading_value_is_labeled_heading(self):
        rec = miletic.to_record({"record_id": "3", "origin_place": "PUKLICA",
                                 "flags": "origin_place_from_heading"})
        self.assertEqual(rec["extra"]["origin_place_source"], "heading")

    def test_a_column_value_is_labeled_column(self):
        rec = miletic.to_record({"record_id": "4", "origin_place": "Nijemci",
                                 "flags": ""})
        self.assertEqual(rec["extra"]["origin_place_source"], "column")

    def test_no_residence_is_labeled_nothing(self):
        rec = miletic.to_record({"record_id": "5", "origin_place": "",
                                 "flags": ""})
        self.assertEqual(rec["extra"]["origin_place_source"], "")

    def test_the_label_does_not_come_from_comparing_with_the_heading(self):
        """The reason the flag exists rather than a string comparison.

        A column captioned *Iz mjesta* may print the very locality the heading
        names -- most people on a village list did live in the village -- and
        equality would then call that column reading a heading, which is the one
        answer that loses information.
        """
        rec = miletic.to_record({"record_id": "6", "origin_place": "PUKLICA",
                                 "list_context": "PUKLICA", "flags": ""})
        self.assertEqual(rec["extra"]["origin_place_source"], "column")


class ItIsNotOfferedAsInference(unittest.TestCase):
    """Carried in extra, so nothing that decides a match can see it."""

    def test_the_flag_is_not_an_inferred_flag(self):
        """It marks a route, not a composed value.

        The heading is printed on the page and says what it says; what the flag
        records is which line of the page the value was read from.  Adding it to
        :data:`sources.miletic.INFERRED_FLAGS` would withdraw 427 records from
        the independently readable count on the strength of a field no
        comparison in this study reads.
        """
        self.assertNotIn("origin_place_from_heading", miletic.INFERRED_FLAGS)

    def test_the_canonical_fields_do_not_include_it(self):
        rec = miletic.to_record({"record_id": "7", "origin_place": "PUKLICA",
                                 "flags": ""})
        self.assertNotIn("origin_place", [k for k in rec if k != "extra"])


if __name__ == "__main__":
    unittest.main()
