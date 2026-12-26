# コンテナ技術

> **サポート対象バージョン**: メンテナンス対象の Linux Docker/CRI リリース、Kubernetes CRI v1、Node.js 24 のビルド例 **最終更新日**: 2026年12月19日

コンテナは、アプリケーションとその依存関係をまとめてパッケージ化し、さまざまな環境で一貫して実行できるようにする技術です。このドキュメントでは、コンテナの基本概念、動作の仕組み、Kubernetes との関係について説明します。

## 目次

* [コンテナとは？](03-container-technology.md#what-is-a-container)
* [コンテナと仮想マシンの比較](03-container-technology.md#container-vs-virtual-machine)
* [コンテナの技術基盤](03-container-technology.md#technical-foundation-of-containers)
* [コンテナランタイム](03-container-technology.md#container-runtime)
* [コンテナイメージ](03-container-technology.md#container-images)
* [Dockerfile](03-container-technology.md#dockerfile)
* [コンテナネットワーキング](03-container-technology.md#container-networking)
* [コンテナストレージ](03-container-technology.md#container-storage)
* [コンテナセキュリティ](03-container-technology.md#container-security)
* [コンテナのライフサイクル管理](03-container-technology.md#container-lifecycle-management)
* [コンテナオーケストレーション](03-container-technology.md#container-orchestration)
* [AWS 上のコンテナ](03-container-technology.md#containers-on-aws)

> 以下の Linux コマンドは、Linux 上の Docker ホストを前提としています。Docker Desktop は VM 内でデーモンを実行するため、デスクトップ OS からホストの PID やファイルシステムのパスを直接調べることはできません。イメージには、互換性のある CPU アーキテクチャ、OS、カーネル機能が必要です。Kata/Fargate などの VM ベースの環境は、ここで説明する基本的なプロセス分離モデルとは異なります。

## コンテナとは？

コンテナとは、アプリケーションの実行に必要なもの（コード、ランタイム、システムツール、システムライブラリ、設定）をすべて含む、標準化されたソフトウェアの単位です。コンテナは、ホスト OS のカーネルを共有しながら、分離された環境で実行されます。

### コンテナの主な特徴

1. **可搬性**: 開発、テスト、本番環境で一貫した実行環境を提供する
2. **軽量性**: 仮想マシンより少ないリソースで動作する
3. **分離性**: 他のコンテナやホストシステムから分離された実行環境を提供する
4. **高速な起動と停止**: 起動は速いことが多いが、準備完了までの時間はイメージの取得とアプリケーションの初期化によって決まる
5. **スケーラビリティ**: 水平スケーリングのために簡単に複製できる
6. **バージョン管理**: イメージのバージョン管理を通じてアプリケーションのライフサイクルを管理できる

### コンテナ技術の歴史

* **2000年代初頭**: Linux VServer や OpenVZ など、初期のコンテナ技術が登場
* **2008年**: Linux 2.6.24 で cgroups の初期実装がリリース
* **2008年**: LXC（Linux Containers）プロジェクトが開始
* **2013年**: Docker のリリースによってコンテナ技術が普及
* **2015年**: Open Container Initiative（OCI）が設立され、コンテナが標準化される
* **2017年**: containerd が CNCF プロジェクトに寄贈される

## コンテナと仮想マシンの比較

### 仮想マシンのアーキテクチャとコンテナのアーキテクチャ

### 主な違い

これはアーキテクチャの比較であり、測定に基づく性能・起動時間のベンチマークではありません。イメージのサイズ、初期化、VM の復元方式によって結果は変わります。

| 特性                  | コンテナ                        | 仮想マシン                                           |
| ------------------- | ---------------------------- | ------------------------------------------------- |
| サイズ                  | アプリケーション／ユーザー空間のレイヤー。サイズはさまざま | ゲスト OS とアプリケーション。サイズはさまざま |
| 起動時間              | イメージがローカルにあれば速いことが多い | 起動／復元方式によって異なる |
| 分離レベル           | プロセスレベルの分離          | ハードウェアレベルの分離 |
| OS                    | ホスト OS のカーネルを共有     | 各 VM に完全な OS が必要 |
| 性能                  | ほぼネイティブ                 | 多少のオーバーヘッドがある |
| セキュリティ         | カーネルを共有するため、強化が必要 | ハイパーバイザー境界で分離するが、強化は引き続き必要 |
| リソース効率         | 高い                             | 中程度 |
| ユースケース         | マイクロサービス、CI/CD、開発／テスト | レガシーアプリ、多様な OS 要件、高いセキュリティ要件 |

## コンテナの技術基盤

コンテナはいくつかの Linux カーネル機能を使って実装されています。これらの技術については 01-linux-basics.md で詳しく説明しているため、ここではコンテナとの関係に焦点を当てます。

### Namespace による分離

コンテナは Linux の Namespace を使ってプロセスを分離します。Namespace は共有するよう設定することもできます。たとえば、1 つの Kubernetes Pod 内のコンテナは、ネットワーク Namespace を共有します。

```bash
# Check container namespaces
docker inspect <container-id> | grep -A 10 "Pid"
ls -la /proc/<pid>/ns/

# Check processes inside container (isolated PID namespace)
docker exec <container-id> ps aux

# Check same process from host (actual PID)
ps aux | grep <process-name>
```

**コンテナで使用される Namespace**:

* **PID**: コンテナは独自のプロセスツリーを持つ（PID 1 から開始）
* **Network**: 独立したネットワークスタック（IP アドレス、ルーティングテーブル、ポート）
* **Mount**: 独立したファイルシステムビュー
* **UTS**: 独立したホスト名
* **IPC**: 独立したプロセス間通信空間
* **User**: 独立したユーザー ID マッピング（任意）

### cgroups によるリソース制限

コンテナは cgroups を使ってリソース使用量を制限、監視します。

```bash
# Run container with CPU limit
docker run --cpus=0.5 --memory=512m nginx

# Check container resource usage
docker stats <container-id>

# Check container cgroup settings
docker inspect <container-id> | grep -A 20 "Cgroup"

# On a Linux cgroup v2 host, inspect a running container's actual path.
CONTAINER_PID=$(docker inspect -f '{{.State.Pid}}' <container-id>)
if [ "$CONTAINER_PID" -gt 0 ]; then
  CGROUP_PATH=$(awk -F: '$1 == "0" {print $3}' "/proc/$CONTAINER_PID/cgroup")
  cat "/sys/fs/cgroup$CGROUP_PATH/cpu.max"
  cat "/sys/fs/cgroup$CGROUP_PATH/memory.max"
fi
```

**コンテナで使用される cgroup のリソース制御**:

* **CPU**: CPU 時間の制限と CPU コアの割り当て
* **Memory**: メモリ使用量の制限と OOM 動作の制御
* **Block I/O**: ディスク I/O 帯域幅の制限
* **Network**: tc/eBPF と連携したトラフィック分類
* **PIDs**: コンテナ内のプロセス数の上限

### OverlayFS によるレイヤー管理

新規にインストールした Docker Engine 29.0 以降では、containerd イメージストアとスナップショッターがデフォルトで使われます。アップグレード環境では従来の overlay2 が引き継がれる場合があるため、docker info で確認してください。GraphDriver.Data のパスは、すべてのインストール環境で利用できるわけではありません。

OCI イメージは、ストレージの実装とは独立してファイルシステムレイヤーを記述します。OverlayFS は一般的な Linux バックエンドですが、ランタイムによっては別のストレージドライバーやスナップショッターを使う場合があります。

```bash
# Check image layers
docker history <image-name>

# Check container file system layers
docker info --format '{{.Driver}} {{json .DriverStatus}}'
docker image inspect <image-name> --format '{{json .RootFS.Layers}}'

# Check OverlayFS mount information
mount | grep overlay
```

**OverlayFS の構造**:

* **LowerDir**: 読み取り専用のイメージレイヤー（下位レイヤー → 上位レイヤー）
* **UpperDir**: 読み書き可能なコンテナレイヤー
* **WorkDir**: OverlayFS の作業ディレクトリ
* **MergedDir**: 統合されたビュー（コンテナから見えるファイルシステム）

### 実習: コンテナの技術基盤を理解する

```bash
# 1. Run a simple container
docker run -d --name test-container nginx

# 2. Get container PID
CONTAINER_PID=$(docker inspect -f '{{.State.Pid}}' test-container)
echo "Container PID: $CONTAINER_PID"

# 3. Check container namespaces
ls -la /proc/$CONTAINER_PID/ns/

# 4. Check container cgroup
cat /proc/$CONTAINER_PID/cgroup

# 5. Check container file system layers
docker inspect test-container | jq '.[0].GraphDriver'

# 6. Cleanup
docker stop test-container
docker rm test-container
```

## コンテナランタイム

コンテナランタイムは、コンテナのライフサイクルを管理するソフトウェアです。コンテナイメージを実行し、コンテナのリソース使用量を制限するとともに、ネットワークとストレージを設定します。

### コンテナランタイムの階層

1. **低レベルランタイム（OCI 互換）**
   * **runc**: Docker のデフォルトランタイムであり、OCI 標準の実装
   * **crun**: C で書かれた軽量な OCI ランタイム
   * **kata-containers**: ハードウェア仮想化を使う、セキュリティを強化したランタイム
   * **gVisor**: ユーザー空間でカーネル機能をエミュレートするセキュリティランタイム
2. **高レベルランタイム**
   * **containerd**: Docker から分離された、業界標準のコンテナランタイム
   * **CRI-O**: Kubernetes 専用に設計された軽量ランタイム
   * **Docker Engine**: 最も広く使われているコンテナプラットフォーム

### Kubernetes Container Runtime Interface（CRI）

Kubernetes は CRI（Container Runtime Interface）を通じて、さまざまなコンテナランタイムと連携します。CRI は、Kubernetes とコンテナランタイムの間の標準インターフェースを提供します。

Kubernetes 1.26 以降では CRI v1 が必須です。サポート対象の containerd/CRI-O リリースを使用し、その cgroup ドライバーを kubelet に合わせてください。Docker Engine 自体は CRI を実装していません。組み込みの dockershim は 1.24 で削除されました。Docker Engine を使うには、cri-dockerd などの別の CRI アダプターが必要です。Docker でビルドした OCI イメージは引き続き使用できます。CRI は kubelet とランタイム間の API 契約であり、別個にデプロイする中間サービスとは限りません。

## コンテナイメージ

コンテナイメージは、アプリケーションとその依存関係を含む不変のテンプレートです。イメージは複数のレイヤーから構成され、それぞれがファイルシステムの変更を表します。

### イメージレイヤー

コンテナイメージは複数のレイヤーを積み重ねて構成されます。各レイヤーは、その下のレイヤーに対する変更を表します。このレイヤー方式により、イメージの共有とキャッシュを効率化できます。

![OS レイヤーからランタイムレイヤー、依存関係レイヤーを経てアプリケーションレイヤーへとコンテナイメージを構築する様子を示すレイヤーの積み重ね。各レイヤーは直下のレイヤーに対する変更を記録するため、イメージを効率よく共有、キャッシュできる。](../.gitbook/assets/en-basics-03-container-technology-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-basics-03-container-technology-0.html)

### イメージレジストリ

コンテナイメージはレジストリに保存され、共有されます。主なレジストリは次のとおりです。

* **Docker Hub**: 最大のパブリックレジストリ
* **Amazon ECR**: AWS のコンテナレジストリサービス
* **Google Artifact Registry**: 現行の Google Cloud レジストリ。Container Registry は 2025 年に終了しましたが、Artifact Registry をバックエンドとする gcr.io リポジトリは引き続きサポートされています。
* **Azure Container Registry**: Microsoft Azure のレジストリ
* **GitHub Container Registry**: GitHub のコンテナレジストリ
* **Harbor**: エンタープライズ向けのオープンソースレジストリ

### イメージタグとダイジェスト

* **Tag**: 人が読みやすい可変の参照。レジストリで不変性が強制されていなければ、別のイメージに再割り当てできます（例: `nginx:1.30.6`）
* **Digest**: イメージマニフェストまたはマルチプラットフォームインデックスのコンテンツダイジェスト（一般的には SHA256）。設定やレイヤーのダイジェストを参照します（例: `nginx@sha256:2834dc507516af02784808c5f48b7cbe38b8ed5d0f4837f16e78d00deb7e7767`）

タグが移動した後に実行中の Pod がどのイメージを使用しているかを確認するには、[コンテナイメージのパッケージ一覧の原則](../security/19-image-package-records.md)を参照してください。

## Dockerfile

Dockerfile は、コンテナイメージのビルド手順を記述したテキストファイルです。ファイルシステムを変更する命令はレイヤーを作成する場合がありますが、ENV、CMD などのメタデータのみを設定する命令は、ファイルシステム差分を追加しません。

### 主な Dockerfile 命令

```dockerfile
FROM node:24-alpine
WORKDIR /app
ENV NODE_ENV=production
# Requires a committed package-lock.json matching package.json.
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY --chown=node:node . .
RUN mkdir -p /app/data && chown node:node /app/data
USER node
EXPOSE 3000
VOLUME /app/data
CMD ["node", "server.js"]
```

Node.js 14 はサポートが終了しているため、これらの例ではサポート対象の Node.js 24 系を使用しています。ネイティブモジュールについては、Alpine の musl との互換性を確認してください。ホストの node_modules や認証情報がイメージにコピーされないよう、.dockerignore を用意してください。EXPOSE はメタデータであり、ポートを公開しません。ポートを公開するには、docker run -p またはオーケストレーターの設定が必要です。

```text
# .dockerignore
node_modules
.git
.env
.env.*
npm-debug.log
```

### マルチステージビルド

マルチステージビルドでは複数のビルドステージを使用して、最終イメージのサイズを小さくします。

```dockerfile
FROM node:24 AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:1.30.6-alpine
# This example assumes a static build written to dist/.
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
```

### イメージ最適化の手法

1. **適切なベースイメージを選ぶ**: Alpine などの軽量イメージを使用する
2. **マルチステージビルドを使用する**: ビルドツールや中間ファイルを除外する
3. **レイヤーの内容とキャッシュを最適化する**: パッケージのインストールとクリーンアップを 1 つの RUN にまとめる。レイヤー数を減らすだけでは、イメージが小さくなるとは限らない
4. **不要なファイルを除外する**: .dockerignore ファイルを使用する
5. **キャッシュを活用する**: 頻繁に変更されるレイヤーを後ろに配置する

## コンテナネットワーキング

コンテナネットワーキングによって、コンテナ同士、およびコンテナと外部との通信が可能になります。

### ネットワークドライバー

Docker はさまざまなネットワークドライバーを提供します。

1. **bridge**: デフォルトのネットワークドライバー。同じホスト上のコンテナ間通信に使用する
2. **host**: ホストのネットワーク Namespace を共有する。他のコンテナ分離は引き続き適用される
3. **overlay**: 複数のホストにまたがるコンテナ間通信に使用する
4. **macvlan**: コンテナに MAC アドレスを割り当て、物理ネットワークデバイスのように見せる
5. **none**: ループバックネットワークのみを残す

### ポートマッピング

コンテナ内部のポートをホストのポートにマッピングして、外部からアクセスできるようにします。

```bash
# Map host port 8080 to container port 80
docker run -p 8080:80 nginx
```

ポート公開では、デフォルトですべてのホストアドレスにバインドされます。ローカル限定の実習環境では `-p 127.0.0.1:8080:80` を使用してください。

### コンテナ間通信

1. **同じネットワーク**: 同じユーザー定義 bridge 上のコンテナは、互いを名前で名前解決できます。デフォルトの bridge には自動的な名前解決用 DNS がありません
2. **Links**: コンテナ間に直接リンクを設定する旧来の方法
3. **外部ネットワーク**: ホストのポートを通じて通信する

## コンテナストレージ

Docker コンテナの書き込み可能レイヤーは、停止／起動後も維持されますが、そのコンテナを削除すると消去されます。永続データはボリュームなどの外部ストレージに保存してください。

### ストレージの種類

1. **一時ストレージ**: コンテナ内部のファイルシステム。コンテナの削除時にデータが失われる
2. **Volumes**: Docker が管理するホストファイルシステム上の領域
3. **Bind mounts**: ホスト上の特定のパスをコンテナにマウントする
4. **tmpfs mounts**: メモリベースの一時ストレージ。ページがディスクにスワップされる場合がある

### ボリュームの使用例

```bash
# Create volume
docker volume create my-vol

# Run container using volume
docker run -v my-vol:/app/data nginx

# Use bind mount
docker run -v /host/path:/container/path nginx

# Read-only mount
docker run -v /host/path:/container/path:ro nginx
```

### データ共有パターン

1. **ボリューム共有**: 複数のコンテナで同じボリュームを使用する
2. **データボリュームコンテナ**: データだけを含むコンテナを作成し、それを共有する
3. **外部ストレージとの連携**: AWS EBS、NFS などの外部ストレージシステムを使用する

## コンテナセキュリティ

コンテナセキュリティでは、イメージ、コンテナランタイム、ホストシステムなど、複数のレイヤーを考慮する必要があります。

### イメージセキュリティ

1. **脆弱性スキャン**: Trivy、Clair などのツールでイメージの脆弱性をスキャンする
2. **信頼できるベースイメージ**: 公式または検証済みのイメージを使用する
3. **最小権限の原則**: 必要なパッケージと権限だけを含める
4. **イメージ署名**: Cosign など、メンテナンスされているイメージ署名ワークフローを使用する。Docker Content Trust は廃止予定です。Docker の Notary v1 サービスは 2026年12月8日に終了する予定でしたが、2026年12月19日時点ですでにその日を過ぎています（Docker のドキュメントはまだ未来形で記載されています。利用する前に最新状況を確認してください）。

### ランタイムセキュリティ

1. **権限の制限**: コンテナを非 root ユーザーとして実行する
2. **Capabilities の制限**: 必要な Linux capabilities のみを付与する
3. **seccomp プロファイル**: システムコールを制限する
4. **AppArmor/SELinux**: 強制アクセス制御を適用する
5. **読み取り専用ファイルシステム**: 可能な場合はファイルシステムを読み取り専用でマウントする

### セキュリティのベストプラクティス

1. **定期的な更新**: コンテナイメージとホストシステムを定期的に更新する
2. **ネットワーク分離**: 適切なネットワークポリシーでコンテナ間通信を制限する
3. **シークレット管理**: プラットフォームのシークレット機能または外部シークレットマネージャーを使用する。Docker Swarm のシークレットはサービスに適用され、単独の docker run コンテナには適用されません。Compose ファイルのシークレットでは保証内容が異なります。
4. **リソース制限**: CPU、メモリなどのリソース使用量を制限する
5. **監視とログ記録**: コンテナの動作を監視し、ログを一元管理する

## コンテナのライフサイクル管理

コンテナ運用を効果的に行うには、コンテナのライフサイクル全体を理解することが重要です。

### コンテナの状態

コンテナには次のような状態があります。

* **Created**: コンテナは作成されているが、まだ起動していない
* **Running**: コンテナが実行中
* **Paused**: Linux プロセスが freezer cgroup によって凍結されている
* **Restarting**: コンテナが再起動中
* **Exited**: コンテナが終了している
* **Removing**: コンテナの削除処理中
* **Dead**: 一部が削除された／機能しないコンテナ。再起動できず、クリーンアップが必要

```bash
# Check container status
docker ps -a

# Detailed status of specific container
docker inspect <container-id> | jq '.[0].State'

# Container state transitions
docker create nginx  # Created state
docker start <container-id>  # Transition to Running state
docker pause <container-id>  # Transition to Paused state
docker unpause <container-id>  # Return to Running state
docker stop <container-id>  # Transition to Exited state
docker rm <container-id>  # Remove container
```

### コンテナの作成と実行

```bash
# Create container only (don't start)
docker create --name my-nginx nginx

# Start container
docker start my-nginx

# Create and start container (all at once)
docker run --name my-nginx2 -d nginx

# Run in interactive mode
docker run -it ubuntu bash

# Run in background
docker run -d nginx

# Auto-remove when container exits
docker run --rm nginx

# Run with environment variables
docker run -e "DB_HOST=localhost" -e "DB_PORT=5432" myapp

# Run with port mapping
docker run -p 8080:80 nginx

# Run with volume mount
docker run -v /host/path:/container/path nginx
```

### コンテナの制御

```bash
# List running containers
docker ps

# List all containers (including stopped)
docker ps -a

# Stop with configured signal (default SIGTERM), then SIGKILL after timeout
docker stop <container-id>

# Force kill container (SIGKILL)
docker kill <container-id>

# Restart container
docker restart <container-id>

# Pause container
docker pause <container-id>

# Resume container
docker unpause <container-id>

# Execute command in running container
docker exec -it <container-id> bash
docker exec <container-id> ls -la /app

# Copy files from/to container
docker cp <container-id>:/path/to/file /local/path
docker cp /local/path <container-id>:/path/to/file
```

### コンテナのログ記録と監視

```bash
# View container logs
docker logs <container-id>

# Stream real-time logs
docker logs -f <container-id>

# Last N log lines
docker logs --tail 100 <container-id>

# Output logs with timestamps
docker logs -t <container-id>

# Logs since specific time
docker logs --since "2025-11-24T10:00:00" <container-id>

# Check container resource usage
docker stats <container-id>

# All container resource usage
docker stats

# Check container processes
docker top <container-id>

# Container detailed information
docker inspect <container-id>
```

### コンテナのクリーンアップ

```bash
# Remove all stopped containers
docker container prune

# Remove stopped containers, unused networks, dangling images and build cache; no volumes
docker system prune

# Additionally prune unused anonymous volumes; running resources are not removed
docker system prune --volumes

# Check disk usage
docker system df

# Remove image
docker rmi <image-id>

# Remove dangling images; -a includes all unused images
docker image prune

# Remove volume
docker volume rm <volume-name>

# Remove unused anonymous volumes; --all includes unused named volumes
docker volume prune

# Remove network
docker network rm <network-name>

# Remove unused networks
docker network prune
```

### ヘルスチェック

HEALTHCHECK は Docker のヘルスステータスを記録します。単独の Docker 再起動ポリシーが反応するのはプロセスの終了であり、ヘルスステータスだけでは反応しません。Kubernetes は Dockerfile の HEALTHCHECK を無視し、liveness/readiness/startup probe を使用します。

```dockerfile
FROM nginx:1.30.6-alpine

# Define health check in Dockerfile
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1
```

```bash
# Define health check at runtime
docker run -d \
  --health-cmd="wget -q -O /dev/null http://127.0.0.1/ || exit 1" \
  --health-interval=30s \
  --health-timeout=3s \
  --health-retries=3 \
  nginx:1.30.6-alpine

# Check health check status
docker inspect <container-id> | jq '.[0].State.Health'
```

### 再起動ポリシー

コンテナの終了時に自動的に再起動するよう設定します。

```bash
# Restart policy options
# - no: Don't restart (default)
# - on-failure: Restart only on failure
# - always: Restart after exit; manual stop suppresses it until daemon restart or explicit start
# - unless-stopped: Always restart unless explicitly stopped

# Restart on failure (max 3 times)
docker run -d --restart=on-failure:3 nginx

# Always restart
docker run -d --restart=always nginx

# Restart unless explicitly stopped
docker run -d --restart=unless-stopped nginx

# Change restart policy of existing container
docker update --restart=always <container-id>
```

### コンテナのデバッグ

bash/ip/netstat/ps はイメージにインストールされている必要があります。最小構成のイメージでは、ホスト側から docker inspect/top を使うか、承認済みのデバッグイメージを使用してください。env/inspect の出力にはシークレットが含まれる場合があるため、共有ログに貼り付けないでください。

```bash
# Explore container internal file system
docker exec -it <container-id> bash

# Check container environment variables
docker exec <container-id> env

# Check container network information
docker exec <container-id> ip addr
docker exec <container-id> netstat -tuln

# Check container processes
docker exec <container-id> ps aux

# Monitor container events
docker events

# Filter specific container events
docker events --filter container=<container-id>

# Check container changes (compared to image)
docker diff <container-id>
```

## コンテナオーケストレーション

コンテナオーケストレーションとは、複数のコンテナを管理し、連携させるプロセスです。主な機能には、デプロイ管理、スケーリング、ネットワーキング、サービスディスカバリーがあります。

### 主なオーケストレーションツール

1. **Kubernetes**: 最も広く使われているコンテナオーケストレーションプラットフォーム
2. **Docker Swarm**: Docker に組み込まれたオーケストレーションツール。設定が簡単
3. **Amazon ECS**: AWS のコンテナオーケストレーションサービス
4. **HashiCorp Nomad**: コンテナ化されたワークロードとコンテナ化されていないワークロードの両方をサポート

### オーケストレーションの主な機能

1. **デプロイとロールバックの自動化**: 宣言的な設定を通じてアプリケーションのデプロイを管理する
2. **サービスディスカバリーとロードバランシング**: コンテナ間の通信と負荷分散を行う
3. **自動スケーリング**: 負荷に応じてコンテナ数を調整する
4. **自己修復**: 障害が発生したコンテナを自動的に再起動する
5. **設定管理**: アプリケーション設定とシークレットを管理する
6. **ストレージオーケストレーション**: 永続ストレージを管理する
7. **バッチ実行**: 単発のジョブと cron ジョブを実行する

## AWS 上のコンテナ

AWS はコンテナワークロード向けにさまざまなサービスを提供しています。

### Amazon ECS（Elastic Container Service）

AWS 独自のコンテナオーケストレーションサービスで、EC2 インスタンスまたは AWS Fargate 上でコンテナを実行できます。

**主な機能**:

* AWS サービスとの緊密な連携
* サーバーレスのコンテナ実行（Fargate）
* シンプルな設定と管理
* 自動スケーリングとロードバランシング

### Amazon EKS（Elastic Kubernetes Service）

標準の Kubernetes API を使って、AWS インフラストラクチャ上で Kubernetes を実行できる、AWS マネージドの Kubernetes サービスです。

**主な機能**:

* マネージド Kubernetes コントロールプレーン
* 複数のアベイラビリティーゾーンにまたがる高可用性
* AWS サービスとの連携
* EC2 と Fargate をサポート

### AWS Fargate

サーバーを管理せずにコンテナを実行できる、サーバーレスのコンテナ実行環境です。

**主な機能**:

* サーバー管理が不要
* 課金対象は要求されたタスクのリソース（ECS）または Pod のリソース（EKS）であり、アプリケーションコンテナごとの別料金ではない
* ECS および EKS との連携
* セキュリティ分離

### Amazon ECR（Elastic Container Registry）

AWS が管理するコンテナイメージレジストリサービスです。

**主な機能**:

* イメージの脆弱性スキャン
* IAM との連携
* イメージのライフサイクル管理
* 高可用性とスケーラビリティ

## 用語集

| 用語                  | 説明                                                                                                                   |
| --------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| **Container**         | アプリケーションとその依存関係をパッケージ化した標準化ソフトウェア単位。どこでも一貫した実行を可能にする。      |
| **Image**             | コンテナの作成に使用する読み取り専用のテンプレート。アプリケーションコード、ライブラリ、依存関係、ツール、その他のファイルを含む。 |
| **Dockerfile**        | コンテナイメージのビルド手順を記述したテキストファイル。                                                           |
| **Registry**          | コンテナイメージを保存、配布するリポジトリ。（例: Docker Hub、Amazon ECR）                                     |
| **Container Runtime** | コンテナを実行するソフトウェア。（例: Docker、containerd、CRI-O）                                                              |
| **Namespace**         | プロセスを分離し、システムの他の部分を認識できないようにする Linux カーネル機能。                                  |
| **cgroups**           | プロセスグループのリソース使用量（CPU、メモリなど）を制限、監視する Linux カーネル機能。                         |
| **Layer**             | コンテナイメージはファイルシステム差分を表す複数のレイヤーで構成される。メタデータのみを設定する命令には、ファイルシステムレイヤーは不要。                                  |
| **Volume**            | コンテナデータを永続的に保存する仕組み。                                                                          |
| **Orchestration**     | 複数のコンテナのデプロイ、管理、スケーリング、ネットワーキングを自動化するプロセス。                         |
| **ECS**               | Amazon Elastic Container Service。AWS のコンテナオーケストレーションサービス。                                                      |
| **ECR**               | Amazon Elastic Container Registry。AWS のコンテナイメージレジストリサービス。                                                    |
| **Fargate**           | インフラストラクチャを管理せずにコンテナを実行する、AWS のサーバーレスコンテナ実行環境。                      |

## まとめ

コンテナ技術は、アプリケーションの開発とデプロイの方法を大きく変えました。可搬性、一貫性、効率性をもたらし、開発者の生産性を高め、運用の複雑さを軽減します。Kubernetes などのオーケストレーションツールと組み合わせることで、大規模な分散アプリケーションを効果的に管理できます。

現代のクラウドネイティブアプリケーションを開発、運用するには、コンテナの基本概念と動作を理解することが不可欠です。この知識は、Kubernetes を効果的に活用するための基盤となります。

## クイズ

この章で学んだ内容を確認するには、[コンテナ技術クイズ](../quizzes/basics/03-container-technology-quiz.md)に挑戦してください。

## 参考資料

* [Docker 公式ドキュメント](https://docs.docker.com/)
* [OCI（Open Container Initiative）](https://opencontainers.org/)
* [containerd プロジェクト](https://containerd.io/)
* [Kubernetes コンテナランタイムの概要](https://kubernetes.io/docs/setup/production-environment/container-runtimes/)
* [AWS コンテナサービス](https://aws.amazon.com/containers/)

## 検証用参考資料

- https://docs.docker.com/engine/security/trust/ (2026年12月19日アクセス)

- https://kubernetes.io/docs/setup/production-environment/container-runtimes/
- https://docs.docker.com/reference/cli/docker/container/pause/
- https://docs.docker.com/reference/cli/docker/container/ls/
- https://docs.docker.com/engine/containers/start-containers-automatically/
- https://docs.docker.com/reference/cli/docker/system/prune/
- https://docs.docker.com/reference/cli/docker/volume/prune/
- https://docs.docker.com/reference/dockerfile/
- https://docs.docker.com/engine/network/drivers/bridge/
- https://docs.docker.com/engine/storage/containerd/
- https://docs.docker.com/engine/storage/tmpfs/
- https://docs.docker.com/engine/security/trust/
- https://docs.docker.com/engine/swarm/secrets/
- https://github.com/opencontainers/image-spec/blob/main/config.md
- https://github.com/opencontainers/image-spec/blob/main/manifest.md
- https://github.com/nodejs/Release/blob/main/schedule.json
- https://github.com/docker-library/official-images/blob/master/library/node
- https://github.com/nodejs/docker-node/blob/main/docs/BestPractices.md
- https://github.com/npm/cli/blob/latest/docs/lib/content/commands/npm-ci.md
- https://cloud.google.com/artifact-registry/docs/transition/transition-from-gcr
- https://man7.org/linux/man-pages/man7/cgroups.7.html
- https://github.com/torvalds/linux/releases/tag/v2.6.24
- https://docs.aws.amazon.com/eks/latest/userguide/fargate.html
- https://docs.aws.amazon.com/AmazonECS/latest/developerguide/AWS_Fargate.html
- https://aws.amazon.com/fargate/pricing/
