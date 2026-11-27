#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stage 1 -- download the roster scans registered in :mod:`acquire.znaci.rosters`.

    python3 -m acquire.znaci.download                 # all 46, live site
    python3 -m acquire.znaci.download -r 446 -r bs    # two of them
    python3 -m acquire.znaci.download -k victim       # one kind
    python3 -m acquire.znaci.download -a              # force the Internet Archive
    python3 -m acquire.znaci.download -n              # say what would be fetched
    python3 -m acquire.znaci.download -w -v           # re-download, verbose

Everything lands in ``build/pdf/`` and is recorded in ``build/znaci/manifest.json``
(URL used, byte count, SHA-256, and whether that SHA-256 matches the value
pinned in ``rosters.py``).  Re-running is a no-op unless ``-w`` is given.

The exit status is the point of the stage, so it is worth stating plainly:

    0   every file fetched and every SHA-256 matched its pin
    1   a table-of-contents page could not be fetched (not fatal: no roster is
        parsed out of one, they are kept for provenance)
    2   a file arrived whose SHA-256 differs from the pinned value

A 2 is not necessarily corruption.  znaci.org re-scans titles from time to
time, and a re-scan is a *different digital copy of the same book*: the page
images change, the OCR layer changes with them, and a parse of the new file is
not guaranteed to reproduce the corpus this study measured.  So the mismatch is
reported rather than silently accepted, and the response is to re-measure, not
to edit the pin.  ``-a`` fetches the Internet Archive's capture instead, which
is the way to get the copy that was pinned once the live one has moved on.
"""

from __future__ import annotations

import argparse
import os
import sys

from acquire.znaci import rosters as R
from linkkit import fetch as F
from linkkit import pdftext as T

MANIFEST = os.path.join(R.BUILD, "znaci", "manifest.json")

#: Truncation guard for the Wayback path, as a fraction of the pinned size.
#: A fixed floor cannot work here: the parts run from a 64 KB two-page leaflet
#: to a 51 MB monograph, so any single threshold is either useless at the top
#: of that range or rejects half the corpus at the bottom.  The pin gives a
#: per-file expectation, and half of it is comfortably below any real copy
#: while still catching the truncated one.
MIN_FRACTION = 0.5


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__)
    ap.add_argument("-r", "--roster", action="append", choices=sorted(R.ROSTERS),
                    metavar="ID", help="restrict to one or more rosters (default: all)")
    ap.add_argument("-k", "--kind", choices=("combat", "victim", "mixed"),
                    help="restrict to rosters of one kind")
    ap.add_argument("-a", "--archive", action="store_true",
                    help="fetch from web.archive.org instead of znaci.org")
    ap.add_argument("-w", "--overwrite", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("-n", "--dry-run", action="store_true",
                    help="list the files and the bytes involved, fetch nothing")
    ap.add_argument("--no-toc", action="store_true",
                    help="skip the HTML table-of-contents pages")
    args = ap.parse_args(argv)

    chosen = R.resolve(args.roster)
    if args.kind:
        chosen = [r for r in chosen if r.kind == args.kind]
    if not chosen:
        print("nothing selected", file=sys.stderr)
        return 1

    if args.dry_run:
        nparts = sum(len(r.parts) for r in chosen)
        nbytes = sum(r.size_bytes for r in chosen)
        for r in chosen:
            have = sum(os.path.exists(p.path) for p in r.parts)
            print(f"{r.id:<8} {r.kind:<7} {len(r.parts):>3} part(s)  "
                  f"{r.size_bytes:>12,} B  {have}/{len(r.parts)} cached  "
                  f"{r.citation[:52]}")
        print(f"\n{len(chosen)} rosters, {nparts} files, {nbytes:,} bytes")
        return 0

    rc = 0
    for r in chosen:
        print(f"[{r.id}] {r.citation}")

        for p in r.parts:
            # The registry pins a page count only for the files that are PDFs,
            # so its absence is what says "this one is served as HTML" -- there
            # is exactly one such source and it needs the PDF checks turned off
            # rather than a second code path.
            is_pdf = p.pages_pdf is not None
            rec = F.fetch(p.url, p.path, archive=args.archive,
                          min_bytes=int(p.size_bytes * MIN_FRACTION),
                          mimetype="application/pdf" if is_pdf else None,
                          overwrite=args.overwrite, verbose=args.verbose,
                          expect_sha256=p.sha256)
            if is_pdf:
                rep = T.integrity_report(p.path)
                rec["integrity"] = rep
                rec["pages_expected"] = p.pages_pdf
            F.update_manifest(MANIFEST, f"{r.id}/{p.filename}", rec)

            flag = ""
            if rec.get("sha256_match") is False:
                flag = "  [SHA-256 DIFFERS FROM PINNED VALUE]"
                rc = max(rc, 2)
            label = f" ({p.label})" if p.label else ""
            print(f"  {p.filename:<14} {rec['bytes']:>11,} B  "
                  f"{rec['sha256'][:16]}...  via {rec['source']}{label}{flag}")

            if is_pdf:
                if not rep["ok"]:
                    print(f"  WARN  integrity: eof_ok={rep['eof_ok']} "
                          f"pages={rep['pages']}")
                    rc = max(rc, 2)
                elif rep["pages"] != p.pages_pdf:
                    # A file whose bytes hash correctly cannot have a different
                    # page count, so this can only fire alongside a mismatch --
                    # it is here to say *what changed* when one does.
                    print(f"  WARN  {p.filename}: {rep['pages']} pages, "
                          f"registry says {p.pages_pdf}")
                    rc = max(rc, 2)

        if r.landing_url and not args.no_toc:
            dest = os.path.join(R.BUILD, "toc",
                                r.landing_url.rsplit("/", 1)[1])
            try:
                trec = F.fetch_text(r.landing_url, dest, archive=args.archive,
                                    overwrite=args.overwrite, verbose=args.verbose)
                F.update_manifest(MANIFEST, f"{r.id}/toc", trec)
                print(f"  {'toc':<14} {trec['bytes']:>11,} B  via {trec['source']}")
            except SystemExit as e:
                # Not fatal.  The contents pages are provenance, not input: no
                # roster is parsed out of one, and eleven of these books are
                # served without a landing page at all.
                print(f"  toc   FAILED: {e}", file=sys.stderr)
                rc = max(rc, 1)

    print(f"\nmanifest: {MANIFEST}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
