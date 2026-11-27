"""Midhat Dizdarević, Radnički pokret i NOR Dervente (1972).

    python3 -m acquire.booklists.dizdarevic -v

Two numbered lists, an entry a paragraph:

    1. Antić Riste Branko rođ. 1909 u Miškovcima poginuo u Sl. Požegi.   (victims)
    1. Alić Jusuf rođen 1913. u Derventi, borac 19. ... brigade, poginuo u Kot. Varoši.  (fighters)

surname, (father, GENITIVE, in the victims' list), given name, birth year,
birth place and death place IN THE LOCATIVE.  A place is put back into the
nominative only where the 1964 register attests the nominative
(:mod:`acquire.booklists.locative`); otherwise the printed form is kept and no
nominative claimed.  The birth place here is PRINTED, not inferred.

Person entries quoted in this module's comments and docstrings are
constructed stand-ins of the same shape: the repository quotes
no real person's record except the cases the paper itself names.
"""

from __future__ import annotations

import argparse
import re

from linkkit.listparse import genitive_to_nominative
from .common import fetch, pages_of, write_rows
from . import locative
from .locative import to_nominative
from .registry import BOOKS

BOOK = BOOKS["dizdarevic"]
_SECTIONS = (("victims", "ŽRTVE FAŠISTIČKOG TERORA"), ("fighters", "PALI BORCI NARODNOOSLOBODILAČKOG"),
             ("prisoners", "BIVŠI POLITIČKI ZATVORENICI"))
_START = re.compile(r"^\s{0,10}(?P<n>\d{1,4})\.\s+(?P<body>[A-ZŠĐČĆŽ].*)$")
_BORN = re.compile(r"\s(?:rođ(?:en[a]?)?\.?|rod\.)\s*(?P<y>\d{4})?\.?\s*(?:u\s+(?P<bp>[^,]+?))?\s*(?=,|\s(?:borac|terenski|pog(?:inu|iun|niu|oni|iu)\w*|pog\.|ubij|umr|strad|nest|streljan|strijelj|ob[je]šen|zaklan|spaljen)|\.?$)")
# a place may open with an abbreviation: "Sl. Požegi", "Kot. Varoši", "B. Luci"
_PLACE = r"(?!(?:zatvor|logor|borb|rat|bitc|akcij|zarobljen|bježanj|ofanziv|god)\w*)(?:[A-ZŠĐČĆŽ][a-zšđčćž]{0,3}\.\s*[A-ZŠĐČĆŽa-zšđčćž]|[A-ZŠĐČĆŽa-zšđčćž])[^.,]*"
_DEATH = re.compile(r"(?P<verb>poginu\s?o\b|pog(?:inu|iun|niu|oni|iu)\w*|pog\.|ubijen\w*|umr\w*|strad\w*|nesta\w*|streljan\w*|strijeljan\w*|ob[ji]e?šen\w*|zaklan\w*|spaljen\w*)\s+(?:(?:navodno\s+)?1[89]\d{2}\.?\s*(?:godine\.?\s*)?)?(?:(?:u|o|na|kod)\s+)?(?P<dp>" + _PLACE + ")")
#: "Marić Marica iz Rapćana poginula 1945." -- where the person was
#: FROM, in the genitive; recorded as an inferred birth place
_FROM = re.compile(r"\biz\s+(?P<fp>(?:[A-ZŠĐČĆŽ][a-zšđčćž]{0,3}\.\s*)?[A-ZŠĐČĆŽ][\wšđčćž]+(?:\s+[A-ZŠĐČĆŽ][\wšđčćž]+)?)")
#: the prisoners' list: "uhapšen 8. 1943—5. 1945. Jasenovac živi u Derventi."
_HELD = re.compile(r"\buhap(?:[šs]en[a]?|\.)\s+(?P<period>[\d.\s—–-]*\d{4}\.?)\s*(?P<camp>.*?)\s*(?=(?i:\b(?:ubijen|ubajen|umr|poginu|nesta|strad|živi|zivi|preživ|vratio|vratila|oslobo))|$)")
_LIVES = re.compile(r"\b(?:živi|zivi)(?:\b|(?=u\s))(?:\s+u\s+(?P<res>" + _PLACE + "))?")
_DIED_YEAR = re.compile(r"(?i)\b(?:ubijen|ubajen|umr|poginu|strad)\w*\s+(?:[\d.\s]*?)(?P<y>1[89]\d{2})")
_HEADING = re.compile(r"^\s*[A-ZŠĐČĆŽ][A-ZŠĐČĆŽ \-]{2,40}\s*$")


def _split_glued(cur):
    """An entry with the next one glued on ("... u B. Lužanima. 282. lvić
    Milana Mara ...") is split where the NEXT serial appears, and only then."""
    out, n = [], cur["serial"]
    # "^!9." is the OCR's reading of "49." on p. 284 (prisoner 49)
    cur = dict(cur, text=cur["text"].replace("^!9.", "49."))
    while True:
        m = re.search(r"(?<=[.\w])\s*[^\w\s]{0,2}\s+[^\w\s]{0,2}" + str(n + 1) + r"\s*\.?\s*(?=[A-ZŠĐČĆŽa-zšđčćž])", cur["text"])
        if not m:
            out.append(cur)
            return out
        out.append(dict(cur, text=cur["text"][: m.start()].strip()))
        cur = dict(cur, serial=n + 1, text=cur["text"][m.end():])
        n += 1


def _entries(pages):
    for e in _raw_entries(pages):
        yield from _split_glued(e)


