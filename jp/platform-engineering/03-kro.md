# Kube Resource Orchestrator (kro)

> **最終更新日**: 2026年10月23日 · **ベースライン**: kro 0.9.4

実機で検証済み: [kro にバンドルされたアプリを、バージョン行を1つ変更して EKS 上で AZ ごとにロールアウトおよびロールバックする](https://blog.atomai.click/eks-kro-zonal-rollout/)（韓国語）では kro 0.10.0 を使用し、AZ の順序は kro ではなく別のコントローラーが決定していました。

## 概念と対象範囲

正式名称は Kube Resource Orchestrator で、Kubernetes SIG Cloud Provider のサブプロジェクトです。ResourceGraphDefinition (RGD) は、Kubernetes リソース間の入力スキーマ、関係、ステータスを定義します。検証とコンパイルの後、kro は生成された CRD のインスタンスを動的に調整します。

RGD は API とリソースグラフを定義するものであり、アプリケーションのインスタンスではありません。インスタンスの spec で入力を指定し、spec.resources のテンプレートで Deployments や Services などのオブジェクトを作成します。ACK リソースなどの既存 CRD を利用できますが、kro はそれらのコントローラーや AWS IAM 権限を提供しません。

YAML 内の `${...}` 式には CEL を使用します。以前の .parent、.children、childResources、resourceKind、statusMappings や Go テンプレートの例は、この API ではありません。同じアプリケーション CRD を独自に作成し、RGD と所有権を競合させないでください。

## Helm、Kustomize、Operators との比較

| ツール | 主な役割と境界 |
| --- | --- |
| Helm | Go テンプレートの Chart をレンダリングし、リリース履歴を管理します。v2 の Chart 依存関係は Chart.yaml で宣言します。 |
| Kustomize | bases と patches を使ってマニフェストを変換します。ランタイムコントローラーではありません。 |
| カスタム Operator | コードでドメイン固有の復旧、移行、バックアップを実装できます。 |
| kro | CEL 参照からリソースグラフを推論してインスタンスを調整します。データベースの復旧アルゴリズムは生成しません。 |

Helm Chart で kro をインストールし、GitOps で RGD とインスタンスを管理できます。これらのツールは連携して動作します。Helm から kro に移行しても、セキュリティ、復旧、運用が自動的に改善されるわけではありません。また、Kubernetes Deployment コントローラーは、もともと Helm が作成した Deployment の管理も引き続き行います。

## インストールと権限

公式リポジトリは kubernetes-sigs/kro です。以前の kro-run のパスはリダイレクトされる場合があります。以下は、バージョンを固定した OCI Chart の**オフライン検査**です。以前の kro-project ダウンロード URL や、実在しない CLI インストール方法は使用しないでください。このリリースでは独立した CLI バイナリは配布されていません。kubectl と Helm を使用してください。

```bash
helm template kro oci://registry.k8s.io/kro/charts/kro \
  --version 0.9.4 --namespace kro-system \
  --set rbac.mode=aggregation --include-crds
```

インストール前に、サポート対象の Kubernetes バージョン、Admission ポリシー、Namespace、既存の CRD とコントローラーを確認してください。以前の 1.31～1.33 という一覧は、現在のサポート対象として提示されているものではありません。Helm upgrade で crds/ が自動的に更新されることはありません。0.9.4 リリースと CRD の変更を、別のプロセスで確認してください。

デフォルトの rbac.mode=unrestricted は、広範なクラスターアクセスを許可します。以下の例では aggregation モードをレンダリングしていますが、このモードにも CRD、RGD、GraphRevisions、ConfigMaps に対する基本権限が含まれます。生成されたアプリケーション API と子リソースへの権限を追加してください。この ClusterRole は例のリソースタイプへのアクセスを許可し、クラスター全体へのアクセスを付与する可能性があります。信頼されたプラットフォーム管理者が、RGD と aggregation ラベルを管理する必要があります。

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: kro:controller:reviewed-nginxapps
  labels:
    rbac.kro.run/aggregate-to-controller: "true"
rules:
  - apiGroups: [platform.example.com]
    resources: [nginxapps]
    verbs: [get, list, watch, create, update, patch, delete]
  - apiGroups: [platform.example.com]
    resources: [nginxapps/status, nginxapps/finalizers]
    verbs: [get, update, patch]
  - apiGroups: [apps]
    resources: [deployments]
    verbs: [get, list, watch, create, update, patch, delete]
  - apiGroups: [""]
    resources: [services]
    verbs: [get, list, watch, create, update, patch, delete]
  - apiGroups: [networking.k8s.io]
    resources: [ingresses]
    verbs: [get, list, watch, create, update, patch, delete]
```

## NginxApp の完全な例

RGD、インスタンス、RBAC のファイルは examples/platform/kro にもあります。Ingress はデフォルトで無効です。有効にする前に、承認済みの IngressClass/コントローラー、ホストの DNS、同じ Namespace 内の TLS Secret を用意してください。文字列 className=internal だけでは、内部ロードバランサーは構成されません。この例では、インスタンスから `ingress.className` と `ingress.host` を直接設定できます。そのため、マルチテナントクラスターでは、別のチームのホストを乗っ取るために利用されるおそれがあります。本番環境の RGD では、クラスを固定し、ホストをインスタンス名と Namespace から導出してください。

このイメージでは、Helm の例と同じ nginx-unprivileged タグを使用しています。非 root UID、読み取り専用のルートファイルシステム、/tmp ボリュームを設定していますが、イメージの実行はテストしていません。デプロイ前に、ダイジェスト、アーキテクチャ、ポリシーを確認してください。

### ResourceGraphDefinition

```yaml
apiVersion: kro.run/v1alpha1
kind: ResourceGraphDefinition
metadata:
  name: reviewed-nginxapps
spec:
  schema:
    apiVersion: v1alpha1
    group: platform.example.com
    kind: NginxApp
    scope: Namespaced
    spec:
      replicas: integer | default=2 minimum=1 maximum=5
      image: string | default="nginxinc/nginx-unprivileged:1.30.6-alpine"
      ingress:
        enabled: boolean | default=false
        className: string | default="internal"
        host: string | default="app.example.com"
        tlsSecret: string | default="app-tls"
    status:
      availableReplicas: ${deployment.status.availableReplicas}
      serviceIP: ${service.spec.clusterIP}
  resources:
    - id: deployment
      readyWhen:
        - ${deployment.status.availableReplicas >= deployment.spec.replicas}
        - ${deployment.status.observedGeneration >= deployment.metadata.generation}
      template:
        apiVersion: apps/v1
        kind: Deployment
        metadata:
          name: ${schema.metadata.name}
          namespace: ${schema.metadata.namespace}
          labels:
            app.kubernetes.io/name: ${schema.metadata.name}
        spec:
          replicas: ${schema.spec.replicas}
          selector:
            matchLabels:
              app.kubernetes.io/name: ${schema.metadata.name}
          template:
            metadata:
              labels:
                app.kubernetes.io/name: ${schema.metadata.name}
            spec:
              automountServiceAccountToken: false
              securityContext:
                runAsNonRoot: true
                runAsUser: 101
                runAsGroup: 101
                fsGroup: 101
                seccompProfile:
                  type: RuntimeDefault
              containers:
                - name: web
                  image: ${schema.spec.image}
                  ports:
                    - name: http
                      containerPort: 8080
                  securityContext:
                    allowPrivilegeEscalation: false
                    readOnlyRootFilesystem: true
                    capabilities:
                      drop: [ALL]
                  resources:
                    requests:
                      cpu: 100m
                      memory: 64Mi
                    limits:
                      cpu: 500m
                      memory: 128Mi
                  readinessProbe:
                    httpGet:
                      path: /
                      port: http
                  volumeMounts:
                    - name: tmp
                      mountPath: /tmp
              volumes:
                - name: tmp
                  emptyDir:
                    sizeLimit: 64Mi
    - id: service
      template:
        apiVersion: v1
        kind: Service
        metadata:
          name: ${schema.metadata.name}
          namespace: ${schema.metadata.namespace}
          labels:
            app.kubernetes.io/name: ${schema.metadata.name}
        spec:
          type: ClusterIP
          selector: ${deployment.spec.selector.matchLabels}
          ports:
            - name: http
              port: 8080
              targetPort: http
    - id: ingress
      includeWhen:
        - ${schema.spec.ingress.enabled}
      template:
        apiVersion: networking.k8s.io/v1
        kind: Ingress
        metadata:
          name: ${schema.metadata.name}
          namespace: ${schema.metadata.namespace}
          labels:
            app.kubernetes.io/name: ${schema.metadata.name}
        spec:
          ingressClassName: ${schema.spec.ingress.className}
          tls:
            - hosts:
                - ${schema.spec.ingress.host}
              secretName: ${schema.spec.ingress.tlsSecret}
          rules:
            - host: ${schema.spec.ingress.host}
              http:
                paths:
                  - path: /
                    pathType: Prefix
                    backend:
                      service:
                        name: ${service.metadata.name}
                        port:
                          number: 8080
```

### インスタンス

```yaml
apiVersion: platform.example.com/v1alpha1
kind: NginxApp
metadata:
  name: reviewed-web
  namespace: example
spec:
  replicas: 2
  image: nginxinc/nginx-unprivileged:1.30.6-alpine
  ingress:
    enabled: false
    className: internal
    host: app.example.com
    tlsSecret: app-tls
```

schema.spec の SimpleSchema では、型、デフォルト値、境界値を記述します。kro はこれを生成された CRD の OpenAPI スキーマに変換します。CEL の schema.metadata/spec はインスタンスを参照し、deployment/service はリソース ID を参照します。投影するステータスは schema.status の下に定義してください。

この例の readyWhen は、Deployment 自身の availableReplicas と observedGeneration を確認します。readiness 条件がない場合、リソースの存在と参照の解決だけで処理が進むことがあります。readyWhen は Boolean 値を返し、自身のリソース ID だけを参照する必要があります。アプリケーションの SLO とデータベースのチェックは別途行います。

Service は Deployment の selector を参照し、Ingress は Service 名を参照するため、依存関係が作られます。相互に依存しないリソースは同じウェーブで処理できますが、循環依存は拒否されます。includeWhen は条件付きでリソースを含めるかどうかを制御し、条件が変わるとリソースの追加や刈り込みを行う場合があります。既存リソースへの externalRef は、そのリソースを作成または削除するために所有権を取得することとは異なります。

### 適用順序と確認

承認済みのクラスターでは、確認済みの RBAC と RGD を適用し、RGD が Active であり、生成された nginxapps.platform.example.com CRD が Established であることを確認してから、インスタンスを適用します。kubectl apply が成功しても、グラフのコンパイルやアプリケーションの準備完了が証明されるわけではありません。

```bash
kubectl get rgd reviewed-nginxapps -o yaml
kubectl get graphrevisions \
  -l internal.kro.run/resource-graph-definition-name=reviewed-nginxapps
kubectl get crd nginxapps.platform.example.com -o yaml
kubectl get nginxapps.platform.example.com reviewed-web -n example -o yaml
kubectl get deployments,services,ingresses -n example \
  -l app.kubernetes.io/name=reviewed-web
```

## GraphRevisions と変更

バージョン 0.9.4 では、RGD の spec が変更されると、不変の GraphRevisions が記録され、コンパイルされます。最新のリビジョンに失敗しても、以前のリビジョンに自動的にフォールバックすることはなく、インスタンスの処理が停止する場合があります。GraphAccepted、GraphVerified、GraphRevisionsResolved、およびエラーメッセージを確認し、有効な spec を適用してください。

GraphRevision は internal.kro.run API です。安定した外部ツールの契約があると仮定せず、確認や診断に使用してください。Git の spec を元に戻しても、新しいリビジョンでの検証が必要です。また、データベースのデータや外部への影響がトランザクションとしてロールバックされるわけではありません。

RGD 内では、Group、kind、apiVersion、scope は変更できません。互換性のあるスキーマの進化と新しい API への移行を区別し、既存のインスタンスと保存データを確認してください。変換 Webhook が自動的に生成されると想定しないでください。

## 削除と所有権

インスタンスが削除されると、kro は ApplySet のインベントリと削除ウェーブを使って依存先を先に削除し、管理対象リソースがなくなるまで finalizer を保持します。子リソースの finalizer によって、その後のウェーブがブロックされる場合があります。外部参照は読み取り専用であり、kro によって削除されることはありません。

すべての子リソースが直ちにガベージコレクションされるという説明は正確ではありません。ResourcesReady=Unknown/UnderDeletion、インベントリ、子リソースの finalizer を確認してください。コントローラーを削除する前に、インスタンス、RGD、CRD、データのクリーンアップと保持を計画してください。CRD を削除すると、インスタンスデータにも影響します。

## 移行と運用

Helm と kro が同じオブジェクトを奪い合わないように、名前、selector、所有権、フィールドマネージャー、GitOps コントローラーを確認してください。検証済みの新しい名前のグラフを使ったトラフィック切り替えか、レビュー済みの所有権移管プロセスを選択してください。StatefulSets、PVC、データベースを所有するリリースを安易にアンインストールして移行しないでください。

環境間で同じ API 契約とレビュー済みのイメージダイジェストを使用し、Namespace、レプリカ、Ingress、ポリシーごとに別々のインスタンスを用意してください。ApplicationSet などのフリート管理ツールでは、各ターゲットクラスターに kro、RGD、権限が必要です。kro が任意のリモートクラスターに自動接続することはありません。

ステートフルアプリケーションには、引き続きデータベース Operator またはマネージドサービスのバックアップ、復元、フェイルオーバー、移行の動作が必要です。リソースの調整だけではデータを復旧できません。グラフの規模と権限を制限し、再利用可能な単位を定義して、有用なステータスだけを公開してください。Secret の内容をステータス、ラベル、ログにコピーしないでください。

## EKS マネージド kro

EKS Capabilities の kro 機能は、AWS が所有するインフラストラクチャ上で同じ upstream コントローラー（実測値 `0.9.4-eks-1`）を実行します。2026年10月のテストでは、この章の `NginxApp` RGD を変更して Ingress クラスとホストを固定しました。CEL 式は変更なしで動作し、インスタンスのライフサイクル時間も OSS と一致しました。異なるのは権限と運用です。

- デフォルトのアクセスエントリポリシー `AmazonEKSKROPolicy` が対象とするのは `kro.run` と CRD だけです。上記の `kro:controller:reviewed-nginxapps` などの ClusterRole を、アクセスエントリ上の Kubernetes グループにバインドしてください。バインドしない場合、RGD は forbidden ではなく、`cache sync timeout` を伴う `ControllerReady=False` を報告します。ルールは同じで、バインド方法（aggregation ラベルではなくグループ）が異なるだけです。
- バージョンは AWS が選択するため、固定できません。コントローラーフラグとリソース制限も変更できません。
- Namespace 内に子リソースと同じ名前の CR が存在する場合、kro はそれを引き継いで上書きします（OSS でも同様です）。子リソース名には RGD 固有のサフィックスを追加してください。

測定値と選定の指針については、[EKS Capabilities](../eks/13-eks-capabilities.md) を参照してください。

## 検証と参考資料

元の 504 行のガイド2本と423行のクイズ2本をレビューしました。各言語で、固有のコードブロック16個と設問トピック20件を確認しています。公式 kro 0.9.4 Chart を aggregation モードでレンダリングし、RGD の構造を確認しました。依存関係にある cel-go 0.31.0 で、公開されている固有の式14個をコンパイルして評価しました。Ingress の有効・無効、レプリカ数の不足、古い observedGeneration を含む合成ケースを4件検証しました。

これらは動的な合成入力を使った CEL の検査であり、kro グラフコンパイラー全体、Kubernetes API の検出、生成された CRD による Admission、稼働中のコントローラーによる検証ではありません。コンテナ、Ingress/TLS、データベース、クラスターリソースは実行していません。

- [kro 0.9.4](https://github.com/kubernetes-sigs/kro/releases/tag/v0.9.4)
- [バージョン指定の API とソース](https://github.com/kubernetes-sigs/kro/tree/v0.9.4)
- [RGD スキーマ](https://github.com/kubernetes-sigs/kro/blob/v0.9.4/website/docs/docs/concepts/rgd/01-schema.md)
- [アクセス制御](https://github.com/kubernetes-sigs/kro/blob/v0.9.4/website/docs/docs/advanced/01-access-control.md)
- [グラフのリビジョン](https://github.com/kubernetes-sigs/kro/blob/v0.9.4/website/docs/docs/advanced/05-graph-revisions.md)
- [インスタンスの削除](https://github.com/kubernetes-sigs/kro/blob/v0.9.4/website/docs/docs/advanced/06-instance-deletion.md)

[kro クイズ](../quizzes/platform-engineering/03-kro-quiz.md)
