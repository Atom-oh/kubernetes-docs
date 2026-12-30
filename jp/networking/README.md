# Kubernetesネットワーキング

> **最終更新日**: 2026年12月15日
>
> **固定バージョンの例**: Cilium 1.20.3、Calico Open Source 3.32.2、Flannel 0.28.10、upstream AWS VPC CNI/Helm chart 1.23.2。
>
> **最新リリース情報**: AWSは、Kubernetes 1.31～1.37向けに、EKS管理のVPC CNIアドオン `v1.23.1-eksbuild.1` を掲載しています。Calico 3.33.0は最新のOpen Sourceリリースで、Kubernetes 1.35～1.37でテストされています。固定バージョンの例を変更する前に、リリースノートを確認してください。
>
> これらのバージョンは、組み合わせてテストされたクラスター構成ではありません。インストール前に、各製品のKubernetes／プラットフォーム互換性マトリクスを確認してください。

## 概要

Kubernetesネットワーキングは、コンテナ化されたアプリケーション間の通信を可能にする中核的なインフラストラクチャ層です。このセクションでは、Kubernetesネットワーキングの基本概念から、AWS EKS環境における高度なCNI（Container Network Interface）ソリューションやネットワークパターンまでを扱います。

## 学習パス {#learning-path}

初級コースを終えたら、[上級ネットワーキングパス](expert/README.md)に進み、プロトコルプロジェクト、ルーティングポリシー、EVPN、Linuxのパフォーマンス、クラウド設計、自動化の評価をつなげて学びましょう。まず各ワークブックの環境、証拠、復旧基準を確認してください。

Linuxまたはネットワーキングが初めてなら、[初級コース](beginner/README.md)から始めてください。8つのレッスンで、CLI、アドレス指定、DNS、SSH、ファイアウォール、モニタリング、総合課題を学びます。以下のパスでは、その基礎をプロトコル、カーネル、クラスター実装へと発展させます。

プロトコルの概念から観測へと進み、コンテナ、クラスター、クラウドにおける責任と結び付けてください。前提条件を参考に学習の入口を選び、次に進む前に到達目標で理解度を確認しましょう。

| 段階 | 役割 | 前提条件 | 到達目標 | 読む／練習する内容 |
|---|---|---|---|---|
| プロトコル、アドレス指定、HTTP | 用語の基礎を身に付ける | 基本的なコマンドライン操作 | リクエストを追跡し、アドレス指定、トランスポート、アプリケーションの各動作を区別する | ネットワークの基礎 [第1部](../basics/06-network-fundamentals-part1.md)、[第2部](../basics/06-network-fundamentals-part2.md)、[第3部](../basics/06-network-fundamentals-part3.md)、[第4部](../basics/06-network-fundamentals-part4.md) |
| ネットワーク機器、LAN、WAN | 機器の役割と境界を区別する | プロトコルとアドレス指定の基礎 | スイッチ、ルーター、ファイアウォール、ロードバランサー、VLAN、NAT、WANの種類を説明する | [ネットワークの基礎 第5部](../basics/06-network-fundamentals-part5.md) · [クイズ](../quizzes/basics/06-network-fundamentals-part5-quiz.md) · さらに学ぶ: [L3／L4スイッチング](expert/10-l3-l4-switching-load-balancing.md) |
| Linuxソケット、VFS、パケット経路 | APIとカーネルを結び付ける | TCP/IPの基礎 | FD、ソケットバッファー、ウィンドウ、キューを区別する | [カーネルネットワーキングスタック](../kernel/02-network-stack.md) |
| Linuxネットワーク診断 | 証拠に基づいて仮説を検証する | ソケットとパケット経路の概念 | ソケット、パケット、アプリケーションの観測結果を関連付ける | [診断の演習](07-linux-network-diagnostics.md) · [クイズ](../quizzes/networking/07-linux-network-diagnostics-quiz.md) |
| Dockerとコンテナネットワーキング | 名前空間の境界を把握する | Linuxのパケット経路と基本的な診断 | ブリッジネットワーキング、公開ポート、コンテナ名解決を説明する | [コンテナ技術](../basics/03-container-technology.md) |
| Kubernetes Service、DNS、Ingress | クラスターの抽象化を対応付ける | コンテナネットワーキング | Serviceを介して名前からエンドポイントまでをたどり、Ingressの役割を特定する | [Serviceとネットワーキング](../core/03-services-networking.md) · [ラボ](../labs/core/03-services-networking-lab.md) |
| eBPF、CNI、ポリシー | 実装上の責任を比較する | PodとServiceの経路 | パケット転送、ポリシー適用、可観測性を区別する | [eBPFの基礎](../basics/05-ebpf-fundamentals.md) · [Cilium](cilium/README.md) · [Calico](calico/README.md) |
| AWSのネットワーク境界とパフォーマンス | このモデルをクラウドの経路に適用する | CNIの概念と測定スキル | VPC、ノード、AZの境界を特定し、測定値を文脈に沿って解釈する | [VPC CNI](01-vpc-cni.md) · [AWS Load Balancer Controller](03-aws-lb-controller.md) · [Envoy向けELB](08-elb-for-envoy.md) · [組織間VPC接続](05-cross-org-vpc-connectivity.md) · [Podネットワークベンチマーク](06-pod-network-benchmark.md) · [AWS IPv6とVPC接続](09-aws-ipv6-vpc-part1.md) |
| WAN、ハイブリッド、エッジ | オンプレミス、クラウド、ユーザー間の経路を設計する | ルーティングポリシー、AWSのネットワーク境界 | 証拠に基づいてハイブリッド経路とフェイルオーバーを説明し、CDNが応答する場所とWAF／DDoS防御が機能する場所を把握する | [WANとハイブリッド接続](expert/07-wan-hybrid-connectivity.md) · [CDNとエッジ](expert/08-cdn-edge-delivery.md) · [エッジセキュリティ](expert/09-edge-security-waf-ddos.md) · [WAFルールの設計](expert/11-waf-rule-engineering.md) |

## Kubernetesネットワーキングモデル

現在のKubernetesモデルでは、**意図的なネットワーク分離を行っている場合を除き**、Podがアドレス変換やプロキシを介さず、ノードをまたいで直接通信できるPodネットワークが提供されます。kubeletなどのノードエージェントは、自ノード上のPodに到達できなければなりません。ネットワークポリシー、ルーティング、アプリケーションのリスナーによって、特定の接続が成功するかどうかは引き続き決まります。

通常のPodはそれぞれ独自のネットワーク名前空間とクラスター全体で一意のアドレスを持ちます。同じPod内のコンテナは、その名前空間とlocalhostを共有します。Host-network Podはノードのネットワークを共有し、デュアルスタックやマルチネットワーク構成では、より厳密なアドレスの取り扱いが必要です。Podを再作成すると異なるIPが割り当てられることがあります。同じPod内でコンテナを再起動しても、必ずしもネットワークサンドボックスが再作成されるとは限りません。

