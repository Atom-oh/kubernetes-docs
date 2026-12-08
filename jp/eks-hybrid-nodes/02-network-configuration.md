# ネットワーク構成

> **サポート対象バージョン**: EKS 1.36 の例。AWS が保守する Cilium 1.18.3-0 を参照。互換性のあるホスト／カーネルが必要
> **最終更新日**: 2026年10月18日

ルーティング、DNS、TLS、認証情報、アプリケーションのトラフィックは、それぞれ個別に検証してください。これらの例は、モックした Terraform プロバイダーを含むローカルのスキーマとフィクスチャを使って確認しており、AWS リソース、ルーター、ファイアウォール、稼働中のクラスターには変更を加えていません。図はAWSの概念に基づくリポジトリ内の図解であり、この構成がAWSによって検証されたことを示すものではありません。

![ハイブリッドノードの前提条件と双方向ルーティング。](../.gitbook/assets/en-eks-hybrid-nodes-prereq-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-prereq-0.html)

**セキュリティチーム向け資料:** [ハイブリッドノードのネットワーク分離レビュー](11-network-separation-security.md)では、新たに必要となるコントロールプレーンからオンプレミスへの接続、エンドポイントの種類、権限とデータの境界、レビュー証跡について説明します。プライベート接続だけでコンプライアンスが確立するわけではありません。

## ネットワークアーキテクチャの概要

コントロールプレーン→ハイブリッドノードのトラフィックと、プライベートな Kubernetes API トラフィックは、クラスターの VPC ネットワーク経路を使用します。パブリック API エンドポイントへの kubelet トラフィックは、代わりに設定済みのパブリック経路を使用します。そのため、「すべてのトラフィックが常に VPC ENI を経由する」という説明は広すぎました。Direct Connect のパブリック VIF、プライベート接続、パブリックインターネット経路は、それぞれ異なる選択肢です。

EKS コントロールプレーンの ENI/IP は変更される場合があります。共有 VPC 内の `Amazon EKS*` ENI をすべてこのクラスターのものとみなすのではなく、実際のクラスターの所有関係と承認済みのコントロールプレーンのサブネット範囲を確認してください。

読み取り専用の診断を行う前に、アカウントと Kubernetes コンテキストを固定してください。

```bash
set -euo pipefail
: "${EXPECTED_ACCOUNT_ID:?Set the intended account}"
: "${AWS_REGION:?Set the cluster Region}"
: "${CLUSTER_NAME:?Set the reviewed cluster name}"
: "${KUBECONFIG:?Set the reviewed kubeconfig}"
export KUBECONFIG KUBE_CONTEXT="${KUBE_CONTEXT:-$CLUSTER_NAME}"
check_account() {
  local account
  account=$(aws sts get-caller-identity --region "$AWS_REGION" --query Account --output text) || return
  test "$account" = "$EXPECTED_ACCOUNT_ID" || { printf 'Account mismatch.\n' >&2; return 1; }
}
check_account
umask 077
export WORK_DIR
WORK_DIR=$(mktemp -d "$PWD/hybrid-network.XXXXXXXX")
aws eks describe-cluster --region "$AWS_REGION" --name "$CLUSTER_NAME" --output json \
  > "$WORK_DIR/cluster.json"
endpoint=$(kubectl --context "$KUBE_CONTEXT" config view --minify \
  -o jsonpath='{.clusters[0].cluster.server}')
jq -e --arg endpoint "$endpoint" '
  .cluster.status=="ACTIVE" and .cluster.endpoint==$endpoint and
  (.cluster.remoteNetworkConfig.remoteNodeNetworks|length)>0
' "$WORK_DIR/cluster.json" >/dev/null
printf 'Private diagnostics: %s\n' "$WORK_DIR"
```

## CIDR 範囲の要件

VPC および Kubernetes Service の CIDR とは別に、重複しない IPv4 **RFC1918 または CGNAT** のリモートノード／Pod ネットワークを使用してください。リモートネットワークは種類ごとに最大15個の CIDR をサポートします。現行の EKS では、API ワークフローを通じて既存クラスターのリモートネットワーク構成がサポートされており、クラスター作成時に限られるものではありません。

| ネットワークの動作 | 意味 |
|------------------|---------|
| ルーティング可能な Pod IP | 承認済みのルートにより、クラウド／コントロールプレーンのクライアントから Pod IP への接続を開始できます |
| マスカレードされた送信トラフィック | SNAT によって Pod が開始した接続の戻り経路を用意できますが、新しいインバウンド接続が自動的に許可されるわけではありません |
| ルーティング不可能な Pod ネットワーク | クラウド→Pod の直接通信には、別のサポート対象経路が必要です。一般的な設計では、クラウド上でホストする Webhook/API Service を使用します |

ルーティング不可能であっても、Pod が AWS API を一切呼び出せないという意味ではありません。ハイブリッド／クラウド Pod 間の直接通信や、ハイブリッド環境でホストする Webhook には、実際の Pod ルートを設定してください。ゲートウェイ／プロキシを使う代替構成には、それぞれ別の要件があります。

## 必要なファイアウォールポート

| 通信の流れ | プロトコル／ポート |
|------|-----------------|
| Node/Pod → Kubernetes API | 実際のクラスターエンドポイントへの TCP443 |
| コントロールプレーン ENI → kubelet | kubelet の認証／認可を伴う TCP10250 |
| コントロールプレーン → Webhook または集約 API Pod | 設定済みの TCP ポート。「8443+」のような汎用範囲ではありません |
| DNS クライアント ↔ 実際のリゾルバー | UDP/TCP53 とステートフルな戻りトラフィック |
| 参加ノード間の Cilium VXLAN | UDP8472 |
| Cilium Geneve（設計上選択され、サポートされる場合のみ） | UDP6081 |
| Cilium ヘルスチェック | TCP4240 と、必要な ICMP／ヘルスエンドポイントへの到達性 |
| BGP ノード↔ルーター | 設定済みのアクティブ／パッシブピアに対する TCP179 |
| VPN ゲートウェイのトランスポート | UDP500/4500 と、該当する IPsec トランスポート要件 |
| アプリケーション／AWS 認証情報およびレジストリ Service | 実際の宛先とポートのみ |

ネットワーク管理者は、既存のルールとコネクショントラッキングを維持しながらファイアウォールルールを変更してください。通信に必要な IP アドレス、CIDR、ポートだけを許可します。`10.0.0.0/8` 全体を許可する INPUT ルールや、送信元と宛先を制限しない DNS/VXLAN ルールは避けてください。変更を永続化する前に、ルールセット全体を無差別に保存するのではなく、保存対象のルールを確認してください。

kubelet API には、認証と認可を有効にした TCP `10250` を使用してください。認証なしのアクセスを許可する、旧式の読み取り専用 kubelet ポートである TCP `10255` は開放しないでください。

## AWS エンドポイントへのアクセス

**EKS 管理 API の PrivateLink エンドポイントは、Kubernetes API サーバーのエンドポイントではありません。**

| `com.amazonaws.<region>.*` のサービスサフィックス | 目的／必要となる場合 |
|------------------------------------------------|-----------------------|
| `eks` | DescribeCluster などの AWS EKS 管理 API 呼び出し |
| `eks-auth` | EKS Pod Identity を使用する場合 |
| `ecr.api`, `ecr.dkr` | プライベート ECR API／レジストリ。イメージレイヤーには S3 アクセスも必要 |
| `s3` | プライベート S3 アクセス。オンプレミスから VPC ゲートウェイエンドポイントを直接使用することはできません |
| `ssm`、該当する SSM メッセージング Service | SSM の認証情報／管理機能 |
| `rolesanywhere` | そのプロバイダーを使用する場合の IAM Roles Anywhere 認証情報 |
| `sts` | 実際のクライアントによる STS/IRSA/AssumeRole 呼び出し。EKS トークンのローカル署名自体は、クライアントからの STS ネットワークリクエストではありません |
| `logs`、`monitoring`、その他の選択した Service | 選択したエージェント／ワークロードが呼び出す場合のみ |
| `oidc-eks` | 利用可能な場合の、現行 EKS OIDC discovery/JWKS PrivateLink Service |
| `eks-proxy` | AWS コンソールのリソース表示用。パブリックなアプリケーション SDK/API ではありません |

対象リージョンで Service が利用可能か確認してください。プライベート ECR エンドポイントを設置しても、**パブリック ECR**、CloudFront、任意のパッケージリポジトリがプライベートになるわけではありません。たとえば、パブリック ECR にある AWS Cilium OCI Chart には、承認済みで到達可能な配布経路、またはミラーが必要です。

