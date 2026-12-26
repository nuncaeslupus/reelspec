// The night of a map: where the sun is lower than a height, as an SVG path. `grid` has the
// longitude and latitude under even points of the map (`daylight.grid` in Python).
(() => {
  const R = window.reelspec, RAD = Math.PI / 180;

  // The sine of the sun's height over each point, with the sun above `lon`, `lat`.
  const heights = ({ lon, lat }, [over, tilt]) => {
    const s = Math.sin(tilt * RAD), c = Math.cos(tilt * RAD);
    return lon.map((x, k) => Math.sin(lat[k] * RAD) * s + Math.cos(lat[k] * RAD) * c * Math.cos((x - over) * RAD));
  };

  // Marching squares. Clockwise round a square, the dark's edge goes from where one leaves the
  // dark to where the next enters it; the square beside it has the two the other way round, so
  // each crossing leads to one other, until the ring closes. Out of the grid it is light.
  const path = ({ step, across }, high, height) => {
    const limit = Math.sin(height * RAD), down = high.length / across, wide = across + 1;
    const dark = (i, j) => (i < 0 || j < 0 || i >= across || j >= down ? -1 : limit - high[j * across + i]);
    const next = new Map(), spot = new Map();
    for (let j = -1; j < down; j++) {
      for (let i = -1; i < across; i++) {
        const corners = [[i, j], [i + 1, j], [i + 1, j + 1], [i, j + 1]], v = corners.map(([x, y]) => dark(x, y));
        const cuts = [];
        for (let k = 0; k < 4; k++) {
          const a = v[k], b = v[(k + 1) % 4];
          if (a > 0 === b > 0) continue;
          const [p, q] = [corners[k], corners[(k + 1) % 4]], f = a / (a - b);
          const key = 2 * ((Math.min(p[1], q[1]) + 1) * wide + Math.min(p[0], q[0]) + 1) + (k % 2);
          spot.set(key, [p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f]);
          cuts.push({ key, out: a > 0 });
        }
        cuts.forEach((c, k) => { if (c.out) next.set(c.key, cuts[(k + 1) % cuts.length].key); });
      }
    }
    let d = '';
    for (const first of next.keys()) {
      if (!spot.has(first)) continue;
      const ring = [];
      for (let key = first; spot.has(key); key = next.get(key)) {
        ring.push(spot.get(key).map((v) => ((v - 1) * step).toFixed(1)).join(' '));
        spot.delete(key);
      }
      d += 'M' + ring.join('L') + 'Z';
    }
    return d || 'M0 0';
  };

  R.night = { heights, path };
})();
