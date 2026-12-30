# スケーリングの動作を理解する

> **サポート対象バージョン**: EKS Auto Mode GA、ベースライン例は EKS 1.36
> **最終更新日**: 2026年10月12日

この章では、プロビジョニング、統合、ドリフト、期限切れを分けて説明します。[はじめに](./01-getting-started.md)で確認したアカウントとコンテキストを使用してください。マニフェストは設定済みの `default` NodeClass を前提とし、ライフサイクルの動作に焦点を当てるため On-Demand 容量を使用します。上限は説明用の値であり、それでも多額のコストが発生する可能性があります。

この監査では、クラスター、ワークロード、レイテンシーのベンチマークを実行していません。設定と診断用の変換処理をローカルで確認しました。本番環境で使用する前に、管理された環境で Admission、IAM、スケジューリング、Disruption の動作を検証してください。

この監査とは別に、AWS上で実際に検証した内容については、[条件を揃えたEKS Auto ModeとKarpenter 1.15のクラスターで計測したスケールアウト、統合（Auto ModeのBalancedのみ）、ドリフト](https://blog.atomai.click/eks-automode-karpenter/)（韓国語）を参照してください。

## スケジュール不能なPodから容量の確保まで

Auto Modeは、スケジューラが既存の容量に配置できないPodを検知します。プロビジョニングを成功させるには、適切なNodePool/NodeClass、互換性のある制約、利用可能なクォータ、EC2容量が必要です。リクエスト、アフィニティ、taint、トポロジー、ボリュームの配置、アーキテクチャはいずれも重要です。レプリカ数を増やすのはHPA/KEDAなどのアプリケーションコントローラーであり、ノードの自動化はアプリケーションのCPU使用率に応じてスケールするオートスケーラーではありません。

`Pending`だけでは、ノード不足だとは判断できません。Podがすでにノードに割り当てられていても、イメージの取得や初期化を待っている場合があります。図は容量確保が成功する経路を示し、失敗する分岐は省略しています。互換性のあるインスタンスが選ばれることは、全体として最適な選択であることや、一定時間内に準備が完了することを保証しません。また、`Running`になってもアプリケーションの準備が整ったとは限りません。

![新しい容量があればスケジュール可能なPodの、プロビジョニングが成功する概念的な流れ。NodePoolとの互換性と利用可能な容量が前提条件です。](../.gitbook/assets/en-eks-auto-mode-03-scaling-behavior-0.png)

[インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-auto-mode-03-scaling-behavior-0.html)

### 過去の説明用推定値

以前のガイドでは、生データや再現可能なベンチマークを示さずに、以下の数値を掲載していました。これらは**検証されていない過去の推定値**として残しており、EKS 1.36で計測した時間やAWSのSLOを示すものではありません。各段階の定義は重複することがあります。これらを合計して、実測トレースとして扱わないでください。

| 以前の図におけるフェーズ | 公表された所要時間 |
|---------------------------------|--------------------|
| Pendingの検知 | 1～5秒 |
| インスタンスの選択 | 1～3秒 |
| EC2の起動 | 10～30秒 |
| AMIの起動 | 20～40秒 |
| kubeletの登録 | 5～10秒 |
| Podのスケジューリング | 1～5秒 |
| 合計として示された時間 | 40～90秒 |

## 統合: 適格性の判定であり、タイマーによる保証ではない

統合では、スケジュール可能な状態を保ちながらコストを削減できる削除または置換を探します。実測CPU使用率やメモリー使用率に基づく固定しきい値として捉えないでください。リソースリクエストと配置制約が重要です。PDB、Disruption budget、アノテーション、置換先の容量、Drainの進行状況によって、アクションが阻止されたり遅れたりすることがあります。

`consolidateAfter`は、安定性と適格性を判定するまでの待機時間です。Podの追加や削除があるとタイマーはリセットされます。30秒に設定しても、30秒後の削除を保証するわけではなく、置換先の準備完了までの時間を制限するものでもありません。

### WhenEmpty

このポリシーでは、対象となる空のノードを検討します。「空」とは、必ずしも`kubectl get pods`でPodがゼロであることを意味しません。DaemonSetのPodしかないノードも対象になる場合があります。統合に対しては保守的ですが、ドリフト、期限切れ、Spot中断など、ほかのDisruptionの理由を無効にするものではありません。

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: when-empty-example
spec:
  template:
    spec:
      requirements:
      - key: eks.amazonaws.com/instance-category
        operator: In
        values:
        - m
        - c
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      nodeClassRef:
        group: eks.amazonaws.com
        kind: NodeClass
        name: default
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
    budgets:
    - nodes: 10%
  limits:
    cpu: '100'
    memory: 400Gi
```

### WhenEmptyOrUnderutilized

このポリシーでは、関連する制約のもとでワークロードをより低コストに再配置できる場合、Podが存在するノードも統合できます。既存の余剰容量を使ってノードを削除したり、より安価な容量にノードを置き換えたりすることができ、常に新しいノードが必要になるわけではありません。

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: when-underutilized-example
spec:
  template:
    spec:
      requirements:
      - key: eks.amazonaws.com/instance-category
        operator: In
        values:
        - m
        - c
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      nodeClassRef:
        group: eks.amazonaws.com
        kind: NodeClass
        name: default
  disruption:
    consolidationPolicy: WhenEmptyOrUnderutilized
    consolidateAfter: 1m
    budgets:
    - nodes: 10%
  limits:
    cpu: '100'
    memory: 400Gi
```

### Balanced

EKS 1.37では、新しく作成したカスタムNodePoolで統合ポリシーを省略すると、デフォルトは`Balanced`になります。組み込みの`general-purpose`および`system`プールも`Balanced`を使用し、これらのポリシーは変更できません。別の動作を意図する場合は、カスタムプールのポリシーを明示的に設定してください。`Balanced`は削減効果だけでなくDisruptionのコストも考慮するため、`WhenEmptyOrUnderutilized`なら実行するような、効果がわずかなアクションを見送ることがあります。Disruptionが発生しないことを保証するものではありません。この章の例ではポリシーを明示的に設定しています。

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: balanced-example
spec:
  template:
    spec:
      requirements:
      - key: eks.amazonaws.com/instance-category
        operator: In
        values:
        - m
        - c
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      nodeClassRef:
        group: eks.amazonaws.com
        kind: NodeClass
        name: default
  disruption:
    consolidationPolicy: Balanced
    consolidateAfter: 1m
    budgets:
    - nodes: 10%
  limits:
    cpu: '100'
    memory: 400Gi
```

### 配置図の見方

![同じ容量の3つのノード上のワークロードを1つのノードに統合する例。パーセンテージは実測値でも、使用率のしきい値でもありません。](../.gitbook/assets/en-eks-auto-mode-03-scaling-behavior-1.png)

[インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-auto-mode-03-scaling-behavior-1.html)

図に示すCPU値20/15/10%の合計は45%、メモリー値30/25/20%の合計は75%です。ノードの容量は同じです。これらは配置を説明するための値であり、普遍的な統合しきい値の算出に使われる実測入力値ではありません。実際の配置では、リクエスト、トポロジー、ストレージ、可用性の要件も満たす必要があります。PodはワークロードコントローラーによってEvictされ、再作成されます。ライブマイグレーションされるわけではありません。

## ドリフトの検出と置換

ドリフトとは、NodeClaimが関連する所望の設定または解決済みの設定と一致しなくなることです。`Drifted`条件を確認してください。以前使われていた`karpenter.sh/drift-hash`ノードアノテーションのクエリは、公開されている有効なドリフト状態の確認方法ではありません。条件がない場合は、確定的なfalseとして扱わず、以下の例では`NotReported`として報告します。

```bash
kubectl --context "$CLUSTER_NAME" --request-timeout=15s get nodeclaims -o json |
  jq '[.items[] | {
    claim: .metadata.name,
    node: .status.nodeName,
    pool: .metadata.labels["karpenter.sh/nodepool"],
    drift: ((.status.conditions // [] | map(select(.type == "Drifted") |
              {status, reason, lastTransitionTime, observedGeneration}) | first)
            // {status: "NotReported"})
  }]'
