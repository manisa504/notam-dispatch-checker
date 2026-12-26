import data from "./data.js";

const $ = (q) => document.querySelector(q), $$ = (q) => [...document.querySelectorAll(q)];
const still = matchMedia("(prefers-reduced-motion: reduce)");
const make = (tag, props, ...children) => { const e = Object.assign(document.createElement(tag), props); e.append(...children); return e; };
const press = (buttons, chosen) => buttons.forEach((b) => b.setAttribute("aria-pressed", b === chosen));
const when = (element, margin, act) => new IntersectionObserver((entries, watch) => { if (entries.some((e) => e.isIntersecting)) { watch.disconnect(); act(); } }, { rootMargin: margin }).observe(element);

// Hero. The full line is in the HTML, so it also shows without this script.
const typed = $("#typed span"), line = typed.textContent;
const pause = $(".pause"), film = $("#hero video"), dawn = $("#dawn video");
let paused = still.matches;
if (!still.matches) {
  typed.style.minWidth = `${typed.offsetWidth}px`;
  typed.parentElement.setAttribute("aria-label", line);
  let n = 0; typed.textContent = "\u00a0"; typed.classList.add("typing");
  setTimeout(() => { const timer = setInterval(() => { typed.textContent = line.slice(0, ++n); if (n === line.length) { clearInterval(timer); typed.classList.remove("typing"); } }, 45); }, 700);
}
const playing = (video, visible) => (visible && !paused ? video.play().catch(() => {}) : video.pause());
const onScreen = new Map([[film, true], [dawn, false]]);
const videos = new IntersectionObserver((entries) => entries.forEach((e) => { onScreen.set(e.target, e.isIntersecting); playing(e.target, e.isIntersecting); }));
const label = () => { pause.textContent = paused ? "Play the background" : "Pause the background"; };
pause.hidden = false; label();
pause.onclick = () => { paused = !paused; label(); onScreen.forEach((visible, video) => playing(video, visible)); };
onScreen.forEach((_, video) => videos.observe(video));

// Wall of notices.
const wall = $("#wall"), { notices, flights } = data.wall;
const lines = notices.map((text) => make("i", { textContent: text }));
wall.append(...lines.flatMap((l) => [l, " "]));
const buttons = flights.map((f) => make("button", { type: "button", onclick: () => choose(f) }, f.name, make("small", { textContent: `${f.from} to ${f.to}` })));
$("#flights").append(...buttons);
const words = { critical: "Critical", major: "Major", advice: "Advice" };
function choose(flight) {
  press(buttons, buttons[flights.indexOf(flight)]);
  const hits = Object.entries(flight.hits), order = Object.keys(words);
  lines.forEach((l, i) => l.classList.toggle("hit", i in flight.hits));
  $("#hit-count").textContent = hits.length;
  $("#hit-flight").textContent = flight.name;
  $("#hits").replaceChildren(...hits.sort((a, b) => order.indexOf(a[1]) - order.indexOf(b[1])).map(([i, level]) =>
    make("li", {}, make("span", { className: `tag ${level}`, textContent: words[level] }), make("code", { textContent: notices[i] }))));
}
choose(flights.find((f) => f.name === "DEMO126"));
lines.forEach((l, i) => l.style.setProperty("--wait", `${(i / lines.length) * 1.4}s`));
when(wall, "0px 0px -45% 0px", () => { wall.classList.add("sorted"); setTimeout(() => lines.forEach((l) => l.style.removeProperty("--wait")), 2200); });

// One notice, step by step. The times come from two recorded runs in AWS.
const stage = $(".stage"), step = (run, name) => data.runs[run].steps.find((s) => s.step === name), end = (s) => s.from + s.seconds;
const times = [end(step("clear", "Extract")), end(step("clear", "Check")), data.runs.clear.seconds, null];
const names = ["Extract", "Check", "Match", "Wait for a person"];
$("[data-time='0']").textContent = `This step took ${step("clear", "Extract").seconds} seconds in a recorded run of a similar notice.`;
$("[data-time='1']").textContent = `This step took ${step("clear", "Check").seconds} seconds. The whole run took ${data.runs.clear.seconds} seconds.`;
$("[data-time='3']").textContent = `In the live check a script sent the decision after ${step("approval", "WaitForDispatcher").seconds} seconds, and the run finished.`;
let clock = 0, clockTimer;
function show(n) {
  stage.dataset.at = n;
  stage.classList.remove("on"); requestAnimationFrame(() => requestAnimationFrame(() => stage.classList.add("on")));
  $("#stage-name").textContent = names[n];
  $$(".step").forEach((s, i) => s.classList.toggle("now", i === n));
  cancelAnimationFrame(clockTimer);
  const from = clock, to = times[n], begun = performance.now(), out = $("#stage-clock");
  if (to === null) { out.textContent = "paused"; return; }
  const run = (now) => { const p = still.matches ? 1 : Math.min(1, (now - begun) / 700); clock = from + (to - from) * p; out.textContent = `${n === 2 ? "saved at " : ""}${clock.toFixed(2)} s`; if (p < 1) clockTimer = requestAnimationFrame(run); };
  run(begun);
}
const steps = $$(".step"); let at = 0;
function walk() {  // The line lies lower on a small screen, because the panel covers the top half there.
  const line = innerHeight * (innerWidth <= 900 ? .72 : .55), n = Math.max(0, steps.findLastIndex((s) => s.getBoundingClientRect().top < line));
  if (n !== at) show(at = n);
}
addEventListener("scroll", walk, { passive: true }); show(0); walk();

