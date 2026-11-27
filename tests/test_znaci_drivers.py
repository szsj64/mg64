# -*- coding: utf-8 -*-
"""The drivers of the znaci pipeline: download, extract, segment, parse.

The first three are the stages nothing downstream can hold to account, because
by the time a parser runs they have already happened and their output looks the
same whether or not they were right.  A download that quietly served a re-scan,
an extraction that silently dropped a part, a segmentation that read the index
instead of the roster -- each of them produces a build that parses, reports and
tabulates without complaint.

What they have in common is that their *return code* is the finding.  The work
they do is fetching bytes and running ``pdftotext``; the judgment they make is
whether what came back is what was pinned, and that judgment is what these
tests exercise.  So the network and the PDF extractor are replaced with stubs
throughout -- not to make the tests fast, but because the byte-fetching is not
what is being tested and a test that needed the live site would be testing
znaci.org's uptime.

The fourth, :mod:`acquire.znaci.persons`, is tested here only as a driver: what
it writes, how it counts and when it fails.  What it *reads* out of an entry is
tested against the books themselves in ``test_znaci_persons.py``.

Nothing here touches the real build directory: every case redirects the
stage's own output constant into a temporary directory.
"""

from __future__ import annotations

import csv
import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest import mock

from acquire.znaci import download as D
from acquire.znaci import extract as X
from acquire.znaci import entries as E
from acquire.znaci import persons as P
from acquire.znaci import rosters as R
from acquire.znaci import segment as S
from linkkit import pdftext as T


def part(name, *, pages=2, size=1000, sha="ab" * 32, label=None):
    return R.Part(url=f"https://znaci.org/{name}", sha256=sha,
                  size_bytes=size, pages_pdf=pages, label=label)


#: A two-page book with one fighter to a page.  Both names run past
#: :data:`acquire.znaci.entries.MIN_ENTRY_CHARS`, which a bare "BABIĆ Ivo"
#: does not, and both are set the way the default layout reads: surname in
#: capitals, the rest left alone.
TWO_PAGES = ["BABIĆ Ivo Petrov\n", "CVITKOVIĆ Ante Marko\n"]

#: The same book with its two lists declared, which four of the forty-four have.
SECTIONED = E.Layout(sections=(("POGINULI BORCI", 1, 1),
                               ("ŽRTVE TERORA", 2, 2)))


def roster(rid="test", *, parts=None, kind="combat", script="latin",
           landing_url=None, predecessor_records=10):
    return R.Roster(id=rid, kind=kind, script=script, title="A Book",
                    parts=tuple(parts if parts is not None else [part("a.pdf")]),
                    predecessor_records=predecessor_records,
                    landing_url=landing_url)


