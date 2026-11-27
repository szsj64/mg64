# -*- coding: utf-8 -*-
"""Nominal rosters from the znaci.org library of Yugoslav war books.

What the source is
------------------
znaci.org publishes scans of the post-war Yugoslav literature on the war.
Forty-six of its books carry a *nominal roster* -- a list of named people set
as a table, a numbered roll or a run of hanging-indented paragraphs -- and
``acquire/znaci/`` downloads, extracts, segments and parses them.  This module
is the last step: it turns that parse into the canonical record shape every
other source in the package already speaks.

The books are not one kind of thing, and the difference matters more here than
it does for any other source in the study:

``combat`` (38 books)
    the roll of a Partisan brigade, division or detachment.  Most of the people
    in it survived the war; those who did not are recorded as having fallen in
    action, in a place that is a battlefield rather than a camp.
``victim`` (4 books)
    a district or town memorial book of the people it lost, camp deaths
    included.
``mixed`` (4 books)
    a memorial volume that prints both under one cover, usually in separate
    sections.

Pooling those together into one source is a deliberate choice and not a
convenience.  They are one *parse*, made by one set of rules over one text
layer, and the thing a reader needs to be able to check is that parse.  What
distinguishes the books is carried per record -- ``extra["roster"]``,
``extra["roster_kind"]`` -- so any count can be taken over one kind alone, and
:mod:`analysis.combat_deaths` is where the distinction is actually used: a
brigade roll's statement about a death is a statement about a death *in
action*, which is a different kind of event from a death in custody and is
never silently added to one.

What it offers the linkage
--------------------------
These books were compiled by veterans' associations and municipal committees
in the 1960s--1980s, from unit records, local registers and survivors'
testimony.  They are post-war compilations, like most of the cross-reference
corpus; what makes them worth linking is that they were compiled *for a
different purpose* from either principal list -- to record who served in a
unit, or whom a district lost -- and so they were not derived from, and did not
feed, the Jasenovac Memorial Site list or the 1964 register.  Where one of them
names a person on both sides of a principal pair, it names them from outside.

They are also, after the register, the densest source in the corpus for the
three fields that can corroborate a name.  Over all forty-four parsed rosters
the parse states a birth year for 86.4% of the entries that name a person and a
birth place for 77.9%; over the forty-two a run actually reads (below), 86.9%
and 78.4%.

The run selection
-----------------
Every roster is *supported* permanently -- the acquisition, the parse and this
loader read all of them -- but a run reads only a selected subset, and the
selection is data rather than code.  See :data:`DEFAULT_ROSTERS` for the list,
the rule that produced it, and how to override it.  Which rosters a run
actually read is recorded in that run's provenance by
:meth:`analysis.corpus.Corpus.znaci`, so a figure can always be taken back to
the books behind it.

Two columns, and which one is canonical
---------------------------------------
The parse prints three fields twice: ``birth_place`` / ``birth_place_nom``,
``municipality`` / ``municipality_nom``, ``death_place`` / ``death_place_nom``.
The first of each pair is what the page says, in the page's own alphabet and
case; the second is that made comparable -- transliterated, and put back into
the nominative where the book's own grammar says the value is oblique.

The canonical field takes the *comparable* form, because
:func:`linkkit.keys.place_key` folds neither script nor inflection and a
Cyrillic ``Севојну`` would otherwise never meet a Latin ``Sevojno``.  The
printed form is kept in ``extra`` under ``*_printed`` and is never overwritten,
so a later correction to the un-inflection can be checked against the page
rather than against this module's output.  Un-inflecting is an assertion the
book did not make; it is flagged, and the flags are in :data:`INFERRED_FLAGS`.

Records that do not name a person
---------------------------------
4,318 of the 143,590 parsed entries state a surname without a given name, or
neither.  They are kept by the parser -- deleting them would hide a defect of
the segmentation and would lose the only copy of the printed text outside the
scan -- and they are dropped here, by :func:`linkkit.schema.is_usable`, which
is this study's test for naming a person and is applied to the Miletić rosters
at exactly the same point.  How many were dropped is returned as a tally rather
than left to be inferred from a shortfall.
"""

