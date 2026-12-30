# Karpenter

> **サポート対象バージョン**: Karpenter 1.14 LTS（例: 1.14.1）。互換性およびプロバイダーのサポート表を使って、Kubernetes/EKS のバージョンを選択してください。
> **最終更新日**: 2026年12月14日

## 目次
- [はじめに](#introduction)
- [アーキテクチャ](#architecture)
- [インストールと設定](#installation-and-configuration)
- [NodePool](#nodepool)
- [NodeClass](#node-classes)
- [中断処理](#interruption-handling)
- [統合](#integration)
- [Amazon EKS との統合](#integration-with-amazon-eks)
- [ベストプラクティス](#best-practices)
- [トラブルシューティング](#troubleshooting)
- [まとめ](#conclusion)

## はじめに

Karpenter はオープンソースのノード自動スケーラーです。この章では、互換性のある Kubernetes ワークロードに EC2 キャパシティをプロビジョニングする AWS プロバイダーを使用します。可用性と効率は、制約、クラウドのキャパシティ、ノードの初期化、アプリケーションの設計によって左右されます。

### Karpenter の主な利点

1. **迅速なスケーリング**: スケジュールできないワークロードの需要に応じてプロビジョニングを開始します。ノードやアプリケーションの準備完了までの時間は保証されません。
2. **コストの最適化**: ワークロードに最適なインスタンスタイプを選択
3. **シンプルな設定**: 宣言型 API による簡単な設定
4. **ワークロード中心の設計**: Pod の要件に基づくノードのプロビジョニング
5. **クラウドとの統合**: クラウドプロバイダーの機能を活用
6. **効率的なビンパッキング**: リソース使用率を最適化
7. **柔軟なノード管理**: ノードのライフサイクル管理と中断処理の統合

### 既存の自動スケーラーとの比較

| 機能 | Karpenter | Cluster Autoscaler | クラウドプロバイダー管理のノードグループ |
|---------|-----------|-------------------|---------------------------|
| スケーリング速度 | スケジューリング、EC2 キャパシティ、初期化によって異なる | ノードグループのスケーリングと初期化によって異なる | スケーリングポリシー、キャパシティ、初期化によって異なる |
| インスタンスタイプの選択 | 動的 | ノードグループベース | ノードグループベース |
| ビンパッキング効率 | ワークロードと制約によって異なる | ワークロードとノードグループによって異なる | スケジューラーとスケーリングコントローラーによって異なる |
| 設定の複雑さ | 低 | 中 | 低 |
| クラウドとの統合 | プロバイダー固有の実装 | 複数のクラウドプロバイダーとの統合 | プロバイダー標準の機能 |
| ノードグループ管理 | 不要 | 必要 | 必要 |
| 中断処理 | 設定済みイベント処理とノードのライフサイクル | プラットフォームや統合によって異なる | プラットフォーム固有の処理 |

> **注**: EKS は2026年4月8日に Managed Node Group のウォームプールのサポートを追加しました。事前初期化済みインスタンスにより、初期化作業の繰り返しを減らせます。Stopped モードと Running モードでは遷移時間とコストが異なり、スケールイン時の再利用は任意です。AWS によると、Cluster Autoscaler との統合に追加の設定は不要です。ただし、再開、ノードの準備完了、アプリケーションの起動には、依然として時間がかかります。これは EKS Managed Node Group/Auto Scaling の機能であり、Karpenter が管理するプールではありません。

実機での検証: [EKS Auto Mode と Karpenter 1.15 のスケールアウト、統合、ドリフト、および Karpenter での Spot 中断](https://blog.atomai.click/eks-automode-karpenter/)（韓国語）。

## アーキテクチャ

Karpenter は Kubernetes コントローラーとして動作し、スケジュールできない Pod を検出して、適切なノードをプロビジョニングします。

![Kubernetes クラスター内で Karpenter コントローラーがスケジュールできない Pod を監視し、CEL で検証された NodePool と EC2NodeClass の CRD を使用して、Kubernetes API とクラウドプロバイダーの Instance API を呼び出し、コンピューティングインスタンスをプロビジョニングするアーキテクチャ図。](../.gitbook/assets/en-autoscaling-02-karpenter-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-0.html)

### Karpenter のワークフロー

次の図は、EKS クラスターでの Karpenter の動作を示しています。

![スケジュールできない Pod が Kubernetes API 経由で Karpenter コントローラーに到達し、Karpenter が AWS EC2 API に問い合わせてノードを要求し、新しいノードが登録された後に Pod がスケジュールされるまでを示すシーケンス図。](../.gitbook/assets/en-autoscaling-02-karpenter-1.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-1.html)

### 主なコンポーネント

1. **Karpenter コントローラー**: スケジューリングの要件をシミュレーションし、NodeClaim を作成してノードのライフサイクルを管理します。実際の Pod のバインドは Kubernetes のスケジューラーが行います。
2. **CRD の CEL 検証**: NodePool と EC2NodeClass は、CRD 内の CEL ルールによって検証されます（Karpenter 1.1 では admission/conversion webhook が削除されました）。
3. **NodePool と NodeClaim の CRD**: NodePool はポリシーを定義し、NodeClaim は個々にプロビジョニングされたノードの要件とライフサイクルを記録します。
4. **EC2NodeClass CRD**: プロビジョニングするノードの設定を定義します。
5. **クラウドプロバイダーとの統合**: クラウドプロバイダー API と連携して、コンピューティングリソースを管理します。

### 動作の仕組み

1. Karpenter コントローラーがスケジュールできない Pod を検出します。
2. Pod の要件（リソース、ノードセレクター、toleration など）を分析します。
3. NodePool と EC2NodeClass の設定に基づいて、適切なノードタイプを決定します。
4. クラウドプロバイダー API を呼び出してノードをプロビジョニングします。
5. ノードが登録されて準備完了になると、Kubernetes スケジューラーが対象の Pod をバインドできます。Karpenter は kube-scheduler を置き換えません。
6. 統合、ドリフト、有効期限、手動削除、クラウドによる中断には、それぞれ異なるトリガーと保護策があります。これらすべてが SQS の中断イベントというわけではありません。

## インストールと設定

apiVersion/kind のない YAML ブロックは、説明対象の NodePool または EC2NodeClass の spec に含める設定断片です。単独で kubectl apply に使用できるドキュメントではありません。

これらは既存のクラスターを対象とする、互いに独立した学習用の例であり、本番環境にそのまま使えるデプロイ一式ではありません。同じオブジェクト名を使っている例は、それぞれ別の選択肢です。インストール前に、IAM/OIDC、ノードアクセス、承認済みサブネットとセキュリティグループ、ブートストラップ用キャパシティ、中断キューを準備して検証してください。YAML ではすべて `my-cluster` などのリテラルな例の名前を使っています。保存済み YAML ファイル内の `${CLUSTER_NAME}` を kubectl が展開することはありません。この監査では AWS リソースのプロビジョニング、Karpenter のインストール、スケーリングの測定は行っていません。新規インストール用のコマンドは、対象のリリースがすでに存在する場合は失敗します。既存のインストールでは、バージョンごとのアップグレード/CRD 移行ガイドに従ってください。

### 前提条件

- プラットフォームと Karpenter の互換性マトリクスでサポートされている Kubernetes バージョンを使用してください。公開されているマトリクスでは、Kubernetes 1.34 に対する Karpenter の最低バージョンは 1.6、1.35 では 1.9、1.36 では 1.13 です。これらの最低バージョンは、古い Karpenter のすべてのマイナーバージョンが引き続き保守されることを意味しません。v1.14 のマトリクスには 1.37 が含まれておらず、v1.15 のマトリクスでは Kubernetes 1.37 に Karpenter 1.15.x が必要です。EKS のバージョンの提供状況とサポートは別途確認してください。
- kubectl が設定済みであること
- クラウドプロバイダーの認証情報とアクセス許可
- Helm（任意）

### AWS EKS へのインストール

#### 1. IAM ロールとポリシーの設定

このコマンドでは、既存のコントローラーロール、ノードロール、および API ベースの EKS 認証（API または API_AND_CONFIG_MAP）を前提とします。CONFIG_MAP のみを使用するクラスターでは、list-access-entries ではなく、既存の aws-auth ノードマッピングを確認してください。設定手順の一環として認証モードを変更しないでください。ノードロールは EC2 を信頼し、ワーカーノード/ECR pull のアクセス許可（例: AmazonEKSWorkerNodePolicy と AmazonEC2ContainerRegistryPullOnly）を必要とします。サポートされている場合、VPC CNI には独自のアイデンティティを付与してください。SSM のアクセス許可は任意で、設定済みのエージェントが必要です。AmazonEKSClusterPolicy は Karpenter コントローラーポリシーの代わりにはなりません。

```bash
# Set the existing cluster and Region; these commands only inspect AWS/Kubernetes.
export CLUSTER_NAME="my-cluster"
export AWS_REGION="us-west-2"
export KARPENTER_VERSION="1.14.1"
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
CLUSTER_ENDPOINT=$(aws eks describe-cluster --region "$AWS_REGION" --name "$CLUSTER_NAME" --query cluster.endpoint --output text)
export ACCOUNT_ID CLUSTER_ENDPOINT
kubectl config current-context
aws iam get-role --role-name "KarpenterControllerRole-${CLUSTER_NAME}" --query Role.AssumeRolePolicyDocument
aws iam get-role --role-name "KarpenterNodeRole-${CLUSTER_NAME}" --query Role.AssumeRolePolicyDocument
aws eks list-access-entries --region "$AWS_REGION" --cluster-name "$CLUSTER_NAME"
```

#### 2. Helm を使ったインストール

新規インストール用の例は、参照先のキューとブートストラップ用キャパシティを準備した後に一度だけ使用してください。アップグレードの場合は、バージョンごとの移行ガイドを確認して、対応する CRD を更新してください（たとえば、別途管理する karpenter-crd chart を使用）。コントローラーの chart だけをアップグレードしても、通常は CRD はアップグレードされません。既存の CRD インストールを移行する前に、所有権を確認してください。

```bash
# Run only after the prerequisites and the current kubectl context are verified.
: "${CLUSTER_NAME:?Set the existing cluster name}"
: "${ACCOUNT_ID:?Set the AWS account ID}"
: "${CLUSTER_ENDPOINT:?Set the matching EKS endpoint}"
KARPENTER_VERSION="1.14.1"
helm install karpenter oci://public.ecr.aws/karpenter/karpenter \
  --version "$KARPENTER_VERSION" \
  --namespace karpenter --create-namespace \
  --set-string 'serviceAccount.annotations.eks\.amazonaws\.com/role-arn'="arn:aws:iam::${ACCOUNT_ID}:role/KarpenterControllerRole-${CLUSTER_NAME}" \
  --set-string settings.clusterName="$CLUSTER_NAME" \
  --set-string settings.clusterEndpoint="$CLUSTER_ENDPOINT" \
  --set-string settings.interruptionQueue="$CLUSTER_NAME" \
  --wait --timeout 5m
```

#### 3. インストールの確認

```bash
kubectl get deployments,pods -n karpenter
kubectl rollout status deployment/karpenter -n karpenter --timeout=180s
kubectl get nodepools,ec2nodeclasses,nodeclaims
```

デフォルトのコントローラーレプリカ数 2 に対する出力例（この監査で実行した際の記録ではありません）:
```
NAME                         READY   STATUS    RESTARTS   AGE
karpenter-<hash>-<id-1>      1/1     Running   0          1m
karpenter-<hash>-<id-2>      1/1     Running   0          1m
```

### 基本的な NodePool と EC2NodeClass の設定

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: default
spec:
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
  limits:
    cpu: '1000'
    memory: 1000Gi
  template:
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      - key: kubernetes.io/arch
        operator: In
        values:
        - amd64
      - key: node.kubernetes.io/instance-type
        operator: In
        values:
        - m5.large
        - m5.xlarge
        - m5.2xlarge
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
---
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: default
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
  tags:
    karpenter.sh/discovery: my-cluster
  blockDeviceMappings:
  - deviceName: /dev/xvda
    ebs:
      volumeSize: 100Gi
      volumeType: gp3
      deleteOnTermination: true
      encrypted: true
```

## NodePool

NodePool は、Karpenter がノードをどのようにプロビジョニングするかを定義する Kubernetes カスタムリソースです。以前の Provisioner に代わるものです。

### NodePool の基本設定

以下の特別な taint は、対応する toleration を持つワークロードを意図的に要求します。設定した taint を削除することが検証済みイニシャライザーを用意するまで、startupTaints は空にしておきます。担当するコントローラーがない状態で startup taint を設定すると、ノードが使用不能になる可能性があります。limits、初期化、中断処理の設定例はそれぞれ別の選択肢であり、稼働中の本番 NodePool に追加して適用する変更ではありません。

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: default
spec:
  template:
    metadata:
      labels:
        environment: training
        app: web
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      - key: kubernetes.io/arch
        operator: In
        values:
        - amd64
      - key: node.kubernetes.io/instance-type
        operator: In
        values:
        - m5.large
        - m5.xlarge
        - m5.2xlarge
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
      expireAfter: 720h
      taints:
      - key: example.com/special-taint
        value: 'true'
        effect: NoSchedule
      startupTaints: []
  limits:
    cpu: '1000'
    memory: 1000Gi
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
```

### 要件の設定

要件は相互に、EC2NodeClass と、Pod の制約に照らし合わせて適用されます。amd64 と arm64 を許可しても、対象のインスタンスタイプ、AMI、コンテナイメージが両方をサポートしていなければ意味がありません。利用可能なゾーンやキャパシティタイプを列挙しても、均等に分散されるとは限りません。その目的にはワークロードのトポロジー制約を使用してください。

要件は、Karpenter がプロビジョニングするノードの特性を定義します。

```yaml
template:
  spec:
    requirements:
    - key: karpenter.sh/capacity-type
      operator: In
      values:
      - on-demand
      - spot
    - key: kubernetes.io/arch
      operator: In
      values:
      - amd64
      - arm64
    - key: node.kubernetes.io/instance-type
      operator: In
      values:
      - m5.large
      - m5.xlarge
      - c5.large
      - m6g.large
      - c6g.large
    - key: topology.kubernetes.io/zone
      operator: In
      values:
      - us-west-2a
      - us-west-2b
      - us-west-2c
    - key: kubernetes.io/os
      operator: In
      values:
      - linux
```

### 制限の設定

`spec.limits` はプロビジョニング済みリソースの合計を制限しますが、並行プロビジョニングでは結果整合性のあるチェックを使うため、一時的に制限を超える可能性があります。これは厳密な請求上限ではありません。API や GitOps による型の違いを避けるため、数量は文字列にするのが安全です。

```yaml
limits:
  cpu: '1000'
  memory: 1000Gi
  nvidia.com/gpu: '10'
```

### 実験的な DRA 割り当ての追跡（v1.13）

Karpenter v1.13 のコア機能に、DRA デバイス割り当ての追跡が追加されました。これは、本番環境での DRA プロビジョニングを一律に保証するものではありません。AWS の 1.14.1 chart では `settings.ignoreDRARequests: true` がデフォルトで、upstream では正式な DRA サポートはまだ GA ではないとされています。Kubernetes 1.29 以上であることだけでは、互換性の根拠として不十分です。実際に使用する Kubernetes リソース API、DRA ドライバー、ResourceClaims/ResourceSlices、Karpenter の設定を検証してください。DRA claim を、以下の device-plugin 拡張リソースの例と同じものとして扱わないでください。

### ノード有効期限の設定

`expireAfter` は、有効期限による drain が始まる時点を定義するものであり、置き換えが完了する時刻を保証するものではありません。以下の任意設定 `terminationGracePeriod` は drain の期限を設けますが、PDB によってブロックされている Pod を含め、残っている Pod を強制削除することがあります。アプリケーションのシャットダウンと復旧要件を検証したうえで、この期限を決めてください。

```yaml
spec:
  template:
    spec:
      expireAfter: 720h
      terminationGracePeriod: 30m
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
```

### NodeReadinessController の taint の認識（v1.13）

Karpenter v1.13 のコア機能は、初期化されていない管理対象ノードのスケジューリングをシミュレーションする際、独立した NodeReadinessController の `readiness.k8s.io/` taint を一時的なものとして認識します。ただし、初期化完了と判断する前に、これらの taint が消えるのを引き続き待ちます。taint を削除したり、Kubernetes スケジューラーが taint を無視できるようにしたりするわけではありません。その他のイニシャライザーの taint については、正確な `startupTaints` の設定と、それを削除するコントローラーが引き続き必要です。

### 2026年7月の更新: v1.14 リリース

2026年7月11日にリリースされた Karpenter v1.14 には、次の機能が追加されています。

- **CapacityBuffers API のサポート**: アルファ版のキャパシティバッファ統合です。`CapacityBuffer` はデフォルトで無効になっており、対応する CRD とコントローラーの設定が必要です。確保した予備キャパシティは、無料のキャパシティでも、レイテンシの保証でもありません。
- **プレビューインスタンスタイプのサポート**: 対象となるプレビュー提供タイプを認識します。実際にプロビジョニングするには、アカウント/リージョンでのアクセスと提供状況が引き続き必要です。
- **Nitro Enclaves のサポート**: NodeClaim のリソース要求に `eks.amazonaws.com/nip-slots` が含まれるとき、プロバイダーは生成した起動テンプレートの `EnclaveOptions.Enabled` を設定します。対応するインスタンス、AMI、device-plugin の設定が引き続き前提条件です。1.14.1 に `EC2NodeClass.spec.enclaveOptions` フィールドはありません。
- バグ修正: セカンダリ ENI 上のプライマリ IP の計上、Zonal Shift キャッシュが確実に構築されるようにする修正、AWS SDK クライアントのタイムアウトをオペレーターの設定に組み込む修正など

詳細は [v1.14.0 リリースノート](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.14.0)を参照してください。

2026年7月17日には、古いブランチにも 1.3.8 や 1.11.3 などのパッチが提供されました。この過去のバックポートが、それらの間にあるすべてのマイナーバージョンのサポート継続を意味するわけではありません。現在のサポートポリシーでは、LTS 1.9 は2027年2月まで、LTS 1.14 は2027年7月までサポートされます。通常のマイナーバージョンは、次のマイナーバージョンがリリースされるまでしかサポートされません。古い系列が保守され続けると決めつけず、サポート対象の系列を選び、その移行ガイダンスに従ってください。

AWS が2026年7月22日に発表した内容では、Karpenter/EKS Auto Mode に EFA ネットワークインターフェイスとプレイスメントグループの設定が追加されました。AWS Karpenter 1.14.1 で使う具体的なフィールドは `EC2NodeClass.spec.networkInterfaces` と `spec.placementGroupSelector` であり、NodePool のフィールドではありません。EFA 専用インターフェイスは VPC の IP アドレスを消費しませんが、デバイス/カードインデックス 0 にプライマリの `interface` が引き続き必要です。名前または ID で既存のプレイスメントグループを選択してください。クラスター/スプレッド/パーティションの戦略とサポート対象のインスタンスによって、配置が制約されます。この例は HPC ワークロードを設定または検証するものではありません。

### 2026年8月の更新: v1.14.1 パッチリリース

v1.14 系列で最初のパッチである [v1.14.1](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.14.1) は、2026年8月21日に公開されました。upstream の `sigs.k8s.io/karpenter` のバージョンを更新し、v1.14.0 以降に追加された修正を cherry-pick した保守リリースです。

### 2026年10月の更新: v1.15.0 標準リリース

通常版（LTS ではないマイナーバージョン）の [v1.15.0](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.0) は、2026年10月10日に公開されました。主な変更点は次のとおりです。

- **ノード修復が任意の中断として扱われるように変更**: ノード修復が中断処理の仕組みに統合されました。キャパシティ制約のある NodePool で、置き換えノードを先に準備できない場合は、終了を先に行って修復します。`ec2:RebootInstances` による再起動が修復アクションとして追加されました（AWS の機能ゲート `RebootForRepair` が必要）。従来の修復コントローラーも `--legacy-node-repair` フラグで引き続き使用できます。
- **KubeletConfiguration の CEL サポート**: `maxPodsExpression`、`kubeReserved`、`systemReserved` で CEL 式を使用できるようになり、EC2NodeClass の KubeletConfiguration フィールドも拡張されました。
- **DRA サポートの拡大**: 優先順位付きの代替候補と、NVIDIA および EFA ドライバーの DRA サポートが追加されました。
- その他: `--aws-feature-gates` フラグ、デフォルトでの Pod トポロジー分散の考慮、プロビジョニング時のインスタンスタイプのボリューム制限の計上、`karpenter_pods_disrupted_total` などの新しい中断メトリクス、機能ゲートで制御される Pod 削除コスト管理コントローラー

サポートポリシーでは、通常のマイナーバージョンは次のマイナーバージョンがリリースされるまでしかサポートされません。v1.15.0 のリリースに伴い、v1.14 は LTS 系列としてのみ継続し（2027年7月まで）、この章の例も引き続き 1.14 LTS（1.14.1）を使用します。Kubernetes 1.37 には Karpenter 1.15.x が必要です。Kubernetes 1.37 が必要な場合、または 1.15 に移行する場合は、まず [v1.15 の互換性マトリクス](https://karpenter.sh/v1.15/upgrading/compatibility/)とアップグレードガイダンスを確認してください。詳細は [v1.15.0 リリースノート](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.0)を参照してください。

### 2026年10月の更新: v1.15.1 と LTS パッチリリース

2026年10月20日から23日にかけて、サポート対象の系列でパッチリリースが公開されました。[v1.15.1](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.1)（1.15 系列初のパッチ。互換性のあるキャパシティ予約がすべて満杯のとき、処理を延期する代わりに設定の制約を緩和する修正や、作成後のラベル同期時にノード修復をキューへ追加する修正を含む）、1.14 LTS 系列の [v1.14.2](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.14.2) と [v1.14.3](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.14.3)（`SpotMaxPriceTooLow` を ICE エラーとして分類する修正、回収中の中断可能なキャパシティ予約を利用できないキャパシティとして扱う修正など）、および 1.9 LTS 系列の [v1.9.3](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.9.3) です。3 系列すべてで Go ツールチェーンも 1.26.10 に更新されました。これは、侵害された eMudhra 中間 CA 証明書を信頼しなくなる Go のパッチリリースです（CVE-2026-111943）。

### 2026年11月の更新: EKS Auto Mode と Karpenter の DRA サポートを発表

2026年11月9日、AWS は EKS Auto Mode と Karpenter で、NVIDIA GPU および Elastic Fabric Adapter（EFA）ネットワークデバイスに対する Kubernetes Dynamic Resource Allocation（DRA）をサポートすると発表しました。ワークロードは DRA を通じて必要なデバイス属性を宣言でき、複数の Pod 間で GPU デバイスを共有できます。Karpenter はすべての Kubernetes バージョンで DRA をサポートします。EKS Auto Mode では Kubernetes 1.36 以降がサポート対象ですが、AWS GovCloud (US) および中国のリージョンは対象外です。詳細は[発表](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-eks-auto-mode-karpenter-dra/)を参照してください。

### 2026年11月の更新: v1.15.2 パッチリリース

2026年11月12日に公開された [v1.15.2](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.2) は、DRA のインスタンスタイプメタデータのみを更新します。アルファ版の `settings.awsFeatureGates.draNVIDIAGPU` または `settings.awsFeatureGates.draEFA` のゲート（または `settings.enableDRA`）が有効でない限り、変更の影響はありません。`g7` と `g7e` の NVIDIA GPU DRA メタデータを追加し、既存の GPU インスタンスタイプの GPU メモリ属性を更新します。一方、分割 GPU の `g6f` と `gr6f` では NVIDIA DRA メタデータがなくなり、Karpenter は `gpu.nvidia.com` の claim に対してこれらを選択しなくなります。EFA DRA メタデータの対象インスタンスタイプは 29 から 302 に増えました。新たに追加されたエントリーで設定されるのは、`dra.net/pciDevice`、`dra.net/pciVendor`、`dra.net/rdma` のみです。ソースからビルドするには、Go 1.26.11 以降が必要です。

### 2026年12月の更新: v1.15.4 と LTS パッチリリース

2026年12月7日、サポート対象の 3 系列でパッチリリースが公開されました。[v1.15.4](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.4)、1.14 LTS 系列の [v1.14.5](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.14.5)、および 1.9 LTS 系列の [v1.9.5](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.9.5) です。3 系列に共通する修正では、Karpenter コントローラーが**自ら作成した起動テンプレートからのみノードを起動する**ように制限されています。各系列で upstream の `sigs.k8s.io/karpenter` のバージョンも更新されています。

### 2026年12月の更新: Kueue の CapacityBuffer Admission Check

2026年12月8日、Kubernetes ブログに[「Kueue Now Works with Karpenter: Capacity-Aware Admission with CapacityBuffers」](https://kubernetes.io/blog/2026/12/08/kueue-karpenter-capacitybuffers/)が掲載されました。Karpenter は ProvisioningRequest を実装していないため、Kueue には Karpenter にキャパシティを要求し、その確保を待つ方法がありませんでした。Kueue v0.21 のアルファ版 CapacityBuffer admission check によって、この問題が解消されます。Kueue はワークロードの Pod の形状に一致する CapacityBuffer を作成し、Karpenter は必要に応じてノードを追加して Pod 用の空きを確保します。バッファに空きがあると報告されてから、Kueue がワークロードを admission します。Karpenter v1.14 以降と、アルファ版 `CapacityBuffer` サポートの有効化が必要です（7月の更新を参照。デフォルトでは無効）。また、admission check 自体もアルファ版であり、文書化された制限があります。

## NodeClass

NodeClass は、Karpenter がプロビジョニングするノードの設定を定義します。AWS では EC2NodeClass CRD を使用します。

### AWS EC2NodeClass の設定

```yaml
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: default
spec:
  subnetSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
  securityGroupSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
  tags:
    karpenter.sh/discovery: my-cluster
    environment: training
  blockDeviceMappings:
  - deviceName: /dev/xvda
    ebs:
      volumeSize: 100Gi
      volumeType: gp3
      deleteOnTermination: true
      encrypted: true
  role: KarpenterNodeRole-my-cluster
  amiSelectorTerms:
  - alias: al2023@latest
  userData: '#!/bin/bash

    echo "Hello from Karpenter node!"

    '
  metadataOptions:
    httpEndpoint: enabled
    httpProtocolIPv6: disabled
    httpPutResponseHopLimit: 1
    httpTokens: required
```

### サブネットとセキュリティグループの選択

サブネットとセキュリティグループは selector term で選択します（複数の term は OR、1 つの term 内のタグは AND で評価されます）。

```yaml
subnetSelectorTerms:
- tags:
    karpenter.sh/discovery: my-cluster
    Name: private-*
securityGroupSelectorTerms:
- tags:
    karpenter.sh/discovery: my-cluster
```

### AMI の設定

Karpenter は `amiSelectorTerms` を使って AMI を選択します。alias はファミリー/バージョンを選択します。**`@latest` はバージョンを固定するものではなく**、解決される AMI が変わってドリフトを引き起こす可能性があります。`@latest` を使った例は学習用です。本番環境への展開前に、実在するリリース日を使った明示的なサポート対象 AMI リリース（`al2023@vYYYYMMDD`）または承認済み AMI ID を解決してテストしてください。Kubernetes 1.33 以降向けの AL2 EKS AMI は公開されていません。以下はそれぞれ別の選択肢です。Custom AMI では、正しく動作するブートストラップ、登録時の taint、kubelet、CNI/runtime、アイデンティティの設定が必要です。

```yaml
# Amazon Linux 2023
amiSelectorTerms:
  - alias: al2023@latest
---
# Bottlerocket
amiSelectorTerms:
  - alias: bottlerocket@latest
---
# Custom AMI (by ID): amiFamily is required when no alias term is used
amiFamily: Custom
amiSelectorTerms:
  - id: "ami-0123456789abcdef0"
# Ubuntu: no v1 alias; use amiFamily: Custom with an id/tags/name term
```

### ブロックデバイスの設定

デバイスマッピングは AMI ファミリーによって異なります。以下の AL2023 の例では、ルートデバイスに /dev/xvda を使用しています。他の AMI については、実際のレイアウトを確認してください。追加のボリュームには、明示的なファイルシステム/マウント設定またはアプリケーションのストレージ計画が必要です。カスタマーマネージド KMS キーには、適切なキー/IAM 権限も必要です。

ノードのストレージ設定を定義できます。

```yaml
blockDeviceMappings:
- deviceName: /dev/xvda
  ebs:
    volumeSize: 100Gi
    volumeType: gp3
    iops: 3000
    throughput: 125
    deleteOnTermination: true
    encrypted: true
    kmsKeyID: arn:aws:kms:us-west-2:111122223333:key/1234abcd-12ab-34cd-56ef-1234567890ab
- deviceName: /dev/xvdb
  ebs:
    volumeSize: 500Gi
    volumeType: gp3
    deleteOnTermination: true
    encrypted: true
```

### User Data の設定

以下のシェルの user-data 断片は AL2023 を前提としています。AL2023 では、Karpenter が生成したブートストラップ/nodeadm の設定がカスタムデータにマージされます。Bottlerocket/Windows 向けの汎用ブートストラップとして有効なものではありません。起動のたびに制限のないパッケージ更新を実行するのではなく、AMI にパッケージを組み込んでテストしてください。設定、IAM 権限、ネットワーク経路なしに CloudWatch Agent をインストール/起動しても、テレメトリが収集されるとは限りません。

```yaml
userData: |
  #!/bin/bash
  set -euo pipefail
  # Only for a workload that requires this setting; keep node packages in a tested AMI.
  cat > /etc/sysctl.d/99-workload-map-count.conf <<'EOF'
  vm.max_map_count=262144
  EOF
  sysctl -p /etc/sysctl.d/99-workload-map-count.conf
```

### ノード統合のプロセス

次の図は Karpenter のノード統合プロセスを示しています。この機能は、クラスターの効率を最適化し、コストを削減するうえで重要です。

![概念的な統合の流れ: ワークロードが既存または置き換え後のキャパシティに収まるかをシミュレーションし、必要な場合は置き換え先を準備してから、対象の古いノードを終了する前に Pod を退避して再作成する。これは稼働中 Pod のライブマイグレーションでも、3 対 1 の置き換えを保証するものでもありません。](../.gitbook/assets/en-autoscaling-02-karpenter-2.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-2.html)

## 中断処理

設定された中断処理は、キャパシティが失われる前に対応しようとします。結果は、通知、置き換え先のキャパシティ、シャットダウン期限、アプリケーションの復旧によって決まります。可用性が中断しないことは保証されません。

### 中断処理の統合

クラウドの中断処理は統合/有効期限とは別のものです。次のようなシグナルを扱います。

1. **Spot 中断警告**: 可能な場合は drain を開始し、置き換え用のキャパシティを要求します。通知から復旧までの猶予時間は、復旧 SLA を保証するものではありません。
2. **予定されたヘルス/メンテナンスイベント**: 影響を受けるインスタンスに対応します。
3. **インスタンスの停止/終了イベント**: サービスから離脱するキャパシティを調整します。
4. **EC2 インスタンスステータスの失敗**: 必要な EC2 API 権限を使ってヘルスを調査します。Rebalance recommendation はイベントとして発行されるだけで、自動的な taint/drain/terminate 操作にはなりません。

### 中断処理の設定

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
          values: ["on-demand"]
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default

      # Node expiration settings
      expireAfter: 720h  # 30 days
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
```

### drain の設定

Karpenter は通常、猶予期間のある drain 中に eviction を使います。Helm の設定はコントローラーを設定します。NodePool の disruption budget は、任意の統合/ドリフトの開始を制限するものであり、同時に失われるすべてのノードを制限するものではありません。30% の budget は切り上げた後、削除中/NotReady のノード数を差し引きます。厳密な 30% の上限ではありません。有効期限、中断、修復では、強制的な処理の挙動が異なる場合があります。`interruptionQueue` を有効にする前に、名前付きの SQS キュー、EventBridge ルール/ターゲット、キューポリシー、コントローラーの権限を設定してください。Helm フィールドを設定しただけでは、それらは作成されません。

```yaml
settings:
  clusterName: my-cluster
  interruptionQueue: my-cluster
  batchMaxDuration: 10s
  batchIdleDuration: 1s
  featureGates:
    spotToSpotConsolidation: false
controller:
  resources:
    requests:
      cpu: 1
      memory: 1Gi
    limits:
      cpu: '1'
      memory: 1Gi
logLevel: info
```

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
          values: ["on-demand"]
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
      expireAfter: 720h
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
    budgets:
      - nodes: "30%"   # Voluntary budget: round up, then subtract deleting/not-ready nodes
```

### PDB（PodDisruptionBudget）との統合

PDB は正常なレプリカ数に応じて任意の eviction を制限します。レプリカを作成したり、アプリケーションの可用性を保証したりするものではありません。以下の `minAvailable: 2` の場合、eviction が許可されるには、一致する正常な Pod が十分に存在する必要があります。インスタンスの喪失や強制終了の期限によって、Pod が中断される可能性は依然としてあります。

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: app-pdb
  namespace: default
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: my-app
```

## 統合

Karpenter は、さまざまな Kubernetes サービスやクラウドサービスと統合できます。

### Kubernetes との統合

#### 1. Pod トポロジー分散制約

Karpenter はノードをプロビジョニングする際に Pod トポロジー分散制約を考慮します。

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-server
  namespace: default
spec:
  replicas: 10
  template:
    spec:
      topologySpreadConstraints:
      - maxSkew: 1
        topologyKey: topology.kubernetes.io/zone
        whenUnsatisfiable: DoNotSchedule
        labelSelector:
          matchLabels:
            app: web-server
      containers:
      - name: web-server
        image: nginx:1.30.6
        ports:
        - containerPort: 80
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            memory: 256Mi
    metadata:
      labels:
        app: web-server
  selector:
    matchLabels:
      app: web-server
```

#### 2. Pod の Affinity/Anti-Affinity

Karpenter は Pod の Affinity と Anti-Affinity のルールを考慮します。

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-server
  namespace: default
spec:
  replicas: 10
  template:
    spec:
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
          - labelSelector:
              matchExpressions:
              - key: app
                operator: In
                values:
                - web-server
            topologyKey: kubernetes.io/hostname
      containers:
      - name: web-server
        image: nginx:1.30.6
        ports:
        - containerPort: 80
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            memory: 256Mi
    metadata:
      labels:
        app: web-server
  selector:
    matchLabels:
      app: web-server
```

#### 3. Taint と toleration

GPU の例には、互換性のある高速化 AMI、NVIDIA ドライバー、GPU の taint を toleration して nvidia.com/gpu を通知する device-plugin DaemonSet が必要です。BusyBox Pod は GPU の予約を示すだけで、CUDA を実行またはベンチマークするものではありません。実際の GPU アプリケーションイメージで別途検証してください。

Karpenter はノードをプロビジョニングする際に taint と toleration を考慮します。

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: gpu
spec:
  template:
    spec:
      requirements:
      - key: node.kubernetes.io/instance-type
        operator: In
        values:
        - g4dn.xlarge
        - g4dn.2xlarge
      taints:
      - key: nvidia.com/gpu
        value: 'true'
        effect: NoSchedule
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: gpu-app
  namespace: default
spec:
  replicas: 3
  template:
    spec:
      tolerations:
      - key: nvidia.com/gpu
        operator: Exists
        effect: NoSchedule
      nodeSelector:
        karpenter.sh/nodepool: gpu
      containers:
      - name: gpu-allocation-demo
        image: busybox:1.38.0
        command:
        - sh
        - -c
        - sleep 3600
        resources:
          requests:
            cpu: 100m
            memory: 64Mi
          limits:
            memory: 128Mi
            nvidia.com/gpu: 1
    metadata:
      labels:
        app: gpu-app
  selector:
    matchLabels:
      app: gpu-app
```

### AWS との統合

#### 1. EC2 Spot インスタンス

Karpenter はコストの最適化に EC2 Spot インスタンスをサポートします。

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: spot
spec:
  template:
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - spot
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: spot
---
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: spot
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

#### 2. EC2 インスタンスプロファイル

role と instanceProfile は相互排他的です。role を使う場合、Karpenter はインスタンスプロファイルを管理するため、対応する IAM API の権限と接続性が必要です。クラスターから IAM エンドポイントへの経路がない場合は、事前にプロビジョニングした instanceProfile を使用してください。IAM に PrivateLink エンドポイントはありません。コントローラーには引き続きノードロールへの PassRole が必要です。また、EC2 認証情報を持っていることと EKS ノードアクセスは別のものです。

Karpenter は EC2 インスタンスプロファイルを使ってノードに IAM 権限を付与します。

```yaml
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: default
spec:
  instanceProfile: KarpenterNodeInstanceProfile-my-cluster
  amiSelectorTerms:
  - alias: al2023@latest
  subnetSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
  securityGroupSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
```

#### 3. 起動テンプレートの置き換え（EC2NodeClass）

Karpenter v1 は、ユーザー指定の EC2 起動テンプレートを受け付けません（従来の `launchTemplate` フィールドは削除されました）。Karpenter は EC2NodeClass から独自に起動テンプレートを生成して管理します。そのため、起動テンプレートに設定していた項目は EC2NodeClass に直接記述します。

```yaml
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: node-config
spec:
  role: KarpenterNodeRole-my-cluster
  subnetSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
  securityGroupSelectorTerms:
  - tags:
      karpenter.sh/discovery: my-cluster
  amiSelectorTerms:
  - alias: al2023@latest
  userData: '#!/bin/bash

    echo "Hello from Karpenter node!"

    '
  blockDeviceMappings:
  - deviceName: /dev/xvda
    ebs:
      volumeSize: 100Gi
      volumeType: gp3
      deleteOnTermination: true
      encrypted: true
  metadataOptions:
    httpEndpoint: enabled
    httpProtocolIPv6: disabled
    httpPutResponseHopLimit: 1
    httpTokens: required
```
## Amazon EKS との統合

AWS プロバイダーは、アイデンティティ、ネットワーク、ノードアクセス、ブートストラップが設定されていれば、EKS が管理するコンピューティングリソースと並行して EC2 キャパシティをプロビジョニングできます。

![Amazon EKS クラスター内の Karpenter コントローラーが IAM ロールを引き受け、EC2 API を直接呼び出すアーキテクチャ図。Auto Scaling Group と Managed Node Group を介さずに EC2 インスタンスを作成します。](../.gitbook/assets/en-autoscaling-02-karpenter-3.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-3.html)

### EKS クラスターの準備

すべての例示名を一貫して置き換えてください。ワーカーノードに適したサブネット/セキュリティグループだけを選択してください。すべてのコントロールプレーン用サブネットにタグを付ける方法は、安全なリソース検出ではありません。ノードの起動を許可する前に、サブネットのルート、セキュリティルール、CNI の IP キャパシティ、必要なプライベートエンドポイントを確認してください。

#### 1. クラスタータグの設定

インフラストラクチャ設定で、承認済みのワーカーサブネットとセキュリティグループだけにタグを付けてください。対象リソースを選択するのは VPC のタグではありません。検出に使う値は例（ここでは `my-cluster`）と一致させる必要があります。タグがあるだけでは、プライベートルーティング、適切なセキュリティルール、十分な空きアドレスがあることの証明にはなりません。NodePool を適用する前に、実際のリソースとルートを確認してください。

```bash
# Inspect resources that your infrastructure configuration has tagged for this cluster.
: "${CLUSTER_NAME:?Set the existing cluster name}"
: "${AWS_REGION:?Set the cluster Region}"
aws ec2 describe-subnets --region "$AWS_REGION" \
  --filters "Name=tag:karpenter.sh/discovery,Values=${CLUSTER_NAME}" \
  --query 'Subnets[].{ID:SubnetId,AZ:AvailabilityZone,FreeIPs:AvailableIpAddressCount,PublicIPOnLaunch:MapPublicIpOnLaunch,VPC:VpcId}'
aws ec2 describe-security-groups --region "$AWS_REGION" \
  --filters "Name=tag:karpenter.sh/discovery,Values=${CLUSTER_NAME}" \
  --query 'SecurityGroups[].{ID:GroupId,VPC:VpcId,Name:GroupName}'
# Inspect explicit and main route-table associations for the intended subnets.
aws ec2 describe-route-tables --region "$AWS_REGION" \
  --filters "Name=vpc-id,Values=$(aws eks describe-cluster --region "$AWS_REGION" --name "$CLUSTER_NAME" --query cluster.resourcesVpcConfig.vpcId --output text)"
```

#### 2. IAM ロールの設定

先ほどの不完全な手書きの全許可ポリシーではなく、以下に示すバージョン固有のコントローラーポリシーとインフラストラクチャの参照情報を使用してください。コントローラーの認証情報（ここでは IRSA）、ノードの認証情報、VPC CNI/ワークロードのアイデンティティは、それぞれ別のものです。コントローラーの信頼ポリシーは、クラスターの OIDC プロバイダー、`system:serviceaccount:karpenter:karpenter`、`aud: sts.amazonaws.com` と一致させる必要があります。このバージョンと選択した機能で必要なアクション/リソース/条件だけを付与してください。API ベースの認証が有効な場合、通常は `EC2_LINUX` アクセスエントリーを通じて、ノードロールに EKS への参加を許可する必要があります。以下の調査用コマンドは IAM ロールもアクセスエントリーも作成しません。

```bash
# Download a versioned reference for review; this does not create a CloudFormation stack.
KARPENTER_VERSION="1.14.1"
curl --fail --show-error --location \
  "https://raw.githubusercontent.com/aws/karpenter-provider-aws/v${KARPENTER_VERSION}/website/content/en/preview/getting-started/getting-started-with-karpenter/cloudformation.yaml" \
  --output karpenter-cloudformation-reference.yaml
# Inspect the existing role's attached and inline policies.
: "${CLUSTER_NAME:?Set the existing cluster name}"
aws iam list-attached-role-policies --role-name "KarpenterControllerRole-${CLUSTER_NAME}"
aws iam list-role-policies --role-name "KarpenterControllerRole-${CLUSTER_NAME}"
```

### EKS クラスターへの Karpenter のインストール

```bash
# Run only after the prerequisites and the current kubectl context are verified.
: "${CLUSTER_NAME:?Set the existing cluster name}"
: "${ACCOUNT_ID:?Set the AWS account ID}"
: "${CLUSTER_ENDPOINT:?Set the matching EKS endpoint}"
KARPENTER_VERSION="1.14.1"
helm install karpenter oci://public.ecr.aws/karpenter/karpenter \
  --version "$KARPENTER_VERSION" \
  --namespace karpenter --create-namespace \
  --set-string 'serviceAccount.annotations.eks\.amazonaws\.com/role-arn'="arn:aws:iam::${ACCOUNT_ID}:role/KarpenterControllerRole-${CLUSTER_NAME}" \
  --set-string settings.clusterName="$CLUSTER_NAME" \
  --set-string settings.clusterEndpoint="$CLUSTER_ENDPOINT" \
  --set-string settings.interruptionQueue="$CLUSTER_NAME" \
  --wait --timeout 5m
```

### EKS Managed Node Group との併用

Karpenter は EKS Managed Node Group と共存できます。次の NodePool は別の EC2 ノードをプロビジョニングするもので、Managed Node Group を管理するわけではありません。コントローラーは信頼できるブートストラップ用キャパシティ上で動作させてください（デフォルトの chart では Karpenter ノードを除外し、異なるホストで 2 つのレプリカを要求します）。

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: managed-ng
spec:
  template:
    metadata:
      labels:
        managed-by: karpenter
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      - key: node.kubernetes.io/instance-type
        operator: In
        values:
        - m5.large
        - m5.xlarge
      taints:
      - key: managed-by
        value: karpenter
        effect: NoSchedule
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: managed-ng
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
---
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: managed-ng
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
  tags:
    karpenter.sh/discovery: my-cluster
```

### EKS Fargate との併用

Fargate は Kubernetes の topologySpreadConstraints を実装しておらず、Kubernetes の affinity/anti-affinity ルールも適用されません。デフォルトの chart にある EC2 配置制約によって Fargate の AZ 分散が保証されると考えないでください。プロファイルとサブネットの配置は別途設計して検証してください。

選択範囲を限定した Fargate profile でコントローラー Pod を実行し、Karpenter が EC2 ワーカーノードをプロビジョニングできます。Karpenter は Fargate キャパシティを作成せず、そのプロファイルも管理しません。`default`/`kube-system` 全体ではなく、namespace `karpenter` とコントローラーのラベルを選択するプロファイルを準備してください。JSON の選択条件の形式は `[{"namespace":"karpenter","labels":{"app.kubernetes.io/name":"karpenter"}}]` です。プロファイルには専用の Pod 実行ロールとプライベートサブネットが必要です。コントローラーの AWS 権限には引き続き IRSA が必要です（EKS Pod Identity は Fargate ではサポートされていません）。次のコマンドは既存のプロファイルを調査するだけです。

```bash
# Inspect an existing, narrowly selected controller Fargate profile.
: "${CLUSTER_NAME:?Set the existing cluster name}"
: "${AWS_REGION:?Set the cluster Region}"
aws eks describe-fargate-profile --region "$AWS_REGION" \
  --cluster-name "$CLUSTER_NAME" --fargate-profile-name karpenter-controller
```

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: ec2
spec:
  template:
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: ec2
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
---
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: ec2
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

### AZ 障害への対応: Amazon ARC Zonal Shift との統合（2026年5月）

Karpenter は有効化された EKS ARC zonal-shift リソースと統合できます。手動の zonal shift、または設定済みの autoshift が有効になると、Karpenter はシフト対象の AZ で新たなキャパシティを作成しないようにします。これはすべての AZ 障害を独自に検出する機能ではなく、Pod/PV の要件によってワークロードがその AZ に固定されている場合にも、それを上書きしません。

シフトが有効な間は、シフト対象の AZ で任意の中断が停止します。また、その AZ へ Pod を移動する必要がある、正常な AZ での中断も防止されます。正常な AZ すべてにおける、あらゆる任意の中断を無条件に停止するわけではありません。EKS/ARC の前提条件、`eks:DescribeCluster`/ARC の権限、`settings.enableZonalShift: true`（環境変数のオプション `ENABLE_ZONAL_SHIFT`）を設定してください。autoshift を使う場合は、別途オプトインと運用設定が必要です。カスタム ARC CRD は不要です。シフトが終了すると処理は再開します。

### EKS のコスト最適化

Karpenter を使って EKS クラスターのコストを最適化できます。

![ノードグループによるスケーリングと、Karpenter の動的なキャパシティ選択、統合、Spot オプションの概念的な比較。スケーリング速度やコスト削減について、測定値や普遍的な優劣が示されているわけではありません。](../.gitbook/assets/en-autoscaling-02-karpenter-4.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-4.html)

#### 1. Spot インスタンスの使用

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: spot
spec:
  template:
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - spot
      - key: kubernetes.io/arch
        operator: In
        values:
        - amd64
        - arm64
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: spot
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
---
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: spot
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

#### 2. 多様なインスタンスタイプの使用

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: flexible
spec:
  template:
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
        - spot
      - key: kubernetes.io/arch
        operator: In
        values:
        - amd64
        - arm64
      - key: node.kubernetes.io/instance-type
        operator: In
        values:
        - m5.large
        - m5.xlarge
        - m5.2xlarge
        - m6g.large
        - m6g.xlarge
        - m6g.2xlarge
        - c5.large
        - c5.xlarge
        - c5.2xlarge
        - c6g.large
        - c6g.xlarge
        - c6g.2xlarge
        - r5.large
        - r5.xlarge
        - r5.2xlarge
        - r6g.large
        - r6g.xlarge
        - r6g.2xlarge
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
```

#### 3. ノード統合の有効化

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
          values: ["on-demand"]
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
  disruption:
    consolidationPolicy: WhenEmptyOrUnderutilized
    consolidateAfter: 1m
```

## ベストプラクティス

![パフォーマンスの最適化、コストの最適化、可用性の向上、セキュリティの強化というカテゴリ別に、Karpenter のベストプラクティスを 4 つの並列リストで示す図。](../.gitbook/assets/en-autoscaling-02-karpenter-5.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-5.html)

### パフォーマンスの最適化

1. **適切なインスタンスタイプを選ぶ**: ワークロードに適したインスタンスタイプを選択します。
2. **多様なインスタンスタイプを許可する**: 可用性とコスト最適化のため、さまざまなインスタンスタイプを許可します。
3. **適切な TTL を設定する**: ワークロードのパターンに合った TTL を設定します。
4. **ノード統合を有効にする**: リソース使用率を最適化するため、ノード統合を有効にします。

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: optimized
spec:
  template:
    spec:
      requirements:
      - key: node.kubernetes.io/instance-type
        operator: In
        values:
        - m5.large
        - m5.xlarge
        - m5.2xlarge
        - c5.large
        - c5.xlarge
        - c5.2xlarge
        - r5.large
        - r5.xlarge
        - r5.2xlarge
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
      expireAfter: 720h
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
```

### コストの最適化

1. **Spot インスタンスを活用する**: コスト削減のために Spot インスタンスを使用します。
2. **適切なインスタンスサイズを選ぶ**: ワークロードに適したインスタンスサイズを選択します。
3. **空のノードの削除を検討する**: 対象のワーカー NodePool はゼロ台まで縮小できます。コントローラー/ブートストラップ用のコンピューティングリソースや、クラスターに関する他のコストは残ります。
4. **ノードの更新を計画する**: 有効期限によって、現在の制約に沿った対象キャパシティのローテーションが行われます。より新しいインスタンスタイプが自動的に選ばれたり、固定された AMI がパッチされたりするわけではありません。

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: cost-optimized
spec:
  template:
    spec:
      requirements:
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - spot
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
      expireAfter: 168h
  disruption:
    consolidationPolicy: WhenEmpty
    consolidateAfter: 30s
```

### 可用性の向上

1. **複数の Availability Zone を使う**: 複数の Availability Zone にノードをデプロイします。
2. **On-demand インスタンスと Spot インスタンスを組み合わせる**: 可用性とコストのバランスを取ります。
3. **適切な PDB を設定する**: 冗長性や復旧の設計と併せ、実際の正常なレプリカ数の範囲で任意の eviction を保護します。
4. **中断処理を設定してテストする**: サービスが中断しないと決めつけずに、通知経路、シャットダウン期限、置き換え用キャパシティを検証します。

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: high-availability
spec:
  template:
    spec:
      requirements:
      - key: topology.kubernetes.io/zone
        operator: In
        values:
        - us-west-2a
        - us-west-2b
        - us-west-2c
      - key: karpenter.sh/capacity-type
        operator: In
        values:
        - on-demand
        - spot
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default
      expireAfter: 720h
  disruption:
    consolidationPolicy: WhenEmptyOrUnderutilized
    consolidateAfter: 60s
```

## トラブルシューティング

### よくある問題

#### 1. ノードのプロビジョニング失敗

**症状**: Pod が Pending 状態のままで、ノードがプロビジョニングされない

**解決方法**:
- Karpenter のログを確認する
- IAM 権限を検証する
- NodePool の設定を確認する

```bash
# Check Karpenter logs
kubectl logs -n karpenter -l app.kubernetes.io/name=karpenter -c controller

# Check NodePool status
kubectl describe nodepool <name>

# Check pod events
kubectl describe pod <name>
```

#### 2. ノード削除の問題

**症状**: 期待どおりにノードが削除されない

**解決方法**:
- TTL の設定を確認する
- ノード統合の設定を検証する
- Pod の drain 状態を確認する

```bash
# Check node status
kubectl describe node <name>

# Check node labels
kubectl get node <name> --show-labels

# Check Karpenter logs
kubectl logs -n karpenter -l app.kubernetes.io/name=karpenter -c controller --since=30m
```

#### 3. インスタンスタイプの選択に関する問題

**症状**: 予期しないインスタンスタイプがプロビジョニングされる

**解決方法**:
- NodePool の要件を確認する
- Pod のリソース要求を検証する
- Availability Zone の制約を確認する

```bash
# Check NodePool requirements
kubectl get nodepool <name> -o yaml

# Check pod resource requests
kubectl describe pod <name>

# Check node information
kubectl describe node <name>
```

### デバッグツール

```bash
# Check Karpenter version
kubectl get deployment -n karpenter karpenter -o jsonpath="{.spec.template.spec.containers[0].image}"

# Check Karpenter logs
kubectl logs -n karpenter -l app.kubernetes.io/name=karpenter -c controller

# Check NodePool list
kubectl get nodepools

# Check EC2NodeClass list
kubectl get ec2nodeclasses

# Check events
kubectl get events --sort-by='.lastTimestamp'

# Inspect the installed chart version and values before any optional log-level change.
helm list --namespace karpenter --filter '^karpenter$'
helm get values karpenter --namespace karpenter
kubectl get nodeclaims -o wide
```

## まとめ

Karpenter は、ワークロードとインフラストラクチャの制約に基づいて、ノードのプロビジョニングとライフサイクルを自動化します。キャパシティ管理の改善に役立ちますが、可用性、パフォーマンス、コストへの効果は、ワークロードごとに検証する必要があります。

このドキュメントでは、Karpenter の基本概念、インストール方法、NodePool と EC2NodeClass の設定、中断処理、さまざまな統合、Amazon EKS との統合、ベストプラクティス、トラブルシューティングについて説明しました。

Karpenter を使うことで、クラスター管理を簡素化し、リソース使用率を最適化して、コストを削減できます。特に Amazon EKS のようなクラウド管理型 Kubernetes 環境では、Karpenter のメリットを最大限に活用できます。

### 次のステップ

- Karpenter を使ったコスト最適化戦略を実装する
- さまざまなワークロードタイプに合わせて NodePool を設定する
- ハイブリッドクラスターのアーキテクチャを設計する
- Karpenter を他の Kubernetes ツールと統合する
- 高度なノードライフサイクル管理戦略を策定する

## 参考資料

- [Karpenter 公式ドキュメント](https://karpenter.sh/)
- [Karpenter AWS Provider リポジトリ](https://github.com/aws/karpenter-provider-aws)
- [Amazon EKS Workshop - Karpenter](https://www.eksworkshop.com/docs/autoscaling/compute/karpenter/)
- [AWS ブログ - Karpenter](https://aws.amazon.com/blogs/aws/introducing-karpenter-an-open-source-high-performance-kubernetes-cluster-autoscaler/)
- [Karpenter のベストプラクティス](https://aws.github.io/aws-eks-best-practices/karpenter/)
- [Karpenter GitHub リリース](https://github.com/aws/karpenter-provider-aws/releases)
- [AWS What's New - Karpenter ARC Zonal Shift サポート](https://aws.amazon.com/about-aws/whats-new/2026/05/karpenter-arc-zonal-shift/)
- [AWS What's New - Amazon EKS Managed Node Group のウォームプールサポート](https://aws.amazon.com/about-aws/whats-new/2026/04/amazon-eks-managed-node-groups-ec2-warm-pools/)

## クイズ

この章で学んだことを確認するには、[トピック別クイズ](../quizzes/autoscaling/06-karpenter-quiz.md)に挑戦してください。

この改訂版で確認した一次資料: [互換性](https://karpenter.sh/v1.14/upgrading/compatibility/)、[NodePool](https://karpenter.sh/v1.14/concepts/nodepools/)、[EC2NodeClass](https://karpenter.sh/v1.14/concepts/nodeclasses/)、[Disruption](https://karpenter.sh/v1.14/concepts/disruption/)、[サポートポリシー](https://github.com/aws/karpenter-provider-aws/blob/main/SUPPORT.md)、[バージョンを固定した Helm values](https://github.com/aws/karpenter-provider-aws/blob/v1.14.1/charts/karpenter/values.yaml)、[Readiness taint](https://github.com/kubernetes-sigs/karpenter/commit/05431485c90c76a3a662b678a46c1a8da330038d)、[バージョンを固定した DRA オプション](https://github.com/kubernetes-sigs/karpenter/blob/6e7eab7a0f48/pkg/operator/options/options.go)、[EKS ノードの IAM](https://docs.aws.amazon.com/eks/latest/userguide/create-node-role.html)、[Fargate profile](https://docs.aws.amazon.com/eks/latest/userguide/fargate-profile.html)。
