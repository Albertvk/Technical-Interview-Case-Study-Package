# Four-Hour Cutover and Rollback Runbook

## Roles

| Role | Required authority |
|---|---|
| Incident commander | Go/No-Go and window ownership |
| Storage lead | SnapMirror, ONTAP, and FSx operations |
| Network/DNS lead | Routing and private hosted-zone changes |
| Identity lead | AD, Kerberos, SMB, and NFS authorization |
| Application lead | Smoke tests and business confirmation |
| Security/FinOps observer | Archive and cost controls |

## T-14 days

1. Confirm source and target volume maps, export policies, SMB shares, AD joins, DNS names, IP ranges, and firewall rules.
2. Confirm Direct Connect capacity and VPN management fallback.
3. Create cold-data manifests and a policy exception list.
4. Create DataSync tasks and S3 archive locations.
5. Create 300 SnapMirror relationships and complete baseline replication.
6. Rehearse 100%, 10%, and 1% volume subsets, including both cutover and rollback.

## T-24 hours

1. Run the replication-health orchestrator against all 300 volumes.
2. Resolve every Red and explain every Amber.
3. Freeze policy changes to DNS, AD, and network ACLs.
4. Confirm Glacier archive, snapshots, storage, and cost dashboards.
5. Send a final attendee and escalation roster.
6. Lower Route 53 private record TTL to the rollback target; allow it to propagate.

## T-4 hours

1. Open the change record and identify the write freeze point.
2. Run a pre-check:
   - source controller latency and CPU;
   - destination throughput;
   - relationship health;
   - archive manifest count and logical bytes;
   - DNS resolution and mount test.
3. Notify application owners that writes are about to pause.

## T-2 hours

1. Stop or quiesce application writes where a short application freeze is required.
2. Stop source-side policy changes and scheduled jobs that modify file metadata.
3. Freeze exports and shares only if the application requires it.
4. Run final SnapMirror updates for all relationships concurrently within the source controller guardrails.

## T-30 minutes

1. Run the orchestrator.
2. Establish the change record's final GO/NO-GO state.
3. Confirm every volume has a successful snapshot after the final update.
4. Capture source mount configuration and DNS values for rollback.

## Cutover minutes 0-240

| Window | Action | Owner |
|---|---|---|
| 0-10 | Final write freeze | Incident commander |
| 10-40 | Final updates and snapshot verification | Storage lead |
| 40-45 | Quiesce source relationships; GO/NO-GO | Incident commander |
| 45-60 | Activate target SVM exports/shares | Storage lead |
| 60-75 | Switch Route 53 private records | Network/DNS lead |
| 75-105 | NFS/SMB reconnect and identity validation | Identity lead |
| 105-150 | Application smoke test and volume sampling | Application lead |
| 150-210 | Resolve warnings; verify cold archive | Incident commander |
| 210-240 | Declare success or execute rollback | Incident commander |

The source DNS and exports remain available during the rollback period. Do not decommission or disconnect the source until stability monitoring is complete.

## Go criteria

All criteria below are mandatory:

- all 300 relationships are Green or an explicitly approved Amber exception;
- the current source/target snapshot pair is verified;
- final namespace and logical-byte reconciliation passes;
- every cold archive manifest row passes reconciliation;
- DNS, AD, SMB, NFS, routing, and mount tests pass;
- application smoke tests pass;
- the rollback procedure is ready and the source remains writable for rollback;
- four-hour elapsed time is within the plan.

## No-Go criteria

Invoke No-Go if any criterion is true:

- Red volume relationship;
- target snapshot missing or not from the final update;
- namespace or byte mismatch;
- checksum mismatch;
- cold archive missing or manifest mismatch;
- DNS, AD, NFS, or SMB failure;
- application owner refuses cutover;
- elapsed time or final delta exceeds the approved threshold.

## Exact rollback procedure

1. The incident commander declares rollback and freezes writes on the target if any partial writes occurred.
2. Stop further target/export changes and preserve target snapshots and logs.
3. Repoint private DNS records to the original NetApp SVM/NFS/SMB endpoints.
4. Confirm DNS and source export policies are unchanged.
5. Resume source SnapMirror relationships in read-write mode and remove any cutover-only changes.
6. Reverse application writes to the source mount points.
7. From a clean client session, unmount AWS endpoints and remount source logical DNS names.
8. For SMB:
   - reconnect through the source server;
   - clear stale DFS or SMB sessions if used;
   - verify Kerberos and share ACLs.
9. For NFS:
   - test read/write on a known volume;
   - flush or remount stale NFS handles if the client preserved old endpoint data.
10. Run read-after-write checks on a golden dataset.
11. Confirm application users can open, modify, and save files.
12. Reconcile target writes created during the cutover before restoring services or retrying cutover.

No data loss is permitted: if a target write occurred, snapshot the target and reconcile it back to NetApp before making NetApp primary again.

## Post-cutover

1. Keep source SnapMirror relationships available for the rollback retention period.
2. Run 24-hour monitoring for latency, SMB/NFS errors, snapshot health, storage pressure, and application errors.
3. Delete cold replicas from FSx only after 100% manifest verification and the retention/restore approval period.
4. Backfill capacity/SSD savings and archive tier costs into the FinOps dashboard.
