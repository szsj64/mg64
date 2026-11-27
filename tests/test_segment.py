# -*- coding: utf-8 -*-
"""What counts as an archival signature, and where a document ends.

:mod:`linkkit.segment` is what makes the roster corpus citable: the signature
it captures at the foot of a document is what lets a reader take a name from a
table here and find the archival unit it was transcribed from.  A signature
that is merely *wrong* would be queried by the first reader who tried it.  The
failure that matters is the one this module's comment records -- a
plausible-looking signature that cannot be looked up -- because nobody queries
it and it silently devalues every citation in the document.
"""

from __future__ import annotations

import unittest

from linkkit import segment


class ArchivalSignature(unittest.TestCase):
    """The two initialisms, matched case-sensitively and at word boundaries.

    The comment on :data:`segment.SIGNATURE` records the cost of the version
    without that restriction: ``JIM`` matched inside ordinary words, because
    "the instrumental and locative endings *-jim*, *-jima* are among the
    commonest in the language, and an OCR line break leaves the fragment
    standing alone".  It took the citations of 4,366 roster records with it,
    "seventeen documents' worth".
    """

    def test_the_signatures_the_editions_actually_print(self):
        for text in ("Arhiv VII, a. NDH, k. 173, reg. br. 46/1",
                     "Arhiv Vojnoistorijskog instituta, k. 12",
                     "AVII, k. 12, reg. br. 3/1",
                     "JIM, reg. br. 2505",
                     "Jevrejski istorijski muzej Beograd, reg. br. 2505, "
                     "k. 25-7-2/7",
                     "Arhiv Hrvatske, ZKRZ, GUZ 2235/45",
                     "Zbirka dokumenata NOR-a, tom V",
                     "Arhiv Jugoslavije, f. 110"):
            with self.subTest(text=text):
                self.assertIsNotNone(segment.SIGNATURE.search(text), text)

    def test_the_case_folded_phrases_still_match(self):
        """Only the two initialisms are case-sensitive; the phrases are not,
        because the editions set these footnotes in several ways."""
        self.assertIsNotNone(segment.SIGNATURE.search("arhiv vii, a. NDH, k. 1"))

    def test_the_ordinary_words_that_were_being_captured(self):
        """The real captures the comment names, and the endings behind them."""
        for text in ("jim, Benjamina \u201e I.",
                     "JIMA JE ISTEKAO ROK",
                     "jima su se",
                     "sa svojim ljudima",
                     "kojima je bilo nare\u0111eno",
                     "prema njima"):
            with self.subTest(text=text):
                self.assertIsNone(segment.SIGNATURE.search(text), text)

    def test_a_lone_lower_case_jim_is_not_a_signature(self):
        """The bare fragment an OCR line break leaves standing alone."""
        self.assertIsNone(segment.SIGNATURE.search("jim"))

    def test_avii_is_matched_as_a_whole_token(self):
        self.assertIsNotNone(segment.SIGNATURE.search("AVII, k. 12"))
        self.assertIsNone(segment.SIGNATURE.search("SAVIIB"))

    def test_the_capture_stops_at_the_line(self):
        """A signature is a footnote line, so the capture must not run past it
        into the next document's opening text."""
        text = "Arhiv VII, k. 173\nBr. 47\nZAPOVIJED"
        found = segment.SIGNATURE.search(text)
        self.assertIsNotNone(found)
        self.assertNotIn("\n", found.group(0))
        self.assertNotIn("ZAPOVIJED", found.group(0))


class DocumentAnchors(unittest.TestCase):
    """``Br. N`` lines: generous about the OCR, strict about the line."""

    def test_the_misreadings_of_br_the_scans_produce(self):
        for line in ("        Br. 46", "        BR. 46", "        8r. 46",
                     "        6r 46", "        Bn. 46", "        Br 46."):
            with self.subTest(line=line):
                self.assertIsNotNone(segment.ANCHOR.match(line), line)

    def test_body_text_beginning_br_is_not_an_anchor(self):
        """"Requiring leading whitespace excludes body text that happens to
        begin Br. 46/1" -- and the whole-line rule excludes the rest."""
        self.assertIsNone(segment.ANCHOR.match("Br. 46/1 od 12. svibnja"))
        self.assertIsNone(segment.ANCHOR.match("        Br. 46 ZAPOVIJED"))

    def test_the_indent_rule_is_applied_by_find_anchors_not_by_the_pattern(self):
        """The pattern accepts no indent at all; :data:`segment.MIN_INDENT` is
        what rejects it, and only :func:`find_anchors` applies that.  Stated
        here so that a reader testing the pattern alone is not misled."""
        self.assertIsNotNone(segment.ANCHOR.match("Br. 46"))
        self.assertEqual(segment.find_anchors(["Br. 46"]), [])
        self.assertEqual(len(segment.find_anchors(["      Br. 46"])), 1)

    def test_the_appendices_are_their_own_series(self):
        """PRILOZI are headed "Prilog broj N" and numbered from 1 again."""
        for line in ("        Prilog broj 3", "        Prilog 3",
                     "        prilog br. 3"):
            with self.subTest(line=line):
                self.assertIsNotNone(segment.ANCHOR_PRILOG.match(line), line)


class BackMatter(unittest.TestCase):
    """Where the last document of a volume stops.

    Without this the last span "runs to the final page of the scan and swallows
    the apparatus; volume I's contents then parses as 231 people".
    """

    def test_the_headings_that_end_a_volume(self):
        for head in ("SADR\u017dAJ", "SADRZAJ", "REGISTAR LI\u010cNIH IMENA",
                     "POGOVOR", "BIBLIOGRAFIJA", "SPISAK SKRA\u0106ENICA"):
            with self.subTest(head=head):
                self.assertIsNotNone(segment.BACK_MATTER.match(head), head)

    def test_a_heading_must_open_its_page(self):
        """"These headings are set alone on the first line of their page, which
        is what we require" -- so a mention inside a document is not an end."""
        pages = ["Br. 1\nnavedeno u SADR\u017dAJ na kraju\n", "POGOVOR\n"]
        self.assertEqual(segment.back_matter_page(pages, 1), 2)

    def test_no_back_matter_is_reported_as_none(self):
        self.assertIsNone(segment.back_matter_page(["Br. 1\ntekst\n"], 1))


