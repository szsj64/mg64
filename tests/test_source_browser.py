# -*- coding: utf-8 -*-
"""The source browsers: that the table in the page is the table in the build.

:mod:`export.source_browser` does one thing that can go wrong silently.  It does
not write the records into the page; it writes a *dictionary* of the distinct
values of each column and then one base-36 index per cell, and the page puts
them back together.  An encoder and a decoder that disagree by one produce a
page that renders perfectly, filters convincingly, and shows every reader the
wrong column.  There is no way to notice that by looking at it.

So the first half of this module is a round trip.  Whatever went in must come
out: same rows, same order, same strings, cell for cell, for a set of records
built to carry every awkward thing the ten real sources contain -- an empty
field, a field that is empty on every record, a list, a number that is not a
number on every row, a Cyrillic name, a value with a tab in it.

The second half is the page itself, driven in a real browser, and it is skipped
when Playwright is not installed or no browser has been built.  Three of the
things it checks cannot be checked any other way:

  * **The search folds the way the study folds.**  ``fold`` exists twice, once
    in Python to order the dictionaries and once in JavaScript to answer the
    search box, and they must agree or a sorted column will be searched with
    the wrong key.  The test runs both over the same names and compares.
  * **A filter counts what Python counts.**  The page filters a dictionary and
    then walks integers; the test walks the records.  Two different routes to
    one number.
  * **A sort orders what Python orders.**  The page sorts a text column by
    comparing codes, which is only correct because the dictionary was written
    sorted -- an assumption that no longer holds the moment somebody changes
    the order values are numbered in, and nothing else would catch it.

The browser half needs a built page.  It uses whatever
``export.source_browser`` writes for a small synthetic source into a temporary
directory, so it does not need the corpus either.

Fixture entries are constructed: the repository quotes no real
person's record except the cases the paper itself names.
"""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import tempfile
import unittest

from export import htmlkit, manifest
from export import source_browser as sb


def _record(source, rid, **fields):
    extra = fields.pop("extra", {})
    record = {"source": source, "record_id": rid, "extra": extra}
    record.update(fields)
    return record


#: A source shaped like the awkward parts of the real ten.
SAMPLE = [
    _record("test", "t/0", surname="Jovanović", name="Ratimir", birth_year="1911",
            birth_place="Zemun", death_place="Jasenovac", fate="ubijen",
            sex="", extra={"serial": "1", "flags": ["a", "b"],
                           "roster": "First", "empty": ""}),
    _record("test", "t/1", surname="Јовановић", name="Ратимир", birth_year="1911",
            birth_place="Земун", death_place="", fate="ubijen",
            extra={"serial": "2a", "flags": [], "roster": "First",
                   "empty": ""}),
    _record("test", "t/2", surname="Žanić", name="Mirela", birth_year="",
            birth_place="Šibenik", death_place="Stara Gradiška", fate="",
            extra={"serial": "3", "flags": ["c"], "roster": "Second",
                   "empty": ""}),
    _record("test", "t/3", surname="Đuranović", name="Teodor", birth_year="1899",
            birth_place="Zemun", death_place="Jasenovac", fate="strijeljan",
            extra={"serial": "4", "flags": [], "roster": "Second",
                   "empty": ""}),
    _record("test", "t/4", surname="Abafi", name="Kornel\twith a tab",
            birth_year="1920", birth_place="", death_place="Jasenovac",
            fate="ubijen", extra={"serial": "5", "flags": [],
                                  "roster": "Second", "empty": ""}),
]


def _decode(text, width):
    """Take the page's base-36 block apart the way the page's script does."""
    rows = []
    for line in text.strip().splitlines():
        if not line:
            continue
        codes = [int(part, 36) for part in line.split(",")]
        assert len(codes) == width, (len(codes), width)
        rows.append(codes)
    return rows


