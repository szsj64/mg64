# -*- coding: utf-8 -*-
"""Render matchstats.json as README.md.

    python3 report.py

Kept separate from compute.py so the table can be re-rendered without walking
the pair files again, and so no number in the prose is transcribed by hand.
"""

from __future__ import annotations

import json
import os

#: The results directory beside the builds (``<repo>/matchstats``), not this
#: package's own directory: the numbers live beside the builds, not beside
#: the code.
HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))), "matchstats")
ORDER = ["published", "jms_left"]
TITLE = {"published": "published (fewer records left)", "jms_left": "JMS-left (principal list left)"}


def load():
    with open(os.path.join(HERE, "matchstats.json"), encoding="utf-8") as fh:
        return json.load(fh)


def pct(value):
    return "--" if value is None else f"{value:.2f}%"


def main():
    data = load()
    prov = data["_provenance"]
    o = data["orientations"]
    tags = sorted(set().union(*[set(o[k]) for k in ORDER if k in o]))
    lines = []
    A = lines.append
    A("# Death-place relations for every linkage, under both orientations")
    A("")
    A(f"Computed at code digest `{prov['code_digest'][:16]}`.")
    A("Regenerate with `python3 compute.py`, re-render with `python3 report.py`.")
    A("**Read this instead of recalculating.**")
    A("")
    A("## What is measured")
    A("")
    A("`export.pairbook.DIFFERING` -- the two relations under which the two records")
    A("name *different* places of death:")
    A("")
    for r in prov["differing_relations"]:
        A(f"* {r}")
    A("")
    # the published build compute.py read, as it recorded it, not a fixed
    # ../build, which a run over another build would misread
    published = prov.get("builds", {}).get("published") or os.path.join(HERE, "..", "build")
    agg = json.load(open(os.path.join(published, "analysis", "aggregate_stats.json")))
    headline = agg["place_comparison"]["counts"]["the_register_names_another_place"]
    ours = o.get("published", {}).get("jms__mg64", {}).get("differing")
    check = "reproduces" if ours == headline else "DOES NOT reproduce"
    A(f"For `jms__mg64` this {check} `analysis.aggregate`'s **{headline:,}** "
      f"(here: {ours:,}), which")
    A("is the check that it is the study's own object and not a new one.")
    A("")
    A("`both` counts pairs where **both** records name a place -- that is, all pairs")
    A("minus \"one names a place and the other does not\" and \"neither names a place\".")
    A("It is the only honest denominator for a disagreement rate: agreement is")
    A("informative only where disagreement was possible.")
    A("")
    A("## The two orientations")
    A("")
    A("| | build | left-hand source |")
    A("|---|---|---|")
    A("| `published` | `../build` | the source with fewer records |")
    A("| `jms_left` | `../build_reversed` | the principal list, always |")
    A("")
    pub, rev = o.get("published", {}), o.get("jms_left", {})
    def _flip(tag):
        a, b = tag.split("__", 1)
        return f"{b}__{a}"
    identical = all(rev.get(t) == row or rev.get(_flip(t)) == row for t, row in pub.items())
    if identical:
        A("**The two orientations are identical, linkage for linkage.** The")
        A("pair-forming rule is symmetric -- a blank is forgiven on either record,")
        A("every qualifying candidate is kept, alternative readings are tested both ways --")
        A("so which source sits on the left cannot change which pairs form. The second")
        A("column is kept as the standing check that this is still true.")
    else:
        A("⚠ **The two orientations DIFFER.** The pair-forming rule is meant to be")
        A("symmetric; a difference here means it no longer is. Investigate before quoting.")
    A("")
    A("## Every linkage")
    A("")
    A("| linkage | pairs | both name a place | differing | % of both |")
    A("|---|---:|---:|---:|---:|")
    for key in ORDER:
        if key not in o:
            continue
        A(f"| **{TITLE[key]}** | | | | |")
        for tag in tags:
            row = o[key].get(tag)
            if not row:
                continue
            A(f"| `{tag}` | {row['pairs']:,} | {row['both_name_a_place']:,} "
              f"| {row['differing']:,} | {pct(row['differing_pct_of_both'])} |")
        tot_p = sum(r["pairs"] for r in o[key].values())
        tot_b = sum(r["both_name_a_place"] for r in o[key].values())
        tot_d = sum(r["differing"] for r in o[key].values())
        A(f"| **total** | **{tot_p:,}** | **{tot_b:,}** | **{tot_d:,}** "
          f"| **{100.0*tot_d/tot_b:.2f}%** |")
    A("")
    A("## The six relations in full")
    A("")
    A("Counts per linkage, published orientation first. Relations in the order")
    A("`pairbook.RELATIONS` defines them.")
    A("")
    rels = prov["relations_in_order"]
    for key in ORDER:
        if key not in o:
            continue
        A(f"### {TITLE[key]}")
        A("")
        A("| linkage | " + " | ".join(f"[{i}]" for i in range(len(rels))) + " |")
        A("|---" * (len(rels) + 1) + "|")
        for tag in tags:
            row = o[key].get(tag)
            if not row:
                continue
            A(f"| `{tag}` | " + " | ".join(f"{row['relations'][r]:,}" for r in rels) + " |")
        A("")
    A("Key to the columns:")
    A("")
    for i, r in enumerate(rels):
        A(f"* **[{i}]** {r}")
    A("")
    target = os.path.join(HERE, "README.md")
    with open(target, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"wrote {target} ({len(lines)} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
