# -*- coding: utf-8 -*-
"""The Jasenovac victim list, as published by the Jasenovac Memorial Site.

What the source is
------------------
A per-person list of named victims of the Jasenovac sites, compiled by
the Memorial Site and republished, record by record, by the United States
Holocaust Memorial Museum.  Each record is a page with a fixed set of labeled
fields.  The USHMM presentation is used here because it is the most stable
public form of the list: it has a citable per-record URL, and it does not
change under the reader's feet between the day a result is computed and the day
it is read.  That URL is not printed on the page -- the page's own ``Link:``
field is empty -- but it is the address the page redirects to, and
:mod:`acquire.jms` joins it back on during extraction.  ``link`` may still be
empty in a build whose pages came from somewhere else, and the export layer
falls back on the list's search keys when it is.

Two of its properties are what make it worth linking at all.

**It records its own sources.**  The ``Source:`` field lists the compilations a
record was drawn from, in an abbreviated notation, and where those
compilations *disagree* the disagreement is written down rather than resolved:
record ``jms/000000`` carries ``SZSJ64*ĐEMAL,1917,UBIJEN;
BI.64*ĐEMAL,1917,UBIJEN=780; NH-BOŠ*1917=471; SUB-SA=1``, recording an
alternative given name, an alternative birth year and an alternative
fate, each attributed, and two compilations that contributed without
dissenting.  The list's own note explains the convention: "The
asterisk * indicates there are conflicting reports from different sources."
The same entry is the worked example in :data:`linkkit.keys._ALT_BOUNDARY` and
in ``tests/test_keys.py``; all three quote the record verbatim so that they
cannot drift apart from it or from each other.

This is unusual and valuable.  Most published victim lists present a single
adjudicated reading; this one preserves the conflict.  It is therefore already
a manual record-linkage artifact, with its disagreements intact and legible,
and the matcher can use those alternative readings as evidence -- see
``alt_text`` in :mod:`linkkit.records` and ``allow_alternative_*`` in
:class:`linkkit.config.LinkConfig`.

**Its name field is not split.**  ``name_and_surname`` is one string. Splitting
it positionally is wrong often enough -- multi-part surnames, multiple given
names -- that this loader does not try; it sets ``name_full`` and lets the
comparison work on what was printed.

**Its field labels do not mean what they say.**  This was established by
tabulating the distinct values of each field over the whole file, and it is the
single most consequential thing to know about this source:

===========================  =============================================
published label              what the column actually holds
===========================  =============================================
``Camp:``                    the place of death (``JASENOVAC``, ``STARA
                             GRADIŠKA``) -- 4 distinct values
``Death Place:``             the *circumstance* (``In camp (U LOGORU)``,
                             ``In the massacre during raids on villages
                             (U DIREKTNOM TERORU)``) -- 10 distinct values,
                             none of them a place name
``Cause of Death:``          the manner (``Killed (UBIJEN)``, ``Died
                             (UMRO)``, ``Missing (NESTAO)``)
``Killed:``                  the perpetrator -- a single value, ``By the
                             Ustasha (OD USTAŠA)``, on every record
===========================  =============================================

The loader therefore maps these to the canonical fields **by meaning, not by
label**: ``death_place`` comes from ``Camp:``, ``fate`` from ``Cause of
Death:``, ``circumstances`` from ``Death Place:``, and the perpetrator is kept
in ``extra`` because no canonical field corresponds to it.  Taking the labels
at face value puts a circumstance into the place-of-death field, which then
disagrees with every other source in the corpus about every person -- an
artifact, not a finding.

Caveats carried into the record
-------------------------------
Values in this list may carry a trailing asterisk marking a conflict, and the
date of birth may carry a bracketed normalized reading (``1913* [1913]``).  The
asterisk is *information*, not noise, so it is preserved in ``extra`` even
though it is stripped from the comparison fields; a record whose birth year is
starred is one the compilers already knew their sources disagreed about, and
:mod:`analysis.verifiability` counts those separately.
"""

from __future__ import annotations

import json
import re
from typing import Dict, List, Optional

from linkkit import records

SOURCE = "jms"

