"""The AWS stack of Gate 5. specs/deployment.md explains the choices."""
import sys
from pathlib import Path

from aws_cdk import CfnCondition, CfnOutput, CfnParameter, Duration, Fn, RemovalPolicy, Stack, Tags
from aws_cdk import aws_apigatewayv2 as apigw
from aws_cdk import aws_apigatewayv2_authorizers as authorizers
from aws_cdk import aws_apigatewayv2_integrations as integrations
from aws_cdk import aws_cloudwatch as cloudwatch
from aws_cdk import aws_cloudwatch_actions as actions
from aws_cdk import aws_cognito as cognito
from aws_cdk import aws_dynamodb as dynamodb
from aws_cdk import aws_events as events
from aws_cdk import aws_events_targets as targets
from aws_cdk import aws_iam as iam
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_lambda_event_sources as sources
from aws_cdk import aws_logs as logs
from aws_cdk import aws_s3 as s3
from aws_cdk import aws_sns as sns
from aws_cdk import aws_sqs as sqs
from aws_cdk import aws_stepfunctions as sfn

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from notam_checker import bedrock, workflow  # noqa: E402

REGION = "us-east-2"
MAX_RECEIVES = 4  # one attempt and three retries, FR 05
CONCURRENCY = 2  # for each function
MAX_MODEL_CALLS = 60  # for each named run
KEEP_LOGS = logs.RetentionDays.THREE_DAYS
MODEL = bedrock.MODELS[workflow.MODEL]["id"]
# The Bedrock profile sends a call to one of these regions. AWS decides which one.
MODEL_REGIONS = ("us-east-1", "us-east-2", "us-west-2")


