"""Turn a match into the rows the value map is fitted and tested on: one per open-play possession."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .io import FPS, Match
from .losses import DANGER_S, _number, _taken_from, possessions_of
from .valuemap import Possessions


@dataclass
class MatchPossessions:
    """The possessions of one match, or of several after `stack`, and who was where in them."""

    rows: Possessions
    who: np.ndarray          # (N, 10) which player of the match each defender is, -1 = absent
    defending: np.ndarray    # (N,) id of the team without the ball
    frame: np.ndarray        # (N,)
    since_loss: np.ndarray   # (N,) seconds since a player of the defending team lost the ball at
    #                          his feet; NaN if they had it back, or it went dead, in between
    since_cut: np.ndarray    # (N,) the same since one of their passes was cut out


def match_possessions(match: Match) -> MatchPossessions:
    """Every open-play possession of both teams with at least eight outfield players a side."""
    poss = possessions_of(match)
    start, team = poss.frame_start.to_numpy(), poss.team_id.to_numpy()
    epv_end = _number(poss.possession_epv_for_end).to_numpy()
    epv_start = _number(poss.possession_epv_for_start).to_numpy()
    dead = poss[poss.game_interruption_before.notna()].frame_start.to_numpy()
    taken = _taken_from(poss)
    lost, cut, ball, positions = {}, {}, {}, {}
    for t in match.teams:
        lost[t] = np.array([poss.frame_end[j] for j, to in taken if to is None and team[j] == t])
        cut[t] = np.array([start[to] for j, to in taken if to is not None and team[j] == t])
        ball[t] = match.facing(t, match.ball)
        positions[t] = match.facing(t, match.pos)

    def since(moments: np.ndarray, d: int, f: int) -> float:
        before = moments[moments <= f]
        if not len(before):
            return np.nan
        f0 = before[-1]
        again = ((start > f0) & (start < f) & (team == d)).any()
        return np.nan if again or ((dead > f0) & (dead <= f)).any() else (f - f0) / FPS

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
        own, opp = match.outfield(d), positions[d][f][match.outfield(team[j])]
        own = own[~np.isnan(positions[d][f][own, 0])][:10]
        opp = opp[~np.isnan(opp[:, 0])][:10]
        if len(own) < 8 or len(opp) < 8:
            continue
        full = np.full((2, 10, 2), np.nan)
        full[0, :len(own)], full[1, :len(opp)] = positions[d][f][own], opp
        speed = -(b[0] - ball[d][max(0, f - 5)][0]) / 0.5
        who = np.r_[own, np.full(10 - len(own), -1)]
        out.append((b, speed, epv_start[j], full[0], full[1], danger, who, d, f,
                    since(lost[d], d, f), since(cut[d], d, f)))
    cols = [np.array(c) for c in zip(*out, strict=True)]
    rows = Possessions(cols[0], cols[1].astype(float), cols[2].astype(float), cols[3], cols[4],
                       cols[5].astype(float), np.full(len(out), match.match_id))
    return MatchPossessions(rows, cols[6], cols[7], cols[8], cols[9].astype(float),
                            cols[10].astype(float))


def stack(parts: list[MatchPossessions]) -> MatchPossessions:
    """The possessions of several matches as one."""
    rows = Possessions(**{k: np.concatenate([getattr(p.rows, k) for p in parts])
                          for k in Possessions.__dataclass_fields__})
    return MatchPossessions(rows, *(np.concatenate([getattr(p, k) for p in parts])
                                    for k in ("who", "defending", "frame", "since_loss",
                                              "since_cut")))
