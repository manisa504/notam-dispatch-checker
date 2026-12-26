import { AxeBuilder } from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

let problems;
test.beforeEach(async ({ page }) => {
  problems = [];
  page.on("console", (m) => ["error", "warning"].includes(m.type()) && problems.push(m.text()));
  page.on("pageerror", (e) => problems.push(String(e)));
  page.on("response", (r) => r.status() >= 400 && problems.push(`${r.status()} ${r.url()}`));
  await page.goto("", { waitUntil: "load" });
});
test.afterEach(() => expect(problems).toEqual([]));

async function walk(page) {
  const height = await page.evaluate(() => document.body.scrollHeight);
  for (let y = 0; y < height; y += 350) { await page.evaluate((v) => scrollTo({ top: v, behavior: "instant" }), y); await page.waitForTimeout(60); }
  await page.waitForTimeout(900);
}

test("the first screen names the problem, offers the demo and says that it is a research demo", async ({ page }) => {
  await expect(page.getByRole("heading", { level: 1 })).toBeInViewport();
  await expect(page.locator("#hero").getByRole("link", { name: "Try the demo" })).toBeInViewport();
  await expect(page.locator("#hero")).toContainText("not an operational aviation tool");
  await expect(page.locator("#typed span")).toHaveText("A) KCVG E)RWY 18C/36C CLSD DUE WIP");
});

test("nothing is wider than the screen", async ({ page }) => {
  await walk(page);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
});

test("each flight lights its own notices", async ({ page }) => {
  for (const [name, count] of [["DEMO101", 10], ["DEMO103", 4], ["DEMO126", 3]]) {
    await page.getByRole("button", { name }).click();
    await expect(page.locator("#wall .hit")).toHaveCount(count);
    await expect(page.locator("#hits li")).toHaveCount(count);
    await expect(page.locator("#notices h2")).toHaveText(`${count} of these 234 notices matter to ${name}.`);
  }
});

test("scrolling moves the notice through every step", async ({ page }) => {
  for (const [n, name] of ["Extract", "Check", "Match", "Wait for a person"].entries()) {
    await page.locator(`.step[data-step="${n}"] h3`).evaluate((e) => scrollTo({ top: e.getBoundingClientRect().top + scrollY - innerHeight * 0.6, behavior: "instant" }));
    await expect(page.locator("#stage-name")).toHaveText(name);
  }
});

test("the score follows the chosen method", async ({ page }) => {
  await page.getByRole("button", { name: "One prompt" }).click();
  await expect(page.locator("[data-share=missed]")).toHaveText("6.3%");
  await expect(page.locator("[data-share=to_person]")).toHaveText("0.0%");
  await page.getByRole("button", { name: "Keyword rules" }).click();
  await expect(page.locator("[data-share=missed]")).toHaveText("17.5%");
  await page.getByRole("button", { name: "Full pipeline" }).click();
  await expect(page.locator("[data-share=missed]")).toHaveText("3.5%");
  await expect(page.locator("[data-share=to_person]")).toHaveText("27.2%");
});

test("the outage plays the recorded times and the replay settles the notice", async ({ page }) => {
  await page.getByRole("button", { name: "Switch the model off" }).click();
  await expect(page.locator("#record")).toHaveText("Undecided");
  await page.getByRole("button", { name: "Restore the model and replay" }).click({ timeout: 15000 });
  await expect(page.locator("#clock")).toHaveText("4.5", { timeout: 5000 });
  await expect(page.locator("#record")).toHaveText("Decided");
});

test("every diagram loads, also by keyboard, and can be enlarged", async ({ page }) => {
  const tabs = page.getByRole("tab");
  await expect(tabs).toHaveCount(8);
  await tabs.first().focus();
  for (let i = 0; i < 8; i++) {
    await expect(tabs.nth(i)).toHaveAttribute("aria-selected", "true");
    await expect.poll(() => page.locator("#diagram-image").evaluate((e) => e.complete && e.naturalWidth)).toBeGreaterThan(1000);
    await page.keyboard.press("ArrowRight");
  }
  await page.getByRole("button", { name: "Enlarge the diagram" }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.getByRole("button", { name: "Close" }).click();
  await expect(page.getByRole("dialog")).toBeHidden();
});

test("the film loads, has captions and runs 55 to 62 seconds", async ({ page }) => {
  const film = page.locator("#movie");
  await film.evaluate((v) => { v.preload = "metadata"; v.load(); });
  await expect.poll(() => film.evaluate((v) => v.duration)).toBeGreaterThan(55);
  expect(await film.evaluate((v) => v.duration)).toBeLessThanOrEqual(62.05);
  await film.evaluate((v) => { v.textTracks[0].mode = "hidden"; });
  await expect.poll(() => film.evaluate((v) => v.textTracks[0].cues?.length)).toBeGreaterThan(10);
});

test("the background can be paused, and reduced motion keeps it still", async ({ page }) => {
  const paused = () => page.locator("#hero video").evaluate((v) => v.paused);
  await expect.poll(paused).toBe(false);
  await page.getByRole("button", { name: "Pause the background" }).click();
  await expect.poll(paused).toBe(true);
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.reload();
  await expect(page.getByRole("button", { name: "Play the background" })).toBeVisible();
  await expect.poll(paused).toBe(true);
});

test("the automatic accessibility check finds no problem", async ({ page }) => {
  await walk(page);
  const { violations } = await new AxeBuilder({ page }).analyze();
  expect(violations.map((v) => `${v.id}: ${v.nodes.map((n) => `${n.target} ${n.failureSummary?.slice(0, 160)}`).join(" | ")}`)).toEqual([]);
});
