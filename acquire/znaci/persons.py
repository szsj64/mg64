#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stage 4 -- read a person out of each segmented entry, one field at a time.

    python3 -m acquire.znaci.persons              # every segmented roster
    python3 -m acquire.znaci.persons -r 767 -v    # and print the first rows

Writes, per roster:
    build/znaci/persons/<id>.csv    one row per entry, in printed order

WHAT THIS STAGE IS FOR
----------------------
:mod:`acquire.znaci.segment` cuts each book into entries and stops there: an
entry is one person's text and the page it was printed on, and nothing about
its contents has been read.  This stage reads the fields out of that text --
and reads them **one at a time**, each added only after it has been measured
against an independent parse of the same scans with the rule switched on and
off, per book.  The name came first, then the year of birth, then the place of
birth, then the municipality, then the nationality, the rank, the fate, the
year of death, the place of death and the unit; each is a separate function that
can be re-measured without re-running anything else.

The order is not arbitrary.  A name is the one field every one of these
forty-four books prints, it is the field the linkage blocks on, and it is the
field whose errors are silent -- a birth year read into the wrong column is
visibly absurd, while a patronymic read as a given name is a plausible person
who never existed.  After it, each field is read from the position the field
before it settled rather than searched for: the place stands behind the year,
the municipality behind the place.  That is what lets one rule serve books
punctuated quite differently, and it bounds the failure exactly -- a book that
states no year states no place here, and none of them guesses.

Three fields break that chain, and on one license between them: each states its
value as a **closed vocabulary**, so a rule looking in the wrong part of an
entry finds nothing rather than inventing.  The nationality is one --
:func:`linkkit.tables.read_nationality` holds some forty forms of it -- the
rank is another, and the fate, which these books state as a verb, is the third.
That license is what lets those three be scanned for over the whole entry, and
it is why they survive in books that state no year at all.  It is also the
reason two fields are **not** read here.  The occupation has no such vocabulary
-- ``tables.looks_like_occupation`` is a documented catch-all -- and, asked
where it stands, this corpus answers cells one through seven with no mode: no
vocabulary and no position, so nothing is asserted.  The unit was refused there
too, on the finding that it stands in the section headings rather than in the
entries -- and that refusal has since been **overturned**, because the finding
was measured wrongly.  Both are argued where they were measured, above
:data:`_FATE_VERBS`, and the correction above :data:`_UNIT_WORDS`.

The year of death then returns to the chain, and shows why it is kept.  It is
read off a position already settled -- the second year of a span, the second of
an unlabeled pair, or the year standing after the verb that says the person
died -- and where nothing settles one, nothing is read.  The alternative was
measured: scanning for the last war year in the entry reaches 78.3% of them at
97.14% agreement, which looks better than the 47.9% the anchored rules reach,
and is not.  Ablated to the entries it alone reaches, the scan agrees 78.06%,
because it reads the year a man *joined* the movement as the year he died.  The
argument is set out above :data:`_DIED_EARLIEST`.

The place of death is read last, off that year, and it is the field where the
chain is enforced most strictly of all -- because it is the field the project's
central question rests on, and a wrong value here is this module putting a
named person in a place their book never put them.  Only the cell standing
behind a span or a pair is read: 11.6% of entries, agreeing 95.78%, with 1.79%
naming a place different from ja's rather than an abbreviation ja expanded or
an inflection this project's normalizer did not undo.  Four wider rules were
built, measured and refused, the widest of them reaching nearly three times as
far -- the fate verb's clause at 75.08% on its own reach, adjacency at 64.71%,
the fate-read year as an anchor at 49.54%, and a preposition behind the year at
53.28%.  Each is set out with its numbers above :data:`_DIED_ANCHORS`.

The unit comes last, and it is here at all because a refusal was re-examined and
did not survive.  The independent parse **normalizes** the unit -- where the book
prints ``I bataljon`` it records ``I`` -- so the original test, which asked
whether that gold was a cell of ours, was bound to answer no and did.  Asked
instead whether the gold is recoverable from a cell, one book answers 98.6% and
three answer 0%.  Both halves are kept: a cell that is an ordinal followed by a
unit noun and nothing else is read, 10,329 entries agreeing 99.93%, and where the
unit stands only in a heading it is still the segmenter's and is not invented.
The correction, and the two fabrications that forced the rule's guards, are set
out above :data:`_UNIT_WORDS`.

