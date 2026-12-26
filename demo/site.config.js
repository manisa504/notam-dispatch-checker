// Tests of the project page in the site folder. Run: npm run test:site
import { defineConfig } from "@playwright/test";
import demo from "./playwright.config.js";

const url = process.env.SITE_URL ?? "http://127.0.0.1:4174/notam-dispatch-checker/";
export default defineConfig({
  ...demo, testDir: "site-tests", use: { ...demo.use, baseURL: url },
  webServer: process.env.SITE_URL ? undefined : { command: "node tests/serve-site.js", url, reuseExistingServer: true },
});
