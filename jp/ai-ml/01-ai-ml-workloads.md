# AI/MLワークロード

> **レビュー基準**: GPU Operator 26.7.3 / NVIDIA device plugin 0.20.2 / FSx CSI 1.11.0
> **最終更新日**: 2026年12月19日

Kubernetesは、AI/MLワークロードを実行するための強力なプラットフォームです。この章では、EKSでAI/MLワークロードを実行する方法を学び、ベストプラクティスを確認します。

## AI/MLワークロードの特性

AI/MLワークロードには、一般的なアプリケーションワークロードとは異なる特性があります。

![AI/MLワークロードの各段階では、GPU、CPU、メモリ、ネットワークの要件が異なります。](../.gitbook/assets/en-ai-ml-01-ai-ml-workloads-0.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-01-ai-ml-workloads-0.html)

1. **リソース集約型**: GPU、高性能CPU、大容量メモリなど、多くのコンピューティングリソースが必要です。
2. **データ集約型**: 大規模なデータセットに高速にアクセスする必要があります。
3. **分散処理**: 大規模なモデルのトレーニングには、複数のノードにまたがる分散処理が必要です。
4. **多様なワークロード**: トレーニング、推論、データの前処理など、さまざまな種類のワークロードが含まれます。

## AI/ML設計における考慮事項

選択したフレームワーク、イメージ、デバイス、Kubernetesバージョンでサポートされていることを確認してください。

### 1. 大規模言語モデル（LLM）のデプロイ

大規模言語モデル（LLM）は、近年のAIにおいて最も注目されている技術の一つです。KubernetesでLLMを効率的にデプロイする際の主な考慮事項は次のとおりです。

- **モデルシャーディング**: 大規模なモデルを複数のGPUに分散する
- **精度の選択**: FP16/BF16による計算とINT8/INT4による量子化を区別し、精度とデバイスのサポートを検証する
- **推論の最適化**: vLLM、TensorRT、ONNX Runtimeなどを使って推論性能を向上させる
- **スケーリング戦略**: 水平スケーリングによってスループットを向上させる

### 2. AIオーケストレーションフレームワーク

Kubernetes上のAI/MLワークロードを管理するための専用オーケストレーションフレームワークは次のとおりです。

- **Kubeflow**: 機械学習ワークフローのための包括的なプラットフォーム
- **Ray on Kubernetes**: 分散コンピューティングフレームワーク
- **KServe**: Knative/Standardなどの方式による推論管理
- **Seldon Core**: モデルのサービングと監視

### 3. GPU共有と最適化

GPUリソースを効率的に利用するための技術は次のとおりです。

- **MIG（Multi-Instance GPU）**: NVIDIA A100/H100 GPUの分割
- **共有方式**: MPSとタイムスライシングは互いに異なり、分離性やサポートの面でもMIGとは異なる
- **動的割り当て**: 必要に応じたGPUリソースの動的な割り当て
- **GPU Operator**: KubernetesにおけるGPU管理の自動化

### 4. MLOpsとGitOpsの統合

AI/MLのライフサイクル管理にDevOpsの原則を適用します。

- **モデルのバージョン管理**: Gitと連携したモデルのバージョン管理
- **CI/CDパイプライン**: モデルのトレーニングとデプロイの自動化
- **A/Bテストとカナリアリリース**: 実験的な比較と段階的なロールアウトでは、目標や指標が異なる
- **監視とフィードバックループ**: モデルの性能監視と再トレーニング

### 5. ベクトルデータベースの統合

埋め込み表現とセマンティック検索のために、ベクトルデータベースを統合します。

- **Pinecone**: マネージドベクトル検索
- **Milvus**: オープンソースのベクトルデータベース
- **Faiss**: Facebook AIによる効率的な類似検索ライブラリ
- **OpenSearch**: ベクトル検索機能を備えた検索エンジン

バッチ推論とオンライン推論では、目標とするレイテンシーやスループットが異なります。

## EKSでのAI/MLインフラストラクチャ構成

![ストレージ、ネットワーク、AWS統合を明示的に構成したEKSノードの例。](../.gitbook/assets/en-ai-ml-01-ai-ml-workloads-1.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-01-ai-ml-workloads-1.html)

### ノードタイプの選択

以下は容量の例であり、現在利用できる全インスタンスタイプの一覧やランキングではありません。リージョンでの提供状況、クォータ、CPUアーキテクチャ、GPUメモリ、ソフトウェアの互換性を確認してください。

