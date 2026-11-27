#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stage 1 -- download the source PDFs and their znaci.org tables of contents.

    python3 download.py                 # all books, live site, archive fallback
    python3 download.py -b knjiga2      # one book
    python3 download.py -a              # force the Internet Archive copy
    python3 download.py -w -v           # re-download, verbose

Everything lands in ``build/`` and is recorded in ``build/manifest.json``
(URL used, HTTP date, byte count, SHA-256, and whether the SHA-256 matches the
value pinned in ``books.py``).  Re-running is a no-op unless ``-w`` is given.
"""

from __future__ import annotations

import argparse
import os
import sys

from acquire import books
from linkkit import fetch as F
from linkkit import pdftext as T

MANIFEST = os.path.join(books.BUILD, "manifest.json")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__)
    ap.add_argument("-b", "--book", action="append", choices=list(books.BOOKS),
                    help="restrict to one or more books (default: all)")
    ap.add_argument("-a", "--archive", action="store_true",
                    help="fetch from web.archive.org instead of znaci.org")
    ap.add_argument("-w", "--overwrite", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("--no-toc", action="store_true",
                    help="skip the HTML table-of-contents pages")
    args = ap.parse_args(argv)

    rc = 0
    for b in books.resolve(args.book):
        print(f"[{b.id}] {b.citation}")

        rec = F.fetch(b.pdf_url, b.pdf_path, archive=args.archive,
                      pinned=b.wayback_timestamp, min_bytes=5 << 20,
                      overwrite=args.overwrite, verbose=args.verbose,
                      expect_sha256=b.sha256)
        rep = T.integrity_report(b.pdf_path)
        rec["integrity"] = rep
        F.update_manifest(MANIFEST, f"{b.id}/pdf", rec)

        flag = ""
        if rec.get("sha256_match") is False:
            flag = "  [SHA-256 DIFFERS FROM PINNED VALUE]"
            rc = max(rc, 2)
        print(f"  pdf   {rec['bytes']:>10,} B  {rec['sha256'][:16]}...  "
              f"via {rec['source']}{flag}")
        if not rep["ok"]:
            print(f"  WARN  integrity: eof_ok={rep['eof_ok']} "
                  f"pages={rep['pages']} {rep['pdfinfo_stderr'].splitlines()[:1]}")
            if b.defects:
                print("        (known defect, documented in books.py)")

        if not args.no_toc:
            try:
                trec = F.fetch_text(b.landing_url, b.toc_path,
                                    overwrite=args.overwrite, verbose=args.verbose,
                                    archive=args.archive)
                F.update_manifest(MANIFEST, f"{b.id}/toc", trec)
                print(f"  toc   {trec['bytes']:>10,} B  via {trec['source']}")
            except SystemExit as e:
                print(f"  toc   FAILED: {e}", file=sys.stderr)
                rc = max(rc, 1)

    print(f"\nmanifest: {MANIFEST}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
