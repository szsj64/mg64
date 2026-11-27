# -*- coding: utf-8 -*-
"""The repairs to the znaci roster reader.

:mod:`acquire.znaci.persons` names each repair in :data:`persons.REPAIRS`, so
that it can be switched off and the others measured without it.  This file has
one class per repair, and every case in it is an entry in the shape of the
build (``build/znaci/persons/<roster>.csv``, the ``row_raw`` column) with the
roster whose printing it follows.  Each class pins two things: what the repair
reads, and what it must NOT read -- the guard that made it safe, modeled on the
real entry that forced the guard.

Nothing here touches a build;
every case is built from a string.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.  Each keeps the
layout, punctuation, case endings and scan artifacts of the entry it replaced;
the person -- surname, given name, parents, dates -- is invented.
"""

from __future__ import annotations

import unittest

from acquire.znaci import layouts
from acquire.znaci import persons as P
from acquire.znaci import rosters as R
from linkkit import fate


def roster(rid: str, script: str = "latin") -> R.Roster:
    """A registry entry with only the fields this stage reads, built as
    ``test_znaci_persons.roster`` builds it."""
    return R.Roster(id=rid, kind="combat", script=script, title="", parts=(),
                    predecessor_records=0)


def read(rid: str, text: str, script: str = "latin", section: str = "",
         year_first_book: bool = False) -> P.Row:
    """Parse one entry of roster ``rid`` as the driver would."""
    book = roster(rid, script)
    return P.parse_entry({"text": text, "index": 1, "page": 1,
                          "section": section},
                         book, layouts.LAYOUTS.get(rid), P.grammar_for(book),
                         year_first_book)


class Switched(unittest.TestCase):
    """Run a test with only some repairs in force, and restore them after."""

    def only(self, *names: str) -> None:
        # set where persons_row._repair reads it (the stage was split into
        # modules), and on the facade so that it reads the same
        from acquire.znaci import persons_row
        saved = persons_row.REPAIRS
        for module in (persons_row, P):
            module.REPAIRS = frozenset(names)
            self.addCleanup(setattr, module, "REPAIRS", saved)


class EveryRepairCanBeSwitchedOff(Switched):
    """The ablation handle is what every figure in the report was measured
    with, so it has to work: with nothing in force the reader is the reader
    without any repair, entry for entry."""

    def test_the_set_names_the_ten_and_the_one_they_exposed(self):
        self.assertEqual(P.REPAIRS, frozenset({
            "letterspacing", "village_abbrev", "span_place", "parents",
            "nicknames", "double_capture", "ethnonym", "postwar", "dagger",
            "truncated_year", "glued_nob", "dagger_death_place",
            "place_sentence"}))

    def test_the_death_place_behind_a_dagger_is_shipped(self):
        """It agrees 97.81% on its own reach, above the shipped rule's 95.78%;
        switched on after that measurement."""
        self.assertIn("dagger_death_place", P.REPAIRS)

    def test_with_nothing_in_force_the_old_reading_comes_back(self):
        self.only()
        row = read("160_110", "VUKMIR MARKA STEVO rođen 1914. u s. Cepaćuše - "
                   "Nebljusi. Borac 1. bataljona. Poginuo u Dobroselu 1944. "
                   "godine.")
        self.assertEqual(row.birth_place, "")
        row = read("787", "Kambič Martin * 1920 Krasinec t 1942 Mačkovec",
                   script="slovene")
        self.assertIsNone(row.death_year)


