#!/bin/bash
# Remove every AWS resource of the project, except the free budget alert.
# infra/teardown.sh           removes the stack and checks that nothing is left
# infra/teardown.sh --check   changes nothing and lists what exists
set -euo pipefail
export AWS_PROFILE="${AWS_PROFILE:-default}" AWS_REGION=us-east-2 AWS_PAGER=""
STACK=NotamDispatchChecker
cd "$(dirname "$0")/cdk"

account=$(aws sts get-caller-identity --query Account --output text)
echo "Account ********${account: -4}, profile $AWS_PROFILE, region $AWS_REGION"

exists() { aws cloudformation describe-stacks --stack-name "$STACK" >/dev/null 2>&1; }
output() { aws cloudformation describe-stacks --stack-name "$STACK" --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text; }
left() { aws resourcegroupstaggingapi get-resources --tag-filters Key=project,Values=notam-dispatch-checker --query 'ResourceTagMappingList[].ResourceARN' --output text | sed "s/$account/ACCOUNT/g"; }

if [ "${1:-}" = "--check" ]; then
  if exists; then echo "The stack exists."; else echo "The stack does not exist."; fi
  echo "Tagged resources: $(left)"
  exit 0
fi

if exists; then
  machine=$(output MachineArn)
  # A paused workflow could hold up the removal, so every running execution stops first.
  for run in $(aws stepfunctions list-executions --state-machine-arn "$machine" --status-filter RUNNING --query 'executions[].executionArn' --output text); do
    aws stepfunctions stop-execution --execution-arn "$run" --cause "teardown" >/dev/null
  done
  # S3 refuses to remove a bucket that holds files.
  aws s3 rm "s3://$(output BucketName)" --recursive --only-show-errors
  npx --yes aws-cdk@2.1152.0 destroy "$STACK" --force
fi

if exists; then echo "The stack still exists. Read its events in CloudFormation."; exit 1; fi
echo "The stack is gone. Tagged resources that AWS still lists: $(left)"
echo "AWS can list removed resources for a short time. Run this script again with --check later."
