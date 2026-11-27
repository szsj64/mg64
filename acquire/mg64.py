# -*- coding: utf-8 -*-
"""Acquire the 1964 Yugoslav census of war victims from the Museum of Genocide Victims.

    python3 -m acquire.mg64 download    # eight PDFs -> build/mg64/pdf/
    python3 -m acquire.mg64 extract     # -> build/mg64/lines/<component>.txt
    python3 -m acquire.mg64 parse       # -> build/mg64/mg64.tsv, read by sources.mg64

The register is published as eight typeset PDFs, one per republic or province,
each a two-column list of victims grouped under a municipality heading and a
settlement subheading.  There is no other public form of it.  Extraction is
therefore a typographic problem rather than a textual one, and the three stages
here correspond to the three things that can go wrong: the download, the
reading of the page, and the reading of the line.

Stage 2 -- reading the page
    Each span of text is classified by its font size: the largest is a
    municipality, the middle a settlement, the smallest a victim.  The two
    columns are told apart by the x-coordinate of the span, and a victim entry
    that wrapped onto the next physical line is rejoined when the vertical gap
    is smaller than the font size.  That is the whole of the layout model, and
    it is stated here because everything downstream depends on it: a person is
    attributed to the municipality and settlement whose headings most recently
    preceded them, so a misread heading misplaces every person under it.

    The file, page and column of every span are recorded alongside it.  Those
    three values travel with the person all the way into the linkage output,
    which is what allows any record in this study to be checked against the
    published page it was read from.

Stage 3 -- reading the line
    The printed line is a single sentence in a fixed order:

        SURNAME (father) Given, rođen 1901. Srbin, ubijen 1942, u logoru,
        Jasenovac (12345)

    and it is taken apart positionally, exactly as in the version of this code
    that produced the published results.  The parser is not defensive: where
    the line does not follow the pattern, the fields come out wrong rather than
    empty, and the audit in ``analysis`` is where that is measured.  Making it
    silently tolerant here would hide the very thing worth counting.

The register's filler for an unknown year is ``9999``; it is left in the TSV
exactly as printed and scrubbed at load time by :mod:`linkkit.records`, so that
the file remains a transcription and the interpretation stays in one place.

Only the code is published.  The PDFs are the Museum's and the records name
identifiable people.
"""

from __future__ import annotations

import argparse
import os
import sys
from typing import Dict, Iterator, List, Sequence, Tuple

from acquire import books
from linkkit import emit, fetch

#: Republic and province components, in the order the register publishes them.
COMPONENTS = ("Slo", "Hrv", "BiH", "Crg", "Mak", "Srb", "Kos", "Voj")

#: The Museum reorganized its site in 2024 and the files moved.  Both locations
#: are kept: the old one is what the published results were downloaded from,
#: the new one is what currently answers.
OLD_BASE = "https://www.muzejgenocida.rs/images/ZrtvePub"
NEW_BASE = "https://www.muzejgenocida.rs/wp-content/uploads/2024/03"

#: Slovenia is filed as "Slo-1" on the new site and "Slo" on the old one.
NEW_NAMES = {"Slo": "Slo-1"}

#: SHA-256 and size of each component as used for the results reported in the
#: paper.  A download that differs is not necessarily wrong -- the Museum may
#: have re-typeset a volume -- but it is a different edition of the source, and
#: a run that silently used one would not be reproducing this study.
PINNED = {
    "Slo": ("42bd042c58a3883b8ac46f295227bb69d5ea8fc5936ce9675d9dd1e8ad1a4ad9", 6817706),
    "Hrv": ("668a7717ba297b807b2d7db115e037e19fc110f01fcfcf2e2c254390055aad8f", 32642156),
    "BiH": ("452f2182e2f570082503e3a1ae88df362c1ef8812059849038478aaba4a607f0", 32273076),
    "Crg": ("5319f2669d1e935a68d6aae4d00fa2f6e625fcef50774b780712852bec9b2f0d", 2899980),
    "Mak": ("710640d12a296b5a1eea9edb8b3c0cfc79462b63e58680308ce74a329be62530", 2686093),
    "Srb": ("df7cc95414ffe5d401c7b693ce682367a22b1c859b8defcc297192725b8b499b", 16872680),
    "Kos": ("a005284929e991b39ec3d6537cd97c07ca02719ec2612a82dea43970486985e0", 1609036),
    "Voj": ("4116e9080c3eb3c69ee9a5f060601c82a7c90529d69186b05fe11f26b724d838", 7008927),
}

OUTDIR = os.path.join(books.BUILD, "mg64")
PDF_DIR = os.path.join(OUTDIR, "pdf")
LINES_DIR = os.path.join(OUTDIR, "lines")
TSV_PATH = os.path.join(OUTDIR, "mg64.tsv")
MANIFEST = os.path.join(books.BUILD, "manifest.json")