class ATemporaryBuild(unittest.TestCase):
    """Redirects every path the three stages read and write through.

    Two kinds have to be redirected separately.  Each stage builds its own
    output directory once, at import time, from ``R.BUILD``, so a later patch
    of ``R.BUILD`` cannot reach those -- they are patched one by one, which is
    also the honest test of the constant itself.  :attr:`R.Part.path`, on the
    other hand, is a property and reads ``R.BUILD`` afresh every time, so it
    follows the patch and is the only way to put a stand-in scan where stage 2
    will look for it.
    """

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="znaci-drivers-")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        for target, name, value in (
                (R, "BUILD", self.tmp),
                (X, "TEXT_DIR", os.path.join(self.tmp, "text")),
                (S, "ENTRY_DIR", os.path.join(self.tmp, "entries")),
                (D, "MANIFEST", os.path.join(self.tmp, "manifest.json"))):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def pdf(self, name, pages=("page one text", "page two text")):
        """A file on disk standing in for a downloaded scan, plus its pages."""
        path = os.path.join(self.tmp, "pdf", name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(b"%PDF-1.4\n")
        return path, list(pages)

    def run_main(self, fn, argv):
        """Run a stage's ``main`` and return (exit code, what it printed)."""
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(out):
            rc = fn(argv)
        return rc, out.getvalue()


# --------------------------------------------------------------- stage 2

class TheTextOfARosterIsLiftedOnce(ATemporaryBuild):
    """:func:`acquire.znaci.extract.process` and its reuse rule.

    The rule is that the page map is written *last*, so its presence is the
    signal that the text file beside it is complete.  That is the whole
    protection against a run interrupted halfway through a twenty-three part
    roster: a short text file with no page map is replaced, a short text file
    with a page map would not be, and there is no such thing.
    """

    def setUp(self):
        super().setUp()
        self.r = roster(parts=[part("a.pdf", pages=2)])
        self.pdf("a.pdf")

    def extract(self, pages=("aaa", "bbb"), **kw):
        with mock.patch.object(X, "_pdf_part_pages", return_value=list(pages)):
            return X.process(self.r, **kw)

    def test_the_pages_are_written_with_a_form_feed_between_them(self):
        """Which is what :func:`load_pages` reads back, and nothing else."""
        self.extract()
        with open(X.text_path(self.r), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "aaa" + T.FORMFEED + "bbb")
        self.assertEqual(X.load_pages(self.r), ["aaa", "bbb"])

    def test_a_second_run_reuses_what_the_first_wrote(self):
        first = self.extract()
        with mock.patch.object(X, "_pdf_part_pages") as never:
            again = X.process(self.r)
        never.assert_not_called()
        self.assertEqual(again, first)

    def test_overwrite_re_extracts(self):
        self.extract()
        with mock.patch.object(X, "_pdf_part_pages",
                               return_value=["ccc", "ddd"]) as again:
            X.process(self.r, overwrite=True)
        again.assert_called_once()
        self.assertEqual(X.load_pages(self.r), ["ccc", "ddd"])

    def test_a_text_file_without_a_page_map_is_not_reused(self):
        """The half-finished run. It is why the map is written second."""
        self.extract()
        os.remove(X.pagemap_path(self.r))
        with mock.patch.object(X, "_pdf_part_pages",
                               return_value=["e"]) as again:
            X.process(self.r)
        again.assert_called_once()

    def test_verbose_says_which_file_it_read_and_when_it_read_none(self):
        """A twenty-three part roster reusing a build looks exactly like a
        twenty-three part roster being extracted, unless it says so."""
        _, first = self.run_main(lambda _: self.extract(verbose=True), [])
        self.assertIn("a.pdf", first)
        _, again = self.run_main(lambda _: X.process(self.r, verbose=True), [])
        self.assertIn("exists; reusing", again)
        self.assertIn(X.text_path(self.r), again)

    def test_a_missing_scan_names_the_command_that_fetches_it(self):
        """Rather than a bare FileNotFoundError from somewhere deeper."""
        with self.assertRaises(FileNotFoundError) as caught:
            X.process(roster(parts=[part("gone.pdf")]))
        self.assertIn("acquire.znaci.download", str(caught.exception))


class ThePartsAreNumberedFromOneAcrossTheWholeRoster(ATemporaryBuild):
    """The arithmetic nothing downstream can check.

    A parser handed the wrong page still produces records; they are simply
    attributed to a scan that does not contain them.  So the spans are pinned
    here against a roster deliberately built out of unequal parts.
    """

    def test_each_part_records_the_span_it_contributed(self):
        r = roster(parts=[part("a.pdf", pages=3, label="I"),
                          part("b.pdf", pages=1, label="II")])
        for p in r.parts:
            self.pdf(os.path.basename(p.url))
        pages = {"a.pdf": ["a1", "a2", "a3"], "b.pdf": ["b1"]}
        with mock.patch.object(X, "_pdf_part_pages",
                               side_effect=lambda p: pages[p.filename]):
            rep = X.process(r)
        self.assertEqual([(p["first_page"], p["last_page"])
                          for p in rep["parts"]], [(1, 3), (4, 4)])
        self.assertEqual(rep["pages_extracted"], 4)
        self.assertEqual(X.page_source(rep, 4),
                         {"filename": "b.pdf", "label": "II", "page_in_part": 1})

    def test_the_html_source_is_one_page_and_its_pin_is_absent(self):
        """Inventing page breaks at some character count is inventing evidence."""
        r = roster(parts=[R.Part(url="https://znaci.org/x.htm", sha256="0" * 64,
                                 size_bytes=10, pages_pdf=None)])
        path, _ = self.pdf("x.htm")
        with open(path, "wb") as fh:
            fh.write(b"<meta charset=utf-8><p class=MsoNormal>BABI\xc4\x86 Ivo</p>")
        rep = X.process(r)
        self.assertEqual(rep["pages_extracted"], 1)
        self.assertIsNone(rep["pages_pinned"])
        self.assertEqual(X.load_pages(r), ["BABIĆ Ivo"])


class WhatStageTwoReportsAndWhatItRefuses(ATemporaryBuild):
    """The exit code is the finding.

    A page count that differs from the pin cannot happen to a file whose
    SHA-256 matched, so reaching it means the extractor is wrong rather than
    the download -- which is worth a 2 and not a line of output.  A thin text
    layer is the opposite: it is a property of the file znaci.org serves, and
    saying so is the job.
    """

    def main(self, r, pages, argv=("-r", "test")):
        self.pdf("a.pdf")
        with mock.patch.object(R, "ROSTERS", {r.id: r}), \
                mock.patch.object(X, "_pdf_part_pages", return_value=list(pages)):
            return self.run_main(X.main, list(argv))

    def test_a_page_count_that_differs_from_the_pin_fails(self):
        rc, said = self.main(roster(parts=[part("a.pdf", pages=5)]),
                             ["only", "two"])
        self.assertEqual(rc, 2)
        self.assertIn("page count differs from the pin", said)

    def test_a_thin_text_layer_warns_and_does_not_fail(self):
        rc, said = self.main(roster(parts=[part("a.pdf", pages=2)]),
                             ["x" * 400, ""])
        self.assertEqual(rc, 0)
        self.assertIn("WARN thin text layer", said)

    def test_a_full_text_layer_says_nothing(self):
        rc, said = self.main(roster(parts=[part("a.pdf", pages=2)]),
                             ["x" * 400, "y" * 400])
        self.assertEqual(rc, 0)
        self.assertNotIn("WARN", said)
        self.assertIn("2/2 pages", said)

    def test_restricting_by_kind_and_by_id_takes_the_intersection(self):
        """``-k victim -r 1`` is a narrowing, not a widening."""
        one = roster("1", kind="victim")
        two = roster("2", kind="combat")
        self.pdf("a.pdf")
        with mock.patch.object(R, "ROSTERS", {"1": one, "2": two}), \
                mock.patch.object(X, "_pdf_part_pages", return_value=["x", "y"]):
            rc, said = self.run_main(X.main, ["-k", "victim", "-r", "2"])
        self.assertEqual(rc, 0)
        self.assertNotIn("[2]", said)
        self.assertNotIn("[1]", said)


# --------------------------------------------------------------- stage 3a

class TheEntriesAreWrittenOnePerLine(ATemporaryBuild):
    """:func:`acquire.znaci.segment.process`.

    ``section`` is written only by the books that print more than one list.  A
    reader who sees the key knows the entry came from that heading; a reader
    who does not see it is not being told that the information is missing,
    because there is none to have.  Writing it as a null everywhere would say
    the second thing while meaning the first.
    """

    def segment(self, pages, layout, rid="test"):
        r = roster(rid)
        with mock.patch.object(S.extract, "load_pages", return_value=pages):
            got = S.process(r, layout)
        with open(S.entries_path(rid), encoding="utf-8") as fh:
            return got, [json.loads(line) for line in fh if line.strip()]

    def test_a_book_with_no_headings_writes_no_section_key(self):
        got, lines = self.segment(TWO_PAGES, E.Layout(pages=(1, 2)))
        self.assertEqual(len(got), 2)
        self.assertTrue(all("section" not in line for line in lines))
        self.assertEqual([line["index"] for line in lines], [1, 2])
        self.assertEqual([line["page"] for line in lines], [1, 2])
        self.assertEqual([line["text"] for line in lines],
                         ["BABIĆ Ivo Petrov", "CVITKOVIĆ Ante Marko"])

    def test_a_book_with_headings_carries_them_on_every_entry(self):
        got, lines = self.segment(TWO_PAGES, SECTIONED)
        self.assertEqual([line.get("section") for line in lines],
                         ["POGINULI BORCI", "ŽRTVE TERORA"])


class SegmentingNothingIsAlwaysAFault(ATemporaryBuild):
    """Exit 2, and the message says which of the two things to look at.

    No book in this corpus is empty, so a roster that yields no entries is a
    page range that missed the list or an entry test that matches nothing --
    never a fact about the book.
    """

    def main(self, pages, layout, **kw):
        r = roster("test", **kw)
        with mock.patch.object(R, "ROSTERS", {"test": r}), \
                mock.patch.object(S.layouts, "LAYOUTS", {"test": layout}), \
                mock.patch.object(S.layouts, "get", return_value=layout), \
                mock.patch.object(S.extract, "load_pages", return_value=pages):
            return self.run_main(S.main, [])

    def test_no_entries_at_all_exits_two(self):
        rc, said = self.main(["nothing here at all\n"], E.Layout(pages=(1, 1)))
        self.assertEqual(rc, 2)
        self.assertIn("FAIL no entries", said)

    def test_the_reference_count_is_printed_as_a_difference_and_a_share(self):
        """"1,020 against 1,020" and "1,020 against 1,530" read differently.

        The reference extraction's number is a second opinion with a known provenance,
        and it is not a target -- see :mod:`acquire.znaci.layouts`.
        """
        rc, said = self.main(TWO_PAGES, E.Layout(pages=(1, 2)),
                             predecessor_records=4)
        self.assertEqual(rc, 0)
        self.assertIn("entries     2 (reference 4, -2, -50.0%)", said)

    def test_the_span_asked_for_is_printed_beside_the_pages_that_answered(self):
        """A span that overshoots into the index is invisible in the total."""
        rc, said = self.main(TWO_PAGES + ["\n"], E.Layout(pages=(1, 3)))
        self.assertIn("pages       1-2 of 1-3", said)

    def test_the_sections_are_counted_only_where_there_is_more_than_one(self):
        """A book with one list has nothing to break down and says nothing."""
        rc, said = self.main(TWO_PAGES, SECTIONED)
        self.assertEqual(rc, 0)
        self.assertIn("sections    POGINULI BORCI 1, ŽRTVE TERORA 1", said)
        _, plain = self.main(TWO_PAGES, E.Layout(pages=(1, 2)))
        self.assertNotIn("sections", plain)

    def test_the_show_option_prints_entries_and_changes_nothing_else(self):
        r = roster("test")
        layout = E.Layout(pages=(1, 1))
        with mock.patch.object(R, "ROSTERS", {"test": r}), \
                mock.patch.object(S.layouts, "get", return_value=layout), \
                mock.patch.object(S.extract, "load_pages",
                                  return_value=TWO_PAGES[:1]):
            rc, said = self.run_main(S.main, ["-r", "test", "-n", "1", "-v"])
        self.assertEqual(rc, 0)
        self.assertIn("BABIĆ Ivo Petrov", said)
        self.assertIn(S.entries_path("test"), said)


# ---------------------------------------------------------------- stage 4

class WhatTheParseWritesAndWhatItCounts(ATemporaryBuild):
    """:mod:`acquire.znaci.persons` as a driver, not as a reader of books.

    Which fields it manages to fill out of a given book is a fact about the
    book and is tested entry by entry elsewhere.  What is tested here is the
    part that would go wrong the same way for all forty-four: that every entry
    the segmenter cut reaches the CSV, that the report's percentages are of the
    entries actually read, and that a roster which yields nothing is a failure
    rather than a quiet zero.
    """

    def setUp(self):
        super().setUp()
        # on every part of the stage that holds it (the stage is split into
        # modules, and patching only the facade writes into the real build:
        # each module that imported the name holds its own binding)
        for module in (P, *P.PARTS):
            if not hasattr(module, "PERSON_DIR"):
                continue
            patch = mock.patch.object(module, "PERSON_DIR",
                                      os.path.join(self.tmp, "persons"))
            patch.start()
            self.addCleanup(patch.stop)

    def entries(self, *texts):
        """Write a segmenter's output for roster ``test`` and return the roster."""
        os.makedirs(S.ENTRY_DIR, exist_ok=True)
        with open(S.entries_path("test"), "w", encoding="utf-8") as fh:
            for i, text in enumerate(texts, 1):
                fh.write(json.dumps({"index": i, "page": 1, "text": text},
                                    ensure_ascii=False) + "\n")
                # A blank line between records, because a JSONL file written by
                # something else may carry them and skipping them is the rule
                # this stage states.
                fh.write("\n")
        return roster("test")

    def rows(self, *texts):
        return P.parse_roster(self.entries(*texts))

    def main(self, *texts, argv=("-r", "test")):
        r = self.entries(*texts)
        with mock.patch.object(R, "ROSTERS", {"test": r}):
            return self.run_main(P.main, list(argv))

    def test_every_entry_the_segmenter_cut_becomes_a_row(self):
        """Including the ones this stage cannot read a name out of.

        An entry the segmenter was sure enough of to cut is a person the book
        printed, so a row it cannot parse is a defect of this stage and is
        recorded as one.  Dropping it would hide that, and would also lose the
        only copy of the printed text outside the scan.
        """
        rows = self.rows("BABIĆ Ivo, rođen 1920.", "???")
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0].surname, "BABIĆ")
        self.assertIn("name_incomplete", rows[1].flags)

    def test_the_csv_carries_one_line_per_row_under_the_declared_header(self):
        rows = self.rows("BABIĆ Ivo, rođen 1920.")
        path = P.write_rows("test", rows)
        with open(path, encoding="utf-8") as fh:
            written = list(csv.DictReader(fh))
        self.assertEqual(path, P.persons_path("test"))
        self.assertEqual(list(written[0]), P.FIELDS)
        self.assertEqual(written[0]["surname"], "BABIĆ")

    def test_the_report_states_each_field_as_a_count_and_a_share(self):
        rc, said = self.main("BABIĆ Ivo, rođen 1920.", "???")
        self.assertEqual(rc, 0)
        self.assertIn("2 entries", said)
        self.assertIn("1 named ( 50.0%)", said)
        self.assertIn("1 dated ( 50.0%)", said)
        self.assertIn("TOTAL", said)

    def test_a_roster_that_yields_no_rows_exits_two(self):
        """Which is the empty entries file, and no book in this corpus is empty."""
        rc, said = self.main()
        self.assertEqual(rc, 2)
        self.assertIn("0 entries", said)

    def test_the_default_is_every_roster_that_has_been_segmented(self):
        """Two of the forty-six are deliberately never segmented.

        Their absence is that refusal reaching this stage rather than a missing
        file, so the driver reads the entries directory instead of the registry
        and says nothing about the two.
        """
        r = self.entries("BABIĆ Ivo, rođen 1920.")
        with mock.patch.object(R, "ROSTERS", {"test": r, "unsegmented": roster(
                "unsegmented")}):
            rc, said = self.run_main(P.main, [])
        self.assertEqual(rc, 0)
        self.assertIn("test", said)
        self.assertNotIn("unsegmented", said)

    def test_verbose_prints_the_printed_text_beside_what_was_read_from_it(self):
        rc, said = self.main("BABIĆ Ivo, rođen 1920.", argv=("-r", "test", "-v"))
        self.assertEqual(rc, 0)
        self.assertIn("'BABIĆ Ivo'", said)
        self.assertIn("-> BABIĆ / Ivo /", said)


