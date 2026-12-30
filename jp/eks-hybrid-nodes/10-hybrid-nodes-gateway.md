# EKS Hybrid Nodes Gateway

< [前へ: Bare Metal OS Setup](./09-bare-metal-os-setup.md) | [目次](./README.md) >

> **検証ベースライン**: Gateway/chart 1.0.2。EKS がサポートする Kubernetes バージョンと、Gateway の前提条件を満たす AWS メンテナンス版 Cilium リリースを使用してください。
> **最終更新日**: 2026年10月18日

実機での検証: [EKS Hybrid Nodes gateway leader failover, cloud bursting and on-premises GPU inference](https://blog.atomai.click/eks-hybrid-nodes-demos/)（韓国語）。オンプレミス環境をシミュレートしたクラスターで実行しています。

---

## 概要

EKS Hybrid Nodes Gateway は、Amazon VPC と、オンプレミスまたはエッジ環境の Hybrid Nodes 上で実行される Kubernetes Pod との接続を自動化する、オープンソースのネットワーキングコンポーネントです。2026年4月21日に一般提供が発表され、Gateway が管理する Pod ルートと VXLAN 転送状態を自動化します。アンダーレイの到達性、ルーティングの所有権、ファイアウォール/MTU の計画、ロールアウトとクリーンアップには、引き続き明示的な設定が必要です。

Gateway は、VPC 内の専用 EC2 Gateway インスタンスと、オンプレミスの Cilium 管理下にある Hybrid Nodes の間に VXLAN トンネルを確立します。VPC のルートテーブルを自動的に設定し、転送データベース（FDB）エントリを管理するとともに、Cilium VTEP（VXLAN Tunnel Endpoint）統合を設定します。これにより、VPC 内の Pod は Hybrid Nodes 上の Pod と直接通信できます。ただし、転送が正常に行われるかどうかは、確認済みのアンダーレイ、CNI、IAM、セキュリティルール、アプリケーションの通信経路にも依存します。

**主な特徴:**

- **オープンソース**: [github.com/aws/eks-hybrid-nodes-gateway](https://github.com/aws/eks-hybrid-nodes-gateway) で完全に公開されています
- **Gateway ソフトウェア料金なし**: EC2、ストレージ、Auto Mode の料金（Gateway ノードが Auto Mode 上で実行される場合のみ。マネージドまたはセルフマネージドのノードグループも利用可能）、AZ 間トラフィック、接続、可観測性には引き続き料金が発生します
- **ルート管理の自動化**: リーダーは設定済みの集約 VPC Pod ルートを設定します。各レプリカはそれぞれ、CiliumNode ごとのローカルなトンネル状態を調整します
- **高可用性**: フェイルオーバー用に、Lease ベースのリーダー選出を行う 2 レプリカの Deployment をサポートします
- **Cilium との統合**: Cilium の VTEP 機能を利用して、VXLAN トンネルを介した Pod 間の透過的なルーティングを可能にします

### 学習目標

このドキュメントを読み終えると、次のことができるようになります。

1. VXLAN トンネリング、リーダー選出、VPC ルート管理を含む、EKS Hybrid Nodes Gateway の**アーキテクチャを説明する**
2. IAM ロール、セキュリティグループ、Cilium VTEP 統合を含め、Helm を使用して Gateway を**デプロイし、設定する**
3. VPC Pod と Hybrid Node Pod の双方向の**トラフィックフローを追跡する**
4. 複数レプリカの Gateway Deployment で**高可用性を実装し**、フェイルオーバー時の動作を理解する
5. 監視、スケーリング、一般的な障害シナリオなど、Gateway Deployment を**運用し、トラブルシューティングする**
6. Hybrid Nodes のネットワーキング方式を**比較し**、Gateway と手動ルーティングのどちらを使うか判断する
7. 本番環境の Gateway Deployment において、セキュリティ、パフォーマンス、コスト最適化の**ベストプラクティスを適用する**

### 問題: Hybrid 環境における Pod ルーティングの手動設定

Gateway が利用可能になる前は、VPC と Hybrid Nodes 間の Pod レベルの通信を有効にするために、多くの手作業が必要でした。

```
Before Gateway (Manual Approach):
=================================

1. Configure BGP peering between on-prem routers and VPC (or use static routes)
2. Manually manage VPC route table entries for every hybrid Pod CIDR
3. Set up and maintain VPN tunnels or Direct Connect with proper route propagation
4. Handle route updates when nodes join/leave the cluster
5. Troubleshoot routing asymmetries and MTU issues across multiple hops
6. Maintain custom scripts or controllers to keep routes in sync

After Gateway (Automated Approach):
====================================

1. Deploy gateway via Helm chart
2. Gateway automatically:
   - Creates VXLAN tunnels to hybrid nodes
   - Programs VPC route table entries
   - Configures Cilium VTEP for transparent routing
   - Handles failover via leader election
   - Updates routes as nodes come and go
```

Gateway によって、複雑でエラーが発生しやすく、複数チームにまたがっていたネットワーキングの課題が、少数の設定値で行える単一の Helm インストールへと変わります。

---

## アーキテクチャの詳細

### アーキテクチャの概要

EKS Hybrid Nodes Gateway は VPC とオンプレミスネットワークの境界に配置され、Pod トラフィックを VXLAN ベースでブリッジします。次の図は、全体的なアーキテクチャを示しています。

![クラウドの EC2 ワーカー上にあるリーダー Gateway とスタンバイ Gateway がローカルのトンネル状態を維持し、設定済みの VPC ルートがアクティブなリーダーへトラフィックを誘導します。](../.gitbook/assets/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-0.html)

### VXLAN トンネルの仕組み

Gateway は VXLAN（Virtual Extensible LAN）を使用して、VPC とオンプレミス環境の間で Pod トラフィックをカプセル化します。トンネルの確立と維持の仕組みは次のとおりです。

#### Gateway 側の VXLAN インターフェイス

EC2 インスタンス上で Gateway Pod が起動すると、次のパラメーターを持つ `hybrid_vxlan0` ネットワークインターフェイスが作成されます。

| パラメーター | 値 | 説明 |
|-----------|-------|-------------|
| **インターフェイス名** | `hybrid_vxlan0` | Gateway 上の VXLAN トンネルインターフェイス |
| **VNI（VXLAN Network Identifier）** | 2 | Cilium VTEP 経路と互換性のある Gateway のデフォルト値。CiliumVTEPConfig のフィールドではありません |
| **UDP ポート** | 8472 | Gateway/Cilium の VXLAN ポート。VXLAN の IANA 割り当てポートは 4789 です |
| **ローカル IP** | Gateway EC2 インスタンスのプライベート IP | VXLAN カプセル化パケットの送信元 IP |
| **ラーニング** | 無効 | FDB エントリは Gateway が静的に設定します |

Gateway は netlink を使ってこのインターフェイスを作成します。以下は概念的な説明であり、コントローラーと並行して実行するコマンドではありません。バージョン 1.0.2 では、このインターフェイスに IP アドレスは割り当てられません。外側のトンネルでは Gateway ノードのプライベート IP を使用します。

```bash
# Conceptual equivalent of what the gateway does programmatically
ip link add hybrid_vxlan0 type vxlan \
    id 2 \
    local <gateway-private-ip> \
    dstport 8472 \
    nolearning

ip link set hybrid_vxlan0 up
```

#### FDB、ARP、ルートの設定

ノードリコンサイラーは、`eks.amazonaws.com/compute-type: hybrid` ラベルが付いた `CiliumNode` オブジェクトを監視します。各 Gateway レプリカで実行され、ノードの内部 IP と割り当て済み Pod CIDR から、次の 3 種類のローカルエントリを設定します。

```text
Per Hybrid Node, the gateway programs:
=======================================

1. FDB (Forwarding Database) Entry:
   deterministic node MAC → hybrid node's internal IP
   → Tells the VXLAN interface where to send encapsulated frames for this node

2. ARP Entry:
   hybrid node's internal IP → deterministic node MAC
   → Pre-populates ARP so the gateway can immediately forward packets without ARP discovery

3. Route Entry:
   hybrid node's Pod CIDR via its internal IP, dev hybrid_vxlan0, onlink
   → Directs Pod traffic for this node's CIDR through the VXLAN tunnel
```

コントローラーは Cilium インターフェイスの MAC アドレスを検出するのではなく、ノードの IPv4 アドレスからリモート MAC を導出します。この経路では、静的な neighbor/FDB エントリにより動的ラーニングへの依存を避けます。それでも、調整エラー、古いエントリ、アンダーレイの障害によって転送が中断されることがあります。これらのローカルルートは VPC のルートテーブルエントリとは別のものです。

#### Hybrid Node 側（Cilium VTEP）

Hybrid Node 側では、Cilium の VTEP（VXLAN Tunnel Endpoint）機能がトンネルを終端します。Gateway は `CiliumVTEPConfig` カスタムリソースを使って自身をリモート VTEP として登録します。これにより、Hybrid Nodes 上の各 Cilium エージェントに次の内容が通知されます。

1. VPC CIDR 宛てのトラフィックを VXLAN カプセル化する
2. カプセル化したトラフィックを Gateway の IP アドレスに送信する
3. VXLAN トンネルでは VNI 2、UDP ポート 8472 を使用する

```yaml
# CiliumVTEPConfig created and managed by the gateway
apiVersion: cilium.io/v2
kind: CiliumVTEPConfig
metadata:
  name: hybrid-gateway
spec:
  endpoints:
    - name: vpc-gateway
      tunnelEndpoint: "10.0.1.5"      # Actual leader node IP
      cidr: "10.0.0.0/16"            # One VPC prefix per endpoint
      mac: "82:36:6c:89:e6:ad"       # Illustrative; read the leader's actual VXLAN MAC
```

Hybrid Node 上の Pod が VPC の IP アドレス（クラウド側の Pod や AWS サービスのエンドポイントなど）宛てにトラフィックを送信すると、Cilium エージェントは次の処理を行います。

1. 宛先が CiliumVTEPConfig のエンドポイントの `cidr` に一致するか確認する
2. パケットを VNI 2 で VXLAN カプセル化する
3. 外側の UDP パケットをポート 8472 で Gateway の IP アドレスへ送信する
4. Gateway がカプセル化を解除し、内側のパケットを VPC に転送する

### リーダー選出と高可用性

Chart のデフォルトは 2 レプリカの Deployment です。両方のレプリカがローカルの VXLAN/FDB/neighbor/route を維持します。AWS VPC ルートと、コントローラーが管理する `hybrid-gateway` という名前の `CiliumVTEPConfig` を更新するのはリーダーだけです。

#### Lease ベースのリーダー選出

リーダー選出には、標準の Kubernetes Lease リソースを使います。

```yaml
apiVersion: coordination.k8s.io/v1
kind: Lease
metadata:
  name: hybrid-gateway-leader
  namespace: eks-hybrid-nodes-gateway
spec:
  holderIdentity: "gateway-node-hostname_example-uuid"
  leaseDurationSeconds: 3
  acquireTime: "2026-06-28T10:00:00Z"
  renewTime: "2026-06-28T10:00:10Z"
  leaseTransitions: 3
```

この Lease は説明のための観測例であり、適用するマニフェストではありません。holder identity は必ずしも Pod 名ではありません。運用操作を行う前に、対応するノード/Pod を特定してください。次のバイナリーフラグで選出のタイミングを制御します。chart 1.0.2 には `leaderElection` values オブジェクトはありません。

| パラメーター | デフォルト値 | 説明 |
|-----------|---------------|-------------|
| `--leader-election-lease-duration` | 3s | 選出 Lease の有効期間 |
| `--leader-election-renew-deadline` | 2s | リーダーの更新期限 |
| `--leader-election-retry-period` | 1s | 選出の再試行間隔 |

#### リーダーの役割

リーダー Pod は次の役割を担います。

1. **VPC ルートテーブル管理**: 指定された VPC ルートテーブルにルートを作成、更新し、Hybrid Pod CIDR をリーダーの EC2 インスタンス ENI に向ける
2. **CiliumVTEPConfig 管理**: CiliumVTEPConfig リソースを作成、更新し、Hybrid Nodes の VTEP トラフィックをリーダーの EC2 インスタンス IP に向ける
3. **FDB/ARP/route の設定**: すべての Hybrid Node のエントリをローカル VXLAN インターフェイスに設定する
4. **ノード監視**: スタンバイと同様に CiliumNode オブジェクトを監視し、ローカルのトンネルエントリを更新する。ノードイベントごとに AWS ルートを作成/削除するわけではありません

#### スタンバイの役割

スタンバイ Pod は次の処理を行います。

1. **VXLAN トンネルを維持する**: `hybrid_vxlan0` インターフェイスをアクティブな状態に保ち、FDB/ARP/route エントリを設定する
2. **VPC ルートを設定しない**: VPC ルートテーブルを変更するのはリーダーだけです
3. **CiliumVTEPConfig を更新しない**: VTEP 設定を更新するのはリーダーだけです
4. **Lease を監視する**: リーダーに障害が発生した場合に備えて、Lease の取得を継続的に試みる

### VPC ルートテーブルの自動管理

リーダーになると、Gateway は各設定済みルートテーブルで、設定された集約 `podCIDRs` のルートを作成または置換します。AWS ルートを先に更新し、その後 CiliumVTEPConfig を upsert します。CiliumNode の調整はこれとは独立しており、各レプリカ上で各ノードのローカルなトンネルエントリを維持します。

![CiliumNode イベントにより、各レプリカ上のローカルトンネルエントリが更新されます。別個のリーダー設定処理が集約 AWS ルートを更新した後に VTEP エンドポイントを更新します。ノード離脱ごとに AWS ルートを削除することはありません。](../.gitbook/assets/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-1.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-1.html)

Gateway は EC2 API を使用してルートを管理します。

| API 呼び出し | 使用するタイミング | 目的 |
|----------|-----------|---------|
| `ec2:DescribeRouteTables` | アクセス確認とリーダー設定 | 明示的に設定されたルートテーブルを読み取る |
| `ec2:CreateRoute` | 設定済み CIDR ルートが存在しない場合のリーダー設定 | 集約 Pod CIDR ルートを追加する |
| `ec2:ReplaceRoute` | 対象が異なる場合のリーダー設定 | 設定済みルートを現在のリーダーのプライマリ ENI に向け直す |
| `ec2:DescribeInstances` | 起動時、フェイルオーバー時 | Gateway EC2 インスタンスの ENI ID を検出する |

Gateway の実行時処理は `DeleteRoute` を呼び出しません。Helm の削除でも AWS ルートはクリーンアップされません。同一 CIDR に対する既存ルートは、別のシステムが作成したものであっても置換される可能性があります。インストール前に、所有権と切り替え/ロールバック計画を確認してください。

これらの仕様は、[1.0.2 の実装](https://github.com/aws/eks-hybrid-nodes-gateway/tree/v1.0.2/internal)および [AWS の運用ガイダンス](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-gateway-operations.html)と照合済みです。API の読み取り、readiness 状態、リーダーメトリクスだけでは、エンドツーエンドの転送が機能していることは証明できません。

### コンポーネント間の連携の概要

次の図は、各コンポーネントの連携を示しています。

![クラウド EC2 ワーカー上の Gateway レプリカが CiliumNode を監視し、リーダーは集約 AWS ルートと CiliumVTEPConfig エンドポイントを設定します。](../.gitbook/assets/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-2.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-2.html)

---

## 前提条件

EKS Hybrid Nodes Gateway をデプロイする前に、以下の前提条件をすべて満たしていることを確認してください。

### EKS クラスターの設定

| 要件 | 詳細 |
|-------------|---------|
| **EKS バージョン** | EKS と選択したアドオンが現在サポートしているバージョン |
| **アドレスファミリー** | IPv4。VPC、Service、リモートノード、リモート Pod の各ネットワークが重複していないこと |
| **Hybrid Nodes** | 設定済みでクラスターに参加している Hybrid Node が少なくとも 1 つあること |
| **認証モード** | `API` または `API_AND_CONFIG_MAP` |
| **エンドポイントアクセス** | Public のみ、または Private のみ（「Public and Private」は不可） |
| **リモート Pod ネットワーク** | クラスター内の Hybrid Nodes に Pod CIDR が設定されていること |

### CNI の要件

Gateway には特定の CNI 設定が必要です。

| 場所 | CNI | バージョン | VTEP のサポート |
|----------|-----|---------|--------------|
| **マネージド/セルフマネージドのクラウドノード** | Amazon VPC CNI | サポート対象のアドオンバージョン。Hybrid ClusterIP SNAT 除外を設定すること | 不要 |
| **Auto Mode のクラウドノード** | 組み込みネットワーキング | Auto Mode がサポートする設定を使用すること | 不要 |
| **Hybrid Nodes** | AWS メンテナンス版 Cilium | [CNI の設定](#cni-configuration)に記載されたブランチの最低要件を満たすこと | VTEP を有効化し、L7 proxy を無効化すること |

> この Gateway の実装には AWS Cilium VTEP 統合が必要です。Calico 互換のコントローラーではありません。CNI/L7 の要件が合わない場合は、別途サポートされているルーティング可能な Pod の設計を使用してください。[Hybrid クラスター作成の要件](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cluster-create.html)では、Hybrid Nodes に対して API/API_AND_CONFIG_MAP 認証、IPv4、および Public のみまたは Private のみのエンドポイント接続が必要です。

### ネットワーク接続

VPC とオンプレミス環境の間に、プライベート接続がすでに確立されている必要があります。

| 接続タイプ | 使用する状況 | 備考 |
|-------------------|-------------|-------|
| **AWS Direct Connect** | 一貫した低レイテンシーが求められる本番ワークロード | 専用接続。耐障害性とレイテンシーは実際の冗長化設計によって異なります |
| **AWS Site-to-Site VPN** | 標準的なハイブリッド接続 | IPsec 接続。スループットは選択したトンネルの仕様、パケット構成、ルーティングによって異なります |
| **Transit Gateway + VPN** | 複数 VPC の環境 | VPN の終端を集約し、スループット向上のための ECMP をサポートします |
| **カスタム VPN（例: WireGuard）** | 特殊な要件がある場合 | セルフマネージドのトンネル。AWS VPN の制限が問題になる場合に有用です |

> **注**: Gateway は VPC とオンプレミス間の基本接続を確立しません。既存の接続上に VXLAN オーバーレイを追加し、Pod レベルのルーティングを行います。

### EC2 Gateway インスタンス

Gateway Pod を実行するには、VPC 内に少なくとも 2 つの EC2 インスタンスが必要です。

```yaml
# Recommended EC2 instance configuration for gateway nodes
Instance type: c6i.large (2 vCPU, 4 GiB RAM) or larger
AMI: Amazon Linux 2023 (EKS optimized)
Placement: Spread across at least 2 Availability Zones
EBS: 20 GiB gp3 (minimal storage needed)
```

Gateway インスタンスには、次の要件があります。

1. クラウド EC2 ノードとして登録されていること。マネージド/セルフマネージドの AWS VPC CNI と Auto Mode の組み込みネットワーキングを区別してください
2. 適切なノードロールと、別途スコープを設定した Gateway ワークロードロールを持つこと（[IAM の設定](#iam-configuration)を参照）
3. Gateway Pod のスケジューリング用ラベルが付いていること（[インストール](#installation-and-configuration)を参照）

### セキュリティグループの設定

実際のノード/Pod CIDR と、確認済みのポートを使用してください。UDP8472 だけでは、すべてのアプリケーション経路やコントロールプレーン経路は確立されません。次の通信を分けて確認してください。

| 通信 | 必要な確認 |
|---|---|
| Gateway のプライマリ IP ↔ Hybrid Node の IP | 外側の VXLAN UDP8472 を双方向で許可すること |
| クラウドワークロード ↔ Hybrid Pod | 想定する内側のアプリケーションプロトコル/ポートと、その戻りトラフィック |
| ノード → Kubernetes API、AWS API/レジストリ、DNS | 実際のエンドポイント/リゾルバー、TCP443、必要な DNS 経路 |
| コントロールプレーン → kubelet | 対象ノードへの TCP10250。ノードからの送信 API443 通信とは別に確認すること |
| Prometheus → Gateway | TCP10080 を対象のスクレイプ送信元に制限すること |

セキュリティグループ、ステートレス NACL、オンプレミスファイアウォールは別々に考慮してください。必要なアプリケーション通信の代わりとして、VPC 全体からの受信を許可する包括的なルールを追加しないでください。交換用キャパシティを含む、リーダーになり得るすべてのノード IP を保護してください。

#### Terraform セキュリティグループの例

承認済みのルールマトリクスは、既存のノード/ネットワーク Terraform スタックで管理してください。Gateway 専用の UDP ルールは断片であり、完全なノードセキュリティグループではありません。クラスターのブートストラップ、DNS、API、アプリケーションの要件を維持し、最終的な plan を確認してください。制限のない重複 SG を作成し、VXLAN ルールがあるから安全だと考えるのは避けてください。

### オンプレミスファイアウォールの設定

Elastic IP ではなく、プライベートアンダーレイ経由で到達可能な Gateway の**プライベートノード IP**を使用してください。リーダー/スタンバイ候補すべてに必要な UDP8472 経路を許可し、Kubernetes API/kubelet、DNS、アプリケーション通信は別途確認してください。Auto Mode などのノードマネージャーが Gateway インスタンスを交換したときは、ファイアウォールの更新を調整してください。この章も静的な SG 表も、実際のファイアウォール経路を証明するものではありません。

対象のプライマリ ENI で送信元/宛先チェックを確認してください。Auto Mode では NodeClass の転送設定を使用します。マネージド/セルフマネージドのプロビジョニングでは、必要な ENI の変更を管理します。以下のコマンドは現在値を読み取るだけです。

```bash
: "${AWS_REGION:?Set the reviewed Region}"
: "${GATEWAY_PRIMARY_ENI_ID:?Set the verified gateway primary ENI}"
aws ec2 describe-network-interface-attribute --region "$AWS_REGION" \
  --network-interface-id "$GATEWAY_PRIMARY_ENI_ID" --attribute sourceDestCheck
```

### MTU に関する考慮事項

IPv4 VXLAN では、内側の Ethernet ヘッダーを含めて通常 50 バイトが追加されます。EC2 インターフェイスの最大値ではなく、エンドツーエンドで実効となるアンダーレイ MTU を使用してください。以下の元の MTU 値は計画用の例であり、測定済みの経路結果や、DX/VPN に普遍的に適用できる設定値ではありません。

| コンポーネント | 推奨 MTU | 備考 |
|-----------|----------------|-------|
| Gateway EC2 インスタンス | 9001（ジャンボフレーム） | VPC 内のほとんどの EC2 インスタンスタイプのデフォルト |
| オンプレミスの Hybrid Nodes | 1500 以上 | ネットワークインフラによって異なります |
| VXLAN インターフェイス（実効値） | Path MTU - 50 | 例: Path MTU が 1500 の場合は 1450 |
| Direct Connect | 9001（ジャンボフレーム） | DX 接続が対応している場合 |
| VPN トンネル | 1399-1500 | VPN の設定によって異なります |

VPC とオンプレミス間のネットワーク経路で標準の 1500 MTU を使用する場合:

```
Effective Pod MTU calculation:
Physical MTU:        1500 bytes
VXLAN overhead:      - 50 bytes (outer IPv4 + outer UDP + VXLAN + inner Ethernet headers)
VPN overhead (IPsec): - 57-73 bytes (if applicable)
Effective Pod MTU:   ~1377-1450 bytes
```

Hybrid Nodes 上の Cilium は、適切な MTU で設定できます。

```yaml
# Cilium Helm values for hybrid nodes
mtu: 1400  # Illustrative only; replace using validated path MTU and chosen Cilium datapath.
```

---

## IAM の設定

### 必要な IAM 権限

Gateway ワークロードロールは、EC2 ノードロールや、オペレーターのプロビジョニング/クリーンアップ権限とは分けてください。[AWS の開始ガイド](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-gateway-getting-started.html)では EKS Pod Identity が推奨されています。適格なマネージド/セルフマネージドノードでは Agent が利用可能である必要があります。Auto Mode は Pod Identity のサポートを提供します。既存のインストールを確認せず、アドオンを作成しないでください。

Gateway の実行時アクションは `ec2:DescribeRouteTables`、`ec2:DescribeInstances`、`ec2:CreateRoute`、`ec2:ReplaceRoute` です。Describe 操作には `Resource: "*"` が必要です。Region は制限してください。ルート書き込みでは、正確なルートテーブル ARN と VPC 条件を指定できます。廃止済みルートの削除はオペレーターの作業であり、実行時の権限ではありません。

### スコープを限定した IAM ポリシー（本番環境向けに推奨）

アカウント、Region、VPC、ルートテーブル ID を確認済みのインベントリに合わせて置き換えた後、以下を `gateway-permissions.json` として保存してください。これらは例示用の識別子であり、この監査によってプロビジョニングされるリソースではありません。このポリシーは、指定ルートテーブル内でロールが変更できる宛先 CIDR を制限しません。ルーティングのセキュリティ境界として扱い、Gateway values の編集や ServiceAccount の使用を許可するユーザーを管理してください。

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadGatewayRoutingMetadata",
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeRouteTables",
        "ec2:DescribeInstances"
      ],
      "Resource": "*",
      "Condition": {
        "StringEquals": {
          "aws:RequestedRegion": "ap-northeast-2"
        }
      }
    },
    {
      "Sid": "ManageOnlyOwnedRouteTables",
      "Effect": "Allow",
      "Action": [
        "ec2:CreateRoute",
        "ec2:ReplaceRoute"
      ],
      "Resource": [
        "arn:aws:ec2:ap-northeast-2:111122223333:route-table/rtb-0abc123456789def0",
        "arn:aws:ec2:ap-northeast-2:111122223333:route-table/rtb-0def456789abc1230"
      ],
      "Condition": {
        "StringEquals": {
          "ec2:Vpc": "arn:aws:ec2:ap-northeast-2:111122223333:vpc/vpc-0123456789abcdef0"
        }
      }
    }
  ]
}
```

ルートテーブル ARN と `ec2:Vpc` のスコープ設定は、[EC2 ルートテーブルのポリシー例](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ExamplePolicies_EC2.html)に沿っています。Describe リクエストが成功しても、CreateRoute/ReplaceRoute の権限があるとは限りません。切り替え前に、承認済み環境で権限とルート所有権をテストしてください。

### Terraform による IAM の設定

Pod Identity の場合、クラスター ARN を正確な値に置き換え、この信頼ポリシーを `gateway-trust.json` として保存してください。条件がクラスター、namespace、ServiceAccount を識別するため、セッションタグを有効のままにする必要があります。IAM 権限に加えて、Pod/ServiceAccount の作成と Pod Identity association の管理も制限してください。

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "pods.eks.amazonaws.com"
      },
      "Action": [
        "sts:AssumeRole",
        "sts:TagSession"
      ],
      "Condition": {
        "StringEquals": {
          "aws:RequestTag/eks-cluster-arn": "arn:aws:eks:ap-northeast-2:111122223333:cluster/hybrid-production",
          "aws:RequestTag/kubernetes-namespace": "eks-hybrid-nodes-gateway",
          "aws:RequestTag/kubernetes-service-account": "eks-hybrid-nodes-gateway"
        }
      }
    }
  ]
}
```

[Pod Identity の信頼ポリシー](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-role.html)と[セッションタグ](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-abac.html)で、これらの条件を定義します。以下の HCL は統合用の断片であり、provider/クラスターの完全なスタックではありません。各リソースについて、Terraform による管理か CLI による管理のどちらか一方を使用してください。

```hcl
# Fragment in the existing reviewed AWS provider/cluster stack.
# Declare and validate these variables; do not create duplicate CLI-managed resources.
resource "aws_iam_role" "gateway" {
  name               = var.gateway_role_name
  assume_role_policy = file("${path.module}/gateway-trust.json")
}
resource "aws_iam_role_policy" "gateway_routes" {
  name   = "GatewayOwnedRoutes"
  role   = aws_iam_role.gateway.id
  policy = file("${path.module}/gateway-permissions.json")
}
resource "aws_eks_pod_identity_association" "gateway" {
  cluster_name    = var.cluster_name
  namespace       = "eks-hybrid-nodes-gateway"
  service_account = "eks-hybrid-nodes-gateway"
  role_arn        = aws_iam_role.gateway.arn
}
```

### AWS CLI による IAM の設定

IAM 管理者を通じて、確認済みの信頼ポリシー/権限 JSON を使ってロールを準備してください。association の ServiceAccount 名は、レンダリングされた chart と一致させる必要があります。Helm の release/name override を変更すると、この名前も変わることがあります。association の設定は chart values とは別です。chart 1.0.2 は `serviceAccount.annotations` を無視します。

```bash
: "${AWS_REGION:?Set the reviewed Region}"
: "${CLUSTER_NAME:?Set the reviewed cluster}"
: "${GATEWAY_ROLE_ARN:?Set the prepared, scoped Pod Identity role ARN}"
# Inspect existing associations; do not create a duplicate or replace another owner.
aws eks list-pod-identity-associations --region "$AWS_REGION" \
  --cluster-name "$CLUSTER_NAME" --namespace eks-hybrid-nodes-gateway \
  --service-account eks-hybrid-nodes-gateway
# Run only for the reviewed new association; keep session tags enabled:
aws eks create-pod-identity-association --region "$AWS_REGION" \
  --cluster-name "$CLUSTER_NAME" --namespace eks-hybrid-nodes-gateway \
  --service-account eks-hybrid-nodes-gateway --role-arn "$GATEWAY_ROLE_ARN" \
  --no-disable-session-tags
```

IRSA も選択肢ですが、実際の OIDC 信頼ポリシーと、レンダリングされた ServiceAccount 上のアノテーションが必要です。確認済みの patch/overlay で管理してください。Helm が無視する値では IRSA を設定できません。ルート書き込み権限をすべてのノードワークロードに広く付与しないでください。ノード ID を特定するバイナリーの EC2 メタデータ検索と、SDK の認証情報チェーンは別々の問題です。必要なノード ID 情報を用意して検証せずに、メタデータを無効にしないでください。

Auto Mode の転送では `NodeClass.spec.advancedNetworking.sourceDestCheck: DisabledPrimaryENI` を使用します。マネージド/セルフマネージドノードのブートストラップでは、スコープを別途設定したノード/オペレーター権限を使って、対象のプライマリ ENI の送信元/宛先チェックを無効にする必要があります。`ModifyNetworkInterfaceAttribute` とクラスター/ロール/アドオンの作成は、上記の Gateway ワークロードポリシーには含まれません。

---

## インストールと設定

### 手順 1: Gateway ノードにラベルを付ける

まず適格なクラウド EC2 ノードをプロビジョニングしてください。マネージド/セルフマネージドノードでは `autoMode.enabled=false` を使います。Auto Mode では NodeClass/NodePool を準備したうえで `autoMode.enabled=true` にします。転送、セキュリティグループ、IAM の前提条件を確認したノードだけにラベルを付けてください。provider が管理するインスタンスタイプや AZ のラベルを作り上げないでください。異なる AZ に適格なノードを 2 つ配置することを推奨します。

```bash
: "${KUBE_CONTEXT:?Set the reviewed Kubernetes context}"
: "${GW_NODE_A:?Set the first eligible gateway node}"
: "${GW_NODE_B:?Set the second eligible gateway node}"
kubectl --context "$KUBE_CONTEXT" get node "$GW_NODE_A" "$GW_NODE_B" \
  -L topology.kubernetes.io/zone,eks.amazonaws.com/compute-type
# Apply only after source/destination check, IAM and network prerequisites are met:
kubectl --context "$KUBE_CONTEXT" label node "$GW_NODE_A" "$GW_NODE_B"   hybrid-gateway-node=true
```

### 手順 2: 設定値を収集する

AWS アカウント、クラスター VPC、リモート Pod CIDR、実際の Gateway ENI、影響を受けるサブネット/コントロールプレーンのルートテーブルを確認してください。このルーティング設計で所有するルートテーブルだけを選択してください。VPC 内のすべてのテーブルを一覧表示しても、すべてを変更する権限があることにはなりません。`remoteNetworkConfig` は `cluster` の直下にあり、`kubernetesNetworkConfig` の下ではありません。

```bash
: "${AWS_REGION:?Set the reviewed AWS Region}"
: "${CLUSTER_NAME:?Set the reviewed EKS cluster}"
: "${VPC_ID:?Set the cluster VPC ID}"
aws sts get-caller-identity --query Account --output text
aws eks describe-cluster --region "$AWS_REGION" --name "$CLUSTER_NAME" \
  --query 'cluster.{VpcId:resourcesVpcConfig.vpcId,RemotePodCIDRs:remoteNetworkConfig.remotePodNetworks[].cidrs[]}' \
  --output json
aws ec2 describe-vpcs --region "$AWS_REGION" --vpc-ids "$VPC_ID" \
  --query 'Vpcs[].CidrBlockAssociationSet[].{CIDR:CidrBlock,State:CidrBlockState.State}' \
  --output json
aws ec2 describe-route-tables --region "$AWS_REGION" \
  --filters "Name=vpc-id,Values=$VPC_ID" \
  --query 'RouteTables[].{ID:RouteTableId,Associations:Associations,Routes:Routes}' \
  --output json
```

### 手順 3: Helm でインストールする

インストール前に CNI、ノード、ワークロード IAM の手順を完了してください。リーダーは、設定された CIDR の既存ルートを直ちに置き換えることがあります。所有権、逆方向ルーティング、ロールバックを確認してから、以下の values file を使用してください。ここに記載するインストール手順はローカルで確認したものであり、稼働環境へのインストール成功を記録したものではありません。別の日付で記録されたラボでの観測やデモ動画は、シミュレーション環境について説明しているもので、デプロイの検証にはなりません。

### Helm values の完全なリファレンス

公開されている 1.0.2 chart の `podCIDRs` と `routeTableIDs` は YAML 配列ではなく、**CSV 文字列**を受け取ります。Helm の `--set` によるカンマ/リストの解析で型が変わらないよう、values file を使ってください。

```yaml
# values.yaml: replace CIDRs/table IDs from the reviewed network inventory.
vpcCIDR: "10.0.0.0/16"
podCIDRs: "10.85.0.0/16"
routeTableIDs: "rtb-0abc123456789def0,rtb-0def456789abc1230"
replicas: 2
nodeLabel: hybrid-gateway-node
autoMode:
  enabled: false  # MNG/self-managed. Set true only for prepared Auto Mode nodes.
```

chart は `image.repository`、`image.tag`、`image.pullPolicy`、命名ヘルパーもサポートします。テンプレートでは `replicaCount`、`nodeSelector`、`resources`、`affinity`、`topologySpreadConstraints`、`serviceAccount.annotations`、`leaderElection`、`logLevel`、`metrics`、`extraEnv`、カスタム volume 値は**配線されていません**。YAML で受け付けられることを、設定が適用されたことと取り違えないでください。ワークロード ID は別途設定してください。他の設定に post-renderer を維持する必要がある場合は、生成後の Deployment とアップグレード時の動作を明示的に確認してください。

どちらのモードも host networking、NET_ADMIN、必須のホスト間 anti-affinity、優先度付きの AZ 間 anti-affinity を使用します。chart は Service、ServiceMonitor、PDB を作成しません。Auto Mode では maxSurge=1/maxUnavailable=0、その他のノードでは 0/1 を使用します。どちらの戦略もリーダーを認識せず、転送の中断がないことを保証しません。Auto Mode の surge では、ホスト間 anti-affinity により、別の適格なノードが必要です。

```bash
: "${KUBE_CONTEXT:?Set the reviewed Kubernetes context}"
# Local rendering first; it does not prove API admission, IAM or network readiness.
helm template eks-hybrid-nodes-gateway \
  oci://public.ecr.aws/eks/eks-hybrid-nodes-gateway \
  --version 1.0.2 --namespace eks-hybrid-nodes-gateway \
  --values values.yaml > gateway-rendered.yaml
# Creates/changes cluster resources and can redirect existing VPC routes:
helm upgrade --install eks-hybrid-nodes-gateway \
  oci://public.ecr.aws/eks/eks-hybrid-nodes-gateway \
  --version 1.0.2 --namespace eks-hybrid-nodes-gateway --create-namespace \
  --kube-context "$KUBE_CONTEXT" --values values.yaml
```

### 手順 4: インストールを確認する

実際の Lease holder、Gateway Pod のノード/IP、VTEP エンドポイント/MAC、ルートの ENI を読み取り、それらが同じリーダーを示していることを確認してください。holderIdentity はノードホスト名と UUID の組み合わせである場合があるため、そのまま `kubectl logs` や `kubectl delete pod` に渡さないでください。

```bash
: "${KUBE_CONTEXT:?Set the reviewed Kubernetes context}"
: "${AWS_REGION:?Set the reviewed AWS Region}"
: "${ROUTE_TABLE_ID:?Set one reviewed route table ID}"
kubectl --context "$KUBE_CONTEXT" -n eks-hybrid-nodes-gateway \
  rollout status deployment/eks-hybrid-nodes-gateway --timeout=180s
kubectl --context "$KUBE_CONTEXT" -n eks-hybrid-nodes-gateway get pods -o wide
kubectl --context "$KUBE_CONTEXT" -n eks-hybrid-nodes-gateway   get lease hybrid-gateway-leader -o yaml
kubectl --context "$KUBE_CONTEXT" get ciliumvtepconfig hybrid-gateway -o yaml
aws ec2 describe-route-tables --region "$AWS_REGION" \
  --route-table-ids "$ROUTE_TABLE_ID" --query 'RouteTables[].Routes' --output json
kubectl --context "$KUBE_CONTEXT" -n eks-hybrid-nodes-gateway logs \
  -l app.kubernetes.io/name=eks-hybrid-nodes-gateway --all-containers=true --tail=50
```

Pod が Running であること、readiness 応答、リーダーの gauge だけでは、転送が成功しているとは言えません。クラウドと Hybrid の両方から明示的に選択したワークロードを使い、双方向の通信、直接の Pod IP、Hybrid エンドポイントを持つ ClusterIP Service、実際の webhook 呼び出し、戻りトラフィックをテストしてください。サーバーがテスト対象ポートで実際に listen している必要があります。ログは非公開のまま保管し、共有する前に機密性の高いワークロードデータをマスキングしてください。

---

## CNI の設定

### Hybrid Nodes 上の Cilium VTEP の設定

AWS メンテナンス版の Cilium ビルドを使用してください。[Gateway CNI の前提条件](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-gateway-cni.html)で指定されているブランチの最低バージョンは **1.17.13-1、1.18.8-1、1.19.2-1** です。これらは機能上の最低バージョンであり、バージョンをダウングレードしたり、ブランチのサポートを無視したりする推奨ではありません。既存のノードセレクター、IPAM 範囲、その他の確認済みリリース値は維持してください。

必要な変更は `vtep.enabled=true` と **`l7Proxy=false`** です。[運用](./08-operations.md)で説明する Cilium Ingress/Gateway API の L7 プロファイルを、同じ Cilium インストールで有効にすることはできません。これは、ルーティング経路を使う通常の HTTP アプリケーションを禁止するものではありません。VXLAN から暗号化されていると推測しないでください。また、無関係な例で言及されているという理由だけで WireGuard を有効化しないでください。サポート対象の具体的なデータパス/暗号化の組み合わせを確認してください。

#### Hybrid Nodes 上の Cilium VTEP の確認

```bash
: "${KUBE_CONTEXT:?Set the reviewed Kubernetes context}"
: "${CILIUM_VERSION:?Choose an AWS-maintained Cilium version meeting the gateway minimum}"
# Apply to the existing reviewed Hybrid Cilium release during a maintenance window.
helm upgrade cilium oci://public.ecr.aws/eks/cilium/cilium \
  --version "$CILIUM_VERSION" --namespace kube-system \
  --kube-context "$KUBE_CONTEXT" --reuse-values \
  --set vtep.enabled=true --set l7Proxy=false
kubectl --context "$KUBE_CONTEXT" -n kube-system rollout restart daemonset/cilium
kubectl --context "$KUBE_CONTEXT" -n kube-system   rollout status daemonset/cilium --timeout=300s
kubectl --context "$KUBE_CONTEXT" -n kube-system get configmap cilium-config \
  -o jsonpath='{.data.enable-vtep}{"\n"}{.data.enable-l7-proxy}{"\n"}'
```

出力される 2 つの ConfigMap 値は、順に `true`、`false` でなければなりません。各 Hybrid Node 上の Cilium の健全性と、コントローラーが管理する VTEP オブジェクトも確認してください。選択した Cilium イメージに同梱されている CLI を使い、特定の `bpf vtep` コマンドを前提にする前にそのヘルプを確認してください。DaemonSet から選んだ 1 つの Pod だけでは、すべてのノードを確認できません。

### クラウドノード上の VPC CNI の設定

AWS VPC CNI を実行するクラウドノードでは、Hybrid Pod CIDR を、**Hybrid エンドポイント宛て ClusterIP トラフィックの SNAT**から除外する必要があります。この設定がなくても Pod IP への直接通信は成功することがあるため、Pod IP への直接テストだけでは不十分です。既存の除外設定を維持し、アドオンの設定管理者と変更を調整してください。

```bash
: "${KUBE_CONTEXT:?Set the reviewed Kubernetes context}"
# MNG/self-managed cloud nodes using the aws-node DaemonSet:
kubectl --context "$KUBE_CONTEXT" -n kube-system get daemonset aws-node
# Preserve existing exclusions; use the complete reviewed CSV union, not just a new CIDR.
: "${SNAT_EXCLUDE_CIDRS:?Set existing exclusions plus all Hybrid Pod CIDRs}"
kubectl --context "$KUBE_CONTEXT" -n kube-system set env daemonset/aws-node \
  AWS_VPC_K8S_CNI_EXCLUDE_SNAT_CIDRS="$SNAT_EXCLUDE_CIDRS"
```

Auto Mode では、設定対象の `aws-node` DaemonSet ではなく組み込みネットワーキングが提供されます。この DaemonSet の手順でネットワーキングをインストールまたは置き換えないでください。サポート対象の Hybrid Service 経路を別途検証してください。混在クラスターでは、実際にこのコンポーネントが管理するクラウドノードに `aws-node` の設定を適用してください。Prefix delegation/カスタムネットワーキングの設定は別の設計選択であり、Gateway の前提条件ではありません。

### CiliumVTEPConfig CRD の詳細

コントローラーの[1.0.2 upsert コード](https://github.com/aws/eks-hybrid-nodes-gateway/blob/v1.0.2/internal/cilium/vtep.go)では、次の API 形式が使われます。Gateway が所有するのは `hybrid-gateway` という名前のオブジェクトです。これはクラスター内で許可される CiliumVTEPConfig オブジェクトが 1 つだけだという意味ではありません。

```yaml
# Illustrative controller-owned observation; do not apply over the running controller.
apiVersion: cilium.io/v2
kind: CiliumVTEPConfig
metadata:
  name: hybrid-gateway
spec:
  endpoints:
  - name: vpc-gateway
    tunnelEndpoint: "10.0.1.5"
    cidr: "10.0.0.0/16"
    mac: "82:36:6c:89:e6:ad"  # Read the actual leader VXLAN MAC.
```

リーダーが切り替わると、`tunnelEndpoint` と `mac` が更新されます。各エンドポイントは 1 つの `cidr` を持ちます。設定済みの VPC プレフィックスが複数ある場合、エントリも複数になります。MAC は実際のリーダーの VXLAN インターフェイスの MAC であり、任意のダミー定数ではありません。伝播に一律で 1～5 秒かかると想定せず、Cilium の収束とアプリケーションの復旧を観測してください。以前示されたこの時間幅は、未検証の例であり、測定結果ではありません。

---

## トラフィックフローのパターン

トラフィックが Gateway を通過する仕組みの理解は、トラブルシューティングとキャパシティ計画に不可欠です。このセクションでは、主な通信パターンごとにシステム内のパケット経路を追跡します。ここにある過去の図では、説明用に別の Pod 範囲 10.100.0.0/20 を使っています。実際の CIDR をすべて照合せずに、このアドレス計画をインストール例と組み合わせないでください。

### パターン 1: VPC Pod から Hybrid Pod へ

最も一般的なパターンです。VPC 内のクラウドノードで実行されている Pod が、オンプレミスの Hybrid Node 上で実行されている Pod と通信する必要があります。

![VPC パケットは設定済みの集約ルートを通ってリーダーに到達し、次にノードごとのローカルルートから hybrid_vxlan0 を経由して Hybrid Pod に届きます。](../.gitbook/assets/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-3.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-3.html)

**パケットフローの手順:**

1. クラウド Pod（`10.0.64.15`）が Hybrid Pod（`10.100.0.42`）にパケットを送信する
2. パケットが VPC ネットワークに入り、VPC ルートテーブルが設定済みの集約ルート `10.100.0.0/20 -> gateway ENI` に一致する
3. パケットが Gateway EC2 インスタンスのプライマリ ENI に到着する
4. Gateway の Linux ルーティングテーブルが次のルートに一致する: `10.100.0.0/24 via <hybrid-node-internal-ip> dev hybrid_vxlan0 onlink`
5. Gateway がパケットを VXLAN カプセル化する（外側の src: Gateway IP、外側の dst: Hybrid Node IP、VNI: 2、外側の UDP dst: 8472）
6. カプセル化されたパケットが Direct Connect / VPN を通ってオンプレミスネットワークに到達する
7. Hybrid Node の Cilium エージェントがポート 8472 で UDP パケットを受信する
8. Cilium が VXLAN パケットのカプセル化を解除し、内側のパケットを宛先 Pod に届ける

### パターン 2: Hybrid Pod から VPC Pod へ

Hybrid Node 上の Pod が、VPC 内の Pod（または任意の IP）に到達する必要がある場合です。

![Cilium がエンドポイント cidr を照合してリーダーのトンネルエンドポイントに向けてカプセル化し、Gateway はカプセル化を解除したパケットを VPC 経由で転送します。](../.gitbook/assets/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-4.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-4.html)

**パケットフローの手順:**

1. Hybrid Pod（`10.100.0.42`）がクラウド Pod（`10.0.64.15`）にパケットを送信する
2. Hybrid Node 上の Cilium エージェントが BPF 検索を行い、`10.0.64.15` が VTEP エンドポイントの `cidr` `10.0.0.0/16` に一致することを確認する
3. Cilium がパケットを VXLAN カプセル化する（外側の dst: Gateway IP `10.0.1.100`、VNI: 2、外側の UDP dst: 8472）
4. カプセル化されたパケットが Direct Connect / VPN を通って VPC に到達する
5. Gateway の EC2 インスタンスがポート 8472 で UDP パケットを受信する
6. Gateway が VXLAN パケットのカプセル化を解除し、内側のパケットを取り出す（dst: `10.0.64.15`）
7. 内側のパケットが Gateway EC2 インスタンスの ENI を通って VPC に転送される
8. 標準の VPC ルーティングがパケットをクラウド Pod に届ける

> 実際の Gateway プライマリ ENI では、ノードのプロビジョニング担当者が送信元/宛先チェックを無効にする必要があります。上記の Auto Mode とマネージド/セルフマネージドの要件を参照してください。ルートを確認しただけでは、この設定は検証できません。

### パターン 3: コントロールプレーンから Hybrid Node 上の Webhook へ

Hybrid Node 上で mutating または validating webhook が動作している場合、EKS コントロールプレーンからその Webhook に到達できる必要があります。

```text
Webhook invocation → resolved remote Pod endpoint
  → control-plane VPC network path / matching route table
  → gateway primary ENI → VXLAN → Hybrid node → webhook listener
  → verified reverse path for the response
```

設定済みのリモート Pod ネットワーク、コントロールプレーンのサブネットルート、Webhook Service/endpoint/TLS、セキュリティルール、戻り経路のすべてが一致している必要があります。マネージドコントロールプレーン内の kube-proxy/iptables の実装を前提にしないでください。ルーティング可能なネイティブ Pod の設計でも Hybrid Webhook をサポートできます。この機能は Gateway に固有のものではありません。

### パターン 4: AWS サービスから Hybrid Pod へ

| 経路 | 必要な設定 |
|---|---|
| ALB/NLB の IP ターゲット | 想定するコントローラーを使って適格な Pod IP を登録する。LB サブネットのルート、ヘルスチェック、アプリケーションポート、送信元 ID、戻りトラフィックを確認する |
| AMP マネージドコレクター | VPC/リモート Pod ルートと許可されたファイアウォールポート経由でスクレイパーがメトリクスエンドポイントに到達すること。Hybrid アドオンのガイダンスではプライベートクラスターエンドポイントへのアクセスも必要 |
| Prometheus remote_write | Prometheus/ADOT コレクターが AMP ワークスペースの取り込みエンドポイントにサンプルを送信する。ワークスペース自体がインバウンドスクレイパーになるわけではない |
| CloudWatch / トレースのエクスポート | 適切に設定された Agent/コレクターがサービスエンドポイントにデータを送信する。必要な IAM/API/DNS/egress 経路は、Pod への受信ルーティングとは別 |
| PrivateLink | コンシューマーエンドポイント → プロバイダーサービス/LB → ターゲット。サービスの設計に従う。一般的な AWS サービスがエンドポイント経由で任意の接続を開始し、Hybrid Pod に到達するわけではない |

[Hybrid アドオンガイド](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-add-ons.html)では、エンドポイントとネットワークの前提条件が満たされている場合の AMP マネージドコレクションが明示的にサポートされています。このスクレイパーとセルフマネージドの remote_write を区別してください。Gateway をインストールしただけでは、どちらも自動的に利用可能になりません。

#### 実測: Hybrid Pod 上の ALB IP ターゲット（2026年10月18日）

提供された実行記録には、シミュレーション環境（オンプレミスの代わりに TGW 経由の別 VPC を使用、Gateway 1.0.2、AWS Load Balancer Controller chart 3.6.0、internal ALB）での観測結果が記載されています。これはサポート対象の本番構成ではなく、数値も保証値ではありません。

20/20、54 秒、0/276、1/191 の観測に関する生のリクエストログやパケットキャプチャは、このドキュメントに添付されていません。独自に再現可能な受け入れ証拠ではなく、提供されたラボ記録の例として扱ってください。[38 項目のネイティブルーティングテスト](12-connectivity-validation.md)は別の実験であり、これらの Gateway 結果を裏付けるものではありません。実際のデプロイでは、[ネットワークの設定](02-network-configuration.md)の診断手順を使い、クラウドと Hybrid の両方のクライアントから、アプリケーションの往路と復路をテストしてください。タイムスタンプ付きのクライアント結果、送信元アドレス、ターゲットの健全性、ルート/Lease の変更を保存してください。

| 確認項目 | 結果 |
|---|---|
| ターゲット登録 | LBC が Hybrid Pod IP（`172.17.0.202`、`172.17.0.48`）を `ip` ターゲットとして登録しました。VPC の外部なので `AvailabilityZone` は `all` となり、Gateway 経由のヘルスチェックは成功しました |
| リクエスト | VPC クライアント → internal ALB → VPC ルート `172.17.0.0/16`（リーダー ENI）→ VXLAN → Hybrid Pod。20/20 |
| Pod の置き換え | 負荷をかけた状態で rollout restart を実行。54 秒で新しい Pod IP にターゲットが収束し、276 リクエスト中 0 件失敗（preStop 15 秒、deregistration delay 10 秒） |
| リーダー変更 | 負荷をかけた状態でリーダー Pod を削除。引き継ぎは 4 秒、191 リクエスト中 1 件失敗（クライアントにリトライなし） |

Pod IP が変わったときにターゲットを更新するのは Gateway ではなく **AWS Load Balancer Controller** です。Gateway が提供するのは VPC 外の Pod IP への経路だけなので、Pod CIDR は VPC からルーティング可能でなければなりません。インストール時、LBC 3.6.0 chart の `kind: List` オブジェクト（IngressClassParams と IngressClass）は、クライアント側の OpenAPI 検証で `the server is currently unable to handle the request` というエラーになりました。`--disable-openapi-validation` で回避しました。ヘルスチェック間隔を 5 秒に下げる場合、タイムアウトも 5 秒未満に設定しないとターゲットグループの作成に失敗します。

### パターン 5: オンプレミスクライアントからリージョン Pod へ（逆方向）

オンプレミスクライアントがロードバランサー経由で接続し、リージョン（VPC）ノード上の Pod に到達します。この方向のデフォルト経路は VPC 自身のルーティングであり、Gateway ではありません。

| 経路 | 動作 | 実測（2026年10月18日） |
|---|---|---|
| オンプレミス → internal ALB → VPC CNI Pod | オンプレミスの DNS が ALB 名をプライベート IP に解決（Route 53 Resolver inbound endpoint）。トラフィックは DX/VPN/TGW 経由で VPC に入り、ALB が VPC CNI Pod IP に転送します。Gateway は経由しません | 20/20 |
| オンプレミス → internal ALB → Hybrid Pod | 同じ経路に加え、Gateway 経由でオンプレミスに戻る hairpin が発生し、プライベート接続を双方向に通過します。このシミュレーションでは TGW を使用しました。本番の DX または VPN 経路は、レイテンシーと転送コストを別途評価する必要があります | 20/20 |
| オンプレミス → Hybrid NodePort → VPC CNI Pod | 報告されたラボの経路では、Gateway（VTEP）を使わず、ノード IP の SNAT とアンダーレイルーティングを使用しました。この動作は Service のトラフィックポリシー、kube-proxy/Cilium データプレーン、masquerading 設定に依存します。実際の送信元 IP と戻りルートを確認してください。ノード IP の SNAT が適用される場合、リージョンノードのセキュリティグループはリモートノード CIDR からのアプリケーションポートを許可する必要があります | 失敗（報告されたラボクラスター SG は、リモートノード CIDR からの 443 だけを許可） |

[AWS Ingress ガイド](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-ingress.html)では、リージョンから発生するトラフィックには Load Balancer Controller を使用した ALB、オンプレミスから発生するトラフィックにはオンプレミスの Ingress を推奨しています。Gateway では Cilium の `l7Proxy=false` が必要なため、同じインストールで Cilium Ingress と Gateway API は利用できません。オンプレミスからの入口には、L4 `LoadBalancer` Service（Cilium LB IPAM/BGP）または NodePort を備えた既存のハードウェア LB を検討してください。

#### デモ動画: ALB ip ターゲットと逆方向の経路

[![V3 デモ動画: Hybrid Pod 上の ALB ip ターゲットとオンプレミスからの逆方向の経路（音声なし、3 分 12 秒）](../.gitbook/assets/en-eks-hybrid-nodes-demo-v3-alb-reverse.jpg)](https://presentation.atomai.click/eks-hybrid-nodes-1h/media/v3-alb-reverse.mp4)

負荷をかけた状態で Hybrid Pod を rollout restart し、ALB の `ip` ターゲットが新しい Pod IP に切り替わる様子を示した後、オンプレミスホストから始まる 3 つの経路をテストする音声なしの動画です。2026年10月18日に、シミュレーション環境（TGW 経由のオンプレミスを模した EC2 ホスト。本番でサポートされる構成ではありません）で記録しました。この実行では、rollout restart の 50 秒後には新しい Pod IP だけが正常な状態で残り、174 リクエスト中 0 件が失敗しました。また、オンプレミスからの `/cloud` は 3/3、`/hybrid` は 3/3 成功し、NodePort 経路は 3 回すべて失敗しました。上の表にある 54 秒、276 リクエスト、4 秒、1/191 の値は、同じ日の前回の測定（02:11 UTC）によるものです。全体の手順は[1 時間のセッション資料](https://presentation.atomai.click/eks-hybrid-nodes-1h/index.html)を参照してください。

### パターン 6: 比較 — Gateway の使用と不使用

ネイティブ/BGP/静的ルーティングと、この Gateway は、所有するデータパスが異なります。Gateway はアクティブ/スタンバイの VXLAN ホップと集約ルートの自動化を追加しますが、アンダーレイ、CIDR、ファイアウォール、IAM、アプリケーションに関する責任は残ります。以下の比較と移行のセクションでは、両者の境界を説明します。どちらの方式も Webhook/LB の可用性を自動的に保証するものではありません。

---

## 高可用性とフェイルオーバー

### Deployment アーキテクチャ

本番環境では、2 つの Gateway レプリカを Availability Zone 間に分散してデプロイすることを推奨します。

![スタンバイがすでにローカルトンネル状態を調整している間に、リーダーは AWS ルートと VTEP エンドポイントを管理します。AZ の配置は確認が必要です。](../.gitbook/assets/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-5.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-5.html)

### フェイルオーバーの手順

リーダー Gateway Pod が利用できなくなったとき（ノード障害、Pod クラッシュ、ネットワーク分断）、次のフェイルオーバーが発生します。

![リーダーが切り替わった後、集約 AWS ルートが先に更新され、その後 VTEP エンドポイントが更新されます。選出設定は復旧時間を一定に保証しません。](../.gitbook/assets/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-6.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-6.html)

### フェイルオーバーの時間

**過去の説明用の例であり、測定による証拠ではありません:** 以下の元の表には再現可能なテスト記録がありません。値は SLO ではなく参考情報として扱ってください。現在の AWS ガイダンスでは約 3～5 秒と推定されていますが、タグ付けされたプロジェクト README には別の推定値が記載されています。実際のルート/API/Cilium/アプリケーションの収束時間はテストが必要です。リーダーの設定処理は VPC ルートを更新してから VTEP オブジェクトを更新し、並行して更新するわけではありません。どちらの時間も、ノード、AZ、コントロールプレーンの障害時に復旧することを保証しません。

| フェーズ | 所要時間 | 説明 |
|-------|----------|-------------|
| **検出** | 0-3s | 現在のリーダーが Lease の更新に失敗し、`leaseDuration` 後に Lease の期限が切れる |
| **選出** | 0-1s | 次の `retryPeriod` のタイミングでスタンバイが Lease を取得する |
| **ルート更新** | 1-3s | 新しいリーダーが `ec2:ReplaceRoute` を呼び出し、VPC ルートを更新する |
| **VTEP 更新** | 1-5s | 新しいリーダーが `CiliumVTEPConfig` を更新し、Cilium エージェントが BPF map を再読み込みする |
| **合計** | **約 5～10 秒** | エンドツーエンドのフェイルオーバー時間 |

フェイルオーバー中:

- **VPC から Hybrid へのトラフィック**: VPC ルートが更新されるまでドロップします（パケットは障害が発生した Gateway の ENI に送信されます）
- **Hybrid から VPC へのトラフィック**: CiliumVTEPConfig が更新されるまでドロップします（Cilium は古い Gateway IP に送信します）
- **Hybrid 内、ノード/コントロールプレーン間の経路**: Gateway を通らない経路は、それぞれのアンダーレイ、CNI、DNS、依存先が正常な場合に限って継続できます。共有 AZ/ネットワークの障害によって、これらの経路も影響を受けることがあります

#### デモ動画: Gateway のリーダーフェイルオーバー

[![V1 デモ動画: Gateway のリーダーフェイルオーバー（音声なし、2 分 58 秒）](../.gitbook/assets/en-eks-hybrid-nodes-demo-v1-gateway-failover.jpg)](https://presentation.atomai.click/eks-hybrid-nodes-1h/media/v1-gateway-failover.mp4)

リーダー Gateway Pod を削除し、Lease の引き継ぎ、VPC ルート ENI の切り替え、1 秒間隔の probe 結果を示す音声なしの動画です。2026年10月18日に、シミュレーション環境（TGW 経由のオンプレミスを模した EC2 ホスト。本番でサポートされる構成ではありません）で記録された実際のターミナル操作です。この実行では Lease の引き継ぎに 5 秒かかり、60 件の probe 中 2 件が失敗しました。最後に示す 3 回の前回実行（2026年10月15日）では、引き継ぎ時間は 3 秒、5 秒、5 秒で、probe はそれぞれ 60 件中 1 件、60 件中 1 件、45 件中 2 件が失敗しました。AWS ドキュメントにある約 3～5 秒という推定と同様、これらも保証値ではありません。全体の手順は[1 時間のセッション資料](https://presentation.atomai.click/eks-hybrid-nodes-1h/index.html)を参照してください。

### 単一 Gateway の障害と複数データセンター

Gateway（1.0.2）はクラスターごとに 1 組デプロイされ、アクティブなリーダーは 1 つです。リーダーは、`podCIDRs`（CSV）内の**各 CIDR**について、設定されたルートテーブルごとにルートを作成します。トンネルエントリは Hybrid `CiliumNode` ごとに管理されます。異なる Pod CIDR を持つデータセンター（例: DC A `10.85.0.0/16`、DC B `10.86.0.0/16`）でも、各 CIDR がクラスターの `remotePodNetworks` と Gateway の `podCIDRs` の両方に記載されていれば、同じ Gateway でサービスできます。範囲が連続している必要はありません。

| 項目 | 詳細 |
|---|---|
| CIDR 数 | リモート Pod ネットワーク CIDR は最大 15 個（EKS の上限）。各 CIDR はルートテーブルごとに 1 つのルートを追加するため、ルートテーブルあたりのルート数クォータ（デフォルト 50）も確認してください |
| スループット | すべてのデータセンターからの VPC↔Hybrid Pod トラフィックが 1 つのリーダーを通過します。アクティブ/スタンバイではスケールアウトしません。代わりにインスタンスとネットワーク性能のサイズを選定してください |
| ファイアウォール | すべてのデータセンターの Hybrid Node から、リーダーとスタンバイの両方のノード IP に UDP 8472 で到達できる必要があります |
| データセンターごとの分割 | 1 つのクラスター内でデータセンターごとに Gateway を別々に実行する構成は文書化されていません。1.0.2 では Lease（`hybrid-gateway-leader`）と CiliumVTEPConfig（`hybrid-gateway`）の名前が固定されているため、複数の release は競合する可能性があります（未検証） |

Gateway Pod が 1 つだけで、その Pod に障害が発生した場合、または両方のレプリカに障害が発生した場合、VPC と**すべての**データセンターの Hybrid Pod CIDR 間の Pod トラフィックが同時に停止します。正常なリーダーが 1 つあれば引き続きトラフィックを転送できますが、スタンバイがなければ Gateway の冗長性はありません。実行時処理は `DeleteRoute` を呼び出さないため、オペレーターまたは復旧したリーダーが変更するまで、VPC ルートは障害が発生した ENI を指し続けます。

| 影響を受ける経路 | 維持される経路（各経路のネットワークと DNS が正常な場合） |
|---|---|
| 双方向の VPC Pod ↔ Hybrid Pod、Hybrid Pod 上の Webhook、Hybrid Pod 上の ALB/NLB ターゲット、AMP スクレイパー → Hybrid エンドポイント | コントロールプレーン ↔ kubelet（ノード CIDR 経路）、1 つのデータセンター内の Hybrid 間通信、オンプレミス経由でルーティングされるデータセンター間の Hybrid トラフィック、ノード IP 経路（NodePort、hostNetwork） |

したがって、AZ の異なる適格なノードに 2 つのレプリカを配置することが実質的に必要です。同じ Service が VPC 内の Pod も持つ場合、ターゲットグループにはクラウドターゲットも含まれます。そのため、ヘルスチェックで Hybrid ターゲットが外れた後も、ロードバランサーはクラウドターゲットから応答を続けられます（この組み合わせは未測定です）。

### マルチ AZ デプロイの推奨事項

chart 1.0.2 では異なるホストが必須ですが、異なる AZ への配置は優先されるだけです。AZ 間で適格なノードを選択/プロビジョニングし、実際の配置を確認してください。架空の topology ラベルを設定してはいけません。以前の例にある `affinity` と `topologySpreadConstraints` の値は、この chart では反映されません。AZ の障害やキャパシティ不足で Pod が Pending になる状況を考慮し、厳密な AZ 制約が必要な場合は、確認済みの Deployment overlay を維持してください。

### Pod Disruption Budget

この任意の PDB は、eviction API を介した自発的な退避を制限します。Pod の直接削除、Deployment のロールアウト、非自発的な障害を防ぐものではなく、active leader の ID を維持するものでもありません。

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: eks-hybrid-nodes-gateway
  namespace: eks-hybrid-nodes-gateway
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: eks-hybrid-nodes-gateway
```

### Gateway 全体の障害からの復旧

両方の Gateway Pod、適格なクラウドノード、Lease、ルートターゲット、VTEP 状態を確認してください。Gateway の喪失と、アンダーレイ/API/Cilium 全体の障害を区別してください。ノード IP とコントロールプレーン間の既存接続は別の経路です。すべてのワークロードで DNS やクラウドの依存関係が維持されるとは限りません。

```bash
: "${KUBE_CONTEXT:?Set the reviewed Kubernetes context}"
kubectl --context "$KUBE_CONTEXT" -n eks-hybrid-nodes-gateway get pods -o wide
kubectl --context "$KUBE_CONTEXT" get nodes -l hybrid-gateway-node=true -o wide
kubectl --context "$KUBE_CONTEXT" -n eks-hybrid-nodes-gateway   get lease hybrid-gateway-leader -o yaml
kubectl --context "$KUBE_CONTEXT" get ciliumvtepconfig hybrid-gateway -o yaml
```

交換ノードにラベルを付ける前に、IAM、プライマリ ENI の転送、ネットワーク、chart の配置要件を満たす必要があります。リーダーが復旧したら、VPC ルートの ENI と双方向のアプリケーション probe を再確認してください。readiness/リーダーメトリクスだけでは受け入れ基準になりません。破壊的なフェイルオーバー演習は、承認済みの時間帯に、Pod/ノード ID、トラフィック probe、復旧担当者を確認したうえで行ってください。holderIdentity から Pod の削除対象を推測してはいけません。

---

## 運用

### 監視

#### 監視する主なメトリクス

バージョン 1.0.2 では、ポート **10080** で `/metrics`、ポート 8088 で `/healthz` と `/readyz` が公開されます。[タグ付けされたメトリクス定義](https://github.com/aws/eks-hybrid-nodes-gateway/blob/v1.0.2/internal/metrics/metrics.go)と[collector](https://github.com/aws/eks-hybrid-nodes-gateway/blob/v1.0.2/internal/metrics/collector.go)では、次の名前/型が定義されています。

| メトリクス | 型 | 解釈 |
|---|---|---|
| `hybrid_gateway_leader_is_active` | Gauge | このレプリカのリーダー状態。ルート設定の成功を示すものではありません |
| `hybrid_gateway_hybrid_nodes_configured` | Gauge | このレプリカでローカルに設定されているノード数 |
| `hybrid_gateway_vxlan_tx_bytes_total`、`hybrid_gateway_vxlan_rx_bytes_total` | Counter | カーネルインターフェイスのバイトカウンター。rate を使い、リセットを考慮してください |
| `hybrid_gateway_vxlan_tx_packets_total`、`hybrid_gateway_vxlan_rx_packets_total` | Counter | パケットカウンター。アプリケーションの成功を示すものではありません |
| `hybrid_gateway_vxlan_interface_up` | Gauge | インターフェイスの状態。エンドツーエンドの到達性を示すものではありません |
| `hybrid_gateway_vxlan_fdb_entries`、`hybrid_gateway_vxlan_route_count` | Gauge | ローカルで観測されたテーブル数 |
| `hybrid_gateway_aws_route_table_update_total`、`hybrid_gateway_aws_route_table_update_errors_total` | Counter | ルート操作の成功/エラーイベント |
| `hybrid_gateway_aws_route_table_update_duration_seconds`、`hybrid_gateway_leader_setup_duration_seconds` | Histogram | 処理時間の観測値。イベントがなければ有用なレイテンシー推定値は得られません |

説明文の表で gauge と記されている場合でも、コードはネットワークの `_total` メトリクスを counter として出力します。`LeaderIsActive` はルート/VTEP 設定の完了前に設定され、readiness はアプリケーションの probe ではありません。リーダーが長時間存在しない、または複数存在する場合は、単発の一時的なサンプルを split-brain の証拠とせず、スクレイプの健全性と API エラーをあわせて調査してください。

#### Prometheus ServiceMonitor

chart は Service を作成しません。次の別個の例では Service を作成し、ServiceMonitor をその**名前付き Service ポート**に結び付けます。Prometheus Operator/CRD、namespace の選択、実際の `serviceMonitorSelector` は事前に設定されている必要があります。既存の Prometheus スタックに合わせて、例の `release` ラベルを置き換えてください。host-network のメトリクスポートへのアクセスは、ノード/ネットワーク制御で制限してください。

```yaml
apiVersion: v1
kind: Service
metadata:
  name: hybrid-gateway-metrics
  namespace: eks-hybrid-nodes-gateway
  labels:
    app.kubernetes.io/name: eks-hybrid-nodes-gateway
    app.kubernetes.io/instance: eks-hybrid-nodes-gateway
spec:
  selector:
    app.kubernetes.io/name: eks-hybrid-nodes-gateway
    app.kubernetes.io/instance: eks-hybrid-nodes-gateway
  ports:
  - name: metrics
    port: 10080
    targetPort: metrics
---
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: hybrid-gateway-metrics
  namespace: eks-hybrid-nodes-gateway
  labels:
    release: kube-prom  # Must match the existing Prometheus serviceMonitorSelector.
spec:
  namespaceSelector:
    matchNames: [eks-hybrid-nodes-gateway]
  selector:
    matchLabels:
      app.kubernetes.io/name: eks-hybrid-nodes-gateway
      app.kubernetes.io/instance: eks-hybrid-nodes-gateway
  endpoints:
  - port: metrics
    interval: 30s
    scrapeTimeout: 10s
    path: /metrics
```

#### Grafana ダッシュボードクエリの例

```promql
# Expected steady-state leader count, scoped to this one Service scrape job.
sum(hybrid_gateway_leader_is_active{namespace="eks-hybrid-nodes-gateway",service="hybrid-gateway-metrics"})

# Per-target VXLAN TX/RX byte rates; do not sum duplicate scrape jobs.
rate(hybrid_gateway_vxlan_tx_bytes_total{namespace="eks-hybrid-nodes-gateway",service="hybrid-gateway-metrics"}[5m])
rate(hybrid_gateway_vxlan_rx_bytes_total{namespace="eks-hybrid-nodes-gateway",service="hybrid-gateway-metrics"}[5m])

# Failures in the observation window, not a cumulative nonzero counter alert.
increase(hybrid_gateway_aws_route_table_update_errors_total{namespace="eks-hybrid-nodes-gateway",service="hybrid-gateway-metrics"}[5m])

# Per-replica local configuration counts; summing leader and standby double-counts nodes.
hybrid_gateway_hybrid_nodes_configured{namespace="eks-hybrid-nodes-gateway",service="hybrid-gateway-metrics"}

# Target scrape health is separate from leader/traffic metrics.
up{namespace="eks-hybrid-nodes-gateway",service="hybrid-gateway-metrics"}
```

時系列が欠落した場合は、ターゲット不在/スクレイプのアラートが必要です。系列がない場合に sum が自動的に 0 になるわけではありません。実際のデプロイに基づいて、アラートの時間幅とノード数の予測値を決めてください。トラフィックの低下はアプリケーションがアイドル状態であることを示す場合があり、障害とは限りません。累積エラーは古いインシデントの後もゼロには戻りません。

#### CloudWatch との統合

EC2 の `NetworkIn`/`NetworkOut` はインスタンス単位のカウンターであり、VXLAN のみを対象とした ENI メトリクスではありません。CloudWatch でカスタム Gateway メトリクスを使うには、まず、namespace、dimensions、units、累積カウンターの扱いを明示した collector を設定し、公開されたサンプルを検証してください。put-metric-alarm コマンドはメトリクスを作成せず、トラフィック障害を証明するものでもありません。アラーム設計では exporter の欠落、アイドル時間、カウンターのリセットを考慮してください。

### ログ

範囲を限定したログを非公開で収集し、API/権限の失敗を失敗として保持してください。ラベルセレクターはリーダーだけでなく両方のレプリカを選択します。`holderIdentity` は必ずしも Pod 名ではありません。1.0.2 で有用なメッセージには `Processing CiliumNode`、`Adding hybrid node to gateway`、`Remote VTEP added`、`Reconciling CiliumVTEPConfig` などがあります。実行時には行われない AWS DeleteRoute 操作について、想定した文言ではなく、実際の構造化ログを確認してください。

#### デバッグログを有効にする

chart 1.0.2 では `logLevel=debug` は反映されません。この Helm value ではデバッグを有効にできません。選択したバイナリーがサポートする logging flag を確認し、必要な Deployment overlay を明示的に維持してください。詳細度を上げる際は、認証情報やワークロードのペイロードが露出しないようにしてください。

### トラブルシューティング

#### 問題: Gateway をまたいだ Pod 間通信ができない

この収集スクリプトは、API/ログのクエリに失敗すると停止します。認証/転送エラーをリソース不在として扱いません。非公開の成果物は確認し、共有前に機密情報をマスキングしてください。

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077
: "${KUBE_CONTEXT:?Set the reviewed Kubernetes context}"
: "${AWS_REGION:?Set the reviewed AWS Region}"
: "${ROUTE_TABLE_ID:?Set one reviewed route table ID}"
OUT_DIR=$(mktemp -d "${TMPDIR:-/tmp}/gateway-diagnose.XXXXXX")
kubectl --context "$KUBE_CONTEXT" -n eks-hybrid-nodes-gateway get pods -o json > "$OUT_DIR/pods.json"
kubectl --context "$KUBE_CONTEXT" -n eks-hybrid-nodes-gateway \
  get lease hybrid-gateway-leader -o json > "$OUT_DIR/lease.json"
kubectl --context "$KUBE_CONTEXT" get ciliumvtepconfig hybrid-gateway -o json > "$OUT_DIR/vtep.json"
kubectl --context "$KUBE_CONTEXT" get ciliumnodes -o json > "$OUT_DIR/ciliumnodes.json"
aws ec2 describe-route-tables --region "$AWS_REGION" \
  --route-table-ids "$ROUTE_TABLE_ID" --output json > "$OUT_DIR/routes.json"
kubectl --context "$KUBE_CONTEXT" -n eks-hybrid-nodes-gateway logs \
  -l app.kubernetes.io/name=eks-hybrid-nodes-gateway \
  --all-containers=true --prefix=true --tail=100 > "$OUT_DIR/gateway.log"
printf 'Private diagnostic files: %s\n' "$OUT_DIR"
```

実際のリーダーの Pod ノード/IP、VTEP IP/MAC、プライマリ ENI のルート、CiliumNode CIDR を比較してください。戻り経路全体と、VTEP=true/L7=false という必要な設定を確認してください。map が見つからないからといって、むやみに Cilium を再起動しないでください。まずバージョン、設定、調整エラーを確認してください。

#### 問題: セキュリティグループの設定ミス

UDP には接続ハンドシェイクがありません。`nc -uz` が成功しても、VXLAN トラフィックが到着またはカプセル化解除された証拠にはなりません。承認済みの範囲内で、セキュリティグループ、ステートレス NACL、オンプレミスファイアウォール、アンダーレイの双方向を確認してください。物理インターフェイス上のキャプチャフィルターでは外側の UDP8472 が見えますが、`hybrid_vxlan0` 上では内側のトラフィックが見えるため、このインターフェイス上で外側の UDP8472 をフィルターすると、診断対象のトラフィックを見逃すことがあります。

#### 問題: VPC ルートが存在しない

設定済みのテーブル ID、正確な Pod プレフィックス、Gateway のプライマリ ENI、ワークロードの IAM identity を確認してください。オペレーターによる `sts get-caller-identity` の実行では、Gateway SDK がどのロールを使っているかは証明できません。DryRun テストでは `DryRunOperation` と `UnauthorizedOperation` が区別されます。想定する principal/パラメーターを使ってください。これはルート変更の成功を示すものではありません。ノード属性から推測するのではなく、実際のプライマリ ENI の送信元/宛先チェックを確認してください。

#### 問題: リーダーが頻繁に切り替わる

名前付き Lease、API のレイテンシー/到達性、Gateway ノードの健全性、リソース負荷を調べてください。リーダー喪失は、別のレプリカがルート設定をすでに完了したことを意味しません。readiness handler が行うのはローカルの真偽値チェックです。認証されていない wget が API server に失敗しても、TLS/認証の問題である可能性があり、ネットワーク障害の証拠にはなりません。

#### 問題: MTU の問題

iproute2/iputils が実際に含まれている診断用イメージ/環境を使ってください。BusyBox ping は、iputils の `-M do` オプションを常にサポートするわけではありません。パケット数とタイムアウトに上限を設定し、両方のエンドポイントを意図的に選択してください。IPv4 ICMP ペイロードには、カプセル化前に IP/ICMP ヘッダー用の 28 バイトも必要です。ICMP 応答がブロックされても、MTU を確定的に測定できるわけではありません。EC2 NIC から 50 を引くだけでなく、VPN/DX カプセル化も含むエンドツーエンドの最小アンダーレイ MTU が重要です。

#### トラブルシューティングの判断ツリー

1. コントロールプレーンの両方のオブジェクトと、実際のクラウド/Hybrid ノード ID を確認し、API エラーを保持する。
2. 集約ルートの所有権/ターゲットと、ノードごとのローカル FDB/neighbor/route を別々に検証する。
3. 外側の UDP 到達性と、プライマリ ENI の送信元/宛先チェックを確認する。
4. AWS Cilium のバージョン、VTEP/L7 設定、現在の VTEP エンドポイントを確認する。
5. 直接 Pod IP と ClusterIP を個別にテストし、その後で実際の Webhook/LB 経路をテストする。
6. 範囲を限定した診断を使い、MTU、パケットロス、アプリケーションの listener/TLS、戻りルーティングを調査する。

### スケーリング

#### Hybrid Node の追加

各 Gateway レプリカは、ラベルの付いた CiliumNode オブジェクトをローカルのトンネルエントリに調整します。リーダーはリーダーになった時点で、設定済みの集約 Pod CIDR ルートを管理します。新しいノードごとに AWS ルートを追加するわけではありません。新しいノードのアドレス/CIDR と、両レプリカのローカルカウントを確認してください。ノード数だけではスループットは決まりません。追加レプリカはスタンバイのキャパシティを増やすものであり、アクティブ/アクティブの負荷分散を行うものではありません。

#### Gateway インスタンスのサイズ選定

ピーク時のバイトレート、パケット/秒、同時接続/トンネル数、CPU、メモリ、障害時の余裕をもとにサイズを選定してください。Gateway が管理するトラフィックを転送するのは、常に 1 レプリカだけです。

**過去のサイズ選定例:** 以下の表は元の推定値を残したものであり、検証済みのノード数上限やスループットではありません。最新の EC2 仕様を確認してください。特に c6in.2xlarge の 50 Gbps という値は、持続的な仕様として検証されていません。

| インスタンスタイプ | vCPU | メモリ | ネットワーク帯域幅 | 推奨用途 |
|---------------|------|--------|-------------------|-----------------|
| c6i.large | 2 | 4 GiB | 最大 12.5 Gbps | 開発/テスト、Hybrid Node 10 台未満 |
| c6i.xlarge | 4 | 8 GiB | 最大 12.5 Gbps | 小規模本番、10～50 ノード |
| c6i.2xlarge | 8 | 16 GiB | 最大 12.5 Gbps | 中規模本番、50～100 ノード |
| c6i.4xlarge | 16 | 32 GiB | 最大 12.5 Gbps | 大規模本番、100 ノード以上 |
| c6in.2xlarge | 8 | 16 GiB | 最大 50 Gbps | 高スループットのワークロード |
| c6in.4xlarge | 16 | 32 GiB | 最大 50 Gbps | 非常に高いスループット |

> この表はキャパシティを保証するものではありません。VXLAN 処理には CPU とメモリを消費します。また、EC2 のバースト/ベースライン帯域幅、PPS、トラフィック経路の制限も適用されます。広告されているネットワークの最大値だけでインスタンスタイプを選ばず、実際のインスタンスとパケット構成を検証してください。

#### Gateway のキャパシティ計画

以下の元の計算は、**未測定の計画例**として残しています。800 Mbps の計算では 10 進の KB/MB を使い、各リクエストの送受信がそれぞれ 10 KB と仮定しています。10 KB にリクエストとレスポンスの両方がすでに含まれている場合、2 を掛けると二重計上になります。パケットサイズ、ヘッダー、ピーク時の同時実行数、リトライは別途考慮してください。記載されたインスタンスに持続的な余裕があることを示すものではありません。

```
Throughput estimation:
======================
Number of hybrid Pods with cross-boundary traffic:   100
Average request/response size:                        10 KB
Average requests per second per Pod:                  50
VXLAN overhead per packet:                            ~3% (50 bytes / ~1500 bytes)

Required throughput:
  100 Pods × 50 req/s × 10 KB × 2 (bidirectional) = ~100 MB/s = ~800 Mbps

Recommendation: c6i.xlarge (12.5 Gbps) with comfortable headroom
```

### Gateway のアップグレード

実際に公開されているリリースと、その chart/application の仕様を確認してください。この監査では 1.0.2 を検証しました。以前の 1.1.0 コマンドは未検証の例であり、アップグレードを実行した記録ではありません。管理対象の values/manifest とルートのインベントリを非公開でバックアップし、Helm の履歴を確認してください。revision 1 が適切だと決めつけず、正確なロールバック先を選んでください。

```bash
: "${KUBE_CONTEXT:?Set the reviewed Kubernetes context}"
: "${GATEWAY_VERSION:?Set an existing, reviewed release version}"
helm history eks-hybrid-nodes-gateway -n eks-hybrid-nodes-gateway   --kube-context "$KUBE_CONTEXT"
# OCI charts are inspected/pulled by an explicit version, not helm search repo.
helm show chart oci://public.ecr.aws/eks/eks-hybrid-nodes-gateway   --version "$GATEWAY_VERSION"
helm template eks-hybrid-nodes-gateway \
  oci://public.ecr.aws/eks/eks-hybrid-nodes-gateway \
  --version "$GATEWAY_VERSION" --namespace eks-hybrid-nodes-gateway \
  --values values.yaml > gateway-upgrade-rendered.yaml
# Run only after reviewing the rendered diff, IAM, routes and rollback plan:
helm upgrade eks-hybrid-nodes-gateway \
  oci://public.ecr.aws/eks/eks-hybrid-nodes-gateway \
  --version "$GATEWAY_VERSION" --namespace eks-hybrid-nodes-gateway \
  --kube-context "$KUBE_CONTEXT" --values values.yaml
kubectl --context "$KUBE_CONTEXT" -n eks-hybrid-nodes-gateway \
  rollout status deployment/eks-hybrid-nodes-gateway --timeout=300s
```

Deployment のローリングアップデートはリーダーを認識しないため、スタンバイから先に置き換わる保証はありません。chart 1.0.2 ではカスタム `strategy` value は反映されません。ホスト間 anti-affinity/キャパシティ、Lease の変更、ルート/VTEP の収束によって、トラフィックが中断する可能性があります。過去の 5～10 秒や 40～55 秒という例は、アップグレードの SLO ではありません。Helm のロールバックにも互換性のある CRD/設定と、アプリケーション/ルートの検証が必要です。ロールバックですべての外部 AWS ルートが自動的に元に戻るわけではありません。

### クリーンアップ

**Helm のアンインストール後も AWS ルートは残ります。** インストール前と削除前に、テーブル、CIDR、以前のターゲット、現在の Gateway ENI を記録してください。まず Gateway に依存するトラフィックを移行/ドレインしてください。所有する VTEP オブジェクトを変更する前にコントローラーを停止し、オブジェクトが再作成されないようにしてください。

```bash
: "${KUBE_CONTEXT:?Set the reviewed Kubernetes context}"
: "${AWS_REGION:?Set the reviewed AWS Region}"
: "${ROUTE_TABLE_ID:?Set one route table whose ownership was confirmed}"
# Snapshot/read current targets before deciding which routes to restore or delete.
aws ec2 describe-route-tables --region "$AWS_REGION"   --route-table-ids "$ROUTE_TABLE_ID" --output json
kubectl --context "$KUBE_CONTEXT" get ciliumvtepconfig hybrid-gateway -o yaml
# Disruptive: retire/migrate traffic and record the current leader/ENI before running.
helm uninstall eks-hybrid-nodes-gateway -n eks-hybrid-nodes-gateway   --kube-context "$KUBE_CONTEXT" --wait --timeout=180s
```

Gateway Pod がなくなった後、移行計画で必要とされているルートターゲットを以前の値に戻してください。ルートを削除するのは、そのルートテーブル/CIDR/現在のターゲット/所有権が廃止計画と一致している場合に限ります。設定済みの CIDR をすべて無条件に削除しないでください。別の所有者がターゲットを変更している可能性があります。承認済みの変更ごとに AWS の状態を再取得し、アクセス/転送エラーとリソース不在を区別してください。

コントローラーが管理する `ciliumvtepconfig/hybrid-gateway` は、残っている consumer/controller が所有していないことを確認した後にだけ削除してください。この release の Pod Identity association/role、メトリクスリソース、専用キャパシティは、記録されているインフラ所有者を通じて削除してください。Helm release がアンインストールされても、課金対象のリソースがなくなったとは限りません。namespace やノードラベルを削除するのは、それらが専有物であり、無関係なワークロードが残っていない場合だけです。最終的なアプリケーション経路、ルート、association、キャパシティを検証してください。

---

## 比較: Gateway の使用と不使用

### 機能の比較

| 考慮事項 | この Gateway を使わないルーティング可能な Pod | Hybrid Nodes Gateway |
|---|---|---|
| ルーティング | BGP/静的ルーティング、または別の管理対象の自動化経路 | 集約 VPC ルートに加え、Cilium VTEP/ローカルトンネルの調整 |
| 設定 | アンダーレイ/ルーター/CNI/アドレスの計画 | 同じアンダーレイの計画に加え、適格な Gateway ノード、IAM、AWS Cilium VTEP/L7 プロファイル、ルートの所有権 |
| Webhook と ALB/NLB の IP ターゲット | 有効なルート、リモート Pod ネットワーク、戻り経路、セキュリティルールがあれば利用可能 | これらのアプリケーション/コントロールプレーンの前提条件に加え、Helm のインストールだけでは不十分 |
| CNI | サポート対象のルーティング可能な Pod 設計を選択する | L7 proxy を無効にした AWS メンテナンス版 Cilium VTEP 統合が必要 |
| キャパシティ | 実際のルーター/リンク/CNI/ホストの上限 | 1 つのアクティブ Gateway のキャパシティと、すべての基盤リンク/経路の上限 |
| HA | 所有するネットワーク/収束の設計 | アクティブ/スタンバイ Lease とルート/VTEP の収束。一時的な中断の可能性あり |
| コスト | クラスター/Hybrid Nodes、接続、インフラ、運用 | これらのコストに加え、Gateway EC2/ストレージ、Gateway ノードが Auto Mode を使う場合の Auto Mode 料金、追加の AZ 間トラフィックの可能性 |
| 削除 | 所有するルート/リソースを調整する | Helm は外部 AWS ルート、IAM association、専用キャパシティを削除しない |

### Gateway を使う場合

AWS Cilium/VTEP プロファイルとアクティブ/スタンバイのホップがワークロードに適合し、Pod ルートの所有権を簡素化できる場合に使用してください。プライベートなノード到達性、MTU、CIDR、セキュリティルール、障害復旧に関するネットワークチームの責任はなくなりません。既存のネイティブルーティング、互換性のない CNI/L7 要件、異なるキャパシティ/障害ドメインのニーズがある場合は、別の設計のほうが適していることがあります。どちらの選択肢にも、普遍的なレイテンシー、可用性、コスト上の優位性はありません。

### パフォーマンス特性

**以下の元の推定値は未測定の例であり、現在のベンチマーク結果ではありません。** ネイティブルーティングにも処理/キューイングの遅延があり、VXLAN のオーバーヘッドはパケットサイズ、CPU、リンクの上限、オフロードの動作によって異なります。ジャンボフレームを使っていても、ホップが 1 つ増えることが影響する場合があります。

| メトリクス | 元のネイティブ/BGP の例 | 元の VXLAN の例 |
|---|---|---|
| レイテンシーのオーバーヘッド | 約 0 ms | 約 0.1～0.5 ms |
| スループット | DX/VPN の全帯域幅 | min（Gateway インスタンスの BW、DX/VPN の BW） |
| パケットのオーバーヘッド | このオーバーレイでは 0 バイト | IPv4 VXLAN で約 50 バイト |
| ジッター | DX/VPN に依存 | DX/VPN と VXLAN 処理に依存 |
| PPS | ネットワークに依存 | Gateway CPU が上限になる可能性あり |

スループットの式では、バースト/ベースライン、PPS、CPU、アプリケーションの制約が省略されています。保証値として扱わないでください。以前の 5～10 秒というフェイルオーバー時間や、「複雑さが低い/インストールが 1 回だけ」という主張にも、上記の運用上の条件が当てはまります。

### 手動ルーティングから Gateway への移行

1. 正確なテーブル/CIDR/現在のターゲットの所有権と、既存の BGP/静的/NAT/CNI の状態を非公開で記録します。ロールバックを計画し、アンダーレイ、ファイアウォール、ネットワークの重複を確認します。
2. 適格な Gateway ノード、ワークロード IAM、確認済みの AWS Cilium VTEP/L7 プロファイルを準備します。CNI の変更自体がトラフィックを中断する可能性があります。
3. コントローラーのインストールを**ルート変更を伴う切り替え**として扱います。リーダーは同じ CIDR の既存ルートを置き換える可能性があります。CreateRoute が単に失敗し、古いターゲットが維持されると想定してはいけません。
4. クラウド/Hybrid の直接 IP、ClusterIP、実際の Webhook/LB トラフィック、双方向の戻り経路を検証します。他のルートコントローラーが相互に上書きし続けないよう調整します。
5. 所有権が確認された古いリソースだけを廃止します。Gateway が同じテーブル/CIDR をすでに再利用している状態で、すべての手動/BGP ルートを削除しないでください。

ロールバックでは Gateway コントローラーを停止し、記録した以前のターゲットと互換性のある Cilium/ネットワーク設定を復元したうえで、トラフィックを再検証する必要があります。Helm のロールバック/アンインストールだけでは、外部ルートの変更は元に戻りません。より具体的なルートは最長プレフィックス一致の影響を考慮した意図的なルーティング設計であり、一般的な競合回避策ではありません。

---

## ベストプラクティス

### セキュリティ

#### 最小権限の IAM

上記の 4 つの実行時アクションと、正確な所有ルートテーブルのポリシーを使用してください。DeleteRoute は承認済みのクリーンアップ担当者に限定します。Gateway values、ServiceAccount、ノードラベル、Pod Identity association へのアクセスを管理してください。コンテナに `privileged: true` が設定されていなくても、host-network と NET_ADMIN は特権的なインフラアクセスです。

#### セキュリティグループのベストプラクティス

実際の Hybrid Node のプライベート CIDR、想定するアプリケーションポート、必要な API/DNS/メトリクス経路を使用してください。NACL はステートレスです。インバウンドの UDP8472 許可ルールを 1 つ追加しただけでは、双方向で機能するポリシーにはなりません。交換ノードのアドレスと、必要なすべての戻りトラフィックを確認してください。

#### ネットワークのセグメンテーション

Gateway は host networking で実行されます。hostNetwork トラフィックに対する通常の Pod NetworkPolicy の扱いは実装によって異なり、ノード/ENI/ファイアウォール制御の代わりにはなりません。実際のワークロードエンドポイントに対してサポートされている L3/L4 ポリシーを適用し、NAT/カプセル化後の送信元 ID を検証してください。CIDR セレクターは Kubernetes namespace を識別しません。Cilium L7 ルールは、この Gateway で必要な `l7Proxy=false` プロファイルと競合します。

### パフォーマンス

#### Gateway インスタンスのサイズ選定

持続的な帯域幅/バースト許容量、PPS、パケットサイズ、CPU/メモリ、障害時の余裕を基にしてください。元の「使用率 60% 超でアップグレード、20% 未満でダウンサイジング、25 Gbps 超なら c6in を選択、最大 100 Gbps」というルールは未測定の経験則であり、キャパシティ保証でも、現在のインスタンスファミリーの仕様でもありません。AWS の現在の Gateway 運用表では、c6in.2xlarge は**最大 40 Gbps**と記載されています。以前の 50 Gbps というサイズ選定値は、未検証の過去の値としてのみ残しています。

EC2 の NetworkIn/NetworkOut の Sum は、期間内のバイト数です。期間で割ると bytes/s になります。これらのインスタンスメトリクスには他のトラフィックも含まれるため、VXLAN/アプリケーションのスループットを単独では測定できません。Average/Maximum のデータポイントを持続的なビットレートの保証として扱わないでください。

#### レイテンシーの監視

curl がインストール済みの、承認済みの既存クライアントワークロードを準備してください。probe の起動時にパッケージをインストールしたり、`compute-type=ec2` でクラウドノードが選択されると想定したりしないでください。ターゲットは実際に listen している必要があります。明示的に選択した各場所から、直接 Pod IP と ClusterIP/実際のアプリケーションエンドポイントを別々に、この上限付きチェックでテストしてください。`time_total` には DNS、接続/TLS、サーバー処理時間が含まれます。ネットワーク RTT だけを測定する値でも、オーバーヘッドのベンチマークでもありません。

```bash
#!/usr/bin/env bash
set -euo pipefail
: "${KUBE_CONTEXT:?Set the reviewed Kubernetes context}"
: "${PROBE_NAMESPACE:?Set the approved probe namespace}"
: "${PROBE_CLIENT_POD:?Set an existing client Pod with curl installed}"
: "${PROBE_URL:?Set the actual listening application URL}"
# Select and inspect the client node first; run separately from cloud and Hybrid clients.
kubectl --context "$KUBE_CONTEXT" -n "$PROBE_NAMESPACE" get pod "$PROBE_CLIENT_POD" -o wide
for attempt in 1 2 3; do
  kubectl --context "$KUBE_CONTEXT" -n "$PROBE_NAMESPACE" exec "$PROBE_CLIENT_POD" -- \
  curl --fail --show-error --silent --connect-timeout 3 --max-time 10 \
  --output /dev/null --write-out 'http_code=%{http_code} total_seconds=%{time_total}\n' \
  "$PROBE_URL"
done
```

### コスト

#### Gateway のコスト

Gateway ソフトウェアの料金はありません。EC2、ストレージ、Auto Mode の管理料金（Gateway ノードが Auto Mode で実行される場合のみ）、AZ 間データ転送、プライベート接続、可観測性に加え、通常のクラスター/Hybrid Nodes のコストも考慮してください。「同じ VPC 内」であっても、AZ 間のデータ転送が無料とは限りません。別の AZ を経由するルーティングでは、トラフィック料金が加わることがあります。アクティブなリーダーは 1 つだけです。そのため、複数 AZ に Gateway ノードがあっても、他の AZ の Pod、ALB、スクレイパーからの Hybrid トラフィックはリーダーの AZ に入ります（[AWS 運用ガイド](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-gateway-operations.html)）。大量のトラフィックがある場合は、Cilium BGP または静的ルートを使った別のルーティング可能な Pod CIDR 設計と Gateway を比較してください。Gateway が管理するのは、設定済みの Pod CIDR ルートと Cilium VTEP 設定です。アプリケーション、Webhook、トラフィック量に応じて経路を選択するものではありません。ネイティブルーティングと Gateway の自動化で、同じ宛先ルートを管理しないでください。両者を組み合わせるには、ルーティングの所有権を明確に分け、往路と復路を検証する必要があります。また、どちらの設計もクライアント Pod の AZ 経由で外部へ出ることを保証しません。

**過去の推定値であり、現在の見積もり価格や測定済みの節約額ではありません:** 以下の元の料金/割引には、検証可能な根拠が残っていません。参考情報として残しています。実際の使用量と[AWS の EKS 料金ページ](https://aws.amazon.com/eks/pricing/)、EC2 の契約条件、データ転送経路に基づき、日付を明記したリージョン別の見積もりを作成してから判断してください。

| コンポーネント | 元の未検証の月額推定（us-west-2） | 備考 |
|-----------|-------------------------|-------|
| 2 台の c6i.large（Gateway インスタンス） | 約 $124（1 台あたり $0.085/時） | オンデマンド料金 |
| 2 台の c6i.large（1 年 RI） | 約 $78 | 前払いなしの RI |
| 2 台の c6i.large（1 年 Savings Plan） | 約 $81 | Compute Savings Plan |
| EBS（20 GiB gp3 × 2） | 約 $3.20 | 最小限のストレージ |
| データ転送（元の想定） | $0 | 普遍的なルールとしては誤り。AZ 間の料金が発生する場合があります |
| **合計（オンデマンド）** | **約 $127/月** | Gateway インスタンス 2 台分 |

#### コスト最適化のヒント

測定値とスタンバイ/障害時の要件に照らして適切なサイズを選んでください。固定の節約額を想定せず、安定した使用量と実際の契約条件に基づいてコミットメント割引を評価してください。明確な中断許容時間に基づいてキャパシティタイプを選択してください。レプリカが 2 つあるから Spot が安全だと推測したり、すべての Gateway Deployment で中断許容度が同じだと考えたりしないでください。

### 既存の Hybrid Nodes 機能との統合

| 機能 | 必要な考慮事項 |
|---|---|
| GPU ワークロード | ネットワーク到達性と、ドライバー、device plugin、GPU ワークロードのサポートは別のものです |
| 配置 | 適格なノードにラベル/taint を適用します。セレクターはキャパシティをプロビジョニングしません |
| 制限されたネットワーク | 必要なプライベート/API/レジストリ/DNS 経路を用意します。Hybrid Nodes は AWS/コントロールプレーンへの依存から完全に切り離されているわけではありません |
| SSM / IAM Roles Anywhere | Hybrid Node の認証情報は、クラウド Gateway のワークロードロールとは別です |
| nodeadm のライフサイクル | ノード参加と Gateway トンネルの調整は別の責務です |
| ネットワークポリシー | サポートされている L3/L4 の動作と host-network の例外を検証します。L7 が包括的にサポートされているわけではありません |
| Service と Webhook | ClusterIP SNAT、ルート、エンドポイント到達性、実際のリクエスト経路を検証します |
| DNS | ノードタイプが混在する場合は適切な DNS 設定が必要です。Gateway のインストールによって DNS が利用可能になるわけではありません |

Gateway Deployment はそれぞれ 1 つの EKS クラスターに属します。追加の VPC からアクセスするには、別途サポート対象のルート/セキュリティ/アドレス設計が必要です。単一の Helm release でマルチクラスターや Transit Gateway のルーティングが作成されると推測しないでください。設定済みの VPC プレフィックスによって VTEP の照合対象が決まります。インターネット向けのデフォルトルートが自動作成されるわけではありません。Gateway が基盤の接続を作成しない場合でも、既存の DX/VPN 設定には MTU、ルート、ファイアウォールの変更が必要になることがあります。

---

## 参考資料

### AWS ドキュメント

- [EKS Hybrid Nodes の概要](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-overview.html)
- [EKS Hybrid Nodes のネットワーキング](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-networking.html)
- [EKS Hybrid Nodes の CNI 設定](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html)
- [EKS Hybrid Nodes のトラブルシューティング](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-troubleshooting.html)
- [VPC ルートテーブル](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Route_Tables.html)
- [Gateway CNI の要件](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-gateway-cni.html)

### オープンソース

- [EKS Hybrid Nodes Gateway GitHub リポジトリ](https://github.com/aws/eks-hybrid-nodes-gateway)
- [Cilium VTEP ドキュメント](https://docs.cilium.io/en/stable/network/vtep/)
- [Linux VXLAN ドキュメント](https://www.kernel.org/doc/html/latest/networking/vxlan.html)

### 関連する内部ドキュメント

- [前提条件とシステム要件](./01-prerequisites.md)
- [ネットワークの設定](./02-network-configuration.md)
- [ノードのブートストラップ](./04-node-bootstrap.md)
- [運用とメンテナンス](./08-operations.md)
- [Bare Metal OS Setup](./09-bare-metal-os-setup.md)
- [Cilium の詳細](../networking/cilium/README.md)
- [VPC CNI](../networking/01-vpc-cni.md)

---

< [前へ: Bare Metal OS Setup](./09-bare-metal-os-setup.md) | [目次](./README.md) >
