# Gate 7: Project page

Result: passed on 2026-12-26. The page is public at https://manisa504.github.io/notam-dispatch-checker/. It opens without a login, and every link works.

This is a research demo and not an operational aviation tool. Every flight and notice on the page is invented, and the airports are real.

## What the page shows
1. It opens at night with the problem: one line of coded text closes a runway.
2. A wall holds the 234 invented notices of Gate 3. The visitor picks one of four flights, and the notices that affect it light up. The real matcher chose them from the written answers, not from model output. The page says so.
3. One notice moves through reading, checking and matching, with times from a recorded run in AWS.
4. The film plays with captions.
5. A square stands for each of the 1,183 restrictions. The visitor switches between the three methods. The limit of the score stands directly below.
6. The visitor switches the model off and sees the recorded times of the outage test, ten times faster.
7. All eight diagrams can be opened and enlarged.
8. Three decisions with their costs, four things that failed, the limits and the credits follow.

## Checks
| Check | Result |
|---|---|
| Browser tests at 1280 by 800 and 360 by 740 | 20 of 20 passed on the local copy and at the public address |
| Links to other sites | 5 of 5 answered |
| Console errors and missing files | 0 |
| Automatic accessibility check with axe | No problem found |
| Tests in tests/test_gate7.py | 13 of 13 passed |

The Python tests compare the headline, the table and the data file with the reports.

## What went wrong on the way
1. The headline first covered the lit cross on the closed runway. The background picture is now mirrored, and the cross stands beside the text.
2. The round brackets of the font B612 Mono looked like square brackets, which would misquote a notice. They now come from another font.
3. The accessibility check found text with too little contrast and a wrong role. Both are fixed.
4. On a phone the last step of the notice could be skipped by fast scrolling. The step now follows the scroll position.

## Limits
1. The tests ran in Chrome only. Nobody has tested the page on a real phone, in Safari or with a screen reader.
2. On a small screen the wall shows only part of the 234 notices.

## Publication
The texts of 13 notices of the Knots dataset were removed from the Gate 2 report. The public repository starts with a new Git history, so the older versions of the report are not in it.
