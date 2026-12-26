# Event workflow

This file defines Gate 4. Everything runs on one computer with LocalStack. Nothing is created in AWS.

## Path of one notice
1. A file with one notice arrives in the S3 bucket under notices/.
2. S3 tells EventBridge. An EventBridge rule sends the event to an SQS queue.
3. The intake function reads the file, checks it, stores one record in DynamoDB and starts one Step Functions execution.
4. The workflow extracts the items with Bedrock, then plain code checks them.
5. Without a doubt, code saves the records as decided.
6. With a doubt, the workflow stores a task token and waits. It continues only after a dispatcher decides.

## The notice file
The file is JSON with five fields: number, type, text, start and end.
1. The number has the ICAO form, for example A0001/27.
2. The type is runway, taxiway or airport.
3. The text holds "A)" with the location and "E)" with the message, and has at most 10,000 characters.
4. Times are UTC, written like 2027-01-15T14:00. The end is null when the notice has no end.

A file that breaks one of these rules is a bad message.

## States of a record
| State | Meaning | In a briefing |
|---|---|---|
| received | the workflow has started | undecided |
| undecided | the workflow waits for a dispatcher | undecided |
| failed | the workflow stopped with an error | undecided |
| decided | code or a dispatcher accepted the records | by its level |

Every state except decided counts as undecided. A notice therefore cannot look harmless because a step failed.

## Rules
1. FR 06, one record. The record key is the location and the notice number. The intake writes it only when the key does not exist. The execution name comes from the key and the attempt number, so one attempt cannot start twice.
2. The same number with a different text is an error, not a duplicate. The stored record stays as it is.
3. FR 05, bad messages. The queue delivers a message four times. The intake logs the error of each delivery. After the fourth failure it puts the message on the dead letter queue with the error and removes it from the first queue. The redrive rule of the queue does the same move, without the error text, when the function itself crashes.
4. FR 05, outage. When Bedrock is not available, Step Functions tries the extraction again three times. The boto3 client itself does not retry, so the count is exact. After the last failure the record is marked as failed, and the original event goes to the dead letter queue with the error.
5. Recovery. infra/replay.py moves the messages from the dead letter queue back to the first queue and checks that they moved. This starts a new attempt for each failed record. The record keeps its key.
6. Errors that a retry cannot fix, such as refused access, skip the three retries of the extraction.
7. FR 04, approval. A dispatcher accepts the proposed records or gives other records. Code checks their form. A second decision on the same pause is refused. A pause ends after 30 days, and the record then becomes failed.
8. The task token never appears in a log, a trace or a briefing.
9. Logs hold the record key, the step and the error. They do not hold the notice text.

10. A busy function is not a failed attempt. Each function runs at most 2 copies, so a step may wait for a free slot up to 20 times. This does not use up the three retries.
11. Each named run may make a fixed number of model calls. The count is stored before each call. At the limit the notice becomes failed and stays undecided.
12. The operations view lists the dead letters with their errors, the notices that are not decided, and the model calls used. A bad message is visible there and nowhere else.

## Limits
1. LocalStack copies the behavior of AWS but is not AWS. Permissions, quotas and real delays are not tested before Gate 5.
2. A local program takes the place of Bedrock and gives prepared answers. These tests say nothing about the accuracy of the model.
3. A bad message has no record, so no briefing can show it. The operations view shows it, and an alarm watches the dead letter queue.
4. The retry times are 5, 15 and 45 seconds. An outage that lasts longer needs the recovery step by hand.