class InferredPositions(unittest.TestCase):
    """The third state, which was unreachable until it was moved.

    The comment records the bug exactly: the ``missing`` test sat *after* the
    clamp to the volume's page range, "so the test was a tautology and the
    third state, which the Doc dataclass and two callers document, could never
    be emitted.  Anything counting unlocated documents was reading a structural
    zero rather than a measurement."
    """

    class _Doc:
        series = "main"

        def __init__(self, key, number, printed_page):
            self.key, self.number, self.printed_page = key, number, printed_page
            self.title, self.chapter = "", None

    def test_a_document_placed_outside_the_volume_is_missing_not_inferred(self):
        doc = self._Doc("main-001", 1, 9000)
        out = segment._infer_positions([(doc, None, "inferred")], 0, 100)
        self.assertEqual(out[0][3], "missing")

    def test_it_is_still_given_a_page_so_the_span_is_well_formed(self):
        """"The clamp still puts it somewhere, because a span needs a page, but
        the label now says the page was manufactured." """
        doc = self._Doc("main-001", 1, 9000)
        page = segment._infer_positions([(doc, None, "inferred")], 0, 100)[0][1]
        self.assertTrue(1 <= page <= 100)

    def test_a_document_inside_the_volume_stays_inferred(self):
        doc = self._Doc("main-001", 1, 40)
        out = segment._infer_positions([(doc, None, "inferred")], 0, 100)
        self.assertEqual(out[0][3], "inferred")


class PinnedPositions(unittest.TestCase):
    """The fourth state, for the leaf the scan lost.

    Volume II runs ... 787, 788, 789 | 792, 793 ... across PDF pages 221 and
    222, and the printed contents starts Br. 356 on 790 -- a page that is not in
    the file.  Neither source of truth can reach it, and because 53 pages of
    roster then run to the end of the scan without a surviving ``Br. N``, there
    is nothing after the break to reveal it either.  So the position is declared
    in ``acquire.books.Book.page_pins`` and marked apart from both the observed
    and the interpolated boundaries.
    """

    _Doc = InferredPositions._Doc

    def _anchored(self, pdf_page, printed_page):
        """A stand-in for a segment already located by its ``Br. N`` line."""
        class _Seg:
            located = "anchor"
        s = _Seg()
        s.start_pdf_page, s.printed_page = pdf_page, printed_page
        return s

    def test_a_pinned_document_starts_where_the_pin_says(self):
        doc = self._Doc("main-356", 356, 791)
        out = segment._infer_positions([(doc, None, "inferred")], -568, 275,
                                       {"main-356": (222, 792)})
        self.assertEqual(out[0][1:4], (222, 0, "pinned"))

    def test_without_the_pin_the_contents_puts_it_a_page_late(self):
        """The bug the pin exists to fix: 791 + (221 - 789) = 223, so PDF 222 --
        the roster's title page and its first 58 names -- fell to the previous
        document, which is a data card about one man."""
        doc = self._Doc("main-356", 356, 791)
        out = segment._infer_positions([(doc, None, "inferred")], -568, 275)
        self.assertEqual(out[0][1:4], (223, 0, "inferred"))

    def test_the_pin_resets_the_offset_for_what_follows(self):
        """A lost leaf shifts every later page, so a pin has to carry forward:
        the next un-anchored document is placed from -570, not from -568."""
        pinned = self._Doc("main-356", 356, 791)
        after = self._Doc("main-357", 357, 800)
        out = segment._infer_positions(
            [(pinned, None, "inferred"), (after, None, "inferred")], -568, 275,
            {"main-356": (222, 792)})
        self.assertEqual(out[1][1], 800 - 570)

    def test_the_map_takes_the_pin_and_carries_it_to_the_end(self):
        segs = [self._anchored(220, 788), self._anchored(221, 789)]
        page = segment.printed_page_map(segs, 275, {"main-356": (222, 792)})
        self.assertEqual(page[220], 789)        # PDF 221, unchanged
        self.assertEqual(page[221], 792)        # PDF 222, the pin itself
        self.assertEqual(page[274], 792 + 53)   # PDF 275, the last page held

    def test_without_the_pin_every_page_after_the_break_is_two_too_low(self):
        segs = [self._anchored(220, 788), self._anchored(221, 789)]
        page = segment.printed_page_map(segs, 275)
        self.assertEqual(page[221], 790)

    def test_the_pin_is_exempt_from_the_filter_that_smooths_typos(self):
        """The median filter drops a point that disagrees with its neighbors by
        more than two pages, because that is what a mistyped contents looks
        like.  A pin is the other thing it can look like -- a real
        discontinuity -- and is not a candidate for removal."""
        segs = [self._anchored(p, p + 568) for p in range(210, 222)]
        page = segment.printed_page_map(segs, 240, {"main-356": (222, 900)})
        self.assertEqual(page[221], 900)

    def test_a_pin_displaces_an_anchored_point_on_the_same_page(self):
        segs = [self._anchored(220, 788), self._anchored(222, 790)]
        page = segment.printed_page_map(segs, 224, {"main-356": (222, 792)})
        self.assertEqual(page[221], 792)
        self.assertEqual(page[223], 794)


if __name__ == "__main__":
    unittest.main()
