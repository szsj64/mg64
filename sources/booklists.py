# -*- coding: utf-8 -*-
"""Five local memorial books on znaci.org: the lists of the dead they print.

Each is a book about one place -- a village, a district, a municipality --
that closes with a list of its dead, compiled after the war from the people
who survived there.  :mod:`acquire.booklists` reads each book's list into
``build/crossref/<book>/<book>.json``; this module turns those rows into
canonical records.

The five
--------
**tulekovic** -- Tanja Tuleković, *Knjiga iz tišine* (2012): the victims of
Međeđa, as the author took them from Samardžija's *Bosanskodubičko područje u
NOR-u* (1984), with her own supplement of 2008.

**lukic** -- Dragoje Lukić, *Rat i djeca Kozare* (1979): the children of Kozara
killed 1941--45, and those who fell as fighters.

**dizdarevic** -- Midhat Dizdarević, *Radnički pokret i NOR Dervente* (1972):
the victims of fascist terror of the Derventa municipality, its fallen
fighters, and its former political prisoners, internees and deportees.

**baic** -- *Kotar Vrginmost u NO borbi 1941--1945* (1980), part two: the
fallen fighters and the victims of the Vrginmost district, village by village,
with a sentence each on how, when and where the person died.

**miljkovic** -- Dušan D. Miljković, *Stradanja u Cazinskoj krajini* (2011):
the Serb civilian victims and the fallen fighters of the Cazin district, by
village; no death place is printed.

What they are, and what they are not
------------------------------------
Every one is a post-war compilation, like the two principal lists, and four
of the five are among the compilations the Jasenovac list itself names as its
sources (:data:`JMS_TAGS`).  A book the list cites cannot check a list entry
drawn from it, so :func:`analysis.verifiability.cited_by_the_list` withholds
the check wherever the list entry declares the book -- the same rule the
Miletić volumes are held to.  Miljković's book is the one the list does not
cite.

The village a person is listed under is taken as the birth place and flagged
``extra["birth_place_inferred"]`` (the author's decision, 2026-09-27): a local
book lists people by where they lived, which is usually, not always, where
they were born.

Fate is written from the LIST a row is in, not read from the book's free
text: a row of the fallen fighters is ``poginuo kao borac``, a row of the
typhus dead is ``umro od tifusa``.  The book's own sentence, where it has one,
is kept in ``extra["fate_text"]``.  The one list that records the living is
Dizdarević's former prisoners: ``živi u Derventi`` is recorded as a survival,
``umro poslije rata`` as a survival of the war.
"""

from __future__ import annotations

import json
import re
from typing import Dict, List, Tuple

from linkkit import records

#: Which books there are, in the order used for tables.
BOOKS: Tuple[str, ...] = ("tulekovic", "lukic", "dizdarevic", "baic", "miljkovic")

#: The Jasenovac list's own source tags (folded, as
#: :func:`analysis.declared_provenance.canonical_tags` returns them) that name
#: each book or the compilation it was taken from.  A list entry declaring one
#: of these is not independent of the book.  Checked against the JUSP key of
#: sources (``sources_review/jms_tags.md``):
#:
#: * ``sam-bd`` -- Samardžija, *Bosanskodubičko područje u NOR-u*, the list
#:   Tuleković reprints;
#: * ``lukic`` -- Lukić, *Bili su samo deca* (2000), the same author's later
#:   compilation of the same children; ``dl-kd`` -- Lukić's Kozara children;
#: * ``vrg-zj`` -- the Vrginmost victims (Baić);
#: * ``md-der`` -- Dizdarević, Derventa; ``md-rev`` -- the same author's
#:   *Derventa u borbi i revoluciji* (1975), held to the rule as Lukić's later
#:   book is (one list entry, 2026-09-29).
JMS_TAGS: Dict[str, Tuple[str, ...]] = {
    "tulekovic": ("sam-bd",),
    "lukic": ("lukic", "dl-kd"),
    "dizdarevic": ("md-der", "md-rev"),
    "baic": ("vrg-zj",),
    "miljkovic": (),
}

