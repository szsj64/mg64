# -*- coding: utf-8 -*-
"""The table pages' engine: rows as compact data, drawn a page at a time.

Used by :mod:`export.pair_page` (one page per linkage) and
:mod:`export.html_workbook` (the case page).  Written as a ``<tr>`` per row,
the largest of those, ``jms__mg64.html``, ran to 136 megabytes and took more
than thirty seconds to open in Chrome; nearly all of it was the browser
building and laying out a table of 50,301 rows nobody could see at once.  Here the rows are a JSON block, every cell a compact value (a string,
or a short tagged array for an address, a fixed phrase or a list of field
names), with any column that repeats itself interned once.  The script in
``grid.js`` filters, searches and sorts over every row and draws only the page
being read.

What a cell value is
--------------------
A plain string is a value as its source printed it: escaped, line breaks kept,
web addresses made links -- what :func:`export.htmlkit.text_cell` did.  The
tagged forms stand for what the old pages wrote as markup with a ``data-``
attribute for the browser to translate, and the script draws the same markup:

``["L", url, label key, label args, English description, exact, here]``
    an address (:func:`export.htmlkit.link_cell`);
``["N", key]``  a fixed phrase such as "no address published";
``["S", key, place, marked]``  what a document states (``says_span``);
``["K", kind]``  at the Jasenovac sites or not;
``["R", phrase]``  the death-place relation;
``["F", "a,b"]`` / ``["FA", "a,b"]``  a list of fields, bare or "agreed on";
``["O", "field:side,..."]``  the fields only one record states;
``["Y"]``  yes;  ``["B", label]``  an identification label;
``["V", [[tag, value, ...], ...]]``  one line per independent record.

Nothing is dropped: every column the old page printed is in the data, and a
reader can hide columns but never lose one.  The export buttons write the rows
the filters leave, in the columns shown.
"""

from __future__ import annotations

import html
import json
import os
import re
from typing import Dict, List, Optional, Sequence, Tuple

from export import htmlkit, i18n
from export.sourcelink import Link

HERE = os.path.dirname(os.path.abspath(__file__))

with open(os.path.join(HERE, "grid.js"), encoding="utf8") as _handle:
    #: The engine.  :data:`SCRIPT` is what a page includes: the progress bar's
    #: driver and the busy helper first, which the engine calls.
    ENGINE = _handle.read()

with open(os.path.join(HERE, "xlsx.js"), encoding="utf8") as _handle:
    #: The .xlsx and CSV writers (``window.JRL_XLSX``), shared by every page
    #: that exports rows.
    XLSX_SCRIPT = _handle.read()

SCRIPT = htmlkit.PROGRESS + htmlkit.BUSY + XLSX_SCRIPT + ENGINE

#: Page sizes offered; the first page shows :data:`DEFAULT_SIZE` rows.
#: Rows per page; 0 is every row on one page, drawn in slices with a
#: progress bar.
SIZES = (50, 100, 250, 500, 0)
DEFAULT_SIZE = 100


# ----------------------------------------------------------------- values

def text(value: object) -> str:
    """A value as printed, as a string ("" for nothing)."""
    if value is None:
        return ""
    return str(value)


def link(link_: Optional[Link], here: str = "") -> object:
    """An address, or the phrase saying there is none."""
    if link_ is None:
        return ["N", "no_address"]
    return ["L", link_.url, link_.label_key or "",
            dict(link_.label_args) if link_.label_key else 0,
            link_.opens, 1 if link_.exact else 0, here or ""]


def says(parts) -> object:
    key, place, marked = parts
    return ["S", key, place or "", 1 if marked else 0]


def fields(names: Sequence[str], agreed: bool = False) -> object:
    raw = ",".join(names)
    if agreed:
        return ["FA", raw]
    return ["F", raw] if raw else ""


# ---------------------------------------------------------------- columns

