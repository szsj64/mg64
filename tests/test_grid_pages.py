# -*- coding: utf-8 -*-
"""The table pages, in a real browser.

The linkage pages and the case page draw their rows from a data block a page
at a time (:mod:`export.grid`).  Tested here, against pages built from
fixture rows so that every expected number is computed in Python:

* the column-group toggles hide and show whole groups, never the row number,
  and are remembered;
* a filter keeps exactly the rows its option says, over every row and not
  only the page drawn;
* the coloring paints agreement blue and difference pale yellow -- never
  green and red, which would tell a reader which record to believe;
* the CSV and the .xlsx hold exactly the rows the filters leave, in the
  columns shown, and the .xlsx opens in openpyxl;
* a long operation shows the progress bar and then hides it;
* the language and the theme chosen on one page arrive on the next one a
  link leads to (``?lang=`` / ``?theme=``), and storage alone carries them
  too.

Plus unit tests of the person browser's contents page: names as printed,
the symbol files listed last, a jump bar over the letters present.
"""

from __future__ import annotations

import csv
import dataclasses
import io
import os
import re
import tempfile
import unittest

from export import grid, htmlkit, i18n, pair_page, pairbook, person_browser
from tests.test_blank_filters import FIELDS, _row

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover - depends on the machine
    sync_playwright = None

ROWS = 1200
WAIT = 60000
IDLE = "() => document.getElementById('jrl-progress').hidden"

PLACES = ("Jasenovac", "Stara Gradiška", "Zagreb", "Sisak", "")
RELATIONS = pairbook.RELATION_VALUES


def _fixture_rows():
    """Rows with names, places and relations that vary, so that the coloring
    and the filters have something to tell apart."""
    rows = []
    for i in range(ROWS):
        row = _row(i + 1, FIELDS if i % 2 else FIELDS[:2], FIELDS, "n")
        left = dataclasses.replace(
            row.left, name=f"Petar Marić {i % 7}", father="Ivan",
            birth_year=str(1900 + i % 10), birth_place="Sisak",
            death_place=PLACES[i % 5])
        right = dataclasses.replace(
            row.right, name=f"PETAR MARIĆ {i % 7}" if i % 3 else f"Pero Marić {i % 7}",
            father="Ivan" if i % 4 else "Josip",
            birth_year=str(1900 + i % 10), birth_place="sisak",
            death_place=PLACES[(i + 1) % 5],
            citation=f"see https://example.invalid/record/{i}")
        rows.append(dataclasses.replace(
            row, left=left, right=right,
            death_place_relation=RELATIONS[i % len(RELATIONS)]))
    return rows


def _launch(test_class):
    test_class.pw = sync_playwright().start()
    try:
        test_class.browser = test_class.pw.chromium.launch()
    except Exception:  # pragma: no cover - depends on the machine
        test_class.pw.stop()
        raise unittest.SkipTest("no browser could be launched")


class _BrowserCase(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.rows = _fixture_rows()
        cls.misses = [_row(ROWS + i + 1, FIELDS, (), "", kind="near miss")
                      for i in range(30)]
        cls.path = os.path.join(cls.dir.name, "jms__mg64.html")
        with open(cls.path, "w", encoding="utf8") as handle:
            handle.write(pair_page.render(pairbook.PRINCIPAL, cls.rows, [],
                                          cls.misses))
        cls.url = "file://" + cls.path
        _launch(cls)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.dir.cleanup()

    def _open(self, context=None, url=None, every_relation=True, declined=True):
        page = (context.new_page() if context is not None
                else self.browser.new_page(accept_downloads=True))
        page.set_default_timeout(WAIT)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url or self.url)
        page.wait_for_function(IDLE)
        self.addCleanup(lambda: self.assertEqual(errors, []))
        if every_relation:
            page.select_option("#f-frel", "")
        # the declined pairs are on the page only on request
        if declined and page.locator("#show-declined").count():
            page.check("#show-declined")
            page.wait_for_timeout(300)
        return page


