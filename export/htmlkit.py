# -*- coding: utf-8 -*-
"""The parts every page this package writes has in common, written once.

:mod:`export.html_workbook` wrote the first of these pages, for the one case
set, and everything about it that is *not* the case set turned out to be the
same thing every later page needs: the colors, the search box, the language
and theme switches, the terms in four languages, the table of source
abbreviations, and the rule that an address is shown by what it opens rather
than by its URL.

There is a page per linkage, a person browser and an index over the lot.
Four pages that each carried their own copy of that chrome would be four pages
that drift: one gets a fix to the diacritic fold, another keeps the old search
that misses ``Đuro``; one says "no address published" and another says
"none".  So the chrome lives here and every page consumes it, for the same
reason :mod:`export.casebook` holds the vocabulary and every exporter consumes
that.

What is here and what is not
----------------------------
Here: anything that would be identical on any page -- the stylesheet, the
script, the two switches, the notice blocks, the cell renderers for an address,
for a fixed phrase about what a document says, and for a list of field names.

Not here: what any page shows.  The rows are the page's own business, and each
page takes them from whichever builder already produces its spreadsheet's rows
(:func:`export.workbook.flatten` for the case page,
:func:`export.pair_workbook.cell` for a linkage page), so that the sheet and
the page cannot describe different builds.

One note on the table's class.  It is ``rows``, and the script finds the rows
it searches by ``table.rows tbody tr``.  It was ``cases`` while there was only
the case page; a linkage page whose table is called "cases" would be lying to
anybody reading the page source, which on a file like this is a real audience.
"""

from __future__ import annotations

import html
import re
import json
from typing import Callable, Dict, Iterable, Optional, Sequence, Tuple
import datetime as _datetime
import os as _os

from analysis import corpus as corpus_module

from export import i18n
from export.casebook import StatementParts
from export import casebook
from export.sourcelink import Link

#: One section of a notice: a heading and its paragraphs.
Section = Tuple[str, Tuple[str, ...]]


# ------------------------------------------------------------------- cells

def link_cell(link: Optional[Link], here: str = "") -> str:
    """One address as a cell: the link's own description, made clickable.

    The visible text is :attr:`Link.opens` rather than the URL.  A URL is not
    readable and tells a reader nothing about what they are about to open; the
    description says which scan and which page, and says outright when the
    address lands on the source rather than on the record.  ``rel="noopener"``
    because the page is a file the reader was given and links out of it should
    not be able to reach back into it, and ``noreferrer`` because if this page
    is ever served rather than opened from disk, the address of a worklist of
    named dead people should not travel to the archive in a ``Referer`` header.
    The review tool sets both for the same reason; the pages carry the same
    material and must not differ on how it leaks.

    The description is written in English and re-rendered by the page in the
    reader's language from its key and arguments (:data:`export.sourcelink.
    LABELS`): the frame words are translated, and every argument -- a file, a
    volume, a page, a title -- is carried through untouched, because a
    translated page number is a page number the reader cannot check against
    the archive.

    ``here`` adds a second link, to the page in the local viewer
    :mod:`export.pdfview` writes beside the file.  It is placed after the
    publisher's address and never instead of it: that address is the document
    of record and the only one that still resolves when the folder is gone,
    while this one opens at the line, offline, in a second.  Its label *is*
    translated, unlike the description above, because it names nothing from a
    source -- it is this package's own words about its own file.
    """
    if link is None:
        return '<span class="none" data-i18n="no_address">' \
               + html.escape(i18n.t("no_address")) + '</span>'
    classes = "open" if link.exact else "open inexact"
    label = ""
    if link.label_key:
        label = (f' data-lk="{html.escape(link.label_key, quote=True)}"'
                 f' data-la="{html.escape(json.dumps(dict(link.label_args), ensure_ascii=False), quote=True)}"')
    cell = (f'<a class="{classes}" href="{html.escape(link.url, quote=True)}" '
            f'target="_blank" rel="noopener noreferrer"{label}>'
            f'{html.escape(link.opens)}</a>')
    if here:
        # One named window for all of them, so that a reader working down a
        # hundred rows ends with two tabs rather than a hundred.
        cell += (f' <a class="here" href="{html.escape(here, quote=True)}" '
                 f'target="scan" rel="noopener noreferrer" '
                 f'data-i18n="read_here">'
                 f'{html.escape(i18n.t("read_here"))}</a>')
    return cell


def says_span(parts: StatementParts) -> str:
    """One fixed phrase as the fact behind it, plus the English as it stands.

    The English is written into the element as well as the parts, so that a
    reader whose browser refuses to run the script -- or who saves the page and
    opens it somewhere that does -- still sees the sentence rather than an
    empty cell.  The script overwrites it the moment it runs.
    """
    key, place, marked = parts
    # Built outside the f-string: a backslash inside an f-string expression is
    # a syntax error before Python 3.12.
    mark = ' data-m="1"' if marked else ""
    return (f'<span class="says" data-k="{html.escape(key, quote=True)}"'
            f' data-p="{html.escape(place, quote=True)}"'
            f'{mark}>'
            f'{html.escape(casebook.format_statement(parts))}</span>')


def fields_span(fields: Sequence[str], agreed: bool = False) -> str:
    """A list of field names, for the browser to put into its own language.

    ``agreed`` wraps the list in the sentence that introduces it -- "agreed on
    the father name and the birth year" -- which is a different string in each
    language and so cannot be built by concatenation in the page.
    """
    if not fields and not agreed:
        return ""
    raw = html.escape(",".join(fields), quote=True)
    if agreed:
        if not fields:
            return ('<span class="agreed" data-i18n="name_only">'
                    + html.escape(i18n.t("name_only")) + '</span>')
        return (f'<span class="agreed" data-fields="{raw}">'
                + html.escape(i18n.UI["agreed_on"]["en"].format(
                    fields=i18n.field_list(fields, "en")))
                + '</span>')
    return (f'<span data-fields="{raw}">'
            f'{html.escape(i18n.field_list(fields, "en"))}</span>')


def one_sided_span(parts: Sequence[Tuple[str, str]]) -> str:
    """The "fields only one states" cell: each field, and whose it is.

    ``parts`` are :attr:`export.pairbook.Row.one_sided`.  Written as the
    parts, for the browser to put into its language, and as the workbook's
    English, which is what a reader with scripting off sees -- the same text
    :func:`export.pair_workbook.cell` writes into the sheet.
    """
    if not parts:
        return ""
    # Imported here: pairbook reads the corpus modules, and this module is
    # imported by pages that never show a pair.
    from export import pairbook
    raw = ",".join(f"{field}:{code}" for field, code in parts)
    return (f'<span data-one="{html.escape(raw, quote=True)}">'
            f'{html.escape(pairbook.one_sided_text(parts))}</span>')


#: An address inside a plain value: http(s), up to whitespace; trailing
#: punctuation of the sentence it ends is left outside the link.
_URL = re.compile(r"https?://[^\s<>\"]+")


def linkify(text: str) -> str:
    """``text`` escaped, with every web address in it made a link.

    The reference columns print a citation followed by its address
    ("... list of individual victims, https://www.ushmm.org/..."), and without
    this the address would be dead text there, clickable only in the next
    column.  The address is escaped as an attribute and
    as text, and opens in a new tab like every other link the pages make."""
    out, at = [], 0
    for m in _URL.finditer(text):
        url = m.group(0)
        trail = ""
        while url and url[-1] in ".,;:)]'":
            trail = url[-1] + trail
            url = url[:-1]
        out.append(html.escape(text[at:m.start()]))
        out.append(f'<a class="open" href="{html.escape(url, quote=True)}" '
                   f'target="_blank" rel="noopener noreferrer">{html.escape(url)}</a>'
                   f'{html.escape(trail)}')
        at = m.end()
    out.append(html.escape(text[at:]))
    return "".join(out)


def text_cell(value: object) -> str:
    """Any other cell: the value as it stands, with its line breaks kept and
    any web address in it made a link (:func:`linkify`)."""
    return "<br>".join(linkify(line) for line in str(value).split("\n"))


def tag_span(tag: str) -> str:
    """A source abbreviation, set in the face the pages use for identifiers."""
    return f'<span class="tag">{html.escape(tag)}</span>'


# ------------------------------------------------------------------ blocks

def sections_html(sections: Iterable[Section], escape=html.escape) -> str:
    """A notice as ``<h3>``/``<p>``, in whatever language it was passed in.

    The renderer itself is :func:`export.i18n.sections_html`, which needs it
    for the terms; this wrapper only supplies the escaper the pages use.
    """
    return i18n.sections_html(sections, escape)


