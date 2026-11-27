# -*- coding: utf-8 -*-
"""Defects surviving the parse, and whether they touch a link.

    python3 -m analysis.dq_audit -v

Ten sources were read out of scanned books, web pages, a spreadsheet and a
fixed-width text file.  Some of what came out is wrong: a digit inside a name,
a death dated before a birth, a fate field holding a single letter.  This
module finds those, counts them, and -- the part that makes it worth writing --
says for each one whether the affected records actually appear in a link.

The distinction matters because the two questions have different answers.  A
thousand defective records in a source is a fact about the parse.  A defective
record inside a linked pair is a fact about a *result*, and it is the only one
of the two that can move a number in the paper.  A defect that touches no link
is worth reporting and is not worth alarm.

What this module does not do
----------------------------
**It changes nothing.**  It does not clean a field, it does not drop a record,
and it does not write anywhere except its own two output files.  Every count
in the package is computed from the sources as parsed, defects included, and
this report is how the reader finds out what that means.  A cleaning pass would
be a different piece of work with a different burden of proof: each repair
would have to be justified against the page, and a repair that changed a name
would change a link.  The honest thing at this stage is to measure and publish
the defects rather than to quietly mend them.

Two defects are worth knowing about before reading the table
------------------------------------------------------------
**Digits inside names are mostly not OCR.**  In the 1964 register the digit is
usually a disambiguator the compilers themselves wrote -- two children of one
household both called Anka appear as ``Anka1`` and ``Anka2`` -- and in the
scanned rosters it is usually a footnote marker or a misread letter.  For this
package's purposes the origin does not matter and the consequence is the same:
the folded name carries the digit, so the record cannot match anything, and the
count below is a count of records the linkage could never have reached.

**A one-letter fate this package cannot read now stands at nought.**  Sixty-nine
Miletić roster rows carry a fate of ``u``, and this count is what found them.
They are not damaged text: volume I's Br. 48 writes the death out for the first
name of a block and abbreviates it for the rest, so ``Gross Marko umro 8. IX 41``
and ``Abeles Josip u. 12. IX 41`` stand three lines apart in the same column,
and the page supplies the expansion itself.  ``u`` is in
:data:`linkkit.fate.DEATH_VALUES` accordingly, so those rows now count toward
the statements about a death that they make.  The detector stays, and stays in
this table at nought, because it is the standing form of the question: a fate
of one letter that this package still cannot read would be a source speaking in
an abbreviation nobody has expanded, and the way to hear about the next one is
to keep counting.  The test is one character exactly and not two; see
:func:`fate_one_letter_only` for why a two-character test would be false about
a different source entirely.

One thing here is not a defect audit at all
-------------------------------------------
The last section, :func:`fate_vocabulary_reach`, audits *this package* rather
than the sources: it measures the six marker lists of
:mod:`linkkit.fate` against the corpus and prints both which markers no value
ever reaches and which values are being read as saying nothing about survival.
It sits in this module because it answers the same question the rest of the
module answers -- what is wrong with the data this study computed on -- and
because it needs all ten sources loaded, which this module already does.  See
its docstring for the three defects that were found by running this sweep by
hand before it was a function.

Cost
----
Loads all ten sources and reads the pair files.  Under a minute.  Nothing is
re-linked.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Callable, Dict, List, Optional, Sequence, Set, Tuple

from linkkit import fate as fate_module
from linkkit import keys
from linkkit.linkage import link_records
from linkkit.records import birth_year_int

from analysis import corpus as corpus_module
from analysis import pairs as pairs_module
from analysis import runner
from analysis.age_heaping import WINDOW
from analysis.link_all import PRINCIPAL_CONFIG

Record = Dict[str, object]

#: The name fields a source may fill.  ``name_full`` is the Jasenovac list's
#: single undivided name; the other nine sources give the parts separately.
#: A test that looked at only one of the three would report every record of
#: some source as nameless, so all three are always considered together.
NAME_FIELDS = ("name_full", "name", "surname")

#: Every field the canonical schema carries that a source can meaningfully
#: state, in the order the coverage table prints them.  ``record_id``,
#: ``source``, ``link``, ``extra`` and ``alt_text`` are omitted: the first three
#: are always present by construction and the last two are containers rather
#: than statements about a person.
COVERAGE_FIELDS = (
    "name_full", "name", "surname", "father_name",
    "birth_year", "birth_place", "birth_municipality",
    "death_year", "death_place", "fate", "sex", "nationality",
    "circumstances",
)

_LETTER = re.compile(r"[^\W\d_]", re.UNICODE)
_DIGIT = re.compile(r"\d")


# --------------------------------------------------------------- detectors
#
# Each takes a record and returns the offending value, or "" for a clean
# record.  Returning the value rather than a boolean is what lets the report
# print examples without a second pass over the data.

def digit_inside_a_name(rec: Record) -> str:
    """A name token carrying both a letter and a digit, e.g. ``Anka1``.

    Pure numbers are not flagged: a name field holding only digits is a
    different defect and is caught by :func:`no_name_at_all`, which will see no
    letter in it.
    """
    for field in NAME_FIELDS + ("father_name",):
        for token in str(rec.get(field) or "").split():
            if _LETTER.search(token) and _DIGIT.search(token):
                return token
    return ""


def no_name_at_all(rec: Record) -> str:
    """No letter in any name field, so nothing to block or compare on."""
    joined = " ".join(str(rec.get(field) or "") for field in NAME_FIELDS)
    return "" if _LETTER.search(joined) else "(no name)"


def died_before_being_born(rec: Record) -> str:
    """A death year earlier than the birth year the same record states."""
    birth = birth_year_int(rec)
    digits = "".join(ch for ch in str(rec.get("death_year") or "") if ch.isdigit())
    death = int(digits) if len(digits) == 4 else 0
    if birth and death and death < birth:
        return f"born {birth}, died {death}"
    return ""


def birth_year_out_of_range(rec: Record) -> str:
    """A stated birth year outside the window the package works in.

    The window is :data:`analysis.age_heaping.WINDOW`, imported rather than
    repeated so that the two reports cannot come to disagree about which years
    are plausible.  A lexicon entry for somebody born in 1408 is not a parse
    error -- the lexicon covers all of Croatian biography -- so the report says
    which sources this is expected in rather than treating every hit as a
    defect.
    """
    year = birth_year_int(rec)
    if year and not WINDOW[0] <= year <= WINDOW[1]:
        return str(year)
    return ""


def fate_one_letter_only(rec: Record) -> str:
    """A fate field holding a single character this package cannot read.

    One character is the test, and the reason for drawing the line there rather
    than at two is worth recording, because two would be wrong.  A single
    character cannot be a word in any of the vocabularies these sources use, so
    it can only be an abbreviation of one -- the Miletić rosters carry ``u``
    for *umro*.  Two characters can be a whole word, and in this corpus they
    are: the Pizzuti internment files state ``Da`` and ``Ne``, which are not
    abbreviations but a complete answer to a question about survival that
    :func:`linkkit.fate.classify` deliberately does not read as a fate.  A
    two-character test would report all 8,706 of them as unreadable, which
    would be false about the source and would bury the sixty-nine rows that
    were.

    The classification is required to be ``unknown`` as well, and that clause
    is what turns a count of damage into a standing question.  It is why this
    detector reports nought today: ``u`` was found here, was traced to a page
    that prints its own expansion three lines above, and is now read as the
    death it abbreviates -- so the rows leave this table by being understood
    rather than by being excused.  A source that one day uses a single letter
    this package has not met will take their place.
    """
    value = str(rec.get("fate") or "").strip()
    if len(value) == 1 and fate_module.classify(value) == fate_module.UNKNOWN:
        return value
    return ""


#: The detectors, in the order the report prints them, with the short label
#: each gets in the summary table.
DETECTORS: Tuple[Tuple[str, str, Callable[[Record], str]], ...] = (
    ("digit_inside_a_name", "digit in a name", digit_inside_a_name),
    ("no_name_at_all", "no name", no_name_at_all),
    ("died_before_being_born", "died before born", died_before_being_born),
    ("birth_year_out_of_range", "birth year out of range", birth_year_out_of_range),
    ("fate_one_letter_only", "one-letter fate", fate_one_letter_only),
)


# ------------------------------------------------------- indistinguishables

def identity_key(rec: Record) -> Tuple[str, str, int, str]:
    """The four values the linkage would compare, folded as it folds them.

    Built through :mod:`linkkit.keys` and the study's own configuration rather
    than by lower-casing the raw strings, so that two records this function
    calls identical are two records the matcher genuinely cannot tell apart.
    """
    return (keys.name_key(rec, PRINCIPAL_CONFIG),
            keys.father_key(rec, PRINCIPAL_CONFIG),
            keys.birth_year(rec),
            keys.birth_place_key(rec))


def indistinguishable(records: Sequence[Record]) -> Tuple[int, int]:
    """``(records with a twin, groups of twins)`` within one source.

    Only records stating at least two of the three corroborating fields are
    considered.  Without that restriction the answer would be dominated by
    sparse records whose key is a name and three blanks -- which are not
    duplicates, only records the source says little about, and which the
    package already reports as such through the evidence tiers.

    A group here is a real difficulty for any linkage, deterministic or
    probabilistic: a record in the other list that matches one of them matches
    all of them equally, and no field the sources share can break the tie.  The
    count is what a reader should have in mind when reading any statement about
    a one-to-one correspondence between two lists.

    A record whose name is a placeholder ("Nn") is left out, as the linkage
    leaves it out of name blocking (:func:`linkkit.keys.names_no_one`): two
    "Nn" entries agreeing are two gaps agreeing, not twins (a referee's
    reading, 2026-10-03).
    """
    counted: Counter = Counter()
    for rec in records:
        if keys.names_no_one(rec):
            continue
        if len(keys.stated_fields(rec, PRINCIPAL_CONFIG)) >= 2:
            counted[identity_key(rec)] += 1
    groups = [n for n in counted.values() if n > 1]
    return sum(groups), len(groups)


# -------------------------------------------------------------- the linkage

def linked_record_ids(paths) -> Dict[str, Set[str]]:
    """Every record identifier that appears in a link, keyed by source.

    Reads every pair file in the build, not only the principal one: a defect in
    a cross-reference source matters exactly as much, because the
    cross-reference linkages are what the verifiability measurement rests on.
    """
    found: Dict[str, Set[str]] = {}
    for stem in pairs_module.available(paths):
        left_source, right_source = stem.split("__", 1)
        pairset = pairs_module.load(paths, left_source, right_source)
        for row in pairset.links():
            found.setdefault(left_source, set()).add(row.left_id)
            found.setdefault(right_source, set()).add(row.right_id)
    return found


def _audit_source(records: Sequence[Record],
                  linked: Set[str]) -> Dict[str, object]:
    """Every defect count for one source, with its linkage exposure."""
    out: Dict[str, object] = {}
    for name, _label, detector in DETECTORS:
        hits = 0
        in_a_link = 0
        examples: List[str] = []
        for rec in records:
            found = detector(rec)
            if not found:
                continue
            hits += 1
            touches = str(rec["record_id"]) in linked
            in_a_link += touches
            if len(examples) < 5:
                examples.append(f"{rec['record_id']}  {found}"
                                + ("   [in a link]" if touches else ""))
        out[name] = {"records": hits, "inside a link": in_a_link,
                     "examples": examples}
    twins, groups = indistinguishable(records)
    out["indistinguishable"] = {"records_with_a_twin": twins, "groups": groups}
    out["field_coverage"] = {
        field: sum(1 for rec in records if str(rec.get(field) or "").strip())
        for field in COVERAGE_FIELDS
    }
    out["one_letter_father_keys"] = one_letter_father_keys(records)
    return out


#: The six vocabularies of :mod:`linkkit.fate`, in the order the report prints
#: them, each with the way that module matches it: ``False`` for the substring
#: lists and ``True`` for the one that is tested against a whole value.  Named
#: here rather than discovered by ``dir()`` so that adding a seventh list to
#: that module is a decision somebody takes here too, and so that the report
#: cannot silently start or stop covering a list.  It did have to be taken
#: here: ``DEATH_VALUES`` was the sixth, and auditing it with the substring
#: test the other five use would have reported the letter ``u`` as reached by
#: every value containing it and told the reader nothing.
FATE_VOCABULARIES = (
    ("survived", "SURVIVED_MARKERS", False),
    ("died", "DEATH_MARKERS", False),
    ("died, whole value", "DEATH_VALUES", True),
    ("negation", "NEGATIONS", False),
    ("missing", "MISSING_MARKERS", False),
    ("combat", "COMBAT_MARKERS", False),
)


def fate_vocabulary_reach(records_by_source: Dict[str, Sequence[Record]]
                          ) -> Dict[str, object]:
    """Which fate markers the corpus actually reaches, and what it says instead.

    :mod:`linkkit.fate` decides a headline number -- the share of linked pairs
    whose two sources agree that the person did not survive -- and it decides it
    with six hand-written lists of markers, five matched as substrings and one
    against a whole value.  Until this function existed
    those lists were an assertion.  Nothing checked that a marker in them
    occurs in any source, and nothing checked that a value stating a death in
    words was in fact being read as one.  Both failures are silent and neither
    shows up in a total: an unreachable marker costs nothing and looks like
    diligence, and a value the vocabulary misses is counted as a source saying
    it does not know, which is a statement the source did not make.

    That second failure has happened three times and each time it was found by
    hand.  The module's own comments record two of them -- ``oslobođen``, whose
    ``đ`` folds to ``d`` and not ``dj``, and the Italian ``Morto`` arriving
    inside a compound cell -- and the third was 99 records printing *hanged*,
    *utopljen*, *samoubistvo* and *Morta* and classifying as ``unknown``.  This
    function is the standing version of the sweep that found them, so that the
    next one is found by running the pipeline rather than by somebody
    remembering to look.

    One got past it even so, and the way it did is worth the space.  Sixty-nine
    Miletić rows read ``u`` for *umro*, and this sweep could not have named
    them: they were in the ``unclassified`` table, but so are ``nepoznato`` and
    ``u logoru``, and a one-letter value gives a reader nothing to recognize.
    It was :func:`fate_one_letter_only`, three sections above, that pulled them
    out -- a detector written for damaged text, which found an abbreviation
    instead.  The two questions are worth asking separately for that reason:
    this one asks whether a value the corpus prints is being read, and that one
    asks whether a value is even legible enough to ask.

    Two things are reported and they answer different questions.
    ``unreached`` is every marker no value in the corpus contains: dead
    vocabulary, harmless in itself, but each entry is a claim about these
    sources that the sources do not support, and a reader deserves to know
    which of the words in a published list are doing work.  ``unclassified``
    is the far more important direction -- the distinct values that
    :func:`linkkit.fate.record_fate` reads as ``unknown``, most common first.
    A death word appearing in that table is a defect; ``nepoznato`` appearing
    there is the vocabulary working correctly.  Telling those two apart is a
    reading, so this function does not attempt it and prints the table instead.
    """
    seen: Counter = Counter()
    unclassified: Counter = Counter()
    values_by_source: Dict[str, Set[str]] = {}
    for source, records in records_by_source.items():
        folded: Set[str] = set()
        for rec in records:
            unknown = fate_module.record_fate(rec) == fate_module.UNKNOWN
            for field in ("fate", "circumstances"):
                text = fate_module.fold(rec.get(field)).strip()
                if not text:
                    continue
                folded.add(text)
                if unknown:
                    unclassified[(source, text)] += 1
        values_by_source[source] = folded
        for text in folded:
            for _kind, attr, whole in FATE_VOCABULARIES:
                for marker in getattr(fate_module, attr):
                    if marker == text if whole else marker in text:
                        seen[(attr, marker)] += 1

    reach: Dict[str, object] = {}
    for kind, attr, _whole in FATE_VOCABULARIES:
        markers = getattr(fate_module, attr)
        unreached = [m for m in markers if not seen[(attr, m)]]
        reach[kind] = {
            "markers": len(markers),
            "reached": len(markers) - len(unreached),
            "unreached": unreached,
        }
    return {
        "by_vocabulary": reach,
        "distinct_values": sum(len(v) for v in values_by_source.values()),
        # Capped, because the point of the table is what a reader should look
        # at and a reader will not look at nine hundred rows.  The cap is on
        # the *printed* table only; the counts above are over everything.
        "unclassified_top": [
            {"source": source, "value": value, "records": count}
            for (source, value), count in unclassified.most_common(40)
        ],
        "unclassified_distinct": len(unclassified),
        "unclassified_records": sum(unclassified.values()),
    }


def one_letter_father_keys(records: Sequence[Record]) -> Dict[str, object]:
    """Records whose father's name folds to a single character, by character.

    Not a defect, which is why this sits beside the coverage table rather than
    among the detectors: an abbreviated patronymic is what a register writes,
    and a marker for a father it does not record is honest bookkeeping.  It is
    measured because it sizes a hazard the comparison rule exists to avoid,
    and because that size is quoted in the paper and was until now computed
    nowhere the reader could reach.

    :mod:`linkkit.keys` compares a value against a record's alternative
    readings by requiring it to stand there as a **whole word**.  Drop that
    requirement -- test as a bare substring instead -- and a one-character
    father's name matches almost any variant text there is, because those
    strings run source sigils, page references, years and names together.  An
    initial *G* would then be "corroborated" by the sigil ``bs-grb=422``.  The
    count below is how many records that would apply to, and it is large
    enough that the whole-word requirement cannot be waved away as fussiness.

    The breakdown by character is what makes the total readable, and the total
    misleads without it.  Two quite different things reduce to one character
    in the 1964 register: a genuine abbreviation, and the register's marker
    ``Nn`` for a father it does not record, which the folding of a doubled
    letter turns into ``n``.  Only the first is an abbreviation and the second
    is much the larger group.  Computing the same breakdown for every source
    also settles whether the second group could ever manufacture an agreement
    at all, since it shows directly whether any other source has a record on
    the far side of an ``n`` for it to agree with.
    """
    by_letter: Counter = Counter()
    for rec in records:
        key = keys.father_key(rec, PRINCIPAL_CONFIG)
        if key and len(key) == 1:
            by_letter[key] += 1
    return {
        "records": sum(by_letter.values()),
        "by_key": dict(sorted(by_letter.items())),
        # Named rather than left to the reader to subtract, because the paper
        # rests a claim on the split and a claim should not depend on
        # arithmetic performed off the page.
        "the_unrecorded_marker_folded": by_letter.get("n", 0),
        "genuine_single_initials": sum(count for key, count in by_letter.items()
                                       if key != "n"),
    }


#: The sources whose records carry an ``extra["apparatus"]``, in table order.
#: Named rather than discovered, for the same reason
#: :data:`FATE_VOCABULARIES` is: if a third source ever starts declaring its
#: evidence, saying so here should be a decision somebody takes.
APPARATUS_SOURCES: Tuple[str, ...] = ("hbl", "zbl")

#: The labels :data:`sources.lexicon._APPARATUS` can put in the field, in the
#: order the table prints them.
APPARATUS_KINDS: Tuple[str, ...] = ("literature", "sources")


def lexicon_apparatus(records_by_source: Dict[str, Sequence[Record]],
                      linked: Dict[str, Set[str]]) -> Dict[str, object]:
    """How often a lexicon entry declares the evidence it was compiled from.

    This is the one measurement in the package that is about the *standing* of
    a source rather than about how cleanly it parsed, and it is here because
    the paper rests an argument on it.

    Eight of the ten sources are lists.  A line in a roster, a row in a
    register, a certificate: each states something about a person and none of
    them says where the statement came from, so a reader who doubts one of
    them has nowhere to go but the compiler's general account of the whole
    list.  The two biographical lexicons are the exception.  Each entry is a
    signed scholarly article that closes with its own apparatus -- ``LIT.:``
    for published literature, ``IZV.:`` for unpublished sources, which in the
    Jewish lexicon are named archival files down to the box.  A doubt about
    one entry can therefore be taken to one archive and settled, per person,
    without touching the rest of the work.

    That is a difference in kind and not in reliability, and this function is
    careful not to claim the second.  A lexicon entry is written decades after
    the event by someone reading documents; a roster line was written at the
    camp by someone who had the person in front of him.  Neither is simply
    better.  What the apparatus buys is *falsifiability at the level of the
    individual record*, which is exactly the property a corroborating source
    needs and exactly the property a list cannot have.

    Two counts are returned for each lexicon and the second is the point.
    The first is over all its entries.  The second is restricted to entries
    that appear in a link, because a general statement about a source is not
    what a reader of a particular match needs: the question is whether *this*
    identification can be followed back, and it is answerable only for the
    entries that were actually matched.  The share can differ between the two
    columns in either direction, and that it is measured rather than assumed
    is the whole reason this runs on every build.

    What it cannot support is a rate.  Both lexicons select for notability, so
    nothing about how many victims are documented follows from how many of
    them have an entry.  The counts here describe the entries, and stop there.
    """
    out: Dict[str, object] = {}
    for source in APPARATUS_SOURCES:
        records = records_by_source.get(source) or ()
        ids = linked.get(source, set())
        counts: Counter = Counter()
        for rec in records:
            extra = rec.get("extra") or {}
            kinds = {k for k in str(extra.get("apparatus") or "").split("; ") if k}
            where = ("entries", "linked") if str(rec["record_id"]) in ids \
                else ("entries",)
            for scope in where:
                counts[(scope, "total")] += 1
                for kind in kinds:
                    counts[(scope, kind)] += 1
                if len(kinds) == len(APPARATUS_KINDS):
                    counts[(scope, "both")] += 1
                if kinds:
                    counts[(scope, "either")] += 1
        out[source] = {
            scope: {kind: counts[(scope, kind)]
                    for kind in ("total",) + APPARATUS_KINDS + ("both", "either")}
            for scope in ("entries", "linked")
        }
    return out


def the_list_against_itself(records: Sequence[Record]) -> Dict[str, Dict[str, int]]:
    """How many list entries the study's own rule would pair with ANOTHER entry
    of the same list, with the list's variant readings and without them.

    Asked by the author on 2026-10-03: would the alternative values the list
    keeps make some of its persons indistinguishable from others?  The rule is
    the principal linkage's, run over the list against itself; a record paired
    with itself is not counted.  Unlike :func:`indistinguishable` this forgives
    blanks exactly as the linkage does, so it is the number a reader of the
    linkage should set beside the twin counts.
    """
    out: Dict[str, Dict[str, int]] = {}
    for label, alt in (("without_variant_readings", False), ("with_variant_readings", True)):
        cfg = PRINCIPAL_CONFIG.but(allow_alternative_father_name=alt,
                                   allow_alternative_birth_year=alt,
                                   allow_alternative_birth_place=alt)
        pairs: Set[Tuple[str, str]] = set()
        for link in link_records(records, records, cfg).links:
            a, b = str(link.left["record_id"]), str(link.right["record_id"])
            if a != b:
                pairs.add((a, b) if a < b else (b, a))
        out[label] = {"pairs": len(pairs),
                      "entries": len({rid for pair in pairs for rid in pair})}
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = runner.parser(__doc__).parse_args(argv)
    run = runner.Run("dq_audit", args)

    linked = linked_record_ids(run.paths)
    run.log(f"dq_audit: {sum(len(v) for v in linked.values()):,} linked record ids")

    rows: Dict[str, Dict[str, object]] = {}
    totals: Counter = Counter()
    exposed: Counter = Counter()
    for name in corpus_module.ALL_SOURCES:
        run.log(f"dq_audit: {name}")
        rows[name] = _audit_source(run.corpus.get(name), linked.get(name, set()))
        for detector, _label, _fn in DETECTORS:
            totals[detector] += rows[name][detector]["records"]
            exposed[detector] += rows[name][detector]["inside a link"]

    run.stats["sources"] = rows
    run.stats["all_sources_together"] = {
        detector: {"records": totals[detector],
                   "inside a link": exposed[detector]}
        for detector, _label, _fn in DETECTORS
    }
    # The window one of the five detectors tests against, stated rather than
    # left implicit in the detector's name.  A column headed "birth year out of
    # range" is unreadable without it: the reader has no way to tell whether a
    # source's count is large because the parse is bad or because the range is
    # narrow.  It is imported from :mod:`analysis.age_heaping` and stated here
    # because it is this report's criterion while it is that one's subject, and
    # a paper quoting the boundary in a sentence about defects should be able
    # to find it in the defect audit's own output rather than by knowing which
    # other analysis happens to define it.
    run.stats["birth_year_window"] = {"first": WINDOW[0], "last": WINDOW[1]}
    run.stats["the_jasenovac_list_against_itself"] = the_list_against_itself(run.corpus.jms())
    run.stats["lexicon_parse_tallies"] = run.corpus.tallies
    run.stats["lexicon_apparatus"] = lexicon_apparatus(
        {name: run.corpus.get(name) for name in APPARATUS_SOURCES}, linked)
    run.stats["fate_vocabulary_reach"] = fate_vocabulary_reach(
        {name: run.corpus.get(name) for name in corpus_module.ALL_SOURCES})

    _write_report(run, rows, totals, exposed)
    return run.write()


def _write_report(run, rows, totals, exposed):
    """The human-readable half.  Kept apart so ``main`` stays readable."""
    report = run.report

    report.paragraph(
        "Ten sources, read out of scanned books, web pages, a spreadsheet "
        "and a fixed-width text file. This report sizes what came out wrong "
        "and says, for each kind of defect, how many of the affected records "
        "are actually inside a link. Nothing here is repaired: every count in "
        "the package is computed from the sources as parsed, and this is how "
        "a reader finds out what that costs.")

    report.heading("what each source states at all")
    report.paragraph(
        "Before the defects, the coverage. A field a source never fills "
        "cannot corroborate a link, and most of the differences between the "
        "linkages reported elsewhere in the package are visible in this table "
        "first. An empty column is not a fault: the Auschwitz certificates "
        "record no father's name, and the biographical lexicons record no "
        "fate, because neither document was ever meant to.")
    report.blank()
    report.table(
        ["field"] + list(corpus_module.ALL_SOURCES),
        [[field] + [rows[name]["field_coverage"][field]
                    for name in corpus_module.ALL_SOURCES]
         for field in COVERAGE_FIELDS])
    report.blank()
    report.table(
        ["records"] + list(corpus_module.ALL_SOURCES),
        [["total"] + [sum(1 for _ in run.corpus.get(name))
                      for name in corpus_module.ALL_SOURCES]])

    report.heading("father's names that fold to a single character")
    report.paragraph(
        "Not a defect. An abbreviated patronymic is what a register writes, "
        "and a marker for a father it does not record is honest bookkeeping. "
        "It is counted because it sizes a hazard the comparison rule is built "
        "to avoid. A value is accepted against a record's alternative "
        "readings only if it stands there as a whole word; tested as a bare "
        "substring instead, a one-character father's name would match almost "
        "any variant text, since those strings run sigils, page references "
        "and years together. An initial G would be 'corroborated' by the "
        "sigil bs-grb=422. The first column is how many records that would "
        "apply to.")
    report.paragraph(
        "The split matters more than the total. In the 1964 register two "
        "different things fold to one character: a genuine abbreviation, and "
        "the marker Nn for a father the register does not record, which the "
        "folding of a doubled letter reduces to n. Only the first is an "
        "abbreviation, and the second is much the larger group. The n column "
        "read across the sources also answers whether that larger group could "
        "manufacture an agreement anywhere: it can only do so where some "
        "other source has a record on the far side of it.")
    report.blank()
    report.table(
        ["source", "fold to one character", "the marker n", "real initials"],
        [[name,
          rows[name]["one_letter_father_keys"]["records"],
          rows[name]["one_letter_father_keys"]["the_unrecorded_marker_folded"],
          rows[name]["one_letter_father_keys"]["genuine_single_initials"]]
         for name in corpus_module.ALL_SOURCES])
    report.blank()
    for name in corpus_module.ALL_SOURCES:
        by_key = rows[name]["one_letter_father_keys"]["by_key"]
        if by_key:
            report.kv(name, ", ".join(f"{k}={v:,}" for k, v in by_key.items()))

    report.heading("defects, and how many of them are inside a link")
    report.paragraph(
        "Each pair of columns is one defect: how many records carry it, and "
        "how many of those appear in a link in some pair file of this build. "
        "The second number of each pair is the one that can move a published "
        "figure. The first is a fact about the parse.")
    report.paragraph(
        f"'Birth year out of range' means outside {WINDOW[0]}--{WINDOW[1]}, "
        "which is the window this package works in and is stated here because "
        "the column cannot be read without it: a large count may mean a bad "
        "parse or a narrow range, and only the boundary tells the two apart.")
    report.blank()
    report.table(
        ["source"] + [part for _name, label, _fn in DETECTORS
                      for part in (label, "in a link")],
        [[name] + [rows[name][detector][which]
                   for detector, _label, _fn in DETECTORS
                   for which in ("records", "inside a link")]
         for name in corpus_module.ALL_SOURCES])
    report.blank()
    report.table(
        ["all sources together"] + [part for _n, label, _f in DETECTORS
                                    for part in (label, "in a link")],
        [[""] + [value for detector, _label, _fn in DETECTORS
                 for value in (totals[detector], exposed[detector])]])

    # Two of the five columns count things that are not parse failures at all,
    # and a reader who took every number above for damage would draw the wrong
    # conclusion about two of the sources.  The counts are quoted from ``rows``
    # rather than written out, so this paragraph cannot come to disagree with
    # the table it explains.
    lexicon_out_of_range = sum(
        rows[name]["birth_year_out_of_range"]["records"] for name in ("hbl", "zbl"))
    report.paragraph(
        "Two of these columns need reading against the source rather than as "
        "damage. Most of the digits in names are not misreadings: in the 1964 "
        "register the compilers themselves used a trailing digit to tell two "
        "people of one household apart, so that two children both called Anka "
        "were written Anka1 and Anka2. It still costs the record its match, "
        "because the folded name carries the digit, which is why it is "
        f"counted -- but it is not an error in the register. And {lexicon_out_of_range:,} "
        "of the birth years out of range belong to the two biographical "
        "lexicons, which cover Croatian and Jewish public life from the "
        "eighteenth century onwards. A lexicon entry for someone born in the "
        "1770s is the lexicon working correctly; it is out of range only for "
        "a study of the camps.")

    for detector, label, _fn in DETECTORS:
        if not totals[detector]:
            continue
        report.blank()
        report.line(f"{label} -- examples, at most five per source:")
        for name in corpus_module.ALL_SOURCES:
            for example in rows[name][detector]["examples"]:
                report.line(f"    {name}: {example}")

    report.heading("records the matcher cannot tell apart")
    report.paragraph(
        "Two records of one source that fold to the same name, the same "
        "father, the same birth year and the same birth place are "
        "indistinguishable to any method built on those fields. Counted here "
        "only among records stating at least two of the three corroborating "
        "fields, because a name and three blanks is not a duplicate, only a "
        "record the source says little about.")
    report.blank()
    report.table(
        ["source", "records with a twin", "groups of them"],
        [[name, rows[name]["indistinguishable"]["records_with_a_twin"],
          rows[name]["indistinguishable"]["groups"]]
         for name in corpus_module.ALL_SOURCES])
    report.paragraph(
        "These are not necessarily errors. Two brothers of the same name born "
        "in the same year in the same village is a thing that happened, and "
        "so is the same person entered twice by two different informants. The "
        "sources do not say which, and neither does this report. What the "
        "count means for the study is narrower and certain: a record in the "
        "other list that matches one member of a group matches every member "
        "equally, and nothing the two sources share can break the tie. Any "
        "statement about a one-to-one correspondence between two lists should "
        "be read with this table beside it.")

    if run.stats["lexicon_parse_tallies"]:
        report.heading("what the lexicon parse did not reach")
        report.paragraph(
            "The two biographical lexicons are parsed from page text rather "
            "than loaded from a file, so they are the only sources with a "
            "parse tally of their own. A page that yielded no headword is an "
            "entry the study does not have; a page that yielded no dates is "
            "an entry it has but cannot corroborate a link with.")
        report.blank()
        report.table(
            ["lexicon", "pages", "parsed", "no headword", "no dates"],
            [[name, tally.get("pages"), tally.get("parsed"),
              tally.get("no_headword"), tally.get("no_dates")]
             for name, tally in sorted(run.stats["lexicon_parse_tallies"].items())])

    _write_apparatus(report, run.stats["lexicon_apparatus"])

    reach = run.stats["fate_vocabulary_reach"]
    report.heading("the fate vocabulary, against the corpus")
    report.paragraph(
        "Every statement this package makes about whether a source says a "
        "person died rests on six hand-written lists in linkkit/fate.py, five "
        "of substrings and one of whole values. This section is those lists "
        "measured against the "
        "sources rather than asserted beside them. A marker no value contains "
        "does no harm, but it is a claim about these ten sources that the "
        "sources do not support, and a published list should not carry words "
        "that were never needed without saying so.")
    report.blank()
    report.table(
        ["vocabulary", "markers", "reached by a value", "reached by none"],
        [[kind, reach["by_vocabulary"][kind]["markers"],
          reach["by_vocabulary"][kind]["reached"],
          ", ".join(reach["by_vocabulary"][kind]["unreached"]) or "--"]
         for kind, _attr, _whole in FATE_VOCABULARIES])
    report.paragraph(
        f"The other direction is the one that can cost a number. Across the "
        f"ten sources the two fate fields carry "
        f"{reach['distinct_values']:,} distinct folded values in all, of "
        f"which {reach['unclassified_distinct']:,} are read as saying nothing "
        f"about survival, covering {reach['unclassified_records']:,} records. "
        f"Most of those are a source stating that it does not know, which is "
        f"the vocabulary working as intended. A value stating a death in "
        f"words would be a defect, and the only way to find one is to read "
        f"the list. The forty commonest are printed below so that it can be "
        f"read; three such defects have been found this way, and each of them "
        f"had been counting a stated death as a silence.")
    report.blank()
    report.table(
        ["source", "value read as saying nothing", "records"],
        [[row["source"], row["value"], row["records"]]
         for row in reach["unclassified_top"]])

    report.paragraph(
        "One reading of this report should be resisted. A source with more "
        "defects in it is not a worse source, and it is certainly not a less "
        "honest one. The register is the largest of the ten by an order of "
        "magnitude and was transcribed from typescript; the rosters were read "
        "out of photographs of wartime paper, some of it recorded in the "
        "archive's own description as badly damaged. The defect counts track "
        "how hard each source was to read, and the reader who wants to know "
        "which sources are worth trusting should look at what they say and "
        "who compiled them, not at this table.")


def _write_apparatus(report, stats):
    """The lexicon-apparatus section.  See :func:`lexicon_apparatus` for why."""
    report.heading("the two lexicons, and the evidence they declare")
    report.paragraph(
        "Eight of the ten sources are lists, and a list does not say where "
        "it got any one of its lines. The two biographical lexicons are not "
        "lists. Each entry is a signed article that ends with its own "
        "apparatus: LIT.: for the published literature it rests on, IZV.: "
        "for the unpublished sources, which in the Jewish lexicon are named "
        "archival files down to the box. That is not a claim that a lexicon "
        "is more reliable than a wartime roster -- the roster was written at "
        "the camp and the entry decades later -- but it is a claim that a "
        "doubt about one lexicon entry can be taken to one archive and "
        "settled, and a doubt about one roster line cannot. For a source "
        "whose job in this study is to corroborate somebody else's "
        "identification, that property is the one that matters.")
    report.blank()
    rows = []
    for source in APPARATUS_SOURCES:
        for scope, label in (("entries", "all entries"),
                             ("linked", "entries inside a link")):
            counts = stats[source][scope]
            total = counts["total"]
            rows.append(
                [source, label, total]
                + [_share(counts[kind], total)
                   for kind in APPARATUS_KINDS + ("both", "either")])
    report.table(
        ["lexicon", "counted over", "entries", "cites literature",
         "names sources", "both", "either"], rows)
    report.paragraph(
        "The second row for each lexicon is the one to read. A statement "
        "about a source as a whole is not what a reader of a particular "
        "match needs; the question is whether that identification can be "
        "followed back to a document, and it is answerable only for the "
        "entries that were actually matched. Nothing about how many victims "
        "are documented follows from any of these figures, because both "
        "lexicons select for notability. They describe the entries and stop "
        "there.")


def _share(count: int, total: int) -> str:
    """``n (p%)``, or just ``n`` when there is nothing to take a share of."""
    if not total:
        return f"{count:,}"
    return f"{count:,} ({100.0 * count / total:.2f}%)"


if __name__ == "__main__":
    raise SystemExit(main())
