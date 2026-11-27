# -*- coding: utf-8 -*-
"""A list set as prose dittoes with a word, and the word was going unread.

Volume II's Br. 277 is a partisan staff's report, dated 16 September 1943, on
which of its comrades and their families were in which camp.  It is set as one
numbered sentence per person rather than in columns, so there is no column for a
repeat mark to stand in, and where the compositor would have set a mark he sets
the word instead:

    160. Pavlovi\u0107 Stevan, iz Jamene, oteran 8. 9. 1942. u Jasenovac.
    161. \u0110aki\u0107 Lukan, isto.
    162. Milica Pavlovi\u0107, isto.

*Isto* is Serbo-Croatian for **the same**, and it stands for the whole of the
sentence above: the village the person came from, the date they were taken and
the camp they were taken to.  Eighty-six of the document's two hundred and
sixty-three entries are written that way, and every one of them was exported
with no residence at all, the word itself filed as the father's name and refused
there -- eighty-five records carrying ``patronymic_not_a_name`` for it.

Only the residence is read back, because the residence is the only half of that
sentence this parse reads when the sentence is stated in full: what became of
the person is left in ``row_raw`` on purpose, and :func:`listparse._build_person`
says at length why.  Reading the back-reference does not widen that decision; it
applies it to the rows that point at it.

:data:`linkkit.listparse._SAME_AS_ABOVE` matches on where the word stands --
last in the cell, after the punctuation that closes the name -- and not on how
the scan rendered it, so a re-OCR of these pages needs no change here.  The two
positional tests are the subject of the last class below.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import unittest
from types import SimpleNamespace

from linkkit import listparse


#: Br. 277's serials 155 to 165, quoted from lines 196 to 206 of
#: ``build/miletic/knjiga2/documents/main-277.txt``, indentation and scanning
#: errors included.  The run of back-references at 161 to 164 is what the fix is
#: about; the six entries above it are there because a page is not read as a list
#: at all until it has enough rows, and because they are what 161 must *not*
#: inherit from.  Entry 165 states its own residence again and so opens a second
#: run, which is how the document keeps a page-long sequence of "isto" tied to a
#: village.
ROSTER = [
    " 155. Savo Lazari\u0107, u\u010ditelj iz Kutinaca, kotar Daruvar, oteran 1941. u Ja-",
    "       senovac.",
    " 156. Stankovi\u010d Dragan, iz Ada\u0161evaca, u Jasenovcu.",
    " 157. Pero Vukobrkovi\u0107, iz Dobrinaca, u logoru Zemun.",
    " 158. Kozar Martin, iz \u0110uri\u0107a, oteran 13. IX 1943. u Br\u010dko.",
    "  159. Jovan Dragovi\u0107, iz Ada\u0161evaca, oteran 13. IX 1943. u \u0160id.",
    " 160. Pavlovi\u0107 Stevan, iz Jamene, oteran 8. 9. 1942. u Jasenovac.",
    " 161. \u0110aki\u0107 Lukan, isto.",
    " 162. Milica Pavlovi\u0107, isto.",
    "  163. Radi\u010di\u0107 Zorana, isto.",
    " 164. Bogdanovi\u0107 Mara, isto.",
    " 165. Pavlovi\u0107 Ranko, iz Jamene, oteran u Jasenovac 8. 9. 1942. god.",
]

#: The document's closing entries, serials 249 to 256, quoted from lines 290 to
#: 297 of the same file.  Three villages in eight lines, with a back-reference
#: pointing at each of two of them, which is the case that tells inheriting from
#: the entry above apart from inheriting from the last entry that named a place.
#: Entry 250 is the document's one silent entry: it says where the woman was
#: taken and never says where she lived.
CLOSING = [
    " 249. Dravevli\u0107 Vera, iz Ada\u0161evaca.",
    " 250. Mandi\u0107 Stana, oterana pre 1 god. u Jasenovac.",
    "251. Lazar Babovi\u0107, iz Be\u0161ke, srez \u0160r. Karlovci, nalazi se u logoru Karlovci.",
    "252. Babovi\u0107 Smilja, isto.",
    "253. Stoj\u010di\u0107 Mita, iz Be\u0161ke, srez Sr. Karlovci, oteran u logor Jasenovac.",
    "254. Dragevli\u0107 Ru\u017ea, iz Ada\u0161evaca.",
    "255. Stevan Dragevli\u0107, isto.",
    "256. Mirko Dragevli\u0107, iz Ada\u0161evaca.",
]


def _parse(lines):
    """Run a whole document through the real parser and return its people.

    The word is read inside :func:`listparse._build_person`, from a value the
    row before it left behind, so the regular expression on its own cannot show
    what the corpus gained: the inheritance is the point and it is a property of
    the sequence.  ``book`` and ``segment`` are stood in for because the parser
    reads nothing from them but the labels it copies onto each record; the title
    is Br. 277's own, since a document's title decides several other readings.
    """
    book = SimpleNamespace(id="knjiga2", volume="II")
    seg = SimpleNamespace(
        key="test", number="277", series="main", chapter="",
        title=("Spisak lica sa teritorije Srema koji se nalaze po raznim "
               "koncentracionim logorima NDH"),
        printed_page=641, signature="Arhiv VII, a. NDH-a, k. 82",
        start_pdf_page=1)
    recs, _report = listparse.parse_document(book, seg, lines, [len(lines)])
    return recs


def _by_serial(recs):
    return {r.serial: r for r in recs if r.serial is not None}


class TheWordStandsForTheEntryAbove(unittest.TestCase):
    """What "isto" claims, and what the parser therefore stores."""

    def test_the_entry_that_states_its_own_village_is_unaffected(self):
        # The baseline the rest of the class is measured against: entry 160
        # prints "iz Jamene" and was already read correctly.
        p = _by_serial(_parse(ROSTER))[160]
        self.assertEqual(p.origin_place, "Jamene")
        self.assertNotIn("origin_place_back_reference", p.flags)

    def test_the_entry_below_it_inherits_that_village(self):
        p = _by_serial(_parse(ROSTER))[161]
        self.assertEqual(p.origin_place, "Jamene")
        self.assertIn("origin_place_back_reference", p.flags)

    def test_a_run_of_them_all_inherit_it(self):
        recs = _by_serial(_parse(ROSTER))
        for serial in (161, 162, 163, 164):
            with self.subTest(serial=serial):
                self.assertEqual(recs[serial].origin_place, "Jamene")

    def test_each_inherits_from_the_row_above_and_not_from_the_run_head(self):
        # 162 reads 161, which had itself read 160.  The distinction is not
        # visible in this run, where all three answers are "Jamene", but it is
        # what makes the closing entries below come out right, and it is the
        # rule the word states.
        recs = _by_serial(_parse(CLOSING))
        self.assertEqual(recs[252].origin_place, "Be\u0161ke")
        self.assertEqual(recs[255].origin_place, "Ada\u0161evaca")

    def test_a_second_run_head_takes_the_village_over(self):
        # 253 and 254 name two different villages one line apart, and 255 points
        # at the second of them.  A carry that survived until the next "isto"
        # instead of until the next entry would have given her Be\u0161ke.
        recs = _by_serial(_parse(CLOSING))
        self.assertEqual(recs[253].origin_place, "Be\u0161ke")
        self.assertEqual(recs[254].origin_place, "Ada\u0161evaca")
        self.assertEqual(recs[255].origin_place, "Ada\u0161evaca")


class ItCannotReachPastASilentEntry(unittest.TestCase):
    """An entry that names no village breaks the chain rather than passing one.

    This is the withdraw-rather-than-guess rule the ditto columns already
    follow, in the form a prose list takes.  The word points at the entry
    directly above it; if that entry named no village then neither does this
    one, and reaching further up would attribute to a person a village the page
    does not connect them with.
    """

    #: Br. 277's silent entry followed by Br. 277's own construction.  Both
    #: lines are the document's; the page does not print them adjacent, and that
    #: is the point -- the guard is for a combination this scan happens not to
    #: contain, and a re-OCR or a further volume may.
    SILENT = CLOSING[:2] + [
        "251. Babovi\u0107 Smilja, isto.",
    ] + CLOSING[4:]

    def test_the_silent_entry_itself_gets_nothing(self):
        p = _by_serial(_parse(self.SILENT))[250]
        self.assertIsNone(p.origin_place)

    def test_the_back_reference_below_it_gets_nothing_either(self):
        p = _by_serial(_parse(self.SILENT))[251]
        self.assertIsNone(p.origin_place)

    def test_and_says_so(self):
        p = _by_serial(_parse(self.SILENT))[251]
        self.assertIn("origin_place_back_reference_unresolved", p.flags)
        self.assertNotIn("origin_place_from_name_cell", p.flags)

    def test_the_record_is_kept_all_the_same(self):
        # Refusing the village is not refusing the person: the page names her
        # and the export has her, with the sentence as printed in `row_raw`.
        p = _by_serial(_parse(self.SILENT))[251]
        self.assertEqual(p.surname, "Babovi\u0107")
        self.assertEqual(p.given_name, "Smilja")


class WhatIsInheritedIsStillAGenitive(unittest.TestCase):
    """"iz Jamene" is *from Jamena*, and the parse keeps the printed form.

    ``origin_place_nom`` is withheld from every value read out of one of these
    sentences, because converting a genitive place name would be inventing a
    form the page does not print.  An inherited value is the same value and gets
    the same treatment; the flag that withholds it is therefore raised on the
    inheriting row too.
    """

    def test_the_stated_row_publishes_no_nominative(self):
        p = _by_serial(_parse(ROSTER))[160]
        self.assertEqual(p.origin_place, "Jamene")
        self.assertIsNone(p.origin_place_nom)

    def test_and_neither_does_the_inheriting_row(self):
        p = _by_serial(_parse(ROSTER))[161]
        self.assertEqual(p.origin_place, "Jamene")
        self.assertIsNone(p.origin_place_nom)

    def test_the_flag_that_withholds_it_is_raised_on_both(self):
        recs = _by_serial(_parse(ROSTER))
        for serial in (160, 161):
            with self.subTest(serial=serial):
                self.assertTrue(
                    listparse._GENITIVE_ORIGIN_FLAGS
                    & set(recs[serial].flags.split(",")))


class TheWordIsNoPartOfAnybodysName(unittest.TestCase):
    """The sentence is cut at the word, as it is at "ro\u0111en" and at "iz"."""

    def test_the_name_stops_where_the_word_begins(self):
        p = _by_serial(_parse(ROSTER))[161]
        self.assertEqual(p.name_raw, "\u0110aki\u0107 Lukan")

    def test_it_is_no_longer_filed_as_the_father(self):
        p = _by_serial(_parse(ROSTER))[161]
        self.assertIsNone(p.father_name)
        self.assertNotIn("patronymic_not_a_name", p.flags)

    def test_a_scan_that_read_the_comma_as_a_stop_reads_the_same(self):
        # Br. 277's 231st entry, quoted from line 272.  The stop is the same
        # punctuation as far as the pattern is concerned, which is why the test
        # is written for both marks; before the cut it also cost this man his
        # name, the trailing "Luki\u0107." going to the given-name field.
        lines = ROSTER[:-2] + [
            "230. Luki\u0107 Simo, iz Jamene, oteran 8. 9. 1942. u Jasenovac.",
            "231. Teodor Luki\u0107. isto.",
        ]
        p = _by_serial(_parse(lines))[231]
        self.assertEqual(p.origin_place, "Jamene")
        self.assertEqual(p.surname, "Luki\u0107")
        self.assertEqual(p.given_name, "Teodor")


class OnlyTheWordInItsPrintedPlaceIsRead(unittest.TestCase):
    """The two positional tests, against the corpus's own near misses.

    Both are about where the word stands, so both mean the same thing after a
    re-scan.  These are checked on the pattern rather than through a parse
    because what they are about is a single cell.
    """

    def test_the_construction_the_document_prints(self):
        for cell in ("\u0110aki\u0107 Lukan, isto.",
                     "Teodor Luki\u0107. isto.",
                     "Babovi\u0107 Smilja, isto"):
            with self.subTest(cell=cell):
                self.assertTrue(listparse._SAME_AS_ABOVE.search(cell))

    def test_debris_with_no_stop_in_front_of_it_is_not_the_word(self):
        # Volume III's Br. 188, serial 118: the whole name cell as the OCR left
        # it.  Case-folding alone would take it for a back-reference and cut a
        # name in half on the strength of a scanning failure.
        self.assertIsNone(listparse._SAME_AS_ABOVE.search("m H iStO"))

    def test_a_given_name_that_contains_it_is_not_the_word(self):
        # *Risto* stands in fourteen of this corpus's name fields, volume I's
        # Br. 231 and volume II's Br. 356 among them.  Neither of those cells is
        # declined by the stop rule -- no name in the corpus happens to put a
        # comma in front of the name -- so the word boundary is what is doing
        # the work, and the third cell is written to say so.
        for cell in ("Kne\u017ea Risto", "Vasi\u0107 Risto, Pavla",
                     "Dobrijevi\u0107, Risto"):
            with self.subTest(cell=cell):
                self.assertIsNone(listparse._SAME_AS_ABOVE.search(cell))

    def test_a_clause_after_it_is_not_the_whole_predicate(self):
        # "isto tako" is *likewise*, and it introduces a statement rather than
        # replacing one; it is all over the narrative documents -- volume I's
        # Br. 116 has "a isto tako i grupe".  The anchor declines it, which is
        # the conservative answer: the parse has no way to read what follows.
        self.assertIsNone(
            listparse._SAME_AS_ABOVE.search("Rodi\u0107 Nikola, isto tako u logoru"))

    def test_a_cell_that_states_its_own_village_is_not_a_back_reference(self):
        self.assertIsNone(
            listparse._SAME_AS_ABOVE.search("Pavlovi\u0107 Stevan, iz Jamene"))


if __name__ == "__main__":
    unittest.main()
