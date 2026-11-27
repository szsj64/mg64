# -*- coding: utf-8 -*-
"""The 1964 Yugoslav census of war victims, as published by the Museum of Genocide Victims.

What the source is
------------------
In 1964 the Yugoslav federal authorities carried out a register of the victims
of the Second World War, canvassed locally, republic by republic.  It was not
published at the time, and the 1966 printing ran to only enough copies for the
highest state bodies.  What anyone can now read is the 2009 edition: the
typescript scanned, one volume per republic or province.  The Museum of
Genocide Victims in Belgrade serves it as a set of PDFs and this package works
from those files, but it is not the only place it is served -- the Statistical
Office of the Republic of Serbia publishes the same 2009 typesetting, and
publishes more of it.  Either would do; what neither offers, and what makes a
pipeline like this one necessary at all, is a searchable or machine-readable
form.  There is no public version of the register that is anything but scans.

The register is organized by *place of origin*, not by place of death, and it
records for each person a fate and a set of circumstances.  It therefore names
a very large number of people who died at the Jasenovac sites without being a camp
list, and it is the natural counterpart to a camp list compiled from the other
direction.

Why it is worth linking to a camp list
--------------------------------------
The two lists were made by different institutions, at different times, from
different informants, for different purposes, and neither was made from the
other.  Where they name the same person they constitute two independent
readings of that person's data, and the places where those readings differ are
observable.  Where only one of them names a person, that too is observable.
Neither observation says which list is right; the package is careful never to
claim otherwise.

Format notes
------------
Fifteen tab-separated columns per record, in the order given by
:data:`COLUMNS`.  ``9999`` is the filler for an unknown year and is scrubbed to
an empty value on load.  The last three columns record where in the PDFs the
row was read from -- file, page and which of the two columns on the page --
which is what makes any record in this study checkable against the published
page it came from.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence

from linkkit import records

SOURCE = "mg64"

#: The parsed columns, in file order.
COLUMNS = (
    "name", "surname", "father_name", "birth_year", "place", "municipality",
    "nationality", "death_year", "death_place", "fate", "circumstances",
    "id_number", "file", "page", "column",
)

#: The eight published components, with the record counts this package's own
#: parser produces.  They are listed here so that a run can assert it read the
#: whole register rather than silently working from a partial download.
COMPONENTS = (
    "Slo", "Hrv", "BiH", "Crg", "Mak", "Srb", "Kos", "Voj",
)

# There is exactly one camp/not-camp boundary in this package and it is
# :mod:`linkkit.campplace`.  This module deliberately defines none.
#
# It used to.  A ``CAMP_PLACE_FORMS`` tuple here, tested as a lower-cased
# substring, backed a ``names_a_camp_death`` predicate and a
# ``without_camp_deaths`` filter, and ``analysis.corpus.Corpus.mg64_non_camp``
# described the result as "the population the paper links against".  None of
# that was true: ``analysis.link_all`` links against ``Corpus.mg64()``, the
# whole register, and the pair-file header records 657,101 right-hand records
# to prove it.  Nothing called ``mg64_non_camp`` at all.
#
# The two boundaries had also come apart, which is the reason this note is
# longer than a deletion needs.  Over the 657,101 records they disagreed on
# 27,709.  The substring test folded "nepoznato" -- a source saying it does
# not know -- into "the Jasenovac sites", which is precisely what
# ``campplace.states_a_place`` exists to forbid; and matching "mlaka",
# "gradina" and "jablanac" as substrings swept in Suha Mlaka, Crna Mlaka,
# Gradina-Imotski, Podgradina near Livno and Jablanac near Sinj, the exact
# failure ``campplace`` matches whole folded strings to avoid.
#
# Deleted rather than repaired.  A second definition of the study's central
# boundary is a liability whatever it says, and this one was reachable only
# from a published statistic that was named after a population the study does
# not use.


def to_record(fields: Sequence[str], index: int) -> Dict[str, object]:
    """Convert one parsed row into a canonical record."""
    row = dict(zip(COLUMNS, fields))
    return records.make_record(
        SOURCE, f"{SOURCE}/{index:06d}",
        name=row.get("name", ""),
        surname=row.get("surname", ""),
        father_name=row.get("father_name", ""),
        birth_year=row.get("birth_year", ""),
        birth_place=row.get("place", ""),
        birth_municipality=row.get("municipality", ""),
        death_year=row.get("death_year", ""),
        death_place=row.get("death_place", ""),
        fate=row.get("fate", ""),
        circumstances=row.get("circumstances", ""),
        nationality=row.get("nationality", ""),
        extra={
            "id_number": row.get("id_number", ""),
            "file": row.get("file", ""),
            "page": row.get("page", ""),
            "column": row.get("column", ""),
        },
    )


def load(path: str, limit: Optional[int] = None,
         sort: bool = True) -> List[Dict[str, object]]:
    """Read the parsed register and canonicalize it.

    Sorting is on by default.  It costs a few seconds on six hundred thousand
    records and it buys reproducibility: where several register entries are
    equally good counterparts for one camp-list entry and the configuration
    keeps only the best, "the best" has to be resolved by *some* rule, and an
    arbitrary rule applied to a fixed order is reproducible while the same rule
    applied to file order is only reproducible until the file is regenerated.
    """
    out: List[Dict[str, object]] = []
    with open(path, "r", encoding="utf8") as fh:
        for index, line in enumerate(fh):
            fields = line.rstrip("\r\n").split("\t")
            if len(fields) != len(COLUMNS):
                raise ValueError(
                    f"{path}:{index + 1}: expected {len(COLUMNS)} tab-separated "
                    f"columns, found {len(fields)}")
            out.append(to_record(fields, index))
            if limit is not None and len(out) >= limit:
                break
    return records.sort_records(out) if sort else out


# A ``component_of`` helper used to sit here, returning the republic or
# province component a record was read from.  Nothing called it -- the
# component is already in ``extra['file']`` for anyone who wants it -- and this
# module's own note about not keeping a second unused definition of anything
# applies to it as much as to the thing it was written about.
