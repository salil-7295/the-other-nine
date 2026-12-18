"""Load one SkillCorner Open Data match into plain numpy arrays.

Files are looked up in a local copy of https://github.com/SkillCorner/opendata, or fetched for the
one match you ask for (about 90 MB), at the revision this project was tested on.
"""

from __future__ import annotations

import http.client
import json
import os
import sys
import urllib.error
import urllib.request
import zipfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

FPS = 10
REVISION = "4340d274572876239c154c90bc507a9b3250a656"
RAW = "https://raw.githubusercontent.com/SkillCorner/opendata/{rev}/data/matches/{id}/{name}"
LIST = "https://raw.githubusercontent.com/SkillCorner/opendata/{rev}/data/matches.json"
LFS = "https://media.githubusercontent.com/media/SkillCorner/opendata/{rev}/data/matches/{id}/{name}"
FILES = ("{id}_match.json", "{id}_dynamic_events.csv", "{id}_phases_of_play.csv",
         "{id}_tracking_extrapolated.jsonl")

# The ten matches the value map was fitted on, and the ten it was tested on (docs/analysis-plan.md).
FIT_MATCHES = (1886347, 1899585, 1925299, 1953632, 1996435, 2006229, 2011166, 2013725, 2015213,
               2017461)
TEST_MATCHES = (1874553, 1927964, 1959846, 1986691, 1996436, 2006363, 2007448, 2007721, 2010085,
                2016236)


class DataError(RuntimeError):
    """The match data could not be found or fetched. The message says what to do."""


def cache_dir() -> Path:
    """Where downloads are kept: $OTHERNINE_HOME, else ~/.cache/othernine."""
    return Path(os.environ.get("OTHERNINE_HOME") or Path.home() / ".cache" / "othernine")


def data_dir() -> Path:
    """The data folder of a local copy of SkillCorner Open Data ($OTHERNINE_DATA), else the cache."""
    return Path(os.environ.get("OTHERNINE_DATA") or cache_dir() / "data")


@dataclass
class Match:
    """Tracking, events and metadata of one match.

    pos[f, p] is the (x, y) of player p at frame f in metres, centre of the pitch at (0, 0), NaN
    when he is not on the pitch. seen[f, p] is False when the position is an estimate because the
    broadcast camera did not show him. Ten frames a second; frame f of the arrays is SkillCorner
    frame f.
    """

    match_id: int
    meta: dict[str, Any]
    frame: np.ndarray          # (F,) int
    period: np.ndarray         # (F,) int, 0 outside a period
    ball: np.ndarray           # (F, 2)
    pos: np.ndarray            # (F, P, 2)
    player_ids: np.ndarray     # (P,) int
    player_team: np.ndarray    # (P,) int team id
    player_role: np.ndarray    # (P,) str position, e.g. GK, LCB, CF
    player_name: np.ndarray    # (P,) str
    possession: np.ndarray     # (F,) str: "home", "away" or ""
    events: pd.DataFrame
    phases: pd.DataFrame
    seen: np.ndarray | None = None                       # (F, P) bool
    player_number: np.ndarray = field(default_factory=lambda: np.zeros(0, int))

    @property
    def home_id(self) -> int:
        """Team id of the home team."""
        return int(self.meta["home_team"]["id"])

    @property
    def away_id(self) -> int:
        """Team id of the away team."""
        return int(self.meta["away_team"]["id"])

    @property
    def teams(self) -> tuple[int, int]:
        """Both team ids, home first."""
        return self.home_id, self.away_id

    def opponent(self, team_id: int) -> int:
        """Team id of the other team."""
        return self.away_id if int(team_id) == self.home_id else self.home_id

    def team_name(self, team_id: int) -> str:
        """The team's short name."""
        for side in ("home_team", "away_team"):
            if int(self.meta[side]["id"]) == int(team_id):
                return str(self.meta[side]["short_name"])
        raise KeyError(team_id)

    def attack_sign(self, team_id: int, period: int) -> int:
        """+1 if the team attacks towards +x in this period, -1 otherwise."""
        home_side = self.meta["home_team_side"][int(period) - 1]
        home_sign = 1 if home_side == "left_to_right" else -1
        return home_sign if int(team_id) == self.home_id else -home_sign

    def outfield(self, team_id: int) -> np.ndarray:
        """Indices of the team's outfield players (substitutes included)."""
        return np.flatnonzero((self.player_team == int(team_id)) & (self.player_role != "GK"))

    def facing(self, team_id: int, xy: np.ndarray) -> np.ndarray:
        """xy (frames first) turned so that the team attacks towards +x in both periods."""
        sign = np.ones(len(self.period))
        for period in (1, 2):
            sign[self.period == period] = self.attack_sign(team_id, period)
        return np.asarray(xy, float) * sign.reshape((len(sign),) + (1,) * (np.ndim(xy) - 1))


def open_matches(folder: Path | None = None) -> list[dict[str, Any]]:
    """The matches of SkillCorner Open Data: id, date, home and away."""
    target = Path(folder or data_dir()) / "matches.json"
    if not target.exists():
        _download(LIST.format(rev=REVISION), target)
    rows = json.loads(target.read_text(encoding="utf-8"))
    return sorted(({"id": int(r["id"]), "date": r["date_time"][:10],
                    "home": r["home_team"]["short_name"], "away": r["away_team"]["short_name"]}
                   for r in rows), key=lambda r: (r["date"], r["id"]))


