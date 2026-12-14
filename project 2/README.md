# Migration Solution: 400 TB Hybrid NetApp to AWS FSx for ONTAP

## Recommended approach

Use **SnapMirror for the block-level baseline and final cutover**, while using **DataSync for cold-data discovery, independent Glacier archiving, and change validation**.

This is a staged hybrid, not a single lift-and-shift:

1. Scan the source off-hours and classify files without reading file contents.
2. Archive/copy the identified cold dataset directly to S3 Glacier Flexible Retrieval or Deep Archive.
3. Apply an FSx tiering policy: hot data remains in primary storage; warm data moves to the FSx capacity pool; archived cold data is excluded from production datasets.
4. Replicate 300 volumes with SnapMirror for the predictable baseline and final incremental update.
5. Post-replicate delete/retire cold replicas only after archive verification and manifest reconciliation.
6. Cut over DNS/NFS/SMB in a four-hour window, with an exact NetApp rollback.

SnapMirror is the cutover engine because it provides block replication, incremental updates, and proven storage-efficient transfer. DataSync is used for the FinOps-sensitive step SnapMirror cannot do: filtering cold files and writing them directly to S3.

## Decision boundaries

| Class | Source age | Treatment | AWS destination | Retrieval target |
|---|---:|---|---|---|
| Hot | Less than 1 year | No tiering in normal operation | FSx primary SSD | Immediate |
| Warm | 1 to under 3 years | Tier to capacity pool after 7-30 days of inactivity | FSx ONTAP capacity pool | Same-day |
| Cold | 3+ years | Verify archive; no FSx production copy | S3 Glacier Flexible Retrieval or Deep Archive | Policy approved, restored on request |

The brief says cold is only up to 60%. The plan uses a **measured manifest** for the one-time archive, not the 60% as an assumed size. The boundary is based on last successful access time plus the source/tenant compliance rule, and exceptions override age automatically.

## 1. Cold-data scan and remediation

### Scale controls

Do not scan every volume directly from a controller or application host during peak hours.

- Run the scan at low-utilization windows, spread across **30-volume batches**.
- Use NetApp ONTAP REST or CLI metadata APIs; do not open and checksum all file payloads.
- Limit concurrency to a controller-defined budget and stop on latency or CPU thresholds.
- Cache a per-file record only for candidate cold or policy-exception files, not the full namespace.
- Produce a manifest containing volume, path, size, last-accessed time, inode/file ID, owner, policy flags, and archive status.

NetApp FlexCache, a second controller, or an off-controller Linux VM may only be used if its metadata query load is measured and acceptable. Snapshot-based inventory is preferred where supported because it gives a stable namespace and does not change live file access metadata.

### Remediation choice

**Archive cold data directly to S3 outside FSx** is the preferred choice.

It avoids paying for an on-premise-to-FSx SSD copy that would later be deleted, and avoids leaving a 240 TB cold estate on the FSx primary or capacity tier. The tradeoff is that the archive must preserve file metadata and restoration instructions. The migration therefore creates two governed datasets:

- an operational FSx dataset containing hot/warm files
- a manifest-addressable S3 Glacier dataset containing cold files

Tiering on-premises before migration is a useful optimization only for cold files that can be deleted from the migration view. DataSync remains the safest way to create the operational destination without scanning the source payload on cutover day.

## 2. Migration engine

### Why SnapMirror

SnapMirror is selected for:

- block-level incremental replication of 300 volumes;
- predictable cutover behavior;
- efficient transfer and source/destination relationship state;
- rapid final resynchronization compared with rereading namespace and payload.

### Why SnapMirror is not sufficient alone

SnapMirror is volume relationship based and has no file-age filter. It will bring cold files into the target storage estate. It is therefore paired with:

- a warm/cold tiering policy on the target;
- DataSync to create a cold archive and a reconciled cold manifest;
- target-side deletion of verified cold copies during or after cutover.

