# -*- coding: utf-8 -*-
"""Manner-of-death evidence, which is orthogonal to place.

    python3 -m analysis.combat_deaths -v

Every other comparison in this package turns on *where* a source puts a death.
This one turns on *what kind of event* it says the death was, and that is a
different axis: two sources can name the same place and describe different
events, or name different places and describe the same event.

The vocabulary is the sources' own.  The 1964 register and the wartime rosters
record a manner as well as a place -- ``ubijen`` (killed), ``umro`` (died),
``streljan`` (shot), ``poginuo`` (fell in action), ``stradao`` (perished),
``podlegao ranama`` (died of wounds), ``smrznuo se`` (froze), ``utopio se``
(drowned).  All but the first three belong to a group :mod:`linkkit.fate` calls
:data:`~linkkit.fate.COMBAT_MARKERS`: a death in the field rather than in
custody.  That constant is the only enumeration of them, and the report below
prints it rather than restating it in prose: a hand-written copy beside the
numbers it describes is a copy that can drift from the classifier that
produced them, and one already had.

Why this is worth a separate script
-----------------------------------
Where two records describe one person and one of them says the death was a
death in action, the two are not merely putting a pin in two different points
on a map.  A place difference can be a difference of granularity, of spelling,
or of which stage of a transport a compiler recorded.  A manner difference
cannot be any of those things: it is two texts describing two different kinds
of event.  Counting them separately is therefore worth the extra script, and
folding them into the place comparison would understate what the corpus
contains.

What this script does not say
-----------------------------
It does not say that either record is wrong.  A person recorded by one source
as having fallen in action and by another as having died at the Jasenovac sites is
a person about whom two compilations say different things, and that is the
entire finding.  There are several ordinary ways for both texts to be honest --
a family reporting to a 1964 canvasser what they had been told, a camp list
compiled from an incomplete register, a name borne by two people -- and this
package is not in a position to choose between them, so it does not.

The year comparison in the last section is presented in the same spirit.  Where
one source dates a death in action later than the other dates a death in the
Jasenovac sites, the report says the two dates differ and in which direction.  It
does not draw the inference that would follow if one of the two were known to
be correct, because neither is.
"""

from __future__ import annotations

from collections import Counter
from typing import Dict, Optional, Sequence, Tuple

from linkkit import fate, keys

from analysis import corpus as corpus_module
from analysis import pairs as pairs_module
from analysis import runner
from analysis.aggregate import (PLACE_HEADINGS, PLACE_ORDER, YEAR_ORDER,
                                place_relation, year_relation)
from analysis import link_all
from analysis.link_all import PRINCIPAL_CONFIG

Record = Dict[str, object]

#: How many of the most frequent manner-of-death strings the report prints.
TOP_MANNERS = 20


def manner(rec: Record) -> str:
    """The manner-of-death string a record states, as printed.

    Reads ``fate`` and falls back to ``circumstances``, matching
    :func:`linkkit.fate.record_fate`, so that a source which puts the manner in
    the second field is not read as silent.
    """
    value = str(rec.get("fate", "") or "").strip()
    return value or str(rec.get("circumstances", "") or "").strip()


def names_an_agent(value: object) -> bool:
    """True when the register's manner wording names who caused the death.

    The register writes the agent as a prepositional phrase -- ``poginuo od
    ustasa``, ``poginuo od Nemaca`` -- and it is exactly those forms that are
    ambiguous: ``poginuo`` alone is the ordinary word for falling in action,
    but ``poginuo od X`` can equally be read as a violent death at X's hands.
    Separating the two is what lets the report state a bracket rather than a
    bare upper bound.  Detecting the phrase rather than enumerating agents is
    deliberate: a new agent appearing in the source must not silently move a
    pair from the ambiguous group into the unambiguous one.
    """
    return " od " in fate.fold(value)


def _principal(run: runner.Run) -> Tuple[Counter, Counter, Counter, Counter, int, int]:
    """The manner evidence in the principal linkage.

    Returns the manner distribution over the register side of the pairs, the
    combat-manner pairs cross-tabulated by place relation and by year relation,
    how much each combat-manner pair rests on, the number of combat-manner
    pairs whose wording names no agent, and the pair count.
    """
    jms_records = run.corpus.jms()
    register = run.corpus.mg64()
    pairset = pairs_module.load(run.paths, "jms", "mg64")

    manners: Counter = Counter()
    by_place: Counter = Counter()
    by_year: Counter = Counter()
    by_corroboration: Counter = Counter()
    unqualified = 0
    total = 0
    for jms_rec, register_rec, _row in pairset.resolve(jms_records, register):
        total += 1
        value = manner(register_rec)
        manners[value or "(states no manner)"] += 1
        if not fate.is_combat(value):
            continue
        if not names_an_agent(value):
            unqualified += 1
        by_place[place_relation(register_rec)] += 1
        by_year[year_relation(jms_rec, register_rec)] += 1
        by_corroboration[len(keys.compared_fields(jms_rec, register_rec,
                                                  PRINCIPAL_CONFIG))] += 1
    run.log(f"principal linkage: {total:,} pairs, "
            f"{sum(by_place.values()):,} with a combat manner, "
            f"{unqualified:,} of them naming no agent")
    return manners, by_place, by_year, by_corroboration, unqualified, total


