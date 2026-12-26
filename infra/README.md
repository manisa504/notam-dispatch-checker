workflow.asl.json is the state machine. The local folder runs it with LocalStack, as reports/gate4.md describes.

The cdk folder holds the stack. budget.py creates the budget alert and must run first. live_check.py runs the live checks, replay.py replays a dead letter, and teardown.sh removes the stack. specs/deployment.md gives the order.
