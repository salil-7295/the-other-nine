"""Load one SkillCorner Open Data match into numpy arrays.

The tracking file is JSON lines at 10 frames a second. Parsing it takes a few seconds, so the
arrays are cached as a compressed .npz next to the outputs. The cache is a pure function of the
source file: delete it to rebuild.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

FPS = 10
DEFAULT_DATA_DIR = Path(os.environ.get("OTHERNINE_DATA", "data/opendata/data"))
DEFAULT_CACHE_DIR = Path(os.environ.get("OTHERNINE_CACHE", "outputs/cache"))


@dataclass
class Match:
    """Tracking, events and metadata of one match.

    pos[f, p] is the (x, y) of player p at frame index f in metres, centre of the pitch at
    (0, 0), NaN when the player is not on the pitch. frame[f] is the SkillCorner frame number,
    so frame index f and SkillCorner frame frame[f] are the same thing when frame[0] == 0.
    """

    match_id: int
    meta: dict
    frame: np.ndarray          # (F,) int
    period: np.ndarray         # (F,) int, 0 when not in a period
    ball: np.ndarray           # (F, 2)
    pos: np.ndarray            # (F, P, 2)
    player_ids: np.ndarray     # (P,) int
    player_team: np.ndarray    # (P,) int team id
    player_role: np.ndarray    # (P,) str acronym, e.g. GK, LCB, CF
    player_name: np.ndarray    # (P,) str
    possession: np.ndarray     # (F,) str: "home", "away" or ""
    events: pd.DataFrame
    phases: pd.DataFrame

    @property
    def home_id(self) -> int:
        return int(self.meta["home_team"]["id"])

    @property
    def away_id(self) -> int:
        return int(self.meta["away_team"]["id"])

    def team_name(self, team_id: int) -> str:
        for side in ("home_team", "away_team"):
            if int(self.meta[side]["id"]) == int(team_id):
                return self.meta[side]["short_name"]
        raise KeyError(team_id)

    def attack_sign(self, team_id: int, period: int) -> int:
        """+1 if the team attacks towards +x in this period, -1 otherwise."""
        home_side = self.meta["home_team_side"][int(period) - 1]
        home_sign = 1 if home_side == "left_to_right" else -1
        return home_sign if int(team_id) == self.home_id else -home_sign

    def team_players(self, team_id: int, outfield: bool = True) -> np.ndarray:
        mask = self.player_team == int(team_id)
        if outfield:
            mask &= self.player_role != "GK"
        return np.flatnonzero(mask)


def list_matches(data_dir: Path = DEFAULT_DATA_DIR) -> list[int]:
    return sorted(int(p.name) for p in (Path(data_dir) / "matches").iterdir() if p.name.isdigit())


def _parse_tracking(path: Path, player_index: dict[int, int]):
    frames, periods, balls, possessions, rows = [], [], [], [], []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            frames.append(r["frame"])
            periods.append(r["period"] or 0)
            b = r["ball_data"]
            balls.append((b["x"] if b["x"] is not None else np.nan,
                          b["y"] if b["y"] is not None else np.nan))
            possessions.append(r["possession"]["group"] or "")
            rows.append([(player_index[p["player_id"]], p["x"], p["y"])
                         for p in r["player_data"] if p["player_id"] in player_index])
    n_frames, n_players = len(frames), len(player_index)
    pos = np.full((n_frames, n_players, 2), np.nan, dtype=np.float32)
    for f, row in enumerate(rows):
        for p, x, y in row:
            pos[f, p] = (x, y)
    return (np.asarray(frames), np.asarray(periods), np.asarray(balls, dtype=np.float32), pos,
            np.asarray([{"home team": "home", "away team": "away"}.get(g, g) for g in possessions]))


def load_match(match_id: int, data_dir: Path = DEFAULT_DATA_DIR,
               cache_dir: Path | None = DEFAULT_CACHE_DIR) -> Match:
    folder = Path(data_dir) / "matches" / str(match_id)
    meta = json.load(open(folder / f"{match_id}_match.json", encoding="utf-8"))
    players = meta["players"]
    player_ids = np.array([p["id"] for p in players])
    index = {int(pid): i for i, pid in enumerate(player_ids)}

    cache = Path(cache_dir) / f"{match_id}.npz" if cache_dir else None
    if cache and cache.exists():
        z = np.load(cache)
        frame, period, ball, pos, possession = (z["frame"], z["period"], z["ball"], z["pos"],
                                                z["possession"])
    else:
        frame, period, ball, pos, possession = _parse_tracking(
            folder / f"{match_id}_tracking_extrapolated.jsonl", index)
        if cache:
            cache.parent.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(cache, frame=frame, period=period, ball=ball, pos=pos,
                                possession=possession)
    if not np.array_equal(frame, np.arange(len(frame))):
        raise ValueError(f"match {match_id}: tracking frames are not 0..N-1")

    events = pd.read_csv(folder / f"{match_id}_dynamic_events.csv", low_memory=False)
    phases = pd.read_csv(folder / f"{match_id}_phases_of_play.csv")
    return Match(
        match_id=int(match_id), meta=meta, frame=frame, period=period, ball=ball, pos=pos,
        player_ids=player_ids,
        player_team=np.array([p["team_id"] for p in players]),
        player_role=np.array([p["player_role"]["acronym"] for p in players]),
        player_name=np.array([p["short_name"] for p in players]),
        possession=possession, events=events, phases=phases,
    )
