# -*- coding: utf-8 -*-
"""Stage 3a of the znaci pipeline: cutting a roster's pages into people.

:mod:`acquire.znaci.entries` decides one thing -- where one person's text stops
and the next one's begins -- and it decides it from three signals that are all
weaker than they look.  This module pins each of them, and the ways they are
known to fail.

THE CAPITALS.  A surname is set in capitals and a continuation is not, which
would be decisive if the scanner could be relied on to read a capital as a
capital.  It cannot.  ABBYY FineReader reads ``I`` as ``l``, ``Ž`` as ``2`` and
``B`` as ``3``, and -- the expensive one -- sets an accented capital in lower
case inside an otherwise capitalized surname: ``KERžAN``, ``PODPEčAREN``.  The
cost of missing one is not a missing entry but a *merged* one, because the line
that failed to open an entry is swept into the previous person's biography and
two people are filed as one.  That failure is silent, which is why the fixes
are pinned here by the surnames that exposed them.

The same fixes cut the other way.  They turn digits into letters, so a footnote
number folds to something that reads as a surname unless the test first insists
that the token was a word to begin with; without that, ``2.365 predstavlja
samo`` is a person.

THE MARGIN.  An entry starts at the left margin and a continuation is indented.
But several of these volumes were scanned off a bound copy page by page, so the
text block wanders a few columns from one page to the next, and ``pdftotext
-layout`` reproduces the wander faithfully.  Measured against a fixed column 0,
a page whose margin has drifted right reads as one long continuation of the last
entry on the page before.  The margin therefore has to be measured on the page,
and the measurement has to ignore the right-aligned folio, which is a line of
text starting at column sixty.

THE CAPITALS AGAIN, IN A BOOK THAT HAS NONE.  The Slovene brigade volumes set
``Adamič Rok`` where the Bosnian ones set ``ADAMOVIĆ RADE``, and no threshold
on the share of capitals can express that difference: a title-case surname is
one capital in six letters, and so is an ordinary word.  What separates them is
that the capital comes first, which makes it a different test and a much weaker
one -- weak enough that the OCR repairs, which are worth their cost everywhere
else, have to be withheld from a word standing on its own.

WHAT INTERRUPTS A ROSTER.  Furniture, plates, prose and the foot of the page
are four different problems and are given four different mechanisms, which is
worth stating because they are easy to collapse into one.  A folio is a *line*:
drop it and leave the entry open across it, since a page break falls in the
middle of a biography as often as not.  A plate is a *page*: skip it whole, and
likewise leave the entry open across it.  A footnote is a *block* whose first
line is recognizable and whose remaining ten lines are indistinguishable from
continuations: close the open entry and stay closed until something opens a new
one.  Using furniture for the third case files the footnote under the last
person on the page above it.

The fourth is the third when even that is not enough.  A committee's
acknowledgment names people, and in a book whose surnames are title case every
line of it opens an entry, so nothing downstream of "stay closed until
something opens a new one" ever stays closed.  What rules it out is where it
sits: below the last fighter on the page.  The rest of that page is not roster.

Nothing here touches a build; every case is built from a string.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.  Lone surnames kept
as OCR or lexical examples (``KERžAN``, ``2idić``, ``Ц АРЕВИЋ``) name nobody.
"""

from __future__ import annotations

import re
import unittest

from acquire.znaci import entries as E
from acquire.znaci import layouts as L


#: The layout most of these cases are run against: a plain hanging-indent list
#: with no book-specific vocabulary at all, so that what a case demonstrates is
#: the mechanism and not one volume's furniture.
PLAIN = E.Layout()


class TheScannersCapitalsAreRepairedBeforeTheyAreTested(unittest.TestCase):
    """:func:`is_caps_token`, and the four substitutions it forgives."""

    def test_a_surname_in_capitals_is_a_surname(self):
        self.assertTrue(E.is_caps_token("KOVAČEVIĆ"))

    def test_an_ordinary_word_is_not(self):
        self.assertFalse(E.is_caps_token("rođen"))

    def test_a_title_case_word_is_not(self):
        """Title case is how continuations open, and how 788's entries open.

        That second fact is why this test exists rather than being obvious: a
        roster whose surnames are set ``Adamič Rok`` cannot be read by this
        module at all, and the test records that it is turned away rather than
        half-read.
        """
        self.assertFalse(E.is_caps_token("Poginuo"))

    def test_the_substitutions_are_the_ones_the_corpus_forced(self):
        """Each was found by a surname this test names, in the book it names."""
        for token, book in (("ANlC", "63_23, l for I"),
                            ("KERžAN", "769, lower-case Ž"),
                            ("JURIšEVIC", "769, lower-case Š"),
                            ("PODPEčAREN", "816, lower-case Č"),
                            ("2NIDARIČ", "816, 2 for Ž"),
                            ("KRI2MANČIČ", "769, 2 for Ž mid-word")):
            with self.subTest(token=token, book=book):
                self.assertTrue(E.is_caps_token(token))

    def test_a_number_is_not_a_surname_however_it_folds(self):
        """The footnote that opens page 394 of 63_23.

        ``2.365`` folds to ``Ž.B65``, which is two letters and both of them
        capitals.  The guard is that the token has to have been a word before
        the repairs, and this is the case that would have caught its absence:
        without it the editor's note on how the list was compiled is filed as
        a person, biography and all.
        """
        self.assertFalse(E.is_caps_token("2.365"))
        self.assertFalse(E.is_caps_token("3."))

    def test_a_single_letter_is_never_a_surname(self):
        """Initials and ordinals open a great many lines in these volumes."""
        for token in ("M.", "I", "S."):
            with self.subTest(token=token):
                self.assertFalse(E.is_caps_token(token))

    def test_a_relaxed_threshold_forgives_what_the_fixes_missed(self):
        """Two of these scans need it; the rest are held to all-capitals.

        Lowering the threshold is not free and the test says what it costs: at
        0.7 a four-letter title-case word passes, so it is a per-book decision
        and not a default.
        """
        self.assertFalse(E.is_caps_token("MARTlNOVlCx"))
        self.assertTrue(E.is_caps_token("MARTlNOVlCx", threshold=0.7))


class TheOneLineEveryBookInThisFamilyPrints(unittest.TestCase):
    """:data:`FOLIO_LINE`, shared by every registered layout."""

    def test_a_bare_folio_matches(self):
        for line in ("  244  ", "291", "  12"):
            with self.subTest(line=line):
                self.assertTrue(E.FOLIO_LINE.match(line))

    def test_a_signature_mark_and_its_folio_match(self):
        """One line as ``pdftotext -layout`` renders it, mark and folio sixty
        columns apart, in the three symbols these printers used."""
        for line in ("16*        243", "17»        259", '18"        275',
                     "19*                                          291"):
            with self.subTest(line=line):
                self.assertTrue(E.FOLIO_LINE.match(line))

    def test_a_person_is_not_a_folio(self):
        """The line has to be entirely furniture, which is what keeps a date
        at the head of a line -- or a book that numbers its entries -- safe."""
        for line in ("KOVAČEVIĆ MILE, rođen 1922",
                     "244. KOVAČEVIĆ MILE",
                     "1943. u bici na Sutjesci"):
            with self.subTest(line=line):
                self.assertFalse(E.FOLIO_LINE.match(line))

    def test_the_marks_no_list_of_marks_was_going_to_contain(self):
        """Why :data:`LETTERLESS_LINE` exists beside the enumerated one.

        Enumerating the punctuation a printer uses is a reasonable thing to do
        about a printer.  It is the wrong shape for a *scanner*, which will
        produce something nobody listed -- here an apostrophe for a signature
        mark, and a folio that came off the page as ``65(;``.
        """
        for line in ("54'                            851", "  65(;  "):
            with self.subTest(line=line):
                self.assertIsNone(E.FOLIO_LINE.match(line))
                self.assertIsNotNone(E.LETTERLESS_LINE.match(line))
        # And the ordinary case both agree on.
        self.assertIsNotNone(E.FOLIO_LINE.match("878"))
        self.assertIsNotNone(E.LETTERLESS_LINE.match("878"))

    def test_a_letterless_line_is_still_never_a_person(self):
        for line in ("Ažman Tone * 1925 Log", "Jug", "1943. u bici"):
            with self.subTest(line=line):
                self.assertFalse(E.LETTERLESS_LINE.match(line))


class ASurnameTheScannerSpacedOutIsRejoined(unittest.TestCase):
    """:func:`collapse_spaced_capitals`."""

    def test_the_letters_are_closed_up_and_the_rest_is_left_alone(self):
        self.assertEqual(E.collapse_spaced_capitals("T A L I Ć  ENVER, rođen"),
                         "TALIĆ ENVER, rođen")

    def test_a_genuine_initial_is_not_swallowed(self):
        """``M. PETROVIĆ`` is a father's initial, not a spaced-out surname."""
        self.assertEqual(E.collapse_spaced_capitals("M. PETROVIĆ MILAN"),
                         "M. PETROVIĆ MILAN")

    def test_only_a_leading_run_is_collapsed(self):
        """A run of single letters mid-line is as likely to be an abbreviation."""
        line = "KOVAČ MILE, u N O V od 1942"
        self.assertEqual(E.collapse_spaced_capitals(line), line)

    def test_in_a_numbered_book_the_run_starts_after_the_number(self):
        """A numbered entry as roster 242_36 sets it, which anchoring at column
        0 cannot see.

        The book prints entries like "53. Г О Ј К О В И Ћ Р. ДРАГАН"
        (constructed).  Without the number set aside the surname stays one
        letter long, fails the capitals test, and Gojković is filed inside the
        Gligorić above him.
        """
        number = re.compile(r"^\d{1,4}[a-zA-Z]?\.\s+")
        self.assertEqual(
            E.collapse_spaced_capitals("53. Г О Ј К О В И Ћ Р. ДРАГАН",
                                       number),
            "53. ГОЈКОВИЋ Р. ДРАГАН")

    def test_a_line_carrying_no_number_in_such_a_book_is_left_alone(self):
        """It is a continuation, and a continuation has no surname to rejoin."""
        number = re.compile(r"^\d{1,4}[a-zA-Z]?\.\s+")
        line = "у Б а њ и, стрељан 1943"
        self.assertEqual(E.collapse_spaced_capitals(line, number), line)

    def test_ink_to_the_left_of_the_number_does_not_hide_it(self):
        """An entry as roster 242_36 sets it: "' 653. ЛАЗОВИЋ ..." (constructed).

        The apostrophe is a speck the printer never put there.  Only the
        decision skips it; the text kept is still the text the page carries.
        """
        number = re.compile(r"^\d{1,4}[a-zA-Z]?\.\s+")
        self.assertEqual(E._past_the_number("' 653. ЛАЗОВИЋ НЕНАД", number),
                         "ЛАЗОВИЋ НЕНАД")
        self.assertIsNone(E._past_the_number("рањен у нози", number))


