# Part 13: バージョン、インストール／アップグレード、Cluster Mesh

> **レビュー基準**: Cilium 1.20.2（安定版、2026-09-16）；Cilium CLI 0.20.1；Hubble CLI 1.20.2。**[1.21 pre-release]** と記された項目は v1.21.0-pre.3 に基づいており、GA 前に変更される可能性があります。
> **最終更新日**: 2026年12月19日

この章では、前のパートで触れるにとどまっていた運用上の3つの疑問に答えます。各機能がどのCiliumバージョンで、どの成熟度で利用できるのか、安全にインストールおよびアップグレードする方法（EKS固有の詳細を含む）、そしてCluster Meshがコントロールプレーンからどのように機能するのかを説明します。リポジトリには以前、[IPAM and Network Policies](04-ipam-policy.md) 内にCluster Meshの短いセクションがあるだけでした。この章では詳しく解説します。

関連パート: [Introduction](01-introduction.md)、[Networking](03-networking.md)、[IPAM](10-ipam-deep-dive.md)、[BGP, LB and Egress](11-bgp-lb-egress-edge.md)、[mTLS, encryption and identity](12-mtls-encryption-identity.md)。

## 目次

1. リリース系列とツールのバージョン
2. バージョン別機能マトリクス（1.17～1.21 pre-release）
3. 1.20.1から1.20.2への変更点
4. 互換性と要件
5. Helmによるインストール（OCI chart、検証）
6. EKSへのインストール固有の詳細
7. アップグレードとロールバックの手順
8. Day-2設定: ドリフト検出、CiliumNodeConfig、identityの移行
9. Cluster Meshのアーキテクチャ
10. Cluster Meshの設定
11. Global Service、affinity、EndpointSlice同期
12. MCS-API（Multi-Cluster Services）
13. クラスター間ポリシー
14. EKS上のCluster Mesh
15. ラボ
16. バージョン差分、トラブルシューティング、検証上の制約、参照先

---

## 1. リリース系列とツールのバージョン

Ciliumには、混同しやすい、バージョンが個別に付与された3種類の成果物があります。

| 成果物 | 今回のレビュー時点での最新 | 備考 |
|---|---|---|
| Cilium（agent、operator、Helm chart） | 1.20.2（2026-09-16） | v1.20.2ツリーの `install/kubernetes/cilium/Chart.yaml` では、Chartの `version` と `appVersion` はどちらも1.20.2 |
| Cilium CLI（`cilium`） | 0.20.1（2026-09-24） | 0.20.1の変更は依存関係／CIのみで、Ciliumの依存バージョンをv1.20.2に更新 |
| Hubble CLI（`hubble`） | 1.20.2（2026-10-07） | 直前のタグは1.19.4。Hubble CLIには1.20.0／1.20.1のタグはありません。1.20.2では、デフォルトのフィールドマスクを使ったポリシー判定イベントの `compact` 出力を修正 |
| バックポートブランチ | 1.19.8および1.18.14（どちらも2026-09-16） | 1.20.2と同じ日にリリース |
| プレリリース | 1.21.0-pre.3（2026-10-02） | `v1.21.0-pre.1` は公開されませんでした。pre.2の変更履歴ではpre.0からpre.2までを扱っています |

Cilium CLIはagentとは別のリリース系列です。特定のagentバージョンを指定する場合は、`--version` を明示してください。

今回のレビュー前後のリリース履歴:

| リリース | 日付 | 備考 |
|---|---|---|
| v1.20.0 | 2026-07-29 | 2660コミット（リリース本文による） |
| v1.20.1 | 2026-08-18 | Cluster Meshドキュメントを全面改訂し、agent再起動後のCIDRポリシー処理に関するendpointの不具合を修正 |
| v1.20.2 | 2026-09-16 | 安定版パッチ。セクション3を参照 |
| v1.21.0-pre.0 | 2026-08-03 | |
| v1.21.0-pre.2 | 2026-09-09 | |
| v1.21.0-pre.3 | 2026-10-02 | |
| v1.21.0-pre.5 | 2026-12-03 | 最新のプレリリース |
| v1.20.6 | 2026-12-17 | 最新の安定版 |

1.21.0-pre.xはプレビュー版として扱ってください。オプション名、デフォルト値、アップグレード時の注意事項はまだ変更される可能性があります。

## 2. バージョン別機能マトリクス（1.17～1.21 pre-release）

成熟度を示す語句は、引用したバージョンのリリースノートまたはソースツリー内のドキュメント（`.. include:: /beta.rst` のバナー）から引用しています。ダッシュは、その機能がまだ存在しないことを示します。

### 2.1 主な機能

| 機能 | 1.17 | 1.18 | 1.19 | 1.20 | 1.21 pre.3 |
|---|---|---|---|---|---|
| 最小カーネル | 5.4 | 5.10（RHEL 8.10では4.18） | 5.10 | 5.10 | 5.10（ネイティブビルドにはLLVM >= 21.1） |
| テスト済みKubernetes | 1.17のドキュメントを参照 | 1.33まで（Goライブラリは1.33） | 1.35のライブラリ | 1.33～1.36 | 1.34～1.37 |
| Gateway API CRD | v1.2.1 | v1.3.0 | v1.4 | v1.6.1 | v1.6.1 |
| Helm OCI chart `quay.io/cilium/charts/cilium` | なし | なし | あり | あり（推奨） | あり |
| MCS-API | beta（導入） | beta、EndpointSliceミラーリング | beta、CRDは `v1alpha1`、CRDを自動インストール | stable、`v1beta1`（`v1alpha1`も引き続きサポート） | `v1beta1`。ミラーリングされたEndpointSlice名を修正 |
| Cluster Meshポリシーのデフォルトスコープ | 全クラスター | 全クラスター。`policy-default-local-cluster` フラグを導入（デフォルトはfalse） | ローカルクラスターのみ（デフォルトはtrue） | ローカルクラスターのみ。`cluster-mesh` entity | ローカルクラスターのみ |
| `clustermesh.apiserver.tls.authMode` | `legacy`（デフォルト） | `legacy`（デフォルト） | `migration`（デフォルト） | `migration`（デフォルト） | `cluster`（新しい `cluster-strict`） |
| KVStoreMesh | 1.16以降デフォルトで有効 | `kvstoremesh.enabled` は非推奨 | デフォルトで有効 | デフォルトで有効。valueは非推奨 | 常時有効。valueは削除 |
| Double Write identity割り当て | 導入（beta） | beta | beta | beta | beta。`cilium-dbg preflight migrate-identity` は非推奨 |
| Multi-pool IPAM | beta | beta（+KVStore、IPsec、トンネル） | stable | stable。cluster-poolからmulti-poolへのインプレース移行 | Azure IPAMがmulti-poolへ移行。`CiliumPodIPPool` APIは `cilium.io/v2` + `reservedRanges` |
| ENI IPv6 IPAM | - | - | - | beta | ENIモードではIPv6 masqueradeがデフォルトで無効 |
| 相互認証（SPIFFE/SPIRE） | あり | あり | デフォルトで無効 | 非推奨 | 削除（ファイアウォール一覧からポート4250を削除） |
| ztunnel | - | - | beta | beta（内部CAまたはSPIRE） | beta（1.21ツリーの `encryption-ztunnel.rst` には引き続き `beta.rst` バナーあり） |
| Kafka対応L7ポリシー | サポート | 非推奨 | 非推奨 | 削除 | 削除 |
| Envoy Go拡張（proxylib） | サポート | 非推奨 | 非推奨 | 削除 | 削除 |
| BGPv1 `CiliumBGPPeeringPolicy` | サポート | 非推奨 | 削除 | - | - |
| ConfigMapドリフト検出（`configDriftDetection`） | - | 1.18.xのパッチリリースにバックポート | 1.19.xのパッチリリースにバックポート | 1.20.0にネイティブ実装 | 同じ |
| データパスモード | `veth`（デフォルト）、`netkit`（beta）、`netkit-l2`、`lb-only` | veth、netkit | トンネル内のBIG TCP、PLPMTUD | `bpf.datapathMode=auto`（サポート時はnetkit、それ以外はveth。デフォルトは引き続きveth） | 変更なし |

### 2.2 リリースごとの主な機能

**1.17**（2025-02、2761コミット）: QoS Pod annotation（Guaranteed／Burstable／BestEffortのegress優先度）；MCS-API導入；プロトコル別（TCP／UDP）のServiceロードバランシング；Service単位のLBアルゴリズム（maglev／random）；`loadBalancerSourceRanges` のdeny-listモード；タグによるAWS static IPおよび単一IPのmulti-poolプール；動的MTU；`CiliumCIDRGroup` によるラベル選択；ポート範囲に対するHTTPポリシー；静的Gatewayアドレスに対応したGateway API 1.2.1；動的なHubble metrics ConfigMap；Double Write identity割り当てモード（KVStoreとCRD間の移行）。

**1.18**（3298コミット）: LBコントロールプレーンを再設計；IPsec VXLAN-in-IPsec；複数のegress gateway（IPv6範囲にも対応）；ingress帯域幅のレート制限；トンネル向けIPv6アンダーレイ；Hubbleのポリシー名と `policy log` フィールド；`cluster` entityをローカルクラスターに制限可能；`k8s.apiServerURLs` によるapiserverフェイルオーバー；BGP CRD、`CiliumCIDRGroup`、`CiliumLoadBalancerIPPool` を安定版の `cilium.io/v2` に昇格；ENIモードでのAWS prefix delegation；Gateway API 1.3.0および `CiliumGatewayClassConfig`；カーネル最小バージョンを5.10に引き上げ。動作変更: ENIモードでは `enableIPv4Masquerade` のデフォルトがtrueからfalseに変更（1.18未満では後述の `upgradeCompatibility` を使うか、明示的に設定）；ENIモードではoperatorに `ec2:DescribeRouteTables` が必要；`io.cilium.k8s.policy.serviceaccount` がデフォルトのidentityラベルに加わり、アップグレード時に一時的なidentityの入れ替わりが発生。

