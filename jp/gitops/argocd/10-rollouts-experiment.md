# Argo Rollouts Experiments 詳細解説

> **サポート対象バージョン**: Argo Rollouts 1.10.2（過去の 1.8.3/Kubernetes 1.33 のレポートは別途記載）
> **最終更新日**: 2026年12月19日

## 目次

- [Experiment とは？](#what-is-an-experiment)
- [リソース階層と作成チェーン](#resource-hierarchy-and-creation-chain)
- [名前の生成規則](#name-generation-rules)
- [トラフィックルーティングの動作](#traffic-routing-behavior)
- [測定と判定: AnalysisRun](#measurement-and-verdict-analysisrun)
- [結果の伝播と Rollout の状態遷移](#result-propagation-and-rollout-state-transitions)
- [実例](#working-example)
- [kubectl プラグインでの確認](#observing-with-the-kubectl-plugin)
- [検証結果](#verification-results)
- [次のステップ](#next-steps)
- [参考資料](#references)
- [クイズ](#quiz)

## Experiment とは？

Experiment は、エフェメラルな ReplicaSet を作成して分析を実行する Argo Rollouts の CRD です。baseline/canary の比較、デプロイ前のチェック、実トラフィックを使った実験に対応しています。**ReplicaSet を別々に作成するだけでは、本番トラフィックは分離されません。** Service のセレクター、ルーター、テストトラフィックを明示的に設計してください。

| 項目 | Canary ステップ | Experiment ステップ |
|---|---|---|
| Pod | Rollout の canary ReplicaSet | 一時的な Experiment ReplicaSet |
| トラフィック | 基本的な canary では Pod の比率による近似。設定されている場合は重み付きルーティング | Service/ルーターの設定に応じた分離トラフィックまたは実トラフィック |
| 完了 | 新しい stable バージョンになり得る | クリーンアップ遅延ポリシーに従ってレプリカ数が 0 になる |
| 分析 | バージョン固有の品質指標 | baseline/canary 別の指標とテストトラフィック |

スタンドアロンの Experiment と Rollout の Experiment ステップの両方に対応しています。`specRef` と `weight` は **Rollout ステップテンプレート**に属します。スタンドアロンの Experiment では、セレクターと Pod テンプレートを直接定義します。

## リソース階層と作成チェーン

Rollout が Experiment ステップに到達すると、次のチェーンに沿ってリソースが作成されます。

![Rollout は Experiment を作成し、Experiment は spec.templates から baseline と canary の ReplicaSet を起動します。また、spec.analyses から AnalysisRun を作成し、templateName で参照される AnalysisTemplate が AnalysisRun の指標定義を提供します。](../../.gitbook/assets/en-gitops-argocd-10-rollouts-experiment-0.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-10-rollouts-experiment-0.html)

1. 更新が Experiment ステップに到達すると、Experiment が作成されます。初回作成では stable が確立され、通常の canary ステップはスキップされます。Experiment の動作を確認するには、**その後に Pod テンプレートを変更**してください。
2. コントローラーはテンプレートごとに ReplicaSet を作成し、要求されたレプリカが利用可能になるまで待ちます。Readiness と minReadySeconds が重要です。進行期限を超えると Experiment は失敗します。
3. すべてのレプリカが利用可能になると、`status.availableAt` が記録され、分析が開始されます。設定した `duration` はこの時点から計測されます。
4. 完了結果が伝播します。Successful の場合は次に進み、Failed/Error の場合は中止され、**Inconclusive の場合は一時停止**します。ReplicaSet/Service のクリーンアップは別の調整プロセスで行われます。

## 名前の生成規則

Experiment 関連リソースには体系的に名前が付けられるため、名前だけで所有する Rollout、リビジョン、ステップを特定できます。

| リソース | 規則 | 実測例 |
|----------|------|------------------|
| Experiment | `<rollout-name>-<new-version PodTemplateHash>-<revision>-<step-index>` | `demo-app-74d8d8b4fb-2-0` |
| ReplicaSet | `<experiment-name>-<template-name>` | `demo-app-74d8d8b4fb-2-0-baseline`, `demo-app-74d8d8b4fb-2-0-canary` |
| AnalysisRun | `<experiment-name>-<analysis-name>` | `demo-app-74d8d8b4fb-2-0-success-rate` |

上記の例は、`demo-app` Rollout のリビジョン 2 の更新における、ステップインデックス 0 の Experiment に由来します。[検証結果](#verification-results)のツリー出力に実際の階層が示されています。

これらはベース名です。Experiment/AnalysisRun の名前が重複した場合は、数値のサフィックスが追加されることがあります。実際のリソースを特定するには、ownerReferences と status を確認してください。

## トラフィックルーティングの動作

`app: demo-app` だけを選択する本番 Service は、Experiment の Pod も選択する可能性があります。ハッシュ固有のセレクターも実際に確認し、ハッシュが別であれば十分に分離されると思い込まないでください。この例では、本番 Service に `traffic-class: production` を設定し、Experiment テンプレートではこれを `experiment` に上書きする必要があります。他の Service やメッシュルートも確認してください。

以下は、Rollout の `spec.strategy.canary.steps` に記述する項目の**2つの代替例**です。Service を作成しても、外部トラフィックが自動的にその Service に接続されるわけではありません。

```yaml
- experiment:
    duration: 1m
    templates:
    - name: baseline
      specRef: stable
      service: {}
    - name: canary
      specRef: canary
      service: {}
```

```yaml
- experiment:
    duration: 1m
    templates:
    - name: baseline
      specRef: stable
      weight: 5
    - name: canary
      specRef: canary
      weight: 5
```

- `service: {}` は、そのテンプレート用の Service を作成します。デフォルトでは ReplicaSet と同じ名前が使われますが、`service.name` で上書きできます。宣言したコンテナーポートは、アプリケーションが実際にリッスンしているポートと一致させてください。
- `weight` はテンプレートごとに指定します。デフォルトの合計重みが 100 の場合、5 は 5% を意味します。カスタムの `maxTrafficWeight` を使う場合は、単位を確認してください。重みを設定すると Service も作成されます。
- 重み付き Experiment には対応するルーターが必要です。バージョン 1.10 のドキュメントでは ALB/Istio/SMI が列挙されています。通常の canary の重み付けに対応しているからといって、NGINX やすべてのプラグインが Experiment のトラフィック分割に対応しているとは限りません。

## 測定と判定: AnalysisRun

AnalysisRun は条件に基づいてプロバイダーの結果を評価します。以下は **AnalysisTemplate の spec の一部**で、プロバイダー全体は下の例に示します。成功率が欠落している場合や範囲外の場合は、両方の条件が false になり、Inconclusive となります。型が無効な場合、HTTP/収集エラーが発生した場合、または式エラーがある場合は、Error の経路に進みます。

```yaml
metrics:
- name: success-rate
  interval: 15s
  count: 3
  successCondition: let payload = default(result, {}); payload?.status == 'ok' && payload?.success_rate != nil &&
    asFloat(payload.success_rate) >= 0.95 && asFloat(payload.success_rate) <= 1
  failureCondition: let payload = default(result, {}); payload?.status == 'ok' && payload?.success_rate != nil &&
    asFloat(payload.success_rate) >= 0 && asFloat(payload.success_rate) < 0.95
  failureLimit: 1
  inconclusiveLimit: 1
  consecutiveErrorLimit: 2
```

| 条件 | 測定結果 |
|---|---|
| failureCondition=true | Failed。success より優先される |
| successCondition=true、failureCondition=false | Successful |
| どちらも false | Inconclusive |
| プロバイダーまたは式のエラー | Error |

success 条件のみを指定した場合、false は Failed を意味します。failure 条件のみを指定した場合、false は Successful を意味します。どちらの条件も指定しない場合、収集エラーのない測定は Successful となります。

| フィールド | 意味 | 上限を超えた場合の結果 |
|---|---|---|
| failureLimit | 許容される Failed の測定数 | Failed |
| inconclusiveLimit | 許容される Inconclusive の測定数 | Inconclusive |
| consecutiveErrorLimit | 連続する Error の許容数。デフォルトは 4 | Error |

`failureLimit: 1` の場合、2回目の失敗した測定で上限を超えます。`count` が数えるのは測定回数であり、HTTP リクエスト数ではありません。`count` なしで `interval` を指定すると無期限に繰り返されます。両方を省略すると、測定は1回だけ行われます。3つの測定期間が重なっていても、独立したサンプルが3つあることにはなりません。

## 結果の伝播と Rollout の状態遷移

![Experiment が Successful の場合は次に進み、Failed/Error の場合は中止され、Inconclusive の場合は一時停止します。クリーンアップは遅延ポリシーに従って行われます。](../../.gitbook/assets/en-gitops-argocd-10-rollouts-experiment-1.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-gitops-argocd-10-rollouts-experiment-1.html)

| Experiment の結果 | Rollout の動作 |
|---|---|
| Successful | 次のステップに進む |
| Failed / Error | 中止/Degraded。設定されたルーティング/レプリカのポリシーに従って stable を復元する |
| Inconclusive | `InconclusiveExperiment` で一時停止する。調査して、運用担当者が判断する |

バージョン 1.10 では、duration **と** analysis の両方が無条件に完了するまで待つわけではありません。必要な分析がすべて成功すれば、duration の経過前に Experiment が終了することがあります。未完了の必須分析が残っている場合は、duration 経過後も実行が続くことがあります。必須ではない分析は、duration が終了した時点で停止される場合があります。duration も必須分析も指定しない場合は、明示的に終了するまで実行されます。この例では duration を省略し、完了条件として有限回数の必須分析を使っています。

`scaleDownDelaySeconds` のデフォルトは 30 秒です。終端状態、Pod 数が 0 になること、Service が削除されることが同時に保証されるわけではありません。コントローラーは遅延後にスケールダウンし、利用可能なレプリカ数が 0 になった後で生成された Service を削除します。ReplicaSet/AnalysisRun オブジェクトは、履歴/GC ポリシーに従って残る場合があります。中止しても、データベースの変更や外部への副作用は取り消されません。

## 実例

これは**制御フローを学ぶための例**です。Rollouts 1.10.2/CRD とプラグインをインストールし、さらに `demo` namespace に以下の JSON を返す `metrics-mock` という名前の HTTP Service を別途用意してください。サーバーの実装は含まれていないため、これらのマニフェストを適用するだけでは成功が保証されません。固定値を返すモックでは、baseline/canary の品質や実トラフィックの比率は測定できません。

```json
{"status":"ok","success_rate":0.99}
```

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: demo
---
apiVersion: v1
kind: Service
metadata:
  name: demo-production
  namespace: demo
spec:
  selector:
    app: demo-app
    traffic-class: production
  ports:
  - name: http
    port: 9898
    targetPort: http
---
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: success-rate-check
  namespace: demo
spec:
  metrics:
  - name: success-rate
    interval: 15s
    count: 3
    successCondition: let payload = default(result, {}); payload?.status == 'ok' && payload?.success_rate != nil
      && asFloat(payload.success_rate) >= 0.95 && asFloat(payload.success_rate) <= 1
    failureCondition: let payload = default(result, {}); payload?.status == 'ok' && payload?.success_rate != nil
      && asFloat(payload.success_rate) >= 0 && asFloat(payload.success_rate) < 0.95
    failureLimit: 1
    inconclusiveLimit: 1
    consecutiveErrorLimit: 2
    provider:
      web:
        url: http://metrics-mock.demo.svc.cluster.local/metrics.json
        jsonPath: '{$}'
---
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: demo-app
  namespace: demo
spec:
  replicas: 3
  revisionHistoryLimit: 3
  progressDeadlineSeconds: 180
  selector:
    matchLabels:
      app: demo-app
  strategy:
    canary:
      steps:
      - experiment:
          scaleDownDelaySeconds: 30
          templates:
          - name: baseline
            specRef: stable
            replicas: 1
            metadata:
              labels:
                traffic-class: experiment
                experiment-role: baseline
            service: {}
          - name: canary
            specRef: canary
            replicas: 1
            metadata:
              labels:
                traffic-class: experiment
                experiment-role: canary
            service: {}
          analyses:
          - name: success-rate
            templateName: success-rate-check
            requiredForCompletion: true
      - setWeight: 20
      - pause:
          duration: 10s
  template:
    metadata:
      labels:
        app: demo-app
        traffic-class: production
      annotations:
        demo-revision: v1
    spec:
      containers:
      - name: app
        image: ghcr.io/stefanprodan/podinfo:6.15.0
        ports:
        - name: http
          containerPort: 9898
        readinessProbe:
          httpGet:
            path: /readyz
            port: http
        resources:
          requests:
            cpu: 50m
            memory: 64Mi
          limits:
            cpu: 500m
            memory: 128Mi
```

ファイルを適用し、専用のラボクラスターで最初の stable リビジョンを確立した後、Pod テンプレートのアノテーションを変更して Experiment ステップを実行します。これはコントローラーのフローを示すものであり、新しいイメージの品質を示すものではありません。Argo CD が管理するリソースの場合は、稼働中の状態にパッチを適用するのではなく、Git で変更してください。モックの成功率が 0.99 の場合は成功を確認でき、0.50 の場合は failureLimit を超えて中止され、成功率が欠落している場合は Inconclusive による一時停止を確認できます。その後、ラボリソースのクリーンアップ範囲を確認してください。

```bash
kubectl argo rollouts status demo-app -n demo --timeout=180s
# A second Pod-template revision exercises the steps; the image stays unchanged in this demo.
kubectl patch rollout demo-app -n demo --type merge \
  -p '{"spec":{"template":{"metadata":{"annotations":{"demo-revision":"v2"}}}}}'
kubectl argo rollouts get rollout demo-app -n demo --watch
```

`setWeight: 20` は、trafficRouting を使わない場合の Pod 比率による近似です。レプリカが3つでは、ユーザーリクエストのちょうど 20% になることは保証できません。実際の比較には、テストトラフィック、計装/スクレイピング、十分なサンプル数に加えて、以下の **Experiment ReplicaSet** のハッシュ引数が必要です。これらは `podTemplateHashValue: Baseline/Canary` フィールドではありません。

```yaml
args:
- name: baseline-hash
  value: '{{templates.baseline.podTemplateHash}}'
- name: canary-hash
  value: '{{templates.canary.podTemplateHash}}'
```

[指標の比較例](05-traffic-management.md#experiments)を参照してください。

## kubectl プラグインでの確認

`kubectl argo rollouts get rollout <name> --watch` を実行すると、Experiment 全体の階層（Experiment → ReplicaSet → Pod、および AnalysisRun）をリアルタイムで確認できます。以下の出力は、現在の例を新たに実行した結果ではなく、元の文書に記録された過去の 1.8.3 の結果です。そこに示された名前、時刻、クリーンアップのタイミングを、新しい 1.10.2 の結果として解釈しないでください。

```
$ kubectl argo rollouts get rollout demo-app -n demo
Name:            demo-app
Namespace:       demo
Status:          ◌ Progressing
Strategy:        Canary
  Step:          0/3
  SetWeight:     0
  ActualWeight:  0

NAME                                                  KIND         STATUS         AGE  INFO
⟳ demo-app                                            Rollout      ◌ Progressing  51s
├──# revision:2
│  ├──⧉ demo-app-74d8d8b4fb                           ReplicaSet   • ScaledDown   29s  canary
│  └──Σ demo-app-74d8d8b4fb-2-0                       Experiment   ◌ Running      29s
│     ├──⧉ demo-app-74d8d8b4fb-2-0-baseline           ReplicaSet   ✔ Healthy      29s
│     │  └──□ demo-app-74d8d8b4fb-2-0-baseline-gvgnq  Pod          ✔ Running      29s  ready:1/1
│     ├──⧉ demo-app-74d8d8b4fb-2-0-canary             ReplicaSet   ✔ Healthy      29s
│     │  └──□ demo-app-74d8d8b4fb-2-0-canary-jq6lb    Pod          ✔ Running      29s  ready:1/1
│     └──α demo-app-74d8d8b4fb-2-0-success-rate       AnalysisRun  ◌ Running      29s  ✔ 2
└──# revision:1
   └──⧉ demo-app-779c8779bf                           ReplicaSet   ✔ Healthy      51s  stable
```

この過去のトレースでは、リビジョン 2 のメイン ReplicaSet がスケールダウンされています。これは、他のステップ順序や Service/ルーターの設定でも本番トラフィックへの露出がないことを証明するものではありません。AnalysisRun の status には、事後分析に使える測定履歴が保持されます。

```
$ kubectl get analysisrun demo-app-74d8d8b4fb-2-0-success-rate -n demo \
    -o jsonpath='{.status.metricResults[0]}' | python3 -m json.tool
{
    "consecutiveSuccess": 2,
    "count": 2,
    "measurements": [
        {
            "finishedAt": "2026-07-17T01:24:09Z",
            "phase": "Successful",
            "value": "{\"error_rate\":0.004,\"status\":\"ok\",\"success_rate\":0.99}"
        },
        ...
    ],
    "name": "success-rate",
    "phase": "Running",
    "successful": 2
}
```

## 検証結果

元の文書では、1.8.3 のソースビルドと Kubernetes 1.33/kwok（実際のコントロールプレーンバイナリを使用し、ノード/Pod のライフサイクルをシミュレーション）で得られた以下の結果が報告されています。実行したマニフェスト一式、未加工の API ダンプ、ログは添付されていないため、このレビューでは報告内容を再現できません。これらは過去の観察結果であり、新しい 1.10.2 の結果でも、実トラフィック、Pod の Readiness、アプリケーション品質を示す証拠でもありません。

| 過去の項目 | 元のレポート |
|---------------|--------|
| Experiment ステップで Experiment が自動作成され、名前は `<rollout>-<PodHash>-<revision>-<step>` | 報告内容: `demo-app-74d8d8b4fb-2-0`（リビジョン 2、ステップ 0） |
| テンプレートから ReplicaSet が作成され、名前は `<experiment>-<template>` | 報告内容: `...-2-0-baseline`、`...-2-0-canary`、各1レプリカ |
| `service: {}` を指定したテンプレート用の Experiment 専用 Service が作成され、クリーンアップされた | 報告内容: `...-2-0-canary` Service の作成を確認し、Experiment 終了後に削除されたことを確認 |
| すべてのテンプレートが Healthy になった後に AnalysisRun が作成され、`interval: 15s`/`count: 3` で測定が繰り返された | 報告内容: 15秒間隔で3回測定され、`successCondition` の評価結果は Successful |
| 成功経路: 60秒の duration 経過 → Experiment Successful → Experiment の ReplicaSet が 0 にスケールダウン → 次のステップ（setWeight 20） → Rollout Healthy | 報告内容: 動作した |
| 失敗経路: 指標の悪化 → `failed (2) > failureLimit (1)` で AnalysisRun が Failed → Experiment Failed → Rollout が中止（Degraded）され、stable は維持された | 報告内容: 動作した（中止メッセージには問題の指標名がそのまま表示される） |

## 次のステップ

1. **[トラフィック管理](05-traffic-management.md)**: Experiment ステップを canary/blue-green 戦略や ingress 連携と組み合わせます。

2. **[ベストプラクティス](09-best-practices.md)**: Progressive Delivery の運用に関するベストプラクティスを学びます。

## 参考資料

- [Experiment の公式ドキュメント](https://argoproj.github.io/argo-rollouts/features/experiment/)
- [Analysis の公式ドキュメント](https://argoproj.github.io/argo-rollouts/features/analysis/)
- [Experiment CRD の仕様](https://argoproj.github.io/argo-rollouts/features/specification/)


- [1.10.2 Experiment の状態遷移](https://github.com/argoproj/argo-rollouts/blob/v1.10.2/experiments/experiment.go)
- [1.10.2 Rollout の一時停止/中止処理](https://github.com/argoproj/argo-rollouts/blob/v1.10.2/rollout/experiment.go)
- [1.10.2 ReplicaSet のクリーンアップ](https://github.com/argoproj/argo-rollouts/blob/v1.10.2/experiments/replicaset.go)

## クイズ

[Rollouts Experiments クイズ](../../quizzes/gitops/argocd/10-rollouts-experiment-quiz.md)で、この章で学んだ内容を確認しましょう。
