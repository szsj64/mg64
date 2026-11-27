# -*- coding: utf-8 -*-
"""Two things every table page here promises: it can be reordered, and it can be
addressed.

Both are shared behavior, both are invisible when they break, and both broke
once in a way no test would have caught.

**Sorting.**  It lives in :data:`export.htmlkit.SORTABLE` and is appended to
:data:`export.htmlkit.SCRIPT`, so a page that carries the toolbar gets it
without asking.  Two pages do not carry the toolbar and must ask --
:mod:`export.index_page` and the front door :mod:`export.source_browser`
writes -- and *those* are the ones a later edit will forget.  So the test here
is not "the script exists" but "every module in this package that emits a
``table.rows`` also emits something that makes it sortable", which is the
statement that would have caught the omission.

Nothing here runs the script; a unit test cannot.  What it can do is hold the
decisions the script depends on and that something else could quietly undo:
that the sort indicator is drawn from ``aria-sort`` by CSS rather than written
into the heading, because the language switch replaces a heading's innerHTML
and would throw a child element away; that the rule sets no ``position``,
because the heading is ``position: sticky`` and would stop sticking; and that
the affordance is keyed on an attribute only the script writes, so a page read
with no scripting does not offer what it cannot do.

**Addresses.**  ``overview.html`` links every case to ``review.html#case-<n>``.
That link pointed at the right case and landed on the wrong one for as long as
both pages existed: the review tool writes the case on screen into the location
bar on every render, the first render happens during start-up, and the code
that read the address read it *after* that -- so it read back what the page had
just written over the arrival address.  Every one of the 1,800 links opened
case one.  The test is that the address is read before anything renders.
"""

from __future__ import annotations

import os
import re
import unittest

from export import htmlkit, index_page, overview, review_tool, source_browser

HERE = os.path.dirname(os.path.abspath(__file__))
PACKAGE = os.path.join(os.path.dirname(HERE), "export")


def _source(name: str) -> str:
    with open(os.path.join(PACKAGE, f"{name}.py"), encoding="utf8") as handle:
        return handle.read()


def _js(name: str) -> str:
    with open(os.path.join(PACKAGE, f"{name}.js"), encoding="utf8") as handle:
        return handle.read()


class EveryTablePageCanBeSorted(unittest.TestCase):

    #: Modules that build a ``table.rows`` and so owe their reader a sort.
    #: Found rather than listed, so that a page added later is a failing test.
    def _emitters(self):
        found = []
        for name in sorted(os.listdir(PACKAGE)):
            if not name.endswith(".py"):
                continue
            text = _source(name[:-3])
            if re.search(r"""table class=['"]?rows""", text):
                found.append((name[:-3], text))
        return found

    def test_the_modules_that_emit_one_are_the_ones_expected(self):
        # A guard on the guard: if the search stops finding anything the test
        # below passes vacuously.
        self.assertEqual(
            {name for name, _text in self._emitters()},
            {"grid", "index_page", "overview", "person_browser",
             "source_browser"})

    def test_each_of_them_ships_the_sorting_script(self):
        for name, text in self._emitters():
            with self.subTest(module=name):
                if name == "grid":
                    # The case page and the linkage pages draw their rows
                    # from data and sort the data, not the
                    # rows: the engine has its own three-state sort.
                    continue
                self.assertRegex(text, r"htmlkit\.(SCRIPT|SORTABLE)")

    def test_the_grid_engine_sorts_in_three_states(self):
        from export import grid
        self.assertIn('"aria-sort", t.desc ? "descending" : "ascending"',
                      grid.ENGINE)
        self.assertIn("else { t.sortCol = -1; t.desc = false; }", grid.ENGINE)
        self.assertIn("t.order = null", grid.ENGINE)
        for name in ("pair_page", "html_workbook"):
            with self.subTest(module=name):
                self.assertIn("grid.page(", _source(name))

    def test_the_toolbar_script_carries_it_so_no_page_has_to_ask(self):
        self.assertTrue(htmlkit.SCRIPT.endswith(htmlkit.SORTABLE))
        self.assertNotIn(htmlkit.SORTABLE, htmlkit.SCRIPT[:-len(htmlkit.SORTABLE)])

    def test_the_two_pages_without_a_toolbar_ask_for_it_by_name(self):
        for name in ("index_page", "source_browser"):
            with self.subTest(module=name):
                self.assertIn("htmlkit.SORTABLE", _source(name))


