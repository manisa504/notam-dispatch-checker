"""Gate 5: rules that the CloudFormation template must keep. The tests create nothing in AWS."""
import json
import sys
from pathlib import Path

import pytest

cdk = pytest.importorskip("aws_cdk")
from aws_cdk.assertions import Template  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "infra" / "cdk"), str(ROOT / "infra")]
import package  # noqa: E402

FUNCTIONS = {"intake", "extract", "check", "hold", "save", "fail", "briefing", "decide", "operations"}


@pytest.fixture(scope="module")
def resources(tmp_path_factory):
    from notam_stack import NotamStack
    code = package.build(tmp_path_factory.mktemp("code") / "package", package.INVENTED)
    made = NotamStack(cdk.App(), "Test", code=code, env=cdk.Environment(account="123456789012", region="us-east-2"))
    return Template.from_stack(made).to_json()["Resources"]


def of(resources, kind):
    return {k: v["Properties"] for k, v in resources.items() if v["Type"] == kind}


def statements(resources):
    return [(name, s) for name, p in of(resources, "AWS::IAM::Policy").items() for s in p["PolicyDocument"]["Statement"]]


def listed(value):
    return value if isinstance(value, list) else [value]


def test_every_function_has_its_own_role_low_concurrency_and_a_log_group(resources):
    functions = of(resources, "AWS::Lambda::Function")
    assert {p["Handler"].rsplit(".", 1)[1] for p in functions.values()} == FUNCTIONS and len(functions) == len(FUNCTIONS)
    assert len({json.dumps(p["Role"]) for p in functions.values()}) == len(functions)
    assert all(p["ReservedConcurrentExecutions"] == 2 and "LogGroup" in p["LoggingConfig"] for p in functions.values())
    groups = of(resources, "AWS::Logs::LogGroup")
    assert len(groups) == len(functions) and all(g["RetentionInDays"] == 3 for g in groups.values())


def test_no_policy_uses_a_wildcard_or_a_managed_policy(resources):
    for name, s in statements(resources):
        assert not any("*" in a for a in listed(s["Action"])), name
        for r in listed(s["Resource"]):
            assert r != "*" and ("*" not in json.dumps(r) or "/notices/*" in json.dumps(r)), (name, r)
    assert not any("ManagedPolicyArns" in p for p in of(resources, "AWS::IAM::Role").values())


def test_only_the_extraction_can_call_the_model_and_only_one_model(resources):
    found = [(n, s) for n, s in statements(resources) if any(a.startswith("bedrock") for a in listed(s["Action"]))]
    assert {n.split("Role")[0] for n, _ in found} == {"Extract"}
    assert all("claude-haiku-4-5" in json.dumps(r) for _, s in found for r in listed(s["Resource"]))


def test_the_api_is_the_only_public_door_and_every_route_needs_the_sign_in(resources):
    routes = of(resources, "AWS::ApiGatewayV2::Route")
    assert {r["RouteKey"] for r in routes.values()} == {"POST /briefing", "POST /decisions", "GET /operations"}
    assert all(r["AuthorizationType"] == "JWT" and r["AuthorizerId"] for r in routes.values())
    assert not of(resources, "AWS::Lambda::Url")
    for b in of(resources, "AWS::S3::Bucket").values():
        assert set(b["PublicAccessBlockConfiguration"].values()) == {True}
    for kind in ("AWS::S3::BucketPolicy", "AWS::SQS::QueuePolicy", "AWS::SNS::TopicPolicy"):
        for p in of(resources, kind).values():
            for s in p["PolicyDocument"]["Statement"]:
                assert s["Effect"] == "Deny" or ("Service" in s["Principal"] and s.get("Condition"))
    for pool in of(resources, "AWS::Cognito::UserPool").values():
        assert pool["AdminCreateUserConfig"]["AllowAdminCreateUserOnly"] is True
    stage, = of(resources, "AWS::ApiGatewayV2::Stage").values()
    assert stage["DefaultRouteSettings"] == {"ThrottlingBurstLimit": 10, "ThrottlingRateLimit": 5}


