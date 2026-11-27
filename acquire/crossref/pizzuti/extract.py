#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import argparse
import json
import os
import re
import sys
from html.parser import HTMLParser

FIELD_NAMES = [
    "Cognome",
    "Nome",
    "M/F",
    "Paternità",
    "Maternità",
    "Luogo di nascita",
    "Nazione o Nazionalità",
    "Data di nascita",
    "Familiari",
    "In Italia a",
    "In Italia da",
    "Ultima località o campo di internamento",
    "Provincia",
    "Percorso di internamento",
    "Deportato/Esito",
    "Dopo la fuga e/o la liberazione a",
    "Fonti",
]


class TableParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.records = []
        self.in_data_row = False
        self.in_td = False
        self.in_comment = False
        self.current_cells = []
        self.current_cell_text = ""
        self.td_class = None
        self.skip_row = False
        self.row_has_link = False
        self.in_view_link = False

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)
        if tag == "tr":
            self.in_data_row = True
            self.current_cells = []
            self.skip_row = False
            self.row_has_link = False
        elif tag == "td" and self.in_data_row:
            self.td_class = attrs_dict.get("class", "")
            if self.td_class in ("dr", "sr"):
                self.in_td = True
                self.current_cell_text = ""
        elif tag == "a" and self.in_td:
            href = attrs_dict.get("href", "")
            if "a=view&recid=" in href:
                self.row_has_link = True
                self.in_view_link = True
                recid = re.search(r"recid=(\d+)", href)
                if recid:
                    self.current_cell_text = recid.group(1)
        elif tag == "br" and self.in_td:
            self.current_cell_text += " "
        elif tag == "b" and self.in_td:
            pass

    def handle_endtag(self, tag):
        if tag == "a" and self.in_view_link:
            self.in_view_link = False
        elif tag == "td" and self.in_td:
            self.in_td = False
            self.current_cells.append(self.current_cell_text.strip())
        elif tag == "tr" and self.in_data_row:
            self.in_data_row = False
            if self.row_has_link and len(self.current_cells) >= 18:
                self.records.append(self.current_cells)

    def handle_data(self, data):
        if self.in_td and not self.in_view_link:
            self.current_cell_text += data

    def handle_comment(self, data):
        pass


def parse_birth_date(date_str):
    """Extract birth year from date string like '23.11.1896' or '1896'."""
    if not date_str:
        return ""
    match = re.search(r"(\d{4})", date_str)
    if match:
        return match.group(1)
    return ""


def extract_records(html_dir, verbose=False):
    all_records = []
    html_files = sorted(
        [f for f in os.listdir(html_dir) if f.startswith("page_") and f.endswith(".html")],
        key=lambda x: int(re.search(r"(\d+)", x).group(1)),
    )

    for html_file in html_files:
        filepath = os.path.join(html_dir, html_file)
        with open(filepath, "rb") as f:
            raw = f.read()
        html_content = raw.decode("iso-8859-1")

        parser = TableParser()
        parser.feed(html_content)

        if verbose:
            print(f"{html_file}: {len(parser.records)} records")

        for cells in parser.records:
            recid = cells[0]
            record = {"recid": int(recid)}
            for i, field_name in enumerate(FIELD_NAMES):
                record[field_name] = cells[i + 1] if i + 1 < len(cells) else ""
            record["Godina rođenja"] = parse_birth_date(record.get("Data di nascita", ""))
            all_records.append(record)

    if verbose:
        print(f"Total records extracted: {len(all_records)}")

    return all_records


def main():
    parser = argparse.ArgumentParser(description="Extract records from downloaded HTML pages.")
    parser.add_argument("-d", "--html-dir", required=True, help="Directory with downloaded HTML pages.")
    parser.add_argument("-o", "--output", required=True, help="Output JSON file path.")
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose output.")
    args = parser.parse_args()

    # No pages, no output: an empty list written over an existing file is how
    # a build whose pages were never kept here would lose Pizzuti's records to
    # a failed offline download (the same hazard as in acquire.jms).
    records = (extract_records(args.html_dir, args.verbose)
               if os.path.isdir(args.html_dir) else [])
    if not records:
        print(f"no records in {args.html_dir}: {args.output} is left as it is",
              file=sys.stderr)
        return 1

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)

    if args.verbose:
        print(f"Output written to {args.output}")


if __name__ == "__main__":
    raise SystemExit(main())
