# Kubernetesネットワーキング

> **最終更新日**: 2026年12月15日
>
> **固定バージョンの例**: Cilium 1.20.3、Calico Open Source 3.32.2、Flannel 0.28.10、upstream AWS VPC CNI/Helm chart 1.23.2。
>
> **最新リリース情報**: AWSは、Kubernetes 1.31～1.37向けに、EKS管理のVPC CNIアドオン `v1.23.1-eksbuild.1` を掲載しています。Calico 3.33.0は最新のOpen Sourceリリースで、Kubernetes 1.35～1.37でテストされています。固定バージョンの例を変更する前に、リリースノートを確認してください。
>
> これらのバージョンは、組み合わせてテストされたクラスター構成ではありません。インストール前に、各製品のKubernetes／プラットフォーム対応表を確認してください。

## 概要

Kubernetesネットワーキングは、コンテナ化されたアプリケーション間の通信を可能にする中核的なインフラストラクチャ層です。このセクションでは、Kubernetesネットワーキングの基本概念から、AWS EKS環境における高度なCNI（Container Network Interface）ソリューションやネットワーキングパターンまでを扱います。

## 学習パス {#learning-path}

初級コースを終えたら、[上級ネットワーキングパス](expert/README.md)に進み、プロトコルの実践、ルーティングポリシー、EVPN、Linuxのパフォーマンス、クラウド設計、自動化の評価をつなげましょう。まず各ワークブックの環境、エビデンス、復旧基準を確認してください。

Linuxやネットワーキングを初めて学ぶ場合は、[初級コース](beginner/README.md)から始めてください。8つのレッスンで、CLI、アドレス指定、DNS、SSH、ファイアウォール、監視、総合演習をつなげて学べます。以下のパスでは、そこからプロトコル、カーネル、クラスターの実装へと学習を進めます。

プロトコルの概念から始めて観測方法を学び、それをコンテナ、クラスター、クラウドそれぞれの役割につなげます。前提条件を確認して学習の開始点を選び、次に進む前に到達目標で理解度を確かめてください。

| 段階 | 役割 | 前提条件 | 到達目標 | 読む／実践する |
|---|---|---|---|---|
| プロトコル、アドレス指定、HTTP | 用語の基礎を身につける | 基本的なコマンドライン操作 | リクエストを追跡し、アドレス指定、トランスポート、アプリケーションの動作を区別する | ネットワークの基礎 [Part 1](../basics/06-network-fundamentals-part1.md)、[Part 2](../basics/06-network-fundamentals-part2.md)、[Part 3](../basics/06-network-fundamentals-part3.md)、[Part 4](../basics/06-network-fundamentals-part4.md) |
| ネットワーク機器、LAN、WAN | 機器の役割と境界を区別する | プロトコルとアドレス指定の基礎 | スイッチ、ルーター、ファイアウォール、ロードバランサー、VLAN、NAT、WANの種類を説明する | [ネットワークの基礎 Part 5](../basics/06-network-fundamentals-part5.md) · [クイズ](../quizzes/basics/06-network-fundamentals-part5-quiz.md) · さらに学ぶ: [L3スイッチとL4スイッチ](expert/10-l3-l4-switching-load-balancing.md) |
| Linuxソケット、VFS、パケット経路 | APIとカーネルをつなげる | TCP/IPの基礎 | FD、ソケットバッファー、ウィンドウ、キューを区別する | [カーネルネットワーキングスタック](../kernel/02-network-stack.md) |
| Linuxネットワーク診断 | エビデンスを使って仮説を検証する | ソケットとパケット経路の概念 | ソケット、パケット、アプリケーションの観測結果を相互に関連づける | [診断の実践](07-linux-network-diagnostics.md) · [クイズ](../quizzes/networking/07-linux-network-diagnostics-quiz.md) |
| Dockerとコンテナネットワーキング | 名前空間の境界を把握する | Linuxのパケット経路と基本的な診断 | ブリッジネットワーキング、公開ポート、コンテナ名の名前解決を説明する | [コンテナ技術](../basics/03-container-technology.md) |
| Kubernetes Service、DNS、Ingress | クラスターの抽象化を対応づける | コンテナネットワーキング | 名前からServiceを経由してエンドポイントに至る経路を追跡し、Ingressの役割を特定する | [Servicesとネットワーキング](../core/03-services-networking.md) · [ラボ](../labs/core/03-services-networking-lab.md) |
| eBPF、CNI、ポリシー | 実装ごとの責任を比較する | PodとServiceの通信経路 | パケット転送、ポリシー適用、可観測性を区別する | [eBPFの基礎](../basics/05-ebpf-fundamentals.md) · [Cilium](cilium/README.md) · [Calico](calico/README.md) |
| AWSのネットワーク境界とパフォーマンス | モデルをクラウドの通信経路に適用する | CNIの概念と測定スキル | VPC、ノード、AZの境界を特定し、測定値を状況に即して解釈する | [VPC CNI](01-vpc-cni.md) · [AWS Load Balancer Controller](03-aws-lb-controller.md) · [Envoy向けELB](08-elb-for-envoy.md) · [組織横断のVPC接続](05-cross-org-vpc-connectivity.md) · [Podネットワークベンチマーク](06-pod-network-benchmark.md) |
| WAN、ハイブリッド、エッジ | オンプレミス、クラウド、ユーザー間の経路を設計する | ルーティングポリシー、AWSのネットワーク境界 | エビデンスを使ってハイブリッド経路とフェイルオーバーを説明し、CDNが応答する場所とWAFおよびDDoS防御が機能する場所を特定する | [WANとハイブリッド接続](expert/07-wan-hybrid-connectivity.md) · [CDNとエッジ](expert/08-cdn-edge-delivery.md) · [エッジセキュリティ](expert/09-edge-security-waf-ddos.md) · [WAFルールの設計](expert/11-waf-rule-engineering.md) |

## Kubernetesネットワーキングモデル

現在のKubernetesモデルでは、**意図的なネットワーク分離を条件として**、Podがアドレス変換やプロキシを介さずにノード間で直接通信できるPodネットワークが提供されます。kubeletなどのノードエージェントは、自身のノード上にあるPodに到達できなければなりません。特定の接続が成功するかどうかは、引き続きネットワークポリシー、ルーティング、アプリケーションのリスナーによって決まります。

通常のPodは独自のネットワーク名前空間とクラスター全体で一意のアドレスを持ちます。同じPod内のコンテナは、その名前空間とlocalhostを共有します。host-network Podはノードのネットワークを共有し、デュアルスタックやマルチネットワーク構成では、より厳密なアドレスの扱いが必要です。Podを再作成すると異なるIPが割り当てられることがあります。同じPod内でコンテナを再起動しても、ネットワークサンドボックスが必ず再作成されるとは限りません。

| コンポーネント | 役割 |
|---|---|
| Podネットワーク | ワークロードのネットワーク名前空間間のアドレス指定と接続 |
| Service／ディスカバリー | 変化するエンドポイントに対する安定したService名または仮想アドレス |
| Ingress／Gatewayの実装 | 設定された外部向け入口とアプリケーションルーティング |
| ネットワークポリシーエンジン | 選択した実装がサポートするポリシーを適用する |

これらの役割は、パケットが必ず順番にたどる経路を構成するものではありません。Serviceによる変換、L7プロキシ、ワークロードポリシーによって、個々のリクエストがネットワークを通過する方法は変わることがあります。

### Podネットワーキング

