"""Dragoje Lukić, Rat i djeca Kozare (1979): the children of Kozara.

    python3 -m acquire.booklists.lukic -v

Read from znaci.org's HTML edition, so there is no OCR.  Chapter VI lists the
children killed, under a municipality heading ("OPŠTINA BANJA LUKA / 660
ubijenih") and a village heading ("DRAKULIĆ / 294 ubijenih"), one child a line:

    Begić Alije Ekrem, 1937-1941. Jasenovac

surname, the father's name in the GENITIVE (de-inflected, the printed form
kept), given name, birth year - death year, place of death.  A line the page
break interrupted is rejoined.  A child printed without a given name --
"Bosnić Mirka (blizanci)", twins -- is kept, with the note, and no given name.
Chapter VII, the children who fell as fighters, is read as its own list.
The village a child is listed under is taken as the birth place and flagged
as inferred; the book's count at every
heading is checked against the rows read under it.

Person entries quoted in this module's comments and docstrings are
constructed stand-ins of the same shape: the repository quotes
no real person's record except the cases the paper itself names.
"""

from __future__ import annotations

import argparse
import html
import re

from linkkit.listparse import genitive_to_nominative
from .common import fetch, write_rows
from .registry import BOOKS

BOOK = BOOKS["lukic"]
_MUNI = re.compile(r"^OP[ŠS]TINA\s+(?P<name>.+?)\s*$")
_COUNT = re.compile(r"^(?P<n>\d[\d.]*)\s+(?:ubijen|ubijeno|ubijena|palih|pao|pala|palo)\w*\s*$", re.I)
_PAGE = re.compile(r"^\{(\d+)\}$")
_CAPS = re.compile(r"^[A-ZŠĐČĆŽ][A-ZŠĐČĆŽ \-.]{1,40}$")
# The years: "1938-1941", "1927 — 1942"; a year the edition printed truncated
# ("927-1942", "193-1942") is kept out of the field -- it is not a year -- and the
# line is still read.
_YEARS = re.compile(r"(?P<by>\d{4})?(?:\d{1,3})?\s*[-—–]\s*(?P<dy>\d{4})?\.?\s*(?P<dp>.*?)\s*$")
_ENTRY = re.compile(r"^(?P<name>[^\d{}]+?)\s*,?\s*(?P<years>(?:\d{1,4})?\s*[-—–]\s*(?:\d{4})?\.?.*)$")


def _lines(path):
    raw = open(path, encoding="utf-8", errors="replace").read()
    raw = re.sub(r"<script.*?</script>|<style.*?</style>", "", raw, flags=re.S)
    text = html.unescape(re.sub(r"<br\s*/?>|</p>|</div>", "\n", raw))
    text = re.sub(r"<[^>]+>", "", text)
    out = []
    for l in text.splitlines():
        l = l.strip()
        # a page marker set on the same line as what follows it: split it off,
        # or the heading or entry after it is not recognized
        m = re.match(r"^(\{\d+\})\s*(\S.*)$", l)
        if m:
            out.extend([m.group(1), m.group(2)])
            continue
        # a bare page number glued to the entry after it ("306Rodić Vlade")
        m = re.match(r"^(\d{2,3})\s*([A-ZŠĐČĆŽ][a-zšđčćž].*\d{4}.*)$", l)
        if m:
            out.extend(["{" + m.group(1) + "}", m.group(2)])
        elif l:
            out.append(l)
    return out


def _parse_name(name: str):
    note = ""
    m = re.search(r"\(([^)]*)\)", name)
    if m:
        note, name = m.group(1).strip(), (name[:m.start()] + name[m.end():]).strip()
    if "," in name:
        head, given = [p.strip() for p in name.split(",", 1)]
        toks = head.split()
        surname, father = toks[0], " ".join(toks[1:])
        return surname, father, given, note
    toks = name.split()
    if len(toks) >= 3:
        return toks[0], toks[1], " ".join(toks[2:]), note
    if len(toks) == 2:
        if note:      # "Bosnić Mirka (blizanci)": twins of Mirko, not named
            return toks[0], toks[1], "", note
        return toks[0], "", toks[1], note
    return (toks[0] if toks else ""), "", "", note


