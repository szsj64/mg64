# -*- coding: utf-8 -*-
"""A birth year printed inside the name, on the pages set as running prose.

Six of the ninety-eight nominal lists are not set in columns.  They print a
sentence per numbered item -- "1) B e l a n o v i \u0107 Mato, ro\u0111. 4.2.1908,
uhi\u0107en 28.8.1942. agronom iz Priedora." -- so there is no year column on those
pages, and the parser both failed to read the year and read the rest of the
sentence as the name.  Seventy-two people of volume III's Prilog 14 were
exported with a municipality for a given name, that being the last word before
the sentence ran off the printed line.

:data:`linkkit.listparse._INLINE_BORN` reads the year out of the name cell and
cuts the sentence off there.  The test of it is the word the compositor set,
which is what makes the rule survive a re-scan: nothing below depends on how
the OCR rendered a page.

The four-digit year the pattern insists on is load-bearing rather than tidy.
*Ro\u0111. 1909* is **born** and *ro\u0111. Weber* is **n\u00e9e** -- one abbreviation for
two opposite things -- and only what follows it tells them apart.  Both are in
the corpus and both are below.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.  Each line keeps the
shape its document prints -- spacing, punctuation, case endings and all -- and
changes only the person.
"""

from __future__ import annotations

import unittest
from types import SimpleNamespace

from linkkit import listparse, tables


def _parse(lines):
    """Run a whole document through the real parser and return its people.

    The pattern is applied inside :func:`listparse._build_person`, after the
    columns have been found and typed, so testing it on the regular expression
    alone would not show what the corpus actually gained: the year is only half
    of it, and the truncated name is the other half.  ``book`` and ``segment``
    are stood in for because the parser reads nothing from them but the labels
    it copies onto each record.
    """
    book = SimpleNamespace(id="knjiga1", volume="I")
    seg = SimpleNamespace(key="test", number="1", series="main", chapter="",
                          title="Spisak logora\u0161a", printed_page=1,
                          signature="Arhiv VII, a. NDH", start_pdf_page=1)
    recs, _report = listparse.parse_document(book, seg, lines, [len(lines)])
    return recs


