# EKS workload ID의 발급, 접근 제어와 외부 API 인증

> **re:Invent 2026 시리즈 · 6·7편**\
> **상태**: IAM agent and workload identity(EKS 문서의 IAM for agents)는 2026년 12월 현재 **프리뷰**\
> **마지막 업데이트**: 2026년 12월 28일

여러 Pod가 IAM role 하나를 공유하면 role만으로는 호출자를 구분하기 어렵습니다. workload ID는 role session에 [SPIFFE](https://spiffe.io/) 형식의 이름을 추가하고, 같은 이름을 AWS 밖 API 인증에도 사용합니다. 이 문서는 AWS 공개 문서를 근거로 발급 순서, 정책, 로깅, 토큰 검증, 중단 방법을 정리합니다. 프리뷰 기능의 실측은 포함하지 않았으며, 적용 전에 링크한 문서의 최신 내용을 확인합니다.

## 1. role과 ID의 분담

| 질문 | 담당 |
|---|---|
| workload가 AWS에서 **무엇을** 할 수 있는가 | IAM role([EKS Pod Identity](../eks/05-eks-security-pod-identity.md) 또는 [IRSA](../eks/05-eks-security-irsa-oidc.md)) |
| 그 일을 하는 workload가 **누구**인가 | workload ID(SPIFFE ID) |

ID를 켜도 기존 Pod Identity association은 그대로 AWS 자격 증명을 제공합니다. AWS 안에서만 구분하려면 이미 `kubernetes-namespace`, `kubernetes-pod-name` 같은 [session tag](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-abac.html)를 `aws:PrincipalTag/…`로 쓸 수 있습니다. workload ID가 더하는 것은 AWS 안팎에서 같은 이름을 쓰는 점입니다.

| 리소스 | 설명 |
|---|---|
| provider | 발급자이자 신뢰 경계. 이름 앞부분인 trust domain을 결정 |
| template | 확인된 사실로 이름을 만드는 규칙 |
| attestation 정책 | 어떤 AWS 서비스가 어떤 사실을 보증할 수 있는지 정의. 없으면 발급되지 않음 |

## 2. 발급 순서

```mermaid
sequenceDiagram
    participant Pod
    participant EKS
    participant STS
    participant Agent as Pod Identity Agent
    participant S as AWS service / 외부 API
    EKS->>EKS: ServiceAccount token 검증, Pod 사실 수집
    EKS->>STS: 사실 + template
    STS->>STS: attestation 정책 평가, 이름 생성
    STS-->>EKS: 이름이 포함된 role session
    EKS-->>Agent: 자격 증명
    Agent-->>Pod: SDK가 그대로 사용
    Pod->>S: 호출(SigV4 또는 JWT-SVID/X.509-SVID)
```

EKS가 확인하는 사실은 cluster 이름과 ARN, namespace, ServiceAccount, Pod 이름과 UID, node 이름입니다. container image는 포함되지 않으므로 특정 image에만 ID를 주는 조건은 만들 수 없습니다.

### 이름의 단위

EKS 콘솔의 기본 template 경로는 ServiceAccount 단위입니다.

```text
{aws:RequestedRegion}/eks/{ClusterName}/ns/{Namespace}/sa/{ServiceAccount}
```

같은 ServiceAccount의 Pod는 같은 ID를 받으므로 workload마다 전용 ServiceAccount를 둡니다. Pod 이름, UID, node 이름으로 나누려면 `{aws:WorkloadAttestation/aws/eks/PodName}` 같은 키를 넣은 사용자 template을 IAM 콘솔, CLI 또는 CloudFormation으로 만듭니다. Deployment Pod는 교체되면 이름과 UID가 바뀌어 특정 Pod를 적은 정책이 깨지므로 Pod **이름** 단위 template은 이름이 유지되는 StatefulSet에 적합합니다(UID는 재생성 때 바뀝니다). 조직 전체에서 공유하는 provider는 계정이 경로 맨 앞에 [들어갑니다](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-templates.html). 이름에서 계정, 리전, cluster 구분이 빠지면 서로 다른 workload가 같은 이름과 권한을 공유합니다. template 경로는 생성 후 변경할 수 없습니다.

trust domain은 provider 생성 시 기본값 또는 직접 입력으로 정하고 [바꿀 수 없습니다](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-manage-providers.html#wi-mp-scheme-domain). EKS 예시와 IAM 시작 문서의 예시가 서로 다른 값을 보이므로, 정책에는 자기 provider의 `WorkloadIdentityDomain` 값을 씁니다.

```bash
aws iam get-workload-identity-provider \
  --workload-identity-provider-arn arn:aws:iam::111122223333:workload-identity-provider/payments-prod
```

## 3. 리소스 정책에서 workload 고르기

| 조건 키 | 값 |
|---|---|
| `aws:OriginIdentity/Subject` | workload의 SPIFFE ID |
| `aws:OriginIdentity/Issuer` | 발급한 provider의 ARN |

이름은 provider 안에서만 고유하므로 [두 키를 함께 확인](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-control-access.html)합니다. workload ID는 IAM principal이 아니라서 `Principal`이 아닌 `Condition`에 적습니다.

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Sid": "AllowCheckoutWorkload",
    "Effect": "Allow",
    "Principal": "*",
    "Action": "s3:GetObject",
    "Resource": "arn:aws:s3:::amzn-s3-demo-bucket/*",
    "Condition": {
      "StringEquals": {
        "aws:PrincipalAccount": "111122223333",
        "aws:OriginIdentity/Subject": "spiffe://payments-prod.111122223333.aws.internal/us-west-2/eks/prod-cluster-1/ns/payments/sa/checkout-sa",
        "aws:OriginIdentity/Issuer": "arn:aws:iam::111122223333:workload-identity-provider/payments-prod"
      }
    }
  }]
}
```

- `aws:PrincipalAccount`를 빼면 S3 Block Public Access가 `"Principal": "*"` 정책을 공개 정책으로 보고 거부합니다.
- 이 `Allow`만으로 읽기 주체가 제한되지는 않습니다. 같은 계정에서는 identity 정책과 resource 정책 [어느 한쪽이 허용하면 접근됩니다](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_evaluation-logic.html). 이 ServiceAccount만 허용하려면 다른 허용을 없애거나 명시적 `Deny`를 추가합니다.
- 문서의 [경로 기반 Deny 예시](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-control-access.html#wi-ca-rb-deny)는 `Null` 조건 때문에 ID가 없는 세션에는 적용되지 않으며, 범위는 ServiceAccount가 아니라 경로입니다.

## 4. CloudTrail 기록

`AssumeRole` 이벤트와 그 세션이 부른 AWS 서비스 이벤트의 `userIdentity.onBehalfOf`에 이름이 [남습니다](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-logging-monitoring.html).

아래 CloudTrail 예시는 3장 정책 예시와 다른 provider·리전 값입니다. 정책의 값은 자기 이벤트의 `subject`, `issuer`와 정확히 일치해야 합니다.

```json
"onBehalfOf": {
  "workloadIdentityTemplateArn": "arn:aws:iam::111122223333:workload-identity-template/eks-prod-1",
  "subject": "spiffe://111122223333.aws.internal/us-east-1/eks/prod-cluster-1/ns/payments/sa/checkout-sa",
  "subjectType": "workload",
  "issuer": "arn:aws:iam::111122223333:workload-identity-provider/payments-prod"
}
```

- S3 `GetObject` 같은 data event는 Event history에 없으므로 trail이 필요합니다.
- Event history에는 `onBehalfOf` 필터가 없으므로 CloudWatch Logs로 보내 Logs Insights로 조회합니다.
- 여러 Pod가 같은 ID를 쓰면 role session ARN(EKS는 Pod 이름 포함)을 함께 봅니다.
- `onBehalfOf`가 없는 이벤트는 access key ID로 `AssumeRole` 이벤트에 연결합니다.

## 5. AWS 밖 API 인증: JWT-SVID

| | Secret의 API key | JWT-SVID |
|---|---|---|
| Pod가 받는 것 | key 자체 | 요청 시 발급하는 서명 token |
| Cluster 저장 | Secret(같은 namespace에서 Pod를 만들 수 있으면 [읽을 수 있음](https://kubernetes.io/docs/concepts/configuration/secret/)) | 정적 key 없음 |
| 수명 | 발급 서비스가 정함 | 60~3,600초 |
| 상대가 확인하는 것 | key 일치 | `sub`(workload)와 `aud`(대상) |

JWT-SVID는 [bearer token](https://spiffe.io/docs/latest/spiffe-specs/jwt-svid/)이라 가진 주체가 재사용할 수 있습니다. 수명은 짧게, `aud`는 하나로 지정하고 TLS로 전송합니다.

### token을 받는 두 경로

| | AWS SDK(STS `GetWebIdentityToken`) | Pod Identity Agent(SPIFFE Workload API) |
|---|---|---|
| 반복 요청 | 매번 새 `jti` | `aud`별 캐시 token |
| 수명 | 60~3,600초, [기본 300초](https://docs.aws.amazon.com/STS/latest/APIReference/API_GetWebIdentityToken.html) | 1시간 고정 |
| 서명 | RS256 또는 ES384 | RS256 |
| 적합한 상대 | token을 한 번만 받는 서비스(EKS 문서의 예: Okta) | SPIFFE 지원 대상 |

Agent 캐시는 끌 수 없어, `iat`가 최근인지 확인하는 서비스는 캐시된 token을 거부할 수 있습니다.

```bash
aws sts get-web-identity-token \
  --token-type JWT_SVID \
  --signing-algorithm RS256 \
  --audience https://api.example.com \
  --duration-seconds 900
