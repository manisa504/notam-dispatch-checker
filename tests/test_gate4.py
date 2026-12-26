"""Gate 4 unit tests. They call the functions with moto, so they need no Docker and no network."""
import json
from pathlib import Path

import boto3
import pytest
from botocore.exceptions import ClientError, EndpointConnectionError
from moto import mock_aws

from notam_checker import api, pipeline, workflow
from notam_checker.matching import Flight, Stop

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT / "tests" / "fixtures" / "workflow_notices.json").read_text())["cases"]
FLIGHT = Flight("DEMO1", (Stop("departure", "KDEM", "2027-01-15T14:00", "13", ("G",)),))


@pytest.fixture
def cloud(monkeypatch):
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    for name, value in {"AWS_ACCESS_KEY_ID": "testing", "AWS_SECRET_ACCESS_KEY": "testing", "AWS_DEFAULT_REGION": "us-east-2",
                        "AWS_REGION": "us-east-2"}.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(pipeline, "load_reference", lambda: pipeline.Reference({"KDEM"}, {"KDEM": {"13", "31"}}))
    clients = workflow.aws
    clients.cache_clear()
    workflow.reference.cache_clear()
    with mock_aws():
        boto3.client("s3").create_bucket(Bucket="notices", CreateBucketConfiguration={"LocationConstraint": "us-east-2"})
        for name in ("notices", "limits"):
            boto3.client("dynamodb").create_table(
                TableName=name, BillingMode="PAY_PER_REQUEST", KeySchema=[{"AttributeName": "id", "KeyType": "HASH"}],
                AttributeDefinitions=[{"AttributeName": "id", "AttributeType": "S"}])
        dead = boto3.client("sqs").create_queue(QueueName="dead")["QueueUrl"]
        machine = boto3.client("stepfunctions").create_state_machine(
            name="notam", roleArn="arn:aws:iam::123456789012:role/x",
            definition='{"StartAt":"A","States":{"A":{"Type":"Pass","End":true}}}')["stateMachineArn"]
        for name, value in {"BUCKET": "notices", "TABLE": "notices", "DEAD_LETTER_URL": dead, "STATE_MACHINE": machine, "MAX_RECEIVES": "4",
                            "LIMITS_TABLE": "limits", "RUN_NAME": "test", "MAX_MODEL_CALLS": "2"}.items():
            monkeypatch.setenv(name, value)
        yield
    clients.cache_clear()
    workflow.reference.cache_clear()


def upload(content, key="notices/a.json"):
    body = content if isinstance(content, (str, bytes)) else json.dumps(content)
    boto3.client("s3").put_object(Bucket="notices", Key=key, Body=body)
    return key


def deliver(key, receive=1):
    body = json.dumps({"detail": {"bucket": {"name": "notices"}, "object": {"key": key}}})
    return workflow.intake({"Records": [{"messageId": "m1", "body": body, "attributes": {"ApproximateReceiveCount": str(receive)}}]})


def table():
    return boto3.resource("dynamodb").Table("notices").scan()["Items"]


def dead():
    url = [u for u in boto3.client("sqs").list_queues()["QueueUrls"]][0]
    return boto3.client("sqs").receive_message(QueueUrl=url, MaxNumberOfMessages=10, MessageAttributeNames=["All"]).get("Messages", [])


def runs():
    machine = boto3.client("stepfunctions").list_state_machines()["stateMachines"][0]["stateMachineArn"]
    return [e["name"] for e in boto3.client("stepfunctions").list_executions(stateMachineArn=machine)["executions"]]


def levels():
    return [(i["id"], i["level"]) for i in workflow.briefing(FLIGHT)]


def through_check(case):
    deliver(upload(CASES[case]["notice"]))
    record = table()[0]
    return workflow.check({"id": record["id"], "attempt": 1, "answer": CASES[case]["answer"]})


