"""Run the Gate 4 workflow on this computer with LocalStack. This file cannot reach AWS.

python infra/local/stack.py up      starts the containers and deploys the workflow
python infra/local/stack.py down    removes the containers

Every client uses the fixed address on this computer and invented keys. No AWS profile is read.
"""
import io
import json
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

import boto3

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "infra")]
import package  # noqa: E402
from notam_checker import workflow  # noqa: E402

ENDPOINT, FAKE = "http://127.0.0.1:4566", "http://127.0.0.1:4580"
NETWORK, REGION = "notam-local", "us-east-2"
LOCALSTACK = "localstack/localstack:4.7.0"
PYTHON = "public.ecr.aws/lambda/python:3.12"
CONTAINERS = ("notam-localstack", "notam-fake-bedrock")
CONCURRENCY = 2  # as in infra/cdk/notam_stack.py
MAX_MODEL_CALLS = 200
MAX_RECEIVES = 4  # one attempt and three retries, FR 05
LAMBDA_ROLE = "arn:aws:iam::000000000000:role/local"
FIXTURE = "tests/fixtures/workflow_notices.json"


def client(name):
    return boto3.Session(aws_access_key_id="test", aws_secret_access_key="test", region_name=REGION).client(name, endpoint_url=ENDPOINT)


def docker(*arguments, check=True):
    return subprocess.run(["docker", *arguments], check=check, capture_output=True, text=True).stdout.strip()


def fake(path, body=None):
    data = None if body is None else json.dumps(body).encode()
    with urllib.request.urlopen(urllib.request.Request(FAKE + path, data), timeout=5) as reply:
        return json.load(reply)


def _wait(test, seconds, what):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            if (found := test()):
                return found
        except Exception:  # The service is not ready yet.
            pass
        time.sleep(0.5)
    raise TimeoutError(f"No {what} after {seconds} seconds.")


def down():
    for name in CONTAINERS:
        docker("rm", "-f", "-v", name, check=False)
    left = docker("ps", "-aq", "--filter", f"network={NETWORK}", check=False).split()
    if left:
        docker("rm", "-f", "-v", *left, check=False)
    docker("network", "rm", NETWORK, check=False)


