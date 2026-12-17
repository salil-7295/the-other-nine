"""The two README figures.

Fig. 1: one real loss: the losing team at the loss, +3 s and +8 s, each defender joined to his
settled slot. Fig. 2: the evidence: the team shape-debt curve, ground conceded by shape-debt
tercile within each third, and the role profile.

Colours: the losing team blue, its distance to its slots orange, the opponent grey (validated
default palette: slots 1 and 2 pass the adjacent colour-blind checks on white).
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import Arc, Circle, Rectangle  # noqa: E402

from .io import FPS, load_match  # noqa: E402
from .shape import normalise, team_shape  # noqa: E402

BLUE, BLUE_LIGHT = "#257de0", "#a9cdf5"
ORANGE = "#f47230"
GREY, INK, INK_2, GRID = "#9a9a9a", "#191919", "#666666", "#e6e6e6"
TERCILE_COLOURS = ("#a9cdf5", "#5fa2ea", "#1d5fae")   # one hue, light to dark

HERO = {"match_id": 1986691, "frame": 6589}   # Auckland FC lose it high v Western Sydney

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": GRID,
    "axes.labelcolor": INK_2, "xtick.color": INK_2, "ytick.color": INK_2,
    "axes.spines.top": False, "axes.spines.right": False, "text.color": INK,
})


def draw_pitch(ax, length=105.0, width=68.0, line="#c8c8c8"):
    L, W = length / 2, width / 2
    kw = dict(fill=False, edgecolor=line, linewidth=0.9, zorder=0)
    ax.add_patch(Rectangle((-L, -W), length, width, **kw))
    ax.plot([0, 0], [-W, W], color=line, lw=0.9, zorder=0)
    ax.add_patch(Circle((0, 0), 9.15, **kw))
    for s in (-1, 1):
        ax.add_patch(Rectangle((s * L - (16.5 if s > 0 else 0), -20.16), 16.5, 40.32, **kw))
        ax.add_patch(Rectangle((s * L - (5.5 if s > 0 else 0), -9.16), 5.5, 18.32, **kw))
        ax.add_patch(Arc((s * (L - 11), 0), 18.3, 18.3, theta1=127 if s > 0 else -53,
                         theta2=233 if s > 0 else 53, edgecolor=line, lw=0.9))
    ax.set_xlim(-L - 2, L + 2)
    ax.set_ylim(-W - 2, W + 2)
    ax.set_aspect("equal")
    ax.axis("off")


def convex_hull(points: np.ndarray) -> np.ndarray:
    """Closed convex hull (monotone chain) of 2-D points."""
    pts = sorted(map(tuple, points))
    if len(pts) < 3:
        return np.array(pts + pts[:1])

    def half(seq):
        out = []
        for p in seq:
            while len(out) >= 2 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                                     - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 0:
                out.pop()
            out.append(p)
        return out

    hull = half(pts)[:-1] + half(pts[::-1])[:-1]
    return np.array(hull + hull[:1])


def hero_figure(data_dir, out_path: Path, losses: pd.DataFrame, match_id=None, frame=None,
                moments=None, title=True, legend=True):
    match_id = match_id or HERO["match_id"]
    frame = frame or HERO["frame"]
    match = load_match(match_id, data_dir, Path(out_path).parent.parent / "cache")
    row = losses[(losses.match_id == match_id) & (losses.frame == frame)].iloc[0]
    team = int(row.team_id)
    opp = match.away_id if team == match.home_id else match.home_id
    shape = team_shape(match, team)
    opp_norm = normalise(match, team, match.pos[:, match.team_players(opp, outfield=False)])
    ball = normalise(match, team, match.ball)

    roles = match.player_role[shape.players]
    moments = moments or [(0, "the loss"), (3, "+3 s"), (8, "+8 s")]
    fig, axes = plt.subplots(1, len(moments), figsize=(4.5 * len(moments), 3.9),
                             squeeze=False)
    axes = axes[0]
    for ax, (sec, label) in zip(axes, moments):
        f = frame + sec * FPS
        draw_pitch(ax, match.meta["pitch_length"], match.meta["pitch_width"])
        pos = shape.norm[f]
        slots = np.nanmean(pos, axis=0) + shape.slots_at(f)
        ok = ~np.isnan(pos[:, 0]) & ~np.isnan(slots[:, 0])
        ghost, real = convex_hull(slots[ok]), convex_hull(pos[ok])
        ax.fill(*real.T, color=BLUE_LIGHT, alpha=0.35, lw=0, zorder=1)
        ax.fill(*ghost.T, fill=False, edgecolor=BLUE, lw=1.3, ls=(0, (4, 3)), zorder=2)
        excess = shape.deviation[f] - shape.player_median
        top = [q for q in np.argsort(-np.nan_to_num(excess, nan=-1e9)) if ok[q]][:3]
        for q in top:
            ax.annotate("", xy=pos[q], xytext=slots[q], zorder=5,
                        arrowprops=dict(arrowstyle="-|>", color=ORANGE, lw=1.8,
                                        shrinkA=3, shrinkB=5, mutation_scale=10))
            ax.scatter(*slots[q], s=40, facecolor="white", edgecolor=ORANGE, lw=1.3, zorder=4)
            ax.text(pos[q, 0], pos[q, 1] + 3.2, roles[q], ha="center", va="bottom",
                    fontsize=8, color=INK, zorder=7)
        o = opp_norm[f]
        ax.scatter(o[:, 0], o[:, 1], s=40, color=GREY, edgecolor="white", linewidth=1.0,
                   zorder=3)
        ax.scatter(pos[ok, 0], pos[ok, 1], s=58, color=BLUE, edgecolor="white",
                   linewidth=1.2, zorder=6)
        trail = ball[frame:f + 1]
        ax.plot(trail[:, 0], trail[:, 1], color=INK, lw=1.0, ls=(0, (1, 1.5)), zorder=5)
        ax.scatter(*ball[f], s=26, color=INK, edgecolor="white", linewidth=1.0, zorder=8)
        ax.set_title(f"{label}   ·   shape debt {shape.debt[f]:.1f} m", fontsize=10,
                     color=INK, loc="left", pad=4)
    if title:
        fig.suptitle(
            f"{row.team} (blue, defending the left goal) lose the ball high against "
            f"{row.opponent}. Dashed outline: their settled shape for this ball zone. "
            f"Arrows: the three players furthest from their slots.",
            x=0.012, y=0.995, ha="left", fontsize=10.5, color=INK)
    if legend:
        handles = [
            plt.Line2D([], [], marker="o", ls="", color=BLUE, label=f"{row.team}"),
            plt.matplotlib.patches.Patch(facecolor=BLUE_LIGHT, alpha=0.5, label="their real shape"),
            plt.Line2D([], [], color=BLUE, ls="--", lw=1.3, label="their settled shape"),
            plt.Line2D([], [], color=ORANGE, lw=1.8, marker=">", ms=5,
                       label="slot → player (3 furthest)"),
            plt.Line2D([], [], marker="o", ls="", color=GREY, label=f"{row.opponent}"),
            plt.Line2D([], [], color=INK, lw=1.0, ls=":", marker="o", ms=4, label="ball path"),
        ]
        fig.legend(handles=handles, loc="lower center", ncol=6, frameon=False, fontsize=9,
                   bbox_to_anchor=(0.5, -0.02))
    fig.tight_layout(rect=(0, 0.05, 1, 0.95))
    fig.savefig(out_path, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def evidence_figure(out_path: Path, losses: pd.DataFrame, curves: np.ndarray, results: dict):
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(13.5, 3.9),
                                  gridspec_kw={"width_ratios": [1, 1.25, 1]})

    # (a) team shape-debt curve after a loss.
    est = curves[losses.established.to_numpy()]
    t = np.arange(est.shape[1]) / FPS
    mean = np.nanmean(est, axis=0)
    n = (~np.isnan(est)).sum(axis=0)
    se = np.nanstd(est, axis=0) / np.sqrt(np.maximum(n, 1))
    keep = n >= 50
    a.fill_between(t[keep], (mean - 1.96 * se)[keep], (mean + 1.96 * se)[keep], color=BLUE_LIGHT,
                   alpha=0.6, lw=0)
    a.plot(t[keep], mean[keep], color=BLUE, lw=2)
    a.axhline(0, color=INK_2, lw=0.8, ls="--")
    a.text(10, 0.08, "settled", ha="right", va="bottom", color=INK_2, fontsize=8)
    a.axvline(3, color=GRID, lw=1, zorder=0)
    a.set_xlabel("seconds after the loss")
    a.set_ylabel("team shape debt (m)")
    a.set_title("a  The shape reforms, slowly", loc="left", fontsize=10)
    a.set_ylim(bottom=-0.2)

    # (b) ground conceded from 3 s to 8 s, by shape-debt tercile within each third.
    by = results["ground_conceded_3_8s"]["by_third"]
    order = [("defensive_third", "lost in own third"), ("middle_third", "middle third"),
             ("attacking_third", "attacking third"), ("all", "all losses")]
    width = 0.24
    for i, (key, label) in enumerate(order):
        r = by[key]
        for j, (terc, col) in enumerate(zip(("tight", "middle", "loose"), TERCILE_COLOURS)):
            b.bar(i + (j - 1) * (width + 0.03), r[terc], width=width, color=col,
                  label=f"{terc} shape at 3 s" if i == 0 else None)
        lo, hi = r["ci"]
        b.text(i, max(r["tight"], r["middle"], r["loose"]) + 0.8,
               f"+{r['loose_minus_tight_m']:.1f} m\n[{lo:+.1f}, {hi:+.1f}]",
               ha="center", va="bottom", fontsize=7.8, color=INK)
    b.set_xticks(range(len(order)))
    b.set_xticklabels([f"{lab}\n(n={by[k]['n']})" for k, lab in order], fontsize=8)
    b.set_ylabel("ground conceded, 3 s to 8 s (m)")
    b.set_ylim(0, max(max(by[k]["loose"] for k, _ in order) + 7, 25))
    b.legend(frameon=False, fontsize=8, loc="upper left")
    b.set_title("b  Loose at 3 s, more ground by 8 s (loose − tight, 95% CI)", loc="left",
                fontsize=10)
    b.grid(axis="y", color=GRID, lw=0.6)
    b.set_axisbelow(True)

    # (c) role profile: median excess at the loss and at +3 s.
    roles = pd.DataFrame(results["roles"]).sort_values("excess_3s")
    y = np.arange(len(roles))
    c.hlines(y, roles.excess_3s, roles.excess_0s, color=GRID, lw=2.2)
    c.scatter(roles.excess_0s, y, s=36, color="white", edgecolor=INK_2, lw=1.2,
              label="at the loss", zorder=3)
    c.scatter(roles.excess_3s, y, s=40, color=ORANGE, edgecolor="white", lw=1.0,
              label="at +3 s", zorder=4)
    c.set_yticks(y)
    c.set_yticklabels(roles.role, fontsize=8)
    c.set_xlabel("median distance from own slot, beyond his usual (m)")
    c.legend(frameon=False, fontsize=8, loc="lower right")
    c.set_title("c  Who is still away at 3 s", loc="left", fontsize=10)
    c.grid(axis="x", color=GRID, lw=0.6)
    c.set_axisbelow(True)

    fig.tight_layout()
    fig.savefig(out_path, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def make_figures(data_dir, out_dir: Path, losses, curves, defenders, results) -> None:
    fig_dir = Path(out_dir) / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    hero_figure(data_dir, fig_dir / "fig1_sequence.png", losses)
    evidence_figure(fig_dir / "fig2_evidence.png", losses, curves, results)
    print(f"wrote {fig_dir}/fig1_sequence.png and fig2_evidence.png")