**1.19**（2934コミット）: ポリシーのデフォルトをローカルクラスターに設定；相互認証をデフォルトで無効化；multi-pool IPAMをstableに昇格；OCI Helm chart；ztunnelをbetaに昇格；IPsecおよびWireGuardのstrict encryptionモード；Kafkaポリシーフィールドを非推奨化し、`FromRequires/ToRequires` を削除；BGPv1を削除；MCS-API CRDを自動インストール（`clustermesh.mcsapi.installCRDs`）；証明書生成を再設計し、CronJobをHelm hookではなくした（Argo CDおよび `--wait` に対応）；Gateway API 1.4；GAMMA GRPCRoute。

**1.20**（2026-07-29）: Gateway API 1.6.1（ListenerSet、BackendTLSPolicy、TCPRoute／UDPRoute、ExternalAuth、CORS）；データパスプラグイン；`bpf.datapathMode=auto`；egress gatewayのIPv6 egress IP；`cilium-dbg shell -- bgp/*` およびGoBGP 4.6.1によるBGP；ENI IPv6（beta）；cluster-poolからmulti-poolへのインプレース移行；`PreferSameZone`／`PreferSameNode` によるトラフィック分散；`service.cilium.io/weight` によるMaglevの重み付け（0はdrain）；MCS-APIをstableに昇格；`cluster-mesh` ポリシーentity；Kubernetes ClusterNetworkPolicyのadmin／baseline tier；ConfigMapドリフト検出；`cilium-cni` バイナリを77 MBから16 MBに縮小；K8s 1.36、Envoy 1.37.x。**1.20で削除**: Envoy Go拡張（proxylib）、Kafka対応L7ポリシー、`CiliumNodeConfig` `v2alpha1`、`clustermesh.enableMCSAPISupport`（`clustermesh.mcsapi.enabled` を使用）、Cluster Mesh向けのcertificate-as-values、`cilium-docker-plugin`、古い `encryption.strictMode.*` フラグ（現在は `encryption.strictMode.egress.*`）、`--node-port-algorithm`／`--node-port-mode`、`--ces-slice-mode`、`encryption.ipsec.interface`。**動作変更**: `bpf.tproxy=true` はnetkitと互換性がない；SocketLBが無効なPod（または `socketLB.hostNamespaceOnly=true` のPod）からクラスター内のNodePortへアクセスすると、クライアントPod側でロードバランシングされるようになったため、クライアントのegressポリシーとバックエンドのingressポリシーの両方で許可が必要；空の `CiliumNetworkPolicy`／`CiliumClusterwideNetworkPolicy`（`spec`／`specs` なし）はadmissionで拒否；Cluster Meshの自動生成証明書は有効期間がデフォルトで1年となり、CronJobが4か月ごとに再生成；certgenはCAの有効期間がleafの有効期間以上であることを強制（`certgen.enforceCAValidityThroughoutLeavesDuration=false` でこのチェックを無効化）。

**1.21 pre-release**（v1.21.0-pre.3）: delta xDS（`envoy.xdsMode=delta-split`）；Cilium Network Driver（DRA、SR-IOV）；Gateway APIのセッション永続化；ポリシーでのAWS managed prefix list；KVStoreMeshを常時有効化；Cluster Meshの `authMode` のデフォルトを `cluster` に変更；相互認証を削除；`encryption.nodeEncryption`（WireGuard）を非推奨化し、1.22での削除を予定；operatorフラグ `--aws-use-primary-address` を削除（`eni.nodeSpec.usePrimaryAddress` を使用）；Gateway／GAMMAインフラストラクチャメタデータの `cec.cilium.io/*` annotationが、生成される `CiliumEnvoyConfig` に伝播されなくなった；operatorが古いオブジェクトのstorage versionを自動移行；Kubernetesライブラリ1.37。pre.2のリリースノートにある「BPF masqueradingをデフォルトで有効化」はpre.3ツリーに反映されていません（「検証上の制約」を参照）。

## 3. 1.20.1から1.20.2への変更点

`gh api repos/cilium/cilium/compare/v1.20.1...v1.20.2` は204コミットを報告します（APIはファイル一覧を300件で切り詰めるため、変更ファイル数は信頼できません）。機能に関わる項目が含まれるかどうか、コミット一覧は監査していません。アップグレードのリスクが低いと決めつける前に、リリースノートを確認してください。特定の構成では重要な修正が複数あります。

| 分野 | 修正 |
|---|---|
| AWS ENI IPAM | 使用中にもかかわらず、operatorがprefix delegationで割り当てたIPを個別IPとして解放していた問題；サブネットのprefixが不足すると割り当てに失敗する問題；`ipv4NativeRoutingCIDR` がセカンダリVPC CIDRの場合にENIモードのagentが起動時にクラッシュする問題；IPv6 ENIルーティングの修正（health endpoint、ingress、IPsec）；masquerade設定の変更後にENI endpointのルーティングルールを復元；EC2 IMDSの負荷を軽減 |
| Cluster Mesh | 削除済みのリモートクラスターが接続状態のまま残るまれな競合；Cluster Meshから取り込むServiceバックエンドの検証を強化；設定変更時にclustermesh-apiserverのetcdユーザー管理で古い権限が取り消されない問題（Helm chartのユーザーには影響なし） |
| アップグレード | Cilium 1.15以前で作成されたクラスターは、`CiliumNodeConfig` `v2alpha1` CRDバージョンが削除されたためアップグレードに失敗。そうしたクラスターを1.20にアップグレードする場合は1.20.2以降を使用 |
| 無視されていたオプション | 受け付けられていたものの、何もせず無視されていた5つのオプションが動作するようになった: `vtep-sync-interval`、`enable-xt-socket-fallback`、カスタムCNI設定での `eni-delete-on-termination`、chainingモード以外でのHelm `enableIdentityMark`、`lb-retry-backoff-max`；sinkに届いていなかったHubble設定4つも修正 |
| データパス | フラグメント化UDPがWireGuardとして誤分類される問題、SNAT LBトラフィックに対するICMPエラーチェックサム、DSR復旧とPMTU ICMP送信元、`externalTrafficPolicy: Local` のL2 announcement、LocalRedirectPolicyのリグレッション、`policy-deny-response: icmp` のegress拒否メトリクスを修正 |
| ポリシー | NetworkPolicy変更直後に作成したPodで最大2分間古いリビジョンが表示されることがある問題；名前付きポートを使う並行処理でpolicy-mapがクラッシュする問題；identityが想定の2倍の期間残る問題 |
| Gateway API | 無効な `backendRef` を指定した場合、`HTTPRoute` ExternalAuthがfail closedするように修正；`bpf.tproxy` がfalse（デフォルト）の場合、Gateway APIにはiptablesおよびnetfilter TPROXYモジュールが必要であることをドキュメントに明記 |
| BGP | `defaultGateway` のpeer自動検出が誤ったルーティングテーブルを選択する問題 |

1.20.2でのイメージおよびchartの更新: certgen v0.4.9からv0.4.11；Envoy v1.37.5からv1.37.6；hubble-ui v0.13.5からv0.13.6；SPIRE 1.15.2から1.15.3。`values.yaml` の差分はイメージタグと1つのschema annotationのみで、`enable-identity-mark` ConfigMap keyは `enableIdentityMark` が設定された場合にのみ出力されるようになりました。

1.20.2のドキュメント変更: `system_requirements.rst` の必須カーネル設定一覧から2項目（`CONFIG_CRYPTO_USER_API_HASH` と `CONFIG_INET_XFRM_MODE_TUNNEL`）を削除；Cluster Meshの導入部に「Security」セクションを追加。mesh内の全クラスターは単一の信頼ドメインを形成するため、セキュリティ態勢が同等で相互に信頼できるクラスターのみを接続してください。

推奨事項: ENIユーザー、Cluster Meshをデプロイする環境、Cilium 1.15以前で作成されたクラスターでは、`--version 1.20.2` を使用してください。

## 4. 互換性と要件

### 4.1 バージョン互換性

| 項目 | 1.20.2 | 1.21.0-pre.3 |
|---|---|---|
| Kubernetes（テスト済み） | 1.33、1.34、1.35、1.36 | 1.34、1.35、1.36、1.37 |
| Linuxカーネル | >= 5.10（RHEL 8.10: 4.18） | >= 5.10 |
| clang／LLVM（ネイティブagentビルドのみ） | >= 18.1 | >= 21.1 |
| Gateway API CRD | v1.6.1が必須 | v1.6.1 |
| Helm chart `kubeVersion` | `>= 1.21.0-0`（chartの制約であり、テスト済み範囲ではない） | 同じ |
| Cilium CLI | 0.20.1 | 該当なし |
| Hubble CLI | 1.20.2 | 該当なし |

1.20.2のシステム要件に記載された、機能ごとのカーネル最小バージョン: AMD64でのmulticastは>= 5.10、AArch64では>= 6.0；IPv6 BIG TCPは>= 5.19；IPv4 BIG TCPは>= 6.3；netkitは `CONFIG_NETKIT=y` を設定した上で>= 6.8。1.19の注意事項: IPsecとkube-proxy replacement、BPF masqueradeを併用するとBPF host routingが自動的に有効になります。これにはCVE-2025-37959のカーネル修正が必要です。

Cluster Meshにはさらに制約があります。接続するすべてのクラスター間で、Ciliumのバージョン差はminor releaseで1つ以内でなければなりません（たとえば1.19.xは1.18.xおよび1.20.xと接続できますが、1.17.xとは接続できません）。

