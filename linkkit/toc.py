# -*- coding: utf-8 -*-
"""Parse the znaci.org HTML table of contents into a structured document list.

The landing page of each volume carries the printed table of contents as a
two-column HTML table:

    <tr><td>12. Dopis da se pripremi transportovanje 40 Jevreja ...</td>
        <td align=right>67</td></tr>

with three other row shapes mixed in:

  * ``<td colspan=2 align=center>`` -- chapter headings ("GLAVA PRVA", the
    chapter title, and the "* * *" / "* cijela knjiga *" download separators);
  * ``<td><i>...</i></td>``         -- unnumbered inserts (partisan biographies
    printed between documents), which are *not* documents;
  * front/back matter without a number (PREDGOVOR, UVOD, REGISTAR ..., SADR\u017dAJ).

This is the authoritative document list: it was transcribed from the printed
contents rather than OCR'd from the scan, so it is far more reliable than
anything recovered from the page images, and we use it both to drive and to
audit the segmentation of the extracted text.

Two numbering series exist per volume, and they must not be conflated:

  * ``main``    -- the running document series.  Volumes I and II share it
                   (I: 1-233, II: 234-378); volume III restarts at 1-251.
  * ``prilog``  -- the appendices under the final "PRILOZI" chapter, numbered
                   from 1 again (II: 1-8, III: 1-18).

The transcription itself contains a handful of OCR slips in the *page* column
(e.g. "I89" for 189).  ``repair_pages`` fixes only those cases where a single
confusable-character substitution produces a value consistent with both
neighbors, and records every change; everything else is reported, not guessed.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, asdict
from typing import Dict, List, Optional, Tuple

_ROW = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.I | re.S)
_CELL = re.compile(r"<t[dh]\b([^>]*)>(.*?)</t[dh]>", re.I | re.S)
_TAG = re.compile(r"<[^>]+>")
# the printed contents uses "12." but the transcription occasionally drops the
# period; require a non-digit after the number so "1941. godine" cannot match
_NUMBERED = re.compile(r"^(\d{1,4})\s*\.?\s+(?=\D)(.+)$", re.S)
_SEPARATOR = re.compile(r"^[\s*]*$")

# OCR confusions seen in the page column of these three pages
_DIGIT_FIX = {"I": "1", "l": "1", "|": "1", "O": "0", "o": "0",
              "S": "5", "s": "5", "B": "8", "Z": "2", "g": "9", "G": "6"}


@dataclass
class TocEntry:
    kind: str                    # "document" | "chapter" | "insert" | "matter"
    series: Optional[str]        # "main" | "prilog" for documents, else None
    number: Optional[int]
    title: str
    printed_page: Optional[int]
    chapter: Optional[str]       # nearest preceding chapter heading
    row: int                     # source row index, for traceability
    page_raw: Optional[str] = None      # the page cell as printed, if not clean
    page_repaired: bool = False

    @property
    def key(self) -> str:
        """Stable identifier within a volume, e.g. 'main-012' / 'prilog-03'."""
        if self.number is None:
            return f"{self.kind}-{self.row:03d}"
        return f"{self.series}-{self.number:03d}"

    def to_dict(self):
        d = asdict(self)
        d["key"] = self.key
        return d


def _text(fragment: str) -> str:
    s = _TAG.sub("", fragment)
    s = html.unescape(s)
    s = s.replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip()


def _as_page(cell: str) -> Tuple[Optional[int], Optional[str]]:
    """Return (page, raw) where page is None if the cell is not clean digits."""
    if cell.isdigit():
        return int(cell), None
    return None, (cell or None)


def parse_toc(html_text: str) -> List[TocEntry]:
    entries: List[TocEntry] = []
    chapter: Optional[str] = None
    pending_chapter: Optional[str] = None
    series = "main"

    for ri, row_html in enumerate(_ROW.findall(html_text)):
        cells = _CELL.findall(row_html)
        if not cells:
            continue

        # ---- full-width row: chapter heading or a decorative separator
        if len(cells) == 1 and re.search(r"colspan\s*=\s*[\"']?2", cells[0][0], re.I):
            txt = _text(cells[0][1])
            if not txt or _SEPARATOR.match(txt) or "cijela knjiga" in txt.lower():
                continue
            if re.match(r"^GLAVA\b", txt, re.I):
                pending_chapter = txt
                entries.append(TocEntry("chapter", None, None, txt, None, None, ri))
                continue
            chapter = f"{pending_chapter}: {txt}" if pending_chapter else txt
            pending_chapter = None
            if re.match(r"^PRILOZI\b", txt, re.I) or txt.upper().startswith("PRILOZI"):
                series = "prilog"
            entries.append(TocEntry("chapter", None, None, txt, None, chapter, ri))
            continue

        if len(cells) < 2:
            continue

        title = _text(cells[0][1])
        page, page_raw = _as_page(_text(cells[1][1]))
        if not title:
            continue

        m = _NUMBERED.match(title)
        if m:
            entries.append(TocEntry("document", series, int(m.group(1)),
                                    m.group(2).strip(), page, chapter, ri, page_raw))
            continue

        italic = bool(re.search(r"<i>", cells[0][1], re.I))
        entries.append(TocEntry("insert" if italic else "matter",
                                None, None, title, page, chapter, ri, page_raw))
    return entries


# ------------------------------------------------------------------ repair

def _confusable_variants(raw: str) -> List[int]:
    """All readings of `raw` obtained by mapping confusable characters to digits."""
    if not raw:
        return []
    out = []
    chars = list(raw.strip())
    if not all(c.isdigit() or c in _DIGIT_FIX for c in chars):
        return []
    fixed = "".join(_DIGIT_FIX.get(c, c) for c in chars)
    if fixed.isdigit():
        out.append(int(fixed))
    return out


def repair_pages(entries: List[TocEntry]) -> List[dict]:
    """Fill in page numbers that OCR mangled, when the fix is unambiguous.

    Two conservative rules, applied only to *document* rows:
      1. the cell is not clean digits, but mapping confusables (I->1, O->0, ...)
         yields an integer that lies between the neighboring pages;
      2. the cell is missing entirely and both neighbors agree on one value.
    Returns a log of the changes made.
    """
    docs = [e for e in entries if e.kind == "document"]
    log = []
    for i, e in enumerate(docs):
        if e.printed_page is not None:
            continue
        lo = next((docs[j].printed_page for j in range(i - 1, -1, -1)
                   if docs[j].printed_page is not None), None)
        hi = next((docs[j].printed_page for j in range(i + 1, len(docs))
                   if docs[j].printed_page is not None), None)
        cands = _confusable_variants(e.page_raw or "")
        chosen = None
        for c in cands:
            if (lo is None or c >= lo) and (hi is None or c <= hi):
                chosen = c
                break
        if chosen is None and lo is not None and hi is not None and hi - lo == 2:
            chosen = lo + 1          # the only page it can be
        if chosen is not None:
            log.append({"number": e.number, "series": e.series,
                        "raw": e.page_raw, "repaired_to": chosen,
                        "between": [lo, hi]})
            e.printed_page = chosen
            e.page_repaired = True
    return log


# ------------------------------------------------------------------ audit

def documents(entries: List[TocEntry], series: Optional[str] = None) -> List[TocEntry]:
    return [e for e in entries
            if e.kind == "document" and (series is None or e.series == series)]


def audit(entries: List[TocEntry]) -> dict:
    out: Dict[str, object] = {
        "entries": len(entries),
        "documents": len(documents(entries)),
        "chapters": sum(1 for e in entries if e.kind == "chapter"),
        "inserts": sum(1 for e in entries if e.kind == "insert"),
        "matter": sum(1 for e in entries if e.kind == "matter"),
        "series": {},
    }
    for s in ("main", "prilog"):
        docs = documents(entries, s)
        if not docs:
            continue
        nums = [d.number for d in docs]
        gaps, dupes = [], []
        for a, b in zip(nums, nums[1:]):
            if b == a:
                dupes.append(a)
            elif b != a + 1:
                gaps.append([a, b])
        pages = [(d.number, d.printed_page) for d in docs if d.printed_page is not None]
        backward = [[na, pa, nb, pb] for (na, pa), (nb, pb) in zip(pages, pages[1:])
                     if pb < pa]
        out["series"][s] = {
            "documents": len(docs),
            "number_range": [nums[0], nums[-1]],
            "numbering_gaps": gaps,
            "duplicate_numbers": dupes,
            "page_range": [pages[0][1], pages[-1][1]] if pages else None,
            "non_monotone_pages": backward,
            "documents_without_page": [d.number for d in docs if d.printed_page is None],
            "pages_repaired": [d.number for d in docs if d.page_repaired],
        }
    return out


def load(path: str, repair: bool = True) -> List[TocEntry]:
    with open(path, encoding="utf-8", errors="replace") as fh:
        entries = parse_toc(fh.read())
    if repair:
        repair_pages(entries)
    return entries
