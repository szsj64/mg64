# -*- coding: utf-8 -*-
"""The page over a folder: what it must find, and what it must never claim.

:mod:`export.index_page` is the only thing in this package a reader consults
*instead of* opening the files.  That makes two of its failures serious in a way
an ordinary rendering bug is not.

**Missing the finding.**  A folder assembled out of two builds looks exactly
like a folder from one, and the whole reason this page exists is to say so.  A
banner that failed to appear would leave the reader more confident than before
they opened it.  So the mixed case is tested from both ends: that the warning
appears and names every build and which files carry it, and that it does *not*
appear when the folder really is uniform.

**Claiming provenance it does not have.**  A digest shown for a file that never
recorded one, or a stamped date shown for what is really a copy's modification
time, would be a fabrication in the one column a reader is meant to trust.  The
tests below check that an unrecorded file gets a dash and is marked as inferred,
and that a file the manifest names but that is no longer in the folder is
reported as gone rather than quietly dropped.

And one plainer requirement, which is easy to lose to a later edit: the page is
opened with ``file://`` from a copied directory, so every link in it must be
relative and must resolve, and nothing in it may reach the network.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import unittest

from export import index_page, manifest


def _put(path: str, text: str = "x") -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf8") as handle:
        handle.write(text)


class AFolderWithSomethingOfEachKind(unittest.TestCase):
    """A small folder shaped like a real one, indexed once for every test."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="indexpage")
        _put(os.path.join(cls.tmp, "cases.xlsx"))
        _put(os.path.join(cls.tmp, "cases.html"))
        _put(os.path.join(cls.tmp, "main.pdf"))
        _put(os.path.join(cls.tmp, "img", "age_heaping.png"))
        _put(os.path.join(cls.tmp, "pairs", "a__b.html"))
        _put(os.path.join(cls.tmp, "scans", "miletic-I.html"))
        _put(os.path.join(cls.tmp, "__pycache__", "junk.pyc"))
        _put(os.path.join(cls.tmp, "reports", "dq_audit_report.txt"))
        _put(os.path.join(cls.tmp, "reports", "dq_audit_stats.json"),
             json.dumps({"_provenance": {"code_digest": "f" * 64}}))
        manifest.record(os.path.join(cls.tmp, "cases.xlsx"), kind="workbook",
                        title="cases.xlsx", note="The cases.", rows=1800)
        manifest.record(os.path.join(cls.tmp, "cases.html"), kind="case page",
                        title="cases.html", note="The same cases.", rows=1800)
        manifest.record(os.path.join(cls.tmp, "pairs", "a__b.html"),
                        kind="linkage page", title="a__b", note="Pairs.",
                        rows=7)
        cls.path = index_page.write(cls.tmp)
        with open(cls.path, encoding="utf8") as handle:
            cls.page = handle.read()
        cls.items = index_page.collect(cls.tmp)
        cls.by_path = {item.path: item for item in cls.items}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    # ---------------------------------------------------------- what it finds

    def test_it_finds_the_files_in_every_folder_below_it(self):
        for name in ("cases.xlsx", "cases.html", "main.pdf",
                     "img/age_heaping.png", "pairs/a__b.html",
                     "reports/dq_audit_report.txt",
                     "reports/dq_audit_stats.json"):
            with self.subTest(file=name):
                self.assertIn(name, self.by_path)

    def test_it_leaves_out_the_scan_viewers_and_the_bookkeeping(self):
        # The viewers are the interior of the pages that link to them; the
        # manifest and the index are not artifacts anybody was sent.
        for name in ("scans/miletic-I.html", "__pycache__/junk.pyc",
                     manifest.FILENAME, index_page.FILENAME,
                     f"pairs/{manifest.FILENAME}"):
            with self.subTest(file=name):
                self.assertNotIn(name, self.by_path)

    def test_the_recorded_files_come_first_in_the_order_recorded(self):
        top = [item.path for item in self.items if "/" not in item.path]
        self.assertEqual(top[:2], ["cases.xlsx", "cases.html"])

    # -------------------------------------------------------- what it says

    def test_a_recorded_file_carries_what_its_writer_recorded(self):
        item = self.by_path["cases.xlsx"]
        self.assertEqual((item.kind, item.rows, item.note),
                         ("workbook", 1800, "The cases."))
        self.assertTrue(item.recorded)
        self.assertEqual(len(item.digest), manifest.DIGEST_CHARS)

    def test_an_unrecorded_file_is_described_from_its_name(self):
        self.assertEqual(self.by_path["img/age_heaping.png"].kind, "figure")
        self.assertEqual(self.by_path["main.pdf"].kind, "manuscript")
        self.assertEqual(self.by_path["reports/dq_audit_report.txt"].kind,
                         "analysis report")

    def test_an_unrecorded_file_claims_no_build_and_says_its_date_is_inferred(self):
        item = self.by_path["img/age_heaping.png"]
        self.assertEqual(item.digest, "")
        self.assertFalse(item.recorded)
        self.assertIn("&mdash;", self.page)

    def test_a_stats_file_gives_up_the_digest_the_analysis_stamped_on_it(self):
        # Written by analysis.runner, not by this package, and it is what lets
        # a mixture between an analysis and an export be caught at all.
        item = self.by_path["reports/dq_audit_stats.json"]
        self.assertEqual(item.digest, "f" * manifest.DIGEST_CHARS)
        self.assertTrue(item.recorded)

    def test_every_row_says_in_a_sentence_what_the_file_is(self):
        for item in self.items:
            with self.subTest(file=item.path):
                self.assertTrue(item.kind)

    # ----------------------------------------------------- file:// and links

    def test_every_link_is_relative_and_resolves_inside_the_folder(self):
        hrefs = re.findall(r'href="([^"]+)"', self.page)
        self.assertTrue(hrefs)
        for href in hrefs:
            with self.subTest(href=href):
                self.assertFalse(href.startswith("/"), "absolute path")
                self.assertNotIn("..", href)
                self.assertTrue(
                    os.path.exists(os.path.join(self.tmp, href)), href)

    def test_nothing_on_the_page_asks_the_network_for_anything(self):
        for reach in ("http://", "https://", "//cdn", "@import", "<iframe"):
            with self.subTest(reach=reach):
                self.assertNotIn(reach, self.page)

    def test_the_style_is_in_the_file_and_not_beside_it(self):
        self.assertIn("<style>", self.page)
        self.assertNotIn("<link", self.page)

    def test_it_does_not_record_itself(self):
        # A row for the index would go stale the moment anything else was
        # exported into the folder, and would go stale looking exactly like the
        # mixed-build finding the page exists to report.
        self.assertNotIn(index_page.FILENAME,
                         [entry.file for entry in manifest.read(self.tmp)])


