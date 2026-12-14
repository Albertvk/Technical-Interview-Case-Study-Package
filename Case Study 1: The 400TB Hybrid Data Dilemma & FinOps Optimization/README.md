# Case Study 1: The 400TB Hybrid Data Dilemma & FinOps Optimization

## 1. Executive Summary

Our organization is executing a large-scale data center exit, migrating 400 TB of unstructured data across more than 300 volumes from an on-premises NetApp AFF cluster to AWS FSx for ONTAP.

The project must meet two competing business mandates:

- **IT Operations:** Complete the final migration cutover with near-zero downtime, within a four-hour maintenance window, to avoid disrupting global engineering teams.
- **FinOps:** Up to 60% of the data may be cold (untouched for three or more years). A lift-and-shift approach is not acceptable; cold data should not incur FSx SSD-tier costs unnecessarily.

## 2. The Challenge

You have five working days to research, design, and prepare a presentation. The exercise is weighted **80% architecture and strategy** and **20% automation design**.

## 3. Core Architecture & Design Tasks (80%)

### A. Cold Data Analysis & Remediation Strategy

- **Identification:** How will you scan 400 TB across 300+ volumes to identify data older than three years without degrading production NetApp controller performance?
- **Tiering:** Classify files untouched for one to three years as **warm data**. They may have compliance or occasional-retrieval value and should use the FSx for ONTAP capacity pool tier. Treat files untouched for three or more years as **cold data** candidates for S3 Glacier. Define and justify the boundaries, and explain how this classification changes the migration plan, cost model, and architecture.
- **Remediation:** Choose whether to tier cold data on-premises before migration, migrate everything and tier in AWS, or archive directly to S3 outside FSx. Justify the choice against AWS costs and migration timelines.

### B. The Migration Engine Dilemma: SnapMirror vs. AWS DataSync

- **DataSync:** DataSync can filter data (for example, excluding files untouched for three or more years) and route it to S3. Assess whether it can perform the final incremental sync and validation for 300 volumes within the four-hour maintenance window.
- **SnapMirror:** SnapMirror block-level replication supports a fast, predictable cutover and preserves storage efficiencies, but replicates volumes as-is and cannot filter cold files.
- **Network and bandwidth:** Compare Direct Connect and VPN. Calculate whether available bandwidth can transfer the 400 TB baseline within the five-day preparation window, and explain how link capacity constrains tool choice and scheduling.
- **Verdict:** Select a tool or combination of tools, and explain how you will mitigate its main weakness while meeting both operational and FinOps requirements.

### C. The Four-Hour Cutover Playbook

- Explain how DNS caches will be flushed and how NFS/SMB clients will mount the new AWS endpoints seamlessly.
- Define specific **Go/No-Go** criteria before cutover.
- **Rollback:** If a No-Go is called, provide the exact recovery procedure to restore client access to the on-premises NetApp volumes within the four-hour window, without data loss.

## 4. Automation & Orchestration Proposal (20%)

Provide a mock automation proposal (flowchart, pseudocode, or high-level logic) for **one** of these options:

1. **Cold-data scanner:** Python logic to asynchronously scan the on-premises NetApp cluster, identify volumes with more than 50% cold data (files untouched for three or more years), and produce a stakeholder CSV report.
2. **Replication-health orchestrator:** A Python/Boto3 orchestrator running from a local Linux VM that concurrently pre-checks replication health for 300 volumes before cutover. For each volume, report SnapMirror relationship state, last-transfer lag time, and last successful snapshot transfer. Assign a Red/Amber/Green status per volume and produce an overall Go/No-Go decision.

## 5. Deliverables — 30-Minute Presentation

- [Architecture Diagram](./Architecture%20Diagram/)
- [Decision Matrix](./Decision%20Matrix/)
- [FinOps Summary](./FinOps%20Summary/)
- [Cutover & Rollback Plan](./Cutover%20&%20Rollback%20Plan/)
- [Data Integrity Strategy](./Data%20Integrity%20Strategy/)
- [Automation Logic](./Automation%20Logic/)

1. **Architecture diagram:** On-premises-to-AWS data flow, including network transport and destinations for hot, warm, and cold data.
2. **Decision matrix:** SnapMirror vs. DataSync comparison, including network and bandwidth constraints.
3. **FinOps summary:** Approximate cost comparison of full lift-and-shift versus a tiered architecture, using AWS FSx SSD and S3 Glacier pricing.
4. **Cutover and rollback plan:** Go/No-Go checklist and step-by-step rollback procedure.
5. **Data integrity strategy:** Explain how to confirm post-migration data fidelity without rereading all 400 TB (for example, checksums, statistical sampling, and SnapMirror transfer logs).
6. **Automation logic:** Pseudocode or flowchart for the selected automation option.
