# -*- coding: utf-8 -*-
"""A page of a scan, at an address, with the cited line marked.

    python3 -m export.pdfview -o scans/ -v      # viewers for a whole build

An exported case ends in a citation and an address: *1964 register of war
victims, file Hrv.pdf, p. 412, col. left*, and a link that opens a
thirty-megabyte PDF somewhere near page 412.  That link is the best a
publisher's address can do and it is not much.  It hands the reader a document
viewer, a scroll bar and the job of finding one line among six hundred; and
whether it lands on the right page at all is a decision taken by software this
package does not control.

This module writes the missing half: one HTML file per scan, holding the pages
the exports actually cite, with the line the record was read from marked and
addressable.  A link into it opens at that line, in any browser, from a
double-clicked file, with nothing installed and nothing fetched.

Why the transcription is the page and the facsimile is the offer
---------------------------------------------------------------
This is the one design decision here worth arguing, because the obvious build
is the other way round: embed the PDF, drive it to the page, and let the reader
look at the scan.  That was measured before it was rejected.

* Of the eleven fragment parameters RFC 8118 registers, current browsers
  implement ``page`` and little else.  ``search`` -- the one that would
  highlight a name -- is implemented by no mainstream engine except Mozilla's
  pdf.js.  Building on it would be building on something unreachable.
* Shipping pdf.js to reach it does not work either.  Its viewer is loaded as ES
  modules, and module scripts are fetched in CORS mode, which the ``file:``
  scheme cannot satisfy: opened from disk in a current Chrome it fails before
  it has looked at any PDF.  Making it work means asking the reader to run a
  web server, and a reader who has been sent a folder of files will not.
* pdf.js also matches diacritics strictly, so a search for *Pavelic* finds
  nothing where *Pavelić* finds eight hits.  Against OCR of Croatian and
  Serbian that fails constantly and silently -- it lands on page one and says
  nothing -- and the failure falls hardest on exactly the readers who cannot
  type the diacritics.
* A mark written into the file has none of these problems.  It is decided here,
  once, against the same text the parser read, by code that can be tested.
  Nothing is matched in the browser, so nothing can fail to match there.

This is also what comparable projects do.  Chronicling America, the Internet
Archive's BookReader and IIIF viewers all address a page by an integer and
highlight from stored coordinates rather than from a PDF parameter; and
DocumentCloud, which is a PDF viewer for journalists and had every reason to do
otherwise, reduces its highlighting to wrapping matches in ``<mark>``.

So: the transcription is the page, and it carries the mark.  The facsimile is
offered beside it -- one button, loaded only when asked, because a scan is
tens of megabytes and a reader who wanted the transcription should not pay for
one -- and the outbound link to the publisher's copy is always there.  What the
reader sees first is the text this study actually read, which is also the text
they need in order to tell a mistake in the parsing from a mistake in the
scanning.

The address of the PDF gets ``#page=N`` and, after it, a text directive naming
the person.  Chrome has honored those inside its own PDF viewer since version
134, case- and diacritic-insensitively, which is better than anything the open
parameters offer; every other browser ignores the directive and opens at the
page.  It is written as an extra because it costs nothing and can only help.

What this file may contain
--------------------------
Only pages some export cites, and only for scans this build holds the text of.
A viewer for a scan whose pages cannot be shown would be a page of links the
export already has, and is not written.  Nothing here is committed: it is built
locally, from a build its reader made, and it names people who were killed.
"""

from __future__ import annotations

import argparse
import html
import os
import functools
import re
import unicodedata
import dataclasses
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple
from urllib.parse import quote

from export import i18n
from export.pagetext import Reader, Scan

#: Where an export puts its viewers, relative to the export file itself.  One
#: directory shared by every export in the same folder: the viewers depend on
#: the build and not on which export asked for them, and two exports of one
#: build should not write two copies.
DIRNAME = "scans"

#: Tokens this short are not looked for in a page.  Initials and the particles
#: in a name -- "v.", "de" -- occur on every line of a printed roster, and a
#: mark placed on one of those is a mark in the wrong place, which is worse
#: than no mark at all.
MIN_TOKEN = 3


# ------------------------------------------------------------------ folding

