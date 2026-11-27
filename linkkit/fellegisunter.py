# -*- coding: utf-8 -*-
"""The Fellegi-Sunter probabilistic linkage model.

Deterministic matching answers "do these records agree on the fields I told it
to check?".  That is a decision procedure, not a measurement: it cannot say how
much a given agreement is worth.  Agreement on the surname Kovačević is weak
evidence and agreement on the surname Prnjatović is strong evidence, and a
rule-based matcher treats them identically.

Fellegi and Sunter (1969) put this on a footing.  For each candidate pair a
*comparison vector* is formed, one entry per compared field, holding a discrete
agreement level.  Two probabilities are then estimated for every field and
level: ``m``, the chance of seeing that level given the pair really is the same
person, and ``u``, the chance of seeing it given it is not.  The pair's weight
is the sum over fields of ``log2(m/u)``, and two thresholds cut the weights
into links, non-links, and a middle band that the model declines to decide and
refers for clerical review.

Two properties of that middle band matter for how this package is used.  It is
not a failure mode -- it is the model reporting the limit of what the data
support -- and its size is a result in its own right.  Everything in it is
reported here as a *candidate* pair and never as an established identification.

The assumption underneath the sum
--------------------------------
Adding ``log2(m/u)`` across fields is the likelihood ratio for the whole
comparison vector only if the fields are *conditionally independent* given
match status: that whether the birth years agree carries no information about
whether the birth places do, once it is settled whether the pair is one person.
That is the classical Fellegi-Sunter assumption and it is false here, as it is
in most applications.  These records were transcribed field by field from the
same document by the same hand: a record copied carelessly tends to be wrong in
several fields at once, and a record whose birth place is a district rather
than a village often gives an approximate year as well.  Positively correlated
errors mean the evidence in a multi-field agreement is being double counted,
so the scores are more extreme than they should be -- confidently high for
pairs that agree everywhere, confidently low for pairs that agree nowhere --
and the middle band is narrower than a correctly specified model would make it.

The direction of that bias is worth being clear about, because it is not
favorable.  It inflates the endorsement rate this model reports.  Nothing here
corrects for it: fitting a dependence structure would need labeled pairs, and
there are none for any source in this study.  What contains it is the role the
model is given.  It is a second opinion on a linkage decided elsewhere, no pair
in the study is created or withdrawn by a score, and the numbers it produces
are reported as a comparison between two methods rather than as probabilities
of anything.  A reader who discounts them entirely loses no published result.

``m`` and ``u`` are estimated by expectation-maximization over the candidate
pairs themselves (Winkler 1988), so no training labels are needed; this is what
makes the method usable on sources for which no ground truth exists, which is
the situation for every source in this study.  The estimates can also be loaded
from a previous run, which is how results computed with different blocking are
kept comparable: otherwise each run re-estimates its weights on a different
candidate set and the scores are not on the same scale.

What ``u`` is estimated over, and what it is therefore not
---------------------------------------------------------
This is the second place the model is misspecified and it deserves saying in
the same plain terms as the first.  ``u`` is defined as the chance of an
agreement level *given the pair is not the same person*, and the population it
is meant to be a chance over is all pairs.  What it is actually estimated over
here is the candidate set: the pairs that survived blocking, which in this
package means the pairs whose names already agree.  Every non-match that
differs in the name -- overwhelmingly the commonest kind of non-match, and the
one on which the corroborating fields would disagree most freely -- is never
seen by the estimator.  ``u`` is therefore an agreement rate among
name-agreeing non-matches, which is higher than the population rate, so the
weights ``log2(m/u)`` are smaller than a population-based model would give and
the thresholds sit on a scale that belongs to this candidate set alone.

This is the classical Fellegi-Sunter pitfall and it is not repaired here.  It
could be: ``u`` can be approximated from field-value frequencies over the two
sources rather than from the candidate set.  It is not, because doing so would
put the scores on a different scale from the earlier study's, and because the
consequence is contained by the same thing that contains the independence
violation -- the model decides nothing.  The estimated ``p_match`` should be
read the same way: it is the share of true matches *among candidates*, useful
as a check on how tight the blocking is, and not an estimate of anything about
the two lists.

**No frequency-specific weighting.**  The opening paragraph of this docstring
says that agreement on Prnjatović is worth more than agreement on Kovačević.
That is what the classical method is for and this implementation does not do
it: ``m`` and ``u`` are estimated per field and per agreement *level*, not per
value, so agreeing on a birth place of Jasenovac -- the commonest value there
is -- scores exactly what agreeing on a hamlet of forty people scores.  The
effect is to overstate the evidence in agreements on common values and
understate it in agreements on rare ones, and it falls hardest on the sources
that name few places.  Implementing value-specific weights is a well-defined
piece of work and would be worth doing if this model were ever promoted from a
second opinion to a decision procedure.  It is named here so that the omission
is a stated simplification rather than something a reader has to find.
"""

