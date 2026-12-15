# 11. WAF Rule Engineering: Rule Anatomy, OWASP CRS and AWS WAF Tuning Quiz

> **Last Updated**: December 15, 2026

Return to the [workbook](../../../networking/expert/11-waf-rule-engineering.md).
Choose one answer per question and explain which rule in the workbook supports it.
These are design reasoning exercises, not claims that a rule was deployed or a request was sent.

1. A rule looks for a single quote in a query argument, and the value it inspects has been URL-decoded exactly once in total (engine plus transformations). The application behind it decodes the value twice. What happens to the input `%2527`?
   - A) The rule matches, because URL decoding always repeats until no `%` remains.
   - B) The rule sees `%27` and does not match, while the application ends up with `'`: the rule is evaded.
   - C) The rule rejects the request because `%25` is invalid.

<details>
<summary>Show Answer</summary>

**Answer: B) The rule sees `%27` and does not match, while the application ends up with `'`: the rule is evaded.**

**Explanation:** `%25` is the encoded percent sign, so one decode turns `%2527` into `%27` and a second decode turns it into `'`. A rule must normalise the way the application does. Decoding more times than the application can also create false positives, which is why Coraza warns against decoding twice unless you intend to.

</details>

2. A rule should detect `<` hidden in `%26lt%3B`. Which transformation order finds it?
   - A) `URL_DECODE` first, then `HTML_ENTITY_DECODE`.
   - B) `HTML_ENTITY_DECODE` first, then `URL_DECODE`.
   - C) Either order, because transformations are commutative.

<details>
<summary>Show Answer</summary>

**Answer: A) `URL_DECODE` first, then `HTML_ENTITY_DECODE`.**

**Explanation:** URL decoding produces `&lt;`, and entity decoding then produces `<`. In the reverse order the entity decoder finds no entity, and the URL decoder leaves `&lt;`. AWS WAF applies transformations from the lowest `Priority` to the highest, and SecLang applies `t:` actions in the order written.

</details>

3. CRS rule 942100 has the action `block`, yet in a default CRS installation it does not stop the request by itself. Why?
   - A) `block` performs the disruptive action from `SecDefaultAction`, which `crs-setup.conf.example` sets to `pass`; the rule adds to the anomaly score and rule 949110 later uses `deny`.
   - B) `block` only works in phase 5.
   - C) CRS rules are always in `DetectionOnly` mode.

<details>
<summary>Show Answer</summary>

**Answer: A) `block` performs the disruptive action from `SecDefaultAction`, which `crs-setup.conf.example` sets to `pass`; the rule adds to the anomaly score and rule 949110 later uses `deny`.**

**Explanation:** This is anomaly scoring. Detection rules log and add points with `setvar`. The blocking evaluation in `REQUEST-949-BLOCKING-EVALUATION.conf` compares the total with the inbound threshold in phase 2 and denies if it is reached. Phase 5 is the logging phase and cannot block.

</details>

4. With CRS defaults, which set of inbound matches is denied?
   - A) One `WARNING` match.
   - B) One `WARNING` and one `NOTICE` match.
   - C) One `NOTICE` match.

<details>
<summary>Show Answer</summary>

**Answer: B) One `WARNING` and one `NOTICE` match.**

**Explanation:** The default inbound threshold is 5. `WARNING` adds 3 and `NOTICE` adds 2, so together they reach 5, and the request is denied because the comparison is "greater than or equal". One `WARNING` (3) or one `NOTICE` (2) alone stays below 5. One `CRITICAL` (5) alone is enough, which is why 942100 behaves like an immediate block.

</details>

5. A team wants to try PL2 without blocking anything new. Which setting does that in CRS v4?
   - A) Raise `tx.blocking_paranoia_level` to 2 and the inbound threshold to 10.
   - B) Remove all PL1 rules and enable PL2.
   - C) Keep `tx.blocking_paranoia_level` at 1 and set `tx.detection_paranoia_level` to 2, so the PL2 rules run and log but do not count towards the threshold.

<details>
<summary>Show Answer</summary>

