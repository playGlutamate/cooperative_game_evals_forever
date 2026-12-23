// node shoot.js page.html out.png query script width height: one picture of a page that has everything inside.
const { chromium } = require("playwright");

(async () => {
  const [page, out, query, script, width, height] = process.argv.slice(2);
  const browser = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
  const tab = await browser.newPage({ viewport: { width: Number(width), height: Number(height) }, deviceScaleFactor: 2, reducedMotion: "reduce" });
  await tab.goto(`file://${page}?${query}`, { waitUntil: "load" });
  if (query || (await tab.$("#walk"))) await tab.waitForFunction(() => document.documentElement.dataset.ready, null, { timeout: 30000 });
  // Only the game: no controls of the player around it.
  await tab.addStyleTag({ content: `#reel${query.includes("bare") ? ", header, footer, section, #clock, #card" : ""} { display: none !important }` });
  if (script) await tab.evaluate(script);
  await tab.waitForTimeout(300);
  await tab.screenshot({ path: out });
  await browser.close();
})();
