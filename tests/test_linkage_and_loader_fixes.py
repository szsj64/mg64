# -*- coding: utf-8 -*-
"""Linkage- and loader-side fixes, each pinned on the case that found it.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import unittest

from linkkit import keys, namenorm, patronymic
from sources import znaci


class TheShortFormTableFires(unittest.TestCase):
    """``Mihajlo = Mihailo`` equated nothing: the variant table had already
    turned mihajlo into mihael before the short forms were consulted."""

    def test_mihajlo_mihailo_mikailo_mihael_are_one_name(self):
        folded = {namenorm.prepare_name(f"{n} Petrović")
                  for n in ("Mihajlo", "Mihailo", "Mikailo", "Mihael")}
        self.assertEqual(len(folded), 1)

    def test_the_other_entries_are_as_they_were(self):
        self.assertEqual(namenorm.prepare_name("Stevo"), namenorm.prepare_name("Stevan"))
        self.assertEqual(namenorm.prepare_name("Jovo"), namenorm.prepare_name("Jovan"))
        self.assertNotEqual(namenorm.prepare_name("Marko"), namenorm.prepare_name("Mirko"))


class APlaceholderNameIsNotANameKey(unittest.TestCase):

    def test_the_markers(self):
        for name in ("Nn Abinun", "Nn-dijete Kovač", "N. N. Petrović", "Nepoznato Nikolić"):
            with self.subTest(name=name):
                self.assertTrue(keys.names_no_one({"name_full": name}))

    def test_names_that_merely_look_like_them(self):
        for name in ("Nikola Nikolić", "N. Nikola", "Nena Nnić", "Ana Nepoznatović"):
            with self.subTest(name=name):
                self.assertFalse(keys.names_no_one({"name_full": name}))

    def test_two_such_records_never_pair(self):
        from linkkit.config import LinkConfig
        from linkkit.linkage import group_records
        recs = [{"record_id": "a", "name_full": "Nn Jurković"},
                {"record_id": "b", "name_full": "Ivan Jurković"}]
        groups = group_records(recs, LinkConfig())
        self.assertEqual([r["record_id"] for g in groups.values() for r in g], ["b"])


class ANameInFragmentsIsNotLoaded(unittest.TestCase):

    def test_fragments(self):
        for surname, given in (("ПЕ", "ТРОВИЋМ"), ("DE", "RENATO"), ("RADMAN", "D"),
                               ("Н.", "Н."), ("Vukić", "R")):
            with self.subTest(surname=surname, given=given):
                self.assertTrue(znaci.name_in_fragments(
                    {"surname": surname, "given_name": given}))

    def test_short_real_names_are_kept(self):
        for surname, given in (("Kon", "Ela"), ("Ćuk", "Ivo"), ("Papo", "Rina")):
            with self.subTest(surname=surname, given=given):
                self.assertFalse(znaci.name_in_fragments(
                    {"surname": surname, "given_name": given}))


class ASourcesOwnReviewedGenitives(unittest.TestCase):
    """Romano, made one converter with the rest, keeps its hand-reviewed table,
    and only its own."""

    TABLE = {"ota": "oto", "julija": "julije", "moše": "mošo", "mose": "mosa",
             "sime": "sima"}

    def test_the_table_decides_where_it_speaks(self):
        lex = {"ota": 50, "oto": 10, "julija": 40, "julije": 5}
        self.assertEqual(patronymic.to_nominative("Ota", lex, reviewed=self.TABLE), "Oto")
        self.assertEqual(patronymic.to_nominative("Julija", lex, reviewed=self.TABLE), "Julije")

    def test_entries_are_matched_as_printed_not_folded(self):
        self.assertEqual(patronymic.to_nominative("Moše", {}, reviewed=self.TABLE), "Mošo")
        self.assertEqual(patronymic.to_nominative("Mose", {}, reviewed=self.TABLE), "Mosa")
        # Šime is not "sime": the table does not speak, the rules do
        self.assertNotEqual(patronymic.to_nominative("Šime", {"šime": 9},
                                                     reviewed=self.TABLE), "Sima")

    def test_without_the_table_nothing_changes(self):
        lex = {"ota": 50, "oto": 10}
        self.assertEqual(patronymic.to_nominative("Ota", lex), "Ota")


class TheRomanoParserNoLongerCallsSilenceSurvival(unittest.TestCase):

    def test_the_status_word(self):
        import inspect
        from acquire.crossref.romano import parse
        source = inspect.getsource(parse.parse_entry)
        self.assertIn('"no death stated"', source)
        self.assertNotIn('else "survived"', source)


class TheAuschwitzCertificates(unittest.TestCase):

    def test_religion_is_not_filed_as_nationality(self):
        import inspect
        from sources import crossref
        source = inspect.getsource(crossref.load_auschwitz)
        self.assertNotIn('nationality=get("Religion")', source)
        self.assertIn('"religion": get("Religion")', source)

    def test_german_exonyms_and_the_ambiguous_one(self):
        from sources import crossref
        self.assertEqual(crossref.GERMAN_PLACES["agram"], "Zagreb")
        self.assertNotIn("marburg", crossref.GERMAN_PLACES)
        self.assertNotIn("monaco", crossref.ITALIAN_PLACES)


if __name__ == "__main__":
    unittest.main()


class PizzutiDatesThePersonAlive(unittest.TestCase):
    """What the internment file prints, used as evidence and never presumed."""

    def test_the_latest_dated_year(self):
        from sources import crossref as X
        row = {"internment_path": "Ad Alberobello (BA) il 28.07.1940. A Ferramonti il 14.07.1942",
               "last_internment_location": "Campagna 17.06.1943",
               "post_liberation": "Bari 26.02.1945"}
        self.assertEqual(X._pizzuti_alive_year(row), 1945)

    def test_source_codes_are_not_a_place(self):
        from sources import crossref as X
        self.assertFalse(X._names_a_place_after_liberation({"post_liberation": "H12,ITS,LDM,MG"}))
        self.assertTrue(X._names_a_place_after_liberation({"post_liberation": "Svizzera"}))

    def test_a_place_after_liberation_is_a_survival_unless_a_death_is_stated(self):
        from linkkit import fate
        from sources import crossref as X
        survived = X._pizzuti_fate({"deported_outcome": "Ne", "post_liberation": "Bari 1944"})
        self.assertEqual(fate.record_fate({"fate": survived}), fate.SURVIVED)
        died = X._pizzuti_fate({"deported_outcome": "Da Nije preživio",
                                "post_liberation": "Bari 16.08.1944"})
        self.assertEqual(died, "Da Nije preživio")


class LifeAfterTheStatedDeath(unittest.TestCase):

    def test_its_own_verdict_and_it_diverges(self):
        from analysis import verifiability as V
        rec = {"death_place": "", "fate": "", "extra": {"alive_in_year": 1943}}
        self.assertEqual(V.external_verdict(rec, 1942), V.EXTERNAL_ALIVE_AFTER)
        self.assertEqual(V.external_verdict(rec, 1943), V.EXTERNAL_SILENT)
        self.assertEqual(V.external_verdict(rec, None), V.EXTERNAL_SILENT)
        # a place, when stated, still says more
        named = {"death_place": "Auschwitz", "fate": "", "extra": {"alive_in_year": 1943}}
        self.assertEqual(V.external_verdict(named, 1942), V.EXTERNAL_ELSEWHERE)


class TheFormsTheListItselfEquates(unittest.TestCase):
    """The equivalences reviewed in name_equivalences_review.md."""

    def test_chains_close(self):
        for a, b in (("Jovica", "Jovan"), ("Jure", "Đorđe"), ("Dmitar", "Dimitrije"),
                     ("Pajo", "Pavao"), ("Abraham", "Avram")):
            with self.subTest(a=a, b=b):
                self.assertEqual(namenorm.prepare_name(a), namenorm.prepare_name(b))

    def test_fathers_only_forms_do_not_touch_names(self):
        self.assertEqual(namenorm.prepare_father("Sava"), namenorm.prepare_father("Savo"))
        self.assertNotEqual(namenorm.prepare_name("Sava"), namenorm.prepare_name("Savo"))
        self.assertEqual(namenorm.prepare_father("Milana"), namenorm.prepare_father("Milan"))

    def test_the_rejected_stay_apart(self):
        for a, b in (("Marko", "Mirko"), ("Mile", "Milan"), ("Rade", "Radovan"),
                     ("Stevo", "Stjepan"), ("Isak", "Izidor"), ("Salamon", "Samuel")):
            with self.subTest(a=a, b=b):
                self.assertNotEqual(namenorm.prepare_father(a), namenorm.prepare_father(b))

    def test_the_father_key_and_the_readings_fold_alike(self):
        from linkkit.config import LinkConfig
        cfg = LinkConfig(prepare_names=True)
        self.assertEqual(keys.father_key({"father_name": "Sava"}, cfg),
                         keys.father_fold(cfg)("Savo"))


class PresenceIsNotDeath(unittest.TestCase):

    def test_a_roster_at_the_camp_without_a_death(self):
        from analysis import verifiability as V
        roster = {"death_place": "Jasenovac", "fate": "", "death_year": "", "extra": {}}
        self.assertEqual(V.external_verdict(roster, 1942), V.EXTERNAL_PRESENT)

    def test_a_stated_death_there_agrees(self):
        from analysis import verifiability as V
        lexicon = {"death_place": "Jasenovac", "fate": "", "death_year": "1942", "extra": {}}
        self.assertEqual(V.external_verdict(lexicon, 1942), V.EXTERNAL_AGREES_CAMP)
        book = {"death_place": "Jasenovac", "fate": "ubijen", "death_year": "", "extra": {}}
        self.assertEqual(V.external_verdict(book, None), V.EXTERNAL_AGREES_CAMP)

    def test_death_certificates_state_a_death(self):
        import inspect
        from sources import crossref
        self.assertIn('fate="umro"', inspect.getsource(crossref.load_auschwitz))


class ADeathYearIsAStatedDeathEverywhere(unittest.TestCase):
    """The survival tally (Figure 11) and the verdicts call the same records
    deaths: a lexicon's death year with no fate word is one."""

    def test_the_two_year_tests_agree(self):
        from analysis import triangulate as T, verifiability as V
        for value in ("1942", "1942-05-01", " 1941", "", None, "194", "nepoznato",
                      "c. 1942", 1943, "1942?"):
            with self.subTest(value=value):
                self.assertEqual(T._states_a_year(value), V._year(value) is not None)

    def test_the_tally_counts_the_year(self):
        import inspect
        from analysis import triangulate as T
        src = inspect.getsource(T.main)
        self.assertIn("states_a_death_by_its_year_alone", src)


