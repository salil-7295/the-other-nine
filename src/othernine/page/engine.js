/* The value map in the browser. Same sums as valuemap.py; tests/test_page.py checks they agree. */
const Engine = (() => {
  const GOAL = [-52.5, 0], HALF = [52.5, 34], T95 = 2.262;   // t quantile, ten matches
  const near = (map, p, b) => {          // closeness of one position to every kernel centre
    let gx = GOAL[0] - b[0], gy = GOAL[1] - b[1];
    const len = Math.max(Math.hypot(gx, gy), 1e-9), side = b[1] > 0 ? 1 : -1;
    gx /= len; gy /= len;
    const dx = p[0] - b[0], dy = p[1] - b[1];
    const u = dx * gx + dy * gy, w = side * (-dx * gy + dy * gx), k = 2 * map.width * map.width;
    return map.centres.map(c => Math.exp(-((u - c[0]) ** 2 + (w - c[1]) ** 2) / k));
  };
  const dot = (a, b) => { let s = 0; for (let i = 0; i < a.length; i++) s += a[i] * b[i]; return s; };
  const value = (map, p, b) => dot(near(map, p, b), map.defend);
  const supported = (map, p, b) => {
    const n = near(map, p, b), total = n.reduce((a, v) => a + v, 0);
    return dot(n, map.density) / Math.max(total, 0.25) >= map.min_density;
  };
  // about % less danger when each [from, to] pair ends at `to`, with the 95% range
  const worth = (map, pairs, b) => {
    const diff = new Array(map.centres.length).fill(0);
    for (const [from, to] of pairs) {
      const x = near(map, from, b), y = near(map, to, b);
      for (let i = 0; i < diff.length; i++) diff[i] += x[i] - y[i];
    }
    const mean = 100 * dot(diff, map.defend), each = map.loo.map(w => 100 * dot(diff, w));
    const n = each.length, m = each.reduce((a, v) => a + v, 0) / Math.max(n, 1);
    const se = n > 1 ? Math.sqrt((n - 1) / n * each.reduce((a, v) => a + (v - m) ** 2, 0)) : NaN;
    return { mean, se, low: mean - T95 * se, high: mean + T95 * se };
  };
  const home = (team, player, b) => {    // usual spot of a player for this ball position
    if (!player.coef) return null;
    const c = [0, 1].map(i => Math.min(Math.max(b[i], team.low[i]), team.high[i]) / HALF[i]);
    const t = [1, c[0], c[1], c[0] * c[0], c[1] * c[1], c[0] * c[1]];
    return [0, 1].map(d => t.reduce((s, v, i) => s + v * player.coef[i][d], 0));
  };
  // clips [{start, end, labels: {group: text}}] as the XML timeline that Sportscode, Hudl and
  // other video tools read, and as a spreadsheet
  const esc = v => String(v).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const timeline = (code, clips) => `<?xml version="1.0" encoding="UTF-8"?>\n<file><ALL_INSTANCES>\n` + clips.map((c, n) =>
    `<instance><ID>${n + 1}</ID><start>${c.start.toFixed(1)}</start><end>${c.end.toFixed(1)}</end><code>${esc(code)}</code>` +
    Object.entries(c.labels).map(([g, v]) => `<label><group>${esc(g)}</group><text>${esc(v)}</text></label>`).join("") + "</instance>").join("\n") + "\n</ALL_INSTANCES></file>\n";
  const sheet = clips => { const q = v => `"${String(v).replace(/"/g, '""')}"`;
    return [["Start (s)", "End (s)", ...Object.keys(clips[0]?.labels ?? {})], ...clips.map(c => [c.start?.toFixed(1) ?? "", c.end?.toFixed(1) ?? "", ...Object.values(c.labels)])].map(r => r.map(q).join(",")).join("\n"); };
  return { value, supported, worth, home, timeline, sheet, esc };
})();
if (typeof module !== "undefined") module.exports = Engine;