#: Croatian and Serbian letters that carry no canonical decomposition, so
#: ``unicodedata`` will not strip them.  Only same-length pairs belong here:
#: see :func:`_fold`.
_STROKES = {"\u0111": "d", "\u0110": "D", "\u00f0": "d", "\u00d0": "D"}


@functools.lru_cache(maxsize=1 << 20)
def _fold(text: str) -> str:
    """Lower-cased and stripped of diacritics, one character for one character.

    Remembered on the string: :func:`locate` folds every line of a
    page once for every person printed on it, and the same lines were folded
    761,622 times in the first four minutes of the person browser -- half of
    its time.  A pure function of its argument, so a remembered fold is the fold.

    The length has to be preserved, and that is why this does not call
    :func:`linkkit.namenorm.fold_diacritics` or :func:`linkkit.fate.fold`.
    Both are correct for comparing two strings and neither promises to return
    a string as long as it was given -- German ``ß`` folds to ``ss`` under
    both.  Here the folded string is only ever used to find an offset that is
    then applied to the *original* line, so a fold that shifted the offsets by
    one would put the mark one character out, silently and in every language.

    A character whose fold is not exactly one character is therefore left
    alone.  It will not match a folded query, which loses a highlight; the
    alternative loses the alignment, which moves one.
    """
    out = []
    for char in text.lower():
        folded = _STROKES.get(char)
        if folded is None:
            stripped = "".join(
                c for c in unicodedata.normalize("NFKD", char)
                if not unicodedata.combining(c))
            folded = stripped if len(stripped) == 1 else char
        out.append(folded)
    return "".join(out)


def name_tokens(name: str) -> Tuple[str, ...]:
    """The parts of a name worth looking for on a page, folded.

    Order is not kept and is not wanted: the sources print *Antolić Marko* and
    *Marko Antolić* for the same person, and a roster may set the surname in a
    column of its own.  What is asked of a line is that it carry all of them,
    wherever they fall.
    """
    parts = [_fold(part) for part in re.split(r"[^\w]+", name) if part]
    return tuple(part for part in parts if len(part) >= MIN_TOKEN)


def _spans_on(line: str, tokens: Sequence[str]) -> List[Tuple[int, int]]:
    """Where each token falls on one line, as offsets into the line itself.

    Whole words only.  A roster of Croatian surnames is dense in short common
    stems, and an unanchored search for "Ilic" marks the middle of "Milicevic".
    """
    folded = _fold(line)
    found: List[Tuple[int, int]] = []
    for token in tokens:
        for match in re.finditer(r"(?<!\w)" + re.escape(token) + r"(?!\w)",
                                 folded):
            found.append((match.start(), match.end()))
            break
    return sorted(found)


def locate(lines: Sequence[str], name: str) -> Tuple[int, List[Tuple[int, int]]]:
    """The line a person is printed on, and where their name falls on it.

    Returns a 1-based line number and the offsets to mark, or ``(0, [])`` when
    the page does not carry the name.  Not carrying it is ordinary and not an
    error: the OCR may have mangled it, the register may print it in a form the
    linkage matched through a variant table, and a document may cite a page for
    a list that begins on the one before.  The caller then addresses the page
    and marks nothing, which is what the citation alone would have given.

    The best line is the one carrying most of the name.  Ties go to the first,
    because a printed list runs down the page and the first is the earlier
    entry; a tie means the page names two people this study cannot tell apart
    by name alone, and preferring the later one would be a claim, not a
    convenience.
    """
    tokens = name_tokens(name)
    if not tokens:
        return 0, []
    best_line, best_spans = 0, []
    for number, line in enumerate(lines, start=1):
        spans = _spans_on(line, tokens)
        if len(spans) > len(best_spans):
            best_line, best_spans = number, spans
        if len(best_spans) == len(tokens):
            break
    # A single token of a multi-part name is not a person, it is a coincidence:
    # "Marko" appears on most pages of most of these rosters.  A whole name of
    # one token is accepted, because that is all the source gave.
    if len(best_spans) < min(2, len(tokens)):
        return 0, []
    return best_line, best_spans


# ------------------------------------------------------------------ addresses

