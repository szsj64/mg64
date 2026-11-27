# -*- coding: utf-8 -*-
"""Whether every parsed field is traceable to the text it was read from.

    python3 -m analysis.validate_parse -v

Every number in this package is computed from canonical records, and every
canonical record was made by a loader in :mod:`sources` out of something else --
a JSON array scraped from a museum's pages, a tab-separated export of an OCR'd
register, a CSV of roster rows, a spreadsheet of death certificates, the text of
a lexicon page.  A loader that put the wrong column into ``birth_place``, or
that quietly repaired a value, would produce a corpus that looks entirely
healthy and is wrong in a way no downstream check could see.

This module is the check that would see it.  For every record of every source it
recovers the verbatim text the record came from and asks, field by field,
whether the value the record states can be found in that text.  It repairs
nothing and it writes nothing but its own two output files.

Two levels, and the difference between them matters
---------------------------------------------------
**Canonicalization.**  Every source is checked against its delivery artifact --
the row, object or spreadsheet line that :mod:`sources` read.  This is a check
on the loaders in this repository: the field mapping, the year extraction, the
place splitting, the case folding.  It is a complete census, every record and
every populated field.

**The parse from page text.**  Three of the sources carry the printed line they
were read from (``extra.row_raw``, ``extra.name_raw``) and two carry the opening
text of the page entry itself (``extra.snippet``).  Where that text is present
the check reaches one level deeper, past the delivery artifact and back to what
was actually on the page.

The distinction is the honest limit of this report and it is stated in the
report as well as here.  For the five sources delivered as data, a clean result
means the loaders in this repository did not corrupt what they were given.  It
does **not** mean the OCR beneath was right.  Nothing in this package can
establish that from the inside; what can be done instead is to put a sample of
records back in front of the page images, which is
:mod:`analysis.spot_audit`, and to publish the parse's own confidence and
flags, which :mod:`analysis.dq_audit` does.

How "traceable" is decided
--------------------------
Under a deliberately conservative fold -- lower case and diacritics removed, and
nothing else.  The matcher's own normalization is *not* used here, on purpose:
:func:`linkkit.namenorm.prepare_name` treats Josip and Joseph as the same name,
which is right for linking two lists and wrong for asking whether a value was
actually printed.  An audit must not share the assumptions of the thing it
audits.

Two rates are reported for every cell rather than one:

``verbatim``
    the value appears in the source text exactly, after folding.  This is the
    rate that should be one hundred percent for a field the loader copies.

``traceable``
    every token of the value appears with at most its last three characters
    differing.  This is the rate to read for a field the parser de-inflected --
    the rosters print ``sin Marka`` and the record states ``Marko`` -- where a
    verbatim miss is expected and is not a defect.

Printing both is the point.  A single blended figure would hide which of the
two situations any given shortfall is.

Both are rates of precision, and the report says so.  The recall side -- what
the printed line held that never reached the record -- is measured separately
and only where the carried text is a single printed line: see the block above
:data:`LINE_TEXT`, which also says why the figure is an upper bound on what
the parse missed rather than an estimate of it.

Recall of whole records
-----------------------
Neither of those can say whether a printed *row* was missed altogether, and
nothing inside the parse can, because a row the segmenter never saw leaves no
trace in the parse's own output.  :func:`register_recall` asks the only witness
outside it: the ``Registar ličnih imena`` printed at the end of volume III,
which is the editor's hand-made index to all three books.  For every name it
indexes, was a record parsed out of the page it cites?  Its docstring sets out
why the answer is a pair of bounds rather than a number.

Cost
----
Loads all ten sources and re-reads every delivery artifact, plus the 23,737
entries of the Miletić name index.  A couple of minutes, most of it the 1964
register.
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from linkkit.namenorm import fold_diacritics, transliterate
from sources.miletic import INFERRED_FIELDS

from analysis import corpus as corpus_module
from analysis import runner

Record = Dict[str, object]

#: The canonical fields this audit checks, in the order the tables print them.
#: ``sex``, ``nationality``, ``circumstances`` and ``alt_text`` are omitted for
#: different reasons and all of them are recorded in :data:`CONSTRUCTED` or are
#: containers rather than statements; what is left is the set of fields that a
#: link is actually built out of, which is the set worth auditing.
FIELDS: Tuple[str, ...] = (
    "name_full", "name", "surname", "father_name",
    "birth_year", "birth_place", "birth_municipality",
    "death_year", "death_place", "fate",
)

#: Fields a loader *composes* rather than copies, with the reason.  A composed
#: value cannot appear verbatim in the source text and reporting it as
#: untraceable would be reporting a documented decision as a defect.  They are
#: excluded from the counts and the reasons are printed in the report, so that
#: the exclusions are visible rather than merely absent.
#:
#: Adding to this table hides a field from the audit.  Every entry therefore
#: names the line of :mod:`sources` that does the composing, and nothing goes in
#: here that a loader could have copied instead.
CONSTRUCTED: Dict[Tuple[str, str], str] = {
    ("auschwitz", "death_place"):
        "set to the constant 'Auschwitz': the certificate does not state a "
        "place, the register it belongs to is the place "
        "(sources.crossref.load_auschwitz)",
    ("miletic", "father_name"):
        "the nominative reconstructed from the printed oblique form, which is "
        "kept beside it as extra.father_name_printed (sources.miletic.to_record)",
}

#: How many untraceable values to keep per source and field, for the examples.
#: Five is enough to see what kind of thing is failing and few enough that the
#: report stays readable.
EXAMPLES_PER_CELL = 5

_TOKENS = re.compile(r"[\s\-,.()\[\]/;:'\"]+")


# ------------------------------------------------------------------ folding

#: Apostrophes, straight and typographic.  They are removed on both sides of
#: every comparison because they are typography rather than spelling: the
#: lexicons print ``Topol'čany`` and ``L'upča`` and the loaders do not keep the
#: mark, which is a presentational difference and not a value the source did
#: not state.  This is the only liberty the fold takes beyond case and
#: diacritics.
_APOSTROPHES = str.maketrans("", "", "'\u2019\u2018\u00b4`")


def fold(value: object) -> str:
    """Cyrillic transliterated, then lower case, diacritics and apostrophes
    removed.  Nothing else.

    See the module docstring: this audit must not fold two different names
    together the way the matcher does, or it would certify as traceable a value
    the source never printed.

    Transliteration is the one liberty taken, and it is a statement about
    alphabets and not about identity: ``Антонијевић`` and ``Antonijević`` are
    the same string written twice, and no two *different* names are brought
    together by mapping one script onto the other.  It is here because the
    znaci.org rosters print a Serbian entry in Cyrillic while the record states
    its birth place in the Latin the rest of the corpus uses, so without it the
    check would report a structural fact -- two alphabets -- as a parse failure
    on 39,546 records.

    It costs nothing on the sources audited before the rosters arrived.  That
    is measured, not assumed: every canonical value and every carried page text
    of the other nine sources was folded both ways and not one came out
    differently.  Three *Hrvatski biografski leksikon* entries do carry
    Cyrillic -- the hard and soft signs of medieval spellings such as
    ``Ioannъ`` -- and :func:`linkkit.namenorm.transliterate` leaves those alone
    for want of a Latin equivalent, so even they are unmoved.
    """
    return fold_diacritics(
        transliterate(str(value or ""))).lower().translate(_APOSTROPHES)


def tokens(value: str) -> List[str]:
    """The parts of a value that must each be found in the source text."""
    return [t for t in _TOKENS.split(value) if t]


def verbatim(value: str, folded_source: str) -> bool:
    """The whole value appears in the source text, after folding."""
    return fold(value).strip() in folded_source


def traceable(value: str, folded_source: str) -> bool:
    """Every token appears with at most its last three characters differing.

    The three-character allowance is for inflection, which is pervasive in
    these sources: a Croatian or Serbian roster prints the father's name in the
    genitive and the place of birth in the locative, and the parsers put the
    nominative into the record.  ``Marko`` against a printed ``Marka`` is a
    correct parse, not a missing value.

    Short tokens get no allowance -- the stem never falls below three
    characters -- because a two-character stem matches almost anything.

    The source text is also tried with its white space removed.  Typesetters of
    the period letter-spaced names for emphasis and the OCR preserves it, so a
    roster line reads ``2) NIKOLIC S T J E P A N , 24 god. star`` where the
    record correctly states ``STJEPAN``.  Closing up the source recovers
    exactly that case.  It cannot manufacture a match out of nothing -- the
    characters still have to be present, in order -- and without it the audit
    would report a large number of correct parses as failures.
    """
    closed_up = "".join(folded_source.split())
    for token in tokens(fold(value)):
        stem = token[:max(3, len(token) - 3)]
        if stem not in folded_source and stem not in closed_up:
            return False
    return True


# -------------------------------------------------- recovering the raw text
#
# Each reader returns ``record_id -> verbatim source text``.  The identifiers
# are rebuilt exactly as the loader in ``sources`` built them, which is what
# guarantees that a record is compared against its own row and not its
# neighbor's.  Where a loader sorts its output (mg64 does) the index in the
# identifier still refers to the file, because it is assigned before the sort.

def _join(values: Iterable[object]) -> str:
    """One row's cells as a single string of source text."""
    return " | ".join(str(v) for v in values if v not in (None, ""))


