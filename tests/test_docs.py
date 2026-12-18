"""The README example runs, and the published numbers are the ones `othernine check` wrote."""

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"


@pytest.mark.skipif(not README.exists(), reason="installed without the repository")
def test_readme_examples():
    first, second = re.findall(r"```python\n(.*?)```", README.read_text(encoding="utf-8"), re.S)
    *lines, last = first.strip().splitlines()
    scope = {}
    exec("\n".join(lines), scope)
    promised = float(re.search(r"# ([\d.]+)", last).group(1))
    assert abs(eval(last.split("#")[0], scope) - promised) < 0.05
    compile(second, "README", "exec")


@pytest.mark.skipif(not README.exists(), reason="installed without the repository")
def test_readme_is_short_enough():
    text = README.read_text(encoding="utf-8")
    assert len(text.split()) <= 1000 and len(re.findall(r"!\[", text)) <= 2


@pytest.mark.skipif(not (ROOT / "docs").exists(), reason="installed without the repository")
def test_typical_numbers_and_results_tell_the_same_story():
    page = json.loads((ROOT / "src/othernine/models/typical.json").read_text(encoding="utf-8"))
    test = json.loads((ROOT / "docs/results.json").read_text(encoding="utf-8"))["review"]
    for k in ("upfield", "came", "stayed", "level"):              # 20 matches against the ten unseen
        assert abs(page[k] - test[k]) < 0.05
    assert abs(page["home_then"] - test["home_then"]) < 1
