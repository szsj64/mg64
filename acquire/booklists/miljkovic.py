"""Dušan D. Miljković, Stradanja u Cazinskoj krajini (2011): the lists.

    python3 -m acquire.booklists.miljkovic -v

The book closes with two lists (pp. 303-461): A) the Serb civilian victims and
B) the fallen fighters of all three peoples, both by municipality (Bihać,
Bosanska Krupa, Cazin, Velika Kladuša) and within it by village, numbered
afresh in every village, two columns to a page:

    45. Bursić Stevan Lazo 1887/41

surname, the father's name (printed in the NOMINATIVE, unlike most lists --
"Ilija", "Jovan"; the odd genitive is kept as printed), given name, birth
year / the last two digits of the death year; "?" where unknown.  No death
place is printed.  The village is taken as the birth place and flagged as
inferred.  The book's own totals (14,517:
11,659 civilians and 2,858 fighters, PDF p. 199) are larger than the lists
themselves, whose serials -- numbered afresh in every village -- add up to
11,258 civilians and 2,829 fighters; so each village's rows are checked against its top serial.

JMS does not cite the book, which makes it one of the independent sources.
The PDF has a text layer (ABBYY FineReader 11), read with pdftotext.

Person entries quoted in this module's comments and docstrings are
constructed stand-ins of the same shape: the repository quotes
no real person's record except the cases the paper itself names.
"""

from __future__ import annotations

import argparse
import re

from .common import fetch, pages_of, write_rows
from .registry import BOOKS

BOOK = BOOKS["miljkovic"]
FIRST_PAGE, LAST_PAGE = 303, 461
_UP = "A-ZŠĐČĆŽ"
_LO = "a-zšđčćž"
#: the name is single-spaced words without digits; the years may be missing
#: in part or whole ("Stojić Rade Boško", "Avdić Jusuf /43", "1923/"), and
#: the entry ends at the column gap (two spaces or more) or the line's end
_ENTRY = re.compile(
    rf"(?<![\w./])(?P<n>\d{{1,3}})\s*[.,]?\s+(?P<name>[{_UP}][^\s\d/?]*(?: (?!-)[^\s\d/?]+)*)"
    rf"(?:\s*(?P<by>\d{{2,4}}|\?)?\s*(?:[/\-–]\s*(?P<dy>19\d\d|\d ?\d|\?)?)?)"
    rf"(?=\s{{2,}}|\s*$|\s+\d{{1,3}}\s*\.)")
_HEADING = re.compile(rf"(?<!\S)(?P<h>[{_UP}][{_UP}\-.]+(?:\s[{_UP}][{_UP}\-.]+)*)(?!\S)")
_MUNI = re.compile(rf"OPŠTINA\s+(?P<m>[{_UP}][{_UP}.\s]+?)\s*(?:\s{{2,}}|$)")
#: "V. KLADUŠA", "BOS. BOJNA": the book's abbreviations, written out
_ABBREV = {"V.": "Velika", "BOS.": "Bosanska", "B.": "Bosanska", "D.": "Donja", "G.": "Gornja"}
#: an unnamed child: "Dete" (a child), "Muško" (male), "Žensko" (female)
_UNNAMED = {"Dete": "dete (a child, unnamed)", "Muško": "muško (a boy, unnamed)",
            "Žensko": "žensko (a girl, unnamed)"}
#: the column boundary: the right column's entries start past this offset
_SPLIT = 30


def _split_glued(name):
    # "SavićMira" -> "Savić Mira", "JusufMehmed" -> "Jusuf Mehmed"
    return re.sub(rf"(?<=[{_LO}])(?=[{_UP}])", " ", name)


def normalize(line):
    """The scan noise a line is cleaned of before it is read: a stray letter
    after the years ("1936/42 B") and the slash the OCR lost ("186941")."""
    line = re.sub(r"(?<=\d)\s[A-Za-z]{1,2}(?=\s{2,}|\s*$)", lambda m: " " * len(m.group(0)), line)
    return re.sub(r"(?<![\d/])(1[89]\d\d)(\d\d)(?!\d)", r"\1/\2", line)


def _columns(page_lines):
    """The page as a sequence of (kind, value) items, left column first."""
    cols = ([], [])
    for line in page_lines:
        line = normalize(line)
        taken = []
        for m in _ENTRY.finditer(line):
            side = 0 if m.start() < _SPLIT else 1
            cols[side].append(("entry", m))
            taken.append((m.start(), m.end()))
        for m in _HEADING.finditer(line):
            if any(a <= m.start() < b for a, b in taken):
                continue
            h = m.group("h").strip()
            if len(h) < 3 or h in ("OPŠTINA", "SPISAK", "A", "B"):
                continue
            side = 0 if m.start() < _SPLIT else 1
            cols[side].append(("heading", h))
    return cols[0] + cols[1]


