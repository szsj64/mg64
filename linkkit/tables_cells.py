# -*- coding: utf-8 -*-
"""Part of :mod:`linkkit.tables`, which documents it and
re-exports every name defined here.  Split out of that module verbatim on
2026-09-29 (refactor phase 2); read its docstring first.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from statistics import median
from typing import Dict, List, Optional, Sequence, Tuple

from . import campplace, ocr
from .schema import Person

try:
    from .scnorm import genitive_to_nominative
except Exception:                                        # pragma: no cover
    def genitive_to_nominative(x):
        return x


# ---------------------------------------------------------------- tokenizing

# The comma is there because the scans put it there.  A full stop and a comma
# differ by a few pixels of tail on this typescript, and the OCR loses the
# difference: volume I's Br. 223 prints "15," and "17," in a column of "12.",
# "13.", "14.", "16.".  Nothing else in the corpus is shaped this way -- the
# three cells that match the comma form are all running numbers, and a year
# with a comma after it ("1942,") is caught by `_YEAR` a line earlier in
# `cell_type` -- so the widening is a shape rule and not a repair fitted to
# one page: it says that a number alone in a cell is a number whichever of the
# two marks the scanner thought it saw.  The cost of not reading it is not the
# number, which nothing needs, but the row: an unnumbered line is not a row of
# the table, so its name never becomes the referent of the repeat marks below
# it, and Br. 223's rows 16 to 18 took their surname from the woman five lines
# above instead of from the man they were printed under.
_SERIAL = re.compile(r"^(\d{1,4})\s*[.),]?\s*$")
# "12. Surname Given" -- the point after the number is sometimes lost, so it is
# optional when what follows is capitalized, which a stray number in running
# text is not
_SERIAL_INLINE = re.compile(
    r"^(\d{1,4})\s*(?:[.)]\s+(?=\S)|\s+(?=[A-Z\u010c\u0106\u017d\u0160\u0110]))")


@dataclass
class Cell:
    col: int          # starting column in the source line
    text: str

    def __repr__(self):
        return f"({self.col},{self.text!r})"


# A cell is a non-space run in which *single* spaces are allowed ("1875. g.")
# but a run of two or more ends it.  Written as "non-space, then any number of
# (optional single space + non-space)" rather than with a lookahead: a greedy
# optional group would happily swallow the gap between two one-character cells,
# which is exactly the shape of a pair of ditto marks.
_CELL = re.compile(r"\S(?:\s?\S)*")


def tokenize(line: str) -> List[Cell]:
    """Split a layout line into cells on runs of 2+ spaces, keeping positions."""
    return [Cell(m.start(), m.group(0)) for m in _CELL.finditer(line)]


#: Words that are never a column caption and always the middle of one.
#:
#: "i" is the conjunction "and".  It is here alone, and the temptation to widen
#: the gap that ends a caption cell instead was tried and rejected: the
#: compositor sets some headings with wide word spacing ("Ime   i   prezime",
#: volume III's Br. 21) and others with narrow gaps between adjacent headings
#: ("Ime i prezime   Vjera", volume I's Br. 223), so no single threshold reads
#: both, and raising it merged as many captions as it repaired.
_CAPTION_JOINERS = frozenset({"i"})


def tokenize_caption(line: str) -> List[Cell]:
    """Split a column-caption line into cells, rejoining a split caption.

    Captions are tokenized exactly as data rows are, and then a cell that is
    nothing but a conjunction is put back into the caption it was torn out of,
    together with whatever followed it.  Volume III's Br. 21 heads its name
    column "Ime   i   prezime" with three spaces between the words, which the
    data tokenizer -- rightly, for a data row -- reads as three cells; two of
    them then drift one column to the right, and the table's "Mjesto" column
    ends up declared a name column and its ages a year of birth.

    Nothing else about the line is treated differently, which is the point: the
    caption row is the table's own statement about itself, and the less this
    function does to it before it is read the better.
    """
    out: List[Cell] = []
    for c in tokenize(line):
        joins = c.text in _CAPTION_JOINERS or (
            bool(out) and out[-1].text.split()[-1] in _CAPTION_JOINERS)
        if out and joins:
            out[-1] = Cell(out[-1].col, f"{out[-1].text} {c.text}")
        else:
            out.append(c)
    return out


# ---------------------------------------------------------------- classifying

# "1922.", "1922. g.", "1920. god." -- and "1920. g-", because the abbreviation
# mark after the "g" is one of the commonest OCR casualties in these scans
_YEAR = re.compile(r"^(1[89]\d{2})\s*[.,]?\s*(?:g(?:od)?\s*[.,\u2013-]?)?$")
# Only ever reached for the suffixed forms ("38 g.", "38 godina"): a bare "38"
# matches `_SERIAL` above and is typed "serial" first.  That is deliberate and
# not an ordering slip.  One cell cannot tell an age from a running number, and
# these rosters are numbered far more often than they are aged, so guessing
# per cell would mistype a whole serial column on the strength of its two-digit
# rows.  The bare ages are recovered a level up instead, where there is
# evidence to recover them with: `column_types` demotes a "serial" column that
# does not count upward and whose values are small and heavily repeated.
_AGE = re.compile(r"^(\d{1,2})\s*(?:g(?:od)?\.?|godina)?$")
_REGNO = re.compile(r"^\d{1,4}\s*[-\u2013/]\s*[IVXAB]{1,4}\.?$")
# The unit designations the camp's own rosters print.  Volume II's Br. 356, the
# 3,205-name roster that is the only large document with this column, sets a
# Roman numeral for the labor groups, sometimes subdivided ("IX.a", "IX-b",
# "IXb"); "E" and "K" for two lettered units; "U.B." for the *ustaska bolnica*,
# the camp hospital, which the roster itself expands once ("U.B. (Ustaska
# bolnica"); and "B.S." for the *brzi sklop*, the rapid-assembly workshop, which
# it likewise expands once ("I.B.S. (Brzi sklop)") and which is printed both
# alone and after a numeral.
#
# This is the *only* work-group vocabulary in the package, and, as with
# `_NATION` above, it is deliberately used for two different jobs: `cell_type`
# votes a column with it and `read_work_group` decides what may be stored in a
# cell of such a column.  A separate list for the second job would drift.
_GROUP_UNIT = (r"(?:[IVX]{1,4}(?:\s*[.,-]?\s*B\s*\.?\s*S"
               r"|\s*[.,-]?\s*[ab](?![^\W\d_]))?"
               r"|E|K|U\s*\.?\s*B|B\s*\.?\s*S)")
_GROUP = re.compile(rf"^(?:grupa\s*)?{_GROUP_UNIT}\s*[.,]?\s*(?:\(.*\))?$", re.I)
_GROUP_PREFIX = re.compile(r"^(?:grupa|gr\.?)\b", re.I)
# The same unit, matched at the *head* of a cell rather than against the whole
# of it, so that whatever the printer set beside it can be handed back.
_GROUP_CODE = re.compile(rf"^({_GROUP_UNIT})\s*[.,]?", re.I)
# A cell fragment made of nothing but punctuation.  Used only to recognize the
# debris a mangled repeat mark leaves in front of the value; see
# `read_work_group`.
_PUNCT_ONLY = re.compile(r"^[^\w]+$")
# Punctuation the compositor -- or the scanner -- sets between the unit and
# whatever follows it: a stop, a comma, a bracket, a dash of any width, the
# dagger that stands for "died", a stray quote.  None of it is part of either
# half, so it is trimmed off both ends of the remainder.
_GROUP_TRIM = " .,;:\u2014\u2013-+'\u2019()"
# A Roman numeral as these documents actually set one: in capitals, in
# canonical form, and at least two letters long.  It marks the month in a date
# and the labor group on a roster, and when either of those columns spills it
# leaves the numeral standing in the name cell.
#
# All three conditions earn their place, and each is there to keep a real name
# out.  :func:`ocr.roman_to_int` is lenient by design -- it upper-cases first,
# and it accepts forms no compositor would set -- which is right where it is
# used, on a cell already known to hold a date, and wrong here: asked of every
# name token in the corpus it says yes to "Vili" and to "Cvi", both of them
# given names printed in these volumes, and to the "i" that is simply the word
# "and".  Demanding capitals refuses all three.  Demanding two letters leaves
# the single capitals alone, because "I." and "V." in a name cell are far more
# likely to be somebody's initial, which is a field this parser fills.
# Demanding the canonical form refuses "IIII" and "VV", which are not numerals
# but the scan of something else.
_ROMAN_STRICT = re.compile(r"^(?=[IVXLC])"
                           r"C{0,3}(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})$")
_DATE = re.compile(r"^\d{1,2}\s*[./]\s*(?:[IVX]{1,4}|\d{1,2})\s*[./]?\s*\d{2,4}\.?$")
_MONTH_YEAR = re.compile(r"^\d{1,2}\s*\.\s*(1[89]\d{2})\.?$")
_FATE = re.compile(r"^(ubijen[ao]?|umr[loa]|strijeljan[ao]?|streljan[ao]?|"
                   r"nestao|nestala|likvidiran[ao]?|razmenjen[ao]?|"
                   r"pu\u0161ten[ao]?|pobjegao|pobegao|odveden[ao]?)\b", re.I)
# The nationalities and confessions these lists are capable of printing.  It is
# the census vocabulary of interwar Yugoslavia rather than an inventory of what
# this corpus happens to contain: a closed vocabulary assembled from one corpus
# is a lookup table for that corpus and fails on the next document added.  The
# entries not attested here -- Poljak, Rusin, Talijan, Bugarin -- are in for
# that reason and cost nothing.
#
# This is the *only* nationality vocabulary in the package, and it is used for
# two different jobs on purpose: `cell_type` votes a column with it, and
# `read_nationality` decides whether a cell in such a column may be stored.
# Two vocabularies for one field drift apart -- see the head of `fate.py` for
# what that cost the last time it happened.
_NATION = re.compile(r"^(srbin|srbi|srpkinja|hrvat|hrvatica|jevrej(?:in|ka)?|"
                     r"\u017eidov(?:ka)?|musliman(?:ka)?|slovenac|slovenka|"
                     r"rom(?:kinja)?|ciganin|ciganka|crnogorac|crnogorka|"
                     r"jugosloven(?:ka)?|nijemac|njemica|ma\u0111ar(?:ica)?|"
                     r"madjar(?:ica)?|\u010deh|\u010dehinja|slovak(?:inja)?|"
                     r"poljak(?:inja)?|rusin(?:ka)?|ukrajinac|ukrajinka|"
                     r"rus|ruskinja|talijan(?:ka)?|bugarin|bugarka|makedonac|"
                     r"makedonka|albanac|albanka|tur\u010din|austrijan(?:ac|ka)|"
                     r"pravoslav(?:ac|ka|an|na)|katolik(?:inja)?)\.?$", re.I)


def read_nationality(text: str) -> Tuple[Optional[str], str]:
    """Split a nationality column's cell into the nationality and the rest.

    A nationality column is voted by majority like any other, so a good many of
    its cells are not nationalities.  In this corpus the great majority of those
    are repeat marks: volume III's Prilog 12 sets the word once per village and
    dittoes it down the rest, and the scan renders that mark as ``»j``, ``>J``,
    ``5»``, ``i»``, ``' „`` and a dozen further one-offs, none of which occurs
    often enough for `ditto_vocabulary` to learn it.  Storing such a cell would
    put ``»j`` in a linkage field, and -- because the resolver makes every value
    it stores the thing the dittos below it inherit -- one scanning artifact
    would become a hundred fabricated nationalities.  The fate column beside it
    has had this guard since it was written; the nationality column was simply
    left out of it.

    Returning ``None`` means "this cell states no nationality".  It never means
    "this cell repeats the one above": that would be guessing, and a guess here
    manufactures an ethnicity for a named person, which is the single worst
    thing this parser could do.  The reading is withdrawn instead.

    The remainder is returned because the two columns are printed side by side
    and the scan sometimes joins them: ``Srbin ubijen`` is one cell holding a
    nationality and a fate, and dropping the whole cell would lose both.  The
    caller decides what to do with the remainder; this function only cuts.

    A hyphenated compound is one nationality if every part of it is one --
    ``Rom-Hrvat``, which the Prilog sets for a family of seven.
    """
    t = (text or "").strip(" .,")
    if not t:
        return None, ""
    head, _, rest = t.partition(" ")
    head = head.strip(" .,")
    parts = [pt for pt in head.split("-") if pt]
    if not parts or len(parts) != head.count("-") + 1:
        return None, ""       # a leading or trailing hyphen: not a compound
    if not all(_NATION.match(pt) for pt in parts):
        return None, ""
    return head, rest.strip(" .,")


def read_work_group(text: str) -> Tuple[Optional[str], str]:
    """Split a work-group column's cell into the unit and the rest.

    Volume II's Br. 356 sets the word *grupa* once, in its first row, and for
    the three thousand rows below it prints a repeat mark in the label's place
    and the unit beside it -- "grupa IX." once, then "„ IX.", "» V.", ",, II."
    down the page.  The mark stands for the *label* and not for the value, so
    it is not a ditto in the sense `ocr.is_ditto` means: the value it is
    printed next to is the row's own.  Where the scan resolved the two into
    separate cells `_to_typed` already dropped the mark; where it ran them into
    one cell -- which happens whenever the printer set them close together --
    the whole of it was stored, and 239 records carried a work group of "„ E"
    or "» V" or "' „ IX".

    The label is therefore read as a position rather than as a word: whatever
    stands before the unit is the label, and a repeat mark or the scanning
    debris one decays into ("' „", ">,", ">•", "» «") occupies it just as the
    word does.  Up to three such fragments are stepped over, which is as many
    as this scan ever produced; anything that is neither punctuation nor a
    recognized repeat mark stops the walk, so the sixteen rows where the *name*
    column bled into this one ("Joso, Ivana „ III") are refused rather than
    half-read.

    Returning ``None`` means "this cell states no work group", never "it
    repeats the one above" -- the same rule as `read_nationality`, and for the
    same reason: the resolver makes every value it stores the thing the dittos
    below inherit, so admitting one piece of debris fabricates a unit for every
    row under it.

    The remainder is returned because this column carries a second thing.  For
    perhaps one row in ten the roster adds what became of the man -- "V.
    (Likvidiran 5.XI.44.)", "III. — Otpušten 30.IV.44", "IX.b. Obješen
    21.IX.44" -- and those statements were being stored as though they were the
    name of a labor unit while the record's ``fate`` stayed empty.  Some rows
    print the outcome and no unit at all ("Otpušten", "(Umro)"), so a remainder
    is returned with a ``None`` unit as well.  This function only cuts; the
    caller decides what the remainder is.
    """
    # The label itself, where the printer set the word rather than a mark for
    # it.  Taken off before the walk below and not inside it, so that a row
    # printing the word and no unit ("grupa   Otpusten") does not carry the
    # caption into the remainder and from there into a fate field.
    t = _GROUP_PREFIX.sub("", (text or "").strip(), count=1).strip(" .,")
    for _ in range(4):
        if not t:
            return None, ""
        m = _GROUP_CODE.match(t)
        if m:
            return m.group(1).strip(" .,"), t[m.end():].strip(_GROUP_TRIM)
        head, _sp, rest = t.partition(" ")
        if not (_PUNCT_ONLY.match(head) or ocr.is_ditto(head)):
            return None, t.strip(_GROUP_TRIM)
        t = rest.strip()
    return None, t.strip(_GROUP_TRIM)


def is_group_label(text: str) -> bool:
    """True where a cell holds the work-group column's *label* and nothing else.

    The companion to :func:`read_work_group`, and needed for the same page.
    Br. 356 sets "grupa" once at the head of each of its fifty pages and a
    repeat mark under it for the rest, and on the pages where the scan put the
    word a column to the left of where it belongs, the column it lands in is
    the one the vote calls ``name`` -- that column really does carry name
    fragments on other pages, so the vote is not wrong, and four cells of a
    word are not going to overturn fifty-nine of a name.

    What follows from that is the damage.  The word is stored as the name the
    column stated, the repeat marks below it inherit it in the ordinary way,
    and the row builder then joins it to the name it recovered from the serial
    cell: 138 people came out as "Sabljak Drago, Sime grupa", whose patronymic is
    then refused because "Sime grupa" is not a patronymic.  One misplaced
    caption costs a hundred and thirty-eight fathers' names.

    The test is for the label *alone*, which is what makes it safe to apply to
    a name.  "grupa IX." states a work group and is a cell of the group column
    doing its job; "grupa" states nothing at all, and a cell that states
    nothing cannot be the thing a person was called.  No surname in these three
    volumes is the common noun for a labor gang.
    """
    t = (text or "").strip()
    return bool(t) and not _GROUP_PREFIX.sub("", t, count=1).strip(" .,")


# Parentheses belong inside a name cell: these lists print the patronymic, and
# sometimes the age, in brackets -- "Brkić (Pavla) Milan (star 37 g.)".
_NAMEISH = re.compile(r"^[A-Z\u010c\u0106\u017d\u0160\u0110][\w\u010d\u0107\u017e\u0161\u0111"
                      r"\u010c\u0106\u017d\u0160\u0110.'\u2019 ,()-]{2,}$")
_NOISE = re.compile(r"^[^\w]+$")

#: A capitalized word of at least three letters, anywhere in the cell.  This is
#: the whole of the test in :func:`looks_like_place`; see it for why.
_PLACEISH = re.compile(r"[A-Z\u010c\u0106\u017d\u0160\u0110][^\W\d_]{2,}")

# words that mark a cell as an occupation rather than a place
_OCCUPATION_HINT = re.compile(
    r"(ar|a\u010d|a\u0161|ac|nik|lac|d\u017eija|ista|ent|or|er)\.?$|"
    r"^(trg\.|priv\.|zem\.|\u0111ak|u\u010denik|radnik|te\u017eak|doma\u0107ica|dijete|"
    r"dete|bez zan|nema|slu\u017eb)", re.I)


def cell_type(text: str) -> str:
    t = (text or "").strip()
    if not t or _NOISE.match(t) or ocr.is_ditto(t):
        return "other"
    # a year before a serial: "1942." satisfies both, and a four-digit 18xx/19xx
    # is a year far more often than a running number.  Lists long enough to
    # reach 1900 are voted column-wise anyway, so a handful of year-shaped
    # serials cannot flip a serial column.
    if _YEAR.match(t):
        return "year"
    if _SERIAL.match(t):
        return "serial"
    if _NATION.match(t):
        return "nationality"
    if _FATE.match(t):
        return "fate"
    if _GROUP_PREFIX.match(t) or (_GROUP.match(t) and len(t) <= 12):
        return "group"
    if _REGNO.match(t):
        return "regno"
    if _DATE.match(t) or _MONTH_YEAR.match(t):
        return "date"
    # Only a suffixed age reaches this line; see the note on `_AGE` above for
    # why a bare one is left typed "serial" and recovered column-wise instead.
    if _AGE.match(t):
        return "age"
    # "86. Cvetković Branko" -- the printer does not always leave enough
    # space between the running number and the name for the tokenizer to split
    # them, so the same column reads as a bare serial on one page and as
    # serial+name on the next.  Type it as a serial either way; the row builder
    # peels the number off and keeps the remainder as the name.
    m = _SERIAL_INLINE.match(t)
    if m and _NAMEISH.match(t[m.end():]):
        return "serial"
    if " " in t and _NAMEISH.match(t):
        return "name"
    if _OCCUPATION_HINT.search(t) and t[:1].islower():
        return "occupation"
    if _NAMEISH.match(t):
        return "place"
    if t[:1].islower():
        return "occupation"
    return "other"


def looks_like_place(text: str) -> bool:
    """True when a cell could be the name of a place as printed.

    The place columns were the only typed columns with no validity test of
    their own, and the consequence was visible in the export: 82 of the 688
    stated birth places and 214 of the 2,070 stated last residences were not
    places at all but the debris of a badly scanned column of repeat marks --
    ``tt``, ``i»``, ``»>``, ``— „ —``, ``11``, ``St`` -- or, in the last
    residence column of volume III's Br. 35, a lower-case occupation
    (``krojač``, ``postolar``, ``đak``) that the printer set one column to the
    left of where the caption says it belongs.  A column is typed by majority
    vote or by its caption, and neither is a claim about every one of its
    cells; this is the same test the year, age, sex and father columns have
    had, applied to the two fields that lacked it.

    The test is that the cell contains a capitalized word of at least three
    letters.  Every place name any of these volumes prints has one, including
    the short ones -- ``Bar``, ``Beč``, ``Foča``, ``Pale``, ``Zgb.``,
    ``Wien`` -- and no repeat mark, initial or lower-case occupation does.

    It is deliberately an unanchored search and not :data:`_NAMEISH`, which is
    anchored and would be the obvious thing to reuse.  Anchoring it destroys
    three values these volumes really print: ``. . . Daruvar``, where the OCR
    kept the leader dots that ran to the column, and ``Brodn/S`` and ``Hum
    n/Sutli Zagreb``, where the slash of *na* is not in ``_NAMEISH``'s
    character class.  Requiring only that a capitalized word occur somewhere
    keeps all three.

    Being a test on the *shape of a place name* rather than on OCR artifacts,
    it fires less often, not differently, as the scan improves: a re-OCR that
    reads the repeat marks correctly leaves fewer cells failing it, and a
    re-OCR that reads ``. . . Daruvar`` as ``Daruvar`` still passes.
    """
    return bool(_PLACEISH.search(text or ""))


def looks_like_occupation(text: str) -> bool:
    """True when a cell could be the trade the page states, as printed.

    The last of the typed columns to get a validity test, and the one that
    needed it most, because ``occupation`` is where :func:`cell_type` sends
    every lower-case cell it cannot otherwise place -- it is the catch-all, not
    a recognized shape -- and because a column is typed by majority vote, so a
    handful of votes decides what happens to all of its cells.  Volume II's
    Br. 355 is the case that shows both at once: the compositor set *grupa
    III.* once and a repeat mark under it, the scan turned two of those marks
    into a bare lower-case ``n``, and those two votes carried the column away
    from ``group``, which had one, and gave fifty-eight men a trade reading
    *grupa III.*

    The test is that ``cell_type``, asked about this cell alone, says
    ``occupation`` too.  It is the only reader this parser has, and where it
    names some other type for the cell on its own -- a group, a place, a name,
    a nationality, a running number -- that is what the cell is, whatever the
    column vote said about its neighbors; and where it can name no type at all
    the cell is scanner debris, ``...`` or ``— „ —`` or a lone ``C``.  Nothing
    unfamiliar is refused by this: ``cell_type``'s last line sends *every*
    cell that begins in lower case to ``occupation``, so a trade this study has
    never heard of still passes, which is the whole reason the catch-all is
    worth keeping rather than replacing with a vocabulary.

    The cost is stated rather than hidden.  Of the 276 cells this withholds,
    eleven really are the trade the page states, and every one of them is
    withheld for something printed in front of the word or over its first
    letter: ``Priv. čin.`` twice, ``Ak. slik.``, ``Mg. ph.`` and ``Učenica``
    are capitalized, and the capital is what makes ``cell_type`` read them as a
    name or a place; ``[priv.] činovnik``, ``»brijač``, ``— fotograf`` and
    ``— priv. činovnik`` carry an editorial bracket or a leader glyph that the
    scan glued to the front; ``. . . dnik`` and ``. . . namješ.`` are words the
    scan broke off mid-way.  The other 265 are not trades at all.  A parser
    that states no trade for eleven people who had one is preferable to one
    that states a false trade for two hundred and sixty-five who did not,
    which is the trade-off ``_HEADER_TYPES`` already makes in so many words.

    The length floor is the other half of it, and it is aimed at the same
    thing.  ``cell_type``'s last line sends a *one-letter* lower-case cell to
    ``occupation`` as readily as a word, and a repeat mark that the scan
    reduced to ``c``, ``n``, ``li``, ``ff`` or ``ti`` is exactly that: 65 of
    the 276 cells, all of them in the three documents whose repeat-mark columns
    scanned worst, and not one of them anything but debris.  Nothing shorter
    than three characters is a trade in these volumes -- the shortest real one
    is ``đak`` -- so the floor costs nothing here, and where it is wrong it is
    wrong in the direction of stating no trade rather than a false one.

    The closing semicolon is the third part, and it is aimed at a different
    thing: prose.  Volume I's Br. 103 is a police order rather than a table, and
    it sets its sixty-nine Roma as sixty-nine clauses of one sentence, each
    closed by a semicolon -- "24 god. star, iz Remeta, oženjen;" -- so what lands
    in the column the vote called ``occupation`` is a clause about a man's age,
    home, marriage and cart.  Seven of the twelve that survive the two tests
    above survive them because the scan broke the clause across lines and left a
    lower-case fragment (``nim konjem;``, ``lima, 2 konja i jednom kravom;``);
    the other five open with the patronymic or a nickname (``sin Stjepanov,
    ...``, ``zvani „Kožić" ...``).  A trade set in a table cell is a noun phrase
    and is not punctuated as a clause, and no other cell in these three volumes
    ends in a semicolon, so the test withholds those twelve and nothing else,
    taking 264 to 276.  It is the compositor's punctuation, so a
    better scan of Br. 103 matches it at least as often, not less.  Only the
    semicolon: four cells in Br. 48 end in a *comma* (``priv. činov,``,
    ``trg. pomoč,``) where the scan read an abbreviating point as one, and those
    are real trades.
    """
    t = (text or "").strip()
    return (len(t) >= 3
            and not t.endswith(";")
            and cell_type(t) == "occupation")
