# Kubernetesのスケジューリング、プリエンプション、エビクション

> **サポート対象バージョン**: Kubernetes 1.35 - 1.37（Descheduler v0.37の例）
> **最終更新日**: 2026年12月19日

Kubernetesでは、スケジューリングとはPodを適切なNodeに配置するプロセスです。プリエンプションとは、優先度の低いPodを削除して優先度の高いPodを配置するための空きを確保するプロセスです。エビクションはPodを終了させるもので、そのワークロードコントローラーが代替Podを作成する場合、スケジューラーはそのPodを別途配置します。この章では、Amazon EKSにおけるKubernetesのスケジューリングの仕組み、Node選択、プリエンプション、エビクション、スケジューリングの最適化方法について学びます。

## ラボ環境のセットアップ

このドキュメントの例を実行するには、次のツールと環境が必要です。

### 必要なツール
- APIサーバーとマイナーバージョンの差が1以内のkubectl
- 動作するKubernetesクラスター（EKS、minikube、kindなど）
- 複数のNodeがあるクラスター（スケジューリングのテスト用）

### スケジューリング例のセットアップ

```bash
# Create namespace
kubectl create namespace scheduling-demo

# Add labels to nodes (if you have multiple nodes)
kubectl label nodes <node-name> disktype=ssd
kubectl label nodes <node-name> gpu=true

# Create a pod using node affinity
kubectl -n scheduling-demo apply -f - <<EOF
apiVersion: v1
kind: Pod
metadata:
  name: nginx-ssd
  labels:
    app: nginx
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
        - matchExpressions:
          - key: disktype
            operator: In
            values:
            - ssd
  containers:
  - name: nginx
    image: nginx
EOF

# Create priority class
kubectl apply -f - <<EOF
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: high-priority
value: 1000000
globalDefault: false
description: "This priority class should be used for critical service pods only."
EOF

# Create Pod Disruption Budget (PDB)
kubectl -n scheduling-demo apply -f - <<EOF
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: nginx-pdb
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: nginx
EOF
```

## Kubernetesスケジューリングのアーキテクチャ

![Kubernetesのスケジューリングアーキテクチャ。kube-schedulerは、配置ポリシーによる制約のもとで、Podをキューイング、フィルタリング、スコアリング、バインドの各段階に通し、優先度に基づくプリエンプションとエビクションがパイプラインにフィードバックされる。](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-0.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-0.html)

## スケジューリングの概念比較

| 概念 | 目的 | ユースケース | Kubernetesバージョン |
|---------|---------|-----------|-------------------|
| **Node Selector** | 特定のラベルが付いたNodeにPodを配置する | シンプルなNode選択 | すべてのバージョン |
| **Node Affinity** | 複雑なNode選択ルールを定義する | 高度なNode選択 | 1.6+ |
| **Pod Affinity** | 他のPodの近くにPodを配置する | 関連するサービスを同じ場所に配置 | 1.6+ |
| **Pod Anti-Affinity** | 他のPodから離れた場所にPodを配置する | 高可用性の確保 | 1.6+ |
| **Taints and Tolerations** | 特定のPodだけをNodeに配置できるようにする | 専用Node、Nodeの隔離 | 1.6+ |
| **Topology Spread Constraints** | トポロジードメイン間でPodを分散させる | アベイラビリティーゾーン間の分散 | 1.16+（1.19でGA） |
| **Priority and Preemption** | 重要なワークロードを優先する | 重要なサービスの稼働保証 | 1.8+（1.14でGA） |
| **Pod Disruption Budget** | 同時に中断されるPodの数を制限する | 高可用性の確保 | 1.4+（1.21でGA） |

## 基本的なスケジューリングの概念

> **重要な概念**: Kubernetesスケジューラーは、Podを実行する最適なNodeを選択するコントロールプレーンコンポーネントであり、フィルタリングとスコアリングの2段階で動作します。

### スケジューリングのプロセス

1. **フィルタリング段階（述語）**
   - Podを実行できる適切なNodeの集合を特定します
   - リソース要件、Nodeセレクター、アフィニティルール、taint/tolerationなどを考慮します
   - 条件のいずれかを満たさないNodeを除外します

2. **スコアリング段階（優先度）**
   - フィルタリングを通過したNodeにスコアを割り当てます
   - リソース使用率、Podの分散、アフィニティの優先設定などを考慮します
   - 最も高いスコアのNodeを選択します

3. **バインド段階**
   - Podを選択したNodeに割り当てます
   - バインド情報をAPIサーバーに更新します

