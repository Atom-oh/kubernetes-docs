# Pod의 Node 자격 증명 접근 차단과 세션 회수

> **re:Invent 2026 시리즈 · 28편**\
> **측정 환경**: 서울 리전, EKS 1.37, AMI `1.37.4-20261220`(arm64), VPC CNI 1.23.3, EKS Pod Identity Agent add-on 1.4.1\
> **측정일**: 2026년 12월 26일\
> **마지막 업데이트**: 2026년 12월 28일

Pod가 IMDS(`169.254.169.254`)에 닿으면 Node IAM role의 임시 자격 증명을 받습니다. Pod Identity나 IRSA로 앱에 별도 role을 줘도 SDK가 그 role을 먼저 쓸 뿐이며, 이 경로는 따로 막아야 합니다. 이 문서는 자기 cluster의 점검, 차단, 회수, 복구 순서를 다룹니다.

```mermaid
flowchart LR
  P[일반 Pod] -->|2 hop| N[Node network]
  H[hostNetwork Pod] -->|1 hop| N
  N --> I[IMDS 169.254.169.254]
  I --> R[Node role 임시 자격 증명]
```

## 1. 점검

아래 명령은 확인용 임시 Pod를 만들 뿐, 설정은 바꾸지 않습니다. Node role의 ARN이 나오면 열려 있고, `Unable to locate credentials`면 그 Node에서는 막힌 것입니다. 결과는 Pod가 배치된 Node에 따라 다를 수 있습니다.

```bash
kubectl run imds-check --rm -i --restart=Never --image=public.ecr.aws/aws-cli/aws-cli:2.35.11 \
  -- sts get-caller-identity --query Arn --output text
```

켜진 Node의 `MetadataOptions`와 **앞으로 켤 Node**의 launch template, Karpenter `EC2NodeClass.spec.metadataOptions`를 함께 확인합니다. 글의 [점검 스크립트](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/pod-node-credentials)는 `HttpTokens=required`이면서 `HttpPutResponseHopLimit=1`일 때만 막힘으로 셉니다(metadata endpoint를 끈 경우 제외). 값이 없으면 "모름"입니다. 예외로 launch template 없이 만든 AL2023 managed node group은 문서 기본값을 믿고 막힘으로 셉니다.

| 생성 방법 (AL2023) | hop limit 기본값 | 근거 |
|---|---|---|
| EKS API managed node group(launch template 없음 또는 값 미지정) | 1 | 측정(방법당 Node 1대) |
| eksctl managed node group | 2 | 측정, eksctl 소스 |
| custom AMI를 지정한 launch template | 2 | AWS 문서 |
| Karpenter | 1 | Karpenter 문서 |
| EKS Auto Mode | 1(변경 불가) | AWS 문서 |

기본값은 생성 방법과 AMI에 따라 다르므로 기대지 말고 두 값을 launch template에 명시합니다.

## 2. 차단

### hop limit 1

```bash
aws ec2 modify-instance-metadata-options --instance-id <instance-id> \
  --http-tokens required --http-put-response-hop-limit 1
```

앞으로 켤 Node는 launch template 새 버전에 같은 값을 적고 `aws eks update-nodegroup-version`으로 교체합니다. launch template 없이 만든 group은 새 group으로 옮겨야 합니다. eksctl로 새 group을 만들 때는 `disablePodIMDS: true`를 씁니다. 두 값은 **함께** 설정합니다. hop limit은 IMDSv2 token 응답의 제한이며, 측정에서 hop limit 1이어도 token 없는 GET의 응답(401)은 Pod까지 도달했습니다. IMDSv1을 허용한 Node에서의 동작은 측정하지 않았습니다. `hostNetwork` Pod는 hop limit으로 막히지 않습니다.

| 설정 (IMDSv2 필수) | 일반 Pod | hostNetwork Pod |
|---|---|---|
| hop limit 2 | 자격 증명 획득 30/30 | 획득 30/30 |
| hop limit 1 | 획득 실패 15/15 | **획득 15/15(막히지 않음)** |

변경 전에 metadata에서 Region·VPC ID를 읽는 workload를 확인합니다. 예를 들어 AWS Load Balancer Controller는 hop limit 2 이상 또는 `--aws-region`과 `--aws-vpc-id` 지정을 요구합니다.

### NetworkPolicy는 보조 수단

```yaml
apiVersion: networking.k8s.aws/v1alpha1
kind: ClusterNetworkPolicy
metadata: {name: block-imds}
spec:
  tier: Admin
  priority: 10
  subject: {namespaces: {}}
  egress:
    - name: deny-imds
      action: Deny
      to:
        - networks: [169.254.169.254/32]
```

VPC CNI의 network policy 기능을 켜야 하며 `ClusterNetworkPolicy`는 VPC CNI 1.21.1 이상이 필요합니다. 한계는 다음과 같습니다.

- 기본 `standard` mode에서 새 Pod 20개 중 17개(`ClusterNetworkPolicy`는 18개)가 시작 후 약 0.9초 동안 IMDS에 닿았습니다. `strict` mode는 측정하지 않았습니다.
- 이미 받은 자격 증명은 정책 적용 뒤에도 통했습니다(S3 읽기 135/135).
- `169.254.0.0/16` 전체를 막으면 `169.254.170.23`을 쓰는 Pod Identity가 실패합니다(9/9).
- 표준 `NetworkPolicy`는 namespace 단위이며 허용 규칙의 합집합이 적용됩니다.

