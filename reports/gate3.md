# Gate 3: Flight matching

Result: the pass rule is met on 2026-12-25, because all 50 scenarios have a scored briefing. Manisha has not confirmed the correct answers yet, so Gate 3 and every number here stay provisional.

This is a research demo and not an operational aviation tool. Every flight, notice and time is invented. The airports and runways are real. Claude wrote the rules, the notices and the correct answers, so these scores are easier than a test written by another person.

gate3_scenarios.md lists all 50 flights with their answers for this confirmation. That file was empty until 2026-12-26, because it was never written at Gate 3. The answers in data/scenarios.json did not change.

## Main comparison
The 50 flights hold 234 notices, and 191 of them affect a flight. 53 of those are critical.

| Measure | Keyword rules | One prompt | Full pipeline, first run | Full pipeline with the added checks |
|---|---|---|---|---|
| Shown at the correct level | 176 | 179 | 168 | 163 |
| Sent to a person | 0 | 0 | 15 | 27 |
| Shown at a wrong level | 12 | 12 | 8 | 1 |
| Missed silently | 3 | 0 | 0 | 0 |
| Critical notices missed silently | 0 | 0 | 0 | 0 |
| Critical notices shown too low | 4 | 4 | 4 | 0 |
| False alarms | 0 | 0 | 0 | 0 |
| False alarms per briefing | 0.0 | 0.0 | 0.0 | 0.0 |
| Unneeded reviews | 0 | 0 | 0 | 0 |
| Exact briefings out of 50 | 37 | 39 | 32 | 28 |

The first run of the pipeline is the fair result. The added checks were written after its errors were read, so the last column shows that the errors are fixed and does not show how the checks work on new flights.

The matcher alone, with correct records, produced all 50 briefings exactly. The remaining errors come from extraction. This does not prove the matching rules right, because the same author wrote the rules and the answers.

## A rule that changed after the first run
A closed runway at the departure, the destination or an alternate is now always shown while it is active, even when the flight does not plan to use it. Such a runway is advice. The rule was requested in a review, and Claude chose the level. It changed 31 correct answers from "does not affect" to "advice". The table above uses the new rule for every column.

Under the earlier rule, the same first run missed two critical notices silently and raised three false alarms. The model answers did not change. The new rule turns those five errors into notices shown at a wrong level.

## What the first run got wrong
1. It showed two critical runway closures as advice, S10-1 and S50-1. For "CLSD EXC TAX" the model reported only takeoffs or only landings as closed.
2. It reported the opposite operation in three notices, S10-2, S32-1 and S46-2, and showed them as critical. For "CLSD EXC LDG" the model said that landings were closed.
3. It showed two closed airports as advice, S21-2 and S24-1, because the closure stood inside opening hours.
4. It read the unreadable notice S40-1 as information and did not ask a person.

## A correction to Gate 2
The first problem also exists in the Gate 2 result. Gate 2 counted a restriction as caught when the status was right, and it did not check the operation. On the test notices, 17 runway or airport restrictions counted as caught although the answer left out an affected operation. None of them went to a person. The frozen Gate 2 score is unchanged, and reports/gate2.md now states this.

## The added checks
A notice now also goes to a person in the cases below. Claude added the first check after the scenario run. A review of the Gate 2 report asked for the other four. Item 2 replaces a narrower version that Claude had added.

1. The model limits only one operation, and the keyword rules do not name the same one.
2. The text contains CLSD or CLOSED, and the answer has no restricted item. This includes texts that say NOT CLSD.
3. The text contains THRU, and the range is not complete in the answer. Code first adds the missing names of a range such as E5 THRU E10. A range such as A THRU D, or MON THRU FRI, goes to a person.
4. The text says that the airport may not be used as an alternate. This applies even when the answer is already restricted.
5. The text names an aircraft type, a wingspan or a fire fighting category, and the answer has an item read as information.

### How many more notices go to a person
These counts come from the 349 validation notices. They were not taken on the 1,000 test notices.

| Step | Notices sent to a person | Share of notices | Share of restrictions sent to a person | Restrictions missed silently, original | Restrictions missed silently, strict |
|---|---|---|---|---|---|
| Confidence rule from Gate 2 | 60 | 17.2% | 31.6% | 2 of 430 | 7 of 430 |
| With the operation check | 64 | 18.3% | 33.0% | 2 of 430 | 2 of 430 |
| With all five checks | 72 | 20.6% | 34.2% | 0 of 430 | 0 of 430 |

All five checks send 12 more validation notices to a person. The operation check adds 4 of them, and the four requested checks add 8.

| Check | Validation notices that it flags | Not already sent by the confidence rule |
|---|---|---|
| The affected operation is uncertain | 7 | 4 |
| The text says closed but no restriction was found | 3 | 2 |
| An aircraft limit was read as information | 5 | 1 |
| A THRU range is not complete in the answer | 1 | 0 |
| The airport may not be used as an alternate | 7 | 5 |

