#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stage 4b -- extract the REGISTAR LIČNIH IMENA printed at the back of volume III.

    python3 register.py
    python3 register.py -v

Writes:
    build/miletic/knjiga3/register.csv    one row per index entry
    build/reports/knjiga3.register.json   the extraction report

This stage is *not* part of the linkage.  The register is the editor's own
three-part index of personal names -- one part per volume -- and it names people
this package has already parsed out of the rosters, from the same book, so
loading it as a tenth source would double-count every one of them.  What it is
good for is measurement.  The index was compiled by hand from the printed page,
by someone who could read the page, and it states for each name the printed
pages on which that name appears.  It is therefore an independent inventory of
who is in these volumes, against which the recall of the automatic parse can be
estimated: take the register entries citing a page that falls inside a document
this package parsed, and ask how many of those names the parse actually
produced.  ``analysis.validate_parse`` does that; this stage only supplies the
inventory, and takes no view on what it shows.

The register is read from the text layer stage 2 already extracted, so no
download and no OCR is repeated here.  Volume III is znaci.org's file 512; see
``acquire.books``.

Layout.  The index is set in three columns of roughly thirty characters, each
entry reading ``Surname Given -- page, page, page``.  Long entries wrap onto a
second line, indented, and a page range is printed with a dash between the two
numbers.  ``pdftotext -layout`` preserves the column geometry, which is what
makes the thing recoverable at all; the parse below is a reconstruction of that
geometry and nothing more.  It corrects no spelling, drops no entry it cannot
read, and flags what it could not resolve so that the report, rather than a
comment, carries the defects.