OIDC discovery/JWKS は匿名で取得できる公開鍵情報です。`oidc-eks` が受け付けるのはデフォルトのフルアクセスエンドポイントポリシーのみです。到達性には SG／ルーティングを使用し、ロールの認可には IAM trust の `aud`/`sub` 条件を使用してください。STS は、この VPC エンドポイントとは独立して、AWS 内部で IRSA トークンを検証します。

Roles Anywhere の CreateSession エンドポイントポリシーでは、証明書認証より前に評価されるため、プリンシパルは `*` でなければなりません。ドキュメントに記載されたとおり、承認済みの trust anchor リソースと、サポートされる証明書条件で制限してください。これらの異なる Service に、汎用のエンドポイントポリシーを使い回さないでください。エンドポイントポリシーはエンドポイントのトラフィックをフィルタリングするものであり、IAM／ロールの trust を置き換えたり、Service のパブリックエンドポイントを全体的に無効化したりするものではありません。

```bash
check_account
vpc_id=$(jq -er '.cluster.resourcesVpcConfig.vpcId' "$WORK_DIR/cluster.json")
aws ec2 describe-vpc-endpoints --region "$AWS_REGION" \
  --filters "Name=vpc-id,Values=$vpc_id" --output json |
  jq '[.VpcEndpoints[]|{id:.VpcEndpointId,service:.ServiceName,type:.VpcEndpointType,
      state:.State,privateDNS:.PrivateDnsEnabled,dnsOptions:.DnsOptions,
      subnets:.SubnetIds,groups:.Groups,dnsEntries:.DnsEntries}]'
```

### S3 のプライベート DNS とアーティファクトの配布

S3 の**インターフェイスエンドポイントはプライベート DNS をサポートします**。インバウンド Resolver のみを対象とするオプションを有効にすると、オンプレミスからのクエリはインターフェイスエンドポイント経由となり、VPC 内のトラフィックには必要な S3 ゲートウェイエンドポイントが使われます。このオプションが有効な間は、そのゲートウェイエンドポイントを維持してください。別の方法として、このオプションを解除し、対象となるすべての S3 トラフィックにインターフェイスエンドポイントを使用できます。

プライベート DNS は TLS の書き換えではありません。PHZ/CNAME で `hybrid-assets.eks.amazonaws.com` を S3 エンドポイントにマッピングしても、S3 に CloudFront ホスト名の証明書やオブジェクト／Host のルーティング動作が与えられるわけではありません。このようなミラーを動作させるために TLS 検証を無効にしないでください。サポート対象のアーティファクト準備／クライアント構成経路、独自のホスト名／証明書を備えた承認済みミラー、または検証済みイメージへの依存関係の事前インストールを使用してください。

## VPC プライベートエンドポイント（インターネット接続を制限した接続性） {#vpc-private-endpoints-air-gap-private-connectivity}

ここでいう「エアギャップ」とは、必要な AWS 接続性を保ちながらインターネットアクセスを制限することであり、切断されたクラスターを意味するものではありません。

以下の Terraform 完全例では、既存の VPC、エンドポイントサブネット、TGW を使用します。VPN/DX 回線、TGW アタッチメント、オンプレミスのルート、EKS プライベート DNS 構成は作成しません。VPC の DNS support/hostnames と、実際に異なる AZ を確認してください。サブネット ID が2つ異なるだけでは、AZ が異なることの証明にはなりません。

リソースを置き換える計画を立てる前に、元のインフラストラクチャ所有者と連携し、既存リソースをインポート／引き継いでください。デフォルトのエンドポイントセットは SSM を例示しています。選択したプロバイダー／ワークロードに合わせて変更してください。エンドポイントと Resolver ENI には料金が発生します。プロバイダーのアカウントガードと範囲を限定したインバウンドルールは意図的なものです。応答トラフィックにはステートフルな SG トラッキングが使用されます。