### 4.2 ポート

ノード間で、セキュリティグループの参照またはプライベートCIDRによってのみ、以下のポートを開放してください（`0.0.0.0/0` は絶対に使用しないでください）。

| ポート | 用途 |
|---|---|
| UDP 8472 | VXLANトンネル |
| UDP 6081 | Geneveトンネル |
| TCP 4240およびICMP type 8/0 | health check |
| TCP 4244 | Hubble server |
| TCP 4245 | Hubble Relay |
| UDP 51871 | WireGuard |
| ESP（IP protocol 50） | IPsec（ルールで許可しない限り、AWSのセキュリティグループはESPをブロック） |
| TCP 4250 | 相互認証（1.20のドキュメントには記載されているが、1.21のドキュメントからは削除） |
| TCP 2379 | クラスター間のclustermesh-apiserver |

### 4.3 Gateway API CRD

Cilium 1.20にはGateway API CRD v1.6.1が必要です（`Documentation/conf.py` の `gateway_api_version = 'v1.6.1'`、`go.mod` の `sigs.k8s.io/gateway-api v1.6.1`）。Helm chartはこれらをインストールしません。必須CRD: GatewayClass、Gateway、HTTPRoute、GRPCRoute、ReferenceGrant、BackendTLSPolicy、TLSRoute。任意CRD（存在しない場合、その機能は無効のままです）: TCPRoute、UDPRoute、ListenerSet。前提条件: `kubeProxyReplacement=true`、`l7Proxy=true`、および `bpf.tproxy=true`（beta）を使わない場合はiptablesとTPROXYモジュール。`kubectl apply --server-side` で適用してください。

TLSRouteの注意点: すでにTLSRouteを使用している場合は、`v1alpha2` を引き続き含むexperimental-channelのTLSRoute v1.6.1をインストールしてください。standard-channelのv1.6 TLSRouteをインストールすると、既存のTLSRouteオブジェクトが読み取れなくなります（実質的に消えたように見えます）。先にオブジェクトをバックアップしてください（`kubectl get tlsroutes -A -o yaml`）。

## 5. Helmによるインストール

Helm chartは次の2か所から利用できます。

| 場所 | 状況 |
|---|---|
| `oci://quay.io/cilium/charts/cilium` | 1.19以降、推奨としてドキュメントに記載。chartはcosign署名済みで、digestを指定して固定可能 |
| `https://helm.cilium.io/`（`helm repo add cilium`） | 従来のリポジトリ。全面的にサポート |

Chartのバージョンに `v` 接頭辞はありません（`--version 1.20.2`）。イメージタグにはあります。OCIレジストリは `helm search` をサポートしません。バージョン一覧は `crane ls quay.io/cilium/charts/cilium` で取得してください。chart署名を検証するには、次を実行します。

```bash
cosign verify \
  --certificate-identity-regexp='https://github.com/cilium/cilium/.*' \
  --certificate-oidc-issuer=https://token.actions.githubusercontent.com \
  quay.io/cilium/charts/cilium:1.20.2
```

valuesはバージョン管理下のファイルに保存し、`-f values.yaml` を指定してインストールしてください。minorアップグレードのたびにvaluesの再指定が必要になるため、`--set` フラグを大量に並べる方法に依存しないでください。

## 6. EKSへのインストール固有の詳細

### 6.1 モードの選択

| モード | Helm | データパス／IPAM | 備考 |
|---|---|---|---|
| ENI（EKSにおけるupstreamのデフォルト） | `eni.enabled=true` | ネイティブルーティング（`eni.enabled` の場合、chartは `routingMode` をnativeに設定）、AWS ENI IPAM、Kubernetes CRD datastore | PodにはVPCでルーティング可能なIPが割り当てられる。operatorにEC2 API権限が必要。Ciliumのノードでは `aws-node` を実行しないこと |
| Overlay | `eni.enabled` を省略（chartのデフォルトはトンネル／VXLAN） | VXLAN、cluster-pool IPAM | ENIの上限より多くのPodをノードに配置できる。PodからVPCへのトラフィックはノードIPにSNATされる。EKS API serverはoverlay Pod IPにルーティングできないため、webhookはhost-networkを使うか、Service／ingress経由で到達可能にすること。VPC CNIが残した `AWS-SNAT-CHAIN-0/1` および `AWS-CONNMARK-CHAIN-0/1` iptables chainをフラッシュすること |
| VPC CNIでのchaining | `cni.chainingMode=aws-cni`、`cni.exclusive=false`、`enableIPv4Masquerade=false`、`routingMode=native` | ネットワーク処理はVPC CNIが行い、Ciliumがポリシーと可視性を追加 | VPC CNI >= 1.11.2が必要。有効化後に既存Podを再起動すること。chainingの制限はupstreamに記載されています（`cni-chaining-limitations.rst`）。このモードを選ぶ前に確認してください |
| EKS Hybrid Nodes | AWSビルドのchart `oci://public.ecr.aws/eks/cilium/cilium` | VXLAN overlay、cluster-pool | 6.4を参照 |
| EKS Auto Mode | 非対応 | 該当なし | 6.5を参照 |

### 6.2 ENIモードのインストール

CiliumがENIを管理するため、Ciliumが管理するノードではVPC CNIを実行しないようにしてください。どのノードにも存在しないnode selectorを使い、`aws-node` DaemonSetにpatchを適用します（upstreamのコマンドをそのまま掲載）。

```bash
kubectl -n kube-system patch daemonset aws-node --type='strategic' \
  -p='{"spec":{"template":{"spec":{"nodeSelector":{"io.cilium/aws-node-enabled":"true"}}}}}'
```

Ciliumの準備ができるまでアプリケーションPodを待機させるため、managed node groupにtaintを設定します（upstreamの推奨）。

```yaml
# eksctl ClusterConfig fragment
managedNodeGroups:
- name: ng-1
  taints:
  - key: "node.cilium.io/agent-not-ready"
    value: "true"
    effect: "NoExecute"
```

valuesファイル（すべてのkeyは1.20.2のchartに存在します。`eni.enabled=true` によってoperator image、endpoint route、CiliumNode管理、IPv4 masqueradeのデフォルトが設定されます。また、`eni.enabled=true` なしで `ipam.mode=eni` を設定するとchartの検証に失敗します）。

```yaml
# values-eks-eni.yaml  (Cilium 1.20.2)
eni:
  enabled: true
kubeProxyReplacement: true
k8sServiceHost: <EKS-API-ENDPOINT-FQDN-without-scheme>
k8sServicePort: 443
cluster:
  name: eks-a
  id: 1   # keep below 128 in ENI mode (see the cluster.id note in the Helm reference)
```

```bash
helm install cilium oci://quay.io/cilium/charts/cilium --version 1.20.2 \
  -n kube-system -f values-eks-eni.yaml
```

注意事項:

- kube-proxy replacementを使う場合、kube-proxyを削除する前に `k8sServiceHost` と `k8sServicePort` を設定する必要があります。設定しないとagentがAPI serverに到達できません。
- operatorにはEC2権限が必要です（upstreamの `ec2privileges` セクションを参照）。また、1.18以降は `ec2:DescribeRouteTables` も必要です。
- 1.18では、ENIモードの `enableIPv4Masquerade` のデフォルトがfalseに変更されました。masqueradeに依存する1.18より前のENIクラスターをアップグレードする場合は、明示的に設定するか `upgradeCompatibility` を使用してください。
- ENI IPv6は1.20でbetaです（`eni.rst`）。upstreamのページの1つ（`requirements-eks.rst`）には、ENIはIPv4のみと記載されています。リリースノートおよび `eni.rst` に従ってください。
- ENIでは1.20.2を使用してください。prefix delegationからの解放、サブネットのprefix不足時の割り当て、セカンダリVPC CIDRでネイティブルーティングを行う際のクラッシュが修正されています。
- Pod IPは `default` poolから割り当てられます。ENIモードでは `CiliumPodIPPool` と `ipam.cilium.io/ip-pool` annotationは使用されません（`eni.rst`）。[IPAM](10-ipam-deep-dive.md) を参照してください。

### 6.3 AMI

1.20.2のシステム要件では、Amazon Linux 2とBottlerocket（「すべて」のバージョン）、Ubuntu >= 20.04、RHEL >= 8.6、Talos >= 1.5.0、Flatcar（ENIではDHCPに関する注意点あり）がサポート対象として記載されています。Amazon Linux 2023は名前を挙げて記載されていません。カーネルは最小要件の5.10より新しいものの、これは推論であり、upstreamの明示的な記述ではありません。AWSのHybrid Nodesドキュメントには、Ubuntu 20.04とRHEL 8はCilium 1.18.3のカーネル要件を満たさないと記載されています。

### 6.4 EKS Hybrid Nodes

AWSは、公開ECRリポジトリ `oci://public.ecr.aws/eks/cilium/cilium` にあるAWS管理ビルドを通じてのみ、hybrid node上でのCiliumをサポートしています（AWSのドキュメントには `1.17.9-0` や `1.18.3-0` などのバージョンが掲載されています。これより新しいAWSビルドの一覧は今回のレビューでは検証していません）。VPC CNIはhybrid nodeと互換性がありません。AWSのデフォルト構成はcluster-pool IPAMを使うVXLAN overlayです。pool CIDRはEKSのremote Pod networkと一致し、node、VPC、Service CIDRと重複してはならず、デプロイ後に変更してはなりません。`eks.amazonaws.com/compute-type In hybrid` affinityを使ってagentとoperatorをhybrid nodeに固定し、BGP Control Planeを使ってPod CIDRをルーティング可能にしてください。AWSのサポート表では、Cilium IngressとCilium Gatewayはhybrid nodeでサポートされています（デフォルト構成。[CNI](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html) および[Ingress](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-ingress.html) のAWSページを参照）。`envoy.enabled: false` はAWSのベースライン設定例のvaluesにのみ記載されています。Cilium Ingress／GatewayとL7 network policyにはEnvoyが必要なので、それらを使用する場合はAWSのingressページに従って有効にしてください。この構成ではAWSクラウド上のノードでCiliumはサポートされません。