**Answer: C) Keep `tx.blocking_paranoia_level` at 1 and set `tx.detection_paranoia_level` to 2, so the PL2 rules run and log but do not count towards the threshold.**

**Explanation:** The CRS documentation calls this the executing paranoia level. Rules above the blocking level are executed but never count towards the threshold. The team tunes those rules' false positives with exclusions, then raises the blocking level. CRS calls raising the threshold to tolerate false positives bad practice.

</details>

6. A CRS operator needs a **runtime** exclusion (`ctl:ruleRemoveTargetById`) and a **configure-time** exclusion (`SecRuleRemoveById`). Where does each go?
   - A) Both go in `crs-setup.conf`.
   - B) The runtime exclusion goes in `REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf`, before CRS; the configure-time exclusion goes in `RESPONSE-999-EXCLUSION-RULES-AFTER-CRS.conf`, after CRS.
   - C) The runtime exclusion goes after CRS, and the configure-time exclusion goes before CRS.

<details>
<summary>Show Answer</summary>

**Answer: B) The runtime exclusion goes in `REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf`, before CRS; the configure-time exclusion goes in `RESPONSE-999-EXCLUSION-RULES-AFTER-CRS.conf`, after CRS.**

**Explanation:** A runtime exclusion is a `SecRule` that must run before the rule it changes. A configure-time directive can remove a rule only after the rule has been defined, which is why Coraza says `SecRuleRemoveById` must come after the `Include` that loads the rules.

</details>

7. Rule 942100 flags the legitimate field `json.query` on `/api/search`. Which change removes the least protection?
   - A) `SecRuleRemoveById 942100`.
   - B) `SecRuleUpdateTargetById 942100 "!ARGS:json.query"`.
   - C) A runtime rule that, for the path `/api/search` only, applies `ctl:ruleRemoveTargetById=942100;ARGS:json.query`.

<details>
<summary>Show Answer</summary>

**Answer: C) A runtime rule that, for the path `/api/search` only, applies `ctl:ruleRemoveTargetById=942100;ARGS:json.query`.**

**Explanation:** Option A removes the rule everywhere, and option B removes the field from the rule on every path. Option C removes one variable from one rule on one path, so every other field and path keeps 942100. It still leaves residual risk in that field, which the regression corpus must record.

</details>

8. Why does a JSON field such as `query` not appear as an argument at all in some SecLang setups?
   - A) SecLang cannot inspect JSON.
   - B) The JSON body processor is not used implicitly: a rule such as ModSecurity's recommended rule 200001 must set `ctl:requestBodyProcessor=JSON` for `application/json`, and CRS's own initialization rules cover only `application/x-amz-json-*` and `+json` types.
   - C) JSON arguments are only available in phase 1.

<details>
<summary>Show Answer</summary>

**Answer: B) The JSON body processor is not used implicitly: a rule such as ModSecurity's recommended rule 200001 must set `ctl:requestBodyProcessor=JSON` for `application/json`, and CRS's own initialization rules cover only `application/x-amz-json-*` and `+json` types.**

**Explanation:** Coraza documents that the JSON and XML processors are never used implicitly. Body arguments exist in phase 2, not phase 1. The variable name to use in an exclusion is the one your engine logs; Coraza names JSON values `json.` plus the key path.

</details>

9. You add a scope-down statement to `AWSManagedRulesSQLiRuleSet` that excludes `/api/search`. What happens to a request to `/api/search`?
   - A) It is treated as not matching the whole rule group, so none of the SQL database rules, including the header, cookie and query-argument rules, inspect it.
   - B) Only `SQLi_BODY` is skipped for it.
   - C) The scope-down statement applies its own transformations and then the group inspects the transformed request.

<details>
<summary>Show Answer</summary>

**Answer: A) It is treated as not matching the whole rule group, so none of the SQL database rules, including the header, cookie and query-argument rules, inspect it.**

**Explanation:** A scope-down statement only selects which requests reach the group. It does not pass its transformations on to the group and cannot change how the group inspects. That makes it too wide a fix for one JSON field.

</details>