#: OCR confusions this book shows, each checked against the page: "2" and "Z"
#: for "Ž" ("2eravcu", "Zeravcu"), "q" for "g" ("poqinuo"), "ll" for "Il"
_OCR = ((re.compile(r"\b2(?=[a-zšđčćž])"), "Ž"), (re.compile(r"\bZeravc"), "Žeravc"),
        (re.compile(r"q"), "g"), (re.compile(r"\bll(?=[a-zšđčćž])"), "Il"),
        (re.compile(r"Ö"), "O"), (re.compile(r"\bpgoin"), "pogin"), (re.compile(r"\bkoginu"), "poginu"))


def _raw_entries(pages):
    section, cur, area = None, None, None
    for page_no, lines in enumerate(pages, start=1):
        for line in lines:
            for name, marker in _SECTIONS:
                if marker in line:
                    if cur:
                        yield cur
                        cur = None
                    section = name
            if section is None:
                continue
            m = _START.match(line)
            if m:
                if cur:
                    yield cur
                cur = {"section": section, "serial": int(m.group("n")), "text": m.group("body").strip(),
                       "page": page_no, "area": area}
            elif _HEADING.match(line) and not line.strip().isdigit():
                if cur:
                    yield cur
                    cur = None
                area = line.strip().title()
            elif cur and line.strip() and not re.match(r"^\s*\d{1,3}\s*$", line):
                t = cur["text"]
                cur["text"] = (t[:-1] if t.endswith("­") or t.endswith("-") else t + " ") + line.strip()
    if cur:
        yield cur


def _slug(s):
    return re.sub(r"\s+", "-", (s or "").lower())


def _cap(place):
    return place[:1].upper() + place[1:] if place else place


def _from_genitive(place):
    """"Rapćana" -> "Rapćani", "Agića" -> "Agići": the register-attested
    nominative of a genitive, tried through the same attested table."""
    return locative.genitive_to_nominative(place)


def read(pages):
    rows, unread, seen = [], [], {}
    for e in _entries(pages):
        text = re.sub(r"\s+", " ", e["text"].replace("­", ""))
        # "SI." is the OCR's reading of "Sl." (Slavonski)
        text = re.sub(r"\bSI\.", "Sl.", text)
        for pattern, fix in _OCR:
            text = pattern.sub(fix, text)
        b = _BORN.search(" " + text)
        name = text[: b.start()].strip() if b else re.split(r"\s(?:iz|borac|pogi|pogn|ubij|uhap|umr|strad|nesta)", text)[0]
        toks = name.replace(",", " ").split()
        if len(toks) < 2:
            unread.append(text); continue
        father = ""
        if e["section"] in ("victims", "prisoners") and len(toks) >= 3:
            surname, father, given = toks[0], toks[1], " ".join(toks[2:])
        else:
            surname, given = toks[0], " ".join(toks[1:])
        bp = (b.group("bp") or "").strip(" .") if b else ""
        inferred = False
        if not bp:
            f = _FROM.search(text)
            if f:
                bp, inferred = f.group("fp"), True
        d = _DEATH.search(text)
        dp = d.group("dp").strip(" .") if d else ""
        held = _HELD.search(text) if e["section"] == "prisoners" else None
        lives = _LIVES.search(text) if e["section"] == "prisoners" else None
        died = _DIED_YEAR.search(text)
        # the victims are numbered afresh in every local community, and a
        # supplement under a community restarts at 1 again: a repeat is numbered
        rid = f"{BOOK.id}/{e['section']}/{_slug(e['area'])}/{e['serial']}"
        seen[rid] = seen.get(rid, 0) + 1
        if seen[rid] > 1:
            rid += f"-{seen[rid]}"
        rows.append({
            "record_id": rid, "list": e["section"],
            "serial": e["serial"], "surname": _cap(surname), "given_name": given,
            "father_name": father,
            "father_name_nom": ("" if not father else father if father.endswith(".")
                                else genitive_to_nominative(father)),
            "birth_year": (b.group("y") or "") if b else "",
            "birth_place_printed": bp, "birth_place": (_from_genitive(bp) if inferred else to_nominative(bp)) or "",
            "birth_place_inferred": inferred,
            "death_place_printed": dp, "death_place": _cap(to_nominative(dp) or dp),
            "death_verb": d.group("verb") if d else "",
            "death_year": died.group("y") if died else "",
            # the prisoners' list: where they were held, when, and whether the
            # book says they are living ("živi u X", after the war) -- a
            # stated survival, recorded as the fate
            "held_in": (held.group("camp").strip(" .") if held else ""),
            "held_period": (held.group("period").strip(" .") if held else ""),
            # "umrla 1970. godine" is a death AFTER the war: a survival of it
            "fate": ("" if e["section"] != "prisoners" else "živi" if lives
                     else "umro nakon rata" if (died and int(died.group("y")) > 1945) or re.search(r"umr\w* poslije rata", text)
                     else "ubijen" if died else ""),
            "residence_after_the_war": ((lives.group("res") or "").strip(" .") if lives else ""),
            "area": e["area"], "page": e["page"], "row_raw": text,
        })
    return rows, unread


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    rows, unread = read(pages_of(fetch(BOOK, args.verbose)[0]))
    by = {}
    for r in rows:
        by[r["list"]] = by.get(r["list"], 0) + 1
    report = {"rows": len(rows), "by_list": by, "entries_not_read": unread}
    out = write_rows(BOOK, rows, report)
    print(f"{BOOK.id}: {len(rows)} rows {by}, {len(unread)} not read -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
