"""Call a model on Amazon Bedrock and keep each answer on disk so that no call is paid for twice."""
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from . import prompt
from .dataset import ROOT

MAX_TOKENS = 4000
REPEAT_TEMPERATURE = 0.7
# US dollars for one million tokens, read from the AWS price list for us-east-2 on 2026-12-25.
MODELS = {
    "haiku-4.5": {"id": "us.anthropic.claude-haiku-4-5-20251001-v1:0", "input": 1.10, "output": 5.50},
    "nova-2-lite": {"id": "us.amazon.nova-2-lite-v1:0", "input": 0.33, "output": 2.75},
    "nova-micro": {"id": "us.amazon.nova-micro-v1:0", "input": 0.035, "output": 0.14},
}
CACHE = ROOT / "data" / "prepared" / "answers"
TOOL = {"name": "record_items", "description": "Record the structured items of the notice.",
        "inputSchema": {"json": prompt.SCHEMA}}


def client():
    session = boto3.Session(profile_name=os.getenv("AWS_PROFILE") or None)
    return session.client("bedrock-runtime", region_name=os.getenv("AWS_REGION", "us-east-2"),
                          config=Config(retries={"max_attempts": 12, "mode": "adaptive"}, read_timeout=120))


def ask(api, notice, model, temperature=0.0):
    """Return one saved answer. A failed answer keeps its error, so it is never mistaken for an empty notice."""
    saved = {"key": notice.key, "model": MODELS[model]["id"], "prompt": prompt.VERSION, "answer": None, "error": None}
    started = time.perf_counter()
    try:
        response = api.converse(
            modelId=MODELS[model]["id"],
            system=[{"text": prompt.SYSTEM}],
            messages=[{"role": "user", "content": [{"text": prompt.user_text(notice)}]}],
            inferenceConfig={"maxTokens": MAX_TOKENS, "temperature": temperature},
            toolConfig={"tools": [{"toolSpec": TOOL}], "toolChoice": {"tool": {"name": TOOL["name"]}}},
        )
        saved["usage"] = {"input": response["usage"]["inputTokens"], "output": response["usage"]["outputTokens"]}
        calls = [b["toolUse"]["input"] for b in response["output"]["message"]["content"] if "toolUse" in b]
        if response["stopReason"] == "max_tokens" or not calls:
            saved["error"] = f"stopped: {response['stopReason']}"
        else:
            saved["error"] = prompt.check(calls[0])
            saved["answer"] = None if saved["error"] else calls[0]
    except ClientError as error:
        # The model produced output that Bedrock could not parse. Every other API error stops the run.
        if error.response["Error"]["Code"] != "ModelErrorException":
            raise
        saved["error"] = "model error"
    saved["seconds"] = round(time.perf_counter() - started, 2)
    return saved


def run(notices, model, repeat=0, workers=2):
    """Repeat 0 uses temperature 0. Later repeats use REPEAT_TEMPERATURE so that doubt can show."""
    suffix = f"_repeat{repeat}" if repeat else ""
    path = CACHE / f"{model}_{prompt.VERSION}{suffix}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    done = {row["key"]: row for row in map(json.loads, path.read_text().splitlines())} if path.exists() else {}
    todo = [n for n in notices if n.key not in done]
    if todo:
        api, lock = client(), threading.Lock()

        def work(notice):
            row = ask(api, notice, model, REPEAT_TEMPERATURE if repeat else 0.0)
            with lock, path.open("a") as handle:
                handle.write(json.dumps(row) + "\n")
            return row

        with ThreadPoolExecutor(workers) as pool:
            done |= {row["key"]: row for row in pool.map(work, todo)}
    return {n.key: done[n.key] for n in notices}


def cost(rows, model):
    """US dollars from measured tokens and the price list."""
    used = [r["usage"] for r in rows if "usage" in r]
    return sum(u["input"] * MODELS[model]["input"] + u["output"] * MODELS[model]["output"] for u in used) / 1e6
