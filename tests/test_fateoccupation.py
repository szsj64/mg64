# -*- coding: utf-8 -*-
"""An uncaptioned column that states a death, and how far that reading goes.

Volume III's Prilog 16 is a village SUBNOR's list of the victims of fascist
terror from Ada\u0161evci, and it captions nothing.  Beside the first of its
hundred and fifty-six names it prints ``str.`` and ``u Jasen.`` in two columns,
and dittoes both down the page; forty-eight of the rows the parser reads carry
them.  ``cell_type`` files a lower-case cell it cannot otherwise place under
``occupation``, so those forty-eight were exported with a trade nobody has,
while the fate the document states -- the only thing the document states about
them besides the name -- was left empty.

Three separate things had to be right, and each has its own class below.

The **abbreviation** is not expanded.  ``str.`` is either *streljan* or
*stradao*, the page does not say which, and the difference is not idle: one is
in :data:`linkkit.fate.COMBAT_MARKERS` and the other is not, so a guess would
decide whether forty-eight people died in a camp or in the field.  What is
stored is the text as printed, and the vocabulary decides only what both
expansions agree on.

The **position of the death word** is what distinguishes a fate column from a
cell holding two things.  Prilog 2 prints ``trg- \u201e Umro u Splitu`` in the same
column: a shortened *trgovac*, a repeat mark, and then a death.  Refiling that
cell would record the death and destroy the trade, so the test is
:func:`linkkit.fate.opens_with_death` and not ``classify``.

The **silence** is what gets filled.  A document that states a fate of its own
keeps it; this fills an empty field and never overrules a full one.

Fixture entries are constructed: the repository quotes no real person's
record except the cases the paper itself names.
"""

from __future__ import annotations

import unittest
from types import SimpleNamespace

from linkkit import fate, listparse
from sources import miletic


def _parse(lines, title="Spisak \u017ertava fa\u0161isti\u010dkog terora"):
    """Run a whole document through the real parser and return its people.

    Whole-parser rather than a unit call on the branch, because what is being
    tested is that a cell reaches ``fate`` instead of ``occupation``, and the
    column typing that sends it to the wrong one in the first place happens
    several steps earlier.  ``book`` and ``segment`` are stood in for because
    the parser reads nothing from them but the labels it copies onto a record
    -- except the title, which one of the sibling branches does test, so it is
    a parameter here.
    """
    book = SimpleNamespace(id="knjiga3", volume="III")
    seg = SimpleNamespace(key="test", number="16", series="prilog", chapter="",
                          title=title, printed_page=694,
                          signature="", start_pdf_page=1)
    recs, _report = listparse.parse_document(book, seg, lines, [len(lines)])
    return recs


#: Prilog 16's layout, with constructed names: the phrase in full on the first row, repeat
#: marks under it, and rows the typist simply left blank.  The blanks are on the
#: page and are not an artifact of the scan -- they are quoted here so that a
#: reader of the test can see that the parser is not expected to fill them.
PRILOG_16 = [
    "               SPISAK",
    "  \u017dRTAVA FA\u0160ISTI\u010cKOG TERORA IZ MESTA ADA\u0160EVACA",
    " 1. Stefanovi\u0107 Ranko     str. u Jasen.",
    " 2. Stefanovi\u0107 \u017darko",
    " 3. Radulovi\u0107 Milan      \u201e         \u201e",
    " 4. Bjeli\u0107 Petar         \u201e         \u201e",
]


class TheColumnIsReadAsAFate(unittest.TestCase):
    """The forty-eight rows state a death, and the record now says so."""

    def test_the_printed_row_becomes_a_fate_and_not_an_occupation(self):
        recs = _parse(PRILOG_16)
        first = next(r for r in recs if r.surname == "Stefanovi\u0107"
                     and r.given_name == "Ranko")
        self.assertEqual(first.fate, "str. u Jasen.")
        self.assertFalse(first.occupation)

    def test_the_move_is_flagged(self):
        recs = _parse(PRILOG_16)
        first = next(r for r in recs if r.given_name == "Ranko")
        self.assertIn("fate_from_occupation_column", first.flags)

    def test_a_row_the_page_leaves_blank_gets_no_fate(self):
        """The typist skipped rows and the parser must skip them too.

        Nothing on the page says row 2 died at Jasenovac; the column beside the
        name is empty.  Filling it from the row above would be resolving a
        ditto that is not there, which is a different question and a different
        task.
        """
        recs = _parse(PRILOG_16)
        second = next(r for r in recs if r.given_name == "\u017darko")
        self.assertFalse(second.fate)
        self.assertNotIn("fate_from_occupation_column", second.flags)


