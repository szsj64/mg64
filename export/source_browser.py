# -*- coding: utf-8 -*-
"""One browser per source: every record the study read, as a table you can work.

    python3 -m export.source_browser -d build/exports/sources -v
    python3 -m export.source_browser -d out --source miletic --source znaci

The workbooks answer *what did this linkage do?* and the person browser answers
*what does this study hold about this person?*  Neither answers the question
that comes before both of them, which is the one anybody checking this work
asks first: **what is actually in this source?**  Ten sources, a million and
eight thousand records, and until now the only way to look at them was to load
them in Python.

So this writes one self-contained page per source, and one front door over the
ten.  Each page is the whole source -- every record, every field the parse
filled -- with the apparatus a person needs to interrogate a table rather than
scroll it: a filter per column, facets where a column has few enough values to
list, ranges on the numeric ones, sorting, a detail card per record, a
distribution plot per column, and an export of whatever the filters have left.

The model is the browser of the authors' earlier commission-list project,
deliberately: that is a working interface over a comparable list and it is the one this project's
reader is most likely to have seen.  Two things here are not in it, and both
come from what this study already knows about its own sources:

**A record's page in the publisher's scan is a link.**  :mod:`export.sourcelink`
resolves a record to the address the acquisition layer itself downloaded from,
opened at the scan page the entry is printed on.  Every row therefore ends in a
door out of this file and into the document, which is the only check that
settles anything.

**A name is searched the way the study compares names.**  A third of the znaci
rosters are printed in Cyrillic, and a reader who types ``Jovanović`` into a
box that compares bytes finds none of them.  The search folds Cyrillic to Latin
and strips diacritics using :mod:`linkkit.namenorm`'s own transliteration table,
shipped into the page rather than restated in it.  It stops there: the synonym
and simplification passes that make a *comparison key* would turn a search into
a guess, and this is a search.

Nothing here interprets anything.  There is no "conflict" column, no highlight,
no flag that some value looks wrong.  Where a parse left a field empty the cell
is empty.  The words are the sources' own and the study's parse of them, and
:mod:`export.casebook`'s three rules hold here as everywhere in this package.

How a million rows fit in a file
--------------------------------
Every column is dictionary-encoded: the distinct values once, and then one
base-36 index per cell.  That is not only a size trick, it is what makes the
page fast, because **a filter is evaluated against the dictionary and not
against the rows**.  Typing into the birth-place box on the register tests
20,312 strings, not 657,101; what the row pass then does is an integer lookup
per active column.  Sorting works the same way -- the dictionaries are written
in sorted order, so ordering by a text column is ordering by its codes.

The table itself is virtualized: a couple of screenfuls of ``<tr>`` between two
spacer rows, redrawn on scroll.  The register's page is the size case at
657,101 rows, and the decode is chunked behind a progress bar so the browser
stays answering while it runs.

Not shipped
-----------
Nothing here is committed, for :mod:`export.workbook`'s reason: these files name
people who were killed, out of lists whose rights are not this project's.  They
are generated locally, by somebody who already holds the sources, into a
directory they chose.
"""

from __future__ import annotations

import argparse
import array
import html
import json
import os
import sys
import time
import unicodedata
from typing import Dict, List, Optional, Sequence, Tuple

from analysis import corpus as corpus_module
from analysis.paths import Paths
from linkkit import namenorm

from export import htmlkit, i18n, manifest, sourcelink

Record = Dict[str, object]

#: The front door's file name, inside the browser directory.  Named
#: ``index.html`` on purpose: :func:`export.index_page.collect` treats a
#: directory whose manifest records one as a single artifact behind one door,
#: which is what ten browsers and their front page are.
FRONT_DOOR = "index.html"

#: The keys every record carries, in the order a person is read: who they were,
#: then where they came from, then what became of them.  ``source`` is left out
#: because it is the same on every row of a file that is named after it, and
#: ``link`` because :data:`DOCUMENT` supersedes it.
COMMON: Tuple[str, ...] = (
    "record_id", "surname", "name", "name_full", "father_name", "sex",
    "nationality", "birth_year", "birth_place", "birth_municipality",
    "death_year", "death_place", "fate", "circumstances", "alt_text",
)

#: The synthetic last column: what :mod:`export.sourcelink` resolves the record
#: to.  Held as ``text\turl\tflag`` in one dictionary because the three vary
#: together -- the register's 3,044 scan pages across eight components make some
#: 24,000 distinct triples against 657,101 rows, so the triple encodes as
#: cheaply as any one part would separately.  ``flag`` is ``1`` where the
#: address opens a page about this person and nobody else; see
#: :data:`NAME_COLUMNS` for what the page does with it.
DOCUMENT = "document"

