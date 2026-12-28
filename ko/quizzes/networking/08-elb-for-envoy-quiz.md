# 08. Elastic Load Balancing for Envoy 퀴즈

> **마지막 업데이트**: 2026년 12월 15일

[장](../../networking/08-elb-for-envoy.md)으로 돌아갑니다.
문항마다 답 하나를 고르고 장의 어느 절이 답을 뒷받침하는지 설명합니다.
설계 추론 문제이며 실제 프록시를 배포했다는 주장이 아닙니다.

1. ELB for Envoy 문서와 맞는 책임 분담은?
   - A) AWS가 프록시마다 xDS 컨트롤 플레인을 운영하고, 운영 체제 패치는 내가 합니다.
   - B) AWS가 플릿을 운영·확장하고 OS 패치와 내가 고른 마이너 버전 안의 Envoy 패치 릴리스를 적용합니다. Envoy 구성과 그 튜닝, 그리고 쓴다면 내 xDS 컨트롤 플레인은 내 책임입니다.
   - C) AWS가 지원하지 않는 필터를 빼도록 Envoy 구성을 고쳐 쓰고, 인스턴스 크기는 내가 정합니다.

<details>
<summary>정답 보기</summary>

**정답: B) AWS가 플릿을 운영·확장하고 OS 패치와 내가 고른 마이너 버전 안의 Envoy 패치 릴리스를 적용합니다. Envoy 구성과 그 튜닝, 그리고 쓴다면 내 xDS 컨트롤 플레인은 내 책임입니다.**

**설명:** 사용 설명서는 구성의 정확성, 디버깅 도구, 성능 튜닝을 내 책임으로, 확장, 가용성, OS 패치, Envoy 릴리스 검증을 서비스 책임으로 나열합니다. 버전 안의 패치 릴리스는 서비스가 적용하며, Envoy CVE 자동 패치는 What's New 게시물과 FAQ에 나옵니다. "xDS 컨트롤 플레인은 직접 운영하며 ELB for Envoy는 제공하지 않습니다." 서비스는 잘못된 구성을 고쳐 쓰지 않고 거부하며, 내가 크기를 정할 인스턴스도 없습니다.

</details>

2. 스키마 검증은 통과하지만 구성 아카이브에 없는 파일을 참조하는 bootstrap으로 `UpdateProxyConfiguration`을 호출합니다. 어떻게 되는가?
   - A) `envoy --mode validate` 단계에서 실패해 적용되지 않고, 이전 구성이 계속 트래픽을 처리합니다.
   - B) Envoy가 새 구성으로 재시작하고, 빠진 파일 때문에 503을 돌려줍니다.
   - C) 서비스가 그 참조를 지우고 나머지 구성을 적용합니다.

<details>
<summary>정답 보기</summary>

**정답: A) `envoy --mode validate` 단계에서 실패해 적용되지 않고, 이전 구성이 계속 트래픽을 처리합니다.**

**설명:** 검증은 두 단계입니다. API가 스키마를 동기적으로 검사하고, 서비스는 Envoy를 시작하거나 재시작하기 전에 전체 구성에 `envoy --mode validate`를 실행해 빠진 파일 같은 시작 단계 검사를 잡아냅니다. 두 번째 단계에서 실패한 구성은 적용되지 않으며, 프록시는 `InvalidCustomerConfigurationContents` 사유와 함께 `action-required` 상태가 될 수 있습니다.

</details>

3. 이 과정의 유일한 공개 진입점은 VPC 오리진을 거쳐 internal 로드 밸런서로 가는 CloudFront입니다. 이 장이 읽은 문서는 ELB for Envoy 프록시를 그 뒤에 두는 것에 대해 무엇을 말하는가?
   - A) VPC 오리진은 모든 Elastic Load Balancing 유형을 지원하므로 프록시를 오리진으로 쓸 수 있습니다.
   - B) CloudFront 페이지는 VPC 오리진으로 ALB, NLB, EC2 인스턴스를 나열하며 ELB for Envoy는 없습니다. 그래서 이 과정은 엣지에 쓰지 않고, 우회하려고 internet-facing으로 만들지도 않습니다.
   - C) 프록시를 internet-facing으로 만들고 443 포트에 `0.0.0.0/0`을 허용하는 보안 그룹으로 제한합니다.

