# -*- coding: utf-8 -*-
"""Nominal lists the generic detector cannot see, declared one by one.

:func:`linkkit.listparse.looks_like_list` decides from the shape of the text
whether a document holds a nominal list, and it is built for tables: runs of
two or more spaces between columns, an entry per line.  A handful of Miletić's
documents print their lists another way, and until 2026-09-27 not one of them
was read.  Three layouts occur:

``prose``
    a numbered paragraph per person, running on over several lines:
    ``1.) PETROVIĆ MARKO, tvornički radnik iz Beočina, rođ. 1910. u Beočinu,
    sin Ilije i Ane ...`` (a constructed line in the document's form).  The release order of 14 July 1944 (vol. III,
    Br. 196) is the example that exposed the gap: 170 people, with father,
    birth year and birth place, and the corpus's only list of the released.
``short``
    a numbered line of name, father and year: ``1) Vranić Vida, Karlo, 1927.
    rkt.`` -- the daily reports on the women of Stara Gradiška.
``columns``
    two numbered entries to a line, name and village:
    ``1) Radulović Risto — Mahovljani     26) Vasić Stojan — Rogolji``.

The documents are DECLARED, not detected, for the reason :data:`EXCLUDED`
exists: a numbered paragraph is also how these volumes print a list of offices
a decision is copied to, a witness's narrative, and -- twice -- a list of the
PERPETRATORS a witness names.  A detector loose enough to find the first kind
would find the others, and a perpetrator entered as a victim is the one error
this corpus must never make.  So every document read here was read by a person
first, and the reason it is or is not a list of victims is written beside it.

Nothing is inferred beyond what the entry prints, as everywhere in this
package: no fate is set from the document's purpose (a release order states no
fate for the person, it orders an act); a birth place printed after the year
("rođ. 1910. u Beočinu") is kept as printed, in the locative, flagged
``birth_place_from_prose``, with a nominative beside it only where the ending
settles one (``birth_place_nominalized``; see
:func:`linkkit.listparse.set_prose_birth_place` -- until 2026-09-28 none was
taken); a residence "iz X" is kept as printed, in the genitive, with no
nominative claimed; and a woman's husband ("ž. Osmana", "žena pok. Milana") is
never filed as her father.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence, Tuple

from . import ocr, tables
from .schema import Person, add_flag

#: (volume id, document key) -> (layout, name order, why it is a list of
#: victims or of persons held, as read).  Keys are the segmenter's.  The name
#: order is the document's own convention, read off the page: ``surname`` when
#: the surname is printed first ("PETROVIĆ MARKO"), ``given`` when the given
#: name is ("Ivan Marko sin pok. Ante"; examples here are constructed).  The linkage sorts name parts before
#: blocking, so a wrong order would not lose a link; it would put the wrong word
#: in the surname field of the record a reader sees.
DECLARED: Dict[Tuple[str, str], Tuple[str, str, str]] = {
    ("knjiga3", "main-196"): ("prose", "surname",
        "release order of 14 VII 1944: 170 persons to be freed from the camps"),
    ("knjiga3", "main-069"): ("prose", "given",
        "gendarmerie proposal of 30 VI 1942 that 26 persons be sent to the camps"),
    ("knjiga3", "main-083"): ("prose", "given",
        "proposal that 27 persons be sent to a camp"),
    ("knjiga3", "main-082"): ("prose", "given",
        "proposal that 20 persons be sent to a camp"),
    ("knjiga1", "main-199"): ("prose", "surname",
        "report of 8 X 1942 on the Jews of Gradačac sent to a camp"),
    ("knjiga2", "main-245"): ("prose", "given",
        "request that thirteen members of Partisan families be sent to a camp"),
    ("knjiga1", "main-210"): ("columns", "surname",
        "order that 51 persons be sent to a camp, two to a line"),
    ("knjiga3", "main-193"): ("short", "surname",
        "daily reports on the women of Stara Gradiška, June 1944"),
    ("knjiga3", "main-197"): ("short", "surname",
        "daily reports on the women of Stara Gradiška"),
    ("knjiga3", "main-203"): ("short", "surname",
        "daily reports on the women of Stara Gradiška"),
    ("knjiga3", "main-206"): ("short", "surname",
        "daily reports on the women of Stara Gradiška, October 1944"),
    # Two columns of entries to a page, which the table detector read as one
    # row per printed line and so joined the left entry's surname to the
    # right entry's given name ("1. Jovičić Stevo  17. Radić Krsta" became
    # "Jovičić Krsta").  Found by the inquiry of 2026-09-28; declared here so
    # that each column is read on its own (see :func:`_two_columns`).
    # Crna kuća: a table whose place column the detector read into the names
    # (73 of 76 name fields wrong: "9. MARIĆ Ivo 32 g. Rebrovac" -- a constructed line of that form -- gave the
    # given name "Rebrovac").  Each entry is "N. SURNAME Given ... NN g." with
    # "sin/kći Father" on the line beneath: see the ``ledger`` layout.
    ("knjiga1", "main-157"): ("ledger", "surname",
        "police list of July 1942 of prisoners in the Crna kuća gaol assigned "
        "to the concentration camps"),
    ("knjiga3", "prilog-005"): ("twocol-names", "surname",
        "the 127 people of 50 families of Čenkovo who disappeared in Jasenovac"),
    ("knjiga1", "main-139"): ("twocol-names", "surname",
        "request that 24 named persons be sent urgently to Stara Gradiška"),
    ("knjiga3", "main-060"): ("twocol-prose", "surname",
        "proposal that 58 German Jewish emigrants be sent to Jasenovac"),
}

#: Where the list stands in a two-column document: it begins after the first
#: line containing the first phrase and ends before the first line containing
#: the second (None: the end of the document).  Read off the page, so that a
#: letterhead ("NEZAVISNA DRŽAVA HRVATSKA", three capitalized words) is never
#: read as a person.
REGIONS: Dict[Tuple[str, str], Tuple[str, Optional[str]]] = {
    ("knjiga3", "prilog-005"): ("STANOVNICI SELA", None),
    ("knjiga1", "main-139"): ("sliedeće osobe:", "Umoljava se"),
    ("knjiga3", "main-060"): ("emigranti-židovi:", "Gore navedeni emigranti"),
}

#: Documents that print numbered persons who are NOT to be read as a list of
#: victims or of persons held, with the reason.  Checked before anything else,
#: and never parsed, whatever any detector says.
EXCLUDED: Dict[Tuple[str, str], str] = {
    ("knjiga3", "main-244"):
        "a witness names members of the camp guard: a list of PERPETRATORS",
    ("knjiga3", "main-230"):
        "a witness statement; its numbers are the camps and events it recounts",
    ("knjiga1", "main-178"):
        "a letter characterizing named prisoners' conduct under interrogation",
    ("knjiga3", "main-180"):
        "a table of 23 proposed for pardon whose columns the OCR has separated "
        "into blocks; names, villages and years cannot be re-joined reliably",
}

# The start of an entry: a running number, then the entry.
_ENTRY = re.compile(r"^\s{0,14}(\d{1,4})\s?[.)]\)?\s+(?P<body>\S.*)$")
# Two entries on one line, in the ``columns`` layout.
_SECOND = re.compile(r"\s{3,}(?=\d{1,3}\)\s)")
# Offices a document is addressed to are also numbered; these are not people.
_ADDRESSEE = re.compile(
    r"^(?:POGLAVN|GLAVN|ZAPOVJEDN|ZAPOVEDN|KOTARSK|OBLASN|ISLJEDN|RAVNATELJ|"
    r"ODSJEK|ODJEL|OVOM|OVO\b|MINISTARSTV|USTA[ŠS]K|ŽUPSK|ZUPSK|REDARSTV|"
    r"NAČELN|NACELN|PREDSTOJN|VELIK|ORUŽN|ORUZN|SUDBEN|DRŽAVN|DRZAVN|"
    r"SABIRN|LOGOR|SATNIJ|BOJNA|POSTAJ|UPRAV)", re.I)
# Where the name proper ends in a prose entry.
_NAME_END = re.compile(
    r",|\s(?:sin|kći|kci|nezak|ž\.|žena|ud\.|udova|iz|rođ|rod\.|r\.|star|vjere|"
    r"grko|rkt|pok\.|ima|imade|je|koji|koja|kao)\b|\s[—–-]\s", re.I)
# The father: "sin Ilije i Ane" (two parents, the first is the father), or a
# single parent whose genitive is the masculine -a ("kći pok. Stjepana").  A
# single parent in -e is most often the MOTHER ("sin Kate", "kći Anđelke") and
# is not taken; nor is anything after "nezak." (born out of wedlock: the parent
# named is the mother).  This loses the few fathers whose genitive ends in -e
# (Mate, Jove) -- the safe direction.
_FATHER = re.compile(
    r"(?<!nezak\. )\b(?:sin|kći|kci)\s+(?:pok(?:ojnog|\.)?\s+)?"
    r"(?P<f>[A-ZŠĐČĆŽ][a-zšđčćž]{1,})(?P<two>\s+i\s+(?:pok(?:ojne|\.)?\s+)?[A-ZŠĐČĆŽ])?")
_BORN_YEAR = re.compile(
    r"\b(?:ro[dđ](?:en[a]?|\.)?|r\.)\s*(?:\d{1,2}\.\s*(?:[IVXLl1]{1,4}|\d{1,2})\.?\s*)?"
    r"(?P<y>1[89]\d{2})\b")
#: A section heading in the daily reports.  Recorded as the record's list
#: context, never as its fate: "sent to Jasenovac" is not "died".
_SECTION = re.compile(r"^\s*(Prido[šs]l\w*|Odpu[ćc]en\w*[^\n]{0,30}|Otpu[ćcšs]\w+[^\n]{0,30}|"
                      r"Otpu[šs]ten\w*|Pu[šs]ten\w*|Umrl\w*|Premje[šs]ten\w*[^\n]{0,30})\s*:?\s*$")
#: A row-level note printed after the place, as in "B. Laminci pušten".
_ROW_NOTE = re.compile(r"\s+(pu[šs]ten\w*|otpu[šs]ten\w*|umr\w*|ubijen\w*)\s*\.?$", re.I)
_TITLES = frozenset({"dr", "ing", "prof", "mr", "inž"})
_SURNAME_END = re.compile(r"(?:i[cć]|vi[cć]|ski|ska|ov[aić]?)$", re.I)
_ROMAN_OR_DIGITS = re.compile(r"^(?:[IVXLCivxlc]+|\d+)\.?$")
_BARE_YEAR = re.compile(r"\b(?P<y>1[89]\d{2})\b")
_AGE = re.compile(r"\bstar[a]?\s+(?P<a>\d{1,3})\.?\s*god", re.I)
# A ledger's age column: "31 g." (knjiga1 main-157).
_LEDGER_AGE = re.compile(r"(?<![\d.])(?P<a>\d{1,3})\s*g\.")
# Words that open a ledger's second line when it names a relation, not a name.
_RELATION = re.compile(r"^(?:sin|kći|kci|supruga|udova|ž\.|žena)\b", re.I)


def _ledger_name(body: str) -> str:
    """The name column of a ledger entry: its first line up to the first gap
    of three spaces or the age, and the second line's first column too where
    the first holds the surname alone ("6. KARABEGOVIC  22 g." over
    "Munira  islam")."""
    lines = body.split("\n")
    cell = re.split(r"\s{3,}|\s\d{1,3}\s*g\.", lines[0].strip(), 1)[0].strip()
    # the surname alone, or a double surname set wholly in capitals
    # ("55. HODŽIĆ SALIHOVIĆ" over "Mujo", constructed): the given name is on the next line
    alone = len(cell.split()) == 1 or all(
        w.isupper() for w in cell.split() if len(w) > 1)
    if alone and len(lines) > 1:
        second = re.split(r"\s{3,}", lines[1].strip(), 1)[0].strip()
        if second and not _RELATION.match(second):
            cell = f"{cell} {second}"
    return cell
_ORIGIN = re.compile(r"\biz\s+(?:sela\s+)?(?P<o>[A-ZŠĐČĆŽ][\wšđčćžŠĐČĆŽ]+"
                     r"(?:\s+[A-ZŠĐČĆŽ][\wšđčćžŠĐČĆŽ]+)?)")
_DITTO = re.compile(r"^[\"„“”»«,.\s]+$")


#: The name order of documents the TABLE parser reads (:mod:`linkkit.listparse`),
#: where the order the page prints is not one the parser's evidence can find.
#: (volume id, document key) -> (the document's order, the printed serials of
#: the rows printed the other way, why, as read).  ``given`` is "Given
#: Surname", ``surname`` is "Surname Given".
#:
#: :func:`listparse._fix_name_order` decides a row from the patronymic ending
#: where exactly one of its two names carries one, and otherwise from a margin
#: over the document; these lists are mostly Jewish, German and Hungarian names
#: with no ending on either side, so the margin was never reached and the rows
#: were left as printed, given name in the surname field.  Found by the inquiry
#: of 2026-09-28 (``inquiry/acquire_sources.md``, M7) and read off every row.
#:
#: The listed serials take the other order outright, before the ending is
#: consulted, because a person read them; every other row is decided as before,
#: the ending first and the declared order where the ending says nothing.
NAME_ORDER: Dict[Tuple[str, str], Tuple[str, frozenset, str]] = {
    ("knjiga1", "main-105"): ("given", frozenset(),
        "receipt for 47 persons taken into the camp, every item printed "
        "given name first"),
    ("knjiga1", "main-106"): ("given", frozenset({13, 17, 20, 53, 54}),
        "receipt for 54 persons taken into the camp, printed given name "
        "first; items 13, 17, 20, 53 and 54 are printed surname first (the "
        "surnames of items 13 and 53 are surnames in Br. 105, the same "
        "families)"),
    ("knjiga1", "main-184"): ("surname", frozenset({1, 2, 3, 4}),
        "letter offering 30 NOP members for exchange: items 1-4 are printed "
        "given name first and in the accusative, items 5-30 surname "
        "first; the case is left as printed"),
}


def name_order(book_id: str, key: str) -> Optional[Tuple[str, frozenset, str]]:
    return NAME_ORDER.get((book_id, key))


def is_declared(book_id: str, key: str) -> bool:
    return (book_id, key) in DECLARED


def exclusion(book_id: str, key: str) -> Optional[str]:
    return EXCLUDED.get((book_id, key))


def _page_of(line_index: int, page_breaks: Sequence[int], start: int) -> int:
    page = start
    for k, brk in enumerate(page_breaks):
        if line_index >= brk:
            page = start + k + 1
        else:
            break
    return page


#: Where a right-hand column begins: a run of three or more spaces ending at or
#: past this column.  The gutter moves from page to page (prilog-005 sets it at
#: about 38 on one page and 50 on the next), so no one position is used.
_GUTTER_FROM = 28
_GAP = re.compile(r"\s{3,}")
# A right-hand entry's serial the OCR left in front of the gap:
# "... u Bremmen, 27.       Kahn Herbert".
_TRAILING_SERIAL = re.compile(r"\s(\d{1,3}\.)\s*$")


def _split_line(line: str) -> Tuple[str, str]:
    """(left, right) halves of one printed line of a two-column page."""
    if line[:_GUTTER_FROM].strip() == "":
        return "", line.strip()             # only the right column is printed
    for m in _GAP.finditer(line):
        if m.end() >= _GUTTER_FROM and m.end() < len(line):
            left, right = line[:m.start()], line[m.end():]
            serial = _TRAILING_SERIAL.search(left)
            if serial:
                left, right = left[:serial.start()], serial.group(1) + " " + right
            return left.rstrip(), right.strip()
    return line.rstrip(), ""


def _two_columns(lines: Sequence[str], page_breaks: Sequence[int],
                 region: Tuple[str, Optional[str]]
                 ) -> Tuple[List[str], List[int]]:
    """The declared region's lines, re-set as one column, page by page.

    Each page's left column is read to its foot and then its right column,
    which is the order the running numbers follow.  Returns the lines and the
    page breaks re-expressed in them, so that every entry still cites the page
    it is printed on.
    """
    start, stop = region
    begin = next((i + 1 for i, l in enumerate(lines) if start in l), None)
    if begin is None:
        raise ValueError(f"declared region start {start!r} is not in the document")
    end = len(lines)
    if stop is not None:
        end = next((i for i, l in enumerate(lines) if i >= begin and stop in l), end)
    out: List[str] = []
    breaks: List[int] = []
    bounds = [b for b in page_breaks] + [len(lines)]
    page_start = 0
    for brk in bounds:
        lefts, rights = [], []
        for i in range(max(page_start, begin), min(brk, end)):
            left, right = _split_line(lines[i])
            lefts.append(left)
            rights.append(right)
        if brk < len(lines):
            out.extend(lefts + rights)
            breaks.append(len(out))
        else:
            out.extend(lefts + rights)
        page_start = brk
    return out, breaks


def _entries(lines: Sequence[str], layout: str
             ) -> List[Tuple[int, int, str, Optional[str]]]:
    """(line index, serial, entry text, section heading) per numbered entry.

    A number starts an entry only if it continues the running sequence: the
    first entry, or a number no more than three past the last one (a skipped
    serial is common in these scans; a year at the head of a continuation line,
    "1914. u Maču ...", is not a serial and would otherwise open a new person).
    Two-column layouts carry two sequences side by side, so there the test is
    the next number of either column.  A section heading ("Pridošle:",
    "Odpućene za Jasenovac") restarts the numbering and is carried on every
    entry beneath it.
    """
    out: List[Tuple[int, int, str, Optional[str]]] = []
    open_entry: Optional[List] = None
    seen: List[int] = []
    section: Optional[str] = None

    # A ledger entry is a prose entry whose lines are kept apart, because its
    # first line is a row of columns and the name is the first of them.
    joiner = "\n" if layout == "ledger" else " "
    if layout == "ledger":
        layout = "prose"

    def close():
        nonlocal open_entry
        if open_entry:
            out.append((open_entry[0], open_entry[1], joiner.join(open_entry[2]),
                        open_entry[3]))
            open_entry = None

    def continues(n: int) -> bool:
        if not seen or n == 1:
            return True
        return any(0 < n - k <= 3 for k in seen[-2:])

    if layout == "names":
        # One person to a line; a number, where printed, numbers the family
        # the line opens (prilog-005) or the person (main-139), and is kept
        # as the serial of that line only.
        for i, raw in enumerate(lines):
            line = raw.strip()
            if not line:
                continue
            m = _ENTRY.match(line)
            if m:
                out.append((i, int(m.group(1)), m.group("body").strip(), section))
            else:
                out.append((i, None, line, section))
        return out

    for i, raw in enumerate(lines):
        line = raw.rstrip()
        head = _SECTION.match(line)
        if head:
            close()
            section = ocr.squeeze(head.group(1)).strip(" :")
            seen = []
            continue
        parts = _SECOND.split(line) if layout in ("columns", "short") else [line]
        started = False
        for part in parts:
            m = _ENTRY.match(part)
            if m and int(m.group(1)) < 1800 and (layout != "prose"
                                                 or continues(int(m.group(1)))):
                close()
                n = int(m.group(1))
                if n == 1 and seen and layout != "prose":
                    seen = []
                seen.append(n)
                open_entry = [i, n, [m.group("body").strip()], section]
                started = True
                if layout != "prose":
                    close()
        if started:
            continue
        # A prose entry runs on until the next number, a blank line, or a
        # footnote marker standing alone.
        if open_entry and layout == "prose":
            if not line.strip() or re.match(r"^\s*\d{1,2}\s*$", line):
                close()
            else:
                open_entry[2].append(line.strip())
    close()
    return out


def _normalize_capitals(name: str) -> str:
    """Title-case a name set in capitals, including one an OCR slip left a
    lower-case letter in ("ALIHODŽlC JUSUF")."""
    letters = [c for c in name if c.isalpha()]
    if letters and sum(c.isupper() for c in letters) >= 0.7 * len(letters):
        return " ".join(w[:1].upper() + w[1:].lower() for w in name.split())
    return name


def _name_part(body: str, layout: str) -> str:
    if layout == "columns":
        return re.split(r"\s[—–-]\s", body, 1)[0]
    if layout == "short":
        return body.split(",", 1)[0]
    m = _NAME_END.search(body)
    return body[:m.start()] if m else body


def parse(book, seg, lines: Sequence[str], page_breaks: Sequence[int],
          printed_pages: Optional[Sequence[Optional[int]]] = None) -> List[Person]:
    """Read one declared document's entries into Person records."""
    layout, order, why = DECLARED[(book.id, seg.key)]
    declared_layout = layout
    if layout.startswith("twocol-"):
        lines, page_breaks = _two_columns(lines, page_breaks,
                                          REGIONS[(book.id, seg.key)])
        layout = layout[len("twocol-"):]
    people: List[Person] = []
    last_origin: Optional[str] = None
    for index, serial, body, section in _entries(lines, layout):
        ledger_name = _ledger_name(body) if layout == "ledger" else None
        text = ocr.squeeze(body.replace("\n", " "))
        if _ADDRESSEE.match(text):
            continue
        cut = ledger_name if ledger_name is not None else _name_part(text, layout)
        if layout == "names":
            # "Kovačević Milka ml." and "... st.": the younger and the elder
            # of two of a name, printed to tell them apart; not part of it
            cut = re.sub(r"\s+(?:ml|st)\.?$", "", cut.strip())
        raw_tokens = [t for t in cut.strip(" .,;:-—").replace(".", " ").split()
                      if t.lower() not in _TITLES]
        name_raw = _normalize_capitals(cut.strip(" .,;:-—"))
        tokens = [t for t in name_raw.replace(".", " ").split()
                  if t.lower() not in _TITLES]
        if not (2 <= len(tokens) <= 4):
            continue
        if any(_ROMAN_OR_DIGITS.match(t) or not tables.is_name_token(t)
               for t in tokens):
            continue
        # The document's convention decides, unless the entry itself says
        # otherwise: a surname ending (-ić, -vić, -ski) on one end and not the
        # other is the same evidence listparse uses to catch a reversed list,
        # and some of these letters mix the two orders line by line.
        first_s = bool(_SURNAME_END.search(tokens[0]))
        last_s = bool(_SURNAME_END.search(tokens[-1]))
        # A page that sets the surname in capitals says which word it is, and
        # that outranks an ending: "MARKOVAC Ivan" (a constructed line of main-157's form).
        caps = [k for k, t in enumerate(raw_tokens) if len(t) > 1 and t.isupper()]
        caps_prefix = (layout == "ledger" and caps
                       and caps == list(range(len(caps))) and len(caps) < len(tokens))
        if layout == "ledger" and len(caps) == 1 and caps[0] in (0, len(tokens) - 1):
            first_s, last_s = caps[0] == 0, caps[0] != 0
        if caps_prefix:
            order_here = "caps"
        elif first_s and not last_s:
            order_here = "surname"
        elif last_s and not first_s:
            order_here = "given"
        else:
            order_here = order
        if order_here == "caps":
            surname, given = " ".join(tokens[:len(caps)]), " ".join(tokens[len(caps):])
        elif order_here == "given":
            given, surname = " ".join(tokens[:-1]), tokens[-1]
        else:
            surname, given = tokens[0], " ".join(tokens[1:])
            # "Hodžić Delić Hilmija": a second word with a surname's ending,
            # followed by a given name, is the second half of a double surname
            if len(tokens) == 3 and _SURNAME_END.search(tokens[1]) \
                    and not _SURNAME_END.search(tokens[2]):
                surname, given = " ".join(tokens[:2]), tokens[2]
        page = _page_of(index, page_breaks, seg.start_pdf_page)
        printed = (printed_pages[page - 1] if printed_pages
                   and 1 <= page <= len(printed_pages) else seg.printed_page)
        p = Person(
            book=book.id, volume=book.volume, document_key=seg.key,
            document_number=seg.number, document_series=seg.series,
            document_title=seg.title, printed_page=printed, pdf_page=page,
            archival_signature=seg.signature, row_raw=text,
            list_context=section, profile=f"declared/{declared_layout}",
        )
        p.serial = serial
        p.surname, p.given_name, p.name_raw = surname, given, cut.strip()
        rest = text[len(cut):]
        if layout == "short":
            # "Vranić Vida, Karlo, 1927. rkt.": the chunk after the name is the
            # father, printed in the nominative.
            chunks = [c.strip(" .") for c in text.split(",")[1:]]
            if chunks:
                father = re.sub(r"\s*(?:1[89]\d{2}|rkt|gr|grk|isl|žid|ev)\b.*$", "",
                                chunks[0]).strip(" .")
                if father and tables.is_patronymic(father):
                    p.father_name = p.father_name_nom = father
            y = _BARE_YEAR.search(rest)
            if y:
                p.birth_year = y.group("y")
        elif layout == "columns":
            place = re.split(r"\s[—–-]\s", text, 1)
            if len(place) == 2:
                value = place[1].strip(" .,")
                note = _ROW_NOTE.search(value)
                if note:
                    # a note printed on the row itself, as the parser reads a
                    # fate column: the row says it, so it is recorded
                    p.fate = note.group(1)
                    value = value[:note.start()].strip(" .,")
                if _DITTO.match(value) and last_origin:
                    value = last_origin
                if value and tables.looks_like_place(value):
                    p.origin_place = p.origin_place_nom = value
                    last_origin = value
        else:
            f = _FATHER.search(rest)
            if f and "nezak" not in rest[:f.start()].lower()[-12:]:
                name = f.group("f")
                if (f.group("two") or name.endswith("a")) and tables.is_patronymic(name):
                    p.father_name = name
                    from .listparse import genitive_to_nominative
                    nom = genitive_to_nominative(name)
                    p.father_name_nom = nom or None
            # A ledger prints the age, not a birth year, and its "r." is a
            # school class ("đak 5 r."), so a year after it is the arrest date.
            y = _BORN_YEAR.search(rest) if layout != "ledger" else None
            if y:
                p.birth_year = y.group("y")
                # "rođ. 1910. u Beočinu": the place printed straight after the
                # year, in the locative, read by the same rule and stored the
                # same way as listparse's prose rows (printed form in
                # ``birth_place``, a nominative beside it only where the ending
                # settles one).  The author's decision of 2026-09-28.
                from .listparse import prose_birth_place, set_prose_birth_place
                born_in = prose_birth_place(rest[y.end():])
                if born_in:
                    set_prose_birth_place(p, born_in)
            a = _AGE.search(rest)
            if a and int(a.group("a")) <= 120:
                p.age = a.group("a")
            if layout == "ledger" and not p.age:
                a = _LEDGER_AGE.search(text)
                if a and int(a.group("a")) <= 120:
                    p.age = a.group("a")
            o = _ORIGIN.search(rest)
            if o:
                # "iz Beočina" governs the genitive: the printed form is kept
                # and no nominative is claimed (see listparse on the same rule)
                p.origin_place = o.group("o")
                add_flag(p, "origin_place_from_prose_row")
        add_flag(p, "declared_list")
        p.record_id = f"{book.id}/{seg.key}/L{index}.{serial}"
        p.confidence = tables.score_row(p)
        people.append(p)
    return people
