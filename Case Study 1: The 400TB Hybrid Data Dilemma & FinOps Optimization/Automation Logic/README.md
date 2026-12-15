# Automation Logic

## SnapMirror cutover pre-check (300 volumes)

A local Linux VM runs a read-only pre-flight across the expected 300 volumes and emits one evidence-backed Red/Amber/Green result per volume plus a single Go/No-Go decision. It does not start or approve the cutover.

> **API boundary:** Boto3 can discover FSx for ONTAP resources and retrieve AWS Secrets Manager credentials, but it does not expose all native SnapMirror relationship health and transfer fields. Use Boto3 for AWS inventory/identity/secrets and the ONTAP REST API (or an equivalent supported ONTAP client) for each relationship's state, lag, and last transfer details. Confirm endpoint paths and response fields against the deployed ONTAP release. If the API cannot prove a required value, report the check as failed; never infer success.

### Inputs and policy

- An expected-volume manifest of exactly 300 entries, mapping each AWS/ONTAP volume to its SVM endpoint and SnapMirror relationship identifier. Optionally cross-check it against Boto3 FSx inventory before probing.
- Read-only AWS credentials (prefer the VM's instance role), and ONTAP API credentials retrieved securely from Secrets Manager. Verify TLS certificates; do not log credentials.
- Tunable lag thresholds. Example defaults below are placeholders and must be approved against the workload RPO/cutover plan: `GREEN_LAG_MAX = 300s`, `AMBER_LAG_MAX = 900s`. Values above the amber limit are Red.
- A bounded worker pool (for example 32 workers, tuned to ONTAP/API limits). All 300 checks are submitted concurrently; a bounded pool avoids flooding the storage endpoints. Set per-request timeouts and limited exponential-backoff retries for transient errors/throttling.

### Flowchart

```mermaid
flowchart TD
  A[Start pre-flight] --> B[Load 300 expected volume relationships]
  B --> C[Validate count and AWS inventory]
  C -->|Invalid or not exactly 300| X[No-Go: inventory incomplete]
  C -->|Valid| D[Submit all checks to bounded thread pool]
  D --> E[Per volume: read SnapMirror relationship via ONTAP API]
  E --> F[Normalize state, lag seconds, last transfer end/error]
  F --> G{All required evidence available?}
  G -->|No| R[RED: check error or unknown]
  G -->|Yes| H{Healthy and Snapmirrored; last transfer succeeded?}
  H -->|No| R
  H -->|Yes| I{Lag <= green threshold?}
  I -->|Yes| GR[GREEN]
  I -->|No| J{Lag <= amber threshold?}
  J -->|Yes| AM[AMBER]
  J -->|No| R
  R --> K[Collect all 300 results]
  GR --> K
  AM --> K
  K --> L[Write timestamped JSON and CSV report]
  L --> M{Exactly 300 results and every result GREEN?}
  M -->|Yes| GO[GO: pre-check passed]
  M -->|No| NG[NO-GO: resolve findings and rerun]
```

### Pseudocode

```python
EXPECTED_COUNT = 300
GREEN_LAG_MAX = 300       # example only; align with approved RPO
AMBER_LAG_MAX = 900       # example only; above this is RED
MAX_WORKERS = 32          # tune to ONTAP/API capacity

manifest = load_expected_relationship_manifest()
if len(manifest) != EXPECTED_COUNT or has_duplicate_volume_ids(manifest):
    write_report(decision="NO-GO", reason="invalid expected inventory")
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

# Conservative cutover gate: Amber is not ready to cut over.
complete = len(results) == EXPECTED_COUNT and all_results_mapped_to_manifest(results)
go = complete and all(result.status == "GREEN" for result in results)
write_timestamped_json_and_csv(results, decision="GO" if go else "NO-GO")
exit(0 if go else 1)
```

`last_transfer_end_time` plus an empty `last_transfer_error` is the proposed evidence for the latest successful transfer only when those fields are supported and semantically reliable on the target ONTAP version. If the requirement specifically means a named snapshot was transferred, extend the adapter to verify that snapshot/transfer identifier; otherwise classify the evidence as unknown (Red). Preserve per-volume failure reasons in the report. A No-Go must block the cutover until findings are resolved and the full check is rerun.
