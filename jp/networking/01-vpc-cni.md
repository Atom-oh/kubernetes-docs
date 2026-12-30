# Amazon VPC CNI

> **レビューの基準**: VPC CNI / Helm chart 1.23.2、ネットワークポリシーエージェント 1.4.3。
> **最終レビュー日**: 2026年10月16日（バージョンの基準）。
> **最終更新日**: 2026年12月15日。
>
> **現在の EKS アドオン一覧**: AWS は Kubernetes 1.31～1.37 向けに `v1.23.1-eksbuild.1` を掲載しています。
>
> **バージョン固定の例**: 以下の設定例では upstream/Helm 1.23.2 を使用します。upstream、Helm、EKS の `eksbuild` バージョンはそれぞれ別の識別子です。実際のクラスターのバージョンとリージョンで利用可能か確認してください。

## 目次

- [VPC CNI の概要](#vpc-cni-overview)
- [ネットワークモデル](#networking-model)
- [インストールと設定](#installation-and-configuration)
- [IP アドレス管理](#ip-address-management)
- [ネットワークポリシーのサポート](#network-policy-support)
- [高度な機能](#advanced-features)
- [トラブルシューティング](#troubleshooting)
- [ベストプラクティス](#best-practices)

## VPC CNI の概要

Amazon VPC CNI は、標準的な EKS EC2 ノード上で VPC ネイティブな Pod ネットワークを提供します。このガイドにある `aws-node` DaemonSet のコマンドは、そのインストールを対象としています。Auto Mode では、管理対象のネットワークコンポーネントがノードサービスとして実行されます。Fargate と Windows では、管理方法が異なります。EC2/Linux 向けの手順を別のコンピューティングモードに適用する前に、[概要](README.md)を確認してください。

Pod は、オーバーレイのカプセル化を必要とせずに、VPC 内でルーティング可能なアドレスを使用します。ただし、接続性とパフォーマンスは、ルーティング、セキュリティグループ、ネットワークポリシー、ENI/IP の上限、アプリケーションの動作によって引き続き左右されます。EKS がサポートする Pod/Service のアドレス方式は **IPv4 または IPv6** で、クラスター作成時に選択します。デュアルスタックの Pod や Service はサポートされません。デュアルスタック VPC や、IPv6 Pod の IPv4 エグレス用ヘルパーは、それとは別の概念です。

### アーキテクチャ

| コンポーネント | 役割 |
|---|---|
| コンテナランタイム / CNI バイナリ | ランタイムが Pod サンドボックス用に CNI を呼び出し、AWS プラグインがアドレスを要求してネットワーク名前空間を設定します。 |
| IPAMD | Linux EC2 ノード上でアドレスプールを維持し、必要な通常の ENI/IP を管理します。 |
| EKS ネットワークポリシーコントローラー / ノードエージェント | 管理対象コントローラーがポリシーエンドポイントを解決し、有効化されている場合は `aws-eks-nodeagent` が eBPF を使用してサポート対象のポリシーを適用します。 |
| VPC リソースコントローラー | ブランチ/トランクインターフェイスや Windows のアドレス割り当てなどの機能を、それぞれの前提条件に従って管理します。 |

以前の図では、CNI バイナリを kubelet が直接呼び出すように示していました。現在の Kubernetes では、CNI 管理をコンテナランタイムに委任しています。

### IP 割り当てモード

| プロパティ | セカンダリ IPv4 アドレス | プレフィックス委任 |
|---|---|---|
| 割り当て | ENI 上の個別のセカンダリアドレス | 16 個のアドレスを含む IPv4 `/28` プレフィックス。IPv6 では `/80` プレフィックスを使用 |
| 容量 | インターフェイス/アドレススロットと kubelet の設定による制約 | スロットあたりのアドレス数が多いものの、サポート対象ハードウェア、空きプレフィックス、kubelet/リソースの上限に依存 |
| 割り当て上のトレードオフ | アドレスを細かく割り当てる | ブロック単位で一括割り当てするため、ウォームターゲットによって未使用アドレスが予約される場合がある |
| 選択の目安 | 互換性と測定した需要に応じて選択 | Nitro のサポート、サブネットの断片化、ワークロードの入れ替わり、機能の組み合わせを確認 |

プレフィックス委任は大規模クラスターに常に必要なわけではなく、アドレスが枯渇したサブネットのアドレス空間を生み出すものでもありません。

## ネットワークモデル

### ENI アーキテクチャ

通常のセカンダリ IPv4 モードでは、各 ENI にプライマリアドレスがあり、CNI が利用できる追加アドレスも割り当てられます。プライマリ ENI は、ノードのプライマリアドレスも運びます。追加の ENI によって、Pod 用のセカンダリアドレスをさらに提供できます。カスタムネットワーキングでは、Pod アドレスを提供するインターフェイス/サブネットが変わります。プレフィックスモードとブランチ ENI モードでは、割り当てルールが異なります。

```text
Linux EC2 node (ordinary secondary-IPv4 illustration)
├── Primary ENI: node primary IP + secondary IPs for Pods
├── Additional ENI: its primary IP + secondary IPs for Pods
└── Additional ENI: its primary IP + secondary IPs for Pods
```

### インスタンスタイプごとの ENI/IP 上限

| インスタンスタイプ | 最大 ENI 数 | ENI あたりの IPv4 スロット数 | 従来のセカンダリ IP 起動時の maxPods |
|---|---|---|---|
| t3.medium | 3 | 6 | 17 |
| t3.large | 3 | 12 | 35 |
| m5.large | 3 | 10 | 29 |
| m5.xlarge | 4 | 15 | 58 |
| m5.2xlarge | 4 | 15 | 58 |
| c5.4xlarge | 8 | 30 | 234 |
| m5.8xlarge | 8 | 30 | 234 |

従来の計算式は **`ENIs × (IPv4 slots per ENI − 1) + 2`** です。`+2` は、この起動時の計算におけるホストネットワークのシステム Pod 2 つを考慮しています。m5.large の場合は `3 × 9 + 2 = 29` です。これは、現在のすべてのデプロイでホストネットワークの Pod が常にちょうど 2 つあるという意味ではありません。

これらは従来の起動時の値であり、現在もどこでも使える Pod 密度の推奨値ではありません。プレフィックス委任、カスタムネットワーキング、ブランチインターフェイス、複数のネットワークカード、CPU/メモリ、kubelet の `maxPods` はすべて関係します。EKS マネージドノードグループでは、vCPU が 30 未満のインスタンスの `maxPods` は 110、その他のインスタンスでは 250 が上限です。実際のノードの割り当て可能な容量を確認してください。

### プレフィックス委任

Linux IPv4 プレフィックスモードを使う EKS マネージドアドオンの設定断片は次のとおりです。

```json
{
  "env": {
    "ENABLE_PREFIX_DELEGATION": "true",
    "WARM_PREFIX_TARGET": "1"
  }
}
```

以下の管理手順を使い、意図したアドオン設定にこの内容をマージしてください。Helm 管理のインストールでは、同等の `env` マッピングを Helm values に指定します。`kubectl set env` による直接の編集は、選択した管理ツールによって元に戻される場合があります。

IPv4 の割り当てには、単に `AvailableIpAddressCount` が正の値であるだけではなく、適切な連続した `/28` ブロックが必要です。サブネットの予約/断片化と、サポート対象の Nitro インスタンスを確認してください。プレフィックスを有効にしても、既存のすべての kubelet の Pod 上限やブランチ ENI の Pod 上限が自動的に引き上げられるわけではありません。

## インストールと設定

### 管理主体と互換性の確認

設定済みの AWS CLI 認証情報と、対象クラスター用の Kubernetes コンテキストを使用してください。まず読み取り操作から始めます。

```bash
EKS_REGION=ap-northeast-2
CLUSTER_NAME=my-cluster
KUBERNETES_MINOR="$(aws eks describe-cluster --region "$EKS_REGION" \
  --name "$CLUSTER_NAME" --query cluster.version --output text)"
aws eks describe-addon-versions --region "$EKS_REGION" \
  --addon-name vpc-cni --kubernetes-version "$KUBERNETES_MINOR"
aws eks describe-addon --region "$EKS_REGION" \
  --cluster-name "$CLUSTER_NAME" --addon-name vpc-cni
kubectl -n kube-system get daemonset aws-node -o yaml
```

`describe-addon` が EKS の `ResourceNotFoundException` を返しても、CNI がインストールされていないとは限りません。自己管理されている可能性があります。管理主体を**1 つ**選ぶ前に、既存の DaemonSet、ServiceAccount、Helm リリース、設定、IAM モデルを確認してください。Auto Mode のネットワーキングは、この手順ではインストールしません。

### 既存の EKS マネージドアドオン

既存の設定をエクスポートし、互換性のあるビルドのスキーマを確認します。

```bash
umask 077
aws eks describe-addon --region "$EKS_REGION" \
  --cluster-name "$CLUSTER_NAME" --addon-name vpc-cni > vpc-cni-before.json
jq -r '.addon.configurationValues // "{}"' vpc-cni-before.json > vpc-cni-config.json
: "${VPC_CNI_ADDON_VERSION:?Select a compatible EKS add-on build from the metadata}"
aws eks describe-addon-configuration --region "$EKS_REGION" \
  --addon-name vpc-cni --addon-version "$VPC_CNI_ADDON_VERSION"
```

必要な中間アップグレードバージョンとリリース変更点を確認してください。意図した既存の設定を保持し、選択した変更だけを反映するように `vpc-cni-config.json` を編集します。部分的なペイロードや競合フラグを指定すれば、すべての設定が自動的に保持されるとは限りません。CNI の IAM 権限と、設定済みの IRSA/Pod Identity ロールを確認してください。IPv6 には対応する権限が必要です。

すでにマネージドアドオンを使用している場合、確認済みの更新には次のコマンドを使用できます。

```bash
set -eu
VPC_CNI_UPDATE_ID="$(aws eks update-addon --region "$EKS_REGION" \
  --cluster-name "$CLUSTER_NAME" --addon-name vpc-cni \
  --addon-version "$VPC_CNI_ADDON_VERSION" \
  --configuration-values file://vpc-cni-config.json --resolve-conflicts PRESERVE \
  --query update.id --output text)"
aws eks describe-update --region "$EKS_REGION" --name "$CLUSTER_NAME" \
  --addon-name vpc-cni --update-id "$VPC_CNI_UPDATE_ID"
```

`PRESERVE` は明示的な競合処理の選択肢です。更新後の環境変数、イメージ、動作を確認してください。取得した更新 ID のステータスが `Successful` になるまで再確認します。`Failed` または `Cancelled` の場合は、先にエラーを調べてください。その後に限り、更新後のアドオンと DaemonSet を確認します。

```bash
aws eks describe-addon --region "$EKS_REGION" \
  --cluster-name "$CLUSTER_NAME" --addon-name vpc-cni
kubectl -n kube-system rollout status daemonset/aws-node --timeout=10m
```

API リクエストが受け付けられたことや、更新前の DaemonSet が Ready だったことだけでは、この更新とネットワーク検証が完了したとは判断できません。

インストール/管理主体の準備後、マネージドアドオンが存在しない場合は、別途作成操作を行います。

```bash
aws eks create-addon --region "$EKS_REGION" \
  --cluster-name "$CLUSTER_NAME" --addon-name vpc-cni \
  --addon-version "$VPC_CNI_ADDON_VERSION" \
  --configuration-values file://vpc-cni-config.json
```

個々の機能を有効にするために `create-addon` を繰り返し実行しないでください。また、移行計画なしに、既存のカスタマイズ済みインストールへ `OVERWRITE` を強制しないでください。

### Helm 管理のインストール

チャート全体のバージョンを固定してください。これにより、一致する init コンポーネントとポリシーエージェントのコンポーネントも選択されます。イメージタグを 2 つだけ上書きしても、チャートの残りは更新されません。

```bash
helm repo add eks https://aws.github.io/eks-charts
helm repo update eks
helm show values eks/aws-vpc-cni --version 1.23.2 > chart-defaults.yaml
helm template aws-vpc-cni eks/aws-vpc-cni --namespace kube-system \
  --version 1.23.2 -f helm-values.yaml > rendered-cni.yaml
```

実際の IP ファミリー、CNI の ServiceAccount/IAM、選択した機能に合わせて `helm-values.yaml` を準備してください。このガイドの Linux の基本例では IPv4 を使用します。適用前にレンダリングされたリソースを確認してください。

```bash
helm upgrade --install aws-vpc-cni eks/aws-vpc-cni --namespace kube-system \
  --version 1.23.2 -f helm-values.yaml --wait --timeout 10m
```

これらのコマンドは、クリーンなインストールまたは Helm 管理のインストールを前提としています。既存の EKS 管理またはブートストラップ管理のリソースには、計画的な管理主体の移行が必要です。EKS パーティション/レジストリへのアクセスとイメージの取得に必要な前提条件も、環境に合致している必要があります。

### 重要な設定値

| 設定 | 意味 | 基準値/デフォルトの違い |
|---|---|---|
| `WARM_IP_TARGET` | 通常の Pod に新しいアドレスを割り当てるために確保する空きアドレス数 | デフォルトでは未設定。厳密な最大値ではない |
| `MINIMUM_IP_TARGET` | 割り当て済みアドレスの総数に対する下限 | デフォルトでは未設定。使う場合は正のウォーム IP ターゲットと組み合わせる |
| `WARM_ENI_TARGET` | 確保しておくウォーム ENI 容量 | リリース時のデフォルトは 1。IP ターゲットを指定するとそちらが優先される |
| `WARM_PREFIX_TARGET` | 確保しておく空き IPv4 プレフィックス数 | リリース済みのチャート/マニフェストでは 1。単体の DaemonSet ドキュメントでは未設定 |
| `ENABLE_PREFIX_DELEGATION` | プレフィックス割り当てを選択 | Linux チャートのデフォルトは `"false"` |
| `AWS_VPC_K8S_CNI_CUSTOM_NETWORK_CFG` | カスタムネットワーキングの動作を選択 | デフォルトは `"false"` |
| `ENI_CONFIG_LABEL_DEF` | ENIConfig を選択するノードラベルのキー | DaemonSet のデフォルトは `k8s.amazonaws.com/eniConfig`。ゾーンベースの例では上書き |
| `ENABLE_POD_ENI` | EC2 Pod-ENI 統合を有効化 | デフォルトは `"false"`。SGPP のほかの前提条件も引き続き適用される |
| `POD_SECURITY_GROUP_ENFORCING_MODE` | SGPP のルーティング/SNAT/セキュリティグループの動作 | デフォルトは `strict` |
| `NETWORK_POLICY_ENFORCING_MODE` | 新しい Pod のルールを設定している間のネットワークポリシーの動作 | デフォルトは `standard` |

2 つの強制モード設定は、異なるシステムを制御します。EKS の設定ペイロードでは、環境変数の値は文字列です。

### カスタムネットワーキング（ENIConfig）

対象 VPC/AZ に実際の Pod サブネットとセキュリティグループを作成し、その ID を参照してください。

```yaml
apiVersion: crd.k8s.amazonaws.com/v1alpha1
kind: ENIConfig
metadata:
  name: ap-northeast-2a
spec:
  subnet: subnet-0123456789abcdef0
  securityGroups:
  - sg-0123456789abcdef0
---
apiVersion: crd.k8s.amazonaws.com/v1alpha1
kind: ENIConfig
metadata:
  name: ap-northeast-2b
spec:
  subnet: subnet-0abcdef0123456789
  securityGroups:
  - sg-0123456789abcdef0
```

カスタムネットワーキングを有効にして、ノードの実際のゾーンラベルを使用します。

```json
{
  "env": {
    "AWS_VPC_K8S_CNI_CUSTOM_NETWORK_CFG": "true",
    "ENI_CONFIG_LABEL_DEF": "topology.kubernetes.io/zone"
  }
}
```

ENIConfig ノードアノテーションを明示的に設定すると、ラベルより優先されます。ENIConfig オブジェクトを作成しただけでは、カスタムネットワーキングは有効になりません。ルーティング、DNS/セキュリティルール、アドレス容量、ワークロード/ノードの移行を計画してください。新しい CIDR や ENIConfig が存在するだけで、既存の Pod が新しいサブネットに移動することはありません。

## IP アドレス管理

### ウォームプールの調整

測定した Pod の需要と入れ替わり、利用可能なアドレス空間、EC2 API の上限をもとに調整してください。以下は代替となる設定例であり、クラスターの規模だけに基づく推奨値ではありません。

```json
{
  "env": {
    "WARM_IP_TARGET": "2",
    "MINIMUM_IP_TARGET": "4"
  }
}
```

```json
{
  "env": {
    "WARM_IP_TARGET": "5",
    "MINIMUM_IP_TARGET": "10"
  }
}
```

`MINIMUM_IP_TARGET` は割り当て総数の下限であり、`WARM_IP_TARGET` は空きアドレス数の目標です。これらは ENI/プレフィックスのウォームターゲット方式より優先されます。プレフィックス委任を使う場合も、割り当てはプレフィックス単位で行われます。ウォーム容量を増やすと割り当て待ちを減らせる場合がありますが、アドレスを消費し、過度に積極的な変更は API 呼び出しを増やすことがあります。

### セカンダリ CIDR の追加

既存の関連付け、接続されたネットワークとの重複、VPC CIDR の制限、サブネット/ルーティングの要件をまず確認してください。

```bash
VPC_ID=vpc-0123456789abcdef0
aws ec2 describe-vpcs --region "$EKS_REGION" --vpc-ids "$VPC_ID" \
  --query 'Vpcs[0].CidrBlockAssociationSet'
```

以下は説明用の ID とアドレス空間を使用しています。確認済みの VPC 計画の一部としてのみ実行してください。

```bash
aws ec2 associate-vpc-cidr-block --region "$EKS_REGION" \
  --vpc-id "$VPC_ID" --cidr-block 100.64.0.0/16
aws ec2 describe-vpcs --region "$EKS_REGION" --vpc-ids "$VPC_ID" \
  --query 'Vpcs[0].CidrBlockAssociationSet'
```

その中にサブネットを作成する前に、新しい CIDR の関連付けが、関連付け処理中ではなく **associated** になっていることを確認してください。

```bash
aws ec2 create-subnet --region "$EKS_REGION" --vpc-id "$VPC_ID" \
  --cidr-block 100.64.0.0/19 --availability-zone ap-northeast-2a
```

サブネットには、意図したルートテーブル、セキュリティルール、CNI の選択も必要です。計画した移行が完了するまでは、既存 Pod は現在のネットワーク設定を維持します。RFC 6598 の `100.64.0.0/10` は共有アドレス空間であり、グローバルに一意なプライベート容量ではありません。接続されているすべての環境との重複を確認してください。

### IPv6 クラスター設定

VPC と EKS 全体で IPv6 がどのように機能するかについては、[AWS IPv6 と VPC 接続性 第 4 部](09-aws-ipv6-vpc-part4.md)を参照してください。

IP ファミリーはクラスター作成時に選択し、後から変更することはできません。公式の `eksctl` インターフェイスでは `--ip-family` フラグではなく、**設定ファイル**を使用します。スキーマの例を以下に示します。

```yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: ipv6-example
  region: ap-northeast-2
  version: '1.35'
kubernetesNetworkConfig:
  ipFamily: IPv6
iam:
  withOIDC: true
addons:
- name: vpc-cni
- name: coredns
- name: kube-proxy
managedNodeGroups:
- name: linux-nitro
  amiFamily: AmazonLinux2023
  instanceType: m5.large
  desiredCapacity: 2
  privateNetworking: true
```

作成前に、例のバージョン/リージョンを置き換え、サポート対象のノードイメージを選択し、VPC エンドポイント/アクセスと IAM の設定を確認してください。ここで省略されているアドオンのバージョンは、サポート対象の EKS/eksctl の経路を通じて解決されます。管理されたデプロイに必要な互換性のあるビルドを確認し、バージョンを固定してください。`iam.withOIDC` とマネージドアドオン/ノードグループは、ドキュメントに記載された eksctl の IPv6 前提条件に基づいています。

```bash
eksctl create cluster --config-file ipv6-cluster.yaml
```

この検証ではクラスターを作成していません。ローカル CLI のヘルプ/スキーマ確認には eksctl 0.229.0 を使用しました。これはネットワーク、IAM、またはリージョンで利用可能なビルドを実環境で検証したものではありません。

IPv6 には、サポート対象の Linux Nitro/Fargate 経路とプレフィックス割り当てが必要です。Windows はサポートされません。IPv6 Pod はエグレス専用の IPv4 ヘルパーインターフェイスを持つ場合があります。ポリシーエージェントのドキュメントでは、プライマリインターフェイス上の IPv6 ポリシーは、そのヘルパーの IPv4 トラフィックを保護しないとされています。その経路をなくす必要がある設計では、IPv6 ポリシーだけで遮断できると思い込まず、`ENABLE_V4_EGRESS`、依存関係、Pod のロールアウトを確認してください。

## ネットワークポリシーのサポート

### ネイティブな適用

標準的なネイティブ eBPF ポリシーのサポートは、VPC CNI 1.14 で導入されました。現在の EKS ドキュメントでは、標準の `NetworkPolicy` と Admin `ClusterNetworkPolicy` の両方について、VPC CNI 1.21.0 以降が掲載されています（[EKS ネットワークポリシーの要件](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)）。レビュー対象の 1.23 基準も、引き続きクラスターとプラットフォームに適合させる必要があります。

```json
{
  "enableNetworkPolicy": "true"
}
```

`"enableNetworkPolicy": "true"` は、文字列値として記述する設定です。サポート対象の EC2 Linux ノードではこの実装を利用できますが、Fargate と Windows ではこの適用方式は使われません。Auto Mode には独自の管理実装があります。EKS の `ClusterNetworkPolicy` による Admin/Baseline 制御と、Auto Mode の DNS `ApplicationNetworkPolicy` は拡張機能であり、標準の `NetworkPolicy` と同じものではありません。

標準モードでは、ポリシールールの解決中、新しい Pod は最初はトラフィックを許可します。起動時の動作をより厳格にする場合は、明示的に選択できます。

```json
{
  "enableNetworkPolicy": "true",
  "env": {
    "NETWORK_POLICY_ENFORCING_MODE": "strict"
  }
}
```

Strict モードでは、ワークロードの起動前に DNS やその他の必須トラフィックを正しく許可するポリシーが必要です。SGPP の別設定である `POD_SECURITY_GROUP_ENFORCING_MODE` は変更しません。

### NetworkPolicy の例

前提条件: `app` 名前空間にコントローラー管理のフロントエンド/バックエンドのワークロードがあり、バックエンド Pod が TCP 8080 で待ち受けていること。AWS は現在、確実に適用するうえで `metadata.ownerReferences` が重要であり、Service とコンテナのポート番号が一致していること（名前付きポートの場合はポート名も一致していること）を要件としています。

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-backend
  namespace: app
spec:
  podSelector:
    matchLabels:
      app: backend
  policyTypes:
  - Ingress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: frontend
    ports:
    - protocol: TCP
      port: 8080
```

送信元 Pod のセレクターは同じ名前空間に限定されます。このルールは、選択されたバックエンドの受信トラフィックを隔離し、条件に一致するフロントエンドのトラフィックからポート 8080 への通信を許可します。バックエンドの送信トラフィックを拒否するものではなく、アプリケーションのユーザーを認証するものでもありません。他の該当ポリシーと Admin 層の動作も考慮してください。単独で起動した診断用 Pod に頼るのではなく、Deployment/Job が管理する Pod で許可される通信と拒否される通信の両方を検証してください。

### 検証と診断

```bash
kubectl -n kube-system logs -l k8s-app=aws-node -c aws-eks-nodeagent --tail=200
kubectl get networkpolicy -A
kubectl get policyendpoints.networking.k8s.aws -A
```

これらは**ノードエージェント**のログです。ポリシーコントローラーは EKS の管理するコントロールプレーンで実行されます。PolicyEndpoint オブジェクトは生成される状態であり、安易に編集/削除する対象ではありません。

インストール済みのポリシー CLI を使って、認可された Linux ノード上で実行します。

```bash
sudo /opt/cni/bin/aws-eks-na-cli ebpf progs
sudo /opt/cni/bin/aws-eks-na-cli ebpf maps
```

ツール名は `ebpf-sdk list-maps` ではなく `aws-eks-na-cli` です。影響を受けているノードを調べ、プロセスログと、設定されたポリシーイベントログおよび CloudWatch への配信を区別してください。外部へのログ配信を有効にするには、適切な IAM/設定も必要です。

## 高度な機能

### Pod 用セキュリティグループ

選択するセキュリティグループは事前に存在し、適切な DNS、API、アプリケーション、応答経路のルールが設定されている必要があります。

```yaml
apiVersion: vpcresources.k8s.aws/v1beta1
kind: SecurityGroupPolicy
metadata:
  name: my-security-group-policy
  namespace: app
spec:
  podSelector:
    matchLabels:
      app: database
  securityGroups:
    groupIds:
    - sg-0123456789abcdef0
    - sg-0abcdef0123456789
```

標準的な SGPP 動作を選択する **EC2** 設定の例を示します。

```json
{
  "env": {
    "ENABLE_POD_ENI": "true",
    "POD_SECURITY_GROUP_ENFORCING_MODE": "standard"
  }
}
```

これだけでは SGPP のインストールは完了しません。サポート対象のトランキングインスタンスタイプ、クラスターのロールに付与された VPC リソースコントローラーの権限、CNI の権限、サブネット容量、該当する EKS の前提条件を確認してください。T 系インスタンスは Nitro ベースというだけではトランキングをサポートしません。選択した Pod を新規作成または再作成すると、意図した設定が適用されます。

マネージドリソースコントローラーは**追加のトランク ENI**をアタッチし、ブランチ ENI をこれに関連付けます。トランクはノードのプライマリ `eth0` ENI ではありません。選択された Pod はセキュリティグループが設定されたブランチインターフェイスを使用します。プレフィックス委任によってブランチ Pod の上限が増えることはありません。Fargate のセキュリティグループには、別のマネージド経路が使われます。

| モード / 機能 | 確認すべき影響 |
|---|---|
| SGPP `strict` | ブランチのセキュリティグループの動作と、Pod の送信元 NAT が行われないこと。NodeLocal DNSCache、および `externalTrafficPolicy: Local` を使用するインスタンスターゲットの LoadBalancer/NodePort には、ドキュメントに記載された制限がある |
| SGPP `standard` | ドキュメントに記載されたポリシー/DNS の組み合わせ経路をサポートする。デフォルトの外部 SNAT 動作では、VPC 外へのトラフィックはノードのプライマリアドレス/セキュリティグループを使用する |
| カスタムネットワーキングと SGPP の併用 | Pod のセキュリティグループが ENIConfig のセキュリティグループより優先される |
| IPv6 | EC2 CNI 1.16 以降を含め、バージョン/プラットフォームの条件を満たせば EKS サービスガイドでサポートされる。古い README の機能表にある「No」は、この詳細な説明より優先されない |
| Windows / Auto Mode | この SGPP の仕組みはサポートされない。Auto Mode には別のノードクラスネットワーク制御がある |

モードの変更は新たに起動する Pod に反映されるため、再作成を計画してトラフィック経路を検証してください。SNAT 後も、すべてのパケットに同じセキュリティグループが適用されると思い込まないでください。

### 複数インターフェイスと Multus

VPC CNI 1.20 以降では、複数のネットワークカードを持つ適切なインスタンスに対して、ネイティブなマルチ NIC をサポートしています。`ENABLE_MULTI_NIC` と Pod NIC の設定は Multus とは別のもので、その利点を得るにはアプリケーションが追加インターフェイスを使用する必要があります。

Multus はメタプラグインです。AWS がサポートする Multus の構成では、VPC CNI を**プライマリ委任先**として使用します。高位のインターフェイスに VPC CNI を使うことはサポートされていません。追加インターフェイスには、それぞれ互換性のあるプラグイン、アドレス割り当て、ライフサイクル管理が必要です。

| 追加インターフェイスの要件 | 重要な理由 |
|---|---|
| 専用で識別可能なインターフェイス | 固定指定した `eth1` が IPAMD 管理下のインターフェイスを指す場合がある |
| 追加 ENI 上の `node.k8s.amazonaws.com/no_manage=true` | VPC CNI が Multus のインターフェイスを管理するのを防ぐ |
| AWS が割り当てたルーティング可能なアドレスと、適切なサブネット/SG/ルート | 任意に割り当てた `192.168.1.0/24` が EC2 ENI で自動的に有効になるわけではない |
| IPAM の連携 | 共有の `host-local` 範囲を使うと、異なるノード間でアドレスが重複する場合がある |
| インターフェイスごとのポリシー検証 | 追加インターフェイスと IPv4 ヘルパー経路が、すべてプライマリインターフェイス用ポリシーの対象になるわけではない |

NetworkAttachmentDefinition の `spec.config` には、サポート対象のバージョン、プラグイン、実際の親インターフェイス、IPAM 設定を含む、選択した CNI JSON が記述されます。以前の汎用的な `ipvlan`/`eth1`/`host-local` マニフェストには上記の前提条件が欠けていたため、これらの実装要件に置き換えています。このガイドは、Multus/IPAM ソリューションがデプロイ済みだと主張するものではありません。

### Windows

Windows では VPC リソースコントローラーの IPAM 経路を使用します。クラスターのロール権限、Windows ノードロールの認証/アクセスエントリ（該当する場合は `EC2_WINDOWS`）、CoreDNS 向けの Linux/Fargate 容量を準備してください。Windows Fargate、Auto Mode、Hybrid Nodes、IPv6、カスタムネットワーキング、SGPP、ネイティブ VPC-CNI ネットワークポリシーには、ドキュメントに記載された制限があります。

コントローラーが生成する ConfigMap には、次の Windows IPAM エントリが必要です。これは必要なデータを示すものであり、管理主体が所有する ConfigMap を上書きする指示ではありません。

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: amazon-vpc-cni
  namespace: kube-system
data:
  enable-windows-ipam: 'true'
```

**Helm 管理**のインストールでは、Windows のプレフィックスターゲットに Linux とは異なるキーを使います。

```yaml
enableWindowsIpam: 'true'
enableWindowsPrefixDelegation: 'true'
warmWindowsPrefixTarget: 1
warmWindowsIPTarget: 0
minimumWindowsIPTarget: 0
```

対応するビルドのスキーマ、フィールドの所有者、生成される ConfigMap を確認してください。Helm の値が EKS アドオンの設定プロパティとしてそのまま使えるとは限りません。Windows チャートのフラグは `enable-windows-ipam` と `enable-windows-prefix-delegation` に対応します。ここで示すウォームターゲットのフィールドも Windows 専用です。

前提条件と AMI/バージョンを確認した後、次のコマンドでノードグループを作成できます。

```bash
eksctl create nodegroup --region "$EKS_REGION" --cluster "$CLUSTER_NAME" \
  --name windows-example --managed --node-type m5.large --nodes 2 \
  --node-ami-family WindowsServer2022FullContainer
```

Windows のセカンダリ IP モードでは通常、Linux の複数 ENI 用の計算式ではなく、1 つの ENI とそのアドレススロット上限を使います。プレフィックス委任と実際の kubelet 上限は、別途サイジングする必要があります。

## トラブルシューティング

### IP の割り当てとスケジューリング

Pod のイベントを確認し、スケジューリングの失敗とサンドボックス/CNI の割り当て失敗を切り分けます。

```bash
kubectl -n kube-system logs -l k8s-app=aws-node -c aws-node --tail=300
kubectl get nodes -o json | jq '.items[] | {name: .metadata.name, allocatablePods: .status.allocatable.pods}'
SUBNET_ID=subnet-0123456789abcdef0
aws ec2 describe-subnets --region "$EKS_REGION" --subnet-ids "$SUBNET_ID" \
  --query 'Subnets[].{SubnetId:SubnetId,AvailableIPs:AvailableIpAddressCount}'
```

`allocatablePods` は kubelet のスケジューリング容量であり、現在の IP 使用量ではありません。サブネットの利用可能アドレス数から、連続した `/28` が利用できるかどうかは分かりません。対策を選ぶ前に、IPAMD のログ、割り当てモード、ウォームターゲット、ENI 上限、API エラー、影響を受けているノードを確認してください。

### ENI 数

```bash
INSTANCE_ID=i-0123456789abcdef0
aws ec2 describe-instances --region "$EKS_REGION" --instance-ids "$INSTANCE_ID" \
  --query 'Reservations[].Instances[].{InstanceId:InstanceId,AttachedENIs:length(NetworkInterfaces)}'
aws ec2 describe-instance-types --region "$EKS_REGION" --instance-types m5.large \
  --query 'InstanceTypes[].NetworkInfo.{MaxENI:MaximumNetworkInterfaces,IPv4PerENI:Ipv4AddressesPerInterface}'
```

元の射影は、インターフェイスそのものではなく、インターフェイスの入れ子リストをカウントしていました。修正版のクエリは、インスタンスごとの数を報告します。複数のカード、管理対象外のインターフェイス/トランクインターフェイス、インスタンス固有の上限については、引き続き解釈が必要です。

### 内部情報の取得とメトリクス

影響を受けているノードの実際の `aws-node` Pod を選択し、このポートフォワードのセッションを開いたままにします。

```bash
kubectl -n kube-system get pods -l k8s-app=aws-node -o wide
AWS_NODE_POD=aws-node-example
kubectl -n kube-system port-forward "pod/$AWS_NODE_POD" 61678:61678 61679:61679
```

別のローカルターミナルから実行します。

```bash
curl --fail http://127.0.0.1:61679/v1/enis
curl --fail http://127.0.0.1:61678/metrics
```

IPAMD の内部情報取得用エンドポイントは、デフォルトでループバックのポート **61679** を使用します。Prometheus のメトリクスは **61678** を使用します。`/v1/enis` はメトリクスのエンドポイントではありません。これらのコマンドは Kubernetes のポートフォワード経由でローカルの curl を使うため、CNI イメージ内に curl バイナリは必要ありません。

### クラスターを変更する前にエラーを分類する

| 観察された内容 | 対処前に調査すること |
|---|---|
| `InsufficientFreeAddressesInSubnet` | 実際の空きアドレス、ウォーム割り当て、選択したサブネット、計画中の容量拡張 |
| `InsufficientCidrBlocks` | 連続したプレフィックスの利用可否/断片化とサブネットの予約 |
| ENI/SG の上限エラー | 該当するクォータ、インスタンス/インターフェイスタイプ、使用中のオブジェクト。関係のないセキュリティグループは削除しない |
| ENI 作成の失敗 | 詳細な AWS エラー、CNI の認証情報ロール、権限/条件、クォータ、API 接続 |
| Pod の IP を待機中 | IPAMD の状態、コントローラー/API の遅延、スロットリング、サンドボックスのイベント、アドレスの準備状況 |

IPAMD の再起動、インスタンスの拡大、ノードロール権限の追加は、あらゆる問題に有効な解決策ではありません。まず根拠となる情報を収集し、実際に失敗した操作を所有するコンポーネントに対して、確認済みの変更を適用してください。

### 2026年12月の更新: VPC Flow Logs の Pod ID と AWS ネットワークパスの健全性

**VPC Flow Logs の EKS メタデータ。** [2026年11月19日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-vpc-flow-logs-amazon-eks-metadata/)によると、フローログレコードに、あるアドレスを使用していた Pod の情報を記録できるようになりました。これにより、この章で扱うウォームプールとプレフィックス再利用の問題に対処できます。調査時には、同じ IP を別の Pod がすでに使用している可能性があります。このフィールドは、Amazon VPC CNI を使用する EC2 インスタンス上の Pod（EKS Auto Mode、マネージドノードグループ、自己管理ノード）について、EKS が利用可能なすべてのリージョンで利用できます。料金は通常のフローログ配信と保存に対するもののみです。[フローログレコード](https://docs.aws.amazon.com/vpc/latest/userguide/flow-log-records.html)によると、これらはバージョン 12 のカスタム形式フィールドです。

| フィールド | 内容 |
|---|---|
| `eks-cluster-arn`、`eks-pod-name`、`eks-pod-uid`、`eks-pod-namespace`、`eks-node-name` | クラスター、Pod の ID（同じ名前の Pod が置き換えられた場合は UID で区別）、ノード |
| `eks-label-app`、`eks-label-app-kubernetes-io-name`、`-instance`、`-managed-by`、`-version`、`-component` | よく使われる 6 つのラベルを `key=value` 形式で記録 |
| `eks-label-1` ～ `eks-label-4` | 上記 6 つと `pod-template-hash` などの Kubernetes システムラベルを除き、キーのアルファベット順で追加のラベルを記録。128 バイトを超えるキーは切り詰められる |

対象となる Pod は、エグレスでは `pkt-srcaddr`、イングレスでは `pkt-dstaddr` に記録されたアドレスを持つ Pod です。そのアドレスが Pod に属していない場合、フィールドは `-` になります。これらのフィールドを含めるには、`eks:ListClusters` を呼び出す権限が必要です。AWS はメタデータフィールドをベストエフォートの概算情報として説明しており、欠落したり不正確だったりする場合があります。そのため、上記の IPAMD とイベントの証拠と突き合わせ、置き換えるのではなく補完情報として使用してください。

```text
${version} ${interface-id} ${pkt-srcaddr} ${pkt-dstaddr} ${srcport} ${dstport} ${protocol} ${action} ${eks-pod-namespace} ${eks-pod-name} ${eks-pod-uid} ${eks-node-name}
```

SNAT によって Pod は見えなくなります。フローログのリファレンスでは、エグレス時に `pkt-srcaddr` のアドレスから Pod を特定し、そのアドレスが Pod に属していない場合は `-` を記録します。ノードが送信元 NAT によってプライマリアドレスに変換するトラフィック（デフォルトでは VPC CIDR 外の宛先。上記の SGPP の表を参照）にはノードのアドレスが記録されます。そのため、Pod が送信したトラフィックでも Pod フィールドは `-` になります。これは、ドキュメントに記載された 2 つの動作から導かれるもので、執筆時にクラスター上で観測した結果ではありません。

**CloudWatch Network Monitoring のパフォーマンスモニター。** [2026年11月18日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/cloudwatch-network-path-monitoring/)によると、パフォーマンスモニターは、選択した VPC のパスごとにレイテンシー、ネットワーク影響スコア、トラフィック量を報告します。対象となるのは、アベイラビリティーゾーン内/間、リージョン間、AWS サービスへの TCP、UDP、ICMP のパスです。エージェントは不要で、AWS がすでに収集しているテレメトリを使います。各パスはそれぞれの履歴と、同じ時刻に測定された他のパスと比較して評価されます。これは、EC2 と EKS 上のエージェントを使って影響を受けた接続を見つけるフローモニターを補完するものです。[リージョン一覧](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch-PerformanceMonitor-Regions.html)には、アジアパシフィック（ソウル）が含まれます。上記の分類手順で活用してください。2 つの Pod のアベイラビリティーゾーン間のパスで影響スコアが高い場合は AWS ネットワークに問題がある可能性があるため、AWS Support に連絡してください。パスが正常なら、IPAMD、NetworkPolicy、アプリケーションの調査に戻ります。

## ベストプラクティス

想定される Pod 数、ウォームプール、増加、障害/置き換え時の一時的な重複を踏まえて、サブネット容量を計画してください。`/19` や RFC 6598 の範囲は設計例であり、普遍的な要件ではありません。新しい CIDR の関連付け、必要なサブネット/ルートの作成、CNI/ワークロードへの移行をまとめて計画してください。

ウォームプールの方式は 1 つ選択してください。空き IP 数と IP 総数を目標値にする IPv4 プレフィックスの例を示します。

```json
{
  "env": {
    "ENABLE_PREFIX_DELEGATION": "true",
    "WARM_IP_TARGET": "5",
    "MINIMUM_IP_TARGET": "10"
  }
}
```

これらの IP ターゲットが設定されている場合、追加の `WARM_PREFIX_TARGET` を独立した有効なターゲットとして解釈しないでください。クラスターの規模だけから安全だと推測するのではなく、割り当ての失敗と実際のリソース上の制約を監視してください。

### メトリクスとアラート

リリース済みの IPAMD コードは、`awscni_total_ip_addresses`、`awscni_assigned_ip_addresses`、カウンター `awscni_no_available_ip_addresses` をエクスポートします。割り当て済み/総数のゲージは、VPC サブネット全体ではなく **IPAMD が割り当てたプール**を示します。ウォームターゲットが小さければ、割り当て済み/総数の比率が高くなることはあり得ます。クールダウン、ブランチインターフェイス、IP ファミリー、kubelet の容量も考慮する必要があります。

Prometheus Operator の CRD とセレクターは、あらかじめ設定しておく必要があります。Helm 管理の CNI では、チャートによって **IPv4 クラスターの例**のような PodMonitor を作成できます。

```yaml
podMonitor:
  create: true
  labels:
    release: prometheus
  interval: 30s
  relabelings:
  - sourceLabels:
    - __meta_kubernetes_pod_node_name
    targetLabel: node
  - targetLabel: cluster
    replacement: example-cluster
  - targetLabel: ip_family
    replacement: ipv4
  - targetLabel: job
    replacement: aws-vpc-cni
```

クラスターラベルの例を置き換え、`release` セレクターを調整し、IP ファミリーのラベルを実態どおりに設定してください。ラベルによってクラスターのファミリーが自動判定されるわけではありません。チャートは Agent の名前付き `metrics` ポートと、有効化されているポリシーエージェントの `agentmetrics` ポートをスクレイプします。EKS マネージドアドオンでは、2 つ目の CNI Helm リリースをインストールするのではなく、独立したスクレイパー/PodMonitor を設定する必要があります。

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: vpc-cni-signals
  namespace: monitoring
  labels:
    release: prometheus
spec:
  groups:
  - name: vpc-cni
    rules:
    - record: vpc_cni:allocated_ipv4_pool_utilization:ratio
      expr: (awscni_assigned_ip_addresses{job="aws-vpc-cni",ip_family="ipv4"} / awscni_total_ip_addresses{job="aws-vpc-cni",ip_family="ipv4"})
        and (awscni_total_ip_addresses{job="aws-vpc-cni",ip_family="ipv4"} > 0)
    - alert: CniHighAllocatedIPv4PoolUtilization
      expr: vpc_cni:allocated_ipv4_pool_utilization:ratio > 0.9
      for: 5m
      labels:
        severity: info
      annotations:
        summary: Most currently allocated IPAMD IPv4 addresses are assigned
        description: This is allocated-pool utilization, not subnet exhaustion. Check
          warm targets, assignment failures and available subnet space.
    - alert: CniIPAssignmentFailures
      expr: increase(awscni_no_available_ip_addresses{job="aws-vpc-cni"}[5m]) > 0
      for: 1m
      labels:
        severity: warning
      annotations:
        summary: IPAMD could not assign an available IP address
    - alert: CniMetricsScrapeFailed
      expr: up{job="aws-vpc-cni"} == 0
      for: 5m
      labels:
        severity: warning
      annotations:
        summary: A known CNI metrics endpoint cannot be scraped
```

プールの比率は IPv4 に限定されており、観測された分母が正であることが条件です。これは調整のための情報提供シグナルであり、サブネットの枯渇を証明するものではありません。割り当て失敗カウンターは、実際の割り当て失敗を示します。スクレイプの失敗は、ターゲットの消失とは異なります。期待されるノード/コンポーネントの一覧とは別に比較してください。データがないことは、値がゼロで健全であることを意味しません。実際の監視環境に合わせて、しきい値、ラベル、通知のルーティングを調整してください。

## 参考資料

- [VPC CNI 1.23.2 のドキュメント](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/README.md)
- [VPC CNI Helm values](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/charts/aws-vpc-cni/values.yaml)
- [チャートのバージョンメタデータ](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/charts/aws-vpc-cni/Chart.yaml)
- [リリース済み CNI マニフェスト](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/config/master/aws-k8s-cni.yaml)
- [IPAMD の実装](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/pkg/ipamd/ipamd.go)
- [IPAMD の内部情報取得サーバー](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/pkg/ipamd/introspect.go)
- [IPAM データストア](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/pkg/ipamd/datastore/data_store.go)
- [IPAMD メトリクスの定義](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/utils/prometheusmetrics/prometheusmetrics.go)
- [ネットワークポリシーエージェント 1.4.3](https://github.com/aws/aws-network-policy-agent/blob/v1.4.3/README.md)
- [AWS Helm チャートインデックス](https://aws.github.io/eks-charts/index.yaml)
- [EKS の Pod 用セキュリティグループ](https://docs.aws.amazon.com/eks/latest/userguide/security-groups-for-pods.html)
- [SGPP の運用上の考慮事項](https://docs.aws.amazon.com/eks/latest/best-practices/sgpp.html)
- [EKS Multus のサポート範囲](https://docs.aws.amazon.com/eks/latest/userguide/pod-multus.html)
- [EKS Windows ネットワーキング](https://docs.aws.amazon.com/eks/latest/userguide/windows-support.html)
- [EKS IPv6 サポート](https://docs.aws.amazon.com/eks/latest/userguide/cni-ipv6.html)
- [eksctl IPv6 設定](https://docs.aws.amazon.com/eks/latest/eksctl/vpc-ip-family.html)
- [CNI IAM の設定](https://docs.aws.amazon.com/eks/latest/userguide/cni-iam-role.html)
- [EKS VPC CNI の管理](https://docs.aws.amazon.com/eks/latest/userguide/managing-vpc-cni.html)
- [EKS ネットワークポリシーの条件](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)
- [EKS ネットワークポリシーの有効化](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy-configure.html)
- [プレフィックス割り当てと Pod 容量の上限](https://docs.aws.amazon.com/eks/latest/userguide/cni-increase-ip-addresses-procedure.html)
- [VPC Flow Logs: フローログレコード](https://docs.aws.amazon.com/vpc/latest/userguide/flow-log-records.html)（EKS メタデータフィールド）
- [CloudWatch Network Monitoring のパフォーマンスモニター](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch-PerformanceMonitor.html)

## クイズ

[VPC CNI クイズ](../quizzes/networking/01-vpc-cni-quiz.md)で理解度を確認してください。