class TheFoldIsNamenormsAndNotAnother(unittest.TestCase):
    """What ``fold`` must do, spelled out, because two files depend on it."""

    def test_cyrillic_becomes_latin(self):
        self.assertEqual(sb.fold("Јовановић"), sb.fold("Jovanović"))

    def test_the_croatian_letters_lose_their_marks(self):
        for written, plain in (("Žanić", "zanic"), ("Šibenik", "sibenik"),
                               ("Čačak", "cacak")):
            self.assertEqual(sb.fold(written), plain)

    def test_the_stroked_d_is_folded_too(self):
        """The one a decomposition would miss; see :data:`LATIN_FOLD`."""
        self.assertEqual(sb.fold("Đuranović"), "duranovic")

    def test_it_stops_short_of_a_comparison_key(self):
        """``prepare_name`` merges j into i.  A search box must not."""
        self.assertNotEqual(sb.fold("Jovan"), sb.fold("Iovan"))

    def test_the_shipped_tables_are_the_ones_it_used(self):
        payload = json.loads(sb._fold_payload())
        self.assertEqual(payload["cyrillic"]["Ј"], "J")
        self.assertIn(["đ", "d"], payload["latin"])
        self.assertNotIn("j", dict(map(tuple, payload["latin"])))


class TheColumnsAreTheOnesTheSourceFills(unittest.TestCase):

    def setUp(self):
        self.common, self.extras = sb.survey(SAMPLE)

    def test_a_field_no_record_states_is_not_a_column(self):
        self.assertNotIn("sex", self.common)
        self.assertNotIn("father_name", self.common)
        self.assertNotIn("empty", self.extras)

    def test_a_field_one_record_states_is(self):
        self.assertIn("death_place", self.common)
        self.assertIn("fate", self.common)

    def test_the_common_ones_keep_the_order_a_person_is_read_in(self):
        order = [sb.COMMON.index(key) for key in self.common]
        self.assertEqual(order, sorted(order))

    def test_a_list_field_survives_as_a_column(self):
        self.assertIn("flags", self.extras)

    def test_serial_is_not_numeric_because_one_row_says_2a(self):
        columns, _ = sb.encode(SAMPLE)
        by_key = {col.key: col for col in columns}
        self.assertEqual(by_key["serial"].kind, "text")
        self.assertEqual(by_key["birth_year"].kind, "num")

    def test_a_short_column_gets_a_tick_list_and_a_long_one_does_not(self):
        columns, _ = sb.encode(SAMPLE)
        by_key = {col.key: col for col in columns}
        self.assertTrue(by_key["roster"].facet)
        self.assertFalse(by_key["document"].facet)


class TheDictionariesAreSortedAndEmptyIsZero(unittest.TestCase):
    """The page sorts a text column by comparing codes.  This is why it can."""

    @classmethod
    def setUpClass(cls):
        cls.columns, cls.codes = sb.encode(SAMPLE)

    def test_the_empty_value_is_always_code_zero(self):
        for column in self.columns:
            if "" in column.values:
                self.assertEqual(column.values.index(""), 0, column.key)

    def test_every_dictionary_is_in_the_folded_order(self):
        for column in self.columns:
            self.assertEqual(column.values,
                             sorted(column.values, key=sb._sort_key),
                             column.key)

    def test_and_that_order_files_the_marked_letters_with_the_plain_ones(self):
        surnames = [col for col in self.columns if col.key == "surname"][0]
        # The two spellings of Jovanović fold to the same key and so land
        # together, in the middle of the alphabet where the name belongs; the
        # unfolded value then breaks the tie, which puts the Latin form first
        # only because "J" is a smaller code point than "Ј".  That is arbitrary
        # and it is meant to be: what matters is that it is fixed.
        self.assertEqual([v for v in surnames.values if v],
                         ["Abafi", "Đuranović", "Jovanović", "Јовановић",
                          "Žanić"])


