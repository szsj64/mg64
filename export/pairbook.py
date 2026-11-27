# -*- coding: utf-8 -*-
"""One row per pair, for **any** configured linkage, in casebook's own words.

    python3 -m export.pairbook -v                    # count every linkage's rows
    python3 -m export.pairbook --linkage zbl__jms -v

Why this exists beside :mod:`export.casebook`
---------------------------------------------
:mod:`export.casebook` builds the study's *cases*: linked pairs between the
Jasenovac Memorial Site list and the 1964 register in which the two describe the
death differently.  It is deliberately specific to that one pair, and it has to
be: it carries the Jasenovac list's own ``Source:`` apparatus, the identification
label :mod:`analysis.adjudicate` computes, and the independent-evidence lookup
that makes a case worth reading.  None of those exist for ``zbl__jms``.

But sixteen other linkages are run and, until this module, none of them could be
looked at.  The question "which people do these two sources describe
differently" had an answer for one pair out of seventeen.  That is the gap this
module closes, at the level every pair can support: both records side by side,
what each states about the death, the relation between the two statements, the
citation and the address for each side, and the fields the matcher weighed.

What is reused rather than reinvented, and why that matters
-----------------------------------------------------------
Every sentence this module puts on a row comes from :mod:`export.casebook`:
:func:`~export.casebook.death_statement_parts` and
:func:`~export.casebook.format_statement` for what a record says,
:data:`~export.casebook.NEUTRAL_PHRASES` for the words it may say it in,
:func:`~export.casebook.citation` for the reference, and
:func:`~export.casebook.father_shown` for a father's name that a source printed
as "N.N.".  Nothing here phrases a comparison in its own words.  A second
exporter with its own vocabulary is precisely the drift casebook's docstring
argues against at length, and the cheapest guarantee against it is not to have a
second vocabulary at all.

The relation column is not a verdict column
-------------------------------------------
:data:`RELATIONS` names the six things two death-place statements can be to each
other.  Every one of them is a statement about two texts.  There is no value
meaning "conflict", none meaning that one side is better supported, and the
wording is symmetric between the sides: ``one names the Jasenovac sites and the
other a place outside them`` does not say which side did which, because the two
records are printed beside each other and the reader can see.  The sides keep
equal width and a fixed order -- left is the linkage's left source, always, the
same order :mod:`analysis.pairs` stores them in -- so that no source is given the
first column by anything except the linkage's own naming.

The near misses, and where their definition comes from
------------------------------------------------------
A workbook that shows only what matched cannot be used to check the linkage,
which is the point of releasing it.  :func:`near_misses` yields the pairs that
**share the study's person key -- the compared name and the birth year -- and
that the linkage did not join**.

That definition is not invented here.  It is
:mod:`analysis.person_resolution`'s ``co_named_matcher_declined`` category,
restricted to one source pair, and the two agree to the unit: the seventeen
linkages' near-miss counts sum to exactly the 53,618 that module publishes.
:mod:`tests.test_pairbook` asserts it.  Taking the definition from an analysis
rather than making one up here means the export cannot come to describe a
different corpus from the paper.

Note that the review zone is **empty in every linkage of this build** -- the
published configuration is deterministic and scores nothing between two
thresholds -- so near misses had to be defined some other way or there would
have been no non-matches to show at all.  :func:`review_rows` still exists and
still reads the review zone, because a configuration that used one would
otherwise silently lose its undecided pairs from the export.
"""

from __future__ import annotations

import argparse
import collections
import sys
from dataclasses import dataclass, field
from typing import Dict, Iterator, List, Optional, Sequence, Tuple

from analysis import corpus as corpus_module, link_all, pairs as pairs_module
from analysis import person_resolution
from analysis.paths import Paths
from linkkit import campplace, keys
from linkkit.records import full_name

from export import casebook
from export.sourcelink import Link, link_for

Record = Dict[str, object]

