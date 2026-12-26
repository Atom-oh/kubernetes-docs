# パート 2: KubeRay Operator

> **レビューの基準**: KubeRay 1.8.0 · Ray 2.58.0 · 2026年12月19日（1.7.1から更新: chart valuesとソースリンクはv1.8.0に照らして確認済み。サンプルは再実行していません）

## ラボ環境のセットアップ

サポート対象のKubernetesバージョン、互換性のあるkubectlバージョン、およびHelm 3を用意してください。CPU構成をレビューするだけなら、GPUハードウェアとKarpenterは前提条件ではありません。実際のEKSキャパシティは、既存のマネージドノードグループ、Karpenter、Cluster Autoscaler、またはクラスターで選択しているプロビジョニング構成から確保できます。

ここでの検証範囲は、公式chartのダウンロードとHelmによるネイティブレンダリング、CRDスキーマの確認、およびRay 2.58.0のautoscaler設定ジェネレーターです。**APIサーバーのアドミッション/CEL、コントローラーによる調整、実際のオートスケーリング、GPU実行が確認されたわけではありません。**

## KubeRayの役割

KubeRayはRay CRをPod、Service、および関連リソースに調整します。通常のRayClusterワーカーグループが必ずDeploymentまたはStatefulSetになるとは限りません。通常、RayノードはRay Podに対応し、そのPodをホストするKubernetes/EC2ノードとは別のものです。

Operatorをインストールしても、Rayワークロードは起動しません。RayCluster、RayJob、RayServiceなどのリソースは別途作成してください。また、specの変更が既存のPodに必ずその場で適用されるわけではありません。更新経路を確認してください。

## CRDとFeature Gate

1.8.0 chartには、**RayCluster、RayJob、RayService、RayCronJob**のCRDが含まれます。すべて`ray.io/v1`を提供します。最初の3つは非推奨の`v1alpha1`も引き続き保持します。新しいサンプルでは`v1`を使用します。

| リソース | 役割と範囲 |
|---|---|
| RayCluster | head Podとワーカーグループを管理します。headのみの構成も可能です |
| RayJob | バッチジョブの投入と、オプションでRayClusterのライフサイクルを管理します。既存クラスターとクリーンアップポリシーを区別してください |
| RayService | RayClusterとServeアプリケーションを管理します。アップグレード条件とトラフィック切り替え条件を確認してください |
| RayCronJob | スケジュールに従ってRayJobを作成します。CRDはインストールされますが、コントローラーのFeature Gateはデフォルトで無効です |

chartのデフォルトでは、ベータ版の`RayServiceIncrementalUpgrade` Feature Gateが有効です。mTLS、RayCluster NetworkPolicy、自動History collector injectionのアルファ版Feature Gateは無効です。History Serverのベータ版ステータスと、自動collector injectionのアルファ版ステータスは別のものです。Feature Gateが利用可能でも、そのリソースで該当機能が設定されているとは限りません。

### RayJobのクリーンアップ

`shutdownAfterJobFinishes`のデフォルト値はfalseです。デフォルトの`ttlSecondsAfterFinished: 0`を設定しても有効にはなりません。クリーンアップ、再試行、実行前の期限、および実行期限を明示的に設定してください。バージョン1.7には`deletionStrategy`もあり、従来のonSuccess/onFailureポリシーとdeletionRulesを併用しないなどの制約があります。

共有クラスターの選択と、コントローラーが作成したクラスターのクリーンアップを区別し、先に結果、チェックポイント、ログを保持してください。RayClusterを削除しても、外部アーティファクト/PVCやすべてのEC2料金が自動的に整理されるわけではありません。

### RayServiceのアップグレード

`NewCluster`と`NewClusterWithIncrementalUpgrade`は新しいクラスターを作成します。後者はKubernetes Gateway APIと適切なGatewayClass実装を使用して、トラフィックを段階的に切り替えます。これは、少数のPodをその場でローリング更新するだけの場合とは異なります。