def terms_summary() -> str:
    """The line the terms panel folds down to, and the whole of the fold.

    The panel holds four language blocks of terms, the page's account of
    itself and the ten source titles.  That is most of a laptop screen, and it
    sat above the table it describes, so the thing the reader came for started
    below the fold and every reader paid the price of the notice on every
    visit.  So the panel is a ``<details>`` and this is its ``<summary>``.

    Three things follow from using the element rather than writing a toggle.
    It opens by click *and* by Enter or Space with no script, so the notice
    cannot be lost on a page whose JavaScript failed; find-in-page opens it,
    so a reader searching for a term still finds it; and it prints open in
    some browsers, which is the right default for a notice.

    The summary says what is inside rather than "help", deliberately: a reader
    who never opens it must still learn that the page comes with conditions.
    Closed is a fold, not a removal.
    """
    return (f'<summary data-i18n="terms_summary">'
            f'{html.escape(i18n.t("terms_summary"))}</summary>')


def terms_blocks(heading_for: Callable[[str], str],
                 sections_for: Callable[[str], Iterable[Section]]) -> str:
    """The terms, four times over, one block per language.

    Prose rather than templated: a paragraph is not a phrase with a hole in
    it, and rendering four fixed blocks server-side and showing one is both
    simpler than assembling them in the browser and readable in the page
    source, which is where somebody auditing what the file claims will look.
    Four copies of the notice cost a few kilobytes in a file of megabytes.

    No ``data-i18n`` on the headings: the script rewrites every element
    carrying one, which would put the current language's heading on all four
    blocks and defeat the point of keeping them in the source.
    """
    blocks = []
    for code in i18n.CODES:
        blocks.append(f'<div class="lang-block" data-lang="{code}">'
                      + f"<h2>{html.escape(heading_for(code))}</h2>\n"
                      + sections_html(sections_for(code))
                      + "</div>")
    return "\n".join(blocks)


def about_blocks() -> str:
    """The page's account of itself, four times over, as with the terms."""
    blocks = []
    for code in i18n.CODES:
        blocks.append(
            f'<div class="lang-block" data-lang="{code}">'
            f'<h3>{html.escape(i18n.t("about_heading", code))}</h3>'
            f'<p>{html.escape(i18n.t("about_records_nothing", code))}</p>'
            f'<p>{html.escape(i18n.t("about_links", code))}</p>'
            f'<p class="quiet">{html.escape(i18n.t("translation_note", code))}'
            f'</p></div>')
    return "\n".join(blocks)


def sources_html(mark: Optional[Dict[str, str]] = None) -> str:
    """The source abbreviations and the titles they stand for.

    Only the heading and the note under it change with the language.  The
    titles are the titles the works were published under and are not this
    package's to render into anything else.

    ``mark`` maps a source tag to a :data:`export.i18n.UI` key, for a page
    that compares two of the ten and says which two beside them.  The mark is
    a key rather than a sentence because it is this package's own words and
    follows the language like the rest of the chrome.  A page that marks
    nothing gets a two-column table rather than a column of empty cells.
    """
    rows = []
    for name in corpus_module.ALL_SOURCES:
        note = ""
        if mark:
            key = mark.get(name)
            marked = (f'<span data-i18n="{key}">'
                      f'{html.escape(i18n.t(key))}</span>') if key else ""
            note = f"<td class='quiet'>{marked}</td>"
        rows.append(f"<tr><td class='tag'>{html.escape(name)}</td>"
                    f"<td>{html.escape(i18n.source_title(name))}</td>"
                    f"{note}</tr>")
    return (f'<h3 data-i18n="sources_heading_tags">'
            f'{html.escape(i18n.t("sources_heading_tags"))}</h3>'
            f"<table class='sources'>{''.join(rows)}</table>"
            f'<p class="quiet" data-i18n="titles_untranslated">'
            f'{html.escape(i18n.t("titles_untranslated"))}</p>')


#: How an option's visible English is found, by the attribute that will
#: translate it in the browser.  Three vocabularies are already on the page and
#: an option that stands for a value from one of them must be labeled out of
#: it rather than acquiring a second name here: a death-place relation is
#: already a phrase the page translates, and so is an identification label.
_OPTION_TEXT: Dict[str, Callable[[str], str]] = {
    "data-i18n": lambda key: i18n.t(key),
    "data-rel": lambda key: i18n.relations(i18n.DEFAULT).get(key, key),
    "data-label": lambda key: i18n.LABEL_TEXT[i18n.DEFAULT].get(key, key),
    # One field's name, from the table the field lists are translated from.
    "data-fields": lambda key: i18n.field_list([key], i18n.DEFAULT),
}


def filter_select(attr: str, label_key: str,
                  options: Sequence[Tuple[str, str, str]], chosen: str = "",
                  mode: str = "") -> str:
    """One ``<select>`` over a row attribute: its label and its options.

    ``options`` are ``(value, translating attribute, its key)``; the empty
    value is the option that narrows nothing.  A fourth element, ``"left|right"``,
    names the linkage's two sources for a chrome phrase that has to name them
    (``{left}`` and ``{right}``): the option is then translated through
    ``data-i18n-sides`` rather than ``data-i18n``, and the two tags, which no
    language translates, are carried on it in ``data-sides``.  Either way the control follows
    the language being read -- a filter that stayed English on a Croatian page
    would be the one part of the page the reader it is for could not check.

    ``mode`` is passed through to the script's ``data-mode``: the default
    reading is that the row's attribute must be one of the comma-separated
    alternatives the option lists, and ``"has"`` that the value must appear
    somewhere in the attribute.  See the filter block in :data:`SCRIPT`.

    The element id is ``f-`` and the attribute without its ``data-`` prefix,
    which is what the pages' own tests and the browser probes address them by.
    """
    parts = []
    for option in options:
        value, translate, key = option[:3]
        mark = " selected" if value == chosen else ""
        extra = ""
        if len(option) > 3:
            left, right = option[3].split("|")
            translate = "data-i18n-sides"
            text = i18n.t(key).replace("{left}", left).replace("{right}", right)
            extra = f' data-sides="{html.escape(option[3], quote=True)}"'
        else:
            text = _OPTION_TEXT[translate](key)
        parts.append(f'<option value="{html.escape(value, quote=True)}"{mark} '
                     f'{translate}="{html.escape(key, quote=True)}"{extra}>'
                     f'{html.escape(text)}</option>')
    name = attr[len("data-"):]
    return (f'<label for="f-{name}" data-i18n="{label_key}">'
            f'{html.escape(i18n.t(label_key))}</label>\n'
            f'<select class="rowfilter" id="f-{name}" '
            f'data-attr="{html.escape(attr, quote=True)}"'
            f'{f" data-mode={mode}" if mode else ""}>'
            f'{"".join(parts)}</select>')


def language_control() -> str:
    """The two switches, from :func:`export.i18n.controls`.

    Kept there rather than here because the review tool offers the same pair
    under the same element ids, and its script reads them by those ids.
    """
    return i18n.controls(html.escape)


# ------------------------------------------------------------------- style

#: The colors, once each.  The dark set is interpolated into two selectors --
#: the reader who asked for dark, and the reader who asked for nothing on a
#: system that is dark -- because plain CSS has no way to say "these two
#: selectors share a declaration block" and a second hand-written copy is a
#: second thing to keep in step.
LIGHT = """
  --rule:#d8dbe0; --ink:#1f2328; --quiet:#5f6670; --page:#ffffff;
  --panel:#f6f7f9; --head:#eef0f3; --stripe:#fafbfc; --link:#0b4f9c;
  --bg:#f0f2f5; --card:#ffffff; --barbg:#2c3e50; --barink:#ffffff;
  --chip:#e9edf2; --chipink:#2c3e50; --hit:#fff7d6;
  --agree:#dfe9f6; --agreeline:#4477aa; --differ:#fff3c4; --differline:#ccbb44;
  --side-l:#f7f9fc; --side-r:#fbfaf5; --accent:#2c3e50; --accentink:#ffffff;
"""

DARK = """
  --rule:#3a3f45; --ink:#e6e8ea; --quiet:#9aa1a8; --page:#15181c;
  --panel:#1c2026; --head:#232830; --stripe:#191d22; --link:#7fb6e8;
  --bg:#101317; --card:#181c21; --barbg:#0f2133; --barink:#e8eef5;
  --chip:#26303b; --chipink:#d6e2ee; --hit:#3d3713;
  --agree:#1d2c40; --agreeline:#6f9fd0; --differ:#3a3416; --differline:#ccbb44;
  --side-l:#1a1f26; --side-r:#1d1d19; --accent:#4a78a8; --accentink:#ffffff;
"""

