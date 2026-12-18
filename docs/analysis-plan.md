# What was tested, and the rules, written before the test

Written and committed on 18 December 2026 before any number below was computed on the ten test matches.

## Data

SkillCorner Open Data, commit `4340d27`: 20 A-League matches of 2024/25.

- **Fitting matches (10):** the ten that were public from the start: 1886347, 1899585, 1925299, 1953632, 1996435, 2006229, 2011166, 2013725, 2015213, 2017461.
- **Test matches (10):** the ten SkillCorner added on 8 September 2026: 1874553, 1927964, 1959846, 1986691, 1996436, 2006363, 2007448, 2007721, 2010085, 2016236.

An earlier version of this project measured team shape on all 20 matches. The test matches were never used to fit the value map, to choose its form, or to choose these rules.

## The map

`src/othernine/models/valuemap.json`, made by `ValueMap.fit` on the ten fitting matches. It is frozen in the same commit as this file. The package ships exactly this map.

- One row per open-play opponent possession.
- Outcome: the log of the highest EPV the opponent reaches in the next 8 seconds.
- Held fixed: ball position (polynomial), ball speed, EPV at the start of the possession, and the ten attackers.

## Rules

Every quantity is computed once per match. A result is the mean of ten match values with a 95% t interval (9 degrees of freedom).

- **"Confirmed"** for a direction: p < 0.05 (two-sided) and the same sign in at least 8 of 10 matches.
- **"Confirmed"** for "no meaningful link": the whole interval lies inside ±0.10.
- Anything else is reported as "not confirmed".

### Primary 1: the map works on matches it has never seen

Possessions that start 0 to 10 seconds after a loss. Within each match: the correlation between the map's reading (all defenders plus all attackers) and the log danger left over after the ball-and-EPV model, with ball x, ball |y|, ball speed and EPV held fixed. Expected: positive.

### Primary 2: players run by distance, not by worth

The first 3 seconds after each loss in which the opponent really took the ball. Players who press are left out.

- Worth of a man's run = map value where he stands at the loss minus map value after running towards his usual spot at 5 m/s for 3 seconds, with the ball where it was lost. So it uses only what was known at that moment.
- Within each loss everything is ranked. His speed over the 3 seconds is regressed on the rank of the worth and the rank of the distance together. The same is done for the metres he got closer to his usual spot.
- Expected: the worth coefficient lies inside ±0.10 for both measures, and the distance coefficient is positive for both.
- Only positions where the map had data count.

### Secondary

- S1: the defender part alone, with the attackers' part held fixed (positive).
- S2: the defender part, with the number of men behind the ball held fixed (positive).
- S3: the map beats a simplified pitch-control model (positive difference).
- S4: the map is at least as good as the number of men behind the ball (lower end of the interval above −0.05).
- S5: metres run back towards goal, as in Primary 2 (reported, no pass mark).
- S6: Primary 2 with only players the camera saw for at least 80% of the 3 seconds (reported, no pass mark).
- S7: the part of a run that goes beyond how the rest of the block moved goes with less danger (negative slope).

### Described only, no pass mark

Who has the run worth most, by position; worth per 10 metres by position, before and after taking out the movement of the block; the first 5 seconds in place of 3.

## What this cannot show

The test says which positions went with less danger. It does not say that a run caused less danger: players also run harder when the danger is greater. On the fitting matches, the effort of the man whose run is worth most did not go with less danger afterwards. So the worth of a run is a reading of the map, not a proven effect.
