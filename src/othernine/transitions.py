"""The ten seconds after a possession loss: who presses, how the shape reforms, who leaves the gap.

One row per open-play possession loss (SkillCorner `player_possession` events with
end_type == "possession_loss"). Times are in seconds after the loss, which is the frame_end of the
losing possession.

Coordinates: tracking is normalised so the losing team attacks towards +x (it defends the goal at
-x). SkillCorner event coordinates are stored as if the acting team attacks towards +x, so an
opponent's event location is the negative of the losing team's normalised frame.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .io import FPS, Match
from .shape import TeamShape, normalise, team_shape

WINDOW_S = 10.0
PRESS_WINDOW_S = 5.0
RECOVERED_EXCESS_M = 0.5     # shape error within 0.5 m of the settled baseline
RECOVERED_HOLD_S = 1.0       # ... for one second


def _bool(series: pd.Series) -> pd.Series:
    return series.astype(str).str.lower().eq("true")


def _recovery_time(excess: np.ndarray) -> float:
    """First time (s) from which the excess stays below the threshold for RECOVERED_HOLD_S."""
    hold = int(RECOVERED_HOLD_S * FPS)
    ok = excess <= RECOVERED_EXCESS_M
    for t in range(0, len(ok) - hold + 1):
        if ok[t:t + hold].all():
            return t / FPS
    return np.nan


def _gap_owner(shape: TeamShape, frame: int, point_norm: np.ndarray):
    """The defender whose slot was nearest the point the opponent reached, and his deviation.

    "Whose zone was it?": the slot positions are placed around the team's current centroid; the
    owner is the slotted player nearest the reception point. His deviation from his own slot at
    that frame says whether he was there or had left it.
    """
    norm = shape.norm[frame]
    centroid = np.nanmean(norm, axis=0)
    slots = shape.slots_at(frame)
    slot_pos = centroid + slots
    present = ~np.isnan(norm[:, 0]) & ~np.isnan(slots[:, 0])
    if not present.any() or np.isnan(point_norm).any():
        return None, np.nan, np.nan
    dist = np.where(present, np.linalg.norm(slot_pos - point_norm, axis=1), np.inf)
    q = int(np.argmin(dist))
    return int(shape.players[q]), float(shape.deviation[frame, q]), float(dist[q])


def match_transitions(match: Match) -> tuple[pd.DataFrame, np.ndarray, dict[int, TeamShape]]:
    """Per-loss table for one match, plus the shape-error curves (rows aligned with the table)."""
    ev = match.events
    poss = ev[ev.event_type == "player_possession"].sort_values("frame_start")
    eng = ev[ev.event_type == "on_ball_engagement"]
    # Open-play losses only: the ball stays in play after the loss.
    losses = poss[(poss.end_type == "possession_loss") & poss.game_interruption_after.isna()]
    restarts = poss[poss.game_interruption_before.notna()].frame_start.to_numpy()

    shapes = {t: team_shape(match, t) for t in (match.home_id, match.away_id)}
    ball_norm = {t: normalise(match, t, match.ball) for t in shapes}
    n_window = int(WINDOW_S * FPS)
    n_frames = len(match.frame)

    rows, curves = [], []
    for _, loss in losses.iterrows():
        team = int(loss.team_id)
        opp = match.away_id if team == match.home_id else match.home_id
        f0 = int(loss.frame_end)
        period = int(loss.period)
        f_end = f0 + n_window
        in_period = np.flatnonzero(match.period[f0:min(f_end, n_frames - 1) + 1] == period)
        last = f0 + (in_period[-1] if len(in_period) else 0)

        # The window ends when the ball goes dead (the next restart) ...
        later = restarts[restarts > f0]
        dead = int(later[0]) if len(later) else f_end
        # ... or when the losing team wins the ball back in open play.
        own_next = poss[(poss.team_id == team) & (poss.frame_start > f0)].head(1)
        regain_frame = None
        if len(own_next) and pd.isna(own_next.game_interruption_before.iloc[0]):
            regain_frame = int(own_next.frame_start.iloc[0])
            if regain_frame >= dead:
                regain_frame = None
        stop = min(f_end, last, dead, regain_frame if regain_frame is not None else f_end)

        opp_poss = poss[(poss.team_id == opp) & (poss.frame_start >= f0)
                        & (poss.frame_start <= stop)]
        back_break = _bool(opp_poss.last_line_break) | _bool(opp_poss.second_last_line_break)
        any_break = back_break | _bool(opp_poss.first_line_break)
        shot = _bool(opp_poss.lead_to_shot) | opp_poss.end_type.eq("shot")
        # Established: the opponent really took the ball, rather than a loose ball the losing
        # team picked straight back up. One of its possessions lasts 1 s or ends in a pass.
        established = bool(((opp_poss.duration >= 1.0) | opp_poss.end_type.eq("pass")).any())
        # How far the opponent moved the ball towards the losing team's goal (-x), in metres.
        bx = ball_norm[team][f0:stop + 1, 0]
        progress = float(bx[0] - np.nanmin(bx)) if len(bx) and not np.isnan(bx).all() else np.nan
        # Fixed horizon: ground conceded by 5 s, only when the window lasts 5 s (no regain or
        # dead ball before), so the measure does not depend on how the window ended.
        h = int(5 * FPS)
        # Outcome after the predictor: ground conceded between 3 s and 8 s.
        a3, a8 = 3 * FPS, 8 * FPS
        progress_3_8 = (float(bx[a3] - np.nanmin(bx[a3:a8 + 1]))
                        if len(bx) > a8 and not np.isnan(bx[a3:a8 + 1]).all() else np.nan)
        progress_5s = (float(bx[0] - np.nanmin(bx[:h + 1]))
                       if len(bx) > h and not np.isnan(bx[:h + 1]).all() else np.nan)

        # Pressing reaction of the losing team.
        e = eng[(eng.team_id == team) & (eng.frame_start >= f0) & (eng.frame_start <= stop)]
        e5 = e[e.frame_start <= f0 + PRESS_WINDOW_S * FPS]

        # Shape reformation.
        shape = shapes[team]
        curve = np.full(n_window + 1, np.nan)
        seg = shape.error[f0:stop + 1] - shape.baseline
        curve[:len(seg)] = seg[:n_window + 1]
        curves.append(curve)

        f_clip = min(f0, n_frames - 1)
        norm_now = shape.norm[f_clip]
        ball_x = ball_norm[team][f_clip, 0]
        behind = int(np.sum(norm_now[:, 0] < ball_x)) if not np.isnan(ball_x) else np.nan

        # Gap: the first pass of the opponent that broke one of the back two lines.
        gap_player = gap_dev = gap_dist = np.nan
        gap_time = np.nan
        if back_break.any():
            breaker = opp_poss[back_break.values].iloc[0]
            nxt = poss[(poss.frame_start > breaker.frame_end)].head(1)
            if len(nxt) and int(nxt.team_id.iloc[0]) == opp:
                point = -np.array([nxt.x_start.iloc[0], nxt.y_start.iloc[0]], dtype=float)
                f_pass = int(breaker.frame_end)
                pid, gap_dev, gap_dist = _gap_owner(shape, f_pass, point)
                gap_player = match.player_ids[pid] if pid is not None else np.nan
                gap_time = (f_pass - f0) / FPS

        regained = regain_frame is not None and regain_frame <= f_end
        ball_dead_s = (dead - f0) / FPS if dead <= f_end else np.nan
        if back_break.any() or shot.any():
            outcome = "line_broken"
        elif regained:
            outcome = "regain"
        else:
            outcome = "neutral"

        rows.append({
            "match_id": match.match_id, "event_id": loss.event_id, "period": period,
            "frame": f0, "team_id": team, "team": match.team_name(team),
            "opponent": match.team_name(opp), "player_id": loss.player_id,
            "player_position": loss.player_position, "third": loss.third_end,
            "x": loss.x_end, "y": loss.y_end,
            "regained": regained,
            "regain_s": (regain_frame - f0) / FPS if regained else np.nan,
            "ball_dead_s": ball_dead_s,
            "first_engagement_s": (e.frame_start.min() - f0) / FPS if len(e) else np.nan,
            "n_engagements": len(e),
            "n_pressers_5s": e5.player_id.nunique(),
            "counter_press": bool(e.event_subtype.eq("counter_press").any()),
            "behind_ball": behind,
            "shape_excess_0s": curve[0],
            "shape_excess_3s": curve[3 * FPS],
            "recovery_s": _recovery_time(curve[~np.isnan(curve)]),
            "line_broken_any": bool(any_break.any()),
            "line_broken_back": bool(back_break.any()),
            "shot_conceded": bool(shot.any()),
            "epv_conceded_max": pd.to_numeric(opp_poss.possession_epv_for_end,
                                              errors="coerce").max(),
            "gap_player_id": gap_player, "gap_deviation_m": gap_dev,
            "gap_slot_distance_m": gap_dist, "gap_time_s": gap_time,
            "established": established,
            "ball_progress_m": progress,
            "ball_progress_5s_m": progress_5s,
            "ball_progress_3_8s_m": progress_3_8,
            "window_s": (stop - f0) / FPS,
            "outcome": outcome,
        })
    table = pd.DataFrame(rows)
    if len(table):
        names = dict(zip(match.player_ids, match.player_name))
        roles = dict(zip(match.player_ids, match.player_role))
        table["gap_player"] = table.gap_player_id.map(names)
        table["gap_player_role"] = table.gap_player_id.map(roles)
    return table, np.array(curves).reshape(-1, n_window + 1), shapes


DEFENDER_RECOVERED_M = 1.0   # within 1 m of his own organised median deviation


def defender_recovery(match: Match, losses: pd.DataFrame,
                      shapes: dict[int, TeamShape]) -> pd.DataFrame:
    """One row per (loss, outfield defender of the losing team).

    excess_t = deviation from his slot minus his own median deviation in organised defending,
    so 0 means "as settled as he usually is". recovery_s is the first time from which his excess
    stays within DEFENDER_RECOVERED_M for RECOVERED_HOLD_S, inside the loss window.
    """
    hold = int(RECOVERED_HOLD_S * FPS)
    rows = []
    medians = {}
    for team, shape in shapes.items():
        with np.errstate(all="ignore"):
            medians[team] = np.nanmedian(np.where(shape.organised[:, None], shape.deviation,
                                                  np.nan), axis=0)
    for _, loss in losses.iterrows():
        team = int(loss.team_id)
        shape = shapes[team]
        f0 = int(loss.frame)
        n = int(round(loss.window_s * FPS)) + 1
        dev = shape.deviation[f0:f0 + n] - medians[team][None]
        for q, p in enumerate(shape.players):
            series = dev[:, q]
            if np.isnan(series[0]) or np.isnan(medians[team][q]):
                continue
            ok = series <= DEFENDER_RECOVERED_M
            rec = np.nan
            for t in range(0, len(ok) - hold + 1):
                if ok[t:t + hold].all():
                    rec = t / FPS
                    break
            rows.append({
                "match_id": match.match_id, "event_id": loss.event_id, "team": loss.team,
                "player_id": int(match.player_ids[p]), "player": match.player_name[p],
                "role": match.player_role[p], "window_s": loss.window_s,
                "excess_0s": series[0],
                "excess_3s": series[3 * FPS] if len(series) > 3 * FPS else np.nan,
                "recovery_s": rec,
                "censored": bool(np.isnan(rec)),
            })
    return pd.DataFrame(rows)