class Column:
    """One column of the data.

    ``id`` is stable across builds and languages (it is what a reader's hidden
    columns are remembered by).  ``th`` is the heading cell's translating
    attributes and English text; ``group`` the toggle it belongs to (``row``
    is never hidden).  A column with ``attr`` set is not shown at all: it is a
    value the filters read, written under that name (``frel``, ``fblank`` ...).
    """

    def __init__(self, id_: str, group: str = "", th_attrs: str = "",
                 heading: str = "", attr: str = ""):
        self.id = id_
        self.group = group
        self.th_attrs = th_attrs
        self.heading = heading
        self.attr = attr


def encode(columns: Sequence[Column],
           tables: Sequence[Tuple[str, Sequence[Sequence[object]]]]
           ) -> Dict[str, object]:
    """The columns and every table's rows, with repetitive columns interned.

    A column is interned when it has at most half as many distinct values as
    rows: the six relation phrases on fifty thousand rows become six strings
    and fifty thousand small integers.  The dictionary is shared by every
    table on the page, so the near misses reuse the pairs' strings.
    """
    total = sum(len(rows) for _id, rows in tables)
    dicts: Dict[int, List[object]] = {}
    for c in range(len(columns)):
        seen: Dict[str, int] = {}
        values: List[object] = []
        for _id, rows in tables:
            for row in rows:
                key = json.dumps(row[c], ensure_ascii=False, sort_keys=True)
                if key not in seen:
                    seen[key] = len(values)
                    values.append(row[c])
                    if total > 40 and len(values) * 2 > total:
                        break
            if total > 40 and len(values) * 2 > total:
                break
        if total > 40 and len(values) * 2 <= total:
            dicts[c] = values
    index = {c: {json.dumps(v, ensure_ascii=False, sort_keys=True): i
                 for i, v in enumerate(values)} for c, values in dicts.items()}
    out_tables = []
    for table_id, rows in tables:
        encoded = []
        for row in rows:
            encoded.append([
                index[c][json.dumps(v, ensure_ascii=False, sort_keys=True)]
                if c in index else v for c, v in enumerate(row)])
        out_tables.append({"id": table_id, "rows": encoded})
    cols = []
    for col in columns:
        entry = {"i": col.id, "g": col.group}
        if col.attr:
            entry["a"] = col.attr
        cols.append(entry)
    return {"cols": cols, "dict": {str(c): v for c, v in dicts.items()},
            "tables": out_tables}


def payload_html(data: Dict[str, object]) -> str:
    """The data block.  Every ``<`` is escaped, so nothing in a value can end
    the element that carries it."""
    text_ = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return ('<script type="application/json" id="grid-data">'
            + text_.replace("<", "\\u003c") + "</script>")


_PAYLOAD = re.compile(
    r'<script type="application/json" id="grid-data">(.*?)</script>', re.S)


def read_payload(page: str) -> Dict[str, object]:
    """The data block of a written page, decoded; for tests and audits."""
    found = _PAYLOAD.search(page)
    if not found:
        raise ValueError("no grid data on this page")
    return json.loads(found.group(1))


def decoded_rows(data: Dict[str, object], table_id: str) -> List[List[object]]:
    """One table's rows with every interned value put back."""
    dicts = {int(c): values for c, values in data.get("dict", {}).items()}
    for table in data["tables"]:
        if table["id"] == table_id:
            return [[dicts[c][v] if c in dicts else v
                     for c, v in enumerate(row)] for row in table["rows"]]
    raise KeyError(table_id)


def plain(value: object) -> str:
    """A cell value as its English text, the way the old page printed it.

    For tests that compare a page with its workbook: a string is itself, a
    phrase is its English, an address is what it opens."""
    if value in ("", None):
        return ""
    if isinstance(value, str):
        return value
    tag = value[0]
    if tag == "L":
        return value[4]
    if tag == "N":
        return i18n.t(value[1])
    if tag == "R":
        return value[1]
    return json.dumps(value, ensure_ascii=False)


# ------------------------------------------------------------------ chrome

