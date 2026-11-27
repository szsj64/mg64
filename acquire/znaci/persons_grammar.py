# -*- coding: utf-8 -*-
"""Stage 4 of the znaci.org reader: the per-book grammars.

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


# ---------------------------------------------------------- the per-book part


@dataclass(frozen=True)
class Grammar:
    """What a book does that the shared rule cannot work out.

    Everything else -- which token is the surname, which is the patronymic,
    where an initial stands -- is decided by :func:`linkkit.tables.split_name`
    from the shape of the tokens, and is the same in all forty-four books.
    Four of these fields are about the name; the dagger, the parents' clause,
    and the missing patronymic are each declared for the book that forces it.
    """

    #: The book prints the given name before the surname.  One book does.
    given_name_first: bool = False

    #: A hyphen inside the given name introduces a nom de guerre or a nickname
    #: rather than joining a double name.  True for the Slovene rosters and for
    #: two Serbian books that print the same thing, 193 (``Спасоје-Пајо``) and
    #: 44 (``АЛЕКСАНДАР-АЦО``).  Roster 44's hyphens are not line breaks in
    #: long names: :func:`_join_line_breaks` rejoins the broken ones first, and
    #: all 105 hyphens left in 44's given names were read one by one and every
    #: one is a given name and a nickname -- ``МИЛАН-СВИЛЕНИ``,
    #: ``НАДЕЖДА-НАДА``, ``РАДОЈЕ-РОКАЦ``.  Not one is a word cut in half.
    nom_de_guerre_hyphen: bool = False

    #: The book marks a death with a dagger, which the scanner reads as ``t``,
    #: ``f``, ``+``, ``j``, ``|``, a figure ``1`` or a second asterisk.  True
    #: for the Slovene volumes, keyed on the script as the nom de guerre is.
    #: See :func:`restore_daggers`.
    dagger: bool = False

    #: The book prints the father in a clause of the entry's own -- ``sin
    #: Mehmeda i Hajre``, ``kći pok. Alije`` -- and not in the name.  One book
    #: does: 446.  See :func:`parents_clause`.
    parents_clause: bool = False

    #: The book prints no patronymic at all, so a name-shaped token after the
    #: given name is a nickname and not a father.  One book: 382.
    no_patronymic: bool = False

    #: How many tokens the name may occupy, where the entry is a table row and
    #: the answer is positional.  Zero means the entry is a sentence and the
    #: name ends where :func:`head_of` says it ends.
    #:
    #: Only the tabular books need it, and they need it because the column
    #: after the name is a place: roster 835 sets ``ANIČIĆ STJEPAN Čakanac
    #: 14. VI 1944. Horvati``, in which *Čakanac* is a village, is perfectly
    #: name-shaped, and is otherwise read as the given name of a man whose real
    #: given name is then read as his father's.
    name_tokens: int = 0

    #: The book closes the *surname* with a comma -- ``HADŽIĆ, ALIJA AGA`` --
    #: and runs the biography on after the name in the same sentence.
    #:
    #: Two things follow, and they have to be declared together because each is
    #: what makes the other safe.  The comma can no longer end the name, since
    #: it stands inside it; and something else must therefore say where the name
    #: ends, which is :func:`_head_before_the_biography`.  The comma is then
    #: taken out before :func:`linkkit.tables.split_name` sees the cell, because
    #: in Miletić's books -- which is what that function was written from -- a
    #: comma introduces the *father*, so ``HADŽIĆ, ALIJA`` read unchanged makes
    #: Alija this man's father rather than the man himself.
    #:
    #: One book does. Roster 144 was reading 15 of its 1,454 entries as a
    #: complete name before this was declared, because the comma cut every one
    #: of them down to the surname alone.
    surname_comma: bool = False

    #: Why this book needs what it declares.  Printed by the report.
    notes: str = ""


#: The default: a sentence, a surname first, a hyphen that joins.
_SENTENCE = Grammar()

#: The Slovene brigade rosters, keyed on the script the registry records.
_SLOVENE = Grammar(
    nom_de_guerre_hyphen=True,
    dagger=True,
    notes="Slovene partisan rosters print the nom de guerre after a hyphen; "
          "1,147 of roster 788's 5,241 entries carry one. They mark a death "
          "with a dagger, which the scan reads as t, f or + (1,963 entries of "
          "787 and 788).",
)

#: Books that need something said about them by name.
GRAMMARS: Dict[str, Grammar] = {
    "803": Grammar(
        given_name_first=True,
        notes="Imotska krajina prints 'ANTE BILIĆ pok. Petra' -- given name, "
              "surname, then the father introduced by pok. (pokojni, 'the "
              "late'). It is the only one of the forty-four set this way: "
              "measured against the independent extraction's parse of the same file, 559 "
              "of its 940 entries come out with the two fields exchanged and "
              "not one comes out in agreement, while every other roster is the "
              "other way round.",
    ),
    "835": Grammar(
        name_tokens=2,
        notes="Turopolje-Posavina prints a table -- name, home village, date, "
              "place of death, unit -- with nothing but spaces between the "
              "columns, so the village that follows the name reads as a given "
              "name. The book prints no patronymic at all, so two tokens is "
              "the whole of its name.",
    ),
    "144": Grammar(
        surname_comma=True,
        notes="Tuzla prints 'HADŽIĆ, ALIJA AGA (Salih i Fata) Rođen je "
              "1910...' -- surname, comma, given name, bracketed parents, then "
              "the biography, all in one sentence. It is the only one of the "
              "forty-four that punctuates the name this way, and it is also "
              "bound from two lists set in different cases: the fighters in "
              "capitals over pages 8-292 and the victims of the terror in title "
              "case over pages 293-361. Cutting at the comma read 15 of its "
              "1,454 entries as a complete name; stopping the name where the "
              "book stops it reads 1,424. The 30 that still come out "
              "surname-only are 11 double surnames written with spaces round "
              "the hyphen, 11 names carrying an academic title inside them "
              "('NIKOLIĆ, dr. VOJISLAV') and 8 whose OCR has shattered the "
              "letters. All 30 fail as an absence, which is the way round this "
              "package fails.",
    ),
    "193": Grammar(
        nom_de_guerre_hyphen=True,
        notes="Montenegro's register of the fallen prints the name a man "
              "went by after a hyphen in the given name, 'Радуловић Лукин "
              "Спасоје-Пајо': 357 entries. The hyphen is not a line break -- "
              "both halves are whole names -- and it is not a double name.",
    ),
    "44": Grammar(
        nom_de_guerre_hyphen=True,
        notes="Banjica's victims from Čačak print the nickname after a hyphen, "
              "'САВКОВИЋ Душана АЛЕКСАНДАР-АЦО': all 105 hyphenated given names, "
              "read one by one.",
    ),
    "382": Grammar(
        no_patronymic=True,
        notes="Prints no patronymic anywhere: of its 382 three-word names the "
              "middle word is a nominative given name (Stefanija, Mileva, "
              "Dimitrije) and the last a nickname (Stefa, Magarac, Švaba); the "
              "independent extraction's parse finds a father for 4 of 1,196, all "
              "initials. Read by the shared rule the nickname became the given "
              "name and the given name the father.",
    ),
    "446": Grammar(
        parents_clause=True,
        notes="The Sarajevo deportation list prints the parents as a clause of "
              "their own after the birth place, 'sin Mehmeda i Hajre r. "
              "Kovačević', 'kći pok. Alije': 432 of 517 entries. Its name "
              "carries no patronymic, so a middle word there is a second given "
              "name, 'DEMIROVIĆ MEHMED ALIJA ... sin Smaila'.",
    ),
}


def grammar_for(roster: R.Roster) -> Grammar:
    """The grammar in force for a roster.

    A book named in :data:`GRAMMARS` gets what it declares; a Slovene one gets
    the nom de guerre rule; everything else gets the default.  The order is
    what it is because a named book is a statement about that book, while the
    script rule is a statement about a family of them, and the particular must
    be able to override the general.
    """
    if roster.id in GRAMMARS:
        return GRAMMARS[roster.id]
    if roster.script == "slovene":
        return _SLOVENE
    return _SENTENCE
