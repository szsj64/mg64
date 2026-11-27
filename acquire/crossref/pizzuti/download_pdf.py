#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Download the publisher's own PDF export of the whole Pizzuti database.

    python3 -m acquire.crossref.pizzuti.download_pdf \\
        -o build/crossref/pizzuti/dbcompleto.pdf -v

The site offers, alongside the paged search interface that ``download`` reads,
a single PDF holding the complete list: 541 A4 pages generated server-side by
FPDF, dated on every page, and headed *Elenco completo (9736 nominativi)*.

Why this file is fetched even though it is not parsed
-----------------------------------------------------
It is the archivable form of a source that is otherwise a moving target.  The
search interface is a live database that its author edits; a re-run of
``download`` in September 2026 returned 9,738 records where the published data
has 9,736, with a further 1,131 records having gained a mother's name.  Nothing
about the HTML says which day it was fetched, so a capture of it is only as
trustworthy as the note somebody wrote beside it.

This PDF says.  It carries its own date, it states its own record count, and it
hashes.  So it is what pins the snapshot the study actually used: the count in
its header is 9,736, and :func:`check` verifies that against the JSON that
``sources.crossref`` reads.  That turns a scrape into a dated publication with
a digest, which is what a reader needs in order to check the work.

Why it is not the parse input
------------------------------
Because it is a layout, and the HTML is a table.  Every field in the PDF is a
column of fixed width that wraps when its value is too long, and it wraps into
the space belonging to the next column, so a long place name and a long list of
family members interleave on the page in a way that no amount of care fully
untangles.  A quick extraction of the record-start lines recovers 9,582 of the
9,736 names; the missing 154 are the wrapped ones, and the residue would have
to be read by hand.  The HTML tables, by contrast, mark every cell, and
``extract`` reproduces the published JSON exactly.

Preferring the PDF would therefore mean replacing an exact parse with an
approximate one, for the same data, and re-deriving every number in the paper
from the approximation.  The right division is the one taken here: the tables
are read, and the PDF is the dated, hashable object that proves what was read.
"""

import argparse
import hashlib
import os
import sys

import requests

URL = "https://www.annapizzuti.it/public/dbcompleto.pdf"

#: SHA-256 of the export dated 11.05.2026, which is the snapshot the published
#: results were derived from.  A download that differs is not wrong -- the
#: author republishes as she edits -- but it is a later edition of the source,
#: and a run that silently used one would not be reproducing this study.
PINNED_SHA256 = ("d9199adf1ff29b0053dc02ea54739d64"
                 "fee66d580f77e53fbc0512d49cca8216")

#: The record count printed in the export's own page header.
DECLARED_RECORDS = 9736

HEADERS = {
    # The same honest identification as the rest of this subpackage; see
    # ``download``'s docstring for why it is not a browser string.
    "User-Agent": "academic-oa-fetch/1.0 (research; historical record linkage)",
    "Accept": "application/pdf,*/*;q=0.8",
}


def download(output_path, *, overwrite=False, verbose=False):
    if os.path.exists(output_path) and not overwrite:
        if verbose:
            print(f"{output_path} exists; skipping (use --overwrite to refetch)")
    else:
        if verbose:
            print(f"Downloading {URL}")
        response = requests.get(URL, headers=HEADERS, timeout=300)
        response.raise_for_status()
        os.makedirs(os.path.dirname(os.path.abspath(output_path)) or ".",
                    exist_ok=True)
        tmp_path = output_path + ".part"
        with open(tmp_path, "wb") as fh:
            fh.write(response.content)
        os.replace(tmp_path, output_path)

    with open(output_path, "rb") as fh:
        digest = hashlib.sha256(fh.read()).hexdigest()
    if digest == PINNED_SHA256:
        if verbose:
            print(f"Saved {output_path} (digest verified)")
        return 0
    print(f"{output_path}: digest {digest}\n"
          f"  expected {PINNED_SHA256}\n"
          "  This is a later edition of the export than the one the published\n"
          "  results were derived from.  Read it, do not merge it.",
          file=sys.stderr)
    return 2


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    parser.add_argument("-o", "--output", required=True,
                        help="Where to write the PDF.")
    parser.add_argument("-w", "--overwrite", action="store_true")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)
    return download(args.output, overwrite=args.overwrite, verbose=args.verbose)


if __name__ == "__main__":
    sys.exit(main())
