# -*- coding: utf-8 -*-
"""What the fifteen sources are, how big they are, and what they actually state.

This is the paper's first table, and it is first for a reason.  Almost every
difference between the linkage results reported later is already visible here:
a source that never records a father's name cannot corroborate a link through
one, and a source that records no fate cannot disagree with another about how
somebody died.  A reader who has this table does not have to take the later
numbers on trust to see why they differ.

Three things are reported for each source and they answer different questions.

**What it is.**  A wartime document, a post-war compilation, or a reference
work.  This is not a ranking.  It is the distinction that decides what a link
to that source can be used for: only the Miletić rosters are contemporaneous
with the events, so only they can confirm that a person named in a post-war
list was named in a document written at the time.  The rest are scholarship --
careful, independent of the two principal lists, and written afterward.

**How much of it is filled in.**  Coverage per field, as a percentage of the
source's records.  An empty column is usually not a defect: the Auschwitz death
certificates record no father's name and the two biographical lexicons record
no fate, because neither document was ever meant to.

**How much of it is in a link.**  The number of that source's records appearing
in at least one linked pair, and what share of the source that is.  Read it
next to the coverage columns rather than on its own: a source with a low share
may be one the linkage failed on, or one that mostly names people who are not
in either principal list, and this table cannot tell those apart.  What it can
do is stop the two being confused.

Outputs
-------
The usual ``inventory_table_stats.json`` and ``inventory_table_report.txt``,
plus a LaTeX fragment the manuscript ``\\input``s.  The fragment is written into
the paper directory rather than into the build, and that is deliberate: it
holds nothing but aggregate counts, no personal data of any kind, and a
reviewer with the manuscript but without a build must be able to compile it.
``--tex`` moves it; ``--no-tex`` skips it.
"""

from __future__ import annotations

import os
from typing import Dict, List, Optional, Sequence, Tuple

from linkkit import campplace, tables, unknown

from analysis import corpus as corpus_module
from analysis import dq_audit
from analysis import pairs as pairs_module
from analysis import runner
from analysis.paths import CODE_ROOT

Record = Dict[str, object]

#: Where the LaTeX fragment goes unless ``--tex`` says otherwise: beside the
#: manuscript, not under the build root.  See the module docstring.
DEFAULT_TEX = os.path.normpath(
    os.path.join(CODE_ROOT, "..", "paper", "generated", "inventory_table.tex"))

#: What kind of thing each source is.  The distinction between the values is
#: load-bearing: see the module docstring.
KIND: Dict[str, str] = {
    "jms": "post-war list",
    "mg64": "post-war register",
    "miletic": "wartime documents",
    "romano": "post-war scholarship",
    "cendo": "community register",
    "pizzuti": "wartime files, post-war edition",
    "auschwitz": "wartime certificates",
    "hbl": "reference work",
    "zbl": "reference work",
    "znaci": "post-war rosters",
    "tulekovic": "post-war memorial book",
    "lukic": "post-war memorial book",
    "dizdarevic": "post-war memorial book",
    "baic": "post-war memorial book",
    "miljkovic": "post-war memorial book",
}

#: The form each source was in when this study received it.  Recorded because
#: it is what decides how far :mod:`analysis.validate_parse` can check the
#: parse: a source delivered as a table can only be checked against that table,
#: whereas a source read off a page can be checked against the page.
DELIVERY: Dict[str, str] = {
    "jms": "web pages, one per person",
    "mg64": "born-digital PDF volumes, read into a fixed-width text file",
    "miletic": "scanned typescript, OCR",
    "romano": "scanned book, OCR",
    "cendo": "born-digital PDF",
    "pizzuti": "web database",
    "auschwitz": "spreadsheet",
    "hbl": "web pages",
    "zbl": "web pages",
    "znaci": "scanned books, OCR",
    "tulekovic": "scanned book, OCR (Cyrillic)",
    "lukic": "web pages (znaci.org's HTML edition)",
    "dizdarevic": "scanned book, OCR",
    "baic": "scanned book, OCR",
    "miljkovic": "PDF with a text layer (OCR)",
}