from __future__ import annotations

import csv
import os
import re
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

from linkkit import records

SOURCE = "znaci"

#: The rosters a run reads unless it is told otherwise.
#:
#: THE RULE, which is over the schema and not over the yield: a roster is in
#: the default selection if at least 10% of its entries state at least one of
#: the three fields that can corroborate a name -- father's name, birth year,
#: birth place.  A book below that line prints no material the linkage can use
#: to tell two people of the same name apart, so every pair it produced would
#: be a name-only pair, which :mod:`analysis.verifiability` reports as tier 0
#: and excludes from the checkable count anyway.
#:
#: Applied to this parse the rule excludes exactly two of the forty-four, and
#: both are books whose emptiness was already known and argued for at the gate
#: that added the birth year: **813** prints no year at all (1.1%), and
#: **835**'s only year is a death date (1.8%).  The next book up is 816 at
#: 25.4%, so the threshold is not near anything: moving it anywhere between 2%
#: and 25% selects the same forty-two rosters.  That is why the number can be
#: a round one without being arbitrary.
#:
#: The selection is a LIST and not a predicate evaluated at load time, so that
#: it can be read, argued with and cited without running anything, and so that
#: a change to the parse cannot silently change what a run covers.  The list
#: and the rule are kept honest against each other by
#: ``tests/test_znaci_source.py``, which recomputes the rule over the build and
#: fails if the two have come apart.
DEFAULT_ROSTERS: Tuple[str, ...] = (
    "108_21", "112", "133_15", "137_34", "140_14", "144", "148",
    "160_110", "163_10", "164_14", "183_15", "186_2", "193", "1pb",
    "205_3", "206_3", "242_36", "287", "31", "382", "383", "394", "3kp",
    "44", "446", "544", "63_23", "698", "69_14", "707_1", "767", "769",
    "782", "787", "788", "803", "811", "816", "825", "94_5", "bs",
    "d1pb",
)

#: The fraction of entries that must state a corroborating field, as a
#: proportion.  Named so that the test which recomputes the rule and the prose
#: which states it cannot drift apart.
SELECTION_THRESHOLD = 0.10

#: The fields the threshold counts, in the parse's own column names.  These are
#: the same three :mod:`analysis.verifiability` tiers a cross-reference match
#: by, which is the point: the selection asks whether a book can contribute
#: anything above tier 0.
SELECTION_FIELDS: Tuple[str, ...] = ("father_name", "birth_year", "birth_place")

#: The environment variable that overrides the selection, in the manner of
#: ``JRL_BUILD``.  ``all`` reads every roster in the build; anything else is a
#: comma-separated list of roster identifiers.  An environment variable rather
#: than a command-line option because every analysis in the package loads the
#: corpus and only one of them parses a command line, and a selection that
#: applied to some of them would produce tables with different denominators.
SELECTION_ENV = "JRL_ZNACI_ROSTERS"


def selection(spec: Optional[str] = None,
              available: Optional[Iterable[str]] = None) -> Tuple[str, ...]:
    """Which rosters to read, resolved from ``spec`` and the environment.

    ``spec`` wins over the environment, and the environment over
    :data:`DEFAULT_ROSTERS`.  ``available`` is the set of rosters the build
    actually holds; the answer is intersected with it, so a selection naming a
    book that has not been parsed yet is a smaller run rather than a crash.

    >>> selection("all", ["b", "a"])
    ('a', 'b')
    >>> selection("bs,193", ["193", "bs", "44"])
    ('193', 'bs')
    >>> selection("bs,nosuch", ["bs"])
    ('bs',)
    """
    have = sorted(set(available or ()))
    wanted = (spec or os.environ.get(SELECTION_ENV) or "").strip()
    if not wanted or wanted == "default":
        chosen: Iterable[str] = DEFAULT_ROSTERS
    elif wanted == "all":
        chosen = have
    else:
        chosen = [part.strip() for part in wanted.split(",") if part.strip()]
    if not have:
        return tuple(sorted(set(chosen)))
    return tuple(sorted(set(chosen).intersection(have)))