# --------------------------------------------------------------- stage 1

class TheDownloadJudgesWhatCameBack(ATemporaryBuild):
    """The bytes are not the test; the pin is.

    znaci.org re-scans titles from time to time, and a re-scan is a different
    digital copy of the same book -- different page images, different OCR, and
    no guarantee that a parse of it reproduces the corpus this study measured.
    So a SHA-256 that differs from the pinned one is reported and exits 2, and
    the response is to re-measure rather than to edit the pin.
    """

    def fetched(self, *, sha_match=True, integrity=True, pages=2):
        rec = {"bytes": 1000, "sha256": "ab" * 32, "source": "znaci.org",
               "sha256_match": sha_match}
        report = {"ok": integrity, "eof_ok": integrity, "pages": pages}
        return rec, report

    def main(self, r, argv, *, sha_match=True, integrity=True, pages=2,
             toc_fails=False):
        rec, report = self.fetched(sha_match=sha_match, integrity=integrity,
                                   pages=pages)
        toc = mock.Mock(side_effect=SystemExit("404")) if toc_fails else \
            mock.Mock(return_value={"bytes": 12, "source": "znaci.org"})
        with mock.patch.object(R, "ROSTERS", {r.id: r}), \
                mock.patch.object(D.F, "fetch", return_value=rec), \
                mock.patch.object(D.F, "fetch_text", toc), \
                mock.patch.object(D.F, "update_manifest"), \
                mock.patch.object(D.T, "integrity_report", return_value=report):
            return self.run_main(D.main, list(argv))

    def test_a_matching_pin_exits_zero(self):
        rc, said = self.main(roster(), ["-r", "test"])
        self.assertEqual(rc, 0)
        self.assertNotIn("DIFFERS", said)

    def test_a_sha_that_differs_from_the_pin_exits_two_and_says_so(self):
        rc, said = self.main(roster(), ["-r", "test"], sha_match=False)
        self.assertEqual(rc, 2)
        self.assertIn("SHA-256 DIFFERS FROM PINNED VALUE", said)

    def test_a_damaged_pdf_exits_two(self):
        rc, said = self.main(roster(), ["-r", "test"], integrity=False)
        self.assertEqual(rc, 2)
        self.assertIn("WARN  integrity", said)

    def test_a_page_count_that_differs_says_what_changed(self):
        """It can only fire alongside a mismatch; it is here to name the cause."""
        rc, said = self.main(roster(), ["-r", "test"], pages=99)
        self.assertEqual(rc, 2)
        self.assertIn("99 pages, registry says 2", said)

    def test_a_contents_page_that_cannot_be_fetched_is_not_fatal(self):
        """Eleven of these books are served without a landing page at all.

        No roster is parsed out of one: they are kept for provenance, so the
        stage says so and exits 1 rather than losing the scans it did get.
        """
        r = roster(landing_url="https://znaci.org/toc.htm")
        rc, said = self.main(r, ["-r", "test"], toc_fails=True)
        self.assertEqual(rc, 1)
        self.assertIn("toc   FAILED", said)

    def test_a_contents_page_that_is_fetched_is_recorded_like_a_scan(self):
        """In the same manifest, under ``<roster>/toc``.

        It is provenance and not input, but provenance nobody can find again is
        not provenance, so it is pinned where the scans are pinned.
        """
        r = roster(landing_url="https://znaci.org/toc.htm")
        rc, said = self.main(r, ["-r", "test"])
        self.assertEqual(rc, 0)
        self.assertIn("toc", said)
        self.assertIn("12 B  via znaci.org", said)

    def test_no_toc_skips_it_entirely(self):
        r = roster(landing_url="https://znaci.org/toc.htm")
        rc, said = self.main(r, ["-r", "test", "--no-toc"], toc_fails=True)
        self.assertEqual(rc, 0)
        self.assertNotIn("toc", said)

    def test_the_html_source_is_fetched_without_the_pdf_checks(self):
        """There is one such source, and it needs the checks off, not a fork."""
        r = roster(parts=[R.Part(url="https://znaci.org/x.htm", sha256="0" * 64,
                                 size_bytes=10, pages_pdf=None)])
        with mock.patch.object(R, "ROSTERS", {"test": r}), \
                mock.patch.object(D.F, "fetch", return_value=self.fetched()[0]), \
                mock.patch.object(D.F, "update_manifest"), \
                mock.patch.object(D.T, "integrity_report") as never:
            rc, said = self.run_main(D.main, ["-r", "test"])
        never.assert_not_called()
        self.assertEqual(rc, 0)

    def test_the_dry_run_fetches_nothing_and_counts_what_is_cached(self):
        r = roster(parts=[part("a.pdf"), part("b.pdf")])
        with mock.patch.object(R, "ROSTERS", {"test": r}), \
                mock.patch.object(D.F, "fetch") as never:
            rc, said = self.run_main(D.main, ["-r", "test", "-n"])
        never.assert_not_called()
        self.assertEqual(rc, 0)
        self.assertIn("0/2 cached", said)
        self.assertIn("1 rosters, 2 files, 2,000 bytes", said)

    def test_selecting_nothing_is_an_error_and_not_a_silent_success(self):
        r = roster(kind="combat")
        with mock.patch.object(R, "ROSTERS", {"test": r}):
            rc, said = self.run_main(D.main, ["-k", "victim"])
        self.assertEqual(rc, 1)
        self.assertIn("nothing selected", said)


