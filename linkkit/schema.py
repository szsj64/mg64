# -*- coding: utf-8 -*-
"""The canonical person record produced by the table parsers.

One flat record per printed line of a nominal list.  The schema is a superset
of what any single list carries -- these documents are heterogeneous, and a
field is simply left empty when the source does not state it.  Absence is
always recorded as ``None``/empty, never as a placeholder or an inferred value.

Three principles, because this feeds a record-linkage study and later a paper:

  * **Raw is kept.**  ``name_raw`` and ``row_raw`` preserve the OCR line exactly
    as extracted, so any parse can be re-checked against the source without
    going back to the PDF.
  * **Normalization is additive.**  Grammatical-case normalization writes to
    ``*_nom`` fields; the original never changes.
  * **Provenance travels with the record.**  Every record carries the volume,
    the document number, the printed page, the PDF page and the archival
    signature of the document it came from, so any single row in the released
    dataset can be cited.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict, fields as dc_fields
from typing import Optional


@dataclass
class Person:
    # ---- provenance ---------------------------------------------------
    # positional, never built from the printed serial: "knjiga1/main-188/L204.0"
    # is book / document / source line . panel
    record_id: str = ""
    book: str = ""                 # knjiga1 | knjiga2 | knjiga3
    volume: str = ""               # I | II | III
    document_key: str = ""         # main-048 | prilog-012
    document_number: Optional[int] = None
    document_series: str = ""
    document_title: str = ""
    printed_page: Optional[int] = None
    pdf_page: Optional[int] = None
    archival_signature: Optional[str] = None

    # ---- position in the printed list ---------------------------------
    serial: Optional[int] = None       # the number printed against the entry
    serial_raw: Optional[str] = None
    panel: int = 0                     # 0 unless the page prints two columns
    row_raw: str = ""                  # the source line, verbatim

    # ---- identity -----------------------------------------------------
    surname: Optional[str] = None
    given_name: Optional[str] = None
    father_name: Optional[str] = None          # patronymic as printed
    father_name_nom: Optional[str] = None      # de-inflected to nominative
    father_initial: Optional[str] = None       # "B." in "Abeles B. David"
    name_raw: Optional[str] = None
    sex: Optional[str] = None                  # only when the source states it

    # ---- vital / origin ------------------------------------------------
    birth_year: Optional[str] = None
    age: Optional[str] = None
    birth_place: Optional[str] = None
    birth_place_nom: Optional[str] = None
    origin_place: Optional[str] = None         # "odakle" / locality heading
    origin_place_nom: Optional[str] = None
    municipality: Optional[str] = None
    nationality: Optional[str] = None
    religion: Optional[str] = None
    occupation: Optional[str] = None

    # ---- camp ------------------------------------------------------------
    camp: Optional[str] = None                 # Jasenovac / Stara Gradi\u0161ka / ...
    # Every camp the document's title names, semicolon-separated.  Usually one,
    # and then it says the same thing as ``camp``; where the title names two it
    # is the only field that still does, because ``camp`` is left empty rather
    # than made to pick one.  See :data:`linkkit.tables.CAMPS`.
    camps_named: Optional[str] = None          # "Jasenovac; Stara Gradi\u0161ka"
    camp_reg_no: Optional[str] = None          # "643-V", "279-III"
    work_group: Optional[str] = None           # "IX", "IXa", "E", "U.B."
    fate: Optional[str] = None                 # "ubijen", "umro", "razmenjen"
    fate_date: Optional[str] = None
    entry_date: Optional[str] = None           # date the list groups the row under

    # ---- parsing metadata -----------------------------------------------
    list_context: Optional[str] = None         # locality/date heading in force
    profile: str = ""                          # which row grammar parsed it
    confidence: float = 0.0                    # 0..1, see tables.score_row
    flags: str = ""                            # comma-separated parse warnings

    def to_dict(self):
        return asdict(self)


FIELDS = [f.name for f in dc_fields(Person)]

# Fields carried into the linkage-ready export, in a stable order.
LINKAGE_FIELDS = [
    "record_id", "book", "volume", "document_key", "document_number",
    "printed_page", "pdf_page", "serial",
    "surname", "given_name", "father_name", "father_name_nom", "father_initial",
    "sex", "birth_year", "age", "birth_place", "birth_place_nom",
    "origin_place", "origin_place_nom", "municipality", "nationality",
    "religion", "occupation", "camp", "camps_named", "camp_reg_no", "work_group",
    "fate", "fate_date", "entry_date", "list_context",
    "archival_signature", "document_title", "profile", "confidence", "flags",
    "name_raw", "row_raw",
]


def add_flag(p: Person, flag: str):
    fl = [f for f in p.flags.split(",") if f]
    if flag not in fl:
        fl.append(flag)
    p.flags = ",".join(fl)


def is_usable(p: Person) -> bool:
    """A record is usable for linkage only if it names a person."""
    return bool((p.surname or "").strip()) and bool((p.given_name or "").strip())