class TheRoundTrip(unittest.TestCase):
    """Whatever went into the page must come out of it, cell for cell."""

    @classmethod
    def setUpClass(cls):
        cls.columns, cls.codes = sb.encode(SAMPLE)
        cls.width = len(cls.columns)
        buffer = io.StringIO()
        sb.write_browser(buffer, "test", SAMPLE, cls.columns, cls.codes)
        cls.page = buffer.getvalue()

    def test_the_flat_array_is_one_code_per_cell(self):
        self.assertEqual(len(self.codes), self.width * len(SAMPLE))

    def test_every_code_decodes_to_what_the_record_said(self):
        common, extras = sb.survey(SAMPLE)
        for row, record in enumerate(SAMPLE):
            expected = sb._values_of(record, common, extras)
            got = [self.columns[c].values[self.codes[row * self.width + c]]
                   for c in range(self.width)]
            self.assertEqual(got, expected, record["record_id"])

    def test_the_page_holds_exactly_as_many_rows_as_the_source(self):
        block = re.search(r"<script id=raw type=text/plain>(.*?)</script>",
                          self.page, re.S).group(1)
        rows = _decode(block, self.width)
        self.assertEqual(len(rows), len(SAMPLE))
        for row, codes in enumerate(rows):
            self.assertEqual(codes,
                             list(self.codes[row * self.width:
                                             (row + 1) * self.width]))

    def test_a_tab_inside_a_value_does_not_split_a_link(self):
        """The link column packs two strings into one with a tab.  No other
        column may be read that way, and a value that contains a tab must
        survive as itself."""
        name = [col for col in self.columns if col.key == "name"][0]
        self.assertIn("Kornel\twith a tab", name.values)

    def test_the_page_reaches_nowhere(self):
        for pattern in ("src=", "http-equiv", "fetch(", "XMLHttpRequest"):
            self.assertNotIn(pattern, self.page)

    def test_the_script_is_in_the_page_and_not_beside_it(self):
        self.assertIn("window.BROWSER", self.page)


class TheBase36Table(unittest.TestCase):

    def test_it_agrees_with_python_all_the_way_up(self):
        table = sb._base36_table(5000)
        for number in range(5000):
            self.assertEqual(int(table[number], 36), number)

    def test_and_the_first_thirty_six_are_single_characters(self):
        table = sb._base36_table(40)
        self.assertEqual(table[0], "0")
        self.assertEqual(table[35], "z")
        self.assertEqual(table[36], "10")