class TheSixDocumentsOwnLines(unittest.TestCase):
    """One line per document, in the shape of the exported ``row_raw``.

    Five rows are needed before a page is read as a list at all, so each case
    is padded with the neighboring rows of the same document.
    """

    #: Volume I's Br. 221, the document that raised the question: a date is
    #: printed before the year and the sentence continues past it.
    MAIN_221 = [
        "1) B e l a n o v i \u0107 Mato, ro\u0111. 4.2.1908, uhi\u0107en 28.8.1942. "
        "agronom iz Priedora.",
        "2) H o d \u017e i \u0107 Edhem, ro\u0111en 14.3.1924, uhi\u0107en 10.7.1942. u Priedoru.",
        "3) \u0106ati\u0107 Mustafa, ro\u0111en 1906, uhi\u0107en 10.7.1942. u Priedoru.",
        "4) Hasi\u0107 Ibro, ro\u0111en 1901, uhi\u0107en 10.7.1942. u Priedoru.",
        "5) Muji\u0107 Smajo, ro\u0111en 1913, uhi\u0107en 10.7.1942. u Priedoru.",
    ]

    #: Volume III's Prilog 14, where the participle is letter-spaced by the
    #: compositor and the sentence is hyphenated across the line end.
    PRILOG_14 = [
        "1. \u0160ari\u0107 Lazar R o \u0111 e n 1872. godine u Rumi, o t e r a n iz "
        "R u m e za Jasenovac 1942. go-",
        "2. \u0160ari\u0107 Milan R o \u0111 e n 1876. godine u Rumi, o t e r a n iz "
        "R u m e za Jasenovac 1942. go-",
        "3. \u0160ari\u0107 Pavle R o \u0111 e n 1902. godine u Rumi, o t e r a n iz "
        "R u m e za Jasenovac 1942. go-",
        "4. \u0160ari\u0107 Jelena R o \u0111 e n a 1922. godine u Rumi, o t e r a n a iz "
        "R u m e 1942. godine, strelja-",
        "5. \u0160ari\u0107 Ljubica R o \u0111 e n a 1926. godine u Rumi, o t e r a n a iz "
        "R u m e 1942. godine, strelja-",
    ]

    #: Volume III's Prilog 10, which prints the father's name in brackets
    #: before the participle -- so the cut must not take the patronymic with it.
    PRILOG_10 = [
        "1. Ostoji\u0107 (Stojana) \u017darko, ro\u0111en 1903. selo Mi\u0161kovci, "
        "op\u0161tina Derventa,",
        "2. Radulovi\u0107 (\u0110ure) Savo, ro\u0111en 1915. Derventa,",
        "3. Kova\u010devi\u0107 (Pave) Luka, ro\u0111en 1907. Derventa,",
        "4. Lazarevi\u0107 (Spase) Nikola, ro\u0111en 1912. Derventa,",
        "5. Gavrilovi\u0107 (Vase) \u0110uro, ro\u0111en 1898. Derventa,",
    ]

    #: Volume I's Br. 159, which sets the abbreviation with a plain ``d`` and
    #: follows the year with the word for "year" rather than a place.
    MAIN_159 = [
        "1. Kamhi Estera rod. 1877 god.",
        "2. Kamhi Estera rod. 1863 god.",
        "3. Kamhi Isak rod. 1872 god.",
        "4. Kamhi Rena rod. 1881 god.",
        "5. Kamhi Moric rod. 1886 god.",
    ]

    def test_a_date_before_the_year_is_stepped_over(self):
        """This parse has a birth *year*.  The day and the month are printed,
        are not stored, and stay in ``row_raw`` where a reader can find them --
        which is better than inventing a date field for six documents."""
        p = _parse(self.MAIN_221)[0]
        self.assertEqual(p.birth_year, "1908")
        self.assertEqual((p.surname, p.given_name), ("Belanovi\u0107", "Mato"))

    def test_the_rest_of_the_sentence_is_not_the_name(self):
        """What the cut is really for.  Before it, this person's given name was
        *Priedora* -- the last word of the sentence before the line ended."""
        for p in _parse(self.MAIN_221)[1:]:
            with self.subTest(name=p.given_name):
                self.assertNotIn(p.given_name, ("Priedora", "Priedoru"))

    def test_the_letter_spaced_participle(self):
        """Prilog 14 sets *ro\u0111en* with a space between every letter.  The
        parser closes those up before the pattern is applied, so the rule is
        still written on the word and not on the spacing."""
        people = _parse(self.PRILOG_14)
        self.assertEqual([p.birth_year for p in people],
                         ["1872", "1876", "1902", "1922", "1926"])
        self.assertEqual({p.given_name for p in people},
                         {"Lazar", "Milan", "Pavle", "Jelena", "Ljubica"})

    def test_the_feminine_participle(self):
        """*Ro\u0111ena* and *ro\u0111en* are the same statement about the same field."""
        self.assertEqual(_parse(self.PRILOG_14)[3].birth_year, "1922")

    def test_a_patronymic_printed_before_the_participle_survives_the_cut(self):
        p = _parse(self.PRILOG_10)[0]
        self.assertEqual(p.birth_year, "1903")
        self.assertEqual(p.father_name, "Stojana")
        self.assertEqual((p.surname, p.given_name), ("Ostoji\u0107", "\u017darko"))

    def test_the_abbreviation_spelled_with_a_plain_d(self):
        """The stroke letter is what the printer set, but the scan of Br. 159
        gives a plain ``d``, and a rule that accepted only one of them would
        read half the corpus."""
        people = _parse(self.MAIN_159)
        self.assertEqual([p.birth_year for p in people],
                         ["1877", "1863", "1872", "1881", "1886"])

    def test_the_flag_says_where_the_year_came_from(self):
        for p in _parse(self.MAIN_221):
            with self.subTest(name=p.given_name):
                self.assertIn("birth_year_from_name_cell", p.flags)


class TheYearIsWhatTellsBornFromNee(unittest.TestCase):
    """*Ro\u0111.* before a surname is a maiden name, and there is no year in it.

    Reading one there would attach a birth year to a person the page gives none
    for; cutting the cell there would throw away the given name printed after
    it.  Requiring a four-digit year avoids both, and it is the only thing in
    the pattern that does.
    """

    NEE = [
        "1. Begi\u0107 ro\u0111. Mujagi\u0107 Hata",
        "2. Kolar ro\u0111. Weber Terezija",
        "3. Jovanovi\u0107 ro\u0111. Stani\u0107 Milka",
        "4. Juri\u0107 ro\u0111. Horvat Ana",
        "5. Babi\u0107 ro\u0111. Novak Marija",
    ]

    def test_no_year_is_invented(self):
        for p in _parse(self.NEE):
            with self.subTest(name=p.given_name):
                self.assertIsNone(p.birth_year)
                self.assertNotIn("birth_year_from_name_cell", p.flags)

    def test_the_given_name_printed_after_it_is_kept(self):
        self.assertEqual([p.given_name for p in _parse(self.NEE)],
                         ["Hata", "Terezija", "Milka", "Ana", "Marija"])


