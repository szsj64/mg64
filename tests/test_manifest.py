# -*- coding: utf-8 -*-
"""The provenance sidecar, and the one thing it must never do.

:mod:`export.manifest` exists so that a folder of files someone was sent can be
checked at a glance, and :mod:`export.index_page` turns what it records into
that check.  Two failures would make the whole arrangement worse than nothing.

**Clobbering somebody else's file.**  The acquire drivers and
:mod:`linkkit.fetch` keep the download provenance of a fifty-megabyte scan in
``build/manifest.json``, and that record cannot be rebuilt without the network.
This module writes ``exports.json`` for exactly that reason, and refuses to
overwrite a file of the wrong shape even under its own name.  The tests below
say so twice, because the day somebody renames :data:`~export.manifest.FILENAME`
back is the day this matters.

**Reporting a digest that is not the one the file was written by.**  A
provenance column that is merely plausible is worse than an absent one: it
invites the comparison it cannot support.  So the entry is stamped when the file
is written, not when the index is built, and the exporters are checked here for
actually doing it -- one exporter that forgot would leave a row in the index
looking exactly like the rows that did not.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import unittest

from analysis.runner import code_digest
from export import manifest


class WhatAnEntryRecords(unittest.TestCase):
    """One file, one record, and everything a reader needs from it."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="manifest")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.path = os.path.join(self.tmp, "cases.xlsx")

    def test_it_says_what_the_file_is_and_which_build_wrote_it(self):
        entry = manifest.record(self.path, kind="workbook", title="cases.xlsx",
                                note="The cases.", rows=17)
        self.assertEqual(entry.file, "cases.xlsx")
        self.assertEqual(entry.kind, "workbook")
        self.assertEqual(entry.rows, 17)
        self.assertEqual(entry.digest, code_digest()[:manifest.DIGEST_CHARS])
        self.assertEqual(len(entry.digest), manifest.DIGEST_CHARS)

    def test_the_time_is_utc_so_two_folders_can_be_ordered(self):
        entry = manifest.record(self.path, kind="workbook", title="c",
                                note="n")
        self.assertTrue(entry.written.endswith("+00:00"), entry.written)

    def test_the_name_is_the_files_own_not_the_path_it_was_written_by(self):
        # The pair must survive the folder being renamed or moved, which an
        # absolute path recorded here would not.
        entry = manifest.record(self.path, kind="workbook", title="c", note="n")
        self.assertNotIn(os.sep, entry.file)

    def test_it_lands_beside_the_file_it_describes(self):
        manifest.record(self.path, kind="workbook", title="c", note="n")
        self.assertTrue(
            os.path.exists(os.path.join(self.tmp, manifest.FILENAME)))

    def test_reading_it_back_gives_what_was_written(self):
        manifest.record(self.path, kind="workbook", title="c", note="n",
                        rows=3)
        self.assertEqual(manifest.read(self.tmp),
                         [manifest.read(self.tmp)[0]])
        entry, = manifest.read(self.tmp)
        self.assertEqual((entry.file, entry.kind, entry.rows),
                         ("cases.xlsx", "workbook", 3))


