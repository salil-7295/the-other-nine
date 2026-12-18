"""An invented match, so the page and the code can be tried without downloading anything.

Two teams pass the ball around, lose it, and get back into shape at different speeds. Nothing here
is real football data; the numbers on the page come from the real value map.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .io import FPS, Match

HOME, AWAY = 1, 2
ROLES = ["GK", "RB", "RCB", "LCB", "LB", "RDM", "LDM", "AM", "RW", "LW", "CF"]
# usual spots when defending (own goal at -52.5) and when attacking, with the ball in the centre
DEFEND = np.array([[-48, 0], [-27, -17], [-30, -6], [-30, 6], [-27, 17], [-17, -6], [-17, 6],
                   [-7, 0], [-13, -19], [-13, 19], [1, 0]], float)
ATTACK = np.array([[-36, 0], [4, -25], [-13, -9], [-13, 9], [4, 25], [0, -8], [3, 8], [18, 2],
                   [26, -24], [26, 24], [31, 0]], float)
NAMES = [["Ames", "Barr", "Cole", "Dunn", "Ekker", "Ford", "Gray", "Hale", "Ives", "Jude", "Kerr"],
         ["Lund", "Moss", "Nash", "Otto", "Penn", "Quin", "Rowe", "Seth", "Tate", "Ueda", "Voss"]]


def _shape(base: np.ndarray, ball: np.ndarray) -> np.ndarray:
    spot = base + np.array([0.55, 0.45]) * ball
    spot[0] = base[0] + np.array([0.12, 0.08]) * ball
    return np.clip(spot, [-50, -32], [50, 32])


def demo_match(minutes: int = 24, seed: int = 7) -> Match:
    """An invented match of one half. The same seed always gives the same match."""
    rng = np.random.default_rng(seed)
    n = minutes * 60 * FPS
    pos, ball = np.zeros((n, 22, 2)), np.zeros((n, 2))
    direction = np.array([1.0, -1.0])                # home attacks +x throughout
    xy = np.vstack([_shape(DEFEND, np.zeros(2)), -_shape(DEFEND, np.zeros(2))])
    speed = np.zeros((22, 2))
    events: list[dict[str, Any]] = []
    phases: list[dict[str, Any]] = []
    team, carrier, here, f = 0, 5, np.zeros(2), 0
    since_change, wait, effort = 0, np.zeros(22), np.full(22, 5.0)

    def threat(p: np.ndarray, t: int) -> float:
        goal = np.array([52.5 * direction[t], 0.0])
        return float(0.004 + 0.16 * np.exp(-np.linalg.norm(goal - p) / 13))

    def step(target: np.ndarray) -> None:
        """Move everybody one frame towards where his team wants him."""
        nonlocal xy, speed, f, since_change
        for t in (0, 1):
            base = ATTACK if t == team else DEFEND
            want = _shape(base, here * direction[t]) * direction[t]
            mine = slice(11 * t, 11 * t + 11)
            gap = want - xy[mine]
            far = np.linalg.norm(gap, axis=1, keepdims=True)
            top = np.where(since_change < wait[mine] * FPS, 1.2, effort[mine])[:, None]
            aim = gap / np.maximum(far, 1e-6) * np.minimum(far * 0.9, top)
            speed[mine] += np.clip(aim - speed[mine], -0.45, 0.45)
        xy = np.clip(xy + speed / FPS + rng.normal(0, 0.02, xy.shape), [-52, -33.5], [52, 33.5])
        xy[11 * team + carrier] += 0.35 * (target - xy[11 * team + carrier])
        pos[f], ball[f] = xy, here
        f += 1
        since_change += 1

    restart: str | None = "kick_off"
    block_from = 0
    while f < n - 80:
        start, p0 = f, here.copy()
        ahead = np.array([direction[team] * rng.uniform(1, 5), rng.uniform(-3, 3)])
        for _ in range(int(rng.integers(8, 26))):     # he carries it
            here = np.clip(here + ahead / 15, [-51, -33], [51, 33])
            step(here)
        goal_far = np.linalg.norm(np.array([52.5 * direction[team], 0]) - here)
        shoot = goal_far < 20 and rng.random() < 0.6
        lose = not shoot and rng.random() < 0.2
        mates = xy[11 * team:11 * team + 11]
        gain = (mates - here) @ np.array([direction[team], 0.0])
        odds = np.exp(-np.linalg.norm(mates - here, axis=1) / 14 + gain / 22)
        odds[[0, carrier]] = 0
        receiver = int(rng.choice(11, p=odds / odds.sum()))
        row = dict(event_id=f"8_{len(events)}", event_type="player_possession", period=1,
                   frame_start=start, frame_end=f - 1, team_id=team + 1,
                   player_id=100 * (team + 1) + carrier, duration=(f - 1 - start) / FPS,
                   end_type="shot" if shoot else "possession_loss" if lose else "pass",
                   x_end=here[0] * direction[team], y_end=here[1] * direction[team],
                   third_end="middle_third" if abs(here[0]) < 17.5 else
                   "attacking_third" if here[0] * direction[team] > 0 else "defensive_third",
                   time_end=f"{(f - 1) // 600:02d}:{(f - 1) / FPS % 60:04.1f}",
                   game_interruption_before=restart, game_interruption_after=None,
                   lead_to_shot=shoot, lead_to_goal=False,
                   possession_epv_for_start=threat(p0, team), possession_epv_for_end=threat(here, team))
        events.append(row)
        restart = None
        if shoot or lose:
            if f - block_from > 60:
                phases.append(dict(team_in_possession_id=team + 1, frame_start=block_from + 50,
                                   frame_end=f, team_out_of_possession_phase_type="medium_block"))
            if shoot:
                row["game_interruption_after"], restart = "goal_kick_against", "goal_kick_for"
                here, carrier = np.array([42.0 * direction[team], 0.0]), 2
            else:
                rivals = xy[11 * (1 - team):11 * (1 - team) + 11]
                carrier = 1 + int(np.argmin(np.linalg.norm(rivals[1:] - here, axis=1)))
            team, since_change, block_from = 1 - team, 0, f
            mine = slice(11 * (1 - team), 11 * (1 - team) + 11)
            wait[mine], effort[mine] = rng.uniform(0.2, 2.6, 11), rng.uniform(3.2, 6.2, 11)
            first = int(np.argmin(np.linalg.norm(xy[mine][1:] - here, axis=1))) + 1
            if not shoot:
                wait[mine][first], effort[mine][first] = 0, 6.5
                events.append(dict(event_id=f"9_{len(events)}", event_type="on_ball_engagement",
                                   period=1, frame_start=f + 5, frame_end=f + 25, team_id=2 - team,
                                   player_id=100 * (2 - team) + first))
            continue
        target = mates[receiver].copy()
        for _ in range(max(2, int(np.linalg.norm(target - here) / 1.5))):     # the pass travels
            here = here + np.clip(target - here, -1.5, 1.5)
            carrier_spot = xy[11 * team + carrier].copy()
            step(carrier_spot)
        carrier = receiver

    n = f
    players = [(100 * (t + 1) + i, t + 1, r, NAMES[t][i], i + 1) for t in (0, 1)
               for i, r in enumerate(ROLES)]
    seen = np.abs(pos[:n, :, 0] - ball[:n, None, 0]) < 34
    meta = {"home_team": {"id": HOME, "short_name": "Home side"}, "synthetic": True,
            "away_team": {"id": AWAY, "short_name": "Away side"},
            "home_team_side": ["left_to_right", "left_to_right"]}
    frame = pd.DataFrame(events).sort_values("frame_start", ignore_index=True)
    ids, teams, roles, names, numbers = (np.array(c) for c in zip(*players, strict=True))
    return Match(match_id=0, meta=meta, frame=np.arange(n), period=np.ones(n, int),
                 ball=ball[:n], pos=pos[:n], player_ids=ids, player_team=teams, player_role=roles,
                 player_name=names, player_number=numbers, seen=seen,
                 possession=np.full(n, ""), events=frame, phases=pd.DataFrame(phases))
