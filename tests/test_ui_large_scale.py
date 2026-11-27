# -*- coding: utf-8 -*-
"""The exported interfaces, tested in real browsers against the real build.

An independent test of the pages.  Every other browser test in this
folder renders a page from fixture rows; this one opens what is actually in
``<build>/exports`` -- the 27 linkage pages, the case page, ``compare.html``,
the review tools, the overview and agreement pages, the person browser, the
fifteen source browsers and the scan viewers -- and checks them against the
build's own statistics files.  It is skipped when there is no such folder.

Two sizes:

* by default a sample, in Chromium (Firefox for the travel chains), which
  takes a couple of minutes;
* with ``JRL_UI_FULL=1``, everything: all 27 linkage pages, all 105 pairs of
  sources, ~30 person files, all 15 source browsers, every page type in both
  browsers, light and dark, two languages.  Set ``JRL_UI_TIMINGS=<file>`` to
  have the measured timings written there as JSON.

What it holds the pages to (the brief's list):

1. one frame on every page: the slate bar, a Light | Auto | Dark radiogroup
   that the keyboard can drive, a language selector on a translated page, the
   explanations available, a way back to the index;
2. the language and the theme carried along chains of links, in Chromium and
   in Firefox (which gives every ``file://`` page its own storage);
3. the matching displays' controls, each checked against an expectation
   computed here in Python from the page's own data block;
4. the exports hold exactly the rows and columns shown;
5. the progress bar is a ``progressbar``, speaks the chosen language and
   goes away;
6. the person index: names as printed, the jump bar, symbols last, a search
   with and without diacritics;
7. ``compare.html``: every pair of sources against ``triangulate_stats.json``
   and ``link_all_stats.json``;
8. no web address left as plain text;
9. labels, focus, no sideways page scroll, contrast in both themes, no text
   drawn over other text;
10. the same control looks the same everywhere.
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
import tempfile
import time
import unicodedata
import unittest

from analysis.paths import build_root

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover - depends on the machine
    sync_playwright = None

try:
    import openpyxl
except ImportError:  # pragma: no cover
    openpyxl = None

BUILD = build_root()
EXPORTS = os.path.join(BUILD, "exports")
STATS = os.path.join(BUILD, "analysis")
FULL = os.environ.get("JRL_UI_FULL") == "1"
TIMINGS_FILE = os.environ.get("JRL_UI_TIMINGS")
WAIT = 180000
LANGS = ("hr", "de", "it", "en")

TIMINGS = []


def _have_build() -> bool:
    return os.path.isfile(os.path.join(EXPORTS, "index.html")) and \
        os.path.isdir(os.path.join(EXPORTS, "pairs_html"))


def _stats(name):
    with open(os.path.join(STATS, name), encoding="utf8") as handle:
        return json.load(handle)


def _linkages():
    return sorted(_stats("link_all_stats.json")["linkages"])


def url(rel: str, **query) -> str:
    q = "&".join(f"{k}={v}" for k, v in query.items())
    return "file://" + os.path.join(EXPORTS, rel) + (("?" + q) if q else "")


def fold(text: str) -> str:
    """What the pages do to a query: accents and case away, đ as d."""
    text = unicodedata.normalize("NFD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.lower().replace("đ", "d").replace("ß", "ss")


# --------------------------------------------------------------- browsers

PW = None
BROWSERS = {}


def setUpModule():
    global PW
    if sync_playwright is None:
        raise unittest.SkipTest("playwright is not installed")
    if not _have_build():
        raise unittest.SkipTest(f"no exports in {EXPORTS}")
    PW = sync_playwright().start()
    for name in ("chromium", "firefox"):
        try:
            BROWSERS[name] = getattr(PW, name).launch()
        except Exception:  # pragma: no cover - depends on the machine
            pass
    if "chromium" not in BROWSERS:
        PW.stop()
        raise unittest.SkipTest("Chromium could not be launched")


def tearDownModule():
    for browser in BROWSERS.values():
        browser.close()
    if PW is not None:
        PW.stop()
    if TIMINGS_FILE:
        with open(TIMINGS_FILE, "w", encoding="utf8") as handle:
            json.dump(TIMINGS, handle, indent=1, ensure_ascii=False)


def browsers(both: bool = False):
    """The browsers a test runs in: both when asked or under FULL."""
    names = ("chromium", "firefox") if (both or FULL) else ("chromium",)
    return [n for n in names if n in BROWSERS]


def timed(what: str, browser: str, seconds: float, **extra) -> None:
    TIMINGS.append(dict(what=what, browser=browser, seconds=round(seconds, 3),
                        **extra))


READY = """() => {
  const a = document.getElementById('jrl-progress');
  const b = document.getElementById('progress');
  return (!a || a.hidden) && (!b || b.hidden) && document.readyState === 'complete';
}"""

#: A page reaches the network for nothing: every request is file:, data:
#: or blob:.
LOCAL = ("file:", "data:", "blob:", "about:")


class Opened:
    """A page opened in a fresh context, with its errors and requests kept."""

    def __init__(self, browser: str, address: str, width: int = 1280,
                 height: int = 900, ready: bool = True, context=None,
                 declined: bool = True):
        self.browser = browser
        self.own_context = context is None
        self.context = context or BROWSERS[browser].new_context(
            viewport={"width": width, "height": height}, accept_downloads=True)
        self.page = self.context.new_page()
        self.page.set_default_timeout(WAIT)
        self.errors, self.remote = [], []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.on("request", lambda r: None if r.url.startswith(LOCAL)
                     else self.remote.append(r.url))
        start = time.time()
        self.page.goto(address, wait_until="load")
        if ready:
            self.page.wait_for_function(READY)
        self.seconds = time.time() - start
        # A linkage page reports the declined pairs only on
        # request; the checks below were written over every table, so they
        # ask for them.  DeclinedPairsOnRequest tests the default.
        if ready and declined and self.page.locator("#show-declined").count():
            self.page.check("#show-declined")
            self.page.wait_for_timeout(300)

    def close(self):
        if self.own_context:
            self.context.close()
        else:
            self.page.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


# ------------------------------------------------------------ page probes

#: The frame: the bar, the theme radiogroup, the language selector, the
#: explanations, the way home.
FRAME_JS = r"""() => {
  const q = s => document.querySelector(s);
  const bar = q('header.jrl-bar') || q('.top .header');
  const sw = q('#theme');
  const radios = sw ? Array.from(sw.querySelectorAll('input[type=radio]')) : [];
  const named = sw && sw.getAttribute('aria-labelledby')
      && document.getElementById(sw.getAttribute('aria-labelledby'));
  const help = !!(q('details.terms') || Array.from(document.querySelectorAll('button'))
      .some(b => /terms|help/i.test(b.id + ' ' + b.className + ' ' + (b.getAttribute('data-i18n') || '')))
      || !!q('#veil'));
  const home = Array.from(document.querySelectorAll('a[href]')).some(a =>
      /(^|\/)index\.html([?#].*)?$/.test(a.getAttribute('href'))
      && !/people\/index|sources\/index/.test(a.getAttribute('href')));
  return {
    bar: !!bar, barBg: bar ? getComputedStyle(bar).backgroundColor : null,
    title: bar && bar.querySelector('h1') ? bar.querySelector('h1').textContent.trim() : '',
    role: sw ? sw.getAttribute('role') : null, named: !!named,
    radios: radios.map(r => r.value), checked: (radios.find(r => r.checked) || {}).value,
    inBar: !!(bar && sw && bar.contains(sw)),
    lang: !!q('#lang'), langInBar: !!(bar && q('#lang') && bar.contains(q('#lang'))),
    help: help, home: home,
    theme: document.documentElement.getAttribute('data-theme'),
    htmlLang: document.documentElement.getAttribute('lang'),
  };
}"""

#: Controls a reader cannot identify without seeing them: no label element,
#: no aria-label, no title.
UNLABELED_JS = r"""() => {
  const vis = e => !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length);
  const named = e => e.getAttribute('aria-label') || e.getAttribute('aria-labelledby')
      || e.title || (e.id && document.querySelector('label[for="' + e.id + '"]'))
      || e.closest('label');
  return Array.from(document.querySelectorAll('input, select, textarea'))
    .filter(e => e.type !== 'hidden' && vis(e) && !named(e))
    .map(e => e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + (e.className ? '.' + e.className : ''));
}"""

#: Text drawn below WCAG AA contrast against what is actually behind it.
#: Only elements on screen; disabled controls are exempt, as WCAG exempts them.
CONTRAST_JS = r"""(limit) => {
  const parse = c => {
    const m = /rgba?\(([^)]+)\)/.exec(c || ''); if (!m) return null;
    const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number);
    return {r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1};
  };
  const lin = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  const lum = c => 0.2126 * lin(c.r) + 0.7152 * lin(c.g) + 0.0722 * lin(c.b);
  const over = (top, under) => ({r: top.r * top.a + under.r * (1 - top.a),
      g: top.g * top.a + under.g * (1 - top.a), b: top.b * top.a + under.b * (1 - top.a), a: 1});
  const behind = el => {
    const layers = [];
    for (let e = el; e; e = e.parentElement) {
      const c = parse(getComputedStyle(e).backgroundColor);
      if (c && c.a > 0) { layers.push(c); if (c.a >= 1) break; }
    }
    let base = parse(getComputedStyle(document.documentElement).backgroundColor);
    if (!base || base.a < 1) base = {r: 255, g: 255, b: 255, a: 1};
    for (let i = layers.length - 1; i >= 0; i--) base = over(layers[i], base);
    return base;
  };
  const opacity = el => { let o = 1; for (let e = el; e; e = e.parentElement) o *= Number(getComputedStyle(e).opacity); return o; };
  const out = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const seen = new Set();
  while (walker.nextNode()) {
    const node = walker.currentNode;
    if (!node.textContent.trim()) continue;
    const el = node.parentElement;
    if (!el || seen.has(el)) continue;
    seen.add(el);
    if (el.closest('script, style, option, [disabled], [aria-disabled="true"], [hidden]')) continue;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height || r.bottom < 0 || r.top > innerHeight || r.right < 0 || r.left > innerWidth) continue;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none') continue;
    const range = document.createRange(); range.selectNodeContents(node);
    const rr = range.getClientRects()[0]; if (!rr) continue;
    const x = Math.min(innerWidth - 1, Math.max(0, rr.left + rr.width / 2)),
          y = Math.min(innerHeight - 1, Math.max(0, rr.top + rr.height / 2));
    const hit = document.elementFromPoint(x, y);
    if (!hit || !(hit === el || el.contains(hit))) continue;
      if (el.closest('details:not([open]) > :not(summary)')) continue;
    let fg = parse(cs.color); if (!fg) continue;
    const bg = behind(el);
    fg = over({r: fg.r, g: fg.g, b: fg.b, a: fg.a * opacity(el)}, bg);
    const L1 = lum(fg), L2 = lum(bg);
    const ratio = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
    const size = parseFloat(cs.fontSize), bold = Number(cs.fontWeight) >= 700;
    const need = (size >= 24 || (bold && size >= 18.66)) ? 3 : 4.5;
    if (ratio < need) {
      out.push({text: node.textContent.trim().slice(0, 40), ratio: Math.round(ratio * 100) / 100,
                need: need, tag: el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.split(' ')[0] : ''),
                fg: cs.color, bg: 'rgb(' + [bg.r, bg.g, bg.b].map(Math.round).join(',') + ')'});
      if (out.length >= limit) break;
    }
  }
  return out;
}"""

#: Pieces of text drawn over other text: two text runs whose boxes intersect,
#: each of them on top at its own center (so a row scrolled under a sticky
#: bar, which is covered rather than overlapping, does not count).
OVERLAP_JS = r"""() => {
  const boxes = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode, el = node.parentElement;
    if (!el || !node.textContent.trim() || el.closest('script, style, option, select')) continue;
    const range = document.createRange(); range.selectNodeContents(node);
    for (const r of range.getClientRects()) {
      if (r.width < 2 || r.height < 2 || r.bottom < 0 || r.top > innerHeight || r.right < 0 || r.left > innerWidth) continue;
      const hit = document.elementFromPoint(Math.min(innerWidth - 1, r.left + r.width / 2), Math.min(innerHeight - 1, r.top + r.height / 2));
      if (!hit || !(hit === el || el.contains(hit))) continue;
      if (el.closest('details:not([open]) > :not(summary)')) continue;
      boxes.push({r: r, el: el, t: node.textContent.trim().slice(0, 30)});
    }
  }
  const out = [];
  for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
    const a = boxes[i].r, b = boxes[j].r;
    const w = Math.min(a.right, b.right) - Math.max(a.left, b.left);
    const h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    if (w > 3 && h > 3 && w * h > 0.25 * Math.min(a.width * a.height, b.width * b.height)) {
      if (boxes[i].el === boxes[j].el) continue;
      out.push(boxes[i].t + ' | ' + boxes[j].t);
      if (out.length > 10) return out;
    }
  }
  return out;
}"""

#: A web address printed as text and not as a link.
BARE_URL_JS = r"""() => {
  const out = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode, el = node.parentElement;
    // A facet's tick box names a value to filter on; its label is not prose.
    if (!el || el.closest('a, script, style, textarea, title, option, code.raw, label')) continue;
    const m = /https?:\/\/[^\s<>"]+/.exec(node.textContent);
    if (m) { out.push(m[0].slice(0, 80)); if (out.length > 10) break; }
  }
  return out;
}"""

#: Translation keys printed as if they were text (``grid_tolerance_n``).
RAW_KEY_JS = r"""() => {
  const out = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode, el = node.parentElement;
    if (!el || el.closest('script, style, code, .tag, td, .raw')) continue;
    const t = node.textContent.trim();
    if (/^[a-z]+(_[a-z0-9]+){1,5}$/.test(t)) out.push(t);
  }
  return out.slice(0, 10);
}"""

#: The headings shown in the first table's table view.
VISIBLE_HEADINGS_JS = """() => Array.from(document.querySelectorAll('section.card table.grid'))[0]
    ? Array.from(document.querySelectorAll('section.card table.grid')[0].querySelectorAll('thead tr:first-child th'))
        .filter(th => getComputedStyle(th).display !== 'none').length : 0"""

#: The four-language blocks: one shown per group, the page's language.
LANG_BLOCKS_JS = """() => {
  const shown = Array.from(document.querySelectorAll('.lang-block'))
      .filter(b => getComputedStyle(b).display !== 'none');
  const lang = document.documentElement.getAttribute('lang');
  return shown.filter(b => b.getAttribute('data-lang') !== lang).map(b => b.getAttribute('data-lang'));
}"""

SCROLL_JS = "() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]"


# ---------------------------------------------------------------- the pages

def _page_types():
    """One page of every type; the review pages and the person files twice."""
    people = sorted(f for f in os.listdir(os.path.join(EXPORTS, "people"))
                    if f.endswith(".html") and f != "index.html")
    reviews = sorted(f for f in os.listdir(os.path.join(EXPORTS, "review_linkages"))
                     if f.endswith(".html"))
    scans = sorted(f for f in os.listdir(os.path.join(EXPORTS, "scans"))
                   if f.endswith(".html"))
    return [
        ("index", "index.html", False),
        ("pairs", "pairs_html/romano__jms.html", True),
        ("pairs-principal", "pairs_html/jms__mg64.html", True),
        ("cases", "cases.html", True),
        ("compare", "compare.html", True),
        ("review", "review.html", True),
        ("review-linkage", "review_linkages/" + reviews[0], True),
        ("agreement", "agreement.html", True),
        ("overview", "overview.html", True),
        ("people-index", "people/index.html", True),
        ("person-file", "people/" + people[len(people) // 2], True),
        ("sources-index", "sources/index.html", False),
        ("source", "sources/romano.html", False),
        ("scan-viewer", "scans/" + scans[0], True),
    ]


#: Pages allowed to scroll the whole document sideways.  None: a wide table scrolls inside its own pane (htmlkit's ``.scroll``).
WIDE_BY_DESIGN = set()


def _set_theme(page, value):
    """Click the switch the way a reader does: on its visible label."""
    page.click(f'#theme label:has(input[value="{value}"])')


def _set_lang(page, code):
    page.select_option("#lang", code)
    page.wait_for_function(f"() => document.documentElement.lang === '{code}'")
    page.wait_for_function(READY)


def _dismiss_review_terms(page):
    page.evaluate("() => { if (window.hideTerms) { window.hideTerms(); } }")


@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class TheFrame(unittest.TestCase):
    """Brief items 1, 9 and 10 on one page of every type."""

    maxDiff = None

    def test_every_page_type(self):
        themes = ("light", "dark")
        for name, rel, translated in _page_types():
            for browser in browsers():
                for theme in themes:
                    with self.subTest(page=name, browser=browser, theme=theme):
                        self._one(browser, name, rel, translated, theme)

    def _one(self, browser, name, rel, translated, theme):
        """Every check on one page, all of them run: the failures are listed
        together rather than the first one hiding the rest."""
        bad = []

        def want(ok, what):
            if not ok:
                bad.append(what)

        with Opened(browser, url(rel, theme=theme)) as o:
            timed(f"load {rel}", browser, o.seconds, theme=theme)
            page = o.page
            if name.startswith("review"):
                _dismiss_review_terms(page)
            f = page.evaluate(FRAME_JS)
            want(f["bar"], "no title bar")
            want(f["role"] == "radiogroup", f"switch role {f['role']}")
            want(f["named"], "the switch has no accessible name")
            want(f["radios"] == ["light", "auto", "dark"], f"switch radios {f['radios']}")
            want(f["inBar"], "the switch is not in the title bar")
            want(f["checked"] == theme and f["theme"] == theme,
                 f"theme {f['theme']}, switch {f['checked']}")
            if translated:
                want(f["lang"] and f["langInBar"], "no language selector in the bar")
            if name not in ("index", "sources-index", "scan-viewer", "source"):
                want(f["help"], "no explanations on the page")
            if name not in ("index", "scan-viewer"):
                want(f["home"], "no way back to the index")
            bg = page.evaluate("() => getComputedStyle(document.body).backgroundColor")
            total = sum(int(x) for x in re.findall(r"\d+", bg)[:3])
            want(total < 200 if theme == "dark" else total > 600, f"body {bg} in {theme}")
            want(not o.errors, f"script errors {o.errors}")
            want(not o.remote, f"network requests {o.remote[:3]}")
            unlabeled = page.evaluate(UNLABELED_JS)
            want(not unlabeled, f"unlabeled controls {unlabeled}")
            if name not in WIDE_BY_DESIGN:
                sw, cw = page.evaluate(SCROLL_JS)
                want(sw <= cw + 1, f"page scrolls sideways {sw} > {cw}")
            low = page.evaluate(CONTRAST_JS, 8)
            want(not low, f"below AA contrast: {low}")
            over = page.evaluate(OVERLAP_JS)
            want(not over, f"text over text: {over}")
            keys = page.evaluate(RAW_KEY_JS)
            want(not keys, f"translation keys printed: {keys}")
            bare = page.evaluate(BARE_URL_JS)
            want(not bare, f"addresses not linked: {bare}")
            other = page.evaluate(LANG_BLOCKS_JS)
            want(not other, f"text in another language shown: {other}")
        self.assertEqual(bad, [])

    def test_the_switch_works_from_the_keyboard(self):
        for browser in browsers(both=True):
            for name, rel, _t in _page_types()[:6]:
                with self.subTest(page=name, browser=browser):
                    with Opened(browser, url(rel, theme="light")) as o:
                        if name.startswith("review"):
                            _dismiss_review_terms(o.page)
                        o.page.focus("#theme input:checked")
                        o.page.keyboard.press("ArrowRight")
                        self.assertEqual(o.page.evaluate(
                            "document.documentElement.getAttribute('data-theme')"), "auto")
                        o.page.keyboard.press("ArrowRight")
                        self.assertEqual(o.page.evaluate(
                            "document.documentElement.getAttribute('data-theme')"), "dark")
                        # the focus is drawn
                        ring = o.page.evaluate("""() => { const s = document.querySelector('#theme input:checked + span');
                              const c = getComputedStyle(s); return c.outlineStyle + ' ' + c.outlineWidth; }""")
                        self.assertNotIn("none", ring)

    def test_every_translated_page_in_every_language(self):
        for name, rel, translated in _page_types():
            if not translated:
                continue
            for code in (("hr", "de", "it") if FULL else ("hr",)):
                with self.subTest(page=name, lang=code):
                    with Opened("chromium", url(rel)) as o:
                        if name.startswith("review"):
                            _dismiss_review_terms(o.page)
                        english = o.page.evaluate("document.title")
                        _set_lang(o.page, code)
                        self.assertEqual(o.page.evaluate("document.documentElement.lang"), code)
                        if name != "scan-viewer":
                            self.assertNotEqual(o.page.evaluate("document.title"), english,
                                                "the title did not change language")
                        self.assertEqual(o.page.evaluate(RAW_KEY_JS), [])
                        self.assertEqual(o.page.evaluate(OVERLAP_JS), [])
                        self.assertEqual(o.errors, [])


# ----------------------------------------------------------------- travel

@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class TheChoicesAreRemembered(unittest.TestCase):
    """Storage alone carries the two choices where the browser shares it
    between file:// pages (Chromium; Firefox gives each file its own)."""

    def test_storage_alone(self):
        ctx = BROWSERS["chromium"].new_context()
        try:
            o = Opened("chromium", url("cases.html"), context=ctx)
            _set_lang(o.page, "it")
            _set_theme(o.page, "dark")
            o.close()
            o = Opened("chromium", url("agreement.html"), context=ctx)
            self.assertEqual(_state(o.page)[:2], ["it", "dark"])
            o.close()
        finally:
            ctx.close()