| コンポーネント | 役割 |
|---|---|
| Podネットワーク | ワークロードのネットワーク名前空間間のアドレス指定と接続 |
| Service／ディスカバリー | 変化するエンドポイントに対して安定したサービス名または仮想アドレスを提供する |
| Ingress／Gateway実装 | 設定された外部からの入口とアプリケーションルーティング |
| ネットワークポリシーエンジン | 選択した実装でサポートされるポリシーを適用する |

これらの役割は、必ずしもパケットが順番に通過する経路を構成するわけではありません。Serviceによる変換、L7プロキシ、ワークロードポリシーによって、特定のリクエストがネットワークを通過する方法は変わることがあります。

### Podネットワーキング

Podネットワーキングは、Pod間通信に必要なアドレスとルートを提供します。以下の図は通常のIPv4 Podを示しています。接続が可能であるという想定は、適用されるポリシーとネットワーク制御がそれを許可している場合に限られます。

![2つのノードをまたぐ通常のIPv4 Pod間の直接経路を示す図。接続の可否は設定されたポリシーとルーティングに依存する。](../.gitbook/assets/en-networking-readme-1.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-readme-1.html)

アドレスは、通常のPodに使用される例示的なものです。意図的な分離やhost-network／マルチネットワーク構成では、それぞれの構成に応じて解釈する必要があります。

#### Podネットワーキングの実装方式

| 方式 | 説明 | CNIの例 |
|--------|-------------|-------------|
| **オーバーレイネットワーク** | 既存ネットワーク上にトラフィックをカプセル化する | Flannel VXLAN、Calico VXLAN/IPIP、Cilium VXLAN/Geneve |
| **ネイティブルーティング** | オーバーレイによるカプセル化を使わず、基盤ネットワークのルートを利用する | AWS VPC CNI、Calico routing/BGP、Cilium native routing |
| **条件付きカプセル化** | 設定されたトポロジーに応じて、直接経路またはカプセル化を使用する | Calico／Flannel／Ciliumの対応モード。前提条件はそれぞれ異なる |

### Serviceネットワーキング

Serviceは、論理的なエンドポイントの集合（通常はPod）と、その集合へのアクセス方法を定義します。ClusterIPはデフォルトで安定した仮想IPを提供します。Headless Serviceはその仮想IPを持たず、ExternalNameはDNSのCNAMEマッピングを使用します。Podセレクターを使わずにエンドポイントを管理するServiceもあります。

![ClusterIP、NodePort、LoadBalancer、ExternalName Serviceの一般的な公開方式。DNSマッピングとパケット転送を区別して示す。](../.gitbook/assets/en-networking-readme-2.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-readme-2.html)

これらは一般的な公開方式であり、セキュリティを保証するものではありません。NodePortの範囲とアクセス可能なノードアドレスは設定できます。LoadBalancerを内部向けにすることもできます。ExternalNameはDNSエイリアスを返すだけで、転送プロキシを作成しません。

#### Serviceタイプの特性

`default` 名前空間に一致する `app: my-app` Podを作成し、表示されているtargetPortでリッスンさせてください。NodePortのデフォルト割り当て範囲は30000～32767で、変更できます。外部から到達できるかどうかは、アドレス、ルート、アクセス制御にも依存します。

LoadBalancerの例では、EC2インスタンスタイプのターゲットと割り当て済みNodePortを使用する **AWS Load Balancer Controller** を明示的に選択しています。まず、そのコントローラーとIAM／サブネットの前提条件をインストールして設定してください。EKS Auto Modeでは別のコントローラー／クラスを使用します。ここでポート443を指定しているのはTCPポートの選択にすぎません。TLSはバックエンドの8443で提供するか、ロードバランサー側で別途設定する必要があります。

これらのポートマッピングは、一般的なKubernetes Service APIを例示しています。AWSが現在文書化しているEKSネイティブのネットワークポリシーには、追加要件があります。Serviceのポートはコンテナポートと一致している必要があり、`metadata.ownerReferences` を持つコントローラー管理のPodを使うと、確実に適用できます。そのポリシー実装をテストする前に、例をこれらの要件に合わせてください。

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

Ingressリソースには、コントローラーとそのデータプレーンが必要です。このHTTPの例では、`spec.ingressClassName: alb` とIPターゲットを使用するAWS LBCを使います。参照先の `api-v1`、`api-v2`、`web-frontend` Serviceが `default` に存在し、ポート80を公開していて、準備完了状態にあり、VPCからルーティング可能なPodエンドポイントを持つ必要があります。HTTPS／証明書が必要な場合は、別途設定してください。インストールとターゲットの前提条件については、[LBCガイド](03-aws-lb-controller.md)を参照してください。

Ingressは、HTTP／HTTPSトラフィックをクラスター内部のServiceにルーティングするルールを定義します。

![Ingressによるホスト／パスの論理ルーティングからServiceバックエンドとPodへの経路。](../.gitbook/assets/en-networking-readme-3.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-readme-3.html)

この枠はIngressのデータプレーン機能を表しています。AWS LBCはALBを構成します。アプリケーショントラフィックがコントローラーの調整処理を通過するわけではありません。ターゲットモードによっては、Serviceの仮想IPを文字どおり追加のホップとして通過せずに、データプレーンがPod IPまたはNodePortに到達する場合があります。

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

CNIは、ランタイムがコンテナネットワークを構成するためのインターフェースを標準化します。現在のKubernetesでは、kubeletはCRIを介してPodサンドボックスの操作を要求し、**コンテナランタイムがCNIを管理します**。kubeletがCNIを直接管理するための旧フラグはKubernetes 1.24で削除されました。

### ランタイムとプラグインの役割

| 担当者 | 責任 |
|---|---|
| kubelet | コンテナランタイムインターフェースを介して、サンドボックスの作成／削除を要求する |
| コンテナランタイム | ネットワーク構成を選択し、CNIプラグインチェーンを呼び出す |
| CNIプラグイン | 構成を受け取り、ADD／DELなどのサポートされる操作を実行して、結果を返す |
| IPAM実装 | アドレスを割り当て／解放する。委譲されたプラグインの場合も、プロバイダー固有のエージェントの一部の場合もある |
| オプションのノードエージェント | プロバイダー固有のルート、ポリシー、IPプール、データプレーンの状態を維持する |

ランタイムはCNIインターフェースを介してプラグインに構成を渡します。すべてのプラグインで、別個の常駐エージェントやIPAMバイナリーが必須というわけではありません。インターフェースの種類もさまざまです。vethペアは一般的ですが、それだけが実装方法ではありません。

## CNIの比較