Podネットワーキングは、Pod間通信のためのアドレス指定とルートを提供します。以下の図は通常のIPv4 Podを示しています。ここに描かれた接続は、適用されるポリシーとネットワーク制御が通信を許可していることを前提としています。

![2つのノード間における通常のIPv4 Podの直接通信経路の例。接続の可否は、設定されたポリシーとルーティングに左右される。](../.gitbook/assets/en-networking-readme-1.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-readme-1.html)

図のアドレスは、一般的なPodアドレスの例です。意図的な分離やhost-network、マルチネットワーク構成では、それぞれに応じた解釈が必要です。

#### Podネットワーキングの実装方式

| 方式 | 説明 | CNIの例 |
|--------|-------------|-------------|
| **オーバーレイネットワーク** | 既存のネットワーク上にトラフィックをカプセル化する | Flannel VXLAN、Calico VXLAN/IPIP、Cilium VXLAN/Geneve |
| **ネイティブルーティング** | オーバーレイのカプセル化を使わず、基盤ネットワークのルートを使用する | AWS VPC CNI、Calico routing/BGP、Cilium native routing |
| **条件付きカプセル化** | 設定されたトポロジーに応じて、直接経路またはカプセル化を使用する | 前提条件が異なる、Calico／Flannel／Ciliumの対応モード |

### Serviceネットワーキング

Serviceは、通常はPodからなるエンドポイントの論理的な集合と、その集合への到達方法を表します。デフォルトではClusterIPが安定した仮想IPを提供します。headless Serviceはその仮想IPを持たず、ExternalNameはDNS CNAMEマッピングを使用します。Podセレクターを使わずに管理されるエンドポイントを持つServiceも作成できます。

![ClusterIP、NodePort、LoadBalancer、ExternalName Serviceの一般的な公開方式。DNSマッピングとパケット転送を区別している。](../.gitbook/assets/en-networking-readme-2.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-readme-2.html)

これらは一般的な公開方式であり、セキュリティを保証するものではありません。NodePortの範囲とアクセス可能なノードアドレスは設定できます。また、LoadBalancerを内部向けにすることも可能です。ExternalNameはDNSエイリアスを返すだけで、転送プロキシは作成しません。

#### Serviceタイプの特徴

表示されているtargetPortで待ち受ける、`default` 名前空間内の `app: my-app` Podを作成してください。NodePortのデフォルト割り当て範囲は30000～32767で、変更できます。外部から到達できるかどうかは、引き続きアドレス、ルート、アクセス制御に依存します。

LoadBalancerの例では、EC2インスタンスタイプのターゲットと割り当て済みNodePortを使う**AWS Load Balancer Controller**を明示的に選択しています。先に、そのControllerとIAM／サブネットの前提条件を満たしてください。EKS Auto Modeでは別のController／クラスを使用します。ここでのポート443はTCPポートを指定しているだけです。TLSはバックエンドの8443で提供するか、ロードバランサーで別途設定する必要があります。

これらのポートマッピングは、一般的なKubernetes Service APIの例です。AWSが現在文書化しているEKSネイティブの追加ネットワークポリシー要件では、Serviceのポートをコンテナポートと一致させる必要があります。また、`metadata.ownerReferences` を持つController管理のPodを使うと、ポリシーが確実に適用されます。このポリシー実装をテストする前に、例を要件に合わせてください。

```yaml
apiVersion: v1
kind: Service
metadata:
  name: my-service
  namespace: default
spec:
  type: ClusterIP
  selector:
    app: my-app
  ports:
  - protocol: TCP
    port: 80
    targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: my-nodeport-service
  namespace: default
spec:
  type: NodePort
  selector:
    app: my-app
  ports:
  - protocol: TCP
    port: 80
    targetPort: 8080
    nodePort: 30080
---
apiVersion: v1
kind: Service
metadata:
  name: my-loadbalancer-service
  annotations:
    service.beta.kubernetes.io/aws-load-balancer-scheme: internet-facing
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: instance
  namespace: default
spec:
  type: LoadBalancer
  selector:
    app: my-app
  ports:
  - protocol: TCP
    port: 443
    targetPort: 8443
  loadBalancerClass: service.k8s.aws/nlb
  allocateLoadBalancerNodePorts: true
```

### Ingressネットワーキング

Ingressリソースには、Controllerとそのデータプレーンが必要です。このHTTPの例では、`spec.ingressClassName: alb` とIPターゲットを使うAWS LBCを使用します。参照先の `api-v1`、`api-v2`、`web-frontend` Serviceは `default` に存在し、ポート80を公開し、準備完了状態でVPCからルーティング可能なPodエンドポイントを持つ必要があります。必要に応じて、HTTPS／証明書は別途設定してください。インストールとターゲットの前提条件については、[LBCガイド](03-aws-lb-controller.md)を参照してください。

Ingressは、HTTP／HTTPSトラフィックをクラスター内部のServiceにルーティングするルールを定義します。

![Ingressによる論理的なホスト／パスルーティングと、ServiceバックエンドおよびPod。](../.gitbook/assets/en-networking-readme-3.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-readme-3.html)

枠はIngressのデータプレーン機能を表しています。AWS LBCはALBを設定します。アプリケーショントラフィックがControllerの調整プロセスを通過するわけではありません。ターゲットモードによっては、データプレーンはPod IPまたはNodePortに直接到達でき、Service仮想IPを文字どおり追加のホップとして経由するとは限りません。

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: my-ingress
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip
  namespace: default
spec:
  rules:
  - host: api.example.com
    http:
      paths:
      - path: /v1
        pathType: Prefix
        backend:
          service:
            name: api-v1
            port:
              number: 80
      - path: /v2
        pathType: Prefix
        backend:
          service:
            name: api-v2
            port:
              number: 80
  - host: web.example.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: web-frontend
            port:
              number: 80
  ingressClassName: alb
