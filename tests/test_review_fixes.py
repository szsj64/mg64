# -*- coding: utf-8 -*-
"""Rules that are easy to get subtly wrong, each pinned.

* a znaci.org roster is withheld as a check only for a list entry citing that
  roster's own book (``verifiability.CITED_ROSTER_BY_TAG``);
* a checked pair is divergent if ANY independent source dissents
  (``verifiability.PAIR_PRIORITY``), and the leave-one-source-out recount
  reproduces the headline when nothing is left out;
* what the list quotes from the register, for a differing pair
  (``aggregate.quoted_register_place``);
* a year written after a date or a verb of dying, or equal to the death year,
  is no second birth year (``age_heaping.variant_birth_years``);
* placeholder names are no twins (``dq_audit.indistinguishable``).

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

import unittest

from analysis import aggregate, age_heaping, dq_audit, verifiability as v


def _jms(alt="", **extra):
    return {"record_id": "jms/1", "source": "jms", "alt_text": alt, **extra}


def _znaci(roster):
    return {"record_id": "znaci/1", "source": "znaci", "extra": {"roster": roster}}


class TheRosterRule(unittest.TestCase):

    def test_an_entry_citing_the_tuzla_book_is_not_checked_by_that_roster(self):
        self.assertTrue(v.cited_by_the_list("znaci", _znaci("144"), _jms("SPO-TU=12")))

    def test_it_is_still_checked_by_every_other_roster(self):
        self.assertFalse(v.cited_by_the_list("znaci", _znaci("193"), _jms("SPO-TU=12")))

    def test_an_entry_citing_nothing_is_checked_by_any_roster(self):
        self.assertFalse(v.cited_by_the_list("znaci", _znaci("144"), _jms("SZSJ64*X")))

    def test_the_four_books_are_the_four_found(self):
        self.assertEqual(v.CITED_ROSTER_BY_TAG,
                         {"spo-tu": "144", "sca-cg": "193", "imnor": "803",
                          "tr-tri": "69_14"})


class AnyDissent(unittest.TestCase):

    def test_one_dissent_outweighs_one_agreement(self):
        evidence = [{("cendo", v.EXTERNAL_AGREES_CAMP), ("lukic", v.EXTERNAL_ELSEWHERE)}]
        self.assertEqual(v._divergence(evidence), (1, 1))

    def test_presence_and_silence_are_not_definite(self):
        evidence = [{("miletic", v.EXTERNAL_PRESENT)}, {("znaci", v.EXTERNAL_SILENT)}]
        self.assertEqual(v._divergence(evidence), (0, 0))

    def test_leaving_a_source_out_recounts_the_pairs_it_decided(self):
        evidence = [{("cendo", v.EXTERNAL_AGREES_CAMP), ("lukic", v.EXTERNAL_ELSEWHERE)},
                    {("lukic", v.EXTERNAL_ELSEWHERE)},
                    {("cendo", v.EXTERNAL_AGREES_CAMP)}]
        self.assertEqual(v._divergence(evidence), (2, 3))
        self.assertEqual(v._divergence(evidence, without="lukic"), (0, 2))
        out = v._leave_one_out(evidence)
        self.assertEqual(out["lowest_when_withdrawn"], "lukic")
        self.assertEqual(out["highest_when_withdrawn"], "cendo")
        self.assertEqual(out["highest_pct"], 100.0)


class WhatTheListQuotes(unittest.TestCase):

    def test_the_camp(self):
        jms = _jms("SZSJ64*BLAN,1918,1942,JASENOVAC")
        self.assertEqual(aggregate.quoted_register_place(jms, {"death_place": "Jadovno"}),
                         "the_camp")

    def test_the_registers_own_place(self):
        jms = _jms("SZSJ64*1918,JADOVNO=12")
        self.assertEqual(aggregate.quoted_register_place(jms, {"death_place": "Jadovno"}),
                         "the_registers_place")

    def test_no_quotation(self):
        self.assertEqual(aggregate.quoted_register_place(_jms("NH-BOS*1917"),
                                                         {"death_place": "Jadovno"}),
                         "no_quotation")


class SecondBirthYears(unittest.TestCase):

    def _read(self, printed, alt, died=None):
        rec = {"birth_year": str(printed), "alt_text": alt, "death_year": died or "",
               "extra": {"conflict_marked": ("birth_year",)}}
        return age_heaping.variant_birth_years([rec])

    def test_a_year_after_a_date_of_death_is_no_birth_year(self):
        out = self._read(1933, "PM-SBB*VID,1933,UBIJEN 22.09.1942")
        self.assertEqual(out["entries_with_a_second_year_read"], 0)

    def test_the_entrys_own_death_year_is_no_birth_year(self):
        out = self._read(1932, "SUB-BG*1944", died="1944")
        self.assertEqual(out["entries_with_a_second_year_read"], 0)

    def test_a_child_born_in_the_war_keeps_its_second_reading(self):
        out = self._read(1943, "UP-44*1942")
        self.assertEqual(out["entries_with_a_second_year_read"], 1)
        self.assertEqual(out["distance_to_the_nearest_second_reading"]["1"], 1)

    def test_the_uniform_expectation_is_reported(self):
        out = self._read(1910, "X*1912")
        self.assertIn("rounding_expected_if_terminal_digits_were_uniform", out)


class Twins(unittest.TestCase):

    def test_placeholder_names_are_no_twins(self):
        rec = {"name_full": "Nn-dijete Arapović", "father_name": "Ivo", "birth_year": "1941",
               "birth_place": "Kozara"}
        self.assertEqual(dq_audit.indistinguishable([dict(rec), dict(rec)]), (0, 0))


if __name__ == "__main__":
    unittest.main()
