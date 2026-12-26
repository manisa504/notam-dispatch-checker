# Gate 8: One minute film

Result: passed on 2026-12-26. Every number in the film matches reports/facts.json, and the captions are readable.

This is a research demo and not an operational aviation tool. The film says so in its last scene.

## Checks
| Check | Result |
|---|---|
| Length | 62.0 seconds. The brief allows 55 to 62. |
| Format | 1920 by 1080, 30 frames per second, H.264 and AAC |
| Loudness | Minus 16.0 LUFS |
| Numbers | The script takes them from reports/facts.json, and a test compares these facts with their sources |
| Sound | A transcript of the finished film, made with ElevenLabs, held every number correctly |
| Frames | Twelve frames were viewed, including 5, 20, 35, 50 and 58 seconds |

The score scene shows the share missed silently next to the share sent to a person. It says that the score belongs to the version before the later checks.

## How it was made
1. The brag skill was not installed, so video/BRAG_BRIEF.md was followed directly.
2. video/footage.py made three moving illustrations with Higgsfield. Each one is labeled as made with AI on screen.
3. video/shots.mjs took the screens from the public demo.
4. video/narrate.py made the voice and the captions with ElevenLabs. The voice is a stock voice, and no voice was cloned.
5. video/render.mjs drew the film frame by frame, mixed the sound and wrote the files into site/media.

The music was also made with ElevenLabs, by a small script that is not in the repository.

## What went wrong on the way
1. One illustration was ordered twice after a timeout, so the Higgsfield cost was about $2.1 in total.
2. The first three full renders stopped, because a rounding error asked for a picture with the number 0.
3. The decision on the undecided notice first appeared while the voice said that the doubt stays visible. The click now comes after that sentence.

## Limits
1. The outage scene spaces its four tries evenly. The scene says that its scale is not linear.
2. The system scene shows the service icons of AWS as part of the diagram. It shows no company logo of an airline or an employer.
3. The pictures of the airport and the aircraft are illustrations and show no real place.
