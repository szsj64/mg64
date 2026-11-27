# -*- coding: utf-8 -*-
"""The stages that rebuild the znaci.org roster corpus.

Run them in order, each as a module::

    python3 -m acquire.znaci.download        # 1. fetch the scans, verify SHA-256

:mod:`acquire.znaci.rosters` is the registry those stages read: forty-six
published books, the URLs their scans are served under, and a pinned SHA-256,
byte count and page count for every one of the 123 files.  Read its docstring
before touching anything here -- in particular the part that explains why a
match to a brigade's own roll is not the same kind of evidence as a match to a
register of civilians killed outside combat, and why four holdings of the
independent extraction are deliberately absent.

This package deliberately mirrors :mod:`acquire.miletic` rather than sharing
code with it.  The two read the same library and the same file format, but
Miletić's edition is one work in three volumes with a single running document
series, and these are forty-six unrelated books whose only common property is
where they are hosted.  What they do share -- fetching with an archive
fallback, page-mapped text extraction, the table and name helpers -- lives in
:mod:`linkkit`, which is where a rule that has to be right about both belongs.
"""