```hcl
terraform {
  required_version = ">= 1.9, < 2.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "= 6.69.1"
    }
  }
}

provider "aws" {
  region              = var.region
  allowed_account_ids = [var.expected_account_id]
}

variable "expected_account_id" {
  type = string
  validation {
    condition     = can(regex("^[0-9]{12}$", var.expected_account_id))
    error_message = "Set the reviewed 12-digit account ID."
  }
}

variable "region" {
  type = string
}

variable "name_prefix" {
  type    = string
  default = "hybrid-network"
}

variable "vpc_id" {
  type = string
}

variable "endpoint_subnet_ids" {
  type = set(string)
  validation {
    condition     = length(var.endpoint_subnet_ids) >= 2
    error_message = "Provide subnets in at least two verified Availability Zones."
  }
}

variable "s3_gateway_route_table_ids" {
  type = set(string)
  validation {
    condition     = length(var.s3_gateway_route_table_ids) > 0
    error_message = "Provide the reviewed VPC route tables for the S3 gateway endpoint."
  }
}

variable "client_ipv4_cidrs" {
  type = set(string)
  validation {
    condition = length(var.client_ipv4_cidrs) > 0 && alltrue([
      for c in var.client_ipv4_cidrs : can(cidrnetmask(c)) && c != "0.0.0.0/0"
    ])
    error_message = "Provide scoped IPv4 CIDRs for the actual VPC/on-premises clients."
  }
}

variable "onprem_dns_client_cidrs" {
  type = set(string)
  validation {
    condition = length(var.onprem_dns_client_cidrs) > 0 && alltrue([
      for c in var.onprem_dns_client_cidrs : can(cidrnetmask(c)) && c != "0.0.0.0/0"
    ])
    error_message = "Scope inbound DNS to the actual on-premises resolvers."
  }
}

variable "onprem_dns_servers" {
  type = set(string)
  validation {
    condition = length(var.onprem_dns_servers) > 0 && alltrue([
      for ip in var.onprem_dns_servers : can(cidrnetmask("${ip}/32"))
    ])
    error_message = "Provide actual IPv4 addresses of the on-premises DNS servers."
  }
}

variable "onprem_domain" {
  type    = string
  default = "corp.example.internal"
  validation {
    condition = length(var.onprem_domain) <= 253 && length(split(".", trimsuffix(var.onprem_domain, "."))) >= 2 && alltrue([
      for label in split(".", trimsuffix(var.onprem_domain, ".")) :
      length(label) <= 63 && can(regex("^[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?$", label))
    ]) && !can(regex("(^|\\.)(amazonaws\\.com|api\\.aws|cluster\\.local)\\.?$", lower(var.onprem_domain)))
    error_message = "Use a specific owned DNS suffix; do not forward root, AWS or Kubernetes service zones back to on-premises."
  }
}

variable "interface_services" {
  type    = set(string)
  default = ["eks", "ecr.api", "ecr.dkr", "ssm", "ssmmessages"]
  validation {
    condition     = !contains(var.interface_services, "s3")
    error_message = "S3 has its own gateway/interface configuration below."
  }
}

variable "endpoint_policy_json" {
  type    = map(string)
  default = {}
  validation {
    condition = !contains(keys(var.endpoint_policy_json), "oidc-eks") && alltrue([
      for policy in values(var.endpoint_policy_json) : can(jsondecode(policy))
    ])
    error_message = "Use valid service-specific JSON policies; oidc-eks supports only its default full-access policy."
  }
}

variable "controlplane_route_table_ids" {
  type = set(string)
}

variable "remote_ipv4_cidrs" {
  type = set(string)
  validation {
    condition = alltrue([
      for c in var.remote_ipv4_cidrs : can(cidrnetmask(c)) && c != "0.0.0.0/0"
    ])
    error_message = "Use reviewed remote node, Pod and required DNS/service IPv4 CIDRs."
  }
}

variable "existing_transit_gateway_id" {
  type = string
}
```
```hcl
# Import/adopt existing resources through their owner before using this example.
# The existing VPC must have DNS support/hostnames and working hybrid routes.
resource "aws_security_group" "endpoints" {
  name_prefix = "${var.name_prefix}-vpce-"
  description = "HTTPS clients for interface endpoints"
  vpc_id      = var.vpc_id
}

resource "aws_vpc_security_group_ingress_rule" "endpoint_https" {
  for_each          = var.client_ipv4_cidrs
  security_group_id = aws_security_group.endpoints.id
  cidr_ipv4         = each.value
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
}

resource "aws_vpc_endpoint" "service" {
  for_each            = var.interface_services
  vpc_id              = var.vpc_id
  service_name        = "com.amazonaws.${var.region}.${each.value}"
  vpc_endpoint_type   = "Interface"
  private_dns_enabled = true
  subnet_ids          = var.endpoint_subnet_ids
  security_group_ids  = [aws_security_group.endpoints.id]
  policy              = lookup(var.endpoint_policy_json, each.key, null)
  tags                = { Name = "${var.name_prefix}-${each.key}" }
}

# S3 inbound-Resolver-only private DNS requires this gateway endpoint.
resource "aws_vpc_endpoint" "s3_gateway" {
  vpc_id            = var.vpc_id
  service_name      = "com.amazonaws.${var.region}.s3"
  vpc_endpoint_type = "Gateway"
  route_table_ids   = var.s3_gateway_route_table_ids
  tags             = { Name = "${var.name_prefix}-s3-gateway" }
}

resource "aws_vpc_endpoint" "s3_interface" {
  vpc_id              = var.vpc_id
  service_name        = "com.amazonaws.${var.region}.s3"
  vpc_endpoint_type   = "Interface"
  private_dns_enabled = true
  subnet_ids          = var.endpoint_subnet_ids
  security_group_ids  = [aws_security_group.endpoints.id]
  dns_options {
    private_dns_only_for_inbound_resolver_endpoint = true
  }
  depends_on = [aws_vpc_endpoint.s3_gateway]
  tags       = { Name = "${var.name_prefix}-s3-interface" }
}

resource "aws_security_group" "dns_inbound" {
  name_prefix = "${var.name_prefix}-dns-in-"
  description = "DNS from on-premises resolvers"
  vpc_id      = var.vpc_id
}

resource "aws_security_group" "dns_outbound" {
  name_prefix = "${var.name_prefix}-dns-out-"
  description = "DNS to reviewed on-premises resolvers"
  vpc_id      = var.vpc_id
}

locals {
  inbound_dns_rules = {
    for pair in setproduct(var.onprem_dns_client_cidrs, toset(["tcp", "udp"])) :
    "${pair[0]}-${pair[1]}" => { cidr = pair[0], protocol = pair[1] }
  }
  outbound_dns_rules = {
    for pair in setproduct(var.onprem_dns_servers, toset(["tcp", "udp"])) :
    "${pair[0]}-${pair[1]}" => { ip = pair[0], protocol = pair[1] }
  }
}

resource "aws_vpc_security_group_ingress_rule" "dns" {
  for_each          = local.inbound_dns_rules
  security_group_id = aws_security_group.dns_inbound.id
  cidr_ipv4         = each.value.cidr
  ip_protocol       = each.value.protocol
  from_port         = 53
  to_port           = 53
}

resource "aws_vpc_security_group_egress_rule" "dns" {
  for_each          = local.outbound_dns_rules
  security_group_id = aws_security_group.dns_outbound.id
  cidr_ipv4         = "${each.value.ip}/32"
  ip_protocol       = each.value.protocol
  from_port         = 53
  to_port           = 53
}

resource "aws_route53_resolver_endpoint" "inbound" {
  name                   = "${var.name_prefix}-inbound"
  direction              = "INBOUND"
  resolver_endpoint_type = "IPV4"
  security_group_ids     = [aws_security_group.dns_inbound.id]
  dynamic "ip_address" {
    for_each = var.endpoint_subnet_ids
    content {
      subnet_id = ip_address.value
    }
  }
}

resource "aws_route53_resolver_endpoint" "outbound" {
  name                   = "${var.name_prefix}-outbound"
  direction              = "OUTBOUND"
  resolver_endpoint_type = "IPV4"
  security_group_ids     = [aws_security_group.dns_outbound.id]
  dynamic "ip_address" {
    for_each = var.endpoint_subnet_ids
    content {
      subnet_id = ip_address.value
    }
  }
}

resource "aws_route53_resolver_rule" "onprem" {
  domain_name          = var.onprem_domain
  name                 = "${var.name_prefix}-onprem"
  rule_type            = "FORWARD"
  resolver_endpoint_id = aws_route53_resolver_endpoint.outbound.id
  dynamic "target_ip" {
    for_each = var.onprem_dns_servers
    content {
      ip   = target_ip.value
      port = 53
    }
  }
}

resource "aws_route53_resolver_rule_association" "onprem" {
  resolver_rule_id = aws_route53_resolver_rule.onprem.id
  vpc_id           = var.vpc_id
}

output "inbound_resolver_ips" {
  value = [for address in aws_route53_resolver_endpoint.inbound.ip_address : address.ip]
}

# VPC return routes only. Existing TGW attachment routes/propagation and
# on-premises routing must be managed separately by their infrastructure owner.
locals {
  remote_routes = {
    for pair in setproduct(var.controlplane_route_table_ids, var.remote_ipv4_cidrs) :
    "${pair[0]}-${pair[1]}" => { table = pair[0], cidr = pair[1] }
  }
}

resource "aws_route" "hybrid" {
  for_each               = local.remote_routes
  route_table_id         = each.value.table
  destination_cidr_block = each.value.cidr
  transit_gateway_id     = var.existing_transit_gateway_id
  # A VGW topology uses gateway_id instead; do not set both target fields.
}
```

S3 ゲートウェイへの依存関係は明示されています。ノード／Pod ネットワークだけでなく、必要なオンプレミスの DNS／Service 範囲も `remote_ipv4_cidrs` に含めてください。例にある DNS サーバー `192.168.1.10/11` には、承認済みの `192.168.1.0/24` ルート、または対応するホストルートが必要です。VGW の戻りルートでは、`transit_gateway_id` ではなく `gateway_id` を使用してください。TGW ID を VGW／ゲートウェイのフィールドに指定したり、両方のターゲットを設定したりしないでください。VPC ルートだけでは、TGW/VPN/オンプレミスのルーティングは確立しません。

## DNS 構成

オンプレミスのリゾルバーでは、選択した AWS／Service の名前と実際のクラスターエンドポイント名を、Route 53 Resolver のインバウンド IP に条件付き転送できます。実際のエンドポイントから返されたアドレスを使用してください。`amazonaws.com` 全体を転送すると、無関係な Service に影響する可能性があります。転送するゾーンを慎重に選び、転送ループを避けてください。

```text
// Example service zones only. Replace these Resolver IPs with actual outputs.
zone "eks.ap-northeast-2.amazonaws.com" {
    type forward;
    forward only;
    forwarders { 10.0.1.10; 10.0.2.10; };
};
zone "s3.ap-northeast-2.amazonaws.com" {
    type forward;
    forward only;
    forwarders { 10.0.1.10; 10.0.2.10; };
};
```

この BIND フラグメントが対象とするのは、ここに示した Service ゾーンのみです。Kubernetes API のホスト名は自動的には対象になりません。検証済み Service インベントリから、実際のクラスターエンドポイントの DNS 名／サフィックスと、その他の必要な名前を追加してください。Resolver のアウトバウンドルールはオンプレミスのゾーンを処理します。そのゾーンは選択した DNS サーバー上で権威を持つか、到達可能でなければならず、同じループに転送してはなりません。

### CoreDNS のカスタムドメイン構成

選択した設計で CoreDNS から直接転送する場合は、レビュー済みのサーバーブロックを既存の Corefile にマージしてください。管理対象の ConfigMap 全体を上書きしないでください。

```text
# Fragment to merge through the CoreDNS configuration owner.
corp.example.internal:53 {
    errors
    cache 30
    forward . 192.168.1.10 192.168.1.11 {
        max_concurrent 1000
    }
}
```

既存の Kubernetes ゾーン、health/readiness、reload の動作を維持してください。実際のリゾルバーファイルと systemd-resolved／スタブの構成を確認してください。DNS サーバーから自身に転送するとループする可能性があります。あるゾーンについては、適切な VPC 転送経路か明示的な CoreDNS 転送のいずれかを選び、相反する経路を重ねないでください。

管理対象 EKS アドオンでは、**インストール済みバージョン**の構成スキーマを取得し、既存の無関係な設定を維持したうえで、提案する値全体を検証してください。

