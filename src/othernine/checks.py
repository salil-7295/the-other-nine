"""Recompute every number of docs/analysis-plan.md on the ten test matches with the frozen map."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from functools import partial

import numpy as np
import pandas as pd

from .baselines import baseline_reading, load_baselines, men_behind_ball, pitch_control
from .io import FPS, TEST_MATCHES, load_match
from .losses import find_losses, pressers
from .possessions import match_possessions
from .runs import HOME_SPEED, loss_runs
from .spots import usual_spots
from .valuemap import ValueMap, context

ROLE = {**dict.fromkeys(("CB", "LCB", "RCB"), "centre-back"),
        **dict.fromkeys(("LB", "RB", "LWB", "RWB"), "full-back"),
        **dict.fromkeys(("DM", "LDM", "RDM"), "holding midfielder"), "AM": "attacking midfielder",
        **dict.fromkeys(("LM", "RM", "LW", "RW"), "winger"),
        **dict.fromkeys(("CF", "LF", "RF"), "striker")}


# -- statistics: one value per match, then a t interval over matches --------------------------
def _t_tail(t: float, df: int) -> float:
    """Two-sided p value of Student's t, by integrating cos(a)^(df-1) after t = sqrt(df) tan(a)."""
    a = np.linspace(0, np.pi / 2, 200_001)
    c = np.cos(a) ** (df - 1)
    area = np.r_[0, np.cumsum((c[1:] + c[:-1]) / 2)]
    return float(1 - np.interp(np.arctan(abs(t) / np.sqrt(df)), a, area) / area[-1])


def _t_quantile(df: int, p: float = 0.05) -> float:
    low, high = 0.0, 200.0
    for _ in range(60):
        mid = (low + high) / 2
        low, high = (mid, high) if _t_tail(mid, df) > p else (low, mid)
    return (low + high) / 2


