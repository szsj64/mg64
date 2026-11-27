# -*- coding: utf-8 -*-
"""Asking the editor's index how much of the printing the parser missed.

Everything else the package checks about the roster parse is a precision claim:
the value in the record is on the page it says it came from.  None of it can
see a printed row that the segmenter never noticed, because such a row leaves
no trace anywhere in the parse's own output -- there is nothing to be wrong.

The one witness outside the parse is the ``Registar li\u010dnih imena`` at the end
of volume III, the editor's hand-made index to all three books.  For each of
its entries, :func:`analysis.validate_parse.register_recall` asks whether a
record was parsed out of the page it cites.

The measurement has a real ambiguity in it and these cases are mostly about
that ambiguity, because getting it wrong in either direction produces a number
that looks authoritative and is not:

* the index is itself an OCR reading, so a name it cites that the parse does
  not have may be the index's own misreading -- hence the separate
  ``surname_on_the_page_only`` layer and the pair of bounds;
* a long roster runs over several printed pages and the index cites the one the
  name is on, so a hit in the same document one page away is a recovery;
* a hit somewhere else in the volume entirely is not, because over thirteen
  thousand names a common one recurs;
* and the index covers the editor's prose as well as the lists, so an entry
  citing a page that holds no roster at all is out of scope rather than a miss.

The fixtures below are written by hand for exactly these situations.  A test
against the real build would move every time the corpus does and would say
nothing about which rule produced the number.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import csv
import os
import tempfile
import unittest

from analysis.validate_parse import name_key, register_recall


def rec(volume, document, page, surname, given):
    """A canonical record with only the fields the recall check reads."""
    return {"surname": surname, "name": given,
            "extra": {"volume": volume, "document_key": document,
                      "printed_page": str(page)}}


class TheNameKeySurvivesTheEditionsHouseStyle(unittest.TestCase):
    """Two OCR readings of one page, compared without pretending they agree."""

    def test_diacritics_and_case_are_folded(self):
        self.assertEqual(name_key("Kova\u010dina", "Ivan"),
                         name_key("KOVACINA", "ivan"))

    def test_a_leading_patronymic_abbreviation_is_dropped(self):
        """The register prints "J. David"; the roster line prints "David"."""
        self.assertEqual(name_key("Tadin", "J. David"),
                         name_key("Tadin", "David"))

    def test_a_longer_abbreviation_is_dropped_too(self):
        for abbreviated in ("Ar. Nisim", "Sad. Moric"):
            with self.subTest(given=abbreviated):
                plain = abbreviated.split(None, 1)[1]
                self.assertEqual(name_key("Bakula", abbreviated),
                                 name_key("Bakula", plain))

    def test_only_the_first_given_name_counts(self):
        """The index gives the patronymic in full where the roster does not."""
        self.assertEqual(name_key("Tadin", "Nisim Avrama"),
                         name_key("Tadin", "Nisim"))

    def test_a_parenthesis_is_not_part_of_the_name(self):
        self.assertEqual(name_key("Bakula", "Isak (Jakova)"),
                         name_key("Bakula", "Isak"))

    def test_an_entry_that_is_nothing_but_an_abbreviation_keeps_it(self):
        """Dropping every token would collapse the key and match everyone of
        that surname; the fallback keeps the abbreviation instead."""
        self.assertEqual(name_key("Bakula", "J."), ("BAKULA", "J"))

    def test_two_different_people_do_not_collide(self):
        self.assertNotEqual(name_key("Bakula", "Haim"),
                            name_key("Bakula", "Isak"))


class EachLayerIsReachedByTheCaseItIsFor(unittest.TestCase):
    """One fixture, one register entry per outcome."""

    RECORDS = [
        # printed 100-101 are one roster; printed 200 is another.
        rec("I", "main-001", 100, "Bakula", "Haim"),
        rec("I", "main-001", 100, "Tadin", "Nisim"),
        rec("I", "main-001", 101, "Kova\u010dina", "Ivan"),
        rec("I", "main-002", 200, "Popadi\u0107", "Marko"),
        rec("I", "main-002", 200, "Bakula", "Isak"),
    ]

    ENTRIES = [
        # 1. on the cited page.
        ("I", "Bakula", "Haim", "100"),
        # 2. cited page 100, parsed on 101 -- same document, a page break.
        ("I", "Kova\u010dina", "Ivan", "100"),
        # 3. cited into main-001, parsed only in main-002.
        ("I", "Popadi\u0107", "Marko", "100"),
        # 4. the surname is on the cited page, the given name is not; this is
        #    where an OCR disagreement and a genuinely lost row look alike.
        ("I", "Tadin", "Avram", "100"),
        # 5. not on the page in any form.
        ("I", "Nik\u0161i\u0107", "Petar", "100"),
        # 6. a page the parser produced no roster record for at all -- the
        #    editor's prose -- so not a miss.
        ("I", "\u0160vob", "Melita", "12"),
    ]

    def measured(self):
        handle, path = tempfile.mkstemp(suffix=".csv")
        os.close(handle)
        try:
            with open(path, "w", encoding="utf-8", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(["volume", "surname", "given_name",
                                 "printed_pages"])
                writer.writerows(self.ENTRIES)
            return register_recall(self.RECORDS, path)
        finally:
            os.unlink(path)

    def test_every_layer_gets_its_one_entry(self):
        layers = self.measured()["layers"]
        self.assertEqual(layers, {
            "on_the_cited_page": 1,
            "elsewhere_in_the_document": 1,
            "elsewhere_in_the_volume": 1,
            "surname_on_the_page_only": 1,
            "not_found": 1,
        })

    def test_the_prose_page_is_set_aside_and_reported(self):
        stats = self.measured()
        self.assertEqual(stats["entries"], 6)
        self.assertEqual(stats["out_of_scope"], 1)
        self.assertEqual(stats["in_scope"], 5)

    def test_the_lower_bound_counts_the_document_hit_and_nothing_softer(self):
        stats = self.measured()
        self.assertEqual(stats["recovered"], 2)
        self.assertEqual(stats["recall_pct"], 40.0)

    def test_the_upper_bound_adds_the_surname_layer_and_only_that(self):
        stats = self.measured()
        self.assertEqual(stats["recovered_upper"], 3)
        self.assertEqual(stats["recall_upper_pct"], 60.0)


class TheScopeRuleIsPerVolume(unittest.TestCase):
    """Printed page numbers restart in every volume, so a page is a pair."""

    RECORDS = [rec("I", "main-001", 100, "Bakula", "Haim")]

    def measured(self, entries):
        handle, path = tempfile.mkstemp(suffix=".csv")
        os.close(handle)
        try:
            with open(path, "w", encoding="utf-8", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(["volume", "surname", "given_name",
                                 "printed_pages"])
                writer.writerows(entries)
            return register_recall(self.RECORDS, path)
        finally:
            os.unlink(path)

    def test_the_same_page_in_another_volume_is_out_of_scope(self):
        """Volume II's printed 100 is a different leaf of a different book."""
        stats = self.measured([("II", "Bakula", "Haim", "100")])
        self.assertEqual(stats["out_of_scope"], 1)
        self.assertEqual(stats["in_scope"], 0)

    def test_an_entry_citing_several_pages_needs_only_one_in_scope(self):
        """The index prints "Bakula Avram 121, 189" -- the name is on both and
        recovering it from either is recovering it."""
        stats = self.measured([("I", "Bakula", "Haim", "40 100")])
        self.assertEqual(stats["layers"]["on_the_cited_page"], 1)

    def test_a_zero_scope_run_does_not_divide_by_zero(self):
        stats = self.measured([("II", "Bakula", "Haim", "100")])
        self.assertEqual(stats["recall_pct"], 0.0)
        self.assertEqual(stats["recall_upper_pct"], 0.0)


if __name__ == "__main__":
    unittest.main()
