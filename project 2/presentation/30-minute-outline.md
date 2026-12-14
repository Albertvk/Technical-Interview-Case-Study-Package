# 30-Minute Presentation Outline

1. **0-3 min — Executive summary**
   - 400 TB, 300 volumes, 60% cold candidate, five-day preparation, four-hour cutover.

2. **3-7 min — Cold classification**
   - Hot <1 year, warm 1-3 years, cold 3+ years.
   - Source snapshots, bounded concurrent metadata scan, exception policy, cold manifest.

3. **7-12 min — Architecture**
   - NetApp -> SnapMirror -> FSx hot/warm.
   - NetApp -> DataSync -> S3 cold archive.
   - Direct Connect and private DNS.

4. **12-16 min — Engine decision**
   - SnapMirror versus DataSync table.
   - 1/10/20 Gbps calculations.
   - Hybrid recommendation and mitigation.

5. **16-20 min — FinOps**
   - Full lift-and-shift versus tiered monthly estimate.
   - Cost exclusions and retrieval policy.

6. **20-24 min — Cutover and rollback**
   - Freeze, final update, GO/NO-GO, DNS switch, smoke test.
   - Exact rollback and target-write reconciliation.

7. **24-27 min — Data integrity**
   - Relationship state, manifests, namespace/bytes, stratified checksums.

8. **27-29 min — Automation**
   - 30 concurrent prechecks, R/A/G status, overall decision, CSV/JSON reports.

9. **29-30 min — Decision and open risks**
   - approve 20 Gbps Direct Connect, staged rehearsal, and source rollback window.
