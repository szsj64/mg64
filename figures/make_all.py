# -*- coding: utf-8 -*-
"""Draw every figure in the paper, in one command.

    python3 -m figures.make_all
    python3 -m figures.make_all --only verifiability

Each figure module is a program in its own right and can be run alone while it
is being worked on; this is the driver that produces the whole set, and it is
what the manuscript's figures are actually built with.  Running them one by one
by hand is how a paper ends up with one figure drawn from an older build than
the rest.

The exit status is the number of figures that failed, so the command can be
used in a build without anyone having to read its output.  A figure that
detects a defect in itself -- :mod:`figures.pipeline` exits non-zero when a
label overflows its box -- counts as a failure here too.

Determinism
-----------
``--check`` draws every figure twice into two scratch directories and compares
the bytes.  The figures are supposed to be reproducible (see
:mod:`figures.base`), and the only way to know that they still are is to do it.
A figure that fails this check is usually one that has started reading
something outside its stats file.
"""

from __future__ import annotations

import argparse
import filecmp
import importlib
import json
import os
import sys
import tempfile
from typing import Dict, List, Optional, Sequence, Tuple

from figures import base

#: Every figure module in the package, in the order the paper presents them,
#: with the analyses whose stats file it reads.  Adding a figure means adding
#: it here; there is no discovery by globbing, because the order matters and a
#: directory listing does not have one.
#:
#: The second half of each entry is what :func:`_report_digest` checks, and it
#: is here rather than in that function because it was in that function and had
#: drifted: the list there named ``aggregate``, which no figure reads, and so
#: the driver was reporting the digest of an analysis that had nothing to do
#: with the images it had just drawn.  ``pipeline`` reads nothing -- it is a
#: diagram of the code and not of a result -- and says so with an empty tuple
#: rather than by being left out.
#:
#: Being in this dictionary means the figure is drawn; it is not a claim that
#: the paper prints it (``heaping_indices`` is drawn and not printed, and
#: ``sources`` spent one revision in that state before the manuscript took its
#: figure back).  A drawn-but-unprinted figure is kept deliberately: it is a
#: correct and reproducible description of the study, it is what the released
#: repository shows somebody who wants to see the result at a glance without
#: running an analysis, and deleting working, tested code to tidy a listing is
#: a loss.
FIGURES: Dict[str, Tuple[str, ...]] = {
    "pipeline": (),
    "sources": ("inventory_table",),
    "verifiability": ("verifiability",),
    "verdicts": ("verifiability",),
    "sensitivity": ("sensitivity",),
    "tiers": ("aggregate",),
    "contradictions": ("triangulate",),
    "survival": ("triangulate",),
    "age_heaping": ("age_heaping",),
    "heaping_indices": ("age_heaping",),
    "variant_readings": ("age_heaping", "dq_audit"),
    "linked_pairs": ("triangulate",),
    "probabilistic": ("fs_crossref",),
    "provenance": ("verifiability",),
    "disputed_places": ("triangulate",),
}


def _run_one(name: str, argv: List[str]) -> int:
    """Run one figure module's ``main`` and return its exit status."""
    module = importlib.import_module(f"figures.{name}")
    return int(module.main(argv) or 0)


def _draw_all(names: Sequence[str], argv: List[str], verbose: bool) -> List[str]:
    """Draw the named figures; returns the names of those that failed."""
    failed = []
    for name in names:
        try:
            status = _run_one(name, argv)
        except SystemExit as exc:
            # ``base.load_stats`` raises SystemExit with an instruction when
            # the analysis behind a figure has not been run.  One missing
            # stats file should not stop the other figures from being drawn,
            # so it is reported and the driver carries on.
            print(f"{name}: {exc}", file=sys.stderr)
            status = 1
        except Exception as exc:                      # noqa: BLE001
            print(f"{name}: {type(exc).__name__}: {exc}", file=sys.stderr)
            status = 1
        if status:
            failed.append(name)
        elif verbose:
            print(f"  {name}: ok")
    return failed