```

| 変更 | 解釈 |
|--------|----------------|
| 要件によって現在のインスタンスが除外される | ドリフトの原因になり得る |
| 要件の範囲が広がり、現在のインスタンスも引き続き許可される | 必ずしもドリフトの原因にはならない |
| 関連するNodeClass設定、または解決済みのサブネット/セキュリティグループの選択が変わる | ドリフトの原因になり得る。実際の条件を確認する |
| AWSが新しいAuto Mode管理のAMIを選択する | 置換の原因になり得る。ユーザーは`amiFamily`を選択しない |
| すでに参照されているセキュリティグループのルールが編集される | 別のグループを選択するのと同じではない。常にノードのドリフトを引き起こすと想定しない |
| NodePoolのweight、上限、Disruptionの動作 | それ自体ではノードテンプレートのドリフトにはならないが、許可されるアクションに影響することがある |
| `expireAfter`または`terminationGracePeriod`が変更される | 既存のNodeClaimのフィールドは書き換えられない。置換後のNodeClaimには新しい値が適用される |

一般的なGracefulな処理では、budgetsとスケジューリングの実現可能性を確認し、選択したノードへの新しい配置を止め、**必要に応じて**置換先の容量を準備してから、古いノードのPodをEvict/Drainし、ノードを終了します。置換先の容量と古い容量が一時的に重なり、コストが発生することがあります。並行処理数はbudgetsによって制限されますが、置換が必ず順番に行われるとは限りません。強制的な中断や期限切れの経路では、常に健全な置換先を先に待つとは限りません。

## 期限切れと終了猶予期間

AWSは、Auto Modeノードの最長稼働期間を21日としています。デフォルトの期限切れは336時間です。また、カスタムNodePoolで指定しない場合、Auto ModeはNodeClaimの`terminationGracePeriod`をデフォルトで24時間に設定します。汎用のupstreamデフォルトである720時間を、Auto Modeの推奨値として持ち込まないでください。

以下の設定では、明示的な猶予期間を指定し、168時間後に期限切れになるよう要求します。期限切れになるとDrainが始まりますが、ちょうど7日後に健全な置換先が用意されることを保証するものではありません。ほかの理由で、より早くノードがDisruptionされることもあります。

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: with-expiration
spec:
  template:
    spec:
      requirements:
      - key: eks.amazonaws.com/instance-category
        operator: In
        values:
        - m
        - c
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      nodeClassRef:
        group: eks.amazonaws.com
        kind: NodeClass
        name: default
      expireAfter: 168h
      terminationGracePeriod: 24h
  disruption:
    consolidationPolicy: WhenEmptyOrUnderutilized
    consolidateAfter: 1m
    budgets:
    - nodes: 10%
  limits:
    cpu: '100'
    memory: 400Gi
```

