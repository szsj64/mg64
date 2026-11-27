# -*- coding: utf-8 -*-
"""Parse defects, and what fixes them.

Each fix removed people the page does not print or restored people it does:

* **A repeat mark in the name column repeats the surname, never the name.**
  Volume II's Br. 356 prints rows of the shape ``2769. „ Lazo, Mitra``; the
  mark was resolved to the last value the column had held, and eighteen people
  were exported with one given name and father's name, read off a row dozens
  of lines up.
* **Two columns to a page are read one column at a time.**  Prilog 5 (the 127
  people of Čenkovo), Br. 139 and Br. 60 were read one printed line to a
  person, joining the left entry's surname to the right entry's given name.
* **A ledger is read by its columns.**  Br. 157 (Crna kuća) had its place
  column read into the names: 73 of 76 were wrong.
* **A znaci birth place that is a sentence is not a place.**  698 prints
  ``Прислоници: борац Седме српске бригаде``; the place is kept, the sentence
  is not.

The unit tests use constructed rows of the printed shapes; the corpus tests
need the build, are skipped without it, and identify the rows they check by
record identifier rather than by name.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import csv
import os
import unittest
from collections import namedtuple

from acquire.znaci import persons as ZP
from linkkit import declared_lists as D
from linkkit import listparse as LP

HERE = os.path.dirname(os.path.abspath(__file__))
CORPUS = os.path.join(HERE, "..", "..", "build", "exports", "persons.csv")

Cell = namedtuple("Cell", "text")


class ARepeatMarkInTheNameColumn(unittest.TestCase):

    def test_the_name_beside_the_mark_is_the_rows_own(self):
        cells = [Cell("2769."), Cell("„"), Cell("Lazo, Mitra"), Cell("„ V.")]
        types = ["serial", "name", "group", "group"]
        self.assertEqual(LP._name_beside_the_mark(cells, types), " Lazo, Mitra")

    def test_a_given_name_alone_is_enough(self):
        cells = [Cell("116."), Cell('"'), Cell("Josip"), Cell("652")]
        types = ["serial", "name", "regno", "regno"]
        self.assertEqual(LP._name_beside_the_mark(cells, types), " Josip")

    def test_debris_beside_the_mark_names_no_one(self):
        cells = [Cell("148"), Cell("„"), Cell("•t")]
        types = ["serial", "name", "other"]
        self.assertEqual(LP._name_beside_the_mark(cells, types), "")

    def test_a_second_mark_is_not_a_name(self):
        cells = [Cell("12."), Cell("„"), Cell("„ V.")]
        types = ["serial", "name", "group"]
        self.assertEqual(LP._name_beside_the_mark(cells, types), "")


class TwoColumnsToAPage(unittest.TestCase):

    def test_a_line_is_cut_at_the_gutter(self):
        self.assertEqual(
            D._split_line(" 1. Popović Mitar                     17. Grubišić Ilija"),
            (" 1. Popović Mitar", "17. Grubišić Ilija"))

    def test_a_right_hand_serial_left_before_the_gap_goes_right(self):
        left, right = D._split_line(
            " 5. Bergman Otto, r. 1925 u Bremmen, 27.        Mayer Kurt, r. 1934 u")
        self.assertEqual(right, "27. Mayer Kurt, r. 1934 u")
        self.assertTrue(left.endswith("Bremmen,"))

    def test_a_line_printed_only_on_the_right(self):
        self.assertEqual(D._split_line("                                      Grubišić Savo"),
                         ("", "Grubišić Savo"))

    def test_a_short_line_has_no_right_column(self):
        self.assertEqual(D._split_line("    Popović Ranko"), ("    Popović Ranko", ""))


class ALedger(unittest.TestCase):

    def test_the_name_is_the_first_column(self):
        self.assertEqual(D._ledger_name(
            "HUSKIČ Edhem          29 g.   B. Luka     tehnićar\nsin Hasana  islam"),
            "HUSKIČ Edhem")

    def test_a_surname_alone_takes_the_given_name_from_the_next_line(self):
        self.assertEqual(D._ledger_name(
            "BEŠIREVIC          23 g.      B. Luka\nSafija               islam"),
            "BEŠIREVIC Safija")

    def test_a_double_surname_in_capitals_does_too(self):
        self.assertEqual(D._ledger_name(
            "MUJIĆ BAŠIĆ       27 g.   B. Luka     brijač\nRefik            islam"),
            "MUJIĆ BAŠIĆ Refik")

    def test_a_relation_on_the_next_line_is_not_a_name(self):
        self.assertEqual(D._ledger_name("KAPIDŽIJA          25 g.\nsin Ibre  islam"),
                         "KAPIDŽIJA")


class ASentenceIsNotABirthPlace(unittest.TestCase):

    def test_the_repair_is_declared(self):
        self.assertIn("place_sentence", ZP.REPAIRS)

    def test_the_place_before_the_sentence_is_kept(self):
        for cell, place in (("Прислоници: борац Седме српске бригаде", "Прислоници"),
                            ("Kruševac. Nestao", "Kruševac"),
                            ("Prijedor Poginuo", "Prijedor"),
                            ("Нова Варош. Погинуо на Дрини", "Нова Варош")):
            with self.subTest(cell=cell):
                self.assertEqual(ZP._refuse_a_sentence(cell), (place, "salvaged"))

    def test_a_sentence_with_no_place_is_cleared(self):
        for cell in ("стрељали га Немци", "Ostali podaci nepoznati", "Poginuo",
                     "član KPJ"):
            with self.subTest(cell=cell):
                self.assertEqual(ZP._refuse_a_sentence(cell), (None, "cleared"))

    def test_villages_that_look_like_words_are_kept(self):
        # Borač folds to "borac" (a fighter) without its diacritic; Bila is
        # also the verb "was"; "je" is a fragment of a split word in 782
        for cell in ("Borač", "Bila", "Хан Била", "Opat je selo", "Rečica ob Savinji"):
            with self.subTest(cell=cell):
                self.assertEqual(ZP._refuse_a_sentence(cell), (cell, ""))

    def test_the_year_word_before_a_place_comes_off(self):
        self.assertEqual(ZP._refuse_a_sentence("godine na Husinu"),
                         ("na Husinu", "prefix"))


@unittest.skipUnless(os.path.exists(CORPUS), "needs build/exports/persons.csv")
class InTheCorpus(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        with open(CORPUS, encoding="utf8") as fh:
            cls.rows = list(csv.DictReader(fh))

    def _doc(self, key):
        return [r for r in self.rows if r["document_key"] == key]

    def _row(self, record_id):
        found = [r for r in self.rows if r["record_id"] == record_id]
        self.assertEqual(len(found), 1, record_id)
        return found[0]

    def test_no_stale_name_is_repeated_down_br_356(self):
        """The row whose given name and father were being copied down the
        column, identified by its record and not by the name it prints."""
        printed = self._row("knjiga2/main-356/L2484.0")
        pair = (printed["given_name"], printed["father_name"])
        self.assertTrue(all(pair))
        same = [r for r in self._doc("main-356")
                if (r["given_name"], r["father_name"]) == pair]
        self.assertLessEqual(len(same), 1)       # the one row that prints it

    def test_the_127_people_of_cenkovo(self):
        self.assertEqual(len(self._doc("prilog-005")), 127)

    def test_br_139_names_its_24(self):
        """Read a column at a time, each row's surname and given name stand
        side by side in the printed text of that same row."""
        rows = self._doc("main-139")
        self.assertEqual(len(rows), 24)
        self.assertIn("knjiga1/main-139/L14.13", {r["record_id"] for r in rows})
        for r in rows:
            with self.subTest(record=r["record_id"]):
                self.assertTrue(r["surname"] and r["given_name"])
                self.assertIn(f"{r['surname']} {r['given_name']}", r["row_raw"])

    def test_a_repeat_mark_with_a_given_name_beside_it_keeps_it(self):
        """Br. 113 prints a repeat mark and the given name Josip on the row
        after the one that prints the surname."""
        above = self._row("knjiga3/main-113/L93.0")
        row = self._row("knjiga3/main-113/L94.0")
        self.assertEqual(row["given_name"], "Josip")
        self.assertEqual(row["surname"], above["surname"])
        self.assertIn("surname_inherited", row["flags"])


if __name__ == "__main__":
    unittest.main()


class TheVariantsSidecarIsCheckedAgainstItsOwnBuild(unittest.TestCase):
    """Its expectations were constants from an early-September build, so every
    later build's correct sidecar was refused and a stale one kept showing."""

    def test_no_constants_are_left(self):
        from export import variants
        self.assertFalse(hasattr(variants, "KNOWN"))

    @unittest.skipUnless(os.path.exists(os.path.join(
        HERE, "..", "..", "build", "analysis", "fs_crossref_stats.json")), "needs the build")
    def test_the_expectations_are_the_builds_own(self):
        import json
        from analysis.paths import Paths
        from export import variants
        paths = Paths()
        got = variants.known(paths, "jms__mg64")
        with open(os.path.join(paths.analysis, "fs_crossref_stats.json"), encoding="utf8") as fh:
            v = json.load(fh)["linkages"]["jms__mg64"]["by_verdict"]
        self.assertEqual(got["fs_verdicts"]["E"], v["at_or_above_the_upper_threshold"])
        self.assertIsNone(variants.known(paths, "romano__jms"))