from __future__ import annotations

import math
import re
from typing import Dict, Iterable, List, Sequence, Tuple

from . import compare, keys
from .config import LinkConfig

#: A comparison vector entry: which field, which agreement level, out of how
#: many levels that field has.
VectorEntry = Tuple[str, int, int]
Vector = List[VectorEntry]

#: Floor for probabilities, so that a level never seen in the candidate set
#: gives a finite weight instead of a division by zero.
EPSILON = 1e-10
#: Laplace-style smoothing added to every level's expected count, so that a
#: level with zero weight does not lock at probability zero and stay there for
#: the rest of the EM iterations.
SMOOTHING = 1e-6


def compute_comparison_vector(left: Dict[str, object], right: Dict[str, object],
                              config: LinkConfig) -> Vector:
    """Build the comparison vector for one candidate pair.

    A field is *omitted from the vector* when either record leaves it blank,
    rather than being scored as a disagreement.  This is the standard treatment
    and it matters a great deal here: the 1964 list leaves the father's name
    blank for a large minority of its entries, and scoring those as
    disagreements would push exactly the sparsest records -- the ones about
    which least is known, and which this study is most interested in -- below
    the threshold as a matter of arithmetic rather than of evidence.
    """
    vector: Vector = []

    left_name = keys.name_key(left, config)
    right_name = keys.name_key(right, config)
    if config.fuzzy_method is not None:
        score = compare.compute_name_score(left_name, right_name, config.fuzzy_method)
        normalized = compare.normalize_fuzzy_score(score, left_name, right_name, config.fuzzy_method)
        vector.append(("name", compare.discretize_score(normalized, config.fs_levels), config.fs_levels))
    else:
        vector.append(("name", 1 if left_name == right_name else 0, 2))

    if config.compare_father_names:
        left_father = keys.father_key(left, config)
        right_father = keys.father_key(right, config)
        # an initial is not weighed: the same rule keys.compared_fields applies,
        # so the model's weighable fields and the deterministic tiers stay one set
        if left_father and right_father and not keys.father_initial(left_father) \
                and not keys.father_initial(right_father):
            if config.fuzzy_father and config.fuzzy_method is not None:
                score = compare.compute_name_score(left_father, right_father, config.fuzzy_method)
                normalized = compare.normalize_fuzzy_score(
                    score, left_father, right_father, config.fuzzy_method)
                vector.append(("father", compare.discretize_score(normalized, config.fs_levels),
                               config.fs_levels))
            else:
                vector.append(("father", 1 if left_father == right_father else 0, 2))

    if config.compare_birth_years:
        left_year = keys.birth_year(left)
        right_year = keys.birth_year(right)
        if left_year and right_year:
            close = abs(left_year - right_year) <= config.max_birth_year_difference
            vector.append(("year", 1 if close else 0, 2))

    if config.compare_birth_places:
        left_place = keys.birth_place_key(left)
        right_place = keys.birth_place_key(right)
        if left_place and right_place:
            vector.append(("place", 1 if left_place == right_place else 0, 2))

    return vector


def _field_levels(vectors: Iterable[Vector]) -> Dict[str, int]:
    levels: Dict[str, int] = {}
    for vector in vectors:
        for field_name, _level, num_levels in vector:
            levels[field_name] = num_levels
    return levels