def headings(columns: Sequence[Column], with_filters: bool = True) -> str:
    """The table view's header: one row of headings, one of filter boxes."""
    cells, boxes = [], []
    for c, col in enumerate(columns):
        if col.attr:
            continue
        cells.append(f'<th class="c{c}" data-c="{c}" tabindex="0" '
                     f'data-sortable=""{col.th_attrs}>'
                     f'{html.escape(col.heading)}</th>')
        boxes.append(f'<td class="c{c}"><input class="colfilter" type="search" '
                     f'autocomplete="off" id="cf-{c}" data-c="{c}" '
                     f'placeholder="{html.escape(i18n.t("grid_filter_placeholder"), quote=True)}" '
                     f'title="{html.escape(i18n.t("grid_filter_help"), quote=True)}" '
                     f'aria-label="{html.escape(col.heading, quote=True)}"></td>')
    head = "<tr>" + "".join(cells) + "</tr>"
    if with_filters:
        head += '<tr class="fbox">' + "".join(boxes) + "</tr>"
    return head


def section(table_id: str, heading_key: str, empty_key: str, rows: int,
            columns: Sequence[Column], desc_key: str = "") -> str:
    """One table: its heading, its running count, both views and a pager.

    An empty table is a sentence saying so, never left out: an absent review
    zone and an empty one are different things.
    """
    head = (f'<h2 id="{table_id}"><span data-i18n="{heading_key}">'
            f'{html.escape(i18n.t(heading_key))}</span>')
    if not rows:
        return (f'<section class="card" id="sec-{table_id}-none">{head}</h2>\n'
                f'<p class="none" data-i18n="{empty_key}">'
                f'{html.escape(i18n.t(empty_key))}</p></section>')
    head += f'<span class="tally" id="tally-{table_id}"></span></h2>'
    if desc_key:
        head += (f'\n<p class="tdesc" data-i18n="{desc_key}">'
                 f'{html.escape(i18n.t(desc_key))}</p>')
    return (f'<section class="card" id="sec-{table_id}">{head}\n'
            f'<div class="scroll gridwrap">'
            f'<table class="rows grid" data-tally="tally-{table_id}">'
            f'<thead>{headings(columns)}</thead><tbody></tbody></table></div>\n'
            f'<div class="scroll cmpwrap" hidden><table class="cmp">'
            f'<thead></thead></table></div>\n'
            f'<nav class="pager" aria-label="{html.escape(i18n.t("grid_rows_per_page"), quote=True)}">'
            f'</nav></section>')


def control(label_key: str, inner: str, for_id: str = "") -> str:
    """A small upper-case label over a control, as the toolbar sets them."""
    target = f' for="{for_id}"' if for_id else ""
    return (f'<div class="ctl"><label{target} data-i18n="{label_key}">'
            f'{html.escape(i18n.t(label_key))}</label>{inner}</div>')


def optional_tables_control() -> str:
    """The checkbox that brings the declined pairs onto the page; off by
    default."""
    return ('<div class="ctl optbox"><label><input type="checkbox" id="show-declined"> '
            f'<span data-i18n="grid_show_declined">{html.escape(i18n.t("grid_show_declined"))}'
            '</span></label></div>')


def wrap_filter(select_html: str) -> str:
    """:func:`export.htmlkit.filter_select`'s label and select as one control."""
    return f'<div class="ctl">{select_html}</div>'


def tolerance_control() -> str:
    """The birth-year tolerance, as a prominent selector over the ``ftol`` mask.

    It narrows to the published pairs the linkage *also* forms at the chosen
    width.  It cannot add a pair: one that only a wider window would form is not
    in this build.  The wording says so.  ±0 is every published pair.
    """
    from export import variants
    # Each row carries the tolerances at which it forms (``ftol``); a pair the
    # linkage did not form carries every tolerance, so the selector leaves
    # it alone.  The published setting is a value like any other, so that the
    # pairs formed only at a wider one are hidden until it is chosen.
    options = [f'<option value="{variants.BASE_TOLERANCE}" data-i18n="grid_tolerance_base">'
               f'{html.escape(i18n.t("grid_tolerance_base"))}</option>']
    for width in variants.TOLERANCES:
        if width == variants.BASE_TOLERANCE:
            continue
        options.append(
            f'<option value="{width}" data-i18n-n="{width}">'
            f'{html.escape(i18n.t("grid_tolerance_n").replace("{n}", str(width)))}'
            f'</option>')
    return (f'<div class="tolerance"><label for="f-ftolw" data-i18n="grid_tolerance">'
            f'{html.escape(i18n.t("grid_tolerance"))}</label>'
            f'<select class="rowfilter" id="f-ftolw" data-attr="data-ftol" '
            f'data-mode=has>{"".join(options)}</select>'
            f'<span class="quiet" data-i18n="grid_tolerance_note">'
            f'{html.escape(i18n.t("grid_tolerance_note"))}</span></div>')


