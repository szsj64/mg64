# -*- coding: utf-8 -*-
"""The person browser: look a person up and get an answer, never a blank page.

    python3 -m export.person_browser -d out/people -v
    python3 -m export.person_browser -d out/people --shard mi

:mod:`export.personbook` decides who a person is and what is known about them.
This writes the pages: one file per shard of the alphabet, plus a contents
page listing every shard.  The chrome -- the colors, the search box, the
language and theme switches, the notice blocks, the cell renderers -- is
:mod:`export.htmlkit`'s and is the same chrome the case page and the linkage
pages wear, because three pages of one project that looked like three
different programs would be three programs to learn.

What it is for
--------------
The workbooks and the linkage pages answer *what did this linkage do?*  This
answers the question a historian actually arrives with: **what does this study
hold about this person?**  Every record of every source that names them, side
by side, in one fixed order, with the reference and the address for each.

Nine people in ten here are named by exactly one source, and that is an
answer too.  The last column says what else the corpus holds under the same
name -- other records with no birth year to match on, other records with a
different birth year, or nothing at all -- so a search that finds one row is
not a search that failed.  See :func:`export.personbook.Person` for why those
three and no others.

What it deliberately does not do
--------------------------------
**It does not join people through their links.**  There is no "see also" from
one person to another and no cluster page, because the transitive closure over
the links chains: :mod:`analysis.person_resolution` shows one component that
gathered 136 different men named *Milan Popović*, one generous pairwise link
at a time.  An interface with a "related people" link would put that back.

**It does not mark anything as an error.**  No red, no warning, no "conflict"
and no "discrepancy".  Where two sources state different things both are
shown, in the same source order on every page, and the reader is left to
read them.  The words are :mod:`export.casebook`'s throughout.

**It does not sort by how much the sources differ.**  A sort order is an
argument, and that one would make every page argue.  Rows are ordered by the
person's address, which is a record id and says nothing.

**It records no verdict.**  A static page cannot keep what is typed into it;
the workbooks have the column for that and the notice says so.

The address of a person, and the file they are in
-------------------------------------------------
The address is the smallest record id among the records naming them, and it is
the ``id`` of the person's first row, so ``people/ab_1.html#jms/000017`` opens
on them.  Which *file* that is depends on how crowded the name is and can
change when the corpus does -- see :func:`export.personbook.Index.shards` --
which is why the notice tells the reader to find a person by name or by address
and not to write the file name down.

The contents page is how they are found.  It lists every file with the first
and last name in it, as a printed index does, and is searchable like every
other page here: typing a name shows the files whose stretch of the alphabet
begins near it.  The names it lists are comparison keys rather than anything a
source printed, so what is typed is folded onto a comparison key first, by the
study's own tables -- see :data:`CONTENTS_SCRIPT`.

Not shipped
-----------
Nothing here is committed.  These files name people who were killed, from
lists whose rights are not ours; they are generated locally by whoever already
holds those sources, into a directory that reader chose.  The argument is
:mod:`export.workbook`'s and is not weakened here.
"""

from __future__ import annotations

import argparse
import html
import json
import os
from typing import Dict, List, Optional, Sequence, Tuple

from analysis.paths import Paths
from linkkit import namenorm

from export import htmlkit, i18n, manifest, pair_workbook, pdfview, personbook

#: The contents page's file name, inside the browser's own directory.
CONTENTS = "index.html"

#: The browser's own columns, before the ten a record has.  ``person`` and
#: ``named_by`` repeat on every row of a person rather than spanning them:
#: the search hides rows one at a time, and a row left visible under a hidden
#: heading would be a record with no name against it.
PERSON_COLUMNS: Tuple[str, ...] = ("person", "named_by", "under_this_name",
                                   "source")

#: The ten record columns, taken from the workbook's so that a record reads the
#: same here as it does on a linkage page.
RECORD_COLUMNS: Tuple[Tuple[str, str, int], ...] = pair_workbook.LEFT_COLUMNS