class TheAbbreviationIsNotExpanded(unittest.TestCase):
    """What is stored is what is printed, and it classifies on what is agreed."""

    def test_the_stored_value_is_the_printed_text(self):
        recs = _parse(PRILOG_16)
        first = next(r for r in recs if r.given_name == "Ranko")
        self.assertEqual(first.fate, "str. u Jasen.")
        self.assertNotIn("streljan", first.fate)
        self.assertNotIn("stradao", first.fate)

    def test_it_classifies_as_a_death(self):
        self.assertEqual(fate.classify("str. u Jasen."), fate.DIED)

    def test_it_is_not_classified_as_a_death_in_the_field(self):
        """The reason the abbreviation is matched instead of expanded.

        *stradao* is a combat marker and *streljan* is not, so expanding the
        wrong way would move forty-eight camp deaths into the count
        :mod:`analysis.combat_deaths` reports.  Matching ``str. u jasen``
        itself asserts neither.
        """
        self.assertFalse(fate.is_combat("str. u Jasen."))
        self.assertTrue(fate.is_combat("stradao u Jasenovcu"))
        self.assertFalse(fate.is_combat("strijeljan u Jasenovcu"))


class ACellMayHoldTwoThings(unittest.TestCase):
    """A death after a trade is not a fate column."""

    def test_a_trade_running_into_a_death_is_left_alone(self):
        self.assertFalse(fate.opens_with_death("trg- \u201e Umro u Splitu"))

    def test_but_it_still_reads_as_a_death_when_asked_as_a_fate(self):
        """``classify`` and ``opens_with_death`` answer different questions.

        The first is asked of a value already known to be a fate and must say
        died; the second is asked of a cell whose field is in doubt and must
        say no.  If they ever agreed on this value the guard would be pointless.
        """
        self.assertEqual(fate.classify("trg- \u201e Umro u Splitu"), fate.DIED)

    def test_leading_punctuation_does_not_move_the_fate_to_second_place(self):
        """Debris from a rule or a half-read repeat mark is not a first field."""
        self.assertTrue(fate.opens_with_death(",, str. u Jasen."))
        self.assertTrue(fate.opens_with_death("  \u2014 ubijen"))

    def test_an_empty_cell_states_nothing(self):
        self.assertFalse(fate.opens_with_death(""))
        self.assertFalse(fate.opens_with_death("   ,, "))

    def test_a_survival_is_not_a_death(self):
        self.assertFalse(fate.opens_with_death("pre\u017eivio"))

    def test_a_trade_is_not_a_death(self):
        self.assertFalse(fate.opens_with_death("zemljoradnik"))


class TheAuditIsToldItWasTheParsersReading(unittest.TestCase):
    """The value is printed; which field it belongs to was inferred."""

    def test_the_flag_marks_the_record_as_inferred(self):
        self.assertIn("fate_from_occupation_column", miletic.INFERRED_FLAGS)

    def test_it_concerns_the_fate_and_nothing_else(self):
        self.assertEqual(
            tuple(miletic.INFERRED_FIELDS["fate_from_occupation_column"]),
            ("fate",))

    def test_such_a_record_is_not_offered_as_independent_evidence(self):
        """A lower bound must not be propped up by the parser's own reading.

        The page captions no column, so that these words are a fate at all is
        something the parser decided.  The record is still exported and still
        citable; it is simply not counted among those that can stand as a check
        on another source.
        """
        rec = {"extra": {"confidence": 1.0,
                         "flags": ("fate_from_occupation_column",),
                         "archival_signature": "Arhiv VII"}}
        self.assertFalse(miletic.is_independently_readable(rec, 0.5))


if __name__ == "__main__":
    unittest.main()