def _state(page):
    return page.evaluate("""() => [document.documentElement.getAttribute('lang'),
        document.documentElement.getAttribute('data-theme'), location.pathname.split('/').slice(-2).join('/'),
        location.hash, (document.querySelector('#lang') || {}).value || null]""")


@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class TheChoicesTravel(unittest.TestCase):
    """Brief item 2: chains of at least three links across page types."""

    def _click(self, page, selector):
        with page.expect_navigation():
            page.click(selector)
        page.wait_for_function(READY)

    def _check(self, page, code, theme, translated=True):
        lang, data_theme, where, _hash, chosen = _state(page)
        self.assertEqual(data_theme, theme, f"theme lost at {where}")
        switch = page.evaluate("(document.querySelector('#theme input:checked') || {}).value")
        self.assertEqual(switch, theme, f"switch shows another theme at {where}")
        if translated:
            self.assertEqual(lang, code, f"language lost at {where}")
            self.assertEqual(chosen, code, f"selector shows another language at {where}")
        else:
            self.assertIn(f"lang={code}", page.url, f"language not passed on at {where}")

    def test_chains(self):
        langs = LANGS if FULL else ("hr", "de")
        for browser in browsers(both=True):
            for code in langs:
                with self.subTest(browser=browser, lang=code):
                    self._chains(browser, code)

    def _chains(self, browser, code):
        theme = "dark"
        ctx = BROWSERS[browser].new_context(viewport={"width": 1280, "height": 900})
        try:
            # 1: people index (chosen there) -> index -> a pairs page -> index
            #    -> overview -> review.html#case-3
            o = Opened(browser, url("people/index.html"), context=ctx)
            page = o.page
            _set_lang(page, code)
            _set_theme(page, theme)
            self._click(page, 'header a[href="../index.html"]')
            self._check(page, code, theme, translated=False)
            self._click(page, 'a[href="pairs_html/romano__jms.html"]')
            self._check(page, code, theme)
            self._click(page, 'header a[href="../index.html"]')
            self._click(page, 'a[href="overview.html"]')
            self._check(page, code, theme)
            self._click(page, 'a[href="review.html#case-3"]')
            self._check(page, code, theme)
            self.assertEqual(_state(page)[3], "#case-3")
            shown = page.evaluate("(document.querySelector('.case-no') || {}).textContent || ''")
            self.assertIn("3", shown)
            o.close()
            # 2: index -> people index -> a person file
            o = Opened(browser, url("index.html", lang=code, theme=theme), context=ctx)
            page = o.page
            self._click(page, 'a[href="people/index.html"]')
            self._check(page, code, theme)
            self._click(page, "table.contents tbody tr:nth-child(40) a")
            self._check(page, code, theme)
            o.close()
            # 3: compare -> the full page of a linkage -> index -> compare
            o = Opened(browser, url("compare.html", lang=code, theme=theme, a="jms", b="romano"),
                       context=ctx)
            page = o.page
            self._check(page, code, theme)
            self._click(page, '#sp-links a[href^="pairs_html/"]')
            self._check(page, code, theme)
            self.assertIn("romano__jms", page.url)
            self._click(page, 'header a[href="../index.html"]')
            self._click(page, 'a[href="compare.html"]')
            self._check(page, code, theme)
            o.close()
            # 4: sources (English only) -> a source -> index -> cases
            o = Opened(browser, url("sources/index.html", lang=code, theme=theme), context=ctx)
            page = o.page
            self._click(page, 'a[href="jms.html"]')
            self._check(page, code, theme, translated=False)
            self._click(page, 'header a[href="../index.html"]')
            self._check(page, code, theme, translated=False)
            self._click(page, 'a[href="cases.html"]')
            self._check(page, code, theme)
            o.close()
        finally:
            ctx.close()