増分アップグレードのFeature Gateは1.7以降デフォルトで有効ですが、戦略、Gatewayの設定、余剰キャパシティ、readiness、drainingの要件は依然として重要です。ダウンタイムゼロは目標であり、すべてのアプリケーションで保証されるものではありません。[パート4](04-ray-serve.md)では、Serveの動作についてさらに詳しく説明します。

## オートスケーリングのレイヤー

`enableInTreeAutoscaling: true`でRay autoscalingを有効にします。KubeRayはhead Podのautoscaler sidecarと必要な権限を設定します。このサンプルでは、バージョンによって異なるデフォルト値に依存せず、`autoscalerOptions.version: v2`を明示的に設定しています。

Ray autoscalerはタスク、アクター、配置/リソース要求、および必要なワーカーグループのサイズを確認し、KubeRayがPodを調整します。`numOfHosts`を設定した場合、グループの1つのレプリカが複数のRay Podに対応することがあるため、`replicas == Pod count`が常に成り立つとは限りません。

KubernetesはPodを配置し、Karpenterなどのプロビジョナーはスケジュールできない要件に対するEC2キャパシティを供給します。イメージのpull、PVC、権限、またはクォータが原因でPendingになったPodは、ノードを追加しても必ず解決するとは限りません。Karpenterのconsolidationとdrift処理も、それぞれ別の制御動作です。

Ray 2.58.0の設定ジェネレーターでは、グローバルなアイドルタイムアウトのデフォルトは60秒です。グループレベルのアイドルタイムアウトで動作を上書きできる場合があります。最小/最大レプリカ数、アクティビティ、ポーリング、drainingの条件があるため、60秒後ちょうどにPodが削除されるという約束ではありません。

![KubeRayはRayClusterのdesired stateをPodに調整し、Ray autoscalerはワークロード需要に基づいてワーカーキャパシティを要求します。Kubernetesによる配置とEC2のプロビジョニングは、それぞれ別のレイヤーで動作します。](../../.gitbook/assets/en-ai-ml-ray-02-kuberay-operator-0.png)