#: Flags that mean the parser inferred a field rather than read it.
#:
#: Read together with :data:`sources.miletic.INFERRED_FLAGS`, whose vocabulary
#: this parse shares for the name: both split their name cells with
#: :func:`linkkit.tables.split_name`, so the same flags mean the same thing and
#: are treated the same way here.  The test is the one that set applies -- *is
#: the exported value on the page?* -- and it is applied field by field rather
#: than record by record, which is what :data:`INFERRED_FIELDS` below is for.
INFERRED_FLAGS = frozenset({
    # the document's name order was corrected wholesale
    "name_order_reversed",
    # a character of the name was decided by the parser rather than read
    "name_z_caron_restored",
    # The second capitalized token after the given name was read as a nom de
    # guerre rather than as part of the name -- a line of the form "MARKO BRKA"
    # (constructed).  Both words are
    # printed; what the parser decided is which of them is the man's name, and
    # the gate that added the field said plainly that there is no safe
    # universal rule for it.
    "nom_de_guerre_split",
    # The year was not labeled.  These books say "rođen 1921" often enough,
    # but 60.0% of the years this parse states were read from the *shape* of
    # the entry instead -- two ascending years neither of which is labeled is
    # a life; the first plain year in 1850--1936 is a birth.  Both readings are
    # of a figure that is printed, so what was inferred is what the figure
    # means, and that is exactly the kind of thing this set exists to mark.
    "birth_year_inferred",
    "death_year_inferred",
    # The place was put back into the nominative.  The word the canonical field
    # carries is then NOT the word on the page -- "Sevojno" where the page
    # prints "Севојну" -- and the conversion can be wrong, which is why the
    # printed form is kept beside it in ``extra``.  Only rows where the
    # conversion actually changed the word carry the flag; for the half of the
    # corpus that differs by the alphabet alone it does not fire, and a change
    # of alphabet asserts nothing.
    "birth_place_nominalized",
    "municipality_nominalized",
    # Added with the reader's repairs of 2026-09-28.  A survival read from a
    # post-war death ("umro u Oraovcu 1984") or from the section a book files
    # the man under (160_110's PREŽIVJELI) is an inference about the war from
    # what is printed, not a word the book prints; and a two-digit-and-more
    # year given back its leading 1 ("921") is a figure the parser completed.
    "survived_postwar_death",
    "survived_by_section",
    "birth_year_truncated",
    # The Slovene books' dagger, which the OCR reads as t, f, j, +, |, * or a
    # 1 after a letter.  The symbol is printed; reading one of those letters
    # as it is close to correcting the OCR, so what it yields -- a death year,
    # a death place, or a survival where it stands before "po osvoboditvi" --
    # is counted as inferred (the author's decision, 2026-09-28).
    "dagger_restored",
})

# ``name_multi_token`` is deliberately not one of them, and it is the entry
# most likely to be argued with, because it is the commonest flag in the parse
# (51,478 rows) and because the rows carrying it agree with the independent
# parse of the same scans far less often than unflagged rows do -- 66.5%
# against 92.4%.  That is a reason to distrust those names and not a reason to
# call them inferred, and the difference decides what a reader may do with
# them.  Every token is printed; what the flag records is that the cell held
# more of them than a surname and a given name, which is what a double surname,
# a patronymic and a nom de guerre all look like.  The Miletić loader reaches
# the same conclusion about the same flag from the same function, and the two
# must not disagree about a vocabulary they share.
#
# ``name_line_break_joined`` is out for the plainer form of the same reason:
# the compositor broke the name across a line and the parser put the halves
# back together.  Both halves are on the page and nothing was composed.
#
# ``name_apparatus_stripped`` and ``name_title_dropped`` remove something the
# editor added -- a footnote marker, an honorific -- and leave the printed name
# behind.  What is exported is a subset of what is printed, not an addition to
# it.
#
# ``name_incomplete`` and ``name_not_found`` are out because they never reach a
# loaded record at all: a row that does not name a person fails
# :func:`linkkit.schema.is_usable` in :func:`load` and is counted in the tally
# instead.  They are listed in :data:`REJECTED_FLAGS` below, with the parser's
# other refusals, so that the vocabulary is documented in one place.