| プロジェクト／範囲 | ネットワーキングとポリシー | 区別すべき機能と制限 |
|---|---|---|
| **Cilium 1.20.3** | eBPFネットワーキング。該当するL7機能にはEnvoyを使用。CiliumネットワークポリシーとHubble | Linuxワーカーデータプレーン。AMD64／Arm64要件あり。Windows CLIが利用可能でも、Windows CNIをサポートすることにはなりません。WireGuard／IPsecとBetaのztunnel mTLSでは対象範囲が異なります。 |
| **Calico Open Source 3.32.2の例、現行版は3.33.0** | ルーティング／カプセル化方式、iptables、nftables、eBPFの各オプション、順序付きポリシー階層、ホスト／ワークロードポリシー | Calico 3.33.0はKubernetes 1.35～1.37でテストされています。アップグレード前にリリースノートを確認してください。Windowsには個別の制限があり、LinuxのeBPFやWireGuardデータプレーンは利用できません。Whisker／Goldmaneによるフローの可観測性はTech Previewとして利用できます。有償機能についてはエディション別マトリクスを確認してください。 |
| **Flannel 0.28.10** | ホストサブネット割り当てとノード間通信。VXLAN、host-gwなどのバックエンド | `flanneld` 自体はNetworkPolicyを適用しません。Chartのオプション `netpol.enabled` はSIGsのポリシーコントローラーをデプロイします。WireGuardは文書化されたバックエンドで、IPsecは実験的です。Windows VXLANには固有の設定／制限があります。 |
| **AWS VPC CNI 1.23.2のupstream／Helmの例、EKSアドオンは `v1.23.1-eksbuild.1`** | VPCアドレスの割り当てとEC2 ENI／プレフィックス。サポートされるLinux EC2ノードにおけるEKS標準およびAdminネットワークポリシー機能 | AWSはこのマネージドアドオンのビルドをKubernetes 1.31～1.37向けに掲載しています。リージョンで利用可能か、クラスターの実際のバージョンを確認してください。EKS Auto Modeは、DNSポリシー機能も備えたマネージドネットワーキング実装です。Windows、Fargate、カスタムネットワーキング、プレフィックス委譲、マルチNICのサポートにはそれぞれ個別の条件があります。 |
| **元のWeave Netプロジェクト** | 歴史的なオーバーレイネットワーキング実装 | 元の `weaveworks/weave` リポジトリはアーカイブされています。新しいクラスターでアクティブにサポートされる標準の選択肢として説明しないでください。 |

### ポリシー、暗号化、可観測性

- Ciliumは、該当するL7コンポーネントを通じてHTTP／DNSを認識するポリシーと、クラスター全体／ホストのポリシーを提供します。その拒否／許可の意味論は、Calicoの順序付きTier APIとは異なります。
- Calico Open Sourceには階層型ポリシーTierとホストポリシーが含まれます。現行の製品マトリクスでは、アプリケーション層ポリシー、DNS／FQDNポリシー、Cluster MeshはCloud／Enterpriseに分類されています。これらをオープンソース版の機能として暗黙に扱ってはいけません。Calicoで文書化されている転送中暗号化はWireGuardを使用します。
- Amazon EKSは、Auto Modeおよびサポート対象のEC2／VPC CNIインストール向けに、`ClusterNetworkPolicy` のAdmin／Baseline制御を提供します。AWSが説明するDNS／FQDNの `ApplicationNetworkPolicy` 機能は **Auto Mode** 向けです。この名称から、現行版がHTTPメソッドや本文を検査すると推測してはいけません。
- Flannelのオプションのポリシーコントローラーには固有の要件があります。ネットワーキングバックエンドを選ぶだけでは、ポリシー適用は有効になりません。
- ノード間暗号化、認証済みワークロードID、アプリケーションmTLSは、それぞれ異なる制御です。ネットワークフローの可視化も、アプリケーショントレーシングやプロセス／ファイルの強制制御とは異なります。

### ルーティングとパフォーマンス

CalicoとCiliumはBGPでルートを広告できますが、それだけではマルチクラスターのサービスディスカバリー、ポリシー同期、暗号化は提供されません。Flannel host-gwは直接ルートを使うため、適切なレイヤー2接続が必要です。オーバーレイではカプセル化とMTUを考慮する必要がありますが、CNIの名称だけから普遍的なパフォーマンス順位を推測することはできません。

以前に示されていたスループット値の100／98／95／85／80／75パーセントには、再現可能なワークロード、バージョン、測定元がありませんでした。比較する場合は、ハードウェア、カーネル、パケット／リクエストサイズ、同時実行数、暗号化／ポリシー設定、スループット、損失、テールレイテンシーをそろえてください。別ページの[Podベンチマーク](06-pod-network-benchmark.md)には、独自の過去の環境と測定値が記載されています。

## CNI選択ガイド

まず必要なルーティング、ポリシー、OS、サポートモデルを選び、その組み合わせをテストしてください。

| 要件 | 評価の進め方 |
|---|---|
| 標準的なEKSのVPCアドレス指定とサポート対象のネットワークポリシー | 2つ目のポリシーエンジンを追加する前に、AWS VPC CNI／EKSの機能を評価する。 |
| 順序付きポリシーTier、ホストポリシー、インフラストラクチャのBGP | 該当するCalicoエディション／データプレーンとルーティングの前提条件を評価する。 |
| Ciliumポリシー、Hubble、選択したメッシュ機能 | Linux／カーネル／プラットフォームとの互換性と、[Ciliumメッシュガイド](../service-mesh/cilium-service-mesh/README.md)を確認する。該当するL7経路では引き続きEnvoyを使用する。 |
| 機能を限定した小規模ネットワーク | 実際の要件に照らしてFlannelのバックエンドとオプションのポリシーコントローラーを評価する。 |
| プロセス、システムコール、ファイルの強制制御 | Tetragonなどのランタイムセキュリティコンポーネントを、ネットワークポリシーとは別に評価する。 |

### EKSマネージドアドオンの設定

以下は**設定ペイロードの例**であり、同じワークロードにCalicoとVPC CNIポリシーエンジンの両方をインストールする指示ではありません。

```json
{
  "enableNetworkPolicy": "true"
}
```

文字列 `"true"` がこの設定に対して文書化されている型です。既存のKubernetesバージョンと互換性のあるEKSアドオンビルドを選び、そのビルドの設定スキーマを確認してください。

```bash
EKS_REGION=ap-northeast-2
KUBERNETES_MINOR=1.35  # Replace with the existing cluster's minor version
aws eks describe-addon-versions --region "$EKS_REGION" --addon-name vpc-cni \
  --kubernetes-version "$KUBERNETES_MINOR"
: "${VPC_CNI_ADDON_VERSION:?Set the compatible eksbuild version selected from metadata}"
aws eks describe-addon-configuration --region "$EKS_REGION" --addon-name vpc-cni \
  --addon-version "$VPC_CNI_ADDON_VERSION"
```

