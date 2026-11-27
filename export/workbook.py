# -*- coding: utf-8 -*-
"""The worklist: one sheet of terms, one row per case, one empty verdict column.

    python3 -m export.workbook -o cases.xlsx -v
    python3 -m export.workbook -o secure.xlsx --secure-only --with-independent-only

Nothing here is committed to the repository.  The file this writes contains the
names of people who were killed, taken from lists whose rights are not ours,
and it is produced locally by whoever already holds those sources.  See
:mod:`export` for the whole of that argument; this module is only its
implementation.

The three sheets
----------------
``read first``  the terms the rest of the file is to be used under, in plain
                sentences.  It is a sheet rather than a comment in the header
                row because a spreadsheet gets forwarded, and the first thing a
                second reader sees should be what the file does and does not
                claim.  It is deliberately the sheet the workbook opens on.

``cases``       one row per case.  Both readings, both citations, an address
                beside each citation that opens the document it cites, the
                independent evidence, and then two empty columns -- ``verdict``
                and ``notes`` -- for the person doing the work.  The verdict
                column has a dropdown, and every option in it is a statement
                about what the reader found in the sources, not a mark awarded
                to one of the lists.

``sources``     what each abbreviation in the evidence column refers to, so
                that the citations can be followed without the paper.

A fourth sheet, ``vocabulary``, is written hidden.  It exists only to hold the
verdict wording: Excel caps an inline dropdown list at 255 characters and the
wording here is longer than that, so the options have to live in cells and the
validation has to point at their range.  Keeping them in a sheet has a second
use -- a reader who wants to see the whole controlled vocabulary at once, or to
object to a phrase in it, can unhide the sheet and read it as a list.

Layout is for reading, not for looking at: the header row is frozen and bold,
an autofilter is on, columns are sized to their contents up to a cap, and the
two long free-text columns wrap.  A worklist of two thousand rows that has to
be re-sized by hand before it can be used is a worklist nobody uses.

The page beside it
------------------
Every workbook this module writes is accompanied by an HTML file of the same
name, written by :mod:`export.html_workbook` from the same cases and the same
:data:`COLUMNS`.  A spreadsheet asks for a program and the habit of using one;
the page asks for a browser.  The two are written together so that they cannot
come to describe different builds.
"""

from __future__ import annotations

import argparse
import os
from typing import Dict, Optional, Sequence, Tuple

from analysis import adjudicate, corpus as corpus_module

from export import casebook, manifest
# The terms and the verdict wording belong to the whole export layer, not to
# this writer: the review tool prints the same words, and two readers using the
# two tools must be answering the same question.
from export.casebook import TERMS, VERDICTS

#: The columns, in order: ``(key, heading, width)``.  ``width`` is a floor --
#: the writer widens a column to fit its contents, up to :data:`MAX_WIDTH` --
#: and exists so that an empty column is still wide enough to be typed into.
COLUMNS: Tuple[Tuple[str, str, int], ...] = (
    ("number", "case", 6),
    ("identification", "how securely identified", 42),
    ("corroborating", "what agreed besides the name", 30),
    ("via_alternative", "matched via a contested reading", 24),

    ("list_name", "name (Jasenovac list)", 26),
    ("list_father", "father", 14),
    ("list_birth_year", "born", 6),
    ("list_birth_place", "birth place", 20),
    ("list_statement", "what the Jasenovac list states", 44),
    ("list_citation", "reference", 44),
    ("list_link", "open it", 34),
    ("list_contested", "readings the list's own sources disagree on", 44),
    ("list_contributing", "compilations the list entry rests on", 34),
    ("list_id", "record id (list)", 16),

    ("register_name", "name (1964 register)", 26),
    ("register_father", "father", 14),
    ("register_birth_year", "born", 6),
    ("register_birth_place", "birth place", 20),
    ("register_statement", "what the 1964 register states", 44),
    ("register_citation", "reference", 44),
    ("register_link", "open it", 34),
    ("register_id", "record id (register)", 20),

    ("evidence_count", "independent records", 8),
    ("evidence_sources", "independent sources", 20),
    ("evidence_statements", "what the independent sources state", 50),
    ("evidence_citations", "references for those", 50),
    ("evidence_links", "where to open those", 50),

    ("verdict", "verdict (for you to fill in)", 34),
    ("notes", "notes", 40),
)

#: Columns that hold sentences and are therefore wrapped rather than widened
#: past the cap.
WRAPPED = {"list_statement", "register_statement", "list_contested",
           "list_contributing", "list_link", "register_link",
           "evidence_statements", "evidence_citations", "evidence_links",
           "notes"}

#: Columns holding one address, written as a real hyperlink.  The key is also
#: the name of the :class:`export.casebook.Case` attribute the address is on,
#: which is what lets :func:`_write_cases` find the URL behind the text.
LINK_COLUMNS = ("list_link", "register_link")

#: What a link cell says when the source publishes no address at all.  A blank
#: cell would read as "not filled in"; this reads as what it is.
NO_ADDRESS = "no address published"

MAX_WIDTH = 60
WIDTH_PADDING = 2