#: Layout and behavior, inlined so that the file is one file.  A page that
#: needs a stylesheet beside it is a page that arrives broken when it is
#: forwarded, and forwarding is how a file like this actually travels.
STYLE = """
:root {%(light)s}
:root[data-theme="dark"] {%(dark)s}
@media (prefers-color-scheme: dark) {
  :root[data-theme="auto"] {%(dark)s}
}
html { background: var(--page); }
body { font: 15px/1.5 -apple-system, "Segoe UI", Roboto, "Helvetica Neue",
       Arial, sans-serif; color: var(--ink); background: var(--page);
       margin: 0 auto; padding: 24px; max-width: 1600px; }
a { color: var(--link); }
h1 { font-size: 22px; margin: 0 0 4px; }
h2 { font-size: 18px; margin: 24px 0 8px; }
h3 { font-size: 15px; margin: 16px 0 4px; }
p { max-width: 46em; }
p.quiet { color: var(--quiet); font-size: 13px; }
.terms { border: 1px solid var(--rule); border-radius: 6px;
         padding: 4px 20px 20px; background: var(--panel); }
/* Folded shut, the panel is one line and the table starts at the top of the
   screen.  The padding above belongs to the open state, so a closed panel
   takes it back rather than sitting in a box of its own empty space. */
.terms:not([open]) { padding-bottom: 4px; }
.terms > summary { cursor: pointer; padding: 8px 0; font-size: 13px;
                   color: var(--quiet); max-width: 46em; }
.terms > summary:hover { color: var(--link); }
.terms > summary:focus-visible { outline: 2px solid var(--link);
                                 outline-offset: 2px; border-radius: 3px; }
/* The first heading inside sits right under the summary; its own top margin
   would open a gap the closed state does not have. */
.terms[open] > .lang-block.on > h2:first-child,
.terms[open] > .lang-block.on > h3:first-child { margin-top: 8px; }
/* One of the four language blocks is shown; the script picks it.  Hidden with
   a class rather than removed, so that the whole notice is in the file and
   findable by a reader who searches the page source in their own language. */
.lang-block { display: none; }
.lang-block.on { display: block; }
.chooser { display: flex; gap: 8px; align-items: center; flex-wrap: wrap;
           margin: 0 0 12px; font-size: 13px; color: var(--quiet); }
.chooser select { font-size: 13px; padding: 3px 6px; border-radius: 4px;
                  border: 1px solid var(--rule); background: var(--page);
                  color: var(--ink); }
.controls { position: sticky; top: 0; background: var(--page); padding: 12px 0;
            border-bottom: 1px solid var(--rule); z-index: 3; }
#q { font-size: 15px; padding: 6px 10px; width: 28em; max-width: 100%%;
     border: 1px solid var(--rule); border-radius: 4px;
     background: var(--page); color: var(--ink); }
#count { color: var(--quiet); margin-left: 12px; }
/* The filters sit under the search box rather than beside it: on a linkage
   page there are three of them, and a row that wraps mid-control reads as a
   layout accident. */
.filters { display: flex; gap: 6px 18px; align-items: baseline;
           flex-wrap: wrap; margin-top: 8px; font-size: 13px;
           color: var(--quiet); }
.filters select { font-size: 13px; padding: 3px 6px; border-radius: 4px;
                  border: 1px solid var(--rule); background: var(--page);
                  color: var(--ink); max-width: 34em; }
/* A page with more than one table counts each of them beside its heading, in
   the same gray as the total, so the two read as the same kind of statement. */
.tally { color: var(--quiet); font-size: 13px; font-weight: normal;
         margin-left: 10px; }
/* The wrapper round every wide table.  ``overflow-x: auto`` alone costs two
   things and buys one.  CSS computes ``overflow-y`` as ``auto`` whenever
   ``overflow-x`` is not ``visible``, so the wrapper becomes the nearest
   scrolling ancestor, and a ``position: sticky`` table header sticks to that:
   on a page of forty thousand rows the header scrolls away at the first turn
   of the wheel, which is exactly where the column names are wanted.  And the
   horizontal scrollbar it creates sits at the bottom edge of the wrapper,
   which is the bottom of the whole table -- reachable by a sideways wheel
   gesture and by nothing else.
   Left visible, the table spills and the *document* scrolls sideways: the
   scrollbar is at the window edge where it can be seen and used, and the
   header sticks under the toolbar where it belongs.  The class is kept as the
   hook for that decision rather than deleted, so that a page which one day
   does want a pane has somewhere to say so. */
.scroll { overflow-x: visible; }
/* But left visible, a table wider than the window -- the overview's
   seventeen columns, a person file's fourteen -- makes the whole page scroll
   sideways, the title bar and the controls with it,
   while the linkage pages' tables scroll inside a pane of their own.  So the
   wrapper is a pane after all, but one no taller than the window below the
   sticky controls: both of its scrollbars are always on screen, and the
   heading sticks to the top of the pane, which is what the reasoning above
   wanted from the document.  A table that fits is unaffected. */
.scroll { overflow: auto; max-height: calc(100vh - var(--stick, 57px) - 12px); }
.scroll > table.rows thead th { top: 0; }
table.rows { border-collapse: collapse; font-size: 13px; }
table.rows th, table.rows td { border: 1px solid var(--rule);
       padding: 5px 7px; vertical-align: top; text-align: left;
       max-width: 30em; }
table.rows thead th { position: sticky; top: var(--stick, 57px);
       background: var(--head); z-index: 2; }
/* Sortable headings.  The attribute is written by the script, so a page read
   with no scripting shows no affordance for something it cannot do.
   The indicator is drawn by ``::after`` off ``aria-sort`` rather than written
   into the cell, for two reasons: the language switch replaces a heading's
   innerHTML wholesale and would throw a child element away with it, and the
   header is ``position: sticky``, so nothing here may set ``position`` on the
   cell to hang an absolute one off. */
table.rows thead th[data-sortable] { cursor: pointer; user-select: none;
       -webkit-user-select: none; }
table.rows thead th[data-sortable]:hover { color: var(--link); }
table.rows thead th[data-sortable]:focus-visible { outline: 2px solid
       var(--link); outline-offset: -2px; }
/* A fixed box, and the space held as a margin rather than as a non-breaking
   space inside the content.  The three arrows are different widths and the
   busy ring that replaces them is different again; in a table that lays itself
   out from its content that is enough to move a column every time a reader
   sorts it, which was measured at 7.5 pixels before the box was pinned. */
table.rows thead th[data-sortable]::after { content: "\\2195";
       color: var(--quiet); font-size: 10px; display: inline-block;
       width: 8px; margin-left: 2px; text-align: center; }
table.rows thead th[aria-sort="ascending"]::after { content: "\\2191";
       color: var(--link); }
table.rows thead th[aria-sort="descending"]::after { content: "\\2193";
       color: var(--link); }
table.rows tbody tr:nth-child(even) { background: var(--stripe); }
table.sources { border-collapse: collapse; font-size: 13px; }
table.sources td { border: 1px solid var(--rule); padding: 4px 7px; }
/* The abbreviation table has no header row; the agreement page's two small
   tables do.  Those two are deliberately not ``table.rows``: the search box
   and the filters act on every ``table.rows`` on a page, and a page-wide
   filter narrowing on an attribute only the pair rows carry would empty a
   table that has nothing to do with it.  So they borrow these borders, and
   the header cell has to be styled to match -- which the abbreviation table
   never needed. */
table.sources th { border: 1px solid var(--rule); padding: 4px 7px;
       text-align: left; background: var(--head); }
.tag { font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
       font-size: 12px; color: var(--quiet); }
.agreed { color: var(--quiet); }
.ev { margin: 0 0 6px; }
.ev:last-child { margin-bottom: 0; }
a.open { color: var(--link); }
a.open.inexact { color: var(--quiet); font-style: italic; }
/* The local page, set apart from the publisher's address so that the two are
   not read as one link with two labels. */
a.here { color: var(--link); white-space: nowrap; }
a.here::before { content: "\\00b7\\00a0"; color: var(--quiet); }
.none { color: var(--quiet); }
/* Busy feedback, drawn while a control is doing something slow enough to look
   like nothing happening.  See :data:`BUSY`.  Drawn in ``currentColor``, so
   one rule serves a plain heading and the two colored export buttons alike.

   On a heading the ring takes the sort arrow's own slot rather than a slot of
   its own.  A spinner added beside the label widens the cell, and these
   headings are narrow and the table lays itself out from its content, so the
   whole table shifts under the pointer at the moment the reader is waiting to
   see it -- which was what the feedback was for.  Replacing the arrow costs a
   few pixels instead of sixteen.

   These come after the sorting rules on purpose: the selectors match them for
   specificity, so it is source order that decides, and that is also why the
   cursor is set here on the same three elements rather than once on the
   attribute.  A reader who has asked for less motion keeps the ring, the
   dimming and the cursor; only the rotation goes. */
@keyframes jrl-spin { to { transform: rotate(360deg); } }
[aria-busy="true"] { cursor: progress; }
table.rows thead th[aria-busy="true"] { cursor: progress; }
button[aria-busy="true"] { opacity: 0.8; }
button[aria-busy="true"]::before,
table.rows thead th[aria-busy="true"]::after {
       content: ""; display: inline-block; width: 8px; height: 8px;
       vertical-align: -1px; box-sizing: border-box;
       border: 2px solid currentColor; border-top-color: transparent;
       border-radius: 50%%; animation: jrl-spin 0.7s linear infinite; }
button[aria-busy="true"]::before { margin-right: 6px; }
/* Exactly the box the arrow already occupies, so the column does not move
   under the pointer at the moment the reader is waiting to watch it. */
table.rows thead th[aria-busy="true"]::after { margin-left: 2px;
       color: var(--link); }
@media (prefers-reduced-motion: reduce) {
  button[aria-busy="true"]::before,
  table.rows thead th[aria-busy="true"]::after { animation: none; }
}
""" % {"light": LIGHT, "dark": DARK}