### 6.5 EKS Auto Mode

EKS Auto ModeはCiliumでは動作しません。AWSのドキュメントでは、Auto Modeは代替CNIプラグインやnetwork policyプラグインをサポートしないと説明されています（EKSユーザーガイドの「alternate CNI plugins」および「auto networking」ページ）。upstreamのCiliumドキュメントにもAuto Modeのページはありません。Ciliumを使用するには、標準のmanaged node groupまたはself-managed nodeを使用してください。

### 6.6 このリポジトリでの公開ルール

この章でパブリックなlistenerが必要になることはありません。VPC外部のクライアントがアプリケーションにアクセスする必要がある場合は、VPC origin経由で内部ALB／NLBに接続するCloudFrontを使用してください。clustermesh-apiserver Serviceも内部向けでなければなりません（セクション14）。

## 7. アップグレードとロールバックの手順

### 7.1 ルール

1. 検証されているのは、連続するminor間でのアップグレードとロールバックのみです（1.19から1.20、および逆方向）。minorを飛ばさないでください。
2. まず現在のminorの最新patchに移行してください。これにより、すべての修正を含むロールバック先が確保されます。
3. すべてのコンポーネント（agent、operator、Hubble Relay、clustermesh-apiserver）を同じバージョンにアップグレードしてください。agentだけをアップグレードしてはいけません。
4. L3／L4トラフィックへの影響はほとんどないか、まったくありません。ユーザー空間プロキシ（L7ポリシー、Ingress、Gateway API、Envoy）経由の接続は中断され、クライアントは再接続が必要です。新しいポリシールールは、そのノードのagentが復帰するまで適用されません。
5. minorバージョン間のアップグレードで `helm upgrade --reuse-values` を使用してはいけません。新しいchartのデフォルト値が無視され、壊れたmanifestが生成される可能性があります。chartバージョンが変わらない場合（この章の後半にあるCluster Mesh設定のアップグレードなど）に限り、`--reuse-values` を使用できます。
6. 最初にインストールしたminorを `upgradeCompatibility` に設定してください（アップグレード元のminorではありません）。これにより、render後のConfigMapで古いデフォルト値が固定されます。たとえば、1.18より前のENI masqueradeのデフォルト値が復元されます。
7. 1.15以前で作成されたクラスターは、1.20.0／1.20.1ではなく1.20.2以降にアップグレードしてください。

### 7.2 手順

```bash
# 0. Save and review current values for renamed/removed keys
helm get values cilium -n kube-system -o yaml > old-values.yaml

# 1. Pre-flight: pre-pulls the new image on every node and validates existing CNPs
helm install cilium-preflight oci://quay.io/cilium/charts/cilium --version 1.20.2 \
  -n kube-system \
  --set preflight.enabled=true --set agent=false --set operator.enabled=false
#   (add k8sServiceHost/k8sServicePort when kube-proxy replacement is on)
kubectl -n kube-system get ds cilium-pre-flight-check   # READY must equal the node count
kubectl -n kube-system get deploy cilium-pre-flight-check   # must be 1/1
kubectl -n kube-system logs deployment/cilium-pre-flight-check -c cnp-validator --previous
helm delete cilium-preflight -n kube-system

# 2. Upgrade (NO --reuse-values); 1.19 is the minor you installed originally in this example
helm upgrade cilium oci://quay.io/cilium/charts/cilium --version 1.20.2 \
  -n kube-system -f old-values.yaml --set upgradeCompatibility=1.19

# 3. Watch
kubectl -n kube-system rollout status ds/cilium
kubectl -n kube-system rollout status deploy/cilium-operator
cilium status --wait
```

事前確認用Deploymentが `READY 0/1` のままの場合、既存のCiliumNetworkPolicyの少なくとも1つが新バージョンでの検証に失敗しています。アップグレード前にポリシーを修正してください。

### 7.3 ロールバック

```bash
helm history cilium -n kube-system
helm rollback cilium <REVISION> -n kube-system
# or, for the DaemonSet only:
kubectl -n kube-system rollout undo daemonset/cilium
```

新しいminorの機能（新しいCRやConfigMapのオプトイン）をすでに使用している場合は、ロールバックする前にそのバージョンのアップグレード時の注意事項を確認してください。ロールバックでは古いmanifestは復元されますが、新バージョンが作成したオブジェクトは復元されません。

### 7.4 CRDの扱い

| CRDファミリー | インストール／更新するもの | 対応 |
|---|---|---|
| Cilium CRD（`cilium.io`） | operator／agentが起動時に登録および更新 | 特に作業は不要。ただし、アップグレード後に `kubectl get crd \| grep cilium.io` で確認してください。1.20では `CiliumNodeConfig` `v2alpha1` が削除されています。`cilium.io/v2` を使用してください |
| Gateway API | ユーザー（手動で `kubectl apply --server-side`） | セクション4.3のバージョンに合わせてください。先にTLSRouteをバックアップしてください |
| MCS-API（`multicluster.x-k8s.io`） | `clustermesh.mcsapi.enabled=true` の場合はchart（1.19以降は `clustermesh.mcsapi.installCRDs=false` でない場合） | 別のcontrollerが所有している場合は `installCRDs=false` を設定 |
| 古い保存バージョン | **[1.21 pre-release]** operatorがstorage versionを自動移行 | `CiliumPodIPPool` `v2` がstorage versionになる |

### 7.5 minorごとに確認するアップグレード作業

アップグレード先minorの「Upgrade Notes」を必ず確認してください。上記のうち、特に問題になりやすい項目: ENI masqueradeのデフォルト値と `ec2:DescribeRouteTables`（1.18）；service-accountラベル追加によるidentityラベルの入れ替わり（1.18）；`policy-default-local-cluster` がtrueに変更（1.19、セクション13を参照）；相互認証がデフォルトで無効（1.19）；オプションの削除、およびKafka／proxylibの削除（1.20）；`bpf.tproxy` とnetkitの組み合わせ、およびNodePortでのクライアント側ロードバランシング（1.20）；`authMode=cluster` がデフォルトになり、`kvstoremesh.enabled` valueが削除（1.21 pre-release）。

## 8. Day-2設定

### 8.1 ConfigMapドリフト検出

多くのオプションはagentの再起動後にのみ有効になります。`cilium-config` ConfigMapを編集した後（`helm upgrade` または `cilium config set` 経由）、実行中のagentとConfigMapの内容が異なる場合があります。ドリフト検出を使うと、その差異を確認できます。1.20.0でネイティブ実装され、1.18.xおよび1.19.xのパッチリリースにもバックポートされました（v1.18.14とv1.19.8のchartには含まれていますが、v1.18.0やv1.19.0には含まれていません）。

```yaml
configDriftDetection:
  enabled: true        # enable-dynamic-config: watch the ConfigMap
  driftChecker: true   # enable-drift-checker: compare desired vs active
  ignoredKeys: []      # for example ["devices"] for keys that are intentionally different
```

agentは不一致のkeyごとに警告をログに出力し、ゲージ `cilium_drift_checker_config_delta` を公開します。`0` は同期済み、0より大きい値はagentが現在のConfigMapを適用しておらず、再起動が必要であることを示します。`cilium_drift_checker_config_delta > 0` がロールアウト時間より長く続いた場合にalertを出してください。

`cilium config set <key> <value>` はConfigMapを編集し、デフォルトでagentを再起動します。再起動を保留し、driftゲージで変更の保留状態を確認するには、`--restart=false` を指定してください。

### 8.2 CiliumNodeConfig（ノードごとのオーバーライド）

`CiliumNodeConfig`（`apiVersion: cilium.io/v2`、namespace `kube-system`）は、`spec.nodeSelector` に一致するノード上のConfigMap／agent keyをオーバーライドします（空のselector `{}` はすべてのノードに一致します）。変更を適用するにはagent Podを再作成するか、ノードを再起動する必要があります。`v2alpha1` は1.20で削除されました。

```yaml
apiVersion: cilium.io/v2
kind: CiliumNodeConfig
metadata:
  namespace: kube-system
  name: enable-xdp
spec:
  nodeSelector:
    matchLabels:
      io.cilium.xdp-offload: "true"
  defaults:
    bpf-lb-acceleration: native
```

代表的な用途: 適切なハードウェアを備えたノードだけでXDPまたはIPv6 BIG TCPを有効にすること、kube-proxy replacementを段階的にロールアウトすること（移行対象ノードに `io.cilium.migration/kube-proxy-replacement=true` のラベルを付け、kube-proxy DaemonSetにそのラベルを対象とする `NotIn` affinityを設定し、CiliumNodeConfigで `kube-proxy-replacement: "true"` を設定し、ノードごとにagent Podを削除）。kube-proxyを停止する前に `k8sServiceHost` と `k8sServicePort` が設定済みでなければなりません。

### 8.3 KVStoreからCRDへのidentity移行（「Double Write」、beta）

1.17で導入され、1.20.2および1.21 pre.3でもbetaのままです。割り当てモードはagentオプション `--identity-allocation-mode` で、Helm valueの `identityAllocationMode` を通じて設定します（chartでは `identity-allocation-mode` ConfigMap keyとして出力されます）。

