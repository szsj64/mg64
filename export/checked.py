# -*- coding: utf-8 -*-
"""The checkable pairs: the principal linkage's pairs a source independent of
both lists can check, with what that source says.

    python3 -m export.checked -o build/exports/checked/checked.xlsx -v

The paper reports how many of the
principal linkage's pairs can be checked against an independent source and
what those sources say (Figures 9 and 10); the review tool and the case
workbook hold only the pairs whose death places differ, most of which no
independent source reaches.  This workbook holds the other selection: every
checkable pair, agreeing or not, with every independent record behind it.

"Checkable" is the analysis's own rule, applied through its own public
functions (:func:`analysis.verifiability.coverage_index`, through
:func:`export.casebook.build`, and :func:`analysis.verifiability.cited_by_the_list`):
an independent record agreeing with the pair on at least one corroborating
field besides the name, from a source the list entry does not itself cite.
The workbook refuses to be written if its count differs from the one the
build reports, so the file and the paper cannot describe two different sets.

Two sheets of data, after the one it opens on:

* ``pairs`` -- one row per checkable pair: both records, what each says of
  the death, and every independent record, with what it says;
* ``evidence`` -- one row per independent record, for filtering by source.

English only, like the column headings of the other workbooks; nothing here
decides which statement is right.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import List, Optional, Sequence

from analysis.paths import Paths
from export import casebook, manifest

READ_FIRST = (
    ("What this file is", (
        "Every pair of the principal linkage -- a Jasenovac Memorial Site list "
        "entry and a 1964 register record the study's rule pairs -- that a "
        "source independent of both lists can check: one of its records agrees "
        "with the pair on at least one of father's name, birth year and birth "
        "place, besides the name, and the list entry does not itself cite that "
        "source. Most of these pairs agree about the death; some do not.",
        "The paper reports how many such pairs there are and what the "
        "independent sources say of them. This file is those pairs, so that "
        "any reader can look at each one.",)),
    ("What it is not", (
        "Not a verdict. That an independent source says something different "
        "is a difference between texts, not a finding that either list is "
        "wrong, and agreement is not proof either: sources copy one another.",
        "Not a sample of the linkage. The checkable pairs over-represent the "
        "well documented; nothing measured here carries over to the pairs no "
        "independent source reaches.",)),
    ("How to read the columns", (
        "'what the independent sources state' lists each independent record on "
        "its own line, as source: statement. 'checks it' says whether that "
        "record counts as a check under the rule above; a record from a source "
        "the entry cites, or agreeing on the name alone, is shown but does not.",)),
)

PAIR_COLUMNS = (
    ("row", 6), ("list record", 13), ("name (list)", 22), ("father", 12),
    ("born", 7), ("birth place", 16), ("what the list states", 28),
    ("register record", 14), ("name (register)", 22), ("father", 12), ("born", 7),
    ("birth place", 16), ("what the register states", 28),
    ("what agreed besides the name", 22), ("independent records that check it", 12),
    ("what the independent sources state", 60), ("references", 50),
)

EVIDENCE_COLUMNS = (
    ("pair row", 8), ("list record", 13), ("register record", 14),
    ("source", 12), ("record", 18), ("name", 22), ("agrees on", 22),
    ("what it states", 34), ("reference", 50), ("open it", 40), ("checks it", 9),
)


def checks(evidence) -> bool:
    """The analysis's rule, record by record."""
    return bool(evidence.corroborating) and not evidence.cited_by_the_list


def build(paths: Paths, verbose: bool = False) -> List[casebook.Case]:
    cases = casebook.build(paths, verbose=verbose,
                           select=lambda _j, _r, evidence: any(checks(e) for e in evidence))
    with open(os.path.join(paths.analysis, "verifiability_stats.json"), encoding="utf-8") as fh:
        expected = json.load(fh)["checkability"]["checkable"]
    if len(cases) != expected:
        raise SystemExit(f"{len(cases):,} checkable pairs selected, but the build reports "
                         f"{expected:,}: the export and the analysis disagree, and "
                         f"nothing was written")
    return cases