#: The progress bar's rules, appended to :data:`STYLE` and included on their
#: own by the pages that write their own stylesheet (the review tool).  The
#: colors fall back to the light theme's for a page that defines none.
PROGRESS_STYLE = """
#jrl-progress { position: fixed; top: 0; left: 0; right: 0; z-index: 1000;
       display: flex; align-items: center; gap: 10px; padding: 6px 16px;
       background: var(--panel, #fbfbfa); color: var(--ink, #1a1a1a);
       border-bottom: 1px solid var(--rule, #d8d8d8); font-size: 13px; }
#jrl-progress[hidden] { display: none; }
#jrl-progress .jrl-track { flex: 0 0 180px; height: 6px; border-radius: 3px;
       background: var(--rule, #d8d8d8); overflow: hidden; }
#jrl-progress .jrl-fill { display: block; height: 100%; width: 0;
       background: var(--link, #0b4f9c); }
/* No fraction known: a stripe that travels.  A transform, so that it keeps
   moving while the page's script holds the thread. */
#jrl-progress:not([aria-valuenow]) .jrl-fill { width: 35%;
       animation: jrl-slide 1.1s ease-in-out infinite; }
@keyframes jrl-slide { from { transform: translateX(-100%); }
                       to { transform: translateX(300%); } }
@media (prefers-reduced-motion: reduce) {
  #jrl-progress:not([aria-valuenow]) .jrl-fill { animation: none;
       width: 100%; opacity: 0.5; }
}
"""
STYLE += PROGRESS_STYLE


#: The family frame: the title bar every exported page opens with, the
#: segmented Light | Auto | Dark switch, the toolbar buttons and the two
#: colored export buttons.  The look is the review tool's slate bar over the
#: source browser's compact toolbar.  Every page that carries :data:`STYLE`
#: gets it, and the pages that write their own stylesheet
#: (the source browser, the review tool, the scan viewer, the index) append it.
FRAME_STYLE = """
header.jrl-bar { background: var(--barbg); color: var(--barink);
       display: flex; align-items: center; justify-content: space-between;
       gap: 12px 20px; flex-wrap: wrap; padding: 10px 20px;
       box-shadow: 0 2px 6px rgba(0,0,0,.18); position: relative; z-index: 20; }
header.jrl-bar h1 { font-size: 18px; margin: 0; font-weight: 650;
       color: var(--barink); line-height: 1.3; }
header.jrl-bar h1 .tag { color: var(--barink); opacity: .75; font-size: 13px; }
header.jrl-bar .jrl-sub { font-size: 12px; opacity: .82; margin: 2px 0 0; color: var(--barink);
       max-width: 70em; }
header.jrl-bar .jrl-sub a { color: var(--barink); }
header.jrl-bar .jrl-sub .tag { color: var(--barink); opacity: .8; }
header.jrl-bar .jrl-tools { display: flex; align-items: center; gap: 8px 12px;
       flex-wrap: wrap; font-size: 12px; }
header.jrl-bar .jrl-tools label { color: var(--barink); opacity: .85; }
header.jrl-bar select { font: inherit; font-size: 12px; padding: 3px 6px;
       border-radius: 5px; border: 1px solid rgba(255,255,255,.35);
       background: transparent; color: var(--barink); }
header.jrl-bar select option { color: #1f2328; background: #fff; }
header.jrl-bar a.jrl-home { color: var(--barink); font-size: 12px; opacity: .85; }
/* Light | Auto | Dark: three radio buttons drawn as one segmented control.
   Native radios, so the arrow keys move between them and the checked one is
   announced, with no script needed to make that true. */
.jrl-seg { display: inline-flex; border: 1px solid rgba(255,255,255,.4);
       border-radius: 6px; overflow: hidden; vertical-align: middle; }
.jrl-seg label { position: relative; margin: 0; cursor: pointer; }
.jrl-seg input { position: absolute; opacity: 0; width: 1px; height: 1px;
       margin: 0; }
.jrl-seg span { display: inline-block; padding: 3px 10px; font-size: 12px;
       line-height: 17px; color: var(--barink); opacity: .85; }
.jrl-seg label + label span { border-left: 1px solid rgba(255,255,255,.3); }
.jrl-seg input:checked + span { background: var(--barink); color: var(--barbg);
       opacity: 1; font-weight: 600; }
.jrl-seg input:focus-visible + span { outline: 2px solid #ffd166;
       outline-offset: -2px; }
.jrl-seg-name { margin-right: 6px; }
.jrl-seg-wrap { display: inline-flex; align-items: center; }
/* Outside a title bar (a page without one) the switch takes page colors. */
.jrl-plain .jrl-seg { border-color: var(--rule); }
.jrl-plain .jrl-seg span { color: var(--ink); }
.jrl-plain .jrl-seg label + label span { border-left-color: var(--rule); }
.jrl-plain .jrl-seg input:checked + span { background: var(--ink);
       color: var(--page); }
button.jrl-btn, .jrl-btn { font: inherit; font-size: 13px; padding: 5px 11px;
       border: 1px solid var(--rule); border-radius: 5px; background: var(--card);
       color: var(--ink); cursor: pointer; }
button.jrl-btn:hover { background: var(--head); }
button.jrl-btn[aria-pressed="true"] { background: var(--accent);
       color: var(--accentink); border-color: var(--accent); }
button.jrl-btn[aria-pressed="mixed"] { border-style: dashed; }
/* The two exports, filled: white on both passes contrast in either theme. */
button.jrl-csv, button.jrl-xlsx { color: #fff; border-color: transparent;
       font-weight: 600; }
button.jrl-csv { background: #1f5fa8; }
button.jrl-csv:hover { background: #184c87; }
button.jrl-xlsx { background: #1e7b34; }
button.jrl-xlsx:hover { background: #17612a; }
.jrl-chip { display: inline-block; padding: 2px 9px; border-radius: 10px;
       background: var(--chip); color: var(--chipink); font-size: 12px;
       font-weight: 600; white-space: nowrap; }
"""


STYLE += FRAME_STYLE + """
/* The pages built on STYLE put their content straight in <body>.  The title bar spans the window and everything else keeps the
   body's usual margin. */
body { padding: 0 0 32px; max-width: none; background: var(--bg); }
body > :not(header):not(#jrl-progress):not(script):not(style) {
       margin-left: 24px; margin-right: 24px; }
body > header.jrl-bar + * { margin-top: 14px; }
.terms { background: var(--card); }
.controls { background: var(--bg); }
table.rows { background: var(--card); }
table.rows thead th { font-size: 11px; text-transform: uppercase;
       letter-spacing: .4px; color: var(--quiet); font-weight: 650; }
"""


#: The frame's own colors, for a page whose stylesheet defines the rest under
#: other names (the review tool, the scan viewer): the bar, the chips and the
#: two tints.  The same values as in :data:`LIGHT` and :data:`DARK`.
BAR_LIGHT = """
  --barbg:#2c3e50; --barink:#ffffff; --chip:#e9edf2; --chipink:#2c3e50;
  --agree:#dfe9f6; --agreeline:#4477aa; --differ:#fff3c4; --differline:#ccbb44;
  --accent:#2c3e50; --accentink:#ffffff;
"""
BAR_DARK = """
  --barbg:#0f2133; --barink:#e8eef5; --chip:#26303b; --chipink:#d6e2ee;
  --agree:#1d2c40; --agreeline:#6f9fd0; --differ:#3a3416; --differline:#ccbb44;
  --accent:#4a78a8; --accentink:#ffffff;
"""
FRAME_TOKENS = """
:root {%(light)s}
:root[data-theme="dark"] {%(dark)s}
@media (prefers-color-scheme: dark) { :root[data-theme="auto"] {%(dark)s} }
""" % {"light": BAR_LIGHT, "dark": BAR_DARK}


def theme_switch(lang: str = "") -> str:
    """The Light | Auto | Dark switch.  See :func:`export.i18n.theme_switch`."""
    return i18n.theme_switch(html.escape, lang or i18n.DEFAULT)


def header_bar(title_html: str, sub_html: str = "", translated: bool = True,
               extra: str = "") -> str:
    """The title bar: the page's name, a line under it, and the two switches.

    ``translated`` pages get the language selector; a page that is English
    only (the source browsers, the index) gets the theme switch alone, and
    still carries the language the reader chose on to the next page
    (:data:`HEAD_SCRIPT`), so a Croatian reader passing through it arrives
    on the next page in Croatian.
    """
    tools = (language_control() if translated
             else theme_switch())
    sub = f'<div class="jrl-sub">{sub_html}</div>' if sub_html else ""
    return (f'<header class="jrl-bar"><div class="jrl-title"><h1>{title_html}'
            f'</h1>{sub}</div><div class="jrl-tools">{extra}{tools}'
            f'</div></header>')


