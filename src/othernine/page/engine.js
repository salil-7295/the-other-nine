/* The value map in the browser. Same sums as valuemap.py; tests/test_page.py checks they agree. */
const Engine = (() => {
  const GOAL = [-52.5, 0],
    HALF = [52.5, 34],
    T95 = 2.262; // t quantile, ten matches
  const near = (map, p, b) => {
    // closeness of one position to every kernel centre
    let gx = GOAL[0] - b[0],
      gy = GOAL[1] - b[1];
    const len = Math.max(Math.hypot(gx, gy), 1e-9),
      side = b[1] > 0 ? 1 : -1;
    gx /= len;
    gy /= len;
    const dx = p[0] - b[0],
      dy = p[1] - b[1];
    const u = dx * gx + dy * gy,
      w = side * (-dx * gy + dy * gx),
      k = 2 * map.width * map.width;
    return map.centres.map(c => Math.exp(-((u - c[0]) ** 2 + (w - c[1]) ** 2) / k));
  };
  const dot = (a, b) => {
    let s = 0;
    for (let i = 0; i < a.length; i++) s += a[i] * b[i];
    return s;
  };
  const value = (map, p, b) => dot(near(map, p, b), map.defend);
  const supported = (map, p, b) => {
    const n = near(map, p, b),
      total = n.reduce((a, v) => a + v, 0);
    return dot(n, map.density) / Math.max(total, 0.25) >= map.min_density;
  };
  // about % less danger when each [from, to] pair ends at `to`, with the 95% range
  const worth = (map, pairs, b) => {
    const diff = new Array(map.centres.length).fill(0);
    for (const [from, to] of pairs) {
      const x = near(map, from, b),
        y = near(map, to, b);
      for (let i = 0; i < diff.length; i++) diff[i] += x[i] - y[i];
    }
    const mean = 100 * dot(diff, map.defend),
      each = map.loo.map(w => 100 * dot(diff, w));
    const n = each.length,
      m = each.reduce((a, v) => a + v, 0) / Math.max(n, 1);
    const se = n > 1 ? Math.sqrt(((n - 1) / n) * each.reduce((a, v) => a + (v - m) ** 2, 0)) : NaN;
    return { mean, se, low: mean - T95 * se, high: mean + T95 * se };
  };
  const home = (team, player, b) => {
    // usual spot of a player for this ball position
    if (!player.coef) return null;
    const c = [0, 1].map(i => Math.min(Math.max(b[i], team.low[i]), team.high[i]) / HALF[i]);
    const t = [1, c[0], c[1], c[0] * c[0], c[1] * c[1], c[0] * c[1]];
    return [0, 1].map(d => t.reduce((s, v, i) => s + v * player.coef[i][d], 0));
  };
  // -- one loss in words: k is the man whose run home was worth most, as review.py wrote him ----
  const CAME = 5,
    STAYED = 1,
    SEEN = 0.67; // metres closer to home in three seconds; share on camera
  const closer = k => k.home_then - k.home_after;
  const did = k => {
    const d = closer(k);
    if (d >= STAYED) return `came ${d.toFixed(0)} m closer`;
    return d <= -STAYED ? `went ${(-d).toFixed(0)} m further away` : "did not come";
  };
  const ROWS = {
    "did not come back": "#e4572e",
    "came a little": "#b9c4cd",
    "came back": "#4f7ca8",
    "not on camera": "#5d6b78",
  };
  // most of the three seconds, and both ends of them: a run between two estimates is no run
  const onCamera = k => k.on_camera >= SEEN && k.ends_seen;
  const rowOf = k =>
    !onCamera(k)
      ? "not on camera"
      : closer(k) >= CAME
        ? "came back"
        : closer(k) < STAYED
          ? "did not come back"
          : "came a little";

  // the others whose run was worth nearly as much: within one point of the largest
  const CLOSE = 1;
  const rivals = m =>
    m.nine
      .filter((r, i) => i !== m.key && r.priced && !r.pressed && m.nine[m.key].offered - r.offered < CLOSE)
      .sort((a, b) => b.offered - a.offered);
  // was a man caught ahead of the ball back to where it was lost, three seconds later?
  const side = k => (k.ahead ? (k.level ? "yes" : "no") : "was already behind it");

  // -- the clips for a video tool: five seconds before each loss to twelve after ----------------
  // kick: where the half starts in the video, in seconds (null = not typed yet)
  const clip = (m, team, kick) => {
    const k = m.nine[m.key],
      man = team.players[k.p];
    const loss = kick == null ? null : kick + m.seconds - (m.period === 2 ? 2700 : 0);
    return {
      code: `${team.name}: ${rowOf(k)}`,
      colour: ROWS[rowOf(k)],
      start: loss == null ? null : Math.max(loss - 5, 0),
      end: loss == null ? null : loss + 12,
      labels: {
        Clock: m.clock,
        "Run worth most": man.name,
        Position: man.position,
        "Worth (% less danger)": k.offered.toFixed(1),
        "Metres from home at the loss": k.home_then.toFixed(0),
        "Metres from home after 3 s": k.home_after.toFixed(0),
        "What he did": did(k),
        "Back to where the ball was lost": side(k),
        "Lost by": m.lost_by.name,
        How: m.kind === "pass" ? "pass cut out" : "lost at his feet",
        "What happened": m.outcome,
      },
    };
  };
  const esc = v =>
    String(v)
      .replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g, "")
      .replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  // the XML timeline that Sportscode, Hudl and other video tools read, one coloured row per answer
  const timeline = clips => {
    const tag = (name, text) => `<${name}>${esc(text)}</${name}>`;
    const order = Object.values(ROWS),
      codes = new Map(clips.map(c => [c.code, c.colour]));
    const rows = [...codes].sort((a, b) => order.indexOf(a[1]) - order.indexOf(b[1]));
    const shade = (hex, i) => 257 * parseInt(hex.slice(i, i + 2), 16); // 0 to 65535
    return (
      `<?xml version="1.0" encoding="UTF-8"?>\n<file>\n<SORT_INFO><sort_type>sort order</sort_type></SORT_INFO>\n<ALL_INSTANCES>\n` +
      clips
        .map(
          (c, n) =>
            "<instance>" +
            tag("ID", n + 1) +
            tag("start", c.start.toFixed(1)) +
            tag("end", c.end.toFixed(1)) +
            tag("code", c.code) +
            Object.entries(c.labels)
              .map(([group, text]) => `<label>${tag("group", group)}${tag("text", text)}</label>`)
              .join("") +
            "</instance>\n",
        )
        .join("") +
      "</ALL_INSTANCES>\n<ROWS>\n" +
      rows
        .map(
          ([code, hex], n) =>
            "<row>" +
            tag("sort_order", n + 1) +
            tag("code", code) +
            tag("R", shade(hex, 1)) +
            tag("G", shade(hex, 3)) +
            tag("B", shade(hex, 5)) +
            "</row>\n",
        )
        .join("") +
      "</ROWS>\n</file>\n"
    );
  };
  // the same as a spreadsheet; text that a spreadsheet would run as a formula gets a quote in front
  const sheet = clips => {
    const cell = v => `"${(/^[=+\-@\t\r]/.test(v) && isNaN(v) ? "'" + v : String(v)).replace(/"/g, '""')}"`;
    const head = ["Start (s)", "End (s)", "Row", ...Object.keys(clips[0]?.labels ?? {})];
    const rows = clips.map(c => [
      c.start?.toFixed(1) ?? "",
      c.end?.toFixed(1) ?? "",
      c.code,
      ...Object.values(c.labels),
    ]);
    return [head, ...rows].map(r => r.map(cell).join(",")).join("\n");
  };
  return { value, supported, worth, home, CAME, STAYED, SEEN, closer, did, rivals, onCamera, side, clip, timeline, sheet, esc };
})();
if (typeof module !== "undefined") module.exports = Engine;
