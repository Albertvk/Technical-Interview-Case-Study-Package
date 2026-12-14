# Executive Summary

The organization is executing a large-scale data center exit involving the migration of 400 TB of unstructured data distributed across 300+ NetApp volumes from an on-premises NetApp AFF cluster to AWS FSx for NetApp ONTAP. The project must satisfy two competing business objectives:

**IT Operations Mandate:** Complete the migration with near-zero downtime and perform the final cutover within a 4-hour maintenance window to minimize the impact on global engineering teams.

**FinOps Mandate:** Avoid a traditional lift-and-shift migration because up to 60% of the data may be inactive or cold data that has not been accessed in more than three years. The business does not want to incur unnecessary FSx SSD storage costs for dormant datasets.

To address these requirements, my first step would be to conduct a detailed storage assessment and classify the data into Hot, Warm, and Cold categories.

## Classification

| Classification | Criteria |
|---|---|
| Hot Data | Accessed within the last 12 months |
| Warm Data | Not accessed for 1 to 3 years |
| Cold Data | Not accessed for more than 3 years |

This classification would be validated through NetApp analytics, storage assessment tools, and business owner reviews rather than relying solely on file timestamps.

Since the environment contains more than 300 volumes, I would implement a wave-based migration strategy. This approach reduces risk, simplifies troubleshooting, enables validation between phases, and improves overall migration control.

## Approach 1: Archive Cold Data Before Migrating to FSx for ONTAP

### Solution Overview

In this approach, I would identify and separate cold data before migration.

### Implementation Steps

1. Perform data assessment and identify cold datasets.
2. Create an Amazon S3 landing zone with appropriate security controls and lifecycle policies.
3. Migrate cold data from the on-premises AFF cluster to Amazon S3.
4. Configure lifecycle policies to transition data into S3 Glacier Deep Archive.
5. Obtain stakeholder approval and validation.
6. Remove archived datasets from the source AFF environment.
7. Deploy AWS FSx for ONTAP.
8. Configure Cluster Peering and SVM Peering.
9. Establish SnapMirror relationships for Hot and Warm datasets only.
10. Configure destination volumes with the AUTO tiering policy.
11. Complete baseline replication, incremental synchronization, and final cutover.

### Benefits

- Significant reduction in data migrated to FSx.
- Potentially reduces migration footprint from 400 TB to approximately 160 TB.
- Maximum FinOps savings.
- Glacier Deep Archive provides the lowest long-term retention cost.
- Lower FSx storage requirements.

### Challenges

- Additional migration phase before the actual migration.
- More complex architecture.
- Additional DataSync infrastructure and operational overhead.
- Metadata scanning may create load on the AFF cluster.
- Archived data retrieval can take hours.
- Loss of native NAS access patterns for archived datasets.
- Additional stakeholder coordination required.

## Approach 2: Migrate Everything to FSx Using AUTO Tiering

### Solution Overview

This approach prioritizes migration simplicity and operational continuity.

### Implementation Steps

1. Deploy AWS FSx for ONTAP.
2. Configure Cluster and SVM Peering.
3. Establish SnapMirror relationships.
4. Migrate all 400 TB through phased migration waves.
5. Configure volumes with the AUTO tiering policy.
6. Set appropriate cooling days based on business requirements.
7. Execute incremental synchronizations.
8. Perform final cutover during the maintenance window.
9. After migration, analyze data usage and archive approved cold datasets to Glacier Deep Archive.

### Benefits

- Simplest architecture.
- Lowest migration risk.
- Proven NetApp-to-NetApp migration approach.
- Consistent NAS experience.
- No application changes.
- Cold data remains transparently accessible.
- Capacity Pool automatically reduces SSD consumption by moving inactive blocks to lower-cost storage.

### Challenges

- Higher storage costs than immediate archival.
- Some inactive data remains in FSx.
- FinOps savings are realized gradually rather than upfront.

## Approach 3: Baseline with ALL Tiering, Then Switch to AUTO

### Solution Overview

This approach is designed to balance migration simplicity with aggressive cost optimization.

### Implementation Steps

1. Deploy AWS FSx for ONTAP.
2. Configure Cluster Peering and SVM Peering.
3. Establish SnapMirror relationships for all migration waves.
4. Configure destination volumes with the ALL tiering policy during the baseline migration.
5. Complete the baseline SnapMirror transfer so that the majority of the migrated data is immediately moved to the lower-cost Capacity Pool storage tier.
6. After the baseline transfer completes, change the tiering policy to AUTO.
7. Configure appropriate cooling days based on business requirements.
8. Continue incremental SnapMirror updates and synchronization cycles.
9. New and actively changing data will initially reside on the SSD performance tier and later move to the Capacity Pool based on the configured cooling period.
10. Execute final cutover within the 4-hour maintenance window.

### Benefits

- Faster realization of FinOps savings.
- Significant reduction in SSD storage consumption immediately after migration.
- Simple NetApp-to-NetApp migration architecture.
- No requirement to build a separate archival solution before migration.
- All data remains accessible through FSx for ONTAP.
- No changes to user access patterns or application architecture.
- Easier operational management compared to maintaining both FSx and Glacier workflows during migration.

### Design Considerations

In this model, historical and infrequently accessed data is stored in the FSx Capacity Pool from the beginning. While data remains accessible transparently through the file system, accessing blocks residing in the Capacity Pool may introduce additional recall latency compared to SSD-based access.

For workloads where older data is rarely accessed, this latency may be acceptable and provides substantial cost benefits. However, application owners and business stakeholders should validate whether the expected performance aligns with user requirements before adopting this approach.

### Challenges

- Frequently accessed historical data may experience higher read latency if residing in the Capacity Pool.
- Not ideal for highly latency-sensitive workloads.
- Requires application validation and performance testing.
- Potential user perception of slower access to older data.

## Recommended Approach

My preferred approach would be Approach 3 - Baseline with ALL Tiering followed by AUTO Tiering.

This approach provides the best balance between operational continuity, cost optimization, and migration simplicity.

The migration can leverage SnapMirror for a near-zero downtime cutover while immediately reducing SSD storage consumption by placing historical data into the Capacity Pool during the baseline transfer. Once the baseline is complete, switching to AUTO allows newly written and actively used data to remain performance-optimized while inactive data continues to tier automatically over time.

This approach avoids the complexity of identifying and relocating cold data before migration, maintains a consistent NAS experience for users, minimizes migration risk, and delivers meaningful FinOps savings from the start of the project.

By executing the migration in controlled waves and using SnapMirror incremental updates, the organization can successfully achieve the 4-hour cutover objective while balancing both IT Operations and FinOps requirements.
