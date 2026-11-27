# -*- coding: utf-8 -*-
"""Compare the published orientation against the reversed one, linkage by linkage.

    python3 compare.py ../build ../build_reversed

Reads the pair files of two builds and reports, for each of the seventeen
linkages, how many links each orientation finds and -- more to the point --
how many they find *in common*.

Why the overlap is the number that matters
------------------------------------------
Reversing an orientation is not a strictness dial.  ``allow_empty_*`` forgives
a blank on the left-hand record only, so the two orientations forgive blanks on
*different sides* and select overlapping but different sets of links.  A net
count that moved by twelve could be twelve gained, or six hundred lost against
six hundred and twelve gained.  Only the set difference distinguishes those,
and they mean opposite things.

Pairs are compared as ``(source, record_id)`` two-tuples keyed by source name,
so that ``miletic__jms`` and ``jms__miletic`` describe the same pair and the
comparison is not confused by the side a record happens to sit on.
"""

from __future__ import annotations

import json
import os
import sys
from typing import Dict, Set, Tuple

#: Where the comparison is written: ``<repo>/orientation``, beside the builds
#: and read by ``checknums.py --extra-stats`` by default -- not this package's
#: directory (the results live beside the builds, not beside the code).
OUT_DIR = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "orientation"))

from analysis import pairs as pairs_module   # noqa: E402
from analysis.paths import Paths             # noqa: E402

Pair = Tuple[Tuple[str, str], Tuple[str, str]]


def key(name: str) -> str:
    """``miletic__jms`` and ``jms__miletic`` both become ``jms+miletic``."""
    return "+".join(sorted(name.split("__")))


def load(paths: Paths) -> Dict[str, Dict[str, object]]:
    """Every pair file in one build, keyed by orientation-free linkage name."""
    out: Dict[str, Dict[str, object]] = {}
    for stem in pairs_module.available(paths):
        pairset = pairs_module.read(pairs_module.path_for(paths, *stem.split("__")))
        links: Set[Pair] = set()
        for row in pairset.links():
            left = (pairset.left_source, row.left_id)
            right = (pairset.right_source, row.right_id)
            links.add((left, right) if left[0] < right[0] else (right, left))
        out[key(stem)] = {
            "stem": stem,
            "left": pairset.left_source,
            "links": links,
            "review": len(pairset.review()),
            "reached": {
                pairset.left_source: len({r.left_id for r in pairset.links()}),
                pairset.right_source: len({r.right_id for r in pairset.links()}),
            },
            "records": {
                pairset.left_source: pairset.left_records,
                pairset.right_source: pairset.right_records,
            },
        }
    return out


def checkable_pct(root: str) -> float:
    """One build's headline checkability, read from its own stats file."""
    path = os.path.join(root, "analysis", "verifiability_stats.json")
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)["checkability"]["checkable_pct"]


def main(argv):
    if len(argv) != 2:
        raise SystemExit("usage: python3 -m orientation.compare PUBLISHED_BUILD REVERSED_BUILD")
    published = load(Paths(argv[0]))
    reversed_ = load(Paths(argv[1]))

    missing = set(published) ^ set(reversed_)
    if missing:
        raise SystemExit("the two builds do not hold the same linkages: "
                         + ", ".join(sorted(missing)))

    rows = []
    for name in sorted(published, key=lambda k: -len(published[k]["links"])):
        a, b = published[name], reversed_[name]
        shared = a["links"] & b["links"]
        rows.append({
            "linkage": name,
            "published_orientation": a["stem"],
            "reversed_orientation": b["stem"],
            "published_links": len(a["links"]),
            "reversed_links": len(b["links"]),
            "shared": len(shared),
            "lost": len(a["links"] - b["links"]),
            "gained": len(b["links"] - a["links"]),
            "published_reached": a["reached"],
            "reversed_reached": b["reached"],
            "published_review": a["review"],
            "reversed_review": b["review"],
        })

    total = {
        "published_links": sum(r["published_links"] for r in rows),
        "reversed_links": sum(r["reversed_links"] for r in rows),
        "shared": sum(r["shared"] for r in rows),
        "lost": sum(r["lost"] for r in rows),
        "gained": sum(r["gained"] for r in rows),
    }
    turned = [r for r in rows
              if r["published_orientation"] != r["reversed_orientation"]]
    headline = {
        "linkages_total": len(rows),
        "linkages_reversed": len(turned),
        "linkages_unchanged_by_construction": [
            r["published_orientation"] for r in rows if r not in turned],
        "links_published": sum(r["published_links"] for r in turned),
        "links_reversed": sum(r["reversed_links"] for r in turned),
        "links_lost": sum(r["lost"] for r in turned),
        "links_gained": sum(r["gained"] for r in turned),
        "checkable_pct_published": checkable_pct(argv[0]),
        "checkable_pct_reversed": checkable_pct(argv[1]),
    }

    print(f"{'linkage':<18} {'published':>10} {'reversed':>10} {'shared':>9} "
          f"{'lost':>9} {'gained':>9}   published / reversed file")
    print("-" * 110)
    for r in rows:
        print(f"{r['linkage']:<18} {r['published_links']:>10,} "
              f"{r['reversed_links']:>10,} {r['shared']:>9,} "
              f"{r['lost']:>9,} {r['gained']:>9,}   "
              f"{r['published_orientation']} / {r['reversed_orientation']}")
    print("-" * 110)
    print(f"{'total':<18} {total['published_links']:>10,} "
          f"{total['reversed_links']:>10,} {total['shared']:>9,} "
          f"{total['lost']:>9,} {total['gained']:>9,}")

    here = OUT_DIR
    out = os.path.join(here, "orientation_comparison.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"linkages": rows, "total": total, "headline": headline}, fh,
                  ensure_ascii=False, indent=2, sort_keys=True)
    print(f"\nwrote {out}")

    # The manuscript's own checker, ``checknums.py``, reads ``*_stats.json``
    # and reports any printed number it cannot find as a debt.  Its rule is
    # that a debt may only be excused when *no re-run could ever produce the
    # number*, which is not true of these -- so they are stated here, in the
    # shape it reads, and it is pointed at this directory.
    #
    # Only the figures the paper actually prints.  The full table stays in the
    # comparison file above and is deliberately not offered to the checker: a
    # stats file it scans is also a stats file some unrelated sentence can
    # match a number against by accident, and the smaller that surface is the
    # less often the check passes for the wrong reason.
    # Stamped with the two builds it compared, so that the paper's checker
    # can tell which build these figures belong to; without provenance
    # checknums could only use the file unchecked.
    def digest_of(build):
        with open(os.path.join(Paths(build).analysis, "link_all_stats.json"),
                  encoding="utf-8") as handle:
            return json.load(handle)["_provenance"]["code_digest"]
    headline = dict(headline)
    headline["_provenance"] = {"code_digest": digest_of(argv[0]),
                               "reversed_build_code_digest": digest_of(argv[1])}
    stats = os.path.join(here, "orientation_stats.json")
    with open(stats, "w", encoding="utf-8") as fh:
        json.dump(headline, fh, ensure_ascii=False, indent=2, sort_keys=True)
    print(f"wrote {stats}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
