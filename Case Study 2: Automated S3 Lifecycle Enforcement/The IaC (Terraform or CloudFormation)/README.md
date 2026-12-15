# The IaC (Terraform or CloudFormation)

This deliverable contains the infrastructure-as-code implementation for automated S3 lifecycle enforcement.

## Scope

The IaC should provision and govern S3 buckets with lifecycle rules that:

- Transition objects to the appropriate storage tier after an approved retention period.
- Expire current and noncurrent object versions according to the data-retention policy.
- Remove incomplete multipart uploads after a bounded period.
- Enable or validate server-side encryption and block public access.
- Tag managed resources for environment, owner, cost center, and retention policy.

## Implementation choice

Use one of the following implementations:

- **Terraform:** define reusable modules, variables, outputs, and environment-specific values.
- **CloudFormation:** define parameterized templates and a deployment stack with outputs and policy safeguards.

## Deployment artifacts

The completed implementation should include:

- Template or module source files.
- Example variables or stack parameters for development and production.
- A plan or change-set review step.
- Deployment and rollback instructions.
- Validation commands for lifecycle configuration, encryption, public-access blocking, and tags.

## Expected outputs

- Bucket ID or ARN.
- Applied lifecycle-rule configuration.
- Encryption and public-access status.
- Resource tags and policy metadata.