def _download(url: str, target: Path) -> None:
    part = target.with_name(target.name + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "othernine"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            target.parent.mkdir(parents=True, exist_ok=True)
            total, done = int(response.headers.get("Content-Length") or 0), 0
            show = total > 5e6 and sys.stderr.isatty()
            with open(part, "wb") as out:
                while chunk := response.read(1 << 20):
                    out.write(chunk)
                    done += len(chunk)
                    if show:
                        print(f"\r  {target.name}: {done / 1e6:.0f} of {total / 1e6:.0f} MB",
                              end="", file=sys.stderr)
            if show:
                print(file=sys.stderr)
    except urllib.error.HTTPError as error:
        raise DataError(f"SkillCorner Open Data has no {target.name} ({error.code}). "
                        "`othernine matches` lists the matches there are.") from error
    except (urllib.error.URLError, http.client.HTTPException, TimeoutError, ConnectionError) as error:
        part.unlink(missing_ok=True)
        raise DataError(f"Could not fetch {target.name}: {getattr(error, 'reason', error)}. Is there "
                        "internet? Matches fetched before, and `othernine demo`, work without."
                        ) from error
    if total and done != total:
        part.unlink()
        raise DataError(f"The download of {target.name} stopped early. Please try again.")
    part.replace(target)


def fetch_match(match_id: int, folder: Path | None = None) -> Path:
    """Folder with the four files of one match; whatever is missing is downloaded once."""
    root = Path(folder or data_dir()) / "matches" / str(int(match_id))
    for name in (f.format(id=int(match_id)) for f in FILES):
        target = root / name
        # a git-lfs pointer (a clone without git-lfs) is a tiny text file, not the tracking data
        pointer = target.exists() and name.endswith(".jsonl") and target.stat().st_size < 1000
        if target.exists() and not pointer:
            continue
        url = (LFS if name.endswith(".jsonl") else RAW).format(rev=REVISION, id=int(match_id),
                                                               name=name)
        print(f"fetching {name} from SkillCorner Open Data", file=sys.stderr)
        _download(url, target)
    return root


def _parse_tracking(path: Path, index: dict[int, int]) -> dict[str, np.ndarray]:
    frames, periods, groups = [], [], []
    balls: list[list[float]] = []
    rows: list[list[tuple[int, float, float, bool]]] = []
    with open(path, encoding="utf-8") as lines:
        for line in lines:
            r = json.loads(line)
            ball = r["ball_data"]
            frames.append(r["frame"])
            periods.append(r["period"] or 0)
            balls.append([np.nan if ball[k] is None else ball[k] for k in ("x", "y")])
            groups.append({"home team": "home", "away team": "away"}.get(
                r["possession"]["group"] or "", r["possession"]["group"] or ""))
            rows.append([(index[p["player_id"]], p["x"], p["y"], bool(p["is_detected"]))
                         for p in r["player_data"] if p["player_id"] in index])
    pos = np.full((len(frames), len(index), 2), np.nan, dtype=np.float32)
    seen = np.zeros((len(frames), len(index)), dtype=bool)
    for f, row in enumerate(rows):
        for p, x, y, detected in row:
            pos[f, p], seen[f, p] = (x, y), detected
    return {"frame": np.asarray(frames), "period": np.asarray(periods),
            "ball": np.asarray(balls, dtype=np.float32), "pos": pos, "seen": seen,
            "possession": np.asarray(groups)}


def _from_cache(stored: Path) -> dict[str, np.ndarray] | None:
    """The arrays kept from last time; None if there are none, or if the file is damaged."""
    try:
        with np.load(stored) as z:
            return {k: z[k] for k in z.files}
    except (OSError, EOFError, ValueError, zipfile.BadZipFile, zlib.error):
        return None


def _to_cache(stored: Path, arrays: dict[str, Any]) -> None:
    """Keep the arrays for next time. A full or read-only disk only costs that time, so go on."""
    part = stored.with_name(f"{stored.stem}.{os.getpid()}.part.npz")
    try:
        stored.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(part, **arrays)
        part.replace(stored)
    except OSError as error:
        print(f"othernine: could not keep {stored.name} for next time: {error}", file=sys.stderr)


def load_match(match_id: int, folder: Path | None = None, cache: bool = True) -> Match:
    """One match, from local files or downloaded. Parsed tracking is cached next to the package's
    downloads; the cache only depends on the source file, so it is safe to delete."""
    match_id = int(match_id)
    source = fetch_match(match_id, folder)
    meta = json.loads((source / f"{match_id}_match.json").read_text(encoding="utf-8"))
    players = meta["players"]
    ids = np.array([p["id"] for p in players])

    tracking_file = source / f"{match_id}_tracking_extrapolated.jsonl"
    stored = cache_dir() / "arrays" / f"{match_id}-{tracking_file.stat().st_size}.npz"
    arrays: dict[str, Any] | None = _from_cache(stored) if cache else None
    if arrays is None:
        try:
            arrays = _parse_tracking(tracking_file, {int(p): i for i, p in enumerate(ids)})
        except (ValueError, KeyError, TypeError) as error:
            raise DataError(f"{tracking_file} is damaged or not in SkillCorner's format. Delete it, "
                            "and it is fetched again.") from error
        if cache:
            _to_cache(stored, arrays)
    if not np.array_equal(arrays["frame"], np.arange(len(arrays["frame"]))):
        raise ValueError(f"match {match_id}: tracking frames are not 0..N-1")

    return Match(
        match_id=match_id, meta=meta, player_ids=ids,
        player_team=np.array([p["team_id"] for p in players]),
        player_role=np.array([p["player_role"]["acronym"] for p in players]),
        player_name=np.array([p["short_name"] for p in players]),
        player_number=np.array([p.get("number") or 0 for p in players]),
        events=pd.read_csv(source / f"{match_id}_dynamic_events.csv", low_memory=False),
        phases=pd.read_csv(source / f"{match_id}_phases_of_play.csv"), **arrays)
