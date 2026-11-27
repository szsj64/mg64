# -*- coding: utf-8 -*-
"""Figure: every pair of the fifteen sources, linked by the study's own rule.

    python3 -m figures.linked_pairs

Every pair of sources is linked
under the cross-reference configuration and the linked records compared on the
death (``triangulate``, ``linked_pairs_all_against_all``).

Only the *firm* pairs are drawn: those agreeing on at least one of father's
name, birth year and birth place besides the name -- the paper's definition of
a pair worth checking.  A pair resting on the name alone is as likely two
namesakes as one person; drawn with them, Miletić against Auschwitz read 100%
of 524 where no firm pair exists at all.

Two panels:

* **top, the places of death** -- a full matrix, each pair of sources shown
  twice, mirrored, so that a source's row holds every one of its comparisons
  and the total at the right of the row is simply that row's sum (the counts
  ``triangulate``'s ``linked_pairs_by_source`` states, read from the build
  rather than added up here).  Each cell: of the firm pairs in which both
  records name a place of death, the number naming different places (the
  Jasenovac sites counting as one; a camp is a place of death only where the
  record states a death), and below it the share; the color is the share.
  The fates are not in the upper triangle: there a source's totals would sum
  an L across the diagonal -- the list's place total its column, its fate
  total its row -- and half the matrix would be spent on fates that only 44 of
  the 105 pairs of sources can compare at all;
* **bottom, the fates** -- the pairs of sources in which one record states a
  death and the other a survival at least once, ranked by share, with the
  count over the number compared.

A cell with no comparison is white with a dash, not drawn as zero: Pizzuti and
Miljković print no place of death, and most sources state no survival.  A cell
resting on fewer than :data:`FEW` comparisons is gray and prints in italic.  The color is
a single-hue sequential ramp, never red against green: a high value is a
difference between texts, not a finding against either source.
"""

from __future__ import annotations

from typing import Optional, Sequence

from figures import base

#: Fewer comparisons than this and a cell prints in italic.
FEW = 20

ORDER = ("jms", "mg64", "miletic", "romano", "cendo", "pizzuti", "auschwitz",
         "hbl", "zbl", "znaci", "tulekovic", "lukic", "dizdarevic", "baic",
         "miljkovic")


def _cell(stats, a, b):
    key = f"{a}__{b}" if f"{a}__{b}" in stats else f"{b}__{a}"
    return stats[key]["firm"]


def _values(c, below: bool):
    if below:
        return int(c["places_differ"]), int(c["places_comparable"])
    return int(c["fates_differ"]), int(c["fates_comparable"])


