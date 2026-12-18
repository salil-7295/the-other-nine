"""Experimental: the match review from other tracking data, through kloppy
(https://github.com/PySport/kloppy).

    from kloppy import tracab
    from othernine.adapters import from_kloppy
    from othernine.review import write_review

    dataset = tracab.load(meta_data="match.xml", raw_data="match.dat", coordinates="skillcorner")
    write_review(from_kloppy(dataset), "review.html")

The value map only needs positions. SkillCorner's event file also knows who lost the ball and who
pressed; here both are guessed from the positions:

* on the ball: the man nearest to it, within 2.5 m for half a second;
* a loss: a team had the ball for a second, then the other team did, and it never went dead;
* pressing: within 3.5 m of the ball between one and three seconds after the loss.

What to expect. On three matches that were not used to choose these settings, against the losses
worth reviewing in SkillCorner's own events (same team, within two seconds):

    match      in the events  guessed here  of the events' found  of the guessed real
    1927964               76            99                   72%                  56%
    1959846               76           102                   72%                  54%
    2006363               83           101                   66%                  54%

So nearly half of the moments it shows are not losses in the events. Counts come out about 30% too
high, more men seem to stay where they were (35% of the runs worth most instead of 26%), and a
team's average distance from home is mostly within two metres, but was nearly five out for one team
of six. Look at a moment on video before you show it, and do not compare teams on these numbers.

With your own losses the guessing of losses is skipped; who pressed and when the ball was won back
are still guessed. The review counts from the moment you give: for a pass cut out that should be
when the opponent has the ball, not when the pass was played.

    losses = [(e.period, e.timestamp, e.team) for e in events if ...]      # your idea of a loss
    from_kloppy(dataset, losses=losses)

What it cannot do:

* shots, scoring chances and the score at each loss: tracking does not hold them;
* extra time: only the two halves are read;
* name the loser for certain: with the losses of one match passed in, the man who lost it at his
  feet was right 96% of the time, the man whose pass was cut out only half of the time;
* promise anything for other providers: it was measured on SkillCorner data only. Data in which
  nobody marks dead balls (Metrica, for one) should do worse: without the marks the share of real
  losses fell by 12 points in a trial with an earlier version.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from datetime import timedelta
from typing import TYPE_CHECKING, Any

import numpy as np
import pandas as pd

from .io import FPS, Match

if TYPE_CHECKING:
    from kloppy.domain import TrackingDataset

__all__ = ["from_kloppy"]
REACH_M = 2.5           # the nearest man has the ball when it is this close to him ...
TOUCH_S = 0.5           # ... for this long: a pass flies past an opponent in less
KEEP_S = 1.0            # a team that had the ball for less never really had it to lose
FEET_S = 0.5            # the opponent has it this soon: lost at his feet, not a pass cut out
GONE_S = 1.0            # no ball in the data for this long: nobody knows, so treat it as dead
PRESS_M = 3.5
PRESS_S = (1.0, 3.0)    # at first everybody in the duel is near the ball; a presser still is later
SETTLED_S = 8.0         # after this long without the ball a team counts as defending in order
WIDE_M = 12.0           # full backs stand further out than this on average, centre-backs do not
CODES = {"ST": "CF", "CDM": "DM", "CAM": "AM", "LAM": "AM", "RAM": "AM", "ATT": "CF"}
COLUMNS = ["event_id", "event_type", "period", "frame_start", "frame_end", "time_start", "time_end",
           "duration", "team_id", "player_id", "end_type", "pass_outcome",
           "game_interruption_before", "game_interruption_after", "possession_epv_for_start",
           "possession_epv_for_end"]


def _stretches(x: np.ndarray) -> list[tuple[Any, int, int]]:
    """(value, first frame, last frame) of every stretch with the same value."""
    first = np.r_[0, np.flatnonzero(x[1:] != x[:-1]) + 1]
    return list(zip(x[first].tolist(), first.tolist(), np.r_[first[1:] - 1, len(x) - 1].tolist(),
                    strict=True))


def _dead_ball(ball: np.ndarray, stopped: np.ndarray, marked: bool,
               size: tuple[float, float]) -> np.ndarray:
    """True where play is stopped: the provider says so, the ball is off the pitch or not there."""
    dead = stopped | (np.abs(ball) > np.asarray(size) / 2).any(1)
    waiting = [np.isnan(ball[:, 0])]
    if not marked:      # nobody says when play stops: a ball that lies still waits for a free kick
        moved = np.linalg.norm(ball[2:] - ball[:-2], axis=1)
        waiting.append(np.r_[False, moved < 0.1, False])
    for mask in waiting:
        for yes, a, b in _stretches(mask):
            if yes and b - a + 1 >= GONE_S * FPS:
                dead[a:b + 1] = True
    return dead


def _restart(spot: np.ndarray, size: tuple[float, float]) -> str:
    """What the restart was, from where the ball was when play went on (find_losses needs to know
    set pieces: nobody is at his usual spot after one)."""
    to_goal_line, to_side = np.asarray(size) / 2 - np.abs(spot)
    if to_side < 2:
        return "corner" if to_goal_line < 3 else "throw_in"
    if to_goal_line < 7 and abs(spot[1]) < 11:
        return "goal_kick"
    return "kick_off" if np.hypot(*spot) < 2 else "free_kick"


def _roles(players: Sequence[Any], pos: np.ndarray, side: np.ndarray) -> np.ndarray:
    """Positions in the names roles.py knows. "Defender" or "midfielder" alone (Tracab) becomes a
    central or a wide one by where he stood; a starter without a position is just a "player"."""
    ahead = pos * np.where(side == 0, 1, -1)[:, None]                # his team attacks towards +x
    there = np.isfinite(ahead[..., 0])
    out = []
    for i, player in enumerate(players):
        code = getattr(player.starting_position, "code", None) or "UNK"
        y = ahead[there[:, i], i, 1].mean() if there[:, i].any() else 0.0
        flank = "L" if y > WIDE_M else "R" if y < -WIDE_M else ""
        if code in ("DEF", "FB"):
            code = f"{flank}B" if flank else "CB"
        elif code in ("MID", "WM"):
            code = f"{flank}M" if flank else "CM"
        elif code == "UNK":
            code = "player" if there[:60 * FPS, i].any() else "SUB"
        out.append(CODES.get(code, code))
    for team in (0, 1):         # no keeper named: the man who is mostly the deepest of his team
        mine = np.flatnonzero(side == team)
        if len(mine) and "GK" not in [out[i] for i in mine]:
            x = np.where(there[:, mine], ahead[:, mine, 0], np.inf)
            deepest = np.bincount(x.argmin(1)[there[:, mine].any(1)], minlength=len(mine))
            for i, share in zip(mine.tolist(), deepest / np.maximum(there[:, mine].sum(0), 1), strict=True):
                out[i] = "GK" if share > 0.5 else out[i]
    return np.array(out)


def _given(losses: Iterable[tuple[Any, Any, Any]], teams: Sequence[Any], start: dict[int, int],
           period: np.ndarray) -> dict[int, int]:
    """{frame: 0 for the home team, 1 for the away team} of the losses the user passed."""
    names = [{t.team_id, str(t.team_id), t.name, str(t.ground)} for t in teams]
    out = {}
    for when, seconds, team in losses:
        when = getattr(when, "id", when)
        if when not in (1, 2):
            continue                                                  # extra time is left out
        seconds = seconds.total_seconds() if isinstance(seconds, timedelta) else float(seconds)
        who = [i for i, t in enumerate(teams) if getattr(team, "team_id", team) in names[i]]
        frame = start.get(when, len(period)) + int(round(seconds * FPS))
        if len(who) != 1:
            raise ValueError(f"losses: team {team!r} is not one of {[t.name for t in teams]}")
        if seconds < 0 or frame >= len(period) or period[frame] != when:
            raise ValueError(f"losses: no tracking {seconds:.0f} s into period {when}; give the "
                             "seconds since that period kicked off, as kloppy does")
        out[frame] = who[0]
    return dict(sorted(out.items()))


def _touches(away: np.ndarray, side: np.ndarray, dead: np.ndarray,
             given: dict[int, int]) -> list[list[int]]:
    """[player, first frame, last frame] every time somebody has the ball for a moment, without the
    touches of a team that never really had it. `dead` is cleared where the user lists a loss."""
    man = np.where((away.min(1) < REACH_M) & ~dead, away.argmin(1), -1)
    sure, before = np.zeros(len(man), bool), -1
    had = [t for t in _stretches(man) if t[0] >= 0 and t[2] - t[1] + 1 >= TOUCH_S * FPS]
    for f, team in given.items():           # the team has the ball up to the loss, then the other
        for t, a, b in ((team, max(before + 1, f - FPS), f), (1 - team, f + 1, f + 1 + FPS)):
            dead[f if t == team else f + 1:f + 2] = False
            zone = np.arange(a, min(b + 1, len(man)))
            zone = zone[~dead[zone]]
            if not len(zone):
                continue
            mine = np.flatnonzero(side == t)
            p = int(mine[away[zone][:, mine].min(0).argmin()])
            if t == team:       # a pass cut out was lost by who played it, not by who stood there
                p = next((q for q, since, until in reversed(had)
                          if side[q] == t and since <= f <= until + 3 * FPS), p)
            man[zone], sure[zone] = p, True
        before = f
    joined = _joined(dead)

    def lasts(a: int, b: int, seconds: float) -> bool:
        return b - a + 1 >= seconds * FPS or bool(sure[a:b + 1].any())

    touches: list[list[int]] = []
    for p, a, b in _stretches(man):
        if p >= 0 and touches and touches[-1][0] == p and a - touches[-1][2] <= FPS \
                and joined(touches[-1][2], a):
            touches[-1][2] = b                                        # he only let it run
        elif p >= 0:
            touches.append([p, a, b])
    touches = [t for t in touches if lasts(t[1], t[2], TOUCH_S)]
    return [t for spell in _spells(touches, side, joined)
            if lasts(spell[0][1], spell[-1][2], KEEP_S) for t in spell]


def _joined(dead: np.ndarray) -> Callable[[int, int], bool]:
    """joined(a, b): was the ball in play all the time between these two frames?"""
    stops = np.cumsum(dead)
    return lambda a, b: bool(stops[a] == stops[b])


def _spells(touches: list[list[int]], side: np.ndarray,
            joined: Callable[[int, int], bool]) -> list[list[list[int]]]:
    """Touches grouped into one team's spells on the ball; a dead ball ends a spell."""
    out: list[list[list[int]]] = []
    for t in touches:
        if out and side[out[-1][-1][0]] == side[t[0]] and joined(out[-1][-1][2], t[1]):
            out[-1].append(t)
        else:
            out.append([t])
    return out


