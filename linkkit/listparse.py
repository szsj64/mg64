# -*- coding: utf-8 -*-
"""Turn one segmented document into canonical person records.

This is the driver that sequences the primitives in ``tables.py``:
identify the list region, split panels, discover the column layout, fill
dittos, split names, normalize grammatical case, and attach provenance.

It also decides *whether* a document is a nominal list at all.  The decision is
evidence-based rather than title-based: a document qualifies when a large
enough share of its lines are serial-numbered rows carrying a name-shaped cell.
The title is used only as a corroborating signal and as the source of the
expected count ("Spisak od 1189 logora\u0161a ..."), which is the single most
valuable validation target this edition offers -- the editor states how many
people each list contains, so a parser can be held to that number.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from . import declared_lists, fate, ocr, segment, tables
from .schema import Person, add_flag, is_usable

try:
    from .scnorm import genitive_to_nominative
except Exception:                                        # pragma: no cover
    def genitive_to_nominative(x):
        return x
from .scnorm import place_to_nominative

# The module's parts, split out of this file verbatim on 2026-09-29 (refactor
# phase 2) and re-exported here, so every existing import -- including the
# private names the tests reach for -- works as before.  A caller that
# *patches* a name must patch the part that defines it: see PARTS.
from linkkit.listparse_detect import (  # noqa: F401  re-exported
    LIST_TITLE,
    ListRegion,
    TITLE_COUNT,
    _BARE_YEAR,
    _DOCUMENT_WORDS,
    _FAMILIES_THEN_PEOPLE,
    _FATE_DATE,
    _FATE_NOTE,
    _FATE_WORD,
    _FOOTNOTE_MARK,
    _FOOTNOTE_MARKER,
    _GENITIVE_ORIGIN_FLAGS,
    _HEDGED,
    _INLINE_AGE,
    _INLINE_BORN,
    _INLINE_FATE,
    _INLINE_ORIGIN,
    _LINE_END_HYPHEN,
    _LOCATIVE_ENDING,
    _LOWER,
    _NOTE_DATE,
    _PROSE_BIRTH_PLACE,
    _PUBLISHED_IN,
    _SAME_AS_ABOVE,
    _SEX,
    _TRAILING_DATE,
    _UNDETERMINED_LOCATIVE,
    _as_count,
    _inline_born_year,
    _inline_origin,
    _is_source_footnote,
    _names_a_document,
    _row_serial,
    _sections_by_locality,
    _survivor_footnotes,
    expected_count,
    find_rows,
    looks_like_list,
    prose_birth_place,
    set_prose_birth_place,
)
from linkkit.listparse_parse import (  # noqa: F401  re-exported
    _MARK_MAY_MEAN_THE_SURNAME,
    _SURNAME_ENDING,
    _SURNAME_SUFFIX,
    _YEAR_IN,
    _birth_year,
    _build_person,
    _declared_order,
    _ending_marks_given_field,
    _fix_name_order,
    _is_field_label,
    _is_prose,
    _looks_like_name,
    _name_beside_the_mark,
    _page_of,
    _set_in_capitals,
    _stands_left_of_the_name,
    _to_typed,
    parse_document,
)

from linkkit import listparse_detect, listparse_parse  # noqa: E402

#: The modules this one is made of, lowest layer first.
PARTS = (listparse_detect, listparse_parse,)