#: Run first thing on every page: the language and the theme the reader chose,
#: taken from the address (``?lang=hr&theme=dark``) before this browser's
#: storage, applied before anything is painted, and carried into every link
#: to another page of the export.  Pages opened from disk do not share
#: storage in every browser -- Firefox gives each file its own -- so a reader
#: who chose Croatian on one page would arrive on the next in English.
#: The address is the one thing every browser carries from page to page.
HEAD_SCRIPT = """
(function () {
  if (window.JRL_LANG) { return; }
  var LANGS = %(langs)s, THEMES = ["light", "auto", "dark"];
  var KEY = { lang: "jrl-lang", theme: "jrl-theme" };
  var DEFAULTS = { lang: "%(default)s", theme: "auto" };
  var store = function (k, v) { try { localStorage.setItem(k, v); } catch (e) {} };
  var read = function (k) { try { return localStorage.getItem(k); } catch (e) { return null; } };
  var params = null;
  try { params = new URLSearchParams(window.location.search); } catch (e) {}
  var state = {};
  var pick = function (name, valid) {
    var given = params ? params.get(name) : null;
    if (valid.indexOf(given) !== -1) { store(KEY[name], given); return given; }
    var kept = read(KEY[name]);
    return valid.indexOf(kept) !== -1 ? kept : DEFAULTS[name];
  };
  state.lang = pick("lang", LANGS);
  state.theme = pick("theme", THEMES);
  var root = document.documentElement;
  root.setAttribute("data-theme", state.theme);

  // The page's own address says what is in force, so a reload keeps it.
  var stamp = function () {
    try {
      var u = new URL(window.location.href), changed = false;
      ["lang", "theme"].forEach(function (n) {
        var here = u.searchParams.get(n);
        if (here === state[n]) { return; }
        if (here === null && state[n] === DEFAULTS[n]) { return; }
        u.searchParams.set(n, state[n]); changed = true;
      });
      if (changed) { window.history.replaceState(window.history.state, "", u.href); }
    } catch (e) { /* an address that cannot be rewritten is left alone */ }
  };
  var set = function (name, value) {
    if ((name === "lang" ? LANGS : THEMES).indexOf(value) === -1) { return; }
    if (name === "theme") { root.setAttribute("data-theme", value); }
    state[name] = value;
    store(KEY[name], value);
    stamp();
  };

  // A link to another page of the export takes the two choices with it.
  // Only links into the export itself: never an address on another site, and
  // never a download (a workbook or a CSV has no use for them).
  var carry = function (a) {
    var raw = a.getAttribute("href");
    if (!raw || raw.charAt(0) === "#" || /^(javascript|mailto|data|blob):/i.test(raw)) { return; }
    var u;
    try { u = new URL(raw, window.location.href); } catch (e) { return; }
    var here = window.location;
    if (u.protocol !== here.protocol) { return; }
    if (u.protocol !== "file:" && u.protocol !== "http:" && u.protocol !== "https:") { return; }
    if (u.protocol !== "file:" && u.host !== here.host) { return; }
    var last = u.pathname.split("/").pop();
    if (last && !/\\.html?$/i.test(last) && last.indexOf(".") !== -1) { return; }
    if (u.pathname === here.pathname) { return; }
    u.searchParams.set("lang", state.lang);
    u.searchParams.set("theme", state.theme);
    a.setAttribute("href", u.href);
  };
  var onLink = function (event) {
    var a = event.target && event.target.closest ? event.target.closest("a[href]") : null;
    if (a) { carry(a); }
  };
  ["click", "auxclick", "contextmenu", "keydown"].forEach(function (kind) {
    document.addEventListener(kind, onLink, true);
  });

  // A page that translates itself says so on the root element; what it
  // chose is then what is carried.  A page in English only (no language
  // selector) passes on what it was given.
  if (window.MutationObserver) {
    new MutationObserver(function () {
      var code = root.getAttribute("lang");
      if (document.getElementById("lang") && LANGS.indexOf(code) !== -1
          && code !== state.lang) { set("lang", code); }
      var theme = root.getAttribute("data-theme");
      if (THEMES.indexOf(theme) !== -1 && theme !== state.theme) { set("theme", theme); }
    }).observe(root, { attributes: true, attributeFilter: ["lang", "data-theme"] });
  }

  window.JRL_LANG = { get: function () { return state.lang; },
                      set: function (code) { set("lang", code); } };
  window.JRL_THEME = {
    get: function () { return state.theme; },
    set: function (value) { set("theme", value); },
    // The switch: its ``value`` reads and sets the checked radio, so a page
    // script written for a <select id="theme"> works unchanged.
    bind: function (box) {
      if (!box || box._jrl) { return; }
      box._jrl = true;
      var radios = box.querySelectorAll("input[type=radio]");
      Object.defineProperty(box, "value", {
        get: function () {
          for (var i = 0; i < radios.length; i++) { if (radios[i].checked) { return radios[i].value; } }
          return state.theme;
        },
        set: function (v) {
          for (var i = 0; i < radios.length; i++) { radios[i].checked = radios[i].value === v; }
        }
      });
      box.value = state.theme;
      box.addEventListener("change", function () { set("theme", box.value); });
    }
  };
  stamp();
})();
""" % {"langs": json.dumps(list(i18n.CODES)), "default": i18n.DEFAULT}


def head_script() -> str:
    """:data:`HEAD_SCRIPT` as an element, for the ``<head>`` of any page."""
    return "<script>" + HEAD_SCRIPT + "</script>"


def progress_bar() -> str:
    """The bar, shown, to be written first thing in a page's body.

    Visible from the moment it is parsed, so that a reader opening a page of
    tens of thousands of rows sees that the data is being prepared rather than
    a blank or half-drawn page; the page's script hides it when it is ready
    (:data:`PROGRESS`).  Its wording is picked from the reader's remembered
    language by a line of script right behind it, because the translations
    arrive only at the end of the page.
    """
    words = {code: i18n.t("busy_preparing", code) for code in i18n.CODES}
    return (
        head_script() + "\n"
        '<div id="jrl-progress" role="progressbar" aria-live="polite" '
        f'aria-label="{html.escape(words[i18n.DEFAULT], quote=True)}">'
        '<span class="jrl-track"><span class="jrl-fill"></span></span>'
        f'<span id="jrl-progress-text">{html.escape(words[i18n.DEFAULT])}</span>'
        '</div>\n<script>(function () { var w = '
        + json.dumps(words, ensure_ascii=False).replace("</", "<\\/")
        + '; try { var l = window.JRL_LANG ? window.JRL_LANG.get() : localStorage.getItem("jrl-lang"); if (w[l]) {'
        ' document.getElementById("jrl-progress-text").textContent = w[l];'
        ' document.getElementById("jrl-progress").setAttribute("aria-label", w[l]);'
        ' } } catch (e) { /* the default wording stays */ } })();</script>\n')


#: To be appended to :data:`STYLE` by a page that has no ``.controls`` bar.
#:
#: The sticky table header is held 57 pixels down, which is the height of that
#: bar, so that a header scrolling under it is not covered.  A page without one
#: gets the offset anyway: its header floats two rows into the table and leaves
#: its own row blank, which reads as a corrupt table rather than as a style bug
#: -- the index pages were built that way and it was only caught by looking.
#: The four pages that do have the bar want the default, so this is the
#: exception and not a parameter.
NO_TOOLBAR = ":root { --stick: 0; }\n"


# ------------------------------------------------------------------ script

#: ``window.BUSY(element, label, work)`` -- run ``work`` with ``element`` shown
#: as busy, and put it back afterward.  Included by every page that has a
#: control able to block for long enough to be mistaken for a control that did
#: nothing.  Measured, not guessed: on the largest browser the Excel button
#: takes about 2.9 seconds and the CSV button about 1.7, and a header click on
#: a 3,700-row page about 1.6.
#:
#: **The two frames are the whole trick.**  Scripting here is single-threaded,
#: so a busy state set on the line before the work is never painted: the
#: browser has no chance to draw between the assignment and the freeze, and the
#: reader sees a dead page and then a finished one.  So the work is deferred by
#: two ``requestAnimationFrame`` callbacks -- one to schedule, one that runs
#: after the frame carrying the busy state has actually been painted.
#:
#: **And two more on the way out.**  A reader who clicks again during the
#: freeze has that click queued; it is dispatched when the thread is free.
#: Restoring on a later frame means it is dispatched while the button is still
#: disabled, so it is swallowed instead of starting the same export twice.
#:
#: The width is pinned before the label is swapped, or a toolbar reflows under
#: the pointer.  A ``th`` cannot be disabled, so it gets the attribute and the
#: spinner only, and the re-entry guard does the rest.
BUSY = """
(function () {
  var restoreLater = function (put) {
    window.requestAnimationFrame(function () {
      window.requestAnimationFrame(put);
    });
  };

  window.BUSY = function (element, label, work) {
    if (!element || !window.requestAnimationFrame) { work(); return; }
    if (element.getAttribute("aria-busy") === "true") { return; }
    var button = element.tagName === "BUTTON";
    var was = null;
    if (button) {
      element.style.minWidth = element.offsetWidth + "px";
      was = element.innerHTML;
      element.disabled = true;
      if (label) { element.textContent = label; }
    }
    element.setAttribute("aria-busy", "true");

    var put = function () {
      element.removeAttribute("aria-busy");
      if (button) {
        element.disabled = false;
        element.innerHTML = was;
        element.style.minWidth = "";
      }
    };

    window.requestAnimationFrame(function () {
      window.requestAnimationFrame(function () {
        try {
          work();
        } finally {
          restoreLater(put);
        }
      });
    });
  };
})();
"""


