"""The value map: geometry, the sums people rely on, and whether learning finds a planted truth."""

import numpy as np
import pytest

from othernine import FIT_MATCHES, Possessions, ValueMap
from othernine.valuemap import context, goal_frame, kernels

rng = np.random.default_rng(1)


def spots(n, p=10):
    return rng.uniform([-50, -33], [50, 33], (n, p, 2))


def test_goal_frame_by_hand():
    ball = np.array([[0.0, 0.0], [-42.5, 0.0]])
    points = np.array([[[-52.5, 0.0], [10.0, 0.0]], [[-52.5, 0.0], [-42.5, 5.0]]])
    out = goal_frame(points, ball)
    assert np.allclose(out[0], [[52.5, 0], [-10, 0]])            # goal side is positive
    assert np.allclose(out[1, 0], [10, 0]) and np.allclose(np.abs(out[1, 1]), [0, 5])


def test_goal_frame_keeps_distances_and_mirrors_left_and_right():
    points, ball = spots(50), spots(50, 1)[:, 0]
    out, flip = goal_frame(points, ball), np.array([1, -1])
    assert np.allclose(np.linalg.norm(out, axis=-1), np.linalg.norm(points - ball[:, None], axis=-1))
    assert np.allclose(out, goal_frame(points * flip, ball * flip))


def test_towards_the_middle_is_positive():
    for y in (-25.0, 25.0):
        ball = np.array([[-10.0, y]])
        inside, outside = np.array([[[-10.0, y * 0.5]]]), np.array([[[-10.0, y * 1.2]]])
        assert goal_frame(inside, ball)[0, 0, 1] > 0 > goal_frame(outside, ball)[0, 0, 1]


def test_shipped_map(value_map):
    assert tuple(value_map.info["matches"]) == FIT_MATCHES
    assert value_map.defend.shape == (132,) and value_map.defend_loo.shape == (10, 132)
    assert 0 < value_map.min_density < 1


def test_a_run_and_its_way_back_cancel(value_map):
    a, b, ball = spots(40), spots(40), spots(40, 1)[:, 0]
    there = value_map.worth(a, b, ball)
    assert np.allclose(there, -value_map.worth(b, a, ball))
    assert np.allclose(value_map.worth(a, a, ball), 0)
    c = spots(40)
    assert np.allclose(there + value_map.worth(b, c, ball), value_map.worth(a, c, ball))


def test_worth_is_the_same_on_the_other_wing(value_map):
    a, b, ball, flip = spots(40), spots(40), spots(40, 1)[:, 0], np.array([1, -1])
    assert np.allclose(value_map.worth(a, b, ball),
                       value_map.worth(a * flip, b * flip, ball * flip))


def test_one_moment_as_plain_numbers(value_map):
    many = value_map.worth(np.array([[[20., 5.]]]), np.array([[[6., 3.]]]), np.array([[10., 12.]]))
    one = value_map.worth([20, 5], [6, 3], ball=[10, 12])
    assert np.ndim(one) == 0 and np.isclose(one, many[0, 0]) and value_map.supported([6, 3], [10, 12])
    assert value_map.worth([[20, 5], [0, 0]], [[6, 3], [0, 0]], [10, 12]).shape == (2,)
    assert value_map.worth_error([20, 5], [6, 3], [10, 12]) > 0


@pytest.mark.parametrize("start, ball", [([1, 2, 3], [0, 0]), ([[1, 2]], [[0, 0]]), ([1, 2], 5)])
def test_wrong_shapes_are_a_clear_error(value_map, start, ball):
    with pytest.raises(ValueError, match="in metres"):
        value_map.worth(start, start, ball)


def test_players_add_up(value_map):
    d, a, ball = spots(30), spots(30), spots(30, 1)[:, 0]
    total, _ = value_map.adjustment(d, a, ball)
    assert np.allclose(total, value_map.value(d, ball).sum(1))
    d[:, 3] = np.nan                                             # a man sent off adds nothing
    assert np.allclose(value_map.adjustment(d, a, ball)[0], np.nansum(value_map.value(d, ball), 1))


