# Changelog

## 0.2.0 (19 December 2026)

A new question and a new tool: what is each run home worth after the ball is lost?

- A value map for defenders, learned on ten matches and tested on ten others.
- `othernine review`: a match as one HTML page, with replay, "move a player", and clip lists (XML and CSV).
- `othernine demo` (an invented match, no download), `matches`, `check` (recomputes every published number) and `fit` (learn your own map).
- The page says why each man was named, and marks close calls.
- Two later checks: would a simple rule name the same man, and do the runs themselves show what the map says (they do not).
- Experimental: tracking data from other providers through kloppy.
- `ValueMap`, `price_runs` and the rest are typed and described in an [API reference](https://salil-7295.github.io/the-other-nine/api/).
- A damaged download or cache file is a clear message or is read again, instead of a traceback.
- Tested on Linux, macOS and Windows, Python 3.10 to 3.14, and with the oldest numpy and pandas allowed.
- Replaces the team-shape measure of 0.1. It added almost nothing to counting the men behind the ball (see docs/method.md).

## 0.1.0 (17 December 2026)

- First version: distance of the team from its usual shape after losing the ball.
