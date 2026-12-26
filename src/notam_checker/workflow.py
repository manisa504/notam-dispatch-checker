"""The event workflow of Gate 4. specs/workflow.md defines the rules. The deploy code turns intake and STEPS into Lambda functions, and api.py holds the rest."""
import functools
import json
import os
import re
from dataclasses import asdict
from datetime import datetime

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError, ConnectionError, HTTPClientError

from . import bedrock, dataset, explain, matching, pipeline, prompt, rules
from .dataset import Notice, Record

MODEL = "haiku-4.5"
STEPS = ("extract", "check", "hold", "save", "fail")
FIELDS = {"number", "type", "text", "start", "end"}
LONGEST_TEXT = 10_000
LARGEST_FILE = 64 * 1024
TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d")
OPERATIONS = ("TAKEOFFS,LANDINGS", "TAKEOFFS", "LANDINGS")
TEMPORARY = {"ServiceUnavailableException", "ThrottlingException", "ModelTimeoutException", "ModelNotReadyException", "InternalServerException"}


class BadMessage(ValueError):
    """The message or its notice breaks a rule in specs/workflow.md."""


class CallLimitReached(Exception):
    """This run has used all of its model calls. A retry cannot help."""


class BedrockUnavailable(Exception):
    """An error that can pass, so Step Functions tries again."""


@functools.lru_cache
def aws(name):
    if name == "bedrock-runtime":
        # Step Functions counts the retries, so the client makes one attempt only.
        return boto3.client(name, config=Config(retries={"total_max_attempts": 1}, connect_timeout=5, read_timeout=50))
    return boto3.client(name)


def table():
    return boto3.resource("dynamodb").Table(os.environ["TABLE"])


@functools.lru_cache
def reference():
    return pipeline.load_reference()


def log(step, **facts):
    print(json.dumps({"step": step, **facts}))


def definition(values):
    """Fill the names and numbers into the state machine. A placeholder without a value stops the build."""
    text = (dataset.ROOT / "infra" / "workflow.asl.json").read_text()
    return re.sub(r'"\$\{(\w+)\}"', lambda m: json.dumps(values[m[1]]), text)


# Intake

def read_notice(raw):
    try:
        notice = json.loads(raw)
    except ValueError:
        raise BadMessage("The file is not valid JSON.") from None
    if not isinstance(notice, dict) or set(notice) != FIELDS:
        raise BadMessage(f"The file must hold exactly these fields: {', '.join(sorted(FIELDS))}.")
    if not all(isinstance(notice[f], str) for f in FIELDS - {"end"}) or not isinstance(notice["end"], str | None):
        raise BadMessage("Every field must be text. Only the end may be null.")
    if not re.fullmatch(r"[A-Z]\d{4}/\d{2}", notice["number"]):
        raise BadMessage("The number does not have the form A0001/27.")
    if notice["type"] not in dataset.TYPES:
        raise BadMessage("The type is not runway, taxiway or airport.")
    if len(notice["text"]) > LONGEST_TEXT or "E)" not in notice["text"] or not re.match(r"A\)\s*[A-Z]{4}\b", notice["text"]):
        raise BadMessage(f"The text needs A) with a location and E) with a message, in at most {LONGEST_TEXT} characters.")
    try:
        times = [datetime.fromisoformat(t) for t in (notice["start"], notice["end"]) if t is not None and TIME.fullmatch(t)]
    except ValueError:
        times = []
    if len(times) != 1 + (notice["end"] is not None) or times != sorted(times):
        raise BadMessage("The times must be UTC, written like 2027-01-15T14:00, with the end after the start.")
    return {**notice, "text": dataset.clean(notice["text"])}


def fetch(body):
    try:
        detail = json.loads(body)["detail"]
        bucket, key = detail["bucket"]["name"], detail["object"]["key"]
    except (ValueError, KeyError, TypeError):
        raise BadMessage("The message is not an S3 event.") from None
    if bucket != os.environ["BUCKET"]:
        raise BadMessage("The message names another bucket.")
    found = aws("s3").get_object(Bucket=bucket, Key=key)
    if found["ContentLength"] > LARGEST_FILE:
        raise BadMessage("The file is too large.")
    return read_notice(found["Body"].read()), {"bucket": bucket, "key": key}


def store(notice, source):
    """Write the record once. Return its key, its attempt number and what happened."""
    key = f"{rules.airport_of(notice['text'])}-{notice['number'].replace('/', '-')}"
    item = {"id": key, "attempt": 1, "state": "received", "notice": notice, "source": source}
    try:
        table().put_item(Item=item, ConditionExpression="attribute_not_exists(id)")
        return key, 1, "new"
    except ClientError as error:
        if error.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
    old = load(key)
    if old["notice"] != notice:
        raise BadMessage(f"Another notice is stored under {key}.")
    if old["state"] != "failed":
        return key, old["attempt"], "duplicate" if old["state"] != "received" else "duplicate, still in work"
    change(key, old["attempt"], ("failed",), attempt=old["attempt"] + 1, state="received", reasons=None, error=None)
    return key, old["attempt"] + 1, "replay"