class ABookThatLetterspacesForEmphasis(unittest.TestCase):
    """:func:`collapse_letterspacing` and :attr:`Layout.spaced_capitals`.

    Roster 242_36 sets an emphasized word by spacing its letters -- "Ж И В О Ј
    И Н", "И Н Ж Е Њ Е Р", "Н О П" -- anywhere on the line, not only at its
    head.  Closing those up is reading the page rather than repairing it, and
    it is a per-book claim because the alternative reading, away from the head
    of a line, is any word at all.
    """

    def test_an_emphasized_word_is_closed_up_wherever_it_falls(self):
        """And the one-letter word beside it is trimmed off, not joined to it.

        The run of single characters the scanner leaves does not stop at the
        letterspaced word: a Serbian preposition is one letter too, so ``у Ж И
        В О Ј И Н у`` comes off the page as ten single characters in a row.
        Rejecting the whole run for touching a lower-case letter would leave
        the name spelled out one letter at a time.
        """
        self.assertEqual(E.collapse_letterspacing("рођен у Ж И В О Ј И Н у"),
                         "рођен у ЖИВОЈИН у")

    def test_a_lower_case_run_is_left_as_printed(self):
        """Because in Serbian a good many real words are one letter long.

        "терали у Брајиће и у село Ба" carries the prepositions ``и`` and ``у``
        side by side, and a rule that did not ask about case would fuse them
        into ``иу`` and lose the sentence.
        """
        line = "терали у Брајиће и у село Ба"
        self.assertEqual(E.collapse_letterspacing(line), line)

    def test_no_word_space_is_invented_before_punctuation(self):
        """The book prints "saradnik N O P ;".

        The gap in front of the semicolon is the letterspacing, not a word
        space, so closing the word up has to close that gap too or the
        semicolon is left adrift.
        """
        self.assertEqual(E.collapse_letterspacing("сарадник Н О П ;"),
                         "сарадник НОП;")

    def test_a_fathers_initial_is_not_pulled_into_the_surname(self):
        """"Г О Ј К О В И Ћ Р. ДРАГАН", where the initial is a single capital
        in the same rhythm as the letterspacing.  What tells them apart is the
        point that follows it with no space in between."""
        self.assertEqual(
            E.collapse_letterspacing("Г О Ј К О В И Ћ Р. ДРАГАН"),
            "ГОЈКОВИЋ Р. ДРАГАН")

    def test_the_space_before_an_opening_bracket_is_a_word_space(self):
        """Which is why it is the closing marks that suppress it, not
        punctuation as a class.

        The two halves of a bracketed pair behave oppositely: ")" is set tight
        against the word in front of it, so the gap there is letterspacing,
        while "(" is set tight against the word behind it and the gap in front
        of it is a real space.  The Serbian registers print the father's name
        in parentheses, and swallowing that space gives a first token of
        "ГАРИЋ(Миломира)", which is neither all capitals nor a surname -- so
        the line stops opening an entry and Velimir Garić is read as the tail
        of the man above him.
        """
        self.assertEqual(
            E.collapse_letterspacing("Г А Р И Ћ (Миломира) ВЕЛИМИР"),
            "ГАРИЋ (Миломира) ВЕЛИМИР")

    def test_the_space_before_a_closing_bracket_is_not(self):
        self.assertEqual(E.collapse_letterspacing("чета Н О П )"), "чета НОП)")

    def test_it_is_off_unless_the_layout_asks_for_it(self):
        self.assertFalse(E.Layout().spaced_capitals)
        self.assertTrue(L.LAYOUTS["242_36"].spaced_capitals)


class ANameWithItsSpacesLost(unittest.TestCase):
    """:func:`separate_fused_names` and :attr:`Layout.fused_names`.

    The mirror image of the class above.  A printer who letterspaces his
    surnames makes the recognizer guess how much white is a space, and it
    guesses wrong in both directions on the same page.
    """

    def test_a_surname_run_into_the_father_and_the_given_name_is_parted(self):
        self.assertEqual(
            E.separate_fused_names("ĐUKIĆMilošaSTOJAN RIKO, borac 2. čete"),
            "ĐUKIĆ Miloša STOJAN RIKO, borac 2. čete")

    def test_a_surname_run_into_a_given_name_alone_is_parted(self):
        self.assertEqual(E.separate_fused_names("MANDIĆĐureRADOVAN, borac"),
                         "MANDIĆ Đure RADOVAN, borac")

    def test_a_place_name_is_not_a_fused_name(self):
        """It opens with one capital and goes on in lower case, so it is never
        offered to the repair at all -- which is the whole of what keeps this
        off the prose these books are full of."""
        for line in ("na komunikaciji Sarajevo-Višegrad, 17. juna",
                     "rođen 1914, Grkovci, Bos.Grahovo, radnik"):
            self.assertEqual(E.separate_fused_names(line), line)

    def test_nothing_past_the_comma_is_touched(self):
        """The name stops at the comma and so does the repair: past it the same
        case boundary occurs honestly, in AVNOJ-a and SKOJ-a and every unit
        these books name."""
        line = "PERIĆ MILAN, većnik AVNOJ-aOd 1943"
        self.assertEqual(E.separate_fused_names(line), line)

    def test_the_line_keeps_its_own_white_space(self):
        """The segmenter reads a person's place in the book off the
        indentation, so a repair that normalized it would answer one question
        by destroying another."""
        self.assertEqual(E.separate_fused_names("    MARUŠIĆJakovaIVO, borac"),
                         "    MARUŠIĆ Jakova IVO, borac")

    def test_a_fused_name_opens_an_entry_once_it_is_parted(self):
        layout = E.Layout(hanging_indent=True, caps_words=2, fused_names=True)
        fused = "ĐUKIĆMilošaSTOJAN RIKO, borac 2. čete 2. bataljona"
        self.assertFalse(E.opens_an_entry(fused, layout))
        self.assertTrue(E.opens_an_entry(E.separate_fused_names(fused), layout))

    def test_it_is_off_unless_the_layout_asks_for_it(self):
        self.assertFalse(E.Layout().fused_names)
        self.assertTrue(L.LAYOUTS["bs"].fused_names)

    def test_it_reads_case_in_whatever_alphabet_the_book_is_set_in(self):
        """The Cyrillic books need this more than the Latin ones, because in
        them the fusing is not the scan's doing but the letterspacing
        collapse's -- and a repair written as a Latin character class would
        have done nothing at all on them while appearing to work."""
        self.assertEqual(
            E.separate_fused_names("ВУЈАКОВИЋСимеРАДОЈЕ, рођен 1922."),
            "ВУЈАКОВИЋ Симе РАДОЈЕ, рођен 1922.")

    def test_two_capitals_with_no_lower_case_between_them_are_left_alone(self):
        """'ТОДОРОВИЋСАВА' is a surname and a given name with the space lost
        between them, and there is nothing in it to say so: no case boundary
        exists inside a run of capitals.  Those entries are recovered by
        `Layout.caps_words` and `Layout.blank_line_between` instead, and it
        matters that this function does not guess at them."""
        self.assertEqual(E.separate_fused_names("ТОДОРОВИЋСАВА, рођен 1922."),
                         "ТОДОРОВИЋСАВА, рођен 1922.")


class ABlankLineBetweenOnePersonAndTheNext(unittest.TestCase):
    """:attr:`Layout.blank_line_between`.

    The separator of the books that do not indent their continuations, and the
    only one those books have.
    """

    #: Two people, each of whose second line opens with a word that is not a
    #: name but reads as one.  Written as the scan gives it: no indent
    #: anywhere, a blank line between the two people and none inside either.
    PAGE = ("KOVAČ MILAN, rođen 1922. u Jajcu\n"
            "POGINUO 12. marta 1943. kod Jajca\n"
            "\n"
            "LUKIĆ PETAR, rođen 1919. u Prijedoru\n"
            "POGINUO 9. juna 1943. na Sutjesci\n")

    FLUSH = dict(hanging_indent=False, caps_words=1)

    def test_without_it_a_continuation_opens_an_entry(self):
        got = E.segment([self.PAGE], E.Layout(**self.FLUSH))
        self.assertEqual(len(got), 4)

    def test_with_it_only_the_lines_below_white_space_do(self):
        got = E.segment([self.PAGE],
                        E.Layout(blank_line_between=True, **self.FLUSH))
        self.assertEqual([e.text.split(",")[0] for e in got],
                         ["KOVAČ MILAN", "LUKIĆ PETAR"])

    def test_the_first_line_of_a_page_counts_as_following_white_space(self):
        """Otherwise the first person in the book could never be read, and
        neither could the first on any page."""
        got = E.segment([self.PAGE],
                        E.Layout(blank_line_between=True, **self.FLUSH))
        self.assertTrue(got[0].text.startswith("KOVAČ"))

    def test_furniture_between_two_lines_makes_no_break(self):
        """A folio is not the book's own setting.  Were it to count as white
        space, the line under every page number would open an entry."""
        page = ("KOVAČ MILAN, rođen 1922. u Jajcu\n"
                "                                   127\n"
                "POGINUO 12. marta 1943. kod Jajca\n")
        got = E.segment([page], E.Layout(blank_line_between=True,
                                         furniture=(E.FOLIO_LINE,),
                                         **self.FLUSH))
        self.assertEqual(len(got), 1)

    def test_it_is_off_unless_the_layout_asks_for_it(self):
        self.assertFalse(E.Layout().blank_line_between)
        self.assertTrue(L.LAYOUTS["186_2"].blank_line_between)