class TheFrontDoor(unittest.TestCase):
    """It lists the intersection of what was recorded and what is there."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="sourcebrowser")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for name, rows in (("romano", 4435), ("cendo", 18126)):
            path = os.path.join(self.tmp, name + ".html")
            with open(path, "w") as handle:
                handle.write("x" * 100)
            manifest.record(path, kind=sb.KIND, title=name,
                            note=sb.NOTES[name], rows=rows)
        self.path = sb.write_front_door(self.tmp)

    def _page(self):
        with open(self.path, encoding="utf8") as handle:
            return handle.read()

    def test_it_names_every_page_the_folder_holds(self):
        page = self._page()
        self.assertIn("romano.html", page)
        self.assertIn("cendo.html", page)
        self.assertIn("22,561", page)          # the two counts, added up

    def test_and_names_no_page_it_does_not(self):
        page = self._page()
        for absent in ("mg64.html", "jms.html", "znaci.html"):
            self.assertNotIn(absent, page)

    def test_a_page_written_by_an_earlier_run_stays_in_the_door(self):
        """Rebuilding one source must not drop the other nine off the index."""
        path = os.path.join(self.tmp, "zbl.html")
        with open(path, "w") as handle:
            handle.write("x")
        manifest.record(path, kind=sb.KIND, title="zbl", note="", rows=3586)
        sb.write_front_door(self.tmp)
        page = self._page()
        for present in ("romano.html", "cendo.html", "zbl.html"):
            self.assertIn(present, page)

    def test_a_page_that_has_been_deleted_is_dropped_from_it(self):
        os.remove(os.path.join(self.tmp, "cendo.html"))
        sb.write_front_door(self.tmp)
        page = self._page()
        self.assertIn("romano.html", page)
        self.assertNotIn("cendo.html", page)
        self.assertIn("4,435", page)           # and the total is recomputed

    def test_every_link_in_it_resolves_in_the_folder(self):
        for href in re.findall(r"href='([^']+)'", self._page()):
            if href.startswith("../"):
                # The title bar's way back to the export's own index, one
                # folder up; the only link that leaves this folder.
                self.assertEqual(href, "../index.html")
                continue
            self.assertTrue(os.path.exists(os.path.join(self.tmp, href)), href)

    def test_it_records_itself(self):
        """``export.index_page`` reads a folder as one artifact behind one door
        only if the manifest names the door, and the same entry is what stops
        it overwriting this page."""
        entries = {entry.file: entry for entry in manifest.read(self.tmp)}
        self.assertIn(sb.FRONT_DOOR, entries)
        self.assertEqual(entries[sb.FRONT_DOOR].kind, sb.DOOR_KIND)
        self.assertEqual(entries[sb.FRONT_DOOR].rows, 22561)

    def test_but_does_not_list_itself_among_the_sources(self):
        """Which is why the door's kind is not the browsers' kind: it is
        written before it is next read, and a rebuild would otherwise find its
        own entry and give itself a row."""
        sb.write_front_door(self.tmp)
        page = self._page()
        self.assertNotIn(f"href='{sb.FRONT_DOOR}'", page)
        self.assertIn("2 of the study's", page)


# ------------------------------------------------------- in a real browser

def _playwright():
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return None
    return sync_playwright


@unittest.skipUnless(_playwright(), "needs playwright and a browser")
class ThePageDoesWhatTheEncodingPromises(unittest.TestCase):
    """Driven in Chrome, because the decoder is the half that is not tested
    above and a page is the only thing that runs it."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="sourcebrowser")
        cls.columns, codes = sb.encode(SAMPLE)
        path = os.path.join(cls.tmp, "test.html")
        with open(path, "w", encoding="utf8") as handle:
            sb.write_browser(handle, "test", SAMPLE, cls.columns, codes)
        cls._pw = _playwright()().start()
        try:
            cls.browser = cls._pw.chromium.launch(channel="chrome")
        except Exception:                       # no browser on this machine
            cls._pw.stop()
            shutil.rmtree(cls.tmp, True)
            raise unittest.SkipTest("no chrome for playwright to drive")
        cls.page = cls.browser.new_page()
        cls.problems = []
        cls.page.on("pageerror", lambda e: cls.problems.append(str(e)))
        cls.page.on("console", lambda m: cls.problems.append(m.text)
                    if m.type == "error" else None)
        cls.page.goto("file://" + path)
        cls.page.wait_for_function("window.BROWSER !== undefined", timeout=60000)

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "browser", None):
            cls.browser.close()
            cls._pw.stop()
        shutil.rmtree(cls.tmp, True)

    def setUp(self):
        self.page.evaluate("BROWSER.clear()")

    def test_nothing_in_the_page_raised(self):
        self.assertEqual(self.problems, [])

    def test_it_decoded_every_row(self):
        self.assertEqual(self.page.evaluate("BROWSER.count()"), len(SAMPLE))

    def test_every_cell_came_back_as_it_went_in(self):
        self.page.evaluate("BROWSER.sort(0, false)")   # by record_id
        common, extras = sb.survey(SAMPLE)
        for row, record in enumerate(SAMPLE):
            expected = sb._values_of(record, common, extras)
            got = self.page.evaluate(
                "([r, n]) => Array.from({length: n}, (_, c) "
                "=> BROWSER.value(r, c))", [row, len(self.columns)])
            self.assertEqual(got, expected, record["record_id"])

    def _col(self, key):
        return [col.key for col in self.columns].index(key)

    def test_a_year_column_is_counted_one_year_at_a_time(self):
        got = self.page.evaluate("c => BROWSER.yearCounts(c)",
                                 self._col("birth_year"))
        self.assertEqual((got["lo"], got["hi"]), (1899, 1920))
        self.assertEqual(len(got["rows"]), 1920 - 1899 + 1)
        self.assertEqual(got["kept"], 4)          # one record states no year
        counts = {row["year"]: row["n"] for row in got["rows"]}
        self.assertEqual(counts[1911], 2)
        self.assertEqual(counts[1900], 0)         # a gap still holds its place

    def test_the_distribution_of_a_year_column_is_years_and_not_bins(self):
        rows = self.page.evaluate("c => BROWSER.distribution(c).rows",
                                  self._col("birth_year"))
        self.assertEqual([row["label"] for row in rows][:2], ["1899", "1900"])
        self.assertTrue(all("\u2013" not in row["label"] for row in rows))

    def test_a_column_that_is_not_years_is_still_counted_by_value(self):
        rows = self.page.evaluate("c => BROWSER.distribution(c).rows",
                                  self._col("birth_place"))
        self.assertEqual({row["label"] for row in rows},
                         {"Zemun", "\u0417\u0435\u043c\u0443\u043d",
                          "\u0160ibenik", "(empty)"})

    def test_the_year_chart_opens_with_its_marking_offered(self):
        self.page.evaluate("c => BROWSER.chart(c)", self._col("birth_year"))
        self.assertTrue(self.page.evaluate("chart.open"))
        self.assertFalse(self.page.evaluate("cmark.hidden"))
        self.assertEqual(self.page.evaluate("canvas.className"), "years")
        # Drawn, not merely sized: a blank canvas would pass a size check.
        self.assertGreater(len(self.page.evaluate(
            "canvas.toDataURL()")), 5000)
        self.page.evaluate("chart.close()")

    def test_a_column_that_is_not_years_is_not_offered_it(self):
        self.page.evaluate("c => BROWSER.chart(c)", self._col("birth_place"))
        self.assertTrue(self.page.evaluate("cmark.hidden"))
        self.assertEqual(self.page.evaluate("canvas.className"), "")
        self.page.evaluate("chart.close()")

    def test_the_pages_fold_is_this_modules_fold(self):
        words = ["Jovanović", "Јовановић", "Đuranović", "Žanić", "Straße",
                 "Müller", "Шибеник", "ĐURANOVIĆ", "d'Amico", ""]
        got = self.page.evaluate("ws => ws.map(BROWSER.fold)", words)
        self.assertEqual(got, [sb.fold(word) for word in words])

    def test_a_cyrillic_record_is_found_by_its_latin_spelling(self):
        self.assertEqual(self.page.evaluate("BROWSER.search('Jovanovic')"), 2)

    def test_and_the_other_way_round(self):
        self.assertEqual(self.page.evaluate("BROWSER.search('Јовановић')"), 2)

    def test_a_column_filter_counts_what_python_counts(self):
        keys = [col.key for col in self.columns]
        column = keys.index("death_place")
        got = self.page.evaluate("([c, t]) => BROWSER.filter(c, t)",
                                 [column, "jasenovac"])
        wanted = sum(1 for r in SAMPLE
                     if "jasenovac" in sb.fold(sb.cell(r.get("death_place"))))
        self.assertEqual(got, wanted)
        self.assertEqual(got, 3)

    def test_an_exact_filter_is_the_whole_cell(self):
        keys = [col.key for col in self.columns]
        column = keys.index("fate")
        self.page.evaluate("on => BROWSER.exact(on)", True)
        self.assertEqual(
            self.page.evaluate("([c, t]) => BROWSER.filter(c, t)",
                               [column, "ubijen"]), 3)
        self.assertEqual(
            self.page.evaluate("([c, t]) => BROWSER.filter(c, t)",
                               [column, "ubije"]), 0)
        self.page.evaluate("on => BROWSER.exact(on)", False)

    def test_a_range_on_a_numeric_column(self):
        keys = [col.key for col in self.columns]
        column = keys.index("birth_year")
        self.assertEqual(
            self.page.evaluate("([c, a, b]) => BROWSER.range(c, a, b)",
                               [column, 1900, 1915]), 2)
        self.assertEqual(
            self.page.evaluate("([c, a, b]) => BROWSER.range(c, a, b)",
                               [column, None, None]), len(SAMPLE))

    def test_sorting_a_text_column_gives_pythons_order(self):
        keys = [col.key for col in self.columns]
        column = keys.index("surname")
        self.page.evaluate("c => BROWSER.sort(c, false)", column)
        got = self.page.evaluate(
            "([c, n]) => Array.from({length: n}, (_, r) => BROWSER.value(r, c))",
            [column, len(SAMPLE)])
        wanted = sorted((sb.cell(r["surname"]) for r in SAMPLE),
                        key=sb._sort_key)
        self.assertEqual(got, [v for v in wanted if v]
                              + [v for v in wanted if not v])

    def test_an_empty_cell_sorts_to_the_bottom_either_way(self):
        keys = [col.key for col in self.columns]
        column = keys.index("death_place")
        for descending in (False, True):
            self.page.evaluate("([c, d]) => BROWSER.sort(c, d)",
                               [column, descending])
            last = self.page.evaluate("c => BROWSER.value(BROWSER.count()-1, c)",
                                      column)
            self.assertEqual(last, "")

    def test_the_table_draws_only_a_screenful(self):
        drawn = self.page.eval_on_selector_all("#body tr", "e => e.length")
        self.assertLessEqual(drawn, len(SAMPLE) + 2)

    def test_the_document_column_is_a_link_when_there_is_one(self):
        column = [col.key for col in self.columns].index("document")
        value = self.page.evaluate("c => BROWSER.value(0, c)", column)
        self.assertEqual(value, "")   # the synthetic source has no builder

    def test_a_filter_that_matches_nothing_leaves_a_working_page(self):
        self.assertEqual(
            self.page.evaluate("BROWSER.search('zzzzznotthere')"), 0)
        self.assertEqual(
            self.page.eval_on_selector_all("#body tr", "e => e.length"), 0)
        self.assertEqual(self.page.evaluate("BROWSER.clear(); BROWSER.count()"),
                         len(SAMPLE))