class TheLetterspacing(Switched):
    """#5.  16,061 rows carry a run of three or more single letters."""

    fighter = ("VUČKOVIĆ Mirka STEVAN, r o đ e n 1912, Rajinovci, Bihać, "
               "z e m l j o r a d n i k , Srbin, u NOB od 1941, u Brigadi od "
               "22. 8. 1942, d e s e t a r , p o g i n u o 11. 6. 1943. na "
               "b r d u CerkodM o j k o v c a")                       # 3kp

    def test_the_verb_the_rank_and_the_death_are_read_through_it(self):
        row = read("3kp", self.fighter)
        self.assertEqual((row.birth_year, row.birth_place), (1912, "Rajinovci"))
        self.assertEqual((row.rank, row.fate, row.death_year),
                         ("desetar", "poginuo", 1943))
        self.assertIn("letterspacing_joined", row.flags)

    def test_the_page_is_not_overwritten(self):
        row = read("3kp", self.fighter)
        self.assertEqual(row.row_raw, self.fighter)

    def test_a_letterspaced_father_is_a_father(self):
        row = read("bs", "VRANJEŠ Đ o r đ a MILKA, član Kazališta n a r o d "
                   "n o g oslobođenja Jugoslavije, rođena 1924, Šibenik")
        self.assertEqual((row.surname, row.father_name, row.given_name),
                         ("VRANJEŠ", "Đorđa", "MILKA"))

    def test_two_one_letter_words_are_two_words(self):
        """``i u`` stands 1,144 times in this corpus and is two words."""
        self.assertEqual(P.despace_letterspacing(
            "u NOB i u B r i g a d i od s e p t e m b r a 1944"),
            "u NOB i u Brigadi od septembra 1944")

    def test_a_case_change_is_a_word_boundary(self):
        self.assertEqual(P.despace_letterspacing("u B o s n i"), "u Bosni")

    def test_a_row_that_is_not_letterspaced_is_left_as_printed(self):
        self.assertFalse(P._letterspaced("borac, u NOB i u brigadi od 1942"))

    def test_the_stop_it_leaves_detached_ends_the_municipality(self):
        """186_2: 2,100 municipalities became readable and came out as
        ``Šipovo . Srbin`` until the detached stop ended the cell."""
        row = read("186_2", "ЈАЊИЋ Ђуре ВОЈИН, рођен 1907. К о з и л а , "
                   "Ш и п о в о . С р б и н , земљорадник . УНОБ- и од 1941.",
                   script="cyrillic")
        self.assertEqual(row.municipality, "Шипово")
        self.assertEqual(row.nationality, "Srbin")


class TheYearOfJoiningIsNotADeath(Switched):
    """``glued_nob``: exposed by the letterspacing, repaired on its own.

    186_2 prints ``у НОБ-у од 1942`` as ``УНОБ- и 1942``; ``\\bНОБ`` cannot see
    the acronym, so the year was unlabeled and the entry read as a life."""

    row = ("ЋУЛИБРК Симе ГОЈКО, р о ђ е н 1918. Козица , СанскиМ о с т. С р б "
           "и н , земљорадник . УНОБ- и 1942. Б о р а ц 2. чете 3. б а т а љ о "
           "н а .")                                                   # 186_2

    def test_the_year_he_joined_is_not_the_year_he_died(self):
        out = read("186_2", self.row, script="cyrillic")
        self.assertEqual(out.birth_year, 1918)
        self.assertIsNone(out.death_year)
        self.assertEqual(out.death_place, "")

    def test_without_it_the_rank_word_became_a_death_place(self):
        self.only("letterspacing")
        out = read("186_2", self.row, script="cyrillic")
        self.assertEqual((out.death_year, out.death_place), (1942, "Борац"))