// 1,183 squares. A fixed shuffle spreads the colors in the same way each time.
const canvas = $("#squares"), pen = canvas.getContext("2d"), total = 1183, colors = { missed: [211, 38, 27], to_person: [242, 183, 5], caught: [189, 181, 155] };
let seed = 7; const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const spots = Array.from({ length: total }, (_, i) => i);
for (let i = total - 1; i > 0; i--) { const j = Math.floor(random() * (i + 1)); [spots[i], spots[j]] = [spots[j], spots[i]]; }
const kind = (method, n) => (n < data.score[method].missed ? "missed" : n < data.score[method].missed + data.score[method].to_person ? "to_person" : "caught");
let now = spots.map(() => [243, 238, 221]), frame;
function draw() {
  const width = canvas.clientWidth, scale = devicePixelRatio, columns = width < 600 ? 34 : 52, size = width / columns, rows = Math.ceil(total / columns);
  canvas.width = width * scale; canvas.height = rows * size * scale; canvas.style.height = `${rows * size}px`; pen.scale(scale, scale);
  spots.forEach((spot, n) => { pen.fillStyle = `rgb(${now[n].map(Math.round)})`; pen.fillRect((spot % columns) * size, Math.floor(spot / columns) * size, size * .8, size * .8); });
}
function score(method) {
  const from = now, goal = spots.map((_, n) => colors[kind(method, n)]), begun = performance.now(); cancelAnimationFrame(frame);
  const run = (time) => {
    const p = still.matches ? 2 : (time - begun) / 650;
    now = goal.map((c, n) => { const q = Math.min(1, Math.max(0, p * 2 - spots[n] / total)); return c.map((v, i) => from[n][i] + (v - from[n][i]) * q); });
    draw(); if (p < 1) frame = requestAnimationFrame(run);
  };
  run(begun);
  for (const key of ["missed", "to_person", "caught"]) {
    $(`[data-count=${key}]`).textContent = data.score[method][key].toLocaleString("en-US");
    $(`[data-share=${key}]`).textContent = `${(data.score[method][key] / total * 100).toFixed(1)}%`;
  }
}
const methods = $$("#methods button");
methods.forEach((b) => { b.onclick = () => { press(methods, b); score(b.dataset.method); }; }); press(methods, methods[2]);
draw(); when(canvas, "0px 0px -25% 0px", () => score($("#methods [aria-pressed=true]").dataset.method));
new ResizeObserver(draw).observe(canvas.parentElement);

