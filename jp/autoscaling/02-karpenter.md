# Karpenter

> **サポート対象バージョン**: Karpenter 1.14 LTS（例: 1.14.1）。互換性およびプロバイダーのサポート表を参照して、Kubernetes/EKS のバージョンを選択してください。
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

Karpenter はオープンソースのノード自動スケーラーです。この章では AWS プロバイダーを使用します。このプロバイダーは、互換性のある Kubernetes ワークロード向けに EC2 キャパシティをプロビジョニングします。可用性と効率は、制約、クラウドのキャパシティ、ノードの初期化、アプリケーション設計によって異なります。

### Karpenter の主な利点

1. **応答性の高いスケーリング**: スケジュールできないワークロードの需要に応じてプロビジョニングを開始します。ノードとアプリケーションの準備完了までの時間に、固定のレイテンシ保証はありません。
2. **コストの最適化**: ワークロードに最適なインスタンスタイプを選択
3. **シンプルな設定**: 宣言型 API による簡単な設定
4. **ワークロード中心の設計**: Pod の要件に基づくノードのプロビジョニング
5. **クラウドとの統合**: クラウドプロバイダーの機能を活用
6. **効率的なビンパッキング**: リソース使用率を最適化
7. **柔軟なノード管理**: ノードライフサイクルの管理と中断処理の統合

### 既存のオートスケーラーとの比較

| 機能 | Karpenter | Cluster Autoscaler | クラウドプロバイダー管理の Node Group |
|---------|-----------|-------------------|---------------------------|
| スケーリング速度 | スケジューリング、EC2 キャパシティ、初期化に依存 | Node Group のスケーリングと初期化に依存 | スケーリングポリシー、キャパシティ、初期化に依存 |
| インスタンスタイプの選択 | 動的 | Node Group ベース | Node Group ベース |
| ビンパッキング効率 | ワークロードと制約に依存 | ワークロードと Node Group に依存 | スケジューラーとスケーリングコントローラーに依存 |
| 設定の複雑さ | 低 | 中 | 低 |
| クラウドとの統合 | プロバイダー固有の実装 | 複数のクラウドプロバイダーとの統合 | プロバイダー標準 |
| Node Group の管理 | 不要 | 必要 | 必要 |
| 中断処理 | 設定したイベント処理とノードライフサイクル | プラットフォームまたは統合に依存 | プラットフォーム固有の処理 |

> **注**: EKS では、2026年4月8日に Managed Node Group のウォームプールサポートが追加されました。初期化済みインスタンスを使うと、初期化作業の繰り返しを減らせます。Stopped モードと Running モードでは状態遷移にかかる時間とコストが異なり、スケールイン時の再利用は任意です。AWS によると、Cluster Autoscaler との統合に追加設定は不要です。ただし、再開、ノードの準備完了、アプリケーションの起動には、依然として時間がかかります。これは EKS Managed Node Group/Auto Scaling の機能であり、Karpenter が管理するプールではありません。

## アーキテクチャ

Karpenter は Kubernetes コントローラーとして動作し、スケジュールできない Pod を検出して、適切なノードをプロビジョニングします。

![Kubernetes クラスター内の Karpenter コントローラーがスケジュールできない Pod を監視し、CEL で検証される NodePool および EC2NodeClass CRD を使用して、Kubernetes API とクラウドプロバイダーの Instance API を呼び出し、コンピュートインスタンスをプロビジョニングするアーキテクチャ図。](../.gitbook/assets/en-autoscaling-02-karpenter-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-0.html)

### Karpenter のワークフロー

次の図は、EKS クラスターで Karpenter がどのように動作するかを示しています。

![スケジュールできない Pod が Kubernetes API 経由で Karpenter コントローラーに通知され、Karpenter が AWS EC2 API に問い合わせてノードを要求し、新しいノードが登録されると Pod が最終的にスケジュールされるまでのシーケンス図。](../.gitbook/assets/en-autoscaling-02-karpenter-1.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-1.html)

### 主なコンポーネント

1. **Karpenter コントローラー**: スケジューリングの要件をシミュレートし、NodeClaim を作成してノードのライフサイクルを管理します。実際の Pod のバインドは Kubernetes スケジューラーが行います。
2. **CRD の CEL 検証**: NodePool と EC2NodeClass は CRD 内の CEL ルールで検証されます（Karpenter 1.1 では admission/conversion webhook が削除されました）。
3. **NodePool と NodeClaim の CRD**: NodePool はポリシーを定義し、NodeClaim はプロビジョニングされた個々のノードの要件とライフサイクルを記録します。
4. **EC2NodeClass CRD**: プロビジョニングするノードの設定を定義します。
5. **クラウドプロバイダーとの統合**: クラウドプロバイダーの API と統合し、コンピュートリソースを管理します。

### 動作の仕組み