```

## CNI（Container Network Interface）

CNIは、ランタイムがコンテナネットワークを設定するためのインターフェースを標準化します。現在のKubernetesでは、kubeletはCRI経由でPodサンドボックスの操作を要求し、**コンテナランタイムがCNIを管理します**。kubeletによる従来の直接的なCNI管理フラグは、Kubernetes 1.24で削除されました。

### ランタイムとプラグインの役割

| 主体 | 責任 |
|---|---|
| kubelet | コンテナランタイムインターフェース経由で、サンドボックスの作成／削除を要求する |
| コンテナランタイム | ネットワーク設定を選択し、CNIプラグインチェーンを呼び出す |
| CNIプラグイン | 設定を受け取り、ADD／DELなど対応する操作を行い、結果を返す |
| IPAM実装 | アドレスを割り当て／解放する。委譲されたプラグインの場合も、プロバイダー固有のエージェントの一部の場合もある |
| 任意のノードエージェント | プロバイダー固有のルート、ポリシー、IPプール、データパス状態を維持する |

ランタイムはCNIインターフェースを通じてプラグインに設定を渡します。別個の長時間稼働するエージェントやIPAMバイナリが、すべてのプラグインで必須というわけではありません。インターフェースの種類もさまざまです。vethペアは一般的ですが、唯一の実装方法ではありません。

## CNIの比較

| プロジェクト／対象範囲 | ネットワーキングとポリシー | 区別すべき機能と制限 |
|---|---|---|
| **Cilium 1.20.3** | eBPFネットワーキング、該当するL7機能に対するEnvoy、Ciliumネットワークポリシー、Hubble | Linuxワーカーデータプレーン。AMD64／Arm64要件あり。Windows CLIが利用できることは、Windows CNIをサポートすることを意味しない。WireGuard／IPsecとBetaのztunnel mTLSでは対象範囲が異なる。 |
| **Calico Open Source 3.32.2の例、現行版3.33.0** | ルーティング／カプセル化方式、iptables、nftables、eBPFの各オプション、順序付きポリシーTier、ホスト／ワークロードポリシー | Calico 3.33.0はKubernetes 1.35～1.37でテストされています。アップグレード前にリリースノートを確認してください。Linux eBPFやWireGuardデータプレーンが使えないなど、Windowsには別途制限があります。Whisker／Goldmaneによるフロー可観測性はTech Previewとして利用できます。有償機能についてはエディション対応表を確認してください。 |
| **Flannel 0.28.10** | ホストサブネットの割り当てとノード間トランスポート。VXLAN、host-gw、その他のバックエンド | `flanneld` 自体はNetworkPolicyを適用しません。Chartの任意設定 `netpol.enabled` は、SIGsポリシーコントローラーをデプロイします。WireGuardは文書化されたバックエンドで、IPsecは実験的機能です。Windows VXLANには固有の設定／制限があります。 |
| **AWS VPC CNI 1.23.2 upstream／Helmの例、EKSアドオン `v1.23.1-eksbuild.1`** | VPCアドレスの割り当てとEC2 ENI／プレフィックス。対応するLinux EC2ノード上のEKS標準およびAdminネットワークポリシー機能 | AWSは、この管理対象アドオンビルドをKubernetes 1.31～1.37向けに掲載しています。リージョンでの提供状況とクラスターの実際のバージョンを確認してください。EKS Auto Modeは、追加のDNSポリシー機能を備えた管理対象ネットワーキング実装です。Windows、Fargate、カスタムネットワーキング、プレフィックス委譲、複数NICのサポートには、それぞれ異なる条件があります。 |
| **元のWeave Netプロジェクト** | 歴史的なオーバーレイネットワーキング実装 | 元の `weaveworks/weave` リポジトリはアーカイブされています。新しいクラスターで現在も有効な、サポート対象のデフォルトとして説明しないでください。 |

### ポリシー、暗号化、可観測性

- Ciliumは、該当するL7コンポーネントを通じてHTTP／DNSを考慮したポリシーと、クラスター全体／ホストポリシーを提供します。拒否／許可の意味論は、Calicoの順序付きTier APIとは異なります。
- Calico Open Sourceには、階層型ポリシーTierとホストポリシーが含まれます。現行の製品対応表では、アプリケーション層ポリシー、DNS／FQDNポリシー、Cluster MeshはCloud／Enterprise向けです。これらをOpen Source版の機能として暗黙に扱ってはいけません。Calicoが文書化している通信中暗号化にはWireGuardが使われます。
- Amazon EKSは、Auto Modeおよび対応するEC2／VPC CNI環境向けに、`ClusterNetworkPolicy` のAdmin／Baseline制御を提供します。AWSが説明しているDNS／FQDNの `ApplicationNetworkPolicy` 機能は**Auto Mode向け**です。この名称から、現行機能がHTTPメソッド／本文の検査に対応すると解釈してはいけません。
- Flannelの任意のポリシーコントローラーには独自の要件があります。ネットワーキングバックエンドを選択しただけでは、ポリシーの適用は有効になりません。
- ノード間暗号化、認証済みワークロードID、アプリケーションmTLSはそれぞれ異なる制御です。ネットワークフローの可視化も、アプリケーショントレースやプロセス／ファイルの適用制御とは異なります。

### ルーティングとパフォーマンス

CalicoとCiliumはBGPを使ってルートを広報できますが、それだけでマルチクラスターのServiceディスカバリー、ポリシー同期、暗号化が提供されるわけではありません。Flannelのhost-gwは直接ルートを使うため、適切なレイヤー2接続が必要です。オーバーレイではカプセル化とMTUを考慮する必要がありますが、CNIの名称だけから普遍的なパフォーマンス順位を導くことはできません。

以前のスループット値100／98／95／85／80／75%には、再現可能なワークロード、バージョン、測定元がありませんでした。比較可能なハードウェア、カーネル、パケット／リクエストサイズ、同時実行数、暗号化／ポリシー設定、スループット、損失、テールレイテンシを使ってください。別途用意されている[Podベンチマーク](06-pod-network-benchmark.md)には、当時の環境と測定値が引き続き記載されています。

## CNIの選択ガイド

まず必要なルーティング、ポリシー、OS、サポートモデルを選び、その組み合わせをテストしてください。

| 要件 | 評価する方法 |
|---|---|
| 標準的なEKS VPCアドレス指定と、サポート対象のネットワークポリシー | 2つ目のポリシーエンジンを追加する前に、AWS VPC CNI／EKSの機能を評価する。 |
| 順序付きポリシーTier、ホストポリシー、インフラストラクチャ向けBGP | 該当するCalicoエディション／データプレーンと、ルーティングの前提条件を評価する。 |
| Ciliumポリシー、Hubble、選択したメッシュ機能 | Linux／カーネル／プラットフォームとの互換性と、[Ciliumメッシュガイド](../service-mesh/cilium-service-mesh/README.md)を確認する。該当するL7経路ではEnvoyも使われる。 |
| 機能を限定した小規模ネットワーク | 実際の要件に照らして、Flannelのバックエンドと任意のポリシーコントローラーを評価する。 |
| プロセス、システムコール、ファイルへの適用制御 | ネットワークポリシーとは別に、Tetragonなどのランタイムセキュリティコンポーネントを評価する。 |

### EKS管理アドオンの設定

以下は**設定ペイロードの例**であり、同じワークロードにCalicoとVPC CNIのポリシーエンジンを両方インストールする指示ではありません。

```json
{
  "enableNetworkPolicy": "true"
}
```

この設定で文書化されている値の型は、文字列 `"true"` です。既存のKubernetesバージョンと互換性のあるEKSアドオンビルドを選び、そのビルドの設定スキーマを確認してください。

```bash
EKS_REGION=ap-northeast-2
KUBERNETES_MINOR=1.35  # Replace with the existing cluster's minor version
aws eks describe-addon-versions --region "$EKS_REGION" --addon-name vpc-cni \
  --kubernetes-version "$KUBERNETES_MINOR"
: "${VPC_CNI_ADDON_VERSION:?Set the compatible eksbuild version selected from metadata}"
aws eks describe-addon-configuration --region "$EKS_REGION" --addon-name vpc-cni \
  --addon-version "$VPC_CNI_ADDON_VERSION"
