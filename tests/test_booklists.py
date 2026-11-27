# -*- coding: utf-8 -*-
"""The five local memorial books: the readers, the loader, the independence rule.

Every case has the shape of a line printed in the book -- its layout,
abbreviations and OCR slips -- so a test that fails names a kind of line the
reader no longer reads as the book prints it.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

import unittest

from acquire.booklists import baic, dizdarevic, miljkovic
from acquire.booklists.registry import BOOKS
from analysis import corpus as corpus_module
from analysis import verifiability
from sources import booklists


class Registry(unittest.TestCase):

    def test_every_book_is_a_crossref_source_with_a_title(self):
        for book in booklists.BOOKS:
            with self.subTest(book=book):
                self.assertIn(book, corpus_module.CROSSREF_SOURCES)
                self.assertIn(book, corpus_module.TITLES)
                self.assertIn(book, BOOKS)

    def test_every_file_is_pinned_by_a_full_sha256(self):
        for book in BOOKS.values():
            for url, digest in book.files:
                with self.subTest(url=url):
                    self.assertTrue(url.startswith("https://znaci.org/"))
                    self.assertEqual(len(digest), 64)

    def test_the_loader_and_the_registry_name_the_same_jms_tags(self):
        for book in booklists.BOOKS:
            with self.subTest(book=book):
                folded = {t.replace("ž", "z") for t in BOOKS[book].jms_tags}
                self.assertTrue(set(booklists.JMS_TAGS[book]) <= folded)


class TheLoaderRefusesRepeatedIdentifiers(unittest.TestCase):

    def test_a_repeated_identifier_is_an_error(self):
        import json, tempfile, os
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "baic.json")
            row = {"record_id": "baic/killed/x/1", "list": "killed", "surname": "A"}
            with open(path, "w") as fh:
                json.dump({"book": "baic", "rows": [row, row]}, fh)
            with self.assertRaises(ValueError):
                booklists.load(path, "baic")


class Independence(unittest.TestCase):

    def _jms(self, tags):
        return {"source": "jms", "record_id": "jms/1", "alt_text": tags, "extra": {}}

    def test_a_list_entry_declaring_the_book_is_not_checked_by_it(self):
        rec = {"source": "baic", "extra": {}}
        self.assertTrue(verifiability.cited_by_the_list("baic", rec, self._jms("szsj64; vrg-žj")))

    def test_a_tag_with_a_page_run_on_is_still_the_tag(self):
        rec = {"source": "lukic", "extra": {}}
        self.assertTrue(verifiability.cited_by_the_list("lukic", rec, self._jms("lukic0198")))

    def test_another_book_s_tag_does_not_withhold_the_check(self):
        # Lukic, not Baic: Baic is withheld whatever the tags
        rec = {"source": "lukic", "extra": {}}
        self.assertFalse(verifiability.cited_by_the_list("lukic", rec, self._jms("szsj64; vrg-zj")))

    def test_miljkovic_is_never_cited_by_the_list(self):
        rec = {"source": "miljkovic", "extra": {}}
        self.assertFalse(verifiability.cited_by_the_list("miljkovic", rec, self._jms("lukic; sam-bd")))

    def test_romano_is_one_of_the_list_s_own_sources(self):
        # ROM-J in the list's key
        rec = {"source": "romano", "extra": {}}
        self.assertTrue(verifiability.cited_by_the_list("romano", rec, self._jms("rom-j")))
        self.assertTrue(verifiability.cited_by_the_list("romano", rec, self._jms("yad-v; rom-j")))

    def test_cendo_is_one_of_the_list_s_own_sources(self):
        # MŠ-ŽID (Švob 2004, CENDO) and ŽOZ in the list's key
        rec = {"source": "cendo", "extra": {}}
        for tags in ("ms-zid", "ms.zid", "zoz", "zoz992", "szsj64; ms-zid"):
            with self.subTest(tags=tags):
                self.assertTrue(verifiability.cited_by_the_list("cendo", rec, self._jms(tags)))
        for tags in ("ab-zid", "dk-zid", "szsj64", ""):
            with self.subTest(tags=tags):
                self.assertFalse(verifiability.cited_by_the_list("cendo", rec, self._jms(tags)))

    def test_the_tags_that_only_look_like_romano(self):
        # Acković's DA-ROM and Vranješ's MV-ROM are other books
        rec = {"source": "romano", "extra": {}}
        for tags in ("da-rom", "mv-rom", "đm-rom", "rom-jas", "yad-v"):
            with self.subTest(tags=tags):
                self.assertFalse(verifiability.cited_by_the_list("romano", rec, self._jms(tags)))

    def test_the_vrginmost_book_is_withheld_altogether(self):
        # it may draw on the register's own data
        rec = {"source": "baic", "extra": {}}
        self.assertTrue(verifiability.cited_by_the_list("baic", rec, self._jms("szsj64")))
        self.assertTrue(verifiability.cited_by_the_list("baic", rec, self._jms("")))

    def test_dizdarevic_s_later_derventa_book(self):
        rec = {"source": "dizdarevic", "extra": {}}
        self.assertTrue(verifiability.cited_by_the_list("dizdarevic", rec, self._jms("md-rev")))


class AgreementByCitation(unittest.TestCase):
    """The split behind the paper's sentence on CENDO."""

    class _Corpus:
        def __init__(self, jms):
            self._jms = jms

        def jms(self):
            return self._jms

    def _jms(self, rid, tags):
        return {"record_id": rid, "death_year": "1942",
                "alt_text": tags, "extra": {"sources": tags}}

    def _cendo(self, rid, place):
        return {"record_id": rid, "source": "cendo", "death_place": place,
                "death_year": "1942", "fate": "ubijen", "extra": {}}

    def test_the_two_groups_are_counted_apart_and_pairs_once(self):
        jms = [self._jms("jms/1", "MŠ-ŽID*=532"), self._jms("jms/2", "SZSJ64")]
        a, b = self._cendo("cendo/1", "Jasenovac"), self._cendo("cendo/2", "Sisak")
        cov = {s: {"jms": {}} for s in corpus_module.CROSSREF_SOURCES}
        cov["cendo"]["jms"] = {"jms/1": [(a, ("birth_year",), False),
                                         (a, ("birth_year",), False)],
                               "jms/2": [(b, ("birth_year",), False),
                                         (b, (), False)]}
        out = verifiability.agreement_by_citation(self._Corpus(jms), cov, 1)
        self.assertEqual(out["cendo"]["entries_citing_it"]["pairs"], 1)
        self.assertEqual(out["cendo"]["entries_citing_it"]["verdicts"]["agrees_camp"], 1)
        self.assertEqual(out["cendo"]["entries_not_citing_it"]["pairs"], 1)
        self.assertEqual(
            out["cendo"]["entries_not_citing_it"]["verdicts"]["names_other_place"], 1)

    def test_the_totals_count_pairs_and_distinct_entries(self):
        jms = [self._jms("jms/1", "MŠ-ŽID*=532"), self._jms("jms/2", "SZSJ64")]
        a = self._cendo("cendo/1", "Sisak")
        b, c = self._cendo("cendo/2", "Sisak"), self._cendo("cendo/3", "Zagreb")
        cov = {s: {"jms": {}} for s in corpus_module.CROSSREF_SOURCES}
        cov["cendo"]["jms"] = {"jms/1": [(a, ("birth_year",), False)],
                               "jms/2": [(b, ("birth_year",), False),
                                         (c, ("birth_year",), False)]}
        out = verifiability.citation_totals(self._Corpus(jms), cov, 1)
        cited, uncited = out["by_a_source_the_entry_cites"], out["by_a_source_it_does_not_cite"]
        self.assertEqual(cited["pairs_naming_another_place"], 1)
        self.assertEqual(uncited["pairs_naming_another_place"], 2)
        self.assertEqual(uncited["entries_naming_another_place"], 1)
        self.assertEqual(out["either"]["entries_naming_another_place"], 2)

    def test_a_source_nobody_cites_and_the_withheld_book_are_absent(self):
        cov = {s: {"jms": {}} for s in corpus_module.CROSSREF_SOURCES}
        out = verifiability.agreement_by_citation(self._Corpus([]), cov, 1)
        self.assertEqual(out, {})


