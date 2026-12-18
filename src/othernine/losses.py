"""Every time a team loses the ball in open play, and what the opponent did with it next."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .io import FPS, Match

WINDOW_S = 10.0         # a loss is followed for this long
DANGER_S = 8.0          # the opponent's best chance is looked for in this time
JUDGE_S = 3.0           # the runs home are judged over this time (runs.SECONDS)
SHOT_S = 15.0           # a shot counts if it ends the same attack within this time
SET_PIECE_S = 15.0      # this soon after a set piece nobody is where open play puts him
SET_PIECE = "kick_off|goal_for|goal_against|corner|free_kick|penalty"   # a goal means a kick-off
COLUMNS = ["match_id", "event_id", "period", "kind", "frame", "clock", "team_id", "player_id", "x",
           "y", "window_s", "established", "won_back_s", "danger", "shot_s", "goal", "score",
           "set_piece"]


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
    rows: list[tuple[int, int | None]] = []
    for j in np.flatnonzero(feet | astray).tolist():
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
    shot_s         seconds until the opponent's first shot in the same attack (up to 15 s), or NaN
    set_piece      True within 15 s of a kick-off, corner, free kick or penalty of either team
    """
    poss = possessions_of(match)
    team, period, start, end = (poss[c].to_numpy() for c in ("team_id", "period", "frame_start",
                                                             "frame_end"))
    restart, last_frame = poss.game_interruption_before.notna().to_numpy(), len(match.frame) - 1
    played = poss.duration.ge(1.0).to_numpy() | poss.end_type.eq("pass").to_numpy()
    shot, epv = poss.end_type.eq("shot").to_numpy(), _number(poss.possession_epv_for_end).to_numpy()
    goal = _true(poss.lead_to_goal).to_numpy() if "lead_to_goal" in poss else np.zeros(len(poss), bool)
    kick_off = np.r_[True, np.diff(period) != 0][:len(poss)]
    set_piece = kick_off | poss.game_interruption_before.astype(str).str.contains(SET_PIECE).to_numpy()
    rows = []
    for j, taker in _taken_from(poss):
        loss: Any = poss.loc[j]
        t, f0 = int(team[j]), int(end[j] if taker is None else start[taker])
        over = int(np.append(start[restart & (start > f0)], last_frame)[0])      # the ball is dead
        back = np.flatnonzero((team == t) & (start > f0))[:1]
        regain = int(start[back[0]]) if len(back) and not restart[back[0]] else None
        regain = regain if regain is not None and regain < over else None
        over = over if regain is None else regain
        whistle = int(np.flatnonzero(match.period == period[j])[-1])
        stop = min(f0 + int(WINDOW_S * FPS), over, whistle)
        them = (team != t) & (start >= f0) & (period == period[j])
        theirs = them & (start <= stop)
        near = epv[theirs & (start <= f0 + DANGER_S * FPS)]
        shots = np.flatnonzero(them & shot & (start <= over) & (end <= f0 + SHOT_S * FPS))
        last_set = np.append(-1e9, start[set_piece & (start <= f0)])[-1]
        x, y = match.ball[f0] * match.attack_sign(t, period[j])
        rows.append((
            match.match_id, str(loss.event_id), int(period[j]), "feet" if taker is None else "pass",
            f0, str(loss.time_end if taker is None else poss.time_start[taker]), t,
            int(loss.player_id), float(x), float(y), (stop - f0) / FPS, bool(played[theirs].any()),
            (regain - f0) / FPS if regain is not None and regain <= f0 + WINDOW_S * FPS else np.nan,
            np.nanmax(near) if np.isfinite(near).any() else np.nan,
            (int(end[shots[0]]) - f0) / FPS if len(shots) else np.nan, bool(goal[shots].any()),
            _score(loss), bool(f0 - last_set <= SET_PIECE_S * FPS)))
    return pd.DataFrame(rows, columns=COLUMNS).sort_values("frame", ignore_index=True)


def to_review(losses: pd.DataFrame) -> pd.DataFrame:
    """The losses in which a run home can be judged: open play, the opponent really had the ball,
    and neither the ball came back nor a shot went off within three seconds."""
    return losses[losses.established & ~losses.set_piece & (losses.window_s >= JUDGE_S)
                  & ~(losses.shot_s <= JUDGE_S)]


def _score(loss: Any) -> str:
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
