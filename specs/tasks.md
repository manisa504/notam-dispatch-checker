# Tasks: NOTAM Dispatch Checker

Each gate ends with a report and a stop. Manisha answers GO or explains what to fix.

## Gate 0: Data audit
1. [x] T001 Count notices, fields and missing labels in each file.
2. [x] T002 Find exact and near duplicates. The sample shows repeated notices with small spelling changes.
3. [x] T003 Keep near duplicates in the same split so that the test stays honest.
4. [x] T004 Choose three starting types: runway, taxiway and airport.
5. [x] T005 Record the missing start and end times in specs/data.md.

Pass when: The split has no near duplicate across train and test.

## Gate 1: Extraction baseline
1. [x] T101 Build keyword and pattern rules for the three types.
2. [x] T102 Build one structured prompt on Bedrock.
3. [x] T103 Score both on the validation split.
4. [x] T104 List the ten most common errors.

Pass when: Both baselines have field scores and an error list.

## Gate 2: Validated pipeline
1. [x] T201 Add identifier checks against OurAirports.
2. [x] T202 Add a confidence rule that uses validation results and repeated extraction.
3. [x] T203 Add the review path for unclear notices.
4. [x] T204 Score the test split once and freeze it.
5. [ ] T205 Label 100 new public notices and score the later checks on them. Not done, 2026-12-25. The FAA site refused the search, and the specification does not require this test. The 15 flights that depended on these notices are dropped too. labels/README.md keeps the random rule and labels/guide.md keeps the guide as future work.

Pass when: Restrictions missed silently are listed one by one with the original text.

## Gate 3: Flight matching
1. [x] T301 Write 50 flight scenarios with invented times and known correct briefings.
2. [x] T302 Build the matcher as plain code with unit tests.
3. [x] T303 Add the explanation step, which may not add facts. Code writes the sentences.
4. [x] T304 Compare briefings with the correct answers.
5. [ ] T305 Manisha confirms the 50 answers. Gate 3 stays provisional until then. After that, complete limit 3 in README.md to say who reviewed the scenarios.

Pass when: All 50 scenarios have a scored briefing.

## Gate 4: Event workflow
1. [x] T401 Build S3, EventBridge, SQS and the dead letter queue.
2. [x] T402 Build the Step Functions workflow with a task token for approval.
3. [x] T403 Test duplicates, bad messages and a Bedrock outage.
4. [x] T404 Save the workflow traces.

Pass when: The three failure tests pass and their traces are committed.

## Gate 5: AWS deployment
1. [x] T501 Write CDK stacks for us-east-2 with least privilege roles.
2. [x] T502 Add Cognito sign in and CloudWatch alarms.
3. [x] T503 Run live checks and save the evidence.
4. [x] T504 Provide one teardown command and run it after capture.

Pass when: Live checks pass, evidence is saved, and teardown is confirmed.

## Gate 6: Public demo on Vercel
1. [x] T601 Replace the starter in demo with a finished sandbox app that matches specs/demo.md.
2. [x] T602 Use stored results only. The demo makes no cloud or model calls and holds no secrets.
3. [x] T603 Test it at phone width and by keyboard.
4. [x] T604 Ask Manisha before running the production deploy.
5. [x] T605 Record the live URL in README.md.

Pass when: The Vercel URL opens in a private window with no login and no console errors.

## Gate 7: GitHub Pages story
1. [x] T701 Replace the starter in site with the project story from specs/showcase.md.
2. [x] T702 Lead with the user's problem, then the main result, then the eight diagrams.
3. [x] T703 Link to the Vercel demo and the repository.
4. [ ] T704 Publish through .github/workflows/pages.yml. This waits for Manisha's approval.

Pass when: The Pages URL opens in a private window and every link works.

## Gate 8: One minute video
1. [x] T801 Copy measured results into reports/facts.json with a source file for each.
2. [x] T802 Make the film with video/BRAG_BRIEF.md. The brag skill was not installed, so the brief was followed directly.
3. [x] T803 Run video/narrate.py to make the ElevenLabs voice and captions.
4. [x] T804 Check that the video runs 55 to 62 seconds and view five frames.
5. [x] T805 Embed the MP4 on the Pages site.

Pass when: Every number in the video matches reports/facts.json, and captions are readable.

