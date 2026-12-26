# 실습 가이드


> **마지막 업데이트**: 2026년 12월 26일

이 섹션에서는 Kubernetes와 관련 기술을 직접 실습해볼 수 있는 가이드를 제공합니다. 각 실습은 단계별 지침과 검증 방법을 포함하고 있어, 이론으로 배운 내용을 실제 환경에서 확인할 수 있습니다.

## 실습 목록

| # | 실습 | 난이도 | 사전 요구 사항 |
|---|------|--------|---------------|
| 1 | [Linux 기초 실습](basics/01-linux-basics-lab.md) | 초급 | Linux 터미널 접근 |
| 2 | [Linux 실무 기술 실습](basics/02-linux-advanced-lab.md) | 초급 | Linux 기초 완료 |
| 3 | [컨테이너 기술 실습](basics/03-container-technology-lab.md) | 초급 | Docker 설치 |
| 4 | [파드와 워크로드 실습](core/02-pods-and-workloads-lab.md) | 초급 | kubectl, K8s 클러스터 |
| 5 | [서비스와 네트워킹 실습](core/03-services-networking-lab.md) | 중급 | kubectl, K8s 클러스터 |
| 6 | [스토리지 실습](core/04-storage-lab.md) | 중급 | kubectl, K8s 클러스터 |
| 7 | [ConfigMap과 Secret 실습](core/05-configuration-secrets-lab.md) | 초급 | kubectl, K8s 클러스터 |
| 8 | [EKS 클러스터 생성 실습](eks/01-eks-cluster-creation-lab.md) | 중급 | AWS CLI, eksctl |
| 9 | [Observability E2E: 시리즈 소개](observability/README.md) | 고급 | 승인된 AWS 환경, Helm, Python |
| 10 | [Observability E2E: 인프라 구성](observability/01-infrastructure-setup-lab.md) | 중급 | 시리즈 소개·네트워크 준비 |
| 11 | [Observability E2E: Observability 스택](observability/02-observability-stack-lab.md) | 고급 | Part 1 완료 |
| 12 | [Observability E2E: MSA 배포 및 카나리](observability/03-msa-deployment-lab.md) | 고급 | Part 2 완료 |
| 13 | [Observability E2E: 부하 테스트 및 스케일링](observability/04-load-testing-scaling-lab.md) | 중급 | Part 3 완료 |
| 14 | [Observability E2E: 알림 및 AIOps](observability/05-alerting-aiops-lab.md) | 고급 | Part 4 완료 |
| 15 | [Observability E2E: 분산 추적 분석](observability/06-distributed-tracing-lab.md) | 고급 | Part 5 완료 |
| 16 | [EKS 워크로드 IAM 이전 실습](security/17-eks-workload-identity-migration-lab.md) | 고급 | 기존 EKS 클러스터, AWS CLI, kubectl, jq |
| 17 | [ConfigMap 볼륨 갱신과 파일 참조 실습](kernel/05-configmap-volume-file-reference-lab.md) | 중급 | Docker, kind, kubectl |
| 18 | [SSH 키 교환과 호스트 키·사용자 키 실습](networking/beginner/05-ssh-access-key-principles-lab.md) | 초급 | Docker |
| 19 | [설치된 커널과 실행 중인 커널 구분 실습](kernel/06-installed-vs-running-kernel-lab.md) | 초급 | Docker, kind, kubectl |
| 20 | [이미지 속 패키지 목록과 Pod 잇기 실습](security/19-image-package-records-lab.md) | 중급 | Docker, kind, kubectl, jq |
| 21 | [systemd 자동 실행과 파일 출처 추적 실습](basics/07-systemd-autostart-file-origin-lab.md) | 초급 | Docker, kind, kubectl |

## 권장 학습 순서

1. **기초 실습** (1→2→3→18→21): Linux와 컨테이너 기술 익히기. 18은 컨테이너 두 개로 SSH 연결을 관찰하고, 21은 kind 노드 안에서 자동 실행되는 서비스와 파일의 출처를 추적합니다
2. **핵심 실습** (4→19→7→17→5→6): Kubernetes 핵심 리소스 다루기. 19는 Pod와 노드가 함께 쓰는 커널을, 17은 7의 볼륨 갱신을 inode와 파일 디스크립터로 들여다봅니다
3. **EKS 실습** (8): 실제 클라우드 환경에서 클러스터 운영
4. **Observability 실습** (9→10→11→12→13→14→15): End-to-End 관측성 스택 구축 및 운영
5. **보안 실습** (20→16): 20은 로컬 kind에서 패키지가 든 이미지를 실행 중인 Pod와 잇고, 16은 EKS 워크로드 IAM을 노드 역할에서 IRSA와 Pod Identity로 이전합니다

## 실습 환경 준비

### 로컬 환경 (기초/컨테이너 실습용)
- Linux 터미널 (WSL2, macOS Terminal, 또는 Linux)
- Docker Desktop 또는 Docker Engine

### Kubernetes 환경 (핵심 실습용)
OS·CPU 아키텍처에 맞는 도구를 설치하고 해당 실습의 cluster/version 요구 사항을 따릅니다. macOS·ARM 환경에 Linux AMD64 바이너리를 그대로 설치하지 않습니다.

```bash
kubectl version --client
kubectl config current-context
```

### AWS 환경 (EKS 실습용)
- AWS 계정 및 AWS CLI 설정
- eksctl 설치

## 실습 팁

- 각 실습의 **사전 요구 사항**을 먼저 확인하세요
- 명령어 실행 후 **예상 결과**와 비교하여 올바르게 동작하는지 확인하세요
- 막힐 때는 **힌트**를 활용하세요
- 실습이 끝나면 반드시 **정리** 섹션의 명령어를 실행하여 리소스를 삭제하세요
