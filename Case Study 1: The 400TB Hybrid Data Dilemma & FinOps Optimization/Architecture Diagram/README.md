# Architecture Diagram

## On-premises to AWS data flow

The case study covers 400 TB across 300+ NetApp volumes. Data is classified using access history and business-owner validation: **Hot** (accessed within 12 months), **Warm** (not accessed for 1–3 years), and **Cold** (not accessed for more than 3 years). Migrate in controlled waves and validate each wave before cutover.

The diagram below shows the preferred **Approach 3: baseline with ALL tiering, then switch to AUTO**. It preserves the NAS access path while placing the initial baseline in the FSx for ONTAP Capacity Pool tier, then lets the AUTO policy tier data according to access/cooling behavior. Validate latency requirements with application owners before production use.

> **Network design note:** Direct Connect is the preferred transport. Site-to-Site VPN is not selected or assumed to be a backup; discuss whether it is appropriate with the network team before use. Confirm Direct Connect availability, bandwidth, routing, encryption, resiliency, and AWS/on-premises network details with that team. SnapMirror cluster/SVM peering and replication traverse the approved IP network path.

### Preferred architecture — Approach 3

```mermaid
flowchart LR
  subgraph DC[On-premises data center]
    APP[Applications and users]
    AFF[NetApp AFF cluster<br/>400 TB / 300+ volumes]
    CLASS[Assessment and wave plan<br/>Hot / Warm / Cold]
    APP --> AFF
    AFF --> CLASS
  end

  subgraph NET[Hybrid network transport]
    DX[AWS Direct Connect<br/>primary path, if provisioned]
    VPN[Site-to-Site VPN<br/>alternative under discussion only]
  end

  subgraph AWS[AWS account and VPC]
    PEER[IP connectivity and<br/>cluster / SVM peering]
    FSX[Amazon FSx for NetApp ONTAP<br/>destination volumes]
    SSD[SSD performance tier<br/>metadata + hot/active blocks]
    CAP[Capacity Pool storage tier<br/>baseline data and cooled blocks]
    NAS[SMB / NFS shares<br/>same user and application access]
    OBS[Monitoring, validation,<br/>and cutover controls]
    FSX --> SSD
    FSX --> CAP
    FSX --> NAS
    FSX --> OBS
  end

  CLASS --> DX
  CLASS -. optional alternative path .-> VPN
  DX --> PEER
  VPN -. only if approved after discussion .-> PEER
  PEER -->|SnapMirror baseline + incremental updates<br/>Approach 3, phase 1: ALL tiering| FSX
  OBS -->|after baseline: switch policy to AUTO| FSX
  NAS --> APP
```

**Tier placement in the preferred approach:**

1. During each baseline wave, destination volumes use the **ALL** tiering policy so migrated user data is tiered to the Capacity Pool; required metadata remains on SSD.
2. After baseline completion, change the destination policy to **AUTO** and set cooling days to a value agreed with workload owners.
3. Continue SnapMirror incremental updates and validate data integrity. New/active data uses the performance tier and inactive blocks can tier to Capacity Pool according to the policy and cooling behavior.
4. Perform the final replication and cutover in the planned maintenance window (target: four hours). Keep source data available until validation and rollback criteria are satisfied.

### All approaches from the high-level overview

```mermaid
flowchart TD
  SRC[On-premises NetApp AFF<br/>400 TB / 300+ volumes] --> CLASS[Assess and classify<br/>Hot / Warm / Cold]
  CLASS --> A1
  CLASS --> A2
  CLASS --> A3

  subgraph A1[Approach 1 — Archive Cold before FSx]
    A1C[Hot + Warm] -->|SnapMirror over approved hybrid network| A1F[FSx for ONTAP<br/>AUTO tiering]
    A1D[Cold data] -->|AWS DataSync over approved hybrid network| S3[Amazon S3 landing zone]
    S3 --> LIFE[S3 lifecycle policies]
    LIFE --> GLACIER[S3 Glacier Deep Archive]
  end

  subgraph A2[Approach 2 — Migrate everything with AUTO]
    A2ALL[All 400 TB<br/>wave-based SnapMirror] --> A2F[FSx for ONTAP<br/>AUTO tiering]
    A2F --> A2C[Capacity Pool for eligible<br/>inactive blocks over time]
    A2F --> A2S[SSD performance tier<br/>hot / active blocks]
    A2F -. optional approved archive after migration .-> A2G[Glacier Deep Archive]
  end

  subgraph A3[Approach 3 — Preferred: ALL baseline, then AUTO]
    A3ALL[All waves<br/>baseline with ALL] --> A3F[FSx for ONTAP]
    A3F --> A3CP[Capacity Pool<br/>baseline user data]
    A3F -->|switch to AUTO after baseline;<br/>continue incremental SnapMirror| A3AUTO[AUTO tiering<br/>SSD for active + Capacity Pool<br/>for cooled data]
  end
```

| Approach | Data flow and landing | Trade-off |
|---|---|---|
| **1. Archive cold before FSx** | Hot/Warm → FSx for ONTAP with AUTO; Cold → S3 landing zone → lifecycle transition to Glacier Deep Archive. DataSync transfers the archive data; SnapMirror migrates the retained NAS data. | Greatest potential FSx footprint reduction; adds a separate archive workflow, stakeholder approval, and slower restore/access for archived data. |
| **2. Migrate everything with AUTO** | All 400 TB → FSx for ONTAP in migration waves. AUTO manages SSD/Capacity Pool placement over time; optionally archive approved cold datasets after migration. | Simplest migration path and consistent NAS access; storage savings accrue over time, and some data may remain on SSD. |
| **3. Baseline with ALL, then AUTO — preferred** | All migration waves baseline to FSx with ALL so user data is placed in Capacity Pool; switch to AUTO after baseline, then continue incremental SnapMirror updates. | Delivers early Capacity Pool placement without a separate archive migration; test historical-data recall latency and application performance before cutover. |

**Common migration controls:** use assessment- and owner-validated classification, wave-based replication, incremental synchronization, integrity checks, and an explicit cutover/rollback decision. Network capacity and transfer windows must be sized against the actual data-change rate and the four-hour final cutover objective. S3 Glacier Deep Archive is for Approach 1 (or a separately approved post-migration archive), not part of the preferred Approach 3 baseline path.