class WhichReadingWins(unittest.TestCase):
    """Two orderings the code depends on, pinned so a later edit cannot flip
    them silently."""

    def test_a_year_column_beats_the_name_cell(self):
        """A document that prints both keeps what its own table said.  The name
        is still cut, because what follows the word is a sentence about the
        person either way."""
        people = _parse([
            "1. Babi\u0107 Jovo, ro\u0111en 1900. u Rumi     1899   Zagreb",
            "2. Cvija Mara, ro\u0111ena 1901. u Rumi      1898   Zagreb",
            "3. Duki\u0107 Pero, ro\u0111en 1902. u Rumi     1897   Zagreb",
            "4. Erceg Ana, ro\u0111ena 1903. u Rumi       1896   Zagreb",
            "5. Filip Ivo, ro\u0111en 1904. u Rumi        1895   Zagreb",
        ])
        self.assertEqual([p.birth_year for p in people],
                         ["1899", "1898", "1897", "1896", "1895"])
        self.assertEqual([p.given_name for p in people],
                         ["Jovo", "Mara", "Pero", "Ana", "Ivo"])
        for p in people:
            self.assertNotIn("birth_year_from_name_cell", p.flags)

    def test_a_cell_carrying_both_a_fate_and_a_year_keeps_both(self):
        """No page in this corpus sets an inline fate and an inline birth year
        in one cell -- Br. 48 does the first and Br. 221 the second.  The
        ordering is still pinned, because it is not arbitrary: cutting at the
        year first would take the fate away with the rest of the sentence, and
        the loss would be silent."""
        people = _parse([
            "1) Klein Leo, ro\u0111en 1900, u. 16. IX 41",
            "2) Klein Ana, ro\u0111ena 1902, u. 17. IX 41",
            "3) Klein Ivo, ro\u0111en 1904, u. 18. IX 41",
            "4) Klein Eva, ro\u0111ena 1906, u. 19. IX 41",
            "5) Klein Ivan, ro\u0111en 1908, u. 20. IX 41",
        ])
        self.assertEqual([p.birth_year for p in people],
                         ["1900", "1902", "1904", "1906", "1908"])
        self.assertEqual([p.fate_date for p in people],
                         ["16. IX 41", "17. IX 41", "18. IX 41",
                          "19. IX 41", "20. IX 41"])
        self.assertEqual([p.given_name for p in people],
                         ["Leo", "Ana", "Ivo", "Eva", "Ivan"])


class TheYearHasToBeAYear(unittest.TestCase):
    """:data:`listparse._INLINE_BORN` on its own, for the cases a whole
    document would not show.  A year here is four digits beginning 18 or 19:
    the corpus holds nobody born before 1850 and the camp closed in 1945.
    """

    def test_the_forms_the_volumes_print(self):
        for cell in ("Belanovi\u0107 Mato, ro\u0111. 4.2.1908",
                     "Hod\u017ei\u0107 Edhem, ro\u0111en 14.3.1924",
                     "Belanovi\u0107 Mato, ro\u0111en 4. 2. 1908",
                     "\u0160ari\u0107 Jelena ro\u0111ena 1922. godine u Rumi",
                     "Kamhi Estera rod. 1877 god.",
                     "Ostoji\u0107 (Stojana) \u017darko, ro\u0111en 1903. selo Mi\u0161kovci"):
            with self.subTest(cell=cell):
                self.assertTrue(listparse._INLINE_BORN.search(cell), cell)

    def test_a_two_digit_year_is_not_read(self):
        """Reading "ro\u0111. 09" as 1909 would be the parser deciding the century,
        and on these pages a bare pair of digits is as often a day."""
        self.assertIsNone(listparse._INLINE_BORN.search("Belanovi\u0107 Mato, ro\u0111. 09"))

    def test_a_maiden_name_is_not_read(self):
        for cell in ("Begi\u0107 ro\u0111. Mujagi\u0107 Hata",
                     "Terezija r. Weber",
                     "Ri\u0161kovi\u0107 Zorka rod. Novak u Podnalki"):
            with self.subTest(cell=cell):
                self.assertIsNone(listparse._INLINE_BORN.search(cell), cell)

    def test_the_word_has_to_be_the_whole_word(self):
        """*Rodica* and *Rodoljub* are printed names in these volumes and both
        open with the same four letters."""
        for cell in ("Petrovi\u0107 Rodoljub 1909", "Mari\u0107 Rodica 1912"):
            with self.subTest(cell=cell):
                self.assertIsNone(listparse._INLINE_BORN.search(cell), cell)


