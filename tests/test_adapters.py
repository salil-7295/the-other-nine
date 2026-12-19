"""Tracking data from kloppy, on a small hand-made match. Needs kloppy, downloads nothing."""

from datetime import timedelta

import numpy as np
import pytest

pytest.importorskip("kloppy")

from kloppy.domain import (
    BallState,
    DatasetFlag,
    Ground,
    Metadata,
    Orientation,
    Period,
    Player,
    PlayerData,
    Point,
    PositionType,
    Provider,
    Team,
    TrackingDataset,
    build_coordinate_system,
)
from kloppy.domain.services.frame_factory import create_frame

from othernine import find_losses
from othernine.adapters import from_kloppy
from othernine.losses import possessions_of, pressers
from othernine.review import review_data, team_numbers

RATE = 25               # frames a second: the ten a second of a Match have to be picked
SECONDS, HALF = 20, 201  # a half lasts 0.0 to 20.0 s: 201 frames of a Match
P = PositionType
# shirt number: position, where he stands all match with his team attacking towards +x
SQUAD = {1: (P.Goalkeeper, (-45, 0)), 2: (P.Defender, (-30, 20)), 3: (P.Defender, (-30, 0)),
         8: (P.CenterAttackingMidfield, (-5, 8.5)), 9: (P.Striker, (20, 0)),
         10: (P.Unknown, (5, -12)), 12: (P.Unknown, None)}
# the ball next to one of them, seen with the Reds attacking towards +x
RED_3, RED_10, BLUE_3, BLUE_10 = (-29, 0), (5, -11), (29, 0), (-5, 11)
LOSS = [(0, RED_3), (3, RED_10), (6, BLUE_10), (16, BLUE_3)]


def make(script, roll=True, stopped=lambda t: False, positions=True):
    """Both halves: the ball is at (x, y) from each of these seconds on, rolling a little.
    script: [(second, (x, y) or None), ...]. The teams change ends at half-time."""
    teams = [Team("R", "Reds", Ground.HOME), Team("B", "Blues", Ground.AWAY)]
    for team in teams:
        team.players = [Player(f"{team.team_id}{n}", team, n, "Player", f"{team.name}-{n}",
                               starting_position=role if positions else None)
                        for n, (role, _) in SQUAD.items()]
    halves = [Period(i, timedelta(0), timedelta(seconds=SECONDS)) for i in (1, 2)]
    frames = []
    for half in halves:
        end = 1 if half.id == 1 else -1
        for k in range(SECONDS * RATE + 1):
            t = k / RATE
            spot = [s for since, s in script if since <= t][-1]
            if spot and roll:
                spot = spot[0] + .3 * np.cos(4 * t), spot[1] + .3 * np.sin(4 * t)
            men = {p: PlayerData(Point(*(end * (1 if team is teams[0] else -1) * c
                                         for c in SQUAD[p.jersey_no][1])))
                   for team in teams for p in team.players if SQUAD[p.jersey_no][1]}
            frames.append(create_frame(
                frame_id=len(frames), timestamp=timedelta(seconds=t), period=half,
                ball_coordinates=Point(end * spot[0], end * spot[1]) if spot else None,
                ball_state=BallState.DEAD if stopped(t) else BallState.ALIVE,
                ball_owning_team=None, players_data=men, other_data={}))
    system = build_coordinate_system(Provider.SKILLCORNER, pitch_length=105, pitch_width=68)
    return TrackingDataset(records=frames, metadata=Metadata(
        teams=teams, periods=halves, pitch_dimensions=system.pitch_dimensions, frame_rate=RATE,
        orientation=Orientation.HOME_AWAY, coordinate_system=system, provider=Provider.SKILLCORNER,
        flags=DatasetFlag.BALL_STATE))


def who(match, name):
    return int(match.player_ids[list(match.player_name).index(f"Player {name}")])


def test_ten_frames_a_second_and_both_halves_attacking_the_same_way():
    m = from_kloppy(make(LOSS))
    assert np.bincount(m.period).tolist() == [0, HALF, HALF]
    keeper = who(m, "Reds-1") - 1, who(m, "Blues-1") - 1
    assert np.allclose(m.pos[:, keeper[0]], [-45, 0]) and np.allclose(m.pos[:, keeper[1]], [45, 0])
    assert np.allclose(m.facing(2, m.pos)[:, keeper[1]], [-45, 0])
    assert np.allclose(m.ball[[10, HALF + 10]], RED_3, atol=.31)              # 1 s into either half


@pytest.mark.parametrize("system", ["tracab", "metrica"])                  # cm; 0 to 1, y downwards
def test_other_units_give_the_same_match(system):
    data = make(LOSS)
    here, there = from_kloppy(data), from_kloppy(data.transform(to_coordinate_system=system))
    assert np.allclose(here.pos, there.pos, atol=.02, equal_nan=True)
    assert np.allclose(here.ball, there.ball, atol=.02)
    assert find_losses(there).frame.tolist() == find_losses(here).frame.tolist()


