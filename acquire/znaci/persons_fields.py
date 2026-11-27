# -*- coding: utf-8 -*-
"""Stage 4 of the znaci.org reader: the field readers: years, places, municipality, nationality, rank, fate, unit.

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


# ------------------------------------------------------------- the birth year
#
# The birth year is taken next because of what it is for.  It is one of the
# three fields ``linkkit.keys.stated_fields`` counts as corroboration, and it is
# the strongest of the three: two people of the same name in the same district
# are common, two of the same name born in the same year are not.  A roster that
# states no year links on the folded name alone, which for common South-Slavic
# names is a homonym more often than a person.

#: The books' own way of saying "born", reused from :mod:`linkkit.scnorm` rather
#: than rewritten, so that a spelling added for Miletić's documents is added
#: here too.  ``_BORN`` already forgives the letterspacing these scans are full
#: of (``ro đen``); the abbreviation and the birth symbol are added for the
#: books that use them.
_BORN_YEAR = re.compile(scnorm._BORN + r"\.?\s*(?:je\s+)?(\d{4})")
_BORN_ABBR = re.compile(r"\bro[dđ]\.?\s*(\d{4})", re.IGNORECASE)
_BIRTH_STAR = re.compile(r"[*\u2022\u2219]\s*(\d{4})")

#: ``Dobindol 1910--1944``: the Slovene and Croatian memorial volumes print a
#: life as a span.  The first of the two is the birth by the arithmetic of the
#: thing, so no window is needed.
_LIFE_RANGE = re.compile(r"(\d{4})\s*[-\u2013\u2014]\s*(\d{4})")

_YEAR = re.compile(r"\b(1[89]\d{2})\b")

#: Words with which these books say what a year *is*, in both alphabets: the
#: year the person joined the movement, the year they died.  This is the guard
#: that makes the two unlabeled rules below safe, and it was written from the
#: cases that defeated them -- ``u NOB od 1942 ... poginuo 1943`` is a pair of
#: years in ascending order in an entry that states no birth year at all, and
#: without this guard both rules read 1942 as one.
#:
#: The lookbehind stops at a comma or a semicolon, which in these books ends a
#: field, but deliberately **not** at a full stop: a date carries its own stops
#: (``od 21. XII 1941``), and a guard that would not cross one never reached the
#: word that labeled the year it was meant to protect.
_LABELED = re.compile(
    r"(?:" + scnorm._DEATH_VERB + r"|\bod\b|\bод\b|\bNOB\b|\bНОБ\b"
    r"|\bbrigad|\bбригад|\bstupi|\bступи|\bпогин|\bумр|\bстрељ|\bубиј)"
    r"[^,;]{0,40}$")

#: The bounds. ``_EARLIEST`` and ``_LATEST_ANY`` are sanity: a four-digit number
#: outside them is not a year of birth in this corpus at all.  ``_LATEST_PLAIN``
#: is narrower and applies **only** where the book did not label the year --
#: there the reading is a guess about who these books contain, and a war year
#: standing unlabeled is far more often the year of a death than of a birth.
#: Where the book *does* label the year, the label is believed and the narrower
#: bound is not applied: the memorial volumes record children born in 1943.
_EARLIEST, _LATEST_PLAIN, _LATEST_ANY = 1850, 1936, 1945


def birth_year(text: str) -> Tuple[Optional[int], str]:
    """Read a year of birth out of the text that follows the name.

    Returns the year and how it was arrived at, the second being what decides
    whether the row is flagged: ``rodjen``, ``rod.``, ``star`` and ``range``
    are the book stating a birth year, while ``pair`` and ``first`` are this
    function inferring one from the shape of the entry.

    >>> birth_year("borac, rođen 1913, Bačuga, Petrinja, Srbin")
    (1913, 'rodjen')
    >>> birth_year("* 1912 Osredek f po osvoboditvi")
    (1912, 'star')
    >>> birth_year("Dobindol 1910—1944")
    (1910, 'range')

    Two rules read a year the book did not label.  The first is the **pair**:
    an entry stating exactly two years, ascending, with nothing said about
    either, is a life.  Roster 193 prints ``Петар 1929. Подгорица 1944.
    Приштина`` -- given name, birth, birth place, death, death place -- and
    this is the only rule that reads the children in it, who were born after
    the plain window closes.

    >>> birth_year("Петар 1929. Подгорица 1944. Приштина")
    (1929, 'pair')

    The second is the **first plain year**, which is what the sentence-shaped
    books print when they print a year at all.

    >>> birth_year("1921, Šušara, Vršac, Vojvodina, Mađar, radnik")
    (1921, 'first')

    Both are refused where the book says what its years are, and that refusal
    is the whole reason they are safe.  Without it the roll below, which states
    no birth year, would be read as a man born in 1941.

    >>> birth_year("Rudo, BiH, Musliman, u NOB i brigadi od 21. XII 1941, borac")
    (None, 'none')
    >>> birth_year("rođen u Široka Kula. Poginuo na Udbini 21. 08. 1942.")
    (None, 'none')

    Stating nothing is stating nothing, and is reported as such rather than as
    a zero:

    >>> birth_year("Škofljica")
    (None, 'none')
    """
    year, how, _ = _read_year(text)
    return year, how


def _read_year(text: str) -> Tuple[Optional[int], str, int]:
    """:func:`birth_year`, and *where in the text the year ended*.

    The offset is the whole reason this is a function of its own.  Every one of
    these books that states a birth place states it immediately after the birth
    year, so :func:`birth_place` does not look for a place at all -- it reads
    the position the year has already settled.  Two functions searching the
    same string for the same year would be two opinions about it, and they
    would differ on some page nobody looked at.
    """
    for pattern, how in ((_BORN_YEAR, "rodjen"), (_BORN_ABBR, "rod."),
                         (_BIRTH_STAR, "star")):
        match = pattern.search(text)
        if match and _EARLIEST <= int(match.group(1)) <= _LATEST_ANY:
            return int(match.group(1)), how, match.end()
    match = _LIFE_RANGE.search(text)
    if (match and _EARLIEST <= int(match.group(1)) <= _LATEST_ANY
            and not _after_a_dagger(text, match.start())):
        # end of the FIRST year of the span, not of the span: what follows the
        # birth year here is the death year, and the place stands after it.
        return int(match.group(1)), "range", match.end(1)

    found = [(int(m.group(1)), m.start(), m.end())
             for m in _YEAR.finditer(text)]
    if (len(found) == 2
            and _EARLIEST <= found[0][0] < found[1][0] <= _LATEST_ANY
            and not any(_labeled(text[:at]) or _after_a_dagger(text, at)
                        for _, at, _ in found)):
        return found[0][0], "pair", found[0][2]

    for year, at, end in found:
        if not _EARLIEST <= year <= _LATEST_PLAIN:
            break
        if _labeled(text[:at]) or _after_a_dagger(text, at):
            break
        return year, "first", end
    return None, "none", -1


#: ``NOB`` with the preposition glued on: the scan of roster 186_2 prints ``у
#: НОБ-у од 1942`` as ``УНОБ- и 1942`` throughout, and ``\bНОБ`` cannot see
#: the acronym inside ``УНОБ``.  The year is then unlabeled, and an entry
#: that states a birth and the year its man JOINED the movement was read as a
#: life, birth and death: 504 rows of 186_2 carried a death year that is the
#: year of joining, and a death place of whatever followed it (``Борац``).
#: The acronym is recognized where it ENDS rather than where it begins, which
#: is the only change; the independent extraction split the same gluing off before
#: parsing (``_split_glued_acronyms``).
_LABELED_GLUED = re.compile(r"(?:NOB|НОБ)(?![^\W\d_])[^,;]{0,40}$")


def _labeled(prefix: str) -> bool:
    """Is the year standing at the end of ``prefix`` labeled by the book?

    >>> _labeled("рођен 1919. Козица, Србин. УНОБ- и ")
    True
    >>> _labeled("рођен 1919. Козица, Србин, ")
    False
    """
    if _LABELED.search(prefix):
        return True
    return _repair("glued_nob") and bool(_LABELED_GLUED.search(prefix))


#: A dagger standing immediately in front of a position.  The dagger *labels*
#: the year behind it as a death, exactly as the verbs in :data:`_LABELED` do,
#: so a year there is never a birth -- and a span there is not a life but the
#: book saying it does not know when in those years the person died:
#: ``Jurček * Stepanja vas † 1942—1945``.  Read as a life, that entry had been
#: issued a birth in 1942.
_DAGGER_BEFORE = re.compile("†\\s*$")


def _after_a_dagger(text: str, at: int) -> bool:
    """Does a dagger stand immediately before ``text[at]``?

    >>> _after_a_dagger("* Stepanja vas † 1942—1945", 17)
    True
    >>> _after_a_dagger("* 1921 Krasinec † 1943 Mačkovec", 2)
    False
    """
    return _repair("dagger") and bool(_DAGGER_BEFORE.search(text[:at]))


#: How a year was read, and whether that reading was the book's or this
#: module's.  Kept as one place so the flag and the docstring cannot drift.
_YEAR_STATED = ("rodjen", "rod.", "star", "range")


# ------------------------------------------------------------- the birth place
#
# The place is not looked for.  Every one of these books that states a birth
# place states it immediately after the birth year, so the place is read off the
# position :func:`_read_year` has already settled, in one of three shapes:
#
#     rođen 1921, Potkula, Danilovgrad, dak       the comma list
#     rođen 1923. u Građanima, Cetinje, SRCG      the preposition, and a locative
#     * 1911 Podkraj                              bare, in the Slovene volumes
#
# Reading from the year's position rather than searching is what makes one rule
# do for all three: what varies between the books is how the field is punctuated
# and whether it is inflected, not where it stands.  It also bounds the failure
# exactly -- a book that states no year states no place here, which is why 813,
# 835 and 287 come out empty, and each of those three is a book that prints no
# birth year at all or (287) whose year pages this project refused to cut.

#: The preposition need not stand against the year.  Nine of these books write
#: ``rođen 1921. godine u Podstrani``, one ``rođen 1909., u Cerovcu``, and 544
#: writes ``iz Podhuma`` rather than ``u``.  Both alphabets, as everywhere here.
_PLACE_PREP = re.compile(
    r"^[\s.,]*(?:[gг][oо][dд](?:ine|ине)?\.?[\s.,]*)?(?:u|у|v|iz|из)\s+",
    re.IGNORECASE)

#: ``u s. Zvečka``, ``у селу Лужнице``.  Worth recognizing for its own sake --
#: the word is not part of the place name -- and worth recording, because after
#: it the place is *not* inflected: it is ``selo`` that takes the case, and the
#: settlement stands in the nominative behind it.
_VILLAGE_WORD = re.compile(r"^(?:s\.|с\.|selu?|селу?)\s+", re.IGNORECASE)

#: ``Buar kod Užica``, ``Lipnici kod Tuzle`` -- what follows is the municipality,
#: which is the next gate's business and not part of the place.
#:
#: The Slovene ``pri`` is deliberately absent, although it looks like the same
#: word and the independent extraction's parse treats it as one.  In a Slovene settlement
#: name ``pri`` is part of the name -- ``Sela pri Ratežu``, ``Grm pri
#: Podzemlju``, ``Podlipa pri Vrhniki`` -- and splitting there yields ``Sela``,
#: which a dozen Slovene villages are called, destroying exactly the
#: discriminating power a birth place is carried for.  The independent extraction is not
#: consistent about this: it splits ``Sela pri Ratežu`` in roster 782 and keeps
#: it whole in 787.  Keeping it costs 134 rows of agreement on 782 and 825 and
#: gains 436 elsewhere, but the reason for keeping it is the grammar, not the
#: arithmetic.
_NEAR = re.compile(r"\s+(?:kod|код)\s+", re.IGNORECASE)

#: The Slovene volumes set the birth and the death as a pair, ``* 1911 Podkraj
#: t 1943 Mašun``, the dagger having been recognized as a ``t``.
_DEATH_MARK = re.compile(r"\s[t†+]\s")

#: Two rosters print the place in brackets after the date: ``r. 7. 10. 1917
#: (Lepena—Bovec)``.
_BRACKETED_PLACE = re.compile(r"^\((.*?)\)")

#: A bracket at the *other* end is a different thing: ``у Брезовици (Плав)``,
#: ``u Zabrđu (Foča)``.  What is bracketed there is the municipality the
#: settlement is being distinguished by -- or, in ``Подгорици (Титоград)``, the
#: name the town went by when the book was printed.  Either way it is the next
#: gate's business: it is the same relation ``kod`` and the spaced dash express
#: in other books, and it is cut here for the same reason.  The independent
#: extraction's parse does the same on all but 17 of its 149,480 records, so this is its own
#: practice made consistent rather than a departure from it.
_TRAILING_BRACKET = re.compile(r"\s*\([^()]*\)\s*$")

#: Where the place ends.  A comma or semicolon ends a field in every one of
#: these books; a spaced dash separates the place from its municipality; a
#: number is the next date and so is never part of a place name.
_PLACE_ENDS = r"[,;]|\s[-–—]\s|\s\d"

#: A full stop ends the field only where the field is a *clause* -- that is, in
#: the prepositional and bare shapes.  Inside a comma list it is an
#: abbreviation, and cutting there turns ``Bos. Grahovo`` into ``Bos``.
_PLACE_ENDS_CLAUSE = _PLACE_ENDS + r"|\.\s"

#: A place name is not one character.  What this removes is the debris of a
#: death mark the recognizer did not read as one (``Banjaloka f 1942``), and it
#: is stated as a fact about place names rather than as a list of the characters
#: that have been seen standing there, so that a re-scan does not defeat it.
_TRAILING_FRAGMENT = re.compile(r"\s+\S\s*$")

#: A hyphen and a single capital closing a cell: the initial of an abbreviated
#: municipality, ``Gaine-D. Lapac`` cut at the stop to ``Gaine-D``.
_HYPHENED_INITIAL = re.compile(r"-[A-ZČĆŽŠĐА-ЯЂЈЉЊЋЏ]$")


#: The abbreviations these books put in FRONT of a place name, as the books
#: print them: ``Bos. Petrovac``, ``Sv. Križ``, ``Gor. Lokvica``, ``Vel.
#: Lašče``, ``Јас. Поље``, ``Муш. Ријека``.  A full stop after one of them is
#: part of the name and does not end the clause the place stands in.
#:
#: A closed list, and deliberately not a rule on length.  The census of every
#: capitalized word of one to three letters standing before a stop at the
#: place's position found the real towns among them -- ``Ub.`` 149 times,
#: ``Niš.`` 91, ``Rab.`` 35, ``Srb.`` 38, ``Han.`` 18, ``Krk.`` 8 -- and what
#: follows those is the next sentence (``U NOB-1941``, ``Poginuo``, ``Borac``);
#: a length rule would read ``Niš. Borac`` as a place.  ``Pog.`` (*poginuo*),
#: ``God.`` (*godine*) and ``Ref.`` stand there too and are not places either.
#: The list is the books' own abbreviations, recognized and never expanded --
#: ``Bos.`` stays ``Bos.`` -- so it asserts nothing the page does not say.
#: Written folded and in Latin, and compared that way.
_PLACE_ABBREVIATIONS = frozenset({
    "bos", "bac", "bij", "bj", "boh", "dol", "donj", "dr", "gor", "gr", "jas",
    "kos", "mal", "man", "mor", "mus", "nov", "piv", "pl", "rij", "san", "sl",
    "sm", "sp", "sr", "st", "sv", "uz", "vel", "vr", "zg",
})

#: The word before a stop, and the word after it.  One space is allowed
#: between a single capital and its stop, because the scan detaches it:
#: ``Д . Ратково``.
_WORD_BEFORE_STOP = re.compile(r"(?:^|[\s(])([^\W\d_]{1,4})(\s?)$")
_WORD_AFTER_STOP = re.compile(r"\s*([^\W\d_][^\s,;.]*)")


def _abbreviates_a_place(tail: str, stop: int, end: int) -> bool:
    """Is the full stop at ``tail[stop]`` an abbreviation inside a place name?

    Two things must both hold.  The word in front of the stop is a single
    capital (``D.``, ``G.``, ``Д.``, the adjective every one of these books
    abbreviates to its initial: *Donji*, *Gornji*, *Veliki*) or one of
    :data:`_PLACE_ABBREVIATIONS`; and the word behind it is set as a place
    name is set -- a capital and then lower case, two letters at least.  The
    second is what keeps the next sentence out: ``Tuzli. Poslije`` is refused
    by the first test, and ``D. U NOB`` by the second.

    >>> tail = "D. Lapcu. U NOB-1942."
    >>> _abbreviates_a_place(tail, 1, 3), _abbreviates_a_place(tail, 8, 10)
    (True, False)
    >>> _abbreviates_a_place("Niš. Borac 1. bataljona", 3, 5)
    False
    """
    before = _WORD_BEFORE_STOP.search(tail[:stop])
    if before is None:
        return False
    word, gap = before.group(1), before.group(2)
    if not word[:1].isupper():
        return False
    folded = _comparable_word(word)
    if len(word) > 1 and (gap or folded not in _PLACE_ABBREVIATIONS):
        return False
    after = _WORD_AFTER_STOP.match(tail, end)
    if after is None:
        return False
    nxt = [ch for ch in after.group(1) if ch.isalpha()]
    return (len(nxt) >= 2 and nxt[0].isupper()
            and any(ch.islower() for ch in nxt[1:]))


def _place_stop(pattern: str, tail: str) -> Optional[int]:
    """Where the place in ``tail`` ends, by ``pattern``.

    The first match of the pattern, except that a full stop which abbreviates
    part of the place name (:func:`_abbreviates_a_place`) is passed over.
    Taking the first match whatever it is would turn ``u D. Lapcu`` into
    ``D`` -- 1,463 places of which 350 are roster 160_110
    and 470 roster 193.

    >>> _place_stop(_PLACE_ENDS_CLAUSE, "D. Lapcu. U NOB-1942.")
    8
    """
    for match in re.finditer(pattern, tail):
        if (_repair("village_abbrev") and match.group(0).startswith(".")
                and _abbreviates_a_place(tail, match.start(), match.end())):
            continue
        return match.start()
    return None


def _place_before_the_span(text: str) -> Optional[str]:
    """The place a book prints IN FRONT of a life set as a span.

    The Slovene lists of the fallen set the place first: ``Rozman Jože,
    Dolenje Ponikve 1925—1944`` (767), ``Ahlin Karel, Gabrovka, 1900—1944``
    (782).  :func:`birth_place` reads what stands behind the birth year, and
    behind the first year of a span there is only the second, so these 1,266
    entries came out with a birth year and no place.  The place is what stands
    between the name and the span, and it is taken only where that is one cell
    -- or a place and its municipality, ``Hodomin — Celje`` -- set as a place
    name is set, with no figure in it:

    >>> _place_before_the_span("Dolenje Ponikve 1925—1944")
    'Dolenje Ponikve'
    >>> _place_before_the_span("Hodomin — Celje, 1927—1944")
    'Hodomin — Celje'

    Prose in front of a span is not a place, and neither is anything in front
    of a span the dagger has marked as the years of a death:

    >>> _place_before_the_span("upravnik zatvora u Užicu. Streljan 1944—1945")
    >>> _place_before_the_span("Stare Slemene † 1944-1945")
    """
    if not _repair("span_place"):
        return None
    span = _LIFE_RANGE.search(text)
    if span is None or _after_a_dagger(text, span.start()):
        return None
    before = text[:span.start()].strip(" ,;")
    if not before or any(ch.isdigit() for ch in before):
        return None
    head = re.split(r"[,;]|\s[-–—]\s", before)[0].strip()
    # Not :func:`_all_place_shaped`, whose test is that every word of a place
    # is capitalized: a Slovene settlement is not -- ``Rečica ob Savinji``,
    # ``Tomažja vas``, ``Volčja draga`` -- and that test refused 287 of these
    # places.  What it is there to keep out, prose in front of a span, opens in
    # lower case (``upravnik zatvora u Užicu``) or carries a date, and a place
    # is a short run of words.
    words = head.split()
    if (not words or not words[0][:1].isupper() or len(words) > 4
            or not tables.looks_like_place(namenorm.transliterate(head))):
        return None
    return before


#: Words no place name contains: the verbs and nouns of the sentence a birth
#: place was read out of when the reader ran past the place.  Folded by
#: transliteration and case only -- NOT by diacritics, because "Borač" is a
#: village and "borac" (a fighter) is not.  Short verbs a village shares
#: ("Bila", "Han Bila") are left out; "je" and "ga" count only after the first
#: word.
_SENTENCE_WORDS = frozenset({
    "strijeljali", "streljali", "strijeljan", "streljan", "streljana",
    "ubili", "ubijen", "ubijena", "poginuo", "poginula", "poginuli", "umro",
    "umrla", "borac", "član", "clan", "bataljona", "bataljon", "čete",
    "brigade", "brigada", "podaci", "nepoznati", "nepoznato", "živio",
    "živeo", "živela", "živjela", "rodom", "žandarmi", "prinudom",
    "policijske", "nemačke", "njemačke", "odveden", "odvedena", "uhapšen",
    "zarobljen", "zarobljena", "nestao", "nestala", "ухватили", "otjerali",
    # "Ostali podaci nepoznati" -- "the other details are unknown"
    "ostali",
})


def _refuse_a_sentence(cell: str) -> Tuple[Optional[str], str]:
    """(the place, what was done) for a birth-place cell just cut.

    A cell that runs into a sentence keeps the place it opens with where the
    sentence is set off by a colon or a full stop (698 prints
    "Прислоници: борац ...", 205_3 "Нова Варош. Погинуо ...") or by nothing at
    all before the sentence word ("Prijedor Poginuo"); otherwise it is cleared.

    >>> _refuse_a_sentence("Прислоници: борац Седме српске бригаде")
    ('Прислоници', 'salvaged')
    >>> _refuse_a_sentence("стрељали га Немци")
    (None, 'cleared')
    >>> _refuse_a_sentence("Borač")
    ('Borač', '')
    >>> _refuse_a_sentence("godine na Husinu")
    ('na Husinu', 'prefix')
    """
    tokens = cell.split()
    words = [namenorm.transliterate(t).lower().strip(".,;:()«»\"'")
             for t in tokens]
    hit = next((k for k, w in enumerate(words) if w in _SENTENCE_WORDS), None)
    if hit is not None:
        head = " ".join(tokens[:hit])
        head = re.split(r":|\.\s", head, 1)[0].strip(" .,;:")
        if (head and head[:1].isupper() and len(head.split()) <= 3
                and not any(c.isdigit() for c in head)):
            return head, "salvaged"
        return None, "cleared"
    if words and words[0] == "godine" and len(tokens) > 1:
        return " ".join(tokens[1:]), "prefix"
    return cell, ""


def birth_place(text: str, verdict: bool = False):
    """Read the birth place out of the text that follows the name.

    Returns three things: the place **as the book printed it**, the same place
    **made comparable**, and which of the three shapes it was read from.

    Two columns rather than one because :mod:`linkkit.schema` already carries
    both, and :mod:`linkkit.listparse` says what the pair is for -- the ``_nom``
    field carries the printed form where the source needed no converting, "so
    that linkage code can read one field for every source whether or not that
    source needed converting".  Miletić's places are column values answering a
    printed heading, so they arrive in the nominative and converting them would
    invent forms.  These books are the opposite case, and in two ways at once:
    nine of them state the place inside a prepositional clause, so the printed
    form is a locative, and half the corpus is set in Cyrillic while
    :func:`linkkit.keys.place_key` folds neither script nor case.

    So the comparable form is transliterated -- a bijection, which merges
    nothing, and the same thing :func:`linkkit.namenorm.prepare_name` already
    does to names -- and un-inflected where the book's own grammar says the
    value is oblique.  The printed form is never overwritten.

    The comma list, which is what most of the corpus prints, is already nominative:

    >>> birth_place("borac, rođen 1921, Potkula, Danilovgrad, dak")
    ('Potkula', 'Potkula', 'comma')

    The prepositional clause is not, and is the only shape that is converted:

    >>> birth_place("borac, rođen 1923. u Građanima, Cetinje")
    ('Građanima', 'Građani', 'prep')

    Cyrillic is read as readily as Latin, which it is not by default: the test
    for whether a cell could be a place looks for a capitalized word and its
    character class is Latin, so it is asked about the transliteration.

    >>> birth_place("земљорадник, рођен 1902. у Прислоници; борац")
    ('Прислоници', 'Prislonica', 'prep')

    After the word for *village* the place is **not** inflected -- it is
    ``selo`` that carries the case -- so it is left alone:

    >>> birth_place("borac, rođen 1922, u selu Božići, Prijedor")
    ('Božići', 'Božići', 'prep')

    The Slovene volumes print the place bare, between the birth and the death:

    >>> birth_place("* 1911 Podkraj t 1943 Mašun")
    ('Podkraj', 'Podkraj', 'bare')

    What follows *kod* is the municipality and is not part of the place:

    >>> birth_place("Rođen je 1914. godine u Buaru kod Užica.")
    ('Buaru', 'Buar', 'prep')

    So is a municipality set in brackets behind the settlement:

    >>> birth_place("рођен 1921. године у Брезовици (Плав), борац")
    ('Брезовици', 'Brezovica', 'prep')

    Where the year was not read the place is not read either, and that is the
    whole of this rule's failure -- bounded, and reported rather than guessed:

    >>> birth_place("Škofljica")
    (None, None, 'no-year')
    """
    printed, comparable, how, _, guarded = _read_place(text)
    if verdict:
        return printed, comparable, how, guarded
    return printed, comparable, how


def _read_place(text: str) -> Tuple[Optional[str], Optional[str], str, str, str]:
    """:func:`birth_place`, and also *what the book printed after the place*.

    The fourth value is the remainder of the clause the place was read out of,
    starting immediately after the printed place.  It exists for the same
    reason :func:`_read_year` returns an offset: the municipality stands in
    exactly the material this function cut away, and a second function that
    went looking for it would be a second opinion about where the place ended.
    Two opinions differ on some page nobody looked at, and the one that is
    wrong is the one that is not measured.

    >>> _read_place("rođen 1914. godine u Buaru kod Užica.")[3]
    ' kod Užica.'
    """
    _, how_year, at = _read_year(text)
    if at < 0:
        return None, None, "no-year", "", ""
    tail = text[at:]

    before = _place_before_the_span(text) if how_year == "range" else None
    opening = _PLACE_PREP.match(tail)
    if before is not None:
        how = "before"
        tail = before
    elif opening is not None:
        how = "prep"
        tail = tail[opening.end():]
    elif tail.lstrip().startswith(","):
        how = "comma"
        tail = tail.lstrip(" .,")
    else:
        how = "bare"
        tail = tail.lstrip(" .,")

    # ``u s. Orlovci``: the word for *village* comes off BEFORE the cell is
    # cut, not after.  Its own full stop is otherwise the first thing the
    # clause terminator finds, and the cell came back as ``s`` -- 3,095 rows
    # stated a village this way and 2,185 of them are roster 160_110.
    village = False
    if _repair("village_abbrev"):
        word = _VILLAGE_WORD.match(tail.lstrip())
        if word is not None:
            village = True
            tail = tail.lstrip()[word.end():]

    bracketed = _BRACKETED_PLACE.match(tail)
    if bracketed is not None:
        tail = bracketed.group(1)
    #: The clause, whole, before it is cut down to the place: what follows the
    #: place inside it is what the municipality is read from.
    clause = tail
    died = _DEATH_MARK.search(tail)
    if died is not None:
        tail = tail[:died.start()]

    ends = _PLACE_ENDS if how == "comma" else _PLACE_ENDS_CLAUSE
    stop = _place_stop(ends, tail)
    cell = (tail[:stop] if stop is not None else tail).strip(" .,-")

    village = _VILLAGE_WORD.match(cell) is not None or village
    cell = _VILLAGE_WORD.sub("", cell)
    cell = _NEAR.split(cell)[0].strip()
    cell = re.split(r"[–—]", cell)[0].strip()
    cell = _TRAILING_BRACKET.sub("", cell).strip()
    cell = _TRAILING_FRAGMENT.sub("", cell).strip()
    if _repair("village_abbrev"):
        # ``Krbavica-T. Korenica``: the municipality joined on with an unspaced
        # hyphen and then cut at its own abbreviating stop leaves ``-T``.  The
        # same fact about place names as the fragment above -- no place ends
        # in one letter -- stated for the hyphen.  Not a cut at the hyphen
        # itself: ``Ljubljana-Moste`` and ``Kaštel-Sućurac`` are single names.
        cell = _HYPHENED_INITIAL.sub("", cell).strip()

    guarded = ""
    if cell and _repair("place_sentence"):
        cell, guarded = _refuse_a_sentence(cell)
        if cell is None:
            return None, None, "not-a-place", "", guarded
    if not cell or not tables.looks_like_place(namenorm.transliterate(cell)):
        return None, None, "not-a-place", "", guarded

    # Where the place stands in the clause it was read from.  Located by
    # searching for the cell rather than by arithmetic on the cuts above,
    # because several of those cuts strip characters as well as truncate, and
    # an offset carried through them would drift.
    cut = clause.find(cell)
    rest = clause[cut + len(cell):] if cut >= 0 else ""

    comparable = namenorm.transliterate(cell)
    if how == "prep" and not village:
        # Where the remaining disagreement lives, and it is stated here rather
        # than worked around: the un-inflecting is worth 10,435 agreements over
        # reading the locative as printed, but its suffix rules are a
        # generalization and mis-fire on a minority -- ``Sinju`` comes back
        # ``Sinje`` for ``Sinj``, ``Ljubuškom`` comes back ``Ljubušk``, and a
        # foreign nominative that merely looks declined, ``Sardinia``, is
        # shortened.  The rules belong to :mod:`linkkit.scnorm`, which every
        # published figure in the project already depends on, so they are not
        # touched from here; the printed column is kept beside this one exactly
        # so that a later correction has something to be checked against.
        comparable = scnorm.place_to_nominative(comparable)
    return cell, comparable, how, rest, guarded


# ------------------------------------------------------------ the municipality
#
# Every construction read here stands in the material :func:`birth_place` cut
# away, and that is the whole design: the settlement having been located, the
# municipality is whatever the book put immediately behind it, in one of four
# constructions.  Three of them are explicit -- the book says the relation --
# and the fourth is not:
#
#     Buaru kod Užica                    the preposition, and a genitive
#     Brezovici (Plav)                   the bracket
#     Lepena—Bovec                       the dash
#     Potkula, Danilovgrad, dak          the next cell of the comma list
#
# The first three are safe because the book has named the relation.  The fourth
# is where the field mostly is and is also the one shape that can *fabricate*:
# the cell after the place is a municipality only in books that print one, and
# in the others it is whatever the book prints next -- a nationality (``Н.
# Бечеј, Србин``), an occupation, a patronymic (``sin Rame i Fate``), or a
# clause of prose (``у Крстацу; члан СКОЈ-а``).  Reading it unguarded put 8,476
# such values into the column, which is the forbidden direction: not a field
# left empty but a fact asserted about a person that the book never stated.
# Measured, on the strict key: the guard costs 8,476 stated values and only 88
# agreeing ones, and it lifts agreement from 93.74% to 97.34%.  What it removed
# was almost entirely wrong.

#: What follows this is the municipality and the book has said so.  Narrower
#: than :data:`_NEAR`, which has to find the word anywhere in a cell; here the
#: place has already been located and the word can only stand at the front.
_MUN_NEAR = re.compile(r"^(?:kod|код)\s+", re.IGNORECASE)

#: The dash, spaced or not.  Spaced it is the same separator :data:`_PLACE_ENDS`
#: already ends a place at; unspaced, ``Lepena—Bovec``, it is the two rosters
#: that bracket the place after the date.  The hyphen is accepted only spaced:
#: unspaced it joins a double-barreled name.
_MUN_DASH = re.compile(r"\s[-–—]\s|[–—]")

#: The bracket, taken at the head of the remainder -- which is where
#: :data:`_TRAILING_BRACKET` has just removed it from the place.
_MUN_BRACKET = re.compile(r"\s*\(([^()]*)\)")

#: 383 entries name the unit before naming it: ``kotar Vrbovec``, ``срез
#: колашински``.  The word is the relation, not the name, so it is removed --
#: otherwise the same municipality appears in the column under two spellings
#: depending on whether its book happened to be explicit.
_MUN_DISTRICT = re.compile(
    r"^(?:kotar[a]?|srez[a]?|срез[а]?|op(?:ć|c|š|s)tin[ai]|општин[аи]|"
    r"okrug[a]?|округ[а]?)\s+", re.IGNORECASE)

#: A word that is set in lower case is not part of a place name.  Every
#: settlement these books print is capitalized in every token but the linkers,
#: and everything the comma cell offers instead of a municipality -- ``sin Rame
#: i Fate``, ``борац Љубићког батаљона``, ``živeo u Trnavi`` -- opens with a
#: lower-case word or contains one.  The rule is a fact about how a place name
#: is set, so it survives a re-scan; a list of the wrong values seen would not.
_MUN_LINKERS = {"na", "pod", "nad", "pri", "kraj", "u", "de", "di"}


def _all_place_shaped(cell: str) -> bool:
    """Is every token of ``cell`` one that a place name may contain?

    >>> _all_place_shaped("Bosanski Novi"), _all_place_shaped("Sela na Uni")
    (True, True)
    >>> _all_place_shaped("borac Ljubićkog bataljona")
    False
    """
    tokens = [t for t in re.split(r"\s+", cell) if t]
    if not tokens or not tokens[0][:1].isupper():
        return False
    for token in tokens[1:]:
        bare = token.strip(".,()-")
        if not bare or bare[:1].isupper() or bare.isdigit():
            continue
        if namenorm.transliterate(bare).lower() in _MUN_LINKERS:
            continue
        return False
    return True


#: A full stop the scanner has set apart from the word before it.
_DETACHED_STOP = re.compile(r"\s\.(?=\s|$)")


def _cut_before_the_next_sentence(cell: str) -> str:
    """End a comma cell at a stop that cannot be an abbreviation.

    A comma cell does not end at a full stop, because inside a comma list a
    stop is usually an abbreviation (``Bos. Grahovo``).  Two stops are not.
    One the scanner has detached from its word, ``Шипово . Србин`` -- an
    abbreviation's stop is always attached -- which is what a rejoined
    letterspaced word leaves behind.  And one followed by a nationality,
    ``Jajce. Srbin``, which is the next field and not the rest of a name.
    Without this, the 2,100 municipalities letterspacing made readable in
    186_2 came out as ``Šipovo . Srbin``.

    >>> _cut_before_the_next_sentence("Шипово . Србин")
    'Шипово'
    >>> _cut_before_the_next_sentence("Jajce. Srbin")
    'Jajce'
    >>> _cut_before_the_next_sentence("Bos. Grahovo")
    'Bos. Grahovo'
    """
    detached = _DETACHED_STOP.search(cell)
    if detached is not None:
        cell = cell[:detached.start()]
    for stop in re.finditer(r"\.\s+(\S+)", cell):
        word = namenorm.transliterate(stop.group(1).strip(".,;"))
        if tables.read_nationality(word)[0]:
            return cell[:stop.start()].strip()
    return cell.strip()


def municipality(text: str) -> Tuple[Optional[str], Optional[str], str]:
    """Read the municipality out of what the book printed after the place.

    Returns the same three things :func:`birth_place` returns: the value as the
    book printed it, the value made comparable, and which construction it was
    read from.  Two columns for the same reason, and one of the four
    constructions needs the second -- what follows ``kod`` is a genitive.

    The book naming the relation:

    >>> municipality("Rođen je 1914. godine u Vraćenovićima kod Nikšića.")
    ('Nikšića', 'Nikšić', 'kod')
    >>> municipality("рођен 1921. године у Брезовици (Плав), борац")
    ('Плав', 'Plav', 'bracket')

    The next cell of a comma list, which is where the field mostly is:

    >>> municipality("borac, rođen 1921, Potkula, Danilovgrad, dak")
    ('Danilovgrad', 'Danilovgrad', 'cell')

    Where the book says which unit it means, the word for the unit is the
    relation and not part of the name:

    >>> municipality("rođen 1919, Vrbovec, kotar Vrbovec, radnik")
    ('Vrbovec', 'Vrbovec', 'cell')

    And the refusals, which are the point of the guard.  A cell that is a
    nationality, an occupation, or a clause of prose is not a municipality,
    however place-like a capitalized word in it may look:

    >>> municipality("рођен 1922, Н. Бечеј, Србин")[2]
    'a-nationality'
    >>> municipality("rođen 1920, Krstac; član SKOJ-a")[2]
    'not-a-place'
    >>> municipality("borac, rođen 1921, Potkula")[2]
    'not-stated'

    The un-inflecting has the same limit the birth place's has, and it is
    stated here rather than worked around: the rules belong to
    :mod:`linkkit.scnorm`, which every published figure in the project depends
    on, and they generalize -- a genitive in ``-a`` comes back right
    (``Nikšića``, ``Bihaća``, ``Danilovgrada``), one in ``-e`` or ``-ca`` does
    not (``Tuzle`` comes back ``Tuzlo``, ``Užica`` ``Užic``).  It reaches only
    the ``kod`` construction, which is a minority of the field, and the printed
    column is kept beside the converted one so that a later correction has
    something to be checked against.
    """
    printed_place, _, how_place, rest, _ = _read_place(text)
    if printed_place is None:
        return None, None, "no-place"

    cell, how, oblique = None, "", False
    lead = rest.lstrip(" ,;")
    bracket = _MUN_BRACKET.match(rest)
    near = _MUN_NEAR.match(lead)
    dash = _MUN_DASH.match(rest)
    if bracket is not None:
        cell, how = bracket.group(1), "bracket"
    elif near is not None:
        cell, how, oblique = lead[near.end():], "kod", True
    elif dash is not None:
        cell, how = rest[dash.end():], "dash"
    elif rest.lstrip().startswith((",", ";")):
        cell, how = lead, "cell"
    if cell is None:
        return None, None, "not-stated"

    # A bracket and a comma cell are cells, and end where a cell ends.  What
    # follows ``kod`` or a dash is a clause, and a full stop ends it -- the same
    # distinction :data:`_PLACE_ENDS_CLAUSE` draws for the place itself.
    ends = _PLACE_ENDS if how in ("cell", "bracket") else _PLACE_ENDS_CLAUSE
    # The same terminator the place is cut with, and for the same reason: the
    # stop in ``Gaine - D. Lapac.`` abbreviates *Donji* and ends nothing.
    stop = _place_stop(ends, cell)
    cell = (cell[:stop] if stop is not None else cell).strip(" .,-")
    if _repair("letterspacing"):
        cell = _cut_before_the_next_sentence(cell)
    cell = _TRAILING_BRACKET.sub("", cell).strip()
    cell = _MUN_DISTRICT.sub("", cell).strip()
    if not cell:
        return None, None, "not-a-place"

    latin = namenorm.transliterate(cell)
    if not tables.looks_like_place(latin):
        return None, None, "not-a-place"
    # The guard, and it applies to every construction rather than only to the
    # comma cell that needs it: a bracket or a dash that holds a nationality is
    # no more a municipality than a comma that does, and a rule with an
    # exception in it is a rule that will be applied to the wrong book later.
    if not _all_place_shaped(cell):
        return None, None, "not-a-place"
    # The nationality is a separate test because it is the one thing the cell
    # can hold that is set exactly like a place name: ``Србин``, ``Mađar``,
    # ``Jevrejin`` are single capitalized words and pass the test above.  It
    # earns its place -- 1,007 values -- and it is the only such word class
    # that does: an occupation was tested for here too and refused nothing at
    # all, because every occupation these books print is lower-case and the
    # rule above had already taken it.  The dead check was removed rather than
    # kept for symmetry.
    if tables.read_nationality(latin)[0]:
        return None, None, "a-nationality"

    comparable = latin
    if oblique:
        comparable = scnorm.genitive_to_nominative(comparable)
    return cell, comparable, how


# ------------------------------------------------------------- the nationality
#
# The first field that is NOT read off the position of the field before it, and
# the reason is a property of the field rather than a change of method: a
# nationality is drawn from a CLOSED VOCABULARY.  :func:`linkkit.tables.
# read_nationality` recognizes about forty forms and nothing else, so a rule
# that looks in the wrong place does not invent a value the way the comma cell
# of gate 20 could -- it simply finds nothing.  That is what makes it safe to
# scan the whole of the entry instead of one position, and scanning is
# necessary, because these books put the word wherever their sentence happens
# to reach it: ``zemljoradnik, Srbin, u NOB od 1942`` in one, ``Đak. Hrvat.
# Poginuo je`` in another.
#
# ONE COLUMN HERE, NOT TWO, and that is a considered difference from the two
# gates above rather than an omission.  Those keep the printed form because the
# conversion they apply is an un-inflecting, which is a statement about the
# word that the book did not make.  Here the only conversion is the
# transliteration, which is a bijection and asserts nothing -- the same ground
# on which ``birth_place_nominalized`` deliberately does *not* fire for a change
# of alphabet.  ``Србин`` and ``Srbin`` are one word in two alphabets, and
# :mod:`linkkit.schema` carries a single ``nationality`` for exactly that
# reason.

#: What separates one thing the book says from the next.  The full stop is
#: included here and is not in :data:`_PLACE_ENDS`, because the risk that
#: governs that constant does not exist here: cutting ``Bos. Grahovo`` in two
#: fabricates a place, whereas cutting a sentence in two can at worst hand this
#: rule a fragment that is not in the vocabulary.  It is worth 2,163 values --
#: roster 803 states the field as a sentence of its own, ``Đak. Hrvat.``
_NATION_CELL = re.compile(r"[,;().]")


def nationality(text: str) -> Tuple[Optional[str], str]:
    """Read the nationality out of the entry, and say where it was found.

    Where the book gives the field a cell of its own:

    >>> nationality("borac, rođen 1921, Potkula, Danilovgrad, Srbin, dak")
    ('Srbin', 'cell')

    Where it states it as a sentence, which one roster does throughout:

    >>> nationality("rođen je 1933. godine u Grabovcu. Đak. Hrvat. Poginuo je")
    ('Hrvat', 'cell')

    Cyrillic, transliterated before the table is asked -- its vocabulary is
    written in Latin, as :func:`linkkit.tables.read_nationality` is everywhere
    else in the project:

    >>> nationality("рођена 1898. у Рогамима, Црногорка, домаћица")
    ('Crnogorka', 'cell')

    And where the compositor or the recognizer lost the comma in front of it,
    which is common enough to be worth 149 values -- ``zemljoradnik Srbin``,
    ``Lajkovac Srbin``:

    >>> nationality("rođen 1925, u Ćelijama, Lajkovac Srbin, zemljoradnik")
    ('Srbin', 'trailing')

    The trailing token is taken **only if it is capitalized**, and that guard
    is the whole of the difference between this rule and simply testing every
    word in the entry.  Testing every word scores the same against the
    independent parse and yields slightly less, but two of the things it picks
    up are fabrications of exactly the kind this project refuses: ``rom`` out
    of OCR debris, and ``jugosloven`` out of a letterspaced ``podoficir bivše
    jugoslovenske vojske``, which is a description of an army and not of a man.
    Both are lower case, and a nationality this literature states about a
    person is not:

    >>> nationality("podoficir bivše jugosloven T ske vojske")
    (None, 'not-stated')

    Nothing is guessed, and there is no fallback to the nationality of the
    person above or of the village:

    >>> nationality("borac, rođen 1921, Potkula")
    (None, 'not-stated')
    """
    for cell in _NATION_CELL.split(text):
        cell = cell.strip()
        found, _ = tables.read_nationality(namenorm.transliterate(cell))
        if found:
            return found, "cell"
        # The cell's *last* word, where the cell holds more than one and that
        # word is set as a name is set.  Not the middle of the cell: a word
        # standing between two others is part of a phrase, and this literature
        # states the nationality as a term on its own.
        tokens = cell.split()
        if len(tokens) > 1 and tokens[-1][:1].isupper():
            found, _ = tables.read_nationality(
                namenorm.transliterate(tokens[-1]))
            if found:
                return found, "trailing"
    return None, "not-stated"


# --------------------------------------------------------------------- the rank
#
# The second field scanned rather than chained, on the same license as the
# nationality and for the same reason: what a man was called in a partisan
# formation comes from a CLOSED VOCABULARY.  The independent parse of these
# same scans records 223 distinct forms, and they are not 223 unrelated words:
# they are twenty-odd head words -- ``borac``, ``desetar``, ``vodnik``,
# ``komandir``, ``komesar``, ``delegat``, ``bolničar``, ``kurir`` -- each
# optionally preceded by one of a handful of qualifiers the books put in front
# of a rank (``politički``, ``četna``, ``stariji``) and, where the head is a
# command, followed by what it commands.  ``borac`` alone is 71.9% of them and
# the top twenty heads are 94.6%.  A rule looking in the wrong part of an entry
# therefore finds nothing rather than inventing a value.
#
# THE VOCABULARY LIVES HERE AND NOT IN :mod:`linkkit.tables`, deliberately.
# :mod:`linkkit.schema` carries no ``rank`` and no ``unit``: Miletić's camp
# registers record a trade, a nationality and a fate, and have no use for a
# military rank at all.  A table in ``linkkit`` would put a purely
# roster-shaped vocabulary inside the code digest, where every published figure
# would then depend on it, in exchange for nothing that the other corpus can
# read.  It stays in this module, which is outside the digest.
#
# WHERE THE RANK STOPS is the whole of the difficulty, and the answer is not
# the same for every head.  ``komandir voda`` and ``politički komesar čete``
# are ranks entire -- a command is not stated without saying what is
# commanded -- while ``borac 2. čete 3. bataljona`` is a fighter *and* a unit,
# and the unit is the next field rather than this one.  So a command head takes
# a bare genitive complement and a plain head does not, and the complement
# stops at the first numeral, because a numeral is where the naming of a unit
# begins.  Dropping the complement costs 2,413 agreements, which is by a long
# way the largest single effect measured in this stage.
#
# ``borac`` IS THE GENERIC AND IS TAKEN LAST.  Every man in these rolls was a
# fighter, so a book that also calls him a stretcher-bearer or a courier has
# said something more particular and that is what the field should hold.  The
# heads are therefore tried in three passes -- command, then the particular
# plain roles, then ``borac`` -- rather than in the order they happen to be
# printed, which is worth 94 agreements and, more to the point, stops
# ``Borac 2. čete. Bolničar.`` from being recorded as a fighter.
#
# ONE COLUMN, as for the nationality and for the same reason: the value is kept
# as the page prints it, and the only thing done to it before it is compared is
# a transliteration.  Where the page prints a qualifier this keeps it --
# ``vodni delegat`` stays ``vodni delegat`` -- even though the independent
# parse is itself of two minds about that, recording ``delegat`` 162 times and
# ``vodni delegat`` 29.  Keeping it is worth 603 agreements and 2,304 values,
# and it is the same rule the rest of this stage follows: the page is not
# overwritten.

#: The head words, in three tiers.  Matched as PREFIXES, in Latin and folded,
#: so that one entry covers the case endings and the feminine (``bolničar``
#: takes ``bolničarka``) as well as the abbreviations these compositors used.
_RANK_GENERIC = ("borac", "borc")
_RANK_PLAIN = ("desetar", "bolnicar", "kurir", "kuvar", "puskomitraljezac",
               "mitraljezac", "zastavnik", "potporucnik", "porucnik",
               "podoficir", "narednik", "kapetan", "major")
_RANK_COMMAND = ("komandir", "k-dir", "k-ndir", "komandant", "k-nt", "komand",
                 "komesar", "delegat", "zamjenik", "zamenik", "zamj", "zam",
                 "referent", "ekonom", "intendant", "pomocnik", "nacelnik",
                 "sekretar", "rukovodilac", "upravnik", "vodnik")

#: What may stand in FRONT of a head and still be part of the rank.  A whole
#: word, not a prefix: these are adjectives and the ending is the agreement,
#: not a stem to be matched loosely.
_RANK_MODIFIER = ("politicki", "cetni", "cetna", "stariji", "mladi", "vodni",
                  "sanitetski", "partijski", "operativni", "obavjestajni",
                  "ratni", "vjerski", "medicinski", "polit",
                  "partijsko-politicki", "glavna")

#: What a command may be a command OF.  A bare noun only -- the moment a
#: numeral appears the book has begun to name a particular unit, which is a
#: field of its own and not this one.
_RANK_UNIT = ("voda", "vod", "cete", "ceta", "bataljona", "bataljon",
              "brigade", "odreda", "odeljenja", "odjeljenja", "saniteta",
              "divizije", "korpusa", "baterije")

#: A command may also be a command of another command: ``zamjenik komandira
#: čete`` is one rank, and the deputy is not the commander.
_RANK_GENITIVE = ("komandira", "komesara", "komandanta", "kom.")


def _rank_stems(words: Tuple[str, ...]) -> "re.Pattern[str]":
    """A prefix pattern over ``words``, longest first so ``komandant`` is not
    eaten by ``komand``.

    >>> bool(_rank_stems(_RANK_COMMAND).match("komandanta"))
    True

    A prefix, and no more than that: it covers an ending but not a change
    inside the word, which is why ``borac`` and ``borc`` are both listed.

    >>> bool(_rank_stems(("borac",)).match("borca"))
    False
    """
    return re.compile(r"^(?:%s)" % "|".join(sorted(words, key=len,
                                                   reverse=True)))


_RANK_GENERIC_RE = _rank_stems(_RANK_GENERIC)
_RANK_PLAIN_RE = _rank_stems(_RANK_PLAIN)
_RANK_COMMAND_RE = _rank_stems(_RANK_COMMAND)
_RANK_MODIFIER_RE = re.compile(r"^(?:%s)$" % "|".join(_RANK_MODIFIER))
_RANK_UNIT_RE = re.compile(
    r"^(?:%s)$" % "|".join(sorted(_RANK_UNIT, key=len, reverse=True)))
_RANK_GENITIVE_RE = re.compile(
    r"^(?:%s)$" % "|".join(sorted(_RANK_GENITIVE, key=len, reverse=True)))


def _comparable_word(token: str) -> str:
    """A token as the vocabularies above are written: Latin, folded, lower
    case, and without the stops and dashes a compositor hung on it.

    >>> _comparable_word("Борац"), _comparable_word("k-dir.")
    ('borac', 'k-dir')
    """
    return namenorm.fold_diacritics(
        namenorm.transliterate(token)).lower().strip(".,-")


def _rank_phrase(tokens: List[str], at: int, command: bool) -> Optional[str]:
    """The rank standing at ``tokens[at]``, with whatever belongs to it.

    Returns ``None`` where the head has words in front of it that are not
    qualifiers, because then it is not the head of this cell at all -- it is a
    word inside somebody's sentence.

    >>> _rank_phrase("politički komesar čete".split(), 1, True)
    'politički komesar čete'
    >>> _rank_phrase("borac 2. čete".split(), 0, False)
    'borac'
    >>> _rank_phrase("poginuo je kao komandir".split(), 3, True) is None
    True
    """
    start = at
    while start and _RANK_MODIFIER_RE.match(_comparable_word(tokens[start - 1])):
        start -= 1
    if start != 0:
        return None
    end = at + 1
    if command:
        while end < len(tokens) and _RANK_GENITIVE_RE.match(
                _comparable_word(tokens[end])):
            end += 1
        if end < len(tokens) and _RANK_UNIT_RE.match(
                _comparable_word(tokens[end])):
            end += 1
    return " ".join(tokens[start:end]).strip(".,-") or None


def rank(text: str) -> Tuple[Optional[str], str]:
    """Read the rank out of the entry, and say which tier answered.

    A command, with what it commands:

    >>> rank("rođen 1921, Srbin, komandir voda, poginuo 1943")
    ('komandir voda', 'command')

    A deputy is not the commander, and the whole phrase is one rank:

    >>> rank("Zamjenik komandira čete. Poginuo 1944.")
    ('Zamjenik komandira čete', 'command')

    The qualifier the page prints is kept:

    >>> rank("borac, politički komesar čete, rođen 1919")
    ('politički komesar čete', 'command')

    A plain head takes nothing, because what follows it is the unit and the
    unit is a field of its own:

    >>> rank("U NOB-1944. Borac 2. čete 3. bataljona. Poginuo u Sremu")
    ('Borac', 'generic')

    And ``borac`` is tried last, so a more particular role wins wherever the
    book states one:

    >>> rank("U NOB-1943. Borac. Bolničarka. Poginula 1944.")
    ('Bolničarka', 'plain')

    A head buried in a sentence is not the head of anything and is refused:

    >>> rank("poginuo je kao komandir")
    (None, 'not-stated')

    Nothing is guessed for a book that states no rank:

    >>> rank("rođen 1921. u Potkuli, zemljoradnik")
    (None, 'not-stated')
    """
    cells = [[t for t in cell.split() if t]
             for cell in _NATION_CELL.split(text)]
    for pattern, how, command in ((_RANK_COMMAND_RE, "command", True),
                                  (_RANK_PLAIN_RE, "plain", False),
                                  (_RANK_GENERIC_RE, "generic", False)):
        for tokens in cells:
            for at, token in enumerate(tokens):
                if not pattern.match(_comparable_word(token)):
                    continue
                found = _rank_phrase(tokens, at, command)
                if found:
                    return found, how
    return None, "not-stated"


# ------------------------------------------------------------------- the fate
#
# The seventh field, and the third read by scanning rather than from a
# position.  The license is gate 21's and unchanged: what the page states here
# is a VERB out of a closed list -- ``poginuo``, ``umro``, ``ubijen``,
# ``streljan``, ``zaklan``, ``nestao`` -- so a rule looking in the wrong part of
# an entry finds nothing rather than inventing a death.  That is the only
# ground on which any field may be searched for, and it is worth restating here
# because the two fields this gate did NOT read failed exactly for want of it.
#
# WHAT WAS TRIED FIRST AND REFUSED, both measured before being abandoned:
#
# The OCCUPATION.  It has no closed vocabulary -- ``tables.looks_like_occupation``
# is a documented catch-all that passes every lower-case cell -- and scanning
# with it takes 70.2% of entries at 62.03% agreement, which is the fabricating
# direction and disqualifying under the asymmetry rule.  Reading it from a
# position fails too, and for a reason that had to be measured rather than
# guessed: asked where the trade actually stands, this corpus answers cells one
# through seven with no mode at all -- 9,329 in the fourth cell, 6,933 in the
# sixth, 4,708 in the fifth, 3,206 in the first.  It has no vocabulary AND no
# position, which is the exact converse of the license above.  A vocabulary
# fitted to the independent parse's own values would score well and mean
# nothing, being trained on the thing it is measured against; and the one
# vocabulary that would have been independent is not there -- Miletić's camp
# registers, 13,354 records, state an occupation for nobody.  So no occupation
# is read, and the cost is stated rather than hidden: the independent parse
# records one for 37.7% of its entries.
#
# The UNIT.  Refused on evidence of a different kind.  Its gold is dominated by
# bare Roman numerals -- I 1,829 times, II 1,746, III 1,322 -- and by
# ``Pristapske jedinice`` and ``Garibaldi``, which are not in the entries at
# all: they are the roster's own SECTION HEADINGS, carried down onto the men
# printed beneath them.  Only 30.0% of that gold is a cell of ours.  The unit is
# therefore a fact about the page's structure rather than about the entry, and
# reading it belongs to the segmenter, which knows where the headings are, and
# not here.  It is left for a gate that can be given to stage 3.
#
# WHAT IS READ, and the three things that were decided by measuring:
#
# The verb forms are ENUMERATED rather than truncated.  A bare ``ubi`` stem
# gains 341 agreements over ``ubij``, and by the rule gate 22 settled -- judge a
# rule on absolute agreements, not on the rate -- that would win.  It does not
# win, because of WHERE it gains: ``ubi`` matches ``ubica``, a murderer, and
# ``Ubićko``, a place, and issuing a man a death out of a place name is an
# assertion about a person, which the asymmetry rule refuses whatever the count.
# The resolution is neither stem: the legitimate forms are written out --
# ``ubio``, ``ubila``, ``ubili``, ``ubistvo`` -- which keeps 354 agreements and
# 1,180 values and matches no noun.
#
# INFLECTION IS NORMALIZED; QUALIFICATION IS PRESERVED.  This looks like the
# opposite of gate 22, where ``vodni delegat`` is written out in full rather
# than reduced to ``delegat``, and it is worth being clear that it is not.
# There the qualifier names a DIFFERENT rank, so dropping it discards what the
# page said.  Here ``poginula`` and ``poginuo`` are one fate in two genders --
# grammatical agreement with the person, which the ``sex`` field already
# carries -- so mapping the participles onto one lemma discards nothing.  The
# measurement agrees emphatically: keeping the feminine forms separate costs
# 964 agreements and drops the field from 99.67% to 95.67%.
#
# ONE column, and for a reason neither gate 21's nor gate 19's.  The linkage
# does want a died/survived/unknown classification, but it already owns the
# function that makes it -- :func:`linkkit.fate.classify`, inside the digest and
# tested there -- and that function reads every lemma written here, including
# ``nestao``, which it correctly calls unknown rather than a death.  Writing a
# second column would freeze one function's output into a file where it could
# drift from the function.  The loader converts; this stage records.

#: The verbs, as stems mapped onto the lemma the entry is recorded under.  The
#: mapping is over inflection and spelling only -- ``strijeljan`` is the Ijekavian
#: of ``streljan``, ``izdahnuo`` and ``preminuo`` are ``umro`` -- and never over
#: manner: a shooting is not recorded as a hanging.
_FATE_VERBS = {
    "poginu": "poginuo", "pogibij": "poginuo", "umr": "umro",
    "ubij": "ubijen", "ubio": "ubijen", "ubila": "ubijen", "ubili": "ubijen",
    "ubistv": "ubijen", "streljan": "streljan", "strijeljan": "streljan",
    "streljali": "streljan", "obesen": "obesen", "objesen": "obesen",
    "zaklan": "zaklan", "spaljen": "spaljen", "izgore": "spaljen",
    "podleg": "podlegao", "nesta": "nestao", "stradao": "stradao",
    "stradala": "stradao", "smrznu": "smrznuo se", "utopi": "utopio se",
    "izdahnu": "umro", "preminu": "umro", "likvidiran": "ubijen",
    "umoren": "ubijen", "otrovan": "ubijen",
}

#: ``podlegao ranama`` -- succumbed to wounds.  A complement, and the same shape
#: as the rank's: one word, and only after the one head that governs it.  Worth
#: 23 agreements, which is small but strictly non-negative.
_FATE_COMPLEMENT = ("podlegao", "ranama")

_FATE_RE = re.compile(
    r"^(?:%s)" % "|".join(sorted(_FATE_VERBS, key=len, reverse=True)))

#: What separates one word from the next here.  Wider than the nationality's
#: cell splitter because a verb is a word, not a cell: the fate is stated in
#: running prose (``poginuo je kod Bihaća``) as often as in a field of its own.
_FATE_SPLIT = re.compile(r"[\s,;.()]+")

# THE VERB THE TYPE BROKE IN HALF.  These are scans, and a compositor who
# letterspaced a word -- or a recognizer that read a wide space inside one --
# leaves the verb in two tokens: ``стрељ али``, ``pogi nuo``, ``ubi jen``,
# ``pod legao``.  :mod:`linkkit.scnorm` already tolerates exactly this in the
# birth verb, where ``_BORN`` accepts ``ro đen``, and the same tolerance is
# taken here for the same reason.
#
# IT IS STRUCTURAL, NOT A LIST OF TYPOS, and that distinction is the whole
# license for it.  Nothing here knows that ``стрељ`` is a damaged word.  The
# rule is that a word break may fall inside a verb, and the verb still has to
# be one of the enumerated forms afterward -- so the guard gate 23 put on
# ``ubi-`` survives intact: ``ubi`` + ``jen`` completes ``ubij`` and is read,
# while ``ubi`` + ``ca`` completes nothing and is not.  A repair keyed on a
# particular misreading would go on firing after a re-scan; this one simply
# stops finding anything to join.
#
# MEASURED, and it is the rare rule that costs nothing.  It reaches 1,185
# entries the unbroken rule does not, and on that extra reach -- which is the
# only honest way to score a fallback, gate 24 -- it agrees with the
# independent parse **69 of 69** on the fate and **97 of 97** on the year of
# death that follows it, against 91.16% for the unjoined arm.  Zero mismatches.
# Every fragment pair it accepts was read off and inspected: ``str``+``eljan``,
# ``strelj``+``ali``, ``pogi``+``nuo``, ``pogin``+``uo``, ``obes``+``en``,
# ``utop``+``i``, ``ubi``+``jen``, ``pod``+``legao``, ``str``+``adao``. Not one
# is a real word followed by a coincidence.  1,129 of the 1,185 are in roster
# 698 alone, which is the book whose type broke.
#
# WHAT IT DISPLACES, which is the part that had to be looked at rather than
# assumed.  The join is tried only where the token itself does not match, so it
# cannot overrule a verb; but it can fire on an EARLIER token than the one the
# unbroken rule would have reached, and then the fate and the year read off it
# change rather than appear.  Across the corpus that happens to 6 fates and 4
# years, out of 1,178 fates and 796 years added.  All ten were read in full,
# and all ten are in roster 698, where the segmenter has run several
# biographies together into one row.  In every one the join recovers the verb
# belonging to the entry's OWN name and the old reading had fallen through to
# the next person's:
#
#     ПЕТКОВИЋ ... БОЖИДАР ... стрељ али га Немци у Краљеву октобра 1941.
#     ПЛ/Гј^ОБИ НЂор^а ... страдао у логору ... ПЕТКОБИЋ Гојка МИЛЕНИЈА ...
#     погинула ... 10. јануара 1945.
#
# read ``stradao`` 1945 before and reads ``streljan`` 1941 now.  The ten are
# corrections, not damage, and they are corrections of a segmentation fault
# this rule does not otherwise touch.

#: The shortest first fragment a break may leave behind.  A one- or two-letter
#: fragment is far likelier to be a word -- ``u``, ``je``, ``na`` -- than half
#: a verb, and joining one would manufacture ``u`` + ``bio`` into ``ubio`` and
#: issue a man a death out of a preposition.  Three is where the corpus puts
#: the boundary: at three the shortest real breaks (``str``+``eljan``,
#: ``ubi``+``jen``, ``pod``+``legao``) are reached and nothing spurious is,
#: while four would refuse 83 of them for no measured gain.
_JOIN_MIN_HEAD = 3


def fate(text: str) -> Tuple[Optional[str], str]:
    """Read what the book says happened to the person.

    The commonest statement in these books, and the plainest:

    >>> fate("rođen 1921. u Potkuli, borac, poginuo 1943")
    ('poginuo', 'stated')

    Ijekavian and Ekavian are one fate:

    >>> fate("Strijeljan u Kragujevcu 1941.")
    ('streljan', 'stated')

    So are the two genders, because a participle agrees with the person and
    the agreement is not a different fate:

    >>> fate("Poginula je kod Prijedora 1944.")
    ('poginuo', 'stated')

    The one complement any of these heads governs:

    >>> fate("ranjen kod Drvara, podlegao ranama 1944")
    ('podlegao ranama', 'stated')

    A verb the type broke in half is still that verb.  These are scans, and a
    letterspaced word arrives in two tokens:

    >>> fate("стрељ али га Немци у Краљеву 1941.")
    ('streljan', 'stated')
    >>> fate("borac, pogi nuo kod Bihaća 1943")
    ('poginuo', 'stated')

    Its complement is looked for one token further on, because the verb took
    two:

    >>> fate("ranjen, pod legao ranama 1944")
    ('podlegao ranama', 'stated')

    A noun that begins like a verb is not that verb -- ``ubica`` is a murderer
    and this is why the ``ubi-`` forms are written out rather than stemmed.
    The join does not weaken that guard, because what it joins must still
    complete an enumerated form: ``ubi`` + ``jen`` does and ``ubi`` + ``ca``
    does not.

    >>> fate("rođen 1920, ubica mu je bio nepoznat")
    (None, 'not-stated')
    >>> fate("rođen 1920, ubi jen u logoru 1942")
    ('ubijen', 'stated')

    And a two-letter fragment is never joined, or a preposition would be made
    into a death -- ``u`` + ``bio`` is not ``ubio``:

    >>> fate("rođen 1921, u bio je odredu do kraja rata")
    (None, 'not-stated')

    And nothing is invented for a book that states no fate:

    >>> fate("rođen 1921, Srbin, komandir voda")
    (None, 'not-stated')
    """
    found, how, _ = _read_fate(text)
    return found, how


def _read_fate(text: str) -> Tuple[Optional[str], str, int]:
    """:func:`fate`, and *where in the text the verb stands*.

    The offset exists for the same reason :func:`_read_year`'s does, and is
    used the same way: :func:`death_year` does not look for a year of death
    anywhere in the entry, it reads the one that follows the word which says
    the person died.  Two functions searching this string for the same verb
    would be two opinions about it.
    """
    tokens = _FATE_SPLIT.split(text)
    at_char = 0
    for at, token in enumerate(tokens):
        # Where this token starts, tracked as the tokens are walked rather than
        # recomputed afterward: a word can repeat, and ``str.find`` from the
        # front would return the first occurrence rather than this one.
        start = text.find(token, at_char) if token else at_char
        at_char = start + len(token)
        word = _comparable_word(token)
        match = _FATE_RE.match(word)
        #: How many tokens the verb occupies.  One normally; two where the
        #: compositor letterspaced it or the recognizer broke it in half.
        spans = 1
        if match is None and len(word) >= _JOIN_MIN_HEAD and at + 1 < len(tokens):
            match = _FATE_RE.match(word + _comparable_word(tokens[at + 1]))
            spans = 2
        if not match:
            continue
        found = _FATE_VERBS[match.group(0)]
        head, complement = _FATE_COMPLEMENT
        # ``spans``, not a bare ``+ 1``: where the verb was joined out of two
        # tokens its complement stands one further on, and looking in the wrong
        # place would silently drop ``ranama`` from exactly the entries this
        # tolerance was added to reach.
        after = at + spans
        if (found == head and after < len(tokens)
                and _comparable_word(tokens[after]) == complement):
            found = head + " " + complement
        return found, "stated", start
    return None, "not-stated", -1


# -------------------------------------------------------------- the death year
#
# The death year returns to the chain, and is the clearest case in this module
# of why the chain is kept.  A year of death is not searched for.  It is read
# off a position something else has already settled, in three shapes, and where
# nothing settles a position nothing is read:
#
#     Dobindol 1910--1944                         the span: the second year
#     Петар 1929. Подгорица 1944. Приштина        the pair: the second year
#     rođen 1921, borac, poginuo 1943             after the verb that says so
#
# The first two are :func:`_read_year`'s own readings turned round -- ``range``
# and ``pair`` both identify *two* years and take the first, so the second is
# the death by the same arithmetic, and no new rule is needed for either.  The
# third is :func:`_read_fate`'s position: the year that follows the word which
# says the person died.
#
# WHAT WAS MEASURED AND REFUSED.  The obvious alternative is to scan: take the
# last war year in the entry that is not the birth year.  Measured over the
# whole corpus that rule looks excellent -- 78.3% of entries, 97.14% agreement
# with ja -- and it is a trap, because it agrees wherever it happens to land on
# the year the three anchored readings would have given anyway.  Ablated, which
# is the only honest way to score a fallback, the 43,673 entries it reaches
# that the anchored rules do not agree **78.06%**: it reads ``u NOB od 1942``,
# the year a man joined, and ``u NOB od 10. 10. 1942, potporučnik``, as years of
# death.  A false death year asserts a date this project cannot show on the
# page; a missing one asserts nothing.  The scan is refused, and this is the
# same finding as gate 20's: measure the *extra reach* of a fallback, never the
# whole rule with it in.
#
# Looking the other way was measured too.  Letting the verb take the nearest
# year *before* it as well as after reaches 4,406 more entries and buys **70**
# more agreements, at 97.87% instead of 99.69%.  These books put the year after
# the verb; the rule does the same.
#
# The window is the war, and its cost is published rather than hidden: ja
# records 2,323 death years outside 1941--1945 (3.0% of the 77,159 it states),
# a tail running 1946, 1947, 1948 ... which is survivors dying afterward.
# These are combat and camp rolls and they do not print those deaths -- opening
# the window to 1946 reaches 121 more entries and buys 53 more agreements, for
# a bound that would no longer mean anything.  The narrow window is kept.

#: The war in Yugoslavia, which is what a year of death means in these books.
#: Deliberately narrower than :data:`_LATEST_ANY`, and narrower for the opposite
#: reason to :data:`_LATEST_PLAIN`: there the bound guards an *unlabeled*
#: reading, here it states what the corpus is.
_DIED_EARLIEST, _DIED_LATEST = 1941, 1945

#: How a death year was read, and whether that reading was the book's or this
#: module's -- the same distinction :data:`_YEAR_STATED` draws, drawn again so
#: that a linkage can be run on stated dates alone.  A span and a labeled verb
#: are the book saying when; a bare pair of years is this module inferring it
#: from the shape of the entry, exactly as ``pair`` does for the birth.
_DIED_STATED = ("range", "fate", "dagger")

#: The year standing behind a dagger, and not the first year of a span there.
_DAGGER_YEAR = re.compile("†\\s*(1[89]\\d\\d)\\b(?!\\s*[-–—]\\s*\\d)")


def death_year(text: str, born_as: str = "none") -> Tuple[Optional[int], str]:
    """Read a year of death out of the text that follows the name.

    ``born_as`` is :func:`birth_year`'s second return value, passed in rather
    than recomputed: the ``pair`` reading below is true only where the birth
    year was itself read as one half of a pair, and asking twice would be two
    opinions about one entry.

    The span, whose second year is the death by arithmetic:

    >>> death_year("Dobindol 1910—1944", "range")
    (1944, 'range')

    The pair, which is the same arithmetic without the dash -- and which is the
    only reading that dates roster 193's child victims:

    >>> death_year("Петар 1929. Подгорица 1944. Приштина", "pair")
    (1944, 'pair')

    The verb, which is the book saying so:

    >>> death_year("rođen 1921. u Potkuli, borac, poginuo 1943", "rodjen")
    (1943, 'fate')

    A year standing *before* the verb is not read, because in these books the
    year of joining stands there:

    >>> death_year("u NOB od 1942, borac, poginuo", "none")
    (None, 'none')

    And an entry that says a man joined and says nothing else about a date is
    left alone, which is the whole point of not scanning:

    >>> death_year("Rudo, BiH, Musliman, u NOB i brigadi od 21. XII 1941, borac", "none")
    (None, 'none')
    """
    match = _LIFE_RANGE.search(text)
    if (match and _DIED_EARLIEST <= int(match.group(2)) <= _DIED_LATEST
            and not _after_a_dagger(text, match.start())):
        return int(match.group(2)), "range"

    if _repair("dagger"):
        # The dagger is the book stating a death, as a span or a verb does, and
        # the year behind it is the year.  A span behind it is refused: the book
        # is saying it does not know which of those years it was.
        dagger = _DAGGER_YEAR.search(text)
        if (dagger is not None
                and _DIED_EARLIEST <= int(dagger.group(1)) <= _DIED_LATEST):
            return int(dagger.group(1)), "dagger"

    if born_as == "pair":
        # ``pair`` is _read_year's own finding that this entry states exactly
        # two years, ascending, neither labeled -- a life.  It took the first;
        # the second is the death, and re-deriving the pair here would be a
        # second opinion, so the two years are simply read again in place.
        found = [int(m.group(1)) for m in _YEAR.finditer(text)]
        if len(found) == 2 and _DIED_EARLIEST <= found[1] <= _DIED_LATEST:
            return found[1], "pair"

    _, _, verb_at = _read_fate(text)
    if verb_at >= 0:
        for m in _YEAR.finditer(text):
            if m.start() < verb_at:
                continue
            if _DIED_EARLIEST <= int(m.group(1)) <= _DIED_LATEST:
                return int(m.group(1)), "fate"
    return None, "none"


# ------------------------------------------------------------- the death place
#
# The most consequential field in the corpus, and therefore the one read most
# narrowly.  Where a person died is what an analysis of disagreeing death
# places is about, so a wrong value here is not a blemish on a percentage: it
# is this project asserting, of a named person, a place the book never put
# them in.  The asymmetry rule is at its sharpest here, and it decided every
# question below against reach.
#
# THE SHAPE THAT SHIPS.  Exactly one: the cell standing behind a death year
# that the span or the pair has already fixed.
#
#     Petrović Đuro, Podgorica 1921. Pljevlja 1943. Sutjeska
#                                                  ^^^^^^^^
# The year is not searched for -- :func:`death_year` settled it -- and the
# place is not searched for either, because it is simply what the book printed
# next.  This is the chain, and it is the reason the chain exists.
#
# WHAT WAS MEASURED AND REFUSED, in the order it was tried.
#
# 1. The fate verb's own clause, scanned for a preposition (``poginuo u borbi
#    kod Foče``), guarded so that a value is read only where every
#    place-shaped prepositional phrase in the clause folds to one place.  The
#    guard is real -- it takes the arm from 66.95% to 75.16% and collapses
#    genuinely-different-place errors from 3,399 to 996 -- and the arm still
#    fails.  On the 20.2% of entries it alone reaches it agrees **75.08%**,
#    with **5.42%** naming a different place, against the year arm's 2.04%.
#    Nothing in this parser has shipped below 93%.  Refused.
#
# 2. The same clause, tightened to the preposition standing *immediately*
#    after the verb -- an adjacency rule, which would have been a chain move
#    rather than a scan.  It is **worse**, 64.71%, and the reason is plain
#    once seen: what stands immediately after the verb is ``u borbi``, ``u
#    napadu``, ``u logoru``, and the place comes later or not at all.  A
#    negative result worth keeping, because adjacency is the obvious repair
#    and it does not work.  Refused.
#
# 3. The chain extended to the ``fate``-read death year -- if the verb can
#    settle where the year is, why not let that year settle where the place
#    is?  Because that year stands mid-sentence, and what follows it is the
#    rest of the sentence: **49.54%** on its own reach, returning things like
#    ``Raduša u bica za ranjenika na Neretva``.  The chain is only as good as
#    the anchor, and this anchor does not end a clause.  Refused.
#
# 4. A preposition standing behind the death year (``1943. u Sutjesci``).  458
#    entries, **53.28%**, and **17.62%** of them a different place -- by far
#    the worst rate measured anywhere in this module.  Dropping it costs 130
#    agreements and avoids 43 assertions about where a person died, and that
#    trade is the asymmetry rule deciding against the absolute-agreement rule,
#    which it outranks.  Refused.
#
# WHAT THE REMAINING DISAGREEMENT IS.  1.79% of comparisons name a different
# place; the rest is the two categories the birth place already carries, and
# neither is an error in the reading:
#
#     Jas. Polje / JASENOVO POLJE      ja expands the book's abbreviation
#     X. Novi    / HERCEG NOVI         and this module prints what was printed
#     G. Morača  / GORNJA MORACA
#     Čelebići   / CELEBIC             scnorm.place_to_nominative's limits
#
# The first is a convention difference of exactly the kind ``vodni delegat`` /
# ``delegat`` settled: expanding an abbreviation is an editorial act, and this
# module does not perform editorial acts on the page. The printed column is
# kept beside the comparable one so that either convention can be recovered.

#: Which of :func:`death_year`'s three readings may anchor a place.  ``range``
#: and ``pair`` end a clause, so what follows them is the next thing the book
#: had to say; ``fate`` stands mid-sentence and what follows it is the rest of
#: the sentence.  The difference is grammatical, and it is worth 45 points of
#: agreement -- see the refusals above.
_DIED_ANCHORS = ("range", "pair")

#: A preposition standing behind the death year.  Recognized in order to be
#: *refused*: this is the one place in the module where finding a construction
#: means declining to read the entry at all.  A wider set than
#: :data:`_PLACE_PREP`, which only has to cope with the prepositions that
#: introduce a birth place.
_AT_DEATH = re.compile(
    r"^\s*[.,;]?\s*(?:u|na|kod|pri|blizu|iznad|pod|"
    r"у|на|код|при|близу|изнад|под)\s+", re.IGNORECASE)


def _opens_a_place(cell: str) -> bool:
    """Does ``cell`` begin with a capital, transliteration allowed for?

    A place is a proper noun -- the same fact :data:`_MUN_LINKERS` rests on,
    asked here at the one point where it is load bearing.  Without it the cell
    behind the year is read wherever the book put prose there, agreement falls
    95.78% to 93.56%, and the different-place rate doubles, 1.79% to 3.67%.

    >>> _opens_a_place("Sutjeska"), _opens_a_place("Сутјеска")
    (True, True)
    >>> _opens_a_place("borac"), _opens_a_place("")
    (False, False)
    """
    head = cell.split()[0] if cell.split() else ""
    return bool(head) and namenorm.transliterate(head)[:1].isupper()


def death_place(text: str, born_as: str = "none") -> Tuple[Optional[str], Optional[str]]:
    """Read the place of death standing behind a dated death year.

    Returns the value as the book printed it and the value made comparable,
    the same pair :func:`birth_place` returns.  ``born_as`` is passed through
    to :func:`death_year`, for the same reason it is passed there: the reading
    must be one opinion about the entry, not two.

    The pair, which is where this field lives:

    >>> death_place("Пљевља 1920. Пљевља 1943. Сутјеска", "pair")
    ('Сутјеска', 'Sutjeska')

    The span, the same shape with a dash:

    >>> death_place("Dobindol 1910—1944, Kordun, borac", "range")
    ('Kordun', 'Kordun')

    A year the fate verb found is not used as an anchor, because it stands in
    the middle of a sentence rather than at the end of a clause:

    >>> death_place("rođen 1921, borac, poginuo 1943. u borbi kod Foče", "rodjen")
    (None, None)

    Nor is a preposition read behind the year -- measured at 53% and refused:

    >>> death_place("Пљевља 1920. Пљевља 1943. у Сутјесци", "pair")
    (None, None)

    And prose behind the year is left alone, because a place is capitalized:

    >>> death_place("Šid 1922. Šid 1943. borac u odredu", "pair")
    (None, None)
    """
    year, how = death_year(text, born_as)
    anchors = _DIED_ANCHORS + (
        ("dagger",) if _repair("dagger_death_place") else ())
    if year is None or how not in anchors:
        return None, None

    # The *last* printing of the year, not the first.  The year of death is
    # the second of the two the entry states, and where a book repeats a
    # figure -- a birth year equal to nothing here, a page number -- the
    # reading wanted is the one the death was taken from, which stands last.
    at = None
    for found in re.finditer(r"\b%d\b" % year, text):
        at = found
    if at is None:
        return None, None

    tail = text[at.end():]
    if _AT_DEATH.match(tail):
        # A preposition here is refused outright rather than read past: see
        # the note above.  It is not that the object of the preposition is
        # hard to find, it is that it is usually not the place of death.
        return None, None

    cell = tail.lstrip(" .,;")
    stop = re.search(_PLACE_ENDS, cell)
    cell = (cell[:stop.start()] if stop else cell).strip(" .,-")
    # The same trimming the birth place does, and for the same reasons -- the
    # village word is a relation and not a name, an em dash opens the
    # municipality, a trailing bracket and a trailing stray letter are OCR.
    cell = _VILLAGE_WORD.sub("", cell)
    cell = re.split(r"[–—]", cell)[0].strip()
    cell = _TRAILING_BRACKET.sub("", cell).strip()
    cell = _TRAILING_FRAGMENT.sub("", cell).strip()
    if not cell or not _opens_a_place(cell):
        return None, None
    if not tables.looks_like_place(namenorm.transliterate(cell)):
        return None, None
    # No un-inflecting.  :func:`birth_place` declines its cell only where a
    # preposition put it in the locative; here the preposition is refused, so
    # what stands behind the year is already the nominative and running
    # ``place_to_nominative`` over it could only damage it.
    return cell, namenorm.transliterate(cell)


# --------------------------------------------------------------------- the unit
#
# WHY THE UNIT IS READ HERE AND NOT LEFT TO THE SEGMENTER.  The reasoning is
# more useful than the field.
#
# Measured naively, the unit looks like the segmenter's business: the
# independent parse's unit is "dominated by bare Roman numerals and by names
# like ``Pristapske jedinice`` that stand nowhere in the entries: they are the
# roster's own section headings, carried down onto the men printed beneath
# them", and only 30.0% of that gold is a cell of ours, which suggests that the
# unit is a fact about the page's structure and therefore the segmenter's field.
#
# THAT MEASURES THE WRONG THING.  The independent parse NORMALIZES: where the
# book prints ``I bataljon`` it records ``I``.  Asking whether ``I`` is a cell
# of ours is bound to answer no, and the 30.0% measures the normalization, not
# the page.  Asked instead -- is the gold RECOVERABLE from a
# cell? -- the corpus splits sharply, and both halves are real:
#
#   1pb        10,148 comparable, 98.6% of the gold stands inside a cell
#   137_34      5,030 comparable, 11.5%
#   544           614 comparable, 27.9%
#   108_21, 133_15, 206_3        99-100% ABSENT
#
# So the structural reading holds for five books and fails for the largest.
# Where the gold is absent it really is a heading, and no rule here can or
# should invent it; where it stands in the entry it is a cell like any other,
# and refusing to read it would be refusing to read what the book says.
#
# WHAT IS READ, then, is the narrow thing: a cell that IS a unit and nothing
# else -- an ordinal, then a word out of a closed set of unit words, then the
# end of the cell.  ``I bataljon``, ``2. četa``, ``VIII бригада``.  The closed
# vocabulary is the same license gates for the nationality, the rank and the
# fate rest on: a rule looking in the wrong part of an entry finds nothing
# rather than issuing a man a battalion.
#
# THREE GUARDS, and the first two were forced by fabrications the unguarded rule
# actually made, which is why they are here and not merely prudent:
#
#   (a) A ROMAN NUMERAL IS UPPER CASE.  Lower case ``i`` is the commonest word
#       in the language.  ``u NOB, i brigadi od 1943`` is "and in the brigade
#       from 1943", and read case-insensitively it becomes a first brigade --
#       a unit conjured out of the word "and", in seven entries of roster 394
#       and two of bs.  This is the fate reader's ``u`` + ``bio`` exactly.
#   (b) THE ORDINAL IS A TOKEN, not a prefix.  ``Ibataljona`` is a broken
#       ``2. bataljona``, not a first battalion.
#   (c) THE CELL IS THE UNIT AND STOPS THERE.  ``1 divizije gdje dočekuje kraj
#       rata kao pomoćnik`` names a division inside a sentence, and a sentence
#       is not a field.  Allowing a tail would gain 31 reads in 143,590 and let
#       that prose in; the strictest form is taken because it costs nothing.
#
# MEASURED: 10,329 entries (7.2%), 8,319 comparable on the strict key, and
# 8,313 agreeing -- 99.93%, the highest agreement of any field in this module.
# All six disagreements were read in full and NOT ONE is this rule inventing
# anything: four are 137_34 entries where the book prints ``2 bataljon`` and the
# independent parse recorded a bare ``bataljon``, dropping the number we keep;
# two are 1pb entries the segmenter ran together, the same fault gate 26 met.
#
# THE HONEST CAVEAT, and it is the death place's caveat again: 10,319 of the
# 10,329 are roster 1pb.  This column is a property of the books that print the
# battalion as a field of its own, not of the corpus.
#
# ONE COLUMN, and the book's own words in it.  ``I bataljon`` is written, not
# ``I``: stripping the noun to match the independent parse would be an
# editorial act, and it is the ``vodni delegat`` / ``delegat`` decision a second
# time -- the qualifier is part of what the book said.  The field is not in
# :mod:`linkkit.schema` any more than the rank is, so a loader will carry it the
# way it already carries the rank and the serial number.

#: The nouns that make a cell a unit.  Closed, and stems rather than whole words
#: because the case ending varies with the construction the compositor chose
#: (``bataljon``, ``bataljona``, ``četa``, ``čete``).  Both alphabets, for the
#: same reason every other vocabulary here carries both.
_UNIT_WORDS = (r"bataljon|batalion|cet|brigad|odred|divizij|korpus|"
               r"батаљон|чет|бригад|одред|дивизиј|корпус")

#: An ordinal, a unit word, and the end of the cell.  The Roman alternative is
#: deliberately NOT case-folded -- see guard (a) above -- and ``\s+`` after the
#: ordinal is guard (b), while the anchored ``\s*$`` is guard (c).
_UNIT_RE = re.compile(
    r"^\s*(?:[IVX]{1,6}|\d{1,2})\.?\s+(?:%s)\w*\s*$" % _UNIT_WORDS)

#: What separates one cell from the next here.  The municipality's splitter, not
#: the fate's: a unit is printed as a field, not said in running prose.
_UNIT_SPLIT = re.compile(r"[,;.]")


def unit(text: str) -> Optional[str]:
    """Read the unit, where the book prints it as a field of its own.

    >>> unit("1925, Maglajani, u NOB od 1942, III bataljon, borac")
    'III bataljon'
    >>> unit("1915, žandarm, u NOB od 1941, 2 bataljon, zamjenik komandira")
    '2 bataljon'
    >>> unit("1923. Пелев Бријег 1944. VIII бригади")
    'VIII бригади'

    A KNOWN LIMIT, stated rather than worked around: the cell splitter treats a
    full stop as a cell boundary, as it must -- these books end a field with one
    -- so a book that prints the ordinal with a stop after it, ``2. bataljon``,
    has already been cut in two by the time this looks.  Such entries are read
    as stating no unit, which is the failing direction that costs rather than
    invents.  It is not worth widening for: the books that print the stop are
    the same ones whose gold is 88% absent from the entries anyway, so the rule
    would gain almost nothing and would have to start guessing where a cell
    really ends.

    >>> unit("u NOB od 15. 4. 1942, 2. bataljon")

    Not a conjunction.  ``i`` is "and", and reading it as a Roman one would
    issue a man a first brigade out of the word between two clauses:

    >>> unit("rođ. 1928, Rajinovci, u NOB od 1942, i brigadi od 1943")

    Not a prefix, either -- ``Ibataljona`` is a damaged ``bataljona``:

    >>> unit("borac 2. Ibataljona, rođen 1916")

    And a sentence is not a field, however plainly it names a unit:

    >>> unit("rođen 1925, 1 divizije gdje dočekuje kraj rata kao pomoćnik")

    Nothing is read from a book that prints no unit:

    >>> unit("rođen 1921, Srbin, komandir voda")
    >>> unit("")
    """
    for cell in _UNIT_SPLIT.split(text):
        cell = cell.strip()
        if _UNIT_RE.match(cell):
            return cell
    return None
