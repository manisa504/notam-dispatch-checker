"""The CDK app. The account comes from the active profile and never stands in the repository."""
import os
import sys
from pathlib import Path

import aws_cdk as cdk

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]
import package  # noqa: E402
from notam_stack import REGION, NotamStack  # noqa: E402

app = cdk.App()
code = package.build(package.ROOT / "infra" / "cdk" / "cdk.out" / "package", package.reference())
NotamStack(app, "NotamDispatchChecker", code=code, run_name=app.node.try_get_context("run") or "live-check-1",
           env=cdk.Environment(account=os.environ.get("CDK_DEFAULT_ACCOUNT"), region=REGION))
app.synth()