#: The six relations between two records' statements about a place of death,
#: keyed by the value that goes in the column.  The text beside each is what the
#: "read first" sheet prints, so a reader meets the definition before the
#: column.  ORDER IS THE ORDER THEY ARE EXPLAINED IN, not a ranking: nothing in
#: this list is better or worse than anything else in it.
#:
#: Every phrase describes two texts.  "different" is a statement about two
#: strings and not about a person, and no phrase here names a side as the one
#: to be doubted -- which is why the mixed case says "one ... and the other"
#: rather than naming either.
RELATIONS: Tuple[Tuple[str, str], ...] = (
    ("both name the Jasenovac sites",
     "Both records name a place among the Jasenovac sites. They need "
     "not name the same one: the sites were one complex, and two "
     "sources naming two of them are not disagreeing."),
    ("both name the same place outside the Jasenovac sites",
     "Both records name a place of death outside the Jasenovac sites, and the two "
     "names are compatible under the comparison the linkage uses."),
    ("they name different places outside the Jasenovac sites",
     "Both records name a place of death outside the Jasenovac sites and the two "
     "names are not compatible. That is a difference between two texts."),
    ("one names the Jasenovac sites and the other a place outside them",
     "One record places the death at the Jasenovac sites and the other names "
     "a place outside them. Which is which is visible in the two columns beside "
     "this one; this column does not repeat it, because the relation is "
     "symmetric and the reader can see the sides."),
    ("one names a place and the other does not",
     "One record names a place of death and the other names none. A record "
     "that names none has not placed the death anywhere, which is neither "
     "agreement nor difference."),
    ("neither names a place",
     "Neither record names a place of death. Either or both may still record "
     "a survival or a manner of death; see the two statement columns."),
)

#: Just the keys of :data:`RELATIONS`, in the same order.
RELATION_VALUES: Tuple[str, ...] = tuple(value for value, _text in RELATIONS)

#: The two relations under which the two records name different places -- the
#: pairs this study is about, and the same reading :mod:`analysis.adjudicate`
#: opens a case on.  Taken by index out of the tuple above rather than restated
#: as literals, so that a change to the wording cannot leave an exporter
#: filtering for a phrase no row carries any more.
#:
#: It is not an opinion about which pairs matter.  It is the selection a reader
#: who came for the study's subject would otherwise have to make by hand over
#: forty thousand rows, and both exporters that apply it say so and offer the
#: rest in the same control.
DIFFERING: Tuple[str, ...] = (RELATION_VALUES[2], RELATION_VALUES[3])


# ------------------------------------------------ blanks, and whose they are
#
# The linkage forgives a field that
# EITHER record leaves blank (or marks as unknown).  The sensitivity analysis
# has two stricter rules, and a reader looking at one pair could not tell
# whether that pair would survive them, nor -- in the "fields only one states"
# column -- which of the two records was the silent one.  Both are on the
# row, derived from the pair as formed; nothing is re-linked.

#: The principal linkage, whose two sides have names of their own in every
#: language ("the list", "the register").  Every other linkage's sides are
#: named by their source tags, which are not translated.
PRINCIPAL = "jms__mg64"

#: How a one-sided field names the record that states it, as a code the page
#: can translate: the principal linkage's two sides, and a field the two both
#: state but that one gives only as an initial (see
#: :func:`linkkit.keys.compared_fields`), which is not one-sided at all and is
#: the only other way a field ends up in :attr:`Row.not_weighed`.
SIDE_LIST, SIDE_REGISTER, SIDE_INITIAL = "L", "R", "*"

#: The English of each code.  :data:`export.i18n.UI` reads its English from
#: here, so that the workbook (which prints this) and the page (which
#: translates it) cannot say two different things.  ``{source}`` is a source
#: tag, which no language translates.
ONE_SIDED_TEXT: Dict[str, str] = {
    SIDE_LIST: "{field}: only the list states it",
    SIDE_REGISTER: "{field}: only the register states it",
    "source": "{field}: only {source} states it",
    SIDE_INITIAL: "{field}: an initial, so not weighed",
}

#: The two stricter rules, keyed by the code a row carries, and the name of
#: the :mod:`analysis.sensitivity` variant each one is.  The settings are
#: read from that module's own variant, applied to the linkage's own
#: configuration, so that "would this pair survive" here and the sensitivity
#: table's pair count are the same question.  ``tests.test_pairbook`` holds the
#: two counts equal on the principal linkage.
STRICTER: Tuple[Tuple[str, str], ...] = (
    ("left", "blanks_forgiven_on_the_list_side"),
    ("none", "no_empty_fields"),
)

