# -*- coding: utf-8 -*-
"""Nominal rosters from Miletić's documentary edition of Jasenovac records.

What the source is
------------------
Antun Miletić, *Koncentracioni logor Jasenovac 1941--1945: Dokumenta*, three
volumes, reproducing wartime and immediately post-war documents with their
archival signatures.  A hundred and one of the six hundred and fifty-five
documents are nominal lists -- camp transports, work details, deportation
returns, execution lists -- and those are the person records loaded here.

They matter for this study for a reason the two big lists cannot supply:
**they are contemporaneous with the events and they are documents rather than
compilations.**  Where a person appears both here and in a post-war list, the
post-war list's reading can be checked against a wartime document that named
the same person.  That is what makes any of the linkage independently
verifiable at all, and measuring how far it reaches is the point of
``analysis/verifiability.py``.

Provenance and its limits
-------------------------
Every record carries the volume, document number, the printed page it was read
from, and the archival signature the edition prints for that document, so a
claim about any person can be taken back to a specific page of a specific
document in a named archive.

The rosters are OCR'd from scans of typescript and their quality varies; the
parser attaches a per-record confidence and a set of flags naming the specific
transformations it had to make.  Both are carried into the canonical record and
neither is discarded downstream: a low-confidence record is not silently
dropped, it is reported as low-confidence.  ``min_confidence`` on :func:`load`
exists so that a result can be recomputed on the stricter subset and the two
compared, which is a more honest treatment than picking one cut-off and not
mentioning the other.
"""

from __future__ import annotations

import csv
import re
from typing import Dict, Iterable, List, Optional, Sequence, Set

from linkkit import listparse, miletic_documents, records, tables

SOURCE = "miletic"

#: Flags that mean the parser inferred a field rather than read it.  A record
#: carrying one of these is still usable, but it should not be treated as
#: independent testimony about the field concerned -- the value came from the
#: parser's reading of the layout, not from the page.
INFERRED_FLAGS = frozenset({
    # The birth place is the village the DOCUMENT is about, or the village
    # heading the person is listed under -- not a place the line prints.
    # Flagged from 2026-09-28 (the author's decision on the inquiry of that
    # day); before, it was marked only in ``extra`` and the page-text audit
    # read it as printed.
    "birth_place_from_document",
    # A prose row's locative put into the nominative: the word compared is not
    # the word printed (the printed form is kept), as for znaci.org.
    "birth_place_nominalized",
    "surname_inherited",     # the surname came from a ditto mark, not from print
    "name_order_reversed",   # the document's name order was corrected wholesale
    "fate_from_note",        # the fate was read out of a marginal note
    "fate_from_name_cell",   # the fate was read out of the name column
    # the fate was read out of an uncaptioned column the cell vote had called an
    # occupation, and it is an abbreviation the page does not expand
    "fate_from_occupation_column",
    # a character of the name was decided by the parser rather than read: the
    # scan takes the crossbar of \u017d into the bowl of a 2 and prints "2uti\u0107" for
    # \u017duti\u0107.  See `linkkit.ocr.restore_z_caron` for the census that says the
    # letter can only be \u017d.  It is listed here even so, and the test is the one
    # the comment below applies to the birth-year flags: is the exported value
    # on the page?  For those it is, and they stay out; for this one it is not,
    # whatever the strength of the inference.  Seven records carry it.
    "name_z_caron_restored",
})