# --------------------------------------------------------- the grid pages

def _payload(page):
    return page.evaluate("() => window.GRID.data")


def _decoded(data, table_id):
    dicts = {int(c): v for c, v in data.get("dict", {}).items()}
    for table in data["tables"]:
        if table["id"] == table_id:
            return [[dicts[c][v] if c in dicts else v for c, v in enumerate(row)]
                    for row in table["rows"]]
    raise KeyError(table_id)


def _col(data, col_id):
    for c, col in enumerate(data["cols"]):
        if col["i"] == col_id:
            return c
    raise KeyError(col_id)


def _attr(data, name):
    for c, col in enumerate(data["cols"]):
        if col.get("a") == name:
            return c
    raise KeyError(name)


def _cell_text(v) -> str:
    """A cell as the text the page searches: a value as printed, a statement's
    place, an address by what it opens, an independent record's values."""
    if v in ("", None) or isinstance(v, (int, float)):
        return "" if v in ("", None) else str(v)
    if isinstance(v, str):
        return v
    tag = v[0]
    if tag == "S":
        return v[2] or ""
    if tag == "L":
        return v[4] or ""
    if tag == "V":
        return " ".join(" ".join([line[0]] + [_cell_text(x) for x in line[1:]]) for line in v[1])
    return ""