| ステップ | モード | ロールアウト順序 | 正本 |
|---|---|---|---|
| 0 | `kvstore` | | KVStore |
| 1 | `doublewrite-readkvstore` | operator、次にagent | KVStore（identityはCRDにも書き込まれるが、使用されない） |
| 2 | `doublewrite-readcrd` | operator、次にagent | CRD（ロールバックを迅速に行えるよう、KVStoreにも引き続き書き込む） |
| 3 | `crd` | agent、次にoperator | CRDのみ。KVStoreは廃止可能 |

ステップ間では収束を待ってください。operatorは `cilium_operator` namespaceにゲージを公開します。upstreamのアップグレードページには古い名前 `cilium_operator_identity_*_count` が記載されていますが、v1.20.2の `operator/doublewrite/metrics.go` のコードでは `doublewrite_crd_identities`、`doublewrite_kvstore_identities`、`doublewrite_crd_only_identities`、`doublewrite_kvstore_only_identities` が登録され、`cilium_operator_doublewrite_*` として表示されます。使用中のバージョンにおける正確な名前は、operatorのmetrics portに対する `curl` で確認してください。KVStoreとCRDのガベージコレクションは異なるタイミングで実行されるため（`--identity-gc-interval`、`--identity-heartbeat-timeout`）、一時的な差異は正常です。逆方向の移行（CRDからKVStore）は、手順を逆順に繰り返すことで実行できます。クリーンな状態からの復旧: `crd` モードでagentを実行していない状態で `kubectl delete ciliumid --all` を実行します。

一度だけ実行する `cilium-dbg preflight migrate-identity` ツールは1.20.2のドキュメントに記載されていますが、identityの入れ替わりが許されないこと、簡単にロールバックできないことなどの制限があります。1.21 pre-releaseでは非推奨となっているため、Double Writeを使用してください。

## 9. Cluster Meshのアーキテクチャ

Cluster Meshは、複数のKubernetesクラスターのコントロールプレーンを接続し、identity、endpoint、node、Serviceを共有します。一方、Podトラフィックはgatewayやproxyを介さず、ノード間を直接流れます。

```
 Cluster 1                                         Cluster 2
 ┌──────────────────────────────┐                  ┌──────────────────────────────┐
 │ clustermesh-apiserver (Deploy)│                 │ clustermesh-apiserver (Deploy)│
 │  ┌────────┐ ┌──────────────┐ │  mTLS etcd 2379  │  ┌────────┐ ┌──────────────┐ │
 │  │ etcd   │◄┤ apiserver    │ │◄────────────────►│  │ etcd   │◄┤ apiserver    │ │
 │  │(local  │ │ (sync local  │ │  (via internal LB│  │        │ │              │ │
 │  │ state) │ │  state -> etcd)│ │   / NodePort)   │  │        │ │              │ │
 │  └───▲────┘ └──────────────┘ │                  │  └───▲────┘ └──────────────┘ │
 │      │      ┌──────────────┐ │                  │      │      ┌──────────────┐ │
 │      └──────┤ kvstoremesh  │─┼─ pulls remote ──►│      └──────┤ kvstoremesh  │ │
 │             └──────▲───────┘ │   cluster state  │             └──────▲───────┘ │
 │   agents read ONLY │ local   │                  │   agents read ONLY │ local   │
 │   ┌────────────────┴─┐       │                  │   ┌────────────────┴─┐       │
 │   │ cilium-agent (DS)│       │                  │   │ cilium-agent (DS)│       │
 │   └─────────┬────────┘       │                  │   └─────────┬────────┘       │
 └─────────────┼────────────────┘                  └─────────────┼────────────────┘
               └──────── Pod -> Pod, node to node (VXLAN/Geneve or native) ───────┘
```

コンポーネント（v1.20.2 `intro.rst`、`values.yaml`）:

- **clustermesh-apiserver** は3つのコンテナを持つDeploymentです。`etcd` は永続ストレージを持たない単一の組み込みインスタンスです。状態は起動時にKubernetes API serverから再構築され、mTLS経由で公開されます。`apiserver` はローカルのCiliumおよびKubernetesの状態（node、endpoint、identity、Service）をそのetcdに同期します（`etcdQPS: 50`）。`kvstoremesh` は各リモートクラスターの状態をローカルetcdのキャッシュに取り込みます（`etcdQPS: 100`）。
- **KVStoreMesh**: agentはリモートの状態をローカルキャッシュからのみ読み取るため、agentごとにすべてのリモートetcdへの接続を開く必要はありません。1.16以降デフォルトで有効です。`clustermesh.apiserver.kvstoremesh.enabled` valueは1.18で非推奨になり、**[1.21 pre-release]** では常時有効となってvalueが削除されます。
- **レプリカ**: `clustermesh.apiserver.replicas` のデフォルトは1です。各レプリカは独自のetcdクラスターを実行し、リモートクライアントはServiceを通じていずれか1つを選択します。`service.enableSessionAffinity`（デフォルトは `HAOnly`、選択肢は `Always`、`Never`）によって、再接続後に全面的な再同期が発生する頻度を下げられます。`podDisruptionBudget` はデフォルトで無効です。
- **KVStoreモード**: Ciliumがidentity／state storeとして外部etcdをすでに使用している場合、Cluster Meshで再利用できます（`clustermesh.apiserver.kvstoremesh.kvstoreMode: external`）。`external` は `crd` identity割り当てモードと併用できません。
- **単一の信頼ドメイン**（1.20.2 `intro.rst`）: 侵害されたクラスターが他のクラスターに不正な状態を広げる可能性があります。相互に信頼でき、セキュリティ態勢が同等のクラスターのみを接続してください。

### 9.1 データパス

リモートPodは、ローカルのipcacheにリモートノードをトンネルendpointとして登録する形（overlay）、またはunderlayによるルーティングとして反映されます（ネイティブルーティング）。identityにはcluster IDが含まれるため、クラスター1でクラスター2のPodからのトラフィックに対するポリシー判定を行う際、リモートPodの数値identityが使われ、gatewayなしで機能します。そのため、Pod CIDRが重複せず、ノードIP間で接続できることが必須です。

## 10. Cluster Meshの設定

### 10.1 前提条件

| 要件 | 詳細 |
|---|---|
| 同じデータパスモード | すべてのクラスターがoverlay、またはすべてがネイティブルーティング |
| Cilium minorの差 | 1つ以内 |
| 一意で重複しないPod CIDR | すべてのクラスターの全ノード間で重複しないこと |
| ノード間の到達性 | 各ノードのInternalIPを使用（peering、TGW、またはVPN） |
| ファイアウォール | TCP 2379（clustermesh-apiserver）、TCP 4240およびICMP（health）、UDP 8472／6081（トンネル）、UDP 51871（WireGuard） |
| ネイティブルーティングのみ | `ipv4NativeRoutingCIDR` が各クラスターのPod CIDRをすべて包含（例: `10.0.0.0/8`）し、すべてのポートでPod間をクラスター横断でルーティングできること |

### 10.2 クラスター名とID

| 設定 | ルール |
|---|---|
| `cluster.name` | 最大32文字。正規表現は `^([a-z0-9][-a-z0-9]*)?[a-z0-9]$`（`pkg/clustermesh/types/types.go`）。クラスターごとに一意であること。IDが0以外の場合、`default` は使用不可 |
| `cluster.id` | デフォルトでは1～255。0は未設定を意味し、予約済み。`maxConnectedClusters: 511` の場合は範囲が511まで拡張される。**ENIモードおよびaws-cni chaining**: `extraConfig.allow-unsafe-policy-skb-usage=true` を指定しない限り、chartはID 128～255（`maxConnectedClusters: 511` の場合は384～511も）を拒否します（`templates/validate.yaml:160-168`、cilium/cilium#21330）。ENIモードのEKSでは128未満のIDを使用してください |
| `clustermesh.maxConnectedClusters` | `255`（デフォルト）または `511`。全クラスターで同じ値にし、インストール時にのみ設定 |

トレードオフ: cluster IDは数値identityのビットを占有します。クラスター数が255の場合、クラスター内identityの最大数は65535です。511の場合は32767に減少します。稼働中のクラスターで `maxConnectedClusters` を変更すると、接続が中断され、ポリシーが誤って適用される可能性があります。`values.yaml` の `cluster.id` にあるコメントには引き続き1～255と記載されていますが、511の場合には古い情報です。稼働中のクラスターでクラスター名またはIDを変更するには、identityにcluster IDが埋め込まれているため、すべてのワークロードを再起動する必要があります。

### 10.3 TLSとauthMode

| 値 | 意味 |
|---|---|
| `clustermesh.apiserver.tls.auto.method` | `helm`（証明書は `helm upgrade` 時にのみ更新されるため、少なくとも毎年upgradeが必要）、`cronJob`（デフォルトスケジュール `0 0 1 */4 *`、4か月ごと）、`certmanager` |
| `tls.auto.certValidityDuration` | `365`日 |
| 共有CA | すべてのクラスターで同じCAを共有する必要があります。有効化する前に `cilium-ca` Secretを他のクラスターにコピーするか、`tls.caBundle` を設定してください |
| ユーザー提供の証明書 | Secret `clustermesh-apiserver-{server,admin,remote,local}-cert`。CN: serverは `clustermesh-apiserver.<ns>.svc`（SANは `*.mesh.cilium.io`、`127.0.0.1`、`::1`、追加DNS名）、adminは `admin-<cluster>`、localは `local-<cluster>`、remoteは `remote`（1.20）または `remote-<cluster-name>`（`cluster`モード） |

`authMode` は、リモートclustermesh-apiserverへの接続時に各クラスターが使用するetcdユーザーを制御します。