#: How much longer than the name the printed stretch may be before it is not
#: trusted as one entry: room for a father's name in brackets, not for the
#: next entry on a two-column line.
_PRINTED_SLACK = 40


def printed_name(lines: Sequence[str], line: int,
                 spans: Sequence[Tuple[int, int]], name: str) -> str:
    """The name as the page prints it, for the outbound text directive.

    A record's name is held as "Milan Babić", but the 1964 register prints
    "Babić (Marijan) Milan" -- surname first, the father's name between -- and
    a directive asking a PDF viewer for "Milan Babić" finds nothing on that
    page.  So the directive takes the stretch of the located line from the
    first matched name part to the last, exactly as printed.  Where nothing
    was located, or the stretch is too long to be one entry, the longest
    matched part is used alone; with no match at all, the name as held.
    """
    if not (spans and 1 <= line <= len(lines)):
        return name
    text = lines[line - 1]
    start, end = min(s for s, _ in spans), max(e for _, e in spans)
    stretch = " ".join(text[start:end].split())
    if stretch and len(stretch) <= len(name) + _PRINTED_SLACK:
        return stretch
    longest = max(spans, key=lambda span: span[1] - span[0])
    return " ".join(text[longest[0]:longest[1]].split()) or name


def anchor(page: int, line: int = 0) -> str:
    """The fragment that opens one page, or one line of it."""
    return f"p{page}l{line}" if line else f"p{page}"


def pdf_address(url: str, page: int, name: str = "") -> str:
    """The publisher's PDF, opened at a page, and at a name where one is given.

    ``#page=`` is the only open parameter that can be relied on.  The text
    directive after it is read by Chrome's own PDF viewer and ignored by every
    other, so it is written whenever there is a name to write and never
    depended on.  The name is percent-encoded; a text directive is terminated
    by a comma, so a name containing one would otherwise be read as two.
    """
    address = f"{url}#page={page}"
    if name.strip():
        address += ":~:text=" + quote(name.strip(), safe="")
    return address


# ------------------------------------------------------------------- the page

@dataclass
class Marked:
    """One page of one scan, and the lines some citation points at."""

    page: int
    #: Line number -> the name that was looked for, for the flash and the
    #: outbound text directive.  A page may be cited for several people.
    lines: Dict[int, str] = field(default_factory=dict)
    #: Line number -> offsets to wrap in ``<mark>`` on that line.
    spans: Dict[int, List[Tuple[int, int]]] = field(default_factory=dict)


def _mark_line(line: str, spans: Sequence[Tuple[int, int]]) -> str:
    """One line as HTML, with the name wrapped and everything else escaped.

    Walked as offsets rather than replaced as text, because a replacement would
    also hit the same letters elsewhere on the line -- a surname that is also a
    place name, a given name that is also the father's -- and because the
    spacing between the offsets is the printed column layout and must survive
    to the character.
    """
    out, at = [], 0
    for start, end in spans:
        if start < at:                      # overlapping tokens; keep the first
            continue
        out.append(html.escape(line[at:start]))
        out.append(f"<mark>{html.escape(line[start:end])}</mark>")
        at = end
    out.append(html.escape(line[at:]))
    return "".join(out)


def _page_html(scan: Scan, marked: Marked, lines: Sequence[str],
               local_pdf: str) -> str:
    """One page: its heading, what can be done with it, and its text."""
    number = marked.page
    body = []
    for index, line in enumerate(lines, start=1):
        rendered = _mark_line(line, marked.spans.get(index, ()))
        body.append(f'<span class="l" id="{anchor(number, index)}">'
                    f'{rendered}</span>')
    # One name for the outbound link.  Where a page is cited for several
    # people, the first is used and the rest are reachable by their own line
    # anchors; a directive naming five people would match none of them.
    first = next(iter(marked.lines), 0)
    name = printed_name(lines, first, marked.spans.get(first, ()),
                        marked.lines.get(first, ""))
    acts = [f'<a class="open" href="'
            f'{html.escape(pdf_address(scan.url, number, name), quote=True)}"'
            f' target="_blank" rel="noopener noreferrer"'
            f' data-i18n="open_scan_here">'
            f'{html.escape(i18n.t("open_scan_here"))}</a>']
    if local_pdf:
        acts.append(f'<button class="facs" data-page="{number}" '
                    f'data-i18n="show_facsimile">'
                    f'{html.escape(i18n.t("show_facsimile"))}</button>')
    return (f'<section class="page" id="{anchor(number)}">'
            f'<h2><span data-i18n="scan_page">'
            f'{html.escape(i18n.t("scan_page"))}</span> {number}</h2>'
            f'<p class="acts">{" ".join(acts)}</p>'
            f'<pre class="txt">{chr(10).join(body)}</pre>'
            f'</section>')