#: The columns that become a link to the record's own page, on the rows where
#: there is one.  Three of the ten sources publish a page per person -- the
#: Memorial Site's list and the two lexicons -- and on those a reader's first
#: move is to click the name, not to read across to a column that describes an
#: address in words.
#:
#: It is keyed on :attr:`export.sourcelink.Link.person` and not on ``exact``,
#: which is the narrower claim, deliberately: a scan-page address is exact and
#: lands on the right page, but that page prints two hundred other names, and a
#: name that linked to it would promise something the address does not keep.
#: So the register, Miletić and the rosters keep their document column and
#: their names stay plain text.  Nothing here lists which sources qualify: the
#: flag arrives per record, so a source that starts publishing person pages
#: starts linking without an edit.
NAME_COLUMNS: Tuple[str, ...] = ("surname", "name", "name_full")

#: The columns whose distribution is drawn a year at a time rather than binned.
#:
#: A year is a count of things that happened in that year, not a sample from a
#: continuum, and the interesting structure in both of these fields lives
#: entirely at single-year resolution: the birth years pile up on years ending
#: in zero and, in most of these sources, on years ending in two.  Thirty equal
#: bins over a ninety-year span average that structure away -- three years to a
#: bar is exactly the width that hides a one-year spike -- so the reader of the
#: chart would see a smooth curve where :mod:`analysis.age_heaping` measures a
#: comb.  The chart marks the two digits in the same three colors
#: :mod:`figures.age_heaping` uses, so the page and the paper's figure say the
#: same thing in the same way, and the marking can be switched off.
#:
#: Named by key here rather than sniffed in the page from the values, because
#: "looks like it could be a year" is true of plenty of numbers that are not
#: one, and a column that heaps for some other reason should not be presented
#: as though it were age heaping.
YEAR_COLUMNS: Tuple[str, ...] = ("birth_year", "death_year")

#: A column with at most this many distinct values gets a list of tick boxes
#: instead of, and beside, its text box.  Sixty is about what fits in a dropdown
#: a reader will actually read; above it a checkbox list is a worse text box.
FACET_MAX = 60

#: What each source is, for the front door and for the manifest.  One sentence,
#: naming the publisher, because a reader who opens ``cendo.html`` from a folder
#: somebody sent them has no other way to find out what they are looking at.
NOTES: Dict[str, str] = {
    "mg64": ("The 1964 federal census of war victims, as the Museum of Genocide "
             "Victims publishes it: eight republic and province volumes."),
    "jms": ("The Jasenovac Memorial Site's list of individual victims, as "
            "served by the United States Holocaust Memorial Museum."),
    "miletic": ("Named individuals read out of the document tables in Antun "
                "Miletić's three volumes of Jasenovac documents."),
    "znaci": ("Personal rosters printed in the partisan unit histories and "
              "victim lists published at znaci.org."),
    "romano": "Jaša Romano's register of Yugoslav Jews in the war.",
    "cendo": "Melita Švob's list of Jewish victims from Croatia.",
    "pizzuti": ("Anna Pizzuti's database of foreign Jews interned in Italy, "
                "restricted here to those with a Yugoslav connection."),
    "auschwitz": ("The Auschwitz death certificates of 1942-43, as the "
                  "Sterbebücher were published."),
    "hbl": ("Articles in the Croatian Biographical Lexicon that state a "
            "wartime death."),
    "zbl": ("Articles in the Jewish Biographical Lexicon that state a wartime "
            "death."),
}

def note_for(name: str) -> str:
    """What a source is: its note above, or else its title as the corpus
    gives it, so that a source added after the notes were written is not
    listed with an empty description."""
    if name in NOTES:
        return NOTES[name]
    title = i18n.source_title(name)
    return f"{title}." if title and title != name else ""


#: Words that a mechanical label would get wrong.
_LABEL_WORDS = {"id": "ID", "pdf": "PDF", "no": "no.", "url": "URL"}


def label(key: str) -> str:
    """A column heading, from the key the pipeline calls the field by.

    The keys are the study's own vocabulary and are worth keeping visible --
    ``origin_place`` and ``birth_place`` are two different claims and a heading
    that blurred them into "Place" would hide that -- so this only replaces the
    underscores and fixes the handful of words that title case mangles.
    """
    parts = key.split("_")
    out = [_LABEL_WORDS.get(part, part) for part in parts]
    text = " ".join(out)
    return text[:1].upper() + text[1:]


