# Kyvernoによるポリシー管理

> **検証ベースライン**: Kyverno/CLI 1.19.1、Helm Chart 3.9.1。現行のリリースガイドでは、Kubernetes 1.33～1.35がテスト済みとされています。Chartが定める、より広いインストール制約は互換性を保証するものではありません。
> **最終更新日**: 2026年12月7日

KyvernoはKubernetesポリシーを評価し、明示的に構成された変更、生成、削除を実行します。以下の例は、実際のCLIとリリース済みのスキーマ／Chartを使ってローカルで検証しました。稼働中のクラスターへのインストール、アドミッション、ネットワーク分離、クリーンアップ、AWSとの統合は実行していません。

元の`ClusterPolicy`の例は、`policies.kyverno.io/v1`のCELポリシーに更新されています。公式の1.19移行ガイドでは、ClusterPolicy/Policy、CleanupPolicy、従来の`kyverno.io` PolicyExceptionは非推奨とされ、1.20での削除が予定されています。これらは1.19ですでに存在しないわけではありません。apiVersion文字列を置き換えるだけではなく、アップグレード前に移行してテストしてください。

## ラボ環境のセットアップ

### 必要なツール

対象のAPIサーバーがサポートするバージョンスキューの範囲内のkubectl、OCI対応のサポート対象Helmリリース、およびこのローカルテストで検証済みのKyverno 1.19.1 CLIを使用します。CLIに対応するOS／アーキテクチャのアーカイブを入手し、公開されているチェックサム／署名を検証してください。1.10.0のアーカイブを使い回したり、未検証のダウンロードをroot権限でのインストールにパイプしたりしないでください。

まずローカルファイルから始めてください。以下のポリシーはそれぞれ独立した例であり、すべてを一括適用するためのセットではありません。Podの例は`policy-lab`を対象とします。生成ポリシーでは、さらに明示的なラベルが必要です。これらのポリシー、namespaceラベル、Role、PolicyExceptionを変更できるユーザーを制限してください。これらのセレクターだけでは、RBACのセキュリティ境界にはなりません。

### Kyvernoのインストール

専用の`kyverno` namespaceを用意します。共有クラスターを変更する前に、選択したEKS/Kubernetesのバージョン、APIサーバーとWebhook間の接続性、DNS、アドミッションの失敗／タイムアウト時の動作、CRDのアップグレード手順を確認してください。コントローラーの認可にはKubernetesのServiceAccount/RBACを使用します。Kyvernoのインストール自体にAWS管理者ロールは必要ありません。

## Kyvernoの概要

### Kyvernoのアーキテクチャと仕組み

| コンポーネント | 役割 |
|---|---|
| アドミッションコントローラー | 該当するアドミッションリクエストへの対応、ポリシーの検証／変更、イメージチェック。すべてのGET/listリクエストが対象ではありません |
| バックグラウンドコントローラー | 生成、および明示的に有効化された既存リソースの変更処理 |
| レポートコントローラー | ポリシー結果の集約／レポート |
| クリーンアップコントローラー | スケジュールされた削除ポリシーと、許可されたクリーンアップ操作 |

検証ポリシーは、既存の非準拠リソースを削除したり修復したりしません。バックグラウンドレポート、既存リソースの変更、生成、スケジュールされた削除は、それぞれ権限の異なる別個の仕組みです。生成は非同期になる場合があり、namespaceの作成と、生成されたNetworkPolicyによる適用はアトミックな操作ではありません。

### KyvernoとOPA Gatekeeperの比較

現行のKyvernoポリシーは、YAML/JSONマニフェスト内でCELを使用します。従来のポリシーでは、パターンとJMESPathも使用されます。Kubernetesネイティブなパッケージングでも、ポリシー式を学ぶ必要がなくなるわけではありません。GatekeeperではConstraintTemplate/Constraintと、そのバージョンでサポートされているポリシーエンジンを使用し、アドミッション／監査／変更の機能はそれぞれ別に提供されます。必要な機能、式言語、ポリシーテスト、コントローラーの可用性、測定済みのワークロードへの影響を比較してください。従来の「簡単／複雑」「良好／非常に良好なパフォーマンス」という評価は、ベンチマークではなく、裏付けのない比較でした。

