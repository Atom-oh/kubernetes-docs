# 验证 AI 迁移的遗留代码输出是否等价

> **re:Invent 2026 系列 · 第 30 篇**\
> **测试环境**：392 行的 COBOL 原程序（GnuCOBOL 3.2），Java 21 目标版本，Antigravity CLI 1.6.4 中的 Gemini Helium（每种方法在 low 设置下运行 10 次，在 medium 设置下运行 5 次）\
> **测量日期**：2026 年 12 月 26 日\
> **最后更新**：2026 年 12 月 28 日

无论是先编写需求，还是直接进行转换，等价性的参照都是**原程序的输出**。如果文档和代码犯了同一个错误，那么将两者进行比较也会通过。

```mermaid
flowchart LR
  I[Frozen inputs] --> O[Run original COBOL] --> G[Expected files + exit code]
  I --> N[Run translated Java<br/>in a container without network] --> C[Byte comparison]
  G --> C
```

## 1. 生成参照结果

使用与生产环境**相同的编译器和选项**生成输出。本实验使用了：

```bash
cobc -x -std=ibm -fno-arithmetic-osvs -fbinary-truncate -fsign=ebcdic
```

将 48 个评分输入（20 个普通输入、28 个边界输入）保存在智能体无法访问的位置；只有三个输出文件的所有字节和退出代码都匹配时，才算一个测试用例匹配。IBM 编译器对溢出的处理可能有所不同。

## 2. 语法之外的规则：字段的形态

| 原始行为 | 常见误译 |
|---|---|
| `0 - 1` 写入 `PIC 9`（无符号）后得到 1 | -1 |
| `COMPUTE WS-DAYS(PIC 9(3)) = a - b` 的结果是 `abs(a-b) % 1000` | `a - b` |
| `WRITE NEW-REC FROM ACCT-REC`：未触及的字段会保留原字节 | 解析为数字后再重新格式化（`…4` 和 `…D` 都会变成 `D`） |
| 七位的报表字段会丢弃高位数字 | 输出所有数字 |

```java
BigDecimal wsDaily = wsRate.divide(BigDecimal.valueOf(wsYearDays), 8, RoundingMode.DOWN); // PIC 9V9(8)
wsDays = Math.abs(wsTxnDay - wsLastDay) % 1000;                                          // PIC 9(3), unsigned
```

保留读入的 80 字节记录，并且**只覆盖已更改的字段**，可以避免字节差异。

## 3. 结果（low 设置，每种方法运行 10 次）

| 方法 | 普通输入 | 边界输入平均值（共 28 个） | 耗时 | 输出 token 数 |
|---|---|---:|---:|---:|
| 直接转换 | 200/200 | 23.4（21–27） | 60 秒 | 11.8k |
| 先编写文档 | 200/200 | 24.5（22–27） | 91 秒 | 19.0k |
| 转换后重新审查 | 200/200 | 24.8（23–26） | 73 秒 | 14.9k |
| 仅编写文档 | 180/200 | 22.5（16–26） | 57 秒 | 10.9k |

- “仅编写文档”的耗时和 token 数不包括撰写文档所花的时间。
- 在置换检验中，“先编写文档”与“直接转换”之间相差 1.1 个用例，p = 25%，未达到预设的 2.5%。这并不能证明两者**没有**差异。
- 对于能看到源代码的三种方法，如果只测试普通输入，所有测试都会通过。在它们 30 次运行中出现的 113 个失败，大多与 COBOL 存储数字的方式有关，而不是业务规则。
- 在 medium 设置下，四种方法的平均值都在 27.2–27.4 之间。这并非原计划要探讨的问题，而且只是一个模型的表现。

## 4. 文档错误被带入代码

十份文档中，280 个单元格有 246 个正确、32 个缺失、2 个错误。其中两份文档称提款计数器下溢时会变成 `9`；根据这两份文档构建的四个 Java 程序（每份文档对应两个）都计算出 `(cnt + 9) % 10`（原程序的结果是 1）。审查文档无法发现这个问题；只有**从一笔冲正开始且没有提款**的输入才能暴露它。直接转换在 10 次运行中也有 2 次犯了同样的错误。

给每条规则描述附上一个通过运行原程序验证的输入，并将未经验证的描述标记为“需要对照原程序验证”。在一次小规模规则变更中（五对），有文档并未改变最终生成的 Java；还有一次只更新了代码，文档却未更新。

## 5. 验证流程

1. 运行原程序并保存输入/输出对（遮蔽个人数据）。
2. 对每个字段，测试 0、最大值、最大值 + 1 和负数；另外加入日期逆序、闰年和年末的情况、空文件以及乱序输入。
3. 只给智能体一个带预期输出的练习输入，并隐藏评分输入及其答案；同时阻止读取沙箱之外的内容。
4. 比较字节和退出代码。
5. 记录每处差异的原因，并同时修正代码和文档。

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

## 6. 局限

本实验只涉及一个 392 行的程序和一个模型；不要将结论推广到大型系统、数据库、界面或其他模型。未尝试 Kiro 的规格功能和属性测试。文档评分是由 AI 作出的判断，且仅由撰写文档的智能体部分复核，并非人工评审，因此 246 个正确单元格这个结果偏乐观。

## 参考资料

- [让 AI 迁移旧版 COBOL（韩文）](https://blog.atomai.click/cobol-spec-migration/) · [源代码、提示词、脚本和原始数据](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/cobol-spec-migration)
- [GnuCOBOL](https://gnucobol.sourceforge.io/) · [Kiro Specs](https://kiro.dev/docs/specs/)

[测验](../quizzes/ai-ml/13-legacy-code-migration-verification-quiz.md)
