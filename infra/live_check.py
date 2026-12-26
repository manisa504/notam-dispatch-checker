"""Live checks of Gate 5 against the deployed stack. Every notice and flight is invented. The airport names are real.

AWS_PROFILE=default python infra/live_check.py 1     the number is the series of the run, so that notice numbers do not repeat
The result goes to reports/gate5_live/checks.json. The account number is masked, and no token or password is saved.
"""
import json
import re
import secrets
import ssl
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import boto3
import botocore

from replay import replay

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "gate5_live" / "checks.json"
SERIES = int(sys.argv[1]) * 100
session = boto3.Session(region_name="us-east-2")
aws = {n: session.client(n) for n in ("cloudformation", "s3", "sqs", "dynamodb", "stepfunctions", "lambda", "logs", "cognito-idp", "cloudwatch", "sts")}
ACCOUNT = aws["sts"].get_caller_identity()["Account"]
STACK = aws["cloudformation"].describe_stacks(StackName="NotamDispatchChecker")["Stacks"][0]
O = {o["OutputKey"]: o["OutputValue"] for o in STACK["Outputs"]}
PARTS = {r["LogicalResourceId"]: r["PhysicalResourceId"] for page in aws["cloudformation"].get_paginator("list_stack_resources").paginate(StackName="NotamDispatchChecker")
         for r in page["StackResourceSummaries"]}
FLIGHT = {"name": "LIVE1", "stops": [
    {"role": "departure", "airport": "KCVG", "time": "2027-01-15T14:00", "runway": "18C", "taxiways": ["D"]},
    {"role": "destination", "airport": "KIND", "time": "2027-01-15T15:00", "runway": "05L"}]}
RESULTS, STARTED = [], int(time.time() * 1000)
# Some Python installations have no root certificates, so the list that comes with botocore is used.
TLS = ssl.create_default_context(cafile=str(Path(botocore.__file__).parent / "cacert.pem"))


def part(name):
    return next(v for k, v in PARTS.items() if re.fullmatch(name + r"[0-9A-F]{8}", k))


def queue_url(arn):
    return aws["sqs"].get_queue_url(QueueName=arn.split(":")[-1])["QueueUrl"]


def record(name, passed, **facts):
    RESULTS.append({"check": name, "passed": bool(passed), **facts})
    print("PASS" if passed else "FAIL", name, json.dumps(facts, default=str)[:300], flush=True)


