"""Price the runs of the players who do not press after a loss.

Everything is judged with the ball where it was lost, so it only uses what the player could know
at that moment.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .io import FPS, Match
from .losses import pressers
from .spots import UsualSpots
from .valuemap import ValueMap

SECONDS = 3.0             # the window in which a run home is judged
HOME_SPEED = 5.0          # m/s: a firm run, not a sprint


@dataclass
class Runs:
    """One loss, one entry per outfield player on the pitch. Worth: about % less danger."""

    start: np.ndarray       # (P, 2) at the loss
    end: np.ndarray         # (P, 2) after SECONDS
    home: np.ndarray        # (P, 2) his usual spot for the ball where it was lost
    target: np.ndarray      # (P, 2) how far home he could be after SECONDS at HOME_SPEED
    offered: np.ndarray     # (P,) worth of that run home
    offered_se: np.ndarray  # (P,) its standard error (jackknife over the fitting matches)
    made: np.ndarray        # (P,) worth of the run he made
    made_se: np.ndarray     # (P,)
    own: np.ndarray         # (P,) the part of `made` beyond moving like the others
    metres: np.ndarray      # (P,) length of his run
    priced: np.ndarray      # (P,) bool: has a usual spot and stands where the map has data
    pressed: np.ndarray     # (P,) bool: went to the ball, so not one of "the other nine"

    @property
    def key(self) -> int | None:
        """The non-presser whose run home is worth most, or None if nobody can be priced."""
        ok = self.priced & ~self.pressed
        return int(np.argmax(np.where(ok, self.offered, -np.inf))) if ok.any() else None


def price_runs(value_map: ValueMap, path: np.ndarray, ball: np.ndarray, home: np.ndarray,
               pressed: np.ndarray | None = None, seconds: float = SECONDS) -> Runs:
    """path (T, P, 2): positions from the loss to `seconds` later. ball (2,): where it was lost.
    home (P, 2): usual spots. All with the defending team attacking towards +x."""
    path, home = np.asarray(path, float), np.asarray(home, float)
    ball = np.asarray(ball, float).reshape(1, 2)
    pressed = np.zeros(path.shape[1], bool) if pressed is None else np.asarray(pressed, bool)
    start, end = path[0], path[-1]
    way = home - start
    distance = np.linalg.norm(way, axis=1)
    reach = np.minimum(distance, HOME_SPEED * seconds)
    target = start + way * (reach / np.maximum(distance, 1e-6))[:, None]

    def worth(a, b):
        return (value_map.worth(a[None], b[None], ball)[0],
                value_map.worth_error(a[None], b[None], ball)[0])

    offered, offered_se = worth(start, target)
    made, made_se = worth(start, end)
    move = np.where(pressed[:, None], np.nan, end - start)
    others = np.sum(~np.isnan(move[:, 0])) - (~np.isnan(move[:, 0])).astype(int)
    with np.errstate(invalid="ignore", divide="ignore"):
        block = (np.nansum(move, axis=0) - np.nan_to_num(move)) / others[:, None]
    own = worth(start + block, end)[0]
    step = np.linalg.norm(np.diff(path[::2], axis=0), axis=-1)
    known = (value_map.supported(start[None], ball)[0] & value_map.supported(target[None], ball)[0]
             & np.isfinite(offered) & np.isfinite(made))
    return Runs(start, end, home, target, offered, offered_se, made, made_se, own,
                np.nansum(step, axis=0), known, pressed)


def loss_runs(match: Match, loss, spots: UsualSpots, value_map: ValueMap,
              seconds: float = SECONDS) -> Runs | None:
    """`price_runs` for one row of `find_losses`; None if it ended before `seconds`."""
    f0, f1 = int(loss.frame), int(loss.frame) + int(round(seconds * FPS))
    ball = match.facing(loss.team_id, match.ball)[f0:f1 + 1] if f1 < len(match.frame) else None
    if ball is None or loss.window_s < seconds or np.isnan(ball[[0, -1], 0]).any():
        return None
    went = pressers(match, loss.team_id, f0, f1)
    sign = match.attack_sign(loss.team_id, loss.period)
    path = match.pos[f0:f1 + 1][:, spots.players].astype(float) * sign
    return price_runs(value_map, path, ball[0], spots.at(ball[:1])[0],
                      np.array([int(i) in went for i in match.player_ids[spots.players]]), seconds)
