#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stage 5 -- check the corpus and write the report the paper can cite.

    python3 validate.py
    python3 validate.py -v          # also list every failing check

Reads what the earlier stages left in ``build/`` and in the per-book
directories and writes ``build/reports/corpus.json``.  Nothing is recomputed
here: this stage only measures, so that the numbers quoted in the paper come
from one place and can be regenerated with one command.

The checks are grouped the way a reader would want to interrogate the dataset:

  provenance   do the bytes on disk still match the SHA-256 pinned in books.py,
               and does the extracted text cover the whole scan
  inventory    is every document promised by the printed table of contents
               present, with no gap in either numbering series
  extraction   how many documents yielded a nominal list, and why the rest did
               not (recorded per document, not summarized away)
  counts       where a list states its own size in its title, how far the parse
               is from that number -- the one external check this edition
               affords
  records      field-fill rates, duplicate record ids, and the parse flags

A non-zero exit status means a check that *should* pass did not.  The known
defects declared in ``books.py`` (above all the truncated volume II scan) are
reported but do not fail the run: they are properties of the source, not of
this code.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from collections import Counter

from acquire import books
from linkkit import emit
from linkkit.schema import LINKAGE_FIELDS

MANIFEST = os.path.join(books.BUILD, "manifest.json")


def _n(v):
    """Format a count for the console; an absent measurement prints as '?'."""
    return f"{v:,}" if isinstance(v, int) else "?"


