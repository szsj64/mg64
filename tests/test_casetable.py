# -*- coding: utf-8 -*-
"""The flat table of cases: ``export.casebook --table PATH``.

The other three exporters -- the workbook, the HTML worklist and the review
tool -- each produce something to be read by a person.  This one produces
something to be read by a program, and it exists because the answer to "which
pairs differ about the death place?" ought to be a file rather than a screen of
output piped somewhere.

Two properties are pinned here and they are the ones that would rot quietly.
The first is that the row count equals the case count, so that a truncated
write is not mistaken for a smaller study.  The second is that the verdict
column is written and left EMPTY.  That column is this package's abstention
made mechanical: the export says what each of two sources states and never
which is right, and a future change that helpfully pre-filled it would turn a
worklist into an accusation without any test failing.

Fixtures are constructed here rather than loaded from a build, so that the test
runs on a checkout with no data -- which is the state the repository is
published in.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import csv
import os
import shutil
import tempfile
import unittest

from analysis import adjudicate
from export import casebook, sourcelink


def _case(number=1, name="Marija Kova\u010dina", ident=adjudicate.L_THREE,
          evidence=()):
    """One case with every field populated enough to be recognizable in a cell.

    The diacritics are not decoration: they are what the encoding test below
    is about, and a fixture spelled in ASCII would let a regression through.
    """
    link = sourcelink.Link(url="https://example.invalid/a.pdf#page=7",
                           opens="a scan", exact=True, scan="fixture", page="7")
    return casebook.Case(
        number=number, identification=ident,
        corroborating=("father_name", "birth_year"),
        via_alternative=("birth_place",),
        list_id="jms/000001", list_name=name, list_father="Ivan",
        list_birth_year="1901", list_birth_place="Sisak",
        list_statement="places the death at Jasenovac",
        list_statement_parts=("camp", "Jasenovac", False),
        list_citation="Jasenovac Memorial Site, list of individual victims",
        list_contested=(), list_contributing=(), list_link=link,
        register_id="mg64/000002", register_name=name, register_father="Ivan",
        register_birth_year="1901", register_birth_place="Sisak",
        register_statement="names another place of death: \u0110akovo",
        register_statement_parts=("place", "\u0110akovo", False),
        register_citation="1964 register of war victims, p. 12",
        register_link=None,
        evidence=list(evidence))


def _evidence(corroborating=()):
    return casebook.Evidence(
        source="miletic", record_id="miletic/000003", name="Marija K.",
        corroborating=tuple(corroborating), statement="", citation="c",
        link=None)


class WriteDelimited(unittest.TestCase):
    """:func:`export.casebook.write_delimited`."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="jrl-casetable-")
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)

    def _read(self, path, delimiter=","):
        with open(path, "r", encoding="utf-8-sig", newline="") as fh:
            return list(csv.DictReader(fh, delimiter=delimiter))

    def test_one_row_per_case_and_the_count_is_returned(self):
        cases = [_case(number=n) for n in (1, 2, 3)]
        path = os.path.join(self.dir, "cases.csv")
        self.assertEqual(casebook.write_delimited(cases, path), 3)
        self.assertEqual(len(self._read(path)), 3)

    def test_the_header_is_exactly_the_declared_columns_in_order(self):
        path = os.path.join(self.dir, "cases.csv")
        casebook.write_delimited([_case()], path)
        with open(path, "r", encoding="utf-8-sig", newline="") as fh:
            header = next(csv.reader(fh))
        self.assertEqual(tuple(header), casebook.DELIMITED_COLUMNS)

    def test_the_verdict_column_is_written_and_left_empty(self):
        """The abstention, made mechanical.

        A column that is present says the reader is expected to fill it in; a
        column that is filled in would say this package had reached a view
        about which of two compilations is right, which it never does.
        """
        path = os.path.join(self.dir, "cases.csv")
        casebook.write_delimited([_case(), _case(number=2)], path)
        rows = self._read(path)
        self.assertIn("verdict", rows[0])
        for row in rows:
            self.assertEqual(row["verdict"], "")

    def test_both_statements_are_present_in_every_row(self):
        """Neither side may be dropped: a row carrying one statement would be
        a claim about the other."""
        path = os.path.join(self.dir, "cases.csv")
        casebook.write_delimited([_case()], path)
        row = self._read(path)[0]
        self.assertEqual(row["list_says"], "places the death at Jasenovac")
        self.assertEqual(row["register_says"],
                         "names another place of death: \u0110akovo")
        self.assertTrue(row["list_citation"])
        self.assertTrue(row["register_citation"])

    def test_diacritics_survive_the_round_trip(self):
        path = os.path.join(self.dir, "cases.csv")
        casebook.write_delimited([_case()], path)
        row = self._read(path)[0]
        self.assertEqual(row["list_name"], "Marija Kova\u010dina")

    def test_a_tsv_extension_gives_tabs(self):
        """Chosen by extension rather than by a second flag.  Asserted because
        a reader who asked for a .tsv and got commas would not notice until a
        column containing a comma split in two."""
        path = os.path.join(self.dir, "cases.tsv")
        casebook.write_delimited([_case()], path)
        with open(path, "r", encoding="utf-8-sig") as fh:
            first = fh.readline()
        self.assertIn("\t", first)
        self.assertNotIn(",", first)
        self.assertEqual(len(self._read(path, delimiter="\t")), 1)

    def test_a_missing_address_is_an_empty_cell_not_the_word_none(self):
        """Four of the ten sources publish no per-entry address.  The register
        side of the fixture has none, and ``None`` printed into a cell would be
        read as a value."""
        path = os.path.join(self.dir, "cases.csv")
        casebook.write_delimited([_case()], path)
        row = self._read(path)[0]
        self.assertEqual(row["register_url"], "")
        self.assertTrue(row["list_url"])

    def test_the_independent_evidence_split_matches_the_report(self):
        """analysis.adjudicate counts "names the person" apart from "touches
        the name only", and the table has to make the same distinction or a
        reader adding up the column will not reconcile with the paper."""
        path = os.path.join(self.dir, "cases.csv")
        casebook.write_delimited([
            _case(number=1, evidence=[_evidence(("birth_year",))]),
            _case(number=2, evidence=[_evidence()]),
            _case(number=3),
        ], path)
        rows = self._read(path)
        self.assertEqual(rows[0]["independent_beyond_the_name"], "yes")
        self.assertEqual(rows[1]["independent_beyond_the_name"], "")
        self.assertEqual(rows[1]["independent_sources"], "miletic")
        self.assertEqual(rows[2]["independent_sources"], "")

    def test_the_identification_is_written_out_in_words(self):
        """The label constants are internal; a table read by someone who does
        not have this package open needs the sentence."""
        path = os.path.join(self.dir, "cases.csv")
        casebook.write_delimited([_case(ident=adjudicate.L_SHARED)], path)
        self.assertEqual(self._read(path)[0]["identification"],
                         adjudicate.LABEL_TEXT[adjudicate.L_SHARED])

    def test_a_missing_parent_directory_is_created(self):
        path = os.path.join(self.dir, "not", "there", "cases.csv")
        self.assertEqual(casebook.write_delimited([_case()], path), 1)
        self.assertTrue(os.path.exists(path))

    def test_no_cases_still_writes_a_header(self):
        """An empty worklist is a result, and a zero-byte file is not
        distinguishable from a failed run."""
        path = os.path.join(self.dir, "cases.csv")
        self.assertEqual(casebook.write_delimited([], path), 0)
        with open(path, "r", encoding="utf-8-sig", newline="") as fh:
            self.assertEqual(tuple(next(csv.reader(fh))),
                             casebook.DELIMITED_COLUMNS)


