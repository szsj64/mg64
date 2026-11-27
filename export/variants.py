# -*- coding: utf-8 -*-
"""What a pair looks like under a different setting, and under a different method.

    python3 -m export.variants -v
    python3 -m export.variants --linkage jms__mg64 --force

Every count this study publishes comes from one configuration of one
deterministic linkage.  Two questions a reader can reasonably ask about an
individual pair are not answerable from that alone:

**Would this pair still be made if the birth years were allowed to differ?**
:mod:`analysis.sensitivity` answers it in aggregate -- the principal linkage
finds 1,800 differing-place cases at the paper's setting and 2,923 at a
tolerance of five -- but it reports *counts* and never writes the variant pair
sets, so the question cannot be put to a row.

**Would a probabilistic method have endorsed it?**
:mod:`analysis.fs_crossref` answers that one in aggregate too, and says in its
own docstring that "the pair files are not touched".

This module computes both, per pair, into a sidecar the exporters join
against.  It answers nothing new; it makes an existing answer addressable.

Why this is in ``export/`` and not in ``analysis/``
---------------------------------------------------
``analysis/`` is inside the code digest, and this study's rule is that the
packages behind the published numbers are run, not modified.  Nothing here is a
published number -- the sidecar is read only by exporters -- so putting it here
leaves the digest still while the presentation moves.

It does **not** reimplement either analysis.  The tolerance configurations come
from :data:`analysis.sensitivity.VARIANTS_BY_NAME`, so each variant is set up by
the module that defines it, and the probabilistic pass goes through
:func:`analysis.fs_crossref.fs_config` and its verdict vocabulary.  Both were
checked against the published figures when this was written: tolerance 2 yields
44,760 pairs, which is what ``sensitivity_stats.json`` states, and the principal
linkage's verdicts come out 35,047 / 6,654 / 1,678, which is what
``fs_crossref_stats.json`` states.  :func:`check` re-asserts both on every run,
because a sidecar that quietly disagreed with the published analysis would be
worse than no sidecar: the exporters would show one thing and the paper another.

What it costs
-------------
MEASURED: about seventeen seconds a tolerance and three quarters of a minute for
the probabilistic pass -- roughly two and a half minutes for the principal
linkage.  Cheap enough to rerun, not cheap enough to repeat on every page build,
so the sidecar is cached and recomputed only when the code digest it was written
under stops matching.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from typing import Dict, List, Optional, Sequence, Tuple

from analysis import fs_crossref
from analysis import pairs as pairs_module
from analysis import runner, sensitivity
from analysis.paths import Paths
from analysis.link_all import linkages
from linkkit.linkage import link_records

#: The sidecar's own format, so a reader of the file knows what it is.
FORMAT = "jrl-pair-variants/1"

#: Where the sidecars live, under the build.
DIRNAME = os.path.join("reports", "pair_variants")

#: The paper's configuration is the zero of the birth-year sweep -- the
#: principal config sets ``max_birth_year_difference=0`` -- so the base pair
#: file *is* tolerance 0 and only 1 to 5 are recomputed.
BASE_TOLERANCE = 0
TOLERANCES: Tuple[int, ...] = (BASE_TOLERANCE,) + sensitivity.BIRTH_YEAR_TOLERANCES

#: Short codes for the verdict vocabulary, so that a per-pair field costs four
#: characters and not forty across tens of thousands of rows.  The long names
#: are :mod:`analysis.fs_crossref`'s and are the ones a reader should see.
FS_CODES = {fs_crossref.ENDORSED: "E", fs_crossref.REVIEW: "R",
            fs_crossref.BELOW: "B"}
FS_TEXT = {
    "E": "the model endorses it (at or above the upper threshold)",
    "R": "the model leaves it undecided (in the review band)",
    "B": "the model does not endorse it (below the review band)",
    "": "not scored",
}

#: What the tolerance sweep and the probabilistic pass are known to produce on
#: this build, from the two published stats files.  Asserted rather than
#: trusted; see :func:`check`.
#: The linkages whose sidecar is checked against the published analyses.
CHECKED = ("jms__mg64",)


def known(paths, linkage_name: str) -> Optional[Dict[str, object]]:
    """What the published analyses say, read from the build's own stats files.

    Constants here would hold one build's numbers, so on every later build
    the check would refuse a correct sidecar, the sidecar would never be
    rewritten, and the pages would keep showing the stale one.  Read from the
    stats of the build being exported, the check compares like with like.
    """
    if linkage_name not in CHECKED:
        return None
    with open(os.path.join(paths.analysis, "sensitivity_stats.json"),
              encoding="utf8") as handle:
        sens = json.load(handle)["variants"]
    with open(os.path.join(paths.analysis, "fs_crossref_stats.json"),
              encoding="utf8") as handle:
        verdicts = json.load(handle)["linkages"][linkage_name]["by_verdict"]
    return {
        "tolerance_pairs": {2: sens["birth_year_tolerance_2"]["pairs"]},
        "fs_verdicts": {"E": verdicts["at_or_above_the_upper_threshold"],
                        "R": verdicts["in_the_review_band"],
                        "B": verdicts["below_the_review_band"]},
    }


def sidecar_path(paths, linkage_name: str) -> str:
    return os.path.join(paths.root, DIRNAME, linkage_name + ".json")


def _pairset_ids(pairset) -> set:
    return {(row.left_id, row.right_id) for row in pairset.links()}


def compute(run, linkage, verbose: bool = False) -> Dict[str, object]:
    """Run the tolerance sweep and the probabilistic pass over one linkage."""
    left = run.corpus.get(linkage.left)
    right = run.corpus.get(linkage.right)

    stored = pairs_module.load(run.paths, linkage.left, linkage.right)
    base_ids = _pairset_ids(stored)

    # ---- the birth-year sweep -------------------------------------------
    # Tolerance 0 is the stored file; the rest are recomputed through the
    # variant's own ``config()``, so the setting is defined in one place.
    by_tolerance: Dict[int, set] = {BASE_TOLERANCE: base_ids}
    for width in sensitivity.BIRTH_YEAR_TOLERANCES:
        variant = sensitivity.VARIANTS_BY_NAME[f"birth_year_tolerance_{width}"]
        started = time.time()
        result = link_records(left, right, variant.config())
        found = pairs_module.from_result(linkage.left, linkage.right, result)
        by_tolerance[width] = _pairset_ids(found)
        if verbose:
            print("  tolerance {}: {:,} pairs in {:.0f}s".format(
                width, len(by_tolerance[width]), time.time() - started),
                file=sys.stderr)

    # ---- the probabilistic pass -----------------------------------------
    started = time.time()
    scored = pairs_module.from_result(
        linkage.left, linkage.right,
        link_records(left, right, fs_crossref.fs_config(linkage.config, False)))
    fs_links, fs_review = fs_crossref._zones(scored)
    verdicts = fs_crossref._verdicts(
        {(row.left_id, row.right_id) for row in stored.links()},
        fs_links, fs_review)
    if verbose:
        print("  probabilistic pass in {:.0f}s".format(time.time() - started),
              file=sys.stderr)

    # ---- one row per pair, over the union of every tolerance ------------
    # The union and not the base set: a pair that only a wider window makes is
    # exactly what the sweep is for, and it has no row otherwise.
    everything = set().union(*by_tolerance.values())
    rows: List[List[object]] = []
    for left_id, right_id in sorted(everything):
        mask = "".join(str(width) for width in TOLERANCES
                       if (left_id, right_id) in by_tolerance[width])
        rows.append([left_id, right_id, mask,
                     FS_CODES.get(verdicts.get((left_id, right_id)), "")])

    return {
        "_format": FORMAT,
        "linkage": linkage.name,
        "code_digest": runner.code_digest()[:16],
        "written": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()),
        "note": "Each row is [left id, right id, the birth-year tolerances at "
                "which the deterministic linkage forms the pair, the "
                "Fellegi-Sunter verdict on it]. The verdict is only ever set "
                "for a pair the paper's own configuration makes, because that "
                "is the set fs_crossref scores.",
        "tolerances": list(TOLERANCES),
        "tolerance_pairs": {str(width): len(by_tolerance[width])
                            for width in TOLERANCES},
        "fs_verdicts": {code: sum(1 for row in rows if row[3] == code)
                        for code in ("E", "R", "B")},
        "fs_text": FS_TEXT,
        "pairs": rows,
    }


def check(doc: Dict[str, object], paths=None) -> List[str]:
    """Complaints, if the sidecar disagrees with the published analyses."""
    expected = known(paths or Paths(), doc["linkage"])
    if not expected:
        return []
    problems = []
    for width, want in expected["tolerance_pairs"].items():
        got = doc["tolerance_pairs"].get(str(width))
        if got != want:
            problems.append(
                "tolerance {}: {:,} pairs here, {:,} in sensitivity_stats.json"
                .format(width, got or 0, want))
    for code, want in expected["fs_verdicts"].items():
        got = doc["fs_verdicts"].get(code)
        if got != want:
            problems.append(
                "verdict {}: {:,} here, {:,} in fs_crossref_stats.json"
                .format(code, got or 0, want))
    return problems


def load(paths, linkage_name: str) -> Optional[Dict[str, object]]:
    """The sidecar, or ``None`` if it has not been computed.

    Refuses one written by another build: otherwise the overview page and
    the principal workbook and page could show the tolerance and
    Fellegi--Sunter columns of a sidecar written many builds earlier, under
    exports stamped with the current digest.  :func:`ensure` is the way to a current one.
    """
    path = sidecar_path(paths, linkage_name)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf8") as handle:
        doc = json.load(handle)
    digest = runner.code_digest()[:16]
    if doc.get("code_digest") != digest:
        raise SystemExit(
            f"{path} was written by build {doc.get('code_digest')}, and the code "
            f"on disk is {digest}.\nRe-run:  python3 -m export.variants "
            f"--linkage {linkage_name}")
    return doc


def by_pair(doc: Dict[str, object]) -> Dict[Tuple[str, str], Tuple[str, str]]:
    """``{(left id, right id): (tolerance mask, verdict code)}``."""
    return {(row[0], row[1]): (row[2], row[3]) for row in doc["pairs"]}


def ensure(run, linkage, force: bool = False, verbose: bool = False) -> str:
    """The sidecar's path, computing it if it is missing or from another build."""
    path = sidecar_path(run.paths, linkage.name)
    digest = runner.code_digest()[:16]
    if not force and os.path.exists(path):
        with open(path, encoding="utf8") as handle:
            existing = json.load(handle)
        if existing.get("code_digest") == digest \
                and existing.get("_format") == FORMAT:
            if verbose:
                print("{}: reusing {}".format(linkage.name, path),
                      file=sys.stderr)
            return path
        if verbose:
            print("{}: recomputing, the cached sidecar is from build {}"
                  .format(linkage.name, existing.get("code_digest")),
                  file=sys.stderr)
    doc = compute(run, linkage, verbose=verbose)
    problems = check(doc, run.paths)
    if problems:
        raise SystemExit(
            "{} disagrees with the published analysis:\n  {}\nThe sidecar is "
            "meant to make an existing answer addressable, not a new one. "
            "Something has moved; do not ship this."
            .format(linkage.name, "\n  ".join(problems)))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf8") as handle:
        json.dump(doc, handle, ensure_ascii=False, indent=1)
    return path


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").strip().splitlines()[0],
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--linkage", default="jms__mg64",
                        help="Which linkage to compute for. The birth-year "
                             "sweep is defined on the principal linkage, so "
                             "that is the default and the useful case.")
    parser.add_argument("--force", action="store_true",
                        help="Recompute even if the cached sidecar matches "
                             "this build.")
    parser.add_argument("-b", "--build", default=None,
                        help="Build directory. Defaults to the usual one.")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    run = runner.Run("variants", argparse.Namespace(
        verbose=args.verbose, build=args.build, out=None))
    chosen = [one for one in linkages() if one.name == args.linkage]
    if not chosen:
        raise SystemExit("no such linkage: %s" % args.linkage)
    path = ensure(run, chosen[0], force=args.force, verbose=args.verbose)
    doc = load(run.paths, args.linkage)
    print("wrote" if args.force else "have", path)
    print("  pairs by tolerance:", ", ".join(
        "{}={:,}".format(width, doc["tolerance_pairs"][str(width)])
        for width in doc["tolerances"]))
    print("  probabilistic verdicts:", ", ".join(
        "{}={:,}".format(code, count)
        for code, count in doc["fs_verdicts"].items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
