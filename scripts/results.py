"""Write docs/results.md from docs/results.json and docs/level.json, so that no number is typed by hand."""

import json
import re
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"
PLAN = {
    "P1 the map reads danger on unseen matches": "**P1.** The map reads danger on matches it never saw",
    "P2 speed follows worth (distance fixed)": "**P2.** Speed does not follow worth",
    "P2 speed follows distance (worth fixed)": "**P2.** Speed follows distance from home",
    "P2 getting closer to home follows worth": "**P2.** Getting closer to home does not follow worth",
    "P2 getting closer to home follows distance": "**P2.** Getting closer to home follows distance",
    "S1 defenders alone, attackers fixed": "S1. Defenders alone, attackers held fixed",
    "S2 defenders, men behind the ball fixed": "S2. Defenders, number of men behind the ball held fixed",
    "S3 map minus pitch control": "S3. Better than simplified pitch control",
    "S4 map minus headcount": "S4. At least as good as counting men behind the ball",
    "S5 metres back follow worth": "S5. Metres back towards goal follow worth",
    "S6 on camera: speed follows worth": "S6. Players on camera: speed and worth",
    "S6 on camera: closer follows worth": "S6. Players on camera: closer to home and worth",
    "S7 a man's own extra run": "S7. A man's own extra run goes with less danger"}
VERDICT = {True: "**confirmed**", False: "**not confirmed**", None: "reported only"}
TEXT = """# Results

The numbers in the tables come from `othernine check -o docs/results.json`, except the section on the runs themselves, which uses all 20 matches (`make level`). The rules of the planned test were written first: [analysis-plan.md](analysis-plan.md).

What the ten test matches were used for before: an earlier version of this project, which measured team shape, ran on all 20 matches. The map was not learned on the test matches, and they played no part in its form or in the rules. The planned test was run once, on 18 December 2026, with a script whose fingerprint was committed together with the plan. The same test was then rebuilt inside the package (`othernine check`) and gives the same numbers.

## The planned test

{possessions_after_a_loss} opponent possessions after {losses_before_them} losses for P1 and S1 to S4. {losses} losses with enough men to compare for P2, S5 and S6. Each result is the mean of ten match values with a 95% range. The third column counts the matches above zero.

| Question | Mean [95% range] | Matches above zero | p | Verdict by our own rule |
|---|---|---|---|---|
{plan}

In plain words:

- **The map works on new matches.** With the ball, its speed and the chance at that moment held fixed, the correlation with the danger that follows is {p1:+.2f}. Explained variance goes from {r2_without:.2f} to {r2_with:.2f}.
- **One of the four parts of P2 failed.** Speed has a small link with worth, in the wrong direction: at the same distance from home, men whose run is worth more run slightly slower. The range goes just past our limit of 0.10, so "no link" is not confirmed.
- **The map is not a better danger meter than simple ones.** On the ten fitting matches it beat both. On the test matches it did not. It ties with them, and it can say which man and where.
- **S7 failed.** We cannot show that a man's extra effort lowers the danger that follows.

There are 13 rows and no correction for that many. P1, the main question, would still just pass if its p value were multiplied by five, the rows of the two main questions. Two thresholds in the code are not in the plan: a loss counts for P2 only with at least six players who did not press, at least four of them on a spot the map knows.

## Looked at later, not in the plan

### Is the worth of one man's run right?

The planned test is about all twenty men together. The review names one man. So we asked, for {one_n} possessions of the ten test matches: take the man whose run home is worth most. Does its worth go with the danger that followed, when the ball, the attackers **and the other nine defenders** are held fixed? The rule was written down before running it, and it was rehearsed on the fitting matches.

| Question | Mean [95% range] | Matches above zero | p |
|---|---|---|---|
{one}

- **The size is about right.** For each 1% the map charges for him, the danger that followed was {size:.1f}% higher (range {size_low:.1f} to {size_high:.1f}).
- **Most of it is whether he is behind the ball.** With the number of men behind the ball held fixed too, the link is no longer clear.
- It is a link between positions and danger. It does not show that one run stops an attack.

### After a pass that was cut out

After the test we widened the review to passes that were cut out, because a coach counts those as losses too. The map was not changed. {later_n} possessions and {later_losses} losses on the same ten matches:

| Question | Mean [95% range] | Matches above zero | p |
|---|---|---|---|
{later}

So it still reads danger after a pass is cut out, less clearly, and there it does not clearly add to the number of men behind the ball.

### What five metres back towards the own goal are worth

By where the man is when the ball is lost:

| | The map | A second map, learned on the test matches only |
|---|---|---|
{metres}

Plus means less danger. Range: the map learned again without each of its matches. Both maps show the same link between positions and danger. Neither tests what happens when a man is told to run.

### Do the runs themselves show it?

On the map, five metres back matter for a man ahead of the ball and hardly for a man behind it. That is about where men stand. So we asked the runs, without the map: when men ahead of the ball run back in the first three seconds, is there less danger from then until ten seconds after the loss? {level_losses:,} losses of all 20 matches. Held fixed: the match, the number of men ahead of the ball, the ball at the loss and three seconds later, its speed, and the chance at the start of the possession running then. The rule was written down before the one run (clear, and below zero in at least 16 of 20 matches), but the repository cannot show that: rule and result were committed together.

Here plus means more danger.

| Change in danger | Mean [95% range] | Matches below zero | p |
|---|---|---|---|
{level_rows}

- **Not confirmed.** The runs do not show that getting back in line lowers the danger. The range even leaves out the 1.6% less that the map gives. The two are not measured the same way: here the attackers are not held fixed.
- One reason could be that men run back hardest when the danger is already growing. This check cannot separate the two.
- So "level with the ball counts" is what the map says about positions. It is not a proven effect of running.
- The last row was added after the run. Men caught ahead of the ball go with more danger. So the danger goes with where men stood when the ball was lost. With how they ran in the next three seconds we see no clear link.

### Would a simple rule name the same man?

The map ties with a count of the men behind the ball as a danger meter. A count says how many men are missing, not who. So we asked whether a rule without a map would pick the same man, in {rule_losses} losses with {rule_men:.0f} men to choose from on average:

| Rule | Names the same man as the map | When the map has a clear winner |
|---|---|---|
{rules}
| By chance | {by_chance:.0%} | |

All rules choose among the men the map can judge. When none of them is ahead of the ball, the last rule takes the man farthest from home.

- **This shows a different choice, not a better one.** We have no proof that the map's man is the right one.
- **The choice is often close.** In {close:.0%} of losses the next man is less than one point behind. The review page then names him too.

### What players did

In {reviewed} open-play losses of these ten matches, balls lost at the feet and passes cut out together:

- The run worth most belonged to a midfielder or a forward in {upfield:.0%} of losses.
- He was {home_then} m from home when the ball was lost and {home_after} m three seconds later. He came 5 m or more closer in {came:.0%}, and less than 1 m in {stayed:.0%}.
- He did not come back harder than others who were far out too. Among men 12 m or more from home he came {closer:.1f} m closer in three seconds, the others {others:.1f} m (difference per match {gap:+.1f} m, range {gap_low:+.1f} to {gap_high:+.1f}).
- {ahead:.1f} men per loss were ahead of the ball and did not press. {level:.0%} of them were level with the spot of the loss three seconds later.

## Read with care

- Positions went with less danger. That is not proof that a run lowers it: players run harder when they see danger.
- Part of "far from home, so he runs harder" is speed he already had when the ball was lost.
- Part of "far from home, so he comes closer" is built in: a man far away has more room to come closer. Speed does not have that problem, and it follows distance too, less strongly.
- Home is an area. Even in good order a player is about 9 m away from it.
- More than a third of the positions are estimates, because the broadcast camera did not show the player.
- Twenty matches, one league, one season.
"""


