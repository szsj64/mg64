#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Download Anna Pizzuti's database of foreign Jews interned in Italy.

    python3 -m acquire.crossref.pizzuti.download -o build/crossref/pizzuti/pages -v

The database is a paged HTML result set: 33 pages, each carrying a slice of the
records, and there is no bulk export.  This stage saves the pages verbatim;
``extract`` reads them and ``translate`` maps the Italian field names onto the
keys :mod:`sources.crossref` expects.

Two things about the way this fetches, both deliberate.

The client identifies itself honestly.  It does not send a browser's
user-agent string, which is a way of telling a site that a person is browsing
when a script is scraping; it says what it is.  If the site
declines to serve it, that is the site's decision to make, and the answer is to
ask Anna Pizzuti for the data rather than to disguise the request.

It waits two seconds between pages, and it resumes.  A page already on disk is
not requested again, so an interrupted run costs the site nothing on the second
attempt.  This is a personal research site maintained by one person; 33 pages
is a small imposition, and it should stay small.
"""

import argparse
import os
import time

import requests

BASE_URL = "https://www.annapizzuti.it/database/ricerca.php"

#: The result set was 33 pages when the published data was collected.  If the
#: database has grown, this number is wrong and the run will silently stop
#: short -- check the page count against the site before trusting a re-run.
TOTAL_PAGES = 33

#: Seconds between requests.
DELAY = 2

HEADERS = {
    # An honest identification: what the client is, and why it is here.
    "User-Agent": "academic-oa-fetch/1.0 (research; historical record linkage)",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def download_pages(output_dir, verbose=False, total_pages=TOTAL_PAGES,
                   delay=DELAY):
    os.makedirs(output_dir, exist_ok=True)
    session = requests.Session()
    session.headers.update(HEADERS)
    for page in range(1, total_pages + 1):
        output_path = os.path.join(output_dir, f"page_{page}.html")
        # resume rather than re-request: see the module docstring
        if os.path.exists(output_path):
            if verbose:
                print(f"Page {page} already downloaded, skipping.")
            continue
        url = f"{BASE_URL}?page={page}"
        if verbose:
            print(f"Downloading page {page}/{total_pages}: {url}")
        response = session.get(url, timeout=30)
        response.raise_for_status()
        # written as bytes: the page declares its own encoding, and re-encoding
        # it here would be this script's opinion rather than the site's
        with open(output_path, "wb") as fh:
            fh.write(response.content)
        time.sleep(delay)
    if verbose:
        print(f"All {total_pages} pages downloaded to {output_dir}")


def main():
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    parser.add_argument("-o", "--output", required=True,
                        help="Output directory for the HTML pages.")
    parser.add_argument("-n", "--pages", type=int, default=TOTAL_PAGES,
                        help=f"Number of result pages (default {TOTAL_PAGES}).")
    parser.add_argument("-d", "--delay", type=float, default=DELAY,
                        help=f"Seconds between requests (default {DELAY}).")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()
    download_pages(args.output, args.verbose, args.pages, args.delay)


if __name__ == "__main__":
    main()