# ------------------------------------------------------------------ the style

_LIGHT = """
  --bg:#ffffff; --panel:#fbfbfa; --rule:#d8d8d8; --ink:#1a1a1a; --quiet:#6a6a6a;
  --link:#0b4f9c; --mark:#fbe38a; --markink:#4a3600; --flash:#fff08a;
"""

_DARK = """
  --bg:#15181c; --panel:#1c2026; --rule:#3a3f45; --ink:#e6e8ea; --quiet:#9aa1a8;
  --link:#7fb6e8; --mark:#5c4a1a; --markink:#f6e3ab; --flash:#6b5320;
"""

_STYLE = """
:root {%(light)s}
:root[data-theme="dark"] {%(dark)s}
@media (prefers-color-scheme: dark) {
  :root[data-theme="auto"] {%(dark)s}
}
html { background: var(--bg); }
body { font: 15px/1.5 -apple-system, "Segoe UI", Roboto, "Helvetica Neue",
       Arial, sans-serif; color: var(--ink); background: var(--bg);
       margin: 0 auto; padding: 24px; max-width: 1100px; }
h1 { font-size: 20px; margin: 0 0 4px; }
h2 { font-size: 15px; margin: 0 0 6px; color: var(--quiet);
     font-weight: 600; }
p { max-width: 46em; }
p.quiet, .quiet { color: var(--quiet); font-size: 13px; }
a { color: var(--link); }
/* One of the four language blocks is shown, the one the reader chose; the
   script marks it.  Without this rule all four would print one under
   another whatever the language. */
.lang-block { display: none; }
.lang-block.on { display: block; }
.chooser { display: flex; gap: 8px; align-items: center; flex-wrap: wrap;
           margin: 0 0 12px; font-size: 13px; color: var(--quiet); }
.chooser select, .jump input { font-size: 13px; padding: 3px 6px;
           border-radius: 4px; border: 1px solid var(--rule);
           background: var(--bg); color: var(--ink); }
.jump { position: sticky; top: 0; background: var(--bg); padding: 10px 0;
        border-bottom: 1px solid var(--rule); z-index: 3; font-size: 13px; }
.jump input { width: 6em; }
section.page { border: 1px solid var(--rule); border-radius: 6px;
       background: var(--panel); padding: 12px 14px; margin: 18px 0; }
.acts { margin: 0 0 8px; font-size: 13px; }
button { font: inherit; font-size: 13px; padding: 3px 9px; cursor: pointer;
         border: 1px solid var(--rule); border-radius: 4px;
         background: var(--bg); color: var(--ink); }
/* The transcription. `pre` because the spacing is the printed geometry: these
   pages set two columns of names side by side and poppler renders that as
   padding, so a proportional font would shuffle a roster into one column. */
pre.txt { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
       font-size: 13px; line-height: 1.45; margin: 0; white-space: pre-wrap;
       overflow-wrap: anywhere; }
span.l { display: block; }
/* Scrolled-to lines sit under the sticky bar without this. */
span.l, section.page { scroll-margin-top: 56px; }
mark { background: var(--mark); color: var(--markink); border-radius: 2px; }
/* The two ways of showing the line, and the reader chooses.  The marker is in
   the file and needs no script; the flash is a CSS animation on :target, so it
   runs on a link followed into this page even with scripting off. */
:root[data-mark="flash"] mark { background: none; color: inherit; }
@keyframes jrl-flash {
  from { background: var(--flash); }
  to   { background: transparent; }
}
:root[data-mark="both"] span.l:target,
:root[data-mark="flash"] span.l:target { animation: jrl-flash 2.6s ease-out; }
/* A reader who has asked their system for less movement is not shown any. */
@media (prefers-reduced-motion: reduce) {
  span.l:target { animation: none; background: var(--flash); }
}
iframe.facs { width: 100%%; height: 78vh; border: 1px solid var(--rule);
       border-radius: 4px; margin: 8px 0 0; background: var(--bg); }
""" % {"light": _LIGHT, "dark": _DARK}