#: The fields whose coverage the table reports, with the short heading each
#: gets in the LaTeX version.  Deliberately not every field in the schema:
#: these are the ones a link can be corroborated or contradicted by, which is
#: what makes the table worth printing next to the linkage results.
COVERED: Tuple[Tuple[str, str], ...] = (
    ("father_name", "Fath."),
    ("birth_year", "BY"),
    ("birth_place", "BP"),
    ("death_year", "DY"),
    ("death_place", "DP"),
    ("fate", "Fate"),
)


def named(rec: Record) -> bool:
    """Whether the record names somebody at all.

    A record with no name is still a record -- the CENDO register has some --
    but it cannot enter a linkage, so the table reports the named count in its
    own column, beside the total.

    It is reported beside the total and not substituted for it.  Every
    percentage in the table, coverage and reach alike, is over all records of
    the source, which is the denominator a reader assumes when a row says how
    many records a source has.  Dividing reach by the named count instead would
    flatter the linkage by dropping records it could never have matched, and
    would silently use a different denominator from the coverage columns
    immediately to its right.  The named column is what lets a reader redo the
    division the other way if they want it.

    The test is :func:`analysis.dq_audit.no_name_at_all`, imported rather than
    written again here.  Written again here it was, briefly, as "any of the
    three name fields is non-empty", and the two counts then differed by one:
    ``cendo/08106`` has the surname ``5370``, which is non-empty and is not a
    name.  Two tables in one package disagreeing by one about how many people
    a source names is exactly the sort of small, unexplainable discrepancy that
    costs a reader their confidence in the large numbers, and the only reliable
    cure is for the definition to exist once.
    """
    return not dq_audit.no_name_at_all(rec)


#: The one source assembled out of separate documents with titles of their own,
#: and so the only one that can carry a document type.  Named here rather than
#: discovered by looking for the key, so that the section below is a decision
#: about a known source and not a side effect of some other loader happening to
#: fill an ``extra`` field of that name.
TYPED_SOURCE = "miletic"


def document_types(records: Sequence[Record]) -> Dict[str, object]:
    """How many roster records came out of each kind of document.

    The table above says what each *source* is.  This says what the documents
    inside one of them are, and it is worth a section of its own because the
    row for the rosters -- "wartime documents", 13,270 records -- reads as one
    homogeneous thing and is not.  A tenth of it is a dental clinic's day-book
    whose second printed column records the patient's rank in the camp's own
    guard; another eighth is ten overlapping rosters of the tailors' workshop,
    which name people because they were alive and working, not because they
    died.

    The types come from :func:`linkkit.tables.type_from_title`, which reads
    Miletić's editorial title for each document; see the comment on
    :data:`linkkit.tables.DOCUMENT_TYPES` for what each one means and for the
    fact that not one of the records it covers carries a fate.  Nothing here is
    excluded from any count in this package -- this is a description of the
    corpus, not a filter on it.

    Documents are counted by ``(volume, document_key)`` and not by the key
    alone.  The keys are numbered within a volume and ten of them occur in two
    volumes at once, so counting keys would report ninety documents where there
    are a hundred, and would merge the records of two unrelated lists.
    """
    per_type: Dict[str, int] = {}
    docs: Dict[str, set] = {}
    for rec in records:
        extra = rec.get("extra") or {}
        kind = str(extra.get("document_type") or "")
        if not kind:
            continue
        per_type[kind] = per_type.get(kind, 0) + 1
        docs.setdefault(kind, set()).add(
            (str(extra.get("volume") or ""), str(extra.get("document_key") or "")))
    total = len(records)
    typed = sum(per_type.values())
    return {
        "records": total,
        # The two summary figures are computed here rather than left to a
        # reader to add up, because the paper quotes both and a number quoted
        # from a paper should exist in the outputs it claims to come from.
        "records_typed": typed,
        "records_typed_pct": runner.pct(typed, total, 1),
        # In the vocabulary's own order rather than alphabetically, because
        # that order is meaningful and alphabetical order is actively
        # misleading here: it puts the exhumation report -- the one kind whose
        # subjects certainly died -- second, in among the four kinds that are
        # listed precisely because their subjects may not have.
        "by_type": [{"type": kind,
                     "documents": len(docs[kind]),
                     "records": per_type[kind],
                     "pct_of_source": runner.pct(per_type[kind], total, 1)}
                    for _rx, kind in tables.DOCUMENT_TYPES if kind in per_type],
    }


