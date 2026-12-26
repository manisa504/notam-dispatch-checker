"""The three functions behind the API. API Gateway checks the Cognito sign in before it calls them."""
import json
import os
import re

import boto3
from botocore.exceptions import ClientError

from . import matching, workflow
from .matching import Flight, Stop

LONGEST_BODY = 20_000
PEEKS = 5


def reply(status, body):
    return {"statusCode": status, "headers": {"content-type": "application/json", "cache-control": "no-store"}, "body": json.dumps(body, default=str)}


def _answer(step, work):
    try:
        return reply(200, work())
    except ValueError as error:  # The input breaks a rule. The message names the rule and holds no internal detail.
        return reply(400, {"error": str(error)})
    except Exception as error:
        workflow.log(step, result="failed", error=type(error).__name__)
        return reply(500, {"error": "The request failed. The log holds the reason."})


def _body(event):
    text = event.get("body") or ""
    if event.get("isBase64Encoded") or len(text) > LONGEST_BODY:
        raise ValueError("The request body is not plain JSON or is too long.")
    try:
        body = json.loads(text)
    except ValueError:
        raise ValueError("The request body is not valid JSON.") from None
    if not isinstance(body, dict):
        raise ValueError("The request body must be a JSON object.")
    return body


def read_flight(body):
    stops = body.get("stops")
    if not isinstance(stops, list) or not 2 <= len(stops) <= 6:
        raise ValueError("A flight needs between 2 and 6 stops.")
    result = []
    for s in stops:
        if (not isinstance(s, dict) or s.get("role") not in matching.ROLES or not re.fullmatch(r"[A-Z]{4}", str(s.get("airport")))
                or not workflow.TIME.fullmatch(str(s.get("time")))):
            raise ValueError("Each stop needs a role, an airport such as KDEM and a UTC time such as 2027-01-15T14:00.")
        workflow.datetime.fromisoformat(s["time"])
        runway, taxiways = s.get("runway"), s.get("taxiways", [])
        if runway is not None and not re.fullmatch(r"\d{1,2}[LRC]?", str(runway)):
            raise ValueError("A runway looks like 09L.")
        if not isinstance(taxiways, list) or not all(isinstance(t, str) and re.fullmatch(r"[A-Z0-9]{1,8}", t) for t in taxiways):
            raise ValueError("Taxiways must be a list of names such as B4.")
        result.append(Stop(s["role"], s["airport"], s["time"], runway, tuple(taxiways)))
    if not {"departure", "destination"} <= {s.role for s in result}:
        raise ValueError("A flight needs a departure and a destination.")
    return Flight(str(body.get("name", "flight"))[:20], tuple(result))


def briefing(event, _context=None):
    return _answer("briefing", lambda: {"note": "Research demo. Do not use it for flying.", "items": workflow.briefing(read_flight(_body(event)))})


def decide(event, _context=None):
    def work():
        body = _body(event)
        if not re.fullmatch(r"[A-Z]{4}-[A-Z]\d{4}-\d{2}", str(body.get("id"))):
            raise ValueError("The id looks like KDEM-A0001-27.")
        try:
            return workflow.decide(body)
        except KeyError:
            raise ValueError("No notice has this id.") from None
        except ClientError as error:
            if error.response["Error"]["Code"] in ("TaskTimedOut", "TaskDoesNotExist", "InvalidToken"):
                raise ValueError(f"{body['id']} does not wait for a decision.") from None
            raise
    return _answer("decide", work)


def dead_letters():
    """Look at the dead letter queue without removing anything. One look can miss messages, so the count shows what is missing."""
    queue, url, found = workflow.aws("sqs"), os.environ["DEAD_LETTER_URL"], {}
    count = int(queue.get_queue_attributes(QueueUrl=url, AttributeNames=["ApproximateNumberOfMessages"])["Attributes"]["ApproximateNumberOfMessages"])
    for _ in range(PEEKS):
        answer = queue.receive_message(QueueUrl=url, MaxNumberOfMessages=10, VisibilityTimeout=0, WaitTimeSeconds=1,
                                       AttributeNames=["SentTimestamp"], MessageAttributeNames=["All"])
        for m in answer.get("Messages", []):
            facts = {k: v.get("StringValue") for k, v in m.get("MessageAttributes", {}).items()}
            try:
                file = json.loads(m["Body"])["detail"]["object"]["key"]
            except (ValueError, KeyError, TypeError):
                file = None
            found[m["MessageId"]] = {"message": m["MessageId"], "file": file, "step": facts.get("Step"), "deliveries": facts.get("Deliveries"),
                                     "error": facts.get("Error") or facts.get("ERROR_MESSAGE") or "No error text. Read the log of the intake function.",
                                     "sent": int(m["Attributes"]["SentTimestamp"])}
        if len(found) >= count:
            break
    return {"count": max(count, len(found)), "shown": len(found), "messages": sorted(found.values(), key=lambda m: m["sent"])}


def operations(_event=None, _context=None):
    """The operations view. A bad message appears here, because it has no record and no briefing can show it."""
    def work():
        waiting = [{"id": r["id"], "state": r["state"], "reasons": r.get("reasons") or ["the notice is still in work"], "error": r.get("error")}
                   for r in workflow.records() if r["state"] != "decided"]
        run = os.environ["RUN_NAME"]
        used = boto3.resource("dynamodb").Table(os.environ["LIMITS_TABLE"]).get_item(Key={"id": run}, ConsistentRead=True).get("Item", {})
        return {"dead_letter_queue": dead_letters(), "not_decided": sorted(waiting, key=lambda r: r["id"]),
                "model_calls": {"run": run, "used": int(used.get("calls", 0)), "limit": int(os.environ["MAX_MODEL_CALLS"])}}
    return _answer("operations", work)