#: Field labels as they appear in the published records.
F_NAME = "name_and_surname"
F_FATHER = "Father Name:"
F_BIRTH_DATE = "Date of Birth:"
F_BIRTH_PLACE = "Place of Birth:"
F_DEATH_YEAR = "Year of Death:"
F_DEATH_PLACE = "Death Place:"
F_CAMP = "Camp:"
F_KILLED = "Killed:"
F_CAUSE = "Cause of Death:"
F_SEX = "Sex:"
F_NATIONALITY = "Nationality/Ethnicity:"
F_SOURCE = "Source:"
F_LINK = "Link:"
F_INSTITUTION = "Owning Institution:"
#: Where the record says the person was killed, when it says more than the
#: camp.  Populated on 6,365 records with the outlying Jasenovac
#: sites -- Mlaka, Jablanac, Donja Gradina, Dubičke Krečane -- which is
#: exactly the boundary :mod:`linkkit.campplace` has to draw, so it is carried
#: through rather than dropped.
F_EXECUTION_SITE = "Execution Site:"
#: A one-word per-record flag; in the published data it is always ``Child``.
F_NOTES = "Notes:"

#: Two labels that carry the same sentence on every record: a note about what
#: the asterisk means, and a paragraph about the camp.  They are declared so
#: that the schema above is the whole schema, and they are the only two fields
#: this loader drops, because a constant is not a property of a record.  Every
#: other published label is read into a canonical field or into ``extra``.
F_BOILERPLATE = ("Other Notes:", "Description:")

#: Every label the published records may carry, checked on load.  See
#: :func:`load`.
KNOWN_LABELS = (
    F_NAME, F_FATHER, F_BIRTH_DATE, F_BIRTH_PLACE, F_DEATH_YEAR, F_DEATH_PLACE,
    F_CAMP, F_KILLED, F_CAUSE, F_SEX, F_NATIONALITY, F_SOURCE, F_LINK,
    F_INSTITUTION, F_EXECUTION_SITE, F_NOTES,
) + F_BOILERPLATE

_YEAR = re.compile(r"\b(1[89]\d{2})\b")


def _strip_conflict_marks(value: str) -> str:
    """Remove the asterisk that flags an inter-source conflict.

    Only the marker is removed, and only for comparison.  Whether a field was
    starred is recorded separately, because it is one of the few pieces of
    machine-readable evidence in the whole corpus about which readings the
    compilers themselves regarded as contested.
    """
    return value.replace("*", "").strip()


def _birth_year(value: str) -> str:
    """The birth year from a date-of-birth field.

    The field ranges from a bare year to ``27.IX.1921.`` to ``1913* [1913]``.
    Rather than parse the shapes, the first plausible four-digit year is taken;
    anything else would be a date this loader had invented.
    """
    found = _YEAR.search(value)
    return found.group(1) if found else ""


def _split_birth_place(value: str) -> tuple:
    """``"SARAJEVO, SARAJEVO"`` -> settlement, wider unit."""
    parts = [p.strip() for p in _strip_conflict_marks(value).split(",")]
    settlement = parts[0] if parts else ""
    municipality = ", ".join(p for p in parts[1:] if p)
    return settlement, municipality


def _titlecase(value: str) -> str:
    """Fold the list's all-capitals presentation to normal case.

    The list prints names in capitals; the 1964 list prints them in mixed case.
    Comparison is case-insensitive so this changes no result, but every table
    and figure in the paper shows both sources side by side, and a column of
    shouting next to a column of ordinary type invites the reader to think the
    two are more different than they are.
    """
    return " ".join(w.capitalize() if w.isupper() else w for w in value.split())