class WhenOneArtefactIsEightHundredFiles(unittest.TestCase):
    """The person browser is a front door, not eight hundred artifacts.

    It writes its contents page as ``index.html`` -- the name a browser opens
    when it is pointed at a folder, which is exactly why both it and this module
    chose it.  So the folder has to be indexed without listing its shards and
    without overwriting its front page, and both of those are one careless edit
    away from breaking silently.
    """

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="indexpage")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.people = os.path.join(self.tmp, "people")
        for name in ("index.html", "io_15.html", "an_02.html", "sv_01.html"):
            _put(os.path.join(self.people, name), "x" * 100)
        manifest.record(os.path.join(self.people, "index.html"),
                        kind="person browser", title="index.html",
                        note="Everyone.", rows=822114)
        _put(os.path.join(self.tmp, "cases.xlsx"))
        self.items = index_page.collect(self.tmp)
        self.by_path = {item.path: item for item in self.items}

    def test_only_the_front_door_gets_a_row(self):
        self.assertIn("people/index.html", self.by_path)
        for shard in ("people/io_15.html", "people/an_02.html"):
            with self.subTest(file=shard):
                self.assertNotIn(shard, self.by_path)

    def test_the_files_behind_it_are_counted_on_its_row(self):
        item = self.by_path["people/index.html"]
        self.assertEqual(item.inside, 3)
        self.assertEqual(item.inside_bytes, 300)
        page = index_page.render(self.items, "t")
        self.assertIn("3 further files it opens", page)

    def test_the_folders_own_totals_still_count_them(self):
        # A reader checking a folder against what they were sent counts what is
        # on the disk, not what this page gave a row to.
        page = index_page.render(self.items, "t")
        self.assertIn("5 files", page)

    def test_the_rule_does_not_apply_to_the_folder_being_indexed(self):
        # Otherwise indexing a folder would hide the folder.
        _put(os.path.join(self.tmp, index_page.FILENAME))
        manifest.record(os.path.join(self.tmp, index_page.FILENAME),
                        kind="page", title="i", note="n")
        self.assertIn("cases.xlsx",
                      {item.path for item in index_page.collect(self.tmp)})

    def test_writing_into_such_a_folder_is_refused_rather_than_clobbering(self):
        with self.assertRaises(ValueError):
            index_page.write(self.people)
        with open(os.path.join(self.people, "index.html"),
                  encoding="utf8") as handle:
            self.assertEqual(handle.read(), "x" * 100)

    def test_the_refusal_is_reported_as_a_message_and_not_as_a_crash(self):
        self.assertEqual(index_page.main(["-d", self.people]), 1)


