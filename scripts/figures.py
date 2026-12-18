"""Draw docs/figures/evidence.png from docs/results.json (made by `othernine check -o docs/results.json`)."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

DOCS = Path(__file__).resolve().parents[1] / "docs"
ACCENT, INK, SOFT, LINE = "#e4572e", "#15202b", "#5d6b78", "#d5dce1"
plt.rcParams.update({"font.family": ["Inter", "Helvetica Neue", "Arial", "DejaVu Sans"],
                     "font.size": 11, "axes.edgecolor": LINE, "text.color": INK,
                     "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": SOFT,
                     "axes.spines.top": False, "axes.spines.right": False})


def dots(ax, rows):
    """One row per question: a dot per match, then the mean with its 95% range."""
    for y, (label, r, colour) in enumerate(reversed(rows)):
        v = np.array(r["per_match"])
        ax.scatter(v, np.full(len(v), y - 0.17), s=26, color=colour, alpha=.45, lw=0, zorder=2)
        ax.plot([r["low"], r["high"]], [y + .06] * 2, color=colour, lw=2.4, zorder=3,
                solid_capstyle="round")
        ax.scatter(r["mean"], y + .06, s=68, color=colour, edgecolor="white", lw=1.5, zorder=4)
        ax.text(0, y + .37, label, transform=ax.get_yaxis_transform(), ha="left", va="center",
                fontsize=11.5, color=INK, zorder=5,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 2})
    ax.axvline(0, color="#9aa6b1", lw=1, zorder=1)
    ax.set_ylim(-.5, len(rows) - .25)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)


def title(ax, head, sub):
    ax.text(0, 1.19, head, transform=ax.transAxes, fontsize=14.5, fontweight="bold", va="bottom")
    ax.text(0, 1.165, sub, transform=ax.transAxes, fontsize=10.8, color=SOFT, va="top",
            linespacing=1.35)


def main():
    r = json.loads((DOCS / "results.json").read_text(encoding="utf-8"))
    plan, later = r["primary"], r["later"]
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(15.2, 4.9), gridspec_kw={"wspace": .16})
    dots(a, [("ball lost at a player's feet (planned test)",
              plan["P1 the map reads danger on unseen matches"], ACCENT),
             ("pass cut out (checked later)", later["P1 the map reads danger"], SOFT)])
    a.set_xlabel("correlation with the danger that followed")
    title(a, "The map reads danger in matches it never saw",
          "Each small dot is one match. Ball position and the chance\nat that moment are held fixed.")
    dots(b, [("how far he is from home", plan["P2 getting closer to home follows distance"], INK),
             ("how much his run is worth", plan["P2 getting closer to home follows worth"], ACCENT)])
    b.set_xlabel("how strongly it goes with metres closer to home in 3 s")
    title(b, "Distance sets the run. Worth does not.",
          "Players run home harder when they are far away,\nnot when their run matters more.")
    maps = list(r["five_metres_back"].values())
    for part, colour, style in ((maps[1], "#8b98a4", "--"), (maps[0], ACCENT, "-")):
        x, y, lo, hi = (np.array([q[k] for q in part["curve"]])
                        for k in ("ahead_m", "worth", "low", "high"))
        if style == "-":
            c.fill_between(x, lo, hi, color=colour, alpha=.13, lw=0)
        c.plot(x, y, style, color=colour, lw=2.4, marker="o", ms=5, mec="white", mew=1.2)
    c.axhline(0, color="#9aa6b1", lw=1)
    c.axvline(0, color="#9aa6b1", lw=1, ls=":")
    c.text(-30, 1.15, "a second map,\nlearned on the\ntest matches", color=SOFT, fontsize=10.2,
           va="center")
    c.text(3.2, 2.55, "the map", color=ACCENT, fontsize=11.5, fontweight="bold", ha="left")
    c.set_ylim(-1.5, 3)
    c.set_yticks([-1, 0, 1, 2, 3], ["-1%", "0", "1%", "2%", "3%"])
    c.set_xlabel("behind the ball      metres      ahead of the ball")
    title(c, "Get level with the ball",
          "What five metres back are worth. Running deeper than\nthe ball adds next to nothing.")
    fig.subplots_adjust(left=.025, right=.985, top=.74, bottom=.13)
    fig.savefig(DOCS / "figures" / "evidence.png", dpi=150, facecolor="white")


if __name__ == "__main__":
    main()
