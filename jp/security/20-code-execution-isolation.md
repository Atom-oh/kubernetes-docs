# 信頼されていないコード実行における分離境界の選択

> **re:Invent 2026 シリーズ**\
> **テスト環境**: Docker 25.0.16、Lambda MicroVMs（`al2023-1` 4.3、ARM_64、東京）、Amazon EKS 1.37 Auto Mode 上の Nitro Sandboxes（m7g.xlarge、ソウル）\
> **測定日**: 2026年12月20日（UTC）\
> **最終更新日**: 2026年12月28日

AI エージェントが生成したコードなど、誰もレビューしていないコードを実行する場合、最初に決めるべき設計事項は分離境界です。このページでは、runc コンテナ、AWS Lambda MicroVMs、EKS Nitro Sandboxes の構造、設定、動作を、同じプローブアプリケーションで測定した結果とともに比較し、それぞれの限界を説明します。

## 1. 3つの境界の構造

```mermaid
flowchart TB
    subgraph C[Container: runc]
        C1[process] --> CK[host kernel<br/>namespace, cgroup, seccomp]
    end
    subgraph M[Lambda MicroVMs]
        M1[process] --> MK[guest kernel] --> MV[Firecracker VM<br/>host operated by AWS]
    end
    subgraph N[EKS Nitro Sandboxes]
        N1[Pod] --> NK[guest kernel] --> NV[Nitro hypervisor VM<br/>your EC2 node]
    end
```

| 項目 | コンテナ | Lambda MicroVMs | Nitro Sandboxes (EKS) |
|---|---|---|---|
| 境界 | namespace と cgroup、共有ホストカーネル | VM ごとにゲストカーネルを用意 | Pod ごとに VM とゲストカーネルを用意 |
| ホストの運用者 | あなた | AWS（管理するインスタンスやネットワークは不要） | あなたの EC2 ノード。境界は AWS が強制 |
| 最大稼働時間 | 無制限 | 8時間（`maximumDurationInSeconds` 28,800） | Pod のライフサイクル |
| 実行環境の証明 | なし | 測定せず | Nitro Secure Module attestation |

[カーネルを共有するコンテナ](../kernel/04-containers-share-kernel.md)では、カーネル共有について詳しく説明しています。同じプローブを Docker で実行すると、ホストと同じカーネルリリースと boot ID が表示されます。システムコールはホストカーネルが直接処理するため、カーネルの脆弱性があると、生成コード、隣接するコンテナ、ホストが1つのカーネルを介してつながります。

## 2. Lambda MicroVMs

### 2.1 イメージとライフサイクルフック

Dockerfile とアプリケーションを zip にして S3 にアップロードし、`CreateMicrovmImage` を呼び出します。Lambda がイメージをビルドし、アプリケーションを実行して、メモリとディスクのスナップショットを作成します。`RunMicrovm` はそのスナップショットから再開します。

```dockerfile
FROM public.ecr.aws/lambda/microvms:al2023-minimal
RUN dnf install -y python3 && dnf clean all
COPY app.py /app/app.py
EXPOSE 8080 9000
CMD ["python3", "/app/app.py"]
```

```json
"hooks": {
  "port": 9000,
  "microvmHooks": {
    "run": "ENABLED", "runTimeoutInSeconds": 2,
    "resume": "ENABLED", "resumeTimeoutInSeconds": 2,
    "suspend": "ENABLED", "suspendTimeoutInSeconds": 5,
    "terminate": "ENABLED", "terminateTimeoutInSeconds": 5
  },
  "microvmImageHooks": {
    "ready": "ENABLED", "readyTimeoutInSeconds": 60,
    "validate": "ENABLED", "validateTimeoutInSeconds": 30
  }
}
```

各 MicroVM には専用の HTTPS エンドポイントが割り当てられます。リクエストには、`CreateMicrovmAuthToken` で取得したトークンを `X-aws-proxy-auth` ヘッダーに含めます。

### 2.2 起動、一時停止、再開

```mermaid
sequenceDiagram
    participant Cl as Client (Seoul)
    participant API as Lambda API (Tokyo)
    participant VM as MicroVM
    Cl->>API: RunMicrovm
    Cl->>API: CreateMicrovmAuthToken
    Cl->>VM: GET / (token)
    VM-->>Cl: 200
    Cl->>API: SuspendMicrovm
    Note over VM: memory and disk kept, snapshot storage billed instead of compute
    Cl->>API: ResumeMicrovm (or auto resume on request)
```