```

upstreamの1.23.2というリリース番号と、EKSの `eksbuild` バージョンは異なる識別子です。AWSの現行アドオン表では、Kubernetes 1.31～1.37向けに `v1.23.1-eksbuild.1` が掲載されています。対象リージョンで `describe-addon-versions` を使い、互換性のあるビルドを選択してください。変更を、意図した管理アドオン設定とマージしてください。無条件に `latest` を選んだり、無関係な値を置き換えたりしないでください。サードパーティーのポリシー実装から移行する場合は、既存の適用状態を取り除き、テスト済みのノード／ワークロード移行計画を用意する必要もあります。

## EKSネットワーキングの基礎

### EKSのデフォルトネットワーキングアーキテクチャ

| 場所／コンポーネント | 責任 |
|---|---|
| EKS管理のVPC | AWSが複数のAvailability Zoneにわたって管理対象Kubernetesコントロールプレーンを実行する。 |
| 顧客のクラスターVPC | ワーカーネットワーキング、選択されたサブネット、EKS管理のクロスアカウントENIによって、コントロールプレーンへの設定済み経路が提供される。 |
| 顧客VPC内で選択されたサブネットのALB／NLB | 選択されたパブリックまたは内部向けのアプリケーション入口を提供する。インターネットゲートウェイ／NATゲートウェイは、そのルーティング設定の代替にはならない。 |
| NATゲートウェイまたはプライベートサービスエンドポイント | ワークロード設計で必要となる個別のアウトバウンド経路を提供する。 |

以前の図では、コントロールプレーンが顧客VPC内、ロードバランサーがその外に描かれていました。この図は、ここに示す所有権の境界に置き換えられています。

### コンピューティングモードごとのDNSとネットワーキング

| コンピューティングモード | DNS／コンポーネントの配置 |
|---|---|
| 標準EC2ノード | 通常は設定済みのCoreDNS Deploymentとインストール済みネットワーキングコンポーネントを使用する。置き換える場合は、サポート対象の独自設定が必要。 |
| EKS Auto Modeのみ | CoreDNS、VPC CNI、kube-proxyの各機能は、管理対象ノードのsystemdサービスとして動作する。これらのノードではCoreDNS Deployment／アドオンは不要。 |
| Auto ModeとAuto Mode以外のノードが混在 | Auto Mode以外のノード用にCoreDNS Deploymentを維持する。それらのノードは、別のノード上のAuto Mode DNSサービスを使えない。 |

Auto Modeの最初のDNSリゾルバーはノードローカルです。アップストリームへの転送やコントロールプレーンとの通信では、引き続きネットワークアクセスが必要となる場合があります。DNS関連のすべてのパケットがノード内にとどまる保証ではありません。AWSはAuto Mode向けにAdminポリシーとDNSポリシーの両方を文書化しています。一方、標準EC2 VPC CNIのAdminポリシーには、バージョンと有効化に関する個別の要件があります。

### VPC CNIの仕組み

AWS VPC CNIは、選択したIPAMモードを使って、通常のPodにVPC内でルーティング可能なアドレスを割り当てます。セカンダリIPv4アドレス、委譲プレフィックス、ブランチENI、複数NIC構成では、それぞれ仕組みが異なります。host-network Podはノードのネットワークを共有します。

![EC2 ENIからPodへのセカンダリIPv4アドレス割り当ての例。任意のウォームインターフェースを含む。](../.gitbook/assets/en-networking-readme-9.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-readme-9.html)

これはセカンダリIPモードだけを示しています。ウォームENIは設定可能な割り当て方式であり、すべてのノードが常に正確に1つを予約する必要があるという意味ではありません。プレフィックス委譲、カスタムネットワーキング、ブランチENIには、それぞれ異なる割り当てルールがあります。

#### ENIとIPの上限

| インスタンスタイプ | 最大ENI数 | ENIあたりのIPv4スロット数 | 従来のセカンダリIPによるブートストラップ値 |
|---------------|----------|--------------|------------------------|
| t3.medium | 3 | 6 | 17 |
| t3.large | 3 | 12 | 35 |
| m5.large | 3 | 10 | 29 |
| m5.xlarge | 4 | 15 | 58 |
| m5.2xlarge | 4 | 15 | 58 |
| c5.4xlarge | 8 | 30 | 234 |

これらの値は、VPC CNI 1.23.2のインスタンス上限と従来のmax-Pods表に照らして確認されています。従来の計算式は `ENIs × (IPv4 slots per ENI − 1) + 2` です。これは現在の一般的な推奨値ではありません。プレフィックス委譲、カスタムネットワーキング、ブランチENI、複数のネットワークカードによって、アドレス容量は変わります。Kubernetesのスケジューリングは、kubeletの `maxPods` とリソースによる制約も受けます。EKS管理のノードグループでは、30 vCPU未満のインスタンスの `maxPods` は110、その他は250が上限です。利用可能なIP数だけでこの上限を超えることはできません。

### EKSネットワーキングでの考慮事項

#### IPアドレス管理

**Linux VPC CNI**では、選択したアドオン／Helm／DaemonSetの管理方法を通じて、文書化された環境変数を設定してください。以下はEKSアドオン設定の一部です。従来の `enable-prefix-delegation` を含む `amazon-vpc-cni` ConfigMapでは、Linux IPAMDをこの方法で設定しません。変更を適用するときは、ほかの意図したアドオン値を維持してください。

```json
{
  "env": {
    "ENABLE_PREFIX_DELEGATION": "true",
    "WARM_PREFIX_TARGET": "1"
  }
}
```

または、割り当て全体の下限と空きIPの目標数を調整できます。`MINIMUM_IP_TARGET` または `WARM_IP_TARGET` のいずれかを設定すると、`WARM_PREFIX_TARGET` より優先されます。これらは相互に代替するポリシーであり、独立して加算される4つの目標値ではありません。割り当ては引き続きプレフィックス単位で行われます。Nitroのサポート、IPv4用の連続した `/28` 空間、適切なkubelet Pod上限は、それぞれ別個の前提条件です。

Windowsのプレフィックス割り当ては設定方法が異なります。AWSは `amazon-vpc-cni` ConfigMapの `enable-windows-prefix-delegation` とウォームターゲット用のキーを文書化しています。Linuxの環境変数を設定する手順を、そのままWindowsに適用しないでください。

```json
{
  "env": {
    "ENABLE_PREFIX_DELEGATION": "true",
    "MINIMUM_IP_TARGET": "5",
    "WARM_IP_TARGET": "2"
  }
}
```

#### カスタムネットワーキング

以下のIPv4例では、対象AZおよびVPC内の実際のサブネットIDとセキュリティグループIDが必要です。カスタムネットワーキングを有効にし、各ノードのゾーンラベルを使ってENIConfigを選択してください。ENIConfigのノードアノテーションを明示的に指定した場合は、そのアノテーションがラベルより優先されます。以下の例の名前は、どちらの言語でも同じリージョンを使っています。実際のノードゾーンに置き換えてください。ENIConfigオブジェクトをインストールしただけでは、カスタムネットワーキングは有効になりません。

```json
{
  "env": {
    "AWS_VPC_K8S_CNI_CUSTOM_NETWORK_CFG": "true",
    "ENI_CONFIG_LABEL_DEF": "topology.kubernetes.io/zone"
  }
}
```

```yaml
apiVersion: crd.k8s.amazonaws.com/v1alpha1
kind: ENIConfig
metadata:
  name: ap-northeast-2a
spec:
  securityGroups:
  - sg-0123456789abcdef0
  subnet: subnet-0123456789abcdef0
---
apiVersion: crd.k8s.amazonaws.com/v1alpha1
kind: ENIConfig
metadata:
  name: ap-northeast-2b
spec:
  securityGroups:
  - sg-0123456789abcdef0
  subnet: subnet-fedcba9876543210f
