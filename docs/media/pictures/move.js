// node move.js page.html folder script width height count selector: `script` defines shot(i), and each shot becomes a picture.
const { chromium } = require("playwright");

(async () => {
  const [page, folder, query, script, width, height, count, selector] = process.argv.slice(2);
  const browser = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
  const tab = await browser.newPage({ viewport: { width: Number(width), height: Number(height) } });
  tab.setDefaultTimeout(120000);
  await tab.goto(`file://${page}?${query}`, { waitUntil: "load" });
  await tab.waitForFunction(() => document.documentElement.dataset.ready || document.querySelector("canvas[data-plain]"));
  await tab.addStyleTag({ content: `#reel, #card${query.includes("bare") ? ", header, footer, section, #clock, #deed" : ""} { display: none !important }` });
  await tab.evaluate(`(() => { ${script}; window.shot = shot; })()`);
  for (let i = 0; i < Number(count); i++) {
    await tab.evaluate((n) => window.shot(n), i);
    await tab.waitForTimeout(30);
    await tab.locator(selector).first().screenshot({ path: `${folder}/${String(i).padStart(3, "0")}.png` });
  }
  await browser.close();
})().catch((error) => { console.error(error); process.exit(1); });
