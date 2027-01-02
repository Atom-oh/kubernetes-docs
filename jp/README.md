> [韓国語版](https://www.atomai.click/kubernetes-docs/ko/)

# Kubernetes と Amazon EKS のトレーニングコンテンツ
[![GitBook](https://img.shields.io/static/v1?message=Documented%20on%20GitBook&logo=gitbook&logoColor=ffffff&label=%20&labelColor=5c5c5c&color=3F89A1)](https://www.gitbook.com/preview?utm_source=gitbook_readme_badge&utm_medium=organic&utm_campaign=preview_documentation&utm_content=link)

このリポジトリは、Linux とコンテナの基礎、Kubernetes と Amazon EKS、ネットワーキング、サービスメッシュ、ストレージ、データベース、データパイプライン、AI/ML、セキュリティと運用を網羅した包括的なクラウドガイドブックです。学習教材に加えて、実際の AWS 環境で測定したベンチマークデータ、トピックごとのクイズ、厳選したハンズオンラボも提供します。

## 学習教材とクイズ

このトレーニングコンテンツでは、学習教材とともに各トピックのクイズを提供します。クイズを通じて、学んだ内容を確認し、理解を深めることができます。各クイズの回答はトグル形式で非表示になっているため、回答を表示する前に、まず問題に取り組めます。

- [学習教材の目次](#table-of-contents) - トピック別の学習教材
- [クイズ集](./quizzes/README.md) - トピック別のクイズ
- [ガイドブックのロードマップ](./roadmap.md) - 学習マップ全体と推奨学習パス | [クイズ](./quizzes/roadmap-quiz.md)
- [LLM を活用した読み方](./llm-guide.md) - llms.txt、マニフェスト、MCP を使ってソース資料を探し、読む | [クイズ](./quizzes/llm-guide-quiz.md)

## 目次

### ニュース
- [週間ニュース](./news/README.md) - Kubernetes/EKS エコシステムの最新ニュースダイジェスト

### Linux とコンテナ
1. [Linux の基礎](./basics/01-linux-basics.md) | [クイズ](./quizzes/basics/01-linux-basics-quiz.md) | [ラボ](./labs/basics/01-linux-basics-lab.md)
2. [Linux 運用スキル](./basics/02-linux-advanced.md) | [クイズ](./quizzes/basics/02-linux-advanced-quiz.md) | [ラボ](./labs/basics/02-linux-advanced-lab.md)
3. [コンテナ技術](./basics/03-container-technology.md) | [クイズ](./quizzes/basics/03-container-technology-quiz.md) | [ラボ](./labs/basics/03-container-technology-lab.md)
4. [eBPF の基礎と実践的な活用](./basics/05-ebpf-fundamentals.md) | [クイズ](./quizzes/basics/05-ebpf-fundamentals-quiz.md)
5. [systemd の自動起動とファイルの出所に関する原則](./basics/07-systemd-autostart-file-origin.md) | [クイズ](./quizzes/basics/07-systemd-autostart-file-origin-quiz.md) | [ラボ](./labs/basics/07-systemd-autostart-file-origin-lab.md)

### Linux カーネル
1. [Linux カーネルの概要](./kernel/README.md)
2. [cat がファイルを読み込むときにカーネルが行う処理](./kernel/00-cat-system-calls.md) | [クイズ](./quizzes/kernel/00-cat-system-calls-quiz.md)
3. [コンテナを支えるカーネル機能](./kernel/01-container-primitives.md) | [クイズ](./quizzes/kernel/01-container-primitives-quiz.md)
4. [カーネルのネットワークスタック](./kernel/02-network-stack.md) | [クイズ](./quizzes/kernel/02-network-stack-quiz.md)
5. [EKS ノードのカーネルチューニング](./kernel/03-eks-node-tuning.md) | [クイズ](./quizzes/kernel/03-eks-node-tuning-quiz.md)
6. [カーネルを共有するコンテナ](./kernel/04-containers-share-kernel.md) | [クイズ](./quizzes/kernel/04-containers-share-kernel-quiz.md)
7. [ConfigMap ボリュームの更新とファイル参照の原則](./kernel/05-configmap-volume-file-reference.md) | [クイズ](./quizzes/kernel/05-configmap-volume-file-reference-quiz.md) | [ラボ](./labs/kernel/05-configmap-volume-file-reference-lab.md)
8. [インストール済みカーネルと実行中カーネルの原則](./kernel/06-installed-vs-running-kernel.md) | [クイズ](./quizzes/kernel/06-installed-vs-running-kernel-quiz.md) | [ラボ](./labs/kernel/06-installed-vs-running-kernel-lab.md)

### Kubernetes のコア概念
1. [Kubernetes 入門](./basics/04-kubernetes-introduction.md) | [クイズ](./quizzes/basics/04-kubernetes-introduction-quiz.md)
2. [クラスターアーキテクチャ](./core/01-cluster-architecture.md) | [クイズ](./quizzes/core/01-cluster-architecture-quiz.md)
3. [Pod とワークロード](./core/02-pods-and-workloads.md) | [クイズ](./quizzes/core/02-pods-and-workloads-quiz.md)
4. [Service とネットワーキング](./core/03-services-networking.md) | [クイズ](./quizzes/core/03-services-networking-quiz.md)
5. [ストレージ](./core/04-storage.md) | [クイズ](./quizzes/core/04-storage-quiz.md)
6. [設定](./core/05-configuration-secrets.md) | [クイズ](./quizzes/core/05-configuration-secrets-quiz.md)
7. [セキュリティ](./core/06-security.md) | [クイズ](./quizzes/core/06-security-quiz.md)
8. [ポリシー](./core/07-policies.md) | [クイズ](./quizzes/core/07-policies-quiz.md)
9. [スケジューリング、プリエンプション、エビクション](./core/08-scheduling-preemption-eviction.md) | [クイズ](./quizzes/core/08-scheduling-preemption-eviction-quiz.md) | [ラボ](./labs/core/08-scheduling-preemption-eviction-lab.md)
10. [クラスター管理](./core/09-cluster-administration.md) | [クイズ](./quizzes/core/09-cluster-administration-quiz.md)
11. [Kubernetes における Windows](./core/10-windows-in-kubernetes.md) | [クイズ](./quizzes/core/10-windows-in-kubernetes-quiz.md)
12. [Kubernetes の拡張](./core/11-extending-kubernetes.md) | [クイズ](./quizzes/core/11-extending-kubernetes-quiz.md)
13. カスタムスケジューラー
   - [第 1 部：カスタムスケジューラーの基礎](./scheduling/01-custom-scheduler-part1.md) | [クイズ](./quizzes/scheduling/02-custom-scheduler-part1-quiz.md)
   - [第 2 部：スケジューラーの拡張機能とフレームワーク](./scheduling/02-custom-scheduler-part2.md) | [クイズ](./quizzes/scheduling/02-custom-scheduler-part2-quiz.md)
   - [第 3 部：カスタムスケジューラーの実装例と監視](./scheduling/03-custom-scheduler-part3.md) | [クイズ](./quizzes/scheduling/02-custom-scheduler-part3-quiz.md)
14. オートスケーリング
   - [KEDA](./autoscaling/01-keda.md) | [クイズ](./quizzes/autoscaling/05-keda-quiz.md)
   - [Karpenter](./autoscaling/02-karpenter.md) | [クイズ](./quizzes/autoscaling/06-karpenter-quiz.md)
   - [Knative](./autoscaling/03-knative.md) | [クイズ](./quizzes/autoscaling/03-knative-quiz.md)
1. [測定に基づく CPU ターゲット追跡しきい値の設定](./autoscaling/04-cpu-target-tracking-threshold.md) | [クイズ](./quizzes/autoscaling/04-cpu-target-tracking-threshold-quiz.md)

### Amazon EKS
1. [EKS 入門](./eks/01-eks-introduction.md) | [クイズ](./quizzes/eks/01-eks-introduction-quiz.md)
2. EKS クラスターの作成
   - [第 1 部：前提条件](./eks/02-eks-cluster-creation-part1.md) | [クイズ](./quizzes/eks/02-eks-cluster-creation-part1-quiz.md)
   - [第 2 部：eksctl を使ったクラスターの作成](./eks/02-eks-cluster-creation-part2.md) | [クイズ](./quizzes/eks/02-eks-cluster-creation-part2-quiz.md)
   - [第 3 部：AWS Management Console と CLI を使ったクラスターの作成](./eks/02-eks-cluster-creation-part3.md) | [クイズ](./quizzes/eks/02-eks-cluster-creation-part3-quiz.md)
   - [第 4 部：Terraform と CDK を使ったクラスターの作成](./eks/02-eks-cluster-creation-part4.md) | [クイズ](./quizzes/eks/02-eks-cluster-creation-part4-quiz.md)
   - [第 5 部：クラスターへのアクセス、検証、アップグレード、削除](./eks/02-eks-cluster-creation-part5.md) | [クイズ](./quizzes/eks/02-eks-cluster-creation-part5-quiz.md)
3. EKS ネットワーキング
   - [第 1 部：基本概念と VPC 設定](./eks/03-eks-networking-part1.md) | [クイズ](./quizzes/eks/03-eks-networking-part1-quiz.md)
   - [第 2 部：Service、ロードバランシング、ネットワークポリシー](./eks/03-eks-networking-part2.md) | [クイズ](./quizzes/eks/03-eks-networking-part2-quiz.md)
   - [第 3 部：パフォーマンス最適化、トラブルシューティング、高度なユースケース](./eks/03-eks-networking-part3.md) | [クイズ](./quizzes/eks/03-eks-networking-part3-quiz.md)
4. EKS ストレージ
   - [第 1 部：基本概念、EBS、EFS](./eks/04-eks-storage-part1.md) | [クイズ](./quizzes/eks/04-eks-storage-part1-quiz.md)
   - [第 2 部：FSx for Lustre、S3、スナップショット、ボリューム拡張、パフォーマンス最適化](./eks/04-eks-storage-part2.md) | [クイズ](./quizzes/eks/04-eks-storage-part2-quiz.md)
   - [第 3 部：監視、トラブルシューティング、コスト最適化、セキュリティ](./eks/04-eks-storage-part3.md) | [クイズ](./quizzes/eks/04-eks-storage-part3-quiz.md)
5. [EKS セキュリティ](./eks/05-eks-security.md) | [クイズ](./quizzes/eks/05-eks-security-quiz.md)
   - [クラスターアクセス認証：IAM と Access Entries](./eks/05-eks-security-cluster-access.md) | [クイズ](./quizzes/eks/05-eks-security-cluster-access-quiz.md)
   - [IRSA と OIDC プロバイダー](./eks/05-eks-security-irsa-oidc.md) | [クイズ](./quizzes/eks/05-eks-security-irsa-oidc-quiz.md)
   - [EKS Pod Identity](./eks/05-eks-security-pod-identity.md) | [クイズ](./quizzes/eks/05-eks-security-pod-identity-quiz.md)
6. [EKS の監視とログ記録](./eks/06-eks-monitoring-logging.md) | [クイズ](./quizzes/eks/06-eks-monitoring-logging-quiz.md)
7. [EKS のコスト最適化](./eks/07-eks-cost-optimization.md) | [クイズ](./quizzes/eks/07-eks-cost-optimization-quiz.md)
8. [EKS のアップグレード](./eks/08-eks-upgrades.md) | [クイズ](./quizzes/eks/08-eks-upgrades-quiz.md)
9. [EKS のトラブルシューティング](./eks/09-eks-troubleshooting.md) | [クイズ](./quizzes/eks/09-eks-troubleshooting-quiz.md)
10. [EKS の耐障害性と高可用性](./eks/10-eks-resiliency.md) | [クイズ](./quizzes/eks/10-eks-resiliency-quiz.md)
11. [EKS の高度なデバッグ](./eks/11-eks-advanced-debugging.md) | [クイズ](./quizzes/eks/11-eks-advanced-debugging-quiz.md)
12. [Kubernetes バージョンの機能とロードマップ](./eks/12-kubernetes-version-roadmap.md) | [クイズ](./quizzes/eks/12-kubernetes-version-roadmap-quiz.md)
13. [EKS の機能：マネージド Argo CD、kro、ACK](./eks/13-eks-capabilities.md) | [クイズ](./quizzes/eks/13-eks-capabilities-quiz.md)

### EKS Hybrid Nodes
1. [EKS Hybrid Nodes 入門](./eks-hybrid-nodes/README.md)
2. [前提条件](./eks-hybrid-nodes/01-prerequisites.md) | [クイズ](./quizzes/eks-hybrid-nodes/01-prerequisites-quiz.md)
3. [ネットワーク設定](./eks-hybrid-nodes/02-network-configuration.md) | [クイズ](./quizzes/eks-hybrid-nodes/02-network-configuration-quiz.md)
4. [インターネット接続を制限した環境のセットアップ](./eks-hybrid-nodes/03-airgap-setup.md) | [クイズ](./quizzes/eks-hybrid-nodes/03-airgap-setup-quiz.md)
5. [ノードのブートストラップ](./eks-hybrid-nodes/04-node-bootstrap.md) | [クイズ](./quizzes/eks-hybrid-nodes/04-node-bootstrap-quiz.md)
6. [GPU サーバーの統合](./eks-hybrid-nodes/05-gpu-integration.md) | [クイズ](./quizzes/eks-hybrid-nodes/05-gpu-integration-quiz.md)
7. [ワークロード配置戦略](./eks-hybrid-nodes/06-workload-placement.md) | [クイズ](./quizzes/eks-hybrid-nodes/06-workload-placement-quiz.md)
8. [ノードのライフサイクル管理](./eks-hybrid-nodes/07-node-lifecycle.md) | [クイズ](./quizzes/eks-hybrid-nodes/07-node-lifecycle-quiz.md)
9. [運用と保守](./eks-hybrid-nodes/08-operations.md) | [クイズ](./quizzes/eks-hybrid-nodes/08-operations-quiz.md)
10. [ベアメタル OS のセットアップ](./eks-hybrid-nodes/09-bare-metal-os-setup.md) | [クイズ](./quizzes/eks-hybrid-nodes/09-bare-metal-os-setup-quiz.md)
11. [Hybrid Nodes ゲートウェイ](./eks-hybrid-nodes/10-hybrid-nodes-gateway.md) | [クイズ](./quizzes/eks-hybrid-nodes/10-hybrid-nodes-gateway-quiz.md)
12. [ネットワーク分離のセキュリティレビュー](./eks-hybrid-nodes/11-network-separation-security.md) | [クイズ](./quizzes/eks-hybrid-nodes/11-network-separation-security-quiz.md)
13. [SNAT と PrivateLink を使わない Pod 接続](./eks-hybrid-nodes/12-connectivity-validation.md) | [クイズ](./quizzes/eks-hybrid-nodes/12-connectivity-validation-quiz.md)

### EKS Auto Mode
1. [EKS Auto Mode 入門](./eks-auto-mode/README.md)
2. [利用開始](./eks-auto-mode/01-getting-started.md) | [クイズ](./quizzes/eks-auto-mode/01-getting-started-quiz.md)
3. [NodePool の設定](./eks-auto-mode/02-nodepool-configuration.md) | [クイズ](./quizzes/eks-auto-mode/02-nodepool-configuration-quiz.md)
4. [スケーリングの動作](./eks-auto-mode/03-scaling-behavior.md) | [クイズ](./quizzes/eks-auto-mode/03-scaling-behavior-quiz.md)
5. [Spot Instance 戦略](./eks-auto-mode/04-spot-strategies.md) | [クイズ](./quizzes/eks-auto-mode/04-spot-strategies-quiz.md)
6. [運用と管理](./eks-auto-mode/05-operations.md) | [クイズ](./quizzes/eks-auto-mode/05-operations-quiz.md)
7. [コスト管理](./eks-auto-mode/06-cost-management.md) | [クイズ](./quizzes/eks-auto-mode/06-cost-management-quiz.md)
8. [ノードのライフサイクル](./eks-auto-mode/07-node-lifecycle.md) | [クイズ](./quizzes/eks-auto-mode/07-node-lifecycle-quiz.md)
9. [ワークロードの最適化](./eks-auto-mode/08-workload-optimization.md) | [クイズ](./quizzes/eks-auto-mode/08-workload-optimization-quiz.md)
10. [移行ガイド](./eks-auto-mode/09-migration-guide.md) | [クイズ](./quizzes/eks-auto-mode/09-migration-guide-quiz.md)

### ネットワーキング

1. [初歩から学ぶ Linux ネットワーキング](./networking/beginner/README.md)
   - [1. Linux と CLI](./networking/beginner/01-linux-cli.md) | [クイズ](./quizzes/networking/beginner/01-linux-cli-quiz.md)
   - [2. アドレスとインターフェース](./networking/beginner/02-addressing-interfaces.md) | [クイズ](./quizzes/networking/beginner/02-addressing-interfaces-quiz.md)
   - [3. 永続的なネットワーク設定](./networking/beginner/03-persistent-configuration.md) | [クイズ](./quizzes/networking/beginner/03-persistent-configuration-quiz.md)
   - [4. DNS と接続性](./networking/beginner/04-dns-connectivity.md) | [クイズ](./quizzes/networking/beginner/04-dns-connectivity-quiz.md)
   - [5. SSH によるリモートアクセス](./networking/beginner/05-ssh-access.md) | [クイズ](./quizzes/networking/beginner/05-ssh-access-quiz.md)
     - [SSH の鍵交換、ホスト鍵、ユーザー鍵の原則](./networking/beginner/05-ssh-access-key-principles.md) | [クイズ](./quizzes/networking/beginner/05-ssh-access-key-principles-quiz.md) | [ラボ](./labs/networking/beginner/05-ssh-access-key-principles-lab.md)
   - [6. ファイアウォールとホストセキュリティ](./networking/beginner/06-firewalls-host-security.md) | [クイズ](./quizzes/networking/beginner/06-firewalls-host-security-quiz.md)
   - [7. 監視とパフォーマンス](./networking/beginner/07-monitoring-performance.md) | [クイズ](./quizzes/networking/beginner/07-monitoring-performance-quiz.md)
   - [8. 総合演習とクラウド接続](./networking/beginner/08-container-cloud-capstone.md) | [クイズ](./quizzes/networking/beginner/08-container-cloud-capstone-quiz.md)
2. [ネットワーキング上級者向け学習パス](./networking/expert/README.md)
   - [1. プロトコルのプロジェクト](./networking/expert/01-protocol-projects.md) | [クイズ](./quizzes/networking/expert/01-protocol-projects-quiz.md)
   - [2. ルーティングポリシーと収束](./networking/expert/02-routing-policy-convergence.md) | [クイズ](./quizzes/networking/expert/02-routing-policy-convergence-quiz.md)
   - [3. データセンター EVPN/VXLAN](./networking/expert/03-datacenter-evpn.md) | [クイズ](./quizzes/networking/expert/03-datacenter-evpn-quiz.md)
   - [4. Linux のパケット経路とパフォーマンス](./networking/expert/04-linux-performance.md) | [クイズ](./quizzes/networking/expert/04-linux-performance-quiz.md)
   - [5. クラウドと CNI の設計](./networking/expert/05-cloud-cni-design.md) | [クイズ](./quizzes/networking/expert/05-cloud-cni-design-quiz.md)
   - [6. 自動化と最終評価](./networking/expert/06-automation-capstone.md) | [クイズ](./quizzes/networking/expert/06-automation-capstone-quiz.md)
   - [7. WAN とハイブリッド接続の設計](./networking/expert/07-wan-hybrid-connectivity.md) | [クイズ](./quizzes/networking/expert/07-wan-hybrid-connectivity-quiz.md)
   - [8. CDN とエッジ配信の設計](./networking/expert/08-cdn-edge-delivery.md) | [クイズ](./quizzes/networking/expert/08-cdn-edge-delivery-quiz.md)
   - [9. エッジセキュリティ：WAF と DDoS 防御](./networking/expert/09-edge-security-waf-ddos.md) | [クイズ](./quizzes/networking/expert/09-edge-security-waf-ddos-quiz.md)
   - [10. L3 スイッチと L4 スイッチ：転送ハードウェアとロードバランシング](./networking/expert/10-l3-l4-switching-load-balancing.md) | [クイズ](./quizzes/networking/expert/10-l3-l4-switching-load-balancing-quiz.md)
   - [11. WAF ルールの設計：ルールの構造、OWASP CRS、AWS WAF のチューニング](./networking/expert/11-waf-rule-engineering.md) | [クイズ](./quizzes/networking/expert/11-waf-rule-engineering-quiz.md)
3. [Kubernetes ネットワーキングの概要](./networking/README.md) | [クイズ](./quizzes/networking/00-networking-overview-quiz.md)
4. [ネットワークの基礎：25 のプロトコル](./basics/06-network-fundamentals-part1.md)
   - [第 1 部：レイヤーモデル、リンク層、ルーティング層](./basics/06-network-fundamentals-part1.md) | [クイズ](./quizzes/basics/06-network-fundamentals-part1-quiz.md)
   - [第 2 部：トランスポート層と TLS](./basics/06-network-fundamentals-part2.md) | [クイズ](./quizzes/basics/06-network-fundamentals-part2-quiz.md)
   - [第 3 部：アプリケーションプロトコル](./basics/06-network-fundamentals-part3.md) | [クイズ](./quizzes/basics/06-network-fundamentals-part3-quiz.md)
   - [第 4 部：リクエストの経路とクラウド](./basics/06-network-fundamentals-part4.md) | [クイズ](./quizzes/basics/06-network-fundamentals-part4-quiz.md)
   - [第 5 部：ネットワーク機器、LAN と WAN の基礎](./basics/06-network-fundamentals-part5.md) | [クイズ](./quizzes/basics/06-network-fundamentals-part5-quiz.md)
5. [Linux ネットワーク診断の実践](./networking/07-linux-network-diagnostics.md) | [クイズ](./quizzes/networking/07-linux-network-diagnostics-quiz.md)
6. [VPC CNI](./networking/01-vpc-cni.md) | [クイズ](./quizzes/networking/01-vpc-cni-quiz.md)
7. **Cilium 詳細解説**
   - [Cilium 入門](./networking/cilium/README.md)
   - [第 1 部：概要](./networking/cilium/01-introduction.md) | [クイズ](./quizzes/networking/cilium/01-introduction-quiz.md)
   - [第 2 部：eBPF](./networking/cilium/02-ebpf.md) | [クイズ](./quizzes/networking/cilium/02-ebpf-quiz.md)
   - [第 3 部：ネットワーキング](./networking/cilium/03-networking.md) | [クイズ](./quizzes/networking/cilium/03-networking-quiz.md)
   - [第 4 部：IPAM とポリシー](./networking/cilium/04-ipam-policy.md) | [クイズ](./quizzes/networking/cilium/04-ipam-policy-quiz.md)
   - [第 5 部：L2-L7 ネットワーキング](./networking/cilium/05-l2-l7-networking.md) | [クイズ](./quizzes/networking/cilium/05-l2-l7-networking-quiz.md)
   - [第 6 部：セキュリティと可視性](./networking/cilium/06-security-visibility.md) | [クイズ](./quizzes/networking/cilium/06-security-visibility-quiz.md)
   - [第 7 部：高度なトピック](./networking/cilium/07-advanced-topics.md) | [クイズ](./quizzes/networking/cilium/07-advanced-topics-quiz.md)
   - [第 8 部：eBPF データパスの内部構造](./networking/cilium/08-ebpf-datapath-internals.md) | [クイズ](./quizzes/networking/cilium/08-ebpf-datapath-internals-quiz.md)
   - [第 9 部：オーバーレイとネイティブルーティング](./networking/cilium/09-overlay-native-routing.md) | [クイズ](./quizzes/networking/cilium/09-overlay-native-routing-quiz.md)
   - [第 10 部：IPAM 詳細解説](./networking/cilium/10-ipam-deep-dive.md) | [クイズ](./quizzes/networking/cilium/10-ipam-deep-dive-quiz.md)
   - [第 11 部：BGP、ロードバランサー IP、エグレス](./networking/cilium/11-bgp-lb-egress-edge.md) | [クイズ](./quizzes/networking/cilium/11-bgp-lb-egress-edge-quiz.md)
   - [第 12 部：mTLS、暗号化、ID](./networking/cilium/12-mtls-encryption-identity.md) | [クイズ](./quizzes/networking/cilium/12-mtls-encryption-identity-quiz.md)
   - [第 13 部：バージョン、インストール/アップグレード、クラスター間メッシュ](./networking/cilium/13-clustermesh-install-upgrade.md) | [クイズ](./quizzes/networking/cilium/13-clustermesh-install-upgrade-quiz.md)
   - [ネットワーキングの概念](./networking/cilium/networking-concepts.md) | [クイズ](./quizzes/networking/cilium/networking-concepts-quiz.md)
   - [用語集](./networking/cilium/glossary.md) | [クイズ](./quizzes/networking/cilium/glossary-quiz.md)
8. **Calico 詳細解説**
   - [Calico 入門](./networking/calico/README.md)
   - [第 1 部：概要](./networking/calico/01-introduction.md) | [クイズ](./quizzes/networking/calico/01-introduction-quiz.md)
   - [第 2 部：アーキテクチャ](./networking/calico/02-architecture.md) | [クイズ](./quizzes/networking/calico/02-architecture-quiz.md)
   - [第 3 部：ネットワークモード](./networking/calico/03-networking-modes.md) | [クイズ](./quizzes/networking/calico/03-networking-modes-quiz.md)
   - [第 4 部：BGP 詳細解説](./networking/calico/04-bgp-deep-dive.md) | [クイズ](./quizzes/networking/calico/04-bgp-deep-dive-quiz.md)
   - [第 5 部：ネットワークポリシー](./networking/calico/05-network-policy.md) | [クイズ](./quizzes/networking/calico/05-network-policy-quiz.md)
   - [第 6 部：eBPF データプレーン](./networking/calico/06-ebpf-dataplane.md) | [クイズ](./quizzes/networking/calico/06-ebpf-dataplane-quiz.md)
   - [第 7 部：高度なトピック](./networking/calico/07-advanced-topics.md) | [クイズ](./quizzes/networking/calico/07-advanced-topics-quiz.md)
   - [第 8 部：EKS との統合](./networking/calico/08-eks-integration.md) | [クイズ](./quizzes/networking/calico/08-eks-integration-quiz.md)
   - [第 9 部：運用](./networking/calico/09-operations.md) | [クイズ](./quizzes/networking/calico/09-operations-quiz.md)
   - [用語集](./networking/calico/glossary.md) | [クイズ](./quizzes/networking/calico/glossary-quiz.md)
9. [VPC Lattice](./networking/02-vpc-lattice.md) | [クイズ](./quizzes/networking/02-vpc-lattice-quiz.md)
10. [AWS Load Balancer Controller](./networking/03-aws-lb-controller.md) | [クイズ](./quizzes/networking/03-aws-lb-controller-quiz.md)
11. [Gateway API](./networking/04-gateway-api.md) | [クイズ](./quizzes/networking/04-gateway-api-quiz.md)
12. [Envoy 向け ELB](./networking/08-elb-for-envoy.md) | [クイズ](./quizzes/networking/08-elb-for-envoy-quiz.md)
13. [組織間 VPC 接続](./networking/05-cross-org-vpc-connectivity.md) | [クイズ](./quizzes/networking/05-cross-org-vpc-connectivity-quiz.md)
14. AWS IPv6 と VPC 接続
    - [第 1 部：IPv6 アドレスとプロトコル](./networking/09-aws-ipv6-vpc-part1.md) | [クイズ](./quizzes/networking/09-aws-ipv6-vpc-part1-quiz.md)
    - [第 2 部：VPC における IPv6](./networking/09-aws-ipv6-vpc-part2.md) | [クイズ](./quizzes/networking/09-aws-ipv6-vpc-part2-quiz.md)
    - [第 3 部：VPC、ハイブリッド接続、サービス接続](./networking/09-aws-ipv6-vpc-part3.md) | [クイズ](./quizzes/networking/09-aws-ipv6-vpc-part3-quiz.md)
    - [第 4 部：EKS IPv6 クラスター](./networking/09-aws-ipv6-vpc-part4.md) | [クイズ](./quizzes/networking/09-aws-ipv6-vpc-part4-quiz.md)
15. [Pod ネットワークのベンチマーク](./networking/06-pod-network-benchmark.md) | [クイズ](./quizzes/networking/06-pod-network-benchmark-quiz.md)

### サービスメッシュ
1. [Istio](./service-mesh/istio/README.md) | [クイズ](./quizzes/service-mesh/02-istio-quiz.md)
2. **Linkerd**
   - [Linkerd 入門](./service-mesh/linkerd/README.md)
   - [インストール](./service-mesh/linkerd/01-installation.md) | [クイズ](./quizzes/service-mesh/linkerd/installation.md)
   - [アーキテクチャ](./service-mesh/linkerd/02-architecture.md) | [クイズ](./quizzes/service-mesh/linkerd/architecture.md)
   - [トラフィック管理](./service-mesh/linkerd/03-traffic-management.md) | [クイズ](./quizzes/service-mesh/linkerd/traffic-management.md)
   - [セキュリティ](./service-mesh/linkerd/04-security.md) | [クイズ](./quizzes/service-mesh/linkerd/security.md)
   - [可観測性](./service-mesh/linkerd/05-observability.md) | [クイズ](./quizzes/service-mesh/linkerd/observability.md)
   - [マルチクラスター](./service-mesh/linkerd/06-multi-cluster.md) | [クイズ](./quizzes/service-mesh/linkerd/multi-cluster.md)
   - [ベストプラクティス](./service-mesh/linkerd/07-best-practices.md)
3. **Cilium Service Mesh**
   - [Cilium Service Mesh 入門](./service-mesh/cilium-service-mesh/README.md)
   - [アーキテクチャ](./service-mesh/cilium-service-mesh/01-architecture.md) | [クイズ](./quizzes/service-mesh/cilium-service-mesh/architecture.md)
   - [トラフィック管理](./service-mesh/cilium-service-mesh/02-traffic-management.md) | [クイズ](./quizzes/service-mesh/cilium-service-mesh/traffic-management.md)
   - [セキュリティ](./service-mesh/cilium-service-mesh/03-security.md) | [クイズ](./quizzes/service-mesh/cilium-service-mesh/security.md)
   - [可観測性](./service-mesh/cilium-service-mesh/04-observability.md) | [クイズ](./quizzes/service-mesh/cilium-service-mesh/observability.md)
   - [Ingress Gateway](./service-mesh/cilium-service-mesh/05-ingress-gateway.md) | [クイズ](./quizzes/service-mesh/cilium-service-mesh/ingress-gateway.md)
   - [ベストプラクティス](./service-mesh/cilium-service-mesh/06-best-practices.md)

4. **VPC Lattice 詳細解説**
   - [VPC Lattice 詳細解説の概要](./service-mesh/vpc-lattice/README.md)
   - [App Mesh と VPC Lattice のアーキテクチャ比較](./service-mesh/vpc-lattice/01-appmesh-vs-lattice.md) | [クイズ](./quizzes/service-mesh/vpc-lattice/01-appmesh-vs-lattice-quiz.md)
   - [レイテンシーの影響分析](./service-mesh/vpc-lattice/02-latency.md) | [クイズ](./quizzes/service-mesh/vpc-lattice/02-latency-quiz.md)
   - [IAM 認証フロー](./service-mesh/vpc-lattice/03-auth-flow.md) | [クイズ](./quizzes/service-mesh/vpc-lattice/03-auth-flow-quiz.md)
   - [基礎：リンクローカルと SNI](./service-mesh/vpc-lattice/04-networking-basics.md) | [クイズ](./quizzes/service-mesh/vpc-lattice/04-networking-basics-quiz.md)
   - [ワークロード ID の移行](./service-mesh/vpc-lattice/05-spiffe-to-iam.md) | [クイズ](./quizzes/service-mesh/vpc-lattice/05-spiffe-to-iam-quiz.md)
   - [制約と判断ポイント](./service-mesh/vpc-lattice/06-constraints.md) | [クイズ](./quizzes/service-mesh/vpc-lattice/06-constraints-quiz.md)
   - [カーネルデータパス](./service-mesh/vpc-lattice/07-kernel-datapath.md) | [クイズ](./quizzes/service-mesh/vpc-lattice/07-kernel-datapath-quiz.md)

### ストレージ
1. [ストレージの概要](./storage/README.md)
2. [EBS gp2 と gp3 の実測ベンチマーク](./storage/01-ebs-gp2-gp3-benchmark.md) | [クイズ](./quizzes/storage/01-ebs-gp2-gp3-benchmark-quiz.md)
3. [Amazon S3 Files のマウント：同期、読み取り経路、同時実行、コスト](./storage/02-s3-files-mount.md) | [クイズ](./quizzes/storage/02-s3-files-mount-quiz.md)
4. [EBS Multi-AZ ボリュームを使った EC2 上の自己管理データベースのフェイルオーバー](./storage/03-ebs-multi-az-db-failover.md) | [クイズ](./quizzes/storage/03-ebs-multi-az-db-failover-quiz.md)
5. [S3 と DynamoDB によるチャンク分割ファイルストレージ](./storage/04-chunked-file-storage.md) | [クイズ](./quizzes/storage/04-chunked-file-storage-quiz.md)

### データベース
1. [Kubernetes 上のデータベースの概要](./database/README.md)
2. [EKS 上の ClickHouse 実測ベンチマーク](./database/01-clickhouse-on-eks.md) | [クイズ](./quizzes/database/01-clickhouse-on-eks-quiz.md)
3. [DynamoDB ベクトル検索と S3 Vectors の再現率、レイテンシー、コスト](./database/02-vector-search-recall.md) | [クイズ](./quizzes/database/02-vector-search-recall-quiz.md)
4. [Aurora PostgreSQL のフェイルオーバー後のバッファキャッシュとクラスターキャッシュの管理](./database/03-aurora-failover-cold-cache.md) | [クイズ](./quizzes/database/03-aurora-failover-cold-cache-quiz.md)

### サーバーレス
1. [AWS Lambda の概要](./serverless/README.md)
2. [Lambda Web 関数の同時実行、グローバル状態、コスト](./serverless/01-lambda-web-functions-concurrency.md) | [クイズ](./quizzes/serverless/01-lambda-web-functions-concurrency-quiz.md)
3. [Lambda Managed Instances の損益分岐点](./serverless/02-lambda-managed-instances-break-even.md) | [クイズ](./quizzes/serverless/02-lambda-managed-instances-break-even-quiz.md)

### ブロックチェーン
1. [ブロックチェーンの概要](./blockchain/README.md)
2. [ブロックチェーンの基礎](./blockchain/01-fundamentals.md) | [クイズ](./quizzes/blockchain/01-fundamentals-quiz.md)
3. [EKS でのブロックチェーンノードの実行](./blockchain/02-nodes-on-eks.md) | [クイズ](./quizzes/blockchain/02-nodes-on-eks-quiz.md)
4. [Amazon Managed Blockchain](./blockchain/03-managed-blockchain.md) | [クイズ](./quizzes/blockchain/03-managed-blockchain-quiz.md)
5. [金融サービスの視点](./blockchain/04-financial-services.md) | [クイズ](./quizzes/blockchain/04-financial-services-quiz.md)

### データパイプライン
1. [EKS 上のデータの概要](./data-on-eks/README.md)
   - [最新のデータパイプラインの構造](./data-on-eks/01-data-pipeline-anatomy.md) | [クイズ](./quizzes/data-on-eks/01-data-pipeline-anatomy-quiz.md)
   - [SageMaker Unified Studio のガバナンス](./data-on-eks/sagemaker-unified-studio/README.md)
   - [第 4 部：ドメイン、プロジェクト、メンバーシップのガバナンス](./data-on-eks/sagemaker-unified-studio/01-domains-projects-governance.md) | [クイズ](./quizzes/data-on-eks/sagemaker-unified-studio/01-domains-projects-governance-quiz.md)
2. **EKS 上の Kafka 詳細解説**
   - [EKS 上の Kafka 入門](./data-on-eks/kafka/README.md)
   - [第 1 部：Kafka の基礎](./data-on-eks/kafka/01-kafka-fundamentals.md) | [クイズ](./quizzes/data-on-eks/kafka/01-kafka-fundamentals-quiz.md)
   - [第 2 部：Strimzi Operator](./data-on-eks/kafka/02-strimzi-operator.md) | [クイズ](./quizzes/data-on-eks/kafka/02-strimzi-operator-quiz.md)
   - [第 3 部：Kafka の運用](./data-on-eks/kafka/03-kafka-operations.md) | [クイズ](./quizzes/data-on-eks/kafka/03-kafka-operations-quiz.md)
   - [第 4 部：Schema Registry](./data-on-eks/kafka/04-schema-registry.md) | [クイズ](./quizzes/data-on-eks/kafka/04-schema-registry-quiz.md)
   - [第 5 部：Kafka Connect と MirrorMaker](./data-on-eks/kafka/05-kafka-connect-mirrormaker.md) | [クイズ](./quizzes/data-on-eks/kafka/05-kafka-connect-mirrormaker-quiz.md)
   - [第 6 部：MSK との統合](./data-on-eks/kafka/06-msk-integration.md) | [クイズ](./quizzes/data-on-eks/kafka/06-msk-integration-quiz.md)
   - [第 7 部：監視](./data-on-eks/kafka/07-monitoring.md) | [クイズ](./quizzes/data-on-eks/kafka/07-monitoring-quiz.md)
   - [第 8 部：ベストプラクティス](./data-on-eks/kafka/08-best-practices.md) | [クイズ](./quizzes/data-on-eks/kafka/08-best-practices-quiz.md)
   - [第 9 部：Kafka の実測ベンチマーク](./data-on-eks/kafka/09-kafka-benchmark.md) | [クイズ](./quizzes/data-on-eks/kafka/09-kafka-benchmark-quiz.md)
3. **EKS 上の Spark 詳細解説**
   - [EKS 上の Spark 入門](./data-on-eks/spark/README.md)
   - [第 1 部：Kubernetes 上の Spark の基礎](./data-on-eks/spark/01-spark-fundamentals.md) | [クイズ](./quizzes/data-on-eks/spark/01-spark-fundamentals-quiz.md)
   - [第 2 部：Spark Operator](./data-on-eks/spark/02-spark-operator.md) | [クイズ](./quizzes/data-on-eks/spark/02-spark-operator-quiz.md)
   - [第 3 部：EKS 上の Amazon EMR](./data-on-eks/spark/03-emr-on-eks.md) | [クイズ](./quizzes/data-on-eks/spark/03-emr-on-eks-quiz.md)
   - [第 4 部：パフォーマンスとコストのチューニング](./data-on-eks/spark/04-performance-tuning.md) | [クイズ](./quizzes/data-on-eks/spark/04-performance-tuning-quiz.md)
   - [第 5 部：ベストプラクティスとセキュリティ](./data-on-eks/spark/05-best-practices.md) | [クイズ](./quizzes/data-on-eks/spark/05-best-practices-quiz.md)
4. **EKS 上の Airflow 詳細解説**
   - [EKS 上の Airflow 入門](./data-on-eks/airflow/README.md)
   - [第 1 部：Kubernetes 上の Airflow アーキテクチャ](./data-on-eks/airflow/01-architecture.md) | [クイズ](./quizzes/data-on-eks/airflow/01-architecture-quiz.md)
   - [第 2 部：Helm によるデプロイと Executor の選択](./data-on-eks/airflow/02-helm-deployment.md) | [クイズ](./quizzes/data-on-eks/airflow/02-helm-deployment-quiz.md)
   - [第 3 部：DAG パターンと KubernetesPodOperator](./data-on-eks/airflow/03-dag-patterns.md) | [クイズ](./quizzes/data-on-eks/airflow/03-dag-patterns-quiz.md)
   - [第 4 部：Amazon MWAA との統合](./data-on-eks/airflow/04-mwaa-integration.md) | [クイズ](./quizzes/data-on-eks/airflow/04-mwaa-integration-quiz.md)
   - [第 5 部：運用とセキュリティ](./data-on-eks/airflow/05-operations.md) | [クイズ](./quizzes/data-on-eks/airflow/05-operations-quiz.md)
5. **EKS 上の Flink 詳細解説**
   - [EKS 上の Flink 入門](./data-on-eks/flink/README.md)
   - [第 1 部：Kubernetes 上の Flink アーキテクチャ](./data-on-eks/flink/01-architecture.md) | [クイズ](./quizzes/data-on-eks/flink/01-architecture-quiz.md)
   - [第 2 部：Flink Kubernetes Operator](./data-on-eks/flink/02-flink-kubernetes-operator.md) | [クイズ](./quizzes/data-on-eks/flink/02-flink-kubernetes-operator-quiz.md)
   - [第 3 部：状態、チェックポイント、ストリーミングパターン](./data-on-eks/flink/03-state-checkpointing-streaming.md) | [クイズ](./quizzes/data-on-eks/flink/03-state-checkpointing-streaming-quiz.md)
   - [第 4 部：運用、高可用性、マネージド Flink](./data-on-eks/flink/04-operations-ha.md) | [クイズ](./quizzes/data-on-eks/flink/04-operations-ha-quiz.md)

### AI/ML
1. [AI/ML ワークロード](./ai-ml/01-ai-ml-workloads.md) | [クイズ](./quizzes/ai-ml/03-ai-ml-workloads-quiz.md)
2. [AI インフラストラクチャ](./ai-ml/06-ai-infrastructure.md) | [クイズ](./quizzes/ai-ml/06-ai-infrastructure-quiz.md)
3. [EKS 上でのモデルのトレーニング](./ai-ml/05-model-training.md) | [クイズ](./quizzes/ai-ml/05-model-training-quiz.md)
4. [推論フレームワーク](./ai-ml/04-inference-frameworks.md) | [クイズ](./quizzes/ai-ml/04-inference-frameworks-quiz.md)
5. [vLLM のデプロイと最適化](./ai-ml/02-vllm-deployment.md) | [クイズ](./quizzes/ai-ml/04-vllm-deployment-quiz.md)
6. [EKS 上のエージェント型 AI プラットフォーム](./ai-ml/03-agentic-ai-platform.md) | [クイズ](./quizzes/ai-ml/08-agentic-ai-platform-quiz.md)
7. [AI/ML のベストプラクティス](./ai-ml/07-ai-ml-best-practices.md) | [クイズ](./quizzes/ai-ml/07-ai-ml-best-practices-quiz.md)
8. **EKS 上の Ray 詳細解説**
   - [EKS 上の Ray 入門](./ai-ml/ray/README.md)
   - [第 1 部：Ray アーキテクチャ](./ai-ml/ray/01-architecture.md) | [クイズ](./quizzes/ai-ml/ray/01-architecture-quiz.md)
   - [第 2 部：KubeRay Operator](./ai-ml/ray/02-kuberay-operator.md) | [クイズ](./quizzes/ai-ml/ray/02-kuberay-operator-quiz.md)
   - [第 3 部：Ray Train と Ray Tune](./ai-ml/ray/03-ray-train-tune.md) | [クイズ](./quizzes/ai-ml/ray/03-ray-train-tune-quiz.md)
   - [第 4 部：Ray Serve](./ai-ml/ray/04-ray-serve.md) | [クイズ](./quizzes/ai-ml/ray/04-ray-serve-quiz.md)
9. **EKS 上の Kubeflow 詳細解説**
   - [EKS 上の Kubeflow 入門](./ai-ml/kubeflow/README.md)
   - [第 1 部：EKS 上の Kubeflow アーキテクチャとインストール](./ai-ml/kubeflow/01-architecture-installation.md) | [クイズ](./quizzes/ai-ml/kubeflow/01-architecture-installation-quiz.md)
   - [第 2 部：Kubeflow Pipelines](./ai-ml/kubeflow/02-pipelines.md) | [クイズ](./quizzes/ai-ml/kubeflow/02-pipelines-quiz.md)
   - [第 3 部：Kubeflow Notebooks](./ai-ml/kubeflow/03-notebooks.md) | [クイズ](./quizzes/ai-ml/kubeflow/03-notebooks-quiz.md)
   - [第 4 部：Katib（ハイパーパラメーター調整と AutoML）](./ai-ml/kubeflow/04-katib.md) | [クイズ](./quizzes/ai-ml/kubeflow/04-katib-quiz.md)
   - [第 5 部：Kubeflow Trainer と分散トレーニング](./ai-ml/kubeflow/05-training-operator.md) | [クイズ](./quizzes/ai-ml/kubeflow/05-training-operator-quiz.md)
   - [第 6 部：KServe（Kubernetes 上のモデルサービング）](./ai-ml/kubeflow/06-kserve.md) | [クイズ](./quizzes/ai-ml/kubeflow/06-kserve-quiz.md)
10. **EKS 上の MLflow 詳細解説**
   - [EKS 上の MLflow 入門](./ai-ml/mlflow/README.md)
   - [第 1 部：MLflow Tracking](./ai-ml/mlflow/01-tracking.md) | [クイズ](./quizzes/ai-ml/mlflow/01-tracking-quiz.md)
   - [第 2 部：MLflow Model Registry](./ai-ml/mlflow/02-model-registry.md) | [クイズ](./quizzes/ai-ml/mlflow/02-model-registry-quiz.md)
   - [第 3 部：EKS への MLflow のデプロイ](./ai-ml/mlflow/03-eks-deployment.md) | [クイズ](./quizzes/ai-ml/mlflow/03-eks-deployment-quiz.md)
11. **SageMaker AI Qwen PII ガイドブック**
   - [ガイドブックの概要](./ai-ml/sagemaker-ai/README.md)
   - [第 1 部：プラットフォームアーキテクチャ](./ai-ml/sagemaker-ai/01-platform-architecture.md) | [クイズ](./quizzes/ai-ml/sagemaker-ai/01-platform-architecture-quiz.md)
   - [第 2 部：合成 PII データとトークン化](./ai-ml/sagemaker-ai/02-pii-data-tokenization.md) | [クイズ](./quizzes/ai-ml/sagemaker-ai/02-pii-data-tokenization-quiz.md)
   - [第 3 部：SageMaker AI と MLflow の実行](./ai-ml/sagemaker-ai/03-sagemaker-mlflow-execution.md) | [クイズ](./quizzes/ai-ml/sagemaker-ai/03-sagemaker-mlflow-execution-quiz.md)
   - [第 4 部：Unified Studio のガバナンス](./data-on-eks/sagemaker-unified-studio/01-domains-projects-governance.md) | [クイズ](./quizzes/data-on-eks/sagemaker-unified-studio/01-domains-projects-governance-quiz.md)
   - [第 5 部：事実検証の結果](./ai-ml/sagemaker-ai/04-validation-results.md) | [クイズ](./quizzes/ai-ml/sagemaker-ai/04-validation-results-quiz.md)
12. [LLM Gateway（Inference Gateway）詳細解説](./ai-ml/08-llm-gateway.md) | [クイズ](./quizzes/ai-ml/08-llm-gateway-quiz.md)
13. [EKS 上のエージェントサンドボックス](./ai-ml/09-agent-sandbox.md) | [クイズ](./quizzes/ai-ml/09-agent-sandbox-quiz.md)
14. [プロンプトインジェクション検査 API の統合ポイントと制限](./ai-ml/10-prompt-injection-detection.md) | [クイズ](./quizzes/ai-ml/10-prompt-injection-detection-quiz.md)
15. [モデルの外部で AI エージェントのツール呼び出しを認可する](./ai-ml/11-agent-tool-call-authorization.md) | [クイズ](./quizzes/ai-ml/11-agent-tool-call-authorization-quiz.md)
16. [エラーコストに基づく不正検知のしきい値選択](./ai-ml/12-fraud-threshold-selection.md) | [クイズ](./quizzes/ai-ml/12-fraud-threshold-selection-quiz.md)
17. [AI で移行したレガシーコードの出力同等性を検証する](./ai-ml/13-legacy-code-migration-verification.md) | [クイズ](./quizzes/ai-ml/13-legacy-code-migration-verification-quiz.md)
18. [AI エージェントの API 呼び出し準備状況の評価と検証](./ai-ml/14-agent-readiness-assessment.md) | [クイズ](./quizzes/ai-ml/14-agent-readiness-assessment-quiz.md)
19. [エージェントスキルカタログの規模と選択精度](./ai-ml/15-agent-skill-catalog-selection.md) | [クイズ](./quizzes/ai-ml/15-agent-skill-catalog-selection-quiz.md)
20. [AI による顧客返信の文単位の根拠確認](./ai-ml/16-reply-grounding-check.md) | [クイズ](./quizzes/ai-ml/16-reply-grounding-check-quiz.md)

### セキュリティとポリシー
1. [Kyverno によるポリシー管理](./security/01-kyverno-policy-management.md) | [クイズ](./quizzes/security/01-kyverno-policy-management-quiz.md)
2. [Kubernetes の認証と認可](./security/02-kubernetes-auth-authz.md) | [クイズ](./quizzes/security/02-kubernetes-auth-authz-quiz.md)
3. [Pod Security Standards](./security/03-pod-security-standards.md) | [クイズ](./quizzes/security/03-pod-security-standards-quiz.md)
4. [ネットワークポリシー](./security/04-network-policies.md) | [クイズ](./quizzes/security/04-network-policies-quiz.md)
5. [シークレット管理](./security/05-secrets-management.md) | [クイズ](./quizzes/security/05-secrets-management-quiz.md)
6. [EKS セキュリティのベストプラクティス](./security/06-eks-security-best-practices.md) | [クイズ](./quizzes/security/06-eks-security-best-practices-quiz.md)
7. [イメージセキュリティ](./security/07-image-security.md) | [クイズ](./quizzes/security/07-image-security-quiz.md)
8. [ランタイムセキュリティ](./security/08-runtime-security.md) | [クイズ](./quizzes/security/08-runtime-security-quiz.md)
9. [OPA Gatekeeper](./security/09-opa-gatekeeper.md) | [クイズ](./quizzes/security/09-opa-gatekeeper-quiz.md)
10. [cert-manager](./security/10-cert-manager.md) | [クイズ](./quizzes/security/10-cert-manager-quiz.md)
11. [Kubescape](./security/11-kubescape.md) | [クイズ](./quizzes/security/11-kubescape-quiz.md)
12. [SPIFFE/SPIRE](./security/12-spiffe-spire.md) | [クイズ](./quizzes/security/12-spiffe-spire-quiz.md)
13. [インシデントに基づく多層防御と対応](./security/13-defense-in-depth-incident-response.md) | [クイズ](./quizzes/security/13-defense-in-depth-incident-response-quiz.md)
14. [WAF、エッジ、API、オリジンの保護](./security/14-waf-edge-api-security.md) | [クイズ](./quizzes/security/14-waf-edge-api-security-quiz.md)
15. [Palo Alto と Fortinet NGFW](./security/15-ngfw-paloalto-fortinet.md) | [クイズ](./quizzes/security/15-ngfw-paloalto-fortinet-quiz.md)
16. [GWLB と GENEVE の経路および障害検証](./security/16-gwlb-geneve-inspection.md) | [クイズ](./quizzes/security/16-gwlb-geneve-inspection-quiz.md)
17. [EKS ノードの IAM 権限を IRSA と Pod Identity に移行する](./security/17-eks-workload-identity-migration.md) | [クイズ](./quizzes/security/17-eks-workload-identity-migration-quiz.md) | [ラボ](./labs/security/17-eks-workload-identity-migration-lab.md)
18. [AWS Continuum：EKS チーム向けの検証済みエクスポージャー管理](./security/18-aws-continuum.md) | [クイズ](./quizzes/security/18-aws-continuum-quiz.md)
19. [コンテナイメージ内のパッケージ一覧の原則](./security/19-image-package-records.md) | [クイズ](./quizzes/security/19-image-package-records-quiz.md) | [ラボ](./labs/security/19-image-package-records-lab.md)
20. [信頼できないコード実行における分離境界の選択](./security/20-code-execution-isolation.md) | [クイズ](./quizzes/security/20-code-execution-isolation-quiz.md)
21. [形式検証済み VM 分離の保証範囲](./security/21-verified-vm-isolation.md) | [クイズ](./quizzes/security/21-verified-vm-isolation-quiz.md)
22. [EKS ワークロード ID：発行、アクセス制御、外部 API 認証](./security/22-eks-workload-identity-for-agents.md) | [クイズ](./quizzes/security/22-eks-workload-identity-for-agents-quiz.md)
23. [IAM ポリシー変更を自動承認するための基準](./security/23-iam-policy-auto-approval.md) | [クイズ](./quizzes/security/23-iam-policy-auto-approval-quiz.md)
24. [AI エージェントのインベントリと所有者管理](./security/24-ai-agent-inventory.md) | [クイズ](./quizzes/security/24-ai-agent-inventory-quiz.md)
25. [CVSS、EPSS、KEV による脆弱性パッチの優先順位付け](./security/25-patch-prioritization.md) | [クイズ](./quizzes/security/25-patch-prioritization-quiz.md)
26. [DNS ルックアップによるデータ流出の検知とブロック](./security/26-dns-exfiltration-firewall.md) | [クイズ](./quizzes/security/26-dns-exfiltration-firewall-quiz.md)
27. [Route 53 の解決済み IP 検証による SNI スプーフィングのブロック](./security/27-sni-egress-control.md) | [クイズ](./quizzes/security/27-sni-egress-control-quiz.md)
28. [GuardDuty の検知からアラートまで：レイテンシー、集約、ギャップの確認](./security/28-guardduty-detection-alerting.md) | [クイズ](./quizzes/security/28-guardduty-detection-alerting-quiz.md)
29. [ALB と AWS API におけるポスト量子 TLS の検証](./security/29-post-quantum-tls-alb.md) | [クイズ](./quizzes/security/29-post-quantum-tls-alb-quiz.md)
30. [Pod によるノード認証情報へのアクセスのブロックとセッションの取り消し](./security/30-node-credential-exposure-response.md) | [クイズ](./quizzes/security/30-node-credential-exposure-response-quiz.md)

### GitOps
1. [GitOps の概要](./gitops/README.md)
2. **ArgoCD**
   - [ArgoCD 入門](./gitops/argocd/README.md) | [クイズ](./quizzes/gitops/01-argocd-quiz.md)
   - [インストール](./gitops/argocd/01-installation.md) | [クイズ](./quizzes/gitops/argocd/01-installation-quiz.md)
   - [アプリケーション](./gitops/argocd/02-applications.md) | [クイズ](./quizzes/gitops/argocd/02-applications-quiz.md)
   - [同期戦略](./gitops/argocd/03-sync-strategies.md) | [クイズ](./quizzes/gitops/argocd/03-sync-strategies-quiz.md)
   - [ApplicationSet](./gitops/argocd/04-applicationsets.md) | [クイズ](./quizzes/gitops/argocd/04-applicationsets-quiz.md)
   - [トラフィック管理](./gitops/argocd/05-traffic-management.md) | [クイズ](./quizzes/gitops/argocd/05-traffic-management-quiz.md)
   - [プロジェクトと RBAC](./gitops/argocd/06-projects-rbac.md) | [クイズ](./quizzes/gitops/argocd/06-projects-rbac-quiz.md)
   - [セキュリティ](./gitops/argocd/07-security.md) | [クイズ](./quizzes/gitops/argocd/07-security-quiz.md)
   - [通知](./gitops/argocd/08-notifications.md) | [クイズ](./quizzes/gitops/argocd/08-notifications-quiz.md)
   - [ベストプラクティス](./gitops/argocd/09-best-practices.md) | [クイズ](./quizzes/gitops/argocd/09-best-practices-quiz.md)
   - [Rollouts Experiments 詳細解説](./gitops/argocd/10-rollouts-experiment.md) | [クイズ](./quizzes/gitops/argocd/10-rollouts-experiment-quiz.md)
3. [FluxCD](./gitops/02-fluxcd.md) | [クイズ](./quizzes/gitops/02-fluxcd-quiz.md)
4. [GitOps ツールの比較](./gitops/03-gitops-comparison.md) | [クイズ](./quizzes/gitops/03-gitops-comparison-quiz.md)
5. [Flagger による段階的デリバリー](./gitops/04-flagger.md) | [クイズ](./quizzes/gitops/04-flagger-quiz.md)
6. [フィーチャーフラグと OpenFeature](./gitops/05-feature-flags.md) | [クイズ](./quizzes/gitops/05-feature-flags-quiz.md)

### エンタープライズクラウドガバナンス
1. [ガバナンスの概要](./governance/00-governance-overview.md) | [クイズ](./quizzes/governance/00-governance-overview-quiz.md)
2. [ランディングゾーン、OU、組織的な制御](./governance/01-landing-zone-and-ou.md) | [クイズ](./quizzes/governance/01-landing-zone-and-ou-quiz.md)
3. [アカウント構成と IAM 境界](./governance/02-account-and-iam.md) | [クイズ](./quizzes/governance/02-account-and-iam-quiz.md)
4. [マルチアカウント、マルチクラスターの EKS アーキテクチャ](./governance/03-eks-multi-account-multi-cluster.md) | [クイズ](./quizzes/governance/03-eks-multi-account-multi-cluster-quiz.md)
5. [共有 VPC と接続性](./governance/04-shared-vpc-and-connectivity.md) | [クイズ](./quizzes/governance/04-shared-vpc-and-connectivity-quiz.md)
6. [データとセキュリティの境界](./governance/05-data-security-boundaries.md) | [クイズ](./quizzes/governance/05-data-security-boundaries-quiz.md)
7. [意思決定フレームワークと PoC の設計](./governance/06-decision-framework-and-poc.md) | [クイズ](./quizzes/governance/06-decision-framework-and-poc-quiz.md)

### プラットフォームエンジニアリング
0. [プラットフォームエンジニアリングの概要](./platform-engineering/00-platform-engineering-overview.md) | [クイズ](./quizzes/platform-engineering/00-platform-engineering-overview-quiz.md)
1. [Helm](./platform-engineering/01-helm.md) | [クイズ](./quizzes/platform-engineering/01-helm-quiz.md)
2. [Kubernetes 用 AWS Controllers（ACK）](./platform-engineering/02-ack.md) | [クイズ](./quizzes/platform-engineering/02-ack-quiz.md)
3. [Kubernetes Resource Operator（KRO）](./platform-engineering/03-kro.md) | [クイズ](./quizzes/platform-engineering/03-kro-quiz.md)
4. [Kubernetes の拡張メカニズム](./platform-engineering/04-kubernetes-extensions.md) | [クイズ](./quizzes/platform-engineering/04-kubernetes-extensions-quiz.md)
5. [ExampleCorp：ACK と KRO の統合例](./platform-engineering/05-example-corp-app.md)
6. [Backstage IDP](./platform-engineering/06-backstage-idp.md) | [クイズ](./quizzes/platform-engineering/06-backstage-idp-quiz.md)
7. [Crossplane](./platform-engineering/07-crossplane.md) | [クイズ](./quizzes/platform-engineering/07-crossplane-quiz.md)
8. [vCluster](./platform-engineering/08-vcluster.md) | [クイズ](./quizzes/platform-engineering/08-vcluster-quiz.md)

### コンテナイメージリポジトリ
1. [コンテナイメージリポジトリの概要](./container-registry/README.md)
2. [Docker Hub](./container-registry/01-docker-hub.md) | [クイズ](./quizzes/container-registry/01-docker-hub-quiz.md)
3. [Amazon ECR](./container-registry/02-amazon-ecr.md) | [クイズ](./quizzes/container-registry/02-amazon-ecr-quiz.md)
4. [Harbor](./container-registry/03-harbor.md) | [クイズ](./quizzes/container-registry/03-harbor-quiz.md)
5. [コンテナイメージリポジトリのベストプラクティス](./container-registry/04-best-practices.md) | [クイズ](./quizzes/container-registry/04-best-practices-quiz.md)

### 可観測性
1. [可観測性の概要](./observability/README.md)
2. **メトリクス**
   - [メトリクスの概要](./observability/metrics/README.md) | [クイズ](./quizzes/observability/metrics/00-metrics-overview-quiz.md)
   - [Prometheus](./observability/metrics/01-prometheus.md) | [クイズ](./quizzes/observability/metrics/01-prometheus-quiz.md)
   - [VictoriaMetrics](./observability/metrics/02-victoriametrics.md) | [クイズ](./quizzes/observability/metrics/02-victoriametrics-quiz.md)
   - [Grafana Mimir](./observability/metrics/03-mimir.md) | [クイズ](./quizzes/observability/metrics/03-mimir-quiz.md)
   - [CloudWatch Metrics](./observability/metrics/04-cloudwatch-metrics.md) | [クイズ](./quizzes/observability/metrics/04-cloudwatch-metrics-quiz.md)
   - [Datadog](./observability/metrics/05-datadog.md) | [クイズ](./quizzes/observability/metrics/05-datadog-quiz.md)
3. **ログ**
   - [ログの概要](./observability/logging/README.md) | [クイズ](./quizzes/observability/logging/README-quiz.md)
   - [Grafana Loki](./observability/logging/01-loki.md) | [クイズ](./quizzes/observability/logging/01-loki-quiz.md)
   - [OpenSearch](./observability/logging/02-opensearch.md) | [クイズ](./quizzes/observability/logging/02-opensearch-quiz.md)
   - [CloudWatch Logs](./observability/logging/03-cloudwatch-logs.md) | [クイズ](./quizzes/observability/logging/03-cloudwatch-logs-quiz.md)
   - [ClickHouse](./observability/logging/04-clickhouse.md) | [クイズ](./quizzes/observability/logging/04-clickhouse-quiz.md)
   - [ログコレクター](./observability/logging/05-collectors.md) | [クイズ](./quizzes/observability/logging/05-collectors-quiz.md)
4. **トレーシング**
   - [トレーシングの概要](./observability/tracing/README.md)
   - [Grafana Tempo](./observability/tracing/01-tempo.md) | [クイズ](./quizzes/observability/tracing/01-tempo-quiz.md)
   - [AWS X-Ray](./observability/tracing/02-xray.md) | [クイズ](./quizzes/observability/tracing/02-xray-quiz.md)
   - [OpenTelemetry](./observability/tracing/03-opentelemetry.md) | [クイズ](./quizzes/observability/tracing/03-opentelemetry-quiz.md)
   - [Dynatrace](./observability/tracing/04-dynatrace.md) | [クイズ](./quizzes/observability/tracing/04-dynatrace-quiz.md)
5. **アラート**
   - [アラートの概要](./observability/alerting/README.md)
   - [Alertmanager](./observability/alerting/01-alertmanager.md) | [クイズ](./quizzes/observability/alerting/01-alertmanager-quiz.md)
   - [CloudWatch Alarms](./observability/alerting/02-cloudwatch-alarms.md) | [クイズ](./quizzes/observability/alerting/02-cloudwatch-alarms-quiz.md)
   - [Grafana OnCall](./observability/alerting/03-grafana-oncall.md) | [クイズ](./quizzes/observability/alerting/03-grafana-oncall-quiz.md)
6. [Grafana](./observability/grafana/README.md) | [クイズ](./quizzes/observability/grafana/grafana-quiz.md)
7. [可観測性の最適化ガイド](./observability/09-observability-optimization.md) | [クイズ](./quizzes/observability/09-observability-optimization-quiz.md)

### 運用ガイド
1. [インフラストラクチャのセットアップ](./ops/01-infrastructure-setup.md) | [クイズ](./quizzes/ops/01-infrastructure-setup-quiz.md)
2. [インフラストラクチャの応用](./ops/02-infrastructure-advanced.md) | [クイズ](./quizzes/ops/02-infrastructure-advanced-quiz.md)
3. [CI パイプライン](./ops/03-ci-pipelines.md) | [クイズ](./quizzes/ops/03-ci-pipelines-quiz.md)
4. [GitOps によるマルチクラスター管理](./ops/04-gitops-multi-cluster.md) | [クイズ](./quizzes/ops/04-gitops-multi-cluster-quiz.md)
5. [GitOps の自動化](./ops/05-gitops-automation.md) | [クイズ](./quizzes/ops/05-gitops-automation-quiz.md)
6. [スケーリング戦略](./ops/06-scaling-strategies.md) | [クイズ](./quizzes/ops/06-scaling-strategies-quiz.md)
7. [可観測性アラート](./ops/07-observability-alerts.md) | [クイズ](./quizzes/ops/07-observability-alerts-quiz.md)
8. [可観測性の分析](./ops/08-observability-analysis.md) | [クイズ](./quizzes/ops/08-observability-analysis-quiz.md)
9. [可観測性スタック](./ops/09-observability-stack.md) | [クイズ](./quizzes/ops/09-observability-stack-quiz.md)
10. [リソースの最適化](./ops/10-resource-optimization.md) | [クイズ](./quizzes/ops/10-resource-optimization-quiz.md)
11. [アップグレード運用](./ops/11-upgrade-operations.md) | [クイズ](./quizzes/ops/11-upgrade-operations-quiz.md)
12. [イベント向けキャパシティプランニング手順書](./ops/12-event-capacity-planning.md) | [クイズ](./quizzes/ops/12-event-capacity-planning-quiz.md)
13. [FinOps コスト可視化プラットフォーム](./ops/13-finops-cost-platform.md) | [クイズ](./quizzes/ops/13-finops-cost-platform-quiz.md)
14. [Tekton Pipelines](./ops/14-tekton-pipelines.md) | [クイズ](./quizzes/ops/14-tekton-pipelines-quiz.md)
15. [ゾーンクラスターの運用](./ops/15-zonal-operations-guide.md) | [クイズ](./quizzes/ops/15-zonal-operations-guide-quiz.md)
16. [トラブルシューティング手順書](./ops/16-troubleshooting-playbook.md) | [クイズ](./quizzes/ops/16-troubleshooting-playbook-quiz.md)
17. [EKS Spot の本番環境実験と結果評価](./ops/17-spot-production-experiments.md) | [クイズ](./quizzes/ops/17-spot-production-experiments-quiz.md)

## ラボガイド

理論を学んだ後、実環境で練習するためのハンズオンラボガイドを提供しています。

- [ラボガイド一覧](./labs/README.md)
- 基礎：Linux の基礎、Linux 運用、コンテナラボ
- コア：Pod、Service、ストレージ、ConfigMap のラボ
- EKS：クラスター作成ラボ

### 可観測性のエンドツーエンドラボ
1. [ラボシリーズの概要](./labs/observability/README.md)
2. [第 1 部：インフラストラクチャのセットアップ](./labs/observability/01-infrastructure-setup-lab.md) | [クイズ](./quizzes/observability/labs/01-infrastructure-setup-quiz.md)
3. [第 2 部：可観測性スタック](./labs/observability/02-observability-stack-lab.md) | [クイズ](./quizzes/observability/labs/02-observability-stack-quiz.md)
4. [第 3 部：MSA のデプロイとカナリア](./labs/observability/03-msa-deployment-lab.md) | [クイズ](./quizzes/observability/labs/03-msa-deployment-quiz.md)
5. [第 4 部：負荷テストとオートスケーリング](./labs/observability/04-load-testing-scaling-lab.md) | [クイズ](./quizzes/observability/labs/04-load-testing-scaling-quiz.md)
6. [第 5 部：アラートと AIOps](./labs/observability/05-alerting-aiops-lab.md) | [クイズ](./quizzes/observability/labs/05-alerting-aiops-quiz.md)
7. [第 6 部：分散トレーシングの分析](./labs/observability/06-distributed-tracing-lab.md) | [クイズ](./quizzes/observability/labs/06-distributed-tracing-quiz.md)

## 学習ガイド

### 初心者向け学習パス
1. 次の順序で学習します：**Linux とコンテナ** -> **Kubernetes のコア概念** -> **Amazon EKS**
2. 各章を読んだ後、対応するクイズに取り組んで理解度を確認します
3. 練習環境でコマンドやサンプルコードを実際に実行します

### 上級者向け学習パス
1. 次の順序で学習します：**Amazon EKS** -> **AI/ML** -> **サービスメッシュ** -> **セキュリティとポリシー**
2. **Cilium** のセクションでネットワーキングを深く学びます
3. 特定のツールやテクノロジーに焦点を当てて、詳しく学びます

### クイズの使い方
- 各ドキュメントの末尾にあるクイズへのリンクをクリックして、学習内容を確認します
- トグル形式の回答を表示する前に、まず自分で考えます
- 間違えた問題については、対応するドキュメントを読み直します

## コントリビューション

このプロジェクトへの貢献を希望する場合：
1. 誤字や内容の誤りを見つけたら、issue を登録してください
2. 新しいトピックや改善案を提案してください
3. クイズ問題の追加や改善を提案してください

## ライセンス

このトレーニング教材は、学習目的で自由に利用できます。
