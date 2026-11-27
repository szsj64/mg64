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
from linkkit.tables_cells import (  # noqa: F401
    tokenize,
)


# ---------------------------------------------------------------- context

_LOCALITY = re.compile(r"^[A-Z\u010c\u0106\u017d\u0160\u0110][A-Z\u010c\u0106\u017d\u0160\u0110 ]{2,}:?$")
_DATE_LINE = re.compile(r"^\d{1,2}\.?\s*(?:[IVX]{1,4}|\d{1,2})\.?\s*\d{2,4}\.?$")


_CAPTION = re.compile(
    r"^(ime|prezime|ime i prezime|red\.?|redni|r\.?\s*br\.?|broj|zanimanje|"
    r"odakle|mjesto|mesto|godina|god\.?|starost|napomena|narodnost|opaska|"
    r"primjedba|primedba|zvanje|spol|vjera|vera|zabilje\u0161ka|zabele\u0161ka|"
    r"prebivali\u0161te|zavi\u010daj|dob|struka|\u010dlanova)\b", re.I)


def is_header_line(line: str) -> bool:
    """True for the table's own column captions ("Ime i prezime  Odakle  ...").

    Two captions on one line is the test: a single one of these words can be a
    surname (Broj\u010devi\u0107) or a value ("radnik  bez zanimanja"), but a line that
    puts two of them in two different columns is the head of the table.  A cell
    containing a figure is a value, not a caption -- "God. 1901" would otherwise
    read as the caption "god.".
    """
    cells = tokenize(line)
    return sum(1 for c in cells
               if _CAPTION.match(c.text) and not any(ch.isdigit() for ch in c.text)) >= 2


#: What a printed column caption says the column holds.
#:
#: The list is ordered and the first rule that fires wins, because these
#: captions overlap on purpose.  "Ime, prezime i o\u010devo ime" names a father and
#: is nevertheless the *name* column, so the surname rule is tested first;
#: "Godina ro\u0111enja" contains "ro\u0111enja" and is nevertheless a year, so the year
#: rule is tested before the birthplace rule.  Every pattern here was written
#: against a caption that actually occurs in these three volumes -- there are
#: thirty-one such tables -- and not against a general vocabulary of Serbo-
#: Croatian table headings, which is why the comment on each group names the
#: heading it came from.
#:
#: A caption that matches nothing leaves the column to the vote, which is the
#: right default: the vote is what parses the two hundred tables that print no
#: caption at all.
_HEADER_TYPES: List[Tuple[re.Pattern, str]] = [
    # "Prezime i ime", "Ime i prezime", "Ime, prezime i o\u010devo ime", "Prezime"
    (re.compile(r"prezim"), "name"),
    # "Ime oca i majke", "Ime oca", "o\u010devo ime".  "Ime majke" is deliberately
    # not here: this parse has no field for a mother's name, and typing the
    # column "father" so that it lands in one would be a fabrication.  It is
    # dropped instead, and the cell is still in ``row_raw``.
    (re.compile(r"ime\s*majke"), "other"),
    (re.compile(r"ime\s*oca|o[c\u010d]ev"), "father"),
    # "Mati\u010d. broj", "Mati\u010dni broj" -- the camp's own registration number.
    # Tested before the serial rule because the caption's second line is the
    # bare word "broj", which the serial rule would claim.
    (re.compile(r"mati[c\u010d]"), "regno"),
    # "Ku\u0107e broj", "Broj \u010dlanova" -- a count of houses or of household
    # members, which is not a person-level field at all.  Same reason for the
    # position: it ends in "broj".
    (re.compile(r"ku[c\u0107]|[c\u010d]lanova"), "other"),
    # "Red. br.", "Redni broj", "Tek. broj", "Red.d. br.", "Red."
    (re.compile(r"red\.?\s*br|redni|red\.?\s*d|tek|^red\.?$|^broj$|^br\.?$"),
     "serial"),
    # "Starost", "God. starosti", "dob" -- years lived, not a year of birth
    (re.compile(r"starost|^dob\b"), "age"),
    # "God.", "God. r.", "god. ro\u0111.", "Godina ro\u0111enja", "Dan, mjes. god. ro\u0111.",
    # "Datum ro\u0111." -- all of them state the birth, and where the cell holds a
    # full date the row builder reads the year out of it
    (re.compile(r"\bgod|datum\s*ro|dan\b.*ro|dan,\s*mjes"), "year"),
    # "Rodno mjesto", "Mjesto ro\u0111enja", "Mesto ro\u0111.", "Mjesto i datum ro\u0111enja",
    # "zavi\u010dajnost", and the bare "Mjesto"
    (re.compile(r"rodno|mjesto\s*ro|mesto\s*ro|zavi[c\u010d]aj|^mjesto|^mesto"),
     "place"),
    # "Zadnji boravak", "Mjesto boravi\u0161ta", "prebivali\u0161te", "odakle je",
    # "Iz mjesta", "selo" -- where the person lived, not where they were born
    (re.compile(r"zadnji|boravak|boravi[s\u0161]|prebival|odakle|iz\s*mjesta|"
                r"iz\s*sela|^selo"), "origin"),
    # "Zanimanje", "Zanim.", "Zvanje", "Struka"
    (re.compile(r"zanim|zvanje|struka"), "occupation"),
    # "Narodnost", "Narod.", "pripadnost"
    (re.compile(r"narodnost|narod\.|pripadnost"), "nationality"),
    # "Vjera", "Vera"
    (re.compile(r"vjera|^vera\b"), "religion"),
    # "Spol"
    (re.compile(r"spol"), "sex"),
    # "Do\u0161ao u Jasenovac", "Datum" (of deportation) -- a date belonging to the
    # camp rather than to the person
    (re.compile(r"do[s\u0161]ao|^datum"), "date"),
    # Captions this parse has no field for.  They are mapped explicitly rather
    # than left to the vote, because the vote files them under whatever they
    # look like -- "Dr\u017eavljans." reads as an occupation -- and a fabricated
    # occupation is worse than a dropped citizenship.
    # "Napomena", "Opaska", "Opazka", "Primjedba", "Zabilje\u0161ka",
    # "Razlog internacije", "Dr\u017eavljans.", "Logor"
    (re.compile(r"napomena|opask|opazk|primjedb|primedb|zabilje|zabele|"
                r"razlog|dr[z\u017e]avljan|^logor"), "other"),
    # The bare "Ime", reached only when none of the rules above did
    (re.compile(r"^ime\b"), "name"),
]