class TheRememberedFoldIsTheFold(unittest.TestCase):
    """prepare_name / prepare_father are cached on the string (a
    speed-up); a cached answer must be the answer."""

    SAMPLES = ("Ražokrak Ilija", "Mihajlo Petrović", "Nn Abinun", "ЈОВАН Марковић",
               "Heinrih", "Avramovicj", "Stevo", "Sava", "", "Đemal-Hodžić Ante",
               "szsj64*stevo,1906", "O'Brien", "Schwartz Müller")

    def test_same_as_uncomputed(self):
        for s in self.SAMPLES:
            for syn in (True, False):
                with self.subTest(s=s, syn=syn):
                    self.assertEqual(namenorm.prepare_name(s, syn),
                                     namenorm.prepare_name.__wrapped__(s, syn))
                    self.assertEqual(namenorm.prepare_father(s, use_synonyms=syn),
                                     namenorm.prepare_father.__wrapped__(s, use_synonyms=syn))

    def test_keyword_and_positional_agree(self):
        self.assertEqual(namenorm.prepare_name("Stevo", use_synonyms=False),
                         namenorm.prepare_name("Stevo", False))

    def test_over_the_principal_lists(self):
        import os
        from analysis.paths import Paths
        from linkkit import records
        try:
            from analysis import corpus as C
            corpus = C.Corpus(Paths(None))
            names = {records.full_name(r) for r in corpus.jms()}
            names |= {str(r.get("father_name") or "") for r in corpus.jms()}
        except (FileNotFoundError, SystemExit, OSError):
            self.skipTest("no build")
        for s in sorted(names):
            self.assertEqual(namenorm.prepare_name(s), namenorm.prepare_name.__wrapped__(s), s)
            self.assertEqual(namenorm.prepare_father(s), namenorm.prepare_father.__wrapped__(s), s)
