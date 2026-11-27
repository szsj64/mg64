#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stage 4 -- parse the nominal lists into canonical person records.

    python3 parse_tables.py
    python3 parse_tables.py -b knjiga1
    python3 parse_tables.py -b knjiga3 -k prilog-012 -v

Writes, per book:
    <book>/tables/<key>.csv           one CSV per document that is a nominal
                                      list, in the linkage field order
    <book>/tables/index.json          per-document parse statistics
    <book>/persons.csv                every record from that volume
and, for the corpus as a whole:
    build/exports/persons.csv         all three volumes, linkage-ready
    build/exports/persons.jsonl       the same records, one JSON object per line
    build/reports/<book>.tables.json  the validation report

Which documents are parsed is decided from the evidence in the text (see
``listparse.looks_like_list``), not from the title, and every document that was
*not* parsed is listed in the report with the reason.  Where the editor states
a count in the title ("Spisak od 1189 logora\u0161a"), the parsed count is checked
against it and the difference is reported per document; that comparison is the
main quality measure this edition makes possible, so it is not summarized away.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import fields as dc_fields

from acquire import books
from linkkit import declared_lists, emit, listparse, segment as S
from linkkit.schema import LINKAGE_FIELDS, is_usable

_SEG_FIELDS = {f.name for f in dc_fields(S.Segment)}


def _segment_from_index(rec: dict) -> S.Segment:
    """Rebuild the Segment written by stage 3, minus the text itself."""
    return S.Segment(**{k: v for k, v in rec.items() if k in _SEG_FIELDS})


