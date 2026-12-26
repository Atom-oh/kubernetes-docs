# コンテナイメージのセキュリティ

> **最終更新日**: 2026年12月19日
> **検証の基準**: Trivy 0.76.0、Trivy Operator 0.37.0/chart 0.39.0、Cosign 3.1.3、Kyverno 1.19.1、Connaisseur 3.13.0/chart 2.13.0。これらはCLI/設定の基準であり、すべてのKubernetesバージョンでデプロイをテストしたという主張ではありません。

イメージのセキュリティは、**ビルド、スキャン、デプロイされた成果物が同一であること**の確認から始まります。スキャンでは既知の脆弱性や設定上の問題を特定し、署名によって署名者とダイジェストを結び付けます。どちらもアプリケーションの安全性を保証するものではありません。

## 目次

1. [イメージスキャンの概要](#image-scanning-overview)
2. [Trivy](#trivy)
3. [Amazon ECRのイメージスキャン](#amazon-ecr-image-scanning)
4. [Cosign/Sigstoreによるイメージ署名](#image-signing-with-cosignsigstore)
5. [Admission Controlでのイメージ検証](#image-verification-in-admission-control)
6. [サプライチェーンセキュリティ](#supply-chain-security)
7. [ベースイメージの選択](#base-image-selection)
8. [イメージレジストリのベストプラクティス](#image-registry-best-practices)
9. [CI/CDパイプラインへの統合](#cicd-pipeline-integration)

<span id="shift-left-security"></span>
<span id="scan-targets"></span>

## イメージスキャンの概要

シフトレフトでは、IDE、PR、ビルドにチェックを導入します。リリース後にも新しいCVEが公開されるため、レジストリの再スキャンとランタイム検知は、それぞれ独立した要件として引き続き必要です。

| 対象 | チェック項目 | ツールの例 |
|---|---|---|
| OS/言語のパッケージ | 識別、データベースの古さ、修正バージョン、VEXの判定 | Trivy、Grype |
| IaC/Dockerfile | 非rootでの実行、権限、設定 | Trivy misconfig、Checkov |
| シークレット | イメージレイヤーまたはソース内の認証情報 | Trivy secret、TruffleHog |
| ライセンス/SBOM | コンポーネントとライセンスの検出範囲 | Syft、Trivy |
| ランタイムの動作 | 実行中のシステムコール、プロセス、ネットワーク通信 | Falcoなどの別ツール |

一連の流れは `ソースのチェック → 一度だけビルド → その成果物をスキャン → プッシュ → ダイジェストに署名/検証 → Admissionチェック → 再スキャン` です。組織は重大度のゲートを定義し、例外には担当者、理由、有効期限を設定します。

<span id="trivy-installation"></span>
<span id="image-scanning"></span>
<span id="filesystem-scanning"></span>
<span id="trivy-configuration-file"></span>
<span id="trivy-operator-kubernetes-integration"></span>

## Trivy

### インストールとスキャン

OS/CPUアーキテクチャに対応する公式リリースパッケージと、そのチェックサムを検証してください。Linux ARM64にamd64バイナリをインストールしたり、廃止されたapt-keyの手順を使用したりしないでください。自動化ではCLI/actionのバージョンを固定してください。

```bash
trivy --version
# Replace with an immutable reference that you actually own.
IMAGE_REF='registry.example.com/team/app@sha256:REPLACE_WITH_64_HEX_DIGEST'
trivy image --severity HIGH,CRITICAL --exit-code 1 "$IMAGE_REF"
trivy image --format json --output results.json "$IMAGE_REF"
trivy image --format sarif --output results.sarif "$IMAGE_REF"
trivy image --scanners vuln,secret "$IMAGE_REF"
trivy fs --scanners vuln,secret,misconfig .
trivy config ./k8s/
trivy config ./charts/my-app/ --helm-values ./charts/my-app/values.yaml
```

`IMAGE_REF` は実際のダイジェストが必要な意図的なプレースホルダーです。`--scanners config` ではなく `misconfig` を使用してください。`--ignore-unfixed` は修正のない脆弱性を非表示にするため、デフォルトのゲートで無差別に有効にしないでください。レジストリ、脆弱性/Javaデータベース、チェックバンドルに必要なネットワーク接続やキャッシュ要件を確認してください。`trivy config` に `--offline-scan` オプションはありません。

### 設定と例外

```yaml
# Baseline for image/filesystem scans; explicitly review exceptions in .trivyignore.
severity:
  - HIGH
  - CRITICAL
exit-code: 1
ignorefile: .trivyignore
scan:
  scanners:
    - vuln
    - secret
    - misconfig
  parallel: 2
  disable-telemetry: true
vulnerability:
  ignore-unfixed: false
```

これはイメージ/ファイルシステムスキャンの基準設定です。未対応の vulnerability.type やトップレベルのignoreリストを追加しないでください。.trivyignore/サポートされているignore-policy形式を使って例外を管理し、シークレットと脆弱性の例外を区別してください。例の.trivyignoreにはデフォルトの除外項目はありません。

<span id="trivy-overview"></span>

### Trivy Operator

```bash
helm repo add aqua https://aquasecurity.github.io/helm-charts/
helm repo update aqua
helm upgrade --install trivy-operator aqua/trivy-operator   --version 0.39.0 --namespace trivy-system --create-namespace   --values trivy-operator-values.yaml
kubectl get vulnerabilityreports -A
```

Chart 0.39.0はアプリケーション0.37.0をデプロイします。[valuesファイル](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/security/image-security/trivy-operator-values.yaml)ではignoreUnfixed:falseを明示的に設定しています。レポートはOperatorが生成した結果です。捏造したCVE/パッケージバージョンのマニフェストをスキャンの証拠として適用しないでください。実際のレポートスキーマ、監視対象のnamespace、レジストリ認証情報、スキャンJobの権限、リソースを確認してください。この監査ではChart 0.37.0をレンダリングして確認しました。Chart 0.39.0の値については2026年12月19日に`ignoreUnfixed`を確認しましたが、レンダリングはしていません。

<span id="basic-scanning-vs-enhanced-scanning"></span>
<span id="enabling-enhanced-scanning"></span>
<span id="retrieving-scan-results"></span>
<span id="notifications-via-eventbridge"></span>

## Amazon ECRのイメージスキャン

| プロパティ | Basic | Enhanced |
|---|---|---|
| 現在のエンジン | AWSネイティブスキャナー | Amazon Inspector |
| 対象範囲 | OSパッケージの脆弱性 | OSおよびサポート対象の言語パッケージ |
| 頻度 | 手動またはプッシュ時のスキャン | プッシュ時または継続的 |
| 結果 | imageScanFindings.findings | imageScanFindings.enhancedFindings |
| イベント | ECR Basicスキャン完了 | Inspector2のスキャン/検出イベント |

以前のClairに関する説明と、現在のBasicエンジンを混同しないでください。スキャンモードを切り替えると、すでに存在する結果の表示方法が変わる場合があります。Enhancedの対象範囲は、リポジトリフィルター、再スキャン期間、サポート対象イメージの条件によって異なります。すべてのイメージが永久にスキャンされるわけではありません。アーカイブ済みイメージは、スキャン前に復元する必要があります。

```bash
aws ecr put-registry-scanning-configuration --scan-type ENHANCED --rules '[
  {"repositoryFilters":[{"filter":"production/*","filterType":"WILDCARD"}],"scanFrequency":"CONTINUOUS_SCAN"},
  {"repositoryFilters":[{"filter":"development/*","filterType":"WILDCARD"}],"scanFrequency":"SCAN_ON_PUSH"}
]'
# Enhanced results. For Basic, query findings instead of enhancedFindings.
aws ecr describe-image-scan-findings --repository-name production/my-app   --image-id imageDigest=sha256:REPLACE_WITH_64_HEX_DIGEST   --query 'imageScanFindings.enhancedFindings[?severity==`CRITICAL`]'
```

設定コマンドはレジストリ設定を書き込みますが、この監査では実行していません。DescribeImagesにある古いBasicの要約に頼るのではなく、DescribeImageScanFindingsを使用してください。ECRスキャンを有効にしても、脆弱なイメージのプッシュ、プル、デプロイが自動的にブロックされるわけではありません。

### Inspectorのアラートと権限

Enhancedの検出結果は、sourceがaws.inspector2、detail-typeがInspector2 Finding、detail.severity/status/resources[].typeを使ってフィルタリングしてください。これをBasic ECR Image Scanやfinding-severity-countsと混在させないでください。数値が0のフィールドも存在します。exists:trueは脆弱性の件数が正であることを意味しません。

[CloudFormationの完全な例](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/security/image-security/inspector-alerts.yaml)では、暗号化されたSNSトピックをEventBridge実行ロールに接続します。同一アカウント/リージョンに既存の対称Customer Managed KMSキーが必要で、そのキーのポリシーはIAMへの委任を許可する必要があります。承認済みのSNSコンシューマーサブスクリプションは別途必要です。現在のEventBridgeはSNSターゲットに実行ロールをサポートしています。イベントバス向けのKMS SourceArn/SourceAccount条件を、サービスプリンシパルから暗号化されたSNSへ直接接続する経路にコピーしないでください。このテンプレートはcfn-lintを通過しましたが、実際の配信、KMS認可、再試行にはデプロイ環境でのテストが必要です。

<span id="cosign-overview"></span>
<span id="cosign-installation"></span>
<span id="key-based-signing"></span>
<span id="keyless-signing-oidc-based"></span>
<span id="github-actions-integration"></span>

<span id="image-signing-with-cosignsigstore"></span>

## Cosign/Sigstoreによるイメージ署名

### 署名の順序と信頼

一般的なレジストリの流れでは、イメージをプッシュし、ダイジェストを取得して、そのダイジェストに署名します。信頼された鍵または正確なOIDC issuer/identity、ダイジェスト、必要な透明性/タイムスタンプの証拠を検証してください。署名だけでは、署名者が承認済みであることも、脆弱性がないことも確認できません。

```bash
cosign version
cosign generate-key-pair
cosign sign --key cosign.key "$IMAGE_REF"
cosign verify --key cosign.pub "$IMAGE_REF"
```

秘密鍵をコミットしないでください。認証情報マネージャー/KMSまたは同等の制御を使って、鍵のライフサイクルを管理してください。キーレスのGitHub Actionsではid-token:writeとActions OIDC環境を使用します。GITHUB_TOKENはレジストリ/APIの認証情報であり、OIDC IDトークンそのものではありません。

```bash
cosign sign --yes "$IMAGE_REF"
cosign verify   --certificate-identity 'https://github.com/example-org/example-app/.github/workflows/secure-build.yaml@refs/heads/main'   --certificate-oidc-issuer 'https://token.actions.githubusercontent.com'   "$IMAGE_REF"
```

identityは承認済みのワークフローに置き換えてください。--certificate-identity-regexpが受け取るのは正規表現であり、globではありません。`https://github.com/org/repo/*`のような許容範囲の広い式ではなく、正確なidentityまたはアンカー付きの正規表現を推奨します。Cosign 3のbundle/OCI-referrerと下流検証ツールとの互換性を確認してください。

<span id="kyverno-imageverify"></span>

## Admission Controlでのイメージ検証

Kyverno 1.19.1では、ClusterPolicyが非推奨であるという警告が出ます。新しい例ではpolicies.kyverno.io/v1のValidatingPolicyとImageValidatingPolicyを使用します。従来のverifyImagesルールは、新しいポリシー種別の名前ではありません。

### レジストリとダイジェストのポリシー

```yaml
apiVersion: policies.kyverno.io/v1
kind: ValidatingPolicy
metadata:
  name: approved-registry-and-digest
spec:
  failurePolicy: Fail
  validationActions: [Deny]
  evaluation:
    background:
      enabled: false
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: [v1]
        operations: [CREATE, UPDATE]
        resources: [pods, pods/ephemeralcontainers]
  variables:
    - name: containers
      expression: >-
        object.spec.containers +
        (has(object.spec.initContainers) ? object.spec.initContainers : []) +
        (has(object.spec.ephemeralContainers) ? object.spec.ephemeralContainers : [])
  validations:
    - expression: >-
        variables.containers.all(c,
          c.image.matches('^ghcr[.]io/example-org/[a-z0-9._/-]+@sha256:[a-f0-9]{64}$'))
      message: All container images must use the approved repository and a SHA-256 digest.
```

これはpods/ephemeralcontainersの更新を含め、通常のコンテナ、initコンテナ、ephemeralコンテナを対象にします。example-orgは承認済みのリポジトリに置き換えてください。ダイジェストの形式でコンテンツアドレスを固定できますが、署名や脆弱性の検証は行われません。

### ワークフロー署名のポリシー

```yaml
apiVersion: policies.kyverno.io/v1
kind: ImageValidatingPolicy
metadata:
  name: verify-approved-workflow
spec:
  failurePolicy: Fail
  validationActions: [Deny]
  evaluation:
    background:
      enabled: false
  matchConstraints:
    resourceRules:
      - apiGroups: [""]
        apiVersions: [v1]
        operations: [CREATE, UPDATE]
        resources: [pods, pods/ephemeralcontainers]
  matchImageReferences:
    - glob: ghcr.io/example-org/*
  validationConfigurations:
    mutateDigest: false
    verifyDigest: true
    required: true
  images:
    - name: workloadImages
      expression: >-
        (object.spec.containers +
        (has(object.spec.initContainers) ? object.spec.initContainers : []) +
        (has(object.spec.ephemeralContainers) ? object.spec.ephemeralContainers : []))
        .map(c, c.image)
  attestors:
    - name: githubRelease
      cosign:
        keyless:
          identities:
            - issuer: https://token.actions.githubusercontent.com
              subject: https://github.com/example-org/example-app/.github/workflows/secure-build.yaml@refs/heads/main
        ctlog:
          url: https://rekor.sigstore.dev
          insecureIgnoreTlog: false
          insecureIgnoreSCT: false
  validations:
    - expression: >-
        images.workloadImages.map(image,
          verifyImageSignatures(image, [attestors.githubRelease]))
          .all(result, result > 0)
      message: Image signature must match the approved workflow and transparency proof.
```

matchImageReferencesの範囲外にあるイメージは、イメージ検証の対象外になることがあります。そのため、レジストリポリシーも適用してください。namespaceの例外、PolicyExceptionへのアクセス、webhookの可用性/タイムアウト、レジストリ認証情報、TLSの信頼を設計したうえで、実際のAdmissionリクエストをテストしてください。署名ポリシーはCRDスキーマに照らして確認しましたが、実際のレジストリ/Fulcio/Rekor検証を行った証拠ではありません。本番環境向けの例では透明性チェックを無効にしません。

<span id="connaisseur"></span>

### Connaisseurの代替案: 従来の署名経路

**Connaisseur 3.13.0は、デフォルトのCosign 3 bundleを利用しません**。従来の署名タグとSimpleSigningペイロードを使うcosign/v2の検証経路を使用します。互換性のある署名生成ツールを別途使用してください。[従来の署名スクリプト](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/security/image-security/connaisseur-sign-legacy.sh)では、透明性情報のアップロード/検証を維持しつつ、Cosign 3.1.3の`--new-bundle-format=false --registry-referrers-mode=legacy`を明示的に設定しています。付属の署名設定では、従来の検証ツールのログ形式に合わせてRekor v1を明示的に選択します。実際に承認された鍵とダイジェストを指定してください。この経路はsecure-build.yamlのデフォルトのbundle形式とは別です。そのワークフローのデフォルト出力をConnaisseurに直接渡さないでください。従来のフラグは非推奨のため、署名生成側と検証側を連携して移行する計画を立ててください。CLIオプションと両方のソースコントラクトは確認しましたが、レジストリ/署名の統合は実行していません。

Connaisseur 3.13.0/chart 2.13.0も選択肢の1つです。[valuesの例](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/security/image-security/connaisseur-values.yaml)では、validatorsとpolicyをapplicationの下に置き、denyを明示的に定義された静的validatorとして設定しています。同梱されている公開鍵は合成されたテスト鍵であり、実際の信頼鍵に置き換える必要があります。

```bash
helm repo add connaisseur https://sse-secure-systems.github.io/connaisseur/charts
helm upgrade --install connaisseur connaisseur/connaisseur   --version 2.13.0 --namespace connaisseur --create-namespace   --values connaisseur-values.yaml
kubectl label namespace production securesystemsengineering.connaisseur/webhook=validate
```

この例ではnamespace単位のvalidateモードを使用し、そのラベルが付いたnamespaceだけをチェックします。namespaceラベルを変更できるidentityはこの選択を回避できるため、その権限を管理してください。KyvernoとConnaisseurは代替手段であり、両方をインストールする必要はありません。Helmによるレンダリングは、実際の署名に対する許可/拒否のテストの代わりにはなりません。

<span id="sbom-software-bill-of-materials-generation"></span>
<span id="sbom-based-vulnerability-scanning"></span>
<span id="slsa-supply-chain-levels-for-software-artifacts"></span>

## サプライチェーンセキュリティ

### SBOMとアテステーション

```bash
syft "$IMAGE_REF" -o spdx-json=sbom.spdx.json
trivy image --format spdx-json --output sbom.spdx.json "$IMAGE_REF"
trivy sbom sbom.spdx.json
# Alternatively, Grype:
# grype sbom:sbom.spdx.json
cosign attest --yes --type spdxjson --predicate sbom.spdx.json "$IMAGE_REF"
cosign verify-attestation --type spdxjson   --certificate-identity 'https://github.com/example-org/example-app/.github/workflows/secure-build.yaml@refs/heads/main'   --certificate-oidc-issuer 'https://token.actions.githubusercontent.com' "$IMAGE_REF"
```

SyftとTrivyによる生成コマンドは、どちらか一方を使用する選択肢です。SBOMはツールが検出したものを一覧化しますが、完全性や安全性を保証するものではありません。cosign attach sbomは非推奨です。また、通常の添付は署名付きアテステーションとは異なります。predicateの内容、subjectダイジェスト、署名者、検証時刻、ポリシーをまとめて検証してください。

SBOMツールが読み取るパッケージレコードがイメージのどこにあるか、エントリーが欠落する理由、リストを実行中のPodに関連付ける方法については、[コンテナイメージ内のパッケージリストの原則](./19-image-package-records.md)を参照してください。

### SLSA provenance

provenanceは、ビルド入力、ビルダー、成果物の間の関係を記録します。生成actionを呼び出しただけで、SLSA Build Level 3を満たすことにはなりません。関連する分離、provenanceの偽造耐性、ソースポリシーの要件を個別に評価してください。

既存のslsa-github-generator再利用可能ワークフローについては、サポート対象のツールチェーンと呼び出し元の要件を確認してください。以下の新しいワークフローでは、現在のactions/attestを使用しています。attest-build-provenanceのバージョン4はラッパーであり、新規実装にはactions/attestが案内されています。公開リポジトリと非公開リポジトリでは、GitHubプランとSigstoreの信頼ルートが異なるため、その違いを確認してください。

<span id="image-type-comparison"></span>
<span id="using-distroless-images"></span>
<span id="using-chainguard-images"></span>
<span id="alpine-security-hardening"></span>

## ベースイメージの選択

| イメージ | 特徴 | 確認事項 |
|---|---|---|
| Distroless | 標準ランタイムにはシェル/パッケージマネージャーが含まれない | デバッグ用バリアント、ライブラリ、アプリの依存関係は異なる |
| Alpine | muslベースの小型ディストリビューション | glibcとの互換性、メンテナンス期間、実際のダイジェスト |
| Chainguard | ランタイム用と開発用で異なる最小構成のバリアント | ランタイムイメージにシェル/pipが含まれると思い込まない |
| Ubuntu/Debian | パッケージ/ツールの選択肢が幅広い | サイズだけで脆弱性の件数は決まらない |
| Scratch | 空のベースイメージ | コピーしたバイナリ、CAファイル、アプリの依存関係にも脆弱性が含まれることがある |

古いGo 1.22/Alpine 3.19の例を、現在サポートされている基準と取り違えないでください。更新時には、メンテナンス状況、OSのEOL、CPU ABI、ダイジェスト、スキャン結果を確認してください。Distrolessにはビルドステージからバイナリをコピーします。Chainguard Pythonのパターンに従い、開発ステージで依存関係/venvを準備してから、ランタイムへコピーしてください。このドキュメントではDockerfileのビルドや脆弱性件数の比較は実行していません。

### 最小ベースイメージのビルド例

[完全なビルドコンテキスト](https://github.com/Atom-oh/kubernetes-docs/tree/main/examples/security/image-security/base-images)には、固定メッセージを出力するGo/Pythonプログラムと3つのDockerfileが含まれています。パターンを比較するにはDockerfileを選択してください。これらはWebサーバーの例ではありません。ベースインデックスのダイジェストとamd64/arm64の利用可否は確認しましたが、コンテナのビルド/ランタイムは実行していません。

**Dockerfile.distroless**

```dockerfile
FROM golang:1.27.2@sha256:820153096fda4de6ac1b7194d12e416b7dd8f4e9a33d17e0345b111b945162d8 AS builder
WORKDIR /src
COPY go.mod main.go ./
RUN CGO_ENABLED=0 go build -trimpath -o /out/app .
FROM gcr.io/distroless/static-debian13:nonroot@sha256:1c2c046bc09ed40fad370b599a0b1ae7987f55b01e247cf27a7c27cd97e5bbc7
COPY --from=builder /out/app /app
USER 65532:65532
ENTRYPOINT ["/app"]
```

**Dockerfile.chainguard**

```dockerfile
FROM cgr.dev/chainguard/python:latest-dev@sha256:b0bc807f4334fea6adaac0f4dfbde255b9938ca957facb26eaed8bb448fce473 AS builder
WORKDIR /app
COPY requirements.txt ./
RUN python -m venv /app/venv && /app/venv/bin/pip install --no-cache-dir -r requirements.txt
FROM cgr.dev/chainguard/python:latest@sha256:b5decb00aa1cb65ab71bb3f6632a44bb8e6fd8d661de1f0342fd513a06837b9a
WORKDIR /app
COPY --from=builder /app/venv /app/venv
COPY app.py /app/app.py
USER 65532:65532
ENTRYPOINT ["/app/venv/bin/python", "/app/app.py"]
```

**Dockerfile.alpine**

```dockerfile
FROM alpine:3.24.1@sha256:28bd5fe8b56d1bd048e5babf5b10710ebe0bae67db86916198a6eec434943f8b
RUN apk add --no-cache python3 && addgroup -g 10001 app && adduser -D -u 10001 -G app app
WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py
USER 10001:10001
ENTRYPOINT ["python3", "/app/app.py"]
```

アプリはGo 1.27.1とPython 3.12で直接実行し、3つのDockerfileすべてがHIGH/CRITICALの設定チェックに合格しました。このフィクスチャではPythonのrequirementsは空です。実際の依存関係を追加する場合は、ロック/ハッシュ、ビルダー/ランタイムのABIチェック、脆弱性スキャンが必要です。Alpineのapkリポジトリ管理とベースダイジェストの更新は、別途行ってください。

<span id="using-private-registries"></span>
<span id="image-pull-policies"></span>
<span id="immutable-tag-policy-kyverno"></span>

## イメージレジストリのベストプラクティス

- プライベートイメージには、承認済みのプル用identityが必要です。ECRのkubelet/node/Fargate実行ロールは、アプリケーションのPod Identityとは異なります。
- 外部レジストリには、有効なkubernetes.io/dockerconfigjson SecretとServiceAccountのimagePullSecretsを使用できます。Base64は暗号化ではありません。
- imagePullPolicy:Alwaysが制御するのはレジストリ参照の確認であり、署名の検証ではありません。ダイジェストの固定、Admission検証、スキャンゲートを別途設定してください。
- latestだけを禁止するパターンでは、省略されたタグやinit/ephemeralイメージを見逃す場合があります。上記のレジストリ/ダイジェストポリシーを使って対象範囲をテストしてください。
- 意図的に公開されているイメージを匿名でプルできること自体は、必ずしも脆弱性ではありません。機密性、プッシュ権限、provenance、レート制限、ライセンス要件はそれぞれ分けて検討してください。
- 保持/ガベージコレクションによって、稼働中のダイジェストや必要な署名/アテステーションのreferrerが削除されないようにしてください。復旧もテストしてください。

<span id="complete-image-security-pipeline"></span>

<span id="cicd-pipeline-integration"></span>

## CI/CDパイプラインへの統合

アプリケーションリポジトリの.github/workflows/secure-build.yamlに配置する前に、[ワークフローファイル全体](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/security/image-security/secure-build.yaml)を確認してください。実際のDockerfileとビルドコンテキストが前提条件です。このワークフローが意図する特性は次のとおりです。

1. PRのスキャンでは読み取り専用のJobを使い、レジストリへの公開/OIDC署名は行いません。
2. mainへのpush時のリリースJobでは、一度だけビルドして、そのローカルイメージをスキャンします。
3. 再ビルドせずにプッシュし、RepoDigestを取得します。
4. 署名、検証、SBOMアテステーション、provenanceには同じダイジェストを使います。
5. actionはレビュー済みのコミットSHAに固定し、個別の成果物ストレージレコードは無効にします。

```yaml
name: Secure Image Build
on:
  pull_request:
    branches: [main]
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  pull-request-scan:
    if: github.event_name == 'pull_request'
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - uses: docker/setup-buildx-action@37fe631027851001ddb9b187196cc803df7f5f0e # v4.3.0
      - uses: docker/build-push-action@53b7df96c91f9c12dcc8a07bcb9ccacbed38856a # v7.3.0
        with:
          context: .
          load: true
          tags: local/audit-app:${{ github.sha }}
      - uses: aquasecurity/trivy-action@ed142fd0673e97e23eac54620cfb913e5ce36c25 # v0.36.0
        with:
          version: v0.76.0
          scan-type: image
          image-ref: local/audit-app:${{ github.sha }}
          scanners: vuln,secret
          severity: HIGH,CRITICAL
          exit-code: '1'
          ignore-unfixed: 'false'
  release:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    runs-on: ubuntu-24.04
    permissions:
      contents: read
      packages: write
      id-token: write
      attestations: write
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - name: Normalize the registry image name
        id: image
        shell: bash
        run: |
          set -euo pipefail
          repository="ghcr.io/${GITHUB_REPOSITORY,,}"
          printf 'repository=%s\ntag=%s:%s\n' "$repository" "$repository" "$GITHUB_SHA" >> "$GITHUB_OUTPUT"
      - uses: docker/setup-buildx-action@37fe631027851001ddb9b187196cc803df7f5f0e # v4.3.0
      - name: Build once into the local image store
        uses: docker/build-push-action@53b7df96c91f9c12dcc8a07bcb9ccacbed38856a # v7.3.0
        with:
          context: .
          load: true
          tags: ${{ steps.image.outputs.tag }}
      - name: Scan the exact local artifact that will be pushed
        uses: aquasecurity/trivy-action@ed142fd0673e97e23eac54620cfb913e5ce36c25 # v0.36.0
        with:
          version: v0.76.0
          scan-type: image
          image-ref: ${{ steps.image.outputs.tag }}
          scanners: vuln,secret
          severity: HIGH,CRITICAL
          exit-code: '1'
          ignore-unfixed: 'false'
      - uses: docker/login-action@dbcb813823bdd20940b903addbd779551569679f # v4.6.0
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - name: Push without rebuilding and capture the registry digest
        id: published
        env:
          IMAGE_TAG: ${{ steps.image.outputs.tag }}
          IMAGE_REPOSITORY: ${{ steps.image.outputs.repository }}
        shell: bash
        run: |
          set -euo pipefail
          docker push "$IMAGE_TAG"
          ref=$(docker image inspect "$IMAGE_TAG" --format '{{index .RepoDigests 0}}')
          digest="${ref##*@}"
          [[ "$ref" == "$IMAGE_REPOSITORY"@* ]]
          [[ "$digest" =~ ^sha256:[a-f0-9]{64}$ ]]
          printf 'ref=%s\ndigest=%s\n' "$ref" "$digest" >> "$GITHUB_OUTPUT"
      - uses: sigstore/cosign-installer@6f9f17788090df1f26f669e9d70d6ae9567deba6 # v4.1.2
        with:
          cosign-release: v3.1.3
      - name: Sign and verify the immutable image
        env:
          IMAGE_REF: ${{ steps.published.outputs.ref }}
        shell: bash
        run: |
          set -euo pipefail
          cosign sign --yes "$IMAGE_REF"
          cosign verify --certificate-identity "${GITHUB_SERVER_URL}/${GITHUB_WORKFLOW_REF}"             --certificate-oidc-issuer https://token.actions.githubusercontent.com "$IMAGE_REF"
      - name: Generate SBOM for the pushed digest
        uses: anchore/sbom-action@3ad7283483fc7af8ff2b4ea19663c2d5ca935e26 # v0.24.2
        with:
          image: ${{ steps.published.outputs.ref }}
          syft-version: v1.51.1
          format: spdx-json
          output-file: sbom.spdx.json
          upload-artifact: false
      - name: Sign the SBOM as an attestation
        env:
          IMAGE_REF: ${{ steps.published.outputs.ref }}
        shell: bash
        run: |
          set -euo pipefail
          cosign attest --yes --type spdxjson --predicate sbom.spdx.json "$IMAGE_REF"
          cosign verify-attestation --type spdxjson             --certificate-identity "${GITHUB_SERVER_URL}/${GITHUB_WORKFLOW_REF}"             --certificate-oidc-issuer https://token.actions.githubusercontent.com "$IMAGE_REF"
      - name: Publish build provenance
        uses: actions/attest@1e69f48acb82d1966a394da916b4c1698aa569d6 # v4.2.2
        with:
          subject-name: ${{ steps.image.outputs.repository }}
          subject-digest: ${{ steps.published.outputs.digest }}
          push-to-registry: true
          create-storage-record: false
```

GHCRパッケージの権限、Actions OIDC、アテステーションのプラン対応、ネットワークアクセスを設定してください。ワークフローのYAML/action入力値とシェル構文は確認しましたが、GitHub Runnerでのビルド/プッシュ/署名/アテステーションのワークフローは実行していません。SBOM/署名の失敗を無視したり、空のダイジェストを後続に渡したりしないでください。SARIFアップロードを追加する場合は、forkからのPRでのsecurity-events権限と、スキャン失敗後の結果保持を別途考慮してください。

## 実施したチェックと制限事項

- Trivy 0.76: 合成したシークレットのケース2件と、Dockerfileの非rootチェック2件。実際のCVEデータベースやリモートイメージのスキャンは行っていません。
- Cosign 3.1.3: 合成したローカル鍵/blobを使った有効な検証と改ざん検証。この非公開フィクスチャで透明性を省略したことは、本番環境のレジストリ/OIDC検証を示すものではありません。
- Kyverno 1.19.1: init/ephemeralコンテナを含むCELのレジストリ/ダイジェストオブジェクトのケース6件と、固定されたCRDスキーマ2件。実際のAdmissionやネットワーク経由の署名検証は行っていません。
- Trivy Operator/ConnaisseurのHelmレンダリング、合成したECR APIモデル/JMESPathフィクスチャ、CloudFormationのlint、actionlintを実行しました。AWSリソース、通知、レジストリへのプッシュは実行していません。

<span id="summary"></span>
<span id="recommendations"></span>

## 参考資料

- [Trivyのリリース](https://github.com/aquasecurity/trivy/releases/tag/v0.76.0)
- [Trivyのドキュメント](https://aquasecurity.github.io/trivy/)
- [Trivy OperatorのChart](https://github.com/aquasecurity/trivy-operator/tree/v0.37.0/deploy/helm)
- [ECRスキャン](https://docs.aws.amazon.com/AmazonECR/latest/userguide/image-scanning.html)
- [Inspectorのイベントスキーマ](https://docs.aws.amazon.com/inspector/latest/user/eventbridge-integration.html)
- [EventBridgeターゲットの認可](https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-use-resource-based.html)
- [SNSとKMSの互換性](https://docs.aws.amazon.com/sns/latest/dg/sns-key-management.html)
- [Cosign 3.1.3](https://github.com/sigstore/cosign/releases/tag/v3.1.3)
- [Sigstoreによる検証](https://docs.sigstore.dev/cosign/verifying/verify/)
- [Kyverno CELへの移行](https://kyverno.io/docs/guides/migration-to-cel/)
- [Kyverno ImageValidatingPolicy](https://kyverno.io/docs/policy-types/image-validating-policy/)
- [Connaisseurのnamespace単位の検証](https://github.com/sse-secure-systems/connaisseur/blob/v3.13.0/docs/features/namespaced_validation.md)
- [SLSAの要件](https://slsa.dev/spec/v1.2/build-requirements)
- [GitHubのattest action](https://github.com/actions/attest/tree/v4.2.2)
- [Distroless](https://github.com/GoogleContainerTools/distroless)
- [Chainguard Python](https://images.chainguard.dev/directory/image/python/overview)
