"""Write the principal linkage as an identifier-only concordance (S1 File).

    python3 -m paper.concordance -o PATH.csv        # from code/, after run_all

One row per pair of the principal linkage (the Jasenovac list against the 1964
register), carrying only public locators: the list record's PersonId at the
United States Holocaust Memorial Museum, and the register entry's number with
the file, page, and column of the Museum of Genocide Victims' PDFs it is printed
in.  No name, date, place, or other personal field is written, so the file is
not a register of the dead; anyone can look each pair up in the two public
sources.  The one derived column, where the register places the death, uses the
same classifier as every analysis, so its counts can be checked against the
paper (47,360 / 2,484 / 457).
"""
import argparse
import csv
import json
import os
import re
import sys
from collections import Counter

from analysis.corpus import Corpus
from analysis.paths import Paths
from linkkit import campplace

PLACE_WORDS = {"camp": "Jasenovac sites", "elsewhere": "another place", "none": "no place"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-o", "--out", required=True, help="the CSV to write")
    args = ap.parse_args(argv)

    corpus = Corpus()
    jms = {r["record_id"]: r for r in corpus.jms()}
    mg64 = {r["record_id"]: r for r in corpus.mg64()}
    pairs = os.path.join(Paths(None).root, "analysis", "pairs", "jms__mg64.jsonl")

    rows, kinds = [], Counter()
    with open(pairs, encoding="utf-8") as fh:
        for line in fh:
            pair = json.loads(line)
            if "l" not in pair:
                continue                      # the header line
            left, right = jms[pair["l"]], mg64[pair["r"]]
            person_id = re.search(r"PersonId=(\d+)", left["link"]).group(1)
            extra = right["extra"]
            kind = campplace.classify_place(str(right.get("death_place", "")).strip())
            kinds[kind] += 1
            rows.append([len(rows) + 1, person_id, extra["id_number"], extra["file"],
                         extra["page"], extra["column"], PLACE_WORDS[kind]])

    with open(args.out, "w", newline="", encoding="utf-8") as fh:
        out = csv.writer(fh)
        out.writerow(["pair", "ushmm_person_id", "register_entry", "register_file",
                      "register_page", "register_column", "register_death_place"])
        out.writerows(rows)
    print(f"wrote {args.out}: {len(rows):,} pairs; register death place:",
          ", ".join(f"{PLACE_WORDS[k]} {v:,}" for k, v in sorted(kinds.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