def _row_text(row, cols) -> str:
    return "\u0001".join(_cell_text(row[c]) for c in cols)


def _chip_numbers(page):
    """The total chip's two numbers and the sum of the other chips."""
    return page.evaluate(r"""() => {
      const n = s => Number(String(s).replace(/[^0-9]/g, ''));
      const chips = Array.from(document.querySelectorAll('#chips .chip'));
      const total = chips.find(c => c.classList.contains('total'));
      const nums = total ? (total.textContent.match(/[\d.,   ]*\d/g) || []).map(n) : [];
      const rest = chips.filter(c => !c.classList.contains('total') && c.querySelector('b'))
                        .map(c => n(c.querySelector('b').textContent));
      return {total: nums, rest: rest, shown: window.GRID.shown()};
    }""")


def _lead(page):
    """What the headline leads with: the pairs formed shown, where the page
    has a table of them, else every row shown."""
    # at a wider tolerance it leads with the sum of the pairs formed and
    # those added (an empty view where the wider table is switched off)
    return page.evaluate("(() => { const v = window.GRID.view('pairs'); "
                         "const w = window.GRID.view('wider') || []; "
                         "return v ? v.length + w.length : window.GRID.shown(); })()")


def _download(page, button, timeout=WAIT):
    with page.expect_download(timeout=timeout) as info:
        page.click(button)
    path = info.value.path()
    with open(path, "rb") as handle:
        return info.value.suggested_filename, handle.read()


def _settle(page):
    page.wait_for_timeout(250)
    page.wait_for_function(READY)


def _first_number(text):
    m = re.search(r"-?\d+(?:\.\d+)?", text or "")
    return float(m.group(0)) if m else None


@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class EveryPairsPage(unittest.TestCase):
    """Brief item 4: every linkage page loads, holds the linkage's pairs and
    exports a row."""

    def test_every_linkage(self):
        stats = _stats("link_all_stats.json")["linkages"]
        names = _linkages() if FULL else ["romano__jms", "zbl__mg64", "jms__znaci"]
        self.assertEqual(len(_linkages()), 27)
        for name in names:
            for browser in browsers():
                with self.subTest(linkage=name, browser=browser):
                    self._one(browser, name, stats[name]["links"])

    def _one(self, browser, name, links):
        with Opened(browser, url(f"pairs_html/{name}.html")) as o:
            timed(f"load pairs_html/{name}.html", browser, o.seconds)
            page = o.page
            data = _payload(page)
            pairs = _decoded(data, "pairs")
            self.assertEqual(len(pairs), links, "pairs on the page != link_all_stats")
            page.select_option("#f-frel", "")
            _settle(page)
            tally = page.inner_text("#tally-pairs")
            self.assertIn(f"{links:,}", tally.replace(" ", ",").replace(".", ","))
            counts = _chip_numbers(page)
            # the chips tally the pairs formed, as the headline leads with them
            self.assertEqual(sum(counts["rest"]), len(pairs), "chips do not add up")
            self.assertEqual(counts["total"][0], len(pairs))
            # The headline leads with the pairs formed and names the other
            # tables with rows showing as "also shown"; each
            # table's own tally still says "n of n".
            headline = page.inner_text("#chips .chip.total")
            footer = page.inner_text("#count")
            n = f"{len(pairs):,}"
            for text in (headline, footer):
                self.assertTrue(text.startswith(f"{n} pairs formed (of {n})"), text)
            for t in data["tables"]:
                if not t["rows"] or t["id"] == "wider":   # wider: hidden at ±0
                    continue
                m = f'{len(t["rows"]):,}'
                self.assertIn(f"{m} of {m}", page.inner_text(f'#tally-{t["id"]}'))
                if t["id"] != "pairs":
                    self.assertIn(m, headline)
            # one row out
            number = data["number"]
            first = pairs[0][number]
            page.evaluate("window.GRID.setView('table')")
            page.fill(f"#cf-{number}", f"={first}")
            _settle(page)
            # the pairs formed only at a wider tolerance stay hidden at ±0
            expected = sum(1 for t in data["tables"] if t["id"] != "wider"
                           for row in _decoded(data, t["id"]) if row[number] == first)
            self.assertEqual(page.evaluate("window.GRID.shown()"), expected)
            start = time.time()
            filename, raw = _download(page, "#export-csv")
            timed(f"export one row {name}", browser, time.time() - start)
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), "no BOM")
            rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
            self.assertEqual(len(rows) - 1, expected)
            self.assertTrue(filename.endswith(".csv"))
            self.assertEqual(o.errors, [])


