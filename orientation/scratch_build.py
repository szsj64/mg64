# -*- coding: utf-8 -*-
"""Make the scratch build the reversed run writes into.

    python3 -m orientation.scratch_build ../build ../build_reversed

The reversed orientation must never be linked into the real build (see
:mod:`orientation.reversed_run`), so it runs against a second root whose
*inputs* are the real build's -- symlinked, never copied, so they cannot drift
-- and whose ``analysis/`` is its own.  This creates that root, or checks an
existing one: every input entry must be a symlink to the real build's, and
anything else there is refused rather than overwritten.  Idempotent; it never
deletes anything.

It exists so that ``pipeline.sh --all`` can run the orientation check from a
clean checkout, with no ``build_reversed/`` made by hand.
"""

from __future__ import annotations

import os
import sys

#: What the reversed run reads from the real build.  ``analysis`` is not here:
#: it is the one directory the scratch build owns.
INPUTS = ("crossref", "exports", "jms", "manifest.json", "mg64", "miletic",
          "pdf", "reports", "text", "toc", "znaci")


def ensure(published: str, scratch: str) -> list:
    """Create or check ``scratch``; return the problems found (empty = fine)."""
    published = os.path.abspath(published)
    scratch = os.path.abspath(scratch)
    if published == scratch:
        return ["the scratch build cannot be the published build"]
    os.makedirs(os.path.join(scratch, "analysis"), exist_ok=True)
    problems = []
    for name in INPUTS:
        source = os.path.join(published, name)
        link = os.path.join(scratch, name)
        if not os.path.lexists(source):
            continue                        # the real build does not have it
        if os.path.islink(link):
            if os.path.realpath(link) != os.path.realpath(source):
                problems.append(f"{link} points at {os.path.realpath(link)}, not {source}")
        elif os.path.lexists(link):
            problems.append(f"{link} exists and is not a symlink; refusing to touch it")
        else:
            os.symlink(source, link)
    return problems


def main(argv) -> int:
    if len(argv) != 2:
        raise SystemExit("usage: python3 -m orientation.scratch_build PUBLISHED SCRATCH")
    problems = ensure(*argv)
    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