class WhatOpensAnEntry(unittest.TestCase):
    """:func:`opens_an_entry`, one test per claim about the printed page."""

    def test_a_surname_at_the_margin_opens_one(self):
        self.assertTrue(E.opens_an_entry("KOVAČEVIĆ Mile ANĐELKO, rođen 1922",
                                         PLAIN))

    def test_an_indented_line_does_not(self):
        self.assertFalse(E.opens_an_entry("    zemljoradnik, poginuo 1943",
                                          PLAIN))

    def test_an_indented_surname_does_not_either(self):
        """This is the whole point of the hanging indent.

        A continuation can open with a capitalized word -- an acronym, a place
        in capitals -- and the margin is what tells it from a name.
        """
        self.assertFalse(E.opens_an_entry("    NOVJ od 1942. Poginuo", PLAIN))

    def test_a_single_column_of_wobble_is_still_the_margin(self):
        self.assertTrue(E.opens_an_entry(" KOVAČEVIĆ MILE, rođen 1922", PLAIN))

    def test_a_surname_alone_on_a_line_does_not_open_an_entry(self):
        """It is either a heading or a name whose given name wrapped.

        Nothing here can tell those apart, and guessing "entry" splits one
        person in two, which is worse than the alternative of attaching a
        heading to the person above it -- that at least leaves the count right.
        """
        self.assertFalse(E.opens_an_entry("KOVAČEVIĆ", PLAIN))

    def test_a_heading_named_by_the_layout_does_not(self):
        layout = E.Layout(not_surname=frozenset({"SPISAK"}))
        self.assertFalse(E.opens_an_entry("SPISAK POGINULIH BORACA", layout))
        self.assertTrue(E.opens_an_entry("SPISAKOVIĆ MILE, rođen", layout))

    def test_the_comma_test_catches_a_heading_the_vocabulary_missed(self):
        layout = E.Layout(name_ends_within=70)
        self.assertTrue(E.opens_an_entry("KOVAČEVIĆ MILE, rođen 1922", layout))
        self.assertFalse(E.opens_an_entry("DOPUNA SPISKA IZGINULIH BORACA",
                                          layout))

    def test_a_semicolon_ends_a_name_as_well_as_a_comma(self):
        """Roster 44 punctuates with one and its neighbors with the other,
        and the choice is the house style of the volume rather than anything
        about the person."""
        layout = E.Layout(name_ends_within=40)
        self.assertTrue(E.opens_an_entry(
            "ĐUROVIĆ RANKO iz Slatine; streljan 1943.", layout))

    def test_a_name_the_compositor_broke_is_not_asked_where_it_ends(self):
        """Because the mark that would answer is on the line beneath.

        Roster 44 breaks a name across a column often enough to matter:
        "ZEKIĆ Milutina RADO-" (constructed) is the shape of a victim whose
        given name is completed below him, and asking that line for its comma would delete him.
        """
        layout = E.Layout(name_ends_within=40)
        self.assertTrue(E.opens_an_entry("ZEKIĆ Milutina RADO-", layout))
        self.assertFalse(E.opens_an_entry("ZEKIĆ Milutina RADO", layout))

    def test_a_chapter_title_run_into_its_own_prose_is_rejected(self):
        """The shape that makes roster 44 hard: the volume interleaves
        narrative chapters with its lists and titles them in the same capitals
        it sets surnames in, and the text layer does not give the title a line
        of its own.  Every other test here admits it."""
        layout = E.Layout(name_ends_within=40, caps_words=2)
        self.assertTrue(E.opens_an_entry(
            "RADOVIĆ Veljka SRETEN, zemljoradnik, rođen 1907.", layout))
        self.assertFalse(E.opens_an_entry(
            "HRABROST MAJKE DRAGINE Bila je Maja - Dragina, hrabra, ponosita",
            layout))

    def test_the_printers_justification_does_not_lengthen_the_name(self):
        """A book set in narrow columns stretches a short line hard to fill
        its measure, and the stretched line is the same name it was before.

        Roster 3kp sets lines like "GLIGORIJEVIĆ           Novaka          RADOMIR," and
        puts the comma at column 49, where the name is twenty-eight characters
        long; a bound read off the raw line would reject exactly the entries
        the compositor had least room for.
        """
        layout = E.Layout(name_ends_within=40)
        self.assertTrue(E.opens_an_entry(
            "GLIGORIJEVIĆ           Novaka          RADOMIR, rođen 1926",
            layout))
        self.assertFalse(E.opens_an_entry(
            "GLIGORIJEVIĆ Novaka RADOMIR rođen 1926 u Vitanovcu kod Kraljeva",
            layout))

    def test_where_the_book_does_not_indent_the_margin_decides_nothing(self):
        """Roster 769 sets continuations flush, so capitals carry it alone.

        The threshold stays at 1.0 for exactly that reason, and the pairing is
        the point: relaxing the capitals on a book with no hanging indent
        leaves nothing holding the entries apart.
        """
        layout = E.Layout(hanging_indent=False)
        self.assertTrue(E.opens_an_entry("      ŽAGAR TONE, r. Spuhlja",
                                         layout))


class TheMarginIsMeasuredOnThePageThatDrifted(unittest.TestCase):
    """:func:`page_margin`, and what it must not mistake for a margin."""

    PAGE = ["      KOVAČEVIĆ MILE, rođen 1922",
            "          zemljoradnik, poginuo 1943",
            "      PETROVIĆ JOVO, rođen 1919"]

    def test_the_leftmost_name_line_sets_the_margin(self):
        self.assertEqual(E.page_margin(self.PAGE, PLAIN), 6)

    def test_an_entry_at_that_margin_opens_and_its_continuation_does_not(self):
        margin = E.page_margin(self.PAGE, PLAIN)
        self.assertTrue(E.opens_an_entry(self.PAGE[0], PLAIN, margin))
        self.assertFalse(E.opens_an_entry(self.PAGE[1], PLAIN, margin))

    def test_a_page_with_no_names_falls_back_to_column_zero(self):
        """A page of plates, or one taken up by a single long biography.

        Column 0 is what a book with a steady margin would have given anyway,
        so the fallback costs nothing on the pages that do not need it.
        """
        self.assertEqual(E.page_margin(["    poginuo 1943. u bici"], PLAIN), 0)

    def test_something_far_out_in_the_page_cannot_set_the_margin(self):
        """A centered heading or the second column of a two-column spread.

        Letting it set the margin would move the margin out past every entry
        on the page, and the page would produce nothing at all.
        """
        page = ["                                        DOPUNA SPISKA",
                "    KOVAČEVIĆ MILE, rođen 1922"]
        self.assertEqual(E.page_margin(page, PLAIN), 4)


class OneRosterCutIntoPeople(unittest.TestCase):
    """:func:`segment` end to end, on two pages built to break it."""

    LAYOUT = E.Layout(
        not_surname=frozenset({"SPISAK"}),
        furniture=(re.compile(r"^\s*\d{1,3}\s*$"),),
        stop_lines=(re.compile(r"^\s*\d{1,2}\s+[^\W\d_]"),),
        skip_pages=frozenset({2}),
    )

    PAGES = [
        # Page 1: a heading, two people, a folio between them, and a person
        # whose biography is still open when the page ends.
        "SPISAK POGINULIH\n"
        "KOVAČEVIĆ Mile ANĐELKO, rođen 1922. u Bosanskoj Krupi, zemljo-\n"
        "    radnik, poginuo 4. VII 1943.\n"
        "  12  \n"
        "PETROVIĆ JOVO, rođen 1919, Srbin,\n"
        "    borac. Poginuo 1943. u bici na Sut\u00adjesci.\n"
        "GRUBIŠA ILIJA, rođen 1906, Bjelajci,\n",
        # Page 2: a plate.
        "Nagrobni spomenik nad grobom na pokopalištu v Divoselu\n"
        "pri Gospiću, kjer je pokopanih 28 borcev brigade.\n",
        # Page 3: the rest of that biography, one more person, and the
        # editor's footnote.
        "    zemljoradnik. Poginuo 1943.\n"
        "ŽAGAR TONE, rođen 1920, Spuhlja.\n"
        "1 Od 2.365 evidentnih pripadnika brigade objavljujemo samo\n"
        "  poginule i u ratu umrle. Podaci su sakupljeni iz ratnih lista.\n",
    ]

    def setUp(self):
        self.got = E.segment(self.PAGES, self.LAYOUT)

    def test_the_people_are_the_people(self):
        self.assertEqual([e.text.split(",")[0] for e in self.got],
                         ["KOVAČEVIĆ Mile ANĐELKO",
                          "PETROVIĆ JOVO",
                          "GRUBIŠA ILIJA",
                          "ŽAGAR TONE"])

    def test_an_entry_records_the_page_its_first_line_was_printed_on(self):
        """The first line and not the last: that is where a reader looks.

        GRUBIŠA is the case that distinguishes them -- the name is on page 1
        and half the biography on page 3.
        """
        self.assertEqual([e.page for e in self.got], [1, 1, 1, 3])

    def test_the_indices_run_from_one_without_holes(self):
        self.assertEqual([e.index for e in self.got], [1, 2, 3, 4])

    def test_a_word_broken_across_a_line_end_is_rejoined(self):
        self.assertIn("zemljoradnik, poginuo", self.got[0].text)

    def test_a_soft_hyphen_is_removed_and_not_rendered(self):
        """It is invisible, so a name carrying one compares unequal for a
        reason no reader inspecting the two strings could see."""
        self.assertIn("Sutjesci", self.got[1].text)
        self.assertNotIn(E.SOFT_HYPHEN, self.got[1].text)

    def test_a_folio_does_not_end_up_inside_a_biography(self):
        self.assertNotIn("12", self.got[0].text)

    def test_a_skipped_page_does_not_close_the_entry_open_across_it(self):
        """A plate is bound in the middle of a sentence as readily as between
        two people, and the roster resumes on the far side of it."""
        self.assertIn("Bjelajci, zemljoradnik", self.got[2].text)
        self.assertNotIn("spomenik", self.got[2].text)

    def test_a_stop_line_takes_its_whole_block_with_it(self):
        """Only the footnote's first line is recognizable as a footnote.

        Were it treated as furniture -- dropped, entry left open -- the two
        lines after it would be filed as ŽAGAR TONE's biography.
        """
        self.assertEqual(self.got[-1].text, "ŽAGAR TONE, rođen 1920, Spuhlja.")

    def test_only_the_named_pages_are_read(self):
        """The field that matters most and has no natural check.

        Nearly all of these volumes are narrative monographs carrying their
        list as an appendix, and a range that runs one page too far reads a
        page of prose as forty people, each of whom is a sentence.
        """
        narrowed = E.segment(self.PAGES,
                             E.Layout(pages=(3, 3),
                                      stop_lines=self.LAYOUT.stop_lines))
        self.assertEqual([e.text for e in narrowed],
                         ["ŽAGAR TONE, rođen 1920, Spuhlja."])


