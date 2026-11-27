# -*- coding: utf-8 -*-
"""The principal linkage under single-setting variations.

    python3 -m analysis.sensitivity -v
    python3 -m analysis.sensitivity --only no_empty_fields

The whole study rests on one linkage run under one configuration
(:data:`analysis.link_all.PRINCIPAL_CONFIG`).  Each of that configuration's
settings was chosen for a reason set out in :mod:`analysis.link_all`, but a
reason is not evidence, and the first question a reviewer is entitled to ask is
what would have happened had a different reason prevailed.  This module answers
it by re-running the linkage with **one setting changed at a time** and printing
the same counts for each result.

Why one at a time
-----------------
A sweep over combinations would produce a larger table and a smaller amount of
information.  What is wanted here is attribution: if the share of pairs the two
lists describe differently moves, the reader should be able to say which choice
moved it.  Varying two things at once forfeits that, and the settings are not
independent enough for a factorial design to be honest about interactions.

The variants
------------
``base``
    the configuration the paper uses.  Not re-run: the numbers are read from
    the pair file :mod:`analysis.link_all` wrote, so that this table and
    :mod:`analysis.aggregate` cannot disagree about the study's own result.
``no_empty_fields``
    a strict tightening.  Removes ``allow_empty_*``, so a Jasenovac-list record
    that leaves the father's name, birth year or birth place blank can no
    longer be linked on the strength of the fields it does state.  This is the
    variant that removes the name-only pairs, and the counts that survive it
    are the most defensible in the study.
``blanks_forgiven_on_the_list_side``
    a partial tightening: a blank or an unknown marker (``Nn``, ``Nepoznato``)
    is forgiven only in the Jasenovac-list record, never in the register's, so
    a register silence against a value the list states refuses the pair.  Two
    blanks still agree.  Sits between the paper's rule and ``no_empty_fields``,
    and its pairs are a subset of the paper's.  Added 2026-09-27.
``no_alternative_readings``
    removes ``allow_alternative_*``, so a value that appears only among the
    contested readings the Jasenovac list preserves for a person no longer
    satisfies a comparison.  Isolates how much of the linkage depends on that
    unusual feature of the source.
``birth_year_tolerance_1`` ... ``birth_year_tolerance_5``
    loosenings, one per year of slack, so that the tolerance is reported as a
    curve rather than as two points.  A year or two is roughly the scale of the
    transcription and reckoning errors visible in both lists, and the reason for
    carrying the sweep all the way to five is age heaping: both lists round ages
    heavily onto multiples of five (:mod:`analysis.age_heaping` measures how
    heavily), and a birth year derived from a rounded age is displaced by up to
    two or three years, with the worst case at the midpoint between two
    attractors.  A tolerance of five is therefore the width at which every
    heaping-induced displacement is inside the window, and running the
    intermediate values is what shows whether the pairs arrive gradually, as a
    spread of small errors would, or in a step, as heaping would.  These add
    pairs; the question they all answer is whether the pairs they add behave
    like the ones already there.
``no_name_normalization``
    the strictest variant of all.  Turns off both the orthographic folding and
    the order-insensitive comparison of name parts, so names must agree as
    printed.  A lower bound on the linkage, and a measure of how much of it the
    normalization is responsible for.

What is counted, and what is not
--------------------------------
Every variant is summarized with the same three-way place comparison the rest
of the package uses (:mod:`analysis.aggregate`): both lists at the Jasenovac sites,
the register naming another place, the register naming no place.  No variant is
called better or worse than another, and no variant's numbers are presented as
a correction to the paper's.  The point of the table is its *spread*: a finding
that survives all six rows is a finding about the sources, and one that does
not is a finding about the configuration.

Several equally qualified counterparts
--------------------------------------
Where a Jasenovac-list record has several register records that satisfy every
comparison equally, the principal linkage keeps all of them (``match_all``), so
no counterpart is chosen and nothing rests on a sort order.  What is reported
at the foot of this module is how many records have several, and for how many
of those the counterparts do not all place the death alike -- which is why the
paper counts differences by pair and by person.

Until 2026-09-28 this section described a tie-break the linkage no longer
makes: it re-ran the linkage "with every candidate kept", which since
``match_all`` became the published setting was the published linkage itself,
and bracketed a choice that did not exist -- reporting 3,265 counterparts as
"discarded" that were all in the published pairs.  It was dropped by the
author's decision on the inquiry of that day.

One further pair of columns is reported, and it is the only place in this
package where the variants can be told apart on anything but size.  The
Jasenovac list declares its own sources per record, so a record naming the 1964
register is asserting -- from outside this code -- that a counterpart exists.
Each variant is scored on how many of those assertions it satisfies and on what
share of its own links were asserted.  A loosening that raises the first while
holding the second is finding people; one that raises the first by lowering the
second is finding names.  :mod:`analysis.declared_provenance` sets the measure
out in full, including the three reasons it is a floor and not an estimate.

Cost
----
Nine full linkages of 83,837 records against 657,101: eight variants and the
tie-break bracket.  There are nine variant rows, but the ``base`` row is the
paper's own configuration and is read from the pair file
:mod:`analysis.link_all` already wrote rather than recomputed.  This is by far
the most expensive script in the package; ``--only`` runs a subset while
iterating, and
a partial run says so in its own report rather than quietly printing a table
with columns missing.  ``--only`` does not skip the tie-break bracket: it
measures the published configuration and nothing else, so there is no subset of
it to run.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Set

from linkkit import keys
from linkkit.config import LinkConfig
from linkkit.linkage import link_records

from analysis import pairs as pairs_module
from analysis import parallel
from analysis import runner
from analysis.aggregate import (PLACE_AGREES, PLACE_HEADINGS, PLACE_ORDER,
                                PLACE_OTHER, PLACE_SILENT, place_relation)
from analysis.declared_provenance import REGISTER_TAG, canonical_tags as declared_tags
from analysis.link_all import PRINCIPAL_CONFIG

Record = Dict[str, object]

#: The name of the variant that is read from disk rather than recomputed.
BASE = "base"

#: The birth-year slacks swept, in years.  Zero is the paper's own
#: configuration and is the :data:`BASE` row, so this tuple plus that row is the
#: full sweep from 0 to 5.  Five is not arbitrary: see "The variants" above.
BIRTH_YEAR_TOLERANCES = (1, 2, 3, 4, 5)

#: One question per row of the sweep.  They are written out rather than
#: generated because only two of the five are asking anything different: the
#: first, which is whether a tolerance helps at all, and the last, which is the
#: only width at which age heaping is fully inside the window.  The three in
#: between are there to show the shape of the curve between those two.
_TOLERANCE_QUESTIONS = {
    1: "do the pairs a one-year tolerance adds behave like the rest?",
    2: "and at two years?",
    3: "and at three years?",
    4: "and at four years?",
    5: "and at five years, the width at which no age rounded to a multiple "
       "of five can put a birth year outside the window?",
}


@dataclass(frozen=True)
class Variant:
    """One single-setting change, and the sentence that justifies asking."""

    name: str
    #: The keyword changes handed to :meth:`linkkit.config.LinkConfig.but`.
    #: Empty for :data:`BASE`, which is not recomputed at all.
    changes: Dict[str, object]
    #: ``"tighter"``, ``"looser"`` or ``"the paper"`` -- printed next to the
    #: row so that a reader can see at a glance which direction a column moved
    #: the linkage in without having to remember what each switch does.
    direction: str
    question: str

    def config(self) -> LinkConfig:
        return PRINCIPAL_CONFIG.but(**self.changes)


#: In the order they are printed: tightenings first, the paper's configuration
#: in the middle, loosenings last, so that the table reads as a scale.
VARIANTS: List[Variant] = [
    Variant(
        "no_name_normalization",
        {"prepare_names": False, "sort_name_parts": False},
        "tighter",
        "how much of the linkage does the name folding account for?"),
    Variant(
        "blanks_forgiven_on_the_list_side",
        {"empty_forgiven_on_left_only": True},
        "tighter",
        "what survives if only the list's blanks are forgiven, never the register's?"),
    Variant(
        "no_empty_fields",
        {"allow_empty_father_name": False,
         "allow_empty_birth_year": False,
         "allow_empty_birth_place": False},
        "tighter",
        "what survives if a blank field can no longer be tolerated?"),
    Variant(
        "no_alternative_readings",
        {"allow_alternative_father_name": False,
         "allow_alternative_birth_year": False,
         "allow_alternative_birth_place": False},
        "tighter",
        "how much rests on the list's own contested readings?"),
    Variant(BASE, {}, "the paper", "the configuration every other result uses"),
] + [
    # The base row is itself the zero of this sweep -- PRINCIPAL_CONFIG sets
    # max_birth_year_difference=0 -- so the six tolerances 0 to 5 are reported
    # by five rows plus the paper's own.  Generated rather than written out
    # because a hand-written row would be one more place for the width and the
    # label to fall out of step.
    Variant(
        f"birth_year_tolerance_{width}",
        {"max_birth_year_difference": width},
        "looser",
        _TOLERANCE_QUESTIONS[width])
    for width in BIRTH_YEAR_TOLERANCES
] + [
    # Added 2026-09-28 at the author's request.  The linkage compares names
    # exactly; this row measures what that costs, by allowing the folded names
    # to differ by one edit (Levenshtein distance 1) with everything else as
    # published.  It is a measurement, not a candidate for adoption: the rule
    # stays deterministic and exact.
    Variant(
        "names_within_one_edit",
        {"fuzzy_method": "ld", "fuzzy_threshold": 1,
         "deletion_blocking": True},
        "looser",
        "what does exact name comparison cost against names one edit apart?"),
]

VARIANTS_BY_NAME = {v.name: v for v in VARIANTS}


def summarize(pairset: pairs_module.PairSet, jms_records: Sequence[Record],
              register: Sequence[Record], config: LinkConfig) -> Dict[str, object]:
    """The same counts for every variant, computed the same way.

    Deliberately a small set.  A sensitivity table that reports everything is
    unreadable, and the numbers below are the ones the paper actually quotes:
    how big the linkage is, how much of each list it reaches, how the
    three-way place comparison falls out, and how many of the pairs rest on
    nothing but a name.
    """
    resolved = list(pairset.resolve(jms_records, register))
    place_counts: Counter = Counter()
    name_only = 0
    differing_secure = 0
    declared_linked = set()
    for jms_rec, register_rec, _row in resolved:
        relation = place_relation(register_rec)
        place_counts[relation] += 1
        stated = keys.compared_fields(jms_rec, register_rec, config)
        if not stated:
            name_only += 1
        elif relation == PLACE_OTHER and len(stated) >= 2:
            differing_secure += 1
        if REGISTER_TAG in declared_tags(jms_rec):
            declared_linked.add(str(jms_rec["record_id"]))

    total = len(resolved)
    named = place_counts.get(PLACE_AGREES, 0) + place_counts.get(PLACE_OTHER, 0)
    distinct_left = len({str(j["record_id"]) for j, _m, _r in resolved})
    declarers = sum(1 for r in jms_records if REGISTER_TAG in declared_tags(r))
    return {
        # The two columns that make this a trade-off table rather than a list
        # of sizes.  See analysis.declared_provenance: a Jasenovac-list record
        # naming the register among its sources is an assertion, made outside
        # this code, that a counterpart exists.  A looser configuration should
        # find more of them (the first figure rises) without diluting the
        # linkage with records that assert nothing (the second holds up).  A
        # loosening that moves the first up and the second down is buying
        # links the sources do not vouch for.
        "declared_links_found": len(declared_linked),
        "pct_of_declared_links_found": runner.pct(len(declared_linked), declarers, 2),
        "pct_of_linked_records_that_declare_the_register":
            runner.pct(len(declared_linked), distinct_left, 2),
        "pairs": total,
        "distinct_jasenovac_records": distinct_left,
        "distinct_register_records": len({str(m["record_id"]) for _j, m, _r in resolved}),
        "share_of_the_jasenovac_list_pct":
            runner.pct(distinct_left, len(jms_records), 2),
        "place_comparison": {name: place_counts.get(name, 0) for name in PLACE_ORDER},
        "pairs_where_the_register_names_a_place": named,
        "the_register_names_another_place_pct_of_those":
            runner.pct(place_counts.get(PLACE_OTHER, 0), named, 2),
        "pairs_resting_on_the_name_alone": name_only,
        "pairs_resting_on_the_name_alone_pct": runner.pct(name_only, total, 2),
        "differences_resting_on_at_least_two_corroborating_fields": differing_secure,
        "configuration": config.label(),
    }


def several_counterparts(pairset, jms_records: Sequence[Record],
                         register: Sequence[Record]) -> Dict[str, object]:
    """Records with more than one qualifying counterpart, from the PUBLISHED
    pairs, which keep every one (see "Several equally qualified counterparts"
    in the module docstring)."""
    offers: Dict[str, Set[str]] = defaultdict(set)
    candidates: Counter = Counter()
    for jms_rec, register_rec, _row in pairset.resolve(jms_records, register):
        record_id = str(jms_rec["record_id"])
        offers[record_id].add(place_relation(register_rec))
        candidates[record_id] += 1
    several = sum(1 for n in candidates.values() if n > 1)
    return {
        "candidate_pairs": len(pairset.links()),
        "list_records_linked": len(offers),
        "list_records_with_more_than_one_candidate": several,
        "pct_of_linked_list_records": runner.pct(several, len(offers), 2),
        "records_whose_candidates_do_not_all_place_the_death_alike":
            sum(1 for relations in offers.values() if len(relations) > 1),
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = runner.parser(__doc__)
    ap.add_argument("--only", action="append", metavar="VARIANT",
                    help="Run only this variant; repeatable. 'base' is always "
                         "included, because every other column is read against "
                         "it. For iteration only: a partial run is marked as "
                         "such in its own report.")
    args = ap.parse_args(argv)
    run = runner.Run("sensitivity", args)

    wanted = set(args.only or ())
    unknown = wanted - set(VARIANTS_BY_NAME)
    if unknown:
        raise SystemExit(
            f"unknown variant(s): {', '.join(sorted(unknown))}\n"
            f"known: {', '.join(VARIANTS_BY_NAME)}")
    selected = [v for v in VARIANTS if not wanted or v.name in wanted or v.name == BASE]

    jms_records = run.corpus.jms()
    register = run.corpus.mg64()

    # The variants are independent re-links of the same two lists, formed by
    # forked workers (analysis.parallel) and then summarized here in order.
    to_link = [v for v in selected if v.name != BASE]
    for variant in to_link:
        run.log(f"{variant.name}: linking {len(jms_records):,} x "
                f"{len(register):,}")
    linked = dict(zip((v.name for v in to_link), parallel.map_in_order(
        lambda v: pairs_module.from_result(
            "jms", "mg64",
            link_records(jms_records, register, v.config().but(verbose=run.verbose))),
        to_link)))

    results: Dict[str, Dict[str, object]] = {}
    for variant in selected:
        if variant.name == BASE:
            # Read, not recomputed.  The study's own numbers must come from
            # the file every other analysis reads, or this table would be
            # comparing the variants against a second, separately computed
            # base that could differ from the published one without anybody
            # noticing.
            pairset = pairs_module.load(run.paths, "jms", "mg64")
            run.log(f"{BASE}: read {len(pairset.links()):,} links from "
                    f"{pairset.path}")
        else:
            pairset = linked[variant.name]
            run.log(f"{variant.name}: {len(pairset.links()):,} links")
        results[variant.name] = summarize(
            pairset, jms_records, register, variant.config())
        results[variant.name]["changes"] = dict(variant.changes)
        results[variant.name]["direction"] = variant.direction

    bracket = several_counterparts(
        pairs_module.load(run.paths, "jms", "mg64"), jms_records, register)

    run.stats["variants"] = results
    run.stats["base_configuration"] = PRINCIPAL_CONFIG.describe()
    run.stats["variants_not_run"] = sorted(
        set(VARIANTS_BY_NAME) - {v.name for v in selected})
    run.stats["the_choice_among_equally_qualified_counterparts"] = bracket

    _write_report(run, selected, results, bracket)
    return run.write()


def _write_report(run, selected, results, bracket):
    """The human-readable half.  Kept apart so ``main`` stays readable."""
    report = run.report
    base = results.get(BASE, {})

    report.paragraph(
        "The principal linkage re-run with one setting changed at a time. No "
        "column is a correction to any other, and none of them is offered as "
        "a better answer than the configuration the paper uses; the table is "
        "here so that a reader can see how far each result depends on a "
        "choice that could reasonably have gone the other way.")
    report.paragraph(
        "As everywhere else in this package, 'the register names another "
        "place' records that two compilations say different things. It does "
        "not record that either of them is mistaken, and that remains true in "
        "every column below.")

    report.heading("what each variant changes")
    report.table(
        ["variant", "direction", "the question it answers"],
        [[v.name, v.direction, v.question] for v in selected])

    report.heading("the linkage under each variant")
    report.blank()
    report.table(
        ["variant", "pairs", "list records", "% of list", "register records",
         "name only"],
        [[v.name, results[v.name]["pairs"],
          results[v.name]["distinct_jasenovac_records"],
          results[v.name]["share_of_the_jasenovac_list_pct"],
          results[v.name]["distinct_register_records"],
          results[v.name]["pairs_resting_on_the_name_alone"]]
         for v in selected])
    report.paragraph(
        "'Name only' counts pairs for which the Jasenovac list states none of "
        "the three corroborating fields, so that nothing beyond the name was "
        "compared. For common South-Slavic names such a pair is a homonym at "
        "least as often as a person, and the no_empty_fields variant exists "
        "to show what the study looks like without them.")

    report.heading("the place comparison under each variant")
    report.blank()
    report.table(
        ["variant"] + [PLACE_HEADINGS[name] for name in PLACE_ORDER]
        + ["names a place", "another place %"],
        [[v.name]
         + [results[v.name]["place_comparison"][name] for name in PLACE_ORDER]
         + [results[v.name]["pairs_where_the_register_names_a_place"],
            results[v.name]["the_register_names_another_place_pct_of_those"]]
         for v in selected])
    report.paragraph(
        "The last column is the one to read across. It is the share of the "
        "pairs where both sources name a place for which the two places are "
        "not the same, and it is the quantity every other analysis in the "
        "package is built on. Its denominator is the 'names a place' column "
        "beside it, never the pair count.")

    if base:
        report.blank()
        report.line("the same column, as a difference from the paper's "
                    "configuration:")
        report.blank()
        base_rate = base["the_register_names_another_place_pct_of_those"]
        report.table(
            ["variant", "another place %", "difference from base (pp)"],
            [[v.name, results[v.name]["the_register_names_another_place_pct_of_those"],
              None if (base_rate is None
                       or results[v.name]["the_register_names_another_place_pct_of_those"] is None)
              else round(results[v.name]["the_register_names_another_place_pct_of_those"]
                         - base_rate, 2)]
             for v in selected])

    report.heading("what each variant buys, against the list's own assertions")
    report.paragraph(
        "A bigger linkage is not a better one, and the tables above cannot "
        "tell the two apart. This one can, because it uses evidence from "
        "outside the matcher. The Jasenovac list names, for each of its "
        "records, the compilations that record was drawn from, and one of them "
        "is the 1964 register; where it names the register it is asserting "
        "that a counterpart exists. analysis.declared_provenance sets out what "
        "that assertion is worth and where it falls short.")
    report.paragraph(
        "Read the two rightmost columns together. 'Found' is the share of "
        "those assertions the variant satisfies, and a loosening should raise "
        "it. 'Declared' is the share of the variant's own linked records that "
        "made the assertion in the first place, and a loosening that is "
        "finding people rather than name coincidences should not lower it "
        "much. A variant that gains on the first while losing on the second "
        "is buying links the sources do not vouch for.")
    report.blank()
    report.table(
        ["variant", "direction", "list records", "declared links found",
         "found %", "declared %"],
        [[v.name, results[v.name]["direction"],
          results[v.name]["distinct_jasenovac_records"],
          results[v.name]["declared_links_found"],
          results[v.name]["pct_of_declared_links_found"],
          results[v.name]["pct_of_linked_records_that_declare_the_register"]]
         for v in selected])
    # The levels above answer "how big" and "how well vouched for"; they do not
    # answer "what did the change itself bring in", which is the question that
    # decides a setting.  A variant that adds a thousand records of which none
    # carries a declaration, and one that adds a thousand of which all do, can
    # print almost the same 'declared %' -- the base is large enough to absorb
    # either.  The margin is therefore computed here rather than left to a
    # reader with a calculator.
    report.blank()
    report.line("the same, restricted to the records the variant changes:")
    report.blank()
    margin_rows = []
    for v in selected:
        if v.name == BASE:
            continue
        d_records = (results[v.name]["distinct_jasenovac_records"]
                     - base["distinct_jasenovac_records"])
        d_declared = (results[v.name]["declared_links_found"]
                      - base["declared_links_found"])
        margin_rows.append(
            [v.name, results[v.name]["direction"], d_records, d_declared,
             # Both deltas carry the same sign, so the ratio is a share in
             # either direction: of the records a loosening adds, or of the
             # records a tightening gives up, this many declare the register.
             runner.pct(abs(d_declared), abs(d_records), 1)])
    report.table(
        ["variant", "direction", "list records vs base",
         "declared links found vs base", "declared %"],
        margin_rows)
    report.paragraph(
        "The last column is the share of the records a variant adds, or gives "
        "up, that carry the list's own declaration that the register holds a "
        "counterpart. Read it against the 'declared %' of the base row above: "
        "a loosening whose margin is far below the base is adding records "
        "unlike the ones already linked.")
    run.stats["margins"] = {
        row[0]: {"list_records_vs_base": row[2],
                 "declared_links_found_vs_base": row[3],
                 "pct_of_changed_records_that_declare_the_register": row[4]}
        for row in margin_rows}
    report.paragraph(
        "Neither percentage is a recall or a precision figure and neither "
        "should be quoted as one. 'Found %' is a floor: a declaration names a "
        "source and not a counterpart entry, and the 1964 canvass did not "
        "reach every person the list names, so no configuration could reach "
        "100. What makes the column usable is that the floor is computed "
        "identically for every row, so the comparison down the column is "
        "sound even though the level is not.")

    report.heading("the differences that rest on more than a name")
    report.paragraph(
        "Pairs where the register names another place and the Jasenovac list "
        "states at least two of the three corroborating fields, so that the "
        "two records are hard to mistake for two different people. This is "
        "the count analysis.adjudicate reports in full for the paper's "
        "configuration; here it is repeated for each variant, because a "
        "difference count that changed sharply with the settings would be a "
        "property of the matcher rather than of the sources.")
    report.paragraph(
        "The no_empty_fields row reads 100%, and the obvious explanation for "
        "that is not the right one. It is tempting to say the row is a "
        "tautology -- that the variant requires all three fields, so every "
        "pair it makes is securely identified by construction -- and this "
        "report used to say exactly that. It is false. Turning off the "
        "one-sided blank tolerance stops a blank on one side being excused "
        "against a value on the other, but the father's name and the birth "
        "place are compared by string equality, and two blanks are equal: a "
        "pair blank on both sides of a field still passes it, and still "
        "states nothing. Only the birth year behaves as the name of the "
        "variant suggests, because a blank year is not read as a year and so "
        "cannot equal another blank one. The 100% is therefore an "
        "observation about these two sources and not a theorem, and it would "
        "stop being 100% if a pair blank on both sides of two fields ever "
        "differed on the place.")
    report.blank()
    report.table(
        ["variant", "differences", "of which securely identified", "%"],
        [[v.name, results[v.name]["place_comparison"][PLACE_OTHER],
          results[v.name]["differences_resting_on_at_least_two_corroborating_fields"],
          runner.pct(
              results[v.name]["differences_resting_on_at_least_two_corroborating_fields"],
              results[v.name]["place_comparison"][PLACE_OTHER], 2)]
         for v in selected])

    report.heading("several equally qualified counterparts")
    report.paragraph(
        "Where a Jasenovac-list record has several register records that "
        "satisfy every comparison equally well, the linkage keeps all of "
        "them; none is chosen. The counts below say how often that happens "
        "and how often the counterparts disagree with each other about the "
        "place of death, which is why differences are counted both by pair "
        "and by person.")
    report.blank()
    report.kv("list records linked", bracket["list_records_linked"])
    report.kv("  with more than one qualifying counterpart",
              bracket["list_records_with_more_than_one_candidate"],
              f"{bracket['pct_of_linked_list_records']}% of them")
    report.kv("  where those counterparts do not place the death alike",
              bracket["records_whose_candidates_do_not_all_place_the_death_alike"])

    if run.stats["variants_not_run"]:
        report.heading("variants not run")
        report.paragraph(
            "This run was restricted with --only, so the table above is "
            "incomplete. A run that produces a published figure should not "
            "use --only.")
        for name in run.stats["variants_not_run"]:
            report.line(f"  {name}")


if __name__ == "__main__":
    raise SystemExit(main())
