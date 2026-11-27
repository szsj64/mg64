# -*- coding: utf-8 -*-
"""The text of one scanned page, as the pipeline itself read it.

    python3 -m export.pagetext miletic-I 60      # print scan page 60

:mod:`export.sourcelink` turns a citation into an address -- a PDF and a scan
page.  That address is only as good as the reader's PDF viewer, and it opens a
file of fifty megabytes to show one line of it.  This module supplies the other
half: the text of that one page, so that the exports can put the cited page in
front of the reader directly and mark the line the record was read from.

One rule governs everything here, and it is worth stating before the code
because it decides several things that would otherwise look like accidents.

**The page is shown as the pipeline read it, not as it could be read.**  What
is returned below is the extraction the build already holds -- ``pdftotext
-layout`` for the document volumes, the classified spans for the register --
never a fresh extraction made for display.  Two consequences follow, and both
are wanted.  Where the OCR is wrong the reader sees it wrong, in the same words
the parser saw, which is the only way a reader can tell a parsing mistake from
a scanning one.  And where the pipeline dropped something, the viewer drops it
too rather than quietly repairing the record with a better tool than the study
used.  A viewer that read the PDF afresh would be a second extraction, and a
second extraction is a second thing that can disagree with the paper.

The two readings
----------------
``pdftotext -layout`` keeps the printed geometry: a page that prints two
columns of names side by side comes back with the two columns side by side,
padded with spaces.  That is what the document volumes are stored as, and it is
what a reader comparing the transcription with the scan wants to see, so it is
passed through untouched and the exports print it in a fixed-width block.

The register is not stored as text at all.  :mod:`acquire.mg64` reads it into a
file of classified lines -- municipality, settlement, person -- and a parallel
file giving the file, page and column of every person line.  Walking the two
together rebuilds a page: the headings that were in force when it began, then
its own rows in printed order.  The headings are carried forward rather than
looked up, because a municipality heading appears once and governs every page
until the next one, and a page that showed only its rows would strip the place
of origin off every person on it.
"""

from __future__ import annotations

import argparse
import os
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from acquire import books, mg64 as mg64_acquire

#: How a scan's pages are to be read.  Not a guess about the file: it is which
#: of the two extractions in :mod:`acquire` produced the text the study used.
LAYOUT, SPANS = "layout", "spans"


@dataclass(frozen=True)
class Scan:
    """One scanned document the build can show pages of."""

    #: Stable slug, used as the viewer's file name and in every address that
    #: points into it.  It must not change between builds: a link written into
    #: an exported file last month has to keep working.
    key: str
    #: What the reader is looking at, in the language the work was published
    #: in.  Never translated -- it is a title.
    title: str
    #: The publisher's address for the whole PDF, as the acquisition layer
    #: holds it.  Never retyped here; see :mod:`export.sourcelink`.
    url: str
    #: Where the build keeps the file.  May well not exist: a build assembled
    #: from prepared tables rather than from downloads has the records without
    #: the scans, and that is a supported way to run this pipeline.
    pdf_path: str
    #: :data:`LAYOUT` or :data:`SPANS`.
    reading: str
    #: The path the text is read from, whichever reading applies.
    text_path: str
    #: For :data:`SPANS` only: the parallel file of page locations.
    locations_path: str = ""

    @property
    def has_pdf(self) -> bool:
        return os.path.exists(self.pdf_path)

    @property
    def has_text(self) -> bool:
        """True when this build can show the pages, not merely link to them."""
        if not os.path.exists(self.text_path):
            return False
        return not self.locations_path or os.path.exists(self.locations_path)


def scans() -> Tuple[Scan, ...]:
    """Every scan the pipeline downloads, whether or not this build has it.

    Built from the acquisition modules, so that a volume added there appears
    here without anything being retyped, and a scan whose address changes
    changes in one place.  Existence is asked separately: the caller decides
    what to do about a scan the build does not hold, and this function has no
    business deciding it for them.
    """
    out: List[Scan] = []
    for book in books.all_books():
        out.append(Scan(
            key=f"miletic-{book.volume}",
            title=f"{book.author}, {book.title}: {book.subtitle}, knj. {book.volume}",
            url=book.pdf_url,
            pdf_path=book.pdf_path,
            reading=LAYOUT,
            text_path=book.text_path,
        ))
    for component in mg64_acquire.COMPONENTS:
        out.append(Scan(
            key=f"mg64-{component}",
            title=f"\u017drtve rata 1941\u20131945: {component}",
            url=mg64_acquire.url_for(component),
            pdf_path=mg64_acquire.pdf_path(component),
            reading=SPANS,
            text_path=mg64_acquire.lines_path(component),
            locations_path=mg64_acquire.locations_path(component),
        ))
    return tuple(out)


def by_key() -> Dict[str, Scan]:
    return {scan.key: scan for scan in scans()}


# ------------------------------------------------------------ the two readings