def summarise(per_match, rule: str | None = None) -> dict:
    """rule: "+" / "-" = that direction (p < .05 and the sign in at least 8 of 10 matches);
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


def _residual(v, design):
    return v - design @ np.linalg.lstsq(design, v, rcond=None)[0]


# -- one match --------------------------------------------------------------------------------
def _runs_table(match, value_map) -> pd.DataFrame:
    """One row per priced non-presser and loss: worth of his run home, distance, effort."""
    losses = find_losses(match)
    spots = {t: usual_spots(match, t) for t in match.teams}
    rows = []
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
                         ROLE.get(match.player_role[players[i]], "other"), r.offered[i], r.made[i],
                         r.own[i], min(home0[i], HOME_SPEED * 3), r.metres[i] / 3,
                         home0[i] - np.linalg.norm(r.home[i] - r.end[i]),
                         r.start[i, 0] - r.end[i, 0], seen[i]))
    return pd.DataFrame(rows, columns=["match", "loss", "player", "role", "offered", "made", "own",
                                       "distance", "speed", "closer", "back", "seen"])


def _since_the_loss(match, mp, value_map) -> pd.DataFrame:
    """For possessions 0.5 to 10 s after a loss: how the non-pressers got where they are, split
    into moving like the others ("block") and the rest ("own"). Used by check S7 only."""
    keep = np.flatnonzero(mp.since_loss <= 10)
    x = context(mp.rows.ball, mp.rows.ball_speed, mp.rows.epv)
    faced = {t: match.facing(t, match.pos) for t in match.teams}
    rows = []
    for i in keep:
        team, f = mp.defending[i], int(mp.frame[i])
        f0 = f - int(round(mp.since_loss[i] * FPS))
        who = match.outfield(team)
        who = who[~np.isnan(faced[team][f][who, 0])][:10]
        went = pressers(match, team, f0, f)
        now, then = faced[team][f][who], faced[team][f0][who]
        path = faced[team][f0:f + 1:2][:, who]
        run = np.nansum(np.linalg.norm(np.diff(path, axis=0), axis=-1), axis=0)
        ball = mp.rows.ball[i:i + 1]
        g = lambda p: value_map.value(p[None], ball)[0]
        both = ~np.isnan(then[:, 0])
        nine = both & ~np.array([int(p) in went for p in match.player_ids[who]], bool)
        move = np.where(nine[:, None], now - then, np.nan)
        block = (np.nansum(move, 0) - np.nan_to_num(move)) / max(nine.sum() - 1, 1)
        v_now, v_then, v_block = g(now), g(then), g(then + block)
        s = mp.since_loss[i]
        if s < 0.5 or nine.sum() < 6:
            continue
        behind = lambda p: float((p[nine, 0] < ball[0, 0]).sum())
        rows.append([mp.rows.log_danger[i], *x[i, 1:], s, s * s, v_then[both].sum(),
                     (v_now - v_then)[both & ~nine].sum(), (v_then - v_block)[nine].sum(),
                     (v_block - v_now)[nine].sum(), run[nine].mean(), behind(then),
                     behind(now) - behind(then), match.match_id])
    return pd.DataFrame(rows).rename(columns={0: "y"}).dropna()


def check_match(match_id: int, value_map: ValueMap | None = None) -> dict:
    value_map = value_map or ValueMap.load()
    match = load_match(match_id)
    mp = match_possessions(match)
    x, frozen = mp.rows, load_baselines()
    base = context(x.ball, x.ball_speed, x.epv)
    defend, attack = value_map.adjustment(x.defenders, x.attackers, x.ball)
    behind = men_behind_ball(x)
    count = baseline_reading(behind[:, None], frozen["headcount"])
    control = baseline_reading(pitch_control(match, mp), frozen["pitch_control"])
    left = x.log_danger - base @ value_map.context_only
    k = np.isfinite(left) & (mp.since_loss <= 10)
    held = np.column_stack([np.ones(len(x)), x.ball[:, 0], np.abs(x.ball[:, 1]),
                            np.nan_to_num(x.ball_speed), x.epv])

    def link(reading, *also):
        design = np.column_stack([held, *also])[k]
        return float(np.corrcoef(_residual(reading[k], design), _residual(left[k], design))[0, 1])

    whole, head, control = link(defend + attack), link(count), link(control)
    both = base @ value_map.context_coef + defend + attack
    return {
        "match": match_id, "runs": _runs_table(match, value_map),
        "since": _since_the_loss(match, mp, value_map),
        "y": x.log_danger[k], "without": (base @ value_map.context_only)[k], "with": both[k],
        "P1": whole, "S1": link(defend, attack), "S2": link(defend, behind, behind ** 2),
        "S3": whole - control, "S4": whole - head, "headcount": head, "pitch_control": control}


# -- all matches ------------------------------------------------------------------------------
def _effort(runs: pd.DataFrame, effort: str) -> tuple[list, list]:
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


def _own_run(since: pd.DataFrame) -> list:
    cols = [c for c in since.columns if c not in ("y", since.columns[-1])]
    match, own = since.iloc[:, -1], cols[-4]
    design = np.column_stack([np.ones(len(since)), since[[c for c in cols if c != own]]])
    a, b = _residual(since[own].to_numpy(), design), _residual(since.y.to_numpy(), design)
    return [float(a[match == m] @ b[match == m] / (a[match == m] @ a[match == m]))
            for m in match.unique()]


def run_checks(matches=TEST_MATCHES, jobs: int = 4) -> dict:
    with ProcessPoolExecutor(min(jobs, len(matches))) as pool:
        parts = list(pool.map(partial(check_match), matches))
    per = lambda k: [p[k] for p in parts]
    y, a, b = (np.concatenate(per(k)) for k in ("y", "without", "with"))
    r2 = lambda p: float(1 - ((y - p) ** 2).sum() / ((y - y.mean()) ** 2).sum())
    runs = pd.concat(per("runs"), ignore_index=True)
    size = runs.groupby(["match", "loss"]).player.transform("size")
    runs = runs[size >= 4].reset_index(drop=True)
    speed, closer = _effort(runs, "speed"), _effort(runs, "closer")
    on_camera = runs[runs.seen >= .8]
    top = runs.loc[runs.groupby(["match", "loss"]).offered.idxmax()]
    rest = runs.drop(top.index)
    fastest = runs.loc[runs.groupby(["match", "loss"]).speed.idxmax()]
    share = lambda t: t.role.value_counts(normalize=True).round(3).to_dict()
    return {
        "matches": list(map(int, matches)), "possessions_after_a_loss": int(len(y)),
        "losses": int(runs.groupby(["match", "loss"]).ngroups), "runs": int(len(runs)),
        "r2": {"ball_and_epv": r2(a), "with_the_map": r2(b)},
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
            "S7 a man's own extra run": summarise(_own_run(pd.concat(per("since"))), "-")},
        "key_man": {
            "role": share(top), "role_of_all_runs": share(runs),
            "speed": float(top.speed.mean()), "speed_of_the_others": float(rest.speed.mean()),
            "offered": float(top.offered.mean()), "offered_to_the_others": float(rest.offered.mean()),
            "share_made": float(top.made.sum() / top.offered.sum()),
            "is_fastest": float((top.player.to_numpy() == fastest.player.to_numpy()).mean())}}


def as_text(result: dict) -> str:
    lines = [f"{result['possessions_after_a_loss']} possessions and {result['losses']} losses in "
             f"{len(result['matches'])} matches the map never saw", "",
             f"{'':46s} mean of matches [95% range]        sign   verdict"]
    for part in ("primary", "secondary"):
        lines.append(part)
        for name, v in result[part].items():
            verdict = {None: "reported only", True: "confirmed", False: "NOT confirmed"}
            lines.append(f"  {name:44s} {v['mean']:+.3f} [{v['low']:+.3f}, {v['high']:+.3f}]  "
                         f"p={v['p']:.3f}  {v['positive']:2d}/{v['matches']} up  "
                         f"{verdict[v['confirmed']]}")
    k = result["key_man"]
    forward = k["role"].get("winger", 0) + k["role"].get("striker", 0)
    lines += ["", f"The run worth most belongs to a winger or striker in {forward:.0%} of losses. "
              f"He runs at {k['speed']:.2f} m/s, the others at {k['speed_of_the_others']:.2f}."]
    return "\n".join(lines)