def test_error_is_zero_without_a_run(value_map):
    a, b, ball = spots(20), spots(20), spots(20, 1)[:, 0]
    assert np.allclose(value_map.worth_error(a, a, ball), 0)
    assert (value_map.worth_error(a, b, ball) > 0).all()


def test_silent_where_there_were_no_defenders(value_map):
    ball = np.array([[40.0, 0.0]])
    near, far = np.array([[[32.0, 0.0]]]), np.array([[[-50.0, 33.0]]])
    assert value_map.supported(near, ball).all() and not value_map.supported(far, ball).any()
    assert not value_map.supported(np.full((1, 1, 2), np.nan), ball).any()


def test_save_and_load(value_map, tmp_path):
    value_map.save(tmp_path / "map.json")
    again = ValueMap.load(tmp_path / "map.json")
    assert np.allclose(again.defend, value_map.defend) and again.info == value_map.info


def planted(n=5000, noise=0.3, matches=6, strength=0.30):
    """Possessions whose danger follows a rule we know: a man 10 m goal side of the ball lowers
    log danger by 0.30, fading with distance."""
    ball = rng.uniform([-40, -30], [40, 30], (n, 2))
    defend, attack = spots(n), spots(n)
    speed, epv = rng.normal(0, 2, n), rng.uniform(0.01, 0.08, n)
    rel = goal_frame(defend, ball)
    truth = -strength * np.exp(-((rel - np.array([10.0, 0.0])) ** 2).sum(-1) / (2 * 9.0 ** 2))
    log_danger = -2 + 0.3 * ball[:, 0] / 52.5 + 4 * epv + truth.sum(1) + rng.normal(0, noise, n)
    return Possessions(ball, speed, epv, defend, attack, np.exp(log_danger),
                       rng.integers(0, matches, n)), truth


def test_learning_recovers_a_planted_rule():
    data, truth = planted()
    found = ValueMap.fit(data, ridge=300.0)
    guess = found.value(data.defenders, data.ball)
    assert np.corrcoef(guess.ravel(), truth.ravel())[0, 1] > 0.9
    best = found.centres[np.argmin(found.defend)]
    assert np.linalg.norm(best - [10, 0]) <= 8                   # the hot spot is where we put it
    assert len(found.defend_loo) == 6


@pytest.mark.parametrize("strength, low, high", [(0.30, 0.4, 1.0), (0.0, -0.1, 0.1)])
def test_unseen_possessions_show_a_real_rule_and_no_invented_one(strength, low, high):
    data, truth = planted(strength=strength)
    learn, unseen = data.take(np.arange(3000)), data.take(np.arange(3000, 5000))
    found = ValueMap.fit(learn, leave_one_out=False)
    reading = found.adjustment(unseen.defenders, unseen.attackers, unseen.ball)[0]
    left = unseen.log_danger - context(unseen.ball, unseen.ball_speed, unseen.epv) @ found.context_only
    assert low < np.corrcoef(reading, left)[0, 1] < high


def test_rows_without_an_outcome_are_ignored():
    data, _ = planted(800)
    a = ValueMap.fit(data.take(np.arange(600)), leave_one_out=False)
    data.danger[600:] = np.nan
    b = ValueMap.fit(data, leave_one_out=False)
    assert np.allclose(a.defend, b.defend)


def test_context_has_no_players_in_it():
    ball = np.array([[10.0, 5.0], [10.0, -5.0]])
    x = context(ball, np.array([1.0, 1.0]), np.array([0.02, 0.02]))
    assert np.allclose(x[0], x[1]) and np.isfinite(x).all()


def test_absent_players_give_nan_not_numbers():
    k = kernels(np.full((1, 2, 2), np.nan), np.zeros((1, 2)), np.zeros((3, 2)), 8.0)
    assert np.isnan(k).all()


@pytest.mark.parametrize("wrong", ["nope.json"])
def test_missing_map_is_a_clear_error(wrong, tmp_path):
    with pytest.raises(FileNotFoundError):
        ValueMap.load(tmp_path / wrong)
