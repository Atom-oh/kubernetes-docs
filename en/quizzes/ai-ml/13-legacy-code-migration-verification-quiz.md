# Verifying Output Equivalence of AI-Migrated Legacy Code Quiz

1. What is the reference for equivalence?
   - A) The AI-written requirements document
   - B) Comments in the new code
   - C) A reviewer AI opinion
   - D) The output of running the original

<details>
<summary>Show Answer</summary>

**Answer: D) The output of running the original**

**Explanation:**
The document and code can share a mistake.

</details>

2. What does 0-1 give in unsigned `PIC 9` under the same compiler?
   - A) 1
   - B) -1
   - C) 9
   - D) 0

<details>
<summary>Show Answer</summary>

**Answer: A) 1**

**Explanation:**
There is no place to store the sign.

</details>

3. How do you avoid byte differences in untouched fields?
   - A) Compare after trimming
   - B) Keep the read record and overwrite only changed fields
   - C) Parse every field as double
   - D) Exclude the report from comparison

<details>
<summary>Show Answer</summary>

**Answer: B) Keep the read record and overwrite only changed fields**

**Explanation:**
Reparsing and reformatting changes the representation.

</details>

4. What does passing all 200 ordinary inputs mean?
   - A) The document is correct
   - B) Compiler options do not matter
   - C) Boundary behavior is still unverified
   - D) It is fully equivalent

<details>
<summary>Show Answer</summary>

**Answer: C) Boundary behavior is still unverified**

**Explanation:**
The same programs failed on boundary inputs.

</details>

[Back to the document](../../ai-ml/13-legacy-code-migration-verification.md)
