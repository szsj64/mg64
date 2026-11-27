# -*- coding: utf-8 -*-
"""Figure: the places named most often where linked records disagree.

    python3 -m figures.disputed_places

Over the same linked pairs as the
all-against-all comparison (firm pairs: agreeing on at least one field besides
the name), every pair whose two records name different places of death, and
the places those pairs name, on either side -- in three scopes, one panel each:

* all 105 pairs of sources;
* the pairs without the Jasenovac list;
* the pairs without either principal list.

A place counts once per differing pair that names it.  The Jasenovac sites
count as one place, as in the comparison itself; spellings of one named
country or camp are merged by the reviewed ``linkkit/place_variants.txt``,
every other spelling counted as printed.  Every number is read from
``triangulate``'s ``places_named_where_linked_records_disagree``.
"""

from __future__ import annotations

from typing import Optional, Sequence

from figures import base

#: How many places each panel shows.
TOP = 12

PANELS = (
    ("all_pairs_of_sources", "(a) all pairs of sources"),
    ("without_the_jasenovac_list", "(b) without the Jasenovac list"),
    ("without_either_principal_list", "(c) without the list or the register"),
)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = base.parser(__doc__).parse_args(argv)
    paths, _ = base.context(args)
    stats = base.load_stats(paths, "triangulate")[
        "places_named_where_linked_records_disagree"]

    base.apply_style()
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 3, figsize=(base.TEXT_WIDTH_IN, 3.3))
    fig.subplots_adjust(left=0.15, right=0.99, top=0.82, bottom=0.13, wspace=1.0)
    for ax, (scope, title) in zip(axes, PANELS):
        block = stats[scope]
        rows = block["most_named"][:TOP]
        total = int(block["pairs_whose_places_differ"])
        ys = list(range(len(rows)))[::-1]
        top = max(int(r["pairs"]) for r in rows)
        for y, r in zip(ys, rows):
            sites = r["place"] == "the Jasenovac sites"
            n = int(r["pairs"])
            ax.barh(y, n, height=0.66, color=base.PURPLE if sites else base.BLUE,
                    edgecolor="black", linewidth=0.4, zorder=3)
            # the count, and beside it the dispute RATE -- of the pairs naming
            # the place that compare a place at all, the share that differ --
            # so a place named often is not read as a place disputed often
            rate = r.get("dispute_rate_pct")
            label = f"{n:,}" + (f" ({float(rate):.0f}%)" if rate is not None else "")
            ax.text(n + top * 0.03, y, label, va="center", ha="left",
                    fontsize=5.8, color=base.DARK)
        ax.set_yticks(ys)
        # "Jasenovac sites" on the axis: the full "the Jasenovac sites" ran
        # into the next panel's counts
        ax.set_yticklabels(["Jasenovac sites" if r["place"] == "the Jasenovac sites"
                            else r["place"] for r in rows], fontsize=6.2)
        for tick, r in zip(ax.get_yticklabels(), rows):
            if r["place"] == "the Jasenovac sites":
                tick.set_color(base.PURPLE)
                tick.set_fontweight("bold")
        ax.set_xlim(0, top * 1.95)
        ax.set_ylim(-0.6, len(rows) - 0.4)
        ax.tick_params(axis="x", labelsize=6.0)
        base.thousands(ax, "x")
        ax.grid(axis="x", color="#EEEEEE", linewidth=0.6, zorder=0)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.set_title(f"{title}\n{total:,} pairs whose places differ",
                     fontsize=6.8, loc="left", x=-0.58)
    fig.text(0.01, 0.01, "pairs whose places differ naming the place, on either side "
             "(in brackets: their share of all pairs naming it)",
             fontsize=6.4, color=base.DARK, ha="left", va="bottom")
    base.save(fig, base.out_path(args, "disputed_places.png"), verbose=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
