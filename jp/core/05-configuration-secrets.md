# 設定とシークレット

> **サポート対象バージョン**: Kubernetes 1.35、1.36、1.37
> **最終更新日**: 2026年12月22日

Kubernetesでは、設定管理はアプリケーションの設定をコードから分離して管理するうえで重要な要素です。この章では、ConfigMap、Secret、環境変数、ボリュームを介した設定のマウントなど、Kubernetesの設定管理方法について詳しく説明します。

## ラボ環境のセットアップ

このドキュメントの例を実行するには、次のツールと環境が必要です。

### 必要なツール
- APIサーバーと同じマイナーバージョン、または1つ以内のマイナーバージョンのkubectl
- 動作するKubernetesクラスター（EKS、minikube、kindなど）

### 設定例のセットアップ

```bash
# Create namespace
kubectl create namespace config-demo

# Create ConfigMap
kubectl -n config-demo create configmap app-config \
  --from-literal=APP_ENV=production \
  --from-literal=APP_DEBUG=false \
  --from-literal=APP_PORT=8080

# Create Secret
kubectl -n config-demo create secret generic app-secrets \
  --from-literal=DB_USER=admin \
  --from-literal=DB_PASSWORD=s3cr3t \
  --from-literal=API_KEY=abcdef123456

# Create Pod using ConfigMap and Secret
kubectl -n config-demo apply -f - <<'EOF'
apiVersion: v1
kind: Pod
metadata:
  name: config-test-pod
spec:
  containers:
  - name: test-container
    image: busybox
    command: ["sh", "-c", 'test -n "$DB_PASSWORD" && echo "Secret available" && sleep 3600']
    env:
    - name: APP_ENV
      valueFrom:
        configMapKeyRef:
          name: app-config
          key: APP_ENV
    - name: DB_PASSWORD
      valueFrom:
        secretKeyRef:
          name: app-secrets
          key: DB_PASSWORD
  restartPolicy: Never
EOF

# Check Pod logs
kubectl -n config-demo logs config-test-pod
```

## 設定管理の概要

![クラスター管理者、GitOpsパイプライン、外部システムがConfigMapとSecretを作成し、Podはそれらを環境変数、ボリュームマウント、イメージプルシークレットとして使用します。また、高度な機能として、ConfigMapはサイドカーによる自動再読み込みに、SecretはKSOPSによる暗号化やVault Injectorによる動的な注入に利用されます。](../.gitbook/assets/en-core-05-configuration-secrets-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-05-configuration-secrets-0.html)

## 目次

