# -*- coding: utf-8 -*-
"""Whose blank it is, and whether a pair survives a stricter blank rule.

The linkage forgives a field that
EITHER record leaves blank.  Three things now say so on every export that shows
a pair:

* the "fields only one states" column names the record that states each one
  ("father name: only the list states it"), in the workbook and on the page,
  from the same parts (:func:`export.pairbook.one_sided_parts`);
* a filter shows the pairs that would survive the sensitivity analysis's two
  stricter rules -- only the left record's blanks forgiven, or none at all --
  derived per row (:func:`export.pairbook.blank_rule`), and a second filter
  narrows to a field only one record states;
* the review tool tags each case with its one-sided fields and has the field
  filter too.

The number that matters is checked against the analysis: on the principal
linkage the rows the filter keeps must be exactly the pair counts
``sensitivity_stats.json`` publishes for ``no_empty_fields`` and
``blanks_forgiven_on_the_list_side``.  The rest -- that the filters open on
everything, survive a reload and a return, and count right -- is checked in a
real browser (Chrome and Firefox through Playwright, skipped where neither can
be launched) on synthetic pages, because a test that only reads the script
cannot see what the browser puts back.
"""

from __future__ import annotations

import collections
import json
import os
import re
import tempfile
import unittest

from analysis import adjudicate
from analysis.paths import Paths

from export import (casebook, htmlkit, i18n, overview, pair_page, pairbook,
                    pair_workbook, review_tool)

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover - depends on the machine
    sync_playwright = None

SENSITIVITY = os.path.join(Paths().analysis, "sensitivity_stats.json")
PAIR_FILE = os.path.join(Paths().pairs, "jms__mg64.jsonl")

FIELDS = ("father_name", "birth_year", "birth_place")


def _side(source: str, number: int, states) -> pairbook.Side:
    return pairbook.Side(
        source=source, record_id=f"{source}/{number:06d}",
        name=f"Person {number}", father="", birth_year="", birth_place="",
        death_place="", death_place_kind="none", statement="",
        statement_parts=("silent", "", False), citation="c", link=None,
        states=tuple(states))


def _row(number: int, left_states, right_states, rule: str,
         kind: str = "link", linkage: str = pairbook.PRINCIPAL) -> pairbook.Row:
    """A row as :func:`export.pairbook._row` would build it, from states."""
    left_source, right_source = linkage.split("__")
    both = tuple(f for f in FIELDS if f in left_states and f in right_states)
    one = tuple(f for f in FIELDS if f not in both
                and (f in left_states or f in right_states))
    return pairbook.Row(
        number=number, left=_side(left_source, number, left_states),
        right=_side(right_source, 500000 + number, right_states), kind=kind,
        corroborating=both, not_weighed=one,
        death_place_relation=pairbook.RELATION_VALUES[5],
        one_sided=pairbook.one_sided_parts(left_states, right_states, one,
                                           left_source, right_source),
        blank_rule=rule if kind == "link" else "")