| 以前のガイドで説明されていたポリシー値 | 現在の解釈 |
|---------------------------------------------|------------------------|
| 24～72時間 | 任意の短期間ポリシー。入れ替わりが増える。各サイクルで新しいパッチがあることを示すものではない |
| 168時間 | 上記の7日間の例。可用性と置換のオーバーヘッドを評価する |
| 336時間 | 文書化されているAuto Modeのデフォルト期限 |
| 720時間 / 30日 | Auto Modeで文書化されている21日の最長期間を超える。ノードが再利用されることを保証する値として使わない |

NodePoolのDisruption budgetsは、Gracefulな方式をレート制限するものであり、期限切れ、中断、修復をあらゆる状況で防ぐものではありません。PDBと`do-not-disrupt`はDrain/Disruptionの判断に影響しますが、無期限の保持を保証しません。設定した終了猶予期間を過ぎると、残っているPodは強制的に削除されることがあります。Statefulなワークロード、ストレージのDetach、アプリケーションの猶予期間、障害シナリオを考慮してポリシーを選択してください。

## ベンチマークを捏造せずにレイテンシーを診断する

以下のコマンドで取得するのは、選択したメタデータとステータスであり、Podの仕様全体ではありません。証拠データは非公開にしてください。スナップショットに含まれる最後の条件遷移は、後続の遷移や状態の揺り戻しを反映している場合があり、起動時の最初のマイルストーンとは限りません。