# ------------------------------------------------------------- page geometry
#: The printed text block, in PDF points.  Anything outside it is a running
#: head or a folio, and including those would insert page furniture into the
#: middle of a municipality's list of dead.
CONTENT_AREA = (40, 45, 560, 798)
#: x-coordinate separating the two printed columns.
COLUMN_DIVIDER = 298
#: Font size at or above which a span is a municipality heading, and, below
#: that, a settlement subheading.  Everything smaller is a person.
MAIN_HEADING_SIZE = 10.0
SUBHEADING_SIZE = 8.0
#: Extra vertical slack allowed when deciding that two spans are one wrapped
#: entry rather than two entries.
MAX_SPACING_DIFF = 1.5

MAIN_HEADING, SUBHEADING, DATA_ROW = "main", "sub", "row"


def url_for(component: str, *, new_site: bool = True) -> str:
    if new_site:
        return f"{NEW_BASE}/{NEW_NAMES.get(component, component)}.pdf"
    return f"{OLD_BASE}/{component}.pdf"


def pdf_path(component: str) -> str:
    return os.path.join(PDF_DIR, f"{component}.pdf")


def lines_path(component: str) -> str:
    return os.path.join(LINES_DIR, f"{component}.txt")


def locations_path(component: str) -> str:
    return os.path.join(LINES_DIR, f"{component}.locations.txt")


# ------------------------------------------------------------ stage 1: fetch

def download(components: Sequence[str], *, new_site: bool = True,
             archive: bool = False, overwrite: bool = False,
             verbose: bool = False) -> int:
    emit.ensure_dir(PDF_DIR)
    status = 0
    for component in components:
        expected, size = PINNED[component]
        record = fetch.fetch(url_for(component, new_site=new_site),
                             pdf_path(component), archive=archive,
                             overwrite=overwrite, verbose=verbose,
                             min_bytes=1 << 20, expect_sha256=expected)
        fetch.update_manifest(MANIFEST, f"mg64/{component}", record)
        flag = ""
        if record.get("sha256_match") is False:
            flag = f"  [DIFFERS FROM THE PINNED COPY; {size:,} B expected]"
            status = 2
        print(f"  {component:<4} {record['bytes']:>10,} B  "
              f"{record['sha256'][:16]}...  via {record['source']}{flag}")
    return status


# ---------------------------------------------------------- stage 2: extract

def _spans(page, page_number: int, file_name: str) -> List[Dict[str, object]]:
    import fitz

    out = []
    blocks = page.get_text("dict", clip=fitz.Rect(*CONTENT_AREA))["blocks"]
    for block in blocks:
        if block["type"] != 0:                      # 0 is text; images are not
            continue
        for line in block["lines"]:
            for span in line["spans"]:
                text = span["text"].strip()
                if not text:
                    continue
                size = span["size"]
                out.append({
                    "text": text,
                    "type": (MAIN_HEADING if size >= MAIN_HEADING_SIZE else
                             SUBHEADING if size >= SUBHEADING_SIZE else DATA_ROW),
                    "file": file_name,
                    "page": page_number,
                    "column": "left" if span["bbox"][0] < COLUMN_DIVIDER else "right",
                    "font_size": round(size, 2),
                    "y1": span["bbox"][3],
                })
    return out


def _join_wrapped(spans: List[Dict[str, object]]) -> List[Dict[str, object]]:
    """Rejoin a victim entry that the typesetter broke over two lines.

    Two consecutive person spans in the same column belong to one entry when
    the vertical distance between them is less than a line: a new entry starts
    on a new line, a continuation does not.
    """
    if not spans:
        return []
    out, current = [], spans[0]
    for following in spans[1:]:
        same_column = (current["type"] == DATA_ROW and following["type"] == DATA_ROW
                       and current["column"] == following["column"])
        gap = following["y1"] - current["y1"]
        if same_column and gap < current["font_size"] + MAX_SPACING_DIFF:
            current["text"] = f"{current['text']} {following['text']}"
            current["y1"] = following["y1"]
        else:
            out.append(current)
            current = following
    out.append(current)
    return out


def extract(components: Sequence[str], *, verbose: bool = False) -> int:
    """Read the PDFs into indented text plus a parallel file of page locations.

    The indentation is the structure: no tab is a municipality, one tab a
    settlement, two tabs a person.  Keeping the locations in a separate file
    line-for-line with the person rows is what the published version did, and
    it is kept so that the two can be compared.
    """
    import fitz

    emit.ensure_dir(LINES_DIR)
    total = 0
    for component in components:
        source = pdf_path(component)
        with fitz.open(source) as document:
            pages = range(len(document))
            if verbose:
                pages = _progress(pages, component)
            spans = []
            for number in pages:
                spans.append(_join_wrapped(
                    _spans(document.load_page(number), number + 1,
                           os.path.basename(source))))

        rows = 0
        with open(lines_path(component), "w", encoding="utf8") as text_file, \
                open(locations_path(component), "w", encoding="utf8") as loc_file:
            for page_spans in spans:
                for span in page_spans:
                    indent = {MAIN_HEADING: "", SUBHEADING: "\t"}.get(span["type"], "\t\t")
                    text_file.write(f"{indent}{span['text']}\n")
                    if span["type"] == DATA_ROW:
                        loc_file.write(f"{span['file']}\t{span['page']}\t"
                                       f"{span['column']}\n")
                        rows += 1
        total += rows
        print(f"  {component:<4} {rows:>8,} entries from {len(spans)} pages")
    print(f"[mg64] {total:,} entries extracted to {LINES_DIR}")
    return 0