<details>
<summary>정답 보기</summary>

**정답: B) CloudFront 페이지는 VPC 오리진으로 ALB, NLB, EC2 인스턴스를 나열하며 ELB for Envoy는 없습니다. 그래서 이 과정은 엣지에 쓰지 않고, 우회하려고 internet-facing으로 만들지도 않습니다.**

**설명:** VPC 오리진 페이지는 ALB, NLB, EC2 인스턴스를 명시하고 GWLB를 제외하며, 읽은 ELB for Envoy 페이지 어디에도 CloudFront 언급이 없습니다. internet-facing 프록시는 인터넷에서 직접 닿는 오리진이 되어 오리진 은닉과 "공개 진입점은 CloudFront뿐"이라는 과정 규칙을 깹니다. `0.0.0.0/0` 인바운드는 이 과정에서 어떤 경우에도 허용하지 않습니다.

</details>

4. `ELBProxyConfiguration`이 `ipv4Addressability: internal`을 설정하고 `ingressCidrs`와 `securityGroups`는 비워 둡니다. 리스너 포트에 누가 닿을 수 있는가?
   - A) Envoy Gateway Pod만.
   - B) 규칙을 직접 추가하기 전에는 아무도.
   - C) 컨트롤러가 관리하는 프런트엔드 보안 그룹의 기본값이 `0.0.0.0/0`(IPv6이면 `::/0` 추가)이므로 VPC나 연결된 네트워크의 누구나.

<details>
<summary>정답 보기</summary>

**정답: C) 컨트롤러가 관리하는 프런트엔드 보안 그룹의 기본값이 `0.0.0.0/0`(IPv6이면 `::/0` 추가)이므로 VPC나 연결된 네트워크의 누구나.**

**설명:** 컨트롤러 문서가 이 기본값과 internal 프록시에서의 의미를 그대로 적고 있습니다. `ingressCidrs`를 클라이언트 대역으로 지정하거나(`ingressPrefixLists`는 그 위에 출발지를 더할 뿐 `0.0.0.0/0` 기본값을 대신하지 않음) 보안 그룹을 직접 가져옵니다. 컨트롤러가 관리하는 프런트엔드 그룹에 직접 넣은 규칙은 다음 조정 때 지워집니다.

</details>

5. 컨트롤러 마이그레이션 안내가 기존 설치를 remote provider로 전환하지 말고 두 번째 Envoy Gateway 설치를 하라고 하는 이유는?
   - A) `infrastructure.type: Remote`는 설치 전체에 적용되어 모든 Gateway에 `ELBProxyConfiguration`이 필요해지고 없으면 데이터 플레인을 받지 못하며, 기존 Envoy Service는 클러스터 내부 포트로 계속 보내므로 기존 Gateway가 `Programmed`로 보이면서 트래픽 처리를 멈추기 때문입니다.
   - B) remote provider는 `default` 네임스페이스에서만 실행되기 때문입니다.
   - C) Gateway API 자원을 새 API 그룹으로 다시 써야 하기 때문입니다.

<details>
<summary>정답 보기</summary>

**정답: A) `infrastructure.type: Remote`는 설치 전체에 적용되어 모든 Gateway에 `ELBProxyConfiguration`이 필요해지고 없으면 데이터 플레인을 받지 못하며, 기존 Envoy Service는 클러스터 내부 포트로 계속 보내므로 기존 Gateway가 `Programmed`로 보이면서 트래픽 처리를 멈추기 때문입니다.**

**설명:** 나란히 옮기는 방식은 Gateway마다 새 이름과 새 GatewayClass로 사본을 만들고, 라우트에 두 번째 `parentRef`로 추가하고, 새 주소를 시험한 뒤 DNS 가중치로 트래픽을 옮깁니다. 라우트 규칙은 그대로입니다. 다시 쓰지 않아도 되는 것은 HTTPRoute와 정책이지, Gateway 객체나 DNS가 아닙니다.

</details>

6. Envoy Gateway의 기본 액세스 로그는 `/dev/stdout`에 씁니다. 이 구성이 xDS로 ELB for Envoy 프록시에 닿으면?
   - A) 로그가 자동으로 CloudWatch Logs에 나타납니다.
   - B) 해당 자원이 거부되고 그것을 담은 갱신은 적용되지 않습니다. OpenTelemetry나 ALS 싱크를 쓰거나 액세스 로그를 끕니다.
   - C) 프록시가 로컬 파일에 쓰고 API로 내려받습니다.

