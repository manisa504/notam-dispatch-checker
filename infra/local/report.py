"""Build reports/gate4.json from the saved traces. python infra/local/report.py"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TRACES = ROOT / "reports" / "gate4_traces"


def read(name):
    return json.loads((TRACES / f"{name}.json").read_text())


def tries(execution, state):
    """How often one state of an execution started its task."""
    inside, count = None, 0
    for e in execution["events"]:
        inside = e.get("state", inside)
        count += e["event"] == "TaskScheduled" and inside == state
    return count


def build():
    double, bad, outage, short, pause, redrive = map(read, ("duplicate", "bad_message", "bedrock_outage", "short_outage", "approval", "redrive_rule"))
    failed, replay = outage["executions"]
    result = {
        "duplicate": {"deliveries": len(double["deliveries"]), "results": [d["result"] for d in double["deliveries"]], "records": double["records"],
                      "executions": len(double["executions"]), "model_calls": double["model_calls"]},
        "bad_message": {"failed_deliveries": sum(d["result"] == "failed" for d in bad["deliveries"]), "in_dead_letter_queue": len(bad["dead_letter_queue"]),
                        "error": bad["dead_letter_queue"][0]["error"]},
        "bedrock_outage": {"extraction_tries": tries(failed, "Extract"), "model_calls": outage["model_calls_during_outage"],
                           "record_during_outage": outage["record_during_outage"]["state"], "briefing_during_outage": outage["briefing_during_outage"]["level"],
                           "error_in_dead_letter_queue": outage["dead_letter_queue"][0]["error"], "replay_status": replay["status"],
                           "record_after_replay": outage["record_after_replay"]["state"], "briefing_after_replay": outage["briefing_after_replay"]["level"]},
        "short_outage": {"model_calls": short["model_calls"], "record": short["record"]["state"], "attempt": short["record"]["attempt"]},
        "approval": {"briefing_during_pause": pause["briefing_during_pause"]["level"], "reasons": pause["briefing_during_pause"]["reasons"],
                     "decided_by": pause["record"]["decided_by"], "status": pause["executions"][0]["status"]},
        "redrive_rule": {"failed_deliveries": len(redrive["deliveries"]), "error_text_in_dead_letter_queue": redrive["dead_letter_queue"][0]["error"]},
    }
    passed = (result["duplicate"]["records"] == result["duplicate"]["executions"] == 1 and result["bad_message"]["failed_deliveries"] == 4
              and result["bad_message"]["in_dead_letter_queue"] == 1 and result["bedrock_outage"]["extraction_tries"] == 4
              and result["bedrock_outage"]["briefing_during_outage"] == "undecided" and result["bedrock_outage"]["record_after_replay"] == "decided")
    return {"gate": 4, "passed": passed, "where": "LocalStack 4.7.0 on one computer. Nothing ran in AWS.", "model": "A local program with prepared answers",
            "aws_resources_created": 0, **result}


if __name__ == "__main__":
    report = build()
    (ROOT / "reports" / "gate4.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=1))
