# Amazon VPC CNI

> **レビューの基準**: VPC CNI / Helm chart 1.23.2、network policy agent 1.4.3。
> **最終レビュー日**: 2026年10月16日（バージョンの基準）。
> **最終更新日**: 2026年12月15日。
>
> **現在のEKSアドオン一覧**: AWSは、Kubernetes 1.31～1.37向けに`v1.23.1-eksbuild.1`を掲載しています。
>
> **バージョン固定の例**: 以下の設定例では、upstream/Helm 1.23.2を使用します。upstream、Helm、EKSの`eksbuild`はそれぞれ別の識別子です。実際のクラスターのバージョンとリージョンで利用可能かを確認してください。

## 目次

- [VPC CNIの概要](#vpc-cni-overview)
- [ネットワークモデル](#networking-model)
- [インストールと設定](#installation-and-configuration)
- [IPアドレス管理](#ip-address-management)
- [ネットワークポリシーのサポート](#network-policy-support)
- [高度な機能](#advanced-features)
- [トラブルシューティング](#troubleshooting)
- [ベストプラクティス](#best-practices)

## VPC CNIの概要

Amazon VPC CNIは、標準的なEKS EC2ノード上でVPCネイティブなPodネットワークを提供します。このガイドの`aws-node` DaemonSetコマンドは、そのインストールを対象としています。Auto Modeでは管理対象のネットワークコンポーネントがノードサービスとして実行されます。FargateとWindowsでは、別の管理方法が使われます。EC2/Linux向けの手順をほかのコンピューティングモードに適用する前に、[概要](README.md)を参照してください。

Podは、オーバーレイのカプセル化を必要とせずに、VPCでルーティング可能なアドレスを使用します。ただし、ルーティング、セキュリティグループ、ネットワークポリシー、ENI/IPの上限、アプリケーションの動作は、引き続き接続性とパフォーマンスを左右します。EKSでサポートされるPod/Serviceのアドレス方式は、クラスター作成時に選択する**IPv4またはIPv6**です。デュアルスタックのPodやServiceはサポートされません。デュアルスタックVPCや、IPv6 Pod向けのIPv4 egressヘルパーは、これとは異なる概念です。

### アーキテクチャ

| コンポーネント | 役割 |
|---|---|
| コンテナランタイム / CNIバイナリ | ランタイムがPodサンドボックス用にCNIを呼び出し、AWSプラグインがアドレスを要求してネットワーク名前空間を設定します。 |
| IPAMD | Linux EC2ノード上でアドレスプールを維持し、必要な通常のENI/IPを管理します。 |
| EKSネットワークポリシーコントローラー / ノードエージェント | 管理対象のコントローラーがポリシーのエンドポイントを解決し、`aws-eks-nodeagent`が有効化されている場合にeBPFを使ってサポート対象のポリシーを適用します。 |
| VPCリソースコントローラー | ブランチ/トランクインターフェイスやWindowsのアドレス割り当てなどの機能を、それぞれの前提条件に従って管理します。 |

以前の図では、kubeletがCNIバイナリを直接呼び出すと示されていました。現在のKubernetesでは、CNIの管理はコンテナランタイムに委任されています。

### IP割り当てモード

| 特性 | セカンダリIPv4アドレス | プレフィックス委任 |
|---|---|---|
| 割り当て | ENI上の個別のセカンダリアドレス | 16個のアドレスを含むIPv4の`/28`プレフィックス。IPv6では`/80`プレフィックスを使用 |
| 容量 | インターフェイス/アドレスのスロット数とkubeletの設定による制約 | 1スロットあたりのアドレス数が増えますが、対応ハードウェア、空きプレフィックス、kubelet/リソースの上限に従います |
| 割り当てのトレードオフ | アドレスを細かく割り当てます | ブロック単位で割り当てます。warmターゲットにより未使用アドレスが予約される場合があります |
| 選択 | 互換性と測定済みの需要に基づいて選択します | Nitroのサポート、サブネットの断片化、ワークロードの変動、機能の組み合わせを確認してください |

プレフィックス委任は、大規模クラスターで常に必要なわけではありません。また、アドレスが枯渇したサブネットにアドレス空間を生み出すものでもありません。

## ネットワークモデル

### ENIアーキテクチャ

通常のセカンダリIPv4モードでは、各ENIはプライマリアドレスと、CNIで利用できる追加アドレスを持ちます。プライマリENIは、ノードのプライマリアドレスも運びます。追加のENIから、より多くのセカンダリPodアドレスを供給できます。カスタムネットワーキングでは、Podアドレスを供給するインターフェイス/サブネットが変わります。プレフィックスモードやブランチENIモードでは、割り当てルールが異なります。

```text
Linux EC2 node (ordinary secondary-IPv4 illustration)
├── Primary ENI: node primary IP + secondary IPs for Pods
├── Additional ENI: its primary IP + secondary IPs for Pods
└── Additional ENI: its primary IP + secondary IPs for Pods
```

### インスタンスタイプ別のENI/IP上限

| インスタンスタイプ | 最大ENI数 | ENIあたりのIPv4スロット数 | 従来のセカンダリIPによるブートストラップ時のmaxPods |
|---|---|---|---|
| t3.medium | 3 | 6 | 17 |
| t3.large | 3 | 12 | 35 |
| m5.large | 3 | 10 | 29 |
| m5.xlarge | 4 | 15 | 58 |
| m5.2xlarge | 4 | 15 | 58 |
| c5.4xlarge | 8 | 30 | 234 |
| m5.8xlarge | 8 | 30 | 234 |

**従来の計算式は`ENIs × (IPv4 slots per ENI − 1) + 2`です**。`+2`は、このブートストラップ計算でホストネットワークを使うシステムPodが2つあることを考慮しています。m5.largeの場合、`3 × 9 + 2 = 29`です。現在のすべてのデプロイメントで、ホストネットワークのPodが常にちょうど2つあるという意味ではありません。

これらは従来のブートストラップ時の値であり、現在どの環境にも当てはまるPod密度の推奨値ではありません。プレフィックス委任、カスタムネットワーキング、ブランチインターフェイス、複数のネットワークカード、CPU/メモリ、kubeletの`maxPods`はいずれも関係します。EKSマネージドノードグループでは、vCPUが30未満のインスタンスの`maxPods`は110、それ以外は250が上限です。実際のノードの割り当て可能な容量を確認してください。

### プレフィックス委任

Linux IPv4プレフィックスモード用のEKSマネージドアドオン設定の一部を次に示します。

```json
{
  "env": {
    "ENABLE_PREFIX_DELEGATION": "true",
    "WARM_PREFIX_TARGET": "1"
  }
}
```

以下の管理手順を使って、意図したアドオン設定にこの内容をマージしてください。Helm管理のインストールでは、同等の`env`マッピングをHelm valuesに記述します。`kubectl set env`による直接編集は、選択した管理ツールによって元に戻される場合があります。

IPv4の割り当てには、単に`AvailableIpAddressCount`が正の値であるだけではなく、連続した適切な`/28`ブロックが必要です。サブネットの予約/断片化と、対応するNitroインスタンスを確認してください。プレフィックスを有効にしても、既存のすべてのkubeletのPod上限や、ブランチENIのPod上限が自動的に引き上げられるわけではありません。

## インストールと設定

### 管理主体と互換性の確認

設定済みのAWS CLI認証情報と、対象クラスター用のKubernetesコンテキストを使用してください。まず読み取り操作から始めます。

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

`describe-addon`でEKSの`ResourceNotFoundException`が返されても、CNIがインストールされていないとは限りません。自己管理されている可能性があります。管理ツールを**1つ**選ぶ前に、既存のDaemonSet、ServiceAccount、Helmリリース、設定、IAMモデルを確認してください。Auto Modeのネットワーキングは、この手順ではインストールしません。

### 既存のEKSマネージドアドオン

既存の設定を書き出し、選択した互換ビルドのSchemaを確認してください。

```bash
umask 077
aws eks describe-addon --region "$EKS_REGION" \
  --cluster-name "$CLUSTER_NAME" --addon-name vpc-cni > vpc-cni-before.json
jq -r '.addon.configurationValues // "{}"' vpc-cni-before.json > vpc-cni-config.json
: "${VPC_CNI_ADDON_VERSION:?Select a compatible EKS add-on build from the metadata}"
aws eks describe-addon-configuration --region "$EKS_REGION" \
  --addon-name vpc-cni --addon-version "$VPC_CNI_ADDON_VERSION"
```

必要な中間アップグレードバージョンとリリース変更を確認してください。意図した既存設定を維持し、選択した変更のみを取り込むように`vpc-cni-config.json`を編集します。不完全なペイロードや競合フラグによって、すべての設定が自動的に維持されるとは限りません。CNIのIAM権限と、設定済みのIRSA/Pod Identityロールを確認してください。IPv6には、対応する権限が必要です。

すでにマネージドアドオンとして管理されている場合、レビュー済みの更新には次のコマンドを使用できます。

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

`PRESERVE`は競合処理の明示的な選択肢です。適用後の環境変数、イメージ、動作を確認してください。取得した更新IDの状態が`Successful`になるまで再確認します。`Failed`または`Cancelled`の場合は、先にエラーを調べてください。その後でのみ、更新後のアドオンとDaemonSetを確認します。

```bash
aws eks describe-addon --region "$EKS_REGION" \
  --cluster-name "$CLUSTER_NAME" --addon-name vpc-cni
kubectl -n kube-system rollout status daemonset/aws-node --timeout=10m
```

APIリクエストが受理されたことや、以前のDaemonSetがReadyだったことだけでは、この更新とネットワークの検証が完了したとは言えません。

インストール/管理主体の準備後にマネージドアドオンが存在しない場合、作成操作は別途行います。

```bash
aws eks create-addon --region "$EKS_REGION" \
  --cluster-name "$CLUSTER_NAME" --addon-name vpc-cni \
  --addon-version "$VPC_CNI_ADDON_VERSION" \
  --configuration-values file://vpc-cni-config.json
```

個別の機能を有効にするために`create-addon`を繰り返し実行しないでください。また、移行計画なしに、既存のカスタマイズ済みインストールに対して`OVERWRITE`を強制しないでください。

### Helm管理のインストール

チャート全体のバージョンを固定してください。これにより、一致するinitコンポーネントとpolicy agentも選択されます。イメージタグを2つだけ上書きしても、チャートの残りの部分は更新されません。

```bash
helm repo add eks https://aws.github.io/eks-charts
helm repo update eks
helm show values eks/aws-vpc-cni --version 1.23.2 > chart-defaults.yaml
helm template aws-vpc-cni eks/aws-vpc-cni --namespace kube-system \
  --version 1.23.2 -f helm-values.yaml > rendered-cni.yaml
```

このガイドの基本的なLinuxの例はIPv4を使用します。実際のIPファミリー、CNI ServiceAccount/IAM、選択した機能に合わせて`helm-values.yaml`を準備してください。適用前に、レンダリングされたリソースを確認します。

```bash
helm upgrade --install aws-vpc-cni eks/aws-vpc-cni --namespace kube-system \
  --version 1.23.2 -f helm-values.yaml --wait --timeout 10m
```

これらのコマンドは、リソースがない環境、またはHelm管理の環境を想定しています。既存のEKS管理またはブートストラップ管理のリソースには、計画的な管理主体の移行が必要です。EKSパーティション/レジストリへのアクセスとイメージ取得の前提条件も、環境に適合させる必要があります。

### 重要な設定値

| 設定 | 意味 | 基準値/デフォルト値の違い |
|---|---|---|
| `WARM_IP_TARGET` | 通常の新しいPod割り当て向けに維持する空きアドレス数 | デフォルトでは未設定。厳密な上限ではありません |
| `MINIMUM_IP_TARGET` | 割り当て済みアドレス総数の下限 | デフォルトでは未設定。使用する場合は正のwarm-IPターゲットと組み合わせます |
| `WARM_ENI_TARGET` | warm状態に保つENI容量の目標 | リリース時のデフォルトは1。IPターゲットが優先されます |
| `WARM_PREFIX_TARGET` | 空きIPv4プレフィックス数の目標 | リリース済みのチャート/マニフェストでは1。単独のデーモンのドキュメントでは未設定です |
| `ENABLE_PREFIX_DELEGATION` | プレフィックス割り当てを選択 | Linuxチャートのデフォルトは`"false"` |
| `AWS_VPC_K8S_CNI_CUSTOM_NETWORK_CFG` | カスタムネットワーキングの動作を選択 | デフォルトは`"false"` |
| `ENI_CONFIG_LABEL_DEF` | ENIConfigを選択するノードラベルキー | デーモンのデフォルトは`k8s.amazonaws.com/eniConfig`。ゾーン単位の例では別のキーを指定します |
| `ENABLE_POD_ENI` | EC2 Pod-ENI統合を有効化 | デフォルトは`"false"`。ほかのSGPPの前提条件も引き続き必要です |
| `POD_SECURITY_GROUP_ENFORCING_MODE` | SGPPのルーティング/SNAT/セキュリティグループの動作 | デフォルトは`strict` |
| `NETWORK_POLICY_ENFORCING_MODE` | 新しいPodのルール設定中のネットワークポリシーの動作 | デフォルトは`standard` |

2つのenforcing-mode設定は、別々のシステムを制御します。EKS設定ペイロードの環境変数値は文字列です。

### カスタムネットワーキング（ENIConfig）

実際に使用するVPC/AZ内にPod用サブネットとセキュリティグループを作成し、それらのIDを指定します。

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

カスタムネットワーキングを有効にし、ノードの実際のゾーンラベルを使用します。

```json
{
  "env": {
    "AWS_VPC_K8S_CNI_CUSTOM_NETWORK_CFG": "true",
    "ENI_CONFIG_LABEL_DEF": "topology.kubernetes.io/zone"
  }
}
```

明示的なENIConfigノードアノテーションはラベルより優先されます。ENIConfigオブジェクトを作成しただけでは、カスタムネットワーキングは有効になりません。ルーティング、DNS/セキュリティルール、アドレス容量、ワークロード/ノードの移行を計画してください。新しいCIDRやENIConfigが存在するだけでは、既存のPodは新しいサブネットに移動しません。

## IPアドレス管理

### warmプールの調整

測定したPodの需要と変動、利用可能なアドレス空間、EC2 APIの上限に基づいてください。以下は代替となる目標値の例であり、クラスターのサイズだけに基づく推奨値ではありません。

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

`MINIMUM_IP_TARGET`は割り当て総数の下限であり、`WARM_IP_TARGET`は空きアドレスの目標数です。これらはENI/プレフィックスのwarmターゲット方式より優先されます。プレフィックス委任を使う場合も、割り当てはプレフィックス単位で行われます。warm容量を増やすと割り当て待ちを減らせますが、アドレスを消費します。また、大幅な変更はAPI呼び出しを増やす場合があります。

### セカンダリCIDRの追加

まず、既存の関連付け、接続ネットワークとの重複、VPC CIDRの制約、サブネット/ルーティングの要件を確認します。

```bash
VPC_ID=vpc-0123456789abcdef0
aws ec2 describe-vpcs --region "$EKS_REGION" --vpc-ids "$VPC_ID" \
  --query 'Vpcs[0].CidrBlockAssociationSet'
```

以下では説明用のIDとアドレス空間を使用しています。レビュー済みのVPC計画の一部としてのみ実行してください。

```bash
aws ec2 associate-vpc-cidr-block --region "$EKS_REGION" \
  --vpc-id "$VPC_ID" --cidr-block 100.64.0.0/16
aws ec2 describe-vpcs --region "$EKS_REGION" --vpc-ids "$VPC_ID" \
  --query 'Vpcs[0].CidrBlockAssociationSet'
```

その中にサブネットを作成する前に、新しいCIDRの関連付けが「関連付け中」ではなく**関連付け済み**であることを確認してください。

```bash
aws ec2 create-subnet --region "$EKS_REGION" --vpc-id "$VPC_ID" \
  --cidr-block 100.64.0.0/19 --availability-zone ap-northeast-2a
```

サブネットには、意図したルートテーブル、セキュリティルール、CNIによる選択も必要です。計画された移行が行われるまでは、既存のPodは現在のネットワークを使用し続けます。RFC 6598の`100.64.0.0/10`は共有アドレス空間であり、グローバルに一意なプライベート容量ではありません。接続されているすべての環境との重複を確認してください。

### IPv6クラスターの設定

IPファミリーはクラスター作成時に選択し、作成後に変更することはできません。公式の`eksctl`インターフェイスでは、`--ip-family`フラグではなく**設定ファイル**を使用します。Schemaの例を次に示します。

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

例のバージョン/リージョンを置き換え、サポートされているノードイメージを選択し、作成前にVPCエンドポイント/アクセスとIAMの設定を確認してください。ここで省略したアドオンバージョンは、サポートされているEKS/eksctlの経路を通じて解決されます。管理されたデプロイメントでは、必要な互換ビルドを調査して固定してください。`iam.withOIDC`、マネージドアドオン、ノードグループは、ドキュメントに記載されたeksctlのIPv6前提条件を反映しています。

```bash
eksctl create cluster --config-file ipv6-cluster.yaml
```

この監査ではクラスターを作成していません。ローカルCLIのヘルプ/Schema確認にはeksctl 0.229.0を使用しました。これは、ネットワーク、IAM、リージョンで利用可能なビルドを実環境で検証したものではありません。

IPv6には、サポートされているLinux Nitro/Fargateの経路とプレフィックス割り当てが必要です。Windowsはサポート対象外です。IPv6 Podには、egress専用のIPv4ヘルパーインターフェイスが存在する場合があります。policy agentのドキュメントによると、プライマリインターフェイス上のIPv6ポリシーでは、そのヘルパーのIPv4トラフィックは保護されません。その経路を削除する必要がある設計の場合は、IPv6ポリシーだけで遮断できると考えず、`ENABLE_V4_EGRESS`、依存関係、Podのロールアウトを確認してください。

## ネットワークポリシーのサポート

### ネイティブな適用

標準のネイティブeBPFポリシーのサポートは、VPC CNI 1.14で導入されました。現在のEKSドキュメントでは、標準の`NetworkPolicy`とAdminの`ClusterNetworkPolicy`の両方について、VPC CNI 1.21.0以降が記載されています（[EKSのネットワークポリシー要件](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)）。レビュー対象の1.23の基準バージョンについても、クラスターとプラットフォームに適合していることを確認する必要があります。

```json
{
  "enableNetworkPolicy": "true"
}
```

`"enableNetworkPolicy": "true"`が、ドキュメントに記載された文字列値の設定です。対応するEC2 Linuxノードでは、この実装を使用できます。FargateとWindowsでは、この適用方法は使われません。Auto Modeには独自のマネージド実装があります。EKSの`ClusterNetworkPolicy` Admin/Baseline制御とAuto ModeのDNS `ApplicationNetworkPolicy`は拡張機能であり、標準の`NetworkPolicy`と同じものではありません。

標準モードでは、ポリシールールの解決中、新しいPodは最初にトラフィックを許可します。起動時の動作をより厳格にするには、意図的に次の設定を選択できます。

```json
{
  "enableNetworkPolicy": "true",
  "env": {
    "NETWORK_POLICY_ENFORCING_MODE": "strict"
  }
}
```

Strictモードでは、ワークロードの起動前に、DNSやその他の必要なトラフィックに対するポリシーが正しく設定されている必要があります。この設定は、SGPPの別設定である`POD_SECURITY_GROUP_ENFORCING_MODE`には影響しません。

### NetworkPolicyの例

前提条件: `app`名前空間に、コントローラー管理のfrontend/backendワークロードが存在し、backend PodがTCP 8080でリッスンしていること。AWSの現行ドキュメントでは、確実にポリシーを適用するうえで`metadata.ownerReferences`が重要とされ、Serviceポートとコンテナポートの番号が一致していること（名前付きポートの場合は名前も一致していること）が求められます。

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

送信元Podのセレクターは、同じ名前空間内に限定されます。このルールは選択したbackendのIngressを分離し、一致するfrontendからの8080番ポートへのトラフィックを許可します。backendからのegressを拒否するものでも、アプリケーションユーザーを認証するものでもありません。ほかに一致するポリシーやAdmin階層の動作も考慮してください。単独の診断Podに頼らず、Deployment/Jobが管理するPodを使って、許可される通信と拒否される通信の両方を検証してください。

### 検証と診断

```bash
kubectl -n kube-system logs -l k8s-app=aws-node -c aws-eks-nodeagent --tail=200
kubectl get networkpolicy -A
kubectl get policyendpoints.networking.k8s.aws -A
```

これらは**ノードエージェント**のログです。ポリシーコントローラーはEKS管理のコントロールプレーンで実行されます。PolicyEndpointオブジェクトは生成された状態であり、気軽に編集/削除する対象ではありません。

インストール済みのポリシーCLIを使って、認証されたLinuxノード上で次を実行します。

```bash
sudo /opt/cni/bin/aws-eks-na-cli ebpf progs
sudo /opt/cni/bin/aws-eks-na-cli ebpf maps
```

ツール名は`aws-eks-na-cli`であり、`ebpf-sdk list-maps`ではありません。対象ノードを調べ、プロセスログと設定済みのポリシーイベントログ、およびCloudWatchへの配信を区別してください。外部へのログ配信を有効にするには、適切なIAM/設定も必要です。

## 高度な機能

### Pod向けセキュリティグループ

選択するセキュリティグループは、適切なDNS、API、アプリケーション、戻り経路のルールを設定した状態で、あらかじめ存在している必要があります。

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

標準的なSGPPの動作を選択する**EC2**設定の例を次に示します。

```json
{
  "env": {
    "ENABLE_POD_ENI": "true",
    "POD_SECURITY_GROUP_ENFORCING_MODE": "standard"
  }
}
```

これはSGPPのインストール全体を示すものではありません。対応するトランキング用インスタンスタイプ、クラスターのロールに必要なVPCリソースコントローラー権限、CNI権限、サブネット容量、関連するEKSの前提条件を確認してください。Tファミリーのインスタンスは、Nitroベースであるというだけではトランキングに対応しません。新規作成/再作成された選択対象のPodに、意図した設定が適用されます。

管理対象のリソースコントローラーは、**追加のトランクENI**をアタッチし、ブランチENIをそのENIに関連付けます。トランクはノードのプライマリ`eth0` ENIではありません。選択されたPodは、セキュリティグループが設定されたブランチインターフェイスを使用します。プレフィックス委任によってブランチPodの上限が増えることはありません。Fargateのセキュリティグループには、別のマネージド経路が使われます。

| モード / 機能 | 確認すべき影響 |
|---|---|
| SGPP `strict` | ブランチのセキュリティグループの動作と、Podの送信元NATが行われないこと。NodeLocal DNSCacheや、`externalTrafficPolicy: Local`を使うインスタンスタイプ対象のLoadBalancer/NodePortには、ドキュメントに記載された制約があります |
| SGPP `standard` | ドキュメントに記載されたポリシー/DNSの組み合わせ経路をサポートします。デフォルトの外部SNAT動作では、VPC外へのトラフィックはノードのプライマリアドレス/セキュリティグループを使用します |
| カスタムネットワーキングとSGPPの併用 | PodのセキュリティグループがENIConfigのセキュリティグループより優先されます |
| IPv6 | EC2 CNI 1.16以降を含め、バージョン/プラットフォームの条件を満たす場合はEKSサービスガイドでサポートされています。古いREADMEの機能表にある「No」という項目を、より詳細な説明より優先してはいけません |
| Windows / Auto Mode | このSGPPの仕組みはサポートされません。Auto Modeではノードクラスのネットワーク制御が別途用意されています |

モードの変更は新たに起動するPodに影響します。再作成を計画し、トラフィック経路を確認してください。SNAT後のすべてのパケットに同じセキュリティグループが適用されるとは限りません。

### 複数のインターフェイスとMultus

VPC CNI 1.20以降では、複数のネットワークカードを持つ適切なインスタンスで、ネイティブなマルチNICをサポートします。`ENABLE_MULTI_NIC`とPodのNIC設定はMultusとは別のものであり、そのメリットを得るにはアプリケーションが追加インターフェイスを使用する必要があります。

Multusはメタプラグインです。AWSがサポートするMultusの構成では、VPC CNIを**プライマリデリゲート**として使います。高次インターフェイスにVPC CNIを使う構成はサポートされません。追加インターフェイスには、それぞれ互換性のあるプラグイン、アドレス割り当て、ライフサイクル管理が必要です。

| 追加インターフェイスの要件 | 重要な理由 |
|---|---|
| 専用の識別済みインターフェイス | `eth1`をハードコードすると、IPAMDが管理するインターフェイスを指す可能性があります |
| 追加ENIの`node.k8s.amazonaws.com/no_manage=true` | VPC CNIがMultusのインターフェイスを管理するのを防ぎます |
| AWSによって割り当てられたルーティング可能なアドレスと、正しいサブネット/SG/ルート | 任意の`192.168.1.0/24`の割り当てがEC2 ENIで自動的に有効になるわけではありません |
| 協調されたIPAM | 共有の`host-local`レンジは、異なるノード上で重複アドレスを割り当てる可能性があります |
| インターフェイスごとのポリシーテスト | 追加インターフェイスとIPv4ヘルパー経路が、すべてのプライマリインターフェイスのポリシーで自動的に保護されるわけではありません |

NetworkAttachmentDefinitionの`spec.config`には、対応バージョン、プラグイン、実際の親インターフェイス、IPAM設定を含め、選択したCNI JSONを記述します。以前の汎用的な`ipvlan`/`eth1`/`host-local`マニフェストでは、上記の前提条件が欠けていたため、これらの実装要件に置き換えました。このガイドは、Multus/IPAMソリューションがデプロイ済みであるとは主張しません。

### Windows

Windowsでは、VPCリソースコントローラーのIPAM経路を使用します。クラスターのロール権限、Windowsノードロールの認証/アクセスエントリ（該当する場合は`EC2_WINDOWS`）、CoreDNS用のLinux/Fargate容量を準備してください。Windows Fargate、Auto Mode、Hybrid Nodes、IPv6、カスタムネットワーキング、SGPP、ネイティブVPC-CNIネットワークポリシーには、ドキュメントに記載された制約があります。

コントローラーが生成するConfigMapには、次のWindows IPAM設定が必要です。これは必要なデータを示すものであり、管理ツールが所有するConfigMapを上書きする指示ではありません。

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: amazon-vpc-cni
  namespace: kube-system
data:
  enable-windows-ipam: 'true'
```

**Helm管理**のインストールでは、WindowsのプレフィックスターゲットにLinuxとは異なるキーを使います。

```yaml
enableWindowsIpam: 'true'
enableWindowsPrefixDelegation: 'true'
warmWindowsPrefixTarget: 1
warmWindowsIPTarget: 0
minimumWindowsIPTarget: 0
```

対応するビルドのSchema、フィールドの所有者、生成されるConfigMapを確認してください。Helmの値がEKSアドオン設定プロパティとして変更なしで受け入れられるとは限りません。Windowsチャートのフラグは`enable-windows-ipam`と`enable-windows-prefix-delegation`に対応します。warm-targetフィールドも、ここではWindows専用です。

これらの前提条件とAMI/バージョンを確認した後、次のコマンドでノードグループを作成できます。

```bash
eksctl create nodegroup --region "$EKS_REGION" --cluster "$CLUSTER_NAME" \
  --name windows-example --managed --node-type m5.large --nodes 2 \
  --node-ami-family WindowsServer2022FullContainer
```

WindowsのセカンダリIPモードでは通常、LinuxのマルチENI計算式ではなく、ENIを1つ使用し、そのアドレススロット数の上限に従います。プレフィックス委任と実際のkubeletの上限については、別途サイジングが必要です。

## トラブルシューティング

### IPの割り当てとスケジューリング

Podのイベントを確認して、スケジューリングの失敗とサンドボックス/CNIの割り当て失敗を区別します。

```bash
kubectl -n kube-system logs -l k8s-app=aws-node -c aws-node --tail=300
kubectl get nodes -o json | jq '.items[] | {name: .metadata.name, allocatablePods: .status.allocatable.pods}'
SUBNET_ID=subnet-0123456789abcdef0
aws ec2 describe-subnets --region "$EKS_REGION" --subnet-ids "$SUBNET_ID" \
  --query 'Subnets[].{SubnetId:SubnetId,AvailableIPs:AvailableIpAddressCount}'
```

`allocatablePods`はkubeletのスケジューリング容量であり、現在のIP使用量ではありません。サブネットの利用可能アドレス数からは、連続した`/28`が利用できるかどうかは分かりません。対応策を選ぶ前に、IPAMDログ、割り当てモード、warmターゲット、ENI上限、APIエラー、影響を受けるノードを確認してください。

### ENI数

```bash
INSTANCE_ID=i-0123456789abcdef0
aws ec2 describe-instances --region "$EKS_REGION" --instance-ids "$INSTANCE_ID" \
  --query 'Reservations[].Instances[].{InstanceId:InstanceId,AttachedENIs:length(NetworkInterfaces)}'
aws ec2 describe-instance-types --region "$EKS_REGION" --instance-types m5.large \
  --query 'InstanceTypes[].NetworkInfo.{MaxENI:MaximumNetworkInterfaces,IPv4PerENI:Ipv4AddressesPerInterface}'
```

元のクエリでは、インターフェイス自体ではなく、インターフェイスのネストされたリストを数えていました。修正後のクエリは、インスタンスごとの数を返します。複数のカード、管理対象外のインターフェイス/トランクインターフェイス、インスタンス固有の上限については、引き続き解釈が必要です。

### 内部情報とメトリクス

影響を受けているノードの実際の`aws-node` Podを選び、ポートフォワーディングのセッションを開いたままにします。

```bash
kubectl -n kube-system get pods -l k8s-app=aws-node -o wide
AWS_NODE_POD=aws-node-example
kubectl -n kube-system port-forward "pod/$AWS_NODE_POD" 61678:61678 61679:61679
```

別のローカルターミナルから次を実行します。

```bash
curl --fail http://127.0.0.1:61679/v1/enis
curl --fail http://127.0.0.1:61678/metrics
```

IPAMDの内部情報取得は、デフォルトでループバックポート**61679**を使用します。Prometheusメトリクスは**61678**を使用します。`/v1/enis`はメトリクスエンドポイントではありません。これらのコマンドはKubernetesのポートフォワーディング経由でローカルのcurlを使うため、CNIイメージ内にcurlバイナリは不要です。

### クラスターを変更する前にエラーを分類する

| 確認された状態 | 対応前に調べること |
|---|---|
| `InsufficientFreeAddressesInSubnet` | 実際の空きアドレス、warm割り当て、選択したサブネット、計画中の容量拡張 |
| `InsufficientCidrBlocks` | 連続したプレフィックスの利用可能性/断片化とサブネットの予約 |
| ENI/SG上限のエラー | 該当する具体的なクォータ、インスタンス/インターフェイスの種類、使用中のリソース。無関係なセキュリティグループは削除しないでください |
| ENIの作成失敗 | 詳細なAWSエラー、CNIの認証情報ロール、権限/条件、クォータ、API接続性 |
| Pod IPの割り当て待ち | IPAMDの状態、コントローラー/APIの遅延、スロットリング、サンドボックスイベント、アドレスの準備状況 |

IPAMDの再起動、インスタンスの大型化、ノードロール権限の追加は、どの状況にも有効な解決策ではありません。まず証拠を収集し、失敗している操作を実際に管理するコンポーネントに対して、レビュー済みの変更を適用してください。

### 2026年12月の更新: VPC Flow LogsのPod IDとAWSネットワーク経路の健全性

**VPC Flow LogsのEKSメタデータ。**[2026年11月19日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-vpc-flow-logs-amazon-eks-metadata/)によると、フローログレコードで、アドレスを使用していたPodを特定できるようになりました。これは、この章で説明しているwarmプールとプレフィックス再利用の問題に対応します。調査する時点までに、同じIPを別のPodが使っている可能性があるためです。これらのフィールドはAmazon VPC CNIを使用するEC2インスタンス上のPodで利用でき、EKS Auto Mode、マネージドノードグループ、自己管理ノードが対象です。EKSを利用できるすべてのリージョンで、標準的なフローログの配信と保存を超える追加料金なしで利用できます。[フローログレコード](https://docs.aws.amazon.com/vpc/latest/userguide/flow-log-records.html)によると、これらはバージョン12のカスタム形式フィールドです。

| フィールド | 内容 |
|---|---|
| `eks-cluster-arn`、`eks-pod-name`、`eks-pod-uid`、`eks-pod-namespace`、`eks-node-name` | クラスター、Pod ID（UIDにより、同じ名前で置き換えられたPodを区別できます）、ノード |
| `eks-label-app`、`eks-label-app-kubernetes-io-name`、`-instance`、`-managed-by`、`-version`、`-component` | 一般的な6つのラベルを`key=value`形式で記録 |
| `eks-label-1`～`eks-label-4` | 上記6つと`pod-template-hash`などのKubernetesシステムラベルを除く、キーのアルファベット順で後続のラベル。128バイトを超えるキーは切り詰められます |

対象のPodは、egressの場合は`pkt-srcaddr`、ingressの場合は`pkt-dstaddr`に記録されたアドレスを持つPodです。そのアドレスがPodに属していない場合、フィールドは`-`になります。これらのフィールドを含めるには、`eks:ListClusters`を呼び出す権限が必要です。AWSによると、メタデータフィールドはベストエフォートの近似値であり、欠落や不正確さが生じる場合があります。そのため、上記のIPAMDやイベントの証拠に代わるものとしてではなく、それらと照合してください。

```text
${version} ${interface-id} ${pkt-srcaddr} ${pkt-dstaddr} ${srcport} ${dstport} ${protocol} ${action} ${eks-pod-namespace} ${eks-pod-name} ${eks-pod-uid} ${eks-node-name}
```

SNATによってPodは隠れます。フローログのリファレンスでは、egressの場合に`pkt-srcaddr`のアドレスからPodを特定し、そのアドレスがPodに属していない場合は`-`を記録します。ノードが送信元NATを行い、プライマリアドレスに変換するトラフィック（デフォルトではVPC CIDR外の宛先が該当します。上のSGPP表を参照してください）にはノードのアドレスが記録されます。そのため、Podが送信したトラフィックであっても、Podフィールドは`-`になります。これは、ドキュメントに記載された2つの動作から導かれることであり、この文書の作成中にクラスター上で観測されたものではありません。

**CloudWatch Network Monitoringのパフォーマンスモニター。**[2026年11月18日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/cloudwatch-network-path-monitoring/)によると、パフォーマンスモニターは、選択したVPCの経路ごとに、レイテンシー、ネットワーク影響スコア、トラフィック量を報告します。エージェントなしで、AWSがすでに収集しているテレメトリを使い、アベイラビリティーゾーン内およびゾーン間、リージョン間、AWSサービスへのTCP、UDP、ICMPの経路を対象とします。各経路は、個別の過去の状況と、同時に測定されたほかの経路の両方を基準にスコア付けされます。これは、EC2とEKS上のエージェントを使って影響を受けた接続を特定するフローモニターを補完するものです。[リージョンの一覧](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch-PerformanceMonitor-Regions.html)には、アジアパシフィック（ソウル）が含まれています。上記の分類手順で活用してください。2つのPodのアベイラビリティーゾーン間の経路で影響スコアが高い場合は、AWSネットワークが原因と考えられます（AWS Supportに問い合わせてください）。経路に問題がなければ、IPAMD、NetworkPolicy、アプリケーションの調査に戻ります。

## ベストプラクティス

想定するPod数、warmプール、増加分、障害/置き換え時の重複を考慮して、サブネット容量を計画してください。`/19`やRFC 6598のアドレス範囲は設計例であり、すべての環境に必要なものではありません。新しいCIDRの関連付け、必要なサブネット/ルートの作成、CNI/ワークロードの移行をまとめて計画してください。

warmプールの方式を1つ選択してください。空きIP数とIP総数のターゲットを使うIPv4プレフィックスの例を次に示します。

```json
{
  "env": {
    "ENABLE_PREFIX_DELEGATION": "true",
    "WARM_IP_TARGET": "5",
    "MINIMUM_IP_TARGET": "10"
  }
}
```

これらのIPターゲットを設定している場合に、追加の`WARM_PREFIX_TARGET`を独立した有効なターゲットとして解釈しないでください。クラスターのサイズだけから安全だと推測するのではなく、割り当て失敗と実際のリソース制約を監視してください。

### メトリクスとアラート

リリース済みのIPAMDコードは、`awscni_total_ip_addresses`、`awscni_assigned_ip_addresses`、カウンターの`awscni_no_available_ip_addresses`をエクスポートします。total/assignedゲージが表すのは、**IPAMDの割り当て済みプール**であり、VPCサブネット全体のアドレス空間ではありません。warmターゲットが小さい場合、割り当て済み/合計の比率が高くなっても問題ないことがあります。クールダウン、ブランチインターフェイス、IPファミリー、kubelet容量については、追加の情報が必要です。

Prometheus OperatorのCRDとセレクターは、あらかじめ設定しておく必要があります。Helm管理のCNIでは、チャートを使って次の**IPv4クラスターの例**のようにPodMonitorを作成できます。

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

クラスターラベルの例を置き換え、`release`セレクターを適合させ、IPファミリーのラベルを実際の状態に合わせてください。ラベルでクラスターのIPファミリーが自動判定されるわけではありません。チャートはAgentの名前付き`metrics`ポートと、有効化されたpolicy agentの`agentmetrics`ポートをスクレイプします。EKSマネージドアドオンでは、2つ目のCNI Helmリリースをインストールするのではなく、スクレイパー/PodMonitorを別途設定する必要があります。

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

プール比率の対象はIPv4に限定され、観測された分母が正であることも条件です。これは調整のための情報シグナルであり、サブネットの枯渇を証明するものではありません。割り当て失敗カウンターは、実際の割り当て失敗を示します。スクレイプ失敗は、ターゲットが消失した状態とは異なります。期待されるノード/コンポーネントの一覧と別途比較してください。データがないことは、健全なゼロを意味しません。実際の監視環境に合わせて、しきい値、ラベル、通知先を調整してください。

## 参考資料

- [VPC CNI 1.23.2のドキュメント](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/README.md)
- [VPC CNI Helm values](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/charts/aws-vpc-cni/values.yaml)
- [チャートのバージョンメタデータ](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/charts/aws-vpc-cni/Chart.yaml)
- [リリース済みCNIマニフェスト](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/config/master/aws-k8s-cni.yaml)
- [IPAMDの実装](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/pkg/ipamd/ipamd.go)
- [IPAMD内部情報取得サーバー](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/pkg/ipamd/introspect.go)
- [IPAMデータストア](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/pkg/ipamd/datastore/data_store.go)
- [IPAMDメトリクス定義](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/utils/prometheusmetrics/prometheusmetrics.go)
- [ネットワークポリシーエージェント1.4.3](https://github.com/aws/aws-network-policy-agent/blob/v1.4.3/README.md)
- [AWS Helmチャートインデックス](https://aws.github.io/eks-charts/index.yaml)
- [Pod向けEKSセキュリティグループ](https://docs.aws.amazon.com/eks/latest/userguide/security-groups-for-pods.html)
- [SGPPの運用上の考慮事項](https://docs.aws.amazon.com/eks/latest/best-practices/sgpp.html)
- [EKS Multusのサポート範囲](https://docs.aws.amazon.com/eks/latest/userguide/pod-multus.html)
- [EKSのWindowsネットワーキング](https://docs.aws.amazon.com/eks/latest/userguide/windows-support.html)
- [EKSのIPv6サポート](https://docs.aws.amazon.com/eks/latest/userguide/cni-ipv6.html)
- [eksctlのIPv6設定](https://docs.aws.amazon.com/eks/latest/eksctl/vpc-ip-family.html)
- [CNIのIAM設定](https://docs.aws.amazon.com/eks/latest/userguide/cni-iam-role.html)
- [EKS VPC CNIの管理](https://docs.aws.amazon.com/eks/latest/userguide/managing-vpc-cni.html)
- [EKSネットワークポリシーの条件](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)
- [EKSネットワークポリシーの有効化](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy-configure.html)
- [プレフィックス割り当てとPod容量の上限](https://docs.aws.amazon.com/eks/latest/userguide/cni-increase-ip-addresses-procedure.html)
- [VPC Flow Logs: フローログレコード](https://docs.aws.amazon.com/vpc/latest/userguide/flow-log-records.html)（EKSメタデータフィールド）
- [CloudWatch Network Monitoringのパフォーマンスモニター](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/CloudWatch-PerformanceMonitor.html)

## クイズ

[VPC CNIクイズ](../quizzes/networking/01-vpc-cni-quiz.md)で理解度を確認してください。
