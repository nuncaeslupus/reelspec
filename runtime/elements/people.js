// People, the illustrated hand and vendored icons (R28): `person` (poses, a talking mouth,
// palette colours), `hand` (an illustrated pointing hand taking the cursor actions, its tip
// on the fingertip), the `pose` action, and R.icons: `icon` names beyond basic.js's own.
// DATA comes from src/reelspec/assets (`python -m reelspec.elements_people` writes it).
// A frame is a function of t: a pose change folds in at the entry's progress p, the mouth
// and a wave's sway are functions of t.
'use strict';
(() => {
  const R = window.reelspec;
  const { paint } = R;
  const { rnd } = R.util;
  const DATA = {"icons":{"bell":[["path",{"d":"M10.268 21a2 2 0 0 0 3.464 0"}],["path",{"d":"M3.262 15.326A1 1 0 0 0 4 17h16a1 1 0 0 0 .74-1.673C19.41 13.956 18 12.499 18 8A6 6 0 0 0 6 8c0 4.499-1.411 5.956-2.738 7.326"}]],"book-open":[["path",{"d":"M12 5v16"}],["path",{"d":"M20.001 19A2 2 0 0 0 22 17V5a2 2 0 0 0-1.999-2L16 3.002A5 5 0 0 0 12 5a5 5 0 0 0-4-2H4a2 2 0 0 0-2 2v12a2 2 0 0 0 1.999 2H8a5 5 0 0 1 4 2 5 5 0 0 1 4-2z"}]],"bot":[["path",{"d":"M12 8V4H8"}],["rect",{"height":"12","rx":"2","width":"16","x":"4","y":"8"}],["path",{"d":"M2 14h2"}],["path",{"d":"M20 14h2"}],["path",{"d":"M15 13v2"}],["path",{"d":"M9 13v2"}]],"brain":[["path",{"d":"M12 18V5"}],["path",{"d":"M15 13a4.17 4.17 0 0 1-3-4 4.17 4.17 0 0 1-3 4"}],["path",{"d":"M17.707 6.294A3 3 0 1 0 12 5a3 3 0 1 0-5.707 1.294"}],["path",{"d":"M17.996 5.125a4 4 0 0 1 2.526 5.77"}],["path",{"d":"M18 18a4 4 0 0 0 2-7.465"}],["path",{"d":"M19.967 17.482a4 4 0 1 1-7.967.517 4 4 0 1 1-7.967-.517"}],["path",{"d":"M6 18a4 4 0 0 1-2-7.465"}],["path",{"d":"M6.004 5.125a4 4 0 0 0-2.526 5.77"}]],"calendar":[["path",{"d":"M8 2v3"}],["path",{"d":"M16 2v3"}],["rect",{"height":"18","rx":"2","width":"18","x":"3","y":"3"}],["path",{"d":"M3 9h18"}]],"camera":[["path",{"d":"M13.997 4a2 2 0 0 1 1.76 1.05l.486.9A2 2 0 0 0 18.003 7H20a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2h1.997a2 2 0 0 0 1.759-1.048l.489-.904A2 2 0 0 1 10.004 4z"}],["circle",{"cx":"12","cy":"13","r":"3"}]],"chart-column":[["path",{"d":"M3 3v16a2 2 0 0 0 2 2h16"}],["path",{"d":"M18 17V9"}],["path",{"d":"M13 17V5"}],["path",{"d":"M8 17v-3"}]],"chart-line":[["path",{"d":"M3 3v16a2 2 0 0 0 2 2h16"}],["path",{"d":"m19 9-5 5-4-4-3 3"}]],"chart-pie":[["path",{"d":"M21 12c.552 0 1.005-.449.95-.998a10 10 0 0 0-8.953-8.951c-.55-.055-.998.398-.998.95v8a1 1 0 0 0 1 1z"}],["path",{"d":"M21.21 15.89A10 10 0 1 1 8 2.83"}]],"cloud":[["path",{"d":"M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9"}]],"code":[["path",{"d":"m16 18 6-6-6-6"}],["path",{"d":"m8 6-6 6 6 6"}]],"cpu":[["path",{"d":"M12 20v2"}],["path",{"d":"M12 2v2"}],["path",{"d":"M17 20v2"}],["path",{"d":"M17 2v2"}],["path",{"d":"M2 12h2"}],["path",{"d":"M2 17h2"}],["path",{"d":"M2 7h2"}],["path",{"d":"M20 12h2"}],["path",{"d":"M20 17h2"}],["path",{"d":"M20 7h2"}],["path",{"d":"M7 20v2"}],["path",{"d":"M7 2v2"}],["rect",{"height":"16","rx":"2","width":"16","x":"4","y":"4"}],["rect",{"height":"8","rx":"1","width":"8","x":"8","y":"8"}]],"credit-card":[["rect",{"height":"14","rx":"2","width":"20","x":"2","y":"5"}],["line",{"x1":"2","x2":"22","y1":"10","y2":"10"}],["path",{"d":"M6 14h2"}]],"database":[["ellipse",{"cx":"12","cy":"5","rx":"9","ry":"3"}],["path",{"d":"M3 5v14a9 3 0 0 0 18 0V5"}],["path",{"d":"M3 12a9 3 0 0 0 18 0"}]],"download":[["path",{"d":"M12 15V3"}],["path",{"d":"M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"}],["path",{"d":"m7 10 5 5 5-5"}]],"globe":[["circle",{"cx":"12","cy":"12","r":"10"}],["path",{"d":"M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"}],["path",{"d":"M2 12h20"}]],"hard-drive":[["path",{"d":"M10 16h.01"}],["path",{"d":"M2.212 11.577a2 2 0 0 0-.212.896V18a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-5.527a2 2 0 0 0-.212-.896L18.55 5.11A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"}],["path",{"d":"M21.946 12.013H2.054"}],["path",{"d":"M6 16h.01"}]],"house":[["path",{"d":"M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8"}],["path",{"d":"M3 10a2 2 0 0 1 .709-1.528l7-6a2 2 0 0 1 2.582 0l7 6A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"}]],"key":[["path",{"d":"m2 21 9.6-9.6"}],["path",{"d":"m7.5 15.5 2.3 2.3a1 1 0 0 1 0 1.4l-2.1 2.1a1 1 0 0 1-1.4 0L4 19"}],["circle",{"cx":"15.5","cy":"7.5","r":"5.5"}]],"laptop":[["path",{"d":"M18 5a2 2 0 0 1 2 2v8.526a2 2 0 0 0 .212.897l1.068 2.127a1 1 0 0 1-.9 1.45H3.62a1 1 0 0 1-.9-1.45l1.068-2.127A2 2 0 0 0 4 15.526V7a2 2 0 0 1 2-2z"}],["path",{"d":"M20.054 15.987H3.946"}]],"map":[["path",{"d":"M14.106 5.553a2 2 0 0 0 1.788 0l3.659-1.83A1 1 0 0 1 21 4.619v12.764a1 1 0 0 1-.553.894l-4.553 2.277a2 2 0 0 1-1.788 0l-4.212-2.106a2 2 0 0 0-1.788 0l-3.659 1.83A1 1 0 0 1 3 19.381V6.618a1 1 0 0 1 .553-.894l4.553-2.277a2 2 0 0 1 1.788 0z"}],["path",{"d":"M15 5.764v15"}],["path",{"d":"M9 3.236v15"}]],"map-pin":[["path",{"d":"M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0"}],["circle",{"cx":"12","cy":"10","r":"3"}]],"message-circle":[["path",{"d":"M2.992 16.342a2 2 0 0 1 .094 1.167l-1.065 3.29a1 1 0 0 0 1.236 1.168l3.413-.998a2 2 0 0 1 1.099.092 10 10 0 1 0-4.777-4.719"}]],"message-square":[["path",{"d":"M22 17a2 2 0 0 1-2 2H6.828a2 2 0 0 0-1.414.586l-2.202 2.202A.71.71 0 0 1 2 21.286V5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2z"}]],"mic":[["path",{"d":"M12 19v3"}],["path",{"d":"M19 10v2a7 7 0 0 1-14 0v-2"}],["rect",{"height":"13","rx":"3","width":"6","x":"9","y":"2"}]],"monitor":[["rect",{"height":"14","rx":"2","width":"20","x":"2","y":"3"}],["line",{"x1":"8","x2":"16","y1":"21","y2":"21"}],["line",{"x1":"12","x2":"12","y1":"17","y2":"21"}]],"package":[["path",{"d":"M11 21.73a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73z"}],["path",{"d":"M12 22V12"}],["polyline",{"points":"3.29 7 12 12 20.71 7"}],["path",{"d":"m7.5 4.27 9 5.15"}]],"pencil":[["path",{"d":"M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z"}],["path",{"d":"m15 5 4 4"}]],"phone":[["path",{"d":"M13.832 16.568a1 1 0 0 0 1.213-.303l.355-.465A2 2 0 0 1 17 15h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2A18 18 0 0 1 2 4a2 2 0 0 1 2-2h3a2 2 0 0 1 2 2v3a2 2 0 0 1-.8 1.6l-.468.351a1 1 0 0 0-.292 1.233 14 14 0 0 0 6.392 6.384"}]],"refresh-cw":[["path",{"d":"M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"}],["path",{"d":"M21 3v5h-5"}],["path",{"d":"M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"}],["path",{"d":"M8 16H3v5"}]],"server":[["rect",{"height":"8","rx":"2","ry":"2","width":"20","x":"2","y":"2"}],["rect",{"height":"8","rx":"2","ry":"2","width":"20","x":"2","y":"14"}],["line",{"x1":"6","x2":"6.01","y1":"6","y2":"6"}],["line",{"x1":"6","x2":"6.01","y1":"18","y2":"18"}]],"settings":[["path",{"d":"M9.671 4.136a2.34 2.34 0 0 1 4.659 0 2.34 2.34 0 0 0 3.319 1.915 2.34 2.34 0 0 1 2.33 4.033 2.34 2.34 0 0 0 0 3.831 2.34 2.34 0 0 1-2.33 4.033 2.34 2.34 0 0 0-3.319 1.915 2.34 2.34 0 0 1-4.659 0 2.34 2.34 0 0 0-3.32-1.915 2.34 2.34 0 0 1-2.33-4.033 2.34 2.34 0 0 0 0-3.831A2.34 2.34 0 0 1 6.35 6.051a2.34 2.34 0 0 0 3.319-1.915"}],["circle",{"cx":"12","cy":"12","r":"3"}]],"shield":[["path",{"d":"M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"}]],"shopping-cart":[["path",{"d":"m2.05 2.05 1.099-.028a1 1 0 0 1 1.008.815l2.69 14.347A1 1 0 0 0 7.83 18H18"}],["path",{"d":"M4.563 5h16.435a1 1 0 0 1 .981 1.204l-1.026 6.226A2 2 0 0 1 18.962 14H6.25"}],["circle",{"cx":"18","cy":"20","r":"2"}],["circle",{"cx":"8","cy":"20","r":"2"}]],"smartphone":[["rect",{"height":"20","rx":"2","ry":"2","width":"12","x":"6","y":"2"}],["path",{"d":"M12 18h.01"}]],"sparkles":[["path",{"d":"M11.017 2.814a1 1 0 0 1 1.966 0l1.051 5.558a2 2 0 0 0 1.594 1.594l5.558 1.051a1 1 0 0 1 0 1.966l-5.558 1.051a2 2 0 0 0-1.594 1.594l-1.051 5.558a1 1 0 0 1-1.966 0l-1.051-5.558a2 2 0 0 0-1.594-1.594l-5.558-1.051a1 1 0 0 1 0-1.966l5.558-1.051a2 2 0 0 0 1.594-1.594z"}],["path",{"d":"M20 2v4"}],["path",{"d":"M22 4h-4"}],["circle",{"cx":"4","cy":"20","r":"2"}]],"tag":[["path",{"d":"M12.586 2.586A2 2 0 0 0 11.172 2H4a2 2 0 0 0-2 2v7.172a2 2 0 0 0 .586 1.414l8.704 8.704a2.426 2.426 0 0 0 3.42 0l6.58-6.58a2.426 2.426 0 0 0 0-3.42z"}],["circle",{"cx":"7.5","cy":"7.5","fill":"currentColor","r":".5"}]],"terminal":[["path",{"d":"M12 19h8"}],["path",{"d":"m4 17 6-6-6-6"}]],"trash-2":[["path",{"d":"M10 11v6"}],["path",{"d":"M14 11v6"}],["path",{"d":"M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"}],["path",{"d":"M3 6h18"}],["path",{"d":"M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"}]],"upload":[["path",{"d":"M12 3v12"}],["path",{"d":"m17 8-5-5-5 5"}],["path",{"d":"M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"}]],"users":[["path",{"d":"M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"}],["path",{"d":"M16 3.128a4 4 0 0 1 0 7.744"}],["path",{"d":"M22 21v-2a4 4 0 0 0-3-3.87"}],["circle",{"cx":"9","cy":"7","r":"4"}]],"video":[["path",{"d":"m16 13 5.223 3.482a.5.5 0 0 0 .777-.416V7.87a.5.5 0 0 0-.752-.432L16 10.5"}],["rect",{"height":"12","rx":"2","width":"14","x":"2","y":"6"}]],"wifi":[["path",{"d":"M12 20h.01"}],["path",{"d":"M2 8.82a15 15 0 0 1 20 0"}],["path",{"d":"M5 12.859a10 10 0 0 1 14 0"}],["path",{"d":"M8.5 16.429a5 5 0 0 1 7 0"}]],"zap":[["path",{"d":"M15.914 4a1.5 1.5 0 0 0-2.474-1.561l-9 9A1.5 1.5 0 0 0 5.5 14h4.002a.5.5 0 0 1 .471.666L8.086 20a1.5 1.5 0 0 0 2.475 1.56l9-9A1.5 1.5 0 0 0 18.5 10h-3.997a.5.5 0 0 1-.472-.667z"}]]},"people":{"defaults":{"face":"#2b1d1a","hair":"#3b2a20","legs":"dim","shirt":"accent","skin":"#f2c29b"},"hand":{"defaults":{"skin":"#ffffff"},"parts":[["path",{"d":"M128 40c0-22.1 17.9-40 40-40s40 17.9 40 40l0 148.2c8.5-7.6 19.7-12.2 32-12.2c20.6 0 38.2 13 45 31.2c8.8-9.3 21.2-15.2 35-15.2c25.3 0 46 19.5 47.9 44.3c8.5-7.7 19.8-12.3 32.1-12.3c26.5 0 48 21.5 48 48l0 48 0 16 0 48c0 70.7-57.3 128-128 128l-16 0-64 0-.1 0-5.2 0c-5 0-9.9-.3-14.7-1c-55.3-5.6-106.2-34-140-79L8 336c-13.3-17.7-9.7-42.7 8-56s42.7-9.7 56 8l56 74.7L128 40z","fill":"skin"}],["path",{"d":"M160 64c0-8.8 7.2-16 16-16s16 7.2 16 16l0 136c0 10.3 6.6 19.5 16.4 22.8s20.6-.1 26.8-8.3c3-3.9 7.6-6.4 12.8-6.4c8.8 0 16 7.2 16 16c0 10.3 6.6 19.5 16.4 22.8s20.6-.1 26.8-8.3c3-3.9 7.6-6.4 12.8-6.4c7.8 0 14.3 5.6 15.7 13c1.6 8.2 7.3 15.1 15.1 18s16.7 1.6 23.3-3.6c2.7-2.1 6.1-3.4 9.9-3.4c8.8 0 16 7.2 16 16l0 16 0 104c0 39.8-32.2 72-72 72l-56 0-59.8 0-.9 0c-37.4 0-72.4-18.7-93.2-49.9L50.7 312.9c-4.9-7.4-2.9-17.3 4.4-22.2s17.3-2.9 22.2 4.4L116 353.2c5.9 8.8 16.8 12.7 26.9 9.7s17-12.4 17-23l0-19.9 0-256zM176 0c-35.3 0-64 28.7-64 64l0 197.7C91.2 238 55.5 232.8 28.5 250.7C-.9 270.4-8.9 310.1 10.8 339.5L78.3 440.8c29.7 44.5 79.6 71.2 133.1 71.2l.9 0 59.8 0 56 0c66.3 0 120-53.7 120-120l0-104 0-16c0-35.3-28.7-64-64-64c-4.5 0-8.8 .5-13 1.3c-11.7-15.4-30.2-25.3-51-25.3c-6.9 0-13.5 1.1-19.7 3.1C288.7 170.7 269.6 160 248 160c-2.7 0-5.4 .2-8 .5L240 64c0-35.3-28.7-64-64-64zm48 304c0-8.8-7.2-16-16-16s-16 7.2-16 16l0 96c0 8.8 7.2 16 16 16s16-7.2 16-16l0-96zm48-16c-8.8 0-16 7.2-16 16l0 96c0 8.8 7.2 16 16 16s16-7.2 16-16l0-96c0-8.8-7.2-16-16-16zm80 16c0-8.8-7.2-16-16-16s-16 7.2-16 16l0 96c0 8.8 7.2 16 16 16s16-7.2 16-16l0-96z","fill":"#1a1a1c"}]],"tip":[22,0],"view":[56,64],"viewbox":[448,512]},"person":{"arm":{"fore":32,"hand":7.5,"left":[76,90],"right":[124,90],"upper":36,"width":13},"mouth":{"closed":1.2,"cx":100,"cy":58,"fill":"face","open":4.5,"rx":6},"parts":[["rect",{"fill":"legs","height":86,"rx":8,"width":16,"x":82,"y":150}],["rect",{"fill":"legs","height":86,"rx":8,"width":16,"x":102,"y":150}],["rect",{"fill":"skin","height":20,"rx":4,"width":14,"x":93,"y":62}],["path",{"d":"M76 96a18 18 0 0 1 18-16h12a18 18 0 0 1 18 16l4 64H72z","fill":"shirt"}],["circle",{"cx":100,"cy":46,"fill":"skin","r":24}],["path",{"d":"M75 46a25 25 0 0 1 50 0c-7-7-15-10-25-10s-18 3-25 10z","fill":"hair"}],["circle",{"cx":91,"cy":47,"fill":"face","r":2.6}],["circle",{"cx":109,"cy":47,"fill":"face","r":2.6}]],"props":{"laptop":[["rect",{"fill":"#c9ced6","height":48,"rx":4,"width":76,"x":62,"y":120}],["rect",{"fill":"#9aa1ab","height":6,"rx":3,"width":92,"x":54,"y":166}],["circle",{"cx":100,"cy":144,"fill":"#e8ebef","r":4}]],"phone":["rect",{"fill":"#2b2f36","height":24,"rx":3,"stroke":"#c9ced6","stroke-width":1.5,"width":12,"x":-10,"y":-16}]},"view":[200,240]},"poses":{"laptop":{"laptop":1,"left":[8,-62],"phone":0,"right":[8,-62],"swing":0},"phone-call":{"laptop":0,"left":[14,-8],"phone":1,"right":[114,123],"swing":0},"point":{"laptop":0,"left":[14,-8],"phone":0,"right":[92,-4],"swing":0},"stand":{"laptop":0,"left":[14,-8],"phone":0,"right":[14,-8],"swing":0},"wave":{"laptop":0,"left":[14,-8],"phone":0,"right":[150,25],"swing":18}},"roles":["skin","hair","shirt"]}}; // python -m reelspec.elements_people
  const P = DATA.people, SVGNS = 'http://www.w3.org/2000/svg';
  const TALK_HZ = 2.6, WAVE_HZ = 1.4; // mouth openings and wave sways a second
  R.icons = DATA.icons;

  const svgEl = (tag, attrs) => {
    const e = document.createElementNS(SVGNS, tag);
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
    return e;
  };
  // role name -> colour: palette [skin, hair, shirt] over the defaults; anything else as given
  const colours = (el, own) => {
    const c = { ...P.defaults, ...own };
    P.roles.forEach((r, i) => { if ((el.palette || [])[i] != null) c[r] = el.palette[i]; });
    return (v) => paint(Object.hasOwn(c, v) ? c[v] : v, v);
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

  // A pose's numbers blended a -> b at p (arrays by entry).
  const mix = (a, b, p) => Object.fromEntries(Object.keys(b).map((k) => [k,
    Array.isArray(b[k]) ? b[k].map((v, i) => a[k][i] + (v - a[k][i]) * p) : a[k] + (b[k] - a[k]) * p]));
  // the tweened pose while it is still the element's pose (a later `set pose` replaces it)
  const poseOf = (st) => { const q = st.props._pose; return q && q.name === st.props.pose ? q : P.poses[st.props.pose || 'stand']; };
  R.action('pose', {
    dur: 0.4,
    apply(st, p, e) { st.props._pose = { ...mix(poseOf(st), P.poses[e.pose], p), name: e.pose }; st.props.pose = e.pose; },
  });

  // An arm from its shoulder: [shoulder, elbow, hand] points, angles from straight down.
  const rad = (d) => (d * Math.PI) / 180;
  function arm(side, [s, e], sway) {
    const A = P.person.arm, [x, y] = A[side], k = side === 'left' ? -1 : 1, f = s + e + sway;
    const ex = x + k * A.upper * Math.sin(rad(s)), ey = y + A.upper * Math.cos(rad(s));
    return [[x, y], [ex, ey], [ex + k * A.fore * Math.sin(rad(f)), ey + A.fore * Math.cos(rad(f))]];
  }
  // 0..1 mouth opening while talking: uneven syllables, from t alone
  const talk = (t) => Math.abs(Math.sin(2 * Math.PI * TALK_HZ * t)) * (0.55 + 0.45 * Math.abs(Math.sin(2 * Math.PI * 0.7 * t + 1)));

  R.element('person', {
    size: P.person.view,
    build(node, el) {
      const D = P.person, colour = colours(el), g = box(D.view);
      parts(g, D.parts, colour);
      const M = D.mouth, mouth = svgEl('ellipse', { cx: M.cx, cy: M.cy, rx: M.rx, ry: M.closed, fill: colour(M.fill) });
      g.appendChild(mouth);
      const limb = { 'fill': 'none', 'stroke': colour('shirt'), 'stroke-width': D.arm.width, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' };
      const arms = ['left', 'right'].map(() => g.appendChild(svgEl('polyline', limb)));
      arms.forEach((a) => { a.style.filter = 'brightness(0.88)'; }); // sleeves stand out from the torso
      const phone = svgEl('g', {});
      parts(phone, [D.props.phone], colour);
      g.appendChild(phone);
      const hands = ['left', 'right'].map(() => g.appendChild(svgEl('circle', { r: D.arm.hand, fill: colour('skin') })));
      const laptop = svgEl('g', {});
      parts(laptop, D.props.laptop, colour);
      g.appendChild(laptop);
      node.appendChild(g);
      return {
        update(st, t) {
          const q = poseOf(st), sway = q.swing * Math.sin(2 * Math.PI * WAVE_HZ * t);
          ['left', 'right'].forEach((side, i) => {
            const pts = arm(side, q[side], side === 'right' ? sway : 0), [hx, hy] = pts[2];
            arms[i].setAttribute('points', pts.map((xy) => xy.join(',')).join(' '));
            hands[i].setAttribute('cx', hx); hands[i].setAttribute('cy', hy);
            if (side === 'right') phone.setAttribute('transform', 'translate(' + hx + ' ' + hy + ')');
          });
          phone.style.opacity = String(q.phone);
          laptop.style.opacity = String(q.laptop);
          mouth.setAttribute('ry', String(st.props.talking ? M.closed + (M.open - M.closed) * talk(t) : M.closed));
        },
      };
    },
  });

  // Like the cursor element (annotations.js): its tip on `at` or the target's centre, so
  // move, hover, click and tap (actions/cursor.js) work on it unchanged.
  R.element('hand', {
    size: P.hand.view,
    targets: ['target'],
    build(node, el) {
      // Font Awesome Free 6.7.2 hand-pointer by @fonticons - https://fontawesome.com (CC BY 4.0):
      // the solid path fills it, the regular path outlines it (LICENSES/fontawesome.txt)
      const H = P.hand, [w, h] = H.view, [tx, ty] = H.tip, g = box(H.viewbox);
      g.setAttribute('width', w); g.setAttribute('height', h);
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
