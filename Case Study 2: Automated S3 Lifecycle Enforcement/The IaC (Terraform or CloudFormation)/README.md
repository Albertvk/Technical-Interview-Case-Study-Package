# Automated S3 Lifecycle Enforcement — Terraform

This module deploys the case study's nightly S3 audit as an AWS Lambda function, invoked by EventBridge Scheduler. It packages the existing [`main.py`](../The%20Script/main.py) directly, so the infrastructure and handler stay aligned.

## What it creates

- An EventBridge Scheduler schedule for `cron(0 2 * * ? *)` in `America/New_York`. The named timezone handles daylight-saving changes without a fixed UTC offset.
- A Python 3.12 Lambda with a 15-minute maximum timeout and a managed CloudWatch log group (30-day retention by default).
- A dedicated Lambda execution role and inline policy. It can list account buckets, inspect tags/lifecycle configurations, apply lifecycle configurations only to buckets owned by this account, read S3 size metrics, and write to this function's log group.
- A separate Scheduler role that can invoke only this Lambda. Its trust policy is limited to this account and schedule group.

The `cloudwatch:GetMetricStatistics` permission uses `Resource = "*"` because CloudWatch does not support resource-level permissions for this API. `s3:ListAllMyBuckets` also requires `Resource = "*"`; bucket operations are constrained by `s3:ResourceAccount`.

## Deploy

Run Terraform from this directory. Configure AWS credentials and the provider region through the usual AWS environment or shared configuration, then:

```sh
terraform init
terraform fmt -check
terraform validate
terraform plan -out=tfplan
terraform apply tfplan
```

Copy `terraform.tfvars.example` to `terraform.tfvars` to customize names or settings. The `.gitignore` excludes local state, variables, and the generated Lambda archive. Review the plan before applying: `dry_run` defaults to `false` and the scheduled handler will remediate qualifying buckets.

For an offline handler test, set `dry_run = true` and invoke the Lambda with an `audit_snapshot` event as documented in the script. In that mode the handler makes no AWS API calls; it does not perform a live read-only audit.

## Scope and operational note

This sample targets one AWS account. S3 bucket inventory is account-wide, but CloudWatch S3 storage metrics are regional. For buckets in regions other than the Lambda's configured region, extend the handler to determine each bucket's region and query CloudWatch in that region before using this as an all-region enforcement job. The Lambda timeout is configurable up to 900 seconds; use the case study's fan-out design if the inventory exceeds that runtime.
