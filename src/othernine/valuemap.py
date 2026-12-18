"""What a defender's position is worth, learned from real possessions.

The idea in three lines:

* every outfield defender adds his own number to the danger of a moment, and that number depends
  only on where he stands relative to the ball and his own goal;
* the numbers are learned by ridge regression on real possessions, with the ball, the attackers and
  the expected possession value (EPV) of the moment held fixed;
* a run is then worth the difference between two positions.

Units: danger is the highest EPV the opponent reaches in the next eight seconds, on the log scale,
so one point is about one per cent. Worth is positive when the end of the run goes with less danger.

Coordinates: metres, centre of the pitch at (0, 0), and the defending team attacks towards +x, so
its own goal is at (-52.5, 0). Everything here takes plain numpy arrays: no data provider needed.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from numpy.typing import ArrayLike

OWN_GOAL = (-52.5, 0.0)
HALF_LENGTH, HALF_WIDTH = 52.5, 34.0
KERNEL_M = 8.0                 # width of every kernel, and the spacing of their centres
RIDGE = 3000.0                 # penalty on the position kernels (chosen on the ten fitting matches)
MIN_PRESENCE = 0.02            # kernels that almost never saw a defender are dropped
DANGER_FLOOR = 0.005           # EPV below this is treated as this before taking logs
DEFAULT_MAP = Path(__file__).parent / "models" / "valuemap.json"


def _moments(ball: ArrayLike, *players: ArrayLike
             ) -> tuple[Callable[[np.ndarray], np.ndarray], np.ndarray, list[np.ndarray]]:
    """Check the shapes: ball (N, 2) and players (N, P, 2), or one moment without the N: ball (2,)
    and players (P, 2) or (2,). Returns a function that gives the answer the shape of the question,
    then ball and players with all their axes."""
    at, them = np.asarray(ball, float), [np.asarray(p, float) for p in players]
    back = lambda answer: answer
    if at.shape == (2,) and all(p.shape[-1:] == (2,) and p.ndim <= 2 for p in them):
        one = all(p.ndim == 1 for p in them)
        back = (lambda answer: answer[0, 0]) if one else (lambda answer: answer[0])
        at, them = at[None], [p.reshape(1, -1, 2) for p in them]
    if at.ndim != 2 or at.shape[1] != 2 or any(
            p.ndim != 3 or p.shape[2] != 2 or len(p) != len(at) for p in them):
        raise ValueError("expected (x, y) in metres: ball (2,) with players (2,) or (P, 2), or many "
                         "moments at once: ball (N, 2) with players (N, P, 2)")
    return back, at, them


def goal_frame(points: np.ndarray, ball: np.ndarray) -> np.ndarray:
    """Positions seen from the ball, looking at the own goal.

    points (N, P, 2), ball (N, 2) -> (N, P, 2) with
    u: metres from the ball along the line to the own goal (positive = goal side of the ball),
    w: metres across that line (positive = towards the middle of the pitch, whichever side the
       ball is on), so left and right share one map.
    """
    points, ball = np.asarray(points, float), np.asarray(ball, float)
    to_goal = np.array(OWN_GOAL) - ball
    to_goal = to_goal / np.maximum(np.linalg.norm(to_goal, axis=1, keepdims=True), 1e-9)
    side = np.where(ball[:, 1] > 0, 1.0, -1.0)[:, None]
    dx, dy = points[..., 0] - ball[:, None, 0], points[..., 1] - ball[:, None, 1]
    u = dx * to_goal[:, None, 0] + dy * to_goal[:, None, 1]
    w = -dx * to_goal[:, None, 1] + dy * to_goal[:, None, 0]
    return np.stack([u, side * w], axis=-1)


def default_centres() -> np.ndarray:
    """(K, 2): the kernel centres, a grid of 8 m around the ball in the goal frame."""
    u, w = np.meshgrid(np.arange(-24, 56.1, KERNEL_M), np.arange(-32, 56.1, KERNEL_M))
    return np.column_stack([u.ravel(), w.ravel()])


def kernels(points: np.ndarray, ball: np.ndarray, centres: np.ndarray, width: float) -> np.ndarray:
    """(N, P, K): how close every player is to every kernel centre, 1 = on it. NaN when absent."""
    rel = goal_frame(points, ball)
    d2 = ((rel[:, :, None] - centres[None, None]) ** 2).sum(-1)
    return np.exp(-d2 / (2 * width * width))


def context(ball: np.ndarray, ball_speed: np.ndarray, epv: np.ndarray) -> np.ndarray:
    """What is held fixed: where the ball is (flexibly), how fast it comes, and the EPV now."""
    x, y = ball[:, 0] / HALF_LENGTH, np.abs(ball[:, 1]) / HALF_WIDTH
    powers = [x ** i * y ** j for i in range(5) for j in range(4) if 0 < i + j <= 5]
    return np.column_stack([np.ones(len(x)), *powers, np.nan_to_num(ball_speed) / 10, epv, epv ** 2])


@dataclass
class Possessions:
    """Opponent possessions, one row each. Absent players are NaN."""

    ball: np.ndarray          # (N, 2) at the start of the possession
    ball_speed: np.ndarray    # (N,) m/s towards the defending team's goal
    epv: np.ndarray           # (N,) EPV at the start
    defenders: np.ndarray     # (N, 10, 2) outfield players of the defending team
    attackers: np.ndarray     # (N, 10, 2) outfield players of the team on the ball
    danger: np.ndarray        # (N,) highest EPV reached in the next 8 s, NaN if unknown
    match: np.ndarray         # (N,) match id

    def __len__(self) -> int:
        return len(self.ball)

    def take(self, rows: np.ndarray) -> Possessions:
        """Only these rows (indices or a mask)."""
        return Possessions(**{k: getattr(self, k)[rows] for k in self.__dataclass_fields__})

    @property
    def log_danger(self) -> np.ndarray:
        """(N,): what the map learns to explain; NaN where the danger is unknown."""
        return np.log(np.clip(np.asarray(self.danger, float), DANGER_FLOOR, None))


def _ridge(design: np.ndarray, target: np.ndarray, penalty: np.ndarray) -> np.ndarray:
    return np.linalg.solve(design.T @ design + np.diag(penalty), design.T @ target)


@dataclass
class ValueMap:
    """What a defender's position is worth: `load` the one that comes with the package, or `fit` one."""

    centres: np.ndarray               # (K, 2) kernel centres in the goal frame
    width: float
    defend: np.ndarray                # (K,) log danger added by one defender standing on a centre
    attack: np.ndarray                # (K,) the same for one attacker
    context_coef: np.ndarray          # (J,) ball and EPV part, fitted together with the players
    context_only: np.ndarray          # (J,) ball and EPV part, fitted without any player
    density: np.ndarray               # (K,) defenders around each centre in the fitting data
    min_density: float                # below this the map stays silent
    defend_loo: np.ndarray = field(default_factory=lambda: np.zeros((0, 0)))
    info: dict[str, Any] = field(default_factory=dict)

    # -- reading the map ---------------------------------------------------------------------
    # Every method takes many moments at once, players (N, P, 2) with ball (N, 2), and answers
    # (N, P); or one moment, players (P, 2) or (2,) with ball (2,).
    def value(self, points: ArrayLike, ball: ArrayLike) -> np.ndarray:
        """Log danger each defender adds where he stands (negative = he lowers it)."""
        back, at, (where,) = _moments(ball, points)
        return back(kernels(where, at, self.centres, self.width) @ self.defend)

    def worth(self, start: ArrayLike, end: ArrayLike, ball: ArrayLike) -> np.ndarray:
        """About how many per cent less danger goes with a defender at `end`, not at `start`."""
        return 100 * (self.value(start, ball) - self.value(end, ball))

    def worth_error(self, start: ArrayLike, end: ArrayLike, ball: ArrayLike) -> np.ndarray:
        """Jackknife standard error of `worth`, leaving out one match at a time."""
        back, at, (here, there) = _moments(ball, start, end)
        n = len(self.defend_loo)
        if n < 2:
            return back(np.full(here.shape[:2], np.nan))
        move = (kernels(here, at, self.centres, self.width)
                - kernels(there, at, self.centres, self.width))
        each = 100 * move @ self.defend_loo.T
        return back(np.sqrt((n - 1) / n * ((each - each.mean(-1, keepdims=True)) ** 2).sum(-1)))

    def support(self, points: ArrayLike, ball: ArrayLike) -> np.ndarray:
        """How many defenders the fitting data had around each position, on average."""
        back, at, (where,) = _moments(ball, points)
        near = kernels(where, at, self.centres, self.width)
        return back(near @ self.density / np.maximum(near.sum(-1), 0.25))

    def supported(self, points: ArrayLike, ball: ArrayLike) -> np.ndarray:
        """False where the fitting data almost never had a defender. Do not price those."""
        return np.nan_to_num(self.support(points, ball), nan=0.0) >= self.min_density

    def adjustment(self, defenders: np.ndarray, attackers: np.ndarray,
                   ball: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """(N,), (N,): the summed defender part and attacker part of log danger."""
        near_d = np.nansum(kernels(defenders, ball, self.centres, self.width), axis=1)
        near_a = np.nansum(kernels(attackers, ball, self.centres, self.width), axis=1)
        return near_d @ self.defend, near_a @ self.attack

    # -- learning it -------------------------------------------------------------------------
    @classmethod
    def fit(cls, data: Possessions, ridge: float = RIDGE, leave_one_out: bool = True,
            info: dict[str, Any] | None = None) -> ValueMap:
        """Learn a map from possessions. `info` is kept with it, for whoever opens the file later."""
        centres = default_centres()
        near_d = np.nansum(kernels(data.defenders, data.ball, centres, KERNEL_M), axis=1)
        near_a = np.nansum(kernels(data.attackers, data.ball, centres, KERNEL_M), axis=1)
        base, y = context(data.ball, data.ball_speed, data.epv), data.log_danger
        known = np.isfinite(y)

        def solve(rows: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
            near = np.hstack([near_d, near_a])[rows]
            sd, used = near.std(0) + 1e-9, near.mean(0) > MIN_PRESENCE
            design = np.hstack([base[rows], near[:, used] / sd[used]])
            penalty = np.r_[np.full(base.shape[1], 1e-3), np.full(used.sum(), float(ridge))]
            coef = _ridge(design, y[rows], penalty)
            weights = np.zeros(near.shape[1])
            weights[used] = coef[base.shape[1]:] / sd[used]
            return coef[:base.shape[1]], weights[:len(centres)], weights[len(centres):]

        coef, defend, attack = solve(known)
        alone = _ridge(base[known], y[known], np.full(base.shape[1], 1e-3))
        matches = np.unique(data.match)
        loo = (np.array([solve(known & (data.match != m))[1] for m in matches])
               if leave_one_out and len(matches) > 1 else np.zeros((0, len(centres))))
        out = cls(centres, KERNEL_M, defend, attack, coef, alone, near_d[known].mean(0), 0.0, loo,
                  dict(info or {}))
        seen = out.support(data.defenders[known], data.ball[known])
        out.min_density = float(np.nanquantile(seen, 0.05))     # silent on the rarest 5 per cent
        return out

    # -- saving and loading --------------------------------------------------------------------
    def save(self, path: str | Path) -> None:
        """Write the map to a JSON file that `load` reads."""
        def short(a: np.ndarray) -> list[float]:
            return [float(f"{v:.8g}") for v in np.ravel(a)]

        k = len(self.centres)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps({
            "info": self.info, "width": self.width, "min_density": self.min_density,
            "centres": np.round(self.centres, 3).tolist(), "defend": short(self.defend),
            "attack": short(self.attack), "density": short(self.density),
            "context_coef": short(self.context_coef), "context_only": short(self.context_only),
            "defend_loo": [short(r) for r in self.defend_loo.reshape(-1, k)]}) + "\n",
            encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path | None = None) -> ValueMap:
        """The map shipped with the package, or one saved with `save`."""
        z = json.loads(Path(path or DEFAULT_MAP).read_text(encoding="utf-8"))
        a = {k: np.array(z[k], float) for k in ("centres", "defend", "attack", "context_coef",
                                                "context_only", "density")}
        loo = np.array(z["defend_loo"], float).reshape(-1, len(a["centres"]))
        return cls(a["centres"], float(z["width"]), a["defend"], a["attack"], a["context_coef"],
                   a["context_only"], a["density"], float(z["min_density"]), loo, z["info"])
