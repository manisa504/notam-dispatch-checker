# Specification: NOTAM Dispatch Checker

Status: approved on 2026-12-25, with the corrections listed at the end of this file.

## Problem
A dispatcher preparing one flight may face pages of notices written in clipped capital letters. Most do not matter. One closed runway does. This system turns each notice into structured fields, matches it to the flight with plain code, and sends unclear notices to a person.

## User
The main user is a flight dispatcher.

## User stories
1. As a dispatcher, I enter a flight and see only the notices that affect it, most serious first.
2. As a dispatcher, I see the original notice next to each extracted field so that I can check it.
3. As a dispatcher, I decide unclear notices myself so that the system never hides its doubt.

## Functional requirements
FR 01. The extractor returns a typed record for each notice: airport, item type, item identifier, status and restriction.

1. A notice can produce more than one record, because one notice can name several runways or taxiways.
2. Item type is runway, taxiway or airport. An airport record uses the airport code as its item identifier.
3. Status is restricted, open or information. The dataset label "ltd" and all five taxiway labels map to restricted, "open" maps to open, and "tips" maps to information.
4. Restriction holds the detail: the affected operation (takeoffs, landings) for runways and airports, or the original label with its section or intersection for taxiways.

FR 02. Plain code validates every airport and runway identifier. The language model does not decide validity.

1. Runway identifiers are compared after leading zeros are removed. "ALL" is accepted.
2. An unknown runway or airport creates a review task. It is never dropped, because OurAirports is out of date for some airports.
3. The project has no reference list of taxiways, so a taxiway gets a format check only.

FR 03. Plain code matches notices to flights and writes the explanation of each briefing item in a fixed sentence. The language model only extracts. A closed or limited runway at the departure, the destination or an alternate is always shown while it is active.

FR 04. Low confidence or failed validation creates a review task and pauses the workflow.

FR 05. A failed message retries three times, then moves to a dead letter queue with its error. This means one first attempt and three retries, so the queue delivers the message four times.

FR 06. Processing the same notice twice does not create a second record.

FR 07. Every briefing item links to the original notice text.

## Acceptance criteria
AC 01. Missed restrictions are reported as their own number, separate from average accuracy. Each restricted item in the labels has one of three outcomes: caught, sent to a person, or missed silently. The report gives all three and splits them by notice type.

A restriction is a full closure or a partial limit. The dataset does not separate the two, so no result may be described as closure recall.

AC 02. Every item sent to a person appears in the briefing as undecided. None is dropped.

AC 03. A test that sends the same message twice leaves one record.

AC 04. The report compares keyword rules, one prompt, and the full pipeline on the same held out notices.

## Out of scope
1. Live airline operations.
2. Private or employer data.
3. Any automatic decision without a person.

## Known risk
The dataset has no start or end field. Some notices mention dates or hours inside the message text, but most do not. Flight scenarios therefore use invented times, and the README says so.

The dataset label "ltd" mixes closures with limits and contains some errors. Results inherit those errors.

## Corrections made at approval
1. Missed closures became missed restrictions, because the labels cannot identify a closure.
2. The test keeps 1,000 notices. The three types hold 1,869 notices without Chinese text, so 869 remain for development and validation.
3. FR 01, FR 02 and FR 05 gained the definitions above.

## Changes after approval
1. 2026-12-25, FR 03: the model no longer explains, because 30 of 131 accepted sentences were wrong or unsupported. Restricted runways are always shown.
