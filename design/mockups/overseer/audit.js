// What check.py reads:  node audit.js <page.html> <folder>   (Starbase's audit, with Overseer's parts)
// Writes <folder>/audit.json (the figures; every run of text with the box of its ink, its colour and whether it is cut; the
// overlaps; the words of each widget) and <folder>/<figure>.png, each figure without its text, to find what is behind it.
const fs = require('fs');
const path = require('path');
const { launch, open } = require('./page');

const audit = () => {
  const pen = document.createElement('canvas').getContext('2d');
  const ROOTS = '.w, .s, .dash';
  // the boxes a text must stay inside, besides its surface: its screen, its printed label's room, its card
  const ROOMS = '.scr-in, .prn, .scr, .c';
  // what stays on one line; every run of a widget and a strip does too, but a message or a guard block drawn on two lines
  const SINGLE = 'button, th, td, .c-head, .c-line, .chip, .tag, .m, .d-bar, .d-nav, .d-head, .d-msg, .axis, .duo, .fcell, .nm-stat-v';
  // a computed colour with no alpha: "rgb(...)", or "color(srgb ...)" without "/ a"
  const opaque = (c) => c.startsWith('rgb(') || (c.startsWith('color(') && !c.includes('/'));
  const visible = (el) => {
    const cs = getComputedStyle(el), r = el.getBoundingClientRect();
    return cs.display !== 'none' && cs.visibility !== 'hidden' && cs.fontSize !== '0px' && r.width > 0 && r.height > 0;
  };

  // The ink of a run of text: what its glyphs cover, not its line box.
  function inks(node, el, cs) {
    const range = document.createRange();
    range.selectNodeContents(node);
    const rects = [...range.getClientRects()].filter((r) => r.width > 0.5 && r.height > 0.5);
    if (el.namespaceURI.endsWith('svg')) return rects.map((r) => ({ box: r, l: r.left, r: r.right, t: r.top + r.height * 0.2, b: r.bottom - r.height * 0.2 }));
    let words = node.data.replace(/\s+/g, ' ');
    if (cs.textTransform === 'uppercase') words = words.toUpperCase();
    pen.font = `${cs.fontStyle} ${cs.fontWeight} ${parseFloat(cs.fontSize) * 20}px ${cs.fontFamily}`;   // large: ink is measured in whole px
    pen.fontStretch = parseFloat(cs.fontStretch) < 90 ? 'condensed' : 'normal';
    pen.letterSpacing = `${(parseFloat(cs.letterSpacing) || 0) * 20}px`;
    const m = pen.measureText(words.trim());
    const one = rects.length === 1;
    // the scale of the ink: the measure's size, and the figure's own (a strip drawn smaller)
    const k = one ? rects[0].width / m.width : 1 / 20;
    return rects.map((r) => {
      const base = r.top + Math.round(m.fontBoundingBoxAscent / 20) * 20 * k;
      return { box: r, l: one ? r.left - m.actualBoundingBoxLeft * k : r.left, r: one ? r.left + m.actualBoundingBoxRight * k : r.right,
        t: base - m.actualBoundingBoxAscent * k, b: base + m.actualBoundingBoxDescent * k };
    });
  }

  const out = {};
  const only = window.only = (id) => document.querySelectorAll('.pg-fig').forEach((e) => e.classList.toggle('is-now', !!e.querySelector(`[id="${id}"]`)));
  for (const fig of document.querySelectorAll('[data-fig]')) {
    only(fig.id);
    const zero = fig.getBoundingClientRect();
    const texts = [], overlaps = [];
    const walk = document.createTreeWalker(fig, NodeFilter.SHOW_TEXT);
    for (let node = walk.nextNode(); node; node = walk.nextNode()) {
      const el = node.parentElement, root = el.closest(ROOTS);
      if (!node.data.trim() || !root || !visible(el) || el.closest('option')) continue;
      const cs = getComputedStyle(el), runs = inks(node, el, cs);
      const clippers = [];                          // an element that is clipped at a point cannot be hit there
      for (let e = el; e !== fig; e = e.parentElement) {
        const own = getComputedStyle(e);
        if (own.clipPath !== 'none' || own.overflowX !== 'visible') clippers.push(e);
      }
      const lines = new Set(runs.map((ink) => Math.round(ink.box.top))).size;
      // a faded screen (not live): its contents are drawn, then laid over the screen at the product of their opacities. What
      // check.py needs to composite the ink as the browser does: that product, the first opaque plate under the text inside the
      // faded part (or none), and the plateau of the screen it lies on (a .scr, or the .scr before a .scr-in)
      let fade = 1, plate = null, faded = null;
      for (let e = el; e && e !== fig; e = e.parentElement) {
        const own = getComputedStyle(e), op = parseFloat(own.opacity);
        if (op < 1) { fade *= op; faded = e; }
      }
      if (faded) {
        for (let e = el; e; e = e.parentElement) {
          const bg = getComputedStyle(e).backgroundColor;
          if (opaque(bg)) { plate = bg; break; }
          if (e === faded) break;
        }
      }
      const pane = el.closest('.scr') || el.closest('.scr-in')?.previousElementSibling;
      const plateau = pane && pane.matches('.scr') ? getComputedStyle(pane).backgroundColor : null;
      for (const ink of runs) {
        // cut: outside its card or its figure, or clipped by a plate (tested where glyphs are, not at the corners of their box)
        const rooms = [root, el.closest(ROOMS)].filter(Boolean).map((e) => e.getBoundingClientRect());
        const over = Math.max(0, ...rooms.map((room) => Math.max(room.left - ink.l, ink.r - room.right, room.top - ink.t, ink.b - room.bottom)));
        const { l, r, t, b } = ink, mid = (l + r) / 2, low = t + (b - t) * 0.75, high = t + (b - t) * 0.25;
        const points = [[l + 0.6, high], [l + 0.6, low], [r - 0.6, high], [r - 0.6, low], [mid, t + 0.6], [mid, b - 0.6]];
        const clipped = points.filter(([x, y]) => { const hit = document.elementsFromPoint(x, y); return clippers.some((e) => !hit.includes(e)); }).length;
        const name = el.getAttribute('class') || (el.parentElement.getAttribute('class') || '') + ' ' + el.localName;
        texts.push({ words: node.data.trim().slice(0, 60), part: name.trim(), root, ink, over, clipped, lines, single: root.matches('.w, .s') ? !el.closest('.h-guard.is-two, .w-msg.is-two') : !!el.closest(SINGLE),
          colour: el.namespaceURI.endsWith('svg') ? cs.fill : cs.color, size: parseFloat(cs.fontSize), weight: Number(cs.fontWeight), fade, plate, plateau });
      }
    }
    for (let i = 0; i < texts.length; i++) {
      for (let j = i + 1; j < texts.length; j++) {
        const a = texts[i], b = texts[j];
        if (a.root !== b.root) continue;
        const w = Math.min(a.ink.r, b.ink.r) - Math.max(a.ink.l, b.ink.l), h = Math.min(a.ink.b, b.ink.b) - Math.max(a.ink.t, b.ink.t);
        if (w > 1 && h > 1) overlaps.push([`${a.part} "${a.words}"`, `${b.part} "${b.words}"`, Math.round(w * 10) / 10, Math.round(h * 10) / 10]);
      }
    }
    const shown = (el) => (el && visible(el) ? el.textContent.trim() : null);
    const widgets = [...fig.querySelectorAll('.w')].map((w) => {
      const part = (name) => shown(w.querySelector(name));
      return { title: part('.w-title, .h-title'), status: part('.w-status'), guard: part('.w-guard'), message: part('.w-msg'), block: part('.h-guard'),
        age: part('.w-age'), peak: part('.w-peak-v'), size: [w.offsetWidth, w.offsetHeight],
        rows: [...w.querySelectorAll('.w-row')].map((r) => {
          const cell = (name) => shown(r.querySelector(name));
          return { label: cell('.w-label'), chip: cell('.w-chip'), reset: cell('.w-reset'), percent: cell('.w-pct'), pace: cell('.h-pace'), share: cell('.h-share') };
        }) };
    });
    // the slot's box and the thumb's, from the strip's top left corner: one box in every state, the thumb in its middle; and
    // what else it holds, as ink: the word's glyphs (inks), with the plate's mark beside them (the triangle or the trefoil),
    // so that check.py can hold the word, or the mark and word together, to the box's middle
    const place = (el, s) => { const r = el.getBoundingClientRect(), o = s.getBoundingClientRect(); return [r.left - o.left, r.top - o.top, r.width, r.height]; };
    const held = (slot, s) => {
      const o = s.getBoundingClientRect(), cs = getComputedStyle(slot);
      const parts = [...slot.childNodes].filter((n) => n.nodeType === Node.TEXT_NODE && n.data.trim()).flatMap((n) => inks(n, slot, cs));
      const mark = slot.querySelector('.tri, .tref');
      if (mark) { const r = mark.getBoundingClientRect(); parts.push({ l: r.left, r: r.right, t: r.top, b: r.bottom }); }
      if (!parts.length) return null;
      const l = Math.min(...parts.map((p) => p.l)), r = Math.max(...parts.map((p) => p.r));
      const t = Math.min(...parts.map((p) => p.t)), b = Math.max(...parts.map((p) => p.b));
      return [l - o.left, t - o.top, r - l, b - t];
    };
    // every lamp, in the innermost figure that holds it: its kind, how the browser paints its disc (the fill and a gradient's
    // colours; the ring), and the severity plates its own surface shows (the strip's slot, the rows' chips, the limit cards')
    const lamps = [...fig.querySelectorAll(ROOTS)].filter((r) => r.closest('[data-fig]') === fig).map((r) => {
      const el = r.querySelector('.lamp, .os-lamp'), cs = getComputedStyle(el, el.matches('.os-lamp') ? '::after' : '::before');
      return { surface: r.matches('.dash') ? 'dashboard' : r.matches('.s') ? 'strip' : r.matches('.is-hover') ? 'hover' : 'widget',
        kind: el.className, fill: [cs.backgroundColor, ...(cs.backgroundImage.match(/rgba?\([^)]*\)|color\([^)]*\)/g) ?? [])],
        ring: parseFloat(cs.borderTopWidth) > 0 ? [cs.borderTopColor] : [], opacity: parseFloat(cs.opacity),
        plates: [...r.querySelectorAll('.s-slot, .w-chip, .c-sev-in')].filter((e) => /\bis-(warning|critical)\b/.test(e.className) && visible(e))
          .map((e) => ({ kind: e.className, colour: getComputedStyle(e).backgroundColor })) };
    });
    const strips = [...fig.querySelectorAll('.s')].map((s) => ({ size: [s.offsetWidth, s.offsetHeight],
      values: [...s.querySelectorAll('.s-v')].map((e) => e.textContent.trim()), mark: s.querySelector('.s-slot').textContent.trim() || (s.querySelector('.s-slot .thumb') ? 'thumb' : ''),
      slot: place(s.querySelector('.s-slot'), s), thumb: s.querySelector('.s-slot .thumb') ? place(s.querySelector('.s-slot .thumb'), s) : null,
      held: held(s.querySelector('.s-slot'), s) }));
    // the thumb beside LIVE in a framed cell (the band's LINK cell, the dashboard's two LINK screens), from the figure's top left
    // corner: its box; where the words beside it end (their advance, the spacing after the last letter with it); the cell's right
    // edge (the divider, or the screen's edge); and the top and foot it is centred between (the band's box, or the screen)
    const thumbs = [...fig.querySelectorAll('.thumb')].filter((t) => !t.closest('.s-slot') && visible(t)).map((t) => {
      const cell = t.closest('.cell, .scr'), frame = (t.closest('.w-band') || cell).getBoundingClientRect(), r = t.getBoundingClientRect();
      const range = document.createRange();
      const end = Math.max(...[...cell.querySelectorAll('.k, b')].map((e) => { range.selectNodeContents(e); return range.getBoundingClientRect().right; }));
      return { cell: cell.className, thumb: [r.left - zero.left, r.top - zero.top, r.width, r.height], end: end - zero.left,
        edge: cell.getBoundingClientRect().right - zero.left, top: frame.top - zero.top, foot: frame.bottom - zero.top };
    });
    const metal = [...fig.querySelectorAll('img.metal')].filter((e) => getComputedStyle(e).display !== 'none').map((e) => ({ name: e.dataset.metal, loaded: e.complete && e.naturalWidth > 0, w: e.offsetWidth, h: e.offsetHeight }));
    const narrow = [];
    const main = fig.querySelector('.d-main');
    const spill = main ? main.scrollHeight - main.clientHeight : 0;          // a page taller than its window
    out[fig.id] = { size: [fig.offsetWidth, fig.offsetHeight], overlaps, widgets, strips, lamps, thumbs, metal, narrow, spill,
      texts: texts.map((t) => ({ words: t.words, part: t.part, colour: t.colour, size: t.size, weight: t.weight, over: t.over, clipped: t.clipped, lines: t.lines, single: t.single,
        fade: t.fade, plate: t.plate, plateau: t.plateau,
        box: [t.ink.l - zero.left, t.ink.t - zero.top, t.ink.r - zero.left, t.ink.b - zero.top] })) };
  }
  return { ids: [...document.querySelectorAll('[id]')].map((e) => e.id), figures: out };
};

(async () => {
  const [file, folder] = process.argv.slice(2);
  fs.mkdirSync(folder, { recursive: true });
  const browser = await launch();
  const { page, problems } = await open(browser, file);
  // one figure at a time: a hidden one costs the browser nothing
  await page.addStyleTag({ content: '.pg-menu,.pg-h1,.pg-h2,.pg-p,.pg-fig:not(.is-now){display:none!important}' });
  const result = await page.evaluate(audit);
  await page.addStyleTag({ content: '*,*::before,*::after{-webkit-text-fill-color:transparent!important}svg text{fill:transparent!important}' });
  for (const id of Object.keys(result.figures)) {
    if (!result.figures[id].texts.length) continue;
    await page.evaluate((name) => window.only(name), id);
    await page.locator(`[id="${id}"]`).screenshot({ path: path.join(folder, `${id}.png`) });
  }
  await browser.close();
  fs.writeFileSync(path.join(folder, 'audit.json'), JSON.stringify({ ...result, problems }));
})().catch((e) => { console.error(e.message); process.exitCode = 1; });
