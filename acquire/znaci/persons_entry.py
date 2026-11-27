# -*- coding: utf-8 -*-
"""Stage 4 of the znaci.org reader: splitting the name, reading an entry and a roster, the page read twice.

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
    FIELDS,
    PERSON_DIR,
    Row,
    _repair,
    add_flag,
    persons_path,
)
from acquire.znaci.persons_names import (  # noqa: F401
    _PARENTS_BRACKET,
    _case_class,
    head_of,
)
from acquire.znaci.persons_fields import (  # noqa: F401
    _DIED_STATED,
    _YEAR,
    _YEAR_STATED,
    birth_place,
    birth_year,
    death_place,
    death_year,
    fate,
    municipality,
    nationality,
    rank,
    unit,
)
from acquire.znaci.persons_text import (  # noqa: F401
    SURVIVED,
    _LATE_FATHER,
    _SURVIVORS_SECTION,
    _ethnonym,
    _letterspaced,
    despace_letterspacing,
    parents_clause,
    postwar,
    restore_daggers,
    restore_truncated_year,
    year_first,
)
from acquire.znaci.persons_grammar import (  # noqa: F401
    Grammar,
    _SENTENCE,
    _SLOVENE,
    grammar_for,
)


# ----------------------------------------------------------------- the split


def split_name(name_raw: str, grammar: Grammar = _SENTENCE) -> Dict[str, object]:
    """Cut a printed name into surname, given name and patronymic.

    The cut itself is :func:`linkkit.tables.split_name`, unchanged and unforked;
    this function supplies it with the two things it cannot see from a name
    cell alone -- that one book prints the fields the other way round, and that
    in one family of books a hyphen introduces a second name rather than
    joining one.

    >>> out = split_name("BOJANIĆ Gliše JOVO")
    >>> out["surname"], out["given_name"], out["father_name"]
    ('BOJANIĆ', 'JOVO', 'Gliše')
    >>> out = split_name("ANTE BILIĆ", Grammar(given_name_first=True))
    >>> out["surname"], out["given_name"]
    ('BILIĆ', 'ANTE')
    >>> out = split_name("Arko Jože-Ciril", _SLOVENE)
    >>> out["given_name"], out["nickname"]
    ('Jože', 'Ciril')
    >>> out = split_name("HODŽIĆ, SALKO", Grammar(surname_comma=True))
    >>> out["surname"], out["given_name"]
    ('HODŽIĆ', 'SALKO')
    >>> split_name("HODŽIĆ, SALKO")["given_name"] is None
    True
    """
    if grammar.surname_comma:
        # Only the first: it is the one that closes the surname, and anything
        # after it belongs to whatever the book prints next.
        name_raw = name_raw.replace(",", " ", 1)

    early: List[str] = []
    nickname: Optional[str] = None
    father: Optional[str] = None
    if _repair("nicknames"):
        name_raw, nickname = _quoted_nickname(name_raw)
        if nickname:
            early.append("nickname_quoted")
    if _repair("parents"):
        name_raw, father = _bracketed_parents(name_raw)
        if father:
            early.append("father_from_parents")
        if grammar.given_name_first:
            name_raw, possessive = _possessive_father(name_raw)
            if possessive:
                father = possessive
                early.append("father_from_parents")
    if grammar.no_patronymic and _repair("nicknames"):
        name_raw, alias = _no_patronymic_nickname(name_raw)
        if alias:
            nickname = " ".join(filter(None, (nickname, alias)))
            early.append("nom_de_guerre_split")

    out = dict(tables.split_name(name_raw))
    out.setdefault("nickname", None)
    flags = early + list(out.get("flags") or ())
    if nickname:
        out["nickname"] = nickname
        # ``»Srbo« Nikola``, ``»STARI« IVAN``: a man known by his nickname and
        # his given name, and no surname printed.  What is left once the
        # nickname is out is a given name, not a surname; the row is still
        # incomplete, and fails as an absence.
        if out.get("surname") and not out.get("given_name") and len(name_raw.split()) == 1:
            out["given_name"], out["surname"] = out["surname"], None
    if father:
        out["father_name"] = father

    if grammar.given_name_first:
        out["surname"], out["given_name"] = out["given_name"], out["surname"]
        # Flagged because it is a decision about which printed token went into
        # which field, taken from the book's convention rather than read off
        # the tokens -- the same kind of statement `name_order_reversed` makes
        # in the Miletić parser, and it is given the same name so that the two
        # can be counted together.
        if out["surname"] or out["given_name"]:
            flags.append("name_order_reversed")

    # The Slovene hyphen holds without the repairs; the two Serbian books that
    # print the same thing (193, 44) depend on the "nicknames" repair.
    hyphen = grammar.nom_de_guerre_hyphen and (
        _repair("nicknames") or grammar is _SLOVENE)
    if hyphen and out.get("given_name"):
        given = str(out["given_name"])
        if "-" in given:
            first, _, second = given.partition("-")
            # Both halves have to be words for the hyphen to be a join at all.
            # A trailing hyphen is the compositor breaking the line, and the
            # rest of the name is on the line beneath, where the segmenter has
            # already put it or has not.
            whole = bool(first.strip() and second.strip())
            # And the first must be a name and not a title: roster 193 prints
            # ``Др-Ернесто``.  No given name in these books is shorter than
            # three letters -- ``Иво-Иван``, ``Вук-Осман`` are the shortest.
            if whole and _repair("nicknames"):
                whole = sum(1 for ch in first if ch.isalpha()) >= 3
            if whole and not out.get("nickname"):
                out["given_name"] = first.strip()
                out["nickname"] = second.strip()
                flags.append("nom_de_guerre_split")

    out["flags"] = flags
    return out


#: A nickname the book sets in guillemets, ``JOSIP BAKOVIĆ Nikolin »Jole«``,
#: ``Alačević Antun »Tunjo«``.  Both marks are required: roster 193's scan reads
#: the letter љ as a single ``»`` inside a word (``Мил»ан``), and a mark that
#: opens nothing is not a quotation.
_QUOTED = re.compile(r"\s*»([^«»]+)«\s*")


def _quoted_nickname(name_raw: str) -> Tuple[str, Optional[str]]:
    """Take a nickname in guillemets out of the name.

    >>> _quoted_nickname("JOSIP BAKOVIĆ Nikolin »Jole«")
    ('JOSIP BAKOVIĆ Nikolin', 'Jole')
    >>> _quoted_nickname("Бубало Мил»анов Милоња")
    ('Бубало Мил»анов Милоња', None)
    """
    found = _QUOTED.search(name_raw)
    if found is None or not found.group(1).strip()[:1].isupper():
        return name_raw, None
    rest = (name_raw[:found.start()] + " " + name_raw[found.end():]).strip()
    return rest, found.group(1).strip()


def _bracketed_parents(name_raw: str) -> Tuple[str, Optional[str]]:
    """The father out of a bracket that names both parents.

    The bracket is left holding the father alone, which is the one shape
    :func:`linkkit.tables.split_name` already reads as a patronymic -- so the
    shared rule still decides where it goes, and only the mother is set aside.

    >>> _bracketed_parents("PERIĆ MATO (Tomo i Kata)")
    ('PERIĆ MATO (Tomo)', 'Tomo')
    >>> _bracketed_parents("PERIĆ MATO (Tomo)")
    ('PERIĆ MATO (Tomo)', None)
    """
    found = _PARENTS_BRACKET.search(name_raw)
    if found is None:
        return name_raw, None
    return (name_raw[:found.start()] + "(" + found.group(1) + ")"
            + name_raw[found.end():]), found.group(1)


def _possessive_father(name_raw: str) -> Tuple[str, Optional[str]]:
    """The father as roster 803 prints him: a possessive after the name.

    803 sets the given name and the surname in capitals and then, in title
    case, the father's name made into an adjective -- ``PAVE TOMIČIĆ
    Nikolin``, Pave Tomičić, Nikola's.  Read as a Miletić cell, the adjective
    was the given name, the given name the surname and the surname the father:
    ``Nikolin`` came out as this man's surname.  What the book sets in the
    other case is not part of the name, which is the same typographic test
    :func:`_case_class` makes elsewhere; the adjective is kept exactly as
    printed, and making ``Nikolin`` into ``Nikola`` is left downstream with the
    genitives.

    >>> _possessive_father("PAVE TOMIČIĆ Nikolin")
    ('PAVE TOMIČIĆ', 'Nikolin')
    >>> _possessive_father("ANTE BILIĆ")
    ('ANTE BILIĆ', None)
    """
    tokens = name_raw.split()
    if len(tokens) < 3:
        return name_raw, None
    name_case = _case_class(tokens[0])
    if name_case != "caps" or _case_class(tokens[1]) != "caps":
        return name_raw, None
    tail = tokens[2:]
    if not all(_case_class(t) == "title" for t in tail) or len(tail) != 1:
        return name_raw, None
    return " ".join(tokens[:2]), tail[0]


def _no_patronymic_nickname(name_raw: str) -> Tuple[str, Optional[str]]:
    """What follows the given name in a book that prints no patronymic.

    Declared for roster 382 by :attr:`Grammar.no_patronymic`.  A bracket is an
    alias -- ``Pfeifer Lujza (Đurić Borka)``, ``Pantić (Pantović) Ljubiša`` --
    and a third name-shaped word is a nickname, ``Kosić Filip Fića``.  An
    initial is still the father's initial, and is left where it is.

    >>> _no_patronymic_nickname("Kosić Filip Fića")
    ('Kosić Filip', 'Fića')
    >>> _no_patronymic_nickname("Pfeifer Lujza (Đurić Borka)")
    ('Pfeifer Lujza', 'Đurić Borka')
    >>> _no_patronymic_nickname("Mitić Vladimir")
    ('Mitić Vladimir', None)
    """
    aliases: List[str] = []
    bracket = re.search(r"\s*\(([^()]+)\)\s*", name_raw)
    if bracket is not None:
        aliases.append(bracket.group(1).strip())
        name_raw = (name_raw[:bracket.start()] + " "
                    + name_raw[bracket.end():]).strip()
    kept: List[str] = []
    seen = 0
    for token in name_raw.split():
        initial = len(token.strip(".")) == 1 and token.endswith(".")
        if not initial:
            seen += 1
        if seen > 2 and not initial:
            aliases.append(token)
        else:
            kept.append(token)
    return " ".join(kept), (" ".join(aliases) if aliases else None)


def parse_entry(entry: Dict[str, object], roster: R.Roster,
                layout: Optional[E.Layout], grammar: Grammar,
                year_first_book: bool = False) -> Row:
    """Turn one segmented entry into a :class:`Row`.

    ``year_first_book`` is :func:`year_first` answered over the whole roster,
    which is the one thing about an entry that its neighbors decide.
    """
    printed = str(entry.get("text", ""))
    repairs: List[str] = []
    # The text the fields are read from.  ``row_raw`` below keeps ``printed``.
    text = printed
    if _repair("letterspacing") and _letterspaced(printed):
        joined = despace_letterspacing(printed)
        if joined != " ".join(printed.split()):
            text = joined
            repairs.append("letterspacing_joined")
    head = head_of(text, layout, grammar)
    name_raw = str(head["name_raw"])
    parts = split_name(name_raw, grammar) if name_raw else {
        "surname": None, "given_name": None, "father_name": None,
        "father_initial": None, "nickname": None, "flags": ["name_not_found"]}

    # Read off what the entry says once the name has been taken from the front
    # of it.  ``head_of`` returns that remainder rather than its being sliced
    # off ``text`` here, because the two would disagree wherever the name was
    # repaired: a joined line break makes the name one character shorter than
    # the characters it was read from.
    rest = str(head["rest"])
    if _repair("truncated_year") and year_first_book:
        rest, shortened = restore_truncated_year(rest)
        if shortened:
            repairs.append("birth_year_truncated")
    if _repair("dagger") and grammar.dagger:
        rest, restored = restore_daggers(rest)
        if restored:
            repairs.append("dagger_restored")

    year, how = birth_year(rest)
    printed_place, comparable_place, place_how, guarded = birth_place(rest,
                                                                     verdict=True)
    if guarded:
        repairs.append({"cleared": "birth_place_was_a_sentence",
                        "salvaged": "birth_place_cut_from_a_sentence",
                        "prefix": "birth_place_prefix_stripped"}[guarded])
    printed_mun, comparable_mun, _ = municipality(rest)
    nation, _ = nationality(rest)
    grade, _ = rank(rest)
    end, _ = fate(rest)
    died, died_how = death_year(rest, how)
    printed_death, comparable_death = death_place(rest, how)
    formation = unit(rest)

    # The father, where the book prints him outside the name.  Only where the
    # name gave none -- the name is the nearer statement -- except in the one
    # book that prints no patronymic in the name at all, where a middle word
    # the shared rule took for a father is a second given name and goes back.
    if _repair("parents"):
        clause_father = parents_clause(rest) if grammar.parents_clause else None
        if clause_father:
            held = str(parts.get("father_name") or "")
            given = str(parts.get("given_name") or "")
            # Only a whole name goes back: ``DEMIROVIĆ MEHMED ALIJA`` is Mehmed
            # Alija.  What the scan shattered -- ``VIĆ`` off the end of a
            # surname, ``ES`` of ``ES AD`` -- is not a name, and prefixing it
            # to the given name would spoil the one field that was right.
            whole = (len(held.split()) == 1
                     and sum(1 for ch in held if ch.isalpha()) >= 4
                     and _case_class(held) == _case_class(given))
            parts = dict(parts, father_name=clause_father)
            if whole:
                parts["given_name"] = held + " " + given
            repairs.append("father_from_parents")
        elif grammar.given_name_first and not parts.get("father_name"):
            late = _LATE_FATHER.match(rest)
            if late is not None:
                parts = dict(parts, father_name=late.group(1).strip(".,;"))
                repairs.append("father_from_parents")

    # A nationality standing where the place should be: ``rođen 1924, Srbin,
    # u NOB``.  Moved to the nationality where that is empty, and cleared from
    # the place either way.  Never after a preposition -- ``rođen 1920. u
    # Rusu`` is a village, and no book writes "born in Serbian".
    if _repair("ethnonym"):
        if printed_place and place_how != "prep":
            ethnic = _ethnonym(printed_place)
            if ethnic:
                nation = nation or ethnic
                printed_place = comparable_place = None
                printed_mun = comparable_mun = None
                repairs.append("birth_place_was_nationality")
        if printed_mun:
            ethnic = _ethnonym(printed_mun)
            if ethnic:
                nation = nation or ethnic
                printed_mun = comparable_mun = None
                repairs.append("municipality_was_nationality")

    # The fate the book states, where it states a survival.  A death after the
    # war is the book saying the person lived through it; a section headed as
    # the survivors' is the book saying so of everyone in it.  Neither is let
    # overrule a death the entry dates inside the war.  The post-war year is
    # not written to a column of its own: the loader's tests pin the column
    # list, and the year stands in ``row_raw`` beside the flag that marks it.
    if _repair("postwar") and died is None:
        _, after = postwar(rest)
        section = str(entry.get("section") or "")
        if after != "none":
            end = SURVIVED
            repairs.append("survived_postwar_death")
        elif _SURVIVORS_SECTION.search(section):
            end = SURVIVED
            repairs.append("survived_by_section")
    elif (_repair("postwar") and died is not None
          and _SURVIVORS_SECTION.search(str(entry.get("section") or ""))):
        repairs.append("fate_contradicts_section")

    index = entry.get("index")
    row = Row(
        record_id=f"{roster.id}/{index}",
        roster=roster.id,
        pdf_page=entry.get("page"),
        index=index,
        section=str(entry.get("section") or ""),
        serial=head["serial"],
        surname=str(parts.get("surname") or ""),
        given_name=str(parts.get("given_name") or ""),
        father_name=str(parts.get("father_name") or ""),
        father_initial=str(parts.get("father_initial") or ""),
        nickname=str(parts.get("nickname") or ""),
        birth_year=year,
        birth_place=printed_place or "",
        birth_place_nom=comparable_place or "",
        municipality=printed_mun or "",
        municipality_nom=comparable_mun or "",
        nationality=nation or "",
        rank=grade or "",
        fate=end or "",
        death_year=died,
        death_place=printed_death or "",
        death_place_nom=comparable_death or "",
        unit=formation or "",
        name_raw=name_raw,
        row_raw=printed,
    )
    for flag in (list(head["flags"]) + list(parts.get("flags") or ())
                 + repairs):
        add_flag(row, flag)
    # A year put back together from three figures is this module's reading of
    # the page, however certain the century, and it is marked as the other
    # readings of an unlabeled year are.
    if "birth_year_truncated" in repairs and year is not None:
        add_flag(row, "birth_year_inferred")
    # A year the book labeled is evidence; a year read off the shape of the
    # entry is this module's reading of it, and the two must not arrive
    # downstream looking alike.  The distinction is the same one
    # ``sources.miletic.INFERRED_FLAGS`` draws, and it is drawn here so that a
    # linkage can be run on stated years alone and the difference measured.
    if year is not None and how not in _YEAR_STATED:
        add_flag(row, "birth_year_inferred")
    # The same distinction, about the same kind of reading.  A span or a verb
    # is the book dating the death; a bare pair of years is this module doing
    # it from the shape of the entry.
    if died is not None and died_how not in _DIED_STATED:
        add_flag(row, "death_year_inferred")
    # Putting a locative back into the nominative is a statement about the word
    # that the book did not make, so it is marked -- but only where it actually
    # changed the word, since for half the corpus the two columns differ by the
    # alphabet alone and that is a transliteration, which asserts nothing.
    if (comparable_place
            and comparable_place != namenorm.transliterate(printed_place)):
        add_flag(row, "birth_place_nominalized")
    # The same statement, about the same kind of word, marked the same way.
    if (comparable_mun
            and comparable_mun != namenorm.transliterate(printed_mun)):
        add_flag(row, "municipality_nominalized")
    # Recorded rather than dropped.  An entry the segmenter was sure enough of
    # to cut out is a person the book printed, and a name this stage could not
    # read is a defect of this stage; deleting the row would hide it, and would
    # also lose the only copy of the printed text outside the scan.
    if not row.surname or not row.given_name:
        add_flag(row, "name_incomplete")
    return row


def parse_roster(roster: R.Roster) -> List[Row]:
    """Read every entry of one roster.

    Two things are decided over the whole book before any entry is read, and
    both because an entry cannot decide them alone: whether the book prints
    the year straight after the name (:func:`year_first`, which licenses
    :func:`restore_truncated_year`), and which pages the scan holds twice
    (:func:`double_captures`), whose second reading is then dropped.
    """
    layout = layouts.LAYOUTS.get(roster.id)
    grammar = grammar_for(roster)
    path = segment.entries_path(roster.id)
    entries: List[Dict[str, object]] = []
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                entries.append(json.loads(line))
    first = False
    if _repair("truncated_year"):
        rests = [str(head_of(str(e.get("text", "")), layout, grammar)["rest"])
                 for e in entries]
        dated = [r for r in rests if _YEAR.search(r)]
        first = year_first(dated)
    rows = [parse_entry(e, roster, layout, grammar, first) for e in entries]
    DROPPED[roster.id] = 0
    if _repair("double_capture"):
        rows, dropped = drop_double_captures(rows, roster)
        DROPPED[roster.id] = len(dropped)
    return rows


#: How many entries each roster's last parse dropped as second captures of a
#: page, for the driver's report.  Nothing else reads it.
DROPPED: Dict[str, int] = {}


# ------------------------------------------------------- the page read twice
#
# Some of these scans hold a page twice.  Three shapes, all visible in the page
# numbers once looked for: a two-page spread scanned again straight after
# itself (1pb 174-175 as 176-177, 69_14 103 as 105, bs 359-360 as 361-362); a
# part file whose last page is the next part's first (44, at four joins); and
# one whole part that repeats the tail of the one before (112's fifth part, the
# five pages of its "Chetnik outlaw groups" section, which its fourth part also
# carries).  Read as printed, each person on such a page is two people.
#
# WHAT IS PROVED AND WHAT IS DROPPED ARE KEPT APART.  A page is shown to be a
# second capture of an earlier one by its NAMED entries: at least three, and at
# least half of them matching an entry of the earlier page to within the
# scanner's noise.  The corpus is bimodal on that share -- every such pair
# scores 50-100%, every pair of pages that merely share a few people (788's two
# periods, 813's roster and its list of the fallen) scores 20% or less, and
# nothing falls between.  Unnamed entries are no evidence at all: roster 112
# prints forty-one ``Н. Н. заробљеног партизана стрељали Немци у Крчагову``
# over three consecutive pages, word for word, and they are forty-one men.
#
# What is DROPPED is narrower than what is proved: only an entry byte for byte
# identical to one on the page it repeats.  Where the scanner read the second
# copy differently, both readings are kept -- a near-duplicate is a judgment
# about OCR noise, and the kept row is flagged so the page can be found.
#
# WHICH COPY IS KEPT.  The first, except where the two copies stand in
# different part files and so in different sections: there the part is where
# the book's own section begins (the znaci.org split falls on the headings),
# so the copy in the later part is kept and the earlier dropped.  Measured on
# 112, whose compiler prints a table of how many victims each section holds:
# the Chetnik section read 1,088 against his 1,052 with its pages counted
# twice, and reads 1,038 with the fifty second readings gone -- forty from the
# repeated part, ten from a spread (162-163 as 164-165) inside the section.
# The outlaw-groups section keeps its 40 against his 39.

#: A page is a second capture where this share of its named entries match.
_REPEAT_SHARE = 0.5
#: ... and at least this many do.
_REPEAT_MIN = 3
#: Two readings of one entry agree to this ratio, spaces ignored.
_SAME_READING = 0.9


def _named(row: Row) -> bool:
    """Is this entry a named person, and so evidence about its page?"""
    return (len(row.surname.strip(".")) > 1 and len(row.given_name.strip(".")) > 1
            and not re.match(r"^\s*[NН]\.\s*[NН]", row.row_raw))


def _squeezed(text: str) -> str:
    return re.sub(r"\s+", "", text)


def repeated_pages(rows: List[Row]) -> Dict[int, int]:
    """Which pages repeat an earlier page: ``{later: earlier}``.

    Candidates are the pairs that share at least one byte-identical entry;
    each is then proved or not on its named entries, as set out above.
    """
    import difflib

    pages: Dict[int, List[Row]] = {}
    for row in rows:
        pages.setdefault(int(row.pdf_page or 0), []).append(row)
    first_seen: Dict[str, int] = {}
    candidates = set()
    for row in rows:
        page = int(row.pdf_page or 0)
        seen = first_seen.setdefault(row.row_raw, page)
        if seen != page:
            candidates.add((seen, page))
    repeats: Dict[int, int] = {}
    for earlier, later in sorted(candidates):
        if later in repeats:
            continue
        before = [_squeezed(r.row_raw) for r in pages[earlier] if _named(r)]
        after = [_squeezed(r.row_raw) for r in pages[later] if _named(r)]
        if len(after) < _REPEAT_MIN:
            continue
        near = sum(1 for s in after if any(
            s == t or difflib.SequenceMatcher(None, s, t).ratio() >= _SAME_READING
            for t in before))
        if near >= _REPEAT_MIN and near / len(after) >= _REPEAT_SHARE:
            repeats[later] = earlier
    return repeats


def drop_double_captures(rows: List[Row], roster: R.Roster
                         ) -> Tuple[List[Row], List[Row]]:
    """Drop the second reading of each entry on a page the scan holds twice.

    Returns the rows kept and the rows dropped.  See the note above for what
    is proved, what is dropped and which copy is kept.
    """
    repeats = repeated_pages(rows)
    if not repeats:
        return rows, []
    part_of = _part_of_page(roster)
    pages: Dict[int, List[Row]] = {}
    for row in rows:
        pages.setdefault(int(row.pdf_page or 0), []).append(row)
    dropped_ids = set()
    kept_flags = set()
    for later, earlier in repeats.items():
        # Which of the two copies goes.  The later, unless the two stand in
        # different parts, when the earlier does.
        if part_of.get(later) != part_of.get(earlier):
            losing, winning = earlier, later
        else:
            losing, winning = later, earlier
        pool: Dict[str, List[Row]] = {}
        for row in pages[winning]:
            pool.setdefault(row.row_raw, []).append(row)
        for row in pages[losing]:
            twins = pool.get(row.row_raw)
            if twins:
                twin = twins.pop(0)
                dropped_ids.add(id(row))
                kept_flags.add(id(twin))
    kept, dropped = [], []
    for row in rows:
        if id(row) in dropped_ids:
            dropped.append(row)
            continue
        if id(row) in kept_flags:
            add_flag(row, "page_captured_twice")
        kept.append(row)
    return kept, dropped


def _part_of_page(roster: R.Roster) -> Dict[int, str]:
    """The part file each global page came from, from the extraction's map."""
    path = os.path.join(R.BUILD, "znaci", "text", f"{roster.id}.pagemap.json")
    try:
        with open(path, encoding="utf-8") as handle:
            parts = json.load(handle).get("parts") or []
    except (OSError, ValueError):
        return {}
    out: Dict[int, str] = {}
    for part in parts:
        for page in range(int(part["first_page"]), int(part["last_page"]) + 1):
            out[page] = str(part.get("filename", ""))
    return out


def write_rows(roster_id: str, rows: List[Row]) -> str:
    """Write one roster's rows, and return the path written."""
    os.makedirs(PERSON_DIR, exist_ok=True)
    path = persons_path(roster_id)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow(asdict(row))
    return path
