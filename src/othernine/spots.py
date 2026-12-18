"""Where each player usually stands when his team defends in order, given where the ball is.

For every outfield player: a small ridge regression of his position on the ball position (with
squares and the product), learned only from his own team's organised defending in this match. No
formation labels, no zones: the answer moves smoothly with the ball.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .io import Match
from .valuemap import HALF_LENGTH, HALF_WIDTH

ORGANISED = ("low_block", "medium_block", "high_block")
MIN_FRAMES = 300        # 30 s of organised defending before a player gets a usual spot


def ball_terms(ball: np.ndarray) -> np.ndarray:
    """(N, 2) ball positions -> (N, 6): one, x, y, their squares and their product."""
    x, y = ball[:, 0] / HALF_LENGTH, ball[:, 1] / HALF_WIDTH
    return np.column_stack([np.ones(len(ball)), x, y, x * x, y * y, x * y])


@dataclass
class UsualSpots:
    """Where each outfield player of one team usually stands, as a function of the ball."""

    players: np.ndarray     # (Q,) indices into the match's players
    coef: np.ndarray        # (Q, 6, 2), NaN for a player with too little organised defending
    low: np.ndarray         # (2,) ball positions are clipped to what was seen: 1st percentile ...
    high: np.ndarray        # (2,) ... to 99th

    @classmethod
    def fit(cls, ball: np.ndarray, positions: np.ndarray, players: np.ndarray | None = None,
            step: int = 5) -> UsualSpots:
        """ball (F, 2) and positions (F, Q, 2), organised-defending frames only."""
        players = np.arange(positions.shape[1]) if players is None else np.asarray(players)
        enough = (~np.isnan(positions[..., 0])).sum(0) >= MIN_FRAMES
        ball, positions = ball[::step], positions[::step]
        coef = np.full((positions.shape[1], 6, 2), np.nan)
        penalty = np.diag([0.0, 1, 1, 1, 1, 1])
        terms = ball_terms(ball)
        for q in np.flatnonzero(enough):
            there = ~np.isnan(positions[:, q, 0])
            a = terms[there]
            coef[q] = np.linalg.solve(a.T @ a + penalty, a.T @ positions[there, q])
        low, high = np.nanpercentile(ball, [1, 99], axis=0) if len(ball) else np.zeros((2, 2))
        return cls(players, coef, low, high)

    def at(self, ball: np.ndarray) -> np.ndarray:
        """(N, 2) ball positions -> (N, Q, 2) usual spots."""
        terms = ball_terms(np.clip(np.atleast_2d(ball), self.low, self.high))
        return np.einsum("nf,qfk->nqk", terms, self.coef)


def organised_frames(match: Match, team_id: int) -> np.ndarray:
    """Frames in which SkillCorner tags the team as defending in a low, medium or high block."""
    mask = np.zeros(len(match.frame), dtype=bool)
    ph = match.phases
    rows = ph[(ph.team_in_possession_id != team_id)
              & ph.team_out_of_possession_phase_type.isin(ORGANISED)]
    for start, end in zip(rows.frame_start, rows.frame_end, strict=True):
        mask[int(start):int(end) + 1] = True
    return mask


def usual_spots(match: Match, team_id: int) -> UsualSpots:
    """The usual spots of one team, learned from its own organised defending in this match."""
    players = match.outfield(team_id)
    ball = match.facing(team_id, match.ball)
    frames = np.flatnonzero(organised_frames(match, team_id) & ~np.isnan(ball[:, 0]))
    positions = match.facing(team_id, match.pos[:, players])
    return UsualSpots.fit(ball[frames], positions[frames], players)