def flatten(case: casebook.Case) -> Dict[str, object]:
    """One case as the flat mapping the sheet's columns are taken from.

    Public, and shared with :mod:`export.html_workbook`: the sheet and the page
    show the same cases and must show them in the same words, which is only
    guaranteed if one function produces both.
    """
    return {
        "number": case.number,
        "identification": adjudicate.LABEL_TEXT[case.identification],
        "corroborating": ", ".join(f.replace("_", " ") for f in case.corroborating),
        "via_alternative": ", ".join(f.replace("_", " ") for f in case.via_alternative),

        "list_name": case.list_name,
        "list_father": case.list_father,
        "list_birth_year": case.list_birth_year,
        "list_birth_place": case.list_birth_place,
        "list_statement": case.list_statement,
        "list_citation": case.list_citation,
        # The description of what the address opens, not the address itself: a
        # URL is unreadable and says nothing about which scan or which page,
        # and the description says outright when the link lands on the source
        # rather than on the record.  The URL goes behind it as a hyperlink.
        "list_link": case.list_link.opens if case.list_link else NO_ADDRESS,
        "list_contested": "\n".join(case.list_contested),
        "list_contributing": "; ".join(case.list_contributing),
        "list_id": case.list_id,

        "register_name": case.register_name,
        "register_father": case.register_father,
        "register_birth_year": case.register_birth_year,
        "register_birth_place": case.register_birth_place,
        "register_statement": case.register_statement,
        "register_citation": case.register_citation,
        "register_link": (case.register_link.opens if case.register_link
                          else NO_ADDRESS),
        "register_id": case.register_id,

        "evidence_count": len(case.evidence),
        "evidence_sources": ", ".join(case.independent_sources),
        # One evidence record per line inside the cell, prefixed by its source,
        # so that a case checked by three documents stays one row.  A row per
        # evidence record would multiply the cases and a reader counting rows
        # would then count some people twice.
        "evidence_statements": "\n".join(
            f"{e.source}: {e.statement}"
            + (f" [agreed on {', '.join(f.replace('_', ' ') for f in e.corroborating)}]"
               if e.corroborating else " [name only]")
            for e in case.evidence),
        "evidence_citations": "\n".join(
            f"{e.source}: {e.citation}" for e in case.evidence),
        # One address per line, in the same order as the citations above, so
        # the two columns can be read across.  Written as bare URLs and not as
        # hyperlinks: a cell can carry one hyperlink and a case can cite five
        # documents, and five addresses a reader can copy is better than one
        # they can click and four they cannot see.  The page written beside the
        # workbook makes every one of them clickable.
        "evidence_links": "\n".join(
            f"{e.source}: {e.link.url if e.link else NO_ADDRESS}"
            for e in case.evidence),

        "verdict": "",
        "notes": "",
    }


