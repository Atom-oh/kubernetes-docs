# パート 8: EKS 統合

> **レビュー済みベースライン**: Calico 3.32.2 / Tigera Operator 1.42.6 / Calico がテストした Kubernetes 1.34–1.36。**最終更新日**: 2026年12月19日

## 概要

このガイドでは、**Amazon VPC CNI を使用する通常の Linux EC2 ワーカーノード**に Calico を使ってポリシーを適用します。VPC CNI は Pod IP を割り当て、VPC ネットワーキングを設定します。Calico はノードのデータプレーンにポリシーを設定します。以下のインストールでは Iptables データプレーンと kube-proxy を維持します。Calico ネットワーキングと eBPF は、追加の前提条件を伴う別のデプロイ選択肢です。

このレビュー時点で、EKS の標準サポート対象は 1.35–1.37、延長サポート対象は 1.32–1.34 です（[EKS Kubernetes バージョンのライフサイクル](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html)）。Calico 3.32 が公開している Kubernetes のテスト対象範囲は 1.34–1.36 です。EKS の提供状況、上流 Kubernetes のリリース、Calico の互換性は、それぞれ別個に確認する必要があります。EKS が 1.37 を提供していても、1.37 が Calico 3.32 のテスト済みマトリクスに含まれるわけではありません。インストール前に、対象リージョンの EKS バージョンとアドオンバージョンを確認してください。

## VPC CNI + Calico のアーキテクチャ

![VPC CNI は Pod インターフェースと VPC IP の割り当てを管理し、Felix はノードのポリシーデータプレーンを設定します。これらは制御および設定の関係であり、プロセスを通過するパケット経路ではありません。](../../.gitbook/assets/en-networking-calico-08-eks-integration-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-calico-08-eks-integration-0.html)

この図はコンポーネントの役割をまとめたものです。パケットが転送プロキシとして pause コンテナや Felix プロセスを通過することはありません。Felix は Linux カーネルが評価するルールを設定します。`iptables / eBPF` というラベルは、選択可能なデータプレーンを表します。このガイドでは Iptables をインストールします。Typha と kube-controllers は顧客のワーカー容量上で動作し、AWS が管理する EKS コントロールプレーン内では動作しません。

| コンポーネント | この構成での役割 |
| --- | --- |
| `aws-node` / IPAMD と VPC CNI プラグイン | ENI/IP の割り当てを管理し、Pod の接続性を設定する |
| `calico-node` 内の Felix | ローカルエンドポイントのポリシールールを設定する |
| Typha | データストアの更新を Felix に配布する。Operator がスケーリングを管理する |
| kube-controllers | Calico のデータを Kubernetes リソースと照合し、調整する |
| kube-proxy | このベースラインで Kubernetes Service の転送を提供する |

ノード間トラフィックでは、カーネルが該当するポリシーを評価し、VPC 経路を使用します。同じノード内のトラフィックはホスト内にとどまる場合があります。破棄されたパケットは破棄されます。ポリシーによるドロップ時に、パケットが送信元へ返されることはありません。該当する送信元の egress 制御と宛先の ingress 制御の両方で、接続が許可されている必要があります。

## ポリシーエンジンとインストール方法の選択

| 選択肢 | インストールされるもの | ライフサイクルと適用範囲 |
| --- | --- | --- |
| Amazon VPC CNI ネットワークポリシー | AWS のポリシー実装 | 互換性のある `vpc-cni` アドオンを設定する。Calico はインストールされない |
| Tigera Operator マニフェスト | Operator と Calico カスタムリソース | リリースを固定し、CRD を管理してから、Installation を調整する |
| Tigera Operator Helm Chart | Helm が管理する設定を使用する同じ Operator | 値をレンダリングして確認し、アップグレードには既存のリリースを使用する |
| Calico 直接マニフェスト | Operator を使わない Calico コンポーネント | プラットフォームのカスタマイズを維持し、アップグレード手順を自分で管理する |

EKS アドオンは、新しいアドオンバージョンのリリース時やクラスターのマイナーバージョン変更時に自動更新されません。AWS、Marketplace、コミュニティの各アドオンでは、サポート担当も異なります。`calico` という名前のアドオンがあると決めつけたり、Marketplace 製品がこの OSS インストールと同じだと考えたりしないでください。実際のカタログ、提供元、バージョン、ライセンス、コンピューティング互換性を確認してください。

