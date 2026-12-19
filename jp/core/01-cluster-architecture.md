# クラスターアーキテクチャ

> **サポート対象バージョン**: Kubernetes 1.35、1.36、1.37
> **最終更新日**: 2026年12月14日

バージョンの見出しは upstream Kubernetes を指しています。このプロジェクトでは、直近3つのマイナーリリース（1.35～1.37）のリリースブランチを維持しています。upstream 1.34はメンテナンスモードにあり、EKSでのAWSサポート終了日とは別に、ライフサイクル終了日の**2026年10月27日**までパッチリリースが引き続き提供されます。

2026年10月12日時点で、EKS標準サポートの対象は1.34～1.37です。EKS 1.37は2026年10月1日に利用可能になりました。バージョンを選択する前に、[Kubernetesのリリース状況](https://kubernetes.io/releases/)と[EKSのライフサイクル](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html)を確認してください。

以下のコンポーネントコマンドは、セルフマネージドクラスターを例示しています。EKSではコントロールプレーンが管理されます。イメージタグとインフラストラクチャIDは例です。互換性があり、メンテナンスされているイメージを選び、使用前にプレースホルダーを置き換えてください。

## ラボ環境のセットアップ

このドキュメントの概念を実践するには、以下のツールと環境が必要です。

### 必要なツール
- APIサーバーとマイナーバージョンの差が1以内のkubectl
- 稼働中のKubernetesクラスター（EKS、minikube、kindなど）

### ローカル開発環境のセットアップ

```bash
# Install minikube (for local development)
curl -LO https://storage.googleapis.com/minikube/releases/latest/minikube-linux-amd64
sudo install minikube-linux-amd64 /usr/local/bin/minikube

# Start cluster
minikube start

# Check cluster status
kubectl cluster-info

# Check control plane components
kubectl get pods -n kube-system
```

## クラスターアーキテクチャの概要

> **主要な概念**: Kubernetesクラスターはコントロールプレーンとワーカーノードで構成され、それぞれが特定の役割を担う複数のコンポーネントから成ります。

Kubernetesクラスターは、コンテナ化されたアプリケーションを実行するノード（仮想マシンまたは物理マシン）の集合です。クラスターは大きく、コントロールプレーンとワーカーノードに分かれています。

### クラスターアーキテクチャ図

![コントロールプレーンのkube-apiserverがetcd、scheduler、controller managerを調整し、ワーカーノードのkubeletおよびkube-proxyと通信するアーキテクチャ図。kubeletはコンテナランタイムを制御し、kube-proxyはServiceのネットワークを構成します。](../.gitbook/assets/en-core-01-cluster-architecture-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-0.html)

**コントロールプレーンのコンポーネント**:
- **kube-apiserver**: Kubernetes APIを公開するフロントエンド
- **etcd**: Kubernetes APIの状態を保存するキー・バリューストア
- **kube-scheduler**: 新しく作成されたPodを実行するノードを選択する
- **kube-controller-manager**: クラスターの状態を管理するcontrollerを実行する
- **cloud-controller-manager**: クラウドプロバイダーのAPIと連携する

**ワーカーノードのコンポーネント**:
- **kubelet**: 各ノード上で動作し、コンテナの実行を管理するエージェント
- **kube-proxy**: ネットワークルールを維持し、接続を転送する
- **コンテナランタイム**: コンテナを実行する（containerd、CRI-Oなど）

## コントロールプレーンのコンポーネント

コントロールプレーンはKubernetesクラスターの「頭脳」として機能し、クラスター全体の状態を管理・制御します。通常、コントロールプレーンのコンポーネントは専用のマシン上で動作し、高可用性を実現するために複数のインスタンスに複製できます。

### コントロールプレーンコンポーネントの詳細

| コンポーネント | 主な機能 | 通信先 | 高可用性の構成 |
|-----------|---------------|----------------------|--------------------------------|
| **kube-apiserver** | - Kubernetes APIを提供<br>- 認証と認可<br>- APIリクエストの処理 | - すべてのコンポーネント<br>- etcd | 複数インスタンスによる水平スケーリング |
| **etcd** | - クラスターのデータを保存<br>- 分散キー・バリューストア<br>- 一貫性を保証 | - kube-apiserver | 複数ノードのクラスター |
| **kube-scheduler** | - Podの配置を決定<br>- ノードのリソースを評価<br>- アフィニティ／アンチアフィニティを適用 | - kube-apiserver | アクティブ／スタンバイ構成 |
| **kube-controller-manager** | - Node controller<br>- Replication controller<br>- Endpoint controller<br>- Service account controller | - kube-apiserver | アクティブ／スタンバイ構成 |
| **cloud-controller-manager** | - クラウドプロバイダーとの統合<br>- ノードのライフサイクル<br>- ルーティングとロードバランシング | - kube-apiserver<br>- クラウドAPI | アクティブ／スタンバイ構成 |

### コントロールプレーンの通信フロー

1. ユーザーまたはcontrollerがkube-apiserverにリクエストを送信する
2. kube-apiserverが認証、認可、アドミッションを実行する
3. kube-apiserverがetcdからデータを読み取る、またはetcdにデータを書き込む
4. controllerとschedulerはkube-apiserverを通じてクラスターの状態を監視する
5. kubeletがノードの状態をkube-apiserverに報告する

### kube-apiserver

kube-apiserverはKubernetes APIを公開するコントロールプレーンのフロントエンドです。内部および外部からのすべてのリクエストは、このAPIサーバーを介して処理されます。

**主な機能**:
- REST APIを提供する
- 認証と認可
- リクエストの検証と処理
- etcdとの通信
- 水平スケーリングが可能（複数インスタンスにスケール可能）

**主なフラグと設定オプション**:
```bash
# Basic configuration example
kube-apiserver \
  --advertise-address=192.168.1.10 \
  --allow-privileged=true \
  --authorization-mode=Node,RBAC \
  --client-ca-file=/etc/kubernetes/pki/ca.crt \
  --enable-admission-plugins=NodeRestriction \
  --enable-bootstrap-token-auth=true \
  --etcd-servers=https://127.0.0.1:2379 \
  --etcd-cafile=/etc/kubernetes/pki/etcd/ca.crt \
  --etcd-certfile=/etc/kubernetes/pki/apiserver-etcd-client.crt \
  --etcd-keyfile=/etc/kubernetes/pki/apiserver-etcd-client.key \
  --kubelet-client-certificate=/etc/kubernetes/pki/apiserver-kubelet-client.crt \
  --kubelet-client-key=/etc/kubernetes/pki/apiserver-kubelet-client.key \
  --service-account-key-file=/etc/kubernetes/pki/sa.pub \
  --service-account-signing-key-file=/etc/kubernetes/pki/sa.key \
  --service-account-issuer=https://kubernetes.default.svc.cluster.local \
  --service-cluster-ip-range=10.96.0.0/12 \
  --tls-cert-file=/etc/kubernetes/pki/apiserver.crt \
  --tls-private-key-file=/etc/kubernetes/pki/apiserver.key
```

**APIサーバーのセキュリティ**:
- TLS証明書による安全な通信
- さまざまな認証方式をサポート（X.509証明書、ServiceAccountトークン、OIDC、webhookなど）
- RBAC（Role-Based Access Control）による権限管理
- admission controllerによるリクエストの検証と変更

### etcd

etcdは、Kubernetes APIの状態を保存する、一貫性と高可用性を備えたキー・バリューストアです。Kubernetesにおける「信頼できる情報源」として機能します。

**主な特徴**:
- 分散システム
- 強い一貫性（Raftコンセンサスアルゴリズムを使用）
- 高可用性（複数ノードで構成可能）
- 安全なデータ保存
- 変更を監視するWatch機能

**etcdクラスターの設定**:
```bash
# etcd cluster configuration example (3 nodes)
etcd \
  --name etcd-1 \
  --initial-advertise-peer-urls https://192.168.1.11:2380 \
  --listen-peer-urls https://192.168.1.11:2380 \
  --listen-client-urls https://192.168.1.11:2379,https://127.0.0.1:2379 \
  --advertise-client-urls https://192.168.1.11:2379 \
  --initial-cluster-token etcd-cluster \
  --initial-cluster etcd-1=https://192.168.1.11:2380,etcd-2=https://192.168.1.12:2380,etcd-3=https://192.168.1.13:2380 \
  --initial-cluster-state new \
  --data-dir=/var/lib/etcd \
  --cert-file=/etc/kubernetes/pki/etcd/server.crt \
  --key-file=/etc/kubernetes/pki/etcd/server.key \
  --trusted-ca-file=/etc/kubernetes/pki/etcd/ca.crt \
  --client-cert-auth=true \
  --peer-cert-file=/etc/kubernetes/pki/etcd/peer.crt \
  --peer-key-file=/etc/kubernetes/pki/etcd/peer.key \
  --peer-trusted-ca-file=/etc/kubernetes/pki/etcd/ca.crt \
  --peer-client-cert-auth=true
```

**etcdのバックアップと復旧**:
```bash
# etcd backup
ETCDCTL_API=3 etcdctl snapshot save snapshot.db \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/etc/kubernetes/pki/etcd/ca.crt \
  --cert=/etc/kubernetes/pki/etcd/server.crt \
  --key=/etc/kubernetes/pki/etcd/server.key

# etcd recovery
etcdutl snapshot restore snapshot.db \
  --bump-revision=1000000000 --mark-compacted \
  --data-dir=/var/lib/etcd-restore \
  --name=etcd-1 \
  --initial-cluster=etcd-1=https://192.168.1.11:2380 \
  --initial-cluster-token=etcd-cluster \
  --initial-advertise-peer-urls=https://192.168.1.11:2380
```

**etcdのパフォーマンス最適化**:
- ディスクI/Oの最適化（SSDを推奨）
- 適切なメモリ割り当て
- 定期的なログ圧縮とデフラグ
- クラスターの規模に応じた適切なetcdノード数（通常は3または5）

#### 2026年7月の更新: etcd v3.7.0リリース

2026年7月8日、SIG etcdがetcd v3.7.0をリリースしました。主な変更点は次のとおりです。

- **RangeStream**: 大規模な範囲検索の結果をレスポンス全体をメモリにバッファーする代わりに、チャンク単位でストリーミングします（長らく要望されていた機能）。
- **パフォーマンスの改善**: キーのみを返す範囲検索リクエストを最適化し、リースをより高速かつ安定させました。
- 旧式のv2storeの名残をすべて削除し、大規模なprotobufの刷新を完了しました。
- 更新された主要な依存関係であるbbolt v1.5.0とraft v3.7.0を同梱しています。

詳細については、[公式発表](https://kubernetes.io/blog/2026/07/08/announcing-etcd-3.7/)と[etcd v3.7の変更履歴](https://github.com/etcd-io/etcd/blob/main/CHANGELOG/CHANGELOG-3.7.md)を参照してください。

#### 2026年11月の更新: Amazon EKS Provisioned Control Planeでetcdが24 GBに

マネージドサービスでは、etcdの容量はサービスの提供プランにも左右されます。2026年11月11日、AWSはAmazon EKS Provisioned Control Planeの4XLおよび8XLプランで、etcdデータベースの容量を16 GBから**24 GB**に拡張したと発表しました。etcdデータベースがいっぱいになると、クラスター内のオブジェクトの追加や変更ができなくなります。そのため、容量の拡大は、大規模なAI/MLのトレーニングや推論、バッチ処理、CI/CDパイプラインなど、多数のオブジェクトを作成・更新するワークロードに余裕をもたらします。容量拡大は、EKS 1.34以降で4XLまたは8XLプランを選択した場合に適用されます。該当するプランの既存クラスターにも追加操作なしで自動的に適用され、Provisioned Control Planeが提供されているすべてのAWS商用リージョンで利用できます。詳細については[発表](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-eks-provisioned-control-plane-larger-etcd-database/)を参照してください。

### kube-scheduler

kube-schedulerは、新しく作成されたPodを実行するノードを選択するコントロールプレーンのコンポーネントです。

**スケジューリングのプロセス**:
1. **フィルタリング**: Podを実行できるノードを特定する
   - リソース要件（CPU、メモリ）
   - ノードセレクター、ノードアフィニティ
   - taintとtoleration
   - ボリュームの制約

2. **スコアリング**: 適合するノードにスコアを付ける
   - リソース使用率
   - Pod間のアフィニティ／アンチアフィニティ
   - データの局所性
   - ノード間の負荷分散

3. **バインディング**: 最適なノードにPodを割り当てる

**schedulerの設定**:
```bash
# Basic configuration example
kube-scheduler \
  --kubeconfig=/etc/kubernetes/scheduler.conf \
  --leader-elect=true \
  --v=2
```

**schedulerのプロファイルとプラグイン**:
- デフォルトのschedulerプロファイル
- カスタムschedulerプロファイル
- schedulerの拡張ポイント（filter、score、bindなど）
- 複数のschedulerのサポート

**スケジューリングポリシー**:
```yaml
# Scheduling policy example
apiVersion: kubescheduler.config.k8s.io/v1
kind: KubeSchedulerConfiguration
profiles:
- schedulerName: default-scheduler
  pluginConfig:
  - name: NodeResourcesFit
    args:
      scoringStrategy:
        type: MostAllocated
        resources:
        - name: cpu
          weight: 1
        - name: memory
          weight: 1
```

### kube-controller-manager

kube-controller-managerは、複数のcontrollerプロセスを実行するコントロールプレーンのコンポーネントです。各controllerがクラスターの特定の側面を管理します。

**主なcontroller**:
- **Node Controller**: ノードの状態を監視し、対応する
- **Replication Controller**: Podのレプリカ数を維持する
- **EndpointSlice Controller**: EndpointSlice内のServiceバックエンドを追跡する
- **Service Account & Token Controllers**: デフォルトのServiceAccountを作成し、明示的に要求された旧式のtoken Secretを維持する。現在のPodでは有効期間の短いTokenRequestトークンを使用する
- **Job Controller**: 一度限りのタスクを管理する
- **CronJob Controller**: スケジュールされたタスクを管理する
- **DaemonSet Controller**: すべてのノードで特定のPodが実行されるようにする
- **StatefulSet Controller**: ステートフルなアプリケーションを管理する
- **PV Controller**: 永続ボリュームを管理する
- **Namespace Controller**: namespaceのライフサイクルを管理する
- **Garbage Collector**: 孤立したオブジェクトをクリーンアップする

**controller managerの設定**:
```bash
# Basic configuration example
kube-controller-manager \
  --kubeconfig=/etc/kubernetes/controller-manager.conf \
  --leader-elect=true \
  --use-service-account-credentials=true \
  --root-ca-file=/etc/kubernetes/pki/ca.crt \
  --service-account-private-key-file=/etc/kubernetes/pki/sa.key \
  --cluster-signing-cert-file=/etc/kubernetes/pki/ca.crt \
  --cluster-signing-key-file=/etc/kubernetes/pki/ca.key \
  --controllers=*,bootstrapsigner,tokencleaner
```

**controllerの動作**:
1. controllerはAPIサーバーを通じてクラスターの状態を継続的に監視する
2. 現在の状態と望ましい状態との差を検出する
3. 差を調整するための操作を実行する
4. 状態の変化をAPIサーバーに報告する

### cloud-controller-manager

cloud-controller-managerは、クラウド固有の制御ロジックを含むコントロールプレーンのコンポーネントです。これにより、KubernetesのコアとクラウドプロバイダーのAPIを分離できます。

**主なcontroller**:
- **Node Controller**: クラウドプロバイダーのAPIを通じてノードの状態を確認する
- **Route Controller**: クラウド環境のルートを構成する
- **Service Controller**: クラウドロードバランサーを作成、更新、削除する

クラウドストレージのプロビジョニングとアタッチにはCSI controllerを使用します。マウントはkubeletとCSIノードプラグインが処理します。これらはcloud-controller-managerの担当ではありません。

**クラウドプロバイダーの実装**:
- AWS Cloud Controller Manager
- Azure Cloud Controller Manager
- GCP Cloud Controller Manager
- OpenStack Cloud Controller Manager
- vSphere Cloud Controller Manager

**Cloud Controller Managerの設定**:
```bash
# AWS Cloud Controller Manager example
cloud-controller-manager \
  --cloud-provider=aws \
  --cloud-config=/etc/kubernetes/cloud-config \
  --kubeconfig=/etc/kubernetes/cloud-controller-manager.conf \
  --leader-elect=true
```

**Cloud Controller Managerの利点**:
- クラウドプロバイダー固有のコードをKubernetesのコアから分離する
- クラウドプロバイダーが独自の機能を個別に開発できる
- Kubernetesのコアを変更せずにクラウド機能を追加できる

## ノードのコンポーネント

ノードはKubernetesクラスター内のワーカーマシンであり、コンテナ化されたアプリケーションを実行します。各ノードはコントロールプレーンによって管理され、複数のコンポーネントで構成されます。

### kubelet

kubeletは各ノード上で動作し、Pod内のコンテナを管理するエージェントです。kubeletはさまざまな方法でPodSpecを受け取り、その仕様に従ってコンテナが正常に実行されるようにします。

**主な機能**:
- PodSpecに従ってコンテナを実行する
- コンテナの状態を監視して報告する
- コンテナのライフサイクルを管理する
- ボリュームのマウントを管理する
- ノードの状態を報告する
- コンテナのヘルスチェックを実行する

**kubeletの設定**:
```bash
# Basic configuration example
kubelet \
  --kubeconfig=/etc/kubernetes/kubelet.conf \
  --config=/var/lib/kubelet/config.yaml \
  --container-runtime-endpoint=unix:///run/containerd/containerd.sock
```

**kubelet設定ファイルの例**:
```yaml
# /var/lib/kubelet/config.yaml
apiVersion: kubelet.config.k8s.io/v1beta1
kind: KubeletConfiguration
address: 0.0.0.0
authentication:
  anonymous:
    enabled: false
  webhook:
    cacheTTL: 2m0s
    enabled: true
  x509:
    clientCAFile: /etc/kubernetes/pki/ca.crt
authorization:
  mode: Webhook
  webhook:
    cacheAuthorizedTTL: 5m0s
    cacheUnauthorizedTTL: 30s
cgroupDriver: systemd
clusterDomain: cluster.local
cpuManagerPolicy: none
evictionHard:
  memory.available: 100Mi
  nodefs.available: 10%
  nodefs.inodesFree: 5%
failSwapOn: true
healthzBindAddress: 127.0.0.1
healthzPort: 10248
```

**Static Pod**: 以下のmanifestは断片であり、コントロールプレーンの完全なインストール構成ではありません。ホストネットワーク、証明書、マウント、APIサーバーの完全な設定も必要です。
kubeletはAPIサーバーを介さずに、自身が直接管理するStatic Podを実行できます。これは主にコントロールプレーンのコンポーネントを実行するために使われます。

```yaml
# /etc/kubernetes/manifests/kube-apiserver.yaml
apiVersion: v1
kind: Pod
metadata:
  name: kube-apiserver
  namespace: kube-system
spec:
  containers:
  - name: kube-apiserver
    image: registry.k8s.io/kube-apiserver:v1.37.1
    command:
    - kube-apiserver
    - --advertise-address=192.168.1.10
    # ... additional flags
```

### kube-proxy

kube-proxyは各ノード上で動作し、KubernetesのServiceの概念を実装するネットワークプロキシです。ノード上のネットワークルールを維持し、接続を転送します。

**主な機能**:
- ServiceのIPとポートに対するネットワークルールを維持する
- 接続を転送する
- ロードバランシングを実装する
- Serviceディスカバリーをサポートする

**動作モード**:
1. **iptables**: Linuxのデフォルトモード。カーネルのパケット処理ルールを設定する
2. **nftables**: v1.33からStable。カーネルとCNIの互換性を確認する
3. **IPVS**: Linuxの旧式モード。v1.35から非推奨。サポート対象の代替方式に移行する
4. **kernelspace**: Windowsモード

旧式の`userspace`モードは削除されました。一部のネットワーク実装ではkube-proxy全体を置き換えます。

**kube-proxyの設定**:
```bash
# Basic configuration example
kube-proxy \
  --config=/var/lib/kube-proxy/config.conf \
  --hostname-override=node1
```

**kube-proxy設定ファイルの例**:
```yaml
# /var/lib/kube-proxy/config.conf
apiVersion: kubeproxy.config.k8s.io/v1alpha1
kind: KubeProxyConfiguration
bindAddress: 0.0.0.0
clientConnection:
  acceptContentTypes: ""
  burst: 10
  contentType: application/vnd.kubernetes.protobuf
  kubeconfig: /var/lib/kube-proxy/kubeconfig.conf
  qps: 5
clusterCIDR: 10.244.0.0/16
configSyncPeriod: 15m0s
conntrack:
  maxPerCore: 32768
  min: 131072
  tcpCloseWaitTimeout: 1h0m0s
  tcpEstablishedTimeout: 24h0m0s
enableProfiling: false
healthzBindAddress: 0.0.0.0:10256
hostnameOverride: node1
iptables:
  masqueradeAll: false
  masqueradeBit: 14
  minSyncPeriod: 0s
  syncPeriod: 30s
ipvs:
  excludeCIDRs: null
  minSyncPeriod: 0s
  scheduler: ""
  syncPeriod: 30s
mode: "iptables"
```

**IPVSモードとiptablesモードの比較**:

| 特性 | iptablesモード | IPVSモード |
|----------------|---------------|-----------|
| パフォーマンス | Service数が多いとパフォーマンスが低下 | 大規模クラスターでより高いパフォーマンス |
| ロードバランシングアルゴリズム | デフォルトではランダムにバックエンドを選択 | 複数のアルゴリズムをサポート（rr、lc、dh、sh、sed、nq） |
| 実装 | ネットワークパケットフィルタリングチェーン | ハッシュテーブルベース |
| カーネル要件 | デフォルトのカーネルモジュール | IPVSカーネルモジュールが必要 |

### コンテナランタイム

コンテナランタイムは、コンテナを実行するソフトウェアです。KubernetesはContainer Runtime Interface（CRI）を通じて、さまざまなコンテナランタイムをサポートします。

**主なコンテナランタイム**:
1. **containerd**: 軽量なコンテナランタイム（現在、最も広く使用されている）
2. **CRI-O**: Kubernetes専用に設計された軽量ランタイム
3. **Docker Engine**: cri-dockerdなどの外部CRIアダプターが必要です。組み込みのdockershimはv1.24で削除されました。DockerでビルドしたOCIイメージは、containerd／CRI-Oでも引き続き動作します。

**コンテナランタイムのレイヤー構造**:

![KubernetesがContainer Runtime Interfaceを呼び出し、これがcontainerdまたはCRI-Oに処理を委ねるレイヤー構造を示す図。それぞれのランタイムの下層には低レベルランタイム（runcまたはcrun）があります。](../.gitbook/assets/en-core-01-cluster-architecture-1.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-1.html)

**containerd 1.xの設定例**（2.xでは異なるプラグインIDが使われます。インストール済みのリリースに合わせてデフォルト設定を生成してください）:
```toml
# /etc/containerd/config.toml
version = 2

[plugins]
  [plugins."io.containerd.grpc.v1.cri"]
    sandbox_image = "registry.k8s.io/pause:3.10"
    [plugins."io.containerd.grpc.v1.cri".containerd]
      default_runtime_name = "runc"
      [plugins."io.containerd.grpc.v1.cri".containerd.runtimes]
        [plugins."io.containerd.grpc.v1.cri".containerd.runtimes.runc]
          runtime_type = "io.containerd.runc.v2"
          [plugins."io.containerd.grpc.v1.cri".containerd.runtimes.runc.options]
            SystemdCgroup = true
```

**CRI-Oの設定例**:
```toml
# /etc/crio/crio.conf
[crio]
root = "/var/lib/containers/storage"
runroot = "/var/run/containers/storage"
storage_driver = "overlay"
storage_option = ["overlay.mountopt=nodev"]

[crio.runtime]
default_runtime = "runc"
conmon = "/usr/bin/conmon"
conmon_cgroup = "pod"
cgroup_manager = "systemd"

[crio.image]
pause_image = "registry.k8s.io/pause:3.10"
```

### アドオンコンポーネント

アドオンはKubernetesクラスターの機能を拡張する追加コンポーネントです。主なアドオンは次のとおりです。

1. **CNIネットワークプラグイン**: Podネットワークを実装する
   - Calico、Cilium、Flannelなど

2. **DNS**: クラスター内でDNSサービスを提供する
   - CoreDNS（デフォルト）

3. **Dashboard**: WebベースのUIを提供する
   - Headlamp（Kubernetes Dashboardはアーカイブ済み）

4. **Ingress Controller**: HTTP/HTTPSルーティングを管理する
   - Traefik、HAProxyなど

5. **Metrics Server**: リソース使用率のメトリクスを収集する
   - Metrics Server

6. **ロギングと監視**: ログ収集と監視
   - Prometheus、Grafana、Elasticsearch、Fluentd、Kibanaなど

**CoreDNSの設定例**:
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
        health {
            lameduck 5s
        }
        ready
        kubernetes cluster.local in-addr.arpa ip6.arpa {
            pods insecure
            fallthrough in-addr.arpa ip6.arpa
            ttl 30
        }
        prometheus :9153
        forward . /etc/resolv.conf {
            max_concurrent 1000
        }
        cache 30
        loop
        reload
        loadbalance
    }
```

**Calico CNIの設定例**:
```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: calico-config
  namespace: kube-system
data:
  calico_backend: "bird"
  cni_network_config: |-
    {
      "name": "k8s-pod-network",
      "cniVersion": "0.3.1",
      "plugins": [
        {
          "type": "calico",
          "log_level": "info",
          "datastore_type": "kubernetes",
          "nodename": "__KUBERNETES_NODE_NAME__",
          "mtu": __CNI_MTU__,
          "ipam": {
            "type": "calico-ipam"
          },
          "policy": {
            "type": "k8s"
          },
          "kubernetes": {
            "kubeconfig": "__KUBECONFIG_FILEPATH__"
          }
        },
        {
          "type": "portmap",
          "snat": true,
          "capabilities": {"portMappings": true}
        }
      ]
    }
```

## クラスターの通信経路

Kubernetesクラスター内では、さまざまなコンポーネント間で通信が行われます。クラスターの設計、セキュリティ、トラブルシューティングには、これらの通信経路を理解することが重要です。

### コントロールプレーン内部の通信

![scheduler、controller manager、cloud controller managerがそれぞれkube-apiserverを呼び出し、kube-apiserverがetcdとの間でgRPCを使用してクラスターの状態を読み書きする構成を示すアーキテクチャ図。](../.gitbook/assets/en-core-01-cluster-architecture-2.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-2.html)

コントロールプレーンのコンポーネント間の通信は次のとおりです。

1. **kube-apiserverとetcd**: kube-apiserverはクラスターの状態を保存および取得するためにetcdと通信します。
   - プロトコル: gRPC
   - ポート: 2379/TCP
   - セキュリティ: TLS証明書ベースの認証

2. **kube-schedulerとkube-apiserver**: kube-schedulerはPodのスケジューリングのためにkube-apiserverと通信します。
   - プロトコル: HTTPS
   - ポート: 6443/TCP（kube-apiserver）
   - セキュリティ: TLS証明書ベースの認証

3. **kube-controller-managerとkube-apiserver**: controllerはクラスターの状態を監視・変更するためにkube-apiserverと通信します。
   - プロトコル: HTTPS
   - ポート: 6443/TCP（kube-apiserver）
   - セキュリティ: TLS証明書ベースの認証

4. **cloud-controller-managerとkube-apiserver**: cloud controllerはクラスターの状態を監視し、クラウドリソースを管理するためにkube-apiserverと通信します。
   - プロトコル: HTTPS
   - ポート: 6443/TCP（kube-apiserver）
   - セキュリティ: TLS証明書ベースの認証

### コントロールプレーンとノード間の通信

![kubeletとkube-proxyがAPIサーバーを監視する一方、APIサーバーはログ、exec、ポートフォワーディングのために別途kubeletを呼び出すことを示す図。](../.gitbook/assets/en-core-01-cluster-architecture-3.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-3.html)

コントロールプレーンとノード間の通信は次のとおりです。

1. **kube-apiserver → kubelet**: APIサーバーはログ、exec/attach、ポートフォワーディングのためにkubelet APIを呼び出します。
   - プロトコル: HTTPS
   - ポート: 10250/TCP（kubelet）
   - セキュリティ: TLS証明書ベースの認証

2. **kubeletとkube-apiserver**: kubeletは割り当てられたPodSpecの監視、ノードの登録、ノード／Podの状態とイベントの報告のためにkube-apiserverと通信します。
   - プロトコル: HTTPS
   - ポート: 6443/TCP（kube-apiserver）
   - セキュリティ: TLS証明書ベースの認証

3. **kube-proxyとkube-apiserver**: kube-proxyはServiceの情報を取得するためにkube-apiserverと通信します。
   - プロトコル: HTTPS
   - ポート: 6443/TCP（kube-apiserver）
   - セキュリティ: TLS証明書ベースの認証

### ノード間通信

![CNIネットワークを通じて、NATなしで2つのノード上のPodが直接相互に通信する構成を示すアーキテクチャ図。Node A上のPodからNode B上のPodへのノード間通信が強調されています。](../.gitbook/assets/en-core-01-cluster-architecture-4.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-4.html)

ノード間の通信は次のとおりです。

1. **Pod間通信**: PodはCNIプラグインが提供するネットワークを通じて相互に通信します。
   - プロトコル: アプリケーションによって異なる（TCP、UDPなど）
   - ポート: アプリケーションによって異なる
   - セキュリティ: NetworkPolicyで制御可能

2. **ノードをまたぐPod間通信**: 異なるノード上のPod間の通信はCNIプラグインが処理します。
   - プロトコル: アプリケーションによって異なる（TCP、UDPなど）
   - ポート: アプリケーションによって異なる
   - セキュリティ: NetworkPolicyで制御可能

### 外部との通信

![外部クライアントがクラスター管理のためにkube-apiserverへ直接接続し、アプリケーションの通信にはServiceまたはIngressを経由してPodへ到達する構成を示すアーキテクチャ図。](../.gitbook/assets/en-core-01-cluster-architecture-5.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-5.html)

外部との通信は次のとおりです。

1. **クライアントとkube-apiserver**: ユーザーと外部システムはkube-apiserverを通じてクラスターとやり取りします。
   - プロトコル: HTTPS
   - ポート: 6443/TCP（kube-apiserver）
   - セキュリティ: TLS証明書、トークン、ユーザー認証など

2. **外部トラフィックとService**: 外部トラフィックはNodePort、LoadBalancer Service、またはIngressを通じてクラスター内のアプリケーションにアクセスします。
   - プロトコル: HTTP、HTTPS、TCP、UDPなど
   - ポート: Serviceの設定によって異なる
   - セキュリティ: Ingress ControllerとServiceの設定によって異なる

### 通信のセキュリティ

Kubernetesクラスター内の通信は、次の方法で保護されます。

1. **TLS証明書**: コントロールプレーンのコンポーネント間のすべての通信はTLS証明書で暗号化されます。
2. **認証と認可**: APIサーバーへのすべてのリクエストは認証と認可のプロセスを経由します。
3. **NetworkPolicy**: Pod間の通信をNetworkPolicyで制限できます。
4. **暗号化されたSecret**: etcdに保存されるSecretを暗号化できます。

**APIデータの保存時暗号化の例**（APIサーバーを`--encryption-provider-config`で設定し、既存のSecretを書き換えて暗号化します）:
```yaml
apiVersion: apiserver.config.k8s.io/v1
kind: EncryptionConfiguration
resources:
  - resources:
    - secrets
    providers:
    - aescbc:
        keys:
        - name: key1
          secret: <base64-encoded-key>
    - identity: {}
```

### 高可用性クラスターの構成

高可用性（HA）Kubernetesクラスターは、単一障害点をなくし、サービスを中断せずに運用を継続できるよう設計されています。

### コントロールプレーンの高可用性

コントロールプレーンの高可用性は、次の方法で実現します。

1. **複数のコントロールプレーンノード**: 通常、冗長性を確保するために3台または5台を配置する
2. **etcdクラスター**: 複数のetcdインスタンス（通常は3台または5台）で構成されるクラスターを配置する
3. **ロードバランサー**: APIサーバーの前にロードバランサーを配置してトラフィックを分散する

**高可用性コントロールプレーンのアーキテクチャ**:

![ロードバランサーがトラフィックを複製された3つのコントロールプレーンノードに分散し、各ノードでkube-apiserver、etcd、kube-scheduler、kube-controller-managerを実行する構成を示すアーキテクチャ図。](../.gitbook/assets/en-core-01-cluster-architecture-6.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-6.html)

**etcdクラスターの構成**:

![3つのetcdノードがフルメッシュで接続され、leaderがRaftコンセンサスを通じて両方のfollowerに書き込みを複製し、follower同士がleader選出の投票を交換する構成を示すアーキテクチャ図。](../.gitbook/assets/en-core-01-cluster-architecture-7.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-7.html)

### ワーカーノードの高可用性

ワーカーノードの高可用性は、次の方法で実現します。

1. **複数のワーカーノード**: 複数のワーカーノードにワークロードを分散する
2. **ノードの自動復旧**: クラウドプロバイダーの自動復旧機能を利用する
3. **自動スケーリング**: cluster autoscalerでノードを自動的にスケーリングする
4. **複数のアベイラビリティーゾーン**: 複数のアベイラビリティーゾーンにノードを配置する

**ワーカーノードの分散配置**:

![障害を分離するため、3つのアベイラビリティーゾーンに各2台ずつワーカーノードを分散配置したアーキテクチャ図。](../.gitbook/assets/en-core-01-cluster-architecture-8.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-8.html)

### アプリケーションの高可用性

アプリケーションの高可用性は、次の方法で実現します。

1. **ReplicaSet／Deployment**: 複数のPodレプリカを実行する
2. **Podの分散ルール**: Podのアンチアフィニティによって、複数のノードにPodを分散する
3. **PodDisruptionBudget**: 計画的な中断中も最低限の可用性を確保する
4. **Serviceとロードバランシング**: 複数のPodにトラフィックを分散する

**Podアンチアフィニティの例**:
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-server
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web-server
  template:
    metadata:
      labels:
        app: web-server
    spec:
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
          - labelSelector:
              matchExpressions:
              - key: app
                operator: In
                values:
                - web-server
            topologyKey: "kubernetes.io/hostname"
      containers:
      - name: web-server
        image: nginx:1.30.6
```

**PodDisruptionBudgetの例**:
```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-server-pdb
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: web-server
```

### 災害復旧戦略

Kubernetesクラスターの災害復旧戦略は、次の方法で実現します。

1. **etcdのバックアップと復旧**: etcdデータの定期的なバックアップと復旧手順を確立する
2. **マルチリージョン配置**: 複数のリージョンにクラスターを配置する
3. **クラスター連合**: 連合環境で複数のクラスターを管理する
4. **継続的なバックアップ**: アプリケーションデータを継続的にバックアップする

**etcdバックアップスクリプトの例**:
```bash
#!/bin/bash
ETCDCTL_API=3 etcdctl snapshot save /backup/etcd-snapshot-$(date +%Y%m%d-%H%M%S).db \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/etc/kubernetes/pki/etcd/ca.crt \
  --cert=/etc/kubernetes/pki/etcd/server.crt \
  --key=/etc/kubernetes/pki/etcd/server.key
```

**etcdの復旧手順（セルフマネージドクラスター）**:

1. `etcdutl snapshot status`でスナップショットを検証します。上記の例のように、互換性のある`etcdutl`を使って新しいデータディレクトリに復元します。
2. データディレクトリを切り替える前に、クラスターのrunbookに従ってすべてのAPIサーバーインスタンスと、対象となるetcdプロセスを停止します。kubeletを停止するだけでは、既存のStatic Podコンテナは停止しません。
3. 複数メンバーの復旧では、各メンバーに同じスナップショットを復元し、一意の名前とpeer URLを指定するとともに、`--initial-cluster`には同じ完全なメンバー構成を指定します。上記の単一メンバーの例は、HA復旧の手順ではありません。
4. Kubernetesのwatch cacheに対しては`--bump-revision`と`--mark-compacted`を使用します。スナップショット以降のrevisionを超える値をbumpに選んでください（例に示した値は一例です）。
5. etcdのStatic PodのhostPathを復元先のディレクトリに更新し、etcdを再起動してquorumと健全性を確認した後、APIサーバーとcontrollerを再起動します。検証が完了するまで、元のデータとバックアップを保持してください。

[etcdの復旧ガイド](https://etcd.io/docs/v3.6/op-guide/recovery/)に従ってください。EKSユーザーがマネージドコントロールプレーンのetcdを直接操作したり、復元したりすることはありません。

## クラスターネットワーク

Kubernetesネットワークによって、Pod、Service、外部との通信が可能になります。Kubernetesのネットワークモデルでは、各Podが一意のIPアドレスを持ち、NATなしでほかのすべてのPodと通信できることを前提としています。

### ネットワークモデル

Kubernetesネットワークモデルには、次の要件があります。

1. **Pod間通信**: すべてのPodがNATなしでほかのすべてのPodと通信できること
2. **ノードからPodへの通信**: ノードのエージェントが、そのノード上のPodと通信できること
3. **Podから外部への通信**: 外部接続は、ルーティング、必要に応じたNAT、セキュリティ／egressポリシーに依存します。すべてのPodがインターネットに接続できることは要件ではありません

### CNI（Container Network Interface）

CNIはKubernetesでネットワークを実装するための標準インターフェイスです。さまざまなCNIプラグインがあり、それぞれ機能やパフォーマンス特性が異なります。

**主なCNIプラグイン**:

1. **Calico**: BGPベースのネットワーク。NetworkPolicyをサポートする
   - 特徴: 高いパフォーマンス、NetworkPolicy、暗号化、eBPFのサポート
   - 用途: 大規模クラスター、セキュリティを重視する環境

2. **Cilium**: eBPFベースのネットワークとセキュリティ
   - 特徴: L3～L7のセキュリティポリシー、高いパフォーマンス、可観測性
   - 用途: マイクロサービス、セキュリティを重視する環境

3. **Flannel**: シンプルなオーバーレイネットワーク
   - 特徴: 簡単なセットアップ、軽量
   - 用途: 小規模クラスター、開発環境

4. **Weave Net（旧製品）**: プロジェクトは2024年6月にアーカイブされました。新規デプロイでは、メンテナンスされている代替製品を検討してください。

**CNI設定の例（Calico）**:
```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: calico-config
  namespace: kube-system
data:
  calico_backend: "bird"
  cni_network_config: |-
    {
      "name": "k8s-pod-network",
      "cniVersion": "0.3.1",
      "plugins": [
        {
          "type": "calico",
          "log_level": "info",
          "datastore_type": "kubernetes",
          "nodename": "__KUBERNETES_NODE_NAME__",
          "mtu": __CNI_MTU__,
          "ipam": {
            "type": "calico-ipam"
          },
          "policy": {
            "type": "k8s"
          },
          "kubernetes": {
            "kubeconfig": "__KUBECONFIG_FILEPATH__"
          }
        },
        {
          "type": "portmap",
          "snat": true,
          "capabilities": {"portMappings": true}
        }
      ]
    }
```

### Serviceネットワーク

Kubernetes Serviceは、一連のPodに対して安定したエンドポイントを提供します。ServiceにはClusterIP、NodePort、LoadBalancer、ExternalNameなどの種類があります。

**Serviceネットワークのコンポーネント**:

1. **ClusterIP**: クラスター内からのみアクセスできる仮想IP
2. **kube-proxy**: ServiceのIP宛てのトラフィックをPodにルーティングする
3. **CoreDNS**: ServiceディスカバリーのためのDNSサービス

**Serviceネットワークのフロー**:
```
Client -> kernel rules programmed by kube-proxy (ClusterIP DNAT) -> Pod
```

**Serviceの例**:
```yaml
apiVersion: v1
kind: Service
metadata:
  name: my-service
spec:
  selector:
    app: my-app
  ports:
  - port: 80
    targetPort: 8080
  type: ClusterIP
```

### Ingressネットワーク

Ingressは、クラスター外部からクラスター内部のServiceへのHTTPおよびHTTPSルーティングを管理します。Ingress ControllerがIngressリソースを実装します。

**主なIngress Controller**:
1. **メンテナンスされているIngress／Gateway Controller**: ControllerのライフサイクルとGateway APIのサポート状況を確認する
2. **AWS Load Balancer Controller**: Ingress用のALBをプロビジョニングする
3. **Traefik**: クラウドネイティブなエッジルーター
4. **HAProxy Ingress**: HAProxyベースのIngress Controller

**Ingressネットワークのフロー**:
```
Client -> Ingress Controller -> Service -> Pod
```

コミュニティ版ingress-nginxは2026年3月に廃止されました。[廃止のお知らせ](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/)を参照してください。この例では、`traefik`という名前のIngressClassを持つTraefik Controllerがインストール済みである必要があります。`/app`は変更せずに転送されます。

**Ingressの例**:
```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: my-ingress
spec:
  ingressClassName: traefik
  rules:
  - host: example.com
    http:
      paths:
      - path: /app
        pathType: Prefix
        backend:
          service:
            name: my-service
            port:
              number: 80
```

### NetworkPolicy

NetworkPolicyを使うと、Pod間の通信を制御できます。デフォルトではすべてのPodが相互に通信できますが、NetworkPolicyで制限できます。

**NetworkPolicyの例**:
```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: db-network-policy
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
          role: frontend
    ports:
    - protocol: TCP
      port: 3306
  egress:
  - to:
    - podSelector:
        matchLabels:
          role: monitoring
    ports:
    - protocol: TCP
      port: 9090
```

### ネットワークのトラブルシューティング

Kubernetesネットワークの問題をトラブルシューティングする際によく使われるツールとコマンド:

1. **ping、traceroute**: 基本的なネットワーク接続テスト
2. **tcpdump**: ネットワークパケットのキャプチャと分析
3. **netstat、ss**: ネットワーク接続状態の確認
4. **nslookup、dig**: DNS検索のテスト
5. **kubectl exec**: Pod内でネットワークコマンドを実行する

**ネットワークのデバッグ例**:
```bash
# Test network connectivity within a pod
kubectl exec -it <pod-name> -- ping <target-ip>

# Test DNS lookup within a pod
kubectl exec -it <pod-name> -- nslookup <service-name>

# Capture network packets within a pod
kubectl exec -it <pod-name> -- tcpdump -i eth0 -n

# Check service endpoints
kubectl get endpointslices -l kubernetes.io/service-name=<service-name>
```

## クラスターストレージ

Kubernetesストレージは、コンテナ化されたアプリケーションのデータ永続化を提供します。Kubernetesには、アプリケーションがストレージを効率的に利用できるよう、さまざまなストレージオプションと抽象化が用意されています。

### ストレージアーキテクチャ

Kubernetesのストレージアーキテクチャは、次のコンポーネントで構成されています。

1. **ボリューム**: Pod内のコンテナにマウントできるディレクトリ
2. **Persistent Volume（PV）**: クラスター内のストレージリソース
3. **Persistent Volume Claim（PVC）**: ユーザーからのストレージ要求
4. **StorageClass**: ストレージの「クラス」または種類を定義する
5. **CSI（Container Storage Interface）**: ストレージシステムとの標準インターフェイス

**ストレージアーキテクチャのフロー**:

![Podのボリュームマウントが、PVCとPVを経由してCSIドライバーにより実際のストレージバックエンドに解決される様子を示すアーキテクチャ図。](../.gitbook/assets/en-core-01-cluster-architecture-9.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-9.html)

### ボリュームの種類

Kubernetesはさまざまな種類のボリュームをサポートします。

1. **一時ボリューム**:
   - **emptyDir**: 空のディレクトリとして作成され、Podの削除時に削除される
   - **configMap**: ConfigMapをボリュームとしてマウントする
   - **secret**: Secretをボリュームとしてマウントする
   - **downwardAPI**: Podとコンテナの情報をファイルとして公開する

2. **永続ボリューム**:
   - **CSI経由のクラウドブロックストレージ**: AWS EBS、Azure Disk、GCE Persistent Disk。これらの旧式のin-tree実装は削除済み
   - **nfs**: NFSボリューム
   - **csi**: CSIドライバー経由のボリューム

**ボリュームの例**:
```yaml
apiVersion: v1
kind: Pod
metadata:
  name: test-pd
spec:
  containers:
  - name: test-container
    image: nginx
    volumeMounts:
    - mountPath: /test-pd
      name: test-volume
  volumes:
  - name: test-volume
    persistentVolumeClaim:
      claimName: test-pvc
```

### Persistent VolumeとClaim

Persistent Volume（PV）は、管理者によってプロビジョニングされるか、StorageClassを通じて動的にプロビジョニングされる、クラスター内のストレージリソースです。Persistent Volume Claim（PVC）は、ユーザーからのストレージ要求です。

まずEBS CSIドライバーをIAM権限とともにインストールしてください。以下の静的PVでは、ボリュームIDとゾーンを、既存のEBSボリュームとその実際のゾーンに置き換えてください。EBSはFargateにマウントできません。EKS Auto Modeでは代わりに`ebs.csi.eks.amazonaws.com`を使用します。

**Persistent Volumeの例**:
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
  storageClassName: standard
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
          values: [ap-northeast-2a]
```

**Persistent Volume Claimの例**:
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
  storageClassName: standard
```

### StorageClass

StorageClassは、管理者が提供するストレージの「クラス」を記述します。PVCが要求された際にStorageClassを通じてPVを動的にプロビジョニングできます。

**StorageClassの例**:
```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: standard
provisioner: ebs.csi.aws.com
parameters:
  type: gp3
  csi.storage.k8s.io/fstype: ext4
  encrypted: "true"
reclaimPolicy: Delete
allowVolumeExpansion: true
volumeBindingMode: WaitForFirstConsumer
```

### CSI（Container Storage Interface）

CSIはKubernetesとストレージシステムの間の標準インターフェイスです。CSIを通じて、ストレージプロバイダーはKubernetesのコードを変更せずに独自のストレージドライバーを開発できます。

**CSIアーキテクチャ**:

![KubernetesがContainer Storage Interfaceを呼び出し、CSIベンダードライバーに処理を委ねて、基盤となるストレージシステムをプロビジョニングする構成を示すアーキテクチャ図。](../.gitbook/assets/en-core-01-cluster-architecture-10.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-10.html)

**CSIドライバーのデプロイ例**:
```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: ebs-sc
provisioner: ebs.csi.aws.com
parameters:
  type: gp3
  csi.storage.k8s.io/fstype: ext4
  encrypted: "true"
volumeBindingMode: WaitForFirstConsumer
```

### ストレージのベストプラクティス

Kubernetesストレージを使用する際のベストプラクティス:

1. **適切なストレージタイプを選択する**: ワークロードの特性に合ったストレージタイプを選ぶ
2. **動的プロビジョニングを使用する**: StorageClassによる動的プロビジョニングを活用する
3. **適切なアクセスモードを選択する**: ワークロードの要件に合ったアクセスモードを選ぶ
4. **リソースのrequestsとlimitsを設定する**: 適切なストレージ容量を要求する
5. **バックアップと復旧の戦略を確立する**: 重要なデータのバックアップと復旧戦略を準備する
6. **ストレージを監視する**: ストレージの使用率とパフォーマンスを監視する

## クラスターのスケーラビリティ

Kubernetesクラスターのスケーラビリティとは、増加する負荷や要件にクラスターが対応する能力を指します。スケーラビリティは、水平スケーリング（スケールアウト）と垂直スケーリング（スケールアップ）によって実現できます。

### クラスター規模の上限

upstreamの[大規模クラスター向けガイダンス](https://kubernetes.io/docs/setup/best-practices/cluster-large/)では、テスト済みのサポート範囲として、5,000ノード、合計150,000 Pod、合計300,000コンテナ、ノードあたり110 Podが示されています。これらの基準はすべて同時に適用されますが、普遍的なAPIのハードリミットではありません。Podあたりのコンテナ数に一般的な上限20という制限はありません。Serviceの容量も、アドレス範囲とデータプレーンに依存します。クラウドネットワークの制限やクォータがこれより低い場合もあります。

### 水平スケーリング

水平スケーリングでは、ノードを追加してクラスターの容量を増やします。

**ノードの自動スケーリング**:
Kubernetes Cluster Autoscalerは、ワークロードの要件に基づいてノード数を自動調整します。

```yaml
# AWS Auto Scaling Group tags example
tags:
  k8s.io/cluster-autoscaler/enabled: "true"
  k8s.io/cluster-autoscaler/my-cluster: "owned"
```

**Cluster AutoscalerのDeploymentの断片（v1.36クラスターの例）**: クラスターのマイナーバージョンに合ったパッチ済みリリースを選択してください。ServiceAccount、Kubernetes RBAC、専用のIAMロールを用意してください。この断片は完全なインストール手順ではありません。
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cluster-autoscaler
  namespace: kube-system
spec:
  replicas: 1
  selector:
    matchLabels:
      app: cluster-autoscaler
  template:
    metadata:
      labels:
        app: cluster-autoscaler
    spec:
      containers:
      - name: cluster-autoscaler
        image: registry.k8s.io/autoscaling/cluster-autoscaler:v1.36.1
        command:
        - ./cluster-autoscaler
        - --cloud-provider=aws
        - --nodes=2:10:my-asg-group
        - --scale-down-unneeded-time=10m
```

**Karpenter**:
KarpenterはAWSが開発した新しいノード自動スケーリングツールで、より高速かつ効率的なノードのプロビジョニングを提供します。

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: default
spec:
  template:
    spec:
      requirements:
        - key: karpenter.sh/capacity-type
          operator: In
          values: ["spot", "on-demand"]
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default-class
  limits:
    cpu: 1000
    memory: 1000Gi
---
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: default-class
spec:
  role: KarpenterNodeRole-my-cluster
  amiSelectorTerms:
    - alias: al2023@latest
  subnetSelectorTerms:
    - tags:
        karpenter.sh/discovery: my-cluster
  securityGroupSelectorTerms:
    - tags:
        karpenter.sh/discovery: my-cluster
```

### 垂直スケーリング

ワークロードの垂直スケーリングでは、PodのCPU／メモリrequestsを調整します。VPAは基盤となるノードのサイズを変更しません。追加のノード容量は別途プロビジョニングする必要があります。

**Vertical Pod Autoscaler（VPA）**:
VPAはPodのCPUおよびメモリrequestsを自動調整します。

```yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: my-app-vpa
spec:
  targetRef:
    apiVersion: "apps/v1"
    kind: Deployment
    name: my-app
  updatePolicy:
    updateMode: "Recreate"
  resourcePolicy:
    containerPolicies:
    - containerName: '*'
      minAllowed:
        cpu: 100m
        memory: 50Mi
      maxAllowed:
        cpu: 1
        memory: 500Mi
```

### アプリケーションのスケーリング

アプリケーションレベルのスケーリングは、Podレプリカ数を調整して実現します。

**Horizontal Pod Autoscaler（HPA）**:
HPAはCPU使用率またはカスタムメトリクスに基づいて、Podレプリカ数を自動調整します。

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: my-app-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: my-app
  minReplicas: 2
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 80
```

**KEDA（Kubernetes Event-driven Autoscaling）**:
KEDAはイベント駆動の自動スケーリングを提供し、さまざまなイベントソースに基づいたスケーリングを可能にします。

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: my-app-scaledobject
spec:
  scaleTargetRef:
    name: my-app
  minReplicaCount: 0
  maxReplicaCount: 10
  triggers:
  - type: kafka
    metadata:
      bootstrapServers: kafka.svc:9092
      consumerGroup: my-group
      topic: my-topic
      lagThreshold: "10"
```

### スケーラビリティのベストプラクティス

Kubernetesクラスターのスケーラビリティに関するベストプラクティス:

1. **リソースのrequestsとlimitsを設定する**: すべてのPodに適切なリソースrequestsとlimitsを設定する
2. **ノードプール戦略**: ワークロードの特性に応じて複数のノードプールを構成する
3. **自動スケーリングを設定する**: Cluster Autoscaler、HPA、VPAを適切に設定する
4. **Podを効率的に配置する**: ノードアフィニティ、Podアフィニティ／アンチアフィニティを活用する
5. **クラスターを監視する**: リソース使用率とパフォーマンスを継続的に監視する
6. **負荷テスト**: 定期的な負荷テストでスケーリング戦略を検証する

## クラスターのセキュリティ

Kubernetesクラスターのセキュリティは、複数のレイヤーで実装する必要があります。これには認証、認可、ネットワークポリシー、Podセキュリティなどが含まれます。

### 認証

Kubernetes APIサーバーへのアクセスを認証する方法:

1. **X.509証明書**: TLSクライアント証明書を使用した認証
2. **ServiceAccountトークン**: Pod内からAPIサーバーへアクセスするためのトークン
3. **OpenID Connect（OIDC）**: 外部IDプロバイダーを通じた認証
4. **Webhookトークン認証**: 外部認証サービスを通じた認証
5. **認証プロキシ**: 認証プロキシを通じた認証

**kubeconfigの例**:
```yaml
apiVersion: v1
kind: Config
clusters:
- name: my-cluster
  cluster:
    certificate-authority-data: <CA-DATA>
    server: https://api.my-cluster.example.com
users:
- name: admin
  user:
    client-certificate-data: <CERT-DATA>
    client-key-data: <KEY-DATA>
contexts:
- name: my-context
  context:
    cluster: my-cluster
    user: admin
current-context: my-context
```

### 認可

認証済みユーザーの操作を制御する方法:

1. **RBAC（Role-Based Access Control）**: ロールベースのアクセス制御
2. **ABAC（Attribute-Based Access Control）**: 属性ベースのアクセス制御
3. **Node Authorization**: ノード向けの特別な認可
4. **Webhook Authorization**: 外部サービスを通じた認可

**RBACの例**:
```yaml
# Role definition
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  namespace: default
  name: pod-reader
rules:
- apiGroups: [""]
  resources: ["pods"]
  verbs: ["get", "watch", "list"]
---
# Role binding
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

### ネットワークセキュリティ

クラスター内のネットワークトラフィックを保護する方法:

1. **NetworkPolicy**: Pod間通信を制御する
2. **暗号化通信**: TLSによって通信を暗号化する
3. **サービスメッシュ**: Istio、Linkerdなどを通じた高度なネットワークセキュリティ

**NetworkPolicyの例**:
```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  - Egress
```

### Podセキュリティ

Podレベルのセキュリティ実装:

1. **Pod Security Context**: Podおよびコンテナレベルのセキュリティ設定
2. **Pod Security Standards**: Podのセキュリティ要件を定義する
3. **seccompプロファイル**: システムコールを制限する
4. **AppArmor／SELinux**: 強制アクセス制御

**Pod Security Contextの例**:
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
  containers:
  - name: app
    image: myapp:1.0
    securityContext:
      allowPrivilegeEscalation: false
      capabilities:
        drop:
        - ALL
```

### Secretの管理

機密情報を安全に管理する方法:

1. **Kubernetes Secret**: 基本的なSecretリソースを使用する
2. **etcdの暗号化**: etcdに保存されるSecretを暗号化する
3. **外部Secret管理**: HashiCorp Vault、AWS Secrets Managerなどを利用する

**etcd暗号化の設定例**:
```yaml
apiVersion: apiserver.config.k8s.io/v1
kind: EncryptionConfiguration
resources:
  - resources:
    - secrets
    providers:
    - aescbc:
        keys:
        - name: key1
          secret: <base64-encoded-key>
    - identity: {}
```

### セキュリティのベストプラクティス

Kubernetesクラスターのセキュリティに関するベストプラクティス:

1. **最小権限の原則**: 必要最小限の権限のみを付与する
2. **定期的な更新**: クラスターとコンポーネントを定期的に更新する
3. **ネットワーク分離**: NetworkPolicyでPod間通信を制限する
4. **イメージのセキュリティ**: 信頼できるイメージのみを使用し、脆弱性スキャンを実施する
5. **監査ログ**: クラスターのアクティビティに対する監査ログを有効にする
6. **セキュリティベンチマーク**: CISベンチマークなどのセキュリティ標準に準拠する

## クラスターのアップグレード

Kubernetesクラスターのアップグレードは、新機能、セキュリティパッチ、バグ修正を適用するために必要です。アップグレードは慎重に計画して実施する必要があります。

### 2026年8月の更新: Kubernetes v1.37「Garhwal」リリース

[Kubernetes v1.37「Garhwal」](https://kubernetes.io/blog/2026/08/26/kubernetes-v1-37-release/)は、予定どおり2026年8月26日にリリースされました。このリリースには67件の機能強化が含まれ、16件がStableに昇格、23件がBetaに昇格、27件がAlphaとして追加され、1件が非推奨化／削除の対象となりました。主な変更点は次のとおりです。

- **Pod証明書とClusterTrustBundleがStableに昇格**: ServiceAccountトークンに代わる選択肢として、ワークロード用のX.509証明書を自動発行・ローテーションするPodCertificate機能と、信頼アンカーを配布するClusterTrustBundleリソースが標準機能になりました（[詳細記事](https://kubernetes.io/blog/2026/08/28/kubernetes-v1-37-pod-certificates-and-cluster-trust-bundles/)）。
- **Metrics API（metrics.k8s.io）がGAに**: `kubectl top`とHPAで使用されるリソースメトリクスAPIがStableに昇格しました（[詳細記事](https://kubernetes.io/blog/2026/08/27/kubernetes-v1-37-metrics-api-ga/)）。
- そのほかの**Stable**: 複数のDRA（Dynamic Resource Allocation）機能、watch cacheの耐障害性を高めた初期化など。**Beta**: HPAのスケール・トゥ・ゼロ、manifestベースのアドミッション制御設定など。**Alpha**: Podレベルのcheckpointとrestoreなど。
- **非推奨化**: kube-dnsと`kubectl run --filename/-f`が非推奨になりました。v1.35からすでに非推奨となっているkube-proxyの`ipvs`モードは、v1.40でデフォルト無効化、v1.43で削除される予定になりました（[KEP-5495](https://kep.k8s.io/5495)）。また、Static PodからSecretまたはConfigMapを参照できなくなりました。cgroup v1のサポート削除も引き続き進行しています。

アップグレードの前に、[公式リリースノート](https://github.com/kubernetes/kubernetes/blob/master/CHANGELOG/CHANGELOG-1.37.md)で非推奨化と削除の項目を必ず確認してください。

### 2026年9月の更新: v1.37.1とその他の定期パッチリリース

2026年9月23日、サポート対象のすべてのマイナーバージョンにパッチリリースが公開されました。[v1.37.1](https://github.com/kubernetes/kubernetes/releases/tag/v1.37.1)、v1.36.5、v1.35.9、v1.34.12です。v1.37.1は通常のバグ修正リリースです。ビルドにGo 1.26.8を採用し、`spec.deviceSelector`のないDeviceTaintRuleによってすべてのDRAデバイスがスケジュール不可になっていたバグや、ポートマッピングのないHNSロードバランサーを列挙した際にWindows kube-proxy（winkernel）がpanicを起こして終了する問題などを修正しています。

同週には、v1.37の詳細解説記事[「PersistentVolumeClaimが最後に使用された時刻を追跡する（Beta）」](https://kubernetes.io/blog/2026/09/21/kubernetes-v1-37-pvc-last-used-time/)も公開されました。`PersistentVolumeClaimUnusedSinceTime`の機能ゲートがBetaに昇格し（デフォルトで有効）、PVC保護controllerが各PVCに`Unused`条件を追加するようになりました。これにより、カスタムツールを使わずに、実行中のPodから参照されていない孤立PVCを特定できます。

### 2026年9月の更新: v1.37の機能詳細

2026年9月14日から16日にかけて、Kubernetesブログでv1.37の機能を掘り下げる記事が連載されました。

- **[Memory QoSがBetaに昇格](https://kubernetes.io/blog/2026/09/14/kubernetes-v1-37-memory-qos-graduates-to-beta/)**: `MemoryQoS`機能ゲートがBetaになり、v1.37のkubeletでデフォルト有効になりました。cgroup v2を実行しているLinuxノードでは、メモリーcontrollerを使って、コンテナのメモリーをどのように扱うかについてカーネルへの指針を改善します。デフォルトのkubelet設定では`memory.high`／`memory.min`／`memory.low`の値を書き込まないため、`memoryThrottlingFactor`などのフィールドを明示的に設定するまでは動作に変化はありません。
- **[PodレベルのリソースマネージャーがBetaに昇格](https://kubernetes.io/blog/2026/09/15/kubernetes-v1-37-pod-level-resource-managers-beta/)**（デフォルトでは無効）: kubeletのTopology Manager、CPU Manager、Memory Managerが、NUMAに整合した配置のためにPodレベルのリソース宣言（`.spec.resources`）を直接使用できるようになりました。これにより、主要コンテナには専用コアを割り当てる一方、軽量なサイドカーはPod単位で分離されたプールを共有するハイブリッド割り当てが可能になります。
- **[コンテナストレージの強化](https://kubernetes.io/blog/2026/09/16/kubernetes-v1-37-hardening-container-storage/)**: 新しい`emptyDir`の権限モードとbind mountオプション（`noexec`、`nosuid`、`nodev`）により、書き込み可能なボリュームから任意のバイナリを実行できないようにするなど、回避策を使わずKubernetes内で直接セキュリティポリシーを適用できます。

### 2026年10月の更新: v1.37.2とその他の定期パッチリリース

2026年10月28日、サポート対象のすべてのマイナーバージョンにパッチリリースが公開されました。[v1.37.2](https://github.com/kubernetes/kubernetes/releases/tag/v1.37.2)、v1.36.6、v1.35.10、v1.34.13です。v1.37.2ではビルドにGo 1.26.10を採用し、侵害されたeMudhra中間CA証明書が信頼されなくなりました。また、DRAベースの拡張リソースを使用するPodが、`NoExecute`のデバイスtaint（DeviceTaintRule）によってevictされなかった問題、最近削除されたJobと同じ名前で再作成されたJobが調整されないまま残る可能性があった問題、すでに十分高い`nf_conntrack_max` sysctl値をkube-proxyが引き下げようとしていた1.36のリグレッションなどを修正しています。さらにkube-apiserverが最大16384個のリクエストヘッダー値を受け入れるようになり、およそ500以上のグループを持つ偽装ユーザーまたはプロキシ経由のユーザーがHTTP 431で拒否される問題を防ぎます。v1.34.13は1.34系列の最終パッチであり、1.34は2026年10月27日にライフサイクル終了（EOL）を迎えました。

### 2026年11月の更新: v1.38.0-beta.0公開

[Kubernetes v1.38.0-beta.0](https://github.com/kubernetes/kubernetes/releases/tag/v1.38.0-beta.0)が2026年11月6日に公開されました（Go 1.27.3でビルド）。v1.38サイクルで最初のベータ版です。[v1.38のリリーススケジュール](https://www.kubernetes.dev/resources/release/)によると、コードフリーズは11月中旬に予定され、v1.38.0のGAは2026年12月16日を目標としています。ベータタグはテスト用のプレリリースであり、本番環境向けのバージョンではありません。

### 2026年11月の更新: v1.38の先行紹介

2026年11月23日、Kubernetesブログで[Kubernetes v1.38の先行紹介](https://kubernetes.io/blog/2026/11/23/kubernetes-v1-38-sneak-peek/)が公開されました。v1.38リリースに向けた計画の概要であり、実際のリリースまでに変更される可能性があります。主な内容は次のとおりです。

- **互換性を破る変更 — cgroup driver**: v1.38のkubeletは、CRIを通じてコンテナランタイムから推奨されるcgroup driverを取得する設定がデフォルトになります。再試行してもランタイムからcgroup driverを取得できない場合、エラーで終了します。
- **互換性を破る変更 — Podレベルのリソースとswap**: cgroup v2を使うLinuxノードでは、Podレベルのリソースを使用するPodのswap動作が変わります。Podレベルの設定に基づいてswap制限が適用されるようになります。
- **Stableへの昇格**: Pod全体のCPU、メモリ、hugepagesのrequests／limitsを指定するPodレベルのリソース、kuberc kubectl設定ファイル、DRAの分割可能デバイス。
- **新機能（Alpha）**: アプリケーションとcontrollerがevictionに対処しやすくする、より協調的なEvictionRequest API。PDBを置き換えるものではありません。
- **継続中の変更**: cgroup v1のサポートとwebhookの仮想リソースの削除、kubectl WebSocketのオプトアウト環境変数などの非推奨化／削除。

### 2026年11月の更新: v1.37.3と関連するパッチリリース

2026年11月25日、サポート対象のすべてのマイナーバージョンにパッチリリースが公開されました。[v1.37.3](https://github.com/kubernetes/kubernetes/releases/tag/v1.37.3)、v1.36.7、v1.35.11です。これらは通常のバグ修正パッチリリースです。アップグレードの前に、各系列のCHANGELOGを確認してください。

### 2026年12月の更新: v1.38.0-rc.0公開

v1.38サイクル最初のリリース候補である[Kubernetes v1.38.0-rc.0](https://github.com/kubernetes/kubernetes/releases/tag/v1.38.0-rc.0)が2026年12月4日に公開され、v1.38.0のGAは引き続き2026年12月16日を目標としています。同日、v1.39.0-alpha.0が公開され、v1.39の開発サイクルが始まりました。リリース候補はテスト用のプレリリースであり、本番環境向けのバージョンではありません。

### 2026年12月の更新: v1.37.4と関連するパッチリリース

2026年12月9日、サポート対象のすべてのマイナーバージョンにパッチリリースが公開されました。[v1.37.4](https://github.com/kubernetes/kubernetes/releases/tag/v1.37.4)、v1.36.8、v1.35.12です。v1.37.4では、CVE-2026-78663、CVE-2026-78661、CVE-2026-97045に対応するため、golang.org/x/netとgolang.org/x/textの依存関係がセキュリティ上の理由で更新されました。また、解析済みのclient-go JSONPathテンプレートを複数のgoroutineから安全に評価できるようにする修正、1.34以降に存在していたDRAのバグ（管理者アクセス権のあるResourceClaimが、同じPod内にある管理者アクセス権のない後続claimのデバイスをブロックする問題）、Podのアドミッション前に外部登録ノードをkubeletが調整し、Podが誤って拒否されないようにする修正などのバグ修正も含まれています。

### 2026年12月の更新: v1.38.0-rc.1公開

v1.38系列のリリース候補である[Kubernetes v1.38.0-rc.1](https://github.com/kubernetes/kubernetes/releases/tag/v1.38.0-rc.1)が2026年12月10日に公開されました。[v1.38のリリーススケジュール](https://www.kubernetes.dev/resources/release/)によると、v1.38.0のGAは引き続き2026年12月16日を目標としています。RCタグはテスト用のプレリリースであり、本番環境向けのバージョンではありません。

### アップグレード戦略

Kubernetesクラスターのアップグレード戦略:

1. **Blue/Greenアップグレード**: 新しいバージョンのクラスターを別途作成し、ワークロードを移行する
2. **インプレースアップグレード**: 既存のクラスターを直接アップグレードする
3. **カナリアアップグレード**: 検証のため、まず一部のノードだけをアップグレードする

### アップグレードの順序

Kubernetesクラスターの一般的なアップグレード順序:

1. **コントロールプレーンのアップグレード**: kube-apiserver、kube-controller-manager、kube-scheduler、etcd
2. **DNSとCNIのアップグレード**: CoreDNS、CNIプラグイン、その他の主要なアドオン
3. **ワーカーノードのアップグレード**: ワーカーノードを順番にアップグレードする

**kubeadmのアップグレード手順**:

[バージョン別のkubeadmアップグレードガイド](https://kubernetes.io/docs/tasks/administer-cluster/kubeadm/kubeadm-upgrade/)に従い、対象マイナーバージョンの`pkgs.k8s.io`パッケージリポジトリを設定してください。一度にアップグレードできるのは1マイナーバージョンだけです。

1. etcdをバックアップし、アドオンの互換性を確認します。最初のコントロールプレーンノードで`kubeadm`をアップグレードし、`kubeadm upgrade plan`を実行してから、`kubeadm upgrade apply <target-version>`を実行します。
2. 追加のコントロールプレーンノードでは、`kubeadm`をアップグレードして`kubeadm upgrade node`を実行します。
3. 各ノードでkubeletをアップグレードする前にdrainします。kubelet／kubectlパッケージを選択したパッチバージョンにアップグレードし、systemdを再読み込みしてkubeletを再起動します。Ready状態を確認してからuncordonします。
4. ワーカーノードでは、`kubeadm`をアップグレードして`kubeadm upgrade node`を実行し、その後drain／kubelet／uncordonの手順を行います。kubeletのバージョンがAPIサーバーより新しくならないようにしてください。

### アップグレード時の考慮事項

Kubernetesクラスターをアップグレードする際の考慮事項:

1. **APIの変更**: 新しいバージョンでのAPIの変更を確認する
2. **機能ゲート**: 新しい機能ゲートとデフォルト値の変更を確認する
3. **依存関係**: CNI、CSIなどの依存コンポーネントとの互換性を確認する
4. **ダウンタイム**: アップグレード中に予想されるダウンタイムを計画する
5. **ロールバック計画**: 問題が発生した場合に備えてロールバック計画を確立する

### アップグレードのベストプラクティス

Kubernetesクラスターのアップグレードに関するベストプラクティス:

1. **まずテスト環境で検証する**: 本番環境のアップグレード前にテスト環境で検証する
2. **段階的にアップグレードする**: 一度に1マイナーバージョンずつアップグレードする
3. **バックアップ**: アップグレード前にetcdデータをバックアップする
4. **ドキュメント化**: アップグレード手順と結果を文書化する
5. **監視**: アップグレード中およびアップグレード後にクラスターの状態を監視する
6. **アップグレード時間帯**: トラフィックの少ない時間帯にアップグレードを実施する

## Amazon EKSクラスターアーキテクチャ

Amazon EKS（Elastic Kubernetes Service）は、AWSが提供するマネージドKubernetesサービスです。EKSはKubernetesの基本的な機能をすべて提供しながら、AWSサービスとの統合と管理の利便性を追加しています。

### EKSアーキテクチャの概要

EKSクラスターは、次のコンポーネントで構成されます。

1. **EKSコントロールプレーン**: AWSが管理するKubernetesコントロールプレーン
2. **EKSノード**: ユーザーが管理するワーカーノード（EC2インスタンス）
3. **EKS Managed Node Group**: AWSが管理するノードグループ
4. **EKS Fargate Profile**: サーバーレスのコンテナ実行環境
5. **VPCとサブネット**: クラスターネットワーク用のVPCとサブネット

**EKSアーキテクチャ図**:

![AWS Cloud上のマネージドEKSコントロールプレーン、顧客が運用するワーカーノード、クラスターが依存するAWSサービスおよびVPCネットワークを示すアーキテクチャ図。](../.gitbook/assets/en-core-01-cluster-architecture-11.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-01-cluster-architecture-11.html)

### EKSコントロールプレーン

EKSコントロールプレーンはAWSによって管理され、複数のアベイラビリティーゾーンにわたる高可用性を提供します。

**主な機能**:
1. **マネージドサービス**: AWSがコントロールプレーンのメンテナンスとアップグレードを管理する
2. **高可用性**: 複数のアベイラビリティーゾーンに配置される
3. **自動スケーリング**: 負荷に応じて自動的にスケールする
4. **セキュリティ**: AWSのセキュリティサービスと統合されている

### EKSのノードタイプ

EKSはさまざまなタイプのノードをサポートします。

1. **セルフマネージドノード**: ユーザーがEC2インスタンスを直接管理する
2. **Managed Node Group**: AWSがノードのライフサイクルを管理する
3. **Fargate**: サーバーレスのコンテナ実行環境
4. **EKS Auto Mode**: AWSがコンピューティングと統合インフラストラクチャを管理する
5. **EKS Hybrid Nodes**: 顧客が管理するオンプレミスノード

Bottlerocketはノードのオペレーティングシステムであり、独立したコンピューティング管理方式ではありません。

**Managed Node Groupの例**:
```yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: my-cluster
  region: ap-northeast-2
managedNodeGroups:
  - name: ng-1
    instanceType: m5.large
    desiredCapacity: 3
    minSize: 2
    maxSize: 5
    volumeSize: 80
    privateNetworking: true
    labels:
      role: worker
    tags:
      nodegroup-role: worker
```

### EKSネットワーク

EKSネットワークはAmazon VPCを基盤とし、次のコンポーネントを含みます。

1. **VPC CNIプラグイン**: AWS VPCネットワークとの統合
2. **Security Group**: ノードとPodレベルのネットワークセキュリティ
3. **ロードバランサーとの統合**: ELB、ALB、NLBとの統合
4. **VPC Endpoint**: AWSサービスとのプライベート通信

**VPC CNIアドオンの設定例**（ConfigMapではなく、JSON形式の設定値）:

```json
{
  "enableNetworkPolicy": "true",
  "env": {
    "WARM_IP_TARGET": "5",
    "MINIMUM_IP_TARGET": "10"
  }
}
```

これらの値を、インストール済みのアドオンの設定にマージし、更新する前にSchemaを検証してください。Pod ENIのサポートでは`ENABLE_POD_ENI`環境変数を使用し、互換性のあるノード、IAM権限、SecurityGroupPolicyも必要です。ConfigMapキーだけでは有効になりません。[NetworkPolicyの設定手順](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy-configure.html)を参照してください。

### EKSストレージ

EKSはさまざまなAWSストレージサービスと統合します。

1. **EBS CSI Driver**: Amazon EBSボリュームの管理
2. **EFS CSI Driver**: Amazon EFSファイルシステムの管理
3. **FSx for Lustre CSI Driver**: FSx for Lustreファイルシステムの管理
4. **S3**: オブジェクトストレージ

**EBS CSI Driverの例**:
```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: ebs-sc
provisioner: ebs.csi.aws.com
parameters:
  type: gp3
  encrypted: "true"
volumeBindingMode: WaitForFirstConsumer
```

### EKSセキュリティ

EKSはAWSのセキュリティサービスと統合し、強固なセキュリティを提供します。

1. **IAM統合**: AWS IAMとKubernetes RBACの統合
2. **VPCセキュリティ**: VPC Security GroupとネットワークACL
3. **AWS KMS**: Secret暗号化のためのKMS統合
4. **AWS WAF**: Webアプリケーションファイアウォールとの統合
5. **AWS Shield**: DDoS保護

**IAMロールをServiceAccountに関連付ける例**:
```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: s3-reader
  namespace: default
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::123456789012:role/s3-reader-role
```

### EKSの監視とロギング

EKSはAWSの監視およびロギングサービスと統合します。

1. **CloudWatch Container Insights**: コンテナの監視
2. **CloudWatch Logs**: ログの収集と分析
3. **X-Ray**: 分散トレーシング
4. **PrometheusとGrafana**: オープンソース監視ツールとの統合

**CloudWatch Container Insightsの例**:
```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: amazon-cloudwatch
---
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: cloudwatch-agent
  namespace: amazon-cloudwatch
spec:
  selector:
    matchLabels:
      name: cloudwatch-agent
  template:
    metadata:
      labels:
        name: cloudwatch-agent
    spec:
      containers:
      - name: cloudwatch-agent
        image: amazon/cloudwatch-agent:1.300073.0b1828
        # ... additional configuration
```

### EKSのコスト最適化

EKSクラスターのコストを最適化する方法:

1. **Spot Instance**: コスト効率の高いSpot Instanceを活用する
2. **Fargate**: サーバーレスのコンテナ実行により、アイドル状態のリソースコストを削減する
3. **自動スケーリング**: cluster autoscalerでリソースを最適化する
4. **Gravitonプロセッサ**: ARMベースのGravitonインスタンスを活用する
5. **リソースrequestsの最適化**: 適切なリソースrequestsとlimitsを設定する

**Spot Instanceのノードグループの例**:
```yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: my-cluster
  region: ap-northeast-2
managedNodeGroups:
  - name: spot-ng
    instanceTypes: ["m5.large", "m5a.large", "m5d.large", "m5ad.large"]
    spot: true
    desiredCapacity: 3
    minSize: 2
    maxSize: 10
```

## さらに学ぶ

このドキュメントで取り上げたクラスターアーキテクチャへの理解を深めるには、次のトピックを参照してください。

- [Kubernetes入門](../basics/04-kubernetes-introduction.md) - Kubernetesの基本概念と歴史
- [Podとワークロード](./02-pods-and-workloads.md) - クラスターで実行されるワークロードの管理
- [Serviceとネットワーク](./03-services-networking.md) - クラスター内のネットワーク設定
- [スケジューリング、プリエンプション、eviction](./08-scheduling-preemption-eviction.md) - Podがノードに配置される仕組み
- [クラスター管理](./09-cluster-administration.md) - クラスターの運用と管理
- [EKS入門](../eks/01-eks-introduction.md) - Amazon EKSサービスの概要
- [EKSクラスターの作成](../eks/02-eks-cluster-creation-part1.md) - EKSクラスターの作成方法

### 実践的な学習と応用学習

- [Kubernetes公式チュートリアル](https://kubernetes.io/docs/tutorials/) - 実践を通じて学ぶ
- [Kubernetes The Hard Way](https://github.com/kelseyhightower/kubernetes-the-hard-way) - Kubernetesクラスターを手動で構築する
- [Ciliumネットワーキング](../networking/cilium/01-introduction.md) - 高度なネットワーク機能とセキュリティ機能

## まとめ

このドキュメントでは、Kubernetesクラスターのアーキテクチャ、主なコンポーネント、およびそれらが連携して動作する仕組みを確認しました。また、クラスターのネットワーク、ストレージ、スケーラビリティ、セキュリティ、アップグレードの重要な側面に加え、Amazon EKSクラスターのアーキテクチャも取り上げました。

Kubernetesクラスターのアーキテクチャを理解することは、効率的なクラスターの設計、デプロイ、運用の基盤です。この知識を活用すれば、安定性、スケーラビリティ、セキュリティを強化したKubernetes環境を構築できます。

## クイズ

この章で学んだ内容を確認するには、[クラスターアーキテクチャのクイズ](../quizzes/core/01-cluster-architecture-quiz.md)に挑戦してください。

## 参考資料

- [Kubernetes公式ドキュメント](https://kubernetes.io/docs/)
- [Amazon EKSドキュメント](https://docs.aws.amazon.com/eks/)
- [Kubernetes The Hard Way](https://github.com/kelseyhightower/kubernetes-the-hard-way)
- [Kubernetes Patterns](https://www.oreilly.com/library/view/kubernetes-patterns/9781492050278/)
- [Kubernetes Up & Running](https://www.oreilly.com/library/view/kubernetes-up-and/9781492046523/)
- [Kubernetes Best Practices](https://www.oreilly.com/library/view/kubernetes-best-practices/9781492056461/)