def _load(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def provenance(b, manifest) -> dict:
    rec = (manifest or {}).get(f"{b.id}/pdf", {})
    pagemap = _load(b.pagemap_path, {})
    cov = pagemap.get("coverage", {})
    return {
        "pdf_present": os.path.exists(b.pdf_path),
        "bytes": rec.get("bytes"),
        "bytes_pinned": b.size_bytes,
        "sha256": rec.get("sha256"),
        "sha256_pinned": b.sha256,
        "sha256_match": rec.get("sha256_match"),
        "source": rec.get("source"),
        "pdf_pages_extracted": pagemap.get("pdf_pages_extracted"),
        "pdf_pages_pinned": b.pages_pdf,
        "text_coverage": cov.get("coverage"),
        "pages_with_text": cov.get("pages_with_text"),
        "pages_documented": list(b.pages_documented),
        "known_defects": b.defects,
    }


def inventory(b) -> dict:
    seg = _load(os.path.join(books.BUILD, "reports", f"{b.id}.segmentation.json"), {})
    index = _load(os.path.join(b.dir, "documents", "index.json"), []) or []
    gaps = {}
    for series, (lo, hi) in b.series_ranges.items():
        have = {d["number"] for d in index if d["series"] == series}
        gaps[series] = sorted(set(range(lo, hi + 1)) - have)
    audit = seg.get("toc_audit", {}).get("series", {})
    return {
        "toc_documents": seg.get("toc_documents"),
        # defects in the transcribed contents itself, not in this code
        "toc_pages_out_of_order": {s: a["non_monotone_pages"]
                                   for s, a in audit.items()
                                   if a["non_monotone_pages"]},
        "toc_pages_repaired": {s: a["pages_repaired"] for s, a in audit.items()
                               if a["pages_repaired"]},
        "documents_written": len(index),
        "located_by_anchor": seg.get("located_by_anchor"),
        "located_by_pin": seg.get("located_by_pin"),
        "located_by_inference": seg.get("located_by_inference"),
        "anchor_coverage": seg.get("anchor_coverage"),
        "with_signature": seg.get("with_signature"),
        "series_ranges": {k: list(v) for k, v in b.series_ranges.items()},
        "numbering_gaps": gaps,
    }


def extraction(b) -> dict:
    rep = _load(os.path.join(books.BUILD, "reports", f"{b.id}.tables.json"), {}) or {}
    per_doc = rep.get("documents", [])
    reasons = Counter(s.get("reason", "not a nominal list")
                      for s in rep.get("skipped", []))
    return {
        "documents_total": rep.get("documents_total"),
        "documents_parsed": rep.get("documents_parsed"),
        "documents_skipped": rep.get("documents_skipped"),
        "skip_reasons": dict(reasons.most_common()),
        "modes": dict(Counter(d.get("mode", "?") for d in per_doc)),
        "records": rep.get("records"),
        "count_check": rep.get("count_check", {}),
    }


def _fill(rows, field):
    return sum(1 for r in rows if (r.get(field) or "").strip())


def records(rows) -> dict:
    ids = Counter(r["record_id"] for r in rows)
    dupes = [k for k, n in ids.items() if n > 1]
    flags = Counter(f for r in rows for f in (r["flags"] or "").split(",") if f)
    conf = sorted(float(r["confidence"]) for r in rows)
    interesting = ["surname", "given_name", "father_name", "birth_year", "age",
                   "birth_place", "origin_place", "nationality", "occupation",
                   "camp", "camps_named", "camp_reg_no", "work_group",
                   "fate", "fate_date",
                   "entry_date", "serial"]
    return {
        "records": len(rows),
        "duplicate_record_ids": len(dupes),
        "duplicate_examples": sorted(dupes)[:10],
        "fill": {f: _fill(rows, f) for f in interesting},
        "profiles": dict(Counter(r["profile"] for r in rows).most_common()),
        "flags": dict(flags.most_common()),
        "confidence": {
            "mean": round(sum(conf) / max(1, len(conf)), 3),
            "p10": conf[len(conf) // 10] if conf else None,
            "median": conf[len(conf) // 2] if conf else None,
        },
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__)
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    manifest = _load(MANIFEST, {})
    export = os.path.join(books.BUILD, "exports", "persons.csv")
    rows = []
    if os.path.exists(export):
        with open(export, encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))

    report = {"books": {}, "failures": []}
    fail = report["failures"]

    by_book = {}
    for r in rows:
        by_book.setdefault(r["book"], []).append(r)

    for b in books.resolve(None):
        prov, inv, ext = provenance(b, manifest), inventory(b), extraction(b)
        # Every record cites the page it says it is printed on, so that page has
        # to lie inside the range the volume's own table of contents attests.
        # This is the check that would have caught the printed-page map being
        # derived from the running heads, which put volume II at pages 1-111.
        pages = sorted({int(r["printed_page"]) for r in by_book.get(b.id, [])
                        if r["printed_page"]})
        prov["record_pages"] = [pages[0], pages[-1]] if pages else None
        lo, hi = b.pages_documented
        if pages and not (lo <= pages[0] and pages[-1] <= hi):
            fail.append(f"{b.id}: records cite printed pages {pages[0]}-{pages[-1]}, "
                        f"outside the {lo}-{hi} the table of contents attests")
        report["books"][b.id] = {"citation": b.citation, "znaci_id": b.znaci_id,
                                 "provenance": prov, "inventory": inv,
                                 "extraction": ext}
        if prov["sha256_match"] is False:
            fail.append(f"{b.id}: PDF sha256 differs from the value pinned in books.py")
        if inv["documents_written"] != inv["toc_documents"]:
            fail.append(f"{b.id}: {inv['documents_written']} documents written but the "
                        f"table of contents lists {inv['toc_documents']}")
        for series, missing in inv["numbering_gaps"].items():
            if missing:
                fail.append(f"{b.id}: gap in the {series} series: {missing[:12]}")

    report["corpus"] = records(rows) if rows else {"records": 0}
    report["corpus"]["export_fields"] = LINKAGE_FIELDS
    if rows and report["corpus"]["duplicate_record_ids"]:
        fail.append(f"corpus: {report['corpus']['duplicate_record_ids']} duplicate "
                    f"record_id values in the export")
    if not rows:
        fail.append("corpus: build/exports/persons.csv is missing; run parse_tables.py")
    else:
        # the export is written by a separate command from the per-book parses,
        # so it can be left behind by a partial run and still look complete
        per_book = sum(d["extraction"]["records"] or 0
                       for d in report["books"].values())
        report["corpus"]["records_in_book_reports"] = per_book
        if per_book != len(rows):
            fail.append(f"corpus: the export holds {len(rows):,} records but the "
                        f"per-book reports account for {per_book:,}; it is stale "
                        f"-- re-run parse_tables.py over all three volumes")

    emit.write_json(os.path.join(books.BUILD, "reports", "corpus.json"), report)

    for bid, d in report["books"].items():
        p, i, e = d["provenance"], d["inventory"], d["extraction"]
        print(f"[{bid}] {d['citation']}")
        # `None` means the manifest has no digest to compare, which is not the
        # same thing as a mismatch and must not be printed as one
        verdict = {True: "matches", False: "DIFFERS FROM",
                   None: "not compared against"}[p["sha256_match"]]
        print(f"  source      {_n(p['bytes'])} B  sha256 {verdict} books.py"
              f"  (via {p['source']})")
        print(f"  text layer  {p['pages_with_text']}/{p['pdf_pages_extracted']} "
              f"pdf pages ({(p['text_coverage'] or 0):.1%})"
              + ("   [known defect]" if p["known_defects"] else ""))
        rp, dp = p["record_pages"], p["pages_documented"]
        print(f"  pagination  records cite printed pages {rp[0]}-{rp[1]}; the "
              f"contents attests {dp[0]}-{dp[1]}" if rp else
              f"  pagination  no records; the contents attests {dp[0]}-{dp[1]}")
        print(f"  documents   {i['documents_written']}/{i['toc_documents']} written, "
              f"{i['located_by_anchor']} located by anchor, "
              + (f"{i['located_by_pin']} by a hand-verified pin, "
                 if i.get("located_by_pin") else "")
              + f"{i['with_signature']} with an archival signature, "
              f"gaps: {sum(len(v) for v in i['numbering_gaps'].values())}")
        print(f"  lists       {e['documents_parsed']} parsed, "
              f"{e['documents_skipped']} not nominal lists, "
              f"{_n(e['records'])} records  {e['modes']}")
        cc = e["count_check"]
        if cc.get("documents_with_a_stated_count"):
            print(f"  count check {cc['within_1_percent']}/"
                  f"{cc['documents_with_a_stated_count']} within 1% of the count "
                  f"printed in the list's own title "
                  f"({cc['within_5_percent']} within 5%)")

    c = report["corpus"]
    print(f"\n[corpus] {c['records']:,} person records, "
          f"mean confidence {c.get('confidence', {}).get('mean')}")
    if c.get("fill"):
        top = ", ".join(f"{k} {v:,}" for k, v in c["fill"].items() if v)
        print(f"  fields      {top}")
    if c.get("flags"):
        print(f"  flags       " + ", ".join(f"{k} {v:,}" for k, v in c["flags"].items()))
    if args.verbose and c.get("profiles"):
        print(f"  profiles    {c['profiles']}")

    if fail:
        print(f"\n{len(fail)} check(s) failed:")
        for f in fail:
            print(f"  - {f}")
    else:
        print("\nall checks passed")
    print(f"report: {os.path.relpath(os.path.join(books.BUILD, 'reports', 'corpus.json'))}")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