#: The characters a shard's file name may contain; see :func:`file_name`.
FILE_SAFE = frozenset("abcdefghijklmnopqrstuvwxyz0123456789")


def file_name(shard: personbook.Shard) -> str:
    """The file one shard is written to: its prefix, escaped, and its part.

    A shard is named by a prefix of a compared name, and a compared name is
    whatever the source printed with its diacritics folded away -- so the
    prefixes this corpus actually produces include ``/a``, ``\\o``, ``"g``,
    ``?e``, ``mi`` with a trailing space, and a dozen beginning with an
    apostrophe.  Those are OCR debris in the rosters rather than names, but
    they are people's records all the same and they must be reachable, so the
    shard keeps its name and only the *file* is renamed.

    Everything outside ``a-z0-9`` becomes ``-`` and four hex digits of the code
    point.  Because the escape character is itself escaped the mapping is
    injective, so two prefixes can never land on one file; and because nothing
    but lower-case ASCII and digits survives, the names are also safe on a
    case-insensitive or a Windows filesystem, which a folder meant to be zipped
    up and sent to a colleague has to be.

    The part number follows after an underscore, which no escape can produce,
    so the prefix and the part can always be told apart again.
    """
    escaped = "".join(char if char in FILE_SAFE else f"-{ord(char):04x}"
                      for char in shard.prefix)
    return f"{escaped}_{shard.part}"


def fold_payload() -> str:
    """The comparison fold's tables as JSON, for :data:`CONTENTS_SCRIPT`.

    Read straight out of :mod:`linkkit.namenorm` rather than restated here, so
    that the browser folds a query the way the study folded the names it is
    searching.  A copy of a 156-entry table would be a copy that went stale on
    the first correction and failed by finding nothing, which is the failure
    nobody reports.
    """
    return json.dumps({
        "cyrillic": namenorm.CYRILLIC_LETTERS,
        "croatian": [list(pair) for pair in namenorm.CROATIAN_LETTERS],
        "german": [list(pair) for pair in namenorm.GERMAN_LETTERS],
        "synonyms": [list(pair) for pair in namenorm.SYNONYM_PAIRS],
        "simplifications": [list(pair)
                            for pair in namenorm.LETTER_SIMPLIFICATIONS],
        # the whole-name short forms, already folded (namenorm._SHORT_FORM_KEY)
        "short_forms": dict(sorted(namenorm._SHORT_FORM_KEY.items())),
    }, ensure_ascii=False, sort_keys=True)