#: What :attr:`Row.blank_rule` can be, strictest surviving rule first.  A pair
#: that survives forgiving no blank at all also survives forgiving only the
#: left record's (a field the stricter rule accepts, the looser one accepts
#: too), so one code per row says everything.  Empty on a row that is not a
#: formed pair: a near miss survives no rule, the published one included.
BLANK_NONE, BLANK_LEFT, BLANK_BOTH = "n", "l", "b"


def one_sided_parts(left_states: Sequence[str], right_states: Sequence[str],
                    not_weighed: Sequence[str], left_source: str,
                    right_source: str) -> Tuple[Tuple[str, str], ...]:
    """Each not-weighed field, with which record states it.

    ``(field, code)``: :data:`SIDE_LIST` / :data:`SIDE_REGISTER` on the
    principal linkage, the stating record's source tag on any other,
    :data:`SIDE_INITIAL` where both state it and it was not weighed because
    one gives only an initial.  Symmetric: the same function names either
    side, and a pair shown the other way round names the same record.
    """
    principal = f"{left_source}__{right_source}" == PRINCIPAL
    out = []
    for f in not_weighed:
        in_left, in_right = f in left_states, f in right_states
        if in_left and in_right:
            code = SIDE_INITIAL
        elif in_left:
            code = SIDE_LIST if principal else left_source
        else:
            code = SIDE_REGISTER if principal else right_source
        out.append((f, code))
    return tuple(out)


def one_sided_text(parts: Sequence[Tuple[str, str]],
                   templates: Optional[Dict[str, str]] = None,
                   fields: Optional[Dict[str, str]] = None) -> str:
    """:func:`one_sided_parts` as the words the column prints, in English
    unless given another language's templates and field names."""
    templates = templates or ONE_SIDED_TEXT
    out = []
    for f, code in parts:
        name = (fields or {}).get(f, f.replace("_", " "))
        template = templates.get(code) if code in (
            SIDE_LIST, SIDE_REGISTER, SIDE_INITIAL) else None
        if template is None:
            out.append(templates["source"].format(field=name, source=code))
        else:
            out.append(template.format(field=name))
    return "; ".join(out)


def one_sided_fields(left_states: Sequence[str],
                     right_states: Sequence[str]) -> Tuple[str, ...]:
    """The fields exactly one of the two records states, in field order."""
    return tuple(f for f in keys.CORROBORATING_FIELDS
                 if (f in left_states) != (f in right_states))


_STRICT_CONFIGS: Dict[Tuple[int, str], object] = {}
_FATHER_FOLDS: Dict[int, object] = {}


def _strict_config(config, variant: str):
    """The linkage's own configuration under one of :data:`STRICTER`'s rules."""
    key = (id(config), variant)
    if key not in _STRICT_CONFIGS:
        from analysis import sensitivity   # heavy, and only needed here
        _STRICT_CONFIGS[key] = (config, config.but(
            **sensitivity.VARIANTS_BY_NAME[variant].changes))
    return _STRICT_CONFIGS[key][1]


def survives(left: Record, right: Record, config) -> bool:
    """Would the linkage's own field comparison accept this pair under
    ``config``?  The three field tests of
    :func:`linkkit.linkage._deterministic_pass`, called rather than restated.

    Only the corroborating fields are asked about: the name is what put the
    two records in one block, and no blank rule touches it.

    Why not simply "no field is one-sided": because a blank is not always the
    end of the comparison.  A Jasenovac-list record that leaves the father
    blank may carry him among the contested readings it preserves, and the
    stricter rule then still accepts the pair through that reading -- 120
    principal pairs on the published build, all of them a blank list father
    whose alternative reading is the register's.  Counting from ``states``
    alone gave 45,286 where the sensitivity table says 45,406.
    """
    from linkkit import linkage
    if id(config) not in _FATHER_FOLDS:
        # One per configuration and kept: it is the key of the cache the
        # alternative readings are folded into (see _deterministic_pass).
        _FATHER_FOLDS[id(config)] = (config, keys.father_fold(config))
    if config.compare_father_names:
        ok, _alt = linkage._field_verdict(
            left, right, config,
            reader=lambda r: keys.father_key(r, config),
            allow_empty=config.allow_empty_father_name,
            allow_alternative=config.allow_alternative_father_name,
            fuzzy=config.fuzzy_father,
            alt_fold=_FATHER_FOLDS[id(config)][1],
            allow_initial=config.allow_initial_father_name)
        if not ok:
            return False
    if config.compare_birth_years:
        ok, _alt = linkage._year_verdict(left, right, config)
        if not ok:
            return False
    if config.compare_birth_places:
        ok, _alt = linkage._field_verdict(
            left, right, config,
            reader=keys.birth_place_key,
            allow_empty=config.allow_empty_birth_place,
            allow_alternative=config.allow_alternative_birth_place,
            fuzzy=False,
            alt_fold=keys.place_fold)
        if not ok:
            return False
    return True