def _matrix(ax, stats, ramp, mode: str, totals=None):
    from matplotlib.patches import Rectangle
    n = len(ORDER)
    for i, row in enumerate(ORDER):
        for j, col in enumerate(ORDER):
            x, y = j, n - 1 - i
            if i == j:
                ax.add_patch(Rectangle((x, y), 1, 1, facecolor="#DDDDDD",
                                       edgecolor="white", linewidth=0.8))
                continue
            num, den = _values(_cell(stats, row, col), True)
            if den == 0:
                ax.add_patch(Rectangle((x, y), 1, 1, facecolor="white",
                                       edgecolor="#E4E4E4", linewidth=0.6))
                ax.text(x + 0.5, y + 0.5, "–", ha="center", va="center",
                        fontsize=6, color="#AAAAAA")
                continue
            # One reading per cell: a quarter-inch cell holds one number
            # legibly, not two -- (a) the share, (b) the count; the number
            # compared follows from the two, and italic marks a small one.
            # Both readings in one cell: the count that differs,
            # and below it the share; the color is the share.  Two stacked
            # matrices left a quarter-inch cell, too small for either number.
            level = num / den
            top, bottom = f"{num:,}", f"{100 * level:.0f}%"
            # A cell on fewer than FEW comparisons is gray, not colored: on
            # the ramp "1 of 1" would be the darkest cell in the figure.
            few = den < FEW
            ax.add_patch(Rectangle((x, y), 1, 1,
                                   facecolor="#EFEFEF" if few else ramp(level),
                                   edgecolor="white", linewidth=0.8))
            ink = "white" if (level > 0.55 and not few) else base.DARK
            style = "italic" if few else "normal"
            # the principal pair, the paper's subject, picked out by a black
            # outline; its count in regular weight, as bold "2,256" would not
            # fit inside the outline
            main = {row, col} == {"jms", "mg64"}
            weight = "bold" if main else "normal"
            if main:
                # on the cell's own edges, above the purple frame: an inset
                # outline leaves the count too little width
                ax.add_patch(Rectangle((x, y), 1, 1, facecolor="none",
                                       edgecolor="black", linewidth=1.2, zorder=8))
            if bottom:
                # 5.6 pt: a cell is about 19 pt wide at the true text width,
                # and a bold "2,250" at 6 pt runs over its edges
                ax.text(x + 0.5, y + 0.63, top, ha="center", va="center",
                        fontsize=5.2 if main else 5.6, color=ink, style=style)
                ax.text(x + 0.5, y + 0.29, bottom, ha="center", va="center",
                        fontsize=5.0, color=ink, style=style)
            else:
                ax.text(x + 0.5, y + 0.5, top, ha="center", va="center",
                        fontsize=6.6, color=ink, style=style)
    width = n
    if totals is not None:
        # One summary column: the row's own sum, places only.
        x = n + 0.35
        ax.text(x + 0.85, n + 0.15, "row total:\nplaces differ", ha="center",
                va="bottom", fontsize=6.0, color=base.DARK)
        for i, row in enumerate(ORDER):
            y = n - 1 - i
            t = totals[row]
            num, den = int(t["places_differ"]), int(t["places_comparable"])
            ax.add_patch(Rectangle((x, y), 1.7, 1, facecolor="#F4F4F4",
                                   edgecolor="white", linewidth=0.8))
            text = f"{num:,}\nof {den:,}" if den else "–"
            ax.text(x + 0.85, y + 0.5, text, ha="center", va="center",
                    fontsize=5.0, color=base.DARK, linespacing=1.15,
                    fontweight="bold" if row == "jms" else "normal")
        width = n + 0.35 + 1.7
    labels = [base.SOURCE_SHORT.get(s, s) for s in ORDER]
    ax.set_xlim(0, width)
    ax.set_ylim(0, n)
    ax.set_xticks([k + 0.5 for k in range(n)])
    ax.set_xticklabels(labels, rotation=55, ha="right", fontsize=6.4)
    ax.set_yticks([n - 1 - k + 0.5 for k in range(n)])
    ax.set_yticklabels(labels, fontsize=6.4)
    ax.tick_params(length=0)
    for tick in list(ax.get_xticklabels()) + list(ax.get_yticklabels()):
        if tick.get_text() in (base.SOURCE_SHORT["jms"], base.SOURCE_SHORT["mg64"]):
            tick.set_fontweight("bold")
        if tick.get_text() == base.SOURCE_SHORT["jms"]:
            tick.set_color(base.PURPLE)
    # The Jasenovac list's row and column, every comparison with the list,
    # framed in the accent color.  Purple, not red:
    # the frame marks the subject, not a fault.
    from matplotlib.patches import Rectangle
    k = ORDER.index("jms")
    ax.add_patch(Rectangle((0, n - 1 - k), n, 1, facecolor="none",
                           edgecolor=base.PURPLE, linewidth=1.2, zorder=7))
    ax.add_patch(Rectangle((k, 0), 1, n, facecolor="none",
                           edgecolor=base.PURPLE, linewidth=1.2, zorder=7))
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.set_aspect("equal")


