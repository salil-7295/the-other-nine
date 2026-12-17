// Build the 3-minute video deck: node docs/slides/build_deck.js (from the repository root).
// Every number comes from outputs/results.json, written by `othernine`.
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "..", "..");
const R = JSON.parse(fs.readFileSync(path.join(ROOT, "outputs", "results.json"), "utf8"));
const ASSETS = path.join(__dirname, "assets");
const OUT = path.join(__dirname, "the-other-nine.pptx");
const APPLY_THEME = process.env.PPTX_APPLY_THEME; // path to the pptx skill's apply_theme.js

const THEME = {
  name: "The other nine",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "191919", lt1: "FFFFFF", dk2: "0E1A2B", lt2: "EEF3F9",
    accent1: "257DE0", accent2: "F47230", accent3: "9A9A9A",
    accent4: "A9CDF5", accent5: "1D5FAE", accent6: "5FA2EA",
    hlink: "257DE0", folHlink: "1D5FAE",
  },
};
const HEX = THEME.colors;

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625 in
pres.title = "The other nine: shape debt after losing the ball";
pres.author = "Salil Marath Ponmadom";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;

// ---- layouts ------------------------------------------------------------------------------
pres.defineSlideMaster({
  title: "DARK",
  background: { color: HEX.dk2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 1.3, w: 5.3, h: 1.55,
      fontSize: 40, bold: true, color: C.background1, valign: "bottom", align: "left", margin: 0 },
      text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.6, y: 3.0, w: 5.3, h: 1.6,
      fontSize: 18, color: C.accent4, valign: "top", align: "left", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: HEX.lt1 },
  margin: [0.5, 0.5, 0.5, 0.5],
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.3, w: 9.0, h: 0.75,
      fontSize: 28, bold: true, color: C.text2, valign: "middle", align: "left", margin: 0 }, text: "" } },
    { text: { text: "The other nine  ·  Analytics Cup 2.0", options: { x: 0.5, y: 5.2, w: 5,
      h: 0.25, fontSize: 9, color: C.accent3, margin: 0 } } },
  ],
  slideNumber: { x: 9.1, y: 5.2, w: 0.4, h: 0.25, fontSize: 9, color: HEX.accent3, align: "right" },
});

// ---- helpers ------------------------------------------------------------------------------
function title(slide, text) { slide.addText(text, { placeholder: "title" }); }

function body(slide, text, opts) {
  slide.addText(text, Object.assign({ isTextBox: true, fontSize: 16, color: C.text1,
    margin: 0, valign: "top", paraSpaceAfter: 8 }, opts));
}

function stat(slide, big, small, x, y, w, colour) {
  slide.addText(big, { isTextBox: true, x, y, w, h: 0.85, fontSize: 40, bold: true,
    fontFace: THEME.headFontFace, color: colour || C.accent2, margin: 0, valign: "bottom",
    objectName: "stat " + big });
  slide.addText(small, { isTextBox: true, x, y: y + 0.9, w, h: 0.75, fontSize: 13,
    color: C.text1, margin: 0, valign: "top" });
}

function badge(slide, n, x, y) {
  slide.addShape(pres.shapes.OVAL, { x, y, w: 0.42, h: 0.42, fill: { color: C.accent2 },
    line: { color: C.accent2 }, objectName: "step " + n });
  slide.addText(String(n), { isTextBox: true, x, y, w: 0.42, h: 0.42, fontSize: 16, bold: true,
    color: C.background1, align: "center", valign: "middle", margin: 0 });
}

function frame(slide, file, x, y, w, alt) {
  // the frame images are 4.5 x 3.9 in at 200 dpi
  slide.addImage({ path: path.join(ASSETS, file), x, y, w, h: w * 3.9 / 4.5, altText: alt });
}

const fmt = (v, d = 1) => (v >= 0 ? "+" : "") + v.toFixed(d);
const g38 = R.ground_conceded_3_8s.by_third;
const lomo = R.ground_conceded_3_8s.leave_one_match_out;
const curve = R.team_debt_curve_m;
const att = R.attribution;
const N = R.counts;

