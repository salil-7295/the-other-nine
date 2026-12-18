"""Every time a team loses the ball in open play, and what the opponent did with it next."""

from __future__ import annotations

import numpy as np
import pandas as pd

from .io import FPS, Match

WINDOW_S = 10.0         # a loss is followed for this long
DANGER_S = 8.0          # the opponent's best chance is looked for in this time
SHOT_S = 20.0           # a shot counts if it ends the same attack within this time


COLUMNS = ["match_id", "event_id", "period", "kind", "frame", "clock", "team_id", "player_id", "x",
           "y", "window_s", "established", "won_back_s", "danger", "shot_s", "goal", "score"]


def _true(column: pd.Series) -> pd.Series:
    return column.astype(str).str.lower().eq("true")


def _number(column: pd.Series) -> pd.Series:
    return pd.to_numeric(column, errors="coerce")


def possessions_of(match: Match) -> pd.DataFrame:
    """The player possessions of both teams in the order they happened."""
    events = match.events
    return (events[events.event_type == "player_possession"].sort_values("frame_start")
            .reset_index(drop=True))


def _taken_from(poss: pd.DataFrame) -> list[tuple[int, int | None]]:
    """(row of the losing player, row of the opponent who cut his pass out, or None if the ball
    was lost at his feet) for every loss with the ball still in play."""
    open_play = poss.game_interruption_after.isna()
    outcome = poss.pass_outcome if "pass_outcome" in poss else pd.Series("", index=poss.index)
    feet = poss.end_type.eq("possession_loss") & open_play
    astray = poss.end_type.eq("pass") & outcome.eq("unsuccessful") & open_play
    rows = []
    for j in np.flatnonzero(feet | astray):
        if feet[j]:
            rows.append((j, None))
        elif (j + 1 < len(poss) and poss.team_id[j + 1] != poss.team_id[j]
              and poss.period[j + 1] == poss.period[j]
              and pd.isna(poss.game_interruption_before[j + 1])):
            rows.append((j, j + 1))
    return rows


def find_losses(match: Match) -> pd.DataFrame:
    """One row per loss with the ball still in play.

    kind           "feet": the player lost the ball himself; "pass": his pass was cut out. The
                   loss is the moment he lost it, or the moment the opponent had the pass
    window_s       how long the loss lasted: until the team won the ball back, the ball went dead,
                   the period ended, or ten seconds
    established    the opponent really took the ball (one of his possessions lasted a second or
                   ended in a pass); a loose ball won straight back is not a loss worth reviewing
    danger         highest EPV the opponent reached from possessions starting in the next 8 s
    shot_s         seconds until the opponent's first shot in the same attack (up to 20 s), or NaN
    """
    poss = possessions_of(match)
    restarts = poss[poss.game_interruption_before.notna()].frame_start.to_numpy()
    window, last_frame = int(WINDOW_S * FPS), len(match.frame) - 1
    rows = []
    for j, taker in _taken_from(poss):
        loss, team, period = poss.loc[j], int(poss.team_id[j]), int(poss.period[j])
        f0 = int(loss.frame_end) if taker is None else int(poss.frame_start[taker])
        clock = loss.time_end if taker is None else poss.time_start[taker]
        x, y = match.ball[f0] * match.attack_sign(team, period)
        end = f0 + window
        in_period = np.flatnonzero(match.period[f0:min(end, last_frame) + 1] == period)
        last = f0 + (in_period[-1] if len(in_period) else 0)
        later = restarts[restarts > f0]
        dead = int(later[0]) if len(later) else last_frame
        back = poss[(poss.team_id == team) & (poss.frame_start > f0)].head(1)
        regain = None
        if len(back) and pd.isna(back.game_interruption_before.iloc[0]):
            regain = int(back.frame_start.iloc[0])
            regain = regain if regain < dead else None
        over = min(dead, last_frame if regain is None else regain)
        stop = min(end, last, over)
        them = poss[(poss.team_id != team) & (poss.frame_start >= f0) & (poss.period == period)]
        theirs = them[them.frame_start <= stop]
        near = theirs[theirs.frame_start <= f0 + DANGER_S * FPS]
        shots = them[them.end_type.eq("shot") & (them.frame_start <= over)
                     & (them.frame_end <= f0 + SHOT_S * FPS)]
        goal = len(shots) and "lead_to_goal" in shots and _true(shots.lead_to_goal).any()
        rows.append({
            "match_id": match.match_id, "event_id": str(loss.event_id), "period": period,
            "kind": "feet" if taker is None else "pass", "frame": f0, "clock": str(clock),
            "team_id": team, "player_id": int(loss.player_id),
            "x": float(x), "y": float(y), "window_s": (stop - f0) / FPS,
            "established": bool(((theirs.duration >= 1.0) | theirs.end_type.eq("pass")).any()),
            "won_back_s": (regain - f0) / FPS if regain is not None and regain <= end else np.nan,
            "danger": _number(near.possession_epv_for_end).max(),
            "shot_s": (int(shots.frame_end.iloc[0]) - f0) / FPS if len(shots) else np.nan,
            "goal": bool(goal), "score": _score(loss)})
    return pd.DataFrame(rows, columns=COLUMNS).sort_values("frame", ignore_index=True)


def _score(loss) -> str:
    """The score when the ball was lost, own goals first: "0-1"; "" if the events do not say."""
    both = [pd.to_numeric(loss.get(k), errors="coerce") for k in ("team_score",
                                                                  "opponent_team_score")]
    return "" if any(v is None or np.isnan(v) for v in both) else f"{int(both[0])}-{int(both[1])}"


def pressers(match: Match, team_id: int, start: int, end: int) -> set[int]:
    """Player ids of the team that engaged the ball carrier between two frames."""
    ev = match.events
    rows = ev[(ev.event_type == "on_ball_engagement") & (ev.team_id == team_id)
              & ev.frame_start.between(start, end)]
    return set(rows.player_id.astype(int))