class WhichRecordStatesIt(unittest.TestCase):

    def test_the_principal_linkage_names_the_list_and_the_register(self):
        parts = pairbook.one_sided_parts(
            ("father_name", "birth_year"), ("birth_year", "birth_place"),
            ("father_name", "birth_place"), "jms", "mg64")
        self.assertEqual(parts, (("father_name", pairbook.SIDE_LIST),
                                 ("birth_place", pairbook.SIDE_REGISTER)))
        self.assertEqual(
            pairbook.one_sided_text(parts),
            "father name: only the list states it; "
            "birth place: only the register states it")

    def test_any_other_linkage_names_the_source_tags(self):
        parts = pairbook.one_sided_parts(
            ("father_name",), ("birth_year",), ("father_name", "birth_year"),
            "zbl", "jms")
        self.assertEqual(parts, (("father_name", "zbl"), ("birth_year", "jms")))
        self.assertEqual(pairbook.one_sided_text(parts),
                         "father name: only zbl states it; "
                         "birth year: only jms states it")

    def test_the_rule_is_symmetric_between_the_sides(self):
        """The same pair shown the other way round names the same record."""
        a = pairbook.one_sided_parts(("birth_year",), (), ("birth_year",),
                                     "zbl", "jms")
        b = pairbook.one_sided_parts((), ("birth_year",), ("birth_year",),
                                     "jms", "zbl")
        self.assertEqual(a, b)

    def test_an_initial_both_state_is_not_called_one_sided(self):
        parts = pairbook.one_sided_parts(("father_name",), ("father_name",),
                                         ("father_name",), "jms", "mg64")
        self.assertEqual(parts, (("father_name", pairbook.SIDE_INITIAL),))
        self.assertEqual(pair_page.one_sided_code(parts),
                         pair_page.ONE_SIDED_NONE)

    def test_the_workbook_prints_the_parts(self):
        row = _row(1, ("father_name",), (), pairbook.BLANK_BOTH)
        self.assertEqual(pair_workbook.cell(row, "pair", "not_weighed"),
                         "father name: only the list states it")
        self.assertEqual(pair_workbook.cell(_row(2, (), (), "n"), "pair",
                                            "not_weighed"), "")

    def test_the_page_carries_the_same_parts_and_the_same_english(self):
        row = _row(1, ("father_name",), ("birth_year",), pairbook.BLANK_BOTH)
        cell = pair_page._cell(row, "pair", "not_weighed")
        self.assertIn('data-one="father_name:L,birth_year:R"', cell)
        self.assertIn(pair_workbook.cell(row, "pair", "not_weighed"), cell)

    def test_every_language_has_every_side_phrase(self):
        for key in ("one_sided_list", "one_sided_register", "one_sided_source",
                    "one_sided_initial"):
            for code in i18n.CODES:
                with self.subTest(key=key, lang=code):
                    self.assertIn("{field}", i18n.t(key, code))
        for code in i18n.CODES:
            self.assertIn("{source}", i18n.t("one_sided_source", code))
        # The English is the workbook's own.
        self.assertEqual(i18n.t("one_sided_list"),
                         pairbook.ONE_SIDED_TEXT[pairbook.SIDE_LIST])


class TheFiltersOpenOnEverything(unittest.TestCase):

    def _page(self, linkage=pairbook.PRINCIPAL):
        rows = [_row(1, ("father_name",), (), pairbook.BLANK_BOTH,
                     linkage=linkage)]
        return pair_page.render(linkage, rows, [], [])

    def test_both_filters_are_on_every_pair_page(self):
        for linkage in (pairbook.PRINCIPAL, "zbl__jms"):
            text = self._page(linkage)
            with self.subTest(linkage=linkage):
                self.assertIn('id="f-fblank"', text)
                self.assertIn('id="f-fone"', text)
                self.assertIn('data-attr="data-fone" data-mode=has', text)

    def test_neither_opens_narrowed(self):
        text = self._page()
        for select in ("f-fblank", "f-fone"):
            block = re.search(r'<select[^>]*id="%s".*?</select>' % select,
                              text, re.S).group(0)
            chosen = re.findall(r'<option value="([^"]*)" selected', block)
            with self.subTest(select=select):
                self.assertIn(chosen, ([], [""]))

    def test_the_principal_page_says_list_and_register(self):
        text = self._page()
        self.assertIn('data-i18n="narrow_blanks_list"', text)
        self.assertNotIn('data-i18n-sides="', text)

    def test_any_other_page_names_its_two_tags(self):
        text = self._page("zbl__jms")
        self.assertIn('data-i18n-sides="narrow_blanks_left" '
                      'data-sides="zbl|jms"', text)
        self.assertIn("only zbl&#x27;s, never jms&#x27;s", text)
        for code in i18n.CODES:
            wording = i18n.t("narrow_blanks_left", code)
            self.assertIn("{left}", wording)
            self.assertIn("{right}", wording)

    def test_every_new_key_the_markup_names_exists_in_every_language(self):
        keys_named = set()
        for text in (self._page(), self._page("zbl__jms"),
                     overview.render([])):
            keys_named |= set(re.findall(r'data-i18n(?:-sides)?="([a-z_]+)"',
                                         text))
        for key in sorted(k for k in keys_named
                          if k.startswith(("narrow_blanks", "narrow_one"))):
            for code in i18n.CODES:
                with self.subTest(key=key, lang=code):
                    self.assertTrue(i18n.t(key, code))

    def test_a_near_miss_is_under_every_option(self):
        """The rule filter narrows the pairs formed and leaves the rest."""
        miss = _row(1, ("father_name",), (), "", kind="near miss")
        attrs = pair_page._row_attrs(miss, None)
        self.assertIn(f'data-fblank="{pair_page.NOT_FORMED}"', attrs)
        for option in (pair_page.BLANKS_LEFT, pair_page.BLANKS_NONE):
            self.assertIn(pair_page.NOT_FORMED, option.split(","))

    def test_the_overview_has_both_filters(self):
        text = overview.render([])
        self.assertIn('id="f-fblank"', text)
        self.assertIn('id="f-fone"', text)

    def test_the_review_tool_has_the_field_filter_in_its_restored_state(self):
        self.assertIn('id="fOneSided"', review_tool._page([]))
        state = review_tool.SCRIPT[review_tool.SCRIPT.index(
            "function controlState()"):]
        state = state[:state.index("}")]
        self.assertIn("fOneSided", state)


