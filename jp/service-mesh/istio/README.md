# Istio

> **最終更新日**: 2026年12月19日

Amazon EKS で Istio Service Mesh を活用するための実践ガイドです。

### 2026年12月の更新: 1.32.1、1.31.5、1.30.9 のパッチリリース

2026年12月2日、サポート対象の3つのブランチすべてでパッチリリースが公開されました。[1.32.1](https://istio.io/news/releases/1.32.x/announcing-1.32.1/)、[1.31.5](https://istio.io/news/releases/1.31.x/announcing-1.31.5/)、[1.30.9](https://istio.io/news/releases/1.30.x/announcing-1.30.9/)です。1.32.0 が11月9日に GA となって以来、初めてのパッチリリースです。アップグレード前に各ブランチのリリース告知で修正内容を確認してください。このガイドの新規インストール用コマンドと例は、引き続き1.31を対象としています。

### 2026年11月の更新: Istio 1.32.0 リリース

**Istio 1.32.0** は2026年11月9日に GA となりました（[リリースノート](https://istio.io/latest/news/releases/1.32.x/announcing-1.32/)、[GitHub リリース](https://github.com/istio/istio/releases/tag/1.32.0)）。その前には、10月22日に1.32.0-beta.0、10月28日から11月6日にかけて rc.0 から rc.2 が公開されました。同じ週の11月6日には、サポート対象のブランチ向けにパッチリリース [1.31.4](https://istio.io/news/releases/1.31.x/announcing-1.31.4/) と1.30.8も公開されました。新しいマイナーバージョンが GA になると、Istio のサポートポリシーでは旧ブランチのサポート終了が近づくため、インストールまたはアップグレードの前に、1.32がサポートする Kubernetes のバージョン範囲と各ブランチのステータスを[サポートマトリクス](https://istio.io/latest/docs/releases/supported-releases/)で確認してください。このガイドの新規インストール用コマンドと例は、引き続き1.31を対象としています。

### 2026年10月のセキュリティ更新: 1.31.3、1.30.7、1.29.10

2026年10月22日、[ISTIO-SECURITY-2026-008](https://istio.io/latest/news/security/istio-security-2026-008/)（CVE-2026-111943）に対応するセキュリティパッチがリリースされました。対象は **1.31.3**、**1.30.7**、**1.29.10** です。1.29は2026年10月15日にサポート終了となっていたため、1.29.10は例外的なリリースです。2026年10月20日、eMudhraの中間CA証明書8件の秘密鍵が漏えいし、侵害されたことが明らかになりました。Envoy、Go、ztunnelは Certificate Transparency を強制しないため、これらの鍵を保有する者は、Istioイメージに同梱された公開CAバンドルによって信頼される任意のドメイン向けに証明書を発行できる可能性がありました。このパッチでは、侵害された中間証明書をイメージのCAバンドルから削除し、1.30/1.31の istiod、`istioctl`、`pilot-agent` を Go 1.26.10 でビルドします（これにより、侵害された鍵を含む証明書チェーンが拒否されます）。また、ztunnel の `rustls-webpki` も更新されます。システムのCAバンドルを信頼する設定は影響を受ける可能性があります。たとえば、`caCertificates` が設定されていない `tls.mode: SIMPLE` の `DestinationRule` や、`RequestAuthentication` の `jwksUri` による取得などが該当します。Istio自体のメッシュ mTLS 証明書は影響を受けません。Istio 1.32.0-beta.0 も同日に公開されました。

### 2026年10月のレビュー: サポート対象リリース

Istio 1.31.0 は GA となっており、[リリース告知](https://istio.io/latest/news/releases/1.31.x/announcing-1.31/)は2026年8月31日に公開されました。10月のレビュー時点での最新パッチは、10月22日に公開された **1.31.3** でした（上記の「2026年10月のセキュリティ更新」を参照）。2026年12月19日時点での最新1.31パッチは、12月17日に公開された **1.31.6** です。10月15日に公開された1.31.2パッチには、[ISTIO-SECURITY-2026-007](https://istio.io/latest/news/security/istio-security-2026-007/) のセキュリティ修正が含まれています（[リリース告知](https://istio.io/latest/news/releases/1.31.x/announcing-1.31.2/)）。それ以前のパッチ1.31.1は9月21日に公開されました。その[リリース告知](https://istio.io/latest/news/releases/1.31.x/announcing-1.31.1/)には、解決できない `BackendTLSPolicy` のCA参照が、バックエンドへの平文接続にフォールバックするのを防ぐ修正が記載されています。

[インストールガイド](01-installation.md)の新規インストール用コマンドでは、2026年12月17日に公開され、[ISTIO-SECURITY-2026-011](https://istio.io/news/security/istio-security-2026-011/) の修正を含む1.32.2を使用しています。他の章では引き続き、レビュー時点の1.31を基準として説明しています。Istio 1.32.0 が正式にサポートする Kubernetes のバージョンは1.33～1.37です。現在、EKS の標準サポートは1.35～1.37、延長サポートは1.32～1.34を対象としているため、標準サポートとの重複範囲は1.35～1.37であり、延長サポート対象の1.33と1.34も Istio 1.32のサポート範囲に含まれます。インストール前に、[Istio サポートマトリクス](https://istio.io/latest/docs/releases/supported-releases/)と[EKS バージョンのライフサイクル](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html)を再確認してください。

2026年12月19日時点で、[サポートマトリクス](https://istio.io/latest/docs/releases/supported-releases/)にサポート対象として記載されているのは1.31と1.32のみです。1.29は2026年10月15日、1.30は2026年12月17日にサポート終了となりました（最新の1.30パッチは、同日に公開された1.30.10です）。これらのブランチからのアップグレードを計画してください。引き続き使用する既存インストールには、少なくとも [ISTIO-SECURITY-2026-006](https://istio.io/latest/news/security/istio-security-2026-006/) に対応する1.30.4または1.29.7が必要です。このセキュリティ更新では、Envoyの脆弱性、BackendTLSPolicyのフェイルオープン、EnvoyFilterによるコントロールプレーンのサービス拒否が扱われています。10月15日に公開された [ISTIO-SECURITY-2026-007](https://istio.io/latest/news/security/istio-security-2026-007/) は、1.31.0～1.31.1、1.30.0～1.30.5、1.29.0～1.29.8に影響します。当時、既知のCVEがないバージョンとしてマトリクスに初めて掲載されたのは1.31.2、1.30.6、1.29.9でした。2026年12月19日時点では、1.32.2以降、1.31.6以降、1.30.10以降が掲載されています。Istio 1.28はサポート対象外です。Istio 1.31のチャートは `https://blob.istio.io/istio-release/charts` を使用します。以前の Google ホスト型リポジトリには、今後新しいリリースは追加されません。

### 2026年9月の更新: 1.31.1、1.30.5、1.29.8 のパッチリリース

2026年9月21日、サポート対象の3つのブランチすべてでパッチリリースが公開されました。[1.31.1](https://istio.io/latest/news/releases/1.31.x/announcing-1.31.1/)、1.30.5、1.29.8です。1.31.1には、セキュリティ修正 [GHSA-qm8v-g4f9-qhjx](https://github.com/istio/istio/security/advisories/GHSA-qm8v-g4f9-qhjx)（CVSS 6.8、中程度）が含まれています。これは、CA参照を解決できない場合に、`BackendTLSPolicy` がサイドカープロキシで平文接続にフェイルオープンする問題です。その他の修正には、ambientモードのCNIノードエージェントで、自動検出される iptables バックエンド（legacy と nft）がエージェントの再起動ごとに切り替わる問題、`AuthorizationPolicies` の数に応じて istiod のCPU使用率が増加する問題、リモートクラスターの認証情報をローテーションすると ambient マルチクラスター構成でメモリリークが発生する問題への対応が含まれています。新規インストールと既存の1.31インストールは、1.31.1に更新してください。

## 目次

1. [本当に Service Mesh が必要ですか？](#do-you-really-need-a-service-mesh)
2. [インストールと初期設定](01-installation.md)
3. [基本概念](02-basic-concepts.md)
4. [アーキテクチャ](03-architecture.md)
5. [AWS との統合](04-aws-integration.md)
6. [用語集](glossary.md)
7. [トラフィック管理](traffic-management/README.md)
8. [セキュリティ](security/README.md)
9. [可観測性](observability/README.md)
10. [レジリエンス](resilience/README.md)
11. [応用編](advanced/README.md)
12. [トラブルシューティング](troubleshooting/common-errors.md)
13. [ベストプラクティス](best-practices.md)
14. [代替手段の比較](comparison/README.md)

## Istio とは？

Istio は、マイクロサービスの接続、保護、制御、可観測性を実現するオープンソースの Service Mesh プラットフォームです。複雑なマイクロサービスアーキテクチャにおけるサービス間の通信を管理し、トラフィック制御、セキュリティ、可観測性を提供します。

### Service Mesh の概念

<div align="center"><img src="https://istio.io/latest/img/service-mesh.svg" alt="Istio Service Mesh" width="800"></div>

Service Mesh は、マイクロサービス間の通信を管理するインフラストラクチャ層です。Istio は Envoy サイドカーと ambient モード（ノードレベルの ztunnel と、必要に応じて配置する L7 waypoint）をサポートしています。プロキシはメッシュに参加しているトラフィックを処理します。対象外のトラフィックとサポートされていないプロトコルは、その対象に含まれません。これにより、アプリケーションコードを変更せずに次の機能を利用できます。

* **トラフィックルーティング**: インテリジェントなルーティング、負荷分散、Canary デプロイ
* **セキュリティ**: 自動 mTLS、認証、認可
* **可観測性**: メトリクス、ログ、分散トレーシング
* **レジリエンス**: サーキットブレーカー、リトライ、タイムアウト

### 実践的な使用例

<p align="center"><img src="https://istio.io/latest/docs/examples/bookinfo/noistio.svg" alt="Application without Istio"><br><em>Istio を使用しないアプリケーション</em></p>

<p align="center"><img src="https://istio.io/latest/docs/examples/bookinfo/withistio.svg" alt="Application with Istio"><br><em>Istio を使用するアプリケーション - Envoy Proxy を各サービスのサイドカーとしてデプロイ</em></p>

これらの Bookinfo の図は、サイドカーモードを示しています。自動インジェクションでは、オプトインした名前空間またはワークロードで新たに作成される Pod のみに Envoy が追加されます。ambient モードではサイドカーはインジェクションされません。

## 本当に Service Mesh が必要ですか？

以下に示すサービス数のしきい値とチェックリストのスコアは、検討のための目安であり、Istio の要件ではありません。セキュリティ上の必要性があれば、小規模なメッシュを導入する理由にもなります。判断フローの図では、同じく目安となるしきい値を使用しています。

Service Mesh は強力なツールですが、あらゆる状況に適しているわけではありません。導入前に慎重に検討する必要があります。

### 判断フロー

![Service Mesh の導入判断フロー。マイクロサービスアーキテクチャ、サービス数10以上、複雑なトラフィック・セキュリティ・可観測性のニーズ、運用リソースの順に確認し、メッシュを推奨、不要、代替手段、または慎重な検討のいずれかを判断する。](../../.gitbook/assets/en-service-mesh-istio-overview-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-0.html)

### Service Mesh が必要な場合 ✅

#### 1. 複雑なマイクロサービス環境

![4つのサービスがメッシュなしで mTLS、リトライ、ログ記録を個別に連携する場合と、Service Mesh が同じ4つのサービス間の通信を自動的に処理・制御する場合の比較。](../../.gitbook/assets/en-service-mesh-istio-overview-1.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-1.html)

**推奨基準**:

* ✅ マイクロサービスが10個以上ある
* ✅ サービス間通信（East-West トラフィック）が頻繁に行われる
* ✅ 複数のプログラミング言語を使用している（ポリグロット）
* ✅ 複数のチームがそれぞれ独立してサービスを開発している

#### 2. ゼロトラストセキュリティ要件

**Service Mesh が提供するもの**:

* サービス間の mTLS 暗号化を自動化
* SPIFFE ベースのアイデンティティ管理
* きめ細かな認証・認可ポリシー
* mTLS が強制されている場合のメッシュトラフィックの暗号化。自動 mTLS だけでは平文クライアントは拒否されない

**代替手段では実現が難しいこと**:

* 各サービスにセキュリティロジックを重複して実装すること
* 手動での証明書管理の複雑さ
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

**必要となる場面**:

* Canary デプロイ、A/B テスト
* ヘッダーまたはパスに基づくルーティング
* トラフィックミラーリング（シャドーテスト）
* フォールトインジェクション（カオスエンジニアリング）
* サーキットブレーカー、リトライ、タイムアウト

#### 4. 統合された可観測性

**Service Mesh の利点**:

* アプリケーションコードを変更せずにメトリクスを自動収集
* プロキシがトレーススパンを生成。リクエストを関連付けるには、アプリケーションがトレースヘッダーを伝播する必要があります
* ログ形式の統一
* サービストポロジーの可視化（Kiali）

### Service Mesh が不要な場合 ❌

#### 1. シンプルなアーキテクチャ

![ロードバランサー（Ingress Controller）を通ったユーザーリクエストが、単一のモノリシックアプリケーションとそのデータベースに到達する。Service Mesh を導入しなくても Ingress Controller で十分なシンプルな構成。](../../.gitbook/assets/en-service-mesh-istio-overview-2.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-2.html)

**代わりに使用するもの**:

* メンテナンスされている Kubernetes Gateway API または Ingress Controller
* シンプルなロードバランサー
* アプリケーションレベルでの実装

#### 2. マイクロサービスが少ない（10個未満）

**運用上の負担の方が大きい**:

* Service Mesh の運用の複雑さが、得られるメリットを上回る
* 5～10個のサービスであれば、手動で管理できる
* CNI が適用する NetworkPolicy で L3/L4 の分離を実現できますが、mTLS や HTTP 認可は提供されません

**代替手段**:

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

#### 3. 運用リソースが不足している

**Service Mesh の運用要件**:

* Istio/Envoy の専門知識
* Control Plane の監視と管理
* アップグレードとパッチの管理
* トラブルシューティング能力（デバッグの複雑さが増す）

**チームに必要な準備**:

* Service Mesh の専門家が少なくとも1～2人いる
* 継続的な学習と更新情報の追跡
* 十分なテスト環境

#### 4. パフォーマンスが極めて重要な場合

**Service Mesh のオーバーヘッド**:

実際のワークロードを代表するトラフィック、プロキシ設定、テレメトリ設定を用いて、レイテンシ、CPU、メモリを測定してください。[公式のパフォーマンスページ](https://istio.io/latest/docs/ops/deployment/performance-and-scalability/)には Istio 1.24 のベンチマークが記載されていますが、これらの過去の測定結果は、他のバージョンやワークロードでの性能を保証するものではありません。

**検討する代替手段**:

* ambient モード（共有 L4 プロキシ。削減効果はトラフィックと waypoint の配置によって異なります）
* CNI ベースのソリューション（Cilium）
* アプリケーションレベルでの最適化

### 代替ソリューションの比較

| 機能                    | Service Mesh                                 | CNI (Cilium)    | Ingress Controller | アプリケーションレベル                |
| -------------------------- | -------------------------------------------- | --------------- | ------------------ | ------------------------ |
| **L7 トラフィック管理**  | ✅ フルサポート                               | ⚠️ 限定的      | ⚠️ Ingress のみ    | ✅ 可能               |
| **mTLS の自動化**        | ✅ フルサポート                               | ⚠️ 相互認証と暗号化は別機能      | ❌ 非対応    | ❌ 手動で実装  |
| **分散トレーシング**     | ⚠️ トレースコンテキストの伝播が必要                                  | ❌ 非対応 | ❌ 非対応    | ⚠️ 手動で実装 |
| **L3/L4 ポリシー**         | ✅ 対応                                  | ✅ フルサポート  | ❌ 非対応    | ❌ 非対応          |
| **運用の複雑さ** | 🔴 高い                                      | 🟡 中程度       | 🟢 低い             | 🟡 中程度                |
| **リソースのオーバーヘッド** | <p>🔴 大きい（サイドカー）<br>🟢 小さい（ambient）</p> | 🟢 小さい          | 🟢 小さい             | 🟢 なし                  |
| **適した規模**         | 要件による                                 | あらゆる規模      | 小規模        | 小規模              |

### CNI ベースのソリューション（Cilium）

Cilium は eBPF を基盤として、**ネットワークレベル**で多くの機能を提供します。

![Istio の L7 プロキシベースの Service Mesh と、Cilium の eBPF カーネルレベルの CNI の比較。複雑な L7 ロジックには Service Mesh、ポリシーとパフォーマンスを重視する場合には Cilium、大規模企業では両方を使用する場合があることを示す。](../../.gitbook/assets/en-service-mesh-istio-overview-3.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-3.html)

**Cilium がより適している場合**:

* 主な目的が L3/L4 ネットワークポリシーである
* 必要なポリシーや暗号化の設定で測定したパフォーマンスが、ワークロードの要件を満たす
* 既存の Cilium デプロイメントが要件を満たす機能をサポートしており、それを再利用できる
* 主なニーズがネットワークポリシーと可観測性である。Cilium の帯域外相互認証では、ペイロードの機密性を確保するために、別途 WireGuard/IPsec による暗号化が必要です

Cilium 1.20.1 には、独立した[ztunnel 透過暗号化のベータ版](https://github.com/cilium/cilium/blob/v1.20.1/Documentation/security/network/encryption-ztunnel.rst)も用意されています。これは `encryption.type: ztunnel` で選択します。名前空間への登録を用いたTCPワークロードの mTLS を提供し、通信する両方のエンドポイントを登録する必要があります。ClusterMesh とホストネットワークを使用する Pod は対象外です。また、公開済みのガイドでは、HBONE ポート15008を対象とする場合を除き、通常の L4 ポリシーはこの経路では機能しないと警告しています。これは、独自のCAとブートストラップ要件を持つ、別個のデプロイメント方式です。

この図ではCNIの役割を強調していますが、Cilium には L7 の Envoy 機能もあります。コンポーネント数と運用コストは、選択するモードによって異なります。

**参考資料**: [Cilium ドキュメント](../../networking/cilium/README.md)

### 判断チェックリスト

導入前に次の質問に回答してください。

**アーキテクチャ**:

* [ ] マイクロサービスが10個以上ありますか？
* [ ] サービス間通信は複雑ですか？
* [ ] 複数のプログラミング言語を使用していますか？

**セキュリティ**:

* [ ] ゼロトラストセキュリティモデルが必要ですか？
* [ ] サービス間の mTLS 暗号化は必須ですか？
* [ ] きめ細かなアクセス制御が必要ですか？

**トラフィック管理**:

* [ ] Canary デプロイや A/B テストが必要ですか？
* [ ] 高度なルーティングルールが必要ですか？
* [ ] 多くのサービスでサーキットブレーカーやリトライが必要ですか？

**可観測性**:

* [ ] 分散トレーシングは必須ですか？
* [ ] メトリクスを統合して収集する必要がありますか？
* [ ] サービストポロジーを可視化する必要がありますか？

**運用**:

* [ ] Service Mesh の専門家がいますか？
* [ ] 運用の複雑さに対応できますか？
* [ ] リソースのオーバーヘッドを許容できますか？

**結果**:

* ✅ 10個以上にチェックが付いた場合: Service Mesh を強く推奨
* 🟡 5～9個にチェックが付いた場合: 慎重な評価が必要です。小規模に開始してください（Ambient Mode を推奨）
* ❌ 4個以下にチェックが付いた場合: 代替ソリューション（CNI、Ingress、アプリケーションレベル）を検討してください

### 段階的な導入戦略

Service Mesh が必要だと判断した場合は、段階的に導入してください。

![検証を各段階の条件とする4段階の展開。可観測性のみのメトリクス収集から始め、mTLS セキュリティ、Canary トラフィック管理へと進み、最後に高度な機能をすべて導入する。](../../.gitbook/assets/en-service-mesh-istio-overview-4.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-4.html)

**推奨する順序**:

1. **パイロットプロジェクト**（1～2個の名前空間）
2. **まずは可観測性**（メトリクス、ログ、トレース）
3. **セキュリティの適用**（mTLS PERMISSIVE → STRICT）
4. **トラフィック管理**（VirtualService、DestinationRule）
5. **全社規模に拡大**

### 主な機能

1.  **トラフィック管理**

    VirtualService がルートを選択し、DestinationRule がサブセットと宛先トラフィックポリシーを定義します。

    * インテリジェントなルーティングと負荷分散
    * A/B テスト、Canary デプロイ、Blue/Green デプロイ
    * サーキットブレーカー、リトライ、タイムアウト制御
    * トラフィックミラーリングとフォールトインジェクション
2.  **セキュリティ**

    <div align="center"><img src="https://istio.io/latest/docs/concepts/security/arch-sec.svg" alt="Security Architecture" width="600"></div>

    * サービス間の mTLS 暗号化を自動化
    * 強力な認証と認可
    * きめ細かなアクセス制御ポリシー
    * ネットワーク分離とセキュリティポリシー
3.  **可観測性**

    <div align="center"><img src="https://istio.io/latest/docs/tasks/observability/kiali/kiali-graph.png" alt="Kiali Service Graph" width="700"></div>

    * プロキシメトリクス、設定可能なアクセスログとトレーシング
    * Prometheus、Grafana、Jaeger、Kiali との統合
    * サービストポロジーの可視化
    * リアルタイムのトラフィック監視
4. **レジリエンス**
   * サーキットブレーカーパターン
   * レート制限
   * 異常ホスト検出
   * ゾーンを考慮したルーティング

### Istio のアーキテクチャ

<div align="center"><img src="https://istio.io/latest/docs/ops/deployment/architecture/arch.svg" alt="Istio Architecture" width="700"></div>

Istio は Control Plane と Data Plane で構成されています。

![Istio の Control Plane と Data Plane。istiod の Pilot がルーティング設定をプッシュし、Citadel が各 Pod の Envoy サイドカーに証明書を発行する。Envoy はアプリケーションリクエストをインターセプトし、mTLS で暗号化されたトラフィックをやり取りする。](../../.gitbook/assets/en-service-mesh-istio-overview-5.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-overview-5.html)

**Control Plane（istiod）**:

* サービスディスカバリーとプロキシ設定（旧称 Pilot）
* 認証局とアイデンティティ管理（旧称 Citadel）
* 設定の検証。Galley は独立したコンポーネントとしては廃止されており、現在の独立したサービスではありません

**Data Plane**:

* **サイドカーモード**: メッシュに参加する各 Pod に Envoy を配置
* **ambient モード**: L4 セキュリティ用の ztunnel を各ノードに配置し、L7 処理には必要に応じて waypoint プロキシを配置

### Amazon EKS で Istio を使用するメリット

1. **マイクロサービスの管理を容易に**
   * アプリケーションコードを変更せずにトラフィックを管理
   * 宣言的設定による一貫したポリシー適用
   * Kubernetes Native API を使用
2. **セキュリティの強化**
   * サービス間の暗号化を自動化
   * EKS Pod Identity または IRSA を使用して AWS API にアクセス。Istio のワークロードアイデンティティは引き続きサービスアカウントに基づきます
   * きめ細かな権限管理
3. **可観測性の向上**
   * Amazon CloudWatch との統合
   * AWS X-Ray による分散トレーシング
   * 詳細なメトリクスとログ
4. **AWS サービスとの統合**
   * Application Load Balancer（ALB）との統合
   * AWS Certificate Manager（ACM）との統合
   * Amazon EBS CSI Driver との互換性

### はじめに

[Gateway API ガイド](https://istio.io/latest/docs/tasks/traffic-management/ingress/gateway-api/)

Istio を初めて使う場合は、次の順番でドキュメントを読んでください。

1. [**インストールと初期設定**](01-installation.md): EKS クラスターに Istio をインストールする
2. [**基本概念**](02-basic-concepts.md): Istio の基本概念を理解する
3. [**トラフィック管理**](traffic-management/README.md): Gateway、VirtualService、DestinationRule を学ぶ
4. [**セキュリティ**](security/README.md): mTLS、認証、認可を設定する
5. [**可観測性**](observability/README.md): メトリクス、ログ、トレースを収集する
6. [**ベストプラクティス**](best-practices.md): 本番環境向けの推奨事項を確認する

### ハンズオンの例

以下のルーティング例を使用するには、対応する Services と DestinationRule のサブセット（`v1`/`v2`）が必要です。トラフィック管理の各章を参照してください。

各セクションには、動作する YAML の例が含まれています。すべての例は、クリックしてコピーできる形式になっています。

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

* [Istio 公式ドキュメント](https://istio.io/latest/docs/)
* [Istio GitHub](https://github.com/istio/istio)
* [Istio EKS プラットフォームガイダンス](https://istio.io/latest/docs/setup/platform-setup/amazon-eks/)
* [Istio コミュニティ](https://istio.io/latest/get-involved/)


* [トレーシングとアプリケーションによるヘッダー伝播](https://istio.io/latest/docs/tasks/observability/distributed-tracing/overview/)
* [Kubernetes NetworkPolicy の機能](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
* [Cilium の相互認証](https://docs.cilium.io/en/stable/network/servicemesh/mutual-authentication/mutual-authentication/)

### クイズ

この章で学んだ内容を確認するには、次のクイズに挑戦してください。

* [トラフィック管理クイズ](../../quizzes/service-mesh/istio/traffic-management.md)
* [セキュリティクイズ](../../quizzes/service-mesh/istio/security.md)
* [可観測性クイズ](../../quizzes/service-mesh/istio/observability.md)
* [レジリエンスクイズ](../../quizzes/service-mesh/istio/resilience.md)
* [応用クイズ](../../quizzes/service-mesh/istio/advanced.md)
