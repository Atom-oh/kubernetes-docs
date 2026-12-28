# Failover for Self-Managed Databases on EC2 with EBS Multi-AZ Volumes Quiz

1. The primary instance dies. What does the Multi-AZ volume do by itself?
   - A) Fails over automatically
   - B) Starts the database
   - C) Changes DNS
   - D) Keeps data in the other AZ; you must call failover

<details>
<summary>Show Answer</summary>

**Answer: D) Keeps data in the other AZ; you must call failover**

**Explanation:**
You implement the `FailoverVolumes` call.

</details>

2. What mainly determines M's RTO?
   - A) Crash recovery of remaining redo/WAL
   - B) Volume failover time
   - C) DNS TTL only
   - D) Instance type name

<details>
<summary>Show Answer</summary>

**Answer: A) Crash recovery of remaining redo/WAL**

**Explanation:**
84–90% of the gap was recovery.

</details>

3. How should `SourceActiveAvailabilityZone` be set?
   - A) Leave empty
   - B) Pin the primary's original AZ in configuration
   - C) Read DescribeVolumes each time
   - D) The standby AZ

<details>
<summary>Show Answer</summary>

**Answer: B) Pin the primary's original AZ in configuration**

**Explanation:**
Re-reading it can flip the volume back.

</details>

4. Why is a TCP check insufficient for PostgreSQL?
   - A) Firewalls always block it
   - B) The port changes
   - C) It listens while rejecting connections during shutdown
   - D) It does not use TCP

<details>
<summary>Show Answer</summary>

**Answer: C) It listens while rejecting connections during shutdown**

**Explanation:**
Check at protocol level.

</details>

5. What does fencing not do in a false failover?
   - A) Blocking old primary I/O
   - B) Preventing divergence
   - C) Writes on the new primary
   - D) Cutting client connections to the old primary

<details>
<summary>Show Answer</summary>

**Answer: D) Cutting client connections to the old primary**

**Explanation:**
Client timeouts are needed.

</details>

[Back to the document](../../storage/03-ebs-multi-az-db-failover.md)
