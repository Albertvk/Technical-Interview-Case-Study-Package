# Case Study 2: Automated S3 Lifecycle Enforcement

- [The "Scale" Question](./The%20%22Scale%22%20Question/)
- [The IaC (Terraform or CloudFormation)](./The%20IaC%20%28Terraform%20or%20CloudFormation%29/)
- [The Script](./The%20Script/)

## 1. Executive Summary

Developers are provisioning S3 buckets and abandoning them without Lifecycle Policies — causing our AWS storage bill to climb unnecessarily. We need a self healing, serverless automation that audits our S3 environment and enforces cost-optimization standards within a single AWS account.

## 2. The Challenge

Design and write an AWS-native automation using Python (Boto3).

**Objective:**

Python (Boto3) or PowerShell (AWS Tools for PowerShell).

Build an event-driven automation that runs nightly to audit S3 buckets, identify large buckets missing lifecycle policies, and automatically apply a standard transition policy.

## 3. Architecture & Technical Requirements

### A. The Serverless Workflow

1. **Amazon EventBridge:** Schedule the workflow to trigger every night at 2:00 AM US/Eastern timezone. Account for Daylight Saving Time — do not use a hardcoded UTC offset.
2. **AWS Lambda (Python or PowerShell):** Executes the audit and remediation logic.
3. **CloudWatch Logs:** All outputs and remediation actions must be logged with timestamps in US/Eastern timezone.

### B. The Core Logic

Perform the following steps in order:

1. Iterate through all S3 buckets in the account.
2. If a bucket already has an active Lifecycle Policy, skip it.
3. Query CloudWatch Metrics (`BucketSizeBytes`) to check if bucket size exceeds 100GB.

   **Note:** `BucketSizeBytes` is a daily metric with up to 24-hour latency. If no data is returned for a bucket, log a warning and skip — do not fail.
4. If tagged `lifecycle-exempt: true`, skip and log as "Exempt — No Action Taken."
5. **Remediation:** If >100GB, no lifecycle policy, and not exempt — apply a two-tier policy:
   - Transition to S3 Standard-IA after 30 days
   - Transition to S3 Glacier Flexible Retrieval after 180 days

### C. Constraints & Engineering Standards

- **Pagination:** Handle thousands of buckets. API calls that cap at 1,000 items will fail the scale test.
- **Error Handling:** Robust handling for timeouts and rate limits (`botocore.exceptions.ClientError` in Python, or equivalent in PowerShell).
- **Safe Mode:** Support a `DRY_RUN` environment variable. When `'true'`, log what would have changed — make no actual API calls.
- **Least Privilege:** Provide the exact IAM Policy for this Lambda. Do not use `AmazonS3FullAccess`.

## 4. Deliverables — Case Study 2 (15-Minute Presentation)

Submit as part of your GitHub repository and walk through:

1. **The Script (`main.py` or `main.ps1`):** Pagination logic, CloudWatch metric queries, exemption tag handling, `DRY_RUN` mode, and timezone timestamp formatting.
2. **The IaC (Terraform or CloudFormation):** EventBridge cron expression, Lambda function, and strict IAM role and policy.
3. **The "Scale" Question:** How would you redesign this as a parallel, fan-out architecture if the Lambda hits its 15-minute timeout — rather than iterating serially?
