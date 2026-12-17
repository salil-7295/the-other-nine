"""Every number in the README, computed from the pipeline tables.

Uncertainty is a bootstrap over matches (the unit that is independent), 2,000 resamples, fixed
seed. Rank correlations are Spearman's (Pearson on ranks).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

SEED = 2026
N_BOOT = 2000
MIN_PLAYER_ROWS = 30
TERCILES = ("tight", "middle", "loose")


def _spearman(a: pd.Series, b: pd.Series) -> float:
    return float(a.rank().corr(b.rank()))


def _match_bootstrap(df: pd.DataFrame, stat, n: int = N_BOOT, seed: int = SEED):
    rng = np.random.default_rng(seed)
    groups = {m: g for m, g in df.groupby("match_id")}
    ids = np.array(list(groups))
    values = []
    for _ in range(n):
        sample = pd.concat([groups[m] for m in rng.choice(ids, len(ids))], ignore_index=True)
        values.append(stat(sample))
    lo, hi = np.nanpercentile(values, [2.5, 97.5])
    return [round(float(lo), 3), round(float(hi), 3)]


def _key(df: pd.DataFrame) -> pd.Series:
    return df.match_id.astype(str) + "_" + df.event_id.astype(str)


PRIMARY = "ball_progress_3_8s_m"     # ground conceded from 3 s to 8 s (pre-registered)
SECONDARY = "ball_progress_5s_m"     # ground conceded from 0 s to 5 s (overlaps the predictor)


def with_terciles(losses: pd.DataFrame, outcome: str = PRIMARY) -> pd.DataFrame:
    """Established losses whose window covers the outcome, with a shape-debt tercile per third."""
    d = losses[losses.established & losses[outcome].notna()
               & losses.shape_excess_3s.notna()].copy()
    d["outcome"] = d[outcome]
    d["tercile"] = d.groupby("third").shape_excess_3s.transform(
        lambda s: pd.qcut(s, 3, labels=TERCILES))
    return d


def _loose_minus_tight(d: pd.DataFrame) -> float:
    m = d.groupby("tercile", observed=True).outcome.mean()
    return float(m.get("loose", np.nan) - m.get("tight", np.nan))


def _design(d: pd.DataFrame, with_debt: bool) -> np.ndarray:
    cols = [np.ones(len(d)), d.x.to_numpy(), d.x.to_numpy() ** 2,
            (d.third == "attacking_third").to_numpy(float),
            (d.third == "middle_third").to_numpy(float),
            d.behind_ball.to_numpy(float), d.n_pressers_5s.to_numpy(float)]
    if with_debt:
        cols.append(d.shape_excess_3s.to_numpy())
    return np.column_stack(cols)


def leave_one_match_out(d: pd.DataFrame) -> dict:
    """Outcome: context only vs context + shape debt, predicted on held-out matches."""
    d = d.dropna(subset=["x", "behind_ball", "n_pressers_5s"]).reset_index(drop=True)
    y = d.outcome.to_numpy()
    pred = {False: np.zeros(len(d)), True: np.zeros(len(d))}
    for m in d.match_id.unique():
        test = (d.match_id == m).to_numpy()
        for w in pred:
            X = _design(d, w)
            beta = np.linalg.lstsq(X[~test], y[~test], rcond=None)[0]
            pred[w][test] = X[test] @ beta
    err = {w: (y - p) ** 2 for w, p in pred.items()}
    tot = ((y - y.mean()) ** 2)

    def gain(idx):
        return (err[False][idx].sum() - err[True][idx].sum()) / (
            ((y[idx] - y[idx].mean()) ** 2).sum())

    rng = np.random.default_rng(SEED)
    rows = {m: np.flatnonzero(d.match_id.to_numpy() == m) for m in d.match_id.unique()}
    ids = np.array(list(rows))
    gains = [gain(np.concatenate([rows[m] for m in rng.choice(ids, len(ids))]))
             for _ in range(N_BOOT)]
    beta = np.linalg.lstsq(_design(d, True), y, rcond=None)[0]
    return {
        "n": int(len(d)),
        "r2_context": round(float(1 - err[False].sum() / tot.sum()), 3),
        "r2_context_plus_debt": round(float(1 - err[True].sum() / tot.sum()), 3),
        "r2_gain": round(float((err[False].sum() - err[True].sum()) / tot.sum()), 3),
        "r2_gain_ci": [round(float(v), 3) for v in np.percentile(gains, [2.5, 97.5])],
        "metres_per_metre_of_debt": round(float(beta[-1]), 2),
    }


def summarise(losses: pd.DataFrame, curves: np.ndarray, defenders: pd.DataFrame,
              breaks: pd.DataFrame) -> dict:
    est = losses[losses.established]
    est_curves = curves[losses.established.to_numpy()]
    contrasts = {}
    for outcome in (PRIMARY, SECONDARY):
        d = with_terciles(losses, outcome)
        by_third = {}
        for third, g in [("all", d)] + list(d.groupby("third")):
            means = g.groupby("tercile", observed=True).outcome.mean()
            by_third[third] = {
                "n": int(len(g)),
                **{t: round(float(means[t]), 1) for t in TERCILES},
                "loose_minus_tight_m": round(_loose_minus_tight(g), 1),
                "ci": _match_bootstrap(g, _loose_minus_tight),
            }
        contrasts[outcome] = {"by_third": by_third,
                              "leave_one_match_out": leave_one_match_out(d)}

    behind = {third: {"n": int(len(g)),
                      "rho": round(_spearman(g.behind_ball, g.epv_conceded_max), 2)}
              for third, g in est.groupby("third")}

    # Reliability.
    de = defenders[_key(defenders).isin(set(_key(est)))].copy()
    de = de.sort_values(["player_id", "match_id", "event_id"])
    de["half"] = de.groupby("player_id").cumcount() % 2
    counts = de.groupby("player_id").size()

    def split_half(col, agg):
        g = de.dropna(subset=[col]).groupby(["player_id", "half"])[col].agg(agg).unstack()
        g = g[counts.reindex(g.index) >= MIN_PLAYER_ROWS].dropna()
        return {"players": int(len(g)), "rho": round(_spearman(g[0], g[1]), 2)}

    de["match_half"] = de.match_id.rank(method="dense") % 2
    team_half = de.groupby(["team", "match_half"]).excess_3s.mean().unstack().dropna()

    roles = (de.groupby("role")
             .agg(n=("excess_3s", "size"), excess_0s=("excess_0s", "median"),
                  excess_3s=("excess_3s", "median"))
             .query("n >= 100").sort_values("excess_3s").round(2))

    players = (de.groupby(["player_id", "player", "team", "role"])
               .agg(n=("excess_3s", "size"), excess_3s=("excess_3s", "mean"))
               .reset_index().query(f"n >= {MIN_PLAYER_ROWS}")
               .sort_values("excess_3s", ascending=False).round(2))

    # Attribution test.
    attribution = {}
    for kind, g in breaks.groupby("kind"):
        attribution[kind] = {
            "n": int(len(g)),
            "owner_most_out_of_slot": round(float((g.owner_rank == 1).mean()), 3),
            "chance": round(float((1 / g.line_size).mean()), 3),
        }
    real = breaks[breaks.kind == "real"]
    attribution["real"]["excess_ci"] = _match_bootstrap(
        real, lambda s: (s.owner_rank == 1).mean() - (1 / s.line_size).mean())
    attribution["owner_rel_dev_by_outcome"] = (
        real.groupby(real.pass_outcome.eq("successful")).owner_rel_dev.mean()
        .rename({True: "successful", False: "unsuccessful"}).round(3).to_dict())

    return {
        "counts": {
            "matches": int(losses.match_id.nunique()),
            "open_play_losses": int(len(losses)),
            "established_losses": int(len(est)),
            "losses_lasting_8s": contrasts[PRIMARY]["by_third"]["all"]["n"],
            "defender_loss_rows": int(len(de)),
            "line_breaks": int(len(real)),
        },
        "team_debt_curve_m": [round(float(v), 2)
                              for v in np.nanmean(est_curves, axis=0)[::10]],
        "ground_conceded_3_8s": contrasts[PRIMARY],
        "ground_conceded_0_5s": contrasts[SECONDARY],
        "behind_ball_vs_epv": behind,
        "reliability": {
            "team_split_by_match_rho": round(_spearman(team_half[0], team_half[1]), 2),
            "teams": int(len(team_half)),
            "player_excess_3s": split_half("excess_3s", "mean"),
            "player_recovery_s": split_half("recovery_s", "median"),
        },
        "roles": roles.reset_index().to_dict(orient="records"),
        "player_review_list_top10": players.head(10).to_dict(orient="records"),
        "attribution": attribution,
    }
