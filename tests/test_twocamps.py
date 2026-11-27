# -*- coding: utf-8 -*-
"""A title that names two camps is not allowed to name one.

The Mileti\u0107 roster line never says where the person died.  What said so was the
document's *title*, matched against :data:`linkkit.tables.CAMPS` and written into
every record on the list -- a statement about the document, repeated, and treated
as such everywhere in this package.

For most documents that is defensible.  For thirteen it was not, because their
titles name more than one camp and the parser resolved the ambiguity by testing
patterns in order and keeping the first that hit.  "Spisak od 50 \u017eena upu\u0107enih iz
koncentracionog logora Stara Gradi\u0161ka u logor Jasenovac" is a transfer *to*
Jasenovac and all 48 of its people were recorded as having died at Stara
Gradi\u0161ka.  The defense offered at the time was that the value is a camp either
way, which is true of the string and false of the assertion: the record went on
to say, of a named woman, that she died at a particular place, on the strength of
which regular expression happened to be listed first.

Choosing correctly is not on offer either.  It would mean reading the document
and deciding which of the camps it places each person in, and that is the
adjudication this study declines to perform for anybody.  So the canonical
``death_place`` is left empty and every name is carried in ``extra`` instead:
the document's actual statement, which is about a complex of camps, kept
whole rather than halved by a coin toss.

Fourteen further documents are reached through the fallback, where a document
whose own title names no camp inherits the heading of the volume chapter it
sits under and three of those chapter headings name two camps.  That is the
weakest of the three kinds of evidence -- an editor's heading over a chapter,
not even over the one list -- so whatever disqualifies a two-camp title
disqualifies it the more.  Twenty-seven documents and 1,311 records in all,
twenty-six of them naming two camps and one -- volume III's prilog-001 --
naming three.
"""

from __future__ import annotations

import unittest

from analysis import validate_parse
from linkkit import tables
from sources import miletic

#: Four of the thirteen, quoted from ``document_title`` in the export.
#: Abridged only where the title runs past the point being made.
TWO_CAMP_TITLES = [
    "Nalog da se u logor Jasenovac - Stara Gradi\u0161ka uputi 17 Jevreja",
    "Spisak lica koja su ostala u logorima Jasenovac i Stara Gradi\u0161ka",
    "Spisak od 50 \u017eena upu\u0107enih iz koncentracionog logora Stara Gradi\u0161ka "
    "u logor Jasenovac",
    "Spisak od 42 lica iz op\u0161tine Derventa koji su ubijeni u koncentracionom "
    "logoru Jasenovac - Stara Gradi\u0161ka",
]

#: And titles that name exactly one, which must go on working unchanged.
ONE_CAMP_TITLES = [
    ("Spisak logora\u0161a koncentracionog logora Jasenovac", "Jasenovac"),
    ("Spisak \u017eena u logoru Stara Gradi\u0161ka", "Stara Gradi\u0161ka"),
    ("Spisak ubijenih u logoru Jadovno", "Gospi\u0107\u2013Jadovno"),
    ("Spisak djece iz logora Loborgrad", "Loborgrad"),
]


class TheTitleIsAskedWhatItSays(unittest.TestCase):
    """:func:`linkkit.tables.camps_from_title` reports, it does not choose."""

    def test_both_names_are_returned(self):
        for title in TWO_CAMP_TITLES:
            with self.subTest(title=title[:40]):
                self.assertEqual(sorted(tables.camps_from_title(title)),
                                 ["Jasenovac", "Stara Gradi\u0161ka"])

    def test_a_third_camp_is_returned_too(self):
        """prilog-001 names Gospi\u0107 as well, and the count is not capped at two."""
        named = tables.camps_from_title(
            "Spisak od 278 logora\u0161a sela Kukunjevci koji su ubijeni u "
            "koncentracionom logoru Gospi\u0107 - Jasenovac - Stara Gradi\u0161ka")
        self.assertEqual(len(named), 3)

    def test_one_camp_gives_one_name(self):
        for title, expected in ONE_CAMP_TITLES:
            with self.subTest(title=title[:40]):
                self.assertEqual(tables.camps_from_title(title), [expected])

    def test_no_camp_gives_nothing(self):
        self.assertEqual(tables.camps_from_title(
            "Spisak \u017ertava fa\u0161isti\u010dkog terora iz mesta Ada\u0161evaca"), [])


class ThePersonIsToldOnlyWhatTheTitleSettles(unittest.TestCase):
    """:func:`linkkit.tables.camp_from_title` is what reaches a record."""

    def test_a_two_camp_title_settles_nothing(self):
        for title in TWO_CAMP_TITLES:
            with self.subTest(title=title[:40]):
                self.assertIsNone(tables.camp_from_title(title))

    def test_a_one_camp_title_still_settles_it(self):
        for title, expected in ONE_CAMP_TITLES:
            with self.subTest(title=title[:40]):
                self.assertEqual(tables.camp_from_title(title), expected)

    def test_the_two_absences_are_not_distinguished(self):
        """Naming nothing and naming two are one answer here, deliberately.

        The parser does the same thing in both cases -- writes no camp -- and a
        caller that needs to tell them apart is asking about the *document*, so
        it should ask :func:`camps_from_title`, which returns the names.
        """
        self.assertIsNone(tables.camp_from_title("Dopis Ravnateljstva"))
        self.assertIsNone(tables.camp_from_title(TWO_CAMP_TITLES[0]))