def from_kloppy(dataset: TrackingDataset, match_id: int = 0, title: dict[str, Any] | None = None,
                losses: Iterable[tuple[Any, Any, Any]] | None = None) -> Match:
    """A kloppy TrackingDataset as a Match, both halves (extra time is left out).

    losses   optional, your own: (period, seconds since it kicked off, team that lost the ball) for
             each. Kloppy's Period, timedelta and Team do as well as 2, 312.4 and "away", a team
             name or a team id. Only these count as losses then; who had the ball in between, who
             pressed and when it was won back still come from the tracking
    title    home_team_score, away_team_score, date_time for the head of the page, if kloppy does
             not know them
    """
    from kloppy.domain import BallState, Orientation

    nearest: dict[tuple[int, int], tuple[float, int]] = {}      # record closest to every 0.1 s
    for record in dataset.records:
        t = record.timestamp.total_seconds() * FPS
        slot, off = (record.period.id, round(t)), abs(t - round(t))
        if record.period.id in (1, 2) and t >= 0 and off < nearest.get(slot, (1.0, 0))[0]:
            nearest[slot] = off, id(record)
    chosen = {record: slot for slot, (_, record) in nearest.items()}
    data = dataset.filter(lambda r: id(r) in chosen)
    slots = [chosen[id(r)] for r in data.records]
    data = data.transform(to_orientation=Orientation.STATIC_HOME_AWAY,
                          to_coordinate_system="skillcorner")
    size = data.metadata.pitch_dimensions.pitch_length, data.metadata.pitch_dimensions.pitch_width
    home, away_team = teams = data.metadata.teams
    players = [p for t in teams for p in t.players]
    column = {p.player_id: i for i, p in enumerate(players)}
    side = np.array([0] * len(home.players) + [1] * len(away_team.players))

    length = {p: 1 + max((s for q, s in slots if q == p), default=-1) for p in (1, 2)}
    start = {1: 0, 2: length[1]}
    n = length[1] + length[2]
    period = np.repeat([1, 2], [length[1], length[2]])
    pos, ball = np.full((n, len(players), 2), np.nan), np.full((n, 2), np.nan)
    stopped = np.zeros(n, bool)
    for (half, tenth), record in zip(slots, data.records, strict=True):
        f = start[half] + tenth
        stopped[f] = record.ball_state == BallState.DEAD
        if record.ball_coordinates is not None:
            ball[f] = record.ball_coordinates.x, record.ball_coordinates.y
        for player, now in record.players_data.items():
            if now.coordinates is not None and player.player_id in column:
                pos[f, column[player.player_id]] = now.coordinates.x, now.coordinates.y

    given = None if losses is None else _given(losses, teams, start, period)
    dead = _dead_ball(ball, stopped, bool(stopped.any()), size)
    dead[start[2] - 1 if length[1] else 0] = True                     # half-time
    distance = np.linalg.norm(pos - ball[:, None], axis=-1)
    distance = np.where(np.isnan(distance), np.inf, distance)
    touches = _touches(distance, side, dead, given or {})
    events, phases = _events(touches, side, dead, period, start, ball, distance, size, given)

    score, date = data.metadata.score, data.metadata.date
    meta = {"home_team": {"id": 1, "short_name": home.name},
            "away_team": {"id": 2, "short_name": away_team.name},
            "home_team_side": ["left_to_right", "left_to_right"],
            "home_team_score": getattr(score, "home", None),
            "away_team_score": getattr(score, "away", None),
            "date_time": date.isoformat() if date else None, **(title or {}),
            "tracking_only": "guessed" if losses is None else "your own"}
    names = [(p.name or " ".join(filter(None, (p.first_name, p.last_name)))).strip()
             or f"No. {p.jersey_no}" for p in players]
    return Match(
        match_id=match_id, meta=meta, frame=np.arange(n), period=period, ball=ball, pos=pos,
        player_ids=np.arange(len(players)) + 1, player_team=side + 1,
        player_role=_roles(players, pos, side), player_name=np.array(names),
        player_number=np.array([int(p.jersey_no or 0) for p in players]),
        possession=np.full(n, ""), events=events, phases=phases)


