# Architecture Diagram

## Proposed migration architecture

```mermaid
flowchart LR
    SRC[On-premises NetApp AFF cluster<br/>300+ volumes / 400 TB]
    SCAN[Metadata-based cold-data scan]
    FILTER[Classify and validate data]

    DATASYNC[AWS DataSync]
    S3[S3 bucket<br/>S3 Glacier Deep Archive]

    SNAPMIRROR[NetApp SnapMirror]
    DX[Direct Connect]
    VPN[VPN management fallback]
    FSX[Amazon FSx for ONTAP]

    HOT[Hot data<br/>performance tier]
    WARM[Warm data<br/>FSx capacity pool]
    DNS[Private Route 53 DNS]
    CLIENTS[Global NFS / SMB clients]

    SRC --> SCAN
    SCAN --> FILTER

    FILTER -->|Cold: last accessed more than 3 years| DATASYNC
    DATASYNC -->|Manifest-addressable archive| S3

    FILTER -->|Hot and warm data| SNAPMIRROR
    SNAPMIRROR --> DX
    DX --> FSX
    VPN -. Secure fallback for management -.- FSX

    FSX --> HOT
    FSX -->|Cooling period based on access| WARM

    FSX --> DNS
    DNS --> CLIENTS
```

## Data placement workflow

1. **Inventory and classify:** Scan the NetApp namespace for access metadata across the 300+ volumes. Identify data not accessed for more than three years as cold candidates. Apply compliance exceptions and owner approval before transfer.
2. **Archive cold data:** Use AWS DataSync to copy verified cold data to S3 Glacier Deep Archive. DataSync writes the archive objects and transfer manifest used for reconciliation.
3. **Verify and reconcile:** Confirm object counts, logical bytes, source/destination metadata, and archive manifests. Preserve restoration instructions and an approval record before excluding or deleting any source cold copy.
4. **Transfer operational data:** Move hot and warm data to Amazon FSx for ONTAP using SnapMirror for block-level baseline and incremental cutover replication.
5. **Apply access-based tiering:** Configure an appropriate `Auto` tiering policy on FSx for ONTAP from the beginning. Active data remains on or uses the performance tier; data that stops meeting the configured access threshold moves to the FSx capacity pool.
6. **Complete cutover:** Switch private DNS and reconnect NFS/SMB clients to the FSx endpoints after transfer and Go/No-Go checks pass.

## Tiering decision

| Classification | AWS destination | Placement behavior |
|---|---|---|
| Hot | FSx for ONTAP | Performance tier while actively accessed |
| Warm | FSx for ONTAP | Capacity pool after the configured inactivity threshold |
| Cold | S3 Glacier Deep Archive | Archive only; restored through an approved process |

The `All` tiering policy is not used as a temporary baseline setting. It tiers data without first using an access-based cooling policy, and it does not provide a reliable mechanism to restore frequently accessed data based on subsequent transfer activity.
