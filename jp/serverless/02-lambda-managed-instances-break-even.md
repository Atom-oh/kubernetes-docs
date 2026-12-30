# Lambda Managed Instancesの損益分岐点

> **re:Invent 2026シリーズ · 第24回**\
> **テスト環境**: ソウルリージョン、`m8g.large` 3台、関数メモリ2,048 MB、Node.js 24、arm64\
> **測定日**: 2026年12月26日\
> **最終更新日**: 2026年12月28日

[Lambda Managed Instances](https://docs.aws.amazon.com/lambda/latest/dg/lambda-managed-instances.html)は、お客様のアカウント内のEC2インスタンスで関数を実行します。料金はインスタンスの稼働時間に加え、15%の管理手数料がかかります。比較には、稼働率ではなく**平均同時実行数**（1秒あたりの呼び出し回数 × 実行時間）を使います。すべての費用は請求書ではなく、公開されているオンデマンド料金に基づく**計算値**です。

## 1. 損益分岐点

```text
3 instances $0.3807/h ÷ one 2,048 MB function $0.0960/h ≈ 3.97 concurrent executions
```

- 現在512 MBで十分な場合、損益分岐点は**15.9**になります（Managed Instancesの最小値は2 GBです）。
- 最小キャパシティはデフォルトでインスタンス3台、環境3つです。ゼロまでスケールできますが、再スケールにかかる数分間は429が返されます。
- インスタンス数を変えずに環境あたりのスロット数を増やしても、損益分岐点となる同時実行数は変わらず、表示される稼働率だけが変わります。

## 2. 設定

```yaml
InstanceRequirements: { Architectures: [arm64], AllowedInstanceTypes: [m8g.large] }
CapacityProviderScalingConfig: { ScalingMode: Auto, MaxVCpuCount: 12 }
---
MemorySize: 2048
CapacityProviderConfig:
  LambdaManagedInstancesCapacityProviderConfig:
    CapacityProviderArn: !GetAtt Provider.Arn
    PerExecutionEnvironmentMaxConcurrency: 16
    ExecutionEnvironmentMemoryGiBPerVCpu: 2
FunctionScalingConfig: { MinExecutionEnvironments: 3, MaxExecutionEnvironments: 3 }
```

`MaxVCpuCount`は、プロバイダーが消費するEC2クォータの上限を設定します。CloudFormationはデプロイ時にバージョン（`$LATEST.PUBLISHED`）を発行するため、テンプレートに`AWS::Lambda::Version`を追加すると、環境の2つ目のセットが起動します（テストではインスタンスが6台）。

## 3. 結果（CPU処理4 ms、待機195 ms）

1つのスロットは、同時リクエストを1件処理できる位置です。環境3つ × 16 = 48スロットです。

| スロット使用率 | 結果 |
|---|---|
| 5% | 標準のLambdaのほうが安い |
| 13%、30%、60% | Managed Instancesのほうが安い（2,048 MBとの比較） |
| 30% | 標準の512 MB（100万回あたり1.54 USD）のほうがManaged（1.66 USD）より安い |

p50は213～216 ms、p99は223～229 msで、差はありませんでした。スケーリングを許可すると、60%は維持されず、新規起動時には45%（インスタンス4台）まで低下し、バースト直後には30%（インスタンス6台、`MaxVCpuCount: 12`の上限）まで下がりました。見積もりには**45%以下**を使ってください（いずれも観測は1回ずつ）。EC2の起動に13～16秒、新しい環境の準備に約1分かかりました。

## 4. CPUバウンドの関数

CPU処理が46 msの場合、ハンドラーの稼働率目標を30%にすると（実測33.8%）、**リクエストの27.7%が429になり**、ハンドラー外の時間のp50は285 msでした。最初にCPUが不足しました。CloudWatchでは、429のうち934件がCPU、1,285件が同時実行数に起因するとされました（2,401件中182件は理由なし）。必要なvCPU数 ≈ 1秒あたりの呼び出し回数 × CPU秒数（72 × 0.046 = 3.3、環境3つでは3 vCPU）。ハンドラー内の時間ではキュー待ちが分からないため、呼び出し元でのレイテンシを測定してください。

## 5. 429とスピルオーバー

```js
try {
  return await invoke(managed, event);
} catch (e) {
  if (e.name !== 'TooManyRequestsException') throw e;  // spill only on 429
  return await invoke(standard, event);
}
```

過負荷が続く場合、**すぐにスピルオーバーさせる**ほうが、先に3回リトライするよりレイテンシの増加が小さく（+10.6 ms対+186.9 ms）、スピル率はほぼ同じでした（31.3%対30.0%）。タイムアウトやその他のエラーではスピルオーバーさせないでください。すでに実行されている可能性があります。`maxAttempts: 1`でSDKのリトライを制御します。スピルしたリクエストはアカウントの同時実行数を使うため、余裕があるか確認してください。

## 6. 移行前に確認すること

- 1つの環境が複数のリクエストを処理するため、Node.jsなどのスレッド型ランタイムではグローバル変数内のリクエスト値が混在します（Pythonではプロセスが分かれます）。20人のユーザーによる200件の呼び出しのうち170件で、別のユーザーの値が取得されました（標準のLambdaでは0件）。`/tmp`はすべてのランタイムで共有されます。
- タイムアウトを超えたコードは強制終了されません。`context`で残り時間を確認してください（ドキュメント上の記載で、テストはしていません）。
- VPC経路（NATまたはVPCエンドポイント）を費用に含めてください。EC2の割引は管理手数料には適用されません。
- 計算ツール: [`breakeven.py`](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/lambda-managed-instances-break-even/scripts)。例: 月8,000万回の呼び出し、200 ms、2 GB、ピーク時の2倍の場合、Managedは305.37 USD、標準は442.67 USD（推定。インスタンスディスク11.49 USDを含み、`--ebs-gb 42`を指定）。上記の3.97と15.9にはディスク費用を含みません。ピーク時の6倍の処理能力を持つフリートを1か月中ずっと稼働させる場合（スロット使用率45%と仮定）、損益分岐点には達しません。ピーク時の6倍の処理能力を1日1時間だけ稼働させる場合、見積もりは約317 USDで、標準の約443 USDを下回ります。

## 制限事項

関数1つ、インスタンス3台、1日間の検証です。ほかのインスタンスタイプや言語、実際のデータベース、AZ障害、Savings Plansの請求額は確認していません。

## 参考資料

- [元記事（韓国語）](https://blog.atomai.click/lambda-managed-instances-break-even/) · [スクリプトと生データ](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/lambda-managed-instances-break-even)
- [スケーリング](https://docs.aws.amazon.com/lambda/latest/dg/lambda-managed-instances-scaling.html) · [料金](https://aws.amazon.com/lambda/pricing/) · [クイズ](../quizzes/serverless/02-lambda-managed-instances-break-even-quiz.md)