class TheAbbreviatedVillage(Switched):
    """#7.  3,095 places after ``s.``, 1,463 after an abbreviated adjective."""

    def test_the_word_for_village_comes_off_before_the_cut(self):
        row = read("160_110", "VUKMIR MARKA STEVO rođen 1914. u s. Cepaćuše - "
                   "Nebljusi. Borac 1. bataljona. Poginuo u Dobroselu 1944. "
                   "godine.")
        self.assertEqual((row.birth_place, row.municipality),
                         ("Cepaćuše", "Nebljusi"))
        # after the word for village the place is not declined
        self.assertNotIn("birth_place_nominalized", row.flags)

    def test_a_single_capital_and_a_stop_is_part_of_the_name(self):
        row = read("193", "127. Шкаљар Марков Нико 1925. Д. Ластва 1945. Врговец",
                   script="cyrillic")
        self.assertEqual(row.birth_place, "Д. Ластва")

    def test_a_listed_abbreviation_is_part_of_the_name(self):
        row = read("788", "Zorman Lojze * 1906 Gor. Lokvica 35 t po "
                   "osvoboditvi", script="slovene")
        self.assertEqual(row.birth_place, "Gor. Lokvica")

    def test_a_real_short_town_still_ends_where_the_sentence_does(self):
        """``Niš.`` stands 91 times, ``Ub.`` 149: towns, then a sentence."""
        row = read("69_14", "MEMEDOVIĆ RAMIZ, 1923. Niš. Poginuo 12. IV 1945. "
                   "kod Pleternice, sahranjen u Buku.")
        self.assertEqual(row.birth_place, "Niš")

    def test_the_initial_of_a_hyphened_municipality_is_not_kept(self):
        row = read("160_110", "PAVLICA Stanka DANE, rođen 1917. u s. Krbavica-T. "
                   "Korenica. Borac 2. bataljona. Poginuo na Zuleševici kod "
                   "Donjeg Lapca 1943. godine.")
        self.assertEqual(row.birth_place, "Krbavica")


class ThePlaceBeforeTheSpan(Switched):
    """#8.  767 and 782 print the fallen as ``Name, Place 1925--1944``."""

    def test_the_place_stands_before_the_life(self):
        row = read("767", "Kolenc Franc, Rečica ob Savinji 1913—1944",
                   script="slovene")
        self.assertEqual((row.birth_year, row.birth_place, row.death_year),
                         (1913, "Rečica ob Savinji", 1944))

    def test_and_its_municipality_may_follow_it(self):
        row = read("782", "Rozman Miloš-Miki, Hodomin — Celje, 1926—1944",
                   script="slovene")
        self.assertEqual((row.birth_place, row.municipality),
                         ("Hodomin", "Celje"))

    def test_a_span_behind_a_dagger_is_not_a_life(self):
        row = read("787", "Pepček * Stepanja vas t 1942—1945",
                   script="slovene")
        self.assertIsNone(row.birth_year)
        self.assertEqual(row.birth_place, "")


class TheParentsPrintedWithTheName(Switched):
    """#9.  144, 446 and 803 print the father outside the name."""

    def test_both_parents_in_a_bracket(self):
        row = read("144", "JURIĆ, ANTO (Ivo i Kata) Rođen je 3. maja "
                   "1925. godine u selu Lipnica kod Tuzle.")
        self.assertEqual((row.surname, row.given_name, row.father_name),
                         ("JURIĆ", "ANTO", "Ivo"))
        self.assertIn("father_from_parents", row.flags)

    def test_the_parents_clause_as_printed_and_not_declined(self):
        row = read("446", "61. TOPIĆ HASAN, rođ. 1891. u Banja Luci, sin "
                   "Ibrahima i Zejne r. Hadžić, oženjen, otac jednog djeteta")
        self.assertEqual(row.father_name, "Ibrahima")

    def test_the_late_father(self):
        row = read("446", "228. HODŽIĆ SAFETA, rođ. 1922. u Sarajevu, kći pok. "
                   "Osmana i Hajre r. Bešić, neudata, krojač")
        self.assertEqual(row.father_name, "Osmana")

    def test_where_the_name_holds_no_father_a_middle_word_is_a_given_name(self):
        row = read("446", "77. ĆEHAJIĆ HAMDIJA SULEJMAN, rođ. 1921. u Banja Luci, "
                   "sin Huseina i Hasibe r. Kadić, neoženjen")
        self.assertEqual((row.given_name, row.father_name),
                         ("HAMDIJA SULEJMAN", "Huseina"))

    def test_the_possessive_after_the_name_in_803(self):
        """Read by the shared rule, ``Lukin`` was this man's surname."""
        row = read("803", "JOZO PERKUŠIĆ Lukin rođen je 1922. godine u "
                   "Imotskome. Radnik. Hrvat.")
        self.assertEqual((row.surname, row.given_name, row.father_name),
                         ("PERKUŠIĆ", "JOZO", "Lukin"))

    def test_the_late_father_after_the_name_in_803(self):
        row = read("803", "STIPAN BOŽIĆ pok. Mije rođen je 1918. godine u "
                   "Zagvozdu. Zemljoradnik. Hrvat.")
        self.assertEqual((row.surname, row.father_name), ("BOŽIĆ", "Mije"))