def view_switch() -> str:
    return ('<div class="ctl"><span class="lbl" data-i18n="grid_view">'
            f'{html.escape(i18n.t("grid_view"))}</span><span class="seg2" role="group">'
            '<button type="button" class="jrl-btn" data-view="compare" '
            f'aria-pressed="true" data-i18n="grid_view_compare">'
            f'{html.escape(i18n.t("grid_view_compare"))}</button>'
            '<button type="button" class="jrl-btn" data-view="table" '
            f'aria-pressed="false" data-i18n="grid_view_table">'
            f'{html.escape(i18n.t("grid_view_table"))}</button></span></div>')


def tint_control() -> str:
    options = "".join(
        f'<option value="{value}" data-i18n="{key}">{html.escape(i18n.t(key))}'
        f'</option>' for value, key in (("", "grid_tint_off"),
                                        ("death", "grid_tint_death"),
                                        ("all", "grid_tint_all")))
    legend = ('<span class="legend"><span class="sw sa"></span>'
              f'<span data-i18n="grid_legend_same">{html.escape(i18n.t("grid_legend_same"))}</span>'
              '<span class="sw sd"></span>'
              f'<span data-i18n="grid_legend_differ">{html.escape(i18n.t("grid_legend_differ"))}</span>'
              f'<span class="info" tabindex="0" data-i18n-title="grid_legend_note" '
              f'title="{html.escape(i18n.t("grid_legend_note"), quote=True)}">?</span></span>')
    return control("grid_tint", f'<span class="inline"><select id="tint">'
                   f'{options}</select>{legend}</span>', "tint")


def export_buttons(suffix: str = "") -> str:
    """The two export buttons.  The page carries them twice -- beside the
    count at the top and in the bar at the bottom -- and ``suffix`` keeps the
    second pair's ids distinct."""
    note = html.escape(i18n.t("grid_export_note"), quote=True)
    return (f'<button type="button" id="export-csv{suffix}" class="jrl-btn jrl-csv" '
            f'data-i18n-title="grid_export_note" title="{note}">'
            f'<span data-i18n="export_csv">{html.escape(i18n.t("export_csv"))}</span></button>'
            f'<button type="button" id="export-xlsx{suffix}" class="jrl-btn jrl-xlsx" '
            f'data-i18n-title="grid_export_note" title="{note}">'
            f'<span data-i18n="grid_export_xlsx">{html.escape(i18n.t("grid_export_xlsx"))}</span></button>')


