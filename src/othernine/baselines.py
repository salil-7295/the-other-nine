"""The two simpler readings the map is compared with: a headcount and a pitch-control model.

Both are fitted on the ten fitting matches next to the same ball-and-EPV context as the map, then
frozen in models/baselines.json.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .io import FPS, Match
from .possessions import MatchPossessions
from .valuemap import OWN_GOAL, Possessions, _ridge, context

FILE = Path(__file__).parent / "models" / "baselines.json"


def men_behind_ball(rows: Possessions) -> np.ndarray:
    """(N,): how many outfield defenders are goal side of the ball."""
    return np.nansum(rows.defenders[..., 0] < rows.ball[:, None, 0], axis=1).astype(float)


def pitch_control(match: Match, mp: MatchPossessions) -> np.ndarray:
    """(N, 4): a simplified time-to-reach pitch control, weighted by closeness to goal.

    Every player reaches a point after 0.7 s at his current velocity plus the rest at 5 m/s; control
    is shared by exp(-time / 0.35 s). Summary values: control times goal value, the same weighted
    by closeness to the ball, share of the pitch goal side of the ball, and the best single point.
    """
    gx, gy = np.meshgrid(np.arange(-51, 52, 3.0), np.arange(-32.5, 33, 5.0))
    grid = np.column_stack([gx.ravel(), gy.ravel()])
    goal_x, post = OWN_GOAL[0], 3.66
    to_goal = np.hypot(grid[:, 0] - goal_x, grid[:, 1])
    angle = np.abs(np.arctan2(grid[:, 1] + post, grid[:, 0] - goal_x + 0.1)
                   - np.arctan2(grid[:, 1] - post, grid[:, 0] - goal_x + 0.1))
    value = np.exp(-to_goal / 18) * (0.2 + angle)
    faced = {t: match.facing(t, match.pos) for t in match.teams}
    out = np.zeros((len(mp.frame), 4))
    for i, (team, f) in enumerate(zip(mp.defending, mp.frame, strict=True)):
        now, before = faced[team][f], max(0, f - 4)
        speed = np.clip((now - faced[team][before]) / max((f - before) / FPS, 0.1), -9, 9)
        here = ~np.isnan(now[:, 0])
        ahead = now + np.nan_to_num(speed) * 0.7
        pull = {}
        for side, who in (("def", match.player_team == team),
                          ("att", (match.player_team != team) & (match.player_role != "GK"))):
            far = np.linalg.norm(ahead[who & here][:, None] - grid[None], axis=-1)
            pull[side] = np.exp(-(0.7 + far / 5.0) / 0.35).sum(0)
        control = pull["att"] / (pull["att"] + pull["def"])
        ball = mp.rows.ball[i]
        near = np.exp(-np.linalg.norm(grid - ball, axis=1) / 20.0)
        side = grid[:, 0] < ball[0]
        out[i] = [(control * value).sum(), (control * value * near).sum(),
                  control[side].mean() if side.any() else 0.0, (control * value).max()]
    return out


def fit_baseline(features: np.ndarray, rows: Possessions) -> dict[str, list[float]]:
    """The features and their squares, fitted next to the context; returns the frozen part."""
    x, y = np.hstack([features, features ** 2]), rows.log_danger
    known = np.isfinite(y)
    mean, sd = x[known].mean(0), x[known].std(0) + 1e-9
    base = context(rows.ball, rows.ball_speed, rows.epv)
    design = np.hstack([base, (x - mean) / sd])[known]
    coef = _ridge(design, y[known], np.r_[np.full(base.shape[1], 1e-3), np.ones(x.shape[1])])
    return {"mean": mean.tolist(), "sd": sd.tolist(), "coef": coef[base.shape[1]:].tolist()}


def baseline_reading(features: np.ndarray, frozen: dict[str, list[float]]) -> np.ndarray:
    """(N,): the part of log danger a frozen baseline explains."""
    x = np.hstack([features, features ** 2])
    return (x - np.array(frozen["mean"])) / np.array(frozen["sd"]) @ np.array(frozen["coef"])


def load_baselines(path: Path = FILE) -> dict[str, dict[str, list[float]]]:
    """Both baselines as `fit_baseline` froze them: "headcount" and "pitch_control"."""
    return json.loads(Path(path).read_text(encoding="utf-8"))
