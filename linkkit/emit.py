# -*- coding: utf-8 -*-
"""Writers for the released artifacts.

Two output shapes, both deterministic (stable key order, no timestamps inside
the payload) so that re-running the pipeline produces byte-identical files and
a diff is meaningful:

  * ``<book>/documents/<key>.txt`` -- one plain-text file per document, opening
    with a short provenance header (volume, document number, printed pages,
    archival signature, how the boundaries were established).  These are meant
    to be read by a historian, not only by a program.
  * ``<book>/tables/<key>.csv``    -- one CSV per parsed nominal list, plus the
    combined ``persons.csv`` / ``persons.json`` used for record linkage.

The header is delimited so that it can be stripped mechanically; the document
text below it is the OCR as extracted, never silently corrected.
"""

from __future__ import annotations

import csv
import json
import os
from typing import Iterable, List, Optional, Sequence

HEADER_START = "----- BEGIN PROVENANCE -----"
HEADER_END = "----- END PROVENANCE -----"


def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)
    return path


def write_json(path: str, obj, *, sort_keys=False):
    ensure_dir(os.path.dirname(os.path.abspath(path)))
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=2, ensure_ascii=False, sort_keys=sort_keys)
        fh.write("\n")


def write_jsonl(path: str, rows: Iterable[dict]):
    ensure_dir(os.path.dirname(os.path.abspath(path)))
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")


def write_csv(path: str, rows: Sequence[dict], fields: Optional[List[str]] = None):
    ensure_dir(os.path.dirname(os.path.abspath(path)))
    if fields is None:
        fields = []
        for r in rows:
            for k in r:
                if k not in fields:
                    fields.append(k)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore",
                           lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in fields})
    return len(rows)


def provenance_header(book, seg, extra: Optional[dict] = None) -> str:
    printed_from = seg.printed_page
    lines = [
        HEADER_START,
        f"source_book      : {book.citation}",
        f"znaci_pdf        : {book.pdf_url}",
        f"document         : {seg.series} {seg.number} \u2014 {seg.title}",
        f"chapter          : {seg.chapter or ''}",
        f"printed_page     : {printed_from if printed_from is not None else ''}",
        f"pdf_pages        : {seg.start_pdf_page}\u2013{seg.end_pdf_page}",
        f"archival_signature: {seg.signature or '(not detected)'}",
        f"boundaries       : {seg.located}"
        + {"anchor": "",
           "pinned": "  (read off the scan by hand and declared in books.py; "
                     "the page the printed contents gives is not in this scan)",
           }.get(seg.located,
                 "  (inferred from the table of contents; the 'Br. N' header "
                 "was not recovered from the OCR)"),
        f"extraction       : pdftotext -layout, poppler; text is unedited OCR",
    ]
    for k, v in (extra or {}).items():
        lines.append(f"{k:<17}: {v}")
    lines.append(HEADER_END)
    return "\n".join(lines) + "\n\n"


def write_document(path: str, book, seg, extra: Optional[dict] = None) -> str:
    ensure_dir(os.path.dirname(os.path.abspath(path)))
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(provenance_header(book, seg, extra))
        fh.write(seg.text.rstrip("\n") + "\n")
    return path


def strip_header(text: str) -> str:
    if text.startswith(HEADER_START):
        _, _, rest = text.partition(HEADER_END)
        return rest.lstrip("\n")
    return text