STYLE = """
html, body { background: var(--bg); }
body { margin: 0; padding: 0 0 64px; max-width: none; font-size: 14px; }
body > :not(header):not(#jrl-progress):not(script):not(style) { margin-left: 0; margin-right: 0; }
.toolbar { background: var(--card); border-bottom: 1px solid var(--rule);
       padding: 10px 20px 8px; display: flex; flex-direction: column; gap: 8px; }
.tb-row { display: flex; flex-wrap: wrap; gap: 8px 14px; align-items: flex-end; }
.ctl { display: flex; flex-direction: column; gap: 3px; }
.ctl > label, .ctl .lbl, .tolerance > label { font-size: 10.5px; font-weight: 650;
       color: var(--quiet); text-transform: uppercase; letter-spacing: .5px; }
.ctl select, .ctl input, .tolerance select { font: inherit; font-size: 13px;
       padding: 4px 7px; border: 1px solid var(--rule); border-radius: 5px;
       background: var(--card); color: var(--ink); max-width: 26em; }
#q { width: 20em; font-size: 13px; padding: 4px 7px; border-radius: 5px; }
#tint { max-width: 14em; }
#goto { width: 6em; }
.inline { display: flex; gap: 4px; align-items: center; }
.tolerance { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px;
       padding: 8px 12px; border: 1px solid var(--agreeline); border-radius: 8px;
       background: var(--agree); }
.tolerance > label { font-size: 12px; color: var(--ink); }
.tolerance select { font-size: 14px; font-weight: 600; }
.tolerance .quiet { font-size: 12px; color: var(--quiet); max-width: 60em; }
.quiet { color: var(--quiet); font-size: 12px; }
.notes { font-size: 12px; color: var(--quiet); max-width: 90em; }
.notes span { display: block; }
#chips { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
#chips .chip { font: inherit; font-size: 12px; font-weight: 600; border: 0;
       border-radius: 11px; padding: 3px 10px; background: var(--chip);
       color: var(--chipink); cursor: default; white-space: nowrap;
       max-width: 40em; display: inline-flex; align-items: baseline; gap: 4px; }
/* A long relation phrase is cut short, never its count: the number is what
   the chip is for (German would cut "8.493" to "8.\2026"). */
#chips .chip .cl { overflow: hidden; text-overflow: ellipsis; min-width: 0; }
#chips .chip b { flex: none; }
#chips .chip.total { max-width: none; white-space: normal; }
#chips button.chip[data-code] { cursor: pointer; }
#chips button.chip:hover { outline: 1px solid var(--agreeline); }
/* the count of rows shown, large: the first thing a reader looks for */
#chips .chip.total { background: var(--accent); color: var(--accentink);
       font-size: 17px; font-weight: 700; padding: 6px 14px; }
.countrow { flex-wrap: nowrap; align-items: flex-start; }
.countrow #chips { flex: 1; min-width: 0; }
.exp-top { display: inline-flex; gap: 8px; flex: none; }
.ygap { display: inline-block; margin-left: 4px; padding: 0 6px; border-radius: 9px;
       background: var(--differ); border: 1px solid var(--differline); color: var(--ink);
       font-size: 11px; font-weight: 700; white-space: nowrap; cursor: help; }
.optbox label { font-size: 13px; font-weight: 500; text-transform: none; letter-spacing: 0;
       color: var(--ink); display: flex; gap: 6px; align-items: flex-start; max-width: 60em; }
.optbox input { margin-top: 2px; }
.tdesc { margin: -4px 20px 10px; color: var(--quiet); font-size: 13px; max-width: 70em; }
.more { padding: 14px 20px; color: var(--quiet); font-size: 13px; text-align: center; }
.earlier { display: block; margin: 8px auto; }
@media (max-width: 700px) { .countrow { flex-wrap: wrap; } }
#count { font-weight: 600; }
#groups { display: flex; flex-wrap: wrap; gap: 6px; }
#groups .toggle { font: inherit; font-size: 12px; padding: 3px 10px;
       border-radius: 11px; border: 1px solid var(--rule); background: var(--card);
       color: var(--ink); cursor: pointer; }
#groups .toggle[aria-pressed="true"] { background: var(--accent); color: var(--accentink);
       border-color: var(--accent); }
#groups .toggle[aria-pressed="mixed"] { border-style: dashed; border-color: var(--accent); }
details.colmenu { position: relative; }
details.colmenu > summary { list-style: none; cursor: pointer; font-size: 12px;
       padding: 3px 10px; border: 1px solid var(--rule); border-radius: 11px;
       background: var(--card); }
details.colmenu > summary::-webkit-details-marker { display: none; }
#colbox { position: absolute; z-index: 30; top: 120%; left: 0; background: var(--card);
       border: 1px solid var(--rule); border-radius: 8px; padding: 10px 12px;
       box-shadow: 0 6px 20px rgba(0,0,0,.18); display: grid;
       grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 8px 16px;
       width: min(880px, 90vw); max-height: 60vh; overflow: auto; }
#colbox .cgh { font-size: 10.5px; font-weight: 650; text-transform: uppercase;
       letter-spacing: .5px; color: var(--quiet); margin-bottom: 3px; }
#colbox .cb { display: block; font-size: 12.5px; }
.legend { display: inline-flex; align-items: center; gap: 5px; font-size: 12px;
       color: var(--quiet); margin-left: 6px; }
:root[data-tint="off"] .legend { display: none; }
.sw { display: inline-block; width: 14px; height: 14px; border-radius: 3px; }
.sw.sa { background: var(--agree); border: 1px solid var(--agreeline); }
.sw.sd { background: var(--differ); border: 1px solid var(--differline); margin-left: 6px; }
.info { display: inline-block; width: 16px; height: 16px; border-radius: 50%;
       text-align: center; line-height: 16px; font-size: 11px; cursor: help;
       background: var(--chip); color: var(--chipink); font-weight: 700; }
#gotomsg { font-size: 12px; color: var(--quiet); }
main.wrap { padding: 12px 20px; }
details.terms { background: var(--card); border: 1px solid var(--rule);
       border-radius: 8px; padding: 2px 16px 4px; margin: 0 0 12px; }
section.card { background: var(--card); border: 1px solid var(--rule);
       border-radius: 8px; margin: 0 0 14px; padding: 4px 0 6px;
       box-shadow: 0 1px 3px rgba(0,0,0,.05); }
section.card > h2 { font-size: 16px; margin: 8px 14px; }
section.card > p.none { margin: 4px 14px 10px; }
.tally { font-size: 12px; font-weight: 600; color: var(--quiet); margin-left: 10px; }
.scroll { overflow: auto; max-height: calc(100vh - var(--bar, 56px) - 120px);
       border-top: 1px solid var(--rule); border-bottom: 1px solid var(--rule); }
table.grid, table.cmp { border-collapse: separate; border-spacing: 0;
       font-size: 13px; background: var(--card); }
table.grid { min-width: 100%; }
table.cmp { width: 100%; }
table.grid th, table.grid td, table.cmp th, table.cmp td { padding: 4px 8px;
       border-bottom: 1px solid var(--rule); border-right: 1px solid var(--rule);
       vertical-align: top; text-align: left; }
table.grid td { max-width: 26em; }
table.grid thead tr:first-child th, table.cmp thead tr:first-child th {
       position: sticky; top: 0; z-index: 3; background: var(--head);
       font-size: 10.5px; text-transform: uppercase; letter-spacing: .4px;
       color: var(--quiet); font-weight: 650; min-width: 5em; }
table.grid thead tr.fbox td, table.cmp thead tr.fbox td { position: sticky;
       top: var(--hh, 34px); z-index: 3; background: var(--head); padding: 3px 4px; }
input.colfilter { width: 100%; min-width: 4.5em; font: inherit; font-size: 12px;
       padding: 2px 5px; border: 1px solid var(--rule); border-radius: 4px;
       background: var(--card); color: var(--ink); box-sizing: border-box; }
table.grid tbody tr:nth-child(even) td { background: var(--stripe); }
table.grid tbody tr:hover td { background: var(--head); }
th[data-sortable] { cursor: pointer; user-select: none; }
th[data-sortable]:hover { color: var(--link); }
th[data-sortable]::after { content: "\\2195"; font-size: 10px; display: inline-block;
       width: 8px; margin-left: 3px; opacity: .6; }
th[aria-sort="ascending"]::after { content: "\\2191"; opacity: 1; color: var(--link); }
th[aria-sort="descending"]::after { content: "\\2193"; opacity: 1; color: var(--link); }
th[data-sortable]:focus-visible { outline: 2px solid var(--link); outline-offset: -2px; }
/* Agreement blue, difference pale yellow: never green and red, which would
   tell a reader which side to believe. */
table.grid td.ta, table.grid tbody tr:nth-child(even) td.ta, table.cmp tr.side td.ta {
       background: var(--agree); box-shadow: inset 3px 0 0 var(--agreeline); }
table.grid td.td, table.grid tbody tr:nth-child(even) td.td, table.cmp tr.side td.td {
       background: var(--differ); box-shadow: inset 3px 0 0 var(--differline);
       font-weight: 600; }
table.cmp tr.gap td { height: 10px; padding: 0; border: 0; background: var(--card); }
table.cmp tr.meta td { background: var(--panel); border-top: 2px solid var(--rule);
       padding: 5px 8px; font-size: 12px; }
table.cmp tr.meta .num { font-weight: 700; color: var(--chipink); margin-right: 8px; }
table.cmp tr.meta .mc { display: inline-block; margin: 1px 6px 1px 0; padding: 1px 8px;
       border-radius: 10px; background: var(--chip); color: var(--ink);
       max-width: 48em; vertical-align: top; }
table.cmp .mk { font-size: 10px; text-transform: uppercase; letter-spacing: .4px;
       color: var(--quiet); font-weight: 650; }
table.cmp td.who { font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
       font-size: 11.5px; color: var(--quiet); white-space: nowrap; width: 1%; }
table.cmp tr.sl td { background: var(--side-l); }
table.cmp tr.sr td { background: var(--side-r); }
table.cmp tr.extra td { font-size: 12px; background: var(--card); }
table.cmp .xi { margin: 2px 0; }
table.cmp td.empty { color: var(--quiet); padding: 14px; }
tr.hit td { outline: 2px solid #ffb000; outline-offset: -2px; }
.pager { display: flex; gap: 6px; align-items: center; justify-content: center;
       flex-wrap: wrap; padding: 8px 10px 2px; font-size: 12px; color: var(--quiet); }
.pager button { font: inherit; padding: 3px 10px; border: 1px solid var(--rule);
       border-radius: 5px; background: var(--card); color: var(--ink); cursor: pointer; }
.pager button:disabled { opacity: .35; cursor: default; }
.pager .pinfo { font-weight: 600; color: var(--ink); }
.ev { margin: 0 0 4px; }
footer.actions { position: fixed; left: 0; right: 0; bottom: 0; z-index: 40;
       background: var(--barbg); color: var(--barink); display: flex; gap: 10px 16px;
       align-items: center; flex-wrap: wrap; padding: 7px 20px; font-size: 12.5px;
       box-shadow: 0 -2px 6px rgba(0,0,0,.15); }
footer.actions .spacer { flex: 1; }
footer.actions #count { color: var(--barink); font-size: 15px; }
/* the count wraps inside its own space rather than pushing a button onto a
   second line; on a phone the bar wraps as before */
@media (min-width: 701px) {
  footer.actions { flex-wrap: nowrap; }
  footer.actions #count { flex: 1 1 0; min-width: 0; }
  footer.actions .spacer { display: none; }
  footer.actions > :not(#count) { flex: none; }
}
footer.actions label { opacity: .85; }
footer.actions select { font: inherit; font-size: 12px; padding: 2px 6px;
       border-radius: 5px; border: 1px solid rgba(255,255,255,.35);
       background: transparent; color: var(--barink); }
footer.actions select option { color: #1f2328; background: #fff; }
.seg2 { display: inline-flex; }
.seg2 .jrl-btn { border-radius: 0; font-size: 12.5px; padding: 4px 12px; }
.seg2 .jrl-btn:first-child { border-radius: 5px 0 0 5px; }
.seg2 .jrl-btn:last-child { border-radius: 0 5px 5px 0; border-left: 0; }
.tag { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px;
       color: var(--quiet); }
a, a.open { color: var(--link); }
a.open.inexact { color: var(--quiet); font-style: italic; }
a.here { color: var(--link); white-space: nowrap; }
a.here::before { content: "\\00b7\\00a0"; color: var(--quiet); }
.none, .agreed { color: var(--quiet); }
"""