_SCRIPT = """
(function () {
  var root = document.documentElement;
  var remember = function (key, value) {
    try { localStorage.setItem(key, value); } catch (e) { /* no matter */ }
  };
  var recall = function (key) {
    try { return localStorage.getItem(key); } catch (e) { return null; }
  };

  var applyLang = function (code) {
    if (!I18N[code]) { return; }
    var bundle = I18N[code];
    root.setAttribute("lang", code);
    var nodes = document.querySelectorAll("[data-i18n]");
    for (var i = 0; i < nodes.length; i++) {
      var text = bundle.ui[nodes[i].getAttribute("data-i18n")];
      if (text !== undefined) { nodes[i].innerHTML = text; }
    }
    var blocks = document.querySelectorAll(".lang-block");
    for (var j = 0; j < blocks.length; j++) {
      blocks[j].className = "lang-block"
        + (blocks[j].getAttribute("data-lang") === code ? " on" : "");
    }
    remember("jrl-lang", code);
  };

  var applyTheme = function (choice) {
    root.setAttribute("data-theme", choice);
    remember("jrl-theme", choice);
  };

  var applyMark = function (choice) {
    root.setAttribute("data-mark", choice);
    remember("jrl-mark", choice);
  };

  // A CSS animation on :target does not restart when the same anchor is
  // followed twice, and following the same line twice is exactly what a reader
  // going back and forth between the worklist and the scan does.  Taking the
  // element out of :target for one frame and putting it back restarts it.
  var reflash = function () {
    var id = location.hash.slice(1);
    if (!id) { return; }
    var node = document.getElementById(id);
    if (!node) { return; }
    node.removeAttribute("id");
    void node.offsetWidth;
    node.setAttribute("id", id);
  };
  window.addEventListener("hashchange", reflash);

  // The facsimile, only when it is asked for.  These scans run to tens of
  // megabytes and a reader who wanted the transcription should not be made to
  // fetch one; a reader who wants the scan gets it in place, at this page.
  var facs = document.querySelectorAll("button.facs");
  for (var k = 0; k < facs.length; k++) {
    facs[k].addEventListener("click", function (event) {
      var button = event.currentTarget;
      var section = button.closest("section.page");
      var open = section.querySelector("iframe.facs");
      if (open) {
        open.parentNode.removeChild(open);
        button.setAttribute("data-i18n", "show_facsimile");
      } else {
        var frame = document.createElement("iframe");
        frame.className = "facs";
        frame.setAttribute("title", section.querySelector("h2").textContent);
        frame.src = PDF + "#page=" + button.getAttribute("data-page");
        section.appendChild(frame);
        button.setAttribute("data-i18n", "hide_facsimile");
      }
      var bundle = I18N[document.getElementById("lang").value] || I18N.en;
      button.innerHTML = bundle.ui[button.getAttribute("data-i18n")];
    });
  }

  var box = document.getElementById("jump");
  var go = function () {
    var wanted = String(parseInt(box.value, 10));
    var section = document.getElementById("p" + wanted);
    if (section) {
      location.hash = "p" + wanted;
      box.setAttribute("aria-invalid", "false");
    } else {
      box.setAttribute("aria-invalid", "true");
    }
  };
  document.getElementById("go").addEventListener("click", go);
  box.addEventListener("keydown", function (e) {
    if (e.key === "Enter") { e.preventDefault(); go(); }
  });

  var langBox = document.getElementById("lang");
  var themeBox = document.getElementById("theme");
  var markBox = document.getElementById("mark");
  langBox.addEventListener("change", function () { applyLang(langBox.value); });
  themeBox.addEventListener("change", function () { applyTheme(themeBox.value); });
  markBox.addEventListener("change", function () { applyMark(markBox.value); });

  var wanted = window.JRL_LANG ? window.JRL_LANG.get() : recall("jrl-lang");
  langBox.value = (wanted && I18N[wanted]) ? wanted : "%(default)s";
  var theme = window.JRL_THEME ? window.JRL_THEME.get() : recall("jrl-theme");
  themeBox.value = (theme === "light" || theme === "dark") ? theme : "auto";
  var mark = recall("jrl-mark");
  markBox.value = (mark === "mark" || mark === "flash") ? mark : "both";
  applyTheme(themeBox.value);
  applyMark(markBox.value);
  applyLang(langBox.value);
})();
""" % {"default": i18n.DEFAULT}