1. **GPUインスタンス**:
   - p4d.24xlarge: NVIDIA A100 GPUを8基、GPUメモリ320GB
   - p3.16xlarge: NVIDIA V100 GPUを8基、GPUメモリ128GB
   - g5.xlarge~g5.48xlarge: NVIDIA A10G GPU、最大8基
   - g4dn.12xlarge: T4 GPUを4基、g4dn.16xlarge: T4 GPUを1基（インスタンスサイズとGPU数は単調には増加しません）

2. **CPU最適化インスタンス**:
   - c6i.32xlarge: 128 vCPU、メモリ256GB
   - c7g.16xlarge: 64 vCPU（AWS Graviton3）、メモリ128GB

3. **メモリ最適化インスタンス**:
   - r6i.32xlarge: 128 vCPU、メモリ1024GB
   - x2gd.16xlarge: 64 vCPU、メモリ1024GB

4. **Inferentiaインスタンス**:
   - inf1.24xlarge: AWS Inferentiaチップを16基、96 vCPU、メモリ192GB

5. **Trainiumインスタンス**:
   - trn1.32xlarge: AWS Trainiumチップを16基、128 vCPU、メモリ512GB

### ストレージ構成

AI/MLワークロードには高性能ストレージが必要です。

1. **Amazon EBS**:
   - gp3: 汎用SSDストレージのデフォルト
   - io2: 高性能SSDストレージ
   - st1: スループット最適化HDDストレージ

2. **Amazon EFS**:
   - 複数のノードから共有データにアクセスする必要がある場合に便利
   - パフォーマンスモード: General Purposeを推奨。旧世代のMax I/OはElasticスループットと互換性がありません
   - スループットモード: Elastic、Provisioned、Burstingがあります。ワークロードの要件、料金、制限を比較してください

3. **Amazon FSx for Lustre**:
   - 高性能な並列ファイルシステム
   - 大規模なデータセットへの高速アクセスを提供
   - S3統合により、データのインポートとエクスポートを簡素化

4. **Amazon S3**:
   - 大規模なデータセットを保存
   - トレーニングデータとモデル成果物を保存

### ネットワーク構成

分散トレーニングのためのネットワーク構成は次のとおりです。

1. **クラスター配置グループ**:
   - ノード間のレイテンシーを最小限に抑える
   - ノードを同じアベイラビリティーゾーン内に配置する

2. **拡張ネットワーキング**:
   - Elastic Network Adapter（ENA）
   - ENA Express
   - Elastic Fabric Adapter（EFA）

3. **VPC CNIの構成**:
   - 大規模なPodデプロイに対応するIPアドレス管理
   - セカンダリIPアドレス範囲の構成

## AI/MLワークロードのデプロイ

![AMIに含まれるGPUレイヤー、Operatorが管理する機能、トレーニングおよびサービング用コンポーネント。](../.gitbook/assets/en-ai-ml-01-ai-ml-workloads-2.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-01-ai-ml-workloads-2.html)

### NVIDIA GPU Operatorとデバイス割り当て

EKS AL2023 NVIDIA AMIにはドライバーとContainer Toolkitがすでに含まれているため、GPU Operatorによるそれらのインストールを無効にしてください。デバイスプラグイン/DRAドライバーは含まれていないため、構成が必要です。Bottlerocket NVIDIA AMIにはデバイスプラグインが含まれています。同じ機能を重複して管理するコンポーネントをインストールしないでください。

このコマンドは、レビュー済みのOperator Chartを**ローカルでレンダリング**します。デプロイする前に、ClusterPolicy/RBACと実際のインストール要件を確認してください。

```bash
# AL2023 NVIDIA AMI profile: host driver/toolkit are already installed.
helm repo add nvidia https://helm.ngc.nvidia.com/nvidia
helm repo update nvidia
helm template gpu-operator nvidia/gpu-operator \
  --version v26.7.3 --namespace gpu-operator \
  --set driver.enabled=false --set toolkit.enabled=false \
  > gpu-operator.rendered.yaml
```

NVIDIAの拡張リソースは `nvidia.com/gpu` です。整数のlimitsを指定すると同じ値のrequestも指定されたものとみなされます。両方を指定する場合は、値が一致していなければなりません。`0.5` は有効なGPU割り当てではありません。このCUDA 12.8イメージは説明用です。デプロイ前にホストドライバーとアーキテクチャの互換性を確認し、イメージダイジェストを固定してください。このレビューではGPUの実行テストを行っていません。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gpu-allocation-check
spec:
  restartPolicy: Never
  containers:
    - name: check
      image: nvidia/cuda:12.8.1-base-ubuntu22.04
      command: ["nvidia-smi", "-L"]
      resources:
        requests:
          cpu: "100m"
          memory: 128Mi
        limits:
          memory: 256Mi
          nvidia.com/gpu: 1
