# Amazon EKS のセキュリティ

> **サポート対象バージョン**: EKS 標準サポート 1.35–1.37、延長サポート 1.32–1.34（2026年12月19日確認）
> **最終更新日**: 2026年12月19日

Amazon EKS（Elastic Kubernetes Service）でワークロードを安全に実行するには、さまざまなセキュリティレイヤーとベストプラクティスを理解し、実装する必要があります。このドキュメントでは、EKS クラスターのセキュリティを強化するための主要な概念、コンポーネント、ベストプラクティスを取り上げます。

## 目次

1. [EKS セキュリティの概要](#eks-security-overview)
2. [セキュリティ対策](#security-practices)
3. [IAM と認証](#iam-and-authentication)
4. [OIDC プロバイダーの詳細](#oidc-provider-deep-dive)
5. [EKS Pod Identity](#eks-pod-identity)
6. [クラスターエンドポイントのアクセス制御](#cluster-endpoint-access-control)
7. [ネットワークセキュリティ](#network-security)
8. [Pod のセキュリティ](#pod-security)
9. [Bottlerocket と読み取り専用 OS](#bottlerocket-and-read-only-os)
10. [IAM 権限境界](#iam-permission-boundaries)
11. [暗号化とシークレット管理](#encryption-and-secrets-management)
12. [コンプライアンスと監査](#compliance-and-auditing)
13. [セキュリティのモニタリングと検出](#security-monitoring-and-detection)
14. [EKS セキュリティのベストプラクティス](#eks-security-best-practices)
15. [金融サービスにおける EKS セキュリティの考慮事項](#eks-security-considerations-for-financial-services)

## EKS セキュリティの概要

インフラストラクチャ、クラスターアクセス、ワークロードの各制御を分けて考えます。コントロールプレーンは AWS が管理します。ノード／OS に対する責任は、EC2 のセルフマネージドノードまたはマネージドノード、Fargate、Auto Mode、Hybrid Nodes のどれを使うかによって異なります。アプリケーションイメージ、ID、データ処理、ワークロードポリシーについては、引き続きお客様が責任を負います。標準的な EC2 ノードの図は、お客様が Auto Mode／Fargate のホスト OS にパッチを適用することを意味しません。

![AWS が暗号化されたコントロールプレーン、etcd、KMS、IAM 認証を管理し、お客様がワーカーノード、Pod、ServiceAccount、セキュリティグループ、ネットワークポリシー、シークレットを保護する様子を示すアーキテクチャ図。](../.gitbook/assets/en-eks-05-eks-security-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-0.html)

## セキュリティ対策

適用範囲を明確にした複数の制御を使用します。単一のツールでゼロトラストを実現したり、ワークロードが安全であると証明したりすることはできません。呼び出し元／ワークロードの ID を検証し、意図した操作を認可し、ネットワーク経路を制限して、脅威モデルに応じた証拠を収集します。

<!-- Diagram repair pending: network policies filter traffic; posture findings are not continuous request authentication or complete zero-trust enforcement.
![Architecture diagram mapping five Zero Trust principles to the EKS implementation methods that satisfy each one, from encrypted communication via service mesh mTLS and least privilege via IRSA to traffic inspection via default-deny network policies.](../.gitbook/assets/en-eks-05-eks-security-1.png)

[🔍 View interactive diagram](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-1.html)
-->

### ID とネットワークの制御

IRSA と Pod Identity はワークロードに AWS 認証情報を提供し、NetworkPolicy はサポート対象のネットワークフィルタリングを行い、アドミッションエンジンは設定された Kubernetes リクエストを検査します。互換性のある、保守が継続されているサービスメッシュを使えば、mTLS とアプリケーショントラフィックポリシーを追加できます。AWS App Mesh は2026年9月30日にサポート終了となるため、既存のデプロイには、新たな標準推奨としてではなく、移行計画が必要です。

### サプライチェーンセキュリティ

SLSA などのレビュー済みビルド／来歴プロセスを使用し、SBOM でコンポーネントを棚卸しし、関連する脆弱性をスキャンして、意図した署名者 ID に照らしてアーティファクトの署名を検証します。Syft は SBOM ツール、Grype は脆弱性スキャナーです。ECR/Inspector などのスキャナーには、それぞれ固有の対象範囲と更新要件があります。イメージに署名したりスキャンしたりしても、そのコードが無害であることの証明にはなりません。ビルド ID、リポジトリ、アドミッション設定も保護してください。

現在の ECR は、AWS Signer によるマネージドイメージ署名と、Notation による手動署名の両方をサポートしています。署名とアドミッション時の検証は別のステップです。レジストリフィルター、署名プロファイルの権限、検証側の信頼設定を、意図したパイプラインに一致させる必要があります。

### ランタイム検出と Policy as Code

GuardDuty EKS Protection は、独立した EKS 監査ログストリームを分析します。Runtime Monitoring は別個のエージェントベース機能です。現在のサポート対象には、プラットフォーム／エージェント要件を満たす EKS on EC2 と Auto Mode が含まれますが、EKS Fargate と Hybrid Nodes は対象外です。CloudWatch への監査ログ配信は別途設定します。Security Hub CSPM は設定されたコントロールを評価し、Security Hub は検出結果を関連付けることができます。いずれも、アプリケーション認可や、規制要件すべてに対する評価に代わるものではありません。

必要なカーネル、コントローラー、API、メタデータとの統合に対応した、Falco、Gatekeeper、Kyverno などのサポート対象ランタイムツールやポリシーエンジンを使用します。gVisor/Kata などの追加のサンドボックスランタイムには、互換性のあるノード／ランタイム設計が必要であり、すべての EKS コンピューティング経路で利用できるわけではありません。ポリシー、イメージ、OS の強化は特定のリスクを低減しますが、あらゆる脱出や悪意ある操作が不可能になることを保証するものではありません。

Policy as Code ツールも、それぞれ異なる段階で動作します。Gatekeeper/Kyverno は Kubernetes アドミッションを評価し、CloudFormation Guard や Sentinel はインフラストラクチャの変更を評価し、AWS Config はサポート対象のデプロイ済みリソース設定を評価します。Detective などの調査ツールは、設定されたデータソースに依存します。これらの役割をランタイム防止と混同しないでください。

## IAM と認証

人間および自動化の IAM プリンシパルは、設定済みの IAM マッピング／アクセスエントリ経路を通じて認証されます。Kubernetes RBAC と EKS アクセスポリシーが Kubernetes 操作を認可し、許可設定は加算的に適用されます。EKS クラスターロールとノードロールは、サービスとノードによる AWS 呼び出しに使われます。これらは開発者の Kubernetes 権限ではありません。IRSA が使用する IAM OIDC プロバイダーは、Kubernetes ユーザーログイン用の外部 OIDC プロバイダーとは別のものです。また、アプリケーションの AWS 権限によって Kubernetes API 権限が付与されるわけではありません。認証モードを変更する前に管理者／ノードのマッピングを保持し、`kubectl --as` ではなく実際の IAM ログインで権限を検証してください。

詳細: [EKS クラスターアクセス認証: IAM とアクセスエントリ](./05-eks-security-cluster-access.md)

## OIDC プロバイダーの詳細

クラスターの OIDC 発行者と、EKS が公開する公開署名キーだけでは、IAM OIDC プロバイダーが作成されたり、ロールの引き受けが認可されたりすることはありません。IRSA には、ロールのアカウントにある IAM OIDC プロバイダー、発行者・subject・audience の範囲に限定したロールの信頼設定、そして投影されたトークンを STS AssumeRoleWithWebIdentity 経由で交換する互換性のある SDK が必要です。EKS は OIDC 署名キーを7日ごとにローテーションするため、独自のバリデーターは Cache-Control を尊重し、未知の kid 値を処理する必要があります。

詳細: [IRSA と OIDC プロバイダー](./05-eks-security-irsa-oidc.md)

## EKS Pod Identity

EKS Pod Identity は、EKS API の関連付け（クラスター、namespace、ServiceAccount と IAM ロールの対応付け）と `pods.eks.amazonaws.com` のロール信頼設定を通じて、Pod に一時的な AWS 認証情報を提供します。SDK はノードエージェントのコンテナ認証情報エンドポイントを呼び出し、エージェントは EKS Auth の AssumeRoleForPodIdentity を通じて認証情報を取得します。関連付けるロールはクラスターと同じアカウントになければなりません。他のアカウントのリソースには、対象ロールを連鎖してアクセスします。IRSA との比較、移行順序、ライブデモについては、[EKS ノードの IAM 権限を IRSA と Pod Identity に移行する](../security/17-eks-workload-identity-migration.md)を参照してください。

詳細: [EKS Pod Identity](./05-eks-security-pod-identity.md)

## クラスターエンドポイントのアクセス制御

エンドポイント設定はネットワーク到達性を決めますが、API 操作は引き続き認証と認可によって制御されます。運用要件に基づいてアクセス経路を選択し、ツールのデフォルトを前提にせず、実際の設定を確認してください。

| パブリック | プライベート | ネットワークの動作 |
|---|---|---|
| 有効 | 無効 | クライアントとノードにはパブリックアドレスへの経路が必要です。制限付き CIDR には実際のパブリック送信元 IP を含める必要があります |
| 無効 | 有効 | アクセスには、承認済みの接続ネットワークを含め、VPC／プライベート経路、DNS、セキュリティグループルールが必要です |
| 有効 | 有効 | クラスター VPC から発信されたリクエストはプライベート経路を使用し、許可された外部クライアントはパブリックアクセスを使用できます |

パブリックアドレスが設定されているだけでは、EC2 から EKS へのトラフィックが AWS ネットワークの外に出ることを意味しません。プライベートアクセスを有効にしても、呼び出し元が自動的に認可されたり、VPN/DNS が設定されたり、復旧経路が用意されたりするわけではありません。EKS では、少なくとも1つのアクセスモードが必要です。

### 既存の設定を確認して保持する

関連するブロックを同じシェルで実行し、新しいレビュー用ディレクトリを保持してください。Kubernetes のログインとは別に、エンドポイント設定を確認／復旧できる AWS 管理用 ID を使用します。これは復旧のために変更可能なエンドポイントアクセス項目のみを記録するものであり、関連しない VPC 設定や、以下で説明する一方向の egress モードの復元は試みません。

```bash
set -euo pipefail
umask 077
: "${CLUSTER_NAME:?Set the existing cluster name}"
: "${AWS_REGION:?Set its Region}"
ENDPOINT_REVIEW_DIR=$(mktemp -d -t eks-endpoint-review.XXXXXX)
printf 'Review records: %s\n' "$ENDPOINT_REVIEW_DIR"
aws eks describe-cluster --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --query cluster --output json > "$ENDPOINT_REVIEW_DIR/cluster-before.json"
python3 - "$ENDPOINT_REVIEW_DIR" "$CLUSTER_NAME" <<'PY'
import json, pathlib, sys, urllib.parse
root = pathlib.Path(sys.argv[1])
cluster = json.loads((root / "cluster-before.json").read_text())
if cluster["name"] != sys.argv[2] or cluster["status"] != "ACTIVE":
    raise SystemExit("Unexpected cluster or cluster is not ACTIVE")
endpoint = urllib.parse.urlparse(cluster["endpoint"])
if endpoint.scheme != "https" or not endpoint.hostname or endpoint.username or endpoint.password:
    raise SystemExit("Unexpected Kubernetes endpoint")
(root / "endpoint-host.txt").write_text(endpoint.hostname + "\n")
config = cluster["resourcesVpcConfig"]
before = {k: config[k] for k in ["endpointPublicAccess", "endpointPrivateAccess", "publicAccessCidrs"] if k in config}
(root / "endpoint-before.json").write_text(json.dumps(before, indent=2) + "\n")
(root / "endpoint-private.json").write_text(json.dumps({"endpointPublicAccess": False, "endpointPrivateAccess": True}, indent=2) + "\n")
(root / "ssm-remote-host.json").write_text(json.dumps({"host": [endpoint.hostname], "portNumber": ["443"], "localPortNumber": ["6443"]}, indent=2) + "\n")
print(json.dumps(before, indent=2))
PY
```

### パブリックアドレス経路を制限する

パブリック許可リストには、実際に承認されたパブリック NAT/VPN/オフィスの送信元 IP を含める必要があります。10.0.0.0/8 のようなプライベート範囲は、パブリック送信元アドレスを表すものではありません。203.0.113.0/24 のようなドキュメント用範囲はプレースホルダーであり、実際のオフィスネットワークではありません。

ネットワークの担当者が提示した JSON 配列を PUBLIC_EGRESS_CIDRS に設定します。この制約付きの例は IPv4 CIDR を受け付け、明らかなプライベート／デフォルト／ドキュメント用範囲を拒否します。ただし、所有権や現在のクライアントが範囲内に含まれることを証明するものではありません。適用範囲、クォータ、クラスターの IP ファミリー対応を確認してください。デュアルスタック／IPv6 設定には、別途検証済みの許可リストが必要です。

```bash
set -euo pipefail
: "${ENDPOINT_REVIEW_DIR:?Run the inspection step in this shell first}"
: "${PUBLIC_EGRESS_CIDRS:?Set a JSON array of approved actual public IPv4 egress CIDRs}"
python3 - "$ENDPOINT_REVIEW_DIR" "$PUBLIC_EGRESS_CIDRS" <<'PY'
import ipaddress, json, pathlib, sys
values = json.loads(sys.argv[2])
if not isinstance(values, list) or not values:
    raise SystemExit("Provide a nonempty reviewed CIDR list")
cidrs = []
for value in values:
    network = ipaddress.ip_network(value, strict=True)
    if network.version != 4 or network.prefixlen == 0 or not network.is_global or network.is_multicast or network.is_reserved:
        raise SystemExit("This IPv4 example requires actual public egress CIDRs, not private/default/documentation ranges")
    cidrs.append(str(network))
if len(cidrs) != len(set(cidrs)):
    raise SystemExit("Remove duplicate CIDRs")
desired = {"endpointPublicAccess": True, "endpointPrivateAccess": True, "publicAccessCidrs": cidrs}
path = pathlib.Path(sys.argv[1]) / "endpoint-public-restricted.json"
path.write_text(json.dumps(desired, indent=2) + "\n")
print(json.dumps(desired, indent=2))
PY
```

予定されているパブリック制限付き設定では、プライベートアクセスも有効になります。プライベートアクセスを有効にしない場合、ノード／Fargate のパブリック egress アドレスを引き続き許可する必要があり、そうしなければノードから API への通信が失敗する可能性があります。生成された JSON を確認してから、ENDPOINT_CHANGE=public-restricted を選択してください。

### プライベート接続経路

![管理者のワークステーションが、AWS VPN トンネル経由でクラスター VPC に入り、プライベートエンドポイントのみを通って EKS コントロールプレーン API サーバーに到達し、API サーバーをインターネットに公開しない構成を示すアーキテクチャ図。](../.gitbook/assets/en-eks-05-eks-security-6.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-6.html)

![オンプレミスの管理者ワークステーションから、Direct Connect または Site-to-Site VPN を通って Transit Gateway に入り、そこから EKS VPC にルーティングして、EKS クラスターのプライベート API エンドポイントに到達する様子を示すアーキテクチャ図。](../.gitbook/assets/en-eks-05-eks-security-7.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-7.html)

VPN、Direct Connect/TGW、承認済みの管理ホストはいずれも利用可能な経路ですが、ルート、DNS、セキュリティグループ、認可が設定されている必要があります。Client VPN の作成コマンドを1つ実行しただけでは、サブネットの関連付け、認可ルール、ルート、証明書、接続ログは設定されません。AWS CLI イメージを実行する Deployment を作成しても、SSM 管理対象の踏み台ホストが作成されたり、kubectl/SSM Agent がインストールされたりするわけではありません。

SSM のリモートホストへのポートフォワーディングを使う場合は、SSM Agent 3.1.1374.0 以降を備えた管理対象ホスト、Session Manager の IAM／ネットワークアクセス、ローカルの Session Manager プラグイン、プライベート EKS エンドポイントへの DNS／ルーティングを準備します。プライベートエンドポイントアクセスが有効で、ホストが実際にプライベート経路を名前解決して到達できることを確認してください。最初のターミナルでは、ポートフォワーディングセッションを実行したままにします。

```bash
set -euo pipefail
: "${AWS_REGION:?Set the cluster/managed-instance Region for this example}"
: "${MANAGED_INSTANCE_ID:?Set the prepared SSM-managed instance with a private route to EKS}"
: "${ENDPOINT_REVIEW_DIR:?Use the endpoint inspection directory}"
aws ssm start-session --region "$AWS_REGION" --target "$MANAGED_INSTANCE_ID" \
  --document-name AWS-StartPortForwardingSessionToRemoteHost \
  --parameters "file://$ENDPOINT_REVIEW_DIR/ssm-remote-host.json"
```

2つ目のターミナルでは、同じクラスターの kubeconfig を使い、CA と意図した IAM exec 認証を保持します。実際の TLS サーバー名を維持したまま、ローカル接続します。ホスト名の不一致を隠すために証明書検証を無効にしないでください。

```bash
set -euo pipefail
: "${ENDPOINT_REVIEW_DIR:?Set the same review directory in this second terminal}"
: "${CLUSTER_KUBECONFIG:?Set the kubeconfig for this same EKS cluster and intended IAM identity}"
EKS_ENDPOINT_HOST=$(cat "$ENDPOINT_REVIEW_DIR/endpoint-host.txt")
kubectl --kubeconfig "$CLUSTER_KUBECONFIG" \
  --server https://127.0.0.1:6443 --tls-server-name "$EKS_ENDPOINT_HOST" \
  --request-timeout=10s -n security-demo get pods
```

リモートホスト用ドキュメントは、指定された EKS ホストに転送します。以前の AWS-StartPortForwardingSession ドキュメントは、管理対象インスタンス自体のポートに転送します。そのインスタンスのポート443を転送しても、そのインスタンスが EKS API サーバーになるわけではありません。トンネルやヘルスチェックが成功しただけでは、認可やプライベート経路の検証にはなりません。パブリックアクセスを無効にする前に、意図した API 操作、DNS／プライベートアドレス、実際のルートを確認してください。

### レビュー済みのエンドポイント変更を適用する

プライベートアクセスを有効にし、意図したプライベートクライアント経路を検証した後、ENDPOINT_CHANGE=private を選ぶ前に、新たに設定を確認して記録してください。次の処理は、別のクラスター／アカウント、変更済みのエンドポイント設定、またはプライベートアクセスが有効になる前のプライベートのみへの移行を拒否します。読み取り／確認処理はアトミックなトランザクションではないため、変更は所有者と調整してください。

```bash
set -euo pipefail
: "${CLUSTER_NAME:?Use the inspected cluster}"
: "${AWS_REGION:?Use its Region}"
: "${ENDPOINT_REVIEW_DIR:?Use the review directory}"
: "${ENDPOINT_CHANGE:?Choose public-restricted or private after validating the intended route}"
case "$ENDPOINT_CHANGE" in
  public-restricted|private) ;;
  *) echo "Unexpected endpoint change"; exit 1 ;;
esac
test -f "$ENDPOINT_REVIEW_DIR/endpoint-$ENDPOINT_CHANGE.json"
aws eks describe-cluster --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --query cluster --output json > "$ENDPOINT_REVIEW_DIR/cluster-current.json"
python3 - "$ENDPOINT_REVIEW_DIR" "$CLUSTER_NAME" "$ENDPOINT_CHANGE" <<'PY'
import json, pathlib, sys
root = pathlib.Path(sys.argv[1])
before = json.loads((root / "cluster-before.json").read_text())
current = json.loads((root / "cluster-current.json").read_text())
keys = ["endpointPublicAccess", "endpointPrivateAccess", "publicAccessCidrs"]
if current["name"] != sys.argv[2] or current["arn"] != before["arn"] or current["status"] != "ACTIVE":
    raise SystemExit("Cluster identity/state differs from the reviewed target")
if any(current["resourcesVpcConfig"].get(k) != before["resourcesVpcConfig"].get(k) for k in keys):
    raise SystemExit("Endpoint configuration changed; inspect and review again")
if sys.argv[3] == "private" and current["resourcesVpcConfig"].get("endpointPrivateAccess") is not True:
    raise SystemExit("Enable and verify private access before disabling public access")
PY
aws eks update-cluster-config --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --resources-vpc-config "file://$ENDPOINT_REVIEW_DIR/endpoint-$ENDPOINT_CHANGE.json" \
  --output json > "$ENDPOINT_REVIEW_DIR/update-response.json"
EKS_UPDATE_ID=$(python3 - "$ENDPOINT_REVIEW_DIR/update-response.json" <<'PY'
import json, sys
with open(sys.argv[1]) as stream:
    print(json.load(stream)["update"]["id"])
PY
)
UPDATE_DONE=false
for ((attempt=0; attempt<60; attempt++)); do
  STATE=$(aws eks describe-update --name "$CLUSTER_NAME" --region "$AWS_REGION" \
    --update-id "$EKS_UPDATE_ID" --query update.status --output text)
  case "$STATE" in
    Successful) UPDATE_DONE=true; break ;;
    InProgress) sleep 10 ;;
    *) echo "Update $EKS_UPDATE_ID status: $STATE; inspect before further changes"; exit 1 ;;
  esac
done
test "$UPDATE_DONE" = true || { echo "Update still pending; inspect $EKS_UPDATE_ID"; exit 1; }
aws eks describe-cluster --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --query cluster.resourcesVpcConfig --output json
```

クラスターが ACTIVE であることだけではなく、返された更新 ID と Successful の状態で更新を確認してください。タイムアウトした場合は既存の操作を確認してください。別の変更を無条件に再送してはいけません。その後、実際の API 経路を再確認してください。以前のエンドポイント項目と AWS 管理者による復旧アクセスを利用できる状態に保ってください。このレビューでは、実際のエンドポイント変更は行っていません。

### プライベート AWS サービス依存関係

| 経路 | 関連するエンドポイント／依存関係 |
|---|---|
| Kubernetes API | クラスターのプライベートエンドポイントアクセスと、そのルート／DNS／セキュリティグループ |
| AWS EKS 管理 API | プライベート管理アクセスが必要な場合の eks インターフェイスエンドポイント |
| Pod Identity エージェント | ノードがパブリック egress を使用できない場合の eks-auth インターフェイスエンドポイント |
| OIDC ディスカバリー／JWKS ツール | oidc-eks インターフェイスエンドポイント。公開鍵データは匿名アクセスで、デフォルトのエンドポイントポリシーのみ |
| IRSA 認証情報交換 | OIDC キー取得とは別のリージョナル STS エンドポイント |
| ECR イメージ取得 | ecr.api/ecr.dkr インターフェイスと、動作する S3 レイヤーダウンロード経路 |
| その他のコントローラー／アプリ | 実際に依存する EC2、Logs、Secrets Manager、SSM、その他のサービスのみ |

EKS インターフェイスエンドポイントは Kubernetes API エンドポイントではありません。S3 ゲートウェイエンドポイントはルートテーブルを使用し、インターフェイスエンドポイントはサブネット／セキュリティグループ／プライベート DNS を使用します。エンドポイントタイプを省略したまま、1つのループですべてのサービスを作成しないでください。OIDC PrivateLink によって STS トークン検証が変わったり、IRSA ロールが認可されたりすることはありません。作成に関する各章を参照して、所有するネットワーク／ID／コンピューティング設定全体を準備してください。ここに掲載したエンドポイントの抜粋は、本番環境向けのクラスター構築手順ではありません。

### お客様がルーティングするコントロールプレーン egress（2026年6月）

2026年6月18日に発表された CUSTOMER_ROUTED は、サポート対象の EKS コントロールプレーン egress モードです。専用の egress ENI を新設するのではなく、サブネット内にある既存のクロスアカウントクラスター用ネットワークインターフェイスを使用します。アドミッション Webhook、OIDC ディスカバリー、集約 API サーバーなど、お客様向けの API サーバー呼び出しに適用されます。

**この切り替えは一方向です。CUSTOMER_ROUTED を有効にすると、クラスターを AWS_MANAGED に戻すことはできません。** 保存済みの設定や Kubernetes バージョンのロールバックで、このモードを元に戻せるかのように説明してはいけません。新しい経路で障害が発生した場合は、ルーティング／接続性を修正してください。

```bash
set -euo pipefail
: "${CLUSTER_NAME:?Set the existing cluster}"
: "${AWS_REGION:?Set its Region}"
aws eks describe-cluster --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --query 'cluster.{Status:status,Vpc:resourcesVpcConfig,IPFamily:kubernetesNetworkConfig.ipFamily}' --output json
```

切り替える前に、Webhook／OIDC／集約 API の宛先とポートを棚卸しします。クラスター ENI サブネットからのルート、アウトバウンドのセキュリティグループルール、NACL の戻りトラフィック、DNS を検証してください。VPC DHCP オプションには AmazonProvidedDNS が含まれている必要があります。Route53 プライベートゾーン／Resolver 転送と外部 DNS 名前解決が、実際の宛先に対して機能しなければなりません。宛先に応じて、egress 経路には NAT、ファイアウォール、集中型ルーティングを使用できます。IPv6 クラスターには、ドキュメントで指定された IPv4 と IPv6 の経路が必要です。IPv4 のみの依存先には、引き続き動作する IPv4 経路が必要です。

確認を完了した後、以下が実際の API オプションです。この監査では構文をオフラインで確認しましたが、AWS クラスターに対しては実行していません。

```bash
set -euo pipefail
: "${CLUSTER_NAME:?Set the reviewed cluster}"
: "${AWS_REGION:?Set its Region}"
# One-way change: complete subnet route/SG/NACL/DNS and dependency checks first.
aws eks update-cluster-config --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --resources-vpc-config controlPlaneEgressMode=CUSTOMER_ROUTED --output json
```

返された更新 ID を記録し、Successful が報告されるまで DescribeUpdate を確認します。ACTIVE だけでは不十分です。その後、実際に設定された Webhook、ユーザー OIDC、集約 API の各経路をテストしてください。ローカル CLI パーサーのテストで VPC 接続性が証明されるとは主張しないでください。

| トラフィック | この設定の影響 |
|---|---|
| お客様向け API サーバー egress | 設定済みのお客様 VPC 経路を使用 |
| 10250 の Kubelet API | クラスター ENI／ノード経路を使用。外部 egress デバイスは経由しません |
| etcd、CloudWatch Logs、EKS 内部トラフィック | EKS 管理の経路を引き続き使用 |
| マネージド ArgoCD/ACK/KRO などの EKS Capabilities コントローラー | 別個のマネージドインフラストラクチャで動作し、この機能では経路変更されません |
| STS/EKS Auth/S3 へのアプリケーション呼び出し | ワークロード／ノードのネットワークに従い、この API サーバーモードでは制御されません |

この機能は EKS の各リージョンで追加機能料金なしで利用できますが、NAT／ファイアウォール／PrivateLink／ログ記録リソースにはそれぞれ料金がかかります。ネットワークフローの証拠が必要な場合は Flow Logs を設定してください。Flow Logs によって暗号化されたペイロードが自動的に公開されたり、アプリケーション認可が証明されたりするわけではありません。

#### リクエストを対象にした SCP の例

eks:controlPlaneEgressMode キーは、CreateCluster/UpdateClusterConfig リクエストで指定されたモードを評価します。存在条件のない StringNotEquals による Deny は、キーが省略された場合も一致します。次の例では、新規クラスターではモードを必須とし、更新時に明示的に異なるモードが指定された場合は拒否します。一方で、モードを省略した無関係な更新リクエストは許可します。

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "RequireCustomerRoutedForNewClusters",
      "Effect": "Deny",
      "Action": "eks:CreateCluster",
      "Resource": "*",
      "Condition": {
        "StringNotEquals": {
          "eks:controlPlaneEgressMode": "CUSTOMER_ROUTED"
        }
      }
    },
    {
      "Sid": "RejectExplicitOtherEgressMode",
      "Effect": "Deny",
      "Action": "eks:UpdateClusterConfig",
      "Resource": "*",
      "Condition": {
        "Null": {
          "eks:controlPlaneEgressMode": "false"
        },
        "StringNotEquals": {
          "eks:controlPlaneEgressMode": "CUSTOMER_ROUTED"
        }
      }
    }
  ]
}
```

これは意図的なリクエストガードであり、既存クラスターを自動的に移行するものではありません。この例では、AWS_MANAGED の既存クラスターに対する無関係な更新も引き続き可能です。別のロールアウトポリシーを必要とする組織は、そのポリシーを別途モデル化する必要があります。SCP は IAM 権限を付与せず、ルーティング／DNS も設定しません。適用前に、ポリシーの継承を確認し、組織の担当者と代表的な許可／拒否リクエストをテストしてください。

## ネットワークセキュリティ

セキュリティグループ、ルーティング、NetworkPolicy、アプリケーション認証を、それぞれのレイヤーで使用します。図は従来型のネットワーク構成を示しています。パブリック踏み台ホストとプライベート AWS エンドポイントは任意のコンポーネントであり、実際に設定する必要があります。すべての EKS クラスターに本質的に備わっているものではありません。

![インターネットトラフィックがパブリックサブネットの ALB と踏み台ホストを経由して、プライベートサブネットのワーカーノードに到達する EKS ネットワークセキュリティアーキテクチャ。各コンポーネントは独自のセキュリティグループで保護され、EKS コントロールプレーンがノードを管理し、ネットワークポリシーが Pod 間のトラフィックを制御し、ワーカーノードは VPC エンドポイントを通じてプライベートに ECR、S3、STS にアクセスする。](../.gitbook/assets/en-eks-05-eks-security-8.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-8.html)

### セキュリティグループと必要な経路

API／ノード経路では、ノードから API への TCP443 と、コントロールプレーンから kubelet への TCP10250 に必要な通信を許可します。DNS、Webhook、ワークロードでは、実際の宛先に応じて追加ポートが必要になる場合があります。「ノード間通信」として TCP1025–65535 を開放する一般的な要件はありません。セキュリティグループはステートフルです。NACL とその戻り経路ルールは別に扱います。

実際の ENI／ノードに関連付けられたセキュリティグループを確認してください。カスタムの起動テンプレートで指定したセキュリティグループが、EKS のデフォルトルールすべてを自動的に引き継ぐわけではありません。Pod 用セキュリティグループと、Auto Mode NodeClass の Pod セキュリティグループセレクターは、それぞれ異なる仕組みであり、サポート内容と動作も異なります。セキュリティグループは抽象的なインスタンス専用レイヤーに限定されません。選択したコンピューティング／CNI と実際の送信元インターフェイスを確認してください。

### NetworkPolicy のセマンティクス

NetworkPolicy の適用には、対応する強制実装が設定されている必要があります。YAML を作成するだけではパケットはフィルタリングされません。既存ネットワークの担当者がサポートする EKS VPC CNI のポリシー機能か、意図的に選定した互換性のあるネットワークスタックを使用してください。既存クラスターに、タグが固定されていない Calico マニフェストや、無関係な Cilium 設定をインストールしないでください。Auto Mode はネットワーク自体を管理します。任意の CNI を置き換えるための対象ではありません。

ポリシーは加算的に適用されます。分離された接続を許可するには、送信元の egress と宛先の ingress の両方が許可されていなければなりません。ルールの順序は deny/allow の優先順位として機能しません。podSelector だけを指定すると、ポリシーの namespace 内にあるピアが選択されます。同じピア内の namespaceSelector と podSelector は AND 条件です。別々のピア項目は OR 条件として扱われます。

### 分離されたポリシーの演習

この例では、新規のデモ用 namespace、強制機能のある CNI を使用した Linux EC2 ネットワーク、kube-system 内で k8s-app=kube-dns のラベルが付いた従来型 CoreDNS Deployment を使用します。app=frontend/api/database のラベルが付き、API が8080で待ち受け、デモ用メトリクスを9090で公開し、データベースが5432で待ち受けるように、Pod が準備されていることを前提とします。これらのポリシーは、それらのアプリケーションをデプロイしません。

デフォルト拒否では、両方向を拒否します。DNS と、意図した各送信元／宛先フローは明示的に指定します。すべての依存関係を棚卸しせずに、既存の本番 namespace にこれらの前提を適用しないでください。

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: security-network-demo
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.36
---
apiVersion: v1
kind: Namespace
metadata:
  name: security-monitoring-demo
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny
  namespace: security-network-demo
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  - Egress
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-dns
  namespace: security-network-demo
spec:
  podSelector: {}
  policyTypes:
  - Egress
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
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: frontend-to-api
  namespace: security-network-demo
spec:
  podSelector:
    matchLabels:
      app: frontend
  policyTypes:
  - Egress
  egress:
  - to:
    - podSelector:
        matchLabels:
          app: api
    ports:
    - protocol: TCP
      port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-ingress
  namespace: security-network-demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
  - Ingress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: frontend
    ports:
    - protocol: TCP
      port: 8080
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-to-database
  namespace: security-network-demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
  - Egress
  egress:
  - to:
    - podSelector:
        matchLabels:
          app: database
    ports:
    - protocol: TCP
      port: 5432
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: database-ingress
  namespace: security-network-demo
spec:
  podSelector:
    matchLabels:
      app: database
  policyTypes:
  - Ingress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: api
    ports:
    - protocol: TCP
      port: 5432
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: monitor-api
  namespace: security-network-demo
spec:
  podSelector:
    matchLabels:
      app: api
  policyTypes:
  - Ingress
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: security-monitoring-demo
      podSelector:
        matchLabels:
          app: prometheus
    ports:
    - protocol: TCP
      port: 9090
```

モニタリング用 Pod にも egress 許可が必要です。この別のデモ用ポリシーは、API のメトリクスと従来型 DNS 経路を許可します。本番の Prometheus 用ネットワークポリシー全体を網羅するものではありません。

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: prometheus-to-demo-api
  namespace: security-monitoring-demo
spec:
  podSelector:
    matchLabels:
      app: prometheus
  policyTypes:
  - Egress
  egress:
  - to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: security-network-demo
      podSelector:
        matchLabels:
          app: api
    ports:
    - protocol: TCP
      port: 9090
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
```

純粋な Auto Mode では、従来型 Deployment の代わりにノードローカルの CoreDNS を使用します。また、NodeLocal DNS／カスタムリゾルバー経路も異なる場合があります。DNS ルールを調整する前に、実際のリゾルバー経路を確認してください。ラベルはセレクターであり、暗号学的に検証されたワークロード ID ではありません。ワークロードの作成／再ラベル付けができる主体を制御し、必要に応じてアプリケーション認可を使用してください。

### 外部宛先と検証の限界

以下のドキュメント専用アドレスは、接続性の演習を行う前に、承認済みの実際の宛先に置き換えてください。これは1つの IP／ポートに対する許可の例であり、AWS サービス／FQDN の許可リストではありません。

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: approved-https-example
  namespace: security-network-demo
spec:
  podSelector:
    matchLabels:
      app: external-client
  policyTypes:
  - Egress
  egress:
  - to:
    - ipBlock:
        cidr: 203.0.113.10/32
    ports:
    - protocol: TCP
      port: 443
```

443 で 0.0.0.0/0 を許可すると、広範なパブリック宛先への通信が可能になります。プライベート／リンクローカル範囲を除外しても、信頼されたサービスを特定することにはなりません。ネイティブの NetworkPolicy はドメイン名を解決して永続的な許可リストにしたり、IAM 認可を提供したりしません。ノード／hostNetwork の例外、NAT の順序、実装固有の動作もあるため、IMDS 分離の唯一の仕組みとして使うことはできません。

実際の CNI で、新規接続に対する許可テストと拒否テストを行ってください。ポリシー変更の反映には時間がかかる場合があり、既存接続の扱いは実装によって異なります。ソースの例は合成したセレクター／ポートのケースで確認しました。このレビューでは、パケットフィルタリング、DNS 名前解決、実トラフィックのいずれも実行していません。

## Pod のセキュリティ

Pod Security Standards はプロファイルを定義し、Pod Security Admission（PSA）は選択された namespace ポリシーを強制します。PSA は Kubernetes 1.25 以降、安定版です。PodSecurityPolicy は1.21で非推奨となり、**1.25で削除されました**。現在の EKS クラスターにデプロイする API ではありません。名前に PSP が含まれる Gatekeeper 制約は、削除済み API とは別のカスタムリソースです。

![namespace ラベル（enforce、audit、warn）で選択する Privileged、Baseline、Restricted の Pod Security Standards、Pod の securityContext 設定、アドミッション Webhook 経由で強制される OPA Gatekeeper または Kyverno ポリシーが、特権 Pod、アプリケーション Pod、システム Pod にどのように適用されるかを示す図。](../.gitbook/assets/en-eks-05-eks-security-9.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-9.html)

### バージョン付きプロファイルと強制

| プロファイル | 意味 |
|---|---|
| Privileged | この PSS プロファイルによる制限はありません。ただし、他の認可／アドミッション制御は引き続き適用されます |
| Baseline | 権限を拡大することが知られている設定に対する基本的な制限 |
| Restricted | サポート対象の非 root／機能／seccomp 要件など、より厳しい制限を追加 |

namespace の enforce は、違反する Pod リクエストを拒否します。Audit と warn は違反を記録／報告しますが、コントローラーの apply が成功したことは、Pod が実行可能である証明にはなりません。Deployment/Job テンプレートに対しては audit/warn が問題を報告する場合がありますが、強制は生成される Pod に適用されます。kubectl apply の成功だけでなく、ロールアウト／イベントも確認してください。namespace ポリシーを変更しても、既存の Pod が遡って退去させられることはありません。

### 完全な Linux セキュリティコンテキストの例

以下は、実際のイメージを使用し、書き込み可能なアプリケーションランタイムパスを設けない、小規模な Linux ID／セキュリティコンテキストのデモです。nginx アプリケーションのデプロイではありません。実際のクラスターに適した PSS バージョンを使用してください。この例は、確認済みの EKS 1.36 ポリシーに固定されています。

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: security-demo
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.36
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: v1.36
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: v1.36
---
apiVersion: v1
kind: Pod
metadata:
  name: security-context-demo
  namespace: security-demo
spec:
  automountServiceAccountToken: false
  nodeSelector:
    kubernetes.io/os: linux
  securityContext:
    runAsNonRoot: true
    runAsUser: 1000
    runAsGroup: 1000
    seccompProfile:
      type: RuntimeDefault
  containers:
  - name: app
    image: busybox:1.38.0
    command:
    - sh
    - -c
    args:
    - id && sleep 3600
    securityContext:
      allowPrivilegeEscalation: false
      readOnlyRootFilesystem: true
      capabilities:
        drop:
        - ALL
    resources:
      requests:
        cpu: 10m
        memory: 16Mi
      limits:
        cpu: 100m
        memory: 64Mi
```

Pod レベルの runAsUser/runAsGroup/runAsNonRoot/seccomp 設定は、コンテナレベルの allowPrivilegeEscalation や capabilities とは別のものです。fsGroup は Pod レベルのボリューム所有権設定であり、ドライバー／ファイルシステム固有の動作をします。コンテナ機能ではありません。readOnlyRootFilesystem は、アプリケーションとの互換性を考慮して追加する強化策であり、PSS Restricted の普遍的な要件ではありません。また、マウントされたすべての PVC が読み取り専用になるわけではありません。

実際のアプリケーションでは、イメージの UID/GID、書き込み可能な tmp/cache/socket ボリューム、プローブ用ポートを準備してください。root を前提とする nginx イメージが、任意の UID と読み取り専用ルートファイルシステムで、それらのパスなしに起動すると想定してはいけません。標準的な制御はリスクを低減しますが、あらゆるカーネル／ランタイム脱出が不可能であることの証明ではありません。

### アドミッションポリシーの例

互換性のある、管理責任が明確なポリシーエンジンをインストールし、実際の CRD を使用してください。Kyverno 1.19.1 は policies.kyverno.io/v1 ValidatingPolicy API を提供します。ClusterPolicy の旧形式は、このリリースでは非推奨です。以下の限定的な例は security-demo のみに適用され、通常のコンテナ、init コンテナ、ephemeral コンテナを確認します。privileged が省略された場合のデフォルトは false であり、許可されます。privileged:true は拒否されます。

```yaml
apiVersion: policies.kyverno.io/v1
kind: ValidatingPolicy
metadata:
  name: demo-disallow-privileged
spec:
  validationActions:
  - Deny
  failurePolicy: Fail
  matchConstraints:
    resourceRules:
    - apiGroups:
      - ''
      apiVersions:
      - v1
      resources:
      - pods
      - pods/ephemeralcontainers
      operations:
      - CREATE
      - UPDATE
      scope: Namespaced
  matchConditions:
  - name: demo-namespace
    expression: has(object.metadata.namespace) && object.metadata.namespace == 'security-demo'
  validations:
  - expression: object.spec.containers.all(c, !has(c.securityContext) || !has(c.securityContext.privileged)
      || c.securityContext.privileged == false) && (!has(object.spec.initContainers)
      || object.spec.initContainers.all(c, !has(c.securityContext) || !has(c.securityContext.privileged)
      || c.securityContext.privileged == false)) && (!has(object.spec.ephemeralContainers)
      || object.spec.ephemeralContainers.all(c, !has(c.securityContext) || !has(c.securityContext.privileged)
      || c.securityContext.privileged == false))
    message: Privileged containers, including init and ephemeral containers, are not
      allowed in security-demo.
```

このルール1つで、PSS プロファイルやイメージ署名の検証全体を代替することはできません。プラットフォームの CSI／モニタリングエージェントと、意図的な例外は、別途レビューされた管理体制のもとで運用してください。デモ用のポリシーを kube-system 全体に適用しないでください。Gatekeeper で代替する場合も、一致する ConstraintTemplate、制約スキーマ、テスト済みの動作が必要です。推測した制約の種類だけでは不十分です。

CEL ポリシーは、リリース済み CRD と実際の Kyverno CLI を使用して、省略／false、通常／init／ephemeral コンテナでの true、別 namespace のケースについて確認しました。ライブのアドミッション Webhook、Pod のデプロイ、ポリシーの強制はいずれも実行していません。本番で強制する前に、既存リソースとコントローラーのロールアウトを確認してください。

## Bottlerocket と読み取り専用 OS

Bottlerocket は、ホストソフトウェアの規模が小さく、API で設定を管理し、イメージベースで更新する Linux コンテナホストです。ルートファイルシステムが読み取り専用であっても、すべてのストレージが不変になるわけでも、カーネル／ランタイムの脆弱性がなくなるわけでもありません。

### API ベースの設定

通常、ホストはインストール済みの SSH サーバーやパッケージマネージャーではなく、API を通じて管理します。control/admin ホストコンテナは、それぞれアクセス権と権限が異なります。SSM/SSH のアクセス経路、ノード IAM、ローカル API ソケットへのアクセスを保護してください。このソケットにアクセスすると、ホスト設定を変更できる場合があります。control コンテナを有効にしただけでは、SSM 登録、権限、ネットワーク接続は設定されません。

```bash
# Run inside an authorized Bottlerocket control container.
apiclient get settings.host-containers.admin
apiclient get settings.updates
apiclient get settings.motd
```

意図的に承認された設定変更には、`apiclient set motd="EKS Bottlerocket node"` を使用できます。`set` コマンドは**自動的にコミットして適用する**ため、影響を受けるサービスが再起動する可能性があります。`apiclient commit` という単独コマンドはありません。低レベルのステージング済みトランザクションでは、API のトランザクション commit-and-apply 操作を使用します。

ユーザーデータは Bash ではなく TOML です。これは、実際のクラスター向けに生成されたブートストラップ設定にマージする設定の断片です。クラスターエンドポイント、CA、すべてのブートストラップ要件を含むものではありません。

```toml
[settings]
motd = "EKS Bottlerocket node"

[settings.host-containers.admin]
enabled = false
```

### SELinux とファイルシステムの完全性

SELinux は強制モードで動作し、プロセスやファイルのラベルに従ってアクセスを制限します。意図されたホストサービスにも特権アクセスが必要であり、十分に高い権限を持つユーザーは一部のラベルを変更できます。これらの制御はリスクを低減しますが、あらゆるコンテナ脱出を防ぐ証明ではありません。

EKS Kubernetes 1.37 では、SELinux ボリュームマウントが安定版となり、サポート対象の設定でデフォルト有効になっています。この動作は、Pod が `seLinuxOptions` を設定し、CSI ドライバーが `seLinuxMount: true` を宣言した場合に適用されます。マウントが保持できる SELinux ラベルは1つだけです。同じノード上の別の Pod が、そのボリュームを異なる SELinux ラベル、`seLinuxChangePolicy`、または特権レベルで使用していると、Pod が `ContainerCreating` のままになる場合があります。SELinux が有効でないノードには影響しません。アップグレード前に `seLinuxMount: true` のドライバーを特定し、ボリュームを共有する Pod の `seLinuxOptions.level` と `seLinuxChangePolicy` を一致させてください（`Recursive` は従来の再ラベル動作を維持します）。[EKS 標準サポートのリリースノート](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions-standard.html)の Kubernetes 1.37 の節を参照してください。

ルートファイルシステムでは dm-verity を使用します。読み取られる際に、保護されたブロックをハッシュツリーと照合して検証します。これは、起動時にすべてのファイルがスキャンされるという意味ではありません。ログ、コンテナイメージ、アプリケーションボリューム、設定には変更可能なストレージが含まれます。`/etc` の一部は一時的なものであり、サポート対象の方法で設定する必要があります。

![dm-verity が読み取り専用ルートファイルシステムを検証する図。各ブロックの読み取り時にハッシュが計算され、その値を Merkle Tree に保存された値と比較し、一致すればアクセスを許可し、不一致なら拒否する。](../.gitbook/assets/en-eks-05-eks-security-11.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-11.html)

### 更新: インプレース更新またはノード置き換え

Bottlerocket は**インプレースのイメージ更新をサポートしています**。`apiclient update check` は適用可能な更新を検出します。`apiclient update apply` は代替パーティションに書き込み、次回起動時にそれを選択します。明示的に更新と組み合わせない限り、再起動は別の中断を伴うステップです。apiclient/SSM の生の更新コマンドは、Kubernetes ワークロードをドレインしません。

Kubernetes では、Bottlerocket のドキュメントは、インプレース更新を調整する Brupop の使用を推奨しています。代わりに、EKS マネージドノードグループの更新でインスタンスを置き換えることもできます。フリートの調整を担当する主体を1つに定め、バージョン／バリアントの互換性、容量、PDB、ローカルデータ、ワークロードの健全性を確認し、続行前に小規模なロールアウトを検証します。A/B パーティションは復旧手段をサポートしますが、あらゆるアプリケーションやブートストラップの障害から自動的に復旧できることを保証するわけではありません。

`settings.updates.version-lock` が受け付けるのは `1.64.0` のような完全なバージョン、または `latest` です。`1.15.%` はサポート対象のワイルドカードロックではありません。ロックは更新対象の選択を制御しますが、自動更新のスケジュールや正常完了を制御するものではありません。検証済みのカスタムリポジトリを意図的に運用する場合を除き、バリアントの更新リポジトリ設定を維持してください。汎用の更新 URL に置き換えないでください。

### EKS マネージドノードグループの例

既存の管理対象クラスターについて、クラスター名／リージョン／バージョンと、所有者が決めるサイズを置き換えてから、次を `bottlerocket-nodegroup.yaml` として保存します。eksctl のマネージドノードグループ設定と、生成されるブートストラップ設定を使用します。リソースを作成する前に、Bottlerocket AMI バリアントがクラスターのバージョンとインスタンスアーキテクチャをサポートすること、プライベートサブネットの egress／エンドポイント、ノードロール、ワークロード／CNI 用の別個の ID を確認してください。前述の OS リリース番号は構文例であり、すべてのノードをそのリリースにアップグレードする指示ではありません。

```yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: secure-cluster
  region: us-west-2
  version: "1.36"
managedNodeGroups:
  - name: bottlerocket-ng
    amiFamily: Bottlerocket
    instanceType: m5.large
    privateNetworking: true
    minSize: 2
    desiredCapacity: 3
    maxSize: 5
    volumeSize: 100
    volumeType: gp3
    volumeEncrypted: true
    updateConfig:
      maxUnavailable: 1
    bottlerocket:
      enableAdminContainer: false
      settings:
        motd: "EKS Bottlerocket node"
        host-containers:
          control:
            enabled: true
```

レビュー済みのデプロイでは、作成コマンドは `eksctl create nodegroup --config-file bottlerocket-nodegroup.yaml` です。ノード境界の例を完成させるためだけに、アプリケーションの Secrets Manager 権限や CSI コントローラーのボリューム管理権限を、すべてのノードに付与しないでください。それらのワークロードには、サポート対象の独自 ID を付与します。有効化された機能に応じて、ノードに必要な EKS Auth／レジストリ／SSM 権限を確認してください。

フリートを変更する前に、マネージドノードグループと、ノードが実際に報告する OS を確認してください。kubectl のコンテキストが、同じ所有クラスターを参照していることを確かめます。

```bash
set -euo pipefail
: "${CLUSTER_NAME:?Set the owned cluster name}"
: "${NODEGROUP_NAME:?Set the owned managed node group name}"
: "${AWS_REGION:?Set the cluster Region}"
aws eks describe-nodegroup --region "$AWS_REGION" \
  --cluster-name "$CLUSTER_NAME" --nodegroup-name "$NODEGROUP_NAME" \
  --query 'nodegroup.{Name:nodegroupName,Status:status,AMIType:amiType,Release:releaseVersion,Kubernetes:version,Role:nodeRole,Update:updateConfig,Health:health.issues}'
kubectl get nodes -l "eks.amazonaws.com/nodegroup=$NODEGROUP_NAME" \
  -o custom-columns='NAME:.metadata.name,OS:.status.nodeInfo.osImage,KUBELET:.status.nodeInfo.kubeletVersion'
```

AMI リリース情報だけでは、その後の API 設定変更やインプレース OS 更新を完全に監査できません。意図した設定、更新結果、稼働中ノードの一覧を保持してください。ノード置き換えには明示的な健全性／ロールバック計画が必要です。確認を行わずに、`emptyDir` の削除を伴うドレインとノードグループの削除を連続して実行しないでください。

ここでの検証では、TOML 構文、リリース済み eksctl 設定スキーマ、シェル構文を確認しました。Bottlerocket ノード、更新、SSM セッション、ノードグループはいずれも作成も実行もしていません。

主な参考資料: [Bottlerocket API client](https://github.com/bottlerocket-os/bottlerocket-core-kit/tree/v15.0.0/sources/api/apiclient)、[インプレース更新](https://bottlerocket.dev/en/os/1.64.x/update/methods/in-place/)、[ノード置き換え](https://bottlerocket.dev/en/os/1.64.x/update/methods/node-replacement/)、[バージョンロック](https://bottlerocket.dev/en/os/1.64.x/update/locking-to-a-specific-release/)、[dm-verity](https://docs.kernel.org/admin-guide/device-mapper/verity.html)。

## IAM 権限境界

権限境界は、ID ベースのポリシーが IAM ユーザーまたはロールに付与できる権限を制限します。それ自体が権限を付与することはありません。ID ポリシー経路で許可されるアクションは、ID ポリシーと境界の積集合となり、適用されるセッション／Organizations ポリシーと明示的な拒否の対象にもなります。

![ID ベースのポリシーと権限境界の積集合で実効権限が決まり、s3:*、ec2:*、rds:* を許可するポリシーと s3:*、ec2:Describe* のみを許可する境界を組み合わせると、s3:* と ec2:Describe* が実効権限として残る例を示す図。](../.gitbook/assets/en-eks-05-eks-security-12.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-12.html)

この図が示すのは ID ポリシー経路であり、すべての IAM 認可ケースではありません。同一アカウントのリソースポリシーがユーザー ARN またはロールセッション ARN に直接権限を付与する場合、暗黙的な拒否の扱いが異なることがあります。明示的な拒否は引き続き有効です。正確なプリンシパルとリソースポリシーを確認してください。あらゆるリソースベースの許可に対して、権限境界が無条件の上限となると思い込まないでください。境界のあるプリンシパルに対して、リソースポリシーで `NotPrincipal` と `Deny` を組み合わせることは避け、代わりにドキュメントに記載されたプリンシパル ARN の条件パターンを使用してください。

### 範囲を限定したワークロード境界

この例示用の境界は、1つのバケットの一覧表示と、そのオブジェクトの読み取りだけを許可します。バケットは所有するリソースに置き換え、別途 ID ポリシーと正しい IRSA/Pod Identity の信頼設定を用意してください。SSE-KMS オブジェクトについては、使用する KMS キーの権限とキーポリシーも確認してください。この S3 専用の境界は、意図的に KMS アクションを許可しません。

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ListOwnedBucket",
      "Effect": "Allow",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::amzn-s3-demo-app-bucket"
    },
    {
      "Sid": "ReadOwnedObjects",
      "Effect": "Allow",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::amzn-s3-demo-app-bucket/*"
    }
  ]
}
```

ロールに既存の IaC／管理プロセスを通じてレビュー済みの境界を適用し、許可／拒否の両方のユースケースを検証してください。Pod ロールに境界を設定することはできますが、それでも関連付け、信頼、セッションの各要件を満たす必要があります。権限を委任された管理者が、必須の境界を置き換えたり削除したり、そのポリシーバージョンを変更したりすることを防止してください。

この境界を EKS ノードロールに適用しないでください。ノードの要件は有効化された機能に依存し、EKS ノードの検出、レジストリからのイメージ取得、`eks-auth:AssumeRoleForPodIdentity`、SSM 操作などが含まれる場合があります。不完全な許可リストを手作業で作成すると、ノードや認証情報が機能しなくなることがあります。カナリアでノード境界をテストする前に、実際のノードポリシーと機能依存関係を棚卸ししてください。アプリケーションのシークレット権限と CSI/CNI コントローラー権限は、すべてのノードに追加するのではなく、サポート対象のワークロード ID に割り当ててください。

### 最小権限のパターン

**Kubernetes の namespace アクセス:** namespace に限定した EKS アクセスポリシーを持つアクセスエントリ、または RBAC Role/RoleBinding を使用します。[EKS クラスターアクセス認証](./05-eks-security-cluster-access.md#access-entries-and-namespace-authorization)を参照してください。`eks:AccessKubernetesApi` は、EKS コンソール経由で Kubernetes オブジェクトを表示するための権限です。kubectl の一般的な namespace RBAC 権限ではありません。`eks:namespaces` は `AssociateAccessPolicy`/`DisassociateAccessPolicy` リクエストの ArrayOfString 条件であり、`AccessKubernetesApi` の条件ではありません。IAM の `DescribeCluster`/`ListClusters` だけでは Kubernetes 操作は認可されません。複数の許可設定は加算的に適用されます。範囲を限定した関連付けを追加しても、既存のクラスター全体への許可が削除されるわけではありません。

**リポジトリを限定したイメージ取得:** イメージ読み取りアクションは、承認済みリポジトリ ARN に限定できます。`GetAuthorizationToken` には `Resource: "*"` が必要です。この認証権限だけでは、イメージへのアクセスは許可されません。

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "PullApprovedRepository",
      "Effect": "Allow",
      "Action": [
        "ecr:GetDownloadUrlForLayer",
        "ecr:BatchGetImage",
        "ecr:BatchCheckLayerAvailability"
      ],
      "Resource": "arn:aws:ecr:us-west-2:123456789012:repository/approved-*"
    },
    {
      "Sid": "RegistryAuthentication",
      "Effect": "Allow",
      "Action": "ecr:GetAuthorizationToken",
      "Resource": "*"
    }
  ]
}
```

**S3 バケット ABAC:** 現在の S3 汎用バケットは ListBucket/GetObject などの操作でバケットタグ条件をサポートしていますが、**最初にそのバケットで ABAC を有効にする必要があります**。デフォルトでは無効です。以下の IAM ポリシーは、オブジェクトタグではなく、バケットの Environment タグを使用します。

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ListMatchingEnvironment",
      "Effect": "Allow",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::amzn-s3-demo-app-bucket",
      "Condition": {
        "StringEquals": {
          "aws:ResourceTag/Environment": "${aws:PrincipalTag/Environment}"
        }
      }
    },
    {
      "Sid": "ReadMatchingEnvironment",
      "Effect": "Allow",
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::amzn-s3-demo-app-bucket/*",
      "Condition": {
        "StringEquals": {
          "aws:ResourceTag/Environment": "${aws:PrincipalTag/Environment}"
        }
      }
    }
  ]
}
```

別途管理されるプリンシパル／セッションには、一致する Environment タグが実際に設定されている必要があります。Kubernetes オブジェクトや Pod Identity 関連付けリソースにタグを付けても、その任意のプリンシパルタグが自動的に設定されるわけではありません。ABAC を有効にする前に既存のバケットポリシーを監査し、タグや ABAC ステータスを変更できる主体を制限してください。有効化後、バケットタグの変更には S3 の `TagResource`/`UntagResource` を使用します。`PutBucketTagging`/`DeleteBucketTagging` は使用できなくなります。`aws s3api get-bucket-abac --bucket YOUR_OWNED_BUCKET --region YOUR_REGION` でステータスを確認します。この例では ABAC を有効にしたり、バケットを変更したりしません。

### Organizations SCP によるガードレール

SCP はメンバーアカウント内の適用対象プリンシパルを制約しますが、権限を付与するものではなく、管理アカウントやサービスリンクロールには適用されません。SCP は Kubernetes RBAC やネットワーク制御の代わりではありません。限定的な OU／アカウントでテストし、広範囲に関連付ける前に、所有者が管理する復旧経路を確保してください。拒否のみの例は、Organizations の階層に必要な Allow ポリシーが引き続き存在することを前提としています。

たとえば、この削除ガードレールでは、明示的に指定した1つの運用者ロールを Deny の対象外にします。このアカウント／ロールは、レビュー済みの復旧用プリンシパルに置き換えてください。この例外自体は削除権限を付与しません。

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "RestrictClusterDeletion",
      "Effect": "Deny",
      "Action": "eks:DeleteCluster",
      "Resource": "*",
      "Condition": {
        "ArnNotEquals": {
          "aws:PrincipalArn": "arn:aws:iam::123456789012:role/EKSDeletionOperator"
        }
      }
    }
  ]
}
```

### EKS IAM の新しい条件キー7つ（2026年4月）

2026年4月20日の発表は有効です。現在のサービス認可リファレンスで各キーが公開されているアクションにのみ、それぞれの条件を使用してください。

| キー | 型 | サポートされるアクションの範囲 |
|---|---|---|
| `eks:endpointPublicAccess`、`eks:endpointPrivateAccess` | Bool | CreateCluster、UpdateClusterConfig |
| `eks:encryptionConfigProviderKeyArns` | ArrayOfARN | CreateCluster、AssociateEncryptionConfig |
| `eks:kubernetesVersion` | String | CreateCluster、UpdateClusterVersion |
| `eks:controlPlaneScalingTier` | String | CreateCluster、UpdateClusterConfig |
| `eks:deletionProtection` | Bool | CreateCluster、UpdateClusterConfig |
| `eks:zonalShiftEnabled` | Bool | CreateCluster、UpdateClusterConfig |

以下は、**リクエストに対するガードレールの例**であり、組織の完全なポリシーではありません。明示的なプライベートのみのエンドポイント設定と、作成時のカスタマーマネージドキーを必須とし、更新時にエンドポイントを明示的に弱める設定を拒否します。また、このレビューで例示する承認済みバージョン一覧を使用します。組織のポリシーとサポート期間の変更に合わせて、この一覧を維持してください。既存クラスターのアップグレードを指示するものではありません。

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "RequireExplicitPrivateOnlyCreation",
      "Effect": "Deny",
      "Action": "eks:CreateCluster",
      "Resource": "*",
      "Condition": {
        "BoolIfExists": {
          "eks:endpointPublicAccess": "true"
        }
      }
    },
    {
      "Sid": "RequireExplicitPrivateEndpointCreation",
      "Effect": "Deny",
      "Action": "eks:CreateCluster",
      "Resource": "*",
      "Condition": {
        "BoolIfExists": {
          "eks:endpointPrivateAccess": "false"
        }
      }
    },
    {
      "Sid": "DenyEnablingPublicEndpoint",
      "Effect": "Deny",
      "Action": "eks:UpdateClusterConfig",
      "Resource": "*",
      "Condition": {
        "Bool": {
          "eks:endpointPublicAccess": "true"
        }
      }
    },
    {
      "Sid": "DenyDisablingPrivateEndpoint",
      "Effect": "Deny",
      "Action": "eks:UpdateClusterConfig",
      "Resource": "*",
      "Condition": {
        "Bool": {
          "eks:endpointPrivateAccess": "false"
        }
      }
    },
    {
      "Sid": "RequireCustomerKeyAtCreation",
      "Effect": "Deny",
      "Action": "eks:CreateCluster",
      "Resource": "*",
      "Condition": {
        "Null": {
          "eks:encryptionConfigProviderKeyArns": "true"
        }
      }
    },
    {
      "Sid": "RequireReviewedVersion",
      "Effect": "Deny",
      "Action": [
        "eks:CreateCluster",
        "eks:UpdateClusterVersion"
      ],
      "Resource": "*",
      "Condition": {
        "StringNotEquals": {
          "eks:kubernetesVersion": [
            "1.34",
            "1.35",
            "1.36"
          ]
        }
      }
    }
  ]
}
```

作成用のステートメントでは、API のデフォルトが適用される場合でも、エンドポイント項目の省略を意図的に拒否します。更新用のステートメントでは IfExists を付けない Bool を使用するため、対象項目を省略する無関係な更新が、これらのステートメントによって拒否されることはありません。これらの条件が検査するのはリクエストであり、クラスターの現在の状態全体ではありません。既存クラスターも修復しません。

カスタマーキーの条件が検査するのは存在の有無だけです。承認済みキーの許可リストを作成する場合は、ArrayOfARN キーに適した集合／ARN 演算子と、値が欠落した場合の処理が必要です。この条件は UpdateClusterConfig では有効ではありません。カスタマーキーの必須化は所有権／制御の要件です。EKS 1.28 以降では、Kubernetes API データは AWS 所有キーによる KMS v2 の仕組みで既にすべて暗号化されています。CreateCluster ではクラスターリソース ARN によるスコープ指定がサポートされないため、そのステートメントではリクエスト条件とともに `Resource: "*"` を使用します。

JSON と、条件の真理値表を対象とした確認をローカルで実施しました。SCP の関連付け、IAM ロールの変更、AWS ポリシー認可シミュレーションはいずれも実行していません。ロールアウト前に、組織／リソースポリシー全体のコンテキストを検証してください。

主な参考資料: [IAM の境界](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_boundaries.html)、[SCP の効果](https://docs.aws.amazon.com/organizations/latest/userguide/orgs_manage_policies_scps.html)、[EKS 認可リファレンス](https://docs.aws.amazon.com/service-authorization/latest/reference/list_eks.html)、[EKS 条件キーの発表](https://aws.amazon.com/about-aws/whats-new/2026/04/amazon-eks-iam-condition-keys/)、[S3 ABAC の有効化](https://docs.aws.amazon.com/AmazonS3/latest/userguide/buckets-tagging-enable-abac.html)、[バケットタグ条件](https://docs.aws.amazon.com/AmazonS3/latest/userguide/buckets-tagging.html)。

## 暗号化とシークレット管理

### デフォルトの暗号化とカスタマーキーの所有権

Kubernetes 1.28 以降を実行する EKS クラスターでは、Secrets や ConfigMaps を含む**すべての Kubernetes API データ**が、AWS 所有キーによる KMS v2 のデフォルトのエンベロープ暗号化で暗号化されます。これは既存の etcd ディスク暗号化とは別です。カスタマーマネージド KMS キーに変更すると、キーの所有権／制御が変わりますが、それによって、現在の EKS クラスターが暗号化されていない平文状態から暗号化される状態に変わるわけではありません。カスタマーキーを選ぶ前に、許可設定、キーの可用性、ローテーション、削除保護を確認してください。この制御では、ノード上のアプリケーションデータ、EBS/EFS ボリューム、ネットワーク接続は暗号化されません。

Secret マニフェストでの Base64 エンコードは暗号化ではありません。API 認可、アドミッション権限、バックアップ、ノードアクセス、ワークロードアクセスは引き続き重要です。API 経由で Secret の読み取りを許可されたプリンシパルは、保存時の暗号化が行われていても、その内容を受け取ることができます。

<!-- Audit: parent diagram repair needed: KMS v2 AWS-owned default versus customer key; ESO sync versus ASCP file mount are distinct paths.
![Architecture diagram of EKS encryption options showing AWS KMS adding an extra encryption layer over default etcd encryption, and secrets management solutions such as AWS Secrets Manager, Parameter Store, HashiCorp Vault and Mozilla SOPS feeding Kubernetes Secrets through the External Secrets Operator, ASCP and Secrets Store CSI Driver before being consumed by pods via mounts, environment variables and init containers.](../.gitbook/assets/en-eks-05-eks-security-13.png)

[🔍 View interactive diagram](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-13.html)
-->

### シークレットの配信経路を1つ選ぶ

| 統合 | 結果と運用上の境界 |
|---|---|
| External Secrets Operator (ESO) | 設定されたバックエンドを読み取り、Kubernetes Secret を書き込みます。アプリケーションは通常の Secret ボリュームまたは環境変数参照を使用します |
| Secrets Store CSI Driver と ASCP | バックエンドの値をファイルとしてマウントします。Kubernetes Secret との同期は、別途有効にするドライバー機能です |
| SOPS | 保存／レビュー用のファイルを暗号化します。利用可能な Kubernetes Secret データを適用するには、管理されたデプロイプロセスで復号する必要があります |

ESO と CSI の同期によって、同じ対象 Secret を両方に管理させないでください。選択したプロバイダー／ドライバーの現在のノードサポートと ID 方式を確認してください。CSI ノードプラグインは、Fargate やすべてのハイブリッド構成で利用できるわけではありません。

### namespace を限定した IRSA ID を使う ESO

**新規に所有するインストール**では、この例は Chart／アプリケーションのバージョン 2.10.0 と `external-secrets.io/v1` API に固定されています。既存のインストールに対して2つ目のコントローラーを起動するのではなく、まず既存の Helm リリースと CRD の所有権を確認し、既存インストール向けの移行手順をレビューしてください。この Chart は Kubernetes 1.36 向けにローカルでレンダリングしました。EKS にはデプロイしていません。

```bash
helm repo add external-secrets https://charts.external-secrets.io
helm repo update external-secrets
helm install external-secrets external-secrets/external-secrets \
  --version 2.10.0 --namespace external-secrets --create-namespace \
  --set installCRDs=true --wait --timeout 5m
```

承認済みのシークレット入力プロセスを通じて、`username` と `password` のプロパティを持つ Secrets Manager の JSON シークレットを準備します。以降のすべての例で、その正確な ARN、アカウント、リージョン、ロールに置き換えてください。ロールの IRSA 信頼設定では、実際の IAM OIDC プロバイダーと、正確な namespace/service-account subject を使用する必要があります。デュアルスタック形式の発行者を含め、発行者の**ホスト名／パス全体**を置き換えてください。

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::123456789012:oidc-provider/oidc.eks.us-west-2.amazonaws.com/id/EXAMPLEOIDCID"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "oidc.eks.us-west-2.amazonaws.com/id/EXAMPLEOIDCID:aud": "sts.amazonaws.com",
          "oidc.eks.us-west-2.amazonaws.com/id/EXAMPLEOIDCID:sub": "system:serviceaccount:security-secrets-demo:eso-reader"
        }
      }
    }
  ]
}
```

以下で明示するリモートキーについては、読み取りポリシーをそのシークレットに限定できます。カスタマーマネージド KMS キーを使用する場合は、そのキーに対する適切な `kms:Decrypt` 権限を追加し、キーポリシーも満たしてください。以下の例には KMS の許可設定は含まれていません。

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "secretsmanager:GetSecretValue",
        "secretsmanager:DescribeSecret"
      ],
      "Resource": "arn:aws:secretsmanager:us-west-2:123456789012:secret:training/db-credentials-ABC123"
    }
  ]
}
```

ServiceAccount、SecretStore、ExternalSecret は同じ namespace にあります。ESO は参照先 ServiceAccount 用の短期トークンをリクエストします。そのアカウントのトークン自動マウントを無効にしても、TokenRequest 操作は妨げられません。コントローラーには、Chart に必要な Kubernetes RBAC と、Kubernetes API、リージョナル STS、Secrets Manager へのネットワークアクセスが必要です。

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: security-secrets-demo
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: v1.36
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: eso-reader
  namespace: security-secrets-demo
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::123456789012:role/EKSSecretReader
automountServiceAccountToken: false
---
apiVersion: external-secrets.io/v1
kind: SecretStore
metadata:
  name: aws-secretsmanager
  namespace: security-secrets-demo
spec:
  provider:
    aws:
      service: SecretsManager
      region: us-west-2
      auth:
        jwt:
          serviceAccountRef:
            name: eso-reader
---
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: db-credentials
  namespace: security-secrets-demo
spec:
  refreshPolicy: Periodic
  refreshInterval: 1h
  secretStoreRef:
    name: aws-secretsmanager
    kind: SecretStore
  target:
    name: eso-db-credentials
    creationPolicy: Owner
    deletionPolicy: Retain
  data:
    - secretKey: username
      remoteRef:
        key: arn:aws:secretsmanager:us-west-2:123456789012:secret:training/db-credentials-ABC123
        property: username
    - secretKey: password
      remoteRef:
        key: arn:aws:secretsmanager:us-west-2:123456789012:secret:training/db-credentials-ABC123
        property: password
```

ここでは `creationPolicy: Owner` によって、ExternalSecret が `eso-db-credentials` を所有します。ExternalSecret を削除すると、ガベージコレクションによってこの Secret が削除される場合があります。`deletionPolicy: Retain` が対象とするのはバックエンドシークレットの欠落であり、所有者によるガベージコレクションを防ぐものではありません。Secret データを表示せずに、SecretStore/ExternalSecret の Ready 条件とイベントを確認してください。

**Pod Identity を使う場合:** ESO コントローラー自身の ServiceAccount をロールに関連付け、コントローラーの認証情報チェーンを使用するようにストアの `auth` ブロックを省略します。`auth.jwt.serviceAccountRef` を残したまま、ESO が任意の Pod Identity 関連付け済みアカウントになりすますことを期待しないでください。ストアごとの IRSA とコントローラーの Pod Identity は異なる認証経路です。コントローラー全体に及ぶ信頼境界を確認してください。

### ローテーションとアプリケーションの再読み込み

バックエンドのローテーション、同期、アプリケーションの再読み込みは、それぞれ別のステップです。Secrets Manager は、サポート対象のシークレットについて、設定されたローテーションに対応しています。Parameter Store には同じ組み込みの認証情報ローテーションワークフローはありません。ここでの ESO の1時間間隔は、即時更新を保証するものではありません。Secret ボリュームは通常、最終的に更新されますが、subPath マウントには更新が届かず、既存の環境変数も変化しません。アプリケーション側でファイルを開き直す／再読み込みするか、認証情報に応じた重複期間／ロールバックを考慮した制御されたロールアウトが必要です。

`aws secretsmanager rotate-secret` はデフォルトで直ちにローテーションします。`--no-rotate-immediately` でも Lambda ローテーション設定がテストされ、AWSPENDING バージョンが作成／削除される場合があります。以前にスケジュールされたレート／曜日に基づくローテーションが実行される可能性もあります。これは読み取り専用の検証コマンドではありません。実行する前に、設定済みのローテーション関数、権限、ネットワーク経路、スケジュールを確認してください。このレビューではシークレットのローテーションを実行していません。

### 暗号化ファイル向けの SOPS

SOPS は getsops プロジェクトによって保守されています。「Mozilla SOPS」は歴史的な起源を示す名称です。検証済みのリリース／ツールを使用してください。以下の SOPS 3.13.3 の構文は、レビュー済みの AWS KMS キーを使用して、Kubernetes Secret の data/stringData フィールドを暗号化します。平文を Git の作業ツリー外に保管し、シークレット値をコマンドライン引数として渡さず、シェルのトレースを有効にしないでください。

```bash
set -euo pipefail
umask 077
: "${SOPS_KMS_ARN:?Set the reviewed KMS key ARN}"
: "${PLAINTEXT_FILE:?Set a protected YAML file outside the Git working tree}"
: "${ENCRYPTED_FILE:?Set a new output path for the encrypted YAML}"
test -f "$PLAINTEXT_FILE"
test ! -e "$ENCRYPTED_FILE"
sops encrypt --kms "$SOPS_KMS_ARN" \
  --input-type yaml --output-type yaml \
  --encrypted-regex '^(data|stringData)$' \
  --output "$ENCRYPTED_FILE" "$PLAINTEXT_FILE"
```

この正規表現では metadata などのフィールドが可視のままになります。これは Kubernetes Secret ファイル専用であり、任意の YAML 用ではありません。`.sops.yaml` の作成ルールを使う場合、`path_regex` が照合するのは入力パス（または `--filename-override`）であり、シェルのリダイレクト先ではありません。ステージングする前に暗号化された出力を確認してください。KMS のアクセスには、実際の呼び出し元の権限とキーポリシーが引き続き必要です。

認可されたローカル確認では、プライベートな一時ファイルに復号し、終了時に削除してください。CI ログに平文を出力しないでください。

```bash
set -euo pipefail
umask 077
: "${ENCRYPTED_FILE:?Set the reviewed encrypted YAML path}"
review_dir=$(mktemp -d "${TMPDIR:-/tmp}/eks-secret-review.XXXXXXXX")
trap 'rm -rf -- "$review_dir"' EXIT
sops decrypt --output "$review_dir/secret.yaml" "$ENCRYPTED_FILE"
# Use this private file only in an authorized local validation step.
# Do not print it, commit it, or enable shell tracing.
test -s "$review_dir/secret.yaml"
```

一時ファイルを削除しても、あらゆるファイルシステムで安全に消去されるとは限りません。実行環境とバックアップを保護してください。Terraform の `sensitive` は選択した表示出力を隠しますが、それだけではシークレット値が state に含まれるのを防げません。実際のシークレット値を Terraform の例示用リソースに含めたり、保護されていない plan/state アーティファクトに含めたりしないでください。

検証では、リリース済み ESO CRD／Chart、ネイティブ Kubernetes スキーマ、合成データを使ったローカル age ベースの SOPS を使用しました。AWS KMS による暗号化／復号、シークレット取得、コントローラーの照合、アプリケーションのローテーションは環境固有の確認事項であり、実行していません。

主な参考資料: [EKS エンベロープ暗号化](https://docs.aws.amazon.com/eks/latest/userguide/envelope-encryption.html)、[ESO 2.10 の AWS 認証](https://github.com/external-secrets/external-secrets/blob/v2.10.0/docs/provider/aws-access.md)、[ESO リリース](https://github.com/external-secrets/external-secrets/releases/tag/helm-chart-2.10.0)、[Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)、[Secrets Manager ローテーション CLI](https://docs.aws.amazon.com/cli/latest/reference/secretsmanager/rotate-secret.html)、[SOPS](https://getsops.io/docs/)。

## コンプライアンスと監査

### EKS コントロールプレーン監査ログ

Kubernetes 監査ログには、監査ポリシーとレベルで選択されたリクエストが記録されます。あらゆるリクエスト本文や、ワークロード内のすべての操作が無条件に記録されるわけではありません。CloudTrail は AWS API のアクティビティを記録します。アプリケーションのデータアクセスには、アプリケーション／サービス固有のログが必要な場合があります。これらの情報源を相互に補完して使用してください。

まず実際のクラスターのログ記録設定を確認してください。EKS コントロールプレーンログから CloudWatch への配信はベストエフォートであり、通常は数分以内に行われます。取り込み／保存には料金がかかります。保持期間、アクセス制御、下流への配信、ログ欠落の検出を設定してください。エクスポートを有効にしても、以前にエクスポートされていないイベントが遡って記録されることはありません。

```bash
set -euo pipefail
: "${CLUSTER_NAME:?Set the owned cluster name}"
: "${AWS_REGION:?Set the cluster Region}"
aws eks describe-cluster --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --query 'cluster.{ARN:arn,Status:status,Logging:logging}'
```

<!-- Audit: parent diagram repair needed: Security Hub receives findings, not all raw logs; Config/Inspector checks do not certify CIS Kubernetes or regulatory compliance.
![Architecture diagram of the compliance and auditing flow: control-plane, audit, CloudTrail and Fluent Bit logs are collected in Amazon CloudWatch, stored and analyzed, and passed through AWS Security Hub to alerting and reporting, while AWS Config and Amazon Inspector findings are evaluated against the CIS Kubernetes Benchmark to confirm compliance with standards such as PCI DSS, HIPAA, GDPR, SOC 2 and ISO 27001.](../.gitbook/assets/en-eks-05-eks-security-14.png)

[🔍 View interactive diagram](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-14.html)
-->

承認済みのログ設定変更では、以下のコマンドで5種類のログを有効にし、返された更新を確認できます。実行前に、サブネットの IP 要件、アカウント／クラスター ID、既存の更新状態を確認してください。

```bash
set -euo pipefail
: "${CLUSTER_NAME:?Set the reviewed cluster name}"
: "${AWS_REGION:?Set the cluster Region}"
UPDATE_ID=$(aws eks update-cluster-config \
  --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --logging '{"clusterLogging":[{"types":["api","audit","authenticator","controllerManager","scheduler"],"enabled":true}]}' \
  --query 'update.id' --output text)
if [[ -z "$UPDATE_ID" || "$UPDATE_ID" == None ]]; then
  printf '%s\n' 'No update ID returned; inspect the request result.' >&2
  exit 1
fi
aws eks describe-update --name "$CLUSTER_NAME" --region "$AWS_REGION" \
  --update-id "$UPDATE_ID" \
  --query 'update.{ID:id,Status:status,Errors:errors}'
```

最後の DescribeUpdate 呼び出しはステータス確認であり、完了を待つ waiter ではありません。Successful または終端状態の失敗が報告されるまで、繰り返し確認してください。その後、設定されたログタイプと `/aws/eks/CLUSTER_NAME/cluster` への実際のログ到着を確認します。UpdateClusterConfig が ID を返しただけで、ロールアウト成功と報告しないでください。

### AWS Config と Security Hub CSPM

正確なマネージドルールと、そのパラメーター／リージョンでの可用性を確認して使用してください。名前がよく似た以下のログ記録ルールはいずれも有効です。

| ルール | 検査内容 |
|---|---|
| `eks-cluster-logging-enabled` | すべてのコントロールプレーンログタイプが有効か定期的に確認します。パラメーターなし |
| `eks-cluster-log-enabled` | 設定変更時に確認します。任意の `logTypes` CSV でログタイプを選択します |
| `eks-cluster-oldest-supported-version` | 指定した `oldestVersionSupported` と比較します。自動更新されるサポートカタログではなく、このパラメーターを維持してください |
| `eks-endpoint-no-public-access` | エンドポイントがパブリックアクセス可能か確認します |
| `eks-secrets-encrypted` | 明示的な encryptionConfig/secrets と、任意の `kmsKeyArns` を確認します。検出結果があっても、現在の EKS API データが平文で保存されている証明にはなりません |

Security Hub CSPM は、AWS Foundational Security Best Practices (FSBP) や、サポートされている CIS AWS Foundations 標準など、有効化された標準のサポート対象コントロールを評価します。FSBP は CIS Kubernetes Benchmark ではありません。コントロールの合格やスコアは、アプリケーションの認証、Kubernetes 全体のセキュリティ監査、PCI DSS/HIPAA/プライバシー法への準拠の証明ではありません。AWS Config の記録、サポート対象リソース／リージョンの範囲、コントロールのステータス、集中管理された設定が結果に影響します。

CSPM がすでに有効な所有アカウント／リージョンでは、`aws securityhub describe-hub --region YOUR_REGION` と `aws securityhub get-enabled-standards --region YOUR_REGION` を確認してください。FSBP サブスクリプション ARN は `standards/aws-foundational-security-best-practices/v/1.0.0` で終わります。そのサブスクリプションを CIS と呼ばないでください。集中設定を使用する場合は、委任管理者と調整して有効化や標準の変更を行ってください。

現在の Security Hub OCSF 検出結果ワークフローと CSPM ASFF イベントは、それぞれ異なるデータスキーマを持ちます。EventBridge では、CSPM に `Security Hub Findings - Imported` を使用し、V2 イベントは `Findings Imported V2` です。実際のスキーマに合わせ、代表的なイベントでテストしてください。いずれの統合も、すべての CloudWatch 生ログが自動的に検出結果として取り込まれることを意味しません。

## セキュリティのモニタリングと検出

監査ベースの脅威検出、エージェントベースのランタイムテレメトリ、セキュリティ態勢の評価、インシデント対応には、それぞれ別個の制御を使用します。サービスが有効であっても、クラスター／ノード全体がカバーされていることや、通知の配信に成功したことは証明されません。

![AWS のセキュリティサービス（GuardDuty、Security Hub、CloudWatch）と Kubernetes セキュリティツール（Falco、kube-audit）がランタイム、ネットワーク、ID、設定に関する検出を行い、収集、分析、検出、対応、修復の脅威検出ワークフローに情報を送り、検出結果が Security Hub に報告される構成を示すアーキテクチャ図。](../.gitbook/assets/en-eks-05-eks-security-15.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-15.html)

### GuardDuty の監査とランタイムのカバレッジ

**EKS Protection** は、GuardDuty の独立したストリームを通じて Kubernetes 監査ログを分析します。お客様の CloudWatch 監査ログエクスポートを有効にすることは調査に役立ちますが、GuardDuty の EKS 監査分析に必要な前提条件ではありません。

**Runtime Monitoring** は GuardDuty セキュリティエージェントと、そのデータエンドポイントを使用します。現在の EKS ランタイム対象には、EC2 ベースのノードと EKS Auto Mode が含まれますが、EKS Fargate と Hybrid Nodes は含まれません。公開されているエージェント／OS／Kubernetes の対応表と、実際のリソースのカバレッジステータスを確認してください。古い OS の技術的な対応がエージェントの対応表に記載されていても、その OS のサポート期間が延長されるわけではありません。

```bash
set -euo pipefail
: "${AWS_REGION:?Set the reviewed Region}"
: "${DETECTOR_ID:?Select the owned regional detector; do not pick an arbitrary first result}"
aws guardduty get-detector --region "$AWS_REGION" --detector-id "$DETECTOR_ID" \
  --query '{Status:Status,Features:Features}'
aws guardduty list-coverage --region "$AWS_REGION" --detector-id "$DETECTOR_ID"
```

レビュー済みの機能設定では、現在の名前はそれぞれ異なります。

```json
[
  {
    "Name": "EKS_AUDIT_LOGS",
    "Status": "ENABLED"
  },
  {
    "Name": "RUNTIME_MONITORING",
    "Status": "ENABLED"
  }
]
```

これは機能ペイロードの例であり、アカウント全体へのロールアウト手順ではありません。まず、既存のリージョナルディテクターと組織ポリシーを棚卸ししてください。従来の `EKS_RUNTIME_MONITORING` が有効な場合は、ドキュメントに記載された `RUNTIME_MONITORING` への移行手順に従ってください。互換性のない新旧モードを同時に有効化しないでください。

エージェント管理を手動にするか自動にするかを意図的に選択してください。自動管理ではエージェントのデプロイと、GuardDuty のデータエンドポイント／セキュリティグループの作成が行われる場合があります。対象／除外タグと、それらを編集できる権限はカバレッジに影響します。手動管理では、サポート対象のエージェントと到達可能なデータエンドポイントが必要です。カバレッジと、制御された検出結果／通知経路をテストしてください。API の成功レスポンスだけから、保護が機能していると推測しないでください。

### Falco ランタイムルール

Falco はランタイムイベントをルールに照らして評価します。以下の演習用の値は、安定版 Chart 9.2.0 / Falco 0.45.0、最新の eBPF に対応する互換性のある Linux EC2 ノード、Chart のコンテナメタデータプラグインを使用します。Fargate、Hybrid Nodes、すべての Auto Mode 設定で検証済みのデプロイではありません。インストール前に、レンダリングされた特権／ホストアクセス、ランタイムソケット、カーネル／BTF 要件、スケジューリング、namespace アドミッションの例外を確認してください。

`falco-demo-values.yaml` として保存します。これは、同梱の Terminal shell in container ルールを再定義するのではなく、一意の名前を持つシェル監査ルールを追加します。成功した exec イベントと、tty があることの確認を含みます。正当な管理用シェルも一致する場合があります。出力にはコマンドライン引数を含めず、Kubernetes メタデータの拡充が有効であることを前提にしません。

```yaml
driver:
  kind: modern_ebpf
  loader:
    enabled: false
falcoctl:
  artifact:
    follow:
      enabled: false
customRules:
  eks-shell-demo.yaml: |
    - rule: Interactive shell in container - EKS demo
      desc: Audit successful shell execution with a terminal; tune expected administrative use.
      condition: evt.type in (execve, execveat) and evt.rawres=0 and container.id != host and proc.name in (bash,
        sh, dash, ash, zsh, ksh) and proc.tty != 0
      output: Interactive container shell | container_id=%container.id user_uid=%user.uid process=%proc.name parent=%proc.pname
        terminal=%proc.tty
      priority: NOTICE
      source: syscall
      tags:
      - container
      - audit
```

上記の確認後、新規で所有するインストールを行うには、`falcosecurity` リポジトリを `https://falcosecurity.github.io/charts` として設定し、`helm install falco falcosecurity/falco --version 9.2.0 --namespace falco --create-namespace -f falco-demo-values.yaml --wait --timeout 5m` を実行します。既存のリリースには、所有者のアップグレード手順が必要です。

artifact follow を無効にすると、ルールの定期更新が停止します。Chart は引き続き、設定済みのルール／プラグインアーティファクトを Pod の起動時にインストールします。デフォルトの `falco-rules:5` はメジャーバージョンタグを参照するため、Chart のバージョン固定だけでは不変のルールバンドルになりません。本番ロールアウトでは、実際の OCI アーティファクトを確認して固定してください。Pod／namespace の出力には、互換性のある Kubernetes メタデータコレクター／プラグインと RBAC が必要です。ルールに `%k8s.pod.name` と書くだけで提供されるものではありません。

カスタムルールと未定義マクロの負の対照は、コンテナプラグイン 0.7.4 を備えた実際の Falco 0.45.0 を使い、すべてのランタイムコレクターを無効化した `--validate` モードで確認しました。パーサー警告の後、廃止された `evt.dir` 条件を削除しました。Helm のレンダリングは確認しましたが、システムコールの取得、カーネルドライバー、BPF のアタッチ、クラスターへのインストール、実際のアラートはいずれも実行していません。

主な参考資料: [EKS ログ](https://docs.aws.amazon.com/eks/latest/userguide/control-plane-logs.html)、[全タイプ対象の Config ルール](https://docs.aws.amazon.com/config/latest/developerguide/eks-cluster-logging-enabled.html)、[選択タイプ対象の Config ルール](https://docs.aws.amazon.com/config/latest/developerguide/eks-cluster-log-enabled.html)、[CSPM 標準](https://docs.aws.amazon.com/securityhub/latest/userguide/standards-view-manage.html)、[ASFF イベント](https://docs.aws.amazon.com/securityhub/latest/userguide/securityhub-cwe-event-formats.html)、[V2 イベント](https://docs.aws.amazon.com/securityhub/latest/userguide/securityhub-v2-cwe-event-formats.html)、[GuardDuty EKS Protection](https://docs.aws.amazon.com/guardduty/latest/ug/kubernetes-protection.html)、[GuardDuty ランタイム](https://docs.aws.amazon.com/guardduty/latest/ug/how-runtime-monitoring-works-eks.html)、[Falco Chart 9.2.0](https://github.com/falcosecurity/charts/releases/tag/falco-9.2.0)。

## EKS セキュリティのベストプラクティス

### クラスターセキュリティの強化

1. **サポート対象で互換性のあるバージョンを維持する**: AWS のサポート期間内に EKS をアップグレードする計画を立て、ワークロード、ノード、CNI/CSI、アドオンの互換性を確認します。最新の上流 Kubernetes バージョンを自動的に選択しないでください
2. **プライベート API エンドポイントを使用する**: インターネットから API サーバーへのアクセスを制限します
3. **最小権限の原則を適用する**: IAM ロールと RBAC に最小権限の原則を適用します
4. **セキュリティグループを制限する**: 必要なポートだけを許可するようセキュリティグループを設定します
5. **ネットワークポリシーを実装する**: Pod 間の通信を制限するネットワークポリシーを適用します

### ノードとコンテナのセキュリティ

1. **パッチ適用済みのノードイメージを維持する**: クラスターとアーキテクチャに適したサポート対象 OS/AMI を選び、カナリアで更新を検証します
2. **イメージをスキャンして検証する**: 設定済みの ECR/Inspector またはその他のスキャナーを使用し、必要なゲートでイメージの来歴／署名を検証します。スキャンによって、あらゆるバックドアや脆弱性が存在しないことを証明することはできません
3. **ノード更新を調整する**: 制御されたインスタンス置き換え、またはサポート対象の Bottlerocket インプレース更新のオーケストレーションを使用します。古いキャパシティを廃止する前に、キャパシティ、PDB、ローカルデータ、ワークロードの健全性を確認してください
4. **コンテナを非 root ユーザーで実行する**: 権限を制限するため、コンテナを非 root ユーザーで実行します
5. **読み取り専用ファイルシステムを使用する**: 可能な場合は、コンテナルートファイルシステムを読み取り専用でマウントします

### 継続的なセキュリティモニタリング

1. **監査ログを有効にする**: EKS コントロールプレーンの監査ログを有効にします
2. **GuardDuty のカバレッジを検証する**: EKS Protection による監査分析と、エージェントベースの Runtime Monitoring を区別し、実際のノードカバレッジを検証します
3. **Security Hub を統合する**: CSPM のコントロールと検出結果の取り込み／スキーマを確認し、インシデントのルーティングと対応責任者をテストします
4. **定期的なセキュリティ評価を実施する**: 適用される CIS/EKS ベンチマークとバージョンを使用し、マネージドサービスの例外と手動確認を記録します
5. **インシデント対応計画を策定する**: EKS クラスター向けのセキュリティインシデント対応計画を策定し、テストします

## 金融サービスにおける EKS セキュリティの考慮事項

以下は、範囲を限定した金融ワークロードの設計上の考慮事項であり、認定チェックリストでも、この例が本番環境でテスト済みであるという主張でもありません。適用される法域、データの種類、契約要件、管理証跡について、担当するセキュリティ／コンプライアンス責任者と判断してください。

### 規制コンプライアンス

1. **PCI DSS**: カード決済データを処理するワークロードに関する PCI DSS 要件への準拠
2. **GDPR/CCPA**: 個人識別情報（PII）に関するデータ保護規制への準拠
3. **金融規制**: 国内の金融規制要件（例: 金融監督機関のガイドライン）への準拠

### データセキュリティ

1. **転送中の暗号化**: 現在承認されている TLS プロトコル／暗号を選び、各ホップを検証します。ALB リスナーで TLS を使用しても、ALB から Pod への接続が平文なら暗号化されません
2. **保存データの暗号化**: 各データストア、ボリューム、バックアップ、API データ経路について、暗号化とキーの所有権を設定して検証します
3. **データ分類**: 機密度に応じてデータを分類し、適切なセキュリティ制御を適用します
4. **データアクセスのログ記録**: 必要な監査範囲と保持期間を定義し、配信を検証して、認証情報や機密性の高いペイロードがログに露出しないよう保護します

### 高可用性と災害復旧

1. **マルチ AZ デプロイ**: ワークロードのレプリカを分散し、ストレージ／データベース／AZ の障害時の挙動を検証します。マネージドのマルチ AZ コントロールプレーンだけで、すべてのアプリケーションが高可用になるわけではありません
2. **災害復旧計画**: 定期的なバックアップと復旧テストを含む災害復旧計画を策定します
3. **事業継続性**: 金融サービスに適した RTO（目標復旧時間）と RPO（目標復旧時点）を定義します

### 金融サービス向け EKS セキュリティアーキテクチャの例

![インターネットトラフィックが AWS WAF と Application Load Balancer を通ってプライベートサブネット内のアプリケーション Pod とセキュリティサイドカーに到達し、Pod が AWS KMS キーで暗号化された RDS、S3、DynamoDB のデータサービスにアクセスし、GuardDuty、Security Hub、AWS Config、CloudTrail が EKS クラスターをモニタリングする、金融サービス用 VPC のアーキテクチャ図。](../.gitbook/assets/en-eks-05-eks-security-16.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-05-eks-security-16.html)

これは制御の配置を示す論理図です。WAF はサポート対象の ingress リソースに関連付けられるもので、独立したルーティング済みネットワークホップではありません。TLS の実際の終端／再暗号化、ネットワーク経路、データサービスの権限、検出結果のカバレッジ、対応手順を定義してください。この図は、規制への準拠や、本番環境での検証済みの準備状況を示すものではありません。

## まとめ

EKS のセキュリティは、IAM と Kubernetes の認可、ワークロードアドミッション、ネットワーク制御、暗号化、保守されたノードイメージ、観測可能なインシデント対応を組み合わせて実現します。各制御には固有の適用範囲と障害モードがあります。有効化された機能やサンプルマニフェストを保護の証明として扱うのではなく、デプロイ後の動作と例外を検証してください。

金融サービスなど、厳しい規制がある業界では、追加のセキュリティ制御とコンプライアンス要件を検討する必要があります。定期的なセキュリティ評価、脆弱性スキャン、継続的なモニタリングを通じて、EKS 環境のセキュリティ態勢を維持することが重要です。

## 参考資料

- [Amazon EKS のセキュリティベストプラクティス](https://docs.aws.amazon.com/eks/latest/best-practices/security.html)
- [Kubernetes のセキュリティベストプラクティス](https://kubernetes.io/docs/concepts/security/overview/)
- [CIS Kubernetes Benchmark](https://www.cisecurity.org/benchmark/kubernetes)
- [AWS Security Hub](https://aws.amazon.com/security-hub/)
- [Amazon GuardDuty](https://aws.amazon.com/guardduty/)
- [Amazon EKS のお客様によるルーティング制御のコントロールプレーン egress（2026-06-18）](https://aws.amazon.com/about-aws/whats-new/2026/06/amazon-eks-customer-routed-control-plane-egress/)
- [Amazon EKS の新しい IAM 条件キー（2026-04-20）](https://aws.amazon.com/about-aws/whats-new/2026/04/amazon-eks-iam-condition-keys/)

## クイズ

この章で学んだことを確認するには、[トピック別クイズ](../quizzes/eks/05-eks-security-quiz.md)に挑戦してください。
