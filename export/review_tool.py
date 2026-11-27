# -*- coding: utf-8 -*-
"""A self-contained HTML page for working through the cases one at a time.

    python3 -m export.review_tool -o review.html -v
    python3 -m export.review_tool -o secure.html --secure-only

The workbook is for a historian who works in a spreadsheet.  This is for one
who does not, and it is better than a spreadsheet at the part of the job that
matters: it puts one case on the screen at a time, with both readings side by
side, both citations and, under each, an address that opens the document cited
-- the scan at the page the entry is printed on, where the source publishes one
-- and the independent evidence underneath, each item with its own address.
Then it asks a question and records the answer.

Where the build downloaded the scan, each of those addresses is followed by a
second one that opens the cited page in a viewer written beside this file
(:mod:`export.pdfview`), at the line the record was read from.  That matters
more here than anywhere else in this package: the question this page asks is
answered by looking at the sources, and a reader who has to open two
thirty-megabyte PDFs to answer it will answer it without opening them.

Why one file
------------
Everything is inlined: the styles, the script, and the cases as a JSON literal.
There is no server, no build step, no network request, and no dependency that
can be withdrawn.  The page opens from a local disk, works offline, and will
still work in some years' time when whatever framework was fashionable this
year has stopped installing.  For a tool whose whole purpose is to be handed to
a historian who did not ask to become a system administrator, that is the only
defensible design.

The ``scans`` folder is the one thing not inside the file, and it is not an
exception to this.  Nothing in the page needs it: every case is complete
without it, the links to the publishers are unaffected, and a copy of the file
sent on by itself loses only the shortcut.  It is separate because the
alternative is inlining several megabytes of other people's pages into a file
that is already large, and because a folder can be left behind on purpose --
which, for files naming people who were killed, is a property worth having.

Answers belong to pairs, not to case numbers
-------------------------------------------
A case number is a position in one build's list of cases, and it does not
survive a rebuild: between the 2,303-case and the 2,461-case builds of the
principal page one number still pointed at the same pair, while 2,291 of the
pairs were still there.  So a recorded answer is kept, exported and imported
under the pair's two record ids (``list_id``, ``register_id``).  An import
applies a row only to the pair its ids name and reports how many rows matched
and how many did not; it never falls back to the number.  Answers stored by
the earlier version of this page, under ``jrl-review-<number of cases>`` and
by case number, are brought across once by number -- the only thing that
record holds -- the reader is told how many, and each carries
``attached_by_case_number`` in the exported file until the reader changes it.

It also matters for the data.  A page that fetched its rows from somewhere
would put the names of people who were killed on a wire.  This one does not
have anywhere to send them: the verdicts a reader records stay in that
browser's local storage until the reader exports them, and the export writes a
file to the reader's own disk.

What the page will not do
-------------------------
It will not tell the reader which source is right, it will not pre-fill a
verdict, it will not rank cases by how likely a difference is to be "real", and
it will not color one reading green and the other red.  The two readings are
laid out symmetrically and tinted with two neutral hues of equal weight, which
is a deliberate departure from the more familiar match-review layout in which
one side is the record and the other is the candidate.  Here neither is the
candidate.

The verdict vocabulary is :data:`export.casebook.VERDICTS`, the same list the
spreadsheet offers, imported rather than repeated so that two readers using the
two tools cannot record incomparable answers.

Every case has an address
-------------------------
The case on screen is written into the location bar as ``#case-<number>``, and
opening the file at one of those addresses opens it on that case.  A tool that
shows one case at a time out of thousands and gives none of them an address is
a tool in which a reader who finds something cannot say where it is; the
overview page written beside this file links every one of its rows here by
that address, and a reader can mail one to a colleague.

The address is written with ``history.replaceState`` so that paging through
two hundred cases does not leave two hundred entries in the back button --
falling back to the hash where the browser refuses that on a ``file://`` URL,
which Chrome does.  If the addressed case exists but the filters in force hide
it, the filters are cleared rather than the link quietly landing on the first
case, which would be indistinguishable from a broken link.

It can be read in four languages, and in the dark
-------------------------------------------------
The chrome is offered in English, Croatian, German, and Italian
(:mod:`export.i18n`), and the theme follows the reader's system unless the
reader says otherwise.  Both choices are remembered in the browser and nothing
else about the reader is.

Two things do not change with the language.  The first is anything read from a
source -- a name, a place, a date, a citation, the label on a link that opens a
particular page of a particular scan.  The second is the recorded verdict: the
drop-down shows the reader's language and stores the English string, so that
answers from a reader working in Croatian and a reader working in German can be
put in the same column.  The exported file's column names are English for the
same reason.

Provenance
----------
The page carries the terms from :data:`export.casebook.TERMS` in a banner that
must be dismissed before the cases appear, and repeats them in the help panel.
A file like this gets forwarded; the terms travel with it or they do not travel.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import sys
from typing import Optional, Sequence

from analysis import adjudicate, corpus as corpus_module, link_all
from analysis.paths import Paths
from linkkit import keys

from export import casebook, htmlkit, i18n, manifest, pdfview
from export.casebook import VERDICTS

#: The linkage this tool was written for and still opens on by default: the
#: two principal lists.  The other sixteen are written by ``--linkage`` and
#: differ in exactly two ways -- their column headings name their own two
#: sources, and they carry no independent-evidence block, for the reason
#: :func:`export.casebook.build_linkage` gives.
PRINCIPAL = "jms__mg64"

#: Kept in one place so the two panels of a case cannot drift apart in weight.
#: Two tints of similar lightness, neither of them the green/red pair that
#: would tell a reader which side to believe.  That holds in both themes: the
#: dark pair below is the same two hues at the same distance from the card.
_LIGHT = """
  --bg:#f4f5f7; --card:#ffffff; --line:#d8dbe0; --ink:#22262b; --ink2:#5a6069;
  --ink3:#5f6670; --list:#f4f0e4; --register:#e7eef6; --accent:#2f4858;
  --accent2:#2f6690; --mark:#f6e7c8; --marktext:#6b4d10; --markline:#e0c98f;
"""

_DARK = """
  --bg:#161a1f; --card:#1e242c; --line:#333b45; --ink:#e6e8ea; --ink2:#a9b0b8;
  --ink3:#9aa1a8; --list:#2b2820; --register:#1d2733; --accent:#9dc3d8;
  --accent2:#6fa8c7; --mark:#3d3524; --marktext:#e8d7a8; --markline:#5c5031;
"""

#: The family frame: the header takes the slate bar every other
#: page opens with, in both themes, so its text is the bar's ink.
FRAME_OVERRIDES = """
.header, .foot { background:var(--barbg); color:var(--barink);
          --onaccent:var(--barink); --accentline:rgba(255,255,255,.35);
          --accentwash:rgba(255,255,255,.15); }
.header .sub a { color:var(--barink); }
/* The footer's plain buttons are bar-ink chips with the bar's own color as
   text: the frame's --accent is a mid blue in the dark theme and read at
   3.96:1 on them. */