```

호출 조건: `aud`는 하나, Pod role과 node role에 `sts:GetTrustBundles`, Pod role에 `sts:GetWebIdentityToken`, STS **regional** endpoint, 요청 수명이 남은 role session보다 길지 않을 것. token 예:

```json
{
  "iss": "https://<provider-id>.workloads.tokens.sts.global.api.aws",
  "sub": "spiffe://acme.prod/111122223333/us-west-2/eks/cluster-1/ns/inference/sa/agent-worker",
  "aud": "https://api.example.com",
  "iat": 1790000000,
  "exp": 1790003600,
  "jti": "<unique id>"
}
```

cluster와 namespace는 별도 claim이 아니라 `sub` 안에 있습니다.

### 검증 측 체크리스트

provider는 [OIDC discovery 문서와 JWKS](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-signing-trust-bundle.html#wi-sign-trust-bundle)를 공개하므로, 검증하는 쪽은 AWS 자격 증명 없이 검증할 수 있습니다. 서명(`kid`), `iss`, `aud`, `exp`, `sub`를 확인합니다. 서명은 발급 사실만 증명하므로 **허용 여부는 `sub`와 `aud` 판정**입니다. 키 교체 중에는 JWKS에 같은 알고리즘의 key가 두 개 있습니다. 상대 서비스는 issuer URL, 허용할 `sub`/`aud`, 매핑할 계정·role을 미리 등록해야 합니다. 다른 cloud ID 체계와의 직접 federation은 아직 지원하지 않습니다.

상대가 OAuth client secret이나 API key만 받으면 같은 프리뷰의 [IAM Credential Broker](https://docs.aws.amazon.com/IAM/latest/UserGuide/credential-broker.html)를 검토합니다. API key 방식은 Pod가 key를 받으므로 secret이 없는 구조는 아닙니다. 상대가 AWS의 JWT를 받을 수 있으면 문서는 Credential Broker 대신 [outbound identity federation](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_providers_outbound_getting_started.html)을 안내합니다. workload ID와 별개 기능이며 위의 JWT-SVID를 받는 데는 필요하지 않습니다.

X.509-SVID는 AWS Private CA 연결과 `sts:GetCertificate` 권한이 필요합니다. [Private CA 문서](https://docs.aws.amazon.com/privateca/latest/userguide/PcaWorkloadIdentity.html)는 IAM for agents 전용 CA를 us-east-1에 만들고 workload 리전에 복제하라고 안내합니다. CSR에 다른 이름을 넣어도 STS는 세션의 SPIFFE ID를 넣습니다.

## 6. 발급 중단과 접근 거부

| 방법 | 새 Pod | 실행 중 Pod |
|---|---|---|
| attestation 정책에서 제외 | ID, AWS 자격 증명, JWT, X.509 모두 못 받음 | 세션 갱신까지 자격 증명 유지, JWT 계속 발급 |
| role에서 이 ID의 모든 작업 `Deny` | AWS 호출 실패, JWT·X.509 못 받음 | 같음(새 발급 불가) |
| role에서 `sts:GetWebIdentityToken`만 `Deny` | 새 JWT 불가 | 새 JWT만 불가, AWS 호출·인증서 유지 |
| template 삭제 | 해당 template의 모든 ID 발급 중단 | 세션 갱신 불가, 새 JWT·X.509 발급 중단 |
| association에서 ID 끄기 | AWS 자격 증명은 받고 ID는 못 받음 | 재생성 전까지 유지 |

- attestation 변경 후 실행 중 Pod가 ID를 유지하는 시간은 최대 6시간(association에 target role이 있으면 59분)입니다. Pod를 재시작하면 바로 적용되지만 **재시작한 Pod는 AWS 자격 증명도 받지 못합니다**. 갱신 때도 정책을 다시 평가하므로 재시작하지 않은 Pod의 AWS 호출이 갱신 뒤에 계속된다고 가정하지 않습니다. AWS 호출을 유지하며 JWT만 막으려면 `sts:GetWebIdentityToken` `Deny`를 씁니다.
- **이미 발급한 자격 증명은 취소할 수 없습니다.** JWT-SVID는 최대 1시간, EKS X.509-SVID는 12시간 유효합니다. 따라서 수명 설정이 노출 시간입니다. `sts:DurationSeconds` 조건으로 상한을 둡니다.
- provider 삭제는 긴급 차단에 적합하지 않습니다. 삭제 후 12시간 동안 공개 키가 남고 복구할 수 없으며, template이 남아 있으면 삭제가 실패합니다.
- 문서는 앞의 세 방법이 보통 1분 안에 적용된다고 적습니다(attestation 변경은 새 Pod 기준).
- 역할을 여러 workload가 공유하면 `Deny`에 `aws:OriginIdentity/Subject`와 `aws:OriginIdentity/Issuer` 조건을 반드시 넣습니다. 조건 없는 `Deny`는 그 역할을 쓰는 모든 workload를 막습니다.

## 7. 활성화와 권한

사전 요건([EKS 문서](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-wi-enabling.html)):

- Pod Identity Agent add-on `v1.5.0-eksbuild.3` 이상(Auto Mode는 2026년 11월 18일 이후 AMI)
- AL2023 기반 EKS optimized AMI 또는 Bottlerocket(Amazon Linux 2 미지원), node role에 `sts:GetTrustBundles`
- IMDS hop limit 1, association 변경 후 Pod 재시작
- 미지원: Istio ambient, Nitro Sandbox, 이 경로의 cross-account role
- 지원 리전: 바레인·UAE를 제외한 상용 리전
- 프리뷰 동안 추가 요금 없음(X.509는 Private CA 요금)

```bash
aws eks update-pod-identity-association \
  --cluster-name prod-cluster-1 \
  --association-id <association-id> \
  --workload-identity-config '{
    "enabled": true,
    "templateArn": "arn:aws:iam::111122223333:workload-identity-template/eks-prod-1",
    "providerArn": "arn:aws:iam::111122223333:workload-identity-provider/payments-prod"
  }'
