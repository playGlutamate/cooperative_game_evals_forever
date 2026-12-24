// Measures the page at several sizes. test_phone_with_the_bot.py starts it.
const { chromium } = require("playwright");
const [url, sizes] = process.argv.slice(2);
(async () => {
  const browser = await chromium.launch(), found = {};
  for (const [width, height] of JSON.parse(sizes)) {
    const touch = width < 1100, page = await browser.newPage({ viewport: { width, height }, hasTouch: touch, isMobile: touch });
    await page.goto(url);
    await page.waitForFunction(() => window.deeproot?.film.partner);
    found[`${width}x${height}`] = await page.evaluate(() => {
      const { help, craft, news, company } = deeproot, $ = (id) => document.getElementById(id), wrong = [];
      const all = (selector) => [...document.querySelectorAll(selector)].filter((e) => e.offsetParent);
      const name = (e) => e.id || e.textContent || e.className;
      const meet = (tops, unders) => {
        for (const top of tops) for (const under of unders) {
          const a = top.getBoundingClientRect(), b = under.getBoundingClientRect();
          if (a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom) wrong.push(`${name(top)} over ${name(under)}`);
        }
      };
      help.hidden = false;
      const card = help.getBoundingClientRect(), actions = all("#help button");
      for (const b of actions) if (b.getBoundingClientRect().bottom > Math.min(card.bottom, innerHeight) - 4) wrong.push(`${name(b)} is cut off`);
      if (matchMedia("(pointer: coarse)").matches && /\b[ZNMG]\b/.test($("duties").textContent)) wrong.push("the card names keys");
      help.hidden = true;
      // The longest texts of both.
      $("goal").lastChild.textContent = "Cut the galls, the last one when the bot waits at the heartroot. Then hold the root whenever it calls.";
      news.partner.doing = "Waits at the heartroot. Cut the last gall when you are both well";
      let chips = 0;
      for (const phase of ["way", "home", "lair", "fight"]) {
        news.partner.phase = phase;
        company.news(news);
        const bot = all("#company button");
        chips += bot.length;
        meet(bot, [...all(".vitals").filter((e) => !e.closest("#company")), ...all("#clock, #bag, #pad button, #tools button")]);
        craft.hidden = false;
        meet(all("#company button, #company p, #company small, #pad button"), all("#craft button"));
        craft.hidden = true;
      }
      craft.hidden = false;
      const recipes = all("#craft button").length;
      return { wrong, seen: [actions.length, chips, recipes] };
    });
    await page.close();
  }
  await browser.close();
  console.log(JSON.stringify(found));
})().catch((error) => { console.error(error); process.exit(1); });
