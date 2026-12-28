# Verifying Output Equivalence of AI-Migrated Legacy Code

> **re:Invent 2026 Series · Part 30**\
> **Test environment**: a 392-line COBOL original (GnuCOBOL 3.2), Java 21 target, Gemini Helium in Antigravity CLI 1.6.4 (10 runs per method at low, 5 at medium)\
> **Measured**: December 26, 2026\
> **Last Updated**: December 28, 2026

Whether you write requirements first or translate directly, the reference for equivalence is **the output of the original program**. Comparing the document with the code passes whenever both share the same mistake.

```mermaid
flowchart LR
  I[Frozen inputs] --> O[Run original COBOL] --> G[Expected files + exit code]
  I --> N[Run translated Java<br/>in a container without network] --> C[Byte comparison]
  G --> C
```

## 1. Producing the reference

Use output from the **same compiler and options** as production. This experiment used:

```bash
cobc -x -std=ibm -fno-arithmetic-osvs -fbinary-truncate -fsign=ebcdic
```

48 scoring inputs (20 ordinary, 28 boundary) were kept where the agent could not reach them, and a case matched only if all bytes of the three output files and the exit code matched. IBM compilers may handle overflow differently.

## 2. Rules outside the syntax: the shape of a field

| Original | Typical mistranslation |
|---|---|
| `0 - 1` into `PIC 9` (unsigned) gives 1 | -1 |
| `COMPUTE WS-DAYS(PIC 9(3)) = a - b` is `abs(a-b) % 1000` | `a - b` |
| `WRITE NEW-REC FROM ACCT-REC`: untouched fields keep their bytes | Parse to a number and reformat (`…4` and `…D` both become `D`) |
| A seven-digit report field drops high digits | Print everything |

```java
BigDecimal wsDaily = wsRate.divide(BigDecimal.valueOf(wsYearDays), 8, RoundingMode.DOWN); // PIC 9V9(8)
wsDays = Math.abs(wsTxnDay - wsLastDay) % 1000;                                          // PIC 9(3), unsigned
```

Keeping the 80-byte record as read and **overwriting only the changed fields** avoids the byte differences.

## 3. Results (low setting, 10 runs per method)

| Method | Ordinary inputs | Mean boundary (of 28) | Time | Output tokens |
|---|---|---:|---:|---:|
| Direct translation | 200/200 | 23.4 (21–27) | 60 s | 11.8k |
| Document first | 200/200 | 24.5 (22–27) | 91 s | 19.0k |
| Translate then re-review | 200/200 | 24.8 (23–26) | 73 s | 14.9k |
| Document only | 180/200 | 22.5 (16–26) | 57 s | 10.9k |

- The time and tokens for "document only" do not include writing the document.
- The 1.1-case difference between "document first" and "direct" had p = 25% in a permutation test, short of the preset 2.5%. That does not prove there is **no** difference.
- For the three methods that saw the source, testing only ordinary inputs would have passed everything. Most of the 113 failures in their 30 runs were about how COBOL stores numbers, not business rules.
- At the medium setting all four averaged 27.2–27.4. That was not the planned question and is one model's behavior.

## 4. Document errors carried into code

Across ten documents, 246 of 280 cells were correct, 32 missing and 2 wrong. Two documents stated that the withdrawal counter underflows to `9`, and the four Java programs built from them (two per document) computed `(cnt + 9) % 10` (the original gives 1). Reviewing the document cannot find this; only an input that **starts with a reversal and no withdrawal** exposes it. Direct translation made the same error in 2 of 10 runs.

Attach to each rule sentence an input verified by running the original, and mark unverified sentences "needs verification against the original". On a small rule change (five pairs), having the document did not change the resulting Java, and once only the code was updated while the document stayed stale.

## 5. Verification procedure

1. Run the original and keep input/output pairs (mask personal data).
2. For each field include 0, max, max+1 and negatives; add reversed, leap-year and year-end dates, an empty file and shuffled order.
3. Give the agent only one practice input with its expected output and hide the scoring inputs and answers; also block reads outside the sandbox.
4. Compare bytes and exit code.
5. Record the cause of each difference and fix code and document together.

```bash
# The wrong Java from section 4. Needs Java 21 and Python 3 (no COBOL compiler)
git clone --depth 1 https://github.com/Atom-oh/tech-blog.git
cd tech-blog/assets/data/cobol-spec-migration
mkdir -p ~/cobol-lab/java ~/cobol-lab/new
javac -d ~/cobol-lab/java measured/runs/low/spec-01/Intpost.java
cp cases/boundary/b04-reversal-first/*IN ~/cobol-lab/new
java -cp ~/cobol-lab/java Intpost ~/cobol-lab/new
python3 scripts/compare-output.py cases/boundary/b04-reversal-first/ACCTOUT ~/cobol-lab/new/ACCTOUT \
  --lrecl 80 --fields account:1:8,balance:21:11   # exit 0 same, 1 different, 2 cannot compare
```

## 6. Limits

One 392-line program and one model; do not extend it to large systems, databases, screens or other models. Kiro's spec feature and property testing were not tried. Document scoring was an AI judgment partly rechecked by the authoring agent, not a person, so 246 correct cells is generous.

## References

- [Asking AI to migrate old COBOL (Korean)](https://blog.atomai.click/cobol-spec-migration/) · [source, prompts, scripts and raw data](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/cobol-spec-migration)
- [GnuCOBOL](https://gnucobol.sourceforge.io/) · [Kiro Specs](https://kiro.dev/docs/specs/)

[Quiz](../quizzes/ai-ml/13-legacy-code-migration-verification-quiz.md)
