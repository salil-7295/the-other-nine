"""Run the analysis on every match: python -m othernine [--data DIR] [--out DIR]."""

from __future__ import annotations

import argparse
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from .io import DEFAULT_DATA_DIR, list_matches, load_match
from .transitions import match_transitions


def run(data_dir: Path = DEFAULT_DATA_DIR, out_dir: Path = Path("outputs"),
        matches: list[int] | None = None) -> tuple[pd.DataFrame, np.ndarray]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tables, curves = [], []
    for match_id in matches or list_matches(data_dir):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            match = load_match(match_id, data_dir, out_dir / "cache")
            table, curve, _ = match_transitions(match)
        print(f"{match_id}: {len(table)} open-play losses")
        tables.append(table)
        curves.append(curve)
    losses = pd.concat(tables, ignore_index=True)
    curves = np.concatenate(curves)
    losses.to_csv(out_dir / "losses.csv", index=False)
    np.save(out_dir / "curves.npy", curves)
    print(f"wrote {out_dir / 'losses.csv'} ({len(losses)} rows) and {out_dir / 'curves.npy'}")
    return losses, curves


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA_DIR,
                        help="the data/ folder of github.com/SkillCorner/opendata")
    parser.add_argument("--out", type=Path, default=Path("outputs"))
    parser.add_argument("--match", type=int, action="append", help="limit to these match ids")
    args = parser.parse_args()
    run(args.data, args.out, args.match)


if __name__ == "__main__":
    main()