class ABookThatNumbersItsOwnEntries(unittest.TestCase):
    """:attr:`Layout.entry_number`, the fourth signal and the strongest.

    Four of these volumes -- 108_21, 242_36, 382, 446 -- print a running number
    at the head of every entry, and all four then set the *first* line of the
    entry indented and its continuations flush, which is the reverse of a
    hanging indent.  Where the compiler numbered the list the margin is
    therefore not merely unhelpful but actively wrong, and the number carries
    the decision instead.
    """

    NUMBER = re.compile(r"^\d{1,4}[a-zA-Z]?\.\s+")
    LAYOUT = E.Layout(entry_number=NUMBER, hanging_indent=False,
                      title_case=True)

    PAGES = ["    1. Akrap J. Stipe, rođen 1920. godine u Sinju, borac I bat.,\n"
             "poginuo u V ofanzivi.\n"
             "    2. Arnaut P. Mate, rođen 1924. godine u Zavojanima, komandir\n"
             "čete III bat., Poginuo kod Knina.\n"]

    def test_the_number_and_not_the_margin_cuts_the_entries(self):
        got = E.segment(self.PAGES, self.LAYOUT)
        self.assertEqual([e.text.split(",")[0] for e in got],
                         ["1. Akrap J. Stipe", "2. Arnaut P. Mate"])

    def test_a_capitalized_continuation_is_still_a_continuation(self):
        """Which is the whole reason the number is worth having.

        ``Poginuo`` passes the title-case test as readily as a surname, so in a
        book with no usable margin nothing else would keep it in its place.
        """
        got = E.segment(self.PAGES, self.LAYOUT)
        self.assertEqual(len(got), 2)
        self.assertIn("Poginuo kod Knina", got[1].text)

    def test_an_unnumbered_line_cannot_open_an_entry(self):
        self.assertFalse(E.opens_an_entry("Akrap J. Stipe, rođen 1920",
                                          self.LAYOUT))
        self.assertTrue(E.opens_an_entry("1. Akrap J. Stipe, rođen 1920",
                                         self.LAYOUT))

    def test_the_number_is_set_aside_and_the_name_behind_it_still_tested(self):
        """Both halves have to hold, and each has cost the corpus entries.

        Without the number, a continuation opening on a capital is a person.
        Without the name test behind it, a biography that wraps onto ``1937.
        Narodni heroj`` is one -- eight of them in roster 382.
        """
        self.assertFalse(E.opens_an_entry("1937. Narodni heroj.",
                                          E.Layout(entry_number=re.compile(
                                              r"^\d{1,3}\.\s+"),
                                              hanging_indent=False,
                                              title_case=True)))


class AHyphenAtTheEndOfALine(unittest.TestCase):
    """What has to stand to its left before it is read as a hyphenation.

    A hyphenation splits a word, so there is a word to the hyphen's left by
    definition.  Where there is not, the mark is punctuation that happened to
    fall at the end of a line: roster 242_36 ends six of its lines "одреда,-",
    the scanner's reading of a semicolon, and joining across that loses the
    sentence's break and runs two clauses together.
    """

    LAYOUT = E.Layout(title_case=True, hanging_indent=False, min_words=1)

    def test_a_word_broken_across_the_break_is_rejoined(self):
        got = E.segment(["Kovač Mile, zemljo-\nradnik iz Banje.\n"], self.LAYOUT)
        self.assertEqual(got[0].text, "Kovač Mile, zemljoradnik iz Banje.")

    def test_a_hyphen_with_no_word_to_its_left_is_not_one(self):
        got = E.segment(["Kovač Mile, iz odreda,-\nranjen u nozi.\n"],
                        self.LAYOUT)
        self.assertEqual(got[0].text, "Kovač Mile, iz odreda,- ranjen u nozi.")


#: The other way these books set a surname: title case, no indent, one printed
#: line per person, and a compiler who sometimes knew only the surname.
TOMSIC = E.Layout(title_case=True, hanging_indent=False,
                  min_words=1, min_chars=3,
                  dangling_tail=frozenset({"pri", "na", "Slovenska"}))


class TheOtherWayASurnameCanBeSet(unittest.TestCase):
    """:func:`is_title_token`, and why it is a test and not a threshold."""

    def test_a_title_case_surname_passes(self):
        for token in ("Adamič", "Žnidaršič", "Wenigerholz"):
            with self.subTest(token=token):
                self.assertTrue(E.is_title_token(token))

    def test_so_does_one_set_in_capitals(self):
        """Nothing is lost by the weaker test where the stronger would do."""
        self.assertTrue(E.is_title_token("KOVAČEVIĆ"))

    def test_a_lower_case_word_does_not(self):
        for token in ("kateri", "borci", "osvoboditvi"):
            with self.subTest(token=token):
                self.assertFalse(E.is_title_token(token))

    def test_the_scanners_lower_case_capital_is_still_repaired(self):
        """``šuta Rudi`` and ``šircelj Tone`` (constructed) are entries of the
        shape roster 788 prints with the initial capital dropped to lower
        case."""
        self.assertTrue(E.is_title_token("šuta"))
        self.assertFalse(E.is_title_token("šuta", fixes=()))

    def test_a_unit_code_or_a_bare_number_does_not(self):
        for token in ("(2.UB.)", "1943", "*"):
            with self.subTest(token=token):
                self.assertFalse(E.is_title_token(token))

    def test_a_surname_whose_first_letter_came_off_as_a_digit_passes(self):
        """The eleven fighters at the end of roster 108_21's alphabet.

        ABBYY sets ``Ž`` as ``2``, so ``Židić``, ``Žunić`` and ``Žuvela`` come
        off the page as ``2idić``, ``2unić`` and ``2uvela``.  Because Ž is the
        last letter of the alphabet they are consecutive in a roll ordered by
        surname, which is how a defect of this shape hides: the loss is half a
        percent of the book and every case of it is in one place.
        """
        for token in ("2idić", "2unić", "2uvela", "2ivković"):
            with self.subTest(token=token):
                self.assertTrue(E.is_title_token(token))
                self.assertFalse(E.is_title_token(token, fixes=()))

    def test_but_the_token_still_has_to_have_been_a_word(self):
        """Which is why the letters are counted rather than the first one read.

        The fixes turn ``2`` into ``Ž`` and ``3`` into ``B``, so a test applied
        after them finds surnames in arithmetic.  The count is taken on the
        token as the page prints it, exactly as :func:`is_caps_token` takes it.
        """
        for token in ("2.365", "1.", "3.", "»2«"):
            with self.subTest(token=token):
                self.assertFalse(E.is_title_token(token))

    def test_it_is_a_weak_test_and_the_layouts_that_use_it_say_so(self):
        """Worth pinning so that nobody later mistakes it for the other one.

        A title-case surname is one capital in six letters, and so is any
        capitalized word that opens a sentence.  No threshold separates them,
        and neither does this test: ``Poginuo``, which opens half the
        continuations in the Bosnian volumes, passes it as readily as
        ``Adamič``.  What the two books that read this way rely on instead is
        their page range, their block rules, and the fact that they print one
        line per person.
        """
        loose = 1 / 7
        self.assertTrue(E.is_caps_token("Adamič", threshold=loose))
        self.assertTrue(E.is_caps_token("Poginuo", threshold=loose))
        self.assertTrue(E.is_title_token("Adamič"))
        self.assertTrue(E.is_title_token("Poginuo"))


class ALoneWordIsAdmittedOnlyAsThePagePrintsIt(unittest.TestCase):
    """:attr:`Layout.min_words`, and the repairs it forces to be withheld."""

    def test_most_books_will_not_read_a_lone_word_as_a_person(self):
        """A surname by itself is a heading, or a name whose given name
        wrapped, and neither can be told from the other."""
        self.assertFalse(E.reads_as_a_name("Medvešek", PLAIN))

    def test_the_membership_rosters_will(self):
        """Compiled from a unit's own records rather than from a register of
        the dead, they hold a fighter the committee could name only by
        surname or only by nom de guerre.  Dropping him would delete exactly
        the records a linkage exists to resolve."""
        for line in ("Medvešek", "Jug", "Lino"):
            with self.subTest(line=line):
                self.assertTrue(E.reads_as_a_name(line, TOMSIC))

    def test_but_only_as_the_page_prints_it(self):
        """The repair that recovers ``šuta Rudi`` promotes ``šnjicah`` -- the
        tail of a place name that ran off the line above -- into a fighter,
        and a lone word has nothing beside it to argue for it."""
        self.assertTrue(E.reads_as_a_name("šuta Rudi * 1912 Pragersko",
                                          TOMSIC))
        self.assertFalse(E.reads_as_a_name("šnjicah", TOMSIC))


class APlaceNameThatRanOffTheLine(unittest.TestCase):
    """:func:`continues_the_line_above` and :attr:`Layout.dangling_tail`.

    The price of reading surnames as weakly as title case forces.  A Slovene
    place is often two or three words, and when one of them reaches the end of
    the printed line the rest goes to the next -- where it is a capitalized
    word at the left margin and reads exactly like the next fighter.  Nothing
    about the fragment gives it away; the preposition left hanging above it
    does.
    """

    def test_a_hanging_preposition_claims_the_line_below_it(self):
        self.assertTrue(E.continues_the_line_above(
            "Mozirju", "Pirnat Stane-Srečko * 1922 Pako t 1944 Soteska pri",
            TOMSIC))

    def test_and_so_does_a_hanging_adjective(self):
        self.assertTrue(E.continues_the_line_above(
            "Benečija", "Klemenc Lojze * 1909 Dolenja vas + 1944 Slovenska",
            TOMSIC))

    def test_a_complete_line_above_claims_nothing(self):
        self.assertFalse(E.continues_the_line_above(
            "Jug", "Jerman Viktor * 1917 Herinja vas 1 1944 Rakitovec",
            TOMSIC))

    def test_a_whole_record_below_is_not_a_fragment(self):
        """Two guards, and both are load-bearing: a real entry that happens to
        follow a hanging preposition carries the birth marker, and is longer
        than a place name."""
        self.assertFalse(E.continues_the_line_above(
            "Novak Ivan * 1920 Ljubljana", "... t 1944 Soteska pri", TOMSIC))
        self.assertFalse(E.continues_the_line_above(
            "Gornji Grad pri Mozirju", "... t 1944 Soteska pri", TOMSIC))

    def test_a_book_that_never_wraps_does_not_pay_for_this(self):
        self.assertFalse(E.continues_the_line_above(
            "Mozirju", "... t 1944 Soteska pri", PLAIN))

    def test_an_abbreviation_keeps_the_stop_that_makes_it_one(self):
        """Half the hanging words these compilers print are abbreviated, and
        the stop is part of the word: strip it and the lookup can never
        match."""
        layout = E.Layout(title_case=True,
                          dangling_tail=frozenset({"Gor.", "pri"}))
        self.assertTrue(E.continues_the_line_above(
            "Gradišče", "Kastelic Vinko, 1910, Gor.", layout))


class AMarginWithSlackInIt(unittest.TestCase):
    """:func:`the_tolerance_is_carrying_it`.

    The tolerance is granted so that a flush line reported one column in is
    still read as flush.  It is granted to every line, so it is granted to the
    turned-over line as well, and there the punctuation above has to decide.
    """

    LAYOUT = E.Layout(title_case=True, hanging_indent=True)

    def test_a_line_the_slack_admits_is_refused_after_a_comma(self):
        self.assertTrue(E.the_tolerance_is_carrying_it(
            " Kotredež — Zagorje", "Barič Terezija-Rezi, 1925,", self.LAYOUT))

    def test_a_line_at_the_margin_proper_is_evidence_in_its_own_right(self):
        """Standing flush outweighs the comma above; a book of paragraph-long
        biographies would otherwise lose entries wholesale."""
        self.assertFalse(E.the_tolerance_is_carrying_it(
            "Bartol Alojz, 1908, Bistrica", "Barič Terezija-Rezi, 1925,",
            self.LAYOUT))

    def test_a_finished_line_above_claims_nothing(self):
        self.assertFalse(E.the_tolerance_is_carrying_it(
            " Kotredež — Zagorje", "Basaj Emil, 1923, Gor. Podboršt",
            self.LAYOUT))

    def test_a_book_that_reads_its_margins_the_other_way_round_is_not_asked(
            self):
        """Where an entry is the *indented* line, the slack is not what
        admitted it and there is nothing for this to correct."""
        self.assertFalse(E.the_tolerance_is_carrying_it(
            " Kotredež — Zagorje", "Barič Terezija-Rezi, 1925,",
            E.Layout(title_case=True, hanging_indent=False,
                     first_line_indent=2)))


