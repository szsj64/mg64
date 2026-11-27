# -*- coding: utf-8 -*-
"""Download Romano, *Jevreji Jugoslavije 1941-1945*, part IV (the name list).

    python3 -m acquire.crossref.romano.download -o build/crossref/romano/jr.pdf -v

What this fetches
-----------------
znaci.org publishes the volume in five parts.  This module wants part IV,
``191_4.pdf`` -- the *Spisak ucesnika u NOR*, the roster of named individuals
that :mod:`acquire.crossref.romano.extract` reads.  Parts I-III are the
narrative and part V is the index; none of them is parsed here.  Cite the
printed edition, never the site: the site is how the scan was obtained, not
what the record is.

Why this file is pinned
-----------------------
This is a fixed file at a stable address, which is exactly the case the
project's pinning rule exists for: as the README states for every fixed-file
source, the file's SHA-256 is recorded and checked on arrival.

``EXPECTED_SHA256`` was established three independent ways, which
is worth recording because a pin is only as good as the evidence behind it:

* the live file at ``PDF_URL``;
* a local copy taken separately and for a different purpose;
* the Wayback capture named in ``ARCHIVE_URL``.

All three are byte-identical, and the Wayback CDX index reports the same
content digest for every capture of this URL back to 2023-08-24, so the file
has been stable upstream for over a year.  The bytes are also checked to end in
``%%EOF``, because at least one other PDF on this host (``/00003/513.pdf``) is
served truncated with a ``Content-Length`` that matches the truncation -- a
size check alone would pass it, and the parse would then succeed on half a book.

A mismatch here is not necessarily an error.  znaci.org could re-scan the
volume, and a better scan would be an improvement.  But it would be a
*different* artifact from the one the published extraction was made from, so
this stops the run and asks to be looked at rather than silently re-parsing.
"""

import argparse
import hashlib
import os

import requests

#: Live location of part IV.
PDF_URL = "https://znaci.org/00001/191_4.pdf"

#: Wayback fallback.  This is a *real* capture timestamp resolved from the CDX
#: API and verified byte-for-byte against the live file, not a date prefix.
#: ``id_`` asks for the original bytes rather than Wayback's rewritten viewer.
#: Do not invent a timestamp here: Wayback silently redirects an invented one
#: to the nearest capture, so a fabricated value appears to work and then
#: quietly drifts to a different file.  The previous value was ``/web/2024/``,
#: a date prefix, which resolves to whichever 2024 capture Wayback prefers.
ARCHIVE_URL = ("https://web.archive.org/web/20241211034436id_/"
               "https://znaci.org/00001/191_4.pdf")

#: SHA-256 and size of the file the published extraction was made from.
EXPECTED_SHA256 = "9f88833fc054d966baf760fbbde2cf305cafca1f2b01cd6647c9d92ad113d505"
EXPECTED_SIZE = 3794859

#: An honest client identification.  Not a browser string: if a host declines
#: to serve a script that says what it is, that is the host's decision to make.
HEADERS = {
    "User-Agent": "academic-oa-fetch/1.0 (research; historical record linkage)",
    "Accept": "application/pdf,*/*;q=0.8",
}

CHUNK = 8192


def sha256_of(path):
    """Digest a file without reading all 3.8 MB into memory at once."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def _ends_with_eof(path):
    """Whether the file ends in a PDF trailer, read from the last few bytes."""
    with open(path, "rb") as fh:
        fh.seek(max(0, os.path.getsize(path) - 64))
        return b"%%EOF" in fh.read()


def download_pdf(url, output_path, overwrite=False, verify=True, verbose=False):
    """Fetch ``url`` to ``output_path``, then check it is the expected file.

    Skips the download if the file is already there and already correct, so an
    interrupted run costs the server nothing on the second attempt.  Writes to
    ``.part`` first and renames, so an interrupted *write* never leaves a
    truncated PDF where a later stage would read it as a complete book -- which
    is the failure this host has actually been observed to produce.
    """
    if os.path.exists(output_path) and not overwrite:
        # Re-check rather than trusting the filename: a half-written or wrong
        # file is worse than no file, because the parse would succeed on it.
        if not verify or sha256_of(output_path) == EXPECTED_SHA256:
            if verbose:
                print(f"{output_path} already present and verified; skipping.")
            return output_path
        raise SystemExit(
            f"{output_path} exists but does not match the expected digest.\n"
            f"Re-download with --overwrite, or inspect it -- it may be a "
            f"different scan of the same volume.")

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
                f"The downloaded file is at {tmp_path}.  If znaci.org has "
                f"re-scanned the volume, that is a different artifact from the "
                f"one the published results were computed against: look at it "
                f"before updating the pin, and re-run the extraction end to end.")
        if not _ends_with_eof(tmp_path):
            raise SystemExit(
                f"{tmp_path} has the expected digest but does not end in "
                f"%%EOF.  This host has served truncated PDFs before with a "
                f"matching Content-Length; do not parse this file.")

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
    parser.add_argument("-o", "--output", dest="output_path", default="jr.pdf",
                        help="Output PDF path (default: jr.pdf).")
    parser.add_argument("-a", "--archive", action="store_true",
                        help="Fetch the pinned Wayback capture instead of the "
                             "live file.")
    parser.add_argument("-w", "--overwrite", action="store_true",
                        help="Re-download even if the file is already present.")
    parser.add_argument("--no-verify", dest="verify", action="store_false",
                        help="Skip the digest check.  Only for inspecting a "
                             "file that has changed upstream.")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="Enable verbose output.")
    args = parser.parse_args()

    url = ARCHIVE_URL if args.archive else PDF_URL
    download_pdf(url, args.output_path, overwrite=args.overwrite,
                 verify=args.verify, verbose=args.verbose)


if __name__ == "__main__":
    main()