class Dizdarevic(unittest.TestCase):

    def _read(self, section, text):
        rows, unread = [], []
        entry = {"section": section, "serial": 1, "text": text, "page": 1, "area": "Agići"}
        orig = dizdarevic._entries
        dizdarevic._entries = lambda pages: iter([entry])
        try:
            rows, unread = dizdarevic.read([])
        finally:
            dizdarevic._entries = orig
        return rows[0]

    def test_a_victim_with_father_in_the_genitive(self):
        r = self._read("victims", "Bjelić Mile Dušan rođ. 1906 u Miškovcima poginuo u Sl. Požegi.")
        self.assertEqual((r["surname"], r["father_name"], r["given_name"]), ("Bjelić", "Mile", "Dušan"))
        self.assertEqual(r["birth_year"], "1906")
        self.assertEqual(r["death_place"], "Sl. Požega")

    def test_the_ocr_si_is_read_as_sl(self):
        r = self._read("victims", "Dragić Vase Nikola rođ. 1893. u Žeravcu pogniuo u SI. Požegi.")
        self.assertEqual(r["death_place"], "Sl. Požega")

    def test_a_prisoner_living_after_the_war(self):
        r = self._read("prisoners", "Lukić Ilije Zdravko uhapšen 7. 1943—5. 1945. Jasenovac živi u Derventi.")
        self.assertEqual(r["fate"], "živi")
        self.assertEqual(r["held_in"], "Jasenovac")
        self.assertEqual(r["death_place"], "")

    def test_a_prisoner_who_died_after_the_war_survived_it(self):
        r = self._read("prisoners", "Tešić Đure Stojanka uhapšena 9. 1941—5. 1945. Srbija umrla 1968. godine.")
        self.assertEqual(r["fate"], "umro nakon rata")

    def test_a_glued_entry_is_split_at_the_next_serial(self):
        parts = dizdarevic._split_glued({"serial": 281, "section": "victims", "page": 1, "area": "",
                                         "text": "Kovačević Rade rođ. u B. Lužanima. 282. llić Petra Jela rođ. u B. Lužanima."})
        self.assertEqual([p["serial"] for p in parts], [281, 282])