@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class TheColumnGroups(_BrowserCase):

    def _hidden(self, page, column_id):
        return page.evaluate("""(id) => {
          const c = GRID.data.cols.findIndex(col => col.i === id);
          const th = document.querySelector('table.grid thead th.c' + c);
          return getComputedStyle(th).display === 'none';
        }""", column_id)

    def test_a_group_hides_all_its_columns_and_never_the_row_number(self):
        context = self.browser.new_context(accept_downloads=True)
        page = self._open(context)
        page.click('[data-view="table"]')
        page.click('#groups button[data-g="match"]')
        for column in ("pair.death_place_relation", "pair.corroborating",
                       "pair.method", "pair.score"):
            with self.subTest(column=column):
                self.assertTrue(self._hidden(page, column))
        self.assertFalse(self._hidden(page, "pair.number"))
        self.assertFalse(self._hidden(page, "left.name"))
        self.assertEqual(page.get_attribute('#groups button[data-g="match"]',
                                            "aria-pressed"), "false")
        # Remembered: a reload opens with the group still put away.
        page.reload()
        page.wait_for_function(IDLE)
        self.assertTrue(self._hidden(page, "pair.corroborating"))
        page.click('#groups button[data-g="match"]')
        self.assertFalse(self._hidden(page, "pair.corroborating"))
        context.close()

    def test_one_column_can_be_hidden_from_the_menu(self):
        context = self.browser.new_context(accept_downloads=True)
        page = self._open(context)
        page.click('[data-view="table"]')
        page.click("details.colmenu > summary")
        c = page.evaluate("GRID.data.cols.findIndex(col => col.i === 'right.citation')")
        page.uncheck(f'#colbox input[data-c="{c}"]')
        self.assertTrue(self._hidden(page, "right.citation"))
        self.assertFalse(self._hidden(page, "left.citation"))
        self.assertEqual(page.get_attribute('#groups button[data-g="refs"]',
                                            "aria-pressed"), "mixed")
        context.close()


@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class TheFilters(_BrowserCase):

    def test_the_corroboration_filter_keeps_the_rows_it_says(self):
        page = self._open()
        page.select_option("#f-fcor", "n2")
        expected = sum(1 for row in self.rows + self.misses
                       if len(row.corroborating) == 2)
        self.assertEqual(page.evaluate("GRID.shown()"), expected)
        page.select_option("#f-fcor", "+birth_place+")
        expected = sum(1 for row in self.rows + self.misses
                       if "birth_place" in row.corroborating)
        self.assertEqual(page.evaluate("GRID.shown()"), expected)
        # Over every row, not the hundred drawn: the count exceeds a page.
        self.assertGreater(expected, 100)

    def test_a_column_filter_reads_its_own_column_and_a_year_range(self):
        page = self._open()
        page.click('[data-view="table"]')
        c = page.evaluate("GRID.data.cols.findIndex(col => col.i === 'right.name')")
        page.fill(f"#cf-{c}", "pero")
        page.wait_for_timeout(400)
        expected = sum(1 for row in self.rows if row.right.name.startswith("Pero"))
        self.assertEqual(page.evaluate("GRID.shown()"), expected)
        page.fill(f"#cf-{c}", "")
        y = page.evaluate("GRID.data.cols.findIndex(col => col.i === 'left.birth_year')")
        page.fill(f"#cf-{y}", "1903-1905")
        page.wait_for_timeout(400)
        expected = sum(1 for row in self.rows + self.misses
                       if row.left.birth_year and 1903 <= int(row.left.birth_year) <= 1905)
        self.assertEqual(page.evaluate("GRID.shown()"), expected)

    def test_the_death_place_filter_opens_narrowed_and_the_chips_count(self):
        page = self._open(every_relation=False)
        expected = sum(1 for row in self.rows + self.misses
                       if row.death_place_relation in pairbook.DIFFERING)
        self.assertEqual(page.evaluate("GRID.shown()"), expected)
        # the headline leads with the pairs formed
        formed = sum(1 for row in self.rows
                     if row.death_place_relation in pairbook.DIFFERING)
        self.assertIn(f"{formed:,} pairs formed (of {len(self.rows):,})",
                      page.inner_text("#chips"))

    def test_search_goes_over_every_row_and_go_to_finds_one(self):
        page = self._open()
        page.fill("#q", "pero maric 3")
        page.wait_for_timeout(400)
        expected = sum(1 for row in self.rows if row.right.name == "Pero Marić 3")
        self.assertEqual(page.evaluate("GRID.shown()"), expected)
        page.fill("#q", "")
        page.wait_for_timeout(400)
        page.fill("#goto", "777")
        page.press("#goto", "Enter")
        self.assertEqual(page.evaluate(
            "document.querySelector('[data-r].hit') !== null"), True)


