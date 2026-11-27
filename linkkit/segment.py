# -*- coding: utf-8 -*-
"""Cut a volume's extracted text into its individual numbered documents.

Each document in these editions opens with a centered ``Br. N`` line, followed
by an all-caps editorial headline, the transcribed document, and a footnote
giving the archival signature (``Arhiv VII, a. NDH, k. 173, reg. br. 46/1`` and
similar).  Segmentation therefore has two independent sources of truth and we
insist that they agree:

  * the **table of contents** (transcribed from print, so numerically reliable
    but silent about where on a page a document begins), and
  * the **``Br. N`` anchors** in the OCR (positionally exact but lossy: some
    are mangled or missing entirely).

The procedure is:

  1. scan every page for anchor-shaped lines and read the number, keeping all
     plausible OCR readings rather than committing to one;
  2. calibrate ``printed_page = pdf_page + offset`` from the anchors whose
     number is unambiguous, by taking the mode of the differences;
  3. assign each table-of-contents document the anchor that both matches its
     number and lands near its expected page;
  4. for documents with no surviving anchor, fall back to the expected page,
     bracketed by the neighbors that *were* anchored, and mark the boundary
     ``inferred`` so no downstream consumer mistakes it for an observed one.

Both sources fail together where a scan has lost a leaf: the contents then gives
a page the file does not contain, and the anchor that would have exposed the
jump is on the missing leaf.  For those, and only those, the book's registry
declares the position by hand (``acquire.books.Book.page_pins``); such a
boundary is marked ``pinned``, never folded in with the interpolated ones.

Everything is reported: which documents were anchored, which were pinned, which
were inferred and which could not be located at all.  Coverage is a headline
number in the validation report, not something buried.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, asdict, field
from typing import Dict, List, Optional, Tuple

from . import ocr

# A document header line: generous about the OCR of "Br." and of the number,
# but strict about the line containing nothing else.  Requiring leading
# whitespace excludes body text that happens to begin "Br. 46/1".
ANCHOR = re.compile(
    r"^(?P<indent>\s*)"
    r"(?:Br|BR|B[rnv]|8r|6r|Br\u0455)\s*[.,;:\u00b7]?\s*"
    r"(?P<num>[0-9IVXlOoSBZG]{1,4})"
    r"\s*[.,;:]?\s*$"
)
# The appendices under the final PRILOZI chapter are headed "Prilog broj N"
# (occasionally just "Prilog N") instead of "Br. N", and are numbered from 1
# again, so they form their own anchor series.
ANCHOR_PRILOG = re.compile(
    r"^(?P<indent>\s*)"
    r"[Pp]ril[o0]g\s*(?:br[o0]j|br\.?)?\s*"
    r"(?P<num>[0-9IVXlOoSBZG]{1,4})"
    r"\s*[.,;:]?\s*$"
)
MIN_INDENT = 4          # the header is centered; body text is not indented this far

# The archival provenance footnote that closes most documents. Captured so that
# every extracted record can be traced to a specific archival unit -- this is
# what makes the corpus citable.
#
# The two initialisms are matched case-sensitively and between word boundaries;
# everything else here is a phrase and is matched as the rest of the pattern is,
# without regard to case, because the editions set these footnotes in several
# ways.  Without that restriction ``JIM`` matched inside ordinary words -- the
# instrumental and locative endings *-jim*, *-jima* are among the commonest in
# the language, and an OCR line break leaves the fragment standing alone -- and
# the "signature" captured was then the remainder of a sentence.  It took the
# citations of 4,366 roster records with it, seventeen documents'
# worth, all of them reading like ``jim, Benjamina „ I.``: not a wrong
# signature, which a reader would query, but a plausible-looking one that
# cannot be looked up.
#
# Volume III cites the same archive under its later name, ``Arhiv OS`` (the
# Armed Forces archive, successor of the VII archive), and cites the Memorial
# Site's own holdings as ``Spomen-područje Jasenovac[, br. N]``.  Neither was
# matched until 2026-09-27, so 114 volume-III documents carried no signature.
# ``OS`` is an initialism and is matched case-sensitively, as the two above
# are.  The Memorial Site form is matched only as a line on its own -- the
# footnote -- because the phrase is also the edition's co-publisher and occurs
# in running text, where it is not a citation of anything.
SIGNATURE = re.compile(
    r"(Arhiv\s+VII|Arhiv\s+Vojnoistorijskog|(?-i:\bAVII\b)|Arhiv\s+Hrvatske|"
    r"Zbirka\s+dokumenata|Muzej\s+revolucije|Arhiv\s+Jugoslavije|"
    r"Arhiv\s+SR\s+Hrvatske|(?-i:\bJIM\b)|Jevrejski\s+istorijski\s+muzej|"
    r"Arhiv\s+(?-i:OS)\b|"
    r"(?m:^[ \t]*Spomen[- ]+podru[čc]je\s+Jasenovac(?=[ \t]*(?:[,.]|$|br(?:oj|\.)))))"
    r"[^\n]{0,200}", re.I)

# Back matter -- contents, name index, afterword, bibliography -- follows the
# last document of a volume, and the table of contents does not reliably list
# it: volume I's SADR\u017dAJ has no entry there at all.  Nothing else marks the
# end of the last document, so without this it runs to the final page of the
# scan and swallows the apparatus; volume I's contents then parses as 231
# people, "2. Zakonska odredba o prekim ... 50" reading as a numbered entry
# with a surname and a registration number.  These headings are set alone on
# the first line of their page, which is what we require.
BACK_MATTER = re.compile(
    r"^(?:SADR\u017dAJ|SADRZAJ|REGISTAR\b|POGOVOR|BIBLIOGRAFIJA|"
    r"KORI[\u0160S][\u0106C]ENI\s+IZVORI|SPISAK\s+SKRA[\u0106C]ENICA)"
    r"[\s.:\u2014-]*(?:[A-Z\u010c\u0106\u0110\u0160\u017d\s.]{0,40})$")


def back_matter_page(pages: List[str], after_page: int) -> Optional[int]:
    """First PDF page from `after_page` on that opens the volume's back matter."""
    for i in range(max(1, after_page), len(pages) + 1):
        first = next((l.strip() for l in pages[i - 1].splitlines() if l.strip()), "")
        if first and BACK_MATTER.match(first):
            return i
    return None