@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class ThePrincipalPage(unittest.TestCase):
    """Brief items 3, 4 and 5 on the largest page, jms__mg64 (50,301 pairs)."""

    REL = "pairs_html/jms__mg64.html"

    @classmethod
    def setUpClass(cls):
        cls.stats = _stats("link_all_stats.json")["linkages"]["jms__mg64"]

    def test_full_and_filtered_exports(self):
        if openpyxl is None:
            self.skipTest("openpyxl is not installed")
        for browser in browsers():
            with self.subTest(browser=browser):
                self._exports(browser)

    def _exports(self, browser):
        with Opened(browser, url(self.REL)) as o:
            timed("load jms__mg64", browser, o.seconds)
            page = o.page
            data = _payload(page)
            total = sum(len(t["rows"]) for t in data["tables"])
            # filtered: the default narrowing and a surname
            page.fill("#q", "Abinun")
            _settle(page)
            shown = page.evaluate("window.GRID.shown()")
            self.assertGreater(shown, 0)
            filename, raw = _download(page, "#export-csv")
            rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
            self.assertEqual(len(rows) - 1, shown)
            self.assertTrue(all("abinu" in fold(" ".join(r)) for r in rows[1:]))
            # everything
            page.fill("#q", "")
            page.select_option("#f-frel", "")
            # every row includes the pairs formed only at a wider birth-year
            # tolerance, which the published setting (±0) leaves hidden
            if page.locator("#f-ftolw").count():
                page.select_option("#f-ftolw", "5")
            _settle(page)
            self.assertEqual(page.evaluate("window.GRID.shown()"), total)
            start = time.time()
            filename, raw = _download(page, "#export-csv")
            took = time.time() - start
            timed("export CSV all rows jms__mg64", browser, took, rows=total)
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
            text = raw.decode("utf-8-sig")
            self.assertIn("ć", text)
            self.assertIn("Đ", text)
            rows = list(csv.reader(io.StringIO(text)))
            self.assertEqual(len(rows) - 1, total)
            visible = page.evaluate(VISIBLE_HEADINGS_JS)
            self.assertEqual(len(rows[0]), visible + 1)   # + the table column
            page.wait_for_function("() => !document.getElementById('export-xlsx').disabled")
            start = time.time()
            filename, raw = _download(page, "#export-xlsx")
            took = time.time() - start
            timed("export Excel all rows jms__mg64", browser, took, rows=total)
            with tempfile.NamedTemporaryFile(suffix=".xlsx") as handle:
                handle.write(raw)
                handle.flush()
                book = openpyxl.load_workbook(handle.name, read_only=True)
                sizes = {ws.title: sum(1 for _r in ws.iter_rows(values_only=True))
                         for ws in book.worksheets}
                heads = [c.value for c in next(book.worksheets[0].iter_rows(max_row=1))]
                book.close()
            self.assertEqual(sum(sizes.values()) - len(sizes), total, sizes)
            self.assertEqual(len(heads), visible)
            self.assertEqual(sizes[list(sizes)[0]] - 1, self.stats["links"])
            self.assertEqual(o.errors, [])

    def test_the_progress_bar(self):
        """Shown at once while the page loads, gone when ready; determinate,
        in the reader's language, during an export; gone after."""
        for browser in browsers():
            with self.subTest(browser=browser):
                ctx = BROWSERS[browser].new_context(accept_downloads=True)
                page = ctx.new_page()
                page.set_default_timeout(WAIT)
                page.goto(url(self.REL, lang="hr"), wait_until="commit")
                page.wait_for_selector("#jrl-progress", state="attached")
                first = page.evaluate("""() => { const b = document.getElementById('jrl-progress');
                    return [b.getAttribute('role'), b.hidden, document.getElementById('jrl-progress-text').textContent]; }""")
                self.assertEqual(first[0], "progressbar")
                self.assertIn("Priprema", first[2])
                page.wait_for_function(READY)
                page.select_option("#f-frel", "")
                _settle(page)
                seen = []
                page.evaluate("""() => { window._seen = []; const b = document.getElementById('jrl-progress');
                    new MutationObserver(() => window._seen.push([b.hidden, b.getAttribute('aria-valuenow'),
                        document.getElementById('jrl-progress-text').textContent]))
                    .observe(b, {attributes: true, subtree: true, childList: true, characterData: true}); }""")
                with page.expect_download():
                    page.click("#export-xlsx")
                page.wait_for_function(READY)
                seen = page.evaluate("window._seen")
                values = [int(s[1]) for s in seen if s[1] is not None and not s[0]]
                self.assertTrue(values, "no determinate progress during the export")
                self.assertEqual(values, sorted(values))
                phrase = page.evaluate("I18N.hr.ui.busy_exporting")
                self.assertTrue(seen and all(s[2].startswith(phrase) for s in seen if not s[0]), seen[:3])
                self.assertTrue(page.evaluate("document.getElementById('jrl-progress').hidden"))
                # a first search over every row, and a sort, say so in Croatian
                for action, key in (("search", "busy_filtering"), ("sort", "busy_working")):
                    page.evaluate("window._seen = []")
                    if action == "search":
                        page.fill("#q", "Abinun")
                    else:
                        page.evaluate("window.GRID.setView('table')")
                        page.click("section.card table.grid thead th[data-c]:nth-child(5)")
                    page.wait_for_timeout(300)
                    page.wait_for_function(READY)
                    phrase = page.evaluate(f"I18N.hr.ui.{key}")
                    seen = page.evaluate("window._seen")
                    self.assertTrue(any(not s[0] and s[2].startswith(phrase) for s in seen),
                                    f"{action}: {seen[:3]}")
                    self.assertTrue(page.evaluate("document.getElementById('jrl-progress').hidden"))
                ctx.close()


