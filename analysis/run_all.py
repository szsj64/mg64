# -*- coding: utf-8 -*-
"""Run every analysis in the package, in dependency order, in one command.

    python3 -m analysis.run_all -v
    python3 -m analysis.run_all --only verifiability adjudicate
    python3 -m analysis.run_all --digest-check

Why this exists rather than a note in a README saying "run these fifteen"
-------------------------------------------------------------------------
Every output carries a ``code_digest`` over the source of ``analysis``,
``linkkit`` and ``sources`` (see :func:`analysis.runner.code_digest`), and the
whole value of that digest is that a set of outputs sharing one is known to
have been produced by one version of the code.  Running the modules by hand
defeats it silently: change one loader, re-run the three analyses that
obviously depend on it, and the build now holds a directory of files of which
most were computed by code that no longer exists.  Nothing complains, the
numbers are individually correct, and the paper quotes them side by side.

That happened during the writing of this package -- a fix to
:mod:`analysis.age_heaping` left its stats file carrying a digest none of the
others shared -- and this module is the answer to it.  The rule the
package works under is: after any change to a loader or an analysis, run the
whole suite, not the part that looks affected.

``--digest-check`` verifies the property afterward, by reading the digest out
of every ``*_stats.json`` in the build and reporting any that disagree.  It is
cheap, it needs no data, and it is the one check that catches a stale number
that is otherwise indistinguishable from a fresh one.

Order
-----
:data:`ORDER` is a dependency order, not an alphabetical one.  ``link_all``
writes the pair files that every other module reads, so it goes first;
``inventory_table`` reports how many records appear in a link, so it goes last.
Between those two the modules are independent of each other and the order is
the one the report directory reads best in.
"""

from __future__ import annotations

import argparse
import glob
import importlib
import json
import os
import sys
from typing import Dict, List, Optional, Sequence, Tuple

from analysis import runner
from analysis.paths import Paths

#: Every analysis module, in the order they must run.  See the module
#: docstring: this is a dependency order.  A new analysis is added here, and
#: there is deliberately no discovery by globbing the directory -- a glob has
#: no order and would happily run an audit before the linkage it audits.
ORDER: Tuple[str, ...] = (
    "link_all",          # writes the pair files everything below reads
    "aggregate",
    "verifiability",
    "adjudicate",
    "triangulate",
    "person_resolution",  # reconciles its person count against triangulate's,
                          # so it must come after it and fails the run if the
                          # two have drifted apart
    "sensitivity",
    "declared_provenance",
    "fs_crossref",
    "combat_deaths",
    "match_provenance",
    "age_heaping",
    "dq_audit",
    "validate_parse",
    "spot_audit",
    "inventory_table",   # reports linkage reach, so it runs after the linkage
)


def _run_one(name: str, argv: List[str]) -> int:
    """Run one analysis module's ``main`` and return its exit status."""
    module = importlib.import_module(f"analysis.{name}")
    return int(module.main(argv) or 0)


def digests(paths: Paths) -> Dict[str, str]:
    """The ``code_digest`` recorded in every stats file in the build."""
    found = {}
    for path in sorted(glob.glob(os.path.join(paths.analysis, "*_stats.json"))):
        with open(path, "r", encoding="utf-8") as fh:
            payload = json.load(fh)
        digest = payload.get("_provenance", {}).get("code_digest")
        found[os.path.basename(path)] = digest or "(none recorded)"
    return found