def cell(value: object) -> str:
    """One field as one string.

    Lists become semicolon-separated -- ``camps_named``, ``family_members`` and
    ``flags`` are all lists, and a reader searching for a camp wants to find it
    inside the cell rather than to learn Python's list syntax.  Anything else
    that is not a string is printed as Python prints it, which is right for the
    numbers and the booleans and is a visible oddity for anything else.
    """
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (list, tuple)):
        return "; ".join(cell(item) for item in value if cell(item))
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    if value is True or value is False:
        return "yes" if value else "no"
    return str(value)


#: The lower-case half of :mod:`linkkit.namenorm`'s two Latin folds, which is
#: all that is needed once a string has been lower-cased.  ``đ`` is why this is
#: a table and not a call to :func:`unicodedata.normalize`: it is a letter with
#: a stroke through it rather than a *d* with a mark over it, so it does not
#: decompose, and a page that folded by decomposition alone would file
#: Đuranović after Žanić and find nothing when a reader typed *Duranovic*.
LATIN_FOLD: Tuple[Tuple[str, str], ...] = tuple(
    (a, b) for a, b in namenorm.CROATIAN_LETTERS + namenorm.GERMAN_LETTERS
    if a == a.lower())


def fold(value: str) -> str:
    """A string as the page's search box and this module's sort compare it.

    :func:`linkkit.namenorm.prepare_name`'s first three passes and no more:
    Cyrillic transliterated, case dropped, the Croatian and German letters
    folded, and then any remaining combining marks removed.  What is left out
    is the synonym table and the letter simplifications, which turn a name into
    a *comparison key* -- the right thing to block records with and the wrong
    thing to search a printed page with, since they merge *j* into *i* and a
    reader typing a name means the letters they typed.
    """
    out = "".join(namenorm.CYRILLIC_LETTERS.get(ch, ch) for ch in value).lower()
    for source, target in LATIN_FOLD:
        out = out.replace(source, target)
    return "".join(ch for ch in unicodedata.normalize("NFD", out)
                   if not unicodedata.combining(ch))


def _sort_key(value: str) -> Tuple[int, str, str]:
    """How the dictionary of a text column is ordered.

    Empty first, so that its code is zero and the page can test emptiness
    without a string comparison.  Then by the folded value, so that Č files
    with C rather than after Z, with the unfolded value breaking ties so the
    order is total and a rebuild cannot shuffle it.
    """
    if not value:
        return (0, "", "")
    return (1, fold(value), value)


def _numeric(values: Sequence[str]) -> bool:
    """True when every value this column ever holds is a number.

    Decided from the data rather than from a list of key names, because the
    sources disagree about which fields are numbers: ``serial`` is an integer in
    Miletić and ``12a`` in three of the rosters, and a range filter over the
    second would silently drop the entries that need looking at most.
    """
    seen = False
    for value in values:
        if not value:
            continue
        seen = True
        try:
            float(value)
        except ValueError:
            return False
    return seen


class Column:
    """One column: its heading, its distinct values, and what it can be asked."""

    def __init__(self, key: str, values: List[str], kind: str = "text"):
        self.key = key
        self.label = label(key)
        self.values = values
        #: ``text``, ``num`` or ``link``.  A numeric column gets range boxes and
        #: sorts by value; a link column renders as an anchor.
        self.kind = kind
        #: Whether the page offers a tick list as well as a text box.
        self.facet = kind != "link" and 1 < len(values) <= FACET_MAX + 1

    def as_meta(self) -> Dict[str, object]:
        return {"k": self.key, "l": self.label, "t": self.kind,
                "f": bool(self.facet)}


# --------------------------------------------------------------- encoding

def _values_of(record: Record, keys: Sequence[str],
               extra_keys: Sequence[str]) -> List[str]:
    extra: Dict[str, object] = record.get("extra") or {}  # type: ignore
    out = [cell(record.get(key)) for key in keys]
    out.extend(cell(extra.get(key)) for key in extra_keys)
    link = sourcelink.link_for(record)
    if link is None:
        out.append("")
    else:
        opens = link.opens if link.exact else link.opens + " (not the record)"
        out.append(opens + "\t" + link.url + "\t" + ("1" if link.person else ""))
    return out


def survey(records: Sequence[Record]) -> Tuple[List[str], List[str]]:
    """Which common keys and which ``extra`` keys this source ever fills.

    A column that is empty on every record is not shown.  Half the common keys
    are empty in half the sources -- the register states no sex, the lexicons
    state no father -- and forty blank columns would bury the twelve that hold
    the source.
    """
    common = [key for key in COMMON
              if any(cell(rec.get(key)) for rec in records)]
    seen: Dict[str, bool] = {}
    for rec in records:
        extra: Dict[str, object] = rec.get("extra") or {}  # type: ignore
        for key, value in extra.items():
            if key in COMMON or key == DOCUMENT:
                continue
            if cell(value):
                seen[key] = True
    return common, sorted(seen)