def _crossref(run: runner.Run) -> Dict[str, Dict[str, int]]:
    """The same question asked of each independent source, against each list.

    A cross-reference source describing a person as having fallen in action is
    the strongest form this evidence takes, because the source is outside both
    principal lists.  Counted per source and per principal list rather than
    pooled: the sources are of very different kinds and a pooled figure would
    be dominated by whichever happens to be largest.

    The znaci.org rosters are why that last sentence is now doing real work.
    Thirty-eight of the forty-two books behind them are the rolls of Partisan
    units, so a death they record is nearly always a death in action, and the
    proportion this function measures is very close to a property of the book
    rather than a finding about the person.  Pooling it with the wartime camp
    documents would swamp them and would read as though the corpus as a whole
    had turned out to describe combat deaths.  The rows stay apart, and the
    report says which is which.

    Unlike the counts in :mod:`analysis.match_provenance`, these are *not*
    symmetric in the two sides: the manner is read off the cross-reference
    record and the people counted are the principal list's.  Which side of the
    stored pair each of those is depends on the linkage's orientation, so it is
    asked rather than assumed.
    """
    out: Dict[str, Dict[str, int]] = {}
    for source in corpus_module.CROSSREF_SOURCES:
        row: Dict[str, int] = {}
        for principal in corpus_module.PRINCIPAL_SOURCES:
            left_source, right_source = link_all.crossref_pair(source, principal)
            left = run.corpus.get(left_source)
            right = run.corpus.get(right_source)
            pairset = pairs_module.load(run.paths, left_source, right_source)
            links = 0
            combat = 0
            people = set()
            for left_rec, right_rec, row_ in pairset.resolve(left, right):
                links += 1
                cross_rec, principal_rec = (
                    (left_rec, right_rec) if left_source == source
                    else (right_rec, left_rec))
                if fate.is_combat(manner(cross_rec)):
                    combat += 1
                    people.add(str(principal_rec["record_id"]))
            row[f"{principal}_pairs"] = links
            row[f"{principal}_combat_manner_pairs"] = combat
            row[f"{principal}_records_touched"] = len(people)
        out[source] = row
        run.log(f"{source}: {row}")
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = runner.parser(__doc__).parse_args(argv)
    run = runner.Run("combat_deaths", args)

    manners, by_place, by_year, by_corroboration, unqualified, total = _principal(run)
    crossref = _crossref(run)

    combat_total = sum(by_place.values())
    run.stats["principal_linkage"] = {
        "pairs": total,
        "pairs_where_the_register_states_a_combat_manner": combat_total,
        "of_those_naming_no_agent": unqualified,
        "of_those_naming_an_agent": combat_total - unqualified,
        "pct_of_pairs": runner.pct(combat_total, total, 2),
        "by_place_relation": {name: by_place.get(name, 0) for name in PLACE_ORDER},
        "by_death_year_relation": {name: by_year.get(name, 0) for name in YEAR_ORDER},
        "by_corroborating_fields": {str(k): v for k, v in sorted(by_corroboration.items())},
    }
    run.stats["manner_of_death_stated_by_the_register"] = dict(manners.most_common())
    run.stats["independent_sources"] = crossref

    _write_report(run, manners, by_place, by_year, by_corroboration, total,
                  combat_total, unqualified, crossref)
    return run.write()