# --------------------------------------------------- the name as a link

#: Three of the ten sources publish a page per person.  Shaped as the real
#: records are: the Memorial Site carries the address it was redirected to in
#: ``link``, the two lexicons carry the article's identifier in ``extra``.
PERSONAL = [
    _record("jms", "jms/1", surname="Jovanović", name="Ratimir", name_full="",
            birth_year="1911", link="https://example.invalid/person/1"),
    _record("jms", "jms/2", surname="Žanić", name="Mirela", name_full="",
            birth_year="1920", link="https://example.invalid/person/2"),
]

#: And one that does not: the register's address is a scan page.  Exact -- it
#: lands where the citation says -- but it prints hundreds of other names.
SCANNED = [
    _record("mg64", "mg64/1", surname="Jovanović", name="Ratimir",
            birth_year="1911",
            extra={"file": "Srb.pdf", "page": "412", "column": "left"}),
]


def _page_for(source, records):
    columns, codes = sb.encode(records)
    out = io.StringIO()
    sb.write_browser(out, source, records, columns, codes)
    return columns, out.getvalue()


class TheNameLinksToThePersonsOwnPage(unittest.TestCase):
    """Asked for by the reader, and narrower than it first looks.

    Three sources publish a page about one person -- the Memorial Site's list
    and the two lexicons -- and on those the name is the thing to click.  The
    register, Miletić and the rosters resolve to a *scan page*, which is exact
    and is still the right page, but which prints two hundred other names; a
    name linking to it would promise "this is them" and not keep it.  So the
    license is :attr:`export.sourcelink.Link.person` and not ``exact``.
    """

    def test_only_the_sources_with_a_page_per_person_claim_one(self):
        from export import sourcelink
        got = {}
        for records in (PERSONAL, SCANNED):
            for record in records:
                link = sourcelink.link_for(record)
                got[record["source"]] = bool(link and link.person)
        self.assertEqual(got, {"jms": True, "mg64": False})

    def test_a_scan_page_is_exact_and_still_not_a_persons_page(self):
        from export import sourcelink
        link = sourcelink.link_for(SCANNED[0])
        self.assertTrue(link.exact)      # it lands where the citation says
        self.assertFalse(link.person)    # and two hundred others are on it

    def test_the_document_cell_carries_the_flag_as_a_third_field(self):
        common, extras = sb.survey(PERSONAL)
        packed = sb._values_of(PERSONAL[0], common, extras)[-1]
        opens, url, flag = packed.split("\t")
        self.assertTrue(opens)
        self.assertEqual(url, "https://example.invalid/person/1")
        self.assertEqual(flag, "1")

    def test_a_source_without_one_leaves_the_field_empty_not_absent(self):
        # Three fields either way, or the page's parser would have to guess
        # which of two shapes it had been handed.
        common, extras = sb.survey(SCANNED)
        packed = sb._values_of(SCANNED[0], common, extras)[-1]
        self.assertEqual(len(packed.split("\t")), 3)
        self.assertEqual(packed.split("\t")[2], "")

    def test_the_page_tells_the_script_which_columns_and_where_to_look(self):
        columns, page = _page_for("jms", PERSONAL)
        keys = [col.key for col in columns]
        wanted = [keys.index(key) for key in sb.NAME_COLUMNS if key in keys]
        self.assertIn("var NAMECOLS=" + json.dumps(wanted), page)
        self.assertIn("var DOCCOL=" + str(keys.index(sb.DOCUMENT)), page)

    def test_the_indices_are_the_name_columns_the_source_actually_fills(self):
        columns, _page = _page_for("jms", PERSONAL)
        keys = [col.key for col in columns]
        # name_full is empty on every record and so is not a column at all.
        self.assertNotIn("name_full", keys)

    def test_the_header_says_so_only_where_it_is_true(self):
        _cols, personal = _page_for("jms", PERSONAL)
        _cols, scanned = _page_for("mg64", SCANNED)
        sentence = "A name is a link to this person's own page"
        self.assertIn(sentence, personal)
        self.assertNotIn(sentence, scanned)

    def test_the_script_stops_the_address_at_the_second_tab(self):
        # linkURL must not take everything after the first tab: with a
        # third field that would append the flag to every address.
        script = sb._script()
        self.assertIn('end = value.indexOf("\\t", tab + 1);', script)
        self.assertIn("value.slice(tab + 1, end)", script)

    def test_a_double_click_on_a_link_does_not_also_open_the_card(self):
        self.assertIn('if (event.target.closest && event.target.closest("a"))',
                      sb._script())