| authMode | 動作 | デフォルトのバージョン |
|---|---|---|
| `legacy` | 全クラスターがユーザー `remote` を使用 | 1.17、1.18（`values.yaml`: v1.17.18の3416行目、v1.18.14の3634行目） |
| `migration` | クラスターごとのユーザーを作成するが、認証では引き続き `remote` を使用。中断なくlegacyからclusterへ移行する場合、またはその逆方向へ移行する場合に必要 | 1.19、1.20 |
| `cluster` | 各クラスターは `remote-<cluster-name>` として認証。CAを共有する場合にのみ意味がある | **[1.21 pre-release]** |
| `cluster-strict` | **[1.21 pre-release]** `cluster` と同様だが、共有の `remote` ユーザーは使わない。すべてのクラスターが `cluster` を使用してから有効化すること | - |

1.21での対応: `clustermesh.useAPIServer=true` かつ `tls.auto.enabled=false` の場合、CNが `remote-<cluster-name>` のリモート証明書を再発行するか、`authMode` を `migration` または `legacy` に戻してください。自動証明書を使う場合、移行は透過的に行われる見込みです。`clustermesh.config.enabled=false` の場合は、`clustermesh-remote-users` ConfigMapを自分で作成する必要があります（1.19の注意事項）。証明書の有効期間に関する変更: 1.19では生成処理を再設計（CronJobはHelm hookではなくなった）；1.20では有効期間がデフォルトで1年となり4か月ごとに再生成され、CAの有効期間がleafの有効期間以上であることを強制；1.20のkey `clustermesh.apiserver.tls.server.{extraDnsNames,extraIpAddresses}` は `clustermesh.apiserver.tls.auto.server.*` に移動。

### 10.4 Helmによる設定

クラスターごとのvalues（upstreamの設定ガイドにある構成例。内部LB annotationはAWS Load Balancer Controllerの標準scheme annotationです。chartのコメントに記載されているかは未検証です）。

```yaml
# cluster1.yaml
cluster:
  name: cluster1
  id: 1
clustermesh:
  useAPIServer: true
  config:
    enabled: true
  apiserver:
    service:
      type: LoadBalancer
      annotations:
        service.beta.kubernetes.io/aws-load-balancer-scheme: internal
    tls:
      auto:
        enabled: true
        method: cronJob
        server:
          extraDnsNames:
            - cluster1.example.com
```

```yaml
# clusters.yaml  (shared; the local cluster entry is ignored by each cluster)
clustermesh:
  config:
    clusters:
      cluster1:
        address: cluster1.example.com
        port: 2379
      cluster2:
        address: cluster2.example.com
        port: 2379
```

まずCAをコピーしてから、インストール済みと同じchartバージョンを適用します（upstreamガイドのように、このケースでは `--reuse-values` を使用できます）。

```bash
helm upgrade cilium oci://quay.io/cilium/charts/cilium --version 1.20.2 -n kube-system \
  --kube-context $CLUSTER1 --reuse-values -f clusters.yaml -f cluster1.yaml

kubectl --context $CLUSTER1 get secret -n kube-system cilium-ca -o yaml | \
  kubectl --context $CLUSTER2 create -f -

helm upgrade cilium oci://quay.io/cilium/charts/cilium --version 1.20.2 -n kube-system \
  --kube-context $CLUSTER2 --reuse-values -f clusters.yaml -f cluster2.yaml
```

Serviceの公開: `clustermesh.apiserver.service.type` のデフォルトは `NodePort`（`nodePort: 32379`）です。upstreamでは安定したアドレスを得るために `LoadBalancer` を推奨しています。`NodePort` には安定したノードIPが必要で、`ClusterIP` にはクラスター間でルーティング可能なClusterIPが必要です。AWSでは常に `service.beta.kubernetes.io/aws-load-balancer-scheme: internal`（およびpeer VPC CIDRに限定した `loadBalancerSourceRanges`）を使用するか、peering／TGW経由でNodePort／ClusterIPを使ってください。このコントロールプレーンにinternet-facing LBを使うことは、このリポジトリのポリシーに反し、meshの信頼ドメインを公開します。TCP 2379をpeerクラスターのnode security groupまたはプライベートCIDRからのみ許可するセキュリティグループを併用してください。

部分的なmesh: 各クラスターに、接続対象のクラスターのみを含む `clusters` mapを設定してください。クラスターごとに静的な `ips` も指定できます。**[1.21 pre-release]** 静的IPを変更してもPodは再起動しなくなり、`clustermesh.apiserver.service.port` を設定可能です。

CLIによる代替方法（Helmをラップした、ラボに便利な方法）:

```bash
cilium install --set cluster.name=$CLUSTER1 --set cluster.id=1 --context $CLUSTER1
cilium install --set cluster.name=$CLUSTER2 --set cluster.id=2 --context $CLUSTER2
cilium clustermesh enable --context $CLUSTER1
cilium clustermesh enable --context $CLUSTER2
cilium clustermesh connect --context $CLUSTER1 --destination-context $CLUSTER2   # one direction is enough
cilium clustermesh status --context $CLUSTER1 --wait
cilium connectivity test --context $CLUSTER1 --multi-cluster $CLUSTER2
```

### 10.5 Namespace: `defaultGlobalNamespace`

`clustermesh.defaultGlobalNamespace`（デフォルトは `true`。1.20.2のchartにはありますが、1.19.8のchartにはありません）は、namespaceのCiliumEndpoints、CiliumIdentities、Serviceをエクスポートするかどうかを制御します。namespaceに `clustermesh.cilium.io/global: "true"` または `"false"` をannotationとして付けると、この設定を上書きできます。クラスター間の接続とポリシーには、送信元と送信先の両方のnamespaceがglobalである必要があります。また、Global Serviceはglobal namespaceに置き、Service annotationを付ける必要があります。デフォルトを `false` に設定するとクラスター間で同期される状態が少なくなり、スケーラビリティの向上に役立ちます。

### 10.6 古いデータの扱い: `cacheTTL`

`clustermesh.cacheTTL` のデフォルトは `"0s"` です。切断されたリモートクラスターのキャッシュデータは失効しません。指定時間内に接続が回復しない場合に古いリモートデータを破棄するには、期間（例: `"15m"`）を設定してください。

## 11. Global Service、affinity、EndpointSlice同期

Global Serviceは、各クラスターで同じService名とnamespaceを使用し、`service.cilium.io/global: "true"` annotationを付けます。すべてのクラスターのバックエンドが統合されます。

| Annotation | 効果 |
|---|---|
| `service.cilium.io/global: "true"` | Serviceをglobalにする。いずれかのクラスターでこのannotationを省略するかfalseに設定すると、そのクラスターのServiceはlocalのまま |
| `service.cilium.io/shared: "false"` | このクラスターのバックエンドはエクスポートせず、リモートのバックエンドは引き続き利用する。両側でglobalかつsharedが有効なら、各クラスターはローカルとリモートの両方を参照する。`shared: "false"` のクラスターは何もエクスポートしない |
| `service.cilium.io/affinity: none\|local\|remote` | `local`: 健全なローカルバックエンドを使い、ローカルがすべて利用不可の場合にのみリモートへフォールバック。`remote` は逆。`none`（デフォルト）は優先なし |
| `service.cilium.io/global-sync-endpoint-slices: "true"` | **Beta。** リモートバックエンドのEndpointSliceも作成し、サードパーティcontrollerから参照できるようにする。Helmの `clustermesh.enableEndpointSliceSynchronization=true` とoperatorの再起動が必要。headless Global Serviceではデフォルトで有効 |

```yaml
apiVersion: v1
kind: Service
metadata:
  name: rebel-base
  annotations:
    service.cilium.io/global: "true"
    service.cilium.io/affinity: "local"
spec:
  type: ClusterIP
  ports:
  - port: 80
  selector:
    name: rebel-base
```

`cilium-dbg service list --clustermesh-affinity` でaffinityを確認します（優先バックエンドには `(preferred)` と表示されます）。制限事項: Global NodePortおよびhost-networkクライアントがリモートバックエンドにロードバランシングできるのは、kube-proxy replacementを使う場合（または `socketLB.enabled=true` かつ `socketLB.hostNamespaceOnly=true` の場合）のみです。Cilium ingress controllerはEndpointSlice同期なしでもmesh内で動作しますが、他のingress controllerでは同期が必要になる場合があります。1.19で追加されたメトリクス: `cilium_agent_clustermesh_remote_cluster_endpoints`。

## 12. MCS-API（Multi-Cluster Services）

MCS-APIはKubernetes SIG-Multicluster APIです。`ServiceExport` でServiceを公開すると、各クラスターにDNS名 `<svc>.<ns>.svc.clusterset.local` の `ServiceImport` が作成されます。Ciliumは、Global Servicesの仕組みを再利用する派生Service `derived-<hash>` としてimportを実装するため、両方の仕組みは併用できます。

| 項目 | 値 |
|---|---|
| 成熟度 | 1.19ではbeta（CRDは `multicluster.x-k8s.io/v1alpha1`）。1.20ではstable（`v1beta1`。`v1alpha1`も引き続きサポート） |
| 有効化 | `clustermesh.mcsapi.enabled=true`（削除された `clustermesh.enableMCSAPISupport` を置き換える設定） |
| CRD | chartがインストール（`clustermesh.mcsapi.installCRDs`、デフォルトはtrue） |
| CoreDNS | `clustermesh.mcsapi.corednsAutoConfigure.enabled`（CoreDNS >= 1.12.2が必要。Kubernetes >= 1.35ではデフォルト）。手動で設定する場合: ClusterRole `coredns-mcsapi`（`serviceimports` のlist／watch）と、CoreDNSの `multicluster clusterset.local` plugin |
| Namespace | Serviceのnamespaceがすべてのクラスターに存在すること |