### Why DataSync is also needed

DataSync can exclude cold data in a separate task and place it in S3. It is also suitable for post-migration metadata/size reconciliation. It is not the primary final-sync engine because coordinating hundreds of file-level tasks at cutover adds risk and can produce namespace-level rather than block-level cutover semantics.

### Network sizing

Assume decimal TB for the business calculation:

- 400 TB = 400,000 GB = 3.200 Tbit.
- 1 Gbps transfer: approximately 37.0 hours theoretical, or 49.4 hours at 75% usable utilization.
- 10 Gbps transfer: approximately 3.70 days theoretical, or 4.94 days at 75% usable utilization.
- 20 Gbps transfer: approximately 1.85 days theoretical, or 2.47 days at 75% usable utilization.

Formula:

```text
days = 400,000 GB * 8 / (link_gbps * 1000 * 86400 * utilization)
```

The 400 TB baseline must fit in the five-day preparation window. A 10 Gbps link should have burst and retransmission headroom; 20 Gbps is the preferred cutover design. Direct Connect is preferred over VPN. VPN can serve as a secure management/rollback path, but it is not the baseline replication engine for this size unless it has enough measured throughput.

## Decision matrix

| Criterion | DataSync | SnapMirror | Hybrid recommendation |
|---|---|---|---|
| Initial 400 TB baseline | Strong if enough agents/tasks and bandwidth | Strongest; block-level, efficient, 300 relationships | SnapMirror baseline |
| Cold-data filtering | Strong; include/exclude rules and S3 destination | None | DataSync cold archive |
| Final delta | Strong for file changes, but 300 task-level cuts add complexity | Strongest for predictable block-level incremental sync | SnapMirror final sync |
| Data validation | Strong task manifests and verification | Snapshot, lag, and relationship status | Both |
| SMB/NFS semantics | Transfer-level | Preserves volume/storage semantics | SnapMirror target |
| Four-hour cutoff | Risk from task fan-out and namespace reread | Low risk if a rehearsed final update | Hybrid |
| Primary weakness | Coordination and verification across hundreds of tasks | Replicates cold data and cannot filter | Mitigated by pre-archiving, cold manifests, and 300 concurrent relationship prechecks |

## 3. Cutover architecture

```mermaid
flowchart LR
  SRC[NetApp AFF cluster\n300+ volumes] -->|SnapMirror block replication| FSX[Amazon FSx for ONTAP\nhot primary / warm capacity tier]
  SRC -->|DataSync metadata and cold filter| S3[S3 Glacier archive]
  SRC -->|NFS / SMB control plane| ONTAP[Source SVM endpoints]
  DX[Direct Connect] --> FSX
  VPN[VPN management fallback] --> FSX
  DATA[Metadata manifest and checksum report] --> S3
  FSX --> DNS[Private Route 53 / CNAMEs]
  DNS --> CLIENT[Global NFS and SMB clients]
  S3 --> RESTORE[Approved restore workflow]
```

Use private DNS names for logical NFS/SMB mounts. Do not distribute raw AWS endpoint IP addresses. The client mount target is a stable Route 53 private hosted-zone record that points to the FSx endpoint. SMB clients require an authoritative SVM DNS configuration and Kerberos/AD alignment; NFS mounts use the SVM NFS IP addresses.

## 4. Data integrity

Use layered validation instead of rereading all 400 TB:

- SnapMirror transfer state and successful snapshot ID;
- transfer delta size and source/destination snapshot metadata;
- DataSync manifest with size/record count;
- cryptographic checksum for a risk-based sample:
  - 100% of archive manifests and file records;
  - 100% of small and critical datasets;
  - at least 1% of payload bytes, stratified by volume and file size;
  - any file whose source/destination size or metadata differs.
- compare namespace count and logical bytes by volume;
- spot-test application-opened files and SMB/NFS access.