@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class TheColoring(_BrowserCase):

    @staticmethod
    def _rgb(text):
        return tuple(int(x) for x in re.findall(r"\d+", text)[:3])

    def _assert_not_green_or_red(self, rgb):
        r, g, b = rgb
        # Green: green well above both others.  Red: red well above both.
        self.assertFalse(g > r + 30 and g > b + 30, f"{rgb} reads as green")
        self.assertFalse(r > g + 60 and r > b + 60, f"{rgb} reads as red")

    def test_agreement_is_blue_and_difference_pale_yellow_in_both_views(self):
        for view in ("table", "compare"):
            with self.subTest(view=view):
                page = self._open()
                page.click(f'[data-view="{view}"]')
                page.select_option("#tint", "all")
                agree = page.evaluate(
                    "getComputedStyle(document.querySelector('td.ta')).backgroundColor")
                differ = page.evaluate(
                    "getComputedStyle(document.querySelector('td.td')).backgroundColor")
                self.assertEqual(self._rgb(agree), (0xdf, 0xe9, 0xf6))
                self.assertEqual(self._rgb(differ), (0xff, 0xf3, 0xc4))
                for color in (agree, differ):
                    self._assert_not_green_or_red(self._rgb(color))
                # The folded comparison: "PETAR MARIĆ 1" and "Petar Marić 1"
                # read alike; a different father reads differently.
                tint = page.evaluate("""() => {
                  const rows = GRID.data.tables[0].rows;
                  const c = id => GRID.data.cols.findIndex(col => col.i === id);
                  return [GRID.tint(rows[1])[c('left.name')],
                          GRID.tint(rows[0])[c('left.father')]];
                }""")
                self.assertEqual(tint, ["a", "d"])
                page.close()

    def test_off_paints_nothing_and_the_death_place_only_mode_paints_one_field(self):
        page = self._open()
        page.click('[data-view="table"]')
        self.assertEqual(page.evaluate("document.querySelectorAll('td.ta, td.td').length"), 0)
        page.select_option("#tint", "death")
        classes = page.evaluate("""() => {
          const ids = new Set();
          document.querySelectorAll('td.ta, td.td').forEach(td => {
            const c = Number(td.className.match(/c(\\d+)/)[1]);
            ids.add(GRID.data.cols[c].i);
          });
          return Array.from(ids).sort();
        }""")
        self.assertEqual(classes, ["left.death_place", "right.death_place"])

    def test_the_style_never_names_green_or_red(self):
        declarations = re.findall(r"(?:color|background)\s*:\s*([^;]+);",
                                  grid.STYLE + htmlkit.FRAME_STYLE + htmlkit.LIGHT
                                  + htmlkit.DARK)
        self.assertTrue(declarations)
        for value in declarations:
            with self.subTest(value=value):
                self.assertIsNone(re.search(r"\b(green|red|lime)\b", value))
        for token in re.findall(r"--(?:agree|differ)\w*:(#[0-9a-f]{6})",
                                htmlkit.LIGHT + htmlkit.DARK):
            rgb = tuple(int(token[i:i + 2], 16) for i in (1, 3, 5))
            with self.subTest(token=token):
                self._assert_not_green_or_red(rgb)


@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class TheExports(_BrowserCase):

    def _expected(self):
        return [row for row in self.rows + self.misses
                if len(row.corroborating) == 3]

    def test_the_csv_holds_the_rows_shown_in_the_columns_shown(self):
        page = self._open()
        page.select_option("#f-fcor", "n3")
        page.click('#groups button[data-g="refs"]')
        with page.expect_download() as download:
            page.click("#export-csv")
        path = os.path.join(self.dir.name, "out.csv")
        download.value.save_as(path)
        raw = open(path, "rb").read()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), "no BOM for Excel")
        rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
        header, body = rows[0], rows[1:]
        self.assertEqual(len(body), len(self._expected()))
        self.assertEqual(header[0], "table")
        self.assertIn("row", header)
        self.assertNotIn("reference (jms)", header)
        self.assertIn("name (mg64)", header)
        numbers = [int(line[header.index("row")]) for line in body]
        self.assertEqual(sorted(numbers), sorted(r.number for r in self._expected()))
        # Diacritics survive, and an address is exported as the address.
        name = header.index("name (mg64)")
        self.assertTrue(any("MARIĆ" in line[name] or "Marić" in line[name] for line in body))

    def test_the_xlsx_opens_and_holds_the_same_rows(self):
        import openpyxl
        page = self._open()
        page.select_option("#f-fcor", "n3")
        with page.expect_download() as download:
            page.click("#export-xlsx")
        path = os.path.join(self.dir.name, "out.xlsx")
        download.value.save_as(path)
        book = openpyxl.load_workbook(path)
        self.assertEqual(len(book.worksheets), 2)       # pairs, near misses
        pairs, misses = book.worksheets
        expected_pairs = [r for r in self.rows if len(r.corroborating) == 3]
        self.assertEqual(pairs.max_row - 1, len(expected_pairs))
        self.assertEqual(misses.max_row - 1,
                         sum(1 for r in self.misses if len(r.corroborating) == 3))
        header = [cell.value for cell in pairs[1]]
        self.assertEqual(header[0], "row")
        self.assertEqual(pairs.freeze_panes, "A2")
        first = [cell.value for cell in pairs[2]]
        self.assertEqual(first[0], expected_pairs[0].number)
        # The citation's address arrives whole, in its own cell.
        refs = header.index("reference (mg64)")
        self.assertIn("https://example.invalid/record/", first[refs])

    def test_a_long_export_shows_the_bar_and_then_hides_it(self):
        page = self._open()
        page.evaluate("window.__seen = false; new MutationObserver(() => {"
                      " if (!document.getElementById('jrl-progress').hidden)"
                      " { window.__seen = true; } }).observe("
                      "document.getElementById('jrl-progress'),"
                      " { attributes: true });")
        with page.expect_download():
            page.click("#export-xlsx")
        page.wait_for_function(IDLE)
        self.assertTrue(page.evaluate("window.__seen"))
        self.assertEqual(page.get_attribute("#export-xlsx", "aria-busy"), None)


