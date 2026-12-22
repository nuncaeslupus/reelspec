// run (issue #166): an agent run as a line that grows from a start square to a goal, its tool
// calls as stops on it. The head moves between stops at `speed` px/s (eased per leg), waits
// each stop's `beat`, and the stop's outcome decides what follows: allow / pass go on, ask
// shows an allow/deny prompt with the `choice` lit, block (or ask denied, or fail with no
// `reroute`) ends the run there, fail with a `reroute` backs up to the previous node and comes
// back by the reroute's points, then passes. A `detour` leaves the stop through named
// waypoints and returns to it. `ends` are ghosted alternative endings fanning out from the
// start. The element times itself from `start`: script(el) lays every leg out in seconds once,
// update(t) draws a pure function of t, and span(el) reports its end to the scene's anim.
'use strict';
(() => {
  const R = window.reelspec;
  const { paint } = R;
  const SVGNS = 'http://www.w3.org/2000/svg';
  const svgEl = (tag, attrs) => {
    const e = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
    return e;
  };
  const OK = '#2f9e44', BAD = '#d6336c', ASK = '#e8890c';
  const BEAT = { none: 0.35, allow: 0.8, pass: 0.8, ask: 1.6, block: 1, fail: 1 };
  const SPEED = 260, STOP = 44, WAY = 30, GROW = 0.3;
  const ease = (u) => (u <= 0 ? 0 : u >= 1 ? 1 : u * u * (3 - 2 * u));
  const clamp = (u) => Math.max(0, Math.min(1, u));
  const pt = (p) => ({ x: Number(p[0]), y: Number(p[1]) });
  const len = (ps) => ps.slice(1).reduce((s, p, i) => s + Math.hypot(p.x - ps[i].x, p.y - ps[i].y), 0);

  // The first `d` px of a polyline, and the point there.
  function cut(ps, d) {
    const out = [ps[0]];
    for (let i = 1; i < ps.length; i++) {
      const a = ps[i - 1], b = ps[i], l = Math.hypot(b.x - a.x, b.y - a.y);
      if (d >= l) { out.push(b); d -= l; continue; }
      const k = l ? d / l : 0;
      out.push({ x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k });
      break;
    }
    return out;
  }
  const dOf = (ps) => 'M' + ps.map((p) => p.x + ' ' + p.y).join('L');

  // The run's nodes: from, its stops (at given, else evenly spaced from -> to), to.
  function nodes(el) {
    const a = pt(el.from), b = pt(el.to), stops = el.stops || [];
    const n = stops.length + 1;
    return [a, ...stops.map((s, i) => (s.at ? pt(s.at) : { x: a.x + (b.x - a.x) * (i + 1) / n, y: a.y + (b.y - a.y) * (i + 1) / n })), b];
  }
  // A leg's points from node p to node q: through `via`, else straight or one elbow.
  function route(p, q, via, kind) {
    if (via && via.length) return [p, ...via.map(pt), q];
    if (kind === 'elbow' && p.x !== q.x && p.y !== q.y) return [p, { x: (p.x + q.x) / 2, y: p.y }, { x: (p.x + q.x) / 2, y: q.y }, q];
    return [p, q];
  }

  // Every leg and stop event in seconds: legs [{pts, t0, t1, style: 'main'|'detour'|'back',
  // failAt?}], stops [{arrive, verdict, until, outcome, shown}], ways [{p, at}], end.
  function script(el) {
    const ns = nodes(el), stops = el.stops || [], speed = el.speed || SPEED;
    const legs = [], evs = [], ways = [];
    let t = el.start || 0, ended = false;
    const move = (pts, style) => {
      const d = len(pts) / speed, leg = { pts, t0: t, t1: t + d, style };
      legs.push(leg); t += d; return leg;
    };
    for (let i = 0; i < stops.length && !ended; i++) {
      const s = stops[i], o = s.outcome || 'none';
      const leg = move(route(ns[i], ns[i + 1], s.via, el.route), 'main');
      const ev = { arrive: t, outcome: o, choice: s.choice || 'allow' };
      const beat = s.beat != null ? s.beat : BEAT[o];
      t += beat; ev.verdict = t - Math.min(0.45, beat / 2);
      if (o === 'ask') ev.verdict = ev.arrive + beat * 0.55;
      evs[i] = ev;
      const stopsHere = o === 'block' || (o === 'ask' && ev.choice === 'deny') || (o === 'fail' && !s.reroute);
      if (stopsHere) { ended = true; ev.halt = true; break; }
      if (o === 'fail') { // back up the failed leg, come back by the reroute, then pass
        leg.failAt = ev.verdict;
        move([...leg.pts].reverse(), 'back');
        move(route(ns[i], ns[i + 1], s.reroute, null), 'main');
        ev.retry = t; t += BEAT.pass; ev.passAt = t - 0.35;
      }
      if (s.detour && s.detour.length) {
        let from = ns[i + 1];
        for (const w of s.detour) {
          const p = pt(w.at); move([from, p], 'detour'); ways.push({ w, p, at: t }); t += w.beat != null ? w.beat : 0.5; from = p;
        }
        move([from, ns[i + 1]], 'detour');
      }
    }
    let goal = null;
    if (!ended) { move(route(ns[ns.length - 2], ns[ns.length - 1], el.via, el.route), 'main'); goal = t; t += 0.6; }
    return { ns, legs, evs, ways, goal, end: t };
  }

  // A rounded square with an icon in it, centred on p; returns {g, box, icon}.
  function marker(p, size, iconName) {
    const g = svgEl('g', { transform: 'translate(' + p.x + ' ' + p.y + ')' });
    const inner = svgEl('g');
    const box = svgEl('rect', { x: -size / 2, y: -size / 2, width: size, height: size, rx: size * 0.22, 'stroke-width': 2.5 });
    inner.appendChild(box);
    let icon = null;
    const nodesOf = iconName ? R.iconNodes(iconName) : null;
    if (iconName && !nodesOf) throw new Error('run: unknown icon ' + JSON.stringify(iconName));
    if (nodesOf) {
      const k = size * 0.55 / 24;
      icon = svgEl('g', { transform: 'translate(' + (-12 * k) + ' ' + (-12 * k) + ') scale(' + k + ')', fill: 'none', 'stroke-width': 2, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' });
      icon.append(...nodesOf); inner.appendChild(icon);
    }
    g.appendChild(inner);
    return { g, inner, box, icon };
  }
  function text(str, x, y, size, anchor) {
    const e = svgEl('text', { x, y, 'text-anchor': anchor || 'middle', 'dominant-baseline': 'middle' });
    // a halo in the background colour keeps lines that cross a label from cutting its text
    e.style.cssText = 'font-family:var(--font-ui);font-size:' + size + 'px;font-weight:600;paint-order:stroke;stroke:var(--bg);stroke-width:6px;stroke-linejoin:round';
    e.textContent = str; return e;
  }
  // A round badge with a built-in or vendored icon, for an outcome.
  function badge(name, colour) {
    const g = svgEl('g');
    g.appendChild(svgEl('circle', { r: 11, fill: colour }));
    const k = 14 / 24, ic = svgEl('g', { transform: 'translate(' + (-12 * k) + ' ' + (-12 * k) + ') scale(' + k + ')', fill: 'none', stroke: '#fff', 'stroke-width': 3, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' });
    ic.append(...R.iconNodes(name)); g.appendChild(ic);
    return g;
  }
  // The allow/deny prompt above an ask stop.
  function prompt(q) {
    const g = svgEl('g');
    const w = 168, h = 64;
    g.appendChild(svgEl('rect', { x: -w / 2, y: -h, width: w, height: h, rx: 10, 'stroke-width': 1.5 }));
    const title = text(q, 0, -h + 17, 15); g.appendChild(title);
    const pills = {};
    for (const [k, label, x] of [['allow', 'Allow', -40], ['deny', 'Deny', 40]]) {
      const pill = svgEl('rect', { x: x - 34, y: -h + 32, width: 68, height: 24, rx: 12, 'stroke-width': 1.5, 'data-part': k });
      const tx = text(label, x, -h + 44, 13);
      tx.style.stroke = 'none'; // no line crosses a pill, and a lit one's white text would melt into the halo
      g.append(pill, tx); pills[k] = { pill, tx };
    }
    return { g, frame: g.firstChild, title, pills };
  }

  R.element('run', {
    span: (el) => script(el).end,
    build(node, el) {
      const sc = script(el), { ns, legs, evs, ways } = sc, stops = el.stops || [];
      const svg = svgEl('svg', { width: '100%', height: '100%' });
      svg.style.cssText = 'position:absolute;inset:0;overflow:visible';
      node.appendChild(svg);
      const ink = paint(el.color, 'var(--ink)'), dim = 'var(--dim)', ac = paint(el.accent, 'var(--ac)');
      const layer = () => { const g = svgEl('g'); svg.appendChild(g); return g; };
      const ghosts = layer(), trail = layer(), marks = layer(), top = layer();
      // ghosted alternative endings
      const ends = (el.ends || []).map((e) => {
        const g = svgEl('g'), p = pt(e.at), line = svgEl('path', { d: dOf(route(ns[0], p, e.via, el.route)), fill: 'none', 'stroke-width': 2, 'stroke-dasharray': '6 7' });
        line.style.stroke = dim; g.appendChild(line);
        const m = marker(p, 26, null); m.box.style.fill = 'var(--bg)'; m.box.style.stroke = dim; g.appendChild(m.g);
        if (e.label) { const l = text(e.label, p.x, p.y + 30, 15); l.style.fill = dim; g.appendChild(l); }
        ghosts.appendChild(g); return g;
      });
      const paths = legs.map((leg) => {
        const p = svgEl('path', { fill: 'none', 'stroke-linecap': 'round', 'stroke-linejoin': 'round' });
        trail.appendChild(p); return p;
      });
      // start, stops, goal
      const start = marker(ns[0], 22, null); start.box.style.fill = ink; start.box.style.stroke = ink; marks.appendChild(start.g);
      if (el.label) { const l = text(el.label, ns[0].x, ns[0].y + 30, 16); l.style.fill = ink; marks.appendChild(l); }
      const stopMarks = stops.map((s, i) => {
        const p = ns[i + 1], m = marker(p, STOP, s.icon || null);
        marks.appendChild(m.g);
        const label = s.label ? text(s.label, p.x, p.y + STOP / 2 + 16, 16) : null;
        if (label) marks.appendChild(label);
        const ev = evs[i] || {}, o = ev.outcome;
        const name = { allow: 'check', pass: 'check', block: 'shield', fail: 'x' }[o]
          || (o === 'ask' ? (ev.choice === 'deny' ? 'shield' : 'check') : null);
        const colour = o === 'allow' || o === 'pass' || (o === 'ask' && ev.choice !== 'deny') ? OK : BAD;
        const b = name ? badge(name, colour) : null;
        const pass = o === 'fail' && ev.retry != null ? badge('check', OK) : null;
        if (b) b.setAttribute('data-part', 'badge' + i);
        if (pass) pass.setAttribute('data-part', 'pass' + i);
        for (const x of [b, pass]) if (x) { x.setAttribute('transform', 'translate(' + (p.x + STOP / 2) + ' ' + (p.y - STOP / 2) + ')'); top.appendChild(x); }
        const ask = o === 'ask' ? prompt(s.prompt || 'Allow ' + (s.label || 'this') + '?') : null;
        if (ask) { ask.g.setAttribute('transform', 'translate(' + p.x + ' ' + (p.y - STOP / 2 - 12) + ')'); top.appendChild(ask.g); }
        return { m, label, b, pass, ask, ev };
      });
      const wayMarks = ways.map(({ w, p }) => {
        const m = marker(p, WAY, w.icon || 'file'); marks.appendChild(m.g);
        const up = p.y < ns[stops.findIndex((s) => (s.detour || []).includes(w)) + 1].y; // label away from the stop
        const label = w.label ? text(w.label, p.x, up ? p.y - WAY / 2 - 12 : p.y + WAY / 2 + 14, 14) : null;
        if (label) marks.appendChild(label);
        return { m, label };
      });
      const goalP = ns[ns.length - 1], goal = marker(goalP, 30, null); marks.appendChild(goal.g);
      goal.box.setAttribute('data-part', 'goal');
      const goalLabel = el.goal ? text(el.goal, goalP.x, goalP.y + 34, 16) : null;
      if (goalLabel) marks.appendChild(goalLabel);
      const head = svgEl('circle', { r: 8, 'data-part': 'head' }), halo = svgEl('circle', { r: 16 });
      trail.append(halo, head); // under the markers: the head waits inside a stop
      const t0 = el.start || 0;

      const pop = (t, at) => ease(clamp((t - at) / 0.25));
      const scaleAt = (g, p, k) => g.setAttribute('transform', 'translate(' + p.x + ' ' + p.y + ') scale(' + k + ')');
      return {
        fit: (anchors, c) => [0, 0, c.W, c.H],
        update(st, t) {
          const fade = ease(clamp((t - t0 + GROW) / GROW));
          svg.style.opacity = String(fade);
          for (const g of ends) g.style.opacity = String(0.55 * ease(clamp((t - t0) / 0.6)));
          // trail and head
          let hp = ns[0], halted = false;
          legs.forEach((leg, i) => {
            const p = paths[i], u = ease(clamp((t - leg.t0) / Math.max(1e-6, leg.t1 - leg.t0)));
            if (t >= leg.t0) hp = cut(leg.pts, len(leg.pts) * u).slice(-1)[0];
            if (leg.style === 'back' || t < leg.t0) { p.setAttribute('d', ''); return; }
            p.setAttribute('d', dOf(cut(leg.pts, len(leg.pts) * u)));
            const failed = leg.failAt != null && t >= leg.failAt;
            p.style.stroke = failed ? BAD : ink;
            p.style.strokeWidth = leg.style === 'detour' ? '2.5' : '3.5';
            p.style.strokeDasharray = failed || leg.style === 'detour' ? '7 7' : '';
            p.style.opacity = failed ? '0.45' : '1';
          });
          // stops
          stopMarks.forEach((s, i) => {
            const ev = s.ev, reached = ev.arrive != null && t >= ev.arrive;
            const k = reached ? 1 + 0.12 * Math.sin(Math.PI * clamp((t - ev.arrive) / 0.3)) : 1;
            s.m.inner.setAttribute('transform', 'scale(' + k + ')');
            s.m.box.style.fill = 'var(--panel)';
            s.m.box.style.stroke = reached ? ink : dim;
            if (s.m.icon) s.m.icon.style.stroke = reached ? ink : dim;
            s.m.g.style.opacity = reached ? '1' : '0.55';
            if (s.label) { s.label.style.fill = reached ? ink : dim; s.label.style.opacity = s.m.g.style.opacity; }
            const p = ns[i + 1], corner = { x: p.x + STOP / 2, y: p.y - STOP / 2 };
            const shown = ev.verdict != null && t >= ev.verdict;
            const failedNow = ev.passAt != null && t < ev.retry;
            if (s.b) { scaleAt(s.b, corner, shown && (ev.passAt == null || failedNow) ? pop(t, ev.verdict) : 0); }
            if (s.pass) scaleAt(s.pass, corner, t >= ev.passAt ? pop(t, ev.passAt) : 0);
            if (ev.halt && shown) { halted = true; s.m.box.style.stroke = BAD; if (s.m.icon) s.m.icon.style.stroke = BAD; }
            if (s.ask) {
              const on = reached && (!ev.halt ? t < ev.arrive + (BEAT.ask + 0.4) : true);
              const a = on ? pop(t, ev.arrive + 0.1) : 0;
              s.ask.g.style.opacity = String(a);
              s.ask.frame.style.fill = 'var(--panel)'; s.ask.frame.style.stroke = ASK;
              s.ask.title.style.fill = ink;
              for (const [kname, pl] of Object.entries(s.ask.pills)) {
                const lit = t >= ev.verdict && kname === ev.choice, c = kname === 'allow' ? OK : BAD;
                pl.pill.style.fill = lit ? c : 'var(--bg)'; pl.pill.style.stroke = lit ? c : dim;
                pl.tx.style.fill = lit ? '#fff' : ink;
              }
            }
          });
          wayMarks.forEach((w, i) => {
            const on = t >= ways[i].at, k = on ? pop(t, ways[i].at) : 0;
            scaleAt(w.m.g, ways[i].p, 0.4 + 0.6 * k);
            w.m.g.style.opacity = String(k);
            w.m.box.style.fill = 'var(--panel)'; w.m.box.style.stroke = ac;
            if (w.m.icon) w.m.icon.style.stroke = ink;
            if (w.label) { w.label.style.fill = ink; w.label.style.opacity = String(k); }
          });
          const done = sc.goal != null && t >= sc.goal;
          goal.box.style.fill = done ? ac : 'var(--bg)'; goal.box.style.stroke = done ? ac : dim;
          goal.inner.setAttribute('transform', 'scale(' + (done ? 1 + 0.18 * Math.sin(Math.PI * clamp((t - sc.goal) / 0.35)) : 1) + ')');
          if (goalLabel) goalLabel.style.fill = done ? ink : dim;
          const hc = halted ? BAD : ac;
          head.setAttribute('cx', hp.x); head.setAttribute('cy', hp.y); head.style.fill = hc;
          halo.setAttribute('cx', hp.x); halo.setAttribute('cy', hp.y); halo.style.fill = hc;
          halo.style.opacity = String(done ? 0 : 0.18 + 0.1 * Math.sin(t * 6));
          head.style.opacity = done ? '0' : '1';
        },
      };
    },
  });
})();
