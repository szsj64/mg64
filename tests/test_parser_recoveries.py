# -*- coding: utf-8 -*-
"""Four parser recoveries:

1. a Miletić birth year printed after the bare abbreviation "r.";
2. a Miletić birth place printed in prose after the year, in the locative;
3. the declared name order of volume I's Br. 105, 106 and 184;
4. Baić's fate sentence, which was cut at the first full stop.

Each case below has the shape of a line of the exported ``row_raw`` (padded,
where the parser needs five rows before it reads a page as a list, with rows of
the same shape).

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import unittest
from types import SimpleNamespace

from acquire.booklists import baic
from linkkit import declared_lists, listparse


def _parse(lines, book="knjiga1", key="test"):
    book_ns = SimpleNamespace(id=book, volume="I")
    seg = SimpleNamespace(key=key, number="1", series="main", chapter="",
                          title="Spisak logoraša", printed_page=1,
                          signature="Arhiv VII, a. NDH", start_pdf_page=1)
    recs, _report = listparse.parse_document(book_ns, seg, lines, [len(lines)])
    return recs


class TheBareAbbreviation(unittest.TestCase):
    """Item 1: "r." before a year is *rođen*, on terms tighter than the word's."""

    MAIN_090 = [
        "1. Radulović Bogdan, r. 1922. u Kokori,",
        "2. Stevanović Milutin, r. 1903. u Slatini,",
        "3. Arsić Milan, r. 1919. u Kokori,",
        "4. Stevanović Ranko, r. 1912. u Ko-",
        "5. Vukadin Rade, r. 1888. u Dobrnji,",
    ]

    def test_the_year_is_read_and_the_sentence_cut(self):
        people = _parse(self.MAIN_090)
        self.assertEqual([p.birth_year for p in people],
                         ["1922", "1903", "1919", "1912", "1888"])
        self.assertEqual(people[2].name_raw, "Arsić Milan")
        for p in people:
            self.assertIn("birth_year_from_name_cell", p.flags)
            self.assertIn("birth_year_after_abbreviation", p.flags)

    def test_the_regular_expression_refuses_the_other_uses_of_the_letter(self):
        for text in ("đak 5 r. 1941", "đak 5 r. 28. XI. 1941.",
                     "Kovač R. 1920", "r. 1949", "r. 1840", "r. 19201"):
            with self.subTest(text=text):
                self.assertIsNone(listparse._INLINE_BORN.search(text))
        self.assertEqual(listparse._inline_born_year(
            listparse._INLINE_BORN.search("Levi Ana, r. 1893, ul. X")), ("1893", True))
        self.assertEqual(listparse._inline_born_year(
            listparse._INLINE_BORN.search("Levi Ana, rođ. 1893")), ("1893", False))


