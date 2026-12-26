# Claude Code prompts

## Start

```text
You are building "NOTAM Dispatch Checker", a public portfolio project by Manisha Shah.

Reads airport and airspace notices and tells a dispatcher which ones affect a flight.

Read CLAUDE.md first, then every file in specs, then architecture/notam.drawio. These files are the source of truth.

Before writing any code:
1. Tell me in ten lines or fewer what you will build, which services on AWS you will use, and what could make this project fail.
2. List any requirement that is unclear, that conflicts with another one, or that cannot be tested. Propose the fix. Wait for my answer.
3. After I approve, update specs/spec.md and mark it approved with today's date.

Then start Gate 0: Data audit.
1. Count notices, fields and missing labels in each file.
2. Find exact and near duplicates. The sample shows repeated notices with small spelling changes.
3. Keep near duplicates in the same split so that the test stays honest.
4. Choose three starting types: runway, taxiway and airport.
5. Record the missing start and end times in specs/data.md.

Known risk: The dataset has no start or end field. Some notices mention dates or hours inside the message text, but most do not. Flight scenarios therefore use invented times, and the README says so.

Gate 0 passes when: The split has no near duplicate across train and test.

Write reports/gate0.md and reports/gate0.json, commit locally, show me the results, and stop. Do not start Gate 1 until I say GO. Do not create a cloud resource, push, or deploy in this gate.
```

## Gate 1: Extraction baseline

```text
GO for Gate 1: Extraction baseline.

Read CLAUDE.md, specs/spec.md and the Gate 1 section of specs/tasks.md again. Then complete these tasks in order:
1. Build keyword and pattern rules for the three types.
2. Build one structured prompt on Bedrock.
3. Score both on the validation split.
4. List the ten most common errors.

Write the tests first. This gate passes when: Both baselines have field scores and an error list.

Write reports/gate1.md and reports/gate1.json. Include what failed. Show me the results and stop.
```

## Gate 2: Validated pipeline

```text
GO for Gate 2: Validated pipeline.

Read CLAUDE.md, specs/spec.md and the Gate 2 section of specs/tasks.md again. Then complete these tasks in order:
1. Add identifier checks against OurAirports.
2. Add a confidence rule that uses validation results and repeated extraction.
3. Add the review path for unclear notices.
4. Score the test split once and freeze it.

Write the tests first. This gate passes when: Restrictions missed silently are listed one by one with the original text.

Write reports/gate2.md and reports/gate2.json. Include what failed. Show me the results and stop.
```

## Gate 3: Flight matching

```text
GO for Gate 3: Flight matching.

Read CLAUDE.md, specs/spec.md and the Gate 3 section of specs/tasks.md again. Then complete these tasks in order:
1. Write 50 flight scenarios with invented times and known correct briefings.
2. Build the matcher as plain code with unit tests.
3. Add the explanation step, which may not add facts.
4. Compare briefings with the correct answers.

Write the tests first. This gate passes when: All 50 scenarios have a scored briefing.

Write reports/gate3.md and reports/gate3.json. Include what failed. Show me the results and stop.
```

## Gate 4: Event workflow

```text
GO for Gate 4: Event workflow.

Read CLAUDE.md, specs/spec.md and the Gate 4 section of specs/tasks.md again. Then complete these tasks in order:
1. Build S3, EventBridge, SQS and the dead letter queue.
2. Build the Step Functions workflow with a task token for approval.
3. Test duplicates, bad messages and a Bedrock outage.
4. Save the workflow traces.

Write the tests first. This gate passes when: The three failure tests pass and their traces are committed.

Write reports/gate4.md and reports/gate4.json. Include what failed. Show me the results and stop.
```

## Gate 5: AWS deployment

```text
GO for Gate 5: AWS deployment.

Read CLAUDE.md, specs/spec.md and the Gate 5 section of specs/tasks.md again. Then complete these tasks in order:
1. Write CDK stacks for us-east-2 with least privilege roles.
2. Add Cognito sign in and CloudWatch alarms.
3. Run live checks and save the evidence.
4. Provide one teardown command and run it after capture.

Write the tests first. This gate passes when: Live checks pass, evidence is saved, and teardown is confirmed.

Write reports/gate5.md and reports/gate5.json. Include what failed. Show me the results and stop.
```

## Gate 6: Public demo on Vercel

```text
GO for Gate 6: Public demo on Vercel.

Read CLAUDE.md, specs/spec.md and the Gate 6 section of specs/tasks.md again. Then complete these tasks in order:
1. Replace the starter in demo with a finished sandbox app that matches specs/demo.md.
2. Use stored results only. The demo makes no cloud or model calls and holds no secrets.
3. Test it at phone width and by keyboard.
4. Ask Manisha before running the production deploy.
5. Record the live URL in README.md.

Write the tests first. This gate passes when: The Vercel URL opens in a private window with no login and no console errors.

Write reports/gate6.md and reports/gate6.json. Include what failed. Show me the results and stop.
```

## Gate 7: GitHub Pages story

```text
GO for Gate 7: GitHub Pages story.

Read CLAUDE.md, specs/spec.md and the Gate 7 section of specs/tasks.md again. Then complete these tasks in order:
1. Replace the starter in site with the project story from specs/showcase.md.
2. Lead with the user's problem, then the main result, then the three diagrams.
3. Link to the Vercel demo and the repository.
4. Publish through .github/workflows/pages.yml.

Write the tests first. This gate passes when: The Pages URL opens in a private window and every link works.

Write reports/gate7.md and reports/gate7.json. Include what failed. Show me the results and stop.
```

## Gate 8: One minute video

```text
GO for Gate 8: One minute video.

Read CLAUDE.md, specs/spec.md and the Gate 8 section of specs/tasks.md again. Then complete these tasks in order:
1. Copy measured results into reports/facts.json with a source file for each.
2. Run the installed brag skill with video/BRAG_BRIEF.md.
3. Run video/narrate.py to make the ElevenLabs voice and captions.
4. Check that the video runs 55 to 62 seconds and view five frames.
5. Embed the MP4 on the Pages site.

Write the tests first. This gate passes when: Every number in the video matches reports/facts.json, and captions are readable.

Write reports/gate8.md and reports/gate8.json. Include what failed. Show me the results and stop.
```
