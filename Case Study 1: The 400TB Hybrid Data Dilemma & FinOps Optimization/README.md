# Case Study 1: The 400TB Hybrid Data Dilemma & FinOps Optimization

## 1. Executive Summary

Our organization is executing a large-scale data center exit, migrating 400 TB of unstructured data across more than 300 volumes from an on-premises NetApp AFF cluster to AWS FSx for ONTAP.

The project must meet two competing business mandates:

- **IT Operations:** Complete the final migration cutover with near-zero downtime, within a four-hour maintenance window, to avoid disrupting global engineering teams.
- **FinOps:** Up to 60% of the data may be cold (untouched for three or more years). A lift-and-shift approach is not acceptable; cold data should not incur FSx SSD-tier costs unnecessarily.

## 2. Proposed Data Placement and Migration Workflow

1. Inventory access metadata across the source volumes during controlled, low-impact windows. Classify data not accessed for more than three years as cold, subject to compliance rules, metadata quality, and owner-approved exceptions.
2. Use AWS DataSync to copy verified cold data to an S3 bucket configured for the **S3 Glacier Deep Archive** storage class. Keep a manifest mapping source paths and metadata to destination objects, and verify transfer and reconciliation before excluding or removing any source copy. Confirm the restore-time requirements because Deep Archive retrieval can take hours.
3. Migrate the remaining active and warm datasets to FSx for ONTAP. Do not also copy the cold archive dataset into FSx unless a specific recovery or operational requirement calls for it.
4. Configure access-based **Auto** tiering on FSx volumes from the start, with a workload-appropriate cooling period. This allows less-recently-accessed data to move to the capacity pool while active data remains on, or is serviced through, the performance tier according to the policy.
5. Do not use the **All** tiering policy as a temporary baseline setting in the expectation that changing it afterward will reliably restore the desired placement. All tiers user data regardless of access pattern. Validate tiering behavior and capacity placement before subsequent transfer or cutover waves.

## 3. The Challenge

You have five working days to research, design, and prepare a presentation. The exercise is weighted **80% architecture and strategy** and **20% automation design**.

## 4. Core Architecture & Design Tasks (80%)

### A. Cold Data Analysis & Remediation Strategy

- **Identification:** How will you scan 400 TB across 300+ volumes to identify data older than three years without degrading production NetApp controller performance?
- **Tiering:** Classify files untouched for one to three years as **warm data**. They may have compliance or occasional-retrieval value and should use the FSx for ONTAP capacity pool tier. Treat files untouched for three or more years as **cold data** candidates for S3 Glacier Deep Archive. Define and justify the boundaries, and explain how this classification changes the migration plan, cost model, and architecture.
- **Remediation:** Archive verified cold data directly to S3 with DataSync; migrate the remaining active and warm datasets to FSx for ONTAP. Explain how you will verify the archive, preserve a retrievable manifest, and account for Deep Archive restore time and cost.

### B. The Migration Engine Dilemma: SnapMirror vs. AWS DataSync

- **DataSync:** DataSync can filter data (for example, selecting files untouched for three or more years) and route it to S3. Assess whether it can perform the archive transfer, final incremental sync, and validation for 300 volumes within the four-hour maintenance window.
- **SnapMirror:** SnapMirror block-level replication supports a fast, predictable cutover and preserves storage efficiencies, but replicates volumes as-is and cannot filter cold files. Explain how cold data will be excluded from the FSx migration if SnapMirror is used.
- **Network and bandwidth:** Compare Direct Connect and VPN. Calculate whether available bandwidth can transfer the 400 TB baseline within the five-day preparation window, and explain how link capacity constrains tool choice and scheduling.
- **Verdict:** Select a tool or combination of tools, and explain how you will mitigate its main weakness while meeting both operational and FinOps requirements.

### C. The Four-Hour Cutover Playbook

- Explain how DNS caches will be flushed and how NFS/SMB clients will mount the new AWS endpoints seamlessly.
- Define specific **Go/No-Go** criteria before cutover.
- **Rollback:** If a No-Go is called, provide the exact recovery procedure to restore client access to the on-premises NetApp volumes within the four-hour window, without data loss.

## 5. Automation & Orchestration Proposal (20%)

Provide a mock automation proposal (flowchart, pseudocode, or high-level logic) for **one** of these options:

1. **Cold-data scanner:** Python logic to asynchronously scan the on-premises NetApp cluster, identify volumes with more than 50% cold data (files untouched for three or more years), and produce a stakeholder CSV report.
2. **Replication-health orchestrator:** A Python/Boto3 orchestrator running from a local Linux VM that concurrently pre-checks replication health for 300 volumes before cutover. For each volume, report SnapMirror relationship state, last-transfer lag time, and last successful snapshot transfer. Assign a Red/Amber/Green status per volume and produce an overall Go/No-Go decision.

## 6. Deliverables — 30-Minute Presentation

- [High level Overview](./High%20level%20Overview/)
- [Architecture Diagram](./Architecture%20Diagram/)
- [Decision Matrix](./Decision%20Matrix/)
- [FinOps Summary](./FinOps%20Summary/)
- [Cutover & Rollback Plan](./Cutover%20&%20Rollback%20Plan/)
- [Data Integrity Strategy](./Data%20Integrity%20Strategy/)
- [Automation Logic](./Automation%20Logic/)

1. **High level overview:** Concise summary of the business challenge, recommended strategy, and expected outcomes.
2. **Architecture diagram:** On-premises-to-AWS data flow, including network transport and destinations for hot, warm, and cold data.
3. **Decision matrix:** SnapMirror vs. DataSync comparison, including network and bandwidth constraints.
4. **FinOps summary:** Approximate cost comparison of full lift-and-shift versus a tiered architecture, using AWS FSx SSD and S3 Glacier pricing.
5. **Cutover and rollback plan:** Go/No-Go checklist and step-by-step rollback procedure.
6. **Data integrity strategy:** Explain how to confirm post-migration data fidelity without rereading all 400 TB (for example, checksums, statistical sampling, and SnapMirror transfer logs).
7. **Automation logic:** Pseudocode or flowchart for the selected automation option.