class TheNicknames(Switched):
    """#14.  Where the book's convention marks the nickname."""

    def test_the_hyphen_in_193(self):
        row = read("193", "1518. Перовић Јовин Радоје-Рајо 1921. Косијери "
                   "1944. Илок", script="cyrillic")
        self.assertEqual((row.given_name, row.nickname, row.father_name),
                         ("Радоје", "Рајо", "Јовин"))

    def test_the_hyphen_in_44(self):
        row = read("44", "ЈЕЛИЋ Милана ВЛАДИМИР-ВЛАДА, земљорадник, рођен "
                       "1921. у Трбушанима", script="cyrillic")
        self.assertEqual((row.given_name, row.nickname),
                         ("ВЛАДИМИР", "ВЛАДА"))

    def test_a_title_is_not_a_given_name(self):
        row = read("193", "167. Де-Лука Др-Карло 1879. Италија 1945. "
                   "Бегенбазен Њемачка", script="cyrillic")
        self.assertEqual(row.given_name, "Др-Карло")

    def test_382_prints_no_father_so_the_third_word_is_a_nickname(self):
        row = read("382", "2. Kovačić Stevan Ćića*, politički komesar brigade, "
                   "rođen 1914. u Tremu")
        self.assertEqual((row.given_name, row.father_name, row.nickname),
                         ("Stevan", "", "Ćića"))

    def test_382_brackets_an_alias(self):
        row = read("382", "3. Fabijan Ruža (Gajić Milka), instrumentarka, "
                   "rođena 1905. u Prijedoru")
        self.assertEqual((row.given_name, row.father_name, row.nickname),
                         ("Ruža", "", "Gajić Milka"))

    def test_guillemets(self):
        row = read("108_21", "28. Antunović M. Ante »Bakal«, rođen 1920. "
                   "godine u Podaci — Ploče")
        self.assertEqual((row.given_name, row.nickname), ("Ante", "Bakal"))

    def test_a_single_guillemet_is_the_scan_not_a_quotation(self):
        """193's scan reads љ as ``»`` inside a word."""
        self.assertEqual(P._quoted_nickname("Вујачић Мил»анов Радоња"),
                         ("Вујачић Мил»анов Радоња", None))


