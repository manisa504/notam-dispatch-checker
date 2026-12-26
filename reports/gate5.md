# Gate 5: AWS deployment

Result: passed on 2026-12-25. The live checks pass, the evidence is saved, and the stack is removed.

The stack was deployed to us-east-2 on 2026-12-25 with 76 resources, as listed in the diff that was reviewed before. Every notice and flight in the checks is invented. The airports are real.

## Live checks
The second full run passed 14 of 14 checks. gate5_live/checks.json holds the facts.

| Subject | Result |
|---|---|
| Sign in | All three routes answered 401 without a token and with a changed token. |
| Public access | Nobody could sign up. The bucket refused a public read with 403. |
| Duplicate | Three deliveries of one notice left one record and one run. |
| Extraction and briefing | Haiku 4.5 read a closed runway, and the briefing showed it as critical with the original text. |
| Approval | An unclear notice paused. A decision through the API resumed it, and a second decision was refused. |
| Burst | Twelve notices at once all finished with at most two copies of each function. |
| Bad message | It moved to the dead letter queue after 4 deliveries in about 4.5 minutes. The operations view showed the file and the error. |
| Alarm | It changed from OK to ALARM about 3 minutes after the bad message moved. |
| Outage | The extraction was tried 4 times, after 0, 6, 22 and 67 seconds. The notice then stayed undecided. A replay finished the same record as attempt 2. |

## What failed on the way
1. The first start stopped at once, because Python on this computer had no root certificates. The check script now uses the list that comes with botocore.
2. The first full run passed 12 of 14 checks. gate5_live/checks_run1.json keeps it.
   1. The check for four deliveries read the log too early. CloudWatch shows a line about 9 seconds late, and the fourth delivery is in the log. Only the check was wrong.
   2. The replay moved nothing. SQS reported COMPLETED with 0 messages, because the move started 6 seconds after the message arrived. The same move worked when it was repeated later. infra/replay.py now checks the number and tries again.

## Limits
1. The outage was made by giving the extract function an address where no model answers. A real Bedrock outage can return other errors.
2. In the second run the first move worked at once. The repeat in infra/replay.py is therefore tested only by a unit test.
3. The notices in the checks are simple. They say nothing new about accuracy.
4. The alarm has no email address yet, and the test did not check an email.
5. The checks ran for some minutes and not for days.

## Cost
The run used 39 of its 60 model calls. These include 8 calls that the outage tests stopped. From the logged tokens, one full run cost about 0.034 dollars for Bedrock. That figure leaves out the last answer, because its log line arrived too late. The AWS bill shows the cost of the other services later.

## Removal
infra/teardown.sh removed the stack on 2026-12-25 in about 3.5 minutes. A search afterwards found no function, bucket, log group or user pool of this project.

AWS still listed two removed resources for a while, a user pool and the link between the queue and its function. A direct request for each one answered that it does not exist. The budget alert stays on purpose. The CDK bucket existed before this project, and it still holds the small code package.

gate5_live/traces.json keeps the step histories of four runs and the number of resources of each type. It counts 75 resources. No screenshot of the AWS console was taken before the removal.
