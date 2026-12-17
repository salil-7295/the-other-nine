"""Who owned the lane a line-breaking pass went through, and was he in his slot?

SkillCorner labels a pass as breaking the first, second-last or last defensive line only when it
detects an organised defence, and gives the defensive structure (e.g. 442) and number of lines.
For each such pass:

1. Line membership comes from the team's settled shape at the pass frame (slots conditioned on the
   ball zone). The deepest `d0` slots form the last line, the next `d1` the second-last line, and so
   on, with `d0, d1, ...` the digits of the structure.
2. The pass is the segment from the passer to the reception point. It crosses the broken line at
   the line's mean x. The lane owner is the line member whose slot is nearest that crossing point.
3. The test: was the owner out of his slot? His deviation is ranked among his line-mates, after
   dividing each player's deviation by his own median in organised defending (so a full-back who
   always roams does not look guilty). A placebo applies the same geometry at random organised
   frames of the same team with the ball in the same zone.

Coordinates: tracking normalised so the defending team attacks +x (defends -x). Event coordinates
are stored as if the passing (opponent) team attacks +x, hence the minus sign.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .io import Match
from .shape import TeamShape, team_shape

LINE_ORDER = {"last": 0, "second_last": 1, "first": None}  # None: the most advanced line
PLACEBO_EXCLUSION = 50  # frames (5 s) around any real break


def _digits(structure: float) -> list[int]:
    return [int(c) for c in str(int(structure))]


def line_members(shape: TeamShape, frame: int, structure: float, n_lines: float,
                 which: str) -> np.ndarray:
    """Indices (into shape.players) of the slotted players in the broken line."""
    slots = shape.slots_at(frame)
    present = ~np.isnan(shape.norm[frame, :, 0]) & ~np.isnan(slots[:, 0])
    order = [q for q in np.argsort(slots[:, 0]) if present[q]]   # deepest first
    counts = _digits(structure)[: int(n_lines)] if n_lines == n_lines else _digits(structure)
    line = LINE_ORDER[which]
    line = len(counts) - 1 if line is None else min(line, len(counts) - 1)
    start = sum(counts[:line])
    return np.array(order[start:start + counts[line]], dtype=int)


def lane_owner(shape: TeamShape, frame: int, members: np.ndarray, passer: np.ndarray,
               receiver: np.ndarray):
    """The member whose slot is nearest to where the pass crossed the line."""
    norm = shape.norm[frame]
    with np.errstate(all="ignore"):
        centroid = np.nanmean(norm, axis=0)
    slot_pos = centroid + shape.slots_at(frame)[members]
    line_x = float(np.nanmean(norm[members, 0]))
    dx = passer[0] - receiver[0]
    t = 0.5 if abs(dx) < 1e-6 else np.clip((passer[0] - line_x) / dx, 0.0, 1.0)
    cross = passer + t * (receiver - passer)
    k = int(np.argmin(np.linalg.norm(slot_pos - cross, axis=1)))
    return members[k], cross


def _relative_deviation(shape: TeamShape, frame: int, medians: np.ndarray) -> np.ndarray:
    return shape.deviation[frame] / medians


def match_breaks(match: Match, shapes: dict[int, TeamShape] | None = None,
                 rng: np.random.Generator | None = None) -> pd.DataFrame:
    """One row per line-breaking pass (real) plus one placebo row for each."""
    rng = rng or np.random.default_rng(0)
    shapes = shapes or {t: team_shape(match, t) for t in (match.home_id, match.away_id)}
    ev = match.events
    poss = ev[ev.event_type == "player_possession"].sort_values("frame_start")
    breaks = poss[poss.furthest_line_break.notna() & poss.defensive_structure.notna()]

    medians = {}
    for team, shape in shapes.items():
        org = np.where(shape.organised[:, None], shape.deviation, np.nan)
        with np.errstate(all="ignore"):
            medians[team] = np.nanmedian(org, axis=0)

    break_frames = poss.loc[poss.furthest_line_break.notna(), "frame_end"].to_numpy()
    rows = []
    for _, b in breaks.iterrows():
        defending = match.away_id if int(b.team_id) == match.home_id else match.home_id
        shape = shapes[defending]
        f = int(b.frame_end)
        if f >= len(shape.zone):
            continue
        passer = -np.array([b.x_end, b.y_end], dtype=float)
        rec = (b.player_targeted_x_reception, b.player_targeted_y_reception)
        if pd.isna(rec[0]):
            # Failed passes have no reception: use the targeted player's position at the pass.
            rec = (b.player_targeted_x_pass, b.player_targeted_y_pass)
        if pd.isna(rec[0]):
            nxt = poss[poss.frame_start > b.frame_end].head(1)
            if not len(nxt) or int(nxt.team_id.iloc[0]) != int(b.team_id):
                continue
            rec = (nxt.x_start.iloc[0], nxt.y_start.iloc[0])
        receiver = -np.array(rec, dtype=float)
        if np.isnan(passer).any() or np.isnan(receiver).any():
            continue

        def evaluate(frame: int):
            members = line_members(shape, frame, b.defensive_structure, b.n_defensive_lines,
                                   b.furthest_line_break)
            if len(members) < 2:
                return None
            owner, cross = lane_owner(shape, frame, members, passer, receiver)
            rel = _relative_deviation(shape, frame, medians[defending])[members]
            if np.isnan(rel).any():
                return None
            rank = int(1 + np.sum(rel > rel[list(members).index(owner)]))
            return frame, owner, members, rel, rank, cross

        real = evaluate(f)
        if real is None:
            continue
        # Placebo: an organised frame of the same team, same ball zone, away from any break.
        cand = np.flatnonzero(shape.organised & (shape.zone == shape.zone[f]))
        if len(break_frames):
            near = np.abs(cand[:, None] - break_frames[None, :]).min(axis=1) <= PLACEBO_EXCLUSION
            cand = cand[~near]
        placebo = evaluate(int(rng.choice(cand))) if len(cand) else None

        for kind, res in (("real", real), ("placebo", placebo)):
            if res is None:
                continue
            frame_used, owner, members, rel, rank, cross = res
            pid = shape.players[owner]
            rows.append({
                "kind": kind, "match_id": match.match_id, "event_id": b.event_id, "frame": f,
                "defending_team_id": defending, "defending_team": match.team_name(defending),
                "attacking_team": b.team_shortname, "line": b.furthest_line_break,
                "break_type": b.furthest_line_break_type, "structure": int(b.defensive_structure),
                "pass_outcome": b.pass_outcome, "pass_epv_total": b.pass_epv_total,
                "phase": b.team_out_of_possession_phase_type,
                "owner_id": int(match.player_ids[pid]), "owner": match.player_name[pid],
                "owner_role": match.player_role[pid], "line_size": len(members),
                "owner_rank": rank, "owner_rel_dev": float(rel[list(members).index(owner)]),
                "owner_dev_m": float(shape.deviation[frame_used, owner]), "eval_frame": frame_used,
                "line_mean_rel_dev": float(np.mean(rel)),
                "cross_x": float(cross[0]), "cross_y": float(cross[1]),
            })
    return pd.DataFrame(rows)
