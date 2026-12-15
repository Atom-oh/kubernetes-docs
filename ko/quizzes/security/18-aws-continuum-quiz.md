# AWS Continuum 퀴즈

> **마지막 업데이트**: 2026년 12월 15일

[본문 보기](../../security/18-aws-continuum.md)

### 1. Continuum code vulnerabilities에서 issue란?

- A) 기존 보안 도구에서 Continuum이 받아들인 모든 스캐너 원본 결과
- B) 증거와 패치를 가진, 승격된 확인 finding
- C) 스캔이 끝날 때마다 Continuum이 저장소에 여는 GitHub 이슈
- D) collector가 전달한 Security Hub finding

<details>
<summary>정답 보기</summary>

**정답: B) 증거와 패치를 가진, 승격된 확인 finding**

**설명:** finding은 보고된 취약점 하나이고 Continuum이 악용 가능성을 검증합니다. 확인된 finding은 issue로 승격되어 심각도, 검증 증거, Continuum이 만든 패치를 가집니다. environment, integration, collector, scan이 API 레퍼런스의 나머지 리소스입니다.

</details>

### 2. 서울의 팀이 아시아 태평양(서울)에서 Continuum 침투 테스트를 돌리려 한다. 2026년 12월 15일 기준으로 맞는 설명은?

- A) 서울에서는 어떤 콘솔로도 침투 테스트를 아직 제공하지 않는다
- B) 서울에서 쓰려면 Continuum preview 페이지에서 gated preview를 신청해야 한다
- C) 서울에서는 새 Continuum 콘솔 경험에서만 쓸 수 있다
- D) AWS Security Agent 콘솔과 API로 쓸 수 있다

<details>
<summary>정답 보기</summary>

**정답: D) AWS Security Agent 콘솔과 API로 쓸 수 있다**

**설명:** 2026년 9월 30일 게시물이 서울을 추가했고, AWS Security Agent 복원력 페이지는 ap-northeast-2를 포함한 15개 리전을 나열합니다. 비교 페이지는 Continuum 콘솔의 침투 테스트 리전을 미국 동부(버지니아 북부)와 미국 서부(오레곤)로 적습니다.

</details>

### 3. Continuum for code vulnerabilities가 정식 출시된 리전은?

- A) AWS Security Hub를 제공하는 모든 상용 리전
- B) 침투 테스트를 제공하는 15개 리전
- C) 미국 동부(버지니아 북부)와 미국 서부(오레곤)
- D) 미국 동부(버지니아 북부), 미국 서부(오레곤), 아시아 태평양(서울)

<details>
<summary>정답 보기</summary>

**정답: C) 미국 동부(버지니아 북부)와 미국 서부(오레곤)**

**설명:** 2026년 10월 22일 출시 블로그가 미국 동부(버지니아 북부)와 미국 서부(오레곤)를 명시합니다. 리전별 API 카탈로그에도 ap-northeast-2에는 Continuum 코드 API가 없습니다.

</details>

### 4. 10월 22일 발표는 code vulnerabilities를 Learn 모드에서 Enforce 모드로 바꿀 수 있다고 한다. 현재 API 레퍼런스에는 무엇이 있는가?

- A) 패치 생성·focus 모드·issue 예산 설정은 있지만 Enforce 설정은 없다
- B) 환경마다 LEARN·ENFORCE 값을 갖는 operatingMode 필드가 있다
- C) 새로 만드는 모든 환경의 기본값이 이미 Enforce 모드로 되어 있다
- D) 풀 리퀘스트에 GitHub 레이블을 붙이면 그 풀 리퀘스트에만 Enforce 모드가 켜진다

<details>
<summary>정답 보기</summary>

**정답: A) 패치 생성·focus 모드·issue 예산 설정은 있지만 Enforce 설정은 없다**

**설명:** update-environment 레퍼런스에는 patchCreationPolicy(ENABLED·DISABLED), focusMode, issueBudget, network.allowedDomains가 있습니다. 출시 블로그는 지금은 모든 수정에 사람 승인이 필요하다고 씁니다. Enforce는 발표된 개념이지 설정할 수 있는 기능이 아닙니다.