## 3. 회수: 발급 시각 기준 Deny

경로를 막아도 이미 발급된 자격 증명은 만료까지 유효합니다. **먼저 차단하고, 그다음 회수합니다.** 막지 않고 회수하면 IMDS가 새 자격 증명을 내줍니다(hop limit 2에서 6대 중 5대가 5분 안에 다시 획득).

> **영향**: 이 정책은 같은 role을 쓰는 **모든 Node**의 현재 세션을 끊습니다. 4절의 장애를 먼저 검토하고, 승인된 사고 대응 절차에서 실행합니다.

```bash
cutoff=$(date -u +%Y-%m-%dT%H:%M:%SZ)
aws iam put-role-policy --role-name <node-role> --policy-name RevokeOlderSessions \
  --policy-document '{"Version":"2012-10-17","Statement":[{"Effect":"Deny","Action":"*","Resource":"*",
    "Condition":{"DateLessThan":{"aws:TokenIssueTime":"'$cutoff'"}}}]}'
```

IAM은 eventual consistency라 즉시 끊기지 않습니다. 12분 관찰 4회, Node 2대의 마지막 성공 시점입니다.

| 호출 | 중앙값 | 최댓값 |
|---|---:|---:|
| EC2 조회 | 34초 | 1분 27초 |
| ECR 로그인 | 35초 | 4분 37초 |
| S3 읽기 | 9분 41초 | 9분 46초 |

S3는 거부와 성공이 섞였고 10분 이후에는 성공이 없었습니다. 한 번의 `AccessDenied`를 완료로 보지 않고 CloudTrail을 약 20분 동안 계속 확인합니다. S3 객체 읽기는 data event를 켠 경우에만 남습니다. 다음도 별도로 처리합니다.

- `sts:GetCallerIdentity`는 거부 정책으로 막을 수 없고 EKS의 Node 인증이 이 호출을 씁니다. 만료까지 cluster API 접근 경로가 남을 수 있으므로(문서 기반 추론, 미측정) control plane audit log를 확인합니다. audit log는 기본으로 꺼져 있어 미리 켠 경우에만 남습니다.
- 문제의 Pod가 쓰던 IRSA·Pod Identity role의 세션을 회수합니다. 훔친 Node 자격 증명이나 그 role로 assume한 다른 role의 세션도 각 role에서 따로 회수합니다.
- 정책은 옛 자격 증명과 그것으로 받은 ECR 로그인(12시간)이 만료된 뒤에 제거합니다.

## 4. 회수 뒤 정상 Node의 장애와 복구

Node는 계속 `Ready`로 보이고, 고장은 새 Pod를 띄울 때 드러납니다(조건별 Node 1~2대, 1회 관찰).

| 대상 | 증상 | 그대로 둔 Node의 회복 |
|---|---|---|
| 새 Pod IP | `failed to assign an IP address to container` | 약 22분 |
| Pod Identity | 자격 증명 실패 | 약 60분 |
| Image pull | `403` | 4시간 18분(같은 image 기준. 회수 전에 받은 적 없는 다른 repository의 image는 관찰을 마친 4시간 22분까지 `403`) |
| Node role을 쓰는 앱 | 거부 지속 | 관찰 종료(4시간 22분)까지 |

kubelet과 agent가 캐시한 자격 증명을 계속 쓰기 때문입니다. **Node 재부팅(2대, 1~3분)과 새 Node 추가는 바로 정상화됐습니다.** 같은 instance profile 재연결은 효과가 없었고, system Pod 재시작은 `imagePullPolicy: Always`인 agent가 `ImagePullBackOff`에 빠져 더 나빠졌습니다.

## 5. 대응 순서

```mermaid
flowchart TD
  A[1. 모든 Node hop limit 1 + 문제 Pod 격리] --> B[2. 발급 시각 Deny와 CloudTrail·audit log 관찰]
  B --> C[3. 조사 Node 분리 보존, 새 template으로 순차 교체]
  C --> D[4. Node role의 앱 권한을 IRSA·Pod Identity로 이전]
```

Node group마다 role을 분리하면 회수의 영향 범위가 줄어듭니다. 권한 이전은 [EKS workload identity 마이그레이션](./17-eks-workload-identity-migration.md)을 참고합니다. GuardDuty의 instance credential 유출 finding은 AWS 밖 또는 다른 계정에서의 사용이 대상이며, 같은 Node의 Pod가 쓰는 경우는 해당하지 않습니다.

## 6. 한계

IMDSv1 허용 Node, 회수 뒤 cluster API 로그인, 기존 eksctl node group 수정, 다른 Region·version, 대규모 cluster는 확인하지 않았습니다. GuardDuty 탐지, `strict` mode, custom AMI·Karpenter·Auto Mode 기본값은 문서 기준입니다. 이 시험은 자체 cluster와 가짜 데이터로 수행했고 자격 증명을 Node 밖으로 옮기지 않았습니다.

## 참고 자료

- [파드가 가져간 노드 권한의 차단과 회수](https://blog.atomai.click/pod-node-credentials/) · [스크립트와 원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/pod-node-credentials)
- [EC2 instance metadata options](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/configuring-instance-metadata-options.html)
- [EKS identity and access best practices](https://docs.aws.amazon.com/eks/latest/best-practices/identity-and-access-management.html)
- [VPC CNI network policy](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy-configure.html)
- [Revoke IAM role temporary credentials](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_use_revoke-sessions.html)

[퀴즈](../quizzes/security/30-node-credential-exposure-response-quiz.md)
