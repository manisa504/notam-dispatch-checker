// Records the moving pictures and the screenshots of README.md from the project page and the demo.
// Build the demo first. Run: node video/readme.mjs            all pictures
//                            node video/readme.mjs wall demo  only these
// video/readme_pack.py then turns the frames into animated WebP files in docs/readme.
import { createRequire } from "node:module";
import { spawn } from "node:child_process";
import { mkdirSync, rmSync, writeFileSync } from "node:fs";
const { chromium } = createRequire(new URL("../demo/package.json", import.meta.url))("@playwright/test");

const root = new URL("..", import.meta.url).pathname, out = `${root}video/out/readme/`, docs = `${root}docs/readme/`;
const SITE = "http://127.0.0.1:4174/notam-dispatch-checker/", DEMO = "http://127.0.0.1:4173/";
const servers = ["serve-site.js", "serve.js"].map((file) => spawn("node", [`${root}demo/tests/${file}`], { stdio: "inherit" }));
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
await wait(900);
const browser = await chromium.launch({ channel: "chrome" });

async function open(url, width, height, scale = 1.5) {
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: scale, bypassCSP: true });
  const page = await context.newPage();
  await page.goto(url, { waitUntil: "networkidle" });
  await page.evaluate(() => document.fonts.ready);
  return page;
}
// Hides everything except one part of the page.
const only = (page, selector, css = "") => page.evaluate(([selector, css]) => {
  const keep = [...document.querySelectorAll(selector)];
  const mark = (e) => { for (const c of e.children) if (!keep.includes(c)) { if (keep.some((k) => c.contains(k))) mark(c); else c.style.setProperty("display", "none", "important"); } };
  mark(document.body);
  document.head.append(Object.assign(document.createElement("style"), { textContent: `::-webkit-scrollbar{display:none} ${css}` }));
}, [selector, css]);

// Saves each new picture that Chrome draws, with its time.
async function record(name, page, act, last = 2500, still = true) {
  const folder = `${out}${name}/`, frames = [];
  rmSync(folder, { recursive: true, force: true }); mkdirSync(folder, { recursive: true });
  const cdp = await page.context().newCDPSession(page);
  await page.screenshot({ path: `${folder}0000.png` }); if (still) frames.push({ file: "0000.png", at: Date.now() / 1000 });
  cdp.on("Page.screencastFrame", ({ data, metadata, sessionId }) => {
    const file = `${String(frames.length).padStart(4, "0")}.png`;
    writeFileSync(folder + file, Buffer.from(data, "base64")); frames.push({ file, at: metadata.timestamp });
    cdp.send("Page.screencastFrameAck", { sessionId }).catch(() => {});
  });
  await cdp.send("Page.startScreencast", { format: "png", everyNthFrame: 1 });
  const again = () => { frames.length = 0; };
  await wait(300); await act((file = `${String(frames.length).padStart(4, "0")}.png`) => page.screenshot({ path: folder + file }).then(() => frames.push({ file, at: Date.now() / 1000 })), again); await wait(300);
  await cdp.send("Page.stopScreencast");
  await page.screenshot({ path: `${folder}last.png` });
  writeFileSync(`${folder}frames.json`, JSON.stringify({ frames, last }));
  console.log(name, frames.length, "frames"); await page.context().close();
}