@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class TheMatchingControls(unittest.TestCase):
    """Brief item 3, checked against the page's own data in Python."""

    PAGES = ("pairs_html/jms__mg64.html", "cases.html", "compare.html",
             "pairs_html/romano__mg64.html")

    def test_controls(self):
        pages = self.PAGES if FULL else self.PAGES[1:]
        for rel in pages:
            for browser in browsers():
                with self.subTest(page=rel, browser=browser):
                    with Opened(browser, url(rel)) as o:
                        self._controls(o, rel)

    def _controls(self, o, rel):
        page = o.page
        data = _payload(page)
        table_id = data["tables"][0]["id"]
        rows = _decoded(data, table_id)
        number = data["number"]
        # Compare is the view a page opens in, and it is record above record
        self.assertEqual(page.evaluate("document.documentElement.getAttribute('data-view')"), "compare")
        sides = page.evaluate("""(() => {
          let n = 0, r = document.querySelector('table.cmp tr.pair').nextElementSibling;
          while (r && !r.classList.contains('gap')) {
            if (r.classList.contains('side')) { n++; }
            r = r.nextElementSibling;
          }
          return n; })()""")
        self.assertEqual(sides, 2)
        # every relation, everything
        for sel in ("#f-frel", "#f-fpair"):
            if page.locator(sel).count() and sel == "#f-frel":
                page.select_option(sel, "")
        _settle(page)
        base = page.evaluate("window.GRID.shown()")
        # the chips match the rows shown
        c = _chip_numbers(page)
        self.assertEqual(c["total"][0], _lead(page))
        if c["rest"]:
            self.assertEqual(sum(c["rest"]), _lead(page))
        # column groups: the row number stays
        page.evaluate("window.GRID.setView('table')")
        groups = [g[0] for g in data["groups"]]
        for g in groups:
            page.click(f'#groups button[data-g="{g}"]')
        self.assertTrue(page.locator(f"table.grid thead th.c{number}").first.is_visible(),
                        "the row number was hidden")
        self.assertEqual(page.evaluate(VISIBLE_HEADINGS_JS), 1)
        page.click("#showall")
        # a text filter on a name column, against Python
        name_col = next(c for c, col in enumerate(data["cols"])
                        if col["i"].endswith("name") and not col.get("a") and col["g"] != "row")
        word = None
        for row in rows:
            v = row[name_col]
            if isinstance(v, str) and len(v) > 5:
                word = fold(v.split()[-1])[:5]
                break
        page.fill(f"#cf-{name_col}", word)
        _settle(page)
        sels = self._selects(page)
        want = sum(1 for t in data["tables"] for row in _decoded(data, t["id"])
                   if isinstance(row[name_col], str) and word in fold(row[name_col])
                   and self._passes(sels, data, row))
        self.assertEqual(page.evaluate("window.GRID.shown()"), want, f"filter {word!r}")
        page.fill(f"#cf-{name_col}", "")
        # a year range, against Python
        year_col = next(c for c, col in enumerate(data["cols"])
                        if col["i"].endswith("birth_year") and not col.get("a"))
        page.fill(f"#cf-{year_col}", "1900-1910")
        _settle(page)
        sels = self._selects(page)
        want = 0
        for t in data["tables"]:
            for row in _decoded(data, t["id"]):
                x = _first_number(row[year_col] if isinstance(row[year_col], str) else "")
                if x is not None and 1900 <= x <= 1910 and self._passes(sels, data, row):
                    want += 1
        self.assertEqual(page.evaluate("window.GRID.shown()"), want, "year range")
        c = _chip_numbers(page)
        self.assertEqual(c["total"][0], _lead(page))
        if c["rest"]:
            self.assertEqual(sum(c["rest"]), _lead(page))
        page.click("#clearall")
        _settle(page)
        # search, against Python: a surname anywhere in a row's text
        page.fill("#q", word)
        _settle(page)
        sels = self._selects(page)
        disp = [c for c, col in enumerate(data["cols"]) if not col.get("a")]
        want = sum(1 for t in data["tables"] for row in _decoded(data, t["id"])
                   if word in fold(_row_text(row, disp))
                   and self._passes(sels, data, row))
        self.assertEqual(page.evaluate("window.GRID.shown()"), want, f"search {word!r}")
        page.fill("#q", "")
        _settle(page)
        # the Compare view's filter boxes take a row when either record matches
        page.evaluate("window.GRID.setView('compare')")
        _settle(page)
        box = page.locator("table.cmp input.colfilter").first
        left, right = int(box.get_attribute("data-l")), int(box.get_attribute("data-r"))
        box.fill(word)
        _settle(page)
        sels = self._selects(page)
        want = sum(1 for t in data["tables"] for row in _decoded(data, t["id"])
                   if (word in fold(_row_text(row, [left])) or word in fold(_row_text(row, [right])))
                   and self._passes(sels, data, row))
        self.assertEqual(page.evaluate("window.GRID.shown()"), want, "compare filter")
        page.click("#clearall")
        _settle(page)
        self.assertEqual(page.locator("table.cmp input.colfilter").first.input_value(), "")
        # a heading sorts from the keyboard, ascending then descending
        page.evaluate("window.GRID.setView('table')")
        th = page.locator(f"section.card table.grid thead th.c{name_col}").first
        th.focus()
        page.keyboard.press("Enter")
        _settle(page)
        self.assertEqual(th.get_attribute("aria-sort"), "ascending")
        page.keyboard.press("Enter")
        _settle(page)
        self.assertEqual(th.get_attribute("aria-sort"), "descending")
        page.keyboard.press("Enter")
        _settle(page)
        self.assertIsNone(th.get_attribute("aria-sort"))
        # the coloring, by hand on the page drawn
        page.select_option("#tint", "all")
        self._check_tint(page, data)
        # pagination
        page.select_option("#psize", "50")
        pager = page.locator(".pager").first
        before = page.locator("table.grid tbody tr").first.get_attribute("data-r")
        if page.evaluate("window.GRID.shown()") > 50:
            pager.locator('button[aria-label]').nth(2).click()
            after = page.locator("table.grid tbody tr").first.get_attribute("data-r")
            self.assertNotEqual(before, after)
            self.assertEqual(page.locator("table.grid tbody").first.locator("tr").count(), 50)
        # go to a row on another page
        target = rows[min(len(rows) - 1, 137)][number]
        page.fill("#goto", str(target))
        page.press("#goto", "Enter")
        self.assertTrue(page.locator(f'tr.hit').count() >= 1, "go to # found nothing")
        # the tolerance selector adds the pairs a wider window forms, and
        # recounts (narrowing alone would change nothing: every published
        # pair forms at every tolerance)
        if page.locator("#f-ftolw").count():
            page.select_option("#f-ftolw", "0")
            _settle(page)
            last = page.evaluate("window.GRID.shown()")
            ftol = _attr(data, "ftol")
            for width in ("1", "2", "3", "4", "5"):
                page.select_option("#f-ftolw", width)
                _settle(page)
                now = page.evaluate("window.GRID.shown()")
                self.assertGreaterEqual(now, last, f"±{width} lost rows")
                sels = self._selects(page)
                want = sum(1 for t in data["tables"] for row in _decoded(data, t["id"])
                           if width in (row[ftol] or "")
                           and self._passes(sels, data, row, skip="ftol"))
                self.assertEqual(now, want, f"±{width}")
                c = _chip_numbers(page)
                self.assertEqual(c["total"][0], _lead(page))
                self.assertEqual(sum(c["rest"]), _lead(page))
                last = now
        self.assertEqual(o.errors, [])

    def _selects(self, page):
        """The row filters as set now: (attribute, has-mode, value)."""
        return page.evaluate("""() => Array.from(document.querySelectorAll('select.rowfilter'))
            .filter(s => s.value).map(s => [s.getAttribute('data-attr').replace(/^data-/, ''),
                                            s.getAttribute('data-mode') === 'has', s.value])""")

    def _passes(self, sels, data, row, skip=""):
        """Whether a decoded row passes those filters (other than ``skip``),
        read the way grid.js reads them."""
        for name, has, value in sels:
            if name == skip:
                continue
            try:
                c = _attr(data, name)
            except KeyError:
                continue
            have = row[c] or ""
            if has:
                if value not in have:
                    return False
            elif have not in value.split(","):
                return False
        return True

    def _check_tint(self, page, data):
        """Each compared pair of cells on the page drawn: blue where the two
        agree, yellow where they differ, nothing where one is silent."""
        cells = page.evaluate("""(cmp) => {
          const out = [];
          for (const tr of Array.from(document.querySelectorAll('table.grid tbody tr')).slice(0, 40)) {
            for (const c of cmp) {
              const l = tr.querySelector('td.c' + c[0]), r = tr.querySelector('td.c' + c[1]);
              if (!l || !r) continue;
              out.push([Number(tr.getAttribute('data-r')), c[0], c[1], c[2], l.className, r.className,
                        getComputedStyle(l).backgroundColor, l.closest('section').id]);
            }
          }
          return out;
        }""", data["compare"])
        self.assertTrue(cells)
        tables = {t["id"]: _decoded(data, t["id"]) for t in data["tables"]}
        blue, yellow = set(), set()
        for r, lc, rc, mode, lcls, rcls, bg, section in cells:
            row = tables[section[len("sec-"):]][r]
            if mode == "rel":
                continue
            lv, rv = row[lc], row[rc]
            if mode == "says":
                lv = lv[2] if isinstance(lv, list) and lv[0] == "S" else ""
                rv = rv[2] if isinstance(rv, list) and rv[0] == "S" else ""
            lv = lv if isinstance(lv, str) else ""
            rv = rv if isinstance(rv, str) else ""
            lv, rv = (" ".join(fold(v).split()) for v in (lv, rv))
            want = "" if not lv or not rv else ("ta" if lv == rv else "td")
            got = "ta" if "ta" in lcls.split() else ("td" if "td" in lcls.split() else "")
            self.assertEqual(got, want, (lv, rv))
            self.assertEqual(set(lcls.split()) & {"ta", "td"}, set(rcls.split()) & {"ta", "td"})
            (blue if got == "ta" else yellow if got == "td" else set()).add(bg)
        for bg in blue | yellow:
            r, g, b = (int(x) for x in re.findall(r"\d+", bg)[:3])
            self.assertFalse(g > r + 40 and g > b + 20, f"agreement drawn green: {bg}")
            self.assertFalse(r > g + 60 and r > b + 60, f"difference drawn red: {bg}")
        for bg in blue:
            r, g, b = (int(x) for x in re.findall(r"\d+", bg)[:3])
            self.assertGreater(b, r, f"agreement is not blue: {bg}")
        for bg in yellow:
            r, g, b = (int(x) for x in re.findall(r"\d+", bg)[:3])
            self.assertGreater(r, b, f"difference is not yellow: {bg}")
        legend = page.locator(".legend").first
        self.assertTrue(legend.is_visible())