class HowTheIndicatorIsDrawn(unittest.TestCase):

    #: The block of style that belongs to sorting, and only that.
    def _rules(self):
        return [line for line in htmlkit.STYLE.splitlines()
                if "sortable" in line or "aria-sort" in line]

    def test_there_are_rules_at_all(self):
        self.assertTrue(self._rules())

    def test_the_arrow_is_content_and_not_a_child_element(self):
        # The language switch fills a heading by setting innerHTML.  An arrow
        # written into the cell would survive exactly until the first switch.
        self.assertIn('th[aria-sort="ascending"]::after', htmlkit.STYLE)
        self.assertIn('th[aria-sort="descending"]::after', htmlkit.STYLE)
        self.assertNotIn("appendChild(arrow", htmlkit.SORTABLE)

    def test_no_rule_of_it_sets_position(self):
        # The heading is position: sticky.  Anything here setting position on
        # the same cell stops it sticking, and a header that scrolls away is
        # the fault this package already fixed once.
        for rule in self._rules():
            with self.subTest(rule=rule.strip()):
                self.assertNotIn("position:", rule)

    def test_the_affordance_appears_only_where_the_script_put_it(self):
        self.assertIn("th[data-sortable] { cursor: pointer", htmlkit.STYLE)
        self.assertIn('setAttribute("data-sortable"', htmlkit.SORTABLE)


class WhatTheSortDoesNotChange(unittest.TestCase):

    def test_a_third_click_puts_the_file_back_in_its_own_order(self):
        # Not a flourish.  The agreement page prints the analysis's order and
        # says outright that it is not a ranking; the index page lists a folder
        # in the order it walked it.  A sort with no way back would take that
        # reading away from a reader who tried one.
        self.assertIn("var restore = function", htmlkit.SORTABLE)
        self.assertIn("sortedBy = -1", htmlkit.SORTABLE)

    def test_it_reorders_and_never_writes(self):
        for forbidden in ("innerHTML", "textContent =", "fetch(",
                          "XMLHttpRequest", "localStorage"):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, htmlkit.SORTABLE)


class TheReaderIsToldWhenAControlIsWorking(unittest.TestCase):
    """Slow controls say so, and say so *before* they freeze the page.

    Measured in headless Chrome, not guessed at: the Excel button on the
    largest source browser takes about 2.9 seconds over its 657,101 rows and
    the CSV button about 1.7; a header click on the 3,678-row pair page takes
    about 1.6.  Scripting here is single-threaded, so all three freeze the page
    for the duration and a reader who is shown nothing clicks again.
    """

    def test_the_work_is_deferred_so_the_busy_state_is_painted_first(self):
        # One frame to schedule, a second that runs after the frame carrying
        # the busy state has been painted.  A single one is not enough and the
        # difference is invisible in the source, so it is pinned here.
        nested = ("window.requestAnimationFrame(function () {\n"
                  "      window.requestAnimationFrame(function () {\n"
                  "        try {\n"
                  "          work();")
        self.assertIn(nested, htmlkit.BUSY)

    def test_it_is_put_back_on_a_later_frame_and_not_at_once(self):
        # A second click during the freeze is queued and dispatched when the
        # thread is free.  Restoring immediately would let it through and start
        # the same export twice.
        self.assertIn("restoreLater(put)", htmlkit.BUSY)
        self.assertNotIn("finally {\n          put();", htmlkit.BUSY)

    def test_a_re_entrant_call_is_refused(self):
        self.assertIn('getAttribute("aria-busy") === "true"', htmlkit.BUSY)

    def test_the_width_is_pinned_before_the_label_is_swapped(self):
        # Or the toolbar reflows under the pointer, which is the fault the
        # feedback was added to avoid a version of.
        pin = htmlkit.BUSY.index("style.minWidth = element.offsetWidth")
        swap = htmlkit.BUSY.index("element.textContent = label")
        self.assertLess(pin, swap)

    def test_a_heading_cannot_be_disabled_so_it_takes_the_attribute_only(self):
        self.assertIn('element.tagName === "BUTTON"', htmlkit.BUSY)
        self.assertIn('table.rows thead th[aria-busy="true"]', htmlkit.STYLE)

    def test_the_heading_ring_stands_in_the_arrows_own_box(self):
        # Both states are a fixed 8px inline-block.  An arrow sized by its
        # glyph and a ring sized by its border are different widths, and in a
        # table laid out from its content that moved the clicked column by 7.5
        # pixels at the moment the reader was waiting to watch it.
        for rule in ('table.rows thead th[data-sortable]::after {',
                     'table.rows thead th[aria-busy="true"]::after {'):
            with self.subTest(rule=rule):
                where = htmlkit.STYLE.index(rule)
                block = htmlkit.STYLE[where:htmlkit.STYLE.index("}", where)]
                self.assertIn("display: inline-block", block)
                self.assertIn("width: 8px", block)
        # The spacing is a margin now.  Held as a non-breaking space inside the
        # content it was part of the box and could not be held constant.
        self.assertNotIn("\\\\00a0\\\\2195", htmlkit.STYLE)

    def test_the_busy_rules_come_after_the_sorting_rules(self):
        # They match them for specificity, so it is source order that decides
        # whether the ring or the arrow is drawn.
        self.assertLess(htmlkit.STYLE.index('th[data-sortable]::after'),
                        htmlkit.STYLE.index('th[aria-busy="true"]::after'))

    def test_less_motion_is_honored(self):
        self.assertIn("prefers-reduced-motion: reduce", htmlkit.STYLE)

    def test_a_fast_sort_does_not_flash_one(self):
        # Below the threshold the sort finishes inside a frame and a spinner
        # would be a flicker rather than an answer.
        self.assertIn("var SLOW = 800;", htmlkit.SORTABLE)
        self.assertIn("original.length >= SLOW && window.BUSY", htmlkit.SORTABLE)

    def test_the_sort_state_does_not_move_when_a_click_is_swallowed(self):
        # ``BUSY`` refuses a second click on a busy heading.  If the ascending
        # or descending state had already been advanced, the page would show an
        # arrow for a sort that never ran.
        guard = htmlkit.SORTABLE.index('headings[index].getAttribute("aria-busy")')
        state = htmlkit.SORTABLE.index("sortedBy = index;")
        self.assertLess(guard, state)

    def test_every_page_that_ships_the_sort_also_ships_the_busy_helper(self):
        # ``SORTABLE`` falls back to running the work directly if the helper is
        # missing, so forgetting this loses the feedback silently.
        self.assertIn(htmlkit.BUSY, htmlkit.SCRIPT)
        for name in ("index_page", "source_browser"):
            with self.subTest(module=name):
                self.assertIn("htmlkit.BUSY", _source(name))

    def test_the_browser_hook_keeps_the_plain_synchronous_export(self):
        # The two build functions take the button as an argument.  Called with
        # nothing -- which is how window.BROWSER calls them -- they run at once,
        # so a test can still assert on what they wrote.
        text = _js("source_browser")
        self.assertIn("function slow(button, work)", text)
        self.assertIn("if (button && nrows >= ANNOUNCE && window.BUSY)", text)
        self.assertIn("var ANNOUNCE = 20000;", text)

    def test_the_confirmation_is_asked_before_the_button_goes_busy(self):
        # A "very large file, continue?" prompt sitting over a page that says
        # it is working is a page lying about what it is waiting for.
        text = _js("source_browser")
        for name in ("buildCSV", "buildExcel"):
            with self.subTest(function=name):
                where = text.index(f"function {name}(button)")
                block = text[where:text.index("slow(button", where)]
                self.assertIn("if (tooMany()) { return; }", block)