def _json_array_rows(path: str, source: str, width: int) -> Dict[str, str]:
    """A JSON array of objects, one per record, in record order.

    Used for jms, romano, cendo and pizzuti, all of which are delivered this
    way and all of whose loaders number their output by list position.
    """
    with open(path, "r", encoding="utf8") as fh:
        raw = json.load(fh)
    return {f"{source}/{i:0{width}d}": _join(row.values())
            for i, row in enumerate(raw)}


def _mg64_rows(path: str) -> Dict[str, str]:
    """The register's tab-separated export, one line per record."""
    out: Dict[str, str] = {}
    with open(path, "r", encoding="utf8") as fh:
        for index, line in enumerate(fh):
            out[f"mg64/{index:06d}"] = line.rstrip("\r\n").replace("\t", " | ")
    return out


def _miletic_rows(path: str) -> Dict[str, str]:
    """The roster export, a CSV carrying its own record identifiers."""
    out: Dict[str, str] = {}
    with open(path, "r", encoding="utf8", newline="") as fh:
        for row in csv.DictReader(fh):
            out[f"miletic/{row.get('record_id', '')}"] = _join(row.values())
    return out


def _auschwitz_rows(path: str) -> Dict[str, str]:
    """The death-certificate workbook, one row per registration.

    Enumerated exactly as :func:`sources.crossref.load_auschwitz` enumerates
    it, blank rows included in the count and skipped in the output, so that the
    identifiers line up.
    """
    import openpyxl
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    sheet = workbook.active
    rows = sheet.iter_rows(values_only=True)
    next(rows)  # header
    out: Dict[str, str] = {}
    for i, row in enumerate(rows):
        if row is None or not any(row):
            continue
        out[f"auschwitz/{i:05d}"] = _join(row)
    workbook.close()
    return out


def delivery_text(paths, source: str) -> Dict[str, str]:
    """``record_id -> the delivery row's text``, for one source.

    The two lexicons are absent from the mapping and that is not an omission:
    they are parsed from page text rather than loaded from a file, and the page
    text itself travels on the record, where :func:`page_text` picks it up.
    """
    if source == "jms":
        return _json_array_rows(paths.jms, "jms", 6)
    if source == "mg64":
        return _mg64_rows(paths.mg64)
    if source == "miletic":
        return _miletic_rows(paths.miletic)
    if source == "romano":
        return _json_array_rows(paths.romano, "romano", 5)
    if source == "cendo":
        return _json_array_rows(paths.cendo, "cendo", 5)
    if source == "pizzuti":
        return _json_array_rows(paths.pizzuti, "pizzuti", 5)
    if source == "auschwitz":
        return _auschwitz_rows(paths.auschwitz)
    return {}


#: Which sources carry the text of the printed page, where it lives on the
#: record, and which fields that text can be asked about.
#:
#: The scope is per source and it is narrow on purpose, because a check applied
#: to a field the carried text was never going to mention reports a shortfall
#: that means nothing.  The entries:
#:
#: ``miletic``
#:     ``row_raw`` is the whole roster line as the OCR read it, before the
#:     parser divided it into columns.  Two of its fields are nonetheless out
#:     of scope, because the roster line was never going to hold them: the
#:     camp, which becomes ``death_place``, is a property of the document the
#:     roster belongs to and is printed in its heading, and ``fate`` is often
#:     the same -- a deportation return states in its title what became of
#:     everyone on it.  Testing either against a single line would report a
#:     structural fact as a parse failure on every record.
#: ``romano``
#:     ``name_raw`` is the printed name from the register of the monograph,
#:     which in this source includes the patronymic.  The occupation, place and
#:     year are printed elsewhere in the entry and are not carried.
#: ``hbl``, ``zbl``
#:     ``snippet`` is the opening of the lexicon entry: the headword and the
#:     parenthesis that holds the dates and the places.  Everything the study
#:     takes from a lexicon comes out of that opening.
#: ``znaci``
#:     ``row_raw`` is the whole roster entry as the OCR read it, and unlike the
#:     Miletić line it is in scope for every field.  Nothing these books state
#:     about a person is carried in a heading instead of the entry: a unit roll
#:     prints the birth place, the fate and the date of death on the person's
#:     own line, and where it prints none the field is simply empty and the
#:     audit skips it.  The narrowing that ``miletic`` needs would here throw
#:     away the two fields the rosters are most worth checking on.
#:
#: CENDO is deliberately absent although it carries a ``name_raw``.  That value
#: is the ``Prezime i ime`` column of an online register -- another database
#: field, not the text of a page -- and presenting it here would claim a depth
#: of verification this study does not have for that source.
PAGE_TEXT: Dict[str, Tuple[str, Tuple[str, ...]]] = {
    "miletic": ("row_raw", tuple(f for f in FIELDS
                                 if f not in ("death_place", "fate"))),
    "romano": ("name_raw", ("name", "surname", "father_name")),
    "hbl": ("snippet", FIELDS),
    "zbl": ("snippet", FIELDS),
    "znaci": ("row_raw", FIELDS),
    # the five memorial books: the row as read; the birth place (taken from
    # the village heading) and the fate (taken from the list) are not in it
    **{book: ("row_raw", tuple(f for f in FIELDS if f not in ("birth_place", "fate")))
       for book in ("tulekovic", "lukic", "dizdarevic", "baic", "miljkovic")},
}

