# -*- coding: utf-8 -*-
"""Which scan page a viewer shows when a citation says page N.

Everything here guards one number.  :mod:`export.pagetext` claims that the text
it hands back for scan page N is the text printed on scan page N, and every
address the exports write into a viewer rests on that claim.  It is also the
one claim whose failure is invisible: a mapping that is consistently one page
out produces a page of a real book, in the right language, in the right decade,
next to the right citation, and wrong.  Nobody reading the output would catch
it, so it is caught here and again by eye through ``python3 -m
export.pagetext``.

The fixtures below are written out in full rather than taken from a build.  The
tests have to run for someone who has downloaded nothing, and a test that
passes only where the scans happen to be present is a test that stops running
exactly when the code is moved to another machine.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest

from export import pagetext


class WhereTheFormFeedsFall(unittest.TestCase):
    """poppler writes a form feed after every page, not between pages.

    The consequence is that an N-page file splits into N+1 pieces whose last is
    empty, and that a reader who splits and indexes from zero is one page out
    for the whole book.  :func:`export.pagetext._layout_pages` pads index 0
    instead, so that ``pages[n]`` is scan page n and the offset lives in one
    place rather than at every call site.

    Verified against the build as well as here: with the extractor's own
    200-character threshold applied, the pages this function calls non-empty
    are exactly the ones each volume's pagemap reports -- 546 of 575 for volume
    I beginning at page 4 and ending at 574, 261 for volume II, 821 for volume
    III, matching on the count and on both endpoints.
    """

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)

    def _write(self, text: str) -> str:
        path = os.path.join(self.dir, "book.layout.txt")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def test_page_n_is_the_text_before_the_nth_form_feed(self):
        pages = pagetext._layout_pages(self._write("one\f two\f three\f"))
        self.assertEqual(pages[1].strip(), "one")
        self.assertEqual(pages[2].strip(), "two")
        self.assertEqual(pages[3].strip(), "three")

    def test_the_trailing_form_feed_does_not_add_a_page(self):
        """A three-page book has three pages, not four."""
        pages = pagetext._layout_pages(self._write("one\f two\f three\f"))
        self.assertEqual(len(pages) - 1, 3)

    def test_a_file_that_does_not_end_in_a_form_feed_keeps_its_last_page(self):
        pages = pagetext._layout_pages(self._write("one\f two"))
        self.assertEqual(len(pages) - 1, 2)
        self.assertEqual(pages[2].strip(), "two")

    def test_leading_blank_pages_are_pages(self):
        """The scans open with unnumbered leaves and those count.

        Volume I's first page carrying text is scan page 4; if the three blank
        leaves before it were dropped, every page in the book would be three
        out.
        """
        pages = pagetext._layout_pages(self._write("\f\f\fAutor\f"))
        self.assertEqual(pages[1], "")
        self.assertEqual(pages[4].strip(), "Autor")


class HowTheRegisterPageIsRebuilt(unittest.TestCase):
    """The register is stored as classified lines, not as pages.

    :mod:`acquire.mg64` writes the whole component as one indented file --
    municipality, settlement, person -- and the page of each *person* in a
    second file, line for line.  A page is rebuilt by reading the two in step.
    """

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)

    def _write(self, lines: str, locations: str):
        text_path = os.path.join(self.dir, "comp.txt")
        loc_path = os.path.join(self.dir, "comp.locations.txt")
        for path, body in ((text_path, lines), (loc_path, locations)):
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(body)
        return text_path, loc_path

    def test_a_person_lands_on_the_page_the_locations_file_gives(self):
        pages = pagetext._span_pages(*self._write(
            "OPCINA\n\tSELO\n\t\tA (o) X\n\t\tB (o) Y\n",
            "c.pdf\t7\tleft\nc.pdf\t8\tleft\n"))
        self.assertIn("  A (o) X", pages[7])
        self.assertIn("  B (o) Y", pages[8])
        self.assertNotIn("  B (o) Y", pages[7])

    def test_the_headings_in_force_are_reprinted_on_the_page_they_govern(self):
        """A municipality is printed once and governs the pages that follow.

        A reader who followed a link into the middle of one would otherwise see
        a name with no place against it, and the place of origin is the whole
        organizing principle of this source.
        """
        pages = pagetext._span_pages(*self._write(
            "OPCINA\n\tSELO\n\t\tA (o) X\n\t\tB (o) Y\n",
            "c.pdf\t7\tleft\nc.pdf\t8\tleft\n"))
        self.assertEqual(pages[7][:2], ["OPCINA", "SELO"])
        self.assertEqual(pages[8][:2], ["OPCINA", "SELO"])

    def test_the_headings_are_not_reprinted_before_every_row(self):
        pages = pagetext._span_pages(*self._write(
            "OPCINA\n\tSELO\n\t\tA (o) X\n\t\tB (o) Y\n",
            "c.pdf\t7\tleft\nc.pdf\t7\tleft\n"))
        self.assertEqual(pages[7], ["OPCINA", "SELO", "  A (o) X", "  B (o) Y"])

    def test_a_new_heading_part_way_down_a_page_is_printed_where_it_falls(self):
        pages = pagetext._span_pages(*self._write(
            "OPCINA\n\tSELO\n\t\tA (o) X\n\tDRUGO\n\t\tB (o) Y\n",
            "c.pdf\t7\tleft\nc.pdf\t7\tright\n"))
        self.assertEqual(pages[7],
                         ["OPCINA", "SELO", "  A (o) X", "OPCINA", "DRUGO",
                          "  B (o) Y"])

    def test_a_municipality_clears_the_settlement_under_it(self):
        """A settlement belongs to a municipality and does not outlive it."""
        pages = pagetext._span_pages(*self._write(
            "PRVA\n\tSELO\n\t\tA (o) X\nDRUGA\n\t\tB (o) Y\n",
            "c.pdf\t7\tleft\nc.pdf\t9\tleft\n"))
        self.assertEqual(pages[9][:1], ["DRUGA"])
        self.assertNotIn("SELO", pages[9])

    def test_a_row_whose_location_is_missing_is_dropped_not_guessed(self):
        """A truncated download can leave the two files ragged.

        Dropping the row loses a line from a viewer.  Carrying it forward would
        put a named person on a page they are not printed on, which is the one
        thing a viewer exists to be right about.
        """
        pages = pagetext._span_pages(*self._write(
            "OPCINA\n\t\tA (o) X\n\t\tB (o) Y\n", "c.pdf\t7\tleft\n"))
        self.assertEqual(pages[7], ["OPCINA", "  A (o) X"])
        self.assertEqual(list(pages), [7])


class WhatTheReaderRefusesToGuess(unittest.TestCase):
    """Every way of not having a page gives the same answer: no lines.

    The callers all do one thing about it -- offer the address and not the text
    -- and telling the cases apart would mean deciding something the reader has
    no information about.
    """

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        path = os.path.join(self.dir, "book.layout.txt")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("one\fZIDOVI      GRKO-ISTOCNI\n Arnold Marko\f")
        self.scan = pagetext.Scan(
            key="fixture", title="A book", url="https://example.invalid/b.pdf",
            pdf_path=os.path.join(self.dir, "absent.pdf"),
            reading=pagetext.LAYOUT, text_path=path)
        self.reader = pagetext.Reader([self.scan])

    def test_a_page_that_exists_comes_back(self):
        self.assertEqual(self.reader.lines("fixture", 1), ["one"])

    def test_the_printed_geometry_survives(self):
        """The leading spaces are the second column and must not be stripped.

        ``pdftotext -layout`` renders a page that prints two columns of names
        side by side as two columns of names side by side, padded with spaces.
        Strip the padding and a roster collapses into one column in the wrong
        order, which is a different document.
        """
        self.assertEqual(self.reader.lines("fixture", 2),
                         ["ZIDOVI      GRKO-ISTOCNI", " Arnold Marko"])

    def test_a_scan_this_build_does_not_know(self):
        self.assertEqual(self.reader.lines("nosuchscan", 1), [])

    def test_a_page_number_below_one(self):
        self.assertEqual(self.reader.lines("fixture", 0), [])

    def test_a_page_past_the_end(self):
        """Volume II's scan stops at page 275 of 558 and this is that case."""
        self.assertEqual(self.reader.lines("fixture", 999), [])

    def test_a_build_that_never_downloaded_the_extraction(self):
        absent = pagetext.Scan(
            key="gone", title="A book", url="https://example.invalid/b.pdf",
            pdf_path=os.path.join(self.dir, "absent.pdf"),
            reading=pagetext.LAYOUT,
            text_path=os.path.join(self.dir, "absent.layout.txt"))
        self.assertFalse(absent.has_text)
        self.assertEqual(pagetext.Reader([absent]).lines("gone", 1), [])

    def test_only_scans_whose_pages_can_be_shown_are_offered(self):
        self.assertEqual([s.key for s in self.reader.available()], ["fixture"])


