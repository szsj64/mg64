# -*- coding: utf-8 -*-
"""That the per-linkage export says the same thing the analyses do, in their words.

:mod:`export.pairbook` and :mod:`export.pair_workbook` extend to all seventeen
linkages what :mod:`export.casebook` and :mod:`export.workbook` do for one.  Two
kinds of thing can go wrong in that extension and both are guarded here.

*It could come to describe a different corpus from the paper.*  The near-miss
sheet is the risk: "pairs the linkage did not form" is a phrase that could mean
half a dozen things, and an exporter that invented its own meaning would publish
a number nothing in the study states.  It does not invent one --- it uses
:mod:`analysis.person_resolution`'s ``co_named_matcher_declined``, restricted to
one source pair --- and :meth:`TheNearMissesAreTheAnalysisNumber` adds the
seventeen up and requires the total to be that module's figure to the unit.

*It could come to describe the comparison in its own words.*  The whole
vocabulary is imported from :mod:`export.casebook`, and what could not be ---
the six death-place relations, and the two verdicts that have to name their
sources --- is checked against the same forbidden-term regex
:mod:`tests.test_vocabulary` applies to casebook, and for the symmetry that
module's own docstring says was got wrong once already.

The rest is arithmetic that has to be right before a historian opens the file:
the two sides have identical columns, the Excel hyperlink cap is respected
without anything being dropped, and a written workbook reopens with the sheets
and the rows it claims to have.

*And the page beside the workbook could come to describe a third thing.*
:mod:`export.pair_page` shows the same rows through the same
:func:`export.pair_workbook.cell`, and :class:`ThePageIsTheWorkbook` proves it
by **parsing the generated HTML** rather than by grepping it --- the columns,
their order, the row counts and a sampled row are read back out of the document
and compared with the workbook's own, and every translated attribute the page
writes is required to be a key the browser can look up in all four languages.

The corpus-dependent tests skip without a build, as everywhere in this package.
"""

from __future__ import annotations

import collections
import html.parser
import json
import os
import tempfile
import unittest

from analysis import corpus as corpus_module, link_all, person_resolution
from analysis.paths import Paths

from export import casebook, grid, i18n, pairbook, pair_page, pair_workbook
from tests.test_vocabulary import FORBIDDEN

STATS = os.path.join(Paths().analysis, "person_resolution_stats.json")
PAIR_DIR = Paths().pairs


def _has_build() -> bool:
    return os.path.exists(STATS) and os.path.isdir(PAIR_DIR)


class TheRelationIsAboutTwoTexts(unittest.TestCase):
    """Six relations, no verdict among them, and each reachable."""

    def _pair(self, left_place, right_place):
        return ({"death_place": left_place}, {"death_place": right_place})

    def test_both_inside_the_camp_system(self):
        # Two different Jasenovac sites, which is the case the whole
        # campplace module exists for: Mlaka and Jasenovac are not a difference.
        self.assertEqual(pairbook.relation(*self._pair("Mlaka", "Jasenovac")),
                         "both name the Jasenovac sites")

    def test_the_same_place_outside_it(self):
        self.assertEqual(pairbook.relation(*self._pair("Zagreb", "Zagreb")),
                         "both name the same place outside the Jasenovac sites")

    def test_two_different_places_outside_it(self):
        self.assertEqual(pairbook.relation(*self._pair("Zagreb", "Sarajevo")),
                         "they name different places outside the Jasenovac sites")

    def test_one_inside_and_one_outside(self):
        self.assertEqual(
            pairbook.relation(*self._pair("Jasenovac", "Sisak")),
            "one names the Jasenovac sites and the other a place outside them")

    def test_the_mixed_relation_is_symmetric(self):
        """It must not matter which side is which: the phrase names neither.

        The columns show the reader which record said what. A relation that
        changed value when the sides were swapped would be smuggling a
        direction into a column that is not entitled to have one.
        """
        for left, right in (("Jasenovac", "Sisak"), ("Sisak", "Jasenovac"),
                            ("Zagreb", ""), ("", "Zagreb"),
                            ("Zagreb", "Sarajevo"), ("Sarajevo", "Zagreb")):
            with self.subTest(left=left, right=right):
                self.assertEqual(
                    pairbook.relation({"death_place": left},
                                      {"death_place": right}),
                    pairbook.relation({"death_place": right},
                                      {"death_place": left}))

    def test_one_names_a_place_and_the_other_does_not(self):
        # "nepoznato" is a source saying it does not know, not a place: it must
        # not be read as a difference, which would invent a conflict, nor as
        # agreement, which would invent a corroboration.
        for silent in ("", "nepoznato", "N.N.", "-"):
            with self.subTest(silent=silent):
                self.assertEqual(
                    pairbook.relation(*self._pair("Zagreb", silent)),
                    "one names a place and the other does not")

    def test_neither_names_a_place(self):
        self.assertEqual(pairbook.relation(*self._pair("", "nepoznato")),
                         "neither names a place")

    def test_every_declared_relation_is_reachable(self):
        """No dead value in the vocabulary.

        A phrase in :data:`export.pairbook.RELATIONS` that nothing can produce
        would be documented on the ``read first`` sheet and never appear, which
        is a promise the file does not keep.
        """
        produced = {
            pairbook.relation({"death_place": a}, {"death_place": b})
            for a, b in (("Mlaka", "Jasenovac"), ("Zagreb", "Zagreb"),
                         ("Zagreb", "Sarajevo"), ("Jasenovac", "Sisak"),
                         ("Zagreb", ""), ("", ""))}
        self.assertEqual(produced, set(pairbook.RELATION_VALUES))

    def test_relation_never_returns_anything_undeclared(self):
        self.assertEqual(
            tuple(value for value, _text in pairbook.RELATIONS),
            pairbook.RELATION_VALUES)


