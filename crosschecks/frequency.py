# -*- coding: utf-8 -*-
"""A1: the Fellegi--Sunter cross-check, told how common each name is.

The published cross-check (:mod:`analysis.fs_crossref`) blocks on the folded
name, so its fitted weights are already *conditional on two records sharing a
name* -- which is right, and which is also why the name itself scores nothing.
What that leaves out is how many records share it.  A list record whose name
one register record carries is in a different position from one whose name
forty carry, and the likelihood ratio of the three fields is the same for
both.  This is the term-frequency adjustment of Splink (after Winkler), in the
form it takes under blocking: the name's evidence enters as the *prior odds*
of the pair,

    prior  = lambda / c,       odds = prior / (1 - prior)
    log2 posterior odds = log2 odds + (the published model's score)

where ``c`` is the number of register candidates the list record has, and
``lambda`` the chance that the list record's person is in the register at all.
Two values are shown.  The model's own fit (expected matches over list records
with a candidate) comes out *above* one on this candidate set -- the register's
duplicates, most likely, give some list records several true counterparts -- so it is capped
at 1 and gives an upper bound.  The second is the list's own statement: the
share of its records that name the register as a source
(``declared_provenance.pct_declaring_the_register``), which no part of the
linkage reads.  The posterior is a
probability that the pair is one person under the model's assumptions, which
include the conditional independence the paper already names as untrue here;
it is a second opinion, like the published model, and decides nothing.

Checked against itself: the candidates, vectors and EM fit are rebuilt exactly
as the probabilistic pass builds them, and the fitted weights must equal the
ones ``fs_crossref`` published for the principal linkage, or this raises.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from typing import Dict

from analysis import pairs as pairs_module
from analysis.fs_crossref import fs_config
from analysis.link_all import PRINCIPAL_CONFIG
from linkkit import fellegisunter as fs
from linkkit.linkage import group_records

#: A prior of exactly 1 has infinite odds; one candidate and lambda = 1 is capped here.
_PRIOR_CAP = 0.999


def _posterior(score: float, prior: float) -> float:
    prior = min(prior, _PRIOR_CAP)
    log_odds = math.log2(prior / (1.0 - prior)) + score
    if log_odds > 60:
        return 1.0
    return 1.0 / (1.0 + 2.0 ** (-log_odds))


def run(paths, corpus) -> Dict[str, object]:
    import json, os
    config = fs_config(PRINCIPAL_CONFIG, verbose=False)
    left_records, right_records = corpus.jms(), corpus.mg64()
    left_groups = group_records(left_records, config)
    right_groups = group_records(right_records, config)
    candidates, seen = [], set()
    for block in sorted(set(left_groups) & set(right_groups)):
        for left in left_groups[block]:
            for right in right_groups[block]:
                key = (id(left), id(right))
                if key in seen:
                    continue
                seen.add(key)
                candidates.append((left, right, fs.compute_comparison_vector(left, right, config)))
    vectors = [v for _l, _r, v in candidates]
    m, u, p_match, _movement = fs.em_estimate(vectors, max_iterations=config.fs_em_iterations)

    # the self-check: the same fit fs_crossref published
    lines = fs.format_estimation(m, u, fs._field_levels(vectors))
    with open(os.path.join(paths.analysis, "fs_crossref_stats.json"), encoding="utf-8") as fh:
        published = json.load(fh)["linkages"]["jms__mg64"]["estimated_weights"]
    if list(lines) != list(published):
        raise AssertionError("A1 did not reproduce the published fit; its numbers would "
                             "be about a different model")

    per_left = Counter(id(l) for l, _r, _v in candidates)
    from analysis import declared_provenance as dp
    record_of = {str(l["record_id"]): l for l, _r, _v in candidates}
    lefts_with_a_candidate = len(per_left)
    lam_fit = p_match * len(candidates) / lefts_with_a_candidate
    with open(os.path.join(paths.analysis, "declared_provenance_stats.json"), encoding="utf-8") as fh:
        lam_declared = json.load(fh)["pct_declaring_the_register"] / 100.0

    stored = pairs_module.load(paths, "jms", "mg64")
    published_ids = {(r.left_id, r.right_id) for r in stored.links()}
    tier_of = {}
    from linkkit import keys
    for left, right, _v in candidates:
        key = (str(left["record_id"]), str(right["record_id"]))
        if key in published_ids:
            tier_of[key] = len(keys.compared_fields(left, right, PRINCIPAL_CONFIG))

    def summary(lam_value):
        post = {}
        for left, right, vector in candidates:
            key = (str(left["record_id"]), str(right["record_id"]))
            post[key] = _posterior(fs.score(vector, m, u), lam_value / per_left[id(left)])
        pub = [post[k] for k in published_ids if k in post]
        by_tier = defaultdict(list)
        by_c = defaultdict(list)
        for k in published_ids:
            if k in post:
                by_tier[tier_of[k]].append(post[k])
        left_of = {(str(l["record_id"]), str(r["record_id"])): per_left[id(l)] for l, r, _v in candidates}
        for k in published_ids:
            if k in post:
                c = left_of[k]
                by_c["1" if c == 1 else "2-4" if c <= 4 else "5-19" if c <= 19 else "20+"].append(post[k])

        def shares(values):
            n = len(values)
            return {"pairs": n,
                    "posterior_at_least_0.5": sum(1 for v in values if v >= 0.5),
                    "posterior_at_least_0.9": sum(1 for v in values if v >= 0.9),
                    "pct_at_least_0.5": round(100.0 * sum(1 for v in values if v >= 0.5) / n, 2) if n else None,
                    "pct_at_least_0.9": round(100.0 * sum(1 for v in values if v >= 0.9) / n, 2) if n else None}
        beyond = [k for k, v in post.items() if v >= 0.5 and k not in published_ids]
        linked_lefts = {l for l, _r in published_ids}
        beyond_linked = sum(1 for l, _r in beyond if l in linked_lefts)
        # the list's own, independent test (analysis.declared_provenance):
        # published links declare the register 85.75% of the time, the pairs a
        # one-year tolerance would add 46.2% -- where do these fall?
        reached = {l for l, _r in beyond if l not in linked_lefts}
        declaring = sum(1 for l in reached if dp.declares(record_of[l], dp.REGISTER_TAG))
        return {"lambda": round(lam_value, 4),
                "published_pairs": shares(pub),
                "by_corroborating_fields": {str(t): shares(v) for t, v in sorted(by_tier.items())},
                "by_register_candidates_of_the_list_record":
                    {k: shares(by_c[k]) for k in ("1", "2-4", "5-19", "20+") if by_c.get(k)},
                "candidates_not_published_with_posterior_at_least_0.5": len(beyond),
                "of_those_another_candidate_for_a_list_record_already_linked": beyond_linked,
                "of_those_for_a_list_record_the_rule_left_unlinked": len(beyond) - beyond_linked,
                "list_records_the_rule_left_unlinked_that_reach_0.5": len(reached),
                "of_those_declaring_the_register_pct":
                    round(100.0 * declaring / len(reached), 2) if reached else None}

    return {
        "candidate_pairs": len(candidates),
        "list_records_with_a_candidate": lefts_with_a_candidate,
        "em_match_rate_over_candidates": round(p_match, 4),
        "reproduces_the_published_fit": True,
        "lambda_from_the_fit_uncapped": round(lam_fit, 4),
        "lambda_from_the_fit_capped_at_1": summary(min(1.0, lam_fit)),
        "lambda_the_list_declares": summary(lam_declared),
    }
