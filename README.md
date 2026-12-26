# NOTAM Dispatch Checker

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/readme/hero-still.webp">
  <img src="docs/readme/hero.webp" width="100%" alt="A night airport with a lit cross on a closed runway. The notice A) KCVG E)RWY 18C/36C CLSD DUE WIP is typed over it.">
</picture>

This project reads airport notices (NOTAMs), finds the ones that affect a flight, and sends unclear notices to a person. It ran as an event workflow on AWS, and it was scored once on 1,000 notices that it had never seen.

**[Try the demo](https://notam-dispatch-checker.vercel.app)** · **[Open the project page](https://manisa504.github.io/notam-dispatch-checker/)** · **[Watch the one minute film](https://manisa504.github.io/notam-dispatch-checker/#film)**

This is a research demo by Manisha Shah and not an operational aviation tool. The picture above is made with AI, and its notice is invented.

**Contents:** [The problem](#the-problem) · [Without this project](#what-if-this-project-did-not-exist) · [The application](#the-application) · [How it works](#how-one-notice-becomes-one-sentence) · [Results](#results) · [Architecture](#architecture) · [Failure and recovery](#failure-and-recovery) · [Scenarios](#scenarios-that-were-tested) · [Decisions](#design-decisions-and-what-each-one-cost) · [Delivery](#delivery) · [What did not work](#what-did-not-work) · [Limits](#known-limits) · [Run it](#run-it)

## The problem
On the night of July 7, 2017, runway 28L at San Francisco was closed. Air Canada flight 759 was cleared to land on the parallel runway 28R. The crew was not aware of the closed runway during the approach and took a taxiway for runway 28R. Four airliners stood on that taxiway. The airplane flew over the second one with 10 to 20 feet between them before it climbed away.

The warning had been in the crew's papers. The flight release was 27 pages long, and the line `RWY 10R/28L CLSD` stood on page 8. The US National Transportation Safety Board (NTSB) named the crew's "ineffective review of NOTAM information" in the probable cause. It also listed the airline's "ineffective presentation" of that information as a contributing factor.

One board member described the wider problem in a statement in the same report:

> It lays an impossibly heavy burden on individual pilots, crews and dispatchers to sort through literally dozens of irrelevant items to find the critical or merely important ones.

Source: [NTSB report AIR-18/01](https://www.ntsb.gov/investigations/AccidentReports/Reports/AIR1801.pdf), pages xii, 44, 48 and 71. The incident had other causes too, such as fatigue. This project does not claim that it would have prevented the incident.

A flight dispatcher faces the same reading task before a flight. The notices are short coded lines in capital letters. Most of them do not matter to the flight, and one of them can close the planned runway.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/readme/wall-still.webp">
  <img src="docs/readme/wall.webp" width="100%" alt="A wall of 234 notices in small capital letters. For flight DEMO126 only three of them light up. The picture then moves through the other three demo flights.">
</picture>

This wall holds the 234 invented notices of the project. Only 3 of them matter to flight DEMO126. The picture uses written answers, so it shows the task and says nothing about the accuracy of the model.

## What if this project did not exist?
No airline uses this demo, so nothing in real operations would change. The useful question is what a dispatcher could use in its place. The project tested two simpler methods on the same notices to answer it.

| Without this project | What happens | What the test showed |
|---|---|---|
| A person reads every notice | The person carries the full reading load, and an important line can be overlooked. | This was not measured. |
| Keyword rules search the text | The rules are free and fast. They fail on unusual wording and give no warning. | 17.5% of restrictions were missed silently, and 0% went to a person. |
| One prompt asks a language model | The model reads much better than the rules. It does not say when it is wrong. | 6.3% of restrictions were missed silently, and 0% went to a person. |
| **This pipeline** | The model reads, plain code checks the answer, and a person decides the unclear notices. | 3.5% of restrictions were missed silently, and 27.2% went to a person. |

A silent miss is the dangerous case, because the dispatcher gets no sign that something is absent. The pipeline has fewer silent misses, and it pays for that with more work for a person. These shares use the strict score of the version before the later checks. The [results](#results) explain it and show both sides.

## The application
The demo shows the briefing of a flight next to the original notices. The dispatcher sees the most serious item first. A click on an item marks the words behind it.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/readme/demo-still.webp">
  <img src="docs/readme/demo.webp" width="100%" alt="The demo shows flight DEMO126 with one undecided notice for KSTL. The dispatcher chooses that the runway is closed for takeoffs and landings, and the notice becomes critical.">
</picture>

In this recording, the notice for KSTL says `RWY 12R/30L CLSD EXC XNG`. The model and the keyword rules disagreed about it, so the notice waits as undecided. The dispatcher reads the text and decides that the runway is closed for takeoffs and landings. The notice then becomes critical, because the flight plans to land on runway 30L.

The demo holds four flights, and each one shows a different situation.

| Flight | Route | What it shows |
|---|---|---|
| DEMO126 | KBNA to KSTL, alternate KMCI | One notice waits for a decision. Two notices are left out, and the page gives the reason for each. |
| DEMO101 | KCVG to KORD, alternate KIND | The departure runway is closed. A taxiway on the route and the runway at the alternate are also affected. |
| DEMO103 | EGLL to LFPG, alternate LFPO | The landing runway is closed. The departure runway is closed for landings only, so it is shown as advice. |
| DEMO140 | KIND to KMEM, alternate KLIT | The system makes a known error, and the page names it. |

| DEMO126: a notice waits for a person | DEMO101: the departure runway is closed |
|---|---|
| <img src="docs/readme/demo126.webp" alt="Briefing of DEMO126 with one critical, one undecided and one major item"> | <img src="docs/readme/demo101.webp" alt="Briefing of DEMO101 with one critical, two major and two advice items"> |
| **DEMO103: the landing runway is closed** | **DEMO140: the system got one notice wrong** |
| <img src="docs/readme/demo103.webp" alt="Briefing of DEMO103 with one critical, two major and one advice item"> | <img src="docs/readme/demo140.webp" alt="Briefing of DEMO140. The unreadable notice for KIND is shown as advice with a note that this is a known error."> |

The demo also works on a phone and by keyboard. It shows stored answers, calls no model and sends nothing.

<p align="center"><img src="docs/readme/phone.webp" width="280" alt="The demo on a phone screen"></p>

## How one notice becomes one sentence
<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/readme/reading-still.webp">
  <img src="docs/readme/reading.webp" width="100%" alt="Four steps for one notice: extract, check, match to the flight, and wait for a person when the notice is unclear">
</picture>

1. **Extract.** Claude Haiku 4.5 on Amazon Bedrock turns the text into typed fields. They name the airport, the runways, the status and the affected operations. The model does nothing else.
2. **Check.** Python looks up the airport and each runway in public data. Keyword rules then read the same text again.
3. **Ask.** When a check fails or the two readings differ, AWS Step Functions pauses the run for that one notice. The briefing shows it as undecided until a dispatcher settles it.
4. **Match.** Python compares the notice with the flight by airport, runway, taxiway and time. It writes a fixed sentence, so the model never writes to the dispatcher.

The times in the picture come from recorded runs on AWS. A clear notice took 1.26 seconds from the start of its run to the saved record.

The next diagram shows who decides at each step. The model has one task, and code or a person makes every decision.

![Decision flow with three lanes for Python code, the AI model and the dispatcher](site/diagrams/decisions.webp)

| Level in the briefing | Meaning |
|---|---|
| Critical | It affects the planned takeoff or landing at the departure or the destination. |
| Undecided | The system is not sure, and a person must read the original text. |
| Major | It affects the alternate airport, or it closes a taxiway on the planned route. |
| Advice | It is worth knowing. A closed runway that the flight does not plan to use belongs here. |

## Results
The test used 1,000 held out notices with 1,183 restrictions. A restriction is any label that limits or stops the use of a runway, a taxiway or an airport. The test ran once.

This score belongs to the version before the later checks. On the strict score, the full pipeline missed 3.5% of restrictions silently and sent 27.2% of them to a person.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/readme/score-still.webp">
  <img src="docs/readme/score.webp" width="100%" alt="1,183 squares, one for each restriction. They change color for keyword rules, one prompt and the full pipeline. The table below holds the same numbers.">
</picture>

| Method | Missed silently, strict score | 95% interval | Sent to a person | Caught without help | Missed silently, status only | Model cost for 1,000 notices |
|---|---|---|---|---|---|---|
| Full pipeline | 3.5% (41) | 1.8% to 5.5% | 27.2% (322) | 69.3% (820) | 2.0% | $2.64 |
| One prompt, Claude Haiku 4.5 | 6.3% (75) | 4.0% to 9.1% | 0.0% | 93.7% (1,108) | 4.9% | $2.64 |
| Keyword rules | 17.5% (207) | 13.0% to 22.2% | 0.0% | 82.5% (976) | 15.7% | $0 |

All shares are shares of restrictions. The strict score needs the right status and exactly the right affected operations, which are takeoffs, landings or both.

Read these points with the table:

1. **One prompt wins on work saved.** It caught 93.7% of restrictions without help, and the pipeline caught 69.3%.
2. **Many questions were not needed.** The pipeline sent 17.2% of all notices to a person, and 57.6% of those already had a fully correct answer.
3. **The person was not tested.** The test counts a notice as sent, and it does not check whether the person reads it correctly.
4. **The intervals of the pipeline and of one prompt overlap.**

[reports/gate2.md](reports/gate2.md) lists each restriction that the pipeline missed without asking anyone, under the original score.

## Architecture
[architecture/notam.drawio](architecture/notam.drawio) holds the source of all eight diagrams. The other diagrams stand in the sections that they explain.

### System
Each new notice file starts its own run. The files, the workflow and the dispatcher access are separate parts, so an unclear notice does not hold up the others.

![System diagram on AWS with the event path, the workflow for one notice and the dispatcher access](site/diagrams/system.webp)

1. **Every new notice.** A file in S3 raises an event. EventBridge sends it to an SQS queue, and a Lambda function checks the file and writes one record to DynamoDB.
2. **One notice.** Step Functions runs the extraction and the checks. It saves a clear notice at once and pauses an unclear one.
3. **The dispatcher.** API Gateway accepts only users who signed in through Cognito. It has three routes for the briefing, the decision and the operations view.

### Sequence
This diagram follows one unclear notice, with the times that AWS recorded. The notice named a runway that the public list does not hold for that airport, so the run paused after 1.09 seconds. In this live check a script sent the decision about 4 seconds later. A second decision for the same notice was refused.

![Sequence diagram of one unclear notice with the recorded times](site/diagrams/sequence.webp)

### Record states
A record is received, undecided, failed or decided. Every briefing shows the first three as undecided. A notice with a record therefore stays visible while it waits and after an error.

![State diagram of one notice record](site/diagrams/states.webp)

### Data
The diagram separates the test data, the live notices and the public demo. The labeled notices are not in this repository, because their source has no license file. The live notices in AWS were all invented, and they ended with the stack.

![Data lifecycle for the test data, the live notices and the public demo](site/diagrams/data.webp)

### Access
Each of the nine Lambda functions has its own role. A role names single actions on single resources, and no role uses a wildcard action. Only the extract function may call Bedrock, and only for one model.

![Table of what each Lambda function may do](site/diagrams/access.webp)

Nobody can sign up, and an administrator creates each user. Every signed in user may do everything, so readers and dispatchers are not separated yet.

### Hard limits on cost and load
| Limit | Value |
|---|---|
| Copies of each function at the same time | 2 |
| Model calls for one named run | 60 |
| Output of one model call | 4,000 tokens |
| API requests | 5 each second, 10 in a burst |
| Logs | kept 3 days |
| Notice files | removed after 7 days |
| Budget alert | 25 dollars a month, as a warning and not a limit |

One full live run cost about 0.034 dollars for Bedrock. That figure leaves out one answer and the other services.

## Failure and recovery
The connection to the model was cut during a live run on AWS. The recording plays the measured times, ten times faster than they happened.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/readme/outage-still.webp">
  <img src="docs/readme/outage.webp" width="100%" alt="The model is switched off. Four tries fail after 0.0, 6.3, 21.5 and 66.8 seconds while the notice stays undecided. A replay then finishes the same record in 4.48 seconds.">
</picture>

The extraction was tried after 0.0, 6.3, 21.5 and 66.8 seconds. The notice then stayed in the briefing as undecided. After the outage, one replay command finished the same record in 4.48 seconds and did not create a second one.

A broken file takes another path. It moved to the dead letter queue after four deliveries in about 4.5 minutes, and an alarm followed about 3 minutes later. A broken file has no record, so no briefing can show it. The alarm and the operations view exist for this case.

![Two failures, a broken file and an outage of the model, and how a notice survives them](site/diagrams/failure.webp)

The outage was made by pointing the function at an address where no model answers. A real outage can return other errors.

## Scenarios that were tested
### On AWS
The live checks ran in us-east-2 on 2026-12-25 with invented notices. The first full run passed 12 of 14 checks, and the second passed all 14. They test the workflow and not the accuracy of the model.

| Scenario | What happened |
|---|---|
| A request has no valid sign in | All three routes answered 401. |
| A signed in user asks for data | The API answered. |
| A stranger tries to sign up | Cognito refused. |
| Someone opens the notice bucket without access | S3 answered 403. |
| The same notice arrives three times | One record and one run were left. |
| A clear notice closes the departure runway | The briefing showed it as critical with the original text. |
| A notice names an unknown runway | The run paused, and the briefing showed the notice as undecided. |
| A dispatcher decides | The run resumed once. An invalid decision and a second decision were refused. |
| Twelve notices arrive at once | All finished with two copies of each function. |
| A file is broken | It moved to the dead letter queue after four deliveries, and the operations view named it. |
| A briefing is opened after the broken file | It did not show the file, which is a known limit. |
| A dead letter waits in the queue | The alarm went off. |
| The model does not answer | Four tries failed, and the notice stayed undecided. |
| The model answers again | One replay finished the same record. |

The stack was removed on the same day to stop its cost. [reports/gate5.md](reports/gate5.md) holds the checks, their limits and the proof of removal. One command deploys the stack again, as [specs/deployment.md](specs/deployment.md) describes.

### On 50 invented flights
The matcher was tested with 50 flights and 234 notices. They cover closed runways, taxiways and airports, exceptions such as `CLSD EXC LDG`, permission rules, limits on aircraft size, cancelled notices, unknown runways and unreadable text. Of the 234 notices, 191 affect a flight.

| First run, provisional | Keyword rules | One prompt | Full pipeline |
|---|---|---|---|
| Shown at the correct level | 176 | 179 | 168 |
| Sent to a person | 0 | 0 | 15 |
| Shown at a wrong level | 12 | 12 | 8 |
| Missed silently (none of these were sent to a person) | 3 | 0 | 0 |

These numbers are provisional, because the correct answers have not been confirmed yet. The AI assistant that built the pipeline also wrote the flights, the rules and the answers, so this test is easier than one from another author. [reports/gate3_scenarios.md](reports/gate3_scenarios.md) lists every flight with its answers.

## Design decisions and what each one cost
| Decision | Reason | Cost |
|---|---|---|
| Ask a person when two readings differ | Keyword rules are weak alone, but they fail in other places than the model does. | 27.2% of restrictions went to a person, and more than half of the flagged notices needed no help. |
| Let code write the briefing | The model added facts to its explanations. Of 131 sentences that passed the code check, 30 were wrong or unsupported. | The fixed sentences leave out details, such as permission on request. |
| Score the test notices once | Nobody can tune the system to a test that is locked. The code refuses to score those notices again. | No accuracy number exists for the five checks that were added later. |
| Use Claude Haiku 4.5 | It missed the fewest restrictions of three low cost models on the validation notices. | It cost $2.70 for 1,000 notices there. Amazon Nova 2 Lite cost $0.95 and Nova Micro $0.07. |
| Pause with a Step Functions task token | One run can wait up to 30 days for a decision without a running server. | The workflow has more states to test. A wait of 30 days was not tested. |
| Put a queue in front of the workflow | SQS delivers a failed message again and keeps it after four deliveries. | A broken file needs about 4.5 minutes to reach the dead letter queue. |
| Write each record under one fixed key | A notice that arrives twice leaves one record. | A replay must raise the attempt number on the same record. |
| Remove the stack after the checks | Nothing runs or costs money without a purpose. | Visitors see stored results in the demo and not a live system. |

## Delivery
The specification came first. The work then went through nine gates, and each gate had a pass rule and a report. The work continued only after Manisha Shah gave the word GO. Claude Code wrote the code under these rules, which stand in [CLAUDE.md](CLAUDE.md).

![Delivery diagram from the specification through the gates to AWS, Vercel and GitHub Pages](site/diagrams/delivery.webp)

| Gate | What was proved | Report |
|---|---|---|
| 0. Data audit | The test notices have no near duplicate in the other splits. | [gate0](reports/gate0.md) |
| 1. Baseline | Keyword rules and three models were compared on validation notices. | [gate1](reports/gate1.md) |
| 2. Pipeline | The test notices were scored once and then locked. | [gate2](reports/gate2.md) |
| 3. Flight matching | 50 flights have a scored briefing. The answers are not confirmed yet. | [gate3](reports/gate3.md) |
| 4. Event workflow | Duplicates, broken messages and an outage were tested on one computer. | [gate4](reports/gate4.md) |
| 5. AWS | 14 of 14 live checks passed, and the stack was removed. | [gate5](reports/gate5.md) |
| 6. Demo | The public demo works on a phone and by keyboard. | [gate6](reports/gate6.md) |
| 7. Project page | The page tells the story, and its links work. | [gate7](reports/gate7.md) |
| 8. Film | Each number in the film matches a report. | [gate8](reports/gate8.md) |

GitHub Actions runs the Python tests, the demo tests and the page tests on every push. Tests also compare the numbers in this file with the reports.

[![The opening picture of the film](site/media/poster.jpg)](https://manisa504.github.io/notam-dispatch-checker/#film)

The one minute film has a voice and captions. The picture opens it on the project page.

## What did not work
1. The model wrote explanations that added facts. Claude counted the 30 wrong sentences, and nobody else has checked the count. Fixed sentences replaced them.
2. The model reversed exceptions such as `CLSD EXC LDG` in three invented notices. The text allows landings, and the model said that landings were closed.
3. The model read the unreadable notice `A) KIND E)???` as general information, and no check caught it. The demo shows this error.
4. The first replay from the dead letter queue moved nothing, although SQS reported success. The replay script now checks the count.
5. The first full live run failed two checks. One was the replay above. The other check read the log too early.

## Known limits
1. The labeled dataset does not say whether a restriction is full or partial. Results therefore cover both together. The labels also contain some errors.
2. The dataset has no start or end times. Flight scenarios use invented times.
3. The review checks added after Gate 2 have not been tested on unseen notices.
4. The matcher does not compare a limit with the type of flight or aircraft. An airport that is closed only to training flights is shown as critical.
5. The live checks ran for minutes and not for days, with simple notices.
6. The demo and the project page were tested in Chrome only.

## Run it
You need Python 3.11 or later and Node 22 or later.

```
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q

cd demo
npm ci
npm run build
npm test
npm run test:site
```

The tests need no AWS account and make no model call. Tests that need the raw notices or the stored answers are skipped without them. To download the raw data, follow [specs/data.md](specs/data.md).

| To check this | Open this |
|---|---|
| What was asked for | [specs/spec.md](specs/spec.md) |
| How the scoring was fixed before the test | [specs/evaluation.md](specs/evaluation.md) |
| Extraction, checks, matching and the Lambda handlers | [src/notam_checker](src/notam_checker) |
| The workflow with its retries and the pause | [infra/workflow.asl.json](infra/workflow.asl.json) |
| The AWS stack and the roles | [infra/cdk/notam_stack.py](infra/cdk/notam_stack.py) |
| The live checks, the replay and the teardown | [infra](infra) |
| The tests, named after the requirements | [tests](tests) |
| The React demo and its browser tests | [demo](demo) |
| The project page | [site](site) |
| The film and the moving pictures of this file | [video](video) |

## Credits
The labeled notices come from [Knots](https://github.com/Estrellajer/Knots), described in [this paper](https://arxiv.org/abs/2511.12630). Its README names the Apache 2.0 license, but the repository has no license file, so the data is linked and not copied. Airport and runway names come from [OurAirports](https://ourairports.com/data/), which is in the public domain.

The moving illustrations were made with Higgsfield. The voice is a stock voice from ElevenLabs, and the music was also made there. The fonts are B612 and Barlow Condensed under the SIL Open Font License.

No agency, airline, airport, data source or employer endorses this project. It uses public data only.

## License
The code and the texts use the [Apache License 2.0](LICENSE). [NOTICE](NOTICE) names the parts that have other terms, such as the fonts, the AWS icons and the film.
