"""Recompute every number of docs/analysis-plan.md and docs/results.md with the frozen map."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from typing import Any

import numpy as np
import pandas as pd
from numpy.typing import ArrayLike

from .baselines import baseline_reading, load_baselines, men_behind_ball, pitch_control
from .io import FPS, TEST_MATCHES, Match, load_match
from .losses import find_losses, pressers, to_review
from .possessions import MatchPossessions, match_possessions, stack
from .review import review_data, typical_numbers
from .roles import line_of
from .runs import HOME_SPEED, loss_runs
from .spots import UsualSpots, usual_spots
from .valuemap import ValueMap, context, kernels


# -- statistics: one value per match, then a t interval over matches --------------------------
def _t_tail(t: float, df: int) -> float:
    """Two-sided p value of Student's t, by integrating cos(a)^(df-1) after t = sqrt(df) tan(a)."""
    a = np.linspace(0, np.pi / 2, 200_001)
    c = np.cos(a) ** (df - 1)
    area = np.r_[0, np.cumsum((c[1:] + c[:-1]) / 2)]
    return float(1 - np.interp(np.arctan(abs(t) / np.sqrt(df)), a, area) / area[-1])


@lru_cache
def _t_quantile(df: int, p: float = 0.05) -> float:
    low, high = 0.0, 200.0
    for _ in range(60):
        mid = (low + high) / 2
        low, high = (mid, high) if _t_tail(mid, df) > p else (low, mid)
    return (low + high) / 2


def summarise(per_match: ArrayLike, rule: str | None = None) -> dict[str, Any]:
    """Mean, 95% range and p value over matches, and whether the rule written down before holds.

    rule: "+" / "-" = that direction (p < .05 and the sign in at least 8 of 10 matches);
    "none" = whole interval inside +-0.10; ">-.05" = lower end above -0.05."""
    v = np.asarray(per_match, float)
    v = v[np.isfinite(v)]
    n, mean, se = len(v), float(v.mean()), float(v.std(ddof=1) / np.sqrt(len(v)))
    half, p = _t_quantile(n - 1) * se, _t_tail(mean / se, n - 1)
    low, high, above = mean - half, mean + half, int((v > 0).sum())
    passed = {None: None, "+": p < .05 and mean > 0 and above >= .8 * n,
              "-": p < .05 and mean < 0 and above <= .2 * n,
              "none": low > -.10 and high < .10, ">-.05": low > -.05}[rule]
    return {"mean": mean, "low": low, "high": high, "p": p, "positive": above, "matches": n,
            "confirmed": None if passed is None else bool(passed), "per_match": v.round(4).tolist()}


def _residual(v: np.ndarray, design: np.ndarray) -> np.ndarray:
    return v - design @ np.linalg.lstsq(design, v, rcond=None)[0]


# -- one match --------------------------------------------------------------------------------
def _runs_table(match: Match, value_map: ValueMap, losses: pd.DataFrame,
                spots: dict[int, UsualSpots], kind: str) -> pd.DataFrame:
    """One row per priced non-presser and loss: worth of his run home, distance, effort."""
    losses = losses[losses.kind == kind]
    rows = []
    loss: Any
    for loss in losses[losses.established].itertuples():
        r = loss_runs(match, loss, spots[loss.team_id], value_map)
        if r is None:
            continue
        players = spots[loss.team_id].players
        both = np.isfinite(r.start[:, 0]) & np.isfinite(r.end[:, 0]) & np.isfinite(r.home[:, 0])
        free = np.flatnonzero(both & ~r.pressed)
        if len(free) < 6:
            continue
        f0 = int(loss.frame)
        seen = (match.seen[f0:f0 + 3 * FPS + 1][:, players].mean(0) if match.seen is not None
                else np.ones(len(players)))
        home0 = np.linalg.norm(r.home - r.start, axis=1)
        for i in free[r.priced[free]]:
            rows.append((match.match_id, loss.event_id, int(match.player_ids[players[i]]),
                         line_of(match.player_role[players[i]]), r.offered[i],
                         min(home0[i], HOME_SPEED * 3), r.metres[i] / 3,
                         home0[i] - np.linalg.norm(r.home[i] - r.end[i]),
                         r.start[i, 0] - r.end[i, 0], seen[i]))
    return pd.DataFrame(rows, columns=["match", "loss", "player", "role", "offered", "distance",
                                       "speed", "closer", "back", "seen"])