def row(name: str, v: dict, verdict: bool = False, d: int = 2) -> str:
    p = "< 0.001" if v["p"] < .001 else f"{v['p']:.3f}"
    cells = [name, f"{v['mean']:+.{d}f} [{v['low']:+.{d}f}, {v['high']:+.{d}f}]",
             f"{v['positive']} of {v['matches']}", p] + [VERDICT[v["confirmed"]]] * verdict
    return f"| {' | '.join(cells)} |"


def main():
    r = json.loads((DOCS / "results.json").read_text(encoding="utf-8"))
    one, later, far, review = r["one_man"], r["later"], r["same_distance"], r["review"]
    rules, runs = r["simple_rules"], json.loads((DOCS / "level.json").read_text(encoding="utf-8"))
    size, (first, second) = one["% more danger for each 1% of worth"], r["five_metres_back"].values()
    worth = lambda v: f"{v['worth']:+.1f}% [{v['low']:+.1f}, {v['high']:+.1f}]"
    plain = lambda name: name.split(" ", 1)[1][0].upper() + name.split(" ", 1)[1][1:]
    text = TEXT.format(
        **{k: r[k] for k in ("possessions_after_a_loss", "losses_before_them", "losses")},
        plan="\n".join(row(PLAN[k], v, True) for k, v in {**r["primary"], **r["secondary"]}.items()),
        p1=r["primary"]["P1 the map reads danger on unseen matches"]["mean"],
        r2_without=r["r2"]["ball_and_epv"], r2_with=r["r2"]["with_the_map"],
        one_n=f"{one['possessions']:,}",
        one="\n".join(row(k, v, d=3) for k, v in one.items() if isinstance(v, dict)),
        size=size["mean"], size_low=size["low"], size_high=size["high"],
        later_n=f"{later['possessions']:,}", later_losses=later["losses"],
        later="\n".join(row(plain(k), v) for k, v in later.items()
                        if isinstance(v, dict) and "mean" in v),
        metres="\n".join(f"| {k[0].upper() + k[1:]} | {worth(first[k])} | {worth(second[k])} |"
                         for k in first if k != "curve"),
        level_losses=runs["losses"],
        level_rows="\n".join(f"| {k} | {v['mean']:+.1f}% [{v['low']:+.1f}, {v['high']:+.1f}] | "
                             f"{v['matches'] - v['positive']} of {v['matches']} | {v['p']:.3f} |"
                             for k, v in runs["looks"].items()),
        rule_losses=rules["losses"], rule_men=rules["men"], by_chance=rules["by_chance"],
        close=rules["close_calls"],
        rules="\n".join(f"| {k} | {v['all']:.0%} | {v['clear']:.0%} |"
                        for k, v in rules["same_man"].items()),
        reviewed=review["losses"], closer=far["closer"], others=far["others_closer"],
        gap=far["difference"]["mean"], gap_low=far["difference"]["low"],
        gap_high=far["difference"]["high"],
        **{k: review[k] for k in ("upfield", "home_then", "home_after", "came", "stayed", "ahead",
                                  "level")})
    text = re.sub(r"[-+](0\.0+)(?=[\],% ])", r"\1", text)                       # no "-0.00"
    (DOCS / "results.md").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
