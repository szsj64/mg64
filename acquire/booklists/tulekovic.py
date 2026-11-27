"""Tanja Tuleković, Knjiga iz tišine (2012): the victims of Međeđa.

    python3 -m acquire.booklists.tulekovic -v

Two numbered lists, set one entry to a line in Cyrillic:

    7. Гаврић (Богољуба) Ана, 1937-1943. Међеђа

surname, the father's name in the GENITIVE in parentheses (de-inflected to the
nominative, the printed form kept), given name, birth year - death year, place
of death.  ``НН`` for the place is the lists' "unknown".  The first list is the
author's own research of 2008 (p. 71 ff.); the second is taken, as the book
says, from Dušan D. Samardžija, Bosanskodubičko područje u NOR-u (1984)
(p. 85 ff.).  The "Опустјела домаћинства" (deserted households) lists name
heads of household and are not read.  Every entry is a person of the village
of Međeđa, so the birth place is filled from it where none is printed, and
flagged as inferred.

Person entries quoted in this module's comments and docstrings are
constructed stand-ins of the same shape: the repository quotes
no real person's record except the cases the paper itself names.
"""

from __future__ import annotations

import argparse
import re

from linkkit import namenorm
from linkkit.listparse import genitive_to_nominative
from .common import fetch, pages_of, write_rows
from .registry import BOOKS

BOOK = BOOKS["tulekovic"]
VILLAGE = "Međeđa"
_START = {"own": "ПРЕМА МОЈИМ ИСТРАЖИВАЊИМА", "samardzija": "преузет је из књиге"}
_STOP = "ОПУСТЈЕЛА"
_ENTRY = re.compile(r"^\s*(?P<n>\d{1,4})\.\s+(?P<rest>\S.*)$")
_YEARS = re.compile(r"[.\s]*(?P<by>\d{4})?\s*[-—–]\s*(?P<dy>\d{4})?\s*[.,]?\s*(?P<dp>.*?)\s*$")
#: "ž. Branka" is the husband ("wife of Branko"), "ud." a widow's late husband:
#: never filed as the father.
_SPOUSE = re.compile(r"^(?:ž\.|ж\.|žena|жена|ud\.|уд\.|udova|удова)\s*", re.I)


def _unspace(text: str) -> str:
    """Rejoin letter-spaced OCR ("Р у ж и ч и ћ") and a split last letter
    ("Милен а"): a run of single letters is one word, and a single letter left
    at the end of a word belongs to it."""
    tokens = text.split()
    out = []
    for t in tokens:
        if len(t) == 1 and t.isalpha() and out and (len(out[-1]) == 1 or out[-1].isalpha()):
            out[-1] = out[-1] + t
        else:
            out.append(t)
    return " ".join(out)


def _latin(text: str) -> str:
    return namenorm.transliterate(text).strip(" .,")


def read(pages):
    rows, section, skipped = [], None, []
    for page_no, lines in enumerate(pages, start=1):
        for line_no, line in enumerate(lines):
            if _STOP in line:
                section = None
                continue
            for name, marker in _START.items():
                if marker in line:
                    section = name
            if section is None:
                continue
            m = _ENTRY.match(line)
            if not m:
                continue
            # a death place broken over two lines ("Ст." / "    Градишка",
            # entry 27): an indented next line that is not an entry belongs here
            nxt = lines[line_no + 1] if line_no + 1 < len(lines) else ""
            if nxt[:1].isspace() and nxt.strip() and not _ENTRY.match(nxt) \
                    and not any(mk in nxt for mk in _START.values()) and _STOP not in nxt:
                line = line.rstrip() + " " + nxt.strip()
                m = _ENTRY.match(line)
            head, sep, tail = m.group("rest").partition(",")
            y = _YEARS.match(tail.strip()) if sep else None
            if not y:
                skipped.append((page_no, line.strip()))
                continue
            father = ""
            fm = re.search(r"\(([^)]*)\)", head)
            if fm:
                father = fm.group(1).strip()
                head = (head[:fm.start()] + " " + head[fm.end():])
            # "ЧађоМара": the OCR lost the space; a capital inside a word is
            # where it was
            tokens = re.sub(r"(?<=[а-яђјљњћџa-zšđčćž])(?=[А-ЯЂЈЉЊЋЏ])", " ",
                            _unspace(head)).split()
            if len(tokens) < 2:
                skipped.append((page_no, line.strip()))
                continue
            spouse = ""
            if _SPOUSE.match(father):
                spouse, father = _SPOUSE.sub("", father), ""
            father_l = _latin(father)
            place = _latin(y.group("dp") or "")
            rows.append({
                "record_id": f"{BOOK.id}/{section}/{m.group('n')}",
                "list": section, "serial": int(m.group("n")),
                "surname": _latin(tokens[0]), "given_name": _latin(" ".join(tokens[1:])),
                "father_name": father_l,
                "father_name_nom": genitive_to_nominative(father_l) if father_l else "",
                "spouse_name": _latin(spouse),
                "birth_year": y.group("by") or "", "death_year": y.group("dy") or "",
                "death_place": "" if place.upper().strip(" .") in ("NN", "N.N", "N. N") else place,
                "death_place_printed": place,
                "birth_place": VILLAGE, "birth_place_inferred": True,
                "village": VILLAGE, "page": page_no, "row_raw": line.strip(),
            })
    return rows, skipped


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    pdf = fetch(BOOK, args.verbose)[0]
    rows, skipped = read(pages_of(pdf))
    by = {}
    for r in rows:
        by[r["list"]] = by.get(r["list"], 0) + 1
    report = {"rows": len(rows), "by_list": by, "numbered_lines_not_read": len(skipped),
              "not_read": [f"p.{p}: {t}" for p, t in skipped]}
    out = write_rows(BOOK, rows, report)
    print(f"{BOOK.id}: {len(rows)} rows {by}, {len(skipped)} numbered lines not read -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
