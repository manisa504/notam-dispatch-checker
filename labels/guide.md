# Labeling guide

All examples on this page are invented. Label only what the text says. Do not look at any model answer, and do not ask a model for help.

## The columns
1. **Item**: the runway, taxiway or airport that the notice is about.
2. **Status**: restricted, open or information.
3. **Affected operations**: both, takeoffs or landings. Fill this for runways and airports. Leave it empty for taxiways.
4. **Unsure**: write yes when you could defend another answer. Fill the other columns anyway.

## Which item
1. Label the main subject, which is the first runway, taxiway or airport named after the airport code. Ignore names that only mark a position, such as "TWY A BTN RWY 09/27 AND TWY C". The item there is A.
2. For a runway, write both ends, for example 09/27. Write one end when the text names only one.
3. For an airport, write its code.
4. For an intersection, write A WITH B.
5. Write every name of a range. "TWY E5 THRU E8" becomes E5, E6, E7, E8.
6. Separate several items with commas when they share the same status and operations. Otherwise insert a row below and repeat the number in the first column.
7. Write each item once, even when the text closes two parts of it.

## Which status
1. **Restricted**: closed, partly closed, not available, or limited to some aircraft, traffic or operations. A closure with exceptions is restricted. An airport that may not be used as an alternate is restricted.
2. **Open**: the text says open, cancels a closure, or gives opening hours.
3. **Information**: everything else, such as work beside a runway, a light that is out, snow reports or a changed distance.
4. When hours of opening also contain a closure, choose restricted.

## Which operations
1. Choose both unless the text limits only one. "CLSD EXC TAX" and "CLSD EXC XNG" affect both.
2. "CLSD EXC LDG" affects takeoffs. "CLSD FOR LDG" affects landings.
3. For open and information, choose both.

## Invented examples
| Text | Item | Status | Operations | Unsure |
|---|---|---|---|---|
| A) KDEM E)DEM RWY 13/31 CLSD EXC TAX | 13/31 | restricted | both | |
| A) KDEM E)DEM RWY 04 CLSD FOR LDG | 04 | restricted | landings | |
| A) KDEM E)DEM RWY 13 PAPI U/S | 13 | information | both | |
| A) KDEM E)DEM TWY G BTN TWY A AND RWY 13/31 CLSD | G | restricted | | |
| A) KDEM E)DEM TWY E2 THRU E4 CLSD TO ACFT WINGSPAN MORE THAN 118FT | E2, E3, E4 | restricted | | |
| A) KDEM E)DEM TWY K EDGE MARKINGS FADED | K | information | | |
| A) KDEM E)DEM AD AP CLSD TO TRANSIENT ACFT EXC PPR | KDEM | restricted | both | |
| A) KDEM E)DEM AD AP WIP GRASS CUTTING ADJ ALL TWY | KDEM | information | both | |
| A) KDEM E)DEM AD OPR HR 0500-2100 | KDEM | open | both | |
