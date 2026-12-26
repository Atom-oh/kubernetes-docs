# EKSの紹介

> **サポート対象バージョン**: Amazon EKSの標準サポート 1.35–1.37、延長サポート 1.32–1.34（2026年12月19日確認）
> **最終更新日**: 2026年12月19日

Amazon Elastic Kubernetes Service（EKS）は、AWS上でKubernetesを実行するためのマネージドサービスです。この章では、EKSの基本概念とアーキテクチャ、および標準的なKubernetesとの違いについて説明します。

## EKSとKubernetes

EKSは、標準的なKubernetes APIを提供するマネージドサービスです。Kubernetesの基本概念や操作に関する詳しい情報は、[Kubernetesの紹介](../basics/04-kubernetes-introduction.md)を参照してください。

### EKSの主なメリット

1. **マネージドコントロールプレーン**: AWSがKubernetesコントロールプレーンの可用性とスケーラビリティを管理します。
2. **セキュリティの強化**: AWS IAMとの統合により、認証と認可を行います。
3. **AWSサービスとの統合**: 他のAWSサービス（ELB、ECR、IAMなど）とシームレスに統合できます。
4. **多様なコンピューティングオプション**: EC2ベースのノード、EKS Auto Mode、Fargate、Hybrid Nodesを利用できます。Bottlerocketはノードのオペレーティングシステムであり、独立したコンピューティングサービスではありません。
5. **オートスケーリング**: Cluster AutoscalerやKarpenterなどによるオートスケーリングをサポートします。
6. **マネージドノードグループ**: ノードのライフサイクル管理を自動化します。

## EKSのアーキテクチャとコンポーネント

Amazon EKSの全体的なアーキテクチャは次のとおりです。

### コントロールプレーン

EKSは高可用性のコントロールプレーンを提供します。コントロールプレーンは複数のアベイラビリティーゾーンにまたがって稼働し、次のコンポーネントで構成されます。

* **API Server**: Kubernetes APIを公開し、クラスターとのやり取りを処理します。
* **etcd**: クラスターの状態を保存する分散型キー・バリューストアです。
* **Controller Manager**: クラスターの状態を管理するコントローラーを実行します。
* **Scheduler**: Podをノードに割り当てます。

EKSでは、これらのコントロールプレーンコンポーネントはAWSが管理するため、ユーザーが直接管理する必要はありません。

### データプレーン

EKSのデータプレーンは、次のオプションで構成できます。

1. **マネージドノードグループ**: プロビジョニングと置き換えのワークフローをAWSが管理するEC2ノードグループです。運用者がノードのバージョンやAMIの更新を選択して開始します。コントロールプレーンをアップグレードしても、これらのノードが自動的に更新されることはありません。
2. **セルフマネージドノード**: ユーザーが直接管理するEC2インスタンスです。
3. **AWS Fargate**: Fargateプロファイルを通じて選択する、Pod単位のコンピューティングです。運用者は引き続き、ワークロードの設定とリソースリクエストを管理します。
4. **EKS Auto Mode**: AWSがEC2ノードのプロビジョニング、スケーリング、更新に加えて、サポート対象のネットワーキング、ロードバランシング、ブロックストレージ機能を管理します。
5. **Hybrid Nodes**: お客様が管理するオンプレミスやエッジのマシンを、AWS上でホストされるEKSコントロールプレーンに接続します。安定した接続が必要です。

### ネットワーキング

一般的なEC2ベースのEKSノードでは、Amazon VPC CNIがデフォルトで使用され、通常のPodにVPCアドレスを割り当てます。`hostNetwork` Podはノードのネットワークを共有します。Auto Modeは独自のネットワーキング機能を管理し、Hybrid NodesではAmazon VPC CNIではなく、互換性のあるオンプレミスCNIを使用します。

## 標準的なKubernetesとEKSの違い

### 管理責任

* **セルフマネージドKubernetes**: 運用者がコントロールプレーンとデータプレーンを管理します。他のマネージドディストリビューションでは、責任の分担が異なる場合があります。
* **EKS**: AWSがコントロールプレーンを管理します。データプレーンの管理責任は、コンピューティングオプションによって異なります。ワークロードのセキュリティ、アイデンティティ、設定、可用性、データ保護は、引き続きお客様の責任です。

### ネットワーキング

* **標準的なKubernetes**: さまざまなCNIプラグインを選択できます。
* **EKS**: 一般的なEC2ベースのクラスターでは、Amazon VPC CNIがデフォルトです。代替のCNI、Auto Mode、Hybrid Nodesには、それぞれ異なる機能上およびサポート上の制約があります。

### ロードバランシング

* **標準的なKubernetes**: `LoadBalancer`タイプのServiceを利用するには、別途コントローラーをインストールする必要があります。
* **EKS**: 一般的なクラスターでは、NLB ServiceとALB IngressにAWS Load Balancer Controllerをインストールし、必要な権限を付与します。従来のコントローラーではClassic Load Balancerを作成できます。Auto Modeは、独自のクラスとサポート対象の設定を用いて、NLB/ALBとのマネージド統合を提供します。Serviceのタイプだけでは、使用するコントローラーを特定できません。FargateはALB/NLBのIPターゲットをサポートします。

### ストレージ

* **標準的なKubernetes**: さまざまなストレージドライバーを手動でインストールし、設定する必要があります。
* **EKS**: 一般的なクラスターでは、EBS CSIドライバーまたはアドオンをインストールし、IAM権限を付与します。Auto Modeでは、プロビジョナー `ebs.csi.eks.amazonaws.com` を使用したマネージドEBSサポートが提供されます。これは `ebs.csi.aws.com` とは異なります。EFSとFSxの統合には、それぞれ別の前提条件があります。EBSボリュームはFargateまたはHybrid Nodesではマウントできません。