#: How the contents page decides whether a row answers what was typed.
#:
#: Every other page here holds names as their sources printed them, so the
#: search that :data:`export.htmlkit.SCRIPT` does by default -- the query, case
#: and diacritics folded away, looked for anywhere in the row -- finds them.
#: The contents page holds no printed name at all.  Its rows are stretches of
#: *comparison keys*, and a comparison key is what
#: :func:`linkkit.namenorm.prepare_name` and :func:`linkkit.keys.name_key` make
#: of a name: transliterated, folded, rewritten through the synonym table, and
#: with its parts alphabetized.  Jovanović is ``iovanovic`` there, because the
#: fold merges *j* into *i*.  Typing the name as it is written found nothing at
#: all on 879 rows, and a contents page that cannot be searched by a name is a
#: contents page that does not work.
#:
#: So the query is folded the same way and compared against the range each row
#: covers, the way one reads a printed index: a row is kept when some name
#: beginning with the folded query could fall between the row's first and last.
#: The plain substring test is kept beside it, because the shard names and the
#: counts are printed on the page too and a reader may well search those.
CONTENTS_SCRIPT = """
(function () {
  // FOLD is written into the page above this script, from the study's own
  // tables.  See fold_payload() in export/person_browser.py.
  var swap = function (text, from, into) {
    // String.replace with a string argument replaces one occurrence in
    // JavaScript and all of them in Python.  This is Python's meaning.
    return text.split(from).join(into);
  };

  var apply = function (text, pairs) {
    for (var i = 0; i < pairs.length; i++) {
      text = swap(text, pairs[i][0], pairs[i][1]);
    }
    return text;
  };

  // linkkit.namenorm.prepare_name, in the same four passes and the same order.
  var prepare = function (name) {
    var out = "";
    for (var i = 0; i < name.length; i++) {
      var letter = name.charAt(i);
      // The digraph-capital rule is left out on purpose: it only decides
      // between "Nj" and "NJ", and the next line discards case anyway.
      out += FOLD.cyrillic.hasOwnProperty(letter) ? FOLD.cyrillic[letter]
                                                  : letter;
    }
    out = apply(apply(out.toLowerCase(), FOLD.croatian), FOLD.german);
    out = apply(out, FOLD.synonyms);
    out = apply(out, FOLD.simplifications);
    // \\w is ASCII here and Unicode in Python, so a doubled letter that
    // survived every pass above without becoming ASCII is collapsed there and
    // not here.  Those are OCR debris rather than names, and they are exactly
    // the rows a reader reaches through the shard name instead.
    out = out.replace(/(\\w)\\1+/g, "$1");
    // the whole-name short forms (Jovo = Jovan), applied to whole words only,
    // split on single spaces as Python's str.split(" ") splits
    return out.split(" ").map(function (t) {
      return FOLD.short_forms.hasOwnProperty(t) ? FOLD.short_forms[t] : t;
    }).join(" ");
  };

  // Python's str.split() with no argument drops the empty strings that a
  // leading or trailing separator produces; JavaScript's keeps them, and a
  // name written "Hasan- Mujkanović" is enough to make the difference show.
  var words = function (text) {
    return text.split(/\\s+/).filter(function (part) { return part.length > 0; });
  };

  // linkkit.namenorm.sorted_parts, then linkkit.keys.block_token -- in that
  // order, because the sort happens before the hyphen becomes a space.
  var key = function (name) {
    return words(swap(words(prepare(name)).sort().join(" "), "-", " "))
             .join(" ");
  };

  // Exposed by name so that a test can compare this fold with the study's own
  // over a list of names, rather than infer it from its effect on a row.
  window.NAMEKEY = key;

  window.ROWMATCH = function (row, folded, typed) {
    if (row._t.indexOf(folded) !== -1) { return true; }
    var wanted = key(typed);
    if (!wanted) { return false; }
    // The row covers [first, last]; the query covers every key beginning with
    // it.  Two ranges overlap when each begins at or before the other ends.
    return wanted <= row.getAttribute("data-last")
        && row.getAttribute("data-first") <= wanted + "\\uffff";
  };
}());
"""


def _sources_cell(person: personbook.Person) -> str:
    """Which sources name this person, as their abbreviations."""
    return " ".join(htmlkit.tag_span(source) for source in person.sources)


def _under_this_name_cell(person: personbook.Person) -> str:
    """What else the corpus holds under the same compared name.

    Three counts, of which some may be zero, and a plain sentence when all of
    them are.  Every one is a statement about the corpus: *these many records
    carry this name and could not be keyed*, not *this person is doubtful*.
    """
    others = person.co_named - len(person.records)
    without_a_year = person.co_named_without_a_year
    other_year = others - without_a_year
    parts = []
    for key, count in (("alone_no_year", without_a_year),
                       ("alone_other_year", other_year)):
        if count > 0:
            parts.append(f'<div data-counted="{key}" data-count="{count}">'
                         f'{html.escape(i18n.t(key).format(count=count))}'
                         f'</div>')
    if not parts:
        return (f'<span class="none" data-i18n="alone_nothing_else">'
                f'{html.escape(i18n.t("alone_nothing_else"))}</span>')
    return "".join(parts)


def _record_cell(record, key: str) -> str:
    """One of the ten record columns, as the linkage pages write it.

    The four that are this package's own words rather than a source's are
    written as the fact and put into the language being read by the browser;
    the rest are printed exactly as the workbook prints them.
    """
    if key == "link":
        return htmlkit.link_cell(record.link, record.here)
    if key == "statement":
        return htmlkit.says_span(record.statement_parts)
    if key == "death_place_kind":
        return (f'<span data-kind="'
                f'{html.escape(record.death_place_kind, quote=True)}">'
                f'{html.escape(pair_workbook.PLACE_KIND_TEXT[record.death_place_kind])}'
                f'</span>')
    return htmlkit.text_cell(getattr(record, key))


