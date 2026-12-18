"""From match files to published numbers, on invented matches: nothing here needs a download."""

import http.client
import io as streams
import json
import runpy
import sys

import numpy as np
import pandas as pd
import pytest

from othernine import DataError, ValueMap, checks, cli, io
from othernine.baselines import baseline_reading, fit_baseline, men_behind_ball
from othernine.demo import demo_match
from othernine.possessions import match_possessions


def invented(match_id, *_):
    """Another invented match for every id. Half of the balls are lost by a pass that is cut out."""
    match = demo_match(minutes=14, seed=match_id)
    match.match_id = match_id
    events = match.events
    lost = events.index[events.end_type.eq("possession_loss")]
    events["time_start"], events["pass_outcome"] = events.time_end, None
    events.loc[lost[::2], ["end_type", "pass_outcome"]] = ["pass", "unsuccessful"]
    return match


def layout(x):
    """The keys of a result, all the way down; lists and numbers do not matter."""
    return {k: layout(v) for k, v in x.items()} if isinstance(x, dict) else None


def test_every_published_number_can_be_recomputed(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(checks, "load_match", invented)
    monkeypatch.setattr(cli, "TEST_MATCHES", (1, 2, 3))
    cli.main(["check", "-j", "1", "-o", str(tmp_path / "new" / "results.json")])
    result = json.loads((tmp_path / "new" / "results.json").read_text(encoding="utf-8"))
    assert result["matches"] == [1, 2, 3] and result["losses"] > 50
    # these players were told to run home at random speeds: there is nothing for the map to find
    assert not any(v["confirmed"] for k, v in result["one_man"].items() if k.startswith("The"))
    assert not result["primary"]["P1 the map reads danger on unseen matches"]["confirmed"]
    said = capsys.readouterr().out
    assert "3 matches the map never saw" in said and "nan" not in said

    published = io.Path(__file__).resolve().parents[1] / "docs" / "results.json"
    if published.exists():
        published = layout(json.loads(published.read_text(encoding="utf-8")))
        for name in ("primary", "secondary", "later", "one_man", "simple_rules", "review"):
            assert layout(result)[name] == published[name]


def test_learning_a_map_of_your_own(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cli, "load_match", invented)
    cli.main(["fit", "1", "2", "-o", str(tmp_path / "own.json")])
    own = ValueMap.load(tmp_path / "own.json")
    assert own.info["matches"] == [1, 2] and own.defend_loo.shape == (2, len(own.centres))
    assert f"learned from {own.info['possessions']} possessions in 2 matches" in capsys.readouterr().out


def test_a_baseline_keeps_what_it_learned():
    rows = match_possessions(invented(4)).rows
    behind = men_behind_ball(rows)[:, None]
    frozen = json.loads(json.dumps(fit_baseline(behind, rows)))
    reading = baseline_reading(behind, frozen)
    assert reading.shape == (len(rows),) and np.isfinite(reading).all() and reading.std() > 0


# -- downloads, without the internet ----------------------------------------------------------
class Answer(streams.BytesIO):
    """What a server sends: it promises `size` bytes and may break off."""

    def __init__(self, body, size=None, breaks=None):
        super().__init__(body)
        self.headers, self.breaks = {"Content-Length": len(body) if size is None else size}, breaks

    def read(self, n=-1):
        got = super().read(n)
        if not got and self.breaks:
            raise self.breaks
        return got


def test_the_list_of_matches_is_fetched_once(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("OTHERNINE_HOME", str(tmp_path))
    monkeypatch.delenv("OTHERNINE_DATA", raising=False)
    team = lambda name: {"short_name": name}
    body = json.dumps([{"id": i, "date_time": "2024-11-30T04:00:00Z", "home_team": team("Home"),
                        "away_team": team("Away")} for i in (1996436, 1996435)]).encode()
    asked = []
    monkeypatch.setattr(io.urllib.request, "urlopen",
                        lambda request, timeout: asked.append(request.full_url) or Answer(body))
    monkeypatch.setattr(sys, "argv", ["othernine", "matches"])
    for _ in range(2):
        runpy.run_module("othernine", run_name="__main__")              # python -m othernine matches
    said = capsys.readouterr().out.splitlines()
    assert said[0] == "1996435  2024-11-30  Home v Away  (the map was learned on it)"
    assert said[1].endswith("(the map was tested on it)") and said[2:] == said[:2]
    assert len(asked) == 1 and io.REVISION in asked[0]


@pytest.mark.parametrize("answer", [
    Answer(b"half", size=8), Answer(b"half", size=8, breaks=ConnectionResetError("reset by peer")),
    Answer(b"half", size=8, breaks=http.client.IncompleteRead(b"half", 4))])
def test_half_a_download_leaves_nothing_behind(monkeypatch, tmp_path, answer):
    monkeypatch.setattr(io.urllib.request, "urlopen", lambda request, timeout: answer)
    with pytest.raises(DataError):
        io.fetch_match(5, tmp_path)
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]


# -- SkillCorner's files ----------------------------------------------------------------------
def write_files(root, frames=12):
    """A tiny match in SkillCorner's format: two men, the second one off the pitch at first."""
    folder = root / "matches" / "5"
    folder.mkdir(parents=True)
    man = lambda i, team, role: {"id": i, "team_id": team, "player_role": {"acronym": role},
                                 "short_name": f"M. {i}", "number": i}
    (folder / "5_match.json").write_text(json.dumps({
        "home_team": {"id": 1, "short_name": "Home"}, "away_team": {"id": 2, "short_name": "Away"},
        "home_team_side": ["right_to_left", "left_to_right"],
        "players": [man(11, 1, "CB"), man(22, 2, "CF")]}), encoding="utf-8")
    pd.DataFrame({"event_id": ["a"]}).to_csv(folder / "5_dynamic_events.csv", index=False)
    pd.DataFrame({"frame_start": [0]}).to_csv(folder / "5_phases_of_play.csv", index=False)
    lines = [json.dumps({
        "frame": f, "period": 1 if f else None, "possession": {"group": "home team" if f else None},
        "ball_data": {"x": f if f else None, "y": 0.5 if f else None},
        "player_data": [{"player_id": 11, "x": -10.0, "y": f, "is_detected": f % 2 == 0},
                        *([{"player_id": 22, "x": 5.0, "y": 1.0, "is_detected": True}] if f > 5 else []),
                        {"player_id": 99, "x": 0.0, "y": 0.0, "is_detected": True}]})
        for f in range(frames)]
    tracking = folder / "5_tracking_extrapolated.jsonl"
    tracking.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return tracking


def test_reading_a_match(monkeypatch, tmp_path):
    monkeypatch.setenv("OTHERNINE_HOME", str(tmp_path / "home"))
    write_files(tmp_path)
    first, again = (io.load_match(5, tmp_path) for _ in range(2))        # read, then from the cache
    assert list((tmp_path / "home" / "arrays").glob("*.npz"))
    for m in (first, again):
        assert m.teams == (1, 2) and m.team_name(2) == "Away" and m.opponent(1) == 2
        assert np.isnan(m.ball[0]).all() and m.ball[3].tolist() == [3, 0.5]
        assert m.pos[4, 0].tolist() == [-10, 4] and np.isnan(m.pos[5, 1]).all()
        assert m.seen[:, 0].tolist() == [f % 2 == 0 for f in range(12)]
        assert m.possession[0] == "" and m.possession[1] == "home"
        assert m.attack_sign(1, 1) == -1 and m.attack_sign(2, 1) == 1
    with pytest.raises(KeyError):
        first.team_name(3)


@pytest.mark.parametrize("damage", [lambda b: b[:40], lambda b: b"", lambda b: b"not a zip file" * 9])
def test_a_damaged_cache_is_read_again(monkeypatch, tmp_path, damage):
    monkeypatch.setenv("OTHERNINE_HOME", str(tmp_path / "home"))
    write_files(tmp_path)
    whole = io.load_match(5, tmp_path)
    stored, = (tmp_path / "home" / "arrays").glob("*.npz")
    stored.write_bytes(damage(stored.read_bytes()))
    assert np.array_equal(io.load_match(5, tmp_path).pos, whole.pos, equal_nan=True)


def test_no_room_for_the_cache_is_no_reason_to_stop(monkeypatch, tmp_path, capsys):
    (tmp_path / "home").write_text("a file where the folder should be")
    monkeypatch.setenv("OTHERNINE_HOME", str(tmp_path / "home"))
    write_files(tmp_path)
    assert len(io.load_match(5, tmp_path).frame) == 12
    assert "for next time" in capsys.readouterr().err


def test_damaged_tracking_is_one_clear_line(monkeypatch, tmp_path):
    monkeypatch.setenv("OTHERNINE_HOME", str(tmp_path / "home"))
    tracking = write_files(tmp_path, frames=40)
    monkeypatch.setenv("OTHERNINE_DATA", str(tmp_path))
    tracking.write_text(tracking.read_text(encoding="utf-8")[:-50], encoding="utf-8")
    with pytest.raises(DataError, match="5_tracking_extrapolated.jsonl"):
        io.load_match(5)
    with pytest.raises(SystemExit) as stop:
        cli.main(["review", "5"])
    assert "\n" not in str(stop.value)
