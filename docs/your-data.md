# Which data it runs on

| You have | Run | What you get |
|---|---|---|
| Nothing yet | `othernine demo --open` | A report on an **invented** match. It comes with the package and needs no internet. |
| Nothing, but you want a real match | `othernine review 1996436 --open` | The full report on a **real** match. The data is downloaded once from [SkillCorner Open Data](https://github.com/SkillCorner/opendata) (about 90 MB). `othernine matches` lists all 20. |
| Your own SkillCorner matches | `OTHERNINE_DATA=/your/folder othernine review <match id>` | The full report on your match. |
| Tracking data from another provider | A few lines of Python, see below | The report, with a few gaps (experimental). |

Everyone who runs the first two commands gets the same report. The pictures in the README come from match 1996436.

## Your own SkillCorner matches

Put the four files of a match in one folder, with the same names and columns as SkillCorner's open data. No internet is needed.

```
your/folder/matches/<match id>/
    <match id>_match.json                       teams, players, positions, pitch size
    <match id>_tracking_extrapolated.jsonl      where everyone is, 10 times a second
    <match id>_dynamic_events.csv               who had the ball, who pressed, who lost it
    <match id>_phases_of_play.csv               set defence, set pieces
```

On Windows, set `OTHERNINE_DATA` first, then run the command.

## Another provider

[kloppy](https://kloppy.pysport.org) reads the files of many providers and turns them into one format. `othernine` starts from there.

**What the data must have**

- both teams, all players on the pitch, in both halves
- the position of each player and of the ball, at 10 pictures a second or more
- which player belongs to which team. Shirt numbers, names and positions are used if they are there

**What you should add:** your own list of lost balls. Each one is the half, the seconds since that half kicked off, and the team that lost it. For a pass that was cut out, take the moment the opponent has the ball.

```python
from kloppy import sportec                       # or the module of your provider
from othernine.adapters import from_kloppy
from othernine.review import write_review

dataset = sportec.load_tracking(meta_data="match.xml", raw_data="positions.xml")     # pip install kloppy
losses = [(1, 312.4, "home"), (2, 95.0, "away")]
write_review(from_kloppy(dataset, losses=losses), "review.html")
```

Without your list, `othernine` guesses the lost balls from the positions. Only a little more than half of its guesses are right, so the page then carries a warning.

**What is missing on that page:** shots, the score at each moment and the chance of a goal. Positions alone do not hold them.

**What was tested:** one open match each from Metrica and Sportec makes a complete page. How good the numbers are on their data is not measured, because the map was learned and tested on SkillCorner data only. Other providers that kloppy reads should work the same way, but nobody has tried them yet.
