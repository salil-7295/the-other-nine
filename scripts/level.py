"""Do the runs themselves show "get level, not deep"? No map and no prices, all 20 matches.

Outcome: log of the highest EPV the opponent reached 3 to 10 s after the loss. Held fixed: the match,
the men ahead of the ball at the loss, the ball then and after 3 s, its speed, and the EPV at the
start of the possession running after 3 s. The attackers are not held fixed.
The rule, written before the one run: five metres back by a man ahead of the ball go with less danger
(p < .05, below zero in at least 16 of 20 matches). The last look was added after the run and is only
reported. Writes docs/level.json."""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from othernine.checks import _residual, summarise
from othernine.io import FIT_MATCHES, FPS, TEST_MATCHES, load_match
from othernine.losses import _number, find_losses, possessions_of, pressers, to_review
from othernine.runs import SECONDS

# name: (its column, the other runs held fixed)
LOOKS = {"Five metres back by a man ahead of the ball": (1, 2),
         "Five metres back by a man behind the ball": (2, 1),
         "One more man back to where the ball was lost": (3, 2),
         "One more man ahead of the ball at the loss (not in the rule)": (4, (1, 2))}


def one_match(match_id: int) -> list[list]:
    match, rows, wait = load_match(match_id), [], int(SECONDS * FPS)
    poss = possessions_of(match)
    start, end, team = (poss[c].to_numpy() for c in ("frame_start", "frame_end", "team_id"))
    epv_start = _number(poss.possession_epv_for_start).to_numpy()
    epv_end = _number(poss.possession_epv_for_end).to_numpy()
    for loss in to_review(find_losses(match)).itertuples():
        f0, t = int(loss.frame), loss.team_id
        f1, stop = f0 + wait, f0 + int(loss.window_s * FPS)
        if loss.window_s < SECONDS or f1 >= len(match.frame):
            continue
        theirs = (team != t) & (start >= f0 - 5) & (start <= stop)
        later = theirs & (end >= f1)
        known = np.flatnonzero(theirs & (start <= f1) & np.isfinite(epv_start))
        ball, pos = match.facing(t, match.ball), match.facing(t, match.pos)
        then, now, before = ball[f0], ball[f1], ball[f1 - 5]
        if (not np.isfinite(epv_end[later]).any() or not len(known)
                or np.isnan([then[0], now[0], before[0]]).any()):
            continue
        went = pressers(match, t, f0, f1)
        who = [p for p in match.outfield(t) if int(match.player_ids[p]) not in went]
        a, b = pos[f0, who, 0] - then[0], pos[f1, who, 0] - then[0]
        a, b = (v[np.isfinite(a) & np.isfinite(b)] for v in (a, b))
        ahead = a > 0
        rows.append([np.log(max(np.nanmax(epv_end[later]), 1e-3)), (a - b)[ahead].sum() / 5,
                     (a - b)[~ahead].sum() / 5, (ahead & (b <= 0)).sum(), ahead.sum(), then[0],
                     now[0], now[0] ** 2, abs(now[1]), (before[0] - now[0]) / 0.5,
                     epv_start[known[-1]], match_id])
    return rows


def main():
    with ProcessPoolExecutor(4) as pool:
        rows = np.array([r for part in pool.map(one_match, FIT_MATCHES + TEST_MATCHES)
                         for r in part], float)
    match, y = rows[:, -1], rows[:, 0]
    held = np.column_stack([match[:, None] == np.unique(match), rows[:, 4:-1]])
    out = {"losses": len(rows), "looks": {}}
    for name, (column, other) in LOOKS.items():
        fixed = held if column != 4 else np.delete(held, len(np.unique(match)), axis=1)
        design = np.column_stack([fixed, rows[:, other]])
        x, left = _residual(rows[:, column], design), _residual(y, design)
        per_match = [100 * (x[k] @ left[k]) / (x[k] @ x[k]) for k in (match == m for m in np.unique(match))]
        out["looks"][name] = summarise(per_match, "-" if column == 1 else None)
    path = Path(__file__).resolve().parents[1] / "docs" / "level.json"
    path.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    for name, v in out["looks"].items():
        print(f"{name:62s} {v['mean']:+.1f}% [{v['low']:+.1f}, {v['high']:+.1f}] p={v['p']:.3f}, "
              f"below zero in {v['matches'] - v['positive']} of {v['matches']} ({out['losses']} losses)")


if __name__ == "__main__":
    main()
