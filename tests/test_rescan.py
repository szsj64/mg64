# -*- coding: utf-8 -*-
"""The parse must survive a better scan of the same pages.

Every fix in tasks #30 to #37 and #46 was made against one text layer: the
``pdftotext -layout`` rendering of znaci.org's scans, warts and all.  That layer
is not the source.  The source is the printed book, and the day someone runs a
better OCR over the same pages -- or the day the Arhiv VII originals are scanned
properly -- the text this parser reads will change while the documents it is
reading will not.  A parser tuned to the warts would then quietly stop working,
and nothing in the suite would say so, because every other fixture under
``tests/`` is quoted from the one layer we happen to have.

So the rule the fixes were made under was that a reading has to key on
**structure** -- which column a value stands in, what caption is printed over
it, where in the cell a word falls -- and never on how one scan happened to
render one glyph.  This module is that rule written down as a test.

It works by taking fixtures the other modules already quote from the real
documents, deliberately re-rendering them the way a *different* scan would, and
comparing the two parses.  The rule cuts three ways, and there is a class for
each.

**Sideways: a different rendering of the repeat mark gives the same parse.**
The mark is set in these books as a pair of raised commas and comes out of the
scanner as any of ``"`` ``"`` ``"`` ``>>`` ``<<`` ``''`` ``'`` ``'``, chosen by
nothing but the resolution of the page.  Swapping one for another is a change in
the scan and no change in the document, so it must be a change of nothing in the
record -- field for field, flag for flag.

**Sideways again, for a list that has no columns.**  Br. 277 dittoes with the
*word* ``isto``, and the rule that reads it is positional.  Re-casing the word
and re-indenting the page are the two things a different OCR is most likely to
do to it, and neither may be visible in the output.

**Upward: a cleaner rendering may give more, and must never lose.**  Where this
scan left debris -- a digit fused to a repeat mark, a speck in the gutter
between two columns -- a better scan leaves the mark legible and the parser
reads a cell it would otherwise withdraw.  That gain is what the whole exercise is for.
What a repair must not do is take a fact away, and what it must never touch at
all is *who the record is about*.

That last distinction is drawn deliberately and is the subject of
:class:`ACleanerScanYieldsMoreNeverLess`.  The strongest claim that is actually
true here is not "every field is identical".  It is not true, and the exception
is instructive: Prilog 12 prints nationality, fate and year of death in three
columns, and where the fate cell is debris the year beside it is read as an
entry date instead.  Repair the fate cell and the year moves to ``fate_date``,
where it always belonged.  Nothing was lost and the record improved.  Insisting
on field-for-field equality would forbid that improvement, so the invariant is
in two tiers: the identity of the person is exactly equal, and no value of any
kind disappears from the record.

Records are paired by ``record_id``, which is built from the line's position in
the document and never from anything printed on it, so it survives both
re-renderings.  Every substitution below is **length-preserving** on purpose:
the column geometry of these pages is read off character offsets, and a
substitution that moved the columns would be testing the column typer instead of
the thing under test.  Whether the parser is robust to *geometric* change is a
separate question this corpus cannot answer, having exactly one rendering of
each page's geometry; the honest scope here is the character layer.

The fixtures are imported from the modules that explain them rather than copied,
so that the two cannot drift apart.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import dataclasses
import unittest

from tests import test_backreference, test_nationality, test_workgroup


#: The three fields that are the scan quoted back verbatim.  Re-rendering the
#: scan is *supposed* to change them -- that is what they are for -- so they are
#: held out of every comparison below rather than being allowed to fail it.
_VERBATIM = ("row_raw", "name_raw", "serial_raw")

#: Who the record is about.  A change to any of these under a re-rendering would
#: mean the parser had been reading a person's identity off a scanning artifact,
#: which is the one failure no gain could excuse.
_IDENTITY = ("serial", "surname", "given_name", "father_name",
             "father_name_nom", "father_initial", "sex", "birth_year")


def _fields(rec):
    """The record as a plain dict of everything that is not verbatim scan."""
    out = dataclasses.asdict(rec)
    for name in _VERBATIM:
        out.pop(name, None)
    return out


def _by_id(recs):
    return {r.record_id: r for r in recs}


# --------------------------------------------------------------------------
# 1.  The mark, in every glyph this corpus renders it as.
# --------------------------------------------------------------------------

#: The one-character renderings of the raised-comma repeat mark that occur in
#: this corpus, taken from :data:`linkkit.ocr._DITTO_CHARS`, which is the list
#: the parser itself works from.  One character each, so that swapping them
#: cannot move a column.  The corpus also renders the mark as ``,,``, ``>>`` and
#: ``<<``; those are two characters wide and so are left to the repairs below,
#: where the widths are checked.
_MARKS = "\u201e\u201c\u201d\u00bb\u00ab\u2033\u2019\u2018"

#: The two real pages the suite already quotes that use the mark, with the
#: parser each is read by.  Between them they cover both jobs the mark does: in
#: Prilog 12 it stands for the *value* in the cell above, and in Br. 356 it
#: stands for a column *caption* with a fresh value printed beside it.
_MARKED_PAGES = (
    ("Br. 356, the labor-group column",
     test_workgroup.ROSTER, test_workgroup._parse),
    ("Prilog 12, the nationality column",
     test_nationality.KATINAC, test_nationality._parse),
)


def _rerendered(lines, glyph):
    """Return ``lines`` with every one-character repeat mark set as ``glyph``.

    A scanner does not choose between these consistently -- Br. 356 alone yields
    five of them within a few pages -- so a document rendered wholly in any one
    of them is a perfectly plausible output of a different OCR over the same
    paper.
    """
    return ["".join(glyph if ch in _MARKS else ch for ch in line)
            for line in lines]


class TheParseDoesNotDependOnHowTheMarkWasScanned(unittest.TestCase):
    """One page, eight renderings of its repeat mark, one set of records."""

    def test_the_marks_are_there_to_begin_with(self):
        """A guard on the guards: a fixture with no marks in it, or one whose
        marks resolve to nothing, would pass every assertion below while
        proving nothing at all.  Prilog 12 resolves six nationalities through
        the mark and Br. 356 thirty-nine labor groups; both are asserted as a
        floor rather than a figure, since the point is only that the mark is
        load-bearing.
        """
        for label, lines, parse in _MARKED_PAGES:
            with self.subTest(page=label):
                self.assertTrue(any(ch in _MARKS for line in lines
                                    for ch in line))
                recs = parse(lines)
                carried = sum(1 for r in recs if r.nationality or r.work_group)
                self.assertGreater(carried, 1)
        for glyph in _MARKS:
            with self.subTest(glyph=glyph):
                self.assertEqual(len(glyph), 1)

    def test_every_field_of_every_record_is_the_same(self):
        for label, lines, parse in _MARKED_PAGES:
            base = _by_id(parse(lines))
            self.assertTrue(base, label)
            for glyph in _MARKS:
                with self.subTest(page=label, glyph=glyph):
                    other = _by_id(parse(_rerendered(lines, glyph)))
                    self.assertEqual(sorted(base), sorted(other),
                                     "a re-rendering changed which lines are "
                                     "people")
                    for key, rec in base.items():
                        self.assertEqual(_fields(rec), _fields(other[key]))

    def test_and_so_are_the_flags_it_was_read_under(self):
        """Not a formality: the flags are what the paper counts.

        ``roster_records_read_cleanly`` -- the figure behind the manuscript's
        verifiability claim -- is a count of records carrying none of
        :data:`sources.miletic.INFERRED_FLAGS`.  A re-scan that moved a flag
        would move that number without moving one fact about one person, which
        is the quietest way a published result can go wrong.
        """
        for label, lines, parse in _MARKED_PAGES:
            base = _by_id(parse(lines))
            for glyph in _MARKS:
                with self.subTest(page=label, glyph=glyph):
                    other = _by_id(parse(_rerendered(lines, glyph)))
                    for key, rec in base.items():
                        self.assertEqual(sorted(rec.flags.split(",")),
                                         sorted(other[key].flags.split(",")))

    def test_and_so_is_the_confidence_the_row_is_given(self):
        """``confidence`` is a weighted count of the fields that were read, and
        it is what ``spot_audit`` samples on.  It has to be a property of the
        page and not of the scanner."""
        for label, lines, parse in _MARKED_PAGES:
            base = _by_id(parse(lines))
            for glyph in _MARKS:
                with self.subTest(page=label, glyph=glyph):
                    other = _by_id(parse(_rerendered(lines, glyph)))
                    for key, rec in base.items():
                        self.assertAlmostEqual(rec.confidence,
                                               other[key].confidence)


# --------------------------------------------------------------------------
# 2.  The word, in a list that has no columns for a mark to stand in.
# --------------------------------------------------------------------------

class TheWordDittoDoesNotDependOnHowItWasScanned(unittest.TestCase):
    """Br. 277 dittoes with ``isto``, and the rule that reads it is positional.

    :data:`linkkit.listparse._SAME_AS_ABOVE` keys on two facts about where the
    word stands -- last in the cell, after the punctuation that closes the name
    -- and on nothing about its shape beyond the letters themselves.  The two
    re-renderings below are the ones a different OCR is most likely to produce
    on this page, and neither may be visible in the output.
    """

    def _same(self, other, why):
        base = _by_id(test_backreference._parse(test_backreference.ROSTER))
        got = _by_id(test_backreference._parse(other))
        self.assertEqual(sorted(base), sorted(got), why)
        for key, rec in base.items():
            with self.subTest(record=key, change=why):
                self.assertEqual(_fields(rec), _fields(got[key]))

    def test_the_word_may_be_capitalized(self):
        """A scanner that takes the entry for a sentence will title-case it, and
        the page itself is inconsistent about this elsewhere."""
        self._same([line.replace(", isto.", ", Isto.")
                    for line in test_backreference.ROSTER],
                   "the word was capitalized")

    def test_or_set_in_capitals_altogether(self):
        self._same([line.replace(", isto.", ", ISTO.")
                    for line in test_backreference.ROSTER],
                   "the word was set in capitals")

    def test_the_page_may_be_indented_differently(self):
        """The one thing every re-OCR of a scanned page changes.  This document
        is read as prose and not as a table, so the indentation carries nothing;
        stripping it must therefore cost nothing.
        """
        self._same([line.strip() for line in test_backreference.ROSTER],
                   "the indentation was normalized")

    def test_the_stop_that_closes_the_entry_may_be_a_comma(self):
        self._same([line.replace(", isto.", ", isto,")
                    for line in test_backreference.ROSTER],
                   "the closing stop was read as a comma")

    def test_the_village_it_stands_for_is_read_in_all_of_them(self):
        """The guard on the four above: they would all pass trivially if the
        back-reference resolved to nothing in the first place."""
        recs = test_backreference._parse(test_backreference.ROSTER)
        got = {r.serial: r.origin_place for r in recs}
        self.assertEqual(got[161], "Jamene")
        self.assertEqual(got[164], "Jamene")


# --------------------------------------------------------------------------
# 3.  What a cleaner scan is allowed to do.
# --------------------------------------------------------------------------

class ACleanerScanYieldsMoreNeverLess(unittest.TestCase):
    """Repair the debris this scan left, and see what the parser then reads.

    Each substitution below is one *observed* defect of this text layer written
    out as the character it stands for, at the width it replaces so that the
    columns do not move.  What they have in common is that every one is damage
    to a **structural marker** -- a repeat mark, or the whitespace that keeps
    one cell out of the next.  Damage to the *content* of a cell is deliberately
    not modeled: a scan that reads one diacritic where the page prints another
    changes the answer because the answer changed, and no parser can or should
    be robust to that.
    """

    #: ``(defective, clean, what it is)``.  Every one occurs in a fixture below.
    REPAIRS = (
        ("5\u00bb", " \u00bb",
         "a repeat mark with a digit fused to its left"),
        ("J>", ">>",
         "the left half of a >> mark read as a capital J"),
        ("\u201e,", "\u201e ",
         "a comma of the mark's own ink left standing beside it"),
        ("Antuna     ?", "Antuna      ",
         "a speck in the gutter between the name and the group column"),
        ("Radoslava ;", "Radoslava  ",
         "a speck at the end of a name cell"),
    )

    @classmethod
    def _repaired(cls, lines):
        out = []
        for line in lines:
            for bad, good, _why in cls.REPAIRS:
                line = line.replace(bad, good)
            out.append(line)
        return out

    def test_the_repairs_are_length_preserving(self):
        """Asserted rather than promised in a comment, because a single stray
        character would silently turn this whole class into a test of the
        column typer."""
        for bad, good, why in self.REPAIRS:
            with self.subTest(defect=why):
                self.assertEqual(len(bad), len(good))

    def test_the_repairs_reach_every_page_they_are_run_on(self):
        for label, lines, _parse in _MARKED_PAGES:
            with self.subTest(page=label):
                self.assertNotEqual(lines, self._repaired(lines))

    def test_no_person_is_lost(self):
        for label, lines, parse in _MARKED_PAGES:
            with self.subTest(page=label):
                base = _by_id(parse(lines))
                clean = _by_id(parse(self._repaired(lines)))
                self.assertFalse(set(base) - set(clean))

    def test_the_person_the_record_is_about_does_not_change(self):
        for label, lines, parse in _MARKED_PAGES:
            base = _by_id(parse(lines))
            clean = _by_id(parse(self._repaired(lines)))
            for key, rec in base.items():
                for field in _IDENTITY:
                    with self.subTest(page=label, record=key, field=field):
                        self.assertEqual(getattr(rec, field),
                                         getattr(clean[key], field))

    def test_and_no_value_of_any_kind_disappears(self):
        """The weaker claim, made over every field there is.

        A value may move to a better-typed field -- see
        :meth:`test_a_value_may_move_to_the_field_it_always_belonged_in` -- so
        this asserts that it is still *somewhere* in the record rather than
        still in the same slot.  Losing it outright would mean the reading had
        been keyed on the defect.
        """
        for label, lines, parse in _MARKED_PAGES:
            base = _by_id(parse(lines))
            clean = _by_id(parse(self._repaired(lines)))
            for key, rec in base.items():
                after = {v for v in _fields(clean[key]).values() if v}
                for field, before in _fields(rec).items():
                    if not before or field == "flags":
                        continue
                    with self.subTest(page=label, record=key, field=field):
                        self.assertIn(before, after)

    def test_a_value_may_move_to_the_field_it_always_belonged_in(self):
        """The exception, pinned down so that it is a finding and not a gap.

        Prilog 12 prints nationality, fate and year of death in three columns.
        Its tenth row has debris where the fate should be, and with the fate
        unread the year beside it is taken for an entry date.  Repair the cell
        and the fate is legible, the year attaches to it, and ``entry_date``
        goes empty -- the parser has stopped saying something it should never
        have said.  That is the improvement this class exists to permit, and it
        is asserted rather than merely allowed so that it cannot silently stop
        happening.
        """
        lines = test_nationality.KATINAC
        base = _by_id(test_nationality._parse(lines))
        clean = _by_id(test_nationality._parse(self._repaired(lines)))
        key = "knjiga3/test/L11.0"
        self.assertEqual(base[key].serial, 10)
        self.assertIsNone(base[key].fate)
        self.assertEqual(base[key].entry_date, "1944")
        self.assertEqual(clean[key].fate, "ubijen")
        self.assertEqual(clean[key].fate_date, "1944")
        self.assertIsNone(clean[key].entry_date)

    def test_and_the_page_as_a_whole_states_more_than_it_did(self):
        """The point of the exercise, and the reason the asymmetry above is not
        vacuous: repairing five specks fills in cells and empties none."""
        lines = test_nationality.KATINAC
        base = test_nationality._parse(lines)
        clean = test_nationality._parse(self._repaired(lines))
        self.assertEqual(len(base), len(clean))
        self.assertGreater(sum(1 for r in clean if r.fate),
                           sum(1 for r in base if r.fate))
        self.assertGreaterEqual(sum(1 for r in clean if r.nationality),
                                sum(1 for r in base if r.nationality))


# --------------------------------------------------------------------------
# 4.  The same rule, one level up: the audit that goes back to the page.
# --------------------------------------------------------------------------

class FindingTheLineAgainDoesNotDependOnTheExtractor(unittest.TestCase):
    """:mod:`analysis.spot_audit` reads the scan a second time, and differently.

    The parse runs on ``pdftotext -layout``; the page audit runs on PyMuPDF, so
    that the check is not asking one rendering whether it agrees with itself.
    That is the right design and it has the cost this class guards: the two
    disagree about the repeat mark.  On volume III page 231 ``pdftotext`` drops
    it and PyMuPDF keeps it as ``>>``, so the parsed line ``14. J. Ruso 602``
    and the same line as the audit reads it differ by two characters that stand
    for nothing.  The confirmation then failed, the volume-wide scan fell
    through to the name alone, and the name was found in the volume's REGISTAR
    LI\u010cNIH IMENA, which carries every name in the book -- so the audit reported
    a citation to page 708 for a record printed on page 231 and correctly citing
    it.  One of forty, and the manuscript's "for all forty" with it.

    The rule of this module applies unchanged: a page number cannot turn on how
    one extractor rendered one glyph.
    """

    #: The line as the parser read it, and as the audit reads it.  Quoted from
    #: volume III page 231, the case that produced the false report.
    AS_PARSED = "14. J. Ruso 602"
    AS_AUDITED = "14.  >> J. Ruso   602"

    def _squash(self, text):
        from analysis import spot_audit
        return spot_audit._squash(text)

    def test_the_two_renderings_of_the_line_fold_together(self):
        self.assertEqual(self._squash(self.AS_PARSED),
                         self._squash(self.AS_AUDITED))

    def test_the_line_is_still_found_inside_the_page_it_is_printed_on(self):
        """The fold is used as a substring test against the whole page, which
        is the form the failure actually took."""
        page = ("60. Gotal Ivan                    K\n"
                + self.AS_AUDITED
                + "        61. Grbac Tomo             K\n")
        self.assertIn(self._squash(self.AS_PARSED), self._squash(page))

    def test_every_glyph_this_corpus_sets_the_mark_as_folds_away(self):
        """Including the two-character forms, which the parser's own fixtures
        leave to the repairs above because they change a line's width -- width
        is what a column parser cares about and this fold does not."""
        for glyph in list(_MARKS) + [">>", "<<", ",,", "''"]:
            with self.subTest(glyph=glyph):
                self.assertEqual(self._squash(f"14. {glyph} J. Ruso 602"),
                                 self._squash(self.AS_PARSED))

    def test_it_does_not_fold_away_what_identifies_the_line(self):
        """The guard on the three above.  A fold that ate the serial, the
        initial or the camp number would make every line on a page look alike,
        and the audit would then confirm a citation that is wrong."""
        key = self._squash(self.AS_PARSED)
        self.assertEqual(key, "14.J.RUSO602")
        self.assertNotEqual(key, self._squash("15. J. Ruso 602"))
        self.assertNotEqual(key, self._squash("14. J. Ruso 603"))
        self.assertNotEqual(key, self._squash("14. S. Ruso 602"))


if __name__ == "__main__":
    unittest.main()