def wait(test, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if (found := test()):
            return found
        time.sleep(2)
    return None


def http(method, path, token=None, body=None):
    headers = {"content-type": "application/json", **({"authorization": f"Bearer {token}"} if token else {})}
    asked = urllib.request.Request(O["ApiUrl"].rstrip("/") + path, method=method, headers=headers, data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.urlopen(asked, timeout=40, context=TLS) as answer:
            return answer.status, json.load(answer)
    except urllib.error.HTTPError as error:
        text = error.read().decode()
        return error.code, json.loads(text) if text.startswith("{") else text


def number(i):
    return f"L{SERIES + i:04d}/27"


def notice(i, kind, text, end="2027-01-15T20:00"):
    return {"number": number(i), "type": kind, "text": text, "start": "2027-01-15T10:00", "end": end}


def key(i, airport="KCVG"):
    return f"{airport}-{number(i).replace('/', '-')}"


def upload(name, content):
    body = content if isinstance(content, str) else json.dumps(content)
    aws["s3"].put_object(Bucket=O["BucketName"], Key=f"notices/{SERIES}-{name}.json", Body=body)


def row(k):
    item = aws["dynamodb"].get_item(TableName=part("NoticeTable"), Key={"id": {"S": k}}, ConsistentRead=True).get("Item")
    return item and {"state": item["state"]["S"], "attempt": int(item["attempt"]["N"]), "error": item.get("error", {}).get("S"), "by": item.get("decided_by", {}).get("S")}


def in_state(k, state, seconds=90):
    return wait(lambda: (r := row(k)) and r["state"] == state and r, seconds)


def lines(function, text):
    group = part(f"{function}Logs")
    found = [json.loads(e["message"]) for page in aws["logs"].get_paginator("filter_log_events").paginate(logGroupName=group, startTime=STARTED)
             for e in page["events"] if e["message"].startswith('{"step"')]
    return [x for x in found if text in json.dumps(x)]


def runs(k):
    api = aws["stepfunctions"]
    return [{"name": e["name"], "status": e["status"]} for page in api.get_paginator("list_executions").paginate(stateMachineArn=O["MachineArn"])
            for e in page["executions"] if e["name"].startswith(k + "-")]


def extraction_tries(k):
    api = aws["stepfunctions"]
    arn = O["MachineArn"].replace(":stateMachine:", ":execution:") + f":{k}-1"
    events = api.get_execution_history(executionArn=arn, maxResults=200)["events"]
    begin, count, state = events[0]["timestamp"], [], None
    for e in events:
        state = e.get("stateEnteredEventDetails", {}).get("name", state)
        if e["type"] == "TaskScheduled" and state == "Extract":
            count.append(round((e["timestamp"] - begin).total_seconds(), 1))
    return count


def sign_in():
    api, name, password = aws["cognito-idp"], "live-check", "Aa1!" + secrets.token_urlsafe(24)
    try:
        api.admin_create_user(UserPoolId=O["PoolId"], Username=name, MessageAction="SUPPRESS")
    except api.exceptions.UsernameExistsException:
        pass
    api.admin_set_user_password(UserPoolId=O["PoolId"], Username=name, Password=password, Permanent=True)
    return api.admin_initiate_auth(UserPoolId=O["PoolId"], ClientId=O["ClientId"], AuthFlow="ADMIN_USER_PASSWORD_AUTH",
                                   AuthParameters={"USERNAME": name, "PASSWORD": password})["AuthenticationResult"]["IdToken"]


def access(token):
    routes = [("POST", "/briefing"), ("POST", "/decisions"), ("GET", "/operations")]
    without = [http(m, p, None, {} if m == "POST" else None)[0] for m, p in routes]
    wrong = [http(m, p, token[:-8] + "AAAAAAAA", {} if m == "POST" else None)[0] for m, p in routes]
    record("The API refuses a request without a valid sign in", without == wrong == [401] * 3, without_token=without, changed_token=wrong)
    record("The API answers a signed in user", http("GET", "/operations", token)[0] == 200)
    try:
        aws["cognito-idp"].sign_up(ClientId=O["ClientId"], Username="stranger", Password="Aa1!" + secrets.token_urlsafe(24))
        refused = False
    except aws["cognito-idp"].exceptions.NotAuthorizedException:
        refused = True
    record("Nobody can sign up", refused)
    try:
        urllib.request.urlopen(f"https://{O['BucketName']}.s3.us-east-2.amazonaws.com/notices/{SERIES}-clear.json", timeout=20, context=TLS)
        status = 200
    except urllib.error.HTTPError as error:
        status = error.code
    record("The bucket refuses a public read", status == 403, status=status)


def brief(token):
    status, answer = http("POST", "/briefing", token, FLIGHT)
    return {i["id"]: i for i in answer["items"]} if status == 200 else {}


def main():
    first, k = time.time(), key(1)
    clear = notice(1, "runway", "A) KCVG E)RWY 18C/36C CLSD DUE WIP")
    upload("clear", clear)
    upload("broken", '{"number": "L0009/27", "type": ')  # Its four deliveries run while the other checks run.
    began = time.monotonic()
    token = sign_in()
    access(token)

    done = in_state(k, "decided")
    upload("clear-copy", clear)
    aws["sqs"].send_message(QueueUrl=queue_url(O["IntakeQueueArn"]), MessageBody=json.dumps(
        {"detail": {"bucket": {"name": O["BucketName"]}, "object": {"key": f"notices/{SERIES}-clear.json"}}}))
    seen = wait(lambda: len(x := lines("Intake", k)) >= 3 and x, 90) or lines("Intake", k)
    shown = brief(token).get(k, {})
    record("FR 06, AC 03: three deliveries of one notice leave one record and one run", done and len(runs(k)) == 1 and sorted(x["result"] for x in seen) == ["duplicate", "duplicate", "new"],
           results=[x["result"] for x in seen], runs=runs(k), record=row(k))
    record("FR 01, FR 03, FR 07: the model extracts and the briefing shows the notice", shown.get("level") == "critical" and shown.get("text") == clear["text"], briefing=shown)

    u = key(2)
    upload("unclear", notice(2, "runway", "A) KCVG E)RWY 07/25 CLSD"))
    held = in_state(u, "undecided")
    shown = brief(token).get(u, {})
    record("FR 04, AC 02: an unclear notice pauses and stays undecided in the briefing", held and shown.get("level") == "undecided" and runs(u)[0]["status"] == "RUNNING",
           reasons=shown.get("reasons"), run=runs(u))
    fixed = [{"airport": "KCVG", "item_type": "runway", "item_id": e, "status": "restricted", "restriction": "TAKEOFFS,LANDINGS"} for e in ("07", "25")]
    bad, good = http("POST", "/decisions", token, {"id": u, "decision": "maybe"})[0], http("POST", "/decisions", token, {"id": u, "decision": "replace", "records": fixed})[0]
    after = in_state(u, "decided")
    again = http("POST", "/decisions", token, {"id": u, "decision": "accept"})[0]
    record("FR 04: a decision through the API resumes the run once", (bad, good, again) == (400, 200, 400) and after and after["by"] == "dispatcher",
           statuses={"invalid": bad, "valid": good, "second": again}, record=after, run=runs(u))

    keys = [key(i) for i in range(20, 32)]
    for i, b in enumerate(keys, 20):
        upload(f"burst{i}", notice(i, "taxiway", f"A) KCVG E)TWY D{i - 19} CLSD"))
    ends = [in_state(b, "decided", 180) or row(b) for b in keys]
    record("Twelve notices at once finish with two copies of each function", all(r and r["state"] == "decided" and r["attempt"] == 1 for r in ends), states=[r and r["state"] for r in ends])

    parked = wait(lambda: (v := http("GET", "/operations", token)[1]).get("dead_letter_queue", {}).get("messages") and v, 480)
    minutes = round((time.monotonic() - began) / 60, 1)
    # CloudWatch shows a log line about 9 seconds late, so the check waits for the line of the last delivery.
    wait(lambda: lines("Intake", "moved to the dead letter queue"), 60)
    failures = [x["delivery"] for x in lines("Intake", "not valid JSON") if x["result"] == "failed"]
    letter = next((m for m in (parked or {}).get("dead_letter_queue", {}).get("messages", []) if m["file"] == f"notices/{SERIES}-broken.json"), None)
    record("FR 05: a bad message moves after four deliveries, and the operations view shows it", letter and failures == [1, 2, 3, 4], deliveries=failures, minutes=minutes, shown=letter)
    record("AC 02 limit: no briefing shows the bad message", not any("L0009" in i for i in brief(token)))
    alarm = wait(lambda: aws["cloudwatch"].describe_alarms(AlarmNames=[O["AlarmName"]])["MetricAlarms"][0]["StateValue"] == "ALARM", 1200)
    record("The dead letter alarm goes off", alarm, minutes_after_upload=round((time.monotonic() - began) / 60, 1))
    aws["sqs"].purge_queue(QueueUrl=queue_url(O["DeadLetterArn"]))
    time.sleep(61)

    # The outage: for a short time the extract function gets an address where no model answers.
    name, o = part("ExtractFunction"), key(3)
    settings = aws["lambda"].get_function_configuration(FunctionName=name)["Environment"]["Variables"]

    def use(variables):
        aws["lambda"].update_function_configuration(FunctionName=name, Environment={"Variables": variables})
        aws["lambda"].get_waiter("function_updated_v2").wait(FunctionName=name)
    use({**settings, "AWS_ENDPOINT_URL_BEDROCK_RUNTIME": "https://127.0.0.1:9"})
    try:
        upload("outage", notice(3, "taxiway", "A) KCVG E)TWY D CLSD"))
        down = in_state(o, "failed", 240)
        shown = brief(token).get(o, {})
        view = wait(lambda: (v := http("GET", "/operations", token)[1]).get("dead_letter_queue", {}).get("messages") and v, 60) or {}
        tries = extraction_tries(o)
    finally:
        use(settings)
    letters = view.get("dead_letter_queue", {}).get("messages")
    record("FR 05, AC 02: an outage gives four tries, then an undecided notice and a dead letter", down and len(tries) == 4 and shown.get("level") == "undecided" and letters,
           tries_at_seconds=tries, record=down, reasons=shown.get("reasons"), dead_letters=letters)
    moved = replay(aws["sqs"], O["DeadLetterArn"], O["IntakeQueueArn"])
    back = in_state(o, "decided", 180)
    record("FR 05: a replay after the outage finishes the same record", back and back["attempt"] == 2, moved_in_each_try=moved, record=back, runs=runs(o), level=brief(token).get(o, {}).get("level"))

    usage = [x["usage"] for x in lines("Extract", "answered") if x.get("usage")]
    calls = http("GET", "/operations", token)[1].get("model_calls")
    cost = sum(u["input"] * 1.10 + u["output"] * 5.50 for u in usage) / 1e6
    aws["cognito-idp"].admin_delete_user(UserPoolId=O["PoolId"], Username="live-check")
    report = {"where": "AWS us-east-2, stack NotamDispatchChecker", "date": time.strftime("%Y-%m-%d", time.gmtime(first)), "note": "Every notice and flight is invented.",
              "passed": sum(r["passed"] for r in RESULTS), "checks": len(RESULTS), "model_calls": calls,
              "answered_calls": len(usage), "tokens": {k: sum(u[k] for u in usage) for k in ("input", "output")}, "bedrock_cost_usd": round(cost, 4),
              "minutes": round((time.time() - first) / 60, 1), "results": RESULTS}
    text = json.dumps(report, indent=1, default=str).replace(ACCOUNT, "ACCOUNT").replace(O["BucketName"], "BUCKET")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(text + "\n")
    print(report["passed"], "of", report["checks"], "checks passed", calls, report["bedrock_cost_usd"])


main()