def encode(records: Sequence[Record]) -> Tuple[List[Column], array.array]:
    """The columns, and one code per cell in a single flat array.

    Two passes.  The first collects the distinct values of every column so that
    they can be sorted before they are numbered -- which is what lets the page
    sort a text column by comparing integers.  The second writes the codes.
    Between them nothing holds a second copy of the corpus: the sets share the
    records' own strings, and the flat ``array`` of 32-bit integers is a
    fifteenth of what a list of lists of Python ints would cost on the register.
    """
    common, extras = survey(records)
    keys = list(common) + list(extras)
    width = len(keys) + 1
    pools: List[Dict[str, bool]] = [{} for _ in range(width)]
    for record in records:
        for index, value in enumerate(_values_of(record, common, extras)):
            pools[index][value] = True

    columns: List[Column] = []
    codebooks: List[Dict[str, int]] = []
    for index, key in enumerate(keys + [DOCUMENT]):
        values = sorted(pools[index], key=_sort_key)
        if values and values[0] != "":
            values.insert(0, "")
        kind = "link" if key == DOCUMENT else (
            "num" if _numeric(values) else "text")
        columns.append(Column(key, values, kind))
        codebooks.append({value: code for code, value in enumerate(values)})

    codes = array.array("i", bytes(4 * width * len(records)))
    at = 0
    for record in records:
        for index, value in enumerate(_values_of(record, common, extras)):
            codes[at] = codebooks[index][value]
            at += 1
    return columns, codes


_B36 = "0123456789abcdefghijklmnopqrstuvwxyz"