#: Which fields each of those flags concerns.
#:
#: The distinction matters for the same reason it matters in the Miletić
#: loader: a record-level flag applied to every field excuses an audit from
#: finding a birth place that is not on the page, on the strength of a name
#: order that was corrected somewhere else on the line.
INFERRED_FIELDS: Dict[str, Sequence[str]] = {
    "name_order_reversed":      ("name", "surname", "name_full"),
    "name_z_caron_restored":    ("name", "surname", "name_full"),
    "nom_de_guerre_split":      ("name", "name_full"),
    "birth_year_inferred":      ("birth_year",),
    "death_year_inferred":      ("death_year",),
    "birth_place_nominalized":  ("birth_place",),
    "municipality_nominalized": ("birth_municipality",),
    "survived_postwar_death":   ("fate",),
    "survived_by_section":      ("fate",),
    "birth_year_truncated":     ("birth_year",),
    "dagger_restored":          ("death_year", "death_place", "fate"),
}

#: Flags that mean a field failed its own validity test and was cleared, or
#: that the row states no name at all.  Kept as documentation of the parser's
#: vocabulary and, as in the Miletić loader, deliberately not consulted: a
#: cleared field is empty, and an empty field is skipped by every audit in the
#: package before any flag is looked at.
REJECTED_FLAGS = frozenset({
    "patronymic_not_a_name",
    "name_not_found",
    "name_incomplete",
})

#: Separators the parse has used for its ``flags`` column.  It writes commas;
#: both are accepted for the reason the Miletić loader gives, which is that
#: getting this wrong is silent: the flags come back as one unrecognized string
#: that matches nothing in :data:`INFERRED_FLAGS`, and every multi-flag record
#: then passes :func:`is_independently_readable`.
_FLAG_SEPARATORS = re.compile(r"[,;]")


