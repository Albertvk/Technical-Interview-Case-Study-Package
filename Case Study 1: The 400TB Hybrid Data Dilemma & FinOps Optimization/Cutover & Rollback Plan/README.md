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

### Rollback Procedure

If a rollback decision is made after cutover, my first step would be to assess the current state of the environment before redirecting traffic back to the on-premises NetApp AFF cluster.

I would coordinate with the application owners to stop all application access and ensure no active user sessions are connected to the FSx for ONTAP environment. Next, I would analyze the access patterns and determine whether any new writes, file modifications, or metadata changes have occurred on FSx since the cutover. This step is critical because once clients start using FSx for ONTAP, the destination becomes the production source of truth.

If data changes have occurred on FSx for ONTAP, I would establish a reverse SnapMirror relationship from FSx for ONTAP back to the on-premises NetApp AFF cluster and synchronize the delta changes to ensure no user data is lost during rollback. Once the reverse replication completes successfully and data consistency has been validated, I would proceed with redirecting clients back to the source environment.

The next step would be to revert any namespace changes made during cutover, including DNS updates, DFS referrals, application configuration changes, mount targets, and network paths. For NFS workloads, I would remount the NAS volumes and restore the original junction paths. For SMB/CIFS workloads, I would ensure DFS namespaces, share mappings, and access paths point back to the on-premises storage.

After traffic has been redirected, I would validate application functionality, file accessibility, permissions, and user access. Finally, I would obtain confirmation from the application owners that services are operating normally before formally declaring the rollback successful.
