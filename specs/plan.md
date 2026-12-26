# Technical plan: NOTAM Dispatch Checker on AWS

## Services
S3, EventBridge, SQS with a dead letter queue, Lambda, Amazon Bedrock, Step Functions, DynamoDB, API Gateway, Cognito, CloudWatch, CDK in us-east-2.

## Code layout
1. src/notam_checker holds the Python package.
2. infra holds the AWS CDK code.
3. tests holds unit, contract and evaluation tests.
4. demo holds the public Vercel sandbox.
5. site holds the GitHub Pages story.
6. video holds the brief, script and narration code.

## Decisions to confirm at Gate 0
1. Record the cloud region and the model names that the account can use. Check them in the account, because names change.
2. Record a monthly budget limit chosen by Manisha.
3. Record the smallest service tier that passes the live checks.
4. Use us-east-2 for every regional AWS service.

Recorded on 2026-12-25:
1. The AWS profile is "default" and the region is us-east-2.
2. The monthly budget limit is 25 US dollars.
3. The Bedrock model is Claude Haiku 4.5, called as us.anthropic.claude-haiku-4-5-20251001-v1:0. Manisha asked for the cheaper models, so Sonnet and Opus were not tested. Haiku 5.5 costs less, but AWS refused access to it for this account. Gate 1 compared Haiku 4.5 with Amazon Nova 2 Lite and Nova Micro on the validation split, and Haiku 4.5 missed the fewest restrictions.
4. The service tiers and limits stand in specs/deployment.md. The live checks of Gate 5 must confirm them.

## Security
1. Services use managed identities or roles, not stored keys.
2. Each service has only the permissions that it needs.
3. Logs hold no secrets and no personal data.

## Teardown
One command removes every paid resource. Run it after the evidence and screenshots are saved, then check that nothing is left running.
