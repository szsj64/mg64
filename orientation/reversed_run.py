# -*- coding: utf-8 -*-
"""Run the study's own analyses with every cross-reference linkage reversed.

    python3 -m orientation.reversed_run link_all --build ../build_reversed -v
    python3 -m orientation.reversed_run run_all  --build ../build_reversed -v

The reversal is a named setting of the linkage run, not a
patch: this driver only sets ``JRL_ORIENTATION=reversed`` (see
:func:`analysis.link_all.orientation`) and runs the module asked for.  The
setting is recorded in every stats file the run writes, a later run refuses to
read the build in the other orientation, and ``link_all`` refuses to write a
reversed linkage into the real build -- ``analysis.pairs.available`` globs the
pairs directory, so a reversed pair file there would silently join the
published evidence.  Pass ``--build`` pointing at a scratch root whose input
directories are symlinks to the real ones and whose ``analysis/`` is its own.

The principal linkage ``jms__mg64`` is the same either way: the Jasenovac list
is already on its left.
"""

from __future__ import annotations

import os
import sys

from analysis import link_all, run_all

MODULES = {"link_all": link_all, "run_all": run_all}


def reverse() -> None:
    """Put the principal list on the left of every cross-reference linkage,
    for this process, until :func:`publish` is called."""
    os.environ["JRL_ORIENTATION"] = "reversed"


def publish() -> None:
    """Back to the published orientation."""
    os.environ["JRL_ORIENTATION"] = "published"


def main(argv):
    if not argv or argv[0] not in MODULES:
        raise SystemExit(f"usage: python3 -m orientation.reversed_run "
                         f"{{{'|'.join(MODULES)}}} [module arguments]")
    reverse()
    names = [link.name for link in link_all.linkages()]
    print("reversed orientation, %d linkages: %s" % (len(names), " ".join(names)),
          file=sys.stderr)
    return int(MODULES[argv[0]].main(argv[1:]) or 0)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