</details>

### 5. Continuum은 연결된 EKS 클러스터의 Kubernetes 상태를 어떻게 읽는가?

- A) Continuum이 kube-system에 읽기 전용 서비스 계정으로 설치하는 에이전트 DaemonSet
- B) AWS 소유 IP 대역으로 제한한 퍼블릭 클러스터 엔드포인트
- C) EKS cluster communication service와 읽기 전용 RBAC
- D) Continuum 관리 VPC와 클러스터 VPC 사이의 VPC 피어링

<details>
<summary>정답 보기</summary>

**정답: C) EKS cluster communication service와 읽기 전용 RBAC**

**설명:** 사용 설명서는 퍼블릭 엔드포인트, VPC 피어링, 에이전트가 모두 필요 없다고 씁니다. 접근은 신뢰 전용 역할 `ContinuumKubernetesReader-<collector-id>`, continuum:readers 그룹으로의 access entry, Secret을 뺀 get·list·watch ClusterRole로 이뤄집니다.

</details>

### 6. 클러스터를 Continuum에 연결했을 때 Envoy Gateway 설정 파일에 자격 증명을 값으로 넣으면 안 되는 이유는?

- A) collector가 그 파일을 통째로 보관한다
- B) Continuum이 필요 없는 라우팅 설정을 지우려고 파일을 다시 쓴다
- C) Envoy Gateway가 시작할 때 ConfigMap 안의 자격 증명을 거부한다
- D) 그 파일이 finding마다 Security Hub에 함께 게시된다

<details>
<summary>정답 보기</summary>

**정답: A) collector가 그 파일을 통째로 보관한다**

**설명:** collector는 이름을 지정한 ConfigMap만 읽고 라우팅 설정만 보관하지만, Envoy Gateway 설정 파일은 예외로 통째로 보관합니다. valueFrom으로 Kubernetes Secret을 참조합니다.

</details>

### 7. Continuum이 취약한 핸들러가 인터넷에서 닿지 않는다고 보고했다. 이 결과는 어떻게 다뤄야 하는가?

- A) 핸들러까지 가는 네트워크 경로가 없다는 증명으로
- B) AWS 소유 IP에서 탐침한 Network Scanning finding과 같은 것으로
- C) issue를 닫을 수 있는 침투 테스트 결과로
- D) 구성에서 추론한 우선순위 신호로

<details>
<summary>정답 보기</summary>

**정답: D) 구성에서 추론한 우선순위 신호로**

**설명:** Adding AWS context 페이지는 Continuum이 형식적인 네트워크 도달성 증명을 하지 않는다고 적습니다. 증명이 필요하면 13장의 오리진 직접 접근 시험 같은 경로 시험을 유지합니다.

</details>

### 8. 고객 정책이 하나도 없을 때 Continuum for software supply chain이 차단하는 패키지는?

- A) 심각도가 공개된 CVE가 하나라도 있는 모든 패키지
- B) 기본으로 차단되는 CISA KEV 카탈로그의 패키지
- C) 악성 패키지 기준선에 걸린 패키지
- D) 없다. 차단에는 항상 고객 관리형 정책이 필요하다

<details>
<summary>정답 보기</summary>

**정답: C) 악성 패키지 기준선에 걸린 패키지**

**설명:** 기준선은 항상 켜져 있고 항상 ENFORCE이며 끌 수 없습니다. KEV와 INSPECTOR_SEVERITY는 그 신호를 쓰는 규칙을 직접 추가해야 차단합니다.

</details>

### 9. AUDIT 모드의 supply chain 규칙이 패키지에 일치했고 적용되는 예외가 없다. 결정은?

- A) 평가 결과 DENY, 집행 결과 ALLOW
- B) 평가 결과 ALLOW, 집행 결과 DENY, 사유 NO_DENY_MATCH
- C) 일치한 규칙은 항상 설치를 막으므로 둘 다 DENY
- D) AUDIT 규칙은 CloudWatch에만 남으므로 결정이 기록되지 않는다

<details>
<summary>정답 보기</summary>