class TheTruncationGuardIsAFractionOfThePin(unittest.TestCase):
    """Why it cannot be a fixed number of bytes.

    The parts run from a 64 KB two-page leaflet to a 51 MB monograph, so any
    single floor either passes everything at the top of that range or rejects
    half the corpus at the bottom.  The pin gives a per-file expectation.
    """

    def test_the_floor_is_read_off_the_pinned_size(self):
        r = roster(parts=[part("a.pdf", size=64_000)])
        with mock.patch.object(R, "ROSTERS", {"test": r}), \
                mock.patch.object(D.F, "fetch") as fetch, \
                mock.patch.object(D.F, "update_manifest"), \
                mock.patch.object(D.T, "integrity_report",
                                  return_value={"ok": True, "eof_ok": True,
                                                "pages": 2}):
            fetch.return_value = {"bytes": 64_000, "sha256": "a", "source": "s",
                                  "sha256_match": True}
            with redirect_stdout(io.StringIO()):
                D.main(["-r", "test"])
        self.assertEqual(fetch.call_args.kwargs["min_bytes"],
                         int(64_000 * D.MIN_FRACTION))

    def test_the_two_ends_of_the_corpus_get_different_floors(self):
        self.assertLess(int(64_000 * D.MIN_FRACTION),
                        int(51_000_000 * D.MIN_FRACTION))


if __name__ == "__main__":
    unittest.main()