```bash
umask 077
: "${WORK_DIR:?Use the private evidence directory from the getting-started guide}"
kubectl --context "$CLUSTER_NAME" --request-timeout=15s get nodeclaims -o json |
  jq '[.items[] | {
    claim: .metadata.name, uid: .metadata.uid,
    node: .status.nodeName, createdAt: .metadata.creationTimestamp,
    pool: .metadata.labels["karpenter.sh/nodepool"],
    expireAfter: .spec.expireAfter,
    terminationGracePeriod: .spec.terminationGracePeriod,
    conditions: [.status.conditions[]? |
      select(.type == "Launched" or .type == "Registered" or .type == "Initialized" or .type == "Ready") |
      {type, status, reason, lastTransitionTime}]
  }]' > "$WORK_DIR/nodeclaims-summary.json"
```

```bash
: "${WORKLOAD_NAMESPACE:?Set the controlled test namespace}"
: "${POD_NAME:?Set the controlled test Pod name}"
kubectl --context "$CLUSTER_NAME" --request-timeout=15s -n "$WORKLOAD_NAMESPACE" \
  get pod "$POD_NAME" -o json |
  jq '{name: .metadata.name, uid: .metadata.uid,
       createdAt: .metadata.creationTimestamp, node: .spec.nodeName, phase: .status.phase,
       conditions: [.status.conditions[]? |
         select(.type == "PodScheduled" or .type == "Ready") |
         {type, status, reason, lastTransitionTime}]}' > "$WORK_DIR/pod-summary.json"
```

実際にベンチマークを行う場合は、ワークロードの作成時点から管理された観測を開始し、オブジェクトのUIDとNodeClaim/ノードの割り当てを関連付け、最初のスケジューリング、ノードの準備完了、アプリケーションの準備完了をそれぞれ記録してください。失敗した試行やタイムアウト、環境、イメージ、ワークロード設定も含めます。スナップショットデータや保持されたKubernetesイベントだけでは、レイテンシー分布の全体を明らかにできません。

### サポートされているストレージ調整

Auto ModeがBottlerocketのバリアントを選択します。主張されている起動時間の改善を狙って、`amiFamily`や`blockDeviceMappings`を設定しないでください。以下は有効なストレージテンプレートで、`ephemeralStorage`を使用します。確認済みのリソースに合わせてプロファイルとセレクターを置き換え、意図するプールからこのNodeClassを参照してください。

```yaml
apiVersion: eks.amazonaws.com/v1
kind: NodeClass
metadata:
  name: image-storage-example
spec:
  instanceProfile: eks-node-instance-profile
  subnetSelectorTerms:
  - tags:
      Name: private-subnet
  securityGroupSelectorTerms:
  - tags:
      Name: eks-cluster-sg
  advancedNetworking:
    associatePublicIPAddress: false
  ephemeralStorage:
    size: 50Gi
    iops: 3000
    throughput: 125
```

設定を変更する前に、実際のイメージ転送、展開、CPU、ネットワーク、ストレージのボトルネックをプロファイルで確認してください。以前示されていた「Bottlerocketで10～20秒短縮」「EBSを小さくすると5～10秒短縮」「IOPSを上げると5～10秒短縮」という数値には、検証済みの測定結果がありません。現行の調整で保証される効果ではありません。容量を小さくすると、逆にイメージやエフェメラルストレージの不足を招くことがあります。

互換性のあるインスタンスやAZの選択肢を広げると、容量の選択肢が増えることがありますが、ワークロードやボリュームの制約に従う必要があります。プレースホルダーPodを使えばアイドル時にもコストをかけて容量を確保できますが、イメージの取得やアプリケーションの準備がほぼ瞬時に完了する保証にはなりません。

## 適切なシグナルを確認する

PendingのPodをすべて容量要求とみなすのではなく、スケジュール不能であると明示的に報告されているPodを確認します。

```bash
kubectl --context "$CLUSTER_NAME" --request-timeout=15s \
  get pods -A --field-selector=status.phase=Pending -o json |
  jq '[.items[] | select(any(.status.conditions[]?;
    .type == "PodScheduled" and .status == "False" and .reason == "Unschedulable")) |
    {namespace: .metadata.namespace, name: .metadata.name, uid: .metadata.uid,
     createdAt: .metadata.creationTimestamp}]'
```

