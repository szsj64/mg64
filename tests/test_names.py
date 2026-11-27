# -*- coding: utf-8 -*-
"""Reading a printed name cell, and folding a name onto its comparison key.

Two modules, tested together because they are the two halves of one question:
:mod:`linkkit.tables` decides which token of "Finci B. Rafael" is the given
name, and :mod:`linkkit.namenorm` decides whether that given name is the same
as somebody else's "Dawid".  A mistake in either one shows up as a missing
link, and a missing link shows up as nothing at all -- which is why these two
get the most cases here.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.  Where a docstring
below cites a volume and document number, it names where the *shape* of the
cell was seen; the name in the cell is invented.
"""

from __future__ import annotations

import re
import unittest

from linkkit import campplace, namenorm, ocr, tables
from sources import miletic


class SplitNameConventions(unittest.TestCase):
    """The five conventions :func:`tables.split_name` says the volumes use.

    Its docstring lists them by example; those examples are the cases below.
    The third of them -- the women's rosters, where the patronymic is set last
    and in the nominative -- is the only one that cannot be read off the cell
    alone, and it has its own file: ``test_womenslists.py``.
    """

    def test_surname_given_comma_patronymic(self):
        out = tables.split_name("Halfon Rafael, Jakoba")
        self.assertEqual(out["surname"], "Halfon")
        self.assertEqual(out["given_name"], "Rafael")
        self.assertEqual(out["father_name"], "Jakoba")

    def test_surname_genitive_patronymic_given(self):
        """"Radakovic Jove Mirko": the middle token is the father, not a name part.

        The genitive is what disambiguates this from the form above; see
        :func:`tables._is_genitive`.
        """
        out = tables.split_name("Radakovi\u0107 Jove Mirko")
        self.assertEqual(out["surname"], "Radakovi\u0107")
        self.assertEqual(out["father_name"], "Jove")
        self.assertEqual(out["given_name"], "Mirko")

    def test_surname_given_nominative_patronymic(self):
        """"Tarac Marija Nedo": the same three tokens, read the other way round.

        Nothing in the cell distinguishes this from the case above -- Marija in
        the nominative has the ending Jove has in the genitive -- so the
        document's own title decides.  See ``test_womenslists.py``.
        """
        out = tables.split_name("Tara\u010d Marija Ne\u0111o", women_only=True)
        self.assertEqual(out["surname"], "Tara\u010d")
        self.assertEqual(out["given_name"], "Marija")
        self.assertEqual(out["father_name"], "Ne\u0111o")

    def test_surname_initial_given(self):
        out = tables.split_name("Finci B. Rafael")
        self.assertEqual(out["surname"], "Finci")
        self.assertEqual(out["father_initial"], "B")
        self.assertEqual(out["given_name"], "Rafael")
        self.assertIsNone(out["father_name"])

    def test_patronymic_in_parentheses(self):
        out = tables.split_name("Puli\u0107 Ante (Marka)")
        self.assertEqual(out["surname"], "Puli\u0107")
        self.assertEqual(out["given_name"], "Ante")
        self.assertEqual(out["father_name"], "Marka")

    def test_two_tokens_are_surname_then_given(self):
        out = tables.split_name("Kosti\u0107 Radak")
        self.assertEqual((out["surname"], out["given_name"]), ("Kosti\u0107", "Radak"))

    def test_single_token_is_a_surname_and_is_flagged(self):
        out = tables.split_name("Ethem")
        self.assertEqual(out["surname"], "Ethem")
        self.assertIn("name_single_token", out["flags"])


class DittoedSurnameRows(unittest.TestCase):
    """``has_surname=False``: the rows whose surname was printed as a ditto.

    The comment in :func:`tables._split_name` records that reading these
    naively -- first token is the given name -- filed the father's initial as
    the given name and the given name as the father's, for 267 of the 1,424
    records carrying ``surname_inherited``.  These are the cases it names.
    """

    def test_initial_before_given_name_is_read_as_an_initial(self):
        """"M. Santo" under a dittoed surname: given name Santo, initial M."""
        out = tables.split_name("M. Santo", has_surname=False)
        self.assertEqual(out["given_name"], "Santo")
        self.assertEqual(out["father_initial"], "M")
        self.assertIsNone(out["father_name"])

    def test_the_real_record_that_prompted_the_fix(self):
        """Volume I prints an initial and a given name beneath a dittoed
        surname; the cell here, "B. Samuel", is constructed in that shape."""
        out = tables.split_name("B. Samuel", has_surname=False)
        self.assertEqual(out["given_name"], "Samuel")
        self.assertEqual(out["father_initial"], "B")

    def test_a_lone_given_name_is_still_a_given_name(self):
        out = tables.split_name("Gizela", has_surname=False)
        self.assertEqual(out["given_name"], "Gizela")
        self.assertIsNone(out["father_initial"])

    def test_a_broken_capital_is_not_taken_for_an_initial(self):
        """OCR splitting "Cvijetko" into "C vi jetko" must not read C as a father.

        The guard is that the token after the capital has itself to look like a
        name.  "vi" does not, so the old reading stands, which the comment
        calls no worse.
        """
        out = tables.split_name("C vi jetko", has_surname=False)
        self.assertNotEqual(out["father_initial"], "C")
        self.assertEqual(out["given_name"], "C")


class AnUnmarkedRepeatIsStillARepeat(unittest.TestCase):
    """The surname column left empty says what a repeat mark says.

    Volume III's Br. 158 settles it on a single page.  It sets

        1. Finci S. Jakov       194
        2.        A. Rafael     158
        3.    "   B. Samuel     159

    Row 3 marks the repeated surname and row 2 does not, and both men are
    Fincis.  (The names are constructed; the layout is the page's.)  Only row 3 was being read that way: row 2 had ``A.`` for a
    surname -- in the blocking field -- and the rows beneath it inherited that
    letter, so one unmarked repeat carried it down a run.  Eleven documents
    print this list, and between them 108 records were reading a father's
    initial as a family name.

    The rule keys on the printed abbreviation, not on the repeat mark, which
    is the point: the mark is what these scans lose.
    """

    def test_the_unmarked_repeat_is_recognized(self):
        self.assertTrue(tables.opens_with_fathers_initial("A. Rafael"))

    def test_a_cell_that_prints_its_surname_is_not_a_repeat(self):
        self.assertFalse(tables.opens_with_fathers_initial("Finci S. Jakov"))

    def test_a_bare_given_name_is_not_a_repeat_by_this_rule(self):
        """It may still be one; the ditto mark is what would say so."""
        self.assertFalse(tables.opens_with_fathers_initial("Rafael"))

    def test_the_abbreviating_stop_is_required(self):
        """Br. 48 redacts a surname as "V . . . Fritz", printing no stop
        against the letter.  That is the source withholding a name, not a
        repeat, and copying the line above onto it would invent one."""
        self.assertFalse(tables.opens_with_fathers_initial("V . . . Fritz"))

    def test_a_broken_capital_is_not_a_repeat(self):
        """The same guard the ditto reader uses: "C vi jetko" is one name the
        OCR tore, and "vi" is not a name token."""
        self.assertFalse(tables.opens_with_fathers_initial("C vi jetko"))

    def test_two_initials_are_not_a_repeat(self):
        self.assertFalse(tables.opens_with_fathers_initial("A. B."))

    def test_the_cell_then_reads_straight(self):
        """What the parser does once the rule has fired."""
        out = tables.split_name("A. Rafael", has_surname=False)
        self.assertEqual(out["given_name"], "Rafael")
        self.assertEqual(out["father_initial"], "A")
        self.assertIsNone(out["surname"])

    def test_read_as_printed_matter_the_letter_becomes_the_surname(self):
        """Which is the defect: this is what the 108 records held."""
        out = tables.split_name("A. Rafael", has_surname=True)
        self.assertEqual(out["surname"], "A.")