```

## 高度なネットワーキングの概念

以下の項目は、この概要のほかの箇所でも名前が挙がります。詳しい設定手順と実測値は、リンク先の詳細ページに記載されています。このセクションでは、各要素がレイヤーごとにどう異なるか、またそれぞれをどこで使用するかを整理します。

### L2～L7と、ルーターとロードバランサーの違い

「ルーター」と「ロードバランサー」は同じ文に出てくることがよくありますが、それぞれが答える問いは異なります。ルーターは一般に、単一の宛先への経路を1つ選びます。ロードバランサーは、分散アルゴリズムを使って複数の同等な候補からターゲットを1つ選びます。

| レイヤー | 機器／機能 | 判断基準 | Kubernetes／AWSでの対応例 |
|---|---|---|---|
| L2（リンク） | スイッチ、ブリッジ | 宛先MACアドレス | CNIが作成するvethペアとLinuxブリッジ、ENIが公開する仮想NIC |
| L3（ネットワーク） | ルーターまたは透過型アプライアンスの挿入 | ルーティングには宛先IP、アプライアンス選択にはフローの識別情報 | VPCの暗黙的なルーター、TGW。GWLBはIPパケットをカプセル化する |
| L4（トランスポート） | L4ロードバランサー | 接続／フローの識別情報。一般的には5タプル | NLB、kube-proxy（iptables、IPVS、nftables）、独立したeBPF Service実装 |
| L7（アプリケーション） | L7ロードバランサー／リバースプロキシ | リクエストごとのホスト、パス、ヘッダー、プロトコルの認識 | ALB、Ingress／Gateway APIの実装、サービスメッシュのサイドカー（Envoy） |

重要な違いは、**分散の単位**です。L4ロードバランサーは通常、TCP接続または追跡対象のUDPフローごとにターゲットを選択します。L7プロキシは、同じ接続を共有するリクエストを含め、サポート対象のアプリケーションリクエストごとにターゲットを選択できます。GWLBは、アプリケーションリクエストを解析するのではなく、カプセル化されたIPフローをセキュリティアプライアンス間で分散します。フローの固定性は、設定されたタイムアウト、ヘルス状態、フェイルオーバー動作によって決まります。フローが再割り当てや中断を絶対に受けないという保証ではありません。

> 📎 L2／L3のプロトコルレベルの定義については[ネットワークの基礎 Part 1](../basics/06-network-fundamentals-part1.md)、ALB／NLBのターゲットタイプと実際の設定については[AWS Load Balancer Controller](03-aws-lb-controller.md)を参照してください。

### クロスアカウント／VPC接続：TGW、VPC Peering、GWLB、PrivateLink、Lattice

これら5つの接続方式は、レイヤーとトラフィックモデルが異なります。TGW RAM共有、VPC Peering、PrivateLink、TGW Peering、VPC Latticeの実測レイテンシについては、[組織横断のVPC接続](05-cross-org-vpc-connectivity.md)を参照してください。このセクションでは、その比較表に含まれていないGWLBを追加し、5つすべてをレイヤーごとに整理し直します。

| 接続方式 | レイヤー／モデル | 特徴 |
|---|---|---|
| VPC Peering | L3、双方向IPルーティング | 推移的ではない。CIDRが重複するVPC間では設定できない |
| Transit Gateway（TGW） | L3、ハブアンドスポーク型IPルーティング | 1つ以上のTGWルートテーブルに対するアタッチメントの関連付けと伝播を使う。RAM経由でアカウント間共有が可能 |
| Gateway Load Balancer（GWLB） | L3、透過型アプライアンスの挿入 | 元のパケットをGENEVE（UDP 6081）でカプセル化する。VPCエンドポイントサービスのモデルで、コンシューマーのトラフィックをプロバイダーのアプライアンス群に接続する |
| PrivateLink | プライベートエンドポイント接続 | NLBを基盤とするエンドポイントサービスは1つの方式であり、リソースエンドポイントも存在する。コンシューマー側とプロバイダー側のCIDRが重複していてもよい |
| VPC Lattice | アプリケーションおよびリソースのネットワーキング | HTTP／HTTPSサービスはL7ルーティングと任意のIAM認可に対応する。TLSパススルーやリソース構成には異なる機能がある |

GWLBは、Gateway Load Balancer endpointを通じて、ファイアウォールやIDS／IPSなどの検査アプライアンスをIP経路に挿入します。デフォルトでは5つのフィールドを使ってフローの固定性を維持しますが、対応する構成では2つまたは3つのフィールドを使うこともできます。順方向と戻り方向のルート、アプライアンスのヘルス状態、カプセル化時のMTU、NACL、実際のワークロード／アプライアンスのセキュリティグループを検証してください。GWLB自体はALBのようなセキュリティグループを持ちません。また、フローの固定性は障害テストの代わりにはなりません。

セキュリティ設計については、[WAF／オリジン保護](../security/14-waf-edge-api-security.md)、[Palo Alto／Fortinet NGFW](../security/15-ngfw-paloalto-fortinet.md)、[GWLB／GENEVEの経路と障害](../security/16-gwlb-geneve-inspection.md)を参照してください。GWLBEもSGをサポートしません。ターゲットがすべて異常な場合、AWSはフローごとにターゲットを選択し、復旧するまでドロップする動作を説明しており、アプライアンスを直接バイパスすることはありません。タプル数を減らした場合の固定性、クロスゾーン、NAT、TGWのアプライアンスモードを合わせて確認してください。

> 📎 EKS／VPC Latticeの完全な連携（Gateway API Controller、IAM認可、ルーティング）については、[VPC Lattice](02-vpc-lattice.md)を参照してください。

### DNSリゾルバーとルートテーブルの実際の動作

**DNSリゾルバー:** AmazonProvidedDNSは**Route 53 Resolverです**。そのアドレスには、VPCのプライマリIPv4ネットワークアドレスに2を加えたアドレス（`10.0.0.0/16` の場合は `10.0.0.2`）と、`169.254.169.253` が含まれます。Resolverルールに従って、関連付けられたプライベートゾーンとパブリック名を解決します。CoreDNSは通常、設定されたKubernetesクラスターのドメイン（多くの場合 `cluster.local`）を提供します。`kube-dns` はそのService名であり、名前空間やDNSゾーンではありません。外部への転送はCorefileと、DNS Podから見えるリゾルバーファイルに従います。ノードのリゾルバーファイルが変更されずに使われると思い込まず、これらの設定を確認してください。Resolver endpointを使う設計では、インバウンドエンドポイントがオンプレミスからのクエリを受け入れ、アウトバウンドエンドポイントと関連付けられたルールが、選択されたVPCクエリをオンプレミスのDNSに転送します。Auto Modeのノードローカルリゾルバーがあっても、アップストリームへの依存はなくなりません。

**ルートテーブル:** 一般に、VPCのルート評価では最長一致プレフィックスが使用されます。AWSでは、`local` ルートのターゲットを置き換えたり、アプライアンス経由のルーティング用に、サポートされるより具体的なサブネットルートを追加したりできます。`local` が無条件に最も具体的なルートとなるわけではありません。宛先が同じ場合、静的VPCルートは仮想プライベートゲートウェイから伝播されたルートより優先されます。TGWをターゲットとするVPCルートは静的ルートです。TGW内の伝播は、別個のTGWルートテーブルで行われます。ターゲットが無効だと、トラフィックをドロップする `blackhole` エントリーが残る場合があります。宛先だけでなくルートの状態も確認してください。明示的なルートテーブル関連付けがないサブネットでは、VPCのメインルートテーブルが使用されます。

> 📎 TGW／Peeringのルート優先順位と静的ルート設定例については、[組織横断のVPC接続に関する運用上の所見](05-cross-org-vpc-connectivity.md#operational-findings)を参照してください。

### カーネルデータプレーン：iptables、IPVS、eBPF、パケットフィルタリング

LinuxのService転送とネットワークポリシーの適用には、異なる仕組みを使用できます。Netfilterは、iptablesとnftablesが使うパケット経路のフックを提供します。eBPFの実装はXDP、tc、ソケットのフックにアタッチし、そこでServiceの選択を実行できます。これは、eBPFを有効にしたクラスターのすべてのパケットがNetfilterやコネクショントラッキングを迂回するという意味ではありません。経路はCNI、カーネル、ルーティング、機能設定によって異なります。

| 実装 | 配置場所 | 特徴 |
|---|---|---|
| iptables | Netfilterフック上の逐次的なルールチェーン | 評価時間はルール数に比例して増える（O(n)）。長らくkube-proxyのデフォルトモードだった |
| IPVS | カーネルネイティブのL4ロードバランサー。Netfilterの拡張 | ハッシュベースの検索（ほぼO(1)）。Kubernetes 1.35からkube-proxyのモードとして非推奨 |
| nftables | iptablesの後継となるNetfilterのフレームワーク | 1.33からkube-proxyの安定版モード。先にカーネル／CNIとの互換性を確認する |
| eBPF（例：Cilium） | 設定されたXDP、tc、ソケットのフック | kube-proxyのService処理を置き換えられる。独立した実装であり、Netfilter／conntrackの動作は経路ごとに異なる |

実装を切り替えると、カーネルルールやアクティブな接続が残る場合があります。ディストリビューション／CNIの移行手順に従い、必要に応じてワークロードを退避し、クリーンアップにノード再起動が必要な場合に備えて計画してください。kube-proxyをeBPFベースのCNIで置き換える場合も、Serviceトラフィックをめぐって実装が競合しないよう、サポート対象の切り替え順序に従う必要があります。

> 📎 IPVSの非推奨化のスケジュールとnftablesの安定版への移行については、[Kubernetes入門](../basics/04-kubernetes-introduction.md)を参照してください。CiliumによるeBPFベースのkube-proxy置き換えについては[Cilium eBPF](cilium/02-ebpf.md)、CalicoのeBPFデータプレーンと移行手順については[Calico eBPF](calico/06-ebpf-dataplane.md)を参照してください。

### コンピューティング負荷の高いネットワーキング：ENI、EFA、NVLink、光トランシーバー

ENI、EFA、NVLinkは異なる経路で使われます。**ENI**は、1つのAvailability Zone内でEC2インスタンスにアタッチする仮想ネットワークインターフェースです。ルーティングとポリシーが許せば、通常のIPトラフィックでほかのAZや接続されたVPCに到達できます（[VPC CNI](01-vpc-cni.md)を参照）。**EFA**は、互換性のあるMPI／NCCLソフトウェアがlibfabric経由で使用する、OSバイパスデバイスを提供します。**EFAデバイストラフィックはルーティングできず、VPC／AZの境界を越えられません**。EFA-with-ENAインターフェースのENAデバイスを通る通常のIPトラフィックは、引き続きルーティング可能です。EFA-onlyインターフェースにはENAデバイスもIPアドレス指定もありません。**NVLink**は、サポート対象システム内のGPUを接続します。これには、対応するラックスケールのNVLinkドメインも含まれます。EFAに対する固定の高速化を想定せず、選択したハードウェア、集合演算、配置を測定してください。

**光トランシーバー**は、データセンターネットワーキング全般に関する概念です。銅線のDAC（Direct Attach Copper）ケーブルは短距離接続に適し、光モジュールと光ファイバーは別の到達距離や帯域幅の要件に対応します。QSFPとOSFPはモジュールのフォームファクターを示すもので、光メディアを使う保証ではありません。これは一般的な背景知識として扱ってください。特定のAWSワークロードの物理配線を示すものではありません。

> 📎 NVLink／IMEXを考慮したトポロジー対応スケジューリングとGPU Pod配置の例については[AI／MLインフラストラクチャ](../ai-ml/06-ai-infrastructure.md)、EFAのVPC／AZ境界制約と測定値については[組織横断のVPC接続](05-cross-org-vpc-connectivity.md)を参照してください。

### 次世代プロトコルがKubernetesにもたらすもの：HTTP/3、gRPC、QUIC

HTTP/3（RFC 9114）とそのトランスポートであるQUIC（RFC 9000）のプロトコルの仕組みについては、[ネットワークの基礎 Part 2](../basics/06-network-fundamentals-part2.md)と[Part 3](../basics/06-network-fundamentals-part3.md)で説明しています。ここでは、Kubernetesのトラフィック分散に実際に影響する点だけを扱います。

- **gRPCとL4ロードバランサー:** gRPCはHTTP/2接続上でリクエストを多重化します。L4ロードバランサーは通常、確立済みのTCP接続を選択済みのエンドポイントに維持します。そのエンドポイントがプロキシであれば、さらにルーティングを判断できます。Podを追加しただけでは、既存の接続は再分散されません。RPCごとに分散するには、互換性のあるL7プロキシまたはクライアント側のポリシーが必要です。ストリーミングRPCは1回の呼び出しであり、個々のメッセージが独立して負荷分散されるわけではありません。
- **Gateway APIのGRPCRoute:** IngressにはgRPC専用のリソースはありませんが、Gateway APIでは `GRPCRoute` によってService／メソッド単位のルーティングを標準化しています。サポート範囲（対応するヘッダー一致条件の数、再試行ポリシーなど）は実装ごとに異なるため、Controllerのドキュメントを確認してください。
- **HTTP/3／QUICがクラスター内にどこまで届くか:** クライアントとエッジ（CDNやロードバランサー）間でHTTP/3をサポートするかどうかは、クラスター内またはIngressのバックエンド接続でHTTP/3をサポートするかどうかとは別の問題です。多くのIngress／Gateway実装は、バックエンドとの通信にHTTP/1.1またはHTTP/2を引き続き使います。エンドツーエンドのHTTP/3をサポートするかどうかは実装やバージョンごとに異なるため、一般化せず、実際に使っているControllerのドキュメントを確認してください。

## ネットワーキングのサブページ

このセクションでは、以下のトピックについて詳しく説明します。

### [ゼロから学ぶLinuxネットワーキング](beginner/README.md) {#beginner-course}

Linuxやネットワーキングを初めて学ぶ場合は、[初級コース](beginner/README.md)から始めてください。8つのレッスンで、CLI、アドレス指定、DNS、SSH、ファイアウォール、監視、総合演習をつなげて学べます。以下のパスでは、そこからプロトコル、カーネル、クラスターの実装へと学習を進めます。

### [上級ネットワーキングパス](expert/README.md) {#expert-course}

初級コースを終えたら、[上級ネットワーキングパス](expert/README.md)に進み、プロトコルの実践、ルーティングポリシー、EVPN、Linuxのパフォーマンス、クラウド設計、自動化の評価をつなげましょう。まず各ワークブックの環境、エビデンス、復旧基準を確認してください。

### [Linuxネットワーク診断の実践](07-linux-network-diagnostics.md) {#linux-network-diagnostics}

CNIの実装を学ぶ前に、[カーネルソケットとパケット経路の概念](../kernel/02-network-stack.md)を実際の観測結果と結びつけましょう。[診断クイズ](../quizzes/networking/07-linux-network-diagnostics-quiz.md)で、解釈を確認してください。

### [VPC CNI](01-vpc-cni.md)
通常のPodにVPCアドレスを割り当てるEKSネットワーキングと、モードごとのIPAM／ポリシーの前提条件。

### [Cilium詳細解説](cilium/README.md)
高性能なeBPFベースのCNIソリューションです。L7ネットワークポリシー、Service Mesh、可観測性（Hubble）などの高度な機能を提供します。

### [Calico詳細解説](calico/README.md)
広く使われているCNIの1つです。強力なネットワークポリシー、BGPサポート、エンタープライズ機能を備えます。概要、アーキテクチャ、ネットワーキングモード、BGP詳細、NetworkPolicy、eBPF、高度なトピック、EKSとの統合、運用ガイドを扱います。

### [VPC Lattice](02-vpc-lattice.md)
AWS管理のアプリケーションネットワーキングサービスです。VPC間、アカウント間のサービス間通信を実現します。

### [AWS Load Balancer Controller](03-aws-lb-controller.md)
Kubernetes ServiceおよびIngressとAWS ELB（ALB／NLB）を統合します。

### [Gateway API](04-gateway-api.md)
次世代のKubernetes Ingress APIです。リソースモデルを標準化し、ロールベースで設定できます。

### [Podネットワークベンチマーク](06-pod-network-benchmark.md)
EKSで、同一ノード、同一AZ、AZ間のPod間RTT、HTTPレイテンシ、スループットを測定します。DNSの `ndots:5` によるクエリ増幅も扱います。

## ネットワークのトラブルシューティング

### よくある問題と解決方法

#### Pod間通信の失敗

```bash
NAMESPACE=default
POD_NAME=iperf-client  # An existing diagnostic Pod with nslookup/curl
SERVICE_NAME=my-service
kubectl -n "$NAMESPACE" get pods -o wide
kubectl -n "$NAMESPACE" exec "$POD_NAME" -- nslookup "$SERVICE_NAME"
kubectl -n "$NAMESPACE" exec "$POD_NAME" -- \
  curl --connect-timeout 3 --max-time 5 -v "http://$SERVICE_NAME:80/"
