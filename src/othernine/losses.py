"""Every open-play loss of the ball, and what the opponent did with it in the next ten seconds."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .io import FPS, Match

WINDOW_S = 10.0
DANGER_S = 8.0


def _true(column: pd.Series) -> pd.Series:
    return column.astype(str).str.lower().eq("true")


def _number(column: pd.Series) -> pd.Series:
    return pd.to_numeric(column, errors="coerce")


def find_losses(match: Match) -> pd.DataFrame:
    """One row per loss with the ball still in play.

    window_s       how long the loss lasted: until the team won the ball back, the ball went dead,
                   the period ended, or ten seconds
    established    the opponent really took the ball (one of his possessions lasted a second or
                   ended in a pass); a loose ball won straight back is not a loss worth reviewing
    danger         highest EPV the opponent reached from possessions starting in the next 8 s
    """
    events = match.events
    poss = events[events.event_type == "player_possession"].sort_values("frame_start")
    lost = poss[(poss.end_type == "possession_loss") & poss.game_interruption_after.isna()]
    restarts = poss[poss.game_interruption_before.notna()].frame_start.to_numpy()
    window, last_frame = int(WINDOW_S * FPS), len(match.frame) - 1
    rows = []
    for _, loss in lost.iterrows():
        team, f0, period = int(loss.team_id), int(loss.frame_end), int(loss.period)
        end = f0 + window
        in_period = np.flatnonzero(match.period[f0:min(end, last_frame) + 1] == period)
        last = f0 + (in_period[-1] if len(in_period) else 0)
        later = restarts[restarts > f0]
        dead = int(later[0]) if len(later) else end
        back = poss[(poss.team_id == team) & (poss.frame_start > f0)].head(1)
        regain = None
        if len(back) and pd.isna(back.game_interruption_before.iloc[0]):
            regain = int(back.frame_start.iloc[0])
            regain = regain if regain < dead else None
        stop = min(end, last, dead, end if regain is None else regain)
        theirs = poss[(poss.team_id != team) & (poss.frame_start >= f0) & (poss.frame_start <= stop)]
        near = theirs[theirs.frame_start <= f0 + DANGER_S * FPS]
        rows.append({
            "match_id": match.match_id, "event_id": str(loss.event_id), "period": period,
            "frame": f0, "clock": str(loss.time_end), "team_id": team,
            "player_id": int(loss.player_id), "third": str(loss.third_end),
            "x": float(loss.x_end), "y": float(loss.y_end), "window_s": (stop - f0) / FPS,
            "established": bool(((theirs.duration >= 1.0) | theirs.end_type.eq("pass")).any()),
            "won_back_s": (regain - f0) / FPS if regain is not None and regain <= end else np.nan,
            "danger": _number(near.possession_epv_for_end).max(),
            "shot": bool((_true(theirs.lead_to_shot) | theirs.end_type.eq("shot")).any()),
            "goal": bool(_true(theirs.lead_to_goal).any()) if "lead_to_goal" in theirs else False})
    return pd.DataFrame(rows)


def pressers(match: Match, team_id: int, start: int, end: int) -> set[int]:
    """Player ids of the team that engaged the ball carrier between two frames."""
    ev = match.events
    rows = ev[(ev.event_type == "on_ball_engagement") & (ev.team_id == team_id)
              & ev.frame_start.between(start, end)]
    return set(rows.player_id.astype(int))
