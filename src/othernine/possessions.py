"""Turn a match into the rows the value map is fitted and tested on: one per open-play possession."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .io import FPS, Match
from .losses import DANGER_S, _number
from .valuemap import Possessions


@dataclass
class MatchPossessions:
    rows: Possessions
    defending: np.ndarray    # (N,) id of the team without the ball
    frame: np.ndarray        # (N,)
    since_loss: np.ndarray   # (N,) seconds since the defending team lost the ball in open play;
    #                          NaN if it had it back, or the ball went dead, in between


def match_possessions(match: Match) -> MatchPossessions:
    events = match.events
    poss = (events[events.event_type == "player_possession"].sort_values("frame_start")
            .reset_index(drop=True))
    start, team = poss.frame_start.to_numpy(), poss.team_id.to_numpy()
    epv_end = _number(poss.possession_epv_for_end).to_numpy()
    epv_start = _number(poss.possession_epv_for_start).to_numpy()
    dead = poss[poss.game_interruption_before.notna()].frame_start.to_numpy()
    lost, ball, positions = {}, {}, {}
    for t in match.teams:
        lost[t] = poss[(poss.team_id == t) & (poss.end_type == "possession_loss")
                       & poss.game_interruption_after.isna()].frame_end.to_numpy()
        ball[t] = match.facing(t, match.ball)
        positions[t] = match.facing(t, match.pos)
    out = []
    for j in range(len(poss)):
        if pd.notna(poss.game_interruption_before[j]):
            continue
        d, f = match.opponent(team[j]), int(start[j])
        b = ball[d][f]
        if np.isnan(b[0]) or np.isnan(epv_start[j]):
            continue
        theirs_next = np.flatnonzero((start >= f) & (team == d))
        until = start[theirs_next[0]] if len(theirs_next) else np.inf
        near = np.flatnonzero((start >= f) & (start <= f + DANGER_S * FPS) & (start < until)
                              & (team == team[j]))
        danger = np.nanmax(epv_end[near]) if np.isfinite(epv_end[near]).any() else np.nan
        before = lost[d][lost[d] <= f]
        since = np.nan
        if len(before):
            f0 = before[-1]
            again = ((start > f0) & (start < f) & (team == d)).any()
            if not again and not ((dead > f0) & (dead <= f)).any():
                since = (f - f0) / FPS
        own = positions[d][f][match.outfield(d)]
        opp = positions[d][f][match.outfield(team[j])]
        own, opp = own[~np.isnan(own[:, 0])][:10], opp[~np.isnan(opp[:, 0])][:10]
        if len(own) < 8 or len(opp) < 8:
            continue
        full = np.full((2, 10, 2), np.nan)
        full[0, :len(own)], full[1, :len(opp)] = own, opp
        speed = -(b[0] - ball[d][max(0, f - 5)][0]) / 0.5
        out.append((b, speed, epv_start[j], full[0], full[1], danger, d, f, since))
    cols = [np.array(c) for c in zip(*out)]
    rows = Possessions(cols[0], cols[1].astype(float), cols[2].astype(float), cols[3], cols[4],
                       cols[5].astype(float), np.full(len(out), match.match_id))
    return MatchPossessions(rows, cols[6], cols[7], cols[8].astype(float))


def stack(parts: list[MatchPossessions]) -> MatchPossessions:
    rows = Possessions(**{k: np.concatenate([getattr(p.rows, k) for p in parts])
                          for k in Possessions.__dataclass_fields__})
    return MatchPossessions(rows, *(np.concatenate([getattr(p, k) for p in parts])
                                    for k in ("defending", "frame", "since_loss")))
