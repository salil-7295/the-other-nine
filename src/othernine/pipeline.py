"""Run everything: othernine [--data DIR] [--out DIR] [--match ID ...].

Writes, under --out:
  losses.csv              one row per open-play possession loss
  curves.npy              team shape-debt curve, 0-10 s, one row per loss
  defender_recovery.csv   one row per (loss, defender of the losing team)
  breaks.csv              line-breaking passes with lane owner, real and placebo
  results.json            every number quoted in the README
  figures/                the README figures
"""

from __future__ import annotations

import argparse
import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from .analysis import summarise
from .gaps import match_breaks
from .io import DEFAULT_DATA_DIR, list_matches, load_match
from .transitions import defender_recovery, match_transitions


def run(data_dir: Path = DEFAULT_DATA_DIR, out_dir: Path = Path("outputs"),
        matches: list[int] | None = None, figures: bool = True) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    losses, curves, defenders, breaks = [], [], [], []
    for match_id in matches or list_matches(data_dir):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            match = load_match(match_id, data_dir, out_dir / "cache")
            table, curve, shapes = match_transitions(match)
            defenders.append(defender_recovery(match, table, shapes))
            breaks.append(match_breaks(match, shapes, np.random.default_rng(match_id)))
        losses.append(table)
        curves.append(curve)
        print(f"{match_id}: {len(table)} open-play losses, "
              f"{int((breaks[-1].kind == 'real').sum())} line breaks")

    losses = pd.concat(losses, ignore_index=True)
    curves = np.concatenate(curves)
    defenders = pd.concat(defenders, ignore_index=True)
    breaks = pd.concat(breaks, ignore_index=True)
    losses.to_csv(out_dir / "losses.csv", index=False)
    np.save(out_dir / "curves.npy", curves)
    defenders.to_csv(out_dir / "defender_recovery.csv", index=False)
    breaks.to_csv(out_dir / "breaks.csv", index=False)

    results = summarise(losses, curves, defenders, breaks)
    with open(out_dir / "results.json", "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=2)
    print(f"wrote {out_dir}/results.json")

    if figures:
        from .figures import make_figures
        make_figures(data_dir, out_dir, losses, curves, defenders, results)
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA_DIR,
                        help="the data/ folder of github.com/SkillCorner/opendata")
    parser.add_argument("--out", type=Path, default=Path("outputs"))
    parser.add_argument("--match", type=int, action="append", help="limit to these match ids")
    parser.add_argument("--no-figures", action="store_true")
    args = parser.parse_args()
    run(args.data, args.out, args.match, figures=not args.no_figures)


if __name__ == "__main__":
    main()
