# Istioのインストールと初期設定

> **最終更新日**: 2026年12月19日 · インストール固定バージョン: Istio 1.32.2

2026年12月19日現在、Istio 1.32.2が最新の安定版です。2026年12月17日にISTIO-SECURITY-2026-011の修正を含めて公開され、Istio 1.32.0は2026年11月9日にGAとなりました。以下のコマンド例の固定バージョンは1.31.2から1.32.2に変更されています。1.32.2のチャートアーカイブはダウンロードして内容を確認しましたが、このレビューではレンダリングしていないため、適用する前に選択したチャートをレンダリングして確認してください。

このドキュメントでは、Amazon EKSクラスターにIstioをインストールし、初期設定を行う方法を説明します。

## 目次

1. [前提条件](#prerequisites)
2. [インストール方法の選択](#choosing-an-installation-method)
3. [istioctlを使用したインストール](#installation-using-istioctl)
4. [Helmを使用したインストール](#installation-using-helm)
5. [istioctlを使用した宣言的なインストール](#declarative-installation-with-istioctl)
6. [インストールプロファイル](#installation-profiles)
7. [インストールの確認](#installation-verification)
8. [サンプルアプリケーションのデプロイ](#sample-application-deployment)
9. [Istioの削除](#istio-removal)
10. [トラブルシューティング](#troubleshooting)

## 前提条件

Istioをインストールする前に、次の要件を満たしている必要があります。

### 1. Amazon EKSクラスター

- **Kubernetesのバージョン**: Istio 1.32のサポート範囲（Istio 1.32.0のリリース告知によると1.33～1.37）とAmazon EKSのサポート範囲の両方に含まれるクラスターのバージョンを選択してください。2026年12月19日現在、EKSの標準サポート対象は1.35～1.37、延長サポート対象は1.32～1.34です。[Istioの対応表](https://istio.io/latest/docs/releases/supported-releases/)と[EKSのライフサイクル](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html)の両方を確認してください。
- **ノードの種類**: ワーカーノードは最低2台（推奨: 3台以上）
- **ノードのサイズ**: 最低2 vCPU、4GB RAM（推奨: t3.medium以上）

以下の例は、Linux EC2ワーカーノードを対象としています。これらのIstioインストール方法で必要となるDaemonSetや特権付きネットワーキングは、Fargateでは実行できません。EKS Auto Modeではネットワーキングとロードバランシングの管理モデルが異なるため、前提条件を別途確認してください。

### 2. kubectlのインストールと設定

```bash
# Verify kubectl installation
kubectl version --client

# Verify EKS cluster connection
kubectl get nodes
```

### 3. 必要なツール

- **AWS CLI**: 2.x以降
- **eksctl**: （任意）クラスター管理用
- **Helm**: 現在サポートされているHelm 3またはHelm 4のリリース（最低3.6。公式のインストールガイドを参照）

### 4. クラスターのリソース

以下は計画用の参考リクエストであり、すべての環境に共通する最低要件ではありません。実測した負荷に基づいてサイズを決めてください。
- **コントロールプレーン**: 1 vCPU、1.5GB RAM
- **Sidecar（Podあたり）**: 0.1 vCPU、128MB RAM

## インストール方法の選択

サポートされているインストール方法を1つ選択してください。同じコントロールプレーンにistioctlによるインストールとHelmによるインストールを両方実行しないでください。

| 方法 | メリット | デメリット | 推奨される用途 |
|------|------|------|---------------|
| **istioctl** | シンプルで高速、検証機能を提供 | 自動化では明示的な調整が必要 | 開発環境と本番環境 |
| **Helm** | GitOpsと親和性が高く、バージョン管理が容易 | 設定が複雑になる場合がある | 本番環境、CI/CDパイプライン |

## istioctlを使用したインストール

istioctlはIstioの公式CLIツールで、最も簡単なインストール方法です。

### 1. istioctlをインストールする

```bash
# Download the latest stable release (1.32.2)
curl -fsSL https://istio.io/downloadIstio | ISTIO_VERSION=1.32.2 sh -

# Add istioctl to PATH
cd istio-1.32.2
export PATH=$PWD/bin:$PATH

# Verify installation
istioctl version
```

### 2. インストール前のクラスター検証

```bash
# Verify cluster meets Istio installation requirements
istioctl x precheck
```

### 3. Istioをインストールする

```bash
# Install with default profile
istioctl install --set profile=default -y

# Check installation progress
kubectl get pods -n istio-system
```

### 4. インストールを確認する

```bash
# Check Istio components
kubectl get all -n istio-system

# Check istiod logs
kubectl logs -n istio-system -l app=istiod
```

## Helmを使用したインストール

istiod 1.32.2のチャートアーカイブには`eks`プラットフォームプロファイル（`files/profile-platform-eks.yaml`）が含まれていません（2026年12月19日に確認）。以下のチャート例ではバージョンを1.32.2に固定していますが、このレビューではチャートをレンダリングしていません。インストール前に選択したチャートを確認してください。プロファイルが存在すると仮定せず、これらの例では`global.platform=eks`を省略し、明示的なEKSの前提条件とロードバランサーの設定を使用しています。

Helmは、GitOpsのワークフローに適したKubernetesのパッケージマネージャーです。

### 1. Helmリポジトリを追加する

```bash
# Add Istio Helm repository
helm repo add istio https://blob.istio.io/istio-release/charts
helm repo update
```

### 2. istio-baseをインストールする

istio-baseはIstioのCRD（カスタムリソース定義）をインストールします。

```bash
# Create istio-system namespace
kubectl create namespace istio-system

# Install istio-base chart
helm install istio-base istio/base \
  -n istio-system \
  --set defaultRevision=default \
  --version 1.32.2
```

### 3. istiodをインストールする

istiodはIstioのコントロールプレーンです。

```bash
# Install istiod chart
helm install istiod istio/istiod \
  -n istio-system \
  --version 1.32.2 \
  --wait
```

### 4. Istio Ingress Gatewayをインストールする（任意）

```bash
# Verify the gateway namespace
kubectl get namespace istio-system

# Install Istio Ingress Gateway
helm install istio-ingressgateway istio/gateway \
  -n istio-system \
  --set labels.istio=ingressgateway \
  --set labels.app=istio-ingressgateway \
  --version 1.32.2 \
  --wait
```

### 5. values.yamlを使用したカスタムインストール

```yaml
# values.yaml
global:
  hub: docker.io/istio
  tag: 1.32.2

autoscaleEnabled: true
autoscaleMin: 2
autoscaleMax: 5
resources:
  requests:
    cpu: 500m
    memory: 2048Mi

meshConfig:
  accessLogFile: /dev/stdout
```

```bash
# Install using values.yaml file
helm upgrade --install istiod istio/istiod \
  -n istio-system \
  --version 1.32.2 \
  -f values.yaml \
  --wait
```

## istioctlを使用した宣言的なインストール

アップストリームのクラスター内Operatorは1.23で非推奨となり、1.24で削除されました。`istioctl operator init/remove`や、IstioOperatorオブジェクトをクラスターに適用する方法は、現在のインストール方法ではありません。[IstioOperatorのファイル形式は、istioctlへの入力として引き続きサポートされています](https://istio.io/latest/blog/2024/in-cluster-operator-deprecation-announcement/)。

```yaml
# istio-operator.yaml
apiVersion: install.istio.io/v1alpha1
kind: IstioOperator
metadata:
  name: istio-control-plane
  namespace: istio-system
spec:
  profile: default
  meshConfig:
    accessLogFile: /dev/stdout
  components:
    pilot:
      k8s:
        resources:
          requests:
            cpu: 500m
            memory: 2Gi
          limits:
            cpu: 1000m
            memory: 4Gi
        hpaSpec:
          minReplicas: 2
          maxReplicas: 5
```

```bash
istioctl install -f istio-operator.yaml
kubectl rollout status deployment/istiod -n istio-system
```

## インストールプロファイル

Istioには、さまざまな用途に対応する複数のプロファイルが用意されています。

### 利用可能なプロファイル

| プロファイル | 説明 | コンポーネント | 推奨用途 |
|-------|------|----------|----------|
| **default** | 本番デプロイ向けのデフォルト設定 | istiod, ingress gateway | ほとんどの本番環境 |
| **demo** | デモ用の設定。すべての機能が含まれるわけではない | istiod, ingress gateway, egress gateway, 高いトレースサンプリング率 | 開発環境とデモ |
| **minimal** | 最小限のコンポーネントのみをインストール | istiodのみ | リソースが限られた環境 |
| **remote** | マルチクラスター環境のリモートクラスター向け | - | マルチクラスター構成 |
| **empty** | デフォルト設定なし | - | すべてをカスタム設定する場合 |
| **preview** | 試験的な機能を含む | 各種試験的な機能 | テスト環境 |
| **ambient** | Sidecarを使用しないL4メッシュ | istiod, CNI, ztunnel。L7 waypointは別途設定 | Ambientデプロイ |

コンポーネント一覧はistioctlに適用されます。Helmでは各チャートを個別にインストールする必要があり、プロファイルを指定しても他のチャートはインストールされません。

### プロファイルを確認する

```bash
helm show values istio/istiod --version 1.32.2
istioctl manifest generate --set profile=default > default.yaml
istioctl manifest generate --set profile=demo > demo.yaml
diff -u default.yaml demo.yaml
```

### プロファイルを指定してインストールする

```bash
# Install with demo profile
istioctl install --set profile=demo -y

# Install with minimal profile
istioctl install --set profile=minimal -y
```

### プロファイルをカスタマイズする

```bash
# Modify specific settings based on profile
istioctl install --set profile=default \
  --set meshConfig.accessLogFile=/dev/stdout \
  --set components.pilot.k8s.resources.requests.memory=2Gi \
  -y
```

## インストールの確認

### 1. コントロールプレーンを確認する

```bash
# Check all resources in istio-system namespace
kubectl get all -n istio-system

# Check istiod status
kubectl get deployment istiod -n istio-system

# Check istiod logs
kubectl logs -n istio-system -l app=istiod --tail=100
```

### 2. Istioのバージョンを確認する

```bash
# Control Plane version
istioctl version

# Or
kubectl get pods -n istio-system -o yaml | grep image:
```

### 3. Istioの設定を検証する

```bash
# Check Istio installation status
kubectl rollout status deployment/istiod -n istio-system
istioctl proxy-status

# Analyze Istio configuration
istioctl analyze -A
```

### 4. Webhookを確認する

```bash
# Check MutatingWebhookConfiguration
kubectl get mutatingwebhookconfiguration

# Check ValidatingWebhookConfiguration
kubectl get validatingwebhookconfiguration
```

## サンプルアプリケーションのデプロイ

IstioにはBookinfoというサンプルアプリケーションが含まれています。

以下のコマンドは、展開した`istio-1.32.2`ディレクトリで、デフォルトのnamespaceが選択されている状態（`kubectl config set-context --current --namespace=default`）で実行してください。Helmを使用する場合は、先に上記の任意のGatewayをインストールしてください。後述するダッシュボードのコマンドを使うには、テレメトリーアドオンを別途インストールする必要があります。

### 1. NamespaceのSidecar自動インジェクションを有効にする

```bash
# Add label to default namespace
kubectl label namespace default istio-injection=enabled --overwrite

# Verify label
kubectl get namespace -L istio-injection
```

インジェクションラベルを変更した後は、既存のPodを再作成する必要があります。競合する`istio.io/rev`ラベルやambientラベルが付いていないnamespaceを使用してください。

### 2. Bookinfoアプリケーションをデプロイする

```bash
# Deploy Bookinfo application
kubectl apply -f samples/bookinfo/platform/kube/bookinfo.yaml

# Check pods (each pod should have 2 containers)
kubectl get pods

# Check services
kubectl get services
```

### 3. アプリケーションへのアクセスを確認する

```bash
# Test productpage service
kubectl exec "$(kubectl get pod -l app=ratings -o jsonpath='{.items[0].metadata.name}')" \
  -c ratings -- curl -sS productpage:9080/productpage | grep -o "<title>.*</title>"
```

### 4. Ingress Gatewayを設定する

```bash
# Create Bookinfo Gateway
cat <<'EOF' > bookinfo-gateway.yaml
apiVersion: networking.istio.io/v1
kind: Gateway
metadata:
  name: bookinfo-gateway
  namespace: default
spec:
  selector:
    istio: ingressgateway
  servers:
  - port:
      number: 80
      name: http
      protocol: HTTP
    hosts:
    - "*"
---
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: bookinfo
  namespace: default
spec:
  hosts:
  - "*"
  gateways:
  - bookinfo-gateway
  http:
  - route:
    - destination:
        host: productpage
        port:
          number: 9080
EOF
kubectl apply -f bookinfo-gateway.yaml

# Check Gateway
kubectl get gateway.networking.istio.io

# Check VirtualService
kubectl get virtualservice
```

### 5. 外部アクセスを設定する

```bash
# Get Ingress Gateway External IP
export INGRESS_HOST=$(kubectl -n istio-system get service istio-ingressgateway \
  -o jsonpath='{.status.loadBalancer.ingress[0].hostname}')

export INGRESS_PORT=$(kubectl -n istio-system get service istio-ingressgateway \
  -o jsonpath='{.spec.ports[?(@.name=="http2")].port}')

export GATEWAY_URL=$INGRESS_HOST:$INGRESS_PORT

# Access application
echo "http://$GATEWAY_URL/productpage"

# Access in browser or verify with curl
curl -s "http://$GATEWAY_URL/productpage" | grep -o "<title>.*</title>"
```

## Istioの削除

以下のクリーンアップコマンドは、使い捨てのラボ環境向けです。パージすると共有メッシュリソースが削除されます。稼働中のメッシュをアンインストールする場合は、インジェクション済みのワークロードを先に削除するか、インジェクションを無効にして再起動してください。HelmによるアンインストールではCRDは保持されます。

### istioctlを使用して削除する

```bash
# Remove sample application
kubectl delete -f samples/bookinfo/platform/kube/bookinfo.yaml
kubectl delete -f bookinfo-gateway.yaml

# Remove Istio
istioctl uninstall --purge -y

# Remove istio-system namespace
kubectl delete namespace istio-system

# Remove Istio label
kubectl label namespace default istio-injection-
```

### Helmを使用して削除する

```bash
# Remove Ingress Gateway
helm delete istio-ingressgateway -n istio-system

# Remove istiod
helm delete istiod -n istio-system

# Remove istio-base
helm delete istio-base -n istio-system

# Remove namespaces
kubectl delete namespace istio-system
```

## トラブルシューティング

### よくある問題

#### 1. Sidecarの自動インジェクションに失敗する

**症状**: PodにEnvoy Sidecarがインジェクションされない

**解決方法**:
```bash
# Check namespace label
kubectl get namespace -L istio-injection

# Add label if missing
kubectl label namespace default istio-injection=enabled --overwrite

# Check Webhook
kubectl get mutatingwebhookconfiguration
```

#### 2. istiod Podが起動しない

**症状**: istiod PodがPendingまたはCrashLoopBackOffの状態になっている

**解決方法**:
```bash
# Check pod status
kubectl get pods -n istio-system

# Check pod events
kubectl describe pod -n istio-system -l app=istiod

# Check logs
kubectl logs -n istio-system -l app=istiod

# Check resources
kubectl top nodes
kubectl describe nodes
```

#### 3. Ingress Gatewayに外部IPが割り当てられない

**症状**: LoadBalancerタイプのServiceがPending状態になっている

**解決方法**:
```bash
# Check service status
kubectl get svc -n istio-system istio-ingressgateway

# Check AWS Load Balancer Controller
kubectl get deployment -n kube-system aws-load-balancer-controller

# Check events
kubectl describe svc -n istio-system istio-ingressgateway
```

### デバッグツール

#### istioctl analyze

```bash
# Analyze entire cluster
istioctl analyze -A

# Analyze specific namespace
istioctl analyze -n default
```

#### istioctl proxy-status

```bash
# Check all proxy status
istioctl proxy-status

# Check specific pod proxy status
istioctl proxy-status <POD_NAME>.<NAMESPACE>
```

#### istioctl dashboard

```bash
# Launch Kiali dashboard
istioctl dashboard kiali

# Launch Grafana dashboard
istioctl dashboard grafana

# Launch Prometheus dashboard
istioctl dashboard prometheus

# Envoy admin interface
istioctl dashboard envoy <POD_NAME>.<NAMESPACE>
```

### ログの収集

```bash
# Control Plane logs
kubectl logs -n istio-system -l app=istiod

# Ingress Gateway logs
kubectl logs -n istio-system -l app=istio-ingressgateway

# Envoy logs for specific pod
kubectl logs <POD_NAME> -c istio-proxy

# Save all Istio-related logs to file
istioctl bug-report
```

## 次のステップ

Istioのインストールが完了しました。Istioの利用を開始するには、次のドキュメントを参照してください。

1. **[基本概念](02-basic-concepts.md)**: Istioの主要な概念とアーキテクチャを理解する
2. **[トラフィック管理](traffic-management/README.md)**: Gateway、VirtualService、DestinationRuleについて学ぶ
3. **[セキュリティ](security/README.md)**: mTLS、認証、認可を設定する

## 参考資料

- [Istio公式インストールガイド](https://istio.io/latest/docs/setup/install/)
- [Istioプロファイルのドキュメント](https://istio.io/latest/docs/setup/additional-setup/config-profiles/)
- [IstioのEKSプラットフォームに関するガイダンス](https://istio.io/latest/docs/setup/platform-setup/amazon-eks/)
- [Istioトラブルシューティングガイド](https://istio.io/latest/docs/ops/diagnostic-tools/)

- [EKS Fargateの制限事項](https://docs.aws.amazon.com/eks/latest/userguide/fargate.html)
- [Istio 1.32.0のリリース告知](https://istio.io/latest/news/releases/1.32.x/announcing-1.32/)（2026年12月19日参照）
- [Istio 1.32.2のパッチリリース](https://istio.io/latest/news/releases/1.32.x/announcing-1.32.2/)（2026年12月19日参照）
- [Istioのサポート対象リリース](https://istio.io/latest/docs/releases/supported-releases/)（2026年12月19日参照）
- [Amazon EKS Kubernetesバージョンのライフサイクル](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html)（2026年12月19日参照）