class TheAlphabetOfANameIsEveryLetter(unittest.TestCase):
    """These volumes print German-Jewish names, not only Serbo-Croatian ones.

    :func:`tables.is_name_token` must admit more than ASCII plus the five
    Croatian letters, which is the alphabet of the Serbo-Croatian names and of nothing
    else these lists set.  The Jewish communities of Zagreb and Osijek are in
    the same lists under names printed with umlauts, and every one of them
    failed a test that means "could be a name": 81 surnames and 54 given names.
    """

    def test_an_umlaut_is_a_letter(self):
        for token in ("M\u00fcller", "K\u00f6nig", "L\u00f6wy", "F\u00fcrst",
                      "B\u00fcchler", "Eisenst\u00e4dter"):
            with self.subTest(token=token):
                self.assertTrue(tables.is_name_token(token))

    def test_the_croatian_letters_still_pass(self):
        for token in ("\u010cengi\u0107", "\u0160imunovi\u0107", "\u0110uri\u0107"):
            with self.subTest(token=token):
                self.assertTrue(tables.is_name_token(token))

    def test_the_capital_is_still_required(self):
        """It is what keeps out scanned ditto residue and common nouns."""
        for token in ("li", "it", "ji", "yt", "n", "godine",
                      "u\u010diteljica", "\u0161egrt"):
            with self.subTest(token=token):
                self.assertFalse(tables.is_name_token(token))

    def test_a_token_holding_something_other_than_a_letter_fails(self):
        for token in ("2uti\u0107", "B.David", "G..", "\u2022t", "X\u00bbr."):
            with self.subTest(token=token):
                self.assertFalse(tables.is_name_token(token))

    def test_the_ditto_guard_can_now_see_the_printed_surname(self):
        """The count is what decides whether a ditto stands for a surname."""
        self.assertEqual(tables.printed_name_tokens("K\u00f6nig Oskar, Ignaca"), 2)

    def test_and_so_the_cell_reads_straight(self):
        out = tables.split_name("K\u00f6nig Oskar, Ignaca")
        self.assertEqual(out["surname"], "K\u00f6nig")
        self.assertEqual(out["given_name"], "Oskar")

    def test_a_german_patronymic_is_a_name(self):
        self.assertTrue(tables.is_patronymic("H\u00e4ndler"))


class PrintedNameTokens(unittest.TestCase):
    """What decides whether a ditto beside a cell stands for a surname.

    After the docstring: "Kamhi Leon, Morica" and "Leon, Morica" differ
    by exactly the surname and have to be counted differently; "Ethem" and
    "M. Santo" do not print a surname and have to be counted the same.
    """

    def test_surname_and_given_name_count_two(self):
        self.assertEqual(tables.printed_name_tokens("Kamhi Leon, Morica"), 2)

    def test_given_name_and_patronymic_count_one(self):
        self.assertEqual(tables.printed_name_tokens("Leon, Morica"), 1)

    def test_a_bare_given_name_counts_one(self):
        self.assertEqual(tables.printed_name_tokens("Ethem"), 1)

    def test_an_initial_does_not_count(self):
        self.assertEqual(tables.printed_name_tokens("M. Santo"), 1)

    def test_a_parenthesised_patronymic_does_not_count(self):
        self.assertEqual(tables.printed_name_tokens("Puli\u0107 Ante (Marka)"), 2)


class PatronymicIsAName(unittest.TestCase):
    """The check that stops a sentence being filed as a father's name.

    The comment on :data:`tables._NAME_TOKEN` records what the two shape rules
    admitted before it existed: "iz Adasevaca, u Jasenovcu", "bio u Kamnickom
    partizanskom odredu", "isto", "domacica" -- 1,659 of 6,560 values.
    """

    def test_a_personal_name_passes(self):
        self.assertTrue(tables.is_patronymic("Jakoba"))
        self.assertTrue(tables.is_patronymic("Ivan Marko"))

    def test_a_phrase_does_not(self):
        for text in ("iz Ada\u0161evaca, u Jasenovcu",
                     "bio u Kamni\u010dkom partizanskom odredu",
                     "isto", "doma\u0107ica"):
            with self.subTest(text=text):
                self.assertFalse(tables.is_patronymic(text))

    def test_a_rejected_patronymic_is_dropped_and_flagged_never_guessed(self):
        out = tables.split_name("Fekete Ilka, doma\u0107ica")
        self.assertIsNone(out["father_name"])
        self.assertIn("patronymic_not_a_name", out["flags"])


class ACampIsNotAFathersName(unittest.TestCase):
    """The comma tail is also where some lists put the camp.

    "Pero Kureti\u0107, Jasenovac" is shaped exactly like "Kamhi Leon,
    Morica", so only the camp vocabulary can tell them apart.  Read as a name
    the place was then inflected as one: ``father_name_nom='Gradi\u0161ko'``, a
    word of no language and on no page.
    """

    def test_a_camp_is_refused(self):
        for text in ("Jasenovac", "Gradi\u0161ka", "St. Gradi\u0161ka",
                     "Stara Gradi\u0161ka", "Jasenovcu", "Gradiska"):
            with self.subTest(text=text):
                self.assertFalse(tables.is_patronymic(text))

    def test_the_other_gradiskas_are_different_towns(self):
        """The shared vocabulary already knows this; the point is that it is
        the *shared* one, so the two readings cannot drift apart."""
        for text in ("Nova Gradi\u0161ka", "Bosanska Gradi\u0161ka"):
            with self.subTest(text=text):
                self.assertTrue(tables.is_patronymic(text))

    def test_an_ordinary_patronymic_still_passes(self):
        for text in ("Morica", "Jakoba", "Ivana", "Novak", "Ivan Marko"):
            with self.subTest(text=text):
                self.assertTrue(tables.is_patronymic(text))

    def test_the_row_keeps_its_person_and_declares_the_loss(self):
        """Only the fabricated field goes; the two name fields are untouched."""
        out = tables.split_name("Kureti\u0107 Pero, Jasenovac")
        self.assertEqual(out["surname"], "Kureti\u0107")
        self.assertEqual(out["given_name"], "Pero")
        self.assertIsNone(out["father_name"])
        self.assertIn("patronymic_not_a_name", out["flags"])


class ACampAfterADash(unittest.TestCase):
    """The other position a camp is printed in a name cell.

    Because the dash was no boundary at all, "Zdravko BOROVIC -- Jasenovac" was
    read as three name tokens, the first taken as the surname and the last as
    the given name.  BOROVIC was dropped and the record went out as a man named
    Zdravko Jasenovac, with the camp in the field the linkage blocks on.
    """

    def test_the_surname_comes_back(self):
        for raw, surname, given in (
                ("Zdravko BOROVIC \u2014 Jasenovac", "Zdravko", "BOROVIC"),
                ("Ru\u017eica KOPClC \u2014 Gradi\u0161ka", "Ru\u017eica", "KOPClC"),
                ("Ivo LON\u010cAREVI\u0106 \u2014 Jasenovac", "Ivo", "LON\u010cAREVI\u0106")):
            with self.subTest(raw=raw):
                out = tables.split_name(raw)
                self.assertEqual(out["surname"], surname)
                self.assertEqual(out["given_name"], given)
                self.assertIn("camp_after_the_name", out["flags"])

    def test_a_dash_that_joins_two_surnames_is_not_a_boundary(self):
        """Volume I's Br. 7 and Br. 188 print one man under two surnames, and
        the name goes on after the dash.  Cutting there would throw the given
        name away, so only a camp tail is cut."""
        for raw, given in (("Brali\u0107 \u2014 Markovi\u0107 Stjepan", "Stjepan"),
                           ("Kalinovi\u0107 \u2014 Ra\u0161ani\u0107 Bo\u017eidar", "Bo\u017eidar"),
                           ("Hudak \u2014 Mudrini\u0107 Joso, Andre", "Joso")):
            with self.subTest(raw=raw):
                out = tables.split_name(raw)
                self.assertEqual(out["given_name"], given)
                self.assertNotIn("camp_after_the_name", out["flags"])

    def test_a_hyphen_inside_a_word_is_a_double_barreled_surname(self):
        out = tables.split_name("Kova\u010d-Horvat Ivan")
        self.assertEqual(out["surname"], "Kova\u010d-Horvat")
        self.assertEqual(out["given_name"], "Ivan")

    def test_a_dash_between_two_places_is_not_reached(self):
        """"Breza--Visoko" is a pair of towns, and the comma cuts first."""
        out = tables.split_name("Matija\u0161evi\u0107 Ranko, Breza\u2014Visoko,")
        self.assertEqual((out["surname"], out["given_name"]),
                         ("Matija\u0161evi\u0107", "Ranko"))

    def test_the_camp_is_cut_before_the_comma_tail_is_read(self):
        out = tables.split_name("Mijo BAKIC, bravar \u2014 Jasenovac")
        self.assertEqual((out["surname"], out["given_name"]), ("Mijo", "BAKIC"))
        self.assertIsNone(out["father_name"])