# ``birth_year_from_name_cell`` is deliberately not one of them, and the
# distinction is the point of the set rather than an exception to it.  A fate
# read out of the name column was decided by the parser from where the words
# sat; a birth year read out of the same column was decided by the page, which
# prints the word "ro\u0111en" and then the figure.  The value is therefore read
# and not inferred, and the audit in :mod:`analysis.validate_parse` must go on
# checking it against the scanned page -- which it passes, the year being
# printed there.  Listing it above would have told the audit to forgive itself
# 197 values it is perfectly able to verify.
#
# ``age_from_prose_row`` is out of both sets for the same reason and by the same
# test.  Volume I's Br. 103 prints "58 god. star" inside the sentence it sets in
# place of a row, and the parser reads the figure the compositor set beside the
# word he set: nothing about it was inferred, so it does not belong above, and
# nothing about it was rejected, so it does not belong in
# :data:`REJECTED_FLAGS` either.  It records where in the line the age was found,
# which is worth keeping because the answer is unusual, and the audit goes on
# checking those 59 ages against the scanned page as it checks every other.
#
# ``survivor_footnote`` is out of both sets for a third reason: it is not about
# a field at all.  It says that the row was printed in a footnote whose own
# sentence describes the people numbered below it as survivors rather than
# victims -- see :func:`linkkit.listparse._survivor_footnotes` -- and its effect
# on the record is to put that sentence in ``list_context``, in place of the
# victim list's heading the row had inherited.  73 records carry it.  It states
# nothing about whether the person lived, because the page states nothing about
# it in the row; what the footnote says is where the row stands.
#
# ``name_order_from_womens_list`` is out of both sets, and it is the one entry
# here whose exclusion is not obvious, because ``name_order_reversed`` two
# paragraphs up looks like the same thing and is listed.  Both decide which
# printed token goes in which name field, and neither composes a character.
# What separates them is the evidence.  ``name_order_reversed`` is a verdict
# reached by counting -- a margin over the rows of a document, or a patronymic
# ending on one field of one row -- while this flag records that the editor's
# own title says the roster is of women, which settles the order outright.
#
# The decisive point is what the reading replaced.  The two documents
# concerned, volume II's Br. 351 and volume III's Br. 146, were read before by
# the genitive rule in :func:`linkkit.tables.split_name`: also a parser
# decision about which token is which, also unflagged, and made on the shape of
# a token rather than on anything the page says.  Listing this flag would make
# the better-evidenced reading the one the audit distrusts and leave the worse
# one counted as clean, which is backward.  So the 120 rows say what was done
# and stay in the clean count -- the same treatment, for the same reason, as
# ``origin_place_from_heading``, which reads a printed heading and is likewise
# in neither set.

#: Which fields each of those flags actually concerns.
#:
#: :data:`INFERRED_FLAGS` is a property of a *record*; each flag in it is a
#: statement about one or two *fields* of that record, and the two are not
#: interchangeable.  A page-level audit that treats the record-level flag as
#: covering every field excuses itself from finding a birth place that is not
#: on the page, on the strength of a surname that came from a ditto mark
#: somewhere else on the line.  That is exactly backward for an audit, and it
#: is what :mod:`analysis.validate_parse` did until this table existed: the
#: report claimed the flags were per field while the code applied them per
#: record, and the difference was 55 values silently forgiven -- 39 of them
#: inherited from a ditto mark, which the audit accounts for on its own, and 16
#: with no account at all.
#:
#: ``name_order_reversed`` names two fields because reversing the order is what
#: decides which printed token became the name and which the surname; neither
#: is then a value read off the page in its own right.
INFERRED_FIELDS: Dict[str, Sequence[str]] = {
    "birth_place_from_document": ("birth_place",),
    "birth_place_nominalized":   ("birth_place",),
    "surname_inherited":   ("surname",),
    "name_order_reversed": ("name", "surname", "name_full"),
    "fate_from_note":      ("fate",),
    "fate_from_name_cell": ("fate",),
    # Listed with the two above, and the reason is worth stating because the
    # value itself is printed and not composed: what the parser inferred is
    # which *field* the words belong to.  Prilog 16 captions no column, so that
    # its "str. u Jasen." is a fate rather than a trade is the parser's reading
    # of an uncaptioned table -- and "str." is an abbreviation the page never
    # expands.  Both are reasons for the audit not to treat these forty-eight
    # fates as testimony the way it treats a fate read from a column the table
    # named.  They are still exported, still cited, and still visible as
    # printed; they are simply not offered as independent evidence.
    "fate_from_occupation_column": ("fate",),
    # The repair is made on the whole name cell before it is cut into fields,
    # so all three name fields are named here rather than the one that happened
    # to receive the repaired token.  Naming only that one would mean deciding,
    # after the fact, which side of the cut the 2 fell on -- and the cut is what
    # the repair enables in the first place.
    "name_z_caron_restored": ("name", "surname", "name_full"),
}

#: Flags that mean a field failed its own validity test and was cleared.
#:
#: Kept as documentation of the parser's vocabulary and deliberately not
#: consulted anywhere: a cleared field is empty, and an empty field is skipped
#: by every audit in the package before any flag is looked at.
REJECTED_FLAGS = frozenset({
    "year_not_a_year",
    "age_not_an_age",
    "patronymic_not_a_name",
    "place_column_not_a_place",
    # the last three are raised only where the *table* named the column and
    # its cell then failed the field's own test: a column captioned "Spol"
    # holding marital status, a column captioned "Ime oca" holding something
    # that is not a patronymic, a column captioned "Zadnji boravak" holding a
    # repeat mark the scan destroyed
    "sex_column_not_a_sex",
    "father_column_not_a_name",
    "origin_column_not_a_place",
    # and the last one where the *document* named the column: a clinical
    # day-book has no occupation column, so what stood in one was a camp
    # status and a dental procedure
    "occupation_column_not_an_occupation",
    # The name column's own version of the same thing, and the only one of
    # these where the cell was not a value at all: Br. 356's running caption
    # "grupa", set at the head of each page and scanned a column to the left
    # of where it belongs.  See `linkkit.tables.is_group_label`.
    "name_column_not_a_name",
})


