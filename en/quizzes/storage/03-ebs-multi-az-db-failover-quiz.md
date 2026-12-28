# Failover for Self-Managed Databases on EC2 with EBS Multi-AZ Volumes Quiz

1. The primary instance dies. What does the Multi-AZ volume do by itself?
   - A) Keeps data in the other AZ; you must call failover
   - B) Fails over automatically
   - C) Starts the database
   - D) Changes DNS

<details>
<summary>Show Answer</summary>

**Answer: A) Keeps data in the other AZ; you must call failover**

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
   - A) Pin the primary's original AZ in configuration
   - B) Read DescribeVolumes each time
   - C) The standby AZ
   - D) Leave empty

<details>
<summary>Show Answer</summary>

**Answer: A) Pin the primary's original AZ in configuration**

**Explanation:**
Re-reading it can flip the volume back.

</details>

4. Why is a TCP check insufficient for PostgreSQL?
   - A) It listens while rejecting connections during shutdown
   - B) It does not use TCP
   - C) Firewalls always block it
   - D) The port changes

<details>
<summary>Show Answer</summary>

**Answer: A) It listens while rejecting connections during shutdown**

**Explanation:**
Check at protocol level.

</details>

5. What does fencing not do in a false failover?
   - A) Cutting client connections to the old primary
   - B) Blocking old primary I/O
   - C) Preventing divergence
   - D) Writes on the new primary

<details>
<summary>Show Answer</summary>

**Answer: A) Cutting client connections to the old primary**

**Explanation:**
Client timeouts are needed.

</details>

[Back to the document](../../storage/03-ebs-multi-az-db-failover.md)