def _progress(iterable, label):
    try:
        from tqdm import tqdm
    except ImportError:
        return iterable
    return tqdm(iterable, desc=label, unit="page")


# ------------------------------------------------------------ stage 3: parse

_BORN = ", rođen"


def parse_entry(line: str) -> Tuple[str, ...]:
    """Take one printed entry apart into its twelve stated fields.

    Positional, in the order the register prints them, and deliberately
    unguarded: see the module docstring.
    """
    # ",, rođen" and ",)" are typesetting slips frequent enough to be worth
    # repairing before anything else reads the line
    line = line.replace(",, rođen", ", rođen").replace(",) ", ") ")
    born = line.find(_BORN)
    # commas inside the name part separate name elements, not fields
    line = " ".join((line[:born].replace(",", " ") + line[born:]).split())

    born = line.find(_BORN)
    names, rest = line[:born], line[born + len(_BORN):]
    if rest[:1] in ("a", "o"):                 # rođena / rođeno
        rest = rest[1:]
    rest = rest.lstrip()

    opening, closing = names.find("("), names.find(")")
    surname = names[:opening].strip()
    father_name = names[opening + 1:closing].strip()
    name = names[closing + 1:].strip()

    digits = 0
    while rest[:digits + 1].isdigit():
        digits += 1
    birth_year, rest = rest[:digits], rest[digits:].lstrip(". ")

    comma = rest.find(",")
    nationality, rest = rest[:comma].strip(), rest[comma + 1:].lstrip()

    # the death year is the first "19.." on the line; what precedes it is the
    # fate, in the register's own words
    year = rest.find("19")
    fate, death_year = rest[:year].strip(), rest[year:year + 4].strip()
    rest = rest[year + 5:].lstrip()

    comma = rest.find(",")
    circumstances, rest = rest[:comma].strip(), rest[comma + 1:].lstrip()

    opening, closing = rest.find("("), rest.find(")")
    death_place = rest[:opening].strip()
    id_number = rest[opening + 1:closing].strip()

    return (name, surname, father_name, birth_year, nationality, death_year,
            death_place, fate, circumstances, id_number)


def parse_component(component: str) -> Iterator[str]:
    """Yield one tab-separated record per person, in sources.mg64 column order."""
    with open(locations_path(component), "r", encoding="utf8") as fh:
        locations = [line.rstrip("\r\n") for line in fh]

    municipality = place = ""
    index = 0
    with open(lines_path(component), "r", encoding="utf8") as fh:
        for line in fh:
            line = line.rstrip("\r\n")
            if not line.startswith("\t"):
                municipality = line[len("Opština "):]
            elif not line.startswith("\t\t"):
                place = line.strip()
            else:
                (name, surname, father_name, birth_year, nationality,
                 death_year, death_place, fate, circumstances,
                 id_number) = parse_entry(line)
                where = locations[index].split("\t") if index < len(locations) else []
                index += 1
                file_name, page, column = (where + ["", "", ""])[:3]
                yield "\t".join((
                    name, surname, father_name, birth_year, place, municipality,
                    nationality, death_year, death_place, fate, circumstances,
                    id_number, file_name, page, column))


def parse(components: Sequence[str], *, verbose: bool = False) -> int:
    emit.ensure_dir(OUTDIR)
    total = 0
    with open(TSV_PATH, "w", encoding="utf8") as out:
        for component in components:
            count = 0
            for row in parse_component(component):
                out.write(row + "\n")
                count += 1
            total += count
            print(f"  {component:<4} {count:>8,} records")
    print(f"[mg64] {total:,} records written to {TSV_PATH}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0],
                                     formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog=__doc__)
    parser.add_argument("stage", choices=("download", "extract", "parse"))
    parser.add_argument("-c", "--component", action="append", choices=COMPONENTS,
                        help="restrict to one or more components (default: all)")
    parser.add_argument("-o", "--old-site", action="store_true",
                        help="use the pre-2024 URLs the published results came from")
    parser.add_argument("-a", "--archive", action="store_true",
                        help="fetch from web.archive.org")
    parser.add_argument("-w", "--overwrite", action="store_true")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args(argv)

    components = tuple(args.component or COMPONENTS)
    if args.stage == "download":
        return download(components, new_site=not args.old_site,
                        archive=args.archive, overwrite=args.overwrite,
                        verbose=args.verbose)
    if args.stage == "extract":
        return extract(components, verbose=args.verbose)
    return parse(components, verbose=args.verbose)


if __name__ == "__main__":
    sys.exit(main())
