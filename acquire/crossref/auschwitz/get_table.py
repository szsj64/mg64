#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Download the transcribed Auschwitz death registrations, 1942-1943.

    python3 -m acquire.crossref.auschwitz.get_table \\
        -o build/crossref/auschwitz/Auschwitz_Death_Certificates_1942-1943.xlsx -v

What the source is
------------------
The *Sterbebücher von Auschwitz* -- the camp's own civil-registry death books --
survive only in part, and only for 1942 and mid-1943.  They were returned from
Moscow in 1989 and published by the Auschwitz-Birkenau State Museum.  The file
this module fetches is a volunteer transcription of those registrations into a
spreadsheet: 65,280 entries with surname, forename, date of birth, date of
death, birthplace, residence and religion.

:mod:`sources.crossref` explains what the register can and cannot support.  The
short version: it covers only the deaths that were *registered*, in only two of
the camp's years, so a name's absence from it means close to nothing, while a
name's presence in it is a strong, independently sourced fact.

The pinning problem, and how it is handled
------------------------------------------
This is the only one of the five sources that is fetched from a **live, mutable
document**.  A Google Sheet has no edition and no publication date; the owner
can change a cell tomorrow and nothing in the URL would show it.  That is a real
weakness of this source relative to the four printed ones, and it should be
stated rather than hidden.

Pinning the file's bytes does not work: the export is a ZIP archive that embeds
the time it was generated, so two exports of an unchanged sheet differ by a few
bytes and would fail a naive SHA-256 check for no reason at all.  What is stable
is the *content*.  So the check below digests the cell values -- every row,
tab-joined, newline-terminated, in sheet order -- and compares that.  Verified:
two exports taken months apart hash to ``EXPECTED_CONTENT_SHA256`` and agree
cell for cell across all 65,281 rows.

If the digest changes, the sheet has been edited.  That is not necessarily an
error -- transcriptions get corrected, and a correction is an improvement -- but
it does mean the register is no longer the one the published results were
computed against.  Look at what changed, then update the pin deliberately.
"""

import argparse
import hashlib
import os
import re

import openpyxl
import requests

#: The published sheet.  ``gid`` selects a tab in the browser but is ignored by
#: the export endpoint, which is why it is stripped below.
ROOT_URL = ("https://docs.google.com/spreadsheets/d/"
            "1tGFHHICtguU5_S_QuCBpW0awQIGF-X7gY30j0URRlok/edit?gid=864982580")

DEFAULT_OUTPUT_PATH = "Auschwitz_Death_Certificates_1942-1943.xlsx"

#: Name of the single worksheet, and its expected shape including the header.
SHEET_NAME = "Auschwitz"
EXPECTED_ROWS = 65281
EXPECTED_COLUMNS = 7

#: Digest of the cell contents, not of the file.  See the module docstring.
EXPECTED_CONTENT_SHA256 = (
    "0467206b2e9b1358d4a9132dff7274d20a4f1e2c43f1c8e87dbb74f372c6c981")

HEADERS = {
    # Honest client identification; see acquire.crossref.pizzuti.download.
    "User-Agent": "academic-oa-fetch/1.0 (research; historical record linkage)",
}


def content_digest(path):
    """SHA-256 of the worksheet's cell values, in sheet order.

    Deliberately not a digest of the file.  ``read_only=True`` streams the rows
    rather than building the whole workbook in memory, which matters at 65k
    rows.  Empty cells arrive as ``None`` and are normalized to the empty
    string so that a blank and a blank always hash the same way.

    Returns ``(digest, row_count, column_count)``.
    """
    # Opened as a file object rather than by path: openpyxl refuses paths whose
    # extension it does not recognize, and this is called on the ``.part`` file
    # before it is renamed into place.
    with open(path, "rb") as fh:
        workbook = openpyxl.load_workbook(fh, read_only=True)
        sheet = workbook[SHEET_NAME]
        digest = hashlib.sha256()
        rows = 0
        columns = 0
        for row in sheet.iter_rows(values_only=True):
            cells = ["" if c is None else str(c) for c in row]
            columns = max(columns, len(cells))
            rows += 1
            digest.update(("\t".join(cells) + "\n").encode("utf-8"))
        workbook.close()
    return digest.hexdigest(), rows, columns


def download_table(url=ROOT_URL, output_path=DEFAULT_OUTPUT_PATH,
                   verify=True, verbose=False):
    """Export the sheet as .xlsx and check that its contents are the pinned ones."""
    # Keep only the document part of whatever URL was given.  An edit URL, a
    # view URL and a URL with a ``gid`` fragment all name the same document;
    # the export endpoint wants the bare ``/spreadsheets/d/<id>`` prefix.
    match = re.match(r"(https://docs\.google\.com/spreadsheets/d/[^/]+)", url)
    if not match:
        raise SystemExit(f"Not a Google Sheets URL: {url}")
    export_url = match.group(1) + "/export?format=xlsx"

    if verbose:
        print(f"Exporting {export_url}")
    response = requests.get(export_url, headers=HEADERS, timeout=120)
    response.raise_for_status()

    parent = os.path.dirname(os.path.abspath(output_path))
    os.makedirs(parent, exist_ok=True)
    # Write to ``.part`` and rename, so an interrupted write never leaves a
    # truncated workbook where a later stage would read it as complete.
    tmp_path = output_path + ".part"
    with open(tmp_path, "wb") as fh:
        fh.write(response.content)

    digest, rows, columns = content_digest(tmp_path)
    if verify and (digest != EXPECTED_CONTENT_SHA256
                   or rows != EXPECTED_ROWS or columns != EXPECTED_COLUMNS):
        raise SystemExit(
            f"The sheet has changed since it was pinned.\n"
            f"  expected {EXPECTED_CONTENT_SHA256} "
            f"({EXPECTED_ROWS} rows x {EXPECTED_COLUMNS} columns)\n"
            f"  got      {digest} ({rows} rows x {columns} columns)\n"
            f"The download is at {tmp_path}.  Compare it against the pinned "
            f"version before updating EXPECTED_CONTENT_SHA256 -- the published "
            f"results were computed against the pinned contents.")

    os.replace(tmp_path, output_path)
    if verbose:
        print(f"Saved {rows} rows x {columns} columns to {output_path}"
              + (" (contents verified)" if verify else f" (digest {digest})"))
    return output_path


def main():
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    parser.add_argument("-u", "--url", default=ROOT_URL,
                        help="Google Sheets URL (default: the pinned sheet).")
    parser.add_argument("-o", "--output", default=DEFAULT_OUTPUT_PATH,
                        help=f"Output path (default: {DEFAULT_OUTPUT_PATH}).")
    parser.add_argument("--no-verify", dest="verify", action="store_false",
                        help="Skip the content check.  Use to inspect a sheet "
                             "that has changed upstream.")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()
    download_table(args.url, args.output, verify=args.verify,
                   verbose=args.verbose)


if __name__ == "__main__":
    main()
