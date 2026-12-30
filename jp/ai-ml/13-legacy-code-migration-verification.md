# AIで移行したレガシーコードの出力同等性を検証する

> **re:Invent 2026シリーズ · 第30回**\
> **テスト環境**: 392行のCOBOL原版（GnuCOBOL 3.2）、移行先はJava 21、Antigravity CLI 1.6.4上のGemini Helium（低設定で各手法を10回、中設定で5回実行）\
> **測定日**: 2026年12月26日\
> **最終更新日**: 2026年12月28日

先に要件を書く場合も、直接変換する場合も、同等性の基準となるのは**原版プログラムの出力**です。文書とコードを照合しても、両方に同じ誤りがあれば検出できません。

```mermaid
flowchart LR
  I[Frozen inputs] --> O[Run original COBOL] --> G[Expected files + exit code]
  I --> N[Run translated Java<br/>in a container without network] --> C[Byte comparison]
  G --> C
```

## 1. 基準データの作成

本番環境と**同じコンパイラおよびオプション**で生成した出力を使います。この実験では次のものを使いました。

```bash
cobc -x -std=ibm -fno-arithmetic-osvs -fbinary-truncate -fsign=ebcdic
```

48件の採点用入力（通常ケース20件、境界ケース28件）はエージェントが参照できない場所に保管しました。3つの出力ファイルすべての全バイトと終了コードが一致した場合にのみ、そのケースを一致と判定しました。IBMのコンパイラでは、オーバーフローの処理が異なる場合があります。

## 2. 構文の外にあるルール：フィールドの形

| 原版 | よくある誤訳 |
|---|---|
| `0 - 1` を `PIC 9`（符号なし）にすると 1 になる | -1 |
| `COMPUTE WS-DAYS(PIC 9(3)) = a - b` は `abs(a-b) % 1000` | `a - b` |
| `WRITE NEW-REC FROM ACCT-REC`：変更されていないフィールドは元のバイトを保持する | 数値に変換して再フォーマットする（`…4` と `…D` がどちらも `D` になる） |
| 7桁のレポートフィールドは上位の桁を切り捨てる | すべてを出力する |

```java
BigDecimal wsDaily = wsRate.divide(BigDecimal.valueOf(wsYearDays), 8, RoundingMode.DOWN); // PIC 9V9(8)
wsDays = Math.abs(wsTxnDay - wsLastDay) % 1000;                                          // PIC 9(3), unsigned
```

読み込んだ80バイトのレコードを保持し、**変更したフィールドだけを上書きする**ことで、バイトの差異を避けられます。

## 3. 結果（低設定、各手法10回）

| 手法 | 通常入力 | 境界ケース平均（28件中） | 時間 | 出力トークン数 |
|---|---|---:|---:|---:|
| 直接変換 | 200/200 | 23.4 (21–27) | 60 s | 11.8k |
| 文書を先に作成 | 200/200 | 24.5 (22–27) | 91 s | 19.0k |
| 変換後に再レビュー | 200/200 | 24.8 (23–26) | 73 s | 14.9k |
| 文書のみ | 180/200 | 22.5 (16–26) | 57 s | 10.9k |

- 「文書のみ」の時間とトークン数には、文書の作成時間と使用トークン数は含まれません。
- 「文書を先に作成」と「直接変換」の差は1.1ケースで、置換検定の p = 25% でした。事前に定めた2.5%には達していません。これは差が**ない**ことの証明にはなりません。
- ソースを参照した3つの手法は、通常入力だけでテストした場合、すべて合格していました。30回の実行で発生した113件の失敗の大半は、ビジネスルールではなくCOBOLでの数値の格納方法に関するものでした。
- 中設定では4つの手法すべての平均が27.2～27.4でした。これは計画していた検証課題ではなく、1つのモデルの挙動にすぎません。

## 4. 文書の誤りがコードに引き継がれた例

10件の文書では、280セル中246セルが正しく、32セルが欠落し、2セルが誤っていました。2件の文書には、出金カウンターがアンダーフローすると `9` になると記されていました。それらから作成した4つのJavaプログラム（各文書につき2つ）は `(cnt + 9) % 10` を計算していました（原版の結果は1です）。文書をレビューしても、この誤りは見つけられません。**取消から始まり、出金がない**入力を使って初めて明らかになります。直接変換でも、10回中2回で同じ誤りが発生しました。

各ルールの文に、原版を実行して検証した入力を添え、未検証の文には「原版との照合が必要」と記してください。小規模なルール変更（5組）では、文書の有無によって生成されるJavaは変わりませんでした。また一度は、文書を古いままにしてコードだけを更新していました。

## 5. 検証手順

1. 原版を実行し、入力と出力の組を保管する（個人データはマスキングする）。
2. 各フィールドについて、0、最大値、最大値+1、負の値を含める。さらに、逆順の日付、閏年と年末の日付、空ファイル、順序を入れ替えた入力を追加する。
3. エージェントには、期待される出力付きの練習用入力を1つだけ渡し、採点用の入力と答えは隠す。また、サンドボックス外の読み取りを禁止する。
4. バイトと終了コードを比較する。
5. 差異ごとに原因を記録し、コードと文書を一緒に修正する。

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

## 6. 限界

対象は392行のプログラム1つとモデル1つです。大規模システム、データベース、画面、その他のモデルにまで一般化しないでください。Kiroの仕様機能とプロパティベーステストは試していません。文書の採点はAIによる判断であり、作成エージェントが一部を再確認しただけで、人間による確認ではありません。そのため、246セル正解という結果は寛大な評価です。

## 参考資料

- [AIに古いCOBOLを移行させる（韓国語）](https://blog.atomai.click/cobol-spec-migration/) · [ソース、プロンプト、スクリプト、生データ](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/cobol-spec-migration)
- [GnuCOBOL](https://gnucobol.sourceforge.io/) · [Kiro Specs](https://kiro.dev/docs/specs/)

[クイズ](../quizzes/ai-ml/13-legacy-code-migration-verification-quiz.md)
