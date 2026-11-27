# -*- coding: utf-8 -*-
"""Which links depend on a rewrite or on an alternative reading.

    python3 -m analysis.match_provenance -v

A link between two records is only as good as the reason it was made.  Most of
the links in this study rest on strings that agree once case and diacritics are
set aside, which is a weak assumption and a visible one.  A minority rest on
something stronger-looking but more contestable: an editorial judgment,
recorded in the code or in the source, that two different strings denote the
same thing.  This script counts and enumerates that minority, so that a reader
can subtract it without having to read the matcher.

Three kinds of dependence are audited
-------------------------------------
**A synonym rewrite.**  :data:`linkkit.namenorm.SYNONYM_PAIRS` is a reviewed
table of 155 name-variant equations -- ``jakob`` = ``jakov``, ``schwarz`` =
``svarc``, ``alcalay`` = ``alkalaj``.  Each was read off records that other
evidence already identified as one person, but each is still a judgment, and a
link whose names agree *only* through the table stands or falls with the entry
that joined them.  The audit reports every such link and, more usefully, counts
which entries are doing the work: an entry responsible for one link is one that
can be inspected by hand, and an entry responsible for thousands is a load-
bearing assumption of the study.

Five of the 155 do not equate anything, because the table is a chain and is
ordered alphabetically rather than by specificity.  They are reported and not
repaired, for the reason :func:`inert_synonym_pairs` gives.

The reason this is audited at all is a concrete one.  In an earlier study of
the same two lists, a single disputed case turned out to hang entirely on one
table entry, which was subsequently removed.  Nobody could have known that
without reading the matcher.  Now it is in a report.

**An alternative reading.**  The Jasenovac list preserves the disagreements
between its own sources -- ``ĐEMAL,1917,UBIJEN; ... 1917=471`` -- and the
matcher may satisfy a comparison with a value that appears only there
(:attr:`analysis.pairs.PairRow.via_alternative`).  Such a link agreed, but with
a reading the compilers had already marked as contested.

**A conflict-marked field.**  Separately from whether the matcher *used* an
alternative reading, the Jasenovac list may have flagged the field with an
asterisk (``extra["conflict_marked"]``).  A link can rest on a field the source
itself is unsure of without the matcher ever consulting the alternatives, and
that case is invisible in ``via_alternative``, so it is counted here too.

What the report is for
----------------------
Subtraction.  Every table in the paper can be recomputed without the pairs
listed here, and a reader who thinks the synonym table too permissive, or the
alternative readings inadmissible, is given the numbers to do it with.  The
script makes no claim that any of these links is wrong; a rewrite that was
right is still a rewrite, and the point is that the reader can see it.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Dict, List, Optional, Sequence, Tuple

from linkkit import keys, namenorm, records

from analysis import corpus as corpus_module
from analysis import pairs as pairs_module
from analysis import runner
from analysis.aggregate import PLACE_HEADINGS, PLACE_ORDER, place_relation
from analysis import link_all
from analysis.link_all import PRINCIPAL_CONFIG

Record = Dict[str, object]

#: Word characters only: the name fields carry commas, brackets and the
#: occasional stray digit, none of which take part in a synonym rewrite.
_TOKEN = re.compile(r"[^\W\d_]+", re.UNICODE)

#: How many rows of each enumerated list the report prints.  The full lists are
#: in the stats file; these are the tables meant to be read.
TOP_ROWS = 30


def _folded_name(rec: Record, use_synonyms: bool) -> str:
    """The record's name as the linkage compared it, with or without the table.

    Mirrors :func:`linkkit.keys.name_key`, including the sorting of name parts,
    so that the only difference between the two calls is the one being audited.

    It cannot simply call that function, because the whole point is to run the
    fold with the synonym table switched off and ``name_key`` has no way to ask
    for that.  What it can do is take the same decision the same way: the fold
    is skipped entirely when the configuration says not to prepare names, which
    is what ``name_key`` does through :func:`linkkit.keys.name_preparer`.  The
    audit is then vacuous rather than wrong -- with no fold there is no synonym
    table to depend on -- where writing ``prepare_name`` unconditionally would
    have quietly audited a fold the linkage never performed.
    """
    value = records.full_name(rec)
    if PRINCIPAL_CONFIG.prepare_names:
        value = namenorm.prepare_name(value, use_synonyms=use_synonyms)
    if PRINCIPAL_CONFIG.sort_name_parts:
        value = namenorm.sorted_parts(value)
    return keys.block_token(value)


def synonym_dependent(left: Record, right: Record) -> bool:
    """True when the two names agree only because of the synonym table."""
    return (_folded_name(left, True) == _folded_name(right, True)
            and _folded_name(left, False) != _folded_name(right, False))


def responsible_tokens(left: Record, right: Record) -> Tuple[Tuple[str, str], ...]:
    """The token pairs a synonym rewrite joined, as the sources printed them.

    An approximation, and deliberately a generous one: the table is applied as
    substring rewrites over the whole name, so a token-by-token re-test can in
    principle name a pair that was not the one that mattered.  It is accurate
    for this corpus, where the entries are whole given names and surnames, and
    an over-generous audit errs in the direction of showing the reader more
    than strictly depends on the table rather than less.
    """
    hits: List[Tuple[str, str]] = []
    left_tokens = _TOKEN.findall(records.full_name(left))
    right_tokens = _TOKEN.findall(records.full_name(right))
    for a in left_tokens:
        for b in right_tokens:
            if (namenorm.prepare_name(a) == namenorm.prepare_name(b)
                    and namenorm.prepare_name(a, use_synonyms=False)
                    != namenorm.prepare_name(b, use_synonyms=False)):
                hits.append((a.lower(), b.lower()))
    return tuple(sorted(set(hits)))


def conflict_marked(rec: Record) -> Tuple[str, ...]:
    """The fields this record's own source flagged as contested."""
    marked = rec.get("extra", {})
    if not isinstance(marked, dict):
        return ()
    return tuple(marked.get("conflict_marked", ()) or ())


