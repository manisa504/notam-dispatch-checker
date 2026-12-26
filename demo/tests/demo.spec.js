import { AxeBuilder } from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

let problems, requests;
test.beforeEach(async ({ page }) => {
  problems = [];
  requests = [];
  page.on("console", (m) => ["error", "warning"].includes(m.type()) && problems.push(m.text()));
  page.on("pageerror", (e) => problems.push(String(e)));
  await page.goto("/", { waitUntil: "networkidle" });
  page.on("request", (r) => requests.push(r.url()));
});
test.afterEach(() => {
  expect(problems).toEqual([]);
  expect(requests, "the page makes no request after load").toEqual([]);
});

const order = (page) => page.locator(".item .key").allTextContents();
const flight = (page, name) => page.getByRole("button", { name });

test("the first screen shows a working case and says that it is a demo", async ({ page }) => {
  await expect(page.getByText("Demo with invented flights, notices and times.")).toBeInViewport();
  await expect(page.getByText("not an operational aviation tool").first()).toBeInViewport();
  await expect(page.locator(".item").first()).toBeInViewport();
  expect(await order(page)).toEqual(["S26-1", "S26-2", "S26-3"]);
});

test("nothing is wider than the screen on any flight", async ({ page }) => {
  for (const button of await page.locator("nav button").all()) {
    await button.click();
    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
  }
});

test("selecting an item marks the words behind it", async ({ page, isMobile }) => {
  await flight(page, "DEMO101").click();
  await page.locator(".item-head", { hasText: "S01-3" }).click();
  const place = isMobile ? page.locator(".item.open .inline-source") : page.locator('.source[data-key="S01-3"]');
  await expect(place.locator("mark")).toHaveText(["KORD", "P", "BTN TWY B AND TWY C", "CLSD"]);
  await expect(place.locator("mark").first()).toBeVisible();
  await expect(page.locator(".raw mark")).toHaveCount(4);
});

test("the undecided notice waits until the visitor settles it", async ({ page }) => {
  await expect(page.getByRole("status")).toContainText("1 waits for your decision");
  await page.getByRole("button", { name: "Closed for takeoffs only" }).click();
  expect(await order(page)).toEqual(["S26-1", "S26-3", "S26-2"]);
  await expect(page.getByRole("status")).toContainText("None waits");
  await page.getByRole("button", { name: "Undo the decision" }).click();
  await page.getByRole("button", { name: "Closed for takeoffs and landings" }).click();
  await expect(page.locator(".item.critical")).toHaveCount(2);
});

test("a wrong answer of the system is shown as an error", async ({ page }) => {
  await page.locator("nav button").nth(3).click();
  await page.locator(".item-head", { hasText: "S40-1" }).click();
  await expect(page.getByText("The system got this one wrong.")).toBeVisible();
});

test("the whole demo works by keyboard", async ({ page }) => {
  const focused = () => page.evaluate(() => document.activeElement === document.body ? "" : document.activeElement.textContent);
  const tabTo = async (text) => {
    for (let i = 0; i < 25; i++) {
      if ((await focused()).includes(text)) return;
      await page.keyboard.press("Tab");
    }
    throw new Error(`Tab never reached ${text}`);
  };
  await tabTo("Closed for takeoffs and landings");
  await page.keyboard.press("Enter");
  await expect(page.locator(".item.critical")).toHaveCount(2);
  expect(await focused(), "the focus stays in the item after the decision").toContain("Undo the decision");
  await page.keyboard.press("Enter");
  await expect(page.locator(".item.undecided")).toHaveCount(1);
  await page.locator("nav button").first().focus();
  await page.keyboard.press("Tab");
  await page.keyboard.press("Space");
  await expect(page.locator(".route")).toContainText("KCVG");
});

test("an automatic check finds no accessibility problem", async ({ page }) => {
  for (const button of await page.locator("nav button").all()) {
    await button.click();
    const { violations } = await new AxeBuilder({ page }).analyze();
    expect(violations.map((v) => [v.id, v.nodes.map((n) => n.target)])).toEqual([]);
  }
  requests.length = 0;
});