## EKSのコスト構造

EKSクラスターの運用時に発生するコストは次のとおりです。

1. **EKSコントロールプレーンのコスト**: クラスターごとに時間単位の料金がかかります。標準サポートと延長サポートでは料金が異なり、オプションのプロビジョニング済みコントロールプレーン階層には追加料金がかかります。
2. **コンピューティングコスト**:
   * EC2インスタンス（マネージドノードまたはセルフマネージドノード）
   * Fargate（Podの実行時間とリソース使用量に基づく課金）
3. **ストレージコスト**: EBS、EFS、FSxなどのストレージサービスのコスト
4. **ネットワークコスト**: データ転送、NATゲートウェイ、パブリックIPv4アドレス、ロードバランサーの利用にかかるコスト
5. **マネージド機能のコスト**: Auto Mode、EKS Capabilities、Hybrid Nodesには、それぞれ関連するクラスターやインフラストラクチャのコストに加えて料金がかかります。

### コスト最適化の戦略

1. **Spot Instancesを利用する**: 現在のSpot価格と中断への許容度を比較してください。提示される削減額は、ワークロード単位での節約を保証するものではありません。
2. **Fargateを評価する**: プロビジョニングするPodのサイズ、実行時間、機能上の制限、運用負荷をEC2と比較してください。アプリケーションの利用率が低いというだけでは、コスト削減は保証されません。
3. **オートスケーリングを設定する**: 必要に応じてノードを自動的にスケールアップおよびスケールダウンします。
4. **ローカリティルーティング**: サポートされている場合は、十分な容量とフェイルオーバーを確保しながら、同じゾーン内のトラフィックを優先します。転送コストが削減されるかどうかは、ルーティングとロードバランサーの設定によって決まります。
5. **EKS Auto Mode**: 自動スケーリングや集約によるコスト削減効果を、Auto Modeの管理料金と合わせて評価してください。
6. **Hybrid Nodes**: 既存のオンプレミス容量を、vCPU単位のHybrid Nodes料金と接続・運用コストに照らして評価してください。この機能は、EC2インスタンスタイプを混在させることを意味するものではありません。

## AWSサービスとの統合

EKSは次のAWSサービスと統合されます。

![Amazon EKSを中心としたAWSサービス統合の図：IAM、VPC、ストレージ、CloudWatch、ECR、SageMaker/Bedrock。](../.gitbook/assets/en-eks-01-eks-introduction-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-01-eks-introduction-0.html)

1. **IAM**: IAMアイデンティティがクラスターの認証に使用されます。EKSアクセスエントリでは、アクセスポリシーおよび／またはKubernetes RBACグループを通じて認可します。Pod IdentityとIRSAは、それぞれ別の方法でワークロードにAWS権限を付与します。
2. **VPC**: ネットワークインフラストラクチャを提供します。
3. **CloudWatch**: モニタリングとログ記録を提供します。
4. **ALB/NLB**: ロードバランシングを提供します。
5. **ECR**: コンテナイメージレジストリを提供します。
6. **EBS/EFS/FSx**: 永続ストレージを提供します。
7. **AWS App Mesh**: AWSは2026年9月30日にサポートを終了しており、App Meshコンソールとリソースにはアクセスできなくなっています。既存の統合は移行する必要があります。新しいデプロイには選択しないでください。
8. **AWS Certificate Manager**: SSL/TLS証明書を管理します。
9. **AWS Secrets Manager**: 機密情報を安全に保存および管理します。
10. **AWS SageMaker**: 機械学習ワークロードを実行します。
11. **AWS Bedrock**: 生成AIモデルを活用します。

## EKSのベストプラクティス

1. **クラスター設計**:
   * 複数のアベイラビリティーゾーンにノードを配置する
   * 適切なインスタンスタイプを選択する
   * ノードグループの戦略を確立する
2. **セキュリティ**:
   * 最小権限の原則を適用する
   * ネットワークポリシーを実装する
   * Pod Security Admissionおよび／またはAdmissionポリシーを使用してPod Security Standardsを適用する。PodSecurityPolicy APIはKubernetes 1.25で削除されました。
   * イメージスキャンと脆弱性管理を行う
3. **ネットワーキング**:
   * 適切なサブネット設計
   * セキュリティグループの設定
   * ローカリティルーティングの活用
4. **モニタリングとログ記録**:
   * CloudWatch Container Insightsを有効にする
   * コントロールプレーンのログ記録を設定する
   * PrometheusとGrafanaを活用する
5. **アップグレード戦略**:
   * 定期的なアップグレードを計画する
   * ブルーグリーンデプロイ戦略を検討する
   * アップグレード前にテストを実施する

## 公式リファレンス

- [EKSのバージョンライフサイクル](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html)
- [コンピューティングと共有責任](https://docs.aws.amazon.com/eks/latest/userguide/what-is-eks.html)
- [AWS Load Balancer Controller](https://docs.aws.amazon.com/eks/latest/userguide/aws-load-balancer-controller.html)
- [EBS CSIとAuto Mode](https://docs.aws.amazon.com/eks/latest/userguide/ebs-csi.html)
- [Hybrid Nodes](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-overview.html)
- [Fargateに関する考慮事項](https://docs.aws.amazon.com/eks/latest/userguide/fargate.html)
- [App Meshのサポート終了に関するお知らせ](https://docs.aws.amazon.com/app-mesh/latest/userguide/what-is-app-mesh.html)
- [EKSの料金](https://aws.amazon.com/eks/pricing/)
- [Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/)

## クイズ

この章で学んだ内容を確認するには、[Amazon EKS入門クイズ](../quizzes/eks/01-eks-introduction-quiz.md)に挑戦してください。
