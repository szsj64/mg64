# -*- coding: utf-8 -*-
"""The defects an independent UI test found, held fixed.

No browser and no build needed: each test reads what a generator writes.
The browser-level checks are in :mod:`tests.test_ui_large_scale`, which runs
against the real ``build/exports``.
"""

from __future__ import annotations

import os
import re
import unittest

from export import grid, htmlkit, i18n, pdfview, person_browser, review_tool
from export import source_browser, source_pair

HERE = os.path.dirname(os.path.abspath(__file__))
EXPORT = os.path.join(os.path.dirname(HERE), "export")


class TheSearchFoldsAccents(unittest.TestCase):
    """The shared page script (overview, agreement, person browser) wrote
    ``new RegExp("p{Diacritic}")`` -- a backslash lost to Python -- which
    threw and left the search accent-sensitive: "Jovanovic" missed
    "Jovanović"."""

    def test_the_pattern_reaches_the_browser_with_its_backslash(self):
        self.assertIn('new RegExp("\\\\p{Diacritic}", "gu")', htmlkit.SCRIPT)
        self.assertNotIn('new RegExp("\\p{Diacritic}"', htmlkit.SCRIPT.replace("\\\\p", ""))

    def test_dj_is_folded_by_hand(self):
        self.assertIn('.replace(/đ/g, "d")', htmlkit.SCRIPT)

    def test_the_grid_engine_too(self):
        with open(os.path.join(EXPORT, "grid.js"), encoding="utf8") as handle:
            self.assertIn('new RegExp("\\\\p{Diacritic}", "gu")', handle.read())


class TheHeadlineCountDivides(unittest.TestCase):
    """"2,484 of 73,522 shown" over a table that said "of 50,301 rows"."""

    def test_every_language_has_the_words(self):
        for key in ("grid_shown_split", "grid_part", "grid_part_pairs",
                    "grid_part_misses", "grid_part_review"):
            for code in i18n.CODES:
                self.assertTrue(i18n.t(key, code), (key, code))
        for code in i18n.CODES:
            self.assertIn("{parts}", i18n.t("grid_shown_split", code))

    def test_the_engine_uses_them(self):
        self.assertIn('"grid_shown_split"', grid.ENGINE)
        self.assertIn('"grid_part_" + t.id', grid.ENGINE)

    def test_a_chip_never_cuts_its_number(self):
        self.assertIn('<span class="cl">', grid.ENGINE)
        self.assertIn("#chips .chip b { flex: none; }", grid.STYLE)


class TheComparePage(unittest.TestCase):

    def test_distinct_records_follow_the_drop_downs(self):
        """romano__jms has romano on the left; with the Jasenovac list as
        source 1 the card printed romano's count first."""
        self.assertIn('e.linkage.split("__")[0] === A.value', source_pair.SCRIPT)

    def test_a_share_keeps_its_decimal(self):
        """5.0% was printed as "5%" beside "4.6%"."""
        self.assertIn("minimumFractionDigits: 1", source_pair.SCRIPT)


class TitlesAreNotLatex(unittest.TestCase):

    def test_an_en_dash(self):
        self.assertEqual(i18n.source_title("romano"), "Romano, Jevreji Jugoslavije 1941–1945")
        self.assertNotIn("--", htmlkit.sources_html())


class TheSourceFrontDoor(unittest.TestCase):

    def test_every_source_has_a_description(self):
        for name in ("tulekovic", "lukic", "dizdarevic", "baic", "miljkovic"):
            self.assertTrue(source_browser.note_for(name), name)

    def test_links_take_the_theme_color(self):
        self.assertIn("a { color: var(--link); }", htmlkit.STYLE)

    def test_the_search_box_is_named_and_the_buttons_say_what_they_do(self):
        # the markup is a literal in the module; read it there
        with open(source_browser.__file__, encoding="utf8") as handle:
            text = handle.read()
        self.assertIn('aria-label="Search every column"', text)
        self.assertIn(">Export CSV</button>", text)
        self.assertIn(">Export Excel</button>", text)
        self.assertIn("role=progressbar", text)


class TheReviewTool(unittest.TestCase):

    def test_a_way_home_and_the_shared_csv_button(self):
        page = review_tool._page([], home="../index.html")
        self.assertIn('href="../index.html" data-i18n="grid_home"', page)
        self.assertIn('class="jrl-csv" data-i18n="export_csv"', page)

    def test_the_answer_controls_are_named(self):
        self.assertIn("aria-label=\"' + esc(T.columns.verdict", review_tool.SCRIPT)
        self.assertIn("aria-label=\"' + esc(T.columns.notes", review_tool.SCRIPT)

    def test_quiet_text_passes_contrast(self):
        self.assertIn("--ink3:#5f6670", review_tool._LIGHT)
        self.assertIn("--ink3:#9aa1a8", review_tool._DARK)


class TheScanViewer(unittest.TestCase):

    def test_one_language_block_at_a_time(self):
        self.assertIn(".lang-block { display: none; }", pdfview._STYLE)
        self.assertIn(".lang-block.on { display: block; }", pdfview._STYLE)


class ThePersonIndex(unittest.TestCase):

    def test_the_jump_bar_writes_the_merged_letters(self):
        class Shard:
            def __init__(self, prefix, keys):
                self.prefix, self.part, self.keys = prefix, 1, keys
                self.name, self.records = prefix, len(keys)
                self.covers = (keys[0], keys[-1])
        page = person_browser.render_contents(
            [(Shard("io", ["iovan petar"]), 1), (Shard("sa", ["sarac ivo"]), 1)])
        bar = re.search(r'<nav class="az".*?</nav>', page, re.S).group(0)
        self.assertIn("I·J·Y", bar)
        self.assertIn("S·Š·Z·Ž", bar)


class WideTablesScrollInAPane(unittest.TestCase):

    def test_the_wrapper_is_a_pane(self):
        self.assertIn(".scroll { overflow: auto; max-height:", htmlkit.STYLE)
        self.assertIn(".scroll > table.rows thead th { top: 0; }", htmlkit.STYLE)


class TheExcelFileStatesItsSize(unittest.TestCase):

    def test_dimension(self):
        self.assertIn("<dimension ref=", grid.XLSX_SCRIPT)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