**정답: A) 평가 결과 DENY, 집행 결과 ALLOW**

**설명:** AUDIT는 설치를 막지 않고 무엇이 막혔을지 보여 줍니다. 사유는 POLICY_RULE_MATCHED이고, 클라이언트는 집행 결과만 따릅니다.

</details>

### 10. Continuum for agents(gated preview)는 Amazon EKS에서 실행되는 에이전트를 어떻게 처리하는가?

- A) 소유자가 등록하지 않은 에이전트를 계정에서 삭제한다
- B) 다른 워크로드와 격리하려고 에이전트 Pod를 Fargate로 옮긴다
- C) 각 에이전트의 IAM 역할에서 본래 업무를 넘는 권한을 제거하도록 다시 쓴다
- D) AWS Agent Registry에 게시해 소유자가 확인하게 한다

<details>
<summary>정답 보기</summary>

**정답: D) AWS Agent Registry에 게시해 소유자가 확인하게 한다**

**설명:** 2026년 12월 1일 발표에 따르면 AWS, Azure, Google Cloud의 에이전트를 ID, 권한, 모델, 도구와 함께 인벤토리로 만들고, EKS 에이전트는 AWS Agent Registry에 게시합니다. gated preview이며 4개 리전에서 제공하고 서울은 없습니다.

</details>

### 11. 앱이 CloudFront, VPC 오리진, internal ALB 뒤에 있다. 이 과정의 규칙을 지키는 침투 테스트 구성은?

- A) 테스트 기간 동안 ALB를 internet-facing으로 바꿔 둔다
- B) CloudFront 도메인으로 테스트하고 ALB 규칙은 그대로 둔다
- C) ALB 보안 그룹에 0.0.0.0/0을 잠시 넣었다가 테스트 뒤에 지운다
- D) 테스터가 직접 닿도록 Pod 하나에 퍼블릭 IP를 붙인다

<details>
<summary>정답 보기</summary>

**정답: B) CloudFront 도메인으로 테스트하고 ALB 규칙은 그대로 둔다**

**설명:** CloudFront 도메인을 테스트하면 AWS WAF를 포함한 실제 공개 경로를 시험합니다. 내부 전용 서비스는 VPC 구성을 쓰고, 인그레스 예외는 담당자와 만료를 기록합니다.

</details>

### 12. AWS Security Agent 복원력 페이지는 아시아 태평양(서울)의 침투 테스트 추론을 어떻게 설명하는가?

- A) 추론은 서울 안에 머문다
- B) 모델 추론을 쓰지 않는다
- C) 상용 리전 전체에 걸친 글로벌 교차 리전 추론을 쓴다
- D) SCP로 서울에 묶을 수 있다

<details>
<summary>정답 보기</summary>

**정답: C) 상용 리전 전체에 걸친 글로벌 교차 리전 추론을 쓴다**

**설명:** 뭄바이, 서울, 싱가포르, 상파울루는 글로벌 교차 리전 추론을 씁니다. 침투 테스트의 교차 리전 추론은 항상 켜져 있고 SCP로 경로를 바꿀 수 없습니다. 데이터 레지던시 요구 사항과 함께 따져 봅니다.

</details>

### 13. 침투 테스트 실행의 일시 중지와 재개에 대해 맞는 설명은?

- A) 생성 후 7일 안에 재개 가능, CI/CD 실행은 일시 중지 불가
- B) 발견 사항이 남아 있으면 어떤 실행이든 언제든 재개할 수 있다
- C) CI/CD 파이프라인이 시작한 실행만 일시 중지·재개할 수 있다
- D) Stop run으로 멈춘 실행도 나중에 새 자격 증명으로 재개할 수 있다

<details>
<summary>정답 보기</summary>

**정답: A) 생성 후 7일 안에 재개 가능, CI/CD 실행은 일시 중지 불가**

**설명:** AWS Security Agent 안내서는 7일을 생성 시점부터 셉니다. Stop run으로 끝낸 실행은 재개할 수 없고, 파이프라인은 변경마다 새 실행을 시작합니다.

</details>