def _layout_pages(path: str) -> List[str]:
    """The pages of a ``pdftotext -layout`` file, indexed from one.

    poppler writes a form feed *after* every page, so a file of N pages splits
    into N+1 pieces of which the last is empty.  Index 0 is padded with an
    empty string so that ``pages[n]`` is scan page ``n`` and no caller has to
    remember an offset.  Verified against the build: volume I's pagemap reports
    575 pages and first text on page 4, and the split gives 575 pieces with the
    first three empty.
    """
    with open(path, encoding="utf-8") as handle:
        pieces = handle.read().split("\f")
    if pieces and not pieces[-1].strip():
        pieces.pop()
    return [""] + pieces


def _span_pages(text_path: str, locations_path: str) -> Dict[int, List[str]]:
    """The register's pages, rebuilt from the classified lines and their locations.

    The lines file carries the structure as indentation -- no tab a
    municipality, one tab a settlement, two tabs a person -- and the locations
    file carries one ``file/page/column`` triple per person, in the same order.
    Reading them in step gives every person row a page; the two headings above
    it are whatever was last seen, which is what the printed page means by
    them.

    A row whose location is missing is dropped rather than guessed at.  The two
    files are written together by one pass of :mod:`acquire.mg64` and cannot
    normally disagree, but a truncated download can leave them ragged, and a
    person placed on the wrong page here would be a viewer confidently showing
    the wrong scan.
    """
    pages: Dict[int, List[str]] = {}
    seen: Dict[int, Tuple[str, str]] = {}
    municipality = settlement = ""
    with open(text_path, encoding="utf-8") as lines, \
            open(locations_path, encoding="utf-8") as locations:
        for line in lines:
            line = line.rstrip("\n")
            if line.startswith("\t\t"):
                triple = locations.readline().rstrip("\n").split("\t")
                if len(triple) != 3 or not triple[1].isdigit():
                    continue
                page = int(triple[1])
                if seen.get(page) != (municipality, settlement):
                    # The headings in force, reprinted at the top of the page
                    # they govern.  A reader who has followed a link into the
                    # middle of a municipality has not seen its name otherwise.
                    seen[page] = (municipality, settlement)
                    for heading in (municipality, settlement):
                        if heading:
                            pages.setdefault(page, []).append(heading)
                pages.setdefault(page, []).append("  " + line.strip())
            elif line.startswith("\t"):
                settlement = line.strip()
            elif line.strip():
                municipality, settlement = line.strip(), ""
    return pages


# ------------------------------------------------------------------ the reader

class Reader:
    """Pages of the scans this build holds, read once and kept.

    A build's exports address a thousand-odd pages spread over a handful of
    files, and re-reading a three-megabyte extraction for each of them would
    dominate the run.  The cache is per-instance rather than global so that a
    test can build one against a fixture without poisoning the next test.
    """

    def __init__(self, scan_list: Optional[Sequence[Scan]] = None):
        self._scans = {s.key: s for s in (scan_list if scan_list is not None
                                          else scans())}
        self._layout: Dict[str, List[str]] = {}
        self._spans: Dict[str, Dict[int, List[str]]] = {}

    def scan(self, key: str) -> Optional[Scan]:
        return self._scans.get(key)

    def available(self) -> Tuple[Scan, ...]:
        """The scans whose pages this build can actually show."""
        return tuple(s for s in self._scans.values() if s.has_text)

    def lines(self, key: str, page: int) -> List[str]:
        """The lines of one scan page, or an empty list.

        Empty covers every way of not having the page and deliberately does not
        distinguish them: an unknown scan, a build without the extraction, a
        page number past the end, a page the scanner captured blank.  The
        callers all do the same thing about it -- offer the address and not the
        text -- and a caller that had to tell the four apart would be deciding
        something it has no information about.
        """
        scan = self._scans.get(key)
        if scan is None or page < 1 or not scan.has_text:
            return []
        if scan.reading == LAYOUT:
            if key not in self._layout:
                self._layout[key] = _layout_pages(scan.text_path)
            pages = self._layout[key]
            text = pages[page] if page < len(pages) else ""
            return text.strip("\n").split("\n") if text.strip() else []
        if key not in self._spans:
            self._spans[key] = _span_pages(scan.text_path, scan.locations_path)
        return list(self._spans[key].get(page, ()))


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Print one page, so that a mapping can be checked against the scan by eye.

    The failure this guards against is an off-by-one, which no test can catch
    on its own: a page index that is consistently one out produces a viewer
    that is entirely plausible and entirely wrong.  The only check is a person
    opening the PDF at the same number and comparing.
    """
    ap = argparse.ArgumentParser(
        description=(__doc__ or "").strip().splitlines()[0],
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scan", nargs="?", help="Scan key, e.g. miletic-I.")
    ap.add_argument("page", nargs="?", type=int, help="Scan page number.")
    args = ap.parse_args(argv)

    reader = Reader()
    if not args.scan:
        for scan in scans():
            state = ("pages readable" if scan.has_text else
                     "PDF only" if scan.has_pdf else "not in this build")
            print(f"  {scan.key:<12} {state:<18} {scan.url}")
        return 0
    if args.page is None:
        ap.error("a page number is needed to print a page")
    lines = reader.lines(args.scan, args.page)
    if not lines:
        print(f"{args.scan}: nothing to show for scan page {args.page}")
        return 1
    print(f"----- {args.scan}, scan page {args.page} -----")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