class PublishedCaseCount(unittest.TestCase):
    """The drift check: this build's count against the last published one."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="jrl-casetable-")
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)

    def _paths(self, contents=None):
        from analysis.paths import Paths
        paths = Paths(self.dir)
        os.makedirs(paths.analysis, exist_ok=True)
        if contents is not None:
            with open(os.path.join(paths.analysis, "adjudicate_stats.json"),
                      "w", encoding="utf8") as fh:
                fh.write(contents)
        return paths

    def test_it_reads_the_published_figure(self):
        paths = self._paths(
            '{"differing_pairs": {"pairs_where_the_two_lists_differ": 1800}}')
        self.assertEqual(casebook.published_case_count(paths), 1800)

    def test_an_unanalysed_build_is_not_an_error(self):
        """Reading the linkage does not require the analyses to have been run,
        and a command that failed here would fail on a fresh build doing
        exactly what it is meant to do."""
        self.assertIsNone(casebook.published_case_count(self._paths()))

    def test_a_damaged_stats_file_is_not_an_error_either(self):
        self.assertIsNone(casebook.published_case_count(self._paths("{ not json")))

    def test_a_stats_file_without_the_key_gives_nothing_rather_than_zero(self):
        """Zero would be a claim that no pairs differ, which is the opposite of
        not knowing."""
        self.assertIsNone(
            casebook.published_case_count(self._paths('{"differing_pairs": {}}')))


if __name__ == "__main__":
    unittest.main()
