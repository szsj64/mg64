# -*- coding: utf-8 -*-
"""The canonical person record shared by every source in this package.

Why this module exists
----------------------
The two matchers this package unifies were each written against one specific
pair of sources.  Their comparison code reached directly into the field names
of the input files -- ``person["Name"] + " " + person["Surname"]`` for the 1964
Yugoslav list, ``person["name_and_surname"]`` for the Jasenovac list -- so
adding a third source meant editing the matcher.  That is the wrong place for
that knowledge: how a source spells its columns is a property of the *source*,
not of record linkage.

Here, every source module is responsible for converting its own rows into the
one dict shape defined below, and the matcher is written once against that
shape.  Adding a source is then writing a loader, not touching the linkage
code.

The shape is a plain ``dict`` rather than a dataclass on purpose: the records
are read from and written back to JSON/CSV in bulk, and the extra attribute
lookups cost real time over the ~740,000 records the corpus contains.

Fields
------
``record_id``   stable within a source; ``"<source>/<local id>"`` by convention
``source``      short source tag, e.g. ``"jms"``, ``"mg64"``, ``"miletic"``
``surname``     family name as printed, sentinels already removed
``name``        given name(s) as printed
``name_full``   set *only* by sources that publish the name as a single string
                and cannot be split reliably.  The Jasenovac list is one: its
                ``name_and_surname`` field holds a string such as "MARKO PETROVIĆ" with no
                marking of where the given names end, and multi-part surnames
                make a positional split wrong often enough to matter.  When it
                is set, :func:`full_name` returns it unchanged rather than
                composing one, so the linkage compares what the source printed
                instead of a guess this package made.
``father_name`` patronymic / father's given name
``birth_year``  4-digit string, or ``""`` when unknown
``birth_place`` settlement of birth
``birth_municipality`` the wider unit, when the source distinguishes one
``death_year``  4-digit string, or ``""``
``death_place`` place of death as printed
``fate``        the source's own fate/status word, unaltered
``circumstances`` the source's own free-text circumstances field
``sex``         ``"M"``, ``"F"`` or ``""``
``nationality`` the source's own ethnicity/nationality field, unaltered
``alt_text``    free text in which the source records *alternative* values for
                the fields above.  On the Jasenovac list this is the ``Source:``
                column, which carries the readings of the contributing sources
                that disagree with the headline entry.  The relaxed matching
                rules search it for an alternative birth year, father name or
                birth place.  Sources without such a field supply ``""``.
``link``        a URL for the record, when the source publishes one
``extra``       dict of source-specific fields kept for the export layer only;
                the matcher never looks inside it

None of the fields is ever ``None``: the loaders write ``""``.  This is what
lets the comparison code skip per-field null checks, and it makes the exported
tables free of the three different spellings of "missing" that the sources use
between them.
"""

from __future__ import annotations

from typing import Dict, Iterable, List, Optional, Tuple

FIELDS = (
    "record_id",
    "source",
    "surname",
    "name",
    "name_full",
    "father_name",
    "birth_year",
    "birth_place",
    "birth_municipality",
    "death_year",
    "death_place",
    "fate",
    "circumstances",
    "sex",
    "nationality",
    "alt_text",
    "link",
)

#: Tokens that a source may print in place of a value.  ``9999`` is the 1964
#: list's unknown-year filler; ``*`` and ``-`` are the Jasenovac list's; the
#: rest turn up in the OCR'd document rosters.  Scrubbing happens once, at
#: load time, so that no comparison has to know about them.
NULL_TOKENS = ("9999", "----", "---", "--", "-", "*", "?", "…", "...")


def scrub(value: Optional[str], null_tokens: Iterable[str] = NULL_TOKENS) -> str:
    """Return `value` as a clean string, or "" if it only holds a sentinel.

    A sentinel is removed only when it is the *whole* value.  A hyphen inside
    "Bosanski Novi - Dvor" is part of the place name and is left alone; this is
    the difference between this function and the ``.replace("-", "")`` calls it
    replaces, which silently rewrote such names.
    """
    if value is None:
        return ""
    text = " ".join(str(value).split())
    if text in null_tokens:
        return ""
    return text


def make_record(source: str, record_id: str, **kwargs) -> Dict[str, object]:
    """Build a canonical record, scrubbing every field and filling the gaps."""
    rec: Dict[str, object] = {f: "" for f in FIELDS}
    rec["source"] = source
    rec["record_id"] = record_id
    rec["extra"] = {}
    for key, value in kwargs.items():
        if key == "extra":
            rec["extra"] = dict(value or {})
        elif key in rec:
            rec[key] = scrub(value)
        else:
            raise KeyError(f"{key!r} is not a canonical field; put it in extra=")
    return rec


def full_name(rec: Dict[str, object]) -> str:
    """The record's name as one string, for comparison.

    ``name_full`` wins when the source set it (see the module docstring).
    Otherwise the parts are composed as *given name then surname*.  Which order
    is used does not matter to the linkage as long as it is the same on both
    sides -- and the matcher can be told to sort the parts anyway -- but it
    must be fixed somewhere, and this is that place.  Given-surname is chosen
    because it is the order in which the sources that *do* publish a single
    combined string write it, so records composed here and records taken
    verbatim can be compared without either being rearranged.
    """
    combined = str(rec.get("name_full", ""))
    if combined:
        return combined
    parts = [str(rec.get("name", "")), str(rec.get("surname", ""))]
    return " ".join(p for p in parts if p)


#: A four-digit value outside this range is not a year.
#:
#: The corpus spans 1500 -- the *Hrvatski biografski leksikon* covers several
#: centuries of Croatian biography -- to 1984, so the bounds destroy no stated
#: value anywhere in the study; measured over all ten sources the range test
#: converts nothing, because every loader normalizes its own source before a
#: canonical record exists.  It is therefore a guard and not a repair, and it
#: guards against this module's own sentinel rather than against anything a
#: source printed.  That distinction is why it belongs here and not in an
#: audit: :mod:`analysis.dq_audit` reports implausible years that a source
#: really states, and must keep seeing them.
YEAR_RANGE: Tuple[int, int] = (1000, 2100)


def birth_year_int(rec: Dict[str, object]) -> int:
    """The birth year as an int, or 0 when the source does not state one.

    Anything that is not four digits, and any four-digit value outside
    :data:`YEAR_RANGE`, is read as *not stated*.  The contract this establishes
    is what :func:`linkkit.linkage._year_verdict` relies on: **0 means not
    stated, and no stated value is ever 0.**
    """
    digits = "".join(ch for ch in str(rec.get("birth_year", "")) if ch.isdigit())
    if len(digits) != 4:
        return 0
    year = int(digits)
    if not YEAR_RANGE[0] <= year <= YEAR_RANGE[1]:
        return 0
    return year


def sort_records(records: List[Dict[str, object]]) -> List[Dict[str, object]]:
    """Order records reproducibly.

    Every export in this package is sorted before it is written, so that two
    runs over the same inputs produce byte-identical files and a diff between
    two configurations shows only what the configuration changed.
    """
    return sorted(records, key=lambda r: tuple(str(r.get(f, "")) for f in FIELDS))
