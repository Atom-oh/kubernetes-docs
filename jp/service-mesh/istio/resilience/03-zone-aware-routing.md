# ゾーン認識ルーティング

> **最終更新日**: 2026年9月11日 · Istio1.31。この章では、ローカリティの重み付けと優先順位に基づくフェイルオーバーに `localityLbSetting` を使用します。別個の `zoneAwareLbSetting` API には異なる前提条件とセマンティクスがあるため、フィールドを混同しないでください。各例は、サイドカーメッシュと、同一ホストに対する独立したポリシーの選択肢を想定しています。これらはデプロイも負荷テストも行われていません。

ゾーン認識ルーティングは、Kubernetes のアベイラビリティゾーンを認識してトラフィックを最適化する機能です。同じ AZ 内の通信を優先することで、レイテンシーと AZ 間のデータ転送料金を削減します。

AWS で実際に検証した結果はこちらです：[EKS で同一 AZ ルーティングを行うと AZ 間トラフィック料金がどれほど削減されるか、また負荷が 1 つの AZ に集中した場合にリクエストがどう失敗するか](https://blog.atomai.click/eks-locality-network-cost/)（韓国語）。AZ 間のトラフィック量は VPC フローログで測定しました。

## 目次

1. [概要](#overview)
2. [仕組み](#how-it-works)
3. [基本設定](#basic-configuration)
4. [高度な設定](#advanced-configuration)
5. [AWS EKS での設定](#configuration-on-aws-eks)
6. [実践例](#practical-examples)
7. [モニタリング](#monitoring)
8. [トラブルシューティング](#troubleshooting)

## 概要

ゾーン認識ルーティングには、次のような利点があります。


### 利点

1. **レイテンシーの低減**: 同一 AZ 内の通信によりネットワークレイテンシーを最小限に抑える
2. **コスト削減**: AZ 間のデータ転送料金を削減する
   - 請求対象となる実際のバイト数、方向、リージョン、AWS サービスの経路を見積もってください。すべての EKS リクエストに共通する GB 単価はありません。
3. **可用性のサポート**: 健全で到達可能なエンドポイントと、他のゾーンにおける余剰キャパシティが必要です。
4. **パフォーマンスの最適化**: ネットワーク帯域幅を最適化する

## 仕組み

### ローカリティ負荷分散アルゴリズム

80/10/10 の `distribute` ポリシーでは、通常のトラフィックを健全な 3 つのゾーンすべてに送ります。10% の各割り当ては、スタンバイのフェイルオーバーではありません。優先順位に基づくローカリティのフェイルオーバーは別のモードです。健全性やキャパシティに応じた重み付けにより、ローカルホストがすべて失敗する前に、トラフィックが他へ振り分けられる場合があります。AZ の末尾の英字は、物理的な近接性やレイテンシーを示すものではありません。



### ローカリティの階層

Istio は次の階層型ローカリティを使用します。

```
Region/Zone/SubZone

Example:
us-east-1/us-east-1a/*
us-east-1/us-east-1b/*
us-west-2/us-west-2a/*
```

**デフォルトのローカリティ優先順位**（優先順位に基づくフェイルオーバーが有効な場合）:

1. 同じリージョン、ゾーン、サブゾーン。
2. 同じリージョンとゾーンで、サブゾーンが異なる。
3. 同じリージョンで、ゾーンが異なる。
4. 他のリージョン。リージョンのフェイルオーバーポリシーが設定されていれば、その順序に従います。

### Pod の AZ ラベルがなくても機能する仕組み

**重要**: Pod 自体に AZ ラベルは必要ありません。Istio は **Node のトポロジーラベル**を読み取り、Pod のローカリティを自動的に判定します。

#### 仕組み

![Istiod のサービスディスカバリーは、各 Node の topology.kubernetes.io/zone ラベルを読み取り、Pod 自体にゾーンラベルがなくても Pod のローカリティを判定します。その後 EDS を生成し、ローカリティ情報を Envoy プロキシに送信します。](../../../.gitbook/assets/en-service-mesh-istio-resilience-03-zone-aware-routing-2.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-service-mesh-istio-resilience-03-zone-aware-routing-2.html)

#### 手順

**手順 1: Istiod が Pod 情報を収集する**

```bash
# Istiod queries Pod information via Kubernetes API
kubectl get pod <pod-name> -o json | jq '.spec.nodeName'
# Output: "ip-10-0-1-10.ec2.internal"
```

**手順 2: Pod が実行されている Node のトポロジーラベルを照会する**

```bash
# Query Node info using Pod's nodeName
kubectl get node ip-10-0-1-10.ec2.internal -o json | \
  jq '.metadata.labels."topology.kubernetes.io/zone"'
# Output: "us-east-1a"
```

**手順 3: EDS（Endpoint Discovery Service）を生成する**

以下は概念図としての ClusterLoadAssignment であり、CLI の実行結果を取得したものではありません。実際の EDS には、生成された重みや優先順位、健全性の状態も含まれます。

```json
{
  "cluster_name": "outbound|8080||myapp.default.svc.cluster.local",
  "endpoints": [
    {
      "locality": {
        "region": "us-east-1",
        "zone": "us-east-1a"
      },
      "lb_endpoints": [
        {
          "endpoint": {
            "address": {
              "socket_address": {
                "address": "10.0.1.10",
                "port_value": 8080
              }
            }
          }
        }
      ]
    },
    {
      "locality": {
        "region": "us-east-1",
        "zone": "us-east-1b"
      },
      "lb_endpoints": [
        {
          "endpoint": {
            "address": {
              "socket_address": {
                "address": "10.0.2.20",
                "port_value": 8080
              }
            }
          }
        }
      ]
    }
  ]
}
```

**手順 4: Envoy がローカリティに基づいてルーティングする**

Envoy は、自身のローカリティと受信した EDS 情報を照合してルーティングします。

```bash
# Check Envoy's Locality (based on node it's running on)
istioctl proxy-config bootstrap <pod-name> -n default -o json | \
  jq '.bootstrap.node.locality'

# Output:
# {
#   "region": "us-east-1",
#   "zone": "us-east-1a"
# }
```

#### 確認方法

```bash
# 1. Check which Node the Pod is running on
kubectl get pod <pod-name> -o wide
# NAME        READY   STATUS    NODE
# myapp-abc   2/2     Running   ip-10-0-1-10.ec2.internal

# 2. Check the Node's Zone label
kubectl get node ip-10-0-1-10.ec2.internal \
  -o jsonpath='{.metadata.labels.topology\.kubernetes\.io/zone}'
# Output: us-east-1a

# 3. Check Endpoint Locality recognized by Envoy
istioctl proxy-config all <pod-name> -n default -o json | \
  jq '.configs[] | select(.["@type"] | endswith("EndpointsConfigDump")) |
      ((.dynamic_endpoint_configs // .dynamicEndpointConfigs // [])[] |
       (.endpoint_config // .endpointConfig)) |
      select((.cluster_name // .clusterName) == "outbound|8080||myapp.default.svc.cluster.local") |
      .endpoints[] | {locality, priority}'
```

#### Pod のラベルが不要な理由

スケジュールされた Pod は、その Pod UID の間は同じ Node 上にとどまりますが、コントローラーによって別の Node 上の新しい Pod に置き換えられる場合があります。Istiod は Kubernetes のディスカバリーを通じて、エンドポイントを Node のトポロジーと関連付けます。この通常のローカリティルーティング経路では、Pod にゾーンラベルを追加する必要はありません。API の監視やキャッシュ、プロキシ設定は非同期に収束するため、更新がすぐに反映されると想定せず、実際に有効な設定を確認してください。カスタムのテレメトリーへの情報付加は別の課題です。

```yaml
# Relevant existing Node metadata; do not overwrite actual cloud topology
metadata:
  labels:
    topology.kubernetes.io/zone: us-east-1a
    topology.kubernetes.io/region: us-east-1
```

#### AWS EKS の自動設定

AWS EKS は Node の作成時にトポロジーラベルを自動的に追加します。

```bash
# Check EKS nodes
kubectl get nodes -L topology.kubernetes.io/zone,topology.kubernetes.io/region

# Example output:
# NAME                           ZONE         REGION
# ip-10-0-1-10.ec2.internal      us-east-1a   us-east-1
# ip-10-0-2-20.ec2.internal      us-east-1b   us-east-1
# ip-10-0-3-30.ec2.internal      us-east-1c   us-east-1
```

EC2 ベースの Node では、クラウドとブートストラップの連携により、AWS インスタンスの配置情報が使われます。`spec.providerID` はプロバイダーのインスタンスを識別するものであり、それ自体は EC2 インスタンス ID ではありません。ワークロードからの IMDS アクセスは制限されている場合があり、IMDSv2 ではトークンが必要です。適切な場合は、以下の読み取り専用 EC2 診断を使用してください。Fargate Node には、それぞれに適したプラットフォーム診断が必要です。

## 基本設定

### 1. Kubernetes Node にトポロジーラベルを設定する

AWS EKS は次のラベルを自動的に追加します。

```yaml
topology.kubernetes.io/region: us-east-1
topology.kubernetes.io/zone: us-east-1a
```

**確認方法**:
```bash
kubectl get nodes -L topology.kubernetes.io/zone -L topology.kubernetes.io/region

# Example output:
# NAME                          ZONE         REGION
# ip-10-0-1-10.ec2.internal     us-east-1a   us-east-1
# ip-10-0-2-20.ec2.internal     us-east-1b   us-east-1
# ip-10-0-3-30.ec2.internal     us-east-1c   us-east-1
```

### 2. DestinationRule でゾーン認識ルーティングを有効にする

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: myapp
  namespace: default
spec:
  host: myapp
  trafficPolicy:
    loadBalancer:
      localityLbSetting:
        enabled: true
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 10s
      baseEjectionTime: 30s
      maxEjectionPercent: 100
      minHealthPercent: 0
```

基本例では、ローカリティ優先順位と外れ値検出を使用しています。排除上限が 100% のため、健全でないエンドポイントをすべて除外できますが、キャパシティが残らなければ「健全なアップストリームがない」状態になることがあります。これはフェイルオーバーを説明するための設定例であり、あらゆる状況で安全な上限ではありません。

### 3. 分散比率を設定する

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: myapp
  namespace: default
spec:
  host: myapp
  trafficPolicy:
    loadBalancer:
      localityLbSetting:
        enabled: true
        distribute:
        - from: us-east-1/us-east-1a/*
          to:
            us-east-1/us-east-1a/*: 80
            us-east-1/us-east-1b/*: 10
            us-east-1/us-east-1c/*: 10
        - from: us-east-1/us-east-1b/*
          to:
            us-east-1/us-east-1b/*: 80
            us-east-1/us-east-1a/*: 10
            us-east-1/us-east-1c/*: 10
        - from: us-east-1/us-east-1c/*
          to:
            us-east-1/us-east-1c/*: 80
            us-east-1/us-east-1a/*: 10
            us-east-1/us-east-1b/*: 10
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 10s
      baseEjectionTime: 30s
      maxEjectionPercent: 100
      minHealthPercent: 0
```

## 高度な設定

### フェイルオーバーの設定

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: myapp-failover
  namespace: default
spec:
  host: myapp
  trafficPolicy:
    loadBalancer:
      localityLbSetting:
        enabled: true
        failoverPriority:
        - topology.kubernetes.io/region
        - topology.kubernetes.io/zone
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 10s
      baseEjectionTime: 30s
      maxEjectionPercent: 100
      minHealthPercent: 0
```

`localityLbSetting` では、`failoverPriority` を使って上記のようにリージョンやゾーンのメタデータを比較できます。一方、`failover` フィールドに指定するのは **リージョン名**であり、`region/zone` のパスではありません。そのため、ゾーンを A→B→C の順に並べる用途には使えません。ここでは `distribute`、`failover`、`failoverPriority` のいずれか 1 つを使用してください。これらのルールは、別個の `zoneAwareLbSetting` API のルールとは異なります。

### 外れ値検出との併用

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: myapp-resilient
  namespace: default
spec:
  host: myapp
  trafficPolicy:
    loadBalancer:
      localityLbSetting:
        enabled: true
        distribute:
        - from: us-east-1/us-east-1a/*
          to:
            us-east-1/us-east-1a/*: 80
            us-east-1/us-east-1b/*: 20
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 30s
      baseEjectionTime: 30s
      maxEjectionPercent: 50
      minHealthPercent: 0
```

`minHealthPercent` は、プール全体でパニック状態になったときにフェイルオープンするしきい値であり、ゾーンごとの最小健全キャパシティではありません。0 にすると、このしきい値は無効になります。重み付けされた 80/20 の分散では、健全な 2 つのゾーンが引き続きどちらも使用されます。スタンバイのフェイルオーバーではありません。

### マルチリージョン設定

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: myapp-multi-region
  namespace: default
spec:
  host: myapp.default.svc.cluster.local
  trafficPolicy:
    loadBalancer:
      localityLbSetting:
        enabled: true
        distribute:
        - from: us-east-1/*
          to:
            us-east-1/*: 90
            us-west-2/*: 10
        - from: us-west-2/*
          to:
            us-west-2/*: 90
            us-east-1/*: 10
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 10s
      baseEjectionTime: 30s
      maxEjectionPercent: 100
      minHealthPercent: 0
```

この 90/10 の例は、分散設定のみを示しています。この設定には、両方のリージョンでその Service を公開する実際のマルチクラスター／ネットワーク構成が必要です。`myapp.global` は自動作成される Service ではありません。代わりに優先順位に基づくフェイルオーバーを使う場合は、次の別個のポリシーを使用し、実際のエンドポイントと接続性を確認してください。

```yaml
# Alternative to distribute: region-name priority failover
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: myapp-regional-failover
  namespace: default
spec:
  host: myapp.default.svc.cluster.local
  trafficPolicy:
    loadBalancer:
      localityLbSetting:
        enabled: true
        failover:
        - from: us-east-1
          to: us-west-2
        - from: us-west-2
          to: us-east-1
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 10s
      baseEjectionTime: 30s
      maxEjectionPercent: 100
      minHealthPercent: 0
```

## AWS EKS での設定

### 1. マルチ AZ の Node グループを作成する

```yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: my-cluster
  region: us-east-1
  version: '1.36'
nodeGroups:
- name: ng-zone-a
  instanceType: t3.medium
  desiredCapacity: 2
  availabilityZones:
  - us-east-1a
  amiFamily: AmazonLinux2023
- name: ng-zone-b
  instanceType: t3.medium
  desiredCapacity: 2
  availabilityZones:
  - us-east-1b
  amiFamily: AmazonLinux2023
- name: ng-zone-c
  instanceType: t3.medium
  desiredCapacity: 2
  availabilityZones:
  - us-east-1c
  amiFamily: AmazonLinux2023
```

この eksctl ファイルは、課金対象となるクラスター／Node グループの設計例であり、この監査で実行したコマンドではありません。ドキュメントに記載された Istio／EKS の互換性範囲に合わせて Kubernetes 1.36 を指定し、AL2023 を使用しています。実際のサブネットと AZ、インスタンスキャパシティ、アクセス設定を選択してください。既存のクラスターでは、適切な Node グループ変更計画が必要です。

### 2. Pod をゾーン間に分散する

意図的に解決できないイメージ参照を、ポート 8080 で HTTP を提供するテスト済みのアプリケーションイメージに置き換え、readiness の動作を設定してください。以下の Service は、各ポリシーで使用する `myapp` の宛先を提供します。`maxSkew: 1` は対象となるドメイン全体に適用され、3 つのゾーンに必ず分散されることを保証するものではありません。Node のアフィニティ、taint、リソースキャパシティ、`minDomains` はスケジューリングに影響します。


```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: myapp
  namespace: default
spec:
  replicas: 9
  selector:
    matchLabels:
      app: myapp
  template:
    metadata:
      labels:
        app: myapp
    spec:
      topologySpreadConstraints:
      - maxSkew: 1
        topologyKey: topology.kubernetes.io/zone
        whenUnsatisfiable: DoNotSchedule
        labelSelector:
          matchLabels:
            app: myapp
      containers:
      - name: myapp
        image: example.invalid/myapp:replace-with-tested-tag
        ports:
        - containerPort: 8080
        resources:
          requests:
            memory: 64Mi
            cpu: 100m
          limits:
            memory: 128Mi
            cpu: 200m
---
apiVersion: v1
kind: Service
metadata:
  name: myapp
  namespace: default
spec:
  selector:
    app: myapp
  ports:
  - name: http
    port: 8080
    targetPort: 8080
```

### 3. Istio でゾーン認識ルーティングを有効にする

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: myapp
  namespace: default
spec:
  host: myapp
  trafficPolicy:
    loadBalancer:
      localityLbSetting:
        enabled: true
        distribute:
        - from: us-east-1/us-east-1a/*
          to:
            us-east-1/us-east-1a/*: 80
            us-east-1/us-east-1b/*: 10
            us-east-1/us-east-1c/*: 10
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 10s
      baseEjectionTime: 30s
      maxEjectionPercent: 100
      minHealthPercent: 0
```

## 実践例

### 例 1: マイクロサービスの呼び出しチェーン

最初の 3 つのドキュメントは、既存の frontend／backend の Deployment とデータベースワークロードに適用する **Pod テンプレートのパッチ**であり、完全な Kubernetes リソースではありません。実際のコンテナ、selector、Service、ストレージを持つワークロードにマージしてください。データベースのアフィニティは、すでに特定のゾーンに配置されたボリューム／インスタンスを例示しています。すべてのデータベースレプリカを 1 つの AZ に配置することは、高可用性の推奨事項ではありません。最後の DestinationRule は、実在する `backend` Service を想定しています。


```yaml
spec:
  template:
    metadata:
      labels:
        app: frontend
    spec:
      topologySpreadConstraints:
      - maxSkew: 1
        topologyKey: topology.kubernetes.io/zone
        whenUnsatisfiable: DoNotSchedule
        labelSelector:
          matchLabels:
            app: frontend
---
spec:
  template:
    metadata:
      labels:
        app: backend
    spec:
      topologySpreadConstraints:
      - maxSkew: 1
        topologyKey: topology.kubernetes.io/zone
        whenUnsatisfiable: DoNotSchedule
        labelSelector:
          matchLabels:
            app: backend
---
spec:
  template:
    metadata:
      labels:
        app: database
    spec:
      affinity:
        nodeAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            nodeSelectorTerms:
            - matchExpressions:
              - key: topology.kubernetes.io/zone
                operator: In
                values:
                - us-east-1a
---
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: backend
  namespace: default
spec:
  host: backend
  trafficPolicy:
    loadBalancer:
      localityLbSetting:
        enabled: true
        distribute:
        - from: us-east-1/us-east-1a/*
          to:
            us-east-1/us-east-1a/*: 90
            us-east-1/us-east-1b/*: 5
            us-east-1/us-east-1c/*: 5
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 10s
      baseEjectionTime: 30s
      maxEjectionPercent: 100
      minHealthPercent: 0
```

### 例 2: コスト最適化

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: cost-optimized
  namespace: default
spec:
  host: myapp
  trafficPolicy:
    loadBalancer:
      localityLbSetting:
        enabled: true
        distribute:
        - from: us-east-1/us-east-1a/*
          to:
            us-east-1/us-east-1a/*: 95
            us-east-1/us-east-1b/*: 3
            us-east-1/us-east-1c/*: 2
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 10s
      baseEjectionTime: 30s
      maxEjectionPercent: 100
      minHealthPercent: 0
```

この 95/3/2 ポリシーが対象とするのは、zoneA の呼び出し元だけです。必要に応じて、他の送信元ローカリティも定義してください。トラフィックが集中すると、ローカルエンドポイントに過剰な負荷がかかることがあります。計測した請求対象バイト数とサービス固有の料金を、[EKS ネットワークコストガイド](https://docs.aws.amazon.com/eks/latest/best-practices/cost-opt-networking.html)と照らし合わせてください。リクエスト数や重みだけではコストを計算できません。

### 例 3: 高可用性

```yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: high-availability
  namespace: default
spec:
  host: myapp
  trafficPolicy:
    loadBalancer:
      localityLbSetting:
        enabled: true
        distribute:
        - from: us-east-1/us-east-1a/*
          to:
            us-east-1/us-east-1a/*: 34
            us-east-1/us-east-1b/*: 33
            us-east-1/us-east-1c/*: 33
    outlierDetection:
      consecutive5xxErrors: 5
      interval: 10s
      baseEjectionTime: 30s
      maxEjectionPercent: 100
      minHealthPercent: 0
```

## モニタリング

### Prometheus メトリクス

`source_zone` と `destination_zone` は、**Istio の標準メトリクスラベルではありません**。以下のオプションのクエリを使用するには、通常の Service ラベルを維持しながら、両方のエンドポイントを実際のゾーンに対応付ける、別途実装・検証済みの情報付加パイプラインが必要です。この章では、そのパイプラインをデプロイしません。Node にラベルを付けたり、ローカリティルーティングを有効にしたり、Grafana パネルを追加したりするだけでは、これらのメトリクスは生成されません。必要に応じてクラスター／アカウントの情報も保持してください。AWS の AZ 名はアカウント間で対応が異なる場合がありますが、AZ ID は同じ物理ゾーンを示します。

以下の例が対象とするのは、1 つのクラスター／アカウント内の us-east-1a/b/c 間のトラフィックです。不明なゾーン、他のリージョン、その他の宛先は、分子と分母の両方から除外されます。PromQL では `{source_zone=destination_zone}` のような selector 内で 2 つのラベル値を比較できないため、以下のように明示的な組み合わせを指定します。rate は 1 秒あたりの値で、同一ゾーンの結果は 0～100 パーセントです。

```promql
sum by (source_zone, destination_zone) (rate(istio_requests_total{reporter="source",source_workload_namespace="default",destination_service="myapp.default.svc.cluster.local",source_zone=~"us-east-1[abc]",destination_zone=~"us-east-1[abc]"}[5m]))

100 * sum(rate(istio_requests_total{reporter="source",source_workload_namespace="default",destination_service="myapp.default.svc.cluster.local",source_zone="us-east-1a",destination_zone="us-east-1a"}[5m]) or rate(istio_requests_total{reporter="source",source_workload_namespace="default",destination_service="myapp.default.svc.cluster.local",source_zone="us-east-1b",destination_zone="us-east-1b"}[5m]) or rate(istio_requests_total{reporter="source",source_workload_namespace="default",destination_service="myapp.default.svc.cluster.local",source_zone="us-east-1c",destination_zone="us-east-1c"}[5m])) / sum(rate(istio_requests_total{reporter="source",source_workload_namespace="default",destination_service="myapp.default.svc.cluster.local",source_zone=~"us-east-1[abc]",destination_zone=~"us-east-1[abc]"}[5m]))

sum by (destination_zone) (rate(istio_requests_total{reporter="source",source_workload_namespace="default",destination_service="myapp.default.svc.cluster.local",source_zone=~"us-east-1[abc]",destination_zone=~"us-east-1[abc]",response_code=~"5.."}[5m])) / sum by (destination_zone) (rate(istio_requests_total{reporter="source",source_workload_namespace="default",destination_service="myapp.default.svc.cluster.local",source_zone=~"us-east-1[abc]",destination_zone=~"us-east-1[abc]"}[5m]))
```

トラフィックがない状態、情報付加の欠落、スクレイプの失敗は、それぞれ別々に扱ってください。送信元のレポートが数えるのはリクエストであり、請求対象のバイト数ではありません。宛先のレポートには、Service に到達しなかった失敗は含まれません。アクティブなクラスター接続から宛先ゾーンはわからないため、ローカリティの有効性を示す根拠にはなりません。

### Grafana ダッシュボード

このダッシュボードには、上記の情報付加と、データソース UID `prometheus` が必要です。[ダッシュボードの章](../observability/04-dashboards.md)に従って、完全なオブジェクトをプロビジョニングしてください。情報付加がなければ、これらのパネルは AZ トラフィックを正しく測定できません。

```json
{
  "uid": "istio-enriched-zone-traffic",
  "title": "Istio Enriched Zone Traffic",
  "panels": [
    {
      "id": 1,
      "title": "Enriched Request Rate by Zone",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus"
      },
      "targets": [
        {
          "expr": "sum by (source_zone, destination_zone) (rate(istio_requests_total{reporter=\"source\",source_workload_namespace=\"default\",destination_service=\"myapp.default.svc.cluster.local\",source_zone=~\"us-east-1[abc]\",destination_zone=~\"us-east-1[abc]\"}[5m]))",
          "legendFormat": "{{source_zone}} → {{destination_zone}}",
          "refId": "A"
        }
      ],
      "gridPos": {
        "x": 0,
        "y": 0,
        "w": 24,
        "h": 8
      },
      "fieldConfig": {
        "defaults": {
          "unit": "reqps"
        }
      }
    },
    {
      "id": 2,
      "title": "Same-Zone Percentage (Known a/b/c Traffic)",
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus"
      },
      "targets": [
        {
          "expr": "100 * sum(rate(istio_requests_total{reporter=\"source\",source_workload_namespace=\"default\",destination_service=\"myapp.default.svc.cluster.local\",source_zone=\"us-east-1a\",destination_zone=\"us-east-1a\"}[5m]) or rate(istio_requests_total{reporter=\"source\",source_workload_namespace=\"default\",destination_service=\"myapp.default.svc.cluster.local\",source_zone=\"us-east-1b\",destination_zone=\"us-east-1b\"}[5m]) or rate(istio_requests_total{reporter=\"source\",source_workload_namespace=\"default\",destination_service=\"myapp.default.svc.cluster.local\",source_zone=\"us-east-1c\",destination_zone=\"us-east-1c\"}[5m])) / sum(rate(istio_requests_total{reporter=\"source\",source_workload_namespace=\"default\",destination_service=\"myapp.default.svc.cluster.local\",source_zone=~\"us-east-1[abc]\",destination_zone=~\"us-east-1[abc]\"}[5m]))",
          "legendFormat": "Same-zone %",
          "refId": "A"
        }
      ],
      "gridPos": {
        "x": 0,
        "y": 8,
        "w": 24,
        "h": 8
      },
      "fieldConfig": {
        "defaults": {
          "unit": "percent"
        }
      }
    }
  ],
  "time": {
    "from": "now-1h",
    "to": "now"
  },
  "refresh": "30s"
}
```

### リアルタイムでの確認

`proxy-config endpoints` はホストの健全性を確認するのに便利ですが、表示形式は EDS のローカリティ割り当てとは異なります。`proxy-config all -o json` には EDS が含まれるため、該当する ClusterLoadAssignment を確認してください。このクエリは、生の snake_case と正規化された camelCase の JSON フィールド名の両方を受け付けます。これは設定の根拠であり、実際に観測されたトラフィック分布ではありません。

```bash
istioctl proxy-config endpoints <pod-name> -n <namespace>

istioctl proxy-config all <pod-name> -n <namespace> -o json | \
  jq '.configs[] | select(.["@type"] | endswith("EndpointsConfigDump")) |
      ((.dynamic_endpoint_configs // .dynamicEndpointConfigs // [])[] |
       (.endpoint_config // .endpointConfig)) |
      select((.cluster_name // .clusterName) == "outbound|8080||myapp.default.svc.cluster.local") |
      .endpoints[] | {locality, priority}'
```

## トラブルシューティング

### ゾーン認識ルーティングが機能しない

ラベルを修正する前に、実際のクラウドトポロジーを確認してください。すべての Node に任意のゾーンラベルを付けると、スケジューラー、ストレージ、ルーティングの判断が変わり、メタデータが事実と異なる可能性があります。ルーティング例では、意図したポリシーが呼び出し元のプロキシに適用され、宛先エンドポイントを検出できる必要があります。

```bash
kubectl get nodes -L topology.kubernetes.io/region,topology.kubernetes.io/zone
kubectl get destinationrule -n <namespace>
kubectl describe destinationrule <name> -n <namespace>
istioctl analyze -n <namespace>
istioctl proxy-config clusters <pod-name> -n <namespace> --fqdn myapp.default.svc.cluster.local -o json
kubectl get pods -n <namespace> -l app=myapp -o wide
```

前述のコマンドで EDS を確認してください。Kubernetes EDS クラスターでは、クラスター設定の `.loadAssignment` はエンドポイントの情報源ではありません。Pod のゾーンラベルは Node から自動的にコピーされないため、`.spec.nodeName` を使って対応付けてください。

### 他のゾーンへ向かうトラフィックの割合が高い

構造化フィールドを使って、Pod の Node への配置と readiness を確認してください。Pod のステータスが Running でも未準備の場合があります。また、Node 数の集計は AZ 数の集計ではありません。ロールアウト中には、以下の 2 つのスナップショットの取得時刻が異なる可能性があります。

```bash
kubectl get nodes -o json > /tmp/zone-nodes.json
kubectl get pods -n default -l app=myapp -o json > /tmp/zone-pods.json
jq -r --slurpfile nodes /tmp/zone-nodes.json '
  ($nodes[0].items | map({key: .metadata.name,
    value: .metadata.labels["topology.kubernetes.io/zone"]}) | from_entries) as $zones |
  .items[] | [.metadata.name, (.spec.nodeName // "unscheduled"),
    ($zones[(.spec.nodeName // "")] // "unknown"),
    ([.status.conditions[]? | select(.type == "Ready") | .status][0] // "Unknown")] | @tsv
' /tmp/zone-pods.json

istioctl x envoy-stats <pod-name> -n <namespace> --output prom | grep outlier_detection
```

エンドポイントや排除の状態、送信元ローカリティに対する `from` の一致、接続の再利用、トラフィック量、ゾーン内の余剰キャパシティも確認してください。重み付けされた分散では、健全なトラフィックの一部が意図的に他のゾーンへ送られます。レプリカ数が不均衡でも、それだけで設定済みのゾーンの重みが変わるわけではありません。

### EKS でトポロジーラベルがない

AWS Node Termination Handler は中断／終了イベントに対応するものです。インストールしてもトポロジーラベルは修復されません。EKS の Node ブートストラップやクラウド連携、実際のインスタンス配置を確認してください。以下の診断は **読み取り専用で、EC2 Node のみが対象**です。providerID からインスタンス ID を取り出し、クラスターのリージョンを指定します。Node のラベルは変更しません。Fargate または EC2 以外のプロバイダーには、適切なプラットフォーム診断を使用してください。

```bash
CLUSTER_REGION=us-east-1
NODE_NAME=<node-name>
PROVIDER_ID=$(kubectl get node "$NODE_NAME" -o jsonpath='{.spec.providerID}')
INSTANCE_ID=${PROVIDER_ID##*/}
if [[ ! "$INSTANCE_ID" =~ ^i-([0-9a-f]{8}|[0-9a-f]{17})$ ]]; then
  echo "Expected an EC2 instance ID in providerID; inspect the node platform." >&2
  exit 1
fi
aws ec2 describe-instances --region "$CLUSTER_REGION" \
  --instance-ids "$INSTANCE_ID" \
  --query 'Reservations[].Instances[].{InstanceId:InstanceId,AZ:Placement.AvailabilityZone,State:State.Name}' \
  --output table
```

レビュー済みのブートストラップ修正またはラベル修正を適用する前に、アカウント／リージョンと、実際の Node の識別情報を確認してください。`aws:///zone/i-...` 形式の URI 全体を `--instance-ids` に渡さないでください。また、認証なしで IMDSv1 にアクセスできると想定しないでください。

## ベストプラクティス

### 1. Pod をゾーン間に均等に分散する

このフラグメントを Pod テンプレートの `spec` に配置し、selector が Pod のラベルと一致するようにしてください。制約は対象となるドメインを数えます。ゾーンが利用できない場合に、厳密なスケジューリングによって Pod を Pending のままにするべきか検討してください。


```yaml
# Use topologySpreadConstraints
topologySpreadConstraints:
- maxSkew: 1
  topologyKey: topology.kubernetes.io/zone
  whenUnsatisfiable: DoNotSchedule
  labelSelector:
    matchLabels:
      app: myapp
```

### 2. コストを最適化する

```yaml
# Prioritize same zone (80% or more)
distribute:
- from: us-east-1/us-east-1a/*
  to:
    "us-east-1/us-east-1a/*": 80
    "us-east-1/us-east-1b/*": 10
    "us-east-1/us-east-1c/*": 10
```

### 3. 高可用性を確保する

ローカリティの優先順位と外れ値検出を、検証済みの余剰キャパシティと組み合わせて使用してください。このフラグメントは `trafficPolicy.loadBalancer.localityLbSetting` の下に置きます。`failover` が並べ替えるのはリージョンであり、ゾーンではありません。また、`distribute` の代替設定です。

```yaml
failover:
- from: us-east-1
  to: us-west-2
```

### 4. ステートフルワークロードのストレージと可用性

EBS ボリュームと、それが接続されている EC2 インスタンスは、同じ AZ 内になければなりません。これは個々のボリューム／レプリカの配置を制約するものであり、StatefulSet のすべてのレプリカを同じ AZ に置く必要があるという意味ではありません。互換性のあるストレージとスケジューリングを用い、障害ドメインをまたぐデータベースのレプリケーション／フェイルオーバーを設計してください。トポロジーを考慮したルーティングでは、安全に書き込み可能なプライマリを選出できません。以下のアフィニティは、zoneA の既存ボリュームと意図的に結び付けられたワークロードのみを対象とします。すべてのステートフルレプリカを 1 つの AZ に配置する一般的な推奨ではありません。


```yaml
# Pod-spec fragment for one existing zonal volume/replica
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
      - matchExpressions:
        - key: topology.kubernetes.io/zone
          operator: In
          values:
          - us-east-1a
```

Kubernetes Service のトポロジーヒント／トラフィック分散と、Istio における Envoy の負荷分散は別の仕組みです。Service のアノテーションを有効にすれば、呼び出し元のサイドカーのローカリティポリシーも設定されるとは限りません。

## 参考資料

- [Istio のローカリティ負荷分散](https://istio.io/latest/docs/tasks/traffic-management/locality-load-balancing/)
- [Kubernetes のトポロジー対応ルーティング](https://kubernetes.io/docs/concepts/services-networking/topology-aware-routing/)
- [AWS EKS のレジリエンス](https://docs.aws.amazon.com/eks/latest/userguide/disaster-recovery-resiliency.html)
- [EKS ネットワークコストの最適化](https://docs.aws.amazon.com/eks/latest/best-practices/cost-opt-networking.html)
- [EBS ボリュームのアベイラビリティゾーン](https://docs.aws.amazon.com/ebs/latest/userguide/ebs-volumes.html)
- [AWS アベイラビリティゾーン ID](https://docs.aws.amazon.com/global-infrastructure/latest/regions/az-ids.html)