def test_fr_05_the_queue_delivers_four_times_and_the_alarm_watches_the_dead_letters(resources):
    queues = of(resources, "AWS::SQS::Queue")
    (name, main), = [(k, q) for k, q in queues.items() if "RedrivePolicy" in q]
    assert main["RedrivePolicy"]["maxReceiveCount"] == 4 and len(queues) == 2
    dead = main["RedrivePolicy"]["deadLetterTargetArn"]["Fn::GetAtt"][0]
    alarm, = of(resources, "AWS::CloudWatch::Alarm").values()
    assert alarm["Threshold"] == 1 and alarm["AlarmActions"] and alarm["Dimensions"][0]["Value"] == {"Fn::GetAtt": [dead, "QueueName"]}
    intake = next(p for p in of(resources, "AWS::Lambda::Function").values() if p["Handler"].endswith("intake"))
    assert main["VisibilityTimeout"] >= 6 * intake["Timeout"] and intake["Environment"]["Variables"]["MAX_RECEIVES"] == "4"


def test_nothing_charges_while_idle_and_nothing_stays_after_the_teardown(resources):
    allowed = {"AWS::Lambda::Function", "AWS::Lambda::Permission", "AWS::Lambda::EventSourceMapping", "AWS::Lambda::EventInvokeConfig", "AWS::IAM::Role",
               "AWS::IAM::Policy", "AWS::Logs::LogGroup", "AWS::S3::Bucket", "AWS::S3::BucketPolicy", "AWS::SQS::Queue", "AWS::SQS::QueuePolicy",
               "AWS::Events::Rule", "AWS::DynamoDB::Table", "AWS::StepFunctions::StateMachine", "AWS::Cognito::UserPool", "AWS::Cognito::UserPoolClient",
               "AWS::ApiGatewayV2::Api", "AWS::ApiGatewayV2::Route", "AWS::ApiGatewayV2::Integration", "AWS::ApiGatewayV2::Authorizer",
               "AWS::ApiGatewayV2::Stage", "AWS::CloudWatch::Alarm", "AWS::SNS::Topic", "AWS::SNS::TopicPolicy", "AWS::SNS::Subscription"}
    assert {r["Type"] for r in resources.values()} <= allowed
    assert all(r.get("DeletionPolicy", "Delete") == "Delete" for r in resources.values())
    assert all(t["BillingMode"] == "PAY_PER_REQUEST" for t in of(resources, "AWS::DynamoDB::Table").values())


def test_the_template_holds_no_address(resources):
    assert "@" not in json.dumps({k: v for k, v in resources.items() if v["Type"].startswith("AWS::SNS")})


def test_the_budget_has_the_agreed_alerts_and_refuses_a_missing_address():
    import budget
    asked = budget.request("123456789012", "someone@example.com")
    assert asked["Budget"]["BudgetLimit"] == {"Amount": "25", "Unit": "USD"} and asked["Budget"]["CostTypes"]["IncludeCredit"] is False
    assert [(n["Notification"]["NotificationType"], n["Notification"]["Threshold"]) for n in asked["NotificationsWithSubscribers"]] == [
        ("ACTUAL", 50), ("ACTUAL", 80), ("ACTUAL", 100), ("FORECASTED", 100)]
    for wrong in (None, "", "[email address]"):
        with pytest.raises(SystemExit):
            budget.request("123456789012", wrong)


def test_fr_05_a_replay_that_moved_nothing_is_tried_again():
    from replay import replay

    class Queue:
        moved, starts = [0, 0, 1], 0

        def start_message_move_task(self, **_):
            self.starts += 1

        def list_message_move_tasks(self, **_):
            return {"Results": [{"Status": "COMPLETED", "ApproximateNumberOfMessagesMoved": self.moved[self.starts - 1]}]}
    queue = Queue()
    assert replay(queue, "a", "b", sleep=lambda _: None) == [0, 0, 1] and queue.starts == 3
    queue.moved, queue.starts = [0] * 6, 0
    assert replay(queue, "a", "b", sleep=lambda _: None) == [0] * 6