def _men(match: Match, losses: pd.DataFrame) -> np.ndarray:
    """Everybody who does not press, at each reviewed loss: x, y, and where the ball was lost."""
    rows: list[tuple[float, ...]] = []
    loss: Any
    for loss in to_review(losses).itertuples():
        f, sign = int(loss.frame), match.attack_sign(loss.team_id, loss.period)
        who = match.outfield(loss.team_id)
        went = pressers(match, loss.team_id, f, f + 3 * FPS)
        rows += [(*(match.pos[f, p].astype(float) * sign), loss.x, loss.y) for p in who
                 if int(match.player_ids[p]) not in went]
    men = np.array(rows)
    return men[np.isfinite(men).all(1)]


def five_metres_back(value_map: ValueMap, men: np.ndarray) -> dict[str, Any]:
    """What a man's next five metres towards his own goal are worth, by how far ahead of the ball
    he is. Range: the map learned again without each of its matches."""
    start, ball = men[:, :2], men[:, 2:]
    end = start - [5.0, 0.0]
    known = (value_map.supported(start[:, None], ball) & value_map.supported(end[:, None], ball))[:, 0]
    start, end, ball = start[known & (end[:, 0] > -52.5)], end[known & (end[:, 0] > -52.5)], \
        ball[known & (end[:, 0] > -52.5)]
    near_start, near_end = (kernels(p[:, None], ball, value_map.centres, value_map.width)[:, 0]
                            for p in (start, end))
    change, ahead, n = near_start - near_end, start[:, 0] - ball[:, 0], len(value_map.defend_loo)

    def worth(rows: np.ndarray) -> dict[str, Any]:
        move = change[rows].mean(0)
        each = 100 * value_map.defend_loo @ move
        half = _t_quantile(n - 1) * np.sqrt((n - 1) / n * ((each - each.mean()) ** 2).sum())
        mean = float(100 * move @ value_map.defend)
        return {"men": int(rows.sum()), "worth": mean, "low": mean - half, "high": mean + half}

    bins = [(a, (ahead >= a) & (ahead < a + 5)) for a in range(-35, 25, 5)]
    return {"ahead of the ball": worth(ahead > 0),
            "up to 10 m behind it": worth((ahead <= 0) & (ahead > -10)),
            "further back": worth(ahead <= -10),
            "curve": [{"ahead_m": a + 2.5, **worth(k)} for a, k in bins if k.sum() >= 60]}


def _since_the_loss(match: Match, mp: MatchPossessions, value_map: ValueMap) -> pd.DataFrame:
    """For possessions 0.5 to 10 s after a loss: how the non-pressers got where they are, split
    into moving like the others ("block") and the rest ("own"). Used by check S7 only."""
    keep = np.flatnonzero(mp.since_loss <= 10)
    x = context(mp.rows.ball, mp.rows.ball_speed, mp.rows.epv)
    faced = {t: match.facing(t, match.pos) for t in match.teams}
    rows = []
    for i in keep:
        team, f = mp.defending[i], int(mp.frame[i])
        f0 = f - int(round(mp.since_loss[i] * FPS))
        who = mp.who[i][mp.who[i] >= 0]
        went = pressers(match, team, f0, f)
        now, then = faced[team][f][who], faced[team][f0][who]
        path = faced[team][f0:f + 1:2][:, who]
        run = np.nansum(np.linalg.norm(np.diff(path, axis=0), axis=-1), axis=0)
        ball = mp.rows.ball[i:i + 1]
        both = ~np.isnan(then[:, 0])
        nine = both & ~np.array([int(p) in went for p in match.player_ids[who]], bool)
        move = np.where(nine[:, None], now - then, np.nan)
        block = (np.nansum(move, 0) - np.nan_to_num(move)) / max(nine.sum() - 1, 1)
        v_now, v_then, v_block = (value_map.value(p[None], ball)[0] for p in (now, then, then + block))
        s = mp.since_loss[i]
        if s < 0.5 or nine.sum() < 6:
            continue
        behind_now, behind_then = (float((p[nine, 0] < ball[0, 0]).sum()) for p in (now, then))
        rows.append([mp.rows.log_danger[i], *x[i, 1:], s, s * s, v_then[both].sum(),
                     (v_now - v_then)[both & ~nine].sum(), (v_then - v_block)[nine].sum(),
                     (v_block - v_now)[nine].sum(), run[nine].mean(), behind_then,
                     behind_now - behind_then, match.match_id])
    return pd.DataFrame(rows).rename(columns={0: "y"}).dropna()


