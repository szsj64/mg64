# -*- coding: utf-8 -*-
"""Registry of the scanned monographs this package rebuilds from the web.

At present it holds Antun Miletić's three-volume Jasenovac document edition,
the one source in this study that is contemporaneous with the events rather
than a post-war compilation.  A ``Book`` describes any scanned monograph served
by znaci.org, so further titles fold in by adding an entry -- but only with a
SHA-256 and a page count that have actually been verified against a download.
An unverified pin defeats the purpose of having one, so nothing is listed here
that has not been fetched and hashed.

Bibliographic note.  znaci.org (Biblioteka Znaci) is a volunteer digital
library, not an institutional repository; it hosts scans of the *printed*
editions.  Citations in the paper therefore reference the printed edition
(publisher, place, year) and treat znaci.org only as the access route.  Both
are recorded below.

Nothing under ``BUILD`` is distributed with this package.  The scans are
someone else's, and the person records derived from them name identifiable
victims; what is published is the code that reconstructs them.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional

#: The repository root: this file is ``<root>/code/acquire/books.py``.
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BUILD = os.environ.get("JRL_BUILD", os.path.join(ROOT, "build"))


@dataclass(frozen=True)
class Book:
    # identity
    id: str                     # our stable slug, also the output directory name
    znaci_id: str               # numeric id used by znaci.org
    volume: str                 # "I" / "II" / "III"

    # printed edition (what gets cited)
    author: str
    title: str
    subtitle: str
    publisher: str
    place: str
    year: int
    # (first, last) printed page covered by this volume's *documents*, read off
    # its own printed table of contents.  The volume's total extent is not
    # asserted: nothing available here states it, the running heads do not
    # survive OCR, and a page count guessed from the PDF would be wrong -- the
    # scans carry unnumbered leaves, and volume III's 864 PDF pages end at a
    # printed page nearer 879.
    pages_documented: tuple

    # digital copy
    pdf_url: str
    landing_url: str            # HTML page carrying the table of contents
    pages_pdf: int              # page count of the PDF we expect
    sha256: str                 # of the live znaci.org file, as fetched 2026-08-22
    size_bytes: int

    # a pinned Wayback capture, so `--archive` is byte-reproducible rather than
    # "whatever the newest snapshot happens to be"
    wayback_timestamp: Optional[str] = None

    # Expected numbering, verified against the printed table of contents.
    # "main" is the running document series (volumes I and II share one series;
    # volume III restarts), "prilog" the appendices under the PRILOZI chapter.
    series_ranges: Dict[str, tuple] = field(default_factory=dict)

    # Hand-verified positions, for the few documents where neither source of
    # truth can supply one.  ``key -> (pdf_page, printed_page)`` states that the
    # document's text begins on that PDF page of *this* scan, and that the page
    # carries that printed number.  Both halves are needed together: a document
    # is pinned precisely when the printed contents and the scan disagree about
    # where it starts, and they disagree because the scan has lost a leaf, which
    # is the same event that breaks the page numbering from there on.
    #
    # This is the same kind of assertion as ``sha256`` and ``pages_pdf`` -- a
    # fact about one particular digital copy, read off it by eye, recorded where
    # the rest of that copy's facts are recorded rather than inferred afresh on
    # every run.  Nothing is pinned that the pipeline can work out for itself;
    # each entry carries its evidence in a comment beside it.
    page_pins: Dict[str, tuple] = field(default_factory=dict)

    notes: str = ""
    defects: List[str] = field(default_factory=list)

    # ---- derived paths -------------------------------------------------
    @property
    def dir(self) -> str:
        return os.path.join(BUILD, "miletic", self.id)

    @property
    def pdf_path(self) -> str:
        return os.path.join(BUILD, "pdf", f"{self.znaci_id}.pdf")

    @property
    def text_path(self) -> str:
        return os.path.join(BUILD, "text", f"{self.znaci_id}.layout.txt")

    @property
    def pagemap_path(self) -> str:
        return os.path.join(BUILD, "text", f"{self.znaci_id}.pagemap.json")

    @property
    def toc_path(self) -> str:
        return os.path.join(BUILD, "toc", f"{self.znaci_id}.html")

    @property
    def citation(self) -> str:
        return (f"{self.author}, {self.title}: {self.subtitle}, knj. {self.volume} "
                f"({self.place}: {self.publisher}, {self.year})")


BOOKS: Dict[str, Book] = {}


def _add(b: Book):
    BOOKS[b.id] = b
    return b


_COMMON = dict(
    author="Antun Mileti\u0107",
    title="Koncentracioni logor Jasenovac 1941\u20131945",
    subtitle="Dokumenta",
    publisher="Narodna knjiga \u2013 Spomen-podru\u010dje Jasenovac",
    place="Beograd",
)

_add(Book(
    id="knjiga1",
    znaci_id="510",
    volume="I",
    year=1986,
    pages_documented=(47, 567),
    pdf_url="https://znaci.org/00003/510.pdf",
    landing_url="https://znaci.org/00003/510.htm",
    pages_pdf=575,
    sha256="a44b6c129d6169a4a6452646b6e4948cd5e08f115c7bb894732d065576fd2d9d",
    size_bytes=52146969,
    series_ranges={"main": (1, 233)},
    notes="Volume I covers 1941 to roughly mid-1942. Includes the November 1941 "
          "Jasenovac roster and the 1941 prisoner list, the richest nominal "
          "material in the volume.",
    **_COMMON,
))

_add(Book(
    id="knjiga2",
    znaci_id="513",
    volume="II",
    year=1986,
    pages_documented=(571, 1090),
    pdf_url="https://znaci.org/00003/513.pdf",
    landing_url="https://znaci.org/00003/513.htm",
    pages_pdf=558,
    sha256="994196bd333f55a0f7ea490aa9e6ed007e9dbf6082c6df0dd7879538cf85553a",
    size_bytes=23602688,
    series_ranges={"main": (234, 378), "prilog": (1, 8)},
    # A leaf is missing between PDF pages 221 and 222: the scan runs
    # ... 787, 788, 789 | 792, 793, 794 ... and printed 790-791 are simply not
    # in the file.  The break falls at the worst possible place, immediately
    # before Br. 356 -- the "Popis zato\u010denika logora Jasenovac", the largest
    # roster in the corpus -- and no anchor survives after it, so nothing
    # downstream could notice the offset had moved.
    #
    # Five independent readings agree, and none of them is the printed contents:
    #   * Br. 349-355 each give pdf - printed = -568 exactly; every roster page
    #     from 222 on gives -570.  The step is 2, at 221|222.
    #   * PDF 222 opens with "POPIS ZATO\u010cENIKA LOGORA JASENOVAC" on its first
    #     line and its entry numbered "1." on its third, so the roster's first
    #     page is 222 and not, as the offset then in force implied, 223.
    #   * Voting each of the 52 roster pages against volume III's REGISTAR
    #     LI\u010cNIH IMENA (which cites printed pages) returns -570 on all 52,
    #     unanimously or near it -- 55 of 55 names on PDF 228, 54 of 54 on 227.
    #   * Doing the same over the prose pages returns -568 up to and including
    #     PDF 221 and -570 from PDF 222 on, with the change at that seam alone.
    #   * The register cites 21, 86 and 10 names on printed 784-786 and 2, 1, 2
    #     and 3 on 788-791, then 59, 61, 62, 62 on 792-795: the roster's dense
    #     pages begin at 792, and 790-791 carry nothing that is in this scan.
    # The contents lists Br. 356 on 791, one page before the text the scan
    # actually holds; that page is inside the gap, so the contents cannot be
    # followed here.
    page_pins={"main-356": (222, 792)},
    notes="Volume II continues the document series into 1943.",
    defects=[
        "TRUNCATED SCAN. The file served by znaci.org has a damaged cross-reference "
        "table (pdfinfo: 'Invalid XRef entry 2509') and no %%EOF marker. Structural "
        "repair with `mutool clean -gg` reports 558 pages but recovers no text layer "
        "beyond PDF page 275 of 558 (printed page ~830). The truncation is in the published "
        "file, not in our download: the HTTP Content-Length matches the bytes on disk "
        "exactly. Wayback captures from 2023-08-24 (23,246,526 B) and 2024-07-18 "
        "(23,264,452 B) are both SMALLER than the current 23,602,688 B, so no known "
        "copy is complete. Consequence: documents in the last ~half of volume II "
        "(notably Br. 371, a list of 1,165 women) cannot be extracted from this "
        "source and must be obtained from the printed edition.",
    ],
    **_COMMON,
))

_add(Book(
    id="knjiga3",
    znaci_id="512",
    volume="III",
    year=1987,
    pages_documented=(9, 698),
    pdf_url="https://znaci.org/00003/512.pdf",
    landing_url="https://znaci.org/00003/512.htm",
    pages_pdf=864,
    sha256="f9f0a1bcae92a47d491dd646babac56e7613f9244f4bb80e26d839791c6a8774",
    size_bytes=55137793,
    series_ranges={"main": (1, 251), "prilog": (1, 18)},
    notes="Volume III carries the bulk of the appendices (Prilozi 1\u201318) and the "
          "REGISTAR LI\u010cNIH IMENA, a three-part name index covering volumes I\u2013III.",
    **_COMMON,
))


def get(book_id: str) -> Book:
    try:
        return BOOKS[book_id]
    except KeyError:
        raise SystemExit(f"unknown book {book_id!r}; known: {', '.join(BOOKS)}")


def all_books() -> List[Book]:
    return [BOOKS[k] for k in ("knjiga1", "knjiga2", "knjiga3")]


def resolve(ids) -> List[Book]:
    """`ids` may be empty/None (= all), a single id, or an iterable of ids."""
    if not ids:
        return all_books()
    if isinstance(ids, str):
        ids = [ids]
    return [get(i) for i in ids]
