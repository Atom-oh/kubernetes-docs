# Kubernetesの拡張

> **確認済みの上流Kubernetesバージョン**: Kubernetes 1.35、1.36、1.37
> **最終更新日**: 2026年12月19日

Kubernetesは拡張性を念頭に設計されたプラットフォームであり、さまざまな方法で機能を拡張できます。この章では、Kubernetesを拡張するさまざまな方法と、Amazon EKSで拡張機能を活用する方法について説明します。

## 目次
1. [Kubernetesの拡張の概要](#kubernetes-extension-overview)
2. [カスタムリソース](#custom-resources)
3. [Operatorパターン](#operator-pattern)
4. [Admission Controller](#admission-controllers)
5. [API Serverの拡張](#api-server-extensions)
6. [Schedulerの拡張](#scheduler-extensions)
7. [Cloud Controller Manager](#cloud-controller-manager)
8. [CSI（Container Storage Interface）](#csi-container-storage-interface)
9. [CNI（Container Network Interface）](#cni-container-network-interface)
10. [Device Plugin](#device-plugins)
11. [Amazon EKSの拡張機能](#extension-features-in-amazon-eks)
12. [ベストプラクティス](#best-practices)
13. [まとめ](#conclusion)

## Kubernetesの拡張の概要

Kubernetesには、基本機能を拡張・カスタマイズするためのさまざまな拡張ポイントが用意されています。主な拡張ポイントは次のとおりです。

1. **カスタムリソース**: 新しいAPIオブジェクト型を定義する
2. **Operator**: カスタムリソースとコントローラーを組み合わせて複雑なアプリケーションを管理する
3. **Admission Controller**: APIリクエストを傍受し、変更または検証する
4. **API Serverの拡張**: API Serverに新しいエンドポイントを追加する
5. **Schedulerの拡張**: Podのスケジューリングロジックをカスタマイズする
6. **Cloud Controller Manager**: クラウドプロバイダー固有の機能を統合する
7. **CSI（Container Storage Interface）**: ストレージシステムを統合する
8. **CNI（Container Network Interface）**: ネットワークソリューションを統合する
9. **Device Plugin**: 特殊なハードウェアを統合する

次の図は、Kubernetesの主な拡張ポイントを示しています。

![カスタムリソース、Admission Controller、API Serverの拡張、Operator、Cloud Controller Manager、Schedulerの拡張のハブとしてAPI Serverを示すアーキテクチャ図。ノードはCSIドライバー、CNIプラグイン、Device Pluginによって拡張されている。](../.gitbook/assets/en-core-11-extending-kubernetes-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-11-extending-kubernetes-0.html)

### 拡張方法の選択

適切な拡張方法を選ぶ際に考慮する点は次のとおりです。

1. **ユースケース**: 拡張したい機能の種類
2. **複雑さ**: 実装と保守の複雑さ
3. **パフォーマンスへの影響**: 拡張機能がクラスターのパフォーマンスに与える影響
4. **アップグレード互換性**: Kubernetesのバージョンアップグレードとの互換性
5. **コミュニティサポート**: 拡張方法に対するコミュニティサポートの程度

## カスタムリソース

カスタムリソースは、新しいオブジェクト型を定義してKubernetes APIを拡張する方法です。

次の図は、カスタムリソースの仕組みを示しています。

![ユーザーがCustomResourceDefinitionとカスタムリソースインスタンスを作成する様子を示すアーキテクチャ図。CRDがSchemaを定義して登録し、API Serverが結果のインスタンスを検証してetcdに保存する。](../.gitbook/assets/en-core-11-extending-kubernetes-1.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-11-extending-kubernetes-1.html)

### Custom Resource Definition（CRD）

CRDは、新しいリソース型を定義する最も簡単な方法です。

```yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: backups.example.com
spec:
  group: example.com
  names:
    kind: Backup
    listKind: BackupList
    plural: backups
    singular: backup
    shortNames:
    - bk
  scope: Namespaced
  versions:
  - name: v1
    served: true
    storage: true
    schema:
      openAPIV3Schema:
        type: object
        properties:
          spec:
            type: object
            properties:
              source:
                type: string
              destination:
                type: string
              schedule:
                type: string
            required:
            - source
            - destination
          status:
            type: object
            properties:
              phase:
                type: string
              lastBackupTime:
                type: string
                format: date-time
    subresources:
      status: {}
    additionalPrinterColumns:
    - name: Status
      type: string
      jsonPath: .status.phase
    - name: Age
      type: date
      jsonPath: .metadata.creationTimestamp
```

上記の例では、`Backup`という新しいリソース型を定義し、そのリソースのSchemaと追加の表示列を指定しています。

### カスタムリソースインスタンスの作成

CRDのEstablished条件がtrueになった後で、インスタンスを作成します。CRDはデータを保存・検証しますが、コントローラーがなければバックアップを実行しません。

```yaml
apiVersion: example.com/v1
kind: Backup
metadata:
  name: daily-backup
spec:
  source: /data
  destination: s3://my-bucket/backups
  schedule: "0 0 * * *"
```

### カスタムリソースの検証

CRDのOpenAPI v3 Schemaを使用して、カスタムリソースを検証できます。

```yaml
openAPIV3Schema:
  type: object
  properties:
    spec:
      type: object
      properties:
        replicas:
          type: integer
          minimum: 1
          maximum: 10
        image:
          type: string
          minLength: 1
      required:
      - replicas
      - image
```

上記の例では、`replicas`フィールドは1から10までの整数でなければならず、`image`フィールドは空であってはなりません。イメージの利用可能性と署名の検査には、別途ポリシーが必要です。

### バージョン管理

CRDは、APIの進化に対応できるよう複数のバージョンをサポートしています。

```yaml
versions:
- name: v1alpha1
  served: true
  storage: false
- name: v1beta1
  served: true
  storage: false
- name: v1
  served: true
  storage: true
```

上記の例では、`v1alpha1`、`v1beta1`、`v1`の3つのバージョンが提供され、新しい書き込みには`v1`が使われます。これは`versions`の断片です。各バージョンに構造化Schemaを含めてください。既存オブジェクトは自動的に書き換えられません。古い`storedVersions`のエントリーを削除する前に、ストレージを移行してください。

### Conversion Webhook

Conversion Webhookを使用して、異なるバージョン間の変換を処理できます。

```yaml
# Merge this spec fragment into the complete CRD above.
spec:
  conversion:
    strategy: Webhook
    webhook:
      clientConfig:
        service:
          namespace: default
          name: example-conversion-webhook
          path: /convert
        caBundle: <base64-encoded-ca-cert>
      conversionReviewVersions:
      - v1
```

## Operatorパターン

Operatorパターンは、カスタムリソースとコントローラーを組み合わせて、複雑なアプリケーションの運用知識を自動化する方法です。

次の図は、Operatorパターンの仕組みを示しています。

![Operatorパターンのアーキテクチャ図。ユーザーがKubernetes API Serverを介してetcdに保存されるカスタムリソースを作成し、Operatorのコントローラーがそれを監視して状態を確認し、実行するアクションを決定してKubernetesリソースに対して実行し、カスタムリソースの状態を更新する。](../.gitbook/assets/en-core-11-extending-kubernetes-2.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-11-extending-kubernetes-2.html)

### Operatorの概念

Operatorは次のコンポーネントで構成されます。

1. **Custom Resource Definition（CRD）**: 管理対象リソースのSchemaを定義する
2. **コントローラー**: カスタムリソースを監視し、望ましい状態に収束させるロジック
3. **Kubernetes APIクライアント**: Kubernetes APIとやり取りするクライアント

### Operatorの例

データベースOperatorの例:

```yaml
# Custom Resource Definition
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: databases.example.com
spec:
  group: example.com
  names:
    kind: Database
    listKind: DatabaseList
    plural: databases
    singular: database
    shortNames:
    - db
  scope: Namespaced
  versions:
  - name: v1
    served: true
    storage: true
    schema:
      openAPIV3Schema:
        type: object
        properties:
          spec:
            type: object
            properties:
              engine:
                type: string
                enum:
                - mysql
                - postgresql
              version:
                type: string
              storageSize:
                type: string
              replicas:
                type: integer
                minimum: 1
            required:
            - engine
            - version
            - storageSize
          status:
            type: object
            properties:
              phase:
                type: string
              endpoint:
                type: string
    subresources:
      status: {}
```

```yaml
# Database Instance
apiVersion: example.com/v1
kind: Database
metadata:
  name: my-db
spec:
  engine: postgresql
  version: "17"
  storageSize: 10Gi
  replicas: 3
```

### Operator開発ツール

Operatorの開発に使うツール:

1. **Operator SDK**: Go、Ansible、またはHelmを使ってOperatorを開発する
2. **KUDO（Kubernetes Universal Declarative Operator）**: 宣言型でOperatorを開発する
3. **Kubebuilder**: GoベースのOperator開発フレームワーク
4. **Metacontroller**: WebhookベースのOperator開発ツール

#### Operator SDKの例

Operator SDKを使用してOperatorを作成します。

```bash
: "${OPERATOR_IMAGE:?Set a registry image tag or digest you control}"
# Install a reviewed supported Operator SDK release and verify its checksum first.

# Create new operator project
operator-sdk init --domain example.com --repo github.com/example/database-operator

# Create API
operator-sdk create api --group database --version v1 --kind Database --resource --controller

# Implement controller (main.go, controllers/database_controller.go, etc.)

# Build and deploy operator
make docker-build docker-push IMG="$OPERATOR_IMAGE"
make deploy IMG="$OPERATOR_IMAGE"
```

### 人気のOperator

人気のあるオープンソースOperator:

1. **Prometheus Operator**: Prometheus監視スタックを管理する
2. **Elasticsearch Operator**: Elasticsearchクラスターを管理する
3. **CoreOS etcd Operator（アーカイブ済み）**: etcd自動化の歴史的な例。現在のインストール方法としては推奨されません。
4. **PostgreSQL Operator**: PostgreSQLデータベースを管理する
5. **OpenTelemetry Operator**: Jaeger v2をデプロイする。以前のJaeger Operatorがサポートするのは、提供終了となったJaeger v1のみです。
6. **Strimzi Kafka Operator**: Apache Kafkaクラスターを管理する
7. **Istioのクラスター内Operator（1.24で削除）**: 歴史的な例です。サポート対象のHelm/istioctlによるインストール手順を使用してください。

実際に構築して検証した内容: [CRDコントローラーは途中で停止させられた後、statusから処理を再開するか](https://blog.atomai.click/eks-crd-controller/)（韓国語）では、進捗をメモリ内に保持する方法と、先にstatusへ書き込む方法を比較しています。

## Admission Controller

Admission Controllerは、Kubernetes API Serverへのリクエストを傍受し、変更または検証するプラグインです。

次の図は、Admission Controllerの仕組みを示しています。

![APIリクエストが認証と認可、Mutating Webhook、Validating Webhookを経てから、API Serverが検証済みリクエストをetcdに保存する様子を示すシーケンス図。](../.gitbook/assets/en-core-11-extending-kubernetes-3.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-11-extending-kubernetes-3.html)

### Admission Controllerの種類

Kubernetesには、次の2種類のAdmission Controllerがあります。

1. **Mutating Admission Controller**: リソースを変更できる
2. **Validating Admission Controller**: リソースの検証のみを行う

### 組み込みAdmission Controller

Kubernetesには、次のような組み込みAdmission Controllerがあります。

1. **NamespaceLifecycle**: 削除中のNamespaceでリソースが作成されるのを防ぐ
2. **LimitRanger**: Podとコンテナのデフォルトリソース制限を設定する
3. **ServiceAccount**: PodのServiceAccountをデフォルト設定・検証し、automountが無効でない限りprojected token volumeを注入する。デフォルトアカウントは別のコントローラーが作成する。
4. **DefaultStorageClass**: PVCにデフォルトのStorageClassを割り当てる
5. **ResourceQuota**: Namespaceごとのリソース使用量を制限する
6. **PodSecurity**: Namespaceに対してPod Security Standardsを適用する。PodSecurityPolicyは1.25で削除された。
7. **NodeRestriction**: ノードが変更できるリソースを制限する

### Webhook Admission Controller

Webhook Admission Controllerを使用して、カスタムロジックを実装できます。

```yaml
# Mutating Webhook Configuration
apiVersion: admissionregistration.k8s.io/v1
kind: MutatingWebhookConfiguration
metadata:
  name: pod-mutating-webhook
webhooks:
- name: pod-mutator.example.com
  clientConfig:
    service:
      namespace: default
      name: pod-mutating-webhook
      path: "/mutate"
    caBundle: <base64-encoded-ca-cert>
  rules:
  - apiGroups: [""]
    apiVersions: ["v1"]
    resources: ["pods"]
    operations: ["CREATE"]
    scope: "Namespaced"
  admissionReviewVersions: ["v1"]
  sideEffects: None
  timeoutSeconds: 5
```

```yaml
# Validating Webhook Configuration
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingWebhookConfiguration
metadata:
  name: pod-validating-webhook
webhooks:
- name: pod-validator.example.com
  clientConfig:
    service:
      namespace: default
      name: pod-validating-webhook
      path: "/validate"
    caBundle: <base64-encoded-ca-cert>
  rules:
  - apiGroups: [""]
    apiVersions: ["v1"]
    resources: ["pods"]
    operations: ["CREATE", "UPDATE"]
    scope: "Namespaced"
  admissionReviewVersions: ["v1"]
  sideEffects: None
  timeoutSeconds: 5
```

### Webhookサーバーの実装

次のGoコード断片は1つのファイルにまとめるもので、v1 AdmissionReviewハンドラーを実装しています。Serviceと一致する証明書およびCAバンドルを使って、/mutateと/validateをHTTPSに接続してください。これらのハンドラーは外部への副作用を起こさず、dry-runでも安全です。Webhook設定の対象Namespaceは、意図したものに限定してください。タグの確認はポリシーの例であり、イメージ参照や署名を完全に検証するものではありません。

```go
package main

import (
    "encoding/json"
    "net/http"
    "strings"
    admissionv1 "k8s.io/api/admission/v1"
    corev1 "k8s.io/api/core/v1"
    metav1 "k8s.io/apimachinery/pkg/apis/meta/v1"
)

func readPodReview(w http.ResponseWriter, r *http.Request) (*admissionv1.AdmissionRequest, *corev1.Pod, bool) {
    if r.Method != http.MethodPost || r.Body == nil {
        http.Error(w, "POST body required", http.StatusBadRequest)
        return nil, nil, false
    }
    var review admissionv1.AdmissionReview
    if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 2<<20)).Decode(&review); err != nil {
        http.Error(w, "Invalid AdmissionReview JSON", http.StatusBadRequest)
        return nil, nil, false
    }
    req := review.Request
    if review.APIVersion != "admission.k8s.io/v1" || review.Kind != "AdmissionReview" || req == nil || req.UID == "" {
        http.Error(w, "AdmissionReview v1 request and UID required", http.StatusBadRequest)
        return nil, nil, false
    }
    if req.Kind.Group != "" || req.Kind.Version != "v1" || req.Kind.Kind != "Pod" ||
        (req.Operation != admissionv1.Create && req.Operation != admissionv1.Update) {
        http.Error(w, "Only Pod CREATE/UPDATE is supported", http.StatusBadRequest)
        return nil, nil, false
    }
    var pod corev1.Pod
    if err := json.Unmarshal(req.Object.Raw, &pod); err != nil {
        http.Error(w, "Invalid Pod JSON", http.StatusBadRequest)
        return nil, nil, false
    }
    return req, &pod, true
}

func writeReview(w http.ResponseWriter, response admissionv1.AdmissionResponse) {
    review := admissionv1.AdmissionReview{
        TypeMeta: metav1.TypeMeta{APIVersion: "admission.k8s.io/v1", Kind: "AdmissionReview"},
        Response: &response,
    }
    data, err := json.Marshal(review)
    if err != nil {
        http.Error(w, "Response encoding failed", http.StatusInternalServerError)
        return
    }
    w.Header().Set("Content-Type", "application/json")
    _, _ = w.Write(data)
}

func writePatch(w http.ResponseWriter, req *admissionv1.AdmissionRequest, patches []map[string]interface{}) {
    response := admissionv1.AdmissionResponse{UID: req.UID, Allowed: true}
    if len(patches) > 0 {
        data, err := json.Marshal(patches)
        if err != nil {
            http.Error(w, "Patch encoding failed", http.StatusInternalServerError)
            return
        }
        patchType := admissionv1.PatchTypeJSONPatch
        response.PatchType, response.Patch = &patchType, data
    }
    writeReview(w, response)
}

func deny(w http.ResponseWriter, req *admissionv1.AdmissionRequest, message string) {
    writeReview(w, admissionv1.AdmissionResponse{
        UID: req.UID, Allowed: false,
        Result: &metav1.Status{Status: "Failure", Reason: metav1.StatusReasonForbidden, Code: 403, Message: message},
    })
}
func mutateHandler(w http.ResponseWriter, r *http.Request) {
    req, pod, ok := readPodReview(w, r)
    if !ok { return }
    if pod.Labels["injected-by"] == "mutating-webhook" {
        writePatch(w, req, nil)
        return
    }
    if pod.Labels == nil { pod.Labels = map[string]string{} }
    pod.Labels["injected-by"] = "mutating-webhook"
    // Add the whole map, preserving existing labels. Works when labels was absent.
    writePatch(w, req, []map[string]interface{}{{"op": "add", "path": "/metadata/labels", "value": pod.Labels}})
}
```

```go
func validateHandler(w http.ResponseWriter, r *http.Request) {
    req, pod, ok := readPodReview(w, r)
    if !ok { return }
    images := []string{}
    for _, c := range pod.Spec.Containers { images = append(images, c.Image) }
    for _, c := range pod.Spec.InitContainers { images = append(images, c.Image) }
    for _, c := range pod.Spec.EphemeralContainers { images = append(images, c.Image) }
    for _, image := range images {
        if strings.Contains(image, "@") { continue } // Digest references have no implicit latest tag.
        last := image[strings.LastIndex(image, "/")+1:]
        if !strings.Contains(last, ":") || strings.HasSuffix(last, ":latest") {
            deny(w, req, "Use an explicit non-latest tag or digest for every container")
            return
        }
    }
    writeReview(w, admissionv1.AdmissionResponse{UID: req.UID, Allowed: true})
}
```

### 人気のAdmission Controllerプロジェクト

1. **OPA Gatekeeper**: Open Policy Agentを使用したポリシー適用
2. **Kyverno**: YAMLベースのポリシーエンジン
3. **Istio**: サービスメッシュのサイドカー注入
4. **cert-manager**: TLS証明書の管理

## API Serverの拡張

API Serverの拡張は、Kubernetes API Serverに新しいエンドポイントを追加する方法です。

### Extension API Server

Extension API Serverは、Kubernetes API Serverとは別に実行され、カスタムAPIを提供するサーバーです。

```yaml
# APIService Definition
apiVersion: apiregistration.k8s.io/v1
kind: APIService
metadata:
  name: v1.example.com
spec:
  group: example.com
  version: v1
  groupPriorityMinimum: 1000
  versionPriority: 15
  service:
    name: example-api
    namespace: default
  caBundle: <base64-encoded-ca-cert>
```

### Extension API Serverの実装

Extension API Serverは、次のコンポーネントで構成されます。

1. **API Server**: Kubernetes API Serverと同様のインターフェイスを提供する
2. **リソースハンドラー**: 特定のリソース型に対するリクエストを処理する
3. **ストレージバックエンド**: リソースデータを保存する

これは実装の概要であり、単独で実行できるプログラムではありません。使用するk8s.io依存関係と一致する公式sample-apiserverのバージョンをベースにし、安全なサービング、委譲認証・認可、実際のexample.com/v1型、ストレージ、シャットダウンコンテキストを設定してください。APIServiceのgroup/versionはサーバーと一致している必要があります。

```go
// Extension API Server Example
func main() {
    // Server configuration
    config := genericapiserver.NewRecommendedConfig(apiserver.Codecs)
    config.OpenAPIConfig = genericapiserver.DefaultOpenAPIConfig(
        sampleopenapi.GetOpenAPIDefinitions,
        openapi.NewDefinitionNamer(apiserver.Scheme),
    )
    config.EnableIndex = true
    config.EnableDiscovery = true

    // Create server
    server, err := config.Complete().New("sample-apiserver", genericapiserver.NewEmptyDelegate())
    if err != nil {
        log.Fatalf("Error creating server: %v", err)
    }

    // Set API group info
    apiGroupInfo := genericapiserver.NewDefaultAPIGroupInfo(
        samplev1.GroupName,
        apiserver.Scheme,
        metav1.ParameterCodec,
        apiserver.Codecs,
    )

    // Set storage
    apiGroupInfo.VersionedResourcesStorageMap["v1"] = map[string]rest.Storage{
        "widgets": NewWidgetStorage(),
    }

    // Install API group
    if err := server.InstallAPIGroup(&apiGroupInfo); err != nil {
        log.Fatalf("Error installing API group: %v", err)
    }

    // Run server
    if err := server.PrepareRun().Run(stopCh); err != nil {
        log.Fatalf("Error running server: %v", err)
    }
}
```

### Aggregation Layer

Aggregation Layerを使うと、複数のAPI Serverを1つのAPI Serverのように見せることができます。

```
                                   +-----------------+
                                   |                 |
                                   |  kube-apiserver |
                                   |                 |
                                   +-------+---------+
                                           |
                                           v
                      +--------------------+--------------------+
                      |                                         |
                      |                                         |
          +-----------v-----------+               +------------v------------+
          |                       |               |                         |
          |  metrics-server       |               |  example-apiserver      |
          |                       |               |                         |
          +-----------------------+               +-------------------------+
```

## Schedulerの拡張

Schedulerの拡張は、Kubernetes Schedulerの動作をカスタマイズする方法です。

### Scheduler Framework

Kubernetes 1.15で導入されたScheduler Frameworkでは、プラグインを通じてスケジューリングパイプラインのさまざまな段階を拡張できます。

1. **Queue Sort**: スケジューリングキュー内のPodを並べ替える
2. **Pre-filter**: フィルタリング前にPodとクラスターの状態を確認する
3. **Filter**: Podを実行できないノードを除外する
4. **Post-filter**: フィルタリング後にアクションを実行する
5. **Pre-score**: スコア計算の前にアクションを実行する
6. **Score**: ノードにスコアを割り当てる
7. **Normalize Score**: スコアを正規化する
8. **Reserve**: Pod用のリソースを確保する
9. **Permit**: Podのスケジューリングを許可、拒否、または遅延させる
10. **Pre-bind**: バインドの前にアクションを実行する
11. **Bind**: Podをノードにバインドする
12. **Post-bind**: バインド後にアクションを実行する

### Schedulerの設定

Scheduler設定の例:

```yaml
apiVersion: kubescheduler.config.k8s.io/v1
kind: KubeSchedulerConfiguration
leaderElection:
  leaderElect: true
profiles:
- schedulerName: custom-scheduler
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

### カスタムScheduler

次のDeploymentを使用するには、ビルド済みのcustom-schedulerイメージ、前述のconfig.yamlを含むcustom-scheduler-configという名前のConfigMap、レビュー済みのスケジューリング/Lease用RBACを設定したServiceAccountが必要です。クラスター内認証を使用してください。ワーカーは、マネージドコントロールプレーンのscheduler.confをマウントできません。schedulerNameはPodと一致している必要があります。

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: custom-scheduler
  namespace: kube-system
spec:
  replicas: 1
  selector:
    matchLabels:
      app: custom-scheduler
  template:
    metadata:
      labels:
        app: custom-scheduler
    spec:
      serviceAccountName: custom-scheduler
      nodeSelector:
        kubernetes.io/os: linux
      containers:
      - name: custom-scheduler
        image: example/custom-scheduler:REPLACE_WITH_TESTED_RELEASE
        command: [/custom-scheduler, --config=/etc/scheduler/config.yaml]
        volumeMounts:
        - name: config
          mountPath: /etc/scheduler
          readOnly: true
      volumes:
      - name: config
        configMap:
          name: custom-scheduler-config
```

PodにカスタムSchedulerを指定する例:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: custom-scheduled-pod
spec:
  schedulerName: custom-scheduler
  containers:
  - name: container
    image: nginx:1.30.6
```

## Cloud Controller Manager

Cloud Controller Managerは、Kubernetesとクラウドプロバイダーの間のインターフェイスを提供します。

### Cloud Controller Managerのコンポーネント

Cloud Controller Managerは、次のコントローラーで構成されます。

1. **Node Controller**: クラウドプロバイダーのAPIを通じてノード情報を更新する
2. **Route Controller**: クラウドネットワーク内のルートを設定する
3. **Service Controller**: クラウドロードバランサーを作成、更新、削除する

### AWS Cloud Controller Manager

外部AWS CCMは、**AWS上のセルフマネージドKubernetes**向けです。Kubernetesと互換性のあるcloud-provider-awsのリリースを選び、既存クラスター向けの手順に従って、ServiceAccount/RBAC、IAM、クラスタータグ、ノード名、`--cloud-provider=external`への移行前提条件を設定してください。イメージリポジトリは`registry.k8s.io/provider-aws/cloud-controller-manager`です。任意のcloud.confエントリーでVPC/サブネットのタグ付けを置き換えることはできません。

このDaemonSetをAWSマネージドEKSコントロールプレーンにインストールしたり、そのscheduler.confをマウントしたりすることはできません。EKSでは、サービス管理のクラウド統合と、サポートされているAWS Load Balancer ControllerまたはAuto Modeの機能を使用し、各リソースを管理するコントローラーを1つにしてください。

## CSI（Container Storage Interface）

CSIは、Kubernetesとストレージシステムの間に標準インターフェイスを提供します。

次の図は、CSIのアーキテクチャと動作を示しています。

![ユーザーが作成したPersistentVolumeClaimがStorageClassとCSI外部プロビジョナーを参照し、プロビジョナーがCSIドライバーにボリュームを要求する様子を示すアーキテクチャ図。CSIドライバーのコントローラーサービスとノードサービスがストレージシステム上にボリュームを作成・マウントし、そのボリュームはPersistentVolumeとしてバインドされ、Podにマウントされる。](../.gitbook/assets/en-core-11-extending-kubernetes-4.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-11-extending-kubernetes-4.html)

### CSIのアーキテクチャ

CSIは次のコンポーネントで構成されます。

1. **CSI Controller Plugin**: ボリュームの作成、削除、スナップショットなどを処理する
2. **CSI Node Plugin**: ボリュームのマウント、アンマウントなどを処理する
3. **CSI Driver**: 特定のストレージシステムと統合する実装

```
+-------------------+
|                   |
|  Kubernetes       |
|  (External        |
|   Provisioner)    |
|                   |
+--------+----------+
         |
         | gRPC
         v
+--------+----------+
|                   |
|  CSI Driver       |
|                   |
+--------+----------+
         |
         | Storage Protocol
         v
+--------+----------+
|                   |
|  Storage System   |
|                   |
+-------------------+
```

### CSI Driverのデプロイ

次の内容はドライバー作成者向けのテンプレートであり、完全なインストール手順ではありません。ベンダーが提供するドライバーイメージと引数、互換性のあるsidecarのリリース、ServiceAccount/RBAC、CSIDriver登録を用意してください。NodePluginはLinux上で動作し、ドキュメントに記載されたホストパスと権限が必要です。

```yaml
# CSI Controller Service
apiVersion: apps/v1
kind: Deployment
metadata:
  name: csi-controller
spec:
  replicas: 1
  selector:
    matchLabels:
      app: csi-controller
  template:
    metadata:
      labels:
        app: csi-controller
    spec:
      serviceAccountName: csi-controller
      nodeSelector:
        kubernetes.io/os: linux
      containers:
      - name: csi-provisioner
        image: registry.k8s.io/sig-storage/csi-provisioner:REPLACE_WITH_COMPATIBLE_RELEASE
        args:
        - "--csi-address=$(ADDRESS)"
        - "--v=5"
        env:
        - name: ADDRESS
          value: /var/lib/csi/sockets/pluginproxy/csi.sock
        volumeMounts:
        - name: socket-dir
          mountPath: /var/lib/csi/sockets/pluginproxy/
      - name: csi-attacher
        image: registry.k8s.io/sig-storage/csi-attacher:REPLACE_WITH_COMPATIBLE_RELEASE
        args:
        - "--csi-address=$(ADDRESS)"
        - "--v=5"
        env:
        - name: ADDRESS
          value: /var/lib/csi/sockets/pluginproxy/csi.sock
        volumeMounts:
        - name: socket-dir
          mountPath: /var/lib/csi/sockets/pluginproxy/
      - name: csi-driver
        image: example/csi-driver:v1.0.0
        args:
        - "--endpoint=$(CSI_ENDPOINT)"
        - "--nodeid=$(NODE_ID)"
        env:
        - name: CSI_ENDPOINT
          value: unix:///var/lib/csi/sockets/pluginproxy/csi.sock
        - name: NODE_ID
          valueFrom:
            fieldRef:
              fieldPath: spec.nodeName
        volumeMounts:
        - name: socket-dir
          mountPath: /var/lib/csi/sockets/pluginproxy/
      volumes:
      - name: socket-dir
        emptyDir: {}

---
# CSI Node Service
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: csi-node
spec:
  selector:
    matchLabels:
      app: csi-node
  template:
    metadata:
      labels:
        app: csi-node
    spec:
      serviceAccountName: csi-node
      nodeSelector:
        kubernetes.io/os: linux
      hostNetwork: true
      containers:
      - name: csi-node-driver-registrar
        image: registry.k8s.io/sig-storage/csi-node-driver-registrar:REPLACE_WITH_COMPATIBLE_RELEASE
        args:
        - "--csi-address=$(ADDRESS)"
        - "--kubelet-registration-path=$(DRIVER_REG_SOCK_PATH)"
        - "--v=5"
        env:
        - name: ADDRESS
          value: /csi/csi.sock
        - name: DRIVER_REG_SOCK_PATH
          value: /var/lib/kubelet/plugins/example.csi.k8s.io/csi.sock
        volumeMounts:
        - name: plugin-dir
          mountPath: /csi
        - name: registration-dir
          mountPath: /registration
      - name: csi-driver
        image: example/csi-driver:v1.0.0
        args:
        - "--endpoint=$(CSI_ENDPOINT)"
        - "--nodeid=$(NODE_ID)"
        env:
        - name: CSI_ENDPOINT
          value: unix:///csi/csi.sock
        - name: NODE_ID
          valueFrom:
            fieldRef:
              fieldPath: spec.nodeName
        securityContext:
          privileged: true
        volumeMounts:
        - name: plugin-dir
          mountPath: /csi
        - name: pods-mount-dir
          mountPath: /var/lib/kubelet/pods
          mountPropagation: "Bidirectional"
      volumes:
      - name: plugin-dir
        hostPath:
          path: /var/lib/kubelet/plugins/example.csi.k8s.io
          type: DirectoryOrCreate
      - name: registration-dir
        hostPath:
          path: /var/lib/kubelet/plugins_registry
          type: Directory
      - name: pods-mount-dir
        hostPath:
          path: /var/lib/kubelet/pods
          type: Directory
```

### StorageClassとPVC

CSI Driverを使用するStorageClassとPVCの例:

```yaml
# Storage Class
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: example-csi
provisioner: example.csi.k8s.io
parameters:
  type: ssd
  csi.storage.k8s.io/fstype: ext4
reclaimPolicy: Delete
allowVolumeExpansion: true
volumeBindingMode: WaitForFirstConsumer

---
# PVC
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: example-pvc
spec:
  accessModes:
  - ReadWriteOnce
  resources:
    requests:
      storage: 10Gi
  storageClassName: example-csi
```

### 人気のCSI Driver

1. **AWS EBS CSI Driver**: AWS EBSボリュームの管理
2. **AWS EFS CSI Driver**: AWS EFSファイルシステムの管理
3. **GCE PD CSI Driver**: Google Compute Engine永続ディスクの管理
4. **Azure Disk CSI Driver**: Azureディスクの管理
5. **Ceph RBD CSI Driver**: Ceph RBDボリュームの管理
6. **NFS CSI Driver**: NFSボリュームの管理

## CNI（Container Network Interface）

CNIは、Kubernetesとネットワークソリューションの間に標準インターフェイスを提供します。

次の図は、CNIのアーキテクチャと動作を示しています。

![kubeletがコンテナランタイムにコンテナの作成を要求し、コンテナランタイムがCNIプラグインにネットワーク設定を要求し、CNIプラグインがIPAMプラグインのプールからIPを割り当ててPodネットワークにネットワーク設定を適用する様子を示すアーキテクチャ図。](../.gitbook/assets/en-core-11-extending-kubernetes-5.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-11-extending-kubernetes-5.html)

### CNIのアーキテクチャ

CNIは次のコンポーネントで構成されます。

1. **CNI Plugin**: コンテナのネットワークインターフェイスを設定する
2. **IPAM Plugin**: IPアドレスを割り当てて管理する
3. **Meta Plugin**: 複数のプラグインを組み合わせる

```
+-------------------+
|                   |
|  Kubernetes       |
|  CRI runtime      |
|  (via kubelet)    |
+--------+----------+
         |
         | CNI Spec
         v
+--------+----------+
|                   |
|  CNI Plugin       |
|                   |
+--------+----------+
         |
         | Network Configuration
         v
+--------+----------+
|                   |
|  Network          |
|                   |
+-------------------+
```

### CNI Pluginの設定

この単一ノード向けのbridge/host-localの例は、CNIの契約を示すものです。クラスターには、ノードごとに重複しないサブネットとノード間ルーティングが必要です。現在のkubeletがCNIを直接呼び出すのではなく、CRIランタイムが呼び出します。

```json
{
  "cniVersion": "0.4.0",
  "name": "example-network",
  "type": "bridge",
  "bridge": "cni0",
  "isGateway": true,
  "ipMasq": true,
  "ipam": {
    "type": "host-local",
    "subnet": "10.244.0.0/24",
    "routes": [
      { "dst": "0.0.0.0/0" }
    ]
  }
}
```

### 人気のCNI Plugin

1. **Calico**: 強化されたネットワークポリシーとセキュリティ機能を備えたCNI
2. **Flannel**: シンプルなオーバーレイネットワークを提供する
3. **Cilium**: eBPFベースのネットワークおよびセキュリティソリューション
4. **Weave Net（アーカイブ済み）**: 複数ホスト向けネットワークプロジェクトの歴史的な例です。保守が継続されている代替製品を評価してください。
5. **AWS VPC CNI**: AWS VPCと統合されたCNI
6. **Azure CNI**: Azure仮想ネットワークと統合されたCNI
7. **Antrea**: Open vSwitchベースのネットワークソリューション

### CNI Pluginのインストール

Calico CNI Pluginのインストール例:

```bash
# Use the official Calico installation guide for your distribution.
# Select a supported release and inspect the operator/custom-resources manifests.
# Do not install a second primary CNI over an existing cluster network.
kubectl get nodes -o wide
kubectl -n kube-system get daemonsets
```

## Device Plugin

Device Pluginは、Kubernetesと特殊なハードウェアの間にインターフェイスを提供します。

### Device Pluginのアーキテクチャ

Device Pluginは次のコンポーネントで構成されます。

1. **Device Plugin Server**: デバイスの検出、割り当て、初期化などを処理する
2. **kubelet**: Device Pluginと通信し、Podにデバイスを割り当てる

```
+-------------------+
|                   |
|  Kubernetes       |
|  (kubelet)        |
|                   |
+--------+----------+
         |
         | Device Plugin API
         v
+--------+----------+
|                   |
|  Device Plugin    |
|                   |
+--------+----------+
         |
         | Device Management
         v
+--------+----------+
|                   |
|  Hardware Device  |
|                   |
+-------------------+
```

### NVIDIA GPU Device Plugin

NVIDIA GPU Device Pluginのデプロイ例:

まず、互換性のあるNVIDIAドライバー、Container Toolkit、コンテナランタイムを設定します。検証済みの公式NVIDIA Device Plugin Helm Chartリリースを固定し、Linux GPUノードを選択してください。GPU OperatorまたはAuto Modeがすでにプラグインを管理している場合は、重複してインストールしないでください。

### GPUを要求するPod

GPUを要求するPodの例:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gpu-pod
spec:
  restartPolicy: Never
  nodeSelector:
    kubernetes.io/os: linux
  containers:
  - name: cuda-container
    image: nvidia/cuda:REPLACE_WITH_DRIVER_COMPATIBLE_TAG
    command: ["nvidia-smi"]
    resources:
      limits:
        nvidia.com/gpu: 1
```

### 人気のDevice Plugin

1. **NVIDIA GPU Device Plugin**: NVIDIA GPUの管理
2. **AMD GPU Device Plugin**: AMD GPUの管理
3. **FPGA Device Plugin**: FPGAデバイスの管理
4. **InfiniBand Device Plugin**: InfiniBandデバイスの管理
5. **SR-IOV Network Device Plugin**: SR-IOVネットワークデバイスの管理

## Amazon EKSの拡張機能

EKSのバージョンサポートは上流Kubernetesとは異なります。2026年12月19日時点で、EKSの標準サポート対象は1.35～1.37です（1.34は2026年12月2日に延長サポートへ移行）。各アドオンやコントローラーの互換性マトリックスも確認してください。

Amazon EKSは、Kubernetesクラスターの機能を拡張するさまざまな拡張機能をサポートしています。

次の図は、Amazon EKSの拡張機能のアーキテクチャを示しています。

![EKSがコントロールプレーンを管理し、アドオンのワークロードが互換性のあるワーカーコンピューティング上で実行される。IRSAはServiceAccountを使用するPodに権限を付与し、ノードIAMロールはそれとは別に設定される。ACKはAWS APIを通じてAWSリソースを調整する。](../.gitbook/assets/en-core-11-extending-kubernetes-6.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-11-extending-kubernetes-6.html)

### EKSアドオン

Amazon EKSは次のアドオンを提供しています。

1. **Amazon VPC CNI**: AWS VPCと統合されたネットワーク
2. **CoreDNS**: クラスター内のDNSサービス
3. **kube-proxy**: ネットワークプロキシ
4. **Amazon EBS CSI Driver**: EBSボリュームの管理
5. **AWS Load Balancer Controller**: サポート対象のHelm/マニフェストを使用して別途インストールします。すべての拡張機能がEKSマネージドアドオンであるとは限りません。

```bash
set -euo pipefail
: "${CLUSTER_NAME:?Set cluster name}"
KUBERNETES_VERSION=$(aws eks describe-cluster --name "$CLUSTER_NAME" --query cluster.version --output text)
aws eks list-addons --cluster-name "$CLUSTER_NAME"
aws eks describe-addon-versions --addon-name amazon-ebs-csi-driver --kubernetes-version "$KUBERNETES_VERSION"
# Choose a compatible version and prepare the controller's scoped IAM role first.
: "${ADDON_VERSION:?Set reviewed compatible add-on version}"
: "${EBS_ROLE_ARN:?Set EBS CSI IRSA role ARN}"
aws eks create-addon --cluster-name "$CLUSTER_NAME" --addon-name amazon-ebs-csi-driver \
  --addon-version "$ADDON_VERSION" --service-account-role-arn "$EBS_ROLE_ARN"
# For an existing installation, use update-addon instead of create-addon.
# To stop EKS management while retaining the workload (not uninstall it):
# aws eks delete-addon --cluster-name "$CLUSTER_NAME" --addon-name amazon-ebs-csi-driver --preserve
```

### Kubernetes用AWS Controller（ACK）

ACKは、KubernetesからAWSリソースを管理できるOperatorのコレクションです。

```bash
set -euo pipefail
: "${ACK_VERSION:?Set a reviewed S3 controller chart version}"
: "${AWS_REGION:?Set target service region}"
# First prepare ack-s3-controller ServiceAccount with scoped IRSA/Pod Identity permissions.
helm upgrade --install ack-s3-controller oci://public.ecr.aws/aws-controllers-k8s/s3-chart \
  --version "$ACK_VERSION" --namespace ack-system --create-namespace \
  --set aws.region="$AWS_REGION" --set serviceAccount.create=false \
  --set serviceAccount.name=ack-s3-controller
# Creating a Bucket CR provisions a real AWS resource: review IAM, naming and retention first.
```

次のBucketの例では、コントローラーとIAM権限を設定すると、実際のAWSリソースがプロビジョニングされます。名前をグローバルに一意な値に置き換え、ライフサイクルと保持の設定を確認してください。Kubernetesオブジェクトを削除すると、バケットが削除される場合があります。データ保持要件に合わせて、コントローラーの削除ポリシーを設定してください。

```yaml
apiVersion: s3.services.k8s.aws/v1alpha1
kind: Bucket
metadata:
  name: example-bucket
spec:
  name: replace-with-your-globally-unique-bucket-name
```

### AWS Load Balancer Controller

AWS Load Balancer Controllerは、KubernetesのServiceとIngressをAWSロードバランサーと統合します。

```yaml
# ALB Ingress example
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: example-ingress
  annotations:
    alb.ingress.kubernetes.io/scheme: internet-facing
    alb.ingress.kubernetes.io/target-type: ip
spec:
  ingressClassName: alb
  rules:
  - host: example.com
    http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: example-service
            port:
              number: 80
```

### ServiceAccount向けIAMロール（IRSA）

IRSAを使用すると、AWS IAMロールをKubernetesのServiceAccountに関連付けて、PodからAWSサービスに安全にアクセスできます。

```bash
# Create OIDC provider
: "${S3_READ_POLICY_ARN:?Set a customer-managed policy restricted to your bucket/prefix}"
eksctl utils associate-iam-oidc-provider \
  --cluster my-cluster \
  --approve

# Create IAM role and service account
eksctl create iamserviceaccount \
  --cluster my-cluster \
  --namespace default \
  --name my-service-account \
  --attach-policy-arn "$S3_READ_POLICY_ARN" \
  --approve

# Pod using service account
cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: Pod
metadata:
  name: s3-reader
spec:
  serviceAccountName: my-service-account
  restartPolicy: Never
  containers:
  - name: aws-cli
    image: public.ecr.aws/aws-cli/aws-cli:REPLACE_WITH_TESTED_RELEASE
    command: [aws]
    args: [sts, get-caller-identity]
EOF
```

## ベストプラクティス

Kubernetesの拡張機能を実装する際に考慮すべきベストプラクティスを見ていきましょう。

### 設計のベストプラクティス

1. **標準インターフェイスの使用**: 可能な場合はCSIやCNIなどの標準インターフェイスを使用する
2. **宣言型API設計**: 命令型ではなく宣言型のAPIを設計する
3. **Kubernetesの設計原則に従う**: コントローラーパターンやレベル駆動などの原則に従う
4. **バージョン管理**: APIバージョンを管理し、互換性を維持する
5. **最小権限の原則**: 必要最小限の権限のみを付与する

### 実装のベストプラクティス

1. **再利用可能なライブラリの活用**: client-goやcontroller-runtimeなどのライブラリを活用する
2. **適切なエラー処理**: エラー発生時に適切な処理とログ記録を行う
3. **指数バックオフ**: 再試行には指数バックオフを使用する
4. **リソース制限の設定**: メモリとCPUの制限を設定する
5. **状態の報告**: リソースの状態を正確に報告する

### デプロイのベストプラクティス

1. **段階的なロールアウト**: すべてを一度に変更するのではなく、段階的にロールアウトする
2. **バージョン管理**: イメージにlatestタグを使用しない
3. **ヘルスチェック**: 適切なliveness probeとreadiness probeを設定する
4. **ログと監視**: 包括的なログ記録と監視を設定する
5. **ドキュメント**: APIと使用方法を文書化する

### セキュリティのベストプラクティス

1. **最小権限の原則**: 必要最小限の権限のみを付与する
2. **RBACの使用**: 適切なRBACポリシーを設定する
3. **ネットワークポリシー**: 適切なネットワークポリシーを設定する
4. **イメージスキャン**: コンテナイメージの脆弱性をスキャンする
5. **Secret管理**: Secretを安全に管理する

### EKS固有のベストプラクティス

1. **マネージドアドオンの使用**: 可能な場合はEKSマネージドアドオンを使用する
2. **IRSAの使用**: PodごとのIAM権限管理にIRSAを使用する
3. **VPC CNIの設定**: ネットワーク要件に合わせてVPC CNIを設定する
4. **セキュリティグループ**: 適切なセキュリティグループを設定する
5. **コスト最適化**: 適切なインスタンスタイプとサイズを選択する

## まとめ

Kubernetesには、基本機能を拡張・カスタマイズするためのさまざまな拡張ポイントが用意されています。カスタムリソース、Operator、Admission Controller、API Serverの拡張、Schedulerの拡張、CSI、CNI、Device Pluginを使用することで、さまざまな環境や要件にKubernetesを適応させられます。

Amazon EKSはこれらの拡張機能をサポートし、さらにEKSアドオン、ACK、AWS Load Balancer Controller、IRSAなどのAWS固有機能を提供することで、KubernetesとAWSサービスの統合を簡素化します。

Kubernetesの拡張機能を実装する際には、標準インターフェイスの使用、宣言型API設計、最小権限の原則などのベストプラクティスに従うことが重要です。これにより、安定してスケーラブルなKubernetes環境を構築できます。

## クイズ

この章で学んだ内容を確認するには、[Kubernetes拡張クイズ](../quizzes/core/11-extending-kubernetes-quiz.md)に挑戦してください。

## 検証用参考資料

- https://kubernetes.io/releases/
- https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/
- https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definitions/
- https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definition-versioning/
- https://kubernetes.io/docs/tasks/extend-kubernetes/configure-aggregation-layer/
- https://kubernetes.io/docs/concepts/scheduling-eviction/scheduling-framework/
- https://github.com/kubernetes/kubernetes/blob/v1.37.0/pkg/scheduler/apis/config/types.go
- https://github.com/kubernetes/cloud-provider-aws/blob/master/docs/prerequisites.md
- https://github.com/kubernetes/cloud-provider-aws/blob/master/examples/existing-cluster/base/aws-cloud-controller-manager-daemonset.yaml
- https://github.com/kubernetes-sigs/kubebuilder/blob/master/README.md
- https://github.com/operator-framework/operator-sdk/blob/master/README.md
- https://github.com/NVIDIA/k8s-device-plugin/blob/main/README.md
- https://github.com/jaegertracing/jaeger-operator/blob/main/README.md
- https://istio.io/latest/blog/2024/in-cluster-operator-deprecation-announcement/
- https://docs.aws.amazon.com/eks/latest/userguide/eks-add-ons.html
- https://docs.aws.amazon.com/eks/latest/userguide/lbc-helm.html
- https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions-standard.html
- https://github.com/aws-controllers-k8s/community/blob/main/docs/content/docs/user-docs/install.md
- https://github.com/aws-controllers-k8s/s3-controller/blob/main/helm/values.yaml