def _needed_man(mp: MatchPossessions, value_map: ValueMap, spots: dict[int, UsualSpots]
                ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """At the start of every possession: the worth of the run home that is worth most, the map
    value of the other nine, and whether there were enough men to compare (six)."""
    x, home = mp.rows, np.full(mp.rows.defenders.shape, np.nan)
    for i, (team, who) in enumerate(zip(mp.defending, mp.who, strict=True)):
        here = who >= 0
        home[i, here] = spots[team].at(x.ball[i])[0][np.searchsorted(spots[team].players, who[here])]
    way = home - x.defenders
    far = np.maximum(np.linalg.norm(way, axis=-1, keepdims=True), 1e-9)
    end = x.defenders + way * np.minimum(1, HOME_SPEED * 3 / far)
    known = value_map.supported(x.defenders, x.ball) & value_map.supported(end, x.ball)
    worth = np.where(known, value_map.worth(x.defenders, end, x.ball), -np.inf)
    value = np.nan_to_num(value_map.value(x.defenders, x.ball))
    row, man, enough = np.arange(len(x)), worth.argmax(1), known.sum(1) >= 6
    return np.where(enough, worth[row, man], 0), value.sum(1) - value[row, man], enough


def _simple_rules(teams: list[dict[str, Any]]) -> list[list[Any]]:
    """Would a rule without a map name the same man? One row per reviewed loss: the number of men to
    choose from, is the map's man more than one point ahead of the next, and does each rule name him."""
    rows = []
    for m in (m for t in teams for m in t["moments"]):
        men = [r for r in m["nine"] if r["priced"] and not r["pressed"]]
        key, worth = m["nine"][m["key"]], sorted(r["offered"] for r in men)
        ahead = [r for r in men if r["ahead"]] or men
        picks = (max(men, key=lambda r: r["home_then"]), max(men, key=lambda r: r["past"]),
                 max(ahead, key=lambda r: r["home_then"]))
        rows.append([len(men), worth[-1] - worth[-2] > 1, *(p is key for p in picks)])
    return rows


def check_match(match_id: int, value_map: ValueMap | None = None) -> dict[str, Any]:
    """Everything `run_checks` needs from one match. Takes about half a minute."""
    value_map = value_map or ValueMap.load()
    match = load_match(match_id)
    mp, losses = match_possessions(match), find_losses(match)
    spots = {t: usual_spots(match, t) for t in match.teams}
    x, frozen = mp.rows, load_baselines()
    base = context(x.ball, x.ball_speed, x.epv)
    defend, attack = value_map.adjustment(x.defenders, x.attackers, x.ball)
    behind = men_behind_ball(x)
    count = baseline_reading(behind[:, None], frozen["headcount"])
    control = baseline_reading(pitch_control(match, mp), frozen["pitch_control"])
    left = x.log_danger - base @ value_map.context_only
    both = base @ value_map.context_coef + defend + attack
    held = np.column_stack([np.ones(len(x)), x.ball[:, 0], np.abs(x.ball[:, 1]),
                            np.nan_to_num(x.ball_speed), x.epv])

    def both_left(rows: np.ndarray, reading: np.ndarray, *also: np.ndarray
                  ) -> tuple[np.ndarray, np.ndarray]:      # what the things held fixed do not explain
        d = np.column_stack([held, *also])[rows]
        return _residual(reading[rows], d), _residual(left[rows], d)

    def readings(since: np.ndarray) -> dict[str, Any]:
        k = np.isfinite(left) & (since <= 10)

        def link(reading: np.ndarray, *also: np.ndarray) -> float:
            return float(np.corrcoef(*both_left(k, reading, *also))[0, 1])

        whole, head, pitch = link(defend + attack), link(count), link(control)
        return {"P1": whole, "S1": link(defend, attack), "S2": link(defend, behind, behind ** 2),
                "S3": whole - pitch, "S4": whole - head, "headcount": head, "pitch_control": pitch,
                "y": x.log_danger[k], "without": (base @ value_map.context_only)[k], "with": both[k]}

    def one_man() -> dict[str, Any]:
        price, others, enough = _needed_man(mp, value_map, spots)
        k = np.isfinite(left) & enough
        lost = k & (np.fmin(mp.since_loss, mp.since_cut) <= 10)

        def link(rows: np.ndarray, *also: np.ndarray) -> float:
            return float(np.corrcoef(*both_left(rows, price, *also))[0, 1])

        x, y = both_left(k, price, attack, others)
        return {"n": int(k.sum()), "link": link(k, attack, others),
                "after a loss": link(lost, attack, others),
                "men behind fixed": link(k, attack, others, behind, behind ** 2),
                "size": float(100 * (x @ y) / (x @ x)), "price": x, "danger": 100 * y}

    teams = review_data(match, value_map, losses)["teams"]
    return {"match": match_id, "since": _since_the_loss(match, mp, value_map),
            "possessions": mp, "men": _men(match, losses), "one_man": one_man(),
            "moments": len(np.unique((mp.frame - mp.since_loss * FPS)[
                np.isfinite(left) & (mp.since_loss <= 10)].round())),
            "teams": [{"numbers": t["numbers"]} for t in teams], "rules": _simple_rules(teams),
            "feet": {**readings(mp.since_loss), "runs": _runs_table(match, value_map, losses, spots, "feet")},
            "pass": {**readings(mp.since_cut), "runs": _runs_table(match, value_map, losses, spots, "pass")}}


# -- all matches ------------------------------------------------------------------------------
def _effort(runs: pd.DataFrame, effort: str) -> tuple[list[float], list[float]]:
    """Per match: how much the worth and the distance of the run home each explain of a man's
    effort, everything ranked inside its own loss. Returns the two coefficients per match."""
    runs = runs[runs.groupby(["match", "loss"]).player.transform("size") >= 4]
    key = [runs.match, runs.loss]
    ranks = {}
    for c in (effort, "offered", "distance"):
        r = runs[c].groupby(key).rank(pct=True)
        ranks[c] = (r - r.groupby(key).transform("mean")).to_numpy()
    worth, distance = [], []
    for m in runs.match.unique():
        j = (runs.match == m).to_numpy()
        coef = np.linalg.lstsq(np.column_stack([ranks["offered"][j], ranks["distance"][j]]),
                               ranks[effort][j], rcond=None)[0]
        worth.append(coef[0])
        distance.append(coef[1])
    return worth, distance


def _own_run(since: pd.DataFrame) -> list[float]:
    cols = [c for c in since.columns if c not in ("y", since.columns[-1])]
    match, own = since.iloc[:, -1], cols[-4]
    design = np.column_stack([np.ones(len(since)), since[[c for c in cols if c != own]]])
    a, b = _residual(since[own].to_numpy(), design), _residual(since.y.to_numpy(), design)
    return [float(a[match == m] @ b[match == m] / (a[match == m] @ a[match == m]))
            for m in match.unique()]


def _price_against_danger(parts: list[dict[str, Any]], bins: int = 6) -> list[dict[str, float]]:
    """The price of the one man against the danger that followed, in groups of equal size. Both
    without what the ball, the attackers and the other nine explain. Range over the matches."""
    x = np.concatenate([p["one_man"]["price"] for p in parts])
    cuts, out = np.quantile(x, np.linspace(0, 1, bins + 1)[1:-1]), []
    for b in range(bins):
        inside = [np.digitize(p["one_man"]["price"], cuts) == b for p in parts]
        s = summarise([p["one_man"]["danger"][k].mean() for p, k in zip(parts, inside, strict=True)])
        out.append({"price": float(x[np.digitize(x, cuts) == b].mean()),
                    "danger": s["mean"], "low": s["low"], "high": s["high"]})
    return out


def _same_distance(runs: pd.DataFrame, far: float = 12.0) -> dict[str, Any]:
    """Men at least `far` metres from home: how much closer the man whose run is worth most came
    in three seconds, and how much closer the others came."""
    key = runs.index.isin(runs.groupby(["match", "loss"]).offered.idxmax())
    t = runs.assign(key=key)[runs.distance >= far]
    per = t.groupby(["match", "key"]).closer.mean().unstack()
    return {"men": int(t.key.sum()), "other_men": int((~t.key).sum()),
            "closer": float(t[t.key].closer.mean()), "others_closer": float(t[~t.key].closer.mean()),
            "difference": summarise(per[True] - per[False])}


def _rules_against_the_map(parts: list[dict[str, Any]]) -> dict[str, Any]:
    """How often each rule of `_simple_rules` names the map's man, next to picking one by chance."""
    men, clear, *same = np.array([r for p in parts for r in p["rules"]], float).T
    names = ("Farthest from home", "Farthest ahead of the ball",
             "Farthest from home among the men ahead of the ball")
    return {"losses": len(men), "men": float(men.mean()), "by_chance": float((1 / men).mean()),
            "close_calls": float(1 - clear.mean()),
            "same_man": {n: {"all": float(s.mean()), "clear": float(s[clear == 1].mean())}
                         for n, s in zip(names, same, strict=True)}}


def _r2(y: np.ndarray, p: np.ndarray) -> float:
    return float(1 - ((y - p) ** 2).sum() / ((y - y.mean()) ** 2).sum())


def _part(parts: list[dict[str, Any]], kind: str) -> dict[str, Any]:
    """The numbers shared by the plan (balls lost at a player's feet) and the later look at
    passes cut out."""
    def per(k: str) -> list[Any]:
        return [p[kind][k] for p in parts]

    y, without, with_map = (np.concatenate(per(k)) for k in ("y", "without", "with"))
    runs = pd.concat(per("runs"), ignore_index=True)
    size = runs.groupby(["match", "loss"]).player.transform("size")
    return {"per": per, "n": len(y), "runs": runs[size >= 4].reset_index(drop=True),
            "r2": {"ball_and_epv": _r2(y, without), "with_the_map": _r2(y, with_map)}}


def run_checks(matches: Sequence[int] = TEST_MATCHES, jobs: int = 4) -> dict[str, Any]:
    """Every number of docs/results.json, as plain numbers. `jobs` matches at a time, each in its own
    process; with one job everything stays in this one."""
    if jobs > 1:
        with ProcessPoolExecutor(min(jobs, len(matches))) as pool:
            parts = list(pool.map(check_match, matches))
    else:
        parts = [check_match(m) for m in matches]
    plan, later = _part(parts, "feet"), _part(parts, "pass")
    per: Callable[[str], list[Any]] = plan["per"]
    runs: pd.DataFrame = plan["runs"]
    speed, closer = _effort(runs, "speed"), _effort(runs, "closer")
    on_camera = runs[runs.seen >= .8]
    top = runs.loc[runs.groupby(["match", "loss"]).offered.idxmax()]
    rest = runs.drop(top.index)
    speed2, closer2 = _effort(later["runs"], "speed"), _effort(later["runs"], "closer")
    men, second = np.vstack([p["men"] for p in parts]), stack([p["possessions"] for p in parts]).rows

    def share(t: pd.DataFrame) -> dict[str, float]:
        return {str(k): float(v) for k, v in t.role.value_counts(normalize=True).round(3).items()}

    def one(k: str) -> dict[str, Any]:
        return summarise([p["one_man"][k] for p in parts], "+")

    return {
        "matches": list(map(int, matches)), "possessions_after_a_loss": plan["n"],
        "losses_before_them": sum(p["moments"] for p in parts),
        "losses": int(runs.groupby(["match", "loss"]).ngroups), "runs": int(len(runs)),
        "r2": plan["r2"],
        "primary": {
            "P1 the map reads danger on unseen matches": summarise(per("P1"), "+"),
            "P2 speed follows worth (distance fixed)": summarise(speed[0], "none"),
            "P2 speed follows distance (worth fixed)": summarise(speed[1], "+"),
            "P2 getting closer to home follows worth": summarise(closer[0], "none"),
            "P2 getting closer to home follows distance": summarise(closer[1], "+")},
        "secondary": {
            "S1 defenders alone, attackers fixed": summarise(per("S1"), "+"),
            "S2 defenders, men behind the ball fixed": summarise(per("S2"), "+"),
            "S3 map minus pitch control": summarise(per("S3"), "+"),
            "S4 map minus headcount": summarise(per("S4"), ">-.05"),
            "S5 metres back follow worth": summarise(_effort(runs, "back")[0]),
            "S6 on camera: speed follows worth": summarise(_effort(on_camera, "speed")[0]),
            "S6 on camera: closer follows worth": summarise(_effort(on_camera, "closer")[0]),
            "S7 a man's own extra run": summarise(_own_run(pd.concat([p["since"] for p in parts])),
                                                  "-")},
        "later": {
            "possessions": later["n"], "losses": int(later["runs"].groupby(["match", "loss"]).ngroups),
            "r2": later["r2"],
            "P1 the map reads danger": summarise(later["per"]("P1")),
            "S1 defenders alone, attackers fixed": summarise(later["per"]("S1")),
            "S2 defenders, men behind the ball fixed": summarise(later["per"]("S2")),
            "S3 map minus pitch control": summarise(later["per"]("S3")),
            "S4 map minus headcount": summarise(later["per"]("S4")),
            "P2 speed follows worth (distance fixed)": summarise(speed2[0]),
            "P2 speed follows distance (worth fixed)": summarise(speed2[1]),
            "P2 getting closer to home follows worth": summarise(closer2[0]),
            "P2 getting closer to home follows distance": summarise(closer2[1])},
        "one_man": {
            "possessions": sum(p["one_man"]["n"] for p in parts),
            "The worth of one man's run, the other nine fixed": one("link"),
            "The same within 10 s of a loss": one("after a loss"),
            "The same, men behind the ball fixed too": one("men behind fixed"),
            "% more danger for each 1% of worth": one("size"),
            "curve": _price_against_danger(parts)},
        "same_distance": _same_distance(pd.concat([runs, later["runs"]], ignore_index=True)),
        "five_metres_back": {"the map": five_metres_back(ValueMap.load(), men),
                             "a second map, learned on these matches only":
                             five_metres_back(ValueMap.fit(second), men)},
        "simple_rules": _rules_against_the_map(parts),
        "review": typical_numbers([t for p in parts for t in p["teams"]]),
        "key_man": {
            "line": share(top), "line_of_all_runs": share(runs),
            "speed": float(top.speed.mean()), "speed_of_the_others": float(rest.speed.mean()),
            "offered": float(top.offered.mean()),
            "offered_to_the_others": float(rest.offered.mean())}}


def as_text(result: dict[str, Any]) -> str:
    """The result of `run_checks` as the table `othernine check` prints."""
    seen = set(result["matches"]) & set(ValueMap.load().info["matches"])
    lines = [f"{result['possessions_after_a_loss']} possessions and {result['losses']} losses in "
             f"{len(result['matches'])} matches "
             + ("the map was LEARNED on (not a test)" if seen else "the map never saw"), "",
             f"{'':46s} mean of matches [95% range]        sign   verdict"]
    verdict = {None: "reported only", True: "confirmed", False: "NOT confirmed"}

    def row(name: str, v: dict[str, Any]) -> str:
        return (f"  {name:44s} {v['mean']:+.3f} [{v['low']:+.3f}, {v['high']:+.3f}]  "
                f"p={v['p']:.3f}  {v['positive']:2d}/{v['matches']} up  {verdict[v['confirmed']]}")

    for part in ("primary", "secondary"):
        lines += [part, *(row(name, v) for name, v in result[part].items())]
    later = result["later"]
    lines += ["", f"Run later, not in the plan: the same map after a pass was cut out "
              f"({later['possessions']} possessions, {later['losses']} losses)"]
    lines += [row(name, v) for name, v in later.items() if isinstance(v, dict) and "mean" in v]
    one, far = result["one_man"], result["same_distance"]
    lines += ["", f"Run later, not in the plan: the one man whose run home is worth most "
              f"({one['possessions']} possessions)"]
    lines += [row(name, v) for name, v in one.items() if isinstance(v, dict)]
    lines += [f"  Men 12 m or more from home: he came {far['closer']:.1f} m closer in 3 s, the others "
              f"{far['others_closer']:.1f} m",
              "", "Run later, not in the plan: what five metres back are worth (% less danger)"]
    for name, part in result["five_metres_back"].items():
        lines.append(f"  {name}")
        lines += [f"    {where:24s} {v['worth']:+.2f} [{v['low']:+.2f}, {v['high']:+.2f}]   "
                  f"{v['men']} men" for where, v in part.items() if where != "curve"]
    s = result["simple_rules"]
    lines += ["", f"Run later, not in the plan: does a simple rule name the same man? ({s['losses']} losses, "
              f"{s['by_chance']:.0%} by chance; {s['close_calls']:.0%} are close calls)"]
    lines += [f"  {name:52s} {v['all']:.0%}; {v['clear']:.0%} when the map has a clear winner"
              for name, v in s["same_man"].items()]
    r = result["review"]
    lines += ["", f"What happened in {r['losses']} losses (both kinds): the run worth most belonged to "
              f"a midfielder or forward in {r['upfield']:.0%}. He was {r['home_then']} m from home, "
              f"then {r['home_after']} m; {r['came']:.0%} came 5 m or more, {r['stayed']:.0%} stayed. "
              f"Of the {r['ahead']:.1f} men ahead of the ball, {r['level']:.0%} got level in 3 s."]
    return "\n".join(lines)