#: ``window.JRL_PROGRESS`` and ``window.WORKING(key, work)`` -- the bar that
#: :func:`progress_bar` writes, driven.  ``show(key, fraction)`` shows it with
#: the phrase ``key`` of the page's language and, when the fraction of the work
#: done is known, a filled bar and a percentage; without one the stripe
#: travels.  ``WORKING`` is :data:`BUSY` for work with no single control to
#: mark (a change of language re-folding every row, a table redrawn whole): the
#: bar is shown, the work deferred two frames so that it is painted, and the
#: bar hidden afterward.  A page without the bar still runs the work.
PROGRESS = """
(function () {
  var bar = null, text = null, fill = null;
  var find = function () {
    if (!bar) {
      bar = document.getElementById("jrl-progress");
      text = document.getElementById("jrl-progress-text");
      fill = bar ? bar.querySelector(".jrl-fill") : null;
    }
    return bar;
  };
  var word = function (key) {
    try {
      var code = document.documentElement.getAttribute("lang");
      return window.I18N[code].ui[key] || null;
    } catch (e) { return null; }
  };
  window.JRL_PROGRESS = {
    show: function (key, fraction) {
      if (!find()) { return; }
      var phrase = (key && word(key)) || text.getAttribute("data-phrase")
                   || text.textContent;
      text.setAttribute("data-phrase", phrase);
      if (fraction === undefined || fraction === null) {
        bar.removeAttribute("aria-valuenow");
        fill.style.width = "";
        text.textContent = phrase;
      } else {
        var pct = Math.max(0, Math.min(100, Math.round(fraction * 100)));
        bar.setAttribute("aria-valuemin", "0");
        bar.setAttribute("aria-valuemax", "100");
        bar.setAttribute("aria-valuenow", String(pct));
        fill.style.width = pct + "%";
        text.textContent = phrase + " " + pct + "%";
      }
      bar.setAttribute("aria-label", phrase);
      bar.hidden = false;
    },
    hide: function () {
      if (find()) { bar.hidden = true; text.removeAttribute("data-phrase"); }
    }
  };
  window.WORKING = function (key, work) {
    if (!window.requestAnimationFrame || !find()) { work(); return; }
    window.JRL_PROGRESS.show(key);
    window.requestAnimationFrame(function () {
      window.requestAnimationFrame(function () {
        try { work(); } finally { window.JRL_PROGRESS.hide(); }
      });
    });
  };
})();
"""


#: Click a heading to sort by that column.  Self-contained on purpose: it is
#: appended to :data:`SCRIPT`, so every page with a toolbar gets it, and it is
#: also included on its own by :mod:`export.index_page`, which has no toolbar,
#: no translations and no search box.  It reads nothing but the table.
#:
#: **Three states, not two.** Ascending, descending, and then back to the order
#: the file was written in.  The third is the point: on several of these pages
#: the order the rows arrive in is itself a statement -- the agreement page
#: prints the analysis's own order and says in as many words that it is not a
#: ranking, and the index page lists a folder as it walks it -- so a sort that
#: could only be undone by reloading would take that reading away.
#:
#: **A column is numeric only if the whole column is.** One cell saying "not
#: computed" among forty percentages does not turn the column into text; but a
#: column of "1.6 MB" and "27 kB" is not numeric, and sorting it as text would
#: be silently wrong, which is why a cell may carry ``data-sort`` with the value
#: to compare on instead.
SORTABLE = """
(function () {
  var tables = Array.prototype.slice.call(
        document.querySelectorAll("table.rows"));

  // What a cell is compared on: what the page says to compare on, or failing
  // that what it shows.
  var valueOf = function (cell) {
    if (!cell) { return ""; }
    var given = cell.getAttribute("data-sort");
    return (given === null ? cell.textContent : given).trim();
  };

  // A number, or null.  The furniture this package prints round its numbers --
  // thousands separators, a percent sign, a real minus sign -- is taken off
  // first; anything left over that is not a number makes the cell text.
  var asNumber = function (text) {
    var bare = text.replace(/[\\s\\u00a0]/g, "").replace(/,/g, "")
                   .replace(/%$/, "").replace(/^\\u2212/, "-");
    if (!bare || !/^[-+]?([0-9]+(\\.[0-9]*)?|\\.[0-9]+)$/.test(bare)) {
      return null;
    }
    return parseFloat(bare);
  };

  var collator = null;
  try {
    // Sensitivity "base" so that a list of names in these sources does not
    // sort every diacritic away into a block of its own.
    collator = new Intl.Collator(undefined,
                 { sensitivity: "base", numeric: true });
  } catch (e) { /* fall back to < and > below */ }

  var compareText = function (a, b) {
    if (collator) { return collator.compare(a, b); }
    return a < b ? -1 : (a > b ? 1 : 0);
  };

  tables.forEach(function (table) {
    var head = table.tHead;
    var body = table.tBodies[0];
    if (!head || !head.rows.length || !body || body.rows.length < 2) { return; }
    var headings = head.rows[head.rows.length - 1].cells;
    // The order the file was written in, kept so that the third click can
    // restore it exactly.  Held as nodes, so it survives the rows being moved.
    var original = Array.prototype.slice.call(body.rows);
    var sortedBy = -1;
    var descending = false;

    var sort = function (index, down) {
      var keyed = original.map(function (row, at) {
        var text = valueOf(row.cells[index]);
        return { row: row, at: at, text: text, number: asNumber(text) };
      });
      // Numeric only if every cell that has anything in it is a number.
      var numeric = keyed.some(function (one) { return one.number !== null; })
        && keyed.every(function (one) {
             return one.text === "" || one.number !== null; });
      keyed.sort(function (a, b) {
        // Empty cells go last whichever way the column is sorted: a
        // descending sort that opened on a screenful of blanks would look
        // like a page that had lost its data.
        if ((a.text === "") !== (b.text === "")) { return a.text === "" ? 1 : -1; }
        var side = 0;
        if (a.text !== "") {
          side = numeric ? (a.number - b.number) : compareText(a.text, b.text);
          if (down) { side = -side; }
        }
        // The file's own order breaks every tie, so the sort is stable and
        // two readers sorting the same column see the same table.
        return side || (a.at - b.at);
      });
      var moving = document.createDocumentFragment();
      keyed.forEach(function (one) { moving.appendChild(one.row); });
      body.appendChild(moving);
    };

    var restore = function () {
      var moving = document.createDocumentFragment();
      original.forEach(function (row) { moving.appendChild(row); });
      body.appendChild(moving);
    };

    // Below this many rows the sort finishes inside a frame and busy feedback
    // would be a flicker rather than an answer.  Above it the wait is real:
    // 1.6 seconds on the 3,678-row pair page, because this moves the rows
    // themselves rather than redrawing from an array.
    var SLOW = 800;

    var clicked = function (index) {
      // Taken before the state below is touched.  A second click on the same
      // heading during the wait is swallowed by ``BUSY``, and if the state had
      // already moved the page would show an arrow for a sort that never ran.
      if (headings[index].getAttribute("aria-busy") === "true") { return; }
      var run;
      if (sortedBy !== index) {
        sortedBy = index; descending = false;
        run = function () { sort(index, false); };
      } else if (!descending) {
        descending = true;
        run = function () { sort(index, true); };
      } else {
        sortedBy = -1; descending = false;
        run = restore;
      }
      var whole = function () {
        run();
        for (var i = 0; i < headings.length; i++) {
          if (i === sortedBy) {
            headings[i].setAttribute(
              "aria-sort", descending ? "descending" : "ascending");
          } else {
            headings[i].removeAttribute("aria-sort");
          }
        }
      };
      if (original.length >= SLOW && window.BUSY) {
        window.BUSY(headings[index], null, whole);
      } else {
        whole();
      }
    };

    Array.prototype.forEach.call(headings, function (cell, index) {
      if (cell.colSpan > 1) { return; }
      cell.setAttribute("data-sortable", "");
      cell.setAttribute("tabindex", "0");
      cell.addEventListener("click", function () { clicked(index); });
      cell.addEventListener("keydown", function (event) {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          clicked(index);
        }
      });
    });
  });
})();
"""