def _write_report(run, manners, by_place, by_year, by_corroboration, total,
                  combat_total, unqualified, crossref):
    """The human-readable half.  Kept apart so ``main`` stays readable."""
    report = run.report

    report.paragraph(
        "This report counts the people the two principal lists both name for "
        "whom the 1964 register describes the death as a death in action "
        "rather than a death in custody. It records that the two texts "
        "describe different kinds of event. It does not record that either of "
        "them is mistaken, and no number below should be read as doing so.")

    report.heading("the manner the register states")
    report.paragraph(
        "Over the pairs of the principal linkage, the register's own "
        "manner-of-death wording, most frequent first. Spellings and "
        "abbreviations are as printed.")
    report.blank()
    report.table(["pairs", "the register's wording"],
                 [[count, value] for value, count in manners.most_common(TOP_MANNERS)])
    if len(manners) > TOP_MANNERS:
        report.blank()
        report.kv("distinct wordings", len(manners),
                  f"{TOP_MANNERS} shown; all of them are in the stats file")

    report.heading("pairs the register describes as a death in action")
    report.kv("pairs in the principal linkage", total)
    report.kv("of which the register calls a death in action", combat_total,
              f"{runner.pct(combat_total, total, 2)}% of the linkage")
    # The markers are printed from the constant rather than restated in
    # prose.  A hand-written copy beside the numbers it describes is a copy
    # that can drift from the classifier that produced them, and one had.
    report.paragraph(
        "The wording counted here is the group linkkit.fate calls the combat "
        "markers, matched as stems against the register's own spelling: "
        + ", ".join(fate.COMBAT_MARKERS) + ". "
        "These describe a death in the field. The Jasenovac list places the "
        "same person at the Jasenovac sites, so for every pair in this count the "
        "two compilations describe two different kinds of event.")
    report.paragraph(
        "One limit of the vocabulary should be stated here rather than left "
        "for a reader to find. 'Poginuo' is the ordinary word for falling in "
        "action, but the register also writes 'poginuo od ustasa', and that "
        "phrase can be read either as a death in an action against the "
        "Ustasha or, more loosely, as a violent death at their hands. The "
        "same ambiguity attaches to every wording that names an agent.")
    report.blank()
    report.kv("of the count above, naming no agent", unqualified)
    report.kv("naming an agent, and so ambiguous", combat_total - unqualified)
    report.paragraph(
        "So the count is a bracket and not a point. Reading every ambiguous "
        f"wording as a death in the field gives {combat_total:,}; reading "
        f"none of them that way gives {unqualified:,}. Neither end is "
        "preferred here, because choosing between them would be a judgment "
        "about what the canvasser meant, which is not this package's to "
        "make. Every wording is printed in the table above and all of them "
        "are in the stats file, so a reader who would draw the line "
        "somewhere else can.")

    report.blank()
    report.line("where the register also puts the death:")
    report.table(
        ["the register's place", "pairs"],
        [[PLACE_HEADINGS[name], by_place.get(name, 0)] for name in PLACE_ORDER])
    report.paragraph(
        "The first row is worth its own sentence. A pair there is one where "
        "the register names the Jasenovac sites as the place and a death in "
        "action as the manner: the difference is internal to the register's "
        "own record and is not a disagreement between the two lists at all. "
        "It is reported rather than dropped because a reader working from the "
        "manner alone would otherwise count it twice over.")

    report.blank()
    report.line("how much each of these pairs rests on, besides the name:")
    report.table(
        ["corroborating fields", "pairs"],
        [[count_fields, by_corroboration.get(count_fields, 0)]
         for count_fields in sorted(by_corroboration)])
    report.paragraph(
        "Same tiering as everywhere else: the fields the Jasenovac list "
        "states are the fields that had to agree. A pair resting on the name "
        "alone may be two people who shared one, and the difference in manner "
        "would then be no difference at all.")

    report.heading("the two death years")
    report.paragraph(
        "For the same pairs, how the register's year of death stands to the "
        "Jasenovac list's. The direction is reported and nothing is inferred "
        "from it: neither date is known to be the correct one, and a reader "
        "who wants to weigh a particular case needs both records, which the "
        "export layer supplies.")
    report.blank()
    report.table(
        ["", "pairs", "% of them"],
        [[name.replace("_", " "), by_year.get(name, 0),
          runner.pct(by_year.get(name, 0), combat_total, 2)]
         for name in YEAR_ORDER])

    report.heading("what the independent sources say")
    report.paragraph(
        "The same question asked of the eight cross-reference sources, which "
        "are outside both principal lists. 'Records touched' counts the "
        "distinct principal-list records involved, because one record may "
        "have more than one candidate in a cross-reference linkage and "
        "counting pairs would inflate it.")
    report.blank()
    report.table(
        ["source", "jms pairs", "combat", "jms records", "mg64 pairs",
         "combat", "mg64 records"],
        [[source,
          row["jms_pairs"], row["jms_combat_manner_pairs"], row["jms_records_touched"],
          row["mg64_pairs"], row["mg64_combat_manner_pairs"], row["mg64_records_touched"]]
         for source, row in crossref.items()])
    report.paragraph(
        "A zero in this table is a property of the source's vocabulary, not a "
        "finding about the people it names, and there are two different "
        "reasons for one. The Auschwitz certificates, the two biographical "
        "lexicons and the internment files state no manner of death at all. "
        "The communities' register does state one, but theirs is a custody "
        "vocabulary throughout -- ubijen, umro, likvidiran, zrtva -- with no "
        "word in it for a death in the field, so it could not have produced a "
        "count here whatever it recorded. The Miletic rosters are almost the "
        "same and were described here as being entirely so, which the row "
        "above them contradicted for several builds: a few dozen of their "
        "lines do print poginuo, and those are what the small count rests on.")


if __name__ == "__main__":
    raise SystemExit(main())