def linked_records(paths) -> Dict[str, set]:
    """Per source, the identifiers appearing in at least one linked pair.

    Counted over records rather than over pairs, because a record can be linked
    to several and the question the table asks is how much of each source is
    reached at all.  Review-zone rows are excluded: they are candidates, not
    links, and the study counts nothing from them.

    **The union is over every linkage in the build, not over the principal
    one.**  That is deliberate -- a source such as the Auschwitz certificates
    or the ŽBL takes part in no principal linkage, and a column computed on
    the principal linkage alone would print a structural zero for it and say
    nothing about coverage.  But it means this column is *not* comparable with
    the principal-linkage shares quoted elsewhere in the study: the Jasenovac
    list reads 56.8% here and 51.74% there, and both are right about different
    questions.  Anything quoting this column has to say "in at least one
    link", never "linked".
    """
    reached: Dict[str, set] = {source: set() for source in corpus_module.ALL_SOURCES}
    for stem in pairs_module.available(paths):
        left_source, right_source = stem.split("__", 1)
        pairset = pairs_module.read(
            pairs_module.path_for(paths, left_source, right_source))
        for row in pairset.links():
            reached.setdefault(left_source, set()).add(row.left_id)
            reached.setdefault(right_source, set()).add(row.right_id)
    return reached


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = runner.parser(__doc__)
    ap.add_argument("--tex", default=DEFAULT_TEX, metavar="PATH",
                    help=f"LaTeX fragment to write (default {DEFAULT_TEX}).")
    ap.add_argument("--no-tex", action="store_true",
                    help="Do not write the LaTeX fragment.")
    args = ap.parse_args(argv)
    run = runner.Run("inventory_table", args)

    reached = linked_records(run.paths)

    rows: List[Dict[str, object]] = []
    for source in corpus_module.ALL_SOURCES:
        run.log(f"inventory_table: {source}")
        records = run.corpus.get(source)
        total = len(records)
        with_name = sum(1 for r in records if named(r))
        row: Dict[str, object] = {
            "source": source,
            "title": corpus_module.TITLES[source],
            "kind": KIND[source],
            "delivery": DELIVERY[source],
            "records": total,
            "records_named": with_name,
            "in_a_link": len(reached.get(source, ())),
            "in_a_link_pct": runner.pct(len(reached.get(source, ())), total, 1),
            "coverage": {},
        }
        for field, _heading in COVERED:
            # A field is counted as stated only if it states something: a
            # marker for "unknown" -- the register's Nn, Nepoznato; CENDO's
            # fate "nepoznato" -- is not coverage.  Until 2026-09-26 this was a
            # bare non-empty test, and Table 1 printed 100.0% for the
            # register's father's name when 7.9% of those names are "unknown".
            # The death place uses the analyses' own test, so the table and
            # the comparisons agree on what "states a death place" means.
            says = (campplace.states_a_place if field == "death_place"
                    else unknown.states_a_value)
            filled = sum(1 for r in records if says(r.get(field)))
            row["coverage"][field] = {
                "records": filled, "pct": runner.pct(filled, total, 1)}
        rows.append(row)

    run.stats["sources"] = rows
    run.stats["miletic_document_types"] = document_types(
        run.corpus.get(TYPED_SOURCE))
    run.stats["totals"] = {
        "records": sum(int(r["records"]) for r in rows),
        "records_named": sum(int(r["records_named"]) for r in rows),
        # Summed over sources, so a linked pair contributes to both of its
        # sides.  It is a count of linked *records*, not of links, and is
        # labeled that way everywhere it appears.
        "records_in_a_link": sum(int(r["in_a_link"]) for r in rows),
    }

    tex_path = ""
    if not args.no_tex:
        tex_path = _write_tex(args.tex, rows)
        run.stats["tex"] = tex_path
    _write_report(run, rows, tex_path)
    return run.write()


