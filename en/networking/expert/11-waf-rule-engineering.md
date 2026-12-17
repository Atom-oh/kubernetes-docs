# 11. WAF Rule Engineering: Rule Anatomy, OWASP CRS and AWS WAF Tuning

> **Last Updated**: December 15, 2026
> **Lab boundary**: Desk exercise only. You read a fictional log excerpt and write exclusions, rules and test cases on paper; this workbook creates no web ACL, rule group, WAF engine, load balancer or Kubernetes object, and sends no request, test or attack traffic to any system.
> **Verification status**: The OWASP CRS documentation (anomaly scoring, paranoia levels, false positives and tuning, rule IDs, plugins, engine integration, testing), the CRS repository files `crs-setup.conf.example`, `REQUEST-942-APPLICATION-ATTACK-SQLI.conf`, `REQUEST-949-BLOCKING-EVALUATION.conf`, `REQUEST-901-INITIALIZATION.conf` and one regression test (read at the `v4.31.0` release tag, the latest GitHub release, published November 23, 2026; the rules cited are unchanged on `main`, which identifies itself as `4.32.0-dev`. The CRS installation page still names v4.25.0; the 4.25.x line, now at v4.25.2, is the LTS line), the go-ftw README, the Coraza SecLang documentation and JSON body processor source, the ModSecurity v2 and v3 reference manual wiki pages (marked deprecated by the project) and `modsecurity.conf-recommended`, the AWS WAF Developer Guide (including the July 29, 2026 pre-parse and text transformation pages, the dynamic label interpolation page and the `LATEST` version page) and the AWS WAF API Reference were checked. The names of the ten July 29, 2026 text transformation types come from the [AWS WAF API Reference `TextTransformation` page](https://docs.aws.amazon.com/waf/latest/APIReference/API_TextTransformation.html), which lists every valid `Type` value; the announcement and the guide's document history give only the count and some names. The AWS SDK for Python (botocore) `wafv2` model corroborates the split: its `TextTransformationType` enum has 21 values in release 1.42.97 and 31 in release 1.43.126. **Not verified:** which detection engine AWS WAF uses for SQL injection and XSS statements (AWS does not say), whether the search phrase in the exercise actually triggers libinjection or the AWS rule (it is a scenario fact), how ModSecurity names JSON arguments (the naming shown comes from Coraza's source), and whether a `NONE` text transformation adds WCUs. No rule was deployed and no request was sent; every log line in this workbook is fictional.

After this workbook, you should be able to read any WAF rule as four decisions (where to look, how to normalise, how to match, what to do), write and read a small SecLang rule, explain how the OWASP Core Rule Set (CRS) turns many weak signals into one blocking decision, express the same intent with AWS WAF statements and labels, and remove a false positive with the narrowest possible exclusion plus a regression test that proves you did not open a hole.

**What the two earlier chapters already cover (not repeated here):**

- [Workbook 09](./09-edge-security-waf-ddos.md): threat layers and where each attack stops, the OWASP Top 10 2021 mapping to managed rule groups, the AWS WAF model (web ACL, scope, priority, actions, rate-based rules, labels, the two override switches, WCU and propagation), Shield Standard and Advanced, origin cloaking, logging signals, and a count-mode rule plan with a rollback trigger.
- [WAF, Edge and API Security](../../security/14-waf-edge-api-security.md): WAF versus NGFW versus application authorization, origin protection options, rule ordering and terminating actions, request-body and oversize limits, client IP and rate-based rules, log fields and failure policy, and safe rollout with a canary rule.

**What this workbook adds:** rule anatomy, request components and text transformations, operators and detection libraries, SecLang syntax and phases, CRS anomaly scoring and paranoia levels, CRS rule exclusions, AWS WAF statement types, scope-down statements and labels as composition tools, managed rule group overrides and versions, WCU budgeting, the CRS to AWS WAF mapping and its limits, a false-positive tuning method, and regression testing of rules.

Related material: the managed Envoy load balancer that AWS WAF can also protect is in [Elastic Load Balancing for Envoy](../08-elb-for-envoy.md), and L3/L4 switching and server load balancing internals are in [workbook 10](./10-l3-l4-switching-load-balancing.md). The reference edge path (CloudFront, VPC origin, **internal** ALB) is in [workbook 08](./08-cdn-edge-delivery.md#edge-origin-path); nothing in this chapter changes it.

**Readiness:** a text editor and the documentation linked below. No AWS account, WAF engine or test server is needed. If you later build any of this, the cost, the cleanup and the approval of a test plan are the learner's own, and regression tests that carry attack strings run only against an isolated test instance you own.

## 1. Read with a question to answer

Exam scope only chooses what to read. Numbers and behavior come from the official pages in the first column.

| Read | Exam scope it maps to | Question to answer in your own words |
|---|---|---|
| [CRS: Anomaly scoring](https://coreruleset.org/docs/2-how-crs-works/2-1-anomaly_scoring/index.html), [CRS: Paranoia levels](https://coreruleset.org/docs/2-how-crs-works/2-2-paranoia_levels/index.html) | ANS-C01 Domain 4, Task 4.1 (common threats and mitigation strategies) | Why does a CRS detection rule with the action `block` not block the request by itself? |
| [CRS: False positives and tuning](https://coreruleset.org/docs/2-how-crs-works/2-3-false-positives-and-tuning/index.html) | Domain 4, Task 4.1 | Which of the four exclusion types removes the least protection, and in which file does it go? |
| [Coraza: SecLang actions](https://coraza.io/docs/seclang/actions/), [Coraza: Transformations](https://coraza.io/docs/seclang/transformations/), [Coraza: Execution flow](https://coraza.io/docs/seclang/execution-flow/) | Domain 4, Task 4.1 | Why does the order of `t:` transformations change what a rule can detect? |
| [AWS WAF: Text transformations](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-transformation.html), [SQL injection attack rule statement](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-sqli-match.html), [Scope-down statements](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-scope-down-statements.html) | Domain 4, Task 4.1 | What does a scope-down statement on a managed rule group do to a request that does not match it? |
| [AWS WAF: Monitoring and tuning](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-activities.html), [Versioned managed rule groups](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning.html) | Domain 4, Task 4.2 (monitoring, logging, audit) | Which false-positive mitigation keeps the managed rule running and its label available to later rules? |

After reading, take one rule you already run (any engine) and write its four decisions from section 2 on one line each. If you cannot name the transformation chain, you cannot say what the rule misses.

<a id="rule-anatomy"></a>

## 2. Anatomy of a WAF rule

Every WAF rule, in every product, makes four decisions. Writing them down separately is the fastest way to find both evasions and false positives.

```mermaid
flowchart LR
    R["HTTP request"] --> C["1. Component<br/>where to look"]
    C --> T["2. Transformations<br/>how to normalise"]
    T --> O["3. Operator<br/>how to match"]
    O --> A["4. Action<br/>what to do, log, label"]
```

**1. Request component (where to look).** The rule inspects one part of the request: the URI path, the query string or individual query arguments, a named header or all headers, cookies, the raw body, or the body parsed as JSON (or form fields, or XML). The choice decides both coverage and cost. A rule on `ARGS` (all arguments) in SecLang, or `AllQueryArguments` in AWS WAF, sees every argument but costs more and produces more false positives than a rule on one named argument. A body rule sees only what the engine forwards: AWS WAF inspects the body only up to the limit for the resource type ([security/14 section 4](../../security/14-waf-edge-api-security.md)), and JSON fields exist only if the engine parsed the body as JSON (section 3).

**2. Transformations (how to normalise).** Attackers encode payloads so that a literal pattern does not match, while the application still decodes them. Transformations undo that before matching:

| Purpose | SecLang (`t:`) | AWS WAF (`Type`) |
|---|---|---|
| Percent-decoding | `urlDecode`, `urlDecodeUni` | `URL_DECODE`, `URL_DECODE_UNI` |
| Case folding | `lowercase`, `uppercase` | `LOWERCASE`, `UPPERCASE` |
| HTML entities (`&lt;`, `&#x3c;`) | `htmlEntityDecode` | `HTML_ENTITY_DECODE` |
| Whitespace runs to one space | `compressWhitespace` | `COMPRESS_WHITE_SPACE` |
| Remove all whitespace, or trim the ends | `removeWhitespace`, `trim`, `trimLeft`, `trimRight` | `REMOVE_WHITESPACE`, `TRIM`, `TRIM_LEFT`, `TRIM_RIGHT` |
| Null bytes | `removeNulls` | `REMOVE_NULLS` |
| Base64 | `base64Decode` | `BASE64_DECODE`, `BASE64_DECODE_EXT` |
| Command-line obfuscation | `cmdLine` | `CMD_LINE`, `CMD_LINE_UNIX`, `CMD_LINE_WIN` |
| JavaScript escapes | `jsDecode` | `JS_DECODE`, `JS_DECODE_EXT` |
| Comment sequences (`/* */`, `--`, `#`) | `replaceComments`, `removeCommentsChar` | `REPLACE_COMMENTS`, `REMOVE_COMMENTS_CHAR` |
| Hash of the value | `md5`, `sha1` | `MD5`, `SHA256` |
| Path normalisation (`/a/./b/../c`) | `normalizePath` | `NORMALIZE_PATH`, `NORMALIZE_PATH_WIN` |
| No transformation | `t:none` (clears inherited transformations) | `NONE` |

Per the [July 29, 2026 announcement](https://aws.amazon.com/about-aws/whats-new/2026/07/aws-waf/), AWS WAF added ten text transformations, naming Uppercase, Trim, Remove Whitespace and SHA256 plus operating-system-aware command-line and JavaScript decoding; each costs 10 WCU like every other text transformation. In the API they are `UPPERCASE`, `TRIM`, `TRIM_LEFT`, `TRIM_RIGHT`, `REMOVE_WHITESPACE`, `REMOVE_COMMENTS_CHAR`, `SHA256`, `CMD_LINE_UNIX`, `CMD_LINE_WIN` and `JS_DECODE_EXT` (all listed as valid `Type` values in the [API Reference](https://docs.aws.amazon.com/waf/latest/APIReference/API_TextTransformation.html); the AWS SDK's `wafv2` model in botocore 1.43.126 has these ten and 1.42.97 does not, which matches the announcement's count and named examples). The variants are not interchangeable:

- **Command line.** `CMD_LINE` deletes `\`, `"`, `'` and `^` alike. `CMD_LINE_UNIX` deletes `\`, `"` and `'` but keeps `^`, and also trims the ends. `CMD_LINE_WIN` deletes `"`, `'`, `^` and the backtick, removes caret line continuations as a unit, and keeps single backslashes, so `c:\windows\system32\cmd.exe` survives. Pick the one for the shell that would run the command.
- **JavaScript.** `JS_DECODE_EXT` decodes `\\`, `\/`, `\'` and `\"` but keeps unrecognised escapes such as `\d` or `\w`, so Windows paths like `\windows` are not altered.
- **Hashes.** Coraza offers `md5` and `sha1`, not SHA-256, so a SecLang rule that compares a hashed value does not port to `SHA256` unchanged, and the reverse.

**Order matters.** Coraza applies transformations "in the order in which they appear in the rule" and warns that performing them in another order "would allow a skillful attacker to evade detection". AWS WAF applies them from the lowest `Priority` value to the highest. Two examples of why:

- **Double encoding.** The single quote `'` is `%27` once encoded and `%2527` twice encoded (`%25` is the percent sign itself). Count every decode on the path, **including the engine's own**. Coraza's `urlDecode` description says it "should not be used against variables that have already been URL-decoded (such as request parameters) unless it is your intention to perform URL decoding twice!" So in SecLang, `ARGS` already arrives decoded once, and a `t:urlDecode` on it is a second decode. If the application decodes more times than the WAF does in total (for example a proxy and then the framework), the WAF sees `%27` where the application sees `'`, and the rule is evaded. Decoding more times than the application has the opposite cost: legitimate data that contains a literal `%25` becomes something the application never receives, which is a source of false positives. Match the application's decode count.
- **Layered encodings.** `%26lt%3B` is the URL encoding of the HTML entity `&lt;`, which is `<`. URL-decode first and HTML-entity-decode second, and the rule sees `<`. In the reverse order the entity decoder finds no entity, the URL decoder then produces `&lt;`, and a rule looking for `<` misses. The general rule: undo the outer encoding first, in the order the application would, then fold case and whitespace, then match.

<a id="parser-differentials"></a>

**Parser differentials and pre-parse transformations.** Decoding is not the only mismatch. A *parser differential* exists when the WAF and the application split the same query string into different arguments. AWS describes parser differential attacks and *HTTP parameter pollution* (HPP) as attackers encoding or manipulating query string delimiters to bypass inspection rules. AWS WAF documents two delimiter behaviours that differ from a plain `&` split: backends that combine duplicate keys into arrays (it names .NET, API Gateway and Express.js), and services that treat `;` as a delimiter like `&` (it names API Gateway REST APIs).

Since the [July 29, 2026 announcement](https://aws.amazon.com/about-aws/whats-new/2026/07/aws-waf/), `PreParseTextTransformations` normalise the raw query string **before** AWS WAF parses it into arguments. They apply only with `SingleQueryArgument` or `AllQueryArguments`, up to 10 per statement, each adding 10 WCU, and they run before the standard `TextTransformations`. The default, `NONE`, passes the raw string to the parser unchanged. The options:

| Pre-parse type | Effect | Use when the backend |
|---|---|---|
| `URL_DECODE`, `URL_DECODE_UNI` | Decodes `%HH` (and `%uHHHH`) first, so `%26` and `%3D` can become new `&` and `=` boundaries | Decodes before it splits |
| `COMBINE_DUPLICATE_QUERY_ARGS_BY_COMMA` | Merges values of duplicate keys into one comma-separated value at the first position: `a=1&b=2&a=3` becomes `a=1,3&b=2` | Combines duplicates into arrays |
| `REPLACE_SEMICOLONS_WITH_AMPERSANDS` | Replaces every `;` with `&` before parsing | Treats `;` as a delimiter |

The rule from the decode-count discussion applies here too: match the backend, not a worst case. Reasoning from the descriptions above, a pre-parse `URL_DECODE` in front of a backend that splits first and decodes afterwards would make the WAF see boundaries the application never sees, which creates a differential instead of closing it. For a JSON body, AWS WAF applies your transformations after it parses the JSON and extracts the elements to inspect.

**3. Operator (how to match).** From cheapest and most precise to most general:

| Operator family | SecLang | AWS WAF | Typical use |
|---|---|---|---|
| Exact, prefix, suffix | `@streq`, `@beginsWith`, `@endsWith` | `ByteMatchStatement` with `EXACTLY`, `STARTS_WITH`, `ENDS_WITH` | Paths, methods, header values |
| Substring or word | `@contains` | `ByteMatchStatement` with `CONTAINS`, `CONTAINS_WORD` | Known strings |
| Many literal strings | `@pm` (Aho-Corasick, case-insensitive) | `RegexPatternSetReferenceStatement` or several byte matches | Keyword lists |
| Regular expression | `@rx` (RE2 syntax in Coraza) | `RegexMatchStatement`, `RegexPatternSetReferenceStatement` (libpcre syntax with exceptions) | Structured patterns |
| Attack detection library | `@detectSQLi`, `@detectXSS` (libinjection) | `SqliMatchStatement` (sensitivity `LOW` or `HIGH`), `XssMatchStatement` | Injection classes that regexes describe badly |
| Size, address, geography | `@gt`, `@ipMatch` | `SizeConstraintStatement`, `IPSetReferenceStatement`, `GeoMatchStatement` | Limits and sources |

Regex dialects differ: a pattern that works in a CRS rule on Coraza (RE2) is not automatically valid in AWS WAF (libpcre with documented exceptions), and the reverse. Test a pattern in the engine that will run it.

**libinjection** is a library that tokenises input as SQL or HTML and decides whether the token sequence looks like an injection; Coraza documents `@detectSQLi` and `@detectXSS` as using it, and CRS rule 942100 calls `@detectSQLi`. AWS documents what its SQL injection and XSS statements detect, not which engine they use, so treat "AWS uses libinjection" as unknown.

**4. Action (what to do, log and label).** The action decides whether evaluation ends (block, deny, allow) or continues (pass, count), what is logged, and what metadata the rule leaves for later rules (a CRS anomaly score variable, an AWS WAF label). Composition is the important part: a rule that **only scores or labels** can be combined with others into a decision that no single rule could make safely. The AWS action semantics are in [workbook 09 section 5](./09-edge-security-waf-ddos.md); the ordering pitfalls are in [security/14 section 3](../../security/14-waf-edge-api-security.md).

<a id="seclang"></a>

## 3. ModSecurity and Coraza SecLang

ModSecurity (v2, and v3 as the library libModSecurity) and Coraza read the same rule language, SecLang. CRS documents ModSecurity v2 as its reference implementation, says ModSecurity v3 fails 2 to 4 percent of the CRS unit tests, and says Coraza passes the full CRS v4 test suite. The ModSecurity wiki reference manual is marked deprecated by the project; this section cites the Coraza documentation where both agree.

**Syntax:** `SecRule VARIABLES OPERATOR [ACTIONS]`. Variables are the request components (`ARGS`, `ARGS_NAMES`, `REQUEST_HEADERS:User-Agent`, `REQUEST_COOKIES`, `REQUEST_FILENAME` for the path without the query string, `REQUEST_URI` with it). If no operator is given, `@rx` is used.

**Phases.** Every rule runs in one of five phases:

| Phase | Name | Data available | Can a rule block here? |
|---|---|---|---|
| 1 | Request headers | Connection data, URI and query arguments, request headers | Yes |
| 2 | Request body | Form fields, multipart, JSON and XML arguments, raw body | Yes |
| 3 | Response headers | Response status and headers | Yes (the request already reached the backend) |
| 4 | Response body | Response body | Yes (the backend already did the work) |
| 5 | Logging | Everything | **No**: Coraza calls it not disruptive; it may run after the response was sent |

A rule that inspects JSON fields must run in phase 2, because the body is not parsed in phase 1.

**Actions you need to read CRS:**

| Action | Meaning |
|---|---|
| `id:N` | Mandatory, numeric and unique. `1` to `99,999` is reserved for local use; `900,000` to `999,999` for OWASP CRS |
| `phase:N` | One of the five phases; Coraza defaults to phase 2 if absent |
| `t:none,t:...` | `t:none` removes inherited transformations; the rest run in order |
| `severity:'CRITICAL'` | Text values `EMERGENCY` (0) to `DEBUG` (7); CRS uses `CRITICAL`, `ERROR`, `WARNING`, `NOTICE` |
| `deny` | Stops rule processing and intercepts the transaction (Coraza: 403 unless `status` is set) |
| `block` | A placeholder: performs the disruptive action defined by the previous `SecDefaultAction` |
| `pass` | Continues with the next rule despite a match |
| `chain` | The next rule must also match (logical AND); `id` and disruptive actions go only on the chain starter |
| `setvar` | Creates or updates a variable, for example adding to an anomaly score |
| `ctl` | Changes engine configuration for this transaction only, for example removing a rule or a target |
| `capture`, `msg`, `tag`, `log`, `nolog` | Capture regex groups, message, category tag, logging |

**`block` versus `deny` is the key to reading CRS.** CRS detection rules use `block`. The CRS `crs-setup.conf.example` sets `SecDefaultAction "phase:2,log,auditlog,pass"` (and the same for the other phases), so `block` in a detection rule means "log and pass". Only the blocking evaluation rule uses `deny` (section 4).

**Two small rules.** The first is the rule from ModSecurity's `modsecurity.conf-recommended` that tells the engine to parse JSON bodies. Coraza documents that the JSON and XML body processors "are never used implicitly", so without a rule like this, JSON fields never become arguments:

```apache
SecRule REQUEST_HEADERS:Content-Type "^application/json" \
     "id:'200001',phase:1,t:none,t:lowercase,pass,nolog,ctl:requestBodyProcessor=JSON"
```

CRS itself (`REQUEST-901-INITIALIZATION.conf`, rules 901360 and 901370) enables the JSON processor for `application/x-amz-json-1.0` and `1.1` and for `+json` media types, not for plain `application/json`; plain JSON depends on the engine configuration above. With the JSON processor, Coraza names each value `json.` plus its key path joined by dots (`{"filters":{"category":"books"}}` becomes `ARGS:json.filters.category`), according to its body processor source. **Always copy the variable name from your own engine's log** rather than assuming it.

The second is a local rule written for this workbook (ID in the local range), showing phase, chain and a disruptive action on the chain starter:

```apache
SecRule REQUEST_METHOD "@streq POST" \
    "id:10020,phase:1,deny,log,msg:'POST to retired API version',severity:'NOTICE',chain"
    SecRule REQUEST_FILENAME "@beginsWith /api/v1/" "t:none"
```

It denies only when both conditions match: the method is `POST` **and** the path starts with `/api/v1/`. Because it uses `deny`, it blocks immediately and does not take part in CRS anomaly scoring; that is a deliberate choice for a policy rule, not for an attack detection rule.

**Engine modes.** `SecRuleEngine On` processes rules, `Off` does not, and `DetectionOnly` processes rules but never executes disruptive actions. `DetectionOnly` is the SecLang equivalent of AWS WAF's Count for a whole rule set.

<a id="crs-anomaly-scoring"></a>

## 4. OWASP CRS v4: anomaly scoring and paranoia levels

**Anomaly scoring.** CRS detection rules do not block. Each matching rule adds points to a per-transaction score with `setvar`, and a separate evaluation compares the total with a threshold:

1. Run all request rules (phases 1 and 2), each adding to the inbound score.
2. `REQUEST-949-BLOCKING-EVALUATION.conf` compares the inbound score with `tx.inbound_anomaly_score_threshold`. Rule 949110 (phase 2) uses `deny` when the score is greater than or equal to the threshold.
3. Run all response rules (phases 3 and 4).
4. `RESPONSE-959-BLOCKING-EVALUATION.conf` compares the outbound score with `tx.outbound_anomaly_score_threshold`. An outbound block means the response is not returned, but the backend has already processed the request.

| Default | Value | Source |
|---|---|---|
| Inbound threshold | 5 | `crs-setup.conf.example` rule 900110, CRS anomaly scoring page |
| Outbound threshold | 4 | Same |
| `CRITICAL` adds | 5 (`tx.critical_anomaly_score`) | CRS anomaly scoring page |
| `ERROR` adds | 4 (`tx.error_anomaly_score`) | Same |
| `WARNING` adds | 3 (`tx.warning_anomaly_score`) | Same |
| `NOTICE` adds | 2 (`tx.notice_anomaly_score`) | Same |

Worked arithmetic at the defaults: one `CRITICAL` match (5) reaches 5 and is denied. One `WARNING` (3) alone is not. Two `WARNING` matches (3 + 3 = 6) are denied, and so is `WARNING` plus `NOTICE` (3 + 2 = 5). That is the point of scoring: several weak signals can block together while each alone is tolerated. An optional early blocking setting (`tx.early_blocking`, rule 900120) adds a decision after phase 1 and phase 3.

The older "traditional" mode, where each rule blocks itself by changing `SecDefaultAction` to a deny, is described by CRS as deprecated: "From version 3.0 onwards, Anomaly Scoring is the default detection mode. Traditional detection mode is discouraged."

Here is how rule 942100 reads at the `v4.31.0` release tag:

| Part | Value |
|---|---|
| Variables | `REQUEST_COOKIES`, `REQUEST_COOKIES_NAMES`, `REQUEST_HEADERS:User-Agent`, `REQUEST_HEADERS:Referer`, `ARGS_NAMES`, `ARGS`, `XML:/*`, `XML://@*` |
| Operator | `@detectSQLi` (libinjection) |
| Transformations | `t:none,t:utf8toUnicode,t:urlDecodeUni,t:removeNulls` |
| Actions | `phase:2`, `block`, `capture`, `multiMatch`, `severity:'CRITICAL'`, tag `paranoia-level/1` |
| Score | `setvar:'tx.inbound_anomaly_score_pl1=+%{tx.critical_anomaly_score}'` |

So a single 942100 match adds 5 at paranoia level 1, which alone reaches the default threshold: in practice 942100 behaves like an immediate block, which is why it is a common source of false positives.

<a id="paranoia-levels"></a>

**Paranoia levels.** Each detection rule belongs to one of four levels:

| Level | CRS description |
|---|---|
| PL1 | "Baseline security with a minimal need to tune away false positives" (the default) |
| PL2 | "Rules that are adequate when real user data is involved" |
| PL3 | "Online banking level security with lots of false positives" |
| PL4 | Rules so strong they are adequate for the "crown jewels" |

The v4 `crs-setup.conf.example` uses two variables. `tx.blocking_paranoia_level` (rule 900000) sets which levels count towards the threshold. `tx.detection_paranoia_level` (rule 900001) sets which levels run; it defaults to the blocking level and "must not be lower than" it. The CRS paranoia level page calls the second idea the **executing** paranoia level: rules above the blocking level are executed and logged "but will never count towards the anomaly score threshold". Scores are kept per level: `tx.inbound_anomaly_score_pl1` to `tx.inbound_anomaly_score_pl4` for requests and `tx.outbound_anomaly_score_pl1` to `tx.outbound_anomaly_score_pl4` for responses. Rules 949052 to 949063 add the levels up to the blocking level into `tx.blocking_inbound_anomaly_score`, and rule 949110 compares that sum with the inbound threshold. The CRS anomaly scoring page still shows the v3 name `tx.anomaly_score_pl1` in its example; the v4 rule files use the names above.

**Why tune at PL1 first.** Each level adds rules and false positives. If you raise the level before PL1 is clean, you cannot tell which exclusions belong to which level. The documented path is:

1. Run PL1 blocking and clean its false positives with exclusions (section 5).
2. Set the detection level one higher than the blocking level. The new rules log but do not count.
3. Write exclusions for the new level's false positives from those logs.
4. Raise the blocking level.

CRS calls the alternative, raising the threshold to tolerate false positives, "counter-intuitive, as well as being bad practice". It warns that thresholds above the defaults let "a substantial number of attacks" through. It accepts one exception: a **temporarily** very high threshold (it mentions values as high as 10000) at the start of tuning, lowered gradually over time.

**Rule ID ranges and file layout.** CRS reserves IDs 900,000 to 999,999. Each file has its own block of 1,000 IDs, and the file number is in the ID: `REQUEST-942-...` holds rules `942xxx`. The files a tuner reads most:

| File | Contents |
|---|---|
| `REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf.example` | Your runtime exclusions (section 5) |
| `REQUEST-901-INITIALIZATION.conf` | Defaults, body processor selection |
| `REQUEST-911` to `REQUEST-922` | Method enforcement, scanner detection, protocol enforcement and attacks, multipart |
| `REQUEST-930` to `REQUEST-934` | LFI, RFI, RCE, PHP, generic |
| `REQUEST-941-APPLICATION-ATTACK-XSS.conf` | XSS |
| `REQUEST-942-APPLICATION-ATTACK-SQLI.conf` | SQL injection |
| `REQUEST-943`, `REQUEST-944` | Session fixation, Java |
| `REQUEST-949-BLOCKING-EVALUATION.conf` | Inbound decision |
| `RESPONSE-950` to `RESPONSE-956` | Data leakage |
| `RESPONSE-959-BLOCKING-EVALUATION.conf` | Outbound decision |
| `RESPONSE-999-EXCLUSION-RULES-AFTER-CRS.conf.example` | Your configure-time exclusions (section 5) |

<a id="crs-exclusions"></a>

## 5. CRS rule exclusions: removing the least protection

A rule exclusion tells CRS not to run a rule, or not to inspect one variable with it, in a defined context. CRS documents four kinds:

| | Whole rule (or tag) | One variable of a rule (or tag) |
|---|---|---|
| **Configure-time** (applies to every request) | `SecRuleRemoveById`, `SecRuleRemoveByTag` | `SecRuleUpdateTargetById`, `SecRuleUpdateTargetByTag` |
| **Runtime** (a `SecRule` that decides per request, using `ctl`) | `ctl:ruleRemoveById`, `ctl:ruleRemoveByTag` | `ctl:ruleRemoveTargetById`, `ctl:ruleRemoveTargetByTag` |

**Placement is not optional.** Runtime exclusions must run **before** the rule they affect, so they go in `REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf`. Configure-time exclusions must come **after** the rule is defined, so they go in `RESPONSE-999-EXCLUSION-RULES-AFTER-CRS.conf`. Coraza says `SecRuleRemoveById` must appear after the `Include` that loads the rules.

**The narrowest exclusion** is the bottom-right cell with a condition: remove **one variable** from **one rule** only for **one path** (and, if you can, one method). The CRS documentation's own runtime example has this shape:

```apache
SecRule REQUEST_URI "@beginsWith /dynamic/new_post" \
    "id:1020,phase:1,pass,t:none,nolog,ctl:ruleRemoveTargetById=941150;ARGS:text_input"
```

It means that for requests whose URI starts with `/dynamic/new_post`, rule 941150 does not inspect `ARGS:text_input`. Every other variable is still inspected by 941150, and every other path still has `text_input` inspected by it. The exclusion rule runs in phase 1, which is before 941150 runs in phase 2, and it uses an ID from the local range.

Ranked from widest (avoid) to narrowest (prefer):

| Change | What protection is lost |
|---|---|
| `SecRuleEngine DetectionOnly` or raising the threshold permanently | Every rule, for every request |
| `SecRuleRemoveByTag "attack-sqli"` | Every SQLi rule, everywhere |
| `SecRuleRemoveById 942100` | One rule, everywhere |
| `ctl:ruleRemoveById=942100` for one path | One rule, on one path, for every variable |
| `SecRuleUpdateTargetById 942100 "!ARGS:json.query"` | One variable of one rule, on every path |
| `ctl:ruleRemoveTargetById=942100;ARGS:json.query` for one path | One variable of one rule, on one path |

Caveats from the CRS and Coraza documentation:

- A target exclusion applies only to the first rule of a chain.
- The CRS documentation says `ctl` does not support regular expressions. Coraza's `ctl` documentation does show a regex target, `ARGS:/^json\.\d+\.jobdescription$/`. Treat regex targets as engine-specific and prefer an exact variable name.
- An exclusion keyed on a path compares against the path the WAF sees, so normalise it the same way as everything else. `REQUEST_FILENAME` excludes the query string, and `REQUEST_URI` includes it.
- Record every exclusion with the rule, variable, path, reason, owner and expiry. [security/14 section 3](../../security/14-waf-edge-api-security.md) gives the same advice for AWS WAF exceptions.

**Plugins.** CRS v4 removed the v3 application exclusion packages in favour of a plugin system. Rule exclusion plugins disable or adjust rules for a known application. Plugins load around the core rules in this order: `crs-setup.conf`, `plugins/*-config.conf`, `plugins/*-before.conf`, `rules/*.conf`, then `plugins/*-after.conf`. The registry is [coreruleset/plugin-registry](https://github.com/coreruleset/plugin-registry). A plugin is still an exclusion someone else wrote, so review what it removes before you load it.

<a id="aws-waf-statements"></a>

## 6. AWS WAF statements, components and capacity

Workbook 09 covers the AWS WAF model. This section covers the building blocks of a rule statement.

**Statement types** (API names; "nestable" means usable inside And/Or/Not and inside scope-down statements):

| Statement | Matches on | Nestable | Base WCU |
|---|---|---|---|
| `ByteMatchStatement` (console: string match) | A string in a component, with `EXACTLY`, `STARTS_WITH`, `ENDS_WITH`, `CONTAINS`, `CONTAINS_WORD` | Yes | 2 for exact, starts with or ends with; 10 for contains or contains word |
| `RegexMatchStatement` | One regular expression | Yes | See the guide |
| `RegexPatternSetReferenceStatement` | Any pattern in a separately managed regex pattern set | Yes | 25 |
| `SqliMatchStatement` | SQL injection; `SensitivityLevel` `LOW` (default) or `HIGH` | Yes | 20 (LOW) or 30 (HIGH) |
| `XssMatchStatement` | Cross-site scripting | Yes | 40 |
| `SizeConstraintStatement` | Size of a component compared with a number | Yes | See the guide |
| `GeoMatchStatement` | Country codes; also labels every request it inspects with its country | Yes | See the guide |
| `IPSetReferenceStatement` | Source address in an IP set | Yes | See the guide |
| `LabelMatchStatement` | A label (`Scope: LABEL`) or namespace (`Scope: NAMESPACE`) added by an earlier rule | Yes | 1 |
| `AndStatement`, `OrStatement`, `NotStatement` | Logical combination | Yes | Depends on nested statements |
| `RateBasedStatement` | Request rate per aggregation instance ([workbook 09](./09-edge-security-waf-ddos.md)) | No | See the guide |
| `ManagedRuleGroupStatement`, `RuleGroupReferenceStatement` | A rule group | No: top level of a web ACL rule only | The group's fixed capacity |

**WCU add-ons** for the match statements above: add 10 WCU for **All query parameters**, **double the base cost** for **JSON body**, and add 10 WCU **per text transformation** and per pre-parse transformation. A scope-down statement costs the WCUs of the statement inside it and nothing else.

**`FieldToMatch`** names exactly one component per statement: `UriPath`, `QueryString`, `SingleQueryArgument`, `AllQueryArguments`, `Method`, `SingleHeader`, `Headers`, `Cookies`, `HeaderOrder`, `Body`, `JsonBody`, `JA3Fingerprint`, `JA4Fingerprint` and others. To inspect two components, write two statements and combine them. When a statement inspects all headers (`Headers`) or all cookies (`Cookies`), only the first 8 KB and the first 200 items are forwarded. A `SingleHeader` statement inspects the full contents of that one header. The body is forwarded only up to the inspection limit for the resource type, which [security/14 section 4](../../security/14-waf-edge-api-security.md) lists together with oversize handling.

**`JsonBody`** is the component that makes field-level rules possible:

| Field | Values | Meaning |
|---|---|---|
| `MatchPattern` | `All: {}` or `IncludedPaths: ["/a/b", ...]` (JSON Pointer) | Which elements to inspect. There is **no excluded-paths option**: you list what to include. |
| `MatchScope` | `ALL`, `KEY`, `VALUE` | Keys, values, or either |
| `InvalidFallbackBehavior` | `EVALUATE_AS_STRING`, `MATCH`, `NO_MATCH` | What to do if parsing fails. If you leave it unset, AWS WAF evaluates only up to the first parsing failure. |
| `OversizeHandling` | `CONTINUE` (default), `MATCH`, `NO_MATCH` | What to do with a body larger than the inspection limit |

**Text transformations** are a list of `{ "Priority": n, "Type": "..." }` objects. AWS WAF runs them from the lowest priority to the highest. The priorities must all be different but don't need to be consecutive.

**Sensitivity for SQL injection.** The default is `LOW`. The developer guide calls `HIGH` the recommended setting because it detects more attacks, and also says it generates more false positives. The API reference recommends `LOW` for resources that have other SQL injection protections or a low tolerance for false positives. The AWS managed SQL database rule group uses the built-in statement at `LOW` for its `SQLi_*` rules.

**WCU budgeting, worked.** A web ACL can use up to 5,000 WCU, and the base price includes 1,500 ([workbook 09 section 5](./09-edge-security-waf-ddos.md), which also links the pricing change announced for February 2027). From the documented costs:

| Item | WCU | Source of the number |
|---|---|---|
| `AWSManagedRulesCommonRuleSet` | 700 | Managed rule group capacity |
| `AWSManagedRulesSQLiRuleSet` | 200 | Managed rule group capacity |
| `AWSManagedRulesKnownBadInputsRuleSet` | 200 | Managed rule group capacity |
| One `SqliMatchStatement`, `LOW`, on `JsonBody`, with `URL_DECODE` and `HTML_ENTITY_DECODE` | 20 × 2 + 2 × 10 = 60 | Statement base cost, JSON doubling, transformations |
| One `LabelMatchStatement` | 1 | Statement cost |
| Subtotal before byte matches and rate-based rules | 1,161 | Sum |

The real total can be **lower** than the sum, because AWS WAF may count a shared transformation once. The documentation does not say whether a `NONE` transformation adds 10. Before you deploy, send the rule list to `CheckCapacity`. That API is the only number to trust.

<a id="managed-rule-groups"></a>

## 7. Managed rule groups: overrides, scope-down, labels and versions

Managed rules are opaque: you see rule names, descriptions and labels, but not their patterns. You tune them with four switches, and each removes a different amount of protection:

| Switch | What it does | What protection remains |
|---|---|---|
| **Rule action override** (`RuleActionOverrides`, per rule) | That rule's matches are handled as the override, usually `Count`; the rest of the group keeps evaluating | Every other rule; the overridden rule still **labels** the request |
| **Scope-down statement** on the group | Requests that do not match the scope-down are treated as not matching the **whole group** | Nothing from that group for the excluded requests |
| **Label match rule** after the group | Your own rule reads the label the overridden rule added and decides, for example Block unless the path is the one with the false positive | Everything except the combination you carved out |
| **Version** pin | Stays on a static version until you change it or it expires | Whatever that version contained |

Notes from the API reference and developer guide:

- **Rule names in overrides are case-sensitive**, and with managed rule groups AWS WAF **silently ignores** an override that uses an invalid rule name. A typo leaves the rule blocking, and no error tells you. Copy names from the rule group documentation or from `DescribeManagedRuleGroup`, and confirm the override in the logs (`overriddenAction`).
- `OverrideAction` on the rule that references the group should normally be `None`. Setting it to `Count` does not change how the rules in the group are evaluated, as [workbook 09](./09-edge-security-waf-ddos.md) explains.
- A scope-down statement only selects requests. It cannot change how the group inspects them, and its own text transformations are not passed on to the group.
- A label match statement sees only labels from rules evaluated **earlier** in the same web ACL. Labels do not persist outside that evaluation, but they appear in logs and label metrics, and a rule can copy their values into headers for the origin with dynamic label interpolation (below). Every AWS Managed Rules group adds labels. For example, the SQL database group adds `awswaf:managed:aws:sql-database:SQLi_Body` for `SQLi_BODY`.
- **Versions.** If you specify no version, you get the vendor's default version, and AWS sends an SNS notification before moving the AWS Managed Rules default to a different static version. A static version (for example `Version_8.0`) stays until you change it or it expires. `ListAvailableManagedRuleGroupVersions` lists the versions and the current default. An expired AWS Managed Rules version is moved to the default automatically, and AWS WAF blocks other updates to a web ACL that still uses an expired version. Pin a static version when you need to test rule changes before production, track the expiry metric, and subscribe to the notifications. Since November 17, 2026 the Bot Control group (and only that group) also offers `LATEST`, which moves to each new static version as AWS releases it, with no advance notification and no release-candidate stage; the default version, by contrast, gets an SNS notice at least a week before it moves. `LATEST` trades this workbook's test-before-production control for faster detections, so record which groups may float ([workbook 09 section 5](./09-edge-security-waf-ddos.md)).

This is the managed SQL database group with one rule overridden to Count and its version pinned. It is **one rule inside a web ACL**, not a complete web ACL; the version string is a placeholder you replace from `ListAvailableManagedRuleGroupVersions`:

```json
{
  "Name": "aws-sqli",
  "Priority": 20,
  "Statement": {
    "ManagedRuleGroupStatement": {
      "VendorName": "AWS",
      "Name": "AWSManagedRulesSQLiRuleSet",
      "Version": "<static version from ListAvailableManagedRuleGroupVersions>",
      "RuleActionOverrides": [
        { "Name": "SQLi_BODY", "ActionToUse": { "Count": {} } }
      ]
    }
  },
  "OverrideAction": { "None": {} },
  "VisibilityConfig": { "SampledRequestsEnabled": true, "CloudWatchMetricsEnabled": true, "MetricName": "aws-sqli" }
}
```

**Labels as a composition tool.** A Count rule that only labels, followed by a rule that matches label combinations with And, Or and Not, is how AWS WAF builds decisions from several signals. AWS documents this pattern for false positives: keep the problematic rule in Count inside the group, and keep your label match rule in place after the group. Your own rules add labels with `RuleLabels` (up to 5 namespaces each; reserved words such as `aws` and `managed` are not allowed).

<a id="label-interpolation"></a>

**Forwarding labels: dynamic label interpolation.** Per the [May 11, 2026 announcement](https://aws.amazon.com/about-aws/whats-new/2026/05/aws-waf-dynamic-label-interpolation/), custom request headers, custom response headers and custom response bodies accept `${namespace:}` placeholders that AWS WAF resolves at evaluation time against the labels on the request. There are no new API fields and no additional cost. Resolution rules from the developer guide:

- The **trailing colon** is significant: it asks for every label in the namespace. One label resolves to its final segment (`${awswaf:managed:aws:bot-control:bot:category:}` gives `scraping`), several to a comma-separated list, none to an empty string.
- Labels from your own rules must be written **fully qualified** (`${awswaf:<account id>:webacl:<web ACL name>:app:tier:}`), although a label match statement accepts the short form.
- Up to **10 placeholders per string value**; further placeholders are left in the output as literal text.
- **Synthetic labels** resolve from the request itself: `${awswaf:request_id:}`, `${awswaf:ip:}`, `${awswaf:ja3:}` and `${awswaf:ja4:}`. A block page that shows the request ID gives users reporting a false positive something to quote.

This is the closest AWS WAF gets to handing a CRS-style signal set to the application: the WAF labels in Count, and the application combines the signals and decides, for example by requiring MFA. A fragment written for this workbook, **one rule inside a web ACL**, placed after the SQL database group from the JSON above:

```json
{
  "Name": "forward-sqli-labels",
  "Priority": 23,
  "Statement": {
    "LabelMatchStatement": { "Scope": "NAMESPACE", "Key": "awswaf:managed:aws:sql-database:" }
  },
  "Action": {
    "Count": {
      "CustomRequestHandling": {
        "InsertHeaders": [
          { "Name": "sqli-labels", "Value": "${awswaf:managed:aws:sql-database:}" },
          { "Name": "request-id", "Value": "${awswaf:request_id:}" }
        ]
      }
    }
  },
  "VisibilityConfig": { "SampledRequestsEnabled": true, "CloudWatchMetricsEnabled": true, "MetricName": "forward-sqli-labels" }
}
```

The origin receives `x-amzn-waf-sqli-labels` (for the request in section 11, `SQLi_Body`) and `x-amzn-waf-request-id`, because AWS WAF prefixes every inserted request header with `x-amzn-waf-`. Two cautions:

- **Spoofing.** AWS WAF overwrites a header of the same name only when a rule inserts it. A client can send its own `x-amzn-waf-*` headers on requests that no rule decorates. AWS documents a string match rule that blocks requests whose header names already start with `x-amzn-waf-` (`Headers` with `MatchScope: KEY`, `STARTS_WITH`); put it first, and let the application trust these headers only on the path through the WAF, which in the reference design is the only path ([workbook 08](./08-cdn-edge-delivery.md#edge-origin-path)).
- **Which action.** Custom request headers come only from non-blocking actions such as Count or Allow; a blocked request gets its values through a custom response body or header instead.

<a id="crs-aws-mapping"></a>

## 8. Mapping CRS concepts to AWS WAF, and where the mapping breaks

| CRS or SecLang concept | Closest AWS WAF construct | Fidelity |
|---|---|---|
| Variables (`ARGS`, `REQUEST_HEADERS`, `REQUEST_COOKIES`, JSON `ARGS`) | `FieldToMatch` (`AllQueryArguments`, `Headers`, `Cookies`, `JsonBody`, ...) | Close, but one component per statement, plus the forwarding limits in section 6 |
| `t:` transformation chain | `TextTransformations` by `Priority` | Close; names and exact behavior differ per transformation |
| `@rx`, `@pm` | `RegexMatchStatement`, `RegexPatternSetReferenceStatement`, `ByteMatchStatement` | Close in intent; regex dialects differ (RE2 in Coraza, libpcre with exceptions in AWS WAF) |
| `@detectSQLi`, `@detectXSS` (libinjection) | `SqliMatchStatement` (`LOW`/`HIGH`), `XssMatchStatement` | **Approximate**: AWS does not document its detection engine, so results on the same string can differ |
| `chain` | `AndStatement` | Close |
| `deny` / `pass` | `Block` / `Count` | Close; note that AWS `Allow` also **terminates**, so an early Allow skips every later rule |
| Anomaly score and threshold | No equivalent. Use Count plus labels, then `LabelMatchStatement` with And/Or/Not | **Approximate**: labels give boolean composition ("label A and label B"), not a sum with a threshold. "Two weak signals out of five" has to be written out as combinations. |
| Paranoia levels | Your choice of managed groups and `SensitivityLevel` | **No equivalent**: there is no level switch that adds or removes rules |
| `SecRuleRemoveById` | `RuleActionOverrides` to Count | Close, and better for observability: the rule still labels |
| `ctl:ruleRemoveTargetById` (one variable, one path) | No direct equivalent for managed rules. Override the rule to Count, add a label rule that excludes the path, and restore coverage for the other fields with your own statement on `JsonBody` `IncludedPaths` | **Coarse**: the exclusion is per rule and path, and field-level coverage must be rebuilt by hand (section 11) |
| `SecRuleEngine DetectionOnly` | Count overrides on every rule, or Count actions on your own rules | Close |
| CRS release versions | Managed rule group `Version` | Close |
| Argument separator (`SecArgumentSeparator`; ModSecurity's `modsecurity.conf-recommended` sets it to `&` for `application/x-www-form-urlencoded`) | Pre-parse `REPLACE_SEMICOLONS_WITH_AMPERSANDS` (section 2) | **Not portable to Coraza**: its directive page lists `SecArgumentSeparator` among the ModSecurity directives it parses and discards |
| Passing a score or signal to the backend | Dynamic label interpolation into `x-amzn-waf-` request headers (section 7) | Approximate: label values, not a numeric score |
| go-ftw regression tests | go-ftw in cloud mode (HTTP status only) against an isolated test web ACL | Approximate: no rule IDs in the result, only status codes |

The practical consequence: an exclusion that takes one line in CRS can take three rules in AWS WAF, and each of them costs WCUs and needs a test.

<a id="tuning-method"></a>

## 9. A false-positive tuning method

[Workbook 09 section 10](./09-edge-security-waf-ddos.md) already gives the count-mode rollout plan with expected matches and a rollback trigger. This section covers the step in the middle: turning matches into exclusions.

1. **Baseline without blocking.** Use CRS with `SecRuleEngine DetectionOnly`, or the documented temporary high threshold. In AWS WAF, override the managed rules to Count. Run long enough to see weekly cycles, batch jobs and releases.
2. **Collect the evidence that sees non-blocking matches.** For CRS, the engine's error and audit log with rule ID, matched variable and value. For AWS WAF, the logs (`nonTerminatingMatchingRules`, `ruleGroupList`, `labels`) and label metrics. Sampled requests and web ACL metrics can hide Count matches inside managed groups (workbook 09 section 9).
3. **Classify every match** as a true positive (an attack or a scanner), a false positive (legitimate traffic), or unknown. Group the false positives by rule ID, variable and path. The same field on the same path is one problem, however many requests it produced.
4. **Fix the cause where you can.** If your own rule is wrong, correct its component, transformation or pattern. If the application sends something odd, such as a free-text field in a header, consider changing the application.
5. **Write the narrowest exclusion**: rule, then field, then path, then method. In CRS that is `ctl:ruleRemoveTargetById` inside a path condition. In AWS WAF it is an override to Count plus a label rule, and own-rule coverage where you need it. **Never disable a whole rule group, a whole tag or the engine to fix one field.** Record the owner and expiry.
6. **Regression-test the exclusion** (section 10) with the benign request that caused it and with known-bad requests around it.
7. **Promote one change at a time** to blocking, with the rollback trigger from workbook 09.
8. **Monitor and re-open.** New application fields, new CRS releases and new managed rule versions all bring new false positives. Re-run the corpus before each upgrade.

| Evidence | What it proves | What it does not prove |
|---|---|---|
| A rule ID and matched variable on a known legitimate request | The rule fires on that field | That the field is never used for attacks |
| Zero matches after an exclusion | The benign request no longer matches | That attacks in that field are still caught (they are not, by design) |
| Known-bad requests still matched on the same path | Other fields and rules still protect the path | Coverage of encodings you did not include |

<a id="regression-testing"></a>

## 10. Regression testing of rules

An exclusion is a code change to a security control. It needs tests that fail if someone widens it later.

**go-ftw** is the CRS project's test runner; the CRS testing page calls it "the successor to the previously used test runner ftw" (FTW stands for Framework for Testing WAFs, per the go-ftw README). Tests are YAML files with top-level `meta`, `rule_id` and `tests`. Each test has a `test_id`, a `desc` and `stages`. Each stage has an `input` (method, URI, headers, data, destination) and an `output`. The output is either a status check (`status`) or log checks (`log` with `expect_ids` or `no_expect_ids`). By default go-ftw reads the WAF's log to see which rule IDs fired. In **cloud mode** (`--cloud`, or `mode: 'cloud'` in its config) it decides only from HTTP status codes, which is how you would use it against a WAF whose logs it cannot read, such as a test web ACL. Attach that test web ACL to a test internal ALB and run go-ftw from a host inside the same VPC, or attach it to a test CloudFront distribution with a VPC origin; never put an internet-facing load balancer in front of it for testing. CRS's own tests for rule 942100 include the known-bad body `var=1234 OR 1=1`. Response-phase tests use Albedo, a simple backend server for WAF testing.

This is a test file written for this workbook, in the structure of the CRS test files. It is meant for an isolated test instance on `127.0.0.1`, never for production or third-party systems:

```yaml
---
meta:
  author: "platform-team"
  description: "Exclusion 1100 for /api/search (worked scenario, not run)"
rule_id: 942100
tests:
  - test_id: 1
    desc: "Benign search phrase in json.query on /api/search is not flagged"
    stages:
      - input:
          dest_addr: 127.0.0.1
          port: 80
          method: POST
          uri: "/api/search"
          headers:
            Host: localhost
            User-Agent: "OWASP CRS test agent"
            Content-Type: application/json
          data: '{"query":"how to use union select in postgres","filters":{"category":"books"}}'
        output:
          log:
            no_expect_ids: [942100]
  - test_id: 2
    desc: "Known-bad string in another field on the same path is still flagged"
    stages:
      - input:
          dest_addr: 127.0.0.1
          port: 80
          method: POST
          uri: "/api/search"
          headers:
            Host: localhost
            User-Agent: "OWASP CRS test agent"
            Content-Type: application/json
          data: '{"query":"books","filters":{"category":"1234 OR 1=1"}}'
        output:
          log:
            expect_ids: [942100]
```

**Design the corpus around the exclusion's edges**, not around attacks in general:

| Case | Expected | Why |
|---|---|---|
| The legitimate request that caused the false positive | Not flagged | The fix works |
| Known-bad in **another field** on the same path | Flagged | The exclusion is field-scoped |
| Known-bad in the **same field** on **another path** | Flagged | The exclusion is path-scoped |
| Known-bad in the **same field** on the same path | Not flagged by the excluded rule (**residual risk**, written down) | Shows exactly what you gave up; other rules or application controls must cover it |
| Known-bad in the same field on a **sibling path** such as `/api/search-export` | Flagged | Fails if someone later loosens the exact path match to a prefix, which would silently widen the exclusion |

The fourth row is the one teams forget to write. Without it, nobody can say what the exclusion costs.

<a id="fp-exercise"></a>

## 11. Desk exercise: a SQLi false positive on a JSON search field

Desk exercise. **Worked scenario, not measured.** The logs below are fictional, the addresses come from documentation ranges, and whether a real engine flags this exact phrase was not tested.

**Scenario.** A developer documentation site serves `POST /api/search` with a JSON body. The body has `query`, a free-text field, and `filters.category`. Users search for SQL tutorials, so `query` regularly contains SQL keywords. The same application runs behind two stacks:

- **Stack A**: Coraza with CRS v4 at PL1, inside the cluster behind the internal ALB.
- **Stack B**: AWS WAF on the CloudFront distribution, with `AWSManagedRulesSQLiRuleSet` at priority 20.

The edge path is the reference one, CloudFront to a VPC origin to an internal ALB ([workbook 08](./08-cdn-edge-delivery.md#edge-origin-path)). Nothing in the fix may add an internet-facing load balancer or a public-CIDR rule.

**Stack A log excerpt (fictional, fields simplified):**

| Time (UTC) | Rule | Phase | Matched variable | Matched value | Message | Effect |
|---|---|---|---|---|---|---|
| 10:02:11 | 942100 | 2 | `ARGS:json.query` | `how to use union select in postgres` | SQL Injection Attack Detected via libinjection | +5 to the PL1 inbound score |
| 10:02:11 | 949110 | 2 | `TX:BLOCKING_INBOUND_ANOMALY_SCORE` | `5` | Inbound Anomaly Score Exceeded (Total Score: 5) | `deny`, 403 |

**Stack B log excerpt (fictional, real field names, some fields omitted):**

```json
{
  "timestamp": 1797328931000,
  "formatVersion": 1,
  "terminatingRuleId": "aws-sqli",
  "terminatingRuleType": "MANAGED_RULE_GROUP",
  "action": "BLOCK",
  "terminatingRuleMatchDetails": [
    { "conditionType": "SQL_INJECTION", "sensitivityLevel": "LOW", "matchedData": ["union", "select"] }
  ],
  "ruleGroupList": [
    { "ruleGroupId": "...", "terminatingRule": { "ruleId": "SQLi_BODY", "action": "BLOCK", "ruleMatchDetails": null } }
  ],
  "nonTerminatingMatchingRules": [],
  "httpRequest": { "clientIp": "203.0.113.45", "uri": "/api/search", "httpMethod": "POST" },
  "labels": [ { "name": "awswaf:managed:aws:sql-database:SQLi_Body" } ]
}
```

Over seven days, 3,400 such blocks came from 2,900 distinct client addresses, and the support team confirmed each sampled one as a real user search. No other rule or path is involved.

**Tasks:**

1. **(a) CRS exclusion.**
   - Write the narrowest runtime exclusion for Stack A. Give it a rule ID in the local range, and say which file it goes in and in which phase it runs.
   - Explain why the exclusion targets 942100 and not 949110.
   - Explain why `SecRuleRemoveById 942100` and `SecRuleUpdateTargetById 942100 "!ARGS:json.query"` are both wider than your answer.
2. **(b) AWS WAF equivalent.**
   - Write the rules for Stack B: the override, the label rule and their priorities.
   - Say whether a scope-down statement on the group is acceptable here, and why.
   - State what coverage of `filters.category` on `/api/search` your design keeps, and add a rule that restores it if it is lost.
   - Estimate the added WCUs from section 6.
3. **(c) Regression cases.** Write the corpus from section 10 for both stacks. For Stack B, state what go-ftw in cloud mode can and cannot check.
4. **(d) Promotion criteria.**
   - Define the evidence and the duration needed before each change blocks.
   - Define who approves the change.
   - Define the rollback trigger. Use the format of workbook 09 section 10; do not copy its numbers.
5. **Residual risk.** Write one paragraph on what an attacker gains in `query` on `/api/search`, and which control must cover it instead, such as parameterised queries in the search backend.

<details>
<summary>Reference answer sketch (check after writing your own)</summary>

**(a)** File `REQUEST-900-EXCLUSION-RULES-BEFORE-CRS.conf`, phase 1:

```apache
SecRule REQUEST_FILENAME "@streq /api/search" \
    "id:1100,phase:1,pass,t:none,nolog,ctl:ruleRemoveTargetById=942100;ARGS:json.query"
```

- **Why 942100:** 949110 only compares the score with the threshold. Excluding 949110 would disable blocking for every rule. 942100 is the rule that matched the field.
- **Why the alternatives are wider:**
  - `SecRuleRemoveById 942100` removes the rule for every field on every path.
  - `SecRuleUpdateTargetById` removes `json.query` from 942100 on every path.
- **Checks you still owe:**
  - Confirm the variable name in your own engine's log.
  - Confirm that `REQUEST_FILENAME` holds the normalised path.
  - Adding a method condition with a chain on `REQUEST_METHOD` makes the exclusion narrower still.

**(b)**

- **Priority 20:** the managed group with `SQLi_BODY` overridden to Count (the JSON in section 7).
- **Priority 21:** a rule that blocks when the `SQLi_Body` label is present and the path is **not** `/api/search`:

```json
{
  "Name": "sqli-body-except-search",
  "Priority": 21,
  "Statement": {
    "AndStatement": {
      "Statements": [
        { "LabelMatchStatement": { "Scope": "LABEL", "Key": "awswaf:managed:aws:sql-database:SQLi_Body" } },
        { "NotStatement": { "Statement": { "ByteMatchStatement": {
            "SearchString": "/api/search", "FieldToMatch": { "UriPath": {} },
            "TextTransformations": [{ "Priority": 0, "Type": "NORMALIZE_PATH" }],
            "PositionalConstraint": "EXACTLY" } } } }
      ]
    }
  },
  "Action": { "Block": {} },
  "VisibilityConfig": { "SampledRequestsEnabled": true, "CloudWatchMetricsEnabled": true, "MetricName": "sqli-body-except-search" }
}
```

On `/api/search` this design no longer blocks SQL injection anywhere in the body, not only in `query`. That is coarser than the CRS answer. To restore coverage for the other fields:

- **Priority 22:** add a rule that requires the path to be exactly `/api/search` **and** applies a `SqliMatchStatement` to `JsonBody`, with these settings:
  - `"MatchPattern": { "IncludedPaths": ["/filters/category"] }`
  - `"MatchScope": "VALUE"`
  - `"InvalidFallbackBehavior": "EVALUATE_AS_STRING"`
  - `"OversizeHandling": "MATCH"`
  - Text transformations `URL_DECODE` (priority 0) and `HTML_ENTITY_DECODE` (priority 1).
  - Action Block.
- **Maintenance risk:** `IncludedPaths` lists the fields to inspect, so a field added to the API later is not inspected until someone adds it. Make that a release checklist item.
- **Scope-down:** a scope-down statement on the group that excluded `/api/search` would drop **all** SQL database rules for that path, including header, cookie and query-argument rules. Reject it.
- **Optional visibility:** the `forward-sqli-labels` rule from section 7 at priority 23 lets the search backend record which `/api/search` requests the managed rule would have blocked. It restores no protection.
- **Other rules:** check the logs for `SQLiExtendedPatterns_BODY` too. If it also matches the field, it needs the same treatment.
- **WCU estimate:**
  - Priority 21: 1 for the label match, plus 2 for the exact byte match, plus 10 for one transformation.
  - Priority 22: 60 for the JSON SQLi statement, plus about 2 to 12 for the path match.
  - Roughly 75 to 85 WCU in total. Confirm with `CheckCapacity`.

**(c)** The five rows of the section 10 table, written for both stacks:

- **Stack A:** the go-ftw file above, extended with tests 3 to 5.
- **Stack B:** attach an isolated test web ACL to a test internal ALB and run go-ftw in cloud mode from a host inside the same VPC (or use a test CloudFront distribution with a VPC origin); never an internet-facing load balancer. This can check 403 or not 403.
  - It cannot tell which rule matched.
  - Read the test web ACL's logs for `terminatingRuleId` and labels.

**(d)** Example criteria:

- **Duration:** the exclusion runs for 7 days with the affected rule still in detection or Count.
- **Evidence:**
  - Zero 942100 matches on `ARGS:json.query` at `/api/search`.
  - All five regression cases pass on both stacks.
  - Count matches on other paths are unchanged from the baseline.
  - The label metric for `SQLi_Body` on other paths is unchanged.
- **Approval:** the application security owner approves, and the exclusion carries an expiry date and is reviewed at each CRS or managed rule version upgrade.
- **Rollback:** if the blocked-request rate on any path other than `/api/search` rises above the 7-day baseline for 15 minutes after promotion, the on-call engineer reverts the label rule to Count and records the change.

</details>

**Review criteria:**

- Each exclusion names one rule, one variable or label, and one path. Nothing is disabled group-wide.
- The CRS exclusion is placed before CRS and runs in a phase before the rule it affects.
- The AWS design states plainly what coverage it loses on `/api/search` and how it restores the rest.
- The regression corpus contains the residual-risk case and the sibling-path case.
- No test is aimed at production or a third party, and no design change exposes the origin.

## 12. Deliverables and completion criteria

| Deliverable | Completion criteria |
|---|---|
| Rule anatomy sheet | For three rules you run, the component, transformation chain, operator and action, each with one known evasion or false-positive risk |
| CRS configuration note | Blocking and detection paranoia levels, thresholds, the body processor for `application/json`, and the location of the exclusion files |
| Exclusion register | Each exclusion with rule, variable or label, path, method, reason, owner, expiry, and the test file that covers it |
| AWS WAF rule design | Overrides, label rules, versions pinned or default with the reason, and a `CheckCapacity` result |
| Regression corpus | The five edge cases for each exclusion, plus the 942100 known-bad baseline |

You are done when you can explain the following with sources:

- Why a CRS detection rule with `block` does not block on its own.
- How the default thresholds and severity scores combine.
- Why you tune at PL1 before raising the paranoia level.
- Which exclusion removes the least protection.
- How AWS WAF labels approximate scoring, and where the approximation fails.
- Why a misspelled managed rule override is dangerous.

Review the AWS WAF model in [workbook 09](./09-edge-security-waf-ddos.md) and the inspection limits in [WAF, Edge and API Security](../../security/14-waf-edge-api-security.md), then take the [quiz](../../quizzes/networking/expert/11-waf-rule-engineering-quiz.md).

## References

OWASP CRS

- [CRS documentation](https://coreruleset.org/docs/): [Anomaly scoring](https://coreruleset.org/docs/2-how-crs-works/2-1-anomaly_scoring/index.html) (thresholds 5 and 4, severity scores, blocking evaluation files, early blocking), [Paranoia levels](https://coreruleset.org/docs/2-how-crs-works/2-2-paranoia_levels/index.html), [False positives and tuning](https://coreruleset.org/docs/2-how-crs-works/2-3-false-positives-and-tuning/index.html) (four exclusion types, placement, examples)
- [Rule IDs](https://coreruleset.org/docs/3-about-rules/ruleid/index.html), [The rules](https://coreruleset.org/docs/3-about-rules/rules/index.html) (file layout)
- [Plugins](https://coreruleset.org/docs/4-about-plugins/4-1-plugins/index.html), [Installation](https://coreruleset.org/docs/1-getting-started/1-1-crs-installation/index.html) (latest release named, application exclusion packages replaced by plugins), [Engine integration options](https://coreruleset.org/docs/1-getting-started/1-4-engine_integration_options/index.html) (ModSecurity v2, v3 and Coraza compatibility)
- [Traditional detection mode (deprecated)](https://coreruleset.org/docs/5-advanced-topics/5-1-self-contained-mode/index.html)
- [Testing the rule set](https://coreruleset.org/docs/6-development/6-5-testing-the-rule-set/index.html) (go-ftw, Albedo)
- CRS repository files at the `v4.31.0` release tag: [crs-setup.conf.example](https://github.com/coreruleset/coreruleset/blob/v4.31.0/crs-setup.conf.example), [REQUEST-901-INITIALIZATION.conf](https://github.com/coreruleset/coreruleset/blob/v4.31.0/rules/REQUEST-901-INITIALIZATION.conf), [REQUEST-942-APPLICATION-ATTACK-SQLI.conf](https://github.com/coreruleset/coreruleset/blob/v4.31.0/rules/REQUEST-942-APPLICATION-ATTACK-SQLI.conf), [REQUEST-949-BLOCKING-EVALUATION.conf](https://github.com/coreruleset/coreruleset/blob/v4.31.0/rules/REQUEST-949-BLOCKING-EVALUATION.conf), [942100 regression tests](https://github.com/coreruleset/coreruleset/blob/v4.31.0/tests/regression/tests/REQUEST-942-APPLICATION-ATTACK-SQLI/942100.yaml)
- [go-ftw README](https://github.com/coreruleset/go-ftw) (YAML format, cloud mode), [CRS plugin registry](https://github.com/coreruleset/plugin-registry)

SecLang engines

- Coraza: [SecLang syntax](https://coraza.io/docs/seclang/syntax/), [Directives](https://coraza.io/docs/seclang/directives/), [Actions](https://coraza.io/docs/seclang/actions/), [Operators](https://coraza.io/docs/seclang/operators/), [Transformations](https://coraza.io/docs/seclang/transformations/), [Variables](https://coraza.io/docs/seclang/variables/), [Execution flow](https://coraza.io/docs/seclang/execution-flow/), [Introduction](https://coraza.io/docs/tutorials/introduction/), [JSON body processor source](https://github.com/corazawaf/coraza/blob/main/internal/bodyprocessors/json.go)
- ModSecurity: [Reference Manual v2.x](https://github.com/owasp-modsecurity/ModSecurity/wiki/Reference-Manual-(v2.x)) and [v3.x](https://github.com/owasp-modsecurity/ModSecurity/wiki/Reference-Manual-(v3.x)) (marked deprecated by the project), [modsecurity.conf-recommended](https://github.com/owasp-modsecurity/ModSecurity/blob/v3/master/modsecurity.conf-recommended) (rule 200001)

AWS WAF Developer Guide

- [Text transformations](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-transformation.html), [Pre-parse text transformations](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-preparse-transformation.html), [Dynamic label interpolation](https://docs.aws.amazon.com/waf/latest/developerguide/waf-dynamic-label-interpolation.html), [Inserting custom request headers](https://docs.aws.amazon.com/waf/latest/developerguide/customizing-the-incoming-request.html) (`x-amzn-waf-` prefix, spoofed-prefix rule), [Document history](https://docs.aws.amazon.com/waf/latest/developerguide/doc-history.html), [String match](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-string-match.html), [Regex pattern set match](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-regex-pattern-set-match.html), [SQL injection](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-sqli-match.html), [Cross-site scripting](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-xss-match.html), [Label match](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-label-match.html), [AND statement](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-and.html), [Managed rule group statement](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-managed-rule-group.html), [Scope-down statements](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-scope-down-statements.html)
- [Label match examples](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-label-match-examples.html), [Web ACL capacity units](https://docs.aws.amazon.com/waf/latest/developerguide/aws-waf-capacity-units.html)
- [Versioned managed rule groups](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning.html), [LATEST version for the Bot Control managed rule group](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning-latest.html), [Version expiration](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-versioning-expiration.html), [Best practices for versions](https://docs.aws.amazon.com/waf/latest/developerguide/waf-managed-rule-groups-best-practice.html)
- [Use-case specific rule groups](https://docs.aws.amazon.com/waf/latest/developerguide/aws-managed-rule-groups-use-case.html) (SQL database group, 200 WCU, rule names and labels)
- [Monitoring and tuning](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-testing-activities.html) (false-positive mitigations), [Log fields](https://docs.aws.amazon.com/waf/latest/developerguide/logging-fields.html), [Log examples](https://docs.aws.amazon.com/waf/latest/developerguide/logging-examples.html) (JSON body location reported as `UNKNOWN`)

AWS WAF API Reference

- [Statement](https://docs.aws.amazon.com/waf/latest/APIReference/API_Statement.html), [Rule](https://docs.aws.amazon.com/waf/latest/APIReference/API_Rule.html) (`RuleLabels`, `OverrideAction`), [OverrideAction](https://docs.aws.amazon.com/waf/latest/APIReference/API_OverrideAction.html), [FieldToMatch](https://docs.aws.amazon.com/waf/latest/APIReference/API_FieldToMatch.html), [JsonBody](https://docs.aws.amazon.com/waf/latest/APIReference/API_JsonBody.html), [JsonMatchPattern](https://docs.aws.amazon.com/waf/latest/APIReference/API_JsonMatchPattern.html), [TextTransformation](https://docs.aws.amazon.com/waf/latest/APIReference/API_TextTransformation.html), [SqliMatchStatement](https://docs.aws.amazon.com/waf/latest/APIReference/API_SqliMatchStatement.html), [LabelMatchStatement](https://docs.aws.amazon.com/waf/latest/APIReference/API_LabelMatchStatement.html), [ManagedRuleGroupStatement](https://docs.aws.amazon.com/waf/latest/APIReference/API_ManagedRuleGroupStatement.html), [RuleActionOverride](https://docs.aws.amazon.com/waf/latest/APIReference/API_RuleActionOverride.html), [ListAvailableManagedRuleGroupVersions](https://docs.aws.amazon.com/waf/latest/APIReference/API_ListAvailableManagedRuleGroupVersions.html)

Standards

- [RFC 3986 section 2.1](https://www.rfc-editor.org/rfc/rfc3986.html#section-2.1) (percent-encoding), [RFC 6901](https://www.rfc-editor.org/rfc/rfc6901.html) (JSON Pointer, used by `IncludedPaths`), [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737.html) (documentation addresses)

Exam scope (used only to choose topics)

- [AWS Certified Advanced Networking - Specialty (ANS-C01): Domain 4](https://docs.aws.amazon.com/aws-certification/latest/advanced-networking-specialty-01/advanced-networking-specialty-01-domain4.html)
