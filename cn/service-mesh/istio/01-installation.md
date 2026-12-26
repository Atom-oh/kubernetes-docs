# Istio 安装与初始设置

> **最后更新**：2026 年 12 月 19 日 · 安装固定版本：Istio 1.32.2

截至 2026 年 12 月 19 日，Istio 1.32.2 是最新的稳定版本。它于 2026 年 12 月 17 日发布，包含 ISTIO-SECURITY-2026-011 修复；Istio 1.32.0 于 2026 年 11 月 9 日正式发布。以下命令示例的固定版本已从 1.31.2 更新为 1.32.2；已下载并检查 1.32.2 的 chart 压缩包，但本次审查未对其进行渲染，因此应用前请先渲染并检查所选 chart。

本文介绍如何在 Amazon EKS 集群上安装并初步配置 Istio。

## 目录

1. [前提条件](#prerequisites)
2. [选择安装方式](#choosing-an-installation-method)
3. [使用 istioctl 安装](#installation-using-istioctl)
4. [使用 Helm 安装](#installation-using-helm)
5. [使用 istioctl 声明式安装](#declarative-installation-with-istioctl)
6. [安装配置方案](#installation-profiles)
7. [验证安装](#installation-verification)
8. [部署示例应用](#sample-application-deployment)
9. [卸载 Istio](#istio-removal)
10. [故障排查](#troubleshooting)

## 前提条件

安装 Istio 前，必须满足以下要求：

### 1. Amazon EKS 集群

- **Kubernetes 版本**：选择一个同时处于 Istio 1.32 支持范围（根据 Istio 1.32.0 发布公告，为 1.33–1.37）和 Amazon EKS 支持范围内的集群版本。截至 2026 年 12 月 19 日，EKS 标准支持涵盖 1.35–1.37，延长支持涵盖 1.32–1.34。请查看 [Istio 版本矩阵](https://istio.io/latest/docs/releases/supported-releases/) 和 [EKS 生命周期](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html)。
- **节点类型**：至少 2 个工作节点（建议 3 个或更多）
- **节点规格**：至少 2 vCPU、4GB RAM（建议使用 t3.medium 或更大的实例）

这些示例面向 Linux EC2 工作节点。Fargate 无法运行这些 Istio 安装方式所需的 DaemonSet 和特权网络功能。EKS Auto Mode 使用不同的托管网络和负载均衡模型；请单独验证其前提条件。

### 2. 安装和配置 kubectl

```bash
# Verify kubectl installation
kubectl version --client

# Verify EKS cluster connection
kubectl get nodes
```

### 3. 必需工具

- **AWS CLI**：2.x 或更高版本
- **eksctl**：（可选）用于管理集群
- **Helm**：当前受支持的 Helm 3 或 Helm 4 版本（最低版本为 3.6；请参阅官方安装指南）

### 4. 集群资源

以下是用于规划的示例资源请求，并非通用最低要求；请根据实测负载确定规格：
- **控制平面**：1 vCPU、1.5GB RAM
- **Sidecar（每个 Pod）**：0.1 vCPU、128MB RAM

## 选择安装方式

请选择一种受支持的安装方式；不要在同一控制平面上同时使用 istioctl 和 Helm 安装：

| 方式 | 优点 | 缺点 | 推荐使用场景 |
|------|------|------|---------------|
| **istioctl** | 简单快捷，提供验证功能 | 自动化中需要显式执行协调操作 | 开发和生产环境 |
| **Helm** | 适合 GitOps，易于管理版本 | 配置可能较复杂 | 生产环境、CI/CD 流水线 |

## 使用 istioctl 安装

istioctl 是 Istio 官方 CLI 工具，也是最简单的安装方式。

### 1. 安装 istioctl

```bash
# Download the latest stable release (1.32.2)
curl -fsSL https://istio.io/downloadIstio | ISTIO_VERSION=1.32.2 sh -

# Add istioctl to PATH
cd istio-1.32.2
export PATH=$PWD/bin:$PATH

# Verify installation
istioctl version
```

### 2. 安装前验证集群

```bash
# Verify cluster meets Istio installation requirements
istioctl x precheck
```

### 3. 安装 Istio

```bash
# Install with default profile
istioctl install --set profile=default -y

# Check installation progress
kubectl get pods -n istio-system
```

### 4. 验证安装

```bash
# Check Istio components
kubectl get all -n istio-system

# Check istiod logs
kubectl logs -n istio-system -l app=istiod
```

## 使用 Helm 安装

istiod 1.32.2 chart 压缩包中不包含 `eks` 平台配置方案（`files/profile-platform-eks.yaml`；于 2026 年 12 月 19 日检查）。以下 chart 示例固定使用 1.32.2，但本次审查未对该 chart 进行渲染；安装前请检查所选 chart。这些示例不会设置 `global.platform=eks`，以免假设该配置方案存在；示例改为明确列出 EKS 前提条件和负载均衡器设置。

Helm 是适用于 GitOps 工作流的 Kubernetes 包管理器。

### 1. 添加 Helm 仓库

```bash
# Add Istio Helm repository
helm repo add istio https://blob.istio.io/istio-release/charts
helm repo update
```

### 2. 安装 istio-base

istio-base 用于安装 Istio 的 CRD（自定义资源定义）。

```bash
# Create istio-system namespace
kubectl create namespace istio-system

# Install istio-base chart
helm install istio-base istio/base \
  -n istio-system \
  --set defaultRevision=default \
  --version 1.32.2
```

### 3. 安装 istiod

istiod 是 Istio 控制平面。

```bash
# Install istiod chart
helm install istiod istio/istiod \
  -n istio-system \
  --version 1.32.2 \
  --wait
```

### 4. 安装 Istio Ingress Gateway（可选）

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

### 5. 使用 values.yaml 自定义安装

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

## 使用 istioctl 声明式安装

上游的集群内 Operator 已在 1.23 中弃用，并在 1.24 中移除。`istioctl operator init/remove` 和向集群应用 IstioOperator 对象都不是当前的安装方式。[IstioOperator 文件格式仍可作为 istioctl 的输入](https://istio.io/latest/blog/2024/in-cluster-operator-deprecation-announcement/)。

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

## 安装配置方案

Istio 提供多种配置方案，以适用于不同的使用场景。

### 可用配置方案

| 配置方案 | 描述 | 组件 | 推荐用途 |
|-------|------|----------|----------|
| **default** | 适用于生产部署的默认设置 | istiod、ingress gateway | 大多数生产环境 |
| **demo** | 演示用设置，不包含所有功能 | istiod、ingress gateway、egress gateway、高追踪采样率 | 开发和演示 |
| **minimal** | 仅安装最少量的组件 | 仅 istiod | 资源受限的环境 |
| **remote** | 用于多集群环境中的远程集群 | - | 多集群部署 |
| **empty** | 不包含默认配置 | - | 完全自定义部署 |
| **preview** | 包含实验性功能 | 多种实验性功能 | 测试环境 |
| **ambient** | 无 Sidecar 的 L4 网格 | istiod、CNI、ztunnel；L7 waypoint 需单独配置 | Ambient 部署 |

组件列表适用于 istioctl。使用 Helm 时必须分别安装各个 chart；配置方案不会安装其他 chart。

### 查看配置方案

```bash
helm show values istio/istiod --version 1.32.2
istioctl manifest generate --set profile=default > default.yaml
istioctl manifest generate --set profile=demo > demo.yaml
diff -u default.yaml demo.yaml
```

### 按配置方案安装

```bash
# Install with demo profile
istioctl install --set profile=demo -y

# Install with minimal profile
istioctl install --set profile=minimal -y
```

### 自定义配置方案

```bash
# Modify specific settings based on profile
istioctl install --set profile=default \
  --set meshConfig.accessLogFile=/dev/stdout \
  --set components.pilot.k8s.resources.requests.memory=2Gi \
  -y
```

## 验证安装

### 1. 检查控制平面

```bash
# Check all resources in istio-system namespace
kubectl get all -n istio-system

# Check istiod status
kubectl get deployment istiod -n istio-system

# Check istiod logs
kubectl logs -n istio-system -l app=istiod --tail=100
```

### 2. 检查 Istio 版本

```bash
# Control Plane version
istioctl version

# Or
kubectl get pods -n istio-system -o yaml | grep image:
```

### 3. 验证 Istio 配置

```bash
# Check Istio installation status
kubectl rollout status deployment/istiod -n istio-system
istioctl proxy-status

# Analyze Istio configuration
istioctl analyze -A
```

### 4. 检查 Webhook

```bash
# Check MutatingWebhookConfiguration
kubectl get mutatingwebhookconfiguration

# Check ValidatingWebhookConfiguration
kubectl get validatingwebhookconfiguration
```

## 部署示例应用

Istio 包含一个名为 Bookinfo 的示例应用。

请在解压后的 `istio-1.32.2` 目录中运行以下命令，并将默认命名空间设为当前命名空间（`kubectl config set-context --current --namespace=default`）。如果使用 Helm，请先安装上文中的可选 gateway。后续的 dashboard 命令要求已单独安装遥测插件。

### 1. 为命名空间启用 Sidecar 自动注入

```bash
# Add label to default namespace
kubectl label namespace default istio-injection=enabled --overwrite

# Verify label
kubectl get namespace -L istio-injection
```

更改注入标签后，需要重新创建现有 Pod。请使用没有冲突的 `istio.io/rev` 标签或 ambient 标签的命名空间。

### 2. 部署 Bookinfo 应用

```bash
# Deploy Bookinfo application
kubectl apply -f samples/bookinfo/platform/kube/bookinfo.yaml

# Check pods (each pod should have 2 containers)
kubectl get pods

# Check services
kubectl get services
```

### 3. 验证应用访问

```bash
# Test productpage service
kubectl exec "$(kubectl get pod -l app=ratings -o jsonpath='{.items[0].metadata.name}')" \
  -c ratings -- curl -sS productpage:9080/productpage | grep -o "<title>.*</title>"
```

### 4. 配置 Ingress Gateway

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

### 5. 配置外部访问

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

## 卸载 Istio

这些清理命令适用于一次性实验环境。清除操作会删除共享的网格资源；在卸载生产网格前，请先删除注入了 Sidecar 的工作负载，或重启这些工作负载以移除注入。通过 Helm 卸载会保留 CRD。

### 使用 istioctl 卸载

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

### 使用 Helm 卸载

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

## 故障排查

### 常见问题

#### 1. Sidecar 自动注入失败

**症状**：Envoy Sidecar 未注入 Pod

**解决方案**：
```bash
# Check namespace label
kubectl get namespace -L istio-injection

# Add label if missing
kubectl label namespace default istio-injection=enabled --overwrite

# Check Webhook
kubectl get mutatingwebhookconfiguration
```

#### 2. istiod Pod 无法启动

**症状**：istiod Pod 处于 Pending 或 CrashLoopBackOff 状态

**解决方案**：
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

#### 3. Ingress Gateway 未获得外部 IP

**症状**：LoadBalancer 类型的 Service 处于 Pending 状态

**解决方案**：
```bash
# Check service status
kubectl get svc -n istio-system istio-ingressgateway

# Check AWS Load Balancer Controller
kubectl get deployment -n kube-system aws-load-balancer-controller

# Check events
kubectl describe svc -n istio-system istio-ingressgateway
```

### 调试工具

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

### 收集日志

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

## 后续步骤

Istio 已安装完成！请参阅以下文档，开始使用 Istio：

1. **[基本概念](02-basic-concepts.md)**：了解 Istio 的核心概念和架构
2. **[流量管理](traffic-management/README.md)**：了解 Gateway、VirtualService 和 DestinationRule
3. **[安全](security/README.md)**：配置 mTLS、身份验证和授权

## 参考资料

- [Istio 官方安装指南](https://istio.io/latest/docs/setup/install/)
- [Istio 配置方案文档](https://istio.io/latest/docs/setup/additional-setup/config-profiles/)
- [Istio EKS 平台指南](https://istio.io/latest/docs/setup/platform-setup/amazon-eks/)
- [Istio 故障排查指南](https://istio.io/latest/docs/ops/diagnostic-tools/)

- [EKS Fargate 限制](https://docs.aws.amazon.com/eks/latest/userguide/fargate.html)
- [Istio 1.32.0 发布公告](https://istio.io/latest/news/releases/1.32.x/announcing-1.32/)（访问于 2026-12-19）
- [Istio 1.32.2 补丁版本发布公告](https://istio.io/latest/news/releases/1.32.x/announcing-1.32.2/)（访问于 2026-12-19）
- [Istio 支持的版本](https://istio.io/latest/docs/releases/supported-releases/)（访问于 2026-12-19）
- [Amazon EKS Kubernetes 版本生命周期](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html)（访问于 2026-12-19）
