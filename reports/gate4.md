# Gate 4: Event workflow

Result: passed on one computer. Nothing was created in AWS.

LocalStack 4.7.0 took the place of AWS. A local program with prepared answers took the place of Bedrock. The three failure tests passed, and reports/gate4_traces holds their traces.

## The three failure tests
| Test | What happened |
|---|---|
| Duplicate | The same notice arrived 3 times. The table held 1 record, 1 execution ran, and the model was called 1 time. |
| Bad message | A broken file was delivered 4 times, one attempt and three retries. It then moved to the dead letter queue with the error "The file is not valid JSON." The next good notice passed. |
| Bedrock outage | The extraction was tried 4 times. The record became failed, the briefing showed the notice as undecided, and the message went to the dead letter queue with its error. After the outage a replay from that queue finished as attempt 2 on the same record. |

## Other local tests
1. A short outage of 2 failed calls ended without a person. The third call succeeded.
2. An unclear notice paused the workflow. The briefing showed it as undecided with the reason until the dispatcher function received a decision. A second decision was refused.
3. When the intake function could not write to the dead letter queue, the redrive rule of the queue moved the message after 4 deliveries. That message arrives without the error text. The error then stands only in the log.

## What failed on the way
1. The unit tests found that a replay stopped with a code error. It was fixed.
2. The first local package held reference files that the function could not read. The notice became failed and stayed undecided, as intended. The package was fixed.
3. One test read the wrong field and could not find its log lines. Its leftover message then broke the tests after it. Each test now starts with an empty dead letter queue.
4. One full run failed 4 of 6 tests because the computer went to sleep, which the power log shows. The tests now measure time without sleep. No assertion and no limit changed. Three full runs in a row then passed 6 of 6.

The saved traces come from a later run at the start of Gate 5. That run also covers the call limit, the operations view and a burst of 12 notices, and it passed 7 of 7.

## Limits
1. LocalStack is not AWS. Permissions, quotas, real delays and the real Bedrock errors are not tested before Gate 5.
2. The model answers were prepared, so this gate says nothing about accuracy.
3. The local waits are 1, 3 and 9 seconds. The planned waits in AWS are 5, 15 and 45 seconds. A longer outage needs a replay by hand.
4. A bad message has no record, so no briefing shows it. Gate 5 must add an alarm on the dead letter queue.
5. The dispatcher function does not check who calls it. Gate 5 adds the sign in.
6. The local tests do not run in GitHub Actions. The unit tests do.
7. The briefing reads the whole table. That is fine for a demo and slow for many notices.
8. The diagram was corrected at the start of Gate 5. It now shows 4 deliveries and a pause for one notice.

## How to repeat
```
docker info
NOTAM_LOCAL=1 .venv/bin/pytest tests/test_gate4_local.py
.venv/bin/python infra/local/report.py
```

## New test on 100 public notices
Not done. The FAA site refused the search, and the specification does not require this test. The guide and the random rule stay in labels as future work.