def _printed_pages(b):
    """Stage 3's printed-page-per-PDF-page map, so each row cites its own page."""
    path = os.path.join(books.BUILD, "reports", f"{b.id}.segmentation.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return json.load(fh).get("printed_page")


def process(b, *, only=None, verbose=False):
    with open(os.path.join(b.dir, "documents", "index.json"),
              encoding="utf-8") as fh:
        index = json.load(fh)
    printed_pages = _printed_pages(b)
    outdir = emit.ensure_dir(os.path.join(b.dir, "tables"))

    records, per_doc, skipped = [], [], []
    for rec in index:
        if only and rec["key"] not in only:
            continue
        seg = _segment_from_index(rec)
        path = os.path.join(b.dir, rec["file"])
        with open(path, encoding="utf-8") as fh:
            lines = emit.strip_header(fh.read()).splitlines()

        # A document read by a person and found NOT to be a list of victims
        # or of persons held -- a list of perpetrators among them -- is never
        # parsed, whatever the detector would say (linkkit.declared_lists).
        excluded = declared_lists.exclusion(b.id, seg.key)
        if excluded:
            skipped.append({"key": seg.key, "title": seg.title,
                            "reason": f"excluded by declaration: {excluded}"})
            continue

        if declared_lists.is_declared(b.id, seg.key):
            # a list the table detector cannot see, read by its own layout
            recs = declared_lists.parse(b, seg, lines, seg.page_breaks,
                                        printed_pages)
            report = {"mode": "declared/" + declared_lists.DECLARED[
                          (b.id, seg.key)][0],
                      "name_order_reversed": False,
                      "rows_detected": len(recs), "layout": [],
                      "expected_count": listparse.expected_count(seg.title)}
        else:
            ok, why = listparse.looks_like_list(lines, seg.title)
            if not ok:
                skipped.append({"key": seg.key, "title": seg.title, **why})
                continue
            recs, report = listparse.parse_document(b, seg, lines, seg.page_breaks,
                                                    printed_pages)
        why = {} if declared_lists.is_declared(b.id, seg.key) else why
        recs = [p for p in recs if is_usable(p)]
        if not recs:
            skipped.append({"key": seg.key, "title": seg.title,
                            "reason": "no usable records", **why})
            continue

        # A nominal list names distinct people.  A statistical table passes the
        # structural test and then yields the same "name" over and over --
        # volume III's Br. 205 counts prisoners by religion, day after day, and
        # produced seven records all reading "U Kuli".  No real roster in these
        # volumes falls below half distinct, so the bar is set at a quarter.
        distinct = {(p.surname, p.given_name) for p in recs}
        if len(recs) >= 5 and 4 * len(distinct) < len(recs):
            skipped.append({"key": seg.key, "title": seg.title,
                            "reason": f"only {len(distinct)} distinct names in "
                                      f"{len(recs)} records; not a nominal list",
                            **why})
            continue

        rows = [p.to_dict() for p in recs]
        emit.write_csv(os.path.join(outdir, f"{seg.key}.csv"), rows,
                       LINKAGE_FIELDS)
        records.extend(rows)

        expected = report.get("expected_count")
        per_doc.append({
            "key": seg.key, "title": seg.title,
            "printed_page": seg.printed_page,
            "pdf_pages": [seg.start_pdf_page, seg.end_pdf_page],
            "located": seg.located,
            "mode": report["mode"],
            "name_order_reversed": report["name_order_reversed"],
            "rows_detected": report["rows_detected"],
            "records": len(recs),
            "expected_count": expected,
            "delta": None if expected is None else len(recs) - expected,
            # The widest layout the document showed.  The key must break ties,
            # and this one did not: a set is iterated in an order that is not
            # the source order, `key=len` leaves equally wide layouts in
            # whatever order the set produced them, and `[-1]` then picked a
            # different one from run to run.  Volume III's prilog-016 has two
            # three-column layouts and reported "occupation" or "other" for its
            # middle column depending on nothing at all.  Ties are now broken
            # toward the layout that names the most columns -- among equally
            # wide ones, the more informative reading is the better report --
            # and then lexicographically, so that the answer is fixed even when
            # both name the same number.
            "columns": max(({tuple(p["types"]) for p in report["layout"]}),
                           key=lambda types: (
                               len(types),
                               sum(1 for kind in types if kind != "other"),
                               types)) if report["layout"] else [],
            "mean_confidence": round(
                sum(p["confidence"] for p in rows) / len(rows), 3),
            "file": os.path.relpath(os.path.join(outdir, f"{seg.key}.csv"),
                                    b.dir),
        })
        if verbose:
            print(f"    {seg.key:<12} {len(recs):>5} records"
                  + (f"  (title says {expected})" if expected else ""))

    per_doc.sort(key=lambda d: d["key"])
    checked = [d for d in per_doc if d["delta"] is not None]
    report = {
        "book": b.id,
        "documents_total": len(index),
        "documents_parsed": len(per_doc),
        "documents_skipped": len(skipped),
        "records": len(records),
        "with_birth_year": sum(1 for r in records if r["birth_year"]),
        "with_father_name": sum(1 for r in records if r["father_name"]),
        "with_camp_reg_no": sum(1 for r in records if r["camp_reg_no"]),
        "with_fate": sum(1 for r in records if r["fate"]),
        "mean_confidence": round(
            sum(r["confidence"] for r in records) / max(1, len(records)), 3),
        "count_check": {
            "documents_with_a_stated_count": len(checked),
            "within_1_percent": sum(1 for d in checked
                                    if abs(d["delta"]) <= 0.01 * d["expected_count"]),
            "within_5_percent": sum(1 for d in checked
                                    if abs(d["delta"]) <= 0.05 * d["expected_count"]),
            "worst": sorted(checked, key=lambda d: -abs(d["delta"]))[:10],
        },
        "documents": per_doc,
        "skipped": skipped,
    }
    # A -k run parses a handful of documents while developing.  Its per-document
    # CSVs are what the developer wants, but its aggregates describe those few
    # documents only, so writing them would quietly replace the volume's real
    # index, person table and report with a fragment of themselves.
    if only:
        return records, report
    # A document that stops qualifying as a nominal list -- because the parser
    # got better, or because its boundaries moved -- leaves its CSV from the
    # previous run behind.  That file is then absent from index.json but still
    # sitting in the output directory looking like data, so a full run clears
    # what it did not write.
    for stale in sorted(set(os.listdir(outdir)) -
                        {f"{d['key']}.csv" for d in per_doc} - {"index.json"}):
        if stale.endswith(".csv"):
            os.remove(os.path.join(outdir, stale))
    emit.write_json(os.path.join(outdir, "index.json"), per_doc)
    emit.write_csv(os.path.join(b.dir, "persons.csv"), records, LINKAGE_FIELDS)
    emit.write_json(os.path.join(books.BUILD, "reports", f"{b.id}.tables.json"),
                    report)
    return records, report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__)
    ap.add_argument("-b", "--book", action="append", choices=list(books.BOOKS))
    ap.add_argument("-k", "--key", action="append",
                    help="parse only these document keys (e.g. main-048)")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    selected = books.resolve(args.book)
    everything = []
    for b in selected:
        recs, rep = process(b, only=set(args.key or []) or None,
                            verbose=args.verbose)
        everything.extend(recs)
        cc = rep["count_check"]
        print(f"[{b.id}] {rep['records']:,} person records from "
              f"{rep['documents_parsed']} of {rep['documents_total']} documents")
        print(f"  fields       birth year {rep['with_birth_year']:,}, "
              f"patronymic {rep['with_father_name']:,}, "
              f"camp reg. no. {rep['with_camp_reg_no']:,}, "
              f"fate {rep['with_fate']:,}; "
              f"mean confidence {rep['mean_confidence']}")
        if cc["documents_with_a_stated_count"]:
            print(f"  count check  {cc['within_1_percent']}/"
                  f"{cc['documents_with_a_stated_count']} lists within 1% of the "
                  f"count printed in their own title "
                  f"({cc['within_5_percent']} within 5%)")
            for d in cc["worst"][:3]:
                print(f"    off by {d['delta']:+5d}  {d['key']}  "
                      f"got {d['records']}, title says {d['expected_count']}")

    # The corpus export is the whole corpus or it is nothing: rewriting it from
    # a subset of the volumes would leave a file that looks complete, and that
    # validate.py would then report as "the corpus".
    if selected == books.all_books() and not args.key and everything:
        emit.write_csv(os.path.join(books.BUILD, "exports", "persons.csv"),
                       everything, LINKAGE_FIELDS)
        emit.write_jsonl(os.path.join(books.BUILD, "exports", "persons.jsonl"),
                         everything)
        print(f"[corpus] {len(everything):,} records written to "
              f"{os.path.relpath(books.BUILD)}/exports/persons.csv")
    else:
        print("[corpus] partial run; build/exports/persons.csv left untouched")
    return 0


if __name__ == "__main__":
    sys.exit(main())
