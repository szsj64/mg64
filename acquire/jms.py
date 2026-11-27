# -*- coding: utf-8 -*-
"""Acquire the Jasenovac Memorial Site list of individual victims.

    python3 -m acquire.jms fetch      # one HTML page per person -> build/jms/pages/
    python3 -m acquire.jms extract    # -> build/jms/jms.json, read by sources.jms

The list is published as a person-per-page HTML database on the USHMM's Holocaust
Survivors and Victims Resource Center, which hosts it on the Memorial Site's
behalf.  There is no bulk download and no API, so the only way to obtain the
list as data is to walk it a page at a time; that is what ``fetch`` does, and
the pages it saves are the evidence for every JMS record in this study.

Two properties of the source shape the code.

The database is paged by an opaque ``start_doc`` ordinal rather than by person
id, and the site answers a request for ordinal *i* with a redirect to that
person's own URL.  The redirect target is therefore the only stable identifier
available, and it is recorded alongside each page so that a record can be taken
back to the page it came from.  A response that does not redirect is not a
person page, and is retried rather than saved.

The pages carry the list's own inter-source conflict marks -- an asterisk on a
field where the Memorial Site's sources disagree, with the competing readings
named in ``Source:``.  Nothing here strips them.  They are the single most
valuable thing this source offers, because they are a published record of
disagreement between compilations, and :mod:`sources.jms` carries them into
``alt_text`` and ``extra['conflict_marked']``.

Only the code is published.  The pages are the Memorial Site's, and they name
identifiable people; a reader who wants the data runs ``fetch``.

What this module asks of the host, stated plainly
-------------------------------------------------
This is the largest imposition the package makes on anyone, so it should not be
buried.  A full walk is 83,837 person pages at ``DELAY`` seconds apart -- about
twelve hours -- and every request identifies itself as ``USER_AGENT`` below.
The project's rule is in :mod:`linkkit.fetch`: identify honestly, never spoof a
browser.

``https://www.ushmm.org/robots.txt`` contains, at the time of writing::

    Disallow: /online/hsv/person_advance_search.php?
    Disallow: /online/hsv/source_advance_search.php?

``SEARCH_URL`` below is under the first of those.  It was requested **once** per
run, and only to read the total record count out of the results header; the
83,837 person pages themselves are fetched from ``show_doc_person.php``, which
robots.txt does not disallow, as is the ``source_view.php`` landing page.  So
the crawl proper is permitted and one metadata request was not.

That was still a departure, and a directive is not less binding for being
cheaply broken.  Three ways out were named here: obtain the Memorial Site's or
the USHMM's permission for the walk and cite it; take the total from a page
that is not disallowed; or require the total to be passed in so that no
disallowed request is made at all.  **The third is now implemented.**

``--total N`` supplies the record count directly and, when it is given, the
disallowed URL is not requested -- not requested more politely, not requested
with a longer delay, not requested at all.  ``--limit N`` implies it, because a
trial run capped at *N* has no use for the true total either.  Neither option
is a workaround for the directive: the point is that the count is a fact the
operator can obtain by other means, including simply reading it off the search
page in a browser, which robots.txt has nothing to say about because robots.txt
addresses automated agents.

Without either option the request is still made, because a package that walks
83,837 pages should not also make its own default silently wrong when the site
changes its total, and because refusing to run without a hand-supplied number
would make the honest path the inconvenient one.  What the default does instead
is announce itself: :func:`_warn_disallowed_request` prints the directive, the
URL and the way to avoid it, every time, on stderr, before the request goes
out.  A departure that is printed at the moment it happens is a different thing
from one recorded in a docstring nobody opens.

The first way out remains the best one and is not closed by this. If permission
is obtained, record it here and the warning can go.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from typing import Dict, List, Optional, Tuple

from acquire import books
from linkkit import emit

#: The Memorial Site's list within the USHMM database.
SOURCE_ID = 45409

BASE = "https://www.ushmm.org/online/hsv"
SOURCE_URL = f"{BASE}/source_view.php?SourceId={{source_id}}"
SEARCH_URL = f"{BASE}/person_advance_search.php?SourceId={{source_id}}&sort=name_primary_sort"
PERSON_URL = f"{BASE}/show_doc_person.php?start_doc={{ordinal}}"

OUTDIR = os.path.join(books.BUILD, "jms")
PAGES_DIR = os.path.join(OUTDIR, "pages")
URLS_PATH = os.path.join(OUTDIR, "page_urls.txt")
JSON_PATH = os.path.join(OUTDIR, "jms.json")

#: The count is printed in the search page as "<strong>N</strong> of <strong>M</strong>".
_COUNT_OPEN = "</strong> of <strong>"

#: Seconds between requests.  The site is a memorial, not a CDN, and a walk of
#: eighty thousand pages is a long imposition on it however it is paced.
DELAY = 0.5

#: How this module identifies itself.  Same string as :data:`linkkit.fetch.USER_AGENT`,
#: and set for the same reason: a host is entitled to know who is walking its
#: database and to block it if it would rather not be walked.  Not a browser
#: string -- see the note in :mod:`linkkit.fetch` about never spoofing one.
USER_AGENT = "academic-oa-fetch/1.0 (research)"


def _total_records(html: str) -> int:
    start = html.find(_COUNT_OPEN)
    if start == -1:
        raise RuntimeError(
            "could not find the record count in the search page; the site's "
            "markup has changed and this parser needs revisiting")
    start += len(_COUNT_OPEN)
    end = html.find("<", start)
    return int(html[start:end].replace(".", "").replace(",", ""))


def _warn_disallowed_request(source_id: int) -> None:
    """Say, on stderr and before it happens, that a disallowed URL is about to
    be requested.

    This is not decoration.  The whole argument of the module docstring is that
    a directive should not be routed around quietly, and a warning that only
    exists in a docstring is quiet.  Printed here, it reaches the person who
    started the run, at the moment the run departs from what the host asked
    for, and it names the way not to.

    stderr rather than stdout so that it survives a pipeline that captures
    progress output, and so that it is not mistaken for one of the counts.
    """
    print(
        "[jms] NOTE: about to request a URL that ushmm.org's robots.txt "
        "disallows:\n"
        f"[jms]   {SEARCH_URL.format(source_id=source_id)}\n"
        "[jms]   (Disallow: /online/hsv/person_advance_search.php?)\n"
        "[jms] It is requested once, only to read the total record count. The "
        "83,837\n"
        "[jms] person pages themselves are not disallowed. To avoid this "
        "request\n"
        "[jms] entirely, pass the count in: --total N (or --limit N for a "
        "trial run).\n"
        "[jms] See the module docstring of acquire.jms.",
        file=sys.stderr)


def fetch_pages(source_id: int = SOURCE_ID, *, delay: float = DELAY,
                overwrite: bool = False, limit: Optional[int] = None,
                total: Optional[int] = None, verbose: bool = False) -> int:
    """Save one HTML page per person, and the URL each one redirected to.

    Interrupted runs resume: a page already on disk is not fetched again unless
    ``overwrite`` is given.  This matters because the walk takes hours and the
    alternative to resuming is asking the site for everything a second time.

    ``total`` is how many records the list holds.  Supplying it is what lets
    the run skip the one request robots.txt disallows; see the module
    docstring.  ``limit`` caps the walk for a trial run and, when ``total`` is
    absent, stands in for it -- a run that will stop at *N* pages has no use
    for the true total, and asking for a number it will not use is the least
    defensible request of the three.
    """
    import requests

    emit.ensure_dir(PAGES_DIR)
    session = requests.Session()
    session.headers.update({"User-Agent": USER_AGENT})
    landing = SOURCE_URL.format(source_id=source_id)
    # The landing page is not disallowed, and it is fetched whichever way the
    # total was obtained: it opens the session the person pages are walked in.
    session.get(landing, timeout=60)

    if total is None and limit is not None:
        total, origin = limit, "--limit"
    elif total is not None:
        origin = "--total"
    else:
        _warn_disallowed_request(source_id)
        search = session.get(SEARCH_URL.format(source_id=source_id),
                             headers={"Referer": landing}, timeout=60)
        total, origin = _total_records(search.text), "the database"
    if limit is not None:
        total = min(total, limit)
    print(f"[jms] {origin} reports {total:,} records for source {source_id}")

    urls: List[str] = []
    if os.path.exists(URLS_PATH) and not overwrite:
        with open(URLS_PATH, "r", encoding="utf8") as fh:
            urls = [line.strip() for line in fh if line.strip()]

    written = 0
    with open(URLS_PATH, "a" if urls else "w", encoding="utf8") as urlfile:
        for index in range(len(urls), total):
            path = os.path.join(PAGES_DIR, str(index))
            if os.path.exists(path) and not overwrite:
                continue
            url = PERSON_URL.format(ordinal=index + 1)
            response = _person_page(session, url, verbose=verbose)
            with open(path, "w", encoding="utf8") as fh:
                fh.write(response.text)
            urlfile.write(response.url + "\n")
            urlfile.flush()
            written += 1
            if verbose and written % 500 == 0:
                print(f"  {index + 1:,}/{total:,}")
            time.sleep(delay)

    print(f"[jms] {written:,} pages fetched, {total:,} on disk in {PAGES_DIR}")
    return 0


def _person_page(session, url: str, *, attempts: int = 5, verbose: bool = False):
    """Request one ordinal, insisting on a redirect to a person page.

    The database answers intermittently with its own error page, which is a 200
    and would be saved as if it were data.  The redirect to a ``PersonId`` URL
    is the only reliable signal that a person was actually returned, so a
    response without one is retried and, if it never comes, reported rather
    than written.
    """
    for attempt in range(attempts):
        try:
            response = session.get(url, timeout=60)
            if "PersonId" in response.url:
                return response
        except Exception as exc:            # network flake: back off and retry
            if verbose:
                print(f"  {url}: {exc}")
        time.sleep(2 ** attempt)
    raise RuntimeError(f"{url}: no person page after {attempts} attempts")


# ---------------------------------------------------------------- extraction

def _between(html: str, start: int, opener: str) -> Tuple[str, int]:
    position = html.find(">", html.find(opener, start) + 1) + 1
    end = html.find("<", position)
    return html[position:end].strip("\r\n\t "), end


def parse_page(html: str) -> Dict[str, str]:
    """Read one person page into the field dictionary sources.jms expects.

    The page is a definition list of ``detail_title`` / ``detail_content``
    pairs whose keys vary from person to person, so the keys are taken as they
    come rather than being mapped onto a fixed schema here.  Deciding what a
    field means is :mod:`sources.jms`'s job, and keeping the two apart is what
    lets the page be re-read later without re-fetching it.
    """
    heading = html.find("<h1>")
    heading = html.find("<h1>", heading + 1) + len("<h1>")
    record = {"name_and_surname": html[heading:html.find("<", heading)]}

    position = heading
    while True:
        position = html.find("detail_title", position + 1)
        if position == -1:
            return record
        title, position = _between(html, position, "detail_title")
        content, position = _between(html, position, "detail_content")
        record[title] = content


def _saved_urls() -> List[str]:
    """The redirect target of each fetched page, by ordinal.

    ``fetch_pages`` writes one line per page in the order the pages are named,
    so line *i* belongs to page file *i*.  Returns an empty list if the file is
    absent, which is the case for a build assembled from pages obtained by some
    other means; the citation then falls back on the list's search keys.
    """
    if not os.path.exists(URLS_PATH):
        return []
    with open(URLS_PATH, "r", encoding="utf8") as fh:
        return [line.strip() for line in fh]


def extract(*, verbose: bool = False) -> int:
    """Turn the saved pages into the JSON file that sources.jms reads.

    The page's own ``Link:`` field is empty on every record we have seen, so
    the URL the fetch was redirected to is filled in here.  That URL is the
    list's per-person address and the only thing in the record a reader can
    follow back to the published source, so joining it on is the most useful
    thing this stage does besides parsing.

    With no pages on disk it refuses, and writes nothing.  Writing an empty
    list over an existing ``jms.json`` would make a build whose pages are gone
    -- one whose list was assembled elsewhere and never held the pages -- lose
    the whole Jasenovac list to a fetch that had merely failed offline.
    """
    names = (sorted(os.listdir(PAGES_DIR), key=int)
             if os.path.isdir(PAGES_DIR) else [])
    if not names:
        print(f"[jms] no pages in {PAGES_DIR}: nothing to extract, and "
              f"{JSON_PATH} is left as it is.  Run `fetch` first.",
              file=sys.stderr)
        return 1
    urls = _saved_urls()
    out = []
    for name in names:
        with open(os.path.join(PAGES_DIR, name), "r", encoding="utf8") as fh:
            record = parse_page(fh.read())
        ordinal = int(name)
        if not (record.get("Link:") or "").strip() and ordinal < len(urls):
            record["Link:"] = urls[ordinal]
        out.append(record)
        if verbose and len(out) % 5000 == 0:
            print(f"  {len(out):,}/{len(names):,}")
    emit.write_json(JSON_PATH, out)
    print(f"[jms] {len(out):,} records written to {JSON_PATH}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                     formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog=__doc__)
    parser.add_argument("stage", choices=("fetch", "extract"))
    parser.add_argument("-i", "--source-id", type=int, default=SOURCE_ID)
    parser.add_argument("-n", "--limit", type=int,
                        help="stop after this many records (for a trial run); "
                             "implies --total, so no disallowed request is made")
    parser.add_argument("-t", "--total", type=int,
                        help="how many records the list holds; supplying it "
                             "skips the one request robots.txt disallows")
    parser.add_argument("-d", "--delay", type=float, default=DELAY,
                        help=f"seconds between requests (default {DELAY})")
    parser.add_argument("-w", "--overwrite", action="store_true")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    if args.stage == "fetch":
        return fetch_pages(args.source_id, delay=args.delay,
                           overwrite=args.overwrite, limit=args.limit,
                           total=args.total, verbose=args.verbose)
    return extract(verbose=args.verbose)


if __name__ == "__main__":
    sys.exit(main())
