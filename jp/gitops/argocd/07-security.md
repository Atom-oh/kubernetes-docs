# ArgoCD セキュリティ

> **レビュー対象**: Argo CD 3.5.2、Sealed Secrets 0.41.2/chart 2.22.0（コマンドは2026年12月19日に0.40.0/chart 2.20.0から更新、再実行なし）、ESO 2.10.0（ESO 2.10.0でレビュー済み。コマンドは2026年12月19日にchart 2.15.0へ更新、再実行なし）、AVP 1.18.1、KSOPS 4.5.1、SOPS 3.13.3
> **最終更新**: 2026年12月19日

## 目次
- [SSO連携](#sso-integration)
- [Secret管理](#secret-management)
- [TLS設定](#tls-configuration)
- [監査ログ](#audit-logging)
- [ネットワークセキュリティ](#network-security)
- [リポジトリ認証情報](#repository-credentials)
- [GPG署名の検証](#gpg-signature-verification)

## SSO連携

SSOの例はそれぞれ代替案です。サーバー署名鍵や`argocd-secret`内のその他の認証情報を置き換えずに、必要なフィールドを既存のConfigMap/Secretにマージしてください。プレースホルダーは実際のIdP設定に置き換え、Secretは外部のSecret管理または保護されたファイルを通じて提供してください。以下のSecret YAMLは構造を示すものです。平文の値をコミットしないでください。

ArgoCDは、認証に複数のSSOプロバイダーをサポートしています。

### OIDC設定

`argocd-cm`での汎用OIDC設定:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  url: https://argocd.example.com

  oidc.config: |
    name: OIDC
    issuer: https://auth.example.com
    clientID: argocd
    clientSecret: $oidc.clientSecret
    requestedScopes:
      - openid
      - profile
      - email
      - groups
    requestedIDTokenClaims:
      groups:
        essential: true
```

クライアントSecretを保存します。

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: argocd-secret
  namespace: argocd
type: Opaque
stringData:
  oidc.clientSecret: <your-client-secret>
```

### Okta連携

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  url: https://argocd.example.com

  oidc.config: |
    name: Okta
    issuer: https://dev-123456.okta.com
    clientID: 0oa1234567890abcdef
    clientSecret: $oidc.okta.clientSecret
    requestedScopes:
      - openid
      - profile
      - email
      - groups
    requestedIDTokenClaims:
      groups:
        essential: true
```

Oktaアプリケーションの設定:
1. Oktaで新しいOIDCアプリケーションを作成する
2. サインインのリダイレクトURIを`https://argocd.example.com/auth/callback`に設定する
3. 「groups」スコープを有効にする
4. IDトークンにgroupsクレームを追加する

### Microsoft Entra ID連携

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  url: https://argocd.example.com
  oidc.config: |
    name: Microsoft Entra ID
    issuer: https://login.microsoftonline.com/<tenant-id>/v2.0
    clientID: <application-id>
    clientSecret: $oidc.azure.clientSecret
    requestedScopes:
    - openid
    - profile
    - email
    requestedIDTokenClaims:
      groups:
        essential: true
```

Microsoft Entra IDの設定:
1. Azure ADで新しいアプリケーションを登録する
2. リダイレクトURIを`https://argocd.example.com/auth/callback`に設定する
3. APIアクセス許可に`openid`、`profile`、`email`を追加する
4. Token configurationでgroupsクレームを設定する

### AWS IAM Identity Center（AWS SSO）

IAM Identity CenterのカスタムSAMLアプリケーションを作成してアクセスを割り当て、/api/dex/callbackに対するACS/audienceを設定します。架空の`identitycenter.amazonaws.com` issuerは汎用OIDC連携ではありません。メール属性をマッピングし、メタデータに記載されたサインオンURL/署名証明書を使用してください。公式の動的なグループ属性マッピングがあると決めつけず、実際のアサーションを確認してください。この例ではemailクレームのパスを使用します。

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  url: https://argocd.example.com
  dex.config: |
    connectors:
    - type: saml
      id: identity-center
      name: AWS IAM Identity Center
      config:
        ssoURL: https://portal.sso.ap-northeast-2.amazonaws.com/saml/assertion/APP_ID
        caData: BASE64_OF_THE_COMPLETE_IDP_SIGNING_CERTIFICATE_PEM
        entityIssuer: https://argocd.example.com/api/dex/callback
        redirectURI: https://argocd.example.com/api/dex/callback
        usernameAttr: email
        emailAttr: email
```

実際に承認されたメールアドレスと、RBACの章で定義されている制限付きviewerロールを使って、このRBACデータフラグメントをマージします。

```yaml
data:
  scopes: '[groups, email]'
  policy.identity-center.csv: |
    g, approved.user@example.com, role:viewer
```

### Dex LDAP連携

LDAP/Active Directoryの場合は、DexをIDブローカーとして使用します。

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  url: https://argocd.example.com
  dex.config: |
    connectors:
    - type: ldap
      name: Active Directory
      id: ad
      config:
        host: ldap.example.com:636
        insecureNoSSL: false
        insecureSkipVerify: false
        bindDN: cn=argocd-reader,ou=Service Accounts,dc=example,dc=com
        bindPW: $dex.ldap.bindPW
        usernamePrompt: Username
        userSearch:
          baseDN: ou=Users,dc=example,dc=com
          filter: (objectClass=person)
          username: sAMAccountName
          idAttr: sAMAccountName
          emailAttr: mail
          nameAttr: displayName
        groupSearch:
          baseDN: ou=Groups,dc=example,dc=com
          filter: (objectClass=group)
          userMatchers:
          - userAttr: DN
            groupAttr: member
          nameAttr: cn
        rootCA: /etc/dex/ldap-ca/ca.crt
```

検証済みの`ca.crt`を`ldap-ca` ConfigMapに登録し、これらのHelm valuesをマージします。必要な検索権限だけを持つディレクトリアカウントを使用し、`argocd-secret`の`dex.ldap.bindPW`キーを通じて`bindPW`を指定してください。

```yaml
dex:
  volumes:
  - name: ldap-ca
    configMap:
      name: ldap-ca
  volumeMounts:
  - name: ldap-ca
    mountPath: /etc/dex/ldap-ca
    readOnly: true
```

### SAML連携

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  url: https://argocd.example.com
  dex.config: |
    connectors:
    - type: saml
      id: saml
      name: SAML Provider
      config:
        ssoURL: https://idp.example.com/sso/saml
        caData: BASE64_OF_THE_COMPLETE_IDP_SIGNING_CERTIFICATE_PEM
        redirectURI: https://argocd.example.com/api/dex/callback
        usernameAttr: name
        emailAttr: email
        groupsAttr: groups
        entityIssuer: https://argocd.example.com/api/dex/callback
```

### SSOグループをRBACにマッピングする

これらのバインディングをProjects/RBACの章にあるカスタムロール定義とマージします。developerとviewerは組み込みロールではありません。

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-rbac-cm
  namespace: argocd
data:
  policy.security-sso.csv: |
    # Map SSO groups to ArgoCD roles
    g, ArgoCD-Admins, role:admin
    g, ArgoCD-Developers, role:developer
    g, ArgoCD-Viewers, role:viewer

    # Azure AD group IDs
    g, 12345678-1234-1234-1234-123456789012, role:admin

    # Okta groups
    g, argocd-admins, role:admin
  scopes: '[groups]'
```

## Secret管理

Git上のSecretマニフェストに記載されたBase64値は暗号化ではありません。新規セットアップでは、ESOまたはSealed Secretsを使った宛先側でのSecret作成を推奨します。AVP/KSOPSによる生成時の注入では、repo-serverやRedisのマニフェストキャッシュに平文が露出する可能性があります。これらは異なる信頼モデルです。

### Sealed Secrets

この例ではcontroller 0.41.2/chart 2.22.0を使用します。古いbitnami-labsのHelm URLは現在404を返すため、bitnamiリポジトリを使用してください。一致するkubesealバイナリをインストールし、[公式リリース](https://github.com/bitnami/sealed-secrets/releases/tag/v0.41.2)のチェックサムを検証してください。プラットフォーム管理者が宛先namespaceを事前に作成します。

```bash
helm repo add sealed-secrets https://bitnami.github.io/sealed-secrets
helm repo update sealed-secrets
helm upgrade --install sealed-secrets sealed-secrets/sealed-secrets \
  --version 2.22.0 --namespace kube-system \
  --set fullnameOverride=sealed-secrets-controller --wait --timeout 5m
kubeseal --version  # use 0.41.2 for this example
```

現在のkubeconfigが意図したクラスターを指していることを確認し、そのcontrollerの公開証明書を取得します。デフォルトのstrictスコープでは、暗号文がSecret名とnamespaceに紐付けられます。封印後に名前を変更したり、別の場所へ移動したりしないでください。この手順では、パスワードをGitやコマンド引数に記載せず、保護されたファイルから読み込みます。

```bash
set -euo pipefail
umask 077
: "${SECRET_INPUT_FILE:?Provide a protected password file outside Git}"
seal_dir="$(mktemp -d)"
trap 'rm -rf "$seal_dir"' EXIT
kubeseal --controller-name sealed-secrets-controller \
  --controller-namespace kube-system --fetch-cert > "$seal_dir/controller.pem"
kubectl create secret generic my-secret --namespace my-app \
  --from-file=password="$SECRET_INPUT_FILE" --dry-run=client -o yaml \
  | kubeseal --format yaml --cert "$seal_dir/controller.pem" > sealed-secret.yaml
test -s sealed-secret.yaml
```

生成されたSealedSecretだけを確認してコミットしてください。途中で切れた`Ag...`のサンプルは、暗号文として使用できません。controller鍵のバックアップ/復旧は管理者の作業として保護してください。封印鍵の更新だけでは、アプリケーションのSecretはローテーションされません。

### External Secrets Operator

ESOは外部Secretの値を宛先クラスターのSecretに同期します。Git上の平文を暗号化するものではありません。2.15.0の例では`external-secrets.io/v1`を使用します。以下のAWS `jwt.serviceAccountRef`はIRSAを使用します。このnamespaceのServiceAccount、IAMロールのアノテーション、OIDC信頼関係を準備してください。Pod Identityでは、この`jwt`設定の代わりにcontrollerのServiceAccountとの関連付け/SDK認証情報チェーンを使用します。

外部プロバイダーからSecretを同期します。

```bash
# Install External Secrets Operator
helm repo add external-secrets https://charts.external-secrets.io
helm upgrade --install external-secrets external-secrets/external-secrets \
  --version 2.15.0 --namespace external-secrets --create-namespace --wait --timeout 5m
```

IRSAのServiceAccountの例: 実際のロールARN/OIDC信頼関係を設定し、必要なSecret ARNに対して`GetSecretValue`/`DescribeSecret`と、該当する場合はKMSの`Decrypt`だけを許可します。Vaultの場合は、このSA/namespaceにロールを紐付け、`audience=vault`を指定し、制限されたKVポリシーと適切なreviewer設定を用意します。Vault 1.21以降ではロールのaudienceが必要です。

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: external-secrets-sa
  namespace: my-app
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::123456789012:role/eso-my-app-reader
automountServiceAccountToken: false
```

#### AWS Secrets Manager

```yaml
apiVersion: external-secrets.io/v1
kind: SecretStore
metadata:
  name: aws-secrets
  namespace: my-app
spec:
  provider:
    aws:
      service: SecretsManager
      region: us-west-2
      auth:
        jwt:
          serviceAccountRef:
            name: external-secrets-sa
---
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: my-app-secrets
  namespace: my-app
spec:
  refreshInterval: 1h
  secretStoreRef:
    name: aws-secrets
    kind: SecretStore
  target:
    name: my-app-secrets
    creationPolicy: Owner
  data:
  - secretKey: database-password
    remoteRef:
      key: myapp/production
      property: database-password
  - secretKey: api-key
    remoteRef:
      key: myapp/production
      property: api-key
```

#### HashiCorp Vault

```yaml
apiVersion: external-secrets.io/v1
kind: SecretStore
metadata:
  name: vault
  namespace: my-app
spec:
  provider:
    vault:
      server: https://vault.example.com
      path: secret
      version: v2
      auth:
        kubernetes:
          mountPath: kubernetes
          role: external-secrets
          serviceAccountRef:
            name: external-secrets-sa
            audiences:
            - vault
---
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: vault-secrets
  namespace: my-app
spec:
  refreshInterval: 1h
  secretStoreRef:
    name: vault
    kind: SecretStore
  target:
    name: app-secrets
  data:
  - secretKey: password
    remoteRef:
      key: myapp/config
      property: password
```

### ArgoCD Vault Plugin (AVP)

既存のAVP連携には、3.5.2でCMPサイドカーを使用してください。バイナリをメインのrepo-serverにコピーしたり、ConfigMapだけを作成したりしても、プラグインは登録されません。ConfigManagementPluginはサイドカーの設定ファイルであり、Kubernetes CRDではありません。生成されたSecretの値は、Redis/repo-serverの平文キャッシュに存在する可能性があります。信頼できるリポジトリと適切な分離境界に限定してください。

アーキテクチャに適したAVP 1.18.1バイナリを公式のチェックサムファイルと照合して検証し、ビルドコンテキストに`argocd-vault-plugin`として配置します。このイメージをビルド/検証し、以下の例示用レジストリイメージを公開済みのイメージに置き換えてください。

```dockerfile
FROM quay.io/argoproj/argocd:v3.5.2
COPY --chmod=0755 --chown=999:999 argocd-vault-plugin /usr/local/bin/argocd-vault-plugin
USER 999
```

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: avp-plugin-config
  namespace: argocd
data:
  plugin.yaml: |
    apiVersion: argoproj.io/v1alpha1
    kind: ConfigManagementPlugin
    metadata:
      name: argocd-vault-plugin
    spec:
      generate:
        command:
        - argocd-vault-plugin
        - generate
        - .
```

他のサイドカー/ボリュームエントリーを維持しながら、これらのvaluesをargo-cd chart 10.8.4の設定にマージします。chartは`var-files`/`plugins`を提供します。サイドカーには専用のtmpボリュームがあります。

```yaml
repoServer:
  automountServiceAccountToken: false
  serviceAccount:
    create: true
    name: argocd-repo-server
  extraContainers:
  - name: avp
    image: registry.example.com/argocd-avp:3.5.2-avp1.18.1
    command:
    - /var/run/argocd/argocd-cmp-server
    securityContext:
      runAsNonRoot: true
      runAsUser: 999
      allowPrivilegeEscalation: false
      readOnlyRootFilesystem: true
      capabilities:
        drop:
        - ALL
      seccompProfile:
        type: RuntimeDefault
    env:
    - name: AVP_TYPE
      value: vault
    - name: AVP_AUTH_TYPE
      value: k8s
    - name: AVP_K8S_ROLE
      value: argocd-readonly
    - name: AVP_K8S_MOUNT_PATH
      value: auth/kubernetes
    - name: AVP_K8S_TOKEN_PATH
      value: /var/run/secrets/avp/token
    - name: VAULT_ADDR
      value: https://vault.example.com
    - name: VAULT_CACERT
      value: /etc/vault/ca.crt
    volumeMounts:
    - name: var-files
      mountPath: /var/run/argocd
    - name: plugins
      mountPath: /home/argocd/cmp-server/plugins
    - name: avp-config
      mountPath: /home/argocd/cmp-server/config/plugin.yaml
      subPath: plugin.yaml
      readOnly: true
    - name: avp-tmp
      mountPath: /tmp
    - name: avp-cache
      mountPath: /home/argocd/.avp
    - name: avp-token
      mountPath: /var/run/secrets/avp
      readOnly: true
    - name: vault-ca
      mountPath: /etc/vault
      readOnly: true
  volumes:
  - name: avp-config
    configMap:
      name: avp-plugin-config
  - name: avp-tmp
    emptyDir: {}
  - name: avp-cache
    emptyDir:
      medium: Memory
  - name: avp-token
    projected:
      sources:
      - serviceAccountToken:
          path: token
          audience: vault
          expirationSeconds: 600
  - name: vault-ca
    configMap:
      name: vault-ca
```

Vaultの`argocd-readonly`ロールを、ServiceAccount `argocd/argocd-repo-server`、`audience=vault`、範囲を限定した読み取りポリシー、適切なtoken reviewerに対して設定します。`ca.crt`キーを含む`vault-ca` ConfigMapと、有効なVault TLS証明書を用意してください。これらの要件の代わりに、repo-serverに広範なKubernetes権限を付与しないでください。

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: my-app
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/myorg/myapp.git
    targetRevision: main
    path: manifests
    plugin:
      name: argocd-vault-plugin
  destination:
    server: https://kubernetes.default.svc
    namespace: my-app
```

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: db-secret
  namespace: my-app
  annotations:
    avp.kubernetes.io/path: secret/data/my-app/database
type: Opaque
stringData:
  username: <username>
  password: <password>
```

Application/project/repositoryとVault KVパスの範囲を、意図した環境に限定します。共有サイドカーの認証情報は、相互に信頼されていないプロジェクト間の分離境界にはなりません。

### SOPS (Secrets OPerationS)

この例ではSOPS 3.13.3とKSOPS 4.5.1を使用します。公開age recipientは秘密のidentityと分けて保管してください。例示用recipientを置き換え、秘密鍵をGitに含めないでください。

```yaml
creation_rules:
- path_regex: ^secrets/.*\.enc\.yaml$
  encrypted_regex: ^(data|stringData)$
  age: age1_REPLACE_WITH_YOUR_PUBLIC_RECIPIENT
```

```bash
set -euo pipefail
umask 077
: "${KUBERNETES_SECRET_FILE:?Provide a protected Secret YAML file outside Git}"
mkdir -p secrets
sops --encrypt --filename-override secrets/db-secret.enc.yaml \
  "$KUBERNETES_SECRET_FILE" > secrets/db-secret.enc.yaml
test -s secrets/db-secret.enc.yaml
```

`creation_rules`は、シェルのリダイレクト先ではなく、入力パス/`filename-override`のパスに一致します。Argo CDはデフォルトでSOPSを自動復号しません。KSOPS実行ファイル、Kustomizeのalpha/execサポート、復号用の認証情報が必要です。

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: my-app
generators:
- secret-generator.yaml
```

```yaml
apiVersion: viaduct.ai/v1
kind: ksops
metadata:
  name: secret-generator
  annotations:
    config.kubernetes.io/function: |
      exec:
        path: ksops
files:
- secrets/db-secret.enc.yaml
```

以下のHelm valuesは、信頼できるリポジトリに制限された既存のArgo CDインスタンス用です。グローバルなexecサポートは、リポジトリから提供される実行内容を信頼するものです。信頼できないプロジェクト間の分離として扱わないでください。新しい環境では、宛先側のSecret管理を推奨します。

```yaml
configs:
  cm:
    kustomize.buildOptions: --enable-alpha-plugins --enable-exec
repoServer:
  env:
  - name: SOPS_AGE_KEY_FILE
    value: /etc/sops-age/key.txt
  volumes:
  - name: ksops-tools
    emptyDir: {}
  - name: sops-age
    secret:
      secretName: sops-age
  initContainers:
  - name: install-ksops
    image: viaductoss/ksops:v4.5.1
    command:
    - /usr/local/bin/ksops
    - install
    - --with-kustomize
    - /custom-tools
    volumeMounts:
    - name: ksops-tools
      mountPath: /custom-tools
  volumeMounts:
  - name: ksops-tools
    mountPath: /usr/local/bin/kustomize
    subPath: kustomize
  - name: ksops-tools
    mountPath: /usr/local/bin/ksops
    subPath: ksops
  - name: sops-age
    mountPath: /etc/sops-age
    readOnly: true
```

```bash
# Create the Secret from an existing protected age identity file.
kubectl create secret generic sops-age -n argocd \
  --from-file=key.txt=./age-identity.txt
# Validate in a protected local environment; generated output contains plaintext.
umask 077
render_dir="$(mktemp -d)"
trap 'rm -rf "$render_dir"' EXIT
kustomize build --enable-alpha-plugins --enable-exec . > "$render_dir/rendered.yaml"
```

復号済みの出力や秘密のidentityをコミットしないでください。これらのプラグインのインストール方法はそれぞれ代替案です。組み合わせる場合は、values配列、権限、鍵のスコープを明示的にマージする必要があります。

## TLS設定

### サーバー証明書

本番環境では、信頼されたCAと正しいSANを使用してください。外部から提供された証明書は保護されたファイルからインポートし、秘密鍵をGitに含めないでください。

```bash
: "${TLS_CERT_FILE:?Provide the certificate chain file}"
: "${TLS_KEY_FILE:?Provide the protected private-key file}"
kubectl create secret tls argocd-server-tls -n argocd \
  --cert="$TLS_CERT_FILE" --key="$TLS_KEY_FILE" --dry-run=client -o yaml \
  | kubectl apply --server-side -f -
```

開発用の自己署名証明書でもSANが必要です。たとえば、OpenSSLの`-addext "subjectAltName=DNS:argocd.example.com"`を指定します。本番環境で`--insecure`をデフォルトにするのではなく、クライアント側の信頼設定を行ってください。

### cert-managerの例

この例では、cert-managerと信頼された`letsencrypt-prod` ClusterIssuerがすでに設定されていることを前提とします。プライベートサービスにはDNS01など適切なsolverを準備してください。廃止されたingress-nginxのHTTP01連携を、新規インストールの基盤にしないでください。

```yaml
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: argocd-server-tls
  namespace: argocd
spec:
  secretName: argocd-server-tls
  issuerRef:
    name: letsencrypt-prod
    kind: ClusterIssuer
  dnsNames:
  - argocd.example.com
  privateKey:
    algorithm: RSA
    size: 4096
```

### Gateway APIでのTLS

この例では、Envoy Gateway 1.9.1、GatewayClass `eg`、v1 BackendTLSPolicyを含むGateway API CRD、そして上記CertificateがReadyであることを前提とします。Gatewayとargocd-serverでは、同じ公開信頼済み証明書を使用します。`server.insecure`はfalseのままにしてください。DNSと意図したアクセス境界を設定し、CLIには`--grpc-web`を使用してください。

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: argocd-gateway
  namespace: argocd
spec:
  gatewayClassName: eg
  listeners:
  - name: https
    hostname: argocd.example.com
    port: 443
    protocol: HTTPS
    tls:
      mode: Terminate
      certificateRefs:
      - kind: Secret
        name: argocd-server-tls
    allowedRoutes:
      namespaces:
        from: Same
---
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: argocd-server
  namespace: argocd
spec:
  parentRefs:
  - name: argocd-gateway
    sectionName: https
  hostnames:
  - argocd.example.com
  rules:
  - backendRefs:
    - name: argocd-server
      port: 443
---
apiVersion: gateway.networking.k8s.io/v1
kind: BackendTLSPolicy
metadata:
  name: argocd-server
  namespace: argocd
spec:
  targetRefs:
  - group: ''
    kind: Service
    name: argocd-server
    sectionName: https
  validation:
    hostname: argocd.example.com
    wellKnownCACertificates: System
```

`wellKnownCACertificates:System`は、公開CAが信頼されていることを前提とします。内部CA/自己署名証明書の場合は、実際に信頼するCAを`caCertificateRefs`に設定してください。Gatewayのlistener、RouteのAccepted/ResolvedRefs、バックエンド証明書の検証を確認してください。

### GitのCA信頼と内部RPCのTLS

`argocd-tls-certs-cm`はプライベートなGit/HelmのHTTPSエンドポイントを信頼するためのものであり、repo-server自身のサーバー証明書ではありません。

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-tls-certs-cm
  namespace: argocd
data:
  git.example.com: REPLACE_WITH_VERIFIED_PUBLIC_CA_PEM
```

内部のrepo-server RPCは、デフォルトではサーバー証明書を検証せずに暗号化される場合があります。サービスDNS SANを含む永続的な`argocd-repo-server-tls`を用意し、repo-serverを再起動してください。信頼CAをマウントし、server/application-controller/applicationset-controllerでは`--repo-server-ca-cert-path`を、notifications-controllerでは`--argocd-repo-server-ca-cert-path`を使用します。非推奨のstrict-tlsフラグより、CAパス方式を推奨します。これだけでは相互TLSにはなりません。クライアント証明書については[mTLSガイド](https://github.com/argoproj/argo-cd/blob/v3.5.2/docs/operator-manual/mtls.md)に従ってください。

## 監査ログ

`server.audit.enabled/path`は3.5.2でサポートされている設定ではありません。コンポーネントのstdoutログを設定し、既存の`argocd-cmd-params-cm`にマージしてから、該当するワークロードを再起動してください。

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cmd-params-cm
  namespace: argocd
data:
  server.log.format: json
  server.log.level: info
  controller.log.format: json
  controller.log.level: info
  reposerver.log.format: json
  reposerver.log.level: info
```

```bash
kubectl logs -n argocd deployment/argocd-server --tail=100
```

実際のフィールド/イベントは、コンポーネントやバージョンによって異なります。単一の運用ログストリームを完全な監査証跡として扱わないでください。保持ポリシーに従って、Argo CD/Kubernetesイベント、KubernetesまたはEKS API監査ログ、Git履歴を相関させてください。デバッグログやレンダリング済みマニフェストの出力にSecretを含めないでください。

### CloudWatch収集例

既存のノードレベルのFluent Bit/可観測性デプロイメントにマージしてください。コンテナログ/DBのマウント、`parsers.conf`、IAM権限、ネットワークアクセスは別途設定してください。空の共有`audit.log`ボリュームをアタッチしてもstdoutは収集されません。

```ini
[SERVICE]
    Parsers_File      /fluent-bit/etc/parsers.conf
[INPUT]
    Name              tail
    Tag               argocd.*
    Path              /var/log/containers/argocd-server-*_argocd_*.log
    multiline.parser  docker, cri
    DB                /var/log/fluent-bit/argocd.db
    Mem_Buf_Limit     10MB
    Skip_Long_Lines   On
[OUTPUT]
    Name              cloudwatch_logs
    Match             argocd.*
    region            ap-northeast-2
    log_group_name    /aws/eks/example-cluster/argocd
    log_stream_prefix argocd-
    auto_create_group false
    log_key           log
```

保持/暗号化設定を行ってロググループを事前に作成し、ロググループ/リージョンを置き換えてください。収集側のストリーム/イベント権限は、そのロググループに限定してください。containerdのCRIフレーミングとアプリケーションJSONは別のレイヤーです。

## ネットワークセキュリティ

以下は、非HA構成向けの基本的なポリシーテンプレートです。CNIがNetworkPolicyをサポートし、適用できる必要があります。同じPodを選択するポリシーの許可ルールは加算されるため、既存の広範なポリシーも確認してください。Gatewayデータプレーンのnamespace/ラベル、DNS、API/Git/IdPのアドレスは実際のデプロイメントに合わせて置き換えてください。

192.0.2.10（API）、198.51.100.10（Git）、198.51.100.20（IdP）はドキュメント専用のアドレスです。標準のNetworkPolicyではFQDNを選択できません。動的な宛先については、NATの前後の動作を考慮し、対応するCNIのFQDNポリシーまたは管理されたegressプロキシを使って設計してください。

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: argocd-server-restricted
  namespace: argocd
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: argocd-server
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: envoy-gateway-system
    ports:
    - protocol: TCP
      port: 8080
  egress:
  - to:
    - podSelector:
        matchLabels:
          app.kubernetes.io/name: argocd-repo-server
    ports:
    - protocol: TCP
      port: 8081
  - to:
    - podSelector:
        matchLabels:
          app.kubernetes.io/name: argocd-redis
    ports:
    - protocol: TCP
      port: 6379
  - to:
    - podSelector:
        matchLabels:
          app.kubernetes.io/name: argocd-dex-server
    ports:
    - protocol: TCP
      port: 5556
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
  - to:
    - ipBlock:
        cidr: 192.0.2.10/32
    ports:
    - protocol: TCP
      port: 443
  - to:
    - ipBlock:
        cidr: 198.51.100.20/32
    ports:
    - protocol: TCP
      port: 443
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: argocd-repo-server-restricted
  namespace: argocd
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: argocd-repo-server
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app.kubernetes.io/name: argocd-server
    - podSelector:
        matchLabels:
          app.kubernetes.io/name: argocd-application-controller
    - podSelector:
        matchLabels:
          app.kubernetes.io/name: argocd-applicationset-controller
    - podSelector:
        matchLabels:
          app.kubernetes.io/name: argocd-notifications-controller
    ports:
    - protocol: TCP
      port: 8081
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
  - to:
    - podSelector:
        matchLabels:
          app.kubernetes.io/name: argocd-redis
    ports:
    - protocol: TCP
      port: 6379
  - to:
    - ipBlock:
        cidr: 198.51.100.10/32
    ports:
    - protocol: TCP
      port: 443
    - protocol: TCP
      port: 22
```

Redis HA/プロキシ、NodeLocal DNS、メトリクスコレクター、Dex LDAP/SAML/OIDC、AVP Vault/KMS、その他のコンポーネントには、それぞれ対応する通信ルールが必要です。この2つのポリシーだけでは、デプロイメント全体を網羅できません。既存ワークロードにPod Securityを適用する前に、audit/warnモードで評価してください。

## リポジトリ認証情報

以下のSecretマニフェストは構造のみを示しています。PATは必要なリポジトリ/読み取り権限に限定し、GitHub Appsは適切なインストール/Contents-readスコープに限定してください。認証情報は外部Secret管理または保護されたファイルを通じて提供してください。検証済みのSSHホスト鍵を`argocd-ssh-known-hosts-cm`に設定します。`repo-creds.url`はglobではなくURLプレフィックスです。一致するプレフィックスのうち最長のものが優先され、テンプレートがリポジトリSecret独自の認証情報を上書きすることはありません。

### HTTPSとPersonal Access Token

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: repo-creds-github
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repo-creds
type: Opaque
stringData:
  type: git
  url: https://github.com/myorg/
  password: ghp_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
  username: git
```

### SSH鍵認証

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: private-repo-ssh
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: git@github.com:myorg/private-repo.git
  sshPrivateKey: |
    -----BEGIN OPENSSH PRIVATE KEY-----
    b3BlbnNzaC1rZXktdjEAAAAABG5vbmUAAAAEbm9uZQAAAAAAAAABAAAAMwAAAAtzc2gtZW
    ...
    -----END OPENSSH PRIVATE KEY-----
```

### GitHub App認証

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: repo-creds-github-app
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repo-creds
type: Opaque
stringData:
  type: git
  url: https://github.com/myorg/
  githubAppID: '123456'
  githubAppInstallationID: '12345678'
  githubAppPrivateKey: |
    -----BEGIN RSA PRIVATE KEY-----
    ...
    -----END RSA PRIVATE KEY-----
```

### Helmリポジトリの認証情報

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: helm-repo-creds
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: helm
  name: private-charts
  url: https://charts.example.com
  username: repo-reader
  password: REPLACE_FROM_SECRET_MANAGER
```

## GPG署名の検証

Argo CD 3.5で導入された`sourceIntegrity`形式を使用します。これはGitのコミット/注釈付きタグを検証するものであり、Helm/OCI/イメージの署名は検証しません。任意のSecretや、`developer1.asc`というキーを持つConfigMapを作成しても、信頼鍵は登録されません。

```bash
gpg --armor --export YOUR_VERIFIED_KEY_ID > public-key.asc
argocd gpg add --from public-key.asc
argocd gpg list
```

インポートする前に、公開鍵のフィンガープリントを別経路で確認してください。宣言型のキーリングエントリーは`argocd-gpg-keys-cm`に格納し、実際のGPG鍵IDをキーとして指定します。例示用の`0123456789ABCDEF`を、インポート済みの組織鍵に置き換えてください。`sourceIntegrity`に移行する際は、従来の`signatureKeys`を削除してください。

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: secure-project
  namespace: argocd
spec:
  sourceRepos:
  - https://github.com/myorg/secure-repo
  destinations:
  - namespace: my-app
    server: https://kubernetes.default.svc
  clusterResourceWhitelist: []
  sourceIntegrity:
    git:
      policies:
      - repos:
        - url: '*'
        gpg:
          mode: head
          keys:
          - 0123456789ABCDEF
```

`head`は対象のコミットまたは注釈付きタグを検証します。厳格な履歴検証は別のポリシーです。一致しないソースは検証されません。`sourceNamespaces`が制御するのは、許可されるApplication CRのnamespaceであり、署名鍵ではありません。

```bash
# Repository-local configuration; replace the key ID first.
git config user.signingkey YOUR_VERIFIED_KEY_ID
git config commit.gpgsign true
git commit -S -m "Signed change"
git log --show-signature -1
```



## 参考資料

- [Argo CD 3.5.2のSecret管理](https://github.com/argoproj/argo-cd/blob/v3.5.2/docs/operator-manual/secret-management.md)
- [CMPサイドカーの設定](https://github.com/argoproj/argo-cd/blob/v3.5.2/docs/operator-manual/config-management-plugins.md)
- [TLSの信頼境界](https://github.com/argoproj/argo-cd/blob/v3.5.2/docs/operator-manual/tls.md)
- [IAM Identity Center SAML](https://github.com/argoproj/argo-cd/blob/v3.5.2/docs/operator-manual/user-management/identity-center.md)
- [KSOPS 4.5.1](https://github.com/viaduct-ai/kustomize-sops/tree/v4.5.1)

## クイズ

学んだ内容を確認するには、[ArgoCDセキュリティクイズ](../../quizzes/gitops/argocd/07-security-quiz.md)に挑戦してください。
