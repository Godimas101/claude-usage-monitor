// Opens a mockup page in a headless browser, for shoot.js, measure.js and audit.js. Set CHROMIUM_PATH to an installed Chromium
// or headless shell when Playwright's own browser is missing, and NODE_PATH to where the playwright package is.
const path = require('path');
const { pathToFileURL } = require('url');
const { chromium } = require(process.env.PLAYWRIGHT_PATH || 'playwright');

const REPO = path.resolve(__dirname, '..', '..', '..');

async function open(browser, file, { scale = 1, width = 1500, height = 3200 } = {}) {
  const context = await browser.newContext({ deviceScaleFactor: scale, viewport: { width, height } });
  const page = await context.newPage();
  const problems = [];
  page.on('pageerror', (e) => problems.push(e.message));
  await page.goto(pathToFileURL(path.resolve(file)).href);
  await page.evaluate(() => document.fonts.ready);
  const failed = await page.evaluate(() => [...document.fonts].filter((f) => f.status === 'error').map((f) => f.family));
  failed.forEach((family) => problems.push(`font not loaded: ${family}`));
  return { page, problems };
}

const launch = () => chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});

// Every figure whose id matches a pattern ("*" is any run of characters), or every figure when there is none.
const wanted = (page, patterns) => page.evaluate((list) => {
  if (!list.length) return [...document.querySelectorAll('[data-fig]')].map((el) => el.id);
  const tests = list.map((p) => new RegExp(`^${p.split('*').map((s) => s.replace(/[.+?^${}()|[\]\\]/g, '\\$&')).join('.*')}$`));
  return [...document.querySelectorAll('[id]')].map((el) => el.id).filter((id) => tests.some((t) => t.test(id)));
}, patterns);

module.exports = { REPO, launch, open, wanted };