class TheTwoExportButtonsAreTold_apart_by_color(unittest.TestCase):

    def test_csv_is_blue_and_excel_is_green(self):
        # The same two fills as every other page's export buttons
        # (htmlkit.FRAME_STYLE).
        self.assertIn("#csv { background: #1f5fa8; }", sb.STYLE)
        self.assertIn("#xls { background: #1e7b34; }", sb.STYLE)
        self.assertIn("button.jrl-csv { background: #1f5fa8; }", htmlkit.FRAME_STYLE)
        self.assertIn("button.jrl-xlsx { background: #1e7b34; }", htmlkit.FRAME_STYLE)

    def test_both_carry_their_own_text_color_with_the_fill(self):
        # A fill without a foreground inherits var(--ink), which is near-black
        # in the light theme and near-white in the dark one -- unreadable on
        # one of the two.
        self.assertIn("#csv, #xls { color: #fff;", sb.STYLE)

    def test_they_are_still_the_buttons_the_script_binds(self):
        script = sb._script()
        self.assertIn('getElementById("csv")', script)
        self.assertIn('getElementById("xls")', script)


class TheYearsAreDrawnOneYearAtATime(unittest.TestCase):
    """A year is a tally, not a sample from a continuum.

    Putting every numeric column into thirty equal bins, which
    over a ninety-year span is three years to a bar -- exactly the width that
    averages away a one-year spike.  What it averaged away is the subject of
    :mod:`analysis.age_heaping`: these birth years pile up on years ending in
    zero and, in most of the sources, on years ending in two.  So the year
    columns are drawn a year at a time, and the two digits can be marked in the
    same colors :mod:`figures.age_heaping` uses.
    """

    def test_the_year_columns_are_named_and_not_guessed_at(self):
        self.assertEqual(sb.YEAR_COLUMNS, ("birth_year", "death_year"))

    def test_the_page_tells_the_script_which_columns_they_are(self):
        columns, page = _page_for("jms", PERSONAL)
        keys = [col.key for col in columns]
        wanted = [keys.index(key) for key in sb.YEAR_COLUMNS if key in keys]
        self.assertEqual(wanted, [keys.index("birth_year")])
        self.assertIn("var YEARCOLS=" + json.dumps(wanted), page)

    def test_a_source_stating_no_year_gets_an_empty_list_not_a_missing_one(self):
        # The global is read on every chart; absent it, the page throws.
        records = [_record("jms", "jms/9", surname="Žanić", name="Mirela")]
        _cols, page = _page_for("jms", records)
        self.assertIn("var YEARCOLS=[]", page)

    def test_the_script_short_circuits_the_bins_for_them(self):
        script = sb._script()
        self.assertIn("if (isYearCol(col)) {", script)
        self.assertIn("var byYear = yearCounts(col);", script)

    def test_a_year_with_nobody_in_it_still_holds_its_place(self):
        # Counted from the low to the high year inclusive, gaps as zeroes: a
        # gap in the comb is a fact about the source, and closing it up would
        # make the spacing on the axis mean nothing.
        script = sb._script()
        self.assertIn("for (v = lo; v <= hi; v++) {", script)
        self.assertIn('rows.push({ label: String(v), year: v, n: counts[v] || 0 });',
                      script)

    def test_the_two_marked_digits_are_zero_and_two(self):
        script = sb._script()
        self.assertIn("if (year % 10 === 0) { return ZERO_COLOR; }", script)
        self.assertIn("if (year % 10 === 2) { return TWO_COLOR; }", script)

    def test_the_colors_are_the_papers_own(self):
        # If these ever drift apart, a reader comparing the page with Figure
        # "age heaping" sees two different pictures of one distribution.
        from figures import base
        script = sb._script()
        self.assertIn('var ZERO_COLOR = "%s"' % base.YELLOW, script)
        self.assertIn('TWO_COLOR = "%s"' % base.RED, script)
        self.assertIn('OTHER_COLOR = "%s"' % base.BLUE, script)

    def test_the_marking_can_be_switched_off(self):
        self.assertIn('<input type=checkbox id=cdigits checked>',
                      _page_for("jms", PERSONAL)[1])
        self.assertIn('document.getElementById("cdigits").addEventListener('
                      '"change", drawYears);', sb._script())

    def test_an_absurd_span_falls_back_rather_than_dropping_the_record(self):
        # One mistyped 19111 would otherwise be one spike beside a flat line
        # 17,000 bars wide.  The equal-bin chart takes over and says so; the
        # record is not quietly discarded to keep the axis tidy.
        script = sb._script()
        self.assertIn("if (!kept || hi - lo + 1 > YEAR_SPAN_MAX) { return null; }",
                      script)

    def test_the_note_says_how_many_records_state_a_year(self):
        script = sb._script()
        self.assertIn('" records now shown state one; "', script)


if __name__ == "__main__":
    unittest.main()
