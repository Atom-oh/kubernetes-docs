# Calico 詳細解説: Kubernetes ネットワーキングとポリシー

> **例で使用するベースライン**: Calico Open Source 3.32.2
>
> **最終レビュー日**: 2026年12月19日
>
> **最新リリース**: 2026年11月16日にリリースされた Calico 3.33.1 が最新の Open Source リリースで、Kubernetes 1.35～1.37 に対してテストされています。
>
> このシリーズのコマンドは引き続き 3.32.2 に固定されています。このバージョンのテスト対象範囲は 1.34～1.36 です。これらの例は 3.33.1 に対して検証されていません。リリースを選ぶ前に、[3.33.1 のリリースノート](https://github.com/projectcalico/calico/releases/tag/v3.33.1)と[現在の要件](https://docs.tigera.io/calico/latest/getting-started/kubernetes/requirements)を確認してください。これは、期限を定めない `3.29+ / Kubernetes 1.28+` の互換性保証ではありません。

## 概要

Calico は Kubernetes 向けにネットワーキングとネットワークポリシーを提供し、さらにホストや VM の機能も備えていますが、それらの利用可否はデプロイ方法と製品エディションによって異なります。このシリーズでは、アーキテクチャ、カプセル化とルーティング、BGP、ポリシー、eBPF、EKS との統合、運用について取り上げます。日付のない成熟度やリソース使用量のランキングではなく、[現在の要件](https://docs.tigera.io/calico/latest/getting-started/kubernetes/requirements)に基づいて構成を選んでください。

### 2026年7月: Kubernetes 上の VM 向け Calico

Tigera の[公式発表](https://www.tigera.io/news/tigera-launches-ebpf-powered-calico-for-vms-on-kubernetes-vm-migration-that-doesnt-require-rebuilding-the-network/)の日付は**2026年7月23日**です。VMware からの移行に向けた、VM/コンテナネットワーキング、IP の継続性、L2 ブリッジの拡張、ポリシー、可観測性について説明しています。これは製品の発表であり、宣伝されているすべての機能が Calico Open Source に含まれることを保証するものではありません。対象となるエディション、トポロジー、機能のステータスを確認してください。[Enterprise 3.23 のリリースノート](https://docs.tigera.io/calico-enterprise/latest/release-notes/)では、KubeVirt のライブマイグレーションは引き続きテクノロジープレビューとされています。マーケティング上の提供開始によって、この機能固有の制約がなくなるわけではありません。

## 互換性と機能の適用範囲

- Calico 3.32.2 は2026年8月30日にリリースされ、Kubernetes 1.34～1.36 でテストされています。新しい 3.33.1 は Kubernetes 1.35～1.37 でテストされています。Kubernetes 1.37 が利用可能であることだけでは、3.32.2 に固定された例の互換性は保証されません。
- Linux の一般的な要件は、必要なモジュールを備えたカーネル 5.10 以降です。サポート対象アーキテクチャ、ベンダーによるバックポート、個々の機能に対するより高い要件については、eBPF ガイドを参照してください。
- Linux のデータプレーンには iptables、nftables、eBPF があります。デフォルトはインストーラーやプラットフォームによって異なります。現在のセルフマネージド kubeadm Operator インストールでは、eBPF がデフォルトになる場合があります。すべての機能が同等であるという一律の保証はありません。
- [Calico for Windows](https://docs.tigera.io/calico/latest/getting-started/kubernetes/windows-calico/limitations) は指定された IPv4 VXLAN および BGP 構成をサポートしますが、Linux eBPF、IPIP、IPv6/デュアルスタック、WireGuard、Linux のすべてのポリシー機能には対応していません。
- Open Source には、階層型ポリシー、Goldmane によるフロー集約、Whisker UI が含まれます。DNS/FQDN ポリシー、アプリケーション層ポリシーなどの高度な機能には、[製品エディションの比較](https://docs.tigera.io/calico/latest/about/calico-product-editions)に記載されたエディション上の制約があります。

## Calico と Cilium

| 要件 | Calico | Cilium |
|---|---|---|
| Linux データプレーン | 構成に応じて iptables / nftables / eBPF | eBPF。該当する L7 機能では Envoy を使用 |
| Kubernetes NetworkPolicy | サポート。Calico ポリシーと階層も利用可能 | サポート。Cilium ポリシーも利用可能 |
| L7 / DNS ポリシー | Enterprise/Cloud のライセンスと機能ステータスを確認 | HTTP および DNS ポリシーを利用可能。プロトコル固有の制限あり |
| BGP | 該当するネットワーキングモードでは BIRD ベースのルーティング | BGP コントロールプレーンによるアドバタイズ。必要なルートとトポロジーを評価すること |
| 可観測性 | Open Source の Goldmane/Whisker とメトリクス。有償機能で機能を追加 | Hubble とメトリクス |
| Windows | 大きな制約があるものの、対応する構成あり | Cilium 1.20 エージェントは Linux が必要。Windows 向けベータデータプレーンではない |
| kube-proxy の置き換え | eBPF データプレーンで利用可能 | 構成すれば利用可能 |
| マルチクラスター / メッシュ | 個別の機能および統合として提供。エディションに依存 | Cluster Mesh とオプションのサービスメッシュ機能。インストールだけですべてが有効になるわけではない |

どちらも本番環境で採用できます。リソース使用量と運用の複雑さは、ルール、トラフィック、プラットフォーム、チューニングによって変わります。対象環境で必要な機能を検証してください。別々の環境で動作するというだけで、1 つのクラスターに 2 つのプライマリ CNI をインストールしないでください。Cilium の[バージョン別要件](https://github.com/cilium/cilium/blob/v1.20.1/Documentation/operations/system_requirements.rst)と、このサイトの[Cilium サービスメッシュガイド](../../service-mesh/cilium-service-mesh/README.md)では、プラットフォームおよびメッシュに関する制約を説明しています。

## アーキテクチャ

![Kubernetes データストア、オプションの Typha、Felix、confd、BIRD を含む Calico BGP デプロイメントの概略図。](../../.gitbook/assets/en-networking-calico-readme-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-calico-readme-0.html)

この図は BGP デプロイメントの概略であり、必須のコンポーネント配置を示すものではありません。以下の EKS ポリシー専用の例では Kubernetes データストアを使用し、BIRD/confd は含みません。「コントロールプレーン」は論理的な役割を指し、EKS のマネージドコントロールプレーンマシンへの配置を意味しません。Typha はノードごとに動作するプロセスではなく、独立した Deployment です。

| コンポーネント | 役割と対象範囲 |
|---|---|
| Felix | ワークロードノード上でポリシーと該当するルートを設定 |
| BIRD / confd | そのバックエンドが有効な場合に BGP とその構成を担当。ポリシー専用モードでは存在しない |
| Typha | オプションのデータストア更新キャッシュ/配信機能。Operator はインストールに合わせてレプリカ数を調整するが、必ず 3 つとは限らない |
| kube-controllers | Kubernetes リソースの調整、同期、クリーンアップ |
| Calico CNI / IPAM | Calico がネットワーキングを担う場合のインターフェースと Pod アドレスの管理。EKS の例では Amazon VPC CNI/IPAM がこれらの役割を担う |
| Calico API server | デフォルトモデルでは、内部 CRD 上に `projectcalico.org/v3` の集約 API を提供。ネイティブ v3 CRD は別個のテクノロジープレビュー |

有効になっているコンポーネントを特定するには、[アーキテクチャリファレンス](https://docs.tigera.io/calico/latest/reference/architecture/overview)と実際にレンダリングされたワークロードを確認してください。このガイドでは Kubernetes API データストアを使用します。etcd を使う設計には、別個のインストール要件と機能上の制約があります。

## ネットワーキングモードと MTU

| モード | カプセル化とルーティング | IPv4 アンダーレイが 1500 バイトの場合の Pod MTU の例 |
|---|---|---|
| IPIP | IPv4-in-IPv4。通常は BGP でルートを配布 | 1480 |
| VXLAN | デフォルトでは UDP 4789。VXLAN の Pod ルーティングに BGP は不要 | 1450 |
| カプセル化なし | アンダーレイで Pod アドレスをルーティングする必要がある。BGP はルートを配布する方法の 1 つ | 1500 |
| CrossSubnet | ノードサブネットをまたぐ場合にのみカプセル化する IPIP または VXLAN の設定 | 必要な経路で使うトンネルのオーバーヘッドを引き続き確保する |

これらの MTU は例であり、普遍的な固定値ではありません。IPv6 VXLAN のオーバーヘッド、ジャンボフレーム対応のアンダーレイ、WireGuard、クラウド経路の制限によって計算は変わります。IPIP が対応するのは IPv4 のみですが、IPIP が適さない環境では IPv4 VXLAN も利用できます。[MTU の設定](https://docs.tigera.io/calico/latest/networking/configuring/mtu)と[オーバーレイの要件](https://docs.tigera.io/calico/latest/networking/configuring/vxlan-ipip)を確認してください。BGP が利用可能であることだけでは、すべてのアンダーレイホップが Pod CIDR をルーティングできるとは限りません。カプセル化なしのルーティングファブリックに、同一 L2 での隣接性が常に必要なわけではありません。モードを選ぶ前に、アンダーレイ、ポート、アドレスファミリー、プラットフォームを計画してください。

## EKS: Amazon VPC CNI を維持して Calico ポリシーを追加する

この例は、既存のサポート対象 Amazon VPC CNI インストールを使用する Linux EC2 ノード向けです。Pod ネットワーキングを置き換えるものではありません。また、Auto Mode や Fargate のインストール手順でもありません。[公式 EKS ガイド](https://docs.tigera.io/calico/latest/getting-started/kubernetes/managed-public-cloud/eks)では、次の点が求められています。

1. Calico をポリシーエンジンとして選択する前に、Amazon VPC CNI のネイティブなネットワークポリシー適用を無効にしてください。両方を動かすと競合します。既存の保護されたクラスターでは、保護されない移行期間を作らないよう、ポリシーの引き継ぎを計画して検証してください。
2. VPC CNI の `ANNOTATE_POD_IP=true` を設定し、`aws-node` ServiceAccount に Pod への `patch` アクセス権を付与してください。調整処理で設定が元に戻らないよう、インストール済みアドオン/構成の管理元を通じてこれらの設定を管理してください。以下の RBAC 追加例を適用する前に、実際の ServiceAccount 名を確認してください。
3. `ENABLE_V4_EGRESS=true` の IPv6 Pod が対象になると主張しないでください。Calico EKS ガイドでは、この組み合わせに対する適用は明示的に除外されています。
4. 以下のインストール方法から**1 つ**を選んでください。これらは新規インストールの例であり、既存の Operator を引き継いだり、稼働中の CNI を移行したりするためのコマンドではありません。

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: calico-vpc-cni-pod-ip-patch
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["patch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: calico-vpc-cni-pod-ip-patch
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: calico-vpc-cni-pod-ip-patch
subjects:
  - kind: ServiceAccount
    name: aws-node
    namespace: kube-system
```

### 方法 A: バージョンを固定した Operator マニフェスト

```bash
set -euo pipefail
CALICO_VERSION=v3.32.2
kubectl create -f "https://raw.githubusercontent.com/projectcalico/calico/$CALICO_VERSION/manifests/v1_crd_projectcalico_org.yaml"
kubectl create -f "https://raw.githubusercontent.com/projectcalico/calico/$CALICO_VERSION/manifests/tigera-operator.yaml"
kubectl -n tigera-operator rollout status deployment/tigera-operator --timeout=300s
kubectl apply -f - <<'YAML'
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
---
apiVersion: operator.tigera.io/v1
kind: APIServer
metadata:
  name: default
spec: {}
YAML
```

### 方法 B: バージョンを固定した Helm インストール

同じ VPC CNI の前提条件を満たしてください。Calico 3.32 では CRD のインストールと Operator チャートが分離されています。新規クラスターに小規模な Operator チャートだけをインストールしても不十分です。以下の値を `calico-eks-values.yaml` として保存してください。

```yaml
installation:
  kubernetesProvider: EKS
  cni:
    type: AmazonVPC
  calicoNetwork:
    bgp: Disabled
    linuxDataplane: Iptables
apiServer:
  enabled: true
```

```bash
set -euo pipefail
helm repo add projectcalico https://docs.tigera.io/calico/charts
helm repo update projectcalico
helm template calico-crds projectcalico/crd.projectcalico.org.v1 --version v3.32.2   | kubectl apply --server-side -f -
helm install calico projectcalico/tigera-operator --version v3.32.2   --namespace tigera-operator --create-namespace -f calico-eks-values.yaml
```

固定されたチャートでは Goldmane と Whisker もデフォルトで有効になります。レンダリングされたマニフェストで、これらのコンポーネントとアクセス制御を確認してください。ネイティブの `projectcalico.org/v3` CRD は別個のテクノロジープレビューです。ここでの例では、従来の内部 CRD と集約 API サーバーを使用します。

### 検証してからポリシーの動作をテストする

```bash
kubectl get tigerastatus
kubectl -n calico-system get pods -o wide
kubectl -n calico-system rollout status daemonset/calico-node --timeout=300s
kubectl wait --for=condition=Available apiservice/v3.projectcalico.org --timeout=300s
kubectl get felixconfigurations.projectcalico.org
```

適用に依存する前に、Degraded/Progressing のステータスを調べ、使い捨てワークロードで許可されるフローと拒否されるフローの両方をテストしてください。DaemonSet が Ready であることだけでは、ポリシーが機能する証明になりません。AmazonVPC のポリシー専用モードでは、Calico IPPool が空であることや BIRD セッションが存在しないことは、必ずしも障害ではありません。Pod の IPAM とネットワーキングは引き続き AWS が提供します。

### フル Calico ネットワーキングとその他のインストール方法

EKS でのフル Calico ネットワーキングは、新規クラスター向けの別個の設計です。公式手順では、ワークロードノードがない状態から開始し、ノードを追加する前に CNI を変更します。稼働中の VPC CNI クラスターに `cni.type: Calico` の設定断片を適用しないでください。[EKS との統合](08-eks-integration.md)と公式の EKS 手順を参照してください。既存の CNI がないセルフマネージドクラスターでは、[オンプレミスガイド](https://docs.tigera.io/calico/latest/getting-started/kubernetes/self-managed-onprem/onpremises)を使用してください。直接マニフェストを使う方法もありますが、Operator によるインストールとは namespace、Typha の構成、ライフサイクルが異なります。Helm、Operator、`calico.yaml` のインストールを重ねるのではなく、管理元を 1 つ選んでください。

## 適用範囲を明示したポリシーの例

専用の `calico-demo` namespace を使用します。以下の Ingress と Egress の例では、この namespace だけを対象にします。クラスター全体を対象とするゼロトラストの展開ではありません。既存の Calico の階層や先行するポリシーによって、結果が変わる場合もあります。

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: calico-demo
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-backend
  namespace: calico-demo
spec:
  podSelector:
    matchLabels:
      app: backend
  policyTypes: [Ingress]
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: frontend
      ports:
        - protocol: TCP
          port: 8080
```

peer の `podSelector` は、**同じ namespace 内**の frontend Pod を意味します。ユーザーを認証するものでも、同一 namespace 内のすべてのトラフィックを許可するものでも、Egress ポリシーを設定するものでもありません。次の独立した例では、demo namespace から、選択した CoreDNS Pod の UDP/TCP 53 番ポートへの Egress だけを許可し、その他の Egress を拒否します。

```yaml
apiVersion: projectcalico.org/v3
kind: GlobalNetworkPolicy
metadata:
  name: calico-demo-dns-only
spec:
  namespaceSelector: kubernetes.io/metadata.name == 'calico-demo'
  selector: all()
  order: 100
  types: [Egress]
  egress:
    - action: Allow
      protocol: UDP
      destination:
        namespaceSelector: kubernetes.io/metadata.name == 'kube-system'
        selector: k8s-app == 'kube-dns'
        ports: [53]
    - action: Allow
      protocol: TCP
      destination:
        namespaceSelector: kubernetes.io/metadata.name == 'kube-system'
        selector: k8s-app == 'kube-dns'
        ports: [53]
    - action: Deny
```

まず、実際の DNS エンドポイントとラベルを確認してください。このセレクターを使う例の対象は通常の CoreDNS Pod です。NodeLocal DNSCache や Auto Mode のシステムリゾルバーを対象としたポリシーではありません。ポート 53 だけでは、許可された DNS サーバーを特定できません。アプリケーションへの Egress も必要な場合は、最終的な拒否を有効にする前に、明示的な許可ルールを設計してテストしてください。別途追加した後続の Allow では、一致する先行の Calico Deny を上書きできません。

### FQDN ポリシーはエディション固有

Calico Enterprise/Cloud の DNS ポリシーで使う `destination.domains` フィールドは、Open Source 3.32.2 の NetworkPolicy スキーマには**含まれていません**。この Open Source インストールに適用しないでください。利用権のあるデプロイメントでは、[ドメインベースポリシーガイド](https://docs.tigera.io/calico-enterprise/latest/network-policy/domain-based-policy)に従い、信頼できる DNS サーバーを設定して DNS 経路を許可してください。ドメインは慎重に制限してください。`*.amazonaws.com` は広範な許可であり、特定の AWS アカウントやサービスへの認可ではありません。DNS から IP への認可は、HTTP Host や TLS アイデンティティの検証と同等ではありません。

## モニタリングと健全性

```yaml
apiVersion: projectcalico.org/v3
kind: FelixConfiguration
metadata:
  name: default
spec:
  prometheusMetricsEnabled: true
  prometheusMetricsPort: 9091
```

Felix のメトリクスはデフォルトで無効です。このリスナーを有効にしても、Prometheus のスクレイプジョブが作成されるわけではなく、パブリックアクセスが安全になるわけでもありません。[メトリクスガイド](https://docs.tigera.io/calico/latest/operations/monitor/monitor-component-metrics)に従って、プライベートなサービス検出とアクセス制御を構成してください。`flowLogsFileEnabled` は Open Source の FelixConfiguration フィールドではありません。Enterprise のファイルログ設定をそのままコピーするのではなく、サポート対象の[Goldmane/Whisker フローログ経路](https://docs.tigera.io/calico/latest/observability/view-flow-logs)を使ってください。

| メトリクス | 意味 |
|---|---|
| `felix_active_local_endpoints` | アクティブなローカルワークロードおよびホストエンドポイント |
| `felix_active_local_policies` | このノードのエンドポイントに対して有効なポリシー |
| `felix_iptables_rules` | アクティブな iptables ルール。データプレーンに依存 |
| `felix_int_dataplane_failures` | 再試行されるデータプレーン更新の失敗数 |
| `felix_cluster_num_hosts` | クラスター全体のホスト数に関する Felix の値。すべての Felix インスタンスで合計しないこと |
| `typha_connections_accepted` | 受け入れた接続の累積数。現在の接続数ではない |
| `typha_connections_active` | 現在開いているクライアント接続数 |

[Felix](https://docs.tigera.io/calico/latest/reference/felix/prometheus)と[Typha](https://docs.tigera.io/calico/latest/reference/typha/prometheus)のメトリクスリファレンスを参照してください。これらはコンポーネントの健全性/構成に関するメトリクスであり、あらゆる環境に使える拒否パケットカウンターではありません。Felix の健全性エンドポイントはデフォルトで localhost:9099 を使います。Typha を有効にしている場合、健全性エンドポイントには通常 9098 を使います。確認する前に、デプロイ済みのプローブを確認してください。ノート PC 上で `curl localhost` を実行しても、ノードの健全性サーバーは調べられません。

## トラブルシューティング

```bash
kubectl -n calico-system get pods -o wide
kubectl -n calico-system logs -l k8s-app=calico-node -c calico-node --tail=100
kubectl get installations.operator.tigera.io default -o yaml
kubectl get networkpolicies.networking.k8s.io -A
kubectl get networkpolicies.projectcalico.org -A
kubectl get globalnetworkpolicies.projectcalico.org
kubectl get ippools.projectcalico.org -o wide
```

Operator によるインストールでは通常 `calico-system` を使います。直接マニフェストを使う場合は `kube-system` を使うことがあります。Kubernetes と Calico の NetworkPolicy を区別するには、完全修飾された API リソース名を使用してください。`kubectl get nodes ...status.conditions` は Calico のルーティング状態を確認するコマンドではありません。BIRD の状態確認コマンドは BGP が有効な場合にのみ適用できます。また、`calicoctl node status` には適切な Calico ノード環境が必要であり、任意の管理者用ノート PC で実行するものではありません。

| 症状 | 構成を変更する前に調査すること |
|---|---|
| Pod に IP がない | まず IPAM の管理元を特定する。ポリシー専用 EKS では VPC CNI のログ/容量、それ以外では Calico IPAM を確認 |
| ノード間通信の失敗 | ルート、アンダーレイ/ファイアウォールの権限、MTU、選択したカプセル化方式。やみくもにトンネルを有効にすると障害が悪化する場合がある |
| ポリシーの不一致 | エンドポイントラベル、namespace、方向、階層/順序、既存ポリシー、実際のデータプレーン |
| CPU 使用率が高い | トラフィック/ルールの規模、メトリクス/プロファイルの根拠。eBPF への移行は計画的な変更であり、すぐに適用する一般的な解決策ではない |

必要な場合にのみ、リリース成果物を確認し、実際の OS/CPU アーキテクチャを選択したうえで、対応するバージョンの [calicoctl](https://docs.tigera.io/calico/latest/reference/calicoctl/) を使用してください。BGP や Calico IPAM の状態が見当たらないことだけを根拠に、ポリシー専用モードの障害だと判断しないでください。

## 詳細解説の内容

| パート | トピック |
|---|---|
| [1](01-introduction.md) | 概要、プロジェクトの歴史、ラボのセットアップ |
| [2](02-architecture.md) | コンポーネント、データストア、パケットフロー |
| [3](03-networking-modes.md) | カプセル化、ダイレクトルーティング、MTU |
| [4](04-bgp-deep-dive.md) | BGP、ルートリフレクター、外部との統合 |
| [5](05-network-policy.md) | NetworkPolicy、階層、ポリシー設計 |
| [6](06-ebpf-dataplane.md) | eBPF のセットアップ、制限、トラブルシューティング |
| [7](07-advanced-topics.md) | 高度なネットワーキング/セキュリティのトピック |
| [8](08-eks-integration.md) | EKS と VPC CNI の統合 |
| [9](09-operations.md) | 運用と診断 |
| [用語集](glossary.md) | 用語 |

[Calico 入門クイズ](../../quizzes/networking/calico/01-introduction-quiz.md) · [公式ドキュメント](https://docs.tigera.io/calico/latest/about/) · [最新リリース 3.33.1](https://github.com/projectcalico/calico/releases/tag/v3.33.1) · [例で使用するベースライン 3.32.2](https://github.com/projectcalico/calico/releases/tag/v3.32.2)