def _write_terms(workbook, formats):
    """The sheet the file opens on."""
    sheet = workbook.add_worksheet("read first")
    sheet.set_column(0, 0, 104)
    sheet.write(0, 0, "Before using this file", formats["title"])
    row = 2
    for heading, paragraphs in TERMS:
        sheet.write(row, 0, heading, formats["heading"])
        row += 1
        for text in paragraphs:
            sheet.write(row, 0, text, formats["prose"])
            # Rough line count at the column width, so a paragraph is not
            # clipped to one line.  Wrapped text does not auto-fit row height
            # in xlsxwriter when the height is left to the reader's viewer.
            sheet.set_row(row, 13 * max(1, (len(text) // 95) + 1))
            row += 1
        row += 1
    return sheet


def _write_sources(workbook, formats):
    """What each source tag in the evidence columns refers to."""
    sheet = workbook.add_worksheet("sources")
    sheet.set_column(0, 0, 12)
    sheet.set_column(1, 1, 52)
    sheet.write(0, 0, "tag", formats["header"])
    sheet.write(0, 1, "source", formats["header"])
    for row, name in enumerate(corpus_module.ALL_SOURCES, start=1):
        sheet.write(row, 0, name)
        sheet.write(row, 1, corpus_module.TITLES[name].replace("--", "\u2013"))
    sheet.freeze_panes(1, 0)
    return sheet


#: Name of the hidden sheet that carries the verdict wording, and the column it
#: is written in.  See the note in the module docstring: the wording is too long
#: for an inline dropdown list, so it has to be referenced as a range.
VOCABULARY_SHEET = "vocabulary"
VOCABULARY_COLUMN = "A"


def _write_vocabulary(workbook, formats) -> str:
    """Write the verdict wording to a hidden sheet; return its range in A1 form.

    Hidden rather than absent because the sheet is not a secret -- it is the
    controlled vocabulary of the whole exercise -- but a reader opening the file
    should land on the terms and then on the cases, not on a list of six
    sentences with no context.
    """
    sheet = workbook.add_worksheet(VOCABULARY_SHEET)
    sheet.set_column(0, 0, 58)
    sheet.write(0, 0, "verdict wording (the dropdown reads from here)",
                formats["header"])
    for row, text in enumerate(VERDICTS, start=1):
        sheet.write(row, 0, text)
    sheet.hide()
    first, last = 2, len(VERDICTS) + 1          # row 1 is the heading
    return (f"={VOCABULARY_SHEET}!${VOCABULARY_COLUMN}${first}"
            f":${VOCABULARY_COLUMN}${last}")


def _write_cases(workbook, formats, cases: Sequence[casebook.Case],
                 verdict_source: str):
    """The worklist itself."""
    sheet = workbook.add_worksheet("cases")
    rows = [flatten(case) for case in cases]

    widths = []
    for index, (key, heading, floor) in enumerate(COLUMNS):
        sheet.write(0, index, heading, formats["header"])
        longest = max([len(heading)]
                      + [max((len(part) for part in str(r[key]).split("\n")),
                             default=0) for r in rows] or [0])
        widths.append(min(max(floor, longest + WIDTH_PADDING), MAX_WIDTH))
        sheet.set_column(index, index, widths[-1],
                         formats["wrap"] if key in WRAPPED else None)

    for r, (case, values) in enumerate(zip(cases, rows), start=1):
        for index, (key, _heading, _floor) in enumerate(COLUMNS):
            link = getattr(case, key, None) if key in LINK_COLUMNS else None
            if link is not None:
                sheet.write_url(r, index, link.url, formats["link"],
                                string=str(values[key]))
            else:
                sheet.write(r, index, values[key])

    sheet.freeze_panes(1, 0)
    if rows:
        sheet.autofilter(0, 0, len(rows), len(COLUMNS) - 1)

    # The dropdown, on the verdict column only.  ``dropdown`` rather than a
    # free-text column because the phrasing of a verdict matters here: a column
    # people type into freely fills up with "wrong" and "false", which are
    # exactly the two words this study declines to use. Free text is still
    # available, in the notes column beside it, where it is understood as the
    # reader's own words rather than as a value in a controlled vocabulary.
    verdict_column = next(i for i, (key, _h, _f) in enumerate(COLUMNS)
                          if key == "verdict")
    if rows:
        sheet.data_validation(1, verdict_column, len(rows), verdict_column, {
            "validate": "list",
            "source": verdict_source,
            "input_title": "What did the sources show?",
            "input_message": "This records what you found, not a mark for "
                             "either list.",
        })
    return sheet


def html_path_for(path: str) -> str:
    """Where the page that accompanies a workbook goes: the same name, ``.html``."""
    return f"{os.path.splitext(path)[0]}.html"


def write(path: str, cases: Sequence[casebook.Case], verbose: bool = False) -> str:
    """Write the workbook, and the page that accompanies it.  Returns the path.

    The two are written together and not on request, because the point of the
    page is to be there for a reader who cannot open the sheet -- and whoever
    generates the sheet is generally not that reader, so an option they would
    have to know to pass is an option that would not get passed.
    """
    import xlsxwriter

    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    from export.htmlkit import reproducible_workbook
    workbook = reproducible_workbook(xlsxwriter, path, {"constant_memory": False})
    formats = {
        "title": workbook.add_format({"bold": True, "font_size": 14}),
        "heading": workbook.add_format({"bold": True, "font_size": 11}),
        "prose": workbook.add_format({"text_wrap": True, "valign": "top"}),
        "header": workbook.add_format({"bold": True, "valign": "top"}),
        "wrap": workbook.add_format({"text_wrap": True, "valign": "top"}),
        # A cell format given to write_url replaces the column's, so the wrap
        # has to be repeated here or the link columns would stop wrapping.
        "link": workbook.add_format({"font_color": "blue", "underline": 1,
                                     "text_wrap": True, "valign": "top"}),
    }

    terms = _write_terms(workbook, formats)
    verdict_source = _write_vocabulary(workbook, formats)
    _write_cases(workbook, formats, cases, verdict_source)
    _write_sources(workbook, formats)
    terms.activate()          # the file opens on the terms, not on the names

    workbook.close()
    if verbose:
        print(f"wrote {path}: {len(cases):,} cases, {len(COLUMNS)} columns")
    manifest.record(
        path, kind="workbook", title=os.path.basename(path), rows=len(cases),
        note="The cases: linked pairs the Jasenovac list and the 1964 "
             "register describe differently, one per row, with an empty "
             "verdict column.")

    # Imported here rather than at the top: the page is written from this
    # module's own column list, so the two modules refer to each other and one
    # of the two imports has to be deferred.
    from export import html_workbook
    html_workbook.write(html_path_for(path), cases, verbose=verbose)
    return path


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description=(__doc__ or "").strip().splitlines()[0],
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    casebook.add_arguments(ap)
    ap.add_argument("-o", "--out", required=True, metavar="FILE",
                    help="Where to write the .xlsx. Required, and deliberately "
                         "has no default: this file holds the names of people "
                         "who were killed and should be written somewhere its "
                         "author has chosen.")
    args = ap.parse_args(argv)

    cases = casebook.from_arguments(args)
    if not cases:
        print("no cases matched; nothing written")
        return 1
    write(args.out, cases, verbose=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