**同じエンドポイントにはネットワークポリシーエンジンを1つだけ使用してください。** Calico の EKS ガイドでは、AWS VPC CNI ネットワークポリシーを無効にする必要があります。移行時には、ポリシー、ノードの状態、可用性を考慮したレビュー済みの引き継ぎが必要です。両方のエンジンを稼働させたままフラグを切り替えるだけでは、移行手順になりません。AWS は、ポリシーエージェントの削除後もルールが残る可能性があると警告し、サードパーティ製エンジンから移行する場合は、影響を受けたノードを置き換えることを推奨しています。[AWS のポリシーに関する考慮事項](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)と[無効化手順](https://docs.aws.amazon.com/eks/latest/userguide/network-policy-disable.html)を参照してください。

## 既存の VPC CNI インストールを準備する

以下のコマンドは、既存のマネージド `vpc-cni` アドオンを調査します。実際のリージョンとクラスター名を使用してください。セルフマネージドの VPC CNI インストールの場合は、その所有元であるマニフェストまたは Helm を通じて変更する必要があります。

```bash
EKS_CLUSTER=my-cluster
EKS_REGION=us-east-1
EKS_VERSION=$(aws eks describe-cluster --name "$EKS_CLUSTER" \
  --region "$EKS_REGION" --query cluster.version --output text)

aws eks describe-addon-versions --addon-name vpc-cni \
  --kubernetes-version "$EKS_VERSION" --region "$EKS_REGION" \
  --query 'addons[0].addonVersions[].{version:addonVersion,compatibility:compatibilities,compute:computeTypes}'

aws eks describe-addon --cluster-name "$EKS_CLUSTER" \
  --addon-name vpc-cni --region "$EKS_REGION" > vpc-cni-current.json

VPC_CNI_VERSION=$(jq -r '.addon.addonVersion' vpc-cni-current.json)
aws eks describe-addon-configuration --addon-name vpc-cni \
  --addon-version "$VPC_CNI_VERSION" --region "$EKS_REGION" \
  --query configurationSchema --output text > vpc-cni-schema.json
```

Calico では、VPC CNI が `vpc.amazonaws.com/pod-ips` を速やかに公開できるよう、`ANNOTATE_POD_IP=true` が必要です。`aws-node` ServiceAccount には Pod を patch する権限が必要です。現在の VPC CNI ドキュメントによると、EKS アドオンはこの権限を自動的に更新します。既存の ClusterRole を上書きせず、権限を確認してください。

```bash
kubectl auth can-i patch pods --all-namespaces \
  --as=system:serviceaccount:kube-system:aws-node
```

この認可チェックには、その ServiceAccount への偽装権限が必要です。権限がない場合は、既存のルールを置き換えずに、別のバインディングで必要なルールを追加できます。標準以外のインストールでは、実際の ServiceAccount 名を使用してください。

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: calico-vpc-pod-annotations
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["patch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: calico-vpc-pod-annotations
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: calico-vpc-pod-annotations
subjects:
  - kind: ServiceAccount
    name: aws-node
    namespace: kube-system
```

レビュー済みの**新規構成、またはすでにポリシーのみを使用している構成**では、現在のアドオン設定を維持しながら、以下の候補を準備します。

```bash
jq '(.addon.configurationValues // "") as $current
  | (if $current == "" then {} else ($current | fromjson) end)
  | .enableNetworkPolicy = "false"
  | .env.ANNOTATE_POD_IP = "true"
  | del(.env.NETWORK_POLICY_ENFORCING_MODE)' \
  vpc-cni-current.json > vpc-cni-calico.json
```

このコマンドは設定値が JSON であることを前提としています。既存の値が YAML の場合は、フィールドを削除せずに解析して変換してから候補を作成してください。解析エラーが発生したら中止してください。取得した EKS ビルドスキーマに対して候補を検証し、差分を確認してください。`NETWORK_POLICY_ENFORCING_MODE` 変数は AWS ポリシーエージェント用です。そのエージェントが存在しない状態で設定を残しておくと、Pod の作成に支障をきたすことがあります。現在 AWS ポリシーが有効な場合は、この候補を使用する前に移行計画を完了してください。承認された設定を、アドオンの所有元を通じて適用します。

```bash
aws eks update-addon --cluster-name "$EKS_CLUSTER" \
  --addon-name vpc-cni --region "$EKS_REGION" \
  --configuration-values file://vpc-cni-calico.json \
  --resolve-conflicts PRESERVE
```

返された更新ステータスと、結果の DaemonSet を確認してください。競合を保持すると、目的のフィールドが反映されない場合があります。JSON の解析に成功したことや更新要求が受理されたことを、ポリシーが適用されている証拠とみなさないでください。

## Operator で Calico をインストールする

新規インストールでは、以下のマニフェストまたは Helm の手順から**どちらか一方**を選んでください。既存リリースの上に2つ目の Operator をインストールしないでください。これらの例は、通常の EC2 Linux ワーカー、到達可能な Kubernetes API/DNS、互換性のある VPC CNI、競合するポリシーエンジンがないことを前提としています。

### Operator マニフェストの手順

Calico 3.32 では、Calico CRD と Operator マニフェストが分離されています。

```bash
kubectl create -f https://raw.githubusercontent.com/projectcalico/calico/v3.32.2/manifests/v1_crd_projectcalico_org.yaml
kubectl create -f https://raw.githubusercontent.com/projectcalico/calico/v3.32.2/manifests/tigera-operator.yaml
```

以下を `calico-eks-installation.yaml` として保存します。

```yaml
apiVersion: operator.tigera.io/v1
kind: Installation
metadata:
  name: default
spec:
  kubernetesProvider: EKS
  cni:
    type: AmazonVPC
  calicoNetwork:
    bgp: Disabled
    linuxDataplane: Iptables
  nodeUpdateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
---
apiVersion: operator.tigera.io/v1
kind: APIServer
metadata:
  name: default
spec: {}
---
apiVersion: operator.tigera.io/v1
kind: Goldmane
metadata:
  name: default
spec: {}
---
apiVersion: operator.tigera.io/v1
kind: Whisker
metadata:
  name: default
spec: {}
```

```bash
kubectl apply -f calico-eks-installation.yaml
kubectl get tigerastatus
kubectl get pods -n calico-system
```

API server、Goldmane フローアグリゲーター、Whisker UI は OSS で利用できます。環境に合わせてアクセス方法とリソース容量を設定してください。`cni.type: AmazonVPC` を設定すると、IPAM/ネットワーキングを VPC CNI に委ねます。`bgp: Disabled` だけでは CNI は選択されません。Typha のレプリカは Operator に管理させてください。`typhaDeployment.spec.replicas` は、サポートされている Installation のオーバーライドではありません。[スケーリングの詳細](07-advanced-topics.md)を参照してください。

### Helm の手順

以下を `calico-eks-values.yaml` として保存します。`installation` は Installation API に対応します。最上位の `nodeSelector` は Operator Pod を制御するもので、すべての Calico コンポーネントを制御するわけではありません。Helm は未サポートの値を警告なく無視する場合があるため、レンダリングされたリソースを確認してください。

```yaml
installation:
  enabled: true
  kubernetesProvider: EKS
  cni:
    type: AmazonVPC
  calicoNetwork:
    bgp: Disabled
    linuxDataplane: Iptables
  nodeUpdateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
apiServer:
  enabled: true
goldmane:
  enabled: true
whisker:
  enabled: true
manageCRDs: true
```

```bash
helm repo add projectcalico https://docs.tigera.io/calico/charts
helm repo update projectcalico
helm template calico projectcalico/tigera-operator \
  --version v3.32.2 --namespace tigera-operator \
  -f calico-eks-values.yaml > calico-rendered.yaml

# After reviewing the rendered configuration for the prepared cluster:
helm install calico projectcalico/tigera-operator \
  --version v3.32.2 --namespace tigera-operator --create-namespace \
  -f calico-eks-values.yaml
```

`manageCRDs: true` の場合、Operator は起動後に必要な CRD を管理します。新しいフィールドをすぐに使用するアップグレードでは、既存の所有元を通じて対応する CRD を先に適用してください。[Calico のアップグレード手順](https://docs.tigera.io/calico/latest/operations/upgrading/kubernetes-upgrade)に従ってください。Helm のロールバックだけでは、CRD や保存データの移行が元に戻るとは限りません。

## 代替手段としての AWS ネイティブネットワークポリシー

AWS VPC CNI の標準 NetworkPolicy サポートは、EKS 1.14 ではなく **VPC CNI 1.14** で始まりました。現在の AWS ガイドでは、標準ポリシーと admin ポリシーの両方に VPC CNI **1.21 以降**、互換性のある EKS/プラットフォームバージョン、Linux カーネル 5.10 以降が必要です。古い初期リリース時の例ではなく、最新の互換性ガイダンスを使用してください。

AWS は現在、namespace 単位の `networking.k8s.io/v1` NetworkPolicy に加え、Admin と Baseline の各層を含む `networking.k8s.aws/v1alpha1` **ClusterNetworkPolicy** についても説明しています。これは Calico GlobalNetworkPolicy および Calico の設定可能な Tier とは別の API です。ネイティブポリシーが namespace 単位のルールに恒久的に制限されていると説明しないでください。

| 機能 | AWS ネイティブ実装 | このガイドの Calico OSS |
| --- | --- | --- |
| Kubernetes NetworkPolicy | 対象となる EC2 Linux ノードでサポート | 管理対象エンドポイントでサポート |
| クラスターポリシー | 独自のルールと前提条件を持つ AWS ClusterNetworkPolicy | Calico GlobalNetworkPolicy と Tier |
| ポリシーの可観測性 | エージェントのメトリクス/イベントログ。CloudWatch への配信は別途設定する | Felix/Typha メトリクス、Goldmane および Whisker によるフローの可観測性 |
| アプリケーション層ポリシー | L3/L4 ネットワークポリシーから推測しない | Dikastes/Istio との別個の統合。このインストールでは有効にならない |
| Calico の DNS/FQDN ポリシー | Calico API の実装ではない | ドメインベースのポリシー機能は、商用 Calico エディションでのみ利用できる |

ネイティブの代替手段を使う場合は、互換性のある VPC CNI アドオン/Helm 設定を通じて `enableNetworkPolicy` を設定してください。`aws-node` に独自の `ENABLE_NETWORK_POLICY` 環境変数を設定するだけでは不十分です。ネイティブの `standard` 起動モードでは、ポリシーの設定中は最初にトラフィックが許可されます。`strict` では拒否状態で起動するため、DNS を含む必要な経路を許可する必要があります。これらの AWS 設定は、Calico の起動時動作を設定するものではありません。

ネイティブな適用には、ドキュメントに記載された制限があります。対象は EC2 Linux のみで、Pod のプライマリインターフェースのみが対象となり、IP ファミリーにも制約があり、コントローラーが所有する Pod で安定して動作します。ポート/プロトコルの制限と Service ポートの要件を確認してください。AWS 管理の PolicyEndpoint リソースはコントローラーに管理させてください。セットアップと移行の詳細については、[メンテナンスされている VPC CNI ガイド](../01-vpc-cni.md)を参照してください。

## ノードタイプとネットワークプロファイル

| プロファイル | 適用対象 |
| --- | --- |
| 通常のマネージドまたはセルフマネージド EC2 Linux ノード + VPC CNI | 上記のベースラインとなるポリシーのみのインストール。管理モデルだけでは Calico の機能は決まらない |
| EC2 ノード + フル Calico CNI | Tigera が別途説明している設計。Pod のアドレス指定、コントロールプレーンへの到達性、CNI の所有者、サポート範囲が変わる |
| EKS Fargate | これらの Pod では、Calico のノードエージェントも VPC CNI のネイティブネットワークポリシーも動作しない。Pod 用セキュリティグループは別個にサポートされる制御手段 |
| EKS Auto Mode | AWS 組み込みのネットワーキング/ポリシーを使用。代替 CNI とネットワークポリシープラグインはサポートされない |
| EKS Hybrid Nodes | VPC CNI との互換性はない。専用 CNI ガイドには、AWS が保守する Cilium 1.17/1.18 のビルドが記載されている。下記のサポート範囲に関する説明を参照 |
| Windows ノード | Windows/VPC CNI と Calico HNS の別個の手順が必要。Calico eBPF データプレーンは使用できない。[Windows の制限](07-advanced-topics.md)を参照 |

専用 Hybrid CNI ガイドには、AWS が保守する Cilium ビルドが記載され、別の箇所にある Calico の例へのリンクもあります。一方、[代替 CNI に関する一般ページ](https://docs.aws.amazon.com/eks/latest/userguide/alternate-cni-plugins.html)では、Hybrid Nodes に対する中核的な Cilium/Calico サポートが引き続き説明されています。例の移動から Calico のサポート終了を推測したり、任意の上流バージョンを AWS サポート対象とみなしたりしないでください。特定のディストリビューション/機能のサポート範囲を確認してください。

EC2 エンドポイント上の Calico ポリシーは、Fargate ピアとやり取りするそのエンドポイントのトラフィックを制限できます。ただし、Fargate 内でそのポリシーが適用されることを意味するわけではありません。コンピューティング方式が混在するクラスターでは、すべてのワーカーを「フル Calico サポート」と一括りにせず、スケジューリングと適用の境界を明示する必要があります。

VPC CNI の `enableNetworkPolicy` を false に設定しても、フル Calico CNI は有効になりません。Tigera の新規クラスター向け手順では、ワーカーを追加する前に競合する CNI を削除します。既存の本番クラスターで、切り替えの近道として `aws-node` を削除しないでください。ドキュメントに記載されたオーバーレイ設計では、Admission Webhook などの API server から Pod へのトラフィックにも特別な配慮が必要です。信頼された `hostNetwork` コンポーネントを使う方法は、ドキュメントに記載された回避策の1つです。このプロファイルを採用する前に、Pod CIDR、戻り経路、MTU、該当する場合はノード IAM/送信元・宛先チェック、AWS/Tigera のサポート範囲を確認してください。

Auto Mode では、VPC CNI の環境変数や ENIConfig 設定でマネージドネットワーキングサービスを構成することはできません。NodeClass を使用してください。Auto Mode は CoreDNS をノードシステムサービスとして実行します。Auto Mode のみのクラスターでは従来の CoreDNS Deployment は不要ですが、Auto Mode 以外のノードが混在する場合は引き続き必要です。最初の DNS クエリはローカルで処理されても、上流への転送はノード外に出ることがあります。

## IAM、IRSA、Pod Identity

基本的な Calico のポリシーのみのインストールでは Kubernetes RBAC を使用します。`calico-node` に広範な EC2 検出権限や CloudWatch IAM ロールは必要ありません。VPC CNI には、独自に AWS のドキュメントに記載された権限が必要です。別個のログエクスポーターや商用クラウド統合では、**そのコンポーネントの** ServiceAccount に追加権限が必要になる場合があります。

IRSA はクラスターの OIDC プロバイダーと適切に範囲を絞った信頼ポリシーを使い、ServiceAccount 用の AWS 認証情報を取得します。コンポーネント、SDK、コンピューティングタイプがサポートしている場合は、EKS Pod Identity も選択肢となります。IAM ポリシーを追加したり、存在しない `Installation.spec.nodeMetadata` の値を設定したりしても、ワークロードに認証情報が設定されるわけではありません。該当するコンポーネントの所有元の設定手順に従い、Operator が管理する ServiceAccount と競合しないようにしてください。[VPC CNI の IAM 設定](https://docs.aws.amazon.com/eks/latest/userguide/cni-iam-role.html)を参照してください。

## セキュリティグループと Calico ポリシー

![セキュリティグループ、Calico ポリシー、アプリケーション認証は、それぞれ異なるアクセス制御レイヤーを提供します。](../../.gitbook/assets/en-networking-calico-08-eks-integration-3.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-calico-08-eks-integration-3.html)

この図は概念的なレイヤー構成を示したもので、固定された評価順序を示すものではありません。Calico は Tier/順序とルールの意味に従ってポリシーを評価します。NetworkPolicy が常に GlobalNetworkPolicy より先に評価されるとは限りません。CloudTrail が記録するのは AWS API のアクティビティであり、パケットの判定ではありません。VPC Flow Logs と、設定したポリシーロギングツールでは、異なるトラフィックの証跡が得られます。アプリケーションの mTLS/認可は別途導入する必要があります。

セキュリティグループは ENI にアタッチされます。**Pod 用セキュリティグループ**は SecurityGroupPolicy を通じてワークロードを選択できます。そのため、「セキュリティグループはインスタンスのみを選択する」という説明は正しくありません。SG-for-Pods と Calico ポリシーを組み合わせるには、AWS では VPC CNI 1.11 以降と `POD_SECURITY_GROUP_ENFORCING_MODE=standard` が必要です。strict モードでは、これらの Pod のトラフィックは Calico の適用対象になりません。モードを変更した後は、ブランチ ENI/インスタンスのサポートを確認し、影響を受ける Pod を再作成してください。SG-for-Pods は Windows または Auto Mode ではサポートされません。

VPC CNI の通常の外部 SNAT が有効な（`AWS_VPC_K8S_CNI_EXTERNALSNAT=false`）standard モードでは、VPC 外へ向かうトラフィックは、ノードのプライマリ ENI IP とセキュリティグループを使用します。Pod のセキュリティグループの egress ルールが、すべての経路を網羅すると考えないでください。[AWS が示す正確な条件](https://docs.aws.amazon.com/eks/latest/userguide/security-groups-for-pods.html)を参照してください。

### Namespace のスコープに限定したアプリケーションポリシー

この例では、準備済みの `calico-eks-demo` namespace 内の `app=frontend` Pod のみを選択します。同じ namespace にある**クラスター内ゲートウェイ Pod**からの TCP 8080 接続を許可し、frontend から同じ namespace の backend Pod への TCP 8080 egress も許可します。この例は、`k8s-app=kube-dns` のラベルが付いた通常の CoreDNS Pod を前提としています。NodeLocal DNS や別のリゾルバーを使用する場合は、宛先を変更する必要があります。他のポリシー/Tier によって結果が変わる場合があるため、有効なポリシー一式全体を確認してください。

```yaml
apiVersion: projectcalico.org/v3
kind: NetworkPolicy
metadata:
  name: frontend-policy
  namespace: calico-eks-demo
spec:
  selector: app == 'frontend'
  types: [Ingress, Egress]
  ingress:
    - action: Allow
      protocol: TCP
      source:
        selector: app == 'gateway'
      destination:
        ports: [8080]
  egress:
    - action: Allow
      protocol: TCP
      destination:
        selector: app == 'backend'
        ports: [8080]
    - action: Allow
      protocol: UDP
      destination:
        namespaceSelector: projectcalico.org/name == 'kube-system'
        selector: k8s-app == 'kube-dns'
        ports: [53]
    - action: Allow
      protocol: TCP
      destination:
        namespaceSelector: projectcalico.org/name == 'kube-system'
        selector: k8s-app == 'kube-dns'
        ports: [53]
```

宛先セレクターとポートは、**同じ** `destination` マッピングの下に置いてください。YAML のキーを重複させると、セレクターがひそかに削除され、意図しないエンドポイントへの TCP 8080 が許可されることがあります。ALB/NLB は `app=load-balancer` を持つ Kubernetes Pod ではありません。[ロードバランサーガイド](../03-aws-lb-controller.md)を使って、ターゲットモード、ヘルスチェック、観測される送信元アドレスを別途考慮してください。

`all()` を選択する空の GlobalNetworkPolicy をクラスター全体に適用すると、DNS、API、監視、アプリケーションのトラフィックが中断される可能性があります。まずは選択したテスト namespace 内でデフォルト拒否の動作を構築し、依存関係に必要な許可ルールを明示してください。[ネットワークポリシー](05-network-policy.md)を参照してください。

## アップグレードと復旧

1. EKS コントロールプレーン、ノード OS/kubelet、VPC CNI、kube-proxy、Calico/Operator/CRD、calicoctl の各バージョンを調査します。所有している設定とポリシーをエクスポートします。
2. 計画している移行の**両側**と互換性のある Calico バージョンを選択します。「必ず最初に/最後に Calico をアップグレードする」という普遍的なルールはありません。インストール方法ごとの手順と CRD 移行に関する注意事項に従ってください。
3. EKS のアップグレード分析情報、削除された API、すべてのアドオンとの互換性を確認します。EKS コントロールプレーンを一度に1つのマイナーバージョンずつアップグレードしてから、ノードと該当するアドオンを互換性のあるバージョンに更新します。
4. ローリング移行中に、ポリシーと Service の動作を確認します。拒否されるべきケース、新たに作成された Pod も確認対象に含めます。設定の所有者とロールバックの前提条件を明確にしておきます。

```bash
aws eks describe-cluster --name "$EKS_CLUSTER" --region "$EKS_REGION" \
  --query 'cluster.{version:version,platform:platformVersion,status:status}'
kubectl get nodes -o wide
kubectl get daemonset calico-node -n calico-system -o wide
kubectl get tigerastatus
helm get values calico -n tigera-operator -o yaml
```

現在の EKS では、インプレースアップグレードから7日以内であれば、**条件付きで以前のマイナーバージョンにロールバックできます**。クラスターが、ドキュメントに記載された適格性と準備状況の要件を満たしている必要があります。この期間は、一般的なダウングレード機能ではありません。通常のマネージド/セルフマネージド/ハイブリッドノードと、互換性のないアドオンは、コントロールプレーンをアップグレードする前に準備する必要があります。Auto Mode ではノードのロールバックを処理します。Fargate では独自のワークロード対応が必要です。Calico と EKS アドオンは自動的には元に戻らず、etcd データが保持されても、互換性のないリソースが安全になるわけではありません。未解決の互換性問題を隠すために `--force` を使用せず、[現在のロールバック手順](https://docs.aws.amazon.com/eks/latest/userguide/rollback-cluster.html)に従ってください。対象期間を過ぎている場合は、別のサポート対象クラスターへの移行を計画してください。

古い Operator マニフェストを適用したり、`helm rollback` を実行したりしても、安全な Calico ダウングレードが証明されるわけではありません。復旧手順を選ぶ前に、特定のリリースでのサポートとスキーマ/データ変更を確認してください。`calicoctl node status` が報告するのはノードローカルの BGP 状態であり、EKS でポリシーのみを使用する構成の受け入れテストにはなりません。

## コストとパフォーマンス

| 要因 | 評価する内容 |
| --- | --- |
| ワーカーリソース | 実際のポリシー/エンドポイントの変更頻度を基に、Felix、Typha、コントローラー、フロー集約の負荷を測定する。CPU リクエストは独立した AWS 料金項目ではない |
| VPC IP 容量 | プレフィックス委任が影響するのはアドレス割り当てと密度であり、ENI アタッチ料金が自動的に割り引かれるわけではない |
| ログ/メトリクス | 保持、取り込み、クエリ、エクスポーター配信にはそれぞれ別個のコストがある。メトリクスはフローログではない |
| AZ 間トラフィック | 実際の送信元/宛先経路とサービス料金を評価する。ローカリティは可用性にも影響する |
| EKS ライフサイクル | 延長サポートによってクラスター料金が追加される場合がある。最新のサポートカレンダーを使用する |

以前のコンポーネントごとのドル見積もりには、リージョン、インスタンス料金、割り当てに関する前提条件がありませんでした。コストモデルとして利用できません。任意のリソース上限を根拠に月額コストの削減額を断定せず、観測されたリソース需要と該当する AWS 料金を使用してください。

### プレフィックス委任

通常の VPC CNI ノードでは、アドオンの **`env`** 設定、または所有元である DaemonSet/Helm の設定で、`ENABLE_PREFIX_DELEGATION`、`WARM_PREFIX_TARGET`、`MINIMUM_IP_TARGET`、`WARM_IP_TARGET` を構成してください。ConfigMap に小文字の `enable-prefix-delegation` を記述しても、IPAMD の設定にはなりません。

まず、ドキュメントに記載された割り当て戦略を1つ選んでください。`WARM_IP_TARGET` と `MINIMUM_IP_TARGET` は `WARM_PREFIX_TARGET` を上書きします。すべて設定しても、それぞれの効果が積み重なるわけではありません。IPv4 プレフィックスには、空き領域が連続した `/28` サブネットと、適切なインスタンスタイプが必要です。サブネットの断片化、予約、max-Pods/kubelet の設定、ロールアウト計画を確認してください。[AWS のプレフィックス設定手順](https://docs.aws.amazon.com/eks/latest/userguide/cni-increase-ip-addresses-procedure.html)を参照してください。

### EKS での Calico eBPF

Calico のドキュメントでは、EKS と互換性のある VPC CNI ネットワーキングが eBPF データプレーン向けに説明されていますが、これにより Service の処理方法が変わるため、別個の移行が必要です。[パート 6](06-ebpf-dataplane.md)に従ってください。カーネル/プラットフォームの確認、API server FQDN への直接アクセスとブートストラップ DNS、kube-proxy の所有者、ヘルスポート、ロールバック時の状態はすべて重要です。

VPC CNI では、kube-proxy を常に稼働させておく必要があるわけではありません。kube-proxy を共存させる必要がある場合、ドキュメントに記載された競合を避けるため、Calico では `bpfKubeProxyIptablesCleanupEnabled: false` と `bpfKubeProxyHealthzPort: 0` の両方が必要です。汎用的な DaemonSet セレクターのパッチは所有元によって元に戻される可能性があり、無関係なセレクターを上書きしてはなりません。DSR は EKS のデフォルトの最適化ではありません。AWS サブネット/送信元アドレスのチェックと外部ロードバランサーの制約を別途検証する必要があります。このベースラインでは Iptables と kube-proxy を維持します。

汎用的な sysctl プリセット、メモリを根拠のない最小値まで削減すること、conntrack の有効期間を短縮することは、パフォーマンス向上の証明にはなりません。実際のワークロードをベンチマークし、戻り経路、確立済み接続、障害復旧を維持してください。

## eksctl クラスター計画の例

これは**通常のマネージド Linux ノード向けの計画例**であり、本番環境でテスト済みの手順でも、Auto Mode を変換する手順でもありません。プロビジョニング前に `describe-addon-versions` でサポート対象のアドオンビルドを確認し、承認済みビルドを設定内で固定してください。アドオンバージョンを省略すると互換性のあるデフォルトが選択されますが、今後リリースされるすべてのバージョンが承認済みという意味ではありません。プライベート API にアクセスするには、VPC 内への管理経路が必要です。NAT、ログ、ワーカー容量、アドレス範囲は、環境ごとに設計する必要があります。

```yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: calico-eks-demo
  region: us-east-1
  version: "1.36"
iam:
  withOIDC: true
vpc:
  cidr: 10.0.0.0/16
  clusterEndpoints:
    publicAccess: false
    privateAccess: true
managedNodeGroups:
  - name: linux-workers
    instanceType: m5.large
    amiFamily: AmazonLinux2023
    desiredCapacity: 3
    minSize: 3
    maxSize: 6
    privateNetworking: true
    volumeType: gp3
    volumeSize: 100
addons:
  - name: vpc-cni
    attachPolicyARNs:
      - arn:aws:iam::aws:policy/AmazonEKS_CNI_Policy
    configurationValues: |
      enableNetworkPolicy: "false"
      env:
        ANNOTATE_POD_IP: "true"
  - name: coredns
  - name: kube-proxy
cloudWatch:
  clusterLogging:
    enableTypes: [api, audit, authenticator, controllerManager, scheduler]
```

IPv4 CNI ポリシーは VPC CNI のアイデンティティに属するものであり、Calico に属するものではありません。その他の IP ファミリーとアイデンティティ方式についても IAM を見直してください。承認済みのクラスターが存在するようになったら、アノテーション/RBAC を確認し、上記の Calico インストール手順から**どちらか一方**に従ってください。

## 結果を検証する

```bash
kubectl get tigerastatus
kubectl rollout status daemonset/calico-node -n calico-system --timeout=300s
kubectl get pods -n calico-system -o wide
kubectl get pods -n calico-eks-demo -o json \
  | jq '.items[] | {name: .metadata.name, ip: .status.podIP,
      annotatedIPs: .metadata.annotations["vpc.amazonaws.com/pod-ips"]}'
kubectl get networkpolicies.projectcalico.org -n calico-eks-demo
```

コントローラーが管理するテストワークロードを使用し、同じノード内、ノード/AZ 間、Pod の再作成後、更新中に、許可される接続と拒否される接続を確認してください。DNS、アプリケーションに必要な API/アイデンティティのエンドポイント、Service トラフィック、ロードバランサーのヘルスチェックも含めてください。Pod が Running であることやノードが Ready であることだけでは、期待どおりに拒否されることも、起動時にポリシーの適用漏れがないことも確認できません。IPv6 は別途テストしてください。Calico の現行 EKS ガイドでは、`ENABLE_V4_EGRESS=true` の IPv6 Pod に対するポリシー適用は対象外です。

このドキュメントの例は、リリース済みスキーマとレンダリング済み Chart に照らして確認されています。検証のために EKS クラスター、IAM リソース、本番トラフィックを作成したものではありません。

## 参考資料

- [EKS での Calico](https://docs.tigera.io/calico/latest/getting-started/kubernetes/managed-public-cloud/eks)
- [Calico の要件](https://docs.tigera.io/calico/latest/getting-started/kubernetes/requirements)
- [Calico の Helm インストール](https://docs.tigera.io/calico/latest/getting-started/kubernetes/helm)
- [Calico のアップグレード](https://docs.tigera.io/calico/latest/operations/upgrading/kubernetes-upgrade)
- [VPC CNI 1.23 設定リファレンス](https://github.com/aws/amazon-vpc-cni-k8s/blob/v1.23.0/README.md)
- [EKS ネイティブネットワークポリシー](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)
- [EKS アドオンの更新](https://docs.aws.amazon.com/eks/latest/userguide/updating-an-add-on.html)
- [EKS バージョンのライフサイクル](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html)
- [EKS Auto Mode ネットワーキング](https://docs.aws.amazon.com/eks/latest/userguide/auto-networking.html)
- [EKS Hybrid Nodes CNI](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html)

## 次のステップとクイズ

[運用](09-operations.md)に進むか、[高度なトピック](07-advanced-topics.md)または[用語集](glossary.md)を確認してから、[EKS 統合クイズ](../../quizzes/networking/calico/08-eks-integration-quiz.md)で理解度を試してください。
