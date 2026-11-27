# -*- coding: utf-8 -*-
"""The review tool's recorded answers follow their pair, in a real browser.

Keying a reader's answers under ``'jrl-review-' + CASES.length`` and
``saved[case number]``, and importing a file's rows by case number while
ignoring the ``list_id`` and ``register_id`` the tool's own export writes,
fails silently.  A case number is a position in one
build's list: between the 2,303- and 2,461-case builds of the principal page
one number in 2,303 still named the same pair, so a file handed back from an
earlier build landed almost entirely on the wrong pairs, and said nothing.

What is tested here, in Chrome and in Firefox through Playwright (skipped where
neither can be launched), is the reader's invariant: **an answer is about a
pair, and wherever it reappears -- after an import into a rebuilt page whose
cases are renumbered and reordered, or after the page itself is rebuilt in
place -- it is shown on that pair and on no other.**  A row naming a pair the
page does not hold is counted and reported, never applied.  Answers stored
under the old key are brought across once, by number, and marked.
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest

from analysis import adjudicate

from export import casebook, pairbook, review_tool
from export.casebook import VERDICTS

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover - depends on the machine
    sync_playwright = None

LINKAGE = review_tool.PRINCIPAL


def _case(number: int, pair: int) -> casebook.Case:
    """Case ``number`` about pair ``pair`` (jms/00000<pair>, mg64/10000<pair>)."""
    return casebook.Case(
        number=number, identification=adjudicate.L_THREE,
        corroborating=("father_name", "birth_year"), via_alternative=(),
        relation=pairbook.DIFFERING[0],
        list_id=f"jms/{pair:06d}", list_name=f"Person {pair}",
        list_father="Ivan", list_birth_year=str(1900 + pair),
        list_birth_place="Sisak",
        list_statement="places the death at Jasenovac",
        list_statement_parts=("camp", "Jasenovac", False),
        list_citation="c", list_contested=(), list_contributing=(),
        list_link=None,
        register_id=f"mg64/{100000 + pair}", register_name=f"Person {pair}",
        register_father="Ivan", register_birth_year=str(1900 + pair),
        register_birth_place="Sisak",
        register_statement="names another place of death: Đakovo",
        register_statement_parts=("place", "Đakovo", False),
        register_citation="c", register_link=None, evidence=[])


#: The build a reader worked in: five pairs, numbered in order.
BEFORE = [_case(n, n) for n in range(1, 6)]
#: A rebuild of it: pair 3 gone, pair 6 new, and every case renumbered in the
#: opposite order -- so a verdict applied by number would land on another pair
#: in every single row.  Same case count as BEFORE, which is exactly the case
#: the old key could not tell apart.
AFTER = [_case(n, p) for n, p in enumerate((6, 5, 4, 2, 1), start=1)]

#: What the reader records, by pair.
ANSWERS = {1: VERDICTS[1], 2: VERDICTS[2], 3: VERDICTS[3]}


def _pair(p: int) -> str:
    return f"jms/{p:06d}\tmg64/{100000 + p}"


# Every case on the page, as pair -> [number, verdict, notes], read through the
# page's own storage accessor.
_BY_PAIR = """() => {
  const out = {};
  CASES.forEach(c => {
    const a = answerOf(c);
    out[c.list.record_id + '\\t' + c.register.record_id] = [c.number, a.verdict, a.notes];
  });
  return out;
}"""


@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class VerdictsFollowThePair(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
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

    # ------------------------------------------------------------- helpers
    def _write(self, name, cases):
        path = os.path.join(self.dir.name, name)
        with open(path, "w", encoding="utf8") as handle:
            handle.write(review_tool._page(cases, LINKAGE))
        return path

    def _open(self, context, path):
        page = context.new_page()
        page.on("dialog", lambda dialog: (self.dialogs.append(dialog.message),
                                          dialog.accept()))
        page.goto("file://" + path)
        page.wait_for_function("() => typeof CASES !== 'undefined' && "
                               "document.getElementById('verdict') !== null")
        page.evaluate("hideTerms()")
        return page

    def _answer(self, page, pair, verdict, notes=""):
        number = page.evaluate(
            "(k) => CASES.filter(c => c.list.record_id + '\\t' + "
            "c.register.record_id === k)[0].number", _pair(pair))
        page.evaluate("(n) => showCase(n)", number)
        page.select_option("#verdict", verdict)
        if notes:
            page.fill("#notes", notes)
            page.dispatch_event("#notes", "change")

    def _export(self, page):
        with page.expect_download() as caught:
            page.evaluate("exportJSON()")
        target = os.path.join(self.dir.name, f"export-{id(page)}.json")
        caught.value.save_as(target)
        with open(target, encoding="utf8") as handle:
            return target, json.load(handle)

    def setUp(self):
        self.dialogs = []

    # --------------------------------------------------------------- tests
    def test_an_imported_file_puts_each_verdict_on_its_own_pair(self):
        old = self._write("before.html", BEFORE)
        new = self._write("after.html", AFTER)
        for name, browser in self.browsers:
            with self.subTest(browser=name):
                self.dialogs = []
                working = browser.new_context()
                page = self._open(working, old)
                for pair, verdict in ANSWERS.items():
                    self._answer(page, pair, verdict, notes=f"note {pair}")
                exported, rows = self._export(page)
                working.close()

                # The file names every answer by its two ids.
                self.assertEqual(
                    {(r["list_id"], r["register_id"]): r["verdict"] for r in rows},
                    {tuple(_pair(p).split("\t")): v for p, v in ANSWERS.items()})

                fresh = browser.new_context()      # nothing in storage
                page = self._open(fresh, new)
                page.set_input_files("#importFile", exported)
                page.wait_for_function("() => window.JRL_LAST_IMPORT")
                self.assertEqual(page.evaluate("window.JRL_LAST_IMPORT"),
                                 {"matched": 2, "unmatched": 1})
                shown = page.evaluate(_BY_PAIR)
                for pair in (1, 2):
                    self.assertEqual(shown[_pair(pair)][1:],
                                     [ANSWERS[pair], f"note {pair}"],
                                     f"pair {pair} lost its answer")
                for pair in (4, 5, 6):
                    self.assertEqual(shown[_pair(pair)][1:], ["", ""],
                                     f"pair {pair} was given another pair's answer")
                # Case 1 of the new page is pair 6.  By number it would have
                # taken pair 1's verdict; it must hold none.
                self.assertEqual(shown[_pair(6)][0], 1)
                self.assertTrue(self.dialogs, "the reader was not told")
                self.assertIn("2", self.dialogs[-1])
                self.assertFalse(page.is_hidden("#notice"))
                fresh.close()

    def test_a_row_that_names_no_pair_is_reported_and_applied_to_nothing(self):
        new = self._write("after_only.html", AFTER)
        stray = os.path.join(self.dir.name, "by_number.json")
        with open(stray, "w", encoding="utf8") as handle:
            json.dump([{"number": 1, "verdict": VERDICTS[1], "notes": ""},
                       {"number": 2, "list_id": "jms/999999",
                        "register_id": "mg64/999999", "verdict": VERDICTS[2]}],
                      handle)
        for name, browser in self.browsers:
            with self.subTest(browser=name):
                context = browser.new_context()
                page = self._open(context, new)
                page.set_input_files("#importFile", stray)
                page.wait_for_function("() => window.JRL_LAST_IMPORT")
                self.assertEqual(page.evaluate("window.JRL_LAST_IMPORT"),
                                 {"matched": 0, "unmatched": 2})
                self.assertTrue(all(v[1] == "" for v in
                                    page.evaluate(_BY_PAIR).values()))
                context.close()

    def test_answers_follow_their_pair_when_the_page_is_rebuilt_in_place(self):
        for name, browser in self.browsers:
            with self.subTest(browser=name):
                path = self._write(f"inplace-{name}.html", BEFORE)
                context = browser.new_context()
                page = self._open(context, path)
                for pair, verdict in ANSWERS.items():
                    self._answer(page, pair, verdict)
                self._write(f"inplace-{name}.html", AFTER)   # the rebuild
                page.reload()
                page.wait_for_function("() => typeof CASES !== 'undefined'")
                shown = page.evaluate(_BY_PAIR)
                self.assertEqual(shown[_pair(1)][1], ANSWERS[1])
                self.assertEqual(shown[_pair(2)][1], ANSWERS[2])
                for pair in (4, 5, 6):
                    self.assertEqual(shown[_pair(pair)][1], "")
                self.assertIn(f"2/{len(AFTER)}", page.inner_text("#progressText"))
                # Pair 3 is not on this page, but its answer was not thrown
                # away: a later build that holds the pair shows it again.
                self._write(f"inplace-{name}.html", BEFORE)
                page.reload()
                page.wait_for_function("() => typeof CASES !== 'undefined'")
                self.assertEqual(page.evaluate(_BY_PAIR)[_pair(3)][1], ANSWERS[3])
                context.close()

    def test_answers_under_the_old_key_are_brought_across_once_and_marked(self):
        for name, browser in self.browsers:
            with self.subTest(browser=name):
                path = self._write(f"migrate-{name}.html", AFTER)
                context = browser.new_context()
                page = self._open(context, path)
                # What the previous version of the page stored: by number,
                # under a key carrying the number of cases.
                page.evaluate(
                    "(v) => localStorage.setItem('jrl-review-' + CASES.length,"
                    " JSON.stringify({'2': {verdict: v, notes: 'old'}}))",
                    VERDICTS[1])
                page.reload()
                page.wait_for_function("() => typeof CASES !== 'undefined'")
                shown = page.evaluate(_BY_PAIR)
                # Case 2 of this page is pair 5.
                self.assertEqual(shown[_pair(5)][1:], [VERDICTS[1], "old"])
                self.assertFalse(page.is_hidden("#notice"), "the reader was not told")
                self.assertIn("1", page.inner_text("#notice"))
                page.evaluate("hideTerms()")
                _, rows = self._export(page)
                self.assertEqual([r.get("attached_by_case_number") for r in rows],
                                 [True])
                # Once only: the next load neither repeats the notice nor
                # re-applies the old record over the reader's later changes.
                self._answer(page, 5, VERDICTS[2])
                page.reload()
                page.wait_for_function("() => typeof CASES !== 'undefined'")
                self.assertTrue(page.is_hidden("#notice"))
                self.assertEqual(page.evaluate(_BY_PAIR)[_pair(5)][1], VERDICTS[2])
                page.evaluate("hideTerms()")
                _, rows = self._export(page)
                self.assertNotIn("attached_by_case_number", rows[0],
                                 "the mark should go once the reader has answered")
                # And the old record itself is left where it was.
                self.assertTrue(page.evaluate(
                    "() => localStorage.getItem('jrl-review-' + CASES.length) !== null"))
                context.close()


if __name__ == "__main__":
    unittest.main()