def blanks(left: Record, right: Record, config
           ) -> Tuple[Tuple[Tuple[str, str], ...], str]:
    """``(one_sided parts, blank_rule)`` for a pair the linkage formed.

    For :mod:`export.casebook`, whose cases are formed pairs of the same
    records a :class:`Row` is built from, so that a case and the pair-page row
    for the same two records say the same thing about their blanks.
    """
    left_states = keys.stated_fields(left, config)
    right_states = keys.stated_fields(right, config)
    both = keys.compared_fields(left, right, config)
    one = tuple(f for f in keys.CORROBORATING_FIELDS
                if f not in both
                and (f in left_states or f in right_states))
    parts = one_sided_parts(left_states, right_states, one,
                            str(left.get("source", "")),
                            str(right.get("source", "")))
    return parts, blank_rule(left, right, config, left_states, right_states)


def blank_rule(left: Record, right: Record, config,
               left_states: Sequence[str], right_states: Sequence[str]) -> str:
    """The strictest of the three blank rules this formed pair survives.

    A pair in which no field is one-sided survives all three without being
    asked: with both records stating a field, or neither, no blank rule is
    ever consulted.  Only the others go back to the comparison.
    """
    if not one_sided_fields(left_states, right_states):
        return BLANK_NONE
    for code, variant in reversed(STRICTER):          # strictest first
        if survives(left, right, _strict_config(config, variant)):
            return BLANK_NONE if code == "none" else BLANK_LEFT
    return BLANK_BOTH


def relation(left: Record, right: Record) -> str:
    """Which of :data:`RELATIONS` holds between two records' death places.

    Written on :mod:`linkkit.campplace` and on nothing else, so that "at
    the Jasenovac sites" means here exactly what it means in every analysis.  In
    particular all the sites and not the two camps: a death at Mlaka and a death
    at Jasenovac are both inside it and are not a difference.
    """
    left_place = str(left.get("death_place", "")).strip()
    right_place = str(right.get("death_place", "")).strip()
    left_kind = campplace.classify_place(left_place)
    right_kind = campplace.classify_place(right_place)

    if left_kind == "none" and right_kind == "none":
        return RELATION_VALUES[5]
    if left_kind == "none" or right_kind == "none":
        return RELATION_VALUES[4]
    if left_kind == "camp" and right_kind == "camp":
        return RELATION_VALUES[0]
    if left_kind != right_kind:
        return RELATION_VALUES[3]
    # Both name somewhere outside the system.  Whether the two names are the
    # same place is the linkage's own question, so it is asked with the
    # linkage's own comparison rather than by string equality, which would
    # report "Zagreb" and "ZAGREB*" as two places.
    return RELATION_VALUES[1] if campplace.places_compatible(
        left_place, right_place) else RELATION_VALUES[2]


@dataclass
class Side:
    """One record of a pair, as the row shows it."""

    source: str
    record_id: str
    name: str
    father: str
    birth_year: str
    birth_place: str
    death_place: str
    #: ``"camp"``, ``"elsewhere"`` or ``"none"`` from
    #: :func:`linkkit.campplace.classify_place`, carried beside the raw value
    #: so a reader can filter on the classification without having to know the
    #: place names of the Jasenovac sites by heart.
    death_place_kind: str
    statement: str
    statement_parts: casebook.StatementParts
    citation: str
    link: Optional[Link]
    #: Which of the three corroborating fields this record states.  See
    #: :func:`linkkit.keys.stated_fields`.
    states: Tuple[str, ...]
    #: The address of the local scan viewer's page for this citation, filled
    #: in by :func:`export.pdfview.attach_pairs` where the build holds the
    #: page's text, and empty otherwise.  Empty here is the ordinary case:
    #: only the register and the Miletić volumes are documents the pipeline
    #: keeps the pages of.  The workbook ignores it -- a spreadsheet cell
    #: carries one hyperlink and the publisher's has the better claim to it.
    here: str = ""


