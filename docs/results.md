# Results

The numbers in the tables come from `othernine check -o docs/results.json`, except the section on the runs themselves, which uses all 20 matches (`make level`). The rules of the planned test were written first: [analysis-plan.md](analysis-plan.md).

What the ten test matches were used for before: an earlier version of this project, which measured team shape, ran on all 20 matches. The map was not learned on the test matches, and they played no part in its form or in the rules. The planned test was run once, on 18 December 2026, with a script whose fingerprint was committed together with the plan. The same test was then rebuilt inside the package (`othernine check`) and gives the same numbers.

## The planned test

710 opponent possessions after 320 losses for P1 and S1 to S4. 288 losses with enough men to compare for P2, S5 and S6. Each result is the mean of ten match values with a 95% range. The third column counts the matches above zero.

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

There are 13 rows and no correction for that many. P1, the main question, would still just pass if its p value were multiplied by five, the rows of the two main questions. Two thresholds in the code are not in the plan: a loss counts for P2 only with at least six players who did not press, at least four of them on a spot the map knows.

## Looked at later, not in the plan

### Is the worth of one man's run right?

The planned test is about all twenty men together. The review names one man. So we asked, for 8,290 possessions of the ten test matches: take the man whose run home is worth most. Does its worth go with the danger that followed, when the ball, the attackers **and the other nine defenders** are held fixed? The rule was written down before running it, and it was rehearsed on the fitting matches.

| Question | Mean [95% range] | Matches above zero | p |
|---|---|---|---|
| The worth of one man's run, the other nine fixed | +0.038 [+0.019, +0.057] | 9 of 10 | 0.001 |
| The same within 10 s of a loss | +0.043 [+0.002, +0.083] | 8 of 10 | 0.041 |
| The same, men behind the ball fixed too | +0.012 [-0.006, +0.030] | 7 of 10 | 0.169 |
| % more danger for each 1% of worth | +0.915 [+0.431, +1.399] | 9 of 10 | 0.002 |

- **The size is about right.** For each 1% the map charges for him, the danger that followed was 0.9% higher (range 0.4 to 1.4).
- **Most of it is whether he is behind the ball.** With the number of men behind the ball held fixed too, the link is no longer clear.
- It is a link between positions and danger. It does not show that one run stops an attack.

### After a pass that was cut out

After the test we widened the review to passes that were cut out, because a coach counts those as losses too. The map was not changed. 1,882 possessions and 646 losses on the same ten matches:

| Question | Mean [95% range] | Matches above zero | p |
|---|---|---|---|
| The map reads danger | +0.12 [+0.04, +0.20] | 8 of 10 | 0.008 |
| Defenders alone, attackers fixed | +0.12 [+0.04, +0.21] | 8 of 10 | 0.008 |
| Defenders, men behind the ball fixed | +0.06 [0.00, +0.12] | 8 of 10 | 0.058 |
| Map minus pitch control | 0.00 [-0.10, +0.09] | 7 of 10 | 0.951 |
| Map minus headcount | 0.00 [-0.05, +0.06] | 5 of 10 | 0.863 |
| Speed follows worth (distance fixed) | -0.06 [-0.08, -0.04] | 0 of 10 | < 0.001 |
| Speed follows distance (worth fixed) | +0.26 [+0.22, +0.30] | 10 of 10 | < 0.001 |
| Getting closer to home follows worth | +0.03 [-0.01, +0.07] | 8 of 10 | 0.096 |
| Getting closer to home follows distance | +0.50 [+0.48, +0.52] | 10 of 10 | < 0.001 |

So it still reads danger after a pass is cut out, less clearly, and there it does not clearly add to the number of men behind the ball.

### What five metres back towards the own goal are worth

By where the man is when the ball is lost:

| | The map | A second map, learned on the test matches only |
|---|---|---|
| Ahead of the ball | +1.6% [+1.1, +2.1] | +1.4% [+1.0, +1.9] |
| Up to 10 m behind it | +0.1% [-0.4, +0.6] | +0.4% [0.0, +0.9] |
| Further back | -0.2% [-0.5, 0.0] | +0.1% [-0.1, +0.3] |

Plus means less danger. Range: the map learned again without each of its matches. Both maps show the same link between positions and danger. Neither tests what happens when a man is told to run.

### Do the runs themselves show it?

On the map, five metres back matter for a man ahead of the ball and hardly for a man behind it. That is about where men stand. So we asked the runs, without the map: when men ahead of the ball run back in the first three seconds, is there less danger from then until ten seconds after the loss? 1,316 losses of all 20 matches. Held fixed: the match, the number of men ahead of the ball, the ball at the loss and three seconds later, its speed, and the chance at the start of the possession running then. The rule was written down before the one run (clear, and below zero in at least 16 of 20 matches), but the repository cannot show that: rule and result were committed together.

Here plus means more danger.

| Change in danger | Mean [95% range] | Matches below zero | p |
|---|---|---|---|
| Five metres back by a man ahead of the ball | +1.0% [-0.4, +2.4] | 8 of 20 | 0.169 |
| Five metres back by a man behind the ball | -0.4% [-0.8, +0.1] | 13 of 20 | 0.088 |
| One more man back to where the ball was lost | +1.6% [-2.2, +5.4] | 8 of 20 | 0.396 |
| One more man ahead of the ball at the loss (not in the rule) | +5.1% [+2.5, +7.7] | 4 of 20 | 0.001 |

- **Not confirmed.** The runs do not show that getting back in line lowers the danger. The range even leaves out the 1.6% less that the map gives. The two are not measured the same way: here the attackers are not held fixed.
- One reason could be that men run back hardest when the danger is already growing. This check cannot separate the two.
- So "level with the ball counts" is what the map says about positions. It is not a proven effect of running.
- The last row was added after the run. Men caught ahead of the ball go with more danger. So the danger goes with where men stood when the ball was lost. With how they ran in the next three seconds we see no clear link.

### Would a simple rule name the same man?

The map ties with a count of the men behind the ball as a danger meter. A count says how many men are missing, not who. So we asked whether a rule without a map would pick the same man, in 813 losses with 8 men to choose from on average:

| Rule | Names the same man as the map | When the map has a clear winner |
|---|---|---|
| Farthest from home | 28% | 41% |
| Farthest ahead of the ball | 37% | 47% |
| Farthest from home among the men ahead of the ball | 40% | 55% |
| By chance | 12% | |

All rules choose among the men the map can judge. When none of them is ahead of the ball, the last rule takes the man farthest from home.

- **This shows a different choice, not a better one.** We have no proof that the map's man is the right one.
- **The choice is often close.** In 55% of losses the next man is less than one point behind. The review page then names him too.

### What players did

In 813 open-play losses of these ten matches, balls lost at the feet and passes cut out together:

- The run worth most belonged to a midfielder or a forward in 75% of losses.
- He was 15.5 m from home when the ball was lost and 12.2 m three seconds later. He came 5 m or more closer in 34%, and less than 1 m in 28%.
- He did not come back harder than others who were far out too. Among men 12 m or more from home he came 4.4 m closer in three seconds, the others 4.5 m (difference per match -0.2 m, range -0.6 to +0.2).
- 2.1 men per loss were ahead of the ball and did not press. 25% of them were level with the spot of the loss three seconds later.

## Read with care

- Positions went with less danger. That is not proof that a run lowers it: players run harder when they see danger.
- Part of "far from home, so he runs harder" is speed he already had when the ball was lost.
- Part of "far from home, so he comes closer" is built in: a man far away has more room to come closer. Speed does not have that problem, and it follows distance too, less strongly.
- Home is an area. Even in good order a player is about 9 m away from it.
- More than a third of the positions are estimates, because the broadcast camera did not show the player.
- Twenty matches, one league, one season.