#: What the carried text is, in words, for the report.
PAGE_TEXT_DESCRIPTION: Dict[str, str] = {
    "miletic": ("the whole roster line as the OCR read it "
                "(camp and fate excluded: both belong to the document, "
                "not the line)"),
    "romano": "the printed name from the register (name fields only)",
    "hbl": "the opening of the lexicon entry",
    "zbl": "the opening of the lexicon entry",
    "znaci": "the whole roster entry as the OCR read it (every field in scope)",
    **{book: ("the list entry as read (birth place and fate excluded: the "
              "first is the village heading, the second the list)")
       for book in ("tulekovic", "lukic", "dizdarevic", "baic", "miljkovic")},
}


def page_text(rec: Record, source: str) -> Tuple[str, Tuple[str, ...]]:
    """``(printed text, the fields it can be asked about)`` for one record."""
    if source not in PAGE_TEXT:
        return "", ()
    field, scope = PAGE_TEXT[source]
    return str((rec.get("extra") or {}).get(field) or ""), scope


# ------------------------------------- the other direction: what was left
#
# Everything above measures precision: of the values the parser *took*, how
# many can be found in the text it took them from.  It is silent on the
# opposite question -- what the printed line held that never reached the
# record -- and the silence matters, because a parser that read one word of
# every line and read it correctly would score a hundred percent here.  A
# reader who is told that 95 percent of parsed values are traceable is
# entitled to ask ninety-five percent of what.
#
# This is that second question, asked the only way it can be asked without a
# hand transcription of the page to compare against.  The printed line is
# broken into words and each word is looked for among the values the record
# states; what is left over is what no part of the record accounts for.
#
# It is an upper bound on what the parse failed to read and it is emphatically
# not an estimate of it.  A roster line carries a great deal this study's
# schema has no column for and never wanted one for: ``god.`` after an age,
# ``iz`` before a place, the Roman numeral of a camp block, the participle
# that says what became of the person.  Every such word counts as uncovered.
# What makes the figure readable rather than merely alarming is the list of
# commonest leftover words printed beneath it: a reader can see for himself
# that most of the residue is furniture of that kind, and can also see the
# place names among it, which are not furniture and are a real shortfall.

#: Which sources this second measure is applied to, and the values each record
#: keeps -- beyond the audited canonical fields -- that were read from the
#: *same printed line*.  A word the line prints and one of these accounts for
#: was read after all; the study's schema simply has no column for it.
#: Separating that case from a word nothing at all accounts for is the whole
#: value of the measure, so the tuples are per source and explicit.
#:
#: Only per-line values belong here.  The Miletić record also carries its
#: document's title, its archival signature and its list context, and those
#: are deliberately absent: they are properties of the document, and letting
#: them account for a word of a line would credit the parser with reading
#: something it in fact took from the heading.  Romano's tuple is empty for
#: the same reason -- the entry does state an occupation and a place, but they
#: are printed after the name and the carried text is the name alone.
#:
#: The znaci.org rosters follow the Miletić pattern: the carried text is one
#: printed entry and the values listed are the ones read from that same entry.
#: ``rank`` and ``unit`` are on the line -- "borac I bat." -- and so are the
#: place names as the book spelled them, which is why the three ``_printed``
#: variants are named beside the canonical fields the audit already checks.
#: ``section`` is absent for the reason the Miletić document title is: it says
#: which of the book's lists the entry stood in, and it is printed once at the
#: head of that list rather than on anybody's line.
#:
#: The two lexicons are absent altogether, and that is a statement about their
#: text rather than about their parse.  What they carry is the whole
#: biographical article, several hundred words of running prose about a life,
#: of which a birth date, a death date and two places are all this study takes
#: and all it wants.  Coverage of such a text would measure the genre of the
#: source, not the quality of the reading, and printing it beside a roster
#: line's coverage would invite exactly the comparison it cannot bear.
LINE_TEXT: Dict[str, Tuple[str, ...]] = {
    "miletic": ("serial", "camp_reg_no", "occupation", "religion", "age",
                "entry_date", "fate_date", "father_name_printed"),
    "romano": (),
    "znaci": ("serial", "rank", "unit", "nickname", "father_initial",
              "birth_place_printed", "municipality_printed",
              "death_place_printed"),
}

#: A word of a printed line: letters or digits, at least two of them, taken
#: from the text after folding.  Single characters are not counted in either
#: the numerator or the denominator, because a lone character in this OCR is
#: as often a list bullet, a stray mark or the wreck of a letter-spaced name
#: as it is a patronymic initial, and there is no way to tell which from the
#: character itself.
_LINE_WORD = re.compile(r"[0-9a-z\u00c0-\u024f]{2,}")

#: How many of the commonest unaccounted words to keep, and how many of the
#: least covered lines.  Both are for reading, not for arithmetic.
UNCOVERED_WORDS_KEPT = 20
LEAST_COVERED_KEPT = 5

#: A line must print at least this many words before it can be held up as an
#: example of a poorly covered one.  A three-word line at two thirds coverage
#: is one leftover word and says nothing.
LEAST_COVERED_MIN_WORDS = 5


def line_words(printed: str) -> List[str]:
    """The words of a printed line, folded, in the order printed."""
    return _LINE_WORD.findall(fold(printed))


def accounted(word: str, stated: Sequence[str]) -> bool:
    """True when a word of the line appears in some value the record states.

    The three-character stem allowance of :func:`traceable`, for the same
    reason with the direction reversed: there the record's nominative was
    sought in a line printing an oblique case, here the line's oblique case is
    sought in a record holding the nominative.  The roster prints ``u
    Prhovu``; the record states ``Prhovo``.

    A number gets no allowance, because a number is not inflected and the
    allowance would let a record stating 1940 account for a line printing
    1942 -- which is not an accounted-for word but a misread one, and this
    measure exists to find exactly that.  It is worth eighteen words of the
    corpus, and is here for the principle rather than for the eighteen.
    """
    stem = word if word.isdigit() else word[:max(3, len(word) - 3)]
    return any(stem in value for value in stated)


def stated_values(rec: Record, source: str) -> Tuple[List[str], List[str]]:
    """``(the audited fields, those plus the other per-line values)``, folded.

    Both pools are returned because the difference between them is what the
    report separates: a word the first accounts for reached a field this study
    links on, a word only the second accounts for was read and kept but is not
    part of the canonical record.
    """
    audited = [fold(rec.get(f)) for f in FIELDS
               if str(rec.get(f) or "").strip()]
    extra = rec.get("extra") or {}
    kept = audited + [fold(extra.get(key)) for key in LINE_TEXT[source]
                      if str(extra.get(key) or "").strip()]
    return audited, kept


# ------------------------------------------------------------------ the audit

