# Cutover & Rollback Plan

Go/No-Go checklist, cutover sequence, and on-premises NetApp rollback procedure.

## Go / No-Go Checklist

Before initiating the final cutover, validate the following:

### SnapMirror Health Checks

- [ ] All SnapMirror relationships are healthy.
- [ ] Latest SnapMirror update has completed successfully.
- [ ] Replication lag is within the expected threshold.
- [ ] If SnapMirror is scheduled every hour, lag does not exceed one replication interval.
- [ ] No failed or pending SnapMirror transfers.
- [ ] Final pre-cutover SnapMirror update completes successfully.

### Data Validation

- [ ] Volume count on FSx for ONTAP matches the source AFF cluster.
- [ ] Critical datasets have been validated by application owners.
- [ ] Spot checks confirm files and directories are accessible.
- [ ] Capacity and utilization are verified on the destination.

### NFS Validation

- [ ] Export policies are configured and validated.
- [ ] Required client subnets and hosts are added to export policies.
- [ ] UNIX users, groups, and permissions are validated.
- [ ] NFS mounts from test servers are successful.
- [ ] Read/write testing has been completed.

### CIFS / SMB Validation

- [ ] CIFS shares have been created successfully.
- [ ] Share names match the source environment.
- [ ] Share permissions and NTFS ACLs have been validated.
- [ ] Required AD integration is healthy.
- [ ] DFS namespace mappings, if applicable, have been validated.
- [ ] Test client access has been completed successfully.

### Multiprotocol Validation

- [ ] Name mapping configuration is identical to the source environment.
- [ ] UNIX-to-Windows and Windows-to-UNIX name mappings are validated.
- [ ] Multiprotocol workloads have completed successful read/write tests.

### Network Validation

- [ ] Required security groups are configured.
- [ ] Required firewall rules are in place.
- [ ] DNS records are validated.
- [ ] Routing is verified from all application networks.
- [ ] NFS ports are confirmed open.
- [ ] SMB/CIFS ports are confirmed open.
- [ ] Connectivity testing from representative application servers is successful.

### Operational Readiness

- [ ] Application owners are engaged and available during cutover.
- [ ] Rollback plan is reviewed and approved.
- [ ] Technical bridge and escalation contacts are available.
- [ ] Change approval is active.
- [ ] Business sign-off has been obtained.

### Go Decision

Proceed to cutover only if all validations pass, replication is healthy, application connectivity is confirmed, and the final SnapMirror update succeeds.
