# -*- coding: utf-8 -*-
"""Part of :mod:`linkkit.listparse`, which documents it and
re-exports every name defined here.  Split out of that module verbatim on
2026-09-29 (refactor phase 2); read its docstring first.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from . import declared_lists, fate, ocr, segment, tables
from .schema import Person, add_flag, is_usable

try:
    from .scnorm import genitive_to_nominative
except Exception:                                        # pragma: no cover
    def genitive_to_nominative(x):
        return x
from .scnorm import place_to_nominative


LIST_TITLE = re.compile(
    r"\b(spisak|popis|imenik|iskaz|kartoteka|sveska|evidencij)", re.I)
# "Spisak od 1189 logora\u0161a", "Spisak 553 logora\u0161a", "SPISAK OD 3.205 ..."
# ``spis(?:ak|k\w*)`` takes the inflections as well as the nominative singular.
# One document needs it -- knjiga1 main-188, "Spiskovi 1.008 lica", a count as
# plain as any of the others and read as a plural because the document is two
# lists printed together.  It cannot let a numeral in from somewhere else: the
# numeral must FOLLOW the list word within twenty characters, so "...prema
# prilo\u017eenom spisku" at the end of a title reaches nothing.
#
# Group 1 is everything between the list word and the numeral, which is needed
# to tell "Spisak od oko 1.016" from "Spisak 29 Srba iz sela oko Slavonskog
# Broda": the hedge counts only when it stands immediately before the number.
TITLE_COUNT = re.compile(
    r"\b(?:spis(?:ak|k\w*)|popis|imenik|sveska)\b([^0-9]{0,20}?)(\d[\d.,]*)\b",
    re.I)

#: A count the edition itself does not vouch for, recognized only where the word
#: sits directly in front of the numeral.
_HEDGED = re.compile(r"\b(?:oko|pribli\u017eno|priblizno|najmanje|preko|"
                     r"vi\u0161e\s+od|vise\s+od)\s*$", re.I)

#: "50 porodica (127 lica)" -- the rows enumerate families and the parenthesis
#: gives the people.  Both numbers are true and they count different things.
_FAMILIES_THEN_PEOPLE = re.compile(
    r"\d[\d.,]*\s*(?:porodica|obitelji)\s*\(\s*(\d[\d.,]*)\s*lica\s*\)", re.I)


def expected_count(title: str) -> Optional[int]:
    """What the title promises, where that is comparable with a row count.

    Returning ``None`` costs a *check* and never a record: the value feeds only
    the ``delta`` between the rows found and the rows the title claims.  So the
    bar for suppressing one is low, and two kinds of title must be suppressed
    or the shortfall they report is not a shortfall at all.

    **A hedged count is not a promise.**  ``prilog-011`` is titled "Spisak od
    *oko* 1.016 Jevreja i Roma" and prints twenty-one rows -- one per *family*,
    with a "Broj članova" column, two of which stand for 254 and 700 people.
    The edition is estimating a population, not enumerating names, and it says
    so.  Compared against a row count it accounted for 1,003 of the corpus's
    entire 1,914-name shortfall -- more than half of it, from a document that
    was never going to yield 1,016 rows.  (That shortfall was for a time the
    only recall evidence in the project.  It no longer is:
    :func:`analysis.validate_parse.register_recall` measures the same thing
    against the edition's own index, over the whole corpus rather than over the
    documents that count themselves.  Which is why this one is still worth
    fixing rather than abandoning -- the two now have to agree.)
    The hedge is required to sit directly before the numeral, because "Spisak
    29 Srba iz sela *oko* Slavonskog Broda" is a list of 29 and the word there
    means "around" in the geographical sense.

    **Families and people are different units.**  ``prilog-005``, "Spisak od 50
    porodica (127 lica)", prints 127 names in two columns.  Fifty is right and
    is not the number of names, so the parenthesis is preferred.
    """
    title = title or ""
    families = _FAMILIES_THEN_PEOPLE.search(title)
    if families:
        return _as_count(families.group(1))
    m = TITLE_COUNT.search(title)
    if not m or _HEDGED.search(m.group(1)):
        return None
    return _as_count(m.group(2))


def _as_count(raw: str) -> Optional[int]:
    raw = raw.replace(".", "").replace(",", "")
    if not raw.isdigit():
        return None
    v = int(raw)
    # A year in the title is not a count, and titles of these documents are
    # full of years.  The exclusion is deliberately blunt and it is not free:
    # a genuine list of, say, 1,912 people has its expected count discarded
    # too, and nothing says so.  What that costs is a *check* and never a
    # record -- `expected_count` feeds only the `delta` between the rows found
    # and the rows the title promises, so suppressing it loses a warning and
    # cannot invent or drop a person.  The floor of 2 is the same kind of
    # trade: it drops "Spisak 1 ...", which is more often a stray numeral in
    # the heading than a list of one.
    #
    # Measured on the corpus as parsed, 2026-08-29: of 97 tables, 43 carry an
    # expected count and 54 do not.  A note here once said that every title
    # without one had no number in it at all; that was never true and is worth
    # recording as a caution against the same kind of claim.  Thirty-three of
    # the 54 do carry a numeral, and are passed over because it is not
    # attached to a list word -- "Odluka da se 20 Jevreja i 30 Srba uputi u
    # koncentracioni logor" is a decision about people, not a list of them, and
    # it prints no rows to compare a count against.  Two more are passed over
    # by :func:`expected_count` itself and it says there why.  Neither guard
    # below suppresses a real count in these three volumes, which is a fact
    # about them rather than a property of the rule, and is the reason the rule
    # is left blunt rather than made clever.
    return v if 2 <= v <= 100000 and not (1900 <= v <= 1950) else None


# ---------------------------------------------------------------- detection

@dataclass
class ListRegion:
    lines: List[Tuple[int, str]]       # (line index within the document, text)
    density: float                     # share of the document that is rows
    mode: str = "numbered"             # "numbered" | "unnumbered"


_LOWER = re.compile(r"[a-z\u00e0-\u00ff\u010d\u0107\u017e\u0161\u0111]")

#: Everything a column captioned "Spol" is accepted as saying, and its value in
#: the ``M``/``F`` vocabulary the record schema defines.  Deliberately short:
#: the point of the table is to be a list of what the source *states*, so that
#: anything else in such a column is visibly outside it.
_SEX = {"m": "M", "m.": "M", "mu\u0161ko": "M", "mu\u0161ki": "M", "mu\u0161": "M",
        "\u017e": "F", "\u017e.": "F", "\u017eensko": "F", "\u017eenski": "F", "\u017een": "F",
        "z": "F", "\u017eena": "F"}

_FATE_DATE = re.compile(r"^(\S+)\s+([\d]{1,2}[.\s/]+(?:[\d]{1,2}[.\s/]+)?\d{2,4}\.?)$")

# Some lists annotate an entry on the following line instead of in a column of
# its own: under "Weisz Branko  16  Zagreb  litogr. nau\u010d." the print sets
# "umro 26. XI 41.".  The note is indented, carries no name, and opens with a
# death word ("u." is "umro" abbreviated).  It belongs to the entry above it.
_FATE_NOTE = re.compile(
    r"^\s+(u\.|umr[loa]|ubijen[ao]?|strijeljan[ao]?|streljan[ao]?|nestao|"
    r"nestala|likvidiran[ao]?|odveden[ao]?)\s*(.*)$", re.I)
_NOTE_DATE = re.compile(r"\d{1,2}\s*[./]?\s*(?:[IVX]{1,4}|\d{1,2})\s*[./]?\s*"
                        r"(?:19)?\d{2}\.?")

# Volume I's Br. 48 sets the same note *inside* the name column rather than on
# a line of its own: "Kraus Leo  u. 16. IX 41".  Left there it is read as part
# of the name, and thirty people end up called "Kraus 41"; the note is the
# source's own statement of the fate, so it is moved to the fate fields.
_INLINE_FATE = re.compile(
    r"\s+(u\.|umr[loa]|ubijen[ao]?|strijeljan[ao]?|streljan[ao]?|"
    r"nestao|nestala|likvidiran[ao]?)\s*"
    r"((?:\d{1,2}[.,]?\s*)?(?:[IVX]{1,4}|\d{1,2})[.,]?\s*\d{2,4}\.?)\s*$", re.I)

# Six documents set their list as running prose rather than in columns, and put
# the birth year inside the name cell, after the word the compositor set for it:
# "1) F i l i p o v i \u0107 Antun, ro\u0111. 3.4.1908, uhi\u0107en 28.8.1942. agronom iz
# Priedora."  There is no year column on those pages, so the year was not read
# at all -- and, worse, the rest of the sentence was read as the name.  Seventy-
# two people of volume III's Prilog 14 were exported with a municipality for a
# given name ("Jovanovi\u0107 Ruma", "\u0106irkovi\u0107 Ruma"), that being the last word
# before the sentence ran off the line, and one was called "Jankovi\u0107 Ro\u0111en".
#
# The word the printer set is the whole of the test, which is what makes it
# survive a re-scan: nothing here depends on how the OCR rendered the page.  A
# four-digit year must follow the word, and that requirement is doing work
# rather than tidying -- "ro\u0111. 1909" is *born* and "ro\u0111. Kremer" is *n\u00e9e*,
# the same abbreviation for opposite things, and only what comes next tells
# them apart.  A day and a month set before the year are stepped over and not
# stored: this parse has a birth *year*, and inventing a date field for six
# documents would be worse than leaving the day in ``row_raw``, where it is.
#
# Two documents abbreviate the word to a bare "r.": volume III's Br. 76 ("1.
# Altaras Aviram, r. 1929., ul. Osmana Tankovi\u0107a 7.") and volume I's Br. 90
# ("3. Avli\u0107 Stojan, r. 1922. u Kokori,"), 185 people between them whose year
# was not read.  ``declared_lists._BORN_YEAR`` already read the abbreviation, so
# the two readers of one construction disagreed until 2026-09-28.  The letter
# is a word of one character and has other uses, so the second branch is held
# tighter than the first: the letter must be lower case (a capital "R." is a
# father's initial, and the year column may stand right after it), it must not
# follow a figure ("\u0111ak 5 r." is a school class, and "5 r. 28. XI. 1941." an
# arrest date after it), and the year must follow at once, with no day or
# month stepped over, and be one a person alive in the war could be born in,
# 1850-1945.  Which branch matched is recorded; see :func:`_inline_born_year`.
_INLINE_BORN = re.compile(
    r"\bro[d\u0111]\.?(?:en[ao]?)?[.,]?\s+"
    r"(?:\d{1,2}\s*[./]\s*\d{1,2}\s*[./]\s*)?(1[89]\d{2})"
    r"|(?-i:(?<!\d)(?<!\d\s)\br)\.\s*(18[5-9]\d|19[0-3]\d|194[0-5])(?!\d)", re.I)


def _inline_born_year(m) -> Tuple[str, bool]:
    """(year, read after the bare abbreviation "r.") of an _INLINE_BORN match."""
    return (m.group(1), False) if m.group(1) else (m.group(2), True)


# A prose entry that prints the year of birth usually goes on to say where:
# "Ro\u0111en 1909. godine u Grabovcima op\u0161tina Ruma" (vol. III, Prilog 15),
# "r. 1921. u Kokori," (vol. I, Br. 90), and in the declared prose lists "ro\u0111.
# 1910. u Beo\u010dinu, sin Ilije" (vol. III, Br. 196, the father's name changed) and "r. 1887 u Kolomei"
# (Br. 60).  The place is read only where it stands DIRECTLY after the year --
# "godine" and a stop may come between, nothing else -- because that position
# is what makes the preposition mean *born in*: later in the same sentence "u"
# introduces the camp, the prison or the partisan unit.
#
# What the page prints is a LOCATIVE, and it is stored so: ``birth_place`` is
# the printed form, flagged ``birth_place_from_prose``.  The nominative is put
# beside it in ``birth_place_nom`` by :func:`scnorm.place_to_nominative`, the
# converter the znaci reader applies to the same construction, and flagged
# ``birth_place_nominalized`` wherever it changed the form.  Its rules are a
# generalization and are wrong on a minority ("Kolomei" is not "Kolomea"), which
# is why the printed form is kept beside it and never overwritten.
#
# The place runs over one to three capitalized words, the first of which may be
# an abbreviation ("G. Budačkom"), and stops at the first word that is not
# capitalized -- "srez", "op\u0161tina", "oteran" -- or at punctuation.  A place
# broken by the compositor's hyphen at the line end ("u Ko-") is refused: the
# rest of the word is on the next printed line, which this row does not hold,
# and so is a place the row ends on ("r. 1914. u Banja" -- Banja Luka?): the
# place has to be closed by punctuation or by a lower-case word.  A stop with a
# capital after it closes nothing: "u Bos. No-" is Bosanski Novi abbreviated
# and broken, and would otherwise be read as a place called "Bos".
_PROSE_BIRTH_PLACE = re.compile(
    r"^\s*[.,]?\s*(?:god(?:ine|\.)?\s*[.,]?\s*)?u\s+"
    r"(?P<p>(?:[A-Z\u0160\u0110\u010c\u0106\u017d][a-z\u0161\u0111\u010d\u0107\u017e]{0,3}\.\s*)?"
    r"[A-Z\u0160\u0110\u010c\u0106\u017d][a-z\u0161\u0111\u010d\u0107\u017e]+"
    r"(?:\s+[A-Z\u0160\u0110\u010c\u0106\u017d][a-z\u0161\u0111\u010d\u0107\u017e]+){0,2})"
    r"(?=\s*[,;./(]|\s+[a-z\u0161\u0111\u010d\u0107\u017e])"
    r"(?!\.\s*[A-Z\u0160\u0110\u010c\u0106\u017d])")


_LINE_END_HYPHEN = re.compile(r"(?<=\w)-\s+(?=[a-z\u0161\u0111\u010d\u0107\u017e])")


def prose_birth_place(after_year: str) -> Optional[str]:
    """The birth place a prose entry prints right after the year, as printed
    (a locative), or ``None``; see :data:`_PROSE_BIRTH_PLACE`."""
    # A word the compositor broke at a line end and the entry has joined back
    # with a space ("u Zag- rebu", "u Ba- njoj Luki") is one word: the hyphen
    # and the break are typesetting, not spelling.  Only a break followed by a
    # lower-case letter is closed, so "Neu-Sauderz" keeps its hyphen.
    after_year = _LINE_END_HYPHEN.sub("", after_year)
    m = _PROSE_BIRTH_PLACE.match(after_year)
    if not m:
        return None
    place = m.group("p").strip()
    if not tables.looks_like_place(place):
        return None
    return place


def set_prose_birth_place(p: Person, place: str) -> None:
    """Store a birth place read by :func:`prose_birth_place`, printed form and
    nominative side by side, with the flags that say so."""
    p.birth_place = place
    add_flag(p, "birth_place_from_prose")
    if " " in place or _UNDETERMINED_LOCATIVE.search(place):
        p.birth_place_nom = None
        add_flag(p, "birth_place_nom_withheld")
        return
    if not _LOCATIVE_ENDING.search(place):
        # not a Serbo-Croatian locative at all: a foreign name printed as its
        # own speakers write it ("r. 1904 u Wien", "u Krakau", "u Buda")
        p.birth_place_nom = place
        return
    nom = place_to_nominative(place) or place
    p.birth_place_nom = nom
    if nom != place:
        add_flag(p, "birth_place_nominalized")


# Locatives whose nominative the ending does not settle, so that any rule must
# guess: "Vognju" is Voganj but "Polju" is Polje, "Kotori\u0161\u0107u" is Kotori\u0161te,
# "Ravnom" is Ravno or Ravni.  And every place of more than one word, because
# the adjective agrees with a gender the locative does not show ("u Gornjem
# Semi\u0107aku", "u Malim Radincima"); the converter leaves such adjectives as
# printed.  For these ``birth_place_nom`` is left empty -- "not known" -- and
# the printed locative stands alone.  Measured 2026-09-28 on the values the
# rule first produced: "Vognju" -> "Vognje", "Ravnom" -> "Ravn",
# "Kotori\u0161\u0107u" -> "Kotori\u0161a\u0107", "Vrab\u0107u" -> "Vraba\u0107", "Gornjem Semi\u0107aku" ->
# "Gornjem Semi\u0107ak" were all wrong.  Outside the pattern the converter is
# mostly right, not always -- a fleeting "a" is a guess ("Repnu" -> "Repan") --
# which is what ``birth_place_nominalized`` is there to say.
_UNDETERMINED_LOCATIVE = re.compile(
    r"(?:om|em|im|nju|lju|[^aeiou]\u0107u)$", re.I)

# What a Serbo-Croatian locative singular or plural ends in: -u or -i after a
# consonant, -ima, -ama.  A word that ends otherwise is a name the page left
# undeclined -- volume III's Br. 60 lists German Jewish emigrants and prints
# "u Wien", "u Lemberg", "u Krakau", "u Buda", "u Sokolovka" -- and the
# converter, which also strips genitive endings, would shorten it ("Kraka",
# "Bud", "Sokolovak").  Such a name is its own nominative.
_LOCATIVE_ENDING = re.compile(r"(?:[^aeiou][ui]|ima|ama)$", re.I)

# Volume I's Br. 103 -- the police order sending sixty-nine Roma from the
# villages round Zagreb to Jasenovac -- sets its list the same way, one prose
# sentence per person, and the sentence begins with the man's age: "1) JOVANOVIC
# TOMO,  57 god. star, iz Zagreba, o\u017eenjen, prepra\u0107uje se sa jednim kolima i
# dva konja".  There is no age column on the page, so the age was not read, and
# the whole sentence was filed as the man's trade by the catch-all that
# `tables.looks_like_occupation` now refuses.
#
# The word "god." is the whole of the test, as "ro\u0111." is for _INLINE_BORN, and
# for the same reason: it is what the compositor set, so a better scan of the
# page still matches it.  The search is unanchored because five of the
# fifty-nine sentences name the father first ("sin Stjepanov, 13 god. star"),
# and anchoring it would drop exactly those five.  One to three digits, never
# four, which is what keeps a year out of it: in "1942 god." no run of three or
# fewer digits ends where the word begins, and the optional point below does not
# open that door either, because "1942. god." fails in the same place -- the run
# that could end before the point is "194", and what follows it is "2".
#
# The point is optional because two of the fifty-nine sentences set the age as an
# ordinal, "24. god. star" and "13. god. star", which is how the year of life is
# written rather than a count of years.  Both readings put the same digits on the
# page and mean the same thing about the person, so both are read.
_INLINE_AGE = re.compile(r"\b(\d{1,3})\.?\s*god", re.I)

# The same sentence goes on to say where the man lived: "58 god. star, iz
# Zagreba, o\u017eenjen".  The preposition is the whole of the test, for the reason
# "god." is above -- it is what the compositor set.  Three of Br. 103's
# sentences are therefore *not* matched, the ones where the scan read "iz" as
# "dz" or "ilz"; matching those spellings would be keying the parse to the
# defects of one scan, and a re-OCR that reads the preposition correctly picks
# them up with no change here.
#
# The clause runs to the next comma or semicolon because that is where the
# compositor ended it: what follows is the marital status, or the cart and
# horses the man was traveling with.  Two-word names survive it intact --
# "Resni\u010dke Trnave", "Klo\u0161tar Ivani\u0107a", "Dugog Sela" -- which is why the
# clause is cut on punctuation rather than at the first space.  Where a document
# sets no comma at all the clause overruns, so `_inline_origin` -- the reader
# every route into the field goes through -- trims what this pattern returns;
# see it for that cut and for the two tests a value has to pass.
#
# What is stored is a GENITIVE.  "iz Zagreba" is *from Zagreb* and the place is
# Zagreb, but converting it would be inventing a form: the converter this module
# has is built for personal names and turns Fo\u010da into "Fo\u010d".  The printed text
# is kept and ``origin_place_nom`` is deliberately left empty for these, so that
# no code downstream can mistake a genitive for the nominative every other
# document's place columns are printed in.
_INLINE_ORIGIN = re.compile(r"\biz\s+([^,;]+)", re.I)

# The two routes that read that preposition -- one from the trade column, one
# from the name cell -- and so the two whose value is a genitive.  Named once,
# because the test that withholds ``origin_place_nom`` has to list both and a
# route added without being listed here would quietly publish a genitive as a
# nominative.
_GENITIVE_ORIGIN_FLAGS = frozenset({"origin_place_from_prose_row",
                                    "origin_place_from_name_cell"})

# A list set as prose has no column for a ditto mark to stand in, so where the
# compositor would have set a mark he sets the WORD.  Volume II's Br. 277 -- a
# partisan staff's report on who from Srem was in which camp -- prints "160.
# Jakovljevi\u0107 Petar, iz Jamene, oteran 8. 9. 1942. u Jasenovac." and then, for the
# forty-one entries that follow, "161. \u0110uki\u0107 Mitar, isto.": *the same*.  It is a
# ditto in every sense but the typographical one, and eighty-six people were
# exported with no residence because of it.
#
# Two structural tests, and both are about where the word stands rather than
# about how it was scanned.
#
# It has to be the whole of the predicate, so it is anchored to the end of the
# cell: the word means "everything said about the person above" and a "isto"
# with a clause after it would be saying something narrower that this parse has
# no way to read.
#
# And it has to follow the punctuation that closes the name, which is what tells
# the word from a bad scan of a name.  Volume III's Br. 188 has a name cell the
# OCR left as "m H iStO", debris with no comma in front of it; requiring the stop
# declines it while keeping all eighty-six of Br. 277's, including the one where
# the scan read the comma as a full stop ("231. Dimitrije Cviji\u0107. isto.").
#
# The word itself is matched case-insensitively because it is a word and not a
# glyph, and `\b` keeps it off the given name *Risto*, which stands in fourteen
# of this corpus's name fields.
_SAME_AS_ABOVE = re.compile(r"(?<=[,.])\s*\bisto\b\s*[.,;]?\s*$", re.I)


def _inline_origin(text: str) -> Tuple[Optional[int], Optional[str]]:
    """Where an "iz ..." clause begins in a prose sentence, and what it names.

    Returns ``(None, None)`` when the sentence has no such clause or when what
    follows the preposition is not a place; otherwise the offset the clause
    starts at, so the caller can cut the sentence there, and the place as
    printed -- a GENITIVE, see :data:`_INLINE_ORIGIN`.

    Two tests, and the second is not the first with extra steps.
    ``looks_like_place`` is the test every other route into a place field
    already passes.  The capital in front of it is what a place name has that a
    refusal to name one does not: this construction is also used to say that the
    place is unknown -- volume III's Br. 248 prints "iz neustanovljenog mjesta u
    Bosni", *from an unestablished place in Bosnia* -- and that sentence would
    pass ``looks_like_place`` on the strength of the capital in "Bosni" at its
    end.  A proper noun is set with a capital at the front, and requiring one
    declines the refusal while keeping every place these documents actually
    name.

    The clause is then cut at the first word with a figure in it, because a
    place name has no figures in it.  ``_INLINE_ORIGIN`` runs to the next comma
    and volume III's Prilog 14 sets none between the place and the year it goes
    on to give -- "oteran iz R u m e 1942. godine, streljan" -- so fourteen
    people were about to be recorded as having lived in "Rume 1942. godine".
    Cutting there leaves "Rume", and is a fact about place names rather than
    about this scan.
    """
    m = _INLINE_ORIGIN.search(text)
    if not m:
        return None, None
    words = m.group(1).strip(" .-").split()
    kept = []
    for w in words:
        if any(c.isdigit() for c in w):
            break
        kept.append(w)
    place = " ".join(kept).strip(" .-")
    if not place or not place[:1].isupper() or not tables.looks_like_place(place):
        return None, None
    return m.start(), place

# A column is voted "fate" by majority, so some of its cells are not fates: the
# repeat mark the printer set there is rendered by the OCR as ">J", "j?", "\u00bb5"
# and a dozen other one-offs that no learned vocabulary will catch at three
# occurrences.  Such a cell states nothing, and -- worse -- if it were stored it
# would be inherited by every ditto below it, so one scanning artifact would
# become a hundred fabricated fates.  ("u." is "umro" abbreviated.)
_FATE_WORD = re.compile(r"^(?:u\.?$|umr|ubij|strij|strelj|nest|likvid|razm|"
                        r"pu[s\u0161]t|pobj|pobeg|odved)", re.I)

# A fate cell sometimes carries its date ("ubijen 26. XI 41.").  Only a trailing
# date is peeled off: "ubijen u logoru" is one fate, not a fate and a date.
_TRAILING_DATE = re.compile(
    r"[\s,]+(\d{1,2}\s*[./]?\s*(?:[IVX]{1,4}|\d{1,2})\s*[./]?\s*\d{2,4}\.?"
    r"|1[89]\d{2}\.?)$")

# A line holding one or two digits and nothing else.  On the page that figure is
# a raised footnote marker with no text beside it, and ``pdftotext -layout``
# therefore gives it a line of its own.  It is the only mark the plain text keeps
# of where a footnote begins -- see :func:`_survivor_footnotes`.
_FOOTNOTE_MARKER = re.compile(r"^\s{0,12}\d{1,2}\s*$")


# The compositor's words for a document or a list.  A caption names its genre
# first -- "SPISAK ...", "POPIS ZATO\u010cENIKA LOGORA JASENOVAC", "OVLA\u0160\u0106ENJE" -- so
# it is the first word that is tested.  None of these is or could be a place
# name; they are common nouns, and being language rather than scanning they mean
# the same thing after a re-OCR.  Attested in this corpus: POPIS, SPISAK,
# OVLA\u0160\u0106ENJE.  The rest are the same word for the same thing in the other
# spelling or the other genre, and are listed because a closed vocabulary that
# holds only what one corpus happened to print is a lookup table for one corpus.
_DOCUMENT_WORDS = frozenset({
    "POPIS", "POPISI", "SPISAK", "SPISKOVI", "IMENIK", "PRILOG",
    "OVLA\u0160\u0106ENJE", "OVLA\u0160TENJE", "ZAPISNIK", "IZVOD", "KARTON", "DOPIS",
})


_BARE_YEAR = re.compile(r"^1[89]\d\d\.?$")


def _names_a_document(heading: str) -> bool:
    """Is this heading the page naming the document rather than a locality?"""
    words = heading.split()
    return bool(words) and words[0].strip(".,:;").upper() in _DOCUMENT_WORDS


def _sections_by_locality(ctx_by_line: Dict[int, str],
                          row_lines: List[int]) -> bool:
    """Does this document divide its list into localities at all?

    A document-level question, asked once, and the answer decides whether the
    locality-heading fallback at the end of :func:`_build_person` may run.  It
    is asked because the answer for all but one document in this corpus is *no*,
    and the fallback was answering *yes* for twelve of them.

    A line standing alone in capitals is a heading to this parser, and a
    letterhead, an addressee, a caption and a signature block are all lines
    standing alone in capitals.  So volume II's Br. 309 gave 48 people a
    residence called "ZASLAVONIJU", the second line of `OBLASNI KOMITET K. P. H.
    / ZA SLAVONIJU`; Br. 224 gave 25 people "BANJA LUKA", which is the dateline
    of the police authority that wrote the letter and not where any of the 25
    lived; Br. 188 gave 565 people "SPISAK", the word printed over the table.
    Of the 1,253 residences the fallback produced, 826 were of this kind.

    Two things are asked of a document, and neither is a test on how a heading
    looks -- no such test works, for the reason given at the fallback itself.

    First, **more than one heading must have rows of its own**.  A caption, an
    address and a signature divide nothing: every row of Br. 188 stands under
    the same word.  Sectioning means sections, so a single heading in force over
    a whole list is the document talking about itself.  Adjacent heading lines
    collapse on their own -- the parser keeps only the last one standing above a
    row -- so an address block of three lines counts once, which is why Br. 224
    fails this and not merely the second test.

    Second, **none of those headings may name a document**.  Volume II's Br. 293
    has two sections, "ZAGREB" (the addressee's city) and "POPIS", and passes the
    first test on the strength of them.  But a list one of whose sections is
    called *List* is not divided by locality, whatever the other section is
    called, so the document is refused whole and its "ZAGREB" falls with its
    "POPIS".  This is what withdraws the last 68 of the 826.

    The one document that passes is volume III's Prilog 12, which names 34
    villages down 986 rows -- BASTAJSKI BR\u0110ANI, PUKLICA, KON\u010cANICA -- and all
    427 of its values stand.  The cost of the first test is stated rather than
    hidden: a list divided into exactly one locality would be refused, since
    nothing on the page distinguishes it from a caption.  No document in this
    corpus is of that shape.
    """
    keys = sorted(ctx_by_line)
    sections = set()
    for pos, i in enumerate(keys):
        heading = ctx_by_line[i]
        # A date heading is not a locality, and it does end the section above
        # it: the parser lets it overwrite the heading in force, so a locality
        # with only a date line between it and its rows really has none.  It is
        # therefore skipped as a section but kept as a boundary.
        nxt = keys[pos + 1] if pos + 1 < len(keys) else None
        if tables._DATE_LINE.match(heading):
            continue
        if any(r > i and (nxt is None or r < nxt) for r in row_lines):
            sections.add(heading)
    return len(sections) > 1 and not any(_names_a_document(s) for s in sections)


def _row_serial(line: str) -> Optional[int]:
    """The running number a detected row begins with, if it has one."""
    cells = tables.tokenize(line)
    if not cells:
        return None
    m = (tables._SERIAL.match(cells[0].text) or
         tables._SERIAL_INLINE.match(cells[0].text))
    return int(m.group(1)) if m else None


def _survivor_footnotes(doc_lines: List[str],
                        rows: List[Tuple[int, str]]) -> Dict[int, str]:
    """Where a footnote interrupts a list of the dead with a list of survivors.

    Four documents of volume III print, at the foot of a page of victims, a
    second numbered roster of the people from the same place who came back --
    "Iz Rume su pre\u017eiveli slede\u0107i logora\u0161i Jasenovca:".  In the printed book
    the two are unmistakably different lists: one is set in the body, the other
    below the rule in footnote type, under a sentence that says what it is.  In
    the plain text the rule and the type size are gone and only the numbering is
    left, so the footnote's entries read as more rows of the list above them.

    That mattered in exactly the way a silent thing does.  These 73 people were
    not mislabeled as dead -- the parser reads no fate for them, and asserting
    one is a separate decision that is not taken here -- but they inherited the
    *victim* list's running heading: the survivors of Kon\u010danica carried
    ``KON\u010cANICA``, which is where they were from and is also the caption over
    the names of that village's dead, and Molovin's carried the year ``1942.``
    off the deportation column above.  Nothing downstream reads
    ``list_context``, so no published number moves either way; what was wrong was
    that the record said, in its own provenance field, that it came from under a
    heading it did not come from.

    Three conditions open a block, and each of them is needed:

    * a lone footnote marker (:data:`_FOOTNOTE_MARKER`) -- the only trace the
      layout leaves of a footnote's opening;
    * the next detected row restarts the numbering at 1 while the row before the
      marker is past 1.  Volume III's Br. 190 is a daily headcount whose
      arrivals, releases and deaths are three sub-lists each restarting at 1,
      and it is this condition alone that does not exclude it;
    * the prose between the marker and that row states a survival in
      :func:`linkkit.fate.classify`'s vocabulary and ends its clause with a
      colon.  Br. 190 fails here, which is what keeps its five women in the
      main list where they belong; and the marker at line 38 of Prilog 14 --
      whose note does use the word -- fails the restart condition, its next row
      being the main list's 10.

    The heading itself is every line between the marker and the first row, with
    a compositor's line-break hyphen closed up, so Prilog 12's sentence is
    stored as a sentence rather than as ``... Jasenovac na- lazi se 71 lice``.

    Returns ``{line index of the footnote's first row: heading text}``.  Where
    the block *ends* is decided in :func:`parse_document`, on the records rather
    than on the lines, because only the records know which panel of a two-column
    page a row was read from.
    """
    if not rows:
        return {}
    serials = [_row_serial(line) for _, line in rows]
    out: Dict[int, str] = {}
    for i, line in enumerate(doc_lines):
        if not _FOOTNOTE_MARKER.match(line):
            continue
        after = next((k for k, (j, _) in enumerate(rows) if j > i), None)
        before = next((k for k in range(len(rows) - 1, -1, -1)
                       if rows[k][0] < i), None)
        if after is None or before is None:
            continue
        if serials[after] != 1 or (serials[before] or 0) <= 1:
            continue
        parts: List[str] = []
        for raw in doc_lines[i + 1:rows[after][0]]:
            piece = raw.strip()
            if not piece:
                continue
            if parts and parts[-1].endswith("-"):
                parts[-1] = parts[-1][:-1] + piece
            else:
                parts.append(piece)
        # The heading runs down to the last colon, because a colon is what
        # introduces the list.  What lies between the last colon and the first
        # row is the table's own column captions, and Prilog 13 has a pair of
        # them; keeping them would have made the heading read "...  sledeci
        # mestani Molovina: vratili se godina vratili se godine".  Truncating
        # at the *last* colon rather than the first is what keeps Prilog 12's
        # second sentence, "Na podrucju opcine DARUVAR:", which names the
        # district those 38 survivors are from and is as much their heading as
        # the sentence above it.
        while parts and not parts[-1].endswith(":"):
            parts.pop()
        if not parts:
            continue
        heading = re.sub(r"\s{2,}", " ", " ".join(parts)).strip()
        if fate.classify(heading) != fate.SURVIVED:
            continue
        # Prilog 9 carries two markers over the same block -- a provenance note
        # and then the survivors' own -- and the second is the one that states
        # what the rows below it are.  Iterating the lines in order lets the
        # later marker overwrite the earlier for the same first row.
        out[rows[after][0]] = heading
    return out


def find_rows(doc_lines: List[str]) -> ListRegion:
    """Lines that look like list entries, plus the row density.

    Two grammars are recognized.  Most lists number their entries, and a
    leading serial is the cleanest possible evidence of a row.  But some of the
    largest rosters -- the 1941 Jasenovac list of 1,189 men in volume I among
    them -- are not numbered at all: they run ``name / age / place / trade``
    under date headings, and nothing but the shape of the line says where a row
    begins.  Both candidate sets are collected in one pass and the unnumbered
    reading is used only when it clearly dominates, so a numbered list is never
    re-read as an unnumbered one.

    A line the module already knows is not a row is not counted as one here
    either.  That sounds obvious and was not true: the provenance footnote was
    rejected downstream, in :func:`_build_person`, but it had by then already
    been counted twice over -- once toward the row total and once toward the
    density -- both of which :func:`looks_like_list` reads to decide whether
    the document holds a list at all.  Two documents were admitted on that
    evidence and on nothing else.  Volume I's Br. 112 is a letter with no list
    in it whatever, whose five candidate rows are its six footnotes; Br. 229 is
    a decision about one man, and every row it yielded came from the
    distribution list of offices the decision was to be copied to.  Between
    them they contributed six records and not one person.  Discounting the
    footnote drops Br. 112 below the five rows a list must have and Br. 229
    below the density it must reach, and no other document in the three volumes
    changes side.
    """
    numbered, unnumbered = [], []
    for i, line in enumerate(doc_lines):
        cells = tables.tokenize(line)
        if not cells:
            continue
        # A date or locality heading is shaped like a row ("29. IX 41." parses
        # as a serial followed by text) but governs the rows below it; the
        # table's own column captions are shaped like an unnumbered row.
        if tables.is_context_line(line) or tables.is_header_line(line):
            continue
        # See the docstring: the document's own provenance note is not evidence
        # that the document is a list.  Tested on the whole line, and the test
        # is anchored, so a two-panel line carrying a real name beside it would
        # not match -- no line in the corpus is of that shape, but the anchoring
        # is what makes that safe rather than lucky.
        if _is_source_footnote(line):
            continue
        head = cells[0].text
        if tables._SERIAL.match(head) or tables._SERIAL_INLINE.match(head):
            numbered.append((i, line))
        elif len(cells) >= 2 and tables._NAMEISH.match(head):
            unnumbered.append((i, line))
    # Prose does not qualify: a paragraph line has no run of two spaces in it
    # and so tokenizes to a single cell.
    rows = numbered
    mode = "numbered"
    if len(unnumbered) >= max(8, 2 * len(numbered)):
        rows, mode = unnumbered, "unnumbered"
    # A numbered heading set in capitals ("9. APRILA 1942. GODINE") is shaped
    # exactly like a row.  Drop the capitals-only candidates, but only when the
    # list itself is set in mixed case -- some rosters print every name in
    # capitals, and there the same test would throw the whole document away.
    mixed = [r for r in rows if _LOWER.search(r[1])]
    if rows and len(mixed) >= 0.7 * len(rows):
        rows = mixed
    body = [l for l in doc_lines if l.strip()]
    return ListRegion(rows, len(rows) / max(1, len(body)), mode)


def looks_like_list(doc_lines: List[str], title: str,
                    min_rows: int = 5, min_density: float = 0.25) -> Tuple[bool, dict]:
    reg = find_rows(doc_lines)
    titled = bool(LIST_TITLE.search(title or ""))
    # a titled list is admitted on weaker structural evidence, but never on the
    # title alone: several documents are *about* a list without reproducing it
    ok = (len(reg.lines) >= min_rows and
          (reg.density >= min_density or (titled and reg.density >= 0.12)))
    return ok, {"rows_detected": len(reg.lines),
                "row_density": round(reg.density, 3),
                "title_says_list": titled,
                "expected_count": expected_count(title)}


#: The edition prints its footnotes as a bare marker and a space.
_FOOTNOTE_MARK = re.compile(r"^\s*\d{1,2}\s+")

#: The edition's other way of stating where a document comes from.  Where it
#: was reprinted from a publication rather than read from a holding, footnote 1
#: opens "Objavljeno:" and gives the bibliography instead of an archival
#: signature.  It is the same note in the same position doing the same job.
_PUBLISHED_IN = re.compile(r"^Objavljeno\s*:", re.I)


def _is_source_footnote(row_text: str) -> bool:
    """True for the provenance note the edition sets under a document.

    Every document in these volumes closes with its provenance -- ``1 Arhiv
    VII, a. NDH, k. 163, reg. br. 5/10.`` -- and the footnote marker in front
    of it is a digit followed by a space, which is what a numbered row also
    is.  Where the citation fell inside the span the row detector was reading,
    it became a person: ten records across ten documents of volume I, all of
    them called *Arhiv VII*.

    The signature is required to *begin* the line, after the marker, rather
    than merely to appear in it.  :data:`segment.SIGNATURE` is deliberately
    permissive about what follows the archive's name, so an unanchored test
    would also reject a roster line that happened to mention one of these
    holdings; anchored, it fires on ten rows in the corpus and they are the
    ten citations.  This is the same statement the segmenter reads to make the
    corpus citable, so the two cannot drift apart: a line that is a document's
    signature is by construction not one of its people.

    A handful of documents were reprinted from a publication rather than read
    from a holding, and there footnote 1 opens ``Objavljeno:`` and names the
    book or the journal.  That is the same note, in the same place, saying the
    same thing about where the text came from, so it is recognized here too --
    volume I's Br. 112 is the one such document whose footnotes reach the row
    detector.  It changes no record on its own (a colon in a name cell already
    disqualifies that line by :func:`_is_field_label`); what it changes is
    whether the line counts as evidence that the document is a list, which is
    the use :func:`find_rows` makes of this test.
    """
    tail = _FOOTNOTE_MARK.sub("", row_text, 1).lstrip()
    return bool(segment.SIGNATURE.match(tail) or _PUBLISHED_IN.match(tail))
