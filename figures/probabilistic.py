# -*- coding: utf-8 -*-
"""Figure: the probabilistic cross-check, drawn.

    python3 -m figures.probabilistic

The paper runs a Fellegi--Sunter model over the same
candidates as a second opinion on the deterministic rule (``fs_crossref``).
Three panels, every number read from the build:

* **(a) match weights** -- for the principal linkage, what agreeing on each
  field adds to a pair's score and what disagreeing subtracts, in the model's
  own unit, the base-2 log likelihood ratio (``estimated_weights``).  The name
  carries nothing because every candidate already shares it: blocking is on
  the name;
* **(b) scores** -- the principal linkage's pairs at each score the model can
  give (``score_distribution``), stacked by whether the rule formed the pair
  on printed values or through a variant reading, with the two thresholds.
  The scores sit on a few dozen points, so the thresholds fall in empty gaps.
  The upper axis turns a score into the model's posterior probability of a
  match, from the match rate it estimated among the candidates
  (``estimated_match_rate``): P = lambda 2^s / (lambda 2^s + 1 - lambda);
* **(c) the model against the rule, linkage by linkage** -- the share of each
  linkage's pairs the model endorses (``endorsed_pct``).

Nothing here is a rate of correct matching: there are no labeled pairs, and
the model's posterior is the model's, under its own independence assumption.
"""

from __future__ import annotations

import re
from typing import Optional, Sequence

from figures import base