def _principal_build_available() -> bool:
    return os.path.exists(SENSITIVITY) and os.path.exists(PAIR_FILE)


@unittest.skipUnless(_principal_build_available(), "no build")
class TheFilterCountsAreTheSensitivityCounts(unittest.TestCase):
    """The rows the filter keeps on the principal linkage are the pairs the
    sensitivity analysis's two stricter variants form, to the unit."""

    @classmethod
    def setUpClass(cls):
        with open(SENSITIVITY, encoding="utf8") as handle:
            cls.variants = json.load(handle)["variants"]
        cls.links, _review, cls.misses = pairbook.build(pairbook.PRINCIPAL)
        if cls.variants["base"]["pairs"] != len(cls.links):
            raise unittest.SkipTest(
                "the sensitivity stats and the pair file are from different "
                f"builds ({cls.variants['base']['pairs']:,} against "
                f"{len(cls.links):,} pairs)")
        cls.rules = collections.Counter(row.blank_rule for row in cls.links)

    def _kept(self, option: str) -> int:
        allowed = option.split(",")
        return sum(1 for row in self.links
                   if (row.blank_rule or pair_page.NOT_FORMED) in allowed)

    def test_no_blank_forgiven_is_no_empty_fields(self):
        self.assertEqual(self._kept(pair_page.BLANKS_NONE),
                         self.variants["no_empty_fields"]["pairs"])

    def test_only_the_lists_blanks_is_the_list_side_variant(self):
        self.assertEqual(
            self._kept(pair_page.BLANKS_LEFT),
            self.variants["blanks_forgiven_on_the_list_side"]["pairs"])

    def test_every_formed_pair_has_a_rule_and_no_near_miss_does(self):
        self.assertEqual(set(self.rules), {pairbook.BLANK_NONE,
                                           pairbook.BLANK_LEFT,
                                           pairbook.BLANK_BOTH})
        self.assertEqual({row.blank_rule for row in self.misses}, {""})

    def test_a_pair_that_states_the_same_fields_survives_every_rule(self):
        for row in self.links:
            if not pairbook.one_sided_fields(row.left.states,
                                             row.right.states):
                self.assertEqual(row.blank_rule, pairbook.BLANK_NONE)

    def test_a_case_says_what_its_pair_row_says(self):
        cases = casebook.build()
        by_pair = {(row.left.record_id, row.right.record_id): row
                   for row in self.links}
        for case in cases[:400]:
            row = by_pair[(case.list_id, case.register_id)]
            with self.subTest(case=case.number):
                self.assertEqual(case.one_sided, row.one_sided)
                self.assertEqual(case.blank_rule, row.blank_rule)


# ------------------------------------------------------------ in a browser

#: Above htmlkit's SLICE of 4,000, so the filtering is done a slice per frame.
#: Not much above it, because Firefox takes time roughly quadratic in the row
#: count to lay out a wide table in which scattered rows were hidden: measured
#: on this page, 4.9 seconds at 4,500 rows and 45 at 9,000, against
#: about one second in Chrome at either.  That is the shared script's
#: behavior on any filter, the death-place one included, and not these two
#: filters'.
ROWS = 4500