```

### Kubeflowと分散トレーニング

masterブランチの1行インストールではなく、固定された[26.03.1のインストールガイド](kubeflow/01-architecture-installation.md)を使用して、依存関係、ID、ストレージを確認してください。サービングプロジェクトはKServeです。KFServingは以前の名称です。

分散実行には、[Trainer](kubeflow/05-training-operator.md)、レガシーなTFJob/PyTorchJob、または別個のMPI Operatorを使用できます。MPI Operator APIと、インストール済みのCRD/バージョンに基づくレガシーなTraining Operatorを区別してください。JobコントローラーがPodを作成し、MPIランチャーまたはtorchrunがプロセスを起動します。

単一のPodではtorchrun --nnodes=2を実行できません。また、実在しないPod DNS名を指定してもランデブーは実現できません。実際のトレーニングコード/イメージ、ワーカー数、Service/DNS、ランク/バックエンド、データのシャーディング、チェックポイント/タイムアウト/再試行の動作を指定してください。Gangスケジューリングには別途、ポリシー/スケジューラーのサポートが必要です。

![Podの作成とプロセスの起動は、NCCL、AWS OFI NCCL、libfabric、EFAによる通信、および構成済みチェックポイントのエクスポートとは別の処理です。](../.gitbook/assets/en-ai-ml-01-ai-ml-workloads-3.png)

[🔍 インタラクティブ図](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-01-ai-ml-workloads-3.html)

EFA上でNCCLを使う場合、経路はAWS OFI NCCLプラグイン → libfabric → EFAです。MPIはプロセスを起動できますが、NCCLに必須のトランスポート層ではありません。ENA/EFA、GPUDirect、セキュリティグループ、AMI、ライブラリをそれぞれ個別に検証してください。Multus/SR-IOVやデバイスのhostPathマウントだけでは、EKS上のEFA/GPUDirectは構成されません。

### モデルサービング

[KServe](kubeflow/06-kserve.md)のKnative/Standardモード、ランタイム/モデル形式、URIアクセス、プロトコル、GPUデバイス構成を確認してください。GPU requestを指定しただけでは、GPU推論は有効になりません。Tritonでは、モデルリポジトリ、バックエンド構成、readinessの検証も必要です。

TorchServeは、アクティブなメンテナンスもセキュリティ修正の予定もないことを公表しているため、新規デプロイ向けのメンテナンス対象のデフォルトとしては適していません。認証されていないLoadBalancerを通じて、推論、管理、メトリクスの各ポートをまとめて公開しないでください。認証付きのIngressと、適切な内部管理アクセスを構成してください。

![認証されたリクエスト経路、モデル/イメージへのアクセス、レプリカ/リソースの個別調整。](../.gitbook/assets/en-ai-ml-01-ai-ml-workloads-4.png)

[🔍 インタラクティブ図](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-01-ai-ml-workloads-4.html)

## AI/MLワークロードの最適化

![GPU、トレーニング、ストレージ、コストの最適化には、実際のワークロードでの測定が必要です。](../.gitbook/assets/en-ai-ml-01-ai-ml-workloads-5.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-01-ai-ml-workloads-5.html)

### GPU共有とメモリ

タイムスライシングはGPUへの共有アクセスを提供しますが、メモリ/障害の分離や、性能の比例配分を保証するものではありません。MPSは別個の制御デーモンを使用します。レビュー対象のプラグインドキュメントでは、サポートは実験的とされ、MIGが有効なデバイスは対象外です。RuntimeClassと特権付きMPS Podを用意しただけでは、ノード全体の共有は構成されません。

これは単体のdevice-plugin構成です。GPU Operatorがプラグインを管理している場合は、代わりにその管理元が提供する構成方法を使用してください。

```yaml
# device-plugin-sharing.yaml: NVIDIA device plugin configuration, not a Pod.
version: v1
sharing:
  timeSlicing:
    renameByDefault: true
    failRequestsGreaterThanOne: true
    resources:
      - name: nvidia.com/gpu
        replicas: 2
```

```bash
# Alternative to an operator-owned plugin; do not install a second owner.
helm repo add nvdp https://nvidia.github.io/k8s-device-plugin
helm repo update nvdp
helm template nvdp nvdp/nvidia-device-plugin \
  --version 0.20.2 --namespace nvidia-device-plugin \
  --set config.default=shared \
  --set-file config.map.shared=device-plugin-sharing.yaml \
  > device-plugin.rendered.yaml
