// The illustrated hand (R28), an illustrated pointing hand taking the cursor actions, its tip on
// the fingertip; the data and the drawing helpers of `person` (person.js); and voice elements.
// DATA comes from src/reelspec/assets (`python -m reelspec.elements_people` writes it).
'use strict';
(() => {
  const R = window.reelspec;
  const { paint } = R;
  const { rnd } = R.util;
  const DATA = {"people":{"defaults":{"face":"#2b1d1a","hair":"#3b2a20","legs":"dim","shirt":"accent","skin":"#f2c29b"},"hand":{"defaults":{"skin":"#ffffff"},"parts":[["path",{"d":"M13 7a4 4 0 0 1 8 0v9.5a3.5 3.5 0 0 1 7 0v1.5a3.5 3.5 0 0 1 7 0v1.5a3.5 3.5 0 0 1 7 0V35c0 8-5.5 13-13 13h-5c-3.5 0-6.2-1.6-8.2-4.3L2.5 33a4.5 4.5 0 0 1 5.64-7.01L13 29.9z","fill":"none","stroke":"#ffffff","stroke-linejoin":"round","stroke-width":5,"transform":"translate(3 0)"}],["path",{"d":"M13 7a4 4 0 0 1 8 0v9.5a3.5 3.5 0 0 1 7 0v1.5a3.5 3.5 0 0 1 7 0v1.5a3.5 3.5 0 0 1 7 0V35c0 8-5.5 13-13 13h-5c-3.5 0-6.2-1.6-8.2-4.3L2.5 33a4.5 4.5 0 0 1 5.64-7.01L13 29.9z","fill":"skin","stroke":"#1a1a1c","stroke-linejoin":"round","stroke-width":2.2,"transform":"translate(3 0)"}],["path",{"d":"M21 16.5v4.5M28 18v4.5M35 19.5v4.5","fill":"none","stroke":"#1a1a1c","stroke-linecap":"round","stroke-width":1.8,"transform":"translate(3 0)"}]],"tip":[20,3],"view":[51,52]},"moods":{"angry":{"brow":20,"smile":-0.5},"bored":{"lids":0.45,"smile":-0.15},"crying":{"brow":-20,"lids":0.6,"smile":-1,"tears":1},"happy":{"smile":1},"laughing":{"lids":0.7,"lift":2,"open":0.9,"smile":1},"neutral":{},"sad":{"brow":-16,"smile":-0.8},"scared":{"brow":-18,"lift":4,"open":0.6,"smile":-0.4},"sleepy":{"lids":0.75,"smile":0.1},"surprised":{"brow":-6,"lift":3,"open":1},"winking":{"smile":0.8,"wink":1},"worried":{"brow":-12,"lift":1,"smile":-0.4}},"person":{"arm":{"fore":32,"hand":7.5,"left":[76,90],"right":[124,90],"upper":36,"width":13},"eyes":{"at":[[91,47],[109,47]],"fill":"face","r":2.6},"ground":236,"head":[["circle",{"cx":100,"cy":46,"fill":"skin","r":24}],["path",{"d":"M75 46a25 25 0 0 1 50 0c-7-7-15-10-25-10s-18 3-25 10z","fill":"hair"}]],"leg":{"fill":"legs","fore":35,"left":[90,158],"right":[110,158],"upper":35,"width":16},"mouth":{"closed":1.2,"cx":100,"cy":58,"fill":"face","open":4.5,"rx":6},"neck":[100,74],"parts":[["rect",{"fill":"skin","height":20,"rx":4,"width":14,"x":93,"y":62}],["path",{"d":"M76 96a18 18 0 0 1 18-16h12a18 18 0 0 1 18 16l4 64H72z","fill":"shirt"}]],"props":{"laptop":[["rect",{"fill":"#c9ced6","height":48,"rx":4,"width":76,"x":62,"y":120}],["rect",{"fill":"#9aa1ab","height":6,"rx":3,"width":92,"x":54,"y":166}],["circle",{"cx":100,"cy":144,"fill":"#e8ebef","r":4}]],"phone":["rect",{"fill":"#2b2f36","height":24,"rx":3,"stroke":"#c9ced6","stroke-width":1.5,"width":12,"x":-10,"y":-16}]},"view":[200,240]},"poses":{"bow":{"head":14,"lean":52,"left":[8,-4],"right":[8,-4]},"carry":{"left":[20,-72],"right":[20,-72]},"cheer":{"left":[148,14],"right":[148,14]},"crouch":{"lean":10,"left":[30,-60],"legs":[58,112,46,104],"right":[30,-60]},"hips":{"left":[46,-88],"right":[46,-88]},"laptop":{"laptop":1,"left":[8,-62],"right":[8,-62]},"lie":{"left":[30,10],"legs":[6,4,-4,6],"right":[24,4],"turn":90},"lift":{"left":[166,6],"right":[166,6]},"offer":{"left":[14,-8],"right":[62,24]},"phone-call":{"left":[14,-8],"phone":1,"right":[114,123]},"point":{"left":[14,-8],"right":[92,-4]},"shrug":{"head":8,"left":[28,62],"right":[28,62]},"sit":{"left":[16,-46],"legs":[84,84,78,78],"right":[16,-46]},"stand":{"left":[14,-8],"right":[14,-8]},"think":{"head":6,"left":[16,-124],"right":[-70,-153]},"wave":{"left":[14,-8],"right":[150,25],"swing":18}},"roles":["skin","hair","shirt"]}}; // python -m reelspec.elements_people
  const P = DATA.people, SVGNS = 'http://www.w3.org/2000/svg';
  const svgEl = (tag, attrs) => {
    const e = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
    return e;
  };
  // role name -> colour: palette [skin, hair, shirt] over the defaults; anything else as given
  const colours = (el, own) => {
    const c = { ...P.defaults, ...own };
    P.roles.forEach((r, i) => { if ((el.palette || [])[i] != null) c[r] = el.palette[i]; });
    const of = (v, left = 9) => (left && Object.hasOwn(c, v) ? of(c[v], left - 1) : v); // a role may be another: a hat as the shirt
    return (v) => paint(of(v), v);
  };
  const parts = (into, list, colour) => list.map(([tag, a]) => {
    const n = svgEl(tag, { ...a, fill: colour(a.fill), ...(a.stroke ? { stroke: colour(a.stroke) } : {}) });
    into.appendChild(n);
    return n;
  });
  const box = (view) => {
    const g = svgEl('svg', { viewBox: '0 0 ' + view.join(' '), width: view[0], height: view[1] });
    g.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;overflow:visible';
    return g;
  };

  R.people = { data: P, svgEl, colours, parts, box }; // for `person` (person.js)

  // Like the cursor element (annotations.js): its tip on `at` or the target's centre, so
  // move, hover, click and tap (actions/cursor.js) work on it unchanged.
  R.element('hand', {
    size: P.hand.view,
    targets: ['target'],
    build(node, el) {
      const H = P.hand, [w, h] = H.view, [tx, ty] = H.tip, g = box(H.view);
      g.style.cssText = 'position:absolute;left:0;top:0;overflow:visible;filter:drop-shadow(0 1px 2px rgba(0,0,0,.35))';
      parts(g, H.parts, colours(el, H.defaults));
      const tip = document.createElement('i');
      tip.dataset.tip = '';
      tip.style.cssText = 'position:absolute;width:0;height:0;left:' + tx + 'px;top:' + ty + 'px';
      node.append(g, tip);
      node.style.transformOrigin = tx + 'px ' + ty + 'px'; // presses shrink about the tip
      return {
        fit(a, ctx) {
          const p = a.target ? { x: a.target.x + a.target.w / 2, y: a.target.y + a.target.h / 2 } : { x: ctx.at[0], y: ctx.at[1] };
          return [p.x - tx, p.y - ty, w, h];
        },
        home: (b) => [b.x + tx, b.y + ty],
      };
    },
  });

  // --- voice (v0.5 T14): waveform, ripple ---
  // waveform: bar i's height share = FLOOR + level x (1 - FLOOR) x envelope(i) x a(i, t),
  // a(i, t) two sines with seeded rates and phases, so level 0 draws flat bars at FLOOR.
  // ripple: ring i's phase = (t / period + i / rings) mod 1; radius grows and opacity fades with it.
  const FLOOR = 0.1;
  const wave = (i, n, t) => {
    const env = 0.55 + 0.45 * Math.sin(Math.PI * (i + 0.5) / n);
    const a = 0.5 + 0.25 * Math.sin(2 * Math.PI * ((1.2 + 1.6 * rnd(i + 1)) * t + rnd(i + 101)))
      + 0.25 * Math.sin(2 * Math.PI * ((2.7 + 2.1 * rnd(i + 201)) * t + rnd(i + 301)));
    return env * a;
  };
  R.element('waveform', {
    size: [240, 64],
    build(node, el) {
      const n = el.bars || 24;
      node.style.cssText += ';display:flex;align-items:center;justify-content:space-between;gap:' + (n > 48 ? 1 : 3) + 'px';
      const bars = Array.from({ length: n }, () => {
        const b = node.appendChild(document.createElement('div'));
        b.dataset.bar = '';
        b.style.cssText = 'flex:1 1 0;border-radius:999px;min-width:1px';
        return b;
      });
      return {
        update(st, t) {
          const level = st.props.level != null ? st.props.level : 0.6, color = R.paint(st.props.color, 'var(--ac)');
          bars.forEach((b, i) => {
            b.style.height = (FLOOR + level * (1 - FLOOR) * wave(i, n, t)) * 100 + '%';
            b.style.background = color;
          });
        },
      };
    },
  });

  R.element('ripple', {
    size: [160, 160],
    build(node, el) {
      const n = el.rings || 3, period = el.period || 1.5;
      const g = node.appendChild(document.createElementNS(SVGNS, 'svg'));
      g.setAttribute('viewBox', '0 0 100 100');
      g.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;overflow:visible';
      const rings = Array.from({ length: n }, () => {
        const c = g.appendChild(document.createElementNS(SVGNS, 'circle'));
        c.setAttribute('cx', '50'); c.setAttribute('cy', '50'); c.setAttribute('fill', 'none'); c.setAttribute('stroke-width', '2');
        return c;
      });
      return {
        update(st, t) {
          const color = R.paint(st.props.color, 'var(--ac)');
          rings.forEach((c, i) => {
            const k = ((t / period + i / n) % 1 + 1) % 1;
            c.setAttribute('r', String(4 + 46 * k));
            c.style.stroke = color;
            c.style.opacity = String(1 - k);
          });
        },
      };
    },
  });
})();
