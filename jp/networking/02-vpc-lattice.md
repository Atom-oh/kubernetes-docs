# VPC Lattice

Amazon VPC Lattice は、VPC と AWS アカウントをまたいでアプリケーションを接続します。この章では、リソースモデル、EKS との統合、ルーティング、IAM 認可、モニタリング、トラブルシューティングについて説明します。

> **最終更新日**: AWS Gateway API Controller **v2.4.0** および Gateway API **v1.5.0** に基づき、2026年12月19日に更新。以下の例では設定と検証の手順を説明します。このレビューの一環として、AWS アカウントにデプロイしたものではありません。

## 目次

- [概要](#overview)
- [アーキテクチャ](#architecture)
- [EKS と VPC Lattice の統合](#eks-and-vpc-lattice-integration)
- [インストールと設定](#installation-and-configuration)
- [サービス管理](#service-management)
- [ルーティングとトラフィック管理](#routing-and-traffic-management)
- [セキュリティと認証](#security-and-authentication)
- [モニタリングとログ記録](#monitoring-and-logging)
- [ベストプラクティス](#best-practices)
- [トラブルシューティング](#troubleshooting)
- [参考資料](#references)

## 概要

### VPC Lattice とは

VPC Lattice は、各アプリケーションの隣にプロキシを配置しなくてもアプリケーションネットワーキングを実現します。**サービスネットワーク**は、サービスとリソース設定をグループ化し、認可されたコンシューマーに接続します。サービスは、リスナー、ルーティングルール、ターゲットグループ、およびサービス DNS 名を提供します。

現在の製品では、リソースゲートウェイを介して**リソース設定**も接続できます。これには TCP を使用する RDS データベースなどのリソースが含まれます。このリソースアクセスモデルは、ターゲットグループをバックエンドとする HTTP サービスとは異なります。サービスネットワーク／サービスの IAM 認証ポリシーでは、リソース設定へのトラフィックは認可されません。PrivateLink を利用する**サービスネットワーク VPC エンドポイント**を使うと、ピアリング、Transit Gateway、Direct Connect、または VPN 経由で到達するクライアントからアクセスできます。VPC を直接関連付けるだけでは、Transit Gateway またはピアリング接続の背後にあるクライアントまでアクセス範囲は拡張されません。

代表的な用途には、アカウントをまたぐアプリケーション API、EKS と他のコンピューティングサービス間の通信、共有データリソースへのアクセスがあります。関連付け、ルーティング、セキュリティグループ、認証、アプリケーション認可の設定は、引き続き必要です。

### 他のサービスとの比較

| サービス | 主な役割 | 重要な相違点 |
|---|---|---|
| VPC Lattice | プライベートなアプリケーションおよびリソースの接続 | HTTP/HTTPS/gRPC サービスのルーティングと、別個の TLS/TCP リソース機能を提供。インターネット向け API の入口ではない |
| API Gateway | マネージド API エンドポイントと API 管理 | REST、HTTP、WebSocket API では機能が異なる。GraphQL は独立した API Gateway API の種類ではない |
| AWS App Mesh | Envoy ベースのサービスメッシュ | AWS のサポートは **2026-09-30** に終了。コンソールとリソースにはアクセスできなくなっている。既存のデプロイを移行すること。新規インストールには使用しない |
| Transit Gateway | IP ルーティングによるネットワーク接続 | ネットワークを接続するものであり、サービス単位の HTTP ルーティングや認可を置き換えるものではない |
| Istio / Linkerd / Cilium | それぞれのデータプレーンで実装されるメッシュ機能 | 機能と運用コストは異なる。すべてのメッシュアーキテクチャでサイドカーが必須というわけではない |

VPC Lattice を使うとマネージドデータプレーンの運用は不要になりますが、総コストが下がることや、メッシュと同じ機能を提供することが保証されるわけではありません。実際のワークロードについて、リクエスト／データ／リソースの料金、コントローラーの運用、ID 要件、リトライ、ルーティング機能、可観測性を比較してください。[Istio と Lattice の比較](../service-mesh/istio/comparison/02-istio-vs-lattice.md)を参照してください。

## アーキテクチャ

### コンポーネントとトラフィックフロー

| コンポーネント | 役割 |
|---|---|
| サービスネットワーク | 論理的なグループ化と関連付け。オプションで IAM 認可境界にもなる |
| サービス | 独自の DNS 名を持つアプリケーションエンドポイント |
| リスナーとルール | **サービス**に属し、アクションとターゲットグループを選択する |
| ターゲットグループ | インスタンス、IP、Lambda、ALB の登録済みターゲットと、ターゲットタイプ固有の動作 |
| VPC の関連付け | セキュリティ制御を条件として、関連付けられた VPC 内のクライアントがネットワークにアクセスできるようにする |
| サービスネットワーク VPC エンドポイント | サポートされているトランジット／オンプレミス経路を含む、PrivateLink ベースのアクセス |
| リソース設定／リソースゲートウェイ | TCP／データベースリソースなどを含む、別個のリソースアクセスモデル |

![2 つの AWS アカウントにある 3 つの VPC がサービスネットワークに関連付けられ、そのサービスがターゲットグループを使って EC2、EKS、Lambda のワークロードへ接続する構成。](../.gitbook/assets/en-networking-02-vpc-lattice-1.png)

[インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-networking-02-vpc-lattice-1.html)

この図は論理的な関連付けを示したものであり、単一のルータープロセスを表すものではありません。アクセスは、ネットワーク到達性と適用されるポリシーにも左右されます。リクエストは**サービスの** DNS 名を名前解決し、そのリスナーに到達して、適用される認可チェックを通過した後、リスナールールに従ってターゲットへルーティングされます。ターゲットグループは宛先を定義するものであり、別のアプリケーションホップではありません。

実際のドメイン名を調べるには、`get-service --query dnsEntry` またはコントローラーのルートアノテーションを使用してください。サービス名とサービスネットワーク ID から組み立てないでください。割り当てられた名前にはサービス固有の識別子が含まれており、サービスを再作成すると名前が変わることがあります。

### セキュリティモデル

ネットワークアクセス、IAM 認可、暗号化はそれぞれ別の制御です。`AWS_IAM` では、サポートされている署名付きリクエストと適切なポリシーが必要です。特定のレイヤーで `NONE` を指定すると、そのレイヤーでの IAM 認証は無効になりますが、別のレイヤーの IAM ポリシー、セキュリティグループ、アプリケーション認可を迂回することはできません。HTTPS はクライアントから Lattice までのトラフィックを保護します。バックエンドの TLS を明示的に設定しない限り、バックエンドの HTTP は暗号化されません。

## EKS と VPC Lattice の統合

AWS Gateway API Controller は、Kubernetes リソースを VPC Lattice リソースに反映します。

| Kubernetes リソース | Lattice での解釈 |
|---|---|
| GatewayClass | `application-networking.k8s.aws/gateway-api-controller` を選択する |
| Gateway | 名前空間を含まない **Gateway 名**でサービスネットワークを参照する |
| HTTPRoute / GRPCRoute | 独自のドメインとリスナー／ルーティング設定を持つサービスを作成する |
| Backend Service とそのエンドポイント | ターゲットグループと、登録された Pod エンドポイントを定義する |
| TargetGroupPolicy | ターゲットグループのプロトコルとヘルスチェックを設定する |
| IAMAuthPolicy | Gateway のネットワーク、または Route のサービスに認証ポリシーを適用する |
| AccessLogPolicy | 対象リソースのアクセスログの送信先を設定する |

名前空間が異なっていても、同名の 2 つの Gateway は同じサービスネットワークを参照できます。Gateway だけでは、ネットワークも、共有の Ingress IP も作成**されません**。ネットワークは外部で管理することも、簡単なケースでコントローラーの `defaultServiceNetwork` オプションを使うことも、コントローラーの ServiceNetwork CRD を使うこともできます。各クラウドリソースの所有者は 1 つに決めてください。

以下の例では、外部管理のネットワークと VPC の関連付けを使用します。`defaultServiceNetwork` は未設定のままにし、その関連付けに VpcAssociationPolicy もアタッチしません。CRD ベースのモデルを採用する場合は、ネットワーク、VPC の関連付け、認可を別々のリソースとして管理してください。同じリソースを CloudFormation でも管理しないでください。

## インストールと設定

### 前提条件

コントローラーの v2.1 アップグレードガイドでは、**Kubernetes 1.31 以降**および Gateway API **1.5 以降**が必要とされています。コントローラー v2.4.0 は引き続き Gateway API **1.5.0** を基にビルドされています（`go.mod` で `sigs.k8s.io/gateway-api v1.5.0` が固定されています）。そのため、この例ではこのバージョンを固定して使用します。その後、上流では Gateway API 1.6 と 1.7（v1.7.1 は2026年12月18日）もリリースされていますが、v2.4.0 までのコントローラーのリリースノートでは、それらのサポートは明記されていません。この最小要件は EKS のサポートマトリクスではなく、より新しいすべての Gateway API リリースとの互換性を保証するものでもありません。変更する前に、EKS のバージョンライフサイクルと、Gateway API CRD を共有するすべてのコントローラーを確認してください。特に、Gateway API 1.5 で導入された TLSRoute のストレージ／API 移行後に v2.0 コントローラーが失敗することがあります。

サポート対象の EKS クラスター、対応するバージョンの `kubectl`、Helm、AWS CLI v2、および対象リソースを設定する権限を持つオペレーターロールを使用してください。サンプルバックエンドは、VPC Lattice から到達可能な IP を持つ Linux Pod を想定しています。クラスターの CNI、サブネット容量、エンドポイントの準備状態、DNS、ネットワークポリシーの設定を確認してください。

```bash
export AWS_REGION=us-west-2
export CLUSTER_NAME=my-cluster
export AWS_ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
export VPC_ID="$(aws eks describe-cluster --name "$CLUSTER_NAME" \
  --query 'cluster.resourcesVpcConfig.vpcId' --output text)"
export NETWORK_NAME=my-network
export ASSOCIATION_SG_ID=sg-0123456789abcdef0
kubectl config current-context
kubectl version
```

セキュリティグループ ID の例は置き換えてください。VPC の関連付け用セキュリティグループでは、**承認済みクライアント**からの TCP 443 を許可する必要があります。バックエンド Pod／ノードのセキュリティグループでは、実際のバックエンドポート／ヘルスチェックポート（ここでは TCP 8080）で、該当する Lattice 管理のプレフィックスリストを許可する必要があります。すべてのノードが EKS クラスターのセキュリティグループを使用すると決めつけず、実際の Pod ENI またはノード ENI に関連付けられているセキュリティグループを確認してください。また、EKS コントロールプレーンからコントローラーの Webhook に必要なポートで到達できるようにしてください。すべてのポートをインターネット全体に公開しないでください。

### IAM ロールの設定

**コントローラーロール**はクラウドリソースを管理します。**呼び出し元ロール**はアプリケーションリクエストに署名し、`vpc-lattice-svcs:Invoke` が必要です。この 2 つは別のロールです。

サポート対象のノードでは EKS Pod Identity を使うか、IRSA を使ってください。以下の IRSA の例では、クラスターの IAM OIDC プロバイダーがすでに存在し、専用のサービスアカウントを作成することを前提としています。Pod Identity を使う場合は、現在の EKS アドオンと、同じ名前空間／サービスアカウントに対する関連付けを使用し、適切な信頼ポリシーを設定してください。同じ例で IRSA アノテーションにも依存しないでください。

このリリースで推奨されるコントローラーポリシーには、広範な `vpc-lattice:*` およびログ記録／タグ付けの権限が含まれています。これは上流が推奨する出発点であり、**最小権限のポリシーではありません**。リソース範囲と有効にする機能を確認し、制限されたサービスリンクロールの条件は維持したうえで、レビュー済みのポリシーを保存してから作成してください。後続の実行でポリシーが重複して作成されないよう、すでにレビュー済みのポリシー ARN がある場合はそれを再利用してください。

```bash
curl --fail --location --output controller-policy-upstream.json \
  https://raw.githubusercontent.com/aws/aws-application-networking-k8s/v2.4.0/files/controller-installation/recommended-inline-policy.json

# Use the policy reviewed for this account and the enabled controller features.
export REVIEWED_POLICY_FILE=controller-policy-reviewed.json
test -s "$REVIEWED_POLICY_FILE"
export CONTROLLER_POLICY_ARN="$(aws iam create-policy \
  --policy-name VPCLatticeControllerPolicy \
  --policy-document "file://$REVIEWED_POLICY_FILE" \
  --query Policy.Arn --output text)"

# Prerequisite: this cluster's IAM OIDC provider already exists.
eksctl create iamserviceaccount \
  --cluster "$CLUSTER_NAME" --region "$AWS_REGION" \
  --namespace aws-application-networking-system \
  --name gateway-api-controller \
  --attach-policy-arn "$CONTROLLER_POLICY_ARN" \
  --approve
```

既存のサービスアカウントを使う場合は、所有権とロールの移行を計画的に行う必要があります。この例では既存のサービスアカウントを自動的に上書きしません。

### リリース済みコントローラーのインストール

```bash
curl --fail --location --output gateway-api-v1.5.0.yaml \
  https://github.com/kubernetes-sigs/gateway-api/releases/download/v1.5.0/standard-install.yaml
# Inspect changes first if any Gateway API controller is already installed.
kubectl apply --server-side -f gateway-api-v1.5.0.yaml

helm pull oci://public.ecr.aws/aws-application-networking-k8s/aws-gateway-controller-chart \
  --version v2.4.0
helm show crds ./aws-gateway-controller-chart-v2.4.0.tgz > lattice-crds.yaml
kubectl apply --server-side -f lattice-crds.yaml

helm install gateway-api-controller ./aws-gateway-controller-chart-v2.4.0.tgz \
  --namespace aws-application-networking-system --create-namespace \
  --set serviceAccount.create=false \
  --set serviceAccount.name=gateway-api-controller \
  --set-string awsRegion="$AWS_REGION" \
  --set-string awsAccountId="$AWS_ACCOUNT_ID" \
  --set-string clusterVpcId="$VPC_ID" \
  --set-string clusterName="$CLUSTER_NAME" \
  --wait --timeout 5m

kubectl -n aws-application-networking-system get pods
kubectl -n aws-application-networking-system logs \
  -l control-plane=gateway-api-controller -c manager --tail=100
```

既存の Helm リリースがある場合は、保存済みの値を使ってレビュー済みの `helm upgrade` 計画を実行してください。Helm は `crds/` 内の CRD を自動的にはアップグレードしません。CRD の変更は別途確認してください。アップグレードを通すために、共有の Gateway API CRD やアドミッションポリシーを削除しないでください。

マニフェストベースでデプロイする場合は、同じ値とサービスアカウントの選択を使って、**同じ Helm Chart** を `helm template --include-crds` でレンダリングしてください。その後、生成されたマニフェストをレビューして適用します。これにより、リリース済みの RBAC、EndpointSlice の監視、リーダー選出の権限、Webhook の設定が維持されます。古くなった手書きの v1.0 デプロイは使わないでください。この Chart では、証明書が明示的に指定されるか、cert-manager オプションで管理されない限り、Webhook 証明書が生成されます。アップグレード時は、Webhook Secret と CA バンドルの整合性を保ち、一方だけを個別に再生成しないでください。

### 2026年12月の更新: v2.1.4 から v2.4.0 へのコントローラーの変更点

[v2.4.0](https://github.com/aws/aws-application-networking-k8s/releases/tag/v2.4.0)（2026年12月16日）は、最新のコントローラーリリースです。v2.1.3 からの移行では、アップグレード時の対応が必要なリリースをまたぎます。リリースノートと v2.4.0 API リファレンスによる変更点は以下のとおりです。

- **v2.3.0 から ReferenceGrant が適用されます。** HTTPRoute、GRPCRoute、TLSRoute の名前空間をまたぐ `backendRefs` には、バックエンドの名前空間に `ReferenceGrant` が必要です。これがない場合、ルートは理由 `RefNotPermitted` で `ResolvedRefs=False` となり、そのバックエンドにはトラフィックが送られません。バックエンドがすべてブロックされたルールは HTTP 500 を返し、バックエンドがすべてブロックされた TLSRoute にはリスナーが作成されません。v2.2.0 では `CrossNamespaceRefNotPermitted` の Warning Event が出力されるだけでした。アップグレード前に、コントローラーの ReferenceGrant アップグレードガイドにあるスクリプトで名前空間をまたぐ参照を一覧表示し、Grant を追加するか `backendRef` の参照先を変更してください。この適用には Gateway API 1.5 以降の `ReferenceGrant` CRD が必要です。コントローラーの起動時にこの CRD がない場合、名前空間をまたぐ参照はすべてブロックされます。この章では Route とその Service をすべて `lattice-demo` に置くため、Grant は不要です。
- **RBAC（v2.2.0）。** コントローラーの `ClusterRole` に `referencegrants` に対する `get`／`list`／`watch` が追加されました。新しいイメージと一緒に、Chart またはリリースマニフェストの RBAC を適用してください。
- **`target-group-arn` の制限（v2.3.0）。** このアノテーションを使う ServiceImport は、`application-networking.k8s.aws/ManagedBy` タグが付いたターゲットグループを指定できなくなりました。代わりに、ReferenceGrant を使った `backendRef`、または ServiceExport と ServiceImport を使ってください。外部ターゲットグループには影響しません。
- **VpcAssociationPolicy のプライベート DNS（v2.3.0）。** 新しい `privateDnsEnabled` フィールドと `dnsOptions` フィールドで、リソース設定のカスタムドメイン名に対するプライベートホストゾーンを VPC Lattice がクラスター VPC にプロビジョニングするかどうかを制御できます。Helm は CRD をアップグレードしないため、上記の `helm show crds` の手順で更新後の CRD を適用してください。コントローラーの VpcAssociationPolicy リファレンスによると、プライベート DNS は、その後にサービスネットワークへ関連付けられたリソースにのみ反映されます。既存のリソース関連付けについては、[VPC の関連付けを再作成](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/api-types/vpc-association-policy.md#recreating-the-vpc-association)するか、リソースの関連付けを再作成してください。RAM で共有されたサービスネットワークでは、コントローラーは自ら作成した関連付けだけを更新します。それ以外の関連付けでは設定を変更せず、理由 `PrivateDnsMismatch` で `Programmed=False` を設定します。この章の例では VpcAssociationPolicy をアタッチしません。
- **IAMAuthPolicy のステータス。** v2.1.4 以降、Route を対象とするポリシーは、このコントローラーが管理する VPC Lattice サービスにのみ書き込まれます。それ以外のサービスは理由 `Conflicted` で `Accepted=False` となります。対象リソースが削除されたポリシーも `Accepted=False` と報告されます。v2.4.0 以降、VPC Lattice に拒否されたポリシードキュメント（存在しないプリンシパルなど）は理由 `Invalid` で `Accepted=False` と表示され、以前に受け入れられたポリシーが引き続き有効になります。ポリシーを編集するたびにステータスを確認してください。
- **Route アノテーション。** `application-networking.k8s.aws/idle-timeout-seconds`（v2.1.4、HTTPRoute、GRPCRoute、TLSRoute で使用）は、ルートのサービスのアイドル接続タイムアウトを設定します。コントローラーのドキュメントに記載された範囲は 60～600 秒で、VPC Lattice のデフォルトは 60 秒です。アノテーションを削除しても、最後に適用された値はそのまま残ります。`application-networking.k8s.aws/dns-endpoint: disabled`（v2.2.0）を指定すると、コントローラーがルートの `DNSEndpoint` を管理しなくなり、コントローラーが所有する既存の `DNSEndpoint` は削除されます。ExternalDNS が DNS レコードを削除するのは `--policy=sync` を指定した場合のみです。

推奨 IAM ポリシーファイルは v2.1.3 と v2.4.0 で同一です。この間に変更された CRD は VpcAssociationPolicy だけです。

### サービスネットワークの作成

同じネットワークに対して、**CLI または CloudFormation** のどちらか一方を選んでください。CLI の例では `AWS_IAM` ネットワークを作成します。適用される Allow ポリシーをインストールして伝播させるまでは、リクエストは拒否されます。

次の内容を `api-auth-policy.json` として保存し、アカウントと呼び出し元ロールを置き換えてください。このネットワークポリシーでは、このデモの `/api` エンドポイントとそのサブパスだけを意図的に許可しています。本番ネットワークには、対象のサービスと呼び出し元を網羅する、レビュー済みのポリシーが必要です。

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "AWS": "arn:aws:iam::123456789012:role/MyAppRole"
      },
      "Action": "vpc-lattice-svcs:Invoke",
      "Resource": "*",
      "Condition": {
        "StringLike": {
          "vpc-lattice-svcs:RequestPath": [
            "/api",
            "/api/*"
          ]
        }
      }
    }
  ]
}
```

```bash
aws vpc-lattice create-service-network --name "$NETWORK_NAME" \
  --auth-type AWS_IAM > service-network.json
export SERVICE_NETWORK_ID="$(python3 -c \
  'import json; print(json.load(open("service-network.json"))["id"])')"
export SERVICE_NETWORK_ARN="$(python3 -c \
  'import json; print(json.load(open("service-network.json"))["arn"])')"

aws vpc-lattice create-service-network-vpc-association \
  --service-network-identifier "$SERVICE_NETWORK_ID" \
  --vpc-identifier "$VPC_ID" --security-group-ids "$ASSOCIATION_SG_ID"

# Save the reviewed policy below as api-auth-policy.json, then compact it.
python3 -c 'import json; print(json.dumps(json.load(open("api-auth-policy.json")),separators=(",",":")))' \
  > api-auth-policy.compact.json
aws vpc-lattice put-auth-policy --resource-identifier "$SERVICE_NETWORK_ID" \
  --policy file://api-auth-policy.compact.json
aws vpc-lattice get-service-network --service-network-identifier "$SERVICE_NETWORK_ID"
aws vpc-lattice get-auth-policy --resource-identifier "$SERVICE_NETWORK_ID"
aws vpc-lattice list-service-network-vpc-associations \
  --service-network-identifier "$SERVICE_NETWORK_ID"
```

ルートを公開する前に、関連付けが `ACTIVE` であること、ネットワークの `authType: AWS_IAM` が維持されていること、`get-auth-policy` が意図したポリシーを返すことを確認してください。ポリシーの伝播には数分かかる場合があります。

同等の**ネットワークと関連付け**を作成する CloudFormation テンプレートは次のとおりです。

```yaml
AWSTemplateFormatVersion: '2010-09-09'
Description: VPC Lattice service network and client VPC association
Parameters:
  NetworkName:
    Type: String
    Default: my-network
    MinLength: 3
    MaxLength: 63
    AllowedPattern: '^[a-z0-9]+(-[a-z0-9]+)*$'
    Description: Must match the Kubernetes Gateway name
  VpcId:
    Type: AWS::EC2::VPC::Id
    Description: VPC containing the intended clients
  AssociationSecurityGroupIds:
    Type: List<AWS::EC2::SecurityGroup::Id>
    Description: Existing security groups allowing approved clients on listener ports
Resources:
  ServiceNetwork:
    Type: AWS::VpcLattice::ServiceNetwork
    Properties:
      Name: {Ref: NetworkName}
      AuthType: AWS_IAM
  ClientAssociation:
    Type: AWS::VpcLattice::ServiceNetworkVpcAssociation
    Properties:
      ServiceNetworkIdentifier: {Ref: ServiceNetwork}
      VpcIdentifier: {Ref: VpcId}
      SecurityGroupIds: {Ref: AssociationSecurityGroupIds}
Outputs:
  ServiceNetworkArn:
    Description: ARN used for authorization and sharing
    Value: {Fn::GetAtt: [ServiceNetwork, Arn]}
  ServiceNetworkId:
    Description: ID used with VPC Lattice API operations
    Value: {Fn::GetAtt: [ServiceNetwork, Id]}
```

このテンプレートでは認証ポリシーをアタッチしません。同じ所有モデルで認証ポリシーリソースを追加するか、リクエストのテスト前にレビュー済みのネットワークポリシーを明示的に適用してください。スタックの出力からネットワーク ID／ARN を取得します。テンプレートを検証し、デプロイ前に変更セットを確認してください。この例では VPC やそのセキュリティグループは作成しません。

### Gateway とアプリケーション

以下を `gateway.yaml` として保存し、適用してください。Gateway 名は、上で作成した `my-network` と一致している必要があります。

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: lattice-demo
---
apiVersion: gateway.networking.k8s.io/v1
kind: GatewayClass
metadata:
  name: amazon-vpc-lattice
spec:
  controllerName: application-networking.k8s.aws/gateway-api-controller
---
apiVersion: gateway.networking.k8s.io/v1
kind: Gateway
metadata:
  name: my-network
  namespace: lattice-demo
spec:
  gatewayClassName: amazon-vpc-lattice
  listeners:
  - name: https
    protocol: HTTPS
    port: 443
    tls:
      mode: Terminate
      certificateRefs:
      - name: unused
```

`certificateRefs: [{name: unused}]` は、このコントローラーのドキュメントに記載された設定に従っています。Gateway API の TLS 設定を満たすためのものですが、このコントローラーはここにある Kubernetes TLS Secret を読み取りません。カスタムホスト名を指定しない場合、Lattice が生成したドメインに対する証明書を提供します。これは**コントローラー固有**の設定であり、汎用的に使える証明書管理手順ではありません。

次の内容を `stable.yaml` として保存してください。`containerPort` を宣言するだけでは実現しない、NGINX の 8080 での実際のリッスンと `/health` の提供も設定しています。

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: service-stable
  namespace: lattice-demo
data:
  nginx.conf: |
    worker_processes 1;
    pid /tmp/nginx.pid;
    error_log stderr notice;
    events { worker_connections 1024; }
    http {
        access_log /dev/stdout;
        default_type application/json;
        client_body_temp_path /tmp/client_temp;
        proxy_temp_path /tmp/proxy_temp;
        fastcgi_temp_path /tmp/fastcgi_temp;
        uwsgi_temp_path /tmp/uwsgi_temp;
        scgi_temp_path /tmp/scgi_temp;
        server {
            listen 8080;
            location = /health { return 200 '{"status":"ok"}\n'; }
            location = /api { return 200 '{"version":"stable"}\n'; }
            location /api/ { return 200 '{"version":"stable"}\n'; }
            location / { return 404 '{"error":"not found"}\n'; }
        }
    }
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-stable
  namespace: lattice-demo
spec:
  replicas: 2
  selector:
    matchLabels: &id001
      app: lattice-demo
      version: stable
  template:
    metadata:
      labels: *id001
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
      - name: app
        image: nginx:1.30.6-alpine@sha256:970364228b1e4f932abc22d321932816782cca8a20b85a77552a7cfe9acfb3b5
        command:
        - nginx
        args:
        - -c
        - /etc/lattice/nginx.conf
        - -g
        - daemon off;
        ports:
        - name: http
          containerPort: 8080
        readinessProbe:
          httpGet:
            path: /health
            port: http
          periodSeconds: 5
        resources:
          requests:
            cpu: 50m
            memory: 32Mi
          limits:
            cpu: 250m
            memory: 64Mi
        securityContext:
          allowPrivilegeEscalation: false
          readOnlyRootFilesystem: true
          capabilities:
            drop:
            - ALL
        volumeMounts:
        - name: config
          mountPath: /etc/lattice
          readOnly: true
        - name: tmp
          mountPath: /tmp
      volumes:
      - name: config
        configMap:
          name: service-stable
      - name: tmp
        emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: service-stable
  namespace: lattice-demo
spec:
  selector:
    app: lattice-demo
    version: stable
  ports:
  - name: http
    port: 8080
    targetPort: http
```

同じ 3 つのオブジェクトを使って `canary.yaml` を作成し、すべての `service-stable` の名前を `service-canary` に変更してください。selector と template の `version: stable` ラベルを両方とも `version: canary` に変更し、JSON レスポンスの値 `"stable"` を `"canary"` に変更します。`app: lattice-demo`、ポート、ヘルスエンドポイントはそのままにしてください。両方のファイルを `lattice-demo` に適用します。固定したイメージには Linux AMD64 と ARM64 の各バリアントがあります。リソースリクエストとレプリカ数は説明用の設定であり、本番環境での測定値ではありません。

以下の `TargetGroupPolicy` を保存して適用してください。`service-canary` を対象とする同等の `canary-health` ポリシーも作成します。

```yaml
apiVersion: application-networking.k8s.aws/v1alpha1
kind: TargetGroupPolicy
metadata:
  name: stable-health
  namespace: lattice-demo
spec:
  targetRef:
    group: ''
    kind: Service
    name: service-stable
  protocol: HTTP
  protocolVersion: HTTP1
  healthCheck:
    enabled: true
    protocol: HTTP
    protocolVersion: HTTP1
    port: 8080
    path: /health
    intervalSeconds: 30
    timeoutSeconds: 5
    healthyThresholdCount: 2
    unhealthyThresholdCount: 2
    statusMatch: '200'
```

CRD では `intervalSeconds`、`timeoutSeconds`、`statusMatch` を使います。後述の AWS CLI では別のフィールド名を使います。プロトコル／バージョンを変更するとターゲットグループが置き換えられることがあります。ポリシーを削除すると、HTTP/HTTP1 のデフォルト動作を含め、その設定は元に戻ります。

## サービス管理

### HTTPRoute によるサービスの作成

次の内容を `api-route.yaml` として保存してください。また、以下の IAMAuthPolicy を `api-iam.yaml` として保存してください。アプリケーションとヘルスポリシーを適用した後、ルートと認証ポリシーを適用します。調整処理によってルートのサービスが作成され、保護される間も、ネットワークレベルの `AWS_IAM` ポリシーを有効にしておいてください。

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: api
  namespace: lattice-demo
spec:
  parentRefs:
  - name: my-network
    sectionName: https
  rules:
  - matches:
    - path:
        type: PathPrefix
        value: /api
    backendRefs:
    - name: service-stable
      port: 8080
      weight: 90
    - name: service-canary
      port: 8080
      weight: 10
```

```yaml
apiVersion: application-networking.k8s.aws/v1alpha1
kind: IAMAuthPolicy
metadata:
  name: api-caller
  namespace: lattice-demo
spec:
  targetRef:
    group: gateway.networking.k8s.io
    kind: HTTPRoute
    name: api
  policy: '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"AWS":"arn:aws:iam::123456789012:role/MyAppRole"},"Action":"vpc-lattice-svcs:Invoke","Resource":"*","Condition":{"StringLike":{"vpc-lattice-svcs:RequestPath":["/api","/api/*"]}}}]}'
```

`spec.policy` は JSON の**文字列**です。この CRD によって対象サービスで `AWS_IAM` が有効になります。認証タイプのアノテーションやポリシーを含む ConfigMap で代用することはできません。`Gateway` を対象とするポリシーはネットワークのポリシーを管理するため、この例のように外部管理されているネットワークポリシーと競合させてはいけません。

`Accepted`／`ResolvedRefs` とポリシーのステータス、関連する AWS リソースの状態、バックエンドの準備状況を確認してください。`kubectl apply` が成功しても、クラウド側の調整処理やログの配信が成功した証拠にはなりません。

```bash
kubectl -n lattice-demo get gateway my-network -o yaml
kubectl -n lattice-demo get httproute api -o yaml
kubectl -n lattice-demo get iamauthpolicy api-caller -o yaml
kubectl -n lattice-demo get endpointslices \
  -l kubernetes.io/service-name=service-stable
kubectl -n lattice-demo rollout status deployment/service-stable --timeout=120s
kubectl -n lattice-demo rollout status deployment/service-canary --timeout=120s

export SERVICE_DNS="$(kubectl -n lattice-demo get httproute api \
  -o jsonpath='{.metadata.annotations.application-networking\.k8s\.aws/lattice-assigned-domain-name}')"
test -n "$SERVICE_DNS"
# A caller inside the associated VPC, with MyAppRole credentials, runs:
lattice-client/bin/python lattice_get.py --region "$AWS_REGION" "https://${SERVICE_DNS}/api"
```

最後のコマンドを実行する前に、次のセクションの署名付きクライアントをセットアップしてください。**呼び出し元ロール**の認証情報を使って、認可されたネットワーク内から実行します。ワークステーションにも、AWS 認証情報に加えて適切なネットワーク経路が必要です。

### 署名付き HTTPS クライアント

次の内容を `lattice_get.py` として保存します。このスクリプトは AWS のデフォルト認証情報プロバイダーチェーンを使い、リクエストごとに認証情報を固定してから **`vpc-lattice-svcs`** 用に署名します。また、VPC Lattice で必要な **`UNSIGNED-PAYLOAD`** を設定します。TLS を検証し、古い署名のままリダイレクトを追跡することはなく、自動的にリクエストを再試行することもありません。

```python
import argparse
import ssl
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener

from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
from botocore.exceptions import BotoCoreError
from botocore.session import Session


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def signed_request(url: str, region: str, credentials) -> Request:
    parts = urlsplit(url)
    if (parts.scheme != "https" or not parts.hostname or parts.username
            or parts.password or parts.fragment):
        raise ValueError("Use an HTTPS URL without user info or a fragment")
    request = AWSRequest(method="GET", url=url, headers={
        "x-amz-content-sha256": "UNSIGNED-PAYLOAD",
    })
    request.context["payload_signing_enabled"] = False
    SigV4Auth(credentials, "vpc-lattice-svcs", region).add_auth(request)
    return Request(url, method="GET", headers=dict(request.headers.items()))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--region", required=True)
    parser.add_argument("url")
    args = parser.parse_args()
    try:
        provider = Session().get_credentials()
        if provider is None:
            raise ValueError("No AWS credentials available")
        request = signed_request(args.url, args.region, provider.get_frozen_credentials())
        opener = build_opener(NoRedirect(), HTTPSHandler(context=ssl.create_default_context()))
        with opener.open(request, timeout=10) as response:
            print(response.status)
            print(response.read(1048576).decode("utf-8", errors="replace"))
        return 0
    except HTTPError as exc:
        print(f"HTTP {exc.code}; check the policy and access logs", file=sys.stderr)
    except (URLError, BotoCoreError, ValueError) as exc:
        print(f"Request failed: {type(exc).__name__}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
```

```bash
python3.12 -m venv lattice-client
lattice-client/bin/python -m pip install 'botocore==1.43.93'
lattice-client/bin/python lattice_get.py --region "$AWS_REGION" "https://${SERVICE_DNS}/api"
```

この GET 専用の例は、Python 3.12 と botocore 1.43.93 で確認しています。ワークロードでは、設定済みの Pod Identity または IRSA の認証情報を使用してください。静的な認証情報や署名済みヘッダーをマニフェスト、ログ、サポートチケットにコピーしないでください。VPC Lattice は SigV4A もサポートしています。この例ではリージョナル SigV4 を使用します。

### AWS API による直接管理

以下は、独立して管理するリソース向けの**代替手段**です。HTTP を 8080 で提供し、`/health` に応答する、到達可能で安定したバックエンド IP を使ってください。一時的な Pod IP を使う場合は、置き換えを追跡するコントローラーが必要です。HTTPRoute が所有するサービスを手動で変更しても、コントローラーがその変更を維持すると期待しないでください。

```bash
# Separate API-managed example; do not use for controller-managed resources.
export TARGET_IP=10.0.1.25
export TARGET_GROUP_ID="$(aws vpc-lattice create-target-group \
  --name api-manual --type IP \
  --config "{\"port\":8080,\"protocol\":\"HTTP\",\"protocolVersion\":\"HTTP1\",\"vpcIdentifier\":\"${VPC_ID}\"}" \
  --query id --output text)"
aws vpc-lattice register-targets --target-group-identifier "$TARGET_GROUP_ID" \
  --targets "id=$TARGET_IP,port=8080"
export SERVICE_ID="$(aws vpc-lattice create-service \
  --name api-manual --auth-type AWS_IAM --query id --output text)"
aws vpc-lattice put-auth-policy --resource-identifier "$SERVICE_ID" \
  --policy file://api-auth-policy.compact.json
export LISTENER_ID="$(aws vpc-lattice create-listener \
  --service-identifier "$SERVICE_ID" --name https --protocol HTTPS --port 443 \
  --default-action "{\"forward\":{\"targetGroups\":[{\"targetGroupIdentifier\":\"${TARGET_GROUP_ID}\",\"weight\":1}]}}" \
  --query id --output text)"
aws vpc-lattice create-service-network-service-association \
  --service-identifier "$SERVICE_ID" --service-network-identifier "$SERVICE_NETWORK_ID"
aws vpc-lattice list-targets --target-group-identifier "$TARGET_GROUP_ID"
aws vpc-lattice get-service --service-identifier "$SERVICE_ID" --query dnsEntry
```

検出した HTTPS ドメインにリクエストする前に、ターゲットが正常で関連付けがアクティブになるまで待ってください。この例ではカスタムドメインではなく、生成されたドメインに対する AWS 管理の証明書を使います。

### サービスの更新と削除

Kubernetes が所有するリソースについては、Route、バックエンドのワークロード、またはポリシーのマニフェストを変更して、調整が反映されたことを確認してください。API が所有するリソースについては、対応する更新 API を使い、変更後の状態を確認してください。アカウント内で最初に見つかったサービスを選ぶのではなく、レスポンスからリソース ID を取得してください。

削除する前に、すべてのコンシューマー、ネットワークの関連付け、リスナー／ルール、ターゲットグループの参照、所有権を特定してください。特定のルート／サービスの関連付けとサービスリソースを依存関係の順に削除し、その後、未使用のターゲットグループを削除します。共有 Gateway／ネットワークは、他の名前空間やアカウントに影響する可能性があります。ファイナライザーとクラウド側のクリーンアップが完了するまでコントローラーを維持し、一括削除は使わないでください。

**IAMAuthPolicy を削除すると、ポリシーをデタッチする前に、対象の IAM 認証が無効（`NONE`）になります。アクセスを拒否したり**、認可を安全にロールバックしたりする方法ではありません。サービスを削除する間も制限的なポリシーを維持し、残っているネットワーク／サービスの制御を確認してください。

## ルーティングとトラフィック管理

### パスとヘッダーによるマッチング

上記のルートは `/api` とそのパス階層に一致します。明示的なヘッダーベースのカナリアルールを追加するには、**同じ** HTTPRoute を次の内容に置き換えてください。

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: api
  namespace: lattice-demo
spec:
  parentRefs:
  - name: my-network
    sectionName: https
  rules:
  - matches:
    - path:
        type: PathPrefix
        value: /api
      headers:
      - name: x-version
        value: canary
    backendRefs:
    - name: service-canary
      port: 8080
      weight: 1
  - matches:
    - path:
        type: PathPrefix
        value: /api
    backendRefs:
    - name: service-stable
      port: 8080
      weight: 90
    - name: service-canary
      port: 8080
      weight: 10
```

コントローラーのドキュメントによると、パスのマッチングは大文字と小文字を区別せず、1 つのルールに指定できるメソッドマッチは 1 つ、ヘッダーマッチは最大 5 つで、クエリパラメーターによるマッチングには対応していません。すべての Gateway API フィルターやマッチングが実装されていると想定しないでください。別の HTTPRoute を作成すると、最初のサービスにルールが自動的に追加されるのではなく、別の Lattice サービス／ドメインが作成されます。

### 重み付けルーティング

`backendRefs.weight: 90` と `10` は、重み付けルーティング用のネイティブな Gateway API 設定であり、重み付けルーティング用のアノテーションは不要です。これらの値が表すのは相対的な分配であって、10 件のリクエストに対する厳密な結果ではありません。カナリアの重みを増やす前に、適切なサンプル数を使って両バージョンのエンドポイント、ヘルス、エラー、レイテンシーを確認してください。

独立して管理する AWS リソースの場合は、次のようにします。

```bash
# TG_STABLE and TG_CANARY are existing target groups managed by this API workflow.
aws vpc-lattice create-rule --service-identifier "$SERVICE_ID" \
  --listener-identifier "$LISTENER_ID" --name api-canary --priority 10 \
  --match '{"httpMatch":{"pathMatch":{"match":{"prefix":"/api"},"caseSensitive":false}}}' \
  --action "{\"forward\":{\"targetGroups\":[{\"targetGroupIdentifier\":\"${TG_STABLE}\",\"weight\":90},{\"targetGroupIdentifier\":\"${TG_CANARY}\",\"weight\":10}]}}"
```

CLI のプレフィックスマッチングは字句的な前方一致です。Kubernetes の `PathPrefix` のセマンティクスとは別に、境界の動作を確認してください。ルーティングのマッチ条件は認可境界ではありません。パスルーティングのテストを、正規化されたパスやエンコードされたパスのすべてのパターンが IAM ポリシーの対象になる証拠として使わないでください。

### ヘルスチェック

Kubernetes の例では `TargetGroupPolicy` を使います。同等の API 更新は次のとおりです。

```bash
aws vpc-lattice update-target-group --target-group-identifier "$TARGET_GROUP_ID" \
  --health-check '{"enabled":true,"protocol":"HTTP","protocolVersion":"HTTP1","port":8080,"path":"/health","healthCheckIntervalSeconds":30,"healthCheckTimeoutSeconds":5,"healthyThresholdCount":2,"unhealthyThresholdCount":2,"matcher":{"httpCode":"200"}}'
```

ヘルスチェックは、しきい値に基づいて準備状態を評価するものです。可用性やダウンタイムがゼロであることを保証するものではありません。HTTP1 ターゲットグループではデフォルトで有効ですが、HTTP2 では明示的な検討が必要です。gRPC ターゲットは HTTP1／HTTP2 のヘルスチェックを使います。Lambda／ALB のターゲットタイプではヘルスチェックの動作が異なります。Pod の例をすべてのターゲットに適用せず、最新のターゲットタイプのドキュメントを確認してください。

## セキュリティと認証

### 認証ポリシーと呼び出し元の権限

`put-auth-policy`／`get-auth-policy` は呼び出し認可を管理します。`put-resource-policy` は別の管理／共有 API です。呼び出し元には **`vpc-lattice-svcs:Invoke`** アクションを使用してください。

ネットワークとサービスの両方が `AWS_IAM` を使う場合、呼び出し元の ID ポリシーと、適用される**両方の**認証ポリシーでアクセスを許可する必要があります。明示的な Deny が優先されます。あるリソースの `NONE` によって、別のリソースの IAM 要件が取り消されることはありません。Kubernetes の ClusterIP／Pod IP へ直接送信されるトラフィックは Lattice の認証を迂回するため、適切なネットワーク制御とアプリケーション制御で保護してください。

`StringEquals` は `/api/*` をワイルドカードとして解釈しません。この例では `StringLike` を使い、`/api` と `/api/*` の両方を含めています。IAM の条件マッチングとアプリケーションのパス正規化は、コントローラーのルーティングと異なる場合があります。管理機能には、管理者ロールに制限した専用サービスを使用し、アプリケーション認可も維持してください。広範な Allow を追加して、パスのワイルドカードがすべての別名を保護すると想定しないでください。

### アカウント間アクセス

RAM 共有によって、共有されたエンティティとの関連付けが可能になります。ただし、それだけでアプリケーション呼び出しが許可されるわけではありません。ネットワーク／サービスの認証ポリシー、呼び出し元の権限、関連付け用セキュリティグループ、ネットワーク経路も、引き続きリクエストを許可する必要があります。

```bash
# Owner account: choose a verified account ID or the actual Organizations ARN.
export CONSUMER_ACCOUNT_ID=111122223333
aws ram create-resource-share --name lattice-network-share \
  --resource-arns "$SERVICE_NETWORK_ARN" --principals "$CONSUMER_ACCOUNT_ID"

# Consumer account: inspect invitations only when the sharing mode requires one.
aws ram get-resource-share-invitations
# After verifying the owner, resources, and intended permissions:
aws ram accept-resource-share-invitation \
  --resource-share-invitation-arn "$VERIFIED_INVITATION_ARN"

# Run with consumer credentials and that account's VPC/security group values.
aws vpc-lattice create-service-network-vpc-association \
  --service-network-identifier "$SERVICE_NETWORK_ARN" \
  --vpc-identifier "$CONSUMER_VPC_ID" \
  --security-group-ids "$CONSUMER_ASSOCIATION_SG_ID"
```

Organizations で共有を有効にしている場合、組織内のコンシューマーは招待なしでアクセスできます。他のサポート対象の共有形態では、招待の承諾が必要です。組織または OU と共有する場合は、メンバーアカウント ID から組み立てるのではなく、管理アカウント識別子を含む、Organizations の**実際の ARN**を使ってください。

所有者は、サービス、ネットワーク、リソース設定を共有できますが、個々の IAM ロールを RAM コンシューマーとして共有することはできません。共有を停止しても新しい関連付けができなくなるだけで、**既存の関連付けは削除されません**。アクセスを取り消す際は、既存の関連付けを明示的に確認してください。

### 2026年11月の更新: 共有サブネット内のリソースゲートウェイと編集可能になったプライベート DNS

VPC Lattice ユーザーガイドの[ドキュメント履歴](https://docs.aws.amazon.com/vpc-lattice/latest/ug/doc-history.html)には、リソースアクセスモデルに関する以下の変更が記録されています。

- **共有 VPC サブネット内のリソースゲートウェイ（2026年11月10日）。** サブネットを共有されている参加者アカウントは、そのサブネット内にリソースゲートウェイを作成できます。また、そのゲートウェイのリソース設定を作成できるのはゲートウェイの所有者だけです。参加者は、自身が所有するセキュリティグループを少なくとも 1 つ指定する必要があります。VPC のデフォルトセキュリティグループと共有セキュリティグループは拒否されます。IP と CIDR のターゲットは、その参加者と共有されたサブネット内になければなりません（各 CIDR は 1 つのサブネット内に収まる必要があります）。ARN で指定する RDS ターゲットはゲートウェイ所有者のアカウント内になければならず、共有サブネット外のリソースへはドメイン名ターゲット経由で到達します。VPC の所有者はこれらのゲートウェイを表示または変更できません。VPC あたりのリソースゲートウェイのクォータは VPC 所有者のアカウントでカウントされ、引き上げを申請できるのもそのアカウントだけです。
- **作成後のプライベート DNS 設定（2026年11月17日）。** リソース VPC エンドポイント、サービスネットワーク VPC エンドポイント、サービスネットワーク VPC 関連付けでは、作成後にプライベート DNS の有効／無効を切り替え、プライベート DNS の優先設定と指定ドメインを変更できるようになりました。関連付けには、`--private-dns-enabled` または `--no-private-dns-enabled` と `--dns-options` を指定して `aws vpc-lattice update-service-network-vpc-association` を使います。`--dns-options` を指定する場合は、維持したいオプションをすべて含めてください。省略したオプションはデフォルトにリセットされます。プライベート DNS を無効にすると、その後に接続されたリソース設定に影響します。既存のレコードは、リソース設定が切断されるか、関連付けが削除されるまで残ります。リソースゲートウェイの Resource Config DNS Resolution 設定も、作成後に変更できます。
- **ネットワーク所有者の設定が優先される。** サービスネットワークのリソース関連付けにあるプライベート DNS 設定は、サービスネットワークエンドポイントまたは VPC 関連付けにある設定を上書きします。所有者が無効のままにすると、接続先の VPC において、そのリソース設定用のプライベートホストゾーンは VPC Lattice によってプロビジョニングされません（2026年11月26日にガイドで明確化）。

### TLS とカスタムドメイン

サンプルの Gateway が公開するのは HTTPS のみです。カスタムホスト名を使う場合は、そのホスト名を使ってサービスを作成し、一致する ACM 証明書を取得して、DNS を実際に割り当てられたドメインに設定してください。1 つのサービスでサポートされるカスタムドメインは 1 つだけであり、サービス作成後に変更することはできません。

コントローラーでは、HTTPRoute の `spec.hostnames` と、Gateway リスナーの `tls.options["application-networking.k8s.aws/certificate-arn"]` を設定するか、ドキュメントに記載された ACM の検出機能を使ってください。秘密鍵をアノテーションに入れないでください。ExternalDNS による自動化には、ExternalDNS コントローラー、その権限、DNSEndpoint CRD も必要です。ホスト名を設定しただけでは、DNS レコードが存在する証拠にはなりません。

```bash
# For an API-managed service created with the required custom domain name:
aws vpc-lattice update-service --service-identifier "$SERVICE_ID" \
  --certificate-arn "$ACM_CERTIFICATE_ARN"
# Create an HTTPS listener separately if the service does not already have one.
# create-listener uses --protocol HTTPS; there is no --tls mode=STRICT option.
```

クライアント向け HTTPS とバックエンド TLS は別のものです。バックエンドの `TargetGroupPolicy` で `protocol: HTTPS` を指定する場合は、バックエンド自体が TLS に対応し、互換性のある HTTPS ヘルスチェックも必要です。VPC Lattice は**バックエンド証明書を検証しません**。したがって、接続は暗号化されますが、バックエンド証明書の ID は認証されません。それが意図した設計であれば、別個の TLSRoute／TLS パススルーモデルを使い、その機能上の制限も確認してください。

## モニタリングとログ記録

### CloudWatch メトリクス、ダッシュボード、アラーム

サービスメトリクスは **`AWS/VpcLattice`** 名前空間を使います。

| メトリクス | 意味／統計 |
|---|---|
| `TotalRequestCount` | リクエスト数。`Sum` |
| `HTTPCode_4XX_Count` | 4xx レスポンス数。`Sum` |
| `HTTPCode_5XX_Count` | 5xx レスポンス数。`Sum` |
| `RequestTime` | リクエスト所要時間。単位は**ミリ秒**。平均または適切なパーセンタイル |

サービスメトリクスでは `Service` ディメンションが使われ、`AvailabilityZone` を追加することもできます。ターゲットグループのメトリクスでは `TargetGroup` が使われます。`ServiceName=my-service` のような名前は、これらのメトリクスを識別するものではありません。実際のディメンション値／セットを調べてください。

```bash
aws cloudwatch list-metrics --namespace AWS/VpcLattice \
  --metric-name HTTPCode_5XX_Count --dimensions Name=Service > metrics.json
python3 - <<'PY'
import json
for metric in json.load(open("metrics.json"))["Metrics"]:
    print(json.dumps(metric["Dimensions"]))
PY
```

トラフィックによってメトリクスが生成されたら、対象サービスの**サービス全体**を表すディメンション配列を選び、`service-dimensions.json` として保存してください。最初の結果を適当に選んだり、AZ 単位のメトリクスと集計値を混在させたりしないでください。識別子が監視対象のサービスに一致していることを確認してください。次のコードで `dashboard.json` を作成します。

```python
import json
import os

dimensions = json.load(open("service-dimensions.json"))
if {d["Name"] for d in dimensions} != {"Service"}:
    raise ValueError("Select the service-wide metric, without AvailabilityZone")
pairs = [item for d in dimensions for item in (d["Name"], d["Value"])]
dashboard = {"widgets": [{
    "type": "metric", "width": 12, "height": 6,
    "properties": {
        "title": "VPC Lattice requests and errors",
        "region": os.environ["AWS_REGION"], "period": 60, "stat": "Sum",
        "metrics": [["AWS/VpcLattice", name, *pairs] for name in
                    ("TotalRequestCount", "HTTPCode_4XX_Count", "HTTPCode_5XX_Count")],
    },
}]}
with open("dashboard.json", "w") as output:
    json.dump(dashboard, output)
```

```bash
aws cloudwatch put-dashboard --dashboard-name VPCLattice \
  --dashboard-body file://dashboard.json
aws cloudwatch put-metric-alarm --alarm-name LatticeApi5xx \
  --namespace AWS/VpcLattice --metric-name HTTPCode_5XX_Count \
  --dimensions file://service-dimensions.json \
  --statistic Sum --period 60 --evaluation-periods 3 --datapoints-to-alarm 2 \
  --threshold 5 --comparison-operator GreaterThanThreshold \
  --treat-missing-data missing
```

このアラームが示すのは、**3 期間中 2 期間で、1 分あたり 5xx が 5 件を超えたこと**であり、エラー率 5% ではありません。通知が必要な場合は、レビュー済みのアラームアクションを別途設定してください。欠落データの扱いを明示しているのは、トラフィックが発生してからメトリクスが公開されるためです。NoData を暗黙に正常の証拠として扱ってはいけません。ダッシュボードとアラームの設定は例であり、特定のワークロード向け SLO ではありません。

### 2026年11月の更新: VPC リソースの CloudWatch メトリクス

[2026年11月20日の発表](https://aws.amazon.com/about-aws/whats-new/2026/11/vpc-lattice-cloudwatch-metrics/)によると、VPC Lattice はリソースアクセスログで主に確認できていたリソースアクセスモデル経由の TCP トラフィックについて、新たに CloudWatch メトリクスを公開します。メトリクスでは、上記のサービスメトリクスと同じ `AWS/VpcLattice` 名前空間を使いますが、ディメンションは異なります。

- **リソース所有者。** リソースゲートウェイを所有するアカウントには、`BytesProcessed`、`NewFlows`、`ActiveFlows`、`PacketsDropped`、`PortAllocationErrors` が送られます。共有サブネット内のゲートウェイの場合、そのアカウントは VPC 所有者ではなく参加者アカウントです。ディメンションセットは `Resource Gateway Id`、`Resource Configuration Id`、`Service Network Resource Association Id`、`VPC Endpoint Association Id` で、それぞれに `AvailabilityZone` を追加できます。異なるセットのディメンションは組み合わせられません。
- **コンシューマー。** リソース VPC エンドポイント、サービスネットワーク VPC エンドポイント、またはサービスネットワーク VPC 関連付けを所有するアカウントには、`BytesProcessed`、`NewFlows`、`ActiveFlows`、`PacketsDropped` が送られます。ディメンションは `VPC Endpoint Id` または `Service Network VPC Association Id` で、それぞれに `AvailabilityZone` を追加できます。新しいフローがゼロに減ったときや、パケットドロップが増加したときのアラームが発表で提案されています。サービスネットワークの所有者には、いずれのセットも送られません。
- **解釈。** 上記のアラームと同様、これらのリソースメトリクスは、トラフィックがある 1 分間の期間にのみ報告されます。欠落データの扱いを慎重に選んでください。発表では、`PortAllocationErrors` が発生する理由として ENI あたりの IPv4 アドレスを増やす必要があることが示されています。ユーザーガイドのメトリクスリファレンスでは、値の上昇は通常、リソースゲートウェイで ENI あたりの IPv4 アドレスを増やすか、Availability Zone を追加する必要があることを示し、既存のゲートウェイではどちらも変更できないと記載されています。必要な設定で新しいゲートウェイを作成し、そのゲートウェイ上にリソース設定を再作成してください。

メトリクスは、VPC Lattice が利用可能なすべてのリージョンで使用できます。

### アクセスログ

CloudWatch Logs では、既存の送信先を使うか、保持期間を設定した専用ロググループを作成してください。

```bash
export LOG_GROUP=/aws/vendedlogs/vpc-lattice/api
aws logs create-log-group --log-group-name "$LOG_GROUP"
aws logs put-retention-policy --log-group-name "$LOG_GROUP" --retention-in-days 30
export LOG_DESTINATION_ARN="arn:aws:logs:${AWS_REGION}:${AWS_ACCOUNT_ID}:log-group:${LOG_GROUP}:*"

# API-managed service only; for an HTTPRoute use AccessLogPolicy below instead.
aws vpc-lattice create-access-log-subscription \
  --resource-identifier "$SERVICE_ID" --destination-arn "$LOG_DESTINATION_ARN"
```

セットアップ用プリンシパルにも、ドキュメントに記載されたログ配信権限が必要です。セットアップ用プリンシパルに必要な権限があれば、AWS がログリソースポリシーを作成／更新できます。そうでない場合は、あらかじめ設定してください。`delivery.logs.amazonaws.com` の権限と、ソースアカウント／ソース ARN の条件を確認してください。

Kubernetes が管理するルートでは、競合する CLI 作成のサブスクリプションの**代わりに**、次の設定を使ってください。

```yaml
apiVersion: application-networking.k8s.aws/v1alpha1
kind: AccessLogPolicy
metadata:
  name: api-logs
  namespace: lattice-demo
spec:
  targetRef:
    group: gateway.networking.k8s.io
    kind: HTTPRoute
    name: api
  destinationArn: arn:aws:logs:us-west-2:123456789012:log-group:/aws/vendedlogs/vpc-lattice/api:*
```

ARN を置き換え、ポリシーのステータスと、実際にイベントが配信されたことの両方を確認してください。ポリシーは Gateway を対象にネットワークログを取得することも、Route を対象にサービスログを取得することもできます。対象ごとに、サポートされる送信先タイプにつき送信先を 1 つ設定できます。

S3 を使う場合は、パブリックアクセスブロック、暗号化、保持／ライフサイクルルール、適切な配信権限が設定された、レビュー済みの送信先バケットを使ってください。

```bash
# Existing reviewed destination bucket; no policy is overwritten by this snippet.
aws vpc-lattice create-access-log-subscription \
  --resource-identifier "$SERVICE_ID" --destination-arn "$LOG_BUCKET_ARN"
```

S3 への配信では、`delivery.logs.amazonaws.com` に対する、ドキュメントに記載された `s3:GetBucketAcl` と `s3:PutObject` の権限、配信プレフィックス、`aws:SourceAccount` と `aws:SourceArn` の条件が必要です。既存のポリシーは上書きせずにマージしてください。SSE-KMS を使う場合は、サポートされるカスタマー管理キーと、そのキーに対する配信キーポリシーが必要です。`--destination-name` はアクセスログサブスクリプションのパラメーターではありません。

### ログ分析とトレース

HTTP サービスのアクセスログには、`sourceIpPort`、`requestMethod`、`requestPath`、`responseCode`、`durationMS`、`callerPrincipal`、`authDeniedReason` などのフィールドが含まれます。リソース／TCP ログでは別のスキーマを使います。

```bash
END_TIME="$(python3 -c 'import time; print(int(time.time()))')"
START_TIME="$((END_TIME - 3600))"
QUERY_ID="$(aws logs start-query --log-group-name "$LOG_GROUP" \
  --start-time "$START_TIME" --end-time "$END_TIME" \
  --query-string 'fields @timestamp, sourceIpPort, requestMethod, requestPath, responseCode, durationMS, callerPrincipal, authDeniedReason | filter responseCode >= 400 | sort @timestamp desc | limit 100' \
  --query queryId --output text)"
aws logs get-query-results --query-id "$QUERY_ID"
# Repeat get-query-results until Complete; Failed/Cancelled/Timeout are errors.
```

VPC Lattice には、アプリケーションを X-Ray 用に自動計装する `update-service --tracing-config` オプションも、コントローラーのアノテーションもありません。OpenTelemetry／ADOT または適切なトレース SDK を使ってアプリケーションを計装し、トレースコンテキストを伝播させ、エクスポート／サンプリングを設定してください。アプリケーショントレースをアクセスログやリクエスト ID と関連付けてください。クライアントが指定したリクエスト ID は、認証済みの ID ではありません。

## ベストプラクティス

- **設計と所有権:** わかりやすいネットワーク／サービス名と環境境界を使ってください。名前空間をまたぐ同名 Gateway、共有ネットワークのコンシューマー、クォータ、各ポリシーと関連付けの所有者を考慮してください。
- **デプロイ:** stable と canary のバックエンドを個別に選択できる状態にしてください。重みを変更する前に、エンドポイント、ターゲットのヘルス、認可を確認してください。ロールバック条件を記録し、最後に確認された設定を保持してください。
- **パフォーマンス:** 上限を設定したタイムアウトと適切な接続再利用を使ってください。ヘルスエンドポイントは軽量かつ意味のあるものにしてください。アプリケーションのセマンティクスが許す場合に限り、キャッシュやバッチ処理を使ってください。キャッシュを有効にしただけで、プライベート Lattice サービスが CDN オリジンになるわけではありません。
- **セキュリティ:** 管理用ロールと呼び出し元ロールを分け、認証情報をマニフェストに含めないでください。許可されるロールと拒否されるロール、ルートパスとサブパス、バックエンドへの直接アクセス、TLS の動作をテストしてください。トラフィックを拒否する目的で IAM ポリシー CRD を削除しないでください。
- **可観測性:** リクエスト数、エラー数／率、レイテンシー、ターゲットのヘルス、テレメトリの欠落をそれぞれ別に監視してください。必要な期間アクセスログを保持し、アプリケーショントレースを明示的に計装してください。
- **コスト:** 選択したモデルについて、現在のリージョン別サービス／リソース料金、リクエスト料金、データ処理料金、エンドポイント料金、ログ料金を確認してください。タグを使用し、未使用であることを確認したリソースだけを削除してください。バックエンドのオートスケーリングは、マネージド Lattice データプレーンとは別にサイズを決めてください。

## トラブルシューティング

コントローラーのアノテーション／ステータスと AWS インベントリから識別子を取得してください。直接 API を使う例の `$SERVICE_ID` が、Kubernetes Route のサービス ID と同じだと想定しないでください。

```bash
aws vpc-lattice list-service-network-vpc-associations \
  --service-network-identifier "$SERVICE_NETWORK_ID"
aws vpc-lattice list-service-network-service-associations \
  --service-network-identifier "$SERVICE_NETWORK_ID"
aws vpc-lattice get-service --service-identifier "$SERVICE_ID"
aws vpc-lattice get-auth-policy --resource-identifier "$SERVICE_NETWORK_ID"
aws vpc-lattice get-auth-policy --resource-identifier "$SERVICE_ID"
aws vpc-lattice list-listeners --service-identifier "$SERVICE_ID"
aws vpc-lattice list-rules --service-identifier "$SERVICE_ID" \
  --listener-identifier "$LISTENER_ID"
aws vpc-lattice get-target-group --target-group-identifier "$TARGET_GROUP_ID"
aws vpc-lattice list-targets --target-group-identifier "$TARGET_GROUP_ID"
```

| 症状 | 確認事項 |
|---|---|
| DNS／接続の失敗 | 実際に割り当てられた DNS、クライアントの VPC 関連付けまたはエンドポイント経路、関連付けの状態、SG、NACL、Pod への到達性 |
| 403／認証エラー | 呼び出し元ロール、認証情報の有効期限と署名リージョン／サービス、`UNSIGNED-PAYLOAD`、両方の認証レイヤー、ポリシーの伝播、拒否理由を示すログフィールド |
| ルートまたはバージョンの誤り | Route の条件、リスナー／ルールの優先順位とマッチ条件、ターゲットグループのメンバー、重み、Route ごとの異なるドメイン |
| ターゲットが異常 | 実際のリッスンポート、`/health`、HTTP と HTTPS の違い、準備状態、SG、ターゲットタイプ、ヘルスチェックのしきい値 |
| ログ／メトリクスがない | 送信先の権限と配信状態、正しいメトリクスディメンション、初回トラフィック、保持期間、クエリの状態 |
| コントローラーの調整処理が失敗 | `manager` のログ、IAM ロール、EndpointSlices、CRD バージョンの互換性、Webhook とリーダー選出の状態 |

GNU 専用の `date -d` に依存せず、範囲を限定したメトリクスの取得期間を指定してください。

```bash
export METRIC_END="$(python3 -c 'from datetime import datetime,timezone; print(datetime.now(timezone.utc).isoformat())')"
export METRIC_START="$(python3 -c 'from datetime import datetime,timedelta,timezone; print((datetime.now(timezone.utc)-timedelta(hours=1)).isoformat())')"
aws cloudwatch get-metric-statistics --namespace AWS/VpcLattice \
  --metric-name HTTPCode_5XX_Count --dimensions file://service-dimensions.json \
  --start-time "$METRIC_START" --end-time "$METRIC_END" \
  --period 60 --statistics Sum
```

AWS サービスのインシデントについては、AWS Health と関連するアカウントイベントを確認してください。アカウント固有の API アクセスとサポート運用は、適用されるプランとエンドポイントによって異なります。サポートケースには、レビュー済みのリソース ID、時間範囲、障害の症状、機微情報を除去したログを含めてください。アカウントに適用される最新のサービス／カテゴリ／重要度の選択肢を使い、ハードコードされた `urgent` のケース作成コマンドを貼り付けないでください。

## 参考資料

- [VPC Lattice の概要](https://docs.aws.amazon.com/vpc-lattice/latest/ug/what-is-vpc-lattice.html)
- [サービスネットワークの関連付け](https://docs.aws.amazon.com/vpc-lattice/latest/ug/service-network-associations.html)
- [Controller v2.4.0 のインストール](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/guides/deploy.md)
- [Controller v2.1 のアップグレード要件](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/guides/upgrading-v2-0-x-to-v2-1-y.md)
- [Controller API リファレンス](https://github.com/aws/aws-application-networking-k8s/tree/v2.4.0/docs/api-types)
- [Controller の HTTPS とバックエンド TLS](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/guides/https.md)
- [VPC Lattice の認証ポリシー](https://docs.aws.amazon.com/vpc-lattice/latest/ug/auth-policies.html)
- [リクエストへの署名](https://docs.aws.amazon.com/vpc-lattice/latest/ug/sigv4-authenticated-requests.html)
- [エンティティの共有](https://docs.aws.amazon.com/vpc-lattice/latest/ug/sharing.html)
- [CloudWatch メトリクス](https://docs.aws.amazon.com/vpc-lattice/latest/ug/monitoring-cloudwatch.html)
- [アクセスログ](https://docs.aws.amazon.com/vpc-lattice/latest/ug/monitoring-access-logs.html)
- [CloudWatch Logs の配信権限](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/AWS-logs-infrastructure-CWL.html)
- [S3 の配信権限](https://docs.aws.amazon.com/AmazonCloudWatch/latest/logs/AWS-logs-infrastructure-S3.html)
- Controller のリリースノート: [v2.1.4](https://github.com/aws/aws-application-networking-k8s/releases/tag/v2.1.4)、[v2.2.0](https://github.com/aws/aws-application-networking-k8s/releases/tag/v2.2.0)、[v2.3.0](https://github.com/aws/aws-application-networking-k8s/releases/tag/v2.3.0)、[v2.4.0](https://github.com/aws/aws-application-networking-k8s/releases/tag/v2.4.0)（2026-12-19 閲覧）
- [Controller v2.4.0 の `go.mod`（Gateway API の依存関係）](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/go.mod)（2026-12-19 閲覧）
- [Controller の ReferenceGrant とアップグレードガイド](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/api-types/reference-grant.md)（2026-12-19 閲覧）
- [Controller の IAMAuthPolicy ステータス](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/api-types/iam-auth-policy.md)（2026-12-19 閲覧）
- [Controller の HTTPRoute アノテーション](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/api-types/http-route.md)（2026-12-19 閲覧）
- [Controller の VpcAssociationPolicy](https://github.com/aws/aws-application-networking-k8s/blob/v2.4.0/docs/api-types/vpc-association-policy.md)（2026-12-19 閲覧）
- [Gateway API のリリース](https://github.com/kubernetes-sigs/gateway-api/releases)（2026-12-19 閲覧）
- [VPC リソース向け VPC Lattice CloudWatch メトリクスの発表](https://aws.amazon.com/about-aws/whats-new/2026/11/vpc-lattice-cloudwatch-metrics/)（2026-12-19 閲覧）
- [VPC Lattice ユーザーガイドのドキュメント履歴](https://docs.aws.amazon.com/vpc-lattice/latest/ug/doc-history.html)（2026-12-19 閲覧）
- [リソースゲートウェイと共有サブネットに関する考慮事項](https://docs.aws.amazon.com/vpc-lattice/latest/ug/resource-gateway.html)および[PrivateLink ガイドのバージョン](https://docs.aws.amazon.com/vpc/latest/privatelink/resource-gateway.html)（2026-12-19 閲覧）

## クイズ

[VPC Lattice クイズ](../quizzes/networking/02-vpc-lattice-quiz.md)で理解度を確認してください。
