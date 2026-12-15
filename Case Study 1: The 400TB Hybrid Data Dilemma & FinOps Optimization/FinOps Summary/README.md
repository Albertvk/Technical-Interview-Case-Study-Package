# FinOps Summary

## Cost comparison: full SSD lift-and-shift vs. tiered storage

This planning estimate compares a 400 TB migration using the preferred **Approach 3 (baseline with ALL tiering, then switch to AUTO)** with (a) keeping all data on FSx for ONTAP SSD and (b) archiving the estimated cold data to Amazon S3 Glacier Deep Archive. It also shows the cost if archived data is later restored and retained in FSx Capacity Pool.

> **Planning estimate, not a quote:** AWS rates vary by Region, deployment type, throughput capacity, and time. The unit prices below are rounded illustrative inputs for storage-only comparison. Confirm current rates in the [Amazon FSx for NetApp ONTAP pricing page](https://aws.amazon.com/fsx/netapp-ontap/pricing/) and [Amazon S3 pricing page](https://aws.amazon.com/s3/pricing/) or the AWS Pricing Calculator before approval.

### Assumptions and indicative rates

- 400 TB total source data, using decimal units (1 TB = 1,000 GB), stored for a full month (730 hours).
- 60% cold = 240 TB; 40% hot/warm = 160 TB. This is an estimate from the case study, not a measured final classification.
- Illustrative storage rates: FSx for ONTAP SSD **$0.125/GB-month**, FSx Capacity Pool **$0.0125/GB-month**, and S3 Glacier Deep Archive **$0.00099/GB-month**.
- Deep Archive restore estimate: **$0.0025/GB bulk** or **$0.02/GB standard**. Bulk retrieval is lower-cost but may take around 48 hours; standard retrieval is typically around 12 hours. Check current Region-specific retrieval options and prices.
- Cost model excludes FSx throughput capacity, HA deployment choice, backups, SnapMirror/operations, S3 requests, DataSync transfer charges, temporary restored-object storage, taxes, and any network-specific charges. These can be material and should be added for a production estimate.
- No cold-data recall is assumed in the monthly archive-only scenario. Deep Archive has a 180-day minimum storage duration; deleting or overwriting earlier can incur remaining-duration charges.

### Monthly storage comparison

| Scenario | Assumed placement | Approx. monthly storage | Approx. vs. all-SSD |
|---|---|---:|---:|
| **Full lift-and-shift on SSD** | 400 TB × $0.125/GB-month on FSx SSD | **$50,000** | Baseline |
| **Preferred Approach 3: ALL baseline, then AUTO** | Planning steady state: 160 TB on SSD + 240 TB in FSx Capacity Pool | **$23,000** | **$27,000/month (54%) lower** |
| **Cold data archived to S3 Deep Archive** | 160 TB on FSx SSD + 240 TB in S3 Deep Archive | **$20,238** | **$29,762/month (about 60%) lower** |
| **Archive cold data and also retain a restored copy in FSx Capacity Pool** | 160 TB on FSx SSD + 240 TB FSx Capacity Pool + 240 TB S3 Deep Archive | **$23,238** | **$26,762/month (about 54%) lower** |

**Calculation example — preferred approach:**

```text
160,000 GB × $0.125/GB-month  = $20,000/month (SSD)
240,000 GB × $0.0125/GB-month =  $3,000/month (Capacity Pool)
Estimated storage total       = $23,000/month
```

The Approach 3 estimate assumes that after the ALL-tiered baseline and switch to AUTO, approximately 60% of the dataset remains in Capacity Pool and 40% is on SSD. This is a planning model, not a guaranteed tier split: actual placement and SSD use depend on access patterns, policy behavior, cooling days, and metadata/working-set needs. The initial ALL policy tiers user data; it does not itself classify files as cold. Confirm the exact tiering semantics for the FSx for ONTAP release and test recall latency with representative workloads.

### Deep Archive retrieval and FSx Capacity Pool comparison

S3 Glacier Deep Archive is an archive class, **not an FSx Capacity Pool**. Objects cannot simply be assigned to an FSx tier or mounted as the same NAS namespace. To make archived files available through FSx, restore the objects to an accessible S3 state and migrate/copy the files into FSx using an appropriate supported path (for example, AWS DataSync), then validate permissions, metadata, and application behavior. This adds elapsed time and transfer/request costs beyond the retrieval line below.

| Retrieval event for 240 TB of cold data | Approx. one-time Deep Archive retrieval fee | Additional considerations |
|---|---:|---|
| Retrieve all 240 TB using bulk | **$600** (240,000 GB × $0.0025/GB) | Lowest assumed retrieval fee; allow roughly 48 hours for restore before migration, subject to AWS service conditions. |
| Retrieve all 240 TB using standard | **$4,800** (240,000 GB × $0.02/GB) | Faster assumed restore, roughly 12 hours; still not immediate NAS recall. |
| Retrieve only 1% (2.4 TB) using bulk | **$6** | Illustrates how occasional selective restores can keep retrieval fees small, before request/transfer charges. |

If the full cold dataset is both retained in Deep Archive and copied into FSx Capacity Pool, its monthly storage is approximately **$3,238** ($3,000 in Capacity Pool + $238 in Deep Archive), plus one-time retrieval, DataSync, S3 request, and temporary restored-copy charges. Keeping both copies is therefore about **$238/month more** than keeping that same 240 TB only in FSx Capacity Pool, before transfer/retrieval costs. If the restored archive copy is deleted after a validated migration, the ongoing storage returns to approximately the Approach 3 estimate ($23,000/month), but the restore/migration charges and Deep Archive minimum-duration rules still apply.

For data that must remain continuously available over SMB/NFS with ordinary file-system access, FSx Capacity Pool is operationally different from Glacier Deep Archive and will generally be the simpler user experience. Use Deep Archive when the business accepts restore lead time and a separate archive/recall workflow in exchange for its lower storage rate.

### Recommendation

Proceed with **Approach 3: baseline using ALL tiering, then switch to AUTO** as the primary migration design. Under the illustrative 60/40 tier mix, it reduces storage-only spend by roughly **$27,000 per month** versus holding all 400 TB on SSD, while retaining FSx NAS access. Validate capacity-pool recall performance and measured tier distribution during a pilot wave.

Treat S3 Glacier Deep Archive as a separately approved option for datasets that owners confirm can tolerate restore delays. Its modeled storage-only cost is lower by about **$2,762/month** than placing the 240 TB in FSx Capacity Pool, but it is not a like-for-like replacement: retrieval adds approximately $600 (bulk) or $4,800 (standard) to restore all 240 TB, plus transfer, request, temporary-copy, and operational costs. Do not select it solely on storage price; first confirm retention, access frequency, recovery-time objectives, and file-level restore requirements.