def bundle():
    """The code and an invented reference list with one airport. The real lists are not needed here."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as file:
        for name, content in package.files(package.INVENTED).items():
            entry = zipfile.ZipInfo(name)
            entry.external_attr = 0o644 << 16  # Lambda runs as another user, who must be able to read the file.
            file.writestr(entry, content)
    return out.getvalue()


def deploy():
    s3, sqs, events, table, steps, code = map(client, ("s3", "sqs", "events", "dynamodb", "stepfunctions", "lambda"))
    s3.create_bucket(Bucket="notices", CreateBucketConfiguration={"LocationConstraint": REGION})
    s3.put_bucket_notification_configuration(Bucket="notices", NotificationConfiguration={"EventBridgeConfiguration": {}})
    for name in ("notices", "limits"):
        table.create_table(TableName=name, BillingMode="PAY_PER_REQUEST", KeySchema=[{"AttributeName": "id", "KeyType": "HASH"}],
                           AttributeDefinitions=[{"AttributeName": "id", "AttributeType": "S"}])

    def arn(url):
        return sqs.get_queue_attributes(QueueUrl=url, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
    dead = sqs.create_queue(QueueName="dead-letters", Attributes={"MessageRetentionPeriod": "1209600"})["QueueUrl"]
    queue = sqs.create_queue(QueueName="intake", Attributes={
        "VisibilityTimeout": "3", "RedrivePolicy": json.dumps({"deadLetterTargetArn": arn(dead), "maxReceiveCount": MAX_RECEIVES})})["QueueUrl"]
    rule = events.put_rule(Name="new-notice", EventPattern=json.dumps({
        "source": ["aws.s3"], "detail-type": ["Object Created"], "detail": {"bucket": {"name": ["notices"]}, "object": {"key": [{"prefix": "notices/"}]}}}))
    sqs.set_queue_attributes(QueueUrl=queue, Attributes={"Policy": json.dumps({"Version": "2012-10-17", "Statement": [{
        "Effect": "Allow", "Principal": {"Service": "events.amazonaws.com"}, "Action": "sqs:SendMessage", "Resource": arn(queue),
        "Condition": {"ArnEquals": {"aws:SourceArn": rule["RuleArn"]}}}]})})
    events.put_targets(Rule="new-notice", Targets=[{"Id": "intake", "Arn": arn(queue)}])

    machine = f"arn:aws:states:{REGION}:000000000000:stateMachine:notam"
    names, content = {}, bundle()
    settings = {"TABLE": "notices", "BUCKET": "notices", "DEAD_LETTER_URL": dead, "STATE_MACHINE": machine, "MAX_RECEIVES": str(MAX_RECEIVES),
                "LIMITS_TABLE": "limits", "RUN_NAME": "local", "MAX_MODEL_CALLS": str(MAX_MODEL_CALLS),
                "AWS_ENDPOINT_URL_BEDROCK_RUNTIME": "http://notam-fake-bedrock:8080"}
    for step in ("intake", "decide", "operations", *workflow.STEPS):
        names[step] = code.create_function(
            FunctionName=f"notam-{step}", Runtime="python3.12", Handler=f"src.notam_checker.{'api' if step in ('decide', 'operations') else 'workflow'}.{step}", Role=LAMBDA_ROLE,
            Code={"ZipFile": content}, Timeout=60, MemorySize=512, Environment={"Variables": settings})["FunctionArn"]
    for step in names:
        code.get_waiter("function_active_v2").wait(FunctionName=f"notam-{step}")
        code.put_function_concurrency(FunctionName=f"notam-{step}", ReservedConcurrentExecutions=CONCURRENCY)
    # The local times are shorter than in AWS, so that the tests end quickly. The number of retries is the same.
    steps.create_state_machine(name="notam", roleArn=LAMBDA_ROLE, definition=workflow.definition(
        {"retry_seconds": 1, "wait_seconds": 600, **{s: names[s] for s in workflow.STEPS}}))
    code.create_event_source_mapping(FunctionName="notam-intake", EventSourceArn=arn(queue), BatchSize=1, ScalingConfig={"MaximumConcurrency": CONCURRENCY},
                                     FunctionResponseTypes=["ReportBatchItemFailures"])
    return {"queue": queue, "dead": dead, "queue_arn": arn(queue), "dead_arn": arn(dead), "machine": machine}


def up():
    down()
    docker("network", "create", NETWORK)
    docker("run", "-d", "--name", CONTAINERS[1], "--network", NETWORK, "-p", "127.0.0.1:4580:8080", "-v", f"{ROOT}/infra/local:/code:ro",
           "-v", f"{ROOT}/tests/fixtures:/fixtures:ro", "--entrypoint", "python3", PYTHON, "/code/fake_bedrock.py", "/fixtures/workflow_notices.json")
    docker("run", "-d", "--name", CONTAINERS[0], "--network", NETWORK, "-p", "127.0.0.1:4566:4566", "-v", "/var/run/docker.sock:/var/run/docker.sock",
           "-e", f"LAMBDA_DOCKER_NETWORK={NETWORK}", "-e", "DISABLE_EVENTS=1", "-e", "SKIP_SSL_CERT_DOWNLOAD=1",
           "-e", "SERVICES=s3,sqs,events,dynamodb,stepfunctions,lambda,logs,iam,sts", LOCALSTACK)
    _wait(lambda: client("s3").list_buckets()["ResponseMetadata"], 90, "LocalStack")
    _wait(lambda: fake("/calls") == {}, 30, "stand-in for Bedrock")
    return deploy()


if __name__ == "__main__":
    print(json.dumps({"up": up, "down": down}[sys.argv[1]](), indent=1))