def start(key, attempt):
    """The name is fixed for one attempt, so a second start changes nothing."""
    try:
        aws("stepfunctions").start_execution(stateMachineArn=os.environ["STATE_MACHINE"], name=f"{key}-{attempt}",
                                             input=json.dumps({"id": key, "attempt": attempt}))
    except ClientError as error:
        if error.response["Error"]["Code"] != "ExecutionAlreadyExists":
            raise


def park(body, error, deliveries, step):
    """Put a message on the dead letter queue together with its error."""
    facts = {"Error": error[:500], "Deliveries": str(deliveries), "Step": step}
    aws("sqs").send_message(QueueUrl=os.environ["DEAD_LETTER_URL"], MessageBody=body,
                            MessageAttributes={k: {"DataType": "String", "StringValue": v} for k, v in facts.items()})


def intake(event, _context=None):
    left = []
    for message in event["Records"]:
        delivery = int(message["attributes"]["ApproximateReceiveCount"])
        try:
            key, attempt, result = store(*fetch(message["body"]))
            if "duplicate" != result:
                start(key, attempt)
            log("intake", id=key, attempt=attempt, result=result, message=message["messageId"], delivery=delivery)
        except Exception as error:  # Every failure must be counted, whatever its cause.
            why = f"{type(error).__name__}: {error}"
            log("intake", result="failed", error=why, message=message["messageId"], delivery=delivery)
            try:
                if delivery >= int(os.environ["MAX_RECEIVES"]):
                    park(message["body"], why, delivery, "intake")
                    log("intake", result="moved to the dead letter queue", message=message["messageId"], delivery=delivery)
                    continue
            except Exception as second:  # The redrive rule of the queue moves the message instead.
                log("intake", result="dead letter send failed", error=type(second).__name__, message=message["messageId"])
            left.append({"itemIdentifier": message["messageId"]})
    return {"batchItemFailures": left}


# Records

def load(key):
    found = table().get_item(Key={"id": key}, ConsistentRead=True).get("Item")
    if found is None:
        raise KeyError(f"No record {key}.")
    return {**found, "attempt": int(found["attempt"])}


def change(key, now, states, **fields):
    """Change a record only when it is still in this attempt and in one of these states. None removes a field."""
    names = {f"#f{i}": f for i, f in enumerate(fields)}
    by = {f: n for n, f in names.items()}
    kept = {f: v for f, v in fields.items() if v is not None}
    gone = [by[f] for f, v in fields.items() if v is None]
    update = "SET " + ", ".join(f"{by[f]} = :{by[f][1:]}" for f in kept) + (f" REMOVE {', '.join(gone)}" if gone else "")
    allowed = {f":s{i}": s for i, s in enumerate(states)}
    table().update_item(
        Key={"id": key}, UpdateExpression=update,
        ConditionExpression=f"#now = :now AND #state IN ({', '.join(allowed)})",
        ExpressionAttributeNames={**names, "#now": "attempt", "#state": "state"},
        ExpressionAttributeValues={**{f":{by[f][1:]}": v for f, v in kept.items()}, **allowed, ":now": now})


def as_notice(record):
    return Notice(record["id"], record["notice"]["type"], record["notice"]["text"], ())


def count_call():
    """Count one model call before it is made. The count is atomic, so parallel functions cannot pass the limit together."""
    try:
        boto3.resource("dynamodb").Table(os.environ["LIMITS_TABLE"]).update_item(
            Key={"id": os.environ["RUN_NAME"]}, UpdateExpression="ADD calls :one",
            ConditionExpression="attribute_not_exists(calls) OR calls < :limit",
            ExpressionAttributeValues={":one": 1, ":limit": int(os.environ["MAX_MODEL_CALLS"])})
    except ClientError as error:
        if error.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
        raise CallLimitReached(f"The run {os.environ['RUN_NAME']} may make {os.environ['MAX_MODEL_CALLS']} model calls.") from None


# Steps of the state machine

def extract(event, _context=None):
    notice = as_notice(load(event["id"]))
    count_call()
    try:
        reply = bedrock.ask(aws("bedrock-runtime"), notice, MODEL)
    except (ConnectionError, HTTPClientError) as error:
        log("extract", **event, result="failed", error=type(error).__name__)
        raise BedrockUnavailable(type(error).__name__) from None
    except ClientError as error:
        code = error.response["Error"]["Code"]
        log("extract", **event, result="failed", error=code)
        if code in TEMPORARY:
            raise BedrockUnavailable(code) from None
        raise
    log("extract", **event, result="answered" if reply["answer"] else f"no usable answer: {reply['error']}", usage=reply.get("usage"))
    return {**event, "answer": reply["answer"]}