#: The search box, the language switch and the theme switch.  Everything the
#: page does is hide rows, reorder them and change words: no editing, no
#: request to anywhere.  The row's text is read once and cached, because
#: reading it per keystroke on a few thousand rows is what makes a page like
#: this feel broken -- and the cache is rebuilt when the language changes,
#: because otherwise a reader who switched to Croatian would still be
#: searching the English.  :data:`SORTABLE` is appended at the end.
SCRIPT = """
(function () {
  // I18N is written into the page above this script.
  // Every row of every table on the page, and the tables separately, because
  // a page may carry more than one -- a pair page has the pairs, the pairs the
  // rule declined, and the review zone -- and a reader filtering such a page
  // needs to see how many of each is left, not only how many altogether.
  var tables = Array.prototype.slice.call(
        document.querySelectorAll("table.rows"));
  var groups = tables.map(function (table) {
    return {
      rows: Array.prototype.slice.call(table.querySelectorAll("tbody tr")),
      tally: document.getElementById(table.getAttribute("data-tally") || "")
    };
  });
  var rows = [];
  for (var g = 0; g < groups.length; g++) {
    rows = rows.concat(groups[g].rows);
  }
  var box = document.getElementById("q");
  var count = document.getElementById("count");
  var root = document.documentElement;
  var lang = "%(default)s";

  // Which phrase counts the rows, and which names the page.  A page that says
  // nothing uses the case page's, which is what every page said before there
  // was more than one kind.
  var countKey = count.getAttribute("data-count-key") || "count_shown";
  var titleKey = root.getAttribute("data-title-key") || "title";

  var fold = function (s) { return s.toLowerCase(); };
  try {
    // Diacritics folded so that "Duro" finds "\u0110uro"; guarded because the
    // property escape is newer than some browsers still in use, and a syntax
    // error here would take the whole search with it.
    // This is a Python string, so the pattern below needs its backslashes
    // doubled; with one, the browser would get "p{Diacritic}", the RegExp
    // would throw, the catch would keep plain lower-casing, and "Jovanovic"
    // would not find "Jovanović".  The check tests the fold itself, not only
    // its length.
    // Đ has no decomposition and is mapped by hand, as export/grid.js does.
    var probe = new RegExp("\\\\p{Diacritic}", "gu");
    if ("\u010cur\u0111a".normalize("NFD").replace(probe, "") === "Curđa") {
      fold = function (s) {
        return s.normalize("NFD").replace(probe, "").toLowerCase()
                .replace(/\u0111/g, "d");
      };
    }
  } catch (e) { /* keep the plain lower-casing */ }

  // Preferences, and nothing else, are kept in this browser.  Wrapped because
  // a browser with storage disabled must still show the page.
  var remember = function (key, value) {
    try { localStorage.setItem(key, value); } catch (e) { /* no matter */ }
  };
  var recall = function (key) {
    try { return localStorage.getItem(key); } catch (e) { return null; }
  };

  var fill = function (attr, pick) {
    var nodes = document.querySelectorAll("[" + attr + "]");
    for (var i = 0; i < nodes.length; i++) {
      var text = pick(nodes[i].getAttribute(attr), nodes[i]);
      if (text !== null && text !== undefined) { nodes[i].innerHTML = text; }
    }
  };

  // One fixed phrase, built from the fact rather than translated from the
  // English: the phrase key, the place exactly as the source prints it, and
  // the list's own asterisk.
  var says = function (bundle, node) {
    var phrase = bundle.phrases[node.getAttribute("data-k")];
    if (phrase === undefined) { return null; }
    var text = phrase.replace("{place}", node.getAttribute("data-p") || "");
    if (node.hasAttribute("data-m")) {
      text += bundle.phrases.list_camp_marked;
    }
    return text;
  };

  var linkLabel = function (bundle, key, rawArgs) {
    var text = (bundle.links || {})[key];
    if (text === undefined) { return null; }
    var args = {};
    try { args = JSON.parse(rawArgs || "{}"); } catch (e) { return null; }
    if (args.column !== undefined) {
      args.column = (bundle.link_columns || {})[args.column] || args.column;
    }
    return text.replace(/\\{(\\w+)\\}/g, function (m, name) {
      return args[name] !== undefined ? args[name] : m;
    });
  };

  var fieldList = function (bundle, raw) {
    if (!raw) { return ""; }
    return raw.split(",").map(function (f) {
      return bundle.fields[f] || f.replace(/_/g, " ");
    }).join(", ");
  };

  var esc = function (s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
                    .replace(/>/g, "&gt;");
  };

  // The language code is passed to toLocaleString so that a count follows the
  // language being read and not the one the browser happens to be set to:
  // three of the four group thousands with a full stop, and "65,530" shown to
  // a German reader reads as a decimal.
  var tally = function (node, key, shown, total) {
    node.textContent = I18N[lang].ui[key]
      .replace("{shown}", shown.toLocaleString(lang))
      .replace("{total}", total.toLocaleString(lang));
  };

  // How one row is tested against the query.  Almost every page here holds
  // rows of what its sources printed, so the folded query being somewhere in
  // the folded row is the right test and the only one.  A page whose rows are
  // not that may set window.ROWMATCH before this script runs; the person
  // browser's contents page does, because its rows are named by comparison
  // keys, which are not what a reader types.  It is given the row, the folded
  // query and the query as typed, and answers whether to keep the row.
  var matches = window.ROWMATCH || function (row, q) {
    return row._t.indexOf(q) !== -1;
  };

  // Filters that narrow by a property of the row rather than by its text.  A
  // page declares one as a <select class="rowfilter" data-attr="data-fx">,
  // and writes that attribute on every <tr>; an option whose value is empty
  // is the one that filters nothing.  Two readings of an option's value: by
  // default the row's attribute must be one of the comma-separated
  // alternatives it lists, and under data-mode="has" the attribute is a
  // string the value must appear in.  The attribute names are the page's and
  // are deliberately not the data-rel and data-kind the translator fills in:
  // that one rewrites innerHTML, and a row carrying one would have its whole
  // contents replaced by a phrase.
  var filters = Array.prototype.slice.call(
        document.querySelectorAll("select.rowfilter"));
  var passes = function (row) {
    for (var f = 0; f < filters.length; f++) {
      var want = filters[f].value;
      if (!want) { continue; }
      var have = row.getAttribute(filters[f].getAttribute("data-attr")) || "";
      if (filters[f].getAttribute("data-mode") === "has") {
        if (have.indexOf(want) === -1) { return false; }
      } else if (want.split(",").indexOf(have) === -1) {
        return false;
      }
    }
    return true;
  };

  // What the controls said when the rows were last filtered, so that a
  // control the browser has put back without telling anyone can be noticed.
  var controls = function () {
    var state = [box.value];
    for (var f = 0; f < filters.length; f++) { state.push(filters[f].value); }
    return state.join("\u0001");
  };
  var applied = null;

  // A page larger than this is filtered a slice per frame, with the progress
  // bar showing how far it has got; a smaller one at once, so that it does
  // not flash a bar for a few milliseconds of work.  A newer run supersedes
  // an older one still in progress (``generation``), so typing never leaves
  // a queue of stale passes behind it.
  var SLICE = 4000;
  var generation = 0;

  var run = function () {
    applied = controls();
    var raw = box.value.trim();
    var q = fold(raw);
    var mine = ++generation;
    var sliced = rows.length > SLICE && !!window.requestAnimationFrame;
    var g = 0, i = 0, here = 0, shown = 0, done = 0;
    var step = function () {
      if (mine !== generation) { return; }
      var budget = sliced ? SLICE : Infinity;
      while (g < groups.length && budget > 0) {
        var group = groups[g];
        if (!group.want || group.want.length !== group.rows.length) {
          group.want = new Uint8Array(group.rows.length);
        }
        while (i < group.rows.length && budget > 0) {
          var hit = passes(group.rows[i]) && (!q || matches(group.rows[i], q, raw));
          group.want[i] = hit ? 1 : 0;       // decided now, applied below
          if (hit) { here++; }
          i++; done++; budget--;
        }
        if (i >= group.rows.length) {
          if (group.tally) {
            tally(group.tally,
                  group.tally.getAttribute("data-count-key") || countKey,
                  here, group.rows.length);
          }
          shown += here; here = 0; i = 0; g++;
        }
      }
      if (g < groups.length) {
        // The first pass, at start-up, is the page being prepared.
        window.JRL_PROGRESS.show(mine === 1 ? "busy_preparing" : "busy_filtering",
                                 done / rows.length);
        window.requestAnimationFrame(step);
        return;
      }
      apply();
      tally(count, countKey, shown, rows.length);
      if (sliced) { window.JRL_PROGRESS.hide(); }
    };
    step();
  };

  // Show and hide the rows the pass decided on, all at once, with each table
  // body taken out of the document while it changes.  Hiding rows one by one
  // in a laid-out table made Firefox re-lay the table out for each, which grew
  // roughly with the square of the rows changed -- about 45 seconds for 9,000
  // on a pair page, against about 1 in Chrome (measured).  Only a
  // row whose state changes is touched, and a body with no change is left in
  // place.
  var apply = function () {
    for (var g = 0; g < groups.length; g++) {
      var group = groups[g];
      if (!group.want) { continue; }
      var changed = [];
      for (var i = 0; i < group.rows.length; i++) {
        var wanted = group.want[i] === 1;
        if (group.rows[i]._shown !== wanted) { changed.push(i); }
      }
      if (!changed.length) { continue; }
      var bodies = [];
      for (var c = 0; c < changed.length; c++) {
        var body = group.rows[changed[c]].parentNode;
        if (body && bodies.indexOf(body) === -1) { bodies.push(body); }
      }
      var spots = bodies.map(function (body) {
        var spot = { body: body, parent: body.parentNode, next: body.nextSibling };
        if (spot.parent) { spot.parent.removeChild(body); }
        return spot;
      });
      for (var k = 0; k < changed.length; k++) {
        var row = group.rows[changed[k]];
        var show = group.want[changed[k]] === 1;
        row.style.display = show ? "" : "none";
        row._shown = show;
      }
      for (var b = 0; b < spots.length; b++) {
        if (spots[b].parent) { spots[b].parent.insertBefore(spots[b].body, spots[b].next); }
      }
    }
  };

  var reindex = function () {
    for (var i = 0; i < rows.length; i++) {
      rows[i]._t = fold(rows[i].textContent);
    }
  };

  var applyLang = function (code) {
    if (!I18N[code]) { return; }
    lang = code;
    var bundle = I18N[code];
    root.setAttribute("lang", code);
    document.title = bundle.ui[titleKey];
    // The wordings are this package's own and carry the little markup they
    // need, so they go in as HTML.  Everything taken from a source goes
    // through esc() below.
    fill("data-i18n", function (key) { return bundle.ui[key]; });
    fill("data-col", function (key) { return esc(bundle.columns[key] || key); });
    // A record column's heading, on a pair page or in the person browser.
    // Both show the same ten fields of one record, so both read from
    // pair_columns; the browser's own four headings are in person_columns and
    // are looked up after them, the two tables sharing no key.  Where the
    // column belongs to a named side, the source abbreviation follows in
    // brackets exactly as the workbook writes it -- untranslated, because it
    // stands for a title and a title is not ours to render.
    fill("data-paircol", function (key, node) {
      var heading = esc((bundle.pair_columns || {})[key]
                     || (bundle.person_columns || {})[key] || key);
      var source = node.getAttribute("data-source");
      return source ? heading + " (" + esc(source) + ")" : heading;
    });
    // A phrase with a count in it: the person browser's account of what else
    // the corpus holds under a name.  The count is a number this page states
    // and is grouped the way the language being read groups numbers.
    fill("data-counted", function (key, node) {
      var text = bundle.ui[key];
      if (text === undefined) { return null; }
      return text.replace("{count}",
        Number(node.getAttribute("data-count") || 0).toLocaleString(lang));
    });
    fill("data-kind", function (key) {
      return esc((bundle.place_kind || {})[key] || key);
    });
    fill("data-label", function (key) {
      return esc(bundle.labels[key] || key);
    });
    fill("data-rel", function (key) {
      return esc(bundle.relations ? (bundle.relations[key] || key) : key);
    });
    fill("data-fields", function (raw, node) {
      var list = esc(fieldList(bundle, raw));
      return node.className === "agreed"
        ? esc(bundle.ui.agreed_on).replace("{fields}", list) : list;
    });
    // A chrome phrase that names the linkage's two sources by their tags,
    // which are carried on the element and never translated.
    fill("data-i18n-sides", function (key, node) {
      var text = bundle.ui[key];
      if (text === undefined) { return null; }
      var sides = (node.getAttribute("data-sides") || "|").split("|");
      return esc(text).replace("{left}", esc(sides[0]))
                      .replace("{right}", esc(sides[1]));
    });
    // Each field only one record states, and which record: "L" and "R" are
    // the principal linkage's two sides, "*" an initial, and anything else
    // the tag of the source that states it (pairbook.one_sided_parts).
    fill("data-one", function (raw) {
      return esc(raw.split(",").map(function (part) {
        var cut = part.lastIndexOf(":");
        var field = part.slice(0, cut), code = part.slice(cut + 1);
        var name = bundle.fields[field] || field.replace(/_/g, " ");
        var key = { L: "one_sided_list", R: "one_sided_register",
                    "*": "one_sided_initial" }[code] || "one_sided_source";
        return bundle.ui[key].replace("{field}", name)
                             .replace("{source}", code);
      }).join("; "));
    });
    // What an address opens: the frame words in this language, every
    // argument exactly as the source has it (sourcelink.LABELS).
    fill("data-lk", function (key, node) {
      return esc(linkLabel(bundle, key, node.getAttribute("data-la")));
    });
    var spans = document.querySelectorAll("span.says");
    for (var i = 0; i < spans.length; i++) {
      var text = says(bundle, spans[i]);
      if (text !== null) { spans[i].textContent = text; }
    }
    var blocks = document.querySelectorAll(".lang-block");
    for (var j = 0; j < blocks.length; j++) {
      blocks[j].className = "lang-block"
        + (blocks[j].getAttribute("data-lang") === code ? " on" : "");
    }
    box.setAttribute("placeholder", bundle.ui.search_all_placeholder);
    reindex();
    run();
    remember("jrl-lang", code);
  };

  var applyTheme = function (choice) {
    root.setAttribute("data-theme", choice);
    remember("jrl-theme", choice);
  };

  var langBox = document.getElementById("lang");
  var themeBox = document.getElementById("theme");
  langBox.addEventListener("change", function () {
    // Re-folding every row for the new language is the slow part.
    window.WORKING("busy_working", function () { applyLang(langBox.value); });
  });
  themeBox.addEventListener("change", function () {
    applyTheme(themeBox.value);
  });
  box.addEventListener("input", run);
  // Not remembered between visits, unlike the language and the theme.  A page
  // that opens already filtered, silently, because of something the reader
  // chose last week is a page that appears to be missing rows.
  for (var f = 0; f < filters.length; f++) {
    filters[f].addEventListener("change", run);
  }

  // How far down a table header must stick to clear the toolbar.  The CSS
  // guesses 57px, which was right when the bar held one line; a page with a
  // row of filters under the search box is taller than that, and a header
  // scrolling under the bar hides the column names exactly when a reader
  // filtering the page needs them.  Measured rather than guessed, and
  // remeasured on resize because the filters wrap on a narrow window.
  var bar = document.querySelector(".controls");
  var stick = function () {
    if (bar) { root.style.setProperty("--stick", bar.offsetHeight + "px"); }
  };
  window.addEventListener("resize", stick);

  var wanted = window.JRL_LANG ? window.JRL_LANG.get() : recall("jrl-lang");
  langBox.value = (wanted && I18N[wanted]) ? wanted : "%(default)s";
  var theme = window.JRL_THEME ? window.JRL_THEME.get() : recall("jrl-theme");
  themeBox.value = (theme === "light" || theme === "dark") ? theme : "auto";
  applyTheme(themeBox.value);
  applyLang(langBox.value);
  stick();

  // A browser that reloads the page, or brings it back from its cache, puts
  // the controls back as the reader left them -- but after this script has
  // run, and without an input or change event.  The rows were filtered by
  // the controls as they were when the script ran, so the page would show
  // every row under a filter that says otherwise.  So the controls are read
  // again at each point where the browser may have restored them, and the
  // rows filtered again whenever they differ from what was applied.  The
  // language and theme boxes are put back to what is actually in force.
  var sync = function () {
    if (langBox.value !== lang) { langBox.value = lang; }
    var theme = root.getAttribute("data-theme");
    if (themeBox.value !== theme) { themeBox.value = theme; }
    if (controls() !== applied) { run(); }
  };
  document.addEventListener("DOMContentLoaded", sync);
  window.addEventListener("load", sync);
  window.addEventListener("pageshow", sync);
  window.setTimeout(sync, 0);
  // The page is ready: the bar written at the top of it goes, unless a
  // filter pass that restoration started is still showing its own.
  if (generation === 0 || rows.length <= SLICE) { window.JRL_PROGRESS.hide(); }
})();
""" % {"default": i18n.DEFAULT} + BUSY + SORTABLE
SCRIPT = PROGRESS + SCRIPT


def reproducible_workbook(xlsxwriter_module, path: str, options: dict):
    """An ``xlsxwriter.Workbook`` whose bytes depend only on what is written.

    xlsxwriter stamps the current time into ``docProps/core.xml``, so two
    workbooks written from the same rows would differ, and no gate could tell
    a changed workbook from a re-written one (every other export file is
    byte-identical across a rebuild).  The creation date is pinned to
    ``SOURCE_DATE_EPOCH`` when that is set (the reproducible-builds convention) and otherwise to 1980-01-01, the zip
    format's own "no date", which reads as not recorded rather than as a date.
    """
    epoch = _os.environ.get("SOURCE_DATE_EPOCH")
    created = (_datetime.datetime.fromtimestamp(int(epoch), _datetime.timezone.utc)
               .replace(tzinfo=None) if epoch and epoch.isdigit()
               else _datetime.datetime(1980, 1, 1))
    workbook = xlsxwriter_module.Workbook(path, options)
    workbook.set_properties({"created": created})
    return workbook