#: Each row's states, cycling, so that every combination the filters read is
#: present.  (left states, right states, rule)
PATTERNS = (
    (FIELDS, FIELDS, pairbook.BLANK_NONE),
    (("father_name", "birth_year"), FIELDS, pairbook.BLANK_LEFT),
    (FIELDS, ("birth_year",), pairbook.BLANK_BOTH),
    (("birth_place",), ("birth_year", "birth_place"), pairbook.BLANK_NONE),
    ((), ("father_name",), pairbook.BLANK_LEFT),
)


def _rows():
    return [_row(i + 1, *PATTERNS[i % len(PATTERNS)]) for i in range(ROWS)]


#: How many rows the page shows (across its three tables), as the engine
#: reports it.  The rows are data drawn a page at a time
#: (export.grid), so counting <tr>s would count one page; what is compared is
#: the engine's count against what is computed from the data independently.
_SHOWN = """() => GRID.shown()"""
_IDLE = """() => document.getElementById('jrl-progress').hidden"""
WAIT = 120000


def _expected(rows, blank: str, one: str) -> int:
    """What the two controls select, computed in Python from the rows."""
    count = 0
    for row in rows:
        rule = row.blank_rule or pair_page.NOT_FORMED
        if blank and rule not in blank.split(","):
            continue
        code = pair_page.one_sided_code(row.one_sided)
        if one and one not in code:
            continue
        count += 1
    return count


def _launch(test_class):
    test_class.pw = sync_playwright().start()
    test_class.browsers = []
    for name, launch in (
            ("chrome", lambda: test_class.pw.chromium.launch(channel="chrome")),
            ("firefox", lambda: test_class.pw.firefox.launch())):
        try:
            test_class.browsers.append((name, launch()))
        except Exception:  # pragma: no cover - depends on the machine
            pass
    if not test_class.browsers:
        test_class.pw.stop()
        raise unittest.SkipTest("no browser could be launched")