# ------------------------------------------------------------------ outputs

def _write_report(run, rows, tex_path: str):
    report = run.report

    report.paragraph(
        "The fifteen sources, what each of them is, and what each of them "
        "actually states. Most of the differences between the linkage results "
        "reported elsewhere in this package are visible here first: a source "
        "that never records a father's name cannot corroborate a link through "
        "one.")
    report.paragraph(
        "Shares below are given to one decimal place, except that '<0.1' "
        "means some but fewer than one in two thousand, and '>99.9' means all "
        "but a few rather than all. A flat 0.0 therefore means none and a flat "
        "100.0 means every record, which is what a reader checking this table "
        "needs those two figures to mean.")

    report.heading("what each source is")
    report.paragraph(
        "The 'kind' column is not a ranking of reliability. It is the "
        "distinction that decides what a link can be used for. Only the "
        "Miletić rosters and the Auschwitz certificates are contemporaneous "
        "with the events; the rest are post-war work, compiled with care and "
        "independently of the two principal lists, but compiled afterward. "
        "The 'delivered as' column decides how deeply the parse can be "
        "checked: a source that arrived as a table can only be checked against "
        "that table, whereas one read off a page can be checked against the "
        "page.")
    report.blank()
    report.table(
        ["source", "what it is", "kind", "delivered as"],
        [[r["source"], r["title"], r["kind"], r["delivery"]] for r in rows])

    report.heading("size, and how much of it the linkage reaches")
    report.blank()
    report.table(
        ["source", "records", "naming a person", "in a link", "% of source"],
        [[r["source"], r["records"], r["records_named"], r["in_a_link"],
          _share(r["in_a_link"], r["in_a_link_pct"], r["records"])]
         for r in rows])
    report.paragraph(
        "'In a link' counts records, not pairs: a record linked to three "
        "others is counted once. A low share is not by itself a failure of the "
        "linkage. A source may mostly name people who are not in either "
        "principal list -- which is true of both biographical lexicons, whose "
        "subject is Croatian and Jewish public life across three centuries -- "
        "and this table cannot tell that apart from a linkage that did not "
        "reach them. It can stop the two being confused.")

    report.heading("what each source states, field by field")
    report.paragraph(
        "Percent of the source's records with a value. An empty column is "
        "usually not a defect but a fact about the document: the Auschwitz "
        "certificates record no father's name and the two lexicons record no "
        "fate, because neither was ever meant to.")
    report.blank()
    report.table(
        ["source"] + [heading for _f, heading in COVERED],
        [[r["source"]] + [_share(r["coverage"][f]["records"],
                                 r["coverage"][f]["pct"], r["records"])
                          for f, _h in COVERED]
         for r in rows])

    _write_document_types(run)

    report.heading("totals")
    report.kv("records, all sources", run.stats["totals"]["records"])
    report.kv("of those, naming a person", run.stats["totals"]["records_named"])
    report.kv("records appearing in a link",
              run.stats["totals"]["records_in_a_link"],
              "summed over sources; a pair contributes both its sides")
    if tex_path:
        report.blank()
        report.kv("LaTeX fragment", tex_path)


