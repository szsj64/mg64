# -*- coding: utf-8 -*-
"""Text-layer extraction from the scanned PDFs.

These volumes carry an OCR text layer of uneven quality.  Everything downstream
(document segmentation, roster-table parsing) depends on *column alignment*
surviving extraction, because the tables are laid out in space-separated
columns with no ruling lines in the text layer.  ``pdftotext -layout``
(poppler) preserves that geometry, so it is the only extractor used here and a
hard dependency of the package: without it the roster tables are unparseable,
and a fallback that silently produced flat text would be worse than a failure.

Page indexing convention used everywhere in this package:
  * ``pdf_page``     -- 1-based physical page of the PDF (what pdftotext -f/-l wants)
  * ``printed_page`` -- the number printed on the page of the book
"""

from __future__ import annotations

import os
import shutil
import subprocess
from typing import Dict, List, Optional

FORMFEED = "\f"


class MissingTool(RuntimeError):
    pass


def _require(tool: str):
    if shutil.which(tool) is None:
        raise MissingTool(f"{tool} not found on PATH (install poppler-utils)")
    return tool


# ---------------------------------------------------------------- pdfinfo

def pdf_info(pdf_path: str) -> Dict[str, str]:
    _require("pdfinfo")
    p = subprocess.run(["pdfinfo", pdf_path], capture_output=True, text=True)
    info = {}
    for line in p.stdout.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            info[k.strip()] = v.strip()
    if p.stderr.strip():
        info["_stderr"] = p.stderr.strip()
    return info


# ---------------------------------------------------------------- extraction

def extract_layout(pdf_path: str, out_path: Optional[str] = None,
                   first: Optional[int] = None, last: Optional[int] = None) -> str:
    """Run ``pdftotext -layout``; return the text. Pages separated by \\f."""
    _require("pdftotext")
    cmd = ["pdftotext", "-layout", "-enc", "UTF-8"]
    if first:
        cmd += ["-f", str(first)]
    if last:
        cmd += ["-l", str(last)]
    cmd += [pdf_path, "-"]
    p = subprocess.run(cmd, capture_output=True)
    text = p.stdout.decode("utf-8", errors="replace")
    # Caching the output means a failed run would be reused forever as if it had
    # succeeded, so a non-zero exit must not reach the cache.  Poppler still
    # exits 0 on the damaged volume II file, which is why that case is handled
    # as a declared defect rather than here.
    if p.returncode != 0:
        raise RuntimeError(
            f"pdftotext exited {p.returncode} on {pdf_path}: "
            f"{p.stderr.decode('utf-8', 'replace').strip()[:400]}")
    if out_path:
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(text)
    return text


def split_pages(text: str) -> List[str]:
    """Split pdftotext output into pages. Index i == pdf_page i+1."""
    pages = text.split(FORMFEED)
    # pdftotext emits a trailing form feed after the last page
    if pages and pages[-1].strip() == "":
        pages.pop()
    return pages


def load_pages(book) -> List[str]:
    """Read the cached layout text for a Book and return its pages."""
    with open(book.text_path, encoding="utf-8") as fh:
        return split_pages(fh.read())


# The printed page number of a PDF page is deliberately *not* derived here.
# The running head is the least legible line on these scans, and a modal
# `pdf_page - printed_page` offset over the ones that do survive is worthless:
# it reached a confidence of 0.06 on all three volumes and put volume II's last
# page at printed 111 when the volume runs 561-1120.  `segment.printed_page_map`
# interpolates the map from the document anchors and the printed table of
# contents, which is dense, well-attested evidence.


# ---------------------------------------------------------------- integrity

def integrity_report(pdf_path: str) -> Dict[str, object]:
    """Structural check of a downloaded PDF, reported rather than raised."""
    size = os.path.getsize(pdf_path)
    with open(pdf_path, "rb") as fh:
        magic = fh.read(5)
        fh.seek(max(0, size - 4096))
        tail = fh.read()
    info = pdf_info(pdf_path)
    rep = {
        "path": pdf_path,
        "bytes": size,
        "magic_ok": magic == b"%PDF-",
        "eof_ok": b"%%EOF" in tail,
        "pages": int(info["Pages"]) if "Pages" in info else None,
        "pdfinfo_stderr": info.get("_stderr", ""),
    }
    rep["ok"] = bool(rep["magic_ok"] and rep["eof_ok"] and not rep["pdfinfo_stderr"])
    return rep


def text_coverage(pages: List[str], min_chars: int = 200) -> Dict[str, object]:
    """How much of the book actually has a usable text layer.

    For volume II this is the measurement that exposes the truncation: pages
    beyond a certain point extract as empty even though the page objects exist.
    """
    good = [i + 1 for i, p in enumerate(pages) if len(p.strip()) >= min_chars]
    return {
        "pages": len(pages),
        "pages_with_text": len(good),
        "coverage": round(len(good) / len(pages), 4) if pages else 0.0,
        "first_page_with_text": good[0] if good else None,
        "last_page_with_text": good[-1] if good else None,
    }