def em_estimate(vectors: Sequence[Vector],
                max_iterations: int = 10) -> Tuple[Dict, Dict, float, List[float]]:
    """Estimate m and u by expectation-maximization over the candidate pairs.

    Returns ``(m_probs, u_probs, p_match, movement)``.  ``p_match`` is the
    estimated share of candidate pairs that are true matches, reported rather
    than discarded because it is a useful sanity check: a blocking scheme that
    produces a candidate set the model believes is 90 % true matches is
    blocking so tightly that it has already made the decision the model was
    supposed to make.

    The initialization is deliberately unopinionated -- full agreement is given
    m = 0.9, u = 0.1, everything else shares the remainder -- and the prior
    match rate starts at 0.1.  EM finds a local optimum, so the starting point
    is part of the method and is fixed here rather than left to the caller.

    ``movement`` is the largest absolute change in any estimated probability at
    each iteration, and it exists because this loop runs a fixed number of
    times and then stops.  A fixed iteration count is a defensible choice --
    it makes the result depend on nothing but the data, where a tolerance test
    would make it depend on a tolerance -- but only if somebody can see that
    the parameters had stopped moving by the time it stopped.  Without the
    trace, "ten iterations" is an assertion that the estimates converged and
    nothing in the output would contradict it if they had not.  With it, the
    last entry is the evidence: a final movement near zero means further
    iterations would change nothing, and a final movement that is still large
    means the weights below should not be read as a fitted model.
    """
    if not vectors:
        return {}, {}, 0.0, []

    field_levels = _field_levels(vectors)
    m_probs: Dict[Tuple[str, int], float] = {}
    u_probs: Dict[Tuple[str, int], float] = {}
    for field_name, num_levels in field_levels.items():
        for level in range(num_levels):
            if level == num_levels - 1:
                m_probs[(field_name, level)] = 0.9
                u_probs[(field_name, level)] = 0.1
            else:
                m_probs[(field_name, level)] = 0.1 / max(1, num_levels - 1)
                u_probs[(field_name, level)] = 0.9 / max(1, num_levels - 1)

    p_match = 0.1
    n = len(vectors)
    movement: List[float] = []

    for _ in range(max_iterations):
        weights = []
        for vector in vectors:
            log_m = 0.0
            log_u = 0.0
            for field_name, level, _num_levels in vector:
                log_m += math.log(max(m_probs.get((field_name, level), EPSILON), EPSILON))
                log_u += math.log(max(u_probs.get((field_name, level), EPSILON), EPSILON))
            log_pm = log_m + math.log(max(p_match, EPSILON))
            log_pu = log_u + math.log(max(1 - p_match, EPSILON))
            # subtract the larger exponent before exponentiating, or the
            # products of several small probabilities underflow to zero
            top = max(log_pm, log_pu)
            weights.append(math.exp(log_pm - top)
                           / (math.exp(log_pm - top) + math.exp(log_pu - top)))

        previous_p_match = p_match
        p_match = sum(weights) / n

        m_counts: Dict[Tuple[str, int], float] = {}
        u_counts: Dict[Tuple[str, int], float] = {}
        m_totals: Dict[str, float] = {}
        u_totals: Dict[str, float] = {}
        for weight, vector in zip(weights, vectors):
            for field_name, level, _num_levels in vector:
                key = (field_name, level)
                m_counts[key] = m_counts.get(key, 0.0) + weight
                u_counts[key] = u_counts.get(key, 0.0) + (1.0 - weight)
                m_totals[field_name] = m_totals.get(field_name, 0.0) + weight
                u_totals[field_name] = u_totals.get(field_name, 0.0) + (1.0 - weight)

        new_m: Dict[Tuple[str, int], float] = {}
        new_u: Dict[Tuple[str, int], float] = {}
        for field_name, num_levels in field_levels.items():
            m_total = m_totals.get(field_name, EPSILON)
            u_total = u_totals.get(field_name, EPSILON)
            for level in range(num_levels):
                key = (field_name, level)
                new_m[key] = (m_counts.get(key, 0.0) + SMOOTHING) / (m_total + num_levels * SMOOTHING)
                new_u[key] = (u_counts.get(key, 0.0) + SMOOTHING) / (u_total + num_levels * SMOOTHING)
        # The largest single parameter move this iteration made, over both
        # tables and the prior together, so that one number stands for "how
        # far is this still traveling".
        movement.append(max(
            [abs(new_m[key] - m_probs.get(key, 0.0)) for key in new_m]
            + [abs(new_u[key] - u_probs.get(key, 0.0)) for key in new_u]
            + [abs(p_match - previous_p_match)]))
        m_probs, u_probs = new_m, new_u

    return m_probs, u_probs, p_match, movement


_ESTIMATION_LINE = re.compile(
    r"(\w+)\s+level\s+(\d+)/(\d+):\s+m=([\d.eE+-]+),\s+u=([\d.eE+-]+)")


