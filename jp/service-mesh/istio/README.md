# Istio

> **最終更新日**: 2026年12月7日

Amazon EKS で Istio Service Mesh を活用するための実践ガイドです。

### 2026年12月の更新: 1.32.1、1.31.5、1.30.9 のパッチリリース

2026年12月2日、サポート対象の3つのブランチすべてにパッチリリースが公開されました: [1.32.1](https://istio.io/news/releases/1.32.x/announcing-1.32.1/)、[1.31.5](https://istio.io/news/releases/1.31.x/announcing-1.31.5/)、[1.30.9](https://istio.io/news/releases/1.30.x/announcing-1.30.9/) — 11月9日に1.32.0がGAになって以来、初めてのパッチリリースです。アップグレード前に各ブランチのリリース告知で修正内容を確認してください。このガイドの新規インストール用コマンドと例は、引き続き1.31を対象としています。

### 2026年11月の更新: Istio 1.32.0 リリース

**Istio 1.32.0** は2026年11月9日にGAになりました（[リリースノート](https://istio.io/latest/news/releases/1.32.x/announcing-1.32/)、[GitHub リリース](https://github.com/istio/istio/releases/tag/1.32.0)）。これは、10月22日の1.32.0-beta.0、そして10月28日から11月6日までのrc.0からrc.2に続くリリースです。同じ週の11月6日には、サポート対象ブランチ向けにパッチリリース[1.31.4](https://istio.io/news/releases/1.31.x/announcing-1.31.4/)と1.30.8も公開されました。新しいマイナーバージョンがGAになると、Istioのサポートポリシーにより旧ブランチはサポート終了に近づくため、インストールまたはアップグレードの前に、[サポートマトリックス](https://istio.io/latest/docs/releases/supported-releases/)で1.32がサポートする Kubernetes のバージョン範囲と各ブランチの状態を確認してください。このガイドの新規インストール用コマンドと例は、引き続き1.31を対象としています。

### 2026年10月のセキュリティ更新: 1.31.3、1.30.7、1.29.10

2026年10月22日、[ISTIO-SECURITY-2026-008](https://istio.io/latest/news/security/istio-security-2026-008/)（CVE-2026-111943）に対するセキュリティパッチリリースが公開されました。対象は **1.31.3**、**1.30.7**、**1.29.10** です。1.29は2026年10月15日にサポート終了を迎えていたため、1.29.10は例外的なリリースです。eMudhraの中間CA証明書8件の秘密鍵が侵害されたものとして2026年10月20日に開示されました。Envoy、Go、ztunnelは Certificate Transparency を強制しないため、これらの鍵を持つ者は Istio イメージに同梱された公開CAバンドルを通じて信頼される任意のドメインの証明書を発行できる可能性がありました。パッチでは、侵害された中間CAをイメージのCAバンドルから削除し、1.30/1.31のistiod、`istioctl`、`pilot-agent`をGo 1.26.10でビルドして（侵害された鍵を含む証明書チェーンを拒否します）、ztunnelの`rustls-webpki`を更新しています。システムCAバンドルを信頼する設定は影響を受ける可能性があります。たとえば、`caCertificates`を指定しない`tls.mode: SIMPLE`の`DestinationRule`や、`RequestAuthentication`による`jwksUri`の取得などです。Istio独自のメッシュmTLS証明書には影響しません。Istio 1.32.0-beta.0も同日に公開されました。

### 2026年10月のレビュー: サポート対象リリース

Istio 1.31.0はGAとなっており、[リリース告知](https://istio.io/latest/news/releases/1.31.x/announcing-1.31/)は2026年8月31日に公開されました。現在のパッチバージョンは**1.31.3**で、10月22日に公開されました（上記の「2026年10月のセキュリティ更新」を参照）。10月15日に公開された1.31.2パッチには、[ISTIO-SECURITY-2026-007](https://istio.io/latest/news/security/istio-security-2026-007/)のセキュリティ修正が含まれています（[リリース告知](https://istio.io/latest/news/releases/1.31.x/announcing-1.31.2/)）。その前のパッチである1.31.1は9月21日に公開されました。[リリース告知](https://istio.io/latest/news/releases/1.31.x/announcing-1.31.1/)には、解決されていない`BackendTLSPolicy`のCA参照が、バックエンドへの平文接続にフォールバックするのを防ぐ修正が記載されています。

このガイドの新規インストール用コマンドでは1.31.2を使用しています。Istio 1.31が公開している Kubernetes のサポート範囲は1.32～1.37です。EKSの標準サポート対象は現在1.34～1.37です。標準サポート期間が重なるのは1.34～1.37であり、EKSの延長サポート対象バージョン（1.31～1.33）のうち、1.32と1.33もIstio 1.31のサポート範囲内です。インストール前に、[Istioのサポートマトリックス](https://istio.io/latest/docs/releases/supported-releases/)と[EKSのバージョンライフサイクル](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html)を再確認してください。

このレビュー時点で、Istio 1.30と1.29は引き続きサポートマトリックスに記載されています。1.29のサポート終了日は2026年10月12日（予定）と記載されています。インストールまたはアップグレードの前に、ステータスを確認してください。これらのブランチを使用している既存環境では、Envoyの脆弱性、BackendTLSPolicyのフェイルオープン、EnvoyFilterによるコントロールプレーンのサービス拒否を対象とする[ISTIO-SECURITY-2026-006](https://istio.io/latest/news/security/istio-security-2026-006/)への対応に、少なくとも1.30.4または1.29.7が必要です。10月15日に公開された[ISTIO-SECURITY-2026-007](https://istio.io/latest/news/security/istio-security-2026-007/)は、1.31.0～1.31.1、1.30.0～1.30.5、1.29.0～1.29.8に影響します。既知のCVEがないとマトリックスに記載されている最初のバージョンは、1.31.2、1.30.6、1.29.9です。Istio 1.28はサポート対象外です。Istio 1.31のチャートでは`https://blob.istio.io/istio-release/charts`を使用します。以前のGoogleホストのリポジトリには、今後新しいリリースは追加されません。

### 2026年9月の更新: 1.31.1、1.30.5、1.29.8 のパッチリリース

2026年9月21日、サポート対象の3つのブランチすべてにパッチリリースが公開されました: [1.31.1](https://istio.io/latest/news/releases/1.31.x/announcing-1.31.1/)、1.30.5、1.29.8。1.31.1には、セキュリティ修正[GHSA-qm8v-g4f9-qhjx](https://github.com/istio/istio/security/advisories/GHSA-qm8v-g4f9-qhjx)（CVSS 6.8、中程度）が含まれています。これは、`BackendTLSPolicy`のCA参照が解決できない場合に、サイドカープロキシで平文通信にフェイルオープンする問題です。その他の修正には、ambientモードのCNIノードエージェントで自動検出されたiptablesバックエンド（legacyまたはnft）がエージェントの再起動後に切り替わる問題、`AuthorizationPolicy`の数に応じてistiodのCPU使用量が増加する問題、リモートクラスターの認証情報をローテーションする際にambientマルチクラスター環境で発生するメモリリークが含まれます。新規インストール環境と既存の1.31環境は、1.31.1に更新してください。

## 目次

1. [本当に Service Mesh が必要ですか？](#do-you-really-need-a-service-mesh)
2. [インストールと初期設定](01-installation.md)
3. [基本概念](02-basic-concepts.md)
4. [アーキテクチャ](03-architecture.md)
5. [AWSとの統合](04-aws-integration.md)
6. [用語集](glossary.md)
7. [トラフィック管理](traffic-management/README.md)
8. [セキュリティ](security/README.md)
9. [可観測性](observability/README.md)
10. [レジリエンス](resilience/README.md)
11. [応用編](advanced/README.md)
12. [トラブルシューティング](troubleshooting/common-errors.md)
13. [ベストプラクティス](best-practices.md)
14. [代替手段の比較](comparison/README.md)

## Istioとは？

Istioは、マイクロサービスの接続、保護、制御、可観測性を実現するオープンソースのサービスメッシュプラットフォームです。複雑なマイクロサービスアーキテクチャにおけるサービス間通信を管理し、トラフィック制御、セキュリティ、可観測性を提供します。

### Service Mesh の概念

<div align="center"><img src="https://istio.io/latest/img/service-mesh.svg" alt="Istio Service Mesh" width="800"></div>

サービスメッシュは、マイクロサービス間の通信を管理するインフラストラクチャ層です。IstioはEnvoyサイドカーとambientモード（ノードレベルのztunnelと、必要に応じたL7 waypoint）をサポートしています。プロキシはメッシュに参加しているトラフィックを処理します。対象から除外されたトラフィックやサポートされていないプロトコルは、その対象範囲外です。これにより、アプリケーションコードを変更することなく、次の機能を利用できます。

* **トラフィックルーティング**: インテリジェントルーティング、ロードバランシング、カナリアデプロイ
* **セキュリティ**: mTLSの自動化、認証、認可
* **可観測性**: メトリクス、ログ、分散トレース
* **レジリエンス**: サーキットブレーカー、リトライ、タイムアウト

### 実践例

<p align="center"><img src="https://istio.io/latest/docs/examples/bookinfo/noistio.svg" alt="Istioを使用しないアプリケーション"><br><em>Istioを使用しないアプリケーション</em></p>

<p align="center"><img src="https://istio.io/latest/docs/examples/bookinfo/withistio.svg" alt="Istioを使用するアプリケーション"><br><em>Istioを使用するアプリケーション - 各サービスにサイドカーとしてデプロイされたEnvoy Proxy</em></p>

これらのBookinfoの図はサイドカーモードを示しています。自動インジェクションでは、オプトインしたNamespaceまたはワークロードで新しく作成されたPodにのみEnvoyが追加されます。ambientモードではサイドカーをインジェクションしません。

## 本当に Service Mesh が必要ですか？

以下のサービス数のしきい値とチェックリストのスコアは、検討のための目安であり、Istioの要件ではありません。セキュリティ上の必要性があれば、小規模なメッシュにも導入する価値があります。判断図では同じ目安を例示しています。

サービスメッシュは強力なツールですが、あらゆる状況に適しているわけではありません。導入前に慎重に検討する必要があります。

### 判断フロー

![サービスメッシュ導入の判断フロー: マイクロサービスアーキテクチャ、10以上のサービス、複雑なトラフィック・セキュリティ・可観測性の要件、運用リソースを順に確認し、メッシュを推奨、不要、代替策、または慎重な検討のいずれかに導く。](../../.gitbook/assets/en-service-mesh-istio-overview-0.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-0.html)

### Service Mesh が必要な場合 ✅

#### 1. 複雑なマイクロサービス環境

![メッシュを使わずに4つのサービス間でmTLS、リトライ、ログ記録を個別に設定する場合と、同じ4つのサービス間の通信をService Meshが自動的に処理・制御する場合を並べて比較した図。](../../.gitbook/assets/en-service-mesh-istio-overview-1.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-1.html)

**推奨基準**:

* ✅ マイクロサービスが10個以上ある
* ✅ サービス間通信（East-Westトラフィック）が頻繁に発生する
* ✅ 複数のプログラミング言語を使用している（ポリグロット環境）
* ✅ 複数のチームがそれぞれ独立してサービスを開発している

#### 2. ゼロトラストセキュリティの要件

**Service Mesh が提供する機能**:

* サービス間のmTLS暗号化の自動化
* SPIFFEベースのID管理
* きめ細かな認証・認可ポリシー
* mTLSが強制されている場合のメッシュトラフィックの暗号化。mTLSの自動化だけでは平文クライアントは拒否されません

**代替策なしでは実現が難しいこと**:

* 各サービスでセキュリティロジックを重複して実装すること
* 証明書を手動で管理する複雑さ
* セキュリティポリシーの不統一

#### 3. 高度なトラフィック管理

```yaml
# Canary Deployment (Traffic Distribution)
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: reviews
spec:
  hosts:
  - reviews
  http:
  - route:
    - destination:
        host: reviews
        subset: v1
      weight: 90
    - destination:
        host: reviews
        subset: v2
      weight: 10  # Only 10% to new version
```

**必要となる状況**:

* カナリアデプロイ、A/Bテスト
* ヘッダーまたはパスに基づくルーティング
* トラフィックミラーリング（シャドーテスト）
* フォールトインジェクション（カオスエンジニアリング）
* サーキットブレーカー、リトライ、タイムアウト

#### 4. 可観測性の統合

**Service Mesh の利点**:

* アプリケーションコードを変更せずにメトリクスを自動収集
* プロキシが生成するトレーススパン。リクエストを関連付けるには、アプリケーション側でトレースヘッダーを伝播させる必要があります
* 統一されたログ形式
* サービストポロジーの可視化（Kiali）

### Service Mesh が不要な場合 ❌

#### 1. シンプルなアーキテクチャ

![ロードバランサー（Ingress Controller）を経由して単一のモノリシックアプリケーションとそのデータベースにユーザーリクエストが届く図。サービスメッシュがなくても、Ingress Controllerで十分なシンプルな構成。](../../.gitbook/assets/en-service-mesh-istio-overview-2.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-2.html)

**代わりに使用するもの**:

* 保守されている Kubernetes Gateway API または Ingress Controller
* シンプルなロードバランサー
* アプリケーションレベルでの実装

#### 2. マイクロサービスが少ない（10未満）

**運用負荷が利点を上回る場合**:

* Service Mesh の運用の複雑さ > 得られる利点
* サービスが5～10個なら手動で管理できる
* CNIがNetworkPolicyを適用する場合、L3/L4の分離にはNetworkPolicyを使用できます。ただし、mTLSやHTTP認可は提供されません

**代替策**:

```yaml
# L3/L4 ingress isolation; requires a NetworkPolicy-capable CNI
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-backend
spec:
  podSelector:
    matchLabels:
      app: backend
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: frontend
```

#### 3. 運用リソースが不十分

**Service Mesh の運用に必要なもの**:

* Istio/Envoyの専門知識
* コントロールプレーンの監視と管理
* アップグレードとパッチの管理
* トラブルシューティング能力（デバッグの複雑さが増します）

**チームに必要な準備**:

* Service Mesh の専門家が少なくとも1～2人いる
* 継続的な学習と更新情報の把握
* 十分なテスト環境

#### 4. パフォーマンスが極めて重要な場合

**Service Mesh のオーバーヘッド**:

実際のワークロードを代表するトラフィック、プロキシ設定、テレメトリー設定を用いて、レイテンシー、CPU、メモリを測定してください。[公式のパフォーマンスページ](https://istio.io/latest/docs/ops/deployment/performance-and-scalability/)には、Istio 1.24のベンチマークが掲載されています。これらの過去の測定結果は、他のバージョンやワークロードでの性能を保証するものではありません。

**検討する代替策**:

* ambientモード（共有L4プロキシ。削減効果はトラフィックやwaypointの導入状況によって異なります）
* CNIベースのソリューション（Cilium）
* アプリケーションレベルの最適化

### 代替ソリューションの比較

| 機能                       | Service Mesh                                 | CNI (Cilium)    | Ingress Controller | アプリケーションレベル      |
| -------------------------- | -------------------------------------------- | --------------- | ------------------ | ------------------------ |
| **L7トラフィック管理**     | ✅ フルサポート                               | ⚠️ 限定的       | ⚠️ Ingressのみ     | ✅ 可能                   |
| **mTLSの自動化**           | ✅ フルサポート                               | ⚠️ 相互認証と暗号化は別機能      | ❌ 非対応           | ❌ 手動で実装             |
| **分散トレース**           | ⚠️ トレースコンテキストの伝播が必要           | ❌ 非対応        | ❌ 非対応           | ⚠️ 手動で実装             |
| **L3/L4ポリシー**          | ✅ 対応                                       | ✅ フルサポート  | ❌ 非対応           | ❌ 非対応                 |
| **運用の複雑さ**           | 🔴 高い                                       | 🟡 中程度       | 🟢 低い             | 🟡 中程度                |
| **リソースオーバーヘッド** | <p>🔴 高い（サイドカー）<br>🟢 低い（Ambient）</p> | 🟢 低い          | 🟢 低い             | 🟢 なし                  |
| **適した規模**             | 要件による                                     | あらゆる規模     | 小規模              | 小規模                   |

### CNIベースのソリューション（Cilium）

CiliumはeBPFを基盤として、**ネットワークレベル**の多くの機能を提供します。

![IstioのL7プロキシベースのサービスメッシュとCiliumのeBPFカーネルレベルのCNIを比較し、複雑なL7ロジックにはサービスメッシュ、ポリシーとパフォーマンスにはCilium、大企業では両方を利用するシナリオを示した図。](../../.gitbook/assets/en-service-mesh-istio-overview-3.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-3.html)

**Ciliumのほうが適している場合**:

* 主な目的がL3/L4ネットワークポリシーである
* 必要なポリシーや暗号化の設定で測定したパフォーマンスが、ワークロードの要件を満たす
* サポートされている機能が要件を満たす既存のCiliumデプロイメントを再利用できる
* 主な要件がネットワークポリシーと可観測性である。Ciliumのアウトオブバンド相互認証でペイロードの機密性を確保するには、別途WireGuard/IPsecによる暗号化が必要です

Cilium 1.20.1では、`encryption.type: ztunnel`で選択する、独立した[ztunnel透過暗号化ベータ版](https://github.com/cilium/cilium/blob/v1.20.1/Documentation/security/network/encryption-ztunnel.rst)も提供されています。これはNamespace単位の参加設定によるTCPワークロードのmTLSを提供します。両方のエンドポイントが参加している必要があります。ClusterMeshとホストネットワークを使用するPodは対象外です。また、リリース済みのガイドでは、HBONEポート15008を対象とする場合を除き、この経路では通常のL4ポリシーが機能しないと警告しています。これは、独自のCAとブートストラップ要件を持つ、別個のデプロイメント方式です。

この図ではCNIの役割を強調していますが、CiliumにはL7のEnvoy機能もあります。コンポーネントの数と運用コストは、選択したモードによって異なります。

**参考資料**: [Ciliumドキュメント](../../networking/cilium/README.md)

### 判断チェックリスト

導入前に、次の質問に答えてください。

**アーキテクチャ**:

* [ ] マイクロサービスが10個以上ありますか？
* [ ] サービス間通信は複雑ですか？
* [ ] 複数のプログラミング言語を使用していますか？

**セキュリティ**:

* [ ] ゼロトラストのセキュリティモデルが必要ですか？
* [ ] サービス間のmTLS暗号化は必須ですか？
* [ ] きめ細かなアクセス制御が必要ですか？

**トラフィック管理**:

* [ ] カナリアデプロイやA/Bテストが必要ですか？
* [ ] 高度なルーティングルールが必要ですか？
* [ ] 多数のサービスでサーキットブレーカーやリトライが必要ですか？

**可観測性**:

* [ ] 分散トレースは必須ですか？
* [ ] メトリクスを一元的に収集する必要がありますか？
* [ ] サービストポロジーを可視化する必要がありますか？

**運用**:

* [ ] Service Mesh の専門家がいますか？
* [ ] 運用の複雑さに対応できますか？
* [ ] リソースのオーバーヘッドを許容できますか？

**結果**:

* ✅ 10個以上チェック: Service Mesh を強く推奨
* 🟡 5～9個チェック: 慎重な評価が必要です。小規模から始めてください（Ambient Modeを推奨）
* ❌ 4個以下チェック: 代替ソリューション（CNI、Ingress、アプリケーションレベル）を検討してください

### 段階的な導入戦略

Service Mesh が必要だと判断した場合は、段階的に導入してください。

![検証を各段階のゲートとし、可観測性のみのメトリクス収集から、mTLSセキュリティ、カナリアトラフィック管理へと進み、最終的に高度な機能をすべて導入する4段階の展開。](../../.gitbook/assets/en-service-mesh-istio-overview-4.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-4.html)

**推奨する順序**:

1. **パイロットプロジェクト**（1～2個のNamespace）
2. **まず可観測性を導入**（メトリクス、ログ、トレース）
3. **セキュリティを適用**（mTLS PERMISSIVE → STRICT）
4. **トラフィック管理**（VirtualService、DestinationRule）
5. **全社へ拡大**

### 主な機能

1.  **トラフィック管理**

    VirtualServiceでルートを選択し、DestinationRuleでサブセットと宛先トラフィックポリシーを定義します。

    * インテリジェントルーティングとロードバランシング
    * A/Bテスト、カナリアデプロイ、ブルーグリーンデプロイ
    * サーキットブレーカー、リトライ、タイムアウトの制御
    * トラフィックミラーリングとフォールトインジェクション
2.  **セキュリティ**

    <div align="center"><img src="https://istio.io/latest/docs/concepts/security/arch-sec.svg" alt="セキュリティアーキテクチャ" width="600"></div>

    * サービス間のmTLS暗号化の自動化
    * 強力な認証と認可
    * きめ細かなアクセス制御ポリシー
    * ネットワーク分離とセキュリティポリシー
3.  **可観測性**

    <div align="center"><img src="https://istio.io/latest/docs/tasks/observability/kiali/kiali-graph.png" alt="Kialiのサービスグラフ" width="700"></div>

    * プロキシのメトリクスと、設定可能なアクセスログおよびトレース
    * Prometheus、Grafana、Jaeger、Kialiとの統合
    * サービストポロジーの可視化
    * リアルタイムのトラフィック監視
4. **レジリエンス**
   * サーキットブレーカーパターン
   * レート制限
   * 外れ値検出
   * ゾーンを考慮したルーティング

### Istioのアーキテクチャ

<div align="center"><img src="https://istio.io/latest/docs/ops/deployment/architecture/arch.svg" alt="Istioのアーキテクチャ" width="700"></div>

Istioはコントロールプレーンとデータプレーンで構成されます。

![Istioのコントロールプレーンとデータプレーン: istiodのPilotがルーティング設定をプッシュし、Citadelが各PodのEnvoyサイドカーに証明書を発行します。Envoyはアプリケーションのリクエストをインターセプトし、mTLSで暗号化されたトラフィックを交換します。](../../.gitbook/assets/en-service-mesh-istio-overview-5.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-5.html)

**コントロールプレーン（istiod）**:

* サービスディスカバリーとプロキシ設定（以前はPilot）
* 認証局とID管理（以前はCitadel）
* 設定の検証。Galleyは廃止された単独コンポーネントであり、現在の独立したサービスではありません

**データプレーン**:

* **サイドカーモード**: メッシュに参加しているPodごとにEnvoyを配置
* **ambientモード**: L4セキュリティ用のztunnelをノードごとに配置し、L7処理用のwaypointプロキシは必要に応じて配置

### Amazon EKS で Istio を使う利点

1. **マイクロサービスを簡単に管理**
   * アプリケーションコードを変更せずにトラフィックを管理
   * 宣言的な設定によってポリシーを一貫して適用
   * Kubernetes Native APIを使用
2. **セキュリティを強化**
   * サービス間の暗号化を自動化
   * EKS Pod IdentityまたはIRSAを通じてAWS APIにアクセス。IstioのワークロードIDは引き続きサービスアカウントベースです
   * きめ細かな権限管理
3. **可観測性を向上**
   * Amazon CloudWatchとの統合
   * AWS X-Rayによる分散トレース
   * 詳細なメトリクスとログ
4. **AWSサービスとの統合**
   * Application Load Balancer（ALB）との統合
   * AWS Certificate Manager（ACM）との統合
   * Amazon EBS CSI Driverとの互換性

### はじめに

[Gateway APIガイド](https://istio.io/latest/docs/tasks/traffic-management/ingress/gateway-api/)

Istioを初めて使用する場合は、次の順にドキュメントを読んでください。

1. [**インストールと初期設定**](01-installation.md): EKSクラスターにIstioをインストール
2. [**基本概念**](02-basic-concepts.md): Istioの主要な概念を理解
3. [**トラフィック管理**](traffic-management/README.md): Gateway、VirtualService、DestinationRuleについて学習
4. [**セキュリティ**](security/README.md): mTLS、認証、認可を設定
5. [**可観測性**](observability/README.md): メトリクス、ログ、トレースを収集
6. [**ベストプラクティス**](best-practices.md): 本番環境向けの推奨事項

### ハンズオンの例

ここに示すルーティング設定を利用するには、対応するServiceとDestinationRuleのサブセット（`v1`/`v2`）が必要です。トラフィック管理の章を参照してください。

各セクションには、実行可能なYAMLの例が含まれています。すべての例はクリックしてコピーできる形式で記載されています。

```yaml
# Example VirtualService
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: reviews
spec:
  hosts:
  - reviews
  http:
  - route:
    - destination:
        host: reviews
        subset: v1
```

### 参考資料

* [Istio公式ドキュメント](https://istio.io/latest/docs/)
* [Istio GitHub](https://github.com/istio/istio)
* [IstioのEKSプラットフォーム向けガイダンス](https://istio.io/latest/docs/setup/platform-setup/amazon-eks/)
* [Istioコミュニティ](https://istio.io/latest/get-involved/)


* [トレースとアプリケーションによるヘッダー伝播](https://istio.io/latest/docs/tasks/observability/distributed-tracing/overview/)
* [Kubernetes NetworkPolicyの機能](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
* [Ciliumの相互認証](https://docs.cilium.io/en/stable/network/servicemesh/mutual-authentication/mutual-authentication/)

### クイズ

この章で学んだことを確認するために、次のクイズに挑戦してください。

* [トラフィック管理クイズ](../../quizzes/service-mesh/istio/traffic-management.md)
* [セキュリティクイズ](../../quizzes/service-mesh/istio/security.md)
* [可観測性クイズ](../../quizzes/service-mesh/istio/observability.md)
* [レジリエンスクイズ](../../quizzes/service-mesh/istio/resilience.md)
* [応用編クイズ](../../quizzes/service-mesh/istio/advanced.md)
