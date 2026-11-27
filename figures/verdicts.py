# -*- coding: utf-8 -*-
"""Figure: what each cross-reference source says about the pairs it can check.

    python3 -m figures.verdicts

The visual form of the inventory table's last column.  One horizontal stacked
bar per cross-reference source, in the inventory's order: the checkable pairs
in which the source agrees with the camp placement, names another place of
death, states a survival, and so on.

Two things the drawing has to keep true.  First, each pair is counted once
per source that checks it (not once per evidence record, which would count
twice a record reaching both sides of a pair): a pair
checked by two sources appears once under each, so the bars do not sum to any
pair-level figure and must not be captioned as if they did.  Second, no verdict is right or wrong
here -- "names another place" is a statement a source makes, not an error one
commits, so the segment is drawn and counted exactly like the agreeing one.

The bars are to scale against each other, which is itself the point: one
community register carries most of the disagreeing evidence, and a reader of
the table's column sees that only by comparing digits.

Every number is read from ``verifiability_stats.json``; nothing is recomputed.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

import matplotlib.patches as mpatches

from figures import base

#: The verdicts, in stacking order, with color and hatch.  The vocabulary and
#: the order are the report's; "silent" is gray because it is an absence of a
#: statement, not a statement.
VERDICTS: Tuple[Tuple[str, str, str, str], ...] = (
    # Not green/red: see the note in figures.verifiability.VERDICTS.
    ("agrees_camp", "states a death at the Jasenovac sites", base.BLUE, ""),
    ("names_other_place", "names another place of death", base.YELLOW, "xx"),
    ("states_survived", "states the person survived", base.PURPLE, "\\\\"),
    # a date the person was alive, after the stated death
    ("attests_life_after_the_stated_death", "dates the person alive after the stated death",
     base.CYAN, ".."),
    # at the camp, but no death stated there (a roster)
    ("places_the_person_at_the_camp", "at the camp, no death stated",
     base.PALE_BLUE, "||"),
    ("silent_on_the_death", "states nothing about the death", base.GRAY, ""),
)

#: The cross-reference sources in the inventory table's order, so the figure
#: and the table can be read against each other row for row.
ORDER: Tuple[str, ...] = ("miletic", "romano", "cendo", "pizzuti",
                          "auschwitz", "hbl", "zbl", "znaci",
                          "tulekovic", "lukic", "dizdarevic", "baic", "miljkovic")


def rows(stats: Dict) -> List[Tuple[str, Dict[str, int], int]]:
    """``(source, verdict counts)`` per source, in the inventory order.

    A source in the stats file but not in :data:`ORDER` is appended at the
    end rather than dropped, so a source added later shows up as an extra row
    instead of not showing up.
    """
    per_source = stats["per_source"]
    named = [s for s in ORDER if s in per_source]
    extra = sorted(s for s in per_source if s not in ORDER)
    return [(s, per_source[s]["verdicts"], int(per_source[s]["pairs_checked"]))
            for s in named + extra]


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = base.parser(__doc__).parse_args(argv)
    paths, _ = base.context(args)
    stats = base.load_stats(paths, "verifiability")
    data = rows(stats)
    withheld = {s: bool(row.get("withheld_as_a_check"))
                for s, row in stats["per_source"].items()}

    base.apply_style()
    import matplotlib.pyplot as plt
    height = 1.6 + 0.3 * len(data)
    fig, ax = plt.subplots(figsize=(base.TEXT_WIDTH_IN, height),
                           layout="constrained")
    ys = list(range(len(data)))
    for y, (_source, verdicts, total) in zip(ys, data):
        left = 0
        for key, _label, color, hatch in VERDICTS:
            value = int(verdicts.get(key) or 0)
            ax.barh(y, value, left=left, height=0.62, color=color,
                    hatch=hatch, edgecolor="black", linewidth=0.4, zorder=2)
            left += value
        if withheld.get(_source):
            ax.text(8, y, "withheld as a check: may repeat the 1964 register",
                    ha="left", va="center", fontsize=6.5, style="italic",
                    color="#777777")
        ax.text(1.005, y, f"{total:,}", transform=ax.get_yaxis_transform(),
                ha="left", va="center", fontsize=6.5, color=base.DARK)
    ax.text(1.005, -0.85, "pairs", transform=ax.get_yaxis_transform(),
            ha="left", va="center", fontsize=6.5, style="italic",
            color="#777777")
    ax.set_yticks(ys)
    ax.set_yticklabels([base.SOURCE_SHORT.get(s, s) for s, _v, _t in data])
    ax.invert_yaxis()
    ax.set_ylim(len(data) - 0.4, -0.6)
    ax.set_xlabel("checkable pairs, each counted once per source that checks it")
    base.thousands(ax, "x")
    ax.grid(axis="x", color="#EEEEEE", linewidth=0.6, zorder=0)
    ax.set_axisbelow(True)

    handles = [mpatches.Patch(facecolor=color, hatch=hatch, edgecolor="black",
                              linewidth=0.4, label=label)
               for _key, label, color, hatch in VERDICTS]
    fig.legend(handles=handles, loc="outside lower center", ncol=2,
               frameon=False, fontsize=7.5)
    base.save(fig, base.out_path(args, "verdicts.png"), verbose=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
