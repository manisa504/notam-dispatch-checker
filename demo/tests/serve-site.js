// Serves the site folder below the same path that GitHub Pages uses. It supports ranges, because videos need them.
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { extname, join, normalize } from "node:path";

const root = new URL("../../site", import.meta.url).pathname, base = "/notam-dispatch-checker/";
const types = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".webp": "image/webp", ".jpg": "image/jpeg", ".mp4": "video/mp4", ".vtt": "text/vtt", ".woff2": "font/woff2" };
createServer(async (request, response) => {
  const path = normalize(new URL(request.url, "http://localhost").pathname);
  if (!path.startsWith(base)) return response.writeHead(404).end();
  const file = path === base ? "index.html" : path.slice(base.length);
  try {
    const body = await readFile(join(root, file)), type = { "Content-Type": types[extname(file)] ?? "application/octet-stream", "Accept-Ranges": "bytes" };
    const range = request.headers.range?.match(/bytes=(\d+)-(\d*)/);
    if (!range) return response.writeHead(200, type).end(body);
    const from = Number(range[1]), to = range[2] ? Number(range[2]) : body.length - 1;
    response.writeHead(206, { ...type, "Content-Range": `bytes ${from}-${to}/${body.length}` }).end(body.subarray(from, to + 1));
  } catch { response.writeHead(404).end(); }
}).listen(4174, "127.0.0.1");