#: The three ways of showing the cited line, in the order they are offered.
MARKS: Tuple[Tuple[str, str], ...] = (
    ("both", "mark_both"), ("mark", "mark_marker"), ("flash", "mark_flash"))


def _mark_control() -> str:
    """The highlight switch, beside the language and theme switches."""
    options = "".join(
        '<option value="%s" data-i18n="%s">%s</option>'
        % (value, key, html.escape(i18n.t(key))) for value, key in MARKS)
    return ('<label for="mark" data-i18n="mark_label">%s</label> '
            '<select id="mark">%s</select>'
            % (html.escape(i18n.t("mark_label")), options))


def _notes_html() -> str:
    """What the reader is looking at, four times over, one block per language.

    Four fixed blocks with one shown, as in the other two HTML exports: a
    paragraph is not a phrase with a hole in it, and keeping all four in the
    source means a reader who searches the file in their own language finds
    them.  None of the headings carries ``data-i18n``, because the script
    rewrites every element that does and would put one language's heading on
    all four blocks.
    """
    blocks = []
    for code in i18n.CODES:
        blocks.append(
            f'<div class="lang-block" data-lang="{code}">'
            f'<p class="quiet">{html.escape(i18n.t("viewer_intro", code))}</p>'
            f'<p class="quiet">{html.escape(i18n.t("viewer_ocr", code))}</p>'
            f'</div>')
    return "\n".join(blocks)


def _frame_css() -> str:
    """The family frame's colors and rules, and the body made to fit under a
    full-width title bar."""
    from export import htmlkit
    return (htmlkit.FRAME_TOKENS + htmlkit.FRAME_STYLE + """
body { max-width: none; padding: 0 0 24px; }
body > :not(header):not(script):not(style) { max-width: 1100px;
       margin-left: auto; margin-right: auto; padding-left: 24px;
       padding-right: 24px; }
body > header.jrl-bar + * { margin-top: 14px; }
.jump { padding-left: 24px; padding-right: 24px; }
header.jrl-bar label { color: var(--barink); }
""")


def _frame_head() -> str:
    from export import htmlkit
    return htmlkit.head_script()


def render(scan: Scan, pages: Sequence[Marked], reader: Reader,
           local_pdf: str = "") -> str:
    """One scan's viewer as a string."""
    sections = []
    for marked in sorted(pages, key=lambda m: m.page):
        lines = reader.lines(scan.key, marked.page)
        if lines:
            sections.append(_page_html(scan, marked, lines, local_pdf))
    title = html.escape(scan.title)
    return f"""<!doctype html>
<html lang="{i18n.DEFAULT}" data-theme="auto" data-mark="both">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{title}</title>
<style>{_STYLE}{_frame_css()}</style>
{_frame_head()}
<header class="jrl-bar"><div class="jrl-title"><h1>{title}</h1></div>
<div class="jrl-tools">{i18n.controls(html.escape)}{_mark_control()}</div></header>
<p class="quiet"><a href="{html.escape(scan.url, quote=True)}" target="_blank"
 rel="noopener noreferrer" data-i18n="whole_scan">{html.escape(i18n.t("whole_scan"))}</a></p>
{_notes_html()}
<div class="jump">
<label for="jump" data-i18n="jump_to_page">{html.escape(i18n.t("jump_to_page"))}</label>
<input id="jump" type="number" min="1" inputmode="numeric">
<button id="go" data-i18n="go">{html.escape(i18n.t("go"))}</button>
</div>
<main>
{chr(10).join(sections)}
</main>
<script>var I18N = {i18n.payload()};
var PDF = {_json_string(local_pdf)};</script>
<script>{_SCRIPT}</script>
</html>
"""