@dataclass
class Row:
    """One pair of records, from any linkage, with nothing decided about it."""

    number: int
    left: Side
    right: Side
    #: ``"link"``, ``"review"`` or ``"near miss"``.  A near miss is not a pair
    #: the linkage formed; it is one it declined to form.  The three are kept in
    #: one class, and separated by this field and by the sheet they are written
    #: to, so that nothing has to remember which of three shapes a row is.
    kind: str
    #: From the stored pair, or empty for a near miss.
    method: str = ""
    zone: str = ""
    score: Optional[float] = None
    relaxed: bool = False
    via_alternative: Tuple[str, ...] = ()
    #: Formed only through one part of a hyphenated name
    #: (:attr:`analysis.pairs.PairRow.name_part`).
    name_part: bool = False
    #: The fields both records state -- the fields the linkage compared and
    #: that agreed.  Computed here as the intersection of each side's
    #: ``states``, which is :func:`linkkit.keys.compared_fields`; the analyses
    #: tier by that same function, so the workbook and the paper count the
    #: same thing.  (Tiering from the left record alone would make the two
    #: differ wherever the right record is silent.)
    corroborating: Tuple[str, ...] = ()
    #: The fields exactly one of the two records states, so the matcher could
    #: not weigh them.  Named on the row because "the linkage compared the name
    #: and the birth year" and "the linkage compared everything there was" are
    #: very different statements about a pair and look identical without it.
    not_weighed: Tuple[str, ...] = ()
    death_place_relation: str = ""
    #: :attr:`not_weighed`, each field with which record states it -- see
    #: :func:`one_sided_parts`.  What the "fields only one states" column
    #: prints, in the workbook and on the page alike.
    one_sided: Tuple[Tuple[str, str], ...] = ()
    #: The strictest blank rule this pair survives (:data:`BLANK_NONE`,
    #: :data:`BLANK_LEFT` or :data:`BLANK_BOTH`), or empty on a row that is
    #: not a formed pair.  See :func:`blank_rule`.
    blank_rule: str = ""


def side(rec: Record, config) -> Side:
    """One record as a :class:`Side`, in casebook's words throughout.

    Public because :mod:`export.personbook` shows single records too -- every
    record naming one person, from every source that names them -- and a
    browser that described a record differently from the pair page describing
    the same record would be a third account of one build.
    """
    place = str(rec.get("death_place", "")).strip()
    says = casebook.death_statement_parts(rec)
    return Side(
        source=str(rec.get("source", "")),
        record_id=str(rec.get("record_id", "")),
        name=full_name(rec),
        father=casebook.father_shown(rec),
        birth_year=str(rec.get("birth_year", "")),
        birth_place=str(rec.get("birth_place", "")),
        death_place=place,
        death_place_kind=campplace.classify_place(place),
        statement=casebook.format_statement(says),
        statement_parts=says,
        citation=casebook.citation(rec),
        link=link_for(rec),
        states=keys.stated_fields(rec, config),
    )


def _row(number: int, left: Record, right: Record, config, kind: str,
         stored: Optional[pairs_module.PairRow] = None) -> Row:
    left_side, right_side = side(left, config), side(right, config)
    # The same function the analyses tier by, so the workbook and the paper
    # count the same thing -- including that an initial father never
    # corroborates.  Everything stated by either side but not compared (one
    # side blank, or an initial) could not be weighed.
    both = keys.compared_fields(left, right, config)
    one = tuple(f for f in keys.CORROBORATING_FIELDS
                if f not in both
                and (f in left_side.states or f in right_side.states))
    return Row(
        number=number, left=left_side, right=right_side, kind=kind,
        method=stored.method if stored else "",
        zone=stored.zone if stored else "",
        score=stored.score if stored else None,
        relaxed=bool(stored.relaxed) if stored else False,
        via_alternative=tuple(stored.via_alternative) if stored else (),
        name_part=bool(stored.name_part) if stored else False,
        corroborating=both, not_weighed=one,
        death_place_relation=relation(left, right),
        one_sided=one_sided_parts(left_side.states, right_side.states, one,
                                  left_side.source, right_side.source),
        # Only a pair the linkage formed can be asked whether it would still
        # be formed.  A near miss was declined by the published rule and so
        # by every stricter one.
        blank_rule=(blank_rule(left, right, config, left_side.states,
                               right_side.states) if kind == "link" else ""),
    )


