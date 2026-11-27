# -*- coding: utf-8 -*-
"""Figure: the Jasenovac list's own variant readings, and what they imply.

    python3 -m figures.variant_readings

Age heaping is a reason to
test a birth-year tolerance and not only a reason to distrust a round year: a
year rounded in one compilation may be exact in another, and the list keeps
both.  Three panels, every number read from the build:

* left -- for every entry whose birth date the compilers marked as contested
  and whose variant readings hold a second year, how far the nearest second
  reading lies from the printed year (``age_heaping``,
  ``the_list_s_variant_birth_years``).  One year apart is the single largest
  group, which is what Table 2's tolerances test;
* middle -- whether exactly one of the two readings is a round year, ending
  in 0 or 5, the years heaping produces, against what uniform terminal digits
  would give (a black tick);
* right -- how many list entries the study's own rule pairs with *another*
  entry of the same list, without and with the variant readings
  (``dq_audit``, ``the_jasenovac_list_against_itself``): the cost of the
  readings, in persons a linkage can no longer tell apart.

Nothing here says which reading is right; the figure counts readings.
"""

from __future__ import annotations

from typing import Optional, Sequence

from figures import base


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = base.parser(__doc__).parse_args(argv)
    paths, _ = base.context(args)
    years = base.load_stats(paths, "age_heaping")["the_list_s_variant_birth_years"]
    itself = base.load_stats(paths, "dq_audit")["the_jasenovac_list_against_itself"]

    base.apply_style()
    import matplotlib.pyplot as plt
    fig, (left, middle, right) = plt.subplots(
        1, 3, figsize=(base.TEXT_WIDTH_IN, 2.9),
        gridspec_kw={"width_ratios": [3.0, 1.25, 1.05]}, layout="constrained")

    # -- left: distance to the second reading ---------------------------------
    dist = years["distance_to_the_nearest_second_reading"]
    labels = list(dist)
    values = [int(dist[k]) for k in labels]
    ticks = [k if k != "more than 10" else ">10" for k in labels]
    xs = range(len(values))
    left.bar(xs, values, color=base.BLUE, edgecolor="black", linewidth=0.5, zorder=3)
    for x, v in zip(xs, values):
        left.annotate(f"{v:,}", (x, v), textcoords="offset points", xytext=(0, 2),
                      ha="center", va="bottom", fontsize=5.4, color=base.DARK,
                      rotation=90 if v < 4000 else 0)
    left.set_xticks(list(xs))
    left.set_xticklabels(ticks, fontsize=5.9)
    left.set_xlabel("years between printed and second reading", fontsize=7)
    left.set_ylabel("list entries")
    left.set_ylim(0, max(values) * 1.18)
    base.thousands(left, "y")
    left.grid(axis="y", color="#EEEEEE", linewidth=0.6, zorder=0)
    left.set_axisbelow(True)
    left.set_title(
        f"{int(years['entries_with_a_second_year_read']):,} of "
        f"{int(years['entries_with_a_contested_birth_date']):,} contested\n"
        "birth dates carry a second year", fontsize=8.5, loc="left")

    # -- middle: is one of the two a round year? ------------------------------
    rounding = years["rounding"]
    names = ["exactly one ends in 0 or 5", "both end in 0 or 5", "neither ends in 0 or 5"]
    shown = ["one", "both", "none"]
    colors = [base.YELLOW, base.PALE_BLUE, base.GRAY]
    vals = [int(rounding[n]) for n in names]
    middle.bar(range(3), vals, color=colors, edgecolor="black", linewidth=0.5, zorder=3)
    for x, v in enumerate(vals):
        middle.annotate(f"{v:,}", (x, v), textcoords="offset points", xytext=(0, 2),
                        ha="center", va="bottom", fontsize=6.0, color=base.DARK)
    # what the split would be if terminal digits were uniform (age_heaping
    # computes it per entry from the gap): a black tick on each bar, so the
    # excess is read against a null and not against nothing
    expected = years.get("rounding_expected_if_terminal_digits_were_uniform")
    if expected:
        exp = [int(expected[n]) for n in names]
        middle.hlines(exp, [x - 0.42 for x in range(3)], [x + 0.42 for x in range(3)],
                      colors="black", linewidth=1.4, zorder=4,
                      label="expected if digits were uniform")
        vals_top = max(vals + exp)
    else:
        vals_top = max(vals)
    middle.set_xticks(range(3))
    middle.set_xticklabels(shown, fontsize=6.2)
    middle.set_ylim(0, vals_top * 1.32)
    base.thousands(middle, "y")
    middle.grid(axis="y", color="#EEEEEE", linewidth=0.6, zorder=0)
    middle.set_axisbelow(True)
    middle.set_title("how many of the two\nend in 0 or 5", fontsize=8.5, loc="left")
    if expected:
        middle.text(0.02, 0.98, "black line: expected\nif digits were uniform",
                    transform=middle.transAxes, ha="left", va="top", fontsize=5.8,
                    color=base.DARK)

    # -- right: the list against itself ---------------------------------------
    without = itself["without_variant_readings"]
    with_ = itself["with_variant_readings"]
    entries = [int(without["entries"]), int(with_["entries"])]
    pairs = [int(without["pairs"]), int(with_["pairs"])]
    right.bar([0, 1], entries, width=0.62, color=[base.GRAY, base.BLUE],
              edgecolor="black", linewidth=0.5, zorder=3)
    right.set_xlim(-0.65, 1.65)
    for x, (e, p) in enumerate(zip(entries, pairs)):
        right.annotate(f"{e:,}\n{p:,} pairs", (x, e), textcoords="offset points",
                       xytext=(0, 2), ha="center", va="bottom", fontsize=6.0,
                       color=base.DARK)
    right.set_xticks([0, 1])
    right.set_xticklabels(["without", "with"], fontsize=6.2)
    right.set_xlabel("variant readings", fontsize=7)
    right.set_ylim(0, max(entries) * 1.3)
    base.thousands(right, "y")
    right.grid(axis="y", color="#EEEEEE", linewidth=0.6, zorder=0)
    right.set_axisbelow(True)
    right.set_title("entries the rule pairs\nwith another entry", fontsize=8.5, loc="left")

    base.save(fig, base.out_path(args, "variant_readings.png"), verbose=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