def report_digests(paths: Paths) -> int:
    """Print the digest of every stats file; non-zero if they are not all one.

    The current code's digest is printed too, because a build whose stats files
    all agree with each other but not with the code on disk is the other way to
    hold stale numbers -- and it is the more comfortable one, since everything
    looks consistent.
    """
    found = digests(paths)
    if not found:
        print(f"no stats files in {paths.analysis}", file=sys.stderr)
        return 1

    current = runner.code_digest()
    distinct = sorted(set(found.values()))
    width = max(len(name) for name in found)
    for name, digest in found.items():
        mark = " " if digest == current else "*"
        print(f"{mark} {name:<{width}}  {digest[:16]}")
    print(f"  {'code on disk':<{width}}  {current[:16]}")

    # The same question for the data: every stats file that read a source
    # must have read the same records of it.  The digest cannot see a change
    # made outside the hashed packages -- a re-extraction of an input -- so a
    # build re-run with only --only after one would otherwise look clean.
    seen: Dict[str, Dict[str, str]] = {}
    for path in sorted(glob.glob(os.path.join(paths.analysis, "*_stats.json"))):
        with open(path, "r", encoding="utf-8") as fh:
            prints = json.load(fh).get("_provenance", {}).get("source_fingerprints", {})
        for source, value in prints.items():
            seen.setdefault(source, {})[os.path.basename(path)] = value
    split = {s: v for s, v in seen.items() if len(set(v.values())) > 1}
    for source, by_file in sorted(split.items()):
        print(f"source {source!r} was read as different data by different "
              f"stats files: {sorted(set(by_file.values()))}", file=sys.stderr)

    if len(distinct) == 1 and distinct[0] == current and not split:
        print(f"all {len(found)} stats files were produced by the code on disk"
              + (f", over one version of each of {len(seen)} sources"
                 if seen else ""))
        return 0
    if split:
        print("re-run the whole suite: the stats files were computed over "
              "different versions of the data", file=sys.stderr)
        return 1
    print("stats files marked * were produced by other code; "
          "re-run the whole suite", file=sys.stderr)
    return 1


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description=(__doc__ or "").strip().splitlines()[0],
        epilog=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", default=None, metavar="DIR",
                    help="Build root holding the acquired sources "
                         "(default: $JRL_BUILD, else <repo>/../build).")
    ap.add_argument("--only", nargs="+", metavar="NAME", choices=ORDER,
                    help="Run only the named analyses, still in dependency "
                         "order. Leaves the build with mixed digests, so it "
                         "is for development and not for producing numbers.")
    ap.add_argument("--digest-check", action="store_true",
                    help="Do not run anything; report the code digest of "
                         "every stats file already in the build.")
    ap.add_argument("-v", "--verbose", action="store_true",
                    help="Pass --verbose to each analysis.")
    args = ap.parse_args(argv)

    paths = Paths(args.build)
    if args.digest_check:
        return report_digests(paths)

    names = [n for n in ORDER if n in set(args.only)] if args.only else list(ORDER)
    passthrough = (["--build", args.build] if args.build else []) + \
                  (["-v"] if args.verbose else [])

    failed: List[str] = []
    # one load of each dataset for the whole run (analysis.corpus.open_shared)
    from analysis import corpus as corpus_module
    corpus_module.open_shared(paths)
    try:
        failed = _run_all_stages(names, passthrough)
    finally:
        corpus_module.close_shared()
    return _finish(names, failed, args, paths)


def _run_all_stages(names: List[str], passthrough: List[str]) -> List[str]:
    failed: List[str] = []
    for position, name in enumerate(names, start=1):
        print(f"[{position}/{len(names)}] analysis.{name}")
        try:
            status = _run_one(name, passthrough)
        except SystemExit as exc:
            print(f"analysis.{name}: {exc}", file=sys.stderr)
            status = 1
        # A failure is reported and the run continues.  Several analyses set a
        # non-zero exit to mean "I found something you must look at" rather
        # than "I crashed" -- validate_parse does when a field is untraceable
        # -- and stopping the suite on the first of those would leave the build
        # with exactly the mixed digests this module exists to prevent.
        if status:
            failed.append(name)
            print(f"analysis.{name} exited {status}", file=sys.stderr)
    return failed


def _finish(names, failed, args, paths) -> int:
    print()
    if failed:
        print(f"{len(failed)} of {len(names)} analyses exited non-zero: "
              f"{', '.join(failed)}", file=sys.stderr)
    if args.only:
        print("ran a subset: the build now holds outputs from more than one "
              "run. Re-run the whole suite before quoting any number.",
              file=sys.stderr)
        return len(failed)
    return len(failed) + report_digests(paths)


if __name__ == "__main__":
    raise SystemExit(main())
