"""Build the match review: one HTML file, no server, no internet, for the analyst and the coach."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import numpy as np

from .io import FPS, Match, load_match
from .losses import find_losses
from .runs import HOME_SPEED, SECONDS, loss_runs
from .spots import UsualSpots, usual_spots
from .valuemap import ValueMap

PAGE = Path(__file__).parent / "page"
TYPICAL = Path(__file__).parent / "models" / "typical.json"
BEFORE_S, AFTER_S, STEP = 2.0, 10.0, 2          # replay from -2 s to +10 s, five pictures a second
FORWARD = {"LM", "RM", "LW", "RW", "CF", "LF", "RF"}
ROLE_NAME = {
    "LB": "left back", "RB": "right back", "LWB": "left wing-back", "RWB": "right wing-back",
    "CB": "centre-back", "LCB": "centre-back", "RCB": "centre-back", "DM": "holding midfielder",
    "LDM": "holding midfielder", "RDM": "holding midfielder", "AM": "attacking midfielder",
    "LM": "left winger", "RM": "right winger", "LW": "left winger", "RW": "right winger",
    "CF": "striker", "LF": "striker", "RF": "striker", "SUB": "substitute"}


def _decimetres(xy: np.ndarray) -> list:
    """[x0, y0, x1, y1, ...] in whole decimetres; None where the player or ball is missing."""
    flat = np.round(np.asarray(xy, float).ravel() * 10)
    return [None if np.isnan(v) else int(v) for v in flat]


def _minute(clock: str) -> str:
    return clock.split(".")[0]


def _outcome(match: Match, loss) -> str:
    if loss.goal:
        return "goal"
    if loss.shot:
        return "shot"
    if np.isfinite(loss.won_back_s):
        return f"won back after {loss.won_back_s:.0f} s"
    return "ball out of play" if loss.window_s < AFTER_S else "still defending after 10 s"


def _moment(match: Match, loss, spots: UsualSpots, value_map: ValueMap, squad: dict) -> dict | None:
    runs = loss_runs(match, loss, spots, value_map)
    if runs is None or runs.key is None:
        return None
    f0, sign = int(loss.frame), match.attack_sign(loss.team_id, loss.period)
    first = max(0, f0 - int(BEFORE_S * FPS))
    last = min(len(match.frame) - 1, f0 + int(min(AFTER_S, loss.window_s + 1) * FPS))
    first += (f0 - first) % STEP
    frames = np.arange(first, last + 1, STEP)
    ball = match.ball[frames].astype(float) * sign
    pos = match.pos[frames].astype(float) * sign
    seen = match.seen if match.seen is not None else np.ones(match.pos.shape[:2], bool)
    window = slice(f0, f0 + int(SECONDS * FPS) + 1)

    nine = []
    for q, p in enumerate(spots.players):
        if np.isnan(runs.start[q, 0]) or np.isnan(runs.end[q, 0]):
            continue
        squad.setdefault(int(p), len(squad))
        has_home = np.isfinite(runs.home[q, 0])
        nine.append({
            "p": squad[int(p)], "xy": _decimetres(pos[:, p]),
            "seen": "".join("1" if s else "0" for s in seen[frames, p]),
            "on_camera": round(float(seen[window, p].mean()), 2),
            "pressed": bool(runs.pressed[q]), "priced": bool(runs.priced[q]),
            "offered": round(float(runs.offered[q]), 2) if has_home else None,
            "offered_se": round(float(runs.offered_se[q]), 2) if has_home else None,
            "target": _decimetres(runs.target[q]) if has_home else None,
            "home": _decimetres(runs.home[q]) if has_home else None,
            "home_then": round(float(np.linalg.norm(runs.home[q] - runs.start[q])), 1)
            if has_home else None,
            "home_after": round(float(np.linalg.norm(runs.home[q] - runs.end[q])), 1)
            if has_home else None,
            "metres": round(float(runs.metres[q]), 1), "key": q == runs.key})
    key = next(i for i, r in enumerate(nine) if r["key"])
    them = [int(p) for p in match.outfield(match.opponent(loss.team_id))
            if np.isfinite(pos[:, p, 0]).any()]
    keepers = [int(p) for p in np.flatnonzero(match.player_role == "GK")
               if np.isfinite(pos[:, p, 0]).any()]
    ev = match.events
    on_ball = ev[(ev.event_type == "player_possession") & (ev.team_id != loss.team_id)
                 & (ev.frame_end >= f0) & (ev.frame_start <= last)]
    index = {int(i): n for n, i in enumerate(match.player_ids)}
    lost_by = index[int(loss.player_id)]
    return {
        "clock": _minute(loss.clock), "period": int(loss.period), "third": loss.third,
        "lost_by": {"n": int(match.player_number[lost_by]), "name": str(match.player_name[lost_by])},
        "outcome": _outcome(match, loss), "shot": bool(loss.shot), "goal": bool(loss.goal),
        "danger": None if np.isnan(loss.danger) else round(100 * float(loss.danger), 1),
        "window": round(float(loss.window_s), 1), "t0": int((f0 - first) // STEP),
        "ball": _decimetres(ball), "nine": nine, "key": key,
        "them": [{"n": int(match.player_number[p]), "xy": _decimetres(pos[:, p])} for p in them],
        "keepers": [{"own": bool(match.player_team[p] == loss.team_id),
                     "xy": _decimetres(pos[:, p])} for p in keepers],
        "carries": [[round((int(a) - f0) / FPS, 1), round((int(b) - f0) / FPS, 1),
                     them.index(index[int(i)])]
                    for a, b, i in zip(on_ball.frame_start, on_ball.frame_end, on_ball.player_id)
                    if index.get(int(i)) in them]}


def team_numbers(moments: list[dict], roles: list[str]) -> dict:
    """The few numbers shown at the top, for one team in one match."""
    keys = [m["nine"][m["key"]] for m in moments]
    if not keys:
        return {"losses": 0}
    return {"losses": len(keys),
            "forward": sum(roles[k["p"]] in FORWARD for k in keys),
            "home_then": round(float(np.mean([k["home_then"] for k in keys])), 1),
            "home_after": round(float(np.mean([k["home_after"] for k in keys])), 1),
            "shots": sum(m["shot"] for m in moments), "goals": sum(m["goal"] for m in moments)}


def _pair(moments: list[dict]) -> list[int] | None:
    """Two losses with a similar run on offer (within 1.5% and 5 m) to a man the camera saw: one
    who went, one who did not. None when the match has no such pair."""
    went, stayed = [], []
    for i, m in enumerate(moments):
        k = m["nine"][m["key"]]
        sure = k["offered"] > 2 * (k["offered_se"] or 0) and k["offered"] >= 1.5
        if not sure or k["on_camera"] < 0.5 or k["home_then"] < 6:
            continue
        made = (k["home_then"] - k["home_after"]) / min(k["home_then"], HOME_SPEED * SECONDS)
        (went if made >= 0.4 else stayed if made <= 0.1 else []).append((i, k))
    best = [(abs(a["offered"] - b["offered"]) / 1.5 + abs(a["home_then"] - b["home_then"]) / 5, i, j)
            for i, a in went for j, b in stayed
            if abs(a["offered"] - b["offered"]) <= 1.5
            and abs(a["home_then"] - b["home_then"]) <= 5]
    return list(min(best)[1:]) if best else None


def review_data(match: Match, value_map: ValueMap | None = None) -> dict:
    value_map = value_map or ValueMap.load()
    losses = find_losses(match)
    teams = []
    for t in match.teams:
        spots, squad, moments = usual_spots(match, t), {}, []
        mine = losses[losses.team_id == t]
        for loss in mine[mine.established].itertuples():
            moment = _moment(match, loss, spots, value_map, squad)
            if moment:
                moments.append(moment)
        where = {int(p): q for q, p in enumerate(spots.players)}
        roles = [str(match.player_role[p]) for p in squad]
        teams.append({
            "id": int(t), "name": match.team_name(t), "low": spots.low.round(2).tolist(),
            "high": spots.high.round(2).tolist(),
            "players": [{"n": int(match.player_number[p]), "name": str(match.player_name[p]),
                         "role": roles[i], "position": ROLE_NAME.get(roles[i], roles[i]),
                         "coef": np.nan_to_num(spots.coef[where[p]], nan=0.0).round(4).tolist()
                         if np.isfinite(spots.coef[where[p]]).all() else None}
                        for i, p in enumerate(squad)],
            "all_losses": int(len(mine)), "moments": moments,
            "numbers": team_numbers(moments, roles), "pair": _pair(moments)})
    meta = match.meta
    date = datetime.fromisoformat(meta["date_time"].replace("Z", "+00:00")) \
        if meta.get("date_time") else None
    return {
        "match": {"id": match.match_id, "home": match.team_name(match.home_id),
                  "away": match.team_name(match.away_id),
                  "score": [meta.get("home_team_score"), meta.get("away_team_score")],
                  "date": f"{date.day} {date:%B %Y}" if date else "",
                  "synthetic": bool(meta.get("synthetic", False)),
                  "fitted": match.match_id in (value_map.info or {}).get("matches", [])},
        "seconds": SECONDS, "fps": FPS / STEP,
        "map": {"centres": value_map.centres.tolist(), "width": value_map.width,
                "defend": [float(f"{v:.6g}") for v in value_map.defend],
                "loo": [[float(f"{v:.5g}") for v in row] for row in value_map.defend_loo],
                "density": [float(f"{v:.5g}") for v in value_map.density],
                "min_density": value_map.min_density},
        "typical": json.loads(TYPICAL.read_text(encoding="utf-8")) if TYPICAL.exists() else None,
        "teams": teams}


def render(data: dict) -> str:
    """The page with the data, the script and the style inside it."""
    part = {name: (PAGE / name).read_text(encoding="utf-8")
            for name in ("review.html", "review.css", "engine.js", "review.js")}
    payload = json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    title = f"{data['match']['home']} v {data['match']['away']}: worth the run?"
    return (part["review.html"].replace("{{title}}", title)
            .replace("{{css}}", part["review.css"]).replace("{{engine}}", part["engine.js"])
            .replace("{{script}}", part["review.js"]).replace("{{data}}", payload))


def write_review(match: Match | int, out: str | Path | None = None,
                 value_map: ValueMap | None = None) -> Path:
    match = load_match(match) if not isinstance(match, Match) else match
    path = Path(out or f"review-{match.match_id}.html")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(review_data(match, value_map)), encoding="utf-8")
    return path


def typical_numbers(teams: list[dict]) -> dict:
    """Averages over team-matches, shown next to each team's own numbers."""
    rows = [t["numbers"] for t in teams if t["numbers"]["losses"]]
    n = sum(r["losses"] for r in rows)
    return {"team_matches": len(rows), "matches": len(teams) // 2, "losses": n,
            "forward": round(sum(r["forward"] for r in rows) / n, 3),
            **{k: round(sum(r[k] * r["losses"] for r in rows) / n, 1)
               for k in ("home_then", "home_after")}}