class TrailingTokens(unittest.TestCase):
    """Whatever the printer set after the name is peeled off the end.

    The comment names the three shapes (constructed here): the year and trade
    in "Hamzic Rasim 1923. kom.", the dependants in "Fekete Ilka sa djecom", a
    syllable the OCR broke off in "Pinto Maj er".  Without this, each was exported as
    somebody's given name, because the rule reads the last token as the given
    name.
    """

    def test_year_and_trade_are_peeled(self):
        out = tables.split_name("Hamzi\u0107 Rasim 1923. kom.")
        self.assertEqual(out["surname"], "Hamzi\u0107")
        self.assertEqual(out["given_name"], "Rasim")
        self.assertIn("name_trailing_tokens", out["flags"])

    def test_peeling_stops_at_two_tokens(self):
        """A surname and a given name always remain, whatever the tail says."""
        out = tables.split_name("Fekete Ilka sa djecom")
        self.assertTrue(out["surname"] and out["given_name"])


class ANameWithNoCapitalInItIsNotAName(unittest.TestCase):
    """What the peel above stops on, when the line was never a name cell.

    ``while len(parts) > 2`` is right for a name cell, where the two tokens it
    stops on are the name, and wrong for a line of prose that reached the row
    builder some other way, where it stops one clause short and hands out the
    two words it happened to stop on.  Nothing downstream then asks whether
    those two could be a name, and thirteen rows of the corpus were exported
    with a surname and a given name neither of which is capitalized.

    A printed name carries a capital -- these lists set names in capitals, in
    small capitals, or with an initial capital, and never wholly in lower case
    -- so :func:`tables.split_name` refuses the name and keeps the printed line
    in ``row_raw``.

    **Both** parts have to fail, and that is the whole of the difference
    between this and a rule that would do damage: some fifty rows print one
    capitalized part against one lower-case one, they are four unrelated
    defects that were examined together and declined, and about half of them
    are people whose record is right but for the one field.
    """

    #: The name cell of each of the thirteen, as the row builder handed it over
    #: -- the running number has already been taken off by then.  Not one of
    #: them is a person.
    REFUSED = [
        # prilog 14 sets its entries as numbered sentences that run to a second
        # line, and the year opening that second line is read as the number.
        "godine uJasenovcu",
        "godine i streljan.",
        "godine i streljana.",
        # volume I's Br. 188 counts children the list does not name
        "nekr\u0161ten sin",
        "jedno dete bez imena",
        "jedno nekr\u0161teno \u017eensko djete",
        # prose fragments and form fields
        "na erar. zemlj.",
        "ku\u0107a od drveta",
        "uhap\u0161ena u velja\u010di)",
        "nalazi u partizanima",
        "mjesecu ja- gestapovci",
    ]

    #: Shaped like the corpus rows (surname fragments altered), and every
    #: one of them keeps its record.
    KEPT = [
        ("n Jela", "Jela"),                      # mangled repeat mark
        ("rakov Mom\u010dilo", "Mom\u010dilo"),            # spilled surname column
        ("Kaj on", "Kaj"),                       # surname broken in two
        ("B erscher", "B"),
        ("u\u010diteljica Dobrila", "Dobrila"),       # spilled trade column
        ("\u0161egrt Stanko", "Stanko"),
        ("\u010du\u010dak Branko", "Branko"),
    ]

    def test_the_rows_that_print_no_capital_at_all_are_refused(self):
        for raw in self.REFUSED:
            with self.subTest(raw=raw):
                out = tables.split_name(raw)
                self.assertIsNone(out["surname"])
                self.assertIsNone(out["given_name"])
                self.assertIn("name_not_capitalized", out["flags"])

    def test_a_row_that_prints_one_capital_keeps_its_name(self):
        """The declined families, asserted here so that narrowing the rule to
        require both parts capitalized would fail loudly."""
        for raw, expected in self.KEPT:
            with self.subTest(raw=raw):
                out = tables.split_name(raw)
                self.assertNotIn("name_not_capitalized", out["flags"])
                self.assertIn(expected,
                              (out["surname"], out["given_name"]))

    def test_an_ordinary_name_is_not_touched(self):
        out = tables.split_name("Halfon Rafael, Jakoba")
        self.assertEqual((out["surname"], out["given_name"]),
                         ("Halfon", "Rafael"))
        self.assertNotIn("name_not_capitalized", out["flags"])

    def test_a_dittoed_surname_is_never_asked(self):
        """``has_surname=False`` says the surname was a repeat mark and comes
        from the line above, so this function never sees the part the capital
        would be in.  Volume II's Br. 356 dittoes a surname over a given name
        the scan read as ``2ivko`` -- \u017divko with the caron folded into a 2 --
        and volume III's prilog 16 dittoes one over a lower-case OCR fragment.
        Both are people; asking would refuse both.  (Cells constructed.)"""
        for raw in ("2ivko, Radana", "yu\u010dkovi\u0107 Mirko"):
            with self.subTest(raw=raw):
                out = tables.split_name(raw, has_surname=False)
                self.assertIsNotNone(out["given_name"])
                self.assertNotIn("name_not_capitalized", out["flags"])

    def test_an_empty_cell_states_no_name_and_is_not_a_refusal(self):
        """Nothing to refuse is not the same as a name that failed the test,
        and only the second gets the flag."""
        out = tables.split_name("")
        self.assertNotIn("name_not_capitalized", out["flags"])


class ARomanNumeralInTheTrailingPosition(unittest.TestCase):
    """A spilled month or labor group stopped the peel and became a name.

    These lists set the month of a date and the number of a labor group in
    Roman, and when either column runs into the name column the numeral is left
    standing at the end of the name cell.  :func:`tables.is_name_token` passes
    it -- "VIII" is letters and nothing else -- so the peel halted there and the
    rule that reads the last token as the given name took it.

    The clause is inseparable from the camp clause beside it, which is why they
    were made together.  Prilog 14 prints the month *between* the name and the
    camp, so peeling only the camp stops the peel one token later, on "VIII",
    and pushes the real given name into ``father_name`` -- where it is
    de-inflected as a genitive on the way to ``father_name_nom`` and comes out
    as a truncated stem.  Those are words in no language.
    """

    #: Cells shaped like prilog 14's (names constructed), with the reading
    #: the two clauses together give back.
    SPILLED = (
        ("Bijelski S. Mara VIII Jasenovac", "Bijelski", "Mara"),
        ("Radovanovi\u0107 Vida VIII Jasenovac", "Radovanovi\u0107", "Vida"),
        ("Radovanovi\u0107 Stana VIII Jasenovac", "Radovanovi\u0107", "Stana"),
        ("Radovanovi\u0107 Milka VIII Jasenovac", "Radovanovi\u0107", "Milka"),
        ("Radovanovi\u0107 Du\u0161an VIII Jasenovac", "Radovanovi\u0107", "Du\u0161an"),
    )

    def test_the_given_name_comes_back(self):
        for raw, surname, given in self.SPILLED:
            with self.subTest(raw=raw):
                out = tables.split_name(raw)
                self.assertEqual(out["surname"], surname)
                self.assertEqual(out["given_name"], given)

    def test_no_patronymic_is_invented_on_the_way(self):
        """The failure this replaced put the given name in the father's field."""
        for raw, _surname, _given in self.SPILLED:
            with self.subTest(raw=raw):
                self.assertIsNone(tables.split_name(raw)["father_name"])

    def test_an_initial_between_the_names_is_still_read_as_one(self):
        out = tables.split_name("Bijelski S. Mara VIII Jasenovac")
        self.assertEqual(out["father_initial"], "S")

    def test_a_single_capital_is_left_for_the_initial_rule(self):
        """"I." and "V." in a name cell are initials far more often than ones
        and fives, and the initial is a field this parser fills."""
        out = tables.split_name("Kabiljo S. Leon I.")
        self.assertEqual(out["surname"], "Kabiljo")
        self.assertIn("I", (out["given_name"], out["father_initial"]))

    def test_the_lenient_reading_would_have_taken_real_given_names(self):
        """Why `_ROMAN_STRICT` and not :func:`ocr.roman_to_int`.

        The lenient reader upper-cases first and accepts forms no compositor
        would set.  That is right on a cell already known to hold a date and
        wrong on a name token: asked of every name token in the corpus it says
        yes to two given names these volumes print, and to the word "and".
        """
        for token in ("Vili", "Cvi", "Ci", "i", "vi"):
            with self.subTest(token=token):
                self.assertIsNotNone(ocr.roman_to_int(token))
                self.assertFalse(tables._ROMAN_STRICT.match(token))

    def test_a_capitalized_surname_of_roman_letters_survives(self):
        """The canonical form is what keeps MIL and CVIC out of the peel."""
        for token in ("MIL", "CVIC", "LIC", "VV", "IIII"):
            with self.subTest(token=token):
                self.assertFalse(tables._ROMAN_STRICT.match(token))

    def test_the_numerals_the_documents_actually_print(self):
        for token in ("VIII", "VII", "XII", "IX", "III", "II", "VI", "XI"):
            with self.subTest(token=token):
                self.assertTrue(tables._ROMAN_STRICT.match(token))

    def test_the_dateline_of_a_roster_stops_looking_like_a_person(self):
        """Volume III's Br. 70 heads a column "Stanje 30. VI. 1942.".

        With the numeral gone what is left fails the test for a person, so the
        row is refused rather than exported as a man surnamed Stanje.
        """
        out = tables.split_name("Stanje 30. VI.")
        self.assertNotEqual(out["given_name"], "VI")


