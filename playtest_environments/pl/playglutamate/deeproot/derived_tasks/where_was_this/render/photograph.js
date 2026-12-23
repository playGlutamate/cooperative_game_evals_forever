// node photograph.js page.html places.json folder: takes one PNG for each place, at twice the final size.
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

(async () => {
  const [page, places, folder] = process.argv.slice(2);
  const { width, height, fov, shots } = JSON.parse(fs.readFileSync(places, "utf8"));
  const browser = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
  const tab = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 2 });
  await tab.goto(`file://${path.resolve(page)}?still&sharp`);
  await tab.waitForFunction(() => document.documentElement.dataset.ready, null, { timeout: 30000 });
  await tab.addStyleTag({ content: "body::before, body::after, header, footer, section, #card, #clock { display: none !important }" });
  for (const [i, shot] of shots.entries()) {
    await tab.evaluate(([shot, fov, w, h]) => window.deeproot.photo({ ...shot, fov: (fov * Math.PI) / 180 }, w * 2, h * 2), [shot, fov, width, height]);
    await tab.screenshot({ path: path.join(folder, `photo_${String(i + 1).padStart(2, "0")}.png`) });
  }
  await browser.close();
})();