class WritingTheSameFolderTwice(unittest.TestCase):
    """A folder written twice must read as a folder, not as a log."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="manifest")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def _record(self, name: str, rows: int) -> None:
        manifest.record(os.path.join(self.tmp, name), kind="workbook",
                        title=name, note="n", rows=rows)

    def test_a_second_write_of_one_file_replaces_its_entry(self):
        self._record("a.xlsx", 1)
        self._record("b.xlsx", 2)
        self._record("a.xlsx", 99)
        entries = manifest.read(self.tmp)
        self.assertEqual([one.file for one in entries], ["a.xlsx", "b.xlsx"])
        self.assertEqual(entries[0].rows, 99)

    def test_the_other_entries_survive_it(self):
        self._record("a.xlsx", 1)
        self._record("b.xlsx", 2)
        self._record("a.xlsx", 99)
        self.assertEqual(manifest.read(self.tmp)[1].rows, 2)


class WhenTheManifestCannotBeTrusted(unittest.TestCase):
    """Reading is forgiving; writing is not."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="manifest")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.here = os.path.join(self.tmp, manifest.FILENAME)

    def _put(self, text: str) -> None:
        with open(self.here, "w", encoding="utf8") as handle:
            handle.write(text)

    def test_a_folder_with_no_manifest_has_no_entries_and_is_not_an_error(self):
        self.assertEqual(manifest.read(self.tmp), [])

    def test_unreadable_json_reads_as_empty_rather_than_stopping_the_index(self):
        self._put("{not json")
        self.assertEqual(manifest.read(self.tmp), [])

    def test_an_entry_missing_a_file_name_is_skipped_not_guessed_at(self):
        self._put(json.dumps([{"kind": "workbook"},
                              {"file": "a", "kind": "workbook", "title": "a",
                               "note": "n"}]))
        self.assertEqual([one.file for one in manifest.read(self.tmp)], ["a"])

    def test_a_field_this_version_does_not_know_is_dropped_not_fatal(self):
        # A manifest written by a later build must not stop an earlier index.
        self._put(json.dumps([{"file": "a", "kind": "k", "title": "t",
                               "note": "n", "invented_later": 1}]))
        self.assertEqual([one.file for one in manifest.read(self.tmp)], ["a"])

    def test_writing_refuses_to_overwrite_a_file_of_another_shape(self):
        # This is the download provenance's shape: an object keyed by artifact.
        self._put(json.dumps({"knjiga1/pdf": {"sha256": "abc"}}))
        with self.assertRaises(ValueError):
            manifest.record(os.path.join(self.tmp, "cases.xlsx"),
                            kind="workbook", title="c", note="n")
        with open(self.here, encoding="utf8") as handle:
            self.assertEqual(json.load(handle), {"knjiga1/pdf":
                                                 {"sha256": "abc"}})

    def test_the_name_it_writes_is_not_the_download_manifests(self):
        # linkkit.fetch and the acquire drivers own build/manifest.json, and an
        # exporter aimed at build/ must not land on top of it.
        self.assertNotEqual(manifest.FILENAME, "manifest.json")


class EveryExporterRecordsWhatItWrote(unittest.TestCase):
    """The index can only be as complete as the exporters make it."""

    #: Every module in the package that writes a file a reader keeps.  A new
    #: exporter added without a ``manifest.record`` call is a row missing from
    #: the index and no error anywhere, which is why this is a list and not a
    #: glance.
    EXPORTERS = ("workbook", "html_workbook", "review_tool", "pair_workbook",
                 "pair_page", "person_browser", "postgres", "source_browser",
                 "overview", "agreement_page", "checked", "source_pair")

    #: Everything else in the package, each with the reason it records nothing.
    #: Spelled out rather than inferred, because every rule that could be
    #: written to tell the two groups apart -- has a ``main``, has an ``--out``,
    #: opens a file for writing -- is true of ``pdfview`` too, and ``pdfview``
    #: is the one module that genuinely must not appear on an index.
    NOT_EXPORTERS = {
        "__init__": "the package.",
        "casebook": "chooses the cases; writes nothing.",
        "htmlkit": "the shared page furniture.",
        "grid": "the table pages' engine; the pages that use it record.",
        "i18n": "the four languages.",
        "index_page": "reads the manifests; recording itself would be circular.",
        "manifest": "this.",
        "pagetext": "reads scan text.",
        "pairbook": "builds the pairs; writes nothing.",
        "pdfview": "the scan viewers, which are the interior of the pages that "
                   "link to them and are not an artifact on their own.",
        "personbook": "builds the person index; writes nothing.",
        "sourcelink": "where a citation points.",
        "variants": "writes a sidecar under reports/, not into exports/. It "
                    "is read by two exporters and never opened by a reader, "
                    "so an entry for it on the index would offer a file there "
                    "is nothing to do with.",
    }

    def test_each_of_them_calls_record(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for name in self.EXPORTERS:
            with self.subTest(exporter=name):
                path = os.path.join(root, "export", f"{name}.py")
                with open(path, encoding="utf8") as handle:
                    text = handle.read()
                self.assertRegex(text, r"from export import [^\n]*manifest")
                self.assertIn("manifest.record(", text)

    def test_nothing_else_in_the_package_quietly_records_or_fails_to(self):
        # The two lists above must between them account for the directory, so
        # that a module added later is a failing test rather than a silent
        # omission from every index built afterward.
        root = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "export")
        found = {name[:-3] for name in os.listdir(root)
                 if name.endswith(".py")}
        self.assertEqual(found, set(self.EXPORTERS) | set(self.NOT_EXPORTERS))
        for name in sorted(self.NOT_EXPORTERS):
            with self.subTest(module=name):
                with open(os.path.join(root, f"{name}.py"),
                          encoding="utf8") as handle:
                    self.assertNotIn("manifest.record(", handle.read())


if __name__ == "__main__":
    unittest.main()
