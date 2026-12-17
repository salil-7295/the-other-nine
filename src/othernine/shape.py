"""A team's settled defensive shape, and how far each player is from it at every frame.

The shape is learned per team and per match from its own organised defending: the frames where
the team is out of possession in a low, medium or high block (SkillCorner Phases of Play). Each
outfield player's slot is his mean position relative to the team's outfield centroid in those
frames, with the team attacking towards +x. At any frame, a player's deviation is the distance
between where he is relative to the centroid and where his slot is. The team's shape error is the
mean deviation of its outfield players.

Slots are conditioned on a 3 x 3 ball zone (a block shifts with the ball). Every player also has
his own usual deviation, his median in organised defending (a full-back who always roams is not
"out of shape" when he roams). Shape debt at a frame is the mean, over the team's outfield
players, of (deviation - his own median): 0 means the team is as settled as it usually is.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .io import Match

ORGANISED_BLOCKS = ("low_block", "medium_block", "high_block")
MIN_TEMPLATE_FRAMES = 300  # 30 s of organised defending before a player gets a slot


@dataclass
class TeamShape:
    team_id: int
    players: np.ndarray       # (Q,) indices into Match players (outfield, ever on the pitch)
    norm: np.ndarray          # (F, Q, 2) positions, team attacking +x
    slots: np.ndarray         # (Q, 2) template offsets from the centroid, NaN if no slot
    organised: np.ndarray     # (F,) bool, frames of organised defending
    deviation: np.ndarray     # (F, Q) distance from slot, NaN when absent or slot-less
    error: np.ndarray         # (F,) mean deviation over outfield players
    baseline: float           # median error over organised frames
    player_median: np.ndarray # (Q,) each player's median deviation in organised frames
    debt: np.ndarray          # (F,) shape debt: mean over players of (deviation - own median)
    zone_slots: np.ndarray    # (9, Q, 2) slots per ball zone
    zone: np.ndarray          # (F,) ball zone per frame, -1 unknown

    def slots_at(self, frame: int) -> np.ndarray:
        z = int(self.zone[frame])
        return self.zone_slots[z] if z >= 0 else self.slots


def normalise(match: Match, team_id: int, xy: np.ndarray) -> np.ndarray:
    """Rotate tracking coordinates so that the team attacks towards +x in both periods.

    xy has the frame axis first. Frames outside a period keep their sign (+1).
    """
    sign = np.ones(len(match.period), dtype=np.float32)
    for period in (1, 2):
        sign[match.period == period] = match.attack_sign(team_id, period)
    shape = (len(sign),) + (1,) * (xy.ndim - 1)
    return xy * sign.reshape(shape)


def organised_frames(match: Match, team_id: int) -> np.ndarray:
    mask = np.zeros(len(match.frame), dtype=bool)
    ph = match.phases
    rows = ph[(ph.team_in_possession_id != team_id)
              & ph.team_out_of_possession_phase_type.isin(ORGANISED_BLOCKS)]
    for start, end in zip(rows.frame_start, rows.frame_end):
        mask[int(start):int(end) + 1] = True
    return mask


X_EDGES = (-17.5, 17.5)   # ball in the team's own third, the middle third, the far third
Y_EDGES = (-11.0, 11.0)   # ball on the left, in the centre, on the right


def ball_zone(ball_norm: np.ndarray) -> np.ndarray:
    """3 x 3 zone of the ball (0..8), -1 when the ball position is unknown."""
    zx = np.digitize(ball_norm[:, 0], X_EDGES)
    zy = np.digitize(ball_norm[:, 1], Y_EDGES)
    zone = zx * 3 + zy
    return np.where(np.isnan(ball_norm).any(axis=1), -1, zone)


def _slots(rel: np.ndarray, frames: np.ndarray) -> np.ndarray:
    """Mean offset from the centroid per player over the given frames, NaN if too few."""
    sel = np.where(frames[:, None, None], rel, np.nan)
    counts = (~np.isnan(sel[..., 0])).sum(axis=0)
    with np.errstate(all="ignore"):
        mean = np.nanmean(sel, axis=0)
    return np.where((counts >= MIN_TEMPLATE_FRAMES)[:, None], mean, np.nan)


def team_shape(match: Match, team_id: int) -> TeamShape:
    """Template slots are conditioned on the ball's zone: a block shifts with the ball.

    For each of 9 ball zones the slot is the mean offset in organised frames with the ball in that
    zone. A zone with too few frames for a player falls back to his overall slot.
    """
    players = match.team_players(team_id, outfield=True)
    norm = normalise(match, team_id, match.pos[:, players, :])
    with np.errstate(all="ignore"):
        centroid = np.nanmean(norm, axis=1, keepdims=True)
    rel = norm - centroid
    zone = ball_zone(normalise(match, team_id, match.ball))

    organised = organised_frames(match, team_id)
    slots = _slots(rel, organised)
    zone_slots = np.stack([_slots(rel, organised & (zone == z)) for z in range(9)])
    zone_slots = np.where(np.isnan(zone_slots), slots[None], zone_slots)

    slot_now = np.where((zone >= 0)[:, None, None], zone_slots[np.clip(zone, 0, 8)], slots[None])
    deviation = np.linalg.norm(rel - slot_now, axis=-1)
    with np.errstate(all="ignore"):
        error = np.nanmean(deviation, axis=1)
    baseline = float(np.nanmedian(error[organised]))
    with np.errstate(all="ignore"):
        player_median = np.nanmedian(np.where(organised[:, None], deviation, np.nan), axis=0)
        debt = np.nanmean(deviation - player_median[None], axis=1)
    return TeamShape(team_id, players, norm, slots, organised, deviation, error, baseline,
                     player_median, debt, zone_slots, zone)
