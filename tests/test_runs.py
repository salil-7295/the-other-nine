"""Usual spots, losses, possessions and the price of a run, on hand-made and invented frames."""

import numpy as np
import pandas as pd

from othernine import UsualSpots, find_losses, loss_runs, price_runs, usual_spots
from othernine.io import Match
from othernine.losses import pressers
from othernine.possessions import match_possessions, stack
from othernine.runs import HOME_SPEED, SECONDS

rng = np.random.default_rng(2)


def test_usual_spots_learn_a_simple_rule():
    ball = rng.uniform([-40, -30], [40, 30], (4000, 2))
    rule = np.stack([-20 + 0.5 * ball[:, 0], 0.4 * ball[:, 1]], -1)
    position = (rule + rng.normal(0, 1, rule.shape))[:, None]
    spots = UsualSpots.fit(ball, position, step=1)
    inside = np.array([[10.0, 5.0], [-30.0, -20.0]])
    assert np.allclose(spots.at(inside)[:, 0], [[-15, 2], [-35, -8]], atol=0.4)
    assert np.allclose(spots.at([[500.0, 0.0]]), spots.at([[spots.high[0], 0.0]]))   # no guessing


def test_no_usual_spot_without_enough_minutes():
    ball, position = np.zeros((400, 2)), np.zeros((400, 2, 2))
    position[100:, 1] = np.nan                                   # 10 s is not enough
    spots = UsualSpots.fit(ball + rng.normal(0, 5, ball.shape), position)
    assert np.isfinite(spots.coef[0]).all() and np.isnan(spots.coef[1]).all()


def path(start, end, frames=31):
    t = np.linspace(0, 1, frames)[:, None, None]
    return np.asarray(start, float)[None] * (1 - t) + np.asarray(end, float)[None] * t


def test_price_of_runs(value_map):
    ball = np.array([0.0, 0.0])
    start = [[-10, 0], [20, 10], [5, -10], [3, 2]]
    home = np.array([[-10, 0], [-10, 5], [-8, -6], [-5, 0]], float)
    runs = price_runs(value_map, path(start, start), ball, home,
                      pressed=np.array([False, False, False, True]))
    assert abs(runs.offered[0]) < 1e-9                           # already home: nothing to gain
    assert np.allclose(np.linalg.norm(runs.target - runs.start, axis=1).max(),
                       HOME_SPEED * SECONDS)                     # nobody flies home
    assert np.allclose(runs.made, 0) and np.allclose(runs.metres, 0)      # nobody moved
    assert runs.key in (1, 2) and runs.key != 3                  # the presser is never the key man


def test_nobody_to_price(value_map):
    runs = price_runs(value_map, path([[0, 0]], [[0, 0]]), np.zeros(2), np.full((1, 2), np.nan))
    assert runs.key is None


def toy_match(rows):
    """Two teams of two, 30 s, with the given possession and engagement events."""
    base = dict(period=1, duration=2.0, end_type="pass", game_interruption_before=None,
                game_interruption_after=None, lead_to_shot=False, lead_to_goal=False,
                possession_epv_for_start=.02, possession_epv_for_end=.03, third_end="middle_third",
                x_end=0.0, y_end=0.0, time_end="00:10.0", event_type="player_possession")
    events = pd.DataFrame([{**base, "event_id": f"8_{i}", **r} for i, r in enumerate(rows)])
    n = 300
    meta = {"home_team": {"id": 1, "short_name": "A"}, "away_team": {"id": 2, "short_name": "B"},
            "home_team_side": ["left_to_right", "right_to_left"]}
    return Match(0, meta, np.arange(n), np.ones(n, int), np.zeros((n, 2)), np.zeros((n, 4, 2)),
                 np.array([11, 12, 21, 22]), np.array([1, 1, 2, 2]), np.array(["CF", "CB"] * 2),
                 np.array(list("abcd")), np.array([""] * n), events,
                 pd.DataFrame({"team_in_possession_id": []}))


def test_loss_won_back():
    m = toy_match([dict(team_id=1, player_id=11, frame_start=50, frame_end=100,
                        end_type="possession_loss"),
                   dict(team_id=2, player_id=21, frame_start=105, frame_end=130),
                   dict(team_id=1, player_id=12, frame_start=140, frame_end=160)])
    loss = find_losses(m).iloc[0]
    assert loss.frame == 100 and loss.won_back_s == 4.0 and loss.window_s == 4.0
    assert loss.established and abs(loss.danger - .03) < 1e-9