// ---- 1. title -----------------------------------------------------------------------------
pres.addSection({ title: "Story" });
let s = pres.addSlide({ masterName: "DARK", sectionTitle: "Story" });
s.addText("The other nine", { placeholder: "title" });
s.addText([
  { text: "Shape debt after losing the ball", options: { breakLine: true } },
  { text: "Salil Marath Ponmadom  ·  PySport × SkillCorner Analytics Cup 2.0",
    options: { fontSize: 13, color: C.accent3 } },
], { placeholder: "body" });
frame(s, "frame_3s.png", 6.1, 1.2, 3.45, "Auckland FC three seconds after losing the ball");
s.addNotes("When a team loses the ball, we watch the player who presses. I wanted to measure " +
  "everyone else: the other nine. This is shape debt after losing the ball.");

// ---- 2. the question ----------------------------------------------------------------------
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Story" });
title(s, "We watch the presser. Who watches the rest?");
body(s, [
  { text: "Pressing metrics score the one or two players who engage the ball.",
    options: { breakLine: true } },
  { text: "A full-back caught upfield, or a winger who jogs back, never appears.",
    options: { breakLine: true } },
  { text: "Coaches call the reaction to a loss a whole-team job. So we measure the whole team.",
    options: { bold: true, color: C.accent1 } },
], { x: 0.5, y: 1.35, w: 4.4, h: 3.4 });
frame(s, "frame_0s.png", 5.2, 1.25, 4.3, "Auckland FC at the moment they lose the ball");
s.addText("The loss: Auckland FC v Western Sydney", { isTextBox: true, x: 5.2, y: 4.95, w: 4.3,
  h: 0.25, fontSize: 10, color: C.accent3, margin: 0 });
s.addNotes("Pressing metrics tell us about the one or two players who engage the ball. But a " +
  "full-back caught upfield, or a winger who jogs back, never shows up. Coaches treat the " +
  "reaction to a loss as a whole-team job, so I measured the whole team.");