class NotamStack(Stack):
    def __init__(self, scope, name, *, code, run_name="live-check-1", **options):
        super().__init__(scope, name, **options)
        Tags.of(self).add("project", "notam-dispatch-checker")
        self.code, self.functions = lambda_.Code.from_asset(str(code)), {}

        bucket = s3.Bucket(self, "Notices", block_public_access=s3.BlockPublicAccess.BLOCK_ALL, encryption=s3.BucketEncryption.S3_MANAGED,
                           enforce_ssl=True, object_ownership=s3.ObjectOwnership.BUCKET_OWNER_ENFORCED, removal_policy=RemovalPolicy.DESTROY,
                           lifecycle_rules=[s3.LifecycleRule(expiration=Duration.days(7), abort_incomplete_multipart_upload_after=Duration.days(1))])
        # The L2 option adds a helper function with wide rights, so the property is set directly.
        bucket.node.default_child.notification_configuration = s3.CfnBucket.NotificationConfigurationProperty(
            event_bridge_configuration=s3.CfnBucket.EventBridgeConfigurationProperty(event_bridge_enabled=True))
        notices, limits = self.table("NoticeTable"), self.table("LimitTable")
        dead = sqs.Queue(self, "DeadLetters", retention_period=Duration.days(14), enforce_ssl=True, removal_policy=RemovalPolicy.DESTROY)
        queue = sqs.Queue(self, "Intake", visibility_timeout=Duration.seconds(90), retention_period=Duration.days(4), enforce_ssl=True,
                          removal_policy=RemovalPolicy.DESTROY, dead_letter_queue=sqs.DeadLetterQueue(queue=dead, max_receive_count=MAX_RECEIVES))
        events.Rule(self, "NewNotice", event_pattern=events.EventPattern(
            source=["aws.s3"], detail_type=["Object Created"],
            detail={"bucket": {"name": [bucket.bucket_name]}, "object": {"key": [{"prefix": "notices/"}]}}),
            targets=[targets.SqsQueue(queue, dead_letter_queue=dead)])

        store = {"TABLE": notices.table_name}
        count = {"LIMITS_TABLE": limits.table_name, "RUN_NAME": run_name, "MAX_MODEL_CALLS": str(MAX_MODEL_CALLS)}
        parking = {"DEAD_LETTER_URL": dead.queue_url}
        extract = self.function("extract", "workflow.extract", {**store, **count}, seconds=60)
        check = self.function("check", "workflow.check", store, seconds=30)
        hold = self.function("hold", "workflow.hold", store)
        save = self.function("save", "workflow.save", store)
        fail = self.function("fail", "workflow.fail", {**store, **parking})
        for step, rights in ((extract, ["GetItem"]), (check, ["GetItem"]), (hold, ["UpdateItem"]), (save, ["UpdateItem"]), (fail, ["GetItem", "UpdateItem"])):
            self.allow(step, notices.table_arn, *(f"dynamodb:{r}" for r in rights))
        self.allow(extract, limits.table_arn, "dynamodb:UpdateItem")
        profile = f"arn:aws:bedrock:{REGION}:{self.account}:inference-profile/{MODEL}"
        self.allow(extract, profile, "bedrock:InvokeModel")
        extract.add_to_role_policy(iam.PolicyStatement(
            actions=["bedrock:InvokeModel"], conditions={"StringEquals": {"bedrock:InferenceProfileArn": profile}},
            resources=[f"arn:aws:bedrock:{r}::foundation-model/{MODEL.removeprefix('us.')}" for r in MODEL_REGIONS]))
        self.allow(fail, dead.queue_arn, "sqs:SendMessage")

        steps = {"extract": extract, "check": check, "hold": hold, "save": save, "fail": fail}
        machine_role = iam.Role(self, "MachineRole", assumed_by=iam.ServicePrincipal(
            "states.amazonaws.com", conditions={"StringEquals": {"aws:SourceAccount": self.account}}))
        machine_role.add_to_policy(iam.PolicyStatement(actions=["lambda:InvokeFunction"], resources=[f.function_arn for f in steps.values()]))
        machine = sfn.StateMachine(self, "Machine", role=machine_role, removal_policy=RemovalPolicy.DESTROY, definition_body=sfn.DefinitionBody.from_string(
            workflow.definition({"retry_seconds": 5, "wait_seconds": 30 * 24 * 3600, **{n: f.function_arn for n, f in steps.items()}})))
        machine.node.add_dependency(machine_role)

        intake = self.function("intake", "workflow.intake", {**store, **parking, "BUCKET": bucket.bucket_name, "STATE_MACHINE": machine.state_machine_arn,
                                                             "MAX_RECEIVES": str(MAX_RECEIVES)}, seconds=15)
        self.allow(intake, notices.table_arn, "dynamodb:PutItem", "dynamodb:GetItem", "dynamodb:UpdateItem")
        self.allow(intake, bucket.arn_for_objects("notices/*"), "s3:GetObject")
        self.allow(intake, machine.state_machine_arn, "states:StartExecution")
        self.allow(intake, dead.queue_arn, "sqs:SendMessage")
        intake.add_event_source(sources.SqsEventSource(queue, batch_size=1, max_concurrency=CONCURRENCY, report_batch_item_failures=True))

        briefing = self.function("briefing", "api.briefing", store, seconds=15)
        decide = self.function("decide", "api.decide", store, seconds=15)
        operations = self.function("operations", "api.operations", {**store, **parking, **count}, seconds=25)
        self.allow(briefing, notices.table_arn, "dynamodb:Scan")
        self.allow(decide, notices.table_arn, "dynamodb:GetItem")
        self.allow(decide, machine.state_machine_arn, "states:SendTaskSuccess")
        self.allow(operations, notices.table_arn, "dynamodb:Scan")
        self.allow(operations, limits.table_arn, "dynamodb:GetItem")
        self.allow(operations, dead.queue_arn, "sqs:GetQueueAttributes", "sqs:ReceiveMessage")

        pool = cognito.UserPool(self, "Dispatchers", self_sign_up_enabled=False, sign_in_aliases=cognito.SignInAliases(username=True),
                                feature_plan=cognito.FeaturePlan.LITE, account_recovery=cognito.AccountRecovery.NONE, removal_policy=RemovalPolicy.DESTROY,
                                password_policy=cognito.PasswordPolicy(min_length=14, temp_password_validity=Duration.days(1)))
        client = pool.add_client("Client", auth_flows=cognito.AuthFlow(admin_user_password=True, user_srp=True), disable_o_auth=True,
                                 prevent_user_existence_errors=True, access_token_validity=Duration.minutes(60), id_token_validity=Duration.minutes(60),
                                 refresh_token_validity=Duration.days(1))
        api = apigw.HttpApi(self, "Api", create_default_stage=False, default_authorizer=authorizers.HttpUserPoolAuthorizer(
            "SignIn", pool, user_pool_clients=[client]))
        for path, method, function in (("/briefing", "POST", briefing), ("/decisions", "POST", decide), ("/operations", "GET", operations)):
            api.add_routes(path=path, methods=[apigw.HttpMethod[method]], integration=integrations.HttpLambdaIntegration(f"To{path[1:]}", function))
        stage = api.add_stage("Stage", stage_name="$default", auto_deploy=True, throttle=apigw.ThrottleSettings(rate_limit=5, burst_limit=10))

        email = CfnParameter(self, "AlertEmail", default="", no_echo=True, description="Address for the alarm. It is given at deployment and never stored in the repository.")
        topic = sns.Topic(self, "Alerts")
        topic.add_to_resource_policy(iam.PolicyStatement(
            principals=[iam.ServicePrincipal("cloudwatch.amazonaws.com")], actions=["sns:Publish"], resources=[topic.topic_arn],
            conditions={"StringEquals": {"aws:SourceAccount": self.account}}))
        subscription = sns.CfnSubscription(self, "AlertSubscription", topic_arn=topic.topic_arn, protocol="email", endpoint=email.value_as_string)
        subscription.cfn_options.condition = CfnCondition(self, "HasEmail", expression=Fn.condition_not(Fn.condition_equals(email.value_as_string, "")))
        alarm = cloudwatch.Alarm(self, "DeadLetterAlarm", metric=dead.metric_approximate_number_of_messages_visible(period=Duration.minutes(1), statistic="Maximum"),
                                 threshold=1, evaluation_periods=1, comparison_operator=cloudwatch.ComparisonOperator.GREATER_THAN_OR_EQUAL_TO_THRESHOLD,
                                 treat_missing_data=cloudwatch.TreatMissingData.NOT_BREACHING,
                                 alarm_description="A notice could not be handled. No briefing shows a bad message. Open the operations view.")
        alarm.add_alarm_action(actions.SnsAction(topic))

        for name, value in {"ApiUrl": stage.url, "BucketName": bucket.bucket_name, "PoolId": pool.user_pool_id, "ClientId": client.user_pool_client_id,
                            "MachineArn": machine.state_machine_arn, "IntakeQueueArn": queue.queue_arn, "DeadLetterArn": dead.queue_arn,
                            "AlarmName": alarm.alarm_name}.items():
            CfnOutput(self, name, value=value)

    def table(self, name):
        return dynamodb.Table(self, name, partition_key=dynamodb.Attribute(name="id", type=dynamodb.AttributeType.STRING),
                              billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST, max_read_request_units=50, max_write_request_units=25,
                              removal_policy=RemovalPolicy.DESTROY)

    def function(self, name, handler, environment, seconds=10):
        """One function with its own role and its own log group. The role may write only to that group."""
        title = name.capitalize()
        group = logs.LogGroup(self, f"{title}Logs", retention=KEEP_LOGS, removal_policy=RemovalPolicy.DESTROY)
        role = iam.Role(self, f"{title}Role", assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"))
        self.functions[name] = lambda_.Function(
            self, f"{title}Function", runtime=lambda_.Runtime.PYTHON_3_12, architecture=lambda_.Architecture.ARM_64, code=self.code,
            handler=f"src.notam_checker.{handler}", role=role, log_group=group, environment=environment, timeout=Duration.seconds(seconds),
            memory_size=512, reserved_concurrent_executions=CONCURRENCY, retry_attempts=0)
        self.allow(self.functions[name], group.log_group_arn, "logs:CreateLogStream", "logs:PutLogEvents")
        return self.functions[name]

    @staticmethod
    def allow(function, resource, *names):
        function.add_to_role_policy(iam.PolicyStatement(actions=list(names), resources=[resource]))
