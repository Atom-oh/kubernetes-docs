# 08. Elastic Load Balancing for Envoy: 관리형 Envoy 데이터 플레인

> **마지막 업데이트**: 2026년 12월 28일
> **실습 경계**: 책상 연습만 합니다. 마이그레이션 결정 기록을 문서로 작성할 뿐이며, 이 장은 프록시, 로드 밸런서, CloudFront 배포, 보안 그룹, IAM 역할, Kubernetes 객체를 만들지 않고 어떤 시스템에도 트래픽을 보내지 않습니다. 아래 YAML은 읽기용이며 적용하지 않습니다.
> **검증 상태**: 2026년 11월 25일 AWS What's New 게시물, *ELB for Envoy 사용 설명서*(개요, 프록시 동작 방식, 프록시가 Envoy를 실행하는 방식, 구성 한도, AWS WAF, 지표, 로그, 암호화, 할당량, 프록시 지표 보기, ACM 인증서로 TLS 종료, Use ELB for Envoy with Kubernetes, Kubernetes 개요와 시작하기), Elastic Load Balancing FAQ와 요금 페이지, CloudFront VPC 오리진 페이지, AWS가 소유한 `elb-envoy-remote-infra-provider` v1.0.0 문서와 CRD 참조, Envoy Gateway v1.10.0 API 타입, Network Load Balancer CloudWatch 지표 페이지, Envoy xDS 프로토콜·헬스 체크·명령줄·Wasm·클러스터 통계·HTTP 연결 관리자 통계 페이지를 2026년 12월 15일에 읽었습니다. **검증하지 못한 것**: ELB for Envoy 프록시를 CloudFront VPC 오리진으로 쓸 수 있는지(CloudFront 페이지는 ALB, NLB, EC2 인스턴스만 나열하므로 이 장은 지원되지 않는 것으로 다룹니다), AWS가 패치를 적용할 때 노드별 드레인 시간(직접 구성을 갱신할 때의 60초 드레인만 문서화됨), 기존 프록시를 새 Envoy 마이너 버전으로 옮기는 절차, 대상 그룹을 프록시 대상으로 쓰는 방법, AWS App Mesh 지원 종료와의 관계. 아무것도 배포하거나 측정하지 **않았습니다**. 마지막의 [도쿄 리전 부록](#measured-tokyo)은 2026년 12월 28일에 추가한 시리즈 글의 공개 측정값이며 이 문장의 범위 밖입니다.

이 장을 마치면 Envoy를 Elastic Load Balancing(ELB) for Envoy 프록시로 실행할 때 AWS가 운영하는 것과 여전히 내가 책임지는 것을 구분하고, 구성이 프록시에 어떻게 전달되는지, ALB, NLB, GWLB, VPC Lattice, 자체 관리 Envoy Gateway, Istio ingress gateway와 비교해 어디에 맞는지, Envoy Gateway 설치가 데이터 플레인을 어떻게 옮기는지, 그리고 지금 마이그레이션을 **no-go**로 만드는 사실이 무엇인지 말할 수 있어야 합니다.

