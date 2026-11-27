# -*- coding: utf-8 -*-
"""A3: the principal linkage if every record could be used once.

The published rule keeps every candidate that passes it
(``match_all``): a Jasenovac list record with two qualifying register
counterparts forms two pairs, and the paper leaves the choice between them to
the reader rather than make it silently.  This asks what that choice would
cost if it *were* made: a maximum matching over the published pairs -- each
record in at most one pair -- chosen, among the largest, to rest on the most
corroborating fields (weight = 10 + fields agreed; ten is larger than any
difference in fields, so size comes first).

Reported:

* how many pairs, list records and register records a one-to-one linkage keeps;
* which published pairs are in **every** optimal matching (the linkage does not
  depend on a choice for them), in **none**, or in **some** (a choice the rule
  declined to make) -- decided exactly, per component, by re-solving it with
  the pair removed;
* the death-place comparison among the kept pairs, against the published
  5.10%, so that one can see whether the choice the paper declines to make
  would move its headline.

Nothing here changes a published pair.  It reads the build; it writes only the
cross-checks file.
"""

from __future__ import annotations

from collections import Counter
from typing import Dict, List

from crosschecks import assignment
from crosschecks.common import principal_rows
from export import pairbook

BASE = 10


def run(paths, corpus) -> Dict[str, object]:
    links, _review, _near = principal_rows(paths, corpus)
    by_ids = {}
    for row in links:
        key = (row.left.record_id, row.right.record_id)
        by_ids[key] = row
    edges = [(l, r, BASE + len(row.corroborating)) for (l, r), row in by_ids.items()]

    kept: List = []
    status: Dict = {}
    for comp in assignment.components(edges):
        best, matched = assignment.max_weight_matching(comp)
        kept.extend(matched)
        if len(comp) == 1:
            status[(comp[0][0], comp[0][1])] = "every"
            continue
        chosen = set(matched)
        for edge in comp:
            key = (edge[0], edge[1])
            without = [e for e in comp if (e[0], e[1]) != key]
            alt, _m = assignment.max_weight_matching(without) if without else (0.0, [])
            if alt < best:
                status[key] = "every"          # the optimum needs it
            else:
                # the optimum survives without it: is it in SOME optimum?
                forced = [e for e in comp if e[0] != key[0] and e[1] != key[1]]
                rest, _m = assignment.max_weight_matching(forced) if forced else (0.0, [])
                status[key] = "some" if rest + edge[2] == best else "none"
            if key in chosen and status[key] == "none":
                raise AssertionError(f"a chosen pair was classified as in no optimum: {key}")

    counts = Counter(status.values())

    def compare(rows):
        both = [r for r in rows if r.death_place_relation not in NOT_COMPARABLE]
        differ = [r for r in both if r.death_place_relation in pairbook.DIFFERING]
        return {"pairs": len(rows), "both_name_a_place": len(both),
                "differing": len(differ),
                "differing_pct_of_both": round(100.0 * len(differ) / len(both), 2) if both else None}

    kept_rows = [by_ids[k] for k in kept]
    dropped_rows = [row for k, row in by_ids.items() if k not in set(kept)]
    tiers = lambda rows: dict(sorted(Counter(len(r.corroborating) for r in rows).items()))
    return {
        "published": {
            **compare(list(by_ids.values())),
            "list_records": len({l for l, _r in by_ids}),
            "register_records": len({r for _l, r in by_ids}),
        },
        "one_to_one": {
            **compare(kept_rows),
            "list_records": len({l for l, _r in kept}),
            "register_records": len({r for _l, r in kept}),
            "corroborating_fields_of_the_kept": tiers(kept_rows),
        },
        "dropped": {**compare(dropped_rows),
                    "corroborating_fields_of_the_dropped": tiers(dropped_rows)},
        "published_pairs_in_every_optimal_matching": counts.get("every", 0),
        "published_pairs_in_some_but_not_every": counts.get("some", 0),
        "published_pairs_in_no_optimal_matching": counts.get("none", 0),
        "components": len(assignment.components(edges)),
        "components_with_a_choice": sum(1 for c in assignment.components(edges) if len(c) > 1),
        "weight": f"{BASE} + corroborating fields agreed, per pair",
    }


#: The two relations under which a pair says nothing comparable about place
#: (the same reading as ``matchstats``).
NOT_COMPARABLE = (pairbook.RELATION_VALUES[4], pairbook.RELATION_VALUES[5])
