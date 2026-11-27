# -*- coding: utf-8 -*-
"""Stage 4 of the znaci.org reader: the row, its repairs, and where rows are written.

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


#: Where this stage writes.  Beside the entries it reads, for the reason given
#: in :mod:`acquire.znaci.segment`: deleting one stage's output to force it to
#: run again must not delete the stage before it.
PERSON_DIR = os.path.join(R.BUILD, "znaci", "persons")


def persons_path(roster_id: str) -> str:
    return os.path.join(PERSON_DIR, f"{roster_id}.csv")


# ------------------------------------------------------------------ the row


@dataclass
class Row:
    """One person, as far as this stage reads one.

    The fields are named for :class:`linkkit.schema.Person`, which is what the
    Miletić parser produces and what :mod:`sources.miletic` converts into a
    canonical record.  Using the same names means the loader that follows can
    be written against one shape rather than two, and it means a field that
    exists on one side and not the other is visible as an absence rather than
    hidden behind a rename.
    """

    #: ``<roster>/<index>``.  Positional, and deliberately not built from the
    #: number the book prints against the entry: two of these books restart
    #: their numbering partway through, and one numbers two lists in parallel.
    record_id: str = ""
    roster: str = ""
    #: Global page of the roster, as :mod:`acquire.znaci.extract` numbers them.
    pdf_page: Optional[int] = None
    #: Index within the roster, from 1, in printed order.
    index: Optional[int] = None
    #: Which of the book's lists the entry was printed in, where it prints more
    #: than one.  Empty for the books that print one.
    section: str = ""

    #: The number the book prints against the entry, where it prints one, read
    #: off the text by the same pattern the segmenter used to find the entry.
    #: Kept because it is the only handle a reader has on the printed page, and
    #: because where it runs out of step with ``index`` something was missed.
    serial: Optional[int] = None

    surname: str = ""
    given_name: str = ""
    father_name: str = ""
    father_initial: str = ""
    #: The nom de guerre the Slovene rosters print after a hyphen, and nothing
    #: else.  It is a name the person was known by, so it is kept; it is not
    #: the name they were given, so it is not put in ``given_name``.
    nickname: str = ""
    #: The year of birth, where the entry states one or the shape of the entry
    #: settles it.  See :func:`birth_year` for which of those two it was: where
    #: the book did not label the year, the row carries ``birth_year_inferred``.
    birth_year: Optional[int] = None
    #: The settlement of birth exactly as the book printed it, in the book's own
    #: alphabet and in whatever case its sentence put it in.
    birth_place: str = ""
    #: The same settlement made comparable -- transliterated to Latin, and put
    #: back into the nominative where the book's grammar says it was oblique.
    #: The pair of columns, and which of them a consumer wants, is
    #: :mod:`linkkit.schema`'s convention and not this module's; see
    #: :func:`birth_place`.  Where the two differ by more than the alphabet the
    #: row carries ``birth_place_nominalized``.
    birth_place_nom: str = ""
    #: The larger unit the book names behind the settlement, as printed, and
    #: the same made comparable.  :mod:`linkkit.schema` carries a single
    #: ``municipality`` and no ``_nom`` beside it, because Miletić's
    #: municipalities are column values and arrive in the nominative.  These
    #: books state one construction in the genitive, so the pair is kept here
    #: for exactly the reason it is kept for the birth place -- the printed
    #: page is never overwritten by this stage's reading of it -- and a loader
    #: filling schema's single field takes ``municipality_nom``.
    municipality: str = ""
    municipality_nom: str = ""
    #: The nationality, where the entry states one in so many words.  A single
    #: column rather than a pair, unlike the two fields above: see
    #: :func:`nationality` for why the conversion applied here asserts nothing
    #: and so needs no printed form kept beside it.
    nationality: str = ""
    #: What the formation called the man, where the entry says.  One column
    #: again, and on the same ground as the nationality.  :mod:`linkkit.schema`
    #: has no field for it at all -- Miletić's camp registers record no
    #: military rank -- so a loader will carry this in ``extra``, as it already
    #: does for the serial number.
    rank: str = ""
    #: What the book says happened, as the verb it printed, reduced to one
    #: lemma per manner of death.  One column again, but on a third ground:
    #: :mod:`linkkit.schema` *does* have a ``fate`` field and the linkage does
    #: want a died/survived/unknown reading of it, but :func:`linkkit.fate.classify`
    #: already makes that reading and is tested where it lives.  Writing its
    #: answer here as well would freeze one function's output into a file it
    #: could later disagree with.
    fate: str = ""
    #: The year the book says the person died, read off a position the span,
    #: the pair, the dagger or the fate verb has already settled -- never
    #: searched for.  ``None`` where nothing settles one, and a row whose
    #: reading was the bare pair carries ``death_year_inferred``, on the same
    #: principle as ``birth_year_inferred``: what the book stated and what this
    #: module worked out must not arrive downstream looking alike.
    death_year: Optional[int] = None

    #: Where the book says the person died, as the book printed it, read out of
    #: the cell standing behind a death year the span or the pair had already
    #: settled.  Empty wherever nothing settles one, which is most of the
    #: corpus and is the intended behavior: this is the field an analysis of
    #: disagreeing death places rests on, so it is read narrowly or not at all.
    death_place: str = ""
    #: The same value made comparable -- transliterated only.  Unlike
    #: ``birth_place_nom`` it is not un-inflected, because the construction
    #: that would have put it in the locative is the one construction
    #: :func:`death_place` refuses.
    death_place_nom: str = ""

    #: The unit the book names for the person, in the book's own words --
    #: ``I bataljon``, not the ``I`` the independent parse normalizes it to.
    #: One column, as the rank is, and for the rank's reason: the qualifier is
    #: part of what the book said.  Empty wherever the entry states no unit as
    #: a field of its own, which is most of the corpus; where the unit stands
    #: only in a section heading it belongs to stage 3 and is not invented here.
    unit: str = ""

    #: The name exactly as the head of the entry printed it, before any split.
    name_raw: str = ""
    #: The whole entry, verbatim.  This is the only text in the released
    #: pipeline against which a parsed field can be checked without opening the
    #: scan, and every stage after this one depends on its being kept.
    row_raw: str = ""

    #: Comma-separated parse warnings, in the vocabulary of
    #: :data:`linkkit.schema.Person.flags`.
    flags: str = ""


FIELDS = [f.name for f in dc_fields(Row)]


#: The repairs, each named so that it can be switched off and the effect of
#: the others measured without it.  They are measured that way -- each alone
#: against a build without any, and each removed from the full set -- and
#: every one is on.  What each repairs, and the evidence it was
#: built from, is set out where it acts.
#:
#: ``letterspacing``   a run of single letters is one word (``r o đ e n``)
#: ``village_abbrev``  ``u s. Orlovci``, ``u D. Lapcu``: a stop that is not an end
#: ``span_place``      ``Rozman Jože, Dolenje Ponikve 1925--1944``
#: ``parents``         the father printed in a parents' clause or bracket
#: ``nicknames``       a nickname the book marks, out of the given name
#: ``double_capture``  a page the scan holds twice, read once
#: ``ethnonym``        ``Srbin`` in the place column is a nationality
#: ``postwar``         a death after 1945 is a survival of the war
#: ``dagger``          the dagger the scanner read as ``t``, ``f`` or ``+``
#: ``truncated_year``  ``902. Орја Лука``: the ``1`` the scanner dropped
#: ``glued_nob``       ``УНОБ- и 1942`` labels the year it stands before
#:
#: The last is not one of the ten.  It is needed because the first of them
#: exposes it: rejoining 186_2's letterspacing turns the prose after a
#: misread year into place-shaped words, which the death place would
#: otherwise read.  It is measured and reported on its own.
REPAIRS = frozenset({
    "letterspacing", "village_abbrev", "span_place", "parents", "nicknames",
    "double_capture", "ethnonym", "postwar", "dagger", "truncated_year",
    "glued_nob",
    # measured at 97.81% agreement with the independent extraction's parse
    # on 1,393 new values (the shipped death-place rule: 95.78%)
    "dagger_death_place",
    # a birth place that is a sentence ("стрељали га Немци", "borac IV bat")
    # is cleared, and a leading "godine" is taken off ("godine na Husinu");
    # measured on a build without it: 188 values
    # met the word test, and the real villages it would have taken (Borač,
    # Bila, Han Bila) are why the test keeps diacritics and no short verbs
    "place_sentence",
})


def _repair(name: str) -> bool:
    """Is the named repair in force?  A function rather than a membership test
    written out at each use, so that a test may replace :data:`REPAIRS`."""
    return name in REPAIRS


def add_flag(row: Row, flag: str) -> None:
    existing = [f for f in row.flags.split(",") if f]
    if flag not in existing:
        existing.append(flag)
    row.flags = ",".join(existing)