class ColumnsThatCannotBeSortedOnWhatTheyShow(unittest.TestCase):
    """``data-sort`` is for a cell whose text is not its value."""

    def test_the_index_gives_the_size_column_the_byte_count(self):
        item = index_page.Item(
            path="a/b.xlsx", kind="workbook", title="b.xlsx", note="",
            rows=12, digest="", written="", recorded=False, size=1536)
        cell = index_page._row(item)
        # Shown in rounded kilobytes, compared as bytes: as text "2 kB" sorts
        # above "907 B", and the unit makes it not a number at all.
        self.assertIn('data-sort="1536"', cell)
        self.assertIn("2 kB", cell)

    def test_the_index_sorts_the_file_column_on_the_path(self):
        item = index_page.Item(
            path="pairs/zbl__jms.xlsx", kind="workbook", title="x", note="a note",
            rows=None, digest="", written="", recorded=False, size=1)
        self.assertIn('data-sort="pairs/zbl__jms.xlsx"', index_page._row(item))

    def test_a_missing_size_says_nothing_rather_than_zero(self):
        item = index_page.Item(
            path="gone.html", kind="page", title="x", note="", rows=None,
            digest="", written="", recorded=True, size=None)
        self.assertIn('data-sort=""', index_page._row(item))

    def test_the_source_door_sorts_its_size_column_on_the_bytes(self):
        self.assertIn("data-sort='{size}'", _source("source_browser"))