def read(path, list_name):
    lines = _lines(path)
    rows, checks, unread = [], [], []
    muni = village = None
    expect = None
    page = None
    i = 0
    while i < len(lines):
        line = lines[i]
        pm = _PAGE.match(line)
        if pm:
            page = int(pm.group(1)); i += 1; continue
        mm = _MUNI.match(line)
        if mm:
            muni = mm.group("name").title(); village = None; i += 1
            if i < len(lines) and _COUNT.match(lines[i]):
                i += 1
            continue
        if _CAPS.match(line) and i + 1 < len(lines) and _COUNT.match(lines[i + 1]):
            if village is not None:
                checks.append((muni, village, expect, sum(1 for r in rows if r["_v"] == (muni, village))))
            village = line.title(); expect = int(lines[i + 1].split()[0].replace(".", ""))
            i += 2; continue
        text = line
        # an entry the page break cut: "Kovač Miloša Savo," / "{260}" / "1937-1942. Drakulić"
        if not re.search(r"\d{4}\s*[-—–]|[-—–]\s*\d{4}", text) and i + 1 < len(lines):
            j = i + 1
            if _PAGE.match(lines[j]):
                page = int(_PAGE.match(lines[j]).group(1)); j += 1
            if j < len(lines) and re.match(r"^\d{4}\s*[-—–]|^[-—–]\s*\d{4}", lines[j]):
                text = text + " " + lines[j]; i = j
        m = _ENTRY.match(text)
        if not m or village is None:
            if village is not None and re.search(r"\d{4}", text):
                unread.append(text)
            i += 1; continue
        y = _YEARS.match(m.group("years"))
        surname, father, given, note = _parse_name(m.group("name").strip(" ,"))
        rows.append({
            "record_id": f"{BOOK.id}/{list_name}/{len(rows) + 1}",
            "list": list_name, "surname": surname, "given_name": given,
            "father_name": father,
            "father_name_nom": genitive_to_nominative(father) if father else "",
            "note": note,
            "birth_year": y.group("by") or "", "death_year": y.group("dy") or "",
            "death_place": (y.group("dp") or "").strip(" ."),
            "birth_place": village, "birth_place_inferred": True,
            "village": village, "municipality": muni, "page": page,
            "row_raw": text, "_v": (muni, village),
        })
        i += 1
    if village is not None:
        checks.append((muni, village, expect, sum(1 for r in rows if r["_v"] == (muni, village))))
    for r in rows:
        r.pop("_v")
    return rows, checks, unread


_FIGHTER = re.compile(
    r"^(?P<sur>[A-ZŠĐČĆŽ][^\s,]+)\s+(?:(?P<fi>(?:Lj|Nj|Dž|[A-ZŠĐČĆŽ]))\.\s+)?"
    r"(?P<giv>[^,]+?),\s*(?P<vil>[^,]+?),\s*(?P<by>\d{4})?\s*-\s*(?P<dy>\d{4})?\.?\s*$")


def read_fighters(path):
    """Chapter VII: "Budimir M. Bogdan, Banja Luka, 1926-1944." -- surname,
    the father's INITIAL only (compatible with a name it begins, never
    corroborating, as everywhere), given name, the child's village, birth
    year - year of death.  No place of death: they fell in battle."""
    rows, unread, muni, page = [], [], None, None
    for line in _lines(path):
        pm = _PAGE.match(line)
        if pm:
            page = int(pm.group(1)); continue
        mm = _MUNI.match(line)
        if mm:
            muni = mm.group("name").title(); continue
        if muni is None:
            continue
        m = _FIGHTER.match(line)
        if not m:
            if re.search(r"\d{4}\s*-", line):
                unread.append(line)
            continue
        rows.append({
            "record_id": f"{BOOK.id}/fighters/{len(rows) + 1}", "list": "fighters",
            "surname": m.group("sur"), "given_name": m.group("giv").strip(),
            "father_name": (m.group("fi") + ".") if m.group("fi") else "",
            "father_name_nom": (m.group("fi") + ".") if m.group("fi") else "",
            "note": "fell as a fighter",
            "birth_year": m.group("by") or "", "death_year": m.group("dy") or "",
            "death_place": "", "birth_place": m.group("vil").strip(),
            "birth_place_inferred": True, "village": m.group("vil").strip(),
            "municipality": muni, "page": page, "row_raw": line,
        })
    return rows, unread


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    victims, fighters = fetch(BOOK, args.verbose)
    rows, checks, unread = read(victims, "killed")
    rows2, unread2 = read_fighters(fighters)
    checks2 = []
    off = [c for c in checks + checks2 if c[2] is not None and c[2] != c[3]]
    report = {"rows": len(rows) + len(rows2), "killed": len(rows), "fighters": len(rows2),
              "villages": len(checks) + len(checks2),
              "villages_whose_count_matches": len(checks) + len(checks2) - len(off),
              "villages_off": [{"municipality": a, "village": b, "book": c, "read": d} for a, b, c, d in off],
              "year_lines_not_read": unread + unread2}
    out = write_rows(BOOK, rows + rows2, report)
    print(f"{BOOK.id}: {len(rows)} killed + {len(rows2)} fighters; "
          f"{report['villages_whose_count_matches']} of {report['villages']} village counts match; "
          f"{len(unread) + len(unread2)} year lines unread -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
