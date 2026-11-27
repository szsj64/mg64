#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stage 2 -- lift the text layer off the znaci.org rosters, page by page.

    python3 -m acquire.znaci.extract              # all 46 rosters
    python3 -m acquire.znaci.extract -r 835 -v
    python3 -m acquire.znaci.extract -k victim

Writes, per roster:
    build/znaci/text/<id>.layout.txt    the whole roster, ``\\f`` between pages
    build/znaci/text/<id>.pagemap.json  where every page came from, and how
                                        much of the book has usable text

WHY THIS STAGE EXISTS AT ALL
----------------------------
Forty-six books need forty-six parsers, and every one of those parsers wants
the same two things first: the text of a page, and the ability to say which
page it was.  Doing that once, here, is what keeps the per-roster modules to
the part that is genuinely particular to their book.  Nothing in this file
knows anything about rosters, names or layouts; it stops at "here is page 214,
it came from part 3 of the scan, and it has 1,904 characters on it".

``pdftotext -layout`` is used and not a flat extractor, for the same reason
:mod:`acquire.miletic.extract` gives: several of these rosters are tables held
together by whitespace alignment alone, and the layout mode is the only thing
that makes them parseable.  A fallback that silently produced flat text would
turn an obvious failure into a quiet one.

THE PAGE NUMBERING, WHICH IS THE ONE THING HERE THAT COULD GO WRONG QUIETLY
--------------------------------------------------------------------------
Thirty-nine of the rosters are a single file and need no thought.  The other
seven are served split -- by district, by chapter, or simply by size -- and one
of them, ``bs``, comes in twenty-three pieces.  For those, a page number means
nothing until it is said what it is a number *of*.

The convention adopted is: pages are numbered from 1 across the whole roster,
in the order :attr:`Roster.parts` lists them, which is the order the book is
served in and therefore the order it reads in.  ``pages`` in the page map then
records, for each part, the half-open span of global page numbers it
contributed, so any global page can be turned back into (file, page within
that file) -- which is what a reader checking a record against the scan needs,
because the scan they can download is the part, not the concatenation.

The alternative -- per-part numbering with the part id carried alongside --
was rejected because it makes every downstream page reference a pair, and a
pair whose first element is optional for thirty-nine of the forty-six rosters
is a pair that will be dropped somewhere.

THE ONE SOURCE THAT IS NOT A PDF
--------------------------------
Source 31 is served as a Word-exported HTML page.  The registry marks it by
leaving ``pages_pdf`` unset (see :mod:`acquire.znaci.rosters`), and this stage
reads that absence the same way :mod:`acquire.znaci.download` does.  It has no
pages in any physical sense, so it is written as a single page: inventing page
breaks at some character count would be inventing evidence.

WHAT IS *NOT* DONE HERE
-----------------------
The printed page number -- the one on the page of the book -- is not derived.
It is not needed by this stage, it differs per roster, and on these scans the
running head is the least legible line there is; the same reasoning is set out
at greater length in :mod:`linkkit.pdftext`.  Where a parser needs it, it is
the parser's business, because only the parser knows where its own book's
front matter ends.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
from typing import Dict, List, Optional

from acquire.znaci import rosters as R
from linkkit import emit, pdftext as T

#: Where this stage writes.  Kept under ``build/znaci/`` rather than beside the
#: Miletić text in ``build/text/`` so that a roster id can never collide with a
#: book id: the two registries are maintained separately and both name their
#: files after znaci.org ids.
TEXT_DIR = os.path.join(R.BUILD, "znaci", "text")

#: Below this, a page is treated as carrying no usable text.  Same value as
#: :func:`linkkit.pdftext.text_coverage` defaults to, restated so that changing
#: it here is a deliberate act and not a side effect of editing that module.
MIN_CHARS_PER_PAGE = 200

#: A roster whose text layer is thinner than this is reported.  It is a
#: WARNING and not a failure: a poorly OCR'd scan is a property of the file
#: znaci.org serves, and the pipeline's job is to say so, not to pretend the
#: page is empty or to stop.
COVERAGE_WARN = 0.90