def _audit(run: runner.Run, left_source: str, right_source: str,
           detailed: bool) -> Dict[str, object]:
    """Count the three dependences over one linkage.

    ``detailed`` adds the per-pair enumeration and the place cross-tabulation,
    and is set only for the principal linkage: for the sixteen cross-reference
    linkages the counts are what matter, and enumerating them all would produce
    a report nobody reads.
    """
    left = run.corpus.get(left_source)
    right = run.corpus.get(right_source)
    pairset = pairs_module.load(run.paths, left_source, right_source)

    total = 0
    synonym = 0
    alternative = 0
    marked_field = 0
    relaxed = 0
    tokens: Counter = Counter()
    by_place: Counter = Counter()
    listed: List[Dict[str, object]] = []

    for left_rec, right_rec, row in pairset.resolve(left, right):
        total += 1
        is_synonym = synonym_dependent(left_rec, right_rec)
        marked = conflict_marked(left_rec) or conflict_marked(right_rec)
        if is_synonym:
            synonym += 1
            for pair in responsible_tokens(left_rec, right_rec):
                tokens[" ~ ".join(pair)] += 1
        if row.via_alternative:
            alternative += 1
        if marked:
            marked_field += 1
        if row.relaxed:
            relaxed += 1
        if detailed and is_synonym:
            by_place[place_relation(right_rec)] += 1
            listed.append({
                "left": str(left_rec["record_id"]),
                "right": str(right_rec["record_id"]),
                "left_name": str(left_rec.get("name_full", "")),
                "right_name": str(right_rec.get("name_full", "")),
                "tokens": [" ~ ".join(p)
                           for p in responsible_tokens(left_rec, right_rec)],
                "the_register_says": PLACE_HEADINGS[place_relation(right_rec)],
            })

    run.log(f"{left_source}__{right_source}: {total:,} links, "
            f"{synonym:,} synonym-dependent, {alternative:,} via an "
            f"alternative reading, {marked_field:,} on a marked field")
    out: Dict[str, object] = {
        "links": total,
        "name_agrees_only_through_the_synonym_table": synonym,
        "pct_synonym_dependent": runner.pct(synonym, total, 2),
        "formed_through_an_alternative_reading": alternative,
        "pct_via_an_alternative_reading": runner.pct(alternative, total, 2),
        "a_field_the_source_marks_as_contested": marked_field,
        "from_the_relaxed_pass": relaxed,
        "rewrites_responsible": dict(tokens.most_common()),
    }
    if detailed:
        out["synonym_dependent_by_place_relation"] = {
            name: by_place.get(name, 0) for name in PLACE_ORDER}
        out["synonym_dependent_links"] = sorted(
            listed, key=lambda d: (d["left"], d["right"]))
    return out


