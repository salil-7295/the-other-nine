"""The small statistics used for the test, against textbook values; and the file handling."""

import numpy as np
import pytest

from othernine import io
from othernine.checks import _t_quantile, _t_tail, summarise


@pytest.mark.parametrize("df, t", [(1, 12.706), (6, 2.447), (9, 2.262), (30, 2.042)])
def test_t_table(df, t):
    assert abs(_t_quantile(df) - t) < 2e-3 and abs(_t_tail(t, df) - .05) < 2e-4


def test_rules():
    up = [.2, .3, .25, .1, .2, .3, .15, .2, .25, .3]
    assert summarise(up, "+")["confirmed"] and not summarise(up, "-")["confirmed"]
    small = [.01, -.02, .03, 0, -.01, .02, -.03, .01, 0, .01]
    assert summarise(small, "none")["confirmed"] and not summarise(small, "+")["confirmed"]
    mixed = [.9, -.1, -.1, -.1, .9, -.1, .9, .9, .9, .9]         # big mean, only 6 of 10 up
    assert not summarise(mixed, "+")["confirmed"]
    s = summarise(up)
    assert s["low"] < s["mean"] < s["high"] and s["confirmed"] is None


def test_local_files_are_not_downloaded_again(tmp_path, monkeypatch):
    asked = []
    monkeypatch.setattr(io, "_download", lambda url, target: asked.append(target.name))
    folder = tmp_path / "matches" / "5"
    folder.mkdir(parents=True)
    for name in io.FILES[:3]:
        (folder / name.format(id=5)).write_text("x")
    (folder / "5_tracking_extrapolated.jsonl").write_text("version https://git-lfs.github.com/spec")
    io.fetch_match(5, tmp_path)
    assert asked == ["5_tracking_extrapolated.jsonl"]            # a git-lfs pointer is not the data


def test_the_test_matches_were_not_used_for_fitting(value_map):
    assert not set(io.FIT_MATCHES) & set(io.TEST_MATCHES)
    assert set(value_map.info["matches"]) == set(io.FIT_MATCHES)
    assert len(io.TEST_MATCHES) == 10 == len(np.unique(io.TEST_MATCHES))
