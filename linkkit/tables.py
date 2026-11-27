# -*- coding: utf-8 -*-
"""Parsing of the nominal lists (roster tables) inside the documents.

The lists in these three volumes are not one format but roughly five, and they
are printed with no ruling lines: the only thing holding a column together is
whitespace.  Rather than write a bespoke parser per list -- which does not
survive the next book -- this module builds a small, general pipeline:

  1. **Tokenize** each line into cells on runs of two or more spaces, keeping
     each cell's starting column.  ``pdftotext -layout`` makes this reliable.
  2. **Detect panels.**  Many pages print two independent numbered lists side
     by side; a row then contains two serial numbers.  Panels are split before
     anything else, otherwise every later step sees interleaved nonsense.
  3. **Cluster** cell start positions into columns.  Missing values are common
     (a blank occupation, an unknown age), so position, not cell index, is what
     identifies a column.
  4. **Type** each column, from its printed caption where the table prints one
     and otherwise by voting over its cells: year, age, registration number,
     work group, nationality, fate, place, occupation, name.  The column layout
     is thus *declared* by the table where the table declares it and
     *discovered* from the values where it does not.
  5. **Fill ditto marks** (\u201e \u00bb ,, -"-) downward within a column, which is what
     they mean in print.
  6. **Split the name cell** into surname / given / patronymic using the two
     conventions these lists use: "Surname Given, Patronymic" and
     "Surname Fathername Given" (and the "Surname I. Given" initial form).
  7. **Score** each row, so that a caller can drop or review low-confidence rows
     instead of silently trusting them.

Headings between rows (an ALL-CAPS locality, or a date line) are carried as
running context onto the rows that follow, which is how the source intends them.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from statistics import median
from typing import Dict, List, Optional, Sequence, Tuple

from . import campplace, ocr
from .schema import Person

try:
    from .scnorm import genitive_to_nominative
except Exception:                                        # pragma: no cover
    def genitive_to_nominative(x):
        return x

# The module's parts, split out of this file verbatim on 2026-09-29 (refactor
# phase 2) and re-exported here, so every existing import -- including the
# private names the tests reach for -- works as before.  A caller that
# *patches* a name must patch the part that defines it: see PARTS.
from linkkit.tables_cells import (  # noqa: F401  re-exported
    Cell,
    _AGE,
    _CAPTION_JOINERS,
    _CELL,
    _DATE,
    _FATE,
    _GROUP,
    _GROUP_CODE,
    _GROUP_PREFIX,
    _GROUP_TRIM,
    _GROUP_UNIT,
    _MONTH_YEAR,
    _NAMEISH,
    _NATION,
    _NOISE,
    _OCCUPATION_HINT,
    _PLACEISH,
    _PUNCT_ONLY,
    _REGNO,
    _ROMAN_STRICT,
    _SERIAL,
    _SERIAL_INLINE,
    _YEAR,
    cell_type,
    is_group_label,
    looks_like_occupation,
    looks_like_place,
    read_nationality,
    read_work_group,
    tokenize,
    tokenize_caption,
)
from linkkit.tables_layout import (  # noqa: F401  re-exported
    PANEL_MIN_ROWS,
    PANEL_MIN_ROWS_CONTINUED,
    _CATEGORY_TYPES,
    _DECLARED_SHAPES,
    _DECLARED_SHARE,
    _HAS_LETTERS,
    _MEANINGFUL,
    _MERGE_COST,
    _WORD_TYPES,
    _caption_stands,
    _cluster_positions,
    _name_panels,
    _running_index_score,
    _serial_value,
    apply_ditto_vocabulary,
    assign_columns,
    cluster_columns,
    column_of,
    detect_panels,
    ditto_vocabulary,
    serial_tail,
    type_columns,
)
from linkkit.tables_names import (  # noqa: F401  re-exported
    TITLE,
    _APPARATUS_CLOSE,
    _APPARATUS_OPEN,
    _DASH_TAIL,
    _INITIAL,
    _INITIAL_STOP,
    _NAME_TOKEN,
    _PAREN,
    _is_genitive,
    _prints_a_capital,
    _split_name,
    is_name_token,
    is_patronymic,
    opens_with_fathers_initial,
    printed_name_tokens,
    split_name,
    strip_apparatus,
)
from linkkit.tables_rows import (  # noqa: F401  re-exported
    CAMPS,
    DOCUMENT_TYPES,
    _CAPTION,
    _DATE_LINE,
    _HEADER_TYPES,
    _LOCALITY,
    _MEN_AND_CHILDREN,
    _WOMEN_ONLY,
    _caption_type,
    camp_from_title,
    camps_from_title,
    header_types,
    is_context_line,
    is_header_line,
    is_women_only_list,
    score_row,
    type_from_title,
)

from linkkit import tables_cells, tables_layout, tables_names, tables_rows  # noqa: E402

#: The modules this one is made of, lowest layer first.
PARTS = (tables_cells, tables_layout, tables_names, tables_rows,)