def label_switched_fields(estimation_lines: Sequence[str]) -> List[str]:
    """Fields whose fitted parameters have the two classes the wrong way round.

    EM does not know which of its two latent classes is "match".  It is told
    only by the initialization, which here starts the top agreement level at
    ``m = 0.9, u = 0.1``.  Nothing in the loop enforces that ordering, and a
    different starting point, a different candidate set or a field on which
    matches genuinely disagree more often than non-matches can all end with the
    labels exchanged.  When that happens every weight for that field changes
    sign, the scores stop meaning what the thresholds were set for, and not one
    line of the output says so: the estimation table looks perfectly ordinary,
    because ``m`` and ``u`` are just two columns of numbers.

    The test is the one property the labeling has to have if it is the right
    way round: at the highest agreement level, a match must be at least as
    likely to be there as a non-match.  A field failing it is returned by name.

    This is a check and not a repair.  Swapping the labels back would be this
    module deciding it knows better than its own estimator, and the interesting
    case -- a field where matches really do agree less often, which would mean
    the comparison for that field is measuring the wrong thing -- is one a
    reader has to see rather than have silently corrected.  On the ten sources
    of the published study it returns one field -- the birth place -- in two of
    the seventeen linkages, ``miletic__jms`` and ``cendo__mg64``, and no whole
    mixture exchanged anywhere.  Neither of the two is the interesting case: in
    both, m and u come out within a few hundredths of each other, so the sign
    is what a field the fit found worthless does rather than a labeling that
    has genuinely gone round the wrong way.  Being named here does not by
    itself say which of the two it is -- the field's own m and u do -- so the
    caller is expected to print them together.

    Reads the same lines :func:`format_estimation` writes and
    :func:`load_estimation` parses, rather than the parameter dictionaries, so
    that it can be applied to a run's report after the fact as well as during
    it.
    """
    # The number after the slash is the *highest level index*, not the number
    # of levels: :func:`format_estimation` writes ``num_levels - 1`` there, so
    # a two-level field prints ``level 0/1`` and then ``level 1/1``.  The top
    # level is the one whose own index equals it.  Subtracting one again here
    # reads the *disagreement* row as though it were the agreement row, which
    # inverts the test exactly: every correctly labeled field then has m below
    # u on the row examined and is reported as switched.  That is not a
    # hypothetical -- it is what this function did until it was checked against
    # a printed estimation table, in which the principal linkage's father field
    # has m=0.874 against u=0.016 at agreement and was being reported switched.
    top_of: Dict[str, Tuple[float, float]] = {}
    for line in estimation_lines:
        found = _ESTIMATION_LINE.search(line)
        if not found:
            continue
        field_name, level, top_index = (found.group(1), int(found.group(2)),
                                        int(found.group(3)))
        if level == top_index:
            top_of[field_name] = (float(found.group(4)), float(found.group(5)))
    return sorted(name for name, (m_val, u_val) in top_of.items()
                  if m_val < u_val)


def format_estimation(m_probs: Dict, u_probs: Dict,
                      field_levels: Dict[str, int]) -> List[str]:
    """Render the estimated parameters as the lines :func:`load_estimation` reads.

    Written to the report of every probabilistic run, so the weights behind a
    published figure can be read off without re-running the estimation, and so
    a later run can be pinned to them.
    """
    lines = []
    for field_name in sorted(field_levels):
        num_levels = field_levels[field_name]
        for level in range(num_levels):
            m_val = m_probs.get((field_name, level), 0.0)
            u_val = u_probs.get((field_name, level), 0.0)
            weight = math.log2(max(m_val, EPSILON) / max(u_val, EPSILON))
            lines.append(f"{field_name} level {level}/{num_levels - 1}: "
                         f"m={m_val:.6f}, u={u_val:.6f}, weight={weight:+.4f}")
    return lines


def load_estimation(path: str) -> Tuple[Dict, Dict]:
    """Read m/u probabilities written by :func:`format_estimation`."""
    m_probs: Dict[Tuple[str, int], float] = {}
    u_probs: Dict[Tuple[str, int], float] = {}
    with open(path, "r", encoding="utf8") as fh:
        for line in fh:
            found = _ESTIMATION_LINE.search(line)
            if found:
                key = (found.group(1), int(found.group(2)))
                m_probs[key] = float(found.group(4))
                u_probs[key] = float(found.group(5))
    if not m_probs:
        raise ValueError(f"no m/u parameters found in {path}")
    return m_probs, u_probs


def score(vector: Vector, m_probs: Dict, u_probs: Dict) -> float:
    """The composite weight: the sum of the fields' log2 likelihood ratios."""
    total = 0.0
    for field_name, level, _num_levels in vector:
        m_val = max(m_probs.get((field_name, level), EPSILON), EPSILON)
        u_val = max(u_probs.get((field_name, level), EPSILON), EPSILON)
        total += math.log2(m_val / u_val)
    return total
