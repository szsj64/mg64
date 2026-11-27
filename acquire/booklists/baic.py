"""Kotar Vrginmost u NO borbi 1941-1945 (1980), part two: the villages.

    python3 -m acquire.booklists.baic -v

Every village of the Vrginmost district has its own chapter, and each chapter
its own numbered lists: the holders of the Partisan Memorial 1941 (living
people, not read), the fighters who fell or died, and the victims of fascist
terror in up to three groups -- killed by the enemy, died of typhus, and
victims of the war.  One person an entry:

    38. OBRADOVIĆ Petra BOŽICA, 1913, Srpkinja, zemljoradnica. Odvedena 2. 1.
            1942. i ubijena od ustaša u logoru Jasenovac.

surname in capitals, the father's name in the GENITIVE (de-inflected, the
printed form kept), given name in capitals, birth year, nationality,
occupation, and a sentence saying how, when and where the person died.  The
death place is read from that sentence: a camp ("u logoru Jasenovac",
"u Jasenovcu") is taken as printed, any other place is put into the
nominative only where the register attests the nominative.  The whole
sentence is kept as ``fate``, so nothing the reader cannot check is claimed.

The village the chapter is about is taken as the birth place and flagged as
inferred: the book lists people by the
village they lived in, which is not always where they were born.

The PDF is a scan with an OCR text layer (ABBYY), read with pdftotext.

Person entries quoted in this module's comments and docstrings are
constructed stand-ins of the same shape: the repository quotes
no real person's record except the cases the paper itself names.
"""

from __future__ import annotations

import argparse
import re

from linkkit.listparse import genitive_to_nominative
from .common import fetch, pages_of, write_rows
from .locative import to_nominative
from .registry import BOOKS

BOOK = BOOKS["baic"]

#: The chapter headings, as the book prints them (the OCR letter-spaces some;
#: a heading is matched with its spaces removed).
VILLAGES = (
    "Banski Kovačevac", "Banski Moravci", "Banska Selnica", "Batinova Kosa",
    "Blatuša", "Boturi", "Bović", "Brnjavac", "Bukovica", "Crevarska Strana",
    "Crna Draga", "Crni Potok", "Čemernica", "Čremušnica", "Desno Sredičko",
    "Desni Štefanki", "Donji Sjeničak", "Dugo Selo", "Golinja",
    "Gornji Sjeničak", "Gređani", "Hrvatsko Selo", "Kablar", "Katinovac",
    "Kirin", "Kozarac", "Lasinja", "Lasinjski Sjeničak", "Malička",
    "Mala Trepča", "Mala Vranovina", "Novo Selo", "Ostrožin", "Pecka", "Perna",
    "Pješćanica", "Podgorje", "Poljani", "Ponikvari", "Prkos", "Slavsko Polje",
    "Staro Selo", "Štipan", "Šljivovac", "Topusko", "Trepča", "Trstenica",
    "Velika Vranovina", "Vorkapić Selo", "Vrginmost",
)
_VILLAGE_KEY = {v.replace(" ", "").upper(): v for v in VILLAGES}

#: (list, what opens it); matched on the de-spaced, upper-cased line
_MARKERS = (
    ("memorial", "NOSIOCI"),
    ("fighters", "POGINULIIUMRLIBORCI"),
    ("fighters", "POGINULIBORCI"),
    ("fighters", "UMRLIBORCI"),
    ("war", "KAOŽRTVERATA"),
    ("killed", "ŽRTVEFAŠISTIČKOGTERORA"),
    ("killed", "ŽRTVAFAŠISTIČKOGTERORA"),
    ("killed", "UBIJENIODSTRANENEPRIJATELJA"),
    ("killed", "UBIJENIODNEPRIJATELJA"),
    ("typhus", "UMRLIODTIFUSA"),
    ("war", "ŽRTVERATA"),
)
_UP = "A-ZŠĐČĆŽ"
_LO = "a-zšđčćž"
#: "38. OBRADOVIĆ Petra BOŽICA, 1913," -- the serial is often misread ("U." for
#: 11, "Ab." for 45), so it is not trusted; the capitals are what open an entry
_START = re.compile(rf"^\s{{0,8}}(?:(?P<sep>(?P<n>[\dA-Za-z!'()]{{0,4}})\s*[.,]\s*)|(?=\S))(?P<body>[{_UP}][{_UP}\-]{{1,}}(?:,?\s+[{_UP}][{_UP}\-]+)*,?\s.*)$")
#: "49. do 64. PAVLOVIĆ DORA, 1911, FRANJO 1905, Marka FRANJO 1932, ...,
#: svi Cigani. Odvedeni ..." -- a family printed as one entry (Štipan)
_GROUP = re.compile(r"^\s*(?P<a>\d\s?\d?)\s*\.\s*d\s?o\s*(?P<b>\d\s?\d?)\s*\.\s*(?P<body>.*)$")
#: an entry line whose serial the scan cut off entirely must at least carry a
#: capitalized given name and a birth year on its first line
_BARE = re.compile(rf"^\s{{0,3}}[{_UP}][{_UP}\-]+(?:\s+[{_UP}][{_UP}\-]+)*,?\s+(?:[{_UP}][{_LO}]+\s+)?[{_UP}]{{2,}}\b.*?,\s*1[89]\d{{2}}\b")
_HEAD = re.compile(
    rf"^(?P<surname>[{_UP}][{_UP}\-]+(?:\s+[{_UP}][{_UP}\-]+)*?),?"
    rf"(?:\s+(?P<father>[{_UP}][{_LO}]+(?:\s+[{_UP}][{_LO}]+)?|[{_UP}]\.))?"
    rf"\s+(?P<given>[{_UP}][{_UP}]+(?:[\s\-][{_UP}][{_UP}]+)*)"
    rf"\s*(?:\((?P<alias>[^)]*)\))?\s*,\s*(?P<rest>.*)$")
