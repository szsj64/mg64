# -*- coding: utf-8 -*-
"""Figure: which sources the Jasenovac list drew on, and what that does to a check.

    python3 -m figures.provenance

The paper counts a pair as checked only by a source
independent of both lists, and two of its larger changes (CENDO, the Vrginmost
book) came from finding that a source was not.  This diagram shows the rule
at a glance: the list at the center, every other source around it, and an
arrow from the list to each source its entries cite, labeled with the number
of entries that cite it and colored by what the study does about it
(``verifiability``, ``the_list_cites``, counted with the very tag rules that
withhold the checks).

* dark -- the register, the other principal list: the comparison itself;
* yellow -- withheld as a check for the entries that cite it;
* purple -- the Vrginmost book, withheld altogether; a dashed purple arrow
  from the register says why: the book may draw on the register's own data
  (the one arrow that runs the other way, so its own legend entry);
* no arrow, blue -- no entry cites the source: a check wherever it reaches.
  znaci.org's arrow counts the entries citing one of its four rosters' books
  (``verifiability.CITED_ROSTER_BY_TAG``), withheld only against that roster.

The arrows say an entry names a source, not what it took from it.
"""

from __future__ import annotations

import math
from typing import Optional, Sequence

from figures import base

AROUND = ("mg64", "miletic", "romano", "cendo", "pizzuti", "auschwitz", "hbl",
          "zbl", "znaci", "tulekovic", "lukic", "dizdarevic", "baic", "miljkovic")


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = base.parser(__doc__).parse_args(argv)
    paths, _ = base.context(args)
    cites = base.load_stats(paths, "verifiability")["the_list_cites"]

    base.apply_style()
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyArrowPatch

    fig, ax = plt.subplots(figsize=(base.TEXT_WIDTH_IN, 5.6))
    ax.set_xlim(-1.45, 1.45)
    ax.set_ylim(-1.18, 1.18)
    ax.set_aspect("equal")
    ax.axis("off")

    def node(x, y, text, face, ink="black", bold=False):
        return ax.text(x, y, text, ha="center", va="center", fontsize=7.2,
                       color=ink, fontweight="bold" if bold else "normal", zorder=5,
                       bbox=dict(boxstyle="round,pad=0.35", facecolor=face,
                                 edgecolor="#555555", linewidth=0.6))

    center = node(0, 0, "Jasenovac\nMemorial Site list", "#E8E8E8", bold=True)
    radius = 0.98
    positions = {}
    for k, source in enumerate(AROUND):
        angle = math.pi / 2 - 2 * math.pi * k / len(AROUND)
        positions[source] = (radius * math.cos(angle) * 1.32, radius * math.sin(angle))

    color = {"the other principal list": base.DARK,
              "withheld for the entries that cite it": base.YELLOW,
              "withheld altogether: may repeat the register": base.PURPLE}
    for source in AROUND:
        x, y = positions[source]
        row = cites[source]
        n = int(row["entries_citing_it"])
        treatment = row["as_a_check"]
        face = ("#E8E8E8" if source == "mg64" else
                base.PALE_BLUE if treatment == "a check wherever it reaches" else "#F6EFCB")
        node(x, y, base.SOURCE_SHORT.get(source, source), face)
        if n:
            arrow = FancyArrowPatch((0, 0), (x, y), arrowstyle="-|>", mutation_scale=9,
                                    shrinkA=26, shrinkB=16, linewidth=1.0 + 1.6 * math.log10(1 + n) / 5,
                                    color=color.get(treatment, base.DARK), zorder=2)
            ax.add_patch(arrow)
            ax.text(0.58 * x, 0.58 * y, f"{n:,}", ha="center", va="center",
                    fontsize=6.4, zorder=6,
                    bbox=dict(boxstyle="square,pad=0.15", facecolor="white",
                              edgecolor="none"))
    # the Vrginmost book may repeat the register's own data
    bx, by = positions["baic"]
    rx, ry = positions["mg64"]
    ax.add_patch(FancyArrowPatch((rx, ry), (bx, by), arrowstyle="-|>", mutation_scale=9,
                                 shrinkA=16, shrinkB=26, linewidth=1.0, linestyle="--",
                                 color=base.PURPLE, connectionstyle="arc3,rad=-0.35",
                                 zorder=2))
    handles = [
        plt.Line2D([], [], color=base.DARK, linewidth=1.6,
                   label="the other principal list: the comparison itself"),
        plt.Line2D([], [], color=base.YELLOW, linewidth=1.6,
                   label="withheld as a check for the entries that cite it"),
        plt.Line2D([], [], color=base.PURPLE, linewidth=1.6,
                   label="withheld altogether, for every entry"),
        plt.Line2D([], [], color=base.PURPLE, linewidth=1.2, linestyle="--",
                   label="dashed: the book may draw on the register's data"),
        plt.Line2D([], [], marker="s", linestyle="none", markersize=7,
                   markerfacecolor=base.PALE_BLUE, markeredgecolor="#555555",
                   label="cited by no entry: a check wherever it reaches"),
    ]
    ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, -0.11),
              ncol=2, fontsize=6.6, frameon=False)
    ax.text(-1.45, 1.16, "solid arrows: list entries citing the source (number on the arrow)",
            fontsize=6.8, ha="left", va="top", color=base.DARK)
    base.save(fig, base.out_path(args, "provenance.png"), verbose=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