@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class TheViews(_BrowserCase):

    def test_compare_is_the_default_and_the_choice_is_remembered(self):
        context = self.browser.new_context(accept_downloads=True)
        page = self._open(context)
        self.assertEqual(page.get_attribute("html", "data-view"), "compare")
        # Record above record: one row per side, labeled with the side.
        labels = page.evaluate("Array.from(document.querySelectorAll("
                               "'table.cmp tr.side')).slice(0, 2)"
                               ".map(tr => tr.querySelector('td.who').textContent)")
        self.assertEqual(labels, [i18n.t("grid_side_list"), i18n.t("grid_side_register")])
        page.click('[data-view="table"]')
        page.reload()
        page.wait_for_function(IDLE)
        self.assertEqual(page.get_attribute("html", "data-view"), "table")
        context.close()

    def test_addresses_in_text_are_links(self):
        page = self._open()
        href = page.get_attribute("table.cmp a.open[href^='https://example.invalid/record/']",
                                  "href")
        self.assertTrue(href.startswith("https://example.invalid/record/"))


# ------------------------------------------------------- carried preferences

def _small_page(title: str, link: str) -> str:
    """A minimal page in the shared frame, linking to ``link``."""
    return f"""<!doctype html>
<html lang="en" data-theme="auto" data-title-key="title">
<meta charset="utf-8"><title>{title}</title>
<style>{htmlkit.STYLE}</style>
{htmlkit.progress_bar()}
{htmlkit.header_bar('<span data-i18n="title">' + title + '</span>')}
<p><a id="next" href="{link}">next</a> <a id="out" href="https://example.invalid/x">out</a></p>
<div class="controls"><input id="q" type="search"><span id="count"></span></div>
<table class="rows"><thead><tr><th>a</th></tr></thead><tbody><tr><td>x</td></tr></tbody></table>
<script>var I18N = {i18n.payload()};</script>
<script>{htmlkit.SCRIPT}</script>
</html>"""


def _english_page(link: str) -> str:
    """A page in English only (as the index and the source browsers are)."""
    return f"""<!doctype html><html lang="en" data-theme="auto"><meta charset="utf-8">
<style>{htmlkit.STYLE}</style>{htmlkit.head_script()}
{htmlkit.header_bar('index', translated=False)}
<p><a id="next" href="{link}">next</a></p></html>"""