### 2026年10月の更新：アドミッションを超えたランタイム適用

[10月15日のCNCF記事](https://www.cncf.io/blog/2026/10/15/extending-kubernetes-policy-enforcement-to-runtime-security-for-ai-workloads/)で、Kyvernoの開発元であるNirmataは、アドミッション制御の限界について説明しています。アドミッション制御で答えられるのは「このspecは適切に見えるか」だけであり、実行中のワークロードがspecから逸脱しても検知できません（起動後に取得される第2段階のペイロードや、未承認の宛先への通信など）。また、eBPFとLinux Security Modules（LSM）を使用してカーネルレベルでポリシーを適用するオープンソース実装、**Nirmata Runtime for Kyverno**を紹介しています。この手法は、AIエージェントのような非決定的なワークロードのランタイムセキュリティを対象としています。これはこの章のアドミッション／バックグラウンドポリシーとは別のコンポーネントで、独自の権限が必要です。また、この記事はベンダーであるNirmataによる紹介です。採用する前に、機能の範囲とカーネル／プラットフォーム要件を確認してください。

### 2026年11月の更新：FalcoとKyvernoでランタイムアラートからマージリクエストへ

[11月30日のCNCF記事](https://www.cncf.io/blog/2026/11/30/from-runtime-alert-to-merge-request-an-ai-agent-that-mitigates-kubernetes-threats-with-falco-and-kyverno/)では、Falcoのランタイムアラートを緩和策の提案に変換するAIエージェントが紹介されています。Falcoが実行中のワークロードで不審な動作を検知すると、このエージェントはそれに対応するKyvernoポリシーの草案を作成し、変更を直接適用するのではなく、人間によるレビュー用のマージリクエストを開きます。これはコミュニティの執筆者によるアーキテクチャ解説であり、Kyvernoの機能ではありません。この章のアドミッション／バックグラウンドポリシーは、この仕組みの有無にかかわらず同じように動作します。また、自動生成されたポリシーにも、手書きのポリシーと同じレビューおよびテストが必要です。

## Kyvernoのインストール

### Helmを使用したインストール

以下を`kyverno-values.yaml`として保存します。これはレプリカ1つの**ラボ用**プロファイルです。ServiceMonitor CRDと、実際のnamespace／ラベルを選択するPrometheusのインストールがすでに必要です。例の`release: kube-prom`ラベルは、そのインストールのセレクターに置き換えるか、準備ができるまでServiceMonitorを無効にしてください。

```yaml
admissionController:
  replicas: 1
  serviceMonitor:
    enabled: true
    additionalLabels:
      release: kube-prom
backgroundController:
  replicas: 1
  serviceMonitor:
    enabled: true
    additionalLabels:
      release: kube-prom
cleanupController:
  replicas: 1
  serviceMonitor:
    enabled: true
    additionalLabels:
      release: kube-prom
reportsController:
  replicas: 1
  serviceMonitor:
    enabled: true
    additionalLabels:
      release: kube-prom
```

```bash
# Use an approved context; this changes real cluster resources.
: "${KUBE_CONTEXT:?Set the reviewed cluster context}"
helm repo add kyverno https://kyverno.github.io/kyverno/
helm repo update kyverno
helm template kyverno kyverno/kyverno --version 3.9.1 \
  --namespace kyverno --values kyverno-values.yaml > kyverno-rendered.yaml
# Inspect the render, CRD migration and webhook reachability before installation.
helm upgrade --install kyverno kyverno/kyverno --version 3.9.1 \
  --namespace kyverno --create-namespace --kube-context "$KUBE_CONTEXT" \
  --values kyverno-values.yaml
```

レンダリング結果には、4つのコントローラーDeploymentと4つのメトリクスServiceMonitorが含まれます。レプリカを増やす場合は、トポロジー、停止時の影響、リソースサイジング、Webhookの可用性を計画する必要があります。各コントローラー1レプリカはHA設計ではありません。Chartのバージョンラベルをアプリケーションのバージョンと解釈せず、現行Chartのデフォルトと、実際にレンダリングされたイメージタグを確認してください。

### YAMLマニフェストを使用したインストール

GitOpsでYAMLを管理する場合は、固定したバージョンのChartをレンダリングし、そのCRD、RBAC、証明書、フックを一式としてレビューしてください。レンダリング結果に対する単純な`kubectl apply`では、Helmのフック／アップグレードのセマンティクスは実行されません。古い1.10.0のinstall.yamlを新しいリリースに適用したり、同じコントローラーに複数の管理元を混在させたりしないでください。

## ポリシーの種類

### 1. 検証ポリシー

この独立した例を`require-limits.yaml`として保存します。**通常のコンテナとinitコンテナ**に、空でないCPU／メモリのlimitsがあることを確認します。Ephemeral containerはリソースのrequests/limitsを宣言できません。セキュリティチェックについては、以下で別途扱います。これはコンテナーごとに選択したポリシーであり、すべてのKubernetesワークロードが必ずこのリソース戦略を使うべきだという主張ではありません。

```yaml
apiVersion: policies.kyverno.io/v1
kind: ValidatingPolicy
metadata:
  name: require-container-limits
spec:
  validationActions:
  - Audit
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - pods
  matchConditions:
  - name: lab-only
    expression: object.metadata.namespace == 'policy-lab'
  validations:
  - expression: variables.containers.all(c, has(c.resources) && has(c.resources.limits) && ['cpu', 'memory'].all(k, k in c.resources.limits
      && string(c.resources.limits[k]) != ''))
    message: Normal and init containers need nonempty CPU and memory limits.
  variables:
  - name: containers
    expression: object.spec.containers + object.spec.?initContainers.orValue([])
```

`validationActions: [Audit]`は違反を記録しつつ、該当するアドミッションリクエストを許可します。[Deny]は、段階的な導入と影響のレビュー後にリクエストを拒否します。`Warn`を使えば、クライアントに警告を返せます。Webhookの`failurePolicy`は、評価／通信に失敗した場合の動作を定めるもので、別の設定です。オフラインCLIの失敗結果は、Auditポリシーが実際のリクエストを拒否したことの証明にはなりません。

### 2. 変更ポリシー

`add-default-label.yaml`として保存します。明示的に空の値が設定されている場合も含め、すでに存在する`environment`ラベルは保持されます。これはCEL ApplyConfigurationを使用しており、Kyverno内でHelm Go-templateの`if`/`hasKey`構文を使うものではありません。

```yaml
apiVersion: policies.kyverno.io/v1
kind: MutatingPolicy
metadata:
  name: add-default-label
spec:
  evaluation:
    mutateExisting:
      enabled: false
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - pods
  matchConditions:
  - name: lab-only
    expression: object.metadata.namespace == 'policy-lab'
  mutations:
  - patchType: ApplyConfiguration
    applyConfiguration:
      expression: |-
        has(object.metadata.labels) && 'environment' in object.metadata.labels
        ? Object{}
        : Object{metadata: Object.metadata{labels: {"environment": object.metadata.namespace}}}
```

この例では、既存リソースの変更を無効にしています。アドミッション時の変更は、条件に一致するCREATE/UPDATEリクエストに引き続き適用されます。JSONPatchを使う場合は、子キーを追加する前に、labelsのマップが存在しなければ作成する必要があります。また、JSON Pointerのパスでは`/`を`~1`にエスケープしてください。独立したポリシー同士の変更順序は保証されません。

### 3. 生成ポリシー

`generate-networkpolicy.yaml`として保存します。この例は、`training.example.com/managed: "true"`が設定された`policy-lab`という名前のNamespaceだけを対象とします。Namespaceオブジェクトでは、`metadata.namespace`や従来のnamespace除外リストではなく、**名前／ラベル**を照合してください。

```yaml
apiVersion: policies.kyverno.io/v1
kind: GeneratingPolicy
metadata:
  name: generate-lab-networkpolicy
spec:
  evaluation:
    synchronize:
      enabled: false
    generateExisting:
      enabled: false
    orphanDownstreamOnPolicyDelete:
      enabled: true
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - namespaces
  matchConditions:
  - name: approved-lab-namespace
    expression: object.metadata.name == 'policy-lab' && object.metadata.?labels['training.example.com/managed'].orValue('')
      == 'true'
  generate:
  - expression: |-
      generator.Apply(object.metadata.name, [{
        "apiVersion": dyn("networking.k8s.io/v1"),
        "kind": dyn("NetworkPolicy"),
        "metadata": dyn({"name": "lab-default-deny", "namespace": object.metadata.name}),
        "spec": dyn({"podSelector": {}, "policyTypes": ["Ingress", "Egress"]})
      }])
```

ワークロードがこのnamespaceに依存する前に、必要なDNS／API／アプリケーションの許可ルールを用意してください。Kubernetes NetworkPolicyによる分離には、それを適用するCNIが必要です。その他の許可ポリシーは追加で適用され、host-networkの動作も考慮する必要があります。ローカルで生成したマニフェストは、通信がブロックされた証拠にはなりません。

ここでは同期と既存リソースの生成を無効にしています。このポリシーをインストールしたときに、既存のNamespaceが自動的に補完されることはありません。後から条件に一致するトリガーを使うか、この設定を変更する前に既存リソースの生成を有効にすることを明示的に検討してください。同期を有効にした場合、下流リソースのライフサイクルは、データかクローン元か、トリガーの変更内容、`orphanDownstreamOnPolicyDelete`の設定に依存します。これはあらゆる状況に使えるバックアップ／ロールバックの仕組みではありません。Secretの共有には、すべての新しいnamespaceへのコピーではなく、明示的なソース／ターゲットの許可リストと、RBAC／認証情報のライフサイクルのレビューが必要です。

### 4. スケジュールされた削除

`DeletingPolicy`は`spec.schedule`とCEL条件を使用します。検証とは別の機能で、validationActionsのAuditスイッチはありません。クリーンアップコントローラーには、明示的な削除権限が必要です。対象を狭く限定したnamespace／オブジェクトラベルと、明確な経過時間／ステータスの保持要件を設定し、スケジュールを有効にする前に対象候補を確認して、復旧をテストしてください。任意のクイズ例が対象とするのは、マークされた完了済みPodです。「24時間より古い」という意味ではなく、ここではスケジュールされた削除は実行していません。

## EKSでのKyvernoのユースケース

### EKSとKyvernoの統合アーキテクチャ

EKSのAPIサーバーは、構成済みのKubernetesネットワーク／RBAC経路を使って、一致するアドミッションWebhookを呼び出します。CloudWatchへのエクスポートは、独自のIAMと保持期間設定を持つ、別途構成されたコレクター／統合です。Kyvernoをインストールしても、すべてのPolicyReportが自動的にCloudWatchへ送信されるわけではありません。Secretを含む可能性のあるアドミッションペイロードをそのまま出力しないでください。

### 1. セキュリティ強化

#### 特権コンテナの防止

`privileged`が指定されていない場合はfalseとして扱われます。このチェックは通常のコンテナ、initコンテナ、ephemeral containerを対象とします。`pods/ephemeralcontainers`との照合を宣言しても、対象環境でライブアドミッション／サブリソースのテストが必要です。

```yaml
apiVersion: policies.kyverno.io/v1
kind: ValidatingPolicy
metadata:
  name: disallow-privileged
spec:
  validationActions:
  - Audit
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - pods
      - pods/ephemeralcontainers
  matchConditions:
  - name: lab-only
    expression: object.metadata.namespace == 'policy-lab'
  validations:
  - expression: variables.containers.all(c, !c.?securityContext.privileged.orValue(false))
    message: Privileged normal, init and ephemeral containers are not allowed.
  variables:
  - name: containers
    expression: object.spec.containers + object.spec.?initContainers.orValue([]) + object.spec.?ephemeralContainers.orValue([])
```

#### rootユーザーでの実行防止

このポリシーは、コンテナ単位の設定かPodレベルのデフォルトを使い、実効値としての`runAsNonRoot`を必須にし、実効UIDとして明示的な0を拒否します。これは宣言内容を検証するものです。実行時にはkubelet／イメージの動作も関係します。

```yaml
apiVersion: policies.kyverno.io/v1
kind: ValidatingPolicy
metadata:
  name: require-non-root
spec:
  validationActions:
  - Audit
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - pods
      - pods/ephemeralcontainers
  matchConditions:
  - name: lab-only
    expression: object.metadata.namespace == 'policy-lab'
  validations:
  - expression: variables.containers.all(c, c.?securityContext.runAsNonRoot.orValue(object.spec.?securityContext.runAsNonRoot.orValue(false))
      && c.?securityContext.runAsUser.orValue(object.spec.?securityContext.runAsUser.orValue(-1)) != 0)
    message: Use effective runAsNonRoot=true and do not select UID 0.
  variables:
  - name: containers
    expression: object.spec.containers + object.spec.?initContainers.orValue([]) + object.spec.?ephemeralContainers.orValue([])
```

### 2. コスト最適化

#### リソース制限の設定

`default-resources.yaml`として保存します。このCREATEのみを対象とする例は、通常の更新時に実行中のPodリソースを変更せず、通常のコンテナにrequestsもlimitsも**存在しない場合だけ**デフォルト値を設定します。ワークロードのサイジングを上書きしたり、既存の小さいlimitより大きいrequestを設定したりせず、既存の完全な設定と部分的な設定を保持します。部分的な設定は別途レビューしてください。すべての未設定フィールドを補完するものではなく、init／ephemeralリソースにもデフォルトを設定しません。

```yaml
apiVersion: policies.kyverno.io/v1
kind: MutatingPolicy
metadata:
  name: default-unset-resources
spec:
  evaluation:
    mutateExisting:
      enabled: false
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      resources:
      - pods
  matchConditions:
  - name: lab-only
    expression: object.metadata.namespace == 'policy-lab'
  mutations:
  - patchType: ApplyConfiguration
    applyConfiguration:
      expression: |-
        Object{spec: Object.spec{containers: object.spec.containers.map(c,
          (!has(c.resources) || ((!has(c.resources.requests) || c.resources.requests.size() == 0) &&
            (!has(c.resources.limits) || c.resources.limits.size() == 0)))
          ? Object.spec.containers{name: c.name, resources: Object.spec.containers.resources{
              requests: {"cpu": "250m", "memory": "256Mi"},
              limits: {"cpu": "500m", "memory": "512Mi"}
            }}
          : Object.spec.containers{name: c.name}
        )}}
```

#### 特定のインスタンスタイプの強制

元のインスタンス名は許可リストの例であり、現行の推奨ではありません。明示的なnodeSelectorは、スケジューリングに必須の制約です。このアドミッション専用のCREATEポリシーは、指定されたnodeNameを拒否します。スケジュール済みPodには正当にnodeNameが設定されるため、バックグラウンドスキャンは無効にしています。ノードラベルへの信頼、スケジューラー／バインド権限、利用可能な容量は別途考慮してください。宣言内容のチェックだけでは、PodのバインドやNodeの変更を許可されたプリンシパルによる配置を保証できません。

```yaml
apiVersion: policies.kyverno.io/v1
kind: ValidatingPolicy
metadata:
  name: approved-node-selector
spec:
  validationActions:
  - Audit
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      resources:
      - pods
  matchConditions:
  - name: lab-only
    expression: object.metadata.namespace == 'policy-lab'
  validations:
  - expression: object.spec.?nodeName.orValue('') == '' && object.spec.?nodeSelector['node.kubernetes.io/instance-type'].orValue('')
      in ['m5.large', 'c5.large', 'r5.large']
    message: Use an approved instance-type nodeSelector and do not bypass the scheduler with nodeName.
  evaluation:
    background:
      enabled: false
```

### 3. コンプライアンス

#### PodDisruptionBudgetの自動生成

このオプトイン形式のDeployment例では、希望レプリカ数が少なくとも2つである必要があります。また、存在しない可能性があるトップレベルのappラベルではなく、matchExpressionsを含む**spec.selector全体**をコピーします。レプリカが2つReadyであることを保証するものではありません。この静的なラボ用予算については、特に同期を無効にしている場合、スケール変更やセレクター変更後に別途、所有権とレビューの方針を決めてください。PDBが制限するのは、条件を満たす自発的な退避であり、すべてのロールアウトや非自発的な障害ではありません。

```yaml
apiVersion: policies.kyverno.io/v1
kind: GeneratingPolicy
metadata:
  name: generate-lab-pdb
spec:
  evaluation:
    synchronize:
      enabled: false
    generateExisting:
      enabled: false
    orphanDownstreamOnPolicyDelete:
      enabled: true
  matchConstraints:
    resourceRules:
    - apiGroups:
      - apps
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - deployments
  matchConditions:
  - name: approved-deployment
    expression: object.metadata.namespace == 'policy-lab' && object.metadata.?labels['training.example.com/managed'].orValue('')
      == 'true' && object.spec.?replicas.orValue(1) >= 2
  generate:
  - expression: |-
      generator.Apply(object.metadata.namespace, [{
        "apiVersion": dyn("policy/v1"), "kind": dyn("PodDisruptionBudget"),
        "metadata": dyn({"name": object.metadata.name + "-pdb", "namespace": object.metadata.namespace}),
        "spec": dyn({"minAvailable": 1, "selector": object.spec.selector})
      }])
```

バックグラウンドコントローラーには、生成対象のリソースを実際に作成する権限が必要です。レンダリングされた`kyverno`リリースに対し、以下の追加namespace Role/Bindingは、PDBに限定した権限付与の例です。Chartにはすでに他のコントローラー権限が含まれています。これをコントローラーの実効RBACポリシー全体と呼ばないでください。ServiceAccount名をレンダリング結果に合わせ、対象クラスターで認可を確認してください。

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: kyverno-lab-pdb-writer
  namespace: policy-lab
rules:
- apiGroups:
  - policy
  resources:
  - poddisruptionbudgets
  verbs:
  - get
  - list
  - watch
  - create
  - update
  - patch
  - delete
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: kyverno-lab-pdb-writer
  namespace: policy-lab
subjects:
- kind: ServiceAccount
  name: kyverno-background-controller
  namespace: kyverno
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: kyverno-lab-pdb-writer
```

#### Namespace ResourceQuotaの自動生成

同様に、Namespaceの明示的なオプトインを適用します。クォータ値はラボ用のポリシーであり、AWSの予算やコスト上限ではありません。有効にする前に、ワークロードのrequests、initコンテナ、limits、既存のクォータを考慮してください。

```yaml
apiVersion: policies.kyverno.io/v1
kind: GeneratingPolicy
metadata:
  name: generate-lab-quota
spec:
  evaluation:
    synchronize:
      enabled: false
    generateExisting:
      enabled: false
    orphanDownstreamOnPolicyDelete:
      enabled: true
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - namespaces
  matchConditions:
  - name: approved-lab-namespace
    expression: object.metadata.name == 'policy-lab' && object.metadata.?labels['training.example.com/managed'].orValue('')
      == 'true'
  generate:
  - expression: |-
      generator.Apply(object.metadata.name, [{
        "apiVersion": dyn("v1"), "kind": dyn("ResourceQuota"),
        "metadata": dyn({"name": "lab-resource-quota", "namespace": object.metadata.name}),
        "spec": dyn({"hard": {"requests.cpu": "10", "requests.memory": "10Gi",
          "limits.cpu": "20", "limits.memory": "20Gi", "pods": "50"}})
      }])
```

## ポリシーのテストと検証

### ポリシー適用のワークフロー

ポリシーの所有者と適用範囲を確認し、ローカルで正常／異常／スキップのケースをテストして、生成／変更されたオブジェクトを確認してから、ライブアドミッションとコントローラーの権限を段階的に導入してください。Auditは検証アクションです。変更、生成、削除を無害にするものではありません。Podコントローラーの自動生成と、ネイティブのValidatingAdmissionPolicy/MutatingAdmissionPolicyの生成は、互換性上の制約を持つ別々のオプトイン機能です。すべてのコントローラーテンプレートが対象だと決めつけず、生成されたポリシーのステータスを確認してください。

### ポリシーのシミュレーション

`policy-lab-tests/`を作成し、以下の4つのファイルをそこに保存します。このテストでは意図的に`missing-label`の違反を期待しています。テストスイートの合格は、期待した結果と一致したことを意味するのであり、すべての入力が準拠していたことを意味するのではありません。

`require-team.yaml`：

```yaml
apiVersion: policies.kyverno.io/v1
kind: ValidatingPolicy
metadata:
  name: require-team
spec:
  validationActions:
  - Audit
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      operations:
      - CREATE
      - UPDATE
      resources:
      - pods
  matchConditions:
  - name: lab-only
    expression: object.metadata.namespace == 'policy-lab'
  validations:
  - expression: object.metadata.?labels.team.orValue('') != ''
    message: A nonempty team label is required.
```

`pod.yaml`（ローカルのフィクスチャ。イメージはpullされません）：

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: good
  namespace: policy-lab
  labels:
    team: platform
spec:
  containers:
  - name: app
    image: registry.example.com/app:fixture
```

`pod-missing.yaml`：

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: missing-label
  namespace: policy-lab
spec:
  containers:
  - name: app
    image: registry.example.com/app:fixture
```

`kyverno-test.yaml`：

```yaml
apiVersion: cli.kyverno.io/v1alpha1
kind: Test
metadata:
  name: team-label-local-test
policies:
- require-team.yaml
resources:
- pod.yaml
- pod-missing.yaml
results:
- policy: require-team
  kind: Pod
  resources:
  - good
  result: pass
- policy: require-team
  kind: Pod
  resources:
  - missing-label
  result: fail
```

```bash
kyverno version
kyverno test ./policy-lab-tests --require-tests --warnings-as-errors
# Offline evaluation; this does not install a policy or modify cluster resources:
kyverno apply ./policy-lab-tests/require-team.yaml \
  --resource ./policy-lab-tests/pod-missing.yaml \
  --continue-on-error=false --warn-no-pass --warn-exit-code 2
# For mutation/generation, --output takes a file/directory path, not a format name:
kyverno apply add-default-label.yaml --resource ./policy-lab-tests/pod.yaml --output ./mutated/
```

### ポリシーの検証

`kyverno test`はテストマニフェストを含むディレクトリを受け取り、`kyverno apply`は指定されたリソースに対してポリシーを評価します。`--cluster`は選択したクラスターからリソースを読み取って評価します。ポリシーをインストールするコマンドではありません。レビュー済みのポリシーをインストールするにはkubectl/GitOpsを使い、クラスターを変更します。固定したバージョンのCLIヘルプを参照してください。汎用的な`kyverno validate`や`kyverno create disallow-latest-tag`の手順は、テスト済みのインターフェースではありません。サポート対象のKyvernoヘルパーリソースに対する`create`コマンドは存在します。

## ポリシーの監視とレポート

### ポリシーレポート

デフォルトのプロファイルでは、Policy WGの`PolicyReport`/`ClusterPolicyReport` APIを使用します。PolicyReportはnamespace単位です。ClusterPolicyReportはクラスター範囲のリソースを対象とし、単に全namespaceをまとめたものではありません。レポートの構成と、サポートされるルールの種類が重要です。バックグラウンドスキャンは検証結果をレポートしますが、既存オブジェクトを遡って拒否、変更、削除するものではありません。バックグラウンドスキャンが無効でも、既存オブジェクトは更新時に、条件に一致するアドミッションチェックの対象となります。

以下は**スキーマを示す合成例**であり、クラスターから収集したレポートではありません。結果では`resource`/`status`ではなく`resources`と`result`を使用します。タイムスタンプを指定する場合は、秒／ナノ秒を整数で指定します。サマリーの件数はエントリーと一致している必要があります。

```yaml
apiVersion: wgpolicyk8s.io/v1alpha2
kind: PolicyReport
metadata:
  name: example-report
  namespace: policy-lab
summary:
  pass: 1
  fail: 1
  warn: 0
  error: 0
  skip: 0
results:
- policy: require-team
  source: kyverno
  resources:
  - apiVersion: v1
    kind: Pod
    name: good
    namespace: policy-lab
  result: pass
- policy: require-team
  source: kyverno
  resources:
  - apiVersion: v1
    kind: Pod
    name: missing-label
    namespace: policy-lab
  result: fail
  message: A nonempty team label is required.
```

実際のレポートは`kubectl get policyreports -n policy-lab`と`kubectl get clusterpolicyreports`で確認してください。Reports Server/OpenReportsは別途インストール／構成するオプション機能です。バックエンドがあると決めつける前に、APIが実際にインストールされていることを確認してください。

### Prometheusメトリクス

上記のテスト済みの値を使い、Chartが作成するメトリクスServiceと、コントローラーごとのServiceMonitorを使用してください。Serviceのポート名は8000番の`metrics-port`で、セレクターにはコンポーネント／インスタンス／part-ofを使用します。`app: kyverno`ではありません。レンダリング結果ではこれらは`kyverno`に配置され、`namespaceSelector.matchNames: [kyverno]`が設定されます。Prometheusがそれらのモニターとnamespaceを選択する必要があります。リソースが存在しても、スクレイピングやCloudWatchへのエクスポートが行われている証拠にはなりません。

## ベストプラクティス

### 1. 段階的なロールアウト

新しい検証はAuditで段階的に導入し、実際のレポートと例外を確認してから、適切な場合にDenyを選択してください。Webhookのfailure policy、タイムアウト、レプリカの可用性、緊急時の復旧手順を確認してください。生成、既存リソースの変更、破壊的な削除については、個別にレビューしてください。

### 2. 例外の取り扱い

狭く設定されたmatchConstraints/matchConditionsは、無制限の免除と同じではありません。namespaceの適用範囲、名前、種類、アドミッションでのユーザー情報の可用性を確認してください。ユーザー／ロール情報に依存する従来のルールは、バックグラウンドスキャンで評価できると決めつけないでください。CEL PolicyExceptionは`policies.kyverno.io/v1`を使い、policyRefs/matchConditionsを明示し、必要に応じてexpiresAtを設定します。作成できるユーザーを制限し、インストール環境／構成でサポートされていることを確認してください。例外は認可に関わるオブジェクトであり、すべてのアプリケーションチームに与えるべきアドミッションのバイパス手段ではありません。

### 3. ポリシーの構成

バージョン管理された検証、変更、生成、削除のポリシーを、テストと所有者の情報とともに管理してください。従来のClusterPolicyにおけるパターン／JMESPathはCELとは異なります。出力を比較しながら、ルールごとに移行してください。イメージ署名検証は、現行APIでは`ImageValidatingPolicy`を使用します。アテスター／レジストリ／信頼に関する前提条件は、[イメージセキュリティガイド](./07-image-security.md)を参照してください。署名検証は、脆弱性スキャンでも、あらゆるイメージを対象にした包括的なレジストリ許可リストでもありません。

## 結論

ローカル検証では、実際のKyverno 1.19.1によるポリシー評価と出力保持、リリース済みAPIスキーマ、Chartのレンダリングを確認しました。ライブ環境でのWebhookの順序／自動生成、コントローラーのRBAC、ネットワーク、イメージの信頼、破壊的なライフサイクル操作は実行していません。これらは、デプロイ時に引き続き受け入れ確認が必要です。

- [Kyvernoのリリースとテスト済みKubernetesバージョン](https://kyverno.io/docs/installation/releases/)
- [インストールとコントローラーの役割](https://kyverno.io/docs/installation/installation/)
- [CELへの移行](https://kyverno.io/docs/guides/migration-to-cel/)
- [ValidatingPolicy](https://kyverno.io/docs/policy-types/validating-policy/)
- [MutatingPolicy](https://kyverno.io/docs/policy-types/mutating-policy/)
- [GeneratingPolicy](https://kyverno.io/docs/policy-types/generating-policy/)
- [DeletingPolicy](https://kyverno.io/docs/policy-types/deleting-policy/)
- [Kyverno CLI](https://kyverno.io/docs/kyverno-cli/reference/kyverno/)

## クイズ

[Kyvernoポリシー管理クイズ](../quizzes/security/01-kyverno-policy-management-quiz.md)に挑戦してください。