class ABookThatPrintsItsRosterTwice(unittest.TestCase):
    """Labeled :attr:`Layout.sections`, and the block that ends a page.

    Roster 788 prints its membership once for each of two periods of the war,
    and a great many names appear in both.  That is one person recorded twice
    by the same compiler, not two people, and the only thing that says so is
    which list the entry came from -- so the label rides on the entry.
    """

    LAYOUT = E.Layout(
        sections=(("first", 1, 2), ("second", 3, 3)),
        not_surname=frozenset({"SEZNAM"}),
        furniture=(E.LETTERLESS_LINE,),
        page_stop_lines=(re.compile(r"Seznam je delo komisije"),),
        title_case=True, hanging_indent=False, min_words=1, min_chars=3,
        dangling_tail=frozenset({"pri"}),
    )

    PAGES = [
        "SEZNAM BORCEV TOMŠIČEVE BRIGADE\n"
        "Ažman Tone * 1925 Log t 1944 Resnik\n"
        "Medvešek\n"
        "Pirnat Stane * 1922 Pako t 1944 Soteska pri\n"
        "Mozirju\n"
        "   576\n",
        "Žgajnar Matija * 1914 Bločice\n"
        "   *   Seznam je delo komisije za evidenco odbora, v kateri sta\n"
        "Albin Kovšca-Igor in Vera Kramar, ki je zbrane podatke obdelal.\n"
        "   577\n",
        "Ažman Tone * 1925 Log t 1944 Resnik\n"
        "   65(;\n",
    ]

    def setUp(self):
        self.got = E.segment(self.PAGES, self.LAYOUT)

    def test_every_entry_knows_which_list_it_was_printed_in(self):
        self.assertEqual([e.section for e in self.got],
                         ["first", "first", "first", "first", "second"])

    def test_the_same_name_in_both_lists_is_kept_twice(self):
        """Deduplicating here would destroy the evidence that the compiler
        asserted this person twice, which is the thing worth knowing."""
        azman = [e for e in self.got if e.text.startswith("Ažman")]
        self.assertEqual([e.section for e in azman], ["first", "second"])

    def test_a_lone_surname_survives(self):
        self.assertIn("Medvešek", [e.text for e in self.got])

    def test_a_wrapped_place_name_did_not_become_a_fighter(self):
        self.assertIn("Pirnat Stane * 1922 Pako t 1944 Soteska pri Mozirju",
                      [e.text for e in self.got])
        self.assertNotIn("Mozirju", [e.text for e in self.got])

    def test_the_committee_is_not_enrolled_among_the_fighters(self):
        """Every line of the acknowledgment opens with a capitalized word at
        the left margin, so ``stop_lines`` -- which only stays closed until
        something opens an entry -- would let all but the first of them
        through.  What rules the block out is that it sits below the last
        fighter on the page.
        """
        self.assertEqual(self.got[-2].text, "Žgajnar Matija * 1914 Bločice")
        for e in self.got:
            self.assertNotIn("Kovšca", e.text)

    def test_a_layout_states_its_pages_one_way_or_the_other(self):
        """Two answers to the same question is one more than a later reader
        can act on."""
        with self.assertRaises(ValueError):
            E.Layout(pages=(1, 2), sections=(("first", 1, 2),))

    def test_an_unlabeled_range_is_a_span_like_any_other(self):
        self.assertEqual(E.Layout(pages=(3, 7)).spans(20), ((None, 3, 7),))
        self.assertEqual(E.Layout().spans(20), ((None, 1, 20),))


class ABookThatIndentsItsParagraphsInstead(unittest.TestCase):
    """:attr:`Layout.first_line_indent`, the hanging indent read backward.

    Roster 112 prints a life as a paragraph of prose and indents its opening
    line, which is the ordinary indented paragraph and the opposite of the
    roll-call every other roster registered here uses.  The same measurement
    answers the same question with the comparison turned round.
    """

    LAYOUT = E.Layout(hanging_indent=False, first_line_indent=3)

    def test_the_indented_line_opens_the_entry(self):
        self.assertTrue(E.opens_an_entry("     GARIĆ (Milomira) VELIMIR,"
                                         " rođen 1920.", self.LAYOUT))

    def test_and_the_flush_line_beneath_it_does_not(self):
        """Which is the half the capitals cannot do.

        A life written in sentences cites organizations by initialism, so a
        continuation beginning "KPJ, borac Užičkog partizanskog odreda" is a
        capitalized word followed by lower-case prose -- precisely the shape
        of a surname followed by an occupation.  Nothing in the words tells
        them apart.
        """
        self.assertFalse(E.opens_an_entry(
            "KPJ, borac Užičkog partizanskog odreda", self.LAYOUT))

    def test_a_line_half_a_measure_in_is_furniture_and_not_a_name(self):
        """The indent is bounded above as well as below.  These volumes set
        the running head flush right, so where the scanner leaves it looking
        like a name it arrives past :data:`E.MARGIN_SEARCH_LIMIT`; a paragraph
        indent is a few ems, and a line that far in was ranged right."""
        self.assertFalse(E.opens_an_entry(
            " " * E.MARGIN_SEARCH_LIMIT + "ISTINA JE U IMENIMA, 1990.",
            self.LAYOUT))

    def test_a_book_indents_one_way_or_the_other_and_says_which(self):
        with self.assertRaises(ValueError):
            E.Layout(first_line_indent=3, hanging_indent=True)


class ACompilerWhoRecordsADeathHeCannotName(unittest.TestCase):
    """:attr:`Layout.anonymous`.

    ``Н. Н.`` -- *nomen nescio* -- is three hundred and nine of the eighteen
    hundred and sixty records the reference extraction read out of roster 112, one in
    six.  Every name test there is rejects them, so a segmenter that does not
    know the mark does not merely lose them: it files each one inside the last
    named victim above it, deleting a death and corrupting a person.
    """

    LAYOUT = E.Layout(hanging_indent=False,
                      anonymous=re.compile(r"Н\.\s?Н[.,\s]"))

    def test_the_mark_opens_an_entry_with_no_name_in_it(self):
        self.assertTrue(E.opens_an_entry("Н. Н. борац, стрељан 1943.",
                                         self.LAYOUT))

    def test_the_space_between_the_letters_is_optional(self):
        """The scan sets it both ways on facing pages."""
        self.assertTrue(E.opens_an_entry("Н.Н. борац из околине Крагујевца",
                                         self.LAYOUT))

    def test_a_real_surname_beginning_with_that_letter_is_not_caught(self):
        """Which is why the pattern insists on a following separator."""
        self.assertTrue(E.opens_an_entry("НЕНАДИЋ РАДОМИР, рођен 1913.",
                                         self.LAYOUT))

    def test_a_book_without_the_mark_pays_nothing_for_the_field(self):
        self.assertIsNone(E.Layout().anonymous)
        self.assertFalse(E.opens_an_entry("Н. Н. борац", E.Layout()))


class ABookWhereOnlyTheNameItselfIsLeftToRead(unittest.TestCase):
    """:attr:`Layout.caps_words`, the test of last resort.

    Roster 44 sets its victims' paragraphs around inset photographs, so an
    entry can begin at column 6 on one line of a page and column 21 on the
    next, with the narrative that surrounds it indented exactly as much.
    There is no margin to read.  What is left is that the book prints the name
    in a fixed shape the narrative never takes.
    """

    LAYOUT = E.Layout(hanging_indent=False, caps_words=2)

    def test_two_capitalized_words_open_an_entry(self):
        self.assertTrue(E.opens_an_entry(
            "RADOVIĆ Veljka SRETEN, zemljoradnik, rođen 1907.", self.LAYOUT))

    def test_one_does_not(self):
        self.assertFalse(E.opens_an_entry(
            "KPJ; borac Ljubićkog bataljona; uhvatili ga četnici", self.LAYOUT))

    def test_the_capitals_of_the_biography_are_not_counted(self):
        """Because they are behind the mark that ends the name, and a life
        that names the KPJ, the NOP and the SKOJ reaches any number of
        capitalized words one likes."""
        self.assertFalse(E.opens_an_entry(
            "KPJ, član NOP-a i SKOJ-a, borac", self.LAYOUT))

    def test_one_word_is_the_default_and_leaves_the_rest_alone(self):
        self.assertEqual(E.Layout().caps_words, 1)
        self.assertTrue(E.opens_an_entry("KOVAČEVIĆ Mile, rođen 1922.",
                                         E.Layout(hanging_indent=False)))


class ANameGivenALineOfItsOwn(unittest.TestCase):
    """:func:`is_caps_line` and :attr:`Layout.caps_line`.

    The books that set the name in capitals on its own line and run the
    biography beneath it want the whole line tested rather than its first
    word, and the test is stronger in both directions.
    """

    def test_a_whole_line_of_capitals_is_a_name(self):
        self.assertTrue(E.is_caps_line("KOVAČEVIĆ MILE"))

    def test_a_biography_that_opens_with_an_initialism_is_not(self):
        """The first-word test admits every one of these; asking about the
        rest of the line disposes of them without knowing what KPJ stands
        for."""
        self.assertTrue(E.is_caps_token("KPJ"))
        self.assertFalse(E.is_caps_line("KPJ od 1941. Poginuo kod Knina"))

    def test_a_surname_the_scanner_split_still_passes(self):
        """Which the first-word test cannot do: pooling the letters of the
        line makes the split irrelevant."""
        self.assertFalse(E.is_caps_token("Ž"))
        self.assertTrue(E.is_caps_line("Ž IVKOVIC STEVAN"))

    def test_a_line_too_short_to_be_a_name_is_not_one(self):
        self.assertFalse(E.is_caps_line("KP"))

    def test_a_lowered_threshold_admits_the_honorific_beside_the_name(self):
        """Applied to a line, the threshold tolerates a lower-case word
        standing *beside* the name, and a rule that insisted on capitals
        throughout would drop the doctors and the archpriests as a class."""
        self.assertFalse(E.is_caps_line("STANOJEVIĆ dr MILAN"))
        self.assertTrue(E.is_caps_line("STANOJEVIĆ dr MILAN", threshold=0.8))

    def test_a_book_sets_its_surnames_one_way_or_the_other(self):
        with self.assertRaises(ValueError):
            E.Layout(caps_line=True, title_case=True)