.foot button:not(.jrl-csv) { color:var(--barbg); }
.picks select { background:transparent; color:var(--barink); }
.picks select option { color:#1f2328; background:#fff; }
"""

#: The dark set is interpolated twice -- for the reader who asked for dark, and
#: for the reader who asked for nothing on a system that is dark -- because
#: plain CSS cannot say "these two selectors share a declaration block", and a
#: hand-written second copy is a second thing to keep in step.
STYLE = """
:root {%(light)s}
:root[data-theme="dark"] {%(dark)s}
@media (prefers-color-scheme: dark) {
  :root[data-theme="auto"] {%(dark)s}
}
/* The header sits on --accent, which is dark in the light theme and light in
   the dark one, so its text cannot be a fixed white. */
:root { --onaccent:#ffffff; --accentline:rgba(255,255,255,.35);
        --accentwash:rgba(255,255,255,.15); }
:root[data-theme="dark"] { --onaccent:#12161b; --accentline:rgba(0,0,0,.35);
        --accentwash:rgba(0,0,0,.15); }
@media (prefers-color-scheme: dark) {
  :root[data-theme="auto"] { --onaccent:#12161b; --accentline:rgba(0,0,0,.35);
        --accentwash:rgba(0,0,0,.15); }
}
* { box-sizing:border-box; margin:0; padding:0; }
body { font-family:'Segoe UI',system-ui,-apple-system,sans-serif; background:var(--bg);
       color:var(--ink); font-size:14px; line-height:1.45; }

/* Header and toolbar are one sticky block.  Two separately sticky bars need
   the second to know the first one's height, and it does not: the header grows
   by a line whenever the subtitle wraps, and the toolbar then sits under it. */
.top { position:sticky; top:0; z-index:50; }
.header { background:var(--accent); color:var(--onaccent); padding:12px 22px;
          display:flex; justify-content:space-between;
          align-items:center; gap:12px; flex-wrap:wrap; }
.header h1 { font-size:17px; font-weight:600; }
.header .sub { font-size:12px; opacity:.85; }
.header button { font-size:12px; padding:4px 10px; border-radius:4px; cursor:pointer;
                 border:1px solid var(--accentline); background:transparent;
                 color:var(--onaccent); }
.header button:hover { background:var(--accentwash); }
/* The two switches sit in the header, where a reader looking for them looks,
   and are set quietly: they are about how the page is read, not about a case. */
.picks { display:flex; gap:6px; align-items:center; flex-wrap:wrap;
         font-size:12px; }
.picks select { font-size:12px; padding:3px 6px; border-radius:4px;
                border:1px solid var(--accentline); background:var(--card);
                color:var(--ink); }

.bar { background:var(--card); border-bottom:1px solid var(--line); padding:9px 22px;
       display:flex; gap:12px; align-items:end; flex-wrap:wrap; }
.bar label { display:block; font-size:10px; text-transform:uppercase;
             letter-spacing:.6px; color:var(--ink3); font-weight:600; }
/* A checkbox and its wording are a sentence, not a field label; the
   small-caps treatment above is for the words that name a control. */
.bar label.opt { text-transform:none; letter-spacing:0; font-size:12px;
                 font-weight:400; color:var(--ink2); display:flex; gap:5px;
                 align-items:center; }
.bar select, .bar input { font-size:13px; padding:5px 8px; border:1px solid var(--line);
                          border-radius:4px; background:var(--card); color:var(--ink); }
.bar .spacer { flex:1; }
.counts { font-size:12px; color:var(--ink2); }
.counts b { color:var(--ink); }

.wrap { max-width:1000px; margin:0 auto; padding:18px 22px 96px; }

.case { background:var(--card); border:1px solid var(--line); border-radius:9px;
        overflow:hidden; }
.case-head { display:flex; gap:10px; align-items:center; flex-wrap:wrap;
             padding:10px 16px; border-bottom:1px solid var(--line); }
.case-no { font-weight:700; color:var(--accent2); }
.tag { font-size:11px; padding:2px 8px; border-radius:10px; background:var(--bg);
       color:var(--ink2); border:1px solid var(--line); }
.tag.warn { background:var(--mark); color:var(--marktext);
            border-color:var(--markline); }

.sides { display:grid; grid-template-columns:1fr 1fr; }
@media (max-width:760px) { .sides { grid-template-columns:1fr; } }
.side { padding:12px 16px; }
.side.list { background:var(--list); }
.side.register { background:var(--register); }
.side h2 { font-size:12px; text-transform:uppercase; letter-spacing:.6px;
           color:var(--ink3); margin-bottom:8px; }
.side .who { font-size:17px; font-weight:600; margin-bottom:2px; }
.side .meta { font-size:12px; color:var(--ink2); margin-bottom:9px; }
.side .says { font-size:14px; margin-bottom:9px; }
.side .cite { font-size:11.5px; color:var(--ink2); word-break:break-word; }
.cite a { color:var(--accent2); }
/* An address that opens the source rather than the record is set quieter, so
   that the two kinds of link are visibly not the same offer. */
.cite a.inexact { color:var(--ink3); font-style:italic; }
/* The local transcription, set apart from the publisher's address so that the
   two are not read as one link wearing two labels. */
.cite a.here { white-space:nowrap; }
.cite a.here::before { content:"\\00b7\\00a0"; color:var(--ink3); }

.block { padding:11px 16px; border-top:1px solid var(--line); font-size:13px; }
.block h3 { font-size:11px; text-transform:uppercase; letter-spacing:.6px;
            color:var(--ink3); margin-bottom:5px; }
.block ul { margin:0 0 0 18px; }
.block li { margin-bottom:3px; }
.block .cite { color:var(--ink2); font-size:11.5px; }
.none { color:var(--ink3); font-style:italic; }

.answer { padding:12px 16px; border-top:1px solid var(--line); background:var(--bg); }
.answer select { width:100%%; font-size:14px; padding:7px 8px; border-radius:5px;
                 border:1px solid var(--line); background:var(--card); color:var(--ink); }
.answer textarea { width:100%%; margin-top:8px; font-size:13px; padding:7px 8px;
                   border-radius:5px; border:1px solid var(--line);
                   background:var(--card); color:var(--ink); resize:vertical;
                   font-family:inherit; }
.answer .hint { font-size:11px; color:var(--ink3); margin-top:6px; }

.nav { display:flex; justify-content:center; gap:12px; margin:18px 0; align-items:center; }
.nav button { padding:9px 20px; font-size:14px; border:1px solid var(--line);
              border-radius:7px; background:var(--card); color:var(--ink); cursor:pointer; }
.nav button:hover:enabled { background:var(--bg); }
.nav button:disabled { opacity:.4; cursor:default; }
.nav .where { font-size:13px; color:var(--ink2); }

.foot { position:fixed; bottom:0; left:0; right:0; background:var(--accent);
        color:var(--onaccent);
        padding:8px 22px; display:flex; justify-content:space-between; gap:12px;
        align-items:center; flex-wrap:wrap; font-size:12px; z-index:50; }
.foot button { background:var(--onaccent); color:var(--accent); border:none; padding:5px 12px;
               border-radius:4px; cursor:pointer; font-weight:600; font-size:12px; }
.progress { width:150px; height:7px; background:var(--accentwash); border-radius:4px;
            overflow:hidden; }
.progress > div { height:100%%; background:#7fb069; width:0; transition:width .25s; }
kbd { background:var(--accentwash); border-radius:3px; padding:1px 5px;
      font-family:monospace; font-size:11px; }

.veil { position:fixed; inset:0; background:rgba(12,15,18,.72); z-index:200;
        display:flex; align-items:center; justify-content:center; padding:20px; }
.veil.hidden { display:none; }
.sheet { background:var(--card); color:var(--ink); border-radius:11px; padding:24px;
         max-width:780px; width:100%%; max-height:86vh; overflow-y:auto; }
.sheet h2 { font-size:19px; margin-bottom:12px; color:var(--accent2); }
.sheet h3 { font-size:13px; margin:14px 0 5px; }
.sheet p { font-size:13px; margin-bottom:7px; }
.sheet p.quiet { color:var(--ink3); }
.sheet .go { margin-top:18px; padding:9px 20px; font-size:14px; border:none;
             border-radius:6px; background:var(--accent2); color:var(--card);
             cursor:pointer; }
.sheet .close { float:right; background:none; border:none; font-size:23px;
                cursor:pointer; color:var(--ink3); }

/* One of the four language blocks of the notice is shown; the script picks it.
   Hidden with a class rather than left out of the file, so that the whole of
   the terms is in the page source and findable by a reader who searches it in
   their own language. */
.lang-block { display:none; }
.lang-block.on { display:block; }

/* ---------------------------------------------------------------- the table

   The second view.  It answers "what is in here?", which the one-case view
   cannot: a reader who has to press Next four hundred times to find out what
   kinds of case a linkage holds will not find out.

   It is a plain <table>, sortable by clicking a heading, and it scrolls
   inside its own box so the filter bar above it stays put.  No virtualization:
   the largest page this module writes holds ten thousand rows, and a measured
   render of that is the thing to look at before adding machinery that would
   make the page depend on the script for its *content* rather than only for
   its behavior.  A row is a link to a case, so it is focusable and answers
   to the keyboard, not only to a mouse. */
.tablewrap { max-width:1400px; margin:0 auto; padding:14px 22px 96px; }
.tscroll { overflow:auto; max-height:calc(100vh - 230px); border:1px solid var(--line);
           border-radius:8px; background:var(--card); }
table.cases { border-collapse:separate; border-spacing:0; width:100%%;
              font-size:13px; }
table.cases th, table.cases td { padding:7px 10px; text-align:left;
              vertical-align:top; border-bottom:1px solid var(--line); }
table.cases thead th { position:sticky; top:0; z-index:2; background:var(--card);
              border-bottom:2px solid var(--line); cursor:pointer;
              white-space:nowrap; font-weight:600; color:var(--ink2); }
table.cases thead th:hover { color:var(--ink); }
table.cases thead th::after { content:''; display:inline-block; width:8px;
              margin-left:6px; }
table.cases thead th[aria-sort="ascending"]::after { content:'\2191'; }
table.cases thead th[aria-sort="descending"]::after { content:'\2193'; }
table.cases tbody tr { cursor:pointer; }
table.cases tbody tr:hover { background:var(--bg); }
table.cases tbody tr:focus { outline:2px solid var(--accent2); outline-offset:-2px; }
table.cases tbody tr.answered { background:var(--mark); }
table.cases td.num { color:var(--ink3); white-space:nowrap; }
table.cases td.listside { background:var(--list); }
table.cases td.regside { background:var(--register); }
table.cases .small { color:var(--ink2); font-size:12px; }
.hidden { display:none; }
/* What an import did, or that answers were brought across from the old
   storage key: said on the page as well as in the alert, so that it can be
   read again after the alert is gone. */
.notice { max-width:1400px; margin:12px auto 0; padding:8px 14px; font-size:13px;
          background:var(--mark); color:var(--marktext);
          border:1px solid var(--markline); border-radius:6px; }
.notice.hidden { display:none; }
.backrow { margin:0 0 12px; }
.backrow button { padding:6px 14px; font-size:13px; border:1px solid var(--line);
                  border-radius:6px; background:var(--card); color:var(--ink);
                  cursor:pointer; }
.backrow button:hover { background:var(--bg); }
""" % {"light": _LIGHT, "dark": _DARK}


def _escape(value: object) -> str:
    return html.escape(str(value or ""), quote=True)


def _notice_html() -> str:
    """The terms and the how-to, four times over, one block per language.

    Prose rather than templated, and rendered here rather than assembled in
    the browser: a paragraph is not a phrase with a hole in it, and four fixed
    blocks of which one is shown cost a few kilobytes in a file of megabytes
    while leaving the whole notice readable in the page source.

    None of these headings carries ``data-i18n``.  The script rewrites every
    element that does, which would put the current language's heading on all
    four blocks and defeat the point of shipping four.
    """
    blocks = []
    for code in i18n.CODES:
        blocks.append(
            f'<div class="lang-block" data-lang="{code}">'
            f'<h2>{i18n.t("terms_heading_review", code)}</h2>'
            + i18n.terms_html(code, _escape)
            + f'<h3>{i18n.t("working_heading", code)}</h3>'
            f'<p>{i18n.t("working_text", code)}</p>'
            f'<p class="quiet">{i18n.t("translation_note", code)}</p>'
            "</div>")
    return "\n".join(blocks)


def _sources_html() -> str:
    """The source abbreviations and the works they stand for.

    Only the heading and the note under it follow the language.  The titles
    are the titles the works were published under; a translated title cannot
    be looked up in a library catalog, which is the one thing a reader
    needs them for.
    """
    rows = "".join(
        f"<p><b>{_escape(name)}</b> &mdash; {_escape(i18n.source_title(name))}</p>"
        for name in corpus_module.ALL_SOURCES)
    return (f'<h3 data-i18n="sources_heading_cited">'
            f'{i18n.t("sources_heading_cited")}</h3>{rows}'
            f'<p class="quiet" data-i18n="titles_untranslated">'
            f'{i18n.t("titles_untranslated")}</p>')


#: The page's behavior.  Written out rather than assembled from fragments,
#: because a reader auditing what this tool does with the names in it should be
#: able to read the whole of it in one place.
SCRIPT = r"""
'use strict';

// CASES, VERDICTS and I18N are written into the page above this script.
var order = CASES.map(function (c, i) { return i; });
var at = 0;

// The bundle the chrome is currently drawn from.  VERDICTS stays the English
// list whatever this is set to: it is what gets recorded, and two readers
// working in two languages must produce answers that go in the same column.
var T = I18N['__DEFAULT__'];
//: The code of the bundle above, so that the table sorts with the reader's
//: own collation -- "Č" after "C" for a Croatian reader and not after "Z".
var LANG = '__DEFAULT__';

//: Which two sources this page shows, and whether they are the principal two.
//: The principal page heads its columns with the case workbook's names, which
//: say "the 1964 register" outright; a page showing znaci against mg64 cannot
//: use those words, so it takes the pair workbook's generic headings with the
//: source tag appended -- the convention columns_for() already follows.
var PRINCIPAL = __PRINCIPAL__, LEFT = '__LEFT__', RIGHT = '__RIGHT__';

// Verdicts live in this browser and nowhere else, and each is kept under the
// PAIR it is about -- the two record ids -- and never under the case number.
// A case number is a position in one build's list of cases: between two
// builds of the principal page (2,303 cases, then 2,461) one number in 2,303
// still pointed at the same pair, while 2,291 of the pairs were still there.
// The previous key, 'jrl-review-' + the number of cases with the case number
// inside it, therefore put a reader's answers on the wrong pairs whenever a
// rebuilt page happened to have as many cases as the old one, and an imported
// file on the wrong pairs always.  Keyed by the pair, an answer follows its
// pair from build to build and is simply not shown by a page that no longer
// holds that pair -- it stays in storage, so a later build that holds the
// pair again shows it again.  The key names the page's two sources, because
// every page opened from a local disk shares one storage in some browsers.
var KEY = 'jrl-review-pairs-' + LEFT + '__' + RIGHT;
var OLD_KEY = 'jrl-review-' + CASES.length;
var saved = {};
try { saved = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; } catch (e) { saved = {}; }

// The pair a case is about, as the storage and the exported file name it.
function pairKey(listId, registerId) { return String(listId) + '\t' + String(registerId); }
function keyOf(c) { return pairKey(c.list.record_id, c.register.record_id); }
var BY_PAIR = {};
CASES.forEach(function (c) { BY_PAIR[keyOf(c)] = c; });

// Answers a reader entered under the previous key are brought across once,
// by case number, because that is all the old record holds.  It is right only
// if this page was not rebuilt since they were entered -- which the old key's
// case count makes likely but cannot make certain -- so the reader is told,
// each such answer carries a mark until the reader touches it again, and the
// mark travels in the exported file.  The old entry is left where it was: it
// is the reader's work, and this page does not delete it.
var MIGRATED = 0;
(function migrate() {
  var mark = 'jrl-review-migrated-' + OLD_KEY + '-' + LEFT + '__' + RIGHT;
  var old = null;
  try {
    if (localStorage.getItem(mark)) { return; }
    old = JSON.parse(localStorage.getItem(OLD_KEY) || 'null');
  } catch (e) { return; }
  if (!old || typeof old !== 'object') { return; }
  var byNumber = {};
  CASES.forEach(function (c) { byNumber[String(c.number)] = c; });
  for (var n in old) {
    var a = old[n], c = byNumber[n];
    if (!c || !a || (!a.verdict && !a.notes)) { continue; }
    var k = keyOf(c);
    if (saved[k] && (saved[k].verdict || saved[k].notes)) { continue; }
    saved[k] = { verdict: a.verdict || '', notes: a.notes || '', by_number: true };
    MIGRATED++;
  }
  try { localStorage.setItem(mark, '1'); } catch (e) { /* no matter */ }
})();

function persist() {
  try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch (e) {
    // A browser with storage disabled must still be usable; the reader is told
    // once, and the export button remains the way to keep the work.
    var note = document.getElementById('storeWarn');
    if (note) { note.textContent = T.ui.store_warn; }
  }
}

// Which language and which theme the reader chose, and nothing else besides
// the verdicts above.  Wrapped because a browser with storage disabled must
// still show the page.
function remember(key, value) {
  try { localStorage.setItem(key, value); } catch (e) { /* no matter */ }
}
function recall(key) {
  try { return localStorage.getItem(key); } catch (e) { return null; }
}

function answerOf(c) { return saved[keyOf(c)] || { verdict: '', notes: '' }; }

// A sentence for the reader that stays on screen: what an import did, or that
// answers were brought across from the previous key.
function showNotice(text) {
  var box = document.getElementById('notice');
  if (!box) { return; }
  box.textContent = text;
  box.classList.remove('hidden');
}

// Quotes are escaped as well as the three structural characters, because the
// same function is used for attribute values.
function esc(s) {
  return String(s === null || s === undefined ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

// A plain value with every web address in it made a link (the list's
// citations end in the USHMM address, which would otherwise be dead text).
// The rest stays escaped text; trailing sentence punctuation is left outside
// the link.  A reference to a printed page is not an address and
// is not touched.
function linkify(s) {
  s = String(s === null || s === undefined ? '' : s);
  var out = '', at = 0, re = /https?:\/\/[^\s<>"]+/g, m;
  while ((m = re.exec(s)) !== null) {
    var u = m[0], t = '';
    while (u && ".,;:)]'".indexOf(u.slice(-1)) >= 0) { t = u.slice(-1) + t; u = u.slice(0, -1); }
    out += esc(s.slice(at, m.index)) + '<a class="open" href="' + esc(u) +
           '" target="_blank" rel="noopener noreferrer">' + esc(u) + '</a>' + esc(t);
    at = m.index + m[0].length;
  }
  return out + esc(s.slice(at));
}

// The address of one record, as a link labeled by what it opens rather than
// by the URL: a URL is unreadable and says nothing about which scan or which
// page.  An address that lands on the source rather than on the record says so
// in its own label and is set in a quieter style, so that the two kinds of link
// are not offered as if they were the same thing.
//
// The citation beside it stays text: a reference to a printed page is not a
// URL and must not be dressed up as one.  A real address INSIDE a citation (the
// list's ends in its USHMM page) is made a link by linkify.
//
// Where the build wrote a viewer for the page, a second link follows: the same
// page, transcribed, in the folder this file is in, opening at the line the
// record was read from.  It is added and never substituted -- the publisher's
// copy is the document of record, and the local one is a convenience that goes
// away with the folder -- and it opens in one named window, so that a reader
// working down the list does not finish with a tab per case.
// What the address opens, in the reader's language: the frame words from the
// bundle, every argument (file, volume, page, title) exactly as the source has
// it.  Falls back to the English, which is the canonical wording.
function linkLabel(o) {
  var text = o.lk && T.links ? T.links[o.lk] : undefined;
  if (text === undefined) { return o.opens; }
  var args = o.la || {};
  var column = args.column !== undefined
    ? ((T.link_columns || {})[args.column] || args.column) : undefined;
  return text.replace(/\{(\w+)\}/g, function (m, name) {
    if (name === 'column' && column !== undefined) { return column; }
    return args[name] !== undefined ? args[name] : m;
  });
}

function openHTML(o) {
  if (!o || !o.url) { return '<span class="none">' + esc(T.ui.no_address) + '</span>'; }
  var out = '<a class="' + (o.exact ? '' : 'inexact') + '" href="' + esc(o.url) +
    '" target="_blank" rel="noopener noreferrer">' + esc(linkLabel(o)) + '</a>';
  if (o.here) {
    out += ' <a class="here" href="' + esc(o.here) +
      '" target="scan" rel="noopener noreferrer">' + esc(T.ui.read_here) + '</a>';
  }
  return out;
}

function listHTML(items, empty) {
  if (!items || !items.length) { return '<div class="none">' + esc(empty) + '</div>'; }
  return '<ul>' + items.map(function (s) { return '<li>' + esc(s) + '</li>'; }).join('') + '</ul>';
}

// What a record says about a death, put into the reader's language from the
// fact rather than translated out of the English: the key of the phrase, the
// place exactly as the source prints it, and the Jasenovac list's own asterisk.
// The place is never translated -- it is a value read from a source.
function saysText(parts) {
  if (!parts || !parts.length) { return ''; }
  var phrase = T.phrases[parts[0]];
  if (phrase === undefined) { return ''; }
  var text = phrase.replace('{place}', parts[1] || '');
  if (parts[2]) { text += T.phrases.list_camp_marked; }
  return text;
}

// Field names as one phrase.  A name this build's table does not have is
// printed with its underscores opened out: an untranslated field name is a
// small infelicity, a dropped one is a missing fact.
function fieldList(fields) {
  return (fields || []).map(function (f) {
    return T.fields[f] || f.replace(/_/g, ' ');
  }).join(', ');
}

// A phrase with named holes in it, filled.  The values are numbers or text
// that has already been escaped where it came from a source.
// A count as the reader's language groups digits (2,484 / 2.484), the way
// every other page of the export prints it.
function num(n) {
  try { return Number(n).toLocaleString(document.documentElement.lang || 'en'); }
  catch (e) { return String(n); }
}

function fillIn(text, values) {
  var out = text;
  for (var k in values) {
    if (Object.prototype.hasOwnProperty.call(values, k)) {
      out = out.replace('{' + k + '}', values[k]);
    }
  }
  return out;
}

// One field only one of the two records states, and which record, in the
// words the pair page uses: "L" and "R" are the principal linkage's two sides,
// "*" a father both give but one only as an initial, anything else the tag of
// the source that states it (pairbook.one_sided_parts).  The tag is a source's
// name and is never translated.
function oneSidedText(part) {
  var key = { L: 'one_sided_list', R: 'one_sided_register',
              '*': 'one_sided_initial' }[part[1]] || 'one_sided_source';
  return T.ui[key].replace('{field}', fieldList([part[0]]))
                  .replace('{source}', part[1]);
}

// The fields only one record states, initials aside, for the filter.
function oneSidedFields(c) {
  return (c.one_sided || []).filter(function (part) { return part[1] !== '*'; })
                            .map(function (part) { return part[0]; });
}

function matches(c) {
  var want = document.getElementById('fVerdict').value;
  var got = answerOf(c).verdict;
  if (want === 'open' && got) { return false; }
  if (want === 'done' && !got) { return false; }
  var label = document.getElementById('fLabel').value;
  if (label && c.identification !== label) { return false; }
  if (document.getElementById('fEvidence').checked && !c.evidence.length) { return false; }
  var one = document.getElementById('fOneSided').value;
  if (one) {
    var fields = oneSidedFields(c);
    if (one === '+' ? !fields.length
        : one === '-' ? fields.length
        : fields.indexOf(one) === -1) { return false; }
  }
  var q = document.getElementById('fSearch').value.trim().toLowerCase();
  if (q) {
    var hay = [c.list.name, c.register.name, c.list.birth_place, c.register.birth_place,
               c.list.statement, c.register.statement].join(' ').toLowerCase();
    if (hay.indexOf(q) === -1) { return false; }
  }
  return true;
}

function refilter(keepPosition) {
  appliedControls = controlState();
  var was = order.length ? CASES[order[at]].number : null;
  order = [];
  for (var i = 0; i < CASES.length; i++) { if (matches(CASES[i])) { order.push(i); } }
  at = 0;
  if (keepPosition && was !== null) {
    for (var j = 0; j < order.length; j++) {
      if (CASES[order[j]].number === was) { at = j; break; }
    }
  }
  render();
}

// ------------------------------------------------------------- the two views
//
// The view is a third setting of the same kind as the language and the theme,
// and is remembered the same way.  Switching it re-renders; it does not
// reload, so nothing recorded and nothing filtered is lost -- the verdicts
// live in ``saved`` and the filter is read from the controls, and neither is
// touched here.
var view = 'case';

function setView(next, remember_it) {
  view = (next === 'table') ? 'table' : 'case';
  if (remember_it) { remember('view', view); }
  var pick = document.getElementById('viewPick');
  if (pick && pick.value !== view) { pick.value = view; }
  document.getElementById('caseview').classList.toggle('hidden', view !== 'case');
  document.getElementById('tableview').classList.toggle('hidden', view !== 'table');
  // The way back only appears for a reader who has a table to go back to,
  // which is any reader once they have seen it; showing it always would
  // offer a move whose destination they have never met.
  document.getElementById('backrow').classList.toggle('hidden', !cameFromTable);
  render();
  if (view === 'table') { scrollRowIntoView(); } else { window.scrollTo(0, 0); }
}

// Which column the table is sorted by, and which way.  Null is the build's
// own order, which is the order the one-case view walks and the order the
// workbook writes: a table that sorted itself by something on load would be
// asserting a priority the export layer is in no position to assert.
var sortKey = null, sortDown = false, cameFromTable = false;

// The columns, in the workbook's order.  ``key`` is the heading's name in
// T.columns -- the spreadsheet's own vocabulary, reused rather than invented,
// so a reader moving between the two meets one set of names.  ``get`` returns
// what the cell shows AND what it sorts on, so a column cannot sort by one
// thing and display another.
var COLUMNS = [
  { key: 'number',         cls: 'num',      get: function (c) { return c.number; } },
  { key: 'list_name',      cls: 'listside', get: function (c) { return c.list.name; } },
  { key: 'list_father',    cls: 'listside', get: function (c) { return c.list.father; } },
  { key: 'list_birth_year',cls: 'listside', get: function (c) { return c.list.birth_year; } },
  { key: 'list_statement', cls: 'listside',
    get: function (c) { return saysText(c.list.says) || c.list.statement; } },
  { key: 'register_statement', cls: 'regside',
    get: function (c) { return saysText(c.register.says) || c.register.statement; } },
  { key: 'relation',       cls: '',
    get: function (c) { return (T.relations && T.relations[c.relation]) || c.relation || ''; } },
  { key: 'identification', cls: '',
    get: function (c) { return T.labels[c.identification] || c.identification_text; } },
  { key: 'via_alternative', cls: '',
    get: function (c) { return fieldList(c.via_alternative); } },
  { key: 'verdict',        cls: '',
    get: function (c) { return answerOf(c).verdict; } }
];

//: Which pair-workbook heading a side column falls back to, and whose side
//: it is, for a page that cannot name the two lists in words.
var GENERIC = {
  list_name: ['name', 'left'], list_father: ['father', 'left'],
  list_birth_year: ['birth_year', 'left'], list_statement: ['statement', 'left'],
  register_statement: ['statement', 'right']
};

// What to call each side.  The principal page says "Jasenovac Memorial Site
// list" and "1964 register of war victims", which is what those two are; a
// page showing two other sources has no such phrase to use and shows the
// source tag, which is the same key the table of sources at the foot of the
// page and every pair workbook column already use.
function sideName(which) {
  if (PRINCIPAL) { return which === 'left' ? T.ui.list_side : T.ui.register_side; }
  return which === 'left' ? LEFT : RIGHT;
}

function headingOf(col) {
  // The relation's heading is the pair workbook's, because the column is the
  // pair workbook's column; everything else is the case workbook's -- unless
  // this is not the principal linkage, in which case the case workbook's
  // wording would name the wrong two sources.
  if (col.key === 'relation') {
    return (T.pair_columns && T.pair_columns.death_place_relation) || 'relation';
  }
  if (!PRINCIPAL && GENERIC[col.key]) {
    var spec = GENERIC[col.key];
    var base = (T.pair_columns && T.pair_columns[spec[0]]) || spec[0];
    return base + ' (' + (spec[1] === 'left' ? LEFT : RIGHT) + ')';
  }
  return T.columns[col.key] || col.key;
}

function sortBy(index) {
  whenPainted('busy_working', function () {
    if (sortKey === index) { sortDown = !sortDown; } else { sortKey = index; sortDown = false; }
    render();
  });
}

// ------------------------------------------------------- slow redraws, told
//
// Redrawing the table view of a large linkage takes long enough to look like
// a control that did nothing, so the progress bar (htmlkit.PROGRESS) is shown
// and painted first.  The case view draws one case and needs none.  Only the
// newest request runs: each reads the whole state of the controls, so an
// older one still waiting would only repeat what the newer one does.
var BIG = 2000;
var queued = 0;
function slowNow() { return view === 'table' && order.length > BIG; }
function whenPainted(key, work) {
  if (!slowNow() || !window.WORKING) { work(); return; }
  var mine = ++queued;
  window.WORKING(key, function () { if (mine === queued) { work(); } });
}
function reapply() { whenPainted('busy_filtering', function () { refilter(true); }); }
function chooseView(next) {
  if (next === 'table' && order.length > BIG && window.WORKING) {
    window.WORKING('busy_working', function () { setView(next, true); });
  } else {
    setView(next, true);
  }
}

// What the filters said when the cases were last filtered.  See syncControls.
var appliedControls = null;
function controlState() {
  return JSON.stringify([
    document.getElementById('fVerdict').value,
    document.getElementById('fLabel').value,
    document.getElementById('fSearch').value,
    document.getElementById('fEvidence').checked,
    document.getElementById('fOneSided').value]);
}

function orderedForTable() {
  var rows = order.slice();
  if (sortKey === null) { return rows; }
  var get = COLUMNS[sortKey].get;
  rows.sort(function (x, y) {
    var a = get(CASES[x]), b = get(CASES[y]);
    if (typeof a === 'number' && typeof b === 'number') { return a - b; }
    a = String(a === undefined || a === null ? '' : a);
    b = String(b === undefined || b === null ? '' : b);
    // Empty last whichever way the column is pointing: a blank is not a value
    // that belongs at either extreme of an ordering of values.
    if (!a && b) { return 1; }
    if (a && !b) { return -1; }
    return a.localeCompare(b, LANG);
  });
  if (sortDown) { rows.reverse(); }
  return rows;
}

var tableOrder = [];

function renderTable() {
  var head = document.getElementById('thead');
  head.innerHTML = COLUMNS.map(function (col, i) {
    var mark = (sortKey === i) ? (sortDown ? 'descending' : 'ascending') : 'none';
    return '<th scope="col" tabindex="0" aria-sort="' + mark + '" onclick="sortBy(' + i +
      ')" onkeydown="if(event.key===\'Enter\'||event.key===\' \'){event.preventDefault();sortBy(' +
      i + ');}">' + esc(headingOf(col)) + '</th>';
  }).join('');

  tableOrder = orderedForTable();
  var body = document.getElementById('tbody');
  if (!tableOrder.length) {
    body.innerHTML = '<tr><td colspan="' + COLUMNS.length + '" class="small">' +
      esc(T.ui.no_match) + '</td></tr>';
    return;
  }
  var out = [];
  for (var r = 0; r < tableOrder.length; r++) {
    var c = CASES[tableOrder[r]];
    var done = answerOf(c).verdict ? ' class="answered"' : '';
    var cells = '';
    for (var i = 0; i < COLUMNS.length; i++) {
      var col = COLUMNS[i];
      cells += '<td' + (col.cls ? ' class="' + col.cls + '"' : '') + '>' +
        esc(col.get(c)) + '</td>';
    }
    out.push('<tr' + done + ' tabindex="0" data-number="' + esc(c.number) +
      '" title="' + esc(T.ui.open_this_case) + '" onclick="openFromTable(' + c.number +
      ')" onkeydown="if(event.key===\'Enter\'){openFromTable(' + c.number + ');}">' +
      cells + '</tr>');
  }
  // One assignment rather than one per row: ten thousand appends is the
  // difference between a page that opens and a page that appears to hang.
  body.innerHTML = out.join('');
}

// C, both ways.  Going in remembers where the reader came from so the way
// back exists; coming back puts the row they were on under their eyes rather
// than at the top of ten thousand.
function openFromTable(number) {
  cameFromTable = true;
  for (var j = 0; j < order.length; j++) {
    if (CASES[order[j]].number === number) { at = j; break; }
  }
  setView('case', true);
  address(number);
}

function scrollRowIntoView() {
  if (view !== 'table' || !order.length) { return; }
  var c = CASES[order[at]];
  if (!c) { return; }
  var row = document.querySelector('tr[data-number="' + c.number + '"]');
  if (row && row.scrollIntoView) { row.scrollIntoView({ block: 'center' }); }
}

function render() {
  var host = document.getElementById('case');
  var answered = 0;
  // Counted over this page's cases: storage may also hold answers about
  // pairs an earlier build had and this one does not.
  for (var k = 0; k < CASES.length; k++) { if (answerOf(CASES[k]).verdict) { answered++; } }
  document.getElementById('counts').innerHTML = fillIn(T.ui.counts, {
    shown: num(order.length), total: num(CASES.length), answered: num(answered) });
  document.getElementById('progressFill').style.width =
    (CASES.length ? (100 * answered / CASES.length) : 0) + '%';
  document.getElementById('progressText').textContent = num(answered) + '/' + num(CASES.length);

  if (view === 'table') { renderTable(); return; }

  if (!order.length) {
    host.innerHTML = '<div class="case"><div class="block">' +
      '<div class="none">' + esc(T.ui.no_match) + '</div></div></div>';
    document.getElementById('where').textContent = '';
    document.getElementById('prev').disabled = true;
    document.getElementById('next').disabled = true;
    return;
  }
  if (at < 0) { at = 0; }
  if (at >= order.length) { at = order.length - 1; }
  var c = CASES[order[at]];
  var a = answerOf(c);

  // The identification label is looked up by its key rather than taken from
  // the ``identification_text`` the build wrote, which is English.
  var tags = '<span class="tag">' +
    esc(T.labels[c.identification] || c.identification_text) + '</span>';
  if (c.via_alternative && c.via_alternative.length) {
    tags += '<span class="tag warn">' +
      esc(fillIn(T.ui.tag_via_alternative,
                 { fields: fieldList(c.via_alternative) })) + '</span>';
  }
  if (!c.evidence.length) {
    tags += '<span class="tag">' + esc(T.ui.tag_no_evidence) + '</span>';
  }
  // A field only one record states was forgiven, not compared; the tag says
  // which record is the silent one.  Not a warning: blanks are how both
  // sources are, and the published rule forgives them on either side.
  (c.one_sided || []).forEach(function (part) {
    tags += '<span class="tag">' + esc(oneSidedText(part)) + '</span>';
  });

  var evidence = c.evidence.map(function (e) {
    return '<li>' + esc(e.source) + ': ' + esc(saysText(e.says) || e.statement) +
      (e.corroborating.length
        ? ' <span class="cite">' +
          esc(fillIn(T.ui.agreed_on, { fields: fieldList(e.corroborating) })) +
          '</span>'
        : ' <span class="cite">' + esc(T.ui.name_only) + '</span>') +
      '<br><span class="cite">' + linkify(e.citation) + '</span>' +
      '<br><span class="cite">' + openHTML(e) + '</span></li>';
  }).join('');

  // The option *values* are the English verdicts and the option *text* is the
  // translation of each.  What gets recorded is therefore the same string
  // whatever language it was chosen in, which is the whole reason the two
  // lists are generated side by side rather than translated independently.
  var options = VERDICTS.map(function (v, i) {
    return '<option value="' + esc(v) + '"' + (a.verdict === v ? ' selected' : '') +
           '>' + esc(T.verdicts[i] || v) + '</option>';
  }).join('');

  host.innerHTML =
    '<div class="case">' +
      '<div class="case-head"><span class="case-no">' +
        esc(fillIn(T.ui.case_number, { n: c.number })) + '</span>' + tags + '</div>' +
      '<div class="sides">' +
        '<div class="side list"><h2>' + esc(sideName('left')) + '</h2>' +
          '<div class="who">' + esc(c.list.name) + '</div>' +
          '<div class="meta">' + esc(personLine(c.list)) + '</div>' +
          '<div class="says">' + esc(saysText(c.list.says) || c.list.statement) + '</div>' +
          '<div class="cite">' + linkify(c.list.citation) + '</div>' +
          '<div class="cite">' + openHTML(c.list) + '</div>' +
        '</div>' +
        '<div class="side register"><h2>' + esc(sideName('right')) + '</h2>' +
          '<div class="who">' + esc(c.register.name) + '</div>' +
          '<div class="meta">' + esc(personLine(c.register)) + '</div>' +
          '<div class="says">' + esc(saysText(c.register.says) || c.register.statement) + '</div>' +
          '<div class="cite">' + linkify(c.register.citation) + '</div>' +
          '<div class="cite">' + openHTML(c.register) + '</div>' +
        '</div>' +
      '</div>' +
      '<div class="block"><h3>' + esc(T.ui.contested_heading) + '</h3>' +
        listHTML(c.list.contested, T.ui.contested_none) +
        '<div class="cite" style="margin-top:5px">' +
        esc(fillIn(T.ui.rests_on, { value: c.list.contributing.length
              ? c.list.contributing.join('; ') : T.ui.not_stated })) + '</div>' +
      '</div>' +
      '<div class="block"><h3>' + esc(T.ui.independent_heading) + '</h3>' +
        (evidence ? '<ul>' + evidence + '</ul>'
                  : '<div class="none">' + esc(T.ui.independent_none) + '</div>') +
      '</div>' +
      '<div class="answer">' +
        '<select id="verdict" aria-label="' + esc(T.columns.verdict || 'verdict') + '"' +
        ' onchange="setVerdict(this.value)">' + options + '</select>' +
        '<textarea id="notes" rows="2" aria-label="' + esc(T.columns.notes || 'notes') + '"' +
        ' placeholder="' + esc(T.ui.notes_placeholder) + '"' +
        ' onchange="setNotes(this.value)">' + esc(a.notes) + '</textarea>' +
        '<div class="hint">' + esc(T.ui.answer_hint) +
        ' <span id="storeWarn"></span></div>' +
      '</div>' +
    '</div>';

  document.getElementById('where').textContent =
    fillIn(T.ui.where, { i: num(at + 1), n: num(order.length) });
  document.getElementById('prev').disabled = at === 0;
  document.getElementById('next').disabled = at === order.length - 1;
  address(c.number);
}

// ---------------------------------------------------------------- addresses
//
// Every case gets one, so that a case can be cited, mailed to a colleague, or
// linked to from the overview page beside this file.  The tool shows one case
// at a time and holds all of them inline, which until now meant a reader who
// found something had no way to say *where* it was except by its number and
// an instruction to page to it.

var settingAddress = false;

function address(number) {
  var want = '#case-' + number;
  if (location.hash === want) { return; }
  settingAddress = true;
  try {
    // replaceState and not the hash, so that paging through two hundred cases
    // does not leave two hundred entries in the reader's back button.  Chrome
    // refuses it on a file:// URL, whose document origin is null; there the
    // hash is the only way and the back button pays for it.
    history.replaceState(null, '', want);
    settingAddress = false;
  } catch (e) {
    location.hash = want;
    setTimeout(function () { settingAddress = false; }, 0);
  }
}

function showCase(number) {
  for (var i = 0; i < order.length; i++) {
    if (CASES[order[i]].number === number) {
      at = i; render(); window.scrollTo(0, 0); return true;
    }
  }
  return false;
}

// The case number in an address, or null.  Separate from openAddressed
// because it has to be read at a different moment than it is acted on: see
// the start-up block at the foot of this script.
function wantedCase(from) {
  var found = /^#case-([0-9]+)$/.exec(from || '');
  return found ? Number(found[1]) : null;
}

function openAddressed(number) {
  if (number === undefined) { number = wantedCase(location.hash); }
  if (number === null) { return; }
  if (showCase(number)) { return; }
  var exists = false;
  for (var i = 0; i < CASES.length; i++) {
    if (CASES[i].number === number) { exists = true; break; }
  }
  if (!exists) { return; }
  // The case is in the file, but the filters in force hide it.  A link that
  // silently landed on case one would be indistinguishable from a broken one,
  // so the filters are cleared and the reader gets what they asked for.
  document.getElementById('fVerdict').value = 'all';
  document.getElementById('fLabel').value = '';
  document.getElementById('fEvidence').checked = false;
  document.getElementById('fOneSided').value = '';
  document.getElementById('fSearch').value = '';
  refilter(false);
  showCase(number);
}

function personLine(side) {
  var bits = [];
  if (side.father) { bits.push(fillIn(T.ui.person_father, { value: side.father })); }
  if (side.birth_year) { bits.push(fillIn(T.ui.person_born, { value: side.birth_year })); }
  if (side.birth_place) { bits.push(side.birth_place); }
  bits.push(side.record_id);
  return bits.join(' \u00b7 ');
}

function current() { return CASES[order[at]]; }

function setVerdict(value) {
  var c = current();
  var a = answerOf(c);
  a.verdict = value === VERDICTS[0] ? '' : value;   // the first option means "not yet"
  delete a.by_number;                                // the reader has now looked
  saved[keyOf(c)] = a;
  persist();
  render();
}

function setNotes(value) {
  var c = current();
  var a = answerOf(c);
  a.notes = value;
  delete a.by_number;
  saved[keyOf(c)] = a;
  persist();
}

function step(delta) { at += delta; render(); window.scrollTo(0, 0); }

function nextOpen() {
  for (var i = at + 1; i < order.length; i++) {
    if (!answerOf(CASES[order[i]]).verdict) { at = i; render(); window.scrollTo(0, 0); return; }
  }
}

// Export writes a file to the reader's own disk; nothing is sent anywhere.
function download(name, text, mime) {
  var blob = new Blob([text], { type: mime + ';charset=utf-8' });
  var url = URL.createObjectURL(blob);
  var a = document.createElement('a');
  a.href = url; a.download = name; a.click();
  setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
}

function csvCell(v) { return '"' + String(v === undefined || v === null ? '' : v).replace(/"/g, '""') + '"'; }

// The exported file is data, not chrome, so its column names stay English in
// every language, as the recorded verdict does.  A reader who works in
// Croatian and a reader who works in German hand back files that can be
// concatenated.
function exportCSV() {
  var head = ['case', 'record id (list)', 'record id (register)', 'name (list)',
              'name (register)', 'verdict', 'notes'];
  var lines = [head.map(csvCell).join(',')];
  CASES.forEach(function (c) {
    var a = answerOf(c);
    if (!a.verdict && !a.notes) { return; }
    lines.push([c.number, c.list.record_id, c.register.record_id, c.list.name,
                c.register.name, a.verdict, a.notes].map(csvCell).join(','));
  });
  if (lines.length === 1) { alert(T.ui.no_verdicts_yet); return; }
  download('verdicts.csv', '\ufeff' + lines.join('\r\n'), 'text/csv');
}

function exportJSON() {
  var out = [];
  CASES.forEach(function (c) {
    var a = answerOf(c);
    if (!a.verdict && !a.notes) { return; }
    // ``number`` is written for a person reading the file; an import never
    // reads it.  The two ids are what an answer is matched back by.
    var row = { number: c.number, list_id: c.list.record_id,
                register_id: c.register.record_id, verdict: a.verdict, notes: a.notes };
    if (a.by_number) { row.attached_by_case_number = true; }
    out.push(row);
  });
  if (!out.length) { alert(T.ui.no_verdicts_yet); return; }
  download('verdicts.json', JSON.stringify(out, null, 1), 'application/json');
}

function importJSON(event) {
  var file = event.target.files && event.target.files[0];
  if (!file) { return; }
  var reader = new FileReader();
  reader.onload = function () {
    var rows;
    try { rows = JSON.parse(String(reader.result)); }
    catch (e) { alert(T.ui.not_a_verdicts_file); return; }
    if (!Array.isArray(rows)) { alert(T.ui.not_a_verdicts_file); return; }
    // Matched by the pair's two record ids and by nothing else.  The case
    // number in the file is a position in the build that wrote it, and a
    // file from another build matched by number lands on the wrong pairs --
    // about nineteen answers in twenty, measured between two real builds.  A
    // row naming a pair this page does not hold, or naming no pair, is
    // counted and reported and applied to nothing.
    var matched = 0, unmatched = 0;
    rows.forEach(function (r) {
      var c = (r && r.list_id !== undefined && r.register_id !== undefined)
        ? BY_PAIR[pairKey(r.list_id, r.register_id)] : undefined;
      if (!c) { unmatched++; return; }
      var a = { verdict: r.verdict || '', notes: r.notes || '' };
      if (r.attached_by_case_number) { a.by_number = true; }
      saved[keyOf(c)] = a;
      matched++;
    });
    window.JRL_LAST_IMPORT = { matched: matched, unmatched: unmatched };
    persist();
    render();
    var said = fillIn(T.ui.verdicts_loaded, { n: matched });
    // ``|| 'key: {n}'``: until a bundle carries the wording, the page shows
    // the key rather than failing -- a visible gap, not a silent English
    // fallback, and test_i18n fails on it meanwhile.
    if (unmatched) {
      said += ' ' + fillIn(T.ui.verdicts_not_matched || 'verdicts_not_matched: {n}',
                           { n: unmatched });
    }
    showNotice(said);
    alert(said);
  };
  reader.readAsText(file);
  event.target.value = '';
}

function showTerms() { document.getElementById('veil').classList.remove('hidden'); }
function hideTerms() { document.getElementById('veil').classList.add('hidden'); }

// The chrome that is written into the page rather than built by render():
// every element carrying data-i18n, plus the two placeholders and the title,
// which are attributes and not text.  The wordings are this package's own and
// carry the little markup they need, so they go in as HTML; everything read
// from a source goes through esc() where it is rendered.
function applyLang(code) {
  if (!I18N[code]) { return; }
  T = I18N[code];
  LANG = code;
  document.documentElement.setAttribute('lang', code);
  document.title = T.ui.title_review;
  var nodes = document.querySelectorAll('[data-i18n]');
  for (var i = 0; i < nodes.length; i++) {
    var text = T.ui[nodes[i].getAttribute('data-i18n')];
    if (text !== undefined) { nodes[i].innerHTML = text; }
  }
  document.getElementById('fSearch')
    .setAttribute('placeholder', T.ui.filter_search_placeholder);
  // The two names in the subtitle are markup, not script, so data-i18n has
  // just overwritten them with the principal linkage's words.  On any other
  // page that is the wrong pair of names; put the right ones back.
  if (!PRINCIPAL) {
    var l = document.querySelector('[data-i18n="list_side"]');
    var r = document.querySelector('[data-i18n="register_side"]');
    if (l) { l.textContent = LEFT; }
    if (r) { r.textContent = RIGHT; }
  }
  // The identification filter's options are named from the label table, not
  // from T.ui, and are text rather than markup.
  // The field filter's options are named from the field table.
  var named = document.querySelectorAll('option[data-field]');
  for (var n = 0; n < named.length; n++) {
    named[n].textContent = fieldList([named[n].getAttribute('data-field')]);
  }
  var labeled = document.querySelectorAll('[data-label]');
  for (var m = 0; m < labeled.length; m++) {
    var name = T.labels[labeled[m].getAttribute('data-label')];
    if (name !== undefined) { labeled[m].textContent = name; }
  }
  var blocks = document.querySelectorAll('.lang-block');
  for (var j = 0; j < blocks.length; j++) {
    blocks[j].className = 'lang-block' +
      (blocks[j].getAttribute('data-lang') === code ? ' on' : '');
  }
  remember('jrl-lang', code);
  // The table is drawn by the script, so nothing above reaches it: its
  // headings, its relation column and its identification column are all
  // translated at render time.  Redraw, keeping the reader where they were.
  if (view === 'table') { renderTable(); }
  render();
}

// Three states, not two: a reader who has told their operating system which
// they prefer has already answered, and "auto" is how the page honors that.
function applyTheme(choice) {
  document.documentElement.setAttribute('data-theme', choice);
  remember('jrl-theme', choice);
}

document.addEventListener('keydown', function (event) {
  if (/^(INPUT|TEXTAREA|SELECT)$/.test(event.target.tagName)) { return; }
  if (!document.getElementById('veil').classList.contains('hidden')) {
    if (event.key === 'Escape') { hideTerms(); }
    return;
  }
  if (event.key === 'ArrowRight' || event.key === 'j') { step(1); }
  else if (event.key === 'ArrowLeft' || event.key === 'k') { step(-1); }
  else if (event.key === 'n') { nextOpen(); }
  else if (event.key === '?') { showTerms(); }
});

var langBox = document.getElementById('lang');
var themeBox = document.getElementById('theme');
langBox.addEventListener('change', function () {
  whenPainted('busy_working', function () { applyLang(langBox.value); });
});
themeBox.addEventListener('change', function () { applyTheme(themeBox.value); });

var wantedLang = window.JRL_LANG ? window.JRL_LANG.get() : recall('jrl-lang');
langBox.value = (wantedLang && I18N[wantedLang]) ? wantedLang : '__DEFAULT__';
var wantedTheme = window.JRL_THEME ? window.JRL_THEME.get() : recall('jrl-theme');
themeBox.value = (wantedTheme === 'light' || wantedTheme === 'dark')
  ? wantedTheme : 'auto';
applyTheme(themeBox.value);

// Read the arrival address BEFORE anything renders, and act on it after.
// Every render writes the case on screen into the location bar, and the first
// render happens here, during start-up -- so a version of this that read the
// hash at the point of use read back the address the page had just written
// over the one the reader arrived with, and every link from the overview page
// landed on case one.  There is nothing to see in the location bar by then.
var arrivedAt = wantedCase(location.hash);
refilter(false);
applyLang(langBox.value);
openAddressed(arrivedAt);
if (MIGRATED) {
  persist();
  showNotice(fillIn(T.ui.verdicts_migrated || 'verdicts_migrated: {n}', { n: MIGRATED }));
}

// The view is restored last, and an address in the location bar outranks it:
// a reader who followed a link to #case-412 asked for that case, whatever
// view they happened to leave the tool in last time.
var wantedView = recall('view');
if (arrivedAt === null && wantedView === 'table') {
  cameFromTable = true;
  setView('table', false);
}

// So that a link pasted into a tab that already has the tool open goes to the
// case, and so that the back button works after one has been followed.  Our
// own writes are skipped: address() is called by every render, and reacting
// to it would re-render on every step.
window.addEventListener('hashchange', function () {
  if (!settingAddress) { openAddressed(); }
});

// A reload, or a return from the browser's cache, puts the filters back as
// the reader left them -- after start-up has filtered by what they said then,
// and without firing onchange or oninput.  The cases shown would then not be
// the ones the filters claim.  So the controls are read again at each point
// where the browser may have restored them, and the cases filtered again if
// they differ from what was applied; the view, language and theme boxes are
// put back to what is actually in force.
function syncControls() {
  var pick = document.getElementById('viewPick');
  if (pick.value !== view) { pick.value = view; }
  if (langBox.value !== LANG) { langBox.value = LANG; }
  var theme = document.documentElement.getAttribute('data-theme');
  if (themeBox.value !== theme) { themeBox.value = theme; }
  if (controlState() !== appliedControls) { reapply(); }
}
document.addEventListener('DOMContentLoaded', syncControls);
window.addEventListener('load', syncControls);
window.addEventListener('pageshow', syncControls);
window.setTimeout(syncControls, 0);
if (window.JRL_PROGRESS) { window.JRL_PROGRESS.hide(); }
"""


def _page(cases: Sequence[casebook.Case], linkage: str = PRINCIPAL,
          verdict_texts=None, tag: str = "", home: str = "index.html") -> str:
    """The whole page as one string.

    ``linkage`` names the two sources the page shows, ``left__right``.  It is
    what tells the table which vocabulary to head its columns with: the
    principal page keeps the case workbook's headings, which name the two
    lists outright ("what the 1964 register states"), and the sixteen others
    take the pair workbook's generic headings with the source tag appended,
    exactly as :func:`export.pair_workbook.columns_for` already does.
    """
    payload = json.dumps([c.to_dict() for c in cases], ensure_ascii=False,
                         separators=(",", ":"), sort_keys=True)
    # A page asking another question (the labeled sample) passes its own
    # vocabulary, in all four languages, and a tag that keeps its answers in
    # storage apart from this linkage's case page.  Without them the page is
    # byte for byte what it was.
    verdicts = json.dumps(list(verdict_texts["en"] if verdict_texts else VERDICTS),
                          ensure_ascii=False)
    # The filter's option text follows the language; its value is the label
    # key, which is what ``matches`` compares against.
    labels = "".join(
        f'<option value="{_escape(label)}" data-label="{_escape(label)}">'
        f'{_escape(adjudicate.LABEL_TEXT[label])}</option>'
        for label in adjudicate.LABEL_ORDER)
    # The field filter's options: the value is the field's key, which is
    # what ``matches`` compares against, and the text follows the language.
    fields = "".join(
        f'<option value="{_escape(field)}" data-field="{_escape(field)}">'
        f'{_escape(i18n.field_list([field], i18n.DEFAULT))}</option>'
        for field in keys.CORROBORATING_FIELDS)
    # ``</script>`` inside the payload would end the block early.  No case text
    # should contain it, but the data comes from OCR of scanned books and a
    # tool that trusts that is a tool waiting to break.
    payload = payload.replace("</", "<\\/")
    left_source, right_source = linkage.split("__")
    script = (SCRIPT.replace("__DEFAULT__", i18n.DEFAULT)
                    .replace("__PRINCIPAL__", "true" if linkage == PRINCIPAL else "false")
                    .replace("__LEFT__", left_source)
                    .replace("__RIGHT__", right_source))
    if tag:
        key_line = "var KEY = 'jrl-review-pairs-' + LEFT + '__' + RIGHT;"
        assert script.count(key_line) == 1
        script = script.replace(key_line, key_line[:-1] + " + " + json.dumps("__" + tag) + ";")

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="auto">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<!-- This file carries every name in the build inline, and its whole design
     assumes it will be forwarded.  If it is ever put somewhere a crawler can
     reach, it must not be indexed: a search engine turning a review worklist
     into a findable page of named dead people is the one distribution this
     package must not enable.  The HTML workbook carries the same tag. -->
<meta name="robots" content="noindex, nofollow">
<title>{i18n.t("title_review")}</title>
<style>{STYLE}{htmlkit.PROGRESS_STYLE}{htmlkit.FRAME_TOKENS}{htmlkit.FRAME_STYLE}{FRAME_OVERRIDES}</style>
</head>
<body>
{htmlkit.progress_bar()}

<div class="top">
<div class="header">
  <div>
    <h1 data-i18n="title">{i18n.t("title")}</h1>
    <div class="sub"><span data-i18n="list_side">{i18n.t("list_side")}</span>
      &middot; <span data-i18n="register_side">{i18n.t("register_side")}</span>
      &middot; <span data-i18n="subtitle">{i18n.t("subtitle")}</span>
      &middot; <a class="home" href="{home}" data-i18n="grid_home">{i18n.t("grid_home")}</a></div>
  </div>
  <div class="picks">
    <label for="viewPick" data-i18n="view_label">{i18n.t("view_label")}</label>
    <select id="viewPick" onchange="chooseView(this.value)">
      <option value="case" data-i18n="view_cases">{i18n.t("view_cases")}</option>
      <option value="table" data-i18n="view_table">{i18n.t("view_table")}</option>
    </select>
    {i18n.controls(_escape)}
    <button data-i18n="terms_button" onclick="showTerms()">
      {i18n.t("terms_button")}</button>
  </div>
</div>

<div class="bar">
  <div><label for="fVerdict" data-i18n="filter_show">{i18n.t("filter_show")}</label>
    <select id="fVerdict" onchange="reapply()">
      <option value="" data-i18n="filter_all">{i18n.t("filter_all")}</option>
      <option value="open" data-i18n="filter_open">{i18n.t("filter_open")}</option>
      <option value="done" data-i18n="filter_done">{i18n.t("filter_done")}</option>
    </select></div>
  <div><label for="fLabel" data-i18n="filter_identification"
        >{i18n.t("filter_identification")}</label>
    <select id="fLabel" onchange="reapply()">
      <option value="" data-i18n="filter_any">{i18n.t("filter_any")}</option>{labels}
    </select></div>
  <div><label for="fOneSided" data-i18n="filter_one_sided"
        >{i18n.t("filter_one_sided")}</label>
    <select id="fOneSided" onchange="reapply()">
      <option value="" data-i18n="filter_all">{i18n.t("filter_all")}</option>
      <option value="+" data-i18n="narrow_one_sided_some">{i18n.t("narrow_one_sided_some")}</option>
      <option value="-" data-i18n="narrow_one_sided_none">{i18n.t("narrow_one_sided_none")}</option>{fields}
    </select></div>
  <div><label for="fSearch" data-i18n="filter_search">{i18n.t("filter_search")}</label>
    <input id="fSearch" type="text" placeholder="{i18n.t("filter_search_placeholder")}"
      oninput="reapply()"></div>
  <div><label>&nbsp;</label>
    <label class="opt" for="fEvidence">
      <input id="fEvidence" type="checkbox" onchange="reapply()">
      <span data-i18n="filter_evidence">{i18n.t("filter_evidence")}</span></label></div>
  <div class="spacer"></div>
  <div class="counts" id="counts"></div>
</div>
</div>

<div class="notice hidden" id="notice" role="status"></div>

<div class="wrap" id="caseview">
  <div class="backrow hidden" id="backrow">
    <button data-i18n="back_to_table" onclick="setView('table', true)"
      >{i18n.t("back_to_table")}</button>
  </div>
  <div id="case"></div>
  <div class="nav">
    <button id="prev" data-i18n="prev" onclick="step(-1)">{i18n.t("prev")}</button>
    <span class="where" id="where"></span>
    <button id="next" data-i18n="next" onclick="step(1)">{i18n.t("next")}</button>
  </div>
</div>

<div class="tablewrap hidden" id="tableview">
  <div class="tscroll"><table class="cases">
    <thead><tr id="thead"></tr></thead>
    <tbody id="tbody"></tbody>
  </table></div>
</div>

<div class="foot">
  <div style="display:flex;gap:10px;align-items:center">
    <span id="progressText">0/0</span>
    <div class="progress"><div id="progressFill"></div></div>
  </div>
  <div><kbd>&larr;</kbd> <kbd>&rarr;</kbd> <span data-i18n="keys_move"
      >{i18n.t("keys_move")}</span> &middot; <kbd>n</kbd> <span
      data-i18n="keys_next_open">{i18n.t("keys_next_open")}</span> &middot;
    <kbd>?</kbd> <span data-i18n="keys_terms">{i18n.t("keys_terms")}</span></div>
  <div style="display:flex;gap:6px">
    <button data-i18n="import"
      onclick="document.getElementById('importFile').click()">{i18n.t("import")}</button>
    <button class="jrl-csv" data-i18n="export_csv" onclick="exportCSV()">{i18n.t("export_csv")}</button>
    <button data-i18n="export_json" onclick="exportJSON()">{i18n.t("export_json")}</button>
  </div>
</div>
<input type="file" id="importFile" accept=".json" style="display:none" onchange="importJSON(event)">

<div class="veil" id="veil">
  <div class="sheet">
    <button class="close" onclick="hideTerms()">&times;</button>
    {_notice_html()}
    {_sources_html()}
    <button class="go" data-i18n="read_button"
      onclick="hideTerms()">{i18n.t("read_button")}</button>
  </div>
</div>

<script>
var CASES = {payload};
var VERDICTS = {verdicts};
var I18N = {i18n.payload(verdict_texts)};
</script>
<script>{htmlkit.PROGRESS}</script>
<script>{script}</script>
</body>
</html>
"""


def write(path: str, cases: Sequence[casebook.Case], verbose: bool = False,
          linkage: str = PRINCIPAL, verdict_texts=None, tag: str = "",
          home: str = "index.html") -> str:
    """Write the page, and the scan viewers it links into.  Returns the path.

    The viewers go in a ``scans`` folder beside the page, which is where the
    links written into it point.  A build holding no scan text writes neither
    the folder nor the links, and the page is what it was before this existed.
    A reviewer who is sent this file should be sent the folder with it.
    """
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    viewers = pdfview.Viewers(os.path.join(directory, pdfview.DIRNAME))
    pdfview.attach(cases, viewers)
    viewers.write(verbose=verbose)
    page = _page(cases, linkage, verdict_texts=verdict_texts, tag=tag, home=home)
    with open(path, "w", encoding="utf8") as fh:
        fh.write(page)
    if verbose:
        print(f"wrote {path}: {len(cases):,} cases, {len(page) / 1e6:.1f} MB")
    manifest.record(
        path, kind="review tool", title=os.path.basename(path),
        rows=len(cases),
        note="The cases one at a time, for a reviewer to work through and "
             "hand back; it keeps what is entered and can export it.")
    return path


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description=(__doc__ or "").strip().splitlines()[0],
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    casebook.add_arguments(ap)
    ap.add_argument("-o", "--out", required=True, metavar="FILE",
                    help="Where to write the .html, or the directory to write "
                         "into with --linkage. Required, and deliberately has "
                         "no default: this page holds the names of people who "
                         "were killed and should be written somewhere its "
                         "author has chosen.")
    ap.add_argument("--linkage", nargs="+", metavar="NAME",
                    help="Write one page per named linkage into the --out "
                         "directory instead of the principal page; ALL writes "
                         "one for every other linkage. A linkage with no differing pair "
                         "writes nothing and says so.")
    args = ap.parse_args(argv)

    if args.linkage:
        names = [link.name for link in link_all.linkages()]
        # ``ALL`` means the sixteen, not the seventeen.  The principal linkage
        # already has a page -- ``review.html`` -- and it is a BETTER page:
        # ``build_linkage`` carries no independent-evidence block, so writing
        # the principal linkage through it would put a second, quieter copy of
        # the same 1,800 cases beside the first, from which a reader could
        # reasonably conclude that no independent source reaches them.  Naming
        # it explicitly still works, because the two builders agreeing on that
        # linkage is a property worth being able to check.
        wanted = ([n for n in names if n != PRINCIPAL]
                  if args.linkage == ["ALL"] else list(args.linkage))
        if args.linkage != ["ALL"] and PRINCIPAL in wanted:
            print(f"note: {PRINCIPAL} is the principal linkage; review.html is "
                  f"that page and carries the independent-evidence block this "
                  f"one will not", file=sys.stderr)
        unknown = [n for n in wanted if n not in names]
        if unknown:
            raise SystemExit(f"no such linkage: {', '.join(unknown)}\n"
                             f"  known: {' '.join(names)}")
        os.makedirs(args.out, exist_ok=True)
        paths = Paths(args.build) if getattr(args, "build", None) else Paths()
        shared = corpus_module.Corpus(paths, verbose=True)
        written = 0
        for name in wanted:
            cases = casebook.build_linkage(name, paths, shared, verbose=True)
            if not cases:
                print(f"{name}: no pair names two different places; "
                      f"nothing written")
                continue
            # One folder down from the export's index (review_linkages/).
            write(os.path.join(args.out, f"review_{name}.html"), cases,
                  verbose=True, linkage=name, home="../index.html")
            written += 1
        return 0 if written else 1

    cases = casebook.from_arguments(args)
    if not cases:
        print("no cases matched; nothing written")
        return 1
    write(args.out, cases, verbose=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