def test_fr_06_the_same_notice_twice_leaves_one_record_and_one_execution(cloud):
    for key in ("notices/a.json", "notices/copy.json"):
        assert deliver(upload(CASES["clear"]["notice"], key)) == {"batchItemFailures": []}
    assert [r["id"] for r in table()] == ["KDEM-A0001-27"]
    assert runs() == ["KDEM-A0001-27-1"]


def test_fr_06_a_retry_starts_the_execution_that_an_earlier_crash_left_out(cloud, monkeypatch):
    key, real = upload(CASES["clear"]["notice"]), workflow.start
    monkeypatch.setattr(workflow, "start", lambda *a: 1 / 0)
    assert deliver(key)["batchItemFailures"] and runs() == []
    monkeypatch.setattr(workflow, "start", real)
    assert deliver(key, 2) == {"batchItemFailures": []} and len(runs()) == len(table()) == 1


def test_fr_06_the_same_number_with_another_text_is_an_error(cloud):
    deliver(upload(CASES["clear"]["notice"]))
    other = {**CASES["clear"]["notice"], "text": "A) KDEM E)RWY 13/31 OPEN"}
    assert deliver(upload(other, "notices/b.json"))["batchItemFailures"] == [{"itemIdentifier": "m1"}]
    assert table()[0]["notice"]["text"] == CASES["clear"]["notice"]["text"]


@pytest.mark.parametrize("change", [
    {"number": "1"}, {"type": "apron"}, {"text": "RWY 13/31 CLSD"}, {"text": "A) KDEM E)" + "X" * 10_001}, {"start": "tomorrow"},
    {"end": "2027-01-15T11:00"}, {"extra": 1}, {"text": 5}, {"start": "2027-13-40T14:00"}])
def test_fr_05_a_bad_notice_is_refused(cloud, change):
    assert deliver(upload({**CASES["clear"]["notice"], **change}))["batchItemFailures"] and table() == []


def test_fr_05_a_bad_message_reaches_the_dead_letter_queue_with_its_error_after_four_deliveries(cloud):
    key = upload("this is not JSON")
    for receive in (1, 2, 3):
        assert deliver(key, receive)["batchItemFailures"] == [{"itemIdentifier": "m1"}]
        assert dead() == []
    assert deliver(key, 4) == {"batchItemFailures": []}
    message = dead()[0]
    assert "not valid JSON" in message["MessageAttributes"]["Error"]["StringValue"]
    assert message["MessageAttributes"]["Deliveries"]["StringValue"] == "4"
    assert json.loads(message["Body"])["detail"]["object"]["key"] == key


def test_fr_05_when_the_dead_letter_send_fails_the_message_stays_for_the_redrive_rule(cloud, monkeypatch):
    key = upload("bad")
    monkeypatch.setattr(workflow, "park", lambda *a: 1 / 0)
    assert deliver(key, 4)["batchItemFailures"] == [{"itemIdentifier": "m1"}]


def client_error(code):
    return ClientError({"Error": {"Code": code, "Message": "x"}}, "Converse")


@pytest.mark.parametrize("error,expected", [
    (client_error("ServiceUnavailableException"), workflow.BedrockUnavailable), (client_error("ThrottlingException"), workflow.BedrockUnavailable),
    (EndpointConnectionError(endpoint_url="x"), workflow.BedrockUnavailable), (client_error("AccessDeniedException"), ClientError)])
def test_fr_05_only_errors_that_can_pass_are_retried(cloud, monkeypatch, error, expected):
    deliver(upload(CASES["clear"]["notice"]))

    def broken(*_):
        raise error
    monkeypatch.setattr(workflow.bedrock, "ask", broken)
    with pytest.raises(expected):
        workflow.extract({"id": "KDEM-A0001-27", "attempt": 1})