이 장은 Gateway API 객체([Kubernetes Gateway API](./04-gateway-api.md))나 AWS Load Balancer Controller([AWS Load Balancer Controller](./03-aws-lb-controller.md))를 다시 가르치지 않습니다. 이 과정의 엣지 경로(CloudFront → VPC 오리진 → internal ALB 또는 NLB)는 [expert 워크북 08](./expert/08-cdn-edge-delivery.md#edge-origin-path)에, 엣지 WAF 설계는 [expert 워크북 09](./expert/09-edge-security-waf-ddos.md)와 [WAF·엣지·API 보안](../security/14-waf-edge-api-security.md)에 있습니다. 클라우드에서 L4와 L7 로드 밸런싱이 놓이는 위치는 [네트워크 기초 Part 4](../basics/06-network-fundamentals-part4.md)에 요약되어 있습니다. L4 로드 밸런서 내부 구조([expert 워크북 10](./expert/10-l3-l4-switching-load-balancing.md))와 WAF 규칙 작성([expert 워크북 11](./expert/11-waf-rule-engineering.md))은 형제 장에서 더 깊이 다룹니다.

**준비 조건:** 텍스트 편집기와 AWS, Envoy Gateway 문서만 있으면 됩니다. AWS 계정은 필요 없습니다. 직접 구축하면 ELB for Envoy 시간당 요금과 LCU(Load Balancer Capacity Unit, 로드 밸런서 용량 단위) 요금, 대상과 컨트롤 플레인의 EC2 또는 EKS 요금, 데이터 전송, CloudWatch 요금이 발생하며 그 **비용과 정리 책임은 학습자 본인**에게 있습니다. GA 시점에 아시아 태평양(서울) 리전에서는 제공되지 않습니다(11절).

## 1. 질문을 정하고 읽기

이 장의 숫자와 동작은 첫 열의 페이지에서 가져왔습니다. 각 페이지를 마지막 열의 질문을 들고 읽습니다.

| 읽을 자료 | 중요한 이유 | 내 말로 답할 질문 |
|---|---|---|
| [What is ELB for Envoy?](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html), [What's New: GA](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/) | 범위와 책임 분담 | 사용 설명서는 내 책임 세 가지와 서비스 책임 네 가지로 무엇을 나열하는가? |
| [How the proxy runs Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html), [Envoy configuration](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html) | 구성 전달 | 어떤 bootstrap 필드를 받으며, API는 통과했지만 `envoy --mode validate`에서 실패한 구성은 어떻게 되는가? |
| [Configuration limits and unsupported features](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) | 확장 호환성 | 마이그레이션 전에 제거해야 하는 Envoy 기능은 무엇이고, 허용되는 유일한 Wasm 런타임은 무엇인가? |
| [How proxies work](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html), [Restrict access with VPC origins](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html) | 네트워크 배치 | 프록시를 `internal`로 만들 수 있는가? CloudFront VPC 오리진이 가리킬 수 있는 자원 목록에 있는가? |
| [Kubernetes 개요](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html), [컨트롤러 마이그레이션 안내](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md) | EKS 경로 | 기존 Envoy Gateway 설치를 전환하지 않고 나란히(side by side) 옮기는 이유는? |
| [Proxy metrics](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html), [Proxy logs](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html) | 증거 | 같은 이름의 대응 지표가 없는 ALB 지표는 무엇이며, `UpstreamResponseTime`의 단위는? |
| [ELB 요금: ELB for Envoy](https://aws.amazon.com/elasticloadbalancing/pricing/), [Quotas](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html) | 비용과 한도 | Wasm이나 외부 인가를 추가하면 어떤 LCU 차원이 커지는가? |

읽은 뒤 Gateway 하나의 요청 경로를 그리고, 상자마다 소유자를 AWS, 플랫폼 팀, 애플리케이션 팀 중에서 표시합니다. 비교할 답은 4절에 있습니다.

## 2. 관리형 Envoy가 필요한 이유

Envoy를 직접 Kubernetes ingress로 운영하는 팀(Envoy Gateway, Contour, Istio ingress gateway, 순수 Envoy)은 라우팅과 무관한 네 가지 일을 떠안습니다.

| 일 | 자체 관리 플릿에서의 의미 |
|---|---|
| **패치 주기** | Envoy 보안 릴리스마다 모든 프록시에, 그리고 그 아래 OS나 노드 이미지에도 배포해야 합니다. 저장소의 [Istio 개요](../service-mesh/istio/README.md)가 그 형태를 보여 줍니다. Istio 보안 공지 하나가 Envoy 취약점 여러 건을 묶어 다뤘고, 수정은 직접 일정을 잡는 업그레이드입니다 |
| **CVE 노출 기간** | 공개 시점부터 배포 완료까지 엣지 프록시가 알려진 취약 바이너리로 동작합니다 |
| **확장** | 레플리카 수, HPA, PodDisruptionBudget, 가용 영역별 노드 용량, 앞단 NLB |
| **폭발 반경** | 워크로드와 노드를 공유하는 프록시는 커널도 공유합니다. 프록시의 제로데이가 노드 수준 문제가 됩니다 |

흔한 탈출구는 AWS가 운영하고 패치하는 ALB입니다. 대가는 Envoy의 프로그래밍 가능성입니다. ALB는 자체 규칙과 액션을 평가하지만 Lua 스크립트, Wasm 필터, 외부 처리 서비스를 넣을 수는 없습니다.

ELB for Envoy는 그 사이를 노립니다. AWS는 로드 밸런서마다 **Nitro 하드웨어 격리가 적용된 전용 EC2 인스턴스**에서 오픈소스 Envoy를 실행하므로 "Envoy의 제로데이가 해당 로드 밸런서 안에 머문다"고 설명하며, 고객은 **기존 Envoy 구성, 확장, 컨트롤 플레인을 그대로 가져온다**고 합니다([What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)). 제품 페이지는 "Application Load Balancer와 같은 단일 테넌트 아키텍처"이며 VPC 암호화가 기본으로 켜져 있다고 덧붙입니다([제품 페이지](https://aws.amazon.com/elasticloadbalancing/elbproxy/)). 사용 설명서 자체의 표현은 더 좁고, 기억해 둘 가치가 있습니다. ALB와 NLB가 "대부분의 표준 로드 밸런싱 요구에 맞는 선택"이고, ELB for Envoy는 Envoy의 전체 기능을 관리형 서비스로 필요로 하는 고객을 위한 것입니다([what-is](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)).

## 3. 서비스에 넘기는 것

**프록시**(proxy)는 내가 생성하는 자원입니다. 클라이언트의 단일 접점이며 내 구성으로 Envoy를 실행합니다. 생성할 때 다음을 제공합니다([what-is](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html)).

| 입력 | 사용 설명서의 내용 |
|---|---|
| 구성 파일 | Envoy **bootstrap YAML**(`configurationFile`) |
| 구성 아카이브(선택) | bootstrap이 참조하는 파일의 ZIP. Envoy가 파일 시스템 루트로 보는 디렉터리에 풀립니다. 아카이브 루트의 `envoy.yaml`은 무시됩니다 |
| 프록시 버전 | Envoy major.minor(`proxyVersion`). 출시 시점에는 `1.40`만 받으며, 그 버전 안의 패치 릴리스와 OS 업데이트는 AWS가 적용합니다 |
| 프록시 역할 | 프록시가 로그를 게시하고 AWS 서비스를 호출할 때 쓰는 IAM 역할(예: `aws_lambda` 필터를 통한 Lambda 호출) |
| 서브넷 | 한 VPC의 서로 다른 가용 영역에 최소 2개 |
| 보안 그룹 | 최소 1개 |
| IP 주소 지정 | IPv4와 IPv6를 따로 설정(5절) |

구성은 같은 플릿 위에서 세 가지 방식 중 하나로 Envoy에 닿습니다([how proxies work](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)).

1. 콘솔, AWS CLI(`aws elb-proxy`), CloudFormation(`AWS::ElasticLoadBalancingProxy::Proxy`)으로 넘기는 **정적 bootstrap**. 바꾸려면 프록시를 갱신합니다.
2. **직접 운영하는 xDS 컨트롤 플레인**. bootstrap의 `static_resources`에 컨트롤 플레인 클러스터를 선언하고 `dynamic_resources`(LDS, CDS, ADS)가 그것을 가리키게 합니다. "xDS 컨트롤 플레인은 직접 운영하며 ELB for Envoy는 제공하지 않습니다"([Envoy configuration](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html)).
3. **Amazon EKS의 Envoy Gateway**. remote infrastructure provider가 프록시를 만들고 Envoy Gateway가 xDS를 제공합니다(8절).

bootstrap에는 제한이 있습니다. 최상위 필드는 `static_resources`, `dynamic_resources`, `hds_config`, `stats_sinks`, `stats_config`, `admin`, `application_log_config`, `cluster_manager`, 그리고 `node.cluster`(다른 `node` 필드는 불가)만 받으며, 그 밖의 필드가 있으면 호출이 실패합니다. Envoy 명령줄은 서비스가 소유합니다. `--service-node`를 인스턴스 ID로, `--service-cluster`를 프록시 이름으로(`node.cluster`가 없을 때), `--service-zone`을 AZ로 설정하고 드레인 타이머와 로그 수준도 정합니다. **Envoy CLI 플래그는 직접 설정할 수 없습니다**([how the proxy runs Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)).

검증은 **두 단계**입니다. `CreateProxy`와 `UpdateProxyConfiguration`은 선택한 버전의 스키마(알 수 없는 필드, `typed_config` 타입, proto 제약)로 YAML을 동기적으로 검사하고, 문제가 있으면 필드 이름을 담은 `ValidationException`으로 실패합니다. 서비스는 Envoy를 시작하거나 재시작하기 전에 전체 구성에 `envoy --mode validate`도 실행합니다. 이 단계에서 실패한 구성은 적용되지 않으며, 갱신이라면 **이전 구성이 계속 트래픽을 처리합니다**. 이 두 번째 단계는 Envoy가 시작할 때 하는 검사도 포함합니다. 예를 들어 참조한 파일이 있는지 확인하므로, 구성 아카이브에 없는 파일을 가리키는 bootstrap은 API 호출은 통과해도 여기서 실패합니다([how the proxy runs Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html)). 스키마를 통과했다고 해서 그 확장이 서비스의 Envoy 빌드에 들어 있다는 뜻은 아닙니다. 빠진 확장은 두 번째 단계에서 실패합니다([limits](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html)).

**ACM으로 TLS 종료.** ACM 인증서(같은 계정, 같은 리전)를 콘솔이나 `aws elb-proxy associate-certificate`로 프록시에 연결합니다. CloudFormation으로는 연결할 수 없습니다. `aws elb-proxy list-certificate-associations`에서 연결이 `active`가 될 때까지 기다린 뒤, 리스너의 `DownstreamTlsContext`에서 `common_tls_context.tls_certificate_sds_secret_configs`의 `name`에 인증서 ARN을 적고 `sds_config`는 두지 않습니다. 인증서는 프록시가 런타임에 공급하므로 개인 키가 구성에 들어가지 않습니다([Terminate TLS with an ACM certificate](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/tls-acm-certificate.html)).

### 풀이 예시: 마이그레이션 전에 bootstrap 분류하기

엣지 Envoy를 자체 관리하던 bootstrap에 아래 다섯 항목이 있습니다. 위 페이지를 기준으로 하나씩 판정합니다.

| 기존 bootstrap의 항목 | 판정 | 이유 |
|---|---|---|
| `xds_cluster`가 있는 `static_resources`와 `dynamic_resources.ads_config` | 유지 | 두 필드 모두 허용되며, xDS는 갱신 유형 제한 없이 지원됩니다 |
| `node.id: edge-1` | 제거 | `node.cluster`만 허용되고, 노드 ID는 서비스가 인스턴스 ID로 설정합니다 |
| HTTP connection manager의 `envoy.access_loggers.file` | 교체 | file, stderr, stdout 로거는 xDS로 전달돼도 거부됩니다. OpenTelemetry, HTTP 또는 TCP gRPC, Fluentd 로거를 씁니다 |
| 컨테이너 인자의 `--concurrency 4` | 삭제 | CLI 플래그는 서비스가 소유합니다 |
| `vm_config.runtime: envoy.wasm.runtime.wamr`인 Wasm 필터 | 변경 | V8(`envoy.wasm.runtime.v8`)만 허용되며, 런타임을 비우면 V8이 쓰입니다 |

## 4. 책임 분담과 요청 경로

<a id="responsibility-split"></a>

| 관심사 | AWS | 나 | 출처 |
|---|---|---|---|
| 프록시 컴퓨팅과 플릿 | "ELB for Envoy 계정"에서 플릿을 실행·운영하며, Nitro 격리가 적용된 전용 EC2 인스턴스 | 크기를 정할 것이 없음. 레플리카나 HPA 없음 | [Use ELB for Envoy with Kubernetes](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes.html), [What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/) |
| 확장과 가용성 | 부하를 측정해 확장하고 최소 2개 AZ에서 실행 | 서브넷 선택, 서브넷의 여유 IP 주소 유지 | [what-is](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html), [how proxies work](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| OS 패치 | 정기 OS 패치 적용 | 없음 | [what-is](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html) |
| Envoy 패치와 CVE | CVE를 감시하고 선택한 마이너 버전 안의 Envoy 패치 릴리스를 적용. 새 오픈소스 릴리스를 검증(qualify). AZ별 롤링 업데이트와 트래픽 저하 시 자동 롤백(FAQ) | 마이너 버전 선택. AWS Health Dashboard가 지원 종료를 알리면 업그레이드 계획 | [how the proxy runs Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html), [FAQ](https://aws.amazon.com/elasticloadbalancing/faqs/), [제품 페이지](https://aws.amazon.com/elasticloadbalancing/elbproxy/) |
| 버전 수명 주기 | 서비스의 각 Envoy 버전을 2년간 지원(FAQ는 업스트림 1년과 비교) | 지원 종료 전에 이동 | [FAQ](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| Envoy 구성 | 두 단계로 검증하고, JA3/JA4가 켜진 TLS inspector, 헬스·관리 확장, 웹 ACL이 연결되면 AWS WAF 필터를 주입 | 정확성, 성능 튜닝, 디버깅과 가시성 도구 | [what-is](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html), [how the proxy runs Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| 컨트롤 플레인 | 제공하지 않음 | 내 xDS 서버(예: Envoy Gateway)의 가용성, 인증서, 업그레이드 | [Envoy configuration](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html) |
| 확장과 그 서비스 | Envoy 빌드 실행 | Lua 스크립트, Wasm 모듈, `ext_proc`·`ext_authz` 서비스와 그 용량 | [limits](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| 네트워크 | 데이터 플레인 ENI를 내 서브넷에 배치 | 서브넷, 보안 그룹, 대상까지의 라우팅, 프록시 역할, ACM 인증서, 웹 ACL, 선택적 KMS 키 | [how proxies work](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html), [encryption](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/proxy-encryption.html) |

출처 구분에 주의합니다. 사용 설명서의 책임 목록에는 "정기 운영 체제 패치 적용"과 "새 오픈소스 Envoy 릴리스 검증"이 있습니다. **Envoy** CVE 자동 패치는 What's New 게시물, FAQ, 그리고 버전 안의 패치 릴리스를 적용한다는 문장에서 나옵니다. FAQ의 롤백 약속은 내 카나리 배포를 대신하는 것이 아니라, 내 변경 기록으로 확인할 서비스 동작으로 다룹니다.

<a id="request-path"></a>

아래 그림은 자체 관리 Envoy Gateway에 대해 검증된 이 과정의 엣지 경로와, ELB for Envoy가 지금 지원하는 경로를 대비합니다. 점선은 5절에서 다루는 공백입니다.

```mermaid
flowchart LR
  subgraph today["현재: 자체 관리 Envoy Gateway (과정의 엣지 패턴)"]
    CF1["CloudFront"] --> VO1["VPC 오리진"] --> NLB1["internal NLB<br/>보안 그룹 연결"] --> EP1["Envoy 프록시 Pod<br/>직접 패치·확장"] --> BP1["백엔드 Pod"]
  end
  subgraph managed["ELB for Envoy: VPC 내부 클라이언트"]
    CL2["VPC 또는 연결된<br/>네트워크의 클라이언트"] --> PX2["internal 프록시 ENI<br/>내 서브넷, 내 SG"]
    PX2 -->|"EDS의 Pod IP"| BP2["백엔드 Pod"]
    PX2 -->|"xDS, mTLS, TCP 18000"| EG2["Envoy Gateway Pod<br/>와 provider 사이드카"]
    EG2 -->|"ELB for Envoy 및 EC2 API"| API2["ELB for Envoy API"]
  end
  CF2["CloudFront"] -.->|"문서화된 VPC 오리진 유형 아님"| PX2
```

관리형 경로는 왼쪽에서 오른쪽으로 읽습니다. 클라이언트가 프록시의 DNS 이름을 조회하고, 트래픽은 내 보안 그룹과 선택적 웹 ACL을 거쳐 내 서브넷의 데이터 플레인 ENI로 들어오며, Envoy가 내 구성을 실행해 대상으로 연결합니다([how proxies work](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)). Envoy Gateway와 함께 쓰면 프록시는 Envoy Gateway Pod IP의 TCP 18000에서 상호 TLS로 구성을 받고, TCP 18002에서 Wasm 모듈을 내려받으며, 트래픽을 **Pod IP로 직접** 보냅니다. 따라서 Amazon VPC CNI처럼 Pod IP가 VPC에서 라우팅 가능해야 합니다([컨트롤러: how it works](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)).

## 5. 네트워크 배치: 스킴, 보안 그룹, CloudFront 공백

<a id="edge-gap"></a>

**스킴.** 프록시마다 IPv4와 IPv6 설정이 있고 각각 `off`, `internal`, `internet-facing` 중 하나입니다. 둘 다 `off`일 수 없고, 두 주소 체계에 `internal`과 `internet-facing`을 섞으면 거부됩니다. 이 설정은 **바꿀 수 없습니다**. 바꾸려면 새 DNS 이름을 가진 새 프록시를 만들어야 합니다. internal 프록시의 기본 이름은 `internal-<dnsName>`이고, internal IPv4 주소는 서브넷의 기본 CIDR에서 할당됩니다([how proxies work](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html)). 즉 이 과정이 요구하는 VPC 전용 internal 스킴이 있습니다.

**보안 그룹.** 프록시의 VPC에 최소 1개가 있어야 하며, 프록시에 닿는 트래픽과 프록시가 보내는 트래픽을 통제합니다. 사용 설명서의 IPv6 예시는 internet-facing 프록시에 `::/0` 출발지를 언급하지만, 이 과정은 internet-facing 프록시를 쓰지 않으므로 인바운드 출발지는 사설 CIDR, 접두사 목록, 보안 그룹 참조뿐입니다. Envoy Gateway 컨트롤러에도 함정이 있습니다. 컨트롤러가 프런트엔드 보안 그룹을 관리할 때 **`ingressCidrs`를 비워 두면 기본값이 `0.0.0.0/0`(IPv6이면 `::/0` 추가)이며, internal 프록시에서는 VPC나 연결된 네트워크의 누구나 접근할 수 있다는 뜻입니다**([컨트롤러: security groups](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md)). `ingressCidrs`를 항상 클라이언트 대역으로 지정하거나, 보안 그룹을 직접 가져옵니다. `ingressPrefixLists`는 관리형 접두사 목록을 CIDR에 더해 출발지로 추가할 뿐, `ingressCidrs`를 비웠을 때의 `0.0.0.0/0` 기본값을 대신하지 않습니다. 컨트롤러는 프런트엔드 그룹의 인바운드 규칙을 리스너와 이 출발지에 정확히 맞춰 두며, **손으로 추가한 규칙은 다음 reconcile 때 지웁니다**. 그래서 추가 포트(예: Prometheus용 `19001`)가 필요하면 보안 그룹을 직접 가져와야 합니다.

**연결 추적.** 보안 그룹 연결 추적이 필요한 흐름에는 Envoy 설정으로 늘릴 수 없는 고정 제한 시간이 있습니다. 수립된 TCP 유휴 4,000초, UDP 단일 요청·응답 흐름 30초, UDP 스트림 60초입니다.

**클라이언트 주소.** 컨트롤러 마이그레이션 안내에 따르면 백엔드는 `X-Forwarded-For`와 `X-Envoy-External-Address`에서 클라이언트 주소가 아닌 **AWS 소유 주소**를 봅니다. 클라이언트 IP에 기대는 인가, 속도 제한, 감사 로직은 마이그레이션 전에 다시 설계해야 합니다.

**아직 제공되지 않는 주소와 연동.** 같은 안내는 **고정 IP 주소(Elastic IP 등), AWS PrivateLink 엔드포인트 서비스, AWS Global Accelerator 엔드포인트를 지원하지 않는다**고 밝히며, 이에 의존하는 NLB 사용자에게 아직 옮기지 말라고 합니다([마이그레이션 안내](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md#nlb-features-that-arent-supported-yet)).

**CloudFront 공백.** 이 과정의 유일한 공개 진입점은 VPC 오리진을 거쳐 internal 로드 밸런서로 가는 CloudFront입니다. CloudFront 페이지는 VPC 오리진으로 **Application Load Balancer, Network Load Balancer, EC2 인스턴스**를 나열하고 Gateway Load Balancer는 제외합니다([VPC 오리진](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)). ELB for Envoy는 이 목록에 없고, 이 장을 위해 읽은 ELB for Envoy 페이지 어디에도 CloudFront 언급이 없습니다. 따라서 다음과 같이 판단합니다.

- CloudFront를 앞에 두려고 ELB for Envoy 프록시를 `internet-facing`으로 노출하지 **않습니다**. 공개 진입점은 CloudFront뿐이라는 과정 규칙을 깨고, 인터넷에서 직접 닿는 오리진을 남깁니다([expert 워크북 09, 오리진 은닉](./expert/09-edge-security-waf-ddos.md)).
- 프록시 앞에 internal ALB나 NLB를 잇는 구성(예: 프록시 ENI를 가리키는 IP 대상)은 **문서화되어 있지 않습니다**. 서비스가 프록시를 확장하고 주소를 관리하므로 그런 대상은 낡을 수 있습니다. 검증되지 않은 범위로 두고 다루지 않습니다.
- 엣지 트래픽에 대해 지금 지원되는 설계는 CloudFront → VPC 오리진 → internal ALB 또는 NLB이며, 그 뒤의 Envoy 데이터 플레인은 자체 관리하거나 쓰지 않습니다. ELB for Envoy가 맞는 곳은 **VPC 내부** 트래픽입니다. 내부 API, VPC로 연결된 네트워크 사이의 east-west 진입점, 클라이언트가 사설 경로로 닿는 플랫폼 ingress가 그 예입니다.

설계 검토 때마다 VPC 오리진 페이지를 다시 확인합니다. 답은 AWS가 문서화할 때만 바뀝니다.

## 6. 확장성: 그대로 옮겨지는 것과 아닌 것

| 기능 | ELB for Envoy에서의 상태 | 출처 |
|---|---|---|
| Lua(`envoy.filters.http.lua`, Lua 클러스터 지정자, Lua 문자열 매처) | 표준 라이브러리 제한 하에 지원. `io`, `debug`, `package`, `ffi`, `jit` 불가, `load`, `require`, `collectgarbage` 등 불가, `os`는 `clock`, `date`, `difftime`, `time`만 가능, 소스 텍스트만 허용하고 바이트코드 불가 | [limits](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| WebAssembly | 필터, 액세스 로거, bootstrap 확장, 통계 싱크 모두 V8 런타임만 | [limits](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| 외부 처리(`ext_proc`) | 지원되는 사용자 정의 방식으로 명시 | [What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/), [FAQ](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| 외부 인가(`ext_authz`) | 미지원 목록에 없음. 요금 페이지가 "외부 인가"를 컴퓨팅 집약적 구성으로 들고, Envoy Gateway 컨트롤러가 `SecurityPolicy`의 `ext_authz` 서비스로 가는 노드 보안 그룹 규칙을 엽니다. 구성마다 `envoy --mode validate` 단계에서 증명합니다 | [요금](https://aws.amazon.com/elasticloadbalancing/pricing/), [컨트롤러: how it works](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md) |
| Lambda 호출(`envoy.filters.http.aws_lambda`) | 문서화됨. 프록시 역할로 서명 | [invoke Lambda](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/invoke-lambda.html) |
| 동적 모듈(`envoy.*.dynamic_modules`) | **지원 안 함** | [limits](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| file, stderr, stdout 액세스 로거와 `admin.access_log_path` | xDS로 와도 **거부**되며, 그것을 담은 갱신은 적용되지 않음 | [limits](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| 네트워크 네임스페이스 필드, Envoy CLI 플래그 | **지원 안 함** | [limits](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| 관리(admin) 인터페이스 | 노출하지 않음. 켜면 서비스가 문서화한 접근 제어, 경로, 메서드만 적용 | [limits](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| 전역 속도 제한(Envoy Gateway) | remote provider에서는 **지원 안 함**. `type: Local`을 쓰며 프록시 인스턴스마다 따로 셉니다 | [컨트롤러: compatibility](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md) |

**업스트림과 대상.** ALB식 대상 그룹이나 대상 유형을 고르는 단계가 없습니다. 업스트림은 내 구성이나 xDS로 받은 Envoy 클러스터입니다. 아키텍처 절은 대상의 예로 EKS Pod, EC2 인스턴스 "또는 대상 그룹"을 들지만, 대상 그룹을 참조하는 방법은 읽은 페이지에 설명이 없어 여기서는 다루지 않습니다. 그래서 대상 헬스 체크는 Envoy 자체 기능(클러스터의 액티브 체크, 이상치 감지, 허용되는 `hds_config` 필드를 통한 헬스 디스커버리 서비스)이며 직접 구성합니다([Envoy 헬스 체크](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/health_checking)).

**AWS WAF.** 선택 사항이며 내 리전 웹 ACL을 씁니다. 서비스는 모든 `HttpConnectionManager`의 router 필터 바로 앞에 WAF 필터를 넣으므로, WAF는 **내 HTTP 필터가 실행된 뒤에** 요청을 검사합니다. 헤더와 본문 처음 64 KB까지 보내며(그중 AWS WAF가 실제로 검사하는 양은 여전히 보호 팩의 본문 검사 한도로 정해지며, 기본 16 KB이고 64 KB까지 늘릴 수 있습니다. [AWS WAF 개발자 안내서](https://docs.aws.amazon.com/waf/latest/developerguide/web-acl-setting-body-inspection-limit.html) 참고), 순수 `tcp_proxy` 같은 다른 네트워크 필터를 거치는 트래픽은 검사하지 않고, HTTP/3은 JA3/JA4 지문을 쓸 수 없으며, **기본값으로 AWS WAF에 닿지 못하면 요청을 차단합니다**(`waf.fail_open.enabled`가 `false`)([AWS WAF](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html)). 사용자 정의 `ext_authz`에는 필터 순서가 중요합니다. 내 인가 필터가 WAF보다 먼저 요청을 봅니다.

## 7. 결정 매트릭스

<a id="decision-matrix"></a>

ALB, NLB, GWLB, VPC Lattice, Istio 칸은 정성적으로 두고 이를 다루는 과정 페이지를 가리킵니다. ELB for Envoy 열의 출처는 3~6절과 11절에 있습니다.

| 선택지 | 계층 | 확장성 | 컨트롤 플레인 | 데이터 플레인 패치 주체 | 비용 모델 | Kubernetes 연동 | CloudFront VPC 오리진 뒤 배치 |
|---|---|---|---|---|---|---|---|
| **ALB** | L7 HTTP/HTTPS | 리스너 규칙과 액션, 내장 인증. 사용자 정의 필터 없음 | AWS(ELB API) | AWS | 시간당 + LCU([요금](https://aws.amazon.com/elasticloadbalancing/pricing/)) | [AWS Load Balancer Controller](./03-aws-lb-controller.md)를 통한 Ingress와 Gateway API | 가능 |
| **NLB** | L4 TCP/UDP/TLS | L7 기능 없음 | AWS | AWS | 시간당 + NLCU(Network Load Balancer Capacity Unit) | 컨트롤러를 통한 `LoadBalancer` 타입 `Service`([internal NLB](./03-aws-lb-controller.md)) | 가능(보안 그룹 연결 필요) |
| **GWLB** | 서드파티 가상 어플라이언스로 트래픽을 보냄([FAQ](https://aws.amazon.com/elasticloadbalancing/faqs/)) | 어플라이언스가 하는 일 | AWS와 어플라이언스 공급사 | AWS(LB), 나 또는 공급사(어플라이언스) | 시간당 + GLCU(Gateway Load Balancer Capacity Unit), 엔드포인트는 별도 과금 | ingress 컨트롤러 대상 아님 | 불가(제외됨) |
| **ELB for Envoy** | 내 Envoy 리스너가 정하는 L4와 L7 | Lua(제한), Wasm(V8), `ext_proc`, `ext_authz`(빌드별 검증). 동적 모듈, file 로거, CLI 플래그 없음 | **내 것**: 정적 bootstrap 또는 내 xDS 서버 | AWS: OS와 선택한 마이너 버전 안의 Envoy 패치 릴리스 | 시간당 + 처리 바이트, 흐름, 컴퓨팅, 메모리 기준 LCU | Envoy Gateway remote infrastructure provider(`v1alpha1`) | **문서화되지 않음**(5절) |
| **자체 관리 Envoy Gateway** | L4와 L7 | 전역 속도 제한과 file 액세스 로그를 포함한 Envoy Gateway 전체 기능 | 클러스터 안의 Envoy Gateway | **나**(Envoy Gateway와 Envoy 릴리스, 노드 OS) | 노드 컴퓨팅 + 앞단 NLB 또는 ALB | 네이티브 Gateway API([Gateway API](./04-gateway-api.md)) | 가능(앞단 NLB를 통해) |
| **Istio ingress gateway** | L4와 L7 | `EnvoyFilter`, `WasmPlugin`, Istio 정책([EnvoyFilter](../service-mesh/istio/advanced/03-envoy-filter.md)) | istiod | **나**, Istio 릴리스를 통해([Istio 개요](../service-mesh/istio/README.md)) | 노드 컴퓨팅 + 앞단 로드 밸런서 | Istio API와 Gateway API | 가능(앞단 NLB 또는 ALB를 통해) |
| **VPC Lattice** | 서비스 간 애플리케이션 네트워킹. HTTP/HTTPS/gRPC 서비스와 별도의 TCP 리소스 접근 | 라우팅 규칙과 IAM 인증 정책. 사용자 정의 필터 없음 | AWS | AWS | 요청, 데이터, 리소스 요금([VPC Lattice](./02-vpc-lattice.md) 참고) | AWS Gateway API Controller | VPC 오리진 목록에 없음. 인터넷 진입점이 아님 |

읽는 법: 사용자 정의 Envoy 코드가 **필요 없다면** 사용 설명서 스스로 말하듯 ALB나 NLB가 기본입니다. Envoy 확장**과** 공개 엣지가 모두 필요하다면 이 과정의 현재 패턴은 CloudFront → VPC 오리진 → internal NLB → 자체 관리 Envoy 데이터 플레인이며, 패치는 계속 직접 합니다. ELB for Envoy가 가장 잘 맞는 곳은 패치와 확장 부담이 주된 비용이고 모든 확장이 검증을 통과하는 **사설** Envoy 진입점입니다.

## 8. EKS 경로: Envoy Gateway 데이터 플레인 옮기기

<a id="eks-migration"></a>

**남는 것과 바뀌는 것.** 오픈소스 컨트롤러 `elb-envoy-remote-infra-provider`가 Envoy Gateway의 remote infrastructure provider API를 구현합니다. Envoy Gateway Pod 안의 사이드카로 실행되며 Unix 도메인 소켓으로 Envoy Gateway와 통신합니다. `ELBProxyConfiguration`이 붙은 Gateway마다 프록시 하나를 만들고(merged-gateways 모드에서는 GatewayClass마다 하나), 프록시가 Envoy Gateway의 xDS 서버로 다시 연결하도록 bootstrap을 생성하며, 서브넷과 보안 그룹을 관리하고, 프록시의 DNS 이름을 Gateway 주소로 게시합니다. Envoy Gateway는 Gateway API 자원을 계속 변환해 xDS로 라우트를 밀어 넣습니다([Kubernetes 개요](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html)). **이 연동은 초기 개발 단계이며 API 버전은 `v1alpha1`입니다.**

"Gateway API 자원을 다시 쓰지 않고"라는 표현은 마이그레이션 안내의 세부와 함께 읽어야 합니다.

| 발표문이 암시하는 것 | 컨트롤러 마이그레이션 안내의 내용 |
|---|---|
| provider를 "Envoy Gateway와 함께" 설치 | `infrastructure.type: Remote`는 **Envoy Gateway 설치 전체**에 적용됩니다. 그 설치가 관리하는 모든 Gateway가 provider를 거치며, `ELBProxyConfiguration`이 없는 Gateway는 **데이터 플레인을 전혀 받지 못합니다** |
| 다시 쓰지 않음 | HTTPRoute와 정책은 그대로지만, **Gateway마다 사본**(새 이름, 새 GatewayClass)을 만들고 옮기는 동안 각 라우트에 **두 번째 `parentRef`를** 추가합니다 |
| 프록시 이동 | 프록시는 **새 DNS 이름**을 갖습니다. 제자리 전환이 아니라 DNS 가중치로 전환하고 되돌립니다 |
| (언급 없음) | **기존 설치를 제자리에서 전환하지 마십시오**. 기존 Envoy Service는 클러스터 내부 포트(예: 리스너 80에 대해 `10080`)로 계속 보내지만 remote Envoy는 리스너 자체 포트에서 수신하므로, 기존 Gateway는 `Programmed`로 보이면서 트래픽 처리를 멈춥니다 |

FAQ에는 Envoy Gateway 사용자가 "ELB for Envoy Extension Server를 설치하면 마이그레이션이 필요 없다"는 문장이 있지만, 사용 설명서의 컨트롤러 이름이나 나란히 옮기는 절차와 맞지 않습니다. 계획은 사용 설명서와 컨트롤러 문서를 기준으로 세웁니다.

**버전 고정.** 컨트롤러 v1.0.0은 Envoy Gateway **v1.10**, Envoy **1.40**, Gateway API **v1.6.1**, Kubernetes **v1.34~v1.37**로 테스트되었습니다. 모든 프록시를 컨트롤러가 빌드된 Envoy Gateway 릴리스의 Envoy 버전으로 만들고, 기존 프록시의 버전은 바꾸지 않습니다. Envoy Gateway와 컨트롤러는 함께 업그레이드합니다([컨트롤러: compatibility](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md)). 과정의 [Gateway API 장](./04-gateway-api.md)은 자체 예시에 Envoy Gateway 1.9.2를 고정하므로, 마이그레이션에는 먼저 컨트롤러 행에 맞춘 Envoy Gateway 업그레이드가 포함됩니다.

**그 밖의 전제 조건**(같은 페이지 기준): 프록시의 VPC에 있는 EKS 노드, VPC에서 라우팅 가능한 Pod IP(VXLAN 같은 오버레이는 해당 없음), remote 설치에서 Envoy Gateway **자체 리더 선출 비활성화**(리더는 사이드카들이 선출), IRSA 또는 EKS Pod Identity를 통한 컨트롤러 IAM 권한, standard 채널 Gateway API CRD 전체 설치, internal 프록시라면 `kubernetes.io/role/internal-elb` 태그가 붙은 서브넷, 그리고 file 싱크가 아닌 액세스 로그. Envoy Gateway의 기본 액세스 로그는 file 싱크인 `/dev/stdout`에 쓰며, 컨트롤러는 이를 거부합니다(Gateway에 `FailedDeployModel` 이벤트, 프록시는 만들어지지 않음). 따라서 새 GatewayClass의 `EnvoyProxy`는 OpenTelemetry 또는 ALS 싱크를 쓰거나, 시작하기 안내처럼 `telemetry.accessLog.disable: true`를 설정해야 합니다([컨트롤러: compatibility](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md), [observability: file sinks](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/observability.md#file-sinks), [시작하기 3단계](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-get-started.html)).

**remote 설치의 Envoy Gateway 구성**(Helm 값의 `config.envoyGateway` 부분으로, 마이그레이션 안내 1단계에서 가져왔으며, 필드 이름은 Envoy Gateway v1.10.0 API 타입으로 확인했습니다. `infrastructure.type`은 `Host` 또는 `Remote`를 받고 `remote.service`는 확장 서비스입니다):

```yaml
# 나란히 운영하는 두 번째 remote 설치의 Envoy Gateway 구성
gateway:
  controllerName: gateway.envoyproxy.io/elb-gatewayclass-controller   # 기존 설치와 달라야 함
provider:
  type: Custom
  custom:
    resource:
      type: Kubernetes
      kubernetes:
        leaderElection:
          disable: true          # 필수: 쓰기 주체는 provider 사이드카가 선출
    infrastructure:
      type: Remote
      remote:
        service:
          unix:
            path: /var/run/elb-envoy-remote-infra-provider/server.sock
```

이 두 번째 Envoy Gateway는 **새 네임스페이스**(안내에서는 `envoy-gateway-elb`)에 설치하고, CRD는 기존 설치가 이미 갖고 있으므로 `--skip-crds`를 붙입니다. 컨트롤러 IAM 정책은 그 네임스페이스의 `envoy-gateway` 서비스 계정에 부여합니다. 그다음 새 GatewayClass(안내에서는 `elb-proxy-aws`)를 `spec.controllerName: gateway.envoyproxy.io/elb-gatewayclass-controller`로 만듭니다. 기존 설치는 자기 컨트롤러 이름(Envoy Gateway 기본값은 `gateway.envoyproxy.io/gatewayclass-controller`)을 유지하므로, 각 설치는 자기 GatewayClass만 관리합니다([마이그레이션 안내 1·2단계](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md#step-1-install-a-second-envoy-gateway)).

**과정 규칙을 지키는 internal `ELBProxyConfiguration`.** 공식 예시는 노트북에서 접근하려고 `internet-facing`을 씁니다. 아래 예시는 internal이며, 컨트롤러의 기본 개방 ingress 대신 사설 대역, 여기서는 [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html) 대역의 VPC CIDR을 지정합니다. 모든 필드는 CRD 참조에 있습니다([컨트롤러: spec](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md)).

```yaml
apiVersion: gateway.elbproxy.aws/v1alpha1
kind: ELBProxyConfiguration
metadata:
  name: orders-gateway-elb
  namespace: orders                  # 대상 Gateway와 같은 네임스페이스
spec:
  targetRefs:
    - group: gateway.networking.k8s.io
      kind: Gateway
      name: orders-gateway-elb       # 새로 만든 Gateway 사본
  roleArn: arn:aws:iam::111122223333:role/orders-proxy-role   # 어떤 변경이든 새 주소로 교체되는 것으로 다룸(출처가 엇갈림, 10절)
  networkConfiguration:
    ipConfiguration:                 # 변경 불가: 바꾸면 프록시와 DNS 이름이 교체됨
      ipAddressingConfiguration:
        ipv4Addressability: internal
        ipv6Addressability: "off"    # YAML이 false로 읽지 않도록 "off"에 따옴표
  ingressCidrs:
    - 10.0.0.0/16                    # VPC CIDR이 허용 가능한 가장 넓은 출발지. 클라이언트 서브넷을 우선. 비워 두지 않음: 기본값은 0.0.0.0/0
  attributes:
    # 생성 시에만 설정: 바꾸려면 먼저 프록시 ARN에 aws wafv2 associate-web-acl을 실행한 뒤 이 값을 갱신
    - key: waf.web_acl_arn           # 선택, 같은 리전의 리전 웹 ACL
      value: arn:aws:wafv2:us-east-1:111122223333:regional/webacl/orders-acl/EXAMPLE
```

`networkConfiguration.vpcConfiguration.subnets`에 2개 이상을 나열하지 않으면 서브넷은 `kubernetes.io/role/internal-elb` 태그로 찾습니다. `securityGroups`를 직접 나열하면 컨트롤러는 `ingressCidrs`를 무시하고 노드 규칙도 추가하지 않습니다. 이때 프록시가 Envoy Gateway의 TCP 18000(Wasm이면 18002), 백엔드 Pod, 미러 대상, `ext_authz`와 `ext_proc` 서비스에 닿도록 직접 허용해야 합니다. 컨트롤러가 관리하는 그룹을 쓰더라도 노드 규칙은 노드 보안 그룹에만 적용됩니다. Pod에 자체 보안 그룹이 있다면(Pod용 보안 그룹, 또는 VPC CNI 사용자 지정 네트워킹) Envoy Gateway Pod의 그룹에 TCP 18000(Wasm이면 18002)을, 백엔드 Pod의 그룹에 백엔드 포트를, 백엔드 보안 그룹을 출발지로 직접 추가해야 합니다. 이 규칙이 없으면 프록시가 구성을 받지 못하거나 백엔드 요청이 실패하며, **클러스터 어디에도 오류가 보고되지 않습니다**([컨트롤러: security groups](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md#node-security-group-rules)).

**나중에 웹 ACL 바꾸기.** 서비스는 속성 갱신으로 `waf.web_acl_arn`을 바꾸지 않습니다. 다른 웹 ACL로 옮기려면 내 자격 증명으로 `aws wafv2 associate-web-acl --web-acl-arn <new-arn> --resource-arn <proxy-arn>`(제거는 `disassociate-web-acl`)을 실행한 뒤, spec이 프록시와 일치하도록 속성을 새 ARN으로 바꾸거나 항목을 지웁니다([컨트롤러: AWS integrations](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md#change-or-remove-the-web-acl)). 반면 `waf.fail_open.enabled`는 언제든 바꿀 수 있습니다.

**옮기는 동안의 라우트.** 각 HTTPRoute는 규칙을 그대로 두고 새 Gateway를 두 번째 부모로 추가합니다. 마이그레이션 안내의 예시와 같습니다.

```yaml
spec:
  parentRefs:
    - name: orders-gateway           # 기존 클러스터 내부 Envoy Gateway
    - name: orders-gateway-elb       # remote 설치의 새 Gateway
```

**AWS Load Balancer Controller와의 관계.** remote provider는 [AWS Load Balancer Controller](./03-aws-lb-controller.md)를 거치지 않고 ELB for Envoy와 EC2 API로 프록시를 직접 만듭니다. 또한 "프록시 주소를 담는 Kubernetes Service"를 만들고 그 Service의 load balancer status에 프록시 DNS 이름을 써 넣으며, Envoy Gateway는 이를 통해 Gateway 주소를 알게 됩니다([컨트롤러: how it works](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md)). 읽은 페이지에는 이 Service의 타입이나 AWS Load Balancer Controller가 그것을 어떻게 다루는지가 나와 있지 않습니다. 두 컨트롤러가 함께 도는 비운영 클러스터에서 충돌 여부를 확인합니다(검증되지 않음). AWS Load Balancer Controller는 기존 경로에서 의미가 있습니다. 보통 Service 애너테이션으로 만든, 클러스터 내부 Envoy 앞의 NLB가 `ELBProxyConfiguration` 필드로 옮길 대상이며(스킴은 `ipAddressingConfiguration`, 서브넷은 `vpcConfiguration.subnets`, `loadBalancerSourceRanges`는 `ingressCidrs`), 전환 후에 제거합니다.

## 9. 관측: 신호별로 증명하는 것

| 신호 | 위치 | 증명하는 것 | 증명하지 못하는 것 |
|---|---|---|---|
| CloudWatch 지표, 네임스페이스 `AWS/ProxyELB`, 차원 `LoadBalancer` = 프록시 ARN([view proxy metrics](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-view-metrics.html)) | 내 계정 | 요청량, 다운스트림·업스트림 HTTP 클래스, 업스트림 연결·TLS 오류, `UpstreamResponseTime` | 유휴 구간의 상태. 지표는 요청이 흐를 때만 보고됩니다 |
| `HTTPCode_Downstream_*`와 `HTTPCode_Upstream_*` 비교 | CloudWatch | 상태 코드가 프록시와 대상 중 어디서 왔는지 대략 | 정확한 귀속. 클래스 합이 `RequestCount`와 맞지 않고 1XX 수치는 없습니다 |
| Envoy 프로세스(애플리케이션) 로그, 로그 그룹 `/aws/elb-proxy/<proxy-name>`, ENI당 스트림 하나 | CloudWatch Logs, 프록시 역할로 게시 | 프록시 인터페이스별 시작, 구성, 연결 오류 | 요청별 액세스 로그 |
| 액세스 로그 | OpenTelemetry, HTTP/TCP gRPC(ALS), Fluentd 로거를 통한 내 수집기 | 요청별 기록 | 프록시가 수집기에 닿지 못할 때의 아무것도. 보안 그룹 규칙 누락은 조용히 실패합니다 |
| Envoy 통계 | 내가 구성한 `stats_sinks`(예: OpenTelemetry) 또는 직접 만든 보안 그룹으로 포트 19001을 Prometheus가 수집(컨트롤러 문서) | Envoy 자체 카운터 | 경로를 만들지 않으면 아무것도 |

[Proxy metrics](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html)에서 나오는 마이그레이션 함정 두 가지가 있습니다. `HTTPCode_ELB_4XX_Count`와 `HTTPCode_ELB_5XX_Count`가 없고, `UpstreamResponseTime`은 **밀리초** 단위이지만 ALB의 `TargetResponseTime`은 초 단위입니다. ALB에서 같은 임곗값으로 복사한 경보는 1,000배 어긋납니다. 애플리케이션 로그의 기본 수준은 `warn`이며, CLI 플래그가 아니라 `envoy.log_level`이나 `envoy.component_log_level` 프록시 속성으로 올립니다([proxy logs](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html)). VPC에는 CloudWatch Logs로 가는 경로가 필요합니다(이 과정의 사설 서브넷 설계에서는 VPC 엔드포인트).

## 10. 장애 유형과 운영

<a id="failure-modes"></a>

| 사건 | 문서화된 동작 | 내 증거 | 출처 |
|---|---|---|---|
| 구성 파일을 갱신 | Envoy hot restart. 새 프로세스가 리스너를 넘겨받고 이전 프로세스는 **고정 60초** 동안 드레인합니다. HTTP/1.1에는 `Connection: close`, HTTP/2에는 `GOAWAY`를 보냅니다. TCP와 WebSocket 연결은 능동적으로 닫지 **않으며** 클라이언트의 연결 재생성에 의존합니다 | 변경 기록, `HTTPCode_Downstream_5XX_Count`, 클라이언트 재연결 오류 | [how the proxy runs Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| 60초 안에 두 번 갱신 | 가장 오래된 Envoy 프로세스를 즉시 종료하므로 남은 연결이 강제로 끊길 수 있습니다. 드레인 기간 이상 간격을 둡니다 | 갱신 시각 | [limits](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html) |
| 아카이브만 갱신 | 재시작 없이 파일만 교체되며 `watched_directory` 데이터 소스가 이를 읽습니다(인증서 교체, 파일 기반 xDS) | 재시작 없음, 새 파일 제공 | [how the proxy runs Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) |
| 구성이 `envoy --mode validate`에서 실패 | 적용되지 않고 이전 구성이 계속 처리합니다. 상태가 `InvalidCustomerConfigurationContents` 사유와 함께 `action-required`가 될 수 있습니다 | `aws elb-proxy get-proxy`의 `status.reasons`, 애플리케이션 로그 | [how proxies work](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| AWS가 Envoy나 OS를 패치 | AZ별 롤링 업데이트와 트래픽 저하 시 자동 롤백(FAQ). **패치 중 노드별 드레인 시간은 문서화되지 않았습니다**. 60초 값이 적용된다고 가정하지 않습니다 | AWS Health 알림, 사건 전후의 오류율 그래프 | [FAQ](https://aws.amazon.com/elasticloadbalancing/faqs/) |
| xDS 컨트롤 플레인에 닿지 못함 | 표준 Envoy 동작: "연결이 다시 수립될 때까지 Envoy가 마지막으로 받은 구성이 유지된다" | Envoy Gateway 가용성, 애플리케이션 로그의 xDS 연결 오류 | [Envoy xDS 프로토콜](https://www.envoyproxy.io/docs/envoy/latest/api-docs/xds_protocol) |
| 컨트롤 플레인이 멈춘 동안 프록시가 확장·재시작 | **AWS가 문서화하지 않은 추론**: 새 Envoy 프로세스는 bootstrap만으로 시작하므로 xDS에 닿기 전에는 라우트가 없습니다. 컨트롤 플레인을 2개 이상의 레플리카로 운영하고 그 가용성을 데이터 플레인 가용성의 일부로 다룹니다 | 의존하기 전에 비운영 환경에서 시험 | Envoy bootstrap·xDS 모델에서의 추론 |
| AWS WAF에 닿지 못함 | 기본값으로 요청을 차단합니다. `waf.fail_open.enabled: true`면 검사 없이 통과시킵니다 | WAF 장애와 같은 시점의 다운스트림 오류 급증(fail-closed 차단의 상태 코드는 문서화되지 않음. 규칙이 차단한 요청은 `403 Forbidden`) | [AWS WAF](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html), [컨트롤러: AWS integrations](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md) |
| 서브넷 주소 고갈, SG 삭제, KMS 키 비활성화 | `InsufficientFreeAddressesInSubnet`, `InvalidSecurityGroupID.NotFound`, `CustomerKmsKeyInaccessible` 같은 사유와 함께 `action-required` 상태. 원인을 고치면 해제됩니다 | `status.reasons` | [how proxies work](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) |
| `BackendTrafficPolicy`에 전역 속도 제한이 남음 | Envoy Gateway는 여전히 클러스터 내부 속도 제한 서비스를 가리키는데, 그 이름은 프록시에서 해석되지 않습니다. `failClosed: false`(기본값)면 요청은 통과하고 **제한이 조용히 적용되지 않습니다**. `true`면 해당 라우트의 모든 요청이 **HTTP 500**을 받고 다른 라우트는 정상입니다. 컨트롤러는 어느 쪽도 보고하지 않습니다 | `false`면 없음(제한을 직접 시험), `true`면 해당 라우트에서만 500 응답 | [컨트롤러: troubleshooting](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/troubleshooting/index.md#global-rate-limiting-doesnt-work), [compatibility](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md) |
| CRD에서 `name`, `roleArn`, IP 구성을 변경 | 컨트롤러 v1.0.0 문서와 CRD 참조는 프록시를 지우고 다시 만들며 Gateway가 **새 주소**를 받는다고 합니다. `roleArn`은 출처가 엇갈립니다. 사용 설명서의 Kubernetes 개요는 생성 후 프록시 역할 변경을 CRD가 거부한다고 합니다. 어떤 변경이든 새 주소로 교체되는 것으로 보고 전환 작업처럼 계획합니다 | Gateway status 주소 변경, 또는 거부된 `kubectl apply` | [컨트롤러: how it works](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md), [API reference](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md), [Kubernetes 개요](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html) |
| spec에서만 `waf.web_acl_arn`을 변경 | 컨트롤러가 `attribute "waf.web_acl_arn" is read-only` 오류로 멈추고, spec이 프록시의 웹 ACL과 다시 일치할 때까지 **프록시의 다른 변경(네트워크, Envoy 구성)도 적용하지 않습니다**. 초당 약 두 번 재시도하며 재시도마다 ELB for Envoy API를 호출합니다 | Gateway의 `FailedDeployModel` Warning 이벤트 | [컨트롤러: AWS integrations](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md#change-or-remove-the-web-acl) |

**헬스 체크**는 서로 다른 두 가지입니다. 서비스는 내가 구성할 수 없는 주입된 관리 확장으로 자기 노드를 헬스 체크합니다. 대상 헬스는 내 Envoy 구성(또는 Envoy Gateway 정책)이 정하는 대로이며, 액티브 체크를 구성하지 않으면 Envoy는 xDS 갱신과(켜져 있다면) 이상치 감지로만 실패한 엔드포인트를 알게 됩니다.

## 11. 리전, 요금, 할당량

<a id="regions-pricing-quotas"></a>

**GA 리전(14개):** 미국 동부(버지니아 북부), 미국 동부(오하이오), 미국 서부(오레곤), 유럽(아일랜드), 유럽(프랑크푸르트), 유럽(스톡홀름), 유럽(스페인), 아시아 태평양(시드니), 아시아 태평양(홍콩), 아시아 태평양(도쿄), 아시아 태평양(싱가포르), 아시아 태평양(뭄바이), 아시아 태평양(말레이시아), 아시아 태평양(태국)([What's New](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/)). **아시아 태평양(서울), `ap-northeast-2`는 목록에 없습니다.** 2026년 12월 15일 AWS 리전 가용성 데이터에서도 `AWS::ElasticLoadBalancingProxy::Proxy` CloudFormation 리소스가 `ap-northeast-2`에서 제공되지 않는 것으로 나왔습니다. 서울 리전의 EKS 클러스터는 지금 같은 리전에서 쓸 수 없습니다.

**요금 모델**([ELB 요금](https://aws.amazon.com/elasticloadbalancing/pricing/)): 프록시당 시간 요금(일부 시간도 1시간으로 계산하며 `active`부터 삭제를 요청할 때까지)과, **1분마다** 측정해 네 차원 중 가장 높은 하나로 과금하는 LCU입니다.

| 차원 | 1 LCU |
|---|---|
| 처리 바이트 | 시간당 1 GB |
| 흐름 | 분당 3,000개(수립된 TCP 연결, 또는 최근 60초 안에 쓰인 서로 다른 세션) |
| 컴퓨팅 | 표준 vCPU로 정규화한 0.05 vCPU |
| 메모리 | 0.1 GiB |

요금 페이지는 사용자 정의 필터, 외부 인가, Wasm이 요청당 vCPU를 더 쓰므로 컴퓨팅이 가장 높은 차원이 될 수 있다고 적습니다. 예시는 미국 동부(오하이오) 기준 **시간당 $0.0275**와 **LCU당 $0.01**을 씁니다. 다른 리전은 페이지에서 확인합니다.

### 풀이 예시: ext_authz 필터가 청구서에 미치는 영향

미국 동부(오하이오)의 프록시 하나가 시간당 1.5 GB를 처리하고 분당 흐름 2,400개, 인가 추가 전 0.08 vCPU와 0.09 GiB를 쓰며, 요청마다 `ext_authz` 호출을 추가한 뒤에는 0.16 vCPU를 쓴다고 가정합니다(측정값이 아닌 풀이용 시나리오).

| | 바이트 | 흐름 | 컴퓨팅 | 메모리 | 과금 LCU | 시간당 합계 |
|---|---|---|---|---|---|---|
| 추가 전 | 1.5 | 0.8 | 1.6 | 0.9 | 1.6(컴퓨팅) | $0.0275 + 1.6 × $0.01 = $0.0435 |
| 추가 후 | 1.5 | 0.8 | 3.2 | 0.9 | 3.2(컴퓨팅) | $0.0275 + 3.2 × $0.01 = $0.0595 |

30일(720시간)로 보면 이 프록시는 약 $31.32에서 $42.84가 됩니다. 핵심은 금액이 아니라 차원입니다. 확장이 지배하기 시작하면 트래픽 양이 아니라 요청당 CPU가 비용을 정하며, `ext_authz` 서비스 자체의 컴퓨팅은 별도로 과금됩니다.

**할당량**([quotas](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html)):

| 할당량 | 기본값 | 조정 가능 |
|---|---|---|
| 계정·리전당 프록시 | 25 | 예 |
| 프록시당 가용 영역 | 최소 2 | 아니요 |
| 구성 파일 크기 | 128 KB | 아니요 |
| 구성 아카이브 크기 | 압축 10 MB, 해제 50 MB | 아니요 |
| 구성 아카이브 항목 수 | 50 | 아니요 |
| 프록시당 ACM 인증서 | 25 | 예 |
| ACM 인증서당 프록시 | 100 | 아니요 |
| AWS WAF 웹 ACL당 프록시 | 100 | 예 |

Envoy Gateway provider에서는 병합되지 않은 Gateway마다 프록시가 하나이므로, 여러 팀이 쓰는 클러스터에서 리전당 25개는 계획 단계의 숫자입니다. merged-gateways 모드는 그 대신 GatewayClass마다 공유 프록시 하나를 씁니다.

## 12. 과제: 마이그레이션 결정 기록

<a id="desk-exercise"></a>

**시나리오.** `us-east-1`의 EKS 팀이 주문 API의 ingress로 자체 관리 Envoy Gateway를 운영합니다. 사용자 정의 gRPC `ext_authz` 서비스가 파트너 토큰을 검증하고, 호출자의 출발지 IP가 파트너 허용 목록에 있는지도 확인합니다. 노출은 CloudFront 뒤의 internal 전용입니다. CloudFront → VPC 오리진 → internal NLB(AWS Load Balancer Controller가 생성) → Envoy Pod. 액세스 로그는 stdout으로 나가 노드 에이전트가 수집합니다. `BackendTrafficPolicy` 하나가 전역 속도 제한을 씁니다. 플랫폼 팀은 Envoy 패치를 그만두고 싶어 하며, ELB for Envoy에 대한 go/no-go 결정을 요청합니다.

다음 항목으로 **결정 기록**을 작성합니다.

1. **배경**: 현재 경로와 팀이 그만두고 싶은 일.
2. **go/no-go 기준**: 기준마다 예/아니요 질문과 답을 주는 페이지.
3. **검증 증거**: 운영 트래픽을 옮기기 전에 어디서 무엇을 수집할지.
4. **롤백 조건**: 측정 가능한 조건과 조치.
5. **결정과 재확인 날짜**.

### 풀이 예시(허용되는 기록의 한 예)

| # | 기준 | 확인 결과 | 막는가? |
|---|---|---|---|
| 1 | internal을 유지하면서 VPC 오리진을 통해 CloudFront 뒤에 둘 수 있는가? | 문서화되지 않음. VPC 오리진은 ALB, NLB, EC2만 나열(5절) | 엣지 경로에 대해 **예** |
| 2 | 리전이 제공되는가? | `us-east-1`은 GA 14개 리전에 포함 | 아니요 |
| 3 | 모든 확장이 두 검증 단계를 통과하는가? | `ext_authz`는 미지원 목록에 없지만 빌드에 빠졌을 수 있음. 비운영 프록시에서 `envoy --mode validate`로 증명해야 함 | 증명 전까지 미결 |
| 4 | 인가 로직이 클라이언트 IP에 의존하는가? | 예(파트너 허용 목록). 백엔드는 `X-Forwarded-For`에서 AWS 소유 주소를 봄 | 허용 목록을 토큰 클레임이나 엣지로 옮기기 전까지 **예** |
| 5 | file이나 stdout 액세스 로그를 쓰는가? | 예. 수집기까지 보안 그룹 경로를 갖춘 OpenTelemetry 또는 ALS 싱크로 옮겨야 함 | 변경 후 아니요 |
| 6 | 전역 속도 제한을 쓰는가? | 예. `type: Local`로 옮기고 인스턴스별 계산을 받아들여야 함 | 변경 후 아니요 |
| 7 | Pod IP가 VPC에서 라우팅 가능하고 새 설치의 EG 리더 선출이 꺼져 있는가? | VPC CNI 사용. 두 번째 설치에서 리더 선출을 끌 예정 | 아니요 |
| 8 | Envoy Gateway 버전이 컨트롤러 행에 맞는가? | 과정 예시는 1.9.2, 컨트롤러 v1.0.0은 v1.10 필요 | 업그레이드 후 아니요 |
| 9 | NLB에서 고정 IP, PrivateLink, Global Accelerator를 쓰는가? | 아니요 | 아니요 |

**결정:** **엣지 경로는 no-go**(기준 1과 4). 아래 증거를 모으기 위해, 내부 호출자가 쓰는 별도의 VPC 내부 Gateway에 대해서는 조건부 **파일럿 go**. CloudFront VPC 오리진 페이지와 ELB for Envoy 사용 설명서를 분기마다, 또는 AWS가 VPC 오리진 지원을 발표하면 다시 확인합니다.

**파일럿의 검증 증거**(가정하지 말고 수집):

- `ext_authz` 필터를 포함해 Envoy Gateway가 생성한 바로 그 bootstrap에 대한 `CreateProxy` 또는 `UpdateProxyConfiguration` 결과와, `InvalidCustomerConfigurationContents` 사유 없이 `active`인 프록시 상태.
- 모든 프록시 ENI에서 Envoy Gateway TCP 18000으로 가는 xDS 스트림이 수립되었음을 보여 주는 애플리케이션 로그.
- 7일간의 `HTTPCode_Downstream_*`·`HTTPCode_Upstream_*` 기준선과 밀리초 단위 `UpstreamResponseTime`. 비교 대상은 기존 경로의 Envoy 통계입니다. HTTP 연결 관리자의 `downstream_rq_5xx`·`downstream_rq_total`과 클러스터의 `upstream_rq_time`(역시 밀리초)을 쓰고, 양쪽에 같은 통계(예: 평균)를 적용합니다. internal NLB는 흐름, 바이트, 연결, 대상 상태 지표만 보고하고 HTTP 상태 클래스나 응답 시간은 보고하지 않으므로 HTTP 기준선이 되지 못합니다. 단위 변환도 필요 없습니다(초 단위 `TargetResponseTime`을 쓰는 ALB가 기존 경로일 때만 해당).
- 허용·거부 토큰으로 고정한 시험 세트에 대해 `ext_authz` 서비스 자체 로그의 인가 결정이 기대와 일치함.
- 보안 그룹 검토: 프런트엔드 출발지가 내부 클라이언트 CIDR뿐(`0.0.0.0/0` 없음), internet-facing 주소 지정 없음, 공인 IP 없음.
- 계획된 구성 갱신 하나를 처음부터 끝까지 관찰(60초 드레인)하고, 오래 유지되는 gRPC 스트림의 재연결 동작을 확인.

**롤백 조건:** DNS 가중치를 올리는 어느 단계에서든 프록시의 5XX 비율(`HTTPCode_Downstream_5XX_Count` / `RequestCount`)이 Envoy 통계로 구한 기존 경로의 5XX 비율(`downstream_rq_5xx` / `downstream_rq_total`)보다 합의한 여유(예: 0.5%p) 이상 높은 상태가 10분 계속되거나, 인가 결정 하나라도 기대한 시험 세트와 다르면 새 레코드의 가중치를 0으로 돌리고 기존 Gateway는 건드리지 않습니다. 첫 가중치 변경 전에 명령과 담당자를 기록에 적어 둡니다.

## 13. 산출물과 완료 기준

| 산출물 | 완료 기준 |
|---|---|
| 책임 지도 | 요청 경로의 모든 상자를 AWS, 플랫폼, 애플리케이션 중 하나에 배정하고 근거 페이지를 표시. Envoy CVE 패치는 What's New와 FAQ에, OS 패치는 사용 설명서에 귀속 |
| 구성 감사 | 기존 bootstrap이나 Envoy Gateway 설정의 항목마다 3절과 6절 기준으로 유지, 변경, 제거를 표시 |
| 네트워크 검토 | internal 주소 지정, 명시한 `ingressCidrs` 또는 사설 출발지만 있는 자체 보안 그룹, 공인 IP 없음, CloudFront VPC 오리진 공백 명시 |
| 결정 기록 | 출처가 달린 go/no-go 표, 증거 목록, 담당자가 있는 롤백 조건, 결정과 재확인 날짜 |
| 비용 메모 | 요금 페이지의 차원을 써서 LCU를 지배할 것으로 예상되는 차원과 그 이유 |

AWS가 패치하는 것과 내가 여전히 책임지는 것, 구성이 프록시에 닿는 방식과 구성이 잘못되었거나 컨트롤 플레인이 사라졌을 때 일어나는 일, Envoy Gateway 이동이 나란히 진행되는 이유, 과정의 CloudFront 엣지가 지금 이 제품을 앞에 둘 수 없는 이유, 제공 리전을 출처와 함께 설명할 수 있으면 끝입니다. 그다음 [퀴즈](../quizzes/networking/08-elb-for-envoy-quiz.md)를 풉니다.

<a id="measured-tokyo"></a>

## 부록: 도쿄 리전 공개 실측 — Istio 인입 게이트웨이 대체 범위

> **re:Invent 2026 시리즈 · 26편**\
> **출처**: [ELB for Envoy와 Istio Ingress Gateway](https://blog.atomai.click/elb-envoy-istio-gateway/)(2026-11-26, 2026-12-27 갱신)와 [공개 원자료](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/elb-envoy-tokyo)\
> **범위**: 이 부록의 수치는 위 글의 측정·번역·로컬 재현 결과입니다. 이 장에서 다시 측정하지 않았고, 도쿄 리전 결과를 다른 리전·버전·부하로 일반화하지 않습니다.

측정 진입 경로는 `CloudFront → internal NLB → internal ELB for Envoy`였고, Envoy 1.40에서 EC2 HTTP 서버, ECS Fargate 태스크, EKS 1.37의 Pod(Istio 1.30.2 사이드카)를 업스트림으로 썼습니다. 이 NLB 연결 구성은 [5절](#edge-gap)의 판정처럼 이 장이 2026년 12월 15일에 읽은 AWS 문서에는 설명이 없습니다. 동작을 관측한 사례이며 지원되는 설계로 채택하지 않습니다.

### 항목별 결과와 근거의 종류

| 항목 | 설정 | 결과 | 근거 |
|---|---|---|---|
| prefix rewrite, 헤더 `add`/`set` | Route | 세 백엔드 모두 같은 경로와 헤더 값을 수신 | 측정 |
| 인입 로컬 제한(목적지별 16건) | `local_ratelimit` | 세 백엔드 모두 200 × 4, 429 × 12 | 측정 |
| 가중치 60:30:10, 120건 | `weighted_clusters` | 70 / 35 / 15 | 측정 |
| 가중치 10:30:60, 120건 | `weighted_clusters` | 10 / 33 / 77 | 측정 |
| 라우트 갱신 | 구성 아카이브(ZIP)만 교체 | 응답 `v1` → `v2`, 바뀐 속성은 `Proxy.ConfigurationArchive` 하나. 적용 시간은 재지 않음 | 측정 |
| 외부 RLS 공유 한도(2건) | HTTP ratelimit 필터 | 프록시 인스턴스 2개의 24건 중 200 × 2, 429 × 22 | 측정 |
| Gateway API → xDS 번역 | Envoy Gateway 1.10 `egctl x translate` | 90:10 가중치, rewrite, 3초 타임아웃, 직접 응답, 100토큰/초 버킷 생성 | 오프라인 번역 |
| 백엔드 mTLS | `BackendTLSPolicy` + `clientCertificateRef` | 95:5에서 Green CA만 틀리면 200건 중 Green 몫 10건이 503이고 Green 앱 수신 0건 | **로컬 Envoy 1.40.0** |

가중치는 요청별 선택 비율이라 120건에서 정확히 72:36:12가 되지 않습니다. 관리형 프록시에서의 mTLS 인증서 공급·회전은 측정하지 않았습니다.

### `STRICT_DNS`로 Ready Pod 수에 비례해 나누기

사이트별 비율이 아니라 Pod당 같은 몫이 목표라면, 두 headless Service 이름을 클러스터 하나에 넣습니다. 비중의 기대값은 `해당 사이트 Ready Pod 수 / 전체 Ready Pod 수`입니다.

```yaml
name: hybrid-demo
type: STRICT_DNS
lb_policy: ROUND_ROBIN
dns_lookup_family: V4_ONLY
dns_refresh_rate: 2s
connect_timeout: 2s
load_assignment:
  cluster_name: hybrid-demo
  endpoints:
    - lb_endpoints:
        - endpoint:
            address:
              socket_address: {address: fixed-site.order.svc.cluster.local, port_value: 8080}
        - endpoint:
            address:
              socket_address: {address: elastic-site.order.svc.cluster.local, port_value: 8080}
```

측정은 고정 사이트(ECS 태스크 1개)와 EKS Pod 1개에서 60:60, EKS를 3개로 늘리자 30:30·30·30이었습니다. 적용 조건은 프록시가 양쪽 Pod IP에 연결할 수 있고, 클러스터 DNS를 해석할 리졸버가 있으며, DNS가 Ready 주소 전체를 돌려주는 것입니다. 수백 개 Pod 규모의 DNS 응답 크기와 사이트 간 지연은 측정하지 않았습니다. 사이트 비율을 직접 통제해야 하면 업스트림을 분리하고 `weighted_clusters`를 씁니다.

### 인입에서 끝나지 않는 정책

| 요구 | 인입 프록시만으로 안 되는 이유 | 선택지 |
|---|---|---|
| Istio CRD 그대로 적용 | CRD를 읽지 않고 컨트롤 플레인이 없음 | Gateway API + Envoy Gateway, 또는 xDS 직접 작성 |
| 목적지 Pod당 한도 | Pod를 고르기 전에 인입의 토큰을 소비 | 사이드카의 `SIDECAR_INBOUND` `local_ratelimit` |
| 메시 `STRICT` mTLS 백엔드 | 워크로드 인증서 자동 발급이 없음 | 메시가 신뢰하는 인증서 공급, 또는 클러스터 내 Istio 게이트웨이 경유 |
| EKS 통합의 글로벌 제한 | remote provider 미지원 | 프록시를 직접 구성하고 외부 RLS 호출 |

Pod당 100 TPS `EnvoyFilter`(`max_tokens: 100`, 1초 보충)를 건 Pod 2개에 각각 140건을 보낸 측정에서 첫 버스트의 200은 107건과 102건이었습니다. Token bucket은 연속 1초 구간의 상한을 보장하는 sliding window가 아니므로, 절대 상한이 필요하면 여유를 두고 설정합니다.

### 직접 운영하는 xDS 서버의 인증·인가

[xDS 인증 가이드](https://blog.atomai.click/elb-envoy-xds-auth-guide/)와 위 글의 구성 원칙입니다. 로컬 Envoy 1.40.0과 go-control-plane v0.14.0 재현 결과이며 관리형 프록시 측정이 아닙니다.

- 프록시마다 다른 클라이언트 인증서를 발급해 구성 아카이브에 넣고, `watched_directory`로 읽게 합니다. 이 아카이브는 개인 키를 포함하므로 `elasticloadbalancing:GetProxyConfigurationContents`(`includeConfigArchive`) 권한을 메타데이터 조회와 분리합니다. `ElasticLoadBalancingReadOnly`(v3, 2026-11-27 글에서 확인)의 `Get*`에 이 액션이 포함되므로 고객 관리형 KMS 키와 명시적 `Deny`를 함께 검토합니다.
- 서버는 `node`가 실린 **모든 요청**에서 인증서 SAN과 `node.cluster`를 대조합니다. `node` 값은 프록시가 스스로 보내는 값입니다.
- SotW와 Delta xDS 양쪽에 같은 인가를 적용하고, 쓰지 않는 쪽은 거부합니다.
- 배포 파이프라인에서 라우트가 제어 플레인 클러스터(`xds_cluster`)를 참조하지 못하게 검사합니다. 보안 그룹은 프록시 단위라 xDS 연결과 일반 업스트림 연결을 구분하지 못합니다.
- 인증서를 교체해도 열린 ADS 스트림은 이전 인증서를 유지합니다. gRPC 서버의 `MaxConnectionAge`와 `MaxConnectionAgeGrace`를 함께 설정하고, 교체 기간에는 두 인증서를 모두 받습니다.

## 참고 자료

AWS: ELB for Envoy

- [What's New: Elastic Load Balancing for Envoy is now generally available](https://aws.amazon.com/about-aws/whats-new/2026/11/elastic-load-balancing-for-envoy-generally-available/) (2026년 11월 25일, Nitro 격리, CVE 패치, 14개 리전)
- [ELB for Envoy 제품 페이지](https://aws.amazon.com/elasticloadbalancing/elbproxy/) (단일 테넌트 아키텍처, 기본 VPC 암호화, Health Dashboard 버전 알림)
- [What is ELB for Envoy?](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/what-is.html) (입력, 책임, 기능)
- [How proxies work](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-proxies-work.html) (아키텍처, 서브넷, 보안 그룹, 상태, `action-required` 사유, IP 주소 유형, DNS 이름, 연결 추적 제한 시간)
- [Envoy configuration](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-configuration.html), [How the proxy runs Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/how-envoy-runs.html) (버전, bootstrap 필드, 검증, 아카이브, hot restart와 드레인, xDS, 주입 요소)
- [Envoy configuration limits and unsupported features](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/envoy-limits.html)
- [Invoke Lambda functions from a proxy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/invoke-lambda.html)
- [Protect a proxy with AWS WAF](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/waf.html)
- [Encrypt a proxy configuration with a customer managed key](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/proxy-encryption.html)
- [Terminate TLS with an ACM certificate](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/tls-acm-certificate.html)
- [Proxy metrics](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-metrics.html), [View proxy metrics](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-view-metrics.html) (`AWS/ProxyELB` 네임스페이스, `LoadBalancer` 차원), [Proxy logs](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/monitoring-logs.html), [Troubleshoot ELB for Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/troubleshooting.html)
- [Quotas for ELB for Envoy](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/quotas.html)
- [Use ELB for Envoy with Kubernetes](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes.html), [Overview](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-overview.html), [Getting started](https://docs.aws.amazon.com/elasticloadbalancing/latest/elbproxy/kubernetes-get-started.html)
- [Elastic Load Balancing FAQs](https://aws.amazon.com/elasticloadbalancing/faqs/) (ELB for Envoy 절: 2년 버전 지원, 롤백이 있는 롤링 업데이트)
- [Elastic Load Balancing 요금](https://aws.amazon.com/elasticloadbalancing/pricing/) (ELB for Envoy LCU 차원과 예시)

AWS: Envoy Gateway용 컨트롤러(aws/elb-envoy-remote-infra-provider, v1.0.0 문서)

- [저장소](https://github.com/aws/elb-envoy-remote-infra-provider), [라이브 문서](https://aws.github.io/elb-envoy-remote-infra-provider/)
- [How it works](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/how-it-works.md), [Compatibility](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/compatibility.md), [Migrating from in-cluster Envoy](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/migration.md), [Security groups](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/deploy/security_groups.md), [API reference](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/spec.md), [Observability](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/observability.md), [AWS integrations](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/guide/integrations.md), [Troubleshooting](https://github.com/aws/elb-envoy-remote-infra-provider/blob/v1.0.0/docs/troubleshooting/index.md)

AWS: 관련 서비스

- [Amazon CloudFront 개발자 안내서: Restrict access with VPC origins](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html) (지원 오리진 자원, GWLB 제외, NLB 보안 그룹 요구)
- [CloudWatch metrics for your Network Load Balancer](https://docs.aws.amazon.com/elasticloadbalancing/latest/network/load-balancer-cloudwatch-metrics.html) (흐름, 처리량, 연결, TLS, 대상 상태 지표. HTTP 상태 클래스 없음)

Envoy와 Envoy Gateway

- [Envoy: xDS REST and gRPC protocol](https://www.envoyproxy.io/docs/envoy/latest/api-docs/xds_protocol) (관리 서버에 닿지 못하는 동안 마지막 구성 유지)
- [Envoy: health checking](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/health_checking) (업스트림 클러스터별 액티브 체크, 이상치 감지를 통한 패시브 체크), [command line options](https://www.envoyproxy.io/docs/envoy/latest/operations/cli) (`--concurrency`), [Wasm configuration](https://www.envoyproxy.io/docs/envoy/latest/api-v3/extensions/wasm/v3/wasm.proto) (런타임 이름), [cluster statistics](https://www.envoyproxy.io/docs/envoy/latest/configuration/upstream/cluster_manager/cluster_stats) (밀리초 단위 `upstream_rq_time`), [HTTP connection manager statistics](https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_conn_man/stats) (`downstream_rq_5xx`, `downstream_rq_total`)
- 더 읽을거리(이 장의 구체적 주장의 출처로는 쓰지 않음): [Envoy hot restart](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/hot_restart), [draining](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/operations/draining), [external authorization filter](https://www.envoyproxy.io/docs/envoy/latest/configuration/http/http_filters/ext_authz_filter)
- [Envoy Gateway v1.10.0 API 타입](https://github.com/envoyproxy/gateway/tree/v1.10.0/api/v1alpha1) (`infrastructure.type: Remote`, `SecurityPolicy.extAuth`), [External authorization task](https://gateway.envoyproxy.io/docs/tasks/security/ext-auth/), [호환성 매트릭스](https://gateway.envoyproxy.io/news/releases/matrix/)

표준

- [RFC 1918](https://www.rfc-editor.org/rfc/rfc1918.html) (예시에 쓴 사설 주소 대역)
