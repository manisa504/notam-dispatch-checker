"""Create the monthly budget alert. This is the first AWS resource of the project.

NOTAM_BUDGET_EMAIL=... AWS_PROFILE=default python infra/budget.py create
python infra/budget.py show

The address comes from the environment and is never written to a file.
"""
import os
import re
import sys

import boto3

NAME, LIMIT = "notam-dispatch-checker-monthly", "25"
ALERTS = [("ACTUAL", 50), ("ACTUAL", 80), ("ACTUAL", 100), ("FORECASTED", 100)]


def request(account, email):
    if not re.fullmatch(r"[^@\s\[\]]+@[^@\s\[\]]+\.[^@\s\[\]]+", email or ""):
        raise SystemExit("Set NOTAM_BUDGET_EMAIL to a real address. Nothing was created.")
    return {
        "AccountId": account,
        # Credits and refunds are left out. Otherwise a credit would hide the spending and no alert would arrive.
        "Budget": {"BudgetName": NAME, "BudgetType": "COST", "TimeUnit": "MONTHLY", "BudgetLimit": {"Amount": LIMIT, "Unit": "USD"},
                   "CostTypes": {"IncludeCredit": False, "IncludeRefund": False}},
        "NotificationsWithSubscribers": [
            {"Notification": {"NotificationType": kind, "ComparisonOperator": "GREATER_THAN", "Threshold": share, "ThresholdType": "PERCENTAGE"},
             "Subscribers": [{"SubscriptionType": "EMAIL", "Address": email}]} for kind, share in ALERTS]}


def main(command):
    session = boto3.Session()
    account = session.client("sts").get_caller_identity()["Account"]
    print(f"Account ********{account[-4:]}, profile {session.profile_name}")
    api = session.client("budgets", region_name="us-east-1")  # AWS Budgets is a global service with this one address.
    if command == "create":
        api.create_budget(**request(account, os.environ.get("NOTAM_BUDGET_EMAIL")))
    budget = api.describe_budget(AccountId=account, BudgetName=NAME)["Budget"]
    print(budget["BudgetName"], budget["BudgetLimit"]["Amount"], budget["BudgetLimit"]["Unit"], budget["TimeUnit"])
    for n in api.describe_notifications_for_budget(AccountId=account, BudgetName=NAME)["Notifications"]:
        print(n["NotificationType"], n["Threshold"], "percent")


if __name__ == "__main__":
    main(sys.argv[1])