```

| 시점 | 필요한 권한 |
|---|---|
| association 생성·변경 | `eks:CreatePodIdentityAssociation`, `eks:UpdatePodIdentityAssociation`, `iam:PassRole`, `iam:GetRole` |
| template 지정 | `iam:PassWorkloadIdentityTemplate`(`iam:PassedToService`=`pods.eks.amazonaws.com`), template·attestation 정책·provider 조회 |
| 발급 | attestation 정책이 `pods.eks.amazonaws.com`에 `sts:IssueWorkloadIdentityContext` 허용 |

role trust policy 설명은 문서끼리 다릅니다. [IAM 문서](https://docs.aws.amazon.com/IAM/latest/UserGuide/workload-identity-control-access.html)는 변경이 필요 없다고 하고, [EKS API 참조](https://docs.aws.amazon.com/eks/latest/APIReference/API_UpdatePodIdentityAssociation.html)는 `sts:SetContext` 허용이 필요하다고 합니다. 시험 cluster에서 먼저 확인합니다.

## 8. 보안 경계의 한계

attestation은 **발급 순간의 출처를 증명할 뿐**, 발급된 자격 증명을 그 workload만 가진다는 보장은 아닙니다. Pod의 ServiceAccount token을 얻은 주체는 그 ID도 얻을 수 있습니다. `serviceaccounts/token` 생성 권한, node 접근, `hostNetwork` Pod를 함께 제한합니다. token 원문은 만료 전까지 유효하므로 log에 남기지 않고 `jti`로 추적합니다.

## 참고 자료

- 원문: [Pod 단위 워크로드 ID](https://blog.atomai.click/eks-pod-workload-identity/), [시크릿 없는 외부 API 호출](https://blog.atomai.click/eks-secretless-external-api/)
- [IAM: Agent and workload identity (Preview)](https://docs.aws.amazon.com/IAM/latest/UserGuide/agent-workload-identity.html) · [EKS 문서](https://docs.aws.amazon.com/eks/latest/userguide/pod-identity-workload-identity.html) · [SPIFFE JWT-SVID](https://spiffe.io/docs/latest/spiffe-specs/jwt-svid/)
- [SPIFFE/SPIRE](./12-spiffe-spire.md) · [IRSA·Pod Identity 마이그레이션](./17-eks-workload-identity-migration.md) · [퀴즈](../quizzes/security/22-eks-workload-identity-for-agents-quiz.md)