def read(pages):
    rows, section, muni, village = [], None, None, None
    village_open = False
    counts, seen = {}, {}
    for page_no in range(FIRST_PAGE, LAST_PAGE + 1):
        lines = pages[page_no - 1]
        text = "\n".join(lines)
        if "A) SPISAK SRPSKIH CIVILNIH" in text:
            section = "civilians"
        if "B) SPISAK PALIH BORACA" in text:
            section = "fighters"
        # headings that name the list or the municipality are taken first
        body = []
        for line in lines:
            if "SPISAK" in line:
                continue
            m = _MUNI.search(line)
            if m:
                muni = _expand(m.group("m").strip())
                line = line[: m.start()] + " " * (m.end() - m.start()) + line[m.end():]
            body.append(line)
        last_kind = None
        for kind, item in _columns(body):
            if kind == "heading":
                # a village name broken over two lines ("TODOROVSKA / SLAPNICA")
                if last_kind == "heading" and village_open:
                    village = village + " " + _expand(item)
                else:
                    village = _expand(item)
                village_open = True
                last_kind = kind
                continue
            village_open = False
            last_kind = kind
            m = item
            name = _split_glued(re.sub(r"\s+", " ", m.group("name")).strip())
            # "Ćeran (Ž. Đure) Evica": "wife of Đuro", kept as a note
            paren = re.findall(r"\(([^)]*)\)", name)
            name = re.sub(r"\s*\([^)]*\)\s*", " ", name).strip()
            toks = name.split()
            if not toks:
                continue
            surname = toks[0]
            given = toks[-1] if len(toks) > 1 else ""
            father = " ".join(toks[1:-1])
            note = "; ".join(paren)
            if given in _UNNAMED:
                given, note = "", "; ".join(filter(None, [note, _UNNAMED[given]]))
            # a two-digit birth year ("41/43") is a misprint: not claimed
            by = m.group("by") if m.group("by") and len(m.group("by")) == 4 else ""
            dy_raw = (m.group("dy") or "?").replace(" ", "")
            dy = "" if dy_raw == "?" else dy_raw if len(dy_raw) == 4 else "19" + dy_raw
            key = (section, muni, village)
            rid = f"{BOOK.id}/{section}/{_slug(muni)}/{_slug(village)}/{m.group('n')}"
            # two villages the book prints under one name, or a serial the
            # scan misread, repeat an identifier: the repeat is numbered
            seen[rid] = seen.get(rid, 0) + 1
            if seen[rid] > 1:
                rid += f"-{seen[rid]}"
            counts[key] = counts.get(key, 0) + 1
            rows.append({
                "record_id": rid,
                "list": section, "serial": int(m.group("n")),
                "surname": surname, "given_name": given,
                "father_name": father, "father_name_nom": father,
                "birth_year": by, "death_year": dy,
                "death_place": "",
                "birth_place": village or "", "birth_place_inferred": bool(village),
                "village": village or "", "municipality": muni or "",
                "note": note, "page": page_no, "row_raw": m.group(0),
            })
    return rows


def _expand(heading):
    words = [_ABBREV.get(w, w) for w in heading.split()]
    return " ".join(w if w[:1].isupper() and not w.isupper() else w.title() for w in words)


def _slug(s):
    return re.sub(r"\s+", "-", (s or "").lower())


def checks(rows):
    """Each village's rows against its highest serial: they number afresh in
    every village, so a village whose count and top serial differ lost or
    gained a line."""
    by = {}
    for r in rows:
        by.setdefault((r["list"], r["municipality"], r["village"]), []).append(r["serial"])
    out = []
    for (l, m, v), ns in by.items():
        out.append({"list": l, "municipality": m, "village": v, "read": len(ns),
                    "top_serial": max(ns), "duplicated_serials": len(ns) - len(set(ns))})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    (pdf,) = fetch(BOOK, args.verbose)
    rows = read(pages_of(pdf))
    c = checks(rows)
    off = [x for x in c if x["read"] != x["top_serial"]]
    by_list = {}
    for r in rows:
        by_list[r["list"]] = by_list.get(r["list"], 0) + 1
    report = {"rows": len(rows), "by_list": by_list,
              "book_totals": {"civilians": 11659, "fighters": 2858},
              "villages": len(c), "villages_whose_count_matches_top_serial": len(c) - len(off),
              "villages_off": off}
    out = write_rows(BOOK, rows, report)
    print(f"{BOOK.id}: {len(rows)} rows {by_list} (book: 11,659 civilians, 2,858 fighters); "
          f"{len(c) - len(off)} of {len(c)} villages match their top serial -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