// Outage. Every time is a recorded one, and the panel plays them ten times faster.
const track = $("#track"), bar = $("#track-now"), cut = $("#cut"), record = $("#record"), told = $("#told"), length = data.runs.outage.seconds;
const place = (at, title, first) => { const e = make("div", { className: `try${first ? " first" : ""}` }, make("span", {}, make("b", { textContent: title }), `${at.toFixed(1)} s`)); e.style.left = `${(at / length) * 94}%`; track.append(e); return e; };
const tries = data.tries.map((at, i) => place(at, `Try ${i + 1}`, i === 0));
const mark = (name, text) => { record.className = `tag ${name}`; record.textContent = text; };
const play = (seconds, each) => new Promise((done) => {
  if (still.matches) { each(seconds); return done(); }
  const begun = performance.now();
  const run = (time) => { const t = Math.min(seconds, Math.max(0, (time - begun) / 100)); each(t); if (t < seconds) requestAnimationFrame(run); else done(); }; requestAnimationFrame(run);
});
const tell = (text) => { if (told.textContent !== text) told.textContent = text; };
const texts = ["The first try failed. The notice is undecided and stays in the briefing.", "The second try failed. The system waits longer before each new try.", "The third try failed. The notice is still in view.", "The fourth try failed. The system stops trying."];
async function outage() {
  cut.disabled = true; tries.forEach((t) => t.classList.remove("done")); track.querySelector(".good")?.remove(); mark("undecided", "Undecided");
  await play(length, (t) => {
    bar.style.width = `${(t / length) * 94}%`; $("#clock").textContent = t.toFixed(1);
    const last = data.tries.findLastIndex((at) => at <= t); tries.forEach((e, i) => e.classList.toggle("done", i <= last)); tell(texts[last]);
  });
  tell("The run stopped and put the notice in the dead letter queue. The briefing still shows it as undecided. One command replays it.");
  cut.textContent = "Restore the model and replay"; cut.onclick = replay; cut.disabled = false; cut.focus({ preventScroll: true });
}
async function replay() {
  cut.disabled = true; const seconds = data.runs.replay.seconds;
  tell("The model answers again. The same record starts its second attempt.");
  await play(seconds, (t) => { $("#clock").textContent = t.toFixed(1); bar.style.width = `${94 + (t / seconds) * 6}%`; });
  mark("decided", "Decided"); tell(`The replay finished in ${seconds} seconds. It updated the same record and did not create a second one.`);
  cut.textContent = "Play it again"; cut.onclick = outage; cut.disabled = false; cut.focus({ preventScroll: true });
}
cut.onclick = outage;

// Diagrams.
const about = {
  system: "A new notice file starts an event. A queue feeds the first function, and Step Functions runs one workflow for each notice. The dispatcher reaches the results through an API behind a login.",
  decisions: "Code decides whether a notice is shown, left out or sent to a person. Each way out of the flow has a reason that the dispatcher can read.",
  sequence: "This shows the calls between the services in order, with the times that AWS recorded.",
  states: "A notice record has a small set of states. A failed or paused record is always shown as undecided.",
  data: "This follows the data from the public files to the reports, and it shows what is never published.",
  failure: "This shows two failures and how a notice survives them. The live checks tested both.",
  access: "Each function has its own role. The table shows what each role may do.",
  delivery: "This shows how the code, the demo, the film and this page are built and published.",
};
const tabs = $$("#tabs button"), picture = $("#diagram-image");
function open(tab) {
  tabs.forEach((t) => { t.setAttribute("aria-selected", t === tab); t.tabIndex = t === tab ? 0 : -1; });
  picture.src = `diagrams/${tab.dataset.file}.webp`; picture.alt = `${tab.textContent} diagram. ${about[tab.dataset.file]}`;
  $("#diagram-text").textContent = about[tab.dataset.file]; $("#diagram").setAttribute("aria-labelledby", tab.id);
}
tabs.forEach((t, i) => {
  t.onclick = () => open(t);
  t.onkeydown = (e) => { const to = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key]; if (to === undefined) return; e.preventDefault(); const next = tabs[(to + tabs.length) % tabs.length]; open(next); next.focus(); };
});
open(tabs[0]);
const zoom = $("#zoom");
$("#enlarge").onclick = () => { $("#zoom-image").src = picture.src; $("#zoom-image").alt = picture.alt; zoom.showModal(); };
$("#close").onclick = () => zoom.close();
zoom.onclick = (e) => { if (e.target === zoom) zoom.close(); };

// Taxiway lights and gentle entries.
const greens = $("#greens"), links = $$("#greens a"), parts = links.map((a) => $(a.getAttribute("href")));
links.forEach((a) => a.replaceChildren(make("span", { textContent: a.textContent })));
function follow() {
  const middle = innerHeight / 2, tops = parts.map((p) => p.getBoundingClientRect().top), at = tops.findLastIndex((t) => t < middle);
  links.forEach((a, i) => { a.classList.toggle("passed", i <= at); if (i === at) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current"); });
  const next = tops[at + 1] ?? parts[at].getBoundingClientRect().bottom;
  greens.style.setProperty("--at", at < 0 ? 0 : Math.min(1, (at + (middle - tops[at]) / (next - tops[at])) / (links.length - 1)));
}
addEventListener("scroll", follow, { passive: true }); addEventListener("resize", follow); follow();
$$("section:not(#reading) h2, .decisions article, .failures article, .limits li, .briefing li, .split > div, .console").forEach((e) => {
  if (e.getBoundingClientRect().top > innerHeight) { e.classList.add("rise"); when(e, "0px 0px -10% 0px", () => e.classList.add("seen")); }
});