class AnAgePrintedInsideTheSameKindOfSentence(unittest.TestCase):
    """:data:`linkkit.listparse._INLINE_AGE`, the sibling rule.

    Volume I's Br. 103 is the Zagreb police order sending sixty-nine Roma from
    the surrounding villages to Jasenovac, and it is set the same way: a
    sentence per numbered item, no age column, the age inside the sentence.
    Fifty-nine ages were printed on the page and none was read; the whole
    sentence was filed as the man's trade instead.
    """

    #: Six lines in the document's own shape, with the gap the edition sets between
    #: the name and the sentence.  :func:`tables.tokenize` splits on runs of two
    #: or more spaces, so a version of these with single spaces is not a table.
    LINES = [
        " 1) STOJKIC MATO,             58 god. star, iz Zagreba, o\u017eenjen;",
        " 2) STOJKIC STJEPO,           16 god. star iz Remeta, neo\u017eenjen;",
        " 3) STOJKIC \u0110OKO,             48 god. star iz Stenjevca, o\u017eenjen;",
        " 4) HORVATH ZDENKO,           sin Antunov, 13 god. star, neo\u017eenjen;",
        " 5) STOJKIC MIKLO\u0160,           zvani \u201eBrki\u0107\" 45 god. star iz Remeta;",
        " 6) STOJKIC JOZO,             18 god. star iz Novaka, neo\u017eenjen;",
    ]

    def test_the_age_the_page_prints_reaches_the_record(self):
        self.assertEqual([p.age for p in _parse(self.LINES)],
                         ["58", "16", "48", "13", "45", "18"])

    def test_the_flag_says_where_the_age_came_from(self):
        for p in _parse(self.LINES):
            with self.subTest(name=p.surname):
                self.assertIn("age_from_prose_row", p.flags)

    def test_the_five_sentences_that_name_the_father_first(self):
        """Why the search is unanchored.  Five of the fifty-seven put a
        patronymic or a nickname before the age, and an anchored pattern would
        have read the age of every man but those five."""
        for cell in ("sin Antunov, 13 god. star, neo\u017eenjen;",
                     "Milanov, 13 god, star, iz Resni\u010dke Trnave, ne-",
                     "zvani \u201eBrki\u0107\" 45 god. star iz Remeta, o\u017eenjen;",
                     "sin Markov, 13 god. istar iz Gra\u010dana, neo\u017eenjen;",
                     "sin Brankov, 13 god. star, iz Resnika, neo\u017eenjen;"):
            with self.subTest(cell=cell[:40]):
                m = listparse._INLINE_AGE.search(cell)
                self.assertIsNotNone(m, cell)
                self.assertEqual(m.group(1), "13" if "13" in cell else "45")

    def test_the_two_sentences_that_set_the_age_as_an_ordinal(self):
        """Why the point after the digits is optional.  Two of the fifty-nine
        are set *24. god. star* rather than *24 god. star*, and both mean the
        same thing about the man and print the same digits."""
        for cell, want in (("24. god. star iz Bistre, o\u017eenjen;", "24"),
                           ("sin Milanov, 13. god. star iz Remeta;", "13")):
            with self.subTest(cell=cell[:30]):
                m = listparse._INLINE_AGE.search(cell)
                self.assertIsNotNone(m, cell)
                self.assertEqual(m.group(1), want)

    def test_a_year_is_not_an_age(self):
        """What the one-to-three-digit limit is for.  These volumes write
        *1942. god.* as often as they write *45 god.*, and no run of three or
        fewer digits in a four-digit year ends where the word begins."""
        for cell in ("odveden 1942 god.", "u logoru od 1941. god.",
                     "1943 godine"):
            with self.subTest(cell=cell):
                self.assertIsNone(listparse._INLINE_AGE.search(cell), cell)

    def test_the_sentence_is_still_withheld_as_a_trade(self):
        """The age is read out of the cell; the cell is not thereby promoted.
        *58 god. star, iz Zagreba, oženjen* is not a trade, and the same rule
        that refuses it (tables.looks_like_occupation) refuses it still."""
        for p in _parse(self.LINES):
            with self.subTest(name=p.surname):
                self.assertIsNone(p.occupation)
                self.assertIn("occupation_column_not_an_occupation", p.flags)

    def test_the_clause_the_scan_broke_across_lines(self):
        """What the closing semicolon is for.  Seven of Br. 103's clauses were
        broken by the scan and left a lower-case fragment behind, which is long
        enough and lower-case enough to satisfy every other test there is; the
        compositor's own punctuation is what marks it as prose."""
        for cell in ("nim konjem;", "kolima i dva konja;",
                     "lima, 2 konja i jednom kravom;",
                     "konjem i jednom kravom;"):
            with self.subTest(cell=cell):
                self.assertFalse(tables.looks_like_occupation(cell), cell)

    def test_a_trade_the_scan_ended_with_a_comma_is_still_a_trade(self):
        """Only the semicolon.  Br. 48 abbreviates four trades with a point the
        scan read as a comma, and those are trades the page really states."""
        for cell in ("priv. \u010dinov,", "trg. pomo\u010d,", "grad. \u010dinov,"):
            with self.subTest(cell=cell):
                self.assertTrue(tables.looks_like_occupation(cell), cell)


