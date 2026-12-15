# FinOps Summary

## Cost comparison: full SSD lift-and-shift vs. tiered storage

This planning estimate compares a 400 TB migration using the preferred **Approach 3 (baseline with ALL tiering, then switch to AUTO)** with keeping all data on FSx for ONTAP SSD and an S3 Glacier Deep Archive alternative. The revised planning mix is **80 TB hot**, **60 TB warm (accessed 1–3 years ago)**, and **260 TB cold**. Warm and cold data are planned for FSx Capacity Pool; only the hot working set is planned for SSD.

> **Planning estimate, not a quote:** AWS rates vary by Region, deployment type, and time. The unit prices below are rounded illustrative inputs for storage-only comparison. Confirm current rates in the [Amazon FSx for NetApp ONTAP pricing page](https://aws.amazon.com/fsx/netapp-ontap/pricing/) and [Amazon S3 pricing page](https://aws.amazon.com/s3/pricing/) or the AWS Pricing Calculator before approval.

### Assumptions and indicative rates

- 400 TB total source data, using decimal units (1 TB = 1,000 GB), stored for a full month (730 hours).
- Revised classification estimate: 80 TB hot, 60 TB warm, and 260 TB cold. The 60 TB warm plus 260 TB cold (320 TB total) is modeled in Capacity Pool. Validate these volumes and access patterns with analytics and data owners.
- SSD sizing: 80 TB hot data plus an 11% storage allowance and a 10% metadata/operations allowance, compounded: `80 × 1.11 × 1.10 = 97.68 TB`. Plan approximately **98 TB of SSD capacity**. This treats the two percentages as sequential sizing allowances; confirm the actual FSx SSD sizing and metadata needs before provisioning.
- Illustrative storage rates: FSx for ONTAP SSD **$0.125/GB-month**, FSx Capacity Pool **$0.0125/GB-month**, and S3 Glacier Deep Archive **$0.00099/GB-month**.
- Deep Archive restore estimate: **$0.0025/GB bulk** or **$0.02/GB standard**. Bulk retrieval is lower-cost but may take around 48 hours; standard retrieval is typically around 12 hours. Check current Region-specific retrieval options and prices.
- Cost model excludes FSx throughput capacity, HA deployment choice, backups, SnapMirror/operations, S3 requests, DataSync transfer charges, temporary restored-object storage, taxes, and any network-specific charges. These can be material and should be added for a production estimate.
- No cold-data recall is assumed in the monthly archive-only scenario. Deep Archive has a 180-day minimum storage duration; deleting or overwriting earlier can incur remaining-duration charges.

### Monthly storage comparison

| Scenario | Assumed placement | Approx. monthly storage | Approx. vs. all-SSD |
|---|---|---:|---:|
| **Full lift-and-shift on SSD** | 400 TB × $0.125/GB-month on FSx SSD | **$50,000** | Baseline |
| **Preferred Approach 3: ALL baseline, then AUTO** | 97.68 TB provisioned SSD + 320 TB in FSx Capacity Pool | **$16,210** | **$33,790/month (about 68%) lower** |
| **Cold data archived to S3 Deep Archive** | 97.68 TB SSD + 60 TB warm in Capacity Pool + 260 TB in S3 Deep Archive | **$13,217** | **$36,783/month (about 74%) lower** |
| **Archive cold data and also retain a restored copy in FSx Capacity Pool** | 97.68 TB SSD + 320 TB in Capacity Pool + 260 TB in S3 Deep Archive | **$16,467** | **$33,533/month (about 67%) lower** |

**Calculation example — preferred approach:**

```text
97,680 GB × $0.125/GB-month  = $12,210/month (provisioned SSD)
320,000 GB × $0.0125/GB-month =  $4,000/month (Capacity Pool: warm + cold)
Estimated storage total        = $16,210/month
```

This is a storage-capacity estimate, not a guarantee of actual tier placement. Under Approach 3, ALL is used for baseline placement and then changed to AUTO; the policy itself does not classify files as cold. Confirm the FSx for ONTAP tiering behavior, SSD provisioning model, and metadata/working-set needs for the selected deployment. Pilot representative workloads and validate recall latency, actual tier distribution, and the 98 TB SSD sizing before production cutover.

### Deep Archive retrieval and FSx Capacity Pool comparison

S3 Glacier Deep Archive is an archive class, **not an FSx Capacity Pool**. Objects cannot simply be assigned to an FSx tier or mounted as the same NAS namespace. To make archived files available through FSx, restore the objects to an accessible S3 state and migrate/copy the files into FSx using an appropriate supported path (for example, AWS DataSync), then validate permissions, metadata, and application behavior. This adds elapsed time and transfer/request costs beyond the retrieval line below.

| Retrieval event for 260 TB of cold data | Approx. one-time Deep Archive retrieval fee | Additional considerations |
|---|---:|---|
| Retrieve all 260 TB using bulk | **$650** (260,000 GB × $0.0025/GB) | Lowest assumed retrieval fee; allow roughly 48 hours for restore before migration, subject to AWS service conditions. |
| Retrieve all 260 TB using standard | **$5,200** (260,000 GB × $0.02/GB) | Faster assumed restore, roughly 12 hours; still not immediate NAS recall. |
| Retrieve only 1% (2.6 TB) using bulk | **$6.50** | Selective restore example, before request/transfer charges. |

Keeping the 260 TB cold set both in Deep Archive and in FSx Capacity Pool adds about **$257/month** for the S3 copy (260,000 GB × $0.00099/GB-month) on top of the FSx-only tiered design, before restore, DataSync, request, and temporary-copy charges. The archive-and-restore scenario is therefore approximately **$16,467/month**. If the restored archive copy is deleted after a validated migration, the ongoing storage returns to approximately **$16,210/month**, but restore/migration charges and Deep Archive minimum-duration rules still apply.

For data that must remain continuously available over SMB/NFS with ordinary file-system access, FSx Capacity Pool is operationally different from Glacier Deep Archive and will generally provide the simpler user experience. Use Deep Archive when the business accepts restore lead time and a separate archive/recall workflow in exchange for its lower storage rate.

### Recommendation

Proceed with **Approach 3: baseline using ALL tiering, then switch to AUTO** as the primary migration design. Under the revised planning mix, estimate approximately **98 TB SSD capacity** for an 80 TB hot set plus the stated allowances, and **320 TB in Capacity Pool** for the 60 TB warm and 260 TB cold sets. At the illustrative rates, modeled storage is **about $16,210/month**, roughly **$33,790/month (68%) less** than storing all 400 TB on SSD.

Treat S3 Glacier Deep Archive as a separately approved alternative for cold data the team may not access and can tolerate restoring. Storing 260 TB there models at about **$257/month**, but restoring the full set adds roughly **$650 bulk** or **$5,200 standard** in retrieval fees plus transfer/request and operational costs. Compared with placing that 260 TB in Capacity Pool, Deep Archive reduces modeled monthly storage by about **$2,993**, before those extra costs and the restore-time trade-off. Confirm retention, access frequency, recovery-time objectives, and file-level restore requirements with data owners before selecting it.