const jobs = {
  async hero() {
    const page = await open(SITE, 1200, 600, 1);
    await only(page, "#hero", "#hero{min-height:600px!important;height:600px} .actions,.pause,.skip{display:none!important} #hero .small{max-width:none!important;width:auto!important;white-space:nowrap} #typed{width:660px;box-sizing:border-box;white-space:nowrap} #typed span{min-width:0!important}");
    await record("hero", page, () => page.evaluate(async () => {
      const span = document.querySelector("#typed span"), text = "A) KCVG E)RWY 18C/36C CLSD DUE WIP";
      document.querySelector("#hero video").currentTime = 0; span.textContent = "\u00a0"; span.classList.add("typing");
      await new Promise((r) => setTimeout(r, 500));
      for (let i = 1; i <= text.length; i++) { span.textContent = text.slice(0, i); await new Promise((r) => setTimeout(r, 55)); }
      span.classList.remove("typing"); await new Promise((r) => setTimeout(r, 1800));
    }), 1500);
  },
  async wall() {
    const page = await open(SITE, 1200, 900);
    await only(page, "#notices", "#notices{padding:28px 0 20px!important;min-height:900px} #notices .intro,#hits,#notices .small{display:none!important} #notices h2{margin-bottom:14px;font-size:50px} #wall{font-size:9.6px;line-height:15.5px;margin-top:18px;padding:0 30px} #wall.sorted i.hit{padding:2px 6px} .wrap{width:auto;margin:0 30px}");
    await page.evaluate(() => { scrollTo(0, 0); const w = document.querySelector("#wall"); w.classList.remove("sorted"); });
    await wait(1200);
    await record("wall", page, async () => {
      await wait(900); await page.evaluate(() => document.querySelector("#wall").classList.add("sorted")); await wait(2600);
      for (const name of ["DEMO101", "DEMO103", "DEMO140"]) { await page.locator("#flights button", { hasText: name }).evaluate((b) => b.click()); await wait(2300); }
    }, 1200);
  },
  async reading() {
    const page = await open(SITE, 1100, 440);
    await only(page, "#reading", ".stage{position:fixed!important;inset:0;height:440px!important;border-radius:0!important;padding:34px 60px!important} .steps{opacity:0} .skip{display:none}");
    const step = (n) => page.evaluate((n) => { const s = document.querySelectorAll(".step")[n]; scrollTo({ top: scrollY + s.getBoundingClientRect().top - innerHeight * .4, behavior: "instant" }); }, n);
    await step(3); await wait(500);
    await record("reading", page, async (snap, again) => { for (let n = 0; n < 4; n++) { await step(n); if (n === 0) { await wait(350); again(); } await wait(2900); } }, 1500, false);
  },
  async score() {
    const page = await open(SITE, 1160, 486);
    await only(page, "#methods, .score", "#result{padding:30px 0!important} #result .wrap{width:auto;margin:0 36px}");
    await page.evaluate(() => scrollTo(0, 0)); await wait(1500);
    const pick = async (m) => { await page.locator(`[data-method=${m}]`).evaluate((b) => b.click()); await wait(2300); };
    await pick("rules");
    await record("score", page, async () => { await wait(1300); await pick("one_prompt"); await pick("pipeline"); }, 1800);
  },
  async outage() {
    const page = await open(SITE, 1100, 380);
    await only(page, "#console", "#outage{padding:0!important} #outage .wrap{width:auto;margin:0} .console{position:fixed!important;inset:0;border-radius:0!important;margin:0!important}");
    await wait(1500);
    const cut = page.locator("#cut");
    await record("outage", page, async () => { await wait(900); await cut.evaluate((b) => b.click()); await wait(8600); await cut.evaluate((b) => b.click()); await wait(1200); }, 3500);
  },
  async demo() {
    const page = await open(DEMO, 1280, 960);
    await record("demo", page, async (snap) => {
      await wait(1800); const both = page.getByRole("button", { name: "Closed for takeoffs and landings" });
      await both.hover(); await snap(); await wait(900); await both.click(); await page.mouse.move(5, 5); await wait(300);
    }, 3500);
  },
  async shots() {
    const page = await open(DEMO, 1280, 1000);
    const save = async (name) => { await page.evaluate(() => document.activeElement.blur()); await page.mouse.move(2, 2); await page.screenshot({ path: `${out}${name}.png`, fullPage: false }); };
    for (const [i, name] of ["demo126", "demo101", "demo103", "demo140"].entries()) {
      await page.locator("nav button").nth(i).click();
      if (i === 3) await page.locator(".item-head", { hasText: "S40-1" }).click();
      await page.setViewportSize({ width: 1280, height: await page.evaluate(() => Math.ceil(document.querySelector("footer").getBoundingClientRect().top + scrollY)) });
      await save(name);
    }
    const phone = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true });
    await phone.goto(DEMO, { waitUntil: "networkidle" }); await phone.screenshot({ path: `${out}phone.png` });
  },
};
mkdirSync(out, { recursive: true }); mkdirSync(docs, { recursive: true });
try { for (const name of process.argv.length > 2 ? process.argv.slice(2) : Object.keys(jobs)) await jobs[name](); }
finally { await browser.close(); servers.forEach((s) => s.kill()); }
