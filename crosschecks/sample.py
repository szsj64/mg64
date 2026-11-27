# -*- coding: utf-8 -*-
"""A5: a labeled sample of the principal linkage, for the authors to review.

    python3 -m crosschecks.sample                 # draw it, write the review page
    python3 -m crosschecks.sample_score FILE...   # afterward: score the answers

The paper reports no rate of false matching, because there is no labeled set
to measure one on.  This draws a small one to be labeled by hand: a stratified
random sample of the published principal pairs, opened in the review tool with
a single question -- are the two records the same person? -- and none about
which source's death place is better supported.

**Strata**, so that the rare kinds of pair a precision figure most needs are in
the sample at all:

* how many corroborating fields the pair agrees on (0-3);
* whether the two records name different places of death;
* whether the list record's pair is its only one (a one-to-one component) or
  one of several (a component with a choice; see A3).

Every stratum gets up to :data:`PER_STRATUM` pairs (all of it, if smaller), and
what is left of :data:`TARGET` goes to the largest strata in proportion.  Each
sampled pair carries its weight -- the stratum's size over the number drawn
from it -- so the answers can be scored for the linkage as a whole, not just
for the sample.  The draw takes, in each stratum, the pairs whose SHA-256 of
:data:`SEED` and their two ids is lowest -- reproducible without a random
number generator -- so the same build always gives the same sample; the page shows the pairs
in an order fixed by a hash of their ids, which reveals nothing about stratum.

Writes ``<repo>/crosschecks/sample/``: ``sample.json`` (the pairs, strata and
weights), ``review_sample.html`` (with its ``scans/`` folder: send both), and a
``README.md`` with the instructions for reviewers.  The answers a reviewer
exports from the page (``verdicts.json``) are scored by
:mod:`crosschecks.sample_score`.  Nothing here changes a published pair.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from collections import defaultdict
from typing import Dict, List, Tuple

from analysis import corpus as corpus_module
from analysis.paths import Paths
from crosschecks import assignment
from crosschecks.common import principal_rows
from crosschecks.run import OUT_DIR
from export import casebook, i18n, pairbook, review_tool

TARGET = 300
PER_STRATUM = 20
SEED = 20260930
SAMPLE_DIR = os.path.join(OUT_DIR, "sample")
#: The storage tag of the review page: its answers never mix with the case page's.
TAG = "a5_sample"


def strata(paths, corpus) -> Dict[Tuple[str, str], Tuple[int, bool, bool]]:
    """(list id, register id) -> (fields agreed, places differ, has a choice)."""
    links, _review, _near = principal_rows(paths, corpus)
    rows = {(r.left.record_id, r.right.record_id): r for r in links}
    edges = [(l, r, 1) for l, r in rows]
    choice = {}
    for comp in assignment.components(edges):
        for l, r, _w in comp:
            choice[(l, r)] = len(comp) > 1
    return {k: (len(row.corroborating), row.death_place_relation in pairbook.DIFFERING, choice[k])
            for k, row in rows.items()}


def allocate(sizes: Dict[Tuple, int]) -> Dict[Tuple, int]:
    """How many to draw from each stratum (deterministic)."""
    take = {s: min(n, PER_STRATUM) for s, n in sizes.items()}
    left = TARGET - sum(take.values())
    room = {s: sizes[s] - take[s] for s in sizes if sizes[s] > take[s]}
    total_room = sum(room.values())
    if left > 0 and total_room:
        extra = {s: int(left * r / total_room) for s, r in room.items()}
        for s in sorted(room, key=lambda s: (-room[s], s))[:left - sum(extra.values())]:
            extra[s] += 1
        for s, e in extra.items():
            take[s] += min(e, room[s])
    return take


def draw(stratum_of: Dict[Tuple[str, str], Tuple]) -> List[Dict[str, object]]:
    by_stratum = defaultdict(list)
    for key, s in stratum_of.items():
        by_stratum[s].append(key)
    sizes = {s: len(v) for s, v in by_stratum.items()}
    take = allocate(sizes)
    sample = []
    for s in sorted(by_stratum):
        # the take[s] pairs with the lowest hash of seed and ids: as good as a
        # seeded random draw and needing no random number generator, which
        # the paper states no part of the package calls
        members = sorted(by_stratum[s], key=lambda k: hashlib.sha256(
            f"{SEED}|{k[0]}|{k[1]}".encode()).hexdigest())
        chosen = members[:take[s]]
        for l, r in sorted(chosen):
            sample.append({"list_id": l, "register_id": r,
                           "fields": s[0], "places_differ": s[1], "has_a_choice": s[2],
                           "stratum_size": sizes[s], "drawn_from_stratum": take[s],
                           "weight": sizes[s] / take[s]})
    return sample


def _shown_order(pair) -> str:
    return hashlib.sha256(f"{pair[0]}|{pair[1]}".encode()).hexdigest()


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--build", default=None)
    args = ap.parse_args(argv)
    paths = Paths(args.build)
    corpus = corpus_module.Corpus(paths)
    sample = draw(strata(paths, corpus))
    wanted = {(p["list_id"], p["register_id"]) for p in sample}
    cases = casebook.build_linkage(
        "jms__mg64", paths=paths, corpus=corpus,
        keep=lambda l, r, _rel: (str(l["record_id"]), str(r["record_id"])) in wanted)
    cases.sort(key=lambda c: _shown_order((c.list_id, c.register_id)))
    for position, case in enumerate(cases, start=1):
        case.number = position
    if len(cases) != len(wanted):
        raise AssertionError(f"{len(wanted)} pairs drawn, {len(cases)} cases built")
    os.makedirs(SAMPLE_DIR, exist_ok=True)
    with open(os.path.join(SAMPLE_DIR, "sample.json"), "w", encoding="utf-8") as fh:
        json.dump({"_provenance": {"code_digest": _digest(paths), "seed": SEED,
                                   "target": TARGET, "per_stratum": PER_STRATUM},
                   "pairs": sample}, fh, indent=1, ensure_ascii=False, sort_keys=True)
        fh.write("\n")
    page = os.path.join(SAMPLE_DIR, "review_sample.html")
    review_tool.write(page, cases, linkage="jms__mg64",
                      verdict_texts=i18n.IDENTITY_VERDICTS, tag=TAG)
    _write_instructions(sample)
    print(f"{len(sample)} pairs in {len({(p['fields'], p['places_differ'], p['has_a_choice']) for p in sample})} "
          f"strata -> {SAMPLE_DIR}", file=sys.stderr)
    return 0


def _digest(paths) -> str:
    with open(os.path.join(paths.analysis, "link_all_stats.json"), encoding="utf-8") as fh:
        return json.load(fh)["_provenance"]["code_digest"]


def _write_instructions(sample) -> None:
    lines = [
        "# A5 — the labeled sample: instructions for reviewers",
        "",
        f"`review_sample.html` holds {len(sample)} pairs of the principal linkage (the Jasenovac "
        "list against the 1964 register), drawn at random within strata. Send it with the "
        "`scans/` folder beside it: the page's links to the printed pages point into it.",
        "",
        "For each pair there is one question: **are the two records the same person?**",
        "",
        "* *the two records are the same person*",
        "* *the two records are not the same person*",
        "* *cannot be told from these two records*",
        "",
        "Nothing else is asked: not which source's place of death is better supported, and "
        "not whether either record is right. Use *cannot be told* freely — it is an answer, and "
        "the scoring keeps it apart. The page keeps your answers in this browser; when you are "
        "done, use its export button and send back the `verdicts.json` it downloads. Answers "
        "from several reviewers are scored separately and compared.",
        "",
        "The order of the pairs is fixed by a hash of their identifiers and says nothing about "
        "how the pair was formed or how strongly it is supported.",
    ]
    with open(os.path.join(SAMPLE_DIR, "README.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    raise SystemExit(main())