def _base36_table(size: int) -> List[str]:
    """``0`` to ``size - 1`` in base 36, once, so the emit loop only indexes."""
    table = [""] * max(size, 1)
    for number in range(max(size, 1)):
        if number < 36:
            table[number] = _B36[number]
        else:
            table[number] = table[number // 36] + _B36[number % 36]
    return table


# ------------------------------------------------------------------ style

STYLE = """
:root {__LIGHT__}
:root[data-theme="dark"] {__DARK__}
@media (prefers-color-scheme: dark) {
  :root[data-theme="auto"] {__DARK__}
}
* { box-sizing: border-box; }
html, body { height: 100%; margin: 0; background: var(--page); color: var(--ink); }
body { font: 13px/1.4 -apple-system, "Segoe UI", Roboto, "Helvetica Neue",
       Arial, sans-serif; display: flex; flex-direction: column; }
a { color: var(--link); }
/* The page is one column: three fixed bands and then the table, which takes
   what is left.  A basis of zero rather than auto on the table, or its content
   height wins the flex negotiation and squashes the filter panel to a line. */
header, .bar, #panel { flex: 0 0 auto; }
header { padding: 10px 14px 8px; border-bottom: 1px solid var(--rule);
         background: var(--panel); }
header h1 { font-size: 17px; margin: 0 0 2px; }
header p { margin: 0; color: var(--quiet); font-size: 12px; max-width: 90em; }
.bar { display: flex; gap: 8px; align-items: center; flex-wrap: wrap;
       padding: 8px 14px; border-bottom: 1px solid var(--rule); }
.bar input[type=search], .bar input[type=text] {
       font: inherit; padding: 4px 8px; border: 1px solid var(--rule);
       border-radius: 4px; background: var(--page); color: var(--ink); }
#q { width: 22em; }
button, select { font: inherit; padding: 4px 9px; border: 1px solid var(--rule);
       border-radius: 4px; background: var(--page); color: var(--ink);
       cursor: pointer; }
button:hover { background: var(--head); }
button.on { background: var(--head); font-weight: 600; }
/* The two exports are the only buttons in the bar that produce a file, and a
   reader reaching for one is reaching for a color rather than reading the
   row.  Filled rather than tinted: white on both of these passes contrast, so
   one pair of values serves the light theme and the dark one, where a tint
   would have to be chosen twice and would be got wrong once. */
#csv, #xls { color: #fff; border-color: transparent; font-weight: 600; }
/* The same two fills as every other page's export buttons (htmlkit's
   button.jrl-csv / button.jrl-xlsx), so that the control looks the same
   wherever it is met. */
#csv { background: #1f5fa8; }
#csv:hover { background: #184c87; }
#xls { background: #1e7b34; }
#xls:hover { background: #17612a; }
.status { color: var(--quiet); margin-left: auto; text-align: right; }
.status b { color: var(--ink); }
#panel { display: none; padding: 8px 14px 12px; border-bottom: 1px solid var(--rule);
         background: var(--panel); max-height: 42vh; overflow: auto; }
#panel.on { display: grid; grid-template-columns: repeat(auto-fill, minmax(215px, 1fr));
            gap: 8px 12px; }
.fcard { border: 1px solid var(--rule); border-radius: 5px; padding: 5px 7px;
         background: var(--page); }
.fcard > label { display: block; font-weight: 600; font-size: 12px;
                 margin-bottom: 3px; }
.fcard input { width: 100%; font: inherit; padding: 3px 5px;
       border: 1px solid var(--rule); border-radius: 3px;
       background: var(--page); color: var(--ink); }
.fcard .range { display: flex; gap: 4px; }
.fcard .range input { width: 50%; }
.fcard details { margin-top: 4px; }
.fcard summary { cursor: pointer; color: var(--quiet); font-size: 12px; }
.fcard .ticks { max-height: 150px; overflow: auto; margin-top: 4px;
                border-top: 1px solid var(--rule); padding-top: 4px; }
.fcard .ticks label { display: block; font-weight: normal; white-space: nowrap;
       overflow: hidden; text-overflow: ellipsis; }
.fcard .ticks input { width: auto; margin-right: 4px; }
.fcard .mini { font-size: 11px; padding: 1px 5px; }
.fcard.active { border-color: var(--link); }
#scroll { flex: 1 1 0; min-height: 0; overflow: auto; position: relative; }
table { border-collapse: separate; border-spacing: 0; table-layout: fixed;
        font-size: 12.5px; }
th, td { border-right: 1px solid var(--rule); border-bottom: 1px solid var(--rule);
         padding: 3px 6px; text-align: left; overflow: hidden;
         white-space: nowrap; text-overflow: ellipsis; height: 25px; }
thead th { position: sticky; top: 0; z-index: 2; background: var(--head);
           cursor: pointer; user-select: none; }
thead th .grip { position: absolute; right: 0; top: 0; width: 6px; height: 100%;
                 cursor: col-resize; }
thead th .arrow { color: var(--quiet); font-size: 10px; }
tbody tr:nth-child(even) { background: var(--stripe); }
tbody tr:hover { background: var(--head); }
tbody tr.spacer:hover { background: none; }
td.num { text-align: right; font-variant-numeric: tabular-nums; }
#progress { padding: 30px 14px; color: var(--quiet); }
#track { height: 8px; width: 320px; max-width: 60%; border: 1px solid var(--rule);
         border-radius: 4px; overflow: hidden; margin-top: 8px; }
#bar { height: 100%; width: 0; background: var(--link); }
#grid[aria-busy=true] { cursor: progress; opacity: 0.6; }
dialog { border: 1px solid var(--rule); border-radius: 8px; background: var(--page);
         color: var(--ink); padding: 0; max-width: 780px; width: 92%; }
dialog::backdrop { background: rgba(0,0,0,.45); }
.dhead { display: flex; gap: 8px; align-items: center; padding: 10px 14px;
         border-bottom: 1px solid var(--rule); background: var(--panel); }
.dhead h2 { font-size: 15px; margin: 0; flex: 1 1 auto; }
.dbody { padding: 10px 14px; max-height: 66vh; overflow: auto; }
.dbody table { table-layout: auto; width: 100%; }
.dbody th { position: static; background: none; cursor: default; width: 34%;
            color: var(--quiet); font-weight: 600; vertical-align: top; }
.dbody th, .dbody td { white-space: normal; height: auto; border-right: none; }
canvas { max-width: 100%; }
.note { color: var(--quiet); font-size: 12px; margin: 6px 0 0; }
#cmark { font-size: 12px; color: var(--quiet); white-space: nowrap;
         display: flex; align-items: center; gap: 4px; cursor: pointer; }
#cread { min-height: 16px; margin: 0 0 4px; }
#cread.on { color: var(--ink); font-weight: 600; }
#canvas.years { cursor: crosshair; }
"""


def _script() -> str:
    """The page's behavior, read from the file beside this module.

    Kept in its own file rather than as a Python string so that it is edited
    with a JavaScript editor's brackets and indentation, and so that a diff of
    the interface is a diff of the interface.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "source_browser.js"), encoding="utf8") as fh:
        return fh.read()


def _fold_payload() -> str:
    """:func:`fold`'s tables, for the page to do the same thing with.

    Read out of :mod:`linkkit.namenorm` rather than restated, because a copy of
    a transliteration table is a copy that goes stale on the first correction
    and then fails by finding nothing, which is the failure nobody reports.
    """
    return json.dumps({"cyrillic": namenorm.CYRILLIC_LETTERS,
                       "latin": [list(pair) for pair in LATIN_FOLD]},
                      ensure_ascii=False, sort_keys=True)


# ------------------------------------------------------------------ output

def write_browser(handle, source: str, records: Sequence[Record],
                  columns: Sequence[Column], codes: array.array,
                  verbose: bool = False) -> None:
    """One source's page, written straight to ``handle``.

    Written in pieces rather than built as a string: the register's page is
    some seventy megabytes and a program that holds it whole while it writes it
    holds it twice.
    """
    width = len(columns)
    rows = len(records)
    biggest = max((len(col.values) for col in columns), default=1)
    b36 = _base36_table(biggest)
    esc = html.escape

    handle.write("<!doctype html>\n<html lang=en data-theme=auto>\n<meta "
                 "charset=utf-8>\n<meta name=viewport content=\""
                 "width=device-width,initial-scale=1\">\n")
    handle.write(f"<title>{esc(source)} \u2014 source browser</title>\n")
    handle.write(htmlkit.head_script() + "\n")
    handle.write("<style>"
                 + STYLE.replace("__LIGHT__", htmlkit.LIGHT)
                        .replace("__DARK__", htmlkit.DARK)
                 + htmlkit.FRAME_STYLE
                 + "</style>\n")

    handle.write("<header class=\"jrl-bar\"><div class=\"jrl-title\">\n")
    handle.write(f"<h1>{esc(source)} <span style='opacity:.75;"
                 f"font-weight:normal'>&mdash; {rows:,} records, "
                 f"{width} columns</span></h1>\n")
    # Said only where it is true.  A source whose address is a scan page does
    # not link its names, and a sentence promising that it did would be worse
    # than no sentence.
    names = ("A name is a link to this person's own page at the publisher. "
             if any(value.endswith("\t1") for value in columns[-1].values)
             else "")
    handle.write(f"<p class=\"jrl-sub\">{esc(note_for(source))} "
                 "Every field is as the study's parse left it; nothing here is "
                 f"corrected, ranked or marked. {names}"
                 f"<a href='{FRONT_DOOR}'>All sources</a> &middot; "
                 f"<a href='../index.html'>All exports</a></p>\n")
    handle.write("</div><div class=\"jrl-tools\">" + htmlkit.theme_switch()
                 + "</div></header>\n")

    handle.write("""
<div class=bar>
  <input type=search id=q placeholder="Search every column\u2026" aria-label="Search every column" autocomplete=off>
  <button id=exact title="Match the whole cell rather than any part of it">Exact</button>
  <button id=filters-toggle>Filters</button>
  <button id=cols-toggle>Columns</button>
  <button id=clear>Clear</button>
  <button id=csv title="The rows the filters leave, in the columns shown">Export CSV</button>
  <button id=xls title="The rows the filters leave, in the columns shown">Export Excel</button>
  <span class=status id=status></span>
</div>
<div id=panel></div>
<div id=progress role=progressbar aria-label="Reading the table" aria-valuemin=0 aria-valuemax=100 aria-valuenow=0>Reading the table\u2026<div id=track><div id=bar></div></div></div>
<div id=scroll hidden><table id=grid><thead id=head></thead><tbody id=body></tbody></table></div>
<dialog id=detail><div class=dhead><h2 id=dtitle></h2>
  <button id=dprev title="Previous row (\u2190)">Prev</button>
  <button id=dnext title="Next row (\u2192)">Next</button>
  <button id=dcopy>Copy</button><button id=dclose>Close</button></div>
  <div class=dbody id=dbody></div></dialog>
<dialog id=chart><div class=dhead><h2 id=ctitle></h2>
  <label id=cmark hidden title="Years ending in 0, and in 2, drawn in their own
colors. Both are preferred digits in these sources; see the study's age-heaping
report."><input type=checkbox id=cdigits checked> Mark 0 and 2</label>
  <button id=cpng>PNG</button><button id=cclose>Close</button></div>
  <div class=dbody><p class=note id=cread></p>
  <canvas id=canvas width=720 height=380></canvas>
  <p class=note id=cnote></p></div></dialog>
""")

    keys = [col.key for col in columns]
    # Which columns the record's own address goes on, and which column holds
    # it.  Both are indices rather than names so the page does not search its
    # own metadata once per drawn cell.  Empty where the source states no name
    # at all, and harmless where it publishes no person page: the flag is per
    # row, so nothing renders as a link.
    named = [keys.index(key) for key in NAME_COLUMNS if key in keys]
    years = [keys.index(key) for key in YEAR_COLUMNS if key in keys]
    handle.write("<script>\nvar SOURCE=" + json.dumps(source)
                 + ";\nvar NROWS=" + str(rows)
                 + ";\nvar NAMECOLS=" + json.dumps(named)
                 + ";\nvar YEARCOLS=" + json.dumps(years)
                 + ";\nvar DOCCOL=" + str(keys.index(DOCUMENT))
                 + ";\nvar COLS=" + json.dumps([c.as_meta() for c in columns],
                                               ensure_ascii=False)
                 + ";\nvar FOLD=" + _fold_payload() + ";\nvar DICT=[\n")
    for index, col in enumerate(columns):
        handle.write(json.dumps(col.values, ensure_ascii=False))
        handle.write(",\n" if index + 1 < width else "\n")
    handle.write("];\n</script>\n")

    handle.write("<script id=raw type=text/plain>\n")
    chunk: List[str] = []
    at = 0
    mark = 200000
    for row in range(rows):
        chunk.append(",".join(b36[codes[at + i]] for i in range(width)))
        at += width
        if len(chunk) >= 4000:
            handle.write("\n".join(chunk) + "\n")
            chunk = []
            if verbose and row + 1 >= mark:
                print(f"    {row + 1:,} of {rows:,} rows", flush=True)
                mark += 200000
    if chunk:
        handle.write("\n".join(chunk) + "\n")
    handle.write("</script>\n")
    handle.write("<script>" + htmlkit.BUSY + "</script>\n")
    handle.write("<script>\n" + _script() + "\n</script>\n")


#: The kind :func:`build_source` records each browser under, and the kind the
#: front door lists.  Also what :mod:`export.index_page` prints in its own
#: column, so it is one string and not two.
KIND = "source browser"

#: The kind the front door records *itself* under.  Distinct from :data:`KIND`
#: on purpose: the door is built by reading the manifest for everything of that
#: kind, and a door that answered its own question would list itself.
DOOR_KIND = "source browsers"


def write_front_door(directory: str) -> str:
    """The single point the browsers are reached from.

    Built from the directory's own ``exports.json`` rather than from what this
    run produced, and filtered to the files that are actually there.  Two
    failures are avoided that way and both have happened to indexes before: a
    run over one source would otherwise drop the other nine out of the front
    door although their pages are still in the folder, and a page deleted by
    hand would otherwise still be linked to.  What the manifest records and
    what the folder holds are two statements, and an index is only worth
    reading if it is the intersection.
    """
    esc = html.escape
    built: List[Tuple[str, int, str]] = []
    for entry in manifest.read(directory):
        if entry.kind != KIND:
            continue
        if not os.path.exists(os.path.join(directory, entry.file)):
            continue
        built.append((entry.title, entry.rows or 0, entry.file))
    built.sort(key=lambda row: -row[1])
    total = sum(rows for _, rows, _ in built)
    path = os.path.join(directory, FRONT_DOOR)
    parts: List[str] = []
    parts.append("<!doctype html>\n<html lang=en data-theme=auto>\n"
                 "<meta charset=utf-8>\n<meta name=viewport content=\""
                 "width=device-width,initial-scale=1\">\n"
                 "<title>The sources, one browser each</title>\n")
    parts.append(htmlkit.head_script() + "\n")
    parts.append("<style>" + htmlkit.STYLE + htmlkit.NO_TOOLBAR + """
table.rows td.n { text-align: right; font-variant-numeric: tabular-nums;
                  white-space: nowrap; }
</style>\n""")
    parts.append(htmlkit.header_bar(
        "The sources, one browser each",
        "<a href='../index.html'>All exports</a>", translated=False) + "\n")
    # How many sources the study has is the corpus's to say, not the length
    # of the notes table above (which said "15 of the study's 10 sources"
    # once five memorial books had been added and the notes had not).
    every = len(corpus_module.PRINCIPAL_SOURCES) + len(corpus_module.CROSSREF_SOURCES)
    share = (f"All {every} of the study's sources" if len(built) == every
             else f"{len(built)} of the study's {every} sources")
    parts.append(
        f"<p>{share}, {total:,} records "
        "altogether, one self-contained page each. Every page holds the whole "
        "source: a filter and a distribution per column, facets where a column "
        "has few enough values to list, sorting, a card per record, and a link "
        "to the publisher's own scan at the page the entry is printed on.</p>\n")
    parts.append("<p class=quiet>These pages are generated locally from the "
                 "build and are not part of the released code. They name people "
                 "who were killed, out of lists whose rights are not this "
                 "project's.</p>\n")
    parts.append("<div class=scroll><table class=rows><thead><tr>"
                 "<th>Source</th><th>Records</th>"
                 "<th>Page</th><th>What it holds</th>"
                 "</tr></thead><tbody>\n")
    for name, rows, filename in built:
        size = os.path.getsize(os.path.join(directory, filename))
        parts.append(
            f"<tr><td><a href='{esc(filename)}'>{esc(name)}</a></td>"
            f"<td class=n>{rows:,}</td>"
            # Sorted on the bytes, not on the words: "1.5 MB" beside "907 kB"
            # is not a number, and as text the megabyte comes first.
            f"<td class=n data-sort='{size}'>"
            f"{size / (1024 * 1024):.1f} MB</td>"
            f"<td>{esc(note_for(name))}</td></tr>\n")
    parts.append("</tbody></table></div>\n")
    parts.append("<p class=quiet>A page is one file and opens by double-click; "
                 "no server, no network, nothing fetched. The larger ones take "
                 "a few seconds to read themselves in, behind a progress "
                 "bar. Click a heading above to sort by it.</p>\n")
    # The browsers sort themselves, in their own virtualized grid.  This door
    # is a plain table and would otherwise be the one page here that does not.
    parts.append("<script>" + htmlkit.BUSY + htmlkit.SORTABLE + "</script>\n")
    with open(path, "w", encoding="utf8") as handle:
        handle.write("".join(parts))
    # The door records itself, under a kind of its own so that the loop above
    # does not list it among the sources.  Two things follow from the entry and
    # neither is cosmetic: ``export.index_page`` treats a directory whose
    # manifest names an ``index.html`` as one artifact behind one door, so the
    # build's own index gets a single row here rather than eleven, and the same
    # entry is what makes that module refuse to overwrite this page.
    manifest.record(path, DOOR_KIND, "sources",
                    "One browser over each source, and the way in to them.",
                    rows=total)
    return path


def build_source(corpus, source: str, directory: str,
                 verbose: bool = False) -> Optional[Tuple[str, int, str, int]]:
    """Generate one source's page and record it in the directory's manifest."""
    started = time.time()
    records = corpus.get(source)
    if not records:
        print(f"  {source}: no records in this build; skipped", file=sys.stderr)
        return None
    if verbose:
        print(f"  {source}: {len(records):,} records, encoding\u2026", flush=True)
    columns, codes = encode(records)
    filename = f"{source}.html"
    path = os.path.join(directory, filename)
    with open(path, "w", encoding="utf8") as handle:
        write_browser(handle, source, records, columns, codes, verbose=verbose)
    manifest.record(path, kind=KIND, title=source,
                    note=NOTES.get(source, ""), rows=len(records))
    if verbose:
        size = os.path.getsize(path) / (1024 * 1024)
        print(f"  {source}: {filename}, {len(columns)} columns, "
              f"{size:.1f} MB, {time.time() - started:.1f}s", flush=True)
    return source, len(records), filename, len(columns)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").strip().splitlines()[0],
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-d", "--directory", default=None, metavar="DIR",
                        help="Where to write (default: <build>/exports/sources).")
    parser.add_argument("-s", "--source", action="append", metavar="NAME",
                        help="Build only this source; repeatable.")
    parser.add_argument("--build", default=None, metavar="DIR",
                        help="Build root (default: $JRL_BUILD, else "
                             "<repo>/../build).")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    paths = Paths(args.build)
    directory = args.directory or os.path.join(paths.root, "exports", "sources")
    os.makedirs(directory, exist_ok=True)

    wanted = list(args.source or corpus_module.ALL_SOURCES)
    unknown = [name for name in wanted if name not in corpus_module.ALL_SOURCES]
    if unknown:
        parser.error("unknown source(s): " + ", ".join(unknown))

    corpus = corpus_module.Corpus(paths)
    built: List[Tuple[str, int, str, int]] = []
    for source in wanted:
        made = build_source(corpus, source, directory, verbose=args.verbose)
        if made:
            built.append(made)
    if not built:
        print("nothing built", file=sys.stderr)
        return 1
    front = write_front_door(directory)
    listed = sum(1 for entry in manifest.read(directory) if entry.kind == KIND)
    manifest.record(front, kind="front door", title="the sources",
                    note=f"One browser for each of {listed} sources.",
                    rows=sum(rows for _, rows, _, _ in built))
    print(f"{len(built)} source browsers written, {listed} in the front door; "
          f"open {os.path.join(directory, FRONT_DOOR)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
