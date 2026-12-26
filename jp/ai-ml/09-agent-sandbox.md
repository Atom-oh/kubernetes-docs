# EKS 上の Agent Sandbox：AI エージェント向けの分離されたステートフルなランタイム

> **サポート対象バージョン**: Agent Sandbox v1.0.6（API `v1beta1`）、Python SDK `k8s-agent-sandbox` 1.0.6、`cpuOptions.nestedVirtualization` 用の Karpenter v1.13.0+
> **最終更新日**: 2026年12月19日

[Agent Sandbox](https://github.com/kubernetes-sigs/agent-sandbox)（`kubernetes-sigs/agent-sandbox`）は、**分離されたステートフルな単一インスタンスのワークロード**向けに、`Sandbox` カスタムリソースとコントローラーを追加する Kubernetes SIG Apps のサブプロジェクトです。Sandbox は、安定した識別子を持つ1つの Pod であり、任意の永続ストレージとライフサイクル制御（有効期限、サスペンド、再開）を備えています。これらは Deployment や StatefulSet では直接モデル化されていません。一般的な利用者は、LLM が生成したコードを実行する AI エージェント、強化学習（RL）のロールアウト、ノートブック、ユーザーごとの開発環境です。

この章では、タグ `v1.0.6` 時点の API と、Amazon EKS 上で実行する場合に変わる点、つまりランタイムの分離オプション、Amazon VPC CNI におけるデフォルト NetworkPolicy の動作、ルーターのプライベート公開、IAM について説明します。

> この章の情報は、タグ `v1.0.6` の上流ソース（CRD 型、コントローラー、リリースノート、脅威モデル）、AWS ドキュメント、Karpenter のソースに基づいています。この章のマニフェストは EKS クラスター上で実行していません。出発点として扱い、ご自身のノードとネットワーク構成でテストしてください。

---

## 1. 新しいワークロード API が必要な理由

| 必要なもの | Deployment | StatefulSet（replicas: 1）+ Service + PVC | Sandbox |
|------|------------|------------------------------------------|---------|
| 安定した名前を持つ Pod がちょうど1つ | いいえ（ランダムなサフィックス） | はい（`name-0`） | はい（Pod 名 = Sandbox 名） |
| Pod の再起動後も保持されるインスタンスごとのストレージ | いいえ | はい | はい（`volumeClaimTemplates`） |
| オブジェクトとボリュームを保持したままコンピューティングを停止する | 0 にスケール（すべてのレプリカ） | 0 にスケール | `operatingMode: Suspended` |
| 絶対的な有効期限 | いいえ | いいえ | `shutdownTime` + `shutdownPolicy` |
| 必要に応じて払い出す事前ウォームアップ済みインスタンス | いいえ | いいえ | `SandboxWarmPool` + `SandboxClaim` |
| 信頼できないコード向けのセキュアなデフォルト | いいえ | いいえ | `SandboxTemplate`（SA トークンなし、NetworkPolicy を管理） |

エージェントプラットフォームでは通常、短時間だけ使う、あるいは大半の時間アイドル状態にある環境が数千単位で必要です。それぞれの環境は1つのセッションまたはユーザーに所有されます。各環境をサイズ1の StatefulSet と Service、PVC でモデル化する方法もありますが、有効期限、ウォームプール、Claim のレイテンシー、分離のデフォルト設定は独自のコードに委ねられます。

### プロジェクトの状況（2026年10月16日時点）

| 項目 | 値 |
|------|-------|
| リポジトリ作成日 | 2025年8月12日 |
| v1.0.0 | 2026年8月28日：`v1alpha1` と変換 Webhook を削除。すべての CRD は `v1beta1` のみを提供 |
| 最新リリース | v1.0.15（2026年12月17日）。v1.0.0 以降、パッチリリースを毎週公開。この章は v1.0.6 に基づく |
| API グループ | `agents.x-k8s.io/v1beta1`（コア）、`extensions.agents.x-k8s.io/v1beta1`（拡張機能） |
| コントローラーの Namespace | `agent-sandbox-system` |
| SDK | Python（`k8s-agent-sandbox`、Python ≥ 3.11）、Go（`sigs.k8s.io/agent-sandbox/clients/go/sandbox`）、TypeScript |
| 分離 | Pod の `RuntimeClass`（例：gVisor または Kata Containers）に委ねる |

プロジェクトのバージョンは1.0ですが、API バージョンは依然として `v1beta1` です。リリースを固定し、各リリースの「Breaking Changes / Action Required」セクションを確認してください。いくつかのパッチリリース（v1.0.2、v1.0.5、v1.0.6、v1.0.7）には、対応が必要な項目が含まれています。

---

## 2. アーキテクチャ

```mermaid
flowchart LR
    Agent[Agent / SDK client]
    Router[sandbox-router<br/>agent-sandbox-system]
    subgraph Ext[Extensions controller]
      Claim[SandboxClaim]
      Template[SandboxTemplate]
      Pool[SandboxWarmPool]
    end
    Sandbox[Sandbox]
    Pod["Pod<br/>runtimeClassName: gvisor | kata-*"]
    NP[NetworkPolicy<br/>one per template]
    PVC[PVC]

    Agent -->|create| Claim
    Claim -->|warmPoolRef| Pool
    Pool -->|sandboxTemplateRef| Template
    Pool -->|pre-creates| Sandbox
    Claim -->|adopts or cold-creates| Sandbox
    Template -->|Managed mode| NP
    Sandbox --> Pod
    Sandbox --> PVC
    Agent -->|HTTP / gRPC| Router --> Pod
```

| Kind | Group | 短縮名 | 役割 |
|------|-------|-----------|------|
| `Sandbox` | `agents.x-k8s.io` | `sandbox` | 安定した識別子を持つ1つの Pod。任意の PVC と headless Service、ライフサイクル制御、サスペンドを備える |
| `SandboxTemplate` | `extensions.agents.x-k8s.io` | `sandboxtemplate` | 再利用可能な設計図とプラットフォームポリシー（NetworkPolicy、環境変数やボリュームの注入ルール） |
| `SandboxWarmPool` | `extensions.agents.x-k8s.io` | `swp` | テンプレートから未 Claim の Sandbox を N 個準備しておく。HPA 用の scale サブリソースを持つ |
| `SandboxClaim` | `extensions.agents.x-k8s.io` | `sandboxclaim` | ウォームプールから Sandbox を要求する。引き受け後は Sandbox を所有する |

サポートコンポーネント：

- **sandbox-router**（任意）：`X-Sandbox-ID` ヘッダー、または `--path-routing-prefix` を指定した場合は URL パスに基づいてルーティングする Go 製 HTTP リバースプロキシ（`registry.k8s.io/agent-sandbox/sandbox-router-go`）。v1.0.2 以降、マニフェストは `agent-sandbox-system` に配置されており、Sandbox UID、ポート、メソッド、パスにバインドされた Ed25519 スコープ付きトークン（v2）をサポートします。
- **sandboxd**：Sandbox 内のランタイムデーモン（`:8080` の REST ファイルシステム、`:9090` の gRPC `ProcessService`）。SDK からコマンド、ファイル、対話型プロセスを利用できます。

---

## 3. コア `Sandbox` リソース

```yaml
apiVersion: agents.x-k8s.io/v1beta1
kind: Sandbox
metadata:
  name: py-session-42           # also the Pod name; ≤ 63 chars when spec.service is true
  namespace: agents
spec:
  podTemplate:
    metadata:
      labels:
        team.example.com/owner: data-science
    spec:
      runtimeClassName: gvisor   # isolation comes from the runtime, not from Agent Sandbox
      automountServiceAccountToken: false
      containers:
      - name: runtime
        image: <your-registry>/python-runtime:<tag>
        ports:
        - containerPort: 8888
        resources:
          requests: { cpu: 250m, memory: 512Mi }
          limits:   { cpu: "1",  memory: 1Gi }
  volumeClaimTemplates:          # immutable after creation
  - metadata:
      name: workspace
    spec:
      accessModes: [ReadWriteOnce]
      storageClassName: gp3
      resources:
        requests:
          storage: 5Gi
  service: true                  # create a headless Service named after the Sandbox
  operatingMode: Running         # or Suspended
  shutdownTime: "2026-10-14T00:00:00Z"
  shutdownPolicy: Delete         # default Retain
```

`v1beta1` におけるフィールドの動作：

| フィールド | 動作 |
|-------|----------|
| `podTemplate` | 必須。`agents.x-k8s.io/` および `extensions.agents.x-k8s.io/` 配下のシステム予約キーを除き、ラベルとアノテーションは Pod に引き継がれます。これらのキーはコントローラーによって除外されます。 |
| `volumeClaimTemplates` | Sandbox ごとに PVC を作成します。不変です（CEL ルール）。 |
| `service` | 未設定：新しい Service は作成されません（後方互換性のため、既存の Service は保持されます）。`true`：Sandbox と同じ名前の headless Service を作成します。`false`：Service を削除します。 |
| `operatingMode` | `Running`（デフォルト）では Pod を維持します。`Suspended` では Pod を削除しますが、Sandbox オブジェクトとその PVC は保持します。 |
| `shutdownTime` | 絶対的な有効期限。この時刻に Pod と Service が削除されます。 |
| `shutdownPolicy` | `Retain`（デフォルト）では `Ready=False, reason=SandboxExpired` の Sandbox オブジェクトを保持します。`Delete` では削除します。 |

ステータス条件は Gateway API の規約に従います。

| 条件 | 意味 |
|-----------|---------|
| `Ready` | Pod が Running かつ Ready で、IP アドレスを持つ場合にのみ True になります（必要な場合は Service も存在すること）。False の理由には `DependenciesNotReady`、`SandboxSuspended`、`SandboxExpired`、`InvalidConfiguration`、`ReconcilerError` があります。 |
| `Suspended` | サスペンドの進行状況を示します。`PodTerminating` の後に `PodTerminated` となり、再び実行中になると `NotSuspended` になります。 |
| `PodScheduled` | Pod の `PodScheduled` 条件（例：`Unschedulable`）を反映します。そのため、Pod を直接参照する必要はありません。 |
| `Finished` | Pod が `Succeeded` または `Failed` に達したときに設定されます。 |

`status` には `serviceFQDN`、`podIPs`、`nodeName` も含まれます。

> **v1.0.6 で対応が必要な項目**：`spec.service` が `true` の場合に、名前が63文字を超える Sandbox を拒否する CEL ルールが追加されました（Service 名は DNS-1035 ラベルです）。既存のオブジェクトも例外ではありません。このような Sandbox は、`spec.service` を解除するか、短い名前で再作成するまで、ステータス更新を含むすべての更新に失敗します。

---

## 4. 拡張機能：Template、Warm Pool、Claim

### SandboxTemplate：プラットフォームポリシーを設定する場所

```yaml
apiVersion: extensions.agents.x-k8s.io/v1beta1
kind: SandboxTemplate
metadata:
  name: python-gvisor
  namespace: agents
spec:
  podTemplate:
    metadata:
      annotations:
        karpenter.sh/do-not-disrupt: "true"   # optional: keep consolidation away from live sessions
    spec:
      runtimeClassName: gvisor
      containers:
      - name: python-runtime
        image: <your-registry>/python-runtime-sandbox:<tag>
        ports:
        - containerPort: 8888
        readinessProbe:
          httpGet: { path: "/", port: 8888 }
          periodSeconds: 1
        resources:
          requests: { cpu: 250m, memory: 512Mi, ephemeral-storage: 512Mi }
          limits:   { cpu: "1",  memory: 1Gi }
  networkPolicyManagement: Managed      # default
  # networkPolicy: omitted -> controller applies its secure default (section 6)
  envVarsInjectionPolicy: Disallowed    # default; Allowed | Overrides
  volumeClaimTemplatesPolicy: Disallowed  # default; Allowed | Overrides
```

テンプレートを通じて作成された Sandbox（Warm Pool または Claim 経由）には、次のセキュアなデフォルト設定が適用されます。

- PodSpec で `automountServiceAccountToken` が設定されていない場合、コントローラーは `false` に設定します。
- `networkPolicyManagement: Managed`（デフォルト）の場合、コントローラーはテンプレートごとに**共有 NetworkPolicy を1つ**作成します。そのルールを編集すると、そのテンプレートから作成された既存および今後のすべての Sandbox に対する適用内容が変わります。
- テンプレートで許可されていない限り、Claim から環境変数やボリュームテンプレートを注入することはできません。

単独の `Sandbox` には、これらのデフォルト設定は適用されません。ユーザーが `Sandbox` オブジェクトを直接作成できる場合は、アドミッション制御（ValidatingAdmissionPolicy、Kyverno、Gatekeeper）を使用するか、`SandboxClaim` のみを対象とした RBAC を付与してください。

### SandboxWarmPool：事前に作成する容量

```yaml
apiVersion: extensions.agents.x-k8s.io/v1beta1
kind: SandboxWarmPool
metadata:
  name: python-gvisor-pool
  namespace: agents
spec:
  replicas: 10                 # default 1; scale subresource, so an HPA can own it
  sandboxTemplateRef:
    name: python-gvisor
  updateStrategy:
    type: OnReplenish          # default; Recreate replaces stale unclaimed Sandboxes at once
```

テンプレートの設計図が変わると、未 Claim の Sandbox は古くなります。`OnReplenish` では、古くなった Sandbox は Claim されるか削除される際にのみ置き換えられます。`Recreate` では、古くなった Sandbox を直ちに削除します。すでに Claim された Sandbox は所有権が Claim に移るため、変更されません。

### SandboxClaim：エージェントセッションが要求するもの

```yaml
apiVersion: extensions.agents.x-k8s.io/v1beta1
kind: SandboxClaim
metadata:
  name: session-7f3a
  namespace: agents
spec:
  warmPoolRef:
    name: python-gvisor-pool
  lifecycle:
    shutdownTime: "2026-10-13T12:00:00Z"
    shutdownPolicy: Delete       # Delete | DeleteForeground | Retain (default)
    ttlSecondsAfterFinished: 600
```

- Claim は、プールから Ready 状態の Sandbox を引き受けます。`--sandbox-claim-warm-candidate-grace-period`（デフォルト `2s`、v1.0.6 で追加）以内に Pod IP を報告するウォーム候補がない場合は、コールド作成に切り替わります。
- `spec.env` または `spec.volumeClaimTemplates` を設定すると、これらの値が Pod 作成前に必要となるため、必ずコールドスタートになります。
- `additionalPodMetadata` のラベルには、許可されたドメイン名（デフォルトは `sandbox.users.io`、`agent-sandbox-config` ConfigMap で変更可能）を使用する必要があります。
- `status.sandbox` は、紐付けられた Sandbox の `name`、`podIPs`、`serviceFQDN` を報告します。

---

## 5. EKS での分離：RuntimeClass の選択

Agent Sandbox はオーケストレーターです。その脅威モデルでは、`runtimeClassName` で選択した強化ランタイムの下で Pod を実行することで、コンテナエスケープを軽減するとしています。ユーザーが削除できないように、`SandboxTemplate` で設定するのが望ましい方法です。デフォルトの `runc` では、LLM が生成したコードは、同じノード上のほかのすべての Pod とノードのカーネルを共有します。

| EKS 上の選択肢 | 分離境界 | ノード要件 | 備考 |
|---------------|-------------------|-------------------|-------|
| `runc`（デフォルト） | Linux の Namespace と cgroup | 任意 | 共有ノード上の信頼できないコードには不十分 |
| gVisor（`runsc`） | ユーザー空間のアプリケーションカーネル | `runsc` と `containerd-shim-runsc-v1` をインストールし、containerd にハンドラー `runsc` を登録 | 通常の仮想化インスタンスで動作します。一部のシステムコールやワークロードの動作が異なるため、テストしてください |
| Kata Containers | Pod ごとの軽量 VM | ハードウェア仮想化：ベアメタル（`*.metal`）インスタンス、またはネスト仮想化対応インスタンス | これらの選択肢の中で最も強固な分離境界ですが、Pod ごとのオーバーヘッドは大きくなります |
| テナントごとの専用ノード | EC2 インスタンス | Taint、Toleration、ノードセレクター | gVisor または Kata と組み合わせ可能 |

EKS 固有の注意点：

- **EKS Auto Mode**：AMI の選択とコンテナランタイムの管理は AWS が担い、インスタンスには SSH でアクセスできないため、そこに `runsc` や Kata を追加することはできません。Sandbox 用ノードプールには、マネージドノードグループ、セルフマネージドノード、カスタム AMI またはユーザーデータを使う Karpenter を使用してください。
- **gVisor**：カスタム AMI または起動時にバイナリをインストールし、ランタイムハンドラーを登録します。AL2023 では、nodeadm の `NodeConfig` は `spec.containerd.config` にインライン TOML を指定できます。containerd 1.x は設定バージョン2（`plugins."io.containerd.grpc.v1.cri"`）を使い、2.x はバージョン3（`plugins."io.containerd.cri.v1.runtime"`）を使います。ランタイムの設定部分を書く前に、AMI 上で `containerd --version` を確認してください。
- **Kata とネスト仮想化**：EC2 では、`NestedVirtualization=enabled` の CPU オプションを使用して、M7i、M7i-flex、M8i、M8id、M8i-flex、C7i、C7i-flex、C8i、C8id、C8i-flex、R7i、R7iz、R8i、R8id、R8i-flex、X8i、I7i、I7ie でネスト仮想化（L1 として KVM または Hyper-V）がサポートされています。AWS は、パフォーマンスが重要なワークロードにはベアメタルを推奨しています。
  - Karpenter v1.13.0 以降では、`EC2NodeClass` に `spec.cpuOptions.nestedVirtualization: enabled` を指定でき、`nested-virtualization` を報告するインスタンスタイプに絞り込まれます。
  - マネージドノードグループについては、ユーザーから起動テンプレートの設定が尊重されるとの報告があったため、containers-roadmap の要望（[#2784](https://github.com/aws/containers-roadmap/issues/2784)）は2026年10月12日に対応完了としてクローズされました。利用する前に、テストノード上で確認してください（`grep -cE 'vmx|svm' /proc/cpuinfo`）。
- **Fargate** は各 Pod を独自の VM で実行しますが、VPC CNI は Fargate Pod に NetworkPolicy を適用できないため、テンプレートの管理対象 NetworkPolicy はそこで適用されません。Fargate を選ぶ前に、Fargate の考慮事項を確認してください。

Sandbox Pod がハンドラーのないノードに配置されないよう、準備済みノードに RuntimeClass を紐付けます。

```yaml
apiVersion: node.k8s.io/v1
kind: RuntimeClass
metadata:
  name: gvisor
handler: runsc
scheduling:
  nodeSelector:
    sandbox.example.com/runtime: gvisor
  tolerations:
  - key: sandbox.example.com/untrusted
    operator: Exists
    effect: NoSchedule
---
# Karpenter: a NodeClass for Kata nodes on nested-virtualization instances
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: kata-nested
spec:
  cpuOptions:
    nestedVirtualization: enabled   # Karpenter >= v1.13.0
  # amiSelectorTerms, role, subnetSelectorTerms, securityGroupSelectorTerms,
  # and user data that installs Kata are omitted here.
```

---

## 6. EKS のネットワーク

### 管理対象のデフォルトポリシーの動作

テンプレートで `networkPolicy` を指定せず、`Managed` モードを維持した場合、コントローラーは次のポリシーを生成します（v1.0.6 の `buildDefaultNetworkPolicySpec` に基づく）。

| 方向 | ルール |
|-----------|------|
| Ingress | Namespace `agent-sandbox-system` 内で `app: sandbox-router` のラベルが付いた Pod からのみ許可 |
| Egress（IPv4） | `0.0.0.0/0` を許可。ただし `10.0.0.0/8`、`172.16.0.0/12`、`192.168.0.0/16`、`169.254.0.0/16` を除く |
| Egress（IPv6） | `::/0` を許可。ただし `fc00::/7`、`fe80::/10` を除く |
| DNS | 許可されない。CoreDNS はプライベート IP を持ち、コードコメントでは内部 Service の探索を防ぐため意図的な設定だと説明されています |

EKS での影響：

1. **適用にはポリシーエンジンが必要です。** Amazon VPC CNI アドオンでネットワークポリシーを有効にします（バージョン1.21.0以降、`enableNetworkPolicy: "true"`）。Auto Mode では、`kube-system` の `amazon-vpc-cni` ConfigMap で `enable-network-policy-controller: "true"` を設定します。NodeClass の `networkPolicy` 設定は任意です。適用が有効でなければ、NetworkPolicy オブジェクトは存在しても何もブロックしません。
2. **デフォルトではパブリックホスト名を解決できません。** DNS を許可するか、Pod に別のリゾルバーを設定するまで、`pip install` や名前を使ったパブリック API の呼び出しは失敗します。
3. **プライベート範囲のリストは、VPC のアドレス計画を反映したものではありません。** デフォルト設定で何に到達できるかを確認してください。
   - RFC1918 の範囲外にある VPC CIDR（例：VPC CNI のカスタムネットワーキングで使用する `100.64.0.0/10` のセカンダリ CIDR）は、除外**されません**。
   - IPv4 クラスターでは、IMDS（`169.254.169.254`）と Route 53 Resolver（`169.254.169.253`）はブロックされます。これは意図した動作です。EKS Pod Identity Agent（`169.254.170.23`）もブロックされるため、デフォルトポリシーでは Pod Identity の認証情報は機能しません。
   - **IPv6 クラスター**では、VPC CNI は IPv4 ルールを無視し、IPv6 ルールのみを適用します。IMDS、Resolver、Pod Identity Agent の IPv6 アドレス（`fd00:ec2::254`、`fd00:ec2::253`、`fd00:ec2::23`）は `fc00::/7` に含まれるためブロックされます。一方、Pod とノードのアドレスは VPC の IPv6 CIDR から割り当てられるグローバルユニキャストアドレスであり、`::/0` ルールによって許可されます。
   - IPv6 クラスターでは、VPC CNI は Pod のプライマリインターフェイス（`eth0`）にのみポリシーを適用します。IPv4 Egress が有効な場合（`ENABLE_V4_EGRESS=true`）、IPv4 トラフィックはポリシーでフィルタリングされない追加のインターフェイス経由で送信されます。これには `169.254.169.254` や RFC1918 アドレスへのトラフィックも含まれます。不要であれば Sandbox ノードで IPv4 Egress を無効にし、IMDS のホップリミットを1にしてください。
   - VPC インターフェイスエンドポイントはプライベート IP を持つためブロックされます。AWS API を呼び出す場合、トラフィックは NAT 経由でパブリックエンドポイントに送信されます。
4. **クラスター内への直接接続はブロックされます。** Ingress で許可されるのはルーターのみです。そのため、クラスター内モードの SDK（Service DNS または Pod IP）を使うエージェント Pod が必要とする場合は、Namespace からの接続を許可する Ingress ルールを明示的に追加してください。

VPC が `10.0.0.0/16` と `100.64.0.0/16` の Pod CIDR を使う IPv4 クラスター向けのカスタムポリシーは、次のようになります。DNS は CoreDNS のみ許可し、エージェントの Namespace からの直接接続を許可し、パブリック Egress からすべての VPC 範囲を除外します。

```yaml
spec:
  networkPolicyManagement: Managed
  networkPolicy:
    ingress:
    - from:
      - namespaceSelector:
          matchLabels: { kubernetes.io/metadata.name: agent-sandbox-system }
        podSelector:
          matchLabels: { app: sandbox-router }
      - namespaceSelector:
          matchLabels: { kubernetes.io/metadata.name: agent-orchestrator }
      ports:
      - { protocol: TCP, port: 8888 }
    egress:
    - to:
      - namespaceSelector:
          matchLabels: { kubernetes.io/metadata.name: kube-system }
        podSelector:
          matchLabels: { k8s-app: kube-dns }
      ports:
      - { protocol: UDP, port: 53 }
      - { protocol: TCP, port: 53 }
    - to:
      - ipBlock:
          cidr: 0.0.0.0/0
          except: [10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16, 169.254.0.0/16, 100.64.0.0/10]
```

CoreDNS を許可すると、Sandbox から内部 Service 名を解決できるようになります。それが問題になる場合は DNS をブロックしたまま、明示的なリゾルバーを Pod に指定してください（`dnsPolicy: None` とし、Egress ルールで到達可能かつ管理下にあるリゾルバーを `dnsConfig.nameservers` に設定します）。FQDN 単位の Egress 許可リストには、その機能をサポートする CNI またはプロキシを使用してください。Kubernetes NetworkPolicy が照合するのは IP ブロックとセレクターのみです。VPC CNI では、すべてのポリシーを通じて CIDR ごとに最大24個のポート／プロトコルの組み合わせが数えられます。

### ルーターの公開

上流の SDK の例には、パブリッククラウドロードバランサーを経由してトラフィックを送る「Gateway mode」が含まれています。EKS ではデータプレーンをプライベートに保ってください。

| 呼び出し元 | 経路 |
|--------|------|
| 同じクラスター内のエージェント | SDK のクラスター内モードで Pod に直接接続（上記の Ingress ルールを追加）、またはポート8080の `sandbox-router-svc` ClusterIP Service |
| 開発者のノート PC または CI | SDK のトンネルモード（ルーター Service への `kubectl port-forward`） |
| ブラウザーまたは外部クライアント | CloudFront → CloudFront VPC origin → **internal** ALB → ルーター Service。internal ALB のセキュリティグループは、CloudFront VPC origin のセキュリティグループまたは CloudFront 管理プレフィックスリストからの接続のみを許可します。CloudFront 以外にインターネットに公開される経路上の要素はありません。 |

ルーターのデフォルトの Authorizer は `AllowAll` です。脅威モデルの説明によると、Authorizer を設定しない場合、`X-Sandbox-Pod-IP` 内のローカル IP リテラルとメタデータ IP リテラルを拒否することが、唯一の SSRF 対策です。クラスターの外部にルーターを公開する前に、スコープ付きトークン v2 認可を有効にしてください（Ed25519 を使用し、Sandbox UID、ポート、メソッド、パスにバインドされます。v2 では Pod IP の上書きが拒否されます）。また、ルーター自体は WebSocket のレート制限や接続数制限を行わないため、ALB または Envoy 層でそれらを適用してください。

---

## 7. IAM と認証情報

- `automountServiceAccountToken: false`（テンプレートのデフォルト）を維持してください。トークンを使って Kubernetes API に到達できるエージェントは、権限昇格を試みる可能性があります。
- デフォルトでは Sandbox Pod に AWS 認証情報を与えないでください。IPv4 クラスターでは管理対象ポリシーによって IMDS と Pod Identity Agent はすでにブロックされますが、IPv6 クラスターからの IPv4 Egress には当てはまりません（6節）。2つ目の防御策として、Sandbox ノードでは IMDSv2 を必須とし、ホップリミットを1にしてください。
- Sandbox から AWS を呼び出す必要がある場合は、可能な限り権限を絞ったロールを持つ専用 ServiceAccount を使用し、単一の Namespace に範囲を限定して、NetworkPolicy を意図的に変更してください（Pod Identity にはポート80の `169.254.170.23/32`、または IPv6 クラスターでは `fd00:ec2::23/128` が必要です。IRSA にはリージョナル STS エンドポイントが必要です）。これをポリシーの例外として記録してください。
- エンドユーザーには、各自の Namespace で `SandboxClaim` のみを対象とする RBAC を付与してください。`SandboxTemplate` と `SandboxWarmPool` はプラットフォームチームが管理します。

---

## 8. インストールとアップグレード

```bash
export VERSION=v1.0.6
# Core + extensions (recommended; works with Argo CD / Flux as plain manifests)
kubectl apply -f "https://github.com/kubernetes-sigs/agent-sandbox/releases/download/${VERSION}/sandbox-with-extensions.yaml"

kubectl get crd sandboxes.agents.x-k8s.io \
  sandboxclaims.extensions.agents.x-k8s.io \
  sandboxtemplates.extensions.agents.x-k8s.io \
  sandboxwarmpools.extensions.agents.x-k8s.io
kubectl -n agent-sandbox-system get deploy agent-sandbox-controller

# Optional router: apply the manifests from sandbox-router/deploy/ at the same tag,
# and pin the image to registry.k8s.io/agent-sandbox/sandbox-router-go:${VERSION}
```

- タグごとのリリースアセット：`sandbox.yaml`（コア）、`extensions.yaml`、`sandbox-with-extensions.yaml`。コントローラーとルーターのイメージは、対応する `v1.0.x` タグで `registry.k8s.io/agent-sandbox/` に公開されています。
- リポジトリには Helm Chart（`helm/`、v1.0.6 時点の Chart バージョンは0.1.2）があります。チェックアウトしたリポジトリからインストールします（`helm install agent-sandbox ./helm/`）。Chart リポジトリは公開されていません。
- **v0.5.0 より前のバージョンからアップグレードする場合**：v1.x への直接アップグレードはサポートされていません。v0.5.2 以降にアップグレードし、保存済みオブジェクトを `v1beta1` に移行して、すべての CRD の `status.storedVersions` に `v1beta1` のみが記載されていることを確認してから、アップグレードしてください。Helm ユーザーは `helm upgrade` の前に `helm/crds/` を適用します。
- v1.0.0 以降のその他の対応項目：
  - v1.0.0 では `agents.x-k8s.io/pod-name` アノテーションの書き込みを停止しました。`.metadata.name` を使用してください。
  - v1.0.2 ではルーターのマニフェストが `default` から `agent-sandbox-system` に移動し、Go の `Authorizer` インターフェースが変更されました。
  - v1.0.6 では63文字の名前制限が追加され、スコープ付きトークン v2 と `proxy.Lookup` の契約が変更されました。
- アンインストール：CRD を削除すると、クラスター内のすべての Sandbox、Claim、Template、Pool がカスケード削除されます。先に一覧を取得してください。

---

## 9. Python SDK の使用

```bash
pip install k8s-agent-sandbox==1.0.6
```

```python
from k8s_agent_sandbox import SandboxClient
from k8s_agent_sandbox.models import SandboxLocalTunnelConnectionConfig

# Tunnel mode: port-forward to sandbox-router-svc in agent-sandbox-system
client = SandboxClient(connection_config=SandboxLocalTunnelConnectionConfig())

sandbox = client.create_sandbox(warmpool="python-gvisor-pool", namespace="agents")
try:
    result = sandbox.commands.run("python -c 'print(2 + 2)'")
    print(result.stdout)
finally:
    sandbox.terminate()
```

- `create_sandbox` は、指定された Warm Pool を対象とする `SandboxClaim` を作成します。`env=` を渡すとコールドスタートになります。
- 再試行に安全なワークフローでは、安定した `claim_name` と `adopt_existing=True` を渡してください。すると `409 Conflict` の場合、既存の Claim を引き受けます。`shutdown_after_seconds` を設定すると有効期限が設定され、クライアントがクラッシュしても Sandbox が残り続けるのを防げます。
- その他の接続設定：`SandboxInClusterConnectionConfig`（レガシーランタイム。Pod IP を先に使用し、次にクラスター DNS を使用）、`SandboxdInClusterConnectionConfig`（v1.0.6 以降の `in-cluster-service` と `in-cluster-pod-ip` モード）、`SandboxDirectConnectionConfig`（明示的な URL、任意の mTLS）、asyncio 向けの `AsyncSandboxClient`。
- リポジトリには、LangChain、OpenAI Agents、Deep Agents、NVIDIA NeMo Gym、Gymnasium、Ray RLlib のサンプルに加えて、MCP サーバーとの統合例が含まれています。

---

## 10. 大規模運用

| 懸念事項 | 対応方法 |
|---------|-----------|
| Claim のレイテンシー | 需要に応じて Warm Pool のサイズを決めます。`launch_type`（warm または cold）別に `agent_sandbox_claim_controller_startup_latency_ms` を監視してください。IPAM の遅いクラスターでコールドフォールバックが増えたら、`--sandbox-claim-warm-candidate-grace-period` を長くします。 |
| Pool のサイズ | `agent_sandbox_warmpool_size`（Pool と Ready 状態別）と `agent_sandboxes` のゲージを監視します。Pool の scale サブリソースを使うと、HPA または KEDA から `replicas` を制御できます。 |
| API サーバーの負荷 | Claim と一斉補充が競合します。プロジェクトでは、APF `FlowSchema`／`PriorityLevelConfiguration` のマニフェストと、Helm Chart の `controller.*` で公開されるコントローラーフラグ（`--api-connections`、`--sandbox-warm-pool-replenish-delay`、書き込み遅延期間）がドキュメント化されています。 |
| ノードの集約 | Karpenter は、アイドル状態のウォーム Pod や実行中セッションを載せたノードを集約する可能性があります。セッション Pod にはテンプレートの Pod メタデータで `karpenter.sh/do-not-disrupt: "true"` を追加し、Sandbox ノードには別の NodePool を使用してください。 |
| サスペンドと再開 | `Suspended` は Pod を削除し、PVC を保持します。EBS ボリュームはアベイラビリティーゾーン単位のため、再開した Pod はボリュームと同じ AZ でスケジュールされる必要があります。その AZ に十分な容量を確保するか、再開の運用に合った StorageClass を使用してください。 |
| クリーンアップ | 必ず `shutdownTime`（または SDK の `shutdown_after_seconds`）と、Claim の `ttlSecondsAfterFinished` を設定してください。`Retain` では調査用にオブジェクトが残ります。 |
| リソースの不正利用 | テンプレートに requests と limits を設定し、各テナントの Namespace に `LimitRange` と `ResourceQuota` を設定してください。 |

---

## 11. 使用する場面

| 状況 | 推奨 |
|-----------|----------------|
| セッションごとに信頼できないコードを実行する、EKS 上のセルフホスト型エージェントプラットフォーム | テンプレート、gVisor または Kata ノード、プライベートルーターを備えた Agent Sandbox |
| 数千の短時間利用の分離環境が必要な RL または評価のロールアウト | Agent Sandbox のウォームプールを使い、プロジェクトのパフォーマンスチューニングガイドと APF ガイドに従う |
| 安定した名前を持つ、少数の長期間稼働する単一 Pod サービス | StatefulSet のほうがシンプルな場合があります。有効期限やサスペンドが必要になった段階で Agent Sandbox が役立ちます |
| コード実行用ランタイムとノードを運用したくない | マネージド型のコード実行サービス（例：Amazon Bedrock AgentCore Code Interpreter）を検討し、分離、ネットワーク、データレジデンシーのモデルを要件と比較する |

### 本番前チェックリスト

- [ ] リリースを固定（`v1.0.6`）し、アップグレード前に各リリースの対応項目を確認した
- [ ] すべてのテンプレートで `runtimeClassName` を設定し、RuntimeClass に準備済みノード向けの `scheduling` を指定した
- [ ] ユーザーに付与する RBAC は `SandboxClaim` のみとし、単独の `Sandbox` 作成は制限するか、アドミッションポリシーで検証している
- [ ] VPC CNI のネットワークポリシー適用を有効にし、プローブ用 Pod でテストした（DNS、IMDS、VPC CIDR、ほかの Sandbox）。IPv6 クラスターでは IPv4 Egress 経路も確認した
- [ ] Egress の例外で、RFC1918 以外の範囲と IPv6 範囲を含むすべての VPC CIDR を対象にした
- [ ] ルーターへの接続をプライベートに限定し、スコープ付きトークン v2 認可を有効にした
- [ ] すべての Claim に `shutdownTime` または SDK の有効期限を設定し、Namespace ごとにクォータを設定した
- [ ] コントローラーと Warm Pool のメトリクスを収集し、アラートを設定した

---

## 参考資料

- [kubernetes-sigs/agent-sandbox](https://github.com/kubernetes-sigs/agent-sandbox) と[ドキュメントサイト](https://agent-sandbox.sigs.k8s.io/docs/)
- [リリース v1.0.6](https://github.com/kubernetes-sigs/agent-sandbox/releases/tag/v1.0.6) · [リリース v1.0.0](https://github.com/kubernetes-sigs/agent-sandbox/releases/tag/v1.0.0) · [ロードマップ](https://github.com/kubernetes-sigs/agent-sandbox/blob/main/roadmap.md)
- [脅威モデル（v1.0.6）](https://github.com/kubernetes-sigs/agent-sandbox/blob/v1.0.6/docs/security/threat_model.md)
- [CRD 型：Sandbox](https://github.com/kubernetes-sigs/agent-sandbox/blob/v1.0.6/api/v1beta1/sandbox_types.go) · [拡張機能](https://github.com/kubernetes-sigs/agent-sandbox/tree/v1.0.6/extensions/api/v1beta1) · [デフォルト NetworkPolicy](https://github.com/kubernetes-sigs/agent-sandbox/blob/v1.0.6/extensions/controllers/sandboxtemplate_controller.go)
- [Python SDK README（v1.0.6）](https://github.com/kubernetes-sigs/agent-sandbox/blob/v1.0.6/clients/python/agentic-sandbox-client/README.md) · [メトリクス](https://github.com/kubernetes-sigs/agent-sandbox/blob/v1.0.6/docs/metrics.md)
- [Amazon EC2 のネスト仮想化](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/amazon-ec2-nested-virtualization.html)
- [Kubernetes ネットワークポリシーで Pod のトラフィックを制限する（Amazon EKS）](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)
- [gVisor のインストール](https://gvisor.dev/docs/user_guide/install/) · [Kata Containers](https://katacontainers.io/)
- 関連章：[EKS 上の Agentic AI Platform](03-agentic-ai-platform.md) · [LLM Gateway](08-llm-gateway.md) · [Pod Security Standards](../security/03-pod-security-standards.md)