def _events(touches: list[list[int]], side: np.ndarray, dead: np.ndarray, period: np.ndarray,
            start: dict[int, int], ball: np.ndarray, distance: np.ndarray,
            size: tuple[float, float], given: dict[int, int] | None
            ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The touches in the columns of SkillCorner's event and phase files that the review reads."""
    joined, rows, press = _joined(dead), [], []

    def clock(f: int) -> str:
        seconds = (f - start[period[f]]) / FPS + 45 * 60 * (period[f] - 1)
        return f"{int(seconds // 60):02d}:{seconds % 60:04.1f}"

    for j, (p, a, b) in enumerate(touches):
        then = touches[j + 1] if j + 1 < len(touches) else None
        before = touches[j - 1][2] if j else 0
        open_before, open_after = j and joined(before, a), then and joined(b, then[1])
        end, outcome = ("pass", "successful") if open_after else ("unknown", None)
        if then and open_after and side[then[0]] != side[p]:
            outcome = "unsuccessful" if given is None or b in given else None     # None: not a loss
            if outcome and then[1] - b <= FEET_S * FPS:
                end, outcome = "possession_loss", None
            f0 = b if end == "possession_loss" else then[1]
            first, last = (f0 + int(s * FPS) for s in PRESS_S)
            near = distance[first:last + 1] < PRESS_M
            for q in np.flatnonzero((side == side[p]) & near.any(0)):
                f = first + int(near[:, q].argmax())
                press.append(dict(event_id=f"{j}p{q}", event_type="on_ball_engagement",
                                  frame_start=f, frame_end=f + FPS, period=period[b],
                                  team_id=side[p] + 1, player_id=q + 1))
        restart = None
        if not open_before:
            live = max(np.flatnonzero(dead[before:a]) + before + 1, default=a)
            spots = ball[live:a + 1][np.isfinite(ball[live:a + 1, 0])]
            restart = _restart(spots[0], size) if len(spots) else "free_kick"
        rows.append(dict(
            event_id=str(j), event_type="player_possession", period=period[a], frame_start=a,
            frame_end=b, time_start=clock(a), time_end=clock(b), duration=(b - a) / FPS,
            team_id=side[p] + 1, player_id=p + 1, end_type=end, pass_outcome=outcome,
            game_interruption_before=restart,
            game_interruption_after=None if open_after else "dead_ball",
            possession_epv_for_start=np.nan, possession_epv_for_end=np.nan))
    settled = int(SETTLED_S * FPS)
    phases = [dict(team_in_possession_id=side[s[0][0]] + 1, frame_start=s[0][1] + settled,
                   frame_end=s[-1][2], team_out_of_possession_phase_type="medium_block")
              for s in _spells(touches, side, joined) if s[-1][2] - s[0][1] > settled]
    return (pd.DataFrame(rows + press, columns=COLUMNS),
            pd.DataFrame(phases, columns=["team_in_possession_id", "frame_start", "frame_end",
                                          "team_out_of_possession_phase_type"]))
