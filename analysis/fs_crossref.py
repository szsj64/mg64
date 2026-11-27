# -*- coding: utf-8 -*-
"""Probabilistic re-run and its overlap with the deterministic one.

    python3 -m analysis.fs_crossref -v
    python3 -m analysis.fs_crossref --only jms__mg64

Every count this study publishes comes from a deterministic linkage: two
records are paired when the fields the sparser of them states agree with the
other's, and nothing is paired on a score.  That choice is defended in
:mod:`analysis.link_all` on two grounds -- each pair can be re-derived by hand
from the two printed records, and one configuration can be applied unchanged to
ten very unlike sources.  Neither ground is an argument that the pairs are
*right*, and a reader is entitled to ask what a method built on a different
principle would make of them.

This module asks.  It re-runs each of the seventeen linkages through the same
library in its Fellegi--Sunter mode (:mod:`linkkit.fellegisunter`), which scores
every candidate pair by the summed log2 likelihood ratio of its field
agreements, with the per-field ``m`` and ``u`` probabilities estimated by EM on
the candidate set itself, and cuts the scores into three zones at
:data:`~linkkit.config.DEFAULT_FS_UPPER_THRESHOLD` and
:data:`~linkkit.config.DEFAULT_FS_LOWER_THRESHOLD`.  It then reports, for each
deterministic pair, which zone the model put it in.

Nothing here re-links anything.  No number elsewhere in the package moves
because of this file, and the pair files are not touched.  The output is a
second opinion, reported as one.

Four things a reader should know before reading the table
---------------------------------------------------------
**The model has no notion of an alternative reading.**  In the principal
linkage this accounts for nearly the whole of the disagreement between the two
methods, so it is the first thing to say rather than the last.  The
deterministic rule may
satisfy a comparison with a value that appears among the variant readings a
source preserves for a person rather than in its headline field.  The model
compares the headline fields, so the same pair reaches it looking like a pair
whose fields disagree, and it is scored down accordingly.  The report therefore
splits every linkage in two, and the two halves behave completely differently.
Neither half is being called correct.

**The model is not being asked about the name.**  Both runs use the same
blocking key, which is the folded name, so within a block the two names are
equal by construction and the name's comparison level is 1 for every candidate.
EM therefore estimates ``m`` and ``u`` for that level as very nearly the same
number and the name contributes a weight of very nearly zero.  What the model
is weighing is the three corroborating fields, and only those.  That is a real
limit on how independent this check is, and it is stated here rather than left
to be inferred from the weights table further down.

**A threshold of eight is a threshold of two fields, in all but one linkage.**
With the name worth nothing, a pair's score is the sum of the weights of the
corroborating fields *both* records state.  In sixteen of the seventeen
linkages no single field is worth eight, so a pair on which the model had one
field to weigh cannot be endorsed, and a pair on which it had none scores near
zero and falls below the band entirely.  The exception is the father's name in
``miletic__mg64``, which the fit values at 8.25 because the rosters and the
register agree on it far more often than chance and the register states it for
almost everybody: there, and only there, one field can carry a pair over the
line on its own.  That is the model reporting what the data are like rather
than a leak in the threshold, and it is named here so that the linkage's higher
endorsement rate is not read as agreement between the two methods about
individual pairs.

Everywhere else, needing two fields is a property of the threshold and not of
the pairs it refuses, and it is
most of why the sparse cross-reference sources record such low endorsement rates
below: a cross-reference pair is let through on the folded name alone precisely
where the smaller source states none of the corroborating fields, so those are
the pairs a sparse source contributes most of, they give the model one field or
none, and its endorsement rate can only be near zero.  The report
therefore prints, for every linkage, how many fields the model actually had, and
the rate among the pairs where it had at least two.  That second rate is the one
worth reading.  It is not zero everywhere the first one is, and where it *is*
zero the reason is in the weights rather than in the pairs.  m and u are
estimated per linkage, so a field whose stated values are common in one source
earns less there than the same field earns elsewhere, and in several of the
seventeen linkages the fields do not add up to eight even when all of them agree
-- meaning no pair in those linkages could have been endorsed at any score.
:func:`score_ceiling` computes that number and the report tables it, because
otherwise those zeros read as verdicts and they are not verdicts.  How many
linkages are in that position is not written down here: it is a property of the
current fit and it has already changed once, when the Romano loader was
corrected and two linkages left the set.

**Every candidate is kept, in both zones.**  The question here is what the model
makes of *each* deterministic pair, which needs each pair's own score; a
winner-take-all selection would report some pairs as unendorsed only because a
sibling candidate outscored them.  A consequence is that the model's own link
count is not comparable with the deterministic one pair for pair, so the table
also gives the distinct left-hand records each run reached, which is.

Cost
----
Seventeen linkages, the register grouped nine times, EM over every candidate
pair.  Comparable to :mod:`analysis.link_all`.  ``--only`` runs a subset while
iterating and a partial run says so in its own report.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Dict, List, Optional, Sequence, Set, Tuple

from linkkit import fellegisunter
from linkkit.config import LinkConfig
from linkkit.linkage import link_records

from analysis import pairs as pairs_module
from analysis import parallel
from analysis import runner
from analysis.link_all import PRINCIPAL_CONFIG, linkages

Record = Dict[str, object]
IdPair = Tuple[str, str]

#: The three verdicts a deterministic pair can receive from the model, in the
#: order they are printed.  ``BELOW`` is deliberately not called "rejected":
#: the model scored the pair below the band in which it is willing to express
#: an opinion at all, which is not the same as an opinion against it.
ENDORSED = "at_or_above_the_upper_threshold"
REVIEW = "in_the_review_band"
BELOW = "below_the_review_band"
VERDICT_ORDER = (ENDORSED, REVIEW, BELOW)

VERDICT_HEADINGS = {
    ENDORSED: "endorsed",
    REVIEW: "review band",
    BELOW: "below the band",
}

#: The linkage the report goes into detail on.  The others get one row in each
#: table; this one also gets the estimated weights and the comparison with what
#: the model links on its own, because it is the linkage every headline number
#: in the paper comes from.
PRINCIPAL = "jms__mg64"

#: Below this many weighable fields a pair cannot reach the upper threshold,
#: because no single field's agreement weight comes to eight.  Used only to
#: pick the denominator of the rate the report asks the reader to look at; it
#: is not a filter and no pair is dropped because of it.
WEIGHABLE = 2


def fs_config(config: LinkConfig, verbose: bool) -> LinkConfig:
    """The probabilistic counterpart of a deterministic configuration.

    Only three settings change, and each for a reason given in the module
    docstring: the mode itself, keeping every candidate rather than the best,
    and the verbosity of the run.  Everything else -- which fields are
    compared, how names are folded, the birth-year tolerance -- is carried over
    untouched, so that a difference in the results is a difference between the
    two decision rules and not between two sets of settings.
    """
    return config.but(fs_mode=True, match_all=True, verbose=verbose)


def _zones(pairset: pairs_module.PairSet) -> Tuple[Set[IdPair], Set[IdPair]]:
    """``(links, review)`` as sets of identifier pairs."""
    return ({(r.left_id, r.right_id) for r in pairset.links()},
            {(r.left_id, r.right_id) for r in pairset.review()})


def _verdicts(deterministic: Set[IdPair], fs_links: Set[IdPair],
              fs_review: Set[IdPair]) -> Dict[IdPair, str]:
    """Which zone the model put each deterministic pair in."""
    out: Dict[IdPair, str] = {}
    for pair in deterministic:
        if pair in fs_links:
            out[pair] = ENDORSED
        elif pair in fs_review:
            out[pair] = REVIEW
        else:
            out[pair] = BELOW
    return out


def _split_row(counts: Counter) -> Dict[str, object]:
    """One part of a split of the pairs, as it goes into the stats."""
    total = sum(counts.values())
    return {
        "pairs": total,
        "by_verdict": {name: counts.get(name, 0) for name in VERDICT_ORDER},
        "endorsed_pct": runner.pct(counts.get(ENDORSED, 0), total, 2),
    }


def weighable_fields(left: Record, right: Record, config: LinkConfig) -> int:
    """How many corroborating fields the model actually had for this pair.

    The comparison vector always carries the name and carries a corroborating
    field only when *both* records state it, so this is the vector's length
    less one.  It is not the same quantity as
    :func:`linkkit.keys.stated_fields`, which the rest of the package tiers by:
    that one asks what the left record states, which under ``allow_empty_*`` is
    what had to agree, whereas this one also requires the right record to have
    said something.  The two differ for a handful of pairs matched through an
    alternative reading, where a source's headline field is blank but its
    variant readings are not.  The distinction is small and it is the reason
    this report tiers by its own measure rather than reusing the study's.
    """
    return len(fellegisunter.compute_comparison_vector(left, right, config)) - 1


#: Any weight line: field, level, how many levels that field has, weight.
_WEIGHT_LINE = re.compile(r"^(\w+) level (\d+)/(\d+): .*weight=([-+][\d.]+)$")


def field_weights(estimation_lines: Sequence[str]) -> Dict[Tuple[str, int], float]:
    """``(field, level) -> weight``, the log2 ratio each level adds to a score."""
    out: Dict[Tuple[str, int], float] = {}
    for line in estimation_lines:
        found = _WEIGHT_LINE.match(line.strip())
        if found:
            out[(found.group(1), int(found.group(2)))] = float(found.group(4))
    return out


def score_distribution(pairs, config: LinkConfig,
                       estimation_lines: Sequence[str]) -> List[Dict[str, object]]:
    """How the model scores the pairs the deterministic rule formed.

    ``pairs`` yields ``(left_record, right_record, formed_through_a_variant)``.
    Each pair is scored exactly as the model scores a candidate -- the sum of
    the fitted weights of the fields its comparison vector carries
    (:func:`linkkit.fellegisunter.compute_comparison_vector`) -- and the
    scores are counted at each distinct value, split by whether the rule
    needed a variant reading.  Added 2026-10-03 for the figure of the
    probabilistic cross-check: the scores sit on a few dozen points, both
    thresholds fall in empty gaps, and pairs formed through a variant reading
    score low because the model sees only printed values.
    """
    weights = field_weights(estimation_lines)
    counts: Dict[float, Counter] = {}
    for left_rec, right_rec, via in pairs:
        vector = fellegisunter.compute_comparison_vector(left_rec, right_rec, config)
        value = round(sum(weights.get((name, level), 0.0)
                          for name, level, _n in vector), 4)
        counts.setdefault(value, Counter())[bool(via)] += 1
    return [{"score": value,
             "formed_without_an_alternative_reading": counts[value].get(False, 0),
             "formed_through_an_alternative_reading": counts[value].get(True, 0)}
            for value in sorted(counts)]


def attainable_scores(estimation_lines: Sequence[str]) -> List[float]:
    """Every score a pair in this linkage could possibly be given.

    A pair's score is a sum of per-field weights, one term per field the
    comparison vector carries, and a field is either absent from the vector or
    present at one of its levels.  With a handful of fields and two or three
    levels each, the set of reachable sums is small and finite -- it is not a
    continuum -- so the scores do not spread out along the axis but sit on a few
    dozen isolated points.

    Enumerated over *all* fields, including those the vector always carries.
    That admits a few sums no real pair can reach, which is the safe direction:
    a superset of the reachable scores can only narrow the gaps reported by
    :func:`threshold_band`, never widen them.
    """
    by_field: Dict[str, List[float]] = {}
    for line in estimation_lines:
        found = _WEIGHT_LINE.match(line.strip())
        if found:
            by_field.setdefault(found.group(1), []).append(float(found.group(4)))
    # 0.0 is the field's contribution when the vector omits it.
    choices = [[0.0] + weights for weights in by_field.values()]
    sums = {0.0}
    for field_choices in choices:
        sums = {round(total + choice, 6)
                for total in sums for choice in field_choices}
    return sorted(sums)


def threshold_band(scores: Sequence[float],
                   threshold: float) -> Dict[str, Optional[float]]:
    """The range of thresholds that would put every pair where this one does.

    A threshold decides by ``score >= threshold``, so moving it changes no
    verdict until it crosses a score some pair can actually reach.  Given the
    scores from :func:`attainable_scores`, this returns the open-below,
    closed-above interval around ``threshold`` inside which every value sorts
    the pairs identically: ``above`` is the lowest reachable score the threshold
    still admits, ``below`` is the highest one it excludes, and any threshold in
    between yields the same three zones and therefore the same table.

    This is the answer to what a particular threshold is doing to the results.
    Where the interval is wide, the number chosen is not carrying the finding:
    a reader who preferred a different convention would land on the same
    counts.  ``None`` on either side means no reachable score lies that way, so
    the threshold could be moved arbitrarily far in that direction.
    """
    below = [score for score in scores if score < threshold]
    above = [score for score in scores if score >= threshold]
    return {
        "threshold": threshold,
        "below": max(below) if below else None,
        "above": min(above) if above else None,
        "width": round(min(above) - max(below), 4) if below and above else None,
    }


def score_ceiling(estimation_lines: Sequence[str]) -> float:
    """The highest score any pair in this linkage could possibly reach.

    A field contributes its agreement weight when both records state it and
    agree, and nothing at all when either record is silent, so the best a pair
    can do is to state and agree on every field whose agreement weight is
    positive.  A field the model priced negatively even on agreement -- which
    happens when the values a source states are so common that agreeing on
    them is weaker evidence than the prior -- is better left unstated, so it is
    not counted here.

    The number matters because it is compared with the upper threshold.  Where
    it falls short of it, no pair in that linkage could have been endorsed
    however many of its fields agreed, and the linkage's zero is a fact about
    what its fields are worth rather than about its pairs.  Reported rather
    than left for a reader to add up from the weights by hand.

    The best level of a field is found by maximizing over the field's levels
    and not by looking for the line labeled ``level 1/1``.  It used to be the
    latter, which is right only while every field is binary.  Every published
    configuration here is binary -- no analysis sets ``fuzzy_method``, so a
    field either agrees or does not -- but ``fs_levels`` is a setting, and
    under three levels the top line reads ``level 2/2``, no line would have
    matched, the ceiling would have come out as zero, and the report would have
    announced in prose that nothing in the linkage could ever have been
    endorsed.  A latent bug that turns into a confident false sentence is worth
    removing even while it is latent.
    """
    best: Dict[str, float] = {}
    for line in estimation_lines:
        found = _WEIGHT_LINE.match(line.strip())
        if found:
            field, weight = found.group(1), float(found.group(4))
            best[field] = max(best.get(field, weight), weight)
    return round(sum(max(0.0, weight) for weight in best.values()), 4)


def _compare(run: runner.Run, linkage) -> Tuple[Dict[str, object], List[str]]:
    """Run one linkage probabilistically and compare it with the stored pairs.

    Returns the summary row and the estimated m/u parameters as printable
    lines.  Only the principal linkage's parameters are printed, but they are
    returned for every linkage rather than recomputed on demand, because
    recomputing them means running the most expensive linkage in the package a
    second time.
    """
    left = run.corpus.get(linkage.left)
    right = run.corpus.get(linkage.right)
    config = fs_config(linkage.config, run.verbose)

    stored = pairs_module.load(run.paths, linkage.left, linkage.right)
    stored_links = stored.links()
    deterministic, _ = _zones(stored)

    run.log(f"{linkage.name}: scoring {len(left):,} x {len(right):,}")
    result = link_records(left, right, config)
    scored = pairs_module.from_result(linkage.left, linkage.right, result)
    fs_links, fs_review = _zones(scored)

    verdicts = _verdicts(deterministic, fs_links, fs_review)
    counts = Counter(verdicts.values())

    # Two splits of the same pairs, both computed for every linkage because
    # neither explains the results on its own: how many fields the model had to
    # weigh, which bounds what it can possibly endorse, and whether the
    # deterministic rule needed an alternative reading, which the model has no
    # way to recognize.
    left_index = pairs_module.index(left)
    right_index = pairs_module.index(right)
    by_fields: Dict[int, Counter] = {}
    weighable: Dict[bool, Counter] = {True: Counter(), False: Counter()}
    split: Dict[bool, Counter] = {True: Counter(), False: Counter()}
    for stored_row in stored_links:
        verdict = verdicts[(stored_row.left_id, stored_row.right_id)]
        fields = weighable_fields(left_index[stored_row.left_id],
                                  right_index[stored_row.right_id], config)
        by_fields.setdefault(fields, Counter())[verdict] += 1
        weighable[fields >= WEIGHABLE][verdict] += 1
        split[bool(stored_row.via_alternative)][verdict] += 1

    # An FS link the deterministic run did not make falls into two very
    # different cases, and pooling them would hide the interesting one.  A
    # second candidate for a left record that is already linked is mostly the
    # model declining to choose where the deterministic rule chose; a candidate
    # for a record the deterministic run left unlinked is the model reaching
    # further than the rule did.
    linked_left = {left_id for left_id, _ in deterministic}
    extra = fs_links - deterministic
    extra_other_candidate = sum(1 for left_id, _ in extra if left_id in linked_left)

    row: Dict[str, object] = {
        "deterministic_pairs": len(deterministic),
        "deterministic_left_records": len(linked_left),
        "by_verdict": {name: counts.get(name, 0) for name in VERDICT_ORDER},
        "endorsed_pct": runner.pct(counts.get(ENDORSED, 0), len(deterministic), 2),
        "by_weighable_fields": {str(n): {name: by_fields[n].get(name, 0)
                                         for name in VERDICT_ORDER}
                                for n in sorted(by_fields)},
        "with_enough_fields_to_be_endorsable": _split_row(weighable[True]),
        "with_too_few_fields_to_be_endorsable": _split_row(weighable[False]),
        "formed_without_an_alternative_reading": _split_row(split[False]),
        "formed_through_an_alternative_reading": _split_row(split[True]),
        "model_links": len(fs_links),
        "model_left_records": len({left_id for left_id, _ in fs_links}),
        "model_review_pairs": len(fs_review),
        "model_links_the_deterministic_run_did_not_make": len(extra),
        "of_those_another_candidate_for_a_record_already_linked": extra_other_candidate,
        "of_those_for_a_record_the_deterministic_run_left_unlinked":
            len(extra) - extra_other_candidate,
        "candidate_pairs": result.stats.get("candidate_pairs"),
        "estimated_match_rate": result.stats.get("estimated_match_rate"),
        # Carried through from the estimator so that "ten EM iterations" is
        # a statement with evidence beside it rather than one to be taken on
        # trust.  See the docstring of :func:`linkkit.fellegisunter.em_estimate`.
        "largest_parameter_move_in_the_last_em_iteration":
            result.stats.get("largest_parameter_move_in_the_last_em_iteration"),
        "score_distribution": score_distribution(
            ((left_index[r.left_id], right_index[r.right_id], r.via_alternative)
             for r in stored_links), config, result.estimation_lines),
    }
    if linkage.name == PRINCIPAL:
        # How often the register places the death elsewhere, among the pairs
        # the model endorses and among the rest (the author, 2026-10-03): the
        # paper's headline rate, restricted to the pairs both methods accept.
        from analysis import aggregate
        place = {ENDORSED: Counter(), "not_endorsed": Counter()}
        for stored_row in stored_links:
            zone = (ENDORSED if verdicts[(stored_row.left_id, stored_row.right_id)] == ENDORSED
                    else "not_endorsed")
            place[zone][aggregate.place_relation(right_index[stored_row.right_id])] += 1
        row["the_register_names_another_place"] = {
            ("endorsed" if zone == ENDORSED else zone): {
                "pairs_where_the_register_names_a_place":
                    c[aggregate.PLACE_AGREES] + c[aggregate.PLACE_OTHER],
                "the_register_names_another_place": c[aggregate.PLACE_OTHER],
                "pct": runner.pct(c[aggregate.PLACE_OTHER],
                                  c[aggregate.PLACE_AGREES] + c[aggregate.PLACE_OTHER], 2)}
            for zone, c in place.items()}
    run.log(f"{linkage.name}: {counts.get(ENDORSED, 0):,} endorsed, "
            f"{counts.get(REVIEW, 0):,} in the band, "
            f"{counts.get(BELOW, 0):,} below it")
    return row, result.estimation_lines


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = runner.parser(__doc__)
    ap.add_argument("--only", action="append", metavar="LEFT__RIGHT",
                    help="Run only this linkage; repeatable. Names are as in "
                         "the report, e.g. jms__mg64. For iteration only: a "
                         "partial run is marked as such in its own report.")
    args = ap.parse_args(argv)
    run = runner.Run("fs_crossref", args)

    configured = linkages()
    wanted = set(args.only or ())
    unknown = wanted - {link.name for link in configured}
    if unknown:
        raise SystemExit(
            f"unknown linkage(s): {', '.join(sorted(unknown))}\n"
            f"known: {', '.join(link.name for link in configured)}")
    selected = [link for link in configured if not wanted or link.name in wanted]

    rows: Dict[str, Dict[str, object]] = {}
    weights: List[str] = []
    # The linkages are scored by forked workers (analysis.parallel), so every
    # source is loaded here first: a load inside a worker would never reach
    # this run's provenance.  The rows are then assembled below in order.
    for link in selected:
        run.corpus.get(link.left)
        run.corpus.get(link.right)
    compared = parallel.map_in_order(lambda link: _compare(run, link), selected)
    for link, (row, estimation) in zip(selected, compared):
        # Kept for every linkage, not only the principal one: m and u are
        # estimated separately from each candidate set, so what a field is
        # worth differs from linkage to linkage, and a reader asking why a
        # linkage endorses nothing needs its own weights to answer it.
        row["estimated_weights"] = estimation
        # EM is free to fit its two latent classes either way round, and a
        # field fitted the wrong way round reverses the sign of its weight
        # without changing anything a reader could see in the table above.
        # On these ten sources it names the birth place of two linkages --
        # cendo__mg64 and miletic__jms -- and nothing else.  Neither is a
        # switched mixture: in both, the fit found the field worthless, and in
        # miletic__jms it is easy to see why, because the rosters state a
        # birth place for one record in twenty-two and 140 of those 606 say
        # Sarajevo.  The check is cheap and its value is entirely in the run
        # where it says more.
        row["fields_whose_labels_came_out_switched"] = (
            fellegisunter.label_switched_fields(estimation))
        row["highest_score_any_pair_could_reach"] = score_ceiling(estimation)
        reachable = attainable_scores(estimation)
        row["how_far_the_thresholds_could_move"] = {
            "upper": threshold_band(reachable, PRINCIPAL_CONFIG.fs_upper),
            "lower": threshold_band(reachable, PRINCIPAL_CONFIG.fs_lower),
            "distinct_reachable_scores": len(reachable),
        }
        rows[link.name] = row
        if link.name == PRINCIPAL:
            weights = estimation

    totals = {
        name: sum(int(row["by_verdict"][name]) for row in rows.values())  # type: ignore[index]
        for name in VERDICT_ORDER
    }
    total_pairs = sum(int(row["deterministic_pairs"]) for row in rows.values())

    # Each linkage has its own reachable scores and therefore its own gap
    # around each threshold, and the principal linkage's gaps are the widest of
    # the seventeen by a long way.  Quoting those alone would invite the reading
    # that the thresholds are barely doing anything anywhere, which is true of
    # the principal linkage and false of the report as a whole: a threshold has
    # to sit in *every* linkage's gap for every number here to be unchanged,
    # and the intersection is narrow.  It is computed rather than described so
    # that the paper can state it and so that a re-estimation cannot quietly
    # widen it.  A linkage with no reachable score at or above its threshold
    # has no upper edge -- nothing there can be endorsed at any convention --
    # and contributes no constraint from that side.
    joint = {}
    for edge in ("upper", "lower"):
        edges = [row["how_far_the_thresholds_could_move"][edge]  # type: ignore[index]
                 for row in rows.values()]
        aboves = [e["above"] for e in edges if e["above"] is not None]
        below = max(e["below"] for e in edges)
        above = min(aboves) if aboves else None
        joint[edge] = {
            "every_linkage_unchanged_above": below,
            "every_linkage_unchanged_below": above,
            "width": None if above is None else round(above - below, 4),
            "linkages_with_no_reachable_score_at_the_threshold":
                len(edges) - len(aboves),
        }

    run.stats["thresholds"] = {
        "upper": PRINCIPAL_CONFIG.fs_upper,
        "lower": PRINCIPAL_CONFIG.fs_lower,
        "units": "log2 likelihood ratio",
        "em_iterations": PRINCIPAL_CONFIG.fs_em_iterations,
        "how_far_they_could_move_leaving_every_linkage_unchanged": joint,
    }
    run.stats["linkages"] = rows
    run.stats["all_linkages_together"] = {
        "deterministic_pairs": total_pairs,
        "by_verdict": totals,
        "endorsed_pct": runner.pct(totals[ENDORSED], total_pairs, 2),
    }
    run.stats["principal_linkage_estimated_weights"] = weights
    run.stats["linkages_with_a_switched_label"] = {
        name: row["fields_whose_labels_came_out_switched"]
        for name, row in rows.items()
        if row["fields_whose_labels_came_out_switched"]
    }
    run.stats["linkages_not_run"] = sorted(
        {link.name for link in configured} - {link.name for link in selected})

    _write_report(run, selected, rows, totals, total_pairs, weights)
    return run.write()


def _field_total(row: Dict[str, object], count: int) -> int:
    """How many of a linkage's pairs gave the model exactly ``count`` fields."""
    verdicts = row["by_weighable_fields"].get(str(count), {})  # type: ignore[union-attr]
    return sum(verdicts.values())