イベントは判断の理由を説明する手がかりになりますが、集約、反復、期限切れになる場合があります。このクエリは明示的に`events.k8s.io`リソースを使い、ワークロードデータ全体を出力せずにステータス識別子を選択します。

```bash
kubectl --context "$CLUSTER_NAME" --request-timeout=15s \
  get events.events.k8s.io -A -o json |
  jq '[.items[] |
    select(.regarding.kind == "NodeClaim" or .regarding.kind == "Node" or .regarding.kind == "Pod") |
    {time: (.eventTime // .deprecatedLastTimestamp // .metadata.creationTimestamp),
     reason, regarding: {kind: .regarding.kind, name: .regarding.name, uid: .regarding.uid},
     count: (.series.count // .deprecatedCount // 1)}] | sort_by(.time)'
```

| シグナル | 証拠とアラート設計での考慮事項 |
|--------|----------------------------------------|
| スケジュール不能なPodが継続して発生 | Kubernetesの条件と設定済みのCollectorを使用する。以前の「5分間に10件超」というしきい値は一例にすぎない |
| NodeClaimの作成/失敗率 | 永続化されたイベント/ログまたは計測機能を使用する。現在のオブジェクトのスナップショットには、削除済みの試行が含まれない |
| プロビジョニング/アプリケーションのレイテンシー | 失敗を含む相関付けられた観測を使用する。以前の「p99が120秒超」というしきい値はAWSのSLOではない |
| プールのリソースが上限に近づいている | NodePoolのステータス、クォータ、容量の確認を使用する。要求/予約済みのリソースと実際の使用量を区別する |

以前の`karpenter_*`の表名がAuto Modeに組み込まれたCloudWatchメトリクスだと想定しないでください。セルフマネージドKarpenterのPrometheusメトリクス、EKSコントロールプレーンのメトリクス、独自のCollectorは、それぞれ別のインターフェースです。実際に設定されている発行元から、メトリクス名とディメンションを選択してください。

### AWS管理コンポーネントのログ

Auto Modeでは、CloudWatch Vended Logs deliveryを通じて、管理コンポーネントのログを利用できます。これは通常のEKSコントロールプレーンログとは別に設定します。

- 管理対象のKarpenterの判断には`AUTO_MODE_COMPUTE_LOGS`
- `AUTO_MODE_BLOCK_STORAGE_LOGS`
- `AUTO_MODE_LOAD_BALANCING_LOGS`
- `AUTO_MODE_IPAM_LOGS`

文書化されている設定では、delivery source、delivery destination、deliveryを使用します。有効にする前に、宛先の権限とログ配信/保存の料金を確認してください。既存のコントロールプレーン監査ログにも、`DisruptionBlocked`、`Unconsolidatable`、`FailedScheduling`、`NodeClassNotReady`、終了時の失敗などのKubernetesイベントが記録される場合があります。AWSのトラブルシューティング資料を参照し、対象を絞った時間範囲を使用してください。これらは診断用イベントであり、自動的に公開されるレイテンシーヒストグラムではありません。

## 参考資料

- [EKS Auto Modeの動作とノードの最長稼働期間](https://docs.aws.amazon.com/eks/latest/userguide/automode.html)
- [Auto ModeのNodePoolポリシーと猶予期間](https://docs.aws.amazon.com/eks/latest/userguide/create-node-pool.html)
- [Karpenter v1.14のDisruptionとドリフト](https://karpenter.sh/v1.14/concepts/disruption/)
- [Auto ModeのNodeClassフィールド](https://docs.aws.amazon.com/eks/latest/userguide/create-node-class.html)
- [Auto Modeのトラブルシューティング](https://docs.aws.amazon.com/eks/latest/userguide/auto-troubleshoot.html)
- [AWS管理コンポーネントのログ配信](https://docs.aws.amazon.com/eks/latest/userguide/auto-managed-component-logs.html)

< [前へ: NodePoolの設定](./02-nodepool-configuration.md) | [目次](./README.md) | [次へ: Spotの戦略](./04-spot-strategies.md) >
