# AWS IPv6 と VPC 接続性 パート 4：EKS IPv6 クラスター

> **最終更新日**：2026年12月30日

このページでは、VPC IPv6 と EKS の Pod および Service のアドレス、ならびにエグレス接続について説明します。クラスター作成用 YAML と VPC CNI のインストールおよびアップグレードについては、[Amazon VPC CNI の IPv6 セクション](01-vpc-cni.md#ipv6-cluster-configuration)を参照してください。CLI コマンドは**実行していない例**です。リファレンスは [EKS IPv6](https://docs.aws.amazon.com/eks/latest/userguide/cni-ipv6.html) です。

## 1. 前提条件と制限

- IP ファミリーは**クラスター作成時にのみ**選択でき、変更できません。IPv4 クラスターを IPv6 にアップグレードすることはできません。
- EKS はデュアルスタックの Pod または Service をサポートしていません。Pod と Service の IPv6 アドレスのみが Kubernetes に報告されます。
- VPC とサブネットには IPv4 と IPv6 の両方の CIDR が必要で、ノードのサブネットでは IPv6 の自動割り当てが必要です。
- ノードは Nitro ベースの EC2 または Fargate である必要があります。Windows、カスタムネットワーキング、Outposts、FSx for Lustre はサポートされていません。
- Pod 用セキュリティグループは、VPC CNI 1.16.0 以降を使用する EC2 ノードの IPv6 クラスターで機能します（[Pod 用セキュリティグループ](https://docs.aws.amazon.com/eks/latest/userguide/security-groups-for-pods.html)）。
- CNI の IAM ロール（またはノードロール）には、[IPv6 用 IAM ポリシー](https://docs.aws.amazon.com/eks/latest/userguide/cni-iam-role.html)が必要です。`AmazonEKS_CNI_Policy` が付与するのは IPv4 のアクセス許可です。

## 2. アドレスの割り当て

| オブジェクト | アドレス |
|---|---|
| ノード | IPv4 と IPv6 の両方 |
| Pod（EC2 ノード） | サブネットの IPv6 CIDR から取得され、ENI にアタッチされた `/80` プレフィックスのアドレス（IPv4 のプレフィックス委任では `/28` を使用） |
| Pod（Fargate） | サブネット CIDR から取得した IPv6 アドレス。サブネットに空き IPv4 アドレスがない場合、新しい Pod はスケジュールできません |
| Service（ClusterIP） | EKS が `fc00::/7`（ULA）から選択する範囲。指定することはできません |

IPv6 クラスターの EC2 ノードでは、VPC CNI はプレフィックスの割り当てのみを使用します。`/80` には ENI が必要とするよりはるかに多くのアドレスが含まれるため、IP アドレスの枯渇が Pod 数の制限要因ではなくなります。ただし、ノードの CPU、メモリ、最大 Pod 数による制限は残ります。マネージドノードグループでは推奨値が計算されますが、カスタム AMI またはセルフマネージドノードでは自分で設定します（[IPv6 のベストプラクティス](https://docs.aws.amazon.com/eks/latest/best-practices/ipv6.html)）。

## 3. Pod のエグレス

![EKS ノード上の Pod は IPv6 アドレスとホストローカルの IPv4 アドレスを持ちます。IPv6 宛ての通信は Pod のアドレスを使ってエグレス専用インターネットゲートウェイを経由し、IPv4 宛ての通信はノードのプライマリ ENI の IPv4 アドレスに SNAT されて NAT ゲートウェイを経由します。](../.gitbook/assets/en-networking-09-aws-ipv6-vpc-part4-0.svg)

- **IPv6 宛ての通信**：Pod の IPv6 アドレスはノードのアドレスに変換されず、そのまま保持されます。VPC の外部では、サブネットのルートに従ってインターネットゲートウェイまたはエグレス専用インターネットゲートウェイを経由します。プライベートノードサブネットには `::/0` → エグレス専用インターネットゲートウェイを設定してください。
- **IPv4 宛ての通信**：連鎖された host-local CNI プラグインによって、Pod にセカンダリ IPv4 アドレスが割り当てられます。このアドレスはコントロールプレーンには報告されず、ノードのプライマリ ENI の IPv4 アドレスに SNAT されます。したがって、EKS IPv6 クラスターで IPv4 宛ての通信を行うために **DNS64 や NAT64 は必要ありません**。IPv4 インターネット宛ての通信には、引き続きノードサブネットの IPv4 ルート（NAT ゲートウェイなど）が必要です。

ノードが DNS64 有効のサブネットにある場合、IPv4 のみの名前は `64:ff9b::/96` に解決され、ノードの SNAT ではなく NAT64 経由になります。AWS によると、上記のノード SNAT パターンを使用するには、EKS Pod が実行されるサブネットで DNS64 を無効にする必要があります（[ベストプラクティス](https://docs.aws.amazon.com/eks/latest/best-practices/ipv6.html)）。意図する経路を決め、Flow Logs で確認してください。

### セキュリティ上の注意点

- **NetworkPolicy は** IPv4 セカンダリインターフェイス上のトラフィックには適用されません。ポリシーが適用されるのは Pod のプライマリインターフェイスです（[ネットワークポリシー](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)）。IPv6 ポリシーによって外部への通信が遮断されると想定しないでください。
- IPv4 エグレスが不要な場合は、VPC CNI の `ENABLE_V4_EGRESS` または [EKS Auto Mode NodeClass の `enableV4Egress`](https://docs.aws.amazon.com/eks/latest/userguide/create-node-class.html) を `false` に設定してください。デフォルトでは許可されています。まず IPv4 への依存関係を確認してください。`ENABLE_V4_EGRESS` には VPC CNI v1.15.1 以降が必要で、**新しく作成された Pod にのみ**影響するため、Pod を作り直すためにノードを再起動（または置き換え）することを推奨します（[VPC CNI README](https://github.com/aws/amazon-vpc-cni-k8s/blob/master/README.md)）。
- IPv4 経由で送信される Pod のトラフィックは、Flow Logs と外部ログではノードのアドレスとして記録されます。IPv6 トラフィックでは Pod のアドレスが保持されるため、追跡できるよう Pod の存続期間を記録してください。

```yaml
# Example, not run: part of an EKS Auto Mode NodeClass
apiVersion: eks.amazonaws.com/v1
kind: NodeClass
metadata:
  name: ipv6-no-v4-egress
spec:
  advancedNetworking:
    enableV4Egress: false
  # required fields such as role and subnet selectors omitted
```

## 4. ロードバランサー

[AWS Load Balancer Controller](03-aws-lb-controller.md) 2.3.1 以降では、IPv6 Pod は**IP ターゲットモード**でのみ登録できます。インスタンスモードでは登録できません。内部 ALB の例：

```yaml
# Example, not run
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: app
  annotations:
    alb.ingress.kubernetes.io/scheme: internal
    alb.ingress.kubernetes.io/target-type: ip
    alb.ingress.kubernetes.io/ip-address-type: dualstack
spec:
  ingressClassName: alb
  rules:
  - http:
      paths:
      - path: /
        pathType: Prefix
        backend:
          service:
            name: app
            port:
              number: 80
```

NLB では、`service.beta.kubernetes.io/aws-load-balancer-ip-address-type: dualstack` アノテーションを使用します。パブリックに公開する場合は、インターネット向けロードバランサーではなく、CloudFront VPC オリジンの背後に内部ロードバランサーを配置する方法を検討してください。

## 5. 確認用コマンド

```bash
# Example, not run
aws eks describe-cluster --name example \
  --query 'cluster.kubernetesNetworkConfig'        # ipFamily, serviceIpv6Cidr
kubectl get pods -o wide                             # Pod IPv6 addresses
kubectl get svc -o custom-columns=NAME:.metadata.name,IP:.spec.clusterIP
kubectl exec deploy/app -- ip address show           # eth0 IPv6 and the IPv4 secondary interface
```

`0.0.0.0` のみにバインドされたアプリケーションは、IPv6 クラスターでは Readiness Probe と Service 接続に失敗します。`::` にバインドされていることを確認してください。

## 未検証の項目

- Pod 用セキュリティグループが Pod の IPv4 セカンダリインターフェイスにどのように適用されるか。
- すべての EKS アドオンおよび統合サービスにおける IPv6 のサポート状況。使用する各コンポーネントを確認してください。

## 確認問題

[パート 4 のクイズ](../quizzes/networking/09-aws-ipv6-vpc-part4-quiz.md)

前へ：[パート 3](09-aws-ipv6-vpc-part3.md)