def test_ac_02_a_failed_notice_is_undecided_in_the_briefing_and_a_replay_starts_a_new_attempt(cloud):
    key = upload(CASES["outage"]["notice"])
    deliver(key)
    assert levels() == [("KDEM-A0003-27", "undecided")]
    workflow.fail({"id": "KDEM-A0003-27", "attempt": 1, "error": {"Error": "BedrockUnavailable", "Cause": '{"errorMessage": "503"}'}})
    assert table()[0]["state"] == "failed" and levels() == [("KDEM-A0003-27", "undecided")]
    message = dead()[0]
    assert message["MessageAttributes"]["Error"]["StringValue"] == "BedrockUnavailable: 503"
    workflow.intake({"Records": [{"messageId": "m2", "body": message["Body"], "attributes": {"ApproximateReceiveCount": "1"}}]})
    assert sorted(runs()) == ["KDEM-A0003-27-1", "KDEM-A0003-27-2"]
    assert len(table()) == 1 and table()[0]["state"] == "received" and int(table()[0]["attempt"]) == 2


def test_fr_04_a_clear_notice_is_saved_without_a_person(cloud):
    result = through_check("clear")
    assert result["review"] is False
    workflow.save(result)
    assert table()[0]["state"] == "decided" and table()[0]["decided_by"] == "code"
    assert levels() == [("KDEM-A0001-27", "critical")]


def test_fr_04_an_unclear_notice_waits_and_the_token_stays_private(cloud, capsys):
    result = through_check("unclear")
    assert result["review"] and "runway 07 is not listed for KDEM" in result["reasons"]
    workflow.hold({**result, "token": "secret-token"})
    item = workflow.briefing(FLIGHT)[0]
    assert item["level"] == "undecided" and item["reasons"] == result["reasons"] and item["text"] == CASES["unclear"]["notice"]["text"]
    assert [r["item_id"] for r in item["records"]] == ["07"]  # User story 2: the fields stand next to the text.
    assert "secret-token" not in json.dumps(item) + capsys.readouterr().out


def test_fr_04_the_decision_of_the_dispatcher_is_checked_and_sent(cloud, monkeypatch):
    workflow.hold({**through_check("unclear"), "token": "T"})
    sent = []

    class Steps:
        def send_task_success(self, taskToken, output):
            sent.append((taskToken, json.loads(output)))
    real = workflow.aws
    monkeypatch.setattr(workflow, "aws", lambda name: Steps() if name == "stepfunctions" else real(name))
    good = {"airport": "KDEM", "item_type": "runway", "item_id": "13", "status": "restricted", "restriction": "LANDINGS"}
    for bad in ({"decision": "maybe"}, {"decision": "replace", "records": []}, {"decision": "replace", "records": [{**good, "status": "fine"}]},
                {"decision": "replace", "records": [{**good, "airport": "KZZZ"}]}, {"decision": "replace", "records": [{**good, "restriction": "TAXI"}]}):
        with pytest.raises(ValueError):
            workflow.decide({"id": "KDEM-A0002-27", **bad})
    workflow.decide({"id": "KDEM-A0002-27", "decision": "replace", "records": [good]})
    assert sent[0][0] == "T" and sent[0][1]["records"][0]["item_id"] == "13" and len(sent) == 1
    workflow.save({"id": "KDEM-A0002-27", "attempt": 1, "records": [], "decision": sent[0][1]})
    record = table()[0]
    assert record["decided_by"] == "dispatcher" and "token" not in record
    with pytest.raises(ValueError, match="does not wait"):
        workflow.decide({"id": "KDEM-A0002-27", "decision": "accept"})


def test_a_late_step_of_an_old_attempt_cannot_change_the_record(cloud):
    result = through_check("clear")
    with pytest.raises(ClientError):
        workflow.save({**result, "attempt": 2})
    assert table()[0]["state"] == "received"


def test_a_person_must_decide_when_the_model_gives_no_usable_answer(cloud):
    deliver(upload(CASES["clear"]["notice"]))
    result = workflow.check({"id": "KDEM-A0001-27", "attempt": 1, "answer": None})
    assert result["review"] and result["reasons"][0] == "the model gave no usable answer"