def text_path(r: R.Roster) -> str:
    return os.path.join(TEXT_DIR, f"{r.id}.layout.txt")


def pagemap_path(r: R.Roster) -> str:
    return os.path.join(TEXT_DIR, f"{r.id}.pagemap.json")


# --------------------------------------------------------------- the HTML one

#: ``<meta ... charset=windows-1250>`` in the head, in any of the spellings
#: Word has used over the years.  The declared encoding is preferred over a
#: hard-coded guess because the guess would be right for one file and silently
#: wrong for a second one added later.
_CHARSET_RE = re.compile(rb"charset\s*=\s*[\"']?([\w-]+)", re.I)

#: Word exports one paragraph per fighter as ``<p class=MsoNormal>``.  Matching
#: the class rather than any ``<p>`` is what keeps the page furniture out.
_PARA_RE = re.compile(r"<p[^>]*class=[\"']?MsoNormal[\"']?[^>]*>(.*?)</p>",
                      re.S | re.I)
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"[\s\u00a0]+")


def _html_to_pages(raw: bytes) -> List[str]:
    """Decode a Word-exported roster page into this stage's one-page output.

    Tags are stripped to the EMPTY string and not to a space.  That looks like
    a detail and is not: Word splits a word across ``<span>`` elements at every
    change of character formatting, and on this file it does so *inside*
    diacritics -- ``MILJEVI</span><span>Ć</span>``.  Replacing the tags with
    spaces would turn that surname into two tokens, one of which is a lone
    ``Ć``, in the field the linkage blocks on first.  Word-spacing is carried
    by the entities and literal spaces in the text, which survive.
    """
    m = _CHARSET_RE.search(raw[:4096])
    encoding = m.group(1).decode("ascii", "replace") if m else "windows-1250"
    try:
        text = raw.decode(encoding, errors="replace")
    except LookupError:
        # An encoding Python does not know is a fact worth failing on rather
        # than papering over: the alternative is a file of replacement
        # characters that parses to plausible-looking rubbish.
        raise RuntimeError(f"unknown charset declared in the HTML: {encoding!r}")

    lines = []
    for chunk in _PARA_RE.findall(text):
        s = html.unescape(_TAG_RE.sub("", chunk))
        s = _WS_RE.sub(" ", s).strip()
        if s:
            lines.append(s)
    return ["\n".join(lines)]


# --------------------------------------------------------------- the PDF ones

def _pdf_part_pages(part: R.Part) -> List[str]:
    """Extract one part and return its pages, index 0 == its own page 1."""
    return T.split_pages(T.extract_layout(part.path))


# --------------------------------------------------------------- the stage

def process(r: R.Roster, *, overwrite: bool = False,
            verbose: bool = False) -> Dict[str, object]:
    """Extract one roster and write its text and page map.

    Returns the page map, which is also what the caller prints.  The text file
    is rewritten whole rather than appended to, so a run interrupted halfway
    through a multipart roster leaves a short file and a *missing* page map,
    which the next run replaces -- rather than a long file that looks complete.
    That pairing is also what makes the reuse below safe: the page map is
    written last, so its presence is the signal that the text beside it is
    complete.  Reuse is by existence and not by timestamp, exactly as
    :mod:`acquire.miletic.extract` does it; ``-w`` forces a re-extraction, and
    a build directory that has been meddled with is the reader's problem, not
    something this stage can detect.
    """
    if not overwrite and os.path.exists(text_path(r)) \
            and os.path.exists(pagemap_path(r)):
        if verbose:
            print(f"  {text_path(r)} exists; reusing")
        with open(pagemap_path(r), encoding="utf-8") as fh:
            return json.load(fh)

    parts_report: List[Dict[str, object]] = []
    pages: List[str] = []

    for p in r.parts:
        if not os.path.exists(p.path):
            raise FileNotFoundError(
                f"{r.id}: {p.path} is not in the build. Run "
                f"`python3 -m acquire.znaci.download -r {r.id}` first.")
        if verbose:
            print(f"  {p.filename}")

        if p.pages_pdf is None:
            with open(p.path, "rb") as fh:
                part_pages = _html_to_pages(fh.read())
        else:
            part_pages = _pdf_part_pages(p)

        first = len(pages) + 1
        pages.extend(part_pages)
        parts_report.append({
            "filename": p.filename,
            "label": p.label,
            "pages_pinned": p.pages_pdf,
            "pages_extracted": len(part_pages),
            # Half-open in the usual sense would be tidier, but these numbers
            # are quoted at readers who will look them up in a PDF viewer, and
            # a viewer's last page is inclusive.
            "first_page": first,
            "last_page": len(pages),
        })

    # Written unconditionally: reaching here means the reuse test above
    # declined, so whatever is on disk is either absent or unaccompanied by a
    # page map and must not be kept.
    out = text_path(r)
    emit.ensure_dir(os.path.dirname(out))
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(T.FORMFEED.join(pages))

    cov = T.text_coverage(pages, min_chars=MIN_CHARS_PER_PAGE)
    report = {
        "roster": r.id,
        "kind": r.kind,
        "script": r.script,
        "title": r.title,
        "pages_pinned": r.pages_pdf,        # None for the HTML source
        "pages_extracted": len(pages),
        "parts": parts_report,
        "coverage": cov,
    }
    emit.write_json(pagemap_path(r), report)
    return report