upstreamの1.23.2というリリース番号と、EKSの `eksbuild` バージョンは別の識別子です。AWSの現行アドオン表では、Kubernetes 1.31～1.37向けに `v1.23.1-eksbuild.1` が掲載されています。対象リージョンで `describe-addon-versions` を実行し、互換性のあるビルドを選択してください。変更は意図したマネージドアドオン設定にマージし、`latest` を無条件に選択したり、関係のない値を置き換えたりしないでください。サードパーティー製ポリシー実装から移行する場合は、既存の適用状態を削除し、ノード／ワークロードの移行計画をテストする必要もあります。

## EKSネットワーキングの基礎

### EKSのデフォルトネットワーキングアーキテクチャ

| 場所／コンポーネント | 責任 |
|---|---|
| EKS管理のVPC | AWSは、複数のアベイラビリティーゾーンにまたがるマネージドKubernetesコントロールプレーンを運用する。 |
| 顧客クラスターのVPC | ワーカーネットワーキング、選択したサブネット、EKS管理のクロスアカウントENIによって、設定されたコントロールプレーンへの経路を提供する。 |
| 顧客VPC内の選択したサブネットにあるALB／NLB | 選択したパブリックまたは内部向けアプリケーション入口を提供する。インターネットゲートウェイ／NATゲートウェイは、そのルーティング設定の代わりにはならない。 |
| NATゲートウェイまたはプライベートサービスエンドポイント | ワークロード設計に必要な特定のアウトバウンド経路を提供する。 |

以前の図では、コントロールプレーンが顧客VPCの内部にあり、ロードバランサーがその外部に配置されていました。この図は、上記の所有境界に置き換えられています。

### コンピュートモード別のDNSとネットワーキング

| コンピュートモード | DNS／コンポーネントの配置 |
|---|---|
| 標準EC2ノード | 通常は設定済みのCoreDNS Deploymentとインストール済みのネットワーキングコンポーネントを使用する。置き換える場合は、サポートされる独自の構成が必要。 |
| EKS Auto Modeのみ | CoreDNS、VPC CNI、kube-proxyの機能は、マネージドノードのsystemdサービスとして実行される。これらのノードではCoreDNS Deployment／アドオンは不要。 |
| Auto Modeと非Auto Modeノードの混在 | 非Auto Modeノード用にCoreDNS Deploymentを維持する。それらのノードは、別ノード上のAuto Mode DNSサービスを利用できない。 |

Auto Modeでは、最初のDNSリゾルバーがノードローカルにあります。上流への転送やコントロールプレーンとの通信には、引き続きネットワークアクセスが必要な場合があります。DNS関連のパケットがすべてノード内にとどまる保証ではありません。AWSはAuto Mode向けにAdminポリシーとDNSポリシーの両方を文書化しています。一方、標準のEC2 VPC CNIにおけるAdminポリシーには、独自のバージョン／有効化要件があります。

### VPC CNIの仕組み

AWS VPC CNIは、選択したIPAMモードを使って、通常のPodにVPCからルーティング可能なアドレスを割り当てます。セカンダリIPv4アドレス、委譲プレフィックス、ブランチENI、マルチNIC構成では扱いが異なります。Host-network Podはノードのネットワークを共有します。

![EC2 ENIからPodへのセカンダリIPv4アドレス割り当てを示す図。オプションのウォームインターフェースを含む。](../.gitbook/assets/en-networking-readme-9.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-readme-9.html)

この図はセカンダリIPモードのみを示します。ウォームENIは設定可能な割り当て方式であり、すべてのノードが常にENIを正確に1つ予約しなければならないという要件ではありません。プレフィックス委譲、カスタムネットワーキング、ブランチENIでは、アドレスの割り当てルールが異なります。

#### ENIとIPの上限

| インスタンスタイプ | 最大ENI数 | ENIあたりのIPv4スロット数 | 旧セカンダリIP方式のブートストラップ値 |
|---------------|----------|--------------|------------------------|
| t3.medium | 3 | 6 | 17 |
| t3.large | 3 | 12 | 35 |
| m5.large | 3 | 10 | 29 |
| m5.xlarge | 4 | 15 | 58 |
| m5.2xlarge | 4 | 15 | 58 |
| c5.4xlarge | 8 | 30 | 234 |

これらの値は、VPC CNI 1.23.2のインスタンス上限と、旧max-Pods表に照らして確認されています。過去の計算式は `ENIs × (IPv4 slots per ENI − 1) + 2` です。これは現在のすべての環境に適用できる推奨値ではありません。プレフィックス委譲、カスタムネットワーキング、ブランチENI、複数ネットワークカードによってアドレス容量は変わります。Kubernetesのスケジューリングは、kubeletの `maxPods` とリソースによっても制限されます。EKSマネージドノードグループでは、vCPUが30未満のインスタンスで `maxPods` は最大110、それ以外では最大250です。使用可能なIP数だけでは、この上限を超えられません。

### EKSネットワーキングに関する考慮事項

#### IPアドレス管理

**Linux VPC CNI**では、選択したアドオン／Helm／DaemonSet管理方式を通じて、文書化されている環境変数を設定してください。次はEKSアドオン設定の一部です。以前の `amazon-vpc-cni` ConfigMapにある `enable-prefix-delegation` では、Linux IPAMDをこのようには設定できません。変更を適用する際は、他の意図したアドオン値を保持してください。

```json
{
  "env": {
    "ENABLE_PREFIX_DELEGATION": "true",
    "WARM_PREFIX_TARGET": "1"
  }
}
```

または、割り当ての下限全体と空きIPのターゲットを調整してください。`MINIMUM_IP_TARGET` または `WARM_IP_TARGET` のいずれかを設定すると、`WARM_PREFIX_TARGET` より優先されます。これらは代替となるポリシーであり、互いに独立して加算される4つのターゲットではありません。割り当ては引き続きプレフィックス単位で行われます。Nitroのサポート、IPv4用の連続した `/28` アドレス空間、適切なkubelet Pod上限は、それぞれ別個の前提条件です。

Windowsのプレフィックス割り当ては別の設定経路を使います。AWSでは、`amazon-vpc-cni` ConfigMap内の `enable-windows-prefix-delegation` と関連するウォームターゲットキーが文書化されています。Linuxの環境変数の設定手順をそのままWindowsに適用しないでください。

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

これらのIPv4の例では、対象のAZとVPCに属する実際のサブネットID／セキュリティグループIDが必要です。カスタムネットワーキングを有効にし、ゾーンラベルを通じて各ノードのENIConfigを選択してください。ENIConfigのノードアノテーションを明示的に指定した場合は、ラベルより優先されます。以下の例では、どちらの言語でも同じリージョン内の名前を使っています。実際のノードゾーンに置き換えてください。ENIConfigオブジェクトをインストールするだけでは、カスタムネットワーキングは有効になりません。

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