def _caption_type(fragment: str) -> Optional[str]:
    """The type a single printed caption fragment names, or ``None``."""
    for rx, t in _HEADER_TYPES:
        if rx.search(fragment):
            return t
    return None


def header_types(header_rows: Sequence[Dict[int, str]], n_cols: int
                 ) -> List[Optional[str]]:
    """Read a column type per column off the table's own printed captions.

    ``header_rows`` are the caption lines already assigned to the same column
    anchors as the data rows, so each entry maps a column index to the caption
    text standing over that column.  A caption is normally set over two lines
    ("Tek. / broj", "Rodno mjesto / zavi\u010dajnost") and the two lines are kept as
    separate fragments rather than joined, because joining them manufactures
    strings no printer set: where a short second line drifts one column to the
    left, joining would produce "Dr\u017eavljans. Jasenovac" and a rule written for
    either half would then be matching a caption that does not exist.

    Each fragment is matched independently and the rules are tried in their own
    order, so the most specific caption over a column wins whichever line it
    was printed on.  Letter-spaced captions ("O p a s k a") are closed up first.

    Nothing is returned for a header that captions two running numbers.  Many
    of these pages print the same table twice side by side, and one header then
    runs across both; :func:`detect_panels` normally splits them before this is
    called, and a second "Redni broj" surviving into the caption row means it
    did not.  The two halves cannot be told apart by caption -- both say
    "Prezime i ime" -- so the columns would be read as one row with two names
    and one of the two people would be lost, which is what happened to three of
    them in volume III's Br. 90.  The vote handles that page as it did before.
    """
    frags: List[List[str]] = [[] for _ in range(n_cols)]
    for row in header_rows:
        for i, text in row.items():
            if 0 <= i < n_cols and text.strip():
                frags[i].append(ocr.despace(text.strip().lower()))
    out: List[Optional[str]] = [None] * n_cols
    for rx, t in _HEADER_TYPES:
        for i, fs in enumerate(frags):
            if out[i] is None and any(rx.search(f) for f in fs):
                out[i] = t
    if out.count("serial") > 1:
        return [None] * n_cols
    return out