1. Karpenter コントローラーがスケジュールできない Pod を検出します。
2. Pod の要件（リソース、ノードセレクター、toleration など）を分析します。
3. NodePool と EC2NodeClass の設定に基づき、適切なノードタイプを決定します。
4. クラウドプロバイダーの API を呼び出して、ノードをプロビジョニングします。
5. ノードが登録されて準備完了になると、Kubernetes スケジューラーが条件を満たす Pod をバインドできます。Karpenter は kube-scheduler を置き換えるものではありません。
6. Consolidation、drift、expiration、手動削除、クラウドによる中断には、それぞれ異なるトリガーと保護策があります。これらすべてが SQS の中断イベントというわけではありません。

## インストールと設定

apiVersion/kind を含まない YAML ブロックは、説明対象の NodePool または EC2NodeClass の spec に関する設定断片です。単独で kubectl apply するための文書ではありません。

ここで示すのは、既存のクラスターを対象にした独立した学習用の例であり、本番環境にそのまま使えるデプロイ一式ではありません。同じオブジェクト名が繰り返し登場する場合は、代替案を示しています。インストール前に IAM/OIDC、ノードアクセス、承認済みサブネットとセキュリティグループ、ブートストラップ用キャパシティ、中断キューを準備し、検証してください。すべての YAML では `my-cluster` のような例示名をそのまま使用しています。保存済みの YAML ファイル内で kubectl が `${CLUSTER_NAME}` を展開することはありません。この監査では AWS リソースのプロビジョニング、Karpenter のインストール、スケーリングの測定は行っていません。Fresh install のコマンドは、同じリリースがすでに存在する場合は失敗します。既存のインストールでは、バージョン別のアップグレード/CRD 移行ガイドに従ってください。

### 前提条件

- お使いのプラットフォームと Karpenter の対応表でサポートされている Kubernetes バージョンを使用してください。公開されている対応表では、Kubernetes 1.34 に対する Karpenter の最小バージョンは 1.6、1.35 では 1.9、1.36 では 1.13 です。これらの最小バージョンは、古い Karpenter のマイナーバージョンすべてが引き続き保守されていることを意味しません。v1.14 の対応表には 1.37 は含まれておらず、v1.15 の対応表では Kubernetes 1.37 に Karpenter 1.15.x が必要です。EKS のバージョンの提供状況/サポートは別途確認してください。
- kubectl が設定済みであること
- クラウドプロバイダーの認証情報と権限
- Helm（任意）

### AWS EKS へのインストール

#### 1. IAM ロールとポリシーの設定

コマンドでは、既存のコントローラーロール、ノードロール、および API ベースの EKS 認証（API または API_AND_CONFIG_MAP）がすでにあることを前提としています。CONFIG_MAP のみを使用するクラスターでは、list-access-entries の代わりに既存の aws-auth ノードマッピングを確認してください。セットアップのついでに認証モードを変更しないでください。ノードロールは EC2 を信頼し、ワーカーノード/ECR のプル権限（例: AmazonEKSWorkerNodePolicy と AmazonEC2ContainerRegistryPullOnly）を必要とします。VPC CNI には、サポートされている場合は専用の ID を割り当ててください。SSM 権限は任意であり、設定済みのエージェントが必要です。AmazonEKSClusterPolicy は Karpenter コントローラーポリシーの代わりにはなりません。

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

参照先のキューとブートストラップ用キャパシティを準備してから、Fresh install の例を一度だけ実行してください。アップグレードの場合は、バージョン別の移行ガイドを確認し、対応する CRD を更新してください（例: 別途管理する karpenter-crd Chart を使用）。通常、コントローラー Chart のアップグレードだけでは CRD は更新されません。既存の CRD インストールを移行する前に、所有関係を確認してください。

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

#### 3. インストールの検証

```bash
kubectl get deployments,pods -n karpenter
kubectl rollout status deployment/karpenter -n karpenter --timeout=180s
kubectl get nodepools,ec2nodeclasses,nodeclaims
```

既定のコントローラーレプリカ数が 2 つの場合の参考出力（この監査で実行した際の記録ではありません）:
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

以下の特別な taint は、対応する toleration をワークロードに意図的に要求します。設定した taint を削除することが検証済みの初期化コントローラーを用意するまでは、startupTaints は空にしておきます。削除を担当するコンポーネントを決めずに startup taint を設定すると、ノードが使用できなくなる可能性があります。Limits、初期化、中断処理の例は代替案であり、本番稼働中の NodePool に加算して適用する変更ではありません。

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

### Requirements の設定

Requirements は相互に、EC2NodeClass と、さらに Pod の制約とも交差して適用されます。amd64 と arm64 の両方を許可しても、対象となるインスタンスタイプ、AMI、コンテナイメージが両方をサポートしていなければ意味がありません。対象ゾーン/キャパシティタイプのリストを指定しても、均等に分散されるとは限りません。分散させるには、ワークロードのトポロジー制約を使用してください。