def _write_document_types(run):
    """One row of the table above, opened up.

    Kept out of ``_write_report`` because it is the only section that is about
    a single source rather than about all ten, and mixing it into the run of
    per-source tables would make it look like one of them.
    """
    census = run.stats["miletic_document_types"]
    typed = census["by_type"]
    if not typed:
        return
    report = run.report
    total = int(census["records"])
    covered = int(census["records_typed"])

    report.heading("what kind of document each roster record came from")
    report.paragraph(
        f"One row of the table above, opened up. The rosters are entered "
        f"there as 'wartime documents' with {total:,} records, which reads as "
        f"one homogeneous thing and is not. The documents were drawn up for "
        f"different purposes, and the purpose decides what a record from one "
        f"of them is evidence of. The types below are read from Miletić's "
        "editorial title for each document, so they are a statement about the "
        "document and are identical for everyone named on it.")
    report.blank()
    report.table(
        ["kind of document", "documents", "records", "% of source"],
        [[t["type"], t["documents"], t["records"],
          _share(t["records"], t["pct_of_source"], total)] for t in typed]
        + [["none of these: transports, camp rolls, execution lists",
            "", total - covered,
            _share(total - covered,
                   runner.pct(total - covered, total, 1), total)]])
    report.paragraph(
        "The infirmary day-book is the one that most needs reading before it "
        "is used. It registers visits to the dental clinic at Stara Gradiška "
        "rather than people, so the same patient recurs, and its second "
        "printed column gives the patient's standing: zatočenik for an inmate, "
        "but also rojnik, vojničar, dužnostnik and ust. dužnos., which are "
        "ranks of the camp's own staff. A record from that document is not on "
        "its own evidence that the person named was a prisoner. The "
        "work-detail rosters have the milder version of the same property: ten "
        "of the eleven are overlapping lists of the camp's tailors, so the "
        "record count is much larger than the number of people it concerns, "
        "and every one of those people was alive and working on the day the "
        "list was made.")
    report.paragraph(
        f"{covered:,} records of the {total:,}, "
        f"{census['records_typed_pct']}%, come from a document of one of "
        f"these kinds. Nothing here is excluded from any count in this "
        f"package, and no fate is at stake: not one of those records carries a "
        f"fate at all, so no figure in this study has ever asserted that any "
        f"of these people died. What was missing was the count, and this is "
        f"the count. The exhumation report is included although its subjects "
        f"certainly did die, because a table that named only the doubtful "
        f"kinds would be a judgment wearing a description's clothes.")


def _tex_escape(text: str) -> str:
    """Escape a source title for LaTeX.

    The titles hold Croatian diacritics, which the manuscript's engine handles,
    and en-dashes written as ``--``, which it also handles. What it does not
    handle is an unescaped underscore or ampersand, and one source title has an
    ampersand in it.
    """
    for char in ("\\", "&", "%", "$", "#", "_", "{", "}"):
        text = text.replace(char, "\\" + char)
    return text


def _tex_number(value: object) -> str:
    """A count with LaTeX-safe thousands separators, or an en-dash for null."""
    if value is None:
        return "--"
    if isinstance(value, int):
        return f"{value:,}".replace(",", "{,}")
    return str(value)


