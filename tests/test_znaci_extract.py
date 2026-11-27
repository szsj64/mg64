# -*- coding: utf-8 -*-
"""Stage 2 of the znaci pipeline: the page map, and the one file that is HTML.

:mod:`acquire.znaci.extract` does two things that later stages cannot check for
themselves, and this module holds it to both.

THE PAGE MAP.  Thirty-nine of the forty-six rosters are a single file, and for
those a page number needs no explanation.  Seven are served split -- ``bs`` in
twenty-three pieces -- and for those "page 1,170" means nothing until it is
said what it is a number *of*.  The convention is that pages run from 1 across
the whole roster in the order the book is served, and that the page map records
each part's span so any global page can be turned back into the file a reader
can actually download and the page within it.  Nothing downstream can detect an
off-by-one here: a parser handed the wrong page still produces records, and
they would be attributed to the wrong scan.  So the arithmetic is pinned, along
with the property that the spans tile the roster exactly -- no gap, no overlap.

THE ONE FILE THAT IS NOT A PDF.  Source 31 is a Word export, and Word splits a
word across ``<span>`` elements at every change of character formatting --
including inside a diacritic, ``VUKMIROVI</span><span>Ć</span>``.  Stripping tags
to a space, which is the obvious thing to do and what a general-purpose
de-tagger does, would turn that surname into two tokens one of which is a lone
``Ć``, in the field the linkage blocks on first.  The rule is therefore to
strip to the *empty* string, and it is exactly the kind of rule that gets
"tidied" by someone who has not seen the input.

Nothing here touches a build; every case is built from a string.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import unittest

from acquire.znaci import extract as X
from acquire.znaci import rosters as R


def _report(*spans):
    """A page map with the given (filename, first, last) parts and nothing else."""
    return {"parts": [{"filename": f, "label": None,
                       "pages_pinned": last - first + 1,
                       "pages_extracted": last - first + 1,
                       "first_page": first, "last_page": last}
                      for f, first, last in spans]}


class APageNumberNamesOnePageOfOneFile(unittest.TestCase):
    """``page_source`` is the whole reason the spans are recorded."""

    #: Three parts of 10, 5 and 1 pages: the sizes are deliberately unequal and
    #: the last is a single page, because a one-page part is where a half-open
    #: / inclusive confusion shows up first.
    MAP = _report(("a.pdf", 1, 10), ("b.pdf", 11, 15), ("c.pdf", 16, 16))

    def test_the_first_page_of_the_roster_is_the_first_page_of_the_first_part(self):
        got = X.page_source(self.MAP, 1)
        self.assertEqual(got["filename"], "a.pdf")
        self.assertEqual(got["page_in_part"], 1)

    def test_a_page_in_the_middle_of_a_part_counts_from_that_parts_start(self):
        got = X.page_source(self.MAP, 13)
        self.assertEqual(got["filename"], "b.pdf")
        self.assertEqual(got["page_in_part"], 3)

    def test_both_boundaries_of_a_part_belong_to_it(self):
        """``last_page`` is inclusive, because a PDF viewer's last page is.

        The alternative convention would be tidier arithmetic and a worse
        report: these numbers are quoted at a reader who is going to type them
        into a viewer.
        """
        self.assertEqual(X.page_source(self.MAP, 10)["filename"], "a.pdf")
        self.assertEqual(X.page_source(self.MAP, 11)["filename"], "b.pdf")
        self.assertEqual(X.page_source(self.MAP, 15)["filename"], "b.pdf")
        self.assertEqual(X.page_source(self.MAP, 16)["filename"], "c.pdf")

    def test_a_one_page_part_is_page_one_of_itself(self):
        self.assertEqual(X.page_source(self.MAP, 16)["page_in_part"], 1)

    def test_a_page_outside_the_roster_is_none_and_not_an_exception(self):
        """A parser that over-reads should get an answer it can test.

        Raising here would make the caller wrap every lookup in a try, and the
        common case -- "did my page range run off the end?" -- is a question,
        not an error.
        """
        for page in (0, -1, 17, 10_000):
            with self.subTest(page=page):
                self.assertIsNone(X.page_source(self.MAP, page))

    def test_a_single_part_roster_needs_no_special_case(self):
        solo = _report(("only.pdf", 1, 294))
        self.assertEqual(X.page_source(solo, 294),
                         {"filename": "only.pdf", "label": None,
                          "page_in_part": 294})

    def test_the_part_label_is_carried_through(self):
        """The book's own name for a part is what a citation would print."""
        rep = {"parts": [{"filename": "193_2.pdf", "label": "Ratni dnevnik",
                          "first_page": 1, "last_page": 40}]}
        self.assertEqual(X.page_source(rep, 7)["label"], "Ratni dnevnik")


class TheSpansTileTheRoster(unittest.TestCase):
    """Every page of every real roster belongs to exactly one part.

    Checked against the registry rather than against a build, by simulating the
    concatenation from the pinned page counts: if the pins are right -- and
    :mod:`tests.test_znaci_registry` holds them to being fetched values -- then
    this is the same tiling the extractor produces.
    """

    def test_no_gap_and_no_overlap_in_any_roster(self):
        for r in R.all_rosters():
            if r.pages_pdf is None:
                continue                     # the HTML source; one page, no parts
            spans, nxt = [], 1
            for p in r.parts:
                spans.append((p.filename, nxt, nxt + p.pages_pdf - 1))
                nxt += p.pages_pdf
            rep = _report(*spans)
            with self.subTest(roster=r.id):
                self.assertEqual(nxt - 1, r.pages_pdf)
                seen = [X.page_source(rep, i) for i in (1, r.pages_pdf)]
                self.assertIsNotNone(seen[0])
                self.assertIsNotNone(seen[1])
                self.assertIsNone(X.page_source(rep, r.pages_pdf + 1))

    def test_the_twenty_three_part_roster_is_the_one_that_needed_this(self):
        self.assertEqual(len(R.get("bs").parts), 23)