<details>
<summary>정답 보기</summary>

**정답: B) 해당 자원이 거부되고 그것을 담은 갱신은 적용되지 않습니다. OpenTelemetry나 ALS 싱크를 쓰거나 액세스 로그를 끕니다.**

**설명:** file, stderr, stdout 액세스 로거는 xDS로 와도 지원되지 않습니다. 프록시의 CloudWatch Logs 그룹에는 요청별 액세스 로그가 아니라 Envoy 애플리케이션 로그(시작, 구성, 연결 오류)가 쌓입니다. 공식 시작하기 예시가 액세스 로그를 끄는 이유가 바로 이것입니다.

</details>

7. 구성의 Wasm 필터가 `vm_config.runtime`에 V8이 아닌 런타임을 지정합니다. 무엇을 바꿔야 하는가?
   - A) 없습니다. 어떤 Envoy Wasm 런타임이든 허용됩니다.
   - B) Wasm이 지원되지 않으므로 필터를 Lua로 다시 씁니다.
   - C) `envoy.wasm.runtime.v8`을 쓰거나 런타임을 비워 둡니다. 비우면 V8이 기본입니다.

<details>
<summary>정답 보기</summary>

**정답: C) `envoy.wasm.runtime.v8`을 쓰거나 런타임을 비워 둡니다. 비우면 V8이 기본입니다.**

**설명:** 서비스는 Wasm 필터, 액세스 로거, bootstrap 확장, 통계 싱크에 V8 런타임만 지원하며 다른 런타임은 Envoy가 거부합니다. Wasm 자체는 지원되고, 지원되지 않는 확장 유형은 동적 모듈입니다.

</details>

8. 사용자 정의 `ext_authz` 필터를 쓰는 프록시에 웹 ACL도 연결했습니다. 둘은 어떤 순서로 요청을 보며, AWS WAF를 쓸 수 없을 때 기본 동작은?
   - A) 서비스가 WAF 필터를 router 필터 바로 앞에 넣으므로 내 `ext_authz` 필터가 먼저 실행되고, WAF를 쓸 수 없으면 기본값으로 요청을 차단합니다.
   - B) 리스너에서 WAF가 먼저 실행되고, WAF를 쓸 수 없으면 기본값으로 통과시킵니다.
   - C) 둘이 병렬로 실행되고 WAF 결정은 기록만 됩니다.

<details>
<summary>정답 보기</summary>

**정답: A) 서비스가 WAF 필터를 router 필터 바로 앞에 넣으므로 내 `ext_authz` 필터가 먼저 실행되고, WAF를 쓸 수 없으면 기본값으로 요청을 차단합니다.**

**설명:** WAF 필터는 모든 `HttpConnectionManager` 체인의 끝, 내 HTTP 필터 뒤에 들어갑니다. `waf.fail_open.enabled` 기본값은 `false`이며 `true`로 바꾸면 검사 없이 통과합니다. 순수 `tcp_proxy`가 처리하는 트래픽은 아예 검사하지 않습니다.

</details>

9. HTTP/2 API와 오래 유지되는 WebSocket 연결을 처리하는 프록시의 구성 파일을 갱신합니다. 변경 중 연결에 대해 문서는 무엇을 말하는가?
   - A) 모든 연결을 즉시 닫습니다.
   - B) Envoy가 hot restart하고 이전 프로세스가 고정 60초 동안 드레인합니다. HTTP/1.1에는 `Connection: close`, HTTP/2에는 `GOAWAY`를 보내지만 TCP와 WebSocket 연결은 능동적으로 닫지 않으며 클라이언트의 연결 재생성에 의존합니다.
   - C) 드레인 기간은 Envoy CLI 플래그로 바꿀 수 있습니다.

<details>
<summary>정답 보기</summary>

**정답: B) Envoy가 hot restart하고 이전 프로세스가 고정 60초 동안 드레인합니다. HTTP/1.1에는 `Connection: close`, HTTP/2에는 `GOAWAY`를 보내지만 TCP와 WebSocket 연결은 능동적으로 닫지 않으며 클라이언트의 연결 재생성에 의존합니다.**

