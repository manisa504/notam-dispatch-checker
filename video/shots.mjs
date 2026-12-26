// Takes the demo screenshots for the film and the project page from the public demo.
// Run: node video/shots.mjs
import { createRequire } from "node:module";
import { mkdirSync, writeFileSync } from "node:fs";
const { chromium } = createRequire(new URL("../demo/package.json", import.meta.url))("@playwright/test");

const out = new URL("out/shots/", import.meta.url).pathname;
mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ channel: "chrome" });
const page = await browser.newPage({ viewport: { width: 1280, height: 1090 }, deviceScaleFactor: 2 });
await page.goto(process.env.DEMO_URL ?? "https://notam-dispatch-checker.vercel.app", { waitUntil: "networkidle" });
const shot = (name) => page.screenshot({ path: `${out}${name}.png` });
const boxes = {};
await shot("undecided");
const choice = page.getByRole("button", { name: "Closed for takeoffs and landings" });
boxes.choice = await choice.boundingBox();
boxes.card = await page.locator(".item.undecided").boundingBox();
await choice.click();
await page.mouse.move(0, 0);
await page.evaluate(() => document.activeElement.blur());
await shot("settled");
await page.locator("nav button").nth(1).click();
await page.evaluate(() => document.activeElement.blur());
await page.mouse.move(0, 0);
await shot("read");
await page.locator("nav button").nth(3).click();
await page.locator(".item-head", { hasText: "S40-1" }).click();
await page.evaluate(() => document.activeElement.blur());
await page.mouse.move(0, 0);
await shot("error");
const phone = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true });
await phone.goto(page.url(), { waitUntil: "networkidle" });
await phone.screenshot({ path: `${out}phone.png` });
writeFileSync(`${out}boxes.json`, JSON.stringify(boxes));
await browser.close();
console.log(boxes);
