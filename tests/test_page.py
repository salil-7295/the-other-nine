"""The review page: complete, offline, and the browser does the same sums as Python."""

import json
import re
import shutil
import subprocess
import xml.etree.ElementTree as ElementTree
from pathlib import Path

import numpy as np
import pytest

import othernine
from othernine.cli import main
from othernine.review import _clock, render, review_data
from othernine.roles import line_of, name_of

ENGINE = Path(othernine.__file__).parent / "page" / "engine.js"


@pytest.fixture(scope="module")
def data(match, value_map):
    return review_data(match, value_map)


def test_every_moment_is_complete(data):
    assert len(data["teams"]) == 2
    for team in data["teams"]:
        assert team["numbers"]["losses"] == len(team["moments"]) <= team["all_losses"]
        for m in team["moments"]:
            key = m["nine"][m["key"]]
            assert key["key"] and not key["pressed"] and key["priced"]
            others = [r["offered"] for r in m["nine"] if r["priced"] and not r["pressed"]]
            assert key["offered"] == max(others)
            frames = len(m["ball"])
            assert all(len(r["xy"]) == frames and 2 * len(r["seen"]) == frames for r in m["nine"])


def test_level_is_counted_man_by_man(data):
    for team in data["teams"]:
        for m in team["moments"]:
            assert m["ahead"] == sum(r["ahead"] for r in m["nine"])
            assert m["level"] == sum(r["level"] for r in m["nine"])
            assert all(r["past"] >= 0 and not r["pressed"] for r in m["nine"] if r["ahead"])
            assert all(r["ahead"] for r in m["nine"] if r["level"])


def test_the_price_is_the_step_between_two_places(data, value_map):
    """The page explains a price with the map value at the start and at the end of the run."""
    m = data["teams"][0]["moments"][0]
    key, t0 = m["nine"][m["key"]], m["t0"]
    start, ball = (np.array(v[2 * t0:2 * t0 + 2]) / 10 for v in (key["xy"], m["ball"]))
    places = np.array([[start, np.array(key["target"]) / 10]])
    here, there = -100 * value_map.value(places, ball[None])[0].ravel()
    assert abs((there - here) - key["offered"]) < 0.15


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
@pytest.mark.parametrize("name", ["engine.js", "review.js"])
def test_the_scripts_are_valid(name):
    subprocess.run(["node", "--check", str(ENGINE.parent / name)], check=True)


def test_the_pair_is_alike(data):
    for team in data["teams"]:
        if team["pair"]:
            a, b = (team["moments"][i]["nine"][team["moments"][i]["key"]] for i in team["pair"])
            assert abs(a["offered"] - b["offered"]) <= 1.5
            assert abs(a["home_then"] - b["home_then"]) <= 5
            assert a["home_after"] < a["home_then"] and a["home_after"] < b["home_after"]


def test_the_clock_names_the_half():
    assert _clock("09:05.9", 1) == "09:05" and _clock("46:12.3", 1) == "46:12 (1st)"
    assert _clock("46:12.3", 2) == "46:12" and _clock("93:04.0", 2) == "93:04"


def test_wide_midfielders_are_midfielders():
    assert line_of("LM") == line_of("RM") == "midfielder" and line_of("RW") == "wide attacker"
    assert name_of("RCB") == "right centre-back" and name_of("new") == "new"


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_clips_for_a_video_tool(data):
    """Real moments as clips: the right second of the video, one row per answer, odd names."""
    team = json.loads(json.dumps(data["teams"][0]))
    came, missed = team["moments"][:2]
    man = came["nine"][came["key"]]
    team["name"], team["players"][man["p"]]["name"] = "A & B", "=O'Neil <\"9\">\x07"
    came.update(period=2, seconds=2800)
    man.update(on_camera=1, ends_seen=True, home_then=16, home_after=4)
    missed["nine"][missed["key"]]["on_camera"] = 0
    script = ("const E=require(process.argv[1]),D=JSON.parse(require('fs').readFileSync(0,'utf8')),"
              "[a,b]=D.moments,c=[E.clip(a,D,3600),E.clip(b,D,0)];console.log(JSON.stringify("
              "[E.timeline(c),E.sheet(c),E.sheet([]),E.clip(a,D,null).start]))")
    out = subprocess.run(["node", "-e", script, str(ENGINE)], check=True, text=True,
                         capture_output=True, input=json.dumps(team))
    timeline, sheet, empty, unknown = json.loads(out.stdout)
    file = ElementTree.fromstring(timeline.encode())
    clip = file.find("ALL_INSTANCES/instance")
    assert (clip.find("start").text, clip.find("end").text) == ("3695.0", "3712.0")
    assert clip.find("code").text == "A & B: came back"
    labels = {label.find("group").text: label.find("text").text for label in clip.iter("label")}
    assert labels["Run worth most"] == "=O'Neil <\"9\">" and labels["What he did"] == "came 12 m closer"
    rows = {row.find("code").text: row.find("R").text for row in file.iter("row")}
    assert rows["A & B: came back"] == str(0x4f * 257) and "A & B: not on camera" in rows
    assert sheet.startswith('"Start (s)","End (s)","Row","Clock"') and '"\'=O' in sheet
    assert len(empty) > 5 and unknown is None


def test_page_needs_no_internet(data):
    page = render(data)
    assert "{{" not in page
    assert re.findall(r"https?://", page) == []
    assert "@import" not in page and "fetch(" not in page and " src=" not in page


def test_page_survives_odd_names(data):
    odd = json.loads(json.dumps(data))
    odd["teams"][0]["players"][0]["name"] = "O'Neil </script><b>&"
    page = render(odd)
    inside = page.split('type="application/json">')[1].split("</script>")[0]
    assert json.loads(inside)["teams"][0]["players"][0]["name"] == "O'Neil </script><b>&"


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_browser_and_python_agree(data, value_map):
    rng = np.random.default_rng(3)
    a, b, ball = (rng.uniform([-50, -33], [50, 33], (200, 2)) for _ in range(3))
    script = ("const E=require(process.argv[1]),D=JSON.parse(require('fs').readFileSync(0,'utf8'));"
              "console.log(JSON.stringify(D.a.map((p,i)=>{const w=E.worth(D.map,[[p,D.b[i]]],"
              "D.ball[i]);return [w.mean,w.se,E.supported(D.map,p,D.ball[i])?1:0]})))")
    out = subprocess.run(["node", "-e", script, str(ENGINE)], check=True, text=True,
                         capture_output=True, input=json.dumps(
                             dict(map=data["map"], a=a.tolist(), b=b.tolist(), ball=ball.tolist())))
    browser = np.array(json.loads(out.stdout))
    start, end = a[:, None], b[:, None]
    python = np.column_stack([value_map.worth(start, end, ball), value_map.worth_error(start, end, ball),
                              value_map.supported(start, ball)])
    assert np.abs(browser - python).max() < 1e-3


def test_demo_command(tmp_path, capsys):
    out = tmp_path / "demo.html"
    main(["demo", "-o", str(out)])
    page = out.read_text(encoding="utf-8")
    assert page.startswith("<!DOCTYPE html>") and '"synthetic":true' in page
    assert str(out) in capsys.readouterr().out