class ACampInTheTrailingPosition(unittest.TestCase):
    """The peel stopped at a camp, because a camp is a well-formed word.

    :func:`tables.is_name_token` asks about the shape of a token, not about
    what it means, and "Jasenovac" passes on shape.  So the peel halted there
    and handed it to the rule that reads the last token as the given name.
    Volume III's prilog 14 sets a place column hard against the name column;
    nine people went out of it with the camp in the field the linkage blocks
    on, and a tenth out of volume II's Br. 319.

    The clause that fixes it is not a new vocabulary.  Two other positions a
    camp is printed in -- the dash tail and the comma tail -- already refuse it
    through :func:`campplace.is_camp_place`; the peel was the one of the three
    that did not ask.  So the tests below check the consistency as much as the
    outcome.
    """

    #: Cells shaped like prilog 14's and Br. 319's (names constructed),
    #: with the camp they ended on.
    SPILLED = (
        "Bijelski S. Mara VIII Jasenovac",
        "Radovanovi\u0107 Vida VIII Jasenovac",
        "Radovanovi\u0107 Du\u0161an VIII Jasenovac",
        "\u0110uki\u0107 Milan Jasenovac",
        "Peji\u0107 \u0110uro Jasenovac",
    )

    def test_the_camp_is_off_every_name_field(self):
        for raw in self.SPILLED:
            with self.subTest(raw=raw):
                out = tables.split_name(raw)
                for field in ("surname", "given_name", "father_name"):
                    self.assertFalse(
                        campplace.is_camp_place(out[field] or ""),
                        f"{field} still holds a camp")

    def test_the_peel_says_it_peeled(self):
        for raw in self.SPILLED:
            with self.subTest(raw=raw):
                self.assertIn("name_trailing_tokens",
                              tables.split_name(raw)["flags"])

    def test_the_name_proper_is_kept(self):
        """The point of peeling is what is left, not what comes off."""
        out = tables.split_name("\u0110uki\u0107 Milan Jasenovac")
        self.assertEqual((out["surname"], out["given_name"]),
                         ("\u0110uki\u0107", "Milan"))

    def test_the_two_token_floor_still_holds(self):
        """The camp clause must not be able to empty a cell.

        Peeling stops at two tokens whatever the reason for peeling, so a cell
        that is nothing but a place still yields a record with both fields
        filled -- flagged, and with the line as printed in ``row_raw`` -- which
        is a better reading of the page than no record at all.
        """
        for raw in ("Jasenovac Jasenovac", "Stara Gradi\u0161ka"):
            with self.subTest(raw=raw):
                out = tables.split_name(raw)
                self.assertTrue(out["surname"])
                self.assertTrue(out["given_name"])

    def test_a_surname_that_merely_looks_like_a_place_is_untouched(self):
        """The vocabulary reads whole words, so Gradi\u0161ar is not Gradi\u0161ka."""
        for raw, surname, given in (
                ("Gradi\u0161ar Ivan Marko", "Gradi\u0161ar", "Marko"),
                ("Jasenovski Petar Ivan", "Jasenovski", "Ivan")):
            with self.subTest(raw=raw):
                out = tables.split_name(raw)
                self.assertEqual(out["surname"], surname)
                self.assertEqual(out["given_name"], given)

    def test_the_three_camp_positions_agree(self):
        """One vocabulary, three places it is asked, so they cannot drift.

        The dash tail, the comma tail and the peel each refuse a camp; this
        states that in one place so that a change to any one of them which
        leaves the others behind fails here.
        """
        self.assertFalse(tables.is_patronymic("Jasenovac"))
        self.assertIn("camp_after_the_name",
                      tables.split_name("Zdravko BOROVIC \u2014 Jasenovac")["flags"])
        self.assertNotEqual(
            tables.split_name("\u0110uki\u0107 Milan Jasenovac")["given_name"],
            "Jasenovac")


class APrintedTitleIsNotAName(unittest.TestCase):
    """A title is dropped from the name, wherever the compositor set it.

    Six abbreviations occur -- dr, ing, in\u017e, mr, prof, dipl -- and each one
    sits exactly where the splitter's shape rules expect a name, so each was
    being filed as one.  Three distinct wrong readings resulted, and the cases
    below are one cell for each, shaped like the corpus's (names constructed).
    """

    #: (cell, surname, given name, father's name).  Constructed cells in all
    #: three shapes: title first, title in the middle, title last.
    CELLS = (
        ("Dr. Hirschl Leopold", "Hirschl", "Leopold", None),
        ("Frank Ing. Zdenko", "Frank", "Zdenko", None),
        ("Grubi\u0161a Tomo Ing.", "Grubi\u0161a", "Tomo", None),
        ("Radulovi\u0107 dr. Milorad, Jovin", "Radulovi\u0107", "Milorad", "Jovin"),
    )

    def test_the_title_is_dropped_and_the_name_reads_straight(self):
        for raw, surname, given, father in self.CELLS:
            with self.subTest(raw=raw):
                out = tables.split_name(raw)
                self.assertEqual(out["surname"], surname)
                self.assertEqual(out["given_name"], given)
                self.assertEqual(out["father_name"], father)

    def test_the_drop_is_recorded(self):
        for raw, _, _, _ in self.CELLS:
            with self.subTest(raw=raw):
                self.assertIn("name_title_dropped",
                              tables.split_name(raw)["flags"])

    def test_a_title_never_reaches_a_name_field(self):
        for raw, *_ in self.CELLS:
            out = tables.split_name(raw)
            for field in ("surname", "given_name", "father_name"):
                with self.subTest(raw=raw, field=field):
                    self.assertFalse(tables.TITLE.match(out[field] or "x"))

    def test_a_cell_that_is_nothing_but_a_title_keeps_it(self):
        """Dropping it would leave no name at all, which reads the page worse.

        An empty record says the page named nobody; a flagged one says the
        parser could not tell who, and the line is still in ``row_raw``.
        """
        out = tables.split_name("Dr.")          # the stop is stripped upstream
        self.assertEqual(out["surname"], "Dr")
        self.assertNotIn("name_title_dropped", out["flags"])

    def test_a_title_is_not_a_printed_name_token(self):
        """Which is what lets a ditto beside it resolve to the real surname.

        Volume II's Br. 356 prints a cell shaped "195. \u201e Ing. Oskar, Ljudevita": the
        surname is the repeat mark, and counting *Ing.* as a name token said
        the cell had printed one, so *Ing.* became the surname of that row and
        of the five rows that then repeated it.
        """
        self.assertEqual(tables.printed_name_tokens("Ing. Oskar, Ljudevita"), 1)
        self.assertEqual(tables.printed_name_tokens("Fuchs Oskar, Ljudevita"), 2)

    def test_the_inherited_surname_then_reaches_the_row(self):
        out = tables.split_name("Ing. Oskar, Ljudevita", has_surname=False)
        self.assertEqual(out["given_name"], "Oskar")
        self.assertEqual(out["father_name"], "Ljudevita")
        self.assertIsNone(out["surname"])