def _edge(row: Dict[str, object], which: str, side: str) -> str:
    """One end of a threshold's gap, as the report prints it."""
    value = row["how_far_the_thresholds_could_move"][which][side]  # type: ignore[index]
    return "unbounded" if value is None else f"{value:.2f}"


def _write_report(run, selected, rows, totals, total_pairs, weights):
    """The human-readable half.  Kept apart so ``main`` stays readable."""
    report = run.report

    # The linkages whose fields cannot add up to the upper threshold however
    # they agree.  Computed here because it is referred to twice: once in the
    # preamble, to stop a reader taking their zeros for verdicts, and once
    # where the ceilings are tabled.
    unreachable = [name for name in (link.name for link in selected)
                   if rows[name]["highest_score_any_pair_could_reach"]
                   < PRINCIPAL_CONFIG.fs_upper]

    report.paragraph(
        "The study's pairs were formed by a deterministic rule. This report "
        "runs a probabilistic model over the same candidates and says, for "
        "each pair the rule formed, whether the model would also have formed "
        "it. Nothing here changes a pair or a count anywhere else in the "
        "package.")
    report.paragraph(
        "The model weighs the three corroborating fields and, in effect, not "
        "the name: both runs block on the folded name, so within a block the "
        "names agree by construction and the weight the model learns for them "
        "is near zero. What follows from that governs the whole report. A "
        "pair's score is the weight of the corroborating fields both records "
        "state, no single field is worth the eight the upper threshold asks "
        "for, and so a pair on which the model had fewer than two fields "
        "cannot be endorsed whatever those fields say. The second table below "
        "gives the fields the model actually had, linkage by linkage, and the "
        "endorsement rate among the pairs where it had enough of them. Read "
        "that rate rather than the raw one in the first table, which is "
        "bounded from above by how sparse each source is."
        + (f" In {len(unreachable)} of the {len(rows)} linkages even that "
           "second rate is zero, and the same section shows why: their fields "
           "do not come to eight between them even when every one of them "
           "agrees, so nothing in them was endorsable at any score. A zero "
           "there is not a verdict on a pair." if unreachable else ""))
    report.blank()
    report.kv("upper threshold", PRINCIPAL_CONFIG.fs_upper,
              "log2 likelihood ratio; at or above it, a link")
    report.kv("lower threshold", PRINCIPAL_CONFIG.fs_lower,
              "below it, the model expresses no opinion")
    report.kv("EM iterations", PRINCIPAL_CONFIG.fs_em_iterations,
              "m and u estimated per linkage, from fixed starting values")

    report.heading("what the model makes of each deterministic pair")
    report.blank()
    report.table(
        ["linkage", "pairs", "endorsed", "review band", "below the band",
         "endorsed %"],
        [[name,
          rows[name]["deterministic_pairs"],
          rows[name]["by_verdict"][ENDORSED],
          rows[name]["by_verdict"][REVIEW],
          rows[name]["by_verdict"][BELOW],
          rows[name]["endorsed_pct"]]
         for name in (link.name for link in selected)])
    report.blank()
    report.kv("all of them together", total_pairs)
    report.kv("of which the model endorses", totals[ENDORSED],
              f"{runner.pct(totals[ENDORSED], total_pairs, 2)}%")
    report.kv("of which it puts in the review band", totals[REVIEW])
    report.kv("of which it scores below the band", totals[BELOW])
    report.paragraph(
        "The totals pool linkages of very different sizes and are given for "
        "completeness only. The per-linkage rows are the ones to quote: a "
        "pooled rate here is dominated by the principal linkage, which is two "
        "orders of magnitude larger than most of the others.")

    report.heading("how many fields the model had, and the rate that follows")
    report.paragraph(
        "A corroborating field enters a pair's score only when both records "
        "state it. The counts below are of that -- not of what the Jasenovac "
        "list states, which is what the rest of the package tiers by -- "
        "because it is what the model saw. A pair in the first two columns "
        "could not have been endorsed at any score, so the last column, which "
        "excludes them, is the one that compares the two methods.")
    report.blank()
    report.table(
        ["linkage", "no fields", "one", "two", "three", "two or more",
         "endorsed", "endorsed %"],
        [[name]
         + [_field_total(rows[name], count) for count in range(4)]
         + [rows[name]["with_enough_fields_to_be_endorsable"]["pairs"],
            rows[name]["with_enough_fields_to_be_endorsable"]["by_verdict"][ENDORSED],
            rows[name]["with_enough_fields_to_be_endorsable"]["endorsed_pct"]]
         for name in (link.name for link in selected)])
    report.paragraph(
        "The sparse sources are the reason this table exists. A "
        "cross-reference pair is let through on the folded name alone exactly "
        "where the smaller source states none of the corroborating fields, so "
        "those are the pairs a sparse source contributes most of; they reach "
        "the model with one field or none, and that holds its rate in the "
        "first table near zero. It is a fact about what the source prints, "
        "not about whether the pairs are sound.")
    report.paragraph(
        "The last column is the one to weigh, but it is comparable across "
        "sources only up to a point, and the point is worth stating. Each "
        "linkage's m and u are estimated from its own candidate set, so a "
        "field is not worth the same everywhere: where a source's stated "
        "values are common ones, the model learns that agreeing on them says "
        "little and prices them accordingly. Two fields therefore does not "
        "mean one score, and the column below says what the fields of each "
        "linkage come to at best -- the score a pair would get for stating "
        "and agreeing on every field the model priced above zero.")
    report.blank()
    report.table(
        ["linkage", "most a pair could score",
         f"reaches the threshold of {PRINCIPAL_CONFIG.fs_upper}"],
        [[name,
          round(float(rows[name]["highest_score_any_pair_could_reach"]), 2),
          "yes" if rows[name]["highest_score_any_pair_could_reach"]
          >= PRINCIPAL_CONFIG.fs_upper else "no"]
         for name in (link.name for link in selected)])
    if unreachable:
        report.paragraph(
            "A no in the last column settles the zeros above it. For "
            + ", ".join(unreachable) + " the fields the model had do not add "
            "up to eight even when every one of them agrees, so no pair in "
            + ("those linkages" if len(unreachable) > 1 else "that linkage")
            + " could have been endorsed at any score. Those rows say what "
            "the source's fields are worth as evidence of identity -- a "
            "birth-place agreement is weak where a few places account for "
            "most of the entries -- and say nothing whatever about the pairs. "
            "They should not be read as the model declining to endorse them.")

    report.heading("how much the two thresholds are deciding")
    report.paragraph(
        "Eight and two are conventions, and a reader is right to ask what "
        "would change had they been six, or nine, or three. The answer can be "
        "given exactly rather than by trying values, because a score is a sum "
        "of per-field weights and each field is either absent or at one of a "
        "few levels: only a few dozen scores are reachable at all, and between "
        "them are gaps in which a threshold can be moved without any pair "
        "changing zone. Below is the gap each threshold sits in. A wide one "
        "means the number is not carrying the result.")
    report.blank()
    report.table(
        ["linkage", "reachable scores", "upper: from", "to", "lower: from",
         "to"],
        [[name,
          rows[name]["how_far_the_thresholds_could_move"]["distinct_reachable_scores"],
          _edge(rows[name], "upper", "below"), _edge(rows[name], "upper", "above"),
          _edge(rows[name], "lower", "below"), _edge(rows[name], "lower", "above")]
         for name in (link.name for link in selected)])
    report.paragraph(
        "Each pair of columns is the open-below, closed-above interval of "
        "thresholds that sorts that linkage's pairs exactly as the chosen one "
        "does; an unbounded end means no reachable score lies that way at all. "
        "The intervals are not the same width in every linkage, because m and "
        "u -- and so the weights, and so the reachable scores -- are estimated "
        "per linkage.")

    report.heading("the other systematic difference: alternative readings")
    report.paragraph(
        "The same pairs split by whether the deterministic rule needed an "
        "alternative reading to form them -- a value that appears not in a "
        "source's headline field but among the variant readings it preserves "
        "for that person. The model has no notion of an alternative reading: "
        "it compares the headline values, so a pair the rule formed that way "
        "looks to it like a pair whose fields disagree, and it scores it "
        "accordingly.")
    report.blank()
    report.table(
        ["linkage", "plain pairs", "endorsed", "%", "via alt", "endorsed", "%"],
        [[name,
          rows[name]["formed_without_an_alternative_reading"]["pairs"],
          rows[name]["formed_without_an_alternative_reading"]["by_verdict"][ENDORSED],
          rows[name]["formed_without_an_alternative_reading"]["endorsed_pct"],
          rows[name]["formed_through_an_alternative_reading"]["pairs"],
          rows[name]["formed_through_an_alternative_reading"]["by_verdict"][ENDORSED],
          rows[name]["formed_through_an_alternative_reading"]["endorsed_pct"]]
         for name in (link.name for link in selected)])
    report.paragraph(
        "Read the two percentages against each other within a row, not down a "
        "column. The level either of them sits at is set by the previous "
        "table -- a sparse source, or a source whose fields the model priced "
        "low, is held down in both halves alike. What this split adds is the "
        "gap between them, and in the principal linkage, where the model had "
        "all three fields on nearly every pair and neither of those "
        "constraints binds, the gap is most of the width of the scale. The "
        "right-hand figure is not evidence that the alternative-reading pairs "
        "are wrong. It is "
        "the arithmetic consequence of scoring a contested field as a "
        "disagreement, and the two methods are answering different questions "
        "about those pairs rather than giving different answers to one. "
        "analysis.match_provenance counts them and lists them, so a reader "
        "who wants a table computed without them has what is needed.")

    if PRINCIPAL in rows:
        report.heading("the principal linkage in detail")
        report.paragraph(
            "The verdicts for jms__mg64 alone, by the number of fields the "
            "model had and the zone it put the pair in. This is the same "
            "population as the row for jms__mg64 in the two tables above, "
            "shown in full because every headline number in the paper comes "
            "from this linkage.")
        report.blank()
        report.table(
            ["fields the model had"]
            + [VERDICT_HEADINGS[name] for name in VERDICT_ORDER] + ["endorsed %"],
            [[count]
             + [rows[PRINCIPAL]["by_weighable_fields"][count][name]
                for name in VERDICT_ORDER]
             + [runner.pct(rows[PRINCIPAL]["by_weighable_fields"][count][ENDORSED],
                           sum(rows[PRINCIPAL]["by_weighable_fields"][count].values()), 2)]
             for count in rows[PRINCIPAL]["by_weighable_fields"]])

        report.blank()
        report.line("what the model links that the deterministic rule did not:")
        report.blank()
        report.kv("model links absent from the deterministic set",
                  rows[PRINCIPAL]["model_links_the_deterministic_run_did_not_make"])
        report.kv("  another candidate for a record already linked",
                  rows[PRINCIPAL]["of_those_another_candidate_for_a_record_already_linked"])
        report.kv("  for a record the deterministic rule left unlinked",
                  rows[PRINCIPAL]["of_those_for_a_record_the_deterministic_run_left_unlinked"])
        report.paragraph(
            "The first of the two is mostly not a disagreement. The "
            "deterministic rule keeps one counterpart per record and the "
            "model here was asked to keep every candidate, so a record with "
            "several equally good counterparts contributes one pair to the "
            "first set and several to the second. The second of the two is "
            "the real difference: records the rule could not pair, because a "
            "compared field disagreed, and which the model pairs anyway on "
            "the strength of the fields that do agree. Those are candidates "
            "and are not added to anything.")

        report.blank()
        report.kv("candidate pairs scored", rows[PRINCIPAL]["candidate_pairs"])
        report.kv("share of them the model believes are matches",
                  None if rows[PRINCIPAL]["estimated_match_rate"] is None
                  else round(float(rows[PRINCIPAL]["estimated_match_rate"]), 4),
                  "EM's own estimate; a sanity check on the blocking")
        report.kv("largest parameter move in the last EM iteration",
                  rows[PRINCIPAL]["largest_parameter_move_in_the_last_em_iteration"],
                  "near zero means the fixed iteration count did not truncate it")

    if weights:
        report.heading("the weights the model estimated")
        report.paragraph(
            "For the principal linkage: the probability of each agreement "
            "level among true matches (m) and among non-matches (u), and the "
            "log2 ratio that is the level's contribution to a pair's score. "
            "Level 1 is agreement, level 0 disagreement. These are printed so "
            "that the scores behind the table above can be checked without "
            "re-running the estimation.")
        report.blank()
        for line in weights:
            report.line(f"  {line}")
        report.paragraph(
            "The name's two lines are the ones to look at first. Their weight "
            "is the near-zero the preamble promised, and it is the clearest "
            "statement in this report of how far the check does and does not "
            "reach.")

    switched = run.stats["linkages_with_a_switched_label"]
    report.blank()
    if switched:
        report.paragraph(
            "One warning about those weights. In the fields listed below, m "
            "came out below u at full agreement: the class the model calls "
            "'same person' agrees on that field less often than the class it "
            "calls 'different people', so agreeing on it is priced as evidence "
            "against identity and its weight is negative where every other "
            "field's is positive.")
        report.paragraph(
            "There are two ways that happens and the table does not "
            "distinguish them. Expectation-maximization has no way of knowing "
            "which of its two fitted classes means 'same person' -- it is told "
            "only by where the fitting started -- so the whole mixture can come "
            "back exchanged, in which case every field of that linkage is "
            "listed and none of its weights means what the thresholds were set "
            "for. Or the mixture is the right way round and the field alone is "
            "uninformative here, which is what a single field listed against a "
            "linkage whose other fields are ordinary indicates: the values that "
            "source states are so concentrated that agreement on them separates "
            "nothing. Reading the field's own m and u in the estimation table "
            "above tells the two apart, and it is left to be read rather than "
            "guessed at here.")
        report.paragraph(
            "Nothing has been swapped back either way. A repair would be this "
            "module overruling its own estimator, and the second case is not a "
            "defect to repair at all -- it is the model reporting that a field "
            "it was given is not worth anything in that linkage, which is a "
            "finding. What follows from both is the same: those weights should "
            "be read as unfitted, not as fitted and small.")
        report.blank()
        report.table(["linkage", "fields"],
                     [[name, ", ".join(fields)]
                      for name, fields in sorted(switched.items())])
    else:
        report.paragraph(
            "Expectation-maximization has no way of knowing which of its two "
            "fitted classes is the one that means 'same person', and a field "
            "fitted the wrong way round would reverse the sign of its weight "
            "while leaving the table above looking entirely normal. Every "
            "field of every linkage in this run came out the right way round: "
            "m exceeds u at full agreement throughout. The check costs "
            "nothing and its value is in the run where this sentence reads "
            "differently.")

    if run.stats["linkages_not_run"]:
        report.heading("linkages not run")
        report.paragraph(
            "This run was restricted with --only, so the table above is "
            "incomplete. A run that produces a published figure should not "
            "use --only.")
        for name in run.stats["linkages_not_run"]:
            report.line(f"  {name}")


if __name__ == "__main__":
    raise SystemExit(main())
