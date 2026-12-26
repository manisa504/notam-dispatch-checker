"""Send the dead letters back to the first queue, for example after an outage.

AWS_PROFILE=default python infra/replay.py

SQS counts a new message some seconds late. A move that starts too early reports COMPLETED with 0 messages moved.
This command therefore checks the number and tries again. A bad message returns to the dead letter queue after four deliveries.
"""
import time

import boto3


def replay(sqs, source, target, tries=6, pause=15, sleep=time.sleep):
    """Return how many messages were moved in each try. The last number is 0 only when nothing could be moved."""
    moved = []
    for _ in range(tries):
        sqs.start_message_move_task(SourceArn=source, DestinationArn=target)
        while True:
            sleep(2)
            task = sqs.list_message_move_tasks(SourceArn=source, MaxResults=1)["Results"][0]
            if task["Status"] != "RUNNING":
                break
        if task["Status"] != "COMPLETED":
            raise RuntimeError(f"The move ended with {task['Status']}: {task.get('FailureReason')}")
        moved.append(int(task.get("ApproximateNumberOfMessagesMoved", 0)))
        if moved[-1]:
            break
        sleep(pause)
    return moved


if __name__ == "__main__":
    session = boto3.Session(region_name="us-east-2")
    stack = session.client("cloudformation").describe_stacks(StackName="NotamDispatchChecker")["Stacks"][0]
    out = {o["OutputKey"]: o["OutputValue"] for o in stack["Outputs"]}
    result = replay(session.client("sqs"), out["DeadLetterArn"], out["IntakeQueueArn"])
    print(f"Moved {result[-1]} messages after {len(result)} tries." if result[-1] else "Nothing was moved. Look at the operations view.")