class WhenTheFolderIsMixed(unittest.TestCase):
    """The finding this page exists for, from both ends."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="indexpage")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        for name in ("a.html", "b.html", "c.html"):
            _put(os.path.join(self.tmp, name))
            manifest.record(os.path.join(self.tmp, name), kind="page",
                            title=name, note="n", rows=1)

    def _restamp(self, name: str, digest: str) -> None:
        path = os.path.join(self.tmp, manifest.FILENAME)
        with open(path, encoding="utf8") as handle:
            entries = json.load(handle)
        for entry in entries:
            if entry["file"] == name:
                entry["digest"] = digest
        with open(path, "w", encoding="utf8") as handle:
            json.dump(entries, handle)

    def test_one_build_is_reported_as_one_build_and_not_warned_about(self):
        page = index_page.render(index_page.collect(self.tmp), "t")
        self.assertIn("One build", page)
        self.assertNotIn("Mixed folder", page)

    def test_two_builds_are_warned_about_at_the_top(self):
        self._restamp("b.html", "0" * manifest.DIGEST_CHARS)
        items = index_page.collect(self.tmp)
        page = index_page.render(items, "t")
        self.assertIn("Mixed folder: 2 different builds", page)
        # Before the table, so that it cannot be scrolled past.
        self.assertLess(page.index("Mixed folder"), page.index("<tbody>"))

    def test_the_warning_names_every_build_and_the_files_carrying_it(self):
        self._restamp("b.html", "0" * manifest.DIGEST_CHARS)
        page = index_page.render(index_page.collect(self.tmp), "t")
        warning = page[page.index("Mixed folder"):page.index("<tbody>")]
        self.assertIn("0" * manifest.DIGEST_CHARS, warning)
        self.assertIn("b.html", warning)
        self.assertIn("2 files", warning)

    def test_the_builds_are_listed_with_the_commonest_first(self):
        self._restamp("b.html", "0" * manifest.DIGEST_CHARS)
        found = index_page.digests(index_page.collect(self.tmp))
        self.assertEqual(len(found), 2)
        self.assertNotEqual(found[0], "0" * manifest.DIGEST_CHARS)

    def test_a_folder_recording_no_build_at_all_is_said_to_record_none(self):
        os.remove(os.path.join(self.tmp, manifest.FILENAME))
        page = index_page.render(index_page.collect(self.tmp), "t")
        self.assertIn("records no build", page)
        # Not "one build": an absence must not read as an agreement.
        self.assertNotIn("One build", page)


class WhenAFileHasGoneMissing(unittest.TestCase):
    """A folder that lost a file on the way is what the index is for."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="indexpage")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        _put(os.path.join(self.tmp, "gone.xlsx"))
        manifest.record(os.path.join(self.tmp, "gone.xlsx"), kind="workbook",
                        title="gone.xlsx", note="n", rows=5)
        os.remove(os.path.join(self.tmp, "gone.xlsx"))
        self.items = index_page.collect(self.tmp)

    def test_it_is_still_listed(self):
        self.assertEqual([item.path for item in self.items], ["gone.xlsx"])
        self.assertTrue(self.items[0].missing)

    def test_the_page_says_it_is_not_there_rather_than_linking_to_nothing(self):
        page = index_page.render(self.items, "t")
        self.assertIn("not in this folder", page)
        self.assertNotIn('href="gone.xlsx"', page)


if __name__ == "__main__":
    unittest.main()