def _check_determinism(names: Sequence[str],
                       build: Optional[str]) -> Tuple[List[str], List[str]]:
    """Draw everything twice into scratch directories and diff the bytes.

    Returns ``(failed, differing)``: the figures that did not draw, and the
    files whose bytes differ between the two runs.

    Both halves are returned because discarding the first would turn this
    check into the opposite of a check.  A figure that raises writes no file;
    a file that was never written is not in ``listdir``; nothing is compared;
    the loop finds no differences and the caller announces that every figure
    is byte-identical -- a reproducibility check that passes most loudly when
    nothing reproduced at all.

    A figure that fails in *both* runs is therefore reported as a failure and
    not as agreement, and so is a run that produced fewer files than there are
    figures.
    """
    differing: List[str] = []
    failed: List[str] = []
    with tempfile.TemporaryDirectory() as first, \
            tempfile.TemporaryDirectory() as second:
        for out in (first, second):
            argv = ["--img", out] + (["--build", build] if build else [])
            for name in _draw_all(names, argv, verbose=False):
                if name not in failed:
                    failed.append(name)
        drawn = sorted(os.listdir(first))
        for filename in drawn:
            a = os.path.join(first, filename)
            b = os.path.join(second, filename)
            if not os.path.exists(b) or not filecmp.cmp(a, b, shallow=False):
                differing.append(filename)
        # A figure module could in principle exit 0 and write nothing.  The
        # count is checked rather than trusted, for the same reason as above.
        if not failed and len(drawn) < len(names):
            failed.append(f"(only {len(drawn)} of {len(names)} files written)")
    return failed, differing


def _report_digest(build: Optional[str], names: Sequence[str]):
    """Say which code digest the drawn figures came from, and whether it is current.

    A figure is the form in which a number reaches a reader who will never open
    a report, so the digest that would let that number be traced has to be
    printed by the step that draws it.  Without this, the manuscript's sentence
    naming the digest its figures were produced at rests on whoever ran the
    commands having run them in the right order, which is exactly the kind of
    guarantee the digest exists to replace.

    A stale build is reported and not refused.  Redrawing a figure from an
    archived build is a legitimate thing to want -- it is how an old result is
    reproduced -- and the useful response is to name both digests and let the
    person decide, not to make the archived build unusable.
    """
    from analysis.paths import Paths
    from analysis.runner import code_digest

    paths = Paths(build)
    digests = set()
    behind = sorted({stats for name in names for stats in FIGURES[name]})
    for name in behind:
        path = os.path.join(paths.analysis, f"{name}_stats.json")
        if not os.path.exists(path):
            continue
        with open(path, "r", encoding="utf-8") as fh:
            digests.add(json.load(fh).get("_provenance", {}).get("code_digest"))
    if not digests:
        return
    if len(digests) > 1:
        print("WARNING: the stats behind these figures come from more than one "
              "version of the code; re-run  python3 -m analysis.run_all",
              file=sys.stderr)
        return
    drawn_at = digests.pop()
    current = code_digest()
    print(f"figures drawn from stats at code digest {str(drawn_at)[:16]}")
    if drawn_at != current:
        print(f"WARNING: the code on disk is at {current[:16]}; these figures "
              "are from an earlier build.  Re-run  python3 -m analysis.run_all",
              file=sys.stderr)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description=(__doc__ or "").strip().splitlines()[0],
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", default=None, metavar="DIR",
                    help="Build root holding the analysis outputs "
                         "(default: $JRL_BUILD, else <repo>/../build).")
    ap.add_argument("--img", default=base.DEFAULT_IMG_DIR, metavar="DIR",
                    help=f"Where to write the images "
                         f"(default {base.DEFAULT_IMG_DIR}).")
    ap.add_argument("--only", nargs="+", metavar="NAME", choices=tuple(FIGURES),
                    help="Draw only the named figures.")
    ap.add_argument("--check", action="store_true",
                    help="Draw everything twice and report any figure whose "
                         "bytes differ between the two runs.")
    ap.add_argument("-v", "--verbose", action="store_true",
                    help="Name each figure as it succeeds.")
    args = ap.parse_args(argv)

    names = tuple(args.only) if args.only else tuple(FIGURES)

    if args.check:
        failed, differing = _check_determinism(names, args.build)
        for filename in differing:
            print(f"NOT REPRODUCIBLE: {filename}", file=sys.stderr)
        if failed:
            print(f"DID NOT DRAW: {', '.join(failed)}", file=sys.stderr)
        if failed or differing:
            # Nothing is claimed about the figures that did draw identically,
            # because the useful message here is that the check did not run to
            # completion, and a success line printed beside a failure line is
            # the thing a reader skims past.
            return len(failed) + len(differing)
        print(f"{len(names)} figures are byte-identical across two runs")
        return 0

    passthrough = ["--img", args.img] + (
        ["--build", args.build] if args.build else [])
    failed = _draw_all(names, passthrough, args.verbose)
    if failed:
        print(f"{len(failed)} of {len(names)} figures failed: "
              f"{', '.join(failed)}", file=sys.stderr)
    _report_digest(args.build, names)
    return len(failed)


if __name__ == "__main__":
    raise SystemExit(main())