def audit_source(records: Sequence[Record], rows: Dict[str, str],
                 source: str) -> Dict[str, object]:
    """Both levels of check for one source, field by field."""
    per_field: Dict[str, Dict[str, object]] = {}
    for field in FIELDS:
        per_field[field] = {"populated": 0, "verbatim": 0, "traceable": 0,
                            "examples": [], "constructed": False,
                            "page_populated": 0, "page_traceable": 0,
                            "page_examples": [], "page_flagged": 0,
                            "page_repeats_line_above": 0}
    missing_row = 0
    without_page_text = 0
    # The counterfactual for the choice made just below: how many unexplained
    # values would stop being unexplained if a declaration on *any* field were
    # allowed to excuse the whole record.  Reporting it is the only way a
    # reader can see what the per-field rule costs, and the only way to show
    # that the stricter rule was not chosen because it happened to flatter the
    # numbers.  See the comment at ``declared_fields`` and the report section.
    unexplained_in_flagged_records = 0
    previous: Optional[Record] = None
    # The second measure, for the sources whose carried text is one printed
    # line: what the line held that the record does not account for.  See the
    # block above :data:`LINE_TEXT` for why it is an upper bound and not an
    # estimate.  The two running tallies are kept beside the totals rather
    # than derived afterward because the line text is not retained.
    coverage: Dict[str, object] = {
        "lines": 0, "words": 0, "in_audited_field": 0, "in_some_value": 0}
    uncovered: Counter = Counter()
    least_covered: List[Tuple[float, str, str]] = []

    for rec in records:
        record_id = str(rec["record_id"])
        row = rows.get(record_id)
        if rows and row is None:
            # An identifier the delivery file does not account for.  Counted
            # and reported rather than skipped silently: it would mean the
            # loader and this module disagree about how records are numbered,
            # which is exactly the sort of thing an audit exists to notice.
            missing_row += 1
            previous = rec
            continue
        folded_row = fold(row) if row is not None else None
        printed, page_scope = page_text(rec, source)
        folded_page = fold(printed) if printed else None
        if source in PAGE_TEXT and folded_page is None:
            without_page_text += 1
        if source in LINE_TEXT and printed:
            _cover_line(rec, source, printed, record_id, coverage,
                        uncovered, least_covered)
        # Which of this record's fields the parser itself said it had inferred
        # rather than read.  A value the parser announced it reconstructed is
        # expected not to appear on the page; counting it as a page-check
        # failure would be counting a declared limitation twice.  The set is
        # per field and not per record: a flag says which field was
        # reconstructed, and forgiving the other fields of the same record on
        # the strength of it would let the audit excuse itself.
        declared_fields = set()
        for flag in (rec.get("extra") or {}).get("flags", ()) or ():
            declared_fields.update(INFERRED_FIELDS.get(flag, ()))

        record_unexplained = 0
        for field in FIELDS:
            value = str(rec.get(field) or "").strip()
            if not value:
                continue
            cell = per_field[field]
            if (source, field) in CONSTRUCTED:
                cell["constructed"] = True
                continue
            if folded_row is not None:
                cell["populated"] += 1
                is_verbatim = verbatim(value, folded_row)
                is_traceable = is_verbatim or traceable(value, folded_row)
                cell["verbatim"] += is_verbatim
                cell["traceable"] += is_traceable
                if not is_traceable and len(cell["examples"]) < EXAMPLES_PER_CELL:
                    cell["examples"].append(f"{record_id}  {value!r}")
            if folded_page is not None and field in page_scope:
                cell["page_populated"] += 1
                found = verbatim(value, folded_page) or traceable(value, folded_page)
                cell["page_traceable"] += found
                if not found:
                    declared = field in declared_fields
                    cell["page_flagged"] += declared
                    if declared:
                        pass
                    elif _repeats_line_above(rec, previous, field, value):
                        cell["page_repeats_line_above"] += 1
                    else:
                        record_unexplained += 1
                        if len(cell["page_examples"]) < EXAMPLES_PER_CELL:
                            cell["page_examples"].append(
                                f"{record_id}  states {value!r}  "
                                f"/  page: {printed!r}")
        # A record that declared *something* inferred, and that also has values
        # this audit could not find on any other field.  Under a per-record
        # rule those values would be forgiven; under the per-field rule used
        # here they are not, and they are the whole difference between the two.
        if declared_fields:
            unexplained_in_flagged_records += record_unexplained
        previous = rec

    # Both lists are cut to a fixed length and sorted on the value first and
    # the key second, so that the file this writes is a function of the corpus
    # alone and two runs of the same code produce the same bytes.
    coverage["uncovered_words"] = [
        [word, count] for word, count in
        sorted(uncovered.items(), key=lambda kv: (-kv[1], kv[0]))
        [:UNCOVERED_WORDS_KEPT]]
    least_covered.sort(key=lambda item: (item[0], item[1]))
    coverage["least_covered"] = [
        {"record_id": rid, "share": round(share, 4), "line": line}
        for share, rid, line in least_covered[:LEAST_COVERED_KEPT]]

    return {"fields": per_field,
            "records": len(records),
            "records_with_no_delivery_row": missing_row,
            "records_with_no_page_text": without_page_text,
            "unexplained_in_flagged_records": unexplained_in_flagged_records,
            "coverage": coverage if source in LINE_TEXT else None,
            "delivery_rows": len(rows)}


def _cover_line(rec: Record, source: str, printed: str, record_id: str,
                coverage: Dict[str, object], uncovered: Counter,
                least_covered: List[Tuple[float, str, str]]) -> None:
    """Account for one printed line's words, word by word.

    Kept out of :func:`audit_source` because it is a different measure asking
    a different question, and interleaving the two made both hard to read.
    """
    words = line_words(printed)
    if not words:
        return
    audited, kept = stated_values(rec, source)
    coverage["lines"] += 1
    coverage["words"] += len(words)
    coverage["in_audited_field"] += sum(1 for w in words
                                        if accounted(w, audited))
    found = 0
    for word in words:
        if accounted(word, kept):
            found += 1
        else:
            uncovered[word] += 1
    coverage["in_some_value"] += found
    if len(words) >= LEAST_COVERED_MIN_WORDS:
        least_covered.append((found / len(words), record_id, printed))


def _repeats_line_above(rec: Record, previous: Optional[Record],
                        field: str, value: str) -> bool:
    """True when a value absent from its own line is the line above's value.

    This is the signature of a ditto mark, and it is worth separating from the
    genuinely unaccountable because the two mean opposite things.  A roster
    that lists eight people from one village prints the village once and then
    prints ``»`` seven times; the parser carries the village down the column,
    which is the correct reading of the page and is what a historian reading
    the page would do.  The value is nevertheless not on its own line, so the
    page check cannot find it, and counting it as a parse failure would report
    a correct reading as an error.

    It is not simply forgiven, because the Miletić parser flags an inherited
    *surname* and does not flag an inherited *birth place*, and that asymmetry
    is a real if small gap in what the parse declares about itself.  Counting
    these separately says exactly that: the audit can account for them, the
    parse did not announce them.

    Both records must belong to one named document, so that the last line of
    one roster cannot explain the first line of the next.  A source that does
    not identify its documents is therefore never eligible, and that is the
    intended behavior rather than a limitation to be worked around: without a
    document boundary there is no evidence that two adjacent records were ever
    adjacent lines, and the rule would then explain away coincidences.  It
    nearly did.  ``romano/02636`` states 'Hajim' where the page prints 'Levi I.
    Haiim', which is an orthographic reading and not a ditto at all, and it was
    absorbed only because the record before it happened to state the same given
    name.
    """
    if previous is None:
        return False
    this_doc = (rec.get("extra") or {}).get("document_key")
    that_doc = (previous.get("extra") or {}).get("document_key")
    if not this_doc or this_doc != that_doc:
        return False
    return str(previous.get(field) or "").strip() == value


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = runner.parser(__doc__).parse_args(argv)
    run = runner.Run("validate_parse", args)

    rows: Dict[str, Dict[str, object]] = {}
    for source in corpus_module.ALL_SOURCES:
        run.log(f"validate_parse: {source}")
        records = run.corpus.get(source)
        rows[source] = audit_source(records, delivery_text(run.paths, source),
                                    source)

    run.stats["sources"] = rows
    # The audit as one figure.  Without this the whole-corpus statement -- so
    # many million values checked, so many found -- can only be had by adding
    # the per-source rows up by hand, and a number arrived at that way is not a
    # number the code produced.
    run.stats["overall"] = {
        key: sum(_totals(rows, source, key)
                 for source in corpus_module.ALL_SOURCES)
        for key in ("populated", "verbatim", "traceable")
    }
    run.stats["constructed_fields"] = {
        f"{source}.{field}": reason
        for (source, field), reason in sorted(CONSTRUCTED.items())
    }
    run.stats["camps_not_settled"] = camps_not_settled(run.corpus.get("miletic"))
    # The register is produced by the same pipeline stage as the roster corpus,
    # so requiring it cannot fail for anyone who has the corpus at all.
    run.paths.require(["miletic_register"])
    run.stats["register_recall"] = register_recall(
        run.corpus.get("miletic"), run.paths.miletic_register)

    # A record whose identifier the delivery file cannot account for means this
    # module and the loader disagree about record numbering, and every figure
    # below it would then be computed against the wrong rows.  That is a
    # condition the caller must know about, so it sets the exit code.
    orphans = sum(int(r["records_with_no_delivery_row"]) for r in rows.values())
    if orphans:
        run.failed = True

    _write_report(run, rows, orphans)
    return run.write()