_YEAR = re.compile(r"^(?P<y>1[89]\d{2})\s*[,.]?\s*(?P<rest>.*)$")
_DATE = re.compile(r"(?:(?P<d>\d{1,2})\.\s*(?P<m>\d{1,2})\.\s*)?(?P<y>19[34]\d)")
_CAMP = re.compile(r"\blogor[ua]?\s+(?P<camp>(?:Stara\s+Gradiška|Stara\s+Gradiški|[" + _UP + r"][" + _LO + r"]+(?:\s+[" + _UP + r"][" + _LO + r"]+)?))")
_JASENOVCU = re.compile(r"\bJasenov(?:cu|ac)\b|\bStaroj\s+Gradiški\b|\bStara\s+Gradiška\b")
_DEATH_VERB = re.compile(r"(?i)\b(?:ubijen|ubijena|zaklan|zaklana|spaljen|spaljena|poginu|umr|umro|umrla|nesta|stradal|streljan|strijeljan|obješen|obješena|udavljen|utopi|ubio|ubila|podlegao|podlegla|zvjerski|mučen)\w*")
_PLACE_AFTER = re.compile(rf"\b(?P<prep>u|kod|na)\s+(?P<place>(?:(?:selu|šumi|logoru|zatvoru|bolnici|mjestu|zaseoku|jami|kući)\s+)?[{_UP}][{_LO}]+(?:[\s\-]+(?:[{_UP}][{_LO}]+|gor[aiu]|polj[eu]|brd[ou]|jezer[ou]|sel[ou]))*)")


#: "nakon povratka iz bjekstva u Čemernici" ("after coming back from the flight,
#: in Čemernica") DOES place the death, so only these two constructions are
#: passed over.
_NOT_THE_DEATH = re.compile(r"\b(?:iz\s+posad\w*|za\s+vrijeme\s+izbjegli\w*)\s*$")


def _village(place):
    """The district's own village a locative names, if any ("Lasinjskom
    Sjeničaku" -> "Lasinjski Sjeničak"): the de-inflection rules propose, the
    book's own chapter list disposes."""
    import itertools
    from .locative import _forms
    words = place.split()
    if not words or len(words) > 3:
        return None
    for combo in itertools.product(*[list(_forms(w)) for w in words]):
        hit = _VILLAGE_LOWER.get(" ".join(combo).lower())
        if hit:
            return hit
    return None


_VILLAGE_LOWER = {v.lower(): v for v in VILLAGES}


def _unspace(text):
    """"KOSANOVIĆ S i m e PETAR" -> "KOSANOVIĆ Sime PETAR", "A N K A" -> "ANKA": a
    run of three or more single letters is a letter-spaced word."""
    return re.sub(r"(?<!\S)(?:\w ){2,}\w(?!\S)", lambda m: m.group(0).replace(" ", ""), text)


def _key(line):
    return re.sub(r"\s+", "", line).upper()


def _lines(pages):
    for page_no, lines in enumerate(pages, start=1):
        for line in lines:
            yield page_no, line


