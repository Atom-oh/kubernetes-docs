# Guarantee Scope of Formally Verified VM Isolation Quiz

1. A colleague says 1 billion random operations is as good as a proof. What do you check first?
   - A) The range of inputs and configurations the test draws
   - B) The CPU generation used
   - C) The compiler optimization level
   - D) The size of the test log

<details>
<summary>Show Answer</summary>

**Answer: A) The range of inputs and configurations the test draws**

**Explanation:**
A test fixed at 4 VMs can never reach a defect that shows only at the 256th VM, however many operations run.

</details>

2. The verifier says `13 verified, 0 errors`, yet a new VM reads the old data. What can cause this?
   - A) The test seeds are equal
   - B) The specification does not say "zero-filled"
   - C) Verus does not check loops
   - D) The number of VMs exceeds the `forall` range

<details>
<summary>Show Answer</summary>

**Answer: B) The specification does not say "zero-filled"**

**Explanation:**
The verifier checks only the specification that was written.

</details>

3. Which statement is true when the body of an `external_body` function differs from its contract?
   - A) The Rust compiler reports the difference
   - B) It panics at run time
   - C) Default settings report nothing; `--no-cheating` rejects the marker itself
   - D) Verus checks the body and always fails

<details>
<summary>Show Answer</summary>

**Answer: C) Default settings report nothing; `--no-cheating` rejects the marker itself**

**Explanation:**
The contract is assumed without reading the body; a test that actually calls the path is needed.

</details>

4. Why can this Verus model not address the timing channel?
   - A) The page is too small
   - B) There are only two VMs
   - C) `decreases` is wrong
   - D) The model has no notion of time

<details>
<summary>Show Answer</summary>

**Answer: D) The model has no notion of time**

**Explanation:**
Only value changes are modeled, so properties about duration cannot be expressed.

</details>

5. Which property is not among those the whitepaper names?
   - A) availability
   - B) confidentiality
   - C) memory safety
   - D) functional correctness

<details>
<summary>Show Answer</summary>

**Answer: A) availability**

**Explanation:**
There is no guarantee in the listed properties that the server never stops.

</details>

[Back to the document](../../security/21-verified-vm-isolation.md)
