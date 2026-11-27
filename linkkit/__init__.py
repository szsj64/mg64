# -*- coding: utf-8 -*-
"""``linkkit`` -- shared machinery for linking historical person records.

The package is deliberately split between two concerns that earlier versions of
this code kept tangled together.

**Reading a source.**  Turning a scanned book or a set of web pages into person
records: retrieval with pinned checksums (:mod:`fetch`), text extraction
(:mod:`pdftext`), locating the documents inside a volume (:mod:`segment`,
:mod:`toc`), recovering the columns of a printed roster
(:mod:`tables`, :mod:`listparse`), and repairing the characteristic damage of
OCR on these particular scans (:mod:`ocr`, :mod:`scnorm`, :mod:`campplace`),
and putting a father's name printed in the genitive into the nominative
(:mod:`patronymic`).

**Linking records.**  Name folding (:mod:`namenorm`), string comparison
(:mod:`compare`), comparison keys (:mod:`keys`), the probabilistic model
(:mod:`fellegisunter`), and the matcher itself (:mod:`linkage`), all driven by
one settings object (:mod:`config`) and all written against one record shape
(:mod:`records`).

Nothing in the second group knows anything about the first, and nothing in
either knows which sources this study happens to use.  That knowledge lives in
``sources/``, one module per source, each of which does one thing: produce
canonical records.
"""

from .config import LinkConfig
from .linkage import Pair, LinkResult, link_records
from .records import make_record, full_name, birth_year_int, sort_records

__all__ = [
    "LinkConfig", "Pair", "LinkResult", "link_records",
    "make_record", "full_name", "birth_year_int", "sort_records",
]