def to_record(row: Dict[str, str],
              titles: Optional[Dict[str, Dict[str, str]]] = None
              ) -> Dict[str, object]:
    """Convert one parsed roster row into a canonical record."""
    flags = tuple(f for f in (_FLAG_SEPARATORS.split(row.get("flags", "") or ""))
                  if f.strip())
    roster = row.get("roster", "")
    book = (titles or {}).get(roster, {})

    return records.make_record(
        SOURCE, f"{SOURCE}/{row.get('record_id', '')}",
        name=row.get("given_name", ""),
        surname=row.get("surname", ""),
        # A father printed only as an initial ("Jurić A. Zdravko", 3,715
        # rows) is passed on as one: the comparison treats an initial as
        # compatible with a name it begins and as a disagreement with one it
        # does not, and never counts it as agreeing (linkkit.linkage).  Until
        # 2026-09-28 it stayed in extra and the father was compared as blank.
        father_name=row.get("father_name", "") or (
            row.get("father_initial", "") + "." if row.get("father_initial", "") else ""),
        birth_year=row.get("birth_year", ""),
        # the comparable form, with the printed one kept in ``extra`` -- see
        # the module docstring on why the canonical field takes this one
        birth_place=row.get("birth_place_nom") or row.get("birth_place", ""),
        birth_municipality=(row.get("municipality_nom")
                            or row.get("municipality", "")),
        death_year=row.get("death_year", ""),
        # Read from the entry, not composed from the book's title, which is the
        # opposite of the Miletić loader's ``death_place`` and worth saying
        # because the two look alike.  There the value is the camp the
        # *document* is about, identical for everyone on the list; here it is
        # the place this entry names for this person, and it is empty wherever
        # the entry names none.  A brigade roll that says a man fell at Sutjeska
        # says it of him.
        death_place=row.get("death_place_nom") or row.get("death_place", ""),
        fate=row.get("fate", ""),
        nationality=row.get("nationality", ""),
        # ``sex`` is not read.  None of these books prints a sex column, and
        # inferring one from the given name would be a statement this study
        # would then have to defend for every name in nine languages.
        extra={
            "roster": roster,
            "roster_title": book.get("title", ""),
            # ``combat`` / ``victim`` / ``mixed``.  The one piece of
            # information that must survive the pooling of forty-two books into
            # one source; see the module docstring.
            "roster_kind": book.get("kind", ""),
            "roster_author": book.get("author", ""),
            "landing_url": book.get("landing_url", ""),
            # Where in the scan the entry was read, which is what makes a
            # citation checkable: the page of the PDF the pipeline downloaded
            # from a public URL, and the entry's position on it.
            "pdf_page": row.get("pdf_page", ""),
            "entry_index": row.get("index", ""),
            # The heading in force over the entry -- a unit, a village, a year.
            # A statement about the *list* and not about the person, like the
            # Miletić loader's ``list_context``, and read that way.
            "section": row.get("section", ""),
            # The number the compiler gave the entry, where he numbered them.
            "serial": row.get("serial", ""),
            # Two fields the canonical schema does not model.  The rank is the
            # book's own words and keeps its qualifier ("vodni delegat" is not
            # "delegat"); the unit likewise ("I bataljon", not "I").
            "rank": row.get("rank", ""),
            "unit": row.get("unit", ""),
            "father_initial": row.get("father_initial", ""),
            "nickname": row.get("nickname", ""),
            # The printed forms of the three fields the canonical record
            # carries in their comparable form.  Never overwritten.
            "birth_place_printed": row.get("birth_place", ""),
            "municipality_printed": row.get("municipality", ""),
            "death_place_printed": row.get("death_place", ""),
            "name_raw": row.get("name_raw", ""),
            # The whole printed entry as the text layer read it, before the
            # parser cut it into fields.  Carried for the reason the Miletić
            # loader carries it: it is the only text that lets a parsed field
            # be checked against the page rather than against another table.
            "row_raw": row.get("row_raw", ""),
            "flags": flags,
        },
    )


def load(path: str, rosters: Optional[Iterable[str]] = None,
         exclude_flags: Optional[Iterable[str]] = None,
         limit: Optional[int] = None,
         titles: Optional[Dict[str, Dict[str, str]]] = None
         ) -> Tuple[List[Dict[str, object]], Dict[str, int]]:
    """Read the selected rosters out of the parse directory.

    ``path`` is the directory :mod:`acquire.znaci.persons` writes, one CSV per
    roster.  ``rosters`` is the already-resolved selection; passing ``None``
    resolves it here from :func:`selection`, which is what a caller outside the
    corpus module wants.

    Returns the records **and a tally**, because two of the numbers a reader
    needs are numbers about what was *not* loaded: how many rosters the
    selection left out, and how many parsed entries state no name.  A loader
    that returned only the records would leave both to be inferred from a
    shortfall against a figure quoted somewhere else.
    """
    excluded: Set[str] = set(exclude_flags or ())
    present = sorted(f[:-4] for f in os.listdir(path) if f.endswith(".csv"))
    chosen = tuple(rosters) if rosters is not None else selection(
        available=present)
    tally = {
        "rosters_in_build": len(present),
        "rosters_read": len(chosen),
        "entries": 0,
        "unnamed": 0,
        "name_in_fragments": 0,
        "excluded_by_flag": 0,
    }
    out: List[Dict[str, object]] = []
    for roster in chosen:
        file = os.path.join(path, roster + ".csv")
        if not os.path.exists(file):
            continue
        with open(file, "r", encoding="utf8", newline="") as fh:
            for row in csv.DictReader(fh):
                tally["entries"] += 1
                # This study's test for naming a person, applied at the same
                # point the Miletić pipeline applies it.  A row without both
                # parts cannot be blocked on, cannot be compared and cannot be
                # cited about anybody.
                if not (row.get("surname", "").strip()
                        and row.get("given_name", "").strip()):
                    tally["unnamed"] += 1
                    continue
                if name_in_fragments(row):
                    tally["name_in_fragments"] += 1
                    continue
                rec = to_record(row, titles)
                if excluded and excluded.intersection(rec["extra"]["flags"]):
                    tally["excluded_by_flag"] += 1
                    continue
                out.append(rec)
                if limit is not None and len(out) >= limit:
                    return out, tally
    return out, tally


