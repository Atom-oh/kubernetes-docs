# EKS Hybrid Nodes Gateway

< [前へ: ベアメタル OS のセットアップ](./09-bare-metal-os-setup.md) | [目次](./README.md) >

> **検証済みの基準**: Gateway/chart 1.0.2。EKS がサポートする Kubernetes バージョンと、Gateway の前提条件を満たす AWS メンテナンス版 Cilium リリースを使用してください。
> **最終更新日**: 2026年10月18日

---

## 概要

EKS Hybrid Nodes Gateway は、オンプレミスまたはエッジ環境の Hybrid Nodes 上で稼働する Kubernetes Pod と Amazon VPC の間の接続を自動化する、オープンソースのネットワークコンポーネントです。2026年4月21日に一般提供が発表されたこの Gateway は、自身が管理する Pod のルートと VXLAN 転送状態を自動化します。一方、アンダーレイの到達性、ルーティングの所有権、ファイアウォール／MTU の計画、ロールアウト、クリーンアップには、引き続き明示的な設定が必要です。

Gateway は、VPC 内の専用 EC2 Gateway インスタンスと、オンプレミスの Cilium 管理下にある Hybrid Nodes の間に VXLAN トンネルを確立して動作します。VPC のルートテーブルを自動的に設定し、転送データベース（FDB）エントリを管理し、Cilium VTEP（VXLAN Tunnel Endpoint）との連携を設定することで、VPC 内の Pod が Hybrid Nodes 上の Pod と直接通信できるようにします。ただし、転送の成功には、レビュー済みのアンダーレイ、CNI、IAM、セキュリティルール、アプリケーション経路が引き続き必要です。

**主な特長:**