WHAT IS SHARED AND WHAT IS PER BOOK
-----------------------------------
Almost all of it is shared, and that is the finding rather than the design.
These books were compiled independently over forty years in three alphabets,
and they nonetheless set a name the same way: the surname, then the father's
name or its initial, then the given name, closed by a comma or by the first
word of the description that follows.  :func:`linkkit.tables.split_name`
already reads exactly that form -- it was written for Miletić's rosters, which
are a different corpus in a different genre -- and it is used here unchanged
rather than reimplemented.  What this module adds is the part that is genuinely
about these books: where in the entry the name ends.

Three things the shared rule cannot know are declared per book, and only three:

* **The nom de guerre.**  The Slovene brigade rosters print it after a hyphen,
  ``Arko Jože-Ciril``, and it is not part of the given name.  This is keyed on
  :attr:`Roster.script` being ``slovene`` -- a fact already in the registry --
  and not on a list of roster ids, because it is a convention of those books'
  compilers and not a property of nine particular files.
* **The one book that prints the given name first.**  Roster 803 sets
  ``ANTE BILIĆ pok. Petra``.  It is the only one of the forty-four that does,
  which is why it is a named exception rather than a vote.
* **The books whose entries are table rows rather than sentences.**  There the
  name occupies a fixed number of columns and what follows it is a place, which
  is name-shaped and would otherwise be read as a given name.

Five more are declared, each for a book that forces it and each measured: roster 144 closes the surname with a
comma; 193 and 44 print a nickname after a hyphen as the Slovene books print a
nom de guerre; 382 prints no patronymic at all; 446 prints the parents in a
clause of their own; and the Slovene books mark a death with a dagger.  They
are fields of :class:`Grammar`, argued where they are declared.

WHAT IS NOT DONE HERE, AND WHY
------------------------------
No OCR error is corrected.  The independent extraction's parse of roster 206_3
prints ``ANIČIĆ`` where the scan reads ``АНИЧИЕ``: the recognizer took Ћ for Е,
and the correction is right.  It is nonetheless not made here, because it is
keyed on a particular misreading of a particular scan, and a rule of that kind
stops being right the moment the book is re-scanned -- silently, and in the
direction of asserting names that are not on the page.  The cost is real and is
measured: agreement with the independent extraction's names falls to 14% on that roster
while the entry texts agree almost exactly.  What is published is what the page
says, and the disagreement is left visible.

THE REPAIRS
-----------
Ten defects are repaired together, and one more
that the first of them exposed.  Each is named in :data:`REPAIRS` so that it
can be switched off, and each is measured alone and removed from the full set.  None of
them corrects an OCR error by a lookup keyed on a misreading, and none
overwrites the page: ``row_raw`` is the entry as the segmenter cut it, and the
repairs act on a second string, the text the fields are read from.

* letterspacing is rejoined (``r o đ e n`` -> ``rođen``), with
  :func:`linkkit.ocr.despace`, in the 16,061 rows that carry it;
* a stop that abbreviates part of a place (``u s. Orlovci``, ``u D. Lapcu``)
  does not end the place;
* the Slovene lists of the fallen print the place before the span of a life;
* the father printed in a parents' clause or bracket is read, as printed;
* a nickname the book marks is taken out of the given name and the father;
* a page the scan holds twice is read once;
* a nationality standing in a place column is moved to the nationality;
* a death after 1945, or a section headed as the survivors', is a survival;
* the dagger the scanner read as a letter is read as a dagger;
* a year whose leading ``1`` the scanner dropped is restored where the book
  puts its years;
* and ``NOB`` glued to its preposition (``УНОБ``) labels the year after it.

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

