# Maps

Load when a scene shows where something is: a country, a route, offices, a trip.

Example: `examples/explainers/maps.yaml`.

- `{ type: map, id: trip, area: europe, highlight: [ES, IT] }`. `area`: `world` (default), a
  continent, a country or a list; the map frames it, and what is round it fades at the edges.
  `edge: cut` for a map that fills the frame, `around: false` for the area alone.
- Countries by code (`ES`, `JPN`) or English name. `highlight: { ES: accent, FR: "#5cc8ff" }`
  gives each its colour. `fill`, `stroke` and `width` are the land's and the borders'.
- `points: [{ id: madrid, lat: 40.4, lon: -3.7, text: Madrid, side: left }]`; `country: ES` in
  place of `lat` and `lon` puts it mid-country. Look the coordinates up rather than guess them.
  `size: 0` is a name without a dot. Few points: two names that touch need another `side`.
- `weather: rain` on a point draws it there, moving, in place of the dot (`size` 90 px), its `text`
  beside it: `sun`, `moon`, `partly-cloudy`, `cloudy`, `rain`, `storm`, `snow`, `fog`, `wind`
  (example: `examples/explainers/forecast.yaml`).
- `routes: [{ from: madrid, to: tokyo, bend: 0.2, dash: true, color: accent }]` between points
  or countries. A trip with turns is a chain of them through points of `size: 0`. On the map of
  the world a route over the Pacific leaves at one side and comes in at the other.
- The highlighted countries, then points and routes show one by one from `start` over `dur`, a
  route for twice as long as the rest; a place shows as its first route gets there. An action
  that enters a piece (`pop-in` on `trip#madrid`) shows it at its own time in their place.
- Pieces are targets: `trip#ES` (by code), `trip#madrid`, `trip#madrid->tokyo`. Zoom the camera
  on a country with `{ target: camera, action: zoom-to, to: "trip#ES", scale: 3 }`; send a
  plane with `{ target: plane, action: along, path: "trip#madrid->tokyo", rotate: auto }`.
- Night falls over it by itself: `night: { date: "2026-12-03", zone: Europe/Madrid, at: 1, dur: 8 }`.
  In a point's `text`, `{sunset}` becomes the true time there (`"Madrid {sunset}"`: Madrid 17:49)
  and the point shows as the dark reaches it; another date gives the other times. `from`, `to`:
  the clock at its start and end. `water: "#bfdcec"` colours the sea.
- A label of your own at a place: `{ type: callout, target: "trip#madrid", text: "Madrid 17:49",
  side: left }`. It finds the place by itself, so nothing needs measuring.
- Borders are Natural Earth's, as they are held on the ground; a place a few km across
  has no outline, so give it a point.