@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class TheLanguageAndThemeTravel(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        os.makedirs(os.path.join(cls.dir.name, "sub"))
        files = {"index.html": _english_page("sub/a.html"),
                 "sub/a.html": _small_page("A", "b.html#case-3"),
                 "sub/b.html": _small_page("B", "../index.html")}
        for name, text in files.items():
            with open(os.path.join(cls.dir.name, name), "w", encoding="utf8") as handle:
                handle.write(text)
        cls.base = "file://" + cls.dir.name + "/"
        cls.pw = sync_playwright().start()
        cls.browsers = []
        for name, launch in (("chromium", lambda: cls.pw.chromium.launch()),
                             ("firefox", lambda: cls.pw.firefox.launch())):
            try:
                cls.browsers.append((name, launch()))
            except Exception:  # pragma: no cover - depends on the machine
                pass
        if not cls.browsers:
            cls.pw.stop()
            raise unittest.SkipTest("no browser could be launched")

    @classmethod
    def tearDownClass(cls):
        for _name, browser in cls.browsers:
            browser.close()
        cls.pw.stop()
        cls.dir.cleanup()

    def _follow(self, page):
        page.click("#next")
        page.wait_for_load_state("load")
        page.wait_for_timeout(200)

    def test_the_address_carries_both_through_an_english_only_page(self):
        for name, browser in self.browsers:
            with self.subTest(browser=name):
                context = browser.new_context()
                page = context.new_page()
                page.goto(self.base + "index.html?lang=hr&theme=dark")
                self.assertEqual(page.get_attribute("html", "data-theme"), "dark")
                self._follow(page)                       # -> sub/a.html
                self.assertEqual(page.get_attribute("html", "lang"), "hr")
                self.assertEqual(page.get_attribute("html", "data-theme"), "dark")
                self.assertTrue(page.is_checked('#theme input[value="dark"]'))
                self.assertEqual(page.inner_text("h1"), i18n.t("title", "hr"))
                # A choice made here goes on, and keeps the address's hash.
                page.select_option("#lang", "de")
                page.wait_for_timeout(300)
                page.click('#theme label:has(input[value="light"])')
                self._follow(page)                       # -> sub/b.html#case-3
                self.assertIn("#case-3", page.url)
                self.assertIn("lang=de", page.url)
                self.assertEqual(page.get_attribute("html", "lang"), "de")
                self.assertEqual(page.get_attribute("html", "data-theme"), "light")
                context.close()

    def test_a_link_off_the_export_is_left_alone(self):
        name, browser = self.browsers[0]
        page = browser.new_page()
        page.goto(self.base + "sub/a.html?lang=hr")
        page.dispatch_event("#out", "contextmenu")
        self.assertEqual(page.get_attribute("#out", "href"), "https://example.invalid/x")
        page.close()

    def test_storage_alone_carries_the_language_where_it_is_shared(self):
        name, browser = self.browsers[0]       # Chromium shares file storage
        context = browser.new_context()
        page = context.new_page()
        page.goto(self.base + "sub/a.html")
        page.select_option("#lang", "it")
        page.wait_for_timeout(300)
        page.goto(self.base + "sub/b.html")     # typed, not followed
        page.wait_for_timeout(300)
        self.assertEqual(page.get_attribute("html", "lang"), "it")
        context.close()


# --------------------------------------------------- the person browser index

class TheContentsPage(unittest.TestCase):

    def _shard(self, prefix, part, keys, records=3, parts=1):
        from export import personbook
        return personbook.Shard(prefix=prefix, part=part, parts=parts,
                                keys=tuple(keys), records=records)

    def _person(self, key, name):
        from export import personbook
        side = dataclasses.replace(_row(1, (), (), "").left, name=name)
        return personbook.Person(key=key, address="x/1", records=(side,),
                                 co_named=1, co_named_without_a_year=0)

    def test_a_file_is_named_by_its_people_as_printed(self):
        shard = self._shard("ab", 1, [("abinun flora", 1886), ("abinun sara", 1904)])
        people = [self._person(("abinun sara", 1904), "Sara Abinun"),
                  self._person(("abinun flora", 1886), "Flora Abinun")]
        self.assertEqual(person_browser.display_range(shard, people),
                         ("Flora Abinun", "Sara Abinun"))

    def test_one_person_is_named_once(self):
        shard = self._shard('"a', 1, [('"asoevic sivorad', 1900)])
        people = [self._person(('"asoevic sivorad', 1900), '"Ašoević Živorad')]
        page = person_browser.render_contents(
            [(shard, 1) + person_browser.display_range(shard, people)])
        self.assertIn("&quot;Ašoević Živorad</a>", page)
        self.assertNotIn("– &quot;Ašoević", page)

    def test_symbols_go_last_under_their_own_heading(self):
        shards = [self._shard('"a', 1, [('"asoevic', 1)]),
                  self._shard("1-", 1, [("1-x", 1)]),
                  self._shard("ab", 1, [("abinun", 1)]),
                  self._shard("sa", 1, [("sarac", 1)])]
        page = person_browser.render_contents([(s, 1) for s in shards])
        symbols = page.index('id="symbols"')
        self.assertLess(page.index("abinun"), symbols)
        self.assertLess(page.index("sarac"), symbols)
        self.assertGreater(page.index('&quot;asoevic'), symbols)
        self.assertGreater(page.index("1-x"), symbols)
        self.assertEqual(person_browser.letter_of(shards[0]), "")
        self.assertEqual(person_browser.letter_of(shards[2]), "a")

    def test_the_jump_bar_offers_the_letters_present_with_what_they_merge(self):
        shards = [self._shard("ab", 1, [("abinun", 1)]),
                  self._shard("sa", 1, [("sarac", 1)])]
        page = person_browser.render_contents([(s, 1) for s in shards])
        self.assertIn('href="#L-a"', page)
        self.assertIn('href="#L-s"', page)
        self.assertNotIn('href="#L-b"', page)
        self.assertIn('id="L-s"', page)
        self.assertIn("S Š Z Ž", page)
        self.assertIn('data-i18n="people_index_intro"', page)

    def test_the_keys_stay_on_the_rows_for_the_search(self):
        shard = self._shard("ab", 1, [("abinun flora", 1), ("abinun sara", 1)])
        page = person_browser.render_contents([(shard, 2)])
        self.assertIn('data-first="abinun flora"', page)
        self.assertIn('data-last="abinun sara"', page)


class EveryPageCarriesTheFrame(unittest.TestCase):
    """The shared head script and the Light | Auto | Dark switch, on every
    page type the export writes."""

    def test_the_switch_is_three_radios_in_order(self):
        markup = i18n.theme_switch(str)
        self.assertEqual(re.findall(r'value="(\w+)"', markup), ["light", "auto", "dark"])
        self.assertIn('role="radiogroup"', markup)
        self.assertIn('id="theme"', markup)

    def test_each_page_writer_includes_the_head_script(self):
        here = os.path.dirname(os.path.abspath(pair_page.__file__))
        for name in ("pair_page", "html_workbook", "overview", "agreement_page",
                     "person_browser", "review_tool", "source_pair"):
            with self.subTest(module=name):
                text = open(os.path.join(here, f"{name}.py"), encoding="utf8").read()
                self.assertTrue("progress_bar()" in text or "grid.page(" in text)
        for name in ("index_page", "source_browser", "pdfview"):
            with self.subTest(module=name):
                text = open(os.path.join(here, f"{name}.py"), encoding="utf8").read()
                self.assertTrue("head_script()" in text)
        self.assertIn(htmlkit.head_script(), htmlkit.progress_bar())


if __name__ == "__main__":
    unittest.main()


class EveryRowAndTheTopExports(unittest.TestCase):
    """"All" rows per page, the export
    buttons beside the count at the top as well, and a larger count."""

    def test_markup(self):
        from export import grid
        self.assertEqual(grid.SIZES[-1], 0)
        self.assertIn("font-size: 17px", grid.STYLE)
        self.assertIn('id="export-csv-top"', grid.toolbar())
        self.assertIn('id="export-xlsx-top"', grid.toolbar())
        self.assertIn("v === 0 ? Infinity", grid.SCRIPT)


class TheToleranceSelectorAddsPairs(unittest.TestCase):
    """A selector that only narrowed to published pairs, every one of which
    forms at every tolerance, would change nothing.  So the pairs a wider
    window adds are rows of their own, and at each tolerance
    the page holds exactly the pairs the sensitivity analysis counts."""

    def test_against_the_sidecar_and_the_published_sensitivity(self):
        import json
        from analysis.paths import Paths
        from export import variants
        paths = Paths()
        doc = variants.load(paths, "jms__mg64")
        if not doc:
            self.skipTest("no sidecar in this build")
        stats_path = os.path.join(paths.analysis, "sensitivity_stats.json")
        with open(stats_path, encoding="utf8") as fh:
            stats = json.load(fh)["variants"]
        published = sum(1 for row in doc["pairs"] if "0" in row[2])
        for width in "12345":
            formed = sum(1 for row in doc["pairs"] if width in row[2])
            self.assertEqual(formed, stats[f"birth_year_tolerance_{width}"]["pairs"])
            self.assertGreaterEqual(formed, published)
        # no published pair is lost at any wider tolerance
        self.assertTrue(all(row[2] == "012345" for row in doc["pairs"] if "0" in row[2]))

    def test_the_markup(self):
        from export import grid, pair_page
        self.assertIn('value="0" data-i18n="grid_tolerance_base"', grid.tolerance_control())
        self.assertEqual(pair_page.TABLES[-1][0], "wider")