Object archive verification uses ETag/checksum where available plus DataSync transfer verification. Glacier retrieval is not expected to be part of cutover validation.

## 5. FinOps model

Illustrative regional assumptions, normalized to a 400 TB logical estate:

| Item | Monthly unit assumption |
|---|---:|
| FSx for ONTAP primary SSD | $0.23 per GiB-month |
| FSx ONTAP capacity pool | $0.025 per GiB-month |
| S3 Glacier Flexible Retrieval/Deep Archive | $0.001 per GiB-month |

The values are planning assumptions; validate current regional AWS pricing and storage unit definitions before approval.

| Scenario | Hot | Warm | Cold | Monthly target cost |
|---|---:|---:|---:|---:|
| Full lift-and-shift | 400 TB SSD | - | - | ~**$92,000** |
| Tiered architecture | 40 TB SSD | 120 TB capacity pool | 240 TB archive | ~**$12.4k** |

Use the helper script in `automation/finops_model.py` to change the mix or AWS prices.

The tiered design may increase retrieval costs and restore latency for cold data. A restore quorum and policy owner must approve delayed retrieval. Backups, inter-AZ data, throughput capacity, DataSync agents/tasks, Direct Connect, and tax are excluded until the final estimate.

## 6. Go/No-Go criteria

### GO

- 20 Gbps target end-to-end replication path or a measured, accepted 10 Gbps schedule.
- Final transfer delta is under the approved four-hour completion envelope.
- No Red SnapMirror relationships; no more than a named Amber exception count.
- Source snapshots and target snapshots have the same logical volume namespace.
- 100% of cold records have a verified S3 object and manifest.
- AD/Kerberos, DNS, NFSv4/SMB, routing, security groups, firewall rules, and monitoring tested.
- Named application owners have sampled target data and signed the cutover checklist.
- Rollback DNS TTL has expired or is shorter than the rollback window.
- A rehearsal completed the entire cutover and rollback in a representative volume set.

### NO-GO

- Any Red volume with no successful target snapshot.
- Lag exceeds the agreed cutover threshold.
- Archive manifest reconciliation is incomplete.
- A checksum mismatch indicates data corruption or a missing object.
- DNS, SMB, Kerberos, or mount tests fail.
- Network throughput misses the five-day baseline or four-hour final delta target.
- No approved rollback owner or no write-freeze capability.

## 7. Cutover sequence

Detailed runbook: [`CUTOFF_RUNBOOK.md`](./CUTOFF_RUNBOOK.md).

```mermaid
sequenceDiagram
  participant Change as Change Manager
  participant Ops as Storage/Ops
  participant Source as NetApp
  participant Target as FSx
  participant DNS as Route 53
  participant Apps as Global Clients

  Change->>Ops: Open window / freeze writes
  Ops->>Source: Freeze configuration and snapshot
  Ops->>Source: Run final SnapMirror update (all 300)
  Ops->>Target: Confirm snapshot and relationship health
  Ops->>Source: Verify cold archive manifest
  Ops->>Change: GO / NO-GO decision
  alt GO
    Ops->>Source: Quiesce source relationships
    Ops->>Target: Activate SVM / target exports
    Ops->>DNS: Switch private DNS to FSx
    Ops->>Apps: Flush mount cache / reconnect
    Ops->>Apps: Run smoke and application tests
  else NO-GO
    Ops->>DNS: Restore source DNS records
    Ops->>Source: Resume and export source volumes
    Ops->>Apps: Reconnect to NetApp
  end
```

## 8. Automation deliverable

The replication health orchestrator runs from a Linux VM with Boto3 and ONTAP REST access. It concurrently:

- confirms SnapMirror relationship state;
- calculates lag against the last successful snapshot;
- validates target snapshot transfer status;
- classifies Red/Amber/Green;
- writes a CSV and JSON report;
- prints an overall Go/No-Go decision.

The implementation is in `automation/replication_health.py`.
