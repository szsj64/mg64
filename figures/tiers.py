# -*- coding: utf-8 -*-
"""Figure: what the pairs of the principal linkage actually rest on.

    python3 -m figures.tiers

Two horizontal bars, both to scale over the same 43,379 pairs, so that the two
partitions of the linkage can be compared by eye.

The upper bar: the corroboration tiers
--------------------------------------
Every pair shares the folded name; the tier is how many of the three
corroborating fields the list stated and the linkage agreed on.  The bar runs
from three fields down to none, so the segment to distrust -- the pairs
resting on the bare name -- sits at the visible right-hand end rather than
being an entry in a sentence.  Each segment carries its count.

The lower bar: the alternative readings
---------------------------------------
The same pairs split the other way: the ones formed through a reading the
Jasenovac list itself marks as contested, against the rest.  The two bars are
deliberately the same width because they are the same pairs, and a reader who
sees the second partition drawn under the first cannot mistake the two for
different linkages.

Every number is read from ``aggregate_stats.json``; nothing is recomputed.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

import matplotlib.patches as mpatches

from figures import base

#: The tiers in drawing order, most corroborated first, with color and hatch.
#:
#: A **sequential ramp**, not four unrelated hues: the tiers are ordered, and
#: an ordered quantity drawn in categorical colors makes the reader learn a
#: legend to recover an order the data already has.  Dark is more
#: corroboration.  Deliberately not green-to-red -- more corroborating fields
#: is more evidence, not a better person or a truer record, and the green/red
#: ramp would say the latter.
TIER_STYLE: Tuple[Tuple[str, str, str, str], ...] = (
    ("3", "all three corroborating fields", "#1F4E79", ""),
    ("2", "two fields", "#4477AA", ""),
    ("1", "one field", "#88AACC", "//"),
    ("0", "the folded name alone", "#C8D8E8", "xx"),
)


def tiers(stats: Dict) -> List[Tuple[str, int]]:
    """``(tier, count)`` best tier first, straight from the published counts."""
    counts = stats["corroboration"]["fields_the_list_stated_and_the_linkage_agreed_on"]
    return [(key, int(counts[key])) for key, _label, _c, _h in TIER_STYLE]


def alternative(stats: Dict) -> Tuple[int, int]:
    """``(via an alternative reading, total pairs)``, both as published."""
    linkage = stats["linkage"]
    return (int(linkage["pairs_resting_on_an_alternative_reading"]),
            int(linkage["pairs"]))


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = base.parser(__doc__).parse_args(argv)
    paths, _ = base.context(args)
    stats = base.load_stats(paths, "aggregate")
    tier_rows = tiers(stats)
    via_alt, total = alternative(stats)

    base.apply_style()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(base.TEXT_WIDTH_IN, 2.4),
                           layout="constrained")

    left = 0
    #: Segments too thin to label inside, kept for the leader lines below.
    #: The smallest is 47 of 43,379 -- about one pixel at this width -- so
    #: without a leader it is a legend entry pointing at nothing, and it is
    #: the tier the paper explicitly asks a reader to be able to set aside.
    slivers: List[Tuple[float, int, str]] = []
    for (tier, count), (_k, label, color, hatch) in zip(tier_rows, TIER_STYLE):
        ax.barh(1, count, left=left, height=0.55, color=color, hatch=hatch,
                edgecolor="black", linewidth=0.4, zorder=2)
        if count > total * 0.08:
            ax.text(left + count / 2, 1, f"{count:,}", ha="center",
                    va="center", fontsize=7.5, color="white" if tier == "3"
                    else base.DARK, zorder=3)
        else:
            slivers.append((left + count / 2, count, label))
        left += count

    # Leader lines, stacked so two labels a few hundred pairs apart do not
    # collide.  Same device as figures.verifiability uses for its own slivers.
    # Each leader runs right from its label, then down to its sliver; the
    # left sliver's label is the lower one, so the two never cross (run
    # diagonally, the upper one would strike the lower label).
    if slivers:
        x_text = min(x for x, _c, _l in slivers) - total * 0.03
    for index, (x, count, label) in enumerate(slivers):
        y_text = 1.70 + 0.34 * index
        ax.annotate(f"{count:,}  {label}", xy=(x, 1.29), xytext=(x_text, y_text),
                    ha="right", va="center", fontsize=7.2, color=base.DARK,
                    annotation_clip=False, zorder=4,
                    arrowprops=dict(arrowstyle="-", linewidth=0.5,
                                    color="#666666", shrinkA=2, shrinkB=0,
                                    connectionstyle="angle,angleA=0,angleB=90,rad=0"))

    ax.barh(0, via_alt, left=0, height=0.55, color=base.PURPLE, hatch="\\\\",
            edgecolor="black", linewidth=0.4, zorder=2)
    ax.barh(0, total - via_alt, left=via_alt, height=0.55, color=base.GRAY,
            edgecolor="black", linewidth=0.4, zorder=2)
    ax.text(via_alt / 2, 0, f"{via_alt:,}", ha="center", va="center",
            fontsize=7.5, color="white", zorder=3)
    ax.text(via_alt + (total - via_alt) / 2, 0, f"{total - via_alt:,}",
            ha="center", va="center", fontsize=7.5, color=base.DARK, zorder=3)

    ax.set_yticks([1, 0])
    ax.set_yticklabels(["corroboration\ntiers", "variant\nreadings"])
    ax.set_ylim(-0.6, 2.5)
    ax.set_xlim(0, total)
    ax.set_xlabel(f"the {total:,} pairs of the principal linkage, to scale")
    base.thousands(ax, "x")
    ax.grid(axis="x", color="#EEEEEE", linewidth=0.6, zorder=0)
    ax.set_axisbelow(True)

    handles = [mpatches.Patch(facecolor=c, hatch=h, edgecolor="black",
                              linewidth=0.4, label=label)
               for _k, label, c, h in TIER_STYLE]
    # "variant reading" is the paper's defined term (Section 2.1); the gray
    # segment has its own entry, so no part of the bar is left unexplained
    handles.append(mpatches.Patch(facecolor=base.PURPLE, hatch="\\\\",
                                  edgecolor="black", linewidth=0.4,
                                  label="formed through a variant reading"))
    handles.append(mpatches.Patch(facecolor=base.GRAY, edgecolor="black",
                                  linewidth=0.4, label="formed without one"))
    fig.legend(handles=handles, loc="outside lower center", ncol=3,
               frameon=False, fontsize=7.5)
    base.save(fig, base.out_path(args, "tiers.png"), verbose=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