def test_fr_05_every_step_has_three_retries_and_a_path_to_the_failed_state():
    machine = json.loads(workflow.definition({"retry_seconds": 5, "wait_seconds": 60, **{n: n for n in workflow.STEPS}}))
    tasks = {k: v for k, v in machine["States"].items() if v["Type"] == "Task"}
    assert set(tasks) == {"Extract", "Check", "WaitForDispatcher", "Save", "MarkFailed"}
    for name, state in tasks.items():
        assert state["Retry"][1]["MaxAttempts"] == 3 and state["Retry"][1]["IntervalSeconds"] == 5
        # Waiting for a free function slot is not a failed attempt, so it has its own rule.
        assert state["Retry"][0]["ErrorEquals"] == ["Lambda.TooManyRequestsException"]
        assert "Lambda.TooManyRequestsException" not in state["Retry"][1]["ErrorEquals"]
        assert name == "MarkFailed" or state["Catch"][0] == {"ErrorEquals": ["States.ALL"], "ResultPath": "$.error", "Next": "MarkFailed"}
    assert "BedrockUnavailable" in tasks["Extract"]["Retry"][1]["ErrorEquals"]
    assert "${" not in json.dumps(machine)


def test_the_call_limit_stops_the_model_before_the_call(cloud, monkeypatch):
    deliver(upload(CASES["clear"]["notice"]))
    calls = []
    monkeypatch.setattr(workflow.bedrock, "ask", lambda *_: calls.append(1) or {"answer": CASES["clear"]["answer"], "error": None})
    for _ in range(2):
        workflow.extract({"id": "KDEM-A0001-27", "attempt": 1})
    with pytest.raises(workflow.CallLimitReached):
        workflow.extract({"id": "KDEM-A0001-27", "attempt": 1})
    assert len(calls) == 2
    assert json.loads(api.operations()["body"])["model_calls"] == {"run": "test", "used": 2, "limit": 2}


def test_the_operations_view_shows_a_bad_message_that_no_briefing_can_show(cloud):
    key = upload("this is not JSON")
    for receive in (1, 2, 3, 4):
        deliver(key, receive)
    assert table() == []
    for _ in range(2):  # Looking does not remove the message.
        view = json.loads(api.operations()["body"])
        assert view["dead_letter_queue"]["count"] == 1
        shown = view["dead_letter_queue"]["messages"][0]
        assert shown["file"] == key and shown["deliveries"] == "4" and "not valid JSON" in shown["error"]


BODY = {"name": "DEMO1", "stops": [{"role": "departure", "airport": "KDEM", "time": "2027-01-15T14:00", "runway": "13", "taxiways": ["G"]},
                                   {"role": "destination", "airport": "KDEM", "time": "2027-01-15T15:00"}]}


def test_fr_07_the_api_returns_a_briefing_with_the_original_text(cloud):
    deliver(upload(CASES["clear"]["notice"]))
    answer = api.briefing({"body": json.dumps(BODY)})
    item = json.loads(answer["body"])["items"][0]
    assert answer["statusCode"] == 200 and item["level"] == "undecided" and item["text"] == CASES["clear"]["notice"]["text"]


@pytest.mark.parametrize("body", ["x", "[]", "{}", json.dumps({"stops": [1, 2]}), "x" * 20_001,
                                  json.dumps({"stops": [BODY["stops"][0]] * 2}), json.dumps({"stops": [{**BODY["stops"][0], "time": "2027-13-40T99:99"}, BODY["stops"][1]]}),
                                  json.dumps({"stops": [{**BODY["stops"][0], "runway": "X"}, BODY["stops"][1]]})])
def test_the_api_refuses_a_bad_flight(cloud, body):
    assert api.briefing({"body": body})["statusCode"] == 400


def test_the_api_refuses_a_bad_decision_and_hides_internal_errors(cloud, monkeypatch, capsys):
    for body in ({"id": 5}, {"id": "KDEM-A0009-27", "decision": "accept"}):
        assert api.decide({"body": json.dumps(body)})["statusCode"] == 400
    monkeypatch.setattr(workflow, "records", lambda: 1 / 0)
    answer = api.operations()
    assert answer["statusCode"] == 500 and "division" not in answer["body"]
