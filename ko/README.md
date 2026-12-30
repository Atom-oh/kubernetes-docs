> [English Version](https://www.atomai.click/kubernetes-docs/en/)

# Cloud Native Operations 교육 컨텐츠
[![GitBook](https://img.shields.io/static/v1?message=Documented%20on%20GitBook&logo=gitbook&logoColor=ffffff&label=%20&labelColor=5c5c5c&color=3F89A1)](https://www.gitbook.com/preview?utm_source=gitbook_readme_badge&utm_medium=organic&utm_campaign=preview_documentation&utm_content=link)

이 저장소는 Linux와 컨테이너 기초부터 Kubernetes와 Amazon EKS, 네트워킹, 서비스 메시, 스토리지, 데이터베이스, 데이터 파이프라인, AI/ML, 그리고 보안·운영까지 클라우드 전반을 아우르는 종합 가이드북입니다. 학습 자료와 함께 실제 AWS 환경에서 측정한 벤치마크 데이터, 주제별 퀴즈와 실습 랩을 제공합니다.

## 학습 자료 및 퀴즈

이 교육 컨텐츠는 학습 자료와 함께 각 주제에 대한 퀴즈를 제공합니다. 퀴즈를 통해 학습한 내용을 테스트하고 강화할 수 있습니다. 각 퀴즈는 토글 형태로 답변을 가리는 방식으로 구성되어 있어, 먼저 문제를 풀어본 후 답변을 확인할 수 있습니다.

- [학습 자료 목차](#목차) - 주제별 학습 자료
- [퀴즈 모음](./quizzes/README.md) - 주제별 퀴즈
- [가이드북 로드맵](./roadmap.md) - 전체 학습 지도와 추천 학습 경로 | [퀴즈](./quizzes/roadmap-quiz.md)
- [LLM과 함께 읽기](./llm-guide.md) - llms.txt·문서 manifest·MCP로 필요한 자료를 검색하고 읽는 방법 | [퀴즈](./quizzes/llm-guide-quiz.md)

## 목차

### 소식
- [주간 소식](./news/README.md) - Kubernetes/EKS 생태계 최신 뉴스 다이제스트

### Linux & Container
1. [Linux 기초](./basics/01-linux-basics.md) | [퀴즈](./quizzes/basics/01-linux-basics-quiz.md) | [실습](./labs/basics/01-linux-basics-lab.md)
2. [Linux 운영 기술](./basics/02-linux-advanced.md) | [퀴즈](./quizzes/basics/02-linux-advanced-quiz.md) | [실습](./labs/basics/02-linux-advanced-lab.md)
3. [컨테이너 기술](./basics/03-container-technology.md) | [퀴즈](./quizzes/basics/03-container-technology-quiz.md) | [실습](./labs/basics/03-container-technology-lab.md)
4. [eBPF 기초와 실무 활용](./basics/05-ebpf-fundamentals.md) | [퀴즈](./quizzes/basics/05-ebpf-fundamentals-quiz.md)
5. [systemd 자동 실행과 파일 출처의 원리](./basics/07-systemd-autostart-file-origin.md) | [퀴즈](./quizzes/basics/07-systemd-autostart-file-origin-quiz.md) | [실습](./labs/basics/07-systemd-autostart-file-origin-lab.md)

### Linux 커널
1. [Linux 커널 개요](./kernel/README.md)
2. [cat으로 파일을 읽을 때 커널이 하는 일](./kernel/00-cat-system-calls.md) | [퀴즈](./quizzes/kernel/00-cat-system-calls-quiz.md)
3. [컨테이너를 지탱하는 커널 기능](./kernel/01-container-primitives.md) | [퀴즈](./quizzes/kernel/01-container-primitives-quiz.md)
4. [커널 네트워킹 스택](./kernel/02-network-stack.md) | [퀴즈](./quizzes/kernel/02-network-stack-quiz.md)
5. [EKS 노드 커널 튜닝](./kernel/03-eks-node-tuning.md) | [퀴즈](./quizzes/kernel/03-eks-node-tuning-quiz.md)
6. [커널 공유 컨테이너](./kernel/04-containers-share-kernel.md) | [퀴즈](./quizzes/kernel/04-containers-share-kernel-quiz.md)
7. [ConfigMap 볼륨 갱신과 파일 참조의 원리](./kernel/05-configmap-volume-file-reference.md) | [퀴즈](./quizzes/kernel/05-configmap-volume-file-reference-quiz.md) | [실습](./labs/kernel/05-configmap-volume-file-reference-lab.md)
8. [설치된 커널과 실행 중인 커널의 원리](./kernel/06-installed-vs-running-kernel.md) | [퀴즈](./quizzes/kernel/06-installed-vs-running-kernel-quiz.md) | [실습](./labs/kernel/06-installed-vs-running-kernel-lab.md)

### Kubernetes 핵심 개념
1. [Kubernetes 소개](./basics/04-kubernetes-introduction.md) | [퀴즈](./quizzes/basics/04-kubernetes-introduction-quiz.md)
2. [클러스터 아키텍처](./core/01-cluster-architecture.md) | [퀴즈](./quizzes/core/01-cluster-architecture-quiz.md)
3. [파드와 워크로드](./core/02-pods-and-workloads.md) | [퀴즈](./quizzes/core/02-pods-and-workloads-quiz.md)
4. [서비스와 네트워킹](./core/03-services-networking.md) | [퀴즈](./quizzes/core/03-services-networking-quiz.md)
5. [스토리지](./core/04-storage.md) | [퀴즈](./quizzes/core/04-storage-quiz.md)
6. [구성](./core/05-configuration-secrets.md) | [퀴즈](./quizzes/core/05-configuration-secrets-quiz.md)
7. [보안](./core/06-security.md) | [퀴즈](./quizzes/core/06-security-quiz.md)
8. [정책](./core/07-policies.md) | [퀴즈](./quizzes/core/07-policies-quiz.md)
9. [스케줄링, 선점 및 축출](./core/08-scheduling-preemption-eviction.md) | [퀴즈](./quizzes/core/08-scheduling-preemption-eviction-quiz.md) | [실습](./labs/core/08-scheduling-preemption-eviction-lab.md)
10. [클러스터 관리](./core/09-cluster-administration.md) | [퀴즈](./quizzes/core/09-cluster-administration-quiz.md)
11. [Windows in Kubernetes](./core/10-windows-in-kubernetes.md) | [퀴즈](./quizzes/core/10-windows-in-kubernetes-quiz.md)
12. [Kubernetes 확장](./core/11-extending-kubernetes.md) | [퀴즈](./quizzes/core/11-extending-kubernetes-quiz.md)
13. Custom Scheduler
   - [Part 1: Custom Scheduler 기초](./scheduling/01-custom-scheduler-part1.md) | [퀴즈](./quizzes/scheduling/02-custom-scheduler-part1-quiz.md)
   - [Part 2: 스케줄러 확장 및 프레임워크](./scheduling/02-custom-scheduler-part2.md) | [퀴즈](./quizzes/scheduling/02-custom-scheduler-part2-quiz.md)
   - [Part 3: 커스텀 스케줄러 구현 사례 및 모니터링](./scheduling/03-custom-scheduler-part3.md) | [퀴즈](./quizzes/scheduling/02-custom-scheduler-part3-quiz.md)
14. 오토스케일링
   - [KEDA](./autoscaling/01-keda.md) | [퀴즈](./quizzes/autoscaling/05-keda-quiz.md)
   - [Karpenter](./autoscaling/02-karpenter.md) | [퀴즈](./quizzes/autoscaling/06-karpenter-quiz.md)
   - [Knative](./autoscaling/03-knative.md) | [퀴즈](./quizzes/autoscaling/03-knative-quiz.md)
1. [CPU 목표 추적의 확장 기준을 측정으로 정하는 방법](./autoscaling/04-cpu-target-tracking-threshold.md) | [퀴즈](./quizzes/autoscaling/04-cpu-target-tracking-threshold-quiz.md)

### Amazon EKS
1. [EKS 소개](./eks/01-eks-introduction.md) | [퀴즈](./quizzes/eks/01-eks-introduction-quiz.md)
2. EKS 클러스터 생성
   - [Part 1: 사전 요구 사항](./eks/02-eks-cluster-creation-part1.md) | [퀴즈](./quizzes/eks/02-eks-cluster-creation-part1-quiz.md)
   - [Part 2: eksctl을 사용한 클러스터 생성](./eks/02-eks-cluster-creation-part2.md) | [퀴즈](./quizzes/eks/02-eks-cluster-creation-part2-quiz.md)
   - [Part 3: AWS Management Console 및 CLI를 사용한 클러스터 생성](./eks/02-eks-cluster-creation-part3.md) | [퀴즈](./quizzes/eks/02-eks-cluster-creation-part3-quiz.md)
   - [Part 4: Terraform 및 CDK를 사용한 클러스터 생성](./eks/02-eks-cluster-creation-part4.md) | [퀴즈](./quizzes/eks/02-eks-cluster-creation-part4-quiz.md)
   - [Part 5: 클러스터 액세스, 검증, 업그레이드 및 삭제](./eks/02-eks-cluster-creation-part5.md) | [퀴즈](./quizzes/eks/02-eks-cluster-creation-part5-quiz.md)
3. EKS 네트워킹
   - [Part 1: 기본 개념 및 VPC 구성](./eks/03-eks-networking-part1.md) | [퀴즈](./quizzes/eks/03-eks-networking-part1-quiz.md)
   - [Part 2: 서비스 및 로드 밸런싱, 네트워크 정책](./eks/03-eks-networking-part2.md) | [퀴즈](./quizzes/eks/03-eks-networking-part2-quiz.md)
   - [Part 3: 성능 최적화, 문제 해결, 고급 사용 사례](./eks/03-eks-networking-part3.md) | [퀴즈](./quizzes/eks/03-eks-networking-part3-quiz.md)
4. EKS 스토리지
   - [Part 1: 기본 개념, EBS, EFS](./eks/04-eks-storage-part1.md) | [퀴즈](./quizzes/eks/04-eks-storage-part1-quiz.md)
   - [Part 2: FSx for Lustre, S3, 스냅샷, 볼륨 확장, 성능 최적화](./eks/04-eks-storage-part2.md) | [퀴즈](./quizzes/eks/04-eks-storage-part2-quiz.md)
   - [Part 3: 모니터링, 문제 해결, 비용 최적화, 보안](./eks/04-eks-storage-part3.md) | [퀴즈](./quizzes/eks/04-eks-storage-part3-quiz.md)
5. [EKS 보안](./eks/05-eks-security.md) | [퀴즈](./quizzes/eks/05-eks-security-quiz.md)
   - [클러스터 접근 인증: IAM과 Access Entry](./eks/05-eks-security-cluster-access.md) | [퀴즈](./quizzes/eks/05-eks-security-cluster-access-quiz.md)
   - [IRSA와 OIDC Provider](./eks/05-eks-security-irsa-oidc.md) | [퀴즈](./quizzes/eks/05-eks-security-irsa-oidc-quiz.md)
   - [EKS Pod Identity](./eks/05-eks-security-pod-identity.md) | [퀴즈](./quizzes/eks/05-eks-security-pod-identity-quiz.md)
6. [EKS 모니터링 및 로깅](./eks/06-eks-monitoring-logging.md) | [퀴즈](./quizzes/eks/06-eks-monitoring-logging-quiz.md)
7. [EKS 비용 최적화](./eks/07-eks-cost-optimization.md) | [퀴즈](./quizzes/eks/07-eks-cost-optimization-quiz.md)
8. [EKS 업그레이드](./eks/08-eks-upgrades.md) | [퀴즈](./quizzes/eks/08-eks-upgrades-quiz.md)
9. [EKS 문제 해결](./eks/09-eks-troubleshooting.md) | [퀴즈](./quizzes/eks/09-eks-troubleshooting-quiz.md)
10. [EKS 복원력과 고가용성](./eks/10-eks-resiliency.md) | [퀴즈](./quizzes/eks/10-eks-resiliency-quiz.md)
11. [EKS 고급 디버깅](./eks/11-eks-advanced-debugging.md) | [퀴즈](./quizzes/eks/11-eks-advanced-debugging-quiz.md)
12. [Kubernetes 버전별 신규 기능과 로드맵](./eks/12-kubernetes-version-roadmap.md) | [퀴즈](./quizzes/eks/12-kubernetes-version-roadmap-quiz.md)
13. [EKS Capabilities: 관리형 Argo CD, kro, ACK](./eks/13-eks-capabilities.md) | [퀴즈](./quizzes/eks/13-eks-capabilities-quiz.md)

### EKS Hybrid Nodes
1. [EKS Hybrid Nodes 소개](./eks-hybrid-nodes/README.md)
2. [사전 요구 사항](./eks-hybrid-nodes/01-prerequisites.md) | [퀴즈](./quizzes/eks-hybrid-nodes/01-prerequisites-quiz.md)
3. [네트워크 구성](./eks-hybrid-nodes/02-network-configuration.md) | [퀴즈](./quizzes/eks-hybrid-nodes/02-network-configuration-quiz.md)
4. [인터넷 제한 환경 구성](./eks-hybrid-nodes/03-airgap-setup.md) | [퀴즈](./quizzes/eks-hybrid-nodes/03-airgap-setup-quiz.md)
5. [노드 부트스트랩](./eks-hybrid-nodes/04-node-bootstrap.md) | [퀴즈](./quizzes/eks-hybrid-nodes/04-node-bootstrap-quiz.md)
6. [GPU 서버 통합](./eks-hybrid-nodes/05-gpu-integration.md) | [퀴즈](./quizzes/eks-hybrid-nodes/05-gpu-integration-quiz.md)
7. [워크로드 배치 전략](./eks-hybrid-nodes/06-workload-placement.md) | [퀴즈](./quizzes/eks-hybrid-nodes/06-workload-placement-quiz.md)
8. [노드 라이프사이클 관리](./eks-hybrid-nodes/07-node-lifecycle.md) | [퀴즈](./quizzes/eks-hybrid-nodes/07-node-lifecycle-quiz.md)
9. [운영 및 유지보수](./eks-hybrid-nodes/08-operations.md) | [퀴즈](./quizzes/eks-hybrid-nodes/08-operations-quiz.md)
10. [베어메탈 서버 OS 설치](./eks-hybrid-nodes/09-bare-metal-os-setup.md) | [퀴즈](./quizzes/eks-hybrid-nodes/09-bare-metal-os-setup-quiz.md)
11. [Hybrid Nodes Gateway](./eks-hybrid-nodes/10-hybrid-nodes-gateway.md) | [퀴즈](./quizzes/eks-hybrid-nodes/10-hybrid-nodes-gateway-quiz.md)
12. [보안팀 관점의 망분리 검토](./eks-hybrid-nodes/11-network-separation-security.md) | [퀴즈](./quizzes/eks-hybrid-nodes/11-network-separation-security-quiz.md)
13. [SNAT 없는 Pod 연결과 PrivateLink 검증](./eks-hybrid-nodes/12-connectivity-validation.md) | [퀴즈](./quizzes/eks-hybrid-nodes/12-connectivity-validation-quiz.md)

### EKS Auto Mode
1. [EKS Auto Mode 소개](./eks-auto-mode/README.md)
2. [Auto Mode 시작하기](./eks-auto-mode/01-getting-started.md) | [퀴즈](./quizzes/eks-auto-mode/01-getting-started-quiz.md)
3. [NodePool 구성](./eks-auto-mode/02-nodepool-configuration.md) | [퀴즈](./quizzes/eks-auto-mode/02-nodepool-configuration-quiz.md)
4. [스케일링 동작](./eks-auto-mode/03-scaling-behavior.md) | [퀴즈](./quizzes/eks-auto-mode/03-scaling-behavior-quiz.md)
5. [Spot 인스턴스 전략](./eks-auto-mode/04-spot-strategies.md) | [퀴즈](./quizzes/eks-auto-mode/04-spot-strategies-quiz.md)
6. [운영 및 관리](./eks-auto-mode/05-operations.md) | [퀴즈](./quizzes/eks-auto-mode/05-operations-quiz.md)
7. [비용 관리](./eks-auto-mode/06-cost-management.md) | [퀴즈](./quizzes/eks-auto-mode/06-cost-management-quiz.md)
8. [노드 생명주기](./eks-auto-mode/07-node-lifecycle.md) | [퀴즈](./quizzes/eks-auto-mode/07-node-lifecycle-quiz.md)
9. [워크로드별 최적화](./eks-auto-mode/08-workload-optimization.md) | [퀴즈](./quizzes/eks-auto-mode/08-workload-optimization-quiz.md)
10. [마이그레이션 가이드](./eks-auto-mode/09-migration-guide.md) | [퀴즈](./quizzes/eks-auto-mode/09-migration-guide-quiz.md)

### Networking

1. [처음부터 배우는 Linux 네트워크](./networking/beginner/README.md)
   - [1. Linux와 CLI](./networking/beginner/01-linux-cli.md) | [퀴즈](./quizzes/networking/beginner/01-linux-cli-quiz.md)
   - [2. 주소와 인터페이스](./networking/beginner/02-addressing-interfaces.md) | [퀴즈](./quizzes/networking/beginner/02-addressing-interfaces-quiz.md)
   - [3. 영구 네트워크 설정](./networking/beginner/03-persistent-configuration.md) | [퀴즈](./quizzes/networking/beginner/03-persistent-configuration-quiz.md)
   - [4. DNS와 연결 진단](./networking/beginner/04-dns-connectivity.md) | [퀴즈](./quizzes/networking/beginner/04-dns-connectivity-quiz.md)
   - [5. SSH 원격 접속](./networking/beginner/05-ssh-access.md) | [퀴즈](./quizzes/networking/beginner/05-ssh-access-quiz.md)
     - [SSH 키 교환과 호스트 키·사용자 키의 원리](./networking/beginner/05-ssh-access-key-principles.md) | [퀴즈](./quizzes/networking/beginner/05-ssh-access-key-principles-quiz.md) | [실습](./labs/networking/beginner/05-ssh-access-key-principles-lab.md)
   - [6. 방화벽과 호스트 보안](./networking/beginner/06-firewalls-host-security.md) | [퀴즈](./quizzes/networking/beginner/06-firewalls-host-security-quiz.md)
   - [7. 관측과 성능](./networking/beginner/07-monitoring-performance.md) | [퀴즈](./quizzes/networking/beginner/07-monitoring-performance-quiz.md)
   - [8. 종합 실습과 클라우드 연결](./networking/beginner/08-container-cloud-capstone.md) | [퀴즈](./quizzes/networking/beginner/08-container-cloud-capstone-quiz.md)
2. [네트워크 전문가 과정](./networking/expert/README.md)
   - [1. 프로토콜·구현 프로젝트](./networking/expert/01-protocol-projects.md) | [퀴즈](./quizzes/networking/expert/01-protocol-projects-quiz.md)
   - [2. 라우팅 정책과 장애 수렴](./networking/expert/02-routing-policy-convergence.md) | [퀴즈](./quizzes/networking/expert/02-routing-policy-convergence-quiz.md)
   - [3. 데이터센터 EVPN/VXLAN](./networking/expert/03-datacenter-evpn.md) | [퀴즈](./quizzes/networking/expert/03-datacenter-evpn-quiz.md)
   - [4. Linux 패킷 경로와 성능](./networking/expert/04-linux-performance.md) | [퀴즈](./quizzes/networking/expert/04-linux-performance-quiz.md)
   - [5. 클라우드·CNI 설계](./networking/expert/05-cloud-cni-design.md) | [퀴즈](./quizzes/networking/expert/05-cloud-cni-design-quiz.md)
   - [6. 자동화와 종합 평가](./networking/expert/06-automation-capstone.md) | [퀴즈](./quizzes/networking/expert/06-automation-capstone-quiz.md)
   - [7. WAN과 하이브리드 연결 설계](./networking/expert/07-wan-hybrid-connectivity.md) | [퀴즈](./quizzes/networking/expert/07-wan-hybrid-connectivity-quiz.md)
   - [8. CDN과 엣지 전송 설계](./networking/expert/08-cdn-edge-delivery.md) | [퀴즈](./quizzes/networking/expert/08-cdn-edge-delivery-quiz.md)
   - [9. 엣지 보안: WAF와 DDoS 방어](./networking/expert/09-edge-security-waf-ddos.md) | [퀴즈](./quizzes/networking/expert/09-edge-security-waf-ddos-quiz.md)
   - [10. L3 스위치와 L4 스위치: 포워딩 하드웨어와 로드 밸런싱](./networking/expert/10-l3-l4-switching-load-balancing.md) | [퀴즈](./quizzes/networking/expert/10-l3-l4-switching-load-balancing-quiz.md)
   - [11. WAF 규칙 엔지니어링: 규칙 해부, OWASP CRS, AWS WAF 튜닝](./networking/expert/11-waf-rule-engineering.md) | [퀴즈](./quizzes/networking/expert/11-waf-rule-engineering-quiz.md)
3. [Kubernetes 네트워킹 개요](./networking/README.md) | [퀴즈](./quizzes/networking/00-networking-overview-quiz.md)
4. [네트워크 기초: 프로토콜 25개](./basics/06-network-fundamentals-part1.md)
   - [Part 1: 계층 모델과 링크·라우팅](./basics/06-network-fundamentals-part1.md) | [퀴즈](./quizzes/basics/06-network-fundamentals-part1-quiz.md)
   - [Part 2: 전송 계층과 TLS](./basics/06-network-fundamentals-part2.md) | [퀴즈](./quizzes/basics/06-network-fundamentals-part2-quiz.md)
   - [Part 3: 애플리케이션 프로토콜](./basics/06-network-fundamentals-part3.md) | [퀴즈](./quizzes/basics/06-network-fundamentals-part3-quiz.md)
   - [Part 4: 요청의 여정과 클라우드](./basics/06-network-fundamentals-part4.md) | [퀴즈](./quizzes/basics/06-network-fundamentals-part4-quiz.md)
   - [Part 5: 네트워크 장비, LAN과 WAN 기초](./basics/06-network-fundamentals-part5.md) | [퀴즈](./quizzes/basics/06-network-fundamentals-part5-quiz.md)
5. [Linux 네트워크 진단 실습](./networking/07-linux-network-diagnostics.md) | [퀴즈](./quizzes/networking/07-linux-network-diagnostics-quiz.md)
6. [VPC CNI](./networking/01-vpc-cni.md) | [퀴즈](./quizzes/networking/01-vpc-cni-quiz.md)
7. **Cilium 딥다이브**
   - [Cilium 소개](./networking/cilium/README.md)
   - [Part 1: 소개](./networking/cilium/01-introduction.md) | [퀴즈](./quizzes/networking/cilium/01-introduction-quiz.md)
   - [Part 2: eBPF](./networking/cilium/02-ebpf.md) | [퀴즈](./quizzes/networking/cilium/02-ebpf-quiz.md)
   - [Part 3: 네트워킹](./networking/cilium/03-networking.md) | [퀴즈](./quizzes/networking/cilium/03-networking-quiz.md)
   - [Part 4: IPAM 및 정책](./networking/cilium/04-ipam-policy.md) | [퀴즈](./quizzes/networking/cilium/04-ipam-policy-quiz.md)
   - [Part 5: L2-L7 네트워킹](./networking/cilium/05-l2-l7-networking.md) | [퀴즈](./quizzes/networking/cilium/05-l2-l7-networking-quiz.md)
   - [Part 6: 보안 및 가시성](./networking/cilium/06-security-visibility.md) | [퀴즈](./quizzes/networking/cilium/06-security-visibility-quiz.md)
   - [Part 7: 고급 주제](./networking/cilium/07-advanced-topics.md) | [퀴즈](./quizzes/networking/cilium/07-advanced-topics-quiz.md)
   - [Part 8: eBPF 데이터패스 내부](./networking/cilium/08-ebpf-datapath-internals.md) | [퀴즈](./quizzes/networking/cilium/08-ebpf-datapath-internals-quiz.md)
   - [Part 9: 오버레이와 네이티브 라우팅](./networking/cilium/09-overlay-native-routing.md) | [퀴즈](./quizzes/networking/cilium/09-overlay-native-routing-quiz.md)
   - [Part 10: IPAM 심화](./networking/cilium/10-ipam-deep-dive.md) | [퀴즈](./quizzes/networking/cilium/10-ipam-deep-dive-quiz.md)
   - [Part 11: BGP, 로드밸런서 IP, Egress](./networking/cilium/11-bgp-lb-egress-edge.md) | [퀴즈](./quizzes/networking/cilium/11-bgp-lb-egress-edge-quiz.md)
   - [Part 12: mTLS, 암호화, Identity](./networking/cilium/12-mtls-encryption-identity.md) | [퀴즈](./quizzes/networking/cilium/12-mtls-encryption-identity-quiz.md)
   - [Part 13: 버전, 설치/업그레이드, Cluster Mesh](./networking/cilium/13-clustermesh-install-upgrade.md) | [퀴즈](./quizzes/networking/cilium/13-clustermesh-install-upgrade-quiz.md)
   - [네트워킹 개념](./networking/cilium/networking-concepts.md) | [퀴즈](./quizzes/networking/cilium/networking-concepts-quiz.md)
   - [용어집](./networking/cilium/glossary.md) | [퀴즈](./quizzes/networking/cilium/glossary-quiz.md)
8. **Calico 딥다이브**
   - [Calico 소개](./networking/calico/README.md)
   - [Part 1: 소개](./networking/calico/01-introduction.md) | [퀴즈](./quizzes/networking/calico/01-introduction-quiz.md)
   - [Part 2: 아키텍처](./networking/calico/02-architecture.md) | [퀴즈](./quizzes/networking/calico/02-architecture-quiz.md)
   - [Part 3: 네트워킹 모드](./networking/calico/03-networking-modes.md) | [퀴즈](./quizzes/networking/calico/03-networking-modes-quiz.md)
   - [Part 4: BGP 심화](./networking/calico/04-bgp-deep-dive.md) | [퀴즈](./quizzes/networking/calico/04-bgp-deep-dive-quiz.md)
   - [Part 5: Network Policy](./networking/calico/05-network-policy.md) | [퀴즈](./quizzes/networking/calico/05-network-policy-quiz.md)
   - [Part 6: eBPF 데이터플레인](./networking/calico/06-ebpf-dataplane.md) | [퀴즈](./quizzes/networking/calico/06-ebpf-dataplane-quiz.md)
   - [Part 7: 고급 주제](./networking/calico/07-advanced-topics.md) | [퀴즈](./quizzes/networking/calico/07-advanced-topics-quiz.md)
   - [Part 8: EKS 통합](./networking/calico/08-eks-integration.md) | [퀴즈](./quizzes/networking/calico/08-eks-integration-quiz.md)
   - [Part 9: 운영](./networking/calico/09-operations.md) | [퀴즈](./quizzes/networking/calico/09-operations-quiz.md)
   - [용어집](./networking/calico/glossary.md) | [퀴즈](./quizzes/networking/calico/glossary-quiz.md)
9. [VPC Lattice](./networking/02-vpc-lattice.md) | [퀴즈](./quizzes/networking/02-vpc-lattice-quiz.md)
10. [AWS Load Balancer Controller](./networking/03-aws-lb-controller.md) | [퀴즈](./quizzes/networking/03-aws-lb-controller-quiz.md)
11. [Gateway API](./networking/04-gateway-api.md) | [퀴즈](./quizzes/networking/04-gateway-api-quiz.md)
12. [ELB for Envoy](./networking/08-elb-for-envoy.md) | [퀴즈](./quizzes/networking/08-elb-for-envoy-quiz.md)
13. [Cross-Org VPC 연결](./networking/05-cross-org-vpc-connectivity.md) | [퀴즈](./quizzes/networking/05-cross-org-vpc-connectivity-quiz.md)
14. AWS IPv6와 VPC 연결
    - [Part 1: IPv6 주소와 프로토콜](./networking/09-aws-ipv6-vpc-part1.md) | [퀴즈](./quizzes/networking/09-aws-ipv6-vpc-part1-quiz.md)
    - [Part 2: VPC의 IPv6](./networking/09-aws-ipv6-vpc-part2.md) | [퀴즈](./quizzes/networking/09-aws-ipv6-vpc-part2-quiz.md)
    - [Part 3: VPC 간·hybrid·서비스 연결](./networking/09-aws-ipv6-vpc-part3.md) | [퀴즈](./quizzes/networking/09-aws-ipv6-vpc-part3-quiz.md)
    - [Part 4: EKS IPv6 cluster](./networking/09-aws-ipv6-vpc-part4.md) | [퀴즈](./quizzes/networking/09-aws-ipv6-vpc-part4-quiz.md)
15. [Pod 네트워크 실측 벤치마크](./networking/06-pod-network-benchmark.md) | [퀴즈](./quizzes/networking/06-pod-network-benchmark-quiz.md)

### Service Mesh
1. [Istio](./service-mesh/istio/README.md) | [퀴즈](./quizzes/service-mesh/02-istio-quiz.md)
2. **Linkerd**
   - [Linkerd 소개](./service-mesh/linkerd/README.md)
   - [설치](./service-mesh/linkerd/01-installation.md) | [퀴즈](./quizzes/service-mesh/linkerd/installation.md)
   - [아키텍처](./service-mesh/linkerd/02-architecture.md) | [퀴즈](./quizzes/service-mesh/linkerd/architecture.md)
   - [트래픽 관리](./service-mesh/linkerd/03-traffic-management.md) | [퀴즈](./quizzes/service-mesh/linkerd/traffic-management.md)
   - [보안](./service-mesh/linkerd/04-security.md) | [퀴즈](./quizzes/service-mesh/linkerd/security.md)
   - [관측성](./service-mesh/linkerd/05-observability.md) | [퀴즈](./quizzes/service-mesh/linkerd/observability.md)
   - [멀티클러스터](./service-mesh/linkerd/06-multi-cluster.md) | [퀴즈](./quizzes/service-mesh/linkerd/multi-cluster.md)
   - [모범 사례](./service-mesh/linkerd/07-best-practices.md)
3. **Cilium Service Mesh**
   - [Cilium Service Mesh 소개](./service-mesh/cilium-service-mesh/README.md)
   - [아키텍처](./service-mesh/cilium-service-mesh/01-architecture.md) | [퀴즈](./quizzes/service-mesh/cilium-service-mesh/architecture.md)
   - [트래픽 관리](./service-mesh/cilium-service-mesh/02-traffic-management.md) | [퀴즈](./quizzes/service-mesh/cilium-service-mesh/traffic-management.md)
   - [보안](./service-mesh/cilium-service-mesh/03-security.md) | [퀴즈](./quizzes/service-mesh/cilium-service-mesh/security.md)
   - [관측성](./service-mesh/cilium-service-mesh/04-observability.md) | [퀴즈](./quizzes/service-mesh/cilium-service-mesh/observability.md)
   - [Ingress Gateway](./service-mesh/cilium-service-mesh/05-ingress-gateway.md) | [퀴즈](./quizzes/service-mesh/cilium-service-mesh/ingress-gateway.md)
   - [모범 사례](./service-mesh/cilium-service-mesh/06-best-practices.md)

4. **VPC Lattice 딥다이브**
   - [VPC Lattice 딥다이브 개요](./service-mesh/vpc-lattice/README.md)
   - [App Mesh와 VPC Lattice 아키텍처 대비](./service-mesh/vpc-lattice/01-appmesh-vs-lattice.md) | [퀴즈](./quizzes/service-mesh/vpc-lattice/01-appmesh-vs-lattice-quiz.md)
   - [레이턴시 영향 분석](./service-mesh/vpc-lattice/02-latency.md) | [퀴즈](./quizzes/service-mesh/vpc-lattice/02-latency-quiz.md)
   - [IAM 인증 절차 상세](./service-mesh/vpc-lattice/03-auth-flow.md) | [퀴즈](./quizzes/service-mesh/vpc-lattice/03-auth-flow-quiz.md)
   - [기반 개념: link-local과 SNI](./service-mesh/vpc-lattice/04-networking-basics.md) | [퀴즈](./quizzes/service-mesh/vpc-lattice/04-networking-basics-quiz.md)
   - [워크로드 신원 모델 전환](./service-mesh/vpc-lattice/05-spiffe-to-iam.md) | [퀴즈](./quizzes/service-mesh/vpc-lattice/05-spiffe-to-iam-quiz.md)
   - [제약사항과 의사결정 포인트](./service-mesh/vpc-lattice/06-constraints.md) | [퀴즈](./quizzes/service-mesh/vpc-lattice/06-constraints-quiz.md)
   - [커널 데이터패스](./service-mesh/vpc-lattice/07-kernel-datapath.md) | [퀴즈](./quizzes/service-mesh/vpc-lattice/07-kernel-datapath-quiz.md)

### Storage
1. [Storage 개요](./storage/README.md)
2. [EBS gp2 vs gp3 실측 벤치마크](./storage/01-ebs-gp2-gp3-benchmark.md) | [퀴즈](./quizzes/storage/01-ebs-gp2-gp3-benchmark-quiz.md)
3. [Amazon S3 Files 마운트의 동기화, 읽기 경로, 동시 수정, 요금](./storage/02-s3-files-mount.md) | [퀴즈](./quizzes/storage/02-s3-files-mount-quiz.md)
4. [EBS Multi-AZ 볼륨을 이용한 EC2 자체 운영 DB의 장애 전환](./storage/03-ebs-multi-az-db-failover.md) | [퀴즈](./quizzes/storage/03-ebs-multi-az-db-failover-quiz.md)
5. [S3와 DynamoDB 기반의 chunk 단위 파일 저장](./storage/04-chunked-file-storage.md) | [퀴즈](./quizzes/storage/04-chunked-file-storage-quiz.md)

### Database
1. [Database on Kubernetes 개요](./database/README.md)
2. [ClickHouse on EKS 실측 벤치마크](./database/01-clickhouse-on-eks.md) | [퀴즈](./quizzes/database/01-clickhouse-on-eks-quiz.md)
3. [DynamoDB 벡터 검색과 S3 Vectors의 recall·지연·비용 비교](./database/02-vector-search-recall.md) | [퀴즈](./quizzes/database/02-vector-search-recall-quiz.md)
4. [Aurora PostgreSQL 장애 조치 후 buffer cache와 Cluster Cache Management](./database/03-aurora-failover-cold-cache.md) | [퀴즈](./quizzes/database/03-aurora-failover-cold-cache-quiz.md)

### Serverless
1. [AWS Lambda 개요](./serverless/README.md)
2. [Lambda Web Functions의 동시성, 전역 상태와 비용](./serverless/01-lambda-web-functions-concurrency.md) | [퀴즈](./quizzes/serverless/01-lambda-web-functions-concurrency-quiz.md)
3. [Lambda Managed Instances의 손익분기](./serverless/02-lambda-managed-instances-break-even.md) | [퀴즈](./quizzes/serverless/02-lambda-managed-instances-break-even-quiz.md)

### 블록체인
1. [블록체인 개요](./blockchain/README.md)
2. [블록체인 기초 개념](./blockchain/01-fundamentals.md) | [퀴즈](./quizzes/blockchain/01-fundamentals-quiz.md)
3. [EKS에서 블록체인 노드 운영](./blockchain/02-nodes-on-eks.md) | [퀴즈](./quizzes/blockchain/02-nodes-on-eks-quiz.md)
4. [Amazon Managed Blockchain](./blockchain/03-managed-blockchain.md) | [퀴즈](./quizzes/blockchain/03-managed-blockchain-quiz.md)
5. [금융권 관점](./blockchain/04-financial-services.md) | [퀴즈](./quizzes/blockchain/04-financial-services-quiz.md)

### Data Pipeline
1. [Data on EKS 개요](./data-on-eks/README.md)
   - [모던 데이터 파이프라인 해부](./data-on-eks/01-data-pipeline-anatomy.md) | [퀴즈](./quizzes/data-on-eks/01-data-pipeline-anatomy-quiz.md)
   - [SageMaker Unified Studio 거버넌스](./data-on-eks/sagemaker-unified-studio/README.md)
   - [Part 4: Domain, Project, Membership 거버넌스](./data-on-eks/sagemaker-unified-studio/01-domains-projects-governance.md) | [퀴즈](./quizzes/data-on-eks/sagemaker-unified-studio/01-domains-projects-governance-quiz.md)
2. **Kafka on EKS 딥다이브**
   - [Kafka on EKS 소개](./data-on-eks/kafka/README.md)
   - [Part 1: Kafka 핵심 개념](./data-on-eks/kafka/01-kafka-fundamentals.md) | [퀴즈](./quizzes/data-on-eks/kafka/01-kafka-fundamentals-quiz.md)
   - [Part 2: Strimzi Operator](./data-on-eks/kafka/02-strimzi-operator.md) | [퀴즈](./quizzes/data-on-eks/kafka/02-strimzi-operator-quiz.md)
   - [Part 3: Kafka 운영](./data-on-eks/kafka/03-kafka-operations.md) | [퀴즈](./quizzes/data-on-eks/kafka/03-kafka-operations-quiz.md)
   - [Part 4: 스키마 레지스트리](./data-on-eks/kafka/04-schema-registry.md) | [퀴즈](./quizzes/data-on-eks/kafka/04-schema-registry-quiz.md)
   - [Part 5: Kafka Connect와 MirrorMaker](./data-on-eks/kafka/05-kafka-connect-mirrormaker.md) | [퀴즈](./quizzes/data-on-eks/kafka/05-kafka-connect-mirrormaker-quiz.md)
   - [Part 6: MSK 통합](./data-on-eks/kafka/06-msk-integration.md) | [퀴즈](./quizzes/data-on-eks/kafka/06-msk-integration-quiz.md)
   - [Part 7: 모니터링](./data-on-eks/kafka/07-monitoring.md) | [퀴즈](./quizzes/data-on-eks/kafka/07-monitoring-quiz.md)
   - [Part 8: 모범 사례](./data-on-eks/kafka/08-best-practices.md) | [퀴즈](./quizzes/data-on-eks/kafka/08-best-practices-quiz.md)
   - [Part 9: Kafka 실측 벤치마크](./data-on-eks/kafka/09-kafka-benchmark.md) | [퀴즈](./quizzes/data-on-eks/kafka/09-kafka-benchmark-quiz.md)
3. **Spark on EKS 딥다이브**
   - [Spark on EKS 소개](./data-on-eks/spark/README.md)
   - [Part 1: Spark on Kubernetes 기초](./data-on-eks/spark/01-spark-fundamentals.md) | [퀴즈](./quizzes/data-on-eks/spark/01-spark-fundamentals-quiz.md)
   - [Part 2: Spark Operator](./data-on-eks/spark/02-spark-operator.md) | [퀴즈](./quizzes/data-on-eks/spark/02-spark-operator-quiz.md)
   - [Part 3: Amazon EMR on EKS](./data-on-eks/spark/03-emr-on-eks.md) | [퀴즈](./quizzes/data-on-eks/spark/03-emr-on-eks-quiz.md)
   - [Part 4: 성능 및 비용 튜닝](./data-on-eks/spark/04-performance-tuning.md) | [퀴즈](./quizzes/data-on-eks/spark/04-performance-tuning-quiz.md)
   - [Part 5: 모범 사례와 보안](./data-on-eks/spark/05-best-practices.md) | [퀴즈](./quizzes/data-on-eks/spark/05-best-practices-quiz.md)
4. **Airflow on EKS 딥다이브**
   - [Airflow on EKS 소개](./data-on-eks/airflow/README.md)
   - [Part 1: Kubernetes에서의 Airflow 아키텍처](./data-on-eks/airflow/01-architecture.md) | [퀴즈](./quizzes/data-on-eks/airflow/01-architecture-quiz.md)
   - [Part 2: Helm 배포와 Executor 선택](./data-on-eks/airflow/02-helm-deployment.md) | [퀴즈](./quizzes/data-on-eks/airflow/02-helm-deployment-quiz.md)
   - [Part 3: DAG 패턴과 KubernetesPodOperator](./data-on-eks/airflow/03-dag-patterns.md) | [퀴즈](./quizzes/data-on-eks/airflow/03-dag-patterns-quiz.md)
   - [Part 4: Amazon MWAA 통합](./data-on-eks/airflow/04-mwaa-integration.md) | [퀴즈](./quizzes/data-on-eks/airflow/04-mwaa-integration-quiz.md)
   - [Part 5: 운영과 보안](./data-on-eks/airflow/05-operations.md) | [퀴즈](./quizzes/data-on-eks/airflow/05-operations-quiz.md)
5. **Flink on EKS 딥다이브**
   - [Flink on EKS 소개](./data-on-eks/flink/README.md)
   - [Part 1: Kubernetes에서의 Flink 아키텍처](./data-on-eks/flink/01-architecture.md) | [퀴즈](./quizzes/data-on-eks/flink/01-architecture-quiz.md)
   - [Part 2: Flink Kubernetes Operator](./data-on-eks/flink/02-flink-kubernetes-operator.md) | [퀴즈](./quizzes/data-on-eks/flink/02-flink-kubernetes-operator-quiz.md)
   - [Part 3: 상태 관리, 체크포인팅, 스트리밍 패턴](./data-on-eks/flink/03-state-checkpointing-streaming.md) | [퀴즈](./quizzes/data-on-eks/flink/03-state-checkpointing-streaming-quiz.md)
   - [Part 4: 운영, 고가용성, 그리고 매니지드 Flink](./data-on-eks/flink/04-operations-ha.md) | [퀴즈](./quizzes/data-on-eks/flink/04-operations-ha-quiz.md)

### AI/ML
1. [AI/ML 워크로드](./ai-ml/01-ai-ml-workloads.md) | [퀴즈](./quizzes/ai-ml/03-ai-ml-workloads-quiz.md)
2. [AI 인프라스트럭처](./ai-ml/06-ai-infrastructure.md) | [퀴즈](./quizzes/ai-ml/06-ai-infrastructure-quiz.md)
3. [모델 트레이닝](./ai-ml/05-model-training.md) | [퀴즈](./quizzes/ai-ml/05-model-training-quiz.md)
4. [추론 프레임워크](./ai-ml/04-inference-frameworks.md) | [퀴즈](./quizzes/ai-ml/04-inference-frameworks-quiz.md)
5. [vLLM 배포 및 최적화](./ai-ml/02-vllm-deployment.md) | [퀴즈](./quizzes/ai-ml/04-vllm-deployment-quiz.md)
6. [Agentic AI 플랫폼](./ai-ml/03-agentic-ai-platform.md) | [퀴즈](./quizzes/ai-ml/08-agentic-ai-platform-quiz.md)
7. [AI/ML 모범 사례](./ai-ml/07-ai-ml-best-practices.md) | [퀴즈](./quizzes/ai-ml/07-ai-ml-best-practices-quiz.md)
8. **Ray on EKS 딥다이브**
   - [Ray on EKS 소개](./ai-ml/ray/README.md)
   - [Part 1: Ray Architecture](./ai-ml/ray/01-architecture.md) | [퀴즈](./quizzes/ai-ml/ray/01-architecture-quiz.md)
   - [Part 2: The KubeRay Operator](./ai-ml/ray/02-kuberay-operator.md) | [퀴즈](./quizzes/ai-ml/ray/02-kuberay-operator-quiz.md)
   - [Part 3: Ray Train and Ray Tune](./ai-ml/ray/03-ray-train-tune.md) | [퀴즈](./quizzes/ai-ml/ray/03-ray-train-tune-quiz.md)
   - [Part 4: Ray Serve](./ai-ml/ray/04-ray-serve.md) | [퀴즈](./quizzes/ai-ml/ray/04-ray-serve-quiz.md)
9. **Kubeflow on EKS 딥다이브**
   - [Kubeflow on EKS 소개](./ai-ml/kubeflow/README.md)
   - [Part 1: EKS에서의 Kubeflow 아키텍처와 설치](./ai-ml/kubeflow/01-architecture-installation.md) | [퀴즈](./quizzes/ai-ml/kubeflow/01-architecture-installation-quiz.md)
   - [Part 2: Kubeflow Pipelines](./ai-ml/kubeflow/02-pipelines.md) | [퀴즈](./quizzes/ai-ml/kubeflow/02-pipelines-quiz.md)
   - [Part 3: Kubeflow Notebooks](./ai-ml/kubeflow/03-notebooks.md) | [퀴즈](./quizzes/ai-ml/kubeflow/03-notebooks-quiz.md)
   - [Part 4: Katib (하이퍼파라미터 튜닝과 AutoML)](./ai-ml/kubeflow/04-katib.md) | [퀴즈](./quizzes/ai-ml/kubeflow/04-katib-quiz.md)
   - [Part 5: Kubeflow Trainer와 분산 학습](./ai-ml/kubeflow/05-training-operator.md) | [퀴즈](./quizzes/ai-ml/kubeflow/05-training-operator-quiz.md)
   - [Part 6: KServe (Kubernetes 위에서의 모델 서빙)](./ai-ml/kubeflow/06-kserve.md) | [퀴즈](./quizzes/ai-ml/kubeflow/06-kserve-quiz.md)
10. **MLflow on EKS 딥다이브**
   - [MLflow on EKS 소개](./ai-ml/mlflow/README.md)
   - [Part 1: MLflow Tracking](./ai-ml/mlflow/01-tracking.md) | [퀴즈](./quizzes/ai-ml/mlflow/01-tracking-quiz.md)
   - [Part 2: MLflow Model Registry](./ai-ml/mlflow/02-model-registry.md) | [퀴즈](./quizzes/ai-ml/mlflow/02-model-registry-quiz.md)
   - [Part 3: MLflow를 EKS에 배포하기](./ai-ml/mlflow/03-eks-deployment.md) | [퀴즈](./quizzes/ai-ml/mlflow/03-eks-deployment-quiz.md)
11. **SageMaker AI Qwen PII 가이드북**
   - [가이드북 소개](./ai-ml/sagemaker-ai/README.md)
   - [Part 1: 플랫폼 아키텍처](./ai-ml/sagemaker-ai/01-platform-architecture.md) | [퀴즈](./quizzes/ai-ml/sagemaker-ai/01-platform-architecture-quiz.md)
   - [Part 2: 합성 PII 데이터와 토큰화](./ai-ml/sagemaker-ai/02-pii-data-tokenization.md) | [퀴즈](./quizzes/ai-ml/sagemaker-ai/02-pii-data-tokenization-quiz.md)
   - [Part 3: SageMaker AI와 MLflow 실행](./ai-ml/sagemaker-ai/03-sagemaker-mlflow-execution.md) | [퀴즈](./quizzes/ai-ml/sagemaker-ai/03-sagemaker-mlflow-execution-quiz.md)
   - [Part 4: Unified Studio 거버넌스](./data-on-eks/sagemaker-unified-studio/01-domains-projects-governance.md) | [퀴즈](./quizzes/data-on-eks/sagemaker-unified-studio/01-domains-projects-governance-quiz.md)
   - [Part 5: 실제 검증 결과](./ai-ml/sagemaker-ai/04-validation-results.md) | [퀴즈](./quizzes/ai-ml/sagemaker-ai/04-validation-results-quiz.md)
12. [LLM 게이트웨이(Inference Gateway) 딥다이브](./ai-ml/08-llm-gateway.md) | [퀴즈](./quizzes/ai-ml/08-llm-gateway-quiz.md)
13. [EKS에서 Agent Sandbox 운영하기](./ai-ml/09-agent-sandbox.md) | [퀴즈](./quizzes/ai-ml/09-agent-sandbox-quiz.md)
14. [프롬프트 인젝션 검사 API의 통합 위치와 한계](./ai-ml/10-prompt-injection-detection.md) | [퀴즈](./quizzes/ai-ml/10-prompt-injection-detection-quiz.md)
15. [AI agent tool 호출의 모델 외부 인가](./ai-ml/11-agent-tool-call-authorization.md) | [퀴즈](./quizzes/ai-ml/11-agent-tool-call-authorization-quiz.md)
16. [오류 비용 기반의 사기 탐지 기준값 선택](./ai-ml/12-fraud-threshold-selection.md) | [퀴즈](./quizzes/ai-ml/12-fraud-threshold-selection-quiz.md)
17. [AI로 옮긴 legacy 코드의 출력 동등성 검증](./ai-ml/13-legacy-code-migration-verification.md) | [퀴즈](./quizzes/ai-ml/13-legacy-code-migration-verification-quiz.md)
18. [AI agent의 API 호출 준비도 평가와 검증](./ai-ml/14-agent-readiness-assessment.md) | [퀴즈](./quizzes/ai-ml/14-agent-readiness-assessment-quiz.md)
19. [Agent skill 목록의 크기와 선택 정확도](./ai-ml/15-agent-skill-catalog-selection.md) | [퀴즈](./quizzes/ai-ml/15-agent-skill-catalog-selection-quiz.md)
20. [AI 고객 답변의 문장별 근거 검사](./ai-ml/16-reply-grounding-check.md) | [퀴즈](./quizzes/ai-ml/16-reply-grounding-check-quiz.md)

### Security & Policy
1. [Kyverno를 사용한 정책 관리](./security/01-kyverno-policy-management.md) | [퀴즈](./quizzes/security/01-kyverno-policy-management-quiz.md)
2. [Kubernetes 인증 및 권한 부여](./security/02-kubernetes-auth-authz.md) | [퀴즈](./quizzes/security/02-kubernetes-auth-authz-quiz.md)
3. [Pod Security Standards](./security/03-pod-security-standards.md) | [퀴즈](./quizzes/security/03-pod-security-standards-quiz.md)
4. [네트워크 정책](./security/04-network-policies.md) | [퀴즈](./quizzes/security/04-network-policies-quiz.md)
5. [시크릿 관리](./security/05-secrets-management.md) | [퀴즈](./quizzes/security/05-secrets-management-quiz.md)
6. [EKS 보안 모범 사례](./security/06-eks-security-best-practices.md) | [퀴즈](./quizzes/security/06-eks-security-best-practices-quiz.md)
7. [이미지 보안](./security/07-image-security.md) | [퀴즈](./quizzes/security/07-image-security-quiz.md)
8. [런타임 보안](./security/08-runtime-security.md) | [퀴즈](./quizzes/security/08-runtime-security-quiz.md)
9. [OPA Gatekeeper](./security/09-opa-gatekeeper.md) | [퀴즈](./quizzes/security/09-opa-gatekeeper-quiz.md)
10. [cert-manager](./security/10-cert-manager.md) | [퀴즈](./quizzes/security/10-cert-manager-quiz.md)
11. [Kubescape](./security/11-kubescape.md) | [퀴즈](./quizzes/security/11-kubescape-quiz.md)
12. [SPIFFE/SPIRE](./security/12-spiffe-spire.md) | [퀴즈](./quizzes/security/12-spiffe-spire-quiz.md)
13. [사고 기반 다층 방어와 침해 대응](./security/13-defense-in-depth-incident-response.md) | [퀴즈](./quizzes/security/13-defense-in-depth-incident-response-quiz.md)
14. [WAF·엣지·API 보안과 origin 보호](./security/14-waf-edge-api-security.md) | [퀴즈](./quizzes/security/14-waf-edge-api-security-quiz.md)
15. [Palo Alto·Fortinet NGFW](./security/15-ngfw-paloalto-fortinet.md) | [퀴즈](./quizzes/security/15-ngfw-paloalto-fortinet-quiz.md)
16. [GWLB·GENEVE 검사 경로와 장애 검증](./security/16-gwlb-geneve-inspection.md) | [퀴즈](./quizzes/security/16-gwlb-geneve-inspection-quiz.md)
17. [EKS 노드 IAM 권한을 IRSA와 Pod Identity로 이전하기](./security/17-eks-workload-identity-migration.md) | [퀴즈](./quizzes/security/17-eks-workload-identity-migration-quiz.md) | [실습](./labs/security/17-eks-workload-identity-migration-lab.md)
18. [AWS Continuum: EKS 팀을 위한 검증 기반 노출 관리](./security/18-aws-continuum.md) | [퀴즈](./quizzes/security/18-aws-continuum-quiz.md)
19. [컨테이너 이미지 속 패키지 목록의 원리](./security/19-image-package-records.md) | [퀴즈](./quizzes/security/19-image-package-records-quiz.md) | [실습](./labs/security/19-image-package-records-lab.md)
20. [신뢰할 수 없는 코드의 실행 격리 경계 선택](./security/20-code-execution-isolation.md) | [퀴즈](./quizzes/security/20-code-execution-isolation-quiz.md)
21. [형식 검증된 VM 격리의 보장 범위](./security/21-verified-vm-isolation.md) | [퀴즈](./quizzes/security/21-verified-vm-isolation-quiz.md)
22. [EKS workload ID의 발급, 접근 제어와 외부 API 인증](./security/22-eks-workload-identity-for-agents.md) | [퀴즈](./quizzes/security/22-eks-workload-identity-for-agents-quiz.md)
23. [IAM 정책 변경의 자동 승인 기준](./security/23-iam-policy-auto-approval.md) | [퀴즈](./quizzes/security/23-iam-policy-auto-approval-quiz.md)
24. [AI agent inventory와 책임자 관리](./security/24-ai-agent-inventory.md) | [퀴즈](./quizzes/security/24-ai-agent-inventory-quiz.md)
25. [CVSS, EPSS, KEV를 결합한 취약점 패치 우선순위](./security/25-patch-prioritization.md) | [퀴즈](./quizzes/security/25-patch-prioritization-quiz.md)
26. [DNS 조회를 통한 데이터 유출의 차단과 탐지](./security/26-dns-exfiltration-firewall.md) | [퀴즈](./quizzes/security/26-dns-exfiltration-firewall-quiz.md)
27. [Network Firewall의 SNI 위조 차단과 Resolved IP Validation](./security/27-sni-egress-control.md) | [퀴즈](./quizzes/security/27-sni-egress-control-quiz.md)
28. [GuardDuty 탐지에서 알림까지의 지연, 집계, 누락 점검](./security/28-guardduty-detection-alerting.md) | [퀴즈](./quizzes/security/28-guardduty-detection-alerting-quiz.md)
29. [ALB와 AWS API의 양자내성 TLS 확인](./security/29-post-quantum-tls-alb.md) | [퀴즈](./quizzes/security/29-post-quantum-tls-alb-quiz.md)
30. [Pod의 Node 자격 증명 접근 차단과 세션 회수](./security/30-node-credential-exposure-response.md) | [퀴즈](./quizzes/security/30-node-credential-exposure-response-quiz.md)

### GitOps
1. [GitOps 개요](./gitops/README.md)
2. **ArgoCD**
   - [ArgoCD 소개](./gitops/argocd/README.md) | [퀴즈](./quizzes/gitops/01-argocd-quiz.md)
   - [설치](./gitops/argocd/01-installation.md) | [퀴즈](./quizzes/gitops/argocd/01-installation-quiz.md)
   - [애플리케이션](./gitops/argocd/02-applications.md) | [퀴즈](./quizzes/gitops/argocd/02-applications-quiz.md)
   - [동기화 전략](./gitops/argocd/03-sync-strategies.md) | [퀴즈](./quizzes/gitops/argocd/03-sync-strategies-quiz.md)
   - [ApplicationSets](./gitops/argocd/04-applicationsets.md) | [퀴즈](./quizzes/gitops/argocd/04-applicationsets-quiz.md)
   - [트래픽 관리](./gitops/argocd/05-traffic-management.md) | [퀴즈](./quizzes/gitops/argocd/05-traffic-management-quiz.md)
   - [프로젝트 및 RBAC](./gitops/argocd/06-projects-rbac.md) | [퀴즈](./quizzes/gitops/argocd/06-projects-rbac-quiz.md)
   - [보안](./gitops/argocd/07-security.md) | [퀴즈](./quizzes/gitops/argocd/07-security-quiz.md)
   - [알림](./gitops/argocd/08-notifications.md) | [퀴즈](./quizzes/gitops/argocd/08-notifications-quiz.md)
   - [모범 사례](./gitops/argocd/09-best-practices.md) | [퀴즈](./quizzes/gitops/argocd/09-best-practices-quiz.md)
   - [Rollouts Experiment 심층 분석](./gitops/argocd/10-rollouts-experiment.md) | [퀴즈](./quizzes/gitops/argocd/10-rollouts-experiment-quiz.md)
3. [FluxCD](./gitops/02-fluxcd.md) | [퀴즈](./quizzes/gitops/02-fluxcd-quiz.md)
4. [GitOps 도구 비교](./gitops/03-gitops-comparison.md) | [퀴즈](./quizzes/gitops/03-gitops-comparison-quiz.md)
5. [Flagger Progressive Delivery](./gitops/04-flagger.md) | [퀴즈](./quizzes/gitops/04-flagger-quiz.md)
6. [Feature Flags와 OpenFeature](./gitops/05-feature-flags.md) | [퀴즈](./quizzes/gitops/05-feature-flags-quiz.md)

### 엔터프라이즈 클라우드 거버넌스
1. [거버넌스 개요](./governance/00-governance-overview.md) | [퀴즈](./quizzes/governance/00-governance-overview-quiz.md)
2. [Landing Zone, OU와 조직 Control](./governance/01-landing-zone-and-ou.md) | [퀴즈](./quizzes/governance/01-landing-zone-and-ou-quiz.md)
3. [Account 구성과 IAM 경계](./governance/02-account-and-iam.md) | [퀴즈](./quizzes/governance/02-account-and-iam-quiz.md)
4. [EKS 멀티 계정·멀티 클러스터 아키텍처](./governance/03-eks-multi-account-multi-cluster.md) | [퀴즈](./quizzes/governance/03-eks-multi-account-multi-cluster-quiz.md)
5. [Shared VPC와 Connectivity](./governance/04-shared-vpc-and-connectivity.md) | [퀴즈](./quizzes/governance/04-shared-vpc-and-connectivity-quiz.md)
6. [Data·Security 경계](./governance/05-data-security-boundaries.md) | [퀴즈](./quizzes/governance/05-data-security-boundaries-quiz.md)
7. [의사결정 프레임워크와 POC 설계](./governance/06-decision-framework-and-poc.md) | [퀴즈](./quizzes/governance/06-decision-framework-and-poc-quiz.md)

### Platform Engineering
0. [Platform Engineering 개요](./platform-engineering/00-platform-engineering-overview.md) | [퀴즈](./quizzes/platform-engineering/00-platform-engineering-overview-quiz.md)
1. [Helm](./platform-engineering/01-helm.md) | [퀴즈](./quizzes/platform-engineering/01-helm-quiz.md)
2. [AWS Controllers for Kubernetes (ACK)](./platform-engineering/02-ack.md) | [퀴즈](./quizzes/platform-engineering/02-ack-quiz.md)
3. [Kubernetes Resource Operator (KRO)](./platform-engineering/03-kro.md) | [퀴즈](./quizzes/platform-engineering/03-kro-quiz.md)
4. [Kubernetes 확장 메커니즘](./platform-engineering/04-kubernetes-extensions.md) | [퀴즈](./quizzes/platform-engineering/04-kubernetes-extensions-quiz.md)
5. [ExampleCorp: ACK + KRO 통합 예제](./platform-engineering/05-example-corp-app.md)
6. [Backstage IDP](./platform-engineering/06-backstage-idp.md) | [퀴즈](./quizzes/platform-engineering/06-backstage-idp-quiz.md)
7. [Crossplane](./platform-engineering/07-crossplane.md) | [퀴즈](./quizzes/platform-engineering/07-crossplane-quiz.md)
8. [vCluster](./platform-engineering/08-vcluster.md) | [퀴즈](./quizzes/platform-engineering/08-vcluster-quiz.md)

### Container Registry
1. [컨테이너 레지스트리 개요](./container-registry/README.md)
2. [Docker Hub](./container-registry/01-docker-hub.md) | [퀴즈](./quizzes/container-registry/01-docker-hub-quiz.md)
3. [Amazon ECR](./container-registry/02-amazon-ecr.md) | [퀴즈](./quizzes/container-registry/02-amazon-ecr-quiz.md)
4. [Harbor](./container-registry/03-harbor.md) | [퀴즈](./quizzes/container-registry/03-harbor-quiz.md)
5. [컨테이너 레지스트리 모범 사례](./container-registry/04-best-practices.md) | [퀴즈](./quizzes/container-registry/04-best-practices-quiz.md)

### Observability
1. [Observability 개요](./observability/README.md)
2. **Metrics**
   - [메트릭 개요](./observability/metrics/README.md) | [퀴즈](./quizzes/observability/metrics/00-metrics-overview-quiz.md)
   - [Prometheus](./observability/metrics/01-prometheus.md) | [퀴즈](./quizzes/observability/metrics/01-prometheus-quiz.md)
   - [VictoriaMetrics](./observability/metrics/02-victoriametrics.md) | [퀴즈](./quizzes/observability/metrics/02-victoriametrics-quiz.md)
   - [Grafana Mimir](./observability/metrics/03-mimir.md) | [퀴즈](./quizzes/observability/metrics/03-mimir-quiz.md)
   - [CloudWatch Metrics](./observability/metrics/04-cloudwatch-metrics.md) | [퀴즈](./quizzes/observability/metrics/04-cloudwatch-metrics-quiz.md)
   - [Datadog](./observability/metrics/05-datadog.md) | [퀴즈](./quizzes/observability/metrics/05-datadog-quiz.md)
3. **Logging**
   - [로깅 개요](./observability/logging/README.md) | [퀴즈](./quizzes/observability/logging/README-quiz.md)
   - [Grafana Loki](./observability/logging/01-loki.md) | [퀴즈](./quizzes/observability/logging/01-loki-quiz.md)
   - [OpenSearch](./observability/logging/02-opensearch.md) | [퀴즈](./quizzes/observability/logging/02-opensearch-quiz.md)
   - [CloudWatch Logs](./observability/logging/03-cloudwatch-logs.md) | [퀴즈](./quizzes/observability/logging/03-cloudwatch-logs-quiz.md)
   - [ClickHouse](./observability/logging/04-clickhouse.md) | [퀴즈](./quizzes/observability/logging/04-clickhouse-quiz.md)
   - [Log Collectors](./observability/logging/05-collectors.md) | [퀴즈](./quizzes/observability/logging/05-collectors-quiz.md)
4. **Tracing**
   - [트레이싱 개요](./observability/tracing/README.md)
   - [Grafana Tempo](./observability/tracing/01-tempo.md) | [퀴즈](./quizzes/observability/tracing/01-tempo-quiz.md)
   - [AWS X-Ray](./observability/tracing/02-xray.md) | [퀴즈](./quizzes/observability/tracing/02-xray-quiz.md)
   - [OpenTelemetry](./observability/tracing/03-opentelemetry.md) | [퀴즈](./quizzes/observability/tracing/03-opentelemetry-quiz.md)
   - [Dynatrace](./observability/tracing/04-dynatrace.md) | [퀴즈](./quizzes/observability/tracing/04-dynatrace-quiz.md)
5. **Alerting**
   - [알림 개요](./observability/alerting/README.md)
   - [Alertmanager](./observability/alerting/01-alertmanager.md) | [퀴즈](./quizzes/observability/alerting/01-alertmanager-quiz.md)
   - [CloudWatch Alarms](./observability/alerting/02-cloudwatch-alarms.md) | [퀴즈](./quizzes/observability/alerting/02-cloudwatch-alarms-quiz.md)
   - [Grafana OnCall](./observability/alerting/03-grafana-oncall.md) | [퀴즈](./quizzes/observability/alerting/03-grafana-oncall-quiz.md)
6. [Grafana](./observability/grafana/README.md) | [퀴즈](./quizzes/observability/grafana/grafana-quiz.md)
7. [관측성 최적화 가이드](./observability/09-observability-optimization.md) | [퀴즈](./quizzes/observability/09-observability-optimization-quiz.md)

### 운영 가이드
1. [인프라 구성 기초](./ops/01-infrastructure-setup.md) | [퀴즈](./quizzes/ops/01-infrastructure-setup-quiz.md)
2. [인프라 구성 고급](./ops/02-infrastructure-advanced.md) | [퀴즈](./quizzes/ops/02-infrastructure-advanced-quiz.md)
3. [CI 파이프라인 구성](./ops/03-ci-pipelines.md) | [퀴즈](./quizzes/ops/03-ci-pipelines-quiz.md)
4. [GitOps 멀티 클러스터](./ops/04-gitops-multi-cluster.md) | [퀴즈](./quizzes/ops/04-gitops-multi-cluster-quiz.md)
5. [GitOps 자동화](./ops/05-gitops-automation.md) | [퀴즈](./quizzes/ops/05-gitops-automation-quiz.md)
6. [스케일링 전략](./ops/06-scaling-strategies.md) | [퀴즈](./quizzes/ops/06-scaling-strategies-quiz.md)
7. [Observability 알림 설정](./ops/07-observability-alerts.md) | [퀴즈](./quizzes/ops/07-observability-alerts-quiz.md)
8. [Observability 분석 방법](./ops/08-observability-analysis.md) | [퀴즈](./quizzes/ops/08-observability-analysis-quiz.md)
9. [Observability 스택 구성](./ops/09-observability-stack.md) | [퀴즈](./quizzes/ops/09-observability-stack-quiz.md)
10. [리소스 최적화](./ops/10-resource-optimization.md) | [퀴즈](./quizzes/ops/10-resource-optimization-quiz.md)
11. [EKS 업그레이드 운영](./ops/11-upgrade-operations.md) | [퀴즈](./quizzes/ops/11-upgrade-operations-quiz.md)
12. [이벤트 용량 계획 플레이북](./ops/12-event-capacity-planning.md) | [퀴즈](./quizzes/ops/12-event-capacity-planning-quiz.md)
13. [FinOps 비용 가시성 플랫폼](./ops/13-finops-cost-platform.md) | [퀴즈](./quizzes/ops/13-finops-cost-platform-quiz.md)
14. [Tekton Pipelines](./ops/14-tekton-pipelines.md) | [퀴즈](./quizzes/ops/14-tekton-pipelines-quiz.md)
15. [Zonal 클러스터 운영 전략](./ops/15-zonal-operations-guide.md) | [퀴즈](./quizzes/ops/15-zonal-operations-guide-quiz.md)
16. [트러블슈팅 플레이북](./ops/16-troubleshooting-playbook.md) | [퀴즈](./quizzes/ops/16-troubleshooting-playbook-quiz.md)
17. [EKS Spot 운영 적용 실험과 결과 판정](./ops/17-spot-production-experiments.md) | [퀴즈](./quizzes/ops/17-spot-production-experiments-quiz.md)

## 실습 가이드

이론 학습 후 실제 환경에서 실습할 수 있는 가이드를 제공합니다.

- [실습 가이드 목록](./labs/README.md)
- 기초: Linux 기초, Linux 실무, 컨테이너 실습
- 핵심: Pod, Service, Storage, ConfigMap 실습
- EKS: 클러스터 생성 실습

### Observability End-to-End 실습
1. [실습 시리즈 소개](./labs/observability/README.md)
2. [Part 1: 인프라 구성](./labs/observability/01-infrastructure-setup-lab.md) | [퀴즈](./quizzes/observability/labs/01-infrastructure-setup-quiz.md)
3. [Part 2: Observability 스택](./labs/observability/02-observability-stack-lab.md) | [퀴즈](./quizzes/observability/labs/02-observability-stack-quiz.md)
4. [Part 3: MSA 배포 및 카나리](./labs/observability/03-msa-deployment-lab.md) | [퀴즈](./quizzes/observability/labs/03-msa-deployment-quiz.md)
5. [Part 4: 부하 테스트 및 스케일링](./labs/observability/04-load-testing-scaling-lab.md) | [퀴즈](./quizzes/observability/labs/04-load-testing-scaling-quiz.md)
6. [Part 5: 알림 및 AIOps](./labs/observability/05-alerting-aiops-lab.md) | [퀴즈](./quizzes/observability/labs/05-alerting-aiops-quiz.md)
7. [Part 6: 분산 추적 분석](./labs/observability/06-distributed-tracing-lab.md) | [퀴즈](./quizzes/observability/labs/06-distributed-tracing-quiz.md)

## 학습 가이드

### 초보자를 위한 학습 순서
1. **Linux & Container** → **Kubernetes 핵심 개념** → **Amazon EKS** 순서로 학습
2. 각 장을 읽은 후 해당 퀴즈를 풀어 이해도 확인
3. 실습 환경에서 직접 명령어와 예제 코드 실행

### 고급 사용자를 위한 학습 순서
1. **Amazon EKS** → **AI/ML** → **Service Mesh** → **Security & Policy** 순서로 학습
2. **Cilium** 섹션으로 네트워킹 심화 학습
3. 특정 도구나 기술에 집중하여 심화 학습

### 퀴즈 활용법
- 각 문서 마지막에 있는 퀴즈 링크를 클릭하여 학습 내용 확인
- 토글 형태로 구성된 답변을 먼저 생각해본 후 확인
- 틀린 문제는 해당 문서를 다시 읽어 복습

## 기여하기

이 프로젝트에 기여하고 싶으시다면:
1. 오타나 내용 오류 발견 시 이슈 등록
2. 새로운 주제나 개선사항 제안
3. 퀴즈 문제 추가나 개선 제안

## 라이선스

이 교육 자료는 학습 목적으로 자유롭게 사용할 수 있습니다.