def printed_page_map(segments: List["Segment"], n_pages: int,
                     pins: Optional[Dict[str, tuple]] = None) -> List[Optional[int]]:
    """``printed_page`` for every PDF page, from the anchored documents.

    ``out[i]`` is the number printed on PDF page ``i + 1``.

    The running heads are not a usable basis for this: they are the least
    legible line on a scanned page, and stage 2's modal ``pdf - printed``
    offset over them lands at a confidence of 0.06 and puts volume II's last
    page at printed 111 when the volume runs 561-1120.  The anchored documents
    are far better evidence -- 229, 117 and 263 of them per volume, each pairing
    an observed ``Br. N`` line with the page the printed table of contents gives
    for it -- so the map is interpolated between those instead.

    The offset is locally constant (both series advance one per leaf) and drifts
    only where the scan gains or loses a leaf, which is why each page takes the
    offset of the nearest preceding anchor rather than a single volume-wide one:
    volume III drifts from -1 to -15 across its 864 pages.

    ``pins`` are the book's hand-verified ``(pdf_page, printed_page)`` pairs (see
    ``acquire.books.Book.page_pins``).  They are needed where the drift happens
    with no anchor after it to reveal it: volume II loses a leaf between PDF 221
    and 222 and then runs 53 pages of roster to the end of the scan without a
    single surviving ``Br. N``, so every page from 222 on was numbered two too
    low -- most of the volume's records, each citing a page it is not on.
    """
    pins = pins or {}
    pts = sorted((s.start_pdf_page, s.printed_page) for s in segments
                 if s.located == "anchor" and s.printed_page is not None)
    # The printed contents has the occasional typo, and one is enough to poison
    # every page up to the next anchor: volume III lists its Br. 147 on page 286
    # between documents on 278 and 281, which pushed twenty-five of its rows
    # eight pages past where they are printed.  The offset drifts by a leaf at a
    # time, so a point that disagrees with its neighbors by more than two pages
    # is the contents being wrong, not the scan.
    offs = [p - pp for p, pp in pts]
    keep = []
    for k, (pt, off) in enumerate(zip(pts, offs)):
        near = sorted(offs[max(0, k - 2):k + 3])
        if abs(off - near[len(near) // 2]) <= 2:
            keep.append(pt)
    pts = keep or pts
    # A pin is evidence of a different kind and outranks the interpolation: it
    # is exempt from the filter above (a pin records exactly the discontinuity
    # that filter is built to smooth away) and it displaces any anchored point
    # on the same page.
    if pins:
        pinned = sorted(set(pins.values()))
        on = {pdf for pdf, _ in pinned}
        pts = sorted([pt for pt in pts if pt[0] not in on] + pinned)
    if not pts:
        return [None] * n_pages
    out: List[Optional[int]] = []
    k = 0
    for page in range(1, n_pages + 1):
        while k + 1 < len(pts) and pts[k + 1][0] <= page:
            k += 1
        base_pdf, base_printed = pts[k]
        printed = base_printed + (page - base_pdf)
        out.append(printed if printed > 0 else None)
    return out


@dataclass
class Anchor:
    pdf_page: int
    line: int
    raw: str
    readings: List[int]
    indent: int
    series: str = "main"


@dataclass
class Segment:
    key: str                       # "main-012"
    series: str
    number: int
    title: str                     # from the table of contents
    chapter: Optional[str]
    printed_page: Optional[int]    # from the table of contents
    start_pdf_page: int
    start_line: int
    end_pdf_page: int              # inclusive
    end_line: int                  # exclusive within end_pdf_page
    located: str                   # "anchor" | "pinned" | "inferred" | "missing"
    anchor_raw: Optional[str] = None
    signature: Optional[str] = None
    n_lines: int = 0
    n_chars: int = 0
    # line index within `text` at which each subsequent PDF page begins, so a
    # parser can recover the page of any row and resolve column geometry page
    # by page (the scans are not registered to a common left margin)
    page_breaks: List[int] = field(default_factory=list)
    text: str = field(default="", repr=False)

    def to_dict(self, with_text=True):
        d = asdict(self)
        if not with_text:
            d.pop("text")
        return d


# ---------------------------------------------------------------- anchors

def find_anchors(pages: List[str]) -> List[Anchor]:
    out: List[Anchor] = []
    for i, page in enumerate(pages):
        for j, line in enumerate(page.splitlines()):
            for pattern, series in ((ANCHOR, "main"), (ANCHOR_PRILOG, "prilog")):
                m = pattern.match(line)
                if not m or len(m.group("indent")) < MIN_INDENT:
                    continue
                raw = m.group("num")
                readings = ocr.digit_readings(raw)
                if not readings:
                    continue
                out.append(Anchor(i + 1, j, raw, readings,
                                  len(m.group("indent")), series))
                break
    return out


def calibrate(anchors: List[Anchor], toc_docs) -> Dict[str, object]:
    """Mode of ``pdf_page - printed_page`` over anchors that match a document.

    Only document numbers that are *unique within the volume* are used as
    evidence: volume III runs a main series 1-251 and an appendix series 1-18,
    so the low numbers are ambiguous and would otherwise pollute the estimate.
    """
    counts = Counter(d.number for d in toc_docs if d.printed_page is not None)
    want = {d.number: d.printed_page for d in toc_docs
            if d.printed_page is not None and counts[d.number] == 1}
    votes = Counter()
    for a in anchors:
        for r in a.readings:
            if r in want:
                votes[a.pdf_page - want[r]] += 1
    if not votes:
        return {"offset": 0, "confidence": 0.0, "n": 0, "votes": {}}
    off, top = votes.most_common(1)[0]
    # the offset drifts by a page or two across a volume (documents start where
    # the previous one ended, and the scan's front matter is not uniform), so
    # report the spread of the top candidates too
    return {"offset": off, "confidence": round(top / sum(votes.values()), 4),
            "n": sum(votes.values()), "votes": dict(votes.most_common(5))}


# ---------------------------------------------------------------- alignment

def align(anchors: List[Anchor], toc_docs,
          offset: Optional[int] = None) -> List[Tuple[object, Optional[Anchor], str]]:
    """Pair each table-of-contents document with an anchor in the scan.

    This is a global, order-preserving alignment rather than a greedy walk.  A
    candidate pair is any (document, anchor) whose numbers agree under some
    reading of the OCR; the chosen alignment is the highest-scoring chain of
    candidates that is strictly increasing in *both* document order and page
    order.  That is the right formulation here because:

      * the printed documents and their anchors appear in the same order by
        construction, so monotonicity is a hard constraint, not a heuristic;
      * it needs no page-offset model at all, and so is immune to the offset
        drifting when the scan gains or loses leaves (volume III drifts by more
        than ten pages between its first and last document);
      * a spurious anchor produced by an OCR misreading can only be selected if
        it happens to fall in exactly the right place in the sequence, which in
        practice it does not.

    ``offset``, when supplied, is used only to break ties between otherwise
    equally good candidate chains, never to exclude a candidate.
    """
    docs = list(toc_docs)
    cands: List[Tuple[int, int, float]] = []
    for i, d in enumerate(docs):
        for j, a in enumerate(anchors):
            if a.series != d.series:
                continue
            if d.number in a.readings:
                score = 1.0
                if a.raw.isdigit():
                    score += 0.25          # prefer an unrescued reading
                if offset is not None and d.printed_page is not None:
                    dist = abs(a.pdf_page - (d.printed_page + offset))
                    score += 0.20 / (1.0 + dist)
                cands.append((i, j, score))

    # longest (max-score) chain strictly increasing in both coordinates
    best = [0.0] * len(cands)
    prev = [-1] * len(cands)
    order = sorted(range(len(cands)), key=lambda k: (cands[k][0], cands[k][1]))
    for pos, k in enumerate(order):
        i, j, s = cands[k]
        best[k] = s
        for k2 in order[:pos]:
            i2, j2, _ = cands[k2]
            if i2 < i and j2 < j and best[k2] + s > best[k]:
                best[k] = best[k2] + s
                prev[k] = k2
    chosen: Dict[int, int] = {}
    if cands:
        k = max(range(len(cands)), key=lambda k: best[k])
        while k != -1:
            i, j, _ = cands[k]
            chosen[i] = j
            k = prev[k]

    return [(d, anchors[chosen[i]], "anchor") if i in chosen else (d, None, "inferred")
            for i, d in enumerate(docs)]


def _infer_positions(pairs, offset, n_pages, pins=None):
    """Give every un-anchored document a start position between its neighbors.

    ``pins`` short-circuits this for the documents whose position was read off
    the scan by hand.  Interpolation cannot reach them by construction: it works
    from the page the printed contents gives, and a document is pinned only
    where that page is not in the scan at all.
    """
    pins = pins or {}
    out = []
    local = offset
    for i, (doc, anchor, how) in enumerate(pairs):
        if anchor is not None:
            if doc.printed_page is not None:
                local = anchor.pdf_page - doc.printed_page
            out.append((doc, anchor.pdf_page, anchor.line, how, anchor.raw))
            continue
        if doc.key in pins:
            pdf_page, printed_page = pins[doc.key]
            local = pdf_page - printed_page
            # A pinned document begins at the top of its page: the pin is the
            # page its heading is on, and a heading is not set mid-page here.
            out.append((doc, pdf_page, 0, "pinned", None))
            continue
        exp = None if doc.printed_page is None else doc.printed_page + local
        prev = next(((p, l) for (_, p, l, _, _) in reversed(out)), None)
        nxt = None
        for j in range(i + 1, len(pairs)):
            if pairs[j][1] is not None:
                nxt = (pairs[j][1].pdf_page, pairs[j][1].line)
                break
        page = exp if exp is not None else (prev[0] if prev else 1)
        if prev is not None:
            page = max(page, prev[0])
        if nxt is not None:
            page = min(page, nxt[0])
        # "missing" has to be decided before the clamp, not after it.  It was
        # decided after -- ``how = "inferred" if page <= n_pages else
        # "missing"`` on the line following ``page = max(1, min(page,
        # n_pages))`` -- so the test was a tautology and the third state, which
        # the Doc dataclass and two callers document, could never be emitted.
        # Anything counting unlocated documents was reading a structural zero
        # rather than a measurement.  A document whose inferred position falls
        # outside the volume is one this function could not place: the clamp
        # still puts it somewhere, because a span needs a page, but the label
        # now says the page was manufactured.
        placed = 1 <= page <= n_pages
        page = max(1, min(page, n_pages))
        line = 0
        if prev is not None and page == prev[0]:
            line = prev[1] + 1
        how = "inferred" if placed else "missing"
        out.append((doc, page, line, how, None))
    return out


def _slice(pages, start_page, start_line, end_page,
           end_line) -> Tuple[str, List[int]]:
    """Text of the span, plus where each PDF page after the first begins.

    ``breaks[k]`` is the index, within the returned text's lines, of the first
    line taken from PDF page ``start_page + 1 + k``.  Column geometry has to be
    resolved page by page (the scans are not registered to a common left
    margin), so the parser needs to know which rows came from which page.
    """
    out: List[str] = []
    breaks: List[int] = []
    for p in range(start_page, min(end_page, len(pages)) + 1):
        lines = pages[p - 1].splitlines()
        lo = start_line if p == start_page else 0
        hi = end_line if p == end_page else len(lines)
        if p != start_page:
            breaks.append(len(out))
        out.extend(lines[lo:hi])
    # `.strip("\n")` on the joined text drops empty leading/trailing lines;
    # do it line-wise instead so the break indices stay aligned with the text
    lead, tail = 0, len(out)
    while lead < tail and out[lead] == "":
        lead += 1
    while tail > lead and out[tail - 1] == "":
        tail -= 1
    return ("\n".join(out[lead:tail]),
            [min(max(0, b - lead), tail - lead) for b in breaks])


def segment(pages: List[str], toc_docs, *, offset: Optional[int] = None,
            anchors: Optional[List[Anchor]] = None,
            pins: Optional[Dict[str, tuple]] = None
            ) -> Tuple[List[Segment], dict]:
    """Full segmentation. Returns (segments, report)."""
    anchors = find_anchors(pages) if anchors is None else anchors
    cal = calibrate(anchors, toc_docs) if offset is None else {
        "offset": offset, "confidence": None, "n": None, "votes": {}}
    off = cal["offset"]

    pairs = align(anchors, toc_docs, off)
    placed = _infer_positions(pairs, off, len(pages), pins)

    segments: List[Segment] = []
    for i, (doc, page, line, how, raw) in enumerate(placed):
        if i + 1 < len(placed):
            _, np_, nl, _, _ = placed[i + 1]
            end_page, end_line = (np_, nl) if nl > 0 else (np_ - 1, 1 << 30)
            if end_page < page:
                end_page, end_line = page, 1 << 30
        else:
            back = back_matter_page(pages, page + 1)
            end_page = len(pages) if back is None else back - 1
            end_line = 1 << 30
        text, breaks = _slice(pages, page, line, end_page, end_line)
        sig = SIGNATURE.search(text)
        segments.append(Segment(
            key=doc.key, series=doc.series, number=doc.number, title=doc.title,
            chapter=doc.chapter, printed_page=doc.printed_page,
            start_pdf_page=page, start_line=line,
            end_pdf_page=end_page, end_line=min(end_line, 1 << 30),
            located=how, anchor_raw=raw,
            signature=ocr.squeeze(sig.group(0)) if sig else None,
            n_lines=text.count("\n") + 1 if text else 0, n_chars=len(text),
            page_breaks=breaks, text=text,
        ))

    report = {
        "anchors_found": len(anchors),
        "toc_documents": len(list(toc_docs)),
        "calibration": cal,
        "located_by_anchor": sum(1 for s in segments if s.located == "anchor"),
        # Read off the scan by hand and declared in the registry, because
        # neither the contents nor the OCR can reach it.  Counted apart from
        # both the observed and the interpolated boundaries: it is the one
        # class of position that is not reproducible from the inputs alone, so
        # a reader is entitled to see how many there are.
        "located_by_pin": sum(1 for s in segments if s.located == "pinned"),
        "located_by_inference": sum(1 for s in segments if s.located == "inferred"),
        # The third state of Doc.located, and the reason this line exists: the
        # module docstring promises that documents "which could not be located
        # at all" are reported, and until the clamp in _infer_positions was
        # moved the state was unreachable, so the promise cost nothing to keep.
        # Now that it is reachable, a report without this key would make the
        # other two silently fail to sum to the number of documents.  It is not
        # folded into "inference": a page that was manufactured because the
        # document could not be placed inside the volume at all is a different
        # claim from one interpolated between two anchored neighbors.
        "located_by_neither": sum(1 for s in segments if s.located == "missing"),
        "empty_segments": [s.key for s in segments if s.n_chars < 40],
        "with_signature": sum(1 for s in segments if s.signature),
        "unused_anchors": len(anchors) - sum(1 for s in segments if s.located == "anchor"),
    }
    report["anchor_coverage"] = (round(report["located_by_anchor"] /
                                       max(1, report["toc_documents"]), 4))
    return segments, report
