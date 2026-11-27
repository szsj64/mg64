"""Regenerate the bodies of the paper's three data tables from the build.

    python3 -m paper.paper_tables --tex PATH/main.tex            # rewrite in place
    python3 -m paper.paper_tables --tex PATH/main.tex --check    # exit 1 if stale

Run from ``code/`` (``env PYTHONPATH=. ...``).  Table 1 (tab:inventory) comes
from analysis.inventory_table's generated rows plus the DPd column from
verifiability's per-source verdicts; the matrix (tab:matrix) from link_all, the principal
linkage first and then alphabetically by source; the sensitivity table from sensitivity.
Only the rows between \\midrule and \\bottomrule of each table are replaced,
so captions and headings stay the authors'.  No number in these tables is
copied by hand (a hand-copied 5.61% for 5.68% is the class of error this
prevents), and the paper's data availability statement says the tables are
written by a script released with it.  The arguments are parsed, so an
unknown one is an error rather than a rewrite of the manuscript.
"""
import argparse
import json
import os
import re
import sys

from analysis.inventory_table import DEFAULT_TEX as GENERATED_DEFAULT
from analysis.paths import Paths

TEX = None
STATS = None
GENERATED = None


def n(x):
    return f"{x:,}".replace(",", "{,}")


def pct(x):
    return f"{x:.2f}"


def stats(name):
    with open(os.path.join(STATS, f"{name}_stats.json"), encoding="utf8") as fh:
        return json.load(fh)


def inventory_rows():
    per = stats("verifiability")["per_source"]
    rows = []
    with open(GENERATED, encoding="utf8") as fh:
        body = fh.read().split("\\midrule", 1)[1].split("\\bottomrule", 1)[0]
    for line in body.strip().splitlines():
        line = line.strip()
        source = re.match(r"\\texttt\{(\w+)\}", line).group(1)
        # a dash, not 0, for a source withheld as a check altogether: its 0
        # would read as a finding
        cell = "---" if (source in ("jms", "mg64")
                         or per[source].get("withheld_as_a_check")) else \
            str(per[source]["verdicts"]["names_other_place"])
        rows.append(line[:-len("\\\\")].rstrip() + f" & {cell} \\\\")
    return rows


def _matrix_order(link):
    """The principal linkage first, then each source alphabetically, its linkage
    with the Jasenovac list before its linkage with the register."""
    if link.name == "jms__mg64":
        return (0, "", 0)
    left, right = link.name.split("__")
    other = right if left == "jms" else left
    return (1, other, 0 if "jms" in (left, right) else 1)


def matrix_rows():
    from analysis.link_all import linkages
    per = stats("link_all")["linkages"]
    rows = []
    for link in sorted(linkages(), key=_matrix_order):
        s = per[link.name]
        left, right = link.name.split("__")
        rows.append(f"\\texttt{{{left}}}$\\times$\\texttt{{{right}}} & {n(s['links'])} & "
                    f"{n(s['distinct_left_linked'])} & {n(s['distinct_right_linked'])} & "
                    f"{n(s['links_via_alternative'])} & {n(s.get('links_via_name_part', 0))} & "
                    f"{n(s['links_where_the_death_places_differ'])} & "
                    f"{n(s['links_where_the_fates_differ'])} \\\\")
    return rows


SENSITIVITY = (
    ("no_name_normalization", "No name folding or sorting"),
    ("blanks_forgiven_on_the_list_side", "Register blanks not forgiven"),
    ("no_empty_fields", "No blank forgiven"),
    ("no_alternative_readings", "No variant readings"),
    ("base", "\\textbf{Base (this paper)}"),
    ("birth_year_tolerance_1", "Birth-year tolerance \\textpm1"),
    ("birth_year_tolerance_2", "Birth-year tolerance \\textpm2"),
    ("birth_year_tolerance_3", "Birth-year tolerance \\textpm3"),
    ("birth_year_tolerance_4", "Birth-year tolerance \\textpm4"),
    ("birth_year_tolerance_5", "Birth-year tolerance \\textpm5"),
    ("names_within_one_edit", "Names within one edit"),
)


def sensitivity_rows():
    v = stats("sensitivity")["variants"]
    rows = []
    for key, label in SENSITIVITY:
        s = v[key]
        cells = [n(s["pairs"]), pct(s["share_of_the_jasenovac_list_pct"]),
                 n(s["place_comparison"]["the_register_names_another_place"]),
                 pct(s["the_register_names_another_place_pct_of_those"]),
                 pct(s["pct_of_declared_links_found"]),
                 pct(s["pct_of_linked_records_that_declare_the_register"])]
        if key == "base":
            cells = [f"\\textbf{{{c}}}" for c in cells]
        rows.append(f"{label} & " + " & ".join(cells) + " \\\\")
    return rows


def replace(tex, label, rows):
    """Replace the rows between \\midrule and \\bottomrule of one table."""
    end = tex.index(f"\\label{{{label}}}")
    start = tex.rindex("\\begin{table}", 0, end)
    block = tex[start:end]
    mid = block.index("\\midrule") + len("\\midrule")
    bottom = block.index("\\bottomrule")
    # the last row may carry " \bottomrule" on its own line end
    new = block[:mid] + "\n" + "\n".join(rows) + " " + block[bottom:]
    return tex[:start] + new + tex[end:]


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tex", required=True, help="the manuscript whose tables to rewrite")
    ap.add_argument("--build", default=None,
                    help="build root (default: $JRL_BUILD, else ../build)")
    ap.add_argument("--generated", default=GENERATED_DEFAULT,
                    help="Table 1's rows as analysis.inventory_table wrote them")
    ap.add_argument("--check", action="store_true",
                    help="change nothing; exit 1 if any table differs from the build")
    return ap


def main(argv=None):
    global TEX, STATS, GENERATED
    args = build_parser().parse_args(argv)
    TEX, GENERATED = args.tex, args.generated
    STATS = Paths(args.build).analysis
    with open(TEX, encoding="utf8") as fh:
        tex = fh.read()
    out = tex
    for label, rows in (("tab:inventory", inventory_rows()),
                        ("tab:matrix", matrix_rows()),
                        ("tab:sensitivity", sensitivity_rows())):
        out = replace(out, label, rows)
    if args.check:
        if out != tex:
            print("stale: at least one table differs from the build")
            return 1
        print("all three tables match the build")
        return 0
    with open(TEX, "w", encoding="utf8") as fh:
        fh.write(out)
    print("rewrote the three tables in", TEX)
    return 0


if __name__ == "__main__":
    sys.exit(main())
