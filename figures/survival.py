# -*- coding: utf-8 -*-
"""Figure: which sources ever state that a person survived.

    python3 -m figures.survival

The visual form of one sentence the paper cannot afford to have misread: a
compilation of the dead is silent about the living, which is not the same as
listing them as dead.  One 100% stacked bar per source, over every record the
source holds: the records stating a death, the records stating a survival,
and the records stating neither.

Only five of the fifteen sources ever state a survival (CENDO, Pizzuti, the
znaci.org rosters, Dizdarević and the Miletić rosters), and a
record giving only the year of a death is drawn as stating one, as the verdicts
read it.  For the rest the survival
segment does not exist -- not because everyone in them died, but because their
vocabulary has no way to say otherwise, and that asymmetry is what the figure
is for.  The record count is printed at the end of every row so that a share
computed over three thousand records is visibly not one computed over six
hundred thousand.

Shares are drawn rather than counts because the sources span three orders of
magnitude and a count would show nothing but the 1964 register.  Every number
is read from ``triangulate_stats.json``; nothing is recomputed.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

import matplotlib.patches as mpatches

from figures import base

#: The three statements a record can make, in stacking order.
STATES: Tuple[Tuple[str, str, str, str], ...] = (
    ("states_a_death", "states a death", base.BLUE, ""),
    # Not green: a survival is not the happy answer, it is another statement
    # a source makes, and the paper takes no position on which is right.
    ("states_a_survival", "a survival, stated or inferred", base.CYAN, "\\\\"),
    ("states_neither", "states neither", base.GRAY, ""),
)

#: All fifteen sources, the two principal lists first, then the inventory order.
ORDER: Tuple[str, ...] = ("jms", "mg64", "miletic", "romano", "cendo",
                          "pizzuti", "auschwitz", "hbl", "zbl", "znaci",
                          "tulekovic", "lukic", "dizdarevic", "baic", "miljkovic")


def rows(stats: Dict) -> List[Tuple[str, int, Dict[str, int]]]:
    """``(source, records, statement counts)`` per source, in fixed order.

    A source in the stats but not in :data:`ORDER` is appended rather than
    dropped, and the shares are computed from the published counts by
    division only -- the one arithmetic a figure is allowed.
    """
    per = stats["survival_statements_by_dataset"]
    named = [s for s in ORDER if s in per]
    extra = sorted(s for s in per if s not in ORDER)
    return [(s, int(per[s]["records"]),
             {key: int(per[s][key]) for key, _l, _c, _h in STATES})
            for s in named + extra]


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = base.parser(__doc__).parse_args(argv)
    paths, _ = base.context(args)
    stats = base.load_stats(paths, "triangulate")
    data = rows(stats)

    base.apply_style()
    import matplotlib.pyplot as plt
    height = 1.6 + 0.28 * len(data)
    fig, ax = plt.subplots(figsize=(base.TEXT_WIDTH_IN, height),
                           layout="constrained")
    ys = list(range(len(data)))
    for y, (_source, records, counts) in zip(ys, data):
        left = 0.0
        for key, _label, color, hatch in STATES:
            share = 100.0 * counts[key] / records if records else 0.0
            ax.barh(y, share, left=left, height=0.6, color=color, hatch=hatch,
                    edgecolor="black", linewidth=0.4, zorder=2)
            left += share
        ax.text(1.005, y, f"{records:,}", transform=ax.get_yaxis_transform(),
                ha="left", va="center", fontsize=6.5, color=base.DARK)
    ax.text(1.005, -0.85, "records", transform=ax.get_yaxis_transform(),
            ha="left", va="center", fontsize=6.5, style="italic",
            color="#777777")
    ax.set_yticks(ys)
    ax.set_yticklabels([base.SOURCE_SHORT.get(s, s) for s, _, _ in data])
    ax.invert_yaxis()
    ax.set_ylim(len(data) - 0.4, -0.6)
    ax.set_xlim(0, 100)
    ax.set_xlabel("share of the source's records (%)")
    ax.grid(axis="x", color="#EEEEEE", linewidth=0.6, zorder=0)
    ax.set_axisbelow(True)

    handles = [mpatches.Patch(facecolor=c, hatch=h, edgecolor="black",
                              linewidth=0.4, label=label)
               for _k, label, c, h in STATES]
    fig.legend(handles=handles, loc="outside lower center", ncol=3,
               frameon=False, fontsize=7.5)
    base.save(fig, base.out_path(args, "survival.png"), verbose=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