def test_loss_ends_when_the_ball_is_dead():
    m = toy_match([dict(team_id=1, player_id=11, frame_start=50, frame_end=100,
                        end_type="possession_loss"),
                   dict(team_id=2, player_id=21, frame_start=105, frame_end=109, duration=.4,
                        end_type="possession_loss"),
                   dict(team_id=1, player_id=12, frame_start=150, frame_end=170,
                        game_interruption_before="throw_in_for")])
    losses = find_losses(m)
    assert losses.iloc[0].window_s == 5.0 and np.isnan(losses.iloc[0].won_back_s)
    assert not losses.iloc[0].established                        # a loose ball, not a real loss


def test_a_pass_cut_out_is_a_loss_from_the_moment_the_opponent_has_it():
    m = toy_match([dict(team_id=1, player_id=11, frame_start=50, frame_end=70,
                        pass_outcome="unsuccessful"),
                   dict(team_id=2, player_id=21, frame_start=88, frame_end=120, time_start="00:08.8"),
                   dict(team_id=2, player_id=22, frame_start=130, frame_end=150,
                        pass_outcome="successful")])
    m.ball[88] = [20, 5]
    losses = find_losses(m)
    assert len(losses) == 1 and losses.kind[0] == "pass" and losses.player_id[0] == 11
    assert losses.frame[0] == 88 and losses.clock[0] == "00:08.8"
    assert (losses.x[0], losses.y[0]) == (20, 5)                 # where the opponent took it


def test_a_pass_astray_that_a_team_mate_wins_back_is_no_loss():
    m = toy_match([dict(team_id=1, player_id=11, frame_start=50, frame_end=70,
                        pass_outcome="unsuccessful"),
                   dict(team_id=1, player_id=12, frame_start=88, frame_end=120)])
    assert len(find_losses(m)) == 0


def test_a_shot_belongs_to_one_loss_only():
    m = toy_match([dict(team_id=1, player_id=11, frame_start=10, frame_end=20,
                        end_type="possession_loss"),
                   dict(team_id=2, player_id=21, frame_start=25, frame_end=60, lead_to_shot=True),
                   dict(team_id=1, player_id=12, frame_start=70, frame_end=90,
                        end_type="possession_loss"),
                   dict(team_id=2, player_id=22, frame_start=95, frame_end=170, end_type="shot",
                        lead_to_goal=True)])
    first, second = find_losses(m).itertuples()
    assert np.isnan(first.shot_s) and not first.goal             # they had won the ball back
    assert second.shot_s == 8.0 and second.goal


def test_a_loss_out_of_play_is_no_loss():
    m = toy_match([dict(team_id=1, player_id=11, frame_start=50, frame_end=100,
                        end_type="possession_loss", game_interruption_after="throw_in_against")])
    assert len(find_losses(m)) == 0


def test_pressers_only_counts_this_team_and_window():
    press = dict(event_type="on_ball_engagement")
    m = toy_match([dict(team_id=1, player_id=11, frame_start=105, frame_end=120, **press),
                   dict(team_id=1, player_id=12, frame_start=200, frame_end=220, **press),
                   dict(team_id=2, player_id=21, frame_start=105, frame_end=120, **press)])
    assert pressers(m, 1, 100, 130) == {11}


def test_facing_turns_the_second_half_around():
    m = toy_match([])
    m.period[150:] = 2
    out = m.facing(1, np.ones((300, 2)))
    assert (out[:150] == 1).all() and (out[150:] == -1).all()
    assert (m.facing(2, np.ones((300, 2))) == -out).all()


def test_possessions_after_a_loss(match):
    mp = match_possessions(match)
    soon = mp.since_loss[np.isfinite(mp.since_loss)]
    assert len(mp.rows) > 100 and (soon >= 0).all()
    assert mp.rows.defenders.shape[1:] == (10, 2) and (mp.rows.danger >= 0).all()
    assert len(stack([mp, mp]).rows) == 2 * len(mp.rows)


def test_invented_match_end_to_end(match, value_map):
    losses = find_losses(match)
    spots = {t: usual_spots(match, t) for t in match.teams}
    priced = [loss_runs(match, r, spots[r.team_id], value_map)
              for r in losses[losses.established].itertuples()]
    done = [p for p in priced if p is not None]
    assert len(done) > 10
    for p in done:
        assert p.key is None or (p.priced[p.key] and not p.pressed[p.key])
        assert (p.metres[np.isfinite(p.start[:, 0])] >= 0).all()