class Baic(unittest.TestCase):

    def test_the_head_of_an_entry(self):
        h = baic._HEAD.match("KORDIĆ Nikole SAVKA, 1914, Srpkinja, zemljoradnica. Odvedena 2. 1. 1942.")
        self.assertEqual((h.group("surname"), h.group("father"), h.group("given")),
                         ("KORDIĆ", "Nikole", "SAVKA"))

    def test_a_letter_spaced_name_is_closed_up(self):
        self.assertEqual(baic._unspace("Č E G A R Pere S T E V O"), "ČEGAR Pere STEVO")

    def test_a_camp_is_taken_as_printed(self):
        self.assertEqual(baic._death_place("Odvedena 2. 1. 1942. i ubijena od ustaša u logoru Stara Gradiška.")[1],
                         "Stara Gradiška")
        self.assertEqual(baic._death_place("Pošao u Karlovac 19. 3. 1942. i ubijen od ustaša u Jasenovcu.")[1],
                         "Jasenovac")

    def test_a_district_village_in_the_locative(self):
        self.assertEqual(baic._village("Lasinjskom Sjeničaku"), "Lasinjski Sjeničak")

    def test_near_is_not_at(self):
        # "kod Banskog Kovačevca" says near, in the genitive: no place is claimed
        self.assertEqual(baic._death_place("Ubijen od ustaša 24. 12. 1941. kod Banskog Kovačevca.")[1], "")


class Miljkovic(unittest.TestCase):

    def _entries(self, line):
        return [m for m in miljkovic._ENTRY.finditer(line)]

    def test_two_columns_on_one_line(self):
        ms = self._entries(" 1. Arbutin Mile Petar 1905/41               46. Čavka Stevan Rade 1903/43")
        self.assertEqual([m.group("n") for m in ms], ["1", "46"])
        self.assertEqual(ms[0].group("dy"), "41")

    def test_an_entry_with_no_years_ends_at_the_column_gap(self):
        ms = self._entries(" 19. Sredić Jovo Mirko                 40. Delalić Mujo Husein 1912/44")
        self.assertEqual(ms[0].group("name"), "Sredić Jovo Mirko")

    def test_the_slash_the_scan_lost(self):
        ms = self._entries(miljkovic.normalize(
            "326. Rodić Mile Danilo 186941                 7. Vukadinović Lazo Simo 1904/41"))
        self.assertEqual((ms[0].group("by"), ms[0].group("dy")), ("1869", "41"))

    def test_an_abbreviated_heading_is_written_out(self):
        self.assertEqual(miljkovic._expand("BOS. BOJNA"), "Bosanska Bojna")


class Loader(unittest.TestCase):

    def test_list_decides_the_fate(self):
        self.assertEqual(booklists._fate("baic", {"list": "typhus"})[0], "umro od tifusa")
        self.assertEqual(booklists._fate("miljkovic", {"list": "fighters"})[0], "poginuo kao borac")
        self.assertEqual(booklists._fate("dizdarevic", {"list": "prisoners", "fate": "živi"})[0], "preživio")

    def test_sex_from_the_nationality_word(self):
        self.assertEqual(booklists._sex({"nationality": "Srpkinja"}), "F")
        self.assertEqual(booklists._sex({"nationality": "Hrvatica"}), "F")
        self.assertEqual(booklists._sex({"nationality": "Ciganin"}), "M")
        self.assertEqual(booklists._sex({}), "")


if __name__ == "__main__":
    unittest.main()


class EveryLinkageSourceResolvesThroughTheCorpus(unittest.TestCase):
    """The five books are served by ``Corpus.get``, not as attributes; an
    exporter that looked sources up with ``getattr(corpus, name)`` stopped at
    the first of them (review pages per linkage)."""

    def test_no_exporter_looks_a_source_up_as_an_attribute(self):
        import os, re
        root = os.path.join(os.path.dirname(__file__), "..", "export")
        for name in os.listdir(root):
            if name.endswith(".py"):
                with open(os.path.join(root, name), encoding="utf-8") as fh:
                    text = fh.read()
                with self.subTest(module=name):
                    self.assertIsNone(re.search(r"getattr\(\s*(?:run\.)?corpus\s*,", text))

    def test_every_linkage_side_is_a_source_get_accepts(self):
        from analysis import link_all
        for link in link_all.linkages():
            for side in (link.left, link.right):
                with self.subTest(source=side):
                    self.assertIn(side, corpus_module.ALL_SOURCES)
