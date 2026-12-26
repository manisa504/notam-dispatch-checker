# Deployment on AWS

This file defines Gate 5. The stack was deployed on 2026-12-25 after a separate GO.

## Stack
One CDK stack in us-east-2, called NotamDispatchChecker, holds everything except the budget. One stack makes the removal simple. infra/cdk/notam_stack.py defines it, and tests/test_gate5_stack.py checks the rules below on the generated template.

## Access
1. Each of the 9 functions has its own role. A role names single actions on single resources. No role uses a managed policy or a wildcard action.
2. Only the extract function may call Bedrock, and only Claude Haiku 4.5.
3. The API has three routes: POST /briefing, POST /decisions and GET /operations. Each needs a Cognito token.
4. Nobody can sign up. An administrator creates each user.
5. The bucket blocks public access. The queues, the bucket and the alarm topic accept only the services that need them. The queues and the bucket refuse connections without TLS.
6. The operations function can read the dead letter queue but cannot delete from it.

## Hard limits
| Limit | Value |
|---|---|
| Copies of each function at the same time | 2 |
| Model calls for one named run | 60 |
| Output of one model call | 4,000 tokens |
| API requests | 5 each second, 10 in a burst |
| Table use | 50 reads and 25 writes each second |
| Logs | kept 3 days |
| Notice files | removed after 7 days |

The next run needs a new name: cdk deploy -c run=live-check-2. The budget alert is a warning and not a limit, because AWS updates the figures only some hours later.

## What charges while idle
1. The alarm costs 10 cents a month. Without it, a bad message could stay unseen.
2. Lambda asks the empty queue for messages all day. The free tier normally covers these requests.
3. Nothing else has a price by the hour. There is no VPC, no provisioned capacity and no customer managed key.

## Known limits
1. Haiku 4.5 is available here only through a US inference profile. AWS may process a call in us-east-1, us-east-2 or us-west-2. All other services stay in us-east-2.
2. A bad message needs about 5 minutes to reach the dead letter queue, because the queue waits 90 seconds between deliveries. CloudWatch can report a queue late after a quiet period, so the alarm may arrive some minutes later.
3. The operations view is a JSON answer of the API and not a page.
4. Every signed in user may do everything. There is no split between readers and dispatchers.
5. No access log of the API and no trace service is set up. The function logs and the Step Functions history are the evidence.

6. The alarm has no email address yet. It shows only in the CloudWatch console.
7. A replay that starts some seconds after a message arrives can report COMPLETED with 0 messages moved. infra/replay.py checks the number and tries again.

## Budget
infra/budget.py creates a budget of 25 US dollars a month for the whole account, with alerts at 50, 80 and 100 percent of actual cost and at 100 percent of forecast cost. Credits are not subtracted, because they would hide the spending. The address comes from the variable NOTAM_BUDGET_EMAIL and stands in no file.

1. AWS sends a verification email, and no alert arrives before the address is verified. Source: https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-email-recipients.html
2. The forecast alert needs about 5 weeks of usage history. Source: https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-best-practices.html

## Commands
```
cd infra/cdk
npx aws-cdk@2.1152.0 diff --method=template       reads only
npx aws-cdk@2.1152.0 deploy --parameters AlertEmail=ADDRESS
cd ../..
python infra/replay.py                            sends the dead letters back after an outage
infra/teardown.sh                                 removes everything except the budget
infra/teardown.sh --check                         lists what is left
```
The teardown leaves the small code package in the CDK bucket, which existed before this project.
