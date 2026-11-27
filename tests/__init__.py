# -*- coding: utf-8 -*-
"""The specification, written so that it runs.

Every module in :mod:`linkkit` that decides a published number carries, in its
docstring or in a comment beside the rule, a set of worked examples and a
record of the mistakes the rule has already made: the OCR metathesis "logor
Star Gradisak", the abbreviated "N.gradiska" that was being read as the camp,
the Italian "Da nije prezivio" that read as a survival, the "M. Santo" whose
given name was filed as "M.".  Those examples *are* the specification, and
until this package existed the only way to check a change against them was to
read the comment and try it in an interpreter.  ``campplace.py`` said so in as
many words: "There is no test file in this repository ... check any change
against them by hand."

So this suite is not a fresh set of invented cases.  With very few exceptions
every assertion below is a case some comment in the code already claims, and
the docstring of each test names the rule it is holding the code to.  Two
consequences follow, and both are the point:

* A test failing here means either the code has regressed or the comment is
  now a lie.  Both are worth stopping for; the second is the one that silently
  survives code review.
* A rule whose comment cannot be turned into an assertion is a rule that was
  not stated precisely enough, which is worth knowing before a reviewer asks.

**Nothing here touches a build.**  These tests import :mod:`linkkit` and
nothing else -- no scans, no downloads, no ``build/`` directory -- so they run
on a clean checkout in under a second, which is the only way a test suite ever
gets run.  The numbers in the paper are not re-derived here; they are checked
by ``python3 -m analysis.run_all --digest-check`` against the code that
produced them, which is a different guarantee and a stronger one.

**Nothing here is inside the code digest.**  ``analysis/runner.py`` hashes
``analysis``, ``linkkit``, ``sources`` and ``acquire/books.py``; this package
is not among them, so adding, changing or deleting a test cannot move a
published figure or invalidate a build.  That is deliberate: a test file must
never be able to change a result.

Run them with the standard library, so that no dependency stands between a
reader and the check::

    cd code
    python3 -m unittest discover -s tests -t . -v

They also run under ``pytest tests`` for anyone who prefers it, but pytest is
not required and is not in ``requirements.txt``.
"""