class TheFusionRepairNeedsAWordOnItsLeft(unittest.TestCase):
    """:data:`ocr._FUSED` splits two run-together words, and nothing else.

    A missing space is what fuses "Kuli\u0107Zoran", so the repair belongs at a
    lower->Upper boundary.  But the thing on the left of that boundary has to
    be a *word*, and a single minuscule standing between two majuscules is not
    one.  In a run of capitals such a letter is a mis-read capital: these
    volumes set Br. 157 and Br. 293 in caps, and a name like "KOP\u010cI\u0106" comes off
    the page as "KOPClC".  Split there, "Slavica KOP\u010cI\u0106" is read as surname *Slavica*,
    given name *C* -- and the surname is the field linkage blocks on.

    The rule only ever declines to split, so it cannot lose a name that the
    old one kept; the cases below check both halves of that claim.
    """

    #: (cell, surname, given name).  Each is constructed in the shape of a
    #: corpus cell, OCR damage included.
    RESTORED = (
        ("Slavica KOPClC", "Slavica", "KOPClC"),
        ("Jela BOGDANOViC", "Jela", "BOGDANOViC"),
        ("\u0110oko BAKCiC", "\u0110oko", "BAKCiC"),
        ("Danica PiSki\u0107", "Danica", "PiSki\u0107"),
        ("MaSi\u0107 Stojka", "MaSi\u0107", "Stojka"),
        ("Vajner MaKs", "Vajner", "MaKs"),
    )

    #: Cells whose fusion is genuine and must still be repaired.
    STILL_SPLIT = (
        ("Kuli\u0107Zoran", "Kuli\u0107 Zoran"),
        ("Ratkovi\u0107Savo", "Ratkovi\u0107 Savo"),
        ("r. 1919. uBanja", "r. 1919. u Banja"),
    )

    def test_a_lone_minuscule_among_capitals_is_not_a_word_boundary(self):
        for cell, surname, given in self.RESTORED:
            with self.subTest(cell=cell):
                out = tables.split_name(cell)
                self.assertEqual(out["surname"], surname)
                self.assertEqual(out["given_name"], given)

    def test_and_so_the_cell_yields_no_stray_patronymic(self):
        """The half the split tore off is not filed as the father's name."""
        for cell, _surname, _given in self.RESTORED:
            with self.subTest(cell=cell):
                self.assertIsNone(tables.split_name(cell)["father_name"])

    def test_a_real_fusion_is_still_repaired(self):
        for cell, want in self.STILL_SPLIT:
            with self.subTest(cell=cell):
                self.assertEqual(ocr.split_fused(cell), want)

    def test_a_one_letter_word_still_counts_as_a_word(self):
        """"u" is a preposition, not a stray letter: it is preceded by a space.

        This is why the rule looks at what precedes the minuscule rather than
        simply demanding two of them.
        """
        self.assertEqual(ocr.split_fused("uJasenovac"), "u Jasenovac")

    def test_the_rule_only_ever_declines_to_split(self):
        """Whatever it does, it never inserts a space the old rule would not.

        Stated as a property over every cell above, so a later widening of the
        pattern cannot quietly turn it into something that splits more.
        """
        loose = re.compile(r"(?<=[a-z\u010d\u0107\u017e\u0161\u0111])"
                           r"(?=[A-Z\u010c\u0106\u017d\u0160\u0110])")
        cells = ([c for c, _s, _g in self.RESTORED]
                 + [c for c, _w in self.STILL_SPLIT])
        for cell in cells:
            with self.subTest(cell=cell):
                mine = {m.start() for m in ocr._FUSED.finditer(cell)}
                self.assertLessEqual(mine, {m.start() for m in loose.finditer(cell)})


class TheDigitTwoAmongLettersIsAZCaron(unittest.TestCase):
    """:func:`ocr.restore_z_caron` reads a 2 standing among letters as \u017d.

    The plate wears the crossbar of \u017d into the bowl of a 2, so \u017dUTI\u0106 comes off
    the page as "2uti\u0107".  A token with a digit in it fails every name test
    there is, so those surnames were being refused outright -- and the surname
    is the field linkage blocks on.

    The census behind the rule is in the function's own docstring: 90
    occurrences across all three volumes, 35 distinct forms, every one of them
    \u017d, no counter-case.  The cases below are drawn from that census, and the
    second half of the class is the more important one: each shape the rule
    must *not* touch is checked on its own, because the danger here is a
    repair that dresses up noise as a word.
    """

    #: Real corpus tokens, with the reading the rule restores.
    REPAIRED = (
        ("2uti\u0107", "\u017duti\u0107"),
        ("2ivko", "\u017divko"),
        ("2idovi", "\u017didovi"),
        ("2rtve", "\u017drtve"),
        ("2UPU", "\u017dUPU"),
        ("SLU2BE", "SLU\u017dBE"),
        ("ORU2NI\u010cKOG", "ORU\u017dNI\u010cKOG"),
        ("RED2IC", "RED\u017dIC"),
        ("CARD2I\u0106", "CARD\u017dI\u0106"),
        ("BURUD2IJA", "BURUD\u017dIJA"),
        ("TRIVUND2U", "TRIVUND\u017dU"),
        ("2RO", "\u017dRO"),
    )

    #: Shapes left exactly as printed, each with the reason.
    LEFT_ALONE = (
        ("g2RO", "a 2 after a minuscule: the g is itself noise"),
        ("GV02\u0110AR", "a 0 for the O beside it, and 0/O cuts both ways"),
        ("USTA5K0M", "a 5 for the \u0160, one occurrence corpus-wide"),
        ("F1\u0160MAN", "a 1 that could be I or T"),
        ("US1ASKOG", "the same 1, standing for T here"),
        ("B2", "a block code: one letter is not a word"),
        ("K2", "a wing code, likewise"),
        ("2-V", "punctuation welded on: not a bare token"),
        ("48", "no letter at all"),
    )

    def test_the_forms_the_census_found(self):
        for token, want in self.REPAIRED:
            with self.subTest(token=token):
                self.assertEqual(ocr.restore_z_caron(token), want)

    def test_each_declined_shape_survives_untouched(self):
        for token, reason in self.LEFT_ALONE:
            with self.subTest(token=token, reason=reason):
                self.assertEqual(ocr.restore_z_caron(token), token)

    def test_a_numeral_standing_on_its_own_is_never_touched(self):
        """Br. 021 prints "Hrasno 48": a place and a house number.

        The rule runs per token precisely so that the 48, having no letter of
        its own, cannot borrow one from its neighbor.
        """
        self.assertEqual(ocr.restore_z_caron("Hrasno 48"), "Hrasno 48")
        self.assertEqual(ocr.restore_z_caron("2RO br. 1476/42"),
                         "\u017dRO br. 1476/42")

    def test_the_surname_now_reaches_the_row(self):
        """The point of the repair, stated at the layer that consumes it."""
        out = tables.split_name("HOD2I\u0106 Rasim")
        self.assertEqual(out["surname"], "HOD\u017dI\u0106")
        self.assertEqual(out["given_name"], "Rasim")

    def test_the_repair_declares_itself(self):
        """It is the one thing here that puts an unprinted character on record.

        Without the flag, :mod:`analysis.validate_parse` cannot find the value
        on the scanned line and files it as unaccounted for -- and that column
        is meant to hold what nobody can explain, not what the parser did on
        purpose.
        """
        self.assertIn("name_z_caron_restored",
                      tables.split_name("HOD2I\u0106 Rasim")["flags"])

    def test_a_cell_it_does_not_touch_raises_no_flag(self):
        for cell in ("Muji\u0107 Rasim", "GV02\u0110AR Luka", "Nick Stanko"):
            with self.subTest(cell=cell):
                self.assertNotIn("name_z_caron_restored",
                                 tables.split_name(cell)["flags"])

    def test_the_flag_is_known_to_the_loader(self):
        """A flag the loader does not know is a declaration nobody hears."""
        self.assertIn("name_z_caron_restored", miletic.INFERRED_FLAGS)
        self.assertEqual(miletic.INFERRED_FIELDS["name_z_caron_restored"],
                         ("name", "surname", "name_full"))

    def test_the_repair_is_matching_neutral(self):
        """\u017d folds to Z, so this changes what is displayed, not what links.

        Worth pinning: it means the rule cannot manufacture a link that the
        printed form would not have made, only rescue a record that had no
        surname to block on at all.
        """
        for _token, want in self.REPAIRED:
            with self.subTest(want=want):
                self.assertEqual(ocr.fold(want),
                                 ocr.fold(want.replace("\u017d", "Z")))


