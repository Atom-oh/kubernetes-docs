# Cilium徹底解説：クラウドネイティブネットワーキングの未来

## 概要と検証済みの基準

このセクションでは、Ciliumのネットワーキング、ポリシー、可観測性について説明します。例は **Cilium/Helm chart 1.20.3**、Cilium CLI **0.20.1**、Hubble CLI **1.20.2** を基準に検証しています。Cilium 1.20のKubernetes互換性ページでは、**1.33～1.36**がテスト済みとして記載されています。上流の1.37リリースがあっても、この互換性範囲が自動的に拡張されるわけではありません。サポート対象ホストは、カーネル **5.10以降**のAMD64/AArch64 Linux、またはRHEL 8.10のバックポート版4.18カーネルなど、ドキュメントに記載されたディストリビューション相当の環境です。個々の機能には追加要件があります。

> **最終更新日**: 2026年12月7日

### 過去のリリースノート

以下の日付はGitHubでの公開日（UTC）であり、それぞれのリリースについて記載したものです。現在のインストール対象バージョンを示すものではありません。機能のバックポート内容はリリース系列によって異なります。

| 日付 | リリース | 検証済みの主な変更 |
| --- | --- | --- |
| 2026年7月14日 | [1.20.0-rc.0](https://github.com/cilium/cilium/releases/tag/v1.20.0-rc.0) | 1.20の最初のリリース候補 |
| 2026年7月16日 | [1.19.6](https://github.com/cilium/cilium/releases/tag/v1.19.6)、[1.18.12](https://github.com/cilium/cilium/releases/tag/v1.18.12)、[1.17.18](https://github.com/cilium/cilium/releases/tag/v1.17.18) | Gatewayのアクセスログ設定は1.19.6/1.18.12に記載されています。ここで触れている再起動ポリシーとClusterMeshのアフィニティ修正は1.19.6に記載されており、3つすべてのリリースに含まれるわけではありません |
| 2026年7月21日 | [1.20.0-rc.1](https://github.com/cilium/cilium/releases/tag/v1.20.0-rc.1) | 1.20の2番目のリリース候補 |
| 2026年7月29日 | [1.20.0](https://github.com/cilium/cilium/releases/tag/v1.20.0) | GAリリース。主な変更は下記を参照 |
| 2026年8月3日 | [1.21.0-pre.0](https://github.com/cilium/cilium/releases/tag/v1.21.0-pre.0) | 次期サイクルのプレリリース。このガイドのデプロイ基準ではありません |
| 2026年8月18日 | [1.20.1](https://github.com/cilium/cilium/releases/tag/v1.20.1) | ClusterMeshのドキュメントとバグ修正。再起動/CIDRポリシーの処理などを含む |
| 2026年8月18日 | [1.19.7](https://github.com/cilium/cilium/releases/tag/v1.19.7) | ENIインターフェースのタイミング、Service/LBなどの修正を含む |
| 2026年8月18日 | [1.18.13](https://github.com/cilium/cilium/releases/tag/v1.18.13) | VRRP/IGMPのホストファイアウォールサポートと関連する修正 |
| 2026年9月9日 | [1.21.0-pre.2](https://github.com/cilium/cilium/releases/tag/v1.21.0-pre.2) | プレリリース。**1.21.0-pre.1は公開されなかった**ため、変更履歴はpre.0からpre.2までを対象としています |
| 2026年9月16日 | [1.20.2](https://github.com/cilium/cilium/releases/tag/v1.20.2) | ENI IPAMのプレフィックス委任における割り当て/解放とセカンダリVPC CIDRの処理、ClusterMesh、ポリシー変更直後に作成されたPodのポリシーリビジョン、LocalRedirectPolicyのリグレッション、v1.15以前に作成されたクラスターのアップグレード（`CiliumNodeConfig v2alpha1` CRDバージョン）などのバグ修正 |
| 2026年9月16日 | [1.19.8](https://github.com/cilium/cilium/releases/tag/v1.19.8)、[1.18.14](https://github.com/cilium/cilium/releases/tag/v1.18.14) | 以前のサポート対象系列のパッチリリース |
| 2026年10月2日 | [1.21.0-pre.3](https://github.com/cilium/cilium/releases/tag/v1.21.0-pre.3) | 1.21のプレリリース |
| 2026年10月15日 | [1.20.3](https://github.com/cilium/cilium/releases/tag/v1.20.3) | Gateway API依存関係v1.6.3、conntrack GC、`nodeSelector`を含むCNPの処理などの修正。このガイドで現在検証済みの基準 |
| 2026年10月15日 | [1.19.9](https://github.com/cilium/cilium/releases/tag/v1.19.9)、[1.18.15](https://github.com/cilium/cilium/releases/tag/v1.18.15) | 以前のサポート対象系列のパッチリリース |
| 2026年10月23日 | [1.20.4](https://github.com/cilium/cilium/releases/tag/v1.20.4)、[1.19.10](https://github.com/cilium/cilium/releases/tag/v1.19.10)、[1.18.16](https://github.com/cilium/cilium/releases/tag/v1.18.16) | CVE-2026-111943に対する臨時のセキュリティパッチリリース。侵害されたeMudhra中間CA証明書が信頼されなくなるようGoを1.26.10にアップグレードし、依存関係のパッチ更新とバックポート修正も適用 |
| 2026年11月2日 | [1.21.0-pre.4](https://github.com/cilium/cilium/releases/tag/v1.21.0-pre.4) | 1.21のプレリリース。インターフェースベースのBGP unnumberedピアリング、デフォルトで有効なBPF masquerading、Gateway APIのフロントエンドクライアント証明書検証（mTLS）とリスナーのTLSバージョンオプション、agent/operatorでのマルチプールResource IPAM、Gateway API Inference Extensionのサポート |
| 2026年12月2日 | [1.21.0-pre.5](https://github.com/cilium/cilium/releases/tag/v1.21.0-pre.5) | 最新の1.21プレリリース。AWS ENI IPAMモードでoperatorがアタッチするENIに対するENA Express（`eni-ena-express`オプション: `disabled`/`enabled`/`inherit`）、Kubernetes ClusterNetworkPolicyのサポートとoperatorによるCRDインストールのデフォルト有効化、アルファ版Network QoS API CRD（`--enable-qos`で制御）、マルチプールIPAMの可観測性メトリクス、FQDNサブシステムのパフォーマンス修正、ENI IPAMモードでIPv6とIPsecの併用を拒否するゲート。**1.21はプレリリースのみ**（GAは2027年初頭を予定）であり、このガイドで1.21と記載されている項目は変更される可能性があります |

2026年9月14日、CNCFブログで[ Cilium 1.20の機能概要](https://www.cncf.io/blog/2026/09/14/cilium-1-20-gateway-api-externalauth-tcproute-udproute-eni-ipam-for-ipv6-and-more/)が公開されました。Gateway API ExternalAuth、TCPRoute/UDPRoute、IPv6 ENI IPAMなどを取り上げており、以下の1.20.0発表概要と同じ範囲を扱っています。

1.20.0の発表によると、**2,660件以上の新しいコミット**があり、**1,100人以上のコントリビューターから成るコミュニティ**に支えられています。後者はコミュニティの規模であり、このリリースの作者数ではありません。主な変更は次のとおりです。

- Gateway API **1.6.1**、TCPRoute/UDPRoute、BackendTLSPolicy、ListenerSets、ExternalAuth、CORSのサポート。各機能の設定とAPI成熟度に従います。
- Datapathプラグインと、オプトインの`bpf.datapathMode=auto`。発表時点でのデフォルトは引き続きvethです。デュアルスタッククラスターではIPv6 egress gatewayアドレスを設定できます。
- **ベータ版**のIPv6 ENI IPAMと、クラスターを再構築せずにcluster-poolからmulti-poolへ移行する機能。インプレース移行で中断が発生しないことが保証されるわけではありません。
- トラフィック分散ヒント、重み付きMaglevバックエンド、安定したMCS連携、Kubernetes ClusterNetworkPolicyのサポート、**ベータ版**のztunnelベースのワークロードID。
- `cilium-cni`バイナリが約**77 MBから16 MBに縮小**したとの報告。ADS/Delta xDSの改善は1.20の発表に含まれるものであり、1.18.13のパッチノートに帰属させないでください。これらは上流リリースの主張であり、この監査で再測定した結果ではありません。

[1.20のアップグレードノート](https://docs.cilium.io/en/v1.20/operations/upgrade/#upgrade-notes)で、Mutual Authentication（**1.20で非推奨**、1.21プレリリースで削除）、削除/置換されたEnvoy Go拡張、Kafka対応ポリシー、旧CiliumNodeConfig API、libnetwork連携、カスタムCNI設定の変更を確認してください。

### NetworkPolicyのセキュリティアドバイザリ

[GHSA-fm8w-2m5w-9j7r / CVE-2026-56743](https://github.com/cilium/cilium/security/advisories/GHSA-fm8w-2m5w-9j7r)のプロジェクトアドバイザリ公開日は**2026年7月6日**です。プロジェクトAPIとGitHubのグローバルアドバイザリAPIでは日付が異なり、後者では9月3日と記録されています。このリリース年表ではプロジェクトの開示日を使用してください。グローバル記録の日付は、後日修正リリースがあったことを示すものではありません。この問題は、アドバイザリに記載されたカスタムクラスター名の条件下で**1.19.0～1.19.4**に影響します。`ipBlock`だけを含む標準Kubernetes NetworkPolicyのpeerによって、選択されたPodと同じnamespace内のワークロードからのingressが意図せず許可される可能性があります。**1.19.5**で修正されています。デプロイには、適切な最新のパッチ適用済みリリースを使用してください。このアドバイザリによると、CiliumNetworkPolicy/ClusterwideNetworkPolicyと1.19.0未満のリリースは、この特定のバグの影響を受けません。

## はじめに

Ciliumは、サポート対象のLinux Kubernetes環境にネットワーキング、セキュリティ、可観測性を提供します。ルーティング、IPAM、暗号化、Service処理はそれぞれ別の選択肢です。eBPFを選択しただけでは、すべての機能が有効になるわけでも、パフォーマンスが保証されるわけでもありません。旧Docker libnetwork連携は1.20で削除されたため、Docker/Mesosを現在のインストール対象として、ここで相互に置き換え可能なもののように列挙すべきではありません。

### eBPFと主な機能

カーネルはeBPFプログラムをロードする前に検証し、サポートされるフックで実行できるようJITコンパイルします。これにより、カスタムカーネルモジュールなしでパケット処理と可観測性を実現できます。ただし、verifierはアプリケーションやポリシーの正しさを証明するものではありません。実際のスループット、レイテンシ、メモリ使用量は、プログラム、プラットフォーム、ワークロードによって異なります。

Ciliumは、L3/L4ポリシー、Envoy/DNS proxy連携によるL7ポリシー、オプションのWireGuard/IPsec、Serviceロードバランシング、Hubbleによるフロー可視化、ClusterMesh、BGP広告を提供します。XDPアクセラレーションはオプションであり、デバイスと設定によって利用可否が異なります。L7機能ではノードごとのEnvoyを使う場合があります。ztunnelによるワークロードIDには別途ベータ版の設定が必要です。agentをインストールしただけでは、すべてのメッシュ、暗号化、マルチクラスター機能が有効になるわけではありません。

### 他のネットワーキングプロジェクトとの比較

| プロジェクト | 接続性 / IPAM | ポリシーと関連機能 |
| --- | --- | --- |
| Cilium | ネイティブまたはオーバーレイルーティング。クラウドENIを含むIPAMモード | eBPFデータプレーン、Cilium/Kubernetesポリシー、L7連携、Hubble、オプションの暗号化 |
| Calico | Calicoまたは外部IPAMを使用するネイティブ/IPIP/VXLANプロファイル | Linux Iptables/Nftables/BPF、サポート対象のWindows HNS、OSS WireGuard、段階的なポリシー、独立したL7連携 |
| Flannel | VXLAN/host-gw/WireGuardなど、選択したバックエンドによるPod接続 | ルーティングデーモンはNetworkPolicyを適用しません。chartで`netpol.enabled`を指定してSIGsのnetwork-policy controllerをデプロイするか、別のポリシー実装と組み合わせます |
| AWS VPC CNI | VPC ENIのアドレス割り当て/ネットワーキング | サポート対象のEC2 Linuxノードでのネイティブなネットワークポリシーと、独立したSG-for-Pods機能。EKS Auto Modeは別のマネージド実装です |

ルーティングモードとパケット処理の実装は、同じ分類ではありません。Calicoはiptables/IPVSだけに限定されず、Flannelは暗号化バックエンドを使用でき、AWSのポリシーはセキュリティグループと同義ではありません。Service meshはオプションのレイヤーであり、クラスター間のVPC接続がTransit Gatewayに限定されるわけでもありません。普遍的なパフォーマンス順位ではなく、実測したワークロードと明確なサポートマトリクスを基準にしてください。

## アーキテクチャ

**Kubernetes API server**はKubernetes/Ciliumリソースを保存します。Cilium agentは関連する状態を監視し、各ノードのデータプレーンを設定します。Cilium Operatorは、選択したIPAMやID/コントローラー関連の処理など、クラスター単位の役割を担います。この基本アーキテクチャでは、クラスター全体に必須の独立した「Cilium API Server」Deploymentはありません。agentにはローカルAPIがあり、オプションのClusterMesh API serverは別の目的で使われます。

| コンポーネント | 役割 |
| --- | --- |
| Cilium Agent | ノードローカルのendpoint、ポリシー、ルーティング/Service状態、eBPFの管理 |
| Cilium Operator | クラスター単位の調整と、モードに応じた割り当て/コントローラー処理 |
| Envoy | 有効にしたL7ポリシー、ingress/Gateway、関連機能向けのユーザー空間proxy |
| Hubble server | agentと統合されたノードローカルのフローAPI |
| Hubble Relay / UI | フローストリームの集約 / Serviceマップとフローの表示 |
| Prometheusメトリクスエンドポイント | 独立した統計情報の収集。Relay/UIはメトリクスのスクレイピングパイプラインではありません |
| cilium / cilium-dbg / hubble | それぞれクラスター管理CLI / agent診断 / フロークライアント |

### ネットワーキングとパケット経路

ネイティブルーティングには到達可能なアンダーレイが必要です。トンネリングではVXLANまたはGeneveを使用します。AWS ENIとAzure IPAMは、各プラットフォーム固有の要件を伴う割り当て/連携方式です。CiliumのBGP Control Planeはルーターに到達可能性を広告しますが、**データパスを設定したり、クラスター内部のルーティングを提供したりするものではありません**。

XDP→TC→Podという一律のシーケンスはありません。Socket load balancingはパケットが生成される前に動作する場合があり、TC/netkitフックはデータパスに依存します。オプションのXDPは選択したトラフィックを高速化し、L7トラフィックはEnvoyを経由する場合があります。戻りトラフィックもNAT、conntrack、DSRの選択に依存します。選択したプロファイルについては、ネットワーキングとeBPFの各章を参照してください。

## Amazon EKSとの連携

何かをインストールする前に、実際のネットワーキングとコンピュートのプロファイルを選んでください。アドオン名/バージョンの例として挙げられる`cilium` / `v1.17.0-eksbuild.1`は、検証済みのAWSディストリビューションではなく、ここでインストールコマンドとして示すものでもありません。ベンダー提供のパッケージアドオンを検討する場合は、対象リージョンの実際のアドオンカタログ、発行元、ライセンス、サポート対象のコンピュートタイプを確認してください。

| EKSプロファイル | 確認事項 |
| --- | --- |
| 通常のEC2ノード、Cilium ENIがVPC CNIを置き換える | 上流/パートナー管理のCNI。AWSがサポートするEC2 CNIはVPC CNIです。CNIの管理主体、IAM、アドレス指定、ルート、ブートストラップ、ノード移行を計画してください |
| 通常のEC2ノード、AWS VPC CNI chaining | VPC CNIがインターフェース/IPAMを管理し、その後Ciliumがデータプレーンを接続します。既存のPodは再作成が必要で、L7/IPsecにはドキュメントに記載された制限があります |
| Hybrid Nodes | AWSの専用CNIガイドと、AWSが管理するCiliumビルドマトリクスに従ってください。上流の1.20.3がAWSで自動的にサポート対象ビルドになるわけではありません |
| Auto Mode | 代替CNI/ポリシープラグインはサポートされません。マネージドのNodeClass/ネットワーキング機能を使用してください |
| Fargate | 代替CNI/DaemonSetのインストールはサポートされません |
| Windows | Cilium agentの要件はLinuxです。この手順をWindowsワーカーに適用しないでください |

AWSの一般的な代替CNIページと、Hybrid専用ガイドでは、Calicoのサポートに関する記述が異なります。リポジトリ移行の例があるからといって、サポートが終了したことにはなりません。Hybrid Nodesでは、正確なディストリビューション、機能セット、サポート責任者を確認してください。Auto Modeでは、ノードローカルのCoreDNS/システムネットワーキングも、このガイドで扱う通常のEC2構成とは異なります。Auto Modeではないノードが混在する場合は、従来型のDNS Deploymentも引き続き必要です。

### Cilium ENIを使用する準備済みEC2クラスター

以下は**準備済みIPv4 EC2クラスター向けのCilium Helm values**であり、クラスター作成やインプレース移行の全手順ではありません。使用前に、次の点を確認してください。

1. サポート対象のEKS/KubernetesバージョンとLinux AMIを選び、CNIの管理主体を1つに定めます。既存のワークロードクラスターから`aws-node`を削除して手早く済ませようとしないでください。
2. Ciliumがノードを管理するまでワークロードが待機するよう、ノードのtaint/スケジューリングを準備します。上流のEKSガイダンスでは`node.cilium.io/agent-not-ready=true:NoExecute`を使用します。実際のノードライフサイクルで、evictionとブートストラップへの影響を評価してください。
3. サブネット容量、ENIクォータ/セキュリティグループ、ノードメタデータへのアクセス、operatorに必要なEC2権限を準備します。以下のロールARNは、適切な信頼設定を持つ**cilium-operator ServiceAccount**用ロールのプレースホルダーであり、valuesファイルで作成されるロールではありません。
4. この`kubeProxyReplacement: false`の例では、動作中のkube-proxyとDNSを維持してください。置き換えモードでは、別途、直接API/ブートストラップDNSの要件に従ってください。max-Podsには一律の110ではなく、実際のインスタンス/IPAM容量に基づいた値を選んでください。

`cilium-eni-values.yaml`として保存し、ロール/インターフェースの選択肢をレビュー済みの値に置き換えてください。

```yaml
eni:
  enabled: true
ipam:
  mode: eni
routingMode: native
kubeProxyReplacement: false
ipv4:
  enabled: true
ipv6:
  enabled: false
# egressMasqueradeInterfaces is intentionally omitted: it only affects iptables masquerade,
# and ENI mode leaves IPv4 masquerade off by default since 1.18.
serviceAccounts:
  operator:
    annotations:
      eks.amazonaws.com/role-arn: arn:aws:iam::111122223333:role/CiliumOperatorENI
```

```bash
helm repo add cilium https://helm.cilium.io/
helm repo update cilium
helm template cilium cilium/cilium --version 1.20.3 \
  --namespace kube-system -f cilium-eni-values.yaml > cilium-eni-rendered.yaml

# After preparing the cluster and reviewing the rendered configuration:
helm install cilium cilium/cilium --version 1.20.3 \
  --namespace kube-system -f cilium-eni-values.yaml
```

これらの設定は、インストールの管理者を通じて管理してください。キーを数個しか含まない`cilium-config`で置き換えると、ほかの必須設定が削除される可能性があります。旧` tunnel=disabled`値は`routingMode: native`に置き換えられています。ENIの割り当て/権限とSNATの動作は、引き続き実行時に検証する必要があります。レンダリングに成功しても、EC2ネットワーキングが利用可能である証明にはなりません。

**IPv6に関する補足:** 1.20.3のENI IPAMリファレンスではIPv6はベータ版とされていますが、EKSの前提条件ページでは引き続きIPv4のみのENI連携と記載されています。このガイドではIPv4の例を示し、どちらかの記述を本番EKSでのIPv6互換性の証明として扱うのではなく、ドキュメント間の不一致として記録しています。IPv6を別途設計する場合は、最新のENI/デュアルスタックサブネット要件を確認してください。

### VPC CNI chainingの代替構成

上流のchainingガイドでは、VPC CNI 1.11.2以降が必要とされ、次のプロファイルが説明されています。

```yaml
cni:
  chainingMode: aws-cni
  exclusive: false
enableIPv4Masquerade: false
routingMode: native
kubeProxyReplacement: false
```

これをENI置き換え用のvaluesに重ねるのではなく、**別の設定**として使用してください。割り当ては引き続きVPC CNIが担います。実際のマネージドアドオンは、過去の上流DaemonSetを適用するのではなく、その管理者を通じてアップグレードしてください。同じendpointで複数のポリシーエンジンが競合しないようにしてください。CNI chainを変更しても、既存のPodが遡ってCiliumに接続されることはありません。計画したロールアウトでPodを再作成し、endpointが管理されていることを確認してください。chainingにはL7ポリシー/IPsecの制限がドキュメントに記載されているため、このページの後半にあるすべての例がこのプロファイルで動作すると想定しないでください。

### ClusterMesh

ClusterMeshには、一意のクラスターID、互換性のあるバージョン、到達可能で重複しないPodネットワーク、認証済みAPI接続、適切な公開方式が必要です。LoadBalancer Serviceはクラウドリソースを作成する場合があり、意図的なネットワーク/セキュリティ設計が必要です。2つの公開エンドポイントを作成するだけでは、クラスターを安全に接続できません。選択したトポロジーについて、保守されている[ClusterMeshガイド](13-clustermesh-install-upgrade.md)と上級者向けの章に従ってください。

## インストールと設定

### クライアントツール

ワークステーションのOS/アーキテクチャに合った公式Cilium CLI 0.20.1およびHubble CLI 1.20.2のアセットを使用し、展開前に付属のチェックサムを検証してください。Linux ARM64とAMD64ではアセットが異なります。macOSでは対応するDarwinアセットを使用してください。CLIのバージョンはCilium agent/chartのバージョンとは別です。[検証済みのCLIインストール手順](../../service-mesh/cilium-service-mesh/README.md)を参照してください。

```bash
cilium version --client
hubble version
```

### クラウド以外のcluster-poolの例

以下の**代替例**は、kube-proxyとDNSがすでに動作している、準備済みの通常のLinuxクラスター向けです。例の`10.244.0.0/16` Pod範囲がクラスターと互換性があり、Service、ノード、VPC、接続ネットワークの範囲と重複しないことを確認してください。ENIモードではこのpool設定を使用しないでください。

```yaml
routingMode: tunnel
tunnelProtocol: vxlan
kubeProxyReplacement: false
ipv4:
  enabled: true
ipv6:
  enabled: false
ipam:
  mode: cluster-pool
  operator:
    clusterPoolIPv4PodCIDRList:
    - 10.244.0.0/16
    clusterPoolIPv4MaskSize: 24
hubble:
  enabled: true
  relay:
    enabled: true
  ui:
    enabled: true
  metrics:
    enabled:
    - dns
    - drop
    - tcp
    - flow
    - icmp
    - httpV2
```

`cilium-values.yaml`として保存し、固定したchartをレンダリングしてから、準備済みのクラスターにのみインストールしてください。

```bash
helm template cilium cilium/cilium --version 1.20.3 \
  --namespace kube-system -f cilium-values.yaml > cilium-rendered.yaml
helm install cilium cilium/cilium --version 1.20.3 \
  --namespace kube-system -f cilium-values.yaml
cilium status --wait
```

既存リリースの場合は、そのアップグレード/GitOpsプロセスを使い、管理対象のvaluesを保持して、バージョン固有のアップグレード手順に従ってください。`cilium install`を繰り返す例は、個別設定を変更するための一般的な方法ではありません。

| 選択肢 | 現行の設定と前提条件 |
| --- | --- |
| VXLAN/Geneve | `routingMode: tunnel`と`tunnelProtocol`を設定します。選択したカプセル化方式を許可し、経路に合わせてMTUを設定してください |
| ネイティブルーティング | `routingMode: native`を設定します。アンダーレイがPodアドレスをルーティングできる必要があります。`autoDirectNodeRoutes`には適切な直接接続が必要であり、任意の複数サブネットルーティングに使えるわけではありません |
| kube-proxy置き換え | 旧`strict`ではなく、`kubeProxyReplacement: true`または`false`を指定します。置き換えには、到達可能な`k8sServiceHost`/`k8sServicePort`と、ドキュメントに記載されたブートストラップ計画が必要です |
| WireGuard | カーネル/プラットフォームとpeer経路を確認したうえで、サポートされる暗号化モードを有効にします。あらゆる通信経路が自動的に暗号化されるわけではありません |
| IPsec | ドキュメントに記載されたkey Secret、鍵の配布/ローテーション、互換性のあるモードが必要です。Helmの有効化フラグだけでは不十分です |
| XDP/DSR/BBR | それぞれデバイス/カーネル/トポロジーに依存する別個の選択肢であり、汎用的なインストールプリセットではありません |

## NetworkPolicy

Kubernetesの`networking.k8s.io/v1` NetworkPolicyとCiliumの`cilium.io/v2`ポリシーは別個のAPIです。複数のallowポリシーは組み合わさることがあります。以下の例では、L4 allowによってL7制限が気付かないうちに回避されることがないよう、**準備済みの別々のテストnamespace**を使用します。結論を出す前に、実際のendpointを選択しているすべてのポリシーを確認してください。

### L4の例

`cilium-l4-demo`では、backend Podを選択し、同じnamespace内のfrontend PodからTCP 8080へのingressを許可します。

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-backend
  namespace: cilium-l4-demo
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
    - port: 8080
      protocol: TCP
```

### HTTPの例

別の`cilium-l7-demo` namespaceでは、backend Podを選択し、同じnamespace内のfrontend Podから、指定されたmethod/pathに対するTCP 8080上の平文HTTPを制限します。選択したCNIモードでL7 proxyが利用可能である必要があります。サポートされる終端設定がなければ、暗号化されたHTTPが自動的に検査されることはありません。

```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: allow-product-read
  namespace: cilium-l7-demo
spec:
  endpointSelector:
    matchLabels:
      k8s:app: backend
  ingress:
  - fromEndpoints:
    - matchLabels:
        k8s:app: frontend
        k8s:io.kubernetes.pod.namespace: cilium-l7-demo
    toPorts:
    - ports:
      - port: '8080'
        protocol: TCP
      rules:
        http:
        - method: GET
          path: ^/api/v1/products$
```

同じpeer/ポートに対して、条件を絞らないL4 allowを追加しないでください。そのようなallowを追加すると、より狭いL7制限の効果がなくなるとCiliumは説明しています。L7による拒否は、パケットdropではなくHTTP 403を返す場合があります。実際のendpoint IDを使って、許可されるGETリクエストと拒否されるmethod/pathをテストしてください。

### DNS/FQDNの例

`cilium-dns-demo`では、通常のCoreDNS PodへのDNSクエリーと、`api.example.com`について学習したアドレスへのTCP 443を許可します。このドメインは例なので、承認済みの宛先に置き換えてください。広範な`*.amazonaws.com`ワイルドカードはアカウント/リソースの境界にはならないため、ここでは使用しません。

```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: allow-api-domain
  namespace: cilium-dns-demo
spec:
  endpointSelector:
    matchLabels:
      k8s:app: web
  egress:
  - toEndpoints:
    - matchLabels:
        k8s:k8s-app: kube-dns
        k8s:io.kubernetes.pod.namespace: kube-system
    toPorts:
    - ports:
      - port: '53'
        protocol: ANY
      rules:
        dns:
        - matchPattern: '*'
  - toFQDNs:
    - matchName: api.example.com
    toPorts:
    - ports:
      - port: '443'
        protocol: TCP
```

DNSワイルドカードで許可されるのは、選択されたresolverへのクエリーであり、返されたすべてのアドレスへの接続ではありません。ただし、任意のDNS名を使えるため、必要に応じてDNS検索サフィックスを考慮し、クエリー名を制限してください。NodeLocal DNSや別のresolverを使う場合は、正しい宛先を選択する必要があります。FQDNポリシーはDNSから導出したIPの認可であり、TLSのホスト名検証やHTTP URLの認可ではありません。共有IPやアプリケーションのTLS/認証も引き続き重要です。

## Hubbleによる可観測性

上記のcluster-pool valuesでは、Relay/UIとコンポーネントのメトリクスを有効にしています。既存インストールでは、Hubbleの意図したvaluesを設定管理者を通じて適用してください。`cilium hubble enable --ui`はサポート対象の便利なコマンドですが、`cilium hubble enable --metrics=...`は0.20.1 CLIでサポートされるフラグではありません。代わりに、Helm valuesで`hubble.metrics.enabled`を設定してください。旧`http`と`httpV2`ハンドラーを同時に有効にしないでください。

1つ目のターミナルでRelayへのポートフォワードを実行したままにします。

```bash
cilium hubble port-forward --port-forward 4245
```

Hubble CLIをインストールした別のターミナルで、次を実行します。

```bash
hubble observe --server 127.0.0.1:4245 --namespace cilium-l7-demo
hubble observe --server 127.0.0.1:4245 --protocol http
hubble observe --server 127.0.0.1:4245 --from-label k8s:app=frontend --to-label k8s:app=backend
hubble observe --server 127.0.0.1:4245 --verdict DROPPED
hubble observe --server 127.0.0.1:4245 --http-status 403
```

このローカル環境での例は、Relay serverのデフォルト設定を前提としています。TLSを有効にしたRelayでは、対応するクライアントの信頼設定/認証が必要です。HTTPイベントが発生するには、トラフィックが設定済みのL7 proxyを通過する必要があります。`DROPPED`はデータパスの判定であり、アプリケーションリクエストの失敗すべてを表すわけではありません。UIのポートフォワードには`cilium hubble ui`を使い、Prometheusのtarget検出はメトリクス用に別途設定してください。Hubbleのフローストリーミングだけで、分散アプリケーションのトレーシングが実現するわけではありません。

## テストと運用

接続性/パフォーマンスのコマンドはテスト用ワークロードを作成し、ポリシーを変更したり、大量のトラフィックを生成したりする場合があります。レビュー済みのテストnamespace/環境と権限を使用してください。この監査では、クラスターに対してこれらのコマンドを実行していません。

```bash
cilium connectivity test --help
cilium connectivity perf --help
```

パフォーマンス用サブコマンドは`cilium connectivity perf`です。`connectivity test --test=performance`はテスト名のフィルターを指定するだけであり、パフォーマンス測定を実行するコマンドではありません。スループット/レイテンシを比較する前に、ソフトウェアのバージョン、トポロジー、トラフィック、生データを記録してください。

調査では、管理用CLIと**agent側の`cilium-dbg`を区別してください**。

```bash
cilium status --verbose
kubectl get cnp,ccnp -A
kubectl get pods -n kube-system -l k8s-app=cilium -o wide

# Choose the agent Pod on the affected node.
CILIUM_POD=replace-with-actual-cilium-pod
kubectl exec -n kube-system "$CILIUM_POD" -c cilium-agent -- cilium-dbg endpoint list
kubectl exec -n kube-system "$CILIUM_POD" -c cilium-agent -- cilium-dbg map list
kubectl exec -n kube-system "$CILIUM_POD" -c cilium-agent -- cilium-dbg metrics list
kubectl logs -n kube-system "$CILIUM_POD" -c cilium-agent --since=15m --tail=200 --timestamps
```

`cilium endpoint list`、`cilium bpf maps list`、`cilium metrics list`は、管理用CLIの同等コマンドではありません。`cilium sysdump`で診断資料を収集できます。収集されたインフラストラクチャ/ログデータを保護してください。agentがReadyであることやスクレイピングに成功することは、アプリケーションテストやポリシーの否定テストの代わりにはなりません。

### 運用上の優先事項

- mapの事前割り当て、XDP、DSR、BBR、固定デバイスパターンを有効にする前に測定してください。これらはリソースを消費したりパケット経路を変えたりするため、機能ごとの確認が必要です。
- 選択した範囲でdefault-denyを導入し、DNS、API、ID、アプリケーションの依存関係を明示的に許可してください。確立済みの接続だけでなく、新しいPodやアップグレード時の移行についても確認してください。
- 暗号化、証明書/鍵のローテーション、ポリシー適用、可観測性は、個別の受け入れ確認項目として扱ってください。利用可能な管理/復旧経路を維持してください。
- 現行のプラットフォームマトリクスとサポート対象のアップグレードパスを確認してください。過去のリリース発表だけでは、現在のデプロイ互換性は確認できません。

## 徹底解説の目次

**[Ciliumの概要と基本概念](01-introduction.md)**
- Ciliumの概要と歴史
- コンテナネットワーキングの基礎
- CNI（Container Network Interface）の理解
- Ciliumの差別化要素

**[eBPF技術の徹底解説](02-ebpf.md)**
- eBPF技術の概要と歴史
- カーネル内部でのeBPFの動作
- eBPFプログラムの種類とmap
- CiliumでのeBPF活用

**[ネットワーキングモデルとVXLAN](03-networking.md)**
- コンテナネットワーキングモデルの比較
- VXLAN技術の徹底解説
- Ciliumのオーバーレイネットワーキング
- パフォーマンス最適化手法
- ルーティングの仕組み（カプセル化とネイティブルーティング）
- クラウドプロバイダーのネットワーキング（AWS ENI、Google Cloud）

**[IPAMとネットワークポリシー](04-ipam-policy.md)**
- IPアドレス管理（IPAM）の戦略
- KubernetesとCiliumのIPAM連携
- ネットワークポリシーの設計と実装
- マルチクラスターのシナリオ
- IPAMモードの徹底解説（クラスター範囲、Kubernetesホスト範囲、マルチプール）
- クラウドプロバイダーのIPAM（Azure IPAM、AWS ENI、GKE）
- CRDベースのIPAM

**[L2-L7ネットワーキングとロードバランシング](05-l2-l7-networking.md)**
- OSIモデルの各層（L2、L3、L4、L7）の理解
- Ciliumのレイヤー別機能
- Service meshとの連携
- ロードバランシングのアーキテクチャ
- masqueradingの設定と実装モード
- IPv4フラグメントの処理

**[セキュリティと可視性](06-security-visibility.md)**
- Ciliumのセキュリティ機能
- ネットワークの可視性と監視
- Hubbleのアーキテクチャと使い方
- リアルタイムの脅威検知

**[高度なトピックと実際の事例](07-advanced-topics.md)**
- パフォーマンス調整とトラブルシューティング
- 大規模デプロイ戦略
- 実際のユースケースの事例研究
- 今後のロードマップと開発の方向性

**[eBPFデータパスの内部](08-ebpf-datapath-internals.md)**
- プログラムセット、アタッチポイント、tail call
- BPF mapの一覧、サイズ設定、コンパイル/ロードの流れ
- ポリシー適用経路とHubbleイベントパイプライン

**[オーバーレイルーティングとネイティブルーティング](09-overlay-native-routing.md)**
- VXLAN/Geneve、VNI内のID、MTU、パケット経路
- ネイティブルーティング、masquerading、ホストルーティング、DSR、netkit
- EKSの判断表：オーバーレイ、ENI、VPC CNI chainingの比較

**[IPAMの徹底解説](10-ipam-deep-dive.md)**
- すべてのIPAMモード、サイズ計算、判断マトリクス
- Multi-pool、`CiliumPodIPPool`、ENI、LB IPAM、Node IPAM
- 枯渇のトラブルシューティングと1.21 APIの変更

**[BGP、ロードバランサーIP、egress](11-bgp-lb-egress-edge.md)**
- BGP Control Plane v2 CRD、広告、調査
- L2アナウンス、Egress Gateway、Local Redirect Policy
- Gateway APIの要件と、内部限定のEKS公開

**[mTLS、暗号化、ID](12-mtls-encryption-identity.md)**
- IDモデル、ポリシーの意味、監査モード
- Mutual Authenticationの変遷、ztunnelワークロードmTLS
- WireGuard、IPsec、Hubble、証明書管理

**[バージョン、インストール/アップグレード、Cluster Mesh](13-clustermesh-install-upgrade.md)**
- 1.17～1.21の機能マトリクス、アップグレードとロールバックのルール
- EKSのインストール固有事項、Cluster Mesh、MCS-API

## 追加リソース

- [ネットワーキング概念の徹底解説](networking-concepts.md)
- [用語集と略語](glossary.md)

## 参考資料

- [Cilium 1.20のKubernetes互換性](https://github.com/cilium/cilium/blob/v1.20.3/Documentation/network/kubernetes/compatibility.rst)
- [Ciliumのシステム要件](https://github.com/cilium/cilium/blob/v1.20.3/Documentation/operations/system_requirements.rst)
- [EKSの前提条件](https://github.com/cilium/cilium/blob/v1.20.3/Documentation/installation/requirements-eks.rst)
- [Cilium ENI IPAM](https://github.com/cilium/cilium/blob/v1.20.3/Documentation/network/concepts/ipam/eni.rst)
- [AWSの代替CNIサポート](https://docs.aws.amazon.com/eks/latest/userguide/alternate-cni-plugins.html)
- [AWS Hybrid Nodes CNI](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html)
- [Cilium L7ポリシーの意味](https://github.com/cilium/cilium/blob/v1.20.3/Documentation/security/policy/layer7.rst)
- [Hubbleプロジェクト](https://github.com/cilium/hubble)
- [Flannelのネットワーキングとポリシー連携](https://github.com/flannel-io/flannel)
- [Calico比較用語](../calico/glossary.md)

## クイズ

このセクションで学んだ内容を確認するには、[Cilium徹底解説クイズ](../../quizzes/networking/cilium/01-introduction-quiz.md)に挑戦してください。
