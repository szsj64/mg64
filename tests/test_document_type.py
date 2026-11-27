# -*- coding: utf-8 -*-
"""What kind of document a roster record came out of.

The Miletic corpus is entered in the paper's first table as one thing --
"wartime documents", 13,270 records -- and a fifth of it was drawn up for a
purpose other than recording who was held or who died: workshop rosters, a
dental clinic's day-book, lists for exchange with the partisans.
:func:`linkkit.tables.type_from_title` names those from the document's own
editorial title, and :func:`sources.miletic.to_record` carries the name onto
every record of the list.  Nothing is dropped and no fate is touched; the whole
of the change is that the count now exists.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import unittest
from types import SimpleNamespace

from linkkit import listparse, tables
from sources import miletic


class TheTitlesTheCorpusActuallyPrints(unittest.TestCase):
    """One real title per kind, quoted from the volume it appears in."""

    def test_an_exchange_list(self):
        self.assertEqual(tables.type_from_title(
            "Spisak za razmenu 50 logora\u0161a iz logora Stara Gradi\u0161ka"),
            "exchange list")

    def test_a_report_that_an_exchange_happened_is_still_an_exchange_list(self):
        """Two of the eight are reports rather than lists, and the reason to
        type them the same way is the reason the type exists: a person named
        in either may have left the camp alive."""
        self.assertEqual(tables.type_from_title(
            "Izve\u0161taj da je izvr\u0161ena razmena u Pisarovini"),
            "exchange list")

    def test_a_tailors_roster(self):
        self.assertEqual(tables.type_from_title(
            "Spisak od 113 logora\u0161a kroja\u010da u koncentracionom "
            "logoru Jasenovac"), "work-detail roster")

    def test_the_one_work_detail_that_is_not_a_tailors_roster(self):
        self.assertEqual(tables.type_from_title(
            "Potvrda da je usta\u0161ka stra\u017ea primila na rad u Mlakoj "
            "10 logora\u0161a"), "work-detail roster")

    def test_the_dental_day_book(self):
        self.assertEqual(tables.type_from_title(
            "Deo knjige zubne ambulante koncentracionog logora Stara "
            "Gradi\u0161ka"), "infirmary day-book")

    def test_both_wordings_of_a_sentence_running_out(self):
        """The two documents word it differently and the second is hyphenated
        across a printed line break, so a pattern built on the participle would
        catch one of them and a pattern built on the noun would catch neither.
        """
        for title in (
                "Spisak logora\u0161ica logora Stara Gradi\u0161ka kojima je "
                "za mesec-dva isticalo izdr\u017eavanje kazne u logoru",
                "Spisak logora\u0161ica logora Stara Gradi\u0161ka kojima je "
                "istekao rok izdr-\u017eavanja kazne u logoru"):
            with self.subTest(title=title[:60]):
                self.assertEqual(tables.type_from_title(title),
                                 "list of sentences expiring")

    def test_the_exhumation_report(self):
        self.assertEqual(tables.type_from_title(
            "Saop\u0161tenje o iskopavanju 528 pobijenih logora\u0161a od "
            "kojih 114 identifikovanih u koncentracionom logoru Stara "
            "Gradi\u0161ka"), "exhumation report")


class TheCommonCaseIsNoTypeAtAll(unittest.TestCase):
    """Seventy-five of the ninety-eight, and why the value is optional.

    A transport list, a camp roll and an execution list are what the corpus is
    mostly made of, and typing them would be inventing a vocabulary for the
    ordinary case in order to make the table look complete.
    """

    def test_a_transport_list(self):
        self.assertIsNone(tables.type_from_title(
            "Spisak od 3.205 logora\u0161a koncentracionog logora Jasenovac"))

    def test_a_list_of_the_killed(self):
        self.assertIsNone(tables.type_from_title(
            "Spisak od 201 lica iz sela Pau\u010dja koji su ubijeni u "
            "koncentracionom logoru Jasenovac"))

    def test_an_empty_title(self):
        self.assertIsNone(tables.type_from_title(""))
        self.assertIsNone(tables.type_from_title(None))


class TheRuleDoesNotDependOnOneReadingOfTheScan(unittest.TestCase):
    """The parser's standing constraint: a better OCR of the same page must
    still match.  Only one of the five patterns has a diacritic in it, and it
    accepts the flattened spelling."""

    def test_the_tailors_roster_without_its_diacritic(self):
        self.assertEqual(tables.type_from_title(
            "Spisak od 113 logorasa krojaca u koncentracionom logoru "
            "Jasenovac"), "work-detail roster")


class NoVocabularyEntryIsDeadAndNoDocumentIsTypedTwice(unittest.TestCase):
    """Two properties the table claims about itself, checked rather than
    asserted.  The first is the objection
    :func:`analysis.dq_audit.fate_vocabulary_reach` exists to raise about the
    fate lists; the second is what makes first-match-wins safe to rely on.
    """

    #: One title per document type that the corpus really contains, which is
    #: the smallest corpus that can demonstrate both properties.
    TITLES = (
        "Spisak za razmenu 50 logora\u0161a iz logora Stara Gradi\u0161ka",
        "Spisak od 49 logora\u0161a kroja\u010dnice u koncentracionom logoru "
        "Jasenovac",
        "Spisak od 56 logora\u0161a iz II radionice u koncentracionom logoru "
        "Jasenovac",
        "Deo knjige zubne ambulante koncentracionog logora Stara Gradi\u0161ka",
        "Spisak logora\u0161ica logora Stara Gradi\u0161ka kojima je istekao "
        "rok izdr-\u017eavanja kazne u logoru",
        "Saop\u0161tenje o iskopavanju 528 pobijenih logora\u0161a",
    )

    def test_every_pattern_is_reached_by_some_real_title(self):
        reached = {name for rx, name in tables.DOCUMENT_TYPES
                   if any(rx.search(t) for t in self.TITLES)}
        self.assertEqual(reached, {name for _rx, name in tables.DOCUMENT_TYPES})

    def test_no_title_matches_two_patterns(self):
        for title in self.TITLES:
            with self.subTest(title=title[:50]):
                self.assertEqual(
                    [name for rx, name in tables.DOCUMENT_TYPES
                     if rx.search(title)][1:], [])


class WhatReachesTheRecord(unittest.TestCase):
    """:func:`sources.miletic.to_record`."""

    def _extra(self, title):
        return miletic.to_record({"record_id": "knjiga3/main-154/L1.0",
                                  "document_title": title})["extra"]

    def test_the_type_travels_with_every_record_of_the_list(self):
        extra = self._extra("Deo knjige zubne ambulante koncentracionog "
                            "logora Stara Gradi\u0161ka")
        self.assertEqual(extra["document_type"], "infirmary day-book")

    def test_an_ordinary_list_carries_an_empty_string_not_a_none(self):
        """Every other value in ``extra`` is a string, and a lone ``None``
        among them would have to be special-cased by anything reading the
        table."""
        extra = self._extra("Spisak od 3.205 logora\u0161a koncentracionog "
                            "logora Jasenovac")
        self.assertEqual(extra["document_type"], "")

    def test_a_row_with_no_title_at_all(self):
        self.assertEqual(
            miletic.to_record({"record_id": "x"})["extra"]["document_type"], "")


class TheDayBookHasNoOccupationColumn(unittest.TestCase):
    """Where the type stops being a count and starts deciding a field.

    Volume I's Br. 154 is the dental clinic of Stara Gradi\u0161ka.  Beside each
    name it prints the patient's camp status or military rank and then the
    procedure performed, and :func:`linkkit.tables.cell_type` filed both under
    ``occupation`` because that is where a lower-case cell it cannot otherwise
    place ends up.  822 of the document's 826 people were exported with a trade
    the page does not give them; eighty-five of them were *zatoc. pregl.*

    The parser now withholds the field on this kind of document, and the test
    of "this kind" is the edition's own title -- which is why the case belongs
    here rather than with the column typing.
    """

    #: Eight consecutive entries as the edition sets them, column gaps and all
    #: (the names are constructed; statuses and procedures are the page's).
    #: The gaps are what :func:`linkkit.tables.tokenize` reads, so a version of
    #: these lines with single spaces would not be seen as rows at all.
    LINES = [
        "6862   22.VI       zato\u010denik      Dr Hollender        plomba",
        "6863   \u00bb           \u00bb              Peros               pregled",
        "6864   \u00bb           \u00bb              Had\u017eiahmi\u0107 Nail     \u00bb",
        "6865   \u00bb           zastavnik      Djulbegi\u0107 Sejid    proba",
        "6866   \u00bb           du\u017enostnik    Mehani\u0107 Uzeir      \u010di\u0161\u0107enje",
        "6867   \u00bb           zato\u010d.         Dr Koritnik Ivo     le\u010denje",
        "6868   \u00bb           rojnik         Cvjetini\u0107 Ivan      \u00bb",
        "6869   \u00bb           zato\u010d.         Jelavi\u0107 Bla\u0161ko     pregled",
    ]

    DAY_BOOK = ("Deo knjige zubne ambulante koncentracionog logora Stara "
                "Gradi\u0161ka")

    def _parse(self, title):
        book = SimpleNamespace(id="knjiga1", volume="I")
        seg = SimpleNamespace(key="main-154", number="154", series="main",
                              chapter="", title=title, printed_page=1,
                              signature="Arhiv VII", start_pdf_page=1)
        recs, _ = listparse.parse_document(book, seg, self.LINES,
                                           [len(self.LINES)])
        return recs

    def test_no_patient_is_given_a_trade(self):
        people = self._parse(self.DAY_BOOK)
        self.assertTrue(people)
        for p in people:
            with self.subTest(name=p.surname):
                self.assertIsNone(p.occupation)

    def test_the_flag_says_the_column_was_read_and_rejected(self):
        """A cleared field is indistinguishable from a field the page never
        filled, so the reason has to travel with the record."""
        for p in self._parse(self.DAY_BOOK):
            with self.subTest(name=p.surname):
                self.assertIn("occupation_column_not_an_occupation", p.flags)

    def test_the_words_are_still_in_the_transcribed_line(self):
        """Withheld, not discarded.  This parse has no field for a camp status
        and none for a dental procedure, and inventing two for one document
        would be worse than leaving the words where a reader can find them."""
        first = self._parse(self.DAY_BOOK)[0]
        self.assertIn("plomba", first.row_raw)
        self.assertIn("zato", first.row_raw)

    def test_the_same_rows_under_any_other_title_keep_the_field(self):
        """What the rule is keyed on.  Nothing about these lines says the
        column is not a trade -- only the document they belong to does -- so
        the same rows read as an ordinary roster still state an occupation.
        Without this the test above would pass for the wrong reason."""
        people = self._parse("Spisak od 826 logora\u0161a")
        self.assertTrue(any(p.occupation for p in people))
        for p in people:
            self.assertNotIn("occupation_column_not_an_occupation", p.flags)

    def test_a_document_of_some_other_type_still_states_occupations(self):
        """The corpus case that would break if the rule were widened from the
        day-book to typed documents generally.  Br. 157 is an exchange list,
        and its occupation column really does print *ratar*, *kroja\u010d* and
        *zidar* -- 71 of them, which a rule keyed on "the title names a type"
        rather than on "the title names this type" would throw away."""
        people = self._parse("Spisak za razmenu 50 logora\u0161a iz logora "
                             "Stara Gradi\u0161ka")
        self.assertTrue(any(p.occupation for p in people))


if __name__ == "__main__":
    unittest.main()