# ------------------------------------------------------------ compare.html

@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class TheComparePage(unittest.TestCase):
    """Brief item 7: every pair of sources, every number from the build."""

    def test_every_pair_of_sources(self):
        tri = _stats("triangulate_stats.json")["linked_pairs_all_against_all"]
        links = _stats("link_all_stats.json")["linkages"]
        configured = {tuple(sorted(n.split("__"))): n for n in links}
        for browser in browsers():
            with self.subTest(browser=browser):
                with Opened(browser, url("compare.html")) as o:
                    page = o.page
                    names = page.evaluate("SP.names")
                    pairs = [(a, b) for i, a in enumerate(names) for b in names[i + 1:]]
                    self.assertEqual(len(pairs), 105)
                    if not FULL:
                        pairs = pairs[:12] + [("romano", "jms"), ("mg64", "jms")]
                    start = time.time()
                    for a, b in pairs:
                        self._pair(page, a, b, tri, links, configured)
                    timed("compare.html all pairs", browser, time.time() - start, pairs=len(pairs))
                    self.assertEqual(o.errors, [])

    def _pair(self, page, a, b, tri, links, configured):
        page.select_option("#sp-a", a)
        page.select_option("#sp-b", b)
        page.wait_for_timeout(30)
        got = page.evaluate(r"""() => {
          const n = s => s.replace(/[^0-9]/g, '');
          const cards = {};
          for (const c of document.querySelectorAll('#sp-cards .sp-card')) {
            cards[c.querySelector('.k').textContent.trim().toLowerCase()] = [c.querySelector('.v').textContent.trim(),
              (c.querySelector('.s') || {textContent: ''}).textContent.trim()];
          }
          const full = Array.from(document.querySelectorAll('#sp-links a')).filter(x => /pairs_html\//.test(x.getAttribute('href'))).map(x => x.getAttribute('href'));
          return {cards: cards, full: full, shown: window.GRID.shown(),
                  examples: Array.from(document.querySelectorAll('table.cmp tr.pair')).length};
        }""")
        key = f"{a}__{b}" if f"{a}__{b}" in tri else f"{b}__{a}"
        s = tri[key]
        num = lambda v: int(re.sub(r"[^0-9]", "", v) or -1)
        cards = got["cards"]
        where = f"{a} vs {b}"
        self.assertEqual(num(cards["linked pairs"][0]), s["pairs"], where)
        self.assertEqual(num(cards["firm pairs"][0]), s["firm"]["pairs"], where)
        self.assertEqual(num(cards["firm pairs whose death places differ"][0]), s["firm"]["places_differ"], where)
        self.assertIn(f'{s["firm"]["places_comparable"]:,}', cards["firm pairs whose death places differ"][1])
        self.assertEqual(num(cards["all pairs whose death places differ"][0]), s["places_differ"], where)
        self.assertIn(f'{s["places_comparable"]:,}', cards["all pairs whose death places differ"][1])
        pct = "—" if s["places_differ_pct"] is None else f'{s["places_differ_pct"]:.1f}%'
        self.assertIn(pct, cards["all pairs whose death places differ"][1], where)
        name = configured.get(tuple(sorted((a, b))))
        if name:
            self.assertEqual(got["full"], [f"pairs_html/{name}.html"], where)
            self.assertTrue(os.path.isfile(os.path.join(EXPORTS, "pairs_html", f"{name}.html")))
            st = links[name]
            left, right = name.split("__")
            first, second = (st["distinct_left_linked"], st["distinct_right_linked"]) \
                if left == a else (st["distinct_right_linked"], st["distinct_left_linked"])
            distinct = [k for k in cards if k.startswith("distinct records linked")][0]
            self.assertEqual(cards[distinct][0].replace(" ", ""), f"{first:,}/{second:,}", where)
            self.assertEqual(num(cards["pairs via a contested reading"][0]), st["links_via_alternative"])
            self.assertEqual(s["pairs"], st["links"], where)
        else:
            self.assertEqual(got["full"], [], where)
        self.assertEqual(got["shown"], got["examples"] if got["shown"] <= 100 else 100)


# --------------------------------------------------------------- people

