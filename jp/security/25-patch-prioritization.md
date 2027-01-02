# CVSS、EPSS、KEVによる脆弱性パッチの優先順位付け

> **re:Invent 2026シリーズ · 第10回**\
> **データ**: CISA KEVリリース（2026年12月23日）、月初のEPSSファイル18件（2025年7月～2026年12月）、NVDミラー\
> **収集日**: 2026年12月26日\
> **最終更新日**: 2026年12月28日

このページでは、公開データ18か月分を用いて、深刻度だけで並べた場合（主にCVSS）に見落とされるものを評価し、その後、並べ替えの手順を示します。AWSリソースは使用していません。

## 1. 各情報源が答える問い

| 情報源 | 問い | 形式 |
|---|---|---|
| [CVSS](https://www.first.org/cvss/v4-0/specification-document) | 悪用された場合の深刻度はどの程度か | 0～10（9.0以上はCritical、7.0はHigh、4.0はMedium） |
| [EPSS](https://www.first.org/epss/) | 30日以内に悪用活動が観測される確率はどの程度か | 0～100%、毎日更新 |
| [KEV](https://www.cisa.gov/known-exploited-vulnerabilities) | 悪用が確認されているか | CISAのリストに掲載されているかどうか |

CVSSユーザーガイドは、[Baseスコアだけでリスクを判断しないよう](https://www.first.org/cvss/v4-0/user-guide)述べています。スコアはCVEごとに付けられるため、**同じサーバー上の別の脆弱性と連鎖するかどうか**も示せません。2025年7月のSharePoint攻撃では、CISAは2つの脆弱性（どちらもMicrosoftの評価では9.0未満）が[組み合わせて使われた](https://www.cisa.gov/news-events/alerts/2025/07/20/update-microsoft-releases-guidance-exploitation-sharepoint-vulnerabilities)と説明しました。その[EPSSは、KEVへの掲載日（7月22日）まで1%未満](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/patch-order)でした。

## 2. 評価方法

「まずKEVを修正すればKEVをうまく捕捉できる」という循環論法を避けるため、期間を区切りました。

```mermaid
flowchart LR
    A[CVSS and EPSS<br/>as of the 1st] --> B[drop existing KEV]
    B --> C[take top k by CVSS<br/>or by EPSS]
    C --> D[score against CVEs added<br/>to KEV before the next 1st]
```

- 18回の評価を行い、各回で28万～41万件のCVEを順位付けしました。`k`はその日のCritical件数（全体の約14%）です。評価対象は、494件の新規KEV項目のうち、順位付けを行った日にすでに公開されていた243件です。無作為に選んだ場合、34件を捕捉すると予想されます。
- スコアは**その日時点のもの**です。NVDは[KEV項目の分析を優先](https://www.nist.gov/news-events/news/2026/04/nist-updates-nvd-operations-address-record-cve-growth)しているため、現在のスコアには後知恵が含まれます。
- 結果を見る前に、ルールを[ファイルに固定](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/patch-order)しました。同点は無作為に選んだ場合の期待値として数えています（2025年7月1日には、CVSS 9.8のCVEが25,490件ありました）。

## 3. 結果

- **KEV項目1,867件のうち214件**（11.5%）は7.0未満でした。全CVEでは47.3%です。CVSSが役に立たないわけではありませんが、7未満をすべて後回しにすると、悪用された脆弱性の約9件に1件を見逃します。
- 評価対象243件のうち、「Criticalのみ」では112件を捕捉し、**131件を見逃しました**（Highが99件、7未満が30件、スコアなしが2件）。

| 条件（CVSSとEPSS、早期に捕捉した件数） | 結果 | 判定 |
|---|---|---|
| 18か月、Critical件数相当の予算 | 112対101 | 差があるとは言えない（McNemar p=0.33） |
| 直近6か月（EPSS v5）、Critical件数相当の予算 | 52対29 | CVSSが優位（p=0.0008） |
| 最初の12か月（EPSS v4）、上位10% | 36対65 | EPSSが優位 |

予算が小さい場合（1～5%）、全期間を通じてEPSSのほうが多く捕捉しましたが、直近のモデル期間では確認されませんでした。Critical件数相当の予算では、両方が捕捉したのは54件だけだったため、どちらか一方に頼ると、もう一方が捕捉した47～58件を見逃します。

**順位付けより大きな隔たり**：新たにKEVに追加された494件のCVEのうち、**251件（51%）は順位付けを行った日にはまだ公開されていませんでした**。公開から1日以内に掲載されたものは29%、7日以内は44%、30日以内は59%で、中央値は12日でした（結果を見た後に算出）。順位付けの方法にかかわらず、月次のサイクルでは遅すぎます。

## 4. 推奨する順序

これは測定結果と公式ガイダンスに基づく**著者の判断**です。

1. **KEV項目を最優先**します。スコアが低くても同様です（[FIRSTもEPSSにかかわらず優先するよう勧めています](https://www.first.org/epss/using-epss)）。例外として、インターネットに公開され、自動化可能で、悪用されると完全な制御を許すKEV以外の脆弱性は、14日の期限が設定された内部サーバー上のKEV項目より先に対応します。
2. KEV項目の中では、**インターネットに公開されたサーバー**を優先します。
3. 残りは、CVSS順とEPSS順を**交互に**採用します。追加の計算では、Critical件数相当の予算で115件を捕捉し、単一の情報源による112件を下回りませんでした（1%ではEPSS単独のほうが優れており、38対34でした）。
4. 公開サーバーでは、同じイメージの入れ替えや再起動の際にMedium項目も修正します（効果は測定していません）。
5. 新しいKEV項目が追加されていないか、**毎日再確認**します。今すぐパッチを適用できない場合は、まずアクセスを遮断するか、機能を無効にします。

期限については、CISAの[BOD 26-04](https://www.cisa.gov/news-events/directives/bod-26-04-prioritizing-security-updates-based-risk)（米国連邦機関に対する拘束力あり）が、実用的な出発点になります。これは、公開状況、KEV掲載の有無、自動化可能性、完全な制御につながるかどうかを考慮するよう求めています。

| 場所 | KEV掲載あり | KEV掲載なし |
|---|---|---|
| インターネットに公開 | 3日（自動化できず、影響が部分的な場合は14日） | 自動化可能で完全な制御につながる場合は3日、どちらか一方の場合は14日、どちらにも当てはまらない場合は60日 |
| 内部 | 自動化可能で完全な制御につながる場合は3日、それ以外は14日 | 自動化可能な場合は60日、それ以外は次回のシステムアップグレード時 |

## 5. 自分のリストに適用する

[`patch_order.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/patch-order)は、追加パッケージなしでPython 3.9以降で実行できます。実行前に内容を確認してください。

```bash
curl -fsSLO https://blog.atomai.click/assets/data/patch-order/scripts/patch_order.py
python3 patch_order.py cves.txt              # one CVE per line
python3 patch_order.py inspector-report.csv  # Amazon Inspector CSV report
```

このスクリプトは韓国語の見出しを出力します。行は次のようになります（順位、グループ、CVE、KEVの日付、EPSS、CVSS）。

```text
1     KEV   CVE-2025-4123    2026-12-16    98.81%   6.1
...
6     다음  CVE-2023-38545   -             78.32%   9.8
```

`다음`は「次」を意味し、KEV以外のグループを表します。

- KEVとEPSSのファイル全体をダウンロードしてローカルで照合するため、CVEごとに問い合わせる必要はありません。**脆弱性のリストがマシンの外に出ることはありません**。
- データを取得できない場合、終了コード2で「未掲載」ではなく「不明」（`확인 불가`）と報告します。`GHSA-`など、CVEを含まない項目は件数のみを数えます。
- サーバーへの公開状況は判定できないため、手順2の判断は利用者が行ってください。Inspectorの入力は、文書化された[CSVレポート](https://docs.aws.amazon.com/inspector/latest/user/findings-managing-exporting-reports.html)の列名を使って作成したサンプルファイルでのみテストしました。

交互に並べる処理では、2つのソート済みリストを交互に取り込み、すでに取り込んだCVEは飛ばします。同点の場合は、もう一方のスコア、次にCVE IDで順位を決めるため、出力は再現可能です。

## 6. 指標

検出結果の件数を数える代わりに、**開始**（KEVへの掲載時刻、または掲載済みの場合は初回検出時刻）から**終了**（再スキャンで問題が解消したことを確認した時刻）までを測定し、平均ではなく**未解決期間が最長の項目**を報告します。パッチを適用しただけでは終了ではありません。古いカーネルがまだ稼働している可能性があります。

## 制限事項

- このデータでは、脆弱性の連鎖がどの程度の頻度で起きるかは測定できません。深刻度の低い脆弱性も悪用されることを示すにとどまります。
- KEVは悪用事例の一部であり、掲載が遅れることもあります。EPSSは[悪用の観測結果から学習し](https://www.first.org/epss/how-it-works)、より広い意味での活動を予測するため、これはEPSSの評価ではありません。
- McNemar検定はCVEが互いに独立していることを仮定するため、p値は過小評価されている可能性があります。同点が多い範囲については、月単位のブートストラップによる95%区間で評価しました。
- 1つの組織のリストでも同じ比率になるかどうかは検証していません。NVDのデータを使っていますが、NVDの推奨を意味するものではありません。EPSSは[FIRST](https://www.first.org/epss)のデータです。

## 参考資料

- [原文記事（韓国語）](https://blog.atomai.click/patch-order/) · [スクリプトと生データ](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/patch-order)
- [CISA/FBIのIvanti CSA勧告](https://www.cisa.gov/news-events/cybersecurity-advisories/aa25-022a) · [EPSSのダウンロード](https://www.first.org/epss/data) · [NVD](https://nvd.nist.gov/)
- [クイズ](../quizzes/security/25-patch-prioritization-quiz.md)