class TheVocabularyIsStillClosed(unittest.TestCase):
    """The same check :mod:`tests.test_vocabulary` makes of casebook."""

    def test_no_relation_asserts_a_correctness(self):
        for value, explanation in pairbook.RELATIONS:
            with self.subTest(relation=value):
                self.assertIsNone(FORBIDDEN.search(value), value)
                self.assertIsNone(FORBIDDEN.search(explanation), explanation)

    def test_no_relation_calls_a_difference_a_conflict(self):
        """"Conflict" is the word this study spent a section not using.

        It is not in :data:`tests.test_vocabulary.FORBIDDEN` because casebook
        never had occasion to reach for it. This column does, so it is named
        here.

        The values -- what the column prints and what the reader picks from --
        may not carry the word at all. The explanations may, but only in
        denial: one of them exists precisely to say that two sites of the same
        Jasenovac sites are *not* a disagreement, and it cannot say so without
        naming the thing it is denying. So the rule for an explanation is that
        every occurrence sits in a negated sentence.
        """
        words = ("conflict", "contradict", "discrepanc", "disagree")
        for value, explanation in pairbook.RELATIONS:
            with self.subTest(relation=value):
                for word in words:
                    self.assertNotIn(word, value.lower())
                for sentence in explanation.lower().split("."):
                    if any(word in sentence for word in words):
                        self.assertIn("not ", sentence, sentence)

    def test_the_pair_verdicts_carry_no_term_of_correctness(self):
        for verdict in pair_workbook.verdicts_for("zbl", "jms"):
            with self.subTest(verdict=verdict):
                self.assertIsNone(FORBIDDEN.search(verdict), verdict)

    def test_the_two_placement_verdicts_are_worded_symmetrically(self):
        """Built from one template, so the asymmetry is unwritable.

        :mod:`tests.test_vocabulary` records that casebook's pair once read
        "the camp placement" against "the other placement" and passed every
        neutrality test, because the slip was in what one option *left out*.
        The same check is made here on the generated pair.

        Word counts cannot be compared, because the two titles are not the same
        length. What is compared is what is left once each verdict's own source
        title is taken out of it: if the two remainders are the same string,
        the two options say the same thing about different sources, which is
        the whole of the requirement.
        """
        first, second = [v for v in pair_workbook.verdicts_for("zbl", "jms")
                         if "better supported" in v]
        titles = corpus_module.TITLES
        self.assertEqual(first.replace(titles["zbl"], "<source>"),
                         second.replace(titles["jms"], "<source>"),
                         f"{first!r} against {second!r}")
        for verdict in (first, second):
            with self.subTest(verdict=verdict):
                self.assertNotIn("the other", verdict)

    def test_the_four_source_free_verdicts_come_from_casebook_unchanged(self):
        """Not paraphrased: the same strings, so two readers working the case
        workbook and a pair workbook record comparable answers."""
        produced = pair_workbook.verdicts_for("zbl", "jms")
        for index in (0, 1, 4, 5):
            with self.subTest(index=index):
                self.assertEqual(produced[index], casebook.VERDICTS[index])

    def test_the_shared_terms_are_reused_verbatim(self):
        """Three of casebook's five sections are true of any export and are
        reused word for word. Looked up by heading, so that reordering
        ``casebook.TERMS`` cannot silently change which paragraphs land here."""
        shared = dict(casebook.TERMS)
        produced = dict(pair_workbook.terms_for("zbl__jms", 425, 85, False))
        for heading in ("What this file does not say",
                        "What it must not be used for", "Provenance"):
            with self.subTest(heading=heading):
                self.assertEqual(produced[heading], shared[heading])

    def test_the_terms_explain_every_relation_before_the_column_is_met(self):
        sections = dict(pair_workbook.terms_for("zbl__jms", 425, 85, False))
        text = " ".join(sections["The six death-place relations"])
        for value in pairbook.RELATION_VALUES:
            with self.subTest(relation=value):
                self.assertIn(value, text)