class AHeadingTypesetExactlyLikeAName(unittest.TestCase):
    """:attr:`Layout.needs_body`.

    In the books that give the name its own line, a unit heading -- ``ŠTAB
    BATALJONA``, ``2. ČETA`` -- is typeset exactly like a name and stands in
    exactly the same place, so nothing about the line tells them apart.  What
    tells them apart is what is printed beneath: every fighter carries at
    least a role and a year, and a heading is followed by white space.
    """

    PAGE = ("KOVAČEVIĆ MILE\n"
            "  borac, poginuo 1943.\n"
            "\n"
            "ŠTAB BATALJONA\n"
            "\n"
            "NOVAKOVIĆ PETAR\n"
            "  kurir, poginuo 1944.\n")

    def test_a_name_with_nothing_under_it_was_a_heading(self):
        layout = E.Layout(caps_line=True, hanging_indent=True, needs_body=True)
        got = [e.text for e in E.segment([self.PAGE], layout)]
        self.assertEqual(got, ["KOVAČEVIĆ MILE borac, poginuo 1943.",
                               "NOVAKOVIĆ PETAR kurir, poginuo 1944."])

    def test_and_without_the_claim_the_heading_is_a_person(self):
        layout = E.Layout(caps_line=True, hanging_indent=True)
        got = [e.text for e in E.segment([self.PAGE], layout)]
        self.assertIn("ŠTAB BATALJONA", got)

    def test_it_is_off_by_default_because_most_books_are_one_line_each(self):
        self.assertFalse(E.Layout().needs_body)


class ABookSetInColumns(unittest.TestCase):
    """A text layer is a picture of the page and not a reading of it, so the
    two columns arrive shuffled into each other a line at a time."""

    PAGE = ("ARIĆ Ostoje RADE, rođen 1920,     BAKIĆ Pavla STEVO, rođen 1922,\n"
            "Kamenica, Drvar, radnik           Prkosi, Petrovac, radnik\n"
            "\n"
            "ANDRIJIĆ S. DOBRIVOJE, rođen      BARIĆ Mileta JOVAN, rođen 1919,\n"
            "1919, Pružatovac, zemljoradnik    Vodenica, Petrovac, radnik\n")

    def test_the_gutter_is_the_channel_no_line_prints_in(self):
        """Reported as the column the second measure starts at, which is the
        far side of the channel: a column cut off at the near side would come
        away wearing the gutter as an indent."""
        lines = [l for l in self.PAGE.split("\n") if l.strip()]
        self.assertEqual(E.column_cuts(lines, 2), [34])

    def test_a_page_with_one_column_has_no_gutter_to_find(self):
        self.assertEqual(E.column_cuts(["ARIĆ Ostoje RADE, rođen 1920,"], 2),
                         [])

    def test_the_left_margin_is_not_a_gutter(self):
        """There is no column to its left for it to divide from anything, and
        cutting there would put the whole page in the second column."""
        self.assertEqual(E.column_cuts(["    ARIĆ RADE", "    BAKIĆ STEVO"], 2),
                         [])

    def test_a_word_space_is_too_narrow_to_cut_at(self):
        """Two lines that happen to break at the same place are not a gutter;
        :data:`~acquire.znaci.entries.MIN_GUTTER` is what says so."""
        self.assertEqual(E.column_cuts(["ARIĆ RADE", "BAKIĆ STE"], 2), [])

    def test_the_columns_are_read_one_after_the_other(self):
        got = E.split_columns(self.PAGE, 2).split("\n")
        self.assertEqual(got[0], "ARIĆ Ostoje RADE, rođen 1920,")
        self.assertEqual([l for l in got if l.strip()][2],
                         "ANDRIJIĆ S. DOBRIVOJE, rođen")
        self.assertIn("BAKIĆ Pavla STEVO, rođen 1922,", got)
        self.assertLess(got.index("Kamenica, Drvar, radnik"),
                        got.index("BAKIĆ Pavla STEVO, rođen 1922,"))

    def test_a_heading_over_both_columns_is_read_whole_and_first(self):
        """It closes the channel under it, so the gutter has to be found around
        it; and being set to the full measure it cannot then be cut, so it is
        kept entire and read where the printer put it, ahead of the columns."""
        head = "SPISAK PALIH BORACA TREĆE KRAJIŠKE BRIGADE"
        got = E.split_columns(head + "\n" + self.PAGE, 2).split("\n")
        self.assertEqual(got[0], head)
        self.assertEqual(got[1], "ARIĆ Ostoje RADE, rođen 1920,")
        self.assertEqual(got.count(head), 1)

    def test_the_full_measure_is_told_from_a_long_line_by_the_white_in_it(self):
        """Ink on both sides of the channel proves nothing: the left-hand
        column can reach into it while the right-hand column is printing on
        that same line of the page.  What no line of a column can do is leave
        no white in the channel wider than the space between two words."""
        channels = [(30, 4)]
        reaching = "A" * 32 + "  " + "BAKIĆ Pavla STEVO, rođen 1922,"
        heading = "SPISAK PALIH BORACA TREĆE KRAJIŠKE BRIGADE"
        self.assertFalse(E.crosses_the_measure(reaching, channels))
        self.assertTrue(E.crosses_the_measure(heading, channels))

    def test_a_note_under_the_foot_of_the_columns_does_not_close_the_gutter(self):
        """More lines than the plain allowance excuses, and admitted anyway
        because they are a block at the foot of the page, which is where a
        printer puts a note and is not where an accident of short lines
        falls."""
        note = ("Odredovemu odboru kljub večletnemu prizadevanju žal ni\n"
                "uspelo sestaviti popolnega spiska borcev, ker do 1944\n"
                "niso vodili po enotah seznamov borcev, in ta spisek je\n"
                "zato nepopoln, kar odbor obžaluje in bo pozneje popravil.\n")
        got = E.split_columns(self.PAGE * 3 + note, 2).split("\n")
        self.assertEqual(got[0], "ARIĆ Ostoje RADE, rođen 1920,")
        self.assertIn("BAKIĆ Pavla STEVO, rođen 1922,", got)
        self.assertEqual(
            got.count("uspelo sestaviti popolnega spiska borcev, ker do 1944"),
            1)

    def test_a_column_reaching_into_a_tight_gutter_is_cut_not_kept_whole(self):
        """Where the gutter is two characters wide, the ragged right edge of
        the left-hand column fills it as completely as a heading does and reads
        as a full-measure line.  Such lines are scattered down the page rather
        than blocked at its head or foot, which is what says they are not
        printer's furniture, and they are cut like every other line."""
        tight = ("ARIĆ Ostoje RADE, rođen 1920,  BAKIĆ Pavla STEVO, rođen 19\n"
                 "  Kamenica, Drvar, radnik        Prkosi, Petrovac, radnik\n"
                 "ANDRIJIĆ S. DOBRIVOJE, rođen-  BARIĆ Mileta JOVAN, rođen 1\n"
                 "  1919, Pružatovac, zemljorad    Vodenica, Petrovac, radni\n"
                 "BALIĆ Mitra LAZAR, rođen 1921  BASARIĆ Đure MILE, rođen 19\n"
                 "  Bosanski Petrovac, radnik      Drvar, zemljoradnik\n")
        got = [l for l in E.split_columns(tight, 2).split("\n") if l.strip()]
        self.assertEqual(got[0], "ARIĆ Ostoje RADE, rođen 1920,")
        self.assertEqual(got[2], "ANDRIJIĆ S. DOBRIVOJE, rođen-")
        self.assertEqual(got[6], "BAKIĆ Pavla STEVO, rođen 19")

    def test_a_leaning_column_is_brought_back_to_its_margin(self):
        """A page laid out of true on the glass comes back rotated, so every
        indent in it is wrong by a different amount.  Straightening cannot be
        exact -- the edge is measured over the lines beside each line, so a
        drift is followed a line or two late, and the compositor's own indent
        is squeezed as well -- and it does not have to be.  What it has to do
        is leave the entries inside the slack the margin allows and the
        turned-over lines outside it, and that it does."""
        leaning = ["ARIĆ Ostoje RADE, rođen 1920,",
                   "  Kamenica, Drvar, radnik",
                   " ANDRIJIĆ S. DOBRIVOJE, rođen",
                   "   1919, Pružatovac, zemljoradnik",
                   "  BAKIĆ Pavla STEVO, rođen 1922,",
                   "    Prkosi, Petrovac, radnik",
                   "   BARIĆ Mileta JOVAN, rođen 1919,",
                   "     Vodenica, Petrovac, radnik"]
        indents = [len(l) - len(l.lstrip()) for l in E.deskew(leaning)]
        self.assertEqual(indents[::2], [0, 1, 1, 1])
        self.assertEqual(indents[1::2], [2, 2, 2, 2])

    def test_a_page_with_no_gutter_at_all_says_so(self):
        """Handing the page back untouched would be reading it as one column,
        and one column is what it is not: the next test shows what that costs.
        Saying so lets the segmenter drop the page instead."""
        page = "ARIĆ Ostoje RADE, rođen 1920, Kamenica, Drvar, radnik\n"
        self.assertIsNone(E.split_columns(page, 2))

    def test_a_page_that_cannot_be_cut_is_dropped_rather_than_read(self):
        """One column of a two-column book is not half a page of text, it is a
        page of lines each of which two people share."""
        page = "ARIĆ Ostoje RADE, rođen 1920, Kamenica, Drvar, radnik\n"
        layout = E.Layout(columns=2, hanging_indent=True, caps_words=2)
        self.assertEqual(E.segment([page], layout), [])

    def test_a_notch_in_the_ragged_right_edge_is_not_a_gutter(self):
        """One line overhangs the rest, and the white in front of it is blank
        on every other line of the page and has ink on both sides.  It passes
        every test made of a channel and it is the right margin all the same:
        cutting there gives a column of twenty-nine and a column of two."""
        page = ("ARIĆ Ostoje RADE, rođen 1920,\n"
                "Kamenica, Drvar, radnik\n"
                "BAKIĆ Pavla STEVO, rođen 1922,  1\n")
        self.assertEqual(E.column_cuts([l for l in page.split("\n") if l], 2),
                         [32])
        self.assertIsNone(E.split_columns(page, 2))

    def test_columns_of_one_measure_are_told_from_a_column_and_a_sliver(self):
        """The widths a cut would give are known before a line is moved, and a
        page set in columns is set in columns of about one width."""
        self.assertTrue(E.the_columns_are_of_a_measure(["A" * 68], [(31, 3)]))
        self.assertFalse(E.the_columns_are_of_a_measure(["A" * 88], [(83, 2)]))

    def test_a_gutter_the_scan_narrowed_to_a_word_space_is_cut_at(self):
        """Rosters 803 and d1pb are set tight enough that the text layer
        reports the gutter as one character.  It is granted only where two
        cannot be found, and only because the widths vouch for it."""
        tight = ("ARIĆ Ostoje RADE, rođen 1920, BAKIĆ Pavla STEVO, rođen 192\n"
                 "Kamenica, Drvar, radnik tkala Prkosi, Petrovac, radnik\n"
                 "ANDRIJIĆ S. DOBRIVOJE, rođen  BARIĆ Mileta JOVAN, rođen\n"
                 "1919, Pružatovac, zemljorad.  Vodenica, Petrovac, radnik i\n"
                 "BALIĆ Mitra LAZAR, rođen 1921 BASARIĆ Đure MILE, rođen 19\n"
                 "Bosanski Petrovac, radnik sin Drvar, zemljoradnik\n")
        got = [l for l in E.split_columns(tight, 2).split("\n") if l.strip()]
        self.assertEqual(got[0], "ARIĆ Ostoje RADE, rođen 1920,")
        self.assertEqual(got[6], "BAKIĆ Pavla STEVO, rođen 192")

    def test_the_wider_gutter_is_preferred_where_there_is_one(self):
        """The fall-back rescues pages that would be dropped; it never re-cuts
        a page that already read as columns.  Here a word space aligns down
        the left-hand column, and the true gutter is taken instead."""
        page = ("ARIĆ Ostoje RADE, rođen 1920,     BAKIĆ Pavla STEVO, 1922,\n"
                "Kamenica Drvar, radnik, seljak    Prkosi, Petrovac, radnik\n")
        self.assertEqual(E.split_columns(page, 2).split("\n")[0],
                         "ARIĆ Ostoje RADE, rođen 1920,")

    def test_two_columns_read_as_one_interleave_two_people(self):
        """What the flag is for: without it the segmenter is not wrong about
        the words, it is reading a line that halves of two entries share."""
        layout = E.Layout(hanging_indent=True, caps_words=2)
        muddled = [e.text for e in E.segment([self.PAGE], layout)]
        self.assertIn("Prkosi", muddled[0])
        untangled = [e.text
                     for e in E.segment([self.PAGE],
                                        E.Layout(hanging_indent=True,
                                                 caps_words=2, columns=2))]
        self.assertEqual(len(untangled), 4)
        self.assertEqual(untangled[0],
                         "ARIĆ Ostoje RADE, rođen 1920, Kamenica, Drvar, radnik")