class ThePageReadTwice(unittest.TestCase):
    """#15.  Shaped on entries of 1pb 174/176 and 112 204-206; the named
    entries are constructed."""

    named = ["ALIMPIĆ Radojka BOŽIDAR, 1923, Dublje, Trstenik",
             "ANĐELIĆ Stojana RADOSAV, 1926, Šaskonovac, Voljevac",
             "AVRAMOVIĆ Jovana MILUN, 1920, Trstenik, Srbija",
             "ARSENOVIĆ Mile ŽIVOTA, 1919, Stragari, Kragujevac"]
    nn = ("Н. Н. заробљеног партизана стрељали Немци у Крчагову крајем "
          "децембра 1941, (ИАУ МГ, Р. П., Црна зима, 131-132).")

    def rows(self, pages):
        out = []
        for page, texts in pages:
            for text in texts:
                row = P.parse_entry({"text": text, "index": len(out) + 1,
                                     "page": page}, roster("zz"), None,
                                    P._SENTENCE)
                out.append(row)
        return out

    def test_a_page_scanned_again_is_read_once(self):
        rows = self.rows([(174, self.named), (175, ["X"]), (176, self.named)])
        kept, dropped = P.drop_double_captures(rows, roster("zz"))
        self.assertEqual(len(dropped), 4)
        self.assertEqual({r.pdf_page for r in dropped}, {176})
        self.assertTrue(all("page_captured_twice" in r.flags
                            for r in kept if r.pdf_page == 174))

    def test_unnamed_victims_printed_alike_are_different_people(self):
        """112 prints forty-one of these over pages 204-206."""
        rows = self.rows([(204, [self.nn] * 4), (205, [self.nn] * 13)])
        kept, dropped = P.drop_double_captures(rows, roster("zz"))
        self.assertEqual(dropped, [])

    def test_two_lists_that_share_a_few_people_are_both_kept(self):
        """788 prints some people in both its periods."""
        other = ["BABIĆ Ivana JOSIP, 1920, Split", "BAKIĆ Luke ANTE, 1921, Sinj",
                 "BARIĆ Mate IVO, 1922, Trogir", "BATIĆ Ante MIRKO, 1919, Omiš",
                 "BELIĆ Jure PAVAO, 1918, Hvar", "BENIĆ Ive TOMO, 1923, Brač",
                 "BILIĆ Nike ŠIME, 1924, Vis"]
        rows = self.rows([(574, self.named), (622, self.named[:1] + other)])
        kept, dropped = P.drop_double_captures(rows, roster("zz"))
        self.assertEqual(dropped, [])

    def test_across_two_part_files_the_later_copy_is_kept(self):
        """112's fifth part is the tail of its fourth, and its own section."""
        from acquire.znaci import persons_entry        # where it is read
        saved = persons_entry._part_of_page
        persons_entry._part_of_page = lambda book: {173: "112_4.pdf", 178: "112_5.pdf"}
        self.addCleanup(setattr, persons_entry, "_part_of_page", saved)
        rows = self.rows([(173, self.named), (178, self.named)])
        kept, dropped = P.drop_double_captures(rows, roster("zz"))
        self.assertEqual({r.pdf_page for r in dropped}, {173})


class TheNationalityInThePlaceColumn(Switched):
    """#16.  133 place values were a nationality."""

    def test_it_moves_to_the_nationality(self):
        row = read("394", "BERTONI GINO, rođ. 1921, Lucca, Italijan, u NOB i "
                   "brigadi od 1943.")
        self.assertEqual((row.birth_place, row.municipality, row.nationality),
                         ("Lucca", "", "Italijan"))
        self.assertIn("municipality_was_nationality", row.flags)

    def test_and_is_cleared_where_the_nationality_is_already_read(self):
        row = read("1pb", "ANTONIJEVIĆ RADE, 1926, Srbin, u NOB od 1944, u "
                   "brigadi od oktobra 1944, VI bataljon, borac")
        self.assertEqual((row.birth_place, row.nationality), ("", "Srbin"))
        self.assertIn("birth_place_was_nationality", row.flags)

    def test_a_place_after_a_preposition_is_a_place(self):
        """``u Rusu`` is a village; no book writes "born in Serbian"."""
        row = read("382", "14. Kranjc Bogo*, borac, rođen 1921. u Rusu, "
                   "Maribor, SR Slovenija, učenik tekstilne škole")
        self.assertEqual(row.birth_place, "Rusu")


class TheDeathAfterTheWar(Switched):
    """#20.  A death after 1945 is a survival of the war."""

    def test_a_post_war_year(self):
        row = read("160_110", "VUČINIĆ PETRA STOJAN rođen 1925. u Jošanu — T. "
                   "Korenica. U NOB-1941. Komandir 3. čete 3. bataljona. Umro "
                   "u Apatinu 1983. godine.", section="PREŽIVJELI")
        self.assertEqual(row.fate, P.SURVIVED)
        self.assertEqual(fate.classify(row.fate), fate.SURVIVED)
        self.assertIsNone(row.death_year)
        self.assertIn("survived_postwar_death", row.flags)

    def test_the_words_after_the_war(self):
        row = read("394", "MARIĆ DANE, rod. 1908, M. Radić, B. Krupa, "
                   "zemljoradnik, Srbin, u NOB i brigadi od 1942, komandir "
                   "voda, umro posle rata.")
        self.assertEqual(row.fate, P.SURVIVED)

    def test_the_section_the_book_heads_as_its_survivors(self):
        row = read("160_110", "JANKOVIĆ STEVANA MILOVAN rođen 1906. u "
                   "Ljeskovcu. U NOB-1944. Borac brigade.",
                   section="PREŽIVJELI")
        self.assertEqual(row.fate, P.SURVIVED)
        self.assertIn("survived_by_section", row.flags)

    def test_a_wartime_death_is_a_death(self):
        row = read("160_110", "ŠUŠNJAR TODORA MILE rođen 1905. u s. Jezerce. U "
                   "NOB-1942. Borac 2. bataljona. Umro od tifusa u s. Jezercu "
                   "1943. godine.", section="POGINULI")
        self.assertEqual((row.fate, row.death_year), ("umro", 1943))

    def test_a_later_year_in_another_clause_is_not_the_death(self):
        self.assertEqual(P.postwar("umro u logoru, a proglašen herojem 1953"),
                         (None, "none"))