def fate_rows(stats):
    """``(a, b, differ, compared)`` for every pair of sources whose records
    ever set a death against a survival, ranked by share, then count."""
    rows = []
    for key, v in stats.items():
        a, b = key.split("__")
        d, c = int(v["firm"]["fates_differ"]), int(v["firm"]["fates_comparable"])
        if d:
            rows.append((a, b, d, c))
    # pairs on enough comparisons first, by share; the few-comparison ones
    # after them, so that "1 of 1" does not head the list
    return sorted(rows, key=lambda r: (r[3] < FEW, -r[2] / r[3], -r[2]))


def _fates(ax, rows):
    names = base.SOURCE_SHORT
    order = {s: k for k, s in enumerate(ORDER)}
    ys = list(range(len(rows)))[::-1]
    for y, (a, b, d, c) in zip(ys, rows):
        a, b = sorted((a, b), key=order.get)
        share = d / c
        few = c < FEW
        ax.barh(y, share, height=0.62, color="#DDDDDD" if few else base.BLUE,
                edgecolor="black", linewidth=0.4, zorder=3)
        list_pair = "jms" in (a, b)
        ax.text(-0.015, y, f"{names.get(a, a)} \u2013 {names.get(b, b)}",
                ha="right", va="center", fontsize=6.2,
                color=base.PURPLE if list_pair else base.DARK,
                fontweight="bold" if list_pair else "normal")
        ax.text(share + 0.012, y, f"{d:,} of {c:,}", ha="left", va="center",
                fontsize=6.0, color=base.DARK, style="italic" if few else "normal")
    ax.set_xlim(0, 1.18)
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.set_yticks([])
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_xticklabels(["0%", "25%", "50%", "75%", "100%"], fontsize=6.2)
    ax.set_xlabel("share of the pairs comparing a fate in which one record states "
                  "a death and the other a survival", fontsize=6.6)
    ax.grid(axis="x", color="#EEEEEE", linewidth=0.6, zorder=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = base.parser(__doc__).parse_args(argv)
    paths, _ = base.context(args)
    tri = base.load_stats(paths, "triangulate")
    stats = tri["linked_pairs_all_against_all"]
    totals = tri["linked_pairs_by_source"]
    fates = fate_rows(stats)

    base.apply_style()
    import matplotlib.pyplot as plt
    from matplotlib import colors as mcolors

    ramp = mcolors.LinearSegmentedColormap.from_list(
        "ramp", ["#F2F5FA", base.PALE_BLUE, base.BLUE, "#223E5C"])
    # 8.1 in tall: the Interact text block is 650 pt (9.0 in), and the cells
    # need the height -- at 1.32 x the width a cell is 14 pt and "2,256" does
    # not fit
    fig = plt.figure(figsize=(base.TEXT_WIDTH_IN, 8.1))
    grid = fig.add_gridspec(2, 2, height_ratios=[20, 0.5 * len(fates) + 2.6],
                            width_ratios=[0.36, 1.0], hspace=0.42, wspace=0.0)
    ax = fig.add_subplot(grid[0, :])
    _matrix(ax, stats, ramp, "places", totals)
    ax.set_title(
        "(a) places of death: in each cell, the linked pairs naming different "
        "places (the Jasenovac sites as one),\nand below it their share of those "
        "compared (color); each pair of sources appears twice, mirrored",
        fontsize=7.0, loc="left", pad=26)
    axf = fig.add_subplot(grid[1, 1])
    _fates(axf, fates)
    axf.set_title(f"(b) fates: the {len(fates)} pairs of sources in which a death "
                  "is ever set against a survival", fontsize=7.0, loc="left",
                  x=-0.56, pad=8)
    fig.text(0.02, 0.005,
             f"Pairs agreeing on at least one field besides the name. "
             f"Gray, italic: fewer than {FEW} compared. A dash: nothing to compare.",
             fontsize=6.2, color=base.DARK, ha="left", va="bottom")
    base.save(fig, base.out_path(args, "linked_pairs.png"), verbose=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