#: Separators the export has used for the ``flags`` column.  It writes commas;
#: an earlier revision wrote semicolons.  Both are accepted, and the reason for
#: accepting both rather than the current one is that getting this wrong is
#: silent and expensive: the flags would come back as a single unrecognized
#: string like ``"name_extra_tokens,surname_inherited"``, which matches nothing
#: in :data:`INFERRED_FLAGS`, so every multi-flag record would pass
#: :func:`is_independently_readable` and inflate the count of roster records
#: that can stand as evidence.  Nothing downstream would look wrong.
_FLAG_SEPARATORS = re.compile(r"[,;]")


def to_record(row: Dict[str, str]) -> Dict[str, object]:
    """Convert one exported roster row into a canonical record."""
    flags = tuple(f for f in (_FLAG_SEPARATORS.split(row.get("flags", "") or ""))
                  if f.strip())
    if not row.get("birth_place", "") and _inferred_village(row, flags):
        flags = flags + ("birth_place_from_document",)
    # the printed locative, where the compared place is its nominative
    if "birth_place_from_prose" in flags:
        birth_place_printed = row.get("birth_place", "")
    else:
        birth_place_printed = ""
    try:
        confidence = float(row.get("confidence") or 0.0)
    except ValueError:
        confidence = 0.0

    return records.make_record(
        SOURCE, f"{SOURCE}/{row.get('record_id', '')}",
        name=row.get("given_name", ""),
        surname=row.get("surname", ""),
        # the nominative form where the parser could produce one; the printed
        # oblique form is kept in extra so nothing is lost
        father_name=row.get("father_name_nom") or row.get("father_name", ""),
        birth_year=row.get("birth_year", ""),
        # Where the line states no birth place and the DOCUMENT is about the
        # people of one village ("the inhabitants of Jamena"), the village is
        # taken as the birth place and flagged inferred -- the author's
        # decision, 2026-09-27, the same one taken for the local memorial
        # books.  This is not the ``origin_place`` merge the note below
        # forbids: that is a per-line residence column, whereas this is a
        # person's village as the whole document declares it, and the flag
        # keeps the two kinds of birth place apart for anyone who counts them.
        birth_place=_birth_place(row, flags),
        birth_municipality=row.get("municipality", ""),
        # Composed, not read.  The roster line names no place; this is the camp
        # named in the *document's* title or chapter heading
        # (:func:`linkkit.tables.camp_from_title`), so it is the same value for
        # every person on the same list and it is a statement about the
        # document rather than about the individual.  It is carried because a
        # transport list for Jasenovac does place its people in Jasenovac, and
        # because without it a roster record could not be compared with a list
        # that states a place at all.  What it must not be read as is
        # independent testimony: it is one editorial title, repeated.
        # :mod:`analysis.validate_parse` holds this field out of the page-text
        # audit for the same reason, and says so in its report.
        #
        # It is **empty for the 27 documents that name more than one camp**,
        # 1,311 records or 9.8% of the roster, and that emptiness is the
        # finding rather than a gap.  Every name is in
        # ``extra["camps_named"]`` below.
        death_place=row.get("camp", ""),
        fate=row.get("fate", ""),
        sex=row.get("sex", ""),
        nationality=row.get("nationality", ""),
        extra={
            "volume": row.get("volume", ""),
            "document_key": row.get("document_key", ""),
            "document_number": row.get("document_number", ""),
            "document_title": row.get("document_title", ""),
            # Composed from the title, like ``death_place`` above, and read the
            # same way: a statement about the document, identical for everyone
            # on the list.  It is empty for most documents, which is not a
            # failure -- see :data:`linkkit.tables.DOCUMENT_TYPES` for the five
            # kinds it does name and for why a roster record from a tailors'
            # workshop or a dental day-book should not be read as the same kind
            # of evidence as one from a transport list.  Counted in
            # :func:`analysis.inventory_table.document_types`.
            "document_type": tables.type_from_title(
                row.get("document_title", "")) or "",
            # Every camp the document names, semicolon-separated.  Usually it
            # repeats ``death_place``; for the 27 documents that name more than
            # one it is the only place any of the names survives.
            #
            # The pairing of an empty canonical field with a populated one in
            # ``extra`` is the whole of the treatment, and it is not evasion.
            # The document does say something -- these people were in the
            # Jasenovac sites -- and that is worth
            # recording.  What it does not say is which of the camps any
            # one of them was in, and a canonical ``death_place`` can only be
            # read as saying exactly that.  prilog-010 shows why the difference
            # matters: its title reads "Jasenovac - Stara Gradi\u0161ka", and its
            # closing sentence exempts one man of the 42 from what the title
            # asserts of the rest.  A field filled from that title would have
            # stated of forty-two people something the document states of
            # forty-one and denies of one.
            "camps_named": row.get("camps_named", ""),
            "archival_signature": row.get("archival_signature", ""),
            "printed_page": row.get("printed_page", ""),
            "pdf_page": row.get("pdf_page", ""),
            "serial": row.get("serial", ""),
            "camp_reg_no": row.get("camp_reg_no", ""),
            # The last place the person is said to have lived, and *not* a place
            # of birth.  Carried into ``extra`` and deliberately not into the
            # canonical ``birth_place``, which is the one thing that must never
            # be done with it: the columns that produce it are captioned
            # *Odakle*, *Iz mjesta* and *Zadnji boravak*, all of which ask where
            # someone came from and none of which asks where they were born.
            # Merging the two would manufacture agreement between a source that
            # states a birthplace and a source that states a residence, which is
            # exactly the kind of false match this study is built to avoid.
            #
            # ``origin_place_source`` says which of three routes the value took,
            # because they are not the same evidence.  ``column`` means a
            # captioned column stated it of this person.  ``prose`` means the
            # document sets its rows as sentences and this one said *iz* and then
            # a place -- also person-level, and stored as printed, which for that
            # construction means a **genitive**: the value reads "Zagreba" and
            # the place is Zagreb.  ``heading`` means it was inherited from the
            # locality heading in force over the list, so it is one string
            # repeated for everyone printed under it -- a statement about the
            # list, not about the individual, and the same relation
            # ``death_place`` above has to the document title.
            #
            # A consumer counting how many people came from a village must know
            # which of the three it is looking at: the first two can be counted
            # per person, the third cannot, and only the first can be compared
            # with another source's place without first being put back into the
            # nominative.  The distinction is carried rather than left to be
            # guessed from ``list_context``.
            "origin_place": row.get("origin_place", ""),
            # ``prose`` covers both cells a sentence can be set in -- the trade
            # column in Br. 103, the name cell in Br. 248 and Br. 277 -- because
            # what the label has to tell a consumer is what kind of statement
            # the value is and what form it is in, and on both counts those two
            # are the same statement in the same genitive.  The set is shared
            # with the parser so that a route added there cannot be labeled a
            # column here by omission.
            "origin_place_source": (
                "heading" if "origin_place_from_heading" in flags
                else "prose" if listparse._GENITIVE_ORIGIN_FLAGS.intersection(
                    flags)
                else "column" if row.get("origin_place", "") else ""),
            "occupation": row.get("occupation", ""),
            "religion": row.get("religion", ""),
            "age": row.get("age", ""),
            "entry_date": row.get("entry_date", ""),
            "fate_date": row.get("fate_date", ""),
            "list_context": row.get("list_context", ""),
            "profile": row.get("profile", ""),
            "confidence": confidence,
            "flags": flags,
            "father_name_printed": row.get("father_name", ""),
            "name_raw": row.get("name_raw", ""),
            # The whole printed line as the OCR read it, before the parser
            # divided it into columns.  Carried because it is the only text in
            # this study that lets a parsed field be checked against the page
            # rather than against another table -- see
            # :mod:`analysis.validate_parse`.
            "row_raw": row.get("row_raw", ""),
            # What the DOCUMENT says of everyone on it, read by a person and
            # declared in :mod:`linkkit.miletic_documents`: the year it
            # attests them alive in (empty unless it does), whether it is a
            # post-war list, and the one village it is about.  Statements about
            # the document, like ``death_place`` above -- never about the line.
            "document_date": _doc_fact(row, "date") or "",
            "alive_in_year": miletic_documents.alive_year(
                row.get("volume", ""), row.get("document_key", "")) or "",
            "post_war": miletic_documents.is_post_war(
                row.get("volume", ""), row.get("document_key", "")),
            "document_village": _doc_fact(row, "village") or "",
            "birth_place_inferred": bool(not row.get("birth_place", "")
                                         and _inferred_village(row, flags)),
            "birth_place_printed": birth_place_printed,
        },
    )


