# Matching rules: NOTAM Dispatch Checker

Drafted by Claude on 2026-12-25, before the matcher was written. Manisha has not confirmed these rules yet. They detail FR 03, FR 07 and AC 02.

## The flight
A flight has a departure, a destination and any number of alternates. Each stop has an airport, a planned time in UTC, and may have a planned runway. The departure and the destination also have the taxiways of the planned route.

## Which notices affect the flight
1. Time: the notice must be active at some moment from 60 minutes before to 60 minutes after the planned time of the stop. A notice without an end time stays active. The times are invented, because the dataset has none.
2. Airport: the airport of the record must be the airport of the stop.
3. Runway: the record must name the planned runway or ALL. When the stop has no planned runway, every runway of the airport counts. A restricted runway that is not planned, or that is restricted only for the other operation, is still shown as advice.
4. Operation: a departure is affected by limits on takeoffs. A destination or an alternate is affected by limits on landings.
5. Taxiway: the record must name a taxiway of the planned route. An intersection counts when either taxiway is on the route. A closed section counts even when the route may not use that section. Spelled names such as ALPHA are compared as letters. A stop without a route has no taxiway items.

## How serious it is
1. Critical: the airport or the planned runway is restricted at the departure or the destination.
2. Undecided: the pipeline sent the notice to a person. It could be critical, so it stands directly below the critical items.
3. Major: the airport or runway of an alternate is restricted, or a taxiway of the route is restricted.
4. Advice: the notice matches the flight, but its status is open or information. A restricted runway that the flight does not plan to use for that operation is also advice.

A notice appears once, at its most serious level. Items are sorted by level, then departure, destination and alternate, then start time, then notice number.

## Undecided notices
An undecided notice appears in the briefing when it is active in the time window of a stop and its location is the airport of that stop. The location comes from the A) field of the text, which plain code reads. When the location cannot be read, the notice appears in every briefing for its time. An undecided notice for another airport or time stays in the review queue and is not deleted.

## Explanation
Plain code writes one fixed sentence for every item from its record. No model sentence appears in a briefing. A first version used model sentences, and reports/gate3.md explains why it failed.

## Checks added after the first run
Claude proposed the first check. A review of the Gate 2 report on 2026-12-25 asked for the other four. A notice goes to a person when one of these holds.

1. The model limits only one operation, and the keyword rules do not name the same one.
2. The text contains CLSD or CLOSED, and the answer has no restricted item.
3. The text contains THRU, and the range is not complete in the answer after code has written it out. Code writes out a range only when both ends have the same letters and rising numbers.
4. The text says that the airport may not be used as an alternate.
5. The text names an aircraft type, a wingspan or a fire fighting category, and the answer has an item read as information.

## Scoring
1. data/scenarios.json holds 50 invented flights and their invented notices. Each notice has a hand written correct level, which is not computed by the matcher.
2. The matcher is scored alone, with the correct records, and then with the full pipeline.
3. A notice that affects the flight is shown, sent to a person, or missed silently. A shown notice that should not appear is a false alarm. An undecided notice that does not affect the flight is counted as an unneeded review.
4. A briefing is exact when it holds the correct notices at the correct levels in the correct order. The correct order follows from the hand written levels and the sorting rule above.
5. The scenarios are committed before the model reads them. The model reads them once.