```yaml
apiVersion: multicluster.x-k8s.io/v1beta1
kind: ServiceExport
metadata:
  name: rebel-base
spec:
  exportedLabels:
    app.kubernetes.io/name: rebel-base
  exportedAnnotations:
    service.cilium.io/affinity: local
```

エクスポート間で調整されるプロパティ: SessionAffinity、Ports（union）、Type（ClusterSetIPまたはHeadless）、InternalTrafficPolicy、TrafficDistribution、labels／annotations。競合時、Ciliumは `ServiceExport` のstatusに競合conditionを設定し、作成時刻（古いものが優先）で解決します。解決動作に頼らず、競合を修正してください。クラスターごとのDNS名はサポートされません。`mysvc-eu` と `mysvc-us` を別々にエクスポートしてください。StatefulSet Podのhostnameは `<hostname>.<cluster>.<svc>.<ns>.svc.clusterset.local` として解決されます。Gateway APIでは `ServiceImport` を `backendRef` として使用できます。**[1.21 pre-release]** prefixを除いた後の名前が40文字を超えるミラーEndpointSliceは、アップグレード中に再作成される場合があり、短時間の中断につながることがあります。

## 13. クラスター間ポリシー

- **デフォルトのスコープ（1.19以降）**: selectorはローカルクラスターのendpointのみを対象にします（`policy-default-local-cluster`、Helmでは `clustermesh.policyDefaultLocalCluster: true`）。1.18まではデフォルトで全クラスターが対象でした。1.18からアップグレードする前に、`cilium clustermesh inspect-policy-default-local-cluster --all-namespaces`（または `-p <namespace>`）で監査してください。以前の注記では、このコマンドにあるCLIの不具合は1.21 pre.3ツリーで修正されたとしていましたが、検証はしていません。使用中のCLIバージョンでコマンドの出力を確認してください。
- **リモートクラスターを選択**するには、ラベル `io.cilium.k8s.policy.cluster` を使います。

```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: allow-cross-cluster
spec:
  endpointSelector:
    matchLabels:
      name: x-wing
  egress:
  - toEndpoints:
    - matchLabels:
        name: rebel-base
        io.cilium.k8s.policy.cluster: cluster2
```

任意のクラスターを対象にするには、代わりに `matchExpressions: [{key: io.cilium.k8s.policy.cluster, operator: Exists}]` を使います。

- **Entity**: `cluster` はmesh内のリモートノードを含みますが、ローカルクラスターに限定することもできます（1.18のオプション）。1.20では `cluster-mesh` が追加され、mesh内の全クラスターのすべてのendpointと、`cluster` の対象全体を含みます。
- ポリシーは複製されません。各クラスターに適用してください。
- 相互認証（SPIRE）はCluster Meshでサポートされず、1.21 pre-releaseでは完全に削除されています。このリポジトリのservice meshに関する注記によると、ztunnelもCluster Meshとの併用はサポートされていません。[mTLS, encryption and identity](12-mtls-encryption-identity.md) を参照してください。
- host firewallにはCluster Meshとの併用時の制限があります（`host.rst`）。データプレーンの暗号化はコントロールプレーンで使うmTLSとは別です。WireGuardまたはIPsecはすべてのクラスターで同じ設定にし、クラスター間でUDP 51871を開放する必要があります。Cluster Meshと暗号化の正確な併用上の注意点は、ここでは再検証していません。

## 14. EKS上のCluster Mesh

upstreamの `eks-clustermesh-prep.rst` では、`eksctl`、CIDRが重複しない2つのVPC（例: `10.0.0.0/16` と `10.1.0.0/16`。`172.17.0.0/16` は避ける）、VPC peering、および自身とpeerからのトラフィックを許可するセキュリティグループを使用します。このガイドでは、インターネットゲートウェイを備えたpublic subnetも作成します。このリポジトリでは、次のように変更してください。

- ノードにはprivate subnetのみを使用し、ノードにpublic IPやEIPを割り当てないでください。
- VPCをpeeringするかTransit Gatewayを使い、private route tableにpeer CIDRへの経路を追加してください。
- セキュリティグループルールでは、両クラスターのnode security groupまたはプライベートCIDRを指定してください。`0.0.0.0/0` や `::/0` は絶対に使用しないでください。
- clustermesh-apiserverは内部NLB（`aws-load-balancer-scheme: internal`）またはpeering経由のNodePortで公開し、`loadBalancerSourceRanges` をpeer VPC CIDRに設定してください。
- ENIモードではVPCでルーティング可能なPod IPが割り当てられるため、ネイティブルーティングに必要なのは `ipv4NativeRoutingCIDR` が両VPCのPod範囲を包含することです。overlayモードで必要なのはノード間接続（UDP 8472）のみです。
- EKSクラスターごとに異なる `cluster.name`／`cluster.id` を使い、`maxConnectedClusters` は同じ値にしてください。ENIモードでは `cluster.id` を128未満にしてください。chartは `extraConfig.allow-unsafe-policy-skb-usage=true` を設定しない限り、128～255（`maxConnectedClusters: 511` の場合は384～511も）を拒否します（`validate.yaml:160-168`）。

## 15. ラボ

> 今回のレビューでは、これらのラボを稼働中のクラスターで実行していません。upstreamのソースとドキュメントに照らして確認しました。破棄可能なクラスターでのみ実行してください。

### ラボ1: 2クラスターのCluster Mesh

前提条件: 相互に到達可能なノードを持つ破棄可能なクラスター2つ（異なる `networking.podSubnet`／`serviceSubnet` と `disableDefaultCNI: true` を設定した、1つのDocker host上のkindクラスター2つ、またはpeeringしたVPC内のEKSクラスター2つ）、Helm 3、Cilium CLI 0.20.1、`$CLUSTER1`／`$CLUSTER2` のcontext。

1. 各クラスターにCilium 1.20.2をインストールします。それぞれ異なる `cluster.name`、`cluster.id` を設定し、Pod CIDRが重複しないようにしてください（cluster-poolのリストはクラスターごとに異なる必要があります）。
2. CAをコピーします: `kubectl --context $CLUSTER1 get secret -n kube-system cilium-ca -o yaml | kubectl --context $CLUSTER2 create -f -`。
3. セクション10.4のvaluesファイルを適用します。kind（ロードバランサーなし）では `service.type: NodePort` を使用し、`clustermesh.config.clusters.<name>.ips` にノードIPを `32379` ポートとともに列挙してください。
4. `cilium clustermesh status --context $CLUSTER1 --wait` を実行し、続いて `cilium connectivity test --context $CLUSTER1 --multi-cluster $CLUSTER2` を実行します。

確認: `cilium clustermesh status` でclustermesh-apiserverがready、リモートクラスターがconnectedと表示されること；`kubectl exec -n kube-system ds/cilium -c cilium-agent -- cilium-dbg status --all-clusters` でリモートクラスターがcluster IDとともにreadyとして表示され、`synchronization status` がすべてtrueであること；`cilium-dbg node list` にリモートノードが含まれること。

クリーンアップ: 両クラスターで `helm uninstall cilium -n kube-system` を実行するか、破棄可能なクラスターを削除します。接続に失敗した場合のロールバック: `clusters.yaml` の項目を削除し、同じchartバージョンで再度 `helm upgrade` します。

### ラボ2: Global Service、`shared`、affinity

前提条件: ラボ1。

1. 両クラスターで同じnamespaceと、`service.cilium.io/global: "true"` を設定したDeploymentおよびService `rebel-base` を作成します。Podは自分のクラスター名を応答として返すようにしてください。
2. クラスター1のクライアントPodからcurlを繰り返し実行し、両クラスターから応答が返ることを確認します。
3. クラスター1のServiceに `service.cilium.io/affinity=local` をannotationとして設定して再実行します。クラスター1からのみ応答が返ります。ローカルのバックエンドを0にスケールし、クラスター2へのfailoverを確認します。
4. クラスター2で `service.cilium.io/shared: "false"` を設定します。クラスター1からはクラスター2のバックエンドが見えなくなり、クラスター2からは引き続きクラスター1に到達できることを確認します。

確認: agent上の `cilium-dbg service list --clustermesh-affinity` で優先バックエンドを確認し、`cilium-dbg bpf lb list` でリモートバックエンドアドレスを確認します。

クリーンアップ: 両クラスターでnamespaceを削除します。

### ラボ3: MCS-API

前提条件: `clustermesh.mcsapi.enabled=true` と `corednsAutoConfigure.enabled=true` を設定したラボ1（手動で設定する場合はCoreDNSを再起動してください）。

1. 両クラスターでnamespaceとServiceを作成し、続いて各クラスターで同名の `ServiceExport` を作成します。
2. Podから `rebel-base.<namespace>.svc.clusterset.local` を名前解決してcurlします。
3. エクスポートするポートをクラスター間で異なる値にし、`kubectl get serviceexport -o yaml` で競合conditionを確認します。

確認: 両クラスターに `ServiceImport` が存在し、`derived-<hash>` という名前の派生Serviceが作成されていること。DNS名が名前解決されること。

クリーンアップ: ServiceExport、Service、namespaceを削除します。

### ラボ4: ドリフト検出を使ったアップグレード訓練

前提条件: valuesファイルからインストールした、Prometheus metrics endpointに到達可能な1.19.8の破棄可能なクラスター（または `cilium-dbg metrics list` を使用）。

1. valuesを保存します: `helm get values cilium -n kube-system -o yaml > old-values.yaml`。
2. 1.20.2の事前確認用chartを実行し、チェックの成功を確認してから削除します。
3. `--version 1.20.2 -f old-values.yaml --set upgradeCompatibility=1.19` を指定してアップグレードします。
4. agentの再起動が必要なConfigMap keyを、`cilium config set --restart=false <key> <value>` で1つ変更し、ドリフトメトリクスを確認します: `kubectl -n kube-system exec ds/cilium -c cilium-agent -- cilium-dbg metrics list | grep drift_checker_config_delta`。
5. ロールバックします: `helm history cilium -n kube-system` を実行し、続いて `helm rollback cilium <REVISION> -n kube-system` を実行します。

