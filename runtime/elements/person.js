// `person`: a figure that stands, walks, jumps, looks, talks and gestures (elements_people.py).
//
// All of it is one list of numbers, a pose (assets/people.yaml `poses`, `moods`): `pose` blends
// one into another; `walk`, `jump`, `talk`, `look` and `gesture` blend in a pose that changes
// with their own time, so they add up (waving on the way) and a frame depends on t alone.
// Two figures take a pose: the drawn one, and any SVG (`src`) with its parts named (`skin`).
// Legs decide how high the hips are, so that a foot is always on the ground, and a walk's steps
// follow the way travelled, so that no foot slides.
'use strict';
(() => {
  const R = window.reelspec, { data: P, svgEl, colours, parts, box } = R.people, D = P.person;
  const { rnd, clamp } = R.util;
  const TALK_HZ = 2.6, WAVE_HZ = 1.4; // mouth openings and wave sways a second
  const HIP = D.ground - D.leg.left[1]; // `up` is in the drawn figure's px: this high are its hips
  const TAU = 2 * Math.PI, sin = Math.sin, rad = (d) => (d * Math.PI) / 180;
  const within = (v, a, b) => Math.min(b, Math.max(a, v)), lim = (v) => Math.max(-1, Math.min(1, v)), lerp = (a, b, p) => a + (b - a) * p;
  const REST = { left: [0, 0], right: [0, 0], legs: [0, 0, 0, 0], look: [0, 0], ...Object.fromEntries(
    ['swing', 'phone', 'laptop', 'head', 'lean', 'turn', 'lift', 'squash', 'smile', 'brow', 'open', 'lids', 'up', 'tears', 'wink', 'side'].map((k) => [k, 0])) };
  const MOOD = ['smile', 'brow', 'open', 'lids', 'lift', 'tears', 'wink'];
  const ofMood = (m) => Object.fromEntries(MOOD.map((k) => [k, (m && typeof m === 'object' ? m : P.moods[m || 'neutral'] || {})[k] || 0]));
  const poseNamed = (name) => { const q = { ...REST, ...P.poses[name || 'stand'] }; for (const k of [...MOOD, 'look', 'up', 'squash']) delete q[k]; return q; };

  // The numbers of `b` blended in at p; what it does not speak of stays.
  const mix = (a, b, p) => ({ ...a, ...Object.fromEntries(Object.entries(b).map(([k, v]) => [k,
    Array.isArray(v) ? v.map((x, i) => (x == null ? a[k][i] : lerp(a[k][i], x, p))) : lerp(a[k], v, p)])) });
  // The figure now: its `pose` and `mood` fields, unless an entry has moved it since they were set.
  function now(st) {
    const q = st.props._rig, pose = st.props.pose || 'stand', mood = named(st.props.mood);
    if (q && q.pose === pose && q.mood === mood) return q.at;
    const at = q ? q.at : { ...REST };
    return { ...at, ...(q && q.pose === pose ? {} : poseNamed(pose)), ...(q && q.mood === mood ? {} : ofMood(st.props.mood)) };
  }
  const put = (st, at) => { st.props._rig = { at, pose: st.props.pose || 'stand', mood: named(st.props.mood) }; };
  const named = (m) => (m && typeof m === 'object' ? JSON.stringify(m) : m || 'neutral');
  const blend = (st, to, p) => put(st, mix(now(st), to, p));
  // 0 -> 1 -> 0 over an entry of `dur` s, `edge` s each way
  const swell = (s, dur, edge = 0.25) => { const e = Math.min(edge, dur / 3), u = clamp(Math.min(s, dur - s) / (e || 1)); return u * u * (3 - 2 * u); };
  // 0..1 mouth opening while talking: uneven syllables, from t alone
  const syllable = (t) => Math.abs(sin(TAU * TALK_HZ * t)) * (0.55 + 0.45 * Math.abs(sin(TAU * 0.7 * t + 1)));
  const secs = (e, own) => (e.dur != null ? e.dur : own);

  R.action('pose', {
    dur: 0.4,
    apply(st, p, e) {
      const list = [].concat(e.pose || []), from = now(st);
      let to = from;
      if (list.length) { // several: each in its own share of the time
        const at = p * list.length, k = Math.min(Math.floor(at), list.length - 1);
        for (let i = 0; i <= k; i += 1) to = mix(to, poseNamed(list[i]), i < k ? 1 : list.length > 1 ? R.tween.ease('in-out')(clamp((at - k) * 1.8)) : p);
      }
      if (e.mood) to = mix(to, ofMood(e.mood), p);
      if (p >= 1) { if (list.length) st.props.pose = list[list.length - 1]; if (e.mood) st.props.mood = e.mood; }
      put(st, to);
    },
  });

  // One step cycle at c, 0 to 1. For `duty` of it a foot is on the ground and goes back as fast
  // as the figure goes on; then it swings forward, bent. The other leg is half a cycle behind;
  // arms go against the legs, elbows bent forward. `duty` under a half leaves both feet in the air.
  const GAITS = {
    walk: { hip: 25, knee: 50, duty: 0.5, arm: 26, bend: 18, lean: 3, hop: 0 },
    run: { hip: 38, knee: 92, duty: 0.32, arm: 48, bend: 78, lean: 13, hop: 9 },
    sneak: { hip: 32, knee: 74, duty: 0.5, arm: 10, bend: 70, lean: 16, hop: 0 },
  };
  // A way of walking from a few words: energy, weight, stiff, bent, limp, arms (each 0 to 1).
  function gaitOf(o) {
    const { energy: n = 0.5, weight: w = 0, stiff: f = 0, bent: b = 0, limp = 0, arms = 0 } = o;
    const fast = Math.max(0, n - 0.7) / 0.3; // at 1 it runs
    return { hip: (12 + 26 * n) * (1 - 0.35 * b), knee: (22 + 56 * n) * (1 - 0.75 * f) + 30 * w + 14 * fast, duty: Math.min(0.5, 0.5 - 0.18 * fast + 0.12 * w * fast),
      arm: (8 + 36 * n) * (1 - 0.6 * b), bend: 10 + 24 * n + 60 * f + 40 * b, lean: 3 + 34 * b + 6 * w, hop: 9 * fast,
      sway: 9 * w, stiff: f, limp, out: arms, bent: b };
  }
  // A machine goes in jerks: how many steps it has made when an even walk has made `c`.
  function jerked(g, c) {
    const k = 8, u = c * k, v = Math.floor(u), r = clamp((u - v) * 2.5);
    return g.stiff ? lerp(c, (v + r * r * (3 - 2 * r)) / k, g.stiff) : c;
  }
  function step(g, c) {
    const q = cycle(g, c);
    if (g.sway === undefined) return q;
    const s = sin(TAU * c);
    q.lean += g.sway * s + g.limp * 9 * Math.max(0, s);
    q.head = -g.lean * 0.35 - g.sway * 0.6 * s + (g.bent ? 6 * g.bent : 0);
    if (g.out) { q.left = [lerp(q.left[0], 62, g.out) + 8 * s, lerp(q.left[1], 30, g.out)]; q.right = [lerp(q.right[0], 62, g.out) - 8 * s, lerp(q.right[1], 30, g.out)]; }
    return q;
  }
  function cycle(g, c) {
    const arm = g.arm * Math.cos(TAU * c), half = (c % 1 + 1) % 0.5, reach = sin(rad(g.hip));
    const leg = (at, lift = 1) => {
      const k = ((at % 1) + 1) % 1, s = (k - g.duty) / (1 - g.duty), x = s < 0 ? 1 - 2 * k / g.duty : -Math.cos(Math.PI * s);
      return [Math.asin(reach * x) * 180 / Math.PI + 3, 6 + (s < 0 ? 0 : g.knee * lift * sin(Math.PI * s ** 0.8) ** 1.5)];
    };
    return { legs: [...leg(c), ...leg(c + 0.5, 1 - 0.75 * (g.limp || 0))], left: [6 + arm, -g.bend], right: [6 + arm, g.bend], lean: g.lean, head: -g.lean / 2,
      up: half > g.duty ? g.hop * sin(Math.PI * (half - g.duty) / (0.5 - g.duty)) : 0, look: [0.8, 0], swing: 0, side: 1 };
  }
  // The middle of what a param names, where it is by now, and how wide it is.
  function where(ctx, e, f) {
    const { x, y } = ctx.point(e, f), id = e[f], own = typeof id === 'string' && !/^(\/|box:)/.test(id), s = own && ctx.state(id);
    return { x: x + (s ? s.tx : 0), y: y + (s ? s.ty : 0), w: own ? ctx.box(id, e).w : 0 };
  }
  const go = (st, dx, dy) => { st.tx += dx; st.ty += dy; };
  R.action('walk', {
    dur: 2, ease: 'soft', walks: true, targets: ['from', 'to'], words: ['left', 'right'], comes: (e) => e.from != null,
    apply(st, p, e, ctx) {
      const me = ctx.box(e.target, e);
      if (!me) return;
      const x = me.x + st.tx, off = { left: -me.w * 1.1, right: ctx.W + me.w * 0.1 }; // past an edge
      const place = (f) => {
        const to = e[f];
        if (Array.isArray(to)) return [to[0] - x, to[1] - me.y - st.ty];
        if (to in off) return [off[to] - x, 0];
        const it = where(ctx, e, f), side = x + me.w / 2 < it.x ? -1 : 1; // the near side of it
        return [it.x + side * (it.w + me.w) / 2 * 0.9 - me.w / 2 - x, 0];
      };
      let [dx, dy] = e.by || [0, 0];
      if (e.to != null) [dx, dy] = place('to');
      if (e.from != null) { // it comes from there to where it is
        const [fx, fy] = place('from');
        go(st, fx, fy); dx -= fx; dy -= fy;
      }
      const way = e._gait || e.gait || (e._gaits || {})[e.target] || 'walk', g = typeof way === 'object' ? gaitOf(way) : GAITS[way], long = Math.hypot(dx, dy), { unit, leg } = ctx.rig(e.target);
      const stride = 2 * leg * unit * sin(rad(g.hip)) / g.duty, steps = Math.max(1, Math.round(long / stride * 2)) / 2;
      const edge = 0.5 / steps / 2, on = clamp(Math.min(p, 1 - p) / edge);
      p = jerked(g, steps * p) / steps;
      go(st, dx * p, dy * p);
      if (Math.abs(dx) > 0.5) st.props._face = dx < 0 ? -1 : 1;
      if (long > 0.5) { const q = step(g, steps * p); const side = Math.abs(dx) < Math.abs(dy) ? 0 : clamp(on * 3); q.side = side; blend(st, { ...q, side: Math.max(now(st).side, side) }, on * on * (3 - 2 * on)); st.props._rig.at.side = Math.max(st.props._rig.at.side, side); } // up or down the picture it is seen from the front
    },
  });

  R.action('jump', {
    dur: 0.9, ease: 'linear', walks: true,
    apply(st, p, e, ctx) {
      const { unit, hip, tall } = ctx.rig(e.target), times = e.times || 1, k = Math.min(Math.floor(p * times), times - 1), u = p * times - k;
      const [a, b] = [0.24, 0.8], air = clamp((u - a) / (b - a)), low = u < a ? sin(Math.PI * clamp(u / a) * 0.75) : u > b ? sin(Math.PI * (1 - (u - b) / (1 - b)) * 0.75) : 0;
      if (e.by) { go(st, e.by[0] * (k + air) / times, e.by[1] * (k + air) / times); if (e.by[0]) st.props._face = e.by[0] < 0 ? -1 : 1; }
      const bend = Math.max(low, 0), fly = u > a && u < b ? sin(Math.PI * air) : 0;
      const q = now(st), high = (e.height ?? tall * unit / 4) / unit * HIP / hip;
      const crouch = { legs: [40, 84, 34, 78], left: [-30, -20], right: [-30, 20], lean: 9 }, up = { legs: [16, 34, -8, 26], left: [135, 12], right: [135, 12], lean: 0 };
      put(st, { ...mix(mix(q, crouch, bend), up, Math.sqrt(fly)), up: q.up + high * 4 * air * (1 - air) });
    },
  });

  // Looks are kept as they are and worked out as the figure is drawn: what it looks at may move.
  const LOOKS = { left: [-1, 0], right: [1, 0], up: [0, -1], down: [0, 1], front: [0, 0] };
  R.action('look', {
    dur: 0.3, ease: 'in-out', targets: ['to'], words: Object.keys(LOOKS),
    apply(st, p, e) { st.props._looks = [...(st.props._looks || []), [e, p]]; },
  });
  function looking(st, ctx) {
    let at = [0, 0];
    for (const [e, p] of st.props._looks || []) {
      let to = LOOKS[e.to];
      if (!to) {
        const me = ctx.box(e.target, e), it = where(ctx, e, 'to'), x = it.x - me.x - st.tx - me.w / 2, y = it.y - me.y - st.ty - me.h * 0.2;
        to = [lim(x / me.w), lim(y / me.h * 1.4)];
      }
      at = [lerp(at[0], to[0], p), lerp(at[1], to[1], p)];
    }
    return at;
  }

  R.action('talk', {
    dur: 2, ease: 'linear',
    apply(st, p, e, ctx, s) {
      const dur = secs(e, 2), on = swell(s, dur, 0.2), q = now(st);
      put(st, { ...q, open: Math.max(q.open, syllable(s) * on) });
      if (e.still) return;
      const beat = (hz, at) => 0.5 + 0.5 * sin(TAU * hz * s + at);
      blend(st, { head: q.head + 4 * sin(TAU * 0.55 * s), right: [22 + 10 * beat(0.45, 0), 62 + 50 * beat(0.8, 1)], left: [16 + 6 * beat(0.35, 2), 20 + 44 * beat(0.6, 4)] }, on);
    },
  });

  // What each gesture does s seconds in (n: the beat, one a second or so), over the pose it finds.
  const GESTURES = {
    nod: (q, s) => ({ look: [q.look[0], 0.9 * Math.max(0, sin(TAU * 1.6 * s))], lift: -4 * Math.max(0, sin(TAU * 1.6 * s)) }),
    no: (q, s) => ({ look: [sin(TAU * 1.5 * s), 0], head: 5 * sin(TAU * 1.5 * s) }),
    wave: (q, s) => ({ right: [150, 25 + 20 * sin(TAU * WAVE_HZ * s)], head: 4 }),
    clap: (q, s) => { const k = Math.abs(sin(TAU * 1.5 * s)); return { left: [26 + 16 * k, -108 - 4 * k + 30 * k], right: [26 + 16 * k, -108 - 4 * k + 30 * k], smile: 1 }; },
    shrug: () => ({ left: [28, 62], right: [28, 62], head: 8, lift: -2, brow: -10 }),
    point: () => ({ right: [92, -4] }),
    think: (q, s) => ({ left: P.poses.think.left, right: P.poses.think.right, head: 7 + 2 * sin(TAU * 0.4 * s), look: [0.6, -0.9] }),
    cheer: (q, s) => { const k = Math.abs(sin(TAU * 1.3 * s)); return { left: [140 + 14 * k, 14], right: [140 + 14 * k, 14], legs: [14 * (1 - k), 28 * (1 - k), 12 * (1 - k), 26 * (1 - k)], up: 14 * k, smile: 1, open: 0.7 }; },
    laugh: (q, s) => { const k = Math.abs(sin(TAU * 2.2 * s)); return { left: [30, -88], right: [30, -88], lean: -5 + 4 * k, head: -6 + 5 * k, smile: 1, open: 0.5 + 0.4 * k, lids: 0.8 }; },
    dance: (q, s) => { const a = sin(TAU * 1.1 * s), b = Math.abs(a); return { left: [70 + 50 * a, 70], right: [70 - 50 * a, 70], legs: [-12 - 22 * Math.max(0, a), -12 - 34 * Math.max(0, a), 12 - 22 * Math.min(0, a), 12 - 34 * Math.min(0, a)], lean: 7 * a, head: -9 * a, up: 5 * b, smile: 1 }; },
    shiver: (q, s) => ({ left: [22, -118], right: [22, -118], lean: 1.6 * sin(TAU * 9 * s), head: 2.5 * sin(TAU * 9 * s + 1), legs: [6, 14, -2, 12], brow: -14 }),
  };
  R.action('gesture', {
    dur: 1.5, ease: 'linear',
    apply(st, p, e, ctx, s) { blend(st, GESTURES[e.kind](now(st), s), swell(s, secs(e, 1.5))); },
  });

  // Where the hips are: as high as the longer leg reaches, so that its foot is on the ground.
  const reach = (hip, knee, [u, f]) => u * Math.cos(rad(hip)) + f * Math.cos(rad(hip - knee));
  const sunk = (q, own) => own[0] + own[1] - Math.max(reach(q.legs[0], q.legs[1], own), reach(q.legs[2], q.legs[3], own));

  // The numbers of this frame, with what lives on its own: a wave's sway, breath and blinks.
  function frame(st, t, seed, face, ctx) {
    const q = { ...now(st) }, [lx, ly] = looking(st, ctx);
    q.look = [lim(q.look[0] + lx * face), lim(q.look[1] + ly)];
    q.head += lx * face * 5;
    if (st.props.view === 'side') q.side = 1;
    q.right = [q.right[0], q.right[1] + q.swing * sin(TAU * WAVE_HZ * t)];
    if (st.props.talking) q.open = Math.max(q.open, syllable(t));
    if (st.props.idle) {
      const gap = 3.1 + 1.6 * rnd(seed), at = (t + gap * rnd(seed + 1)) % gap; // a blink every few seconds
      if (at < 0.16) q.lids = Math.max(q.lids, sin(Math.PI * at / 0.16));
      q.breath = sin(TAU * 0.28 * t + 6 * rnd(seed + 2));
      q.head += 1.2 * sin(TAU * 0.13 * t + 6 * rnd(seed + 3));
    }
    return q;
  }

  // Three transforms, each inside the one before: the whole figure (it faces, falls and jumps),
  // the hips, and what is above them.
  const turned = (d, [x, y] = [0, 0]) => (d ? 'rotate(' + d + ' ' + x + ' ' + y + ')' : '');
  function stance(q, face, { mid, ground, hip, legs, wide }) {
    const s = Math.abs(sin(rad(q.turn))), fall = sin(rad(q.turn)) * (ground - hip) * 1.45;
    return {
      whole: (face < 0 ? 'translate(' + 2 * mid + ' 0) scale(-1 1) ' : '') + (q.up || s ? 'translate(' + -fall + ' ' + (-q.up * (ground - hip) / HIP - wide * s) + ') ' : '') + turned(q.turn, [mid, ground]),
      hips: legs ? 'translate(0 ' + sunk(q, legs) + ')' : '',
      upper: turned(q.lean, [mid, hip]) + (q.breath ? ' translate(0 ' + hip + ') scale(1 ' + (1 + 0.007 * q.breath) + ') translate(0 ' + -hip + ')' : ''),
    };
  }
  const hash = (id) => [...String(id || 'person')].reduce((a, c) => (a * 31 + c.charCodeAt(0)) % 9973, 7);

  const sized = (k, [x, y]) => (k === 1 ? '' : 'translate(' + x * (1 - k) + ' ' + y * (1 - k) + ') scale(' + k + ') ');

  // An arm or a leg as [joint, bend, end] points, angles from straight down.
  function limb([x, y], [upper, fore], a, b, k) {
    const ex = x + k * upper * sin(rad(a)), ey = y + upper * Math.cos(rad(a));
    return [[x, y], [ex, ey], [ex + k * fore * sin(rad(b)), ey + fore * Math.cos(rad(b))]];
  }

  // Seen from the side: the body turns to its right about x 100, as a drum would. What is on its
  // front goes to the edge and gets narrow (`front`, in the figure's units), the torso gets thinner,
  // shoulders and hips come together, and the far arm goes behind.
  const SIDE = { front: [17, 0.55], chest: [7, 0.45], torso: [0, 0.68], nape: [-12, 0.7], cape: [-13, 0.7], ears: [-12, 0.35], beard: [6, 0.76], arm: 3, leg: 2 };
  const jointAt = (at, [x, y], side, i, k) => [lerp(x, at + (i ? k : -k), side), y];
  function turner(nodes, [far, thin]) {
    const list = nodes.filter(Boolean).map((n) => [n, n.getAttribute('transform') || '']);
    return (side) => { const k = lerp(1, thin, side), put = side ? 'translate(' + (100 * (1 - k) + far * side) + ' 0) scale(' + k + ' 1) ' : ''; for (const [n, own] of list) n.setAttribute('transform', put + own); };
  }

  // px of a box per unit of the drawing in it
  const fitted = (node, [w, h]) => Math.min(node.offsetWidth / w, node.offsetHeight / h) || 1;

  // `el._figure` (figures.py): the same drawing with other pieces, colours and proportions.
  function drawn(node, el) {
    const D = { behind: [], back: [], front: [], hold: [], big: 1, size: 1, snout: true, nape: 1, ...P.person, ...el._figure };
    const colour = colours(el, D.colors), g = box(D.view), whole = g.appendChild(svgEl('g', {})), hips = whole.appendChild(svgEl('g', {}));
    const line = (of, w) => ({ fill: 'none', stroke: colour(of), 'stroke-width': w, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' });
    const behind = hips.appendChild(svgEl('g', {})), nape = behind.appendChild(svgEl('g', {}));
    const backs = parts(nape, D.back, colour), capes = parts(behind, D.behind, colour);
    const legs = [0, 1].map(() => hips.appendChild(svgEl('polyline', line(D.leg.fill, D.leg.width))));
    const upper = hips.appendChild(svgEl('g', {}));
    const torso = parts(upper, D.parts, colour), head = upper.appendChild(svgEl('g', {})), snout = D.snout && head.appendChild(svgEl('rect', { fill: colour('skin'), y: 48, width: 10, height: 8, rx: 5, ry: 4 }));
    const skull = parts(head, D.head, colour);
    const at0 = D.eyes.at, balls = at0.map(([cx, cy]) => D.eyes.white && head.appendChild(svgEl('ellipse', { cx, cy, rx: D.eyes.white, fill: '#ffffff', stroke: colour('face'), 'stroke-opacity': 0.35 })));
    const eyes = at0.map(([cx, cy]) => head.appendChild(svgEl('ellipse', { cx, cy, rx: D.eyes.r, ry: D.eyes.r, fill: colour(D.eyes.fill) })));
    const M = D.mouth, mouth = head.appendChild(svgEl('ellipse', { cx: M.cx, cy: M.cy, rx: M.rx, ry: M.closed, fill: colour(M.fill) }));
    const lips = head.appendChild(svgEl('path', { fill: colour(M.fill), stroke: colour(M.fill), 'stroke-width': 2.4, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }));
    const lashes = at0.map(() => D.eyes.lashes && head.appendChild(svgEl('path', line('face', 1.6))));
    const worn = parts(head, D.front, colour), temple = D.nape && head.insertBefore(svgEl('path', { fill: colour('hair'), d: 'M104 22C88 20 75 31 75 46c0 11 3 18 10 23 6-3 8-9 9-15 5-3 8-8 8-14 4-5 5-12 2-18z' }), worn[D.nape - 1] || null);
    const brows = at0.map(() => head.appendChild(svgEl('path', { ...line('hair', 2.6) })));
    const arms = [0, 1].map(() => upper.appendChild(svgEl('polyline', line('shirt', D.arm.width))));
    arms.forEach((a) => { a.style.filter = 'brightness(0.88)'; }); // sleeves stand out from the torso
    const phone = upper.appendChild(svgEl('g', {}));
    parts(phone, [D.props.phone], colour);
    const held = upper.appendChild(svgEl('g', {}));
    parts(held, D.hold, colour);
    const hands = [0, 1].map(() => upper.appendChild(svgEl('circle', { r: D.arm.hand, fill: colour('skin') })));
    const laptop = upper.appendChild(svgEl('g', {}));
    parts(laptop, D.props.laptop, colour);
    const drops = at0.map(([cx, cy]) => head.appendChild(svgEl('path', { fill: '#7cc4f5', d: `M${cx} ${cy + 3}c3 5 4 7 4 9a4 4 0 0 1-8 0c0-2 1-4 4-9z` })));
    node.appendChild(g);
    const has = (n, c) => (n.getAttribute('class') || '').split(' ').includes(c), of = (from, c) => from.filter((n) => has(n, c));
    const turners = [turner([...eyes, ...balls, ...lashes, mouth, lips, ...brows, ...drops, ...of([...skull, ...worn], 'face')], SIDE.front), turner(of(torso, 'mid'), SIDE.chest),
      turner(torso.slice(1).filter((n) => !has(n, 'mid')), SIDE.torso), turner(backs, SIDE.nape), turner(capes, SIDE.cape), turner(of(skull, 'ears'), SIDE.ears), turner(of(skull, 'beard'), SIDE.beard)];
    let sided = null;
    // how much of its side is seen, 0 to 1
    const aside = (side) => {
      if (side === sided) return;
      sided = side;
      turners.forEach((f) => f(side));
      [eyes, balls, lashes, brows].forEach((l) => { if (l.length > 1 && l[1]) l[1].style.opacity = String(clamp(1 - 2 * side)); }); // the far eye
      if (snout) set(snout, 'x', lerp(103, 118, side));
      if (temple) temple.style.opacity = String(clamp(2 * side - 1));
      const far = side > 0.5;
      upper.insertBefore(arms[0], far ? upper.firstChild : arms[1]);
      upper.insertBefore(hands[0], far ? arms[0].nextSibling : hands[1]);
      legs[0].style.filter = side ? 'brightness(' + (1 - 0.16 * side) + ')' : '';
      arms[0].style.filter = 'brightness(' + (0.88 - 0.14 * side) + ')';
    };
    const list = (pts) => pts.map((xy) => xy.join(',')).join(' '), set = (n, k, v) => n.setAttribute(k, String(v));
    const own = { mid: D.view[0] / 2, ground: D.ground, hip: D.leg.left[1], legs: [D.leg.upper, D.leg.fore], wide: 24 };
    const rig = () => ({ unit: fitted(node, D.view) * D.size, leg: D.leg.upper + D.leg.fore, hip: HIP, tall: D.view[1] });
    const hand = (i) => { const m = hands[i].getScreenCTM(); return m && new DOMPoint(+hands[i].getAttribute('cx'), +hands[i].getAttribute('cy')).matrixTransform(m); };
    return { rig, hand, whole, draw: (q, face) => {
      if (D.grip) { // it holds what is over its head: the other arm does what this one would
        const on = 1 - Math.max(q.phone, q.laptop), busy = on * clamp((Math.abs(q.right[0]) - 15) / 75);
        q = { ...q, left: q.left.map((v, i) => lerp(v, q.right[i], busy)), right: q.right.map((v, i) => lerp(v, D.grip[i], on)) };
      }
      const at = stance(q, face, own), side = clamp(q.side || 0);
      aside(side);
      drops.forEach((n) => { n.style.opacity = String(q.tears); });
      set(whole, 'transform', sized(D.size, [own.mid, own.ground]) + at.whole); set(hips, 'transform', at.hips); set(upper, 'transform', at.upper);
      set(behind, 'transform', at.upper);
      const ends = ['left', 'right'].map((sideOf, i) => limb(jointAt(own.mid, D.leg[sideOf], side, i, SIDE.leg), own.legs, q.legs[2 * i], q.legs[2 * i] - q.legs[2 * i + 1], 1)), low = Math.max(ends[0][2][1], ends[1][2][1]);
      ['left', 'right'].forEach((sideOf, i) => {
        const [s, e] = q[sideOf], pts = limb(jointAt(own.mid, D.arm[sideOf], side, i, SIDE.arm), [D.arm.upper, D.arm.fore], s, s + e, i ? 1 : -1), [x, y] = pts[2];
        set(arms[i], 'points', list(pts)); set(hands[i], 'cx', x); set(hands[i], 'cy', y);
        if (i) {
          const put = 'translate(' + x + ' ' + y + ')', a = rad(q.lean), low = own.hip + (x - own.mid) * sin(a) + (y - own.hip) * Math.cos(a) + sunk(q, own.legs);
          set(phone, 'transform', put); // what is held stays upright, and a stick stops at the ground
          set(held, 'transform', put + ' rotate(' + -q.lean + ')' + (D.reach ? ' scale(1 ' + Math.max(0.3, Math.min(1, (own.ground - low) / D.reach)) + ')' : ''));
        }
        const leg = ends[i], b = rad(q.legs[2 * i] - q.legs[2 * i + 1]), [fx, fy] = leg[2];
        if (side) leg.push([fx + 9 * side * Math.cos(b), Math.min(low, fy - 9 * side * sin(b))]); // its foot, which never goes into the ground
        set(legs[i], 'points', list(leg));
      });
      phone.style.opacity = String(q.phone); laptop.style.opacity = String(q.laptop); held.style.opacity = String(1 - Math.max(q.phone, q.laptop));
      for (const n of [head, nape]) set(n, 'transform', turned(q.head, D.neck) + sized(D.big, D.neck));
      const far = D.eyes.white ? 0.55 : 1, [lx, ly] = [q.look[0] * 5 * far * (1 - side), q.look[1] * 3.5 * far], curve = Math.abs(q.smile) > 0.01;
      eyes.forEach((n, i) => { set(n, 'cx', D.eyes.at[i][0] + lx); set(n, 'cy', D.eyes.at[i][1] + ly); const shut = i ? q.lids : Math.max(q.lids, q.wink); set(n, 'ry', D.eyes.r * Math.max(0.12, 1 - shut));
        if (balls[i]) set(balls[i], 'ry', D.eyes.white * Math.max(0.12, 1 - shut));
        if (lashes[i]) { const [x, y] = [D.eyes.at[i][0] + lx, D.eyes.at[i][1] + ly - 1], k = i ? 1 : -1, l = D.eyes.lashes; set(lashes[i], 'd', 'M' + (x - k * 0.8 * l) + ' ' + (y - 0.5) + 'q' + k * l * 0.8 + ' ' + -l + ' ' + k * l * 1.6 + ' 0l' + k * l * 0.6 + ' ' + -l * 0.5); }
      });
      const [cx, cy] = [M.cx + lx * 0.8, M.cy + ly * 0.8], open = clamp(q.open);
      mouth.style.display = curve ? 'none' : ''; lips.style.display = curve ? '' : 'none';
      set(mouth, 'cx', cx); set(mouth, 'cy', cy); set(mouth, 'ry', M.closed + (M.open - M.closed) * open);
      if (curve) { const w = M.rx + 1.5, d = 7 * q.smile, y = cy - d / 4; set(lips, 'd', 'M' + (cx - w) + ' ' + y + 'Q' + cx + ' ' + (y + d) + ' ' + (cx + w) + ' ' + y + 'Q' + cx + ' ' + (y + d + 11 * open) + ' ' + (cx - w) + ' ' + y + 'Z'); }
      brows.forEach((n, i) => {
        n.style.display = q.brow || q.lift > 0 ? '' : 'none';
        const [x, y0] = D.eyes.at[i], y = y0 - (D.eyes.white ? D.eyes.white - 3 : 0), k = i ? 1 : -1, tilt = Math.tan(rad(q.brow)) * 5;
        set(n, 'd', 'M' + (x + lx - 5 * k) + ' ' + (y + ly - 8 - q.lift + tilt) + 'L' + (x + lx + 5 * k) + ' ' + (y + ly - 8 - q.lift - tilt));
      });
    } };
  }

  // Who rides a vehicle: a drawn figure in the units of that drawing, its hips on the seat, its hands
  // (a cane stays at home) and feet where `S` (vehicles.yaml `seat`) has them. The pedals turn with `crank`, in radians.
  function rider(into, figure, S) {
    const it = drawn(document.createElement('div'), { _figure: figure.reach ? { ...figure, hold: [] } : figure }), D = { size: 1, ...P.person, ...figure }, g = into.appendChild(svgEl('g', {}));
    g.append(it.whole);
    const k = S.size / D.size, [cx, cy] = [D.view[0] / 2, D.ground], hip = [cx, D.leg.left[1]], legs = [D.leg.upper, D.leg.fore], lean = S.lean || 0;
    // [x, y] of the vehicle, seen from the hips, in the units of the figure
    const from = ([x, y]) => [(x - S.hip[0]) / S.size, (y - S.hip[1]) / S.size];
    // the two angles from straight down that bring the end of a limb there; `way`: where its joint goes
    const bend = ([dx, dy], [u, f], way) => {
      const d = within(Math.hypot(dx, dy), Math.abs(u - f) + 0.01, (u + f) * 0.999), a = Math.atan2(dx, dy) + way * Math.acos(within((u * u + d * d - f * f) / (2 * u * d), -1, 1));
      const x = u * sin(a), y = u * Math.cos(a), b = Math.atan2(dx * d / (Math.hypot(dx, dy) || 1) - x, dy * d / (Math.hypot(dx, dy) || 1) - y);
      return [a / rad(1), b / rad(1)];
    };
    return (crank, t) => {
      const q = { ...REST, ...ofMood('happy'), lean, head: -lean * 0.8, look: [0.9, 0], side: 1, legs: [], breath: sin(TAU * 0.28 * t) };
      ['left', 'right'].forEach((side, i) => {
        const way = i ? 1 : -1, foot = S.pedal ? [S.foot[0] + way * S.pedal * Math.cos(crank), S.foot[1] + way * S.pedal * sin(crank)] : [S.foot[0] + way * (S.apart || 0), S.foot[1]];
        const at = from(foot), [a, b] = bend([at[0] - (jointAt(cx, D.leg[side], 1, i, SIDE.leg)[0] - cx), at[1]], legs, 1);
        q.legs.push(a, a - b);
        if (!S.hand) { q[side] = [62 + 5 * sin(TAU * 0.5 * t + i), 18]; return; } // for balance
        const to = from(S.hand), c = Math.cos(rad(-lean)), s = sin(rad(-lean)), [x, y] = [to[0] * c - to[1] * s, to[0] * s + to[1] * c]; // as the leaning body sees it
        const [m, n] = bend([(x - (jointAt(cx, D.arm[side], 1, i, SIDE.arm)[0] - cx)) * way, y - (D.arm[side][1] - hip[1])], [D.arm.upper, D.arm.fore], i ? -1 : 1);
        q[side] = [m, n - m];
      });
      it.draw(q, 1);
      const low = cy + (hip[1] + sunk(q, legs) - cy) * D.size; // where the hips are drawn
      g.setAttribute('transform', 'translate(' + (S.hip[0] - k * cx) + ' ' + (S.hip[1] - k * low) + ') scale(' + k + ')');
    };
  }
  R.people.rider = rider;

  // An SVG with parts named by `id` or `data-part`: head, body, arm-l, arm-r, leg-l, leg-r, and in
  // them, if they bend, fore-l, fore-r, shin-l, shin-r; eyes, mouth, mouth-open, mouth-<mood>. As
  // it is drawn it stands. A part turns about `data-joint="x y"` (in the SVG's units), or about
  // where such a part is joined: a head at its foot, a limb at its top. All is worked out in the
  // SVG's own units, whatever groups and transforms the parts are in.
  const NAMES = ['head', 'body', 'eyes', 'arm-l', 'arm-r', 'fore-l', 'fore-r', 'leg-l', 'leg-r', 'shin-l', 'shin-r', 'mouth', 'mouth-open', ...Object.keys(P.moods).map((m) => 'mouth-' + m)];
  function skin(node, el) {
    const d = node.appendChild(document.createElement('div'));
    d.style.cssText = 'position:absolute;inset:0';
    d.innerHTML = el.src.svg || '';
    const g = d.querySelector('svg');
    if (!g) return { rig: () => ({ unit: 1, leg: 1, hip: 1, tall: 1 }), draw() {} }; // E-ASSET says it
    R.util.svgFit(g, 'width:100%;height:100%;overflow:visible');
    const whole = svgEl('g', {}), shell = {}, skipped = 'defs, style, title, desc, metadata, linearGradient, radialGradient, clipPath, mask, filter, symbol';
    const kids = [...g.children].filter((n) => !n.matches(skipped));
    g.appendChild(whole).append(...kids);
    for (const name of NAMES) {
      const n = whole.querySelector('[data-part="' + name + '"], [id="' + name + '"]');
      if (!n) continue;
      const w = svgEl('g', {});
      n.before(w); w.appendChild(n);
      shell[name] = { w, n };
    }
    // from the units of a node's children to the SVG's, at rest
    const out = (n) => {
      let m = new DOMMatrix();
      for (; n !== whole; n = n.parentNode) { const t = n.transform && n.transform.baseVal.consolidate(); if (t) m = DOMMatrix.fromMatrix(t.matrix).multiply(m); }
      return m;
    };
    for (const part of Object.values(shell)) part.m = out(part.w.parentNode);
    // The pieces that stand on their own: the legs, and what is above them. A group that holds
    // both (a layer of a drawing program) is opened.
    const LEGS = ['leg-l', 'leg-r'].filter((k) => shell[k]).map((k) => shell[k].w), pieces = [];
    (function open(parent) {
      for (const n of parent.children) {
        if (n.matches(skipped)) continue;
        if (!LEGS.includes(n) && LEGS.some((k) => n.contains(k))) open(n);
        else pieces.push({ n, leg: LEGS.includes(n), m: out(n.parentNode), own: n.getAttribute('transform') || '' });
      }
    })(whole);
    for (const part of Object.values(shell)) part.piece = pieces.find((x) => x.n === part.w);
    const inside = (m, v) => (m.isIdentity || !v ? v : 'matrix(' + [m.a, m.b, m.c, m.d, m.e, m.f].map((x) => +x.toFixed(6)) + ')');
    const shift = (m, v) => { const back = m.inverse(); return m.isIdentity || !v ? v : inside(back, v) + ' ' + v + ' ' + inside(m, v); };
    let own = null;
    function boxOf(name) {
      if (!shell[name]) return null;
      const b = shell[name].w.getBBox(), m = shell[name].m, at = [[0, 0], [1, 0], [0, 1], [1, 1]].map(([i, j]) => m.transformPoint({ x: b.x + i * b.width, y: b.y + j * b.height }));
      const xs = at.map((p) => p.x), ys = at.map((p) => p.y), x = Math.min(...xs), y = Math.min(...ys), w = Math.max(...xs) - x, h = Math.max(...ys) - y;
      return { x, y, w, h, cx: x + w / 2, cy: y + h / 2 };
    }
    function measure() { // at rest, once: joints, and how long the legs are
      if (own || !whole.getBBox().width) return own;
      const all = whole.getBBox(), body = boxOf('body'), mid = body ? body.cx : all.x + all.width / 2, joints = {};
      for (const name of Object.keys(shell)) {
        const b = boxOf(name), said = (shell[name].n.dataset.joint || '').trim().split(/[\s,]+/).map(Number);
        const inner = b.cx < mid ? b.x + b.w : b.x, across = b.w > b.h * 1.6, slant = b.w > b.h * 0.6;
        joints[name] = said.length === 2 && said.every(Number.isFinite) ? said : name === 'head' ? [b.cx, b.y + b.h] : /^(eyes|mouth)/.test(name) ? [b.cx, b.cy]
          : /^(arm|fore)/.test(name) ? (across ? [inner, b.cy] : [slant ? inner : b.cx, b.y + Math.min(b.w, b.h) * 0.3]) : [b.cx, b.y + Math.min(b.w, b.h) * 0.3];
      }
      const legs = ['leg-l', 'leg-r'].map(boxOf).filter(Boolean), first = ['l', 'r'].find((k) => joints['leg-' + k]), hip = first ? joints['leg-' + first][1] : body ? body.y + body.h : all.y + all.height * 0.65;
      const ground = legs.length ? Math.max(...legs.map((b) => b.y + b.h)) : all.y + all.height, long = Math.max(ground - hip, all.height * 0.05), shin = joints['shin-' + first], knee = shin ? clamp((shin[1] - hip) / long) : null;
      own = { mid, ground, hip: ground - long, joints, wide: (body ? body.w : all.width) / 3, head: boxOf('head'), legs: legs.length ? knee ? [long * knee, long * (1 - knee)] : [long, 0] : null, bends: knee != null };
      return own;
    }
    const S = P.poses.stand;
    // where a limb of one piece points: from its joint to its end
    const aim = (of, s, f) => Math.atan2(of.upper * sin(rad(s)) + of.fore * sin(rad(f)), of.upper * Math.cos(rad(s)) + of.fore * Math.cos(rad(f))) * 180 / Math.PI;
    const rig = () => {
      const m = measure(), v = g.viewBox.baseVal, long = m ? m.ground - m.hip : HIP;
      return { unit: fitted(node, v && v.width ? [v.width, v.height] : D.view), leg: long, hip: long, tall: v && v.height ? v.height : D.view[1] };
    };
    // the end of an arm, as far as it goes from its shoulder at rest
    const hand = (i) => {
      const k = i ? 'r' : 'l', part = shell['fore-' + k] || shell['arm-' + k], j = own && own.joints['fore-' + k in shell ? 'fore-' + k : 'arm-' + k];
      if (!part || !j) return null;
      part.end ??= (() => { const b = part.n.getBBox(), t = part.n.transform.baseVal.consolidate(), q = part.m.inverse().transformPoint({ x: j[0], y: j[1] });
        const ends = [[b.x, b.y + b.height / 2], [b.x + b.width, b.y + b.height / 2], [b.x + b.width / 2, b.y], [b.x + b.width / 2, b.y + b.height]].map(([x, y]) => (t ? new DOMPoint(x, y).matrixTransform(t.matrix) : new DOMPoint(x, y)));
        return ends.reduce((a, p) => (Math.hypot(p.x - q.x, p.y - q.y) > Math.hypot(a.x - q.x, a.y - q.y) ? p : a)); })();
      const m = part.w.getScreenCTM();
      return m && part.end.matrixTransform(m);
    };
    return { rig, hand, draw: (q, face) => {
      if (!measure()) return;
      const J = own.joints, one = own.legs && !own.bends, legs = q.legs;
      const straight = one ? [aim(D.leg, legs[0], legs[0] - legs[1]), 0, aim(D.leg, legs[2], legs[2] - legs[3]), 0] : legs;
      const at = stance({ ...q, legs: straight, lean: q.lean + (shell.head ? 0 : q.head) }, face, own);
      whole.setAttribute('transform', at.whole);
      for (const x of pieces) { // what is above the hips leans; the legs only sink with them
        x.base = x.leg ? at.hips : at.hips + ' ' + at.upper;
        x.n.setAttribute('transform', shift(x.m, x.base.trim()) + ' ' + x.own);
      }
      const place = (name, v) => {
        const part = shell[name];
        if (part) part.w.setAttribute('transform', shift(part.m, ((part.piece ? part.piece.base + ' ' : '') + v).trim()));
      };
      ['l', 'r'].forEach((k, i) => {
        const side = i ? 'right' : 'left', turn = i ? 1 : -1, [s, e] = q[side], [s0, e0] = S[side], fore = shell['fore-' + k], [h, b] = legs.slice(2 * i, 2 * i + 2);
        place('arm-' + k, turned(-turn * (fore ? s - s0 : aim(D.arm, s, s + e) - aim(D.arm, s0, s0 + e0)), J['arm-' + k]));
        place('fore-' + k, turned(-turn * (e - e0), J['fore-' + k]));
        place('leg-' + k, turned(-(shell['shin-' + k] ? h : straight[2 * i]), J['leg-' + k]));
        place('shin-' + k, turned(b, J['shin-' + k]));
      });
      place('head', turned(q.head, J.head));
      const w = own.head ? own.head.w : own.wide * 1.8, look = 'translate(' + q.look[0] * w * 0.08 + ' ' + q.look[1] * w * 0.06 + ')';
      const about = ([x, y], k) => ' translate(' + x + ' ' + y + ') scale(1 ' + k + ') translate(' + -x + ' ' + -y + ')';
      if (shell.eyes) place('eyes', look + about(J.eyes, Math.max(0.1, 1 - q.lids)));
      const open = clamp(q.open), mood = Object.keys(P.moods).find((m) => shell['mouth-' + m] && near(q, m)), said = open > 0.35 && shell['mouth-open'] ? 'mouth-open' : mood ? 'mouth-' + mood : 'mouth';
      for (const name of NAMES.filter((x) => /^mouth/.test(x) && shell[x])) {
        shell[name].w.style.display = name === said || (name === 'mouth' && !shell[said]) ? '' : 'none';
        place(name, look + (name === 'mouth-open' ? about(J[name], 0.4 + 0.6 * open) : shell['mouth-open'] ? '' : about(J[name], 1 + 2.2 * open)));
      }
    } };
  }
  const near = (q, m) => { const to = ofMood(m); return Math.abs(q.smile - to.smile) < 0.5 && Math.abs(q.brow - to.brow) < 9 && Math.abs(q.lids - to.lids) < 0.6 && (!to.open || q.open > 0.5); };

  R.element('person', {
    size: D.view,
    build(node, el) {
      const { draw, rig, hand } = (el.src ? skin : drawn)(node, el), seed = hash(el.id);
      node._hand = hand; // where it is on screen: 0 its left one, 1 the right (canvas.js)
      return { rig, update(st, t, ctx) { const face = (st.props._face || 1) * (st.props.flip ? -1 : 1); draw(frame(st, t, seed, face, ctx), face); } };
    },
  });
})();