def is_context_line(line: str) -> Optional[str]:
    """An ALL-CAPS locality heading or a bare date line, in force from here on."""
    s = line.strip().rstrip(":")
    if not s or len(s) > 60:
        return None
    if _DATE_LINE.match(s):
        return s
    if _LOCALITY.match(s + ":"):
        # De-space letter-spaced headings: the print sets some locality names
        # with wide letter spacing, which OCR renders as "B ATINJ ANI".  The
        # signal is a heading made mostly of one- and two-character tokens; a
        # normal multi-word heading such as "IZ KONCENTRACIONOG LOGORA" is not
        # touched.
        toks = s.split()
        if len(toks) >= 2 and sum(1 for t in toks if len(t) <= 2) >= len(toks) / 2:
            return re.sub(r"\s+", "", s)
        return ocr.squeeze(s)
    return None


#: Camp names as they appear in a Miletić document's *title*, matched loosely.
#:
#: These patterns are deliberately looser than the ones in
#: :mod:`linkkit.campplace`, which enumerate their accepted endings, and the
#: difference is a difference in the input rather than in care.  ``campplace``
#: reads free-text place fields from 657,101 canvass returns, where a bare
#: ``jasenov\w*`` sweeps in the unrelated villages Jasenovčani, Jasenovača and
#: Jasenovci.  This function reads the editorially written titles of the 101
#: nominal-list documents, where the camp is named in whatever case the
#: sentence puts it -- ``logor Jasenovac``, ``logora Jasenovac``,
#: ``logoraša Jasenovca`` -- and a pattern that enumerated endings would drop
#: the genitive.  Every title this matches has been read: all 44 name the camp
#: and none names a village.
#:
#: The order matters only for reporting; nothing chooses between two matches
#: any more.  Twelve documents name more than one camp in their title, and for
#: a long time the first pattern tested simply won -- so "Spisak od 50 žena
#: upućenih iz koncentracionog logora Stara Gradiška u logor Jasenovac", a
#: document about a transfer *to* Jasenovac, labeled all 48 of its people
#: Stara Gradiška.  That was defended on the ground that the value is a camp
#: either way, which is true of the string and false of the claim: the record
#: went on to say, of a named person, that she died at a particular place, on
#: the strength of a coin toss between two patterns.  Choosing correctly is not
#: available either, because it would mean *reading* the document -- deciding
#: which of the two camps it places each person in, which is exactly the
#: adjudication this package refuses to perform.
#:
#: So where a title names more than one camp the canonical death place is left
#: empty and every name is carried in ``extra`` instead.  See
#: :func:`camps_from_title` and :func:`sources.miletic.to_record`.  The point is
#: sharpest in prilog-010, whose title reads "Jasenovac - Stara Gradiška" and
#: whose closing sentence exempts one man of the 42 -- so even the document does
#: not say the same thing about everyone on it.
#:
#: **Fourteen further documents are reached the same way through the fallback**,
#: 578 records, because a document whose own title names no camp inherits the
#: heading of the volume chapter it sits under, and three of Miletić's chapter
#: headings name two: "GLAVA DRUGA: ... U KONCENTRACIONOM LOGORU JASENOVAC -
#: STARA GRADIŠKA ..." and two like it.  Those are the weakest evidence of the
#: three -- an editor's heading over a whole chapter, not even over the one
#: list -- so if a two-camp *title* cannot place an individual, a two-camp
#: chapter heading certainly cannot.  In all: 27 documents, 1,311 records, 9.8%
#: of the roster corpus, whose canonical death place is now empty.  Twenty-six
#: of the 27 name two camps; volume III's prilog-001 names three, and is
#: handled the same way, the rule being "more than one" rather than "two".
CAMPS = [
    (re.compile(r"stara\s*gradi\u0161k|st\.?\s*gradi\u0161k", re.I), "Stara Gradi\u0161ka"),
    (re.compile(r"jasenov", re.I), "Jasenovac"),
    (re.compile(r"jadovn|gospi\u0107", re.I), "Gospi\u0107\u2013Jadovno"),
    (re.compile(r"\u0111akov", re.I), "\u0110akovo"),
    (re.compile(r"lobor", re.I), "Loborgrad"),
    (re.compile(r"kruv[ai]ce|krapje|bro\u010dice", re.I), "Jasenovac (Bro\u010dice/Krapje)"),
]