```

これによりnvidia.com/gpu.sharedが公開されます。Podでは、このリソースに対して整数の1を要求します。replicas=2でも、GPUメモリが半分ずつ使えることは保証されません。実際のGPUハードウェアで、対象ノード、割り当て、競合を検証してください。

### 配置とトポロジー

ゾーン/リージョンのアノテーションでは、Podの配置は制御できません。実際のノードラベルを対象とするnodeSelector/affinityを使用してください。anti-affinity/spreadセレクターでは、Podラベルも一致させる必要があります。以下の例では、実際のAZに置き換えてください。同じAZへの配置、ノード間への分散、Gang admissionはそれぞれ異なる制約です。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: placement-check
  labels:
    app: placement-check
spec:
  restartPolicy: Never
  nodeSelector:
    topology.kubernetes.io/zone: us-west-2a
  affinity:
    podAntiAffinity:
      preferredDuringSchedulingIgnoredDuringExecution:
        - weight: 100
          podAffinityTerm:
            labelSelector:
              matchLabels:
                app: placement-check
            topologyKey: kubernetes.io/hostname
  containers:
    - name: check
      image: python:3.12-slim
      command: ["python", "-c", "print('placement check')"]
      resources:
        requests:
          cpu: "100m"
          memory: 64Mi
        limits:
          cpu: "1"
          memory: 128Mi
```

### ストレージとキャッシュ

静的なFSx CSIプロビジョニングでは、既存の**ファイルシステム**をPV/PVCに接続します。ファイルシステムID、DNS、マウント名、容量、名前空間は実際の値に置き換えてください。Retainにより、ファイルシステムが自動削除されるのを防げますが、別途クリーンアップするまで料金が発生します。

```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: ml-fsx-existing
spec:
  capacity:
    storage: 1200Gi
  volumeMode: Filesystem
  accessModes: [ReadWriteMany]
  storageClassName: ""
  persistentVolumeReclaimPolicy: Retain
  mountOptions: [flock]
  csi:
    driver: fsx.csi.aws.com
    volumeHandle: fs-0123456789abcdef0
    volumeAttributes:
      dnsname: fs-0123456789abcdef0.fsx.us-west-2.amazonaws.com
      mountname: replace-with-actual-mount-name
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: ml-dataset
  namespace: ml-workloads
spec:
  accessModes: [ReadWriteMany]
  storageClassName: ""
  volumeName: ml-fsx-existing
  resources:
    requests:
      storage: 1200Gi
```

