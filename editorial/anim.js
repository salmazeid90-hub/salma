// Usage: node anim.js page.html outDir fps seconds
// Calls window.render(t) for each frame and saves 2x JPEG frames.
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const [html, outDir, fps, secs] = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1350 }, deviceScaleFactor: 2 });
  await page.goto('file://' + path.resolve(html));
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(300);
  const n = Math.round(+fps * +secs);
  for (let i = 0; i < n; i++) {
    await page.evaluate(t => window.render(t), i / +fps);
    const name = String(i + 1).padStart(4, '0') + '.jpg';
    await page.screenshot({ path: path.join(outDir, name), type: 'jpeg', quality: 95 });
  }
  await browser.close();
})();
