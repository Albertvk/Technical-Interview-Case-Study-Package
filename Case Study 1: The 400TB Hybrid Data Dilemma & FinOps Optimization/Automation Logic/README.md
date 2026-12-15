# Automation Logic

## SnapMirror cutover pre-check (300 volumes)

A local Linux VM runs a read-only pre-flight across the expected 300 volumes and emits one evidence-backed Red/Amber/Green result per volume plus a single Go/No-Go decision. It does not start or approve the cutover.

> **API boundary:** Boto3 can discover FSx for ONTAP resources and retrieve AWS Secrets Manager credentials, but it does not expose all native SnapMirror relationship health and transfer fields. Use Boto3 for AWS inventory/identity/secrets and the ONTAP REST API (or an equivalent supported ONTAP client) for each relationship's state, lag, and last transfer details. Confirm endpoint paths and response fields against the deployed ONTAP release. If the API cannot prove a required value, report the check as failed; never infer success.

### Schedule

Run the same pre-check in both modes:

1. **Daily health watch:** every day at 01:00 UTC from the Linux VM.
2. **Cutover gate:** once per planned cutover, start a fresh run 60 minutes before the scheduled cutover. Pass the cutover ID and planned start time into the run and attach the resulting report to that cutover record.

Example daily cron entry (set `CRON_TZ` explicitly so the VM's local timezone cannot shift the run):

```cron
CRON_TZ=UTC
0 1 * * * /opt/snapmirror-precheck/run_precheck.sh --trigger daily
```

Configure the cutover scheduler/orchestrator to invoke `/opt/snapmirror-precheck/run_precheck.sh --trigger cutover --cutover-id <id> --cutover-time <UTC-ISO-8601>` at `cutover-time - 60 minutes`. Keep this as an explicit cutover-scheduler integration; the daily cron does not replace or satisfy the cutover-specific run. A **Go** from the daily run is informational only. The cutover must be held unless its own associated pre-check completes with all 300 volumes Green; a failed, incomplete, stale, or missing cutover run is **No-Go**. Neither schedule starts or approves the cutover.

### Inputs and policy

- An expected-volume manifest of exactly 300 entries, mapping each AWS/ONTAP volume to its SVM endpoint and SnapMirror relationship identifier. Optionally cross-check it against Boto3 FSx inventory before probing.
- Read-only AWS credentials (prefer the VM's instance role), and ONTAP API credentials retrieved securely from Secrets Manager. Verify TLS certificates; do not log credentials.
- Tunable lag thresholds. Example defaults below are placeholders and must be approved against the workload RPO/cutover plan: `GREEN_LAG_MAX = 300s`, `AMBER_LAG_MAX = 900s`. Values above the amber limit are Red.
- A bounded worker pool (for example 32 workers, tuned to ONTAP/API limits). All 300 checks are submitted concurrently; a bounded pool avoids flooding the storage endpoints. Set per-request timeouts and limited exponential-backoff retries for transient errors/throttling.
- Run metadata: `trigger` (`daily` or `cutover`), run timestamp, and for cutover runs the cutover ID and planned UTC start time. Include these in the JSON/CSV report so a daily result cannot be mistaken for cutover evidence.

### Flowchart

```mermaid
flowchart TD
  A[Schedule trigger] --> B{Daily 01:00 UTC or cutover minus 60m?}
  B --> C[Start pre-flight with trigger metadata]
  C --> D[Load 300 expected volume relationships]
  D --> E[Validate count and AWS inventory]
  E -->|Invalid or not exactly 300| X[No-Go: inventory incomplete]
  E -->|Valid| F[Submit all checks to bounded thread pool]
  F --> G[Per volume: read SnapMirror relationship via ONTAP API]
  G --> H[Normalize state, lag seconds, last transfer end/error]
  H --> I{All required evidence available?}
  I -->|No| R[RED: check error or unknown]
  I -->|Yes| J{Healthy and Snapmirrored; last transfer succeeded?}
  J -->|No| R
  J -->|Yes| K{Lag <= green threshold?}
  K -->|Yes| GR[GREEN]
  K -->|No| L{Lag <= amber threshold?}
  L -->|Yes| AM[AMBER]
  L -->|No| R
  R --> M[Collect all 300 results]
  GR --> M
  AM --> M
  M --> N[Write timestamped JSON and CSV with trigger metadata]
  N --> O{Cutover run, complete 300 results, all GREEN?}
  O -->|Yes| GO[GO for pre-check only]
  O -->|No| NG[NO-GO; hold cutover or resolve findings]
```

### Pseudocode

```python
EXPECTED_COUNT = 300
GREEN_LAG_MAX = 300       # example only; align with approved RPO
AMBER_LAG_MAX = 900       # example only; above this is RED
MAX_WORKERS = 32          # tune to ONTAP/API capacity

# Scheduler invokes this entry point daily or for a specific planned cutover.
args = parse_args()
run_metadata = {
    "trigger": args.trigger,  # "daily" or "cutover"
    "run_timestamp_utc": utc_now(),
    "cutover_id": args.cutover_id if args.trigger == "cutover" else None,
    "planned_cutover_time_utc": args.cutover_time if args.trigger == "cutover" else None,
}
if args.trigger == "cutover" and not (args.cutover_id and args.cutover_time):
    write_report(decision="NO-GO", metadata=run_metadata,
                 reason="cutover run missing cutover ID or planned time")
    exit(1)

manifest = load_expected_relationship_manifest()
if len(manifest) != EXPECTED_COUNT or has_duplicate_volume_ids(manifest):
    write_report(decision="NO-GO", metadata=run_metadata,
                 reason="invalid expected inventory")
    exit(1)

aws = boto3.client("fsx", region_name=REGION)  # and Secrets Manager as needed
verify_expected_volumes_against_fsx_inventory(aws, manifest)
ontap_credentials = read_read_only_secret_with_boto3(SECRET_ARN)
client = OntapRestClient(ontap_credentials, verify_tls=True, timeout=10)

# submit_check performs a bounded number of retries for transient errors only.
with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
    futures = {pool.submit(check_one, client, item): item for item in manifest}
    results = collect_one_result_per_input(futures, timeout=CHECK_DEADLINE)

# check_one(item):
#   relationship = client.get_snapmirror_relationship(item.svm, item.relationship_id)
#   state = relationship.state
#   healthy = relationship.healthy
#   lag_seconds = parse_duration(relationship.lag_time)
#   last_end = relationship.last_transfer_end_time
#   last_error = relationship.last_transfer_error
#   transfer_succeeded = (last_end is present and last_error is empty)
#   If any required field is missing, the request fails, or the check times out:
#       return RED with reason and available evidence (do not return success-shaped defaults).
#   If state != "snapmirrored" or not healthy or not transfer_succeeded:
#       return RED with observed state/error.
#   If lag_seconds <= GREEN_LAG_MAX: return GREEN.
#   If lag_seconds <= AMBER_LAG_MAX: return AMBER.
#   Otherwise: return RED.
#   Include volume/relationship IDs, observed values, check timestamp, and reason.

complete = len(results) == EXPECTED_COUNT and all_results_mapped_to_manifest(results)
all_green = complete and all(result.status == "GREEN" for result in results)
# Daily runs report health but never authorize a cutover. A GO is informational
# unless it belongs to the planned cutover and is attached to that cutover record.
decision = "GO" if all_green else "NO-GO"
write_timestamped_json_and_csv(results, metadata=run_metadata, decision=decision)
exit(0 if all_green else 1)
```

`last_transfer_end_time` plus an empty `last_transfer_error` is the proposed evidence for the latest successful transfer only when those fields are supported and semantically reliable on the target ONTAP version. If the requirement specifically means a named snapshot was transferred, extend the adapter to verify that snapshot/transfer identifier; otherwise classify the evidence as unknown (Red). Preserve per-volume failure reasons in the report. A No-Go must block the cutover until findings are resolved and the full check is rerun.