以下の項目は、この概要の他の箇所で名前が挙がります。詳しい設定手順と測定値は、リンク先の詳細ページにあります。このセクションでは、それぞれの要素がレイヤーごとにどう異なるか、どこで使われるかを整理します。

### L2～L7とルーター／ロードバランサーの違い

「ルーター」と「ロードバランサー」は同じ文に登場することがよくありますが、答える問いは異なります。ルーターは一般に、単一の宛先に至る経路を選択します。ロードバランサーは、複数の同等な候補の中から、分散アルゴリズムに従ってターゲットを選択します。

| レイヤー | 機器／機能 | 判断基準 | Kubernetes／AWSでの対応例 |
|---|---|---|---|
| L2（リンク層） | スイッチ、ブリッジ | 宛先MACアドレス | CNIが作成するvethペアとLinuxブリッジ、ENIが提供する仮想NIC |
| L3（ネットワーク層） | ルーターまたは透過型アプライアンスの挿入 | ルーティングでは宛先IP、アプライアンス選択ではフローID | VPCの暗黙的なルーター、TGW。GWLBはIPパケットをカプセル化してアプライアンスへ送る |
| L4（トランスポート層） | L4ロードバランサー | 接続／フローID。一般に5タプル | NLB、kube-proxy（iptables、IPVS、nftables）、独立したeBPF Service実装 |
| L7（アプリケーション層） | L7ロードバランサー／リバースプロキシ | リクエストごとのホスト、パス、ヘッダー、プロトコル情報 | ALB、Ingress／Gateway API実装、サービスメッシュのサイドカー（Envoy） |

重要な違いは**分散の単位**です。L4ロードバランサーは通常、TCP接続または追跡対象のUDPフローごとにターゲットを選びます。L7プロキシは、同じ接続を共有するリクエストを含め、サポートするアプリケーションリクエストごとにターゲットを選ぶことができます。GWLBはアプリケーションリクエストを解析するのではなく、カプセル化されたIPフローをセキュリティアプライアンス間で分散します。フローの固定性は、設定されたタイムアウト、ヘルス、フェイルオーバーの動作に依存します。フローが決して再割り当てされたり中断されたりしないという保証ではありません。

> 📎 L2／L3のプロトコルレベルの定義については[ネットワークの基礎 第1部](../basics/06-network-fundamentals-part1.md)、ALB／NLBのターゲットタイプと実際の設定については[AWS Load Balancer Controller](03-aws-lb-controller.md)を参照してください。

### アカウント／VPC間接続: TGW、VPC Peering、GWLB、PrivateLink、Lattice

これら5つの接続方式は、レイヤーとトラフィックモデルが異なります。TGW RAM共有、VPC Peering、PrivateLink、TGW Peering、VPC Latticeのレイテンシー測定値は、[組織間VPC接続](05-cross-org-vpc-connectivity.md)にあります。このセクションでは、その比較表には含まれないGWLBを追加し、5つすべてをレイヤーごとに整理します。

| 接続方式 | レイヤー／モデル | 特徴 |
|---|---|---|
| VPC Peering | L3、双方向IPルーティング | 推移的ではない。CIDRが重複するVPC間では設定できない |
| Transit Gateway（TGW） | L3、ハブアンドスポーク型IPルーティング | 1つ以上のTGWルートテーブルを使用し、アタッチメントの関連付けと伝播によって経路を構成する。RAMを通じてアカウント間で共有可能 |
| Gateway Load Balancer（GWLB） | L3、透過型アプライアンスの挿入 | 元のパケットをGENEVE（UDP 6081）にカプセル化する。VPCエンドポイントサービスモデルによって、利用側のトラフィックを提供側のアプライアンス群に接続する |
| PrivateLink | プライベートエンドポイント接続 | NLBをバックエンドとするエンドポイントサービスは1つのモデルであり、リソースエンドポイントもある。利用側／提供側のCIDRが重複していてもよい |
| VPC Lattice | アプリケーションとリソースのネットワーキング | HTTP／HTTPSサービスではL7ルーティングとオプションのIAM認可が利用できる。TLSパススルーとリソース構成では機能が異なる |

GWLBは、Gateway Load Balancerエンドポイントを介して、ファイアウォールやIDS／IPSなどの検査アプライアンスをIP経路に挿入します。デフォルトのフロー固定では5つのフィールドを使います。サポートされる構成では、代わりに2つまたは3つのフィールドを使うこともできます。往路と復路のルート、アプライアンスのヘルス、カプセル化によるMTU、NACL、実際のワークロード／アプライアンスのセキュリティグループを確認してください。GWLB自体にはALBのようなセキュリティグループがありません。また、フロー固定だけでは障害テストの代わりになりません。

セキュリティ設計については、[WAF／オリジン保護](../security/14-waf-edge-api-security.md)、[Palo Alto／Fortinet NGFW](../security/15-ngfw-paloalto-fortinet.md)、[GWLB／GENEVEの経路と障害](../security/16-gwlb-geneve-inspection.md)を参照してください。GWLBEもSGをサポートしません。すべてのターゲットが異常な場合、AWSの説明ではフローごとにターゲットを選択し、回復するまでトラフィックをドロップします。アプライアンスを直接迂回することはありません。フィールド数を減らした場合の固定性、クロスゾーン、NAT、TGWアプライアンスモードを合わせて確認してください。

> 📎 EKSとVPC Latticeの完全な統合（Gateway API Controller、IAM認可、ルーティング）については、[VPC Lattice](02-vpc-lattice.md)を参照してください。

### DNS Resolverとルートテーブルの実際の動作

**DNSリゾルバー:** AmazonProvidedDNSは**Route 53 Resolverです**。そのアドレスには、VPCのプライマリIPv4ネットワークアドレスに2を加えたもの（`10.0.0.0/16` の場合は `10.0.0.2`）と、`169.254.169.253` が含まれます。Resolverルールに従って、関連付けられたプライベートゾーンとパブリック名を解決します。CoreDNSは通常、設定されたKubernetesクラスターのドメイン（多くの場合 `cluster.local`）を提供します。`kube-dns` はService名であり、名前空間やDNSゾーンではありません。外部への転送は、CorefileとDNS Podから見えるリゾルバーファイルに従います。ノードのリゾルバーファイルが変更されずにそのまま使われると決め付けず、これらの設定を確認してください。Resolverエンドポイントを使う設計では、インバウンドエンドポイントがオンプレミスからのクエリを受け付け、アウトバウンドエンドポイントと関連ルールが、選択されたVPCのクエリをオンプレミスのDNSに転送します。Auto Modeのノードローカルリゾルバーを使っても、上流への依存関係はなくなりません。

