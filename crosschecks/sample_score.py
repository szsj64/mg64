# -*- coding: utf-8 -*-
"""Score the labeled sample (A5) from the reviewers' exported answers.

    python3 -m crosschecks.sample_score alice/verdicts.json bob/verdicts.json

Each file is what the review page's export button downloads.  Answers are
matched to the drawn pairs by their two record ids, never by case number.

For each reviewer, and pooled over reviewers (one answer per pair per
reviewer), per stratum: how many pairs were judged the same person, not the
same person, could not be told, or were not answered.  **Precision** is
*same / (same + not same)*; "cannot be told" is reported beside it and counted
as neither, because it is a statement about the records, not about the pair.

The linkage-wide precision is the stratified estimate -- each stratum's
precision weighted by its share of the published pairs -- with a 95% interval
from the stratified variance (finite-population corrected, with Agresti and
Coull's adjusted proportion in each stratum so that a stratum answered all one
way still has a width; read the interval as indicative where a stratum has few
answers).  With two reviewers, Cohen's kappa over the pairs both answered.
Writes ``<repo>/crosschecks/sample/scores.json``.
"""

from __future__ import annotations

import json
import math
import os
import sys
from collections import Counter, defaultdict
from typing import Dict, List

from export.i18n import IDENTITY_VERDICTS
from crosschecks.sample import SAMPLE_DIR

SAME, NOT_SAME, CANNOT = IDENTITY_VERDICTS["en"][1:4]


def _load_sample():
    with open(os.path.join(SAMPLE_DIR, "sample.json"), encoding="utf-8") as fh:
        return json.load(fh)["pairs"]


def _load_answers(path) -> Dict:
    with open(path, encoding="utf-8") as fh:
        rows = json.load(fh)
    out = {}
    for row in rows:
        verdict = row.get("verdict") or ""
        if verdict not in (SAME, NOT_SAME, CANNOT):
            continue
        out[(str(row["list_id"]), str(row["register_id"]))] = verdict
    return out


def score(sample: List[dict], answers: Dict) -> Dict[str, object]:
    by_stratum = defaultdict(Counter)
    meta = {}
    for p in sample:
        s = (p["fields"], p["places_differ"], p["has_a_choice"])
        meta[s] = (p["stratum_size"], p["drawn_from_stratum"])
        v = answers.get((p["list_id"], p["register_id"]), "unanswered")
        by_stratum[s][v] += 1
    total_pairs = sum(size for size, _n in meta.values())
    strata, estimate, variance, covered = {}, 0.0, 0.0, 0
    per_tier = defaultdict(lambda: [0.0, 0.0])          # weighted same, weighted same+not
    for s in sorted(by_stratum):
        c = by_stratum[s]
        size, drawn = meta[s]
        judged = c[SAME] + c[NOT_SAME]
        precision = c[SAME] / judged if judged else None
        strata["fields=%d places_differ=%s choice=%s" % s] = {
            "stratum_size": size, "drawn": drawn, "same": c[SAME], "not_same": c[NOT_SAME],
            "cannot_be_told": c[CANNOT], "unanswered": c["unanswered"],
            "precision": None if precision is None else round(precision, 4)}
        if precision is not None:
            w = size / total_pairs
            covered += size
            estimate += w * precision
            fpc = 1.0 - judged / size if size > 0 else 0.0
            # Agresti-Coull's adjusted proportion in the variance, so that a
            # stratum with all-same (or all-not) answers, or with one answer,
            # does not report a width of zero
            adjusted = (c[SAME] + 2) / (judged + 4)
            variance += (w ** 2) * adjusted * (1 - adjusted) / (judged + 4) * fpc
            per_tier[s[0]][0] += size * precision
            per_tier[s[0]][1] += size
    # the estimate is over the strata that have at least one judged pair
    share = covered / total_pairs if total_pairs else 0.0
    point = estimate / share if share else None
    half = 1.96 * math.sqrt(variance) / share if share else None
    return {
        "strata": strata,
        "precision_of_the_linkage": None if point is None else round(point, 4),
        "interval_95": None if point is None else [round(max(0.0, point - half), 4),
                                                   round(min(1.0, point + half), 4)],
        "share_of_the_linkage_in_strata_with_an_answer": round(share, 4),
        "precision_by_corroborating_fields": {
            str(t): round(a / b, 4) for t, (a, b) in sorted(per_tier.items()) if b},
        "answered": sum(1 for p in sample if (p["list_id"], p["register_id"]) in answers),
        "of": len(sample),
    }


def kappa(a: Dict, b: Dict):
    both = [k for k in a if k in b]
    if not both:
        return None
    labels = (SAME, NOT_SAME, CANNOT)
    agree = sum(1 for k in both if a[k] == b[k]) / len(both)
    pa, pb = Counter(a[k] for k in both), Counter(b[k] for k in both)
    chance = sum((pa[l] / len(both)) * (pb[l] / len(both)) for l in labels)
    return {"pairs_both_answered": len(both), "observed_agreement": round(agree, 4),
            "kappa": None if chance == 1 else round((agree - chance) / (1 - chance), 4)}


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        raise SystemExit("usage: python3 -m crosschecks.sample_score VERDICTS.json [...]")
    sample = _load_sample()
    reviewers = {path: _load_answers(path) for path in argv}
    out = {"reviewers": {path: score(sample, ans) for path, ans in reviewers.items()}}
    if len(reviewers) > 1:
        pooled = {}
        for ans in reviewers.values():
            pooled.update({k: v for k, v in ans.items() if k not in pooled})
        out["first_answer_per_pair_over_reviewers"] = score(sample, pooled)
    if len(reviewers) == 2:
        a, b = reviewers.values()
        out["agreement_between_the_two"] = kappa(a, b)
    target = os.path.join(SAMPLE_DIR, "scores.json")
    with open(target, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=False, sort_keys=True)
        fh.write("\n")
    for path, s in out["reviewers"].items():
        print(f"{path}: {s['answered']} of {s['of']} answered; precision of the linkage "
              f"{s['precision_of_the_linkage']} {s['interval_95']}")
    print(f"wrote {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