def load_pages(r: R.Roster) -> List[str]:
    """Read back what :func:`process` wrote.  What every parser starts from."""
    with open(text_path(r), encoding="utf-8") as fh:
        return T.split_pages(fh.read())


def page_source(report: Dict[str, object], page: int) -> Optional[Dict[str, object]]:
    """Which file, and which page of it, a global page number refers to.

    This is the whole point of recording the spans, and it is here rather than
    in the caller so that the arithmetic is written once.  Returns ``None`` for
    a page outside the roster, because asking is legitimate -- a parser that
    over-reads should get an answer it can test, not an exception.
    """
    for part in report["parts"]:                      # type: ignore[index]
        if part["first_page"] <= page <= part["last_page"]:
            return {"filename": part["filename"],
                    "label": part["label"],
                    "page_in_part": page - part["first_page"] + 1}
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("-r", "--roster", action="append",
                    help="roster id; repeatable; default is all of them")
    ap.add_argument("-k", "--kind", choices=("combat", "victim", "mixed"),
                    help="restrict to one kind of roster")
    ap.add_argument("-w", "--overwrite", action="store_true",
                    help="re-extract rosters whose text file already exists")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    chosen = R.by_kind(args.kind) if args.kind else R.resolve(args.roster)
    if args.kind and args.roster:
        wanted = set(args.roster)
        chosen = [r for r in chosen if r.id in wanted]

    rc = 0
    for r in chosen:
        print(f"[{r.id}] {r.citation}")
        rep = process(r, overwrite=args.overwrite, verbose=args.verbose)
        cov = rep["coverage"]
        print(f"  pages       {rep['pages_extracted']} extracted from "
              f"{len(rep['parts'])} part(s)"
              + (f" (pinned {rep['pages_pinned']})"
                 if rep["pages_pinned"] is not None else " (served as HTML)"))
        print(f"  text layer  {cov['pages_with_text']}/{cov['pages']} pages "
              f"({cov['coverage']:.1%})")

        # A page count that differs from the pin means the file on disk is not
        # the file that was measured, which the SHA-256 check in `download`
        # should already have caught -- so reaching here means something is
        # wrong with the extractor, not with the download, and it is worth an
        # exit code rather than a line of output.
        if (rep["pages_pinned"] is not None
                and rep["pages_extracted"] != rep["pages_pinned"]):
            print("  FAIL page count differs from the pin in rosters.py")
            rc = max(rc, 2)
        if cov["coverage"] < COVERAGE_WARN:
            print(f"  WARN thin text layer ({cov['coverage']:.1%}); pages "
                  f"{cov['first_page_with_text']}-{cov['last_page_with_text']} "
                  f"carry text")
    return rc


if __name__ == "__main__":
    sys.exit(main())