The zero silent misses are not a fair estimate. The wording of the checks was written while looking at development and validation notices, and the ideas came from errors on the test notices and the scenarios. No unseen notices have tested these checks.

### How often NOT CLSD occurs
Three of the 869 development and validation notices say NOT CLSD or NOT CLOSED, which is 0.3%. All three are development notices from ESSA, and none is in the validation split. Check 2 can send such a notice to a person although the runway is open. This is kept on purpose, because the error is on the safe side.

### Why there is no new test
The review asked for a new sample of up to 500 labeled notices that were never used. Only 53 of the 1,922 labeled notices of the three types are unused. All 53 contain Chinese text, which the project excludes. They cover 37 runway and 16 airport notices and no taxiway notice, and near duplicates reduce them to 43 groups. That is too few, so no sample was drawn and no method was scored again. A test on 100 new public notices is prepared. labels/README.md describes it.

## Explanations
The step passed its unit tests and still added facts, so the briefings do not use the model for explanations. Every briefing now shows a fixed sentence that code writes from the record.

The model wrote 144 sentences. Code rejected 13 and accepted 131. I (Claude) then read all accepted sentences and found 30 that are wrong or unsupported. Nobody else has checked this count.

| Problem | Count | Example |
|---|---|---|
| The sentence calls an airport notice a runway or taxiway notice | 17 | S03-1: "Runway 25 at alternate airport LFPO is not available due to industrial action." for "A) LFPO E)AD CLSD DUE TO INDUSTRIAL ACTION" |
| The sentence names a runway called AD | 3 | S25-4: "Runway AD edge lighting work with men and equipment on surface affects your alternate airport KABE." for "A) KABE E)AD WIP EDGE LIGHTING. MEN AND EQUIPMENT ON SFC" |
| The sentence adds something the notice does not say | 6 | S11-5: "Runway 29 and taxiways M, E are not affected; this notice applies only to VFR training flights, not to DEMO111." for "A) LOWW E)AD CLSD FOR ALL VFR TRAINING FLIGHTS" |
| The sentence misreads the notice | 3 | S47-5: "Wildfire activity is increased at KRSW, affecting your departure." for "A) KRSW E)AD WLDLF ACT INCREASED" |
| The sentence is not an explanation | 1 | S40-1: "I need more information to answer. The notice appears incomplete - it shows "KIND E)???" but lacks the actual content describing what is affected at KIND airport. Please provide the complete notice text." for "A) KIND E)???" |

The code check compares numbers and codes only, so it cannot see a wrong word such as wildfire. Most rejected sentences were correct and failed because the notice writes a number and its unit together, for example 171FT.

FR 03 now says that plain code writes the explanation.

## Notices sent to a person after the added checks
27 notices that affect a flight went to a person instead of getting a level. They stand in the briefing as undecided, so AC 02 holds. 0 more were sent although they do not affect the flight.

## Limits
1. The matcher does not compare a limit with the aircraft or the type of flight. An airport closed only to training flights is shown as critical for an airline flight, as in S11-5.
2. A closed section of a taxiway counts for every route that uses the taxiway.
3. Restricted unplanned runways are shown as advice, but open or information notices about them are not shown.
4. The scenarios contain clean text. Real notices have more spelling errors and longer tables.
5. The matcher uses the start and end times that the scenario supplies. It does not read times from the text.

## Cost
Extraction cost $0.59 and the explanations cost $0.05, from measured tokens and the AWS price list. A later rerun by mistake asked for about 30 more explanations and cost about one more cent. Those sentences are not used.

## Every briefing that is not exact after the added checks
| Scenario | Sent to a person | Unneeded review | Wrong level |
|---|---|---|---|
| S05 | S05-1 |  |  |
| S07 | S07-4 |  |  |
| S10 | S10-1, S10-2, S10-5 |  |  |
| S12 | S12-2 |  |  |
| S16 | S16-2 |  |  |
| S18 | S18-4 |  |  |
| S19 | S19-3 |  |  |
| S20 | S20-3, S20-4, S20-5 |  |  |
| S21 | S21-2 |  |  |
| S22 | S22-1 |  |  |
| S23 | S23-1 |  |  |
| S24 | S24-1 |  |  |
| S26 | S26-2 |  |  |
| S29 | S29-4 |  |  |
| S30 | S30-2 |  |  |
| S32 | S32-1, S32-3 |  |  |
| S36 | S36-4 |  |  |
| S38 | S38-3 |  |  |
| S40 |  |  | S40-1: undecided shown as advice |
| S43 | S43-2 |  |  |
| S46 | S46-2 |  |  |
| S50 | S50-1, S50-3 |  |  |
