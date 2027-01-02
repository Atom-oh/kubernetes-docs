# 測定に基づくCPUターゲット追跡のしきい値設定

> **re:Invent 2026シリーズ · 第25回**\
> **テスト環境**: ソウルリージョン、`m7g`、`m8g`、`m9g`、`m7i` xlarge（各タイプ新規サーバー5台）、PostgreSQL 18.7の読み取り処理とGo製Web負荷\
> **測定日**: 2026年12月26日\
> **最終更新日**: 2026年12月28日

CPUターゲットは固定値ではありません。**レイテンシの上限**、**新しい容量が応答を開始するまでの時間**、**リクエストの増加率**によって決まります。このページではEC2 Auto Scalingグループを使用します。Kubernetesのスケーリングシグナルについては、[KEDA](./01-keda.md)と[Karpenter](./02-karpenter.md)を参照してください。

## 1. vCPUと使用率

Intelの`m7i`のvCPUはSMTスレッドですが、GravitonのvCPUは物理コアです（`lscpu | grep 'Thread(s) per core'`）。`taskset`を使ったテストでは、1つのコアの2スレッドで1.26～1.29倍の性能が得られました。PostgreSQLでCPU使用率が50%のとき、`m7i`はすでに最大スループットの57%、`m9g`は50%を使用していました（Webではそれぞれ52%と47%）。**残りの容量をCPU%から読み取るのではなく、リクエスト数で測定してください。**

## 2. スループットとレイテンシ

| 最大スループット | m8g → m9g | 1ドルあたり |
|---|---|---|
| Web | +33% | +22% |
| PostgreSQL読み取り | +35% | +24% |

| Webのp99（3回の中央値） | CPU 50% | 70% | 85% | 90% |
|---|---|---|---|---|
| `m7i` | 4.6 ms | 8.4 ms | 16.7 ms | 24.2 ms |
| `m9g` | 2.6 ms | 5.9 ms | 11.0 ms | 13.4 ms |

`m9g`はCPU使用率80%まではレイテンシが低く、85%以上では両者の範囲が重なりました。Webのp99が10 ms以内となるCPU使用率の上限は、`m9g`で80%、`m7i`で61～69%でした。5 msの場合は、それぞれ60～61%と48～49%でした。これらは読み取り専用のCPUバウンド負荷であり、製品のランキングを示すものではありません。

## 3. 新しいサーバーが応答を開始するまでの時間

```mermaid
flowchart LR
    M[3 one-minute<br/>or 3 ten-second points] --> A[Alarm] --> E[Instance starts] --> R[First response]
```

| 指標（各3回実行） | 負荷開始から最初の応答までの中央値 |
|---|---|
| 1分 | 5分4秒 |
| [10秒CPU](https://aws.amazon.com/about-aws/whats-new/2026/11/ec2-performance-status-checks/) | 1分12秒 |

時間の大半は検知に費やされました。アラームから最初の応答までは12～20秒でした（単一バイナリのアプリ）。これにアプリケーションの起動時間を加えてください。条件は、ターゲット50%、`m9g` 1台、CPU使用率が80%台前半の負荷（推定）です。負荷がターゲットをわずかに超えるだけの場合は、検知にさらに時間がかかることがあります。CPU使用率85%から始め、リクエストが毎分5%ずつ増加する条件では、`m9g`のp99は90～150秒で2倍になり、5分後には0.4～1.9秒に達しました。

```bash
aws ec2 create-metric-category --metrics CPUUtilization10Sec   # returns mc-...
# launch template: "Monitoring": {"Enabled": true, "MetricCategoryIds": ["mc-..."]}
# Attach to instances already running (documented method; not run in the post)
aws ec2 monitor-instances --instance-ids i-... --metric-category-ids mc-...
aws autoscaling put-scaling-policy --auto-scaling-group-name my-asg \
  --policy-name cpu --policy-type TargetTrackingScaling \
  --target-tracking-configuration '{"PredefinedMetricSpecification":
    {"PredefinedMetricType":"ASGAverageCPUUtilizationHighResolution"},"TargetValue":75}'
aws cloudwatch describe-alarms --alarm-name-prefix TargetTracking-my-asg \
  --query 'MetricAlarms[].[MetricName,StateValue]' --output text
```

`instance.cpu.utilization`はOpenTelemetryでの名称です。これを選ぶとアラームは`INSUFFICIENT_DATA`のままで、スケーリングは発生しませんでした。ポリシーを作成したら、アラームの状態を確認してください。詳細モニタリングと高解像度アラームには[CloudWatchの料金](https://aws.amazon.com/cloudwatch/pricing/)がかかります。[インスタンスのウォームアップ](https://docs.aws.amazon.com/autoscaling/ec2/userguide/as-scaling-target-tracking.html)はデフォルトでは有効になっていません。

## 4. しきい値の選び方

1. p99の上限を設定します。
2. オープンループ（ポアソン到着、予定時刻からレイテンシを測定）でCPU使用率50～95%を測定し、上限内に収まる最大の**リクエストレート**を見つけます。
3. `min(R ÷ (1 + g×t), R × (N−1)/N)`を計算します。Rは上限内に収まる最大のリクエストレート、gは毎分の増加率、tは待機時間（分）です。2つ目の項は、N台のサーバーのうち1台を失うケースを考慮します。
4. そのレートにおけるCPU使用率がターゲットです。

例（§2のWeb負荷よりも軽い単一リクエストを`m9g` 1台で実行）：7段階（50～95%）のうち、p99が10 ms以内に収まった最大値は13,754 req/s（CPU使用率85%）でした。毎分5%の増加が5分続く条件では、11,003 req/sとなり、ターゲットは**69**%です。10秒指標（1.3分）では80%、5 msの上限では49%でした。§2のWeb負荷（`m9g`、p99の上限10 ms）では、1分指標で65%、10秒指標で75%でした。

負荷ジェネレーターも検証してください。Goのジェネレーターは、`GOMAXPROCS`を引き上げるまでp99で1.8～2.3 ms遅れてリクエストを送信しており、サーバーのレイテンシが高いように見えていました。ジェネレーターのCPUに余裕があるかだけでなく、**予定どおりにリクエストが送信されたか**を記録してください。本番サーバーで最大負荷テストを実行しないでください。

## 5. 85%を使うべきでない場合

re:Invent 2026で、AWSの[CMP358](https://youtu.be/vXMzY7Bjr34)は、GravitonのフリートではCPU使用率85～90%までスケーリングを待てると提案しました。次の条件では、そのまま適用しないでください。

- レイテンシの上限が厳しい
- 起動が遅い、または急激なスパイクがある
- サーバー台数が非常に少ない
- CPUより先にディスク、ネットワーク、または接続数が飽和する
- シングルスレッドの負荷である
- SMTサーバーと物理コアのサーバーが混在するグループである

最初の3項目は測定と計算に基づき、残りの3項目は原則に基づいています。

## 参考資料

- [元記事（韓国語）](https://blog.atomai.click/graviton5-cpu-threshold/) · [スクリプトと生データ](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/graviton5-cpu-threshold)
- [M9gの提供状況](https://aws.amazon.com/about-aws/whats-new/2026/06/ec2-m9g-m9gd-instances-graviton5-processors-available/) · [高解像度指標によるスケーリング](https://docs.aws.amazon.com/autoscaling/ec2/userguide/policy-creating-high-resolution-metrics.html)
- [クイズ](../quizzes/autoscaling/04-cpu-target-tracking-threshold-quiz.md)
