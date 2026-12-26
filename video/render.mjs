// Renders video/film/index.html frame by frame and joins it with the voice and the music.
// Run after video/footage.py, video/narrate.py and video/shots.mjs:
//   node video/render.mjs           makes video/out/notam.mp4 and copies the web files to site
//   node video/render.mjs 5 20 35   saves only these seconds as PNG files, for a look
//   node video/render.mjs poster    makes only the poster and the caption file for site
import { createRequire } from "node:module";
import { createServer } from "node:http";
import { execFileSync, spawn } from "node:child_process";
import { copyFileSync, existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { extname, join, normalize } from "node:path";
const { chromium } = createRequire(new URL("../demo/package.json", import.meta.url))("@playwright/test");

const FPS = 30, root = new URL("..", import.meta.url).pathname, out = join(root, "video/out");
const timing = JSON.parse(readFileSync(join(out, "timing.json")));
const ffmpeg = (...args) => execFileSync("ffmpeg", ["-v", "error", "-y", ...args]);

// Each clip is slowed down to the length of its scene.
const counts = {};
for (const [clip, scene] of [["runway", "hook"], ["paper", "pile"], ["dawn", "end"]]) {
  const folder = join(out, "frames", clip), seconds = timing.find((s) => s.id === scene).seconds + 1.2;
  if (!existsSync(folder)) {
    mkdirSync(folder, { recursive: true });
    ffmpeg("-i", join(out, `footage/${clip}.mp4`), "-an", "-vf", `scale=1928:1080,crop=1920:1080,setpts=${seconds / 5.04}*PTS,minterpolate=fps=${FPS}:mi_mode=mci:mc_mode=aobmc:vsbmc=1`, "-q:v", "2", join(folder, "%04d.jpg"));
  }
  counts[clip] = readdirSync(folder).length;
}

const types = { ".html": "text/html", ".json": "application/json", ".js": "text/javascript", ".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp", ".woff2": "font/woff2" };
const allowed = ["/video/film/", "/video/out/", "/site/diagrams/", "/site/fonts/", "/reports/", "/data/scenarios.json"];
const server = createServer((request, response) => {
  const path = normalize(decodeURIComponent(new URL(request.url, "http://x").pathname));
  if (!allowed.some((a) => path.startsWith(a)) || !existsSync(join(root, path))) return response.writeHead(404).end();
  response.writeHead(200, { "Content-Type": types[extname(path)] ?? "application/octet-stream" }).end(readFileSync(join(root, path)));
}).listen(0, "127.0.0.1");
await new Promise((done) => server.once("listening", done));

const browser = await chromium.launch({ channel: "chrome" });
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
page.on("pageerror", (error) => { console.error(error); process.exit(1); });
await page.addInitScript((c) => { window.counts = c; }, counts);
await page.goto(`http://127.0.0.1:${server.address().port}/video/film/index.html`);
await page.waitForFunction(() => window.ready);
const total = await page.evaluate(() => window.total);

const media = join(root, "site/media");
mkdirSync(media, { recursive: true });
async function poster() {
  await page.evaluate(async () => { await window.seek(6.2); document.querySelector("#caption").style.display = "none"; });
  await page.screenshot({ path: join(media, "poster.jpg"), type: "jpeg", quality: 86 });
  await page.evaluate(() => { document.querySelector("#caption").style.display = ""; });
  const srt = readFileSync(join(out, "captions.srt"), "utf8");
  writeFileSync(join(media, "captions.vtt"), `WEBVTT\n\n${srt.replace(/(\d\d:\d\d:\d\d),(\d{3})/g, "$1.$2").trim()}\n`);
}

const only = process.argv[2] === "poster", stills = only ? [] : process.argv.slice(2).map(Number);
if (only) await poster();
else if (stills.length) {
  mkdirSync(join(out, "looks"), { recursive: true });
  for (const t of stills) { await page.evaluate((x) => window.seek(x), t); await page.screenshot({ path: join(out, `looks/${String(t).padStart(5, "0")}.png`) }); }
} else {
  const silent = join(out, "silent.mp4");
  const encoder = spawn("ffmpeg", ["-v", "error", "-y", "-f", "image2pipe", "-framerate", String(FPS), "-c:v", "mjpeg", "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "19", "-pix_fmt", "yuv420p", silent], { stdio: ["pipe", "inherit", "inherit"] });
  for (let i = 0; i < Math.round(total * FPS); i++) {
    await page.evaluate((x) => window.seek(x), i / FPS);
    const image = await page.screenshot({ type: "jpeg", quality: 95 });
    if (!encoder.stdin.write(image)) await new Promise((go) => encoder.stdin.once("drain", go));
    if (i % 300 === 0) console.log(`${(i / FPS).toFixed(0)} of ${total.toFixed(1)} s`);
  }
  encoder.stdin.end();
  await new Promise((done) => encoder.once("close", done));
  const voices = timing.flatMap((s) => ["-i", join(out, s.file)]);
  const delays = timing.map((s, i) => `[${i}]aresample=44100,adelay=${Math.round(s.voice_at * 1000)}:all=1[v${i}]`).join(";");
  const music = join(out, "music.mp3"), n = timing.length;
  const mix = `${delays};${timing.map((_, i) => `[v${i}]`).join("")}amix=${n}:normalize=0,apad=whole_dur=${total},asplit[voice][key];`
    + `[${n}]atrim=0:${total},volume=0.42,afade=out:st=${total - 1.6}:d=1.6[m];[m][key]sidechaincompress=threshold=0.03:ratio=5:attack=60:release=500[bed];[voice][bed]amix=2:normalize=0,atrim=0:${total}[a]`;
  ffmpeg(...voices, "-i", music, "-filter_complex", mix, "-map", "[a]", join(out, "mix.wav"));
  // Loudness in two passes, so that the result is exactly minus 16 LUFS.
  const probe = spawn("ffmpeg", ["-hide_banner", "-i", join(out, "mix.wav"), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"]);
  let text = ""; probe.stderr.on("data", (d) => { text += d; }); await new Promise((done) => probe.once("close", done));
  const m = JSON.parse(text.slice(text.lastIndexOf("{"), text.lastIndexOf("}") + 1));
  const level = `loudnorm=I=-16:TP=-1.5:LRA=11:measured_I=${m.input_i}:measured_TP=${m.input_tp}:measured_LRA=${m.input_lra}:measured_thresh=${m.input_thresh}:offset=${m.target_offset}:linear=true`;
  ffmpeg("-i", silent, "-i", join(out, "mix.wav"), "-c:v", "copy", "-af", level, "-ar", "48000", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", join(out, "notam.mp4"));
  copyFileSync(join(out, "notam.mp4"), join(media, "notam.mp4"));
  await poster();
}
await browser.close();
server.close();
