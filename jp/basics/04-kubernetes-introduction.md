# Kubernetes入門

> **サポート対象バージョン**: upstream Kubernetes 1.36–1.38、EKS標準サポート 1.35–1.37（2026年12月19日時点）
> **最終更新日**: 2026年12月19日

Kubernetesプロジェクトは、直近3つのマイナーリリース（1.36–1.38）のリリースブランチを維持しています。upstream 1.35は**2027年2月28日**のサポート終了までパッチリリースを受け取り、upstream 1.34は**2026年10月27日**にサポートを終了しました。これらのupstreamの日付は、AWSにおけるEKSのサポート終了日とは別です。EKSの対象バージョンと日付は[AWS EKSのライフサイクル](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html)を確認してください。2026年12月19日時点で、EKS 1.34（標準サポート終了日は2026年12月2日）は延長サポートの対象です。

Kubernetes（K8s）は、コンテナ化されたアプリケーションのデプロイ、スケーリング、管理を自動化するオープンソースのコンテナオーケストレーションプラットフォームです。このドキュメントでは、Kubernetesの基本概念、アーキテクチャ、主要コンポーネント、機能について説明します。

これらの独立した学習用サンプルは、スキーマと公式ドキュメントに照らして静的にレビューされています。デプロイによって検証された本番構成ではありません。対象環境で、カスタムイメージ、名前やラベル、TLS、IAM/RBAC、CNI、ストレージの前提条件を確認し、プレースホルダーを置き換えてください。

## ラボ環境のセットアップ

このドキュメントの例を試すには、以下のツールと環境が必要です。

### 必要なツール

* **kubectl**: Kubernetesクラスターを操作するためのコマンドラインツール
* **ローカルクラスター用ドライバー**: minikube/kindがサポートするコンテナエンジンまたはVMドライバー。KubernetesノードではCRI v1ランタイムを使用します。
* **minikube** または **kind**: ローカルKubernetesクラスター（開発・学習用）

### インストール方法

**kubectlのインストール**:

```bash
# macOS: use a kubectl version within one minor of the API server.
brew install kubectl
```

```bash
# Linux: select an explicit compatible version and architecture.
set -euo pipefail
: "${KUBECTL_VERSION:?Set a cluster-compatible version, e.g. v1.37.1}"
case "$(uname -m)" in
  x86_64) KUBECTL_ARCH=amd64 ;;
  aarch64|arm64) KUBECTL_ARCH=arm64 ;;
  *) echo "Choose a supported kubectl architecture" >&2; exit 1 ;;
esac
curl --fail --location --output kubectl "https://dl.k8s.io/release/$KUBECTL_VERSION/bin/linux/$KUBECTL_ARCH/kubectl"
curl --fail --location --output kubectl.sha256 "https://dl.k8s.io/release/$KUBECTL_VERSION/bin/linux/$KUBECTL_ARCH/kubectl.sha256"
echo "$(cat kubectl.sha256)  kubectl" | sha256sum --check
sudo install -m 0755 kubectl /usr/local/bin/kubectl
```

```powershell
$ErrorActionPreference = "Stop"
$KubectlVersion = Read-Host "Cluster-compatible kubectl version (vX.Y.Z)"
$KubectlArch = Read-Host "Architecture (amd64 or arm64)"
if ($KubectlVersion -notmatch '^v\d+\.\d+\.\d+$' -or $KubectlArch -notin @('amd64','arm64')) { throw "Invalid version/architecture" }
$BaseUrl = "https://dl.k8s.io/release/$KubectlVersion/bin/windows/$KubectlArch"
Invoke-WebRequest "$BaseUrl/kubectl.exe" -OutFile kubectl.exe
Invoke-WebRequest "$BaseUrl/kubectl.exe.sha256" -OutFile kubectl.exe.sha256
if ((Get-FileHash kubectl.exe -Algorithm SHA256).Hash -ne (Get-Content kubectl.exe.sha256).Trim()) { throw "Checksum mismatch" }
# Move the verified binary to a directory included in PATH.
```

**minikubeのインストール**:

minikubeの公式スタートガイドを参照し、お使いのOS/アーキテクチャに合ったバイナリ、チェックサム、ドライバーを選択してください。LinuxとWindowsでは、それぞれのシェルで手順に従い、検証済みのバイナリをPATHに追加します。macOSの場合:

```bash
brew install minikube
minikube version
```

### ローカルクラスターの起動

```bash
minikube start
```

## 目次