def _entries(pages):
    village, section, cur = None, None, None
    blank = False
    for page_no, line in _lines(pages):
        k = _key(line)
        if not k:
            blank = True
            continue
        after_blank, blank = blank, False
        if k in _VILLAGE_KEY and len(line) - len(line.lstrip()) > 15:
            if cur:
                yield cur
            village, section, cur = _VILLAGE_KEY[k], None, None
            continue
        hit = next((name for name, marker in _MARKERS if marker in k and len(k) < 60), None)
        if hit and not _START.match(line):
            if cur:
                yield cur
            section, cur = hit, None
            continue
        if re.fullmatch(r"\d{1,3}", k):  # a page number
            continue
        if cur and (k.startswith("NAPOMENA") or (after_blank and not _START.match(line)
                    and cur["text"].rstrip().endswith(".") and not re.fullmatch(r"\d{1,3}", k))):
            # the list is over: what follows a finished entry after a blank
            # line, and is not an entry, is the chapter's prose
            yield cur
            cur = None
            continue
        g = _GROUP.match(line)
        if g and village and section:
            if cur:
                yield cur
            cur = {"village": village, "list": section, "page": page_no,
                   "n": g.group("a").replace(" ", ""), "group_to": g.group("b").replace(" ", ""),
                   "text": _unspace(g.group("body")).strip()}
            continue
        line = _unspace(line)
        m = _START.match(line)
        if m and m.group("sep") is None and not _BARE.match(line):
            m = None
        if m and village and not section and m.group("n"):
            # a list the chapter introduces in its prose ("kao žrtve
            # fašističkog terora ubijen je 21 Ciganin iz Desnog Sredička"):
            # these are victims of terror
            section = "killed"
        if m and village and section:
            if cur:
                yield cur
            cur = {"village": village, "list": section, "page": page_no, "n": m.group("n") or "",
                   "text": m.group("body").strip()}
        elif cur and (line.startswith("      ") or not m):
            if len(line) - len(line.lstrip()) < 4 and not line.lstrip()[:1].islower() and cur["text"].rstrip().endswith("."):
                # an unindented prose line after a finished entry: the list is over
                yield cur
                cur = None
                continue
            t = cur["text"]
            cur["text"] = (t[:-1] if t.endswith("-") else t + " ") + line.strip()
    if cur:
        yield cur


#: Where the particulars (nationality, occupation) end and the sentence about
#: the death begins.  Three boundaries, the earliest of which wins:
#:
#: * a semicolon -- the typhus lists set "Srpkinja, zemljoradnica; umrla 2. 10.
#:   1943. u Podgorju.";
#: * a full stop that ends a sentence: followed by a capital ("zemljoradnica.
#:   Odvedena ...") and not after a day, a month or an ordinal ("20. marta",
#:   "3. bataljona 1. KPO"); after a four-digit year it may end one ("u NOV od
#:   1. marta 1943. Poginuo ..."), since a year is never an ordinal.  A stop
#:   before a lower-case word ends nothing ("umro maja 1943. u ...");
#: * a comma before a lower-case word that opens the fate clause, where the book
#:   runs it on in the list of particulars ("Ciganin, odveden 20. marta 1942. i
#:   ubijen ...", "Hrvat, zemljoradnik, ubijen od ustaša ...").
#:
#: The fate is not simply everything after the FIRST full stop, because that
#: stop is as often a date's as a sentence's: 1,557 fates would begin
#: mid-sentence ("umrla marta 1943. u Bosni" would keep only "u Bosni.") and
#: the death year printed before the stop would be lost with it.
_FATE_OPENS = re.compile(
    r"(?:odveden|odvedena|odvedeni|uhvaćen|uhvaćena|zarobljen|zarobljena|"
    r"ubijen|ubijena|zaklan|zaklana|spaljen|spaljena|poginu\w*|umr\w*|nesta\w*|"
    r"stradal\w*|streljan\w*|strijeljan\w*|obješen\w*|udavljen\w*|utopi\w*|"
    r"mučen\w*|zvjerski)\b")
_FATE_BOUNDARY = re.compile(
    rf";(?![;,])|(?:(?<!\d)|(?<=\b1[89]\d\d))\.(?=\s+[{_UP}])|,(?=\s*{_FATE_OPENS.pattern})")


def _split_fate(rest: str):
    """(particulars, fate) of what follows the birth year; see _FATE_BOUNDARY.

    Where none of the three boundaries is found the old reading is kept -- the
    split at the first full stop -- so that no entry loses a fate it had."""
    b = _FATE_BOUNDARY.search(rest)
    if b:
        return rest[:b.start()], rest[b.end():].strip()
    head, dot, tail = rest.partition(".")
    return head, tail.strip() if dot else ""


