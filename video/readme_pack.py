"""Turns the frames of video/readme.mjs into animated WebP files and still pictures in docs/readme.

It needs Pillow with WebP support. Run: python3 video/readme_pack.py
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
FRAMES, OUT = ROOT / "video/out/readme", ROOT / "docs/readme"
STEP = 1 / 12  # seconds, the shortest time that one picture stays
WIDTH = {"hero": 1000}


def load(path, width):
    picture = Image.open(path).convert("RGB")
    return picture.resize((width, round(picture.height * width / picture.width)), Image.LANCZOS)


def animate(name):
    folder = FRAMES / name
    data = json.loads((folder / "frames.json").read_text())
    width = WIDTH.get(name, 1400)
    kept = []  # file and time of each picture that stays
    for frame in data["frames"]:
        if not kept or frame["at"] - kept[-1]["at"] >= STEP:
            kept.append(frame)
    pictures, times = [], []
    for frame in kept:
        picture = load(folder / frame["file"], width)
        if pictures and ImageChops.difference(picture, pictures[-1]).getbbox() is None:
            continue
        pictures.append(picture)
        times.append(frame["at"])
    pictures.append(load(folder / "last.png", width))
    times.append(max(times[-1] + STEP, data["frames"][-1]["at"]))
    holds = [round((b - a) * 1000) for a, b in zip(times, times[1:])] + [data["last"]]
    quality = 58 if name == "hero" else 72
    pictures[0].save(OUT / f"{name}.webp", save_all=True, append_images=pictures[1:], duration=holds, loop=0, quality=quality, method=6)
    pictures[-1].save(OUT / f"{name}-still.webp", quality=82, method=6)
    print(name, len(pictures), "pictures", sum(holds) / 1000, "s", (OUT / f"{name}.webp").stat().st_size // 1024, "KB")


names = sys.argv[1:] or ["hero", "wall", "reading", "score", "outage", "demo", "shots"]
for name in names:
    if name != "shots":
        animate(name)
        continue
    for shot in ("demo126", "demo101", "demo103", "demo140", "phone"):
        Image.open(FRAMES / f"{shot}.png").convert("RGB").save(OUT / f"{shot}.webp", quality=84, method=6)
