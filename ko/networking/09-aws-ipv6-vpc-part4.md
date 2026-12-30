# AWS IPv6와 VPC 연결 Part 4: EKS IPv6 cluster

> **마지막 업데이트**: 2026년 12월 30일

VPC의 IPv6가 EKS의 Pod·Service 주소와 egress에 어떻게 이어지는지 정리합니다. cluster 생성 YAML과 VPC CNI 설치·업그레이드는 [Amazon VPC CNI의 IPv6 절](01-vpc-cni.md#ipv6-클러스터-구성)에 있습니다. CLI 명령은 **실행하지 않은 예시**입니다. 기준 문서는 [EKS IPv6](https://docs.aws.amazon.com/eks/latest/userguide/cni-ipv6.html)입니다.

## 1. 전제와 제약

- IP family는 **cluster를 만들 때만** 정하고 바꿀 수 없습니다. 기존 IPv4 cluster를 IPv6로 업그레이드할 수 없습니다.
- EKS는 dual-stack Pod와 Service를 지원하지 않습니다. IPv6 cluster의 Pod와 Service는 IPv6 주소만 Kubernetes에 보고됩니다.
- VPC와 subnet에는 IPv4와 IPv6 CIDR이 모두 필요합니다. node subnet은 IPv6 자동 할당을 켜야 합니다.
- node는 Nitro 기반 EC2 또는 Fargate입니다. Windows, custom networking, Outposts, FSx for Lustre는 지원하지 않습니다.
- security groups for Pods는 EC2 node의 IPv6 cluster에서 VPC CNI 1.16.0 이상이면 사용할 수 있습니다([Security groups for Pods](https://docs.aws.amazon.com/eks/latest/userguide/security-groups-for-pods.html)).
- CNI IAM role(또는 node role)에 [IPv6용 IAM policy](https://docs.aws.amazon.com/eks/latest/userguide/cni-iam-role.html)가 필요합니다. `AmazonEKS_CNI_Policy`는 IPv4용 권한입니다.

## 2. 주소 할당

| 대상 | 주소 |
|---|---|
| Node | IPv4와 IPv6 모두 |
| Pod (EC2 node) | subnet IPv6 CIDR에서 ENI에 붙인 `/80` prefix 안의 주소(IPv4 prefix delegation은 `/28`) |
| Pod (Fargate) | subnet CIDR의 IPv6 주소. subnet에 사용 가능한 IPv4 주소가 없으면 새 Pod를 schedule할 수 없음 |
| Service (ClusterIP) | EKS가 `fc00::/7`(ULA)에서 정한 대역. 직접 지정 불가 |

IPv6 cluster의 EC2 node에서 VPC CNI는 prefix 할당 방식만 사용합니다. `/80`에는 ENI당 충분한 주소가 있어 IP 고갈이 Pod 수의 제약이 되지 않습니다. 그래도 node의 CPU, memory와 max Pods 설정은 그대로 제약입니다. managed node group은 권장 값을 계산하고, custom AMI나 self-managed node는 직접 지정해야 합니다([IPv6 best practices](https://docs.aws.amazon.com/eks/latest/best-practices/ipv6.html)).

## 3. Pod egress

![EKS node의 Pod는 IPv6 주소와 host-local IPv4 주소를 가진다. IPv6 목적지는 Pod 주소를 유지한 채 egress-only internet gateway로 나가고, IPv4 목적지는 node primary ENI의 IPv4로 SNAT된 뒤 NAT gateway로 나간다.](../.gitbook/assets/ko-networking-09-aws-ipv6-vpc-part4-0.svg)

- **IPv6 목적지**: Pod의 IPv6 주소를 유지합니다. node 주소로 바꾸지 않습니다. VPC 밖으로는 subnet route에 따라 internet gateway나 egress-only internet gateway로 갑니다. private node subnet에는 `::/0` → egress-only internet gateway를 둡니다.
- **IPv4 목적지**: Pod에는 host-local CNI plugin이 주는 IPv4 보조 주소가 있습니다. 이 주소는 control plane에 보고되지 않고, node의 primary ENI IPv4 주소로 SNAT됩니다. 그래서 EKS IPv6 cluster에서는 **IPv4 대상 접속에 DNS64·NAT64가 필요하지 않습니다**. internet의 IPv4 대상에는 node subnet의 IPv4 route(NAT gateway 등)가 그대로 필요합니다.

DNS64를 켠 subnet에 EKS node를 두면 IPv4 전용 이름이 `64:ff9b::/96`으로 해석되어 node SNAT 경로가 아니라 NAT64 경로를 사용합니다. AWS는 위의 node SNAT 방식에는 EKS Pod가 실행되는 subnet의 DNS64가 꺼져 있어야 한다고 안내합니다([best practices](https://docs.aws.amazon.com/eks/latest/best-practices/ipv6.html)). 의도한 경로가 무엇인지 정하고 Flow Logs로 확인합니다.

### 보안에서 확인할 점

- IPv4 보조 interface의 트래픽에는 **NetworkPolicy가 적용되지 않습니다**. policy는 Pod의 primary interface에 적용됩니다([network policy](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy.html)). IPv6 policy만으로 외부 통신이 차단된다고 가정하면 안 됩니다.
- IPv4 egress가 필요 없으면 VPC CNI의 `ENABLE_V4_EGRESS`를, EKS Auto Mode는 [NodeClass의 `enableV4Egress`](https://docs.aws.amazon.com/eks/latest/userguide/create-node-class.html)를 `false`로 설정합니다. 기본값은 허용입니다. 먼저 IPv4 의존성을 확인합니다. `ENABLE_V4_EGRESS`는 VPC CNI v1.15.1 이상이며 **새로 만드는 Pod에만** 반영되므로, 변경 후 node를 reboot(또는 교체)해 Pod를 다시 만드는 것이 권장됩니다([VPC CNI README](https://github.com/aws/amazon-vpc-cni-k8s/blob/master/README.md)).
- IPv4로 나가는 Pod 트래픽은 Flow Logs와 외부 로그에서 node 주소로 보입니다. IPv6 트래픽은 Pod 주소 그대로 보이므로 Pod 재생성 시점까지 함께 기록해야 추적할 수 있습니다.

```yaml
# 실행하지 않은 예시: EKS Auto Mode NodeClass 일부
apiVersion: eks.amazonaws.com/v1
kind: NodeClass
metadata:
  name: ipv6-no-v4-egress
spec:
  advancedNetworking:
    enableV4Egress: false
  # role, subnet selector 등 필수 필드는 생략
```

## 4. Load balancer

[AWS Load Balancer Controller](03-aws-lb-controller.md) 2.3.1 이상에서 IPv6 Pod는 **IP target mode**로만 등록할 수 있습니다. instance mode는 쓸 수 없습니다. 아래는 internal ALB 예시입니다.

```yaml
# 실행하지 않은 예시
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

NLB는 `service.beta.kubernetes.io/aws-load-balancer-ip-address-type: dualstack` annotation을 씁니다. 외부 공개가 필요하면 load balancer를 internet-facing으로 만들기보다 CloudFront VPC origin 뒤의 internal load balancer 구성을 검토합니다.

## 5. 확인 명령

```bash
# 실행하지 않은 예시
aws eks describe-cluster --name example \
  --query 'cluster.kubernetesNetworkConfig'        # ipFamily, serviceIpv6Cidr
kubectl get pods -o wide                             # Pod IPv6 주소
kubectl get svc -o custom-columns=NAME:.metadata.name,IP:.spec.clusterIP
kubectl exec deploy/app -- ip address show           # eth0 IPv6와 IPv4 보조 interface
```

application이 `0.0.0.0`에만 bind하면 IPv6 cluster에서 readiness probe와 Service 연결이 실패합니다. `::`에 bind하는지 먼저 확인하세요.

## 확인하지 못한 것

- Pod의 IPv4 보조 interface에 security groups for Pods가 어떻게 적용되는지는 이 글에서 확인하지 못했습니다.
- 모든 EKS add-on과 연동 서비스의 IPv6 지원 여부는 확인하지 않았습니다. 사용하는 구성 요소별로 확인합니다.

## 확인 문제

[Part 4 퀴즈](../quizzes/networking/09-aws-ipv6-vpc-part4-quiz.md)

이전: [Part 3](09-aws-ipv6-vpc-part3.md)