Requirements は、Karpenter がプロビジョニングするノードの特性を定義します。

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

### Limits の設定

`spec.limits` はプロビジョニングされたリソース全体を制限しますが、並列プロビジョニングでは結果整合性に基づくチェックが行われるため、一時的に上限を超えることがあります。厳密な請求上限ではありません。API/GitOps 間の型の違いを避けるには、数量を文字列で指定します。

```yaml
limits:
  cpu: '1000'
  memory: 1000Gi
  nvidia.com/gpu: '10'
```

### 実験的な DRA 割り当て追跡（v1.13）

Karpenter コア v1.13 では、DRA デバイス割り当ての追跡が追加されました。これは、本番環境で DRA によるプロビジョニングが全面的に保証されるという意味ではありません。AWS 1.14.1 Chart では `settings.ignoreDRARequests: true` がデフォルトであり、upstream では DRA の正式サポートはまだ GA ではないとされています。Kubernetes 1.29 以上というだけでは互換性の十分な根拠になりません。実際の Kubernetes リソース API、DRA ドライバー、ResourceClaims/ResourceSlices、Karpenter 設定を検証してください。DRA claim を、以下の device-plugin の拡張リソースの例と同じものとして扱わないでください。

### ノードの有効期限の設定

`expireAfter` は、有効期限によるドレインが始まるタイミングを定義するものであり、置き換えが完了する時刻を保証するものではありません。以下の任意の `terminationGracePeriod` はドレインの期限を設定しますが、PDB によってブロックされた Pod を含め、残っている Pod を強制削除する可能性があります。この期限を設定するのは、アプリケーションのシャットダウンと復旧要件を検証した後にしてください。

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

### NodeReadinessController taint の認識（v1.13）

Karpenter コア v1.13 は、初期化されていない管理対象ノードのスケジューリングシミュレーション中に、別の NodeReadinessController が付与する `readiness.k8s.io/` taint を一時的なものとして認識します。初期化完了と判断する前に、引き続きそれらの taint が消えるのを待ちます。taint を削除したり、Kubernetes スケジューラーに taint を迂回させたりはしません。その他の初期化 taint については、引き続き正確な `startupTaints` の設定と、それらを削除するコントローラーが必要です。

### 2026年7月の更新: v1.14 リリース

2026年7月11日にリリースされた Karpenter v1.14 には、次の変更が含まれます。

- **CapacityBuffers API のサポート**: alpha のキャパシティバッファ統合。`CapacityBuffer` はデフォルトで無効であり、対応する CRD/コントローラーの設定が必要です。予約済みの余力は空きキャパシティでも、レイテンシの保証でもありません。
- **プレビューインスタンスタイプのサポート**: 利用可能なプレビュー提供タイプを認識します。実際にプロビジョニングするには、アカウント/リージョンでのアクセスと提供状況が引き続き必要です。
- **Nitro Enclaves のサポート**: NodeClaim のリソース要求に `eks.amazonaws.com/nip-slots` が含まれると、プロバイダーは生成する launch template の `EnclaveOptions.Enabled` を設定します。対応インスタンス、AMI、device-plugin の設定が引き続き前提条件です。1.14.1 に `EC2NodeClass.spec.enclaveOptions` フィールドはありません。
- バグ修正: セカンダリ ENI のプライマリ IP の考慮、Zonal Shift キャッシュの確実な初期化、AWS SDK クライアントのタイムアウトをオペレーター設定に接続する修正など

詳細は [v1.14.0 リリースノート](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.14.0) を参照してください。

2026年7月17日には、1.3.8 および 1.11.3 など、古いブランチにもパッチが適用されました。この過去のバックポートは、その間のすべてのマイナーバージョンが引き続きサポートされることを意味しません。現在のサポートポリシーでは、LTS 1.9 は2027年2月まで、LTS 1.14 は2027年7月までとなっています。通常のマイナーバージョンは、次のマイナーバージョンがリリースされるまでのみサポートされます。古い系列が保守され続けると想定せず、サポート対象の系列を選び、その移行ガイダンスに従ってください。

AWS は2026年7月22日の発表で、Karpenter/EKS Auto Mode に EFA ネットワークインターフェイスとプレイスメントグループの設定を追加しました。AWS Karpenter 1.14.1 では、具体的なフィールドは `EC2NodeClass.spec.networkInterfaces` と `spec.placementGroupSelector` です（NodePool のフィールドではありません）。EFA 専用インターフェイスは VPC IP アドレスを消費しませんが、デバイス/カードインデックス 0 にプライマリ `interface` が引き続き必要です。名前または ID で既存のプレイスメントグループを選択してください。そのクラスター/スプレッド/パーティション戦略とサポート対象インスタンスによって、配置が制約されます。ここでの例は HPC ワークロードを設定したり検証したりするものではありません。