| 区間（クライアント側） | 実行回数 | 中央値 | 範囲 |
|---|---|---|---|
| `RunMicrovm` 呼び出しから最初の HTTP 200 まで | 10 | 1.500s | 1.436–1.699s |
| 稼働中の MicroVM へのリクエスト1回（ソウル–東京の往復） | 10 | 0.125s | 0.119–0.131s |
| `SuspendMicrovm` から `SUSPENDED` まで | 10 | 0.741s | 0.723–0.814s |
| `ResumeMicrovm` から最初の 200 まで（一時停止5秒） | 10 | 0.352s | 0.316–0.409s |
| 一時停止中の VM へのリクエストから応答まで（自動再開） | 10 | 0.663s | 0.651–0.672s |
| `ResumeMicrovm` から最初の 200 まで（一時停止120秒） | 3 | 0.743s | 0.536–0.750s |

最初の応答時点でゲストの稼働時間は約23秒でした。これは、起動と初期化の後に取得されたスナップショットから実行が続くためです。10回の一時停止・再開すべてで、メモリ内カウンター、`/tmp` ファイル、PID、boot ID が保持されました。ゲストカーネルは `6.1.189-236.400.amzn2023.aarch64.microvm` でした。2 GB / 1 vCPU を基準とする構成では、ゲストからは4 CPU と約7.8 GiB が認識されました（基準値の最大4倍まで使用でき、基準値を超える使用分は使用中のみ課金されます）。

### 2.3 共有スナップショットによる設計上の制約

10台の VM の boot ID は2種類だけでした（おそらく2つのビルドに対応しており、一方は Graviton3、もう一方は Graviton4 用でしたが、どの VM がどちらのビルドに由来するかは確認できませんでした）。`secrets.token_hex(8)` を使って `/run` フックで生成した値はすべて異なっていました。