class TheRegisteredLayoutsSayWhatWasReadOffThePage(unittest.TestCase):
    """:mod:`acquire.znaci.layouts`, held to its own documented conventions."""

    def test_every_layout_is_for_a_registered_roster(self):
        from acquire.znaci import rosters as R
        for rid in L.LAYOUTS:
            with self.subTest(roster=rid):
                self.assertIsNotNone(R.get(rid))

    def test_every_layout_records_why_it_says_what_it_says(self):
        """A page range with no argument behind it is a number somebody will
        "correct"; the note is what a later reader checks it against."""
        for rid, layout in L.LAYOUTS.items():
            with self.subTest(roster=rid):
                self.assertGreater(len(layout.notes), 200)

    def test_a_page_range_lies_inside_the_roster(self):
        from acquire.znaci import rosters as R
        for rid, layout in L.LAYOUTS.items():
            parts = R.get(rid).parts
            if any(p.pages_pdf is None for p in parts):
                # Roster 31 is served as HTML, which has no pages to pin and
                # so nothing for a page range to lie inside; its layout states
                # no range for that reason. Skipping is the whole of the
                # check that can be made, and it is not silent: the layout is
                # still required to carry no range at all.
                self.assertIsNone(layout.pages, rid)
                self.assertFalse(layout.sections, rid)
                continue
            pinned = sum(p.pages_pdf for p in parts)
            for label, first, last in layout.spans(pinned):
                with self.subTest(roster=rid, section=label):
                    self.assertLessEqual(first, last)
                    self.assertLessEqual(last, pinned)

    def test_two_lists_in_one_book_do_not_overlap_or_share_a_label(self):
        """A label that appeared twice, or a page counted into both lists,
        would put the same fighter in the same list twice and make the
        duplication this field exists to record unreadable."""
        for rid, layout in L.LAYOUTS.items():
            if not layout.sections:
                continue
            with self.subTest(roster=rid):
                labels = [s[0] for s in layout.sections]
                self.assertEqual(len(set(labels)), len(labels))
                self.assertTrue(all(labels))
                for (_, _, last), (_, nxt, _) in zip(layout.sections,
                                                     layout.sections[1:]):
                    self.assertLess(last, nxt)

    def test_a_skipped_page_lies_inside_the_range_that_skips_it(self):
        for rid, layout in L.LAYOUTS.items():
            if not layout.skip_pages:
                continue
            first, last = layout.pages or (1, max(layout.skip_pages))
            with self.subTest(roster=rid):
                self.assertTrue(all(first <= p <= last
                                    for p in layout.skip_pages))

    def test_asking_for_an_unregistered_layout_explains_the_absence(self):
        """Most of the forty-six are not this shape, and that is not an
        oversight; the error says so rather than reading as a missing file.

        499 and 33_21 are the two the module docstring argues at length for
        leaving out -- three columns the extraction cannot cut, and a table of
        appointments rather than a roll of people -- so they are the right ones
        to ask for here: if either ever becomes registered, this test should
        fail and be pointed somewhere else deliberately."""
        for rid in ("499", "33_21"):
            with self.subTest(roster=rid):
                self.assertNotIn(rid, L.LAYOUTS)
                with self.assertRaises(KeyError) as caught:
                    L.get(rid)
                self.assertIn(rid, str(caught.exception))
                # The message must name the argument, not merely report a
                # miss, or the caller reads it as a missing file.
                self.assertIn("Absence is a decision", str(caught.exception))


class ANumberedTableIsReadByItsSerialNumberAndNothingElse(unittest.TestCase):
    """The four ruled tables -- 835, 148, 287, 193 -- and what they establish.

    None of them needed a field of its own.  A table of this shape is a list
    whose entry opener happens to be printed, so what these tests pin is that
    the four layouts really are ordinary layouts: the number opens the entry,
    the indent decides nothing, and the widenings of the number pattern are
    each answering something the scan does rather than something the book
    does.
    """

    TABLES = ("835", "148", "287", "193")

    def test_each_of_them_opens_its_entries_on_a_printed_number(self):
        for rid in self.TABLES:
            with self.subTest(roster=rid):
                self.assertIsNotNone(L.LAYOUTS[rid].entry_number)

    def test_and_none_of_them_reads_an_indent(self):
        """The compositor set these in fixed fields.  A line further in than
        its neighbor is a field position, not a continuation, so a hanging
        indent would be read as evidence where there is none."""
        for rid in self.TABLES:
            with self.subTest(roster=rid):
                self.assertFalse(L.LAYOUTS[rid].hanging_indent)

    def test_the_scan_sets_a_comma_or_a_hyphen_for_the_stop_after_the_number(
            self):
        """148 loses 81 people if the number pattern insists on a stop:
        '138,' and '31-' are what the recognizer returned for '138.' and
        '31.'."""
        number = L.LAYOUTS["148"].entry_number
        for printed in ("1. АЛЕКСИЋ", "138, ЂОКИЋ", "31- ПЕШИЋ"):
            with self.subTest(line=printed):
                self.assertTrue(number.match(printed))

    def test_and_letterspaces_the_digits_themselves(self):
        """`collapse_letterspacing` deliberately does not close up runs of
        digits, so the number pattern is what has to tolerate them."""
        number = L.LAYOUTS["148"].entry_number
        self.assertTrue(number.match("1 1 1 , ВУЈИЋ"))
        self.assertTrue(number.match("6 0 8 . МАТИЋ"))

    def test_193_admits_the_rule_the_scan_read_as_a_quote_mark(self):
        """The ruled line between the number column and the name column comes
        back as an apostrophe on some pages.  Three people, and no extras."""
        number = L.LAYOUTS["193"].entry_number
        self.assertTrue(number.match("319. '   Дабетић М. Радомир"))
        self.assertTrue(number.match("318.     Дабетић Јоков Милија"))

    def test_193_drops_the_running_header_it_prints_on_every_page(self):
        """Three lines on each of 456 pages.  Unrefused, each is read as the
        tail of the last entry on the page above it -- and the wide one is
        letterspaced on many pages, which is why it is matched on the
        fragment that is set solid throughout."""
        furniture = L.LAYOUTS["193"].furniture
        for line in ("   Ред",
                     "   број",
                     "Презиме име оца и име Год. Мјесто рођења",
                     "П р е з и м е  име оца и име Год.  Мјесто рођења",
                     "  смрти",
                     "   Год."):
            with self.subTest(line=line):
                self.assertTrue(any(f.search(line) for f in furniture))

    def test_287_reads_one_side_of_the_opening_and_skips_the_other(self):
        """The refusal this roster exists to record: the fighter's years and
        trade are on the even page facing his name, the two sequences of
        lines do not correspond, and the correspondence cannot be recovered
        without the glyph coordinates this pipeline does not take.  A guessed
        join would assert a birth year of a named man."""
        layout = L.LAYOUTS["287"]
        self.assertEqual(layout.pages, (507, 586))
        self.assertEqual(layout.skip_pages, frozenset(range(508, 587, 2)))
        self.assertTrue(all(p % 2 == 0 for p in layout.skip_pages))
        self.assertIn("coordinate", layout.notes)

    def test_287_refuses_the_battalion_heading_that_carries_a_number_too(self):
        """'3. БАТАЉОН' opens an entry exactly as a fighter does, and the
        scan breaks the word in two, so both forms are named."""
        self.assertEqual(L.LAYOUTS["287"].not_surname,
                         frozenset({"БАТАЉО", "БАТАЉОН"}))

    def test_835_reads_a_roll_set_half_in_capitals_and_half_in_title_case(
            self):
        """Pages 19-21 print the names in capitals and page 22 in title case;
        `is_title_token` accepts both, so one setting reads the whole table."""
        layout = L.LAYOUTS["835"]
        self.assertTrue(layout.title_case)
        self.assertTrue(E.reads_as_a_name("64. RADULOVIĆ PERO, rođ. 1921.",
                                          layout))
        self.assertTrue(E.reads_as_a_name("7. Dumbović Mijo, Veleševec",
                                          layout))

    def test_148_claims_only_the_numbered_roll_and_says_what_it_leaves(self):
        """The same volume prints an unnumbered command-cadre appendix and a
        list of People's Heroes, both set differently.  Reading them with
        this layout would return posts as people."""
        layout = L.LAYOUTS["148"]
        self.assertEqual(layout.sections,
                         (("POGINULI-1942-1945", 504, 610),))
        self.assertIn("command", layout.notes)


