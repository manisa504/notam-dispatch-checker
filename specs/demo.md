# Public demo: NOTAM Dispatch Checker

## What the visitor does
A flight picker with four invented flights. The visitor sees the raw notices on one side and the short briefing on the other. Selecting an item highlights the words that produced it. One notice stays undecided until the visitor settles it.

## Data
1. The four flights are S26, S01, S03 and S40 from data/scenarios.json. Their notices are invented and written in the usual style. The airports are real, because the stored answers need runways that the checks know.
2. "python -m notam_checker.demo" writes demo/src/cases.json from the stored answers of Gate 3. It makes no model call. Python also computes the briefing for each decision that the visitor can take.
3. S26 holds the one undecided notice. S40 holds a notice that the system read wrongly, and the demo says so.

## Rules
1. The app is static and built with React and Vite. It makes no network call after load.
2. A visible line says that this is a demo with sample data.
3. The first screen shows a working case, not a landing page.
4. The app works at 360 pixels wide and by keyboard.
5. The demo gives no accuracy number.
6. The page policy in demo/vercel.json blocks every connection after load.

## Deploy
1. Run "npm ci", "npm run build" and "npm test" in demo.
2. Run "npx vercel login" and sign in to Manisha's Vercel account.
3. After GO, run "npx vercel deploy --prod --skip-domain" in demo. This builds the page without changing the public address. The first deployment of a Vercel project cannot be a preview.
4. Compare the deployed files with the tested build, then run "npx vercel promote" with the address of the deployment.
5. Run "DEMO_URL=https://notam-dispatch-checker.vercel.app npm test".