- **オープンソース**: [github.com/aws/eks-hybrid-nodes-gateway](https://github.com/aws/eks-hybrid-nodes-gateway) で全ソースを利用できます
- **Gateway ソフトウェア料金なし**: EC2、ストレージ、Auto Mode の料金（Gateway ノードが Auto Mode 上で稼働する場合のみ。マネージドまたはセルフマネージドのノードグループも利用可能）、AZ 間トラフィック、接続、オブザーバビリティには引き続き費用がかかります
- **ルート管理の自動化**: リーダーが設定済みの集約 VPC Pod ルートを設定し、各レプリカが CiliumNode ごとのローカルトンネル状態を個別に調整します
- **高可用性**: フェイルオーバーのための Lease ベースのリーダー選出を備えた、2 レプリカの Deployment をサポートします
- **Cilium との連携**: Cilium の VTEP 機能を活用し、VXLAN トンネルを介した透過的な Pod 間ルーティングを可能にします

### 学習目標

このドキュメントを読み終えると、次のことができるようになります。

1. VXLAN トンネリング、リーダー選出、VPC ルート管理を含む、EKS Hybrid Nodes Gateway の**アーキテクチャを説明する**
2. IAM ロール、セキュリティグループ、Cilium VTEP 連携を含め、Helm を使用して Gateway を**デプロイし、設定する**
3. VPC Pod と Hybrid Node Pod の間の双方向のトラフィックフローを**追跡する**
4. 複数レプリカの Gateway Deployment で高可用性を**実装し**、フェイルオーバーの動作を理解する
5. モニタリング、スケーリング、一般的な障害シナリオを含め、Gateway Deployment を**運用し、トラブルシューティングする**
6. Hybrid Nodes のネットワーク方式を**比較し**、Gateway と手動ルーティングのどちらを使用するか判断する
7. 本番環境の Gateway Deployment におけるセキュリティ、パフォーマンス、コスト最適化のベストプラクティスを**適用する**

### 問題: Hybrid 環境における Pod ルーティングの手動管理

Gateway が利用可能になる前は、VPC と Hybrid Nodes の間で Pod レベルの通信を有効にするには、多くの手作業が必要でした。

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

Gateway により、複雑でエラーが起きやすく、複数チームにまたがっていたネットワーク上の課題を、いくつかの設定値を指定するだけの単一の Helm インストールに変えられます。

---

## アーキテクチャの詳細

### 高レベルアーキテクチャ

EKS Hybrid Nodes Gateway は VPC とオンプレミスネットワークの境界に位置し、Pod トラフィックを中継する VXLAN ベースのブリッジとして機能します。次の図に、全体的なアーキテクチャを示します。

![クラウド EC2 ワーカー上のリーダー Gateway とスタンバイ Gateway がローカルトンネル状態を維持し、設定済みの VPC ルートがトラフィックをアクティブなリーダーへ誘導します。](../.gitbook/assets/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-0.html)

### VXLAN トンネルの仕組み

Gateway は VXLAN（Virtual Extensible LAN）を使用し、VPC とオンプレミス環境の間で Pod トラフィックをカプセル化します。トンネルの確立と維持の仕組みは次のとおりです。

#### Gateway 側の VXLAN インターフェイス

Gateway Pod が EC2 インスタンス上で起動すると、次のパラメータを持つ `hybrid_vxlan0` ネットワークインターフェイスを作成します。

| パラメータ | 値 | 説明 |
|-----------|-------|-------------|
| **インターフェイス名** | `hybrid_vxlan0` | Gateway 上の VXLAN トンネルインターフェイス |
| **VNI (VXLAN Network Identifier)** | 2 | Cilium VTEP 経路と互換性のある Gateway のデフォルト値。CiliumVTEPConfig のフィールドではありません |
| **UDP ポート** | 8472 | Gateway/Cilium の VXLAN ポート。VXLAN に IANA が割り当てたポートは 4789 です |
| **ローカル IP** | Gateway EC2 インスタンスのプライベート IP | VXLAN カプセル化パケットの送信元 IP |
| **学習機能** | 無効 | FDB エントリは Gateway が静的に設定します |

Gateway は netlink を使用してこのインターフェイスを作成します。以下は概念的な例であり、コントローラーと並行して実行するコマンドではありません。バージョン 1.0.2 ではこのインターフェイスに IP アドレスは割り当てられません。外側のトンネルには Gateway ノードのプライベート IP が使用されます。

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

ノード調整処理は、`eks.amazonaws.com/compute-type: hybrid` ラベルが付いた `CiliumNode` オブジェクトを監視します。すべての Gateway レプリカ上で実行され、ノードの内部 IP と割り当てられた Pod CIDR をもとに、次の 3 種類のローカルエントリを設定します。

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

コントローラーは Cilium インターフェイスの MAC を検出するのではなく、ノードの IPv4 アドレスからリモート MAC を導出します。この経路では、静的な neighbor/FDB エントリにより動的学習への依存を避けます。それでも、調整エラー、古いエントリ、アンダーレイの障害によって転送が中断する可能性があります。これらのローカルルートは、VPC ルートテーブルのエントリとは別のものです。

#### Hybrid Node 側（Cilium VTEP）

Hybrid Node 側では、Cilium の VTEP（VXLAN Tunnel Endpoint）機能がトンネルの終端処理を担います。Gateway は `CiliumVTEPConfig` カスタムリソースを通じて、自身をリモート VTEP として登録します。これにより、各 Hybrid Node 上の Cilium エージェントに次の情報が伝わります。

1. VPC CIDR 宛てのトラフィックは VXLAN でカプセル化する
2. カプセル化したトラフィックは Gateway の IP アドレスに送信する
3. VXLAN トンネルは UDP ポート 8472 で VNI 2 を使用する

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

Hybrid Node 上の Pod が VPC の IP アドレス（たとえばクラウド側の Pod または AWS サービスのエンドポイント）宛てにトラフィックを送ると、Cilium エージェントは次の処理を行います。

1. 宛先を CiliumVTEPConfig 内のエンドポイントの `cidr` と照合する
2. VNI 2 でパケットを VXLAN カプセル化する
3. 外側の UDP パケットをポート 8472 で Gateway の IP アドレスに送る
4. Gateway がカプセル化を解除し、内側のパケットを VPC に転送する

### リーダー選出と高可用性

Chart のデフォルトは 2 レプリカの Deployment です。両方のレプリカがローカルの VXLAN/FDB/neighbor/ルートを維持します。AWS VPC ルートと、コントローラーが管理する `hybrid-gateway` という名前の `CiliumVTEPConfig` を更新するのは、リーダーだけです。

#### Lease ベースのリーダー選出

リーダー選出には、標準の Kubernetes Lease リソースを使用します。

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

この Lease は観察例であり、適用するマニフェストではありません。holder identity は必ずしも Pod 名ではありません。運用上の操作を行う前に、対応するノード／Pod を特定してください。次のバイナリフラグで選出のタイミングを制御します。chart 1.0.2 には `leaderElection` values オブジェクトはありません。

| パラメータ | デフォルト値 | 説明 |
|-----------|---------------|-------------|
| `--leader-election-lease-duration` | 3s | 選出 Lease の期間 |
| `--leader-election-renew-deadline` | 2s | リーダーの更新期限 |
| `--leader-election-retry-period` | 1s | 選出の再試行間隔 |

#### リーダーの役割

リーダー Pod は次を担当します。

1. **VPC ルートテーブルの管理**: 指定した VPC ルートテーブルにルートを作成・更新し、Hybrid Pod CIDR をリーダーの EC2 インスタンス ENI に向ける
2. **CiliumVTEPConfig の管理**: CiliumVTEPConfig リソースを作成・更新し、Hybrid Nodes の VTEP トラフィックをリーダーの EC2 インスタンス IP に向ける
3. **FDB/ARP/ルートの設定**: すべての Hybrid Nodes のエントリをローカル VXLAN インターフェイスに設定する
4. **ノードの監視**: スタンバイと同様に CiliumNode オブジェクトを監視してローカルトンネルエントリを更新する。ノードイベントごとに AWS ルートを作成／削除するわけではありません

#### スタンバイの役割

スタンバイ Pod は次を行います。

1. **VXLAN トンネルの維持**: `hybrid_vxlan0` インターフェイスをアクティブに保ち、FDB/ARP/ルートエントリを設定した状態にする
2. **VPC ルートを設定しない**: VPC ルートテーブルを変更するのはリーダーだけです
3. **CiliumVTEPConfig を更新しない**: VTEP 設定を更新するのはリーダーだけです
4. **Lease を監視する**: リーダーに障害が発生した場合に備えて、継続的に Lease の取得を試みる

### VPC ルートテーブルの自動管理

リーダーになると、Gateway は設定済みの各ルートテーブルに、設定された集約 `podCIDRs` のルートを作成または置換します。まず AWS ルートを更新し、その後 CiliumVTEPConfig を upsert します。CiliumNode の調整では、各レプリカ上で各ノードのローカルトンネルエントリを個別に維持します。

![CiliumNode イベントによってすべてのレプリカのローカルトンネルエントリが更新されます。これとは別に、リーダーのセットアップで集約 AWS ルートを更新してから VTEP エンドポイントを更新します。ノードの離脱ごとに AWS ルートを削除することはありません。](../.gitbook/assets/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-1.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-1.html)

Gateway は EC2 API を使用してルートを管理します。

| API 呼び出し | 使用時点 | 目的 |
|----------|-----------|---------|
| `ec2:DescribeRouteTables` | アクセス確認とリーダーのセットアップ | 明示的に設定されたルートテーブルを読み取る |
| `ec2:CreateRoute` | 設定済み CIDR のルートが存在しない場合のリーダーのセットアップ | 集約 Pod CIDR ルートを追加する |
| `ec2:ReplaceRoute` | 対象が異なる場合のリーダーのセットアップ | 設定済みルートを現在のリーダーのプライマリ ENI に向け直す |
| `ec2:DescribeInstances` | 起動時、フェイルオーバー時 | Gateway EC2 インスタンスの ENI ID を特定する |

Gateway の実行時処理は `DeleteRoute` を呼び出しません。Helm の削除でも AWS ルートはクリーンアップされません。同じ CIDR の既存ルートは、別のシステムが作成したものであっても置換される可能性があります。インストール前に、所有権と切り替え／ロールバック計画を確認してください。

これらの仕様は、[1.0.2 の実装](https://github.com/aws/eks-hybrid-nodes-gateway/tree/v1.0.2/internal)と [AWS の運用ガイダンス](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-gateway-operations.html)を照合して確認されています。API の読み取り、readiness 状態、またはリーダーメトリクスだけでは、エンドツーエンドの転送が機能していることは証明できません。

### コンポーネント間の連携の概要

次の図に、各コンポーネントの連携を示します。

![クラウド EC2 ワーカー上の Gateway レプリカは CiliumNode を監視し、リーダーは集約 AWS ルートと CiliumVTEPConfig エンドポイントを設定します。](../.gitbook/assets/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-2.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-2.html)

---

## 前提条件

EKS Hybrid Nodes Gateway をデプロイする前に、以下の前提条件をすべて満たしていることを確認してください。

### EKS クラスターの設定

| 要件 | 詳細 |
|-------------|---------|
| **EKS バージョン** | EKS と選択したアドオンが現在サポートしているバージョン |
| **アドレスファミリー** | IPv4。VPC、Service、リモートノード、リモート Pod のネットワークは重複しないこと |
| **Hybrid Nodes** | 少なくとも 1 台の Hybrid Node が設定され、クラスターに参加していること |
| **認証モード** | `API` または `API_AND_CONFIG_MAP` |
| **エンドポイントアクセス** | パブリックのみ、またはプライベートのみ（「パブリックとプライベート」は不可） |
| **リモート Pod ネットワーク** | クラスター内の Hybrid Nodes に Pod CIDR が設定されていること |

### CNI の要件

Gateway には、特定の CNI 設定が必要です。

| 場所 | CNI | バージョン | VTEP サポート |
|----------|-----|---------|--------------|
| **マネージド／セルフマネージドのクラウドノード** | Amazon VPC CNI | サポート対象のアドオンバージョン。Hybrid ClusterIP SNAT の除外を設定 | 不要 |
| **Auto Mode のクラウドノード** | 組み込みネットワーク | Auto Mode 対応の設定を使用 | 不要 |
| **Hybrid Nodes** | AWS メンテナンス版 Cilium | [CNI の設定](#cni-configuration)に記載されたブランチの最低バージョンを満たすこと | VTEP を有効化し、L7 proxy を無効化 |

> この Gateway の実装には AWS Cilium VTEP 連携が必要です。Calico 対応コントローラーではありません。CNI/L7 の要件が合わない場合は、別途サポートされている routable-Pod 設計を使用してください。[Hybrid クラスター作成の要件](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cluster-create.html)では、Hybrid Nodes に対し、API/API_AND_CONFIG_MAP 認証、IPv4、パブリックのみまたはプライベートのみのエンドポイント接続が求められます。

### ネットワーク接続

VPC とオンプレミス環境の間に、プライベート接続がすでに確立されている必要があります。

| 接続の種類 | 使用する場面 | 備考 |
|-------------------|-------------|-------|
| **AWS Direct Connect** | 一貫した低レイテンシーが必要な本番ワークロード | 専用接続。耐障害性とレイテンシーは、実際の冗長構成によって異なります |
| **AWS Site-to-Site VPN** | 標準的なハイブリッド接続 | IPsec 接続。スループットは、選択したトンネル構成、パケット構成、ルーティングによって異なります |
| **Transit Gateway + VPN** | 複数の VPC がある環境 | VPN 終端を一元化し、高スループット向けの ECMP をサポートします |
| **カスタム VPN（例: WireGuard）** | 特殊な要件 | セルフマネージドのトンネル。AWS VPN の制限が問題となる場合に有用です |

> **注**: Gateway は VPC とオンプレミス間の基盤接続を確立しません。Pod レベルのルーティングのために、既存の接続上に VXLAN オーバーレイを追加します。

### EC2 Gateway インスタンス

Gateway Pod を実行するには、VPC 内に少なくとも 2 台の EC2 インスタンスが必要です。

```yaml
# Recommended EC2 instance configuration for gateway nodes
Instance type: c6i.large (2 vCPU, 4 GiB RAM) or larger
AMI: Amazon Linux 2023 (EKS optimized)
Placement: Spread across at least 2 Availability Zones
EBS: 20 GiB gp3 (minimal storage needed)
```

Gateway インスタンスは、次の条件を満たす必要があります。

1. クラウド EC2 ノードとして登録されていること。マネージド／セルフマネージドの AWS VPC CNI と Auto Mode の組み込みネットワークを区別してください
2. 適切なノードロールと、別途スコープを限定した Gateway ワークロードロールを持つこと（[IAM の設定](#iam-configuration)を参照）
3. Gateway Pod のスケジューリング用にラベル付けされていること（[インストール](#installation-and-configuration)を参照）

### セキュリティグループの設定

実際のノード／Pod CIDR と、レビュー済みのポートを使用してください。UDP 8472 だけでは、すべてのアプリケーション経路やコントロールプレーン経路は確立されません。次の通信を分けて確認してください。

| 通信経路 | 必要な確認 |
|---|---|
| Gateway のプライマリ IP ↔ Hybrid Node の IP | 外側の VXLAN UDP 8472 を双方向に許可 |
| クラウドワークロード ↔ Hybrid Pod | 想定される内側のアプリケーションプロトコル／ポートと、その戻りトラフィック |
| ノード → Kubernetes API、AWS API／レジストリ、DNS | 実際のエンドポイント／リゾルバー、TCP 443、必要な DNS 経路 |
| コントロールプレーン → kubelet | 対象ノードへの TCP 10250。ノードから外向きの API 443 通信とは別に確認 |
| Prometheus → Gateway | TCP 10080 を想定されたスクレイプ元に制限 |

セキュリティグループ、ステートレスな NACL、オンプレミスのファイアウォールは個別に考慮してください。必要なアプリケーション通信の代わりに、VPC 全体からの無制限なインバウンドを追加してはいけません。置き換え用のキャパシティを含め、リーダーになり得るすべてのノード IP を保護してください。

#### Terraform セキュリティグループの例

承認済みルールの一覧は、既存のノード／ネットワーク Terraform スタックで管理してください。Gateway 専用の UDP ルールは一部分にすぎず、ノードのセキュリティグループ全体を構成するものではありません。クラスターのブートストラップ、DNS、API、アプリケーションの要件を維持し、最終的な plan を確認してください。無制限の重複 SG を作成し、VXLAN ルールがあるから安全だと決めつけないでください。

### オンプレミスのファイアウォール設定

Elastic IP ではなく、プライベートアンダーレイ経由で到達可能な Gateway の**プライベートノード IP**を使用してください。リーダー／スタンバイになり得るすべてのノードに必要な UDP 8472 経路を許可し、Kubernetes API/kubelet、DNS、アプリケーションの通信も別途確認してください。Auto Mode などのノードマネージャーが Gateway インスタンスを置き換えたときは、ファイアウォールの更新も調整してください。この章や静的な SG 一覧だけでは、実際のファイアウォール経路は証明されません。

対象のプライマリ ENI で source/destination check を確認してください。Auto Mode では NodeClass の転送設定を使用します。マネージド／セルフマネージドのプロビジョニングでは、必要な ENI の変更を管理します。以下は現在の値を読み取るだけです。

```bash
: "${AWS_REGION:?Set the reviewed Region}"
: "${GATEWAY_PRIMARY_ENI_ID:?Set the verified gateway primary ENI}"
aws ec2 describe-network-interface-attribute --region "$AWS_REGION" \
  --network-interface-id "$GATEWAY_PRIMARY_ENI_ID" --attribute sourceDestCheck
```

### MTU に関する考慮事項

IPv4 VXLAN では、内側の Ethernet ヘッダーも含めて通常 50 バイトが追加されます。EC2 インターフェイスの最大値ではなく、エンドツーエンドで実効となるアンダーレイ MTU を使用してください。以下の元の MTU 数値は計画用の例示であり、経路の測定結果でも、DX/VPN に共通する設定値でもありません。

| コンポーネント | 推奨 MTU | 備考 |
|-----------|----------------|-------|
| Gateway EC2 インスタンス | 9001（ジャンボフレーム） | VPC 内のほとんどの EC2 インスタンスタイプのデフォルト |
| オンプレミスの Hybrid Nodes | 1500 以上 | ネットワークインフラによって異なります |
| VXLAN インターフェイス（実効値） | Path MTU - 50 | 例: Path MTU が 1500 の場合は 1450 |
| Direct Connect | 9001（ジャンボフレーム） | DX 接続がサポートする場合 |
| VPN トンネル | 1399-1500 | VPN 設定によって異なります |

VPC とオンプレミス間のネットワーク経路で標準的な MTU 1500 を使用している場合:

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

Gateway ワークロードロールは、EC2 ノードロールおよびオペレーターのプロビジョニング／クリーンアップ権限と分離してください。[AWS の導入ガイド](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-gateway-getting-started.html)では EKS Pod Identity が推奨されています。対象となるマネージド／セルフマネージドノードでエージェントが利用可能である必要があります。Auto Mode では Pod Identity サポートが提供されます。既存のインストールを確認せずに、アドオンを重複作成しないでください。

Gateway の実行時アクションは `ec2:DescribeRouteTables`、`ec2:DescribeInstances`、`ec2:CreateRoute`、`ec2:ReplaceRoute` です。Describe 操作には `Resource: "*"` が必要ですが、リージョンで制限してください。ルート書き込みには正確なルートテーブル ARN と VPC 条件を使用できます。廃止するルートの削除はオペレーターが行い、実行時権限には含まれません。

### スコープを限定した IAM ポリシー（本番環境向けに推奨）

アカウント、リージョン、VPC、ルートテーブル ID をレビュー済みのインベントリに置き換えて、次の内容を `gateway-permissions.json` として保存します。ID は例示であり、この監査でプロビジョニングされたリソースではありません。このポリシーは、ロールがこれらのルートテーブル内で変更できる宛先 CIDR を制限しません。これらのルートテーブルをルーティング上のセキュリティ境界として扱い、Gateway の values を編集できるユーザーや ServiceAccount を使用できるユーザーを制御してください。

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

ルートテーブル ARN と `ec2:Vpc` のスコープ指定は、[EC2 のルートテーブルポリシーの例](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ExamplePolicies_EC2.html)に沿っています。Describe リクエストが成功しても、CreateRoute/ReplaceRoute の認可があることは証明されません。切り替え前に、承認された環境で認可とルートの所有権をテストしてください。

### Terraform での IAM 設定

Pod Identity では、クラスター ARN を正確な値に置き換え、この信頼ポリシーを `gateway-trust.json` として保存します。条件でクラスター、namespace、ServiceAccount を紐付けるため、セッションタグを有効なままにする必要があります。IAM 権限だけでなく、Pod／ServiceAccount の作成権限と Pod Identity 関連付けの管理権限も制限してください。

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

[Pod Identity の信頼ポリシー](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-role.html)と[セッションタグ](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-abac.html)で、これらの条件を定義します。次の HCL は連携用の一部であり、provider／cluster スタック全体ではありません。各リソースの管理方法には Terraform または CLI のどちらか一方を使用してください。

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

レビュー済みの信頼／権限 JSON を IAM 管理者に渡し、ロールを準備します。関連付けの ServiceAccount 名は、レンダリングされた chart の名前と一致させる必要があります。Helm release／name の上書きにより名前が変わる場合があります。関連付けの設定は chart values とは別です。chart 1.0.2 は `serviceAccount.annotations` を無視します。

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

IRSA も選択肢ですが、実際の OIDC 信頼ポリシーと、レンダリング後の ServiceAccount に対するアノテーションが必要です。これらはレビュー済みの patch／overlay で管理してください。Helm が無視する value では IRSA を設定できません。ルート書き込み権限を、すべてのノードワークロードに広く付与しないでください。バイナリがノード ID を参照する EC2 metadata lookup と、SDK の認証情報チェーンは別の問題です。必要なノード ID 入力を提供・検証せずに、metadata をむやみに無効化しないでください。

Auto Mode での転送には `NodeClass.spec.advancedNetworking.sourceDestCheck: DisabledPrimaryENI` を使用します。マネージド／セルフマネージドノードのブートストラップでは、スコープを別途限定したノード／オペレーター権限を用いて、対象のプライマリ ENI で source/destination check を無効にする必要があります。`ModifyNetworkInterfaceAttribute` とクラスター／ロール／アドオンの作成は、上記 Gateway ワークロードポリシーには含まれません。

---

## インストールと設定

### 手順 1: Gateway ノードにラベルを付ける

対象となるクラウド EC2 ノードを先にプロビジョニングします。マネージド／セルフマネージドノードでは `autoMode.enabled=false`、Auto Mode では準備済みの NodeClass/NodePool と `autoMode.enabled=true` が必要です。転送、セキュリティグループ、IAM の前提条件を確認したノードだけにラベルを付けてください。プロバイダーが管理するインスタンスタイプや AZ のラベルを捏造しないでください。異なる AZ にある、対象となるノード 2 台を推奨します。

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

AWS アカウント、クラスター VPC、リモート Pod CIDR、実際の Gateway ENI、影響を受けるサブネット／コントロールプレーンのルートテーブルを確認します。このルーティング設計が所有するルートテーブルだけを選択してください。VPC 内のすべてのテーブルを列挙しても、それらすべてを変更する権限があることにはなりません。`remoteNetworkConfig` は `cluster` の直下にあり、`kubernetesNetworkConfig` の下ではありません。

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

インストール前に CNI、ノード、ワークロード IAM の手順を完了してください。リーダーは、設定済み CIDR の既存ルートを直ちに置換する可能性があります。所有権、戻りルート、ロールバックを確認したうえで、以下の values ファイルを使用してください。ここに記載したインストール手順はローカルで確認したものであり、実環境でインストールが成功した記録ではありません。以下に記載する日付付きのラボ観察やデモ動画はシミュレーション環境の説明であり、実際の Deployment を検証するものではありません。

### Helm values の全リファレンス

公開されている 1.0.2 chart では、`podCIDRs` と `routeTableIDs` に YAML 配列ではなく **CSV 文字列**を指定します。Helm の `--set` によるカンマ／リストの解析で型が変わらないよう、values ファイルを使用してください。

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

この chart は `image.repository`、`image.tag`、`image.pullPolicy`、命名用ヘルパーにも対応します。テンプレートは `replicaCount`、`nodeSelector`、`resources`、`affinity`、`topologySpreadConstraints`、`serviceAccount.annotations`、`leaderElection`、`logLevel`、`metrics`、`extraEnv`、カスタムボリュームの各 value を**接続していません**。YAML として受け付けられることを、設定が適用されたことだと解釈しないでください。ワークロード ID は別途設定してください。別の設定に保守された post-renderer が必要な場合は、生成された Deployment とアップグレード時の動作を明示的にレビューしてください。

どちらのモードでも host networking、NET_ADMIN、必須の host anti-affinity、推奨の AZ anti-affinity を使用します。chart は Service、ServiceMonitor、PDB を作成しません。Auto Mode は maxSurge=1/maxUnavailable=0、それ以外のノードでは 0/1 を使用します。どちらの戦略もリーダーの状態を考慮せず、中断のない転送を保証しません。host anti-affinity があるため、Auto Mode の surge には、もう 1 台の対象ノードが必要です。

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

実際の Lease holder、Gateway Pod のノード／IP、VTEP のエンドポイント／MAC、ルートの ENI を読み取り、それらが同じリーダーを示していることを確認します。holderIdentity はノードのホスト名と UUID の組み合わせの場合があるため、そのまま `kubectl logs` や `kubectl delete pod` に渡さないでください。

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

Pod が Running であること、readiness の応答、leader gauge は、転送の成功を証明しません。クラウドと Hybrid の両方で明示的に選択したワークロードから、両方向の通信、直接の Pod IP、Hybrid エンドポイントを持つ ClusterIP Service、実際の webhook 呼び出し、戻りトラフィックをテストしてください。サーバーがテスト対象のポートで実際に待ち受けている必要があります。ログは非公開に保ち、共有前にワークロードの機密データをマスキングしてください。

---

## CNI の設定

### Hybrid Nodes 上の Cilium VTEP 設定

AWS メンテナンス版の Cilium ビルドを使用してください。[Gateway の CNI 前提条件](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-gateway-cni.html)で指定されているブランチごとの最低バージョンは **1.17.13-1、1.18.8-1、または 1.19.2-1** です。これらは機能上の最低バージョンであり、ダウングレードやブランチサポートの無視を推奨するものではありません。既存のノードセレクター、IPAM 範囲、その他レビュー済みのリリース値を維持してください。

必要な変更は `vtep.enabled=true` と **`l7Proxy=false`** です。[運用](./08-operations.md)に記載された Cilium Ingress/Gateway API の L7 プロファイルは、同じ Cilium インストールでは有効にできません。ただし、ルーティング経路を使用する通常の HTTP アプリケーションが禁止されるわけではありません。VXLAN から暗号化を推測したり、無関係な例に記載されているという理由だけで WireGuard を有効にしたりしないでください。サポート対象となる具体的なデータパス／暗号化の組み合わせを確認してください。

#### Hybrid Nodes 上の Cilium VTEP を確認する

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

出力される ConfigMap の 2 つの値は、順に `true`、`false` でなければなりません。各 Hybrid Node 上の Cilium のヘルス状態と、コントローラーが管理する VTEP オブジェクトも確認してください。選択した Cilium イメージに同梱される CLI を使い、特定の `bpf vtep` コマンドを使う前にヘルプを確認してください。DaemonSet から選んだ Pod 1 つだけでは、すべてのノードを確認できません。

### クラウドノード上の VPC CNI 設定

AWS VPC CNI を実行するクラウドノードでは、**Hybrid エンドポイント宛ての ClusterIP トラフィック**に対して、Hybrid Pod CIDR を SNAT の対象から除外する必要があります。この設定がなくても Pod IP への直接通信が機能する場合があるため、直接 IP へのテストだけでは不十分です。その他の除外設定を維持し、アドオン設定の管理者と変更を調整してください。

```bash
: "${KUBE_CONTEXT:?Set the reviewed Kubernetes context}"
# MNG/self-managed cloud nodes using the aws-node DaemonSet:
kubectl --context "$KUBE_CONTEXT" -n kube-system get daemonset aws-node
# Preserve existing exclusions; use the complete reviewed CSV union, not just a new CIDR.
: "${SNAT_EXCLUDE_CIDRS:?Set existing exclusions plus all Hybrid Pod CIDRs}"
kubectl --context "$KUBE_CONTEXT" -n kube-system set env daemonset/aws-node \
  AWS_VPC_K8S_CNI_EXCLUDE_SNAT_CIDRS="$SNAT_EXCLUDE_CIDRS"
```

Auto Mode では、設定対象となる `aws-node` DaemonSet の代わりに組み込みネットワークが提供されます。この DaemonSet の手順でネットワークをインストールまたは置き換えないでください。サポートされている Hybrid Service 経路を別途検証してください。混在クラスターでは、そのコンポーネントが実際に管理しているクラウドノードに aws-node の設定を適用します。Prefix delegation／カスタムネットワークは別個の設計上の選択肢であり、Gateway の前提条件ではありません。

### CiliumVTEPConfig CRD の詳細

コントローラーの [1.0.2 upsert コード](https://github.com/aws/eks-hybrid-nodes-gateway/blob/v1.0.2/internal/cilium/vtep.go)では、次の API 形式を使用します。Gateway は `hybrid-gateway` という名前のオブジェクトを所有しますが、クラスター内に作成できる CiliumVTEPConfig オブジェクトが 1 つだけだという意味ではありません。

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

リーダーが変わると、`tunnelEndpoint` と `mac` が更新されます。各エンドポイントには `cidr` が 1 つあります。設定された VPC プレフィックスが複数ある場合は、エントリも複数になります。MAC はリーダーの VXLAN インターフェイスの実際の MAC であり、任意のダミー定数ではありません。伝播が常に 1～5 秒で完了すると仮定せず、Cilium の収束とアプリケーションの復旧を観察してください。以前のこの範囲は未検証の例示であり、測定結果ではありません。

---

## トラフィックフローのパターン

トラフィックが Gateway を通る仕組みの理解は、トラブルシューティングとキャパシティプランニングに欠かせません。このセクションでは、主要な各通信パターンについてシステム内のパケットの流れを追跡します。過去の図では、例示用として別の 10.100.0.0/20 Pod 範囲を使用しています。実際のすべての CIDR を調整せずに、このアドレス計画をインストール例と組み合わせないでください。

### パターン 1: VPC Pod から Hybrid Pod へ

最も一般的なパターンです。VPC 内のクラウドノードで動作する Pod が、オンプレミスの Hybrid Node 上で動作する Pod と通信する必要がある場合です。

![VPC のパケットは設定済みの集約ルートに従ってリーダーへ向かい、ノードごとのローカルルートを通って hybrid_vxlan0 経由で Hybrid Pod に到達します。](../.gitbook/assets/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-3.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-3.html)

**パケットフローの手順:**

1. クラウド Pod（`10.0.64.15`）が Hybrid Pod（`10.100.0.42`）にパケットを送信する
2. パケットが VPC ネットワークに入り、VPC ルートテーブルで設定済みの集約ルート `10.100.0.0/20 -> gateway ENI` と照合される
3. パケットが Gateway EC2 インスタンスのプライマリ ENI に到達する
4. Gateway の Linux ルーティングテーブルで、`10.100.0.0/24 via <hybrid-node-internal-ip> dev hybrid_vxlan0 onlink` のルートと照合される
5. Gateway がパケットを VXLAN カプセル化する（外側の送信元: Gateway IP、外側の宛先: Hybrid Node IP、VNI: 2、外側 UDP の宛先ポート: 8472）
6. カプセル化されたパケットが Direct Connect／VPN を通ってオンプレミスネットワークへ移動する
7. Hybrid Node の Cilium エージェントがポート 8472 で UDP パケットを受信する
8. Cilium が VXLAN パケットのカプセル化を解除し、内側のパケットを宛先 Pod に届ける

### パターン 2: Hybrid Pod から VPC Pod へ

Hybrid Node 上の Pod が、VPC 内の Pod（または任意の IP）に到達する必要がある場合です。

![Cilium は endpoint cidr を照合してリーダーのトンネルエンドポイント宛てにカプセル化し、Gateway はカプセル化を解除したパケットを VPC 経由で転送します。](../.gitbook/assets/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-4.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-4.html)

**パケットフローの手順:**

1. Hybrid Pod（`10.100.0.42`）がクラウド Pod（`10.0.64.15`）にパケットを送信する
2. Hybrid Node 上の Cilium エージェントが BPF 検索を行い、`10.0.64.15` が VTEP エンドポイントの `cidr` `10.0.0.0/16` に一致することを確認する
3. Cilium がパケットを VXLAN カプセル化する（外側の宛先: Gateway IP `10.0.1.100`、VNI: 2、外側 UDP の宛先ポート: 8472）
4. カプセル化されたパケットが Direct Connect／VPN を通って VPC に到達する
5. Gateway の EC2 インスタンスがポート 8472 で UDP パケットを受信する
6. Gateway が VXLAN パケットのカプセル化を解除し、内側のパケット（宛先: `10.0.64.15`）を取り出す
7. 内側のパケットが Gateway EC2 インスタンスの ENI を通って VPC に転送される
8. 標準の VPC ルーティングでパケットがクラウド Pod に届く

> Gateway の実際のプライマリ ENI では、ノードのプロビジョニング管理者が source/destination check を無効にする必要があります。上記の Auto Mode とマネージド／セルフマネージドの要件を参照してください。ルートを読み取るだけでは、この設定を確認できません。

### パターン 3: コントロールプレーンから Hybrid Node 上の webhook へ

Mutating webhook または validating webhook が Hybrid Node 上で稼働する場合、EKS コントロールプレーンから到達できる必要があります。

```text
Webhook invocation → resolved remote Pod endpoint
  → control-plane VPC network path / matching route table
  → gateway primary ENI → VXLAN → Hybrid node → webhook listener
  → verified reverse path for the response
```

設定されたリモート Pod ネットワーク、コントロールプレーンのサブネットルート、webhook Service／endpoint／TLS、セキュリティルール、戻り経路がすべて一致している必要があります。マネージドコントロールプレーン内の kube-proxy／iptables の実装を推測しないでください。Hybrid webhook は routable native Pod 設計でもサポートできます。この機能は Gateway 専用ではありません。

### パターン 4: AWS サービスから Hybrid Pod へ

| 経路 | 必要な設定 |
|---|---|
| ALB/NLB の IP ターゲット | 想定されたコントローラーを通じて対象 Pod IP を登録し、LB サブネットルート、ヘルスチェック、アプリケーションポート、送信元 ID、戻りトラフィックを確認する |
| AMP マネージドコレクター | スクレイパーが VPC／リモート Pod ルートと開放済みファイアウォールポートを通ってメトリクスエンドポイントに到達する。Hybrid アドオンのガイダンスでは、プライベートクラスターエンドポイントへのアクセスも必要 |
| Prometheus remote_write | Prometheus／ADOT コレクターがサンプルを AMP ワークスペースの取り込みエンドポイントへ送る。ワークスペース自体がインバウンドのスクレイパーになるわけではない |
| CloudWatch／トレースのエクスポート | 適切に設定されたエージェント／コレクターがサービスエンドポイントへデータを送信する。必要な IAM/API/DNS/egress 経路は、Pod へのインバウンドルーティングとは別に必要 |
| PrivateLink | コンシューマーエンドポイント → プロバイダーサービス／LB → そのサービス設計に従ったターゲット。一般的な AWS サービスがエンドポイント経由で任意の接続を開始し、Hybrid Pod に到達するわけではない |

[Hybrid アドオンガイド](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-add-ons.html)では、エンドポイントとネットワークの前提条件を満たせば、AMP マネージド収集が明示的にサポートされます。このスクレイパーとセルフマネージドの remote_write を区別してください。Gateway をインストールしただけでは、どちらも有効になりません。

#### 測定結果: Hybrid Pod 上の ALB IP ターゲット（2026-10-18）

提供された実行記録には、シミュレーション環境での観察結果が記載されています（TGW 経由の別 VPC でオンプレミスを代替、Gateway 1.0.2、AWS Load Balancer Controller chart 3.6.0、内部 ALB）。これはサポート対象の本番環境ではなく、数値も保証値ではありません。

20/20、54 s、0-of-276、1-of-191 の観察結果について、元のリクエストログやパケットキャプチャはこのドキュメントに添付されていません。これらは独立して再現可能な受け入れ試験の証拠ではなく、提供されたラボ記録の例として扱ってください。 [38 項目の native-routing テスト](12-connectivity-validation.md)は別の実験であり、これらの Gateway の結果を裏付けるものではありません。自身の Deployment では、[ネットワーク設定](02-network-configuration.md)の診断方法を使い、クラウドと Hybrid の両方のクライアントから、アプリケーションの往路と戻り経路をテストしてください。タイムスタンプ付きのクライアント結果、送信元アドレス、ターゲットのヘルス状態、ルート／Lease の変更を保存してください。

| 確認項目 | 結果 |
|---|---|
| ターゲット登録 | LBC が Hybrid Pod IP（`172.17.0.202`、`172.17.0.48`）を `ip` ターゲットとして登録。VPC 外部にあるため `AvailabilityZone` は `all`。Gateway 経路経由でヘルスチェックに成功 |
| リクエスト | VPC クライアント → 内部 ALB → VPC ルート `172.17.0.0/16`（リーダー ENI）→ VXLAN → Hybrid Pod、20/20 |
| Pod の置き換え | 負荷をかけたまま rollout restart を実行。新しい Pod IP に 54 s で収束し、276 件中 0 件失敗（preStop 15 s、deregistration delay 10 s） |
| リーダーの変更 | 負荷をかけたままリーダー Pod を削除。引き継ぎは 4 s、191 件中 1 件失敗（クライアントに retry なし） |

Pod IP が変わったときにターゲットを更新するのは Gateway ではなく、**AWS Load Balancer Controller**です。Gateway が提供するのは、VPC 外部の Pod IP への経路だけです。そのため、Pod CIDR は VPC からルーティング可能でなければなりません。インストール時、LBC 3.6.0 chart の `kind: List` オブジェクト（IngressClassParams と IngressClass）がクライアント側の OpenAPI 検証で `the server is currently unable to handle the request` エラーになりましたが、`--disable-openapi-validation` で回避できました。ヘルスチェック間隔を 5 s に下げる場合は、タイムアウトも 5 s 未満に設定してください。そうしないとターゲットグループの作成に失敗します。

### パターン 5: オンプレミスクライアントからリージョン Pod へ（逆方向）

オンプレミスクライアントがロードバランサー経由で入り、リージョン（VPC）ノード上の Pod に到達するパターンです。この方向のデフォルト経路は VPC 独自のルーティングであり、Gateway ではありません。

| 経路 | 動作 | 測定結果（2026-10-18） |
|---|---|---|
| オンプレミス → 内部 ALB → VPC CNI Pod | オンプレミスの DNS が ALB 名をプライベート IP に解決する（Route 53 Resolver のインバウンドエンドポイント）。トラフィックは DX/VPN/TGW 経由で VPC に入り、ALB が VPC CNI Pod IP に転送する。Gateway を経由しない | 20/20 |
| オンプレミス → 内部 ALB → Hybrid Pod | 同じ経路に加えて、Gateway 経由でオンプレミスに戻るヘアピン経路を通る。プライベート接続を双方向に通過する。このシミュレーションでは TGW を使用。本番の DX/VPN 経路についてはレイテンシーと転送コストを別途評価する必要がある | 20/20 |
| オンプレミス → Hybrid NodePort → VPC CNI Pod | 報告されたラボ経路では、VTEP なしでノード IP の SNAT とアンダーレイルーティングを使用。この動作は Service traffic policy、kube-proxy/Cilium dataplane、masquerading 設定に依存する。実際の送信元 IP と戻りルートを確認する。ノード IP の SNAT が適用される場合は、リージョンノードのセキュリティグループでリモートノード CIDR からのアプリケーションポートを許可する必要がある | 失敗（報告されたラボのクラスター SG では、リモートノード CIDR からの 443 のみを許可） |

[AWS Ingress ガイド](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-ingress.html)では、リージョンとオンプレミスを起点とするトラフィックには Load Balancer Controller を使用した ALB を、オンプレミスを起点とするトラフィックにはオンプレミス Ingress を推奨しています。Gateway では Cilium の `l7Proxy=false` が必須のため、同じインストールでは Cilium Ingress と Gateway API は利用できません。オンプレミスからの通信には、L4 の `LoadBalancer` Service（Cilium LB IPAM/BGP）か、NodePort を使う既存のハードウェア LB を検討してください。

#### デモ動画: ALB の ip ターゲットと逆方向の経路

[![V3 デモ動画: Hybrid Pod 上の ALB ip ターゲットとオンプレミスからの逆方向経路（音声なし、3 分 12 秒）](../.gitbook/assets/en-eks-hybrid-nodes-demo-v3-alb-reverse.jpg)](https://presentation.atomai.click/eks-hybrid-nodes-1h/media/v3-alb-reverse.mp4)

負荷をかけたまま Hybrid Pod に rollout restart を実行し、ALB の `ip` ターゲットが新しい Pod IP に切り替わる様子を示します。その後、オンプレミスホストから始まる 3 種類の経路を試します。2026年10月18日にシミュレーション環境で記録しました（TGW 経由のオンプレミスを EC2 ホストで代替しており、サポート対象の本番環境ではありません）。記録された実行では、rollout restart の 50 s 後に新しい Pod IP だけが正常な状態となり、174 件中 0 件が失敗しました。オンプレミスからの `/cloud` は 3/3、`/hybrid` は 3/3、NodePort 経路は 3 回すべて失敗しました。上の表の 54 s、276 件、4 s、1-of-191 の数値は、同日 02:11 UTC の先行測定からのものです。全行程については[1 時間のセッション資料](https://presentation.atomai.click/eks-hybrid-nodes-1h/index.html)を参照してください。

### パターン 6: 比較 --- Gateway の使用時と未使用時

Native/BGP/静的ルーティングとこの Gateway は、それぞれ異なる管理主体のデータパスです。Gateway はアクティブ／スタンバイの VXLAN ホップと集約ルートの自動化を追加しますが、アンダーレイ、CIDR、ファイアウォール、IAM、アプリケーションに関する責任は残ります。以下の比較と移行のセクションでは、それぞれの境界を説明します。どちらの方式も webhook／LB の可用性を自動的に保証するものではありません。

---

## 高可用性とフェイルオーバー

### Deployment アーキテクチャ

本番環境で推奨される構成では、2 つの Gateway レプリカを Availability Zone 間に分散します。

![リーダーは AWS ルートと VTEP エンドポイントを管理し、スタンバイはすでにローカルトンネル状態を調整しています。AZ の配置は確認が必要です。](../.gitbook/assets/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-5.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-5.html)

### フェイルオーバーの順序

リーダー Gateway Pod が利用できなくなると（ノード障害、Pod クラッシュ、ネットワーク分断）、次の順序でフェイルオーバーが発生します。

![リーダー交代後、集約 AWS ルートが先に更新され、その後で VTEP エンドポイントが更新されます。選出設定は固定の復旧時間を保証しません。](../.gitbook/assets/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-6.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-10-hybrid-nodes-gateway-6.html)

### フェイルオーバーのタイムライン

**過去の例示であり、測定に基づく証拠ではありません:** 以下の元の表には、再現可能なテストの記録がありません。SLO ではなく、参考情報として数値を扱ってください。現在の AWS ガイダンスでは約 3～5 秒と推定されていますが、タグ付きプロジェクト README には別の推定値が記載されています。実際のルート/API/Cilium/アプリケーションの収束時間をテストしてください。リーダーのセットアップでは、VTEP オブジェクトより**先に** VPC ルートを更新し、並行して更新するわけではありません。どちらの所要時間も、ノード、AZ、コントロールプレーンの障害時に復旧を保証するものではありません。

| フェーズ | 所要時間 | 説明 |
|-------|----------|-------------|
| **検出** | 0-3s | 現在のリーダーが Lease の更新に失敗し、`leaseDuration` 経過後に Lease が期限切れになる |
| **選出** | 0-1s | 次の `retryPeriod` のタイミングでスタンバイが Lease を取得する |
| **ルート更新** | 1-3s | 新しいリーダーが `ec2:ReplaceRoute` を呼び出して VPC ルートを更新する |
| **VTEP 更新** | 1-5s | 新しいリーダーが `CiliumVTEPConfig` を更新し、Cilium エージェントが BPF map を再読み込みする |
| **合計** | **約 5-10s** | エンドツーエンドのフェイルオーバー時間 |

フェイルオーバー中は、次の状態になります。

- **VPC から Hybrid へのトラフィック**: VPC ルートが更新されるまでドロップします（パケットが障害を起こした Gateway の ENI に送られるため）
- **Hybrid から VPC へのトラフィック**: CiliumVTEPConfig が更新されるまでドロップします（Cilium が古い Gateway IP に送るため）
- **Hybrid 内およびノード／コントロールプレーン経路**: Gateway を通らない経路は、それぞれのアンダーレイ、CNI、DNS、依存先が正常な場合に限り継続できます。共有 AZ／ネットワークの障害は、これらにも影響を与える可能性があります。

#### デモ動画: Gateway リーダーのフェイルオーバー

[![V1 デモ動画: Gateway リーダーのフェイルオーバー（音声なし、2 分 58 秒）](../.gitbook/assets/en-eks-hybrid-nodes-demo-v1-gateway-failover.jpg)](https://presentation.atomai.click/eks-hybrid-nodes-1h/media/v1-gateway-failover.mp4)

リーダー Gateway Pod を削除し、Lease の引き継ぎ、VPC ルートの ENI 切り替え、1 秒間隔のプローブ結果を示す音声なし動画です。2026年10月18日にシミュレーション環境で記録した実際のターミナル画面です（TGW 経由のオンプレミスを EC2 ホストで代替しており、サポート対象の本番環境ではありません）。記録された実行では Lease の引き継ぎに 5 s かかり、60 件のプローブのうち 2 件が失敗しました。最後に示す 3 回の先行実行（2026年10月15日）は、引き継ぎ時間が 3 s、5 s、5 s、プローブの失敗数がそれぞれ 60 件中 1 件、60 件中 1 件、45 件中 2 件でした。AWS ドキュメントの約 3～5 s という推定値と同様、これらも保証値ではありません。全行程については[1 時間のセッション資料](https://presentation.atomai.click/eks-hybrid-nodes-1h/index.html)を参照してください。

### 単一 Gateway の障害と複数データセンター

Gateway (1.0.2) はクラスターごとに 1 セットをデプロイし、アクティブなリーダーは 1 つです。リーダーは `podCIDRs`（CSV）内の**すべての CIDR**について、設定済みの各ルートテーブルにルートを作成します。トンネルエントリは Hybrid `CiliumNode` ごとに管理されます。各 CIDR がクラスターの `remotePodNetworks` と Gateway の `podCIDRs` の両方に記載されていれば、異なる Pod CIDR を持つデータセンター（例: DC A `10.85.0.0/16`、DC B `10.86.0.0/16`）も、1 つの Gateway で処理できます。範囲が連続している必要はありません。

| 項目 | 詳細 |
|---|---|
| CIDR 数 | 最大 15 個のリモート Pod ネットワーク CIDR（EKS の制限）。CIDR ごとにルートテーブルあたり 1 つのルートが増えるため、ルートテーブルあたりのルートクォータ（デフォルト 50）も確認してください |
| スループット | すべてのデータセンターからの VPC↔Hybrid Pod トラフィックが、1 つのリーダーを通ります。アクティブ／スタンバイはスケールアウトではありません。インスタンスとネットワーク性能を適切に選定してください |
| ファイアウォール | すべてのデータセンターの Hybrid Nodes が、リーダーとスタンバイの両方のノード IP 上で UDP 8472 に到達できること |
| データセンターごとの分離 | 1 つのクラスター内でデータセンターごとに別の Gateway を実行する方法は文書化されていません。1.0.2 では Lease（`hybrid-gateway-leader`）と CiliumVTEPConfig（`hybrid-gateway`）の名前が固定されているため、複数リリースは競合する可能性が高いです（未検証） |

Gateway Pod が 1 つだけの場合にそれが停止するか、両方のレプリカが停止すると、すべてのデータセンターの VPC と Hybrid Pod CIDR の間の Pod トラフィックが同時に停止します。リーダーが 1 つ正常に稼働していれば転送はできますが、スタンバイがなければ Gateway の冗長性はありません。実行時処理は `DeleteRoute` を呼び出さないため、オペレーターまたは復旧したリーダーが変更するまで、VPC ルートは障害を起こした ENI を指したままです。

| 途絶する経路 | 維持される経路（独自のネットワークと DNS が正常な場合） |
|---|---|
| VPC Pod ↔ Hybrid Pod（双方向）、Hybrid Pod 上の webhook、Hybrid Pod 上の ALB/NLB ターゲット、AMP スクレイパー → Hybrid エンドポイント | コントロールプレーン ↔ kubelet（ノード CIDR 経路）、単一データセンター内の Hybrid-to-Hybrid、オンプレミス経由でルーティングされるデータセンター間の Hybrid トラフィック、ノード IP 経路（NodePort、hostNetwork） |

したがって、異なる AZ にある対象ノード上で 2 つのレプリカを実行することが実質的に必須です。同じ Service に VPC 内の Pod も存在する場合、ターゲットグループにはクラウドターゲットも含まれるため、ヘルスチェックで Hybrid ターゲットが除外された後もロードバランサーはクラウドターゲット経由で応答を続けられる可能性があります（この組み合わせは測定されていません）。

### マルチ AZ Deployment の推奨事項

chart 1.0.2 は異なるホストへの配置を必須としますが、異なる AZ は優先するだけです。AZ 間で対象ノードを選定／プロビジョニングし、実際の配置を確認してください。偽の topology label を設定しないでください。以前の例にある `affinity` と `topologySpreadConstraints` の values は、この chart では接続されていません。AZ の制約を厳格にする必要がある場合は、レビュー済みの Deployment overlay を維持し、AZ やキャパシティが利用できない場合に Pod が Pending になることを考慮してください。

### Pod Disruption Budget

この任意の PDB は、eviction API 経由の自発的な退避を制限します。直接の Pod 削除、Deployment のロールアウト、非自発的な障害を防ぐものではなく、ID によってアクティブなリーダーを維持するものでもありません。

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

両方の Gateway Pod、対象となるクラウドノード、Lease、ルートのターゲット、VTEP の状態を確認してください。Gateway の停止と、アンダーレイ/API/Cilium 全体の停止を区別してください。ノード IP とコントロールプレーン間の既存接続は別経路です。すべてのワークロードで DNS やクラウド依存サービスが利用できると仮定しないでください。

```bash
: "${KUBE_CONTEXT:?Set the reviewed Kubernetes context}"
kubectl --context "$KUBE_CONTEXT" -n eks-hybrid-nodes-gateway get pods -o wide
kubectl --context "$KUBE_CONTEXT" get nodes -l hybrid-gateway-node=true -o wide
kubectl --context "$KUBE_CONTEXT" -n eks-hybrid-nodes-gateway   get lease hybrid-gateway-leader -o yaml
kubectl --context "$KUBE_CONTEXT" get ciliumvtepconfig hybrid-gateway -o yaml
```

ラベル付けする前に、置き換え用ノードが IAM、プライマリ ENI の転送、ネットワーク、chart の配置要件を満たしている必要があります。リーダーが復旧したら、VPC ルートの ENI と双方向のアプリケーションプローブを再確認してください。readiness／leader メトリクスだけでは受け入れ条件になりません。破壊を伴うフェイルオーバー試験は、承認された時間帯に、Pod／ノード ID、トラフィックプローブ、復旧担当者を確認してから実施してください。holderIdentity から推測して Pod の削除対象を決めないでください。

---

## 運用

### モニタリング

#### 監視する主要メトリクス

バージョン 1.0.2 はポート **10080** で `/metrics`、8088 で `/healthz` と `/readyz` を公開します。[タグ付けされたメトリクス定義](https://github.com/aws/eks-hybrid-nodes-gateway/blob/v1.0.2/internal/metrics/metrics.go)と[コレクター](https://github.com/aws/eks-hybrid-nodes-gateway/blob/v1.0.2/internal/metrics/collector.go)では、次の名前と型が定義されています。

| メトリクス | 型 | 解釈 |
|---|---|---|
| `hybrid_gateway_leader_is_active` | Gauge | このレプリカがリーダーである状態。ルート設定が成功した証明ではありません |
| `hybrid_gateway_hybrid_nodes_configured` | Gauge | このレプリカがローカルで設定したノード数 |
| `hybrid_gateway_vxlan_tx_bytes_total`, `hybrid_gateway_vxlan_rx_bytes_total` | Counter | カーネルインターフェイスのバイトカウンター。rate を使用し、リセットを考慮してください |
| `hybrid_gateway_vxlan_tx_packets_total`, `hybrid_gateway_vxlan_rx_packets_total` | Counter | パケットカウンター。アプリケーションの成功を示すものではありません |
| `hybrid_gateway_vxlan_interface_up` | Gauge | インターフェイスの状態。エンドツーエンドの到達性を示すものではありません |
| `hybrid_gateway_vxlan_fdb_entries`, `hybrid_gateway_vxlan_route_count` | Gauge | ローカルで観測されたテーブルのエントリ数 |
| `hybrid_gateway_aws_route_table_update_total`, `hybrid_gateway_aws_route_table_update_errors_total` | Counter | ルート操作の成功／エラーイベント |
| `hybrid_gateway_aws_route_table_update_duration_seconds`, `hybrid_gateway_leader_setup_duration_seconds` | Histogram | 所要時間の観測値。イベントがなければ有用なレイテンシー推定はできません |

文章の表では gauge と記載されている場合でも、コードではネットワークの `_total` メトリクスを counter として出力します。`LeaderIsActive` はルート／VTEP のセットアップが完了する前に設定され、readiness はアプリケーションのプローブではありません。リーダーが長時間不在または複数存在する場合は、スクレイプの健全性や API エラーと併せて調査してください。一時的なサンプル 1 つだけではスプリットブレインの証拠になりません。

#### Prometheus ServiceMonitor

chart は Service を作成しません。以下の別例では Service を作成し、ServiceMonitor を Service の**名前付きポート**に結び付けます。Prometheus Operator/CRD、namespace の選択、実際の `serviceMonitorSelector` が設定済みである必要があります。既存スタックに合うよう、例の `release` ラベルを置き換えてください。ノード／ネットワーク制御により host-network の metrics ポートへのアクセスを制限してください。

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

#### Grafana ダッシュボード用のクエリ例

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

時系列が欠損している場合は absent-target／scrape のアラートが必要です。時系列がない状態での合計が、自動的に 0 になるわけではありません。アラートの期間や期待されるノード数は、実際の Deployment に基づいて決めてください。トラフィックの減少はアプリケーションがアイドル状態であることを示す場合があり、障害とは限りません。累積エラーは古いインシデントが解決した後もゼロには戻りません。

#### CloudWatch との連携

EC2 の `NetworkIn`／`NetworkOut` はインスタンス単位のカウンターであり、VXLAN 専用の ENI メトリクスではありません。カスタム Gateway メトリクスを CloudWatch で使用するには、まず明示的な namespace、dimensions、units、累積カウンターの処理方法を設定したコレクターを構成し、その後、サンプルが公開されていることを確認してください。put-metric-alarm コマンドはメトリクスを作成せず、トラフィック障害を証明するものでもありません。アラーム設計では、エクスポーターの欠損、アイドル期間、カウンターのリセットを考慮してください。

### ロギング

非公開の場所にログを収集し、API／権限の失敗を失敗として保持してください。ラベルセレクターはリーダーだけでなく両方のレプリカを選択します。`holderIdentity` は必ずしも Pod 名ではありません。1.0.2 で役立つメッセージには `Processing CiliumNode`、`Adding hybrid node to gateway`、`Remote VTEP added`、`Reconciling CiliumVTEPConfig` があります。実行時処理では行われない AWS DeleteRoute 操作について、想定上の文言に頼らず、実際の構造化ログを使用してください。

#### デバッグログを有効にする

chart 1.0.2 は `logLevel=debug` を接続していないため、この Helm value ではデバッグを有効化できません。選択したバイナリがサポートするログフラグを調べ、必要な Deployment overlay を明示的に管理してください。ログの詳細度を上げる場合、認証情報やワークロードのペイロードを露出させないようにしてください。

### トラブルシューティング

#### 問題: Pod が Gateway 経由で通信できない

この収集スクリプトは API／ログのクエリが失敗すると停止します。認証／転送エラーをリソースの不在として扱いません。共有する前に、非公開の成果物を確認し、機密情報をマスキングしてください。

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

実際のリーダーの Pod ノード／IP、VTEP IP/MAC、プライマリ ENI のルート、CiliumNode の CIDR を比較してください。戻り経路全体と、VTEP=true/L7=false の設定を確認してください。map が見つからないという理由だけで Cilium をむやみに再起動せず、まずバージョン、設定、調整エラーを確認してください。

#### 問題: セキュリティグループの設定ミス

UDP には接続ハンドシェイクがありません。`nc -uz` が成功を報告しても、VXLAN トラフィックが到着し、カプセル化が解除されたことは証明されません。許可された範囲内で、セキュリティグループ、ステートレスな NACL、オンプレミスのファイアウォール、アンダーレイの双方向通信を、範囲を限定したキャプチャ／カウンターで確認してください。物理インターフェイスのキャプチャフィルターでは外側の UDP 8472 が見えます。`hybrid_vxlan0` 上のキャプチャでは内側のトラフィックが見えるため、このインターフェイスで外側の UDP 8472 をフィルタリングすると、診断対象のトラフィックを見逃す可能性があります。

#### 問題: VPC ルートが見つからない

設定済みのテーブル ID、正確な Pod プレフィックス、Gateway のプライマリ ENI、ワークロードの IAM identity を確認してください。オペレーターの `sts get-caller-identity` を実行しても、Gateway SDK がどのロールを使用しているかは証明されません。DryRun テストでは `DryRunOperation` と `UnauthorizedOperation` の結果がそれぞれ異なります。想定した principal とパラメータを使用してください。これはルート変更の成功を意味するものではありません。想定上のノード属性ではなく、実際のプライマリ ENI で source/destination check を確認してください。

#### 問題: リーダー交代が頻繁に発生する

指定された Lease、API のレイテンシー／到達性、Gateway ノードのヘルス状態、リソースの負荷を確認してください。リーダーを失ったことは、別のレプリカがすでにルートのセットアップを完了したことを意味しません。readiness handler が確認するのはローカルの boolean 値です。認証なしで API サーバーに wget して失敗しても、TLS／認証が原因の可能性があり、ネットワーク障害の証拠にはなりません。

#### 問題: MTU の問題

iproute2/iputils が実際に含まれている診断用イメージ／環境を使用してください。BusyBox ping が iputils の `-M do` オプションを常にサポートするとは限りません。パケット数とタイムアウトを制限し、両端のエンドポイントを意図的に選択してください。IPv4 ICMP のペイロードにも、カプセル化の前に IP/ICMP ヘッダーの 28 バイトが必要です。ICMP 応答がブロックされても、MTU を確定的に測定することはできません。EC2 NIC の MTU から 50 を引くだけではなく、VPN/DX のカプセル化を含むエンドツーエンドの最小アンダーレイ MTU が重要です。

#### トラブルシューティングの判断手順

1. コントロールプレーンの両方のオブジェクトと、実際のクラウド／Hybrid Node の ID を確認し、API エラーを保持する。
2. 集約ルートの所有権／ターゲットと、ノードごとのローカル FDB/neighbor/ルートを個別に確認する。
3. 外側の UDP 到達性と、プライマリ ENI の source/destination check を確認する。
4. AWS Cilium のバージョン、VTEP/L7 設定、現在の VTEP エンドポイントを確認する。
5. Pod IP と ClusterIP を個別にテストし、その後、実際の webhook/LB 経路をテストする。
6. 範囲を限定した診断で MTU、パケット損失、アプリケーションのリスナー／TLS、戻りルーティングを調査する。

### スケーリング

#### Hybrid Nodes の追加

各 Gateway レプリカは、ラベル付き CiliumNode オブジェクトをローカルトンネルエントリに調整します。リーダーはリーダーになったときに、設定済みの集約 Pod CIDR ルートを管理します。新しいノードごとに AWS ルートを追加するわけではありません。新しいノードのアドレス／CIDR と、両レプリカのローカル件数を確認してください。ノード数だけではスループットは決まりません。追加レプリカが提供するのはスタンバイのキャパシティであり、アクティブ／アクティブの負荷分散ではありません。

#### Gateway インスタンスのサイズ選定

ピーク時のバイトレート、パケット毎秒、同時接続／トンネル数、CPU、メモリ、障害時の余裕を考慮して選定してください。Gateway が管理するトラフィックを転送するのは、一度に 1 レプリカだけです。

**過去のサイズ選定例:** 次の表は元の推定値を保持したものです。ノード数のテスト済み上限や検証済みスループットではありません。最新の EC2 仕様を確認してください。特に、c6in.2xlarge の 50 Gbps という記載は、持続可能な仕様として検証されていません。

| インスタンスタイプ | vCPU | メモリ | ネットワーク帯域幅 | 推奨用途 |
|---------------|------|--------|-------------------|-----------------|
| c6i.large | 2 | 4 GiB | 最大 12.5 Gbps | 開発／テスト、Hybrid Node 10 台未満 |
| c6i.xlarge | 4 | 8 GiB | 最大 12.5 Gbps | 小規模本番環境、10～50 台 |
| c6i.2xlarge | 8 | 16 GiB | 最大 12.5 Gbps | 中規模本番環境、50～100 台 |
| c6i.4xlarge | 16 | 32 GiB | 最大 12.5 Gbps | 大規模本番環境、100 台以上 |
| c6in.2xlarge | 8 | 16 GiB | 最大 50 Gbps | 高スループットのワークロード |
| c6in.4xlarge | 16 | 32 GiB | 最大 50 Gbps | 非常に高いスループット |

> この表はキャパシティを保証するものではありません。VXLAN 処理は CPU とメモリを消費し、EC2 のバースト／ベースライン帯域幅、PPS、トラフィック経路の制限も適用されます。公称ネットワーク最大値だけで選択せず、実際のインスタンス／パケット構成を検証してください。

#### Gateway キャパシティプランニング

以下の元の計算は、**測定されていない計画例**として残しています。800 Mbps の計算では、十進法の KB/MB を使用し、1 リクエストあたり往復でそれぞれ 10 KB と仮定しています。10 KB にリクエストとレスポンスの両方が含まれている場合、2 倍すると二重計上になります。パケットサイズ、ヘッダー、ピーク同時実行数、リトライは別途考慮する必要があります。記載されたインスタンスに十分な持続的余裕があることを示すものではありません。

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

実際に公開されているリリースと、その chart／アプリケーションの仕様を確認してください。この監査で検証したのは 1.0.2 です。以前の 1.1.0 コマンドは未検証の例であり、実行したアップグレードではありません。所有する values／マニフェストとルートのインベントリを非公開でバックアップし、Helm の履歴を確認したうえで、revision 1 が適切だと仮定せず、正確なロールバック先を選んでください。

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

Deployment の rolling update はリーダー状態を考慮せず、スタンバイから先に置き換わる保証はありません。chart 1.0.2 はカスタム `strategy` value を接続していません。host anti-affinity／キャパシティ、Lease の変更、ルート／VTEP の収束によってトラフィックが中断する可能性があります。過去の 5～10 s や 40～55 s の例は、アップグレードの SLO ではありません。Helm rollback でも互換性のある CRD／設定と、アプリケーション／ルートの検証が必要です。外部 AWS ルートがすべて自動的に復元されるわけではありません。

### クリーンアップ

**Helm uninstall を実行しても AWS ルートは残ります。** インストール前と削除前に、テーブル、CIDR、以前のターゲット、現在の Gateway ENI を記録してください。まず Gateway に依存するトラフィックを移行／ドレインします。コントローラーが管理する VTEP オブジェクトを変更する前にコントローラーを停止し、オブジェクトが再作成されないようにしてください。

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

Gateway Pod の停止後、移行計画で必要とされる場合は以前のルートターゲットを復元してください。テーブル／CIDR／現在のターゲット／所有権が廃止計画に一致する場合にのみルートを削除します。設定された CIDR のルートをすべて無条件に削除しないでください。別の所有者がターゲットを変更している可能性があります。承認済みの変更を行うたびに AWS の状態を再取得し、アクセス／転送エラーとリソース不在を区別してください。

コントローラーが管理する `ciliumvtepconfig/hybrid-gateway` は、使用中の consumer／controller が残っていないことを確認してから削除してください。このリリースの Pod Identity 関連付け／ロール、metrics リソース、専用キャパシティは、記録されたインフラストラクチャの管理者を通じて削除します。Helm release がアンインストールされたからといって、課金対象リソースがすべて削除済みとは限りません。namespace やノードラベルを削除するのは、それだけが所有対象であり、無関係なワークロードが残っていない場合に限ります。変更後のアプリケーション経路、ルート、関連付け、キャパシティを確認してください。

---

## 比較: Gateway の使用時と未使用時

### 機能の比較

| 考慮事項 | この Gateway を使わない routable Pod | Hybrid Nodes Gateway |
|---|---|---|
| ルーティング | BGP/静的ルーティング、または別の管理主体による自動化経路 | 集約 VPC ルートと Cilium VTEP／ローカルトンネルの調整 |
| セットアップ | アンダーレイ／ルーター／CNI／アドレス計画 | 同じアンダーレイ計画に加え、対象 Gateway ノード、IAM、AWS Cilium VTEP/L7 プロファイル、ルートの所有権 |
| Webhook と ALB/NLB IP ターゲット | 有効なルート、リモート Pod ネットワーク、戻り経路、セキュリティルールがあれば使用可能 | 同じアプリケーション／コントロールプレーンの前提条件も必要。Helm をインストールするだけでは確立されない |
| CNI | サポートされる routable-Pod 設計を選択 | L7 proxy を無効にした AWS メンテナンス版 Cilium VTEP 連携が必要 |
| キャパシティ | 実際のルーター／リンク／CNI／ホストの制限 | アクティブな Gateway 1 台のキャパシティと、基盤となるすべてのリンク／経路の制限 |
| HA | 管理対象のネットワーク／収束設計 | アクティブ／スタンバイ Lease とルート／VTEP の収束。一時的な中断の可能性あり |
| コスト | クラスター／Hybrid Nodes、接続、インフラストラクチャ、運用 | これらに加え、Gateway EC2／ストレージ、Gateway ノードが Auto Mode を使う場合の Auto Mode 料金、増加する可能性がある AZ 間トラフィック |
| 削除 | 管理対象のルート／リソースを調整 | Helm は外部 AWS ルート、IAM 関連付け、専用キャパシティを削除しない |

### Gateway を使う場面

AWS Cilium/VTEP プロファイルとアクティブ／スタンバイのホップがワークロードに適合し、Pod ルートの所有権を簡素化できる場合に使用してください。プライベートノードの到達性、MTU、CIDR、セキュリティルール、障害復旧に関するネットワークチームの責任がなくなるわけではありません。既存の native routing、互換性のない CNI/L7 要件、異なるキャパシティ／障害ドメインの要件がある場合は、別の設計が適する可能性があります。どちらの選択肢にも、レイテンシー、可用性、コスト面で普遍的な優位性はありません。

### パフォーマンス特性

**以下の元の推定値は未測定の例示であり、現在のベンチマーク結果ではありません。** Native routing にも処理／キューイングの遅延があり、VXLAN のコストはパケットサイズ、CPU、リンクの制限、オフロード動作に依存します。ジャンボフレームを使っていても、ホップの追加が影響する場合があります。

| メトリクス | Native/BGP の元の例示 | VXLAN の元の例示 |
|---|---|---|
| レイテンシーのオーバーヘッド | 約 0 ms | 約 0.1～0.5 ms |
| スループット | DX/VPN の全帯域幅 | min(Gateway インスタンス BW、DX/VPN BW) |
| パケットのオーバーヘッド | このオーバーレイでは 0 bytes | IPv4 VXLAN で約 50 bytes |
| ジッター | DX/VPN に依存 | DX/VPN に加えて VXLAN 処理の影響 |
| PPS | ネットワークによって制限 | Gateway の CPU が制限要因となる可能性 |

スループットの式では、バースト／ベースライン、PPS、CPU、アプリケーションの制約が省略されています。保証値として扱わないでください。以前のフェイルオーバー時間 5～10 s や「複雑さが低い／単一インストール」という主張にも、上記の運用上の条件が当てはまります。

### 手動ルーティングから Gateway への移行

1. テーブル／CIDR／現在のターゲットの所有権と、既存の BGP／静的／NAT／CNI の状態を非公開で記録します。ロールバックを計画し、アンダーレイ、ファイアウォール、ネットワークの重複がないことを検証します。
2. Gateway 用ノード、ワークロード IAM、レビュー済みの AWS Cilium VTEP/L7 プロファイルを準備します。CNI の変更自体がトラフィックを中断する可能性があります。
3. コントローラーのインストールは**ルートを変更する切り替え**として扱います。リーダーは同じ CIDR の既存ルートを置換できます。CreateRoute が単に失敗し、以前のターゲットがそのまま残ると想定しないでください。
4. クラウド／Hybrid の直接 IP、ClusterIP、実際の webhook/LB トラフィック、双方向の戻り経路を確認します。他のルートコントローラーが互いの変更を上書きし続けないよう調整してください。
5. 所有権が確認された古いリソースだけを廃止します。Gateway が同じテーブル／CIDR を再利用した後に、手動／BGP のルートをすべて削除しないでください。

ロールバックでは、Gateway コントローラーを停止し、記録済みの以前のターゲットと互換性のある Cilium／ネットワーク設定を復元して、トラフィックを再検証する必要があります。Helm rollback／uninstall だけでは外部ルートの変更は取り消されません。より具体的なルートは最長一致に影響する意図的なルーティング設計であり、汎用的な競合回避策ではありません。

---

## ベストプラクティス

### セキュリティ

#### 最小権限の IAM

上記の 4 つの実行時アクションと、所有対象の正確なルートテーブルポリシーを使用してください。DeleteRoute は承認済みのクリーンアップ担当者に限定します。Gateway の values、ServiceAccount、ノードラベル、Pod Identity 関連付けへのアクセスを制御してください。コンテナを `privileged: true` に設定していなくても、host-network と NET_ADMIN は特権を持つインフラストラクチャアクセスです。

#### セキュリティグループのベストプラクティス

実際の Hybrid Node のプライベート CIDR、想定アプリケーションポート、具体的な API/DNS/metrics 経路を使用してください。NACL はステートレスです。インバウンドの UDP 8472 許可ルール 1 つだけでは、双方向で機能するポリシーを定義できません。置き換えノードのアドレスと、必要なすべての戻りトラフィックを確認してください。

#### ネットワークのセグメンテーション

Gateway は host networking で動作します。hostNetwork トラフィックに対する通常の Pod NetworkPolicy の適用方法は実装に依存するため、ノード／ENI／ファイアウォール制御の代わりにはなりません。実際のワークロードエンドポイントにサポート対象の L3/L4 ポリシーを適用し、NAT／カプセル化後の送信元 ID を確認してください。CIDR セレクターでは Kubernetes namespace を識別できません。Cilium の L7 ルールは、この Gateway で必要な `l7Proxy=false` プロファイルと競合します。

### パフォーマンス

#### Gateway インスタンスのサイズ選定

持続的な帯域幅／バースト許容量、PPS、パケットサイズ、CPU／メモリ、障害時の余裕を考慮してください。元の「60% を超えたらアップグレード、20% 未満ならダウンサイズ、25 Gbps 超／100 Gbps までは c6in」というルールは、未測定の経験則です。キャパシティの保証でも、現在のインスタンスファミリー仕様でもありません。AWS の現在の Gateway 運用表では、c6in.2xlarge のネットワーク帯域幅は**最大 40 Gbps**とされています。以前のサイズ選定表にある 50 Gbps は、過去の未検証の数値としてのみ残しています。

EC2 の NetworkIn/NetworkOut の Sum は期間内のバイト数です。期間で割ると bytes/s になります。これらのインスタンスメトリクスには他のトラフィックも含まれるため、VXLAN／アプリケーションのスループットだけを測定することはできません。Average/Maximum のデータポイントを持続的なビットレートの保証として扱わないでください。

#### レイテンシーのモニタリング

curl がインストール済みの、承認された既存のクライアントワークロードを用意してください。プローブの起動時にパッケージをインストールしたり、`compute-type=ec2` でクラウドノードが選択されると仮定したりしないでください。対象のサーバーが実際に待ち受けている必要があります。この範囲を限定した確認を、明示的に選んだ各場所から、直接 Pod IP と ClusterIP／実際のアプリケーションエンドポイントに対して、それぞれ別々に実行してください。`time_total` には DNS、接続／TLS、サーバー処理が含まれます。ネットワーク RTT だけの測定やオーバーヘッドのベンチマークではありません。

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

Gateway ソフトウェアに対する料金はありません。通常のクラスター／Hybrid Nodes の費用に加えて、EC2、ストレージ、Auto Mode 管理料金（Gateway ノードが Auto Mode 上で稼働する場合のみ）、AZ 間データ転送、プライベート接続、オブザーバビリティを計上してください。「同じ VPC 内」であっても、AZ 間転送が無料とは限りません。別の AZ 経由でルーティングすると、トラフィック料金が追加される場合があります。Gateway ノードが複数 AZ にあっても、アクティブなリーダーは 1 つだけです。そのため、他の AZ にある Pod、ALB、スクレイパーからの Hybrid トラフィックもリーダーの AZ へ流れます（[AWS の運用ガイド](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-gateway-operations.html)）。大量のトラフィックについては、Cilium BGP または静的ルートを使う別の routable Pod CIDR 設計と比較してください。Gateway が所有するのは設定済みの Pod CIDR ルートと Cilium VTEP 設定です。アプリケーション、webhook、トラフィック量に基づいて経路を選択するわけではありません。native-routing の自動化と Gateway の自動化に、同じ宛先ルートを管理させないでください。組み合わせる場合は、ルーティングの所有権を明示的に分離し、往路と戻り経路を検証する必要があります。どちらの方式も、クライアント Pod と同じ AZ から通信が出ていくことを保証しません。

**過去の推定値であり、現在の見積もりや測定済みの節約額ではありません:** 以下の元の料金／割引には、検証に使える情報源がありません。参考として残しています。契約前に、実際の使用量と[ EKS 料金ページ](https://aws.amazon.com/eks/pricing/)、EC2 の料金条件、データ転送経路に基づいて、日付入りのリージョン別見積もりを作成してください。

| コンポーネント | 元の未検証の月額推定値（us-west-2） | 備考 |
|-----------|-------------------------|-------|
| 2x c6i.large（Gateway インスタンス） | 約 $124（1 台あたり $0.085/hr） | オンデマンド料金 |
| 2x c6i.large（1 年 Reserved） | 約 $78 | 前払いなしの RI |
| 2x c6i.large（1 年 Savings Plan） | 約 $81 | Compute Savings Plan |
| EBS（20 GiB gp3 x 2） | 約 $3.20 | 最小限のストレージ |
| データ転送（元の想定） | $0 | 常に適用されるわけではなく、誤った想定。AZ 間料金が発生する場合があります |
| **合計（オンデマンド）** | **約 $127/月** | Gateway インスタンス 2 台分 |

#### コスト最適化のヒント

測定結果と、スタンバイ／障害時の要件に合わせてサイズを調整してください。一定の使用量と実際の契約条件に基づいて割引を評価し、固定額の節約を仮定しないでください。明示的な中断許容度に応じてキャパシティタイプを選択してください。レプリカが 2 つあるから Spot が安全だと、あるいはすべての Gateway Deployment で中断許容度が同じだと推測しないでください。

### 既存の Hybrid Nodes 機能との連携

| 機能 | 必要な境界 |
|---|---|
| GPU ワークロード | ネットワーク到達性は、ドライバー、デバイスプラグイン、GPU ワークロードのサポートとは別 |
| 配置 | 対象ノードにラベル／taint を適用する。selector だけではキャパシティはプロビジョニングされない |
| 制限されたネットワーク | 必要なプライベート/API/レジストリ/DNS 経路を用意する。Hybrid Nodes は AWS／コントロールプレーンの依存先から完全に切り離されているわけではない |
| SSM / IAM Roles Anywhere | Hybrid Node の認証情報は、クラウド上の Gateway のワークロードロールとは別 |
| nodeadm のライフサイクル | ノードの参加と Gateway のトンネル調整は、異なる責務 |
| ネットワークポリシー | サポートされる L3/L4 の動作と host-network の例外を検証する。L7 を一律にサポートするわけではない |
| Service と webhook | ClusterIP SNAT、ルート、エンドポイントへの到達性、実際のリクエスト経路を確認する |
| DNS | ノードタイプが混在する場合は適切な DNS 設定が必要。Gateway のインストールだけでは DNS の可用性は確立されない |

各 Gateway Deployment は 1 つの EKS クラスターに属します。追加の VPC からのアクセスには、別途サポートされたルート／セキュリティ／アドレス設計が必要です。1 回の Helm release でマルチクラスターまたは Transit Gateway のルーティングが作成されると推測しないでください。設定済みの VPC プレフィックスが VTEP の照合対象を決めるものであり、インターネット向けのデフォルトルートが自動的に作成されるわけではありません。Gateway は基盤接続を作成しませんが、既存の DX/VPN 設定でも MTU、ルート、ファイアウォールの変更が必要な場合があります。

---

## 参考資料

### AWS ドキュメント

- [EKS Hybrid Nodes の概要](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-overview.html)
- [EKS Hybrid Nodes のネットワーキング](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-networking.html)
- [EKS Hybrid Nodes の CNI 設定](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html)
- [EKS Hybrid Nodes のトラブルシューティング](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-troubleshooting.html)
- [VPC ルートテーブル](https://docs.aws.amazon.com/vpc/latest/userguide/VPC_Route_Tables.html)
- [Gateway の CNI 要件](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-gateway-cni.html)

### オープンソース

- [EKS Hybrid Nodes Gateway の GitHub リポジトリ](https://github.com/aws/eks-hybrid-nodes-gateway)
- [Cilium VTEP のドキュメント](https://docs.cilium.io/en/stable/network/vtep/)
- [Linux VXLAN のドキュメント](https://www.kernel.org/doc/html/latest/networking/vxlan.html)

### 関連する内部ドキュメント

- [前提条件とシステム要件](./01-prerequisites.md)
- [ネットワーク設定](./02-network-configuration.md)
- [ノードのブートストラップ](./04-node-bootstrap.md)
- [運用とメンテナンス](./08-operations.md)
- [ベアメタル OS のセットアップ](./09-bare-metal-os-setup.md)
- [Cilium の詳細](../networking/cilium/README.md)
- [VPC CNI](../networking/01-vpc-cni.md)

---

< [前へ: ベアメタル OS のセットアップ](./09-bare-metal-os-setup.md) | [目次](./README.md) >
