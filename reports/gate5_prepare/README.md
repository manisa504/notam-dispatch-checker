# Gate 5, step 1: preparation

The budget alert was created on 2026-12-25 and is the only AWS resource so far. The stack is not deployed. The address must still be verified, because AWS sends no alert before that. The CDK diff only read the account.

1. cdk_diff.txt holds the full diff with the account number removed.
2. cost.json holds the expected cost of one test day. infra/cost.py calculates it.
3. specs/deployment.md holds the access rules, the limits and the commands.

## Differences found between the diagram, the specification and the code
| Subject | Before | Now |
|---|---|---|
| Dead letter queue | The diagram said 3 tries | 4 deliveries, one attempt and three retries |
| Approval | The diagram paused a whole briefing | One notice pauses |
| Step Functions | The diagram ran a briefing | It runs one notice. A briefing is one function call |
| Repeated notices | The diagram compared a hash | Location and notice number identify a notice, as in the code |
| Release of a briefing | The diagram had a release step | Removed, because neither the specification nor the code has one |
| Stored briefings | The diagram had a second table for them | Removed. A briefing is calculated when it is asked for |
| User story 2 | The briefing showed the text without the extracted fields | The briefing returns both |
| Low concurrency | A busy function would have used up the three retries | Waiting for a free slot is counted apart |

## Open difference
specs/plan.md says to use us-east-2 for every regional service. Claude Haiku 4.5 is available only through a US inference profile, so AWS may process a call in us-east-1, us-east-2 or us-west-2. The endpoint is in us-east-2.