def camps_not_settled(records) -> Dict[str, object]:
    """How much of the roster has an empty ``death_place`` on purpose.

    ``death_place`` is held out of the audit above because it is a property of
    the document, not of the line.  The other half of that treatment is that
    where a document's heading names *more than one* camp the field is left
    empty and every name is kept in ``extra.camps_named`` instead: the parser
    will not pick one of them on the strength of which pattern its table lists
    first.  See :data:`linkkit.tables.CAMPS`.

    The size of that withholding is quoted in the paper, so it is counted here
    rather than measured by hand off the export.  Documents are counted by
    ``(volume, document_key)`` because the keys restart in each volume.
    """
    docs, records_by_count = {}, Counter()
    for rec in records:
        extra = rec.get("extra") or {}
        named = [n for n in str(extra.get("camps_named") or "").split(";")
                 if n.strip()]
        if len(named) < 2:
            continue
        docs[(extra.get("volume"), extra.get("document_key"))] = len(named)
        records_by_count[len(named)] += 1
    return {
        "documents": len(docs),
        "records": sum(records_by_count.values()),
        # Split out because the prose says "two camps" and one document says
        # three; a reader who finds 27 where the sentence led them to expect 26
        # should be able to see where the odd one went.
        "documents_by_camps_named": {str(n): sum(1 for v in docs.values()
                                                 if v == n)
                                     for n in sorted(set(docs.values()))},
        "records_by_camps_named": {str(n): records_by_count[n]
                                   for n in sorted(records_by_count)},
    }


# --------------------------------------------- recall, against the editor's
#                                                own index of the same books

#: Parenthetical matter in an index entry -- "Abeles Isak (Jakova)" -- which
#: qualifies the name rather than being part of it.  Removed on both sides.
_PARENTHETICAL = re.compile(r"\(.*?\)")

_WHITESPACE = re.compile(r"\s+")

#: Everything that is not a letter or a digit, after folding.  The two sides of
#: this comparison are two OCR readings of the same typesetting, so hyphens,
#: stops and stray marks are noise on both.
_NOT_ALNUM = re.compile(r"[^A-Z0-9]")


def _fold_upper(value: object) -> str:
    return _NOT_ALNUM.sub(
        "", fold_diacritics(_PARENTHETICAL.sub(" ", str(value or ""))).upper())


def name_key(surname: object, given_name: object) -> Tuple[str, str]:
    """Surname and *first* given name, folded, for the recall comparison only.

    This is a coarser fold than :func:`fold` and it is used for a different
    purpose.  :func:`fold` guards a precision claim, so it must not bring two
    spellings together; this one asks whether the index entry and the roster
    line are the same person, and the two texts are independent OCR readings of
    the same page, so it has to survive their disagreements.  It is never used
    to certify a value as traceable.

    Only the first given name is kept.  The register prints the fuller form --
    "Kohen Nisim Avrama" is indexed and the roster line may give "Nisim"
    alone, or the reverse -- and requiring both would report the edition's own
    house style as a lost row.

    The register also abbreviates a *leading* patronymic and closes it with a
    stop: "J. David", "Ar. Nisim", "Sad. Moric".  Those tokens are dropped, so
    that "J. David" and a roster's "David" are the same key.  Recognizing this
    moved the measured recall by nearly a point on its own, which is a fair
    measure of how much of a shortfall can be an artifact of the comparison
    rather than of the parse.  The fallback keeps an entry that is nothing but
    an abbreviation from collapsing to an empty given name.
    """
    given = fold_diacritics(_PARENTHETICAL.sub(" ", str(given_name or ""))).upper()
    parts = [t for t in _WHITESPACE.split(given.strip()) if t]
    kept = [t for t in parts if not t.endswith(".")] or parts
    return _fold_upper(surname), _fold_upper(kept[0]) if kept else ""