def camps_from_title(title: str) -> List[str]:
    """Every camp a document's title names, in table order, without repeats.

    Separated from :func:`camp_from_title` because the two answer different
    questions and the difference is the whole of the fix here.  This one asks
    what the title *says*, and a title may say two things; the other asks what
    the parser may safely write into a person's record, and the answer to that
    is nothing at all when the title says two things.
    """
    out: List[str] = []
    for rx, name in CAMPS:
        if rx.search(title or "") and name not in out:
            out.append(name)
    return out


def camp_from_title(title: str) -> Optional[str]:
    """The one camp a document's title names, or ``None``.

    ``None`` covers two different situations and deliberately does not
    distinguish them, because the parser does the same thing in both: a title
    naming no camp and a title naming two are equally unable to tell it where a
    person on the list died.  A caller that needs the distinction should ask
    :func:`camps_from_title`, which returns the names themselves.

    Even the single answer is a statement about the *document* and not about
    any person in it.  See the comment on :data:`CAMPS` for why the patterns
    are loose here and strict in :mod:`linkkit.campplace`.
    """
    named = camps_from_title(title)
    return named[0] if len(named) == 1 else None


#: What kind of document a nominal list is, read from its *title*.
#:
#: This package calls the Miletić corpus "nominal lists" everywhere, and that
#: phrase quietly does a good deal of work.  It invites a reader to take a
#: roster record as a record of somebody held in a camp, and from there as a
#: record of somebody who died in one.  For most of the hundred documents the
#: first of those is right and the second is at least arguable.  For 2,424 of
#: the 13,270 records -- 18.3% of the corpus -- the document's own title says
#: the list was drawn up for some other purpose entirely, and until this table
#: existed nothing in the data said so.
#:
#: Five kinds are distinguished:
#:
#: *exchange list*
#:     Eight documents, 310 records: people offered to, or exchanged with, the
#:     partisans.  Two of the eight report that the exchange took place, so a
#:     person named here may have left the camp alive.
#: *work-detail roster*
#:     Eleven documents, 1,051 records: ten rosters of the camp's tailors and
#:     one receipt for ten inmates taken to work at Mlaka.  A work-detail
#:     roster names people alive and working on the day it was drawn up, and
#:     the same people recur across the ten, which is why the record count here
#:     is much larger than the number of people it concerns.
#: *infirmary day-book*
#:     One document, 826 records: the dental clinic's register at Stara
#:     Gradiška.  It registers *visits* rather than people, and its second
#:     printed column gives the patient's standing -- ``zatočenik`` for an
#:     inmate, but also ``rojnik``, ``vojničar``, ``dužnostnik`` and ``ust.
#:     dužnos.``, which are ranks of the camp's own staff.  A record from this
#:     document is therefore not on its own evidence that the person named was
#:     a prisoner.
#: *list of sentences expiring*
#:     Two documents, 126 records: women at Stara Gradiška whose stated term
#:     was running out.
#: *exhumation report*
#:     One document, 111 records: the dead identified when a grave was opened.
#:     This is the one kind here whose subjects certainly did die, and it is
#:     listed for exactly that reason.  A table of document types that named
#:     only the doubtful ones would be a judgment wearing a description's
#:     clothes.
#:
#: **No fate is affected.**  Not one of the 2,424 records carries a fate at
#: all, so nothing in this package has ever asserted that any of these people
#: died.  What was missing was not a correction but a count, and this is the
#: count.
#:
#: Like :func:`camp_from_title` this is a statement about the *document*: the
#: value is the same for every person on the same list, and it is Miletić's
#: editorial description of the document rather than anything the roster line
#: says.  The patterns are matched first-match-wins; no document in the corpus
#: matches two of them, and every title that matches any of them has been read.
#: ``\bna\s+rad\b`` is as loose as anything here gets and it reaches exactly
#: one document.  A sixth pattern for a camp hospital was drafted and dropped
#: because it matched nothing: a vocabulary entry no source ever reaches is a
#: claim about the corpus that the corpus does not support, which is the same
#: objection :func:`analysis.dq_audit.fate_vocabulary_reach` exists to raise
#: about the fate lists.  ``kroja[c\u010d]`` accepts the flattened spelling for
#: the reason every rule in this parser does: it must not depend on one
#: rendering of the scan, so that a better OCR of the same page still matches.
DOCUMENT_TYPES = [
    (re.compile(r"razmen|razmjen", re.I), "exchange list"),
    (re.compile(r"kroja[c\u010d]|radionic|\bna\s+rad\b", re.I),
     "work-detail roster"),
    (re.compile(r"ambulant", re.I), "infirmary day-book"),
    (re.compile(r"kazn", re.I), "list of sentences expiring"),
    (re.compile(r"iskopavanj", re.I), "exhumation report"),
]


