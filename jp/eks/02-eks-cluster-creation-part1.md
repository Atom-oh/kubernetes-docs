# パート 1：前提条件

> **最終更新日**：2026年12月19日

Amazon EKS クラスターを作成する方法はいくつかあります。この章では、さまざまなツールや方法を使って EKS クラスターを作成する方法を学びます。

**現在のリリース：** EKS 1.37 は2026年10月1日に利用可能になりました。

**例で使用する基準：** クラスター作成の各章では、検証済みの EKS 1.36 を基準として使用します。別のサポート対象バージョンを選ぶ前に、使用するツール、ノードイメージ、アドオンとの互換性を確認してください。

## 目次

1. [前提条件](#prerequisites)
2. [eksctl](02-eks-cluster-creation-part2.md)
3. [AWS Management Console と CLI](02-eks-cluster-creation-part3.md)
4. [Terraform](02-eks-cluster-creation-part4.md)
5. [アクセス、検証、アップグレード、削除](02-eks-cluster-creation-part5.md)
6. [完全ガイドと CDK](02-eks-cluster-creation.md)

## 前提条件

EKS クラスターを作成する前に、以下の前提条件を満たす必要があります。

### 1. AWS アカウント

有効な AWS アカウントが必要です。AWS アカウントをお持ちでない場合は、[AWS のウェブサイト](https://aws.amazon.com/)から登録できます。

### 2. IAM 権限

必要な権限は、使用するツールと、そのツールが管理するリソースによって異なります。すべてのリソースに対して `eks:*`、`ec2:*`、`iam:*`、`cloudformation:*` を許可するポリシーは、必須の最小権限ポリシーではありません。

| タスク | 確認する権限の範囲 |
| --- | --- |
| EKS クラスター／ノードグループの管理 | 必要な EKS アクションと対象リソース |
| 既存の IAM ロールの受け渡し | 承認済みのロール ARN およびサービス条件に対する `iam:PassRole` |
| IAM ロール／ポリシー／OIDC プロバイダーの作成 | ツールが管理する IAM リソースと名前／タグの範囲 |
| ネットワークの作成 | 新しい VPC、サブネット、セキュリティグループに対する EC2 アクション |
| eksctl／CDK の使用 | 関連する CloudFormation スタック、実行ロール、ブートストラップリソース |

プロビジョニング用の認証情報、クラスターのサービスロール、ノードロールはそれぞれ別のものです。SCP、アクセス許可の境界、セッションポリシーも引き続き適用されます。組織のプロビジョニング権限を、生成されたテンプレート／プランと照らし合わせて確認してください。Auto Mode のロール要件は、従来型のノードグループとは異なります。

参考資料：[EKS の IAM アクションとリソース](https://docs.aws.amazon.com/service-authorization/latest/reference/list_amazonelastickubernetesservice.html)、[Auto Mode のロール](https://docs.aws.amazon.com/eks/latest/userguide/auto-cluster-iam-role.html)。

### 3. ツールのインストール

#### AWS CLI

お使いの OS／CPU に適したパッケージを選び、[AWS CLI v2 の公式インストールガイド](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html)に従って署名を検証してください。既存の v1／v2 インストールを使用している場合は、まず更新／移行手順を確認してください。

| 環境 | 公式パッケージ／インストール方法 |
| --- | --- |
| macOS | 署名済みの `AWSCLIV2.pkg` |
| Linux x86_64 | PGP 署名を検証する `awscli-exe-linux-x86_64.zip` |
| Linux ARM64 | PGP 署名を検証する `awscli-exe-linux-aarch64.zip` |
| Windows | サポート対象の Windows バージョン用 MSI インストーラー |

Linux x86_64 用パッケージを ARM でそのまま使用しないでください。`aws --version` で現在有効な CLI を確認します。組織で IAM Identity Center を使用している場合は、承認済みのプロファイルを次のように設定してください。使用していない場合は、長期アクセスキーを前提とせず、組織のフェデレーション手順に従ってください。

```bash
aws configure sso --profile eks-docs
aws sso login --profile eks-docs
aws sts get-caller-identity --profile eks-docs
export AWS_PROFILE=eks-docs
```

[IAM Identity Center 認証](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sso.html)を参照してください。以降のコマンドでも、承認済みのアカウント、ロール、リージョンを使用してください。

#### kubectl と eksctl（Linux/macOS）

この章の EKS 1.36 の例では、kubectl **1.36.8** と eksctl **0.231.0** を基準として使用します。サーバーと同じマイナーバージョンの kubectl を使用することを推奨します。サポートされるバージョン差はマイナーバージョンで ±1 です。古い EKS クラスターに対して、上流の `stable.txt` から最新のマイナーバージョンを無条件にインストールしないでください。

この Bash の例では AMD64／ARM64 を選択し、インストール前に公式チェックサムを検証します。`curl`、`tar`、`awk`、および `sha256sum` または `shasum` が必要です。`/usr/local/bin` へのインストールには管理者権限が必要です。ダウンロードまたはチェックサムの検証に失敗すると、インストールは停止します。

```bash
(
  set -e
  case "$(uname -s)" in
    Linux) EKS_TOOL_OS=linux; EKS_ARCHIVE_OS=Linux ;;
    Darwin) EKS_TOOL_OS=darwin; EKS_ARCHIVE_OS=Darwin ;;
    *) printf 'Use the official installer for this operating system\n' >&2; exit 1 ;;
  esac
  case "$(uname -m)" in
    x86_64) EKS_TOOL_ARCH=amd64 ;;
    aarch64|arm64) EKS_TOOL_ARCH=arm64 ;;
    *) printf 'Select a supported CPU architecture\n' >&2; exit 1 ;;
  esac
  EKS_TOOL_ARCHIVE="eksctl_${EKS_ARCHIVE_OS}_${EKS_TOOL_ARCH}.tar.gz"
  EKS_TOOL_DIR=$(mktemp -d)
  : "${EKS_TOOL_DIR:?}"
  trap 'rm -f -- "$EKS_TOOL_DIR/kubectl" "$EKS_TOOL_DIR/kubectl.sha256" "$EKS_TOOL_DIR/eksctl" "$EKS_TOOL_DIR/eksctl_checksums.txt" "$EKS_TOOL_DIR/$EKS_TOOL_ARCHIVE" "$EKS_TOOL_DIR/selected.sha256"; rmdir -- "$EKS_TOOL_DIR"' EXIT
  cd "$EKS_TOOL_DIR" || exit 1
  verify_sha() {
    if command -v sha256sum >/dev/null 2>&1; then
      sha256sum --check "$1"
    else
      shasum -a 256 --check "$1"
    fi
  }
  EKS_KUBECTL_VERSION=v1.36.8
  curl -fL "https://dl.k8s.io/release/$EKS_KUBECTL_VERSION/bin/$EKS_TOOL_OS/$EKS_TOOL_ARCH/kubectl" -o kubectl || exit 1
  curl -fL "https://dl.k8s.io/release/$EKS_KUBECTL_VERSION/bin/$EKS_TOOL_OS/$EKS_TOOL_ARCH/kubectl.sha256" -o kubectl.sha256 || exit 1
  printf '%s  kubectl\n' "$(tr -d '[:space:]' < kubectl.sha256)" > selected.sha256
  verify_sha selected.sha256 || exit 1

  EKSCTL_VERSION=0.231.0
  curl -fL "https://github.com/eksctl-io/eksctl/releases/download/v$EKSCTL_VERSION/$EKS_TOOL_ARCHIVE" -o "$EKS_TOOL_ARCHIVE" || exit 1
  curl -fL "https://github.com/eksctl-io/eksctl/releases/download/v$EKSCTL_VERSION/eksctl_checksums.txt" -o eksctl_checksums.txt || exit 1
  awk -v name="$EKS_TOOL_ARCHIVE" '$2 == name {print; count++} END {if (count != 1) exit 1}' \
    eksctl_checksums.txt > selected.sha256 || exit 1
  verify_sha selected.sha256 || exit 1
  tar -xzf "$EKS_TOOL_ARCHIVE" eksctl || exit 1
  sudo install -m 0755 kubectl /usr/local/bin/kubectl || exit 1
  sudo install -m 0755 eksctl /usr/local/bin/eksctl || exit 1
  kubectl version --client
  eksctl version
)
```

公式の手順：[Linux 用 kubectl](https://kubernetes.io/docs/tasks/tools/install-kubectl-linux/)、[macOS 用 kubectl](https://kubernetes.io/docs/tasks/tools/install-kubectl-macos/)、[eksctl のインストール](https://eksctl.io/installation/)。

#### Windows

PowerShell で[公式の kubectl インストール手順](https://kubernetes.io/docs/tasks/tools/install-kubectl-windows/)に従ってください。この章の AMD64 の例では、[kubectl 1.36.8](https://dl.k8s.io/release/v1.36.8/bin/windows/amd64/kubectl.exe)と、同じパスにある `.sha256` ファイルを使用します。お使いの CPU に一致する Windows ZIP と、[eksctl 0.231.0 リリース](https://github.com/eksctl-io/eksctl/releases/tag/v0.231.0)の `eksctl_checksums.txt` を選択してください。

`Get-FileHash -Algorithm SHA256` の結果を公式ハッシュと比較し、一致しない場合は中止してください。検証後、ZIP を展開し、実行ファイルのディレクトリを PATH に追加してから、`kubectl version --client` と `eksctl version` で確認します。Bash で PowerShell の構文を実行しないでください。

また、AWS CLI の例で JSON を生成するために `jq` を用意してください。この監査では、クライアントの実際のダウンロード／インストールやログインは行っていません。

### 4. VPC とサブネット

![2 つのアベイラビリティーゾーンにまたがり、パブリックサブネットにロードバランサー、NAT Gateway、プライベートサブネットにワーカーノードを配置した EKS VPC アーキテクチャ図。](../.gitbook/assets/en-eks-02-eks-cluster-creation-part1-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-02-eks-cluster-creation-part1-0.html)

この図は NAT を使用する構成の一例であり、すべてのクラスターにインターネットアクセスが必要という意味ではありません。

リージョン EKS クラスターには、同じ VPC 内の異なる AZ に、少なくとも2つのサブネットが必要です。各クラスターサブネットには、EKS 用に少なくとも6個の使用可能な IP アドレスが必要です。AWS は少なくとも16個を推奨しています。ノード、Pod、ロードバランサー、アップグレード用に、追加のアドレスを計画してください。VPC DNS ホスト名と DNS 解決を有効にしてください。

すべての EKS クラスターにインターネットアクセスが必須というわけではありません。ノードとワークロードは、NAT／インターネット経由の経路、または必要な VPC エンドポイントとミラーイメージを通じて、Kubernetes API、イメージ、必要な AWS サービスにアクセスする必要があります。プライベート Kubernetes エンドポイントには、適切な DNS とルーティングが設定された VPC 内または接続済みネットワークからアクセスできます。

#### EKS クラスターの VPC タグ

`kubernetes.io/cluster/<cluster-name>` VPC タグはレガシーな仕組みであり、現在の EKS クラスター作成で一律に必要なものではありません。ロードバランシングでは、選択したコントローラーのサブネット検出ルールに従ってください。

- パブリックロードバランサー用のサブネット：`kubernetes.io/role/elb=1`
- 内部ロードバランサー用のサブネット：`kubernetes.io/role/internal-elb=1`

タグではルーティング、セキュリティグループ、空き IP 容量は設定されません。[VPC／サブネットの要件](https://docs.aws.amazon.com/eks/latest/userguide/network-reqs.html)および[インターネットアクセスのないクラスター](https://docs.aws.amazon.com/eks/latest/userguide/private-clusters.html)を参照してください。

## クイズ

この章で学んだ内容を確認するには、[EKS クラスター作成 - パート 1 クイズ](../quizzes/eks/02-eks-cluster-creation-part1-quiz.md)に挑戦してください。