def inert_synonym_pairs() -> List[Dict[str, str]]:
    """Entries of the synonym table that do not deliver their own equation.

    The table is applied as an ordered chain of substring rewrites, and it is
    ordered alphabetically by the string being replaced.  Those two facts do
    not sit well together.  A rewrite is applied once and its output is never
    offered to the entries above it, and a source string that is an extension
    of an earlier source string never sees its own entry at all, because the
    earlier one has already consumed its prefix.  So an entry can be in the
    table, be read and approved by whoever compiled it, and equate nothing:

    ``elias``   is preceded by ``elia -> ilija``, so it folds to ``ilias``
                where ``ilija`` folds to ``ilia``;
    ``eliash``  the same;
    ``avramovicj`` is preceded by ``avramovic -> abramovic``, so the trailing
                ``j`` survives into ``abramovici``;
    ``awinon``  rewrites to ``abinon``, which is itself a source string
                earlier in the table and is therefore never reconsidered;
    ``heinrih`` rewrites to ``heinrich``, one line after ``heinrich`` has
                already been rewritten to ``henrik``.

    All five are real misses and none is a redundant line.  That is worth
    saying because the first reading of this list was the opposite one -- that
    an entry consumed by an earlier rewrite must have been carried to the same
    place by it -- and the outputs say otherwise.  ``elia -> ilija`` does fire
    on ``elias``, and leaves ``ilijas``, which the orthographic pass takes to
    ``ilias`` while ``ilija`` itself goes to ``ilia``: the trailing letter
    survives both passes.  ``heinrih`` is not rescued by its sibling
    ``hajnrih``, which reaches ``henrik`` only because it has an entry of its
    own.  A record spelled Elias is therefore not brought to Ilija, and one
    spelled Heinrih is not brought to Henrik.  The cost is links not made, which
    is invisible in a report of links that were.

    None of this is repaired here, and the reason is in the module docstring
    of :mod:`linkkit.namenorm`: the table and the rules are reproduced
    unchanged from the matcher used for the earlier study of these same two
    lists, so that figures computed with this package stay comparable with the
    ones published there.  Reordering the table, or applying it to a fixed
    point, would fold five more spellings together and move the linkage; it
    would also break the one property the table was copied verbatim to keep.
    The choice taken is the one this package takes everywhere else, which is to
    measure the thing and print it rather than mend it quietly.

    What the reader needs from this function is therefore a correction to a
    number, not a repair: the table has 155 entries and 152 of them equate
    what they say they equate (150 until 2026-09-28; see linkkit.namenorm).  A
    count of 155 offered as the size of the reviewed vocabulary would be three
    too generous.
    """
    out: List[Dict[str, str]] = []
    for source, target in namenorm.SYNONYM_PAIRS:
        folded_source = namenorm.prepare_name(source)
        folded_target = namenorm.prepare_name(target)
        if folded_source != folded_target:
            out.append({"from": source, "to": target,
                        "from_folds_to": folded_source,
                        "to_folds_to": folded_target})
    return out


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = runner.parser(__doc__).parse_args(argv)
    run = runner.Run("match_provenance", args)

    principal = _audit(run, "jms", "mg64", detailed=True)
    crossref: Dict[str, Dict[str, object]] = {}
    for source in corpus_module.CROSSREF_SOURCES:
        for other in corpus_module.PRINCIPAL_SOURCES:
            # Keyed and loaded by the linkage's real orientation, not by the
            # order the two names happen to be written in this loop: one of the
            # sixteen puts the cross-reference source on the right.  Every
            # count in :func:`_audit` is symmetric in the two sides, so only
            # the key and the file it opens have to follow.
            left, right = link_all.crossref_pair(source, other)
            crossref[f"{left}__{right}"] = _audit(run, left, right,
                                                  detailed=False)

    run.stats["principal_linkage"] = principal
    run.stats["cross_reference_linkages"] = crossref
    run.stats["synonym_table_entries"] = len(namenorm.SYNONYM_PAIRS)
    run.stats["synonym_table_entries_that_do_not_fire"] = inert_synonym_pairs()
    # the count the manuscript quotes, stored rather than subtracted in prose
    run.stats["synonym_table_entries_that_fire"] = (
        len(namenorm.SYNONYM_PAIRS)
        - len(run.stats["synonym_table_entries_that_do_not_fire"]))
    # the forms the Jasenovac list's own variant readings equate (approved by
    # the author 2026-09-28; jrl/name_equivalences_review.md), for names and
    # for fathers only
    run.stats["forms_the_list_equates"] = len(namenorm.FORMS_THE_LIST_EQUATES)
    run.stats["father_forms_the_list_equates"] = len(
        namenorm.FATHER_FORMS_THE_LIST_EQUATES)

    _write_report(run, principal, crossref)
    return run.write()