動的プロビジョニングでは、StorageClass/PVCからファイルシステムを作成します。静的なvolumeHandle/DNS設定をStorageClassに指定したり、定義されていないfsx.aws.k8s.io/Lustreリソースを混在させたりしないでください。[ドライバーの動的プロビジョニング例](https://github.com/kubernetes-sigs/aws-fsx-csi-driver/tree/v1.11.0/examples/kubernetes/dynamic_provisioning)を使用し、デプロイタイプ固有のスループット/バックアップのルールを確認してください。SCRATCH_2では、永続ストレージ専用のオプションを使用できません。

Alluxioのworker DaemonSetだけでは、完全なキャッシュデプロイにはなりません。master/workerの役割、パス、メモリ、ネットワーク、一貫性、保持期間を設計してください。実際にマウントしたPVC上の別のテストパスでベンチマークを実施してください。マウントされていない/dataに対するFIOでは、FSxの性能は測定できません。

## 監視とログ

![Prometheusのメトリクス、Alertmanagerの通知、Grafanaのクエリ、構成済みFluent Bitログ出力。](../.gitbook/assets/en-ai-ml-01-ai-ml-workloads-6.png)

[🔍 インタラクティブ図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-01-ai-ml-workloads-6.html)

### PrometheusとGrafana

DCGM ExporterはGPUメトリクスを提供します。これはdevice-pluginが提供する割り当て可能な容量とは異なります。Operatorが管理するexporterと別のDaemonSetが重複しないようにしてください。containerd環境では、Dockerソケットのマウントは必要ありません。

ServiceMonitorが選択するのは、Podラベルではなく**Serviceのラベルと名前付きポート**です。これらの値をインストール済みexporterのServiceに合わせ、PrometheusがServiceMonitorの名前空間/ラベルも選択することを確認してください。

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: gpu-metrics
  namespace: monitoring
spec:
  namespaceSelector:
    matchNames: [gpu-operator]
  selector:
    matchLabels:
      app: nvidia-dcgm-exporter
  endpoints:
    - port: gpu-metrics
      interval: 15s
```

GPUの使用率/メモリ/エラーを、アプリケーションのリクエスト、エラー、レイテンシーヒストグラムと併せて観測してください。精度を評価するには、正解データを用いた評価経路が必要です。レプリカを増やしてもモデル品質は向上しません。古いGrafanaのgraph/flot JSONを、現在の時系列/ゲージ形式と実際のデータソースUIDに置き換え、インポートを検証してください。

### ログ収集

containerdのCRIログのフレーミングとアプリケーションJSONは、異なるレイヤーです。Fluent BitのCRI/複数行パーサー、パス、positionデータベース/ローテーション、Kubernetesメタデータ用RBACを構成してください。削除済みのElasticsearch/OpenSearchドキュメントタイプや、定義されていないパーサー名をコピーしないでください。CloudWatch/出力統合には、イメージのプラグイン、ワークロードIAM、ネットワークアクセスが必要です。機密性の高いモデルのペイロードと、リトライバッファの増大を管理してください。選択した収集方法については、[オブザーバビリティガイド](../observability/README.md)を参照してください。

## コスト最適化

### Spotとノードプロビジョニング

Spotの中断/容量不足に備えるには、外部チェックポイント、再試行/冪等性、復旧時間の検証が必要です。[Karpenterガイド](../autoscaling/02-karpenter.md)に記載されている現在のNodePool/EC2NodeClass構成を使用してください。イメージ/AMIのリビジョン、taints/tolerations、制限、中断処理も含めて確認してください。CPU/GPUノードグループを混在させることと、EKS Hybrid Nodes製品を使用することは別のものです。

### HPAとメトリクス

metrics-serverが提供するCPU/メモリのHPA Resourceメトリクスを使用してください。nvidia.com/gpuの割り当ては、GPU使用率のResourceメトリクスではありません。GPU/requestのシグナルには、exporterとカスタム/外部メトリクスアダプターが必要です。

この例では、アダプターが**名前空間/Pod単位**で公開するRPSを使用します。対象のDeploymentとアダプターは別途インストールする必要があります。100 RPSは説明用の目標値であり、測定によって調整してください。同じレプリカ数を複数のHPA/KEDAコントローラーが制御しないようにし、スケーリングを担うコンポーネントを一つにしてください。

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: inference-hpa
  namespace: ml-workloads
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: inference-service
  minReplicas: 1
  maxReplicas: 10
  metrics:
    - type: Pods
      pods:
        metric:
          name: inference_requests_per_second
        target:
          type: AverageValue
          averageValue: "100"
```

集計/ラベルのグループ化が不適切だと、アダプターがPod単位の値を返せないことがあります。ヒストグラムのパーセンタイルやモデル精度は、比例配分型HPAのシグナルとして自動的に適切なものではありません。負荷/キュー/レイテンシー/使用率と、達成したスループットを併せて測定してください。Podを減らしても、ノードが終了するまでEC2料金が発生し続ける場合があります。時刻だけではオンデマンド料金は下がりません。

### データとモデルへのアクセス

Kubernetes RBACはAPIアクセスを制御し、S3/KMSの権限にはワークロードIAMを使用します。大容量のモデルや復号キーをSecretや環境変数に保存するのではなく、オブジェクトストレージ、暗号化、ファイルベースの認証情報を使用してください。Secretのbase64エンコードは暗号化ではありません。同じpeer内のNetworkPolicyのnamespaceSelectorとpodSelectorはAND条件で、別々のエントリーはOR条件です。実際のDNS/ストレージ/メトリクスの通信方向も許可してください。

## 検証と参考資料

この章は、公式のGPU Operator/device-plugin Helmレンダリングとマニフェスト/構成のレビューに基づいて修正されました。GPUの実動作、FSxの作成/マウント、分散トレーニング、サービング、自動スケーリングの実行テストは行っていません。対象環境でコンポーネントのバージョンとノード要件を検証してください。

- [EKS高速化AMI](https://docs.aws.amazon.com/eks/latest/userguide/ml-eks-optimized-ami.html)
- [KubernetesのGPUスケジューリング](https://kubernetes.io/docs/tasks/manage-gpus/scheduling-gpus/)
- [NVIDIA device plugin 0.20.2](https://github.com/NVIDIA/k8s-device-plugin/tree/v0.20.2)
- [FSx CSI 1.11.0](https://github.com/kubernetes-sigs/aws-fsx-csi-driver/tree/v1.11.0)
- [EFSのパフォーマンスモード](https://docs.aws.amazon.com/efs/latest/ug/performance.html)
- [Kubernetes HPA](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/)

## クイズ

この章で学んだ内容を確認するには、[トピッククイズ](../quizzes/ai-ml/03-ai-ml-workloads-quiz.md)に挑戦してください。
