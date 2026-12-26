# ランタイムセキュリティ

> **最終更新日**: 2026年10月16日
> **検証ベースライン**: Falco 0.45.0 / chart 9.2.0、Falcosidekick 2.35.0 / chart 0.14.0、Tetragon 1.7.1。実際のカーネル、OS、ノードタイプがサポートされていることを確認してください。

ランタイムセキュリティは、プロセス、ファイル、ネットワークのアクティビティを監視し、検証済みのポリシーによって選択した操作を制限します。**アラートは侵害の証拠ではありません。検知と防止には、それぞれ別のテストが必要です。** このガイドは、ローカルのCLI、スキーマ、Helm、合成イベントを使用して確認しました。実際のクラスター、カーネルBPFプログラム、通知チャネルは使用していません。

<span id="container-runtime-threats"></span>
<span id="detection-technologies"></span>

## ランタイム脅威の全体像

| 観測ポイント | 確認できる内容 | 限界 |
|---|---|---|
| Syscall／カーネルフック | プロセス実行、ファイルアクセス、接続試行 | イベントの欠落、権限、カーネルサポート、フィルターを確認する |
| Kubernetes監査 | APIリクエスト元、動詞、オブジェクト、応答ステータス | Pod内のすべてのプロセス／ファイル操作は確認できない |
| ネットワークフロー | 接続、ドロップ、ポリシー判定 | ポートや暗号化された接続だけでは、悪意があるとは判断できない |
| イメージ／Admissionポリシー | 脆弱性、署名、Pod設定 | デプロイ後のすべての動作を検知するわけではない |

eBPFだけで、オーバーヘッドが低いことや安全性が保証されるわけではありません。実際のノードでフック、イベント量、フィルタリング、出力コスト、CPU、メモリを測定してください。コマンド名がインジケーターと一致するというだけで、本番環境のプロセスを自動的に強制終了しないでください。

ランタイムツールは、発生中の動作を監視します。ノードで自動的に起動するよう設定されているものと、それらのファイルを配置した人物については、別途インベントリーが必要です。[systemdの自動起動とファイルの出所に関する原則](../basics/07-systemd-autostart-file-origin.md)を参照してください。

<span id="default-rule-examples"></span>

## Falco

### Falcoの概要

Falcoはイベントをルールと照合します。一般的なsyscallの流れは `Linux event → modern eBPF/kmod capture → Falco filter/rule → JSON output → Falcosidekick → notification/storage` です。SlackとPagerDutyは下流の統合先であり、Falcoルールエンジン内蔵のSlackクライアントではありません。

0.45.0のディストリビューションにはcontainer plugin 0.7.4が同梱されています。このプラグインはcontainer.idなどのフィールドを提供するため、すべてのプラグインを無効にすると、それらのフィールドを使うルールをコンパイル／実行できなくなります。ランタイムソケット、Kubernetesメタデータの収集、アクセス権限を確認してください。

### Falcoのインストール（EKS）

この例は、ホストへのアクセスを管理できるLinux EC2ノードを対象にしています。DaemonSetがFargateや、その他の制限されたホスト上で動作すると想定しないでください。modern eBPFに必要なカーネル、BTF、ケイパビリティの要件を確認してください。Chart 9.2.0は、明示的なドライバー種別 `modern_ebpf` と `kmod` をサポートしています。古い `ebpf` 設定は残さないでください。