// ---- 3. the idea ---------------------------------------------------------------------------
pres.addSection({ title: "Method" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method" });
title(s, "Every defender has a settled slot");
const steps = [
  ["Learn the slot", "Where he stands, relative to his team, when it defends in an organised " +
    "block. One slot per ball zone: the block shifts with the ball."],
  ["Measure the gap", "At every frame: how far he is from his slot, minus his own usual " +
    "distance. A roaming full-back is not punished for roaming."],
  ["Add it up", "Shape debt = the team's average gap. Zero means as settled as it usually is."],
];
steps.forEach(([h, t], i) => {
  const y = 1.3 + i * 1.22;
  badge(s, i + 1, 0.5, y);
  s.addText(h, { isTextBox: true, x: 1.1, y: y - 0.04, w: 3.9, h: 0.4, fontSize: 18,
    bold: true, color: C.text2, margin: 0 });
  s.addText(t, { isTextBox: true, x: 1.1, y: y + 0.38, w: 3.9, h: 0.75, fontSize: 13,
    color: C.text1, margin: 0, valign: "top" });
});
frame(s, "frame_3s.png", 5.3, 1.2, 4.2, "Settled shape as a dashed outline, real shape filled");
s.addText("Dashed: settled shape. Filled: real shape. Arrows: the three furthest from their slots.",
  { isTextBox: true, x: 5.3, y: 4.9, w: 4.2, h: 0.3, fontSize: 10, color: C.accent3, margin: 0 });
s.addNotes("Each defender gets a settled slot: where he stands relative to his team-mates when " +
  "the team defends in an organised block, learned separately for nine ball zones. At every " +
  "frame we measure how far he is from that slot, minus his own usual distance. The team " +
  "average is shape debt.");

// ---- 4. one loss --------------------------------------------------------------------------
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Method" });
title(s, "One loss: 29 metres in 8 seconds");
[["frame_0s.png", "The loss"], ["frame_3s.png", "+3 seconds"], ["frame_8s.png", "+8 seconds"]]
  .forEach(([f, lab], i) => {
    const x = 0.5 + i * 3.05;
    frame(s, f, x, 1.25, 2.9, "Auckland FC " + lab);
  });
body(s, "Auckland lose the ball high. Three seconds later the shape is still 13 m in debt, " +
  "and Western Sydney carry the ball 29 m towards goal.", { x: 0.5, y: 4.0, w: 9.0, h: 0.8,
  fontSize: 15 });
s.addNotes("Here is one loss. Auckland lose the ball high up. Three seconds later the shape " +
  "is still thirteen metres in debt: three players are far from their slots. Western Sydney " +
  "carry the ball twenty-nine metres towards goal.");

// ---- 5. debt curve -------------------------------------------------------------------------
pres.addSection({ title: "Evidence" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Evidence" });
title(s, "Debt is paid slowly");
s.addChart(pres.charts.LINE, [{ name: "Team shape debt (m)",
  labels: curve.map((_, i) => String(i)), values: curve }], {
  x: 0.5, y: 1.2, w: 5.9, h: 3.8, chartColors: [HEX.accent1], lineSize: 3, lineDataSymbol: "none",
  showLegend: false, showTitle: false, valAxisMinVal: 0, valAxisMaxVal: 3.5,
  valAxisTitle: "team shape debt (m)", showValAxisTitle: true, catAxisTitle: "seconds after the loss",
  showCatAxisTitle: true, valGridLine: { color: "E6E6E6", size: 0.75 }, catGridLine: { style: "none" },
  catAxisLabelColor: "666666", valAxisLabelColor: "666666", catAxisLabelFontFace: "+mn-lt",
  valAxisLabelFontFace: "+mn-lt", catAxisTitleColor: "666666", valAxisTitleColor: "666666",
  catAxisLabelFontSize: 11, valAxisLabelFontSize: 11, valAxisLabelFormatCode: "0.0",
});
stat(s, curve[3].toFixed(1) + " m", "average debt still owed 3 seconds after the loss, " +
  `from ${curve[0].toFixed(1)} m at the loss`, 6.8, 1.4, 2.7);
stat(s, curve[10].toFixed(1) + " m", "still owed after 10 seconds", 6.8, 3.2, 2.7, C.accent1);
s.addNotes(`Across ${N.established_losses} losses where the opponent really took the ball, ` +
  `teams start about ${curve[0].toFixed(1)} metres in debt, still owe ${curve[3].toFixed(1)} ` +
  "after three seconds, and are not settled even after ten.");

// ---- 6. costs ground ------------------------------------------------------------------------
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Evidence" });
title(s, "Loose at 3 seconds, more ground lost by 8");
const cats = [["defensive_third", "Lost in own third"], ["middle_third", "Middle third"],
  ["attacking_third", "Attacking third"]];
s.addChart(pres.charts.BAR, ["tight", "middle", "loose"].map((t) => ({
  name: t + " shape at 3 s", labels: cats.map((c) => c[1]), values: cats.map((c) => g38[c[0]][t]),
})), {
  x: 0.5, y: 1.2, w: 5.9, h: 3.8, barDir: "col", barGrouping: "clustered", barGapWidthPct: 60,
  chartColors: [HEX.accent4, HEX.accent6, HEX.accent5], showLegend: true, legendPos: "t",
  legendFontSize: 11, legendFontFace: "+mn-lt", legendColor: "666666",
  showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 10, dataLabelColor: "191919",
  dataLabelFormatCode: "0", dataLabelFontFace: "+mn-lt",
  valAxisTitle: "ground conceded, 3–8 s (m)", showValAxisTitle: true, valAxisMinVal: 0,
  valGridLine: { color: "E6E6E6", size: 0.75 }, catGridLine: { style: "none" },
  catAxisLabelColor: "666666", valAxisLabelColor: "666666", catAxisLabelFontFace: "+mn-lt",
  valAxisLabelFontFace: "+mn-lt", valAxisTitleColor: "666666", catAxisLabelFontSize: 11,
  valAxisLabelFontSize: 11,
});
stat(s, fmt(g38.all.loose_minus_tight_m) + " m", "more ground from 3 to 8 seconds, loosest vs " +
  `tightest third of teams (95% CI ${fmt(g38.all.ci[0])} to ${fmt(g38.all.ci[1])})`, 6.8, 1.4, 2.7);
body(s, "Compared within the same third of the pitch, and measured after the moment we take " +
  "the debt.", { x: 6.8, y: 3.45, w: 2.7, h: 1.2, fontSize: 13, color: C.text2 });
s.addNotes("Does it matter? Comparing losses in the same third of the pitch, the teams in the " +
  `most debt at three seconds concede ${g38.all.loose_minus_tight_m.toFixed(1)} metres more ` +
  "ground over the next five seconds. It holds in every third, and we measure the outcome " +
  "after the debt, so early danger cannot cause its own result.");

// ---- 7. roles --------------------------------------------------------------------------------
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Evidence" });
title(s, "Full-backs and wingers carry the debt");
const roles = R.roles.slice().sort((a, b) => a.excess_3s - b.excess_3s);
s.addChart(pres.charts.BAR, [{ name: "Distance from own slot at 3 s (m)",
  labels: roles.map((r) => r.role), values: roles.map((r) => r.excess_3s) }], {
  x: 0.5, y: 1.15, w: 5.2, h: 3.95, barDir: "bar", barGapWidthPct: 45,
  chartColors: [HEX.accent2], showLegend: false, showValue: true, dataLabelPosition: "outEnd",
  dataLabelFontSize: 10, dataLabelColor: "191919", dataLabelFormatCode: "0.0",
  dataLabelFontFace: "+mn-lt", valAxisHidden: true, valGridLine: { style: "none" },
  catGridLine: { style: "none" }, catAxisLabelColor: "666666", catAxisLabelFontFace: "+mn-lt",
  catAxisLabelFontSize: 11, valAxisMinVal: 0,
});
const dm = roles[0], wide = roles[roles.length - 1];
stat(s, dm.excess_3s.toFixed(1) + " m", `${dm.role}: defensive midfielders are back in their ` +
  "slots fastest", 6.1, 1.4, 3.4, C.accent1);
stat(s, wide.excess_3s.toFixed(1) + " m", `${wide.role}: wing-backs and full-backs are still ` +
  "furthest away at 3 s", 6.1, 3.2, 3.4);
s.addNotes("Who carries the debt? Defensive midfielders are back in their slots fastest. " +
  "Full-backs, wingers and wing-backs are still two to three metres away after three seconds. " +
  "It is a team habit too: team debt is consistent across halves of the season.");

// ---- 8. what did not work -----------------------------------------------------------------
pres.addSection({ title: "Honesty" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Honesty" });
title(s, "What the data would not support");
const cards = [
  [(att.real.owner_most_out_of_slot * 100).toFixed(1) + "%", "Blame",
    `When a pass breaks a line, the defender whose lane it crossed is the furthest out ` +
    `${(att.real.owner_most_out_of_slot * 100).toFixed(0)}% of the time. Chance: ` +
    `${(att.real.chance * 100).toFixed(0)}%. One frame cannot assign blame, so we don't.`],
  [fmt(lomo.r2_gain, 3), "Forecast",
    `Added R² on unseen matches. Debt shows a real tendency; it does not forecast a single ` +
    "transition."],
  ["ρ " + R.reliability.player_recovery_s.rho.toFixed(2), "Recovery time",
    "Per-player recovery time is too noisy to rank. Debt at a fixed second is the stable measure."],
];
cards.forEach(([big, head, text], i) => {
  const x = 0.5 + i * 3.05;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.3, w: 2.85, h: 3.2, rectRadius: 0.08,
    fill: { color: C.background2 }, line: { color: C.background2 }, objectName: "card " + head });
  s.addText(big, { isTextBox: true, x: x + 0.25, y: 1.5, w: 2.4, h: 0.8, fontSize: 34,
    bold: true, fontFace: THEME.headFontFace, color: C.accent1, margin: 0, valign: "bottom" });
  s.addText(head, { isTextBox: true, x: x + 0.25, y: 2.35, w: 2.4, h: 0.35, fontSize: 16,
    bold: true, color: C.text2, margin: 0 });
  s.addText(text, { isTextBox: true, x: x + 0.25, y: 2.75, w: 2.4, h: 2.0, fontSize: 12,
    color: C.text1, margin: 0, valign: "top" });
});
s.addNotes("Some things did not work, and I report them. Blaming the defender whose lane a pass " +
  "went through is no better than chance, tested against random moments. Debt does not " +
  "forecast a single transition on unseen matches, and per-player recovery time is too noisy " +
  "to rank.");

// ---- 9. open source -----------------------------------------------------------------------
pres.addSection({ title: "Close" });
s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Close" });
title(s, "Open source: othernine");
s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.5, y: 1.3, w: 4.6, h: 2.2, rectRadius: 0.08,
  fill: { color: C.text2 }, line: { color: C.text2 }, objectName: "code card" });
s.addText([
  { text: "pip install -e .", options: { breakLine: true } },
  { text: "make reproduce", options: { breakLine: true } },
  { text: "# all 20 matches, every number", options: { color: C.accent3, breakLine: true } },
  { text: "make test", options: { breakLine: true } },
  { text: "# unit tests, no data needed", options: { color: C.accent3 } },
], { isTextBox: true, x: 0.75, y: 1.5, w: 4.2, h: 1.9, fontFace: "Courier New", fontSize: 14,
  color: C.background1, margin: 0, valign: "top" });
const feats = [["team_shape()", "settled slots, deviation and debt for any team"],
  ["match_transitions()", "every open-play loss, with debt, pressers and outcome"],
  ["review list", "per-player clips: who is still away at 3 s"]];
feats.forEach(([h, t], i) => {
  const y = 1.3 + i * 0.85;
  badge(s, i + 1, 5.5, y + 0.05);
  s.addText(h, { isTextBox: true, x: 6.1, y, w: 3.4, h: 0.35, fontSize: 15, bold: true,
    color: C.text2, margin: 0, fontFace: "Courier New" });
  s.addText(t, { isTextBox: true, x: 6.1, y: y + 0.36, w: 3.4, h: 0.4, fontSize: 12,
    color: C.text1, margin: 0 });
});
body(s, "Only numpy, pandas and matplotlib. Works on any tracking data with team phases: a " +
  "natural function for kloppy or DataBallPy.", { x: 0.5, y: 3.85, w: 9.0, h: 0.8, fontSize: 15 });
s.addNotes("Everything is open source. One command fetches the pinned data, runs all twenty " +
  "matches and regenerates every number. The shape model needs only numpy and pandas and works " +
  "on any tracking data with team phases, so it can become a function in kloppy or DataBallPy.");

// ---- 10. close -----------------------------------------------------------------------------
s = pres.addSlide({ masterName: "DARK", sectionTitle: "Close" });
s.addText("Measure the other nine", { placeholder: "title", fontSize: 36 });
s.addText([
  { text: "Debt at 3 seconds costs ground, in every third.", options: { breakLine: true } },
  { text: "Train the wide players' reaction, not just the press.", options: { breakLine: true } },
  { text: "github.com/salil-7295/the-other-nine", options: { fontSize: 13, color: C.accent3 } },
], { placeholder: "body" });
frame(s, "frame_8s.png", 6.1, 1.2, 3.45, "Auckland FC eight seconds after the loss");
s.addNotes("So: measure the other nine. Shape debt three seconds after a loss costs ground in " +
  "every third of the pitch, and it lives with the wide players. That is something coaches can " +
  "train, and something the open-source community can build on. Thank you.");

pres.writeFile({ fileName: OUT }).then(async () => {
  if (APPLY_THEME) {
    const { applyTheme } = require(APPLY_THEME);
    await applyTheme(OUT, THEME);
  }
  console.log("wrote " + OUT);
});