def _death_place(fate: str):
    """(printed, nominative) for where the fate sentence places the death."""
    c = _CAMP.search(fate)
    if c:
        camp = c.group("camp")
        return camp, to_nominative(camp) or camp
    j = _JASENOVCU.search(fate)
    if j:
        return j.group(0), "Stara Gradiška" if "Grad" in j.group(0) else "Jasenovac"
    v = _DEATH_VERB.search(fate)
    tail = fate[v.end():] if v else fate
    # A place governed by something other than the death is passed over: "iz
    # posade u Rečici" is the garrison the killers came from, "za vrijeme
    # izbjeglištva u Bosni" the flight the person died during ("... 8. 3. 1943.
    # kod Livna").  Both became reachable when the fate began to be read from
    # its first word (see _FATE_BOUNDARY); before that the cut at the first
    # full stop usually fell after them.
    p = next((m for m in _PLACE_AFTER.finditer(tail)
              if not _NOT_THE_DEATH.search(tail[:m.start()])), None)
    if not p:
        return "", ""
    place = p.group("place")
    place = re.sub(r"^(?:selu|šumi|zatvoru|bolnici|mjestu|zaseoku|jami|kući)\s+", "", place)
    if p.group("prep") == "kod":
        # "kod Banskog Kovačevca": near, in the genitive; kept as printed
        return p.group(0), ""
    return place, _village(place) or to_nominative(place) or ""


def read(pages):
    rows, unread = [], []
    counters = {}
    for e in _entries(pages):
        if e["list"] == "memorial":
            continue
        text = re.sub(r"\s+", " ", e["text"]).replace("­", "")
        if e.get("group_to"):
            yield_rows = _group_rows(e, text)
            rows.extend(yield_rows)
            continue
        head, _, tail = text.partition(",")
        text = _unspace(head) + _ + tail
        h = _HEAD.match(text)
        if not h:
            unread.append(text)
            continue
        rest = h.group("rest")
        y = _YEAR.match(rest)
        by, rest = (y.group("y"), y.group("rest")) if y else ("", rest)
        particulars, fate = _split_fate(rest)
        parts = [p.strip() for p in particulars.split(",", 2)]
        nationality = parts[0] if parts and re.fullmatch(rf"[{_UP}][{_LO}]+", parts[0] or "") else ""
        occupation = ""
        if nationality and len(parts) > 1:
            occupation = re.split(r"[.,;]", parts[1])[0].strip()
        dp_printed, dp = _death_place(fate)
        dates = list(_DATE.finditer(fate))
        dy = dates[-1].group("y") if dates else ""
        father = h.group("father") or ""
        n = counters[(e["village"], e["list"])] = counters.get((e["village"], e["list"]), 0) + 1
        rows.append({
            "record_id": f"{BOOK.id}/{e['list']}/{_slug(e['village'])}/{n}",
            "list": e["list"], "serial": n, "serial_printed": e["n"],
            "surname": h.group("surname").title(),
            "given_name": h.group("given").title(),
            "alias": h.group("alias") or "",
            "father_name": father,
            "father_name_nom": ("" if not father else father if father.endswith(".")
                                else genitive_to_nominative(father)),
            "birth_year": by, "death_year": dy,
            "nationality": nationality, "occupation": occupation,
            "death_place_printed": dp_printed, "death_place": dp,
            "birth_place": e["village"], "birth_place_inferred": True,
            "village": e["village"], "fate": fate,
            "page": e["page"], "row_raw": text,
        })
    return rows, unread


#: the book's own table of the dead by village (part two's introduction):
#: "5  Blatuša  106 18 20 45 352 79 9 440 485 34,64" -- the number before the
#: percentage is the village's total of fallen fighters and victims
_TABLE_ROW = re.compile(r"^\s*\d{1,2}\s+(?P<name>[A-ZŠĐČĆŽ][\w. ]+?)\s{2,}(?P<nums>[\d\s.,']+?)\s*$")


def _abbrev_match(name):
    words = name.replace(".", ". ").split()
    for v in VILLAGES:
        vw = v.split()
        if len(vw) != len(words):
            continue
        if all((w.rstrip(".").lower() == x.lower()) or (w.endswith(".") and x.lower().startswith(w[:-1].lower()))
               for w, x in zip(words, vw)):
            return v
    return VILLAGES_BY_JOIN.get(name.replace(" ", "").lower())