class TheTwoSidesAreSymmetric(unittest.TestCase):
    """Neither source is the reference and neither is the one being checked."""

    def test_both_sides_get_the_same_columns_in_the_same_order(self):
        columns = pair_workbook.columns_for("zbl", "jms")
        left = [(key, width) for scope, key, _h, width in columns
                if scope == "left"]
        right = [(key, width) for scope, key, _h, width in columns
                 if scope == "right"]
        self.assertEqual(left, right)
        self.assertEqual(left, [(key, width)
                                for key, _h, width in pair_workbook.LEFT_COLUMNS])

    def test_the_headings_differ_only_by_the_source_they_name(self):
        columns = pair_workbook.columns_for("zbl", "jms")
        left = [h for scope, _k, h, _w in columns if scope == "left"]
        right = [h for scope, _k, h, _w in columns if scope == "right"]
        self.assertEqual([h.replace(" (zbl)", "") for h in left],
                         [h.replace(" (jms)", "") for h in right])

    def test_the_reader_columns_are_last_and_empty(self):
        columns = pair_workbook.columns_for("zbl", "jms")
        self.assertEqual([key for scope, key, _h, _w in columns[-2:]],
                         ["verdict", "notes"])
        row = pairbook.Row(number=1, left=None, right=None, kind="link")
        for _scope, key, _h, _w in columns[-2:]:
            with self.subTest(column=key):
                self.assertEqual(pair_workbook.cell(row, "reader", key), "")


class TheExcelLimitsAreRespected(unittest.TestCase):
    """Measured against Excel's numbers, and nothing truncated to fit."""

    def test_the_declared_caps_are_excels_own(self):
        self.assertEqual(pair_workbook.HYPERLINK_CAP, 65530)
        self.assertEqual(pair_workbook.CELL_CAP, 32767)

    @unittest.skipUnless(_has_build(), "no build")
    def test_the_two_linkages_over_the_cap_are_the_two_expected(self):
        """A row carries two addresses and every record is addressable, so a
        sheet of more than 32,765 pairs exceeds the cap.

        This is the one place the set is written down, on purpose: a tripwire,
        so that a change in which linkages cross the cap is noticed.  Nothing a
        reader sees names them -- the ``read first`` sheet and the pages say
        "the largest linkages" -- so a change here needs no other edit.
        ``miletic__mg64`` is among them because the register's ``Nn`` is read
        as "father unknown" (linkkit.unknown)."""
        from analysis import pairs as pairs_module
        paths = Paths()
        over = []
        for link in link_all.linkages():
            pairset = pairs_module.load(paths, link.left, link.right)
            if len(pairset.links()) * 2 > pair_workbook.HYPERLINK_CAP:
                over.append(link.name)
        self.assertEqual(sorted(over), ["jms__mg64", "miletic__mg64", "znaci__mg64"])

    @unittest.skipUnless(_has_build(), "no build")
    def test_no_sheet_would_exceed_the_row_limit(self):
        with open(STATS, "r", encoding="utf-8") as handle:
            stats = json.load(handle)
        self.assertLess(stats["categories"]["linked"], 1048576)
        self.assertLess(stats["categories"]["co_named_matcher_declined"],
                        1048576)


