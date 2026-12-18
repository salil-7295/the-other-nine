# The other nine

**You lose the ball. One or two players press. Of the other nine, whose run home matters most, and did he make it?**

When a team loses the ball, we all watch the man who presses. The others get a shout: "everybody back!" But their runs are not worth the same, and a coach with five minutes needs a name and a clip.

`othernine` puts a price on every one of those runs and turns a match into one HTML page that works offline.

**[Open the demo](https://salil-7295.github.io/the-other-nine/)** (an invented match).

![A real review: the same player, two similar chances to run home](docs/figures/review.png)

*Auckland FC v Macarthur FC. Same player, similar run. The first time he got from 15 m to 6 m from home in three seconds. The second time, from 14 m to 13 m.*

## Try it

Python 3.10 or newer, in a clean environment:

```bash
python -m venv env && source env/bin/activate    # Windows: env\Scripts\activate
pip install git+https://github.com/salil-7295/the-other-nine
othernine demo --open              # the invented match, downloads nothing
othernine review 1996436 --open    # a real one, fetches 90 MB once
```

To check my results:

```bash
othernine check    # the test on ten unseen matches (fetches 900 MB once, then two minutes)
othernine fit      # learns the map again from its ten matches
```

## What's on the page

For every loss: the player whose run home was worth most, why him, and what he did. If someone else was close, the page names him too. You also get

- two clips to show side by side, one where the man went and one where he didn't (the same man, if the match has such a pair)
- a chart of every loss, with a replay. Drag a player and see what changes
- a clip list for your video tool, as a Sportscode-style timeline or a spreadsheet

Losses right after a set piece or kick-off are left out. Players the camera didn't see are marked.

## How it works

**Home** is where a player usually stands when his team is set in defence. It moves with the ball. I learn it from the match itself, player by player.

**Worth** comes from a map learned from real possessions. It says how much danger goes with a defender in each place, holding the ball, the chance at that moment and the attackers fixed. Danger is the best scoring chance (SkillCorner's EPV) in the next eight seconds. A run is worth the difference between where it starts and where it ends.

**The run** is three seconds towards home at 5 m/s, judged when the ball is lost, with only what the player could know then.

Details, and the ideas I threw away: [docs/method.md](docs/method.md).

## What I found

I learned the map on ten matches, [wrote down the rules](docs/analysis-plan.md), then tested it once on ten others.

![Four findings on ten unseen matches](docs/figures/evidence.png)

1. **The map reads danger in matches it never saw** (8 of 10).
2. **One man's price is about the right size.** Each 1% went with 0.9% more danger while he was away (range 0.4 to 1.4). Most of that is whether he is behind the ball.
3. **Distance sets the run. Worth hardly does.** The farther from home, the harder they run (10 of 10). But among men 12 m or more away, the one who mattered most came 4.4 m closer, the rest 4.5 m.
4. **On the map, level with the ball counts.** Five metres back go with about 1.6% less danger for a man ahead of the ball. Once he is behind it, next to nothing. Only one in four is back to where the ball was lost after three seconds.

The first, and the distance part of the third, were planned. I checked the rest afterwards, on the same matches. Trust it a little less.

## What didn't work

- The map reads danger no better than simple pitch control, or a count of the men behind the ball. It does give you a name and a place.
- The best simple rule I tried picks the same man in 40% of losses. I can't prove that the map's man is the better choice.
- I expected no link between speed and worth. There is a slight one, the wrong way round.
- I also looked at the runs without the map, in all 20 matches. Men getting back in line did not go with less danger. In the planned test, a man's extra effort didn't either.

All numbers, good and bad: [docs/results.md](docs/results.md).

## Before you trust it

It doesn't know your plan. Maybe your striker was told to stay up. It shows which positions went with less danger, not that a run would have stopped the attack. Even in good order, players are about 9 m from home. More than a third of the positions are estimates. One league, 20 matches. So a number is a reason to open the clip.

## Use it in your own code

Positions in metres, own goal at x = -52.5 ([all functions](https://salil-7295.github.io/the-other-nine/api/)):

```python
from othernine import ValueMap

value_map = ValueMap.load()
value_map.worth([20, 5], [6, 3], ball=[10, 12])     # 4.2: about 4% less danger
```

Other tracking data comes in through [kloppy](https://kloppy.pysport.org), with your own list of losses (experimental):

```python
from othernine.adapters import from_kloppy      # pip install kloppy
from othernine.review import write_review

# dataset: your match, loaded with kloppy
write_review(from_kloppy(dataset, losses=[(1, 312.4, "home"), (2, 95.0, "away")]), "review.html")
```

## Close to this work

The value of a defender's position: Llana et al. (2022), Umemoto & Fujii (2023), DEFCON (Kim et al., 2025). Running back after a loss: Gregory et al. (2024), Bauer & Anzer (2021). Links: [docs/method.md](docs/method.md).

## Data and licence

Only [SkillCorner Open Data](https://github.com/SkillCorner/opendata) (A-League 2024/25, 20 matches, MIT), fetched at a fixed revision, never stored here. Code: [MIT](LICENSE.md).