10. In a `RuleActionOverrides` entry you write `"Name": "SQLI_BODY"` instead of `SQLi_BODY`. What does AWS WAF do?
   - A) It rejects the web ACL update with a validation error.
   - B) It silently ignores the override for a managed rule group, so `SQLi_BODY` keeps blocking.
   - C) It matches the name case-insensitively and applies the override.

<details>
<summary>Show Answer</summary>

**Answer: B) It silently ignores the override for a managed rule group, so `SQLi_BODY` keeps blocking.**

**Explanation:** Rule names in overrides are case-sensitive. For managed rule groups, AWS WAF silently ignores an override with an invalid name; only customer-owned rule groups fail the update. Copy the name from the documentation and confirm the override in the logs (`overriddenAction`).

</details>

11. Which AWS WAF design is closest to CRS anomaly scoring?
   - A) A `SqliMatchStatement` with `SensitivityLevel` set to `HIGH`.
   - B) A rate-based rule with a limit of 5.
   - C) Rules in Count that add labels, followed by a rule that uses `LabelMatchStatement` with And, Or and Not; this gives boolean combinations, not a score with a threshold.

<details>
<summary>Show Answer</summary>

**Answer: C) Rules in Count that add labels, followed by a rule that uses `LabelMatchStatement` with And, Or and Not; this gives boolean combinations, not a score with a threshold.**

**Explanation:** AWS WAF has no anomaly score. Labels from earlier rules can be combined, but "any two of five weak signals" has to be written out as explicit combinations. Sensitivity changes one statement's detection, and a rate-based rule counts requests, not signals.

</details>

12. Estimate the WCUs of one `SqliMatchStatement` at `LOW` on `JsonBody` with the transformations `URL_DECODE` and `HTML_ENTITY_DECODE`, and name the authoritative check.
   - A) 60 (base 20, doubled for JSON body to 40, plus 10 per transformation); confirm with `CheckCapacity`.
   - B) 20, because transformations are free.
   - C) 200, because SQL injection always costs as much as the managed group.

<details>
<summary>Show Answer</summary>

**Answer: A) 60 (base 20, doubled for JSON body to 40, plus 10 per transformation); confirm with `CheckCapacity`.**

**Explanation:** The developer guide gives a base of 20 at `LOW` (30 at `HIGH`), doubles the base for JSON body, and adds 10 per text transformation. The 200 WCU figure is the managed SQL database group's fixed capacity. The real total can be lower because AWS WAF may count shared transformations once, so `CheckCapacity` is the number to trust.

</details>

13. Your regression corpus for an exclusion of `json.query` on `/api/search` passes the benign request. Which additional case documents what the exclusion gave up?
   - A) A known-bad string in `filters.category` on `/api/search`, expected to be flagged.
   - B) A known-bad string in `json.query` on `/api/search`, expected **not** to be flagged by the excluded rule, recorded as residual risk.
   - C) A load test of 10,000 requests per second.

<details>
<summary>Show Answer</summary>

**Answer: B) A known-bad string in `json.query` on `/api/search`, expected not to be flagged by the excluded rule, recorded as residual risk.**

**Explanation:** Option A proves the exclusion is field-scoped, which is also needed. Only option B shows exactly what was traded away, so another control, such as parameterised queries in the backend, can be named as its owner. Load tests do not belong in a rule regression corpus, and the corpus runs only against an isolated test instance.

</details>

14. Why can go-ftw in cloud mode against an AWS WAF test web ACL not replace reading the WAF logs?
   - A) Cloud mode decides pass or fail from HTTP status codes only, so it cannot tell which rule or label caused a 403.
   - B) Cloud mode does not send requests.
   - C) Cloud mode works only with Coraza.

<details>
<summary>Show Answer</summary>

**Answer: A) Cloud mode decides pass or fail from HTTP status codes only, so it cannot tell which rule or label caused a 403.**

**Explanation:** Default go-ftw mode reads the WAF log to check `expect_ids` and `no_expect_ids`. Without log access, cloud mode only sees 403 or not 403. Correlate each test with `terminatingRuleId`, `ruleGroupList` and `labels` in the test web ACL's logs.

</details>

Completion: explain every answer with a rule from the workbook, and label your exclusions and test cases **worked scenario, not measured**.
