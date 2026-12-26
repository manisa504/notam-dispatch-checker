# NOTAM Dispatch Checker

One line of coded text can close a runway. A flight dispatcher has to find that line among pages of notices that do not matter. This project reads airport notices (NOTAMs), finds the ones that affect a flight, and sends unclear notices to a person.

**[See the project page](https://manisa504.github.io/notam-dispatch-checker/)**. It tells the whole story with the film, the diagrams and the results.

**[Try the demo](https://notam-dispatch-checker.vercel.app)**. It shows four invented flights with stored results, and it calls no model.

[![A night airport with a lit cross on a closed runway and the notice text on top](site/media/poster.jpg)](site/media/notam.mp4)

The picture opens the one minute film, which has a voice and captions. The film shows the project from the first notice to the AWS outage test.

This is a research demo by Manisha Shah and not an operational aviation tool. The flight results are provisional, because their correct answers have not been confirmed yet.

## How it works
Take the notice `A) KCVG E)RWY 18C/36C CLSD DUE WIP`.

1. Claude Haiku 4.5 on Amazon Bedrock turns the text into typed fields: airport KCVG, runways 18C and 36C, status restricted, takeoffs and landings.
2. Plain Python checks the airport and the runways against public data. Keyword rules read the same text again.
3. When a check fails or the two readings differ, AWS Step Functions pauses the run for that notice. The briefing shows it as undecided until a dispatcher settles it.
4. Plain Python matches the notice to the flight by airport, runway, taxiway and time. It writes a fixed sentence, so the model never writes to the dispatcher.

![System diagram on AWS](site/diagrams/system.webp)

## Results
The test used 1,000 held out notices with 1,183 restrictions. A restriction is any label that limits or stops the use of a runway, a taxiway or an airport. The test ran once.

This score belongs to the version before the later checks. On the strict score, the full pipeline missed 3.5% of restrictions silently and sent 27.2% of them to a person. One prompt missed 6.3% and sent 0% to a person.

| Method | Missed silently, strict score | 95% interval | Sent to a person | Missed silently, status only | Model cost for 1,000 notices |
|---|---|---|---|---|---|
| Full pipeline | 3.5% | 1.8% to 5.5% | 27.2% | 2.0% | $2.64 |
| One prompt, Claude Haiku 4.5 | 6.3% | 4.0% to 9.1% | 0.0% | 4.9% | $2.64 |
| Keyword rules | 17.5% | 13.0% to 22.2% | 0.0% | 15.7% | $0 |

All shares are shares of restrictions. The strict score needs the right status and exactly the right affected operations, which are takeoffs, landings or both.

One prompt wins on work saved. It caught 93.7% of restrictions without help, and the pipeline caught 69.3%. The pipeline sent 17.2% of all notices to a person, and 57.6% of those already had a fully correct answer. The test did not check whether a person reads them correctly.

[reports/gate2.md](reports/gate2.md) lists each restriction that the pipeline missed without asking anyone, under the original score.

## The live run on AWS
The event workflow ran in us-east-2 on 2026-12-25 with invented notices. The second full run passed 14 of 14 live checks, and the first run passed 12. These checks test the workflow and not the accuracy of the model.

1. A clear notice took 1.26 seconds from the start of its run to the saved record.
2. In a simulated Bedrock outage, the extraction was tried after 0.0, 6.3, 21.5 and 66.8 seconds. The notice then stayed in the briefing as undecided. One replay command finished the same record in 4.48 seconds.
3. Three deliveries of one notice left one record.
4. A broken file moved to the dead letter queue after four deliveries, and an alarm followed.

The stack was removed on the same day to stop its cost. [reports/gate5.md](reports/gate5.md) holds the checks, their limits and the proof of removal. One command deploys it again, as [specs/deployment.md](specs/deployment.md) describes.

## Diagrams
[architecture/notam.drawio](architecture/notam.drawio) holds the source of all eight diagrams.

| Diagram | What it shows |
|---|---|
| [System](site/diagrams/system.webp) | The AWS services and the path of a notice |
| [Decision flow](site/diagrams/decisions.webp) | When a notice is shown, left out or sent to a person |
| [Sequence](site/diagrams/sequence.webp) | The calls in order, with the recorded times |
| [Record states](site/diagrams/states.webp) | The states of a notice record |
| [Data lifecycle](site/diagrams/data.webp) | The path from the public files to the reports |
| [Failure and recovery](site/diagrams/failure.webp) | Two failures and how a notice survives them |
| [Access](site/diagrams/access.webp) | What each role may do |
| [Delivery](site/diagrams/delivery.webp) | How the code, the demo, the film and the page are built |

## What did not work
1. The model wrote explanations that added facts. Of 131 sentences that passed the code check, 30 were wrong or unsupported. Claude counted them, and nobody else has checked the count. Fixed sentences replace them.
2. The model reversed exceptions such as CLSD EXC LDG in three invented notices.
3. The model read an unreadable notice as general information, and no check caught it. The demo shows this error.
4. The first replay from the dead letter queue moved nothing, although SQS reported success. The replay script now checks the count.

## Known limits
1. The labeled dataset does not say whether a restriction is full or partial. Results therefore cover both together. The labels also contain some errors.
2. The dataset has no start or end times. Flight scenarios use invented times.
3. The review checks added after Gate 2 have not been tested on unseen notices. The 50 flight scenarios, their rules and their answers were written by the same AI assistant that built the pipeline.
4. The live checks ran for minutes and not for days, with simple notices.
5. The demo and the project page were tested in Chrome only.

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

| Folder | Content |
|---|---|
| src/notam_checker | Extraction, checks, matching, scoring and the Lambda handlers |
| infra | The CDK stack, the state machine, the budget, the live checks, the replay and the teardown |
| demo | The public demo and the browser tests |
| site | The project page |
| video | The script of the film and the code that makes it |
| specs | The specification, the plan and the frozen evaluation rules |
| reports | One report for each gate, with failures |

Start with [specs/spec.md](specs/spec.md).

## Credits
The labeled notices come from [Knots](https://github.com/Estrellajer/Knots), described in [this paper](https://arxiv.org/abs/2511.12630). Its README names the Apache 2.0 license, but the repository has no license file, so the data is linked and not copied. Airport and runway names come from [OurAirports](https://ourairports.com/data/), which is in the public domain.

The moving illustrations were made with Higgsfield. The voice is a stock voice from ElevenLabs, and the music was also made there. The fonts are B612 and Barlow Condensed under the SIL Open Font License.

No agency, airline, airport, data source or employer endorses this project. It uses public data only.

## License
The code and the texts use the [Apache License 2.0](LICENSE). [NOTICE](NOTICE) names the parts that have other terms, such as the fonts, the AWS icons and the film.
