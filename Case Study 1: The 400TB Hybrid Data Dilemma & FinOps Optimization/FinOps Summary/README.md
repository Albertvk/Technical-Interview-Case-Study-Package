# FinOps Summary

## Cost comparison: full SSD vs. tiered and archived data

The revised target is **400 TB total**: use AWS DataSync to move **260 TB of cold data** from NetApp to Amazon S3 Glacier Deep Archive, validate the archive, then remove that cold set from the source NetApp; migrate the remaining **140 TB** to FSx for ONTAP, with **80 TB hot** on SSD and **60 TB warm** in Capacity Pool. The NetApp source deletion should happen only after transfer/integrity validation, retention approval, and a restore test have passed.

This target combines cold-data archival with ALL→AUTO tiering for the data retained in FSx. It differs from migrating all 400 TB to FSx using Approach 3 alone. The comparison below keeps that all-in-FSx model as a reference.

> **Planning estimate, not a quote:** AWS rates vary by Region, deployment type, and time. The unit prices below are rounded illustrative inputs for storage-only comparison. Confirm current rates in the [Amazon FSx for NetApp ONTAP pricing page](https://aws.amazon.com/fsx/netapp-ontap/pricing/) and [Amazon S3 pricing page](https://aws.amazon.com/s3/pricing/) or the AWS Pricing Calculator before approval.

### Assumptions and indicative rates

- 400 TB total source data using decimal units (1 TB = 1,000 GB), stored for a full month (730 hours): 80 TB hot + 60 TB warm + 260 TB cold.
- SSD sizing for the hot working set: 80 TB plus an 11% storage allowance and a 10% metadata/operations allowance, compounded: `80 × 1.11 × 1.10 = 97.68 TB`. Plan approximately **98 TB of SSD capacity**. This treats the allowances as sequential; confirm actual FSx SSD sizing and metadata needs before provisioning.
- Illustrative storage rates: FSx for ONTAP SSD **$0.125/GB-month**, FSx Capacity Pool **$0.0125/GB-month**, and S3 Glacier Deep Archive **$0.00099/GB-month**.
- Deep Archive restore estimate: **$0.0025/GB bulk** or **$0.02/GB standard**. Bulk may take around 48 hours; standard is typically around 12 hours. Check current Region-specific retrieval options, rates, and timing.
- Cost model excludes FSx throughput capacity, HA deployment choice, backups, SnapMirror/operations, S3 requests, DataSync transfer charges, temporary restored-object storage, taxes, and network-specific charges. DataSync charges for 260 TB must be added using the current Region's rate.
- Deep Archive has a 180-day minimum storage duration; deleting or overwriting objects earlier can incur remaining-duration charges.

### Monthly storage comparison

| Scenario | Assumed placement | Approx. monthly storage | Approx. vs. all-SSD |
|---|---|---:|---:|
| **Full lift-and-shift on SSD** | 400 TB × $0.125/GB-month on FSx SSD | **$50,000** | Baseline |
| **Approach 3 reference: all data on FSx, ALL baseline then AUTO** | 97.68 TB provisioned SSD + 320 TB in FSx Capacity Pool | **$16,210** | **$33,790/month (about 68%) lower** |
| **Revised target: archive cold + tier retained data** | 97.68 TB provisioned SSD + 60 TB Capacity Pool + 260 TB S3 Deep Archive | **$13,217** | **$36,783/month (about 74%) lower** |

**Calculation — revised target:**

```text
97,680 GB × $0.125/GB-month   = $12,210/month (provisioned FSx SSD)
60,000 GB × $0.0125/GB-month =     $750/month (FSx Capacity Pool)
260,000 GB × $0.00099/GB-month =   $257/month (S3 Glacier Deep Archive)
Estimated storage total         = $13,217/month
```

The revised target models the retained 140 TB in FSx as 80 TB hot plus 60 TB warm. For those retained FSx volumes, use the planned ALL baseline and switch to AUTO after baseline completion, with cooling days set from workload requirements. This estimate does not guarantee tier placement: validate the policy behavior, SSD provisioning model, tier distribution, metadata/working-set needs, and recall performance in a pilot.

### DataSync, source deletion, and archive retrieval

Use DataSync to transfer the 260 TB cold set to S3 using the supported destination storage class/configuration for Deep Archive in the selected Region; if direct archival transfer is not supported by the chosen configuration, use an approved S3 staging/lifecycle workflow. Include DataSync per-GB charges, S3 requests, and any staging/storage duration in the final estimate. Glacier Deep Archive objects are not directly available as ordinary SMB/NFS files. Before deleting source data, verify transfer completion, file counts and checksums/appropriate integrity evidence, metadata and permissions requirements, business-owner approval, retention controls, and a representative restore test.

| Retrieval event for 260 TB of cold data | Approx. one-time Deep Archive retrieval fee | Additional considerations |
|---|---:|---|
| Retrieve all 260 TB using bulk | **$650** (260,000 GB × $0.0025/GB) | Lowest assumed retrieval fee; allow roughly 48 hours for restore before migration, subject to AWS service conditions. |
| Retrieve all 260 TB using standard | **$5,200** (260,000 GB × $0.02/GB) | Faster assumed restore, roughly 12 hours; still not immediate NAS recall. |
| Retrieve only 1% (2.6 TB) using bulk | **$6.50** | Selective restore example, before request/transfer charges. |

If all 260 TB archived in Deep Archive is later restored and also retained in FSx Capacity Pool, add approximately **$3,250/month** for that 260 TB in Capacity Pool, plus the one-time retrieval, DataSync, request, and temporary-copy charges. Keeping both copies would bring modeled storage to about **$16,467/month** (the all-in-FSx reference storage plus the S3 archive copy). If the archived source is restored only temporarily and the S3 archive remains the system of record, include temporary storage and transfer costs for the restore period instead.

### Recommendation

For the revised placement, the storage-only estimate is approximately **$13,217/month**: about **98 TB provisioned SSD** for the 80 TB hot working set, **60 TB FSx Capacity Pool** for warm data, and **260 TB S3 Glacier Deep Archive** for cold data. This is roughly **$36,783/month (74%) below** the illustrative all-SSD baseline and about **$2,993/month below** the all-in-FSx Approach 3 reference, before DataSync and other excluded charges.

Use the archive path only for data owners confirm can tolerate Deep Archive restore lead times and a separate retrieval workflow. Budget the additional **$650 bulk / $5,200 standard** retrieval charge if the full cold dataset must be restored, plus DataSync, requests, temporary storage, and operational effort. Keep the 260 TB on the source until the archive copy and restore path are validated and deletion is approved.