kubectl -n kube-system logs -l k8s-app=aws-node -c aws-node --tail=100
kubectl -n kube-system logs -l k8s-app=cilium -c cilium-agent --tail=100
```

指定したツールがある既存のPodから診断を実行してください。クラスターにインストールされているCNIだけを対象にしてください。Auto Modeのシステムサービスは、これらのDaemonSetとは異なります。DNSの成功、TCPでの到達可能性、アプリケーションからのHTTP応答は、それぞれ異なる確認項目です。ICMPがブロックされている場合や追加の権限が必要な場合もあるため、pingの失敗だけではTCP Serviceに到達できないとは証明できません。

#### Serviceに到達できない

```bash
NAMESPACE=default
SERVICE_NAME=my-service
kubectl -n "$NAMESPACE" get service "$SERVICE_NAME" -o yaml
kubectl -n "$NAMESPACE" get endpointslices \
  -l "kubernetes.io/service-name=$SERVICE_NAME" -o yaml
kubectl -n kube-system logs -l k8s-app=kube-proxy --tail=100
```

現在のエンドポイント診断にはEndpointSliceを使ってください。Serviceセレクター、targetPort、エンドポイントの準備状態、アドレスファミリー、該当するポリシーを確認します。Service転送を実際に担当するコンポーネントがkube-proxyである場合のみ、そのログを確認してください。eBPFによる置き換えやAuto Modeでは、それぞれに対応した診断が必要です。

#### Network Policyのデバッグ

```bash
kubectl get networkpolicies.networking.k8s.io -A
kubectl -n kube-system exec ds/cilium -c cilium-agent -- cilium-dbg policy get
kubectl -n kube-system exec ds/cilium -c cilium-agent -- cilium-dbg endpoint list
# For a Calico installation using its standard CRD datastore:
kubectl get networkpolicies.crd.projectcalico.org -A
kubectl get globalnetworkpolicies.crd.projectcalico.org
```

Ciliumのコマンドは、DaemonSet参照で選択される1つのAgentを調べます。インシデントの追跡時は、影響を受けているノードのAgentを選択してください。Calico native APIを使うインストールでは、異なるAPIグループが公開される場合があります。インストール環境で提供されているリソースを確認してください。Kubernetes、Calico、AWS拡張ポリシーはそれぞれ別のリソースで、優先順位も異なる場合があります。

### ネットワークパフォーマンスのテスト

この範囲を限定したTCP演習では、パブリッシャーが固定したNetshoot v0.16のイメージインデックスを使用します。これにはLinux AMD64およびArm64のイメージが含まれ、Dockerfileには `iperf3` が含まれています。TCP 5201が許可されたテスト環境で、これらのPodを作成してください。これは例示用のワークロードであり、CNI間の測定比較ではありません。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: iperf-server
  namespace: default
  labels:
    app: iperf-server
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  nodeSelector:
    kubernetes.io/os: linux
  containers:
  - name: netshoot
    image: nicolaka/netshoot:v0.16@sha256:b09d9b21381f47a79b3cbcb30da25266dc17186ea00ae65e99fdc51396f48e70
    command:
    - iperf3
    - -s
    workingDir: /tmp
    resources:
      requests:
        cpu: 100m
        memory: 64Mi
      limits:
        cpu: 500m
        memory: 256Mi
    securityContext:
      runAsNonRoot: true
      runAsUser: 1000
      allowPrivilegeEscalation: false
      capabilities:
        drop:
        - ALL
      seccompProfile:
        type: RuntimeDefault
    ports:
    - containerPort: 5201
      protocol: TCP
---
apiVersion: v1
kind: Pod
metadata:
  name: iperf-client
  namespace: default
  labels:
    app: iperf-client
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  nodeSelector:
    kubernetes.io/os: linux
  containers:
  - name: netshoot
    image: nicolaka/netshoot:v0.16@sha256:b09d9b21381f47a79b3cbcb30da25266dc17186ea00ae65e99fdc51396f48e70
    command:
    - sleep
    - '3600'
    workingDir: /tmp
    resources:
      requests:
        cpu: 100m
        memory: 64Mi
      limits:
        cpu: 500m
        memory: 256Mi
    securityContext:
      runAsNonRoot: true
      runAsUser: 1000
      allowPrivilegeEscalation: false
      capabilities:
        drop:
        - ALL
      seccompProfile:
        type: RuntimeDefault
```