class TheNearMissesAreTheAnalysisNumber(unittest.TestCase):
    """The export's definition is an analysis's definition, held to the unit.

    This is the test that stops the workbooks describing a different corpus
    from the paper. It is slow -- it keys every record of every source -- and
    it is worth it: the alternative is a number in a released file that nothing
    in the build can be checked against.
    """

    @unittest.skipUnless(_has_build(), "no build")
    def test_the_seventeen_linkages_sum_to_the_declined_category(self):
        paths = Paths()
        corpus = corpus_module.Corpus(paths)
        total = 0
        for link in link_all.linkages():
            _links, _review, misses = pairbook.build(link.name, paths, corpus)
            total += len(misses)
        with open(STATS, "r", encoding="utf-8") as handle:
            stated = json.load(handle)["categories"][
                "co_named_matcher_declined"]
        self.assertEqual(total, stated)


class AWrittenWorkbookSaysWhatItClaims(unittest.TestCase):
    """Write it, reopen it with a different library, and check what is in it."""

    LINKAGE = "zbl__jms"

    @classmethod
    def setUpClass(cls):
        if not _has_build():
            raise unittest.SkipTest("no build")
        paths = Paths()
        cls.links, cls.review, cls.misses = pairbook.build(cls.LINKAGE, paths)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.path = os.path.join(cls.tmp.name, f"{cls.LINKAGE}.xlsx")
        pair_workbook.write(cls.path, cls.LINKAGE, cls.links, cls.review,
                            cls.misses)

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, "tmp"):
            cls.tmp.cleanup()

    def setUp(self):
        import openpyxl
        self.book = openpyxl.load_workbook(self.path)

    def test_the_declared_sheets_are_all_there(self):
        for name in pair_workbook.SHEETS:
            with self.subTest(sheet=name):
                self.assertIn(name, self.book.sheetnames)

    def test_the_vocabulary_sheet_is_present_and_hidden(self):
        sheet = self.book[pair_workbook.VOCABULARY_SHEET]
        self.assertNotEqual(sheet.sheet_state, "visible")

    def test_the_row_counts_are_the_rows_that_were_built(self):
        # -1 for the header row on each.
        self.assertEqual(self.book["pairs"].max_row - 1, len(self.links))
        self.assertEqual(self.book["near misses"].max_row - 1,
                         len(self.misses))

    def test_the_empty_review_sheet_says_it_is_empty(self):
        """An empty sheet with no explanation reads as a bug, and the size of
        the undecided zone is the last thing that should go missing quietly."""
        self.assertEqual(len(self.review), 0)
        note = str(self.book["review zone"].cell(row=2, column=1).value or "")
        self.assertIn("no review zone", note)

    def test_a_sampled_row_carries_both_records(self):
        sheet = self.book["pairs"]
        headings = [c.value for c in sheet[1]]
        row = [c.value for c in sheet[2]]
        found = dict(zip(headings, row))
        left, right = self.LINKAGE.split("__")
        self.assertEqual(found[f"record id ({left})"],
                         self.links[0].left.record_id)
        self.assertEqual(found[f"record id ({right})"],
                         self.links[0].right.record_id)
        self.assertEqual(found["what the two death places are to each other"],
                         self.links[0].death_place_relation)

    def test_the_verdict_column_is_written_empty(self):
        sheet = self.book["pairs"]
        headings = [c.value for c in sheet[1]]
        column = headings.index("verdict (for you to fill in)") + 1
        for row in range(2, min(sheet.max_row, 40) + 1):
            with self.subTest(row=row):
                self.assertIn(sheet.cell(row=row, column=column).value,
                              (None, ""))

    def test_the_sources_sheet_marks_the_two_this_file_compares(self):
        sheet = self.book["sources"]
        marked = {row[0].value: row[2].value for row in sheet.iter_rows(min_row=2)
                  if row[2].value}
        self.assertEqual(marked, {"zbl": "compared in this file (left)",
                                  "jms": "compared in this file (right)"})


