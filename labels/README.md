# Future work: new test on 100 public notices

Status on 2026-12-25: not done. The FAA site refused the search, and the specification does not require this test. No notice was collected and no result exists. The steps below stay here for later.

The checks added after Gate 2 have not been tested on unseen notices. This test does that. No model has read these notices, and none will before the labels are finished.

## What is missing
The notices are not collected yet. The FAA site refused automated access on 2026-12-25 with the answer 403, so a person must download them. The terms of FAA NOTAM Search could not be read by script either.

## Step 1: Check the terms
1. Open https://notams.aim.faa.gov/notamSearch/ in a browser.
2. Read the disclaimer. The user guide says that it has its own entry on the main screen.
3. Stop when the terms forbid this use. Write down the date and the wording that allows or limits the use.

## Step 2: Download
1. Choose "Search By: Location".
2. Enter these 40 airports. They were drawn at random with a fixed seed from US airports with scheduled flights, 20 large and 20 medium. Do not replace an airport because its notices look easy, hard or dull.

ABQ, ACY, ALB, ATL, BDL, BED, BFI, BHM, BNA, CLE, CMH, CVG, CYS, DSM, EAT, EGE, GEG, IAH, IND, IPL, ISP, ITH, JAX, JBR, LAX, LEX, MCO, MEM, MKE, MMH, MSY, MYL, PVD, RKD, RUT, SJT, SUN, TRI, UNV, UUU

3. Show the notices in ICAO format if the page offers the choice. The guide describes a simulated ICAO format in the notice details. It does not say which format the export uses.
4. Do not filter by class or by word.
5. Click "Export to Excel". When the site limits the number of airports, make several exports.
6. Save each file as .xlsx in data/raw/faa. Git ignores that folder.

## Step 3: Make the sheet
```
.venv/bin/python -m notam_checker.labeling sheet data/raw/faa/*.xlsx
```
The command stops when the export is not in ICAO format or when fewer than 100 notices remain. It writes data/prepared/labels/labeling_sheet.xlsx and records the files, the date and the notice numbers in labels/manifest.json.

## The random rule
1. Keep a notice when its subject is a runway, a taxiway or an airport. The subject comes from the Q code. Without a Q code it is the first word after the airport name.
2. Sort the notices by text and shuffle them with the fixed seed 20260101.
3. Walk the shuffled list. Leave out a notice that is a near duplicate of a used notice or of an earlier one in the list. Near duplicate means a similarity of 0.8 or more, the same rule as for the splits.
4. Take the first 40 runway, 35 taxiway and 25 airport notices. When one type runs short, continue down the list with any type.

The rule never looks at the status, so notices that restrict nothing are included as they come.

## Step 4: Label
Follow labels/guide.md. Fill the sheet and save it under the same name.

## Step 5: Score once
```
.venv/bin/python -m notam_checker.labeling score
```
1. The command stops when a frozen file has changed. specs/freeze.json holds the list. Commit 52580436 holds the frozen files, and the tag label-freeze marks it.
2. It scores the keyword rules, one prompt and the full pipeline with all checks. The strict score comes first.
3. The main result uses all 100 notices. A second result leaves out the notices marked unsure.
4. Each item counts once for every method, because the guide asks for each item once.
5. The result is published even when it is worse than Gate 2.

## Limits
1. All notices come from US airports, so the result says little about other countries.
2. One person labels the notices, so nobody measures how often two people agree.
3. The near duplicate rule removes many short closure notices, because Knots already holds similar ones.
4. The interval will be wide with 100 notices.

## The 15 flights
Fifteen flights were planned from these notices. They are dropped together with this test.