def _birth_place(row: Dict[str, str], flags) -> str:
    """The birth place as compared.

    A place read from a prose row ("Rođen 1908. godine u Grabovcima") is
    printed in the locative; the comparable form is its nominative
    (``birth_place_nom``), exactly as for the znaci.org rosters, with the
    printed form kept in ``extra``.  Where the parser withheld the nominative
    because the ending allows no safe guess, nothing is compared: a locative
    against a nominative would veto a true pair (2026-09-28).  Otherwise the
    printed place, or the document's village where the line states none.
    """
    if "birth_place_from_prose" in flags:
        return row.get("birth_place_nom", "") or ""
    return row.get("birth_place", "") or _inferred_village(row, flags)


def _inferred_village(row: Dict[str, str], flags) -> str:
    """The village a person is listed under, for a birth place the line does
    not state: the one village a whole document is about, or -- in the
    post-war appendices that list victims village by village, such as the
    Daruvar municipality's (prilog-012) -- the village heading the person is
    printed under.  Flagged inferred by the caller.  Added for the headings
    2026-09-28, extending the author's decision of 2026-09-27 for one-village
    documents to documents of several villages."""
    village = _doc_fact(row, "village")
    if village:
        return village
    if "origin_place_from_heading" in flags and miletic_documents.is_post_war(
            row.get("volume", ""), row.get("document_key", "")):
        heading = (row.get("origin_place", "") or "").strip()
        if heading:
            return heading.title() if heading.isupper() else heading
    return ""