class TheDagger(Switched):
    """#21.  787 and 788 set a death after a dagger, read as ``t`` or ``f``."""

    def test_the_death_year_behind_it(self):
        row = read("787", "Kambič Martin * 1920 Krasinec t 1942 Mačkovec",
                   script="slovene")
        self.assertEqual((row.birth_year, row.birth_place, row.death_year),
                         (1920, "Krasinec", 1942))
        self.assertIn("dagger_restored", row.flags)
        self.assertNotIn("death_year_inferred", row.flags)

    def test_the_place_of_death_behind_it_is_read_and_can_be_switched_off(self):
        row = read("787", "Kambič Martin * 1920 Krasinec t 1942 Mačkovec",
                   script="slovene")
        self.assertEqual(row.death_place, "Mačkovec")
        self.only(*(P.REPAIRS - {"dagger_death_place"}))
        row = read("787", "Kambič Martin * 1920 Krasinec t 1942 Mačkovec",
                   script="slovene")
        self.assertEqual(row.death_place, "")

    def test_it_no_longer_runs_into_the_birth_place(self):
        row = read("788", "Kozjek Anton-Lipa * 1894 Zadvor f po osvoboditvi",
                   script="slovene")
        self.assertEqual(row.birth_place, "Zadvor")
        # after the liberation: a survival of the war
        self.assertEqual(row.fate, P.SURVIVED)

    def test_welded_to_a_post_war_year(self):
        row = read("767", "Tomažič Ludvik, 1907, Spodnja Slivnica fl970",
                   script="slovene")
        self.assertEqual((row.birth_place, row.fate),
                         ("Spodnja Slivnica", P.SURVIVED))

    def test_the_asterisk_of_the_birth_is_not_a_dagger(self):
        row = read("788", "Pučko Franc * 1910 Makole * 1945 Crna na "
                   "Koroškem", script="slovene")
        self.assertEqual((row.birth_year, row.death_year), (1910, 1945))

    def test_only_in_a_book_that_uses_one(self):
        self.assertFalse(P.grammar_for(roster("3kp")).dagger)


class TheYearTheScannerShortened(Switched):
    """#22.  193 prints the year first; the scan dropped its ``1`` 214 times."""

    text = "138. Јоковић Илијип Божо 903. Орја Лука 1944. Орја Лука"

    def test_restored_where_the_book_puts_its_years(self):
        row = read("193", self.text, script="cyrillic", year_first_book=True)
        self.assertEqual((row.birth_year, row.birth_place, row.death_year),
                         (1903, "Орја Лука", 1944))
        self.assertIn("birth_year_truncated", row.flags)
        self.assertIn("birth_year_inferred", row.flags)

    def test_not_in_a_book_that_puts_its_years_elsewhere(self):
        row = read("193", self.text, script="cyrillic", year_first_book=False)
        self.assertIsNone(row.birth_year)

    def test_the_book_decides_not_the_entry(self):
        self.assertTrue(P.year_first(["1920. Коњухе"] * 9 + ["Грачаница"]))
        self.assertFalse(P.year_first(["рођен 1920, Коњухе"] * 10))


if __name__ == "__main__":                                  # pragma: no cover
    unittest.main()
