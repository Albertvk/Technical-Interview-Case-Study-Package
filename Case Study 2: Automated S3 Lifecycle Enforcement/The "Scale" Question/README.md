# The "Scale" Question: Parallel Fan-Out Design

## Interview-ready answer

I would split the current all-buckets Lambda into a short-lived **producer** and many independent **bucket workers**, with Amazon SQS as the buffer between them. The producer only discovers buckets and enqueues work; workers process buckets concurrently. That removes the serial per-bucket lifecycle, CloudWatch, and tagging calls from one 15-minute invocation, while bounded concurrency protects AWS APIs from a traffic spike.

```mermaid
flowchart LR
    S[EventBridge Scheduler\n2:00 AM America/New_York] --> P[Producer Lambda\nPaginate ListBuckets]
    P -->|bucket task messages| Q[(SQS Standard queue)]
    Q --> W[Worker Lambda\n1 bucket per message]
    W --> S3[S3 lifecycle, tags, location]
    W --> CW[CloudWatch BucketSizeBytes\n(bucket's Region)]
    Q -->|retries exhausted| DQ[(Dead-letter queue)]
    P --> O[CloudWatch Logs and metrics]
    W --> O
    DQ --> O
```

## End-to-end flow

1. **Start a run.** EventBridge Scheduler invokes the producer nightly at `cron(0 2 * * ? *)` with timezone `America/New_York`, preserving the existing daylight-saving behavior. The producer assigns a `run_id` and paginates `ListBuckets`; it does not inspect or remediate buckets itself.
2. **Fan out work.** For every bucket, the producer sends a small SQS message such as `{"run_id":"2026-12-15T07:00:00Z-abc123","bucket_name":"example-bucket"}`. Use `SendMessageBatch` (up to 10 messages per API call), check each entry's result, and retry any failed entries. The producer exits after discovery and enqueueing.
3. **Process independently.** An SQS event source mapping invokes the worker with a bounded batch size and reserved concurrency. Each message represents one bucket. The worker applies the existing decision order: skip an active lifecycle policy; read the latest daily `BucketSizeBytes` datapoint and warn/skip if absent; skip buckets at or below 100 GiB; check `lifecycle-exempt: true`; then add the 30-day Standard-IA and 180-day Glacier Flexible Retrieval transitions. A worker handles one bucket at a time, so one slow or failing bucket does not block the rest.
4. **Recover failures.** SQS provides at-least-once delivery. Configure a visibility timeout longer than the worker's Lambda timeout, retry transient throttling/service errors with backoff, and route messages that exceed `maxReceiveCount` to a DLQ. Enable partial batch responses so successful messages are acknowledged even when another message in the same Lambda batch fails. Alert on DLQ depth and oldest-message age; replay corrected DLQ messages after investigation.
5. **Observe completion.** Log `run_id`, bucket name, outcome, and timestamps using the existing US/Eastern formatter. Track discovered, enqueued, processed, skipped, remediated, and failed counts. SQS queue metrics are useful operational signals but approximate; if an exact per-run completion record is required, store expected and completed counts in DynamoDB keyed by `run_id` and mark the run complete when they match.

## Scaling and reliability choices

- **Bound concurrency, don't maximize it blindly.** Set worker reserved concurrency and the SQS event-source maximum concurrency based on S3/CloudWatch quotas and observed throttling. Start conservatively, then tune using queue age, Lambda duration/throttles, and API error rates. Use the existing Botocore standard retry configuration for transient AWS errors.
- **Keep retries meaningful.** The current `_audit_bucket` logs `ClientError` and returns, which looks like success to an SQS event source mapping. In the queue worker, re-raise retryable errors (or return them as failed message IDs with partial batch responses) so SQS retries them. Continue treating expected conditions such as `NoSuchLifecycleConfiguration`, `NoSuchTagSet`, and a missing daily metric as normal control flow, not failures.
- **Make processing idempotent.** Re-delivery is normal. Recheck lifecycle state before writing, use a predictable managed rule ID, and preserve unrelated existing rules. A retry after a successful `PutBucketLifecycleConfiguration` should safely observe the active rule and become a no-op.
- **Keep the producer lightweight.** Batch queue sends and avoid per-bucket audit work in the producer. If discovery/enqueueing itself approaches the Lambda limit at a very large account size, page discovery into resumable producer invocations (persisting the continuation token) or orchestrate those pages with Step Functions. Do not send the entire bucket inventory in one Step Functions state payload; it is subject to payload-size limits.
- **Handle regions explicitly.** The current script queries `BucketSizeBytes` in the Lambda's configured region, while S3 storage metrics are regional. For an all-region audit, include or resolve each bucket's Region and query CloudWatch there; add `s3:GetBucketLocation` to the required worker permissions if workers resolve it.
- **Preserve dry-run safety.** The current script's `DRY_RUN=true` path consumes an offline `audit_snapshot` and makes no AWS calls. Keep that mode for offline testing. If operators also need a live read-only dry run, add it as an explicit worker mode: allow the reads, log the proposed lifecycle configuration, and never call `PutBucketLifecycleConfiguration`.

## IAM and infrastructure changes

Keep the Scheduler role narrowly scoped to invoking the producer. Give the producer only the permissions it needs to list account buckets and send messages to the specific work queue (plus logging). Give the worker its own role for SQS receive/delete/visibility operations, the existing S3 lifecycle/tag permissions and CloudWatch metric read permission, and logging. Scope SQS permissions to the named queue and bucket permissions to account-owned buckets as in the existing Terraform sample. The DLQ and queue encryption/key permissions should also be scoped to the resources used.

Add an SQS standard queue, a DLQ and redrive policy, an event source mapping with partial batch failure reporting, and bounded worker concurrency to the Terraform module. The worker's timeout can be much shorter than 15 minutes because it handles one bucket; keep the producer timeout sized for pagination and queue sends. The existing single-Lambda schedule target becomes the producer, while the worker is invoked only by SQS.

## Trade-offs to call out

This design adds queue, DLQ, and worker-role resources, and remediation is eventually consistent rather than completing in one invocation. In exchange, work is buffered, scales horizontally, isolates bucket-level failures, and can be throttled independently of discovery. For a finite, centrally orchestrated run with built-in execution history, Step Functions `Map` is another option; use `Distributed Map` with an S3-backed manifest for very large inventories to avoid passing the whole bucket list through the 256-KiB state payload limit. For this case study, SQS is a straightforward fit because each bucket is an independent, retryable unit of work.