class CellTyping(unittest.TestCase):
    """A bare number is typed "serial" and recovered column-wise, not per cell.

    The comment on :data:`tables._AGE` says this is deliberate and not an
    ordering slip: one cell cannot tell an age from a running number, so a
    bare "38" stays a serial and :func:`tables.type_columns` demotes a serial
    column that does not count upward.  Both halves are tested, because the
    first is only defensible if the second works.
    """

    def test_a_bare_number_types_as_a_serial(self):
        self.assertEqual(tables.cell_type("38"), "serial")

    def test_a_suffixed_age_types_as_an_age(self):
        self.assertEqual(tables.cell_type("38 g."), "age")
        self.assertEqual(tables.cell_type("38 godina"), "age")

    def test_a_year_beats_a_serial(self):
        self.assertEqual(tables.cell_type("1922."), "year")

    def test_a_column_of_bare_ages_is_demoted_from_serial_to_age(self):
        """Small, heavily repeated, not counting upward: that is an age column."""
        table = [{0: v} for v in ("38", "41", "38", "22", "38", "41", "19", "38")]
        self.assertEqual(tables.type_columns(table, 1), ["age"])

    def test_a_column_that_counts_upward_stays_a_serial(self):
        table = [{0: str(n)} for n in range(1, 12)]
        self.assertEqual(tables.type_columns(table, 1), ["serial"])

    def test_a_column_of_dittoes_rendered_three_ways_is_learned(self):
        """What :func:`tables.ditto_vocabulary` is for: the mark is read off
        the column, because no fixed list of glyphs survives the next volume.
        """
        column = (["\u201e"] * 50 + ["55"] * 20 + ["tt"] * 10
                  + ["Ivan", "Marko", "Sava", "Pero"] * 5)
        learned = tables.ditto_vocabulary([{0: v} for v in column], 1)
        self.assertEqual(learned[0], {"\u201e", "55", "tt"})

    def test_the_rare_rendering_of_the_mark_is_still_the_mark(self):
        """Volume III's Br. 090, the case that widened the function.

        The right-hand column of the tailors' list holds one printed ditto and
        the scanner renders it seven ways.  Two of them recur -- ``li`` nine
        times, ``n`` five -- and five of them appear once each.  Requiring
        three occurrences of a *rendering* is requiring the scanner to repeat
        itself, and the rare misread, being rare, was the one left behind to be
        exported as a surname: fourteen men were filed under ``D``, ``yt``,
        ``ji``, ``JI`` and ``it`` instead of Koen, Levi and Montiljo.

        The repetition test still decides *whether this is a ditto column*.
        What it no longer decides is *which strings in it are the mark*; once
        the column is known, shape answers that on its own.
        """
        column = (["li"] * 9 + ["n"] * 5
                  + ["yt", "ji", "JI", "it", "D"]
                  + ["Koen", "Levi", "Montiljo", "Kabiljo", "Atijas",
                     "Danon", "Papo", "Alkalaj", "Gaon", "Kajon"])
        learned = tables.ditto_vocabulary([{0: v} for v in column], 1)
        self.assertEqual(learned[0],
                         {"li", "n", "yt", "ji", "JI", "it", "D"})

    def test_a_short_numeral_is_never_taken_on_shape_alone(self):
        """The exception the widening has to make, and why.

        A numeral in a qualifying column may be a registration number rather
        than a mark, and consecutive ones are the case that proves it: ``430``
        and ``431`` stand one under the other, three characters each, type as
        nothing meaningful, and neither repeats anything.  Shape cannot tell
        them from a repeat mark, so a numeral still has to have recurred
        ``min_repeats`` times before it is taken -- which is what makes
        ``test_a_concentrated_age_column_IS_read_as_a_ditto_column`` above
        continue to behave exactly as it did.
        """
        column = ["\u201e"] * 12 + ["430", "431", "432", "433"] + ["tt"]
        learned = tables.ditto_vocabulary([{0: v} for v in column], 1)
        self.assertEqual(learned[0], {"\u201e", "tt"})

    def test_a_serial_column_that_counts_upward_is_not_a_ditto_column(self):
        """Each value appears once, so ``min_repeats`` is never reached."""
        self.assertEqual(
            tables.ditto_vocabulary([{0: str(n)} for n in range(1, 200)], 1),
            [set()])

    def test_a_spread_out_age_column_is_not_a_ditto_column(self):
        """The defense the docstring rests on, on a realistic column."""
        ages = ([str(a) for a in range(17, 70)] * 2
                + ["22"] * 6 + ["19"] * 5 + ["25"] * 4)
        self.assertEqual(tables.ditto_vocabulary([{0: v} for v in ages], 1),
                         [set()])

    def test_a_concentrated_age_column_IS_read_as_a_ditto_column(self):
        """The limit of that defense, demonstrated rather than described.

        Concentration is the only thing separating ages from repeat marks
        here -- a bare number types as ``serial`` and ``serial`` is not in
        ``_MEANINGFUL`` -- so a column concentrated enough passes all three
        thresholds and every one of these ages is rewritten to a ditto.  The
        parse then has each of these men inherit the age of the man above him.

        This is asserted the way it behaves and not the way it ought to,
        because it is a live limitation of the shipped parser: closing it means
        moving the thresholds, and moving the thresholds re-parses every table
        in the corpus. What can be done without deciding that is to keep the
        limitation from being rediscovered, which is what this test is.
        The same docstring records that the three real age columns in the
        three volumes sit at 14%, 6% and 4% against a 15% threshold, so the
        hazard is real and did not fire.
        """
        ages = (["18"] * 40 + ["19"] * 12 + ["20"] * 10 + ["21"] * 8
                + ["17"] * 8 + [str(a) for a in range(22, 62)])
        learned = tables.ditto_vocabulary([{0: v} for v in ages], 1)
        self.assertEqual(learned[0], {"17", "18", "19", "20", "21"})
        rewritten = tables.apply_ditto_vocabulary({0: "18"}, learned)
        self.assertEqual(rewritten[0], "\u201e")

    def test_the_check_that_would_catch_it_runs_one_step_too_late(self):
        """``type_columns`` demotes a non-ascending serial column to ``age``,
        which is exactly the discrimination wanted -- but ``listparse`` has to
        learn the dittoes first, or a column of dittoes votes for whatever the
        OCR made of them.  Both halves are asserted so that the ordering is on
        the record as a constraint rather than as an oversight."""
        ages = [{0: v} for v in ("38", "41", "38", "22", "38", "41", "19", "38")]
        self.assertEqual(tables.type_columns(ages, 1), ["age"])
        self.assertIn("age", tables._MEANINGFUL)
        self.assertNotIn("serial", tables._MEANINGFUL)

    def test_a_demoted_column_can_then_be_a_ditto_column(self):
        """Why the demotion matters beyond its own column.

        ``_MEANINGFUL`` contains "age" and not "serial", so a bare-number age
        column left typed "serial" would be eligible to be read as a column of
        repeat marks.  Once demoted it is not.
        """
        self.assertIn("age", tables._MEANINGFUL)
        self.assertNotIn("serial", tables._MEANINGFUL)


