"""Download, extract and write, shared by every book module."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from typing import Dict, Iterable, List, Tuple

import requests

from acquire import books as _books
from .registry import BOOKS, Book

HEADERS = {"User-Agent": "academic-oa-fetch/1.0 (research; historical record linkage)"}


def book_dir(book: Book) -> str:
    return os.path.join(_books.BUILD, "crossref", book.id)


def fetch(book: Book, verbose: bool = False) -> list:
    """Every file of the book, downloaded once and checked against its pinned
    hash.  A file that has changed is refused, not read: a changed list is a
    new source and must be looked at by a person first."""
    out = []
    for url, pinned in book.files:
        name = url.rsplit("/", 1)[-1]
        path = os.path.join(book_dir(book), name)
        if not os.path.exists(path):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            r = requests.get(url, headers=HEADERS, timeout=300)
            r.raise_for_status()
            with open(path, "wb") as fh:
                fh.write(r.content)
        digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
        if digest != pinned:
            raise SystemExit(f"{path}: SHA-256 {digest} is not the pinned {pinned}; "
                             "the file has changed and must be looked at before it is read")
        if verbose:
            print(f"{book.id}: {path} verified")
        out.append(path)
    return out


def pages_of(pdf: str) -> List[List[str]]:
    """The PDF's text layer, page by page, line by line (pdftotext -layout)."""
    text = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True,
                          text=True, check=True).stdout
    return [page.splitlines() for page in text.split("\f")]


def write_rows(book: Book, rows: List[Dict[str, object]], report: Dict[str, object]) -> str:
    out = os.path.join(book_dir(book), f"{book.id}.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"book": book.id, "rows": rows, "report": report}, fh,
                  ensure_ascii=False, indent=1)
    return out