@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class ThePairPageInARealBrowser(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.rows = _rows()
        # The near misses are left as they are by the rule filter and narrowed
        # by the field filter, and both are counted.
        cls.misses = [_row(ROWS + i + 1, ("father_name",), (), "",
                           kind="near miss") for i in range(40)]
        cls.path = os.path.join(cls.dir.name, "jms__mg64.html")
        with open(cls.path, "w", encoding="utf8") as handle:
            handle.write(pair_page.render(pairbook.PRINCIPAL, cls.rows, [],
                                          cls.misses))
        cls.url = "file://" + cls.path
        _launch(cls)

    @classmethod
    def tearDownClass(cls):
        for _name, browser in cls.browsers:
            browser.close()
        cls.pw.stop()
        cls.dir.cleanup()

    def _open(self, browser):
        page = browser.new_page()
        page.set_default_timeout(WAIT)
        page.goto(self.url)
        page.wait_for_function(_IDLE, timeout=WAIT)
        # The death-place filter opens narrowed on a real page; opened on
        # every relation here so that only the two filters under test count.
        page.select_option("#f-frel", "")
        # the declined pairs are on the page only on request
        if page.locator("#show-declined").count():
            page.check("#show-declined")
        self._settled(page)
        return page

    def _settled(self, page):
        page.wait_for_function(_IDLE, timeout=WAIT)
        page.wait_for_timeout(300)
        page.wait_for_function(_IDLE, timeout=WAIT)

    def _check(self, page, blank, one):
        # the declined pairs count only with their box ticked, which a
        # browser may or may not restore on a reload
        ticked = page.evaluate("(() => { const b = document.getElementById('show-declined');"
                               " return !b || b.checked; })()")
        everything = self.rows + (self.misses if ticked else [])
        self.assertEqual(page.evaluate(_SHOWN),
                         _expected(everything, blank, one),
                         f"blank={blank!r} one={one!r}")

    def test_the_page_opens_on_every_row(self):
        for name, browser in self.browsers:
            with self.subTest(browser=name):
                page = browser.new_page()
                page.set_default_timeout(WAIT)
                page.goto(self.url)
                page.wait_for_function(_IDLE, timeout=WAIT)
                self.assertEqual(page.input_value("#f-fblank"), "")
                self.assertEqual(page.input_value("#f-fone"), "")
                page.close()

    def test_each_option_keeps_the_rows_it_says(self):
        for name, browser in self.browsers:
            with self.subTest(browser=name):
                page = self._open(browser)
                for blank in ("", pair_page.BLANKS_LEFT, pair_page.BLANKS_NONE):
                    for one in ("", "+", "-", "father_name", "birth_place"):
                        page.select_option("#f-fblank", blank)
                        page.select_option("#f-fone", one)
                        self._settled(page)
                        self._check(page, blank, one)
                page.close()

    def test_the_filters_survive_a_reload(self):
        for name, browser in self.browsers:
            with self.subTest(browser=name):
                page = self._open(browser)
                page.select_option("#f-fblank", pair_page.BLANKS_NONE)
                page.select_option("#f-fone", "father_name")
                self._settled(page)
                for _ in range(2):
                    page.reload()
                    self._settled(page)
                    # The reader's invariant, whatever the browser restored.
                    self.assertEqual(page.evaluate(_SHOWN),
                                     page.evaluate(_WANTED_WITH_RELATION),
                                     "shown rows disagree with the controls")
                    if page.input_value("#f-frel") == "":
                        self._check(page, page.input_value("#f-fblank"),
                                    page.input_value("#f-fone"))
                page.close()

    def test_the_filters_survive_going_back(self):
        other = os.path.join(self.dir.name, "other.html")
        with open(other, "w", encoding="utf8") as handle:
            handle.write("<p>another page</p>")
        for name, browser in self.browsers:
            with self.subTest(browser=name):
                page = self._open(browser)
                page.select_option("#f-fblank", pair_page.BLANKS_LEFT)
                page.select_option("#f-fone", "+")
                self._settled(page)
                page.goto("file://" + other)
                page.go_back()
                self._settled(page)
                self.assertEqual(page.evaluate(_SHOWN),
                                 page.evaluate(_WANTED_WITH_RELATION),
                                 "shown rows disagree with the controls")
                if page.input_value("#f-fblank") == pair_page.BLANKS_LEFT \
                        and page.input_value("#f-frel") == "":
                    self._check(page, pair_page.BLANKS_LEFT,
                                page.input_value("#f-fone"))
                page.close()

    def test_the_side_is_named_in_the_language_being_read(self):
        for name, browser in self.browsers:
            with self.subTest(browser=name):
                page = self._open(browser)
                page.select_option("#lang", "hr")
                self._settled(page)
                text = page.inner_text(
                    'span[data-one="father_name:L,birth_place:L"]')
                self.assertEqual(text, "; ".join(
                    i18n.t("one_sided_list", "hr").format(
                        field=i18n.FIELD_NAMES["hr"][field])
                    for field in ("father_name", "birth_place")))
                option = page.inner_text('#f-fone option[value="father_name"]')
                self.assertEqual(option, i18n.FIELD_NAMES["hr"]["father_name"])
                page.select_option("#lang", "en")
                self._settled(page)
                page.close()


#: What every select.rowfilter on the page selects, computed from the data
#: block and the controls alone, independently of the engine under test.
_WANTED_WITH_RELATION = """() => {
  const D = JSON.parse(document.getElementById('grid-data').textContent);
  const at = {};
  D.cols.forEach((c, i) => { if (c.a) { at[c.a] = i; } });
  const value = (row, c) => (D.dict[c] ? D.dict[c][row[c]] : row[c]);
  const filters = Array.from(document.querySelectorAll('select.rowfilter'));
  // the declined pairs count only with their box ticked
  const box = document.getElementById('show-declined');
  const off = id => (id === 'misses' || id === 'review') && box && !box.checked;
  let n = 0;
  D.tables.forEach(t => off(t.id) || t.rows.forEach(row => {
    if (filters.every(f => {
      if (!f.value) { return true; }
      const name = f.getAttribute('data-attr').replace(/^data-/, '');
      if (at[name] === undefined) { return true; }
      const have = value(row, at[name]) || '';
      return f.getAttribute('data-mode') === 'has'
        ? have.indexOf(f.value) !== -1 : f.value.split(',').indexOf(have) !== -1;
    })) { n++; }
  }));
  return n;
}"""


def _case(number: int, one_sided) -> casebook.Case:
    return casebook.Case(
        number=number, identification=adjudicate.L_THREE,
        corroborating=("birth_year",), via_alternative=(),
        relation=pairbook.DIFFERING[0],
        list_id=f"jms/{number:06d}", list_name=f"Person {number}",
        list_father="", list_birth_year="1900", list_birth_place="Sisak",
        list_statement="places the death at Jasenovac",
        list_statement_parts=("camp", "Jasenovac", False),
        list_citation="c", list_contested=(), list_contributing=(),
        list_link=None,
        register_id=f"mg64/{100000 + number}", register_name=f"Person {number}",
        register_father="Ivan", register_birth_year="1900",
        register_birth_place="", register_statement="",
        register_statement_parts=("place", "Đakovo", False),
        register_citation="c", register_link=None, evidence=[],
        one_sided=tuple(one_sided))


CASE_PATTERNS = (
    (),
    (("father_name", pairbook.SIDE_REGISTER),),
    (("birth_place", pairbook.SIDE_LIST),),
    (("father_name", pairbook.SIDE_REGISTER), ("birth_place", pairbook.SIDE_LIST)),
    (("father_name", pairbook.SIDE_INITIAL),),
)


@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class TheReviewToolInARealBrowser(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.cases = [_case(n, CASE_PATTERNS[n % len(CASE_PATTERNS)])
                     for n in range(1, 51)]
        cls.path = os.path.join(cls.dir.name, "review.html")
        with open(cls.path, "w", encoding="utf8") as handle:
            handle.write(review_tool._page(cls.cases, review_tool.PRINCIPAL))
        _launch(cls)

    @classmethod
    def tearDownClass(cls):
        for _name, browser in cls.browsers:
            browser.close()
        cls.pw.stop()
        cls.dir.cleanup()

    def _open(self, context):
        page = context.new_page()
        page.goto("file://" + self.path)
        page.wait_for_function("() => typeof CASES !== 'undefined' && "
                               "document.getElementById('verdict') !== null")
        page.evaluate("hideTerms()")
        return page

    def _expected(self, value):
        count = 0
        for case in self.cases:
            fields = [f for f, code in case.one_sided
                      if code != pairbook.SIDE_INITIAL]
            if (not value or (value == "+" and fields)
                    or (value == "-" and not fields) or value in fields):
                count += 1
        return count

    def test_the_filter_selects_the_cases_it_says_and_survives_a_reload(self):
        for name, browser in self.browsers:
            with self.subTest(browser=name):
                context = browser.new_context()
                page = self._open(context)
                self.assertEqual(page.evaluate("() => order.length"), 50)
                for value in ("+", "-", "father_name", "birth_place",
                              "birth_year", ""):
                    page.select_option("#fOneSided", value)
                    page.wait_for_timeout(50)
                    self.assertEqual(page.evaluate("() => order.length"),
                                     self._expected(value), value)
                page.select_option("#fOneSided", "birth_place")
                page.wait_for_timeout(50)
                page.reload()
                page.wait_for_function("() => typeof CASES !== 'undefined'")
                page.wait_for_timeout(300)
                self.assertEqual(
                    page.evaluate("() => order.length"),
                    self._expected(page.input_value("#fOneSided")))
                context.close()

    def test_a_case_is_tagged_with_its_silent_side(self):
        for name, browser in self.browsers:
            with self.subTest(browser=name):
                context = browser.new_context()
                page = self._open(context)
                number = next(c.number for c in self.cases
                              if len(c.one_sided) == 2)
                page.evaluate("(n) => showCase(n)", number)
                tags = page.inner_text(".case-head")
                self.assertIn("father name: only the register states it", tags)
                self.assertIn("birth place: only the list states it", tags)
                page.select_option("#lang", "de")
                page.wait_for_timeout(50)
                self.assertIn(
                    i18n.t("one_sided_register", "de").format(
                        field=i18n.FIELD_NAMES["de"]["father_name"]),
                    page.inner_text(".case-head"))
                context.close()


if __name__ == "__main__":
    unittest.main()
