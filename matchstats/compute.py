# -*- coding: utf-8 -*-
"""Death-place relations for every linkage, under both orientations.

    python3 -m matchstats.compute        (from code/; writes ../matchstats/)

Why this exists
---------------
``analysis.aggregate`` computes the death-place comparison for the principal
linkage only -- the 1,800 the paper reports.  Every other linkage has the same
comparison available in its pair file and nothing was writing it down, so those
figures were being recomputed by hand each time they came up.  This writes them
once, for both orientations, and ``matchstats.json`` is the thing to read
instead of recalculating.

The measure is :data:`export.pairbook.DIFFERING` -- relations [2] and [3] of the
six: "they name different places outside the Jasenovac sites" and "one names the
Jasenovac sites and the other a place outside them".  For ``jms__mg64`` it must
reproduce ``analysis.aggregate``'s headline figure exactly -- 1,800 when this was
written, 2,296 at digest 7fa7c976fc6b2deb -- which is the check that this is the
study's own object and not a new one.  ``report.py`` re-checks it on every run.

Two orientations, both already built at the current digest:

``published``   ``../build``           the source with FEWER RECORDS on the left
``jms_left``    ``../build_reversed``  the PRINCIPAL LIST on the left

The two columns are identical: the pair-forming rule is
symmetric, so orientation cannot change which pairs form (measured: 0 of 113,012
reversing links changed).  The second column is kept as the standing check.

Nothing here is inside a hashed package, and nothing is written to either
build: the pair files are read, never regenerated.
"""

from __future__ import annotations

import json
import os
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
#: Where the results live: beside the builds, not inside the released code.
OUT_DIR = os.path.join(REPO, "matchstats")

from analysis import corpus as corpus_module, pairs as pairs_module, paths as paths_module  # noqa: E402
from analysis.runner import code_digest                                                      # noqa: E402
from export import pairbook                                                                  # noqa: E402

BUILDS = [("published", os.path.join(REPO, "build")),
          ("jms_left", os.path.join(REPO, "build_reversed"))]

#: The reversed build names its pair files in the reversed orientation --
#: ``jms__auschwitz``, not ``auschwitz__jms`` -- and ``pairbook._config_for``
#: resolves a name against ``analysis.link_all.linkages()``.  Each build is
#: therefore read in its own orientation (``analysis.link_all.orientation``),
#: set explicitly before it and restored after, so the two builds can be
#: read in either order.
ORIENTATION_OF = {"published": "published", "jms_left": "reversed"}


#: The two relations under which the pair says nothing comparable about place.
NOT_COMPARABLE = (pairbook.RELATION_VALUES[4], pairbook.RELATION_VALUES[5])


def one_build(label, root):
    paths = paths_module.Paths(root)
    corpus = corpus_module.Corpus(paths)
    out = {}
    for tag in sorted(pairs_module.available(paths)):
        began = time.time()
        links, _review, _near = pairbook.build(tag, paths=paths, corpus=corpus)
        counts = {value: 0 for value, _text in pairbook.RELATIONS}
        for row in links:
            counts[row.death_place_relation] += 1
        pairs = len(links)
        both = pairs - sum(counts[r] for r in NOT_COMPARABLE)
        differing = sum(counts[r] for r in pairbook.DIFFERING)
        out[tag] = {
            "pairs": pairs,
            "both_name_a_place": both,
            "differing": differing,
            "differing_pct_of_both": round(100.0 * differing / both, 2) if both else None,
            "differing_pct_of_pairs": round(100.0 * differing / pairs, 2) if pairs else None,
            "relations": counts,
        }
        print("   %-10s %-20s pairs %7d  both %7d  differ %6d  [%.0fs]"
              % (label, tag, pairs, both, differing, time.time() - began), flush=True)
    return out


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="Death-place relations per linkage, both orientations.")
    ap.add_argument("--published", default=BUILDS[0][1], help="the published build")
    ap.add_argument("--reversed", default=BUILDS[1][1], help="the reversed scratch build")
    args = ap.parse_args(argv)
    BUILDS[:] = [("published", os.path.abspath(args.published)),
                 ("jms_left", os.path.abspath(args.reversed))]
    payload = {
        "_provenance": {
            # no timestamp: the paper states that nothing in the package that
            # computes a number reads the clock, and two runs over one build
            # must write the same bytes; the digest identifies it
            "code_digest": code_digest(),
            "measure": "export.pairbook.DIFFERING",
            "differing_relations": list(pairbook.DIFFERING),
            "relations_in_order": [v for v, _t in pairbook.RELATIONS],
            "builds": dict(BUILDS),
        },
        "orientations": {},
    }
    target = os.path.join(OUT_DIR, "matchstats.json")

    def save():
        with open(target, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=1, ensure_ascii=False, sort_keys=True)
            handle.write("\n")

    before = os.environ.get("JRL_ORIENTATION")
    for label, root in BUILDS:
        os.environ["JRL_ORIENTATION"] = ORIENTATION_OF[label]
        print("== %s  (%s, %s orientation)" % (label, root, ORIENTATION_OF[label]),
              flush=True)
        payload["orientations"][label] = one_build(label, root)
        save()                      # partial, so a crash costs one orientation
        print("   saved %s" % label, flush=True)
    if before is None:
        os.environ.pop("JRL_ORIENTATION", None)
    else:
        os.environ["JRL_ORIENTATION"] = before
    print("\nwrote " + target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