#: Miletić's chapter headings, quoted, all three that name more than one camp.
TWO_CAMP_CHAPTERS = [
    "GLAVA DRUGA: NAJMASOVNIJA LIKVIDACIJA LJUDI, \u017dENA I DECE U "
    "KONCENTRACIONOM LOGORU JASENOVAC - STARA GRADI\u0160KA IZVR\u0160ENA SU U 1942. "
    "GODINI",
    "GLAVA PRVA: USTA\u0160E OZAKONJUJU I SPROVODE MASOVNI ZLO\u010cIN U "
    "KONCENTRACIONOM LOGORU GOSPI\u0106-JASENOVAC 1941. GODINE",
    "GLAVA \u0160ESTA: PRILOZI: ZEMALJSKA KOMISIJA ZA UTVR\u0110IVANJE ZLO\u010cINA I "
    "NJIHOVIH POMAGA\u010cA O KONCENTRACIONOM LOGORU JASENOVAC - STARA "
    "GRADI\u0160KA; VLADKO MA\u010cEK I RATNI ZLO\u010cINCI O LOGORU",
]


class TheChapterHeadingIsWeakerStill(unittest.TestCase):
    """The same test applied one level further out, and for a stronger reason.

    A document that names no camp of its own inherits the heading of the volume
    chapter it is printed in.  That heading is Miletić's, it covers dozens of
    documents, and it is therefore even further from being testimony about any
    one person than a two-camp title is.  Fourteen documents and 578 records
    reach the fallback this way.
    """

    def test_a_two_camp_chapter_settles_nothing_either(self):
        for chapter in TWO_CAMP_CHAPTERS:
            with self.subTest(chapter=chapter[:40]):
                self.assertIsNone(tables.camp_from_title(chapter))
                self.assertEqual(len(tables.camps_from_title(chapter)), 2)


class TheRecordCarriesTheComplexNotOneCamp(unittest.TestCase):
    """What a consumer of the canonical record sees."""

    def test_the_canonical_death_place_is_left_empty(self):
        rec = miletic.to_record({"record_id": "1", "surname": "Adler",
                                 "camp": "",
                                 "camps_named": "Jasenovac; Stara Gradi\u0161ka",
                                 "flags": ""})
        self.assertEqual(rec["death_place"], "")

    def test_both_names_survive_in_extra(self):
        rec = miletic.to_record({"record_id": "2", "surname": "Adler",
                                 "camp": "",
                                 "camps_named": "Jasenovac; Stara Gradi\u0161ka",
                                 "flags": ""})
        self.assertEqual(rec["extra"]["camps_named"],
                         "Jasenovac; Stara Gradi\u0161ka")

    def test_a_single_camp_document_is_unaffected(self):
        """The ordinary case, which this change must leave exactly alone."""
        rec = miletic.to_record({"record_id": "3", "surname": "Adler",
                                 "camp": "Jasenovac",
                                 "camps_named": "Jasenovac", "flags": ""})
        self.assertEqual(rec["death_place"], "Jasenovac")
        self.assertEqual(rec["extra"]["camps_named"], "Jasenovac")


class TheSizeOfTheWithholdingIsCounted(unittest.TestCase):
    """:func:`analysis.validate_parse.camps_not_settled`.

    The paper quotes how much of the roster this leaves empty.  A number
    quoted from a hand count off the export goes stale silently -- this one
    did, twice -- so it is computed by a run and lands in the statistics file
    where ``checknums.py`` can see it.
    """

    @staticmethod
    def _rec(volume, doc, named):
        return {"extra": {"volume": volume, "document_key": doc,
                          "camps_named": named}}

    def test_only_multi_camp_records_are_counted(self):
        got = validate_parse.camps_not_settled([
            self._rec("I", "main-090", "Stara Gradi\u0161ka; Jasenovac"),
            self._rec("I", "main-090", "Stara Gradi\u0161ka; Jasenovac"),
            self._rec("I", "main-091", "Jasenovac"),
            self._rec("I", "main-092", ""),
        ])
        self.assertEqual(got["documents"], 1)
        self.assertEqual(got["records"], 2)

    def test_three_named_camps_are_reported_apart_from_two(self):
        got = validate_parse.camps_not_settled([
            self._rec("III", "prilog-001",
                      "Stara Gradi\u0161ka; Jasenovac; Gospi\u0107\u2013Jadovno"),
            self._rec("I", "main-090", "Stara Gradi\u0161ka; Jasenovac"),
        ])
        self.assertEqual(got["documents_by_camps_named"], {"2": 1, "3": 1})
        self.assertEqual(got["records_by_camps_named"], {"2": 1, "3": 1})

    def test_document_keys_are_counted_within_their_volume(self):
        """``main-090`` exists in more than one volume and they are not one
        document."""
        got = validate_parse.camps_not_settled([
            self._rec("I", "main-090", "Stara Gradi\u0161ka; Jasenovac"),
            self._rec("III", "main-090", "Stara Gradi\u0161ka; Jasenovac"),
        ])
        self.assertEqual(got["documents"], 2)


if __name__ == "__main__":
    unittest.main()