## 目次
1. [スケジューリングの概要](#scheduling-overview)
2. [スケジューラーの動作](#how-the-scheduler-works)
3. [Nodeの選択](#node-selection)
4. [Pod AffinityとAnti-Affinity](#pod-affinity-and-anti-affinity)
5. [TaintsとTolerations](#taints-and-tolerations)
6. [Node Affinity](#node-affinity)
7. [Podの優先度とプリエンプション](#pod-priority-and-preemption)
8. [Podのエビクション](#pod-eviction)
9. [Pod Disruption Budget（PDB）](#pod-disruption-budget-pdb)
10. [Nodeプレッシャーによるエビクション](#node-pressure-eviction)
11. [TopologySpreadConstraints](#topologyspreadconstraints)
12. [Pod削除コスト](#pod-deletion-cost)
13. [Descheduler](#descheduler)
14. [Amazon EKSでのスケジューリング最適化](#scheduling-optimization-in-amazon-eks)
15. [スケジューリングのベストプラクティス](#scheduling-best-practices)
16. [まとめ](#conclusion)

## スケジューリングの概要

Kubernetesスケジューラーは、Podを適切なNodeに配置するコントロールプレーンコンポーネントです。Podを配置する最適なNodeを決めるために、スケジューラーはさまざまな要素を考慮します。

1. **リソース要件**: Podが要求するCPU、メモリ、その他のリソース
2. **ハードウェア／ソフトウェア／ポリシーの制約**: Nodeセレクター、Node Affinity、taintなど
3. **Affinity／Anti-Affinityの指定**: 他のPodとの配置関係
4. **データローカリティ**: Podをデータの近くに配置すること
5. **ワークロード間の干渉**: 異なるワークロード間の干渉を最小限にすること
6. **カスタム目標**: デッドラインやワークロード間の干渉を考慮したスケジューリングには、適切なカスタムロジックが必要です。デフォルトのスケジューラーは、アプリケーションのデッドラインを推測しません

### スケジューリングのプロセス

スケジューリングのプロセスは、大きく次の2段階に分けられます。

1. **フィルタリング**: Podを実行できるNodeの集合を特定します
   - リソース要件を満たしているか確認します
   - Nodeセレクター、アフィニティ、taintなどの制約を確認します

2. **スコアリング**: フィルタリングされたNodeにスコアを付け、最適なNodeを選択します
   - リソース使用率のバランス
   - Pod間のAffinity／Anti-Affinity
   - データローカリティ
   - Taints／Tolerations

## スケジューラーの動作

Kubernetesスケジューラーは、次のプロセスで動作します。

![Pod作成イベントがスケジューリングキュー、kube-scheduler、フィルタープラグイン、スコアプラグイン、最適なNodeの選択を経て、APIサーバーへのバインド要求に進み、PodがNodeに配置されるまでを示すパイプライン図。](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-1.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-1.html)

1. **Podキューの監視**: スケジューラーは、未スケジュールのPodについてAPIサーバーを監視します。
2. **Nodeのフィルタリング**: Podを実行できるNodeの集合を特定します。
3. **Nodeのスコアリング**: フィルタリングされたNodeにスコアを付けます。
4. **Nodeの選択**: 最も高いスコアのNodeを選択します。
5. **バインド**: Podを選択したNodeにバインドします。

### スケジューリングプラグイン

Kubernetesスケジューラーは、プラグインアーキテクチャによって拡張できるよう設計されています。スケジューリングプロセスのさまざまな段階で、各種プラグインが動作します。

1. **フィルタープラグイン**: Podを実行できないNodeを除外します
   - NodeResourcesFit: Nodeのリソース容量を確認します
   - NodeName: PodのnodeNameフィールドを確認します
   - NodeUnschedulable: Nodeがスケジュール可能か確認します
   - TaintToleration: taintとtolerationを確認します

2. **スコアプラグイン**: Nodeにスコアを割り当てます
   - NodeResourcesBalancedAllocation: リソース使用量のバランスを考慮します
   - ImageLocality: イメージのローカリティを考慮します
   - InterPodAffinity: Pod間のアフィニティを考慮します
   - NodeAffinity: Node Affinityを考慮します

### NodeResourcesFitのスコアリング戦略: LeastAllocatedとMostAllocated

`NodeResourcesFit`は、フィルタープラグイン（NodeにPod用の十分な割り当て可能なCPU／メモリがあるか）であると同時に、スコアプラグインでもあります。スコアプラグインの動作は、`KubeSchedulerConfiguration`で設定する`scoringStrategy.type`によって制御されます。

- **`LeastAllocated`**（デフォルト）: すでに割り当てられているリソースが*少ない*ほど、Nodeのスコアを高くします。新しいPodは最も空いているNodeに誘導され、負荷が均等に分散されます。
- **`MostAllocated`**: すでに割り当てられているリソースが*多い*ほど（Podを配置できる場合に限り）、Nodeのスコアを高くします。新しいPodは負荷の高いNodeから順に詰めて配置され、他のNodeは未使用または空のままになります。
- **`RequestedToCapacityRatio`**: 2つの戦略の中間となる曲線を設定できます。単純な最小／最大ではなく、カスタムの曲線を使いたいGPUなどの拡張リソースに便利です。

```yaml
apiVersion: kubescheduler.config.k8s.io/v1
kind: KubeSchedulerConfiguration
profiles:
- schedulerName: most-allocated-scheduler
  pluginConfig:
  - name: NodeResourcesFit
    args:
      scoringStrategy:
        type: MostAllocated
        resources:
        - name: cpu
          weight: 1
        - name: memory
          weight: 1
```

Amazon EKSのコントロールプレーンは完全マネージド型であるため、デフォルトのkube-schedulerの`KubeSchedulerConfiguration`を直接編集することはできません。`MostAllocated`を使用するには、専用の`ServiceAccount`を使って`system:kube-scheduler`／`system:volume-scheduler`にバインドされたこの設定の`kube-scheduler`バイナリを実行する`Deployment`で、*2つ目の*スケジューラーを実行します。下記の[複数のスケジューラー](#multiple-schedulers)で示すように、[カスタムスケジューラーの構築](../scheduling/01-custom-scheduler-part1.md)と同じ方法で、`spec.schedulerName`を使って特定のPodをそのスケジューラーに割り当てます。

**検証済みのテスト: 分散配置とビンパッキングの動作。** 実際の違いを確認するため、使い捨ての3ワーカー`kind`クラスター（`kubectl version` v1.37.0、分離環境でテスト後に削除。共有インフラには一切変更なし）に、`nodeName`で固定した埋め草Podを使って不均等なベースライン負荷を設定しました（Nodeあたり割り当て可能CPU 16個）。内訳は`worker`=12 Pod（75%）、`worker2`=6 Pod（37%）、`worker3`=0 Pod（0%）です。その後、同一の初期状態に対して、CPUを1個要求する同一のPodを6個、デフォルトのスケジューラー（`LeastAllocated`）と、`MostAllocated`を設定した2つ目のスケジューラーで、それぞれスケジュールしました。

| スケジューラー／戦略 | 新しい6個のPodの配置先 | 最終CPU使用率（worker／worker2／worker3） |
|---|---|---|
| デフォルト（`LeastAllocated`） | 6個すべてを`worker3`（最も空いているNode）に配置 | 75% / 37% / 37%（3つすべてのNodeが使用中） |
| `MostAllocated` | `worker`に3個、`worker2`に3個（負荷の高い2つのNode） | 93% / 56% / 0%（`worker3`は完全にアイドル状態） |

`LeastAllocated`では、`worker3`の使用率が`worker2`と同じになるまで引き上げられるため、最終的にすべてのNodeが一部使用中となり、どのNodeも安全にスケールダウンできません。`MostAllocated`では、負荷がすでに高いNodeへの集中が維持され、`worker3`は未使用のままです。これは、クラスターオートスケーラーやKarpenterの統合処理で終了対象になるNodeそのものです。

そのため、KarpenterやCluster Autoscalerと併用する**バッチ／短時間のジョブワークロード**には、`MostAllocated`がよく推奨されます。ジョブをより少ないNodeにビンパッキングすると、完全にアイドル状態になって統合対象となるNodeの数を最大化でき、コンピューティングコストを直接削減できます。一方、長時間稼働するレイテンシー重視のサービスには、`LeastAllocated`がより適したデフォルトです。負荷を分散することで、トラフィックの急増や`kubectl drain`を、1つの高密度なNodeに圧力を集中させずに吸収できる余裕が各Nodeに残ります。

[スケジューラースコアリング戦略ラボ](../labs/core/08-scheduling-preemption-eviction-lab.md)では、この比較を同じ手順で再現できます。

### 複数のスケジューラー

Kubernetesでは複数のスケジューラーを同時に実行できます。これにより、特定のワークロードにカスタムのスケジューリングロジックを実装できます。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: custom-scheduled-pod
spec:
  schedulerName: my-custom-scheduler
  containers:
  - name: container
    image: nginx
```

上の例では、`schedulerName`フィールドでPodをスケジュールするスケジューラーを指定しています。

## Nodeの選択

Kubernetesには、Podを特定のNodeに配置する仕組みがいくつかあります。

![3つのNode配置方式を比較する図。nodeSelectorはNodeラベルとの一致を確認し、nodeNameは特定のNodeに固定し、nodeAffinityは候補のゾーンに対して式を評価する。](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-2.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-2.html)

### Node Selector

Node Selectorは、特定のラベルが付いたNodeにPodを限定する最も簡単な方法です。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gpu-pod
spec:
  nodeSelector:
    gpu: "true"
  containers:
  - name: gpu-container
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    resources:
      limits:
        nvidia.com/gpu: 1
```

上の例では、`gpu=true`ラベルが付いたNodeにのみPodが配置されます。

GPUの例で確認できるのはスケジューリングだけです。Nodeに実際にGPUがあり、`nvidia.com/gpu`を通知する正常なデバイスプラグインが必要です。`gpu=true`ラベルだけではGPUリソースは割り当てられません。

### nodeName

`nodeName`フィールドを使って、Podを特定のNodeに直接配置できます。この方法はスケジューラーを迂回するため、一般には推奨されません。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: specific-node-pod
spec:
  nodeName: worker-node-1
  containers:
  - name: container
    image: nginx
```

上の例では、Podは`worker-node-1`という名前のNodeに直接配置されます。

## Pod AffinityとAnti-Affinity

Pod AffinityとAnti-Affinityを使うと、Pod同士の関係に基づいてPodを配置できます。

![Pod Affinityはweb Podをcache Podと同じNodeに配置し、Pod Anti-Affinityはweb Podの2つのレプリカを異なるNodeに分散させる。いずれもハード要件またはソフト要件として設定できることを対比した図。](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-3.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-3.html)

### Pod Affinity

Pod Affinityは、特定のラベルが付いたPodと同じNodeまたはトポロジードメインに、Podを配置します。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: frontend
spec:
  affinity:
    podAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchExpressions:
          - key: app
            operator: In
            values:
            - cache
        topologyKey: kubernetes.io/hostname
  containers:
  - name: frontend
    image: nginx
```

上の例では、`frontend` Podは`app=cache`ラベルが付いたPodと同じホストに配置されます。

### Pod Anti-Affinity

Pod Anti-Affinityは、特定のラベルが付いたPodとは異なるNodeまたはトポロジードメインに、Podを配置します。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: frontend
  labels:
    app: frontend
spec:
  affinity:
    podAntiAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchExpressions:
          - key: app
            operator: In
            values:
            - frontend
        topologyKey: kubernetes.io/hostname
  containers:
  - name: frontend
    image: nginx
```

上の例では、`frontend` Podは`app=frontend`ラベルが付いた他のPodとは異なるホストに配置されます。これは、同じアプリケーションのインスタンスを複数のNodeに分散して高可用性を実現する場合に便利です。

### Affinityの種類

Pod AffinityとAnti-Affinityには、次の2種類があります。

1. **requiredDuringSchedulingIgnoredDuringExecution**: スケジューリング時に必ず満たす必要があるハード要件
2. **preferredDuringSchedulingIgnoredDuringExecution**: 必須ではないが、優先されるソフト要件

```yaml
# preferredDuringSchedulingIgnoredDuringExecution example
affinity:
  podAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
    - weight: 100
      podAffinityTerm:
        labelSelector:
          matchExpressions:
          - key: app
            operator: In
            values:
            - cache
        topologyKey: kubernetes.io/hostname
```

上の例では、`weight`フィールドがこの優先設定の重みを示します。複数の優先設定がある場合、重みの大きいものほど重要と見なされます。

## TaintsとTolerations

TaintsとTolerationsは、Nodeが特定のPodを拒否できるようにする仕組みです。

![一致するTolerationがない限りNodeのtaintがPodを拒否する仕組み、NoSchedule、PreferNoSchedule、NoExecuteの3種類のtaint効果、そしてkey=gpu:NoScheduleでtaintを設定したGPU Nodeが通常のPodを拒否する一方で、一致するTolerationを持つGPU Podを受け入れる例を示す図。](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-4.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-4.html)

### Taints

Nodeにtaintを適用すると、そのNodeへのPodのスケジューリングを制限できます。

```bash
# Add taint to node
kubectl taint nodes node1 key=value:NoSchedule
```

taintの効果は次の3種類です。

1. **NoSchedule**: Tolerationを持たないPodはNodeにスケジュールされません
2. **PreferNoSchedule**: Tolerationを持たないPodをNodeにスケジュールしないよう優先します
3. **NoExecute**: Tolerationを持たないPodはNodeからエビクトされます

### Tolerations

PodにTolerationを適用すると、taintが設定されたNodeへのスケジューリングが可能になります。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: nginx
spec:
  tolerations:
  - key: "key"
    operator: "Equal"
    value: "value"
    effect: "NoSchedule"
  containers:
  - name: nginx
    image: nginx
```

上の例では、Podは`key=value:NoSchedule`のtaintが設定されたNodeにスケジュールできます。

### ユースケース

TaintsとTolerationsの一般的なユースケースは次のとおりです。

1. **専用Node**: 特定のワークロードだけを実行するNodeを指定する
2. **特殊なハードウェア**: GPUなどの特殊なハードウェアを持つNodeを管理する
3. **Nodeのメンテナンス**: メンテナンス中のNodeへの新しいPodのスケジューリングを防ぐ
4. **Nodeの問題**: 問題のあるNodeからPodをエビクトする

### デフォルトのTaints

Kubernetesは一部のNodeにデフォルトのtaintを適用します。

- **node.kubernetes.io/not-ready**: NodeがReadyではない
- **node.kubernetes.io/unreachable**: Nodeに到達できない
- **node.kubernetes.io/memory-pressure**: Nodeでメモリプレッシャーが発生している
- **node.kubernetes.io/disk-pressure**: Nodeでディスクプレッシャーが発生している
- **node.kubernetes.io/pid-pressure**: NodeでPIDプレッシャーが発生している
- **node.kubernetes.io/network-unavailable**: Nodeのネットワークが利用できない
- **node.kubernetes.io/unschedulable**: Nodeがスケジュール不可である

## Node Affinity

Node Affinityを使うと、より表現力の高い方法でPodを特定のNode群に配置できます。Node Selectorよりも複雑な条件を指定できます。

### Node Affinityの種類

Node Affinityには、次の2種類があります。

1. **requiredDuringSchedulingIgnoredDuringExecution**: スケジューリング時に必ず満たす必要があるハード要件
2. **preferredDuringSchedulingIgnoredDuringExecution**: 必須ではないが、優先されるソフト要件

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: with-node-affinity
spec:
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
        - matchExpressions:
          - key: topology.kubernetes.io/zone
            operator: In
            values:
            - us-west-2a
            - us-west-2b
      preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 1
        preference:
          matchExpressions:
          - key: another-node-label-key
            operator: In
            values:
            - another-node-label-value
  containers:
  - name: with-node-affinity
    image: nginx
```

上の例では、`topology.kubernetes.io/zone`ラベルの値が`us-west-2a`または`us-west-2b`であるNodeにのみPodが配置されます。また、`another-node-label-key=another-node-label-value`ラベルが付いたNodeが優先されます。

### 演算子

Node Affinityでは、次の演算子を使用できます。

- **In**: ラベル値が指定された値のいずれかに一致する
- **NotIn**: ラベル値が指定された値に一致しない
- **Exists**: 指定されたキーのラベルが存在する
- **DoesNotExist**: 指定されたキーのラベルが存在しない
- **Gt**: ラベル値が指定された値より大きい
- **Lt**: ラベル値が指定された値より小さい

## Podの優先度とプリエンプション

Kubernetesには、重要なワークロードがクラスターリソースを確保できるよう、Podの優先度とプリエンプションの機能があります。

![PriorityClassによるPodへの優先度の割り当て、リソース不足時に優先度の低いPodをプリエンプトする仕組み、スケジューリング失敗から優先度の高いPodのスケジューリングまでの4段階のプリエンプションプロセス、および組み込みのPriorityClassの例を示す図。](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-5.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-5.html)

### PriorityClass

PriorityClassは、Podの相対的な重要度を定義します。優先度の値が高いほど、Podの重要度も高くなります。

```yaml
apiVersion: scheduling.k8s.io/v1
kind: PriorityClass
metadata:
  name: high-priority
value: 1000000
globalDefault: false
description: "This priority class should be used for critical workloads."
```

上の例では、`value`フィールドが優先度の値を示します。値が大きいほど、優先度は高くなります。`globalDefault`フィールドを`true`にすると、PriorityClassが指定されていないPodにこのPriorityClassが適用されます。

### PodへのPriorityClassの適用

PodにPriorityClassを適用するには、`priorityClassName`フィールドを使用します。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: high-priority-pod
spec:
  priorityClassName: high-priority
  containers:
  - name: container
    image: nginx
```

### プリエンプション

プリエンプションとは、優先度の低いPodを削除して、優先度の高いPodをスケジュールするプロセスです。スケジューラーが優先度の高いPodを配置できるNodeを見つけられない場合、リソースを確保するために優先度の低いPodをプリエンプトします。

プリエンプションのプロセス:
1. スケジューラーが優先度の高いPodを配置できるNodeを見つけられない
2. スケジューラーが、プリエンプションによって優先度の低いPodを削除するNodeを選択する
3. APIを通じて、選択した優先度の低いPodの削除を要求する。終了処理はkubelet／ランタイムが実行する
4. Podが正常に終了した後、そのNodeに優先度の高いPodをスケジュールする

### プリエンプションに関する考慮事項

プリエンプションを使用する際に考慮すべき点は次のとおりです。

1. **正常終了期間**: プリエンプトされたPodは、`terminationGracePeriodSeconds`で指定された時間、正常終了プロセスを経ます
2. **PodDisruptionBudget**: スケジューラーは違反を回避しようとしますが、適切な被置換Podの候補がなく回避できない場合、プリエンプションによってPDBに違反することがあります
3. **システムPriorityClass**: Kubernetesには、システムコンポーネント用のPriorityClassがあります
   - `system-cluster-critical`: クラスターの動作に不可欠なPod
   - `system-node-critical`: Nodeの動作に不可欠なPod

## Podのエビクション

エビクションはPodを終了させるもので、そのワークロードコントローラーが代替Podを作成する場合、スケジューラーはそのPodを別途配置します。エビクションはさまざまな理由で発生します。

![Podのエビクションを3つの発生元に分けて示す図。NotReadyまたはUnreachableのNodeからPodをエビクトするcontroller manager、メモリ、nodefs、imagefs、pidのエビクションシグナルを監視しながらリソース不足やハードウェアの問題によってPodをエビクトするkubelet、そしてメンテナンスのためにNodeをドレインするユーザー。](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-6.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-6.html)

### エビクションの種類

1. **kube-controller-managerによるエビクション**:
   - taint-eviction-controllerがNoExecute taintを処理します。通常、Podにはnot-ready／unreachableに対して300秒のTolerationが設定されます。エビクションは各PodのToleration設定に従います
   - NodeがUnreachable状態になった場合

2. **kubeletによるエビクション**:
   - Nodeのリソース不足（メモリ、ディスクなど）
   - ハードウェア障害によってNodeが利用不能になることがありますが、これは一般的なkubeletのプレッシャーエビクションシグナルではありません

3. **ユーザーによるエビクション**:
   - `kubectl drain`コマンドの実行
   - Nodeのメンテナンス作業

### kubeletのエビクションシグナル

kubeletは次のエビクションシグナルを監視します。

1. **memory.available**: 利用可能なメモリ
2. **nodefs.available**: Nodeのファイルシステムで利用可能な容量
3. **nodefs.inodesFree**: Nodeのファイルシステムで利用可能なinode数
4. **imagefs.available**: イメージファイルシステムで利用可能な容量
5. **imagefs.inodesFree**: イメージファイルシステムで利用可能なinode数
6. **pid.available**: 利用可能なプロセスID数

各シグナルには、ソフト閾値とハード閾値を設定できます。

- **ソフト閾値**: 閾値を超えた後、`grace-period`の経過後にPodをエビクトします
- **ハード閾値**: 閾値を超えた場合、直ちにPodをエビクトします

```yaml
# kubelet configuration example
evictionHard:
  memory.available: "100Mi"
  nodefs.available: "10%"
  nodefs.inodesFree: "5%"
  imagefs.available: "15%"
  imagefs.inodesFree: "5%"
evictionSoft:
  memory.available: "200Mi"
  nodefs.available: "15%"
evictionSoftGracePeriod:
  memory.available: "1m"
  nodefs.available: "2m"
evictionMaxPodGracePeriod: 30
evictionPressureTransitionPeriod: "30s"
```

### エビクションの優先順位

kubeletは、使用量がrequestsを超えているかどうか、次にPodの優先度、最後にrequestsに対する使用量の比率に基づいて候補を順位付けします。BestEffort、次にBurstable、最後にGuaranteedの順でPodをすべてエビクトするわけではありません。ディスク／PIDプレッシャーには異なる計算上の制約があり、QoSはエビクション順序を一律に決めるものではありません。

## Pod Disruption Budget（PDB）

Pod Disruption Budget（PDB）は、自発的な中断時にアプリケーションの可用性を維持するための仕組みです。PDBは、同時に中断できるPodの数を制限します。

![PodDisruptionBudgetのminAvailable、maxUnavailable、selectorの設定によって、Nodeのドレインなどの自発的な中断を制御し、エビクションを許可または拒否する仕組みを示す図。minAvailableとmaxUnavailableの同等な設定が同じ効果をもたらすDeploymentの例も示す。](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-7.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-7.html)

### PDBの定義

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: frontend-pdb
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: frontend
```

または

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: frontend-pdb
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app: frontend
```

上の例では次のとおりです。
- `minAvailable`: 常に利用可能でなければならないPodの最小数
- `maxUnavailable`: 同時に利用できなくなるPodの最大数
- `selector`: PDBが適用されるPodを選択するラベルセレクター

### PDBの動作

1. Nodeのドレインなどの自発的な中断が発生すると、KubernetesはPDBを確認します
2. PDBの条件を満たしている場合、Podのエビクションを続行します
3. PDBの条件を満たしていない場合、Podのエビクションを拒否します

PDBは、通常のドレインやDeschedulerの操作などで行われるEviction APIリクエストを制御します。Podの直接削除、コントローラーのロールアウト、Nodeプレッシャーによるエビクションは、この制御を迂回します。`minAvailable: 2`と`maxUnavailable: 1`が同等なのは、望ましいレプリカ数が3のワークロードに限られます。どちらも代替のキャパシティを作成するものではありません。

### PDBのベストプラクティス

1. **重要なワークロードすべてにPDBを設定する**: 高可用性が必要なすべてのワークロードにPDBを設定します
2. **適切な値を選択する**: ワークロードの特性に合った`minAvailable`または`maxUnavailable`の値を選びます
3. **レプリカ数を考慮する**: 自発的なエビクションを防ぐため、`minAvailable`をレプリカ数と同じ値にできますが、メンテナンスが滞る可能性があります。中断をどこまで許容するかを意図的に設定してください
4. **定期的なテスト**: Nodeのドレインなどの作業を通じてPDBの動作をテストします

## Nodeプレッシャーによるエビクション

Nodeプレッシャーによるエビクションは、Nodeのリソース不足によってPodがエビクトされる仕組みです。

### NodeのConditionステータス

kubeletは、次のNodeのConditionステータスを報告します。

1. **MemoryPressure**: Nodeのメモリが不足している
2. **DiskPressure**: Nodeのディスク容量が不足している
3. **PIDPressure**: Nodeで利用可能なプロセスIDが不足している

これらの状態が発生すると、kubeletはリソースを確保するためにPodをエビクトします。

### エビクションポリシーの設定

エビクションポリシーは、kubeletの設定で指定できます。

```yaml
# kubelet configuration example
evictionHard:
  memory.available: "100Mi"
  nodefs.available: "10%"
  nodefs.inodesFree: "5%"
  imagefs.available: "15%"
  imagefs.inodesFree: "5%"
evictionSoft:
  memory.available: "200Mi"
  nodefs.available: "15%"
evictionSoftGracePeriod:
  memory.available: "1m"
  nodefs.available: "2m"
evictionMinimumReclaim:
  memory.available: "50Mi"
  nodefs.available: "5%"
evictionMaxPodGracePeriod: 30
evictionPressureTransitionPeriod: "30s"
```

上の例では次のとおりです。
- `evictionMinimumReclaim`: エビクション後に回収しなければならないリソースの最小量
- `evictionPressureTransitionPeriod`: プレッシャー状態の遷移間で待機する時間

## TopologySpreadConstraints

TopologySpreadConstraintsを使うと、アベイラビリティーゾーン、Node、リージョンなどのトポロジードメイン間でPodをどのように分散させるか、きめ細かく制御できます。この機能は、高可用性と効率的なリソース使用率を実現するうえで、Pod Anti-Affinityより柔軟性があります。

![maxSkew、topologyKey、whenUnsatisfiable、および通常のlabelSelectorを使ってアベイラビリティーゾーン間のPod分散を制御するTopologySpreadConstraintsの図。whenUnsatisfiableのDoNotScheduleとScheduleAnywayの選択肢、およびPod数が最も少ないゾーンap-northeast-2bにmaxSkew=1の新しいPodが配置されるEKSの例を示す。](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-8.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-8.html)

### 主なフィールド

| フィールド | 説明 | 必須 |
|-------|-------------|----------|
| **maxSkew** | DoNotScheduleでは、対象ドメインと全体の最小値との間に許される差。ScheduleAnywayでは、skewを優先度の判断に使用 | はい |
| **topologyKey** | トポロジードメインを定義するNodeラベルのキー | はい |
| **whenUnsatisfiable** | 制約を満たせない場合の動作: `DoNotSchedule`または`ScheduleAnyway` | はい |
| **labelSelector** | カウント対象のPodを選択する。通常はこのフィールドを指定し、Podラベルと一致させる | いいえ（nullの場合はPodに一致しない） |
| **minDomains** | skewの計算に使う、対象ドメインの最小数（v1.30から安定版） | いいえ |
| **matchLabelKeys** | 分散計算で一致させるPodラベルのキー（1.27以降） | いいえ |

### whenUnsatisfiableの選択肢

- **DoNotSchedule**: 制約を満たせない場合、スケジューラーはPodをスケジュールしません（ハード制約）
- **ScheduleAnyway**: skewを最小化するNodeの優先度を高くして、スケジューラーはPodをスケジュールします（ソフト制約）

### EKSのアベイラビリティーゾーン分散の例

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-app
spec:
  replicas: 6
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      topologySpreadConstraints:
      - maxSkew: 1
        topologyKey: topology.kubernetes.io/zone
        whenUnsatisfiable: DoNotSchedule
        labelSelector:
          matchLabels:
            app: web
      - maxSkew: 1
        topologyKey: kubernetes.io/hostname
        whenUnsatisfiable: ScheduleAnyway
        labelSelector:
          matchLabels:
            app: web
      containers:
      - name: web
        image: nginx:1.30.6
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
```

この設定により、次のようになります。
1. Podがアベイラビリティーゾーン間で均等に分散されます（ハード制約）
2. 各ゾーン内では、PodがNode間で優先的に分散されます（ソフト制約）

### minDomainsとmatchLabelKeys

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: app-with-min-domains
spec:
  replicas: 4
  selector:
    matchLabels:
      app: distributed-app
  template:
    metadata:
      labels:
        app: distributed-app
        version: v1
    spec:
      topologySpreadConstraints:
      - maxSkew: 1
        topologyKey: topology.kubernetes.io/zone
        whenUnsatisfiable: DoNotSchedule
        labelSelector:
          matchLabels:
            app: distributed-app
        minDomains: 3
        matchLabelKeys:
        - version
      containers:
      - name: app
        image: myapp:v1
```

- **minDomains**: 対象となるドメインが3つ未満の場合、全体の最小値はゼロになります。maxSkewが1であれば、対象となる各ドメインに一致するPodを1つずつスケジュールできますが、それ以降のPodはPendingのままになる場合があります。最初からすべてのPodがブロックされるわけではありません。
- **matchLabelKeys**: セレクターでPodの`version`ラベル値を自動的に使用します。セレクターを変更せずに、リビジョンごとに分散できます。

### Pod Anti-Affinityと比べた利点

| 項目 | TopologySpreadConstraints | Pod Anti-Affinity |
|--------|---------------------------|-------------------|
| **柔軟性** | 許容するskewを制御できる（maxSkew > 1） | 同じドメインか異なるドメインかの二択 |
| **ソフト制約** | 最善の範囲で配置する`ScheduleAnyway` | `preferredDuringScheduling`を使うが、制御の幅は狭い |
| **多段階** | topologyKeyが異なる複数の制約を設定できる | 複雑なネストルールが必要 |
| **パフォーマンス** | 大規模環境でのスケジューラーのパフォーマンスが良い | Podが多数あるとスケジューリングが遅くなることがある |
| **ユースケース** | ばらつきを許容した均等な分散 | 厳密な分離 |

## Pod削除コスト

Pod削除コストは、スケールダウン時にReplicaSetコントローラーが使用するベストエフォートの優先設定です。HPAは望ましいレプリカ数を変更しますが、個々の削除対象Podは選びません。このアノテーションは、Job／StatefulSetを保護したり、エビクションを防いだり、削除順序を保証したりするものではありません。

### 仕組み

HPAや手動でのスケールダウンなどにより、コントローラーがレプリカ数を減らす必要がある場合、次の点を考慮します。
1. 削除コストが低いPodから先に削除されます
2. デフォルトの削除コストは0です
3. 有効な範囲: -2147483648 ～ 2147483647

### 基本的な例

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: worker-pod
  annotations:
    controller.kubernetes.io/pod-deletion-cost: "100"
spec:
  containers:
  - name: worker
    image: worker:latest
```

### HPAのスケールダウン優先順位の制御

削除コストを使用して、HPAのスケールダウン時に重要なPodを保護します。

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-service
spec:
  replicas: 5
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
      # Lower cost pods are deleted first during scale-down
      annotations:
        controller.kubernetes.io/pod-deletion-cost: "0"
    spec:
      containers:
      - name: web
        image: nginx:1.30.6
```

### キャッシュを保護するパターン

CPU使用率に基づくHPAでキャッシュをスケールする場合は、CPU requestsを明示して実行します。次の例はスケジューリングの例であり、Redisの本番環境向け完全設定ではありません。

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cache-service
spec:
  replicas: 3
  selector:
    matchLabels:
      app: cache
  template:
    metadata:
      labels:
        app: cache
    spec:
      automountServiceAccountToken: false
      containers:
      - name: cache
        image: redis:7
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
```

実際のキャッシュの温まり具合を測定した後、認可されたOperator／コントローラーは、スケールダウンの前にReplicaSetが所有する選択済みのPodへ一度だけアノテーションを付けられます。

```bash
kubectl -n default annotate pod "$CACHE_POD" \
  controller.kubernetes.io/pod-deletion-cost="1000" --overwrite
```

`CACHE_POD`には実在するキャッシュPodを設定してください。アノテーションを頻繁に書き込むとAPIの負荷が増加します。カスタムの更新ツールには、RedisクライアントツールとKubernetesクライアントツールの両方に加えて、範囲を限定したPodのpatch権限が必要です。経過時間だけでは、キャッシュが温まっている証拠になりません。この例では更新ツールをインストールしません。

### 実用的なユースケース

1. **ReplicaSetが管理するステートフルキャッシュ**: 温まったレプリカを残すことを優先する
2. **リーダー選出**: リーダーPodをより長く稼働させる
3. **接続のドレイン**: 長時間の接続を維持する時間を確保する
4. **キャッシュのウォームアップ**: キャッシュが温まっているPodを維持する
5. **制限事項**: JobおよびStatefulSetコントローラーはこの優先設定を使用しない

## Descheduler

Deschedulerは、より適切なNodeにスケジューラーが再配置できるよう、NodeからPodをエビクトするKubernetesコンポーネントです。新しいPodだけを配置するスケジューラーとは異なり、Deschedulerは時間の経過とともにPodの配置を最適な状態に保つのに役立ちます。

![Nodeの追加や削除、Podの変化によって均等な分散が崩れた際に、Deschedulerが稼働中のPodをエビクトし、スケジューラーが再配置することでバランスを回復させる仕組みと、RemoveDuplicates、LowNodeUtilization、PodLifeTimeなど代表的な6つのDescheduler戦略を示す図。](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-9.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-9.html)

### Deschedulingが必要な理由

1. **クラスターの変化**: 新しいNodeが追加された、Nodeラベルが変更された
2. **Pod配置のずれ**: 初期の配置が時間の経過とともに最適でなくなる
3. **Affinity違反**: クラスターの変更後にルールに違反する
4. **リソースの偏り**: 一部のNodeは過剰に使用され、他のNodeは十分に使用されていない
5. **異常なPod**: Podが再起動ループに陥っている

### 主な戦略

| 戦略 | 説明 | ユースケース |
|----------|-------------|----------|
| **RemoveDuplicates** | 同じNodeにある重複Podを削除する | Node障害後にHAを確保する |
| **LowNodeUtilization** | 使用率の高いNodeから低いNodeにPodを移動する | クラスターのリソースバランスを整える |
| **RemovePodsHavingTooManyRestarts** | 再起動回数が多すぎるPodをエビクトする | 問題のあるPodを整理する |
| **PodLifeTime** | 指定された経過時間より古いPodをエビクトする | 新しいスケジューリングを強制する |
| **RemovePodsViolatingInterPodAntiAffinity** | Anti-Affinityルールに違反するPodをエビクトする | Affinityルールへの準拠を回復する |
| **RemovePodsViolatingNodeAffinity** | Node Affinityに違反するPodをエビクトする | Affinityルールへの準拠を回復する |
| **RemovePodsViolatingTopologySpreadConstraint** | 分散制約に違反するPodをエビクトする | 均等な分散を回復する |

### Helmによるインストール

Descheduler v0.37.0は、Kubernetes v1.37およびそのテスト期間内に含まれる直前の2つのマイナーバージョンを対象とした、検証済みのリリース例です。別のリリースに適用する前に、互換性マトリックスを確認してください。レビュー済みのHelm値は、`schedule`と`deschedulerPolicy.profiles`（以下に示すポリシープロファイル）を含む`descheduler-values.yaml`に保存してください。古い`strategies.*.enabled`の値では、このAPIは設定されません。

```bash
helm repo add descheduler https://kubernetes-sigs.github.io/descheduler/
helm upgrade --install descheduler descheduler/descheduler \
  --version 0.37.0 --namespace kube-system \
  --values descheduler-values.yaml
```

### DeschedulerPolicyの設定

```yaml
apiVersion: descheduler/v1alpha2
kind: DeschedulerPolicy
profiles:
- name: default
  pluginConfig:
  - name: DefaultEvictor
    args:
      nodeFit: true
  - name: RemoveDuplicates
    args:
      excludeOwnerKinds: [StatefulSet]
  - name: LowNodeUtilization
    args:
      thresholds:
        cpu: 20
        memory: 20
        pods: 20
      targetThresholds:
        cpu: 50
        memory: 50
        pods: 50
  - name: RemovePodsHavingTooManyRestarts
    args:
      podRestartThreshold: 100
      includingInitContainers: true
  - name: PodLifeTime
    args:
      maxPodLifeTimeSeconds: 86400
      labelSelector:
        matchLabels:
          app.kubernetes.io/lifecycle: ephemeral
  - name: RemovePodsViolatingNodeAffinity
    args:
      nodeAffinityType: [requiredDuringSchedulingIgnoredDuringExecution]
  - name: RemovePodsViolatingTopologySpreadConstraint
    args:
      constraints: [DoNotSchedule]
  plugins:
    balance:
      enabled:
      - RemoveDuplicates
      - LowNodeUtilization
      - RemovePodsViolatingTopologySpreadConstraint
    deschedule:
      enabled:
      - RemovePodsHavingTooManyRestarts
      - PodLifeTime
      - RemovePodsViolatingNodeAffinity
```

### PDBへの準拠

DeschedulerはPod Disruption Budget（PDB）に従います。PodのエビクションによってPDBに違反する場合、DeschedulerはそのPodをエビクトしません。

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-pdb
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: web
```

このPDBを設定すると、Deschedulerの操作中、Deschedulerは`app: web`ラベルが付いたPodを少なくとも2つ利用可能な状態に保ちます。

上記のポリシーはDeschedulerの設定ファイルであり、kubectl apply用のAPIオブジェクトではありません。グループの再分散にはBalanceプラグインを、Podごとの判断にはDescheduleプラグインを使用します。LowNodeUtilizationは通常、実際のCPU使用率ではなくリソースrequestsを評価します。また、エビクションによって代替Podが別の場所に配置されるとは限りません。定期的なエビクションを有効にする前に、セーフガードを確認し、dry-runモードでテストしてください。

### Descheduler CronJobの例

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: descheduler
  namespace: kube-system
spec:
  schedule: "*/30 * * * *"
  concurrencyPolicy: Forbid
  jobTemplate:
    spec:
      template:
        spec:
          serviceAccountName: descheduler
          containers:
          - name: descheduler
            image: registry.k8s.io/descheduler/descheduler:v0.37.0
            args:
            - --policy-config-file=/policy/policy.yaml
            - --v=3
            volumeMounts:
            - name: policy
              mountPath: /policy
          volumes:
          - name: policy
            configMap:
              name: descheduler-policy
          restartPolicy: OnFailure
```

この単独のCronJobはHelmの代替であり、Helmに追加してインストールするものではありません。`descheduler` ServiceAccount／RBAC、および`policy.yaml`キーを含む`descheduler-policy` ConfigMapが必要です。これらの前提条件を用意するには、公式のChart／マニフェストを使用してください。

> **詳しく学ぶ**: カスタムスケジューラーの詳細については、次を参照してください。
> - [カスタムスケジューラー パート1: 基本概念](../scheduling/01-custom-scheduler-part1.md)
> - [カスタムスケジューラー パート2: 実装](../scheduling/02-custom-scheduler-part2.md)
> - [カスタムスケジューラー パート3: 高度な機能](../scheduling/03-custom-scheduler-part3.md)

## Amazon EKSでのスケジューリング最適化

Amazon EKSでは、Kubernetesのスケジューリング機能を使ってワークロードを最適化できます。

![EKSでスケジューリングを最適化する4つの方法を示す図。Nodeグループとインスタンスタイプの選択、アベイラビリティーゾーン間の分散、Karpenterによる自動スケーリング、リソースrequestsとlimitsの調整が、それぞれの実装機構または自動化ツールであるCluster Autoscaler、マルチAZ Deployment、Karpenter NodePool、Vertical Pod Autoscalerに接続されている。](../.gitbook/assets/en-core-08-scheduling-preemption-eviction-11.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-core-08-scheduling-preemption-eviction-11.html)

### Nodeグループとインスタンスタイプ

EKSでは、さまざまなNodeグループとインスタンスタイプを活用して、ワークロードに適したリソースを提供できます。

1. **各種インスタンスタイプ**: コンピューティング最適化、メモリ最適化、ストレージ最適化など
2. **Spot Instance**: コストを抑えたワークロード向けのSpot Instance
3. **GPUインスタンス**: AI／MLワークロード向けのGPUインスタンス

Nodeラベルとtaintを使って、特定のワークロードを特定のNodeグループに配置できます。

既存クラスターに対して、リージョン、サポート対象のGPUインスタンス／AMI、必要なIAM権限が一致する、レビュー済みのeksctl設定を使用してください。

```yaml
# gpu-nodegroup.yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: my-cluster
  region: us-west-2
managedNodeGroups:
- name: gpu-nodes
  instanceType: p3.2xlarge
  desiredCapacity: 1
  privateNetworking: true
  labels:
    workload-type: gpu
  taints:
  - key: gpu
    value: "true"
    effect: NoSchedule
```

```bash
eksctl create nodegroup --config-file=gpu-nodegroup.yaml
```

### アベイラビリティーゾーン間の分散

EKSでは、Pod Anti-Affinityとトポロジー分散制約を使用して、複数のアベイラビリティーゾーンにワークロードを分散できます。

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-server
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      topologySpreadConstraints:
      - maxSkew: 1
        topologyKey: topology.kubernetes.io/zone
        whenUnsatisfiable: DoNotSchedule
        labelSelector:
          matchLabels:
            app: web
      containers:
      - name: web
        image: nginx
```

上の例では、`topologySpreadConstraints`によって複数のアベイラビリティーゾーンにPodが均等に分散されます。

### Karpenterによる自動スケーリング

Amazon EKSでは、Karpenterを使用してワークロードに適したNodeを自動的にプロビジョニングできます。

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: default
spec:
  template:
    spec:
      requirements:
        - key: karpenter.sh/capacity-type
          operator: In
          values: ["spot", "on-demand"]
        - key: kubernetes.io/arch
          operator: In
          values: ["amd64", "arm64"]
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default-class
  limits:
    cpu: 1000
    memory: 1000Gi
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
---
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: default-class
spec:
  role: KarpenterNodeRole-my-cluster
  amiSelectorTerms:
    - alias: al2023@latest
  subnetSelectorTerms:
    - tags:
        karpenter.sh/discovery: my-cluster
  securityGroupSelectorTerms:
    - tags:
        karpenter.sh/discovery: my-cluster
```

KarpenterはPodのリソース要件に応じて最適なインスタンスタイプを選択し、コストを最適化します。

### リソースrequestsとlimitsの最適化

EKSでは、ワークロードのリソースrequestsとlimitsを最適化することが重要です。

1. **Vertical Pod Autoscaler（VPA）**: 実際のワークロードのリソース使用量に基づいてリソースrequestsを最適化する
2. **Goldilocks**: リソースrequestsの最適化を支援するため、VPAの推奨値を可視化する
3. **Resource Quotas**: Namespaceごとのリソース使用量を制限する

```yaml
# VPA example
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: frontend-vpa
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: frontend
  updatePolicy:
    updateMode: "Recreate"
```

## スケジューリングのベストプラクティス

KubernetesとEKSでスケジューリングを最適化するためのベストプラクティスは次のとおりです。

1. **適切なリソースrequestsとlimitsを設定する**:
   - 実際のワークロードのリソース使用量に基づいてリソースrequestsを設定します
   - 重要なワークロードに適切なリソースlimitsを設定します
   - VPAを使用してリソースrequestsを自動的に最適化します

2. **ワークロードを分散する**:
   - Pod Anti-Affinityを使用して、重要なワークロードを複数のNodeに分散させます
   - トポロジー分散制約を使用して、複数のアベイラビリティーゾーンにワークロードを分散させます
   - Node Affinityを使用して、特定のワークロードを特定のNodeに配置します

3. **Nodeリソースを最適化する**:
   - さまざまなインスタンスタイプを使い、ワークロードに適したリソースを提供します
   - コストの最適化にはSpot Instanceを使用します
   - Karpenterを使用して、ワークロードに適したNodeを自動的にプロビジョニングします

4. **PDBを設定する**:
   - 重要なワークロードにPDBを設定します
   - ワークロードの特性に合った`minAvailable`または`maxUnavailable`の値を選択します
   - PDBの動作を定期的にテストします

5. **優先度とプリエンプションを設定する**:
   - 重要なワークロードに高いPriorityClassを設定します
   - システムコンポーネントには`system-cluster-critical`または`system-node-critical`のPriorityClassを使用します
   - プリエンプションの影響を理解し、テストします

6. **Nodeのtaintとtolerationを設定する**:
   - 特殊なワークロード向けに専用Nodeを設定します
   - メンテナンス中のNodeにtaintを適用します
   - 適切なTolerationを設定します

## まとめ

Kubernetesのスケジューリング、プリエンプション、エビクションの仕組みは、クラスターリソースを効率的に管理し、ワークロードの可用性を維持するうえで重要な役割を果たします。これらの機能を理解して活用することで、Amazon EKSクラスター上のワークロードを最適化し、安定して運用できます。

スケジューリングの最適化は継続的なプロセスです。ワークロードの特性とクラスターの状態に応じて、調整を継続的に行う必要があります。監視ツールを使ってクラスターのリソース使用状況を把握し、必要に応じてスケジューリングポリシーを調整することが重要です。

## クイズ

この章で学んだことを確認するには、[スケジューリング、プリエンプション、エビクションのクイズ](../quizzes/core/08-scheduling-preemption-eviction-quiz.md)に挑戦してください。