def to_record(raw: Dict[str, str], index: int) -> Dict[str, object]:
    """Convert one published record into a canonical record."""
    name_raw = raw.get(F_NAME, "") or ""
    birth_place, birth_municipality = _split_birth_place(raw.get(F_BIRTH_PLACE, "") or "")
    birth_date = raw.get(F_BIRTH_DATE, "") or ""
    link = (raw.get(F_LINK, "") or "").strip()

    record_id = f"{SOURCE}/{index:06d}"

    return records.make_record(
        SOURCE, record_id,
        name_full=_titlecase(_strip_conflict_marks(name_raw)),
        father_name=_titlecase(_strip_conflict_marks(raw.get(F_FATHER, "") or "")),
        birth_year=_birth_year(birth_date),
        birth_place=_titlecase(birth_place),
        birth_municipality=_titlecase(birth_municipality),
        death_year=_birth_year(raw.get(F_DEATH_YEAR, "") or ""),
        # The three lines below follow the table in the module docstring, not
        # the published field labels: Camp: is the place, Cause of Death: is
        # the manner, Death Place: is the circumstance.
        death_place=_titlecase(_strip_conflict_marks(raw.get(F_CAMP, "") or "")),
        fate=_strip_conflict_marks(raw.get(F_CAUSE, "") or ""),
        circumstances=_strip_conflict_marks(raw.get(F_DEATH_PLACE, "") or ""),
        # "Male", "Female", and the list's contested form "M* [Male]" (47
        # records), which the exact lookup used to blank
        sex=_sex(raw.get(F_SEX, "") or ""),
        nationality=_strip_conflict_marks(raw.get(F_NATIONALITY, "") or ""),
        alt_text=raw.get(F_SOURCE, "") or "",
        link=link,
        extra={
            "camp": (raw.get(F_CAMP, "") or "").strip(),
            # Killed: names the perpetrator, and has no canonical field; it is
            # kept here so that nothing published is silently dropped.
            "perpetrator": (raw.get(F_KILLED, "") or "").strip(),
            "owning_institution": (raw.get(F_INSTITUTION, "") or "").strip(),
            # The locality among the Jasenovac sites, where the record names one.  Kept
            # exactly as published, asterisk and all, unlike the canonical
            # fields: on 3,829 records the whole value *is* the asterisk, the
            # compilers' way of saying the sources disagree about the site
            # without settling on one, and stripping the marker there would turn
            # a statement into a blank.  Not promoted to ``death_place`` either:
            # that column carries what the list states for every record, and
            # overwriting it for the sixth that also name a site would make one
            # column mean two things.
            "execution_site": (raw.get(F_EXECUTION_SITE, "") or "").strip(),
            "notes": (raw.get(F_NOTES, "") or "").strip(),
            # Which fields the compilers themselves flagged as contested.  The
            # vocabulary is the canonical fields, so that a count over it is a
            # count of contested fields the linkage actually reads; the
            # execution site's own marker is preserved in the value above.
            "conflict_marked": sorted(
                field for field, key in (
                    ("name", F_NAME), ("father_name", F_FATHER),
                    ("birth_year", F_BIRTH_DATE), ("birth_place", F_BIRTH_PLACE),
                    ("death_place", F_DEATH_PLACE), ("fate", F_KILLED),
                    ("cause", F_CAUSE), ("nationality", F_NATIONALITY),
                ) if "*" in (raw.get(key, "") or "")),
            "birth_date_raw": birth_date,
        },
    )


def load(path: str, limit: Optional[int] = None) -> List[Dict[str, object]]:
    """Read the published records from a JSON array and canonicalize them.

    The order of the input file is preserved in ``record_id``, so that a record
    can always be traced back to its line in the file that was downloaded, and
    so that two runs over the same file assign the same identifiers.

    A label in the file that this module does not know about stops the load.
    That is not defensive habit: ``Execution Site:`` and ``Notes:`` were in the
    published data from the beginning, name the outlying Jasenovac
    sites and mark a sixth of the records as children, and this loader read
    neither of them for a long time while a comment two screens up claimed that
    nothing published was silently dropped.  Nobody would have found that by
    reading the code, because there was nothing in the code to read.
    """
    with open(path, "r", encoding="utf8") as fh:
        raw = json.load(fh)
    if limit is not None:
        raw = raw[:limit]

    seen = {label for item in raw for label in item}
    unknown = sorted(label for label in seen - set(KNOWN_LABELS) if label)
    if unknown:
        raise ValueError(
            f"{path}: the published records carry {len(unknown)} label(s) this "
            f"loader does not know about: {', '.join(repr(u) for u in unknown)}. "
            "Read them into a canonical field or into 'extra', or add them to "
            "F_BOILERPLATE with a note saying why they carry nothing per record.")

    return [to_record(item, i) for i, item in enumerate(raw)]


def is_camp_record(rec: Dict[str, object], camp_substring: str) -> bool:
    """True when the record's camp field names the given camp.

    Used to split the list into its Jasenovac and Stara Gradiška parts, which
    the source distinguishes and which are counted separately throughout.
    """
    return camp_substring.lower() in str(rec.get("extra", {}).get("camp", "")).lower()


def _sex(value: str) -> str:
    """``M``/``F`` from the list's sex field, including its contested form."""
    v = _strip_conflict_marks(value).strip().lower()
    if "female" in v or v.startswith("f"):
        return "F"
    if "male" in v or v.startswith("m"):
        return "M"
    return ""
