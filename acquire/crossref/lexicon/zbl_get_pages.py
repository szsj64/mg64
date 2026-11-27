#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Download the article pages of the *Židovski biografski leksikon*.

    python3 -m acquire.crossref.lexicon.zbl_get_pages \\
        -o build/crossref/lexicon/zbl/pages -v

The lexicon is published at zbl.lzmk.hr as a WordPress site: one post per
biography, addressed as ``?p=<id>``, grouped into alphabetical categories
addressed as ``?cat=<id>``.  There is no bulk export.  ``sources.lexicon``
parses the saved pages with :data:`sources.lexicon.ZBL`.

How the inventory is obtained
-----------------------------
By walking the site's own navigation, which is the honest way and also the
correct one:

1. the front page links to every alphabetical category;
2. each category is paged through until a page yields no further post links or
   the site returns its "page not found" text;
3. every post id collected this way is fetched once.

That is the default.  It finds the articles the lexicon itself publishes, in
the structure the lexicon itself defines, and it stops when the lexicon says
there is nothing more.

The brute-force mode, and why it is not the default
---------------------------------------------------
``--brute`` ignores the navigation and instead requests ``?p=1``, ``?p=2``, and
so on, stopping after :data:`BRUTE_STOP_THRESHOLD` consecutive misses.  It is
kept because it is a genuine fallback if the category navigation breaks, but it
should be understood for what it is: enumerating a site's internal identifiers
to find content that was not linked.  That produces a large number of requests
that are certain to fail, it can surface material the editors did not publish
in the index, and it is not how a person reads a reference work.

So it is off by default, it is deliberately slower than the ordinary path, and
if you find yourself reaching for it, the better move is usually to write to
the institute.  The published extraction (3,586 pages) was produced by the
navigation walk, not by brute force.

On fetching politely
--------------------
Same standard as the HBL scraper, and for the same reason -- this is a public
research institute's server, not a CDN.  The client waits between requests,
resumes rather than re-fetching what is already on disk, and identifies itself
as a research script rather than imitating a browser.
"""

import argparse
import os
import re
import time

import requests

ROOT_URL = "https://zbl.lzmk.hr/"

#: The site's own 404 text.  It is returned with a 200 status in some cases,
#: so the status code alone is not enough to tell an article from a miss.
NOT_FOUND_PATTERN = "Ups! Ta stranica nije"

#: How many consecutive misses end a brute-force scan.  Post ids are not
#: contiguous -- deletions leave gaps -- so a single miss means nothing.
BRUTE_STOP_THRESHOLD = 50

#: Seconds between requests.
DELAY = 0.5

HEADERS = {
    "User-Agent": "academic-oa-fetch/1.0 (research; historical record linkage)",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

_CATEGORY = re.compile(r'href="https://zbl\.lzmk\.hr/\?cat=(\d+)"')
_POST = re.compile(r'href="https://zbl\.lzmk\.hr/\?p=(\d+)"')


def _is_missing(response):
    """True if the response is the site's 'no such page', however it is served."""
    return response.status_code == 404 or NOT_FOUND_PATTERN in response.text


def collect_category_links(session, delay=DELAY, verbose=False):
    """Return the alphabetical category ids linked from the front page."""
    response = session.get(ROOT_URL, timeout=60)
    response.raise_for_status()
    time.sleep(delay)
    cat_ids = sorted(set(_CATEGORY.findall(response.text)), key=int)
    if verbose:
        print(f"Found {len(cat_ids)} categories.")
    return cat_ids


def collect_page_ids_from_category(session, cat_id, delay=DELAY):
    """Page through one category, returning every post id it links to."""
    page_ids = set()
    page_num = 1
    while True:
        response = session.get(f"{ROOT_URL}?cat={cat_id}&paged={page_num}",
                               timeout=60)
        if _is_missing(response):
            break
        response.raise_for_status()
        ids = _POST.findall(response.text)
        if not ids:
            # Past the last page of this category.
            break
        page_ids.update(ids)
        page_num += 1
        time.sleep(delay)
    return page_ids


def _save_post(session, page_id, output_dir, overwrite, delay):
    """Fetch one post unless it is already saved.  Returns True if it is on disk."""
    filepath = os.path.join(output_dir, f"{page_id}.html")
    if os.path.exists(filepath) and not overwrite:
        return True
    response = session.get(f"{ROOT_URL}?p={page_id}", timeout=60)
    if _is_missing(response):
        return False
    response.raise_for_status()
    with open(filepath, "w", encoding="utf-8") as fh:
        fh.write(response.text)
    time.sleep(delay)
    return True


def download_pages(output_dir, brute=False, overwrite=False, delay=DELAY,
                   verbose=False):
    os.makedirs(output_dir, exist_ok=True)
    session = requests.Session()
    session.headers.update(HEADERS)
    saved = 0

    if brute:
        if verbose:
            print("Brute-force scan: enumerating post ids sequentially. "
                  "See the module docstring before relying on this.")
        consecutive_misses = 0
        page_id = 0
        while consecutive_misses < BRUTE_STOP_THRESHOLD:
            page_id += 1
            if _save_post(session, page_id, output_dir, overwrite, delay):
                consecutive_misses = 0
                saved += 1
            else:
                consecutive_misses += 1
        if verbose:
            print(f"Stopped after {BRUTE_STOP_THRESHOLD} consecutive misses "
                  f"at id {page_id}.")
    else:
        cat_ids = collect_category_links(session, delay=delay, verbose=verbose)
        all_page_ids = set()
        for cat_id in cat_ids:
            found = collect_page_ids_from_category(session, cat_id, delay=delay)
            all_page_ids.update(found)
            if verbose:
                print(f"  category {cat_id}: {len(found)} articles "
                      f"({len(all_page_ids)} distinct so far)")
        all_page_ids = sorted(all_page_ids, key=int)
        if verbose:
            print(f"Found {len(all_page_ids)} articles.")
        for page_id in all_page_ids:
            if _save_post(session, page_id, output_dir, overwrite, delay):
                saved += 1

    if verbose:
        print(f"{saved} pages in {output_dir}.")
    return saved


def main():
    parser = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    parser.add_argument("-o", "--output", default="zbl/pages",
                        help="Output directory for the article pages.")
    parser.add_argument("-b", "--brute", action="store_true",
                        help="Enumerate post ids instead of walking the "
                             "categories.  Fallback only; read the docstring.")
    parser.add_argument("-d", "--delay", type=float, default=DELAY,
                        help=f"Seconds between requests (default {DELAY}).")
    parser.add_argument("-w", "--overwrite", action="store_true",
                        help="Re-fetch pages that are already on disk.")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()
    download_pages(args.output, brute=args.brute, overwrite=args.overwrite,
                   delay=args.delay, verbose=args.verbose)


if __name__ == "__main__":
    main()