#: The attributes the page writes for the browser to translate.  Collected by
#: name rather than by "anything starting data-" so that a new attribute has to
#: be added here deliberately, together with the test that its values resolve.
TRANSLATED = ("data-paircol", "data-rel", "data-kind", "data-i18n",
              "data-fields", "data-source", "data-tally", "data-count-key")


class _Page(html.parser.HTMLParser):
    """The generated page, read back as tables, headings and attributes.

    Parsed rather than searched with a regular expression, because what is
    being checked is the *document*: that a heading exists, that the table
    under it has these columns in this order, and that its rows are those
    rows. A substring search would pass on a page whose tags never closed.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        #: One entry per ``table.rows``: its tally target, headings and rows.
        self.tables = []
        #: One entry per ``h2`` that carries an id: the id.
        self.headings = []
        #: Every id the document defines, for checking the tally targets.
        self.ids = set()
        #: Attribute name -> every value it takes anywhere on the page.
        self.attrs = collections.defaultdict(list)
        self._table = None
        self._row = None
        self._cell = None

    def handle_starttag(self, tag, attrs):
        got = dict(attrs)
        if "id" in got:
            self.ids.add(got["id"])
        for name in TRANSLATED:
            if name in got:
                self.attrs[name].append(got[name])
        if tag == "table":
            self._table = ({"tally": got.get("data-tally", ""),
                            "headings": [], "rows": []}
                           if "rows" in (got.get("class") or "").split()
                           else None)
            if self._table is not None:
                self.tables.append(self._table)
        elif tag == "h2" and "id" in got:
            self.headings.append(got["id"])
        elif tag == "tr" and self._table is not None:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag):
        if tag == "table":
            self._table = None
        elif tag in ("td", "th") and self._cell is not None:
            self._row.append("".join(self._cell).strip())
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if not self._table["headings"]:
                self._table["headings"] = self._row
            else:
                self._table["rows"].append(self._row)
            self._row = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


class ThePageIsTheWorkbook(unittest.TestCase):
    """The page shows the workbook's rows, in its columns, in its words.

    The point of :mod:`export.pair_page` is that the two files can never
    describe different builds, and the only cheap way to guarantee that is for
    one row builder to feed both. These tests read the guarantee back out of
    the generated document.
    """

    LINKAGE = "zbl__jms"

    @classmethod
    def setUpClass(cls):
        if not _has_build():
            raise unittest.SkipTest("no build")
        cls.links, cls.review, cls.misses = pairbook.build(cls.LINKAGE, Paths())
        cls.text = pair_page.render(cls.LINKAGE, cls.links, cls.review,
                                    cls.misses)
        cls.page = _Page()
        cls.page.feed(cls.text)
        # The rows are a data block drawn by the browser
        # (export.grid); the markup carries the headings and the data the rows.
        cls.data = grid.read_payload(cls.text)
        cls.rows = {table["id"]: grid.decoded_rows(cls.data, table["id"])
                    for table in cls.data["tables"]}
        cls.shown = [c for c, col in enumerate(cls.data["cols"])
                     if "a" not in col]
        # Every value a cell of the page carries, for the vocabulary checks.
        for rows in cls.rows.values():
            for row in rows:
                for value in row:
                    if isinstance(value, list) and value:
                        if value[0] == "R":
                            cls.page.attrs["data-rel"].append(value[1])
                        elif value[0] == "K":
                            cls.page.attrs["data-kind"].append(value[1])
                        elif value[0] in ("F", "FA"):
                            cls.page.attrs["data-fields"].append(value[1])
        cls.columns = tuple(
            column for column in pair_workbook.columns_for(
                *cls.LINKAGE.split("__"))
            if column[0] != pair_page.NOT_SHOWN)

    def test_the_three_tables_are_the_workbooks_three_row_sheets(self):
        # The fourth table, the pairs formed only at a wider birth-year
        # tolerance, is the page's alone and only where the tolerance sidecar
        # exists (this page is built without one); it is not a workbook sheet.
        self.assertEqual([table_id for table_id, _h, _e in pair_page.TABLES[:3]],
                         self.page.headings)
        self.assertEqual(pair_page.TABLES[3][0], "wider")
        # The workbook's five sheets are those three plus the terms and the
        # source list, which the page carries as blocks rather than as tables.
        self.assertEqual(len(pair_page.TABLES[:3]),
                         len(pair_workbook.SHEETS) - 2)

    def test_every_tally_points_at_an_element_that_exists(self):
        for table in self.page.tables:
            with self.subTest(tally=table["tally"]):
                self.assertIn(table["tally"], self.page.ids)

    def test_the_columns_are_the_workbooks_minus_the_two_it_cannot_keep(self):
        expected = [heading for _s, _k, heading, _w in self.columns]
        for index, table in enumerate(self.page.tables):
            with self.subTest(table=index):
                self.assertEqual(table["headings"], expected)
        self.assertEqual([self.data["cols"][c]["i"] for c in self.shown],
                         [f"{scope}.{key}" for scope, key, _h, _w in self.columns])
        self.assertNotIn("verdict",
                         self.page.attrs["data-paircol"])
        self.assertNotIn("notes", self.page.attrs["data-paircol"])

    def test_the_row_counts_are_the_rows_that_were_built(self):
        counts = {"pairs": len(self.links), "misses": len(self.misses),
                  "review": len(self.review)}
        written = {table_id: len(rows) for table_id, rows in self.rows.items()
                   if rows}
        # Every table with rows has its heading, its tally and its table.
        self.assertEqual({table["tally"].replace("tally-", "")
                          for table in self.page.tables}, set(written))
        self.assertEqual(written,
                         {k: v for k, v in counts.items() if v})

    def test_an_empty_table_says_it_is_empty_rather_than_going_missing(self):
        """The size of the undecided zone is the last thing that should be
        able to disappear quietly; see :mod:`export.pair_workbook`."""
        self.assertEqual(len(self.review), 0)
        self.assertIn("review", self.page.headings)
        self.assertIn("review_none", self.page.attrs["data-i18n"])

    def test_a_sampled_row_is_the_workbooks_row(self):
        plain = ("number", "name", "father", "birth_year", "birth_place",
                 "death_place", "record_id", "method")
        first = self.rows["pairs"][0]
        for index, (scope, key, _h, _w) in enumerate(self.columns):
            if key not in plain:
                continue
            with self.subTest(scope=scope, column=key):
                self.assertEqual(
                    grid.plain(first[self.shown[index]]),
                    str(pair_workbook.cell(self.links[0], scope, key)))

    def test_the_two_sides_are_marked_and_named_by_their_own_tags(self):
        left, right = self.LINKAGE.split("__")
        self.assertEqual(sorted(set(self.page.attrs["data-source"])),
                         sorted({left, right}))
        for key in ("source_shown_first", "source_shown_second"):
            with self.subTest(mark=key):
                self.assertIn(key, self.page.attrs["data-i18n"])

    def test_every_translated_attribute_resolves_in_all_four_languages(self):
        """A ``data-`` key the browser cannot look up shows the reader the raw
        key, in English, in the middle of a Croatian page."""
        tables = {
            "data-paircol": lambda code: i18n.PAIR_COLUMN_HEADINGS[code],
            "data-rel": i18n.relations,
            "data-kind": lambda code: i18n.PLACE_KIND[code],
            "data-i18n": lambda code: i18n.bundle(code)["ui"],
        }
        for attr, table_for in tables.items():
            values = sorted(set(self.page.attrs[attr]))
            self.assertTrue(values, f"{attr} appears nowhere on the page")
            for code in i18n.CODES:
                table = table_for(code)
                for value in values:
                    with self.subTest(attr=attr, lang=code, value=value):
                        self.assertIn(value, table)

    def test_every_field_name_the_page_lists_is_one_the_browser_knows(self):
        for raw in set(self.page.attrs["data-fields"]):
            for field in [f for f in raw.split(",") if f]:
                for code in i18n.CODES:
                    with self.subTest(field=field, lang=code):
                        self.assertIn(field, i18n.FIELD_NAMES[code])

    def test_the_notice_is_the_workbooks_notice_written_for_a_page(self):
        """Same function, same linkage, one medium apart -- so the page cannot
        come to state a different number of pairs from the file beside it."""
        page_notice = pair_workbook.terms_for(
            self.LINKAGE, len(self.links), len(self.misses), False,
            medium="page")
        for _heading, paragraphs in page_notice:
            for paragraph in paragraphs:
                with self.subTest(paragraph=paragraph[:40]):
                    self.assertIn(html.escape(paragraph), self.text)


if __name__ == "__main__":
    unittest.main()
