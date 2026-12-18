// Screenshots figures by id:  node shoot.js <page.html> <outDir> [--scale 1|1.5|2] [id or pattern ...]
// With no id, every figure. A pattern uses "*", for example "emp-widget-*". The folder must be outside the repository.
const fs = require('fs');
const path = require('path');
const { REPO, launch, open, wanted } = require('./page');

(async () => {
  const args = process.argv.slice(2);
  const at = args.indexOf('--scale');
  const scale = at < 0 ? 1 : Number(args.splice(at, 2)[1]);
  const [file, out, ...patterns] = args;
  if (!file || !out || !(scale > 0)) throw new Error('usage: node shoot.js <page.html> <outDir> [--scale 1.5] [id or pattern ...]');
  const folder = path.resolve(out);
  const inside = path.relative(REPO, folder);
  if (!inside.startsWith('..') && !path.isAbsolute(inside)) throw new Error(`screenshots stay out of the repository: ${folder}`);
  fs.mkdirSync(folder, { recursive: true });
  const browser = await launch();
  const { page, problems } = await open(browser, file, { scale, width: 1400, height: 1400 });   // taller than any figure: Chromium leaves out what lies below the window
  await page.addStyleTag({ content: '.pg-menu{display:none!important}' });
  const ids = await wanted(page, patterns);
  for (const id of ids) await page.locator(`[id="${id}"]`).screenshot({ path: path.join(folder, `${id}.png`) });
  await browser.close();
  console.log(`${ids.length} figures at ${scale}x in ${folder}`);
  if (!ids.length) problems.push('no figure matches');
  if (problems.length) { console.error(problems.join('\n')); process.exitCode = 1; }
})().catch((e) => { console.error(e.message); process.exitCode = 1; });