```bash
check_account
aws eks describe-addon --region "$AWS_REGION" --cluster-name "$CLUSTER_NAME" \
  --addon-name coredns --output json > "$WORK_DIR/coredns-addon.json"
addon_version=$(jq -er '.addon.addonVersion' "$WORK_DIR/coredns-addon.json")
aws eks describe-addon-configuration --region "$AWS_REGION" --addon-name coredns \
  --addon-version "$addon_version" --output json > "$WORK_DIR/coredns-schema-response.json"
jq -r '.configurationSchema' "$WORK_DIR/coredns-schema-response.json" \
  > "$WORK_DIR/coredns-schema.json"
# Prepare the full intended values, preserving unrelated existing configuration.
: "${COREDNS_CANDIDATE_JSON:?Set the reviewed full configurationValues JSON file}"
export COREDNS_CANDIDATE_JSON
python3 - <<'PY'
import json, os
from pathlib import Path
import jsonschema
folder = Path(os.environ["WORK_DIR"])
schema = json.loads((folder / "coredns-schema.json").read_text())
candidate = json.loads(Path(os.environ["COREDNS_CANDIDATE_JSON"]).read_text())
validator = jsonschema.validators.validator_for(schema)
validator.check_schema(schema)
validator(schema).validate(candidate)
print("Configuration matches the fetched schema; rollout and DNS behavior are not yet verified")
PY
```

これはローカルでのスキーマ検証であり、ロールアウトではありません。構成を適用する前に、管理対象アドオン／GitOps の管理責任、自動スケーリング、復旧方法を調整してください。

### CoreDNS の配置とローカリティ

AWS は、混在クラスターではクラウドノードとハイブリッドノードのそれぞれに CoreDNS レプリカを少なくとも1つ配置することを推奨しています。場所ごとに2つ配置するのは耐障害性のための選択肢ですが、レプリカ4つが普遍的な最小要件でも保証でもありません。

DNS ノードとして対象とするすべてのノードで、実際のゾーンラベルを確認してください。ハイブリッドノードには、`onprem-dc1` など、所有者が定義した `topology.kubernetes.io/zone` の値が必要です。コンピュートタイプのラベルが自動的にそのゾーンになるわけではなく、taint でもありません。無関係な affinity/tolerations を削除せずに、配置の優先設定をマージしてください。

```json
{
  "affinity": {
    "podAntiAffinity": {
      "preferredDuringSchedulingIgnoredDuringExecution": [
        {
          "weight": 100,
          "podAffinityTerm": {
            "labelSelector": {
              "matchLabels": {
                "k8s-app": "kube-dns"
              }
            },
            "topologyKey": "kubernetes.io/hostname"
          }
        },
        {
          "weight": 50,
          "podAffinityTerm": {
            "labelSelector": {
              "matchLabels": {
                "k8s-app": "kube-dns"
              }
            },
            "topologyKey": "topology.kubernetes.io/zone"
          }
        }
      ]
    }
  }
}
```

ソフトな affinity／分散設定は優先設定であり、2+2 の配置やブートストラップの成功を保証するものではありません。また、配置だけでは、クライアントがローカルの DNS レプリカを選択することも保証されません。

AWS の文書にある Service Traffic Distribution の例では `PreferClose` を使用しています。Cilium では、サポート対象の `loadBalancer.serviceTopology` 設定を構成し、これに依存する前に、管理者を通じて影響を受けるエージェントをローリング更新してください。実際のデータプレーン／バージョンと、正常なローカルエンドポイントを確認してください。

```json
{
  "spec": {
    "trafficDistribution": "PreferClose"
  }
}
```
```bash
kubectl --context "$KUBE_CONTEXT" --request-timeout=15s -n kube-system \
  get service kube-dns -o json |
  jq '{name:.metadata.name,uid:.metadata.uid,clusterIP:.spec.clusterIP,
       clusterIPs:.spec.clusterIPs,ports:.spec.ports,trafficDistribution:.spec.trafficDistribution}'
kubectl --context "$KUBE_CONTEXT" --request-timeout=15s -n kube-system \
  get endpointslices -l kubernetes.io/service-name=kube-dns -o json |
  jq '[.items[]|{name:.metadata.name,addressType,ports,
       endpoints:[.endpoints[]?|{addresses,nodeName,zone,conditions,hints}]}]'
kubectl --context "$KUBE_CONTEXT" --request-timeout=15s -n kube-system \
  get pods -l k8s-app=kube-dns -o json |
  jq '[.items[]|{name:.metadata.name,node:.spec.nodeName,phase:.status.phase,
       ready:([.status.conditions[]?|select(.type=="Ready")|.status]|first // "NotReported")}]'
```

実際の Service IP、EndpointSlice のゾーン／ヒント、Pod の readiness を確認してください。`10.100.0.10` は特定の Service CIDR における例であり、すべてのクラスターに共通する DNS アドレスではありません。ローカルレプリカがあっても、切断された EKS クラスターが完全に独立した DNS／コントロールプレーンを持つことにはなりません。

## トラフィックフローのパターン

図では説明用のアドレスと簡略化した処理段階を使っています。実際の Service データプレーンが kube-proxy の iptables、nftables/IPVS、それとも Cilium の eBPF 置き換えのどれかを確認してください。

### パターン1: Kubelet → EKS コントロールプレーン

kubelet は、設定済みの Kubernetes API エンドポイントを名前解決して接続します。プライベートアクセスとパブリックアクセスでは経路が異なります。どちらも EKS 管理用の PrivateLink エンドポイントと混同しないでください。

![パブリック／プライベートエンドポイント構成における kubelet API のアクセス経路。](../.gitbook/assets/en-eks-hybrid-nodes-02-network-configuration-10.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-02-network-configuration-10.html)

### パターン2: EKS コントロールプレーン → Kubelet

コントロールプレーンは、報告されたルーティング可能なノードアドレスに TCP10250 で接続します。この経路は logs、exec、port-forward をサポートし、戻りルーティング、ファイアウォールの許可、kubelet の認証が必要です。

![ルーティング可能な kubelet アドレスへの TCP10250 によるコントロールプレーン接続。](../.gitbook/assets/en-eks-hybrid-nodes-02-network-configuration-11.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-02-network-configuration-11.html)

### パターン3: Pod → EKS コントロールプレーン

Kubernetes Service IP を使う Pod では、選択された API エンドポイントへの Service 変換が必要です。送信 SNAT が適用される場合、応答の宛先はノードアドレスとなり、コネクショントラッキングによって変換が元に戻されます。SNAT がなければ、Pod アドレスへの戻りルートが必要です。

![論理的な Service 変換と SNAT の任意の効果。図示した順序は、すべてのフック順序に当てはまるものではありません。](../.gitbook/assets/en-eks-hybrid-nodes-02-network-configuration-12.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-02-network-configuration-12.html)

図の SNAT-before-DNAT という番号付けは、すべてのフック順序に当てはまるものではありません。iptables の経路では、通常 Service DNAT の後にルーティングが行われ、該当する場合は POSTROUTING SNAT が続きます。eBPF の経路は異なります。結論を出す前に、実際のパケット／接続状態を取得してください。

### パターン4: EKS コントロールプレーン → Pod（Webhook）

API サーバーから、選択された Webhook Pod の IP／ポートに到達できる必要があります。設定済みのポートを使用してください。以前の「8443+」という凡例は、有効なポート範囲の要件ではありません。

![Webhook Pod へのコントロールプレーン経路。実際に設定された TCP ポートとデータプレーンを使用してください。](../.gitbook/assets/en-eks-hybrid-nodes-02-network-configuration-13.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-02-network-configuration-13.html)

### パターン5: ハイブリッドノード上の Pod ↔ Pod

サポート対象の VXLAN オーバーレイでは、宛先ノードには**外側のノード IP**を使って到達します。カプセル化されたパケットを運ぶだけであれば、アンダーレイに内側の宛先 Pod CIDR へのルートは必要ありません。

![VXLAN による Pod 通信。外側の転送ではノード IP を使います。以前の Pod-CIDR 転送ラベルは修正が必要です。](../.gitbook/assets/en-eks-hybrid-nodes-02-network-configuration-14.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-02-network-configuration-14.html)

カプセル化後に `10.85.x.0/24` を使用する図の転送ラベルは、以前の簡略表現として読み替える必要があります。外側のパケットは `10.80.0.x` にルーティングされます。同一 L2 セグメント上のノードは、ルーターホップを経ずに直接通信できる場合があります。

VXLAN は UDP を使用して内側の Ethernet フレームをカプセル化します。追加のカプセル化がない IPv4 の例では、オーバーヘッドが50バイトあるため、MTU を1500から1450に調整します。トンネリングが追加されると計算は変わります。Cilium VXLAN は UDP8472 を使用し、一般的な VXLAN は通常4789を使用します。Geneve は UDP6081 を使用します。現行の Cilium トンネル構成では VXLAN と Geneve を区別します。IP-in-IP は、以前の `--tunnel` の説明で選択された、相互に置き換え可能なデフォルトのオーバーレイではありません。

