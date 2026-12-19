"""Build the match review: one HTML file, no server, no internet, for the analyst and the coach."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .io import FPS, Match, load_match
from .losses import find_losses, to_review
from .roles import DEFENDERS, LINE, line_of, name_of
from .runs import HOME_SPEED, SECONDS, loss_runs
from .spots import UsualSpots, usual_spots
from .valuemap import ValueMap

__all__ = ["render", "review_data", "team_numbers", "typical_numbers", "write_review"]
PAGE = Path(__file__).parent / "page"
TYPICAL = Path(__file__).parent / "models" / "typical.json"
BEFORE_S, AFTER_S, LONGEST_S, STEP = 2.0, 10.0, 16.0, 2   # replay: five pictures a second
CAME_M, STAYED_M = 5.0, 1.0      # "came back": 5 m or more closer to home; "did not": under 1 m
FEWEST = 5                       # a loss with fewer players to compare is not shown


def _decimetres(xy: np.ndarray) -> list[int | None]:
    """[x0, y0, x1, y1, ...] in whole decimetres; None where the player or ball is missing."""
    flat = np.round(np.asarray(xy, float).ravel() * 10)
    return [None if np.isnan(v) else int(v) for v in flat]


def _seconds(clock: str) -> float:
    """"46:12.3" -> 2772.3, the match clock in seconds."""
    total = 0.0
    for part in clock.split(":"):
        total = 60 * total + float(part)
    return total


def _clock(clock: str, period: int) -> str:
    """"46:12.3" -> "46:12", or "46:12 (1st)" in first-half stoppage time, so that nobody looks for
    the clip in the wrong half."""
    seconds = int(_seconds(clock))
    stoppage = " (1st)" if period == 1 and seconds >= 45 * 60 else ""
    return f"{seconds // 60:02d}:{seconds % 60:02d}{stoppage}"


def _outcome(loss: Any, events: bool = True) -> str:
    if loss.goal or np.isfinite(loss.shot_s):
        return f"{'Goal' if loss.goal else 'Shot'} after {loss.shot_s:.0f} s"
    if np.isfinite(loss.won_back_s):
        return f"Won back after {loss.won_back_s:.0f} s"
    if loss.window_s < AFTER_S:
        return f"Ball out of play after {loss.window_s:.0f} s"
    return "They kept it for 10 s" + (", no shot" if events else "")


def _moment(match: Match, loss: Any, spots: UsualSpots, value_map: ValueMap,
            squad: dict[int, int]) -> dict[str, Any] | None:
    runs = loss_runs(match, loss, spots, value_map)
    if runs is None or (runs.priced & ~runs.pressed).sum() < FEWEST:
        return None
    f0, sign = int(loss.frame), match.attack_sign(loss.team_id, loss.period)
    first = max(0, f0 - int(BEFORE_S * FPS))
    until = min(LONGEST_S, max(loss.window_s, loss.shot_s if np.isfinite(loss.shot_s) else 0) + 1)
    last = min(len(match.frame) - 1, f0 + int(until * FPS))
    first += (f0 - first) % STEP
    frames = np.arange(first, last + 1, STEP)
    ball = match.ball[frames].astype(float) * sign
    pos = match.pos[frames].astype(float) * sign
    seen = match.seen if match.seen is not None else np.ones(match.pos.shape[:2], bool)
    window = slice(f0, f0 + int(SECONDS * FPS) + 1)
    past, past_after = runs.start[:, 0] - loss.x, runs.end[:, 0] - loss.x    # metres ahead of the ball
    ahead = ~runs.pressed & np.isfinite(past_after) & (past > 0)  # caught on the wrong side of it
    level = ahead & (past_after <= 0)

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
            "ends_seen": bool(seen[f0, p] and seen[f0 + int(SECONDS * FPS), p]),
            "pressed": bool(runs.pressed[q]), "priced": bool(runs.priced[q]),
            "offered": round(float(runs.offered[q]), 2) if has_home else None,
            "offered_se": round(float(runs.offered_se[q]), 2) if has_home else None,
            "target": _decimetres(runs.target[q]) if has_home else None,
            "home": _decimetres(runs.home[q]) if has_home else None,
            "home_then": round(float(np.linalg.norm(runs.home[q] - runs.start[q])), 1)
            if has_home else None,
            "home_after": round(float(np.linalg.norm(runs.home[q] - runs.end[q])), 1)
            if has_home else None,
            "metres": round(float(runs.metres[q]), 1), "key": q == runs.key,
            "past": round(float(past[q]), 1), "ahead": bool(ahead[q]), "level": bool(level[q])})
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
        "clock": _clock(loss.clock, loss.period), "period": int(loss.period), "kind": loss.kind,
        "seconds": round(_seconds(loss.clock), 1), "score": loss.score,
        "third": "attacking" if loss.x > 17.5 else "own" if loss.x < -17.5 else "middle",
        "lost_by": {"n": int(match.player_number[lost_by]), "name": str(match.player_name[lost_by])},
        "outcome": _outcome(loss, not match.meta.get("tracking_only")),
        "shot": bool(np.isfinite(loss.shot_s)), "goal": bool(loss.goal),
        "ahead": int(ahead.sum()), "level": int(level.sum()),
        "danger": None if np.isnan(loss.danger) else round(100 * float(loss.danger), 1),
        "window": round(float(loss.window_s), 1), "t0": int((f0 - first) // STEP),
        "ball": _decimetres(ball), "nine": nine, "key": key,
        "them": [{"n": int(match.player_number[p]), "xy": _decimetres(pos[:, p])} for p in them],
        "keepers": [{"own": bool(match.player_team[p] == loss.team_id),
                     "xy": _decimetres(pos[:, p])} for p in keepers],
        "carries": [[round((int(a) - f0) / FPS, 1), round((int(b) - f0) / FPS, 1),
                     them.index(index[int(i)])]
                    for a, b, i in zip(on_ball.frame_start, on_ball.frame_end, on_ball.player_id,
                                       strict=True)
                    if index.get(int(i)) in them]}


def _closer(k: dict[str, Any]) -> float:
    return float(k["home_then"] - k["home_after"])


def team_numbers(moments: list[dict[str, Any]], roles: list[str]) -> dict[str, Any]:
    """The few numbers shown at the top, for one team in one match."""
    keys = [m["nine"][m["key"]] for m in moments]
    if not keys:
        return {"losses": 0}
    named = all(roles[k["p"]] in LINE for k in keys)     # some data has no positions
    return {"losses": len(keys),
            "upfield": sum(line_of(roles[k["p"]]) not in DEFENDERS for k in keys) if named else None,
            "home_then": round(float(np.mean([k["home_then"] for k in keys])), 1),
            "home_after": round(float(np.mean([k["home_after"] for k in keys])), 1),
            "came": sum(_closer(k) >= CAME_M for k in keys),
            "stayed": sum(_closer(k) < STAYED_M for k in keys),
            "ahead": sum(m["ahead"] for m in moments), "level": sum(m["level"] for m in moments),
            "shots": sum(m["shot"] for m in moments), "goals": sum(m["goal"] for m in moments)}


def _pair(moments: list[dict[str, Any]]) -> list[int] | None:
    """Two losses with a similar run on offer (within 1.5% and 5 m): one man went, one did not.

    The camera must have seen both men, at the loss and three seconds later: these are the two clips
    somebody will show to a player. The same man twice if possible. None if there is no such pair."""
    went: list[tuple[int, dict[str, Any]]] = []
    stayed: list[tuple[int, dict[str, Any]]] = []
    for i, m in enumerate(moments):
        k = m["nine"][m["key"]]
        sure = k["offered"] > 2 * (k["offered_se"] or 0) and k["offered"] >= 2
        if not sure or not k["ends_seen"] or k["on_camera"] < 0.7 or k["home_then"] < 8:
            continue
        made = _closer(k) / min(k["home_then"], HOME_SPEED * SECONDS)
        (went if made >= 0.4 else stayed if made <= 0.12 else []).append((i, k))
    best = [(abs(a["offered"] - b["offered"]) / 1.5 + abs(a["home_then"] - b["home_then"]) / 5
             - 0.8 * (a["p"] == b["p"]) - 0.3 * min(a["offered"], b["offered"], 6)
             - a["on_camera"] - b["on_camera"], i, j)
            for i, a in went for j, b in stayed
            if abs(a["offered"] - b["offered"]) <= 1.5
            and abs(a["home_then"] - b["home_then"]) <= 5]
    return list(min(best)[1:]) if best else None


def review_data(match: Match, value_map: ValueMap | None = None,
                losses: pd.DataFrame | None = None) -> dict[str, Any]:
    """Everything the page shows, as plain lists and numbers."""
    value_map = value_map or ValueMap.load()
    losses = find_losses(match) if losses is None else losses
    teams = []
    for t in match.teams:
        spots, moments = usual_spots(match, t), []
        squad: dict[int, int] = {}              # player of the match -> his place in the page's list
        mine = losses[losses.team_id == t]
        for loss in to_review(mine).itertuples():
            moment = _moment(match, loss, spots, value_map, squad)
            if moment:
                moments.append(moment)
        where = {int(p): q for q, p in enumerate(spots.players)}
        roles = [str(match.player_role[p]) for p in squad]
        teams.append({
            "id": int(t), "name": match.team_name(t), "low": spots.low.round(2).tolist(),
            "high": spots.high.round(2).tolist(),
            "players": [{"n": int(match.player_number[p]), "name": str(match.player_name[p]),
                         "role": roles[i], "position": name_of(roles[i]),
                         "coef": np.nan_to_num(spots.coef[where[p]], nan=0.0).round(4).tolist()
                         if np.isfinite(spots.coef[where[p]]).all() else None}
                        for i, p in enumerate(squad)],
            "all_losses": int(len(mine)), "set_pieces": int(mine.set_piece.sum()),
            "moments": moments,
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
                  "tracking_only": meta.get("tracking_only"),     # losses "guessed" or "your own"
                  "fitted": match.match_id in (value_map.info or {}).get("matches", [])},
        "seconds": SECONDS, "fps": FPS / STEP,
        "map": {"centres": value_map.centres.tolist(), "width": value_map.width,
                "defend": [float(f"{v:.6g}") for v in value_map.defend],
                "loo": [[float(f"{v:.5g}") for v in row] for row in value_map.defend_loo],
                "density": [float(f"{v:.5g}") for v in value_map.density],
                "min_density": value_map.min_density},
        "typical": json.loads(TYPICAL.read_text(encoding="utf-8")) if TYPICAL.exists() else None,
        "teams": teams}


def render(data: dict[str, Any]) -> str:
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
    """Write the review of a match (or of a SkillCorner Open Data match id) to one HTML file."""
    match = load_match(match) if not isinstance(match, Match) else match
    path = Path(out or f"review-{match.match_id}.html")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(review_data(match, value_map)), encoding="utf-8")
    return path


def typical_numbers(teams: list[dict[str, Any]]) -> dict[str, Any]:
    """The same numbers over many matches, shown next to each team's own."""
    rows = [t["numbers"] for t in teams if t["numbers"]["losses"]]
    n = sum(r["losses"] for r in rows)

    def add(k: str) -> float:
        return float(sum(r[k] for r in rows))

    return {"matches": len(teams) // 2, "losses": n,
            **{k: round(add(k) / n, 3) for k in ("upfield", "came", "stayed", "ahead", "shots")},
            "level": round(add("level") / add("ahead"), 3),
            **{k: round(sum(r[k] * r["losses"] for r in rows) / n, 1)
               for k in ("home_then", "home_after")}}
