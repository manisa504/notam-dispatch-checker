# Evaluation plan: NOTAM Dispatch Checker

Approved on 2026-12-25. Freeze this file before Gate 1. Record later changes with a date and a reason.

## Metrics
Exact match for each field, restriction recall, restrictions sent to a person, restrictions missed silently, false alarms per briefing, share sent to a person, latency, and cost per 1,000 notices.

## Unit of scoring
1. The unit is one labeled item: an airport with a runway, a taxiway entry or the whole airport.
2. Restriction recall is the share of items labeled restricted that the method also returns as restricted, with the same airport and identifier.
3. An item sent to a person does not count as caught. It is reported on its own line.
4. An item that is neither caught nor sent to a person is missed silently. The report lists each one with its notice number. The published report leaves out the original text, because the dataset has no license file.
5. A restriction is a closure or a limit. Every report says this next to the number.
6. Results are split by notice type. Every taxiway label is a restriction, so taxiway recall measures whether the item was extracted, not whether its status was judged.

7. Runway numbers are compared without leading zeros. Taxiway sections are compared after removing filler words such as TWY, BTN, AND, OF and ACFT, and after writing APRON as APN and SPOT as STAND.
8. Repeated entries for one taxiway count separately, so returning it once when the labels list it twice leaves one missed.
9. The 95 percent interval comes from 1,000 bootstrap draws of whole notices.

## Input to every method
Each method receives the notice text and its subject: runway, taxiway or airport. A real notice carries this subject in its Q code. The public dataset removed the Q code but kept the category, so the category stands in for it.

## Splits
1. The test split holds 1,000 notices, the validation split 349 and the development split 520.
2. Near duplicates stay in one split. data/splits.json records the assignment.
3. The development and validation splits are small. This limits tuning and the calibration of confidence.
4. Do not copy example prompts from the Knots repository. Their examples may come from test notices.

## Baselines
Keyword and pattern rules, then one prompt with no validation.

## Test cases
1,000 held out notices for extraction, plus 50 written flight scenarios with known correct briefings. Claude drafts the scenarios. Manisha writes or confirms the correct briefings.

## Rules
1. Choose models and limits on validation data only.
2. Score the test split once.
3. Report confidence intervals for the main comparison.
4. List failures with examples.
5. Say clearly when a simpler method wins.

## Confidence rule
Written on 2026-12-25, before any repeated extraction was scored.

1. The model reads each notice three times. The first answer uses temperature 0 and is the only one that is used. The other two use temperature 0.7 and only measure doubt.
2. A failed answer, an empty answer or a failed identifier check always goes to a person.
3. Three optional signals are tested on validation notices, alone and together: repeated answers disagree on items or status, repeated answers disagree in detail, and the keyword rules disagree with the model.
4. The chosen combination has the fewest silent misses among those that send at most 25% of notices to a person. A smaller share breaks a tie.
5. A notice sent to a person goes as a whole, with its original text. Its items count as sent to a person, not as caught.
6. The rule is saved in specs/confidence_rule.json and committed before the test split is scored. The test runs once.

Result on 2026-12-25: the chosen signal is disagreement with the keyword rules. On validation notices it left 2 silent misses and sent 17.2% of notices to a person. Identifier checks alone left 9 silent misses, and adding repeated extraction left 5. Repeated extraction added nothing on top of the keyword rules, so the pipeline reads each notice once.

## Changes after Gate 2
Made on 2026-12-25, after the test split was scored.

1. A strict score was added after a review of the Gate 2 report. A restriction counts as caught only when its status and exactly its affected operations are right. It stands next to the original score for all three methods.
2. Five checks were added. specs/matching.md lists them. They were measured on validation notices and scenarios only, and the frozen Gate 2 result does not include them.
3. The share missed silently is always shown together with the share sent to a person.
4. A new test needs labeled notices that were never used. The dataset has only 53, and all of them contain Chinese text, so the added checks have no unseen test yet.

## Future work: new test on 100 public notices
Written on 2026-12-25. Not done, because the FAA site refused the search. The rules below apply if the test is done later.

1. labels/README.md holds the random rule, the steps and the limits. labels/guide.md defines the labels.
2. The code, the prompt, the checks and the scoring are frozen in specs/freeze.json. The score command stops when one of these files changes.
3. The strict score is the main result. All three methods are scored once, and the result is published even when it is worse.
4. The 15 flights planned from these notices are dropped.

## What may be published
1. The headline is the strict Gate 2 score. It belongs to the version before the later checks, and the text says so.
2. The README, the demo, the site and the video give no accuracy number for the later checks.