[インタラクティブ図](https://www.atomai.click/kubernetes-docs/archmaps/en-ai-ml-ray-02-kuberay-operator-0.html)

## CPU/GPUリソースの宣言

**PodのGPU limitだけが常に設定の唯一の情報源とは限りません**。確認したコードでは、構造化されたグループの`resources`、`rayStartParams`、および最初のRayコンテナのlimits/requestsに優先順位を適用します。明示的な`num-gpus`がコンテナのGPU limitで無条件に上書きされるわけではありません。

Ray 2.58.0のネイティブ設定チェックでは、limit 1からGPU 1、`rayStartParams.num-gpus=2`からGPU 2、構造化されたグループの`resources.GPU=3`からGPU 3が生成されました。これは**物理GPUを増やすものではありません**。Kubernetes limits、device plugin、ドライバー、Rayの論理リソース、および利用可能なハードウェアを整合させてください。

最小レプリカ数やCPU/配置要件もGPUグループのサイズに影響する場合があります。GPU Podは、GPUタスクがPendingになった場合に限って出現するとは限りません。また、Rayの論理CPU設定とコンテナによる制限も区別してください。

## Operatorのインストールとアップグレード

```bash
helm repo add kuberay https://ray-project.github.io/kuberay-helm/
helm repo update kuberay
helm pull kuberay/kuberay-operator --version 1.8.0 --untar --untardir ./vendor
helm template kuberay-operator ./vendor/kuberay-operator \
  --namespace kuberay-system --include-crds > operator.rendered.yaml
```

CRD、RBAC、namespaceの監視範囲、およびFeature Gateを確認してください。chartのデフォルトではleader electionが有効で、クラスター全体を監視します。監視範囲を絞る場合は、`singleNamespaceInstall`、`watchNamespace`、および関連するRBAC設定を合わせて確認してください。

contextと管理者権限を確認してから、実際にインストールしてください。

```bash
helm upgrade --install kuberay-operator kuberay/kuberay-operator \
  --version 1.8.0 --namespace kuberay-system --create-namespace
kubectl rollout status deployment/kuberay-operator -n kuberay-system
```

Helmの`crds/`の仕組みでは、既存のCRDは**自動的にアップグレードも削除もされません**。chartのアップグレードでスキーマが更新されたと思い込まないでください。保存済みのCRとAPIバージョンの互換性を確認してから、リリースに適した方法でCRDを別途更新してください。CRDを削除すると、そのカスタムリソースも削除される場合があります。

## 最小限のCPU構成

このサンプルでは、`ray-demo` namespaceが存在することを前提としています。CRDスキーマは検証済みですが、コントローラーの実行、イメージの起動、オートスケーリングは確認していません。

```yaml
apiVersion: ray.io/v1
kind: RayCluster
metadata:
  name: ray-cpu-demo
  namespace: ray-demo
spec:
  rayVersion: '2.58.0'
  enableInTreeAutoscaling: true
  autoscalerOptions:
    version: v2
    idleTimeoutSeconds: 60
  headGroupSpec:
    serviceType: ClusterIP
    rayStartParams:
      num-cpus: '0'
    template:
      spec:
        containers:
          - name: ray-head
            image: rayproject/ray:2.58.0-py312
            resources:
              requests:
                cpu: '1'
                memory: 2Gi
              limits:
                cpu: '1'
                memory: 2Gi
  workerGroupSpecs:
    - groupName: cpu
      replicas: 0
      minReplicas: 0
      maxReplicas: 2
      rayStartParams: {}
      template:
        spec:
          containers:
            - name: ray-worker
              image: rayproject/ray:2.58.0-py312
              resources:
                requests:
                  cpu: '1'
                  memory: 2Gi
                limits:
                  cpu: '1'
                  memory: 2Gi
```

完全なスキーマフィクスチャでは、headとワーカーに`rayproject/ray:2.58.0-py312`を使用し、requestsとlimitsをCPU 1/memory 2 GiBに設定しています。`rayVersion`を設定しても、コンテナイメージ自体はアップグレードされません。runtime、Python、イメージの互換性も確認してください。

dashboard、Ray Client、ジョブ投入のエントリーポイントへのアクセスは、信頼できる主体に限定してください。Token認証は別途設定するものであり、すべてのアプリケーションエンドポイントに対するTLSやアクセス制御ではありません。組織のポリシーに従ってSecretの受け渡し方法を確認し、機密性の高いtokenを公開マニフェストやログに含めないでください。

## 主なソース

- [KubeRay 1.8.0リリース](https://github.com/ray-project/kuberay/releases/tag/v1.8.0)
- [1.8.0 chart values](https://github.com/ray-project/kuberay/blob/v1.8.0/helm-chart/kuberay-operator/values.yaml)
- [Pod/リソースの構築](https://github.com/ray-project/kuberay/blob/v1.8.0/ray-operator/controllers/ray/common/pod.go)
- [Ray 2.58.0 autoscaler設定](https://github.com/ray-project/ray/blob/ray-2.58.0/python/ray/autoscaler/_private/kuberay/autoscaling_config.py)
- [RayJob API](https://github.com/ray-project/kuberay/blob/v1.8.0/ray-operator/apis/ray/v1/rayjob_types.go)
- [RayService API](https://github.com/ray-project/kuberay/blob/v1.8.0/ray-operator/apis/ray/v1/rayservice_types.go)
- [HelmのCRDライフサイクル](https://helm.sh/docs/chart_best_practices/custom_resource_definitions/)

[次へ: Train/Tune](03-ray-train-tune.md) · [メインページ](README.md) · [クイズ](../../quizzes/ai-ml/ray/02-kuberay-operator-quiz.md)
