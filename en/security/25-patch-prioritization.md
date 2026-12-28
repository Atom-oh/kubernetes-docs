# Vulnerability Patch Prioritization with CVSS, EPSS and KEV

> **re:Invent 2026 Series · Part 10**\
> **Data**: CISA KEV release 2026.12.23, 18 first-of-month EPSS files (July 2025 to December 2026), NVD mirror\
> **Collected on**: December 26, 2026\
> **Last Updated**: December 28, 2026

This page scores, on 18 months of public data, what severity-only ordering (mostly CVSS) misses, then gives a reordering procedure. No AWS resources were used.

## 1. Which question each source answers

| Source | Question | Form |
|---|---|---|
| [CVSS](https://www.first.org/cvss/v4-0/specification-document) | How severe if exploited | 0–10 (9.0+ Critical, 7.0 High, 4.0 Medium) |
| [EPSS](https://www.first.org/epss/) | Probability of observed exploitation activity within 30 days | 0–100%, daily |
| [KEV](https://www.cisa.gov/known-exploited-vulnerabilities) | Is exploitation confirmed | Listed by CISA or not |

The CVSS user guide says [not to judge risk from the Base score alone](https://www.first.org/cvss/v4-0/user-guide). Scores are per CVE, so they also cannot show **whether a flaw chains with another on the same server**. In the July 2025 SharePoint attacks CISA described two flaws (both below 9.0 by Microsoft's scoring) as [used together](https://www.cisa.gov/news-events/alerts/2025/07/20/update-microsoft-releases-guidance-exploitation-sharepoint-vulnerabilities), and their [EPSS stayed under 1%](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/patch-order) through the KEV listing day (July 22).

## 2. Scoring method

Time was split to avoid the circular "fix KEV first and you block KEV well".

```mermaid
flowchart LR
    A[CVSS and EPSS<br/>as of the 1st] --> B[drop existing KEV]
    B --> C[take top k by CVSS<br/>or by EPSS]
    C --> D[score against CVEs added<br/>to KEV before the next 1st]
```

- 18 rounds, 280,000 to 410,000 CVEs ranked per round. `k` is that day's Critical count (about 14% of all). The scored targets are the 243 of 494 new KEV entries that were already published on the ranking day; random selection would be expected to catch 34.
- Scores are **as of that day**. NVD [prioritizes analysis of KEV entries](https://www.nist.gov/news-events/news/2026/04/nist-updates-nvd-operations-address-record-cve-growth), so current scores carry hindsight.
- Rules were [fixed in a file](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/patch-order) before seeing results. Ties count as the expected value of random choice (25,490 CVEs scored 9.8 on July 1, 2025).

## 3. Results

- **214 of 1,867 KEV entries (11.5%)** score below 7.0, against 47.3% of all CVEs. CVSS is not useless, but deferring everything below 7 misses about 1 in 9 exploited ones.
- Of 243 scored targets, "Critical only" caught 112 and **missed 131** (99 High, 30 below 7, 2 unscored).

| Condition (CVSS vs EPSS, caught early) | Result | Verdict |
|---|---|---|
| 18 months, Critical-count budget | 112 vs 101 | No difference can be claimed (McNemar p=0.33) |
| Last 6 months (EPSS v5), Critical-count budget | 52 vs 29 | CVSS ahead (p=0.0008) |
| First 12 months (EPSS v4), top 10% | 36 vs 65 | EPSS ahead |

With small budgets (1–5%) EPSS caught more over the whole period, but not confirmed in the recent model period. At the Critical-count budget only 54 were caught by both, so relying on one misses 47–58 caught by the other.

**A bigger gap than ordering**: of 494 CVEs newly added to KEV, **251 (51%) were not yet published on the day of ordering**. 29% were listed within 1 day of publication, 44% within 7 days, 59% within 30 days; median 12 days (computed after seeing results). A monthly cycle is late regardless of order.

## 4. Recommended order

This is the **author's judgment** from the measurements and official guidance.

1. **KEV entries first**, even low-scored ones ([FIRST also says to prioritize them regardless of EPSS](https://www.first.org/epss/using-epss)). Exception: a non-KEV flaw that is internet-exposed, automatable and gives total control when exploited goes ahead of internal-server KEV entries with a 14-day deadline.
2. Within them, **internet-exposed servers** first.
3. For the rest, **alternate** between CVSS order and EPSS order. An extra computation caught 115 at the Critical-count budget, no worse than 112 from one source (at 1%, EPSS alone was better: 38 vs 34).
4. On exposed servers, fix Medium items in the same image swap or restart (effect not measured).
5. **Re-check daily** for new KEV additions. If you cannot patch now, block access or disable the feature first.

For deadlines, CISA [BOD 26-04](https://www.cisa.gov/news-events/directives/bod-26-04-prioritizing-security-updates-based-risk) (binding on US federal agencies) is a usable starting point. It asks about exposure, KEV, automatability and total control.

| Location | In KEV | Not in KEV |
|---|---|---|
| Internet-exposed | 3 days (14 if not automatable and partial impact) | 3 days if automatable and total, 14 if one of them, 60 if neither |
| Internal | 3 days if automatable and total, else 14 | 60 days if automatable, else at next system upgrade |

## 5. Apply it to your list

[`patch_order.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/patch-order) runs on Python 3.9+ with no extra packages. Read it before running.

```bash
curl -fsSLO https://blog.atomai.click/assets/data/patch-order/scripts/patch_order.py
python3 patch_order.py cves.txt              # one CVE per line
python3 patch_order.py inspector-report.csv  # Amazon Inspector CSV report
```

The script prints Korean headers. Rows look like this (rank, group, CVE, KEV date, EPSS, CVSS):

```text
1     KEV   CVE-2025-4123    2026-12-16    98.81%   6.1
...
6     다음  CVE-2023-38545   -             78.32%   9.8
```

`다음` means "next", the non-KEV group.

- It downloads the whole KEV and EPSS files and matches locally instead of querying per CVE, so **your vulnerability list does not leave the machine**.
- If data cannot be fetched it reports "unknown" (`확인 불가`) rather than "not listed", with exit code 2. Items without a CVE such as `GHSA-` are only counted.
- It does not know server exposure, so step 2 is yours. Inspector input was tested only with a sample file built from the documented [CSV report](https://docs.aws.amazon.com/inspector/latest/user/findings-managing-exporting-reports.html) column names.

Alternation zips the two sorted lists and skips CVEs already taken; ties break by the other score and then CVE ID, so output is reproducible.

## 6. Metrics

Instead of counting findings, measure from **start** (KEV listing time, or first detection if already listed) to **end** (rescan confirms it is gone), and report the **longest open item** rather than the average. A deployed patch is not the end: an old kernel may still be running.

## Limits

- The data cannot measure how often chaining happens; it only shows low severities are exploited too.
- KEV is a subset of exploitation and can be late. EPSS [learns from exploitation observations](https://www.first.org/epss/how-it-works) and predicts a broader notion of activity, so this is not an evaluation of EPSS.
- McNemar assumes independent CVEs, so p may be understated. Tie-heavy ranges were judged by month-level bootstrap 95% intervals.
- Not verified that a single organization's list shows the same ratios. NVD data is used without NVD endorsement; EPSS is [FIRST](https://www.first.org/epss) data.

## References

- [Source article (Korean)](https://blog.atomai.click/patch-order/) · [Scripts and raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/patch-order)
- [CISA/FBI Ivanti CSA advisory](https://www.cisa.gov/news-events/cybersecurity-advisories/aa25-022a) · [EPSS downloads](https://www.first.org/epss/data) · [NVD](https://nvd.nist.gov/)
- [Quiz](../quizzes/security/25-patch-prioritization-quiz.md)