def check(event, _context=None):
    """The frozen Gate 2 rule and the added checks decide whether a person is needed."""
    notice = as_notice(load(event["id"]))
    first = None if event["answer"] is None else prompt.to_records(event["answer"], notice.category)
    signals = json.loads((dataset.ROOT / "specs" / "confidence_rule.json").read_text())["signals"]
    decision = pipeline.decide(notice, [first], reference(), signals)
    records = pipeline.expand(notice, decision.records)
    reasons = [*decision.reasons, *pipeline.doubts(notice, records)]
    log("check", id=event["id"], attempt=event["attempt"], review=bool(reasons), reasons=reasons)
    return {"id": event["id"], "attempt": event["attempt"], "records": [asdict(r) for r in records], "reasons": reasons, "review": bool(reasons)}


def hold(event, _context=None):
    change(event["id"], event["attempt"], ("received", "undecided"), state="undecided", token=event["token"],
           records=event["records"], reasons=event["reasons"])
    log("hold", id=event["id"], attempt=event["attempt"], result="waits for a dispatcher")


def save(event, _context=None):
    chosen = event.get("decision") or {"records": event["records"], "decided_by": "code"}
    change(event["id"], event["attempt"], ("received", "undecided", "decided"), state="decided", records=chosen["records"],
           decided_by=chosen["decided_by"], token=None)
    log("save", id=event["id"], attempt=event["attempt"], decided_by=chosen["decided_by"])
    return {"id": event["id"], "attempt": event["attempt"], "state": "decided"}


def fail(event, _context=None):
    """Mark the record as failed, then put the original event on the dead letter queue."""
    problem = event.get("error", {})
    try:
        cause = json.loads(problem.get("Cause") or "{}").get("errorMessage", "")
    except (ValueError, AttributeError):
        cause = ""
    why = f"{problem.get('Error', 'Unknown')}: {cause}".rstrip(": ")
    record = load(event["id"])
    change(event["id"], event["attempt"], ("received", "undecided", "failed"), state="failed", error=why, token=None,
           reasons=[f"the workflow stopped: {problem.get('Error', 'Unknown')}"])
    source = record["source"]
    park(json.dumps({"detail": {"bucket": {"name": source["bucket"]}, "object": {"key": source["key"]}}}), why, 1, "workflow")
    log("fail", id=event["id"], attempt=event["attempt"], error=why)
    return {"id": event["id"], "attempt": event["attempt"], "state": "failed"}


# The dispatcher

def _checked(records, notice):
    """A dispatcher may name a runway that the reference list does not hold, so only the form is checked."""
    if not isinstance(records, list) or not records:
        raise ValueError("The decision needs at least one record.")
    airport, result = rules.airport_of(notice["text"]), []
    for r in records:
        if (not isinstance(r, dict) or not {"airport", "item_type", "item_id", "status", "restriction"} <= set(r)
                or r["airport"] != airport or r["item_type"] != notice["type"] or not str(r["item_id"] or "").strip()
                or r["status"] not in prompt.LABELS or (notice["type"] != "taxiway" and r["restriction"] not in OPERATIONS)):
            raise ValueError("A record of the decision is not valid.")
        result.append(asdict(Record(r["airport"], r["item_type"], str(r["item_id"]).strip().upper(), r["status"], r["restriction"],
                                    str(r.get("label") or prompt.LABELS[r["status"]]))))
    return result


def decide(event, _context=None):
    record = load(event["id"])
    if record["state"] != "undecided" or "token" not in record:
        raise ValueError(f"{event['id']} does not wait for a decision.")
    if event.get("decision") not in ("accept", "replace"):
        raise ValueError("The decision must be accept or replace.")
    records = _checked(record["records"] if event["decision"] == "accept" else event.get("records"), record["notice"])
    aws("stepfunctions").send_task_success(taskToken=record["token"], output=json.dumps({"records": records, "decided_by": "dispatcher"}))
    log("decide", id=event["id"], attempt=record["attempt"], decision=event["decision"])
    return {"id": event["id"], "accepted": True}


def records():
    found, page = [], {}
    while page is not None:
        answer = table().scan(ConsistentRead=True, **page)
        found += answer["Items"]
        page = {"ExclusiveStartKey": answer["LastEvaluatedKey"]} if "LastEvaluatedKey" in answer else None
    return found


def briefing(flight):
    """Match every stored notice to one flight. A notice that is not decided stays undecided."""
    entries = []
    for r in records():
        reasons = [] if r["state"] == "decided" else r.get("reasons") or ["the notice is still in work"]
        entries.append(matching.Entry(r["id"], r["notice"]["text"], r["notice"]["start"], r["notice"]["end"],
                                      tuple(Record(**x) for x in r.get("records", ())), tuple(reasons)))
    return [{"id": i.key, "level": i.level, "role": i.role, "airport": i.airport, "sentence": explain.fixed(i, flight),
             "text": i.text, "records": [asdict(r) for r in i.records], "start": i.start, "end": i.end, "reasons": list(i.reasons)} for i in matching.brief(flight, entries)]
