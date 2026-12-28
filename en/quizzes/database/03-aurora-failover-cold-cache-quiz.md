# Buffer Cache and Cluster Cache Management After Aurora PostgreSQL Failover Quiz

1. What does checking only write success miss in a failover drill?
   - A) Latency and failures from a cold cache
   - B) Storage capacity
   - C) IAM policy
   - D) The parameter group name

<details>
<summary>Show Answer</summary>

**Answer: A) Latency and failures from a cold cache**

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
   - A) It may not warm while status reads 100%
   - B) The cluster stops
   - C) It is fixed automatically
   - D) CCM changes the tier

<details>
<summary>Show Answer</summary>

**Answer: A) It may not warm while status reads 100%**

**Explanation:**
Check pg_buffercache on the reader.

</details>

4. By the h⁸ calculation, roughly what hit ratio is needed for p50?
   - A) 91.7%
   - B) 50%
   - C) 75%
   - D) 99.99%

<details>
<summary>Show Answer</summary>

**Answer: A) 91.7%**

**Explanation:**
It solves h⁸ = 0.5.

</details>

5. With CCM on and a reader serving another table, what happened?
   - A) Smaller initial hit but recovery barely faster
   - B) Immediate recovery
   - C) Failover failed
   - D) The writer did not change

<details>
<summary>Show Answer</summary>

**Answer: A) Smaller initial hit but recovery barely faster**

**Explanation:**
Cache contention appears to be the cause.

</details>

[Back to the document](../../database/03-aurora-failover-cold-cache.md)
