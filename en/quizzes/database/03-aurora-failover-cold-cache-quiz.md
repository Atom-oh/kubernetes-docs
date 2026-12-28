# Buffer Cache and Cluster Cache Management After Aurora PostgreSQL Failover Quiz

1. What does checking only write success miss in a failover drill?
   - A) Storage capacity
   - B) IAM policy
   - C) The parameter group name
   - D) Latency and failures from a cold cache

<details>
<summary>Show Answer</summary>

**Answer: D) Latency and failures from a cold cache**

**Explanation:**
Writes returned in 0.5 s but p50 took 118 s.

</details>

2. Which is a CCM designated-reader condition?
   - A) One tier-0 reader with the writer's class and size
   - B) Several tier-0 readers
   - C) A smaller instance
   - D) Tier 15

<details>
<summary>Show Answer</summary>

**Answer: A) One tier-0 reader with the writer's class and size**

**Explanation:**
These are the documented conditions.

</details>

3. What was observed with slightly smaller `shared_buffers`?
   - A) CCM changes the tier
   - B) It may not warm while status reads 100%
   - C) The cluster stops
   - D) It is fixed automatically

<details>
<summary>Show Answer</summary>

**Answer: B) It may not warm while status reads 100%**

**Explanation:**
Check pg_buffercache on the reader.

</details>

4. By the h⁸ calculation, roughly what hit ratio is needed for p50?
   - A) 75%
   - B) 99.99%
   - C) 91.7%
   - D) 50%

<details>
<summary>Show Answer</summary>

**Answer: C) 91.7%**

**Explanation:**
It solves h⁸ = 0.5.

</details>

5. With CCM on and a reader serving another table, what happened?
   - A) Immediate recovery
   - B) Failover failed
   - C) The writer did not change
   - D) Smaller initial hit but recovery barely faster

<details>
<summary>Show Answer</summary>

**Answer: D) Smaller initial hit but recovery barely faster**

**Explanation:**
The cause of the slow recovery was not established. Cache contention appears to explain only why the reader cache was 73% full.

</details>

[Back to the document](../../database/03-aurora-failover-cold-cache.md)