def _rows(people: Sequence[personbook.Person]) -> str:
    """Every record of every person on the page, a person at a time."""
    lines = []
    for person in people:
        address = html.escape(person.address, quote=True)
        sources = _sources_cell(person)
        under = _under_this_name_cell(person)
        for index, record in enumerate(person.records):
            # Only the first row of a person carries the id, so that the
            # address names one place in the document.
            anchor = f' id="{address}"' if index == 0 else ""
            cells = [f'<td class="tag"{anchor}>{html.escape(person.address)}'
                     f'</td>',
                     f"<td>{sources}</td>", f'<td class="quiet">{under}</td>',
                     f"<td>{htmlkit.tag_span(record.source)}</td>"]
            cells.extend(f"<td>{_record_cell(record, key)}</td>"
                         for key, _heading, _width in RECORD_COLUMNS)
            lines.append("<tr>" + "".join(cells) + "</tr>")
    return "\n".join(lines)


def _headings() -> str:
    """The header row: the browser's four columns, then a record's ten."""
    cells = [f'<th data-paircol="{key}">'
             f'{html.escape(i18n.PERSON_COLUMN_HEADINGS[i18n.DEFAULT][key])}'
             f'</th>' for key in PERSON_COLUMNS]
    cells.extend(f'<th data-paircol="{key}">{html.escape(heading)}</th>'
                 for key, heading, _width in RECORD_COLUMNS)
    return "<tr>" + "".join(cells) + "</tr>"


def render(shard: personbook.Shard, people: Sequence[personbook.Person],
           people_total: int, alone_total: int) -> str:
    """One shard's page as a string.

    ``people_total`` and ``alone_total`` are the study's own figures, passed
    in rather than counted here, so that the notice states the corpus the
    index was built from and not something this page worked out for itself.
    """
    alone_here = sum(1 for person in people if person.alone)
    terms = htmlkit.terms_blocks(
        lambda code: i18n.t("terms_heading_page", code),
        lambda code: i18n.person_terms(len(people), alone_here, people_total,
                                       alone_total, lang=code))
    # The stretch as names a reader recognizes: the first and last person
    # by their name as printed, not their comparison keys.
    first, last = display_range(shard, people)
    covers = first if first == last else f"{first} \u2013 {last}"
    return f"""<!doctype html>
<html lang="{i18n.DEFAULT}" data-theme="auto" data-title-key="title_people">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{html.escape(i18n.t("title_people"))}</title>
<style>{htmlkit.STYLE}</style>
{htmlkit.progress_bar()}
{htmlkit.header_bar(
    f'<span data-i18n="title_people">{html.escape(i18n.t("title_people"))}</span>',
    f'{html.escape(covers)} &middot; <span class="tag">{html.escape(shard.name)}</span>'
    f' &middot; <a href="{CONTENTS}" data-i18n="title_people_index">'
    f'{html.escape(i18n.t("title_people_index"))}</a>'
    f' &middot; <a href="../index.html" data-i18n="grid_home">{html.escape(i18n.t("grid_home"))}</a>')}
<details class="terms">
{htmlkit.terms_summary()}
{terms}
{htmlkit.about_blocks()}
{htmlkit.sources_html()}
</details>
<div class="controls">
<label for="q" data-i18n="search_all_columns">{html.escape(i18n.t("search_all_columns"))}</label>
<input id="q" type="search" autocomplete="off" placeholder="{html.escape(i18n.t("search_all_placeholder"), quote=True)}">
<span id="count" data-count-key="count_rows_shown"></span>
</div>
<div class="scroll">
<table class="rows">
<thead>{_headings()}</thead>
<tbody>
{_rows(people)}
</tbody>
</table>
</div>
<script>var I18N = {i18n.payload()};</script>
<script>{htmlkit.SCRIPT}</script>
</html>
"""


