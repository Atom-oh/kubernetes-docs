# AWS Continuum: EKS 팀을 위한 검증 기반 노출 관리

> **검토 기준**: AWS Continuum 사용 설명서, AWS Continuum API·AWS CLI 레퍼런스, AWS Security Agent 사용 설명서, AWS Continuum 제품·FAQ·요금 페이지, code vulnerabilities 출시 AWS News Blog 글, 2026년 6월 17일부터 12월 1일까지의 AWS What's New 게시물. 언론 보도는 사용하지 않았습니다.
> **마지막 업데이트**: 2026년 12월 15일
> **실습 경계**: 책상 연습만 합니다. 이 장은 Continuum 환경, collector, integration, 침투 테스트, IAM 역할, EKS access entry, 로드 밸런서, 보안 그룹을 만들지 않고 어떤 시스템에도 트래픽을 보내지 않습니다. 아래 명령과 매니페스트는 읽기용입니다.
> **검증 상태**: 참고 자료에 적은 페이지를 2026년 12월 15일에 전체 또는 인용한 부분까지 읽었고(CI/CD 파이프라인 안내서, EKS 연결 페이지처럼 긴 페이지는 일부만 읽음), 리전 제공 여부는 AWS 리전별 서비스 API 카탈로그로 확인했습니다(Continuum 코드 API는 `us-east-1`에 있고, `ResumePentestJob`을 포함한 AWS Security Agent API는 `ap-northeast-2`에 있습니다). **확인하지 못한 것**: code vulnerabilities의 Enforce 모드를 켜는 설정(API 레퍼런스에 없음, [1절](#what-is-continuum) 참고), code vulnerabilities를 제공하지 않는 리전에서만 실행되는 워크로드에 collector가 AWS 컨텍스트를 제공할 수 있는지, Continuum for agents가 EKS의 에이전트를 찾는 방식, 런타임 컨테이너 이미지와 OpenAI Daybreak 연동의 제공 리전, 패키지 평가 1회가 소비하는 inference unit 수. 배포나 측정은 하지 않았습니다.

AWS Continuum은 보안 노출을 찾고, 우선순위를 정하고, 실제로 악용 가능한지 검증하고, 수정까지 이어 주는 보안 서비스입니다. 이미 쓰고 있는 탐지 도구를 대체하지는 않습니다. 기존 도구의 결과와 자체 스캔 결과를 받아 내 환경에서 악용 가능한 것을 골라내고, 비즈니스 영향으로 순위를 매긴 뒤 수정안을 제안합니다. 이 장은 서비스 구조를 설명하고, 2026년 12월 15일 기준으로 무엇이 정식 출시됐고 어느 리전에서 쓸 수 있는지 정리합니다. 그다음 EKS 플랫폼과 닿는 부분이 이 과정의 [이미지 보안](./07-image-security.md), [런타임 보안](./08-runtime-security.md), [다층 보안과 침해 대응](./13-defense-in-depth-incident-response.md), [워크로드 ID](./17-eks-workload-identity-migration.md)와 어떻게 이어지는지 보여 줍니다.

## 1. Continuum의 정체와 구성 {#what-is-continuum}

AWS는 [2026년 6월 17일](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-continuum/) Continuum을 발표하며 code vulnerabilities를 gated preview로 열었습니다. 같은 발표에서 AWS Security Agent의 침투 테스트와 코드 스캔은 Continuum penetration testing과 Continuum code scanning(preview)이 됐고, 위협 모델링(threat modeling)이 preview로 시작했습니다. 현재 [사용 설명서](https://docs.aws.amazon.com/continuum/latest/userguide/what-is-continuum.html)는 code vulnerabilities, software supply chain(preview), penetration testing 세 기능을 문서화하고 있고, [제품 페이지](https://aws.amazon.com/continuum/)는 여기에 agents, threats, web app을 preview로 더합니다.

code vulnerabilities의 리소스는 [API·CLI 레퍼런스](https://docs.aws.amazon.com/cli/latest/reference/continuum/index.html)가 여섯 가지로 정의합니다.

| 용어 | Continuum에서의 의미 | 이 과정에서 비슷한 개념 |
| --- | --- | --- |
| Environment(환경) | 분석 단위. 선택한 코드 소스, 스캔과 패치 생성을 다스리는 운영 정책, Continuum 작업 상태를 묶음 | 네임스페이스와 저장소를 묶은 애플리케이션 경계 |
| Integration | 소스 제공자 연결. 사용 설명서는 GitHub, GitLab, Amazon S3를 나열 | 저장소 읽기 자격 증명 |
| Collector | 계정에 AWS Config를 등록하고 인프라 상태를 연결된 환경으로 전달 | Security Hub가 읽는 것과 비슷한 인벤토리 피드 |
| Scan | 선택한 소스를 빌드하고 분석 | CI 보안 스캔 |
| Finding | 보고된 취약점 하나. Continuum이 악용 가능성을 검증 | 스캐너 결과 |
| Issue | 확인된 finding이 승격된 작업 항목. 심각도, 검증 증거, 패치를 가짐 | 증거가 붙은 티켓 |

침투 테스트는 별도 리소스를 씁니다. AWS Security Agent 콘솔에서는 테스트가 agent space에, Continuum 콘솔에서는 environment에 속합니다. 두 콘솔은 데이터를 따로 보관하므로 [한 애플리케이션의 테스트는 한 콘솔에서만 관리](https://docs.aws.amazon.com/continuum/latest/userguide/pt-security-agent-comparison.html)합니다.

"모드"라는 말은 서로 관계없는 네 곳에 나옵니다. 런북을 쓸 때 섞지 않습니다.

| 위치 | 모드 | 출처의 설명 |
| --- | --- | --- |
| Code vulnerabilities | Learn 다음 Enforce | [2026년 10월 22일 발표](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-for-code-vulnerabilities-is-now-generally-available/)는 Learn 모드에서 시작해 사람이 승인하는 수정안을 제안하고, 정밀도를 신뢰하게 되면 Enforce 모드로 바꾼다고 씁니다. 같은 날 나온 [출시 블로그](https://aws.amazon.com/blogs/aws/aws-continuum-for-code-vulnerabilities-is-now-generally-available/)는 모든 수정에 사람의 승인이 필요하며 자율 동작 선택은 "앞으로(in the future)" 제공된다고 씁니다. [`update-environment` 레퍼런스](https://docs.aws.amazon.com/cli/latest/reference/continuum/update-environment.html)에는 `patchCreationPolicy`(`ENABLED`/`DISABLED`), `focusMode`, `issueBudget`, 네트워크 허용 목록만 있고 Enforce 설정은 없습니다. Enforce는 발표된 개념이지 설정 가능한 기능이 아니라고 봅니다 |
| Threats(gated preview) | 응답 유형별 learn 모드와 enforce 모드 | 각 응답 유형은 사람이 조치마다 승인하는 learn 모드로 시작 ([2026년 12월 1일 발표](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-threats-gated-preview/)) |
| Software supply chain(preview) | 규칙별 `AUDIT` 또는 `ENFORCE` | `AUDIT`는 막지 않고 무엇이 막혔을지 보여 줌. 악성 패키지 기준선은 항상 `ENFORCE` ([개념](https://docs.aws.amazon.com/continuum/latest/userguide/sc-concepts.html)) |
| GuardDuty Runtime Monitoring 선택형 탐지 규칙(Custom Detection Rules, Continuum 아님) | 드라이 런 또는 라이브 | [13장](./13-defense-in-depth-incident-response.md#detection-evidence)에서 다룸 |

## 2. 기능별 상태와 리전 {#capability-status}

2026년 12월 15일 기준입니다. "목록에 없음"은 발표나 사용 설명서가 리전을 명시했는데 아시아 태평양(서울)이 빠져 있다는 뜻입니다.

| 기능 | 상태와 날짜 | 리전 | 아시아 태평양(서울) |
| --- | --- | --- | --- |
| 온디맨드 침투 테스트(구 AWS Security Agent) | 정식 출시. [2026년 9월 30일](https://aws.amazon.com/about-aws/whats-new/2026/09/aws-continuum-penetration/) 6개 리전 추가. [2026년 12월 1일](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-continuous-pentest-ga/) Continuum 콘솔 경험 추가 | AWS Security Agent 콘솔·API로 15개 리전([목록](https://docs.aws.amazon.com/securityagent/latest/userguide/resilience.html)). Continuum 콘솔 경험은 미국 동부(버지니아 북부)와 미국 서부(오레곤) | AWS Security Agent 콘솔·API로만 **제공** |
| CI/CD 연속 침투 테스트 | [2026년 10월 5일](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-penetration-testing/) public preview, 2026년 12월 1일 정식 출시 | 침투 테스트 15개 리전 | AWS Security Agent 콘솔에서 **제공**. [비교 페이지](https://docs.aws.amazon.com/continuum/latest/userguide/pt-security-agent-comparison.html)는 Continuum 콘솔에서는 제공하지 않는다고 표시 |
| 위협 모델링(STRIDE) | 2026년 6월 17일 preview, 2026년 12월 1일 정식 출시 | 침투 테스트 15개 리전 | AWS Security Agent 콘솔·API로 **제공** |
| 테스트 실행 일시 중지·재개 | [2026년 11월 19일](https://aws.amazon.com/about-aws/whats-new/2026/11/continuum-pentest-pause-resume/) | 침투 테스트 제공 리전 전체 | AWS Security Agent 웹 앱과 `StopPentestJob`·`ResumePentestJob` API로 **제공**. Continuum 콘솔에는 없음. 사용 설명서는 재개할 수 있는 **Pause run**과 재개할 수 없는 **Stop run**을 구분 |
| 실행 전 task-hour 추정 | [2026년 11월 20일](https://aws.amazon.com/about-aws/whats-new/2026/11/continuum-pentest-cost-estimates/) | 침투 테스트 제공 리전 전체 | **제공**. AWS Security Agent 콘솔에서만 |
| Code vulnerabilities | 2026년 6월 17일 gated preview, [2026년 10월 22일 정식 출시](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-for-code-vulnerabilities-is-now-generally-available/) | [출시 블로그](https://aws.amazon.com/blogs/aws/aws-continuum-for-code-vulnerabilities-is-now-generally-available/) 기준 미국 동부(버지니아 북부), 미국 서부(오레곤) | **제공하지 않음**(Continuum 코드 API가 `ap-northeast-2`에 없음) |
| 코드 스캔(구 AWS Security Agent 코드 스캔) | 2026년 6월 17일 preview | 비교 페이지는 코드 리뷰를 AWS Security Agent 콘솔의 preview로, Continuum 콘솔에서는 제공하지 않음으로 표시 | 발표에 명시 없음. AWS Security Agent 코드 리뷰 API는 `ap-northeast-2`에 있음 |
| Code vulnerabilities와 OpenAI Daybreak 연동 | [2026년 12월 1일](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-integrates-openai-daybreak/) | 발표는 AWS 리전 표를 안내 | 명시 없음 |
| Software supply chain: 패키지 차단 | [2026년 12월 1일](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-software-supply-chain-preview/) public preview | 미국 동부(버지니아 북부), 미국 서부(오레곤), 유럽(프랑크푸르트) | 목록에 없음 |
| Software supply chain: 보안 설계 런타임 컨테이너 이미지 | 2026년 12월 1일 gated preview | 발표에 명시 없음 | 명시 없음 |
| Agents | [2026년 12월 1일](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-agents-gated-preview/) gated preview | 미국 동부(버지니아 북부), 미국 서부(오레곤), 유럽(프랑크푸르트), 유럽(아일랜드) | 목록에 없음 |
| Threats | [2026년 12월 1일](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-threats-gated-preview/) gated preview | 미국 동부(버지니아 북부), 미국 서부(오레곤), 유럽(프랑크푸르트) | 목록에 없음 |
| Web app | [2026년 12월 1일](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-web-app-gated-preview/) gated preview | 미국 동부(버지니아 북부), 미국 서부(오레곤), 유럽(프랑크푸르트), 유럽(아일랜드) | 목록에 없음 |

9월 30일 게시물은 새 리전 이름을 일관되지 않게 적었습니다(한 문단은 "US East (Columbus)", 다음 문단은 "US East (Ohio)"). 리전 목록은 `ap-northeast-2`가 포함된 [AWS Security Agent 복원력 페이지](https://docs.aws.amazon.com/securityagent/latest/userguide/resilience.html)를 기준으로 삼습니다.

Gated preview는 [Continuum preview 페이지](https://pages.awscloud.com/continuum-Preview.html)에서 접근을 신청하고 AWS가 승인하는 방식입니다. gated preview 기능에 운영 통제를 걸어 두는 계획은 세우지 않습니다.

요금은 2026년 12월 15일 [요금 페이지](https://aws.amazon.com/continuum/pricing/) 기준(USD)입니다. 침투 테스트는 task-hour당 50달러이고 초 단위로 계량하며, 연속 테스트와 위협 모델링에도 같은 단가가 붙습니다. task-hour는 병렬 작업 시간을 모두 더한 값이라 보통 실제 경과 시간보다 큽니다. Code vulnerabilities는 보호하는 코드 줄 수에 따른 월 context 요금(처음 1,000만 줄까지 100만 줄당 200달러)과 Continuum inference unit당 10달러의 inference 요금을 냅니다. Supply chain 차단은 패키지 평가 횟수만큼 같은 inference unit으로 과금합니다. 요금 페이지는 침투 테스트 신규 고객에게 2개월 무료 체험(체험 월마다 최대 400 task-hour)을, supply chain에는 계정당 30일 무료 체험을 안내합니다. 예산을 잡기 전에 페이지를 다시 확인합니다.

## 3. Continuum이 EKS 플랫폼과 만나는 지점 {#eks-integration}

### 3.1 AWS 컨텍스트: collector와 읽기 전용 EKS 연결

Continuum은 finding에서 공격자가 어디까지 닿을 수 있는지로 순위를 매기므로 인프라 정보가 필요합니다. 코드가 실행되는 계정과 리전에 [collector](https://docs.aws.amazon.com/continuum/latest/userguide/cv-adding-context.html)를 하나 켭니다([할당량](https://docs.aws.amazon.com/continuum/latest/userguide/quotas.html)은 계정·리전당 1개). collector는 AWS Config 리소스를 모읍니다. 여기에는 EKS 클러스터·Fargate 프로필·노드 그룹, IAM 역할과 OIDC 공급자, Elastic Load Balancing 리스너와 대상 그룹, CloudFront 배포, AWS WAF web ACL, GuardDuty detector가 들어갑니다. Lambda 데이터, EKS Kubernetes 객체, ECR 컨테이너 이미지도 수집합니다. 환경은 collector를 연결하고 고객 관리형 역할을 넘겨야 인벤토리를 씁니다. 이 역할은 `continuum.amazonaws.com`을 신뢰하되 `aws:SourceAccount`와 `aws:SourceArn` 조건을 겁니다. 다른 계정의 collector를 쓰려면 collector 리소스 정책에도 허용을 추가합니다.

사용 설명서는 도달 가능성 결과의 의미를 분명히 합니다. Continuum은 보안 그룹, 라우팅, 로드 밸런서 구성을 근거로 추론할 뿐 "형식적인 네트워크 도달성 증명을 하지 않는다"고 적습니다. 우선순위 신호로만 씁니다. 경로가 실제로 열려 있는지 닫혀 있는지 증명하려면 [13장](./13-defense-in-depth-incident-response.md#traffic-inventory)의 시험을 그대로 유지합니다.

클러스터 안을 보려면 [EKS 클러스터를 연결](https://docs.aws.amazon.com/continuum/latest/userguide/cv-onboard-eks-cluster.html)합니다. 구조는 [02장](./02-kubernetes-auth-authz.md)에서 다룬 최소 권한 패턴과 같습니다.

| 요소 | 내용 | 확인할 점 |
| --- | --- | --- |
| Reader IAM 역할 | 콘솔이 만드는 `ContinuumKubernetesReader-<collector-id>`. 신뢰 정책만 있고 권한 정책은 없음 | 계정당 하나. 지우면 접근이 끊김 |
| EKS access entry | 역할을 Kubernetes 그룹 `continuum:readers`에 매핑. 클러스터 인증 모드가 `API` 또는 `API_AND_CONFIG_MAP`이어야 함 | `CONFIG_MAP`에서 바꾸면 되돌릴 수 없음 |
| ClusterRole `continuum-reader` | Pod, 워크로드, Service, EndpointSlice, Ingress, Gateway API, NetworkPolicy, RBAC, admission webhook, 그리고 Cilium·Calico·Istio·Envoy Gateway·kgateway·NGINX Gateway Fabric CRD와 Kyverno ClusterPolicy에 `get`·`list`·`watch` | 쓰기 동사 없음, Secret 없음 |
| 이름을 지정한 ConfigMap | `kube-system`의 `amazon-vpc-cni`는 항상, Cilium·Istio·ingress-nginx·Envoy Gateway를 쓰면 해당 ConfigMap에 `get` | collector는 이 ConfigMap만 이름으로 읽고 트래픽 라우팅을 정하는 설정만 보관함. 단, Envoy Gateway 설정 파일은 통째로 보관함. 자격 증명을 값으로 넣지 말고 `valueFrom`으로 Secret을 참조 |

Continuum은 Amazon EKS cluster communication service로 클러스터에 접근합니다. 사용 설명서 표현으로는 "퍼블릭 엔드포인트도, VPC 피어링도, 설치할 에이전트도 없습니다". 프라이빗 전용 클러스터는 그대로 프라이빗으로 둡니다. 프라이빗 엔드포인트에 닿는 호스트는 RBAC를 한 번 적용할 때만 필요합니다. 사용 설명서의 매핑 단계는 다음과 같습니다.

```bash
# 사용 설명서의 명령. 읽기용이며 이 장에서는 실행하지 않습니다.
aws eks create-access-entry \
    --region region \
    --cluster-name cluster \
    --principal-arn arn:aws:iam::account-id:role/ContinuumKubernetesReader-collector-id \
    --kubernetes-groups continuum:readers \
    --type STANDARD
```

reader가 NetworkPolicy, 메시 AuthorizationPolicy, Kyverno ClusterPolicy를 읽으므로 Continuum은 도달 가능성을 평가할 때 [04장](./04-network-policies.md), [서비스 메시](../service-mesh/istio/README.md), [01장](./01-kyverno-policy-management.md)의 통제를 반영할 수 있습니다. CNI가 집행하지 않는 NetworkPolicy도 이 인벤토리에서는 정책으로 보이므로, 집행 여부는 04장 방법으로 따로 확인합니다.

서울 사용자에게는 중요한 제약이 있습니다. collector는 코드가 실행되는 리전에 두는데, code vulnerabilities는 버지니아 북부와 오레곤에서만 제공됩니다. 서울에서만 실행되는 워크로드에 collector가 컨텍스트를 제공할 수 있는지는 사용 설명서에 나와 있지 않습니다.

### 3.2 EKS에서 실행되는 에이전트(gated preview)

[2026년 12월 1일 발표](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-agents-gated-preview/)에 따르면 Continuum for agents는 AWS, Microsoft Azure, Google Cloud에서 실행되는 AI 에이전트를 찾습니다. 아무도 등록하지 않은 섀도 에이전트도 포함하며, 태그·등록·코드 변경이 필요 없습니다. 에이전트마다 ID, 권한, 모델, 도구를 근거와 함께 보여 줍니다. Amazon EKS에서 실행되는 에이전트는 Amazon Bedrock AgentCore의 기능인 AWS Agent Registry에 게시되어 소유자가 자기 에이전트를 확인(claim)할 수 있습니다.

EKS 팀에게 쓸모 있는 열은 권한입니다. 아직 노드 IAM 역할에 기대는 에이전트 Pod의 실제 AWS 권한은 노드 역할의 권한입니다. [17장](./17-eks-workload-identity-migration.md)처럼 워크로드별 ID로 옮겨야 이 인벤토리가 의미를 갖습니다. 탐지 방식은 읽은 자료에 나와 있지 않습니다.

### 3.3 빌드 파이프라인과 AI 코딩 에이전트의 패키지·MCP 서버(preview)

Continuum for software supply chain은 패키지를 설치하기 전에 허용 또는 거부 결정을 돌려줍니다([사용 설명서](https://docs.aws.amazon.com/continuum/latest/userguide/software-supply-chain.html)). [발표](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-software-supply-chain-preview/)는 오픈 소스 패키지**와 MCP 서버**를 검사하며 개발자 워크스테이션, 빌드 파이프라인, AI 코딩 에이전트에 연결할 수 있다고 씁니다. 문서화된 생태계는 cargo, gem, Go, Maven, npm, NuGet(Linux), pip이고, MCP 서버는 발표에만 나옵니다.

[개념 페이지](https://docs.aws.amazon.com/continuum/latest/userguide/sc-concepts.html) 기준으로 기본 차단되는 것과 아닌 것은 다음과 같습니다.

- **악성 패키지 기준선**은 서비스가 관리하고, 항상 켜져 있으며, 항상 `ENFORCE`이고, 끌 수 없습니다. 차단 대상은 Amazon의 행위 기반 탐지 엔진이 식별합니다. 발표는 Amazon Inspector가 OpenSSF Malicious Packages 데이터베이스에 19만 5천 건이 넘는 보고를 기여했다고 덧붙입니다.
- 알려진 악용 취약점(`KEV`)과 Inspector 심각도(`INSPECTOR_SEVERITY`)는 **직접 규칙을 추가해야** 차단합니다. 고객 관리형 정책은 계정·리전당 1개, 정책당 규칙 5개입니다.
- 예외에는 사유와 만료가 필요하고 만료는 365일 이내입니다. 기준선에 예외를 걸면 알려진 악성 패키지가 설치됩니다.
- 보호는 Continuum을 거치는 설치에만 적용됩니다. Continuum CLI는 "샌드박스가 아니며", 다른 방법으로 실행한 설치는 검사하지 않습니다.
- 억제되지 않은 일치가 `AUDIT` 규칙뿐이면 결정에는 사유 `POLICY_RULE_MATCHED`, 평가 결과 `DENY`, 집행 결과 `ALLOW`가 기록됩니다. 클라이언트는 집행 결과만 따릅니다([개념](https://docs.aws.amazon.com/continuum/latest/userguide/sc-concepts.html)).
- 결정마다 패키지 URL, 호출 주체, 결정, 근거를 기록하고 45일 보관합니다.

이것은 설치 전 관문입니다. [07장](./07-image-security.md)의 이미지 스캔, 서명, admission 통제를 대체하지 않고 앞단을 보탭니다. Amazon Linux 2027 기반 Python·Node.js·Java·Go 런타임 컨테이너 이미지는 gated preview이며 preview 동안 무료입니다.

Claude Code와 Codex용 [코딩 에이전트 플러그인](https://docs.aws.amazon.com/continuum/latest/userguide/cv-coding-agent-plugin.html)을 쓰면 에이전트가 내 자격 증명으로 `aws continuum` 명령을 호출해 저장소를 연결하고 결과를 설명하고 수정을 준비합니다. 모든 AWS 변경과 풀 리퀘스트는 사람이 승인합니다. OpenAI Daybreak 연동은 finding과 근거를 Codex 안으로 가져옵니다.

### 3.4 EKS 애플리케이션을 노출하지 않고 침투 테스트하기

침투 테스트는 AWS, 온프레미스, 다른 클라우드의 애플리케이션과 VPC 안의 프라이빗 애플리케이션을 대상으로 할 수 있습니다([FAQ](https://aws.amazon.com/continuum/faqs/)). 정책을 지키면서 EKS 서비스를 겨냥하는 방법은 두 가지입니다.

1. **이미 있는 공개 진입점으로.** 이 과정에서는 CloudFront와 VPC 오리진, 그 뒤의 internal ALB입니다. CloudFront 도메인을 테스트하면 공격자가 보는 경로와 AWS WAF를 그대로 시험합니다. VPC 오리진인 internal ALB에 테스트용 보안 그룹을 추가하지 않습니다. 그 ALB는 CloudFront VPC 오리진만 허용합니다.
2. **내부 전용 서비스는 VPC 안에서.** [프라이빗 대상](https://docs.aws.amazon.com/securityagent/latest/userguide/perform-penetration-test.html)이면 VPC, 서브넷, 보안 그룹을 고르고 테스트는 그 서브넷의 리소스에서 실행됩니다. 보안 그룹에는 대상으로 나가는 아웃바운드가 필요합니다. 지정한 보안 그룹만 허용하는 설계라면 대상의 인그레스 규칙도 그 그룹을 허용해야 하므로, 13장 권고대로 담당자와 기한이 있는 예외로 기록하고 실행 뒤 제거합니다. 테스트를 위해 대상을 `0.0.0.0/0`에 여는 일은 없어야 합니다.

어느 쪽이든 먼저 DNS TXT 레코드나 검증 파일로 대상 도메인 소유를 증명합니다([AWS Security Blog](https://aws.amazon.com/blogs/security/aws-security-agent-on-demand-penetration-testing-now-generally-available/)). CI/CD 관문용 [파이프라인 연동](https://docs.aws.amazon.com/securityagent/latest/userguide/cicd-pentest.html)은 배포 뒤에 실행되며, 지정한 심각도 이상의 finding이 있으면 다음 단계 승격을 막을 수 있습니다. 인증은 IAM 역할에 대한 OIDC 페더레이션입니다. 이 역할의 신뢰 정책에서 `sub` 클레임의 저장소 부분에 와일드카드를 쓰지 않습니다. 17장 IRSA 신뢰 정책의 `sub` 조건과 같은 원칙입니다. CI/CD 실행은 파이프라인이 변경마다 새 실행을 시작하므로 일시 중지·재개할 수 없고, 수동 실행은 [생성 후 7일 안에 재개](https://docs.aws.amazon.com/securityagent/latest/userguide/pause-resume-penetration-test.html)할 수 있습니다.

### 3.5 Security Hub, GuardDuty, Inspector

6월 17일과 10월 22일 발표는 Continuum이 GuardDuty, Security Hub와 "함께 동작한다"고 씁니다. 출처가 실제로 설명하는 관계는 다음과 같습니다.

| 서비스 | 역할 | Continuum과의 관계 |
| --- | --- | --- |
| AWS Security Hub | finding 집계, 노출 연관 분석, 리소스 중요도에 따른 순위 | Continuum web app(gated preview)이 Continuum finding과 Security Hub finding을 한곳에 모음. 2026년 12월까지의 Security Hub 변경은 [13장](./13-defense-in-depth-incident-response.md#detection-evidence) 참고 |
| Amazon GuardDuty | 위협 탐지. EKS Runtime Monitoring 포함([08장](./08-runtime-security.md)) | Continuum for threats(gated preview)가 GuardDuty, CloudTrail, AWS Config 신호를 통합하고, preview에서는 침해된 IAM 자격 증명 격리와 EC2 인스턴스 격리를 할 수 있음. collector는 GuardDuty detector를 인벤토리에 넣음 |
| Amazon Inspector | EC2, ECR, Lambda 취약점 관리 | supply chain 규칙이 패키지의 가장 높은 취약점 등급인 `INSPECTOR_SEVERITY` 신호를 쓸 수 있음. supply chain 발표가 인용한 악성 패키지 보고도 Inspector가 기여함 |

Code vulnerabilities는 기존 도구의 finding도 받아들이므로 스캐너 옆이 아니라 스캐너 뒤에 놓입니다.

## 4. 계정 밖으로 나가는 데이터 {#data-flows}

무엇이든 연결하기 전에 기능별로 어떤 데이터를 받는지 목록을 만듭니다. 아래 내용은 [데이터 보호 페이지](https://docs.aws.amazon.com/continuum/latest/userguide/data-protection.html), FAQ, 앞서 링크한 페이지에서 가져왔습니다.

| 데이터 | 가는 곳 | 출처의 세부 내용 |
| --- | --- | --- |
| 소스 코드 | Continuum이 GitHub, GitLab, 또는 같은 계정·리전의 S3 버킷에서 IAM 역할로 읽고 스캔을 위해 빌드 | GitLab은 프라이빗 그룹·프로젝트만 지원. [GitLab 연동 보안 페이지](https://docs.aws.amazon.com/continuum/latest/userguide/gitlab-integration-security.html)는 패치가 저장소를 읽을 수 있는 모든 사람에게 취약점을 드러내기 때문이라고 설명 |
| AWS·클러스터 인벤토리 | collector가 AWS Config 리소스, Lambda 데이터, ECR 컨테이너 이미지, 읽기 전용 역할이 허용한 Kubernetes 객체(Secret 제외, 이름을 지정한 ConfigMap만, Envoy Gateway 설정 파일은 통째로)를 권한을 받은 환경으로 보냄 | Adding AWS context, EKS 연결 페이지 |
| 빌드 중 네트워크 접근 | 환경의 `allowedDomains` 목록(최대 50개)이 의존성 해석용 도메인을 제한 | `update-environment` 레퍼런스 |
| 악용 검증 | 격리된 샌드박스에서 재현 가능한 익스플로잇을 실행하고 개념 증명 코드와 재현 절차를 issue와 풀 리퀘스트에 첨부 | 풀 리퀘스트를 읽을 수 있는 사람은 증거도 봄 |
| 모델 추론(code vulnerabilities, 침투 테스트) | 같은 지리 영역 안의 교차 리전 추론. 미국에서 시작한 요청은 미국 안에서 처리. 침투 테스트는 항상 켜져 있고 SCP로 경로를 바꿀 수 없음 | 아시아 태평양(뭄바이·서울·싱가포르)과 남아메리카(상파울루)의 AWS Security Agent는 **글로벌** 교차 리전 추론을 써서 모든 상용 리전으로 라우팅될 수 있음([복원력 페이지](https://docs.aws.amazon.com/securityagent/latest/userguide/resilience.html)). 9월 30일 게시물의 데이터 레지던시 설명과 함께 따져 봄 |
| 침투 테스트 로그 | 내 계정의 CloudWatch | FAQ |
| 패키지 결정 | 패키지 URL, 호출 주체, 결정, 근거를 45일 보관 | supply chain은 콘텐츠를 모델 학습에 쓰지 않음 |
| 서비스 개선 | 현재는 서비스 개선용 콘텐츠를 수집하지 않음. code vulnerabilities는 AWS Organizations AI 서비스 옵트아웃 정책으로 미리 거부 가능 | 데이터 보호 페이지 |

## 5. 책상 연습: finding 하나를 Learn 모드로 따라가기 {#desk-exercise}

가상의 시나리오입니다. 리소스를 만들지 않고 트래픽도 보내지 않습니다.

**배경.** `orders-api`는 미국 서부(오레곤)의 EKS 클러스터에서 CloudFront, VPC 오리진, internal ALB 뒤에 있습니다. Pod는 주문 내보내기 S3 버킷 하나를 읽을 수 있는 EKS Pod Identity 역할을 씁니다. 노드 IMDS hop limit은 1입니다. 저장소는 GitHub 프라이빗 저장소이고, 클러스터는 3.1절의 읽기 전용 방식으로 연결돼 있습니다.

**1단계: finding.** 기존 스캐너가 `orders-api`의 이미지 프록시 핸들러에서 서버 측 요청 위조(SSRF)를 보고했고, Continuum이 이를 finding으로 받습니다. 파일과 줄, CWE, 스캐너 심각도, 인증 없이 핸들러에 닿을 수 있는지 적습니다.

**2단계: 컨텍스트.** 인벤토리로 경로를 따라갑니다. CloudFront -> VPC 오리진 -> internal ALB -> target group binding -> Pod. 그다음 영향 범위입니다. Pod 역할은 내보내기 버킷에 닿고, Pod에서 IMDS에는 닿지 않으며, NetworkPolicy가 송신을 결제 서비스와 S3 엔드포인트로 제한합니다. 이 사실들 중 무엇이 우선순위를 올리고 무엇이 내리나요? 그중 증명된 경로가 아니라 Continuum이 추론하는 구성 정보는 어느 것인가요?

**3단계: 검증.** Continuum은 증거 수준을 매기고, 재현할 수 있으면 샌드박스에서 익스플로잇을 실행합니다. 수정 검토에 들어가기 전에 팀이 요구할 증거를 정합니다. 정적 증명, 재현된 익스플로잇, 또는 CloudFront를 거치는 배포 경로의 침투 테스트 중 무엇인가요?

**4단계: issue와 패치.** finding이 심각도, 증거, 풀 리퀘스트 형태의 패치를 가진 issue로 승격됩니다. Learn 모드에서는 사람이 검토하고 병합합니다. Continuum은 풀 리퀘스트를 추적하고, 최신 수정 실행의 요청이 모두 원래 대상 브랜치에 병합되면 그 issue를 새 finding에 대해 닫습니다. 검토 체크리스트는 이렇습니다. 패치가 거부 목록이 아니라 허용 호스트 목록을 추가하는가, 기존 테스트를 통과하는가, Kubernetes 매니페스트·보안 그룹·로드 밸런서 설정을 바꾸는가. 패치가 internet-facing 로드 밸런서, 퍼블릭 IP, `0.0.0.0/0` 규칙을 들여와서는 안 됩니다.

**5단계: Enforce로 가기 전의 가드레일.** 표를 채웁니다. 왼쪽 두 열은 API 레퍼런스에서 왔고 나머지는 팀의 정책입니다.

| 가드레일 | 지금 쓸 수 있는 통제 | 팀의 결정 |
| --- | --- | --- |
| 이 환경에서는 패치를 만들지 않음 | `patchCreationPolicy: DISABLED` | |
| 심각도가 높은 finding만 추적 | `focusMode: FOCUSED`(기본값 `COMPREHENSIVE`) | |
| 스캔당 작업량 제한 | `issueBudget.maxIssuesPerScan`(1~1000, 0이면 제한 없음) | |
| 빌드 중 송신 제한 | `network.allowedDomains` | |
| 모든 병합에 사람 승인 | Git 제공자의 브랜치 보호(Continuum 설정 아님) | |
| 무인으로 돌려도 되는 수정 유형 | 현재 API로는 설정 불가. 출시 블로그는 테스트 커버리지, 범위 한계, 과거 성공률을 향후 신뢰 관문으로 언급 | |
| 롤백 담당자와 기한 | 프로세스 통제 | |

**6단계: 계정 밖으로 나가는 것.** 4절에서 이 시나리오에 해당하는 항목을 고릅니다. 소스 코드, 샌드박스 익스플로잇, 추론 위치, 로그. 저장소를 연결하기 전에 이 중 데이터 취급 규칙과 충돌하는 것이 있는지 결정합니다.

**7단계: 마무리.** 병합 뒤 노출이 사라졌음을 무엇으로 보여 주나요? 재스캔과 CloudFront를 거치는 침투 테스트 실행을 근거로 듭니다. 별도로 Security Hub Network Scanning에 도달 가능한 포트 finding이 계속 없어야 하며, 이는 패치가 새 공개 경로를 열지 않았다는 증거일 뿐 CloudFront 경로 자체를 시험하지는 않습니다([13장](./13-defense-in-depth-incident-response.md#traffic-inventory)).

토의 포인트. 2단계: internal ALB와 NetworkPolicy가 도달 범위를 줄이지만 CloudFront 경로 때문에 핸들러는 여전히 인터넷에서 닿을 수 있고, 실제 영향은 버킷 접근입니다. 5단계: 이 과정 기준으로는 `patchCreationPolicy`를 켜 두고, 브랜치 보호를 유지하며, 병합 후 되돌리지 않은 Continuum 패치의 이력이 측정될 때까지 무인 유형을 허용하지 않는 답이 합리적입니다.

## 6. 기억할 한계 {#limits}

- Code vulnerabilities, supply chain, agents, threats, web app은 아시아 태평양(서울)에서 제공하지 않습니다. 침투 테스트는 AWS Security Agent 콘솔과 API로 제공합니다.
- Code vulnerabilities의 Enforce 모드는 발표됐지만 2026년 12월 15일 기준 API 레퍼런스에 설정이 없습니다.
- 도달 가능성은 구성에서 추론한 것이지 증명이 아닙니다.
- Supply chain 차단은 그 경로를 거치는 설치에만 적용되고, KEV와 심각도 차단은 직접 규칙을 만들어야 합니다.
- Agents, threats, web app은 gated preview입니다. 신청해야 쓸 수 있고 동작이 바뀔 수 있습니다.

## 다음 학습

- [이미지 보안](./07-image-security.md)
- [런타임 보안](./08-runtime-security.md)
- [다층 보안과 침해 대응](./13-defense-in-depth-incident-response.md)
- [EKS 노드 IAM 권한을 IRSA와 Pod Identity로 이전하기](./17-eks-workload-identity-migration.md)
- [장 퀴즈](../quizzes/security/18-aws-continuum-quiz.md)

## 참고 자료

모두 2026년 12월 15일에 읽었습니다.

- [What is AWS Continuum?](https://docs.aws.amazon.com/continuum/latest/userguide/what-is-continuum.html)
- [Code vulnerabilities](https://docs.aws.amazon.com/continuum/latest/userguide/code-vulnerabilities.html)
- [Adding AWS context](https://docs.aws.amazon.com/continuum/latest/userguide/cv-adding-context.html)
- [Connecting an Amazon EKS cluster to AWS Continuum](https://docs.aws.amazon.com/continuum/latest/userguide/cv-onboard-eks-cluster.html)
- [Using AWS Continuum with coding agents](https://docs.aws.amazon.com/continuum/latest/userguide/cv-coding-agent-plugin.html)
- [Software supply chain](https://docs.aws.amazon.com/continuum/latest/userguide/software-supply-chain.html), [개념](https://docs.aws.amazon.com/continuum/latest/userguide/sc-concepts.html)
- [Security for GitLab integrations in AWS Continuum](https://docs.aws.amazon.com/continuum/latest/userguide/gitlab-integration-security.html)
- [Comparing Continuum for penetration testing and AWS Security Agent](https://docs.aws.amazon.com/continuum/latest/userguide/pt-security-agent-comparison.html)
- [Data protection in AWS Continuum](https://docs.aws.amazon.com/continuum/latest/userguide/data-protection.html)
- [AWS Continuum quotas](https://docs.aws.amazon.com/continuum/latest/userguide/quotas.html)
- [AWS CLI: continuum](https://docs.aws.amazon.com/cli/latest/reference/continuum/index.html), [update-environment](https://docs.aws.amazon.com/cli/latest/reference/continuum/update-environment.html)
- [AWS Security Agent: 복원력(리전 목록)](https://docs.aws.amazon.com/securityagent/latest/userguide/resilience.html), [침투 테스트 만들기](https://docs.aws.amazon.com/securityagent/latest/userguide/perform-penetration-test.html), [CI/CD 파이프라인](https://docs.aws.amazon.com/securityagent/latest/userguide/cicd-pentest.html), [일시 중지와 재개](https://docs.aws.amazon.com/securityagent/latest/userguide/pause-resume-penetration-test.html)
- [AWS Continuum 제품 페이지](https://aws.amazon.com/continuum/), [FAQ](https://aws.amazon.com/continuum/faqs/), [요금](https://aws.amazon.com/continuum/pricing/)
- [AWS Security Blog: AWS Security Agent on-demand penetration testing now generally available](https://aws.amazon.com/blogs/security/aws-security-agent-on-demand-penetration-testing-now-generally-available/)
- [AWS News Blog: AWS Continuum for code vulnerabilities is now generally available](https://aws.amazon.com/blogs/aws/aws-continuum-for-code-vulnerabilities-is-now-generally-available/)
- What's New: [6월 17일](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-continuum/), [9월 30일](https://aws.amazon.com/about-aws/whats-new/2026/09/aws-continuum-penetration/), [10월 5일](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-penetration-testing/), [10월 22일](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-continuum-for-code-vulnerabilities-is-now-generally-available/), [11월 19일](https://aws.amazon.com/about-aws/whats-new/2026/11/continuum-pentest-pause-resume/), [11월 20일](https://aws.amazon.com/about-aws/whats-new/2026/11/continuum-pentest-cost-estimates/), 12월 1일: [연속 침투 테스트·위협 모델링 정식 출시](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-continuous-pentest-ga/), [OpenAI Daybreak](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-integrates-openai-daybreak/), [software supply chain](https://aws.amazon.com/about-aws/whats-new/2026/12/continuum-software-supply-chain-preview/), [agents](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-agents-gated-preview/), [threats](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-for-threats-gated-preview/), [web app](https://aws.amazon.com/about-aws/whats-new/2026/12/aws-continuum-web-app-gated-preview/)
