# Results

Every number here comes from `othernine check -o docs/results.json`. The rules were written before the test: [analysis-plan.md](analysis-plan.md). The ten test matches were opened once, on 18 December 2026.

## The planned test

710 opponent possessions and 288 losses in ten matches the map never saw. Each result is the mean of ten match values with a 95% range. The third column counts the matches above zero.

| Question | Mean [95% range] | Matches above zero | p | Verdict by our own rule |
|---|---|---|---|---|
| **P1.** The map reads danger on matches it never saw | +0.20 [+0.06, +0.34] | 8 of 10 | 0.010 | **confirmed** |
| **P2.** Speed does not follow worth | -0.06 [-0.11, -0.01] | 2 of 10 | 0.035 | **not confirmed** |
| **P2.** Speed follows distance from home | +0.19 [+0.12, +0.25] | 10 of 10 | < 0.001 | **confirmed** |
| **P2.** Getting closer to home does not follow worth | +0.01 [-0.03, +0.05] | 5 of 10 | 0.739 | **confirmed** |
| **P2.** Getting closer to home follows distance | +0.37 [+0.32, +0.42] | 10 of 10 | < 0.001 | **confirmed** |
| S1. Defenders alone, attackers held fixed | +0.21 [+0.07, +0.35] | 8 of 10 | 0.009 | **confirmed** |
| S2. Defenders, number of men behind the ball held fixed | +0.12 [+0.04, +0.20] | 9 of 10 | 0.010 | **confirmed** |
| S3. Better than simplified pitch control | +0.08 [-0.04, +0.20] | 6 of 10 | 0.153 | **not confirmed** |
| S4. At least as good as counting men behind the ball | +0.01 [-0.06, +0.09] | 5 of 10 | 0.672 | **not confirmed** |
| S5. Metres back towards goal follow worth | +0.06 [+0.01, +0.11] | 8 of 10 | 0.019 | reported only |
| S6. Players on camera: speed and worth | -0.12 [-0.21, -0.02] | 1 of 10 | 0.021 | reported only |
| S6. Players on camera: closer to home and worth | +0.04 [-0.04, +0.12] | 8 of 10 | 0.295 | reported only |
| S7. A man's own extra run goes with less danger | -1.18 [-2.77, +0.42] | 4 of 10 | 0.131 | **not confirmed** |

In plain words:

- **The map works on new matches.** With the ball, its speed and the chance at that moment held fixed, the correlation with the danger that follows is +0.20. Explained variance goes from 0.44 to 0.48.
- **One of the four parts of P2 failed.** Speed has a small link with worth, in the wrong direction: at the same distance from home, men whose run is worth more run slightly slower. The range goes just past our limit of 0.10, so "no link" is not confirmed.
- **The map is not a better danger meter than simple ones.** On the ten fitting matches it beat both. On the test matches it did not. It ties with them, and it can say which man and where.
- **S7 failed.** We cannot show that a man's extra effort lowers the danger that follows.

## Looked at later, not in the plan

After the test we widened the review to passes that were cut out, because a coach counts those as losses too. The map was not changed. 1882 possessions and 646 losses on the same ten matches:

| Question | Mean [95% range] | Matches above zero | p |
|---|---|---|---|
| The map reads danger | +0.12 [+0.04, +0.20] | 8 of 10 | 0.008 |
| Defenders alone, attackers fixed | +0.12 [+0.04, +0.21] | 8 of 10 | 0.008 |
| Defenders, men behind the ball fixed | +0.06 [0.00, +0.12] | 8 of 10 | 0.058 |
| Map minus pitch control | 0.00 [-0.10, +0.09] | 7 of 10 | 0.951 |
| Map minus headcount | +0.00 [-0.05, +0.06] | 5 of 10 | 0.863 |
| Speed follows worth (distance fixed) | -0.06 [-0.08, -0.04] | 0 of 10 | < 0.001 |
| Speed follows distance (worth fixed) | +0.26 [+0.22, +0.30] | 10 of 10 | < 0.001 |
| Getting closer to home follows worth | +0.03 [-0.01, +0.07] | 8 of 10 | 0.096 |
| Getting closer to home follows distance | +0.50 [+0.48, +0.52] | 10 of 10 | < 0.001 |

So it still reads danger after a pass is cut out, less clearly, and there it adds little to the number of men behind the ball.

**What five metres back towards the own goal are worth**, by where the man is when the ball is lost:

| | The map | A second map, learned on the test matches only |
|---|---|---|
| Ahead of the ball | +1.6% [+1.1, +2.1] | +1.4% [+1.0, +1.9] |
| Up to 10 m behind it | +0.1% [-0.4, +0.6] | +0.4% [0.0, +0.9] |
| Further back | -0.2% [-0.5, 0.0] | +0.1% [-0.1, +0.3] |

Range: the map learned again without each of its matches.

**What players did** in 813 open-play losses of these ten matches:

- The run worth most belonged to a midfielder or a forward in 75% of losses.
- He was 15.5 m from home when the ball was lost and 12.2 m three seconds later. He came 5 m or more closer in 34%, and less than 1 m in 28%.
- 2.1 men per loss were ahead of the ball and did not press. 25% of them were level with the spot of the loss three seconds later.

## Read with care

- Positions went with less danger. That is not proof that a run lowers it: players run harder when they see danger.
- About a third of the positions are estimates, because the broadcast camera did not show the player.
- Twenty matches, one league, one season.