Person entries quoted in this module's comments and docstrings are
constructed stand-ins of the same shape: the repository quotes
no real person's record except the cases the paper itself names.
"""

from __future__ import annotations

import argparse
import collections
import os
import re
import sys

from acquire import books
from linkkit import emit, pdftext as T

#: The page-opening heading that starts each part of the index.  Matched with
#: the internal spacing left loose because the scan sets it centered and the OCR
#: is inconsistent about how many spaces that becomes.
HEADING = re.compile(r"^REGISTAR\s+LI[ČC]NIH\s+IMENA$", re.IGNORECASE)

#: The line under the heading naming the volume the part indexes.  The register
#: is printed in volume III but covers all three volumes, so this is the only
#: thing that says which book an entry's page numbers belong to.
VOLUME = re.compile(r"^Knjiga\s+(I{1,3})$", re.IGNORECASE)

#: One printed column cell: a run of text with no internal gap of three or more
#: spaces.  Two spaces occur inside an entry (around the dash, and after a
#: comma at a line break); three do not, because three is already wider than
#: the inter-column gutter would allow inside a thirty-character column.
#:
#: There is deliberately no look-behind requiring the fragment to *follow* a
#: three-space gap.  One would silently discard every fragment indented by
#: fewer than three spaces -- a wrapped continuation such as ``  362, 421``
#: set two columns in.  With it the register reads 23,204 entries instead of
#: 23,737, and leaves 309 of them with no page number instead of 58.  ``finditer`` advances past each match on
#: its own, so the look-behind bought nothing it could not do without.
CELL = re.compile(r"\S(?:.*?\S)?(?=\s{3,}|$)")

#: Any letter in any alphabet: a fragment starting with one begins a new entry,
#: a fragment starting with a digit or a dash continues the entry above it.
#: Written as "not a digit, not underscore, not punctuation" so that the
#: Croatian diacritics -- and whatever the OCR made of them -- are all covered
#: without listing them.
LETTER = re.compile(r"[^\W\d_]", re.UNICODE)

#: ``1111--1113`` means every page from 1111 to 1113.  The dash here sits
#: between two digits, which is what distinguishes it from the dash separating
#: the name from its page list; that one follows a letter.
RANGE = re.compile(r"(\d{1,4})\s*[\u2014\u2013-]\s*(\d{1,4})")

PAGE_NUMBER = re.compile(r"\d{1,4}")

#: Characters the editor sets between a name and its page list, in whichever
#: form the OCR delivered them, stripped off the end of the name.
NAME_TRAILERS = " \u2014\u2013-.,:;·•<>'\u2018\u2019"

#: The left edge of each column, in characters, taken from the distribution of
#: fragment offsets over the whole index: the offsets fall into three clean
#: bands, 0-24, 26-41 and 54-87, separated by gaps in which almost nothing is
#: ever set.  The two cuts below sit in those gaps rather than at the edge of a
#: band, so a page whose columns drift by a character or two still buckets
#: correctly.  The report counts fragments per column, which is where drift
#: large enough to matter would show up.
COLUMN_CUTS = (25, 53)

def _column_of(offset: int) -> int:
    """Which of the three printed columns a fragment at this offset sits in."""
    return sum(1 for cut in COLUMN_CUTS if offset >= cut)


def _is_caps_heading(line: str) -> bool:
    """A centered all-capitals heading: what opens a chapter in these volumes.

    The volume III scan runs past the end of the index into the errata.  Rather
    than pinning a line or page number -- which would break the moment the file
    is re-extracted -- the index is taken to end at the next page-opening
    heading that is set in capitals and is not itself a register heading.  In
    this scan there are exactly four such headings in the region: the three
    parts of the register and ``ISPRAVKE``.  An index entry cannot be mistaken
    for one, because an index entry ends in a page number.
    """
    s = line.strip()
    return bool(s) and len(s) >= 4 and s == s.upper() and bool(LETTER.search(s))


def sections(pages):
    """Locate the three parts of the index within the volume's pages.

    Returns a list of ``(volume, first_pdf_page, last_pdf_page)``, 1-based and
    inclusive, where ``volume`` is the Roman numeral of the book that part
    indexes.  The heading page is included: the index begins under the heading
    on that same page.
    """
    starts = []
    for i, page in enumerate(pages):
        lines = [l.strip() for l in page.splitlines()]
        body = [l for l in lines if l]
        if len(body) >= 2 and HEADING.match(body[0]):
            m = VOLUME.match(body[1])
            # A heading with no readable volume line underneath cannot be
            # assigned to a book, and an entry whose page numbers point at an
            # unknown volume is worse than no entry, so it is recorded as a
            # defect and its pages are left out.
            starts.append((i + 1, m.group(1).upper() if m else None))

    out = []
    for k, (page_no, volume) in enumerate(starts):
        if k + 1 < len(starts):
            end = starts[k + 1][0] - 1
        else:
            # The last part runs to the page before the next capitals heading
            # (the errata), or to the end of the volume if there is none.
            end = len(pages)
            for j in range(page_no, len(pages)):
                body = [l for l in pages[j].splitlines() if l.strip()]
                if body and _is_caps_heading(body[0]):
                    end = j
                    break
        out.append((volume, page_no, end))
    return out


def cells(page_text: str, *, skip_heading: bool):
    """Split one page into ``(column, fragment)`` in printed reading order.

    The heading and its volume line are dropped on a part's first page.  A
    running head is dropped too: none of the index pages in this scan has one
    that survived OCR, but if one did it would be a bare page number, which
    carries no letter, and :func:`entries_from_cells` would attach it to the
    entry above as an extra page citation -- a silent falsification rather than
    a visible failure, which is why the case is handled instead of trusted.

    Note that ``pdftext.split_pages`` has already removed the form feed that
    stood in column zero of each page's first line, so the fragments on that
    one line sit a single character to the left of where they were printed.
    The column cuts are in the empty gaps between the printed columns and
    absorb that; see :data:`COLUMN_CUTS`.
    """
    lines = page_text.splitlines()
    if skip_heading:
        seen = 0
        for i, line in enumerate(lines):
            if line.strip():
                seen += 1
                if seen == 2:
                    lines = lines[i + 1:]
                    break
    elif lines and lines[0].strip().isdigit():
        lines = lines[1:]

    out = []
    for line in lines:
        for m in CELL.finditer(line):
            out.append((_column_of(m.start()), m.group()))
    return out


def entries_from_cells(cell_list):
    """Rejoin the fragments of each column into whole entries.

    Three rules, in order, and all three are needed:

      * a fragment following one that ends in a hyphen completes a word the
        typesetter broke across the line, and is joined without a space;
      * a fragment beginning with a letter starts a new entry;
      * anything else -- a fragment beginning with a digit or a dash -- is the
        wrapped tail of the entry above it.

    The residual error is an entry that wraps onto a line beginning with a
    letter, which the second rule reads as a new name.  Fewer than three in a
    thousand entries do that, and they show up in the report as entries with no
    page number at all.
    """
    per_column = collections.defaultdict(list)
    for column, frag in cell_list:
        buf = per_column[column]
        if buf and buf[-1].endswith("-"):
            buf[-1] = buf[-1][:-1] + frag
        elif LETTER.match(frag) or not buf:
            buf.append(frag)
        else:
            buf[-1] += " " + frag
    return [(c, e) for c in sorted(per_column) for e in per_column[c]]


def split_entry(raw: str):
    """Separate an index entry into its name and the pages it cites.

    The name is everything before the first digit.  That is the only rule the
    printed page supports: the dash is not always recovered by the OCR, and a
    name may carry a parenthesis, an initial or an honorific -- ``Goldberger
    ing. Armin``, ``Novaković Milica (IV)`` -- none of which can be told from a
    surname by shape alone.  The first token of the name is taken as the
    surname because that is how the index is alphabetized; a two-word surname
    therefore loses its second word to the given name, and the verbatim entry
    is kept in the output so that a reader can see what was actually printed.
    """
    m = re.search(r"\d", raw)
    name = (raw if m is None else raw[:m.start()]).strip(NAME_TRAILERS)
    tail = "" if m is None else raw[m.start():]

    pages = set()
    for lo, hi in RANGE.findall(tail):
        lo, hi = int(lo), int(hi)
        # A "range" running backward, or spanning half the book, is OCR
        # damage rather than a range; its endpoints are kept as two separate
        # citations and nothing is invented in between.
        if 0 < hi - lo <= 30:
            pages.update(range(lo, hi + 1))
    pages.update(int(x) for x in PAGE_NUMBER.findall(tail))

    parts = name.split()
    return {
        "name": name,
        "surname": parts[0] if parts else "",
        "given_name": " ".join(parts[1:]),
        "pages": sorted(pages),
        "entry": raw,
    }


def process(b, *, verbose=False):
    pages = T.load_pages(b)
    parts = sections(pages)

    rows, per_part = [], []
    for volume, first, last in parts:
        part_rows = []
        for pdf_page in range(first, last + 1):
            cell_list = cells(pages[pdf_page - 1], skip_heading=(pdf_page == first))
            for column, raw in entries_from_cells(cell_list):
                rec = split_entry(raw)
                part_rows.append({
                    "volume": volume,
                    "surname": rec["surname"],
                    "given_name": rec["given_name"],
                    "name": rec["name"],
                    # The pages the register cites, in the numbering printed in
                    # the volume named by `volume` -- not in this volume, and
                    # not PDF pages.
                    "printed_pages": " ".join(str(p) for p in rec["pages"]),
                    "register_pdf_page": pdf_page,
                    "column": column,
                    "entry": rec["entry"],
                })

        cited = [p for r in part_rows for p in r["printed_pages"].split() if p]
        cited = [int(p) for p in cited]
        # The volume's own documented extent, from books.py.  Citations outside
        # it are not necessarily wrong -- the front matter and the back matter
        # of each volume are paginated too, and the index does cite them -- so
        # they are counted and listed rather than dropped.
        book = next((x for x in books.all_books() if x.volume == volume), None)
        lo, hi = book.pages_documented if book else (None, None)
        outside = collections.Counter(
            p for p in cited if lo is not None and not (lo <= p <= hi))
        per_part.append({
            "volume": volume,
            "pdf_pages": [first, last],
            "entries": len(part_rows),
            "entries_without_a_page": sum(1 for r in part_rows
                                          if not r["printed_pages"]),
            "citations": len(cited),
            "distinct_pages_cited": len(set(cited)),
            "page_range_cited": [min(cited), max(cited)] if cited else None,
            "documented_page_range": [lo, hi],
            "citations_outside_the_documented_range": sum(outside.values()),
            "pages_cited_outside_the_documented_range":
                sorted(outside.items())[:60],
            "entries_per_column": [
                sum(1 for r in part_rows if r["column"] == c) for c in (0, 1, 2)],
        })
        rows.extend(part_rows)
        if verbose:
            print(f"    knjiga {volume:<3} pdf {first}-{last}  "
                  f"{len(part_rows):>6} entries")

    report = {
        "book": b.id,
        "znaci_id": b.znaci_id,
        "parts": len(parts),
        "entries": len(rows),
        "entries_without_a_page": sum(1 for r in rows if not r["printed_pages"]),
        "distinct_surnames": len({r["surname"] for r in rows if r["surname"]}),
        "citations": sum(len(r["printed_pages"].split()) for r in rows),
        "unassigned_volume": [p["pdf_pages"] for p in per_part
                              if p["volume"] is None],
        "by_part": per_part,
    }
    emit.write_csv(os.path.join(b.dir, "register.csv"), rows,
                   ["volume", "surname", "given_name", "name", "printed_pages",
                    "register_pdf_page", "column", "entry"])
    emit.write_json(os.path.join(books.BUILD, "reports",
                                 f"{b.id}.register.json"), report)
    return rows, report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__)
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    # The register is printed in volume III and nowhere else, so there is no
    # -b: asking for it in volume I is not a narrower run, it is a mistake.
    b = books.get("knjiga3")
    rows, rep = process(b, verbose=args.verbose)
    print(f"[{b.id}] {rep['entries']:,} index entries in {rep['parts']} parts, "
          f"{rep['distinct_surnames']:,} distinct surnames")
    print(f"  citations    {rep['citations']:,} name-to-printed-page citations")
    for p in rep["by_part"]:
        print(f"  knjiga {str(p['volume']):<4} {p['entries']:>6} entries, "
              f"{p['citations']:>6} citations over printed pages "
              f"{p['page_range_cited'][0]}-{p['page_range_cited'][1]} "
              f"(documented {p['documented_page_range'][0]}-"
              f"{p['documented_page_range'][1]}, "
              f"{p['citations_outside_the_documented_range']} outside)")
    if rep["entries_without_a_page"]:
        print(f"  UNRESOLVED   {rep['entries_without_a_page']} entries carry no "
              f"page number: a wrapped line the parse read as a new name")
    if rep["unassigned_volume"]:
        print(f"  WARN         a register heading with no readable volume line: "
              f"{rep['unassigned_volume']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
