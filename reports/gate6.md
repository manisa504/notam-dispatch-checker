# Gate 6: Public demo on Vercel

Result: passed on 2026-12-25. The demo is public at https://notam-dispatch-checker.vercel.app. It opens without a login and shows no console error.

This is a research demo and not an operational aviation tool. Every flight, notice and time in it is invented. The airports are real.

## What the visitor can do
1. Pick one of four flights. The first screen opens on a flight with an undecided notice.
2. Read the original notices next to the short briefing. Each notice that is left out shows the reason.
3. Select a briefing item. The page marks the words behind each field.
4. Settle the undecided notice in one of three ways and undo the decision. The briefing then shows the matcher result for that decision.
5. See one notice that the system read wrongly, S40-1. The page names it as an error.

## Where the data comes from
The page shows stored answers of Claude Haiku 4.5 from Gate 3. Python checked them, matched them and wrote the sentences. Tests run the matcher again and compare the levels with reports/gate3.json. This gate made no model call.

## Checks
| Check | Result |
|---|---|
| Browser tests at 1280 by 800 and 360 by 740 | 14 of 14 passed |
| Requests after load | 0 |
| Console errors | 0 |
| Whole demo by keyboard | Passed |
| Automatic accessibility check with axe on every flight | No problem found |
| Data tests in tests/test_gate6.py | 18 of 18 passed |

The browser tests ran twice, first on the local build and then on the public address. Every test used a new browser session with no stored login. The page headers block every connection after load.

Manisha approved the deployment before it ran. The build was first created without the public address, and its files matched the tested build. Then the address was attached.

## What went wrong on the way
1. After a decision the keyboard focus was lost, because the pressed button disappeared. The focus now moves to the undo button.
2. The accessibility check found a wrong heading order and a text outside every page region. Both are fixed.
3. Vercel refused a preview, because the first deployment of a project is always a production deployment. The unpublished production build took its place.

## Limits
1. The four flights were chosen by hand to show different cases. They say nothing about accuracy.
2. Plain code finds the marked words. The model does not report which words it used.
3. The fields do not keep exceptions such as "EXC 1HR PPR", so the briefing sentence does not show them. The original text does.
4. The tests ran in Chrome only. Nobody has tested the page on a real phone, in Safari or with a screen reader.
5. An automatic accessibility check finds only some problems.
