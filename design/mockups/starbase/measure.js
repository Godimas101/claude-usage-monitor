// The boxes of every part of a figure, in logical px from the art's top left corner, as JSON for the drawing recipe:
//   node measure.js <page.html> <id or pattern> [...]
// A part is {part, x, y, w, h} with its fill, its text (words, font, size, weight, tracking, colour, baseline) and its
// ::before and ::after as the browser computed them.
const { launch, open, wanted } = require('./page');

const parts = (id) => {
  const round = (v) => Math.round(v * 100) / 100;
  const shot = document.getElementById(id);
  const art = shot.matches('[data-fig]') ? shot.firstElementChild || shot : shot;
  const zero = art.getBoundingClientRect();
  const pen = document.createElement('canvas').getContext('2d');
  const look = (cs) => {
    const out = {};
    if (cs.backgroundColor !== 'rgba(0, 0, 0, 0)') out.fill = cs.backgroundColor;
    if (cs.backgroundImage !== 'none') out.image = cs.backgroundImage;
    if (cs.clipPath !== 'none') out.clip = cs.clipPath;
    if (cs.borderRadius !== '0px') out.radius = cs.borderRadius;
    if (cs.borderStyle !== 'none' && /[1-9]/.test(cs.borderWidth)) out.border = `${cs.borderWidth} ${cs.borderStyle} ${cs.borderColor}`;
    if (cs.transform !== 'none') out.transform = cs.transform;
    if (cs.boxShadow !== 'none') out.shadow = cs.boxShadow;
    return out;
  };
  const found = [];
  for (const el of [art, ...art.querySelectorAll('*')]) {
    const cs = getComputedStyle(el), box = el.getBoundingClientRect();
    if (cs.display === 'none' || (!box.width && !box.height)) continue;
    const names = el.getAttribute('class');
    const part = { part: names ? `${el.localName}.${names.trim().split(/\s+/).join('.')}` : el.localName,
      x: round(box.x - zero.x), y: round(box.y - zero.y), w: round(box.width), h: round(box.height), ...look(cs) };
    for (const node of el.childNodes) {
      if (node.nodeType !== 3 || !node.data.trim()) continue;
      const range = document.createRange();
      range.selectNodeContents(node);
      const run = range.getBoundingClientRect();
      pen.font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
      pen.fontStretch = parseFloat(cs.fontStretch) < 90 ? 'condensed' : 'normal';
      const m = pen.measureText('0');
      const k = run.height / (m.fontBoundingBoxAscent + m.fontBoundingBoxDescent) || 1;
      part.text = { words: (part.text ? part.text.words : '') + node.data, x: round(run.x - zero.x), w: round(run.width),
        baseline: round(run.y - zero.y + m.fontBoundingBoxAscent * k), family: cs.fontFamily, size: cs.fontSize, weight: cs.fontWeight,
        style: cs.fontStyle, stretch: cs.fontStretch, tracking: cs.letterSpacing, colour: cs.color };
    }
    for (const which of ['::before', '::after']) {
      const p = getComputedStyle(el, which);
      if (p.content === 'none' || p.content === 'normal' || p.display === 'none') continue;
      part[which.slice(2)] = { content: p.content, left: p.left, top: p.top, w: p.width, h: p.height, ...look(p),
        ...(p.maskImage && p.maskImage !== 'none' ? { mask: p.maskImage } : {}) };
    }
    found.push(part);
  }
  return { size: [round(zero.width), round(zero.height)], parts: found };
};

(async () => {
  const [file, ...patterns] = process.argv.slice(2);
  if (!file || !patterns.length) throw new Error('usage: node measure.js <page.html> <id or pattern> [...]');
  const browser = await launch();
  const { page, problems } = await open(browser, file);
  const out = {};
  for (const id of await wanted(page, patterns)) out[id] = await page.evaluate(parts, id);
  await browser.close();
  console.log(JSON.stringify(out, null, 1));
  if (problems.length) { console.error(problems.join('\n')); process.exitCode = 1; }
})().catch((e) => { console.error(e.message); process.exitCode = 1; });