def type_from_title(title: str) -> Optional[str]:
    """What kind of document a title describes, or ``None`` for a plain list.

    ``None`` is the commoner answer and is not a failure: the eighty-odd
    documents it applies to are transports, deportation returns, camp rolls and
    execution lists, which is what the corpus is mostly made of.  See the
    comment on :data:`DOCUMENT_TYPES` for the five exceptions and for why they
    are worth naming.
    """
    for rx, name in DOCUMENT_TYPES:
        if rx.search(title or ""):
            return name
    return None


# A list of women only, said by the editor in his own title, and the formula
# that says the list is *not* one.
#
# Two words carry it and both are attested: ``\u017eena`` ("Spisak od 99 \u017eena
# upu\u0107enih iz logora Stara Gradi\u0161ka") and ``logora\u0161ica``, the feminine of
# ``logora\u0161`` ("Spisak \u017eena logora\u0161ica ..."). Seven documents match, which is
# every document in the corpus whose title names women at all except the three
# excluded below.  ``\u017eensk`` and ``zato\u010denica`` were drafted and dropped
# because they match nothing, on the principle set out at :data:`DOCUMENT_TYPES`:
# a vocabulary entry no source reaches is a claim about the corpus the corpus
# does not support.
#
# ``logora[s\u0161]ic`` accepts the flattened spelling and ``\u017een`` does not, and the
# asymmetry is deliberate rather than an oversight.  Every rule in this parser
# is supposed to survive a re-OCR of the same page, which normally argues for
# accepting the diacritic-stripped form; here the stripped form is a word.
# *Zenica* is a Bosnian town these volumes name, and a title mentioning it
# would be read as a roster of women.  ``logorasica`` collides with nothing, so
# it is admitted; ``zena`` collides, so the caron is required and the cost --
# a title whose scan lost that one caron -- is a document left with the corpus
# default, which is what it had before.
#
# The exclusion is the editor's own formula for a mixed transport, "ljudi,
# \u017eena i dece": men, women and children.  All three documents that carry it
# print both words, so either alone would reach all three; both are kept
# because a list of women *and children* is not a women-only list whichever
# way the phrase is set.  Volume I's Br. 158 and Br. 223 and volume III's Br.
# 76 are the three, and no roster line in any of them is affected either way --
# they are excluded because the rule should be right about them, not because
# including them would have cost something.
_WOMEN_ONLY = re.compile(r"\b\u017een|logora[s\u0161]ic", re.I)
_MEN_AND_CHILDREN = re.compile(r"\bljudi\b|\bdj?ece\b", re.I)


def is_women_only_list(title: str) -> bool:
    """Does this document's own title say its roster is of women only?

    A statement about the *document*, read from the printed heading in the way
    :func:`camps_from_title` and :func:`type_from_title` read one, and used for
    one purpose: it settles which of two three-token name conventions a cell
    without a comma in it follows.  See :func:`split_name`.
    """
    title = title or ""
    return bool(_WOMEN_ONLY.search(title)
                and not _MEN_AND_CHILDREN.search(title))


# ---------------------------------------------------------------- scoring

def score_row(p: Person) -> float:
    """Confidence in [0, 1]: how much of a usable person record we recovered."""
    s = 0.0
    if p.surname:
        s += 0.35
    if p.given_name:
        s += 0.30
    if p.serial is not None:
        s += 0.10
    if p.father_name or p.father_initial:
        s += 0.08
    if p.birth_year or p.age:
        s += 0.07
    if p.birth_place or p.origin_place:
        s += 0.05
    if p.camp_reg_no or p.work_group:
        s += 0.05
    if "name_multi_token" in p.flags or "name_single_token" in p.flags:
        s -= 0.12
    return round(max(0.0, min(1.0, s)), 3)
