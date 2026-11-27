# -*- coding: utf-8 -*-
"""The figures the manuscript prints, each drawn from a stats file.

One module per figure, plus :mod:`figures.base` for what they share and
:mod:`figures.make_all` to draw the set.  See :mod:`figures.base` for the two
rules the package exists to enforce: a figure reads numbers rather than
recomputing them, and a figure is byte-identical across runs.
"""