def page(*, title_key: str, title_html: str, sub_html: str, about: str,
         controls_html: str, sections_html: str, data: Dict[str, object],
         count_key: str = "count_rows_shown", title_text: str = "",
         extra_script: str = "", extra_style: str = "") -> str:
    """The whole page: frame, toolbar, the tables and the sticky action bar."""
    sizes = "".join(f'<option value="{n}"{" selected" if n == DEFAULT_SIZE else ""}>'
                    f'{n}</option>' if n else
                    f'<option value="0" data-i18n="grid_rows_all">'
                    f'{html.escape(i18n.t("grid_rows_all"))}</option>'
                    for n in SIZES)
    return f"""<!doctype html>
<html lang="{i18n.DEFAULT}" data-theme="auto" data-title-key="{title_key}" data-default-lang="{i18n.DEFAULT}" data-tint="off">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{html.escape(title_text or i18n.t(title_key))}</title>
<style>{htmlkit.STYLE}{STYLE}{extra_style}</style>
{htmlkit.progress_bar()}
{htmlkit.header_bar(title_html, sub_html)}
<div class="toolbar" id="toolbar">
{controls_html}
</div>
<main class="wrap">
{about}
{sections_html}
</main>
<footer class="actions">
<span id="count" data-count-key="{count_key}"></span>
<span class="spacer"></span>
<label for="psize" data-i18n="grid_rows_per_page">{html.escape(i18n.t("grid_rows_per_page"))}</label>
<select id="psize">{sizes}</select>
{export_buttons()}
</footer>
<script>var I18N = {i18n.payload()};</script>
{payload_html(data)}
<script>{SCRIPT}</script>
{extra_script}
</html>
"""


