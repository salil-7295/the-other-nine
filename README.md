# The other nine

**"Everybody back!" Every coach has shouted it. But whose run did you really need, and did he make it?**

![A coach shouts. One real player, twice: he comes back, he does not](docs/figures/everybody-back.png)

Every time a team loses the ball, `othernine` works out how much each player's run home is worth. It names who was needed most, and shows if he came. One match becomes one HTML page that works offline.

**[Watch the film](https://www.youtube.com/watch?v=2wKVdB7hGsw)** (3 minutes) · **[Open the demo](https://salil-7295.github.io/the-other-nine/)** (an invented match)

## One player, two moments

The picture shows a real match. Minute 16, Macarthur FC lose the ball. One man presses. Of the other nine, the right winger's run matters most. With him back home, the map reads 4.6% less danger. The next best run is worth 1.9%. He goes: 15 m from home, then 6 m three seconds later.

Minute 41, a similar run, worth 3.3%. This time 14 m, then 13 m.

## Why I made this

When I watch La Liga or the Premier League, the camera follows the man chasing the ball. I look at the other nine. Some of their runs seem vital, some don't. I work in analytics and I love football, so I wanted to find out which, and give a coach a name and a clip instead of a shout.

## Try it

Python 3.10 or newer, in a clean environment:

```bash
python -m venv env && source env/bin/activate    # Windows: env\Scripts\activate
pip install git+https://github.com/salil-7295/the-other-nine
othernine demo --open              # invented match, no download
othernine review 1996436 --open    # the match above: real data, 90 MB once
othernine matches                  # lists all 20 real matches
othernine check                    # my test, 900 MB once, then two minutes
```

## What's on the page

For every open-play loss: whose run was worth most, why him, and what he did. You also get

- two clips to show side by side: one where he went, one where he didn't
- a replay of every loss. Drag a player and see what changes
- a clip list for your video tool (Sportscode-style timeline, or spreadsheet)

## How it works

1. **Home** is where a player usually stands when his team is set in defence. It moves with the ball. I learn it from the match itself, player by player.
2. **Danger** is the best scoring chance (SkillCorner's EPV) the opponent gets in the next eight seconds.
3. **The map** is a regression on 8,148 possessions. It says how much danger goes with a defender in each place, with the ball, the chance at that moment and the attackers held fixed.
4. **Worth** is the difference on the map between where he stands when the ball is lost and where he could be after three seconds towards home, at 5 m/s.

My first version measured how far the whole team was from its usual shape. It added almost nothing to counting the men behind the ball, so I dropped it and looked at each man's run. The maths, and more dropped ideas: [docs/method.md](docs/method.md).

## What I found

I learned the map on ten matches, fixed [the rules of the test](docs/analysis-plan.md), then ran it once on ten others.

![Four findings on ten unseen matches](docs/figures/evidence.png)

1. **The map reads danger in matches it never saw** (8 of 10).
2. **The worth is about the right size.** For each 1% a run was worth, there was about 0.9% more danger while the man was away (range 0.4 to 1.4). Most of that comes from whether he is behind the ball.
3. **Distance sets the run. Worth hardly does.** The farther from home, the harder they run (10 of 10). The man needed most came back (5 m closer or more) one time in three. Among men 12 m or more away, he came 4.4 m closer, the others 4.5 m.
4. **On the map, level with the ball counts.** For a man still ahead of the ball, five metres back go with about 1.6% less danger. Once he is behind it, almost nothing changes.

I planned the first, and the distance part of the third, before the test. The rest I checked afterwards on the same matches, so trust it a little less.

## What didn't work

- **It reads danger no better than simpler methods,** like counting the men behind the ball. But a count can't tell you who.
- **It shows where danger is usually lower, not that the run causes it.** When men did run back, the danger didn't clearly drop. So use it to choose which clips to watch.

Every test, including the ones that failed: [docs/results.md](docs/results.md).

## Before you trust it

It doesn't know your plan. Maybe your striker was told to stay up. Even in good order, players are about 9 m from home. More than a third of the positions are estimates, marked on the page. One league, 20 matches.

## Build on it

Positions in metres, own goal at x = -52.5 ([all functions](https://salil-7295.github.io/the-other-nine/api/)):

```python
from othernine import ValueMap

value_map = ValueMap.load()
value_map.worth([20, 5], [6, 3], ball=[10, 12])     # 4.2: about 4% less danger
```

Your own match? [What the data needs](docs/your-data.md). Other providers come in through [kloppy](https://kloppy.pysport.org) (experimental):

```python
from othernine.adapters import from_kloppy      # pip install kloppy
from othernine.review import write_review

write_review(from_kloppy(dataset, losses=[(1, 312.4, "home"), (2, 95.0, "away")]), "review.html")
```

`othernine fit` learns the map again. [Ideas and fixes are welcome](https://github.com/salil-7295/the-other-nine/blob/main/CONTRIBUTING.md).

## References

1. [Umemoto & Fujii (2023)](https://blogarchive.statsbomb.com/uploads/2023/10/Evaluation-of-Team-Defense-Positioning-by-Computing-Counterfactuals-Using-StatsBomb-360-Data.pdf): moving defenders to better positions.
2. [Kim et al. (2025)](https://arxiv.org/abs/2512.10355): giving defenders credit for what they prevent.
3. [Llana et al. (2022)](https://arxiv.org/abs/2204.02313): what physical effort is worth.
4. [Gregory et al. (2024)](https://doi.org/10.1371/journal.pone.0308749): what fast runs are worth.
5. [Bauer & Anzer (2021)](https://link.springer.com/article/10.1007/s10618-021-00763-7): finding the press after a loss.

Full list: [docs/method.md](docs/method.md#literature).

## Data and licence

Only [SkillCorner Open Data](https://github.com/SkillCorner/opendata) (A-League 2024/25, 20 matches, MIT), fetched at a fixed revision, never stored here. Code: [MIT](LICENSE.md).