def _share(count: object, pct: object, whole: object = None) -> str:
    """A percentage that never rounds away a non-empty count or a shortfall.

    One decimal place is enough for every share in this table except at the two
    ends, and there it is actively misleading.

    At the bottom: 23 of the 65,280 Auschwitz certificates are in a link, which
    rounds to 0.0 and reads as *none*.  A reader who takes that at face value
    concludes the linkage never reaches that source at all, and the sentence in
    the paper about small shares not being failures of the linkage then has
    nothing to attach to.

    At the top the same trap runs the other way, and it is worse, because a
    flat ``100.0`` is not a small error in a share -- it is the claim that a
    source states a field for *every one* of its records.  The Jasenovac list
    gives a place of death for 83,830 of 83,837, and the Auschwitz certificates
    a birth place for 65,257 of 65,280.  The seven and the twenty-three that do
    not are precisely the records a reader checking this table would be looking
    for, and printing 100.0 tells them those records do not exist.

    **Both guards therefore test the count, never the rounded share.**  That is
    not a stylistic preference; testing the share cannot work here.
    :func:`analysis.runner.pct` rounds to one decimal, so 83,830 of 83,837
    arrives at this function as the float ``100.0`` and a guard written as
    ``99.5 <= pct < 100`` never fires.  Both this function and
    ``figures.sources`` originally had exactly that guard, and both printed a
    flat 100 over the two incomplete columns above for as long as they did --
    a check that was written, read as correct, and could not fire.  The counts
    survive rounding; the percentage does not.

    So: a genuine zero prints ``0.0`` and anything above it that rounds to zero
    prints ``<0.1``; a genuine whole prints ``100.0`` and anything short of it
    that rounds to a whole prints ``>99.9``.  ``whole`` is optional only
    because the caller does not always have a denominator to offer, and where
    it is absent the upper guard is simply skipped rather than guessed at.

    This function is the plain-text form and :func:`_tex_share` is the same
    thing with the two inequality signs put into maths mode.  They are one
    function and not two on purpose: the whole point of the paragraph above is
    that a guard of this kind can be written, be read as correct, and never
    fire, so having a second copy of it that the manuscript does not exercise
    is exactly how the working one and the broken one come to disagree.
    """
    if count is None or pct is None:
        return "--"
    if int(count) > 0 and float(pct) < 0.05:
        return "<0.1"
    if whole is not None and int(count) < int(whole) and float(pct) >= 99.95:
        return ">99.9"
    return _tex_number(pct)


def _tex_share(count: object, pct: object, whole: object = None) -> str:
    """:func:`_share`, with ``<`` and ``>`` in maths mode for LaTeX."""
    text = _share(count, pct, whole)
    return text.replace("<", "$<$").replace(">", "$>$")


def _write_tex(path: str, rows) -> str:
    """The manuscript's Table 1, as a ``tabular`` for ``\\input``.

    One table, one row per source, rather than the two side-by-side half-tables
    the earlier code produced. Ten rows fit down a page in a two-column
    journal format, and a table split into halves puts the reader in the
    position of comparing two sources by looking in two different places, which
    is the whole thing this table exists to make easy.
    """
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    headings = " & ".join(f"\\textbf{{{h}}}" for _f, h in COVERED)
    lines = [
        "% Generated by analysis/inventory_table.py -- do not edit by hand.",
        "% Re-create with:  python3 -m analysis.inventory_table",
        "\\begin{tabular}{llrr" + "r" * len(COVERED) + "}",
        "\\toprule",
        ("\\textbf{Source} & \\textbf{Kind} & \\textbf{Records} & "
         f"\\textbf{{Linked}} & {headings} \\\\"),
        # The unit row is right-aligned like the columns it heads.  Centered, it
        # sat off to the left of figures that are set flush right, so the "%"
        # over the widest column pointed at the column beside it.
        ("& & & \\multicolumn{1}{r}{\\%} & "
         + " & ".join(["\\multicolumn{1}{r}{\\%}"] * len(COVERED)) + " \\\\"),
        "\\midrule",
    ]
    for row in rows:
        cells = [
            f"\\texttt{{{_tex_escape(str(row['source']))}}}",
            _tex_escape(str(row["kind"])),
            _tex_number(row["records"]),
            _tex_share(row["in_a_link"], row["in_a_link_pct"], row["records"]),
        ] + [_tex_share(row["coverage"][f]["records"],
                        row["coverage"][f]["pct"],
                        row["records"]) for f, _h in COVERED]
        lines.append(" & ".join(cells) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}", ""]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    return path


if __name__ == "__main__":
    raise SystemExit(main())