class ASplitFirstLetterIsPutBackOnlyWhereTheBookSaysSo(unittest.TestCase):
    """:func:`~acquire.znaci.entries.rejoin_split_first_letter`, and why it is
    a flag rather than part of the letterspacing collapse.

    Roster 698's scan opens a great many all-capitals surnames with a space --
    "Ц АРЕВИЋ" -- which leaves a one-letter first token, which is refused as a
    surname by design.  The repair is worth 737 people there, and 18 more in
    roster 707_1, whose scanner breaks the wide letters Ш, Ж, Ђ and Љ the same
    way.  It is confined to the books that need it because the same shape
    occurs innocently elsewhere.
    """

    def test_a_lone_capital_is_rejoined_to_the_capitals_it_was_cut_from(self):
        self.assertEqual(E.rejoin_split_first_letter("П АУНОВИЋ Јове МИЛИСАВ"),
                         "ПАУНОВИЋ Јове МИЛИСАВ")

    def test_the_indent_in_front_of_it_is_kept(self):
        """The leading white space is the book's own: 698 decides an entry by
        the indent of its first line, so a repair that consumed it would undo
        with one hand what it gives with the other."""
        self.assertEqual(E.rejoin_split_first_letter("       Т ОМИЋ Стојана"),
                         "       ТОМИЋ Стојана")

    def test_a_lone_capital_before_a_word_in_lower_case_is_left_alone(self):
        """Which is the whole of the containment.  "U NOB" at the head of a
        continuation line is a preposition and an acronym, and 160_110 and
        d1pb print it hundreds of times; the case of the SECOND word is what
        separates it from a cut surname."""
        for line in ("U Gainama je poginuo 1943.",
                     "У Београду, где су га стрељали Немци"):
            with self.subTest(line=line):
                self.assertEqual(E.rejoin_split_first_letter(line), line)

    def test_two_lone_letters_are_letterspacing_and_are_left_to_the_collapse(self):
        """The two rules are disjoint by construction: this one wants a word
        of two letters or more after the lone capital, so a run of singles
        never reaches it."""
        self.assertEqual(E.rejoin_split_first_letter("Ж И В О Ј И Н"),
                         "Ж И В О Ј И Н")

    def test_only_the_books_whose_scans_do_it_ask_for_it(self):
        """Pinned as a list rather than left implicit, because the rule
        rewrites the page before anything else reads it: a book that acquired
        it by accident would have its surnames quietly altered."""
        asking = sorted(rid for rid, lay in L.LAYOUTS.items()
                        if lay.split_first_letter)
        self.assertEqual(asking, ["1pb", "698", "707_1"])


class TheThreeRepairsAreWiredIntoTheReadAndNotOnlyWritten(unittest.TestCase):
    """Each of the three is tested above as a function. This is the wiring.

    A repair that is correct and never called looks exactly like a repair that
    is correct and called, from the function's own tests: the flag is read in
    one place, in the middle of the line loop, and it can be read into the
    wrong local or guarded by the wrong field without any of those tests
    noticing.  What is checked here is only that turning the flag on changes
    what the segmenter reads out of the same page.

    They are also run in a fixed order, and the order is load-bearing: a name
    the scan gave as ``Ž U N I ĆMile`` has two faults at once, and the
    separation can only see the second once the collapse has undone the first.
    """

    #: One page, one entry, three ways of breaking the same surname.
    BROKEN = {
        "split_first_letter": "Ž UNIĆ Mile Petrov\n",
        "spaced_capitals": "Ž U N I Ć  M i l e  Petrov\n",
        "fused_names": "ŽUNIĆMile MILAN Petrov\n",
    }

    def test_the_page_is_unreadable_until_its_own_flag_is_set(self):
        for flag, page in sorted(self.BROKEN.items()):
            with self.subTest(flag=flag):
                plain = E.segment([page], E.Layout(pages=(1, 1)))
                repaired = E.segment([page],
                                     E.Layout(pages=(1, 1), **{flag: True}))
                self.assertEqual(plain, [])
                self.assertEqual(len(repaired), 1)
                self.assertTrue(repaired[0].text.startswith("ŽUNIĆ"),
                                repaired[0].text)


class TheSpecialsAreReadOnWhatTheirOwnPagesPrint(unittest.TestCase):
    """Rosters 31, 698 and 1pb: the one roster served as HTML, the worst-
    printed roster registered here, and the largest."""

    def test_31_states_no_page_range_because_html_has_no_pages(self):
        layout = L.LAYOUTS["31"]
        self.assertIsNone(layout.pages)
        self.assertFalse(layout.sections)
        from acquire.znaci import rosters as R
        self.assertTrue(all(p.pages_pdf is None for p in R.get("31").parts))

    def test_31_reads_its_unit_headings_as_furniture_and_not_as_men(self):
        """The roll is mixed case and the headings are not, so the absence of
        a lower-case letter is the whole test."""
        heading = [f for f in L.LAYOUTS["31"].furniture]
        self.assertTrue(any(f.search('DRUGI BATALJON "MLADEN STOJANOVIĆ"')
                            for f in heading))
        self.assertFalse(any(f.search("MILIĆ Jove Neđo borac, rođen 1923,")
                             for f in heading))

    def test_31_refuses_the_abbreviation_that_opens_a_broken_line(self):
        """One record of the source file is broken across two lines and the
        tail begins "NOB od 1942", which would otherwise be read as a man
        surnamed NOB."""
        layout = L.LAYOUTS["31"]
        self.assertIn("NOB", layout.not_surname)
        self.assertFalse(E.reads_as_a_name(
            "NOB od 1942, poginuo 1963. i sahranjen u rodnom mestu.", layout))

    def test_698_indents_its_first_lines_rather_than_hanging_them(self):
        layout = L.LAYOUTS["698"]
        self.assertFalse(layout.hanging_indent)
        self.assertGreater(layout.first_line_indent, 0)

    def test_698_labels_the_five_districts_the_compiler_divided_it_into(self):
        """The label is not decoration: a name in Trnavci and the same name in
        Čačani are two village rolls, not one record read twice."""
        labels = [s[0] for s in L.LAYOUTS["698"].sections]
        self.assertEqual(labels, ["DRAGACEVCI", "LJUBICANI", "TAKOVCI",
                                  "TRNAVCI", "CACANI"])

    def test_698_carries_all_three_letterspacing_faults_at_once(self):
        layout = L.LAYOUTS["698"]
        self.assertTrue(layout.spaced_capitals)
        self.assertTrue(layout.split_first_letter)

    def test_698_reads_its_village_headings_as_furniture(self):
        """Set in capitals throughout, where a person's line is not.  Without
        this the five headings the scan left indented are read as five people
        who do not exist."""
        furniture = L.LAYOUTS["698"].furniture
        for heading in ("ТРБУШАНИ", "БАЛУГА ( ЗАБЛАЋКА )", "ОВЧАР БАЊА"):
            with self.subTest(heading=heading):
                self.assertTrue(any(f.search(heading) for f in furniture))
        self.assertFalse(any(f.search(
            "ТОМИЋ Стојана ВЕЛИМИР, земљорадник, рођен 1921. у Чачку")
            for f in furniture))

    def test_the_cyrillic_lower_case_that_a_range_ending_at_sha_would_miss(self):
        """The heading class is written out because `re` has no Unicode
        category escape, and the Serbian letters ђ ј љ њ ћ џ sit ABOVE я in
        the block.  A class stopping at ш would call a line carrying them a
        heading, and lose the people printed on it."""
        furniture = L.LAYOUTS["698"].furniture
        self.assertFalse(any(f.search("ЂУРЂА ђ ј љ њ ћ џ") for f in furniture))

    def test_1pb_keeps_its_supplement_apart_from_its_main_list(self):
        """The volume prints a "Dopunski spisak" after the roll and starts its
        alphabet again.  Read as one span the supplement's heading lines join
        the last man of the main list; read as two the reader is also told
        which list a record came from, which is a fact about how it was
        gathered."""
        labels = [s[0] for s in L.LAYOUTS["1pb"].sections]
        self.assertEqual(labels, ["OSNOVNI", "DOPUNSKI"])

    def test_1pb_skips_the_page_each_of_two_files_repeats(self):
        """The roster is bound from four PDFs and two of the joins overlap by
        a page, so about fourteen men each were being read twice.  The third
        join does not overlap and its pages are not skipped."""
        skipped = L.LAYOUTS["1pb"].skip_pages
        self.assertEqual(skipped, frozenset({310, 665}))
        self.assertNotIn(1065, skipped)

    def test_1pb_refuses_the_two_abbreviations_that_open_a_broken_line(self):
        """A continuation that lost its "u " or "član " at a line break opens
        "NOB od ..." or "KPJ od ...", which is a capitalized word followed by
        a life and so is exactly what an entry looks like."""
        layout = L.LAYOUTS["1pb"]
        for word in ("NOB", "KPJ"):
            with self.subTest(word=word):
                self.assertIn(word, layout.not_surname)
                self.assertFalse(E.reads_as_a_name(
                    word + " od 1943, u brigadi od 1943, borac", layout))

    def test_1pb_admits_supe_because_only_two_abbreviations_are_refused(self):
        """OZNE, SUP and SKOJ stand in the same position and are deliberately
        not listed: between them they recover one entry, and refusing SUP
        would put the real Dalmatian surname SUPE at risk of the same
        treatment the day the list is widened."""
        layout = L.LAYOUTS["1pb"]
        self.assertNotIn("SUP", layout.not_surname)
        self.assertTrue(E.reads_as_a_name(
            "SUPE Mate JURE, 1894, Šibenik, Hrvatska, Hrvat, radnik", layout))

    def test_1pb_measures_its_margin_per_page_because_the_scan_drifted(self):
        """On 23 of its 1,063 pages the whole block stands four columns in.
        A margin fixed at zero refuses every man on those pages, which is 165
        of them -- more than every other defect in the book together."""
        self.assertTrue(L.LAYOUTS["1pb"].auto_margin)
        self.assertTrue(L.LAYOUTS["1pb"].hanging_indent)

    def test_1pb_puts_back_the_apostrophe_surnames_the_scan_broke(self):
        """The six Italian D' names lose their apostrophe without losing the
        gap, so each line opens with a one-letter token and cannot begin a
        person."""
        self.assertTrue(L.LAYOUTS["1pb"].split_first_letter)
        self.assertEqual(
            E.rejoin_split_first_letter(
                "D ANGELO Pietro NICOLA, 1912, Canosa di Puglia"),
            "DANGELO Pietro NICOLA, 1912, Canosa di Puglia")


if __name__ == "__main__":
    unittest.main()