@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class ThePersonBrowser(unittest.TestCase):
    """Brief item 6."""

    def test_the_index(self):
        for browser in browsers():
            with self.subTest(browser=browser):
                with Opened(browser, url("people/index.html")) as o:
                    page = o.page
                    labels = page.evaluate("""() => Array.from(document.querySelectorAll('table.contents tbody tr td:nth-child(2) a'))
                                              .map(a => a.textContent)""")
                    self.assertGreater(len(labels), 800)
                    # names as printed: capitals and diacritics present
                    self.assertTrue(any(re.search("[ČĆŠŽĐčćšžđ]", x) for x in labels))
                    self.assertTrue(any(re.search(r"[A-Z][a-z]", x) for x in labels))
                    self.assertTrue(all(" – " in x or x.strip() for x in labels))
                    # symbols last
                    sections = page.evaluate("""() => Array.from(document.querySelectorAll('h2')).map(h => h.id || h.textContent)""")
                    self.assertEqual(sections[-1], "symbols")
                    # the jump bar names what each letter holds
                    jump = page.evaluate("""() => Array.from(document.querySelectorAll('nav.az a')).map(a => [a.textContent, a.getAttribute('href')])""")
                    texts = " ".join(t for t, _h in jump)
                    for letter in ("J", "Ž", "Š", "Č", "W"):
                        self.assertIn(letter, texts, "the jump bar hides a letter it merges")
                    for _t, href in jump:
                        self.assertEqual(page.locator(href).count(), 1, href)
                    # the explanation of the order is there
                    intro = page.inner_text("p.intro")
                    self.assertIn("J", intro)
                    # a search with and without diacritics finds the same files
                    found = {}
                    for typed in ("Šarić", "Saric", "šarić", "Đorđević", "Djordjevic", "Jovanović", "Jovanovic"):
                        page.fill("#q", typed)
                        page.wait_for_timeout(350)
                        found[typed] = page.evaluate("""() => Array.from(document.querySelectorAll('table.contents tbody tr'))
                            .filter(tr => tr.offsetParent !== null && getComputedStyle(tr).display !== 'none').map(tr => tr.querySelector('a').getAttribute('href'))""")
                    self.assertTrue(found["Šarić"])
                    self.assertEqual(found["Šarić"], found["Saric"])
                    self.assertEqual(found["Šarić"], found["šarić"])
                    self.assertTrue(found["Jovanović"])
                    self.assertEqual(found["Jovanović"], found["Jovanovic"])
                    self.assertTrue(found["Đorđević"])
                    # a person file opens and holds the name looked for
                    page.fill("#q", "Jovanović")
                    page.wait_for_timeout(350)
                    href = found["Jovanović"][0]
                    with page.expect_navigation():
                        page.click(f'table.contents a[href="{href}"]')
                    page.wait_for_function(READY)
                    self.assertTrue(page.locator("table.rows tbody tr").count() > 0)
                    self.assertEqual(o.errors, [])

    def test_a_sample_of_person_files(self):
        files = sorted(f for f in os.listdir(os.path.join(EXPORTS, "people"))
                       if f.endswith(".html") and f != "index.html")
        step = max(1, len(files) // (30 if FULL else 6))
        sample = files[::step]
        for browser in browsers():
            for f in sample:
                with self.subTest(file=f, browser=browser):
                    with Opened(browser, url("people/" + f, lang="de", theme="dark")) as o:
                        timed("load people/" + f, browser, o.seconds)
                        page = o.page
                        fr = page.evaluate(FRAME_JS)
                        self.assertTrue(fr["bar"])
                        self.assertEqual(fr["htmlLang"], "de")
                        self.assertEqual(fr["theme"], "dark")
                        self.assertTrue(fr["home"])
                        self.assertGreater(page.locator("table.rows tbody tr").count(), 0)
                        self.assertEqual(page.evaluate(BARE_URL_JS), [])
                        self.assertEqual(page.evaluate(CONTRAST_JS, 5), [])
                        sw, cw = page.evaluate(SCROLL_JS)
                        self.assertLessEqual(sw, cw + 1, "sideways scroll")
                        self.assertEqual(o.errors, [])


# --------------------------------------------------------------- sources

@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class TheSourceBrowsers(unittest.TestCase):
    """All fifteen, each against its own record count on the front door."""

    def test_every_source(self):
        front = open(os.path.join(EXPORTS, "sources", "index.html"), encoding="utf8").read()
        names = sorted(f[:-5] for f in os.listdir(os.path.join(EXPORTS, "sources"))
                       if f.endswith(".html") and f != "index.html")
        self.assertEqual(len(names), 15)
        if not FULL:
            names = ["romano", "jms", "tulekovic"]
        for name in names:
            for browser in browsers():
                for theme in (("light", "dark") if FULL else ("dark",)):
                    with self.subTest(source=name, browser=browser, theme=theme):
                        with Opened(browser, url(f"sources/{name}.html", theme=theme)) as o:
                            timed(f"load sources/{name}.html", browser, o.seconds, theme=theme)
                            page = o.page
                            status = page.inner_text("#status")
                            m = re.search(r"of ([\d,]+)", status)
                            self.assertTrue(m, status)
                            n = m.group(1)
                            self.assertRegex(front, rf"{name}</a></td><td[^>]*>{n}<", status)
                            fr = page.evaluate(FRAME_JS)
                            self.assertTrue(fr["bar"] and fr["home"])
                            self.assertEqual(fr["theme"], theme)
                            self.assertEqual(page.evaluate(UNLABELED_JS), [])
                            self.assertEqual(page.evaluate(BARE_URL_JS), [])
                            self.assertEqual(page.evaluate(CONTRAST_JS, 5), [])
                            self.assertEqual(o.errors, [])
                            self.assertEqual(o.remote, [])


# ----------------------------------------------------------- consistency

@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class TheSameControlEverywhere(unittest.TestCase):
    """Brief item 10: the export buttons, the switch and the bar."""

    PAGES = ("pairs_html/romano__jms.html", "cases.html", "compare.html",
             "review.html", "sources/romano.html")

    def test_export_buttons(self):
        seen = {}
        for rel in self.PAGES:
            with Opened("chromium", url(rel)) as o:
                got = o.page.evaluate(r"""() => Array.from(document.querySelectorAll('button'))
                    .filter(b => /csv|excel/i.test(b.textContent) && b.offsetParent !== null)
                    .map(b => [/csv/i.test(b.textContent) ? 'csv' : 'xlsx', b.textContent.trim(),
                               getComputedStyle(b).backgroundColor, getComputedStyle(b).color])""")
                seen[rel] = got
        for rel, buttons in seen.items():
            kinds = {k: (label, bg, fg) for k, label, bg, fg in buttons}
            self.assertIn("csv", kinds, rel)
            label, bg, fg = kinds["csv"]
            self.assertEqual(bg, "rgb(31, 95, 168)", f"{rel}: CSV is not the shared blue")
            self.assertEqual(fg, "rgb(255, 255, 255)", rel)
            self.assertEqual(label, "Export CSV", rel)
            if "xlsx" in kinds:
                label, bg, fg = kinds["xlsx"]
                self.assertEqual(bg, "rgb(30, 123, 52)", f"{rel}: Excel is not the shared green")
                self.assertEqual(fg, "rgb(255, 255, 255)", rel)
                self.assertEqual(label, "Export Excel", rel)

    def test_the_bar_and_switch_look_the_same(self):
        looks = {}
        for _name, rel, _t in _page_types():
            with Opened("chromium", url(rel, theme="light")) as o:
                looks[rel] = o.page.evaluate("""() => {
                  const bar = document.querySelector('header.jrl-bar') || document.querySelector('.top .header');
                  const on = document.querySelector('#theme input:checked + span');
                  return [getComputedStyle(bar).backgroundColor, getComputedStyle(on).backgroundColor,
                          getComputedStyle(on).color, Math.round(on.getBoundingClientRect().height)];
                }""")
        values = set(tuple(v) for v in looks.values())
        self.assertEqual(len(values), 1, looks)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()


@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class DeclinedPairsOnRequest(unittest.TestCase):
    """The pairs a linkage declined are not on the page, in the
    count, the chips or an export until the reader ticks the box."""

    def test_default_and_on_request(self):
        for browser in browsers():
            with self.subTest(browser=browser):
                with Opened(browser, url("pairs_html/romano__jms.html"),
                            declined=False) as o:
                    page = o.page
                    data = _payload(page)
                    pairs = _decoded(data, "pairs")
                    page.select_option("#f-frel", "")
                    _settle(page)
                    self.assertEqual(page.evaluate("window.GRID.shown()"), len(pairs))
                    self.assertTrue(page.evaluate(
                        "document.getElementById('sec-misses').hidden"))
                    self.assertNotIn("not linked", page.inner_text("#chips .chip.total"))
                    page.check("#show-declined")
                    _settle(page)
                    misses = _decoded(data, "misses")
                    self.assertEqual(page.evaluate("window.GRID.shown()"),
                                     len(pairs) + len(misses))
                    self.assertIn(f"{len(misses):,} pairs not linked",
                                  page.inner_text("#chips .chip.total"))
                    self.assertEqual(o.errors, [])
