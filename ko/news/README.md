# 소식
> **마지막 업데이트**: 2026년 12월 7일

Kubernetes, Amazon EKS와 CNCF 소식에 따른 문서 변경 이력입니다. GitHub Actions는 매주 월요일 09:00 KST에 갱신안을 만들고 품질 검사를 통과하면 PR을 엽니다. 실제 사이트에는 PR 검토·머지와 배포가 완료된 뒤 반영됩니다.

아래 주차는 로그에 기록한 주차이며 원문의 발표일과 다를 수 있습니다. 당시의 변경 기록이므로 현재 지원 버전·보안 패치·운영 조건은 연결된 문서와 공식 자료에서 확인하세요. “매칭 문서 없음”도 당시 자동 매칭 결과입니다.

<!-- news-dashboard -->

<details class="news-log">
<summary>전체 갱신 로그 펼치기</summary>

## 갱신 로그

- 2026-W50: [security/17-eks-workload-identity-migration.md](../security/17-eks-workload-identity-migration.md) · [eks/05-eks-security-pod-identity.md](../eks/05-eks-security-pod-identity.md) — Amazon EKS의 AWS IAM 에이전트·워크로드 아이덴티티 지원 프리뷰 발표(EKS Pod Identity 기반, 에이전트·워크로드가 사용하는 IAM 역할과 무관하게 따라가는 검증 가능한 아이덴티티 부여) 반영 ([원문](https://aws.amazon.com/about-aws/whats-new/2026/12/eks-supports-iam-for-agents-preview/))
- 2026-W50: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.38.0-rc.0 프리릴리스(첫 v1.38 릴리스 후보, GA는 예정대로 2026-12-16 목표, 같은 날 v1.39.0-alpha.0으로 다음 사이클 시작) 반영 ([원문](https://github.com/kubernetes/kubernetes/releases/tag/v1.38.0-rc.0))
- 2026-W50: [service-mesh/istio/README.md](../service-mesh/istio/README.md) — Istio 1.32.1/1.31.5/1.30.9 패치 릴리스(1.32.0 GA 이후 첫 패치 세트) 반영 ([원문](https://istio.io/news/releases/1.32.x/announcing-1.32.1/))
- 2026-W50: [gitops/argocd/README.md](../gitops/argocd/README.md) — Argo CD v3.6.4/v3.5.10/v3.4.16 버그 수정 패치 릴리스(11월 하순의 보안 패치 세트 v3.6.3/v3.5.9/v3.4.15(7개 권고 수정)와 CVE-2026-77299 의존성 수정 v3.6.2의 후속) 반영 ([원문](https://github.com/argoproj/argo-cd/releases/tag/v3.6.4))
- 2026-W50: [networking/cilium/README.md](../networking/cilium/README.md) — Cilium 1.21.0-pre.5 프리릴리스(AWS ENI IPAM 모드에서 operator가 연결한 ENI의 ENA Express 지원, ClusterNetworkPolicy 지원 기본 활성화, alpha Network QoS API CRD, multi-pool IPAM 메트릭) 반영 ([원문](https://github.com/cilium/cilium/releases/tag/v1.21.0-pre.5))
- 2026-W50: [service-mesh/linkerd/README.md](../service-mesh/linkerd/README.md) — Linkerd edge-26.12.1 릴리스(inject 패치 메타데이터 JSON 이스케이프 수정, 스트림 종료 시 federated endpoint 유지, Server 삭제 tombstone 처리, namespace의 beta native sidecar 어노테이션 상속, Go 1.26.11) 반영 ([원문](https://github.com/linkerd/linkerd2/releases/tag/edge-26.12.1))
- 2026-W50: [observability/tracing/03-opentelemetry.md](../observability/tracing/03-opentelemetry.md) — OpenTelemetry 게이트웨이 Collector 스케일링의 운영 교훈(누적 카운터·tail sampling 메트릭 함정)과 OpenTelemetry eBPF Instrumentation(OBI) 오버헤드 측정을 다룬 CNCF 블로그 반영 ([원문](https://www.cncf.io/blog/2026/12/02/lessons-from-production-scaling-opentelemetry-and-measuring-ebpf-overhead/))
- 2026-W50: [security/01-kyverno-policy-management.md](../security/01-kyverno-policy-management.md) — Falco 런타임 알림을 Kyverno 정책 초안으로 바꿔 사람이 검토할 merge request로 제안하는 AI 에이전트 아키텍처를 다룬 CNCF 블로그 반영 ([원문](https://www.cncf.io/blog/2026/11/30/from-runtime-alert-to-merge-request-an-ai-agent-that-mitigates-kubernetes-threats-with-falco-and-kyverno/))
- 2026-W50: 매칭 문서 없음 — CPU 사용률을 넘어 PSI(Pressure Stall Information)로 Kubernetes 리소스 경합을 진단하는 방법, Kubernetes 블로그 ([원문](https://kubernetes.io/blog/2026/12/01/using-psi-to-diagnose-kubernetes-resource-contention/))
- 2026-W50: 매칭 문서 없음 — CRI-O가 컨테이너 수준 restore 지원을 종료(취약점으로 다루지 않으며, checkpoint 생성은 계속 지원되고 Pod 수준 checkpoint/restore를 준비 중), CNCF 블로그 ([원문](https://www.cncf.io/blog/2026/12/04/cri-o-ended-support-for-container-level-restore/))
- 2026-W47: [service-mesh/istio/README.md](../service-mesh/istio/README.md) — Istio 1.32.0 정식(GA) 릴리스 반영(같은 주 1.31.4/1.30.8 패치 릴리스 포함) ([원문](https://istio.io/latest/news/releases/1.32.x/announcing-1.32/))
- 2026-W47: [eks-auto-mode/README.md](../eks-auto-mode/README.md) · [autoscaling/02-karpenter.md](../autoscaling/02-karpenter.md) — EKS Auto Mode·Karpenter의 NVIDIA GPU·EFA용 Dynamic Resource Allocation(DRA) 지원 발표(Karpenter는 전 Kubernetes 버전, Auto Mode는 1.36 이상) 반영 ([원문](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-eks-auto-mode-karpenter-dra/))
- 2026-W47: [eks-auto-mode/README.md](../eks-auto-mode/README.md) — EKS Auto Mode의 Pod용 보안 그룹(security groups for Pods) 지원 발표(노드 풀 분리 없이 Pod 단위 네트워크 분리) 반영 ([원문](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-eks-auto-mode-security-groups-for-pods/))
- 2026-W47: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Amazon EKS Provisioned Control Plane 4XL·8XL 티어의 etcd 데이터베이스 24 GB 확대(기존 16 GB, EKS 1.34 이상, 기존 클러스터 자동 적용) 반영 ([원문](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-eks-provisioned-control-plane-larger-etcd-database/))
- 2026-W47: [autoscaling/02-karpenter.md](../autoscaling/02-karpenter.md) — Karpenter v1.15.2 패치 릴리스(DRA 인스턴스 타입 메타데이터만 갱신: g7·g7e NVIDIA GPU 메타데이터 추가, EFA 메타데이터 29→302개 타입 확대, Go 1.26.11) 반영 ([원문](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.2))
- 2026-W47: 매칭 문서 없음 — AWS Nitro Sandboxes 출시: Nitro 하이퍼바이저가 관리하는 경량 VM으로 Amazon EKS Pod·ECS Task·VM(내부에서 실행되는 AI 에이전트 포함)을 하드웨어 수준에서 격리 ([원문](https://aws.amazon.com/about-aws/whats-new/2026/11/nitro-sandboxes-eks-ecs-ec2/))
- 2026-W47: [security/03-pod-security-standards.md](../security/03-pod-security-standards.md) — AWS Batch on Amazon EKS의 Linux capabilities·seccomp 프로파일·Pod 수준 설정 등 Kubernetes security context 지원 추가(Pod Security Standards restricted 프로파일을 강제하는 클러스터에서 실행 가능) 반영 ([원문](https://aws.amazon.com/about-aws/whats-new/2026/11/aws-batch-eks-security-context/))
- 2026-W47: 매칭 문서 없음 — PostgreSQL 오퍼레이터 CloudNativePG, CNCF 인큐베이팅 프로젝트 승격 ([원문](https://www.cncf.io/blog/2026/11/10/cloudnativepg-becomes-a-cncf-incubating-project/))
- 2026-W47: 매칭 문서 없음 — Ray 워크로드용 Kubernetes 오퍼레이터 KubeRay, CNCF 기부 발표 ([원문](https://www.cncf.io/blog/2026/11/10/donating-kuberay-to-cncf/))
- 2026-W46: [gitops/argocd/README.md](../gitops/argocd/README.md) — Argo CD v3.6.0 정식(GA) 릴리스(ApplicationSet progressive sync 메트릭·조건, Dex 스토리지·TLS 설정 구성 등)와 2026-11-04 뒤이어 공개된 버그 수정 패치 v3.6.1 반영 ([원문](https://github.com/argoproj/argo-cd/releases/tag/v3.6.0))
- 2026-W46: [gitops/argocd/README.md](../gitops/argocd/README.md) — Argo CD v3.5.7/v3.4.13/v3.3.19 버그 수정 패치 릴리스 반영 ([원문](https://github.com/argoproj/argo-cd/releases/tag/v3.5.7))
- 2026-W46: [eks/13-eks-capabilities.md](../eks/13-eks-capabilities.md) · [gitops/argocd/README.md](../gitops/argocd/README.md) — EKS Capability for Argo CD의 Argo CD Notifications 지원(Slack·Amazon SQS·EventBridge 등 16개 서비스, IAM Capability Role 인증과 Secrets Manager 자격 증명 참조) 반영 ([원문](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-eks-argo-cd-notifications/))
- 2026-W46: [observability/metrics/01-prometheus.md](../observability/metrics/01-prometheus.md) — Prometheus 3.16.0 릴리스(smoothed/anchored 벡터 셀렉터 stable 승격, 실험적 쿼리 비용 추정·실행 제한, 실험적 `integral()` 함수, Agent 모드 metadata WAL records) 반영 ([원문](https://github.com/prometheus/prometheus/releases/tag/v3.16.0))
- 2026-W46: [networking/cilium/README.md](../networking/cilium/README.md) — Cilium 1.21.0-pre.4 프리릴리스(BGP unnumbered 피어링, BPF masquerading 기본 활성화, Gateway API 프런트엔드 mTLS·리스너 TLS 버전 옵션, multi-pool Resource IPAM, Gateway API Inference Extension) 반영 ([원문](https://github.com/cilium/cilium/releases/tag/v1.21.0-pre.4))
- 2026-W46: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.38.0-beta.0 프리릴리스(v1.38 첫 베타, GA는 2026-12-16 목표) 반영 ([원문](https://github.com/kubernetes/kubernetes/releases/tag/v1.38.0-beta.0))
- 2026-W45: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.37.2/v1.36.6/v1.35.10/v1.34.13 패치 릴리스(유출된 eMudhra 중간 CA 인증서를 신뢰하지 않는 Go 1.26.10, v1.34.13은 2026-10-27 지원 종료(EOL)된 1.34 라인의 마지막 패치) 반영 ([원문](https://github.com/kubernetes/kubernetes/releases/tag/v1.37.2))
- 2026-W45: [service-mesh/istio/README.md](../service-mesh/istio/README.md) — Istio 1.32.0-rc.0/rc.1 release candidate 공개(문서에는 이후 GA 검토로 1.32.0 RC 과정이 이미 반영됨) ([원문](https://github.com/istio/istio/releases/tag/1.32.0-rc.0))
- 2026-W45: [service-mesh/linkerd/README.md](../service-mesh/linkerd/README.md) — Linkerd edge-26.10.2 릴리스(GOAWAY 방지를 위한 policy 컨트롤러 gRPC HTTP/2 연결 윈도우 확대, tap API 서버 클라이언트 TLS 수정, proxy v2.372.0, Go 1.26.9, proxy-init v2.4.11·CNI 플러그인 v1.7.1) 반영 ([원문](https://github.com/linkerd/linkerd2/releases/tag/edge-26.10.2))
- 2026-W45: 매칭 문서 없음 — Workload Conformance Working Group 발족(Kubernetes 워크로드의 런타임 동작에 대한 공통 표준 수립), Kubernetes 블로그 ([원문](https://kubernetes.io/blog/2026/10/27/announcing-workload-conformance-wg/))
- 2026-W45: 매칭 문서 없음 — AI Conformance가 Working Group에서 SIG Architecture 하위 프로젝트로 이동, Kubernetes 블로그 스포트라이트 ([원문](https://kubernetes.io/blog/2026/10/29/sig-arch-ai-conformance-2026/))
- 2026-W44: [service-mesh/istio/README.md](../service-mesh/istio/README.md) — Istio 1.31.3/1.30.7/1.29.10 보안 패치 릴리스(ISTIO-SECURITY-2026-008, CVE-2026-111943: 유출된 eMudhra 중간 CA 인증서 신뢰 제거, 1.29.10은 지원 종료 후 예외 릴리스) 반영 ([원문](https://istio.io/latest/news/security/istio-security-2026-008/))
- 2026-W44: [networking/cilium/README.md](../networking/cilium/README.md) — Cilium 1.20.4/1.19.10/1.18.16 긴급(out-of-band) 보안 패치 릴리스(CVE-2026-111943, 유출된 eMudhra 중간 CA 인증서를 더 이상 신뢰하지 않는 Go 1.26.10 적용) 반영 ([원문](https://github.com/cilium/cilium/releases/tag/v1.20.4))
- 2026-W44: [gitops/argocd/README.md](../gitops/argocd/README.md) — Argo CD v3.5.6/v3.4.12/v3.3.17 버그 수정 패치 릴리스와 유출된 eMudhra CA 인증서 신뢰를 제거하는 보안 수정이 포함된 v3.3.18 반영 ([원문](https://github.com/argoproj/argo-cd/releases/tag/v3.3.18))
- 2026-W44: [gitops/argocd/README.md](../gitops/argocd/README.md) — Argo CD v3.6.0-rc4 release candidate 공개 반영 ([원문](https://github.com/argoproj/argo-cd/releases/tag/v3.6.0-rc4))
- 2026-W44: [autoscaling/02-karpenter.md](../autoscaling/02-karpenter.md) — Karpenter v1.15.1 패치와 v1.14.2/v1.14.3/v1.9.3 LTS 패치 릴리스(버그 수정, 전 라인이 유출된 eMudhra 중간 CA 인증서를 신뢰하지 않는 Go 1.26.10으로 이동) 반영 ([원문](https://github.com/aws/karpenter-provider-aws/releases/tag/v1.15.1))
- 2026-W44: [observability/tracing/03-opentelemetry.md](../observability/tracing/03-opentelemetry.md) — OpenTelemetry Collector에서 AI 에이전트 텔레메트리를 필터링·축소하는 CNCF 블로그 가이드 반영 ([원문](https://www.cncf.io/blog/2026/10/22/filtering-and-reducing-ai-agent-telemetry-with-the-opentelemetry-collector/))
- 2026-W44: 매칭 문서 없음 — Amazon EMR on EKS의 EMR 요금(vCPU-시간당·GB-시간당) 30% 인하, 기본 EKS 요금은 변동 없음 ([원문](https://aws.amazon.com/about-aws/whats-new/2026/10/emr-eks-reduces-emr-charge-30-percent/))
- 2026-W44: 매칭 문서 없음 — AI 워크로드가 Kubernetes 오토스케일링을 바꾸는 방식, CNCF 블로그 ([원문](https://www.cncf.io/blog/2026/10/19/how-ai-workloads-are-reshaping-kubernetes-autoscaling/))
- 2026-W43: [service-mesh/istio/README.md](../service-mesh/istio/README.md) — Istio 1.31.2/1.30.6/1.29.9 패치 릴리스 공개(ISTIO-SECURITY-2026-007 보안 패치 포함, 문서에는 기존 검토로 이미 반영됨) ([원문](https://istio.io/news/releases/1.31.x/announcing-1.31.2/))
- 2026-W43: [networking/cilium/README.md](../networking/cilium/README.md) — Cilium 1.20.3/1.19.9/1.18.15 패치 릴리스(conntrack GC, `nodeSelector` CNP 처리 등 버그 수정) 반영 ([원문](https://github.com/cilium/cilium/releases/tag/v1.20.3))
- 2026-W43: [gitops/argocd/README.md](../gitops/argocd/README.md) — Argo CD v3.5.5/v3.4.11/v3.3.16 버그 수정 패치 릴리스 반영 ([원문](https://github.com/argoproj/argo-cd/releases/tag/v3.5.5))
- 2026-W43: [gitops/argocd/README.md](../gitops/argocd/README.md) — Argo CD v3.6.0-rc3 release candidate 공개 반영 ([원문](https://github.com/argoproj/argo-cd/releases/tag/v3.6.0-rc3))
- 2026-W43: [security/14-waf-edge-api-security.md](../security/14-waf-edge-api-security.md) — CloudFront VPC origin의 dual-stack(IPv6) 지원 발표 반영 ([원문](https://aws.amazon.com/about-aws/whats-new/2026/10/cloudfront-vpc-origin-dualstack/))
- 2026-W43: [blockchain/01-fundamentals.md](../blockchain/01-fundamentals.md) — Blockchain Snapshots on AWS 출시(Ethereum·Solana 노드 부트스트랩용 무료 사전 동기화 스냅샷) 반영 ([원문](https://aws.amazon.com/about-aws/whats-new/2026/10/blockchain-snapshots-node-bootstrapping/))
- 2026-W43: [security/01-kyverno-policy-management.md](../security/01-kyverno-policy-management.md) — Nirmata Runtime for Kyverno(eBPF·LSM 기반 커널 수준 런타임 정책 적용) CNCF 블로그 소개 반영 ([원문](https://www.cncf.io/blog/2026/10/15/extending-kubernetes-policy-enforcement-to-runtime-security-for-ai-workloads/))
- 2026-W43: [observability/tracing/03-opentelemetry.md](../observability/tracing/03-opentelemetry.md) — 소프트웨어 탄소 집약도(SCI)를 OpenTelemetry semantic convention으로 다루자는 CNCF 블로그 제안 반영 ([원문](https://www.cncf.io/blog/2026/10/15/carbon-as-a-first-class-signal-bringing-software-carbon-intensity-to-opentelemetry/))
- 2026-W43: 매칭 문서 없음 — Kueue가 관리하는 Job의 admission 상태를 Headlamp로 추적하기, Kubernetes 블로그 ([원문](https://kubernetes.io/blog/2026/10/14/tracing-kueue-admission-with-headlamp/))
- 2026-W42: [autoscaling/02-karpenter.md](../autoscaling/02-karpenter.md) — Karpenter v1.15.0 릴리스(노드 복구의 자발적 중단 전환·재부팅 복구, KubeletConfiguration CEL 지원, DRA 지원 확대 등) 반영
- 2026-W42: [gitops/argocd/README.md](../gitops/argocd/README.md) — Argo CD v3.5.4/v3.4.10/v3.3.15 보안 패치 릴리스(repo-server 명령 실행 등 CRITICAL 4건, CVE-2026-77459 포함) 반영
- 2026-W42: [kernel/01-container-primitives.md](../kernel/01-container-primitives.md) — Kubernetes 블로그의 cgroup v1 지원 중단 현황(v1.35부터 `failCgroupV1` 기본 `true`) 반영
- 2026-W42: 매칭 문서 없음 — NVMe SSD 기반 Node Swap(v1.34 GA)으로 Kubernetes 워크로드 밀도 높이기, Kubernetes 블로그 ([원문](https://kubernetes.io/blog/2026/10/05/scaling-kubernetes-workloads-with-node-swap/))
- 2026-W42: 매칭 문서 없음 — Meshery, CNCF 인큐베이팅 프로젝트 승격 ([원문](https://www.cncf.io/blog/2026/10/07/meshery-becomes-a-cncf-incubating-project/))
- 2026-W42: 매칭 문서 없음 — AWS Batch, Amazon EKS access entry 인증 지원 ([원문](https://aws.amazon.com/about-aws/whats-new/2026/10/aws-batch-access-entries/))
- 2026-W41: [eks/08-eks-upgrades.md](../eks/08-eks-upgrades.md) — Amazon EKS·EKS Distro의 Kubernetes 1.37 지원(Metrics API GA, DRA 디바이스 taint GA, HPA scale-to-zero 베타) 반영
- 2026-W41: [gitops/argocd/README.md](../gitops/argocd/README.md) — Argo CD 4.0 비저닝 시작 및 ArgoCon North America 2026 소식 반영
- 2026-W41: [observability/tracing/03-opentelemetry.md](../observability/tracing/03-opentelemetry.md) — Atlassian의 OTel·Kafka·Flink 기반 사고 감지 재구축 사례(CNCF 블로그) 반영
- 2026-W41: 매칭 문서 없음 — Amazon ECS, VPC Lattice 블루/그린·선형·카나리 배포 지원 ([원문](https://aws.amazon.com/about-aws/whats-new/2026/10/amazon-ecs-vpc-lattice-blue-green-deployments))
- 2026-W41: 매칭 문서 없음 — Amazon Managed Grafana, Grafana 13.2 워크스페이스 생성 지원 ([원문](https://aws.amazon.com/about-aws/whats-new/2026/09/amazon-managed-grafana-now-supports-creating-grafana-13-2-workspaces))
- 2026-W41: 매칭 문서 없음 — Grafana Tempo 3.1 릴리스(Kafka 신기능, TraceQL 메트릭 개선, 트레이스 레드액션 등) ([원문](https://grafana.com/blog/tempo-3-1-release-all-the-latest-features))
- 2026-W41: 매칭 문서 없음 — 게이트가 아닌 가드레일: 플랫폼 팀의 정책 다시 생각하기, CNCF 블로그 ([원문](https://www.cncf.io/blog/2026/10/01/guardrails-not-gates-rethinking-policy-in-platform-teams/))
- 2026-W40: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.37.1/v1.36.5/v1.35.9/v1.34.12 패치 릴리스 및 v1.37 PVC `Unused` 조건(베타) 블로그 반영
- 2026-W40: [service-mesh/istio/README.md](../service-mesh/istio/README.md) — Istio 1.31.1/1.30.5/1.29.8 패치 릴리스(BackendTLSPolicy fail-open 보안 수정 GHSA-qm8v-g4f9-qhjx 포함) 반영
- 2026-W40: [eks/04-eks-storage-part1.md](../eks/04-eks-storage-part1.md) — EFS CSI 드라이버 마운트 옵션 주입 취약점 CVE-2026-6437(v3.0.1에서 수정) 반영
- 2026-W40: [ai-ml/08-llm-gateway.md](../ai-ml/08-llm-gateway.md) — Amazon SageMaker HyperPod Inference Gateway 출시(EKS 관리형 add-on, GPU 인지 라우팅) 반영
- 2026-W40: 매칭 문서 없음 — Amazon EMR on EKS, IPv6 EKS 클러스터 지원 ([원문](https://aws.amazon.com/about-aws/whats-new/2026/09/amazon-emr-eks-ipv6-support))
- 2026-W40: 매칭 문서 없음 — Amazon EMR on EKS, Spark Connect 대화형 워크로드 지원 ([원문](https://aws.amazon.com/about-aws/whats-new/2026/09/emr-eks-spark-connect-interactive/))
- 2026-W40: 매칭 문서 없음 — Amazon CloudWatch Omni 정식 출시(AI 기반 관측성 경험, OpenTelemetry 통합) ([원문](https://aws.amazon.com/about-aws/whats-new/2026/09/amazon-cloudwatch-omni-ai/))
- 2026-W39: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.37 기능 심층 소개 3건(Memory QoS Beta, 파드 수준 리소스 매니저 Beta, emptyDir 권한·바인드 마운트 옵션) 반영
- 2026-W39: [networking/cilium/README.md](../networking/cilium/README.md) — Cilium 1.20.2/1.19.8/1.18.14 패치 릴리스 및 CNCF 블로그 1.20 기능 정리 글 반영
- 2026-W39: [gitops/argocd/README.md](../gitops/argocd/README.md) — Argo CD v3.5.3/v3.4.9 패치 릴리스 및 v3.6.0-rc1 반영
- 2026-W39: 매칭 문서 없음 — Kubernetes CSI Changed Block Tracking(CBT) API Beta 승격과 Alpha 대비 차이점, Kubernetes 블로그 ([원문](https://kubernetes.io/blog/2026/09/14/csi-changed-block-tracking-beta/))
- 2026-W39: 매칭 문서 없음 — AWS Resilience Hub 신규 기능 3종(네임스페이스 내 EKS 레이블 기반 서비스 리소스 검색 등) ([원문](https://aws.amazon.com/about-aws/whats-new/2026/09/resilience-hub-eks-dependency-policy/))
- 2026-W38: [core/08-scheduling-preemption-eviction.md](../core/08-scheduling-preemption-eviction.md) — Kubernetes v1.37 인플레이스 파드 리사이즈용 스케줄러 선점(Alpha)과 워크로드 인지 스케줄링(Workload/PodGroup Beta, CompositePodGroup API) 반영
- 2026-W38: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.37 노드 라이프사이클 컨디션(drain·유지 관리·graceful shutdown 표준 컨디션 5종) 반영
- 2026-W38: [observability/metrics/01-prometheus.md](../observability/metrics/01-prometheus.md) — Kubernetes v1.37 컴포넌트 메트릭의 Prometheus 네이티브 히스토그램 Beta(기본 활성화) 반영
- 2026-W38: [networking/cilium/README.md](../networking/cilium/README.md) — Cilium 1.21.0-pre.2 프리릴리스(Gateway API 세션 퍼시스턴스, AWS 관리형 prefix list, BPF 마스커레이딩 기본화) 반영
- 2026-W38: 매칭 문서 없음 — Karmada, CNCF 졸업(graduated) 프로젝트 승격 ([원문](https://www.cncf.io/announcements/2026/09/07/cloud-native-computing-foundation-announces-karmada-graduation/))
- 2026-W38: 매칭 문서 없음 — Kubernetes 재해 복구: 재현 가능한 3가지 장애 시나리오 가이드, CNCF 블로그 ([원문](https://www.cncf.io/blog/2026/09/10/kubernetes-disaster-recovery-guidance-from-three-reproducible-failure-scenarios/))
- 2026-W38: 매칭 문서 없음 — AWS Private CA EKS 애드온과 Connector for AD, AWS GovCloud(US) 제공 시작 ([원문](https://aws.amazon.com/about-aws/whats-new/2026/09/private-ca-eks-addon-ad-govcloud/))
- 2026-W36: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.37 "Garhwal" 정식 릴리스(파드 인증서/ClusterTrustBundle Stable, Metrics API GA, kube-dns·IPVS 모드 사용 중단 등) 반영
- 2026-W36: [service-mesh/istio/README.md](../service-mesh/istio/README.md) — Istio 1.30.4/1.29.7 보안 패치 릴리스(ISTIO-SECURITY-2026-006, Envoy CVE 13건) 반영
- 2026-W36: [gitops/argocd/README.md](../gitops/argocd/README.md) — ArgoCD v3.5.2/v3.4.8 패치 릴리스 반영
- 2026-W36: [service-mesh/linkerd/README.md](../service-mesh/linkerd/README.md) — Linkerd edge-26.8.4(TLSRoute API 버전 협상 등) 반영
- 2026-W36: 매칭 문서 없음 — Amazon EKS, 클러스터당 최대 10개의 외부 OIDC 자격 증명 공급자 연결 지원 ([원문](https://aws.amazon.com/about-aws/whats-new/2026/08/amazon-eks-multiple-oidc-providers))
- 2026-W36: 매칭 문서 없음 — Kubernetes GPU 워크로드를 위한 예측형(predictive) 오토스케일링, CNCF 블로그 ([원문](https://www.cncf.io/blog/2026/08/28/scale-before-the-spike-predictive-autoscaling-for-gpu-workloads-on-kubernetes/))
- 2026-W36: 매칭 문서 없음 — Kubernetes 위에 AI 팩토리 구축하기, CNCF 블로그 ([원문](https://www.cncf.io/blog/2026/08/27/building-an-ai-factory-on-kubernetes/))
- 2026-W35: [gitops/argocd/README.md](../gitops/argocd/README.md) — Amazon EKS 관리형 Argo CD 기능의 `argocd-cm` ConfigMap 기반 사용자 지정 구성 지원 반영
- 2026-W35: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.36.4/v1.35.8/v1.34.11 패치 릴리스 및 v1.37.0-rc.1 반영
- 2026-W35: [networking/cilium/README.md](../networking/cilium/README.md) — Cilium 1.20.1/1.19.7/1.18.13 패치 릴리스 반영
- 2026-W35: [autoscaling/02-karpenter.md](../autoscaling/02-karpenter.md) — Karpenter v1.14.1 패치 릴리스 반영
- 2026-W35: [service-mesh/istio/README.md](../service-mesh/istio/README.md) — Istio 1.31.0-rc.0 릴리스(1.31 RC 단계 진입) 반영
- 2026-W35: [observability/tracing/03-opentelemetry.md](../observability/tracing/03-opentelemetry.md) — 느린 SQL 쿼리를 OTel 스팬 파생 메트릭으로 정제하는 CNCF 블로그 가이드 반영
- 2026-W35: 매칭 문서 없음 — Amazon EKS, 클러스터 인증 기관(CA) 로테이션 및 자동 수명 주기 관리 지원 ([원문](https://aws.amazon.com/about-aws/whats-new/2026/08/amazon-eks-certificate-authority-ca-rotation-automated-lifecycle-management))
- 2026-W35: 매칭 문서 없음 — Kubeflow, CNCF 졸업(graduated) 프로젝트 승격 ([원문](https://www.cncf.io/announcements/2026/08/17/cncf-announces-kubeflows-graduation-solidifying-the-standard-for-cloud-native-ai-operations/))
- 2026-W34: [gitops/argocd/README.md](../gitops/argocd/README.md) — ArgoCD v3.5.0 정식 릴리스 및 v3.5.1/v3.4.7/v3.3.14 패치 릴리스 반영
- 2026-W34: [service-mesh/istio/README.md](../service-mesh/istio/README.md) — Istio 1.31.0-beta.1 릴리스(1.31 베타 단계 진입) 반영
- 2026-W34: [service-mesh/linkerd/README.md](../service-mesh/linkerd/README.md) — Linkerd edge-26.8.2(Gateway API 1.5.1 지원, 테스트 최대 k8s 1.36) 반영
- 2026-W34: 매칭 문서 없음 — Amazon EKS, Kubernetes 컨트롤 플레인 구성 파라미터(스케줄러/컨트롤러 매니저/API 서버 튜닝) 지원 ([원문](https://aws.amazon.com/about-aws/whats-new/2026/08/amazon-eks-control-plane-configuration-parameters))
- 2026-W34: 매칭 문서 없음 — Cloud Native Buildpacks, CNCF 졸업(graduated) 프로젝트 승격 ([원문](https://www.cncf.io/announcements/2026/08/11/cncf-announces-graduation-of-cloud-native-buildpacks-advancing-the-standard-for-container-builds/))
- 2026-W34: 매칭 문서 없음 — KubeCon + CloudNativeCon North America 2026 일정 공개, AI Inference + Agentic 트랙 신설 ([원문](https://www.cncf.io/announcements/2026/08/10/cncf-reveals-kubecon-cloudnativecon-north-america-2026-schedule-adds-new-ai-inference-agentic-track/))
- 2026-W34: 매칭 문서 없음 — Kubernetes YAML을 KYAML로 예쁘게 출력하기, Kubernetes 블로그 ([원문](https://kubernetes.io/blog/2026/08/11/how-to-pretty-print-kubernetes-yaml-as-kyaml/))
- 2026-W33: [networking/04-gateway-api.md](../networking/04-gateway-api.md) — Gateway API v1.6(TCPRoute/UDPRoute Standard v1 승격, 채널별 deprecated API 제공 여부 변경) 반영
- 2026-W33: [gitops/argocd/README.md](../gitops/argocd/README.md) — ArgoCD v3.5.0 GA(Helm 4 마이그레이션, 소스 무결성 검증 알파, ApplicationSet 개선) 반영
- 2026-W33: [networking/cilium/README.md](../networking/cilium/README.md) — Cilium 1.20.0 GA(Gateway API v1.6.1, KCNP, multi-pool IPAM 마이그레이션) 및 1.21.0-pre.0 반영
- 2026-W33: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.37 스니크 픽, 문서 프리즈 발효, v1.38.0-alpha.0 태그 반영
- 2026-W33: 매칭 문서 없음 — Amazon ECR, Docker push 이미지 레이어 최대 200GB 지원 ([원문](https://aws.amazon.com/about-aws/whats-new/2026/08/amazon-ecr-image-layers/))
- 2026-W33: 매칭 문서 없음 — K8gb, CNCF 인큐베이팅 프로젝트 승격 ([원문](https://www.cncf.io/announcements/2026/08/05/k8gb-becomes-a-cncf-incubating-project/))
- 2026-W33: 매칭 문서 없음 — OpenCost 1.121.0, Kubernetes 추론(inference) 비용 추적 기능 추가 ([원문](https://www.cncf.io/blog/2026/08/05/opencost-1-121-0-first-of-a-kind-kubernetes-inference-cost-tracking/))
- 2026-W33: 매칭 문서 없음 — Kubernetes DRA가 HAMi를 대체할까?, CNCF 블로그 ([원문](https://www.cncf.io/blog/2026/08/07/does-kubernetes-dra-replace-hami/))
- 2026-W31: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.36.3/v1.35.7/v1.34.10 패치 릴리스 및 v1.37 코드 프리즈 발효 반영
- 2026-W31: [eks-auto-mode/README.md](../eks-auto-mode/README.md) — EKS Auto Mode 노드 풀의 EFA·EC2 배치 그룹 지원 반영
- 2026-W31: [autoscaling/02-karpenter.md](../autoscaling/02-karpenter.md) — Karpenter 노드 풀의 EFA·EC2 배치 그룹 지원 반영
- 2026-W31: [observability/metrics/01-prometheus.md](../observability/metrics/01-prometheus.md) — AMP 워크스페이스 한도 상향(활성 시계열 15억 개, 규칙 20만 개) 반영
- 2026-W31: [observability/tracing/03-opentelemetry.md](../observability/tracing/03-opentelemetry.md) — OpenTelemetry CNCF 졸업(graduation) 반영
- 2026-W31: [networking/calico/README.md](../networking/calico/README.md) — Tigera의 Calico for VMs on Kubernetes 출시(eBPF 기반 VM+컨테이너 통합 네트워킹) 반영
- 2026-W31: [networking/cilium/README.md](../networking/cilium/README.md) — Cilium 1.20.0-rc.1 릴리스 후보 반영
- 2026-W31: 매칭 문서 없음 — Confidential Containers, CNCF 인큐베이팅 프로젝트 승격 ([원문](https://www.cncf.io/blog/2026/07/22/confidential-containers-becomes-a-cncf-incubating-project/))
- 2026-W31: 매칭 문서 없음 — Kubernetes CSI 드라이버 경로 순회(path traversal) CVE 2건 (CVE-2026-3864 NFS / CVE-2026-3865 SMB; csi-driver-nfs v4.13.1, csi-driver-smb v1.20.1에서 수정) ([원문](https://www.sentinelone.com/blog/mount-here-read-there-twin-path-traversal-cves-in-kubernetes-storage/))
- 2026-W30: [networking/cilium/README.md](../networking/cilium/README.md) — Cilium 1.19.6/1.18.12/1.17.18 패치 릴리스 및 CVE-2026-56743(ipBlock NetworkPolicy 이슈) 반영
- 2026-W30: [service-mesh/istio/README.md](../service-mesh/istio/README.md) — Istio 1.30.3/1.29.6 패치 릴리스 반영
- 2026-W30: [service-mesh/linkerd/README.md](../service-mesh/linkerd/README.md) — Linkerd edge-26.7.1(미정의 서비스 포트 요청 차단, breaking) 반영
- 2026-W30: [eks-auto-mode/README.md](../eks-auto-mode/README.md) — EKS Auto Mode의 ARC zonal shift/autoshift 지원 반영
- 2026-W30: [ops/15-zonal-operations-guide.md](../ops/15-zonal-operations-guide.md) — EKS Auto Mode의 ARC zonal shift 지원 반영
- 2026-W30: [autoscaling/02-karpenter.md](../autoscaling/02-karpenter.md) — Karpenter 구버전 라인의 패치 릴리스(v1.3.8~v1.11.3) 반영
- 2026-W30: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — Kubernetes v1.37.0-beta.0 및 v1.37 릴리스 일정 반영
- 2026-W30: [gitops/argocd/README.md](../gitops/argocd/README.md) — ArgoCon Japan 2026과 Argo CD 3.5 로드맵 공유 예정 소식 반영
- 2026-W30: [observability/metrics/01-prometheus.md](../observability/metrics/01-prometheus.md) — Kubernetes 블로그의 커스텀 메트릭 익스포터 작성 가이드 반영
- 2026-W30: 매칭 문서 없음 — HAMi, CNCF 인큐베이팅 프로젝트로 승격 ([원문](https://www.cncf.io/blog/2026/07/15/hami-becomes-a-cncf-incubating-project/))
- 2026-W30: 매칭 문서 없음 — Kubernetes에서 vLLM으로 셀프 호스팅 LLM 운영하기, CNCF 블로그 ([원문](https://www.cncf.io/blog/2026/07/16/running-a-self-hosted-llm-in-kubernetes-with-vllm/))
- 2026-W29: [security/10-cert-manager.md](../security/10-cert-manager.md) — ACM의 ACME 프로토콜 지원(cert-manager에서 ACM 퍼블릭 인증서 발급 가능) 반영
- 2026-W29: [observability/tracing/03-opentelemetry.md](../observability/tracing/03-opentelemetry.md) — NGINX + OpenTelemetry 기반 AI 에이전트 네트워크 경계 관측 패턴 반영
- 2026-W29: 매칭 문서 없음 — AI 네이티브 워크로드를 위한 플랫폼 엔지니어링의 진화, CNCF 블로그 ([원문](https://www.cncf.io/blog/2026/07/06/evolving-platform-engineering-for-ai-native-workloads/))
- 2026-07-11: [core/01-cluster-architecture.md](../core/01-cluster-architecture.md) — etcd v3.7.0 릴리스(RangeStream 등) 반영
- 2026-07-11: [eks-auto-mode/06-cost-management.md](../eks-auto-mode/06-cost-management.md) — EKS Auto Mode GPU 관리 요금 최대 60% 인하 반영
- 2026-07-11: [autoscaling/02-karpenter.md](../autoscaling/02-karpenter.md) — Karpenter v1.14.0 릴리스(CapacityBuffers API 등) 반영
- 2026-07-11: [observability/metrics/04-cloudwatch-metrics.md](../observability/metrics/04-cloudwatch-metrics.md) — CloudWatch Application Signals Service Events 반영
- 2026-07-11: [gitops/argocd/README.md](../gitops/argocd/README.md) — ArgoCD v3.4.5 패치 릴리스 반영
- 2026-07-11: 매칭 문서 없음 — ingress-nginx 컨트롤러 은퇴(2026년 3월) 이후 대응 가이드, CNCF 블로그 ([원문](https://www.cncf.io/blog/2026/07/09/navigating-the-ingress-nginx-retirement/))
- 2026-07-11: 매칭 문서 없음 — CNCF 클라우드 네이티브 AI 데이터 스토리지 백서 공개 ([원문](https://www.cncf.io/report-whitepaper/2026/07/08/the-cncf-data-storage-in-cloud-native-ai-white-paper/))
- 2026-07-11: 매칭 문서 없음 — Amazon EMR on EKS, Apache Spark 트러블슈팅 에이전트 지원 ([원문](https://aws.amazon.com/about-aws/whats-new/2026/07/amazon-emr-eks-spark-troubleshooting/))
- 2026-07-11: 매칭 문서 없음 — AWS Systems Manager 하이브리드/멀티클라우드 노드 요금제 개편(Advanced Instances Tier 폐지) ([원문](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-systems-manager-multicloud-vm/))

</details>
