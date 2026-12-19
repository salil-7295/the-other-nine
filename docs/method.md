# Method

## The value map

One row is one open-play possession of the opponent. The outcome is the log of the highest EPV (SkillCorner's chance that the possession ends in a goal) he reaches in the next eight seconds.

```
log danger = f(ball position, ball speed, EPV now, EPV now squared)
           + sum over the ten defenders  of g(where he stands)
           + sum over the ten attackers  of h(where he stands)
```

- **Where he stands** is measured from the ball: metres along the line from the ball to the own goal, and metres across it towards the middle of the pitch. Left and right share one map.
- **g and h** are smooth surfaces: 132 bell-shaped bumps, 8 m wide and 8 m apart. Their weights are learned by ridge regression (penalty 3,000), together with the ball and EPV part, on 8,148 possessions from ten matches.
- Because danger is on the log scale, a difference of 0.05 is about 5% less danger. A 4.0% chance becomes 3.8%.
- **Silence.** Where the fitting data almost never had a defender (the rarest 5% of places), the map gives no number.
- **Range.** The map is learned ten more times, each time without one match. The range shown next to a number says how far it moves (jackknife, t with 9 degrees of freedom).
- **One man's number.** The map is learned from all twenty men together. Whether the part of a single man means anything was checked afterwards: with the other nine defenders held fixed, 1% of worth went with 0.9% more danger in matches the map never saw ([results](results.md)). Most of it is whether he is behind the ball.

The sum form is a choice. It cannot say "these two cover for each other". In return every man has his own number, and the whole map is 132 weights you can print.

## Home

For every outfield player, one ridge regression of his position on the ball position (x, y, their squares and product), learned from his own team's low, medium and high blocks in that match. A player needs 30 seconds of organised defending. Home is an area, not a spot on the grass: even when his team defends in order, a player is 9 m away from it on average (10 m in parts of the match the regression did not see).

## The run on offer and the run made

- **On offer:** from where he stands when the ball is lost, three seconds towards home at 5 m/s, or less if home is closer. Judged with the ball where it was lost.
- **Made:** from the same start to where he really was three seconds later, judged the same way.
- **The run worth most** is the largest one on offer among the players who do not press. Pressing is SkillCorner's on-ball engagement within the three seconds.

By construction, men high up the pitch have the most to give. So "it is usually a midfielder or a forward" is a description, not a discovery. And the largest of eight or so numbers is a little too large on average: read the order, and the range, more than the last decimal. Nearly half of all runs home are worth nothing or less.

## Why not a simple rule?

Because a rule and the map choose different men. The best rule we tried, "the man farthest from home among those ahead of the ball", names the map's man in 40% of losses ([results](results.md)). An example, not evidence: Auckland FC v Central Coast Mariners, 28:29 (`othernine review 2007721`, then add `#1.15` to the address). N. Moreno is the farthest from home (24 m) and the farthest ahead of the ball (9 m). But he is in the middle, and the ball is on the other wing. L. Rogerson is nearly as far away (21 m from home, 9 m ahead) on the side of the ball. On the map their runs are worth 3.4% and 9.8%.

This shows what the map adds. It does not show that its man is the better choice, and in 55% of losses the next man is less than one point behind. The page then says "close call".

## Which losses

A player loses the ball at his feet, or his pass is cut out, with the ball staying in play. The opponent must really have it (a possession of a second, or a pass), for at least three seconds and without a shot in that time. Losses within 15 seconds of a kick-off, corner, free kick or penalty are left out, because nobody is where open play puts him. This last rule was added after the test, for the review only.

## Data from other providers (experimental)

`othernine.adapters.from_kloppy` turns a [kloppy](https://kloppy.pysport.org) tracking dataset into a match. Give it your own list of losses, or let it guess them from the positions. Guessing finds about 70% of the losses in SkillCorner's events, and a little more than half of what it finds is in them. So a page made that way carries a warning, and shots are not shown. It was measured on SkillCorner data only.

The page was also made from one open match each from Metrica and Sportec. It works with both, and leaves out what the data does not say, such as names or positions. How good the numbers are on their data is not measured.

## What we tried and dropped (on the ten fitting matches)

- **Distance from the usual shape.** This was the first version of the project. It adds almost nothing to the number of men behind the ball.
- **Reaction time, speed or direction as a player's habit.** Too noisy to name a player (reliability 0.0 to 0.2).
- **"The next pass goes to the costliest hole."** It does not.

## Two simpler models to compare with

A simplified pitch control and the number of men behind the ball, in `baselines.py`. Both were fitted on the same ten matches, next to the same ball and EPV part, by the script that ran the planned test. The file in the package was added after it; fitting it again from the ten matches gives the same numbers. On the test matches both read danger as well as the map does. They cannot say what one man's run is worth.

## Literature

- Llana, Burriel, Madrero, Fernández (2022). [Is it worth the effort? Understanding and contextualizing physical metrics in soccer](https://arxiv.org/abs/2204.02313). Puts a value on physical effort; the closest in spirit and in name.
- Gregory, Robertson, Aughey, Spencer, Alexander (2024). [Assigning goal-probability value to high intensity runs in football](https://doi.org/10.1371/journal.pone.0308749). Values fast runs, also without the ball, by the change of the whole team's situation.
- Umemoto, Fujii (2023). [Evaluation of team defense positioning by computing counterfactuals using StatsBomb 360 data](https://blogarchive.statsbomb.com/uploads/2023/10/Evaluation-of-Team-Defense-Positioning-by-Computing-Counterfactuals-Using-StatsBomb-360-Data.pdf). Moves defenders to better positions.
- Kim et al. (2025). [Better Prevent than Tackle: Valuing Defense in Soccer Based on Graph Neural Networks](https://arxiv.org/abs/2512.10355) (DEFCON). Credits defenders for what they prevent.
- Bischofberger et al. (2026). [Blame is easier than praise: Measuring off-ball defensive performance in football](https://arxiv.org/abs/2606.19931).
- Groom et al. (2026). [A Machine Learning Framework for Off Ball Defensive Role and Performance Evaluation in Football](https://arxiv.org/abs/2601.00748).
- Bauer, Anzer (2021). [Data-driven detection of counterpressing in professional football](https://link.springer.com/article/10.1007/s10618-021-00763-7).
- Dash et al. (2025). [Prediction-based evaluation of back-four defense with spatial control in soccer](https://arxiv.org/abs/2511.06191). Looks at the seconds after a loss.
- Other open projects on nearby questions: [recovery-clock](https://github.com/sunggatalimbetov/recovery-clock) (which defenders could have been goal side in time) and [first-rule](https://github.com/ShubhamTanna/first-rule) (press or protect after a turnover).