class TheWordExportIsDetaggedToNothing(unittest.TestCase):
    """Source 31, and the diacritic that would otherwise become a surname."""

    HEAD = (b'<html><head><meta http-equiv=Content-Type '
            b'content="text/html; charset=windows-1250"></head><body>')
    TAIL = b"</body></html>"

    def _pages(self, body: str, head: bytes = None):
        raw = (self.HEAD if head is None else head) \
            + body.encode("windows-1250") + self.TAIL
        return X._html_to_pages(raw)

    def test_a_word_split_across_spans_rejoins_without_a_space(self):
        """The case the rule exists for, in the shape the file prints it."""
        pages = self._pages(
            "<p class=MsoNormal><span>VUKMIROVI</span><span>Ć</span> "
            "<span>Đure Mirko</span></p>")
        self.assertEqual(pages[0], "VUKMIROVIĆ Đure Mirko")

    def test_the_space_between_two_words_survives(self):
        """Stripping to the empty string must not run words together.

        Word-spacing is carried by the literal spaces in the text, outside the
        tags, so it survives -- which is what makes the empty-string rule safe.
        """
        pages = self._pages("<p class=MsoNormal>DRAGIČEVIĆ Lazara Ilija</p>")
        self.assertEqual(pages[0], "DRAGIČEVIĆ Lazara Ilija")

    def test_entities_and_non_breaking_spaces_are_resolved(self):
        pages = self._pages(
            "<p class=MsoNormal>PAJI&#262;&nbsp;&nbsp;Jovana   Dušan</p>")
        self.assertEqual(pages[0], "PAJIĆ Jovana Dušan")

    def test_paragraphs_that_are_not_msonormal_are_page_furniture(self):
        pages = self._pages(
            "<p class=MsoHeader>znaci.org</p>"
            "<p class=MsoNormal>KOJIĆ Rade Branko</p>"
            "<p>1353</p>")
        self.assertEqual(pages[0], "KOJIĆ Rade Branko")

    def test_one_entry_per_line(self):
        pages = self._pages("<p class=MsoNormal>A B</p>"
                            "<p class=MsoNormal>C D</p>")
        self.assertEqual(pages[0].split("\n"), ["A B", "C D"])

    def test_empty_paragraphs_are_dropped(self):
        """Word emits a spacer paragraph between sections; it is not a record."""
        pages = self._pages("<p class=MsoNormal>&nbsp;</p>"
                            "<p class=MsoNormal>A B</p>"
                            "<p class=MsoNormal><span></span></p>")
        self.assertEqual(pages[0], "A B")

    def test_the_whole_file_is_one_page(self):
        """An HTML page has no page breaks, so none are invented.

        Chunking it at some character count would put a page number on a
        record that the source does not have, and a reader checking that record
        would be sent to a page that does not exist.
        """
        pages = self._pages("<p class=MsoNormal>A B</p>" * 50)
        self.assertEqual(len(pages), 1)

    def test_the_declared_charset_is_used_and_not_a_guess(self):
        """A second HTML source in another encoding must not decode as 1250."""
        raw = (b'<meta charset="utf-8">'
               + "<p class=MsoNormal>ŠIMIĆ Ante</p>".encode("utf-8"))
        self.assertEqual(X._html_to_pages(raw)[0], "ŠIMIĆ Ante")

    def test_an_undeclared_charset_falls_back_to_the_one_this_file_uses(self):
        raw = "<p class=MsoNormal>ŠIMIĆ Ante</p>".encode("windows-1250")
        self.assertEqual(X._html_to_pages(raw)[0], "ŠIMIĆ Ante")

    def test_an_unknown_charset_is_refused_rather_than_replaced(self):
        """Decoding it anyway would yield plausible-looking rubbish.

        A file of replacement characters parses to names that are wrong in a
        way no later stage can detect, which is worse than not parsing at all.
        """
        raw = b'<meta charset="klingon-1"><p class=MsoNormal>A B</p>'
        with self.assertRaises(RuntimeError) as caught:
            X._html_to_pages(raw)
        self.assertIn("klingon-1", str(caught.exception))


class TheOutputsGoWhereTheRestOfTheBuildExpects(unittest.TestCase):
    """Under ``build/znaci/``, and not beside the Miletić text."""

    def test_the_text_and_the_page_map_sit_together(self):
        r = R.get("835")
        self.assertTrue(X.text_path(r).endswith("/build/znaci/text/835.layout.txt"),
                        X.text_path(r))
        self.assertTrue(X.pagemap_path(r).endswith(
            "/build/znaci/text/835.pagemap.json"), X.pagemap_path(r))

    def test_the_directory_is_separate_from_the_miletic_one(self):
        """Both registries name their files after znaci.org ids.

        ``build/text/`` already holds ``510.layout.txt`` and friends; a roster
        called 510 is excluded, but nothing stops a future one from colliding,
        and a silently overwritten text file is a source read as another book.
        """
        self.assertNotIn("/build/text/", X.text_path(R.get("835")))


if __name__ == "__main__":
    unittest.main()