class TheOverviewOpensTheRecordsItShows(unittest.TestCase):

    def test_it_carries_an_address_column_for_each_side(self):
        for key in ("list_link", "register_link", "evidence_links"):
            with self.subTest(column=key):
                self.assertIn(key, overview.FROM_CASES)

    def test_each_address_sits_with_the_side_it_belongs_to(self):
        order = list(overview.FROM_CASES)
        self.assertLess(order.index("list_statement"), order.index("list_link"))
        self.assertLess(order.index("list_link"), order.index("register_name"))
        self.assertLess(order.index("register_statement"),
                        order.index("register_link"))
        self.assertLess(order.index("evidence_sources"),
                        order.index("evidence_links"))

    def test_the_citation_columns_are_still_left_out(self):
        # They say in prose what the address opens, and they are the widest
        # columns in the sheet.  Leaving them out was a decision, not an
        # oversight, and adding the links did not reverse it.
        for key in ("list_citation", "register_citation", "evidence_citations"):
            with self.subTest(column=key):
                self.assertNotIn(key, overview.FROM_CASES)


class TheReviewToolHonoursTheAddressItWasOpenedAt(unittest.TestCase):

    def test_the_arrival_address_is_read_before_anything_renders(self):
        script = review_tool.SCRIPT if hasattr(review_tool, "SCRIPT") else ""
        if not script:
            script = _source("review_tool")
        read = script.index("var arrivedAt = wantedCase(location.hash)")
        first_render = script.index("refilter(false);\napplyLang")
        acted_on = script.index("openAddressed(arrivedAt)")
        # This is the whole bug: reading after the first render reads back the
        # address the page has just written over the reader's.
        self.assertLess(read, first_render)
        self.assertLess(first_render, acted_on)

    def test_a_pasted_address_is_still_read_off_the_location_bar(self):
        # The start-up path passes the number in; the hashchange path has no
        # number to pass and must fall back, or a link pasted into a tab that
        # already has the tool open would do nothing.
        text = _source("review_tool")
        self.assertIn("if (number === undefined) { number = "
                      "wantedCase(location.hash); }", text)
        self.assertIn("if (!settingAddress) { openAddressed(); }", text)

    def test_the_overview_links_at_the_addresses_the_tool_answers_to(self):
        pattern = re.search(r'href="\{REVIEW_FILE\}#case-\{case\.number\}"',
                            _source("overview"))
        self.assertIsNotNone(pattern)
        self.assertEqual(overview.REVIEW_FILE, "review.html")
        self.assertIn("/^#case-([0-9]+)$/", _source("review_tool"))


class TheTermsPanelIsFoldedAndNotRemoved(unittest.TestCase):
    """The notice was a screen tall and sat on top of the table.

    Folding it is a presentation change and must stay one: the terms, the
    page's account of itself and the source titles are all still in the file,
    in all four languages, and the summary still says the page has conditions.
    """

    #: Every module that renders the panel, found rather than listed.
    def _panels(self):
        found = []
        for name in sorted(os.listdir(PACKAGE)):
            if not name.endswith(".py"):
                continue
            text = _source(name[:-3])
            if 'class="terms"' in text:
                found.append((name[:-3], text))
        return found

    def test_the_modules_that_render_it_are_the_ones_expected(self):
        self.assertEqual(
            {name for name, _text in self._panels()},
            {"agreement_page", "html_workbook", "overview", "pair_page",
             "person_browser", "source_pair"})

    def test_each_of_them_folds_it(self):
        for name, text in self._panels():
            with self.subTest(module=name):
                self.assertIn('<details class="terms">', text)
                self.assertNotIn('<div class="terms">', text)
                self.assertIn("htmlkit.terms_summary()", text)

    def test_the_fold_is_native_and_not_scripted(self):
        # A notice reachable only through JavaScript is a notice that can be
        # lost.  <details> opens by click, by keyboard and by find-in-page
        # with nothing running, and prints open.
        self.assertTrue(htmlkit.terms_summary().startswith("<summary "))
        for word in ("onclick", "addEventListener", "hidden"):
            with self.subTest(word=word):
                self.assertNotIn(word, htmlkit.terms_summary())

    def test_the_summary_says_what_is_inside_rather_than_help(self):
        # A reader who never opens it must still learn the page has terms.
        import export.i18n as i18n_module
        for code in i18n_module.CODES:
            with self.subTest(language=code):
                self.assertTrue(i18n_module.t("terms_summary", code).strip())
        self.assertIn("terms", i18n_module.t("terms_summary", "en").lower())

    def test_the_closed_panel_is_still_the_whole_notice(self):
        page = overview.render(())
        self.assertIn('<details class="terms">', page)
        self.assertNotIn("open>", page)          # closed on arrival
        import export.i18n as i18n_module
        for code in i18n_module.CODES:
            with self.subTest(language=code):
                self.assertIn(f'data-lang="{code}"', page)

    def test_the_summary_translates_like_the_rest_of_the_chrome(self):
        self.assertIn('data-i18n="terms_summary"', htmlkit.terms_summary())


if __name__ == "__main__":
    unittest.main()
