# Vulnerability Patch Prioritization with CVSS, EPSS and KEV Quiz

1. Which first: a KEV-listed 6.1 on an internet-exposed server, or a non-KEV 9.8 on an internal server?
   - A) The 6.1
   - B) The 9.8
   - C) Only both at once
   - D) Undecidable without EPSS

<details>
<summary>Show Answer</summary>

**Answer: A) The 6.1**

**Explanation:**
Exploitation is confirmed and attackers can reach it directly.

</details>

2. Why score with CVSS as of each date?
   - A) To match EPSS units
   - B) Current scores may include post-KEV analysis
   - C) Old scores are always higher
   - D) NVD deletes them

<details>
<summary>Show Answer</summary>

**Answer: B) Current scores may include post-KEV analysis**

**Explanation:**
NVD prioritizes analyzing KEV entries.

</details>

3. Correct reading of 112 vs 101 (p=0.33)?
   - A) EPSS is clearly better
   - B) Both caught the same CVEs
   - C) No difference can be claimed
   - D) CVSS is clearly better

<details>
<summary>Show Answer</summary>

**Answer: C) No difference can be claimed**

**Explanation:**
Only 54 were caught by both, and the gap is within chance.

</details>

4. The largest gap in monthly ordering?
   - A) CVSS has decimals
   - B) EPSS changes daily
   - C) KEV is paid
   - D) About half were not yet published

<details>
<summary>Show Answer</summary>

**Answer: D) About half were not yet published**

**Explanation:**
251 of 494 were unpublished at ordering time.

</details>

5. What should the script do if the KEV download fails?
   - A) Mark as unknown
   - B) Treat all as not listed
   - C) Rank by CVSS as final
   - D) Exit 0

<details>
<summary>Show Answer</summary>

**Answer: A) Mark as unknown**

**Explanation:**
"Not listed" and "unknown" must stay distinct.

</details>

[Back to the document](../../security/25-patch-prioritization.md)
