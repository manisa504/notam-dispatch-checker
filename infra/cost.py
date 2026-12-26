"""Expected cost of one test day, at list prices without the free tier. python infra/cost.py

The prices come from the AWS price list for us-east-2, read on 2026-12-25. The use is an assumption, except the tokens,
which are measured averages and maxima of 1,643 earlier answers of the same prompt.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from notam_checker.bedrock import MAX_TOKENS, MODELS  # noqa: E402

PRICE = {"lambda_request": 0.20e-6, "lambda_gb_second": 0.0000133334, "transition": 0.000025, "http_api": 1e-6, "db_read": 0.125e-6,
         "db_write": 0.625e-6, "sqs": 0.40e-6, "s3_put": 0.005e-3, "alarm_month": 0.10}
CALLS = 60  # the hard limit of one run
AVERAGE, LARGEST = (1834, 113), 2668


def model(tokens_in, tokens_out):
    m = MODELS["haiku-4.5"]
    return CALLS * (tokens_in * m["input"] + tokens_out * m["output"]) / 1e6


def day():
    other = {
        "Lambda, 1,000 calls of 5 seconds with 0.5 GB": 1000 * (PRICE["lambda_request"] + 5 * 0.5 * PRICE["lambda_gb_second"]),
        "Step Functions, 60 runs of 15 steps": 60 * 15 * PRICE["transition"],
        "API Gateway, 500 requests": 500 * PRICE["http_api"],
        "DynamoDB, 20,000 reads and 1,000 writes": 20_000 * PRICE["db_read"] + 1000 * PRICE["db_write"],
        "SQS, 50,000 requests, mostly polling while idle": 50_000 * PRICE["sqs"],
        "S3, 200 uploads": 200 * PRICE["s3_put"],
        "One CloudWatch alarm, one day of a month": PRICE["alarm_month"] / 30,
    }
    return {"bedrock_expected": round(model(*AVERAGE), 4), "bedrock_worst_case": round(model(LARGEST, MAX_TOKENS), 4),
            "other_services": {k: round(v, 4) for k, v in other.items()}, "other_total": round(sum(other.values()), 4),
            "expected_day": round(model(*AVERAGE) + sum(other.values()), 2), "worst_case_day": round(model(LARGEST, MAX_TOKENS) + sum(other.values()), 2),
            "idle_day": round(other["SQS, 50,000 requests, mostly polling while idle"] + PRICE["alarm_month"] / 30, 3)}


if __name__ == "__main__":
    print(json.dumps(day(), indent=1))
