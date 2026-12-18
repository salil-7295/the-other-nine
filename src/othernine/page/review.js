(() => {
  const D = JSON.parse(document.getElementById("data").textContent),
    MAP = D.map;
  const $ = id => document.getElementById(id),
    FPS = D.fps,
    SECONDS = D.seconds;
  const ACCENT = "#e4572e",
    COOL = "#4f7ca8",
    FLAT = "#b9c4cd",
    MAN = "#22313f";
  const S = {
    team: 0,
    i: 0,
    t: 0,
    playing: false,
    order: "left",
    trying: false,
    heat: false,
    moved: {},
    pick: null,
    who: null,
    all: false,
  };
  const SHORT = 8,
    { STAYED, SEEN, closer, did, rivals, esc } = Engine;
  const pct = v => (Math.abs(v) < 0.05 ? "0" : v.toFixed(1)) + "%";
  const full = w => (w >= 0 ? 100 * (1 - Math.exp(-w / 100)) : 100 * (Math.exp(-w / 100) - 1)); // per cent less (or more) danger for a sum of runs
  const THIRD = { attacking: "in the attacking third", middle: "in midfield", own: "in their own third" };
  const team = () => D.teams[S.team],
    moment = () => team().moments[S.i];
  const player = (tm, r) => tm.players[r.p];
  const label = (tm, r) => `${player(tm, r).name}`;
  const last = m => (m.ball.length / 2 - 1 - m.t0) / FPS;
  const keyOf = m => m.nine[m.key],
    seen = m => keyOf(m).on_camera >= SEEN;

  // -- positions ---------------------------------------------------------------------------
  const at = (m, xy, t) => {
    const f = Math.min(Math.max(m.t0 + t * FPS, 0), xy.length / 2 - 1),
      a = Math.floor(f),
      b = Math.min(a + 1, xy.length / 2 - 1),
      k = f - a;
    const g = (i, d) => xy[2 * i + d];
    if (g(a, 0) == null || g(b, 0) == null) {
      const c = g(a, 0) == null ? b : a;
      return g(c, 0) == null ? null : [g(c, 0) / 10, g(c, 1) / 10];
    }
    return [0, 1].map(d => (g(a, d) * (1 - k) + g(b, d) * k) / 10);
  };
  const ballAt = (m, t) => {
    for (let s = 0; s < 3; s += 0.2) {
      const b = at(m, m.ball, t - s) || at(m, m.ball, t + s);
      if (b) return b;
    }
    return null;
  };
  const tint = w => {
    const k = Math.min(Math.abs(w) / 4, 1),
      to = w >= 0 ? ACCENT : COOL,
      mix = (a, b) => Math.round(a + (b - a) * k);
    const h = s => [1, 3, 5].map(i => parseInt(s.slice(i, i + 2), 16)),
      a = h(FLAT),
      b = h(to);
    return `rgb(${a.map((v, i) => mix(v, b[i])).join(",")})`;
  };
  const undone = m => {
    const k = m.nine[m.key];
    return (
      Math.max(k.offered, 0) *
      Math.min(Math.max(1 - (k.home_then - k.home_after) / Math.min(Math.max(k.home_then, 1), 15), 0), 1)
    );
  };

  // -- the pitch ---------------------------------------------------------------------------
  const PITCH = (() => {
    const l = 'fill="none" stroke="#c3cdd4" stroke-width=".28"',
      box = (x, w, h) => `<rect x="${x}" y="${-h / 2}" width="${w}" height="${h}" ${l}/>`;
    return (
      `<rect x="-52.5" y="-34" width="105" height="68" ${l}/><path d="M0-34V34" ${l}/><circle r="9.15" ${l}/><circle r=".4" fill="#c3cdd4"/>` +
      box(-52.5, 16.5, 40.3) +
      box(36, 16.5, 40.3) +
      box(-52.5, 5.5, 18.3) +
      box(47, 5.5, 18.3) +
      box(-54.5, 2, 7.32) +
      box(52.5, 2, 7.32) +
      `<path d="M-36-7.3A9.15 9.15 0 0 1-36 7.3M36-7.3A9.15 9.15 0 0 0 36 7.3" ${l}/>`
    );
  })();
  const P = p => `${p[0].toFixed(2)},${(-p[1]).toFixed(2)}`;
  // Where a label covers the least: the first free place, else the one with the smallest overlap.
  const place = (text, size, options, taken) => {
    const w = text.length * size * 0.28,
      h = size * 0.5;
    const box = ([x, y]) => [x - w, y - h, x + w, y + h];
    const overlap = (a, b) =>
      Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0])) *
      Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]));
    const cost = q => taken.reduce((sum, b) => sum + overlap(box(q), b), 0);
    const best = options.find(q => cost(q) < 0.5) || options.reduce((a, b) => (cost(b) < cost(a) ? b : a));
    taken.push(box(best));
    return best;
  };
  const draw = (svg, tm, m, t, o = {}) => {
    const ball = ballAt(m, t),
      carry = m.carries.find(c => t >= c[0] && t <= c[1]),
      out = [PITCH];
    out.push(`<text x="-51.5" y="36.2" font-size="2" fill="#5d6b78">${esc(tm.name)} defend this goal</text>`);
    m.keepers.forEach(k => {
      const p = at(m, k.xy, t);
      if (p)
        out.push(
          `<circle cx="${p[0]}" cy="${-p[1]}" r="1.2" fill="${k.own ? "#dfe5ea" : "#fff"}" stroke="#8b98a4" stroke-width=".3"/>`,
        );
    });
    const key = keyOf(m),
      from = at(m, key.xy, 0),
      lost = ballAt(m, 0),
      tt = Math.min(t, SECONDS),
      old = t > SECONDS + 0.05;
    if (o.reach) {
      const r = m.nine[o.reach.i],
        s = at(m, r.xy, 0);
      out.push(
        `<circle cx="${s[0]}" cy="${-s[1]}" r="${o.reach.r}" fill="${ACCENT}" fill-opacity=".06" stroke="${ACCENT}" stroke-width=".25" stroke-dasharray="1 .8"/>`,
      );
    }
    const h = [key.home[0] / 10, key.home[1] / 10];
    if (from)
      out.push(
        `<path d="M${P(from)}L${P(h)}" stroke="${ACCENT}" stroke-width=".45" stroke-dasharray="1.3 1" fill="none"/>`,
      );
    m.them.forEach((a, i) => {
      const p = at(m, a.xy, t);
      if (!p) return;
      const on = carry && carry[2] === i;
      out.push(
        `<circle cx="${p[0]}" cy="${-p[1]}" r="1.35" fill="#fff" stroke="${on ? "#15202b" : "#8b98a4"}" stroke-width="${on ? 0.6 : 0.35}"/>`,
      );
    });
    const order = m.nine.map((r, i) => i).sort((a, b) => (a === m.key) - (b === m.key)),
      spots = [];
    for (const i of order) {
      // the run of the first three seconds
      const r = m.nine[i],
        s = at(m, r.xy, 0),
        e = at(m, r.xy, tt),
        p = (o.moved && o.moved[i]) || (old ? e : at(m, r.xy, t));
      if (!s || !p || t <= 0 || r.pressed) continue;
      const w = r.priced && lost ? Engine.worth(MAP, [[s, p]], lost).mean : 0;
      out.push(
        `<g opacity="${old ? 0.3 : 0.9}"><path d="M${P(s)}L${P(p)}" stroke="${tint(w)}" stroke-width="1" stroke-linecap="round" fill="none"/><circle cx="${s[0]}" cy="${-s[1]}" r=".5" fill="${tint(w)}"/></g>`,
      );
    }
    for (const i of order) {
      const r = m.nine[i],
        real = at(m, r.xy, t);
      if (!real) continue;
      const p = (o.moved && o.moved[i]) || real,
        isKey = i === m.key;
      spots.push(p);
      const f = Math.min(Math.max(Math.round(m.t0 + t * FPS), 0), r.seen.length - 1),
        guess = r.seen[f] === "0";
      const fill = isKey ? ACCENT : r.pressed ? "#9aa6b1" : MAN;
      out.push(
        `<circle cx="${p[0]}" cy="${-p[1]}" r="${isKey ? 1.9 : 1.6}" fill="${guess ? "#dfe5ea" : fill}" stroke="${guess ? fill : "#fff"}" stroke-width=".35" ${guess ? 'stroke-dasharray=".8 .5"' : ""}${o.pick === i ? ` style="stroke:#15202b;stroke-width:.6"` : ""}/>`,
      );
      out.push(
        `<text x="${p[0]}" y="${-p[1] + 0.68}" text-anchor="middle" font-size="1.85" font-weight="700" fill="${guess ? "#22313f" : "#fff"}">${player(tm, r).n || ""}</text>`,
      );
    }
    if (ball)
      out.push(
        `<circle cx="${ball[0]}" cy="${-ball[1]}" r=".95" fill="#15202b" stroke="#fff" stroke-width=".35"/>`,
      );
    const man = (o.moved && o.moved[m.key]) || at(m, key.xy, t),
      taken = spots.map(q => [q[0] - 1.9, q[1] - 1.9, q[0] + 1.9, q[1] + 1.9]);
    taken.push([h[0] - 1.8, h[1] - 1.8, h[0] + 1.8, h[1] + 1.8]);
    const around = (q, up, side) => [
      [q[0], q[1] + up],
      [q[0], q[1] - up],
      [q[0] + side, q[1]],
      [q[0] - side, q[1]],
    ];
    let title = "";
    if (man) {
      const name = player(tm, key).name,
        inside = around(man, 3.4, 2.6 + name.length * 0.62).filter(
          q => Math.abs(q[0]) < 53 && Math.abs(q[1]) < 36,
        ),
        [x, y] = place(name, 2.2, inside, taken);
      title = `<text x="${x}" y="${-y + 0.75}" text-anchor="middle" font-size="2.2" font-weight="700" fill="#15202b" stroke="#fff" stroke-width=".7" paint-order="stroke">${esc(name)}</text>`;
    }
    const [lx, ly] = place("home", 2.1, around(h, 3.2, 4.6), taken);
    out.push(
      `<path d="M${h[0] - 1.5},${-h[1] + 0.2}l1.5-1.5 1.5 1.5v1.6h-3z" fill="#fff" stroke="${ACCENT}" stroke-width=".45" stroke-linejoin="round"/>`,
    );
    out.push(
      `<text x="${lx}" y="${-ly + 0.7}" text-anchor="middle" font-size="2.1" font-weight="650" fill="#b93d18" stroke="#fff" stroke-width=".7" paint-order="stroke">home</text>`,
      title,
    );
    svg.innerHTML = out.join("");
  };
  const heat = (m, t) => {
    const c = $("heat");
    c.hidden = !S.heat;
    if (!S.heat) return;
    const g = c.getContext("2d"),
      b = ballAt(m, t),
      img = g.createImageData(112, 74),
      worst = -100 * Math.min(...MAP.defend) * 1.6;
    if (!b) return;
    for (let y = 0; y < 74; y += 2)
      for (let x = 0; x < 112; x += 2) {
        const p = [x - 55, 36 - y];
        if (Math.abs(p[0]) > 52.5 || Math.abs(p[1]) > 34 || !Engine.supported(MAP, p, b)) continue;
        const v = Math.max(-100 * Engine.value(MAP, p, b), 0),
          a = Math.min(v / worst, 1) * 190;
        for (const [dx, dy] of [
          [0, 0],
          [1, 0],
          [0, 1],
          [1, 1],
        ]) {
          const k = 4 * ((y + dy) * 112 + x + dx);
          img.data[k] = 228;
          img.data[k + 1] = 87;
          img.data[k + 2] = 46;
          img.data[k + 3] = a;
        }
      }
    g.putImageData(img, 0, 0);
  };

  // -- the words ---------------------------------------------------------------------------
  const half = m => (m.period === 1 ? "first half" : "second half");
  const tags = m =>
    m.goal ? '<span class="tag">goal</span>' : m.shot ? '<span class="tag">shot</span>' : "";
  const state = m => {
    const [a, b] = m.score.split("-").map(Number);
    return m.score ? `, ${a}\u2013${b} ${a > b ? "up" : a < b ? "down" : "level"}` : "";
  };
  const share = (v, n) => `${Math.round((100 * v) / Math.max(n, 1))}%`;
  const answer = () => {
    const n = team().numbers,
      y = D.typical,
      el = $("answer"),
      usual = (v, f = x => x) => (y ? ` Usual: ${f(v)}.` : "");
    if (!n.losses) {
      el.innerHTML = `<p class="big">No loss in this match lasted long enough to review.</p>`;
      return;
    }
    const blind = D.match.tracking_only,
      times = v => `${v} ${v === 1 ? "time" : "times"}`,
      M = team().moments,
      some = n.losses - n.came - n.stayed;
    const first = sorted()[0],
      f = M[first],
      fk = keyOf(f),
      others = team().all_losses - n.losses - team().set_pieces;
    el.innerHTML =
      (n.ahead
        ? `<p class="big">In ${n.losses} losses, players were caught ahead of the ball ${times(n.ahead)}. <b>They got level ${times(n.level)}</b>.</p>` +
          `<p class="small">That is ${share(n.level, n.ahead)}.${y ? ` Usual: ${share(y.level, 1)}.` : ""} Level: back to where the ball was lost, within three seconds. Men who went to press are not counted.</p>` +
          `<p class="small"><b>Why level?</b> On our map, five metres back go with about 1.6% less danger for a man ahead of the ball, and next to nothing once he is behind it. A check of the runs themselves, without the map, did not confirm it. So it is a reason to look at the clip, not a rule. `
        : `<p class="big">In ${n.losses} losses, nobody was caught ahead of the ball.</p><p class="small">`) +
      `<button type="button" id="first">Start with ${f.clock}, ${esc(label(team(), fk))}</button></p>` +
      `<div class="facts"><div><b>${n.home_then.toFixed(0)} m, then ${n.home_after.toFixed(0)} m</b><span>How far the player whose run was worth most was from home, on average: when the ball was lost, and three seconds later.${y ? ` Usual: ${y.home_then.toFixed(0)} m, then ${y.home_after.toFixed(0)} m.` : ""} In ${n.upfield} of ${n.losses} losses he was a midfielder or a forward.</span></div>` +
      `<div><b>Came back ${times(n.came)}, did not come ${times(n.stayed)}</b><span>Came back: at least 5 m closer to home in three seconds. The other ${times(some)} he came a little.${y ? ` Usual: ${share(y.came, 1)} come back, ${share(y.stayed, 1)} do not.` : ""}</span></div>` +
      `<div><b>${blind ? `${n.losses} losses reviewed` : `${n.shots} shot${n.shots === 1 ? "" : "s"} against${n.goals ? `, ${n.goals} goal${n.goals === 1 ? "" : "s"}` : ""}`}</b><span>${blind ? "Tracking data does not say which attacks ended in a shot." : `from the same attack, within 15 seconds of the loss.${y ? ` Usual: ${(y.shots * n.losses).toFixed(0)} from this many losses.` : ""}`} Not in this review: ${team().set_pieces} losses within 15 seconds of a set piece or kick-off, and ${others} that were over within three seconds or had too few players to compare.</span></div></div>` +
      `<p class="proof"><b>Worth 5%</b> means that with a man there, such moments went with about 5% less danger: a 4.0% chance of a goal becomes 3.8%. <b>Can you trust it?</b> The prices come from ten matches. In ten others, every 1% of price went with 0.9% more danger while the man was away (range 0.4 to 1.4%). Most of that is whether he is behind the ball. It is a link, not proof that his run would have stopped the attack.</p>` +
      (blind
        ? `<p class="note">${blind === "guessed" ? "Made from tracking data alone, so the losses were guessed from the positions. In our check about half of them were losses in the event data too. Look at the clip before you use a number." : "Made from tracking data and your own list of losses."}</p>`
        : "") +
      (D.match.synthetic
        ? `<p class="note">This is an invented match, made by the computer to show the page. The map behind it is the real one.</p>`
        : D.match.fitted
          ? `<p class="note">This match is one of the ten the map was learned on, so its numbers are a little flattered.</p>`
          : "");
    $("first").onclick = () => {
      S.who = null;
      who();
      list();
      open(first, true);
      $("caption").scrollIntoView({ block: "center" });
    };
  };
  const went = k =>
    `He was ${k.home_then.toFixed(0)} m from home, then ${k.home_after.toFixed(0)} m${k.ahead ? (k.level ? ", and level with the ball" : closer(k) >= Engine.CAME ? ", but not yet level with the ball" : ", and not level with the ball") : ""}.`;
  const pair = () => {
    const two = team().pair;
    $("pair").hidden = !two;
    if (!two) return;
    const M = two.map(i => team().moments[i]),
      same = keyOf(M[0]).p === keyOf(M[1]).p;
    $("pairtitle").textContent = same
      ? `Two to show ${label(team(), keyOf(M[0]))}, side by side`
      : "Two to show side by side";
    $("two").innerHTML = two
      .map((i, j) => {
        const m = M[j],
          k = keyOf(m);
        return `<figure><svg viewBox="-56 -37 112 74" role="img" aria-label="Three seconds after the loss at ${m.clock}"></svg><figcaption><span><strong>${j ? "He did not come back" : "He came back"}</strong> <span class="sub">${m.clock}, ${esc(label(team(), k))}</span><br>Run worth ${pct(k.offered)}. ${went(k)}</span><button type="button" data-i="${i}">Watch</button></figcaption></figure>`;
      })
      .join("");
    two.forEach((i, j) => draw($("two").querySelectorAll("svg")[j], team(), M[j], SECONDS));
    $("two")
      .querySelectorAll("button")
      .forEach(
        b =>
          (b.onclick = () => {
            open(+b.dataset.i, true);
            $("caption").scrollIntoView({ block: "center" });
          }),
      );
  };
  const clockOf = m => m.period * 1e5 + m.seconds;
  const chosen = () =>
    team()
      .moments.map((m, i) => i)
      .filter(i => S.who == null || keyOf(team().moments[i]).p === S.who);
  const sorted = () => {
    const M = team().moments,
      by = {
        left: m => -undone(m),
        danger: m => -(m.danger ?? -1) - 100 * m.shot - 100 * m.goal,
        time: clockOf,
      }[S.order];
    return chosen().sort((a, b) => (S.order === "time" ? 0 : seen(M[b]) - seen(M[a])) || by(M[a]) - by(M[b]));
  };
  const listed = () => {
    const s = sorted();
    return S.all || s.length <= SHORT + 2 ? s : s.slice(0, SHORT);
  };
  const list = () => {
    const rows = listed(),
      all = chosen().length;
    let split = S.order === "time";
    $("list").innerHTML = rows
      .map(i => {
        const m = team().moments[i],
          k = keyOf(m),
          sep = !split && !seen(m);
        if (sep) split = true;
        return (
          (sep ? `<li class="sep">The camera did not see these players. Check the video first.</li>` : "") +
          `<li><button type="button" data-i="${i}" aria-current="${i === S.i}"><span class="t">${m.clock}</span><span class="who-is">${esc(label(team(), k))}${tags(m)}</span><span class="what">worth ${pct(k.offered)}; ${k.home_then.toFixed(0)} m from home, ${did(k)}${k.ahead ? (k.level ? ", got level" : ", not level") : ""}</span></button></li>`
        );
      })
      .join("");
    $("all").hidden = all <= SHORT + 2;
    $("all").textContent = S.all ? `Show only the top ${SHORT}` : `Show all ${all}`;
    $("list")
      .querySelectorAll("button")
      .forEach(b => (b.onclick = () => open(+b.dataset.i, true)));
  };
  const who = () => {
    const by = new Map();
    team().moments.forEach(m => {
      const k = keyOf(m),
        a = by.get(k.p) || [];
      a.push(k);
      by.set(k.p, a);
    });
    const avg = (a, f) => (a.reduce((s, k) => s + k[f], 0) / a.length).toFixed(0),
      a = by.get(S.who),
      man = a && team().players[S.who];
    const back = p =>
      [
        "GK",
        "CB",
        "LCB",
        "RCB",
        "LB",
        "RB",
        "LWB",
        "RWB",
        "DM",
        "LDM",
        "RDM",
        "LM",
        "RM",
        "AM",
        "LW",
        "RW",
        "LF",
        "RF",
        "CF",
      ].indexOf(team().players[p].role);
    $("who").innerHTML = [...by]
      .sort((a, b) => back(a[0]) - back(b[0]))
      .map(
        ([p, a]) =>
          `<button type="button" data-p="${p}" aria-pressed="${S.who === p}"><b>${esc(team().players[p].name)}</b><i>${a.length}</i></button>`,
      )
      .join("");
    $("whosub").innerHTML = a
      ? `<b>${esc(man.name)}</b>, ${esc(man.position)}: the run worth most was his in ${a.length} ${a.length === 1 ? "loss" : "losses"}. On average ${avg(a, "home_then")} m from home, three seconds later ${avg(a, "home_after")} m. Players high up the pitch come up more often. That is their position, not a grade.`
      : "From the back to the front. The number says in how many losses his run home was worth most. Pick a name to see only those.";
    $("who")
      .querySelectorAll("button")
      .forEach(
        b =>
          (b.onclick = () => {
            S.who = S.who === +b.dataset.p ? null : +b.dataset.p;
            S.all = false;
            who();
            dots();
            list();
            const s = sorted();
            if (!s.includes(S.i)) open(s[0], false);
          }),
      );
  };
  const dots = () => {
    // every loss: how much the run was worth, and how much closer he got
    const svg = $("dots"),
      W = Math.max(svg.clientWidth || 900, 280),
      H = 230,
      M = team().moments,
      L = 34,
      R = 14,
      T = 24,
      B = 34;
    const X0 = -10,
      X1 = 16,
      top = Math.max(6, ...M.map(m => keyOf(m).offered)) * 1.05,
      clamp = (v, a, b) => Math.min(Math.max(v, a), b);
    const x = v => L + ((clamp(v, X0, X1) - X0) / (X1 - X0)) * (W - L - R),
      y = v => H - B - (clamp(v, 0, top) / top) * (H - T - B),
      small = W < 560;
    const out = [
      `<rect x="${L}" y="${T - 10}" width="${x(STAYED) - L}" height="${H - T - B + 10}" fill="#fdf4f0"/>`,
    ];
    for (let v = 2; v < top; v += 2)
      out.push(
        `<path d="M${L} ${y(v)}H${W - R}" stroke="#edf0f3"/><text x="${L - 6}" y="${y(v) + 4}" text-anchor="end">${v}%</text>`,
      );
    [-10, -5, 0, 5, 10, 15].forEach(v =>
      out.push(`<text x="${x(v)}" y="${H - B + 16}" text-anchor="middle">${v > 0 ? "+" : ""}${v}</text>`),
    );
    out.push(
      `<path d="M${L} ${H - B}H${W - R}" stroke="#cdd5db"/><path d="M${x(0)} ${T - 10}V${H - B}" stroke="#cdd5db"/>`,
      `<text x="${L + 6}" y="${T + 3}" class="strong">worth a lot, and he did not come</text><text x="${W - R}" y="${T + 3}" text-anchor="end" class="strong">${small ? "he came" : "worth a lot, and he came"}</text>`,
      `<text x="${(L + W - R) / 2}" y="${H - 3}" text-anchor="middle">metres closer to home after three seconds</text><text x="2" y="${T - 13}">${small ? "worth" : "run worth"}</text>`,
    );
    M.map((m, i) => i)
      .sort((a, b) => (a === S.i) - (b === S.i))
      .forEach(i => {
        const m = M[i],
          k = keyOf(m),
          on = S.who == null || k.p === S.who,
          cur = i === S.i,
          c = cur ? ACCENT : m.shot ? "#15202b" : "#8b98a4";
        out.push(
          `<circle data-i="${i}" cx="${x(closer(k))}" cy="${y(k.offered)}" r="${cur ? 8 : 5.5}" fill="${seen(m) ? c : "#fff"}" stroke="${seen(m) ? "#fff" : c}" stroke-width="${seen(m) ? 1.5 : 1.8}" opacity="${on ? 1 : 0.13}"/>`,
        );
      });
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    svg.innerHTML = out.join("");
  };
  const overDot = e => {
    const svg = $("dots"),
      box = svg.getBoundingClientRect(),
      px = e.clientX - box.left,
      py = e.clientY - box.top;
    let best = null,
      d0 = 18;
    svg.querySelectorAll("circle[data-i]").forEach(c => {
      const d = Math.hypot(+c.getAttribute("cx") - px, +c.getAttribute("cy") - py);
      if (d < d0 && +c.getAttribute("opacity") === 1) {
        d0 = d;
        best = c;
      }
    });
    return best;
  };
  // Why this man: the price is the step between two places, so say where both are. The map only knows
  // differences: ten defenders are nearly always there, so one place alone has no meaning.
  const why = () => {
    const m = moment(),
      tm = team(),
      r = m.nine[S.pick ?? m.key],
      lost = ballAt(m, 0);
    if (!r.priced || r.pressed || !lost) return "";
    const end = [r.target[0] / 10, r.target[1] / 10],
      far = end[0] - lost[0];
    const where = v => (Math.abs(v) < 0.5 ? "level with the ball" : `${Math.abs(v).toFixed(0)} m ${v > 0 ? "ahead of" : "behind"} the ball`);
    const near = r === keyOf(m) ? rivals(m) : [];
    return (
      `<p class="why"><b>Why ${pct(Math.max(r.offered, 0))} for ${esc(label(tm, r))}?</b> He was ${where(r.past)} and ${r.home_then.toFixed(0)} m from home. Three seconds towards home would put him ${where(far)}. ${r.offered < 0.05 ? "On the map that step changes nothing, or costs a little." : "The price is that step on the map."}</p>` +
      (near.length
        ? `<p class="why"><b>Close call:</b> ${near.slice(0, 2).map(q => `${esc(label(tm, q))} (${pct(q.offered)})`).join(" and ")} ${near.length > 1 ? "were" : "was"} worth nearly as much. Look at ${near.length > 1 ? "them all" : "both"}.</p>`
        : "")
    );
  };
  const nine = () => {
    const m = moment(),
      tm = team(),
      rows = m.nine
        .map((r, i) => [r, i])
        .filter(([r]) => !r.pressed && r.priced)
        .sort((a, b) => b[0].offered - a[0].offered);
    const top = Math.max(4, ...rows.map(([r]) => r.offered + 2.262 * (r.offered_se || 0))),
      X = v => (100 * Math.min(Math.max(v, 0), top)) / top;
    const off = m.nine.filter(r => !r.pressed && !r.priced),
      press = m.nine.filter(r => r.pressed);
    $("nine").innerHTML =
      `<h3>What each run home was worth</h3><p class="sub">When the ball was lost, in % less danger</p>` +
      why() +
      rows
        .map(([r, i]) => {
          const p = player(tm, r),
            lo = r.offered - 2.262 * r.offered_se,
            hi = r.offered + 2.262 * r.offered_se;
          return `<button type="button" class="man${i === m.key ? " key" : ""}" data-i="${i}" aria-pressed="${S.pick === i}" title="${esc(p.name)}: ${pct(r.offered)}, range ${pct(lo)} to ${pct(hi)}"><span class="no">${p.n || ""}</span><span class="name">${esc(p.name)}</span><span class="val">${r.offered < 0.05 ? "0%" : pct(r.offered)}</span><svg viewBox="0 0 100 9" preserveAspectRatio="none"><rect y="1" width="100" height="7" fill="#eef2f4"/><rect y="1" width="${X(r.offered)}" height="7" fill="${i === m.key ? ACCENT : "#8b98a4"}"/><path d="M${X(lo)} 4.5H${X(hi)}" stroke="#15202b" stroke-width="1" vector-effect="non-scaling-stroke"/></svg><span class="det">${esc(p.position)}, ${r.home_then < 3 ? "already home" : `${r.home_then.toFixed(0)} m away, then ${r.home_after.toFixed(0)} m`}${r.on_camera < 0.67 ? ". Off camera" : ""}</span></button>`;
        })
        .join("") +
      `<p class="rest">${press.length ? `Went to the ball: ${press.map(r => esc(player(tm, r).name)).join(", ")}. ` : "Nobody went to the ball in three seconds. "}${off.length ? `Not judged: ${off.map(r => esc(player(tm, r).name)).join(", ")}. The map has few examples of a man where they stood, or they played too little to have a usual spot.` : ""}</p>`;
    $("nine")
      .querySelectorAll("button")
      .forEach(
        b =>
          (b.onclick = () => {
            S.pick = S.pick === +b.dataset.i ? null : +b.dataset.i;
            nine();
            frame();
          }),
      );
  };
  const caption = () => {
    const m = moment(),
      by =
        m.kind === "pass"
          ? `${esc(m.lost_by.name)}'s pass was cut out`
          : `${esc(m.lost_by.name)} lost the ball`;
    $("caption").innerHTML =
      `<b>${m.clock}, ${half(m)}${state(m)}${tags(m)}</b><span>${by} ${THIRD[m.third]}. ${m.outcome}.</span>`;
  };
  const live = () => {
    const m = moment(),
      b = ballAt(m, S.t),
      el = $("live"),
      moved = Object.keys(S.moved);
    if (S.trying) {
      if (!moved.length) {
        el.innerHTML = `<b>Drag any dark player</b> inside the circle: where he could have been by now at a firm run (5 m a second). With the keyboard: pick a man on the right, then use the arrow keys.`;
        return;
      }
      const bad = moved.find(i => !Engine.supported(MAP, S.moved[i], b)),
        names = moved.map(i => esc(label(team(), m.nine[i]))).join(" and ");
      if (bad !== undefined) {
        el.innerHTML = `<b>${esc(label(team(), m.nine[bad]))} is now where the data almost never had a defender.</b> No number for that.`;
        return;
      }
      const w = Engine.worth(
          MAP,
          moved.map(i => [at(m, m.nine[i].xy, S.t), S.moved[i]]),
          b,
        ),
        less = w.mean >= 0;
      el.innerHTML = `With ${names} there: <b>${pct(full(w.mean))} ${less ? "less" : "more"} danger</b> than where ${moved.length > 1 ? "they" : "he"} really ${moved.length > 1 ? "were" : "was"} (range ${pct(full(less ? w.low : w.high))}${(less ? w.low : -w.high) < 0 ? " the other way" : ""} to ${pct(full(less ? w.high : w.low))}). The attackers stay where they are. It is what such positions went with in ten other matches, not a forecast.`;
      return;
    }
    if (S.heat) {
      el.innerHTML = `<b>The darker the orange, the less danger went with a man there,</b> with the ball where it is now. Compare two places: one place alone says nothing. Grey: too few examples.`;
      return;
    }
    const k = keyOf(m),
      name = `<b>${esc(label(team(), k))}</b>`,
      lost = ballAt(m, 0),
      t = Math.min(S.t, SECONDS);
    if (S.t <= 0.05 || !b || !lost) {
      el.innerHTML = `${name} has the run home that is worth most here: about <b>${pct(k.offered)} less danger</b>. The dashed line is that run.`;
      return;
    }
    const now = at(m, k.xy, S.t),
      h = [k.home[0] / 10, k.home[1] / 10],
      free = m.nine.filter(r => !r.pressed && r.priced),
      w = Engine.worth(
        MAP,
        free.map(r => [at(m, r.xy, 0), at(m, r.xy, t)]).filter(q => q[0] && q[1]),
        lost,
      );
    el.innerHTML = `${name} is ${now ? Math.hypot(now[0] - h[0], now[1] - h[1]).toFixed(0) : "?"} m from home. It was ${k.home_then.toFixed(0)} m when the ball was lost. ${S.t < SECONDS ? "So far" : "In those three seconds"} the runs of all the others together made their positions <b>${pct(full(w.mean))} ${w.mean >= 0 ? "better" : "worse"}</b> than at the loss. <span style="color:#b93d18;font-weight:650">Orange</span> lines helped, <span style="color:${COOL};font-weight:650">blue</span> ones did not.`;
  };

  // -- moving it ---------------------------------------------------------------------------
  const reachR = () => 5 * Math.max(S.t, 0.2);
  const frame = () => {
    const m = moment(),
      i = S.trying ? (S.drag ?? S.pick ?? m.key) : null;
    $("time").value = S.t;
    $("clock").textContent =
      S.t < -0.05 ? `${(-S.t).toFixed(1)} s before` : S.t < 0.05 ? "the loss" : `${S.t.toFixed(1)} s after`;
    draw($("field"), team(), m, S.t, {
      moved: S.moved,
      pick: S.pick,
      reach: i == null || m.nine[i].pressed ? null : { i, r: reachR() },
    });
    heat(m, S.t);
    live();
  };
  const stop = () => {
    S.playing = false;
    $("play").textContent = "Play";
  };
  const play = () => {
    const m = moment();
    if (S.t >= last(m) - 0.05) S.t = -1;
    S.playing = true;
    S.moved = {};
    setTry(false);
    $("play").textContent = "Pause";
    let before = performance.now();
    const tick = now => {
      if (!S.playing) return;
      S.t += (now - before) / 1000;
      before = now;
      if (S.t >= last(moment())) {
        S.t = last(moment());
        stop();
      }
      frame();
      if (S.playing) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  };
  const setTry = on => {
    S.trying = on;
    $("try").setAttribute("aria-pressed", on);
    $("try").textContent = on ? "Put them back" : "Try it: move a player";
    $("field").classList.toggle("grab", on);
    if (!on) S.moved = {};
  };
  const open = (i, start) => {
    S.i = i;
    S.moved = {};
    S.pick = null;
    setTry(false);
    stop();
    const m = moment();
    $("time").min = -m.t0 / FPS;
    $("time").max = last(m);
    S.t = start ? -1 : SECONDS;
    caption();
    nine();
    frame();
    $("list")
      .querySelectorAll("button")
      .forEach(b => b.setAttribute("aria-current", +b.dataset.i === i));
    dots();
    history.replaceState(null, "", `#${S.team + 1}.${i + 1}`);
    if (start) play();
  };
  const choose = (k, i) => {
    S.team = k;
    S.who = null;
    S.all = false;
    stop();
    $("teams")
      .querySelectorAll("button")
      .forEach((b, j) => b.setAttribute("aria-selected", j === k));
    answer();
    pair();
    S.i = i ?? 0;
    if (team().moments.length) {
      S.i = i ?? sorted()[0];
      who();
      list();
      open(S.i, false);
    }
  };

  const put = (i, p) => {
    const m = moment(),
      s = at(m, m.nine[i].xy, 0);
    if (!s) return;
    const dx = p[0] - s[0],
      dy = p[1] - s[1],
      d = Math.hypot(dx, dy),
      k = Math.min(1, reachR() / Math.max(d, 1e-6));
    S.moved[i] = [Math.min(Math.max(s[0] + dx * k, -52.5), 52.5), Math.min(Math.max(s[1] + dy * k, -34), 34)];
  };
  const field = $("field"),
    point = e => {
      const r = field.getBoundingClientRect();
      return [((e.clientX - r.left) / r.width) * 112 - 56, 37 - ((e.clientY - r.top) / r.height) * 74];
    };
  field.onpointerdown = e => {
    if (!S.trying) return;
    const q = point(e),
      m = moment();
    let best = null,
      d0 = 3.5;
    m.nine.forEach((r, i) => {
      if (r.pressed) return;
      const p = S.moved[i] || at(m, r.xy, S.t);
      if (!p) return;
      const d = Math.hypot(p[0] - q[0], p[1] - q[1]);
      if (d < d0) {
        d0 = d;
        best = i;
      }
    });
    if (best == null) return;
    S.drag = best;
    S.pick = best;
    field.setPointerCapture(e.pointerId);
    e.preventDefault();
  };
  field.onpointermove = e => {
    if (S.drag == null) return;
    put(S.drag, point(e));
    frame();
  };
  field.onpointerup = field.onpointercancel = () => {
    if (S.drag != null) {
      S.drag = null;
      nine();
      frame();
    }
  };
  document.onkeydown = e => {
    if (/INPUT|SELECT|TEXTAREA/.test(e.target.tagName) && e.target.type !== "range") return;
    const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[e.key];
    if (S.trying && S.pick != null && step) {
      const m = moment(),
        p = S.moved[S.pick] || at(m, m.nine[S.pick].xy, S.t);
      put(S.pick, [p[0] + step[0], p[1] + step[1]]);
      frame();
      e.preventDefault();
    } else if (e.key === " " && e.target.tagName !== "BUTTON") {
      S.playing ? stop() : play();
      e.preventDefault();
    }
  };
  $("time").oninput = e => {
    stop();
    S.t = +e.target.value;
    S.moved = {};
    frame();
  };
  $("play").onclick = () => (S.playing ? stop() : play());
  $("try").onclick = () => {
    stop();
    if (!S.trying && S.t < 1) S.t = Math.min(SECONDS, last(moment()));
    setTry(!S.trying);
    frame();
  };
  $("heatmap").onclick = e => {
    S.heat = !S.heat;
    e.target.setAttribute("aria-pressed", S.heat);
    frame();
  };
  $("order").onchange = e => {
    S.order = e.target.value;
    list();
  };
  $("all").onclick = () => {
    S.all = !S.all;
    list();
  };
  $("dots").onclick = e => {
    const c = overDot(e);
    if (c) open(+c.dataset.i, true);
  };
  $("dots").onpointermove = e => {
    const c = overDot(e),
      tip = $("tip");
    tip.hidden = !c;
    $("dots").style.cursor = c ? "pointer" : "";
    if (!c) return;
    const m = team().moments[+c.dataset.i],
      k = keyOf(m),
      box = $("dots").getBoundingClientRect(),
      cx = +c.getAttribute("cx");
    tip.innerHTML = `<b>${esc(label(team(), k))}</b>, ${m.clock}<br>worth ${pct(k.offered)}, ${did(k)}<br>${m.outcome}`;
    tip.style.left = `${Math.min(Math.max(cx, 110), box.width - 110) + 8}px`;
    tip.style.top = `${+c.getAttribute("cy") + 6}px`;
  };
  $("dots").onpointerleave = () => {
    $("tip").hidden = true;
  };
  addEventListener("resize", () => team().moments.length && dots());
  // -- the clips for a video tool: five seconds before each loss to twelve after -------------
  const typed = id => {
    const v = $(id).value.trim();
    return v && /^[\d:.]+$/.test(v) ? v.split(":").reduce((a, x) => a * 60 + +x, 0) : null;
  };
  const clips = () => {
    const k1 = typed("k1"),
      k2 = typed("k2");
    return listed()
      .map(i => team().moments[i])
      .sort((a, b) => clockOf(a) - clockOf(b))
      .map(m => Engine.clip(m, team(), m.period === 2 ? k2 : k1));
  };
  const timeline = () => Engine.timeline(clips()),
    sheet = () => Engine.sheet(clips());
  const save = (text, type, ending) => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type }));
    a.download = `clips-${D.match.id}-${team().name.replace(/\W+/g, "-")}.${ending}`;
    a.click();
    URL.revokeObjectURL(a.href);
  };
  $("csv").onclick = () => save("\ufeff" + sheet(), "text/csv", "csv");
  $("xml").onclick = () => {
    const need = clips().some(c => c.start == null),
      box = typed("k1") == null ? $("k1") : $("k2");
    $("need").hidden = !need;
    if (need) box.focus();
    else save(timeline(), "text/xml", "xml");
  };

  const M = D.match,
    score = M.score[0] == null ? " v " : ` ${M.score[0]}\u2013${M.score[1]} `;
  $("match").textContent = `${M.home}${score}${M.away}${M.date ? ", " + M.date : ""}`;
  $("teams").innerHTML = D.teams
    .map(t => `<button type="button" role="tab">When ${esc(t.name)} lost the ball</button>`)
    .join("");
  $("teams")
    .querySelectorAll("button")
    .forEach((b, k) => (b.onclick = () => choose(k)));
  $("foot").textContent =
    `Made with othernine, free and open source. The map was learned on ten matches and tested on ten others. Data: SkillCorner Open Data, A-League 2024/25.`;
  const deep = location.hash.match(/^#(\d+)\.(\d+)$/),
    k = deep ? Math.min(+deep[1], D.teams.length) - 1 : 0;
  choose(k, deep && D.teams[k].moments[+deep[2] - 1] ? +deep[2] - 1 : undefined);
  if (typeof window !== "undefined") window.othernine = { sheet, timeline };
})();
