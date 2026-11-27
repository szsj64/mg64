# -*- coding: utf-8 -*-
"""Record linkage between any two collections of canonical person records.

The whole point of this module is that it does not know which sources it is
linking.  It takes two lists of :mod:`~linkkit.records` dicts and a
:class:`~linkkit.config.LinkConfig`, and it returns pairs.  Adding a source to
the study is writing a loader in ``sources/``; it is not editing this file.

The procedure has three stages.

**Blocking.**  Comparing every record on one side with every record on the
other is quadratic and, at the sizes involved here, not worth attempting: the
two principal lists hold roughly eighty-four thousand and six hundred and
fifty-seven thousand records, so the full product is about 5.5 x 10^10 pairs.
Both sides are therefore partitioned by a key (see
:func:`~linkkit.keys.blocking_key`) and only records sharing a key are ever
compared.  Blocking is not a neutral optimization -- any true pair whose
records disagree on the key is lost, permanently and silently -- so the key is
made as weak as the run can afford, and the runs that use different keys are
reported side by side rather than merged.

**Comparison**, either deterministic (:func:`_deterministic_pass`) or
probabilistic (:func:`_probabilistic_pass`).

**Relaxation.**  Optionally, a second pass over the records the first pass left
unmatched, with the blocking fields that they leave blank dropped from the key.
Pairs found this way are marked ``relaxed=True`` and are counted separately
everywhere, because dropping a field from the key admits a different and larger
class of false positive than the first pass does.

Nothing in this module decides that two records *are* the same person.  It
produces pairs, with the evidence and the score attached, in a form a historian
can review.  The distinction is kept in the vocabulary throughout: the outputs
are candidate pairs.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

from . import compare, fellegisunter, keys, records
from .config import LinkConfig

try:
    from tqdm import tqdm
except ImportError:  # progress bars are a convenience, not a dependency
    def tqdm(iterable, **_kwargs):
        return iterable


@dataclass
class Pair:
    """One candidate pair, with everything needed to judge it.

    ``via_alternative`` names the fields that matched only because the value on
    one side appears among the *alternative readings* the other side records
    rather than in its headline field.  Such a pair is still evidence, but it is
    evidence of a different kind, and the tables in this package never add it
    silently to the count of straightforward agreements.
    """

    left: Dict[str, object]
    right: Dict[str, object]
    method: str
    zone: str = "link"                        # "link" or "review"
    score: Optional[float] = None
    via_alternative: Tuple[str, ...] = ()
    relaxed: bool = False
    #: Formed only because one record's name, with a hyphenated word replaced
    #: by one of its parts, is the other's (:func:`linkkit.keys.hyphen_part_keys`):
    #: "Kohen-Nusbaum Rafael" and "Kohen Rafael".  Its own flag, and not a
    #: field in ``via_alternative``: that one names *fields* matched through a
    #: contested reading, and a pair counted there would be counted as one.
    name_part: bool = False


@dataclass
class LinkResult:
    """Everything one linkage run produced, plus what it did to get there.

    The two zones are held in whatever order blocking produced them, which
    depends on a dictionary layout and is therefore not stable across runs.
    Nothing in this package consumes a :class:`LinkResult` directly; every
    result goes through :func:`analysis.pairs.from_result`, which is where the
    canonical sort by identifier pair happens and where the ordering guarantee
    belongs.  A ``sorted_links``/``sorted_review`` pair of accessors used to sit
    here doing the same sort by a different rule, called from nowhere -- a
    second definition of the file format's ordering is exactly the kind of thing
    that comes apart unnoticed.
    """

    links: List[Pair] = field(default_factory=list)
    review: List[Pair] = field(default_factory=list)
    config: Optional[LinkConfig] = None
    stats: Dict[str, object] = field(default_factory=dict)
    estimation_lines: List[str] = field(default_factory=list)


# ---------------------------------------------------------------- blocking

def group_records(data: Sequence[Dict[str, object]], config: LinkConfig,
                  label: str = "records") -> Dict[Tuple, List[Dict[str, object]]]:
    """Partition records by their blocking key."""
    groups: Dict[Tuple, List[Dict[str, object]]] = defaultdict(list)
    iterator = tqdm(data, desc=f"Blocking {label}", unit="rec") if config.verbose else data
    for rec in iterator:
        if keys.names_no_one(rec):
            continue      # a placeholder for an unknown name: see keys.names_no_one
        groups[keys.blocking_key(rec, config)].append(rec)
        # the same record, also under each part of a hyphenated name
        for extra in keys.alternate_blocking_keys(rec, config):
            groups[extra].append(rec)
    return groups


# ------------------------------------------------------- deterministic pass

def _year_verdict(left, right, config: LinkConfig) -> Tuple[bool, bool]:
    """(accepted, accepted_only_via_an_alternative_reading) for birth year.

    The first test is the one :func:`_field_verdict` applies to the text
    fields, and it is here for the same reason.  Two records that both say
    nothing do not contradict each other: a field neither source states is not
    evidence in either direction, and refusing the pair on that ground would
    read absence of evidence as evidence of difference.  Two unstated years
    are equal, and so agree, exactly as two unstated birth places do.

    It can be written as a plain equality only because
    :func:`linkkit.records.birth_year_int` guarantees the contract that *not
    stated* is ``0`` and no stated value is ever ``0``.  The
    ``left_year and right_year`` guard on the tolerance test below stays, and
    must: ``abs(0 - 0) <= tolerance`` holds at every tolerance in the
    sensitivity sweep, so the sentinel must never reach that arithmetic by any
    other route.

    Agreeing this way earns no corroboration.
    :func:`linkkit.keys.compared_fields` counts only the fields BOTH records
    state, so a pair formed on two silences -- or on one silence -- falls into
    a *lower* tier, not a higher one, which is what makes the permissive
    reading safe.
    """
    left_year = keys.birth_year(left)
    right_year = keys.birth_year(right)
    if left_year == right_year:
        return True, False
    # symmetric, as for the text fields: a year unstated on EITHER side is
    # forgiven; see _field_verdict for why
    if config.allow_empty_birth_year and (
            left_year == 0 or (right_year == 0 and not config.empty_forgiven_on_left_only)):
        return True, False
    if left_year and right_year and abs(left_year - right_year) <= config.max_birth_year_difference:
        return True, False
    if config.allow_alternative_birth_year:
        # the counterpart's year, or a year within tolerance of it, appears
        # among the readings the other source preserved for this person
        window = range(-config.max_birth_year_difference, config.max_birth_year_difference + 1)
        for near, far, year in ((left, right, right_year), (right, left, left_year)):
            if not year:
                continue
            if any(keys.alt_states_year(near, year + delta) for delta in window):
                return True, True
    return False, False


def _field_verdict(left, right, config: LinkConfig, reader, allow_empty: bool,
                   allow_alternative: bool, fuzzy: bool,
                   alt_fold=None, allow_initial: bool = False) -> Tuple[bool, bool]:
    """(accepted, accepted_only_via_an_alternative_reading) for a text field.

    ``alt_fold`` is the folding ``reader`` has already applied, handed on to
    :func:`linkkit.keys.alt_states` so that both sides of the
    alternative-readings test have been through the same collapses.

    **Blank tolerance is symmetric.**  With ``allow_empty`` a blank on EITHER
    record is forgiven, not only on the left.  A field one record leaves
    unstated is not evidence in either direction, and refusing a pair because
    the *right-hand* record is silent was as arbitrary as refusing it because
    the left-hand one is.  This is the Fellegi--Sunter convention -- a field
    either record leaves unstated drops out of the comparison -- which Splink
    and fastLink follow and which :func:`linkkit.fellegisunter.compute_comparison_vector`
    in this package already applied, so the rule that forms pairs and the model
    that checks them now treat missing data the same way.

    Until 2026-09-23 only the left was forgiven, and the pipeline therefore put
    the source with fewer records on the left of every linkage so that the
    forgiveness would fall on it.  That made the result depend on orientation:
    reversing it lost 105,471 cross-reference links and gained 57 the published
    run rejected.  Against the predecessor matcher, which forgives either side,
    it dropped 41 principal-linkage cases, 39 of them solely because the 1964
    register prints ``Nn`` (*nepoznato*) for a father it does not record.

    A pair formed here may rest on fewer fields than one formed under the old
    rule; that is what :func:`linkkit.keys.compared_fields` measures, and the
    corroboration tiers count only fields both records state.
    """
    left_value = reader(left)
    right_value = reader(right)
    if left_value == right_value:
        return True, False
    if allow_empty and (not left_value or (
            not right_value and not config.empty_forgiven_on_left_only)):
        return True, False
    if allow_alternative:
        for near, value in ((left, right_value), (right, left_value)):
            if keys.alt_states(near, value, alt_fold):
                return True, True
    if fuzzy and config.fuzzy_method is not None and left_value and right_value:
        score = compare.compute_name_score(left_value, right_value, config.fuzzy_method)
        if compare.passes_threshold(score, config.fuzzy_threshold, config.fuzzy_method):
            return True, False
    if allow_initial and left_value and right_value:
        # An initial is compatible with a name it begins: the register's "A."
        # does not contradict the list's "Ahmo".  Compatible only -- it earns no
        # corroboration (keys.compared_fields).  An initial that does NOT begin
        # the other name ("G." against "Milan") is still a disagreement.
        for short, full in ((left_value, right_value), (right_value, left_value)):
            letter = keys.father_initial(short)
            if letter and full.rstrip(".").startswith(letter):
                return True, False
    return False, False


def _deterministic_pass(left_groups, right_groups, common_keys,
                        config: LinkConfig, relaxed: bool) -> List[Pair]:
    method = config.fuzzy_method or "exact"
    pairs: List[Pair] = []
    iterator = tqdm(common_keys, desc="Comparing blocks", unit="block") if config.verbose else common_keys
    # Built once for the whole pass, not once per comparison: it is the cache
    # key under which folded alternative-readings text is remembered, so a
    # fresh closure per candidate would turn a cache into a slow no-op.
    father_fold = keys.father_fold(config)

    # A record with a hyphenated name sits in more than one block, so its
    # candidates are gathered from all of them before the best is chosen, and
    # a pair is formed once however many blocks the two records share.
    blocks_of: Dict[int, List[Tuple]] = defaultdict(list)
    for block in common_keys:
        for left in left_groups[block]:
            blocks_of[id(left)].append(block)
    done: set = set()
    for block in iterator:
        for left in left_groups[block]:
            if id(left) in done:
                continue
            done.add(id(left))
            own = keys.blocking_key(left, config)
            candidates = []
            seen_right: set = set()
            rights = []
            for b in blocks_of[id(left)]:
                for right in right_groups[b]:
                    if id(right) not in seen_right:
                        seen_right.add(id(right))
                        rights.append((right, b))
            for right, b in rights:
                # Formed only through a part of a hyphenated name?  Decided
                # first, because such a pair is exempt from the name threshold
                # of a fuzzy run: its names differ by a whole word by design,
                # and a fuzzy row is meant to add pairs to the published ones,
                # not to lose these.  A pair that shares a key only through a
                # one-letter deletion is a fuzzy pair, and is not flagged.
                right_own = keys.blocking_key(right, config)
                name_part = False
                if own != right_own:
                    lk = {own, *keys.hyphen_part_keys(left, config)}
                    rk = {right_own, *keys.hyphen_part_keys(right, config)}
                    name_part = bool(lk & rk)
                name_score = None
                if config.fuzzy_method is not None:
                    name_score = compare.compute_name_score(
                        keys.name_key(left, config), keys.name_key(right, config),
                        config.fuzzy_method)
                    if not name_part and not compare.passes_threshold(
                            name_score, config.fuzzy_threshold, config.fuzzy_method):
                        continue

                # Field names here are the canonical ones from
                # keys.CORROBORATING_FIELDS, so that a field named in
                # ``via_alternative`` and the same field named in
                # ``keys.stated_fields`` are the same string.  They used to be
                # "father"/"year"/"place", which meant the export layer showed
                # a pair as corroborated on "birth year" and matched via
                # "year", and a reader could not tell those were one field.
                via: List[str] = []

                if config.compare_father_names:
                    ok, alt = _field_verdict(
                        left, right, config,
                        reader=lambda r: keys.father_key(r, config),
                        allow_empty=config.allow_empty_father_name,
                        allow_alternative=config.allow_alternative_father_name,
                        fuzzy=config.fuzzy_father,
                        alt_fold=father_fold,
                        allow_initial=config.allow_initial_father_name)
                    if not ok:
                        continue
                    if alt:
                        via.append("father_name")

                if config.compare_birth_years:
                    ok, alt = _year_verdict(left, right, config)
                    if not ok:
                        continue
                    if alt:
                        via.append("birth_year")

                if config.compare_birth_places:
                    ok, alt = _field_verdict(
                        left, right, config,
                        reader=keys.birth_place_key,
                        allow_empty=config.allow_empty_birth_place,
                        allow_alternative=config.allow_alternative_birth_place,
                        fuzzy=False,
                        alt_fold=keys.place_fold)
                    # A variant birth place the list writes in the locative,
                    # after its own "born" marker ("rođ. u Zagrebu"): a variant
                    # reading like any other, flagged as one (2026-10-03).
                    if not ok and config.allow_alternative_birth_place and (
                            keys.states_born_in(left, keys.birth_place_key(right))
                            or keys.states_born_in(right, keys.birth_place_key(left))):
                        ok, alt = True, True
                    if not ok:
                        continue
                    if alt:
                        via.append("birth_place")

                candidates.append((right, name_score, tuple(via), name_part))

            if not candidates:
                continue
            chosen = candidates if config.match_all else [
                compare.select_best_candidate(candidates, config.fuzzy_method, score_index=1)]
            for right, name_score, via, name_part in chosen:
                pairs.append(Pair(left=left, right=right, method=method, zone="link",
                                  score=name_score, via_alternative=via, relaxed=relaxed,
                                  name_part=name_part))
    return pairs


# ------------------------------------------------------- probabilistic pass

def _met_by_a_name_part(left, right, config: LinkConfig) -> bool:
    """Did two records meet only through a part of a hyphenated name?"""
    own, right_own = keys.blocking_key(left, config), keys.blocking_key(right, config)
    if own == right_own:
        return False
    return bool({own, *keys.hyphen_part_keys(left, config)}
                & {right_own, *keys.hyphen_part_keys(right, config)})


def _probabilistic_pass(left_groups, right_groups, common_keys, config: LinkConfig,
                        relaxed: bool) -> Tuple[List[Pair], List[Pair], List[str], Dict]:
    iterator = tqdm(common_keys, desc="Building vectors", unit="block") if config.verbose else common_keys
    # A record with a hyphenated name sits in more than one block, and two such
    # records can share several; each pair is scored once, as the
    # deterministic pass forms it once.  Scored more than once, a pair would
    # weigh more than once in the EM estimates and be counted more than once
    # among the candidates.
    candidates = []
    seen: set = set()
    for block in iterator:
        for left in left_groups[block]:
            for right in right_groups[block]:
                pair_id = (id(left), id(right))
                if pair_id in seen:
                    continue
                seen.add(pair_id)
                candidates.append((left, right,
                                   fellegisunter.compute_comparison_vector(left, right, config)))

    if not candidates:
        return [], [], [], {"candidate_pairs": 0}

    vectors = [v for _l, _r, v in candidates]
    if config.estimation_path is not None:
        m_probs, u_probs = fellegisunter.load_estimation(config.estimation_path)
        p_match = None
        # Loaded estimates were not fitted here, so there is no trace to give.
        movement: List[float] = []
    else:
        m_probs, u_probs, p_match, movement = fellegisunter.em_estimate(
            vectors, max_iterations=config.fs_em_iterations)

    field_levels = fellegisunter._field_levels(vectors)
    estimation_lines = fellegisunter.format_estimation(m_probs, u_probs, field_levels)

    # group the scored candidates by left-hand record, so that the "best
    # counterpart" rule and the count of records with several plausible
    # counterparts can both be computed
    by_left: Dict[int, List[Tuple]] = defaultdict(list)
    scored = tqdm(candidates, desc="Scoring pairs", unit="pair") if config.verbose else candidates
    for left, right, vector in scored:
        by_left[id(left)].append((left, right, fellegisunter.score(vector, m_probs, u_probs)))

    links: List[Pair] = []
    review: List[Pair] = []
    ambiguous = 0
    for group in by_left.values():
        above = [c for c in group if c[2] >= config.fs_upper]
        middle = [c for c in group if config.fs_lower <= c[2] < config.fs_upper]
        if len(above) > 1:
            ambiguous += 1
        if above:
            # The ``max`` branch is unreached in this study: the one place that
            # sets ``fs_mode`` (analysis.fs_crossref) also sets ``match_all``,
            # so every candidate above the threshold is kept and nothing is
            # discarded on a score.  It is left in because the mode is
            # configurable, and it is noted here because it carries the same
            # arbitrariness as the deterministic path: ``max`` returns the
            # first maximal element, so candidates tied at the top of the score
            # are separated by the order blocking happened to produce.  Anyone
            # enabling it should read the note on
            # :func:`linkkit.compare.select_best_candidate` and bound the
            # effect the way analysis.sensitivity does for the published run.
            chosen = above if config.match_all else [max(above, key=lambda c: c[2])]
            for left, right, value in chosen:
                links.append(Pair(left=left, right=right, method="fs", zone="link",
                                  score=value, relaxed=relaxed,
                                  name_part=_met_by_a_name_part(left, right, config)))
        for left, right, value in middle:
            review.append(Pair(left=left, right=right, method="fs", zone="review",
                               score=value, relaxed=relaxed,
                               name_part=_met_by_a_name_part(left, right, config)))

    stats = {
        "candidate_pairs": len(candidates),
        "estimated_match_rate": p_match,
        "left_records_with_multiple_links": ambiguous,
        # How far the last EM iteration moved any estimated probability.  The
        # loop runs a fixed number of times and stops without testing
        # anything, so this is the only evidence that it had finished moving
        # when it stopped.  Reported as a number rather than checked against a
        # tolerance, because a tolerance here would be one more convention to
        # defend and the number itself says everything the check would.
        "largest_parameter_move_in_the_last_em_iteration":
            None if not movement else round(movement[-1], 8),
        "em_iterations_run": len(movement),
    }
    return links, review, estimation_lines, stats


#: Statistics from :func:`_probabilistic_pass` that are rates and not counts.
#: Two passes' counts add; two passes' rates do not, and adding them yields a
#: probability that can exceed 1.  See the merge in :func:`link_records`.
#: The EM convergence trace is neither a count nor a rate that averages
#: meaningfully, so it is carried through the same way a rate is: taken from
#: one pass rather than summed.
_RATE_STATS = frozenset({"estimated_match_rate",
                         "largest_parameter_move_in_the_last_em_iteration",
                         "em_iterations_run"})


# ----------------------------------------------------------------- driver

def _relaxable(rec: Dict[str, object], config: LinkConfig) -> bool:
    """True when this record was blocked on a field it leaves blank."""
    return ((config.allow_empty_father_name and config.block_on_father_name
             and not str(rec.get("father_name", "")).strip())
            or (config.allow_empty_birth_year and config.block_on_birth_year
                and keys.birth_year(rec) == 0)
            or (config.allow_empty_birth_place and config.block_on_birth_place
                and not str(rec.get("birth_place", "")).strip()))


def link_records(left_data: Sequence[Dict[str, object]],
                 right_data: Sequence[Dict[str, object]],
                 config: LinkConfig) -> LinkResult:
    """Link two collections of canonical records. See the module docstring."""
    result = LinkResult(config=config)

    def run(left_records_, right_records_, cfg, relaxed):
        left_groups = group_records(left_records_, cfg, label="left")
        right_groups = group_records(right_records_, cfg, label="right")
        common = sorted(set(left_groups) & set(right_groups))
        if cfg.fs_mode:
            links, review, lines, stats = _probabilistic_pass(
                left_groups, right_groups, common, cfg, relaxed)
            if lines and not result.estimation_lines:
                result.estimation_lines = lines
            # Counts from a second pass add to the first; a rate does not.
            # The relaxed pass runs only when a block_on_* switch is set, and
            # no configuration in this study sets one, so no published number
            # was ever affected -- but the arithmetic was wrong, and a future
            # run with blocking enabled would have inherited it in silence.
            # The first pass's rate is the one kept, that being the pass whose
            # candidate set the m/u probabilities were estimated on.
            for name, value in stats.items():
                if name in _RATE_STATS:
                    result.stats.setdefault(name, value)
                elif isinstance(value, (int, float)) and \
                        isinstance(result.stats.get(name), (int, float)):
                    result.stats[name] += value
                else:
                    result.stats.setdefault(name, value)
            return links, review
        return _deterministic_pass(left_groups, right_groups, common, cfg, relaxed), []

    links, review = run(left_data, right_data, config, relaxed=False)
    result.links.extend(links)
    result.review.extend(review)
    strict_links = len(links)

    if config.has_relaxations:
        matched = {id(p.left) for p in result.links}
        pending = [r for r in left_data if id(r) not in matched and _relaxable(r, config)]
        if pending:
            relaxed_config = config.but(
                block_on_father_name=config.block_on_father_name and not config.allow_empty_father_name,
                block_on_birth_year=config.block_on_birth_year and not config.allow_empty_birth_year,
                block_on_birth_place=config.block_on_birth_place and not config.allow_empty_birth_place,
                compare_father_names=(config.compare_father_names
                                      or (config.block_on_father_name and config.allow_empty_father_name)),
            )
            if config.verbose:
                print(f"Relaxed pass over {len(pending)} records with blank blocking fields")
            links, review = run(pending, right_data, relaxed_config, relaxed=True)
            result.links.extend(links)
            result.review.extend(review)

    result.stats.update({
        "left_records": len(left_data),
        "right_records": len(right_data),
        "links": len(result.links),
        "links_strict": strict_links,
        "links_relaxed": len(result.links) - strict_links,
        "review_pairs": len(result.review),
        "distinct_left_linked": len({id(p.left) for p in result.links}),
        "distinct_right_linked": len({id(p.right) for p in result.links}),
        "links_via_alternative": sum(1 for p in result.links if p.via_alternative),
        "configuration": config.label(),
    })
    return result