**설명:** 드레인 기간은 고정이고 CLI 플래그는 설정할 수 없습니다. 드레인 중에 두 번째 갱신을 하면 가장 오래된 프로세스가 즉시 종료되므로 갱신 간격을 60초 이상 둡니다. 아카이브만 갱신하면 Envoy가 재시작하지 않습니다. 60초 값은 내 구성 갱신에 대해 문서화된 것이지 AWS가 적용하는 패치에 대한 것이 아닙니다.

</details>

10. xDS 컨트롤 플레인인 Envoy Gateway에 10분 동안 닿을 수 없습니다. 이 장이 인용한 출처에 따르면 실행 중인 프록시는?
   - A) 컨트롤 플레인이 돌아올 때까지 모든 리스너를 내립니다.
   - B) ELB for Envoy가 AWS 제공 컨트롤 플레인으로 전환합니다.
   - C) 표준 Envoy 동작대로, 연결이 다시 수립될 때까지 마지막으로 받은 구성을 유지합니다.

<details>
<summary>정답 보기</summary>

**정답: C) 표준 Envoy 동작대로, 연결이 다시 수립될 때까지 마지막으로 받은 구성을 유지합니다.**

**설명:** 이 내용은 AWS 페이지가 아니라 Envoy xDS 프로토콜 문서에서 나옵니다. 이 장은 추론임을 밝히고 한 가지를 덧붙입니다. 새로 시작한 Envoy 프로세스는 xDS에 닿기 전까지 bootstrap만 가지므로, 컨트롤 플레인의 가용성이 곧 데이터 플레인 가용성의 일부입니다. AWS는 컨트롤 플레인을 제공하지 않습니다.

</details>

11. 한 팀이 ALB 경보 "`TargetResponseTime` 평균 0.5 초과"를 프록시의 `UpstreamResponseTime`에 그대로 복사했습니다. 무엇이 잘못되었는가?
   - A) 없습니다. 두 지표는 같습니다.
   - B) `UpstreamResponseTime`은 밀리초, `TargetResponseTime`은 초 단위이므로 임곗값은 0.5가 아니라 500이어야 합니다.
   - C) `UpstreamResponseTime`은 액세스 로그에서만 볼 수 있습니다.

<details>
<summary>정답 보기</summary>

**정답: B) `UpstreamResponseTime`은 밀리초, `TargetResponseTime`은 초 단위이므로 임곗값은 0.5가 아니라 500이어야 합니다.**

**설명:** 프록시 지표 페이지가 이 단위 차이를 짚고, `HTTPCode_ELB_4XX_Count`와 `HTTPCode_ELB_5XX_Count`가 없으니 `HTTPCode_Downstream_*` 합계를 쓰라고 안내합니다. 지표는 요청이 흐를 때만 게시됩니다.

</details>

12. 프록시의 트래픽은 그대로인데 요청마다 `ext_authz` 호출을 추가합니다. 요금 페이지에 따르면 가장 커질 가능성이 높은 LCU 차원은?
   - A) 컴퓨팅. 사용자 정의 필터, 외부 인가, Wasm은 요청당 vCPU를 더 쓰기 때문입니다.
   - B) 흐름. 인가 호출마다 새 클라이언트 흐름이 되기 때문입니다.
   - C) 없음. 확장은 인가 서비스의 EC2 요금으로만 과금됩니다.

<details>
<summary>정답 보기</summary>

**정답: A) 컴퓨팅. 사용자 정의 필터, 외부 인가, Wasm은 요청당 vCPU를 더 쓰기 때문입니다.**

**설명:** ELB for Envoy LCU는 1분마다 처리 바이트, 흐름, 컴퓨팅(LCU당 0.05 vCPU), 메모리(LCU당 0.1 GiB)로 측정하며, 가장 높은 차원과 시간당 요금을 냅니다. 요금 페이지는 외부 인가가 컴퓨팅을 가장 높은 차원으로 만들 수 있다고 적습니다. 인가 서비스 자체의 컴퓨팅도 별도로 과금됩니다.

</details>

13. 서울의 플랫폼 팀이 `ap-northeast-2`의 EKS 클러스터 옆에서 ELB for Envoy를 쓰려 합니다. GA 발표는 무엇을 말하는가?
   - A) 서울은 GA 14개 리전 중 하나입니다.
   - B) 아시아 태평양(서울)은 GA 14개 리전에 없습니다. 목록의 아시아 태평양 리전에는 도쿄, 홍콩, 싱가포르 등이 있습니다.
   - C) 이 제품은 글로벌 서비스라 리전이 없습니다.