- イメージのビルド時に作成したセッション ID、シークレット、または乱数シードは、そのイメージのすべての MicroVM で共有されます。
- ユーザーごとの値は `/run` フック内、または最初のリクエスト時に作成し、`/dev/urandom` を使用する CSPRNG を利用してください。OpenSSL アプリケーションについて、ガイドではスナップショット対応のパッチ適用済み OpenSSL を含む `al2023-minimal` を案内しています（[スナップショットと一意性](https://docs.aws.amazon.com/lambda/latest/dg/microvms-images-snapshots.html)）。
- 一時停止前に確立した接続や一時認証情報は、再開後に期限切れになっていることがあります。`/resume` フックで再作成してください。

## 3. EKS Nitro Sandboxes

### 3.1 設定

Kubernetes 1.36 以降が必要です。EKS Auto Mode では AMI を管理せずに利用できます。Pod spec に `runtimeClassName` の行を1つ追加します。

```yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata: {name: sandbox-demo, region: ap-northeast-2, version: "1.37"}
vpc:
  id: <VPC ID>
  subnets:
    private:
      ap-northeast-2a: { id: <Subnet ID> }
      ap-northeast-2b: { id: <Subnet ID> }
  clusterEndpoints: {privateAccess: true, publicAccess: false}
autoModeConfig: {enabled: true, nodePools: []}
```

`nodePools: []` を指定すると、組み込みの NodePool を持たないクラスターが作成されます。独自の NodeClass と NodePool を作成するまで、ノードは作成されません。サンドボックス自体の設定については、[EKS 設定ガイド](https://docs.aws.amazon.com/eks/latest/userguide/sandboxing-isolated-setup.html)を参照してください。

```text
$ kubectl get runtimeclass -o custom-columns=NAME:.metadata.name,OVERHEAD:.overhead.podFixed
NAME                   OVERHEAD
confidential-sandbox   map[eks.amazonaws.com/nitro-sandbox:1 memory:512Mi]
isolated-sandbox       map[eks.amazonaws.com/nitro-sandbox:1 memory:256Mi]
```

ノード運用者からの保護が不要な場合は `isolated-sandbox` を、ノード運用者を信頼できない場合は `confidential-sandbox` を使用します。ここで使用した m7g.xlarge が示していた容量は、`eks.amazonaws.com/nitro-sandbox` で20でした。

### 3.2 同じノード上の通常の Pod との比較

```text
rec-plain    uname 6.18.65 #2 ...  boot_id 3b40…  uptime 3837s  nproc 4  disk nvme0n1
rec-sandbox  uname 6.18.65 #1 ...  boot_id 61d9…  uptime 17s    nproc 1  disk vda,vdb,vdc  /dev/nsm
```

バージョン番号は一致しますが、ビルド、boot ID、稼働時間は異なります。バージョン文字列だけから、カーネルが同じだと結論づけないでください。

| 作成から Ready まで（イメージは事前にプル済み、10回実行） | 中央値 | 範囲 |
|---|---|---|
| 通常の Pod（runc） | 1.37s | 1.28–3.86s |
| `isolated-sandbox` | 4.58s | 4.47–10.02s |

差はおそらく VM の作成とゲストカーネルの起動によるものですが、各区間は個別に測定していません。スナップショットから起動するわけではないため、リクエストごとに Pod を作成するより、処理を受け付けるウォームプールのほうが適しています。

### 3.3 パフォーマンス（1 vCPU、2 GiB、5回の中央値）

fio は iodepth 16、ダイレクト I/O で実行しました。

| 測定項目 | 通常の Pod | サンドボックスのデフォルト | サンドボックス、スロットリング無効 |
|---|---|---|---|
| CPU `stress-ng matrixprod`（bogo ops/s） | 66.18 | 62.98（−4.8%） | 63.19（−4.5%） |
| メモリ `stress-ng --stream`（MB/s） | 27,851 | 26,474（−4.9%） | 26,539（−4.7%） |
| `stress-ng --get`（bogo ops/s） | 15,898 | 17,703 | 17,822 |
| 同じノード上の Pod への TCP `iperf3` | 47.66 Gbps | 0.11 Gbps | 27.81 Gbps |
| ping RTT 平均 | 0.077ms | 0.221ms | 0.217ms |
| fio 4k ランダム書き込み（IOPS） | 3,193 | 1,659 | 35,750 |
| fio 4k ランダム読み取り（IOPS） | 3,197 | 1,582 | 111,263 |

- **デフォルトのネットワークスロットリング**は、受信と送信それぞれで 100 Mbps、1,500 packets/s です。MTU 9001 では 1,500 pps は約108 Mbps に相当するため、0.11 Gbps はその上限値です。帯域幅と pps は別々のトークンバケットで制御されるため、片方だけを引き上げても効果はありません。
- **ディスクの列は比較できません。** 通常の Pod の `emptyDir` はノードの EBS ボリューム上にあり、サンドボックスの `emptyDir` はゲスト内の 10 GiB 仮想ディスク上にあります。デフォルトの上限は 1,500 IOPS、50 MBps です。上限を無効にしたときの 30,000～140,000 IOPS は EBS の上限を超えているため、おそらくノード側のキャッシュを反映した値であり、実際のディスク性能ではありません。
- `get` 系システムコールの11%の優位性について、原因は特定できていません。システムコール全般に当てはまると一般化しないでください。

スロットリングは、Pod の作成時に一度だけ読み取られるアノテーションで設定します。

```yaml
metadata:
  annotations:
    sandbox.amazonaws.com/ingress-bandwidth: "disabled"
    sandbox.amazonaws.com/egress-bandwidth: "disabled"
    sandbox.amazonaws.com/ingress-packets-per-second: "disabled"
    sandbox.amazonaws.com/egress-packets-per-second: "disabled"
    sandbox.amazonaws.com/overlay-disk-bandwidth: "disabled"
    sandbox.amazonaws.com/overlay-disk-iops: "disabled"
```

デフォルト値は隣接するワークロードを保護します。`"disabled"` は信頼できるワークロードに限って使用してください。DNS クエリ（100/s）と conntrack エントリー（4,096）にもデフォルトで制限があり、conntrack の上限は無効にできません。2 GiB に制限されたサンドボックスでは、ゲスト内で1 CPU と 2,156 MiB が認識され、スケジューラーは Pod ごとに256 MiB（confidential では512 MiB）を追加します。

### 3.4 attestation によるキーの利用制限

`confidential-sandbox` Pod は `sandbox.amazonaws.com/policy` アノテーションに Cedar ポリシーを含めます。ゲストエージェントはそのポリシーを PCR17 に測定値として記録します。ポリシーはイメージダイジェスト、コマンド、環境、マウントを固定します。KMS キーのポリシーでは PCR17 を条件に指定します。以下の `Condition` は `Allow` ステートメントの一部です。[使用した完全なポリシー](https://github.com/Atom-oh/tech-blog/blob/main/assets/data/ai-code-isolation-microvm-nitro/eks/attest/key-policy.json)では、PCR17 または `PCR8:ServiceName` が一致しない場合に `kms:Decrypt` と `kms:ReEncryptFrom` を明示的に拒否しています。この `Deny` がなければ、別のポリシーやグラントによって、attestation なしで復号が許可される可能性があります。

```json
"Condition": {
  "StringEqualsIgnoreCase": {
    "kms:RecipientAttestation:PCR17": "<PCR17 from eks-nitro-sandbox-genpolicy>",
    "kms:RecipientAttestation:PCR8:ServiceName": "eks.amazonaws.com"
  }
}
```

同じイメージ、コマンド、Pod Identity ロールを持つ3つの Pod を比較します。

| Pod | attestation なしでの `Decrypt` | attestation ありでの `Decrypt` |
|---|---|---|
| 通常の Pod | AccessDenied | 該当なし（`/dev/nsm` なし） |
| `isolated-sandbox` | AccessDenied | AccessDenied |
| `confidential-sandbox` | AccessDenied | 成功 |

ノードからもアクセスできる Pod Identity の認証情報だけでは、キーを使用できませんでした。ポリシーアノテーションのない Isolated Pod は、すべて同じ固定 PCR17 に測定されます。COSE_Sign1 ES384 署名と、AWS Nitro Enclaves ルートまでの証明書チェーンを使って、attestation ドキュメントを自分で検証できます。

### 3.5 セットアップ中に発生した失敗

| 症状 | 観察された内容 | 対応 |
|---|---|---|
| `policy denied ... CreateContainer` | ポリシーには `AWS_DEFAULT_REGION` が含まれていましたが、マニフェストで `AWS_REGION` しか設定していないコンテナにはありませんでした（因果関係は未確認） | マニフェストに `AWS_DEFAULT_REGION` を設定します。ポリシー生成ツール（`eks-nitro-sandbox-genpolicy` 0.1.4682.0）では `enableServiceLinks: false` も必要でした |
| `CreateLaunchTemplateAuthCheckFailed` | NodeClass でカスタムタグを使用していました | クラスター IAM ロールに、ドキュメントに記載されたタグの権限を追加します |
| NodePool を削除した後もノードが残った | 単一ノードのクラスターで `metrics-server` の PDB が drain を妨げていました | 削除の直前に PDB を削除しました |

ポリシー拒否イベントには、どの条件が失敗したのかが示されません。そのため、同じ spec の Isolated Pod で `/proc/1/environ` などの実際の値を確認するほうが迅速です。

## 4. 選択基準

| 状況 | 適した選択肢 |
|---|---|
| ユーザー単位またはセッション単位の分離、長いアイドル時間、サーバーの運用不要 | Lambda MicroVMs（タスクは最大8時間） |
| すでに EKS を利用しており、VPC アクセスを維持しながら分離された処理をノードに集約する | Nitro Sandboxes（ウォームプールとスロットリングを設計） |
| 起動時間を最優先する、レビュー済みの信頼できるコード | コンテナ |
| ネットワークもストレージも使わず、機密データを扱う小さなタスク | Nitro Enclaves |
| 独自のハイパーバイザーが必要 | Nested virtualization |

最後の2項目は、[EC2 ユーザーガイド](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/amazon-ec2-nitro-sandboxes.html)に記載された基準です。

## 5. 測定条件と限界

- すべての時間はクライアント側で測定しています。また、3つの環境ではリージョンと呼び出し経路が異なります（ソウルから東京への HTTPS 経由の MicroVMs、SSM ポートフォワーディング経由の EKS）。絶対値を比較する際は往復時間を考慮してください。Lambda MicroVMs は2026年11月からソウルリージョンで利用可能になっています。
- r8g.4xlarge ホストでは、コンテナの `docker run` から HTTP 200 までが0.44秒（10回、0.35–0.68秒）で、`docker unpause` は5回中4回で0.03–0.04秒でした。一時停止中もメモリはホスト上に保持されます。
- MicroVMs の CPU／メモリのオーバーヘッドとネットワーク性能は測定していません。また、Nitro Sandboxes の一時停止も測定していません。
- MicroVM のスナップショットサイズと、Nitro Sandboxes の M9g 対応状況は確認していません。
- 料金はリージョンと日付によって異なります。[Lambda の料金](https://aws.amazon.com/lambda/pricing/)を参照してください。Nitro Sandboxes 自体に追加料金はありません。

## 参考資料

- [元記事（韓国語）](https://blog.atomai.click/ai-code-isolation-microvm-nitro/) · [スクリプト、マニフェスト、生の測定結果](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-code-isolation-microvm-nitro)
- [Lambda MicroVMs の発表](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-lambda-microvms/) · [Nitro Sandboxes の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/nitro-sandboxes-eks-ecs-ec2/)
- [EKS で分離された Pod を実行する](https://docs.aws.amazon.com/eks/latest/userguide/sandboxing-isolated-setup.html) · [リソースの分離とスロットリング](https://docs.aws.amazon.com/eks/latest/userguide/sandboxing-resource-isolation.html) · [sample-eks-nitro-sandbox](https://github.com/aws-samples/sample-eks-nitro-sandbox)
- [EKS 上の Agent Sandbox](../ai-ml/09-agent-sandbox.md) · [VM 分離の証明範囲](./21-verified-vm-isolation.md) · [クイズ](../quizzes/security/20-code-execution-isolation-quiz.md)