def display_range(shard: personbook.Shard,
                  people: Sequence[personbook.Person]) -> Tuple[str, str]:
    """The first and last person of a file, by their name as printed.

    The file is ordered by comparison key, which is what decides where a
    person is filed, but a key is not a name anybody wrote ("asoevic sivorad"
    for a Šašoević Živorad), so the contents page shows what the first record
    naming each of the two people printed.  Falls back to the key for a
    person with no printed name.
    """
    by_key = {person.key: person for person in people}

    def printed(key):
        person = by_key.get(key)
        if person is None:
            return key[0]
        for record in person.records:
            if str(record.name or "").strip():
                return str(record.name).strip()
        return key[0]
    return printed(shard.keys[0]), printed(shard.keys[-1])


def letter_of(shard: personbook.Shard) -> str:
    """The section a file is listed under: its first letter, or ``""`` for a
    file of names that begin with a symbol or a digit.

    Those are nearly all OCR debris -- a quotation mark or an apostrophe read
    where the scan had a letter with a diacritic -- and since punctuation sorts
    before letters they would head the contents page.  They are listed last,
    under a heading that says what they are.
    """
    first = shard.prefix[:1]
    return first if "a" <= first <= "z" else ""


#: How a letter is shown in the jump bar: the letters the comparison fold
#: merges into it are named with it, so a reader looking for Ž finds S.
LETTER_LABEL: Dict[str, str] = {
    "c": "C \u010c \u0106", "d": "D \u0110", "i": "I J Y",
    "s": "S \u0160 Z \u017d", "v": "V W",
}


def contents_rows(entries: Sequence[Tuple[personbook.Shard, int, str, str]],
                  anchors: bool) -> str:
    rows = []
    seen = set()
    for shard, people_count, first, last in entries:
        key_first, key_last = shard.covers
        letter = letter_of(shard)
        anchor, mark = "", ""
        if anchors and letter not in seen:
            seen.add(letter)
            anchor = f' id="L-{letter}"'
            mark = html.escape(LETTER_LABEL.get(letter, letter.upper()))
        label = first if first == last else f"{first} \u2013 {last}"
        rows.append(
            f'<tr{anchor} data-first="{html.escape(key_first, quote=True)}"'
            f' data-last="{html.escape(key_last, quote=True)}">'
            f'<td class="letter" data-sort="{html.escape(key_first, quote=True)}">{mark}</td>'
            f'<td><a class="open" href="'
            f'{html.escape(file_name(shard), quote=True)}.html">'
            f'{html.escape(label)}</a></td>'
            f'<td class="tag">{html.escape(shard.name)}</td>'
            f'<td class="num">{people_count:,}</td>'
            f'<td class="num">{shard.records:,}</td></tr>')
    return "\n".join(rows)