<details>
<summary>정답 보기</summary>

**정답: B) 아시아 태평양(서울)은 GA 14개 리전에 없습니다. 목록의 아시아 태평양 리전에는 도쿄, 홍콩, 싱가포르 등이 있습니다.**

**설명:** What's New 게시물이 14개 리전을 나열하며 서울은 없습니다. 프록시는 해당 리전의 한 VPC 서브넷에서 실행되고 트래픽을 Pod IP로 직접 보내므로, 서울 클러스터는 지금 같은 리전에서 쓸 수 없습니다. 계획 전에 리전 목록을 다시 확인합니다.

</details>

14. 과제의 `ext_authz` 서비스는 호출자의 출발지 IP가 파트너 허용 목록에 있는지도 확인합니다. 이것이 ELB for Envoy로 옮길 때 no-go 항목인 이유는?
   - A) ELB for Envoy에서는 `ext_authz`가 헤더를 읽을 수 없기 때문입니다.
   - B) 컨트롤러 마이그레이션 안내에 따르면 백엔드는 `X-Forwarded-For`와 `X-Envoy-External-Address`에서 클라이언트 주소가 아닌 AWS 소유 주소를 보므로, IP 허용 목록이 실제 호출자와 맞지 않게 되기 때문입니다.
   - C) 파트너 허용 목록에는 ELB for Envoy가 대체하는 AWS PrivateLink가 필요하기 때문입니다.

<details>
<summary>정답 보기</summary>

**정답: B) 컨트롤러 마이그레이션 안내에 따르면 백엔드는 `X-Forwarded-For`와 `X-Envoy-External-Address`에서 클라이언트 주소가 아닌 AWS 소유 주소를 보므로, IP 허용 목록이 실제 호출자와 맞지 않게 되기 때문입니다.**

**설명:** 클라이언트 IP에 기대는 로직은 마이그레이션 전에 토큰 클레임처럼 프록시가 보존하는 값이나 더 앞 계층으로 옮겨야 합니다. 같은 안내는 고정 IP 주소, PrivateLink, Global Accelerator도 아직 지원하지 않는다고 밝히며, 로드 밸런서 주소를 허용 목록에 넣는 파트너에게 중요합니다.

</details>

15. 도쿄 부록의 두 측정 사이트에서 Pod당 같은 몫을 원합니다. 부록의 구성은?
   - A) `weighted_clusters`에 50:50을 고정한다.
   - B) 두 headless Service 이름을 `STRICT_DNS` 클러스터 하나에 넣고 `ROUND_ROBIN`을 쓴다.
   - C) 사이트마다 ClusterIP 주소 하나를 `STATIC` 클러스터에 넣는다.

<details>
<summary>정답 보기</summary>

**정답: B) 두 headless Service 이름을 `STRICT_DNS` 클러스터 하나에 넣고 `ROUND_ROBIN`을 쓴다.**

**설명:** DNS가 Ready Pod 주소 전체를 돌려주므로 개별 엔드포인트 사이에 분배됩니다. 사이트별 주소 하나만 보이면 Pod 수에 비례하지 않습니다.

</details>

16. 직접 운영하는 xDS 서버에서 인증서 SAN과 `node.cluster`를 대조할 때 올바른 것은?
   - A) 첫 메시지에서 한 번만 확인한다.
   - B) 보안 그룹이 프록시를 식별하므로 확인하지 않는다.
   - C) `node`가 실린 모든 요청에서 확인하고 SotW와 Delta에 같은 규칙을 적용한다.

<details>
<summary>정답 보기</summary>

**정답: C) `node`가 실린 모든 요청에서 확인하고 SotW와 Delta에 같은 규칙을 적용한다.**

**설명:** `node`는 프록시가 스스로 보내는 값이며 이후 메시지에서 바뀔 수 있습니다. Delta 경로에 인가가 없으면 SotW의 검사가 우회됩니다.

</details>

완료 기준: 모든 답을 장의 절로 설명하고, 사용한 숫자에는 **인용한 페이지 출처** 또는 **측정값이 아닌 풀이용 시나리오**라고 표시합니다.