def _json_string(value: str) -> str:
    """A Python string as a JavaScript one, safely inside a ``<script>``.

    ``</script>`` inside a string literal would end the element wherever it
    appeared, so the slash is escaped.  A path is not attacker-controlled here,
    but it is the reader's own directory name and a viewer that broke on a
    folder called ``</script>`` would be a puzzle nobody should have to solve.
    """
    import json
    return json.dumps(value).replace("</", "<\\/")


# --------------------------------------------------------------- the exporter

class Viewers:
    """The viewers an export needs, collected while it renders and then written.

    An exporter calls :meth:`note` as it lays out each case; the address comes
    back at once, because the line is found by looking at the page and the page
    is already in hand.  :meth:`write` then emits only the pages that were
    actually asked for.  Collecting in one pass and writing in a second is what
    keeps a viewer down to the ninety pages a build cites instead of the two
    thousand its volumes contain.
    """

    def __init__(self, directory: str, reader: Optional[Reader] = None):
        self.directory = directory
        self.reader = reader if reader is not None else Reader()
        self._wanted: Dict[str, Dict[int, Marked]] = {}
        #: The printed form of the name the last :meth:`note` looked up.
        self.last_printed = ""

    def note(self, scan_key: str, page: object, name: str = "") -> str:
        """Record that an export cites this page, and give back its address.

        Returns an empty string when there is nothing to link to -- an unknown
        scan, a build without the text, a page the scan does not reach.  The
        caller prints the publisher's address alone in that case, which is what
        it would have printed before this module existed.
        """
        number = str(page or "").strip()
        if not number.isdigit():
            return ""
        number = int(number)
        lines = self.reader.lines(scan_key, number)
        if not lines:
            return ""
        marked = self._wanted.setdefault(scan_key, {}).setdefault(
            number, Marked(number))
        line, spans = locate(lines, name)
        if line:
            marked.lines.setdefault(line, name)
            marked.spans.setdefault(line, spans)
        # The name as this page prints it, for the direct link's text
        # directive (:func:`_with_text`).
        self.last_printed = printed_name(lines, line, spans, name)
        return f"{DIRNAME}/{scan_key}.html#{anchor(number, line)}"

    def write(self, verbose: bool = False) -> List[str]:
        """Write one file per scan that was cited.  Returns the paths."""
        written = []
        for key, pages in sorted(self._wanted.items()):
            scan = self.reader.scan(key)
            if scan is None:
                continue
            os.makedirs(self.directory, exist_ok=True)
            path = os.path.join(self.directory, f"{key}.html")
            local = ""
            if scan.has_pdf:
                # Relative, so that the folder can be moved or sent on whole.
                local = os.path.relpath(scan.pdf_path, self.directory)
                local = local.replace(os.sep, "/")
            text = render(scan, list(pages.values()), self.reader, local)
            with open(path, "w", encoding="utf8") as handle:
                handle.write(text)
            written.append(path)
            if verbose:
                marks = sum(len(m.lines) for m in pages.values())
                print(f"wrote {path}: {len(pages)} pages, {marks} lines marked,"
                      f" {len(text) / 1e6:.2f} MB")
        return written


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Write viewers for every page the build's cases cite."""
    from export import casebook

    ap = argparse.ArgumentParser(
        description=(__doc__ or "").strip().splitlines()[0],
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    casebook.add_arguments(ap)
    ap.add_argument("-o", "--out", required=True, metavar="DIR",
                    help="Directory to write the viewers into. Required, and "
                         "deliberately has no default: these files hold the "
                         "names of people who were killed.")
    args = ap.parse_args(argv)

    cases = casebook.from_arguments(args)
    if not cases:
        print("no cases matched; nothing written")
        return 1
    viewers = Viewers(args.out)
    print(f"{len(cases):,} cases; {attach(cases, viewers):,} citations "
          f"land on a page this build can show")
    paths = viewers.write(verbose=True)
    if not paths:
        print("no viewers written: this build holds no readable scan text")
        return 1
    return 0


def attach(cases: Sequence[object], viewers: Viewers) -> int:
    """Give every citation that has a viewable page its address in the viewer.

    Written onto the cases rather than worked out again in each exporter.  The
    two HTML exports and the command above would otherwise each decide for
    themselves which citations get a local page, and a reader comparing the
    workbook with the review tool would find one offering a page the other did
    not.  It also means the pages are collected exactly once, so that
    :meth:`Viewers.write` emits the union of what all of them cite.

    Returns how many citations came back with an address, which is what the
    verbose output reports.  It is well short of the number of citations, and
    that is the ordinary case rather than a fault: of the ten sources, only the
    register and the Miletić volumes are documents :mod:`export.pagetext` holds
    the pages of, so every citation of the other eight arrives here with
    nothing to show.  A build that downloaded no scans gets nothing here at all
    and loses nothing it had.
    """
    found = 0
    for case in cases:
        case.list_here = _address(viewers, case.list_link, case.list_name)
        case.list_link = _with_text(viewers, case.list_link, case.list_name)
        case.register_here = _address(
            viewers, case.register_link, case.register_name)
        case.register_link = _with_text(viewers, case.register_link,
                                        case.register_name)
        found += bool(case.list_here) + bool(case.register_here)
        for item in case.evidence:
            item.here = _address(viewers, item.link, item.name)
            item.link = _with_text(viewers, item.link, item.name)
            found += bool(item.here)
    return found


def attach_pairs(rows: Sequence[object], viewers: Viewers) -> int:
    """The same for :class:`export.pairbook.Row`, both sides of every pair.

    A second function rather than a shape test inside :func:`attach`, because
    the two really are different objects -- a case has two named sides and a
    list of independent records, a pair row has two symmetric ones -- and a
    function that guessed which it had been given would be a function that
    silently did half the job on a third shape somebody adds later.

    Returns the same count, and carries the same caveat: most citations have
    nothing to show, because most sources are not documents this build holds
    the pages of.
    """
    found = 0
    for row in rows:
        for side in (row.left, row.right):
            side.here = _address(viewers, side.link, side.name)
            side.link = _with_text(viewers, side.link, side.name)
            found += bool(side.here)
    return found


def attach_records(records: Sequence[object], viewers: Viewers) -> int:
    """The same for a flat run of :class:`export.pairbook.Side` records.

    The person browser shows records one at a time -- every record naming one
    person, from every source that names them -- so it has neither cases nor
    pairs to hand, only sides.  A third function for the same reason
    :func:`attach_pairs` is a second one: the shapes differ, and one function
    that sniffed at what it had been given would be one function that quietly
    did nothing at all to the next shape somebody passes it.

    Returns how many came back with an address, with the same caveat as the
    other two: most sources are not documents this build holds the pages of.
    """
    found = 0
    for record in records:
        record.here = _address(viewers, record.link, record.name)
        record.link = _with_text(viewers, record.link, record.name)
        found += bool(record.here)
    return found


def _address(viewers: Viewers, link, name: str) -> str:
    """One citation's page in the viewer, or empty.

    Three quite different states arrive here as nothing to show, and all three
    get the same answer because the reader's position is the same in each: a
    source for which nobody publishes an address, a link that opens only the
    source as a whole, and a link that does open at a page but at a page of a
    scan this build cannot render -- a lexicon article, a znaci.org roster.
    Only a link naming a scan :mod:`export.pagetext` holds yields a viewer
    page, which is what :attr:`export.sourcelink.Link.scan` records.
    """
    viewers.last_printed = ""
    if link is None or not link.scan:
        return ""
    return viewers.note(link.scan, link.page, name)


def _with_text(viewers: Viewers, link, name: str):
    """The same link with the name, as the page prints it, as a text
    directive -- so that the publisher's PDF opens at the page with the
    entry highlighted, where the viewer supports it (Chrome's does; others
    open at the page and ignore it).
    Unchanged where the link is not a page of a scan this build holds.

    Called straight after :func:`_address` for the same citation, whose
    lookup of the page left the printed name in ``viewers.last_printed``.
    """
    if link is None or not link.scan or "#page=" not in link.url \
            or not viewers.last_printed:
        return link
    base = link.url.split("#", 1)[0]
    return dataclasses.replace(
        link, url=pdf_address(base, int(link.page), viewers.last_printed))


if __name__ == "__main__":
    raise SystemExit(main())
