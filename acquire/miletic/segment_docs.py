#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stage 3 -- cut each volume into its individual numbered documents.

    python3 segment_docs.py
    python3 segment_docs.py -b knjiga1 -v

Writes, per book:
    <book>/documents/<key>.txt        one file per document, with a provenance
                                      header (see linkkit/emit.py)
    <book>/documents/index.json       metadata for every document
    build/reports/<book>.segmentation.json

The table of contents transcribed on the znaci.org landing page is treated as
the authoritative document list; the scan supplies the boundaries.  Documents
whose "Br. N" header did not survive OCR are still emitted, with their
boundaries interpolated between the neighbors that were anchored, and are
marked ``located: inferred`` both in the index and in the file header.  Where a
lost leaf puts a document beyond the reach of both, the position declared in
``books.py`` is used instead and marked ``located: pinned``.
"""

from __future__ import annotations

import argparse
import os
import sys

from acquire import books
from linkkit import emit, pdftext as T, segment as S, toc


def process(b, *, verbose=False):
    pages = T.load_pages(b)
    entries = toc.load(b.toc_path)
    docs = toc.documents(entries)
    segs, report = S.segment(pages, docs, pins=b.page_pins)

    outdir = emit.ensure_dir(os.path.join(b.dir, "documents"))
    index = []
    for seg in segs:
        path = os.path.join(outdir, f"{seg.key}.txt")
        emit.write_document(path, b, seg)
        rec = seg.to_dict(with_text=False)
        rec["file"] = os.path.relpath(path, b.dir)
        index.append(rec)
    emit.write_json(os.path.join(outdir, "index.json"), index)

    # cross-check against the numbering declared in books.py
    mismatches = {}
    for series, (lo, hi) in b.series_ranges.items():
        got = sorted(s.number for s in segs if s.series == series)
        expected = list(range(lo, hi + 1))
        if got != expected:
            mismatches[series] = {"expected": [lo, hi],
                                  "missing": sorted(set(expected) - set(got)),
                                  "unexpected": sorted(set(got) - set(expected))}
    report["book"] = b.id
    report["series_check"] = mismatches or "ok"
    report["documents_written"] = len(segs)
    report["inferred"] = [s.key for s in segs
                          if s.located not in ("anchor", "pinned")]
    report["pinned"] = [s.key for s in segs if s.located == "pinned"]
    # printed_page[i] is the number printed on pdf page i+1; stage 4 puts it on
    # every person record so that a single name can be cited to its own page
    report["printed_page"] = S.printed_page_map(segs, len(pages), b.page_pins)
    # the transcribed contents is the most reliable thing we have, but it is not
    # perfect -- volume III lists its Br. 147 on page 286 between documents on
    # 278 and 281 -- and its own defects belong in the report, not in a comment
    report["toc_audit"] = toc.audit(entries)
    emit.write_json(os.path.join(books.BUILD, "reports",
                                 f"{b.id}.segmentation.json"), report)
    return segs, report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__)
    ap.add_argument("-b", "--book", action="append", choices=list(books.BOOKS))
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    for b in books.resolve(args.book):
        segs, rep = process(b, verbose=args.verbose)
        print(f"[{b.id}] {rep['documents_written']} documents written to "
              f"{os.path.relpath(b.dir)}/documents/")
        print(f"  anchors      {rep['anchors_found']} found, "
              f"{rep['located_by_anchor']} matched a table-of-contents entry "
              f"({rep['anchor_coverage']:.1%} coverage), "
              f"{rep['unused_anchors']} unused")
        print(f"  inferred     {rep['located_by_inference']} document boundaries "
              f"interpolated")
        if rep["located_by_pin"]:
            print(f"  pinned       {rep['located_by_pin']} declared in books.py "
                  f"(a lost leaf puts them beyond both sources): "
                  f"{', '.join(rep['pinned'])}")
        print(f"  signatures   {rep['with_signature']} documents carry a detected "
              f"archival signature")
        if rep["empty_segments"]:
            print(f"  EMPTY        {len(rep['empty_segments'])} documents extracted "
                  f"no text (scan truncated): {rep['empty_segments'][0]}"
                  f" .. {rep['empty_segments'][-1]}")
        for s, a in rep["toc_audit"]["series"].items():
            bad = a["non_monotone_pages"] + [[n] for n in a["documents_without_page"]]
            if bad:
                print(f"  toc {s:<8} {len(bad)} page number(s) the printed contents "
                      f"gives out of order or not at all: {bad[:4]}")
        if rep["series_check"] != "ok":
            print(f"  WARN         numbering differs from books.py: "
                  f"{rep['series_check']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
