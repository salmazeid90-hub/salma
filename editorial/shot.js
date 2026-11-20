// Usage: node shot.js page.html out.png [width height scale]
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const [html, out, w = 1080, h = 1350, s = 2] = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: +w, height: +h }, deviceScaleFactor: +s });
  await page.goto('file://' + path.resolve(html));
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(200);
  await page.screenshot({ path: out, omitBackground: false });
  await browser.close();
})();
