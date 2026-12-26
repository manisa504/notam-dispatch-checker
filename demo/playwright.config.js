import { defineConfig } from "@playwright/test";

const url = process.env.DEMO_URL ?? "http://127.0.0.1:4173";
export default defineConfig({
  testDir: "tests",
  reporter: "list",
  use: { baseURL: url, channel: "chrome" },
  projects: [
    { name: "desktop", use: { viewport: { width: 1280, height: 800 } } },
    { name: "phone", use: { viewport: { width: 360, height: 740 }, hasTouch: true, isMobile: true } },
  ],
  webServer: process.env.DEMO_URL ? undefined : { command: "node tests/serve.js", url },
});
