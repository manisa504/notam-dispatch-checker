"""Make the illustration shots with the Higgsfield API. Needs HIGGSFIELD_API_KEY (key id and secret joined by a colon).

python video/footage.py --estimate    prints the price of every shot and creates nothing
python video/footage.py NAME...       makes the named shots, or all shots without a name

Every shot is an AI generated illustration. No shot shows a real airport, airline, person or event.
"""
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import botocore

OUT = Path(__file__).resolve().parent / "out" / "footage"
API = "https://api.higgsfield.ai"
STILL, MOVE = "meta/muse-image-2.0/text-to-image", "kling-video/v3.0-turbo/image-to-video"
STYLE = (" Photorealistic cinematic film still, deep black and warm amber yellow palette, fine grain, anamorphic lens. "
         "No text, no letters, no numbers, no logos, no recognizable airline or airport, no faces.")
SHOTS = {
    "runway": ("Aerial view at night over a large airport with two parallel runways. The near runway glows with rows of amber and white lights. "
               "The far runway is dark, with one large lit yellow X marker at its threshold showing that it is closed. Light mist, wet tarmac reflections.",
               "Slow steady aerial glide forward over the airport at night. Runway lights shimmer in light mist. The dark runway stays dark. Calm and smooth."),
    "paper": ("Close view of a flight dispatcher desk at night. A tall stack of plain continuous printer paper with blurred unreadable lines under a warm desk lamp, "
              "a coffee cup, dark monitors out of focus in the background. No people.",
              "Slow push in toward the stack of paper. More paper feeds out and folds onto the stack. Lamp light flickers slightly. Smooth."),
    "dawn": ("A plain white unmarked passenger jet lined up on a runway at first light, seen from low behind the runway edge lights, amber lights leading to the horizon, heat haze.",
             "The jet accelerates away along the runway and lifts off into the dawn sky. The camera stays low and steady. The amber lights glow."),
}
TRUST = ssl.create_default_context(cafile=str(Path(botocore.__file__).parent / "cacert.pem"))


def call(url, body=None, method=None):
    headers = {"Authorization": f"Key {os.environ['HIGGSFIELD_API_KEY']}", "Content-Type": "application/json",
               "User-Agent": "curl/8", "Idempotency-Key": str(uuid.uuid4())}
    request = urllib.request.Request(url if url.startswith("http") else f"{API}/{url}", json.dumps(body).encode() if body else None, headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=60, context=TRUST) as answer:
            return json.load(answer)
    except urllib.error.HTTPError as error:
        raise SystemExit(f"{url.split('/requests')[0]}: {error.code} {error.read()[:400].decode()}") from None


def still(prompt):
    return {"prompt": prompt + STYLE, "resolution": "2k", "aspect_ratio": "16:9"}


def move(prompt, image):
    return {"prompt": prompt, "image_url": image, "duration": 5, "resolution": "1080p"}


def finish(model, body):
    job = call(model, body)
    while job["status"] in ("queued", "in_progress"):
        time.sleep(6)
        try:
            job = {**job, **call(job["status_url"])}
        except (TimeoutError, urllib.error.URLError):
            continue  # Only the status check is repeated, so no shot is paid for twice.
    if job["status"] != "completed":
        raise SystemExit(f"{model}: {job['status']}")
    return (job.get("video") or job["images"][0])["url"]


def save(url, path):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "curl/8"}), timeout=120, context=TRUST) as answer:
        path.write_bytes(answer.read())


def main():
    if "--estimate" in sys.argv:
        for model, body in ((STILL, still(SHOTS["runway"][0])), (MOVE, move(SHOTS["runway"][1], "https://example.com/a.jpg"))):
            print(model, call(f"estimate/{model}", body))
        return
    OUT.mkdir(parents=True, exist_ok=True)
    for name in [a for a in sys.argv[1:] if a in SHOTS] or SHOTS:
        source = OUT / f"{name}.url"
        if not source.exists():
            url = finish(STILL, still(SHOTS[name][0]))
            save(url, OUT / f"{name}.jpg")
            source.write_text(url)
        if "--stills" not in sys.argv and not (OUT / f"{name}.mp4").exists():
            save(finish(MOVE, move(SHOTS[name][1], source.read_text())), OUT / f"{name}.mp4")
        print("saved", name)


if __name__ == "__main__":
    main()