class TheProseBirthPlace(unittest.TestCase):
    """Item 2: the locative printed straight after the year."""

    def test_the_printed_locative_is_kept_and_a_nominative_set_beside_it(self):
        p = _parse(TheBareAbbreviation.MAIN_090)[4]
        self.assertEqual(p.birth_place, "Dobrnji")
        self.assertEqual(p.birth_place_nom, "Dobrnja")
        self.assertIn("birth_place_from_prose", p.flags)
        self.assertIn("birth_place_nominalized", p.flags)

    def test_a_place_broken_at_the_line_end_is_refused(self):
        p = _parse(TheBareAbbreviation.MAIN_090)[3]
        self.assertIsNone(p.birth_place)
        self.assertNotIn("birth_place_from_prose", p.flags)

    def test_what_the_reader_accepts(self):
        read = listparse.prose_birth_place
        self.assertEqual(read(" godine u Grabovcima opština Ruma, oteran"), "Grabovcima")
        self.assertEqual(read(". u Gornjem Semićaku opština Vrgin Most"), "Gornjem Semićaku")
        self.assertEqual(read(" u Zag- rebu vjere rkt."), "Zagrebu")
        self.assertEqual(read(" u Frankfurt a/M,"), "Frankfurt")
        self.assertEqual(read(" u Dubrovčanima /broj: 1/43."), "Dubrovčanima")

    def test_what_the_reader_refuses(self):
        read = listparse.prose_birth_place
        for text in (" u Ko-",                 # broken, rest on the next line
                     " u Banja",               # the row ends on it
                     " u Bos. No-",            # abbreviation, then a capital
                     " u selu Ljubna",         # not straight after the year
                     ", uhićen u Zagrebu,",   # a later clause
                     " iz Rume"):
            with self.subTest(text=text):
                self.assertIsNone(read(text))

    def test_the_nominative_is_withheld_where_the_ending_does_not_settle_it(self):
        for place in ("Vognju", "Ravnom", "Kotorišću", "Vrabću",
                      "Gornjem Semićaku", "Malim Radincima"):
            with self.subTest(place=place):
                p = listparse.Person(record_id="x")
                listparse.set_prose_birth_place(p, place)
                self.assertEqual(p.birth_place, place)
                self.assertIsNone(p.birth_place_nom)
                self.assertIn("birth_place_nom_withheld", p.flags)

    def test_an_undeclined_foreign_name_is_its_own_nominative(self):
        for place in ("Wien", "Krakau", "Buda", "Sokolovka", "Kolomei"):
            with self.subTest(place=place):
                p = listparse.Person(record_id="x")
                listparse.set_prose_birth_place(p, place)
                self.assertEqual(p.birth_place_nom, place)
                self.assertNotIn("birth_place_nominalized", p.flags)

    def test_a_birth_place_column_is_not_overwritten(self):
        """The year-column route (vol. III, Prilog 15) and a place column."""
        people = _parse([
            "1. Babić Jovo, rođen 1900. u Rumi     1899   Zagreb",
            "2. Cvija Mara, rođena 1901. u Rumi      1898   Zagreb",
            "3. Dukić Pero, rođen 1902. u Rumi     1897   Zagreb",
            "4. Erceg Ana, rođena 1903. u Rumi       1896   Zagreb",
            "5. Filip Ivo, rođen 1904. u Rumi        1895   Zagreb",
        ])
        for p in people:
            with self.subTest(name=p.given_name):
                self.assertNotEqual(p.birth_place, "Rumi")
                self.assertNotIn("birth_place_from_prose", p.flags)

    def test_the_declared_prose_lists_read_it_too(self):
        book = SimpleNamespace(id="knjiga3", volume="III")
        seg = SimpleNamespace(key="main-196", number="196", series="main",
                              title="Odluka", printed_page=600,
                              signature="", start_pdf_page=1)
        lines = [
            "1.) ALEKSIĆ MILAN, tvornički radnik iz Beočina, rođ. 1908. u Beočinu,",
            "sin Đorđa i Jelene, rođ. Popović, broj: 30412/44.",
            "2.) ANDRAŠ FRANJO, trgovac iz Pakraca, rođ. 24. V. 1889. u Končarici,",
            "sin Ane Andraž/broj: 30577/44.",
        ]
        people = declared_lists.parse(book, seg, lines, [len(lines)])
        self.assertEqual([(p.birth_place, p.birth_place_nom) for p in people],
                         [("Beočinu", "Beočin"), ("Končarici", "Končarica")])
        self.assertEqual(people[0].origin_place, "Beočina")