def toolbar(*, search: bool = True, tolerance: bool = False,
            filters: Sequence[str] = (), notes: Sequence[str] = ()) -> str:
    """The toolbar's rows: tolerance; search, go-to, view and coloring;
    the filters; the column groups and the counts."""
    rows = []
    if tolerance:
        rows.append(tolerance_control())
    first = []
    if search:
        first.append(control(
            "grid_search",
            f'<input id="q" type="search" autocomplete="off" '
            f'data-i18n-ph="search_all_placeholder" '
            f'placeholder="{html.escape(i18n.t("search_all_placeholder"), quote=True)}">',
            "q"))
    first.append(control(
        "grid_goto",
        '<span class="inline"><input id="goto" type="text" inputmode="numeric" '
        'autocomplete="off" placeholder="#">'
        f'<button type="button" class="jrl-btn" id="gotobtn" data-i18n="grid_goto_button">'
        f'{html.escape(i18n.t("grid_goto_button"))}</button>'
        '<span id="gotomsg" role="status"></span></span>', "goto"))
    first.append(view_switch())
    first.append(tint_control())
    first.append(f'<div class="ctl"><span class="lbl">&nbsp;</span>'
                 f'<button type="button" class="jrl-btn" id="clearall" data-i18n="grid_clear">'
                 f'{html.escape(i18n.t("grid_clear"))}</button></div>')
    rows.append('<div class="tb-row">' + "".join(first) + "</div>")
    if filters:
        rows.append('<div class="tb-row">' + "".join(wrap_filter(f) for f in filters)
                    + "</div>")
    if notes:
        rows.append('<div class="notes">' + "".join(notes) + "</div>")
    rows.append(
        '<div class="tb-row">'
        f'<div class="ctl"><span class="lbl" data-i18n="grid_show">{html.escape(i18n.t("grid_show"))}</span>'
        '<div class="inline"><div id="groups"></div>'
        f'<details class="colmenu"><summary data-i18n="grid_columns">{html.escape(i18n.t("grid_columns"))}</summary>'
        '<div id="colbox"></div></details>'
        f'<button type="button" class="jrl-btn" id="showall" data-i18n="grid_show_all">'
        f'{html.escape(i18n.t("grid_show_all"))}</button></div></div>'
        "</div>"
        # the count, large, and the two exports beside it: what a reader looks
        # for first, and what they do with it
        '<div class="tb-row countrow"><div id="chips"></div>'
        f'<span class="exp-top">{export_buttons("-top")}</span>'
        "</div>")
    return "\n".join(rows)