def render_contents(shards: Sequence[Tuple]) -> str:
    """The contents page: every file, the people it runs between, a link.

    The rows name the first and last person of each file as a source
    printed them rather than by comparison key, the columns say what they are,
    a line above the table says how the files are ordered, a jump bar goes to
    each letter, and the files of names that begin with a symbol or a digit
    (OCR damage) are listed last under a heading that says so.  No file is
    renamed and no person moves.

    Each row still carries its two comparison keys as attributes, because that
    is what the search compares against; see :data:`CONTENTS_SCRIPT` for why a
    substring of the printed text is not enough here.

    ``shards`` are ``(shard, people)`` or ``(shard, people, first, last)``.
    """
    entries = []
    for item in shards:
        if len(item) == 4:
            entries.append(tuple(item))
        else:
            shard, count = item
            entries.append((shard, count) + tuple(shard.covers))
    letters = [e for e in entries if letter_of(e[0])]
    symbols = [e for e in entries if not letter_of(e[0])]
    present = []
    for shard, *_rest in letters:
        letter = letter_of(shard)
        if letter not in present:
            present.append(letter)
    # The letters a link stands for are written on it, not only in a tooltip:
    # a reader looking for "Jovanović" scans the bar for a J,
    # and a bar that shows only "I" reads as though J were missing.
    jump = "".join(
        f'<a href="#L-{letter}" title="{html.escape(LETTER_LABEL.get(letter, letter.upper()), quote=True)}">'
        f'{html.escape(LETTER_LABEL.get(letter, letter.upper()).replace(" ", chr(0xb7)))}</a>'
        for letter in present)
    if symbols:
        jump += (f'<a href="#symbols" class="sym" data-i18n="people_index_symbols_short">'
                 f'{html.escape(i18n.t("people_index_symbols_short"))}</a>')
    headings = "".join(
        f'<th data-i18n="{key}">{html.escape(i18n.t(key))}</th>'
        for key in ("people_col_letter", "people_col_range", "people_col_file",
                    "shard_people", "shard_records"))
    symbol_table = ""
    if symbols:
        symbol_table = f"""<h2 id="symbols" data-i18n="people_index_symbols">{html.escape(i18n.t("people_index_symbols"))}</h2>
<div class="scroll">
<table class="rows contents">
<thead><tr>{headings}</tr></thead>
<tbody>
{contents_rows(symbols, anchors=False)}
</tbody>
</table>
</div>"""
    return f"""<!doctype html>
<html lang="{i18n.DEFAULT}" data-theme="auto" data-title-key="title_people_index">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{html.escape(i18n.t("title_people_index"))}</title>
<style>{htmlkit.STYLE}{CONTENTS_STYLE}</style>
{htmlkit.progress_bar()}
{htmlkit.header_bar(f'<span data-i18n="title_people_index">{html.escape(i18n.t("title_people_index"))}</span>', '<a href="../index.html" data-i18n="grid_home">' + html.escape(i18n.t("grid_home")) + '</a>')}
<details class="terms">
{htmlkit.terms_summary()}
{htmlkit.about_blocks()}
{htmlkit.sources_html()}
</details>
<p class="intro" data-i18n="people_index_intro">{html.escape(i18n.t("people_index_intro"))}</p>
<div class="controls">
<label for="q" data-i18n="search_all_columns">{html.escape(i18n.t("search_all_columns"))}</label>
<input id="q" type="search" autocomplete="off" placeholder="{html.escape(i18n.t("search_all_placeholder"), quote=True)}">
<span id="count" data-count-key="count_rows_shown"></span>
<nav class="az" aria-label="{html.escape(i18n.t("people_index_jump"), quote=True)}"><span data-i18n="people_index_jump">{html.escape(i18n.t("people_index_jump"))}</span>{jump}</nav>
</div>
<h2 data-i18n="people_index_letters">{html.escape(i18n.t("people_index_letters"))}</h2>
<div class="scroll">
<table class="rows contents">
<thead><tr>{headings}</tr></thead>
<tbody>
{contents_rows(letters, anchors=True)}
</tbody>
</table>
</div>
{symbol_table}
<script>var I18N = {i18n.payload()};</script>
<script>var FOLD = {fold_payload()};</script>
<script>{CONTENTS_SCRIPT}</script>
<script>{htmlkit.SCRIPT}</script>
</html>
"""


CONTENTS_STYLE = """
p.intro { max-width: 60em; font-size: 13.5px; color: var(--ink); margin-top: 12px; }
nav.az { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 8px; align-items: center;
         font-size: 12px; color: var(--quiet); }
nav.az a { display: inline-block; min-width: 24px; text-align: center; padding: 2px 6px;
           border-radius: 5px; background: var(--chip); color: var(--chipink);
           font-weight: 650; text-decoration: none; }
nav.az a:hover { background: var(--barbg); color: var(--barink); }
nav.az a.sym { font-weight: 500; }
table.contents { min-width: 46em; }
table.contents td.letter { font-weight: 700; color: var(--chipink); white-space: nowrap; }
table.contents td.num { text-align: right; font-variant-numeric: tabular-nums; }
table.contents tr[id] td { border-top: 2px solid var(--barbg); }
/* A jump lands below the sticky search bar, not under it. */
table.contents tr[id], h2#symbols { scroll-margin-top: 110px; }
h2#symbols { margin-top: 28px; }
tr:target td { background: var(--hit); }
"""