### 2026年8月の更新: v1.14.1 パッチリリース

v1.14 系列で最初のパッチとなる [v1.14.1](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.14.1) は、2026年8月21日に公開されました。upstream の `sigs.k8s.io/karpenter` のバージョンを更新し、v1.14.0 以降に作成された修正を cherry-pick したメンテナンスリリースです。

### 2026年10月の更新: v1.15.0 通常リリース

標準版（LTS ではない）のマイナーバージョンである [v1.15.0](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.0) は、2026年10月10日に公開されました。主な変更は次のとおりです。

- **ノード修復を任意の中断として扱う**: ノード修復が中断処理の仕組みに統合され、キャパシティに制約のある NodePool で置き換えノードを先に用意できない場合は、先に終了する修復方式になります。修復アクションとして `ec2:RebootInstances` による再起動が追加されました（AWS 機能ゲート `RebootForRepair` の背後で利用可能）。以前の修復コントローラーは `--legacy-node-repair` フラグで引き続き利用できます。
- **KubeletConfiguration で CEL をサポート**: `maxPodsExpression`、`kubeReserved`、`systemReserved` で CEL 式が利用可能になり、EC2NodeClass の KubeletConfiguration フィールドも拡張されました。
- **DRA サポートの拡大**: 優先順位付きの代替手段と、NVIDIA および EFA ドライバーの DRA サポートを追加。
- その他: `--aws-feature-gates` フラグ、Pod のトポロジースプレッドをデフォルトで考慮、プロビジョニング時のインスタンスタイプのボリューム上限の考慮、`karpenter_pods_disrupted_total` などの新しい中断メトリクス、機能ゲートで有効化される Pod 削除コスト管理コントローラー。