def _doc_fact(row: Dict[str, str], name: str):
    d = miletic_documents.document(row.get("volume", ""), row.get("document_key", ""))
    return getattr(d, name) if d else None


def load(path: str, min_confidence: float = 0.0,
         exclude_flags: Optional[Iterable[str]] = None,
         limit: Optional[int] = None) -> List[Dict[str, object]]:
    """Read the exported roster table and canonicalize it."""
    excluded: Set[str] = set(exclude_flags or ())
    out: List[Dict[str, object]] = []
    with open(path, "r", encoding="utf8", newline="") as fh:
        for row in csv.DictReader(fh):
            rec = to_record(row)
            extra = rec["extra"]
            if extra["confidence"] < min_confidence:
                continue
            if excluded and excluded.intersection(extra["flags"]):
                continue
            out.append(rec)
            if limit is not None and len(out) >= limit:
                break
    return out


def citation(rec: Dict[str, object]) -> str:
    """A human-readable pointer back to the printed page.

    This is what a historian is given instead of an assertion: not "the linkage
    says X", but "document 147, volume II, printed page 386, archival signature
    ...  -- go and look".
    """
    extra = rec.get("extra", {})
    bits = []
    if extra.get("volume"):
        bits.append(f"vol. {extra['volume']}")
    if extra.get("document_number"):
        bits.append(f"doc. {extra['document_number']}")
    if extra.get("printed_page"):
        bits.append(f"p. {extra['printed_page']}")
    if extra.get("archival_signature"):
        bits.append(str(extra["archival_signature"]))
    return ", ".join(bits)


def is_independently_readable(rec: Dict[str, object], min_confidence: float) -> bool:
    """True when this record can stand as a check on another source's reading.

    A record qualifies only if the parser read its name from the page rather
    than reconstructing it, and if the document it came from can be cited.  The
    test is deliberately strict, because the number it feeds is a lower bound
    on how much of the linkage is checkable -- what would be left if every
    parse the parser was unsure of turned out to be wrong -- and a permissive
    test would make that bound say less than it appears to.

    ``min_confidence`` has no default on purpose.  It is a threshold the paper
    quotes, so it must have exactly one home, and that home is
    :data:`analysis.corpus.MILETIC_EVIDENCE_CONFIDENCE`.  A default here would
    be a second copy of the same number in a package the first one cannot
    import from, agreeing with it only for as long as nobody edits one of them.
    """
    extra = rec.get("extra", {})
    if extra.get("confidence", 0.0) < min_confidence:
        return False
    if INFERRED_FLAGS.intersection(extra.get("flags", ())):
        return False
    return bool(extra.get("archival_signature") or extra.get("document_number"))