```bash
kubectl -n default wait --for=condition=Ready pod/iperf-server pod/iperf-client --timeout=120s
IPERF_SERVER_IP="$(kubectl -n default get pod iperf-server -o jsonpath='{.status.podIP}')"
test -n "$IPERF_SERVER_IP"
kubectl -n default exec iperf-client -- iperf3 -c "$IPERF_SERVER_IP" -t 10 -b 10M
```

クライアントは1時間スリープし、コマンドは提示トラフィックを10秒間、10 Mbit/sに制限します。このテストで確認できるのは選択された経路であり、最大スループットではありません。結果を解釈する前に、実際のPod／ノード／AZの配置、リソース上限、ポリシーを記録してください。WindowsノードにはWindows用のツールを選んでください。終了後は、自分が作成したテストリソースだけを削除してください。

これらの単体診断Podは接続テスト用です。EKSネイティブのネットワークポリシー適用をテストする場合は、DeploymentまたはJobが管理するPodを使い、文書化されたService／コンテナポート要件に従ってください。

## ベストプラクティス

### 1. IPアドレスの計画

- 十分な広さのCIDRブロックを設計する
- PodネットワークとServiceネットワークを分離する
- 将来の拡張を考慮してサブネットを設計する

### 2. ネットワークポリシーの適用

この例を使用する前に、分離対象の `networking-demo` 名前空間を作成してください。このポリシーは、その名前空間のすべてのPodを選択し、標準のKubernetes NetworkPolicyの意味論に従ってIngressとEgressの両方を分離します。必要なDNSおよびアプリケーションの通信には、明示的な許可ルールが必要です。ポリシーを適用するには、対応するポリシーエンジンが必要です。追加のクラスター／AdminポリシーAPIによって優先順位が変わることがあります。このマニフェスト1つだけでは、完全なゼロトラストアーキテクチャにはなりません。