**ルートテーブル:** VPCのルート評価では、通常、最長プレフィックス一致が使われます。AWSでは、`local` ルートのターゲットを置き換えたり、アプライアンスルーティング用にサポートされる、より具体的なサブネットルートを追加したりできます。`local` が無条件に最も具体的なルートというわけではありません。宛先が同じ場合、静的VPCルートは仮想プライベートゲートウェイから伝播されたルートより優先されます。TGWをターゲットとするVPCルートは静的ルートです。TGW内の伝播は、別個のルートテーブルに属します。無効なターゲットがあると、トラフィックをドロップする `blackhole` エントリが残ることがあるため、宛先だけでなくルートの状態も確認してください。明示的なルートテーブルの関連付けがないサブネットは、VPCのメインルートテーブルを使用します。

> 📎 TGW／Peeringのルート優先順位と静的ルートの設定例については、[組織間VPC接続の運用上の知見](05-cross-org-vpc-connectivity.md#operational-findings)を参照してください。

### カーネルデータプレーン: iptables、IPVS、eBPF、パケットフィルタリング

LinuxのService転送とネットワークポリシーの適用には、異なる仕組みを使うことがあります。Netfilterは、iptablesとnftablesが使用するパケット経路のフックを提供します。eBPF実装は、XDP、tc、ソケットの各フックにアタッチして、その場でServiceを選択できます。これは、eBPFを有効にしたクラスター内のすべてのパケットがNetfilterやコネクショントラッキングを迂回するという意味ではありません。経路はCNI、カーネル、ルーティング、機能設定によって異なります。

| 実装 | 配置場所 | 特徴 |
|---|---|---|
| iptables | Netfilterフック上の逐次ルールチェーン | 評価時間はルール数に応じて増加する（O(n)）。kube-proxyで長年使われてきたデフォルトモード |
| IPVS | Netfilter拡張機能であるカーネルネイティブのL4ロードバランサー | ハッシュベースの検索（ほぼO(1)）。Kubernetes 1.35からkube-proxyのモードとして非推奨 |
| nftables | iptablesを継承するNetfilterのフレームワーク | 1.33以降のkube-proxyで安定版のモード。まずカーネル／CNIの互換性を確認する |
| eBPF（例: Cilium） | 設定されたXDP、tc、ソケットフック | kube-proxyのService処理を置き換えられる。これは個別の実装であり、Netfilter／conntrackの動作は経路ごとに異なる |

実装を切り替えると、カーネルルールやアクティブな接続が残る場合があります。ディストリビューション／CNIの移行手順に従い、必要に応じてワークロードをドレインし、クリーンアップに必要な場合はノード再起動も計画してください。kube-proxyをeBPFベースのCNIで置き換える場合は、Serviceトラフィックの処理を両実装が奪い合わないよう、サポートされる切り替え順序も必要です。

> 📎 IPVSの非推奨化のスケジュールとnftablesの安定版への移行については、[Kubernetes入門](../basics/04-kubernetes-introduction.md)を参照してください。CiliumのeBPFによるkube-proxy置き換えについては[Cilium eBPF](cilium/02-ebpf.md)、CalicoのeBPFデータプレーンと移行手順については[Calico eBPF](calico/06-ebpf-dataplane.md)を参照してください。

### コンピュート集約型ネットワーキング: ENI、EFA、NVLink、光トランシーバー

ENI、EFA、NVLinkはそれぞれ異なる経路を担います。**ENI**は、1つのアベイラビリティーゾーン内のEC2インスタンスに接続される仮想ネットワークインターフェースです。通常のIPトラフィックは、ルーティングとポリシーが許可すれば、別のAZや接続されたVPCに到達できます（[VPC CNI](01-vpc-cni.md)を参照）。**EFA**は、互換性のあるMPI／NCCLソフトウェアがlibfabricを介して使う、OSバイパス型デバイスを提供します。**EFAデバイストラフィックはルーティングできず、VPC／AZの境界を越えることはできません**。EFAとENAを備えたインターフェースのENAデバイスを通る通常のIPトラフィックは、引き続きルーティング可能です。EFA専用インターフェースにはENAデバイスもIPアドレスもありません。**NVLink**は、サポートされるラック規模のNVLinkドメインなど、対応システム内のGPUを接続します。EFAに対して固定の高速化が得られると決め付けず、選択したハードウェア、集団通信操作、配置で測定してください。

**光トランシーバー**は、データセンターネットワーキング全般に関わる概念です。銅線のDAC（Direct Attach Copper）ケーブルは短距離に適しています。光モジュールと光ファイバーは、別の距離や帯域幅の要件に対応します。QSFPとOSFPはモジュールのフォームファクターを示すものであり、光媒体が使われる保証ではありません。これは一般的な背景情報として扱ってください。特定のAWSワークロードで使われている物理ケーブルを示すものではありません。

> 📎 NVLink／IMEXのトポロジー認識型スケジューリングとGPU Podの配置例については、[AI／MLインフラストラクチャ](../ai-ml/06-ai-infrastructure.md)を参照してください。EFAのVPC／AZ境界に関する制約と測定値については、[組織間VPC接続](05-cross-org-vpc-connectivity.md)を参照してください。

### Kubernetesにおける次世代プロトコルの意味: HTTP/3、gRPC、QUIC

HTTP/3（RFC 9114）とそのトランスポートであるQUIC（RFC 9000）のプロトコルの仕組みについては、[ネットワークの基礎 第2部](../basics/06-network-fundamentals-part2.md)と[第3部](../basics/06-network-fundamentals-part3.md)で扱います。ここでは、Kubernetesのトラフィック分散に実際に影響する点だけを説明します。

- **gRPCとL4ロードバランサー:** gRPCはHTTP/2接続上でリクエストを多重化します。L4ロードバランサーは通常、確立済みのTCP接続を選択したエンドポイントに維持します。そのエンドポイントがプロキシであれば、さらにルーティングを判断できます。Podを追加しただけでは、既存の接続は再分散されません。RPCごとの分散には、互換性のあるL7プロキシまたはクライアント側のポリシーが必要です。ストリーミングRPCは1つの呼び出しであり、その個々のメッセージが独立して負荷分散されることはありません。
- **Gateway APIのGRPCRoute:** IngressにはgRPC専用のリソースはありませんが、Gateway APIは `GRPCRoute` によるサービス／メソッド単位のルーティングを標準化しています。サポート状況（ヘッダー一致条件の数、リトライポリシーなど）は実装ごとに異なるため、コントローラーのドキュメントを確認してください。
- **HTTP/3／QUICがクラスター内まで到達する範囲:** クライアントとエッジ（CDNやロードバランサー）間のHTTP/3サポートは、クラスター内やIngressからバックエンドへの接続におけるHTTP/3サポートとは別の問題です。多くのIngress／Gateway実装は、バックエンドとは引き続きHTTP/1.1またはHTTP/2で通信します。エンドツーエンドのHTTP/3がサポートされるかどうかは実装とバージョンによって異なるため、一般化せず、実際に使用しているコントローラーのドキュメントを確認してください。

## ネットワーキングのサブページ

このセクションでは、以下のトピックを詳しく扱います。

### [Linuxネットワーキング入門](beginner/README.md) {#beginner-course}

Linuxまたはネットワーキングが初めてなら、[初級コース](beginner/README.md)から始めてください。8つのレッスンで、CLI、アドレス指定、DNS、SSH、ファイアウォール、モニタリング、総合課題を学びます。以下のパスでは、その基礎をプロトコル、カーネル、クラスター実装へと発展させます。

### [上級ネットワーキングパス](expert/README.md) {#expert-course}

初級コースを終えたら、[上級ネットワーキングパス](expert/README.md)に進み、プロトコルプロジェクト、ルーティングポリシー、EVPN、Linuxのパフォーマンス、クラウド設計、自動化の評価をつなげて学びましょう。まず各ワークブックの環境、証拠、復旧基準を確認してください。

### [Linuxネットワーク診断の演習](07-linux-network-diagnostics.md) {#linux-network-diagnostics}

CNIの実装を学ぶ前に、[カーネルソケットとパケット経路の概念](../kernel/02-network-stack.md)を観測結果と結び付けましょう。[診断クイズ](../quizzes/networking/07-linux-network-diagnostics-quiz.md)で、解釈が正しいか確認してください。

### [VPC CNI](01-vpc-cni.md)
通常のPodにVPCアドレスを割り当てるEKSネットワーキングと、モードごとのIPAM／ポリシーの前提条件。

### [Ciliumの詳細](cilium/README.md)
高性能なeBPFベースのCNIソリューション。L7 Network Policy、Service Mesh、可観測性（Hubble）などの高度な機能を提供します。

### [Calicoの詳細](calico/README.md)
最も広く利用されているCNIの1つ。強力なNetwork Policy、BGPサポート、エンタープライズ機能を提供します。概要、アーキテクチャ、ネットワーキングモード、BGPの詳細、Network Policy、eBPF、高度なトピック、EKS統合、運用ガイドを扱います。

### [VPC Lattice](02-vpc-lattice.md)
AWSのマネージドアプリケーションネットワーキングサービス。VPC間、アカウント間のサービス間通信を提供します。

### [AWS Load Balancer Controller](03-aws-lb-controller.md)
Kubernetes ServiceとIngressをAWS ELB（ALB／NLB）と統合します。

### [Gateway API](04-gateway-api.md)
次世代のKubernetes Ingress API。標準化されたリソースモデルとロールベースの設定を提供します。

### [Podネットワークベンチマーク](06-pod-network-benchmark.md)
同一ノード、同一AZ、AZ間についてEKS上で測定したPod間RTT、HTTPレイテンシー、スループットと、DNS `ndots:5` によるクエリ増幅。

## ネットワークのトラブルシューティング

### よくある問題と解決策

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

指定したツールが入っている既存Podから診断を実行してください。クラスターにインストールされているCNIだけを対象にしてください。Auto Modeのシステムサービスは、これらのDaemonSetとは異なります。DNSの成功、TCP到達性、アプリケーションからのHTTP応答は、それぞれ別の検査です。ICMPがブロックされている場合や、追加の権限が必要な場合もあります。pingが失敗しただけでは、TCPサービスに到達できないとは証明できません。

#### Serviceに到達できない

```bash
NAMESPACE=default
SERVICE_NAME=my-service
kubectl -n "$NAMESPACE" get service "$SERVICE_NAME" -o yaml
kubectl -n "$NAMESPACE" get endpointslices \
  -l "kubernetes.io/service-name=$SERVICE_NAME" -o yaml
kubectl -n kube-system logs -l k8s-app=kube-proxy --tail=100
```

現在のエンドポイント診断にはEndpointSliceを使ってください。Serviceセレクター、targetPort、エンドポイントの準備状態、アドレスファミリー、適用されるポリシーを確認してください。Service転送を実際に担当しているコンポーネントがkube-proxyの場合に限り、そのログを確認してください。eBPFによる置き換えやAuto Modeでは、それぞれ固有の診断方法が必要です。

#### Network Policyのデバッグ

```bash
kubectl get networkpolicies.networking.k8s.io -A
kubectl -n kube-system exec ds/cilium -c cilium-agent -- cilium-dbg policy get
kubectl -n kube-system exec ds/cilium -c cilium-agent -- cilium-dbg endpoint list
# For a Calico installation using its standard CRD datastore:
kubectl get networkpolicies.crd.projectcalico.org -A
kubectl get globalnetworkpolicies.crd.projectcalico.org
```

CiliumのコマンドはDaemonSet参照から選択された1つのAgentを調べます。インシデントの経路を追跡する場合は、影響を受けたノードのAgentを選んでください。CalicoネイティブAPIを使用するインストールでは、異なるAPIグループが公開されることがあります。そのインストールで提供されているリソースを確認してください。Kubernetes、Calico、AWSの拡張ポリシーはそれぞれ別のリソースであり、優先順位も異なる場合があります。

### ネットワークパフォーマンステスト

この範囲を限定したTCPの演習では、公開元が指定するNetshoot v0.16の固定イメージインデックスを使います。Linux AMD64イメージとArm64イメージが含まれ、Dockerfileには `iperf3` が含まれています。TCP 5201が許可されたテスト環境で、これらのPodを作成してください。これは例示用のワークロードであり、測定済みのCNI比較ではありません。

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

クライアントは1時間スリープし、コマンドは10秒間の送信トラフィックを10 Mbit/sに制限します。これは選択した経路をテストするものであり、最大スループットを測るものではありません。結果を解釈する前に、実際のPod／ノード／AZの配置、リソース上限、ポリシーを記録してください。WindowsノードではWindows固有のツールを選んでください。終了したら、自分で作成したテストリソースだけを削除してください。

これらの単独の診断用Podは、接続テストのためのものです。EKSネイティブのネットワークポリシー適用テストには、Deployment／Jobで管理されるPodを使い、文書化されたService／コンテナポート要件に従ってください。

## ベストプラクティス

### 1. IPアドレスの計画

- 十分な大きさのCIDRブロックを設計する
- PodネットワークとServiceネットワークを分離する
- 将来の拡張を考慮してサブネットを設計する

### 2. ネットワークポリシーを適用する

この例を使う前に、分離された `networking-demo` 名前空間を作成してください。標準的なKubernetes NetworkPolicyの意味論では、このポリシーはその名前空間のすべてのPodを選択し、IngressとEgressの両方を分離します。必要なDNSとアプリケーションの通信には、明示的な許可ルールが必要です。適用には、対応するポリシーエンジンが必要です。クラスター／Admin向けの追加ポリシーAPIによって優先順位が変わる場合もあります。このマニフェスト1つだけでは、ゼロトラストアーキテクチャ全体を構成できません。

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

- ワークロードに適したCNIを選択する
- MTUを最適化する
- カーネルパラメーターを調整する

### 4. セキュリティの強化

- サポートされる転送時暗号化を選び、対象となるトラフィックを確認する。
- 必要に応じてワークロード／アプリケーションIDとmTLSを設定する。これらはDNS／IPベースの許可リストとは別のものとして扱う。
- ポリシー、証明書、アクセス制御の変更を定期的に見直す。

### 5. 可観測性を確保する

- ネットワークメトリクスを収集する
- フローログを有効にする
- 分散トレーシングを導入する

## 次のステップ

[初級コース](beginner/README.md)の後は、[カーネルネットワーキングスタック](../kernel/02-network-stack.md)、次に[Linuxネットワーク診断の演習](07-linux-network-diagnostics.md)と[クイズ](../quizzes/networking/07-linux-network-diagnostics-quiz.md)に進んでください。[学習パス](#learning-path)では、以下のCNIおよびAWSのトピックに進む前に、これらの基礎をコンテナとServiceに結び付けます。

1. [VPC CNI](01-vpc-cni.md) - EKSのデフォルトCNI
2. [Ciliumの詳細](cilium/README.md) - eBPFベースのネットワーキング
3. [Calicoの詳細](calico/README.md) - ルーティング、ポリシー、データプレーン
4. [VPC Lattice](02-vpc-lattice.md) - AWSマネージドネットワーキング
5. [AWS Load Balancer Controller](03-aws-lb-controller.md) - ELBとの統合
6. [Gateway API](04-gateway-api.md) - 次世代のIngress
7. [組織間VPC接続](05-cross-org-vpc-connectivity.md) - AWS OrganizationsをまたぐVPCの接続（現場で検証済み）
8. [Podネットワークベンチマーク](06-pod-network-benchmark.md) - ノード／AZ境界ごとのレイテンシーとスループットの測定
9. [AWS IPv6とVPC接続](09-aws-ipv6-vpc-part1.md) - アドレス指定、VPC、接続、EKSを扱う4部構成

---

## 参考資料

- [Kubernetesネットワークモデル](https://kubernetes.io/docs/concepts/services-networking/)
- [Kubernetes Services](https://kubernetes.io/docs/concepts/services-networking/service/)
- [コンテナランタイムとCNI](https://kubernetes.io/docs/concepts/extend-kubernetes/compute-storage-net/network-plugins/)
- [Kubernetes NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [CNI仕様](https://raw.githubusercontent.com/containernetworking/cni/main/SPEC.md)
- [Calicoの製品エディション](https://docs.tigera.io/calico/latest/about)
- [Calico Open Source 3.33.0のリリース](https://github.com/projectcalico/calico/releases/tag/v3.33.0)
- [CalicoのポリシーTier](https://docs.tigera.io/calico/latest/network-policy/policy-tiers/tiered-policy)
- [Calico Whiskerのフローログ](https://docs.tigera.io/calico/latest/observability/view-flow-logs)
- [CalicoのWindowsに関する制限](https://docs.tigera.io/calico/latest/getting-started/kubernetes/windows-calico/limitations)
- [Flannel 0.28.10のネットワーキングとポリシー](https://raw.githubusercontent.com/flannel-io/flannel/v0.28.10/README.md)
- [Flannelのバックエンド](https://raw.githubusercontent.com/flannel-io/flannel/v0.28.10/Documentation/backends.md)
- [元のWeaveリポジトリの状態](https://api.github.com/repos/weaveworks/weave)
- [AWS VPC CNI 1.23.2](https://raw.githubusercontent.com/aws/amazon-vpc-cni-k8s/v1.23.2/README.md)
- [Amazon EKSの最新VPC CNIアドオンバージョン](https://docs.aws.amazon.com/eks/latest/userguide/managing-vpc-cni.html)
- [EKSネットワークポリシーの設定](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy-configure.html)
- [EKS標準ネットワークポリシーとAdminネットワークポリシー](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)
- [EKSのプレフィックス委譲とmaxPods](https://docs.aws.amazon.com/eks/latest/userguide/cni-increase-ip-addresses-procedure.html)
- [EKS AdminポリシーとDNSポリシーのデプロイモデル](https://aws.amazon.com/blogs/containers/enhance-amazon-eks-network-security-posture-with-dns-and-admin-network-policies/)
- [EKS Auto Modeのネットワーキング](https://docs.aws.amazon.com/eks/latest/userguide/auto-networking.html)
- [EKSアドオンの要件](https://docs.aws.amazon.com/eks/latest/userguide/workloads-add-ons-available-eks.html)
- [EKSコントロールプレーンのアーキテクチャ](https://docs.aws.amazon.com/eks/latest/best-practices/control-plane.html)
- [Netshoot v0.16イメージのメタデータ](https://hub.docker.com/v2/repositories/nicolaka/netshoot/tags/v0.16)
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
- [静的ルートと伝播ルートの優先順位](https://docs.aws.amazon.com/vpc/latest/userguide/route-tables-priority.html)
- [AmazonProvidedDNSのアドレスと動作](https://docs.aws.amazon.com/vpc/latest/userguide/AmazonDNS-concepts.html)
- [GWLBのフロー固定とフェイルオーバー](https://docs.aws.amazon.com/elasticloadbalancing/latest/gateway/edit-target-group-attributes.html)
- [Kubernetes Serviceの仮想IPとkube-proxyのモード](https://kubernetes.io/docs/reference/networking/virtual-ips/)
- [CoreDNSのService名と転送設定](https://kubernetes.io/docs/tasks/administer-cluster/dns-custom-nameservers/)
- [PrivateLinkのリソースエンドポイント](https://docs.aws.amazon.com/vpc/latest/privatelink/privatelink-access-resources.html)
- [Netfilter／iptablesプロジェクトのドキュメント](https://www.netfilter.org/documentation/index.html)
- [EC2 Elastic Fabric Adapter](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/efa.html)
- [QUICトランスポートプロトコル（RFC 9000）](https://www.rfc-editor.org/rfc/rfc9000)
- [HTTP/3（RFC 9114）](https://www.rfc-editor.org/rfc/rfc9114)
- [HTTP/2上のgRPCとロードバランシング](https://grpc.io/blog/grpc-load-balancing/)
- [Gateway APIのGRPCRoute](https://gateway-api.sigs.k8s.io/guides/user-guides/grpc-routing/)