確認: ステップ4の後に `cilium_drift_checker_config_delta` が0以外となり、agent再起動後に0に戻ること。アップグレード後とロールバック後の両方で `cilium status` が正常であること。

クリーンアップ: 破棄可能なクラスターを削除します。ロールバックに関する注意: このラボではロールバック手順を試します。1.20限定の機能を使ったクラスターでは実行しないでください。

### ラボ5: ノードごとのオーバーライドに使うCiliumNodeConfig

前提条件: 2つ以上のノードを持つ、Cilium 1.20.2のクラスター。

1. 1つのノードにラベルを付けます: `kubectl label node <node> io.cilium.test-override=true`。
2. そのラベルを選択し、`debug: "true"` など影響の小さい `defaults` keyを指定した `CiliumNodeConfig` を `kube-system` に適用します。
3. ラベル付きノードとラベルなしノードの両方でagent Podを削除します。

確認: ラベル付きノードで再作成されたagentの有効設定にオーバーライドが表示されること（`cilium-dbg config`）。ラベルなしノードでは表示されないこと。

クリーンアップ: CiliumNodeConfigを削除し、ラベルを削除して、agent Podをもう一度再作成します。

## バージョン差分

| 分野 | 1.18 | 1.19 | 1.20 | 1.21 pre.3 |
|---|---|---|---|---|
| 最小カーネル | 5.10 | 5.10 | 5.10 | 5.10（LLVM 21.1） |
| Gateway API CRD | 1.3.0 | 1.4 | 1.6.1 | 1.6.1 |
| Helm OCI chart | なし | あり | あり（推奨） | あり |
| MCS-API | beta | beta（`v1alpha1`、CRD自動インストール） | stable（`v1beta1`） | `v1beta1` |
| Cluster Meshポリシーのデフォルト | 全クラスター | ローカルのみ | ローカルのみ、`cluster-mesh` entity | ローカルのみ |
| authModeのデフォルト | `legacy` | `migration` | `migration` | `cluster`（+ `cluster-strict`） |
| KVStoreMesh | `enabled` は非推奨 | デフォルトで有効 | デフォルトで有効 | 常時有効 |
| 相互認証 | あり | デフォルトで無効 | 非推奨 | 削除 |
| Kafka L7／proxylib | 非推奨 | Kafkaは非推奨 | 削除 | 削除 |
| BGPv1 | 非推奨 | 削除 | - | - |
| Multi-pool IPAM | beta | stable | + cluster-pool移行 | Azure IPAMをmulti-poolへ移行 |
| Double Write | beta | beta | beta | beta。`migrate-identity` は非推奨 |
| configDriftDetection | バックポート | バックポート | ネイティブ実装 | 同じ |
| ENI masqueradeのデフォルト | IPv4をfalseに変更 | false | false | IPv6 masqueradeは無効 |

## トラブルシューティング

| 症状 | 確認事項 |
|---|---|
| リモートクラスターに接続できない | `cilium clustermesh status --wait`；`kubectl exec -n kube-system ds/cilium -c cilium-agent -- cilium-dbg troubleshoot clustermesh [cluster...]`（DNS、接続性、TLS、etcd認可）；KVStoreMeshも使う場合は `kubectl exec -n kube-system deploy/clustermesh-apiserver -c kvstoremesh -- clustermesh-apiserver kvstoremesh-dbg troubleshoot` も実行 |
| リモートごとの状態 | `cilium-dbg status --all-clusters`（node、endpoint、identity、Service、MCS-API export、再接続、`has-quorum`、`cluster-id`、`kvstoremesh`、同期状態）；`... kvstoremesh-dbg status --verbose` |
| ログ | agent: `New remote cluster configuration`、`Connection to remote cluster established`、`Unable to establish etcd connection to remote cluster`；`kubectl logs -n kube-system deployment/clustermesh-apiserver -c apiserver` |
| TLSエラー | CAが異なる（`cilium-ca` をコピー）、証明書の期限切れ（`helm`方式は1年後）、`authMode` に対するCNの誤り；Secret `cilium-clustermesh` および `cilium-kvstoremesh` |
| `*.mesh.cilium.io` の名前解決 | hostAliasesによってDaemonSet（KVStoreMeshなしの場合）またはclustermesh-apiserver Deployment（KVStoreMeshありの場合）で `cluster1.mesh.cilium.io` をLB IPにマッピング |
| ポート | セキュリティグループでTCP 2379を参照またはプライベートCIDRによって許可する必要あり |
| クラスター間トラフィックが拒否される | `cilium-dbg identity list`（ラベル `io.cilium.k8s.policy.cluster`）、`cilium-dbg bpf ipcache list`、`cilium-dbg service list`、`cilium-health status`；1.19以降はポリシーのデフォルトスコープがローカルクラスターであることと、両方のnamespaceがglobalであることに注意 |
| CIDRの重複またはIDの重複 | `cilium-dbg node list` で競合するnode範囲を確認。修正にはIPの再割り当てとワークロードの再起動が必要 |
| 古いクラスターから1.20へのアップグレードが停止する | 1.20.2以降を使用（`CiliumNodeConfig v2alpha1` CRDの不具合） |
| 設定変更が反映されない | `cilium_drift_checker_config_delta > 0` の場合はagentを再起動 |

## 検証上の制約と参照先

今回のレビューではラボを稼働中のクラスターで実行しておらず、以下のタグのupstreamソースおよびドキュメントに照らして確認しました。検証できなかった事項は、断定せずにここに記載しています。

- Cilium 1.21でBPF masqueradingがデフォルトで有効になるかどうか。pre.2のリリースノートには有効になるとありますが、pre.3ツリーではdaemonのデフォルトは `false`、chartの `bpf.masquerade` のデフォルトもfalseで、`upgrade-next.inc` の「Changed Options」セクションは空です。
- WireGuard／IPsecとCluster Meshの併用に関する正確な注意事項は再確認していません。
- EKSのchainingモードの制限；EKS管理のkube-proxyアドオンを削除する正確なコマンド；Amazon Linux 2023が名前を挙げて記載されているかどうか。
- 1.17.9-0および1.18.3-0より後のAWS管理Ciliumビルドのバージョン。
- `bpf.tproxy` およびENI IPv6の、「beta」という記述を超える成熟度。
- 1.19.0のリリース日および1.17の正確なKubernetesテストマトリクス。
- MCS-APIの「stable」という表示はv1.20.0のリリース本文に由来します。ソースではbetaバナーが削除されたことと、`v1beta1` CRDが確認できます。
- Double Writeのメトリクス名: upstreamのアップグレードページとコードで食い違っています（セクション8.3）。v1.20.2のコードに従いました。
- chartのデフォルト `kubeVersion` はchartの制約であり、テスト済みのKubernetes範囲ではありません。

参照先:

- [Cilium v1.20.2 Documentation: operations/upgrade.rst](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/operations/upgrade.rst)
- [v1.20.2 upgrade notes](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/operations/upgrade-current.inc)
- [v1.20.2 Cluster Mesh docs](https://github.com/cilium/cilium/tree/v1.20.2/Documentation/network/clustermesh)
- [v1.20.2 Cluster Mesh troubleshooting](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/operations/troubleshooting_clustermesh.rst)
- [v1.20.2 Helm install and EKS](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/installation/k8s-install-helm.rst)、[requirements-eks.rst](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/installation/requirements-eks.rst)
- [v1.20.2 ENI IPAM](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/network/concepts/ipam/eni.rst)
- [v1.20.2 system requirements](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/operations/system_requirements.rst)
- [v1.20.2 per-node config](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/configuration/per-node-config.rst)、[ConfigMap drift detection](https://github.com/cilium/cilium/blob/v1.20.2/Documentation/configuration/configmap-drift-detection.rst)
- [v1.20.2 Helm values](https://github.com/cilium/cilium/blob/v1.20.2/install/kubernetes/cilium/values.yaml)
- [v1.20.2 Double Write metrics code](https://github.com/cilium/cilium/blob/v1.20.2/operator/doublewrite/metrics.go)
- [v1.21.0-pre.3 upgrade notes](https://github.com/cilium/cilium/blob/v1.21.0-pre.3/Documentation/operations/upgrade-next.inc)、[values.yaml](https://github.com/cilium/cilium/blob/v1.21.0-pre.3/install/kubernetes/cilium/values.yaml)
- リリースノート: [v1.20.2](https://github.com/cilium/cilium/releases/tag/v1.20.2)、[v1.20.0](https://github.com/cilium/cilium/releases/tag/v1.20.0)、[v1.19.0](https://github.com/cilium/cilium/releases/tag/v1.19.0)、[v1.18.0](https://github.com/cilium/cilium/releases/tag/v1.18.0)、[v1.17.0](https://github.com/cilium/cilium/releases/tag/v1.17.0)、[v1.21.0-pre.3](https://github.com/cilium/cilium/releases/tag/v1.21.0-pre.3)
- AWS: 代替CNIプラグイン、Auto Mode networking、hybrid node CNIに関するEKSユーザーガイドのページ。
- v1.20.6、v1.20.2、v1.21.0-pre.5の行にあるCiliumリリース一覧: `gh release list -R cilium/cilium --limit 10`（2026-12-19にアクセス）。

## クイズ

[Part 13 quiz](../../quizzes/networking/cilium/13-clustermesh-install-upgrade-quiz.md) で理解度を確認してください。