[サンプルディレクトリ](https://github.com/Atom-oh/kubernetes-docs/tree/main/examples/security/runtime-security)をダウンロードし、`examples/security/runtime-security` から次のコマンドを実行してください。[サンプルREADME](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/security/runtime-security/README.md)では、3つのvaluesファイルとルールについて説明しています。

```bash
helm repo add falcosecurity https://falcosecurity.github.io/charts
helm repo update falcosecurity
helm upgrade --install falcosidekick falcosecurity/falcosidekick \
  --version 0.14.0 --namespace falco --create-namespace \
  --values falcosidekick-values.yaml
helm upgrade --install falco falcosecurity/falco \
  --version 9.2.0 --namespace falco \
  --values falco-values.yaml
```

Sidekick chartのappVersionはデフォルトのイメージタグと異なるため、この例ではimage.tagを2.35.0に明示的に固定しています。出力用の認証情報SecretとPrometheus Operator CRDを先に準備してください。SecretがないとPodを起動できない場合があります。最小限のラボでは、使用しない通知／メトリクスのオプションを無効にしてください。

```yaml
driver:
  kind: modern_ebpf
metrics:
  enabled: true
serviceMonitor:
  create: true
falcosidekick:
  enabled: false
falco:
  json_output: true
  json_include_output_property: true
  http_output:
    enabled: true
    url: http://falcosidekick.falco.svc:2801
customRules:
  documentation-rules.yaml: |-
    - macro: doc_spawned
      condition: evt.type in (execve, execveat) and evt.res = SUCCESS
    - macro: doc_container
      condition: container.id != host
    - rule: Documentation shell execution
      desc: Observe successful shell process execution in a container; not proof of compromise.
      condition: doc_spawned and doc_container and proc.name in (bash, sh, dash, zsh)
      output: Shell process observed (proc=%proc.name command=%proc.cmdline container=%container.id)
      priority: NOTICE
      tags:
      - documentation
      - process
    - rule: Documentation service account token read
      desc: Observe read access to the default projected service account token path; legitimate
        clients also read it.
      condition: evt.type in (open, openat, openat2) and evt.is_open_read
        = true and fd.num >= 0 and doc_container and fd.name startswith /var/run/secrets/kubernetes.io/serviceaccount/
      output: Service account path read (proc=%proc.name file=%fd.name container=%container.id)
      priority: NOTICE
      tags:
      - documentation
      - credential_access
```


この設定は、別途インストールしたfalcosidekickのClusterIP ServiceにHTTPで送信します。同じnamespaceにあるだけでは、通信の認証や暗号化は行われません。実際の信頼境界に応じてアクセス制御とTLS/mTLSを設定し、ノードとFalcoの接続性を確認してください。Falcoではjson_outputやhttp_outputのようなsnake_case形式のフィールドを使用します。古いjsonOutput/httpOutputや、削除されたgrpc設定では0.45.0のスキーマ検証に失敗します。

### Falcoのルール構造

これらのルールは、必要なマクロを独自に定義しており、デフォルトのルール名を置き換えません。既存のルールを意図的に変更する場合は、固定したルールセットの上書き構文を使用してください。

```yaml
- macro: doc_spawned
  condition: evt.type in (execve, execveat) and evt.res = SUCCESS
- macro: doc_container
  condition: container.id != host
- rule: Documentation shell execution
  desc: Observe successful shell process execution in a container; not proof of compromise.
  condition: doc_spawned and doc_container and proc.name in (bash, sh, dash, zsh)
  output: Shell process observed (proc=%proc.name command=%proc.cmdline container=%container.id)
  priority: NOTICE
  tags:
  - documentation
  - process
- rule: Documentation service account token read
  desc: Observe read access to the default projected service account token path; legitimate
    clients also read it.
  condition: evt.type in (open, openat, openat2) and evt.is_open_read
    = true and fd.num >= 0 and doc_container and fd.name startswith /var/run/secrets/kubernetes.io/serviceaccount/
  output: Service account path read (proc=%proc.name file=%fd.name container=%container.id)
  priority: NOTICE
  tags:
  - documentation
  - credential_access
```


enterイベントの削除後、Falco 0.45.0ではevt.dirが非推奨であるという警告が出ます。これらの例では、成功したexecイベントとreadイベントを直接選択します。正規のKubernetesクライアントもサービスアカウントトークンを読み取るため、読み取りのシグナルだけでは「不正アクセス」を意味しません。ワークロードのベースライン、承認済みバイナリ、PodのIDと組み合わせてください。

### カスタムルールの作成

| パターン | 考えられるシグナル | 必要な留意点 |
|---|---|---|
| マイニングの疑い | プロセス名、pool／stratumの文字列、通常と異なるリソース使用 | 名前の変更や正当な計算処理により、ヒューリスティックが無効になったり、誤検知したりする可能性がある |
| リバースシェルの疑い | shellのargvに含まれる接続文字列、通常とは異なる外向きフロー | execイベントのfd.nameは、ネットワーク接続の証拠ではない |
| 権限昇格 | 認証情報の変更、SUID設定、ケイパビリティ | user.uid/proc.uid/proc.suidの意味と、操作の成功を確認する |
| 侵入の疑い | namespace／host-pathへのアクセス、通常とは異なるマウント | nsenterや`/.dockerenv`の文字列があっても、侵入の成功を示すものではない |

ルールのコンパイルでは、検知の有効性は測定できません。段階的に展開する前に、合成／承認済みのラボイベント、通常のワークロード、メタデータの欠落、ドロップカウンターをテストしてください。引数、パス、ログには秘密情報が含まれる場合があります。イベントフィールド、保持期間、アクセスを制限してください。

### Falcoアラートの設定

```yaml
config:
  existingSecret: falcosidekick-output-credentials
  slack:
    minimumpriority: warning
  pagerduty:
    minimumpriority: critical
  aws:
    region: ap-northeast-2
    cloudwatchlogs:
      loggroup: /falco/alerts
      logstream: documentation
      minimumpriority: warning
  elasticsearch:
    minimumpriority: warning
    checkcert: true
webui:
  enabled: false
serviceMonitor:
  enabled: true
image:
  tag: 2.35.0
```


falcosidekick-output-credentialsは、envFromを通じて読み取られる同一namespace内の既存Secretです。SLACK_WEBHOOKURL、PAGERDUTY_ROUTINGKEY、ELASTICSEARCH_HOSTPORT/USERNAME/PASSWORDなど、承認された出力先に必要な変数だけを、利用中のシークレット管理プロセスを通して設定してください。Helm valuesに`${ELASTIC_PASSWORD}`を書いても、シェルによる置換は実行されません。Git、コマンドライン、レビューのログに認証情報を露出させないでください。

AWSの設定はconfig.awsの下に配置します。ワークロードIDを確認し、IAMアクション／リソースの範囲を対象のロググループ／ストリームに限定してください。minimumpriorityで使えるのはemergency/alert/critical/error/warning/notice/informational/debugであり、`high`ではありません。各出力先の有効化条件、再試行、障害メトリクスを確認してください。この例ではWeb UIを無効にしています。

<span id="tetragon-installation"></span>
<span id="tracingpolicy-basic-structure"></span>
<span id="process-monitoring"></span>

## Tetragon

### Tetragonの概要

TetragonはCilium CNIとは独立して実行できます。組み込みのprocess_exec/exitイベントと、追加のTracingPolicyフックを区別してください。データの流れは `kernel hook → selector → Post/supported action → JSON/gRPC/metrics` です。Kubernetes CRD自体がカーネル内で実行されるわけではありません。

```bash
helm repo add cilium https://helm.cilium.io
helm repo update cilium
helm upgrade --install tetragon cilium/tetragon \
  --version 1.7.1 --namespace kube-system --values tetragon-values.yaml
```

```yaml
tetragon:
  enableProcessCred: true
  enableProcessNs: true
```


Operator／CRDの準備状況と、各ノードのカーネル、BTF、ケイパビリティを確認してください。Helmによるレンダリングだけでは、フックがアタッチされたことは確認できません。namespaceを指定した例はdemo-appのワークロードを対象にしています。選択したポリシー種別とフックで、有効な適用範囲を確認してください。

### ファイルアクセスの監視

```yaml
apiVersion: cilium.io/v1alpha1
kind: TracingPolicyNamespaced
metadata:
  name: documentation-file-observe
  namespace: demo-app
spec:
  kprobes:
  - call: security_file_permission
    syscall: false
    args:
    - index: 0
      type: file
    - index: 1
      type: int
    selectors:
    - matchArgs:
      - index: 0
        operator: Prefix
        values:
        - /etc/shadow
        - /root/.ssh/
      - index: 1
        operator: Mask
        values:
        - '4'
      matchActions:
      - action: Post
```


`security_file_permission(struct file *, int mask)`の第2引数は権限マスクです。MAY_READ=4、MAY_WRITE=2です。引数が1つのsecurity_file_open関数に「index 1 = open flags」を割り当てるのは誤りです。OpenフラグO_WRONLY=1/O_RDWR=2も、この権限マスクとは異なります。このフックだけでは、すべてのmmap／truncate／ファイル変更を監視できません。

### ネットワークの監視

```yaml
apiVersion: cilium.io/v1alpha1
kind: TracingPolicyNamespaced
metadata:
  name: documentation-outbound-observe
  namespace: demo-app
spec:
  kprobes:
  - call: tcp_connect
    syscall: false
    args:
    - index: 0
      type: sock
    selectors:
    - matchArgs:
      - index: 0
        operator: DPort
        values:
        - '22'
        - '4444'
        - '5555'
      matchActions:
      - action: Post
```


tcp_connectはTCP接続の試行を監視します。宛先ポートだけでは、通信が悪意のあるものだとも、ポリシーによって拒否されたとも判断できません。UDPポート53のアクティビティから、完全なDNSの問い合わせ／応答分析を行うことはできません。適切なDNSテレメトリーの経路を使用してください。

### ランタイムでの強制適用

まずPost／監視動作から始め、通常の操作と誤検知を確認してください。Sigkillはシグナルを送信しますが、フックやカーネルの動作によっては、すでに発生した影響を取り消せません。戻り値の上書きには、サポート対象のsyscall／security関数、カーネル設定、適切なエラー結果が必要です。任意のkprobeがすべてこれをサポートするわけではありません。

ファイル名やargvの文字列だけを根拠に、マイニングやリバースシェルをあらゆる環境で防止できると主張しないでください。execveのargvはポインターの配列であり、単一の文字列引数ではありません。単一の文字列として読み取っても、意図したとおりに完全なコマンドラインを調べることにはなりません。プロセスイベントの引数フィルタリングとカーネルアクションを区別し、承認済みの限定的なラボで強制適用を検証してください。

### Tetragon CLIの使用方法

```bash
kubectl exec -n kube-system ds/tetragon -c tetragon -- tetra getevents -o json
kubectl exec -n kube-system ds/tetragon -c tetragon -- \
  tetra getevents -o compact --namespace production --process curl
# Filter stored synthetic events locally:
tetra getevents -o json --namespace demo-app < events.jsonl
```

DaemonSetを指定して実行すると、1つのPod／ノードのエージェントが選択されます。これはクラスター全体の集約ではありません。ここでは標準入力を使うフィルタリング経路のみを検証しました。1.7.1のtetra tracingpolicy modifyの実装はgRPCクライアントも作成するため、オフラインの検証には使用していません。

<span id="feature-comparison-table"></span>
<span id="use-case-recommendations"></span>

## FalcoとTetragonの比較

| 基準 | Falco | Tetragon |
|---|---|---|
| ポリシー | イベント条件とルールセット | カーネルフック、セレクター、アクション |
| 一般的な用途 | 通知／ストレージ連携を伴う検知 | プロセスの可視化と明示的なフックによる強制適用 |
| 運用上の確認事項 | ドライバー／プラグイン／ランタイムのメタデータとイベントの欠落 | BTF／フックのサポート、ポリシーの適用範囲、副作用 |
| パフォーマンス | 実際の負荷でCPU／メモリ／イベント欠落を測定する | 同じワークロードを使用する。eBPFだけでは優位性は確認できない |

両方をデプロイすることが、常に最善とは限りません。収集の重複、ノード権限、コスト、運用の複雑さ、必要な強制適用を考慮してください。

## Kubernetes監査ログ

### 監査ポリシーの設定

このポリシーは、**自己管理型のKubernetes APIサーバー**向けです。EKSでは、このYAMLを適用してもマネージド監査ポリシーは置き換わりません。EKSのコントロールプレーン監査ログを有効にし、CloudWatchへのアクセス、保持期間、暗号化を設定してください。

```yaml
apiVersion: audit.k8s.io/v1
kind: Policy
omitStages:
- RequestReceived
rules:
- level: Metadata
  resources:
  - group: ''
    resources:
    - secrets
    - serviceaccounts/token
- level: Metadata
  resources:
  - group: ''
    resources:
    - pods/exec
    - pods/attach
    - pods/portforward
- level: Request
  resources:
  - group: rbac.authorization.k8s.io
    resources:
    - roles
    - rolebindings
    - clusterroles
    - clusterrolebindings
  verbs:
  - create
  - update
  - patch
  - delete
- level: Metadata
```


Secretsとserviceaccounts/tokenのRequest／RequestResponseログでは、認証情報の本文が永続化される可能性があるため、Metadataを使用してください。監査ルールは最初に一致したものが適用されます。機密リソースのルールを先に配置してください。system:anonymousだけでは、すべての認証失敗を記録できません。監査ステージ、responseStatus、認証ログを調査してください。execの監査レコードは、ターミナルセッション内で実行されたすべてのコマンドの記録ではありません。

### EKS監査ログの分析

```text
fields @timestamp, user.username, verb, objectRef.resource, objectRef.name, responseStatus.code
| filter objectRef.resource = "secrets"
| sort @timestamp desc
| limit 100
```

これはCloudWatch Logs Insightsのクエリであり、Bashではありません。403は拒否された応答です。成功した読み取りは別に分類してください。ログを有効にした後で収集を確認し、保持期間を設定してください。

<span id="cryptocurrency-mining-detection"></span>
<span id="reverse-shell-detection"></span>
<span id="privilege-escalation-detection"></span>

## ランタイム脅威の検知パターン

Seccompはsyscallを制限しますが、拒否されても必ずしもプロセスが終了するとは限りません。アクションにはERRNO、kill、notifyを返すものがあります。RuntimeDefaultはランタイムのプロファイルを意味します。明示的に設定するか、kubeletのseccompDefaultを確認してください。Kubernetes 1.27以降であっても、すべてのPodに自動適用されるわけではありません。

AppArmorには、ノードのサポートとプロファイルの読み込みが必要です。Complainモードでは通常の違反が記録されますが、明示的なdenyルールは引き続きブロックできます。readOnlyRootFilesystemはコンテナのsecurityContextフィールドです。書き込み可能なボリューム、ネットワークアクセス、メモリの悪用は防げません。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: runtime-security-demo
  namespace: demo-app
  labels:
    app: runtime-security-demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
  - name: app
    image: registry.example.com/team/app:REPLACE_WITH_APPROVED_VERSION
    securityContext:
      allowPrivilegeEscalation: false
      readOnlyRootFilesystem: true
      capabilities:
        drop:
        - ALL
    resources:
      requests:
        cpu: 100m
        memory: 64Mi
      limits:
        cpu: 500m
        memory: 128Mi
    volumeMounts:
    - name: tmp
      mountPath: /tmp
  volumes:
  - name: tmp
    emptyDir:
      sizeLimit: 64Mi
```


現在のGuardDuty Runtime MonitoringはEKS EC2ノードとEKS Auto Modeをサポートしますが、EKS Hybrid NodesやEKS Fargateはサポートしません。公式のOS／カーネル／アーキテクチャ／エージェントバージョン対応表と、カバレッジの正常性を確認してください。この機能を有効にしても、すべてのノードが正常にカバーされているとは限りません。

Hubbleの `--verdict DROPPED` はドロップを示しますが、すべてのドロップがNetworkPolicyによる拒否とは限りません。ドロップ理由とポリシー判定を併せて確認してください。

<span id="forensics-container"></span>

## インシデント対応

### Podの隔離手順

NetworkPolicyの許可ルールは、通常、和集合として適用されます。ingress／egressリストが空のポリシーを追加しても、別のポリシーで許可されている接続は上書きされません。アプリのラベルは、そのアプリに属する複数のPodを選択する可能性があります。

1. namespace、Pod UID、ノード、オーナー、既存のネットワークポリシーを特定します。
2. 承認済みの隔離手段を選択します。CNI固有の明示的な拒否や、既存の許可設定の変更を行う場合は、対象、影響、復旧方法を正確に確認します。
3. 確立済みの接続と新規接続をテストし、hostNetwork、ノードの通信、CNIの制約を考慮します。
4. 証拠を保全し、隔離、中断、復旧の判断を記録します。

### 証拠の収集とフォレンジック

```bash
#!/usr/bin/env bash
# Authorized read-only Kubernetes API collection. Sensitive output stays in a private directory.
set -euo pipefail
if [[ $# -ne 3 ]]; then
  printf 'Usage: %s NAMESPACE POD OUTPUT_DIRECTORY\n' "$0" >&2
  exit 2
fi
namespace=$1
pod_name=$2
evidence_dir=$3
if [[ ! $namespace =~ ^[a-z0-9]([-a-z0-9]*[a-z0-9])?$ ]] || [[ ! $pod_name =~ ^[a-z0-9]([-a-z0-9.]*[a-z0-9])?$ ]]; then
  printf 'Invalid namespace or pod name\n' >&2
  exit 2
fi
umask 077
mkdir -- "$evidence_dir"
kubectl get pod "$pod_name" -n "$namespace" -o json > "$evidence_dir/pod.json"
kubectl describe pod "$pod_name" -n "$namespace" > "$evidence_dir/describe.txt"
kubectl logs "$pod_name" -n "$namespace" --all-containers=true --timestamps=true > "$evidence_dir/logs.txt"
# Previous logs may not exist. Record this separately instead of calling collection complete silently.
if ! kubectl logs "$pod_name" -n "$namespace" --all-containers=true --previous=true --timestamps=true > "$evidence_dir/previous-logs.txt" 2> "$evidence_dir/previous-logs-error.txt"; then
  printf 'Previous logs unavailable; inspect previous-logs-error.txt\n' >&2
fi
(
  cd -- "$evidence_dir"
  sha256sum -- pod.json describe.txt logs.txt previous-logs.txt previous-logs-error.txt > SHA256SUMS
)
printf 'API evidence written to %s. This is not a memory or filesystem snapshot.\n' "$evidence_dir"
```


このスクリプトはAPIを通じてPodのメタデータとログを収集し、チェックサムを記録します。実際のクラスターではなく、失敗ケースや、0700のプライベートな出力ディレクトリも含むサブプロセスの代替を使ってテストしました。Podのspecやログには、秘密情報や個人情報が含まれる場合があります。承認済みのストレージとアクセス制御を使用してください。

新しいフォレンジックPodが、対象ノード上で自動的に実行されたり、対象プロセスのnamespaceを共有したりするわけではありません。hostPath /proc、SYS_PTRACE、NET_ADMINは大きなアクセス権限を付与します。必要な場合は、承認された手順に従ってください。emptyDirは永続的な証拠保管先ではありません。エフェメラルコンテナの`/`をアーカイブしても、対象コンテナのファイルシステムスナップショットになるとは限りません。

<span id="falco-to-elasticsearch"></span>
<span id="prometheus-grafana-dashboard"></span>

<span id="siemsoar-integration"></span>

## SIEM／SOAR連携

ServiceMonitorのnamespace、セレクター、ポートを実際のServiceと照合してください。Falco chartにはメトリクス用Serviceがあり、FalcosidekickはHTTPポートでメトリクスを公開します。Sidekick chartがServiceMonitorをレンダリングするのは、monitoring.coreos.com/v1が利用可能な場合だけです。

```promql
sum by (priority) (rate(falcosecurity_falcosidekick_falco_events_total[5m]))
```

これはFalcosidekick 2.35.0の受信イベントカウンターです。元のfalco_events_totalを、どの環境にも当てはまるメトリクス名として扱わないでください。累積カウントと一定期間のレートを区別し、実際のラベル、リセット、出力失敗、スクレイプの欠落を確認してください。合成イベントを使ったSlack／PagerDuty／SIEM通知のテストであっても、受信者と運用プロセスに事前に連絡してください。

<span id="table-of-contents"></span>
<span id="recommendations"></span>

## まとめ

ローカルでの確認では、Falcoの2つのルール、4つの設定スキーマケース、3つのTetragon JSONフィルターと2つのCRD、3つのHelm chart、証拠収集スクリプトの成功／失敗各2ケースを検証しました。カーネルへのアタッチ、検知の有効性、実際の強制適用、GuardDutyのカバレッジ、監査／CloudWatchの収集、外部への通知は実行していません。

## 参考資料

- [FalcoのKubernetesインストール](https://falco.org/docs/setup/kubernetes/)
- [Falco 0.45.0の設定](https://github.com/falcosecurity/falco/blob/0.45.0/falco.yaml)
- [Falcosidekick 2.35.0の設定](https://github.com/falcosecurity/falcosidekick/blob/2.35.0/config_example.yaml)
- [TetragonのTracingPolicy](https://tetragon.io/docs/concepts/tracing-policy/)
- [Tetragonの強制適用](https://tetragon.io/docs/concepts/enforcement/)
- [Tetragon 1.7.1のファイル監視](https://github.com/cilium/tetragon/blob/v1.7.1/examples/quickstart/file_monitoring.yaml)
- [Kubernetes監査](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/)
- [NetworkPolicyのセマンティクス](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/)
- [AppArmor](https://kubernetes.io/docs/tutorials/security/apparmor/)
- [EKSコントロールプレーンログ](https://docs.aws.amazon.com/eks/latest/userguide/control-plane-logs.html)
- [GuardDuty EKSランタイム要件](https://docs.aws.amazon.com/guardduty/latest/ug/prereq-runtime-monitoring-eks-support.html)
- [MITRE ATT&CK Containers](https://attack.mitre.org/matrices/enterprise/containers/)