class PrepareName(unittest.TestCase):
    """The four passes of :func:`namenorm.prepare_name`, in order.

    The first of them, the Cyrillic-to-Latin transliteration, has its own file:
    ``test_translit.py``.
    """

    def test_the_variants_the_module_docstring_names(self):
        """"Jakov, Jakob, Jacob, Jaakow and Yaakov" fold together, and so do
        "Schwarz, Schwarc and Svarc" and the five Alkalaj spellings."""
        for group in (("Jakov", "Jakob", "Jacob", "Jaakow", "Yaakov"),
                      ("Schwarz", "Schwarc", "\u0160varc"),
                      ("Alkalaj", "Alkalay", "Alcalay", "Alkelai", "Elkelai")):
            keys = {namenorm.prepare_name(n) for n in group}
            with self.subTest(group=group):
                self.assertEqual(len(keys), 1, f"{group} -> {keys}")

    def test_a_synonym_is_a_substring_rewrite(self):
        """The docstring's own example: "avram" also normalizes "avramovic"."""
        self.assertTrue(namenorm.prepare_name("Avramovi\u0107")
                        .startswith(namenorm.prepare_name("Avram")))

    def test_the_ordered_chain_runs_to_its_end(self):
        """"hajnrich -> heinrich -> henrik" is a deliberate two-step chain,
        so the table's order is load-bearing and not incidental."""
        self.assertEqual(namenorm.prepare_name("Hajnrich"),
                         namenorm.prepare_name("Henrik"))

    def test_synonyms_can_be_switched_off(self):
        """``use_synonyms=False`` is what tells a reader whether a link rests
        on orthography or on an editorial judgment somebody made."""
        self.assertNotEqual(namenorm.prepare_name("Jakob", use_synonyms=False),
                            namenorm.prepare_name("Jakov", use_synonyms=False))
        self.assertEqual(namenorm.prepare_name("Jakob"),
                         namenorm.prepare_name("Jakov"))

    def test_diacritics_are_folded_before_the_tables_are_applied(self):
        """Case is preserved here: :func:`prepare_name` lower-cases before it
        gets this far, and this function is also called on its own by callers
        that want the name still readable."""
        self.assertEqual(namenorm.fold_diacritics("\u010ci\u0107ko"), "Cicko")
        self.assertEqual(namenorm.fold_diacritics("M\u00fcller"), "Muller")
        self.assertEqual(namenorm.fold_diacritics("Wei\u00df"), "Weiss")

    def test_order_insensitive_equality(self):
        """The two lists disagree on name order for whole districts at a time."""
        self.assertEqual(namenorm.sorted_parts("kostic radak"),
                         namenorm.sorted_parts("radak kostic"))

    def test_initial_blocking_is_also_order_insensitive(self):
        self.assertEqual(namenorm.sorted_initials("kostic radak"),
                         namenorm.sorted_initials("radak kostic"))


class TheEntriesThatDoNotFire(unittest.TestCase):
    """Five of the 155 reviewed pairs equate nothing, and the table keeps them.

    :data:`namenorm.SYNONYM_PAIRS` is applied once from top to bottom, in the
    alphabetical order of the string being replaced, which is not the order of
    specificity.  An entry whose left-hand side has already been consumed by an
    earlier rewrite -- or whose right-hand side the pass has already gone past
    -- never delivers its own equation.  So the reviewed vocabulary is 151
    equations rather than 155, and the module docstring, the provenance report
    and this test all say so.

    The table is **not** repaired, and this test is not a license to repair it:
    ``namenorm``'s docstring records that the rules are reproduced unchanged
    from the matcher used for the earlier study of these two lists, so that
    results computed here stay comparable with the ones published there.  What
    the test pins is the *disclosure*.  If someone reorders or extends the
    table, the count and the membership below change, and the paper's claim
    about the size of the reviewed vocabulary silently stops being true.

    The check is duplicated from :func:`analysis.match_provenance.inert_synonym_pairs`
    rather than imported from it, because the suite imports ``linkkit`` and
    nothing else -- that is what makes it run on a clean checkout in under a
    second, with no build present.  The duplication is four lines, and the two
    disagreeing is itself worth a failure.
    """

    #: Left-hand side -> (what it folds to, what its target folds to).  Every
    #: value here was read off the code, not reasoned out: the first version of
    #: this test asserted that four of the five were harmless because an
    #: earlier entry made the same equation anyway, and four assertions failed.
    #: They are all real misses.  The table is left alone regardless.
    #: ``elias`` and ``eliash`` are not on this list: the table alone leaves
    #: them short, but the Jasenovac list's own variant readings equate Elias
    #: and Elijas (namenorm.FORMS_THE_LIST_EQUATES), and
    #: that word-level equation reaches the ``ilia`` these two entries were
    #: written to reach.  Three real misses remain.
    EXPECTED = {
        "avramovicj": ("abramovici", "abramovic"),
        "awinon":     ("abinon", "abinum"),
        "heinrih":    ("heinrih", "henrik"),
    }

    def inert(self):
        return {source: (namenorm.prepare_name(source),
                         namenorm.prepare_name(target))
                for source, target in namenorm.SYNONYM_PAIRS
                if namenorm.prepare_name(source) != namenorm.prepare_name(target)}

    def test_exactly_the_three_the_docstring_names_and_no_others(self):
        self.assertEqual(self.inert(), self.EXPECTED)

    def test_the_reviewed_vocabulary_is_152_equations_not_155(self):
        self.assertEqual(len(namenorm.SYNONYM_PAIRS), 155)
        self.assertEqual(len(namenorm.SYNONYM_PAIRS) - len(self.inert()), 152)

    def test_each_of_the_three_really_does_fail_to_equate_its_pair(self):
        """Not a redundancy check: each of these is a name form the reviewers
        wrote down as a variant, which the folding does not treat as one."""
        for name, target in (("Avramovi\u0107j", "Abramovi\u0107"),
                             ("Awinon", "Abinum"), ("Heinrih", "Heinrich")):
            with self.subTest(name=name):
                self.assertNotEqual(namenorm.prepare_name(name),
                                    namenorm.prepare_name(target))

    def test_what_the_two_that_look_redundant_actually_do(self):
        """``Elias`` and ``Eliash`` reach each other but not ``Ilija``.

        The earlier ``elia -> ilija`` does fire on them, and that is the whole
        problem: it leaves ``ilijas``, which the orthographic pass folds to
        ``ilias`` while ``Ilija`` itself folds to ``ilia``.  A trailing letter
        that survives both passes is why an entry can be consumed and still
        not deliver its equation.
        """
        self.assertEqual(namenorm.prepare_name("Elias"),
                         namenorm.prepare_name("Eliash"))
        # the list-attested Elias = Elijas carries them the
        # rest of the way (see EXPECTED)
        self.assertEqual(namenorm.prepare_name("Elias"),
                         namenorm.prepare_name("Ilija"))

    def test_the_sibling_that_does_get_there(self):
        """``hajnrih`` reaches ``henrik`` and ``heinrih`` does not, although
        the two are the same name; the difference is that ``hajnrih`` has its
        own direct entry and ``heinrih`` depends on one that has already run."""
        self.assertEqual(namenorm.prepare_name("Hajnrih"),
                         namenorm.prepare_name("Henrik"))
        self.assertNotEqual(namenorm.prepare_name("Heinrih"),
                            namenorm.prepare_name("Henrik"))


class WhatTheOrthographicPassActuallyMerges(unittest.TestCase):
    """The rules in :data:`namenorm.LETTER_SIMPLIFICATIONS` that are not digraphs.

    The module docstring described this table as collapsing digraphs.  Three of
    its rules are stronger than that, and the description had never been run
    against them.  These cases *are* the description: if a rule is retuned, the
    prose has to be retuned in the same edit or one of these fails.
    """

    def assertSameKey(self, a, b):
        self.assertEqual(namenorm.prepare_name(a), namenorm.prepare_name(b),
                         f"{a!r} and {b!r} should fold to one key")

    def test_dj_stands_in_for_the_crossed_d(self):
        """The rule these sources need most, because the diacritic is usually lost."""
        self.assertSameKey("Djuro", "\u0110uro")
        self.assertSameKey("Djordje", "\u0110or\u0111e")

    def test_the_dj_rule_also_merges_names_that_merely_contain_dj(self):
        """The cost of the rule above, stated so that it is not a surprise.

        The rule cannot tell a transliterated ``đ`` from a genuine *d* followed
        by *j*, so a name that only happens to contain the pair folds too.
        """
        self.assertSameKey("Odjan", "Odan")

    def test_z_and_s_are_one_letter_after_folding(self):
        """A single-letter merge, and the widest-reaching rule in the table.

        Zoric and Soric are different surnames and this gives them one key.
        The rule is kept because *s* is read /z/ between vowels in German and
        the sources spell the same German and Jewish surnames both ways.
        """
        self.assertSameKey("Zoric", "Soric")
        self.assertSameKey("Zuzana", "Susana")

    def test_j_and_i_are_one_letter_after_folding(self):
        """The other single-letter merge; ``y`` is routed through ``j`` into it."""
        self.assertSameKey("Jakov", "Iakov")
        self.assertSameKey("Yakov", "Iakov")

    def test_the_ijekavian_and_ekavian_reflexes_collapse(self):
        """A dialect merge, not a spelling one.

        Intended for a population drawn from both sides of the isogloss, but a
        stronger claim than transliteration, and named as such.
        """
        self.assertSameKey("Bijelic", "Belic")
        self.assertSameKey("Cvijetin", "Cvetin")