class TheKeysThatGoIntoAddresses(unittest.TestCase):
    """A viewer key is written into exported files and must not drift.

    A key names a file on disk and appears in every link that opens it.  If one
    changed between builds, links written by the last build would point at
    nothing -- silently, because a missing local file is not an error the way a
    dead URL is.
    """

    def test_every_scan_the_pipeline_downloads_has_a_key(self):
        keys = [s.key for s in pagetext.scans()]
        self.assertEqual(len(keys), len(set(keys)), "keys must be unique")
        for expected in ("miletic-I", "miletic-II", "miletic-III",
                         "mg64-BiH", "mg64-Hrv", "mg64-Voj"):
            self.assertIn(expected, keys)

    def test_a_key_is_safe_to_use_as_a_file_name(self):
        for scan in pagetext.scans():
            with self.subTest(key=scan.key):
                self.assertRegex(scan.key, r"^[A-Za-z0-9_-]+$")

    def test_addresses_come_from_the_acquisition_layer(self):
        """Never retyped here; see :mod:`export.sourcelink` on why."""
        from acquire import books, mg64 as mg64_acquire
        found = {s.key: s.url for s in pagetext.scans()}
        self.assertEqual(found["miletic-I"], books.get("knjiga1").pdf_url)
        self.assertEqual(found["mg64-BiH"], mg64_acquire.url_for("BiH"))


if __name__ == "__main__":
    unittest.main()
