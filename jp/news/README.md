# ニュース
> **最終更新日**: 2026年11月30日

このページでは、Kubernetes、Amazon EKS、CNCFのニュースを受けて行われたドキュメントの変更を記録します。GitHub Actionsは毎週月曜日の09:00 KSTに更新を準備し、品質ゲートに合格するとPRを作成します。変更はレビュー、マージ、デプロイの後にサイトへ反映されます。

週のラベルはログの記録週を示すもので、元の公開日とは異なる場合があります。ここに記載するのは過去の記録です。現在のサポート状況、セキュリティパッチ、運用要件については、リンク先のガイドや公式情報を確認してください。「該当するドキュメントなし」は、その時点で自動照合した結果を示します。

<!-- news-dashboard -->

<details class="news-log">
<summary>更新ログ全体を展開</summary>

## 更新ログ

- 2026-W49: [gitops/argocd/README.md](../gitops/argocd/README.md) — Argo CD v3.6.3/v3.5.9/v3.4.15のセキュリティパッチリリースを反映（7件のアドバイザリを修正、うち4件はHIGH：認証されていない単一のリクエストによるAPIサーバーのクラッシュ、create-with-upsertによるリポジトリの上書き、Helm chartのホームリンク経由の保存型XSS、ApplicationSetのdelete APIによる名前空間制限の回避。Helmのリリース名をテンプレートとして評価しなくなる、破壊的変更の可能性がある変更も含む） ([source](https://github.com/argoproj/argo-cd/releases/tag/v3.6.3))
- 2026-W49: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.38 Sneak Peekのブログ記事を反映（CRIを踏まえたcgroupドライバーの判断やPodレベルのリソースにおけるスワップ動作など、破壊的変更のプレビューを含む。Podレベルのリソース、kuberc、DRAのパーティション可能デバイスはStableへの昇格が見込まれる。EvictionRequest APIはAlpha。cgroup v1のサポート削除を進行中） ([source](https://kubernetes.io/blog/2026/11/23/kubernetes-v1-38-sneak-peek/))
- 2026-W49: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.37.3/v1.36.7/v1.35.11の通常のバグ修正パッチリリースを反映 ([source](https://github.com/kubernetes/kubernetes/releases/tag/v1.37.3))
- 2026-W49: [security/14-waf-edge-api-security.md](../security/14-waf-edge-api-security.md) · [networking/expert/09-edge-security-waf-ddos.md](../networking/expert/09-edge-security-waf-ddos.md) — AWS WAFの料金体系簡素化の発表を反映（2027-02-01から、保護対象リソース、検査対象トラフィック、保護レベルの3つの要素に基づく課金となり、Web ACL単位、ルール単位、ルールグループのサブスクリプション、容量ティアの料金に代わる） ([source](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-waf-introduces-simplified-pricing/))
- 2026-W49: [security/14-waf-edge-api-security.md](../security/14-waf-edge-api-security.md) — LLM、MCP、A2Aのエンドポイントを自動検出して保護するAWS WAFの発表を反映（AI Securityマネージドルールグループ、Amazon Bedrock Guardrailsによるコンテンツ検査、API Gateway API Portal経由のシャドウAPI検出） ([source](https://aws.amazon.com/about-aws/whats-new/2026/11/waf-ai-endpoint-discovery-protection/))
- 2026-W49: [observability/tracing/03-opentelemetry.md](../observability/tracing/03-opentelemetry.md) — Amazon CloudWatchが追加料金なしでAWSサービスメトリクスに基本的なOpenTelemetryエンリッチメントを提供することを反映（リソース属性を追加、PromQLでクエリ可能、デフォルトで有効） ([source](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-cloudwatch-opentelemetry-enrichment/))
- 2026-W49: [service-mesh/linkerd/README.md](../service-mesh/linkerd/README.md) — Linkerd edge-26.11.3リリースを反映（destination-controllerでのフェデレーションエンドポイントとServer削除時の墓標に関する修正、不正なアノテーションポートへの警告、Go 1.26.11） ([source](https://github.com/linkerd/linkerd2/releases/tag/edge-26.11.3))
- 2026-W49: 該当するドキュメントなし — Envoy向けElastic Load Balancingが一般提供（GA）開始。専用EC2インスタンス上でオープンソースのEnvoyプロキシを実行する新しいロードバランサータイプで、Envoy/OSのCVEパッチを自動適用する。Kubernetesのingressや、セルフマネージドEnvoyからの移行に適しており、14のリージョンで利用可能 ([source](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available))
- 2026-W47: [service-mesh/istio/README.md](../service-mesh/istio/README.md) — Istio 1.32.0のGAリリースを反映（同じ週にリリースされた1.31.4/1.30.8のパッチリリースも含む） ([source](https://istio.io/latest/news/releases/1.32.x/announcing-1.32/))
- 2026-W47: [eks-auto-mode/README.md](../eks-auto-mode/README.md) · [autoscaling/02-karpenter.md](../autoscaling/02-karpenter.md) — EKS Auto ModeとKarpenterでNVIDIA GPUおよびEFAのDynamic Resource Allocation（DRA）をサポートする発表を反映（KarpenterではすべてのKubernetesバージョン、Auto Modeでは1.36以降） ([source](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-eks-auto-mode-karpenter-dra/))
- 2026-W47: [eks-auto-mode/README.md](../eks-auto-mode/README.md) — EKS Auto ModeでPod用セキュリティグループをサポートする発表を反映（別個のノードプールを用意せずにPod単位のネットワーク分離が可能） ([source](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-eks-auto-mode-security-groups-for-pods/))
- 2026-W47: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Amazon EKS Provisioned Control Planeの4XL/8XLティアでetcdデータベースの容量が16 GBから24 GBに拡大したことを反映（EKS 1.34以降。既存クラスターは自動的にアップグレード） ([source](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-eks-provisioned-control-plane-larger-etcd-database/))
- 2026-W47: [autoscaling/02-karpenter.md](../autoscaling/02-karpenter.md) — Karpenter v1.15.2のパッチリリースを反映（DRAインスタンスタイプのメタデータのみ：g7/g7e NVIDIA GPUのメタデータを追加、EFAのメタデータ対象を29から302のインスタンスタイプに拡大、Go 1.26.11） ([source](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.2))
- 2026-W47: 該当するドキュメントなし — AWS Nitro Sandboxesが登場。Nitro Hypervisorが管理する軽量VMで、Amazon EKSのPod、ECSのタスク、VM（内部で実行されるAIエージェントを含む）をハードウェアレベルで分離する ([source](https://aws.amazon.com/about-aws/whats-new/2026/11/nitro-sandboxes-eks-ecs-ec2/))
- 2026-W47: [security/03-pod-security-standards.md](../security/03-pod-security-standards.md) — AWS Batch on Amazon EKSがLinux capabilities、seccompプロファイル、Podレベルの設定など、Kubernetesのセキュリティコンテキストをサポートしたことを反映（Pod Security Standardsのrestrictedプロファイルを適用するクラスターでジョブを実行可能） ([source](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-batch-eks-security-context/))
- 2026-W47: 該当するドキュメントなし — PostgreSQL OperatorのCloudNativePGがCNCFのインキュベーションプロジェクトに昇格 ([source](https://www.cncf.io/blog/2026/11/10/cloudnativepg-becomes-a-cncf-incubating-project/))
- 2026-W47: 該当するドキュメントなし — Rayワークロード向けKubernetes OperatorのKubeRayがCNCFに寄贈されると発表 ([source](https://www.cncf.io/blog/2026/11/10/donating-kuberay-to-cncf/))
- 2026-W46: [gitops/argocd/README.md](../gitops/argocd/README.md) — Argo CD v3.6.0のGAリリース（ApplicationSetのプログレッシブ同期に関するメトリクス/条件、設定可能なDexのストレージ/TLS設定など）と、その後2026-11-04にリリースされたバグ修正パッチv3.6.1を反映 ([source](https://github.com/argoproj/argo-cd/releases/tag/v3.6.0))
- 2026-W46: [gitops/argocd/README.md](../gitops/argocd/README.md) — Argo CD v3.5.7/v3.4.13/v3.3.19のバグ修正パッチリリースを反映 ([source](https://github.com/argoproj/argo-cd/releases/tag/v3.5.7))
- 2026-W46: [eks/13-eks-capabilities.md](../eks/13-eks-capabilities.md) · [gitops/argocd/README.md](../gitops/argocd/README.md) — Argo CD向けEKS CapabilityでArgo CD Notificationsがサポートされたことを反映（Slack、Amazon SQS、EventBridgeなど16のサービスに対応。IAM Capability Role認証とSecrets Managerの認証情報参照を利用） ([source](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-eks-argo-cd-notifications/))
- 2026-W46: [observability/metrics/01-prometheus.md](../observability/metrics/01-prometheus.md) — Prometheus 3.16.0のリリースを反映（平滑化/アンカー付きベクトルセレクターがStableに昇格、実験的なクエリコスト推定と実行制限、実験的な`integral()`関数、AgentモードのメタデータWALレコード） ([source](https://github.com/prometheus/prometheus/releases/tag/v3.16.0))
- 2026-W46: [networking/cilium/README.md](../networking/cilium/README.md) — Cilium 1.21.0-pre.4のプレリリースを反映（BGP unnumberedピアリング、デフォルトで有効になったBPF masquerading、Gateway APIのフロントエンドmTLSとリスナーのTLSバージョン設定、マルチプールResource IPAM、Gateway API Inference Extension） ([source](https://github.com/cilium/cilium/releases/tag/v1.21.0-pre.4))
- 2026-W46: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.38.0-beta.0のプレリリースを反映（v1.38初のベータ版。GAは2026-12-16を予定） ([source](https://github.com/kubernetes/kubernetes/releases/tag/v1.38.0-beta.0))
- 2026-W45: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.37.2/v1.36.6/v1.35.10/v1.34.13のパッチリリースを反映（Go 1.26.10では、侵害されたeMudhra中間CA証明書が信頼されなくなる。v1.34.13は1.34系列の最終パッチで、同系列は2026-10-27にEOLを迎えた） ([source](https://github.com/kubernetes/kubernetes/releases/tag/v1.37.2))
- 2026-W45: [service-mesh/istio/README.md](../service-mesh/istio/README.md) — Istio 1.32.0-rc.0/rc.1のリリース候補が公開（ドキュメントでは、後のGAレビューを通じて1.32.0のRCサイクルをすでに扱っている） ([source](https://github.com/istio/istio/releases/tag/1.32.0-rc.0))
- 2026-W45: [service-mesh/linkerd/README.md](../service-mesh/linkerd/README.md) — Linkerd edge-26.10.2リリースを反映（GOAWAYを回避するためpolicy-controllerのgRPC HTTP/2接続ウィンドウを拡大、tap API serverのクライアントTLSを修正、proxy v2.372.0、Go 1.26.9、proxy-init v2.4.11/CNI plugin v1.7.1） ([source](https://github.com/linkerd/linkerd2/releases/tag/edge-26.10.2))
- 2026-W45: 該当するドキュメントなし — KubernetesブログでWorkload Conformance Working Groupを発表（Kubernetes上で実行時にワークロードがどう振る舞うかを定める共通標準） ([source](https://kubernetes.io/blog/2026/10/27/announcing-workload-conformance-wg/))
- 2026-W45: 該当するドキュメントなし — Kubernetesブログの特集で、AI ConformanceがWorking GroupからSIG Architectureのサブプロジェクトに移行 ([source](https://kubernetes.io/blog/2026/10/29/sig-arch-ai-conformance-2026/))
- 2026-W44: [service-mesh/istio/README.md](../service-mesh/istio/README.md) — Istio 1.31.3/1.30.7/1.29.10のセキュリティパッチリリースを反映（ISTIO-SECURITY-2026-008、CVE-2026-111943：侵害されたeMudhra中間CA証明書を信頼しないように変更。1.29.10はEOL後の例外的なリリース） ([source](https://istio.io/latest/news/security/istio-security-2026-008/))
- 2026-W44: [networking/cilium/README.md](../networking/cilium/README.md) — Cilium 1.20.4/1.19.10/1.18.16の臨時セキュリティパッチリリースを反映（CVE-2026-111943。Go 1.26.10では侵害されたeMudhra中間CA証明書が信頼されなくなる） ([source](https://github.com/cilium/cilium/releases/tag/v1.20.4))
- 2026-W44: [gitops/argocd/README.md](../gitops/argocd/README.md) — Argo CD v3.5.6/v3.4.12/v3.3.17のバグ修正パッチリリースと、侵害されたeMudhra CA証明書への信頼を削除するセキュリティ修正を含むv3.3.18を反映 ([source](https://github.com/argoproj/argo-cd/releases/tag/v3.3.18))
- 2026-W44: [gitops/argocd/README.md](../gitops/argocd/README.md) — Argo CD v3.6.0-rc4のリリース候補を反映 ([source](https://github.com/argoproj/argo-cd/releases/tag/v3.6.0-rc4))
- 2026-W44: [autoscaling/02-karpenter.md](../autoscaling/02-karpenter.md) — Karpenter v1.15.1のパッチとv1.14.2/v1.14.3/v1.9.3のLTSパッチリリースを反映（バグ修正。すべての系列がGo 1.26.10に移行し、侵害されたeMudhra中間CA証明書を信頼しなくなる） ([source](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.1))
- 2026-W44: [observability/tracing/03-opentelemetry.md](../observability/tracing/03-opentelemetry.md) — OpenTelemetry CollectorでAIエージェントのテレメトリをフィルタリングして削減する、CNCFブログのガイドを反映 ([source](https://www.cncf.io/blog/2026/10/22/filtering-and-reducing-ai-agent-telemetry-with-the-opentelemetry-collector/))
- 2026-W44: 該当するドキュメントなし — Amazon EMR on EKSのEMR料金（vCPU時間単位およびGB時間単位）が30%引き下げ。基盤となるEKSの料金は変更なし ([source](https://aws.amazon.com/about-aws/whats-new/2026/10/emr-eks-reduces-emr-charge-30-percent/))
- 2026-W44: 該当するドキュメントなし — AIワークロードがKubernetesオートスケーリングをどう変えているかを扱うCNCFブログ ([source](https://www.cncf.io/blog/2026/10/19/how-ai-workloads-are-reshaping-kubernetes-autoscaling/))
- 2026-W43: [service-mesh/istio/README.md](../service-mesh/istio/README.md) — Istio 1.31.2/1.30.6/1.29.9のパッチリリースが公開（ISTIO-SECURITY-2026-007のセキュリティパッチを含む。先行レビューにより、ドキュメントにはすでに反映済み） ([source](https://istio.io/news/releases/1.31.x/announcing-1.31.2/))
- 2026-W43: [networking/cilium/README.md](../networking/cilium/README.md) — Cilium 1.20.3/1.19.9/1.18.15のパッチリリースを反映（conntrack GCや`nodeSelector`を含むCNPの処理などのバグを修正） ([source](https://github.com/cilium/cilium/releases/tag/v1.20.3))
- 2026-W43: [gitops/argocd/README.md](../gitops/argocd/README.md) — Argo CD v3.5.5/v3.4.11/v3.3.16のバグ修正パッチリリースを反映 ([source](https://github.com/argoproj/argo-cd/releases/tag/v3.5.5))
- 2026-W43: [gitops/argocd/README.md](../gitops/argocd/README.md) — Argo CD v3.6.0-rc3のリリース候補を反映 ([source](https://github.com/argoproj/argo-cd/releases/tag/v3.6.0-rc3))
- 2026-W43: [security/14-waf-edge-api-security.md](../security/14-waf-edge-api-security.md) — CloudFront VPC originsのデュアルスタック（IPv6）対応の発表を反映 ([source](https://aws.amazon.com/about-aws/whats-new/2026/10/cloudfront-vpc-origin-dualstack/))
- 2026-W43: [blockchain/01-fundamentals.md](../blockchain/01-fundamentals.md) — AWS Blockchain Snapshotsの提供開始を反映（Ethereum/Solanaノードのブートストラップ用に、事前同期済みスナップショットを無料で提供） ([source](https://aws.amazon.com/about-aws/whats-new/2026/10/blockchain-snapshots-node-bootstrapping/))
- 2026-W43: [security/01-kyverno-policy-management.md](../security/01-kyverno-policy-management.md) — Kyverno向けNirmata Runtimeを紹介するCNCFブログを反映（eBPF/LSMによるカーネルレベルのランタイムポリシー適用） ([source](https://www.cncf.io/blog/2026/10/15/extending-kubernetes-policy-enforcement-to-runtime-security-for-ai-workloads/))
- 2026-W43: [observability/tracing/03-opentelemetry.md](../observability/tracing/03-opentelemetry.md) — Software Carbon Intensity（SCI）をOpenTelemetryのセマンティック規約として扱うCNCFブログの提案を反映 ([source](https://www.cncf.io/blog/2026/10/15/carbon-as-a-first-class-signal-bringing-software-carbon-intensity-to-opentelemetry/))
- 2026-W43: 該当するドキュメントなし — Headlampを使ってKueue管理下のJobのアドミッション状態を追跡する、Kubernetesブログの記事 ([source](https://kubernetes.io/blog/2026/10/14/tracing-kueue-admission-with-headlamp/))
- 2026-W42: [autoscaling/02-karpenter.md](../autoscaling/02-karpenter.md) — Karpenter v1.15.0のリリースを反映（再起動に対応した、任意の中断としてのノード修復、KubeletConfigurationでのCEL、より広範なDRAサポートなど）
- 2026-W42: [gitops/argocd/README.md](../gitops/argocd/README.md) — Argo CD v3.5.4/v3.4.10/v3.3.15のセキュリティパッチリリースを反映（repo-serverでのコマンド実行、CVE-2026-77459を含む4件のCRITICAL問題を修正）
- 2026-W42: [kernel/01-container-primitives.md](../kernel/01-container-primitives.md) — cgroup v1の非推奨化状況に関するKubernetesブログの情報を反映（v1.35から`failCgroupV1`のデフォルト値は`true`）
- 2026-W42: 該当するドキュメントなし — NVMe SSDを搭載したノードスワップを使ってKubernetesワークロードをスケーリング（v1.34でGA）するKubernetesブログの記事 ([source](https://kubernetes.io/blog/2026/10/05/scaling-kubernetes-workloads-with-node-swap/))
- 2026-W42: 該当するドキュメントなし — MesheryがCNCFのインキュベーションプロジェクトに昇格 ([source](https://www.cncf.io/blog/2026/10/07/meshery-becomes-a-cncf-incubating-project/))
- 2026-W42: 該当するドキュメントなし — AWS BatchがAmazon EKSのアクセスエントリー認証に対応 ([source](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-batch-access-entries/))
- 2026-W41: [eks/08-eks-upgrades.md](../eks/08-eks-upgrades.md) — Amazon EKSとEKS DistroでのKubernetes 1.37サポートを反映（Metrics APIがGA、DRAデバイスタイントがGA、HPAのゼロへのスケールがBeta）
- 2026-W41: [gitops/argocd/README.md](../gitops/argocd/README.md) — Argo CD 4.0のビジョン策定開始とArgoCon North America 2026のニュースを反映
- 2026-W41: [observability/tracing/03-opentelemetry.md](../observability/tracing/03-opentelemetry.md) — OTel、Kafka、Flinkを基盤とするAtlassianのインシデント検出システム再構築を反映（CNCFブログ）
- 2026-W41: 該当するドキュメントなし — Amazon ECSが、ブルー/グリーン、線形、カナリアのデプロイにAmazon VPC Latticeのサポートを追加 ([source](https://aws.amazon.com/about-aws/whats-new/2026/10/amazon-ecs-vpc-lattice-blue-green-deployments))
- 2026-W41: 該当するドキュメントなし — Amazon Managed GrafanaでGrafana 13.2のワークスペースを作成可能に ([source](https://aws.amazon.com/about-aws/whats-new/2026/09/amazon-managed-grafana-now-supports-creating-grafana-13-2-workspaces))
- 2026-W41: 該当するドキュメントなし — Grafana Tempo 3.1のリリース（新しいKafka機能、TraceQLメトリクスの更新、トレースの秘匿化など） ([source](https://grafana.com/blog/tempo-3-1-release-all-the-latest-features))
- 2026-W41: 該当するドキュメントなし — 「ゲートではなくガードレール：プラットフォームチームにおけるポリシーの再考」を扱うCNCFブログ ([source](https://www.cncf.io/blog/2026/10/01/guardrails-not-gates-rethinking-policy-in-platform-teams/))
- 2026-W40: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.37.1/v1.36.5/v1.35.9/v1.34.12のパッチリリースと、v1.37 PVCの`Unused`条件（Beta）に関するブログ記事を反映
- 2026-W40: [service-mesh/istio/README.md](../service-mesh/istio/README.md) — Istio 1.31.1/1.30.5/1.29.8のパッチリリースを反映（BackendTLSPolicyのフェイルオープンに関するセキュリティ修正GHSA-qm8v-g4f9-qhjxを含む）
- 2026-W40: [eks/04-eks-storage-part1.md](../eks/04-eks-storage-part1.md) — EFS CSI driverのマウントオプション注入脆弱性CVE-2026-6437を反映（v3.0.1で修正）
- 2026-W40: [ai-ml/08-llm-gateway.md](../ai-ml/08-llm-gateway.md) — Amazon SageMaker HyperPod Inference Gatewayの提供開始を反映（EKSマネージドアドオン、GPUを考慮したルーティング）
- 2026-W40: 該当するドキュメントなし — Amazon EMR on EKSがIPv6のAmazon EKSクラスターに対応 ([source](https://aws.amazon.com/about-aws/whats-new/2026/09/amazon-emr-eks-ipv6-support))
- 2026-W40: 該当するドキュメントなし — Spark Connectを使ってAmazon EMR on EKSでインタラクティブなワークロードを実行 ([source](https://aws.amazon.com/about-aws/whats-new/2026/09/emr-eks-spark-connect-interactive/))
- 2026-W40: 該当するドキュメントなし — Amazon CloudWatch Omniが一般提供開始（AIを主軸とするオブザーバビリティ体験、OpenTelemetryとの相互運用性） ([source](https://aws.amazon.com/about-aws/whats-new/2026/09/amazon-cloudwatch-omni-ai/))
- 2026-W39: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.37の3つの機能を詳しく解説する情報を反映（Memory QoS Beta、Pod-Level Resource Managers Beta、emptyDirの権限とバインドマウントのオプション）
- 2026-W39: [networking/cilium/README.md](../networking/cilium/README.md) — Cilium 1.20.2/1.19.8/1.18.14のパッチリリースと、1.20の機能を振り返るCNCFブログを反映
- 2026-W39: [gitops/argocd/README.md](../gitops/argocd/README.md) — Argo CD v3.5.3/v3.4.9のパッチリリースとv3.6.0-rc1を反映
- 2026-W39: 該当するドキュメントなし — KubernetesのCSI Changed Block Tracking（CBT）APIがBetaに昇格。Alphaとの違いを説明するKubernetesブログの記事 ([source](https://kubernetes.io/blog/2026/09/14/csi-changed-block-tracking-beta/))
- 2026-W39: 該当するドキュメントなし — AWS Resilience Hubに3つの新機能が追加（名前空間内でEKSラベルに基づいてサービスリソースを検出する機能を含む） ([source](https://aws.amazon.com/about-aws/whats-new/2026/09/resilience-hub-eks-dependency-policy/))
- 2026-W38: [core/08-scheduling-preemption-eviction.md](../core/08-scheduling-preemption-eviction.md) — Kubernetes v1.37のPodインプレースリサイズ時のスケジューラープリエンプション（Alpha）と、Workload-Aware Schedulingの進展（Workload/PodGroupがBeta、CompositePodGroup API）を反映
- 2026-W38: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.37のNodeライフサイクル条件を反映（ドレイン、メンテナンス、グレースフルシャットダウン用の既知の条件を5つ追加）
- 2026-W38: [observability/metrics/01-prometheus.md](../observability/metrics/01-prometheus.md) — Kubernetes v1.37のコンポーネントメトリクスでPrometheusネイティブヒストグラムが使えることを反映（Beta、デフォルトで有効）
- 2026-W38: [networking/cilium/README.md](../networking/cilium/README.md) — Cilium 1.21.0-pre.2のプレリリースを反映（Gateway APIのセッション永続化、AWSマネージドプレフィックスリスト、デフォルトで有効なBPF masquerading）
- 2026-W38: 該当するドキュメントなし — KarmadaがCNCFのGraduatedプロジェクトに昇格 ([source](https://www.cncf.io/announcements/2026/09/07/cloud-native-computing-foundation-announces-karmada-graduation/))
- 2026-W38: 該当するドキュメントなし — 再現可能な3つの障害シナリオから得たガイダンスを紹介する、Kubernetesの災害復旧に関するCNCFブログ ([source](https://www.cncf.io/blog/2026/09/10/kubernetes-disaster-recovery-guidance-from-three-reproducible-failure-scenarios/))
- 2026-W38: 該当するドキュメントなし — AWS GovCloud (US)でAWS Private CA EKSアドオンとConnector for ADが利用可能に ([source](https://aws.amazon.com/about-aws/whats-new/2026/09/private-ca-eks-addon-ad-govcloud/))
- 2026-W36: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.37「Garhwal」リリースを反映（Pod証明書/ClusterTrustBundlesがStable、Metrics APIがGA、kube-dnsとIPVSモードの非推奨化など）
- 2026-W36: [service-mesh/istio/README.md](../service-mesh/istio/README.md) — Istio 1.30.4/1.29.7のセキュリティパッチリリースを反映（ISTIO-SECURITY-2026-006、EnvoyのCVE 13件）
- 2026-W36: [gitops/argocd/README.md](../gitops/argocd/README.md) — ArgoCD v3.5.2/v3.4.8のパッチリリースを反映
- 2026-W36: [service-mesh/linkerd/README.md](../service-mesh/linkerd/README.md) — Linkerd edge-26.8.4を反映（TLSRoute APIバージョンのネゴシエーションなど）
- 2026-W36: 該当するドキュメントなし — Amazon EKSがクラスターごとに最大10個の外部OIDC IDプロバイダーに対応 ([source](https://aws.amazon.com/about-aws/whats-new/2026/08/amazon-eks-multiple-oidc-providers))
- 2026-W36: 該当するドキュメントなし — 「スパイクの前にスケールする：KubernetesでのGPUワークロード向け予測的オートスケーリング」を扱うCNCFブログ ([source](https://www.cncf.io/blog/2026/08/28/scale-before-the-spike-predictive-autoscaling-for-gpu-workloads-on-kubernetes/))
- 2026-W36: 該当するドキュメントなし — Kubernetes上でAIファクトリーを構築する方法を扱うCNCFブログ ([source](https://www.cncf.io/blog/2026/08/27/building-an-ai-factory-on-kubernetes/))
- 2026-W35: [gitops/argocd/README.md](../gitops/argocd/README.md) — Amazon EKSマネージドのArgo CD capabilityで、カスタム設定（`argocd-cm` ConfigMap経由）がサポートされたことを反映
- 2026-W35: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.36.4/v1.35.8/v1.34.11のパッチリリースとv1.37.0-rc.1を反映
- 2026-W35: [networking/cilium/README.md](../networking/cilium/README.md) — Cilium 1.20.1/1.19.7/1.18.13のパッチリリースを反映
- 2026-W35: [autoscaling/02-karpenter.md](../autoscaling/02-karpenter.md) — Karpenter v1.14.1のパッチリリースを反映
- 2026-W35: [service-mesh/istio/README.md](../service-mesh/istio/README.md) — Istio 1.31.0-rc.0のリリースを反映（1.31がRC段階に移行）
- 2026-W35: [observability/tracing/03-opentelemetry.md](../observability/tracing/03-opentelemetry.md) — 遅いSQLクエリをOTelスパン由来のメトリクスに変換するCNCFブログのガイドを反映
- 2026-W35: 該当するドキュメントなし — Amazon EKSでライフサイクル管理を自動化した認証局（CA）のローテーションに対応 ([source](https://aws.amazon.com/about-aws/whats-new/2026/08/amazon-eks-certificate-authority-ca-rotation-automated-lifecycle-management))
- 2026-W35: 該当するドキュメントなし — KubeflowがCNCF内でGraduatedに昇格 ([source](https://www.cncf.io/announcements/2026/08/17/cncf-announces-kubeflows-graduation-solidifying-the-standard-for-cloud-native-ai-operations/))
- 2026-W34: [gitops/argocd/README.md](../gitops/argocd/README.md) — ArgoCD v3.5.0のGAリリースとv3.5.1/v3.4.7/v3.3.14のパッチリリースを反映
- 2026-W34: [service-mesh/istio/README.md](../service-mesh/istio/README.md) — Istio 1.31.0-beta.1のリリースを反映（1.31がベータ段階に移行）
- 2026-W34: [service-mesh/linkerd/README.md](../service-mesh/linkerd/README.md) — Linkerd edge-26.8.2を反映（Gateway API 1.5.1に対応、テスト済みの最大k8sバージョンは1.36）
- 2026-W34: 該当するドキュメントなし — Amazon EKSが高度なKubernetesコントロールプレーン設定パラメーター（scheduler/controller manager/API serverのチューニング）に対応 ([source](https://aws.amazon.com/about-aws/whats-new/2026/08/amazon-eks-control-plane-configuration-parameters))
- 2026-W34: 該当するドキュメントなし — Cloud Native BuildpacksがCNCFのGraduatedプロジェクトに昇格 ([source](https://www.cncf.io/announcements/2026/08/11/cncf-announces-graduation-of-cloud-native-buildpacks-advancing-the-standard-for-container-builds/))
- 2026-W34: 該当するドキュメントなし — KubeCon + CloudNativeCon North America 2026のスケジュールを発表。新たにAI Inference + Agenticトラックを追加 ([source](https://www.cncf.io/announcements/2026/08/10/cncf-reveals-kubecon-cloudnativecon-north-america-2026-schedule-adds-new-ai-inference-agentic-track/))
- 2026-W34: 該当するドキュメントなし — KubernetesのYAMLをKYAML形式で整形して出力する方法を紹介するKubernetesブログの記事 ([source](https://kubernetes.io/blog/2026/08/11/how-to-pretty-print-kubernetes-yaml-as-kyaml/))
- 2026-W33: [networking/04-gateway-api.md](../networking/04-gateway-api.md) — Gateway API v1.6を反映（TCPRoute/UDPRouteがStandard v1に昇格、チャネル固有の非推奨API提供方法の変更）
- 2026-W33: [gitops/argocd/README.md](../gitops/argocd/README.md) — ArgoCD v3.5.0のGAリリースを反映（Helm 4への移行、ソース完全性検証のAlpha機能、ApplicationSetの改善）
- 2026-W33: [networking/cilium/README.md](../networking/cilium/README.md) — Cilium 1.20.0のGAリリース（Gateway API v1.6.1、KCNP、マルチプールIPAMの移行）と1.21.0-pre.0を反映
- 2026-W33: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.37の先行紹介、Docs Freezeの開始、v1.38.0-alpha.0タグを反映
- 2026-W33: 該当するドキュメントなし — Amazon ECRがDocker pushで最大200 GBのイメージレイヤーに対応 ([source](https://aws.amazon.com/about-aws/whats-new/2026/08/amazon-ecr-image-layers/))
- 2026-W33: 該当するドキュメントなし — K8gbがCNCFのインキュベーションプロジェクトに昇格 ([source](https://www.cncf.io/announcements/2026/08/05/k8gb-becomes-a-cncf-incubating-project/))
- 2026-W33: 該当するドキュメントなし — OpenCost 1.121.0でKubernetesの推論コスト追跡機能を追加 ([source](https://www.cncf.io/blog/2026/08/05/opencost-1-121-0-first-of-a-kind-kubernetes-inference-cost-tracking/))
- 2026-W33: 該当するドキュメントなし — 「Kubernetes DRAはHAMiに取って代わるのか？」を扱うCNCFブログ ([source](https://www.cncf.io/blog/2026/08/07/does-kubernetes-dra-replace-hami/))
- 2026-W31: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.36.3/v1.35.7/v1.34.10のパッチリリースと、v1.37のCode Freeze開始を反映
- 2026-W31: [eks-auto-mode/README.md](../eks-auto-mode/README.md) — EKS Auto ModeのノードプールでEFAとEC2プレイスメントグループがサポートされたことを反映
- 2026-W31: [autoscaling/02-karpenter.md](../autoscaling/02-karpenter.md) — KarpenterのノードプールでEFAとEC2プレイスメントグループがサポートされたことを反映
- 2026-W31: [observability/metrics/01-prometheus.md](../observability/metrics/01-prometheus.md) — AMPの上限引き上げを反映（アクティブ系列15億、ワークスペースあたり20万ルール）
- 2026-W31: [observability/tracing/03-opentelemetry.md](../observability/tracing/03-opentelemetry.md) — OpenTelemetryがCNCFのGraduatedプロジェクトに昇格したことを反映
- 2026-W31: [networking/calico/README.md](../networking/calico/README.md) — Kubernetes上のVM向けTigera Calicoの提供開始を反映（eBPFベースのVMとコンテナの統合ネットワーク）
- 2026-W31: [networking/cilium/README.md](../networking/cilium/README.md) — Cilium 1.20.0-rc.1のリリース候補を反映
- 2026-W31: 該当するドキュメントなし — Confidential ContainersがCNCFのインキュベーションプロジェクトに昇格 ([source](https://www.cncf.io/blog/2026/07/22/confidential-containers-becomes-a-cncf-incubating-project/))
- 2026-W31: 該当するドキュメントなし — Kubernetes CSIドライバーでパストラバーサルのCVEが2件発見（CVE-2026-3864 NFS / CVE-2026-3865 SMB。csi-driver-nfs v4.13.1、csi-driver-smb v1.20.1で修正） ([source](https://www.sentinelone.com/blog/mount-here-read-there-twin-path-traversal-cves-in-kubernetes-storage/))
- 2026-W30: [networking/cilium/README.md](../networking/cilium/README.md) — Cilium 1.19.6/1.18.12/1.17.18のパッチリリースとCVE-2026-56743（ipBlock NetworkPolicyの問題）を反映
- 2026-W30: [service-mesh/istio/README.md](../service-mesh/istio/README.md) — Istio 1.30.3/1.29.6のパッチリリースを反映
- 2026-W30: [service-mesh/linkerd/README.md](../service-mesh/linkerd/README.md) — Linkerd edge-26.7.1を反映（未定義のサービスポートへのリクエストを拒否する、破壊的変更）
- 2026-W30: [eks-auto-mode/README.md](../eks-auto-mode/README.md) — EKS Auto ModeのARCゾーンシフト/自動シフト対応を反映
- 2026-W30: [ops/15-zonal-operations-guide.md](../ops/15-zonal-operations-guide.md) — EKS Auto ModeのARCゾーンシフト対応を反映
- 2026-W30: [autoscaling/02-karpenter.md](../autoscaling/02-karpenter.md) — 古い系列向けのKarpenterパッチリリース（v1.3.8–v1.11.3）を反映
- 2026-W30: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.37.0-beta.0とv1.37のリリーススケジュールを反映
- 2026-W30: [gitops/argocd/README.md](../gitops/argocd/README.md) — ArgoCon Japan 2026と、開催予定のArgo CD 3.5ロードマップセッションを反映
- 2026-W30: [observability/metrics/01-prometheus.md](../observability/metrics/01-prometheus.md) — カスタムメトリクスエクスポーターに関するKubernetesブログのガイドを反映
- 2026-W30: 該当するドキュメントなし — HAMiがCNCFのインキュベーションプロジェクトに昇格 ([source](https://www.cncf.io/blog/2026/07/15/hami-becomes-a-cncf-incubating-project/))
- 2026-W30: 該当するドキュメントなし — vLLMを使ってKubernetes上でセルフホスト型LLMを実行する方法を扱うCNCFブログ ([source](https://www.cncf.io/blog/2026/07/16/running-a-self-hosted-llm-in-kubernetes-with-vllm/))
- 2026-W29: [security/10-cert-manager.md](../security/10-cert-manager.md) — ACMがACMEプロトコルをサポートしたことを反映（ACMのパブリック証明書をcert-managerから利用可能に）
- 2026-W29: [observability/tracing/03-opentelemetry.md](../observability/tracing/03-opentelemetry.md) — AIエージェント向けのNGINX + OpenTelemetryによるネットワーク境界のオブザーバビリティパターンを反映
- 2026-W29: 該当するドキュメントなし — AIネイティブなワークロードに向けたプラットフォームエンジニアリングの進化を扱うCNCFブログ ([source](https://www.cncf.io/blog/2026/07/06/evolving-platform-engineering-for-ai-native-workloads/))
- 2026年7月11日: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — etcd v3.7.0リリース（RangeStreamなど）を反映
- 2026年7月11日: [eks-auto-mode/06-cost-management.md](../eks-auto-mode/06-cost-management.md) — EKS Auto ModeのGPU管理料金が最大60%引き下げられたことを反映
- 2026年7月11日: [autoscaling/02-karpenter.md](../autoscaling/02-karpenter.md) — Karpenter v1.14.0リリース（CapacityBuffers APIなど）を反映
- 2026年7月11日: [observability/metrics/04-cloudwatch-metrics.md](../observability/metrics/04-cloudwatch-metrics.md) — CloudWatch Application Signals Service Eventsを反映
- 2026年7月11日: [gitops/argocd/README.md](../gitops/argocd/README.md) — ArgoCD v3.4.5のパッチリリースを反映
- 2026年7月11日: 該当するドキュメントなし — ingress-nginxの廃止（2026年3月）に対応する方法を扱うCNCFブログ ([source](https://www.cncf.io/blog/2026/07/09/navigating-the-ingress-nginx-retirement/))
- 2026年7月11日: 該当するドキュメントなし — CNCFの「クラウドネイティブAIにおけるデータストレージ」ホワイトペーパーを公開 ([source](https://www.cncf.io/report-whitepaper/2026/07/08/the-cncf-data-storage-in-cloud-native-ai-white-paper/))
- 2026年7月11日: 該当するドキュメントなし — Amazon EMR on EKSがApache Sparkのトラブルシューティングエージェントに対応 ([source](https://aws.amazon.com/about-aws/whats-new/2026/07/amazon-emr-eks-spark-troubleshooting/))
- 2026年7月11日: 該当するドキュメントなし — AWS Systems Managerのハイブリッド/マルチクラウドノード料金を刷新（Advanced Instances Tierを廃止） ([source](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-systems-manager-multicloud-vm/))

</details>