# The stage's parts live in sibling modules and are re-exported here, so every
# import of acquire.znaci.persons -- including the private names the tests
# reach for -- works.
from acquire.znaci.persons_row import (  # noqa: F401  re-exported
    FIELDS,
    PERSON_DIR,
    REPAIRS,
    Row,
    _repair,
    add_flag,
    persons_path,
)
from acquire.znaci.persons_names import (  # noqa: F401  re-exported
    _BIOGRAPHY_OPENS,
    _CLOSES_A_BRACKET,
    _NAME_ENDS,
    _NAME_WORD,
    _OPENS_A_BRACKET,
    _PARENTS_BRACKET,
    _case_class,
    _head_before_the_biography,
    _join_line_breaks,
    _keep_parents_whole,
    _name_goes_on,
    _opens_a_name,
    head_of,
)
from acquire.znaci.persons_fields import (  # noqa: F401  re-exported
    _AT_DEATH,
    _BIRTH_STAR,
    _BORN_ABBR,
    _BORN_YEAR,
    _BRACKETED_PLACE,
    _DAGGER_BEFORE,
    _DAGGER_YEAR,
    _DEATH_MARK,
    _DETACHED_STOP,
    _DIED_ANCHORS,
    _DIED_EARLIEST,
    _DIED_LATEST,
    _DIED_STATED,
    _EARLIEST,
    _FATE_COMPLEMENT,
    _FATE_RE,
    _FATE_SPLIT,
    _FATE_VERBS,
    _HYPHENED_INITIAL,
    _JOIN_MIN_HEAD,
    _LABELED,
    _LABELED_GLUED,
    _LATEST_ANY,
    _LATEST_PLAIN,
    _LIFE_RANGE,
    _MUN_BRACKET,
    _MUN_DASH,
    _MUN_DISTRICT,
    _MUN_LINKERS,
    _MUN_NEAR,
    _NATION_CELL,
    _NEAR,
    _PLACE_ABBREVIATIONS,
    _PLACE_ENDS,
    _PLACE_ENDS_CLAUSE,
    _PLACE_PREP,
    _RANK_COMMAND,
    _RANK_COMMAND_RE,
    _RANK_GENERIC,
    _RANK_GENERIC_RE,
    _RANK_GENITIVE,
    _RANK_GENITIVE_RE,
    _RANK_MODIFIER,
    _RANK_MODIFIER_RE,
    _RANK_PLAIN,
    _RANK_PLAIN_RE,
    _RANK_UNIT,
    _RANK_UNIT_RE,
    _SENTENCE_WORDS,
    _TRAILING_BRACKET,
    _TRAILING_FRAGMENT,
    _UNIT_RE,
    _UNIT_SPLIT,
    _UNIT_WORDS,
    _VILLAGE_WORD,
    _WORD_AFTER_STOP,
    _WORD_BEFORE_STOP,
    _YEAR,
    _YEAR_STATED,
    _abbreviates_a_place,
    _after_a_dagger,
    _all_place_shaped,
    _comparable_word,
    _cut_before_the_next_sentence,
    _labeled,
    _opens_a_place,
    _place_before_the_span,
    _place_stop,
    _rank_phrase,
    _rank_stems,
    _read_fate,
    _read_place,
    _read_year,
    _refuse_a_sentence,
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
from acquire.znaci.persons_text import (  # noqa: F401  re-exported
    SURVIVED,
    _AFTER_THE_WAR,
    _CLAUSE_ENDS,
    _DAGGER_ALONE,
    _DAGGER_FIGURE,
    _DAGGER_FIRST,
    _DAGGER_WELDED,
    _ETHNONYMS_BEYOND_TABLES,
    _LATE_FATHER,
    _LETTER_AND_COMMA,
    _ONE_LETTER_WORDS,
    _PARENTS_CLAUSE,
    _POSTWAR_LATEST,
    _SPACED_RUN,
    _SURVIVORS_SECTION,
    _TRUNCATED_YEAR,
    _YEAR_FIRST_SHARE,
    _ethnonym,
    _letterspaced,
    _words_of,
    despace_letterspacing,
    parents_clause,
    postwar,
    restore_daggers,
    restore_truncated_year,
    year_first,
)
from acquire.znaci.persons_grammar import (  # noqa: F401  re-exported
    GRAMMARS,
    Grammar,
    _SENTENCE,
    _SLOVENE,
    grammar_for,
)
from acquire.znaci.persons_entry import (  # noqa: F401  re-exported
    DROPPED,
    _QUOTED,
    _REPEAT_MIN,
    _REPEAT_SHARE,
    _SAME_READING,
    _bracketed_parents,
    _named,
    _no_patronymic_nickname,
    _part_of_page,
    _possessive_father,
    _quoted_nickname,
    _squeezed,
    drop_double_captures,
    parse_entry,
    parse_roster,
    repeated_pages,
    split_name,
    write_rows,
)

from acquire.znaci import (persons_entry, persons_fields, persons_grammar,  # noqa: E402
                           persons_names, persons_row, persons_text)

#: The modules this stage is made of, lowest layer first.  A caller that reads
#: the stage's *source* (a test collecting every flag it can write) reads all
#: of them; a caller that switches a repair off sets ``persons_row.REPAIRS``,
#: where :func:`_repair` reads it.
PARTS = (persons_row, persons_names, persons_fields, persons_text,
         persons_grammar, persons_entry)


# ------------------------------------------------------------------ the driver


def _segmented() -> Iterator[R.Roster]:
    """The rosters that have been segmented, in id order.

    Two of the forty-six are deliberately not segmented -- see the "WHAT IS NOT
    REGISTERED, AND WHY" section of :mod:`acquire.znaci.layouts` -- and their
    absence here is that refusal reaching this stage, not a missing file.
    """
    for roster in R.all_rosters():
        if os.path.exists(segment.entries_path(roster.id)):
            yield roster


#: What the driver counts, one entry per field this stage reads.  A list rather
#: than a line of its own per field, because the stage gains a field per gate
#: and ten of them will not fit across a terminal written out longhand.
_REPORTED = (
    ("named", lambda r: r.surname and r.given_name),
    ("dated", lambda r: r.birth_year),
    ("placed", lambda r: r.birth_place),
    ("situated", lambda r: r.municipality),
    ("ascribed", lambda r: r.nationality),
    ("ranked", lambda r: r.rank),
    ("ended", lambda r: r.fate),
    ("died", lambda r: r.death_year),
    ("fell", lambda r: r.death_place),
    ("mustered", lambda r: r.unit),
)


def _report_line(label: str, rows: int, counts: List[int]) -> str:
    """One line of the driver's report: the roster, its size, and each field.

    >>> _report_line("TOTAL", 200, [180, 100, 0, 0, 0, 0, 0, 0, 0, 0])[:60]
    'TOTAL        200 entries     180 named ( 90.0%)     100 date'
    """
    cells = "  ".join(
        f"{count:6d} {name} ({100.0 * count / rows if rows else 0.0:5.1f}%)"
        for (name, _), count in zip(_REPORTED, counts))
    return f"{label:9s} {rows:6d} entries  {cells}"


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("-r", "--roster", action="append",
                        help="roster id; repeatable, default every segmented one")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="print the first rows of each roster")
    args = parser.parse_args(argv)

    chosen = (R.resolve(args.roster) if args.roster else list(_segmented()))
    total = 0
    running = [0] * len(_REPORTED)
    for roster in chosen:
        rows = parse_roster(roster)
        write_rows(roster.id, rows)
        counts = [sum(1 for r in rows if got(r)) for _, got in _REPORTED]
        total += len(rows)
        for i, count in enumerate(counts):
            running[i] += count
        # A roster low in one column is not necessarily a fault of this stage:
        # three of these books print no birth year anywhere, one prints only
        # the year its people died, and most print no municipality at all.  The
        # columns are here so that such a book is visible rather than assumed.
        print(_report_line(roster.id, len(rows), counts))
        if DROPPED.get(roster.id):
            print(f"{'':9s} {DROPPED[roster.id]:6d} entries dropped as the "
                  f"second capture of a page the scan holds twice")
        if args.verbose:
            for row in rows[:5]:
                print(f"    {row.name_raw!r} -> {row.surname} / "
                      f"{row.given_name} / {row.father_name} / "
                      f"{row.birth_year} / {row.birth_place} / "
                      f"{row.municipality} / {row.nationality} / "
                      f"{row.rank} / {row.fate} {row.death_year or ''} "
                      f"{row.death_place}\t"
                      f"{row.unit}")
    print(_report_line("TOTAL", total, running))
    return 0 if total else 2


if __name__ == "__main__":                                  # pragma: no cover
    sys.exit(main())
