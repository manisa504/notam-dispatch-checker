"""A stand-in for the Bedrock Converse API. It gives the prepared answers of tests/fixtures/workflow_notices.json.

POST /outage {"calls": 3} makes the next 3 calls fail with the error of a Bedrock outage. -1 fails every call until it is set to 0.
GET /calls returns how often each notice text was asked.
"""
import json
import sys
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock

ANSWERS = {c["notice"]["text"]: c["answer"] for c in json.load(open(sys.argv[1]))["cases"].values()}
STATE, CALLS, LOCK = {"calls": 0}, Counter(), Lock()


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body, error=None):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        if error:
            self.send_header("x-amzn-ErrorType", error)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.reply(200, CALLS)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/outage":
            STATE["calls"] = body["calls"]
            return self.reply(200, STATE)
        text = body["messages"][0]["content"][0]["text"].split(" | ", 1)[1]
        with LOCK:
            CALLS[text] += 1
            down = STATE["calls"] != 0
            STATE["calls"] -= STATE["calls"] > 0
        if down:
            return self.reply(503, {"message": "Simulated Bedrock outage"}, "ServiceUnavailableException")
        if text not in ANSWERS:
            return self.reply(400, {"message": "No prepared answer for this text"}, "ValidationException")
        self.reply(200, {
            "output": {"message": {"role": "assistant", "content": [{"toolUse": {"toolUseId": "local", "name": "record_items", "input": ANSWERS[text]}}]}},
            "stopReason": "tool_use", "usage": {"inputTokens": 0, "outputTokens": 0, "totalTokens": 0}, "metrics": {"latencyMs": 0}})

    def log_message(self, *_):
        pass


ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