class TheSameTwoFieldsPrintedInsideTheNameCell(unittest.TestCase):
    """Br. 103 sets its sentence in the trade column; two documents set theirs
    in the name cell, and the age and the residence were unread in both.

    Volume III's Br. 248 is the Stara Gradi\u0161ka exhumation report -- "1.
    Jankovi\u010d Ranko, 27 god., iz Zemuna" -- and volume II's Br. 277 is a
    partisan staff's list of comrades and their families believed to be in
    camps: "2. Stevo Mar\u0161evi\u0107, star 19 godina iz Drenovaca, nalazi se u Sr.
    Mitrovici".  Between them 45 stated ages and 263 stated residences were on
    the page and in no export.
    """

    #: Br. 248 as the page sets it.  Its rows 1, 2, 3, 5, 7 and 15, renumbered
    #: consecutively because the parser will not read a run of rows as a list
    #: unless the printed serials run on, and the numbering is not what is
    #: under test here.
    MAIN_248 = [
        "  1. Jankovi\u010d Ranko, 27 god., iz Zemuna",
        "  2. Bjelica \u0110uro, 37 god., iz Bos. Gradi\u0161ke",
        "  3. Radinovi\u0107 Vesna, 47 god., iz Srem. Laza",
        "  4. Rako\u010devi\u0107 Vera, 20 god., maturantica iz Zemuna",
        "  5. Kecman Dragica, 18 god., u\u010denica iz Zemuna",
        "  6. Vu\u010dkovi\u0107 Stana, 12 god., iz neustanovljenog mjesta u Bosni",
    ]

    #: Br. 277 as the page sets it.  Rows 3 and 4 print the birth year as well,
    #: which is what makes the shared cut point matter: the participle comes
    #: before the preposition, so cutting at it first takes the residence away.
    MAIN_277 = [
        "  1. Franjo Kova\u010devi\u0107, bio u Kamni\u010dkom partizanskom odredu, sada se nalazi",
        "  2. Stevo Mar\u0161evi\u0107, star 19 godina iz Drenovaca, nalazi se u Sr. Mitrovici,",
        "  3. Savo Baji\u0107, ro\u0111en 1920, iz Balatuna, u logoru Sisak.",
        "  4. Dragutin Stojanovi\u0107, ro\u0111en 1922, iz Morovi\u0107a, oteran 1942. u Jasenovac.",
        "  5. Ra\u0161ko Bogdanovi\u0107, iz Prhova, nalazi se u Zemunu.",
        "  6. Radovan Mi\u0161kovi\u0107, iz Prhova, nalazi se u Zemunu.",
    ]

    def _by_surname(self, lines):
        return {p.surname: p for p in _parse(lines)}

    def test_the_age_the_name_cell_prints_reaches_the_record(self):
        people = self._by_surname(self.MAIN_248)
        self.assertEqual(people["Jankovi\u010d"].age, "27")
        self.assertEqual(people["Bjelica"].age, "37")
        self.assertEqual(people["Radinovi\u0107"].age, "47")

    def test_the_residence_the_name_cell_prints_reaches_the_record(self):
        people = self._by_surname(self.MAIN_248)
        self.assertEqual(people["Jankovi\u010d"].origin_place, "Zemuna")
        self.assertEqual(people["Bjelica"].origin_place, "Bos. Gradi\u0161ke")
        self.assertEqual(people["Radinovi\u0107"].origin_place, "Srem. Laza")

    def test_the_flags_say_which_cell_the_two_came_out_of(self):
        p = self._by_surname(self.MAIN_248)["Jankovi\u010d"]
        self.assertIn("age_from_name_cell", p.flags)
        self.assertIn("origin_place_from_name_cell", p.flags)

    def test_the_sentence_is_no_longer_read_as_the_name(self):
        """The whole of what the fix is worth: before it, this document's 111
        people carried the entire sentence in ``name_raw``."""
        people = self._by_surname(self.MAIN_248)
        self.assertEqual(people["Jankovi\u010d"].name_raw, "Jankovi\u010d Ranko")
        self.assertEqual(people["Kecman"].name_raw, "Kecman Dragica")

    def test_a_trade_set_between_the_age_and_the_place_is_cut_with_them(self):
        """"20 god., maturantica iz Zemuna": the cut is made at the earliest of
        the clauses, so the trade printed between them goes with the rest of
        the sentence rather than being left on the end of the name."""
        people = self._by_surname(self.MAIN_248)
        self.assertEqual(people["Rako\u010devi\u0107"].name_raw, "Rako\u010devi\u0107 Vera")

    def test_the_refusal_to_name_a_place_is_declined_here_too(self):
        """Br. 248 is the document that prints "iz neustanovljenog mjesta u
        Bosni", and the age in the same sentence is still read."""
        p = self._by_surname(self.MAIN_248)["Vu\u010dkovi\u0107"]
        self.assertIsNone(p.origin_place)
        self.assertEqual(p.age, "12")

    def test_the_cut_is_made_at_the_earliest_of_the_three_clauses(self):
        """Br. 277 prints "ro\u0111en 1920, iz Balatuna": cutting at the participle
        first -- which is what the code did before -- would take the residence
        away before it could be read, and the loss would be silent."""
        people = self._by_surname(self.MAIN_277)
        # By position: the third row's name is set given-name-first and the
        # parser's name-order vote does not follow it, so keying on the surname
        # would be testing that vote instead of the cut.
        third, fourth = _parse(self.MAIN_277)[2:4]
        self.assertEqual(third.birth_year, "1920")
        self.assertEqual(third.origin_place, "Balatuna")
        self.assertEqual(fourth.birth_year, "1922")
        self.assertEqual(fourth.origin_place, "Morovi\u0107a")

    def test_a_residence_with_no_age_or_year_beside_it(self):
        people = self._by_surname(self.MAIN_277)
        self.assertEqual(people["Bogdanovi\u0107"].origin_place, "Prhova")
        self.assertEqual(people["Bogdanovi\u0107"].name_raw, "Ra\u0161ko Bogdanovi\u0107")

    def test_where_the_person_was_at_the_time_of_writing_is_left_unread(self):
        """Deliberate, and the reason is in the parser.  Br. 277's sentences go
        on to say where the person is now -- a camp, a prison, a partisan
        detachment -- and reading that into ``camp`` would file three different
        kinds of statement as one, from a source that is a staff's report of
        what it believed rather than a register's entry."""
        for p in self._by_surname(self.MAIN_277).values():
            self.assertIsNone(p.camp)

    def test_a_sentence_that_states_neither_is_left_alone(self):
        """Br. 277's first row names a partisan detachment and no residence.
        The preposition is absent, so nothing is read and nothing is cut."""
        p = self._by_surname(self.MAIN_277)["Kova\u010devi\u0107"]
        self.assertIsNone(p.origin_place)
        self.assertIsNone(p.age)
        self.assertIn("partizanskom", p.name_raw)


if __name__ == "__main__":
    unittest.main()
