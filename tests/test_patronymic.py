# -*- coding: utf-8 -*-
"""Fathers printed in the genitive, put back into the nominative.

Every case is one the rosters print.  The attested counts are a small stand-in
for the principal lists' own (the real lexicon is built from 740,938 records by
:meth:`analysis.corpus.Corpus.father_lexicon`); their proportions are the ones
measured there, so each test fails if the rule it guards stops holding.
"""

import unittest

from linkkit import patronymic as P

#: A stand-in for the lists' counts, folded as :func:`patronymic.fold` folds.
LEX = {P.fold(k): v for k, v in {
    "Petar": 16727, "Petra": 1, "Nikola": 20166, "Nikole": 74, "Jovo": 12026,
    "Jova": 496, "Jove": 69, "Savo": 5080, "Sava": 2275, "Save": 23,
    "Mile": 14242, "Milo": 335, "Mila": 57, "Rade": 7651, "Matija": 2123,
    "Matije": 12, "Đurđe": 224, "Đurađ": 1574, "Husein": 332, "Huseina": 1,
    "Pavle": 4648, "Pavla": 32, "Marko": 9000, "Blagoje": 900, "Ivo": 1013,
    "Ive": 203, "Šime": 40, "Šimo": 300, "Krsto": 950, "Krste": 61, "Jakov": 900,
}.items()}


class TheRules(unittest.TestCase):
    """Without the lexicon, the endings alone."""

    def test_the_common_endings(self):
        for printed, nominative in (("Petra", "Petar"), ("Marka", "Marko"),
                                    ("Nikole", "Nikola"), ("Mihajla", "Mihajlo"),
                                    ("Vasilija", "Vasilije"), ("Đorđa", "Đorđe"),
                                    ("Aleksandra", "Aleksandar")):
            with self.subTest(printed=printed):
                self.assertEqual(P.to_nominative(printed), nominative)

    def test_an_initial_and_a_blank_are_left_alone(self):
        self.assertEqual(P.to_nominative("M."), "M.")
        self.assertEqual(P.to_nominative(""), "")

    def test_cyrillic_is_transliterated_first(self):
        self.assertEqual(P.to_nominative("Петра"), "Petar")

    def test_pokojni_is_dropped(self):
        self.assertEqual(P.to_nominative("pok. Ivana"), "Ivan")


class TheListsDecide(unittest.TestCase):
    """With the lexicon: the rules propose, the principal lists dispose."""

    def test_an_ambiguous_genitive_takes_the_form_the_lists_print(self):
        self.assertEqual(P.to_nominative("Save", LEX), "Savo")
        self.assertEqual(P.to_nominative("Jove", LEX), "Jovo")

    def test_a_nominative_the_book_printed_is_kept(self):
        for name in ("Mile", "Rade", "Matija", "Đurđe", "Šime"):
            with self.subTest(name=name):
                self.assertEqual(P.to_nominative(name, LEX), name)

    def test_a_reviewed_list_is_evidence_not_a_veto(self):
        # "matije" stands on one of the reference extraction's nominative lists
        self.assertEqual(P.to_nominative("Matije", LEX), "Matija")

    def test_mila_is_the_genitive_of_milo_not_of_mile(self):
        self.assertEqual(P.to_nominative("Mila", LEX), "Milo")

    def test_possessive_patronymics(self):
        self.assertEqual(P.to_nominative("Markov", LEX), "Marko")
        self.assertEqual(P.to_nominative("Blagojev", LEX), "Blagoje")
        # roster 803 prints the father as a possessive adjective
        self.assertEqual(P.to_nominative("Nikolin", LEX), "Nikola")
        self.assertEqual(P.to_nominative("Jakovljev", LEX), "Jakov")

    def test_the_ocr_reading_pavia_is_pavla(self):
        self.assertEqual(P.to_nominative("Pavia", LEX), "Pavle")

    def test_a_short_genitive(self):
        self.assertEqual(P.to_nominative("Ive", LEX), "Ivo")

    def test_upper_case_is_kept_upper_case(self):
        self.assertEqual(P.to_nominative("PETRA", LEX), "PETAR")


class TheCorpusConverts(unittest.TestCase):

    def test_the_genitive_sources_are_declared(self):
        from analysis import corpus
        self.assertIn("znaci", corpus.Corpus.GENITIVE_FATHER_SOURCES)
        self.assertNotIn("jms", corpus.Corpus.GENITIVE_FATHER_SOURCES)
        self.assertNotIn("mg64", corpus.Corpus.GENITIVE_FATHER_SOURCES)


if __name__ == "__main__":
    unittest.main()
