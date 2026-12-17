// Layout variants of the v0.1 templates (src/reelspec/layouts.py names them). A scene's
// `layout` sets data-layout="<template>-<layout>" on its element; layouts.css places the
// parts and a hook below rearranges what CSS alone cannot. No layout: nothing changes.
'use strict';
(() => {
  const { node } = reelspec.util;
  const hooks = {
    'outro-card': (el) => { const c = node('div', 'panel lay-card'); c.append(...el.children); el.appendChild(c); },
  };
  for (const [name, tpl] of Object.entries(reelspec.templates)) {
    const build = tpl.build;
    tpl.build = (s, el, ctx) => {
      if (!s.layout) return build(s, el, ctx);
      const key = name + '-' + s.layout;
      el.dataset.layout = key;
      const upd = build(s, el, ctx);
      if (hooks[key]) hooks[key](el, s, ctx);
      return upd;
    };
  }
})();
