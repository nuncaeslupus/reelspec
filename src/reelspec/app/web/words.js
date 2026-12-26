// What the checks find, in the words of someone who makes videos, not storyboards.
const WORDS = {
  'E-OVERFLOW': 'something runs past the edge or does not fit',
  'E-LENGTH': 'the video is longer than allowed where it goes',
  'E-LAYOUT': 'two parts of a diagram are on top of each other',
  'E-FONT-MIN': 'a text is too small to read',
  'E-SAFE-AREA': 'something is under the buttons of the app that will show it',
  'E-SIZE-BUDGET': 'the file is too large for where it goes',
  'E-ASSET': 'a picture or a clip can’t be found',
  'W-CONTRAST': 'a text is hard to tell from what is behind it',
  'W-CROWDED': 'there is too much at once',
  'W-EDGE': 'something is very close to the edge',
  'W-GLYPH-MISSING': 'the font lacks some of the letters',
  'W-MOTION-FAST': 'something moves too fast to follow',
  'W-MOTION-CUTS': 'too many changes in a short time',
  'W-OVERLAP': 'two things are on top of each other',
  'W-READING-TIME': 'a text goes before it can be read',
  'W-STATIC-HOLD': 'nothing moves for a while',
  'W-MEDIA-SIZE': 'a clip makes the file very large',
  'E-FONT': 'a font could not be fetched, so some text looks different',
};

/** The findings as `{ words, place, more }`: each thing once, and where a click leads. */
export function said(findings) {
  const out = new Map();
  for (const f of findings) {
    const [place] = /^\/scenes\/\d+(\/canvas\/elements\/\d+)?/.exec(f.pointer) || [''];
    const words = WORDS[f.code] || f.message;
    const scene = place && `Scene ${Number(place.split('/')[2]) + 1}: `;
    const line = scene ? scene + words : words[0].toUpperCase() + words.slice(1);
    if (!out.has(line)) out.set(line, { words: line, place, more: f.message });
  }
  return [...out.values()];
}