サポートポリシーでは、通常のマイナーバージョンは次のマイナーバージョンがリリースされるまでのみサポートされます。そのため、v1.15.0 のリリース後は、v1.14 は LTS 系列としてのみ継続します（2027年7月まで）。この章では引き続き 1.14 LTS（1.14.1）を例に使用します。Kubernetes 1.37 には Karpenter 1.15.x が必要です。Kubernetes 1.37 が必要な場合、または 1.15 に移行する場合は、まず [v1.15 互換性マトリックス](https://karpenter.sh/v1.15/upgrading/compatibility/) とアップグレードガイダンスを確認してください。詳細は [v1.15.0 リリースノート](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.0) を参照してください。

### 2026年10月の更新: v1.15.1 と LTS パッチリリース

2026年10月20日から23日にかけて、サポート対象の系列全体にパッチリリースが公開されました。[v1.15.1](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.1)（1.15 系列で最初のパッチ。互換性のあるすべてのキャパシティ予約が満杯の場合に延期するのではなく要件を緩和する修正、作成後にラベルが同期されたときのノード修復のキューイングなどを含む）、1.14 LTS 系列の [v1.14.2](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.14.2) と [v1.14.3](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.14.3)（`SpotMaxPriceTooLow` を ICE エラーとして分類する修正、回収処理中の割り込み可能なキャパシティ予約を利用不可のキャパシティとして扱う修正など）、および 1.9 LTS 系列の [v1.9.3](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.9.3) が含まれます。3 系列すべてで Go ツールチェーンが 1.26.10 に更新されました。これは、侵害された eMudhra 中間 CA 証明書を信頼しなくなる Go のパッチリリースです（CVE-2026-111943）。

### 2026年11月の更新: EKS Auto Mode と Karpenter の DRA サポート発表

2026年11月9日、AWS は EKS Auto Mode と Karpenter で、NVIDIA GPU および Elastic Fabric Adapter（EFA）ネットワークデバイス向けの Kubernetes Dynamic Resource Allocation（DRA）サポートを発表しました。ワークロードは DRA を通して必要なデバイス属性を宣言でき、GPU デバイスを Pod 間で共有できます。Karpenter はすべての Kubernetes バージョンで DRA をサポートします。EKS Auto Mode は Kubernetes 1.36 以降でサポートしますが、AWS GovCloud（米国）および中国リージョンは対象外です。詳細は[発表](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-eks-auto-mode-karpenter-dra/)を参照してください。

### 2026年11月の更新: v1.15.2 パッチリリース

2026年11月12日に公開された [v1.15.2](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.2) は、DRA のインスタンスタイプメタデータのみを更新します。alpha の `settings.awsFeatureGates.draNVIDIAGPU` または `settings.awsFeatureGates.draEFA` ゲート（あるいは `settings.enableDRA`）が有効でない限り、変更はありません。`g7` と `g7e` の NVIDIA GPU DRA メタデータが追加され、既存の GPU インスタンスタイプの GPU メモリー属性が更新されました。一方、GPU の分数割り当てに対応する `g6f` と `gr6f` タイプには NVIDIA DRA メタデータが付かなくなり、Karpenter は `gpu.nvidia.com` claim に対してこれらを選択しなくなります。EFA DRA メタデータの対象は 29 タイプから 302 タイプに増えました。新たに追加されたエントリーで設定されるのは `dra.net/pciDevice`、`dra.net/pciVendor`、`dra.net/rdma` のみです。ソースからビルドするには Go 1.26.11 以降が必要になりました。

### 2026年12月の更新: v1.15.4 と LTS パッチリリース

2026年12月7日、サポート対象の 3 系列でパッチリリースが公開されました。[v1.15.4](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.4)、1.14 LTS 系列の [v1.14.5](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.14.5)、および 1.9 LTS 系列の [v1.9.5](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.9.5) です。3 系列に共通する修正では、Karpenter コントローラーが**自身で作成した launch template からのみノードを起動する**ように制限しています。また、各系列で upstream の `sigs.k8s.io/karpenter` のバージョンも更新されています。

### 2026年12月の更新: Kueue の CapacityBuffer Admission Check

2026年12月8日、Kubernetes ブログで[Kueue が Karpenter と連携: CapacityBuffers によるキャパシティを考慮した admission](https://kubernetes.io/blog/2026/12/08/kueue-karpenter-capacitybuffers/)が公開されました。Karpenter は ProvisioningRequest を実装していないため、Kueue には Karpenter にキャパシティを要求して、その提供を待つ方法がありませんでした。Kueue v0.21 の alpha CapacityBuffer admission check は、このギャップを解消します。Kueue がワークロードの Pod 構成に一致する CapacityBuffer を作成し、Karpenter が Pod 用の余地を確保します（必要に応じてノードを追加）。バッファに空きがあると報告されてから、Kueue はワークロードを admission します。alpha の `CapacityBuffer` サポートを有効にした Karpenter v1.14 以降が必要です（7月の更新を参照。デフォルトでは無効）。admission check 自体も alpha であり、文書化された制限があります。

## NodeClass

NodeClass は Karpenter がプロビジョニングするノードの設定を定義します。AWS では EC2NodeClass CRD を使用します。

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

サブネットとセキュリティグループは selector term で選択します（複数の term は OR 条件、1 つの term 内のタグは AND 条件で評価されます）。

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

Karpenter は `amiSelectorTerms` を通じて AMI を選択します。alias はファミリー/バージョンを選択します。**`@latest` はバージョンを固定するものではなく**、解決される AMI が変わり、drift のトリガーになることがあります。`@latest` の例は学習用です。本番環境では、ロールアウト前に実在するリリース日を指定した明示的なサポート対象 AMI リリース（`al2023@vYYYYMMDD`）または承認済み AMI ID を解決し、テストしてください。Kubernetes 1.33 以降向けの AL2 EKS AMI は公開されていません。以下は代替案です。Custom AMI では、動作するブートストラップ、登録時の taint、kubelet、CNI/ランタイム、ID 設定が必要です。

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

デバイスマッピングは AMI ファミリーによって異なります。以下の AL2023 の例ではルートデバイスに /dev/xvda を使用しています。その他の AMI では実際の構成を確認してください。追加ボリュームには、明示的なファイルシステム/マウント設定またはアプリケーションのストレージ計画が必要です。カスタマーマネージド KMS キーには、適切なキー/IAM 権限も必要です。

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

以下のシェル形式の user-data スニペットは、Karpenter が生成したブートストラップ/nodeadm 設定にカスタムデータをマージする AL2023 を前提としています。汎用的な Bottlerocket/Windows のブートストラップとしては使用できません。起動のたびに制限のないパッケージ更新を実行するのではなく、AMI にパッケージを組み込み、テストしてください。CloudWatch Agent をその設定、IAM、ネットワーク経路なしにインストール/起動しても、テレメトリーが収集されることにはなりません。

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

### ノード Consolidation のプロセス

次の図は Karpenter のノード Consolidation のプロセスを示しています。この機能は、クラスターの効率を最適化し、コストを抑えるうえで重要です。

![概念的な Consolidation の流れ: ワークロードが既存または置き換え後のキャパシティに収まるかをシミュレートし、必要な置き換えノードを準備完了にしてから、対象となる古いノードを終了する前に Pod を退避して再作成する。Pod のライブマイグレーションでも、3 対 1 の結果が保証されるものでもない。](../.gitbook/assets/en-autoscaling-02-karpenter-2.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-2.html)

## 中断処理

設定した中断処理は、キャパシティが失われる前に対応を試みます。結果は通知、置き換えキャパシティ、シャットダウン期限、アプリケーションの復旧に左右されます。中断のない可用性が保証されるわけではありません。

### 統合された中断処理

クラウドによる中断処理は Consolidation/expiration とは別のものです。次のようなシグナルを対象にします。

1. **Spot 中断の警告**: 可能な場合はドレインを開始し、置き換えキャパシティを要求します。通知猶予期間は、復旧 SLA を保証するものではありません。
2. **スケジュールされたヘルス/メンテナンスイベント**: 影響を受けるインスタンスに対応します。
3. **インスタンスの停止/終了イベント**: サービスから離れるキャパシティを調整します。
4. **EC2 インスタンスステータスの障害**: 必要な EC2 API 権限を使ってヘルスを調査します。リバランス推奨はイベントとして公開されるだけであり、自動的な taint/ドレイン/終了の処理にはなりません。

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

### ドレインの設定

Karpenter は通常、グレースフルなドレイン中に eviction を使用します。Helm 設定はコントローラーを構成します。NodePool の disruption budget が制限するのは、任意の Consolidation/drift の開始であり、同時に発生するすべてのノード喪失ではありません。30% の budget は切り上げた後、削除中または NotReady のノード数を差し引きます。厳密に 30% を上限とするものではありません。Expiration、中断、修復では、強制処理の動作が異なる場合があります。`interruptionQueue` を有効にする前に、名前付き SQS キュー、EventBridge ルール/ターゲット、キューポリシー、コントローラー権限を設定してください。Helm フィールドだけでは、これらは作成されません。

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

PDB は正常なレプリカ数に応じて、任意の eviction を制限します。レプリカを作成したり、アプリケーションの可用性を保証したりするものではありません。以下の `minAvailable: 2` の場合、eviction が許可されるには、一致する正常な Pod が十分に必要です。インスタンス喪失や強制終了の期限によって、引き続き中断される可能性があります。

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

Karpenter は、さまざまな Kubernetes およびクラウドサービスと統合できます。

### Kubernetes との統合

#### 1. Pod トポロジースプレッド制約

Karpenter はノードのプロビジョニング時に Pod トポロジースプレッド制約を考慮します。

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

#### 2. Pod Affinity/Anti-Affinity

Karpenter は Pod Affinity および Anti-Affinity のルールを考慮します。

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

#### 3. Taint と Toleration

GPU の例には、互換性のある高速化 AMI、NVIDIA ドライバー、GPU taint を tolerate して nvidia.com/gpu をアドバタイズする device-plugin DaemonSet が必要です。BusyBox Pod は GPU を予約する方法を示すだけで、CUDA を実行またはベンチマークするものではありません。実際の GPU アプリケーションイメージは別途検証してください。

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

Karpenter はコスト最適化のために EC2 Spot インスタンスをサポートします。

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

#### 2. EC2 Instance Profile

`role` と `instanceProfile` は相互に排他的です。`role` を使う場合、Karpenter は Instance Profile を管理するため、対応する IAM API 権限と接続性が必要です。クラスターから IAM エンドポイントへの経路がない場合は、事前にプロビジョニングした `instanceProfile` を使用してください。IAM には PrivateLink エンドポイントがありません。コントローラーには引き続きノードロールへの PassRole が必要です。また、EKS ノードアクセスは EC2 認証情報の所持とは別のものです。

Karpenter は EC2 Instance Profile を使って、ノードに IAM 権限を付与します。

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

#### 3. Launch Template の置き換え（EC2NodeClass）

Karpenter v1 はユーザー指定の EC2 launch template を受け付けません（従来の `launchTemplate` フィールドは削除されました）。Karpenter は EC2NodeClass から自ら launch template を生成して管理します。そのため、launch template に記述していた設定は EC2NodeClass に直接記述します。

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

Karpenter の AWS プロバイダーは、ID、ネットワーク、ノードアクセス、ブートストラップが設定されていれば、EKS 管理のコンピュートと並行して EC2 キャパシティをプロビジョニングできます。

![Amazon EKS クラスター内の Karpenter コントローラーが IAM ロールを引き受けて EC2 API を直接呼び出し、Auto Scaling Group と Managed Node Group を経由せずに EC2 インスタンスを作成するアーキテクチャ図。](../.gitbook/assets/en-autoscaling-02-karpenter-3.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-3.html)

### EKS クラスターの準備

すべての例示名を一貫して置き換えてください。ワーカーに適したサブネット/セキュリティグループのみを選択してください。すべてのコントロールプレーン用サブネットにタグ付けする方法は、安全なリソース検出策ではありません。ノードの起動を許可する前に、サブネットのルート、セキュリティルール、CNI の IP キャパシティ、必要なプライベートエンドポイントを確認してください。

#### 1. クラスタータグの設定

インフラ設定で、承認済みのワーカー用サブネットとセキュリティグループのみにタグを付けてください。これらのリソースを選択するのは VPC のタグではありません。検出用の値は例（ここでは `my-cluster`）と一致している必要があります。タグが付いているだけでは、プライベートルーティング、適切なセキュリティルール、十分な空きアドレスがあるとは限りません。NodePool を適用する前に、実際のリソースとルートを調べてください。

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

以前の不完全な手書きの全許可ポリシーではなく、以下のバージョン固有のコントローラーポリシーとインフラストラクチャの参照情報を使用してください。コントローラーの認証情報（ここでは IRSA）は、ノードの認証情報、VPC CNI、ワークロードの ID とは別です。コントローラーの信頼ポリシーは、クラスターの OIDC プロバイダー、`system:serviceaccount:karpenter:karpenter`、および `aud: sts.amazonaws.com` に一致させてください。このバージョンと選択した機能に必要なアクション/リソース/条件のみを許可してください。ノードロールには EKS への参加が許可されている必要があります。API ベースの認証が有効な場合、通常は `EC2_LINUX` の access entry を使用します。以下の確認コマンドでは IAM ロールも access entry も作成されません。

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

Karpenter は EKS Managed Node Group と共存できます。次の NodePool は別個の EC2 ノードをプロビジョニングします。Managed Node Group を管理するものではありません。コントローラーは信頼性の高いブートストラップ用キャパシティ上で稼働させてください（デフォルトの Chart は Karpenter ノードを対象から除外し、異なるホスト上で 2 つのレプリカを要求します）。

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

Fargate は Kubernetes の topologySpreadConstraints を実装しておらず、Kubernetes の Affinity/Anti-Affinity ルールも適用されません。デフォルト Chart の EC2 配置制約によって Fargate の AZ 分離が保証されると想定せず、プロファイル/サブネットの配置を別途設計して検証してください。

選択範囲を絞った Fargate profile でコントローラー Pod を実行しつつ、Karpenter に EC2 ワーカーをプロビジョニングさせることができます。Karpenter は Fargate キャパシティを作成したり、その profile を管理したりしません。`default`/`kube-system` 全体ではなく、namespace `karpenter` とコントローラーのラベルを選択する profile を準備してください。JSON の selector の形式は `[{"namespace":"karpenter","labels":{"app.kubernetes.io/name":"karpenter"}}]` です。profile には独自の Pod 実行ロール/プライベートサブネットが必要です。また、コントローラーの AWS 権限には引き続き IRSA が必要です（EKS Pod Identity は Fargate ではサポートされません）。以下のコマンドは既存の profile を調べるだけです。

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

Karpenter は、有効化された EKS ARC zonal-shift リソースと統合できます。手動の zonal shift または設定済みの autoshift が有効になると、Karpenter はシフト対象の AZ での新たなキャパシティ確保を避けます。これは、すべての AZ 障害を個別に検出する機能ではなく、その AZ にワークロードを固定する Pod/PV 要件を上書きするものでもありません。

シフトが有効な間は、シフト対象 AZ における任意の disruption が停止されます。また、Pod をその AZ に移動することに依存する、正常なゾーンでの disruption も防止されます。すべての正常な AZ で、あらゆる任意の disruption が無条件に停止するわけではありません。EKS/ARC の前提条件、`eks:DescribeCluster`/ARC 権限、`settings.enableZonalShift: true`（環境変数の設定オプション `ENABLE_ZONAL_SHIFT`）を設定してください。autoshift には、独自の opt-in/実施設定も必要です。カスタム ARC CRD は不要です。シフトが終了すると、処理は再開されます。

### EKS のコスト最適化

Karpenter を使って EKS クラスターのコストを最適化できます。

![Node Group のスケーリングと、Karpenter による動的なキャパシティ選択、Consolidation、Spot の各オプションの概念的な比較。スケーリング速度またはコスト削減について、測定結果や普遍的な優位性が示されているわけではない。](../.gitbook/assets/en-autoscaling-02-karpenter-4.png)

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

#### 3. ノード Consolidation の有効化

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

![Karpenter のベストプラクティスをパフォーマンス最適化、コスト最適化、可用性向上、セキュリティ強化のカテゴリ別にまとめた、4 つの並列リスト。](../.gitbook/assets/en-autoscaling-02-karpenter-5.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-autoscaling-02-karpenter-5.html)

### パフォーマンスの最適化

1. **適切なインスタンスタイプの選択**: ワークロードに適したインスタンスタイプを選択します。
2. **多様なインスタンスタイプを許可**: 可用性とコストの最適化のため、さまざまなインスタンスタイプを許可します。
3. **適切な TTL の設定**: ワークロードのパターンに合った TTL を設定します。
4. **ノード Consolidation の有効化**: リソース使用率を最適化するため、ノード Consolidation を有効にします。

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

1. **Spot インスタンスの活用**: コスト削減のために Spot インスタンスを使用します。
2. **適切なインスタンスサイズの選択**: ワークロードに適したインスタンスサイズを選択します。
3. **空のノードの削除を検討**: 対象となるワーカー NodePool はゼロ台まで減らせます。コントローラー/ブートストラップ用コンピュートや、クラスター内の無関係なコストは残ります。
4. **ノード更新の計画**: Expiration は現在の制約に従って対象キャパシティをローテーションします。新しいインスタンスタイプを自動選択したり、固定された AMI にパッチを適用したりはしません。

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

1. **複数の Availability Zone を使用**: 複数の Availability Zone にノードをデプロイします。
2. **On-demand と Spot インスタンスを組み合わせる**: 可用性とコストのバランスを取ります。
3. **適切な PDB を設定**: 実際の正常なレプリカ数の範囲内で任意の eviction を保護するとともに、冗長性と復旧の設計も行います。
4. **中断処理を設定してテスト**: 中断のないサービスを想定せずに、通知経路、シャットダウン期限、置き換えキャパシティを検証します。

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

**解決策**:
- Karpenter のログを確認する
- IAM 権限を確認する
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

**解決策**:
- TTL の設定を確認する
- ノード Consolidation の設定を確認する
- Pod のドレイン状態を確認する

```bash
# Check node status
kubectl describe node <name>

# Check node labels
kubectl get node <name> --show-labels

# Check Karpenter logs
kubectl logs -n karpenter -l app.kubernetes.io/name=karpenter -c controller --since=30m
```

#### 3. インスタンスタイプの選択に関する問題

**症状**: 想定外のインスタンスタイプがプロビジョニングされる

**解決策**:
- NodePool の requirements を確認する
- Pod のリソース要求を確認する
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

Karpenter は、ワークロードとインフラストラクチャの制約に応じてノードのプロビジョニングとライフサイクルを自動化します。キャパシティ管理を改善できますが、可用性、パフォーマンス、コストの結果は、ワークロードに応じた検証が必要です。

このドキュメントでは、Karpenter の基本概念、インストール方法、NodePool と EC2NodeClass の設定、中断処理、各種の統合、Amazon EKS との統合、ベストプラクティス、トラブルシューティングについて説明しました。

Karpenter を使用することで、クラスター管理を簡素化し、リソース使用率を最適化して、コストを削減できます。特に Amazon EKS のようなクラウド管理型 Kubernetes 環境では、Karpenter のメリットを最大限に活用できます。

### 次のステップ

- Karpenter を使ったコスト最適化戦略を実装する
- さまざまな種類のワークロード向けに NodePool を設定する
- ハイブリッドクラスターアーキテクチャを設計する
- Karpenter を他の Kubernetes ツールと統合する
- 高度なノードライフサイクル管理戦略を策定する

## 参考資料

- [Karpenter 公式ドキュメント](https://karpenter.sh/)
- [Karpenter AWS プロバイダーリポジトリ](https://github.com/aws/karpenter-provider-aws)
- [Amazon EKS Workshop - Karpenter](https://www.eksworkshop.com/docs/autoscaling/compute/karpenter/)
- [AWS ブログ - Karpenter](https://aws.amazon.com/blogs/aws/introducing-karpenter-an-open-source-high-performance-kubernetes-cluster-autoscaler/)
- [Karpenter のベストプラクティス](https://aws.github.io/aws-eks-best-practices/karpenter/)
- [Karpenter GitHub リリース](https://github.com/aws/karpenter-provider-aws/releases)
- [AWS What's New - Karpenter ARC Zonal Shift サポート](https://aws.amazon.com/about-aws/whats-new/2026/05/karpenter-arc-zonal-shift/)
- [AWS What's New - Amazon EKS Managed Node Group のウォームプールサポート](https://aws.amazon.com/about-aws/whats-new/2026/04/amazon-eks-managed-node-groups-ec2-warm-pools/)

## クイズ

この章で学んだ内容を確認するには、[トピック別クイズ](../quizzes/autoscaling/06-karpenter-quiz.md)に挑戦してください。

この改訂版で確認した一次資料: [互換性](https://karpenter.sh/v1.14/upgrading/compatibility/)、[NodePool](https://karpenter.sh/v1.14/concepts/nodepools/)、[EC2NodeClass](https://karpenter.sh/v1.14/concepts/nodeclasses/)、[Disruption](https://karpenter.sh/v1.14/concepts/disruption/)、[サポートポリシー](https://github.com/aws/karpenter-provider-aws/blob/main/SUPPORT.md)、[固定バージョンの Helm values](https://github.com/aws/karpenter-provider-aws/blob/v1.14.1/charts/karpenter/values.yaml)、[Readiness taint](https://github.com/kubernetes-sigs/karpenter/commit/05431485c90c76a3a662b678a46c1a8da330038d)、[固定バージョンの DRA オプション](https://github.com/kubernetes-sigs/karpenter/blob/6e7eab7a0f48/pkg/operator/options/options.go)、[EKS ノードの IAM](https://docs.aws.amazon.com/eks/latest/userguide/create-node-role.html)、[Fargate profile](https://docs.aws.amazon.com/eks/latest/userguide/fargate-profile.html)。
