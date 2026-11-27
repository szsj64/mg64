# -*- coding: utf-8 -*-
"""What several cross-checks read, built once per run."""

from __future__ import annotations

from export import pairbook

_ROWS: dict = {}


def principal_rows(paths, corpus):
    """``pairbook.build("jms__mg64")`` for this build and corpus, built once.

    A2 and A3 both need every published pair with its corroborating fields and
    its death-place relation, and building the pair book is most of their time.
    """
    key = (paths.root, id(corpus))
    if key not in _ROWS:
        _ROWS[key] = pairbook.build("jms__mg64", paths=paths, corpus=corpus)
    return _ROWS[key]
