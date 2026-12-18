# The other nine

**You lose the ball. One or two players press. Of the other nine, whose run home matters most, and did he make it?**

`othernine` puts a price on every one of those runs and turns a match into a one-page review: one HTML file, no server, no internet.

![A real review: the same player, two similar chances to run home](docs/figures/review.png)

*Auckland FC v Macarthur FC. Same player, a similar run on offer. Once he came and got level with the ball, once he stayed.*

## Try it

Python 3.10 or newer, clean environment:

```bash
python -m venv env && source env/bin/activate    # Windows: env\Scripts\activate
pip install git+https://github.com/salil-7295/the-other-nine
othernine demo --open              # an invented match, downloads nothing
othernine review 1996436 --open    # a real one, fetches 90 MB once
```

Reproduce the results:

```bash
othernine check    # the test on ten unseen matches (fetches 900 MB once, then two minutes)
othernine fit      # learns the map again from its ten matches
```

## Why

After a loss, reviews look at the presser. The others hear "track back!". A coach has five minutes and needs three things: who was needed at home, did he come, and which clip shows it.

## What you get

- **Who got level.** How many men were caught ahead of the ball, and how many were level with it three seconds later.
- **Who was needed** in every loss, why, and what he did. Close calls are marked.
- **Two clips to show.** A similar run was on offer: one man went, one did not. The same man twice, if the match has such a pair.
- **Every loss on one chart,** with a replay. Move a player and see what changes.
- **The clip list for your video tool,** as a Sportscode-style timeline or a spreadsheet.

Set pieces and kick-offs are left out. Players the camera did not see are marked.

## How it works

1. **Home.** For each player we learn where he stands when his team defends in order, for every position of the ball. One small regression per player, from this match only.
2. **Worth.** A map, learned from real possessions, gives each defender a number for where he stands: how much danger goes with a man there. Danger is the best scoring chance (SkillCorner's EPV) in the next eight seconds. The ball, its speed, the chance at that moment and all ten attackers are held fixed. A run is worth the difference between its end and its start.
3. **The run on offer.** When the ball is lost, we price a firm run home for three seconds (5 m/s), with only what the player could know then.

Details and dropped ideas: [docs/method.md](docs/method.md).

## What we found

The map was learned on ten matches. We [wrote down the rules](docs/analysis-plan.md), then ran the test once on ten others.

![Four findings on ten unseen matches](docs/figures/evidence.png)

1. **The map reads danger in matches it never saw** (8 of 10).
2. **One man's price is about the right size.** Each 1% of price went with 0.9% more danger while he was away (range 0.4 to 1.4), with the ball and everybody else held fixed. *Checked afterwards.*
3. **Distance sets the run, worth does not.** Players come back harder when they are far from home (10 of 10). Among men equally far out, the one who matters most came 4.4 m, the rest 4.5 m.
4. **On the map, level with the ball is what counts.** Five metres back go with about 1.6% less danger for a man ahead of the ball, and next to nothing once he is behind it. Only one in four is level three seconds later. *Checked afterwards.*

1 and the first half of 3 were the planned test. The rest was looked at afterwards, on the same matches.

## What did not work

- As a danger meter, the map did **not** beat a simple pitch-control model or a count of the men behind the ball. What it adds is who and where.
- A simple rule is close, not the same. The best one we tried names the map's man in 40% of losses. That is a different choice, not proof of a better one.
- Speed has a slight link with worth, the wrong way round, so that prediction failed.
- The runs themselves do not confirm finding 4. Without the map, in 20 matches, men getting back level did not go with less danger. Nor did a man's extra effort.

All numbers, including the failed ones: [docs/results.md](docs/results.md).

## What it cannot tell you

It does not know your plan: a striker who stays up may be told to. It shows which positions went with less danger, not that a run would have stopped the attack. Home is an area: even in good order, players are about 9 m from it. About a third of the positions are estimates. One league, 20 matches: a number is a reason to look at the clip.

## Use it in your own code

The map takes plain positions, in metres, with the own goal at x = -52.5:

```python
from othernine import ValueMap

value_map = ValueMap.load()
value_map.worth([20, 5], [6, 3], ball=[10, 12])     # 4.2: about 4% less danger
```

Tracking from another provider comes in through [kloppy](https://kloppy.pysport.org), with your own list of losses (experimental):

```python
from othernine.adapters import from_kloppy
from othernine.review import write_review

write_review(from_kloppy(dataset, losses=[(1, 312.4, "home"), (2, 95.0, "away")]), "review.html")
```

## Close to this work

Value of a defender's position: Llana et al. (2022), Umemoto & Fujii (2023), DEFCON (Kim et al., 2025). Runs back after a loss: Gregory et al. (2024), Bauer & Anzer (2021), and in this competition `recovery-clock` (could he have been back in time?) and `first-rule` (press or protect?). Links: [docs/method.md](docs/method.md).

## Data and licence

Only [SkillCorner Open Data](https://github.com/SkillCorner/opendata) (A-League 2024/25, 20 matches, MIT), fetched from its source at a fixed revision. No data is stored here. Code: [MIT](LICENSE.md).