class TheEditionsOwnApparatus(unittest.TestCase):
    """Marks Mileti\u0107 set round a name, and marks the scan set against one.

    Blocking is on the surname, so a bracket left on the front of one costs
    the whole record: "[Bakovac]" and "Bakovac" are two different people to
    every comparison the pipeline makes.  24 records change when these come
    off, across eight documents and all three volumes.

    The three tests that matter most here are the ones that assert *nothing*
    happens -- the redaction, the bracketed place, and the ditto.  Each of
    those marks is doing a job, and each was broken by an earlier draft.
    """

    def test_square_brackets_round_a_supplied_reading_come_off(self):
        """Volume III's Br. 113, which brackets what it could not confirm.

        The same page prints "[ne\u010ditko]" a few lines from a bracketed surname, so
        the bracket is the edition's apparatus and not the compositor's.
        """
        for raw, surname, given in (("[Bakovac] Zvonimir", "Bakovac", "Zvonimir"),
                                    ("[Grebac] Ilija", "Grebac", "Ilija"),
                                    ("[Eckhaus Robert", "Eckhaus", "Robert"),
                                    ("[Ko\u010dmar Vinko]", "Ko\u010dmar", "Vinko")):
            with self.subTest(raw=raw):
                out = tables.split_name(raw)
                self.assertEqual(out["surname"], surname)
                self.assertEqual(out["given_name"], given)
                self.assertIn("name_apparatus_stripped", out["flags"])

    def test_an_unclosed_bracket_comes_off_too(self):
        """Br. 35's shape, here "(Fischl Oskar": the column width closed the pair, not the
        editor, so `_PAREN` cannot see it -- there is no matching half."""
        out = tables.split_name("(Fischl Oskar")
        self.assertEqual(out["surname"], "Fischl")
        self.assertEqual(out["given_name"], "Oskar")

    def test_a_matched_pair_is_still_read_as_the_fathers_name(self):
        """The regression guard for the ordering at the other end: stripping
        runs after `_PAREN`, so a genuine bracketed patronymic is not eaten."""
        out = tables.split_name("Kosi\u0107 (Ivan) Pavle")
        self.assertEqual(out["father_name"], "Ivan")
        self.assertNotIn("name_apparatus_stripped", out["flags"])

    def test_the_editors_query_comes_off(self):
        """Br. 156's shape, here "Dara Luki\u0107?" -- the same doubt, set in a prose list.

        Read here in the order the page sets it, which is given name first:
        putting the surname back in front is
        :func:`linkkit.listparse._fix_name_order`'s job and it happens after
        this, on the whole document.  That it can happen at all is the point
        of the repair, because the rule it uses looks for the ``-i\u0107`` ending
        and "Luki\u0107?" does not end in one.
        """
        out = tables.split_name("Dara Luki\u0107?")
        self.assertEqual(out["surname"], "Dara")
        self.assertEqual(out["given_name"], "Luki\u0107")
        self.assertIn("name_apparatus_stripped", out["flags"])

    def test_a_mark_welded_to_a_name_by_the_scan_comes_off(self):
        """Not apparatus but a scanning artifact, and the same repair: a
        guillemet as on Prilog 12, "Ivkov\u00bb", an exclamation mark where Br. 35
        set the father's initial, "Kalderon J! Rafo" (names constructed)."""
        self.assertEqual(tables.split_name("Ivkov\u00bb Jove Stanija")["surname"],
                         "Ivkov")
        self.assertEqual(tables.split_name("Kalderon J! Rafo")["father_initial"], "J")

    def test_a_redaction_by_the_source_is_left_alone(self):
        """Volume I's Br. 48 withheld these surnames itself.

        "G . . .baum Dragutin" is a surname with the middle taken out by whoever
        compiled the list, and the scan breaks the ellipsis across tokens at
        no fixed place, so the dots are leading as often as trailing.  Taking
        them off would print a complete name that appears on no page.
        """
        for raw, surname in (("Ast... Leo", "Ast..."),
                             ("G . . .baum Dragutin", "G"),
                             ("G.. .wald Pavle", "G..")):
            with self.subTest(raw=raw):
                self.assertEqual(tables.split_name(raw)["surname"], surname)

    def test_a_bracketed_place_is_still_refused(self):
        """Why the strip runs last, stated as a case.

        Volume III's Br. 248 sets cells like "113. Mrlje\u0107vi\u0107 Zlata [Tuzla?]", where the
        brackets are round a queried *place* in the trailing position that
        list uses for one.  Until the tokens have been assigned, the bracket
        is evidence: strip it first and "Tuzla" passes
        :func:`tables.is_name_token`, survives the peel, and is exported as
        the woman's given name while her real one is filed as her father's.
        """
        out = tables.split_name("Mrlje\u0107vi\u0107 Zlata [Tuzla?]")
        self.assertEqual(out["surname"], "Mrlje\u0107vi\u0107")
        self.assertEqual(out["given_name"], "Zlata")
        self.assertIn("name_trailing_tokens", out["flags"])

    def test_a_scanned_ditto_is_left_alone(self):
        """A token that strips to nothing with a letter in it is returned
        untouched.

        Br. 188's repeat column comes through as "\u201e", "\u00bb", "\u2022t" and "i*"
        down one page.  The ditto is read before this runs, by rules that
        recognize the mark; turning "\u2022t" into "t" would replace a visible
        artifact with something that reads as a name fragment and is no more
        use to a linkage than the artifact was.
        """
        for tok in ("\u201e", "\u00bb", "\u2022t", "i*", "..."):
            with self.subTest(token=tok):
                self.assertEqual(tables.strip_apparatus(tok), tok)

    def test_ordinary_name_punctuation_survives(self):
        for tok in ("Kova\u010d-Horvat", "D'Angelo", "M.", "Ivan"):
            with self.subTest(token=tok):
                self.assertEqual(tables.strip_apparatus(tok), tok)


class TheSynonymTableHasTwoSourcesListedTwice(unittest.TestCase):
    """Duplicated left-hand sides, and why they are not counted as misses.

    ``hajnrich`` and ``hajnrih`` each appear twice, so the 155 pairs have only
    153 distinct sources.  Applied top to bottom, the second entry of each pair
    can never fire: the first has consumed the string already.  It is still not
    a miss, because the equation it was written to make holds anyway, and
    :func:`analysis.match_provenance.inert_synonym_pairs` reports misses by
    testing the equation rather than by watching the line fire.  This pins that
    distinction -- a future version that reported unfired *lines* instead would
    put these two in the report and change the published count of 150.
    """

    def test_the_table_has_more_entries_than_distinct_sources(self):
        sources = [a for a, _b in namenorm.SYNONYM_PAIRS]
        self.assertEqual(155, len(namenorm.SYNONYM_PAIRS))
        self.assertEqual(153, len(set(sources)))
        self.assertEqual({"hajnrich", "hajnrih"},
                         {a for a in sources if sources.count(a) > 1})

    def test_both_entries_of_each_duplicated_source_hold_as_equations(self):
        for source, target in namenorm.SYNONYM_PAIRS:
            if source in ("hajnrich", "hajnrih"):
                with self.subTest(pair=(source, target)):
                    self.assertEqual(namenorm.prepare_name(source),
                                     namenorm.prepare_name(target))


if __name__ == "__main__":
    unittest.main()
