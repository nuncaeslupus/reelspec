// chat { user, agent, agentName?, result?, resultW?, resultH?, caption?, cps? }:
// the user's message types in, the agent "types", then answers with the result.
'use strict';
(() => {
  const { clamp, pr, res, node, read, caption } = reelspec.util;
  const typed = (s) => 0.3 + s.user.length / (s.cps || 38);
  reelspec.define('chat', {
    anim: (s) => typed(s) + (s.caption ? 2.8 : s.result ? 2.2 : 1.6),
    build(s, el, ctx) {
      const c = el.appendChild(node('div', 'chat'));
      const me = c.appendChild(node('div', 'bub me', null, ctx.ptr + '/user'));
      const ty = c.appendChild(node('div', 'bub ai typing'));
      for (let i = 0; i < 3; i++) ty.appendChild(node('span'));
      const ai = c.appendChild(node('div', 'bub ai'));
      ai.appendChild(node('div', 'who', s.agentName || 'Agent'));
      ai.appendChild(read(node('div', '', s.agent || '', ctx.ptr + '/agent')));
      let r = null;
      if (s.result) { r = res(s.result, s.resultW || 560, s.resultH || 300); r.style.marginTop = '14px'; ai.appendChild(r); }
      const cap = caption(s, el, ctx);
      const tEnd = typed(s);
      return (t) => {
        const n = Math.floor(clamp((t - 0.3) / (tEnd - 0.3)) * s.user.length);
        me.textContent = s.user.slice(0, n) + (t < tEnd ? '▍' : ''); me.style.opacity = t > 0.2 ? 1 : 0;
        ty.style.display = t > tEnd + 0.2 && t < tEnd + 1.1 ? 'block' : 'none';
        [...ty.children].forEach((d, i) => { d.style.opacity = 0.3 + 0.7 * Math.abs(Math.sin(t * 5 + i)); });
        const a = pr(t, tEnd + 1.1, tEnd + 1.6);
        ai.style.display = t >= tEnd + 1.1 ? 'block' : 'none'; ai.style.opacity = a; ai.style.transform = 'translateY(' + (16 * (1 - a)) + 'px)';
        if (r) { const b = pr(t, tEnd + 1.5, tEnd + 2.2); r.style.opacity = b; r.style.transform = 'scale(' + (0.9 + 0.1 * b) + ')'; }
        if (cap) cap.style.opacity = pr(t, tEnd + 2.2, tEnd + 2.8);
      };
    },
  });
})();
