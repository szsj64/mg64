#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Download the article pages of the *Hrvatski biografski leksikon*.

    python3 -m acquire.crossref.lexicon.hbl_get_pages \\
        -o build/crossref/lexicon/hbl/pages \\
        -l build/crossref/lexicon/hbl/list.html -v

The lexicon is published article by article at hbl.lzmk.hr, one HTML page per
biography, and there is no bulk export.  This stage saves the pages;
``sources.lexicon`` parses them with :data:`sources.lexicon.HBL`.

How the inventory is obtained
-----------------------------
The site's *Abecedarij* (index) accepts a page-size parameter, so the whole
index can be requested as a single page rather than paged through: one request
instead of several hundred.  ``n=30000`` is comfortably above the roughly 13,100
articles currently published; if the lexicon ever passes that, the index will
come back short and the run will quietly download less than the whole work.
The count is printed for exactly that reason -- compare it against the number
the site reports before trusting a re-run.

Article links in the index carry ``class="priblizanTekst"``, and their hrefs end
in ``/clanak/<slug>``.  The slug becomes the filename, which is what lets
``sources.lexicon`` report a stable page id for every record it emits.

On fetching politely
--------------------
This is ~13,100 requests against the server of a public research institute (the
Miroslav Krleža Institute of Lexicography).  Three things follow, and none of
them is optional.

*It waits between requests.*  Without a delay the whole run would be issued as
fast as the network allowed.  That is a burst
of load a small institutional server has no reason to absorb for someone else's
research.

*It resumes.*  A page already on disk is not requested again, so an interrupted
run costs the site nothing on the second attempt.  The full run is meant to
happen once.

*It says what it is.*  The client identifies itself as a research script rather
than imitating a browser.  If the institute would rather not serve it, that is
the institute's decision, and the answer is to write to them and ask for the
data -- not to disguise the request.
"""

import argparse
import os
import re
import time

import requests

ROOT_URL = "https://hbl.lzmk.hr"

#: One index request for the whole alphabet.  ``q=%20`` matches everything,
#: ``s=0`` starts at the beginning, ``n`` is the page size.
LIST_URL = f"{ROOT_URL}/Abecedarij?q=%20&s=0&n=30000"

#: Seconds between article requests.  See "On fetching politely" above.
DELAY = 0.5

HEADERS = {
    "User-Agent": "academic-oa-fetch/1.0 (research; historical record linkage)",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

#: Index entries that point at an article carry this CSS class.  Matching the
#: opening tag and then pulling the href out of it, rather than one combined
#: pattern, keeps this working when the attribute order changes.
_LINK_TAG = re.compile(r"<a\s[^>]*class=[\"']priblizanTekst[\"'][^>]*>")
_HREF = re.compile(r"href=[\"']([^\"']*)[\"']")


def download_list_page(session, list_path, overwrite=False, verbose=False):
    """Fetch the alphabetical index, unless it is already saved."""
    if os.path.exists(list_path) and not overwrite:
        if verbose:
            print(f"Index already saved at {list_path}.")
        return
    os.makedirs(os.path.dirname(os.path.abspath(list_path)), exist_ok=True)
    if verbose:
        print(f"Downloading index to {list_path}")
    response = session.get(LIST_URL, timeout=120)
    response.raise_for_status()
    with open(list_path, "w", encoding="utf-8") as fh:
        fh.write(response.text)


def extract_hrefs(list_path):
    """Return the article hrefs listed in the saved index, in index order."""
    with open(list_path, "r", encoding="utf-8") as fh:
        html = fh.read()
    hrefs = []
    for tag in _LINK_TAG.findall(html):
        found = _HREF.search(tag)
        if found:
            hrefs.append(found.group(1))
    return hrefs


def download_pages(output_dir, list_path, overwrite=False, delay=DELAY,
                   verbose=False):
    os.makedirs(output_dir, exist_ok=True)
    session = requests.Session()
    session.headers.update(HEADERS)

    download_list_page(session, list_path, overwrite=overwrite, verbose=verbose)
    hrefs = extract_hrefs(list_path)
    if verbose:
        print(f"Index lists {len(hrefs)} articles.")

    saved = 0
    fetched = 0
    for href in hrefs:
        # ``/clanak/<slug>`` is the article; anything else in the index is
        # navigation and is skipped rather than guessed at.
        parts = href.split("/clanak/")
        if len(parts) < 2:
            continue
        filepath = os.path.join(output_dir, parts[-1])
        if os.path.exists(filepath) and not overwrite:
            saved += 1
            continue
        response = session.get(ROOT_URL + href, timeout=60)
        response.raise_for_status()
        with open(filepath, "w", encoding="utf-8") as fh:
            fh.write(response.text)
        saved += 1
        fetched += 1
        if verbose and fetched % 100 == 0:
            print(f"  fetched {fetched} ({saved}/{len(hrefs)} on disk)")
        time.sleep(delay)

    if verbose:
        print(f"{saved} pages in {output_dir} ({fetched} fetched this run).")
    return saved


def main():
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    parser.add_argument("-o", "--output", default="hbl/pages",
                        help="Output directory for the article pages.")
    parser.add_argument("-l", "--list", dest="list_path", default="hbl/list.html",
                        help="Where to save the alphabetical index.")
    parser.add_argument("-d", "--delay", type=float, default=DELAY,
                        help=f"Seconds between requests (default {DELAY}).")
    parser.add_argument("-w", "--overwrite", action="store_true",
                        help="Re-fetch pages that are already on disk.")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()
    download_pages(args.output, args.list_path, overwrite=args.overwrite,
                   delay=args.delay, verbose=args.verbose)


if __name__ == "__main__":
    main()