def _fields(case_fields) -> str:
    return ", ".join(f.replace("_", " ") for f in case_fields)


def write(path: str, cases: Sequence[casebook.Case], verbose: bool = False) -> str:
    import xlsxwriter
    from export.htmlkit import reproducible_workbook

    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    book = reproducible_workbook(xlsxwriter, path, {"constant_memory": False})
    title = book.add_format({"bold": True, "font_size": 14})
    heading = book.add_format({"bold": True, "font_size": 11})
    prose = book.add_format({"text_wrap": True, "valign": "top"})
    header = book.add_format({"bold": True, "valign": "top", "text_wrap": True})
    wrap = book.add_format({"text_wrap": True, "valign": "top"})
    link = book.add_format({"font_color": "blue", "underline": 1, "valign": "top"})

    sheet = book.add_worksheet("read first")
    sheet.set_column(0, 0, 104)
    sheet.write(0, 0, "Before using this file", title)
    row = 2
    for head, paragraphs in READ_FIRST:
        sheet.write(row, 0, head, heading)
        row += 1
        for text in paragraphs:
            sheet.write(row, 0, text, prose)
            sheet.set_row(row, 13 * max(1, len(text) // 95 + 1))
            row += 1
        row += 1

    pairs = book.add_worksheet("pairs")
    evidence_sheet = book.add_worksheet("evidence")
    for target, columns in ((pairs, PAIR_COLUMNS), (evidence_sheet, EVIDENCE_COLUMNS)):
        for col, (name, width) in enumerate(columns):
            target.write(0, col, name, header)
            target.set_column(col, col, width)
        target.freeze_panes(1, 0)
        target.autofilter(0, 0, 0, len(columns) - 1)

    erow = 1
    for case in cases:
        n = case.number
        checking = [e for e in case.evidence if checks(e)]
        stated = "\n".join(f"{e.source}: {e.statement}" for e in case.evidence)
        refs = "\n".join(f"{e.source}: {e.citation}" for e in case.evidence)
        values = (n, case.list_id, case.list_name, case.list_father,
                  case.list_birth_year, case.list_birth_place, case.list_statement,
                  case.register_id, case.register_name, case.register_father,
                  case.register_birth_year, case.register_birth_place,
                  case.register_statement, _fields(case.corroborating),
                  len(checking), stated, refs)
        for col, value in enumerate(values):
            pairs.write(n, col, value, wrap)
        for e in case.evidence:
            evalues = (n, case.list_id, case.register_id, e.source, e.record_id,
                       e.name, _fields(e.corroborating), e.statement, e.citation)
            for col, value in enumerate(evalues):
                evidence_sheet.write(erow, col, value, wrap)
            if e.link is not None:
                evidence_sheet.write_url(erow, 9, e.link.url, link, e.link.opens)
            evidence_sheet.write(erow, 10, "yes" if checks(e) else "no", wrap)
            erow += 1

    sheet.activate()
    book.close()
    if verbose:
        print(f"wrote {path}: {len(cases):,} checkable pairs, {erow - 1:,} independent records")
    manifest.record(
        path, kind="workbook", title=os.path.basename(path), rows=len(cases),
        note="The checkable pairs: every pair of the principal linkage that a "
             "source independent of both lists can check, agreeing or not, "
             "with what each independent record says. Nothing is adjudicated.")
    return path


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").strip().splitlines()[0])
    ap.add_argument("-o", "--out", required=True, metavar="FILE",
                    help="Where to write the .xlsx. Required, like the other "
                         "exporters': the file names people, and where it goes "
                         "is the caller's decision.")
    ap.add_argument("--build", default=None, metavar="DIR")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    write(args.out, build(Paths(args.build), verbose=args.verbose), verbose=args.verbose)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
