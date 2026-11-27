#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stage 2 -- extract the OCR text layer and build the printed-page map.

    python3 extract.py                # all books
    python3 extract.py -b knjiga3 -v

Writes, per book:
    build/text/<znaci_id>.layout.txt   pdftotext -layout output, \\f between pages
    build/text/<znaci_id>.pagemap.json page count and text-coverage report

The printed page number of each PDF page is *not* established here.  The running
heads are the least legible line on these scans, and a modal ``pdf - printed``
offset over them is worthless (confidence 0.06; it put volume II's last page at
printed 111 when the volume runs 561-1120).  Stage 3 derives that map from the
document anchors and the printed table of contents instead.

``pdftotext -layout`` is used rather than any flat-text extractor because the
roster tables in these volumes are held together by whitespace alignment alone;
the layout mode is what makes them parseable at all.
"""

from __future__ import annotations

import argparse
import os
import sys

from acquire import books
from linkkit import emit, pdftext as T


def process(b, *, overwrite=False, verbose=False):
    if os.path.exists(b.text_path) and not overwrite:
        text = open(b.text_path, encoding="utf-8").read()
        if verbose:
            print(f"  {b.text_path} exists; reusing")
    else:
        if verbose:
            print(f"  pdftotext -layout {b.pdf_path}")
        text = T.extract_layout(b.pdf_path, b.text_path)

    pages = T.split_pages(text)
    cov = T.text_coverage(pages)

    report = {
        "book": b.id,
        "znaci_id": b.znaci_id,
        "pdf_pages_expected": b.pages_pdf,
        "pdf_pages_extracted": len(pages),
        "coverage": cov,
    }
    emit.write_json(b.pagemap_path, report)
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__)
    ap.add_argument("-b", "--book", action="append", choices=list(books.BOOKS))
    ap.add_argument("-w", "--overwrite", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    rc = 0
    for b in books.resolve(args.book):
        print(f"[{b.id}] {b.znaci_id}.pdf")
        rep = process(b, overwrite=args.overwrite, verbose=args.verbose)
        cov = rep["coverage"]
        print(f"  pages       {rep['pdf_pages_extracted']} extracted "
              f"(expected {rep['pdf_pages_expected']})")
        print(f"  text layer  {cov['pages_with_text']}/{cov['pages']} pages "
              f"({cov['coverage']:.1%}), pdf pages "
              f"{cov['first_page_with_text']}-{cov['last_page_with_text']}")
        if rep["pdf_pages_extracted"] != rep["pdf_pages_expected"]:
            print("  WARN page count differs from the value pinned in books.py")
            # a defect already documented in books.py is a property of the
            # published scan, not a failure of this run
            if not b.defects:
                rc = max(rc, 2)
        if cov["coverage"] < 0.9:
            print("  WARN text layer is incomplete; see books.py defects")
    return rc


if __name__ == "__main__":
    sys.exit(main())
