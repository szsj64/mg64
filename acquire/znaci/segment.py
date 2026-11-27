#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stage 3a driver -- cut each roster into entries and say what came out.

    python3 -m acquire.znaci.segment            # every registered layout
    python3 -m acquire.znaci.segment -r 769 -v  # and print the first entries

Writes, per roster:
    build/znaci/entries/<id>.jsonl   one entry per line: index, page, text

The report prints, beside each roster's own count, the number the independent
extraction's separate pass over the same file produced.  That number is NOT a
target and this stage does not try to reach it -- see the module docstring of
:mod:`acquire.znaci.layouts` for why fitting to it would hide exactly the
disagreements worth having.  It is printed because a difference of five is a
detail and a difference of five hundred is a page range that is wrong, and the
only way to tell those apart is to look.

Exit codes:
    0   every registered roster segmented
    2   a roster produced no entries at all, which always means the page range
        or the entry test is wrong rather than that the book is empty
"""

from __future__ import annotations

import argparse
import os
import sys

from acquire.znaci import extract, entries as E, layouts, rosters as R
from linkkit import emit

#: Where this stage writes.  Beside the text it reads, not under it, so that
#: deleting the entries to force a re-segmentation does not delete the text and
#: cost another forty seconds of pdftotext.
ENTRY_DIR = os.path.join(R.BUILD, "znaci", "entries")


def entries_path(roster_id: str) -> str:
    return os.path.join(ENTRY_DIR, f"{roster_id}.jsonl")


def process(r: R.Roster, layout: E.Layout):
    """Segment one roster and write its entries.  Returns them."""
    got = E.segment(extract.load_pages(r), layout)
    # ``section`` is written only by the books that have one, rather than as a
    # null on every line of every other roster.  A reader who sees the key
    # knows the volume printed more than one list and that this entry came
    # from that one; a reader who does not see it is not being told that the
    # information is missing, because there is none to have.
    emit.write_jsonl(entries_path(r.id),
                     [{"index": e.index, "page": e.page, "text": e.text}
                      | ({"section": e.section} if e.section else {})
                      for e in got])
    return got


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("-r", "--roster", action="append",
                    help="roster id; repeatable; default is every registered layout")
    ap.add_argument("-n", "--show", type=int, default=0, metavar="N",
                    help="print the first N entries of each roster")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    chosen = args.roster or sorted(layouts.LAYOUTS)
    rc = 0
    for rid in chosen:
        r = R.get(rid)
        layout = layouts.get(rid)
        got = process(r, layout)

        # The independent extraction's count is a second opinion with a known provenance.
        # Reported as a signed difference and a share, because "1,020 against
        # 1,020" and "1,020 against 1,530" want reading differently and a bare
        # pair of numbers makes the reader do the arithmetic.
        want = r.predecessor_records
        delta = len(got) - want
        print(f"[{rid}] {r.citation}")
        print(f"  entries     {len(got)} "
              f"(reference {want}, {delta:+d}, {delta / want:+.1%})")
        if got:
            # What the layout asked to be read, beside what actually produced
            # an entry.  A span whose first or last page yielded nothing is
            # the shape a page range that overshoots into the index takes, and
            # it is invisible in the total.
            # `bound_with` is walked too, because a roster whose parts are set
            # differently states some of its spans there, and a span left out
            # of this line is a span nobody is checking.
            # Roster 31 is served as HTML, which pins no page count, so the
            # fall-back span `spans` builds from it runs 1 to 0. There is
            # nothing wrong with the layout -- an HTML file has no pages for a
            # range to be stated in -- so the line says so rather than
            # printing a range that reads backward.
            asked = ", ".join(
                (f"{label}: " if label else "")
                + (f"{first}-{last}" if last >= first else "the whole file")
                for part in (layout,) + layout.bound_with
                for label, first, last in part.spans(r.pages_pdf or 0))
            # Read off min and max rather than the ends of the list: the
            # entries are in reading order, and for a roster with `bound_with`
            # that order is by part, so the last entry need not be the last
            # page.
            first_page = min(e.page for e in got)
            last_page = max(e.page for e in got)
            print(f"  pages       {first_page}-{last_page} of {asked}")
            by_section = {}
            for e in got:
                by_section[e.section] = by_section.get(e.section, 0) + 1
            if len(by_section) > 1:
                print("  sections    "
                      + ", ".join(f"{k} {v}" for k, v in by_section.items()))
        else:
            print("  FAIL no entries; the page range or the entry test is wrong")
            rc = max(rc, 2)

        for e in got[:args.show]:
            print(f"    p{e.page:<4} {e.text[:150]}")
        if args.verbose:
            print(f"  written to  {entries_path(rid)}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