_LINE = re.compile(r"^(\w+) level (\d+)/(\d+): .*weight=([-+][\d.]+)$")
FIELDS = (("father", "father's name"), ("year", "birth year"),
          ("place", "birth place"), ("name", "name"))


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = base.parser(__doc__).parse_args(argv)
    paths, _ = base.context(args)
    fs = base.load_stats(paths, "fs_crossref")
    principal = fs["linkages"]["jms__mg64"]
    upper, lower = float(fs["thresholds"]["upper"]), float(fs["thresholds"]["lower"])

    weights = {}
    for line in principal["estimated_weights"]:
        m = _LINE.match(line.strip())
        if m:
            weights[(m.group(1), int(m.group(2)))] = float(m.group(4))

    base.apply_style()
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=(base.TEXT_WIDTH_IN, 6.2))
    grid = fig.add_gridspec(2, 2, width_ratios=[1, 2.1], height_ratios=[1, 1.05],
                            hspace=0.62, wspace=0.32)
    ax_w = fig.add_subplot(grid[0, 0])
    ax_s = fig.add_subplot(grid[0, 1])
    ax_l = fig.add_subplot(grid[1, :])

    # -- (a) match weights -------------------------------------------------
    for k, (field, label) in enumerate(FIELDS):
        agree, disagree = weights.get((field, 1), 0.0), weights.get((field, 0), 0.0)
        y = len(FIELDS) - 1 - k
        ax_w.barh(y + 0.18, agree, height=0.34, color=base.BLUE, edgecolor="black",
                  linewidth=0.5, zorder=3)
        ax_w.barh(y - 0.18, disagree, height=0.34, color=base.YELLOW,
                  edgecolor="black", linewidth=0.5, zorder=3)
        for value, dy in ((agree, 0.18), (disagree, -0.18)):
            text = f"{value:+.2f}".replace("+0.00", "0.00").replace("-0.00", "0.00")
            ax_w.annotate(text, (value, y + dy), textcoords="offset points",
                          xytext=(3 if value >= 0 else -3, 0), va="center",
                          ha="left" if value >= 0 else "right", fontsize=6.3)
    ax_w.axvline(0, color=base.DARK, linewidth=0.6)
    ax_w.set_yticks(range(len(FIELDS)))
    ax_w.set_yticklabels([label for _f, label in reversed(FIELDS)], fontsize=7)
    ax_w.set_xlim(-8.5, 9.5)
    ax_w.set_xlabel("weight (log2 likelihood ratio)", fontsize=7)
    ax_w.set_title("(a) agreeing (blue) and\ndisagreeing (yellow)", fontsize=8,
                   loc="left")
    ax_w.grid(axis="x", color="#EEEEEE", linewidth=0.6, zorder=0)

    # -- (b) the score distribution -------------------------------------------
    # Scores that differ only by the name's weight (+0.013 or -0.0001, i.e.
    # nothing) lie 0.013 apart and their bars would overlap; drawn to one
    # decimal, they merge.  The figure prints no count, so no printed number
    # is computed here.
    merged = {}
    span = {}
    for d in principal["score_distribution"]:
        score = float(d["score"])
        key = round(score, 1)
        a, b = merged.get(key, (0, 0))
        merged[key] = (a + int(d["formed_without_an_alternative_reading"]),
                       b + int(d["formed_through_an_alternative_reading"]))
        lo, hi = span.get(key, (score, score))
        span[key] = (min(lo, score), max(hi, score))
    xs = sorted(merged)
    plain = [merged[x][0] for x in xs]
    variant = [merged[x][1] for x in xs]
    # side by side, not stacked: on a logarithmic axis a stacked segment's
    # length says nothing about its count.  A pair of bars is never drawn
    # across a threshold: 399 pairs at 8.07 are endorsed, and centered on 8.1
    # their bar would cross the line at 8.
    width = 0.15
    centers = []
    for x in xs:
        c = x
        lo, hi = span[x]
        for t in (lower, upper):
            if lo >= t and c - width < t:
                c = t + width + 0.02
            elif hi < t and c + width > t:
                c = t - width - 0.02
        centers.append(c)
    ax_s.bar([c - width / 2 for c in centers], plain, width=width, color=base.BLUE,
             edgecolor="black", linewidth=0.4, zorder=3,
             label="formed on printed values")
    ax_s.bar([c + width / 2 for c in centers], variant, width=width, color=base.YELLOW,
             edgecolor="black", linewidth=0.4, zorder=3,
             label="formed through a variant reading")
    ax_s.set_yscale("log")
    ax_s.set_ylim(0.7, max(plain + variant) * 3)
    for value, name in ((lower, "lower"), (upper, "upper")):
        ax_s.axvline(value, color=base.DARK, linewidth=0.8, linestyle="--", zorder=4)
        ax_s.text(value - 0.25, 0.97, f"{name} threshold {value:g}", rotation=90,
                  transform=ax_s.get_xaxis_transform(), fontsize=6.0,
                  ha="right", va="top", color=base.DARK)
    ax_s.set_xlabel("score the model gives a pair (log2 likelihood ratio)", fontsize=7)
    ax_s.set_ylabel("pairs", fontsize=7)
    ax_s.legend(fontsize=6.3, loc="upper center", bbox_to_anchor=(0.5, -0.24),
                ncol=2, frameon=False)
    ax_s.grid(axis="y", color="#EEEEEE", linewidth=0.6, zorder=0)
    lam = float(principal["estimated_match_rate"])

    import numpy as np

    def to_p(s):
        s = np.asarray(s, dtype=float)
        return lam * np.exp2(s) / (lam * np.exp2(s) + 1 - lam)

    def to_s(p):
        p = np.clip(np.asarray(p, dtype=float), 1e-9, 1 - 1e-9)
        return np.log2(p * (1 - lam) / ((1 - p) * lam))

    top = ax_s.secondary_xaxis("top", functions=(to_p, to_s))
    ticks = [0.01, 0.1, 0.5, 0.9, 0.99]
    top.set_xticks(ticks)
    top.set_xticklabels([f"{100 * t:g}%" for t in ticks], fontsize=6.3)
    top.set_xlabel("posterior probability of a match, under the model's own\n"
                   "independence assumption (not a rate of correct matching)", fontsize=6.6)
    ax_s.set_title("(b) the principal linkage's pairs, by score", fontsize=8,
                   loc="left", pad=34)

    # -- (c) the model against the rule, linkage by linkage --------------------
    rows = sorted(((name, float(r["endorsed_pct"]), int(r["deterministic_pairs"]))
                   for name, r in fs["linkages"].items()
                   if r.get("endorsed_pct") is not None),
                  key=lambda t: -t[1])
    xs_l = range(len(rows))
    ax_l.bar(xs_l, [r[1] for r in rows], color=base.BLUE, edgecolor="black",
             linewidth=0.4, zorder=3)
    for x, (_n, pct, pairs) in zip(xs_l, rows):
        # inside a tall bar, above a short one: two neighboring "100"s
        # printed above their bars run together
        inside = pct >= 15
        ax_l.annotate(f"{pct:.0f}", (x, pct), textcoords="offset points",
                      xytext=(0, -2 if inside else 2), ha="center",
                      va="top" if inside else "bottom", fontsize=5.6,
                      color="white" if inside else base.DARK)
    def short(name):
        a, b = name.split("__")
        return f"{base.SOURCE_SHORT.get(a, a)} – {base.SOURCE_SHORT.get(b, b)}"
    ax_l.set_xticks(list(xs_l))
    ax_l.set_xticklabels([short(r[0]) for r in rows], rotation=60, ha="right",
                         fontsize=6.0)
    for tick, row in zip(ax_l.get_xticklabels(), rows):
        if row[0] == "jms__mg64":
            tick.set_fontweight("bold")
    ax_l.set_ylim(0, 108)
    ax_l.set_ylabel("rule's pairs the model\nendorses (%)", fontsize=7)
    ax_l.grid(axis="y", color="#EEEEEE", linewidth=0.6, zorder=0)
    ax_l.set_title("(c) the model against the rule, for each of the 27 linkages",
                   fontsize=8, loc="left")
    base.save(fig, base.out_path(args, "probabilistic.png"), verbose=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