def register_recall(records: Sequence[Record],
                    register_csv: str) -> Dict[str, object]:
    """How many of the names the edition indexes did the parse recover?

    Everything else in this module is a precision check: it takes a value the
    parse states and asks whether the page really says it.  The opposite
    question -- what the page says that never reached a record -- has until now
    been answerable only by comparing a roster's printed title against the rows
    beneath it, which works for the 43 documents that state a count and not for
    the rest.

    Volume III closes with a ``Registar ličnih imena`` covering all three
    volumes, and that index is a second, independent reading of the same books:
    the editor went through the pages and wrote down who was on them.  Nothing
    in this repository was used to make it.  Asking, for each of its entries,
    whether a record was parsed out of the page it cites is therefore a direct
    measurement of parse recall, over the whole corpus rather than over the
    subset of documents that happen to count themselves.

    What the figure is, and what it is not
    --------------------------------------
    The index is *also* an OCR reading, recovered by
    :mod:`acquire.miletic.register` from a dense three-column layout.  A name
    it cites that the parse did not produce is therefore evidence of a defect
    on one side or the other, and this function cannot say which.  Some of the
    misses are plainly the register's: it prints "Antić Mi j o" for a
    letter-spaced original.  Some are plainly the roster parse's.  Rather than
    average them away, the outcomes are reported in layers:

    ``on_the_cited_page``
        A record with that name was parsed out of exactly the page the index
        sends the reader to.  This is the only unambiguous success.
    ``elsewhere_in_the_document``
        Found, but on another page of the same document.  The index cites the
        page on which the name is printed and long rosters run over several, so
        a one-page disagreement is usually the page break rather than a defect.
        Counted as recovered: the record exists and its provenance is right to
        the document.
    ``elsewhere_in_the_volume``
        Found in the volume but not in the document the citation points into.
        *Not* counted as recovered -- over a corpus this size a common name
        will occur again somewhere, and treating a coincidence as a recovery
        would inflate the very number this function exists to establish
        honestly.
    ``surname_on_the_page_only``
        The surname was parsed from the cited page and the given name does not
        agree.  This is the layer that holds the two readings' spelling
        disagreements, and it is also where a genuinely lost row of an already
        recovered family would land.  It is excluded from the lower bound and
        included in the upper one, because it is exactly the quantity that
        cannot be resolved without the page images.
    ``not_found``
        Neither name nor surname on the cited page.

    Two rates are therefore returned and the paper should quote both.

    Scope
    -----
    An entry counts only where at least one of the printed pages it cites, in
    its own volume, holds at least one parsed record.  The index covers the
    whole of all three books, most of which is the editor's running prose and
    the documents themselves, and asking for recall of a name printed in a
    paragraph would be asking the roster parser for something it never claimed.
    The out-of-scope count is returned rather than dropped, because it is large
    and a reader should be able to see that it was set aside deliberately.
    """
    on_page: Dict[Tuple[str, str], set] = {}
    surnames_on_page: Dict[Tuple[str, str], set] = {}
    page_documents: Dict[Tuple[str, str], set] = {}
    in_document: Dict[Tuple[str, str], set] = {}
    in_volume: Dict[str, set] = {}

    for rec in records:
        extra = rec.get("extra") or {}
        volume = str(extra.get("volume") or "")
        document = str(extra.get("document_key") or "")
        page = str(extra.get("printed_page") or "").strip()
        key = name_key(rec.get("surname"), rec.get("name"))
        if not key[0] or not page:
            continue
        on_page.setdefault((volume, page), set()).add(key)
        surnames_on_page.setdefault((volume, page), set()).add(key[0])
        page_documents.setdefault((volume, page), set()).add(document)
        in_document.setdefault((volume, document), set()).add(key)
        in_volume.setdefault(volume, set()).add(key)

    counts: Counter = Counter()
    with open(register_csv, encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            volume = row["volume"]
            cited = [(volume, p) for p in row["printed_pages"].split()
                     if (volume, p) in on_page]
            if not cited:
                counts["out_of_scope"] += 1
                continue
            key = name_key(row["surname"], row["given_name"])
            if any(key in on_page[c] for c in cited):
                counts["on_the_cited_page"] += 1
            elif any(key in in_document.get((volume, d), ())
                     for c in cited for d in page_documents[c]):
                counts["elsewhere_in_the_document"] += 1
            elif key in in_volume.get(volume, ()):
                counts["elsewhere_in_the_volume"] += 1
            elif any(key[0] in surnames_on_page[c] for c in cited):
                counts["surname_on_the_page_only"] += 1
            else:
                counts["not_found"] += 1

    layers = ("on_the_cited_page", "elsewhere_in_the_document",
              "elsewhere_in_the_volume", "surname_on_the_page_only",
              "not_found")
    in_scope = sum(counts[layer] for layer in layers)
    recovered = counts["on_the_cited_page"] + counts["elsewhere_in_the_document"]
    upper = recovered + counts["surname_on_the_page_only"]
    return {
        "entries": in_scope + counts["out_of_scope"],
        "out_of_scope": counts["out_of_scope"],
        "in_scope": in_scope,
        "layers": {layer: counts[layer] for layer in layers},
        "recovered": recovered,
        "recall_pct": _pct(recovered, in_scope),
        # The surname layer added in.  Quoting the pair rather than a single
        # number is the honest form: the truth is somewhere between them and
        # nothing short of the page images will say where.
        "recovered_upper": upper,
        "recall_upper_pct": _pct(upper, in_scope),
    }


def _pct(part: int, whole: int) -> float:
    return round(100.0 * part / whole, 2) if whole else 0.0


def _totals(rows, source: str, key: str) -> int:
    return sum(int(rows[source]["fields"][f][key]) for f in FIELDS)


def _write_report(run, rows, orphans: int):
    """The human-readable half.  Kept apart so ``main`` stays readable."""
    report = run.report

    report.paragraph(
        "Every record in this study was made by a loader out of something "
        "else. This report takes each one back to the text it was made from "
        "and asks, field by field, whether the value it states is actually "
        "there. Nothing is repaired and nothing is dropped; the only outputs "
        "are this file and its JSON counterpart.")

    report.heading("what this can and cannot establish")
    report.paragraph(
        "Two different checks are reported below and they reach different "
        "depths. The first compares every record against its delivery "
        "artifact -- the JSON object, the tab-separated line, the CSV row, "
        "the spreadsheet row that the loader read. A clean result there means "
        "the loaders in this repository did not corrupt what they were given: "
        "no column was mapped to the wrong field, no value was silently "
        "altered. It does not mean the text they were given was right.")
    report.paragraph(
        "The second check reaches past the delivery artifact to the printed "
        "text, and only five of the ten sources carry enough of that text "
        "for it to be possible. Where it is possible it is the check that "
        "matters, because it is the only one in this package that compares a "
        "parsed value against a page rather than against another table. Where "
        "it is not possible, what stands in its place is the sample put back "
        "in front of the page images by the spot audit, and the confidence "
        "and flags the parse publishes about itself. The distinction is set "
        "out in full in the section that reports it.")
    report.paragraph(
        "The comparison is made under a deliberately conservative fold: lower "
        "case and diacritics removed, and nothing else. The name "
        "normalization the matcher uses is not applied here. It treats Josip "
        "and Joseph as one name, which is the right thing to do when linking "
        "two lists and the wrong thing to do when asking whether a value was "
        "printed. An audit should not share the assumptions of what it "
        "audits.")

    report.heading("canonicalization: every record against its delivery row")
    report.paragraph(
        "'Verbatim' is the share of populated values found in the row exactly. "
        "'Traceable' additionally accepts a value whose every token appears "
        "with at most its last three characters differing, which is what a "
        "de-inflected reading looks like: the roster prints the father's name "
        "in the genitive and the record states the nominative. Read verbatim "
        "for the fields a loader copies and traceable for the fields a parser "
        "transformed.")
    report.blank()
    report.table(
        ["source", "records", "values checked", "verbatim", "%",
         "traceable", "%"],
        [[source, rows[source]["records"],
          _totals(rows, source, "populated"),
          _totals(rows, source, "verbatim"),
          runner.pct(_totals(rows, source, "verbatim"),
                     _totals(rows, source, "populated"), 2),
          _totals(rows, source, "traceable"),
          runner.pct(_totals(rows, source, "traceable"),
                     _totals(rows, source, "populated"), 2)]
         for source in corpus_module.ALL_SOURCES]
        # The corpus as one line, so that the whole-audit figure is printed
        # rather than left for a reader to add up.  ``records`` is summed too;
        # it is the number of records the audit walked, not a count of people,
        # since one person may hold a record in several sources.
        + [["all ten",
            sum(int(rows[s]["records"]) for s in corpus_module.ALL_SOURCES),
            run.stats["overall"]["populated"],
            run.stats["overall"]["verbatim"],
            runner.pct(run.stats["overall"]["verbatim"],
                       run.stats["overall"]["populated"], 2),
            run.stats["overall"]["traceable"],
            runner.pct(run.stats["overall"]["traceable"],
                       run.stats["overall"]["populated"], 2)]])

    report.blank()
    report.line("the same, by field, over every source together:")
    report.blank()
    field_rows = []
    for field in FIELDS:
        populated = sum(int(rows[s]["fields"][field]["populated"])
                        for s in corpus_module.ALL_SOURCES)
        exact = sum(int(rows[s]["fields"][field]["verbatim"])
                    for s in corpus_module.ALL_SOURCES)
        found = sum(int(rows[s]["fields"][field]["traceable"])
                    for s in corpus_module.ALL_SOURCES)
        field_rows.append([field, populated, exact, runner.pct(exact, populated, 2),
                           found, runner.pct(found, populated, 2)])
    report.table(["field", "values checked", "verbatim", "%", "traceable", "%"],
                 field_rows)

    # The cells that did not come out clean, worst first.  A reader should not
    # have to scan a ten-by-ten grid to find them.
    shortfalls = []
    for source in corpus_module.ALL_SOURCES:
        for field in FIELDS:
            cell = rows[source]["fields"][field]
            populated = int(cell["populated"])
            missed = populated - int(cell["traceable"])
            if missed:
                shortfalls.append(
                    [source, field, populated, missed,
                     runner.pct(missed, populated, 2)])
    shortfalls.sort(key=lambda r: (-(r[4] or 0.0), r[0], r[1]))

    report.heading("where a value could not be found in its own row")
    if not shortfalls:
        report.paragraph(
            "Nowhere. Every populated value of every audited field, in all "
            "ten sources, is traceable to the delivery row the record was "
            "built from.")
    else:
        report.paragraph(
            "Each row is one source and one field. These are the places where "
            "the loader states something the delivery artifact does not "
            "obviously contain. Some will be transformations this report's "
            "three-character allowance is too strict for; any that are not "
            "are loader defects, and the examples underneath are there so "
            "that the difference can be settled by looking.")
        report.blank()
        report.table(["source", "field", "values checked", "not found", "%"],
                     shortfalls)
        for source, field, _pop, _missed, _share in shortfalls:
            examples = rows[source]["fields"][field]["examples"]
            if not examples:
                continue
            report.blank()
            report.line(f"{source}.{field} -- at most "
                        f"{EXAMPLES_PER_CELL} examples:")
            for example in examples:
                report.line(f"    {example}")

    report.heading("the parse from page text, where the page text survives")
    report.paragraph(
        "This is the deeper check, and only four sources can be given it. "
        "Where a record carries the printed text it was read from, the value "
        "is compared against that rather than against the delivery row. What "
        "each source carries, and therefore which of its fields the check can "
        "reach, is listed first; the scope is narrow on purpose, because "
        "testing a field against text that was never going to mention it "
        "reports a shortfall that means nothing.")
    report.blank()
    for source in corpus_module.ALL_SOURCES:
        if source in PAGE_TEXT:
            report.line(f"  {source:10} extra.{PAGE_TEXT[source][0]:9} "
                        f"{PAGE_TEXT_DESCRIPTION[source]}")
    report.paragraph(
        "The other five carry no printed text and are absent from the table "
        "below. That is not a failure, it is an unavailability: what was "
        "delivered to this study for those five was already a table. CENDO is "
        "among them although it does carry a printed-name field, because that "
        "field is a column of an online register rather than the text of a "
        "page, and counting it here would claim a depth of verification this "
        "study does not have for that source.")
    report.paragraph(
        "'Declared inferred' is the column to read second. The Miletić parser "
        "records, per field, when it reconstructed a value rather than read "
        "it -- a surname taken from a ditto mark, a name order corrected "
        "wholesale. Those values are not expected to appear on their own line "
        "and are counted separately rather than as failures. What is left in "
        "the last column is a value the parser believed it read and this "
        "audit could not find.")
    report.paragraph(
        "'Ditto from the line above' is the column to read third. A roster "
        "that lists eight people from one village prints the village once and "
        "a ditto mark seven times, and the parser carries the value down the "
        "column, which is what the page means and what a reader of the page "
        "would do. Such a value is not on its own line, so this check cannot "
        "find it; it is counted here when it is exactly the value the "
        "preceding record of the same document states for the same field. It "
        "is kept in its own column rather than forgiven, because the Miletić "
        "parser flags an inherited surname and does not flag an inherited "
        "birth place, and that asymmetry is a real if small gap between what "
        "the parse does and what it declares.")
    report.blank()
    page_rows = []
    for source in corpus_module.ALL_SOURCES:
        if source not in PAGE_TEXT:
            continue
        in_reach = sum(int(rows[source]["fields"][f]["page_populated"])
                       for f in FIELDS)
        found = sum(int(rows[source]["fields"][f]["page_traceable"])
                    for f in FIELDS)
        flagged = sum(int(rows[source]["fields"][f]["page_flagged"])
                      for f in FIELDS)
        ditto = sum(int(rows[source]["fields"][f]["page_repeats_line_above"])
                    for f in FIELDS)
        page_rows.append([source, in_reach, found,
                          runner.pct(found, in_reach, 2), flagged, ditto,
                          in_reach - found - flagged - ditto])
    report.table(["source", "values in reach", "found on the page", "%",
                  "declared inferred", "ditto from the line above",
                  "unexplained"], page_rows)

    # What the per-field rule costs, stated as a number rather than asserted.
    # The rule is defensible in the abstract -- a flag saying a surname was
    # inherited says nothing about the same record's birth place -- but "we
    # chose the strict reading" is worth nothing unless the lenient reading is
    # also on the page, because otherwise a reader cannot tell whether the
    # choice moved one value or a thousand.
    report.blank()
    report.paragraph(
        "The last column depends on the decision to read the parser's "
        "declarations field by field rather than record by record. Allowing a "
        "declaration on any one field to excuse every unfound value in the "
        "same record would move the following out of 'unexplained' and into "
        "'declared inferred':")
    report.blank()
    for source in corpus_module.ALL_SOURCES:
        if source not in PAGE_TEXT:
            continue
        moved = int(rows[source].get("unexplained_in_flagged_records", 0))
        in_reach = sum(int(rows[source]["fields"][f]["page_populated"])
                       for f in FIELDS)
        found = sum(int(rows[source]["fields"][f]["page_traceable"])
                    for f in FIELDS)
        flagged = sum(int(rows[source]["fields"][f]["page_flagged"])
                      for f in FIELDS)
        ditto = sum(int(rows[source]["fields"][f]["page_repeats_line_above"])
                    for f in FIELDS)
        left = in_reach - found - flagged - ditto
        report.line(f"  {source:10} {moved:>6,} of {left:,} unexplained "
                    f"values, leaving {left - moved:,}")

    unexplained = [(source, field)
                   for source in corpus_module.ALL_SOURCES
                   for field in FIELDS
                   if rows[source]["fields"][field]["page_examples"]]
    for source, field in unexplained:
        report.blank()
        report.line(f"{source}.{field} -- unexplained, at most "
                    f"{EXAMPLES_PER_CELL} examples:")
        for example in rows[source]["fields"][field]["page_examples"]:
            report.line(f"    {example}")

    _write_coverage(report, rows)

    if run.stats["constructed_fields"]:
        report.heading("fields excluded because the loader composes them")
        report.paragraph(
            "A composed value cannot appear in the source text, so counting "
            "it as untraceable would report a documented decision as a "
            "defect. Excluding it silently would be worse. They are therefore "
            "listed, with the reason and the function responsible.")
        report.blank()
        for name, reason in sorted(run.stats["constructed_fields"].items()):
            report.line(f"  {name}")
            for line in _wrap(reason, 72):
                report.line(f"      {line}")

    settled = run.stats["camps_not_settled"]
    report.heading("roster records whose camp the document does not settle")
    report.paragraph(
        f"{settled['records']:,} records in {settled['documents']} Mileti\u0107 "
        "documents have an empty death_place because the heading they would "
        "have taken it from names more than one camp. The names are all kept "
        "in extra.camps_named. This is a refusal to state one of them, not a "
        "gap in the parse.")
    report.blank()
    for n, docs in sorted(settled["documents_by_camps_named"].items()):
        report.line(f"  {n} camps named   {docs:>3} documents   "
                    f"{settled['records_by_camps_named'][n]:>5,} records")

    _write_register_recall(report, run.stats["register_recall"])

    if orphans:
        report.heading("records whose delivery row could not be found")
        report.paragraph(
            f"{orphans:,} records carry an identifier that the delivery "
            "artifact does not account for. This means this module and the "
            "loader disagree about how records are numbered, and every figure "
            "above it was therefore computed against the wrong rows. The run "
            "exits non-zero. Nothing else in this report should be used until "
            "it is resolved.")


def _write_register_recall(report, stats):
    """The one measurement here made against a source outside this repository.

    Written at length for the same reason as :func:`_write_coverage`: the
    number is a recall figure with a real ambiguity inside it, and a reader who
    takes the first percentage on the line as *the* answer will have taken the
    wrong one.
    """
    report.heading("recall: the names the edition's own index says are there")
    report.paragraph(
        "Every figure above is a precision figure -- of the values the parser "
        "took, how many are really on the page. Volume III's Registar "
        "li\u010dnih imena answers the other question. It is the editor's own "
        "index to all three books, made by hand from the same pages and "
        "without reference to anything here, so for each of its entries it is "
        "possible to ask whether the parser produced a record out of the page "
        "the index cites.")
    report.paragraph(
        f"{stats['entries']:,} index entries were recovered. "
        f"{stats['out_of_scope']:,} of them cite no printed page that holds a "
        "parsed roster record -- they are names printed in the editor's prose "
        "or in the documents themselves, which the roster parser never "
        f"claimed -- leaving {stats['in_scope']:,} in scope.")
    report.blank()
    for layer, count in stats["layers"].items():
        report.line(f"  {layer.replace('_', ' '):<28} {count:>6,}   "
                    f"{_pct(count, stats['in_scope']):>5.1f}%")
    report.blank()
    report.line(f"  {'RECALL, lower bound':<28} {stats['recovered']:>6,}   "
                f"{stats['recall_pct']:>5.1f}%")
    report.line(f"  {'RECALL, upper bound':<28} "
                f"{stats['recovered_upper']:>6,}   "
                f"{stats['recall_upper_pct']:>5.1f}%")
    report.blank()
    report.paragraph(
        "The two bounds differ by the 'surname on the page only' layer, and "
        "the reason that layer is not resolved is that the index is itself an "
        "OCR reading of a dense three-column page. Where it prints one "
        "spelling of a given name and the roster line prints another, the "
        "record was recovered and the comparison failed; where a row really "
        "was lost from a family already on the page, the comparison failed for "
        "the right reason. Both look identical from here. The lower bound "
        "counts every one of them as a loss and the upper bound counts none of "
        "them as one; the truth is between, and settling it would take the "
        "page images, which is what the spot audit does on a sample.")
    report.paragraph(
        "'Elsewhere in the volume' is deliberately not counted as a recovery. "
        "Over a corpus this size a common name recurs, and a match found "
        "outside the document the citation points into is as likely to be a "
        "different person as the right one.")


def _write_coverage(report, rows):
    """The second measure: what the line held that the record does not state.

    Everything before this in the report is a precision figure.  This section
    is the recall side of the same question, and it is written at length
    because a single percentage here is far easier to misread than the ones
    above it.
    """
    report.heading("the other direction: what the printed line still holds")
    report.paragraph(
        "Everything above measures one thing: of the values the parser took, "
        "how many can be found in the text it took them from. That is a "
        "precision figure and it cannot answer the question a reader asks "
        "next, which is what the line held that never reached the record. A "
        "parser that read one word of every line, and read it correctly, "
        "would score a hundred percent in every table above.")
    report.paragraph(
        "So the printed line is taken apart word by word and each word is "
        "looked for among the values the record states, under the same fold "
        "and the same three-character allowance used above. Two pools are "
        "tried in turn. The first is the ten audited fields, which are the "
        "fields a link is built out of. The second adds the other values the "
        "record keeps that were read from the same line -- the serial, the "
        "camp registration number, the occupation, the religion, the age, the "
        "two dates, the father's name as printed. A word only the second pool "
        "accounts for was read after all; this study's canonical schema "
        "simply has no column for it.")
    report.paragraph(
        "What is left after both is the figure in the last column, and it "
        "must be read as an upper bound on what the parse missed rather than "
        "as an estimate of it. A roster line carries a great deal that no "
        "schema here ever wanted: 'god.' after an age, 'iz' before a place, "
        "the Roman numeral of a camp block, the participle that says what "
        "became of the person. All of it counts as unaccounted. The commonest "
        "unaccounted words are therefore printed underneath the table, which "
        "is what makes the number readable: most of the residue can be seen "
        "to be furniture of that kind, and the place names among it can be "
        "seen too, which are not furniture and are a real shortfall.")
    report.paragraph(
        "Only the sources whose carried text is a single printed line are "
        "measured. The two lexicons are excluded, and that is a statement "
        "about their text and not about their parse: what they carry is the "
        "whole biographical article, several hundred words of prose about a "
        "life, of which a birth date, a death date and two places are all "
        "this study takes and all it wants. Coverage of such a text would "
        "measure the genre of the source rather than the quality of the "
        "reading.")
    report.blank()
    table = []
    for source in corpus_module.ALL_SOURCES:
        cover = rows[source].get("coverage")
        if not cover:
            continue
        words = int(cover["words"])
        audited = int(cover["in_audited_field"])
        kept = int(cover["in_some_value"])
        table.append([source, int(cover["lines"]), words,
                      audited, runner.pct(audited, words, 2),
                      kept, runner.pct(kept, words, 2), words - kept])
    report.table(["source", "lines read", "words printed",
                  "in an audited field", "%", "in some value kept", "%",
                  "unaccounted"], table)

    for source in corpus_module.ALL_SOURCES:
        cover = rows[source].get("coverage")
        if not cover or not cover["uncovered_words"]:
            continue
        report.blank()
        report.line(f"{source} -- the {UNCOVERED_WORDS_KEPT} commonest "
                    f"unaccounted words:")
        report.line("    " + ",  ".join(f"{word} ({count:,})"
                                        for word, count
                                        in cover["uncovered_words"]))
    for source in corpus_module.ALL_SOURCES:
        cover = rows[source].get("coverage")
        if not cover or not cover["least_covered"]:
            continue
        report.blank()
        report.line(f"{source} -- the {LEAST_COVERED_KEPT} least accounted "
                    f"for lines of at least {LEAST_COVERED_MIN_WORDS} words:")
        for item in cover["least_covered"]:
            report.line(f"    {item['share']:.2f}  {item['record_id']}")
            report.line(f"          {item['line']}")


def _wrap(text: str, width: int) -> List[str]:
    import textwrap
    return textwrap.wrap(" ".join(text.split()), width=width)


if __name__ == "__main__":
    raise SystemExit(main())
