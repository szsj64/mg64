# -*- coding: utf-8 -*-
"""The shared page script in a real browser: restored filters, and progress.

Two promises, both invisible to a
test that only reads the script's source, so this one runs it -- in Chrome and
in Firefox through Playwright, and is skipped where neither is installed.

**A refreshed page shows the rows its controls say.**  A browser that reloads a
page, or returns to it, puts its form controls back as the reader left them --
Chrome after the page's script has run -- and without an input or change event.  The script filtered the
rows by what the controls said when it ran, so the page showed every row under
a filter that claimed otherwise.  The invariant tested is the reader's: after
any reload, the rows shown are exactly the rows the controls select.

**Slow work shows progress, and finishes right.**  A table larger than
``SLICE`` rows is filtered a slice per frame with the bar showing how far it
has got, and a newer query supersedes an older one still running.  Tested: the
bar is gone when the page is ready, the count is right after a burst of typing,
and no row is left in the state of a superseded pass.
"""

from __future__ import annotations

import html
import os
import tempfile
import unittest

from export import htmlkit, i18n

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover - depends on the machine
    sync_playwright = None

ROWS = 10000          # above htmlkit's SLICE of 4,000, so filtering is sliced
KINDS = ("a", "b", "c", "d")


def _page() -> str:
    """A page built from the shared pieces the real pages use."""
    body = "\n".join(
        f'<tr data-fx="{KINDS[i % 4]}"><td>row{i:05d}</td>'
        f'<td>{"Petar" if i % 3 == 0 else "Marko"}</td></tr>'
        for i in range(ROWS))
    return f"""<!doctype html>
<html lang="{i18n.DEFAULT}" data-theme="auto">
<meta charset="utf-8">
<title>test</title>
<style>{htmlkit.STYLE}</style>
{htmlkit.progress_bar()}
<div class="chooser">{htmlkit.language_control()}</div>
<div class="controls">
<input id="q" type="search" autocomplete="off">
<span id="count" data-count-key="count_rows_shown"></span>
<select class="rowfilter" id="fx" data-attr="data-fx">
<option value="">all</option>
{"".join(f'<option value="{k}">{html.escape(k)}</option>' for k in KINDS)}
</select>
</div>
<table class="rows"><thead><tr><th>id</th><th>name</th></tr></thead>
<tbody>
{body}
</tbody></table>
<script>var I18N = {i18n.payload()};</script>
<script>{htmlkit.SCRIPT}</script>
</html>
"""


# How many rows are displayed, and how many the controls select, computed in
# the page from the DOM alone -- independently of the script under test.
_SHOWN = """() => Array.from(document.querySelectorAll('table.rows tbody tr'))
                  .filter(r => r.style.display !== 'none').length"""
_WANTED = """() => {
  const q = document.getElementById('q').value.trim().toLowerCase();
  const fx = document.getElementById('fx').value;
  return Array.from(document.querySelectorAll('table.rows tbody tr')).filter(r =>
    (!fx || r.getAttribute('data-fx') === fx) &&
    (!q || r.textContent.toLowerCase().indexOf(q) !== -1)).length;
}"""
_IDLE = """() => document.getElementById('jrl-progress').hidden"""


@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class InARealBrowser(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.path = os.path.join(cls.dir.name, "page.html")
        with open(cls.path, "w", encoding="utf8") as handle:
            handle.write(_page())
        cls.url = "file://" + cls.path
        cls.pw = sync_playwright().start()
        cls.browsers = []
        for name, launch in (("chrome", lambda: cls.pw.chromium.launch(channel="chrome")),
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

    def _open(self, browser):
        page = browser.new_page()
        page.goto(self.url)
        page.wait_for_function(_IDLE, timeout=30000)
        return page

    def _settled(self, page):
        page.wait_for_function(_IDLE, timeout=30000)
        page.wait_for_timeout(300)  # the restore checks at load and after
        page.wait_for_function(_IDLE, timeout=30000)

    def test_the_bar_is_gone_and_every_row_shown_when_the_page_is_ready(self):
        for name, browser in self.browsers:
            with self.subTest(browser=name):
                page = self._open(browser)
                self.assertEqual(page.evaluate(_SHOWN), ROWS)
                self.assertIn(f"{ROWS:,}", page.inner_text("#count"))
                page.close()

    def test_a_filter_is_applied(self):
        for name, browser in self.browsers:
            with self.subTest(browser=name):
                page = self._open(browser)
                page.select_option("#fx", "b")
                self._settled(page)
                self.assertEqual(page.evaluate(_SHOWN), ROWS // 4)
                page.close()

    def test_after_a_reload_the_rows_shown_are_the_rows_the_controls_select(self):
        for name, browser in self.browsers:
            with self.subTest(browser=name):
                page = self._open(browser)
                page.select_option("#fx", "c")
                self._settled(page)
                for _ in range(2):
                    page.reload()
                    self._settled(page)
                    self.assertEqual(page.evaluate(_SHOWN), page.evaluate(_WANTED),
                                     "shown rows disagree with the controls "
                                     f"(fx={page.input_value('#fx')!r})")
                page.close()

    def test_after_going_back_the_rows_shown_are_the_rows_the_controls_select(self):
        """The case that reproduced it: Chrome, back from another page.

        Measured with the check disabled: the filter came back as
        "c", and 8,500 rows were shown where it selects 2,500.
        """
        other = "file://" + os.path.join(self.dir.name, "other.html")
        with open(other[len("file://"):], "w", encoding="utf8") as handle:
            handle.write("<p>another page</p>")
        for name, browser in self.browsers:
            with self.subTest(browser=name):
                page = self._open(browser)
                page.select_option("#fx", "c")
                page.fill("#q", "petar")
                self._settled(page)
                page.goto(other)
                page.go_back()
                self._settled(page)
                self.assertEqual(page.evaluate(_SHOWN), page.evaluate(_WANTED),
                                 "shown rows disagree with the controls "
                                 f"(fx={page.input_value('#fx')!r}, "
                                 f"q={page.input_value('#q')!r})")
                page.close()

    def test_a_burst_of_typing_ends_in_the_right_rows(self):
        for name, browser in self.browsers:
            with self.subTest(browser=name):
                page = self._open(browser)
                page.select_option("#fx", "a")
                page.type("#q", "petar", delay=5)   # each key supersedes the last
                self._settled(page)
                self.assertEqual(page.evaluate(_SHOWN), page.evaluate(_WANTED))
                # rows 0, 12, 24, ... are kind "a" and named Petar
                self.assertEqual(page.evaluate(_SHOWN), len(range(0, ROWS, 12)))
                page.fill("#q", "")
                self._settled(page)
                self.assertEqual(page.evaluate(_SHOWN), ROWS // 4)
                page.close()

    def test_a_restored_language_box_shows_the_language_in_force(self):
        for name, browser in self.browsers:
            with self.subTest(browser=name):
                page = self._open(browser)
                page.select_option("#lang", "de")
                self._settled(page)
                page.reload()
                self._settled(page)
                self.assertEqual(page.input_value("#lang"),
                                 page.evaluate("() => document.documentElement.lang"))
                page.close()


if __name__ == "__main__":
    unittest.main()