def _write_report(run, principal, crossref):
    """The human-readable half.  Kept apart so ``main`` stays readable."""
    report = run.report

    report.paragraph(
        "Every link in this study rests on two strings the matcher judged to "
        "agree. This report separates out the links where that judgment "
        "needed help: a name-variant rewrite from the code's own table, a "
        "value the source records only among its alternative readings, or a "
        "field the source itself marks as contested. None of these makes a "
        "link wrong. They are the links a reader may wish to set aside, and "
        "the report exists so that setting them aside is possible.")

    report.heading("the principal linkage")
    report.kv("links", principal["links"])
    report.kv("name agrees only through the synonym table",
              principal["name_agrees_only_through_the_synonym_table"],
              f"{principal['pct_synonym_dependent']}%")
    report.kv("formed through an alternative reading",
              principal["formed_through_an_alternative_reading"],
              f"{principal['pct_via_an_alternative_reading']}%")
    report.kv("rests on a field the source marks as contested",
              principal["a_field_the_source_marks_as_contested"])
    report.kv("formed in the relaxed second pass",
              principal["from_the_relaxed_pass"])
    report.paragraph(
        "The three are not exclusive and are not meant to be added together. "
        "A link can be synonym-dependent and also rest on a contested birth "
        "year; the second and third lines in particular overlap heavily, "
        "because a source that marks a field is often the same source whose "
        "alternative reading the matcher then used.")

    report.blank()
    report.line("synonym-dependent links, by what the register says about the "
                "place:")
    report.table(
        ["the register", "links"],
        [[PLACE_HEADINGS[name],
          principal["synonym_dependent_by_place_relation"][name]]
         for name in PLACE_ORDER])
    report.paragraph(
        "The middle row is the one that matters for the paper. A link that "
        "exists only because of a rewrite, and that then produces a "
        "difference between the two lists, is a difference the reader is "
        "entitled to discount, and the number above is how many there are.")

    report.heading("which entries in the table are doing the work")
    report.paragraph(
        f"The synonym table has {run.stats['synonym_table_entries']} entries. "
        "Below are the token pairs that actually joined a link in the "
        "principal linkage, most frequent first, printed as the two sources "
        "printed them. An entry near the top is a load-bearing assumption of "
        "this study; an entry that appears once can simply be checked.")
    report.blank()
    rewrites = principal["rewrites_responsible"]
    report.table(["links", "the two forms"],
                 [[count, pair] for pair, count in list(rewrites.items())[:TOP_ROWS]])
    if len(rewrites) > TOP_ROWS:
        report.blank()
        report.kv("distinct rewrites used", len(rewrites),
                  f"{TOP_ROWS} shown; all of them are in the stats file")

    inert = run.stats["synonym_table_entries_that_do_not_fire"]
    if inert:
        report.blank()
        report.paragraph(
            f"{len(inert)} of those {run.stats['synonym_table_entries']} "
            f"entries do not in fact equate the two forms they name, so the "
            f"reviewed vocabulary is "
            f"{run.stats['synonym_table_entries'] - len(inert)} equations and "
            f"not {run.stats['synonym_table_entries']}. The table is applied "
            f"as an ordered chain of substring rewrites and is ordered "
            f"alphabetically, so an entry whose left-hand form extends an "
            f"earlier one, or whose right-hand form is itself rewritten "
            f"higher up, never gets to act. They are left exactly as they are: "
            f"the table is reproduced unchanged from the matcher used for the "
            f"earlier study of these two lists so that the figures stay "
            f"comparable with the ones published there, and repairing it here "
            f"would fold {len(inert)} more spellings together and move the "
            f"linkage. What is corrected is the count, which is what a reader "
            f"would otherwise take from the line above.")
        report.paragraph(
            "None of them is merely redundant. Each names a pair of spellings "
            "that somebody reviewing these records wrote down as one person's "
            "name, and that this package's folding does not treat as one: a "
            "record spelled Elias is not brought to Ilija, and one spelled "
            "Heinrih is not brought to Henrik although Hajnrih is. The cost "
            "is links not made rather than links made wrongly, which is the "
            "harder of the two to notice and the reason the table is printed "
            "here in full rather than counted.")
        report.blank()
        report.table(
            ["the entry says", "it actually folds to"],
            [[f"{row['from']} = {row['to']}",
              f"{row['from_folds_to']} vs {row['to_folds_to']}"]
             for row in inert])

    report.heading("the cross-reference linkages")
    report.paragraph(
        "The same three counts for each linkage between an independent source "
        "and a principal list. These are the linkages that make the "
        "verifiability measurement possible, so a check that turns out to "
        "depend on a rewrite is worth knowing about before it is quoted.")
    report.blank()
    report.table(
        ["linkage", "links", "synonym", "%", "via alt", "marked field"],
        [[name, row["links"],
          row["name_agrees_only_through_the_synonym_table"],
          row["pct_synonym_dependent"],
          row["formed_through_an_alternative_reading"],
          row["a_field_the_source_marks_as_contested"]]
         for name, row in crossref.items()])

    report.heading("the enumeration")
    listed = principal["synonym_dependent_links"]
    report.paragraph(
        f"The stats file lists all {len(listed):,} synonym-dependent links of "
        "the principal linkage individually, with both names as printed, the "
        "rewrite that joined them and what the register says about the place. "
        "That list is the machine-readable form of this report and is what a "
        "reader recomputing a table without these links would work from.")


if __name__ == "__main__":
    raise SystemExit(main())