_LETTERS = re.compile(r"[^\W\d_]")
#: ``Н. Н.`` / ``N. N.`` and the like: a roster's entry for a man it does not
#: name (roster 112 prints 41 "unnamed captured partisans").
_UNNAMED = re.compile(r"^(?:n|н)\.?$", re.I)


def name_in_fragments(row: Dict[str, str]) -> bool:
    """Is the name a scan's fragments rather than a name?

    Excluded from loading by the author's decision of 2026-09-28, on the
    inquiry of that day: a surname of one or two letters or a given name of
    one -- 698 alone prints ``МИ ЛО ВА Н0 ВИЋН еш а ДУШ АН``, read as the
    surname ``МИ`` -- and the ``Н. Н.`` rows of men a roster does not name.
    Such a row named nobody the linkage could block on, yet passed the test
    for naming a person and paired on a fragment.  The rows stay in the parse
    and in ``row_raw``; only the loader leaves them out, and counts them.
    """
    surname = "".join(_LETTERS.findall(row.get("surname", "")))
    given = "".join(_LETTERS.findall(row.get("given_name", "")))
    if _UNNAMED.match(row.get("surname", "").strip()) or _UNNAMED.match(
            row.get("given_name", "").strip()):
        return True
    return len(surname) <= 2 or len(given) <= 1


def citation(rec: Dict[str, object]) -> str:
    """A human-readable pointer back to the printed page.

    As with every other source in this package, what a historian is given is
    not an assertion but somewhere to look: the book, the roster identifier
    that names its file on znaci.org, and the page of the scan.
    """
    extra = rec.get("extra", {})
    bits = []
    if extra.get("roster_title"):
        bits.append(str(extra["roster_title"]))
    if extra.get("roster"):
        bits.append(f"znaci.org/{extra['roster']}")
    if extra.get("pdf_page"):
        bits.append(f"scan p. {extra['pdf_page']}")
    if extra.get("serial"):
        bits.append(f"no. {extra['serial']}")
    return ", ".join(bits)


def is_independently_readable(rec: Dict[str, object]) -> bool:
    """True when this record can stand as a check on another source's reading.

    The same test the Miletić loader applies, minus its confidence floor, and
    the absence is not an oversight: this parse attaches no per-record
    confidence, because it has nothing to attach one from.  The Miletić score
    is a vote over a *table's* columns -- how many of the cells in this row
    look like what the column is captioned -- and most of these books print no
    table.  A score invented here would be a number with no method behind it,
    and it would then be quoted.

    What is left is the part of the Miletić test that does the work anyway: the
    parser must have read the fields rather than composed them, and the entry
    must be citable back to a page.
    """
    extra = rec.get("extra", {})
    if INFERRED_FLAGS.intersection(extra.get("flags", ())):
        return False
    return bool(extra.get("roster") and extra.get("pdf_page"))
