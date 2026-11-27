# -*- coding: utf-8 -*-
"""Stage 4 of the znaci pipeline: reading a person out of an entry.

:mod:`acquire.znaci.persons` reads ten fields, and this module is laid out
field by field because that is how the stage was built and how it can be
re-measured.  The name comes first and takes most of the length; the year of
birth follows it in :class:`TheYearOfBirth`, the place of birth in
:class:`ThePlaceOfBirth`, and the municipality in :class:`TheMunicipality`.
Three are read off no position at all, because each has a closed vocabulary to
be asked: the nationality in :class:`TheNationality`, the rank in
:class:`TheRank`, and the fate in :class:`TheFate` -- which also carries the
cases recording why the occupation and the unit are *not* read.  The one
tolerance any of the three allows for the state of the scans is pinned
separately, in :class:`TheVerbTheTypeBrokeInHalf`.  The year of
death, in :class:`TheDeathYear`, goes back on the chain, since a year has no
vocabulary at all; that class pins the scanning rule this gate measured and
refused.  The place of death, in :class:`TheDeathPlace`, is read off that year
and has the narrowest rule of the ten -- it reaches 11.6% of entries where the
rules it refuses reach up to three times as far, because it is the field the
project's central question rests on and the asymmetry rule bites hardest there.
The unit, in :class:`TheUnit`, comes last and is the one field this stage refused
and then read after all: the refusal's reasoning had measured the independent
parse's *normalization* rather than the page, and the corrected finding is kept
in :meth:`TheFate.test_the_unit_was_refused_here_for_a_reason_that_was_wrong`
because the mistake is more instructive than the field.

The name is two questions -- where in the entry the printed name stops, and
which of its tokens is which.  The second is not answered here at all: it is
handed to
:func:`linkkit.tables.split_name`, which was written for Miletić's rosters and
turns out to read these forty-four books unchanged.  That is a finding and not
a convenience, and the first class below pins it, because a later maintainer
looking at two corpora four decades and three alphabets apart will reasonably
assume they need two parsers.

WHY THE NAME IS PARSED ON ITS OWN.  It is the field the linkage blocks on, and
it is the field whose errors are silent.  A birth year read into the wrong
column is visibly absurd and will be caught; a patronymic read as a given name
is a plausible person who never existed, and will not be.  So the name is cut
first, measured on its own, and can be re-measured without re-running the
stages around it.

WHERE THE NAME STOPS.  Four rules, in the order the module applies them, and
each of them is here because a book forced it:

* a mark -- comma, semicolon, asterisk, bullet -- ends the name wherever it
  stands, the punctuation being shared with the segmenter so that the two
  stages cannot come to disagree about it;
* a bracketed patronymic is kept, and the name may continue *past* it, because
  two of these books bracket the father and do it on opposite sides of the
  given name;
* a token whose first letter is not a capital is not part of a name, which is
  the whole of the lexical rule and is stated as such;
* a hyphen at the end of a token is the compositor breaking a long name over a
  line, and the halves are joined back.

WHAT IS DELIBERATELY NOT DONE.  No OCR error is corrected.  The reference
extraction's parse of the same scans reads ``АНТИЕ`` as ``ANTIĆ`` -- the recognizer took
Ћ for Е, and the correction is right.  It is still not made, because it is
keyed on one misreading of one scan and would go on firing, silently and in the
direction of asserting names that are not on the page, after the book is
re-scanned.  The last class below pins that refusal so it cannot be undone by
someone chasing an agreement figure.

Nothing here touches a build; every case is built from a string.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import re
import unittest

from acquire.znaci import entries as E
from acquire.znaci import persons as P
from acquire.znaci import rosters as R
from linkkit import fate, schema
from sources import miletic


def roster(rid: str, script: str = "latin") -> R.Roster:
    """A registry entry with only the two fields this stage reads.

    Built here rather than taken from :data:`rosters.ROSTERS` so that a case
    stays true when the registry is re-edited, and so that a reader can see at
    a glance how little of a roster this stage looks at: its id, and the script
    the book was set in.
    """
    return R.Roster(id=rid, kind="combat", script=script, title="", parts=(),
                    predecessor_records=0)


class TheSameSplitterReadsBothCorpora(unittest.TestCase):
    """The finding this module is built on.

    These books were compiled independently, over forty years, in Cyrillic,
    Latin and Slovene, by committees who never saw each other's work.  They
    nonetheless set a name one way: surname, then the father's name in the
    genitive or his initial, then the given name.  So
    :func:`linkkit.tables.split_name` is used as it stands rather than forked,
    and these cases are what would fail if someone forked it anyway.
    """

    def test_the_genitive_patronymic_stands_between_the_two_names(self):
        """``VUKMIR Đure NIKOLA`` -- Nikola, son of Đuro."""
        out = P.split_name("VUKMIR Đure NIKOLA")
        self.assertEqual(out["surname"], "VUKMIR")
        self.assertEqual(out["given_name"], "NIKOLA")
        self.assertEqual(out["father_name"], "Đure")

    def test_the_father_may_be_an_initial_instead(self):
        out = P.split_name("Bakota I. Frane")
        self.assertEqual(out["surname"], "Bakota")
        self.assertEqual(out["given_name"], "Frane")
        self.assertEqual(out["father_initial"], "I")

    def test_a_book_may_print_no_father_at_all(self):
        out = P.split_name("ARSIC MILOSAV")
        self.assertEqual((out["surname"], out["given_name"]),
                         ("ARSIC", "MILOSAV"))
        self.assertFalse(out["father_name"])


class WhereThePrintedNameStops(unittest.TestCase):
    """:func:`head_of`, which is the part of this stage that is its own."""

    def test_a_comma_ends_the_name(self):
        self.assertEqual(
            P.head_of("Bakota I. Frane, rođen 1921. godine u Sinju")["name_raw"],
            "Bakota I. Frane")

    def test_so_does_the_first_lower_case_word(self):
        """Roster 160_110: ``ARSIC MILOSAV rodjen u Mionici``, no comma at all.

        This is the weakest of the four rules and the test says why it holds:
        the description is the continuation of a sentence, not the start of
        one, in all three of the corpus's languages.
        """
        self.assertEqual(P.head_of("ARSIC MILOSAV rodjen u Mionici.")["name_raw"],
                         "ARSIC MILOSAV")

    def test_the_compositors_mark_ends_it_too(self):
        """One symbol, two unrelated uses, and the same consequence.

        Rosters 787 and 788 set ``Arko Tone * 1926 Log`` with the asterisk as
        the birth symbol; 164_14 and 205_3 set ``PETKOVIĆ RADOMIR RAĐA *
        komandant`` with the same mark separating the man from his
        appointment.  Nothing the two uses have in common is worth naming
        except the one thing this stage needs, which is that on neither side of
        the mark is there any more of the name.
        """
        self.assertEqual(P.head_of("Arko Tone * 1926 Log t 1944")["name_raw"],
                         "Arko Tone")

    def test_a_single_letter_and_a_stop_is_an_initial_and_is_kept(self):
        """It is lower case as often as not, so the capital rule would drop it."""
        self.assertEqual(P.head_of("PAPO S. RAFAEL, rođen")["name_raw"],
                         "PAPO S. RAFAEL")

    def test_a_digit_is_never_part_of_a_name(self):
        self.assertEqual(P.head_of("MATIĆ PETAR 1921 Sinj")["name_raw"],
                         "MATIĆ PETAR")


class TheTwoBooksThatBracketTheFather(unittest.TestCase):
    """Opposite conventions, told apart typographically rather than lexically.

    Roster 144 sets ``ALIBEGOVIĆ SALKO (Hasan)`` and runs a biography on after
    it.  Roster 112 sets ``ЂУРОВИЋ (Милоша) РАДОСАВ``, with the given name
    *after* the bracket.  Cutting at the closing bracket is right for the first
    and cost 112 the given name of 588 people.

    What separates them is that each book sets the name one way and the
    description another, so "is the next word more of the name?" is answered by
    whether it is set like the name already read.  Keying on the typography
    rather than on a list of words that open a biography is what lets one rule
    hold in three languages and two alphabets -- and it is why the reversal is
    worth 495 additional agreements with the independent parse of the same
    scans, against no roster losing any.
    """

    def test_the_bracket_closes_the_name_where_the_prose_follows_it(self):
        self.assertEqual(
            P.head_of("ALIBEGOVIĆ SALKO (Hasan) Rođen je 1924.")["name_raw"],
            "ALIBEGOVIĆ SALKO (Hasan)")

    def test_the_name_goes_on_where_the_given_name_follows_it(self):
        self.assertEqual(
            P.head_of("ЂУРОВИЋ (Милоша) РАДОСАВ, рођен 1912")["name_raw"],
            "ЂУРОВИЋ (Милоша) РАДОСАВ")

    def test_the_bracket_is_only_looked_for_in_front_of_the_marks(self):
        """``HADŽIĆ, OSMAN BEG (Mustafa i Fata)`` -- roster 144 again.

        Here the comma stands *inside* the name, between the surname and the
        given name, and reaching past it for the bracket would hand
        ``split_name`` a cell whose comma means the opposite of what that
        function reads it as.  Stopping at the comma costs the given name and
        flags the row, which is the right way round: a missing given name is an
        absence, a given name read out of the wrong side of a comma is an
        assertion.
        """
        self.assertEqual(
            P.head_of("HADŽIĆ, OSMAN BEG (Mustafa i Fata)")["name_raw"],
            "HADŽIĆ")


class TheNameTheCompositorBrokeOverALine(unittest.TestCase):
    """``BUDIŠA Ivana MILEN- KO``, and 2,221 more like it.

    These are set in narrow columns and a long name is hyphenated over the
    break like any other word.  The segmenter joins the two lines into one
    entry but leaves the hyphen standing, so the given name arrives as ``KO``,
    ``TAN``, ``MINKO`` -- short, plausible and wrong, which is the failure this
    stage exists to prevent.  Joining them is worth 590 additional agreements,
    again with no roster losing any.
    """

    def test_the_halves_are_joined(self):
        head = P.head_of("BUDIŠA Ivana MILEN- KO, Trogir")
        self.assertEqual(head["name_raw"], "BUDIŠA Ivana MILENKO")

    def test_the_join_is_recorded(self):
        """A repair is a statement about the text and is flagged as one."""
        head = P.head_of("BULAT Mate DO- MINKO, Split")
        self.assertIn("name_line_break_joined", head["flags"])

    def test_an_unbroken_name_is_left_alone(self):
        head = P.head_of("BUDIŠA Ivana MILENKO, Trogir")
        self.assertEqual(head["flags"], [])

    def test_a_hyphen_inside_a_token_is_not_a_line_break(self):
        """It is a double name, or -- in the Slovene books -- a nom de guerre.

        Either way it is not the compositor, and this case is what keeps the
        two mechanisms from reaching into each other.
        """
        self.assertEqual(P.head_of("Avsec Janez-Miha, 1924")["name_raw"],
                         "Avsec Janez-Miha")


class TheFourThingsDeclaredPerBook(unittest.TestCase):
    """:class:`Grammar` -- and the case for its being only four things.

    Everything else about a name in this corpus is decided from the shape of
    the tokens and is the same in all forty-four books.  One of the four is
    keyed on facts already in the registry rather than on a list of roster ids,
    which is the difference between a statement about a convention and a
    statement about some files; the other three name the book they describe,
    because each of the three is true of exactly one of the forty-four.
    """

    def test_the_slovene_hyphen_introduces_a_nom_de_guerre(self):
        """``Avsec Janez-Miha``: Janez, known as Miha.

        Kept, because it is a name the man was known by; kept out of
        ``given_name``, because it is not the name he was given.
        """
        out = P.split_name("Avsec Janez-Miha", P._SLOVENE)
        self.assertEqual(out["given_name"], "Janez")
        self.assertEqual(out["nickname"], "Miha")

    def test_the_same_hyphen_elsewhere_is_left_joined(self):
        """A book that does not declare the hyphen keeps it inside the name.

        Roster 44's hyphens are not line breaks: all 105 left in its given
        names were read one by one, and every one is a given name and a nickname
        (``АЛЕКСАНДАР-АЦО``); 44 now declares the hyphen, and so does 193.
        The rule still has to be declared, because a double name elsewhere is
        joined the same way, and the default still leaves it alone.
        """
        out = P.split_name("Avsec Janez-Miha")
        self.assertEqual(out["given_name"], "Janez-Miha")
        self.assertIsNone(out["nickname"])

    def test_one_book_prints_the_given_name_first(self):
        """Roster 803, ``STIPE ZORIĆ pok. Ive``.

        A named exception rather than a vote, because it is the only one of the
        forty-four set this way: measured against the independent parse, 559 of
        its 940 entries come out with the two fields exchanged and not one
        comes out in agreement, while every other roster is the other way
        round.
        """
        out = P.split_name("STIPE ZORIĆ", P.GRAMMARS["803"])
        self.assertEqual((out["surname"], out["given_name"]),
                         ("ZORIĆ", "STIPE"))

    def test_a_tabular_book_stops_the_name_by_counting(self):
        """Roster 835 sets ``ANTUNIĆ MIJO Čakanac 14. VI 1944. Horvati``.

        The columns are separated by spaces and nothing else, so *Čakanac* --
        a village -- is perfectly name-shaped and is otherwise read as the
        given name of a man whose real given name is then read as his father's.
        There the cut is positional, and the book prints no patronymic at all,
        so two tokens is the whole of its name.
        """
        head = P.head_of("ANTUNIĆ MIJO Čakanac 14. VI 1944. Horvati",
                         None, P.GRAMMARS["835"])
        self.assertEqual(head["name_raw"], "ANTUNIĆ MIJO")

    def test_a_book_is_matched_by_name_before_it_is_matched_by_script(self):
        """The particular has to be able to override the general."""
        slovene_803 = roster("803", script="slovene")
        self.assertTrue(P.grammar_for(slovene_803).given_name_first)

    def test_a_slovene_book_nobody_named_still_gets_the_script_rule(self):
        """Which is the whole point of keying it on the script.

        Fourteen of these books are Slovene and none of them is named in
        :data:`GRAMMARS`; a rule that had to name them would be a list to keep
        in step with the registry, and the registry already says which they
        are.
        """
        self.assertIs(P.grammar_for(roster("782", script="slovene")),
                      P._SLOVENE)

    def test_everything_else_gets_the_default(self):
        """Roster 31 is named nowhere and is not Slovene.  (This used roster
        44 until 44 was found to print its nicknames after a hyphen.)"""
        self.assertIs(P.grammar_for(roster("31", script="latin")),
                      P._SENTENCE)


class TheBookThatPutsTheCommaInsideTheName(unittest.TestCase):
    """Roster 144, ``HADŽIĆ, OSMAN BEG (Mustafa i Fata) Rođen je 1912...``.

    Every other book in the corpus ends the name at a comma, and one book uses
    the comma to close the *surname* and then runs the biography on in the same
    sentence.  Read with the shared rule it gave 15 complete names out of 1,454
    entries; the other 1,439 were cut down to a surname.

    The declaration is one flag and not two because the two halves of it are
    what make each other safe: the comma can only stop ending the name if
    something else says where the name ends, and the name can only be handed on
    to the splitter once the comma has been taken out of it.
    """

    fighter = "HADŽIĆ, OSMAN BEG (Mustafa i Fata) Rođen je 1912. godine."
    victim = "Kabiljo, Rina Rođena je 1893. godine. Domaćica."

    def head(self, text):
        return P.head_of(text, None, P.GRAMMARS["144"])["name_raw"]

    def test_the_shared_rule_stops_at_the_comma(self):
        """What the book was getting before, stated as a test.

        Not a regression guard -- a statement of the cost, so that the flag
        cannot be quietly dropped without this failing.
        """
        self.assertEqual(P.head_of(self.fighter)["name_raw"], "HADŽIĆ")

    def test_the_name_ends_at_the_bracketed_parents(self):
        """The bracket is kept whole.  A name that stops at the lower-case ``i``
        inside it, ``HADŽIĆ, OSMAN BEG (Mustafa``, leaves a half-open bracket
        that is refused as a patronymic: 682 fathers lost."""
        self.assertEqual(self.head(self.fighter),
                         "HADŽIĆ, OSMAN BEG (Mustafa i Fata)")

    def test_where_the_book_brackets_nobody_the_name_ends_at_the_biography(self):
        """``Rođena`` opens a sentence, so it is capitalized like a name.

        This is the one lexical cut in the stage, and this is the case that
        forces it: no rule about typography can separate ``Rina`` from
        ``Rođena``, because the book sets both in title case.
        """
        self.assertEqual(self.head(self.victim), "Kabiljo, Rina")

    def test_the_comma_is_taken_out_before_the_splitter_sees_it(self):
        """Otherwise Osman becomes this man's father instead of the man.

        :func:`linkkit.tables.split_name` was written from Miletić's books, in
        which a comma introduces the father: ``Levi Ela, Isak``.
        """
        out = P.split_name("HADŽIĆ, OSMAN", P.GRAMMARS["144"])
        self.assertEqual((out["surname"], out["given_name"]),
                         ("HADŽIĆ", "OSMAN"))
        shared = P.split_name("HADŽIĆ, OSMAN")
        self.assertEqual((shared["surname"], shared["father_name"]),
                         ("HADŽIĆ", "OSMAN"))

    def test_only_the_first_comma_goes(self):
        """It is the one that closes the surname; the rest are the book's."""
        out = P.split_name("HADŽIĆ, OSMAN, x", P.GRAMMARS["144"])
        self.assertEqual(out["given_name"], "OSMAN")

    def test_the_case_the_book_sets_the_name_in_is_learned_not_declared(self):
        """One book, two lists, two cases.

        Roster 144 is bound from a roll of fighters set in capitals and a list
        of victims of the terror set in title case, so a flag that said "this
        book sets names in capitals" would be false of half of it.  The guard
        takes the case from the entry's own first token instead.
        """
        self.assertEqual(P._case_class("HADŽIĆ"), "caps")
        self.assertEqual(P._case_class("Kabiljo"), "title")
        for text in (self.fighter, self.victim):
            self.assertNotIn("Rođen", self.head(text))

    def test_the_stop_is_believed_only_when_the_name_reaches_it(self):
        """The stop can fall a whole sentence past the name.

        ``Vajs, Oto Ustaše su ga uhapsile 1941. godine i ubile u Tuzli``
        states a death, so the lexical cut lands at ``ubile``; and ``Ustaše``
        opens a sentence and is therefore capitalized exactly like the name in
        front of it, so nothing about the word itself gives it away.  What does
        is the distance: the run of name-shaped tokens gives out at ``su``,
        well short of the stop, and the word it kept last is the one that
        opened the sentence.  Twenty-three entries were reading a given name of
        ``Ustaše``, ``Bio``, ``Bila``, ``Radio`` or ``Živio``.
        """
        for text, given in (
                ("Vajs, Oto Ustaše su ga uhapsile 1941. i ubile.", "Oto"),
                ("Jurić, Dragutin Bio je učenik u Tuzli.", "Dragutin"),
                ("Stojanović, Lazar Radio je u Solani. Ubijen je 1942.", "Lazar"),
                ("Bešlija, Ivo Živio je i radio. Ubijen je 1942.", "Ivo")):
            with self.subTest(text):
                out = P.split_name(self.head(text), P.GRAMMARS["144"])
                self.assertEqual(out["given_name"], given)

    def test_a_run_that_gives_out_on_the_case_keeps_what_it_read(self):
        """``MEHIĆ, SEJ D Sejd Mehić je bio borac ... poginuo``.

        Here the run gives out not at a lower-case word but at ``Sejd``, which
        is title case where everything before it is capitals.  A word that
        breaks the case is the sentence's first word, so nothing is given back
        and the capitals in front of it are the name -- the OCR has broken it
        into ``SEJ D``, but that is the book's damage and not this stage's.
        """
        self.assertEqual(
            self.head("MEHIĆ, SEJ D Sejd Mehić je bio borac, "
                      "mitraljezac i desetar XXI tuzlanske brigade do 12. "
                      "februara 1945. godine kada je poginuo u borbama"),
            "MEHIĆ, SEJ D")

    def test_giving_a_word_back_never_reaches_past_the_comma(self):
        """``Kurtović, llinka Kao simpatizerka NOP-a, ubijena je...``

        The OCR has set *Ilinka* with a lower-case L, so the run gives out on
        the given name itself and the word before it is the surname.  Giving
        that back would leave no name at all, so the surname stands and the
        entry fails as an absence.
        """
        self.assertEqual(
            self.head("Kurtović, llinka Kao simpatizerka NOP-a, ubijena je"),
            "Kurtović,")

    def test_no_other_book_declares_it(self):
        """The blast radius, stated. One roster of forty-four is affected."""
        declared = [rid for rid, g in P.GRAMMARS.items() if g.surname_comma]
        self.assertEqual(declared, ["144"])
        self.assertFalse(P._SENTENCE.surname_comma)
        self.assertFalse(P._SLOVENE.surname_comma)


class TheSerialIsReadWithTheBooksOwnPattern(unittest.TestCase):
    """And not with a second, independently written one.

    The segmenter used :attr:`Layout.entry_number` to decide the entry began at
    all.  A pattern of this stage's own would be a second opinion about the
    same characters, and the two would differ on some page nobody looked at.
    """

    NUMBERED = E.Layout(pages=(1, 2),
                        entry_number=re.compile(r"^\d{1,3}\s*\.\s+"))

    def test_the_number_is_read_off_and_the_name_starts_after_it(self):
        head = P.head_of("1. Bakota I. Frane, rođen 1921.", self.NUMBERED)
        self.assertEqual(head["serial"], 1)
        self.assertEqual(head["name_raw"], "Bakota I. Frane")

    def test_a_book_that_prints_no_number_reports_none(self):
        self.assertIsNone(P.head_of("Bakota I. Frane, rođen")["serial"])

    def test_the_record_id_is_positional_and_not_the_printed_number(self):
        """Two of these books restart their numbering partway through, and one
        numbers two lists in parallel, so the printed serial is not a key."""
        row = P.parse_entry({"text": "1. Bakota I. Frane, rođen", "index": 7,
                             "page": 12}, roster("382"),
                            self.NUMBERED, P._SENTENCE)
        self.assertEqual(row.record_id, "382/7")
        self.assertEqual(row.serial, 1)


class ARowIsNeverDropped(unittest.TestCase):
    """An entry the segmenter cut out is a person the book printed.

    A name this stage cannot read is a defect of this stage.  Deleting the row
    would hide it, and would also lose the only copy of the printed text
    outside the scan -- which is the one thing every later stage can be checked
    against without opening a PDF.
    """

    ROSTER = roster("144")

    def test_an_unreadable_head_still_produces_a_row(self):
        row = P.parse_entry({"text": "rođen 1921. u Sinju", "index": 3},
                            self.ROSTER, None, P._SENTENCE)
        self.assertIn("name_not_found", row.flags)
        self.assertEqual(row.row_raw, "rođen 1921. u Sinju")

    def test_a_surname_without_a_given_name_is_flagged_not_guessed(self):
        row = P.parse_entry({"text": "HADŽIĆ, OSMAN BEG (Mustafa i Fata)",
                             "index": 4}, self.ROSTER, None, P._SENTENCE)
        self.assertEqual(row.surname, "HADŽIĆ")
        self.assertFalse(row.given_name)
        self.assertIn("name_incomplete", row.flags)

    def test_the_whole_entry_is_kept_verbatim(self):
        text = "Bakota I. Frane, rođen 1921. godine u Sinju"
        row = P.parse_entry({"text": text, "index": 1}, self.ROSTER, None,
                            P._SENTENCE)
        self.assertEqual(row.row_raw, text)


class NoScanIsCorrected(unittest.TestCase):
    """The refusal, pinned so that it cannot be undone by accident.

    The reference extraction's parse of roster 112 prints ``Lukić`` where the
    scan reads ``Ј1УКИЋ`` -- the recognizer took Л for Ј1 -- and of 206_3
    ``ANTIĆ`` where the scan reads ``АНТИЕ``.  Both corrections are right
    about those files.  Neither is made here, because each is keyed on one
    misreading of one scan and would go on firing after a re-scan, silently,
    and in the direction of asserting names that are not on the page.

    The cost is real and is measured rather than hidden: agreement with the
    reference extraction's names falls to 14% on 206_3 while the entry *texts* agree
    almost exactly.  What is published is what the page says.
    """

    def test_a_misread_letter_is_carried_through_unchanged(self):
        self.assertEqual(
            P.head_of("Ј1УКИЋ (Петра) ДРАГОЉУБ, трговац")["name_raw"],
            "Ј1УКИЋ (Петра) ДРАГОЉУБ")

    def test_a_digit_inside_a_word_is_not_repaired_either(self):
        """``МИЈ10РАД`` for ``МИЛОРАД``: an l, a one and a zero for Л and О."""
        out = P.split_name("ПАВЛОВИЋ МИЈ10РАД")
        self.assertEqual(out["given_name"], "МИЈ10РАД")


class TheYearOfBirth(unittest.TestCase):
    """The second field this stage reads, and the reason it is the second.

    It is one of the three :mod:`linkkit.keys` counts as corroboration and the
    strongest of them: two people of the same name in the same district are
    common, two of the same name born in the same year are not.  Measured
    across all 143,590 entries, 86.3% come out with a year and 92.8% of those
    that can be compared agree with the independent parse of the same scans.

    Four of the six readings are the book saying "born"; two are this module
    reading the shape of the entry instead, and those two are the ones the
    cases below spend their length on, because those are the two that can be
    wrong in the direction that matters.
    """

    def test_the_book_says_born(self):
        self.assertEqual(P.birth_year("borac, rođen 1913, Bačuga, Petrinja"),
                         (1913, "rodjen"))

    def test_the_slovene_books_say_it_with_a_star(self):
        self.assertEqual(P.birth_year("* 1912 Osredek f po osvoboditvi"),
                         (1912, "star"))

    def test_a_span_of_years_is_a_life_and_the_first_of_them_is_the_birth(self):
        self.assertEqual(P.birth_year("Dobindol 1910—1944"), (1910, "range"))

    def test_two_bare_years_are_a_life_too(self):
        """Roster 193: ``Радоје 1928. Подгорица 1944. Приштина``.

        Given name, birth, birth place, death, death place, and not one word
        saying so.  This is the only rule that reads the children in that book
        -- born in 1938, 1941, 1943 -- who fall outside the window the plain
        rule below dare not open, and it reads 671 of them, of which 604 agree
        with the independent parse.
        """
        self.assertEqual(P.birth_year("Радоје 1928. Подгорица 1944. Приштина"),
                         (1928, "pair"))

    def test_otherwise_the_first_plain_year_in_range(self):
        self.assertEqual(P.birth_year("1921, Šušara, Vršac, Mađar, radnik"),
                         (1921, "first"))

    def test_a_year_the_book_says_is_something_else_is_not_taken(self):
        """The guard both unlabeled rules stand on.

        This entry states two years, ascending, and no birth year whatever:
        the year the man joined and the year he died.  Without the guard the
        pair rule reads the first of them as a birth, which is the one kind of
        failure this project forbids -- an assertion about a person the book
        did not make.
        """
        self.assertEqual(
            P.birth_year("Rudo, BiH, u NOB i brigadi od 21. XII 1941, poginuo "
                         "1943"),
            (None, "none"))

    def test_the_guard_reaches_across_a_full_stop_on_purpose(self):
        """``od 21. XII 1941`` -- the date carries stops of its own.

        A guard that stopped at a full stop, as a field-ending guard naturally
        would, never reached the ``od`` that labeled the year it was there to
        protect.  It stops at a comma and a semicolon, which is what actually
        ends a field in these books.
        """
        self.assertIsNone(P.birth_year("u NOB od 21. XII 1941")[0])

    def test_a_death_date_alone_is_not_read_as_a_birth(self):
        self.assertEqual(
            P.birth_year("rođen u Široka Kula. Poginuo na Udbini 21. 08. 1942."),
            (None, "none"))

    def test_a_labeled_year_may_fall_after_the_unlabeled_window_closes(self):
        """1936 is where the plain rule stops and it is a guess, not a fact.

        The guess is about who these books contain, and it is wrong about
        exactly one class of person: the child killed in the war, who is in the
        memorial volumes and not in the brigade rolls.  So where the book
        itself says "born", the label is believed and the narrow bound is not
        applied.
        """
        self.assertEqual(P.birth_year("rođen 1943, Kozara")[0], 1943)
        self.assertIsNone(P.birth_year("1943, Kozara")[0])

    def test_stating_nothing_is_reported_as_nothing_and_not_as_a_zero(self):
        self.assertEqual(P.birth_year("Škofljica"), (None, "none"))

    def test_the_year_reaches_the_row(self):
        row = P.parse_entry({"text": "Bakota I. Frane, rođen 1921. u Sinju",
                             "index": 1}, roster("382"), None, P._SENTENCE)
        self.assertEqual(row.birth_year, 1921)

    def test_a_year_the_book_did_not_label_is_flagged_as_inferred(self):
        """Three fifths of the corpus's years are read this way, so the
        distinction has to survive into the CSV: a linkage must be able to run
        on the stated years alone and measure the difference."""
        row = P.parse_entry({"text": "Matić Petar 1921, Šušara", "index": 1},
                            roster("382"), None, P._SENTENCE)
        self.assertEqual(row.birth_year, 1921)
        self.assertIn("birth_year_inferred", row.flags)

    def test_a_year_the_book_did_label_is_not(self):
        row = P.parse_entry({"text": "Matić Petar, rođen 1921", "index": 1},
                            roster("382"), None, P._SENTENCE)
        self.assertNotIn("birth_year_inferred", row.flags)

    def test_the_year_is_read_from_what_is_left_after_the_name(self):
        """Not from the whole entry.

        Roster 835 sets a date in the column after the name and one book sets
        a four-digit serial before it; reading the whole entry would let either
        stand in for a birth.  ``head_of`` hands back the remainder it did not
        take, rather than the remainder being sliced off here by length, since
        a repaired name is shorter than the characters it was read from.
        """
        head = P.head_of("BUDIŠA Ivana MILEN- KO, rođen 1921")
        self.assertEqual(P.birth_year(str(head["rest"])), (1921, "rodjen"))


class ThePlaceOfBirth(unittest.TestCase):
    """The third field, and the second of the three :mod:`linkkit.keys` counts.

    111,537 of 143,590 entries come out with one (77.7%), and of the 87,997
    that can be compared with the independent parse of the same scans, 86.5%
    agree.

    Nothing here searches for a place.  Every one of these books that prints a
    birth place prints it immediately after the birth year, so the field is
    read off the position :func:`persons._read_year` has already settled, which
    is what lets one rule serve three quite different typographies and what
    bounds the failure exactly: a book that states no year states no place.
    """

    def test_most_of_the_corpus_prints_a_plain_comma_list(self):
        self.assertEqual(P.birth_place("borac, rođen 1921, Potkula, Danilovgrad"),
                         ("Potkula", "Potkula", "comma"))

    def test_the_slovene_books_print_it_bare_between_birth_and_death(self):
        self.assertEqual(P.birth_place("* 1911 Podkraj t 1943 Mašun"),
                         ("Podkraj", "Podkraj", "bare"))

    def test_a_prepositional_clause_prints_a_locative(self):
        """Nine books state the place inside a sentence, so what is printed is
        not the name of the settlement but the name declined.  Both are kept:
        the page's word, and the word made comparable."""
        self.assertEqual(P.birth_place("borac, rođen 1923. u Građanima, Cetinje"),
                         ("Građanima", "Građani", "prep"))

    def test_the_preposition_need_not_stand_against_the_year(self):
        self.assertEqual(
            P.birth_place("Rođen je 1921. godine u Podstrani.")[1], "Podstrana")
        self.assertEqual(
            P.birth_place("rođen 1909., u Cerovcu, borac")[1], "Cerovac")

    def test_and_it_is_not_always_the_word_u(self):
        """Roster 544 writes ``iz Podhuma`` -- out of, not in."""
        self.assertEqual(P.birth_place("rođen 1919. iz Podhuma")[2], "prep")

    def test_the_cyrillic_books_are_read_as_readily_as_the_latin(self):
        """They are not, by default.  :func:`linkkit.tables.looks_like_place`
        tests for a capitalized word and its character class is Latin, so it
        says no to every Cyrillic place in the corpus.  Asking it about the
        transliteration asks the same question about the same shape, and needs
        no change inside the hashed part of the code."""
        self.assertEqual(P.birth_place("рођен 1902. у Прислоници; борац"),
                         ("Прислоници", "Prislonica", "prep"))

    def test_the_word_for_year_is_read_in_both_alphabets_too(self):
        """``рођен 1921. године у Севојну``.  A Latin ``g`` in the pattern left
        roster 242_36 emitting the whole of ``године у Севојну`` as a place
        name, and it was the roster's agreement falling to nothing that showed
        it."""
        self.assertEqual(P.birth_place("рођен 1921. године у Севојну")[0],
                         "Севојну")

    def test_after_the_word_for_village_the_place_is_not_declined(self):
        """It is ``selo`` that takes the case; the settlement stands behind it
        in the nominative.  Converting there would invent a form."""
        self.assertEqual(P.birth_place("rođen 1922, u selu Božići, Prijedor"),
                         ("Božići", "Božići", "prep"))

    def test_what_follows_kod_is_the_municipality(self):
        self.assertEqual(P.birth_place("Rođen 1914. godine u Buaru kod Užica.")[0],
                         "Buaru")

    def test_so_is_a_municipality_set_in_brackets_behind_the_settlement(self):
        """``у Брезовици (Плав)``, ``Подгорици (Титоград)`` -- the second is not
        a district but the name the town went by when the book was printed.
        Either way it is the next gate's business."""
        self.assertEqual(P.birth_place("рођен 1921. у Брезовици (Плав), борац")[0],
                         "Брезовици")

    def test_but_a_bracket_in_front_holds_the_place_itself(self):
        """Two Slovene rosters print ``r. 7. 10. 1917 (Lepena—Bovec)``."""
        self.assertEqual(P.birth_place("r. 1917 (Lepena—Bovec)")[0], "Lepena")

    def test_a_full_stop_ends_the_field_only_where_the_field_is_a_clause(self):
        """Inside a comma list a stop is an abbreviation, and cutting there
        turns ``Bos. Grahovo`` into ``Bos``."""
        self.assertEqual(P.birth_place("rođen 1920, Bos. Grahovo, Hrvat")[0],
                         "Bos. Grahovo")

    def test_no_year_means_no_place_and_that_is_the_whole_failure(self):
        self.assertEqual(P.birth_place("Škofljica"), (None, None, "no-year"))

    def test_a_cell_that_cannot_be_a_place_is_reported_as_none(self):
        self.assertEqual(P.birth_place("rođen 1921, borac, poginuo")[2],
                         "not-a-place")

    def test_both_columns_reach_the_row(self):
        row = P.parse_entry({"text": "Bakota I. Frane, rođen 1921. u Građanima",
                             "index": 1}, roster("382"), None, P._SENTENCE)
        self.assertEqual(row.birth_place, "Građanima")
        self.assertEqual(row.birth_place_nom, "Građani")

    def test_undeclining_a_word_is_a_statement_and_is_flagged(self):
        row = P.parse_entry({"text": "Bakota I. Frane, rođen 1921. u Građanima",
                             "index": 1}, roster("382"), None, P._SENTENCE)
        self.assertIn("birth_place_nominalized", row.flags)

    def test_but_changing_only_the_alphabet_is_not(self):
        """Half the corpus differs between the two columns by its script alone,
        and transliteration is a bijection: it asserts nothing, merges nothing,
        and is the same thing :func:`linkkit.namenorm.prepare_name` already does
        to every name in the project."""
        row = P.parse_entry({"text": "Пејић Марко, борац, рођен 1921, Пожега",
                             "index": 1}, roster("112"), None, P._SENTENCE)
        self.assertEqual(row.birth_place, "Пожега")
        self.assertEqual(row.birth_place_nom, "Požega")
        self.assertNotIn("birth_place_nominalized", row.flags)


class TheMunicipality(unittest.TestCase):
    """The fourth field, and the first one that could invent a fact.

    It is read out of exactly the material :func:`P.birth_place` cut away, in
    four constructions.  Three of them are explicit -- the book names the
    relation with ``kod``, a bracket, or a dash -- and are safe for that
    reason.  The fourth, the next cell of the comma list, is where the field
    mostly is (51,118 of the 59,582 values) and is the one that can fabricate:
    that cell holds a municipality only in books that print one, and in the
    others it holds whatever the book prints next.

    Measured over all 143,590 entries: 59,582 stated (41.5%), and against the
    independent parse of the same scans 97.34% of the comparable values agree
    on the strict key, 93.21% on the loose one.  The guard below is worth 3.6
    percentage points of that: without it the column takes 8,476 more values
    and gains 88 more agreements, which is the forbidden direction -- not a
    field left empty but a fact asserted that the book never stated.
    """

    def test_the_book_naming_the_relation_with_kod(self):
        """``kod`` governs the genitive, so this is the one construction whose
        two columns differ by more than the alphabet."""
        self.assertEqual(P.municipality("rođen 1914. u Vraćenovićima kod Nikšića."),
                         ("Nikšića", "Nikšić", "kod"))

    def test_the_book_naming_the_relation_with_a_bracket(self):
        self.assertEqual(P.municipality("рођен 1921. године у Брезовици (Плав)"),
                         ("Плав", "Plav", "bracket"))

    def test_the_book_naming_the_relation_with_a_dash(self):
        self.assertEqual(P.municipality("r. 1917 (Lepena—Bovec)")[:2],
                         ("Bovec", "Bovec"))

    def test_and_the_next_cell_of_the_comma_list_where_the_field_mostly_is(self):
        self.assertEqual(P.municipality("borac, rođen 1921, Potkula, Danilovgrad, dak"),
                         ("Danilovgrad", "Danilovgrad", "cell"))

    def test_the_word_for_the_unit_is_the_relation_and_not_the_name(self):
        """383 entries write ``kotar Vrbovec`` or ``срез колашински``.  Left in,
        the same municipality would appear under two spellings depending on
        whether its book happened to be explicit."""
        self.assertEqual(P.municipality("rođen 1919, Vrbovec, kotar Vrbovec")[0],
                         "Vrbovec")

    def test_a_cell_of_prose_is_refused(self):
        """``у Крстацу; члан СКОЈ-а`` -- the test for a place only asks whether
        some capitalized word is in the cell, and ``SKOJ`` is one."""
        self.assertEqual(P.municipality("rođen 1920, Krstac; član SKOJ-a")[2],
                         "not-a-place")

    def test_a_patronymic_is_refused(self):
        self.assertEqual(P.municipality("rođen 1920, Zabrđe, sin Rame i Pašane")[2],
                         "not-a-place")

    def test_a_nationality_is_refused_and_needs_its_own_test(self):
        """It is the one thing the cell can hold that is set exactly like a
        place name: a single capitalized word.  1,007 of them."""
        self.assertEqual(P.municipality("рођен 1922, Н. Бечеј, Србин")[2],
                         "a-nationality")

    def test_but_an_occupation_needed_no_test_of_its_own(self):
        """One was written and refused nothing at all, because every occupation
        these books print is lower-case and the rule above had already taken
        it.  The dead check was removed rather than kept for symmetry, and this
        pins the reason so it is not added back."""
        self.assertEqual(P.municipality("rođen 1920, Zabrđe, zemljoradnik")[2],
                         "not-a-place")

    def test_a_lower_case_word_is_what_gives_the_impostor_away(self):
        """Stated as a fact about how a place name is set, not as a list of the
        wrong values that have been seen, so a re-scan does not defeat it."""
        self.assertTrue(P._all_place_shaped("Bosanski Novi"))
        self.assertFalse(P._all_place_shaped("borac Ljubićkog bataljona"))

    def test_except_the_linkers_that_places_really_do_contain(self):
        self.assertTrue(P._all_place_shaped("Sela na Uni"))
        self.assertTrue(P._all_place_shaped("Grm pri Podzemlju"))

    def test_no_place_means_no_municipality(self):
        """The chain is the design: the year settles where the place is, the
        place settles where the municipality is, and a book that prints no year
        prints neither here rather than guessing at either."""
        self.assertEqual(P.municipality("Škofljica"), (None, None, "no-place"))

    def test_a_place_with_nothing_behind_it_is_reported_not_guessed(self):
        self.assertEqual(P.municipality("borac, rođen 1921, Potkula")[2],
                         "not-stated")

    def test_the_place_and_the_municipality_are_read_from_one_reading(self):
        """A second function that went looking for where the place ended would
        be a second opinion, and two opinions differ on some page nobody looked
        at.  So ``_read_place`` returns the remainder and ``birth_place`` is a
        thin wrapper over it, exactly as ``birth_year`` wraps ``_read_year``."""
        # the fifth value is the sentence guard's verdict
        printed, comparable, how, rest, _guarded = P._read_place(
            "rođen 1914. godine u Buaru kod Užica.")
        self.assertEqual((printed, comparable, how), ("Buaru", "Buar", "prep"))
        self.assertEqual(rest, " kod Užica.")

    def test_both_columns_reach_the_row(self):
        row = P.parse_entry(
            {"text": "Bakota I. Frane, rođen 1921. u Vraćenovićima kod Nikšića",
             "index": 1}, roster("382"), None, P._SENTENCE)
        self.assertEqual(row.municipality, "Nikšića")
        self.assertEqual(row.municipality_nom, "Nikšić")
        self.assertIn("municipality_nominalized", row.flags)

    def test_and_the_flag_does_not_fire_for_a_mere_change_of_alphabet(self):
        row = P.parse_entry({"text": "Пејић Марко, рођен 1921, Пожега, Ужице",
                             "index": 1}, roster("112"), None, P._SENTENCE)
        self.assertEqual(row.municipality, "Ужице")
        self.assertEqual(row.municipality_nom, "Užice")
        self.assertNotIn("municipality_nominalized", row.flags)


class TheNationality(unittest.TestCase):
    """The fifth field, and the first one read off no position at all.

    Every field before it is read from the position the field before *it*
    settled, because a place or a year is any word of the right shape and a
    rule looking in the wrong place would find one.  A nationality is not:
    :func:`linkkit.tables.read_nationality` holds a closed vocabulary of some
    forty forms, so a rule looking in the wrong place finds nothing.  That is
    what licenses scanning the whole entry here and nowhere else, and it is why
    this field survives in books that state no year -- ``bs`` states a
    nationality for 98.0% of its 21,328 entries while stating a birth year for
    95.8%.

    Measured over all 143,590 entries: 50,681 stated (35.3%), and against the
    independent parse of the same scans 99.72% of the comparable values agree
    on the strict key, 98.64% on the loose one -- the highest of the five
    fields, which is what a closed vocabulary buys.
    """

    def test_a_cell_of_its_own_is_how_the_books_mostly_state_it(self):
        self.assertEqual(
            P.nationality("borac, rođen 1921, Potkula, Danilovgrad, Srbin, dak"),
            ("Srbin", "cell"))

    def test_and_the_full_stop_counts_as_a_cell_boundary(self):
        """Worth 2,163 values on its own: roster 803 sets each statement as a
        sentence, ``Đak. Hrvat. Poginuo je``, and a splitter that knew only
        commas would read none of them."""
        self.assertEqual(
            P.nationality("rođen je 1933. godine u Grabovcu. Đak. Hrvat.")[0],
            "Hrvat")

    def test_the_table_is_asked_in_latin_whatever_the_book_prints(self):
        """``_NATION`` is a Latin-only pattern, so the Cyrillic books reach it
        only through :func:`namenorm.transliterate`.  The value returned is the
        table's own Latin form, which is why one column suffices."""
        self.assertEqual(P.nationality("рођена 1898. у Рогамима, Црногорка"),
                         ("Crnogorka", "cell"))

    def test_the_last_word_of_a_cell_the_compositor_did_not_close(self):
        """Where a comma is missing the term still stands last in its cell and
        still set as a name is set."""
        self.assertEqual(
            P.nationality("rođen 1925, u Ćelijama, Lajkovac Srbin, zemljoradnik"),
            ("Srbin", "trailing"))

    def test_but_not_a_word_standing_between_two_others(self):
        """The widest rule -- every token of the entry -- takes 125 more values
        and fabricates: ``podoficir bivše jugoslovenske vojske`` is a
        description of an army, not a statement about a man, and a letterspaced
        scan of it offers ``jugosloven`` to any rule that looks at the middle
        of a phrase.  Requiring the term to end its cell excludes it."""
        self.assertEqual(P.nationality("podoficir bivše jugosloven T ske vojske"),
                         (None, "not-stated"))

    def test_and_the_word_must_be_set_as_a_name_is_set(self):
        """Lower case, it is a word of the sentence and not the term."""
        self.assertEqual(P.nationality("rođen 1921, Potkula, bio je srbin od")[1],
                         "not-stated")

    def test_a_book_that_states_none_is_reported_and_not_guessed(self):
        self.assertEqual(P.nationality("borac, rođen 1921, Potkula"),
                         (None, "not-stated"))

    def test_the_field_does_not_wait_on_the_chain(self):
        """Unlike the three fields before it, an entry with no year still
        yields this one.  That is the whole point of the closed vocabulary."""
        self.assertEqual(P.nationality("Jovanović Nikola, Srbin, borac")[0],
                         "Srbin")

    def test_the_column_reaches_the_row(self):
        row = P.parse_entry({"text": "Пејић Марко, рођен 1921, Пожега, Србин",
                             "index": 1}, roster("112"), None, P._SENTENCE)
        self.assertEqual(row.nationality, "Srbin")

    def test_and_it_is_one_column_and_not_a_pair(self):
        """Every other converted field keeps the printed form beside the
        comparable one, because the conversion -- a genitive read back to a
        nominative -- is an assertion that can be wrong.  Here the only
        conversion is a change of alphabet onto a closed list, which asserts
        nothing, so there is nothing for a second column to preserve."""
        self.assertIn("nationality", P.Row.__dataclass_fields__)
        self.assertNotIn("nationality_nom", P.Row.__dataclass_fields__)


class TheRank(unittest.TestCase):
    """The sixth field, and the second read by scanning rather than by position.

    It is scanned on the same license as the nationality: what a partisan
    formation called a man is a closed vocabulary.  The independent parse of
    these same scans records 223 forms, and they are twenty-odd head words --
    ``borac`` alone is 71.9% of them, the top twenty are 94.6% -- each
    optionally qualified in front and, where the head is a command, completed
    behind.

    Measured over all 143,590 entries: 73,523 stated (51.2%), and against that
    parse 94.45% of the comparable values agree on the strict key, 92.18% on
    the loose one.  The stated rate is nearly twice the independent parse's
    26.5%, and the difference is not fabrication: eleven of these rosters print
    a rank that parse records for nobody at all, ``bs`` alone contributing
    20,561 of them.
    """

    def test_a_command_is_read_with_what_it_commands(self):
        """``komandir`` on its own is not what the book said.  A command is not
        stated without naming what is commanded, so the bare genitive noun
        behind the head belongs to the rank."""
        self.assertEqual(P.rank("rođen 1921, Srbin, komandir voda, poginuo"),
                         ("komandir voda", "command"))

    def test_including_a_command_of_another_command(self):
        """And a deputy is not the commander."""
        self.assertEqual(P.rank("Zamjenik komandira čete. Poginuo 1944."),
                         ("Zamjenik komandira čete", "command"))

    def test_but_a_plain_head_takes_nothing_behind_it(self):
        """``borac 2. čete 3. bataljona`` is a man and a unit, and the unit is
        a field of its own.  The numeral is where the naming of it begins."""
        self.assertEqual(P.rank("U NOB-1944. Borac 2. čete 3. bataljona."),
                         ("Borac", "generic"))

    def test_the_qualifier_the_page_prints_is_kept(self):
        """Even though the independent parse is itself of two minds about it,
        recording ``delegat`` 162 times and ``vodni delegat`` 29.  Keeping it
        is worth 603 agreements and 2,304 values, and it is the rule the whole
        stage follows: the printed page is not overwritten."""
        self.assertEqual(P.rank("borac, politički komesar čete, rođen 1919")[0],
                         "politički komesar čete")

    def test_borac_is_the_generic_and_is_tried_last(self):
        """Every man in these rolls was a fighter, so a book that also calls
        him something more particular has said the thing worth recording.  The
        heads are tried command, then plain, then this one -- not in the order
        they are printed."""
        self.assertEqual(P.rank("U NOB-1943. Borac. Bolničarka. Poginula."),
                         ("Bolničarka", "plain"))

    def test_a_head_buried_in_a_sentence_is_not_a_rank(self):
        """It is a word inside somebody's prose.  The guard is that nothing
        may stand in front of the head except a qualifier."""
        self.assertEqual(P.rank("poginuo je kao komandir"),
                         (None, "not-stated"))

    def test_the_vocabulary_is_asked_in_latin_and_folded(self):
        """The Cyrillic rosters reach it only through the same transliteration
        every other field uses, and the stems are written without diacritics so
        that one entry serves however the scan resolved them."""
        self.assertEqual(P.rank("рођен 1921, Србин, борац")[0], "борац")

    def test_the_stems_are_prefixes_so_one_entry_covers_the_endings(self):
        """``bolničar`` takes ``bolničarka``; ``komandant`` takes
        ``komandanta``.  A prefix and no more than that, which is why the
        generic tier lists both ``borac`` and ``borc``."""
        self.assertTrue(P._rank_stems(P._RANK_COMMAND).match("komandanta"))
        self.assertFalse(P._rank_stems(("borac",)).match("borca"))

    def test_a_book_that_states_no_rank_is_left_empty(self):
        self.assertEqual(P.rank("rođen 1921. u Potkuli, zemljoradnik"),
                         (None, "not-stated"))

    def test_the_vocabulary_stays_out_of_the_digest(self):
        """`linkkit.schema` carries no ``rank`` and no ``unit``: Miletić's camp
        registers record no military rank, so a table in ``linkkit`` would put
        a purely roster-shaped vocabulary inside the hashed packages, where
        every published figure would depend on it, and buy nothing."""
        self.assertNotIn("rank", schema.Person.__dataclass_fields__)
        self.assertIn("rank", P.Row.__dataclass_fields__)

    def test_the_column_reaches_the_row(self):
        row = P.parse_entry({"text": "Пејић Марко, рођен 1921, Пожега, борац",
                             "index": 1}, roster("112"), None, P._SENTENCE)
        self.assertEqual(row.rank, "борац")


class TheFate(unittest.TestCase):
    """The seventh field, the third read by scanning, and the last one read.

    Its license is the nationality's and the rank's: these books state a fate
    as a verb out of a closed list, so a rule looking in the wrong part of an
    entry finds nothing rather than issuing a man a death.  The cases below
    fall into three groups -- what the reader normalizes, what it preserves,
    and the two fields this gate measured and then refused to read.
    """

    def test_the_plainest_statement(self):
        self.assertEqual(P.fate("rođen 1921, borac, poginuo 1943"),
                         ("poginuo", "stated"))

    def test_the_two_dialects_are_one_fate(self):
        """``strijeljan`` is the Ijekavian of ``streljan``.  The mapping is
        over spelling, never over manner: nothing here turns a shooting into a
        hanging."""
        self.assertEqual(P.fate("Strijeljan u Kragujevcu 1941.")[0], "streljan")
        self.assertEqual(P.fate("Streljan u Kragujevcu 1941.")[0], "streljan")
        self.assertEqual(P.fate("Obešen u Beogradu 1942.")[0], "obesen")

    def test_inflection_is_normalized(self):
        """A participle agrees with the person, and that agreement is not a
        different fate -- the ``sex`` field already carries the gender.  This
        is the counterpart of the rank's decision, not a contradiction of it:
        there ``vodni delegat`` is a *different rank* from ``delegat``, so the
        qualifier is kept, while here ``poginula`` and ``poginuo`` are one
        fate.  Keeping the feminine forms apart was measured and costs 964
        agreements, taking the field from 99.67% to 95.67%."""
        for printed in ("Poginula je kod Prijedora 1944.",
                        "Poginuo je kod Prijedora 1944."):
            self.assertEqual(P.fate(printed)[0], "poginuo")

    def test_the_one_complement_a_head_governs(self):
        """``podlegao ranama`` -- the same shape as the rank's unit
        complement, and taken only after the one head that governs it."""
        self.assertEqual(P.fate("ranjen kod Drvara, podlegao ranama 1944")[0],
                         "podlegao ranama")
        self.assertEqual(P.fate("podlegao 1944.")[0], "podlegao")

    def test_a_noun_that_begins_like_a_verb_is_not_that_verb(self):
        """``ubica`` is a murderer and ``Ubićko`` is a place.  A bare ``ubi``
        stem would read both as a death, and it would gain 341 agreements by
        doing so -- but the asymmetry rule outranks the count, because issuing
        a man a death out of a place name is an assertion about a person.  So
        the forms are written out instead, which keeps 354 agreements and
        matches no noun."""
        self.assertEqual(P.fate("rođen 1920, ubica mu je bio nepoznat"),
                         (None, "not-stated"))
        for printed in ("ubili su ga četnici", "ubijen 1943", "ubio ga je"):
            self.assertEqual(P.fate(printed)[0], "ubijen")

    def test_the_verb_is_read_in_either_alphabet(self):
        self.assertEqual(P.fate("погинуо 1943. код Бихаћа")[0], "poginuo")
        self.assertEqual(P.fate("заклан у Јасеновцу")[0], "zaklan")

    def test_a_book_that_states_no_fate_is_left_empty(self):
        self.assertEqual(P.fate("rođen 1921, Srbin, komandir voda"),
                         (None, "not-stated"))
        self.assertEqual(P.fate(""), (None, "not-stated"))

    def test_one_column_because_linkkit_owns_the_classification(self):
        """Unlike the rank, ``linkkit.schema`` *does* have a ``fate`` field and
        the linkage does want a died/survived/unknown reading.  It is not
        written here because :func:`linkkit.fate.classify` already makes it,
        inside the digest and tested there, and reads every lemma this stage
        emits -- including ``nestao``, which it correctly calls unknown rather
        than a death.  A second column would freeze one function's output into
        a file it could later disagree with."""
        self.assertIn("fate", schema.Person.__dataclass_fields__)
        self.assertNotIn("fate_class", P.Row.__dataclass_fields__)
        for lemma in set(P._FATE_VERBS.values()) - {"nestao"}:
            self.assertEqual(fate.classify(lemma, abbreviations=False),
                             fate.DIED, lemma)
        self.assertEqual(fate.classify("nestao", abbreviations=False),
                         fate.UNKNOWN)

    def test_the_occupation_is_refused_and_why(self):
        """Measured, then refused.  ``looks_like_occupation`` is a documented
        catch-all that passes every lower-case cell, so scanning with it takes
        70.2% of entries at 62.03% agreement -- the fabricating direction.
        Reading it from a position fails too: asked where the trade stands,
        the corpus answers cells one through seven with no mode.  No
        vocabulary and no position is the exact converse of the license that
        lets the three scanned fields be scanned."""
        self.assertNotIn("occupation", P.Row.__dataclass_fields__)
        for cell in ("zemljoradnik", "domaćica", "šofer", "n", "..."):
            self.assertNotEqual(P.fate(cell)[0], cell)

    def test_the_unit_was_refused_here_for_a_reason_that_was_wrong(self):
        """This gate refused the unit too, and the refusal has since been
        overturned -- see :class:`TheUnit`.  The case is kept, rewritten, as
        the record of *how* the refusal erred, because the mistake is more
        instructive than the field.

        The finding was that the independent parse's unit is dominated by bare
        Roman numerals standing nowhere in the entries, only 30.0% of the gold
        being a cell of ours, so the unit must be a heading and therefore the
        segmenter's field.  But the independent parse NORMALIZES: where the
        book prints ``I bataljon`` it records ``I``.  Asking whether ``I`` is a
        cell of ours could only ever answer no, and the 30.0% measured the
        normalization rather than the page.  Asked whether the gold is
        RECOVERABLE from a cell, 1pb answers 98.6%.

        What survives of the original finding is real and is why the field is
        still empty for most of the corpus: in 108_21, 133_15 and 206_3 the
        gold genuinely is 99-100% absent from the entries, and there it is a
        heading and is not invented here.
        """
        self.assertNotIn("unit", schema.Person.__dataclass_fields__)
        self.assertIn("unit", P.Row.__dataclass_fields__)

    def test_the_column_reaches_the_row(self):
        row = P.parse_entry(
            {"text": "Пејић Марко, рођен 1921, Пожега, борац, погинуо 1943",
             "index": 1}, roster("112"), None, P._SENTENCE)
        self.assertEqual(row.fate, "poginuo")
        self.assertEqual(row.rank, "борац")


class TheVerbTheTypeBrokeInHalf(unittest.TestCase):
    """The letterspacing tolerance, and the two guards that keep it honest.

    These are scans.  A compositor who letterspaced a word, or a recognizer
    that read a wide space inside one, leaves the verb in two tokens --
    ``стрељ али``, ``pogi nuo``.  :mod:`linkkit.scnorm` already tolerates
    exactly this in the birth verb, where ``_BORN`` accepts ``ro đen``.

    The rule is STRUCTURAL and that is its whole license: nothing here knows
    that ``стрељ`` is a damaged word.  A word break may fall inside a verb, and
    what the break leaves must still complete one of the enumerated forms.  A
    repair keyed on a particular misreading would go on firing after a re-scan;
    this one simply stops finding anything to join.
    """

    def test_a_letterspaced_verb_is_still_that_verb(self):
        self.assertEqual(P.fate("стрељ али га Немци у Краљеву 1941.")[0],
                         "streljan")
        self.assertEqual(P.fate("borac, pogi nuo kod Bihaća 1943")[0],
                         "poginuo")
        self.assertEqual(P.fate("pod legao ranama 1944")[0], "podlegao ranama")

    def test_the_complement_is_sought_past_the_whole_verb(self):
        """Where the verb was joined out of two tokens its complement stands
        one further on.  Looking in the wrong place would silently drop
        ``ranama`` from exactly the entries this tolerance was added to
        reach."""
        self.assertEqual(P.fate("podlegao ranama 1944")[0], "podlegao ranama")
        self.assertEqual(P.fate("pod legao ranama 1944")[0], "podlegao ranama")

    def test_the_ubi_guard_survives_the_join(self):
        """Gate 23 wrote the ``ubi-`` forms out rather than stemming them, so
        that ``ubica`` -- a murderer -- is not read as a death.  Joining cannot
        weaken that, because the joined string must still complete an
        enumerated form: ``ubi`` + ``jen`` does, ``ubi`` + ``ca`` does not."""
        self.assertEqual(P.fate("rođen 1920, ubi jen u logoru 1942")[0],
                         "ubijen")
        self.assertEqual(P.fate("rođen 1920, ubi ca mu je bio nepoznat"),
                         (None, "not-stated"))

    def test_a_short_fragment_is_never_joined(self):
        """A one- or two-letter fragment is far likelier to be a word --
        ``u``, ``je``, ``na`` -- than half a verb, and joining one would
        manufacture ``u`` + ``bio`` into ``ubio`` and issue a man a death out
        of a preposition.  Three is where the corpus puts the boundary: at
        three the shortest real breaks are reached and nothing spurious is,
        while four would refuse 83 of them for no measured gain."""
        self.assertEqual(P._JOIN_MIN_HEAD, 3)
        self.assertEqual(P.fate("rođen 1921, u bio je odredu do kraja rata"),
                         (None, "not-stated"))
        self.assertEqual(P.fate("rođen 1921, je dan od organizatora ustanka"),
                         (None, "not-stated"))

    def test_the_join_cannot_overrule_a_verb_that_is_whole(self):
        """It is tried only where the token itself does not match, so a verb
        the book printed whole is read as printed and the tokens behind it are
        never glued onto it."""
        self.assertEqual(P.fate("poginuo je kod Bihaća 1943")[0], "poginuo")
        self.assertEqual(P.fate("umro od tifusa 1943")[0], "umro")

    def test_the_offset_moves_with_the_verb(self):
        """:func:`death_year` reads off :func:`_read_fate`'s offset, so a verb
        found by joining has to report where the *first* fragment stands, not
        where the second does -- otherwise the year would be read from inside
        the verb."""
        text = "стрељ али га Немци у Краљеву октобра 1941."
        found, how, at = P._read_fate(text)
        self.assertEqual((found, how), ("streljan", "stated"))
        self.assertTrue(text[at:].startswith("стрељ"))


class TheDeathYear(unittest.TestCase):
    """The eighth field, and the return to the chain.

    Every field before this one either stood in a position an earlier field
    had settled, or was licensed to be scanned for by a closed vocabulary.  A
    year has no vocabulary -- ``1942`` looks exactly like ``1942`` whatever it
    means -- so it goes back on the chain, and is read off one of three
    positions something else has already fixed: the second year of a span, the
    second year of an unlabeled pair, or the first year standing after the
    verb that says the person died.

    Shipped over 143,590 entries: **68,712 stated (47.9%)**, 46,896 comparable
    with the independent parse and **46,752 agreeing (99.69%)** on the strict
    key, 96.15% of 50,667 on the loose one.
    """

    def test_the_span_gives_its_second_year(self):
        """``1910--1944`` is a life, and which year is which is arithmetic,
        not a rule.  The birth reader already takes the first."""
        self.assertEqual(P.death_year("Dobindol 1910—1944", "range"),
                         (1944, "range"))
        self.assertEqual(P.birth_year("Dobindol 1910—1944"), (1910, "range"))

    def test_the_pair_gives_its_second_year(self):
        """The same arithmetic without the dash, and it is taken only because
        the birth reader has already found that this entry states exactly two
        years, ascending, neither of them labeled.  ``born_as`` carries that
        finding in rather than the pair being re-derived here, so there is one
        opinion about the entry and not two."""
        printed = "Радоје 1928. Подгорица 1944. Приштина"
        year, how = P.birth_year(printed)
        self.assertEqual((year, how), (1928, "pair"))
        self.assertEqual(P.death_year(printed, how), (1944, "pair"))
        # Told nothing, the same text yields nothing: the reading is the
        # birth reader's, not this function's.
        self.assertEqual(P.death_year(printed, "none"), (None, "none"))

    def test_the_verb_settles_where_the_year_is(self):
        self.assertEqual(
            P.death_year("rođen 1921. u Potkuli, borac, poginuo 1943",
                         "rodjen"), (1943, "fate"))
        self.assertEqual(P.death_year("погинуо 1943. код Бихаћа", "none"),
                         (1943, "fate"))

    def test_a_year_before_the_verb_is_not_read(self):
        """In these books the year standing before the verb is the year the
        man joined.  Letting the verb reach backward as well as forward was
        measured: it reaches 4,406 more entries and buys 70 more agreements,
        and drops the field from 99.69% to 97.87%."""
        self.assertEqual(P.death_year("u NOB od 1942, borac, poginuo", "none"),
                         (None, "none"))

    def test_nothing_is_scanned_for(self):
        """The gate's finding, and the reason the chain is kept.  Scanning for
        the last war year in the entry reaches 78.3% of the corpus at 97.14%
        agreement, which looks better than these rules' 47.9% and is not:
        ablated to the 43,673 entries it alone reaches, that scan agrees
        **78.06%**, because a joining date is a war year too.  Both entries
        below print one, and both are left empty."""
        for printed in ("Rudo, BiH, Musliman, u NOB i brigadi od 21. XII 1941, borac",
                        "borac 1. čete, rođen 1921, Suvaja, u NOB od 1943"):
            self.assertEqual(P.death_year(printed, P.birth_year(printed)[1]),
                             (None, "none"))

    def test_the_window_is_the_war_and_its_cost_is_published(self):
        """A death year here means a death in the war.  The independent parse
        records 2,323 years outside 1941--1945 -- 3.0% of the 77,159 it states
        -- a tail of survivors dying afterward, which these combat and camp
        rolls do not print.  Opening the window to 1946 reaches 121 more
        entries and buys 53 more agreements, for a bound that would then mean
        nothing."""
        self.assertEqual((P._DIED_EARLIEST, P._DIED_LATEST), (1941, 1945))
        self.assertEqual(P.death_year("poginuo 1946.", "none"), (None, "none"))
        self.assertEqual(P.death_year("poginuo 1945.", "none"), (1945, "fate"))

    def test_the_verb_carries_its_own_position(self):
        """:func:`P._read_fate` is to :func:`P.fate` what :func:`P._read_year`
        is to :func:`P.birth_year`: the same reading, plus where it stands.
        One function owns the offset so that two cannot disagree about it."""
        found, how, at = P._read_fate("rođen 1921, borac, poginuo 1943")
        self.assertEqual((found, how), P.fate("rođen 1921, borac, poginuo 1943"))
        self.assertEqual("rođen 1921, borac, poginuo 1943"[at:], "poginuo 1943")
        self.assertEqual(P._read_fate("rođen 1921, Srbin")[2], -1)

    def test_the_pair_reading_is_marked_as_inferred(self):
        """The distinction ``birth_year_inferred`` draws, drawn again: a span
        or a verb is the book dating the death, a bare pair is this module
        working it out.  22,323 rows carry the flag.  It is a statement about
        provenance and not about quality -- the inferred rows in fact agree
        99.98%, against 99.54% for the stated ones."""
        self.assertEqual(P._DIED_STATED, ("range", "fate", "dagger"))
        inferred = P.parse_entry(
            {"text": "Пејић Марко 1929. Пожега 1944. Приштина", "index": 1},
            roster("112"), None, P._SENTENCE)
        self.assertEqual(inferred.death_year, 1944)
        self.assertIn("death_year_inferred", inferred.flags)
        stated = P.parse_entry(
            {"text": "Пејић Марко, рођен 1921, Пожега, погинуо 1943", "index": 2},
            roster("112"), None, P._SENTENCE)
        self.assertEqual(stated.death_year, 1943)
        self.assertNotIn("death_year_inferred", stated.flags)

    def test_a_book_that_dates_no_death_is_left_empty(self):
        self.assertEqual(P.death_year("rođen 1921, Srbin, komandir voda",
                                      "rodjen"), (None, "none"))
        self.assertEqual(P.death_year("", "none"), (None, "none"))

    def test_the_column_reaches_the_row(self):
        row = P.parse_entry(
            {"text": "Пејић Марко, рођен 1921, Пожега, борац, погинуо 1943",
             "index": 1}, roster("112"), None, P._SENTENCE)
        self.assertEqual(row.death_year, 1943)
        self.assertEqual(row.birth_year, 1921)
        self.assertIn("death_year", P.FIELDS)


class TheDeathPlace(unittest.TestCase):
    """The ninth field, read narrowly on purpose.

    This is the field the project's central question rests on -- whether two
    lists put the same person in the same place -- so the asymmetry rule bites
    hardest here: a wrong value is not a blemish on a percentage, it is this
    module putting a named person somewhere their book never put them.  Exactly
    one construction is read, the cell standing behind a death year the span or
    the pair has already settled, and four wider rules reaching up to three
    times as far were built, measured and refused.

    Shipped over 143,590 entries: **16,620 stated (11.6%)**, 14,293 comparable
    and **13,690 agreeing (95.78%)** on the strict key, 86.74% of 15,532 on the
    loose one.  Of the comparisons, **1.79%** name a place different from the
    independent parse's; the rest of the disagreement is an abbreviation that
    parse expanded or an inflection this project's normalizer did not undo.
    """

    def test_the_pair_settles_where_the_place_is(self):
        """Nothing is searched for.  The birth reader found two years; the
        death reader took the second; this reader takes what the book printed
        behind it.  Three fields, one position, no opinion of its own."""
        printed = "Пљевља 1920. Пљевља 1943. Сутјеска"
        year, how = P.birth_year(printed)
        self.assertEqual((year, how), (1920, "pair"))
        self.assertEqual(P.death_year(printed, how), (1943, "pair"))
        self.assertEqual(P.death_place(printed, how), ("Сутјеска", "Sutjeska"))
        # Told nothing, the same text yields nothing: the anchor is the birth
        # reader's finding and not this function's.
        self.assertEqual(P.death_place(printed, "none"), (None, None))

    def test_the_span_settles_it_too(self):
        self.assertEqual(P.death_place("Dobindol 1910—1944, Kordun, borac",
                                       "range"), ("Kordun", "Kordun"))

    def test_the_fate_read_year_is_not_an_anchor(self):
        """The chain is only as good as the anchor.  A span or a pair ends a
        clause, so what follows is the next thing the book had to say; the
        year the fate verb finds stands mid-sentence, and what follows *it* is
        the rest of the sentence.  Measured on its own reach that extension
        agrees **49.54%**, returning things like ``Raduša u bica za ranjenika
        na Neretva``.  Refused, and the refusal is a data constant."""
        self.assertEqual(P._DIED_ANCHORS, ("range", "pair"))
        printed = "rođen 1921, borac, poginuo 1943. u borbi kod Foče"
        self.assertEqual(P.death_year(printed, "rodjen"), (1943, "fate"))
        self.assertEqual(P.death_place(printed, "rodjen"), (None, None))

    def test_a_preposition_behind_the_year_is_refused_not_read(self):
        """The one place in the module where recognizing a construction means
        declining to read the entry.  Reading past it reaches 458 more entries
        at **53.28%**, of which **17.62%** name a different place -- by far the
        worst rate measured anywhere here.  Dropping it costs 130 agreements
        and avoids 43 assertions about where a person died, which is the
        asymmetry rule deciding against the absolute-agreement rule it
        outranks."""
        self.assertEqual(P.death_place("Пљевља 1920. Пљевља 1943. у Сутјесци",
                                       "pair"), (None, None))
        self.assertEqual(P.death_place("Bar 1920. Bar 1943. kod Sutjeske",
                                       "pair"), (None, None))

    def test_the_verbs_clause_is_refused(self):
        """The widest rule built, and the one hardest to give up: scan the
        fate verb's clause for a preposition, guarded so a value is read only
        where every place-shaped phrase in it folds to one place.  The guard is
        real -- 66.95% to 75.16%, different-place errors 3,399 to 996 -- and
        the arm still fails, agreeing **75.08%** on the 20.2% of entries it
        alone reaches against this rule's 2.04% different-place rate.  Nothing
        in this parser has shipped below 93%.  Tightening it to the preposition
        *immediately* after the verb, the obvious repair, is worse still at
        **64.71%**, because what stands there is ``u borbi``, ``u napadu``,
        ``u logoru``."""
        self.assertEqual(
            P.death_place("Ристић Јово, борац, погинуо у борби код Фоче",
                          "none"), (None, None))

    def test_a_place_is_a_proper_noun(self):
        """Without the capital the cell behind the year is read wherever the
        book put prose there: agreement 95.78% to 93.56%, and the
        different-place rate doubles, 1.79% to 3.67%."""
        self.assertTrue(P._opens_a_place("Sutjeska"))
        self.assertTrue(P._opens_a_place("Сутјеска"))
        self.assertFalse(P._opens_a_place("borac"))
        self.assertEqual(P.death_place("Šid 1922. Šid 1943. borac u odredu",
                                       "pair"), (None, None))

    def test_the_value_is_not_un_inflected(self):
        """``birth_place_nom`` runs ``scnorm.place_to_nominative`` because a
        preposition put its cell in the locative.  Here the preposition is the
        one construction refused, so what stands behind the year is already
        nominative and declining it again could only damage it."""
        printed, comparable = P.death_place("Bar 1920. Bar 1943. Sinj", "pair")
        self.assertEqual((printed, comparable), ("Sinj", "Sinj"))

    def test_the_column_reaches_the_row(self):
        row = P.parse_entry(
            {"text": "Пејић Марко 1920. Пожега 1944. Приштина", "index": 1},
            roster("112"), None, P._SENTENCE)
        self.assertEqual(row.death_year, 1944)
        self.assertEqual(row.death_place, "Приштина")
        self.assertEqual(row.death_place_nom, "Priština")
        self.assertIn("death_place", P.FIELDS)
        self.assertIn("death_place_nom", P.FIELDS)

    def test_a_book_that_names_no_death_place_is_left_empty(self):
        self.assertEqual(P.death_place("rođen 1921, Srbin, komandir voda",
                                       "rodjen"), (None, None))
        self.assertEqual(P.death_place("", "none"), (None, None))


class TheUnit(unittest.TestCase):
    """The tenth field, and the one this stage once refused, wrongly.

    The refusal is recorded, corrected, in
    :meth:`TheFate.test_the_unit_was_refused_here_for_a_reason_that_was_wrong`.
    What is read now is deliberately narrow: a cell that IS a unit and nothing
    else -- an ordinal, a word out of a closed set of unit nouns, and the end
    of the cell.  The closed vocabulary is the same license the nationality,
    the rank and the fate rest on.

    Two of the three guards below exist because the unguarded rule was measured
    and actually fabricated: they are not prudence, they are repairs.
    """

    def test_the_book_that_prints_the_battalion_as_a_field(self):
        self.assertEqual(
            P.unit("1925, Maglajani, u NOB od 1942, III bataljon, borac"),
            "III bataljon")
        self.assertEqual(P.unit("1923. Пелев Бријег 1944. VIII бригади"),
                         "VIII бригади")

    def test_a_conjunction_is_not_a_roman_one(self):
        """The first fabrication, and the sharpest.  Lower-case ``i`` is the
        commonest word in the language: ``u NOB, i brigadi od 1943`` is "and in
        the brigade from 1943".  Read case-insensitively it becomes a first
        brigade -- a unit conjured out of the word "and" -- which it did in
        seven entries of roster 394 and two of bs.  This is the fate reader's
        ``u`` + ``bio`` in another field."""
        self.assertIsNone(
            P.unit("rođ. 1928, Rajinovci, Bihać, u NOB od 1942, i brigadi od 1943"))
        self.assertEqual(P.unit("1917, u NOB, I bataljon"), "I bataljon")

    def test_the_ordinal_is_a_token_not_a_prefix(self):
        """The second fabrication: ``Ibataljona`` is a damaged ``bataljona``,
        not a first battalion."""
        self.assertIsNone(P.unit("borac 2. Ibataljona, rođen 1916"))

    def test_a_sentence_is_not_a_field(self):
        """The cell must be the unit and stop there.  Allowing a tail would
        gain 31 reads in 143,590 and let this in."""
        self.assertIsNone(
            P.unit("rođen 1925, 1 divizije gdje dočekuje kraj rata kao pomoćnik"))

    def test_the_books_own_words_are_kept(self):
        """One column, and ``I bataljon`` rather than the ``I`` the independent
        parse normalizes to.  Stripping the noun to match it would be an
        editorial act -- the ``vodni delegat`` / ``delegat`` decision again,
        where the qualifier is part of what the book said."""
        self.assertEqual(P.unit("u NOB od 1942, I bataljon, borac"),
                         "I bataljon")

    def test_a_full_stop_after_the_ordinal_is_a_known_limit(self):
        """Stated rather than worked around.  The cell splitter treats a full
        stop as a boundary, as it must, so ``2. bataljon`` has already been cut
        in two.  Those entries read as stating no unit -- the failing direction,
        which costs rather than invents."""
        self.assertIsNone(P.unit("u NOB od 15. 4. 1942, 2. bataljon"))
        self.assertEqual(P.unit("u NOB od 1941, 2 bataljon, zamjenik"),
                         "2 bataljon")

    def test_a_book_that_names_no_unit_is_left_empty(self):
        self.assertIsNone(P.unit("rođen 1921, Srbin, komandir voda"))
        self.assertIsNone(P.unit(""))

    def test_the_column_reaches_the_row(self):
        row = P.parse_entry(
            {"text": "Пејић Марко, рођен 1921, Пожега, VIII бригади, борац",
             "index": 1}, roster("112"), None, P._SENTENCE)
        self.assertEqual(row.unit, "VIII бригади")


class TheFlagsAreTheStagesOwnConfidence(unittest.TestCase):
    """What the flags are for, stated where it can be checked.

    Measured across all 143,590 entries against the independent parse of the
    same scans, rows this stage flags nothing on agree 92.4% of the time and
    rows it flags something on agree far less -- 66.5% for a name of more
    tokens than the rule expects, under 7% for the flags that say the head was
    not read at all.  The flags are therefore usable as a filter downstream,
    and that is the whole reason a doubtful row is kept and marked rather than
    dropped or silently repaired.
    """

    def test_a_name_read_cleanly_raises_nothing(self):
        """The contrast the figures above are a contrast *with*.

        Fifty-seven percent of the corpus comes out of this stage with an
        empty flags column, and that column is worth reading only because it is
        empty when there was nothing to say.  A stage that flagged every row
        would report the same 100% of doubt as a stage that flagged none.
        """
        row = P.parse_entry({"text": "Bakota I. Frane, rođen 1921.", "index": 1},
                            roster("382"), None, P._SENTENCE)
        self.assertEqual(row.flags, "")
        self.assertEqual((row.surname, row.given_name), ("Bakota", "Frane"))

    def test_a_reversed_name_is_flagged_by_the_name_the_corpus_already_uses(self):
        """``name_order_reversed`` is not a name invented for these books.

        It is what :mod:`sources.miletic` lists among the flags that mark a
        field the parser *inferred* rather than read, and reversing roster
        803's two columns is exactly that kind of statement -- taken from the
        book's convention rather than from the tokens.  Reusing the name means
        the two corpora's inferred fields can be counted together and filtered
        by one rule; inventing a synonym would leave 940 znaci rows looking
        like read evidence to every consumer downstream.
        """
        out = P.split_name("STIPE ZORIĆ", P.GRAMMARS["803"])
        self.assertIn("name_order_reversed", out["flags"])
        self.assertIn("name_order_reversed", miletic.INFERRED_FLAGS)


if __name__ == "__main__":                                  # pragma: no cover
    unittest.main()
