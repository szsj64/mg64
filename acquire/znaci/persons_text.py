# -*- coding: utf-8 -*-
"""Stage 4 of the znaci.org reader: the text the fields are read from.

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
from acquire.znaci.persons_names import (  # noqa: F401
    _NAME_WORD,
)
from acquire.znaci.persons_fields import (  # noqa: F401
    _DIED_LATEST,
    _YEAR,
    _abbreviates_a_place,
    _read_fate,
)


# ------------------------------------------------- the text the fields are read from
#
# THE PRINTED ENTRY IS NEVER OVERWRITTEN.  ``row_raw`` is the entry exactly as
# the segmenter cut it, and every repair below produces a second string, the
# text the fields are READ from.  Each repair is structural -- a statement
# about how a word, a year or a dagger is set, which a re-scan cannot defeat --
# and not one of them is keyed on a particular misreading: nothing here knows
# that ``r o đ e n`` is ``rođen``, only that a run of single letters is one
# word.

#: How many single letters in a row make a row letterspaced.  Two is not
#: enough: ``i u`` (1,144 times) and ``а у`` are a conjunction and a
#: preposition standing together, which the language allows.  Three is not
#: something it allows, and 16,061 rows carry such a run -- every entry of
#: 186_2, 97% of 3kp, 99% of 133_15.
_SPACED_RUN = 3

#: The words of one letter, in the three languages, which is why a run of two
#: of them is left apart even in a letterspaced row: ``i u Brigadi``.
_ONE_LETTER_WORDS = frozenset("aiksouvzаиксоув")

#: One letter and a comma or semicolon: the last letter of a letterspaced word
#: with the field's punctuation welded to it, ``S r b i n,``.  Not the full
#: stop -- a letter and a stop is an initial, ``Akrap I. Ante``.
_LETTER_AND_COMMA = re.compile(r"^([^\W\d_])([,;])$")


def _letterspaced(text: str) -> bool:
    """Does ``text`` carry a run of :data:`_SPACED_RUN` single letters?

    >>> _letterspaced("MUDRINIĆ Jove LAZO, r o đ e n 1919, u Otišu")
    True
    >>> _letterspaced("borac, u NOB i u brigadi od 1942")
    False
    """
    run = 0
    for token in text.split():
        if len(token) == 1 and token.isalpha():
            run += 1
            if run >= _SPACED_RUN:
                return True
        else:
            run = 0
    return False


def _words_of(run: List[str]) -> List[List[str]]:
    """Where one letterspaced word ends and the next begins, inside a run.

    The text layer keeps no trace of the wider gap between two spaced words,
    so the boundary is read off the case, where the case says anything: a word
    in this orthography never turns from small letters to a capital
    (``uBosni`` is two words), and a capital standing between a capital and a
    small letter opens a title-case word after a word set in capitals
    (``ŽIVOJINŽile``).  Two words set alike in capitals cannot be told apart
    and are not: ``Ж И В О Ј И Н Ж И Л Е`` comes out one token, which is the
    cost of having no geometry, and it is flagged with the rest.

    >>> _words_of(list("uBosni"))
    [['u'], ['B', 'o', 's', 'n', 'i']]
    """
    words: List[List[str]] = []
    for at, letter in enumerate(run):
        if words:
            prev = words[-1][-1]
            nxt = run[at + 1] if at + 1 < len(run) else ""
            opens = ((prev.islower() and letter.isupper())
                     or (prev.isupper() and letter.isupper() and nxt.islower()
                         and len(words[-1]) > 1))
            if opens:
                words.append([letter])
                continue
            words[-1].append(letter)
        else:
            words.append([letter])
    return words


def despace_letterspacing(text: str) -> str:
    """Rejoin the letterspaced words of an entry: ``r o đ e n`` -> ``rođen``.

    The joining is :func:`linkkit.ocr.despace`, called and not rewritten.  What
    this adds is where to call it: only in a row that is letterspaced at all
    (:func:`_letterspaced`), only on a run of single letters, split where the
    case shows a boundary (:func:`_words_of`), and never on two one-letter
    words standing together.

    >>> despace_letterspacing("MUDRINIĆ Jove LAZO, r o đ e n 1919, u B o s a n s k o j")
    'MUDRINIĆ Jove LAZO, rođen 1919, u Bosanskoj'
    >>> despace_letterspacing("BANOVIĆ Đ o r đ a MIRA, u NOB i u B r i g a d i")
    'BANOVIĆ Đorđa MIRA, u NOB i u Brigadi'
    >>> despace_letterspacing("z e m l j o r a d n i k , S r b i n,")
    'zemljoradnik , Srbin,'

    A spaced word the compositor also broke over a line is one word: the
    hyphen stands between the rejoined run and an ordinary word, ``С о к о л о
    - во``, ``p u š k o - mitraljezac``.  A hyphen between two letterspaced
    runs is the book's own and stays -- *borac* and *puškomitraljezac* are two
    words:

    >>> despace_letterspacing("рођен 1921. С о к о л о - во, К љ у ч")
    'рођен 1921. Соколово, Кључ'
    >>> despace_letterspacing("b o r a c - p u š k o - mitraljezac")
    'borac - puškomitraljezac'
    """
    out: List[str] = []
    joined: List[bool] = []          # does out[i] come from a run?
    run: List[str] = []
    welded = ""

    def flush() -> None:
        nonlocal welded
        for word in _words_of(run):
            if (len(word) == 2
                    and all(ch.lower() in _ONE_LETTER_WORDS for ch in word)):
                out.extend(word)
                joined.extend([False, False])
            else:
                out.append(ocr.despace(" ".join(word)))
                joined.append(len(word) > 1)
        run.clear()
        if welded:
            out[-1] += welded
            welded = ""

    for token in text.split():
        if len(token) == 1 and token.isalpha():
            run.append(token)
            continue
        comma = _LETTER_AND_COMMA.match(token)
        if comma is not None and run:
            run.append(comma.group(1))
            welded = comma.group(2)
            flush()
            continue
        if run:
            flush()
        # The line break: ``-`` after a rejoined run ending in a small letter,
        # and an ordinary word starting with one.
        if (len(out) >= 2 and out[-1] == "-" and joined[-2]
                and out[-2][-1:].islower() and token[:1].islower()):
            out.pop()
            joined.pop()
            out[-1] += token
            joined[-1] = False
            continue
        out.append(token)
        joined.append(False)
    if run:
        flush()
    return " ".join(out)


#: A year whose leading ``1`` the scanner dropped, standing where the book
#: puts the year: ``902. Орја Лука 1944. Орја Лука``, ``889. 1941. Орја Лука``.
#: The birth window is 1850--1945, so the three figures run 850--945.
_TRUNCATED_YEAR = re.compile(r"^([89]\d\d)(?=[.,]\s)")

#: Where a book puts its year: first, straight after the name.  A book is
#: taken to do so where this share of its dated entries does -- roster 193,
#: which these truncations are in, does it for 97% of them.
_YEAR_FIRST_SHARE = 0.9


def restore_truncated_year(rest: str) -> Tuple[str, bool]:
    """Put back the ``1`` of a year the scanner shortened to three figures.

    Only in a book whose other entries print the year in the same place --
    the caller decides that from the whole roster, see :func:`year_first` --
    and only at that place, so a serial number or a date is never touched.
    The century is not a guess: every year these books print is a year of the
    second millennium, and 850 to 945 is the birth window without its first
    figure.

    >>> restore_truncated_year("902. Орја Лука 1944. Орја Лука")
    ('1902. Орја Лука 1944. Орја Лука', True)
    >>> restore_truncated_year("1902. Орја Лука")
    ('1902. Орја Лука', False)
    """
    found = _TRUNCATED_YEAR.match(rest)
    if found is None or not 850 <= int(found.group(1)) <= 945:
        return rest, False
    return "1" + rest, True


def year_first(rests: List[str]) -> bool:
    """Does this roster print the year straight after the name?

    >>> year_first(["1920. Коњухе", "1917. Трепча", "902. Орја Лука"])
    False
    >>> year_first(["1920. Коњухе"] * 9 + ["Грачаница"])
    True
    """
    if not rests:
        return False
    first = sum(1 for r in rests if _YEAR.match(r.lstrip(" ,.")))
    return first / len(rests) >= _YEAR_FIRST_SHARE


#: The dagger, as the scanner reads it, standing on its own between a word and
#: the year or the words for *after the liberation*.  A figure ``1`` is a
#: dagger only after a letter, since after a figure it is part of a date; the
#: other glyphs may follow a house number, ``Sodražica 42 f 1944``.
_DAGGER_ALONE = re.compile(
    r"(?:(?<=[^\W\d_])\s+1|(?<=\S)\s+[tfj†+|*])\s+"
    r"(?=[l1!I]9\d\d\b|1[89]\d\d\b|[gp]o\s+osvoboditvi\b)")
#: The same glyph welded to the year or to ``po``: ``fl970``, ``t1949``,
#: ``+1968``, ``tpo osvoboditvi``.
_DAGGER_WELDED = re.compile(
    r"(?<=\s)[tfj†+](?=[l1!I]9\d\d\b|[gp]o\s+osvoboditvi\b)")
#: A year behind a restored dagger whose ``1`` the scanner read as ``l``, ``!``
#: or ``I`` -- only there, where the position says it is a year.
_DAGGER_FIGURE = re.compile("(†\\s*)[l!I](9\\d\\d)\\b")
#: A dagger standing first after the name, for the entries that print no
#: birth at all, ``Mlakar Nande t 1942-1945``.
_DAGGER_FIRST = re.compile(r"^[tf†+]\s+(?=1[89]\d\d\b|[gp]o\s+osvoboditvi\b)")


def restore_daggers(rest: str) -> Tuple[str, bool]:
    """Read the dagger the scanner took for a letter, in a book that uses one.

    Only after the birth -- after the birth mark ``*`` or the first year -- so
    that the asterisk that opens a Slovene entry is never taken for the one
    that closes it, and only where a year or ``po osvoboditvi`` follows, which
    is where the book puts a death and the one place a lone ``t`` has no other
    reading.

    >>> restore_daggers("* 1921 Krasinec t 1943 Mačkovec")
    ('* 1921 Krasinec † 1943 Mačkovec', True)
    >>> restore_daggers("1908, Spodnja Slivnica fl970")
    ('1908, Spodnja Slivnica † 1970', True)
    >>> restore_daggers("* 1892 Zadvor f po osvoboditvi")
    ('* 1892 Zadvor † po osvoboditvi', True)
    >>> restore_daggers("* 1924 Ljubljana Livada * 1943 Goljak")
    ('* 1924 Ljubljana Livada † 1943 Goljak', True)
    >>> restore_daggers("* 1922 Znojile pri Krki")
    ('* 1922 Znojile pri Krki', False)
    """
    birth = re.search(r"^\s*\*|\b1[89]\d\d\b", rest)
    start = birth.end() if birth is not None else 0
    head, tail = rest[:start], rest[start:]
    if birth is None:
        tail = _DAGGER_FIRST.sub("† ", tail)
    tail = _DAGGER_ALONE.sub(" † ", tail)
    tail = _DAGGER_WELDED.sub("† ", tail)
    tail = _DAGGER_FIGURE.sub(r"\g<1>1\2", tail)
    repaired = head + tail
    return repaired, repaired != rest


#: The words that say a death came after the war: ``umro posle rata``,
#: ``poslije rata``, ``nakon rata``, the Slovene ``po vojni`` and ``po
#: osvoboditvi`` (after the liberation), and the scanner's ``go`` for ``po``.
_AFTER_THE_WAR = re.compile(
    r"\b(?:posle|poslije|nakon|после|послије|након)\s+(?:rata|рата)\b"
    r"|\b[gp]o\s+(?:vojni|osvoboditvi)\b", re.IGNORECASE)

#: Where the clause of a fate verb ends: a semicolon, a comma, or a full stop
#: followed by a capital -- except the stops :func:`_abbreviates_a_place`
#: recognizes, so that ``Umro u Sv. Jeleni 1971`` is one clause.  The comma is
#: an end on purpose: ``umro u logoru, a proglašen herojem 1953`` is two.
_CLAUSE_ENDS = r"[;,]|\.\s+(?=[A-ZČĆŽŠĐА-ЯЂЈЉЊЋЏ])"

#: Years after the war the books print for a death: to the year of the
#: latest book.  A figure beyond that is not a year of death at all.
_POSTWAR_LATEST = 1990

#: The lemma a survival is recorded under.  :func:`linkkit.fate.classify`
#: reads it as ``survived``; it is also the word roster 160_110 heads its
#: list of survivors with, ``PREŽIVJELI``.
SURVIVED = "preživio"

#: A section whose heading says its people survived.
_SURVIVORS_SECTION = re.compile(r"PRE[ŽZ]IV|ПРЕЖИВ", re.IGNORECASE)


def postwar(text: str) -> Tuple[Optional[int], str]:
    """A death the book dates after the war, and how it said so.

    Returns the year where one is printed, and one of ``dagger-year``,
    ``dagger-liberation``, ``verb-year``, ``verb-after-war``, or ``none``.

    >>> postwar("rođen 1924. u Jošanu. Umro u Apatinu 1985. godine.")
    (1985, 'verb-year')
    >>> postwar("Borac I. ćete 3. bataljona. Umro posle rata.")
    (None, 'verb-after-war')
    >>> postwar("1907, Vapča vas † 1974")
    (1974, 'dagger-year')
    >>> postwar("* 1892 Zadvor † po osvoboditvi")
    (None, 'dagger-liberation')

    A wartime date is not a survival, and neither is a later year in another
    clause:

    >>> postwar("Umro od tifusa u s. Jezercu 1943. godine.")
    (None, 'none')
    >>> postwar("umro u logoru, a proglašen herojem 1953")
    (None, 'none')
    """
    dagger = re.search("†\\s*(?:(1[89]\\d\\d)\\b|([gp]o\\s+osvoboditvi))", text)
    if dagger is not None:
        if dagger.group(2):
            return None, "dagger-liberation"
        year = int(dagger.group(1))
        if _DIED_LATEST < year <= _POSTWAR_LATEST:
            return year, "dagger-year"
        return None, "none"
    _, _, verb_at = _read_fate(text)
    if verb_at < 0:
        return None, "none"
    clause = text[verb_at:]
    for end in re.finditer(_CLAUSE_ENDS, clause):
        if end.group(0).startswith(".") and _abbreviates_a_place(
                clause, end.start(), end.end()):
            continue
        clause = clause[:end.start()]
        break
    if _AFTER_THE_WAR.search(clause):
        return None, "verb-after-war"
    year = _YEAR.search(clause)
    if year is not None and _DIED_LATEST < int(year.group(1)) <= _POSTWAR_LATEST:
        return int(year.group(1)), "verb-year"
    return None, "none"


#: The parents' clause of roster 446: ``sin Mehmeda i Hajre r. Kovačević``,
#: ``kći pok. Alije``.  The father is the first name, as printed -- genitive,
#: because the clause governs it; putting it into the nominative is done
#: downstream with every other genitive father.
_PARENTS_CLAUSE = re.compile(
    r"(?:^|[,;.]\s*)(?:sin|kći|kćer|kci|син|кћи|кћер)\s+"
    r"(?:(?:pok|пок)\.\s*)?(%s)" % _NAME_WORD)

#: ``ANTE BILIĆ pok. Petra``: roster 803's father, *the late* Petar, printed
#: straight after the name.
_LATE_FATHER = re.compile(r"^\s*(?:pok|пок)\.\s*(%s)" % _NAME_WORD)


def parents_clause(rest: str) -> Optional[str]:
    """The father named in a parents' clause, as printed.

    >>> parents_clause("rođ. 1896. u Banja Luci, sin Mehmeda i Hajre r. Kovačević")
    'Mehmeda'
    >>> parents_clause("rođ. 1923. u Sarajevu, kći pok. Alije, neudata")
    'Alije'
    >>> parents_clause("rođ. 1923. u Sarajevu, neudata")
    """
    found = _PARENTS_CLAUSE.search(rest)
    return found.group(1).strip(".,;") if found is not None else None


#: Nationalities these books print that :func:`linkkit.tables.read_nationality`
#: does not know.  Consulted only to keep them out of the PLACE columns -- 44
#: place values were ``Italijan``, ``Nemac`` or ``Rumun`` -- and not as a
#: widening of the nationality field itself, which is that function's.
_ETHNONYMS_BEYOND_TABLES = frozenset({
    "italijan", "italijanka", "talijanka", "nemac", "nemica", "rumun",
    "rumunka",
})


def _ethnonym(value: str) -> Optional[str]:
    """``value`` as a nationality, if that is what it is.

    >>> _ethnonym("Србин"), _ethnonym("Italijan"), _ethnonym("Rečica")
    ('Srbin', 'Italijan', None)
    """
    latin = namenorm.transliterate(value).strip()
    found, _ = tables.read_nationality(latin)
    if found:
        return found
    if latin.lower() in _ETHNONYMS_BEYOND_TABLES:
        return latin
    return None