def test_names_numbers_and_positions():
    m = from_kloppy(make(LOSS))
    assert m.player_name[0] == "Player Reds-1" and m.team_name(2) == "Blues"
    assert m.player_number[:7].tolist() == list(SQUAD)
    assert m.player_role[:7].tolist() == ["GK", "LB", "CB", "AM", "CF", "player", "SUB"]
    unnamed = from_kloppy(make(LOSS, positions=False))
    assert (unnamed.player_role == "GK").tolist() == (unnamed.player_number == 1).tolist()


def test_a_real_loss():
    m = from_kloppy(make(LOSS))
    losses = find_losses(m)
    assert losses.frame.tolist() == [59, HALF + 59]
    assert losses.clock.tolist() == ["00:05.9", "45:05.9"]
    assert (losses.team_id == 1).all() and (losses.player_id == who(m, "Reds-10")).all()
    assert losses.established.all() and (losses.window_s == 10).all()
    assert (possessions_of(m).possession_epv_for_end.isna()).all()         # no chances in tracking


def test_a_throw_in_is_no_loss():
    m = from_kloppy(make([(0, RED_10), (6, (5, -35)), (9, (5, -33.5)), (9.3, BLUE_10)]))
    assert len(find_losses(m)) == 0
    assert possessions_of(m).game_interruption_before.tolist()[1] == "throw_in"


def test_nobody_knows_where_the_ball_is_or_play_is_stopped():
    assert len(find_losses(from_kloppy(make([(0, RED_10), (6, None), (9, BLUE_10)])))) == 0
    assert len(find_losses(from_kloppy(make(LOSS, stopped=lambda t: 6 < t < 8)))) == 0
    assert len(find_losses(from_kloppy(make(LOSS, roll=False)))) == 0      # it lies still: waiting


@pytest.mark.parametrize("seconds", [.3, .8])           # flies past him; he gets a foot to it
def test_a_touch_is_no_loss_for_either_team(seconds):
    m = from_kloppy(make([(0, RED_3), (6, BLUE_10), (6 + seconds, RED_10)]))
    assert len(find_losses(m)) == 0


def test_who_pressed():
    m = from_kloppy(make(LOSS))
    f0 = find_losses(m).frame[0]
    assert pressers(m, 1, f0, f0 + 30) == {who(m, "Reds-8")}               # 2.5 m from the ball


def test_your_own_losses_replace_the_guessing():
    data = make(LOSS)
    blues, second = data.metadata.teams[1], data.metadata.periods[1]
    m = from_kloppy(data, losses=[(second, timedelta(seconds=10), blues), (1, 5, "Reds"),
                                  (1, 12.5, "away")])
    losses = find_losses(m)
    assert losses.frame.tolist() == [50, 125, HALF + 100] and losses.team_id.tolist() == [1, 2, 2]
    assert losses.player_id.tolist() == [who(m, "Reds-10"), who(m, "Blues-10"), who(m, "Blues-10")]
    assert losses.established[0] and losses.won_back_s[0] == 7.6           # as the Blues lose it
    assert len(find_losses(from_kloppy(data, losses=[]))) == 0


@pytest.mark.parametrize("row, text", [((1, 5, "Greens"), "not one of"), ((2, 2705, "R"), "since")])
def test_a_loss_that_cannot_be_placed_is_an_error(row, text):
    with pytest.raises(ValueError, match=text):
        from_kloppy(make(LOSS), losses=[row])


def test_the_review_can_be_built(value_map):
    data = review_data(from_kloppy(make(LOSS), title={"home_team_score": 1, "away_team_score": 0}),
                       value_map)
    assert data["match"]["home"] == "Reds" and data["match"]["score"] == [1, 0]
    assert data["match"]["tracking_only"] == "guessed"                     # the page says so


def test_no_positions_means_no_claim_about_them():
    """Some providers do not say who is a midfielder; the page must not count what nobody knows."""
    moment = {"nine": [dict(p=0, home_then=12.0, home_after=6.0)], "key": 0, "ahead": 1, "level": 1,
              "shot": False, "goal": False}
    assert team_numbers([moment], ["CM"])["upfield"] == 1
    assert team_numbers([moment], ["LB"])["upfield"] == 0
    assert team_numbers([moment], ["player"])["upfield"] is None
    assert team_numbers([moment], ["SUB"])["upfield"] is None


def test_a_pass_cut_out_was_lost_by_the_man_who_played_it():
    m = from_kloppy(make([(0, RED_3), (5, (-15, 3)), (6, BLUE_10)]), losses=[(1, 6.1, "home")])
    assert find_losses(m).player_id.tolist() == [who(m, "Reds-3")]         # Reds-8 was nearer


def test_a_loss_on_the_final_whistle_is_left_out():
    assert len(find_losses(from_kloppy(make(LOSS), losses=[(2, SECONDS, "B")]))) == 0
