# The other nine: shape debt after losing the ball

After a loss, analysis usually stops at the counter-press. This project measures everyone
else. For each defender we learn **his own settled slot** in
his team's defensive shape, then follow how far he is from it in the seconds after a loss. Averaged
over the team, we call it **shape debt**. Teams that are still in debt 3 seconds after the loss
concede more ground in the next 5 seconds, wherever on the pitch the ball was lost.

![A real loss: Auckland FC lose the ball high against Western Sydney](docs/figures/fig1_sequence.png)

*Figure 1. One loss, three moments: settled shape (dashed), real shape (filled), the three
players furthest from their slots (arrows). Western Sydney carry the ball 29 m.*

## Why

Coaches treat the reaction to a loss as a whole-team job, but data tools score it through the
presser. A full-back caught upfield, or a winger who jogs back, never appears in pressing
metrics. Shape debt measures that, per team, role and player, from tracking alone.

## Data

SkillCorner Open Data, A-League 2024/25: 20 matches of 10 fps broadcast tracking with Dynamic
Events and Phases of Play (pinned revision `4340d27`). No other data is used.

## Method

1. **Settled slots.** For each team and match, take the frames where SkillCorner's Phases of Play
   says the team defends in a low, medium or high block. A player's slot is his mean offset from
   the team's outfield centroid in those frames, computed separately for 9 ball zones (a 3 x 3
   grid), because a block shifts with the ball.
2. **Deviation and debt.** At every frame, a player's deviation is the distance from his
   current offset to his slot. We subtract his own median deviation in organised defending, so a
   full-back who always roams is not "out of shape" when he roams. Shape debt is the team mean.
3. **Losses.** Of 1,073 open-play losses we keep the 645 where the opponent really takes the
   ball (a possession lasting 1 s or ending in a pass). A window ends at 10 s, a regain or a
   dead ball.
4. **Outcome, fixed in advance.** Ground conceded from 3 s to 8 s: how far the ball moves
   towards the losing team's goal *after* we measure debt (448 losses lasting 8 s), so early
   danger is not read as its own cause.

Uncertainty is a bootstrap over matches (2,000 resamples).

## Results

![Evidence](docs/figures/fig2_evidence.png)

*Figure 2. (a) Team shape debt after a loss (95% band). (b) Ground conceded 3–8 s by debt
tercile at 3 s, within the third of the loss; labels: loose minus tight, 95% CI. (c) Distance
from own slot beyond his usual, by role.*

- **Debt is paid slowly.** The average team starts 3.2 m in debt and is still at 2.7 m after 3 s
  and 2.1 m after 10 s (Fig. 2a).
- **Debt at 3 s costs ground.** Comparing losses in the same third, the loosest third of teams
  concede 4.6 m more than the tightest between 3 s and 8 s (95% CI 2.3 to 7.0). The gap holds in
  every third: own third +5.0 m, middle +3.6 m, attacking +5.7 m (Fig. 2b). Measuring debt
  against the team's average deviation instead of each player's gives +4.8 m.
- **Full-backs and wingers carry the debt.** Defensive midfielders are back within 0.8–1.1 m of
  their usual at 3 s; full-backs, wingers and wing-backs are 1.8–3.2 m away (Fig. 2c).
- **It is a team habit.** Team debt at 3 s correlates ρ = 0.66 between two halves of each
  team's matches; per player it is moderate (ρ = 0.32, 84 players), so players get a review
  list, not a league table (`outputs/defender_recovery.csv`).

### What did not work

- **Prediction on unseen matches is small.** Adding debt to a context model (where the ball was
  lost, players behind the ball, number of pressers) raises held-out R² from 0.064 to 0.081
  (gain +0.017, CI −0.005 to 0.038). Debt describes a real tendency; it does not forecast a
  single transition.
- **A snapshot cannot assign blame.** We tested the obvious next step: when a pass breaks a
  line, is the defender whose lane it crossed the one most out of his slot? Over 2,213 line
  breaks, he is the furthest out in his line 30.9% of the time. Chance is 32.6%, and the same
  rule at random organised moments gives 33.6%. Successful and failed breaks look the same.
  Blaming one defender from one frame is not supported, so we don't.
- **Recovery time per player is noisy** (split-half ρ = 0.07); debt at a fixed second is the
  stable measure.
- SkillCorner labels line breaks only in organised defence, so they can't be a transition
  outcome.

## Related work

Our slots are close to the "expected positions" of
[bchm513](https://github.com/bchm513/analytics_cup), and we build on transition work by
[DTAF](https://github.com/scoreadvise/defensive-transition-analysis-framework),
[DRED](https://github.com/ek-projects/defensive-re-expansion-debt),
[permyakov-andrew](https://github.com/permyakov-andrew/analytics_cup2026) and
[Mind the Gap](https://github.com/hadisotudeh/analytics_cup2). What we add: slots per player
learned from his own team's organised blocks, the time course after a loss, an outcome measured
after the predictor, and a placebo-tested negative on single-defender blame.

## Use it

```bash
git clone <this repo> && cd the-other-nine
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
make reproduce      # fetches the pinned data (needs git-lfs), runs 20 matches, about 5 min
make test           # unit tests on hand-built frames, no data needed
```

Every number in this README is in `outputs/results.json`, written by the run.

API: `load_match`, `team_shape` (slots, deviation, debt per frame), `match_transitions`,
`defender_recovery`, `match_breaks`. It needs only numpy, pandas and matplotlib, and works on any tracking data with team phases:
a natural function for kloppy or DataBallPy.

## Limitations

20 matches; off-camera tracking is extrapolated; a mid-match formation change blurs the slots;
ground conceded ignores sideways danger.

Data © SkillCorner, used under the Analytics Cup terms. Code under the MIT licence
([LICENSE.md](LICENSE.md)).