- デフォルト拒否ポリシーを適用する（ゼロトラスト）
- 必要なトラフィックだけを明示的に許可する
- 名前空間を分離する

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: networking-demo
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  - Egress
```

### 3. パフォーマンスの最適化

- ワークロードに合ったCNIを選択する
- MTUを最適化する
- カーネルパラメーターを調整する

### 4. セキュリティ強化

- サポートされているトランスポート暗号化を選択し、どのトラフィックが対象になるかを確認する。
- 必要に応じてワークロード／アプリケーションのIDとmTLSを設定し、DNS／IPベースの許可リストとは別に扱う。
- ポリシー、証明書、アクセス制御の変更を定期的に見直す。

### 5. 可観測性の確保

- ネットワークメトリクスを収集する
- フローログを有効にする
- 分散トレーシングを導入する

## 次のステップ

[初級コース](beginner/README.md)を終えたら、[カーネルネットワーキングスタック](../kernel/02-network-stack.md)、続いて[Linuxネットワーク診断の実践](07-linux-network-diagnostics.md)とその[クイズ](../quizzes/networking/07-linux-network-diagnostics-quiz.md)に進んでください。[学習パス](#learning-path)では、これらの基礎をコンテナとServiceにつなげてから、以下のCNIとAWSのトピックに進みます。

1. [VPC CNI](01-vpc-cni.md) - EKSのデフォルトCNI
2. [Cilium詳細解説](cilium/README.md) - eBPFベースのネットワーキング
3. [Calico詳細解説](calico/README.md) - ルーティング、ポリシー、データプレーン
4. [VPC Lattice](02-vpc-lattice.md) - AWS管理のネットワーキング
5. [AWS Load Balancer Controller](03-aws-lb-controller.md) - ELBとの統合
6. [Gateway API](04-gateway-api.md) - 次世代Ingress
7. [組織横断のVPC接続](05-cross-org-vpc-connectivity.md) - AWS OrganizationsをまたぐVPC接続（現場で検証済み）
8. [Podネットワークベンチマーク](06-pod-network-benchmark.md) - ノード／AZ境界ごとのレイテンシとスループットの測定

---

## 参考資料

- [Kubernetesネットワークモデル](https://kubernetes.io/docs/concepts/services-networking/)
- [Kubernetes Services](https://kubernetes.io/docs/concepts/services-networking/service/)
- [コンテナランタイムとCNI](https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/network-plugins/)
- [Kubernetes NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [CNI仕様](https://raw.githubusercontent.com/containernetworking/cni/main/SPEC.md)
- [Calicoの製品エディション](https://docs.tigera.io/calico/latest/about)
- [Calico Open Source 3.33.0リリース](https://github.com/projectcalico/calico/releases/tag/v3.33.0)
- [CalicoのポリシーTier](https://docs.tigera.io/calico/latest/network-policy/policy-tiers/tiered-policy)
- [Calico Whiskerのフローログ](https://docs.tigera.io/calico/latest/observability/view-flow-logs)
- [CalicoのWindowsに関する制限](https://docs.tigera.io/calico/latest/getting-started/kubernetes/windows-calico/limitations)
- [Flannel 0.28.10のネットワーキングとポリシー](https://raw.githubusercontent.com/flannel-io/flannel/v0.28.10/README.md)
- [Flannelバックエンド](https://raw.githubusercontent.com/flannel-io/flannel/v0.28.10/Documentation/backends.md)
- [元のWeaveリポジトリの状況](https://api.github.com/repos/weaveworks/weave)
- [AWS VPC CNI 1.23.2](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/README.md)
- [Amazon EKSの最新VPC CNIアドオンバージョン](https://docs.aws.amazon.com/eks/latest/userguide/managing-vpc-cni.html)
- [EKSネットワークポリシーの設定](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy-configure.html)
- [EKSの標準ネットワークポリシーとAdminネットワークポリシー](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)
- [EKSのプレフィックス委譲とmaxPods](https://docs.aws.amazon.com/eks/latest/userguide/cni-increase-ip-addresses-procedure.html)
- [EKS AdminポリシーとDNSポリシーのデプロイモデル](https://aws.amazon.com/blogs/containers/enhance-amazon-eks-network-security-posture-with-dns-and-admin-network-policies/)
- [EKS Auto Modeのネットワーキング](https://docs.aws.amazon.com/eks/latest/userguide/auto-networking.html)
- [EKSアドオンの要件](https://docs.aws.amazon.com/eks/latest/userguide/workloads-add-ons-available-eks.html)
- [EKSコントロールプレーンのアーキテクチャ](https://docs.aws.amazon.com/eks/latest/best-practices/control-plane.html)
- [Netshoot v0.16のイメージメタデータ](https://hub.docker.com/v2/repositories/nicolaka/netshoot/tags/v0.16)
- [Netshoot v0.16のDockerfile](https://raw.githubusercontent.com/nicolaka/netshoot/v0.16/Dockerfile)
- [Tetragonランタイムセキュリティ](https://tetragon.io/docs/overview/)
- [AWS LBC 3.6のNLB設定](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/v3.6.0/docs/guide/service/nlb.md)
- [AWS LBC 3.6のIngress設定](https://github.com/kubernetes-sigs/aws-load-balancer-controller/blob/v3.6.0/docs/guide/ingress/annotations.md)
- [Gateway Load Balancerの概念](https://docs.aws.amazon.com/vpc/latest/privatelink/gateway-load-balancers.html)
- [GENEVEカプセル化（RFC 8926）](https://www.rfc-editor.org/rfc/rfc8926)
- [VPC DNSリゾルバー](https://docs.aws.amazon.com/vpc/latest/userguide/vpc-dns.html)
- [Route 53 Resolverのエンドポイントとルール](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/resolver.html)
- [VPCルートテーブルの評価順序](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Route_Tables.html)
- [ローカルルートと、より具体的なサブネットルート](https://docs.aws.amazon.com/vpc/latest/userguide/subnet-route-tables.html)
- [静的ルートと伝播されたルートの優先順位](https://docs.aws.amazon.com/vpc/latest/userguide/route-tables-priority.html)
- [AmazonProvidedDNSのアドレスと動作](https://docs.aws.amazon.com/vpc/latest/userguide/AmazonDNS-concepts.html)
- [GWLBのフロー固定性とフェイルオーバー](https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/edit-target-group-attributes.html)
- [Kubernetes Serviceの仮想IPとkube-proxyのモード](https://kubernetes.io/docs/reference/networking/virtual-ips/)
- [CoreDNSのService名と転送設定](https://kubernetes.io/docs/tasks/administer-cluster/dns-custom-nameservers/)
- [PrivateLinkのリソースエンドポイント](https://docs.aws.amazon.com/vpc/latest/privatelink/privatelink-access-resources.html)
- [Netfilter／iptablesプロジェクトのドキュメント](https://www.netfilter.org/documentation/index.html)
- [EC2 Elastic Fabric Adapter](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/efa.html)
- [QUICトランスポートプロトコル（RFC 9000）](https://www.rfc-editor.org/rfc/rfc9000)
- [HTTP/3（RFC 9114）](https://www.rfc-editor.org/rfc/rfc9114)
- [HTTP/2上のgRPCとロードバランシング](https://grpc.io/blog/grpc-load-balancing/)
- [Gateway APIのGRPCRoute](https://gateway-api.sigs.k8s.io/guides/user-guides/grpc-routing/)