#: The fate each list states, as the vocabulary of :mod:`linkkit.fate` reads it.
_LIST_FATE: Dict[Tuple[str, str], str] = {
    ("tulekovic", "samardzija"): "žrtva", ("tulekovic", "own"): "žrtva",
    ("lukic", "killed"): "ubijen", ("lukic", "fighters"): "poginuo kao borac",
    ("dizdarevic", "victims"): "žrtva fašističkog terora",
    ("dizdarevic", "fighters"): "poginuo kao borac",
    ("baic", "killed"): "ubijen od neprijatelja", ("baic", "typhus"): "umro od tifusa",
    ("baic", "war"): "žrtva rata", ("baic", "fighters"): "poginuo kao borac",
    ("miljkovic", "civilians"): "žrtva", ("miljkovic", "fighters"): "poginuo kao borac",
}


def _year(value: object) -> str:
    m = re.search(r"\b(1[89]\d\d)\b", str(value or ""))
    return m.group(1) if m else ""


def _sex(row: Dict[str, object]) -> str:
    nat = str(row.get("nationality", "") or "")
    # Baić prints "Srbin"/"Srpkinja", "Hrvat"/"Hrvatica", "Ciganin"/"Ciganka"
    if nat.endswith(("kinja", "ica", "ka")):
        return "F"
    return "M" if nat else ""


def _fate(book: str, row: Dict[str, object]) -> Tuple[str, str]:
    """(fate, circumstances) for one row."""
    if book == "dizdarevic" and row.get("list") == "prisoners":
        f = row.get("fate", "")
        held = row.get("held_in", "")
        where = f"uhapšen, držan: {held}" if held else "uhapšen"
        if f == "živi":
            return "preživio", where
        if f == "umro nakon rata":
            return "preživio rat", where
        if f == "ubijen":
            return "ubijen", where
        return "", where
    return _LIST_FATE.get((book, str(row.get("list", ""))), ""), ""


def load(path: str, book: str) -> List[Dict[str, object]]:
    """The canonical records of one book's rows."""
    with open(path, "r", encoding="utf8") as fh:
        raw = json.load(fh)
    if raw.get("book") != book:
        raise ValueError(f"{path} holds {raw.get('book')!r}, not {book!r}")
    ids = [str(r["record_id"]) for r in raw["rows"]]
    if len(set(ids)) != len(ids):
        raise ValueError(f"{path}: {len(ids) - len(set(ids))} record identifiers repeat")
    out = []
    for row in raw["rows"]:
        fate, circumstances = _fate(book, row)
        death_place = str(row.get("death_place", "") or "")
        if book == "dizdarevic" and row.get("list") == "prisoners":
            death_place = ""  # the list says where they were held, not died
        out.append(records.make_record(
            book, str(row["record_id"]),
            surname=row.get("surname", ""),
            name=row.get("given_name", ""),
            father_name=row.get("father_name_nom", "") or row.get("father_name", ""),
            birth_year=_year(row.get("birth_year")),
            birth_place=row.get("birth_place", ""),
            death_year=_year(row.get("death_year")),
            death_place=death_place,
            fate=fate,
            circumstances=circumstances,
            sex=_sex(row),
            nationality=row.get("nationality", "") or "",
            extra={
                "list": row.get("list", ""),
                "village": row.get("village", "") or row.get("area", ""),
                "municipality": row.get("municipality", ""),
                "birth_place_inferred": bool(row.get("birth_place_inferred")),
                "birth_place_printed": row.get("birth_place_printed", ""),
                "death_place_printed": row.get("death_place_printed", ""),
                "father_name_printed": row.get("father_name", ""),
                "fate_text": row.get("fate", "") if book == "baic" else "",
                "held_in": row.get("held_in", ""),
                "held_period": row.get("held_period", ""),
                "residence_after_the_war": row.get("residence_after_the_war", ""),
                "occupation": row.get("occupation", ""),
                "note": row.get("note", "") or row.get("alias", ""),
                "page": row.get("page"),
                "row_raw": row.get("row_raw", ""),
            },
        ))
    return out
