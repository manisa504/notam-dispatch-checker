# GitHub Pages story: NOTAM Dispatch Checker

1. Open with the flight dispatcher's problem in plain words.
2. Show the main measured result and its limit together. Say that it belongs to the version before the later checks, and give no accuracy number for those checks. Always show the share missed silently next to the share sent to a person, and say restrictions and not closures.
3. Embed the one minute video with captions.
4. Link to the Vercel demo.
5. Show the eight diagrams, exported from architecture/notam.drawio.
6. Show the comparison with the baselines, including any that won.
7. Explain three design decisions and what each one cost.
8. List what did not work.
9. Credit every data source. Do not imply endorsement by any agency or employer.

## Files
1. "python -m notam_checker.showcase" writes site/data.js from the reports. A test fails when the file is out of date.
2. video/render.mjs writes the film, the poster and the captions into site/media.
3. "npm run test:site" in demo tests the page at two sizes. SITE_URL points the same tests at a public address.

## Publish
1. The workflow .github/workflows/pages.yml runs only by hand, so that a push cannot publish the page before Manisha approves it.
2. After GO, set Settings, Pages, Source to GitHub Actions once.
3. Run the workflow, and then run "SITE_URL=<address> npm run test:site" in demo.
