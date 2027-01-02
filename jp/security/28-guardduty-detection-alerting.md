# GuardDuty：検知からアラートまで――遅延、集約、ギャップの確認

> **re:Invent 2026 シリーズ・第15回**\
> **テスト環境**：オハイオリージョン（us-east-2）、既存の検出器は変更なし（S3 と Lambda の保護を有効、検出結果の公開頻度は6時間）\
> **測定日**：2026年12月27日\
> **最終更新日**：2026年12月28日

GuardDuty を有効にすることと、アラートを受け取ることは別の話です。このページでは、無害な操作を使って検知とアラートの所要時間を測定し、アラートから情報が抜け落ちる箇所と、その確認方法を示します。Runtime Monitoring については[Runtime Security](./08-runtime-security.md)を参照してください。

## 1. 経路

```mermaid
flowchart LR
    E[CloudTrail, S3 data events,<br/>Lambda network logs, S3 object scan] --> D[Detector<br/>per Region]
    D --> F[Finding]
    F --> B[EventBridge rule] --> T[SNS, SQS, tickets]
```

- **EventBridge ルールがなければ、アラートもありません**（Security Hub CSPM と S3 エクスポートは別の経路です）。
- 入力の有効化範囲はそれぞれ異なります。CloudTrail の管理イベントは[常に有効](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_data-sources.html)ですが、S3 データイベントには S3 保護が必要です。また、**S3 オブジェクトの内容をスキャンするには、バケットごとに[マルウェア保護プラン](https://docs.aws.amazon.com/guardduty/latest/ug/gdu-malware-protection-s3.html)が必要です**。

## 2. 結果

各操作を12分間隔で5回実行しました（テストファイルは[EICAR](https://www.eicar.org/download-anti-malware-testfile/)標準文字列です。操作時刻、`CreatedAt`、SQS への到着時刻を記録しました）。

| 操作 | 検出結果の種類（重要度） | 検出結果の作成時間、中央値（最小～最大） | アラート到着時間 |
|---|---|---|---|
| EICAR をアップロード | `Object:S3/MaliciousFile` (8.0) | 1.1s (0.8–1.5) | 26.2s |
| パブリックアクセスブロックを無効化 | `Policy:S3/BucketBlockPublicAccessDisabled` (2.0) | 8m58s (7:32–9:28) | 9m6s |
| サーバーアクセスログ記録を無効化 | `Stealth:S3/ServerAccessLoggingDisabled` (2.0) | 8m55s (7:18–9:28) | 9m7s (ラウンド1) |

AWS によると、[ログベースの検知には約15分かかり](https://aws.amazon.com/blogs/security/get-to-know-amazon-guardduty-runtime-monitoring-for-amazon-ec2/)、SLA はありません。これらは1日分のサンプルです。

**最終状態が同じでも、結果は異なります。** ログ記録をオフにしたバケットは5/5で検出されましたが、最初からログ記録が有効でなかったバケットは0/5でした。プランが作成される前にアップロードされたファイルや、プランのないバケットにアップロードされたファイルも0/5でした。検出結果が示すのは**操作**です。既存の設定ミスは[Security Hub CSPM の S3 コントロール](https://docs.aws.amazon.com/securityhub/latest/userguide/s3-controls.html)または AWS Config で、既存オブジェクトは[オンデマンドスキャン](https://docs.aws.amazon.com/guardduty/latest/ug/malware-protection-s3-on-demand.html)で確認してください。

## 3. 検出結果の集約

1つのロールで5つのバケットのログ記録を無効にしたところ、新しいアラートが生成されたのは最初のバケットだけでした。残りは[既存の検出結果に統合](https://docs.aws.amazon.com/guardduty/latest/ug/finding-aggregation.html)されました（`Count` は5）。[スケジュールされた時刻](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_findings_eventbridge.html)に届いた更新の1件には、**最後のバケットだけ**が記載されていました。バケット2～4はどのアラートにも現れませんでした。集約条件は種類によって異なります。

したがって、通知がないからといって終わりではありません。該当する呼び出しをすべて CloudTrail で検索してください。

```bash
aws cloudtrail lookup-events --region us-east-2 --start-time 2026-12-27T03:10:00Z \
  --lookup-attributes AttributeKey=EventName,AttributeValue=PutBucketLogging \
  --query 'Events[].CloudTrailEvent' --output json |
jq -r '.[] | fromjson
  | select(.errorCode == null and .requestParameters.BucketLoggingStatus.LoggingEnabled == null)
  | [.eventTime, .requestParameters.bucketName,
     .userIdentity.sessionContext.sessionIssuer.userName // .userIdentity.arn] | @tsv'
```

公開頻度は15分または1時間に設定できます。[Detective のドキュメント](https://docs.aws.amazon.com/detective/latest/userguide/detective-recommendations.html)では15分が推奨されています（GuardDuty の料金への影響はありません。ここでは変更していません）。

```bash
# not run. In Organizations only the administrator account can change it
aws guardduty update-detector --detector-id <detector-id> --finding-publishing-frequency FIFTEEN_MINUTES
```

## 4. 重要度フィルター

[ドキュメントにある例](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_findings_eventbridge.html)の `"severity": [{"numeric": [">=", 4]}]` を使うと、重要度が Low のバケット設定に関する検出結果は届きません。これらを除外すること自体は問題ありませんが、「アラートなし」は「何も起きていない」という意味ではありません。重要度で破棄するのではなく、**振り分けてください**。High 以上はページングに、Low と Medium は日次の通知先に送ります。

## 5. 検出結果が生成されなかった操作

新しいロールによる一括読み取りと削除、VPC 外の Lambda からのテストドメイン検索、ドキュメント用に予約されたアドレスを含む脅威リスト項目への接続では、5回の実行で検出結果が生成されませんでした。**これは GuardDuty がそれらを検知できないという意味ではありません。** 異常検知の検出結果は学習済みの振る舞いと比較します（[S3 の種類](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_finding-types-s3.html)）。[Lambda 保護](https://docs.aws.amazon.com/guardduty/latest/ug/lambda-protection.html)は現在フローログを読み取り、脅威リストは[パブリックにルーティング可能なアドレスにのみ適用されます](https://docs.aws.amazon.com/guardduty/latest/ug/guardduty_upload-lists.html)。Lambda に EC2 用のテスト手順を流用しないでください。re:Invent 2026 の[SEC501](https://youtu.be/OJh5UYolGPM)では、悪意のあるイベントがまれな場合、検出器の精度が高くても大半は誤警報になるため、単一のイベントではなく**イベントの集まり**に対してアラートを上げると説明されています。

## 6. アカウントの確認

[`check-gaps.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/guardduty-findings-timing)（読み取り専用、Python と boto3 を使用）は、無効な保護、未スキャンのバケット、アラート経路のない重要度を検出します。終了コードは0/10/30（問題なし／ギャップあり／読み取り失敗）です。検出器はリージョンごとに存在するため、リージョンごとに実行してください。デフォルトのイベントバスのみを読み取り、受信先は確認しません。出力は韓国語です。

```bash
python3 check-gaps.py --region us-east-2 --bucket <bucket-name>
```

最小限のアラート設定は、SNS トピック、`aws:SourceArn` を使ってそのルールからの発行に制限するトピックポリシー、そして `detail.service.count` を含む入力トランスフォーマーです。`count` が増えていた場合は、CloudTrail で繰り返された呼び出しを探してください。

### サンプル検出結果の限界

`create-sample-findings` で確認できるのは、ルールと受信先が接続されていることだけです。API と EventBridge のタイトルには `[SAMPLE]` が付かないため、`service.additionalInfo.sample` を確認してください。サンプルを繰り返し実行すると一度に届くため、**更新遅延は再現されません**。スキャン範囲と検知時間も再現されません。

## 推奨する順序

1. 使用する各リージョンで、検出器とアラートのギャップを確認します。
2. アップロード先のバケットでマルウェア保護プランを有効にし、[`ACTIVE` を確認してから](https://docs.aws.amazon.com/guardduty/latest/ug/how-malware-protection-for-s3-gdu-works.html)テストします（[料金](https://aws.amazon.com/guardduty/pricing/)）。
3. 公開頻度を決定します。
4. Security Hub CSPM または Config で既存の設定ミスを見つけます。
5. 組織固有の禁止操作について、[カスタム検出ルール](https://docs.aws.amazon.com/guardduty/latest/ug/custom-detection-rules.html)を確認します（未テスト）。

## 制限事項

11種類の操作を各5回実施しました（Lambda の繰り返し実行は独立した試行ではありません）。リージョンは1つで、少なくとも180分間待機しました。更新時刻と、サンプルアラートの繰り返し配信はそれぞれ1回だけ観測しました。異常検知が発動する条件、パブリックアドレスを含む脅威リスト、および[プレビュー機能](https://docs.aws.amazon.com/guardduty/latest/ug/what-is-guardduty.html)（調査）は検証していません。

## 参考資料

- [元記事（韓国語）](https://blog.atomai.click/guardduty-detection-gaps/) · [スクリプトと生データ](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/guardduty-findings-timing)
- [IND3350 Visa セッション](https://youtu.be/U-u1nGpLzyY) · [クイズ](../quizzes/security/28-guardduty-detection-alerting-quiz.md)