1. [ConfigMap](#configmap)
2. [Secret](#secret)
3. [環境変数](#environment-variables)
4. [ボリュームを介した設定のマウント](#mounting-configuration-through-volumes)
5. [設定管理のベストプラクティス](#configuration-best-practices)
6. [Amazon EKSでの設定管理](#configuration-management-in-amazon-eks)

## ConfigMap

> **重要な概念**: ConfigMapは設定データをキーと値のペアで保存し、アプリケーションのコードと設定を分離します。

ConfigMapは、設定データをキーと値のペアで保存するAPIオブジェクトです。ConfigMapを利用すると、設定データをコンテナイメージから分離できるため、アプリケーションの移植性が高まります。

### ConfigMapとSecretの比較

| 機能 | ConfigMap | Secret |
|---------|-----------|--------|
| **目的** | 一般的な設定データ | 機密性の高い設定データ |
| **APIでの表現** | UTF-8の`data`またはbase64の`binaryData` | base64の`data`。書き込み時には`stringData`も使用可能 |
| **サイズ上限** | 1 MiB | 1 MiB |
| **保存時の暗号化** | APIサーバー／プラットフォームの設定による | APIサーバー／プラットフォームの設定による |
| **ボリュームタイプ** | configMap | secret |
| **用途** | 環境変数、設定ファイル | パスワード、トークン、証明書 |
| **自動更新** | ボリュームとしてマウントした場合、遅延する可能性がある | ボリュームとしてマウントした場合、遅延する可能性がある |

### ConfigMapの作成方法

ConfigMapはさまざまな方法で作成できます。

1. **命令型の作成**:

```bash
# Create from literal values
kubectl create configmap my-config --from-literal=key1=value1 --from-literal=key2=value2

# Create from file
kubectl create configmap my-config --from-file=config.properties

# Create from directory
kubectl create configmap my-config --from-file=config-dir/
```

2. **宣言型の作成**:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: my-config
data:
  # Simple key-value pairs
  database.host: "mysql"
  database.port: "3306"

  # File-like configuration
  config.yaml: |
    server:
      port: 8080
    logging:
      level: INFO
    features:
      enabled: true
```

### ConfigMapの利用方法

ConfigMapは次の方法で利用できます。

1. **環境変数として利用する**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: config-env-pod
spec:
  containers:
  - name: app
    image: nginx
    env:
    # Single key-value reference
    - name: DB_HOST
      valueFrom:
        configMapKeyRef:
          name: my-config
          key: database.host
    # All key-value references
    envFrom:
    - configMapRef:
        name: my-config
```

![ConfigMapのキーと値のデータ（key1、key2、config.properties）は、Podで3通りに利用できます。環境変数、マウントしたボリューム、コマンドライン引数です。環境変数を使う方法ではenv.key1/env.key2に、ボリュームを使う方法ではコンテナ内の/etc/config以下のファイルに対応します。](../.gitbook/assets/en-core-05-configuration-secrets-1.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-05-configuration-secrets-1.html)

### ConfigMapの作成

ConfigMapはさまざまな方法で作成できます。

#### 命令型

```bash
# Create from literal values
kubectl create configmap my-config --from-literal=key1=value1 --from-literal=key2=value2

# Create from file
kubectl create configmap my-config --from-file=config.properties

# Create from directory
kubectl create configmap my-config --from-file=config-dir/
```

#### 宣言型

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: my-config
data:
  # Simple key-value pairs
  key1: value1
  key2: value2
  # File-like configuration
  config.properties: |
    property1=value1
    property2=value2
  # JSON configuration
  config.json: |
    {
      "property1": "value1",
      "property2": "value2"
    }
```

### ConfigMapの利用

ConfigMapはPod内で次の方法により利用できます。

#### 環境変数として利用する

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: configmap-pod
spec:
  containers:
  - name: test-container
    image: busybox
    command: [ "/bin/sh", "-c", "env" ]
    env:
    # Use single key-value pair
    - name: SPECIAL_KEY
      valueFrom:
        configMapKeyRef:
          name: my-config
          key: key1
    # Use all key-value pairs as environment variables
    envFrom:
    - configMapRef:
        name: my-config
  restartPolicy: Never
```

#### ボリュームとしてマウントする

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: configmap-pod
spec:
  containers:
  - name: test-container
    image: busybox
    command: [ "/bin/sh", "-c", "ls /etc/config/" ]
    volumeMounts:
    - name: config-volume
      mountPath: /etc/config
  volumes:
  - name: config-volume
    configMap:
      name: my-config
  restartPolicy: Never
```

#### 特定のキーのみをマウントする

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: configmap-pod
spec:
  containers:
  - name: test-container
    image: busybox
    command: [ "/bin/sh", "-c", "cat /etc/config/key1" ]
    volumeMounts:
    - name: config-volume
      mountPath: /etc/config
  volumes:
  - name: config-volume
    configMap:
      name: my-config
      items:
      - key: key1
        path: key1
  restartPolicy: Never
```

### ConfigMapの更新

変更可能なConfigMapとSecretをボリューム全体としてマウントした場合、最終的には更新されます。遅延の長さは、kubeletの同期や変更検出／キャッシュの設定によって異なります。アプリケーションはファイルを読み直すか、再読み込みする必要があります。`subPath`マウントには更新が反映されません。実行中のプロセスの環境変数は変わらないため、新しい値を使うにはPodを再作成します（たとえば、Deploymentのロールアウトを実行します）。[ConfigMapボリュームの更新とファイル参照の仕組み](../kernel/05-configmap-volume-file-reference.md)では、inodeとファイルディスクリプターを使って、これらのケースで違いが生じる理由を説明しています。

```bash
kubectl edit configmap my-config
```

または

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: my-config
data:
  key1: updated-value1
  key2: value2
```

```bash
kubectl apply -f updated-configmap.yaml
```

## Secret

Secretは、パスワード、OAuthトークン、SSHキーなどの機密情報を保存するAPIオブジェクトです。SecretはConfigMapに似ていますが、機密データを保存するための追加のセキュリティ機能を備えています。

![Kubernetes Secretでサポートされるタイプ（Opaque、TLS、dockerconfigjson、basic-auth）と、base64エンコードおよびオプションのetcd暗号化ストレージを示しています。また、PodがSecretを利用する3つの方法、すなわち環境変数、マウントしたボリューム、イメージプルシークレットも示しています。](../.gitbook/assets/en-core-05-configuration-secrets-2.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-05-configuration-secrets-2.html)

### Secretのタイプ

Kubernetesには、さまざまなタイプのSecretが用意されています。

- **Opaque**: デフォルトのタイプで、任意のユーザー定義データを保存します。
- **kubernetes.io/service-account-token**: ServiceAccountトークンを保存します。
- **kubernetes.io/dockercfg**: `.dockercfg`ファイルのシリアライズ形式を保存します。
- **kubernetes.io/dockerconfigjson**: `.docker/config.json`ファイルのシリアライズ形式を保存します。
- **kubernetes.io/basic-auth**: Basic認証の認証情報を保存します。
- **kubernetes.io/ssh-auth**: SSH認証の認証情報を保存します。
- **kubernetes.io/tls**: TLS証明書とキーを保存します。
- **bootstrap.kubernetes.io/token**: ブートストラップトークンのデータを保存します。

### Secretの作成

Secretはさまざまな方法で作成できます。

#### 命令型

```bash
# Create from literal values
kubectl create secret generic my-secret --from-literal=username=admin --from-literal=password=secret

# Create from files
kubectl create secret generic my-secret --from-file=username=username.txt --from-file=password=password.txt

# Create TLS secret
kubectl create secret tls my-tls-secret --cert=path/to/cert.crt --key=path/to/key.key

# Create Docker registry secret
kubectl create secret docker-registry my-registry-secret \
  --docker-server=DOCKER_REGISTRY_SERVER \
  --docker-username=DOCKER_USER \
  --docker-password=DOCKER_PASSWORD \
  --docker-email=DOCKER_EMAIL
```

#### 宣言型

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: my-secret
type: Opaque
data:
  # base64 encoded values
  username: YWRtaW4=  # admin
  password: c2VjcmV0  # secret
```

また、`stringData`フィールドを使って、エンコードしていない値を指定することもできます。

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: my-secret
type: Opaque
stringData:
  # Unencoded values
  username: admin
  password: secret
```

### Secretの利用

SecretはPod内で次の方法により利用できます。

#### 環境変数として利用する

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: secret-pod
spec:
  containers:
  - name: test-container
    image: busybox
    command: ["/bin/sh", "-c", 'test -n "$USERNAME" && echo "Secret available"']
    env:
    # Use single key-value pair
    - name: USERNAME
      valueFrom:
        secretKeyRef:
          name: my-secret
          key: username
    # Use all key-value pairs as environment variables
    envFrom:
    - secretRef:
        name: my-secret
  restartPolicy: Never
```

#### ボリュームとしてマウントする

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: secret-pod
spec:
  containers:
  - name: test-container
    image: busybox
    command: [ "/bin/sh", "-c", "ls /etc/secret/" ]
    volumeMounts:
    - name: secret-volume
      mountPath: /etc/secret
  volumes:
  - name: secret-volume
    secret:
      secretName: my-secret
  restartPolicy: Never
```

#### イメージプルシークレット

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: private-image-pod
spec:
  containers:
  - name: private-image-container
    image: private-registry.example.com/my-app:v1
  imagePullSecrets:
  - name: my-registry-secret
```

### Secretのセキュリティに関する考慮事項

Secretはデフォルトでbase64エンコードされますが、これは暗号化ではありません。Secretのセキュリティを強化するには、次の方法を検討してください。

1. **etcdの暗号化**: etcdに保存されるSecretを暗号化します。
2. **RBAC**: Secretへのアクセスを制限します。
3. **ネットワークポリシー**: 対応している場合、APIや外部ストアへのネットワークアクセスを制限します。Secretオブジェクトへの認可はNetworkPolicyではなくRBACによって適用されます。
4. **外部シークレット管理ツール**: AWS Secrets Manager、HashiCorp Vaultなどの外部シークレット管理ツールを使用します。

ここに示す認証情報はすべて、学習用のダミー値です。Secretの内容をログに記録したり、実際の値やbase64に変換した値をコミットしたりしないでください。CLI引数に値を直接記述するのではなく、保護された入力ファイルまたは外部シークレットマネージャーを使用してください。Secretを使うPodを作成できるユーザーは、Secretを直接読み取る権限がなくても、その内容を取得できる可能性があります。

#### etcdの暗号化設定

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
          secret: <base64 encoded key>
    - identity: {}
```

セルフマネージドクラスターでは、このファイルを`--encryption-provider-config`で読み込み、暗号化キーを保護し、既存のSecretを書き換えて暗号化してください。これは`kubectl apply`で適用するリソースではありません。EKSでは独自の暗号化が管理されます（後述）。

## 環境変数

環境変数は、コンテナに設定情報を渡す簡単な方法です。Kubernetesでは、環境変数を設定する方法がいくつか用意されています。

![KubernetesがContainerの環境変数に値を設定する4つのソースを示しています。直接指定する静的な値、ConfigMapのキーまたはenvFromによる全項目の参照、SecretのキーまたはenvFromによる全項目の参照、そしてDownward APIのフィールド参照またはリソース参照です。](../.gitbook/assets/en-core-05-configuration-secrets-3.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-05-configuration-secrets-3.html)

### 直接設定する

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: env-pod
spec:
  containers:
  - name: test-container
    image: busybox
    command: [ "/bin/sh", "-c", "env" ]
    env:
    - name: ENVIRONMENT
      value: "production"
    - name: LOG_LEVEL
      value: "INFO"
  restartPolicy: Never
```

### ConfigMapから設定する

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: env-pod
spec:
  containers:
  - name: test-container
    image: busybox
    command: [ "/bin/sh", "-c", "env" ]
    env:
    - name: ENVIRONMENT
      valueFrom:
        configMapKeyRef:
          name: my-config
          key: key1
  restartPolicy: Never
```

### Secretから設定する

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: env-pod
spec:
  containers:
  - name: test-container
    image: busybox
    command: ["/bin/sh", "-c", 'test -n "$DATABASE_PASSWORD" && echo "Secret available"']
    env:
    - name: DATABASE_PASSWORD
      valueFrom:
        secretKeyRef:
          name: my-secret
          key: password
  restartPolicy: Never
```

### Downward APIを介して設定する

Downward APIを使用すると、Podとコンテナの情報を環境変数として公開できます。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: downward-api-pod
  labels:
    app: myapp
spec:
  containers:
  - name: test-container
    image: busybox
    command: [ "/bin/sh", "-c", "env" ]
    env:
    - name: POD_NAME
      valueFrom:
        fieldRef:
          fieldPath: metadata.name
    - name: POD_NAMESPACE
      valueFrom:
        fieldRef:
          fieldPath: metadata.namespace
    - name: POD_IP
      valueFrom:
        fieldRef:
          fieldPath: status.podIP
    - name: NODE_NAME
      valueFrom:
        fieldRef:
          fieldPath: spec.nodeName
    - name: CONTAINER_CPU_REQUEST
      valueFrom:
        resourceFieldRef:
          containerName: test-container
          resource: requests.cpu
  restartPolicy: Never
```

## ボリュームを介した設定のマウント

ボリュームを介して設定ファイルをコンテナにマウントすると、環境変数よりも柔軟に設定を管理できます。

![PodはConfigMapまたはSecretを基にしたボリュームを定義し、Containerはそれらのボリュームを参照するVolume Mountsを介してマウントします。マウント方法には、ボリューム全体のマウント、特定のキーのみのマウント（items）、読み取り専用（readOnly）、subPathによるマウントの4種類があります。](../.gitbook/assets/en-core-05-configuration-secrets-4.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-05-configuration-secrets-4.html)

### ConfigMapボリューム

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: configmap-volume-pod
spec:
  containers:
  - name: test-container
    image: busybox
    command: [ "/bin/sh", "-c", "ls -la /etc/config" ]
    volumeMounts:
    - name: config-volume
      mountPath: /etc/config
  volumes:
  - name: config-volume
    configMap:
      name: my-config
  restartPolicy: Never
```

### Secretボリューム

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: secret-volume-pod
spec:
  containers:
  - name: test-container
    image: busybox
    command: [ "/bin/sh", "-c", "ls -la /etc/secret" ]
    volumeMounts:
    - name: secret-volume
      mountPath: /etc/secret
  volumes:
  - name: secret-volume
    secret:
      secretName: my-secret
  restartPolicy: Never
```

### 特定のファイルをマウントする

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: specific-file-pod
spec:
  containers:
  - name: test-container
    image: busybox
    command: [ "/bin/sh", "-c", "cat /etc/config/config.properties" ]
    volumeMounts:
    - name: config-volume
      mountPath: /etc/config
  volumes:
  - name: config-volume
    configMap:
      name: my-config
      items:
      - key: config.properties
        path: config.properties
  restartPolicy: Never
```

### 読み取り専用でマウントする

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: readonly-mount-pod
spec:
  containers:
  - name: test-container
    image: busybox
    command: [ "/bin/sh", "-c", "ls -la /etc/config" ]
    volumeMounts:
    - name: config-volume
      mountPath: /etc/config
      readOnly: true
  volumes:
  - name: config-volume
    configMap:
      name: my-config
  restartPolicy: Never
```

### SubPathマウント

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: subpath-mount-pod
spec:
  containers:
  - name: test-container
    image: busybox
    command: [ "/bin/sh", "-c", "cat /etc/config/config.properties" ]
    volumeMounts:
    - name: config-volume
      mountPath: /etc/config/config.properties
      subPath: config.properties
  volumes:
  - name: config-volume
    configMap:
      name: my-config
  restartPolicy: Never
```

## 設定管理のベストプラクティス

Kubernetesで設定を管理する際は、次のベストプラクティスを検討してください。

### 1. 設定をコードから分離する

アプリケーションのコードと設定を別々に管理します。こうすることで、設定を変更するたびにアプリケーションを再ビルドする必要がなくなります。

### 2. 環境ごとに設定を管理する

開発、テスト、本番など、環境ごとに設定を分けて管理します。環境の分離にはnamespaceを使用し、各環境で異なるConfigMapとSecretを利用できます。

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: my-config
  namespace: development
data:
  environment: development
  log_level: DEBUG
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: my-config
  namespace: production
data:
  environment: production
  log_level: INFO
```

### 3. 機密情報にはSecretを使用する

パスワード、APIキー、証明書などの機密情報は必ずSecretに保存します。ConfigMapは機密性のない設定データにのみ使用してください。

### 4. 不変性を維持する

設定を変更する際は、既存の設定を変更するのではなく、新しいバージョンを作成します。これにより、ロールバックが容易になり、設定変更の履歴も追跡できます。

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: my-config-v1
immutable: true
data:
  log_level: INFO
  # Configuration data
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: my-config-v2
immutable: true
data:
  log_level: DEBUG
  # Updated configuration data
```

### 5. 設定変更時にPodを再起動する

環境変数として利用している設定を更新するには、Podの再起動が必要です。Deploymentを使ってローリングアップデートを実行してください。

```bash
kubectl rollout restart deployment/my-deployment
```

### 6. 設定を検証する

適用する前に設定を検証してください。無効な設定はアプリケーションの障害を引き起こす可能性があります。

### 7. 設定を文書化する

設定項目とその影響を文書化してください。チームメンバーが設定を理解し、管理するうえで役立ちます。

### リソースリクエストとQoS

リクエストはスケジューリングと実行時のリソース割り当ての指針になりますが、アプリケーションにその量のリソースを必ず消費させるものではありません。CPU制限はCPU使用量を抑制し、メモリー制限はOOMによる終了を引き起こすことがあります。クイズにあるコンテナレベルの例では、すべてのコンテナでCPUとメモリーのリクエストと制限が等しい場合にGuaranteedとなります。どちらも設定されていない場合はBestEffort、それ以外の設定はBurstableです。Podレベルのリソース設定もQoSに影響することがあります。ノードのリソース圧迫による退避では、優先度やリクエストに対する使用量も考慮されます。[リソース管理](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)と[Pod QoS](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/)を参照してください。

## Amazon EKSでの設定管理

Amazon EKSでは、Kubernetesの基本的な設定管理機能に加えて、AWSのさまざまなサービスを利用して設定やSecretを管理できます。このセクションでは、EKSで設定を管理する方法や、AWSサービスとの統合について説明します。

![Amazon EKSクラスターでは、Kubernetes標準のConfigMapとSecretを使用しながら、AWS Secrets Manager、Parameter Store、AppConfig、KMS、IAMと統合します。External Secrets Operator、ASCP、IRSA、ACKなどの統合ツールにより、Secretの作成やマウント、KMSによる暗号化、Podへの範囲を限定したIAM権限の付与を行います。](../.gitbook/assets/en-core-05-configuration-secrets-5.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-core-05-configuration-secrets-5.html)

### AWS Secrets Managerとの統合

AWS Secrets Managerは、データベース認証情報、APIキー、その他のシークレット情報を安全に保存して管理できるサービスです。External Secrets OperatorはKubernetes Secretを調整します。ASCPとSecrets Store CSI Driverを組み合わせると、外部の値をファイルとしてマウントできます。Kubernetes Secretとの同期や自動ローテーションには、ドライバーのオプション設定が必要です。

#### External Secrets Operatorのインストール

```bash
# Install External Secrets Operator using Helm
helm repo add external-secrets https://charts.external-secrets.io
helm install external-secrets external-secrets/external-secrets \
  --namespace external-secrets \
  --create-namespace
```

#### SecretStoreの作成

```yaml
apiVersion: external-secrets.io/v1
kind: SecretStore
metadata:
  name: aws-secretsmanager
  namespace: my-namespace
spec:
  provider:
    aws:
      service: SecretsManager
      region: us-west-2
      auth:
        jwt:
          serviceAccountRef:
            name: my-serviceaccount
```

#### ExternalSecretの作成

```yaml
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: database-credentials
  namespace: my-namespace
spec:
  refreshInterval: 1h
  secretStoreRef:
    name: aws-secretsmanager
    kind: SecretStore
  target:
    name: db-credentials
  data:
  - secretKey: username
    remoteRef:
      key: prod/db/credentials
      property: username
  - secretKey: password
    remoteRef:
      key: prod/db/credentials
      property: password
```

#### IRSA（ServiceAccount用IAMロール）の設定

External Secrets OperatorがAWS Secrets Managerにアクセスするには、適切なIAM権限が必要です。IRSAを使ってIAMロールをKubernetes ServiceAccountに関連付けることができます。

```bash
# Create OIDC provider
eksctl utils associate-iam-oidc-provider \
  --cluster my-cluster \
  --approve

# Create IAM role and service account
eksctl create iamserviceaccount \
  --cluster my-cluster \
  --namespace my-namespace \
  --name my-serviceaccount \
  --attach-policy-arn arn:aws:iam::123456789012:policy/ReadAppDatabaseSecret \
  --approve
```

まず、`prod/db/credentials`の完全なARNに対象を限定し、`secretsmanager:GetSecretValue`と`secretsmanager:DescribeSecret`を許可する`ReadAppDatabaseSecret`を作成してください。カスタマー管理キーが必要とする場合に限り、対象を限定した`kms:Decrypt`を追加します。IAM信頼ポリシーでは、このクラスター、namespace、ServiceAccountを指定する必要があります。SecretStoreを作成する前に、ESOとそのv1 CRDをインストールし、namespaceとServiceAccountを作成してください。

### AWS Parameter Storeの利用

AWS Systems Manager Parameter Storeは、設定データやシークレット値を階層的に保存・管理できるサービスです。ローテーション、ライフサイクル、アクセス要件に基づいて、Parameter StoreとSecrets Managerのどちらを使うか選択してください。料金はパラメーターの階層とAPIの使用量によって異なります。

#### ASCP（AWS Secrets and Configuration Provider）のインストール

```bash
# Install ASCP
helm repo add secrets-store-csi-driver https://kubernetes-sigs.github.io/secrets-store-csi-driver/charts
helm install csi-secrets-store secrets-store-csi-driver/secrets-store-csi-driver \
  --namespace kube-system

# Install AWS provider
kubectl apply -f https://raw.githubusercontent.com/aws/secrets-store-csi-driver-provider-aws/main/deployment/aws-provider-installer.yaml
```

#### SecretProviderClassの作成

```yaml
apiVersion: secrets-store.csi.x-k8s.io/v1
kind: SecretProviderClass
metadata:
  name: aws-parameters
  namespace: my-namespace
spec:
  provider: aws
  parameters:
    objects: |
      - objectName: /my-app/config/log-level
        objectType: ssmparameter
      - objectName: /my-app/config/environment
        objectType: ssmparameter
```

#### PodでのParameter Store値の利用

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: parameter-store-pod
  namespace: my-namespace
spec:
  serviceAccountName: parameter-reader
  containers:
  - name: app
    image: my-app:latest
    volumeMounts:
    - name: parameters-store-volume
      mountPath: "/mnt/parameters"
      readOnly: true
  volumes:
  - name: parameters-store-volume
    csi:
      driver: secrets-store.csi.k8s.io
      readOnly: true
      volumeAttributes:
        secretProviderClass: aws-parameters
```

`parameter-reader`にはIRSAロールまたはPod Identityの関連付けを設定し、2つのパラメーターARNに対する`ssm:GetParameters`と、必要に応じて範囲を限定したKMS復号を許可してください。先ほどのSecrets Manager用ロールではSSMの権限は付与されません。ASCPを利用するには、対応するノード／アドオンの組み合わせが必要です。FargateではCSIマウントは動作しません。Hybrid Nodesでは、明示的にサポートされているアドオンのバージョンと認証情報の設定が必要です。

### AWS AppConfigによる動的設定

AWS AppConfigは、アプリケーションの設定を管理し、デプロイするサービスです。AppConfigを使用すると、アプリケーションを再デプロイせずに設定を動的に更新できます。

#### AppConfig Agentのサイドカーパターン

アプリケーションはAgentのローカルHTTPエンドポイントから設定を取得し、更新の確認と再読み込みを行う必要があります。共有のemptyDirだけでは、Agentが`/config/config.json`に書き込むことはできません。まず、アプリケーション、環境、設定プロファイル、デプロイを作成し、必要な設定に対する`appconfig:StartConfigurationSession`と`appconfig:GetLatestConfiguration`をPodのアイデンティティに許可してください。

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: my-app
  namespace: my-namespace
spec:
  replicas: 3
  selector:
    matchLabels:
      app: my-app
  template:
    metadata:
      labels:
        app: my-app
    spec:
      serviceAccountName: appconfig-reader
      containers:
      - name: app
        image: my-app:latest
        env:
        - name: CONFIG_URL
          value: http://localhost:2772/applications/MyApp/environments/Production/configurations/MyConfig
      - name: appconfig-agent
        image: public.ecr.aws/aws-appconfig/aws-appconfig-agent:2.x
        env:
        - name: SERVICE_REGION
          value: us-west-2
        - name: POLL_INTERVAL
          value: "45s"
        - name: REQUEST_TIMEOUT
          value: "15s"
        - name: HTTP_PORT
          value: "2772"
        - name: HTTP_HOST
          value: localhost
        - name: PREFETCH_LIST
          value: MyApp:Production:MyConfig
```

アプリケーションイメージではCONFIG_URLからの取得を実装し、サイドカーの起動中にリトライする必要があります。デプロイ前に`appconfig-reader`と範囲を限定したAWSアイデンティティを作成してください。本番環境では、テスト済みのAgentバージョンまたはダイジェストを固定してください。これらはコンテナAgentの設定であり、Lambda拡張機能の環境変数ではありません。

### EKS Fargateプロファイルによる設定

EKS Fargateを利用すると、ノードを管理せずにKubernetes Podを実行できます。Fargateプロファイルを使って、Podの実行環境を設定できます。

FargateプロファイルはEKS APIリソースであり、Kubernetes標準のオブジェクトではありません。たとえば、プライベートサブネットのIDと実行ロールを置き換えたうえで、`eksctl create fargateprofile -f fargate-profile.yaml`を実行する際に、次の`eksctl`設定を使用します。

```yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: my-cluster
  region: us-west-2
fargateProfiles:
- name: my-profile
  podExecutionRoleARN: arn:aws:iam::123456789012:role/my-pod-execution-role
  selectors:
  - namespace: my-namespace
    labels:
      environment: production
  subnets:
  - subnet-1234567890abcdef0
  - subnet-0abcdef1234567890
```

### AWS KMSによるSecretの暗号化

Kubernetes 1.28以降のEKSクラスターでは、AWS所有キーを使用して、SecretやConfigMapを含むすべてのKubernetes APIデータが[デフォルトでエンベロープ暗号化](https://docs.aws.amazon.com/eks/latest/userguide/envelope-encryption.html)されます。カスタマー管理KMSキーの利用は任意であり、暗号化を有効にするために必須ではありません。

対象となる既存クラスターにカスタマー管理キーを関連付けるには、`update-cluster-config`ではなく`associate-encryption-config`を使用します。適用する前に、キーのリージョン、ポリシー、権限、関連付けの制限を確認してください。次の例ではキーを1つ作成し、返されたARNを再利用します。

```bash
set -eu
KEY_ARN=$(aws kms create-key --region us-west-2 \
  --description "EKS customer-managed encryption key" \
  --query KeyMetadata.Arn --output text)
aws kms create-alias --region us-west-2 \
  --alias-name alias/eks-secrets --target-key-id "$KEY_ARN"

aws eks associate-encryption-config --region us-west-2 \
  --cluster-name my-cluster \
  --encryption-config "resources=secrets,provider={keyArn=$KEY_ARN}"
```

返された更新IDを使って`aws eks describe-update`を実行し、完了を確認します。また、`aws eks describe-cluster --name my-cluster --region us-west-2 --query cluster.encryptionConfig`を調べてください。カスタマー管理の設定が存在しないからといって、デフォルトの暗号化が無効であるとは限りません。

### AWS IAMによるSecretへのアクセス制御

IRSA（ServiceAccount用IAMロール）を使ってIAMロールをKubernetes ServiceAccountに関連付けると、PodからAWSサービスに安全にアクセスできます。

#### ServiceAccountの作成

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: my-service-account
  namespace: my-namespace
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::123456789012:role/my-iam-role
```

#### PodでのServiceAccountの利用

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: my-pod
  namespace: my-namespace
spec:
  serviceAccountName: my-service-account
  containers:
  - name: app
    image: my-app:latest
```

### EKS設定管理のベストプラクティス

EKSで設定を管理する際は、次のベストプラクティスを検討してください。

1. **ワークロードアイデンティティを使用する**: 対応するコンピューティング環境ではEKS Pod Identityを、またはIRSAを使用し、権限の範囲を限定してください。FargateアプリケーションではIRSAを使います。Pod実行ロールはインフラストラクチャ用であり、アプリケーションの認証情報には使用しません。

2. **Secretを暗号化する**: EKSクラスター内のSecretの暗号化にはKMSを使用します。

3. **外部シークレット管理**: AWS Secrets ManagerやParameter Storeなどの外部シークレット管理サービスを使って、機密情報を管理します。

4. **設定バージョンを管理する**: AWS AppConfigまたはParameter Storeを使用して、設定のバージョンを管理します。

5. **環境ごとに設定を分離する**: 開発、テスト、本番環境の設定を分けて管理します。KubernetesのnamespaceとAWSリソースタグを利用してください。

6. **IAMポリシーを最小限にする**: AWSサービスへのアクセスには最小権限の原則を適用します。

7. **設定管理を自動化する**: AWS CloudFormation、AWS CDK、Terraformなどのツールを使って、設定管理を自動化します。

### EKSの設定管理ツール

EKSで設定を管理するためのツールを見てみましょう。

#### AWS Controllers for Kubernetes（ACK）

ACKは、KubernetesからAWSリソースを管理できるツールです。ACKを使うと、Kubernetesマニフェストを通じてAWSリソースを作成・管理できます。

```yaml
apiVersion: secretsmanager.services.k8s.aws/v1alpha1
kind: Secret
metadata:
  name: my-secret
  annotations:
    services.k8s.aws/deletion-policy: retain
spec:
  name: my-secret
  description: "My secret created via ACK"
  recoveryWindowInDays: 30
```

ACK Secrets Managerコントローラーと、そのIAMロール／CRDを先にインストールしてください。このマニフェストが管理するのはSecretのコンテナメタデータであり、パスワードを生成したり、Kubernetes標準のSecretを作成したりするものではありません。管理されたシークレット管理手順を通じて、Secretの値を設定してください。

#### eksctl

eksctlは、EKSクラスターの作成と管理に使うコマンドラインツールです。eksctlを使ってクラスター設定を管理できます。

```yaml
# cluster.yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: my-cluster
  region: us-west-2
secretsEncryption:
  keyARN: arn:aws:kms:us-west-2:123456789012:key/1234abcd-12ab-34cd-56ef-1234567890ab
```

```bash
eksctl create cluster -f cluster.yaml
```

#### AWS CDK

AWS CDK（Cloud Development Kit）は、プログラミング言語を使ってAWSリソースを定義するツールです。CDKを使ってEKSクラスターと関連リソースを定義できます。

このヘルパーは、既存のCDK EKSクラスターとSecretコンストラクトを対象とし、そのSecretへの読み取りアクセスのみを許可します。namespaceはあらかじめ存在している必要があり、クラスターには互換性のあるkubectlプロバイダーが設定されている必要があります。

```typescript
import * as eks from 'aws-cdk-lib/aws-eks';
import * as secretsmanager from 'aws-cdk-lib/aws-secretsmanager';

export function addSecretReader(
  cluster: eks.Cluster,
  secret: secretsmanager.ISecret,
): eks.ServiceAccount {
  const serviceAccount = cluster.addServiceAccount('SecretReader', {
    name: 'my-service-account',
    namespace: 'my-namespace',
  });
  secret.grantRead(serviceAccount);
  return serviceAccount;
}
```

## まとめ

この章では、Kubernetesの設定管理方法について学びました。ConfigMapとSecretはアプリケーションの設定を管理する基本的な方法であり、環境変数やボリュームを通じてコンテナに設定を渡せます。また、設定管理のベストプラクティスと外部設定管理ツールについても説明しました。

Amazon EKS環境では、Kubernetesの基本的な設定管理機能とAWSサービスを組み合わせることで、より強力で安全な設定管理を実現できます。AWS Secrets Manager、Parameter Store、KMS、IAMなどのサービスを統合してSecretを安全に管理し、IRSAを通じてPodに最小限の権限を付与できます。さらに、AWS AppConfigを利用すれば、アプリケーションを再デプロイせずに設定を動的に更新できます。

効果的な設定管理は、Kubernetesアプリケーションの保守性、スケーラビリティ、セキュリティを向上させるうえで重要です。アプリケーションの要件に適した設定管理戦略を選び、ベストプラクティスに従うことが大切です。EKS環境では、AWSサービスとの統合により、より強力な設定管理ソリューションを構築できます。

次の章では、Kubernetesのセキュリティについて学びます。

## クイズ

この章で学んだ内容を確認するには、[設定とシークレットのクイズ](../quizzes/core/05-configuration-secrets-quiz.md)に挑戦してください。

## 参考資料

- [Kubernetes公式ドキュメント - ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/)
- [Kubernetes公式ドキュメント - Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)
- [Kubernetes公式ドキュメント - 環境変数](https://kubernetes.io/docs/tasks/inject-data-application/define-environment-variable-container/)
- [Kubernetes公式ドキュメント - ConfigMapを使用するPodの設定](https://kubernetes.io/docs/tasks/configure-pod-container/configure-pod-configmap/)
- [Kubernetes公式ドキュメント - Secretを使った認証情報の安全な配布](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/)
- [Helm公式ドキュメント](https://helm.sh/docs/)
- [Kustomize公式ドキュメント](https://kustomize.io/)
- [External Secrets Operator公式ドキュメント](https://external-secrets.io/latest/)
- [AWS Secrets Manager公式ドキュメント](https://docs.aws.amazon.com/secretsmanager/latest/userguide/intro.html)
- [AWS Systems Manager Parameter Store公式ドキュメント](https://docs.aws.amazon.com/systems-manager/latest/userguide/systems-manager-parameter-store.html)
- [AWS AppConfig公式ドキュメント](https://docs.aws.amazon.com/appconfig/latest/userguide/what-is-appconfig.html)
- [EKS公式ドキュメント - IRSA](https://docs.aws.amazon.com/eks/latest/userguide/iam-roles-for-service-accounts.html)
- [EKS公式ドキュメント - Secretの暗号化](https://docs.aws.amazon.com/eks/latest/userguide/enable-kms.html)
- [AWS Controllers for Kubernetes（ACK）公式ドキュメント](https://aws-controllers-k8s.github.io/community/)