def _config_for(name: str):
    """The :class:`linkkit.config.LinkConfig` a linkage was run under."""
    for link in link_all.linkages():
        if link.name == name:
            return link.config
    raise KeyError(f"no configured linkage named {name!r}")


def build(name: str, paths: Optional[Paths] = None,
          corpus: Optional[corpus_module.Corpus] = None,
          verbose: bool = False) -> Tuple[List[Row], List[Row], List[Row]]:
    """``(links, review, near misses)`` for one linkage, each in a fixed order.

    Sorted by record identifier and by nothing that could be read as
    importance.  The export layer is in no position to decide which of these
    people matters more, and an order that implied it had would be making a
    claim in the sort key -- the same reason :func:`export.casebook.build`
    gives for its own order.
    """
    paths = paths or Paths()
    corpus = corpus or corpus_module.Corpus(paths, verbose=verbose)
    config = _config_for(name)
    left_source, right_source = name.split("__")

    left_records = corpus.get(left_source)
    right_records = corpus.get(right_source)
    pairset = pairs_module.load(paths, left_source, right_source)

    def log(message: str):
        if verbose:
            print(message, file=sys.stderr)

    links: List[Row] = []
    for left, right, stored in pairset.resolve(left_records, right_records):
        links.append(_row(0, left, right, config, "link", stored))
    links.sort(key=lambda r: (r.left.record_id, r.right.record_id))

    review: List[Row] = []
    for left, right, stored in pairset.resolve(left_records, right_records,
                                               zone="review"):
        review.append(_row(0, left, right, config, "review", stored))
    review.sort(key=lambda r: (r.left.record_id, r.right.record_id))

    misses = list(near_misses(pairset, left_records, right_records, config))
    misses.sort(key=lambda r: (r.left.record_id, r.right.record_id))

    for rows in (links, review, misses):
        for position, row in enumerate(rows, start=1):
            row.number = position
    log(f"{name}: {len(links):,} links, {len(review):,} in the review zone, "
        f"{len(misses):,} near misses")
    return links, review, misses


def near_misses(pairset: pairs_module.PairSet,
                left_records: Sequence[Record],
                right_records: Sequence[Record], config) -> Iterator[Row]:
    """Pairs sharing the study's person key that the linkage did not join.

    The key is :func:`analysis.person_resolution.person_key`, which is
    :mod:`analysis.triangulate`'s key, which is the compared name and the birth
    year.  Records without one are not considered: a near miss has to be a pair
    of records that could have been the same person, and two records that share
    a name and state no birth year between them are not that.
    """
    joined = {(row.left_id, row.right_id) for row in pairset.rows}
    right_by_key: Dict[object, List[Record]] = collections.defaultdict(list)
    for rec in right_records:
        key = person_resolution.person_key(rec)
        if key:
            right_by_key[key].append(rec)
    for left in left_records:
        key = person_resolution.person_key(left)
        if not key:
            continue
        for right in right_by_key.get(key, ()):
            if (str(left["record_id"]), str(right["record_id"])) not in joined:
                yield _row(0, left, right, config, "near miss")


def review_rows(name: str, **kwargs) -> List[Row]:
    """Just the review zone of one linkage.  Empty in every published run."""
    return build(name, **kwargs)[1]


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description=(__doc__ or "").strip().splitlines()[0],
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", default=None, metavar="DIR",
                    help="Build root (default: $JRL_BUILD, else <repo>/../build).")
    ap.add_argument("--linkage", nargs="+", metavar="NAME",
                    help="Only these linkages, by their pair-file stem.")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    paths = Paths(args.build)
    corpus = corpus_module.Corpus(paths, verbose=args.verbose)
    names = [link.name for link in link_all.linkages()]
    if args.linkage:
        unknown = set(args.linkage) - set(names)
        if unknown:
            print(f"no such linkage: {', '.join(sorted(unknown))}",
                  file=sys.stderr)
            return 1
        names = [n for n in names if n in set(args.linkage)]

    print(f"{'linkage':20} {'links':>8} {'review':>8} {'near misses':>12}")
    for name in names:
        links, review, misses = build(name, paths, corpus)
        print(f"{name:20} {len(links):8,} {len(review):8,} {len(misses):12,}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