class TheDeclaredNameOrder(unittest.TestCase):
    """Item 3: volume I's Br. 105, 106 and 184, read row by row."""

    MAIN_106 = [
        "1) Ljerka Rosenfeld",
        "2) Olga Weiner",
        "12) Vera Popović",
        "13) Kraus Edita",
        "33) Klara Grünwald",
        "34) Irena „",
        "54) Hofman Terezija",
    ]

    def test_the_three_documents_are_declared(self):
        for key in ("main-105", "main-106", "main-184"):
            with self.subTest(key=key):
                self.assertIsNotNone(declared_lists.name_order("knjiga1", key))
        self.assertIsNone(declared_lists.name_order("knjiga3", "main-105"))

    def test_given_name_first_is_put_right(self):
        people = {p.serial: p for p in _parse(self.MAIN_106, key="main-106")}
        self.assertEqual((people[1].surname, people[1].given_name),
                         ("Rosenfeld", "Ljerka"))
        self.assertIn("name_order_declared", people[1].flags)
        self.assertIn("name_order_reversed", people[1].flags)

    def test_the_ending_still_decides_where_it_speaks(self):
        p = {p.serial: p for p in _parse(self.MAIN_106, key="main-106")}[12]
        self.assertEqual((p.surname, p.given_name), ("Popović", "Vera"))
        self.assertNotIn("name_order_declared", p.flags)

    def test_a_row_declared_by_its_serial_keeps_the_other_order(self):
        people = {p.serial: p for p in _parse(self.MAIN_106, key="main-106")}
        self.assertEqual((people[13].surname, people[13].given_name), ("Kraus", "Edita"))
        self.assertEqual((people[54].surname, people[54].given_name), ("Hofman", "Terezija"))
        self.assertNotIn("name_order_reversed", people[13].flags)

    def test_a_repeat_mark_inherits_the_surname_not_the_given_name(self):
        p = {p.serial: p for p in _parse(self.MAIN_106, key="main-106")}[34]
        self.assertEqual((p.surname, p.given_name), ("Grünwald", "Irena"))
        self.assertIn("surname_inherited", p.flags)

    def test_an_undeclared_document_is_left_as_before(self):
        people = {p.serial: p for p in _parse(self.MAIN_106, key="main-999")}
        self.assertEqual((people[1].surname, people[1].given_name),
                         ("Ljerka", "Rosenfeld"))


class BaicFate(unittest.TestCase):
    """Item 4: the fate sentence is read from its first word."""

    def test_a_semicolon_opens_the_fate(self):
        self.assertEqual(
            baic._split_fate("Srpkinja, zemljoradnica; umrla maja 1943. u Crevarskoj Strani."),
            ("Srpkinja, zemljoradnica", "umrla maja 1943. u Crevarskoj Strani."))

    def test_a_sentence_end_opens_the_fate(self):
        self.assertEqual(
            baic._split_fate("Srpkinja, zemljoradnica. Odvedena 2. 1. 1942. i ubijena."),
            ("Srpkinja, zemljoradnica", "Odvedena 2. 1. 1942. i ubijena."))

    def test_a_stop_after_a_year_before_a_capital_ends_a_sentence(self):
        self.assertEqual(
            baic._split_fate("Hrvat, zemljoradnik, u NOV od 1. marta 1943. Poginuo kao borac.")[1],
            "Poginuo kao borac.")

    def test_a_stop_after_an_ordinal_does_not(self):
        self.assertEqual(
            baic._split_fate("Srbin, zemljoradnik. U NOV stupio u 3. četu 1. KPO; ranjen.")[1],
            "U NOV stupio u 3. četu 1. KPO; ranjen.")

    def test_a_fate_run_on_after_a_comma(self):
        self.assertEqual(
            baic._split_fate("Ciganin, odveden 20. marta 1942. i ubijen u logoru Jasenovac."),
            ("Ciganin", "odveden 20. marta 1942. i ubijen u logoru Jasenovac."))

    def test_with_no_boundary_the_old_split_stands(self):
        self.assertEqual(baic._split_fate("Srbin, zemljoradnik"), ("Srbin, zemljoradnik", ""))

    def test_a_garrison_is_not_where_the_death_was(self):
        self.assertEqual(baic._death_place(
            "ubijen od ustaša iz posade u Rečici, kao odbornik, avgusta 1943. u šumi kod Slunjske Selnice.")[0],
            "kod Slunjske Selnice")
        self.assertEqual(baic._death_place(
            "umrla 18. 3. 1943. nakon povratka iz bjekstva u Čemernici.")[0], "Čemernici")


if __name__ == "__main__":
    unittest.main()