VILLAGES_BY_JOIN = {v.replace(" ", "").lower(): v for v in VILLAGES}
VILLAGES_BY_JOIN["kablari"] = "Kablar"


def book_totals(pages):
    """{village: the book's own total of the dead}, from its table."""
    out = {}
    for lines in pages[:40]:
        for line in lines:
            m = _TABLE_ROW.match(line)
            if not m:
                continue
            v = _abbrev_match(m.group("name").strip())
            nums = re.findall(r"\d+(?:,\d+)?", m.group("nums"))
            if not v or len(nums) < 2:
                continue
            if re.search(r"[.,]\d\d$", m.group("nums").strip()):
                out.setdefault(v, int(re.findall(r"\d+", m.group("nums"))[-3]))
            elif "," in nums[-1]:
                out.setdefault(v, int(nums[-2]))
            else:
                out.setdefault(v, int(nums[-1]))
    return out


def _group_rows(e, text):
    """One row per member of a family printed as a single entry."""
    text = re.sub(r"(?<=\d) (?=\d)", "", text)
    names, _, fate = text.partition(" svi ")
    fate = fate.split(".", 1)[1].strip() if "." in fate else fate
    m = re.match(rf"^(?P<surname>[{_UP}]{{2,}})\s+(?P<rest>.*)$", names)
    if not m:
        return []
    surname = m.group("surname")
    members = re.findall(rf"(?:([{_UP}][{_LO}]+)\s+)?([{_UP}]{{2,}})\s*,?\s*(1[89]\d{{2}})", m.group("rest"))
    dp_printed, dp = _death_place(fate)
    dates = list(_DATE.finditer(fate))
    out = []
    for i, (father, given, by) in enumerate(members):
        out.append({
            "record_id": f"{BOOK.id}/{e['list']}/{_slug(e['village'])}/g{e['n']}-{i + 1}",
            "list": e["list"], "serial": None, "serial_printed": f"{int(e['n']) + i}",
            "surname": surname.title(), "given_name": given.title(), "alias": "",
            "father_name": father, "father_name_nom": genitive_to_nominative(father) if father else "",
            "birth_year": by, "death_year": dates[-1].group("y") if dates else "",
            "nationality": "", "occupation": "",
            "death_place_printed": dp_printed, "death_place": dp,
            "birth_place": e["village"], "birth_place_inferred": True,
            "village": e["village"], "fate": fate, "page": e["page"],
            "row_raw": text,
        })
    return out


def _groups(rows):
    out = {}
    for r in rows:
        out.setdefault((r["village"], r["list"]), []).append(r)
    return out


def _slug(s):
    return re.sub(r"\s+", "-", s.lower())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    (pdf,) = fetch(BOOK, args.verbose)
    pages = pages_of(pdf)
    rows, unread = read(pages)
    totals = book_totals(pages)
    read_n = {}
    for r in rows:
        read_n[r["village"]] = read_n.get(r["village"], 0) + 1
    # a run of ten or more serials missing between two consecutive entries is
    # (checked by eye, Dugo Selo 131-179) a printed page the scan lacks
    gaps = []
    for (v, l), group in _groups(rows).items():
        ns = [int(r["serial_printed"]) for r in group if str(r["serial_printed"]).isdigit()]
        for a, b in zip(ns, ns[1:]):
            if 10 <= b - a <= 80:
                gaps.append({"village": v, "list": l, "after": a, "next": b})
    checks = [{"village": v, "book": totals.get(v), "read": read_n.get(v, 0)} for v in VILLAGES]
    by_list = {}
    for r in rows:
        by_list[r["list"]] = by_list.get(r["list"], 0) + 1
    villages = sorted({r["village"] for r in rows})
    report = {"rows": len(rows), "by_list": by_list, "villages": len(villages),
              "villages_with_no_rows": sorted(set(VILLAGES) - set(villages)),
              "book_total": sum(totals.values()),
              "villages_whose_count_matches": sum(1 for c in checks if c["book"] == c["read"]),
              "village_checks": checks,
              # NOT a count of missing people: OCR misreads serials ("132." for 432)
              "serial_jumps_some_are_missing_pages": gaps,
              "entries_not_read": unread}
    out = write_rows(BOOK, rows, report)
    print(f"{BOOK.id}: {len(rows)} rows {by_list} over {len(villages)} villages, "
          f"{report['villages_whose_count_matches']} of {len(VILLAGES)} village totals match "
          f"(book {report['book_total']}), {len(unread)} not read -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