def write_all(directory: str, index: Optional[personbook.Index] = None,
              paths: Optional[Paths] = None, only: Sequence[str] = (),
              verbose: bool = False) -> List[str]:
    """Write every shard and the contents page.  Returns the paths written.

    The scan viewers go in a ``scans`` folder beside the pages, as they do for
    every other page in this package, and are collected across all the shards
    before being written once: two shards citing the same page of the same
    volume must not write it twice.
    """
    paths = paths or Paths()
    index = index if index is not None else personbook.build_index(
        paths, verbose=verbose)
    os.makedirs(directory, exist_ok=True)
    viewers = pdfview.Viewers(os.path.join(directory, pdfview.DIRNAME))

    shards = index.shards()
    people_total = len(index.members)
    alone_total = sum(
        1 for key, ids in index.members.items()
        if len({str(index.records[rid].get("source", "")) for rid in ids}) == 1)

    wanted = set(only)
    unknown = wanted - {shard.name for shard in shards}
    if unknown:
        # Named but not there: say so rather than write a browser that is
        # quietly missing the one shard its author asked for.
        raise KeyError("no such shard: " + ", ".join(sorted(unknown)))

    written = []
    contents = []
    for shard in shards:
        people = personbook.people(shard, index)
        contents.append((shard, len(people)) + display_range(shard, people))
        if wanted and shard.name not in wanted:
            continue
        pdfview.attach_records(
            [record for person in people for record in person.records],
            viewers)
        path = os.path.join(directory, f"{file_name(shard)}.html")
        text = render(shard, people, people_total, alone_total)
        with open(path, "w", encoding="utf8") as handle:
            handle.write(text)
        written.append(path)
        if verbose:
            print(f"wrote {path}: {len(people):,} people, "
                  f"{len(text) / 1e6:.1f} MB")
    viewers.write(verbose=verbose)

    path = os.path.join(directory, CONTENTS)
    with open(path, "w", encoding="utf8") as handle:
        handle.write(render_contents(contents))
    written.append(path)
    if verbose:
        print(f"wrote {path}: {len(contents):,} shards, "
              f"{people_total:,} people")
    # One entry for the browser, not one per shard.  The shard files are its
    # interior -- a reader arrives through this page and follows a link -- and
    # fifty rows naming stretches of a comparison key would bury the six
    # artifacts an index is actually for.
    manifest.record(
        path, kind="person browser", title=CONTENTS, rows=people_total,
        note=(f"Every person the study holds, in {len(written) - 1:,} files "
              f"split by comparison key, with what each source printed about "
              f"them side by side; open this page and search."))
    return written


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description=(__doc__ or "").strip().splitlines()[0],
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", default=None, metavar="DIR",
                    help="Build root (default: $JRL_BUILD, else <repo>/../build).")
    ap.add_argument("-d", "--out-dir", required=True, metavar="DIR",
                    help="Where to write the browser. Required, and "
                         "deliberately has no default: these files hold the "
                         "names of people who were killed and should be "
                         "written somewhere their author has chosen.")
    ap.add_argument("--shard", nargs="+", default=(), metavar="PREFIX",
                    help="Only these shards. The contents page still lists "
                         "them all, so that it cannot come to describe a "
                         "smaller corpus than the study has.")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    try:
        written = write_all(args.out_dir, paths=Paths(args.build),
                            only=tuple(args.shard), verbose=args.verbose)
    except KeyError as bad:
        # A shard is a prefix of a compared name and how long it is depends on
        # the corpus, so "mi" is a shard in one build and "mia", "mib", ... in
        # the next.  The contents page lists the ones this build has.
        print(bad.args[0])
        return 1
    print(f"wrote {len(written)} files to {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
