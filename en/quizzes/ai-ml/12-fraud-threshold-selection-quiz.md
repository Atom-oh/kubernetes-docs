# Choosing a Fraud Detection Threshold by Error Cost Quiz

1. Why is accuracy useless when fraud is very rare?
   - A) Passing everything scores 99.88%, so models are not distinguished
   - B) Accuracy cannot be computed
   - C) It is always zero
   - D) It is always 50%

<details>
<summary>Show Answer</summary>

**Answer: A) Passing everything scores 99.88%, so models are not distinguished**

**Explanation:**
Count missed fraud and false blocks separately.

</details>

2. What happens to the minimum-cost threshold as `C_miss / C_block` grows?
   - A) It is always 0.5
   - B) It falls (blocks more)
   - C) It rises
   - D) It never changes

<details>
<summary>Show Answer</summary>

**Answer: B) It falls (blocks more)**

**Explanation:**
0.960 at 1x, 0.0002 at 1,000x.

</details>

3. What should happen to the threshold when a new model is deployed?
   - A) Reset to 0.5
   - B) Nothing, it adapts itself
   - C) Version it together with the model
   - D) Keep the old value

<details>
<summary>Show Answer</summary>

**Answer: C) Version it together with the model**

**Explanation:**
Changing only the seed moved it from 0.095 to 0.160.

</details>

4. What do you need before judging the benefit of human review?
   - A) Add more trees
   - B) Add GPUs
   - C) Recompute accuracy
   - D) Measure reviewer accuracy

<details>
<summary>Show Answer</summary>

**Answer: D) Measure reviewer accuracy**

**Explanation:**
At an assumed 90% the gain almost vanished.

</details>

[Back to the document](../../ai-ml/12-fraud-threshold-selection.md)