VNI フィールドは24ビットです。Cilium はカプセル化メタデータにセキュリティ ID を含めることができます。これは暗号学的なテナント分離ではありません。ネットワークポリシーと実際の ID 伝播は、それぞれ別に扱ってください。

### パターン6: クラウド Pod ↔ ハイブリッド Pod

Pod IP を直接宛先とするトラフィックには、VPC、WAN、オンプレミスをまたぐ該当 Pod ルートが必要です。Service 変換が必要なのは、実際にリクエストの宛先が Service VIP である場合だけです。

![クラウドからハイブリッドへの Pod 直接ルーティング。Pod IP を直接宛先とする場合、kube-proxy による Service 変換は不要です。](../.gitbook/assets/en-eks-hybrid-nodes-02-network-configuration-15.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-02-network-configuration-15.html)

図にある kube-proxy／iptables のブロックはデータプレーンによって異なります。Pod IP を直接宛先とするパケットに、kube-proxy による DNAT が本質的に必要なわけではありません。

### kube-proxy と kubelet の詳細

kube-proxy の**iptables モード**でよくあるチェーンの経路は次のとおりです。

```text
KUBE-SERVICES → KUBE-SVC-* → KUBE-SEP-* → endpoint DNAT
```

等しい重みの対象エンドポイントが3つあり、これを上書きする affinity／ローカリティポリシーがない場合、条件付き確率で最初に1/3、次に残りのパケットの1/2、最後に残りを選ぶことで、概ね均等な選択になります。これは説明用の例であり、取得した実際の出力でも、すべてのデータプレーンに共通するルール構造でもありません。

```text
# KUBE-SERVICES chain (nat table)
-A KUBE-SERVICES -d 172.20.0.10/32 -p tcp -m tcp --dport 80 -j KUBE-SVC-XXXXXX

# KUBE-SVC chain (load balancing)
-A KUBE-SVC-XXXXXX -m statistic --mode random --probability 0.33333 -j KUBE-SEP-AAAAAA
-A KUBE-SVC-XXXXXX -m statistic --mode random --probability 0.50000 -j KUBE-SEP-BBBBBB
-A KUBE-SVC-XXXXXX -j KUBE-SEP-CCCCCC

# KUBE-SEP chain (DNAT)
-A KUBE-SEP-AAAAAA -p tcp -j DNAT --to-destination 10.85.0.15:8080
-A KUBE-SEP-BBBBBB -p tcp -j DNAT --to-destination 10.85.0.16:8080
-A KUBE-SEP-CCCCCC -p tcp -j DNAT --to-destination 10.85.1.20:8080
```

| セキュアな kubelet エンドポイント | 目的 |
|------------------------|---------|
| `/pods` | Pod 情報 |
| `/exec/{namespace}/{pod}/{container}` | コンテナ exec ストリーム |
| `/containerLogs/{namespace}/{pod}/{container}` | コンテナログ。以前の `/logs/...` パスではありません |
| `/metrics`, `/healthz` | 認可されたメトリクス／ヘルスエンドポイント |

サポート対象の API サーバー経由の診断と、適切な認可を使用してください。重要なのはノードの実際の `status.addresses` です。無関係なオブジェクトのホスト名や最初のアドレスで代用しないでください。

## CNI 設計の選択: Cilium のみ、または VPC CNI との混在

VPC CNI はハイブリッドノードと互換性がありません。**この比較では、現行の CNI ガイドで説明されている AWS 保守ビルドの Cilium をハイブリッドノードで使用することを前提とします**。既存の Calico インストールについては、その現在のサポート状況と運用責任を別途確認してください。したがって、「Cilium のみか、VPC CNI との混在か」という問いは、実際には**クラスターにクラウドノードがあるか、ある場合はどの CNI を実行するか**ということです。

| 基準 | ① ハイブリッドのみのクラスター（Cilium のみ） | ② 混在モード（クラウドでは VPC CNI、ハイブリッドでは Cilium） | ③ クラウドノードでも Cilium を使用 |
|---|---|---|---|
| AWS サポート | サポート対象（ハイブリッドノード上の Cilium） | サポート対象。AWS が推奨する混在モード設計 | クラウド側はサポート対象外。AWS Cloud 上のノードで動作する Cilium は AWS のサポート対象ではありません |
| Webhook の配置 | ハイブリッドノード上で実行します。コントロールプレーンは Pod IP に接続するため、オンプレミスの Pod CIDR は BGP または静的ルートでルーティング可能でなければなりません | クラウドノード上で実行します。オンプレミスの Pod CIDR をルーティング可能にする必要はありません | クラウド側の Cilium の IPAM とルーティングによって異なります。自身で検証する必要があります |
| クラウドからオンプレミス Pod へのトラフィック | 該当なし | ルーティング可能なオンプレミスの Pod CIDR、または[ハイブリッドノードゲートウェイ](10-hybrid-nodes-gateway.md) | トンネルまたはルーティングを独自に設計してください。ハイブリッドノードゲートウェイでは、ゲートウェイノードを含むクラウドノードで VPC CNI（または Auto Mode の組み込みネットワーキング）が必要なため、使用できません |
| バースティングと Auto Mode | クラウドの容量なしでは不可能 | Karpenter でクラウドノードを追加できます。Auto Mode は組み込みネットワーキングを使用します | Auto Mode で CNI を置き換えることはできません。Karpenter ノード上の Cilium も自己運用となります |
| ポリシーと可観測性 | 1つの CNI（NetworkPolicy、Cilium ポリシー、Hubble）で、ポリシー適用を構成します | CNI ごとに NetworkPolicy の適用を個別に構成して検証します。VPC CNI の適用は、サポート対象の EC2 Linux ノードで有効にする必要があります。NetworkPolicy オブジェクトだけでは適用は有効になりません。Cilium 固有のポリシーと Hubble はハイブリッド側でのみ利用できます | ポリシー適用を構成した1つの CNI ですが、クラウド側のインシデント対応とアップグレードは自組織またはベンダーの責任です |

選び方:

- **クラウドノードがある: ②**。混在設計は AWS のサポート範囲内です。Webhook はクラウド上で実行し、バースティングとハイブリッドノードゲートウェイを利用します。混在モードでは、CoreDNS レプリカを各側に少なくとも1つ実行してください。コントロールプレーンまたは VPC からハイブリッド Pod IP に到達する必要がある機能（ALB/NLB の IP ターゲット、Metrics Server、AMP の収集）には、ルーティング可能なオンプレミス Pod CIDR が必要です（[混在モードでの Webhook 運用](08-operations.md#mixed-mode-webhook-operations)）。
- **オンプレミスのみ: ①**。CNI が1つだけなのでシンプルですが、Webhook はハイブリッドノードで実行するため、[ルーティング可能な Pod CIDR](#routable-pod-cidr-configuration) が必要です。
- **③は慎重に検討してください**。クラウドノード上の Cilium は AWS のサポート対象外であり、ハイブリッドノードゲートウェイと Auto Mode は使用できません。単一 CNI の利点がこれらの制約を上回り、ベンダーのサポート契約がある場合に限り検討してください。

参考資料:
- [ハイブリッドノード用 CNI の構成](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html)
- [Kubernetes ネットワークポリシーによる Pod トラフィックの制限](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)
- [ハイブリッドノード用 Webhook の構成: 混在モードクラスターでの考慮事項](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-webhooks.html)
- [EKS ハイブリッドノードゲートウェイの使用開始](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-gateway-getting-started.html)

## ルーティング可能な Pod CIDR の構成

![リモート Pod CIDR とオンプレミスルーターの例。](../.gitbook/assets/en-eks-hybrid-nodes-02-network-configuration-0.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-02-network-configuration-0.html)

### オプション1: BGP（推奨）

![Pod プレフィックスの BGP 広告の例。](../.gitbook/assets/en-eks-hybrid-nodes-02-network-configuration-1.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-02-network-configuration-1.html)

AWS の専用 CNI サポートページには、AWS 保守の Cilium 1.17/1.18 ビルドが記載されています。ここでの参照バージョンは、互換性のあるカーネル／OS 上の 1.18.3-0 です。upstream の 1.19 に安易に置き換えないでください。他の AWS ページでは、Calico BGP と、そのまま掲載されている例にも言及されています。それは Calico プロジェクトが非推奨になった証拠ではありません。既存のデプロイメントに対するサポート範囲を確認してください。

**既存の固定された Cilium リリース**の管理者を通じて BGP を有効化し、値をマージしたうえで Operator/Agent のロールアウトを確認してください。

```yaml
bgpControlPlane:
  enabled: true
operator:
  rollOutPods: true
```

レビュー対象の 1.18.3 CRD では、AWS 形式の `v2alpha1` API が引き続き提供されており（`v2` も提供されています）、この例を使うためだけに CRD を置き換える必要はありません。Cilium 1.19 以降では、代わりに `cilium.io/v2` BGP CRD を使用してください（`v2alpha1` BGP CRD は非推奨です）。また、旧式の `CiliumBGPPeeringPolicy` は 1.19 で削除されました。

次の設定では、ハイブリッドノードを選択し、ピアの広告セレクターを広告ラベルに結び付け、そのノードの Pod CIDR のみを広告します。

```yaml
apiVersion: cilium.io/v2alpha1
kind: CiliumBGPClusterConfig
metadata:
  name: hybrid-bgp-config
spec:
  nodeSelector:
    matchLabels:
      eks.amazonaws.com/compute-type: hybrid
  bgpInstances:
  - name: hybrid-instance
    localASN: 65001
    peers:
    - name: on-prem-router
      peerASN: 65000
      peerAddress: 10.80.1.1
      peerConfigRef:
        name: on-prem-peer
```
```yaml
apiVersion: cilium.io/v2alpha1
kind: CiliumBGPPeerConfig
metadata:
  name: on-prem-peer
spec:
  timers:
    holdTimeSeconds: 90
    keepAliveTimeSeconds: 30
  gracefulRestart:
    enabled: true
    restartTimeSeconds: 120
  families:
  - afi: ipv4
    safi: unicast
    advertisements:
      matchLabels:
        advertise: hybrid-pods
```
```yaml
apiVersion: cilium.io/v2alpha1
kind: CiliumBGPAdvertisement
metadata:
  name: hybrid-pod-cidrs
  labels:
    advertise: hybrid-pods
spec:
  advertisements:
  - advertisementType: PodCIDR
```

この例では、選択したノードが想定するピアリングトポロジーでルーター `10.80.1.1` に到達できることを前提としています。ラックやループバックが異なる場合は、個別の重複しないセレクターと、レビュー済みのマルチホップ設定が必要になることがあります。TCP179、ASN、認証、ルートフィルター、ネゴシエートされたタイマー、graceful restart 中の古いルートの動作について、ネットワーク所有者のレビューが必要です。

BGP セッションが確立しただけでは、意図したプレフィックスが広告され、受け入れられ、ルーターの転送テーブルに登録されたことの証明にはなりません。Cilium BGP コントロールプレーンは到達性を広告しますが、カーネル／アンダーレイのすべてのルーティングを置き換えるものではありません。

```bash
cilium --context "$KUBE_CONTEXT" bgp peers
cilium --context "$KUBE_CONTEXT" bgp routes
kubectl --context "$KUBE_CONTEXT" --request-timeout=15s \
  get ciliumbgpclusterconfigs,ciliumbgppeerconfigs,ciliumbgpadvertisements -o json |
  jq '[.items[]|{kind,name:.metadata.name,status:.status}]'
```

#### ASN とルーター構成

RFC6996 のプライベート範囲は **64512–65534** と **4200000000–4294967294** です。以前の「16ビット範囲のみ」という包括的なルールは誤りでした。1–64511 のすべての値を自由に使えるパブリック ASN と表現しないでください。パブリック／予約済み／文書用の割り当てには、それぞれ独自の規則があります。

既存の、調整済みのネットワーク ASN を使用してください。以下の例では、`localASN=65001` は Cilium ノードを、`peerASN=65000` はそのオンプレミスルーターを表します。TGW の ASN は別の上流との関係です。TGW が存在するだけで Cilium が自動的にピアリングするわけではありません。Site-to-Site VPN の BGP は、設定された VPN／customer gateway 経路で終端します。TGW Connect は、それとは別のトランスポート／設計です。

以下のベンダー別フラグメントは、デバイスでテスト済みの構成ではなく、説明用の出発点です。プラットフォーム／バージョン固有のインポート／エクスポート用プレフィックスフィルター、制限、復旧手順を含めて、ルーター管理者を通じてマージしてください。稼働中のルーターのグローバル ASN を無差別に変更しないでください。

**Cisco IOS / IOS-XE**

```text
router bgp 65000
 neighbor 10.80.1.10 remote-as 65001
 neighbor 10.80.1.10 description "EKS Hybrid Node - Cilium BGP"
 !
 address-family ipv4 unicast
  neighbor 10.80.1.10 activate
  neighbor 10.80.1.10 soft-reconfiguration inbound
 exit-address-family
```

**Cisco NX-OS (Nexus)**

```text
router bgp 65000
  address-family ipv4 unicast
  neighbor 10.80.1.10
    remote-as 65001
    description EKS-Hybrid-Cilium
    address-family ipv4 unicast
      soft-reconfiguration inbound
```

**Juniper Junos (MX / QFX / SRX)**

```text
set protocols bgp group eks-hybrid type external
set protocols bgp group eks-hybrid peer-as 65001
set protocols bgp group eks-hybrid neighbor 10.80.1.10 description "EKS Hybrid Node"
set protocols bgp group eks-hybrid family inet unicast
set routing-options autonomous-system 65000
```

**Arista EOS**

```text
router bgp 65000
   neighbor 10.80.1.10 remote-as 65001
   neighbor 10.80.1.10 description EKS-Hybrid-Cilium
   !
   address-family ipv4
      neighbor 10.80.1.10 activate
```

**MikroTik RouterOS 7.20+**

```text
/routing/bgp/instance
add name=hybrid as=65000
/routing/bgp/connection
add name=hybrid-node-001 instance=hybrid remote.address=10.80.1.10 remote.as=65001 local.role=ebgp address-families=ip disabled=yes
# Review input/output filters and routing before enabling the connection.
```

**FRRouting (FRR)、参照バージョン10.7.1**

```text
ip prefix-list HYBRID_PODS seq 10 permit 10.85.0.0/16 ge 25 le 25
route-map FROM_HYBRID permit 10
 match ip address prefix-list HYBRID_PODS
route-map TO_HYBRID deny 10
router bgp 65000
 bgp router-id 10.80.1.1
 bgp ebgp-requires-policy
 neighbor 10.80.1.10 remote-as 65001
 address-family ipv4 unicast
  neighbor 10.80.1.10 activate
  neighbor 10.80.1.10 route-map FROM_HYBRID in
  neighbor 10.80.1.10 route-map TO_HYBRID out
 exit-address-family
```

RouterOS 7.20+ では BGP インスタンスが明示的に定義されています。FRR の従来のデフォルトでは eBGP ポリシーが必須です。フィルターがないままセッションが確立すると、`(Policy)` と表示され、ルートが交換されない場合があります。FRR の例では、レビュー済みの `/25` Pod ブロックだけを受け入れ、Cilium にはルートを一切エクスポートしません。実際の IPAM 設計と上流ルーティングに合わせてフィルターを調整してください。

### オプション2: 静的ルート

![静的な Pod プレフィックスルートの例。現在の状態から次ホップを割り出してください。](../.gitbook/assets/en-eks-hybrid-nodes-02-network-configuration-2.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-02-network-configuration-2.html)

Cilium の**cluster-pool IPAM** では、割り当て済みの `CiliumNode.spec.ipam.podCIDRs` をすべて確認してください。割り当てがノード登録順に行われるとは限りません。幾何学的には `/16` に `/25` ブロックが512個含まれ、各 `/25` には128個のアドレスがあります。しかし、サポート対象ノードが512台であることや、各ノードでアプリケーション用 Pod IP が128個使えることを保証するものではありません。予約済みアドレス、ノード／CNI の使用量、kubelet／リソース上限も関係します。

これはレビュー済みの新しいプール向けの Cilium Helm 値フラグメントであり、kubelet 全体の `podCIDR` 設定ではありません。移行の近道として、既存の割り当て済み CIDR やブロックサイズを変更しないでください。

```yaml
ipam:
  mode: cluster-pool
  operator:
    clusterPoolIPv4PodCIDRList:
    - 10.85.0.0/16
    clusterPoolIPv4MaskSize: 25
```

次ホップとして `.addresses[0]` を使わないでください。これは Cilium 内部アドレスである可能性があります。次の例では、Kubernetes Node の IPv4 InternalIP との照合、承認済みのリモート範囲に対するすべての Pod プレフィックスの検証、重複／状態欠落の検出を行い、実行可能なシェルスクリプトではなく**JSON の候補**を生成します。

```bash
kubectl --context "$KUBE_CONTEXT" --request-timeout=15s get nodes \
  -l eks.amazonaws.com/compute-type=hybrid -o json |
  jq '{items:[.items[]|{metadata:{name:.metadata.name,uid:.metadata.uid},
       status:{addresses:.status.addresses}}]}' > "$WORK_DIR/hybrid-nodes.json"
kubectl --context "$KUBE_CONTEXT" --request-timeout=15s get ciliumnodes.cilium.io -o json |
  jq '{items:[.items[]|{metadata:{name:.metadata.name,uid:.metadata.uid},
       spec:{addresses:.spec.addresses,ipam:{podCIDRs:.spec.ipam.podCIDRs}}}]}' \
  > "$WORK_DIR/cilium-nodes.json"
```
```bash
python3 - <<'PY'
import ipaddress, json, os
from pathlib import Path
folder = Path(os.environ["WORK_DIR"])
network = json.loads((folder / "cluster.json").read_text())["cluster"]["remoteNetworkConfig"]
node_ranges = [ipaddress.ip_network(c, strict=True) for n in network["remoteNodeNetworks"] for c in n["cidrs"]]
pod_ranges = [ipaddress.ip_network(c, strict=True) for n in network.get("remotePodNetworks", []) for c in n["cidrs"]]
if not pod_ranges:
    raise SystemExit("A reviewed routable remote Pod range is required for this route plan")
nodes = {n["metadata"]["name"]: n for n in json.loads((folder / "hybrid-nodes.json").read_text())["items"]}
claims = json.loads((folder / "cilium-nodes.json").read_text())["items"]
rows, seen = [], []
for item in claims:
    name = item["metadata"]["name"]
    if name not in nodes:
        continue
    node = nodes[name]
    ips = [ipaddress.ip_address(a["address"]) for a in node["status"]["addresses"]
           if a["type"] == "InternalIP" and ":" not in a["address"]]
    if len(ips) != 1 or not any(ips[0] in n for n in node_ranges):
        raise SystemExit(f"Review the unique IPv4 InternalIP and remote-node range for {name}")
    cilium_ips = [ipaddress.ip_address(a["ip"]) for a in item["spec"].get("addresses", [])
                  if a["type"] == "InternalIP" and ":" not in a["ip"]]
    if cilium_ips != ips:
        raise SystemExit(f"Kubernetes/Cilium InternalIP mismatch for {name}")
    cidrs = item["spec"]["ipam"].get("podCIDRs") or []
    if not cidrs:
        raise SystemExit(f"No allocated cluster-pool Pod CIDRs for {name}; do not invent a route")
    for raw in cidrs:
        cidr = ipaddress.ip_network(raw, strict=True)
        if cidr.version != 4 or not any(cidr.subnet_of(p) for p in pod_ranges):
            raise SystemExit(f"Unapproved Pod CIDR for {name}: {cidr}")
        if any(cidr.overlaps(previous) for previous in seen):
            raise SystemExit("Overlapping or duplicate Pod routes require investigation")
        seen.append(cidr)
        rows.append({"node": name, "nodeUID": node["metadata"]["uid"],
                     "ciliumNodeUID": item["metadata"]["uid"], "destination": str(cidr), "nextHop": str(ips[0])})
if set(nodes) != {row["node"] for row in rows}:
    raise SystemExit("Some hybrid nodes have no matching Cilium allocation")
(folder / "reviewed-route-candidates.json").write_text(json.dumps(rows, indent=2) + "\n")
print(json.dumps(rows, indent=2))
PY
```

これは cluster-pool IPAM 向けのある時点の計画であり、ノード ID をアトミックにリースするものでも、ルーティングコントローラーでもありません。変更前に再検証してください。Calico BlockAffinity は別のモデルです。この生成スクリプトをそのまま再利用するのではなく、その状態、借用／プールの動作、実際のルートを確認してください。

管理者のレビュー後、手動のルーター構文は次のようになります。

```text
# Illustrative syntax after validating the route plan on the intended router:
# Linux
ip route add 10.85.0.0/25 via 10.80.1.10
# Cisco IOS / IOS-XE
ip route 10.85.0.0 255.255.255.128 10.80.1.10 name hybrid-node-001-pods
# FRR
ip route 10.85.0.0/25 10.80.1.10
```

実際のネットワークマネージャー／デバイス構成を通じて変更を永続化してください。`up ip route ...` の行は ifupdown のスタンザに記述するものであり、単独の Bash スクリプトに記述するものでも、すべての現代的な Linux ネットワークマネージャーに共通するものでもありません。静的ルートには、ドリフト／障害の追跡が必要です。以前の「1～5ノード」という閾値は計画上の目安であり、技術的な制限ではありません。

### オプション3: ARP プロキシ

AWS は、プロキシ ARP を可能な L2 アプローチとして説明しています。この方法には、適切なオンリンクの近隣検出動作と、明示的に構成された CNI／ホスト実装が必要です。Cilium を一般的に有効化しただけでは、この経路の準備が整った証明にはなりません。

![検証済みの L2／オンリンク設計におけるプロキシ ARP の概念図。上流ルートは引き続き必要です。](../.gitbook/assets/en-eks-hybrid-nodes-02-network-configuration-3.png)

[🔍 インタラクティブな図を表示](https://www.atomai.click/kubernetes-docs/archmaps/en-eks-hybrid-nodes-02-network-configuration-3.html)

ARP ブロードキャストは TGW/VPN/DX のレイヤー3ルーティングを通過しません。このオプションでも、VPC/WAN の戻りルート要件はなくなりません。BGP／静的ルート設計を置き換える前に、実際の L2 動作とフェイルオーバーを検証してください。

## ネットワークポリシー

ポリシーの動作は、選択対象、方向、適用するデータプレーンによって異なります。Kubernetes NetworkPolicy の許可ルールは加算的です。別の一致ポリシーがトラフィックを許可する場合があります。Cilium の明示的な拒否と L7 の動作には、それぞれ個別の評価が必要です。以下の例は、制御された namespace でテストする代替案です。すべての許可ルールを重ねれば厳格な動作になる、という指示ではありません。

### Kubernetes NetworkPolicy

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-frontend-to-backend
  namespace: bookinfo
spec:
  podSelector:
    matchLabels:
      app: reviews
  policyTypes:
  - Ingress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          app: productpage
    ports:
    - protocol: TCP
      port: 9080
```

これは `reviews` への Ingress を選択し、同じ namespace 内で一致する `productpage` Pod からの TCP9080 を許可します。すべての Pod／方向を分離するものでも、他のすべてのポリシーを上書きするものでもありません。

### CiliumNetworkPolicy と L7

```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: allow-frontend-to-backend
  namespace: bookinfo
spec:
  endpointSelector:
    matchLabels:
      app: reviews
  ingress:
  - fromEndpoints:
    - matchLabels:
        app: productpage
        k8s:io.kubernetes.pod.namespace: bookinfo
    toPorts:
    - ports:
      - port: '9080'
        protocol: TCP
```
```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: frontend-http-contract
  namespace: bookinfo
spec:
  endpointSelector:
    matchLabels:
      app: reviews
  ingress:
  - fromEndpoints:
    - matchLabels:
        app: productpage
        k8s:io.kubernetes.pod.namespace: bookinfo
    toPorts:
    - ports:
      - port: '9080'
        protocol: TCP
      rules:
        http:
        - method: GET
          path: /api/v1/.*
```

HTTP ルールは、無制限の L4 許可ルールに自動的に制限を追加するものではなく、その代替です。実際のアプリケーションパスを使用してください。HTTP 検査には適切な可視性が必要です。暗号化されたメッシュ／TLS トラフィックを自動的に検査できるわけではありません。

### DNS ベースの送信トラフィック

独立した `external-api-client` の例では、**Cilium が識別した CoreDNS Pod** 経由の DNS と、観測された API アドレスへの HTTPS を許可します。

```yaml
apiVersion: cilium.io/v2
kind: CiliumNetworkPolicy
metadata:
  name: allow-external-api
  namespace: bookinfo
spec:
  endpointSelector:
    matchLabels:
      app: external-api-client
  egress:
  - toEndpoints:
    - matchLabels:
        k8s:io.kubernetes.pod.namespace: kube-system
        k8s:k8s-app: kube-dns
    toPorts:
    - ports:
      - port: '53'
        protocol: ANY
      rules:
        dns:
        - matchPattern: '*'
  - toFQDNs:
    - matchName: api.example.com
    toPorts:
    - ports:
      - port: '443'
        protocol: TCP
```

実際のリゾルバー／ID 構成を確認してください。NodeLocal DNS、ホスト DNS、または Cilium が管理していないエンドポイントには、別のサポート対象ルールが必要になる場合があります。FQDN の IP 観測はリモート API の認証ではありません。DNS キャッシュと共有アドレスを考慮してください。Cilium 固有の L7/FQDN 機能は、AWS が示すデフォルトの Kubernetes NetworkPolicy サポート範囲を超えています。

## Webhook の構成

一般的な直接ルーティング設計では、コントロールプレーンから Webhook Pod IP に到達できる必要があります。適切な Pod 戻り経路がない場合は、適切な場所にクラウドホスト型コンポーネントを配置してください。代替のゲートウェイ／プロキシ設計は個別に検証してください。

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
      - matchExpressions:
        - key: eks.amazonaws.com/compute-type
          operator: NotIn
          values:
          - hybrid
```

これは Pod テンプレートの affinity フラグメントであり、完全な Deployment ではありません。`NotIn hybrid` 条件だけでは、一致する正常なクラウド容量や、その他すべてのスケジューリング制約が存在する証拠にはなりません。

AWS Load Balancer Controller、CloudWatch/ADOT Operator、cert-manager には Webhook の配置要件があります。これらの Operator と、ノードコレクターを区別してください。**Metrics Server は集約 API Service であり、Admission Webhook ではありません**が、コントロールプレーンから Pod への到達性は依然として必要です。Pod の phase だけでなく、実際の API 呼び出しと Webhook をテストしてください。

## 読み取り専用の接続診断

### Kubernetes API の TLS とタイミング

```bash
set -euo pipefail
endpoint=$(jq -er '.cluster.endpoint' "$WORK_DIR/cluster.json")
case "$endpoint" in https://*) ;; *) printf 'HTTPS endpoint required.\n' >&2; exit 1;; esac
jq -er '.cluster.certificateAuthority.data' "$WORK_DIR/cluster.json" |
  base64 --decode > "$WORK_DIR/cluster-ca.pem"
openssl x509 -in "$WORK_DIR/cluster-ca.pem" -noout >/dev/null
curl --silent --show-error --connect-timeout 5 --max-time 15 \
  --cacert "$WORK_DIR/cluster-ca.pem" --output "$WORK_DIR/api-response.txt" \
  --write-out '{"httpCode":%{http_code},"remoteIP":"%{remote_ip}","dnsTotalSeconds":%{time_namelookup},"connectTotalSeconds":%{time_connect},"tlsTotalSeconds":%{time_appconnect},"totalSeconds":%{time_total}}\n' \
  "$endpoint/readyz" > "$WORK_DIR/api-timing.json"
cat "$WORK_DIR/api-timing.json"
```

クラスター CA とホスト名は検証に成功する必要があります。HTTP401/403 応答は、TLS エンドポイントに到達できる一方で認可が不足していることを示す場合がありますが、アプリケーションのヘルスチェックが成功したことを意味するものではありません。curl のタイミングフィールドは累積された各段階の時間であり、純粋な RTT の測定値ではありません。ICMP ping に応答がないだけでは、EKS API が停止している証拠にはなりません。

### VPN の状態とメトリクス

```bash
: "${VPN_ID:?Select the reviewed VPN connection}"
: "${TUNNEL_IP:?Select its actual AWS tunnel outside IP}"
check_account
# Select telemetry only: do not dump customer gateway configuration or pre-shared keys.
aws ec2 describe-vpn-connections --region "$AWS_REGION" --vpn-connection-ids "$VPN_ID" \
  --query 'VpnConnections[].{id:VpnConnectionId,state:State,telemetry:VgwTelemetry}' \
  --output json > "$WORK_DIR/vpn-state.json"
jq -e --arg ip "$TUNNEL_IP" 'length==1 and any(.[0].telemetry[]?; .OutsideIpAddress==$ip)' \
  "$WORK_DIR/vpn-state.json" >/dev/null
export VPN_ID TUNNEL_IP
python3 - <<'PY'
import ipaddress, json, os
from datetime import datetime, timedelta, timezone
from pathlib import Path
ipaddress.ip_address(os.environ["TUNNEL_IP"])
now = datetime.now(timezone.utc)
end = now.replace(minute=now.minute - now.minute % 5, second=0, microsecond=0)
body = {"Namespace": "AWS/VPN", "MetricName": "TunnelState",
        "Dimensions": [{"Name": "VpnId", "Value": os.environ["VPN_ID"]},
                       {"Name": "TunnelIpAddress", "Value": os.environ["TUNNEL_IP"]}],
        "StartTime": (end - timedelta(minutes=15)).isoformat(), "EndTime": end.isoformat(),
        "Period": 300, "Statistics": ["Minimum", "Maximum"]}
(Path(os.environ["WORK_DIR"]) / "vpn-metric-request.json").write_text(json.dumps(body, indent=2) + "\n")
PY
aws cloudwatch get-metric-statistics --region "$AWS_REGION" \
  --cli-input-json "file://$WORK_DIR/vpn-metric-request.json" --output json \
  > "$WORK_DIR/vpn-metric-result.json"
jq '{label:.Label,datapoints:(.Datapoints|sort_by(.Timestamp))}' "$WORK_DIR/vpn-metric-result.json"
```

`available` は VPN リソースの状態であり、トンネルの健全性ではありません。TunnelState は UP/static または ESTABLISHED/BGP の場合に1、それ以外では0です。集計値が小数になる場合があります。データが存在しない状態と DOWN を区別し、両方のトンネル、ルート、実際のワークロード動作を確認してください。このクエリでは customer gateway の構成や事前共有鍵を出力しません。

AWS が一般に推奨する接続性の目安は、**帯域幅100 Mbps、RTT 200ms 以下**です。VPN と Direct Connect を選択する際は、回線の公称帯域幅に加えて、実際の往復遅延、パケット損失、フェイルオーバー経路、ワークロードの応答時間を評価してください。

## 参考資料

- [ハイブリッドネットワーキング](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-networking.html)
- [EKS PrivateLink: 管理、OIDC、コンソールのエンドポイント](https://docs.aws.amazon.com/eks/latest/userguide/vpc-interface-endpoints.html)
- [S3 インターフェイスエンドポイントとプライベート DNS](https://docs.aws.amazon.com/AmazonS3/latest/userguide/privatelink-interface-endpoints.html)
- [Roles Anywhere のエンドポイントポリシー](https://docs.aws.amazon.com/rolesanywhere/latest/userguide/vpc-interface-endpoints.html)
- [現行のハイブリッド CNI サポート](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cni.html)
- [AWS のハイブリッド BGP 手順](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-cilium-bgp.html)
- [混在モードの DNS と Webhook](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-webhooks.html)
- [ハイブリッドルーティングの概念](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-concepts-kubernetes.html)
- [ハイブリッドトラフィックフローのリファレンス](https://docs.aws.amazon.com/eks/latest/userguide/hybrid-nodes-concepts-traffic-flows.html)
- [Cilium 1.18.3 のルーティングソース](https://github.com/cilium/cilium/blob/v1.18.3/Documentation/network/concepts/routing.rst)
- [Cilium 1.18.3 の DNS ポリシーソース](https://github.com/cilium/cilium/blob/v1.18.3/Documentation/security/dns.rst)
- [RFC6996 プライベート ASN](https://www.rfc-editor.org/rfc/rfc6996.html)
- [RouterOS BGP リファレンス](https://help.mikrotik.com/docs/spaces/ROS/pages/328220/BGP)
- [FRR 10.7.1 BGP リファレンスソース](https://github.com/FRRouting/frr/blob/frr-10.7.1/doc/user/bgp.rst)
- [VPN メトリクス](https://docs.aws.amazon.com/vpn/latest/s2svpn/monitoring-cloudwatch-vpn.html)
- [Kubernetes 1.36.5 kubelet サーバーソース](https://github.com/kubernetes/kubernetes/blob/v1.36.5/pkg/kubelet/server/server.go)
- [Kubernetes NetworkPolicy のセマンティクス](https://kubernetes.io/docs/concepts/services-networking/network-policies/)


< [前へ: 前提条件](01-prerequisites.md) | [目次](./README.md) | [次へ: インターネット接続を制限した環境のセットアップ](03-airgap-setup.md) >
