# -*- coding: utf-8 -*-
"""Stage 4 of the znaci.org reader: where the name ends.

Part of :mod:`acquire.znaci.persons`, which documents the stage and
re-exports every name defined here, so read that module's docstring
first.

Person entries quoted in this module's comments and docstrings are
constructed stand-ins of the same shape: the repository quotes
no real person's record except the cases the paper itself names.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
from dataclasses import dataclass, asdict, fields as dc_fields
from typing import Dict, Iterator, List, Optional, Tuple

from acquire.znaci import entries as E, layouts, rosters as R, segment
from linkkit import namenorm, ocr, scnorm, tables
from acquire.znaci.persons_row import (  # noqa: F401
    _repair,
)


# ------------------------------------------------------- where the name ends

#: Marks that close a name wherever they stand.
#:
#: The comma and the semicolon are the books' own sentence punctuation and are
#: taken from :data:`acquire.znaci.entries._NAME_ENDS`, so that this stage and
#: the segmenter cannot come to disagree about where a name ends.
#:
#: The asterisk and the bullet are the compositor's marks, and they are here
#: because six of these books use one of them and all six use it at the same
#: place.  Rosters 164_14 and 205_3 set ``JOVANOVIĆ VLADIMIR VOLOĐA * komandant``
#: -- the mark separates the man from his appointment.  Rosters 787 and 788 set
#: ``Arko Jože * 1924 Log t 1944 Pohorje``, where it is the birth symbol.  The
#: two uses have nothing in common except the one thing this stage needs: on
#: neither side of the mark is there any more of the name.
_NAME_ENDS = re.compile(r"[,;*\u2022\u2219\u00b7]")

#: A bracketed patronymic, where the book prints one.  Roster 144 sets
#: ``AVDAGIĆ IBRAHIM (Pašaga)`` and runs the man's biography on directly after
#: it, in a sentence whose first word is capitalized and therefore looks
#: exactly like another given name; :func:`linkkit.tables.split_name` reads a
#: parenthesis as the patronymic, so cutting after the bracket keeps what the
#: book put there and stops before the prose.
#:
#: It is looked for only in front of the marks above, never behind them --
#: except in the books that declare :attr:`Grammar.surname_comma`, where the
#: comma is inside the name and the marks are not consulted at all.
_OPENS_A_BRACKET = re.compile(r"\(")
_CLOSES_A_BRACKET = re.compile(r"\)")

#: Where the biography begins, for the books that run one on after the name in
#: the same sentence.  Both halves are the books' own words, taken from
#: :mod:`linkkit.scnorm` rather than written here, so that a spelling added for
#: Miletić's documents is added for these too: ``_BORN`` already forgives the
#: letterspacing and the missing diacritics these scans are full of
#: (``ro đen``, ``Roden``), and ``_DEATH_VERB`` covers the entries that state no
#: birth at all and open ``Ubijen je 1942``.
#:
#: This is a lexical cut, and every other cut in this stage is typographic.  It
#: is used in one place only and for a reason no typographic rule can meet: a
#: book that sets the name in title case runs it straight into a description
#: whose first word is also title case, because that word begins a sentence.
#: ``Abinun, Blanka Rođena je 1890`` offers the reader nothing but the word
#: itself.  Measured over roster 144's 1,454 entries, 1,451 open their
#: description with one of these verbs.
_BIOGRAPHY_OPENS = re.compile(scnorm._BORN + r"|" + scnorm._DEATH_VERB)

def _head_before_the_biography(rest: str) -> str:
    """How much of ``rest`` stands in front of the biography.

    For the books that print ``Surname, Given (Parents) Rođen je 1910...`` as a
    single running sentence, declared by :attr:`Grammar.surname_comma`.  The
    name ends where the book stops it -- at the parents it sets in brackets or,
    where it brackets nobody, at the first word of the description -- and the
    bracket is kept, because what is inside it is the father.

    >>> _head_before_the_biography("HADŽIĆ, ALIJA AGA (Salih i Fata) Rođen je 1910.")
    'HADŽIĆ, ALIJA AGA (Salih i Fata)'
    >>> _head_before_the_biography("Kabiljo, Blanka Rođena je 1891. godine.")
    'Kabiljo, Blanka '

    Neither stop can be believed on its own, because both can fall a whole
    sentence past the name, and the word that opens that sentence is
    capitalized exactly like a name:

    >>> _head_before_the_biography("Deutsch, Emil Ustaše su ga uhapsile i ubile.")
    'Deutsch, Emil'
    >>> _head_before_the_biography("Kovačić, Stanislav Bio je učenik u Tuzli.")
    'Kovačić, Stanislav'

    What separates those two from the good cases is not the words but the
    distance: in every entry the book sets properly, every token between the
    comma and the stop is name-shaped, and in these the run of name-shaped
    tokens gives out before the stop is reached.  So the stop is believed only
    when the name reaches it.

    Where it does not, how the run gave out says how much to keep.  If it gave
    out at a *lower-case* word, the run has walked into a sentence, and the
    word that opened that sentence is the last one it kept -- these books
    capitalize one word at the start of a sentence and then run on in lower
    case -- so that one word is given back:

    >>> _head_before_the_biography("Kasapović, Todor Radio je u Solani. Ubijen.")
    'Kasapović, Todor'

    If instead it gave out on the *case*, the word it stopped at is the
    sentence's first word and everything before it is the name, which is the
    ``SALIHOVIĆ, ZEJ R | Zejr Salihović je bio borac`` case.  And if giving one
    word back leaves nothing after the comma, the comma is the one thing the
    book has guaranteed and the surname alone is taken.
    """
    opening = _OPENS_A_BRACKET.search(rest)
    closing = (_CLOSES_A_BRACKET.search(rest, opening.end())
               if opening is not None else None)
    opens = _BIOGRAPHY_OPENS.search(rest)
    stop = opens.start() if (opens is not None and opens.start() > 0) else len(rest)
    parents = (opening is not None and closing is not None
               and opening.start() < stop)
    # The parents are not part of the run of name tokens -- "Mehmed i Ajša"
    # contains a lower-case conjunction -- so the run is measured up to the
    # bracket and the bracket is added back after.
    if parents:
        stop = opening.start()

    walked = previous = 0
    lower_case = False
    wanted: Optional[str] = None
    for token in re.finditer(r"\S+", rest[:stop]):
        core = token.group(0).strip(".,;")
        initial = len(core) == 1 and token.group(0).endswith(".")
        if not core or (not initial and not _opens_a_name(core)):
            lower_case = True
            break
        if not initial:
            case = _case_class(core)
            if wanted is None:
                wanted = case
            elif case != wanted:
                break
        previous, walked = walked, token.end()

    if walked >= len(rest[:stop].rstrip()):
        return rest[:closing.end()] if parents else rest[:stop]
    comma = rest.find(",")
    if lower_case:
        walked = previous
    return rest[:walked] if 0 < comma < walked else (
        rest[:comma + 1] if comma > 0 else "")


def _case_class(token: str) -> str:
    """How this token is set: ``"caps"``, ``"title"``, or ``""`` for neither.

    Used only to decide whether the name goes on after a bracketed patronymic,
    where the question is whether the next word is more of the name or the
    first word of the description.  Every one of these books answers it
    typographically -- the name is set one way throughout and the description
    another -- so the token's own case is the evidence and no vocabulary of
    opening words is needed.

    >>> _case_class("МИЛОРАД"), _case_class("Rođen"), _case_class("1924")
    ('caps', 'title', '')
    """
    letters = [ch for ch in token if ch.isalpha()]
    if not letters:
        return ""
    if all(ch.isupper() for ch in letters):
        return "caps"
    if letters[0].isupper():
        return "title"
    return ""


def _name_goes_on(head: str, tail: str) -> str:
    """How much of ``tail`` is still the name, after a bracketed patronymic.

    Two of these books bracket the father's name, and they do it on opposite
    sides of the given name.  Roster 144 sets ``AVDAGIĆ IBRAHIM (Pašaga)`` and
    then runs the biography on; roster 112 sets ``ВАСИЋ (Радосава)
    МИЛОРАД``, with the given name *after* the bracket.  Cutting at the
    closing bracket is right for the first and loses the given name of the
    second -- 588 of 112's entries came out surname-only for exactly that
    reason.

    The two are told apart typographically, not lexically.  Each of these books
    sets the name one way and the description another, so the question "is the
    next word more of the name?" is answered by whether it is set like the name
    already read: ``МИЛОРАД`` matches ``ВАСИЋ``, ``Rođen`` does not match
    ``AVDAGIĆ``.  Keying on the typography rather than on a list of words that
    open a biography is what lets the same rule hold in three languages and two
    alphabets.

    >>> _name_goes_on("ВАСИЋ (Радосава)", " МИЛОРАД, рођен 1912")
    ' МИЛОРАД'
    >>> _name_goes_on("AVDAGIĆ IBRAHIM (Pašaga)", " Rođen je 1924.")
    ''
    """
    wanted = next((c for c in map(_case_class, head.split()) if c), "")
    if not wanted:
        return ""
    stop = _NAME_ENDS.search(tail)
    kept: List[str] = []
    for token in (tail[:stop.start()] if stop else tail).split():
        if _case_class(token.strip(".,;()")) != wanted:
            break
        kept.append(token)
    return (" " + " ".join(kept)) if kept else ""


def _join_line_breaks(tokens: List[str]) -> str:
    """Join back a name the compositor broke across a line.

    These are set in narrow columns, and a long name is hyphenated over the
    break like any other word: ``ALEBIĆ Josipa MILEN- KO``, ``BARIŠIĆ Marka
    MILOVAN BA- TAN``, ``ANDRIĆ Šimuna DO- MINKO``.  The segmenter joins the
    two lines into one entry but leaves the hyphen standing, so the given name
    arrives here as ``KO``, ``TAN``, ``MINKO`` -- short, plausible, and wrong.

    The rule is the hyphen's own: a hyphen at the end of a token, with the rest
    of the word after the space.  It is not the Slovene nom de guerre hyphen,
    which stands *inside* a token (``Jože-Ciril``) and is read in
    :func:`split_name`, and it is not a double surname, which is likewise
    unbroken.

    >>> _join_line_breaks(["ALEBIĆ", "Josipa", "MILEN-", "KO"])
    'ALEBIĆ Josipa MILENKO'
    >>> _join_line_breaks(["Arko", "Jože-Ciril"])
    'Arko Jože-Ciril'
    """
    out: List[str] = []
    for token in tokens:
        if out and out[-1].endswith("-"):
            out[-1] = out[-1][:-1] + token
        else:
            out.append(token)
    return " ".join(out)


def _opens_a_name(token: str) -> bool:
    """Could this token be part of a printed name?

    The test is on the first letter and nothing else: a name token begins with
    a capital in every one of these books, whether they set surnames in
    capitals throughout, in small capitals, or ordinarily.  A token beginning
    with a digit is not a name, and neither is a word of the description that
    follows the name -- which in all three languages begins in lower case,
    because it is the continuation of a sentence and not the start of one.

    This is the whole of the rule, and its weakness is worth stating: a book
    that opens its description with a capitalized word runs the two together.
    Two do.  Roster 160_110 writes ``ARSIC MILOJKO rodjen u Mionici`` -- lower
    case, so the cut lands correctly -- while roster 803 writes ``ANTE BILIĆ
    pok. Petra rođen je``, likewise lower case; the books that capitalize are
    the tabular ones, and those are handled by :attr:`Grammar.name_tokens`
    instead, because there the cut is positional and not lexical.
    """
    for ch in token:
        if ch.isalpha():
            return ch.isupper()
        if ch.isdigit():
            return False
    return False


#: A bracket holding both parents, ``(Tomo i Kata)``, ``(Мехмед и Ајша)``:
#: two capitalized names joined by the word for *and*.  Roster 144 prints the
#: parents this way after 682 of its 1,454 names, and the conjunction is lower
#: case, so the token-by-token reading below stopped at it and left the bracket
#: half open -- ``PERIĆ, MATO (Tomo`` -- which :func:`linkkit.tables.split_name`
#: then refused as a patronymic.  The father is the first of the two, which is
#: the order every one of these books uses; the mother is not a field of the
#: row and stays in ``name_raw`` and ``row_raw``.
_NAME_WORD = r"[A-ZČĆŽŠĐА-ЯЂЈЉЊЋЏ][^\s()]*"
_PARENTS_BRACKET = re.compile(
    r"\((%s)\s+(?:i|и)\s+(%s)\)" % (_NAME_WORD, _NAME_WORD))


def _keep_parents_whole(tokens: List[str]) -> List[str]:
    """Rejoin a parents' bracket that the split on spaces cut into three.

    >>> _keep_parents_whole(["PERIĆ,", "MATO", "(Tomo", "i", "Kata)"])
    ['PERIĆ,', 'MATO', '(Tomo i Kata)']

    Any other bracket is left in pieces, exactly as before -- the rule is for
    the one shape whose inner word is lower case by grammar, not a license to
    read whatever a bracket holds as part of a name:

    >>> _keep_parents_whole(["Stankov", "(vjerovatno", "Uroš", "Marković)*"])
    ['Stankov', '(vjerovatno', 'Uroš', 'Marković)*']
    """
    out: List[str] = []
    at = 0
    while at < len(tokens):
        joined = " ".join(tokens[at:at + 3])
        if len(tokens) - at >= 3 and _PARENTS_BRACKET.fullmatch(joined):
            out.append(joined)
            at += 3
            continue
        out.append(tokens[at])
        at += 1
    return out


def head_of(text: str, layout: Optional[E.Layout] = None,
            grammar: Optional["Grammar"] = None) -> Dict[str, object]:
    """Cut the printed name off the front of an entry.

    Returns the serial the book printed against the entry, where it prints one,
    and the name as printed.

    >>> head_of("Akrap I. Ante, rođen 1922. godine u Sinju")["name_raw"]
    'Akrap I. Ante'
    >>> head_of("ARSIC MILOJKO rodjen u Mionici.")["name_raw"]
    'ARSIC MILOJKO'
    >>> head_of("Arko Jože * 1924 Log t 1944 Pohorje")["name_raw"]
    'Arko Jože'
    >>> head_of("AVDAGIĆ IBRAHIM (Pašaga) Rođen je 1924.")["name_raw"]
    'AVDAGIĆ IBRAHIM (Pašaga)'
    >>> head_of("ВАСИЋ (Радосава) МИЛОРАД, рођен 1912")["name_raw"]
    'ВАСИЋ (Радосава) МИЛОРАД'
    >>> head_of("ALEBIĆ Josipa MILEN- KO, Trogir")["name_raw"]
    'ALEBIĆ Josipa MILENKO'

    The serial is read with the book's own :attr:`Layout.entry_number` pattern
    and not with a pattern of this stage's own, because the segmenter used that
    pattern to decide the entry began at all: a second, independently written
    one would be a second opinion about the same characters, and the two would
    differ on some page nobody looked at.

    >>> numbered = E.Layout(pages=(1, 2),
    ...                     entry_number=re.compile(r"^\\d{1,3}\\s*\\.\\s+"))
    >>> head_of("1. Akrap I. Ante, rođen 1922.", numbered)["serial"]
    1
    """
    rest = text.strip()
    serial: Optional[int] = None
    pattern = layout.entry_number if layout is not None else None
    if pattern is not None:
        match = pattern.match(rest)
        if match:
            digits = "".join(ch for ch in match.group(0) if ch.isdigit())
            serial = int(digits) if digits else None
            rest = rest[match.end():].lstrip()

    if grammar is not None and grammar.surname_comma:
        head = _head_before_the_biography(rest)
    else:
        ending = _NAME_ENDS.search(rest)
        opening = _OPENS_A_BRACKET.search(rest)
        closing = (_CLOSES_A_BRACKET.search(rest, opening.end())
                   if opening is not None else None)
        if (opening is not None and closing is not None
                and (ending is None or opening.start() < ending.start())):
            head = rest[:closing.end()]
            head += _name_goes_on(head, rest[closing.end():])
        elif ending is not None:
            head = rest[:ending.start()]
        else:
            head = rest

    limit = grammar.name_tokens if grammar is not None else 0
    kept: List[str] = []
    tokens = head.split()
    if _repair("parents"):
        tokens = _keep_parents_whole(tokens)
    for token in tokens:
        if _PARENTS_BRACKET.fullmatch(token):
            # The parents, kept whole: see :func:`_keep_parents_whole`.
            kept.append(token)
            continue
        core = token.strip(".,;()")
        if not core:
            break
        # A single letter closed by a full stop is the father's initial and is
        # kept whatever its case: "Acalija I. Ante", "ALBAHARI S. ARON".
        if not (len(core) == 1 and token.endswith(".")) and not _opens_a_name(core):
            break
        kept.append(token)
        if limit and len(kept) >= limit:
            break
    name_raw = _join_line_breaks(kept)
    flags = ["name_line_break_joined"] if name_raw != " ".join(kept) else []
    return {"serial": serial, "name_raw": name_raw, "flags": flags,
            "rest": rest[len(" ".join(kept)):].lstrip(" ,;")}
