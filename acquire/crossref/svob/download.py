#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Download Melita Švob's CENDO register of Croatia's Jewish communities.

    python3 -m acquire.crossref.svob.download -o build/crossref/svob/cendo.pdf -v

What the source is
------------------
Melita Švob, *Židovi u Hrvatskoj / Jews in Croatia: Baza podataka Istraživačkog
i dokumentacijskog centra CENDO -- Korekcije i dopune* (Zagreb: CENDO, June
2021), ISBN 978-953-8338-05-2.  The back of the book prints the register itself:
one table per Jewish community, with surname-and-forename, father's name, place
and year of birth, place and year of death, and fate.  ``extract`` reads those
tables; :mod:`sources.crossref` reads what ``extract`` writes.

The two files, and which one you want
-------------------------------------
CENDO publishes the book as **two PDFs that are consecutive page ranges of one
volume**, not as two volumes:

    ``..._I_dio.pdf``    565 pages, printed pages 1-561.  Front matter and the
                         whole community-by-community register.
    ``..._II_dio.pdf``   33 pages, printed pages 562-594.  Closing commentary
                         and summary tables.  No register rows.

So ``I_dio`` is the one this module fetches, and ``II_dio`` is not fetched at
all: it contains no person records, and ``extract`` would find nothing in it.

This is worth spelling out because the file names invite exactly the wrong
guess.  The live URL, the Wayback fallback, and the default output filename
must all name ``I_dio``; if one of them says ``II_dio``, nothing else catches
it, because the fallback is rarely exercised.  The hash check below is what makes that class of
mistake fail loudly instead of silently producing an empty register.

Provenance
----------
``EXPECTED_SHA256`` is the digest of the file that produced the published
extraction (18,126 records).  It is verified after every download.  The same
bytes are also in the Wayback Machine: capture ``20240209081946`` has Wayback's
own SHA-1 digest ``XUUBL5CCPN7F2SEWJ3ASCN3OIAFHZCC2``, which is the SHA-1 of
this exact file, so the archived copy and the live copy agree.  That is why
``--archive`` is a real fallback here and not a different edition wearing the
same name.

If the publisher replaces the PDF, this script will refuse the new file rather
than extract from it quietly.  That is the intended behavior: a changed
register is a new source and needs to be looked at by a person, not merged into
old results.  Use ``--no-verify`` only to inspect what changed.
"""

import argparse
import hashlib
import os

import requests

#: Live location.  See the module docstring for why this is part I and not II.
PDF_URL = ("https://cendo.hr/documents/"
           "Melita_Svob_Zidovi_u_Hrvatskoj_2021_I_dio.pdf")

#: Wayback Machine fallback.  The timestamp is a *real* capture, resolved from
#: the CDX API, and ``id_`` asks for the original bytes rather than Wayback's
#: rewritten viewer page.  Do not invent timestamps here: Wayback silently
#: redirects an invented one to the nearest capture, which makes a fabricated
#: value look like it works and then quietly drift to a different file.
ARCHIVE_URL = ("https://web.archive.org/web/20240209081946id_/"
               "https://cendo.hr/documents/"
               "Melita_Svob_Zidovi_u_Hrvatskoj_2021_I_dio.pdf")

#: SHA-256 and size of the file the published extraction was made from.
EXPECTED_SHA256 = "bcab0cad0a46d0f2965d2c617f5d95109e5a8f1b3eafab54be0461cb2ccd4b7c"
EXPECTED_SIZE = 6427185

#: An honest client identification: what this is and why it is here.  Do not
#: replace it with a browser string -- if the site declines to serve a script,
#: that is the site's decision, and the answer is to ask CENDO for the data.
HEADERS = {
    "User-Agent": "academic-oa-fetch/1.0 (research; historical record linkage)",
    "Accept": "application/pdf,*/*;q=0.8",
}

CHUNK = 8192


def sha256_of(path):
    """Digest a file without reading all 6 MB into memory at once."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def download_pdf(url, output_path, overwrite=False, verify=True, verbose=False):
    """Fetch ``url`` to ``output_path``, then check it is the expected file.

    Skips the download if the file is already there and already correct, so an
    interrupted run costs the server nothing on the second attempt.  Writes to
    ``.part`` first and renames, so an interrupted *write* never leaves a
    truncated PDF sitting where a later stage would read it as complete.
    """
    if os.path.exists(output_path) and not overwrite:
        # Already on disk.  Re-check it rather than trusting the filename: a
        # half-written or wrong file is worse than no file.
        if not verify or sha256_of(output_path) == EXPECTED_SHA256:
            if verbose:
                print(f"{output_path} already present and verified; skipping.")
            return output_path
        raise SystemExit(
            f"{output_path} exists but does not match the expected digest.\n"
            f"Re-download with --overwrite, or inspect it -- it may be a "
            f"different printing.")

    parent = os.path.dirname(os.path.abspath(output_path))
    os.makedirs(parent, exist_ok=True)
    tmp_path = output_path + ".part"

    if verbose:
        print(f"Downloading {url}")
    response = requests.get(url, headers=HEADERS, stream=True, timeout=120)
    response.raise_for_status()
    with open(tmp_path, "wb") as fh:
        for chunk in response.iter_content(chunk_size=CHUNK):
            if chunk:
                fh.write(chunk)

    size = os.path.getsize(tmp_path)
    if verify:
        digest = sha256_of(tmp_path)
        if digest != EXPECTED_SHA256:
            # Keep the file for inspection rather than deleting the evidence,
            # but keep the ``.part`` suffix so nothing downstream reads it.
            raise SystemExit(
                f"Digest mismatch for {url}\n"
                f"  expected {EXPECTED_SHA256} ({EXPECTED_SIZE} bytes)\n"
                f"  got      {digest} ({size} bytes)\n"
                f"The downloaded file is at {tmp_path}.  If CENDO has issued a "
                f"revised register, that is a new source: look at it before "
                f"updating the pin, and re-run the extraction end to end.")

    # Atomic on POSIX: readers see either the old file or the complete new one.
    os.replace(tmp_path, output_path)
    if verbose:
        print(f"Saved {size} bytes to {output_path}"
              + (" (digest verified)" if verify else ""))
    return output_path


def main():
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    parser.add_argument("-o", "--output", dest="output_path",
                        default="cendo.pdf",
                        help="Output PDF path (default: cendo.pdf).")
    parser.add_argument("-a", "--archive", action="store_true",
                        help="Fetch the pinned Wayback capture instead of the "
                             "live file.")
    parser.add_argument("-w", "--overwrite", action="store_true",
                        help="Re-download even if the file is already present.")
    parser.add_argument("--no-verify", dest="verify", action="store_false",
                        help="Skip the digest check.  Only for inspecting a "
                             "file that has changed upstream.")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    url = ARCHIVE_URL if args.archive else PDF_URL
    download_pdf(url, args.output_path, overwrite=args.overwrite,
                 verify=args.verify, verbose=args.verbose)


if __name__ == "__main__":
    main()
