# Setting a CPU Target Tracking Threshold by Measurement Quiz

1. What determines the CPU target?
   - A) Instance price only
   - B) vCPU count only
   - C) Memory size
   - D) Latency limit, time to new capacity, growth rate

<details>
<summary>Show Answer</summary>

**Answer: D) Latency limit, time to new capacity, growth rate**

**Explanation:**
The same server ranged 49–80%.

</details>

2. What is an Intel m7i vCPU?
   - A) An SMT thread
   - B) A physical core
   - C) A socket
   - D) A NUMA node

<details>
<summary>Show Answer</summary>

**Answer: A) An SMT thread**

**Explanation:**
A Graviton vCPU is a physical core.

</details>

3. With 1-minute metrics, what dominated the wait?
   - A) Application build
   - B) Detection (alarm) time
   - C) Instance boot
   - D) DNS

<details>
<summary>Show Answer</summary>

**Answer: B) Detection (alarm) time**

**Explanation:**
Alarm to first response took 12–20 s.

</details>

4. What left the alarm in INSUFFICIENT_DATA?
   - A) An empty group
   - B) Detailed monitoring cost
   - C) Choosing the OpenTelemetry metric name
   - D) A low TargetValue

<details>
<summary>Show Answer</summary>

**Answer: C) Choosing the OpenTelemetry metric name**

**Explanation:**
Check alarm state.

</details>

5. What else must be verified in a load generator?
   - A) Mean response size
   - B) TLS version
   - C) Number of regions
   - D) Whether requests left on schedule

<details>
<summary>Show Answer</summary>

**Answer: D) Whether requests left on schedule**

**Explanation:**
CPU headroom was not enough.

</details>

[Back to the document](../../autoscaling/04-cpu-target-tracking-threshold.md)