* [Kubernetesとは？](04-kubernetes-introduction.md#what-is-kubernetes)
* [Kubernetesの歴史](04-kubernetes-introduction.md#history-of-kubernetes)
* [Kubernetesのアーキテクチャ](04-kubernetes-introduction.md#kubernetes-architecture)
* [Kubernetesの主要コンポーネント](04-kubernetes-introduction.md#kubernetes-main-components)
* [Kubernetesの基本オブジェクト](04-kubernetes-introduction.md#kubernetes-basic-objects)
* [Kubernetesのワークロードリソース](04-kubernetes-introduction.md#kubernetes-workload-resources)
* [KubernetesのServiceとネットワーキング](04-kubernetes-introduction.md#kubernetes-services-and-networking)
* [Kubernetesのストレージ](04-kubernetes-introduction.md#kubernetes-storage)
* [Kubernetesの構成とセキュリティ](04-kubernetes-introduction.md#kubernetes-configuration-and-security)
* [KubernetesとAmazon EKSの比較](04-kubernetes-introduction.md#kubernetes-vs-amazon-eks)
* [Kubernetesを始める](04-kubernetes-introduction.md#getting-started-with-kubernetes)

## Kubernetesとは？

Kubernetesはギリシャ語で「舵取り」や「操縦士」を意味し、コンテナ化されたアプリケーションのデプロイ、スケーリング、運用を自動化するオープンソースシステムです。Google社内のBorgシステムに着想を得て、2014年にオープンソースとして公開されました。

### Kubernetesの主な機能

1. **サービスディスカバリーとロードバランシング**: コンテナを外部に公開し、トラフィックを分散する
2. **ストレージオーケストレーション**: ローカルまたはクラウドのストレージシステムを自動的にマウントする
3. **ロールアウトとロールバック**: アプリケーションを段階的に更新し、オペレーターやツールによるロールバックをサポートする。Deploymentが失敗しても自動的にはロールバックされない
4. **自動ビンパッキング**: リソース要件に基づいて、コンテナをノードに配置する
5. **自己修復**: 失敗したコンテナを再起動し、応答しないコンテナを置き換える
6. **Secretと構成の管理**: 機密情報を保存し、構成を更新する
7. **水平スケーリング**: 簡単なコマンドやUIでアプリケーションをスケーリングする
8. **バッチ実行**: バッチおよびCIのワークロードを管理する

### Kubernetesが解決する課題

* **コンテナオーケストレーション**: 数百から数千のコンテナを効率的に管理する
* **高可用性**: レプリカ、配置、プローブ、キャパシティを活用した、耐障害性の高いアプリケーション設計をサポートする
* **スケーラビリティ**: トラフィックの増加に応じて自動スケーリングする
* **復旧**: 失敗したワークロードを調整する。災害復旧には、検証済みのバックアップと復元計画も必要
* **リソース効率**: ハードウェアリソースを効率的に利用する
* **宣言的構成**: インフラストラクチャをコードとして管理する
* **マルチクラウドとハイブリッドクラウド**: さまざまな環境にわたる一貫したデプロイと管理を実現する

## Kubernetesの歴史

### 背景

* **2003～2013年**: Google社内でBorgというコンテナオーケストレーションシステムを使用
* **2014年6月**: GoogleがKubernetesをオープンソースとして公開
* **2015年7月**: Kubernetes 1.0がリリースされ、Cloud Native Computing Foundation（CNCF）に寄贈
* **2016～2017年**: 主要なクラウドプロバイダーがマネージドKubernetesサービスを開始
* **2018年以降**: コンテナオーケストレーションの事実上の標準として確立

### 名前の由来

Kubernetes（κυβερνήτης）はギリシャ語で「舵取り」や「操縦士」を意味します。これは、コンテナ化されたアプリケーションを導く役割を表しています。「K」と「s」の間に8文字あるため、略称としてK8sが使われます。

### ロゴの意味

Kubernetesのロゴは、7本のスポークがある舵輪（船の操舵輪）を描いており、コンテナ化されたアプリケーションの進む方向を導くKubernetesの役割を表しています。

## Kubernetesのアーキテクチャ

Kubernetesはマスターノード型のアーキテクチャを採用しています。マスターノード（コントロールプレーン）がクラスターを管理し、ワーカーノードが実際のアプリケーションワークロードを実行します。

### コントロールプレーン（マスター）のコンポーネント

![Kubernetesコントロールプレーン: kubectlからのリクエストはkube-apiserverを経由してetcdに届き、kube-scheduler、kube-controller-manager、cloud-controller-managerはAPIサーバーを介して監視と調整を行います。](../.gitbook/assets/en-basics-04-kubernetes-introduction-0.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-basics-04-kubernetes-introduction-0.html)

1. **kube-apiserver**: Kubernetes APIを公開するコントロールプレーンのフロントエンド
2. **etcd**: Kubernetes APIオブジェクトとクラスター状態（アプリケーションのボリューム内容は含まない）を保存する、一貫性と高可用性を備えたKey-Valueストア
3. **kube-scheduler**: Podをノードに割り当てるコンポーネント
4. **kube-controller-manager**: コントローラープロセスを実行するコンポーネント
   * Node Controller: ノード停止時の通知と対応
   * Replication Controller: Podレプリカ数を適切な状態に維持
   * EndpointSlice Controller: Serviceのエンドポイントレコードを維持（従来のEndpointsは非推奨）
   * ServiceAccount controllerはデフォルトアカウントを作成する。projected Pod tokenではTokenRequestとkubeletによるローテーションを使用
5. **cloud-controller-manager**: クラウド固有の制御ロジックを含むコンポーネント
   * Node Controller: ノードが削除されたかどうかをクラウドプロバイダーに確認
   * Route Controller: クラウドインフラストラクチャにルートを設定
   * Service Controller: クラウドプロバイダーのロードバランサーを作成、更新、削除

### ノードのコンポーネント

![Kubernetesワーカーノード: kubeletはコントロールプレーンから指示を受け、Podコンテナを実行するCRIランタイム（containerd/CRI-O、または外部アダプター経由のDocker Engine）を制御し、kube-proxyはネットワークルールを維持します。](../.gitbook/assets/en-basics-04-kubernetes-introduction-1.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-basics-04-kubernetes-introduction-1.html)

1. **kubelet**: 各ノードで動作し、Pod内のコンテナが実行されていることを確認するエージェント
2. **kube-proxy**: 各ノードで動作し、KubernetesのServiceの概念を実装するネットワークプロキシ
3. **コンテナランタイム**: containerdやCRI-OなどのCRI v1を実装するソフトウェア。Docker Engineには別途CRIアダプターが必要

### 全体のアーキテクチャ

![Kubernetesクラスター全体: kubectlクライアントはkube-apiserverに接続し、kube-apiserverはetcd、kube-scheduler、kube-controller-manager、cloud-controller-managerと連携して、2つのワーカーノード上のkubelet、コンテナランタイム、kube-proxyを制御します。](../.gitbook/assets/en-basics-04-kubernetes-introduction-2.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-basics-04-kubernetes-introduction-2.html)

## Kubernetesの主要コンポーネント

### API Server（kube-apiserver）

APIサーバーはKubernetes APIを公開するコントロールプレーンのフロントエンドです。Kubernetes APIリクエストはAPIサーバーを経由しますが、アプリケーションのトラフィックやストレージI/OはAPIサーバーを経由しません。

**主な機能**:

* REST APIの提供
* 認証と認可
* リクエストの検証
* etcdとの通信
* 水平スケーリングが可能

### etcd

etcdはKubernetes APIオブジェクトとクラスター状態（アプリケーションのボリューム内容は含まない）を保存する、一貫性と高可用性を備えたKey-Valueストアです。

**主な機能**:

* 分散システム
* 強い一貫性
* 高可用性
* 安全なデータ保存
* 変更を監視するWatch機能

### Scheduler（kube-scheduler）

Schedulerは、新しく作成されたPodを実行するノードを選択するコントロールプレーンのコンポーネントです。

**スケジューリングのプロセス**:

1. **フィルタリング**: Podを実行できるノードを特定する
2. **スコアリング**: 条件に合うノードにスコアを付ける
3. **バインド**: 最適なノードにPodを割り当てる

**考慮事項**:

* リソース要件（CPU、メモリ）
* ハードウェア、ソフトウェア、ポリシー上の制約
* アフィニティ/アンチアフィニティの指定
* データの局所性
* ワークロード間の干渉

### Controller Manager（kube-controller-manager）

Controller Managerは、複数のコントローラープロセスを実行するコントロールプレーンのコンポーネントです。

**主なコントローラー**:

* **Node Controller**: ノードの状態を監視して対応
* **Replication Controller**: Podのレプリカ数を維持
* **EndpointSlice Controller**: Serviceのエンドポイントレコードを維持（従来のEndpointsは非推奨）
* **ServiceAccount controller**: デフォルトアカウントを作成する。現在のPod tokenはTokenRequestを通じて要求され、kubeletによってローテーションされる
* **Job Controller**: 1回限りのタスクを管理
* **CronJob Controller**: スケジュールされたタスクを管理
* **DaemonSet Controller**: 対象となる各ノード上のPodを調整
* **StatefulSet Controller**: ステートフルアプリケーションを管理
* **PV Controller**: PersistentVolumeを管理

### Cloud Controller Manager（cloud-controller-manager）

Cloud Controller Managerはクラウド固有の制御ロジックを含みます。CSIコントローラーのサイドカー/ドライバーとkubelet/ノードプラグインが、ストレージのプロビジョニング、アタッチ、マウントを処理します。これはCCMのボリュームコントローラーではありません。

**主なコントローラー**:

* **Node Controller**: クラウドプロバイダーAPIを通じてノードの状態を確認
* **Route Controller**: クラウド環境にルートを設定
* **Service Controller**: クラウドロードバランサーを作成、更新、削除

### kubelet

kubeletは各ノードで動作し、Pod内のコンテナが実行されていることを確認するエージェントです。

**主な機能**:

* PodSpecに従ってコンテナを実行
* コンテナの状態を報告
* コンテナのヘルスチェックを実行
* コンテナのライフサイクルを管理
* ノードの状態を報告

### kube-proxy

kube-proxyは各ノードで動作し、KubernetesのServiceの概念を実装するネットワークプロキシです。

**主な機能**:

* ServiceのIPとポートに対応するネットワークルールを維持
* 接続を転送
* ロードバランシングを実装

**動作モード**:

* **nftablesモード**: 1.33以降で安定版。カーネルとネットワークプラグインの互換性を確認する
* **iptablesモード**: Linux iptablesを使用するNAT実装（デフォルト）
* **IPVSモード**: 1.35以降非推奨。移行を計画する。従来のuserspaceモードは削除済み

## Kubernetesの基本オブジェクト

Kubernetesオブジェクトは、クラスターの状態を表す永続的なエンティティです。これらのオブジェクトは、クラスター内で実行中のアプリケーション、利用可能なリソース、ポリシーなどを記述します。

### Pod

PodはKubernetesでデプロイ可能な最小単位で、1つ以上のコンテナのグループを表します。Pod内のコンテナはネットワークを共有し、明示的にマウントされたボリュームを共有できます。また、同じノード上で実行されます。各コンテナのルートファイルシステムが自動的に共有されることはありません。

**主な機能**:

* 固有のIPアドレスを持つ
* ネットワーク名前空間を共有する（IPアドレスとポート空間が同じ）
* IPC名前空間を共有する
* ホスト名を共有する
* コンテナ間でlocalhost通信が可能

**Podの例**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: nginx-pod
  labels:
    app: nginx
spec:
  containers:
  - name: nginx
    image: nginx:1.30.6
    ports:
    - containerPort: 80
    volumeMounts:
    - name: logs
      mountPath: /var/log/nginx
  - name: log-sidecar
    image: busybox:1.38.0
    command:
    - /bin/sh
    - -c
    - until [ -f /var/log/nginx/access.log ]; do sleep 1; done; tail -F /var/log/nginx/access.log
    volumeMounts:
    - name: logs
      mountPath: /var/log/nginx
      readOnly: true
  volumes:
  - name: logs
    emptyDir: {}
```

### Namespace

Namespaceを使うと、1つのクラスター内でリソースグループを分離できます。チームやプロジェクトの整理に役立ちますが、Namespaceだけではネットワークや認可の分離は強制されません。

**デフォルトのNamespace**:

* **default**: デフォルトのNamespace
* **kube-system**: Kubernetesシステムが作成するオブジェクト用のNamespace
* **kube-public**: 慣例的に公開情報に使われるNamespace。実際のオブジェクトへのアクセスは引き続きRBACに依存
* **kube-node-lease**: ノードのハートビート用のNamespace

**Namespaceの例**:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: development
```

### ラベルとセレクター

ラベルはオブジェクトに付与するKey-Valueペアで、オブジェクトの識別や選択に使われます。セレクターを使うと、ラベルに基づいてオブジェクトを絞り込めます。

**ラベルの例**:

```yaml
metadata:
  labels:
    app: nginx
    environment: production
    tier: frontend
```

**セレクターの種類**:

* **等価ベース**: `=`, `!=`
* **集合ベース**: `in`, `notin`, `exists`

**セレクターの例**:

```yaml
selector:
  matchLabels:
    app: nginx
  matchExpressions:
    - {key: tier, operator: In, values: [frontend, middleware]}
    - {key: environment, operator: NotIn, values: [dev]}
```

### Annotation

Annotationは、オブジェクトを識別するためのものではないメタデータを保存するKey-Valueペアです。ツールやライブラリが使用する情報の保存に役立ちます。

**Annotationの例**:

```yaml
metadata:
  annotations:
    example.com/created-by: "admin"
    example.com/last-modified: "2023-07-01T12:00:00Z"
    prometheus.io/scrape: "true"
    prometheus.io/port: "9090"
```

### Node

Nodeは、Podを実行するKubernetesクラスター内のワーカーマシンです。物理マシンの場合も仮想マシンの場合もあります。

**Nodeの状態**:

* **Addresses**: ホスト名、内部IP、外部IP
* **Conditions**: Ready、DiskPressure、MemoryPressure、PIDPressure、NetworkUnavailable
* **Capacity**: CPU、メモリ、Podの最大数
* **Info**: カーネルバージョン、コンテナランタイムのバージョン、kubeletのバージョン

**Nodeの状態の例（Nodeのプロビジョニング用マニフェストではなく、Node/コントローラーから報告される情報）**:

```yaml
apiVersion: v1
kind: Node
metadata:
  name: worker-1
  labels:
    kubernetes.io/hostname: worker-1
    node-role.kubernetes.io/worker: ""
    topology.kubernetes.io/zone: us-east-1a
status:
  capacity:
    cpu: "4"
    memory: 8Gi
    pods: "110"
  conditions:
    - type: Ready
      status: "True"
  # ...
```

## Kubernetesのワークロードリソース

ワークロードリソースは、Podを管理して実行するためのオブジェクトです。Podの作成、スケーリング、更新、終了を管理します。

### ReplicaSet

ReplicaSetは、指定された数のPodオブジェクトを維持するよう調整します。Readyになるかどうかは、キャパシティ、構成の妥当性、アプリケーションにも依存します。Podが失敗または削除された場合、ReplicaSetは自動的に代わりのPodを作成します。

**主な機能**:

* 指定された数のPodレプリカを維持
* Podテンプレートを定義
* セレクターを使ってPodを識別

**ReplicaSetの例**:

```yaml
apiVersion: apps/v1
kind: ReplicaSet
metadata:
  name: nginx-replicaset
  labels:
    app: nginx
spec:
  replicas: 3
  selector:
    matchLabels:
      app: nginx
  template:
    metadata:
      labels:
        app: nginx
    spec:
      containers:
      - name: nginx
        image: nginx:1.30.6
        ports:
        - containerPort: 80
```

### Deployment

DeploymentはReplicaSetをさらに抽象化し、アプリケーションの宣言的な更新を提供します。Deploymentは、ローリングアップデート、ロールバック、スケーリングなどの機能を提供します。

**主な機能**:

* 宣言的なアプリケーション更新
* ローリングアップデートとロールバック
* Deploymentの履歴管理
* スケーリング

**Deploymentの例**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: nginx-deployment
  labels:
    app: nginx
spec:
  replicas: 3
  selector:
    matchLabels:
      app: nginx
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: nginx
    spec:
      containers:
      - name: nginx
        image: nginx:1.30.6
        ports:
        - containerPort: 80
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            cpu: 200m
            memory: 256Mi
        livenessProbe:
          httpGet:
            path: /
            port: 80
          initialDelaySeconds: 30
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /
            port: 80
          initialDelaySeconds: 5
          periodSeconds: 5
```

MySQLの例は、永続ストレージを使う単一インスタンスです。StatefulSetはデータベースのレプリケーション、フェイルオーバー、バックアップを構成しません。まずmysql-secret/passwordを用意し、StorageClassのプレースホルダーを置き換えてください。レプリカ数を増やすだけでは、独立したデータベースが作成されます。高可用性には、検証済みのデータベースOperator/レプリケーション構成が必要です。

### StatefulSet

StatefulSetは、状態の維持が必要なアプリケーション向けのワークロードリソースです。各Podに固有の識別子を割り当て、安定したネットワーク識別子と永続ストレージを提供します。

**主な機能**:

* 安定した固有のネットワーク識別子
* 安定した永続ストレージ
* 順序を保ったデプロイとスケーリング
* 順序を保った更新

**StatefulSetの例**:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: mysql
spec:
  clusterIP: None
  selector:
    app: mysql
  ports:
  - name: mysql
    port: 3306
    targetPort: 3306
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: mysql
spec:
  selector:
    matchLabels:
      app: mysql
  serviceName: mysql
  replicas: 1
  template:
    metadata:
      labels:
        app: mysql
        role: db
    spec:
      containers:
      - name: mysql
        image: mysql:8.4
        env:
        - name: MYSQL_ROOT_PASSWORD
          valueFrom:
            secretKeyRef:
              name: mysql-secret
              key: password
        ports:
        - containerPort: 3306
          name: mysql
        volumeMounts:
        - name: data
          mountPath: /var/lib/mysql
        readinessProbe:
          tcpSocket:
            port: 3306
          initialDelaySeconds: 10
          periodSeconds: 5
  volumeClaimTemplates:
  - metadata:
      name: data
    spec:
      accessModes:
      - ReadWriteOnce
      storageClassName: replace-with-storage-class
      resources:
        requests:
          storage: 10Gi
```

Linux上のFluent Bitの例は、デモ用にCRIログをstdoutへ送信します。フィードバックループを防ぐため自身のログを除外し、位置情報を記録するDBは別途永続化します。同じログをstdoutに再出力する別のコレクターと併用しないでください。本番環境では、外部の送信先と、レビュー済みのホストパス、権限、PSS例外が必要です。

### DaemonSet

DaemonSetは、対象となる各ノード上にPodを作成します。ただし、ノードセレクター、taint、キャパシティ、Admissionポリシーの影響は引き続き受けます。クラスターにノードが追加されるとPodが自動的に追加され、ノードが削除されるとPodも削除されます。

**主な用途**:

* ログコレクター（Fluentd、Logstash）
* 監視エージェント（Prometheus Node Exporter）
* ネットワークプラグイン（Calico、Cilium）
* ストレージデーモン（Ceph）

**DaemonSetの例**:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: intro-log-agent-config
  namespace: kube-system
data:
  fluent-bit.conf: |
    [SERVICE]
        Flush 5
        Parsers_File /fluent-bit/etc/parsers.conf
    [INPUT]
        Name tail
        Path /var/log/containers/*.log
        Exclude_Path /var/log/containers/intro-log-agent-*_kube-system_fluent-bit-*.log
        Parser cri
        Tag kube.*
        DB /var/lib/fluent-bit/tail.db
        Mem_Buf_Limit 5MB
        Skip_Long_Lines On
    [OUTPUT]
        Name stdout
        Match *
---
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: intro-log-agent
  namespace: kube-system
spec:
  selector:
    matchLabels:
      app: intro-log-agent
  template:
    metadata:
      labels:
        app: intro-log-agent
    spec:
      automountServiceAccountToken: false
      tolerations:
      - key: node-role.kubernetes.io/control-plane
        operator: Exists
        effect: NoSchedule
      containers:
      - name: fluent-bit
        image: cr.fluentbit.io/fluent/fluent-bit:5.1.3
        securityContext:
          runAsUser: 0
          allowPrivilegeEscalation: false
          readOnlyRootFilesystem: true
          capabilities:
            drop: [ALL]
        args:
        - -c
        - /fluent-bit/custom/fluent-bit.conf
        resources:
          requests:
            cpu: 100m
            memory: 100Mi
          limits:
            memory: 200Mi
        volumeMounts:
        - name: varlog
          mountPath: /var/log
          readOnly: true
        - name: config
          mountPath: /fluent-bit/custom
          readOnly: true
        - name: state
          mountPath: /var/lib/fluent-bit
      volumes:
      - name: varlog
        hostPath:
          path: /var/log
          type: Directory
      - name: config
        configMap:
          name: intro-log-agent-config
      - name: state
        hostPath:
          path: /var/lib/intro-log-agent
          type: DirectoryOrCreate
      nodeSelector:
        kubernetes.io/os: linux
```

### Job

Jobは1つ以上のPodを作成し、指定された数のPodが正常に終了するまで実行を続けます。バッチ処理に適しています。

**主な機能**:

* 1回限りのタスク実行
* 並列タスク実行
* 成功した完了数を追跡する。ただし、失敗や期限の上限に達するとJobが失敗する場合がある
* 失敗時の再試行

**Jobの例**:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: pi-calculator
spec:
  completions: 5
  parallelism: 2
  backoffLimit: 3
  template:
    spec:
      containers:
      - name: pi
        image: perl
        command: ["perl", "-Mbignum=bpi", "-wle", "print bpi(2000)"]
      restartPolicy: Never
```

再試行や期限の上限によりJobが失敗する場合があり、同じ作業が再実行されることもあるため、タスクは冪等にしてください。CronJobのスケジューリングは厳密な一度限りの実行を保証しません。Forbidは、同じCronJobから作成されたJobの重複実行だけを制御します。

### CronJob

CronJobは、指定されたスケジュールに従って定期的にJobを実行します。Linuxのcronジョブと同様に動作します。

**主な機能**:

* スケジュールに基づくタスク実行
* Cron式のサポート
* 同時実行ポリシーの設定
* 履歴の保持数制限

**CronJobの例**:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: database-backup
spec:
  timeZone: Etc/UTC
  schedule: "0 2 * * *"  # Run at 02:00 daily
  concurrencyPolicy: Forbid
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 1
  jobTemplate:
    spec:
      template:
        spec:
          containers:
          - name: backup
            image: database-backup:v1
            env:
            - name: DB_HOST
              value: "db.example.com"
          restartPolicy: OnFailure
```

## KubernetesのServiceとネットワーキング

Kubernetesのネットワークモデルは、互換性のあるCNIによってPodのネットワーキングが提供されることを前提としています。到達可能性はNetworkPolicy、ファイアウォール、トポロジーの影響を受けます。ServiceはPodの集合に対して安定したエンドポイントを提供します。

### Service

Serviceは、Podの集合に対して単一のエンドポイントとロードバランシングを提供します。Podは動的に作成・削除されますが、Serviceによってその変化にかかわらず安定したネットワークアドレスが提供されます。

**Serviceの種類**:

* **ClusterIP**: クラスター内からのみアクセス可能なService（デフォルト）
* **NodePort**: 各ノードのIPアドレスと特定のポートを通じて外部からアクセス可能
* **LoadBalancer**: クラウドプロバイダーのロードバランサーを使って外部からアクセス可能
* **ExternalName**: 外部Service向けのCNAMEレコードを作成

![この図は、NodePortおよびLoadBalancer Serviceを通じた外部アクセスを示しています。Ingress/Gatewayなど、ほかの入口も使用できます。ClusterIP Serviceは内部にとどまり、3種類のServiceすべてがポート80へのリクエストを同じPod（Pod 1、2、3）にロードバランシングします。](../.gitbook/assets/en-basics-04-kubernetes-introduction-3.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-basics-04-kubernetes-introduction-3.html)

**Serviceの例**:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: nginx-service
spec:
  selector:
    app: nginx
  ports:
  - port: 80
    targetPort: 80
  type: ClusterIP
```

**NodePort Serviceの例**:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: nginx-nodeport
spec:
  selector:
    app: nginx
  ports:
  - port: 80
    targetPort: 80
    nodePort: 30080
  type: NodePort
```

このAWSの例には、AWS Load Balancer ControllerとIAM/ネットワークの前提条件が必要です。EKS Auto Modeでは異なるloadBalancerClassを使用します。ローカルクラスターでは、各環境に対応する独自のLoadBalancer実装が必要です。

**LoadBalancer Serviceの例**:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: nginx-lb
  annotations:
    service.beta.kubernetes.io/aws-load-balancer-scheme: internet-facing
    service.beta.kubernetes.io/aws-load-balancer-nlb-target-type: ip
spec:
  selector:
    app: nginx
  ports:
  - port: 80
    targetPort: 80
  type: LoadBalancer
  loadBalancerClass: service.k8s.aws/nlb
```

この例には、インストール済みのTraefik、そのtraefik IngressClass、app1/app2 Service、TLS Secretが必要です。パス/app1と/app2は書き換えられず、バックエンド側で処理できる必要があります。Ingressリソースを作成しても、コントローラーはインストールされません。

### Ingress

Ingressは、クラスター外部から内部ServiceへのHTTPおよびHTTPSルーティングを管理するAPIオブジェクトです。Ingressはロードバランシング、SSL終端、名前ベースの仮想ホスティングなどを提供します。

**Ingress Controller**:

* **ingress-nginx（2026年3月に退役）**: コミュニティの従来型コントローラー。新規導入では保守されているコントローラーを選択してください。F5 NGINX Ingress Controllerは別のプロジェクトです。
* **AWS Load Balancer Controller**: AWS Application Load BalancerをベースとするIngress Controller
* **Traefik**: クラウドネイティブなエッジルーター
* **Istio Ingress**: サービスメッシュベースのIngress

**Ingressの例**:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: example-ingress
spec:
  ingressClassName: traefik
  rules:
  - host: example.com
    http:
      paths:
      - path: /app1
        pathType: Prefix
        backend:
          service:
            name: app1-service
            port:
              number: 80
      - path: /app2
        pathType: Prefix
        backend:
          service:
            name: app2-service
            port:
              number: 80
  tls:
  - hosts:
    - example.com
    secretName: example-tls
```

### NetworkPolicy

NetworkPolicyを使うと、Pod間の通信を制御できます。デフォルトではすべてのPodが相互に通信できますが、NetworkPolicyを使って制限できます。&#x20;

![default Namespaceでは、外部リクエストがfrontend、API、databaseのPodを経由します。db-network-policy NetworkPolicyがrole=dbのPodを保護し、monitoring NamespaceのPrometheusは3つの層すべてをスクレイプします。](../.gitbook/assets/en-basics-04-kubernetes-introduction-4.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-basics-04-kubernetes-introduction-4.html)

**主な機能**:

* Pod間の通信を制御
* Namespace間の通信を制御
* Ingress（受信）とEgress（送信）トラフィックを制御
* ポートとプロトコルに基づくフィルタリング

**NetworkPolicyの例**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: db-network-policy
  namespace: default
spec:
  podSelector:
    matchLabels:
      role: db
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          role: api
    ports:
    - protocol: TCP
      port: 3306
  - from:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: monitoring
      podSelector:
        matchLabels:
          app: prometheus
    ports:
    - protocol: TCP
      port: 9104
  egress:
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
      podSelector:
        matchLabels:
          k8s-app: kube-dns
    ports:
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
```

NetworkPolicyの許可ルールは加算方式です。このポリシーは、role=apiからDBのポート3306へのアクセスと、monitoring Namespace内のapp=prometheusから、別途インストールされたDB exporterのポート9104へのアクセスを許可します。DBからPrometheusのポート9090への接続は許可しません。実際のクラスターにおけるDNS/NodeLocal DNSの構成に合わせて、DNS向けEgressのセレクターを調整してください。

### DNS

Kubernetesディストリビューションでは、サービスディスカバリー用にCoreDNSが一般的にデプロイされています。ConfigMapを編集する際は、ディストリビューションが管理する設定を保持してください。以下のpods insecureモードは、Podの存在を確認せずに従来型のIPベースレコードを提供します。これらのレコードが不要ならdisabledを使うか、追加の監視とメモリコストを伴うverifiedを使用してください。

**DNS名の形式**:

* **Service**: `<service-name>.<namespace>.svc.cluster.local`
* **Pod**: `<pod-ip-with-dashes>.<namespace>.pod.cluster.local`（IPv4レコード。CoreDNSのpodsモードに依存）

**DNS構成の例**:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: coredns
  namespace: kube-system
data:
  Corefile: |
    .:53 {
        errors
        health
        ready
        kubernetes cluster.local in-addr.arpa ip6.arpa {
          pods insecure
          fallthrough in-addr.arpa ip6.arpa
        }
        prometheus :9153
        forward . /etc/resolv.conf
        cache 30
        loop
        reload
        loadbalance
    }
```

### Service Mesh

Service Meshは、マイクロサービス間の通信を管理するインフラストラクチャ層です。Service Meshは、トラフィック管理、セキュリティ、可観測性を提供します。

**主なService Mesh**:

* **Istio**: 最も広く使われているService Mesh
* **Linkerd**: 軽量なService Mesh
* **AWS App Mesh**: サポートは2026年9月30日に終了。AWSによると、コンソールとリソースはすでにアクセスできません。

**Istio VirtualServiceの例**:

```yaml
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: reviews-route
spec:
  hosts:
  - reviews
  http:
  - match:
    - headers:
        end-user:
          exact: jason
    route:
    - destination:
        host: reviews
        subset: v2
  - route:
    - destination:
        host: reviews
        subset: v1
---
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: reviews-subsets
spec:
  host: reviews
  subsets:
  - name: v1
    labels:
      version: v1
  - name: v2
    labels:
      version: v2
```

## Kubernetesのストレージ

Kubernetesは、コンテナ化されたアプリケーション向けにさまざまなストレージオプションを提供します。Podの再起動や再スケジュール後もデータを永続化する方法を提供します。

![Kubernetesストレージ: Pod 1とPod 2はPersistentVolumeClaims（pvc-1、pvc-2）を介してPersistentVolume（pv-1、pv-3）にバインドされ、標準のStorageClassがPVを動的にプロビジョニングし、各PVはAWS EBSボリュームに対応します。](../.gitbook/assets/en-basics-04-kubernetes-introduction-5.png)

[🔍 インタラクティブな図を見る](https://www.atomai.click/kubernetes-docs/archmaps/en-basics-04-kubernetes-introduction-5.html)

### Volume

Volumeは、Podのライフサイクルを通じてデータを永続化するために、Pod内のコンテナにマウントできるディレクトリです。Pod内のコンテナ間でデータを共有するためにも使われます。

**主なVolumeの種類**:

* **emptyDir**: 空のディレクトリとして作成され、Podが削除されると削除される
* **hostPath**: ホストノードのファイルシステムからPodにマウントする
* **configMap**: ConfigMapをVolumeとしてマウントする
* **secret**: SecretをVolumeとしてマウントする
* **persistentVolumeClaim**: PersistentVolumeをPodにマウントする

**emptyDir Volumeの例**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: test-pd
spec:
  containers:
  - name: test-container
    image: nginx:1.30.6
    volumeMounts:
    - mountPath: /cache
      name: cache-volume
  volumes:
  - name: cache-volume
    emptyDir: {}
```

### PersistentVolume（PV）

PersistentVolumeは、クラスター内のストレージリソースを表すAPIオブジェクトです。Podとは独立して存在し、管理者が静的にプロビジョニングするか、ストレージプロビジョナーが動的にプロビジョニングします。

**アクセスモード**:

* **ReadWriteOnce（RWO）**: 1つのノードから読み書き可能な状態でマウントできる
* **ReadOnlyMany（ROX）**: 複数のノードから読み取り専用でマウントできる
* **ReadWriteMany（RWX）**: 複数のノードから読み書き可能な状態でマウントできる
* **ReadWriteOncePod（RWOP）**: 対応するCSI Volumeへのアクセスを単一のPodに限定する。RWOだけでは、同じノード上の複数のPodによるアクセスも可能

EBS CSI driverがすでにインストールされ、IAM権限がすでに設定されている必要があります。既存のVolume IDと、そのVolumeが実際に存在するAvailability Zoneを使用してください。別の場所で使用中のVolumeを再利用しないでください。これらのストレージ例はAWS固有です。ローカルクラスターでは独自のプロビジョナーが必要です。

**PersistentVolumeの例**:

```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: pv-example
spec:
  capacity:
    storage: 10Gi
  accessModes:
  - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: ebs-gp3
  csi:
    driver: ebs.csi.aws.com
    volumeHandle: vol-0123456789abcdef0
    fsType: ext4
  nodeAffinity:
    required:
      nodeSelectorTerms:
      - matchExpressions:
        - key: topology.kubernetes.io/zone
          operator: In
          values:
          - replace-with-volume-az
```

### PersistentVolumeClaim（PVC）

PersistentVolumeClaimは、ユーザーのストレージ要求を表すAPIオブジェクトです。PodはPVCを介してPVにアクセスします。

**PersistentVolumeClaimの例**:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: pvc-example
spec:
  accessModes:
  - ReadWriteOnce
  resources:
    requests:
      storage: 5Gi
  storageClassName: ebs-gp3
```

**PVCを使用するPodの例**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: mypod
spec:
  containers:
    - name: myfrontend
      image: nginx:1.30.6
      volumeMounts:
      - mountPath: "/var/www/html"
        name: mypd
  volumes:
    - name: mypd
      persistentVolumeClaim:
        claimName: pvc-example
```

### StorageClass

StorageClassは、管理者が提供するストレージの「クラス」を記述します。クラスター管理者が定めるサービス品質、バックアップポリシー、その他の任意のポリシーを提供できます。

**StorageClassの例**:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: ebs-gp3
provisioner: ebs.csi.aws.com
parameters:
  type: gp3
  csi.storage.k8s.io/fstype: ext4
  encrypted: 'true'
reclaimPolicy: Delete
allowVolumeExpansion: true
volumeBindingMode: WaitForFirstConsumer
```

### 動的プロビジョニング

動的プロビジョニングは、StorageClassを使ったPVC要求に応じてPVを自動的に作成する機能です。

**動的プロビジョニングの例**:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: dynamic-pvc
spec:
  accessModes:
  - ReadWriteOnce
  resources:
    requests:
      storage: 10Gi
  storageClassName: ebs-gp3
```

### CSI（Container Storage Interface）

CSIは、Kubernetesとストレージシステム間の標準インターフェースを提供します。これにより、ストレージプロバイダーはKubernetesのコードを変更せずに、独自のストレージドライバーを開発できます。

**主なCSI driver**:

* **AWS EBS CSI Driver**: Amazon EBS Volumeの管理
* **AWS EFS CSI Driver**: Amazon EFSファイルシステムの管理
* **AWS FSx for Lustre CSI Driver**: FSx for Lustreファイルシステムの管理
* **GCE PD CSI Driver**: Google Compute Engine Persistent Diskの管理
* **Azure Disk CSI Driver**: Azure Diskの管理

**インストール済みのCSI driverを使用するStorageClass**:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: ebs-sc
provisioner: ebs.csi.aws.com
parameters:
  type: gp3
  encrypted: 'true'
  csi.storage.k8s.io/fstype: ext4
volumeBindingMode: WaitForFirstConsumer
```

## Kubernetesの構成とセキュリティ

Kubernetesは、アプリケーションの構成とセキュリティを管理するためのさまざまなオブジェクトと仕組みを提供します。

### ConfigMap

ConfigMapは、構成データをKey-Valueペアとして保存するAPIオブジェクトです。PodはConfigMapのデータを環境変数、コマンドライン引数、または構成ファイルとして使用できます。

**ConfigMapの例**:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-config
data:
  app.properties: |
    app.name=MyApp
    app.version=1.0.0
    app.environment=production
  log-level: INFO
  max-connections: "100"
```

環境変数の値は自動的には更新されません。変更後はPodを再作成してください。Volumeの更新は最終的に反映されるため、アプリケーションの再読み込みが必要です。subPathでマウントしたVolumeには更新が反映されません。

**ConfigMapを使用するPodの例**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: config-pod
spec:
  containers:
  - name: app
    image: myapp:1.0
    env:
    - name: LOG_LEVEL
      valueFrom:
        configMapKeyRef:
          name: app-config
          key: log-level
    volumeMounts:
    - name: config-volume
      mountPath: /etc/config
  volumes:
  - name: config-volume
    configMap:
      name: app-config
```

### Secret

Secretは、パスワード、token、鍵などの機密情報を保存するAPIオブジェクトです。ConfigMapと似ていますが、機密データ用に設計されています。

**Secretの種類**:

* **Opaque**: 任意のユーザー定義データ（デフォルト）
* **kubernetes.io/service-account-token**: 手動で要求する、従来型の長期間有効なtoken Secret。TokenRequest/projected tokenを推奨
* **kubernetes.io/dockercfg**: シリアライズされた\~/.dockercfgファイル
* **kubernetes.io/dockerconfigjson**: シリアライズされた\~/.docker/config.jsonファイル
* **kubernetes.io/basic-auth**: Basic認証用の認証情報
* **kubernetes.io/ssh-auth**: SSH認証用の認証情報
* **kubernetes.io/tls**: TLSクライアントまたはサーバー用のデータ

dataフィールドではbase64エンコードを使用しますが、暗号化は行いません。RBACと、クラスターに適した保存時暗号化でSecretを保護してください。EKS 1.28以降では、すべてのKubernetes APIデータがデフォルトで暗号化されます。以下の値はデモ専用のため、置き換える必要があります。

**Secretの例**:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: db-credentials
type: Opaque
data:
  username: YWRtaW4=  # base64 encoded "admin"
  password: cGFzc3dvcmQxMjM=  # base64 encoded "password123"
```

**Secretを使用するPodの例**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: secret-pod
spec:
  containers:
  - name: db-client
    image: db-client:1.0
    env:
    - name: DB_USERNAME
      valueFrom:
        secretKeyRef:
          name: db-credentials
          key: username
    - name: DB_PASSWORD
      valueFrom:
        secretKeyRef:
          name: db-credentials
          key: password
```

### RBAC（Role-Based Access Control）

RBACはKubernetes APIへのアクセスを制御する仕組みです。RoleとRoleBindingを使って、ユーザーやServiceAccountに特定の権限を付与します。

**主なRBACオブジェクト**:

* **Role**: Namespace内の権限セットを定義する
* **ClusterRole**: クラスターリソース/Namespaceリソースに再利用可能なルールを定義する。有効な適用範囲はバインド先によって決まる
* **RoleBinding**: Roleをユーザー、グループ、ServiceAccountにバインドする
* **ClusterRoleBinding**: ClusterRoleをユーザー、グループ、ServiceAccountにバインドする

**Roleの例**:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  namespace: default
  name: pod-reader
rules:
- apiGroups: [""]
  resources: ["pods"]
  verbs: ["get", "watch", "list"]
```

**RoleBindingの例**:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: read-pods
  namespace: default
subjects:
- kind: User
  name: jane
  apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
```

### ServiceAccount

ServiceAccountは、Pod内で実行されるプロセスのIDを提供します。PodはServiceAccountを使ってKubernetes APIと通信します。

**ServiceAccountの例**:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: app-sa
  namespace: default
```

**ServiceAccountを使用するPodの例**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sa-pod
spec:
  serviceAccountName: app-sa
  containers:
  - name: app
    image: myapp:1.0
```

### NetworkPolicy

NetworkPolicyを使うと、Pod間の通信を制御できます。デフォルトではすべてのPodが相互に通信できますが、NetworkPolicyを使って制限できます。

**NetworkPolicyの例**:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: db-network-policy
  namespace: default
spec:
  podSelector:
    matchLabels:
      role: db
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          role: api
    ports:
    - protocol: TCP
      port: 3306
  - from:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: monitoring
      podSelector:
        matchLabels:
          app: prometheus
    ports:
    - protocol: TCP
      port: 9104
  egress:
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: kube-system
      podSelector:
        matchLabels:
          k8s-app: kube-dns
    ports:
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
```

### Pod Security AdmissionとSecurityContext

PodSecurityPolicyは1.25で削除されました。Pod Security AdmissionはNamespaceラベルを使ってPod Security Standardsを適用します。SecurityContextはワークロード自体を構成するものであり、Admissionによる適用を代替するものではありません。

**Pod SecurityContextの例**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: security-context-pod
spec:
  securityContext:
    runAsUser: 1000
    runAsGroup: 3000
    fsGroup: 2000
    runAsNonRoot: true
    seccompProfile:
      type: RuntimeDefault
  containers:
  - name: app
    image: myapp:1.0
    securityContext:
      allowPrivilegeEscalation: false
      capabilities:
        drop:
        - ALL
```

### Pod Security Standards

Pod Security Standardsは、Podのセキュリティ要件を定める3つのポリシーレベルを提供します。

1. **Privileged**: 制限なし。すべての機能が許可される
2. **Baseline**: 既知の権限昇格を防止する
3. **Restricted**: ベストプラクティスを適用する厳格な制限

**Pod Security Standardsの適用例**:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: my-namespace
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

## KubernetesとAmazon EKSの比較

Amazon EKS（Elastic Kubernetes Service）はAWSが提供するマネージドKubernetesサービスです。EKSはAWSとの統合機能を備えた標準Kubernetes APIを公開します。以下の比較は従来型のEC2ノードグループを前提としています。Auto Mode、Fargate、Hybrid Nodesでは責任範囲とサポートされる機能が異なります。

### 主な違い

| 特性 | セルフマネージドKubernetes | Amazon EKS |
| ------------------------ | ----------------------------------------------- | ----------------------------------------------------------------- |
| コントロールプレーンの管理 | ユーザーが直接管理 | AWSが管理 |
| 高可用性 | ユーザーが構成する必要がある | デフォルトで提供（複数のAvailability Zoneにデプロイ） |
| アップグレード | ユーザーが直接実施 | コントロールプレーンのアップグレードはAWSが管理。ノード/アドオンのアップグレードは調整が必要 |
| セキュリティパッチ | ユーザーが直接適用 | AWSはコントロールプレーンにパッチを適用。マネージドノードのAMIロールアウトは引き続きユーザーの責任（Auto Modeでは異なる） |
| 認証 | さまざまな選択肢を構成する必要がある | AWS IAMと統合 |
| ネットワーキング | CNIプラグインの選択と構成が必要 | Amazon VPC CNIをデフォルトで提供 |
| ロードバランシング | 手動で構成する必要がある | AWS Load Balancer Controllerと統合 |
| ストレージ | ストレージdriverの構成が必要 | EBS、EFS、FSx CSI driverと統合 |
| 監視 | 手動でセットアップする必要がある | CloudWatch Container Insightsと統合 |
| コスト | インフラストラクチャ費用と運用負荷 | コントロールプレーン費用＋インフラストラクチャ費用 |

### EKSの追加機能

1. **AWS IAMとの統合**: Kubernetes RBACとAWS IAMの統合
2. **AWS Load Balancer Controller**: ALBおよびNLBとKubernetes Service/Ingressの統合
3. **EKS Managed Node Groups**: ノードのライフサイクル管理を自動化
4. **Fargate Profiles**: サーバーレスなKubernetes Pod実行
5. **VPC CNI Plugin**: AWS VPCネットワーキングとの統合
6. **CloudWatch Container Insights**: コンテナの監視とログ記録
7. **AWS App Mesh**: サポートは2026年9月30日に終了。AWSによると、コンソールとリソースはすでにアクセスできません
8. **AWS Distro for OpenTelemetry**: 分散トレーシングと監視
9. **EKS ConsoleとCLI**: 管理インターフェース
10. **EKS Blueprints**: ベストプラクティスに基づくクラスター構成

### EKS固有のコンポーネント

1. **EKS Control Plane**: 複数のAvailability Zoneにまたがる高可用性
2. **EKS Node AMI**: AWSが提供するAL2023/Bottlerocket/Windowsの選択肢と、Ubuntuなど別途提供される互換AMI
3. **EKS Managed Node Groups**: ノードグループの更新ワークフロー。ワークロードに応じたノードのスケーリングにはautoscalerが必要
4. **EKS Fargate**: サーバーレスのコンテナ実行環境
5. **EKS Connector**: 外部のKubernetesクラスターをAWSコンソールに接続
6. **EKS Anywhere**: オンプレミス環境でEKS互換クラスターを実行
7. **EKS Distro**: AWSが管理するKubernetesディストリビューション

### AWSサービスとの統合

EKSは、次のAWSサービスと統合されます。

1. **Amazon VPC**: ネットワークインフラストラクチャ
2. **AWS IAM**: 認証と認可
3. **Amazon ECR**: コンテナイメージリポジトリ
4. **AWS Load Balancer**: アプリケーショントラフィックの分散
5. **Amazon EBS/EFS/FSx**: 永続ストレージ
6. **AWS CloudWatch**: 監視とログ記録
7. **AWS CloudTrail**: AWS APIの監査。Kubernetes APIの監査にはEKS監査ログが必要
8. **AWS KMS**: 暗号化キーの管理
9. **AWS WAF**: ALBなど、サポートされるアプリケーションの入口にアタッチする。EKS APIエンドポイントに直接アタッチすることはできない
10. **AWS Shield**: DDoS保護
11. **AWS X-Ray**: 分散トレーシング
12. **AWS App Mesh**: サポートは2026年9月30日に終了。既存のワークロードは移行が必要
13. **AWS SageMaker**: 機械学習ワークロード
14. **AWS Bedrock**: 生成AIワークロード

## Kubernetesを始める

Kubernetesを始める方法はいくつかあります。ここでは、ローカル開発環境とAWS EKSでKubernetesを起動する方法を簡単に紹介します。

### ローカル開発環境

#### Minikube

MinikubeはローカルKubernetesクラスターを実行し、シングルノードとマルチノードの両方の構成をサポートします。

**インストールと起動**:

```bash
# Install
brew install minikube

# Start
minikube start

# Check status
minikube status

# Inspect workloads; see the maintained Headlamp UI section below.
kubectl get pods -A
```

#### Kind（Kubernetes in Docker）

Kindはコンテナをノードとして使ってローカルクラスターを実行し、サポート対象のDocker/Podman/nerdctlプロバイダーを利用できます。

**インストールと起動**:

```bash
# Install
brew install kind

# Create cluster
kind create cluster --name my-cluster

# Check cluster
kind get clusters
kubectl cluster-info --context kind-my-cluster
```

#### Docker Desktop

Docker Desktopは、MacとWindowsでKubernetesを簡単に実行する機能を提供します。

**セットアップ**:

1. Docker Desktopをインストールする
2. Settings > Kubernetes > 「Enable Kubernetes」にチェックを入れる
3. 「Apply & Restart」をクリックする

### AWS EKS

#### eksctlを使ったEKSクラスターの作成

eksctlは、EKSクラスターを作成・管理するためのシンプルなCLIツールです。

**インストールとクラスターの作成**:

```bash
# Install a reviewed eksctl release from the official eksctl-io GitHub releases,
# verify eksctl_checksums.txt, and place the binary in PATH.
eksctl version
# Use an existing short-lived AWS login/SSO profile with required permissions.
aws sts get-caller-identity
# This example provisions real AWS resources. Choose the intended account/Region,
# supported EKS version, networking and IAM configuration before running it.
: "${EKS_VERSION:?Set a version supported by EKS, not upstream latest}"
eksctl create cluster \
  --name my-cluster \
  --region ap-northeast-2 \
  --version "$EKS_VERSION" \
  --nodegroup-name standard-workers \
  --node-type t3.medium \
  --node-ami-family AmazonLinux2023 \
  --node-private-networking \
  --nodes 3 --nodes-min 1 --nodes-max 4 --managed
kubectl get nodes
```

#### AWS Management Consoleを使ったEKSクラスターの作成

AWS Management ConsoleからEKSクラスターを作成することもできます。

**手順**:

1. AWS Management Consoleにログインする
2. EKSサービスに移動する
3. 「Create cluster」をクリックする
4. クラスター名、IAMロール、VPC、サブネットを構成する
5. セキュリティグループを構成する
6. ログ記録のオプションを構成する
7. クラスターを作成する
8. ノードグループを追加する

### kubectlのインストールと構成

kubectlは、Kubernetesクラスターを操作するためのコマンドラインツールです。

**インストール**:

```bash
# macOS: use a kubectl version within one minor of the API server.
brew install kubectl
```

```bash
# Linux: select an explicit compatible version and architecture.
set -euo pipefail
: "${KUBECTL_VERSION:?Set a cluster-compatible version, e.g. v1.37.1}"
case "$(uname -m)" in
  x86_64) KUBECTL_ARCH=amd64 ;;
  aarch64|arm64) KUBECTL_ARCH=arm64 ;;
  *) echo "Choose a supported kubectl architecture" >&2; exit 1 ;;
esac
curl --fail --location --output kubectl "https://dl.k8s.io/release/$KUBECTL_VERSION/bin/linux/$KUBECTL_ARCH/kubectl"
curl --fail --location --output kubectl.sha256 "https://dl.k8s.io/release/$KUBECTL_VERSION/bin/linux/$KUBECTL_ARCH/kubectl.sha256"
echo "$(cat kubectl.sha256)  kubectl" | sha256sum --check
sudo install -m 0755 kubectl /usr/local/bin/kubectl
```

```powershell
$ErrorActionPreference = "Stop"
$KubectlVersion = Read-Host "Cluster-compatible kubectl version (vX.Y.Z)"
$KubectlArch = Read-Host "Architecture (amd64 or arm64)"
if ($KubectlVersion -notmatch '^v\d+\.\d+\.\d+$' -or $KubectlArch -notin @('amd64','arm64')) { throw "Invalid version/architecture" }
$BaseUrl = "https://dl.k8s.io/release/$KubectlVersion/bin/windows/$KubectlArch"
Invoke-WebRequest "$BaseUrl/kubectl.exe" -OutFile kubectl.exe
Invoke-WebRequest "$BaseUrl/kubectl.exe.sha256" -OutFile kubectl.exe.sha256
if ((Get-FileHash kubectl.exe -Algorithm SHA256).Hash -ne (Get-Content kubectl.exe.sha256).Trim()) { throw "Checksum mismatch" }
# Move the verified binary to a directory included in PATH.
```

**基本コマンド**:

```bash
# Check cluster info
kubectl cluster-info

# List nodes
kubectl get nodes

# Check pods in all namespaces
kubectl get pods --all-namespaces

# Create deployment
kubectl create deployment nginx --image=nginx:1.30.6

# Expose service
kubectl expose deployment nginx --port=80 --type=ClusterIP
# Run port-forward in a separate terminal; stop it when finished.
kubectl port-forward service/nginx 8080:80

# Check logs
kubectl logs <pod-name>

# Execute command in pod container
kubectl exec -it <pod-name> -- /bin/bash
```

### Headlamp UIの使用

Kubernetes Dashboardはアーカイブされ、保守されていません。既存のRBACによって権限が制限されたIDを使い、Headlampを使用してください。以下のHelmの例では、cluster-adminへの自動バインドを無効にし、安全ではない共有service-account-tokenモードも有効にしません。管理者は、別途、範囲を絞った権限を付与できます。

```bash
helm repo add headlamp https://kubernetes-sigs.github.io/headlamp/
helm repo update headlamp
: "${HEADLAMP_CHART_VERSION:?Set a reviewed chart version}"
helm upgrade --install headlamp headlamp/headlamp \
  --namespace kube-system --version "$HEADLAMP_CHART_VERSION" \
  --set clusterRoleBinding.create=false \
  --set config.unsafeUseServiceAccountToken=false
kubectl -n kube-system port-forward service/headlamp 8080:80
```

ローカルで`http://localhost:8080`を開き、インストールされているHeadlampのバージョンに応じたログイン手順に従ってください。公開Ingressには、別途TLSと認証の構成が必要です。

## まとめ

Kubernetesは、コンテナ化されたアプリケーションのデプロイ、スケーリング、管理を自動化する強力なプラットフォームです。このドキュメントで扱った主な内容をまとめます。

### コアアーキテクチャ

* **コントロールプレーン**: クラスターの中枢（API Server、etcd、Scheduler、Controller Manager）
* **ワーカーノード**: 実際のアプリケーションを実行するノード（kubelet、kube-proxy、コンテナランタイム）
* **宣言的構成**: 望ましい状態を定義すると、Kubernetesが現在の状態を望ましい状態に一致させる

### 主なオブジェクトとリソース

* **基本オブジェクト**: Pod、Service、Volume、Namespace
* **ワークロードリソース**: Deployment、StatefulSet、DaemonSet、Job、CronJob
* **構成とセキュリティ**: ConfigMap、Secret、RBAC、ServiceAccount
* **ネットワーキング**: Service、Ingress、NetworkPolicy
* **ストレージ**: PersistentVolume、PersistentVolumeClaim、StorageClass

### 推奨する学習手順

**ステップ1: ローカル環境を構築する**

* minikubeまたはkindでローカルクラスターを作成する
* kubectlコマンドを学ぶ
* 基本オブジェクト（Pod、Deployment、Service）を使って練習する

**ステップ2: コア概念を習得する**

* ワークロードリソースを理解し、実践する
* ConfigMapとSecretを使った構成管理
* ServiceとIngressでネットワーキングを構成する
* PVとPVCでストレージを管理する

**ステップ3: 高度な機能を学ぶ**

* RBACとセキュリティポリシー
* 自動スケーリング（HPA、VPA、Cluster Autoscaler）
* 監視とログ記録（Prometheus、Grafana）
* Service Mesh（Istio、Linkerd）

**ステップ4: 本番運用**

* Amazon EKSなどのマネージドKubernetesを使う
* CI/CDパイプラインと統合する
* 災害復旧とバックアップの戦略
* コスト最適化とリソース管理

### 次のステップ

* **EKSの詳細**: EKS固有の機能（Fargate、VPC CNI、ALB Controller）
* **高度なネットワーキング**: CNIプラグイン（Calico、Cilium）
* **可観測性**: メトリクス、ログ、トレーシング
* **GitOps**: ArgoCD、Flux
* **セキュリティ強化**: Pod Security Standards、Network Policies、OPA/Gatekeeper

Kubernetesは進化を続け、クラウドネイティブなアプリケーション開発と運用の中核となっています。このドキュメントが、Kubernetesを使い始める一助となれば幸いです。

### 追加の学習リソース

* **公式ドキュメント**: [Kubernetes公式ドキュメント](https://kubernetes.io/docs/)では、最も正確で最新の情報を確認できます
* **インタラクティブチュートリアル**: [Kubernetesチュートリアル](https://kubernetes.io/docs/tutorials/)で実践的な演習ができます
* **コミュニティ**: [Kubernetes Slack](https://slack.k8s.io/)、[Reddit r/kubernetes](https://reddit.com/r/kubernetes)
* **認定資格**: CKA（Certified Kubernetes Administrator）、CKAD（Certified Kubernetes Application Developer）
* **韓国のコミュニティ**: Kubernetes Korea User Group、AWS Korea User Group

## クイズ

この章で学んだ内容を確認するには、[Kubernetes入門クイズ](../quizzes/basics/04-kubernetes-introduction-quiz.md)に挑戦してください。

## 参考資料

* [Kubernetes公式ドキュメント](https://kubernetes.io/docs/)
* [Amazon EKSドキュメント](https://docs.aws.amazon.com/eks/)
* [Kubernetes GitHubリポジトリ](https://github.com/kubernetes/kubernetes)
* [CNCF（Cloud Native Computing Foundation）](https://www.cncf.io/)
* [Kubernetes The Hard Way](https://github.com/kelseyhightower/kubernetes-the-hard-way)
* [Kubernetes Patterns](https://www.oreilly.com/library/view/kubernetes-patterns/9781492050278/)

## 検証用参考資料

- https://kubernetes.io/releases/ (2026年12月19日閲覧)
- https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html (2026年12月19日閲覧)
- https://kubernetes.io/releases/version-skew-policy/
- https://kubernetes.io/docs/tasks/tools/install-kubectl-windows/
- https://kubernetes.io/docs/setup/production-environment/container-runtimes/
- https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
- https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/
- https://kubernetes.io/docs/concepts/storage/persistent-volumes/
- https://kubernetes.io/docs/reference/networking/virtual-ips/
- https://kubernetes.io/docs/concepts/services-networking/network-policies/
- https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/
- https://coredns.io/plugins/kubernetes/
- https://github.com/fluent/fluent-bit/releases/tag/v5.1.3
- https://github.com/fluent/fluent-bit/blob/v5.1.3/conf/parsers.conf
- https://docs.aws.amazon.com/app-mesh/latest/userguide/what-is-app-mesh.html
- https://docs.aws.amazon.com/eks/latest/userguide/managed-node-groups.html
- https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions-standard.html
- https://docs.aws.amazon.com/eks/latest/userguide/envelope-encryption.html
- https://docs.aws.amazon.com/eks/latest/userguide/lbc-helm.html
- https://eksctl.io/installation/
- https://minikube.sigs.k8s.io/docs/tutorials/multi_node/
- https://kind.sigs.k8s.io/docs/user/quick-start/
- https://github.com/kubernetes/dashboard/blob/master/README.md
- https://headlamp.dev/docs/latest/installation/in-cluster/
- https://github.com/kubernetes-sigs/headlamp/blob/main/charts/headlamp/values.yaml
