"""Gate 4 failure tests against LocalStack. They run only when NOTAM_LOCAL=1, because they need Docker.

NOTAM_LOCAL=1 pytest tests/test_gate4_local.py
Each test writes its trace to reports/gate4_traces.
"""
import json
import os
import sys
import time
from pathlib import Path

import pytest

if os.getenv("NOTAM_LOCAL") != "1":
    pytest.skip("Set NOTAM_LOCAL=1 to run the tests with Docker.", allow_module_level=True)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "infra" / "local"))
import stack  # noqa: E402

from notam_checker import workflow  # noqa: E402
from notam_checker.matching import Flight, Stop  # noqa: E402

CASES = json.loads((ROOT / stack.FIXTURE).read_text())["cases"]
TRACES = ROOT / "reports" / "gate4_traces"
FLIGHT = Flight("DEMO1", (Stop("departure", "KDEM", "2027-01-15T14:00", "13", ("G",)), Stop("destination", "KDEM", "2027-01-15T15:00", "13", ("G",))))


@pytest.fixture(scope="module")
def local():
    before = {k: os.environ.pop(k, None) for k in ("AWS_PROFILE",)}
    os.environ.update({"AWS_ENDPOINT_URL": stack.ENDPOINT, "AWS_ACCESS_KEY_ID": "test", "AWS_SECRET_ACCESS_KEY": "test",
                       "AWS_REGION": stack.REGION, "AWS_DEFAULT_REGION": stack.REGION, "TABLE": "notices"})
    yield stack.up()
    stack.down()
    for name in ("AWS_ENDPOINT_URL", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_REGION", "AWS_DEFAULT_REGION", "TABLE"):
        del os.environ[name]
    os.environ.update({k: v for k, v in before.items() if v is not None})


@pytest.fixture(autouse=True)
def empty_dead_letter_queue(local):
    """Each test starts with an empty dead letter queue, so one failure cannot cause the next."""
    stack.client("sqs").purge_queue(QueueUrl=local["dead"])


def failures(error):
    """The log lines of the failed deliveries with this error. The logs arrive a moment after the queue changes."""
    return wait(lambda: len(found := [s for s in logs("intake", "failed") if error in s.get("error", "")]) >= stack.MAX_RECEIVES and found)


def wait(test, seconds=60):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if (found := test()):
            return found
        time.sleep(0.5)
    raise AssertionError(f"Nothing after {seconds} seconds.")


def upload(name, content):
    body = content if isinstance(content, str) else json.dumps(content)
    stack.client("s3").put_object(Bucket="notices", Key=f"notices/{name}.json", Body=body)


def record(key):
    found = stack.client("dynamodb").scan(TableName="notices", ConsistentRead=True)["Items"]
    return next((workflow.load(key) for i in found if i["id"]["S"] == key), None)


def state(key, wanted):
    return wait(lambda: (r := record(key)) and r["state"] == wanted and r)


def logs(step, match):
    """Return the log lines of one function that hold this text, in time order."""
    api, group = stack.client("logs"), f"/aws/lambda/notam-{step}"
    try:
        events = api.filter_log_events(logGroupName=group, limit=1000)["events"]
    except api.exceptions.ResourceNotFoundException:
        return []
    lines = [(e["timestamp"], json.loads(e["message"])) for e in events if e["message"].startswith('{"step"')]
    return [{"time": t, **line} for t, line in sorted(lines, key=lambda x: x[0]) if match in json.dumps(line)]


def dead_letters(url):
    """Read the dead letter queue without removing anything."""
    found = stack.client("sqs").receive_message(QueueUrl=url, MaxNumberOfMessages=10, VisibilityTimeout=0, MessageAttributeNames=["All"], WaitTimeSeconds=1)
    return [{"message": m["MessageId"], "body": json.loads(m["Body"]), **{k.lower(): v["StringValue"] for k, v in m.get("MessageAttributes", {}).items()}}
            for m in found.get("Messages", [])]


def executions(local, key):
    """Return each execution of one record with its steps. The task token is left out."""
    api, result = stack.client("stepfunctions"), []
    for run in sorted(api.list_executions(stateMachineArn=local["machine"])["executions"], key=lambda e: e["startDate"]):
        if not run["name"].startswith(key):
            continue
        events, zero = [], None
        for e in api.get_execution_history(executionArn=run["executionArn"], maxResults=500)["events"]:
            zero = zero or e["timestamp"]
            entered = e.get("stateEnteredEventDetails", {}).get("name")
            problem = next((v["error"] for k, v in e.items() if k.endswith("EventDetails") and isinstance(v, dict) and v.get("error")), None)
            events.append({"seconds": round((e["timestamp"] - zero).total_seconds(), 2), "event": e["type"],
                           **({"state": entered} if entered else {}), **({"error": problem} if problem else {})})
        result.append({"name": run["name"], "status": run["status"], "events": events})
    return result


def call(function, event):
    """Call an API function directly. API Gateway and Cognito are tested at Gate 5, because LocalStack does not offer them for free."""
    answer = json.load(stack.client("lambda").invoke(FunctionName=f"notam-{function}", Payload=json.dumps(event))["Payload"])
    return answer["statusCode"], json.loads(answer["body"])


def calls(case):
    return stack.fake("/calls").get(CASES[case]["notice"]["text"], 0)


def briefing():
    return {i["id"]: i for i in workflow.briefing(FLIGHT)}


def trace(name, **facts):
    TRACES.mkdir(exist_ok=True)
    text = json.dumps({"test": name, "where": "LocalStack on one computer, not AWS", **facts}, indent=1, default=str)
    assert "token" not in text.lower()
    (TRACES / f"{name}.json").write_text(text + "\n")


def test_fr_06_ac_03_duplicate_message_leaves_one_record(local):
    key, notice = "KDEM-A0001-27", CASES["clear"]["notice"]
    upload("clear", notice)
    state(key, "decided")
    upload("clear-copy", notice)
    event = {"detail": {"bucket": {"name": "notices"}, "object": {"key": "notices/clear.json"}}}
    stack.client("sqs").send_message(QueueUrl=local["queue"], MessageBody=json.dumps(event))
    seen = wait(lambda: len(found := logs("intake", key)) >= 3 and found)
    runs, items = executions(local, key), stack.client("dynamodb").scan(TableName="notices")["Items"]
    assert [s["result"] for s in seen] == ["new", "duplicate", "duplicate"]
    assert len(items) == 1 and len(runs) == 1 and calls("clear") == 1
    assert briefing()[key]["level"] == "critical"
    trace("duplicate", deliveries=seen, records=len(items), executions=runs, model_calls=calls("clear"), record=record(key), briefing=briefing()[key])


def test_fr_05_bad_message_is_delivered_four_times_then_moves_with_its_error(local):
    upload("broken", '{"number": "A0009/27", "type": ')
    parked = wait(lambda: dead_letters(local["dead"]), 90)
    seen = failures("not valid JSON")
    assert [s["delivery"] for s in seen] == [1, 2, 3, 4]
    assert len(parked) == 1 and "not valid JSON" in parked[0]["error"] and parked[0]["deliveries"] == "4"
    upload("short", CASES["short_outage"]["notice"])  # A good notice still passes after the bad one.
    state("KDEM-A0004-27", "decided")
    left = stack.client("sqs").get_queue_attributes(QueueUrl=local["queue"], AttributeNames=["ApproximateNumberOfMessages", "ApproximateNumberOfMessagesNotVisible"])["Attributes"]
    assert set(left.values()) == {"0"}
    parked = [{**p, "body": {"detail": {"bucket": p["body"]["detail"]["bucket"]["name"], "object": p["body"]["detail"]["object"]["key"]}}} for p in parked]
    status, view = call("operations", {})
    shown = view["dead_letter_queue"]["messages"][0]
    assert status == 200 and shown["file"] == "notices/broken.json" and "not valid JSON" in shown["error"]
    assert not any("A0009" in i for i in briefing())
    trace("bad_message", operations_view=view, deliveries=seen + logs("intake", "moved to the dead"), dead_letter_queue=parked, first_queue_after=left)


def test_fr_05_ac_02_bedrock_outage_retries_then_stays_undecided_until_the_replay(local):
    key = "KDEM-A0003-27"
    stack.fake("/outage", {"calls": -1})
    try:
        upload("outage", CASES["outage"]["notice"])
        during = state(key, "failed")
        parked = wait(lambda: dead_letters(local["dead"]))
    finally:
        stack.fake("/outage", {"calls": 0})
    shown, asked = briefing()[key], calls("outage")
    assert asked == 4 and [e["error"] for e in logs("extract", key)] == ["ServiceUnavailableException"] * 4
    assert shown["level"] == "undecided" and "BedrockUnavailable" in parked[0]["error"] and len(parked) == 1
    stack.client("sqs").start_message_move_task(SourceArn=local["dead_arn"], DestinationArn=local["queue_arn"])
    after = state(key, "decided")
    runs, items = executions(local, key), stack.client("dynamodb").scan(TableName="notices")["Items"]
    assert [r["status"] for r in runs] == ["FAILED", "SUCCEEDED"] and after["attempt"] == 2
    assert sum(i["id"]["S"] == key for i in items) == 1 and calls("outage") == 5 and briefing()[key]["level"] == "major"
    assert not dead_letters(local["dead"])
    trace("bedrock_outage", model_calls_during_outage=asked, record_during_outage=during, briefing_during_outage=shown, dead_letter_queue=parked,
          executions=runs, record_after_replay=after, briefing_after_replay=briefing()[key])


def test_fr_05_a_short_outage_needs_no_person(local):
    key, notice = "KDEM-A0005-27", {**CASES["outage"]["notice"], "number": "A0005/27"}
    before = calls("outage")
    stack.fake("/outage", {"calls": 2})
    upload("short-outage", notice)
    done = state(key, "decided")
    assert calls("outage") - before == 3 and done["attempt"] == 1 and not dead_letters(local["dead"])
    trace("short_outage", model_calls=calls("outage") - before, record=done, executions=executions(local, key))


def test_fr_04_ac_02_an_unclear_notice_pauses_until_a_dispatcher_decides(local):
    key = "KDEM-A0002-27"
    upload("unclear", CASES["unclear"]["notice"])
    state(key, "undecided")
    time.sleep(3)
    paused, shown = executions(local, key), briefing()[key]
    assert paused[0]["status"] == "RUNNING" and shown["level"] == "undecided" and shown["text"] == CASES["unclear"]["notice"]["text"]

    def decide(decision):
        return call("decide", {"body": json.dumps({"id": key, "decision": decision})})[0] == 200
    assert not decide("maybe") and decide("accept")
    after = state(key, "decided")
    assert after["decided_by"] == "dispatcher" and not decide("accept")
    runs = executions(local, key)
    assert runs[0]["status"] == "SUCCEEDED"
    trace("approval", briefing_during_pause=shown, executions=runs, record=after, briefing_after=briefing()[key])


def test_a_burst_of_notices_waits_for_the_two_function_slots(local):
    keys = [f"KDEM-B{i:04d}-27" for i in range(1, 13)]
    for i, key in enumerate(keys, 1):
        upload(key, {**CASES["clear"]["notice"], "number": f"B{i:04d}/27"})
    for key in keys:
        assert state(key, "decided")["attempt"] == 1
    assert not dead_letters(local["dead"])
    trace("burst", notices=len(keys), decided=len(keys), slots_for_each_function=stack.CONCURRENCY)


def test_fr_05_the_redrive_rule_moves_a_message_when_the_function_cannot(local):
    api = stack.client("lambda")
    settings = api.get_function_configuration(FunctionName="notam-intake")["Environment"]["Variables"]
    api.update_function_configuration(FunctionName="notam-intake", Environment={"Variables": {**settings, "DEAD_LETTER_URL": local["dead"] + "-missing"}})
    api.get_waiter("function_updated_v2").wait(FunctionName="notam-intake")
    upload("broken-again", "[]")
    parked = wait(lambda: dead_letters(local["dead"]), 90)
    seen = failures("exactly these fields")
    assert [s["delivery"] for s in seen] == [1, 2, 3, 4] and "error" not in parked[0]
    trace("redrive_rule", deliveries=seen, dead_letter_queue=[{"message": parked[0]["message"], "error": None}])
