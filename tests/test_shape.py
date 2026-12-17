"""Tests on hand-built frames: no SkillCorner data needed."""

import numpy as np
import pandas as pd

from othernine.gaps import lane_owner, line_members
from othernine.io import Match
from othernine.shape import ball_zone, normalise, team_shape
from othernine.transitions import _recovery_time

HOME, AWAY = 1, 2


def make_match(n_frames=400, shift_after=None, shift=(0.0, 0.0)):
    """Home: a rigid 4-4-2 shape of 10 outfielders + GK. Away: 11 players far away.

    Home defends in a medium block for the whole match (period 1), attacking +x.
    From frame `shift_after`, home player 0 is displaced by `shift`.
    """
    rng = np.random.default_rng(0)
    home_shape = np.array([[-20, -20], [-20, -7], [-20, 7], [-20, 20],
                           [-5, -20], [-5, -7], [-5, 7], [-5, 20],
                           [10, -5], [10, 5]], dtype=float)
    pos = np.full((n_frames, 22, 2), np.nan, dtype=np.float32)
    drift = np.cumsum(rng.normal(0, 0.05, (n_frames, 2)), axis=0)
    pos[:, :10] = home_shape[None] + drift[:, None]
    pos[:, 10] = (-45.0, 0.0)                      # home GK
    pos[:, 11:22] = (30.0, 0.0)
    if shift_after is not None:
        pos[shift_after:, 0] += np.array(shift, dtype=np.float32)
    roles = ["LB", "LCB", "RCB", "RB", "LM", "LDM", "RDM", "RM", "CF", "CF", "GK"] + ["X"] * 11
    meta = {"home_team": {"id": HOME, "short_name": "H"},
            "away_team": {"id": AWAY, "short_name": "A"},
            "home_team_side": ["left_to_right", "right_to_left"]}
    phases = pd.DataFrame({"team_in_possession_id": [AWAY],
                           "team_out_of_possession_phase_type": ["medium_block"],
                           "frame_start": [0], "frame_end": [n_frames - 1]})
    return Match(
        match_id=0, meta=meta, frame=np.arange(n_frames), period=np.ones(n_frames, int),
        ball=np.zeros((n_frames, 2), np.float32), pos=pos,
        player_ids=np.arange(22) + 100,
        player_team=np.array([HOME] * 11 + [AWAY] * 11),
        player_role=np.array(roles), player_name=np.array([f"p{i}" for i in range(22)]),
        possession=np.array([""] * n_frames), events=pd.DataFrame(), phases=phases)


def test_normalise_flips_second_period():
    m = make_match(10)
    m.period[5:] = 2
    xy = np.ones((10, 2), np.float32)
    out = normalise(m, HOME, xy)
    assert (out[:5] == 1).all() and (out[5:] == -1).all()


def test_ball_zone():
    ball = np.array([[-30, -20], [0, 0], [30, 20], [np.nan, 0]], dtype=float)
    assert ball_zone(ball).tolist() == [0, 4, 8, -1]


def test_rigid_shape_has_near_zero_deviation():
    shape = team_shape(make_match(), HOME)
    assert len(shape.players) == 10
    assert shape.baseline < 0.05
    assert np.nanmax(shape.deviation) < 0.2


def test_displaced_player_deviates_by_the_displacement():
    m = make_match(n_frames=800, shift_after=700, shift=(0.0, 8.0))
    shape = team_shape(m, HOME)
    dev = shape.deviation[750]
    # Player 0 moved 8 m; the centroid moved 0.8 m with him, so he is 7.2 m from where he was.
    # The displaced frames are 1/8 of the organised frames the slot is learned from, so the
    # slot itself moved 7.2 / 8 = 0.9 m: he is 6.3 m off his slot.
    assert abs(dev[0] - 6.3) < 0.3
    assert np.all(dev[1:] < 1.2)


def test_line_members_and_lane_owner():
    shape = team_shape(make_match(), HOME)
    back = line_members(shape, 100, 442, 3, "last")
    assert sorted(back.tolist()) == [0, 1, 2, 3]       # the four deepest slots
    mid = line_members(shape, 100, 442, 3, "second_last")
    assert sorted(mid.tolist()) == [4, 5, 6, 7]
    # A pass from (0, -15) to (-30, -15) crosses the back line near y = -15 + drift: LB's lane.
    owner, cross = lane_owner(shape, 100, back, np.array([0.0, -15.0]), np.array([-30.0, -15.0]))
    assert owner == 0
    assert abs(cross[1] + 15) < 1e-6


def test_recovery_time_requires_a_held_second():
    excess = np.array([3, 2, 0.2, 0.3, 2, 0.1] + [0.1] * 12)
    assert _recovery_time(excess) == 0.5
    assert np.isnan(_recovery_time(np.full(30, 2.0)))
