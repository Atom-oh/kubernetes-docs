# 클러스터 아키텍처

> **지원 버전**: Kubernetes 1.36, 1.37, 1.38
> **마지막 업데이트**: 2026년 12월 21일

버전 헤더는 업스트림 Kubernetes 기준입니다. Kubernetes 프로젝트는 최신 세 마이너 버전(1.36–1.38)의 릴리스 브랜치를 유지합니다. upstream 1.35는 유지 관리 모드로 전환되어 지원 종료(EOL) 전까지 패치 릴리스를 계속 받으며, 이는 EKS의 AWS 지원 종료일과 별도입니다(upstream 1.34는 2026년 10월 27일 지원이 종료되었습니다).

2026년 10월 12일 기준 EKS 표준 지원 버전은 1.34–1.37이고, EKS 1.37은 2026년 10월 1일 제공을 시작했습니다. 버전 선택 전 [Kubernetes 릴리스 상태](https://kubernetes.io/releases/)와 [EKS 수명 주기](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html)를 확인하세요.

아래 구성 요소 명령은 자체 관리형 클러스터 예시이며 EKS 컨트롤 플레인은 AWS가 관리합니다. 이미지 태그와 인프라 ID는 예시이므로 호환되고 유지 관리되는 이미지와 실제 값으로 바꿔 사용하세요.

## 실습 환경 설정

이 문서의 개념을 실습하기 위해서는 다음과 같은 도구와 환경이 필요합니다:

### 필수 도구
- API 서버와 마이너 버전 차이가 1 이내인 kubectl
- 작동하는 Kubernetes 클러스터 (EKS, minikube, kind 등)

### 로컬 개발 환경 설정

```bash
# minikube 설치 (로컬 개발용)
curl -LO https://storage.googleapis.com/minikube/releases/latest/minikube-linux-amd64
sudo install minikube-linux-amd64 /usr/local/bin/minikube

# 클러스터 시작
minikube start

# 클러스터 상태 확인
kubectl cluster-info

# 컨트롤 플레인 구성 요소 확인
kubectl get pods -n kube-system
```

## 클러스터 아키텍처 개요

> **핵심 개념**: Kubernetes 클러스터는 컨트롤 플레인과 워커 노드로 구성되며, 각각 특정 역할을 담당하는 여러 구성 요소로 이루어져 있습니다.

Kubernetes 클러스터는 컨테이너화된 애플리케이션을 실행하기 위한 일련의 노드(가상 또는 물리적 머신)로 구성됩니다. 클러스터는 크게 컨트롤 플레인과 워커 노드로 나뉩니다.

### 클러스터 아키텍처 다이어그램

![컨트롤 플레인의 kube-apiserver를 중심으로 etcd, 스케줄러, 컨트롤러 매니저가 연결되고 각 워커 노드의 kubelet, kube-proxy, 컨테이너 런타임이 파드를 실행하는 구조를 보여준다.](../.gitbook/assets/ko-core-01-cluster-architecture-0.png)

[🔍 인터랙티브 다이어그램 보기](https://www.atomai.click/kubernetes-docs/archmaps/ko-core-01-cluster-architecture-0.html)

**컨트롤 플레인 구성 요소**:
- **kube-apiserver**: Kubernetes API를 노출하는 프론트엔드
- **etcd**: Kubernetes API 상태를 저장하는 키-값 저장소
- **kube-scheduler**: 새로 생성된 파드를 실행할 노드 선택
- **kube-controller-manager**: 클러스터 상태를 관리하는 컨트롤러 실행
- **cloud-controller-manager**: 클라우드 제공업체 API와 상호 작용

**워커 노드 구성 요소**:
- **kubelet**: 각 노드에서 실행되는 에이전트, 컨테이너 실행 관리
- **kube-proxy**: 네트워크 규칙 유지 및 연결 포워딩
- **컨테이너 런타임**: 컨테이너 실행 (containerd, CRI-O 등)

## 컨트롤 플레인 구성 요소

컨트롤 플레인은 Kubernetes 클러스터의 "두뇌" 역할을 하며, 클러스터의 전반적인 상태를 관리하고 제어합니다. 컨트롤 플레인 구성 요소는 일반적으로 전용 머신에서 실행되며, 고가용성을 위해 여러 인스턴스로 복제될 수 있습니다.

### 컨트롤 플레인 구성 요소 상세 설명

| 구성 요소 | 주요 기능 | 통신 대상 | 고가용성 구성 |
|----------|----------|----------|-------------|
| **kube-apiserver** | - Kubernetes API 제공<br>- 인증 및 권한 부여<br>- API 요청 처리 | - 모든 구성 요소<br>- etcd | 여러 인스턴스로 수평 확장 |
| **etcd** | - 클러스터 데이터 저장<br>- 분산 키-값 저장소<br>- 일관성 보장 | - kube-apiserver | 다중 노드 클러스터 |
| **kube-scheduler** | - 파드 배치 결정<br>- 노드 리소스 평가<br>- 어피니티/안티-어피니티 적용 | - kube-apiserver | 액티브-스탠바이 구성 |
| **kube-controller-manager** | - 노드 컨트롤러<br>- 레플리케이션 컨트롤러<br>- 엔드포인트 컨트롤러<br>- 서비스 어카운트 컨트롤러 | - kube-apiserver | 액티브-스탠바이 구성 |
| **cloud-controller-manager** | - 클라우드 제공업체 통합<br>- 노드 라이프사이클<br>- 라우팅 및 로드 밸런싱 | - kube-apiserver<br>- 클라우드 API | 액티브-스탠바이 구성 |

### 컨트롤 플레인 통신 흐름

1. 사용자 또는 컨트롤러가 kube-apiserver에 요청 전송
2. kube-apiserver가 인증, 권한 부여 및 승인 수행
3. kube-apiserver가 etcd에서 데이터 읽기/쓰기
4. 컨트롤러와 스케줄러가 kube-apiserver를 통해 클러스터 상태 감시
5. kubelet이 kube-apiserver에 노드 상태 보고

### kube-apiserver

kube-apiserver는 Kubernetes API를 노출하는 컨트롤 플레인의 프론트엔드입니다. 모든 내부 및 외부 요청은 이 API 서버를 통해 처리됩니다.

**주요 기능**:
- REST API 제공
- 인증 및 권한 부여
- 요청 검증 및 처리
- etcd와의 통신
- 수평적 확장 가능 (여러 인스턴스로 확장 가능)

**주요 플래그 및 구성 옵션**:
```bash
# 기본 구성 예시
kube-apiserver \
  --advertise-address=192.168.1.10 \
  --allow-privileged=true \
  --authorization-mode=Node,RBAC \
  --client-ca-file=/etc/kubernetes/pki/ca.crt \
  --enable-admission-plugins=NodeRestriction \
  --enable-bootstrap-token-auth=true \
  --etcd-servers=https://127.0.0.1:2379 \
  --etcd-cafile=/etc/kubernetes/pki/etcd/ca.crt \
  --etcd-certfile=/etc/kubernetes/pki/apiserver-etcd-client.crt \
  --etcd-keyfile=/etc/kubernetes/pki/apiserver-etcd-client.key \
  --kubelet-client-certificate=/etc/kubernetes/pki/apiserver-kubelet-client.crt \
  --kubelet-client-key=/etc/kubernetes/pki/apiserver-kubelet-client.key \
  --service-account-key-file=/etc/kubernetes/pki/sa.pub \
  --service-account-signing-key-file=/etc/kubernetes/pki/sa.key \
  --service-account-issuer=https://kubernetes.default.svc.cluster.local \
  --service-cluster-ip-range=10.96.0.0/12 \
  --tls-cert-file=/etc/kubernetes/pki/apiserver.crt \
  --tls-private-key-file=/etc/kubernetes/pki/apiserver.key
```

**API 서버 보안**:
- TLS 인증서를 통한 보안 통신
- 다양한 인증 방식 지원 (X.509 인증서, 서비스 계정 토큰, OIDC, 웹훅 등)
- RBAC(Role-Based Access Control)을 통한 권한 관리
- 어드미션 컨트롤러를 통한 요청 검증 및 변경

### etcd

etcd는 Kubernetes API 상태를 저장하는 일관성 있고 고가용성을 갖춘 키-값 저장소입니다. Kubernetes의 "소스 오브 트루스(source of truth)"로 작동합니다.

**주요 특징**:
- 분산 시스템
- 강한 일관성 (Raft 합의 알고리즘 사용)
- 고가용성 (여러 노드로 구성 가능)
- 안전한 데이터 저장
- 워치(watch) 기능으로 변경 사항 모니터링

**etcd 클러스터 구성**:
```bash
# etcd 클러스터 구성 예시 (3노드)
etcd \
  --name etcd-1 \
  --initial-advertise-peer-urls https://192.168.1.11:2380 \
  --listen-peer-urls https://192.168.1.11:2380 \
  --listen-client-urls https://192.168.1.11:2379,https://127.0.0.1:2379 \
  --advertise-client-urls https://192.168.1.11:2379 \
  --initial-cluster-token etcd-cluster \
  --initial-cluster etcd-1=https://192.168.1.11:2380,etcd-2=https://192.168.1.12:2380,etcd-3=https://192.168.1.13:2380 \
  --initial-cluster-state new \
  --data-dir=/var/lib/etcd \
  --cert-file=/etc/kubernetes/pki/etcd/server.crt \
  --key-file=/etc/kubernetes/pki/etcd/server.key \
  --trusted-ca-file=/etc/kubernetes/pki/etcd/ca.crt \
  --client-cert-auth=true \
  --peer-cert-file=/etc/kubernetes/pki/etcd/peer.crt \
  --peer-key-file=/etc/kubernetes/pki/etcd/peer.key \
  --peer-trusted-ca-file=/etc/kubernetes/pki/etcd/ca.crt \
  --peer-client-cert-auth=true
```

**etcd 백업 및 복구**:
```bash
# etcd 백업
ETCDCTL_API=3 etcdctl snapshot save snapshot.db \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/etc/kubernetes/pki/etcd/ca.crt \
  --cert=/etc/kubernetes/pki/etcd/server.crt \
  --key=/etc/kubernetes/pki/etcd/server.key

# etcd 복구
etcdutl snapshot restore snapshot.db \
  --bump-revision=1000000000 --mark-compacted \
  --data-dir=/var/lib/etcd-restore \
  --name=etcd-1 \
  --initial-cluster=etcd-1=https://192.168.1.11:2380 \
  --initial-cluster-token=etcd-cluster \
  --initial-advertise-peer-urls=https://192.168.1.11:2380
```

**etcd 성능 최적화**:
- 디스크 I/O 최적화 (SSD 사용 권장)
- 적절한 메모리 할당
- 정기적인 압축 및 조각 모음
- 클러스터 크기에 따른 적절한 etcd 노드 수 설정 (일반적으로 3 또는 5)

#### 2026년 7월 업데이트: etcd v3.7.0 릴리스

2026년 7월 8일 SIG etcd가 etcd v3.7.0을 릴리스했습니다. 주요 변경 사항:

- **RangeStream**: 대용량 Range 응답 전체를 메모리에 버퍼링하지 않고 청크 단위로 스트리밍하는 기능 (오랫동안 요청되어 온 기능)
- **성능 개선**: keys-only Range 요청 최적화, 더 빠르고 안정적인 리스(lease) 처리
- 레거시 v2store 잔재 완전 제거 및 protobuf 전면 개편
- 핵심 의존성 bbolt v1.5.0, raft v3.7.0 포함

자세한 내용은 [공식 발표](https://kubernetes.io/blog/2026/07/08/announcing-etcd-3.7/)와 [etcd v3.7 체인지로그](https://github.com/etcd-io/etcd/blob/main/CHANGELOG/CHANGELOG-3.7.md)를 참고하세요.

#### 2026년 11월 업데이트: Amazon EKS Provisioned Control Plane의 24 GB etcd

관리형 서비스에서는 etcd 용량도 제공 티어에 따라 달라집니다. 2026년 11월 11일 Amazon EKS Provisioned Control Plane의 4XL·8XL 티어가 기존 16 GB에서 늘어난 **24 GB etcd 데이터베이스**를 제공한다고 발표되었습니다. etcd 데이터베이스가 가득 차면 클러스터 객체를 추가·변경할 수 없으므로, 대규모 AI/ML 학습·추론, 배치 처리, CI/CD처럼 많은 객체를 만들고 갱신하는 워크로드에 여유 공간을 더해줍니다. EKS 1.34 이상에서 4XL·8XL 티어를 선택하면 적용되고, 해당 티어의 기존 클러스터는 추가 조치 없이 자동으로 확대되며, Provisioned Control Plane이 제공되는 모든 상용(commercial) 리전에서 사용할 수 있습니다. 자세한 내용은 [발표](https://aws.amazon.com/about-aws/whats-new/2026/11/amazon-eks-provisioned-control-plane-larger-etcd-database/)를 참고하세요.

### kube-scheduler

kube-scheduler는 새로 생성된 파드를 실행할 노드를 선택하는 컨트롤 플레인 구성 요소입니다.

**스케줄링 과정**:
1. **필터링**: 파드를 실행할 수 있는 노드 식별
   - 리소스 요구사항 (CPU, 메모리)
   - 노드 셀렉터, 노드 어피니티
   - 테인트(taint)와 톨러레이션(toleration)
   - 볼륨 제약 조건

2. **스코어링**: 적합한 노드에 점수 부여
   - 리소스 사용률
   - 파드 간 어피니티/안티-어피니티
   - 데이터 지역성
   - 노드 간 부하 분산

3. **바인딩**: 최적의 노드에 파드 할당

**스케줄러 구성**:
```bash
# 기본 구성 예시
kube-scheduler \
  --kubeconfig=/etc/kubernetes/scheduler.conf \
  --leader-elect=true \
  --v=2
```

**스케줄러 프로필 및 플러그인**:
- 기본 스케줄러 프로필
- 사용자 정의 스케줄러 프로필
- 스케줄러 확장 포인트 (필터, 스코어, 바인드 등)
- 다중 스케줄러 지원

**스케줄링 정책**:
```yaml
# 스케줄링 정책 예시
apiVersion: kubescheduler.config.k8s.io/v1
kind: KubeSchedulerConfiguration
profiles:
- schedulerName: default-scheduler
  pluginConfig:
  - name: NodeResourcesFit
    args:
      scoringStrategy:
        type: MostAllocated
        resources:
        - name: cpu
          weight: 1
        - name: memory
          weight: 1
```

### kube-controller-manager

kube-controller-manager는 여러 컨트롤러 프로세스를 실행하는 컨트롤 플레인 구성 요소입니다. 각 컨트롤러는 클러스터의 특정 측면을 관리합니다.

**주요 컨트롤러**:
- **노드 컨트롤러**: 노드 상태 모니터링 및 대응
- **레플리케이션 컨트롤러**: 파드 복제본 수 유지
- **EndpointSlice 컨트롤러**: EndpointSlice에 Service 백엔드 기록
- **서비스 어카운트 & 토큰 컨트롤러**: 기본 ServiceAccount를 생성하고 명시적으로 요청한 레거시 토큰 Secret을 관리하며, 현재 파드는 단기 TokenRequest 토큰 사용
- **잡 컨트롤러**: 일회성 작업 관리
- **크론잡 컨트롤러**: 예약된 작업 관리
- **데몬셋 컨트롤러**: 모든 노드에 특정 파드 실행 보장
- **스테이트풀셋 컨트롤러**: 상태 유지 애플리케이션 관리
- **PV 컨트롤러**: 영구 볼륨 관리
- **네임스페이스 컨트롤러**: 네임스페이스 수명 주기 관리
- **가비지 컬렉터**: 종속성이 없는 객체 정리

**컨트롤러 매니저 구성**:
```bash
# 기본 구성 예시
kube-controller-manager \
  --kubeconfig=/etc/kubernetes/controller-manager.conf \
  --leader-elect=true \
  --use-service-account-credentials=true \
  --root-ca-file=/etc/kubernetes/pki/ca.crt \
  --service-account-private-key-file=/etc/kubernetes/pki/sa.key \
  --cluster-signing-cert-file=/etc/kubernetes/pki/ca.crt \
  --cluster-signing-key-file=/etc/kubernetes/pki/ca.key \
  --controllers=*,bootstrapsigner,tokencleaner
```

**컨트롤러 동작 방식**:
1. 컨트롤러는 API 서버를 통해 클러스터 상태를 지속적으로 감시
2. 현재 상태와 원하는 상태 간의 차이 감지
3. 차이를 해소하기 위한 작업 수행
4. 상태 변경 사항을 API 서버에 보고

### cloud-controller-manager

cloud-controller-manager는 클라우드별 컨트롤 로직을 포함하는 컨트롤 플레인 구성 요소입니다. 이를 통해 Kubernetes 코어와 클라우드 제공업체의 API를 분리할 수 있습니다.

**주요 컨트롤러**:
- **노드 컨트롤러**: 클라우드 제공자 API를 통해 노드 상태 확인
- **라우트 컨트롤러**: 클라우드 환경에서 라우트 설정
- **서비스 컨트롤러**: 클라우드 로드 밸런서 생성, 업데이트, 삭제

클라우드 스토리지 프로비저닝·연결은 CSI 컨트롤러가, 마운트는 kubelet과 CSI 노드 플러그인이 담당합니다. 이는 cloud-controller-manager의 역할이 아닙니다.

**클라우드 제공업체별 구현**:
- AWS Cloud Controller Manager
- Azure Cloud Controller Manager
- GCP Cloud Controller Manager
- OpenStack Cloud Controller Manager
- vSphere Cloud Controller Manager

**클라우드 컨트롤러 매니저 구성**:
```bash
# AWS 클라우드 컨트롤러 매니저 예시
cloud-controller-manager \
  --cloud-provider=aws \
  --cloud-config=/etc/kubernetes/cloud-config \
  --kubeconfig=/etc/kubernetes/cloud-controller-manager.conf \
  --leader-elect=true
```

**클라우드 컨트롤러 매니저 장점**:
- 클라우드 제공업체별 코드와 Kubernetes 코어 분리
- 클라우드 제공업체가 자체 기능을 독립적으로 개발 가능
- Kubernetes 코어 변경 없이 클라우드 기능 추가 가능
## 노드 구성 요소

노드는 Kubernetes 클러스터의 워커 머신으로, 컨테이너화된 애플리케이션을 실행합니다. 각 노드는 컨트롤 플레인에 의해 관리되며, 여러 구성 요소로 이루어져 있습니다.

### kubelet

kubelet은 각 노드에서 실행되는 에이전트로, 파드 내 컨테이너가 실행되도록 관리합니다. kubelet은 다양한 메커니즘을 통해 파드 스펙(PodSpec)을 받아 컨테이너가 해당 스펙에 따라 정상적으로 실행되도록 보장합니다.

**주요 기능**:
- PodSpec에 따라 컨테이너 실행
- 컨테이너 상태 모니터링 및 보고
- 컨테이너 라이프사이클 관리
- 볼륨 마운트 관리
- 노드 상태 보고
- 컨테이너 헬스 체크 수행

**kubelet 구성**:
```bash
# 기본 구성 예시
kubelet \
  --kubeconfig=/etc/kubernetes/kubelet.conf \
  --config=/var/lib/kubelet/config.yaml \
  --container-runtime-endpoint=unix:///run/containerd/containerd.sock
```

**kubelet 구성 파일 예시**:
```yaml
# /var/lib/kubelet/config.yaml
apiVersion: kubelet.config.k8s.io/v1beta1
kind: KubeletConfiguration
address: 0.0.0.0
authentication:
  anonymous:
    enabled: false
  webhook:
    cacheTTL: 2m0s
    enabled: true
  x509:
    clientCAFile: /etc/kubernetes/pki/ca.crt
authorization:
  mode: Webhook
  webhook:
    cacheAuthorizedTTL: 5m0s
    cacheUnauthorizedTTL: 30s
cgroupDriver: systemd
clusterDomain: cluster.local
cpuManagerPolicy: none
evictionHard:
  memory.available: 100Mi
  nodefs.available: 10%
  nodefs.inodesFree: 5%
failSwapOn: true
healthzBindAddress: 127.0.0.1
healthzPort: 10248
```

**정적 파드**: 아래 매니페스트는 구성 일부이며 완전한 컨트롤 플레인 설치가 아닙니다. 호스트 네트워크, 인증서, 마운트, 전체 API 서버 구성이 추가로 필요합니다.
kubelet은 API 서버를 통하지 않고 직접 관리하는 정적 파드를 실행할 수 있습니다. 이는 주로 컨트롤 플레인 구성 요소를 실행하는 데 사용됩니다.

```yaml
# /etc/kubernetes/manifests/kube-apiserver.yaml
apiVersion: v1
kind: Pod
metadata:
  name: kube-apiserver
  namespace: kube-system
spec:
  containers:
  - name: kube-apiserver
    image: registry.k8s.io/kube-apiserver:v1.37.1
    command:
    - kube-apiserver
    - --advertise-address=192.168.1.10
    # ... 추가 플래그
```

### kube-proxy

kube-proxy는 각 노드에서 실행되는 네트워크 프록시로, Kubernetes 서비스 개념의 구현을 담당합니다. 노드의 네트워크 규칙을 유지하고 연결 포워딩을 수행합니다.

**주요 기능**:
- 서비스 IP 및 포트에 대한 네트워크 규칙 유지
- 연결 포워딩
- 로드 밸런싱 구현
- 서비스 디스커버리 지원

**작동 모드**:
1. **iptables**: Linux 기본 모드로 커널 패킷 처리 규칙 설정
2. **nftables**: v1.33부터 Stable이며 커널·CNI 호환성 확인 필요
3. **IPVS**: v1.35부터 사용 중단된 레거시 Linux 모드로 지원되는 대안으로 전환 필요
4. **kernelspace**: Windows 모드

기존 `userspace` 모드는 제거되었습니다. 일부 네트워크 구현은 kube-proxy를 완전히 대체합니다.

**kube-proxy 구성**:
```bash
# 기본 구성 예시
kube-proxy \
  --config=/var/lib/kube-proxy/config.conf \
  --hostname-override=node1
```

**kube-proxy 구성 파일 예시**:
```yaml
# /var/lib/kube-proxy/config.conf
apiVersion: kubeproxy.config.k8s.io/v1alpha1
kind: KubeProxyConfiguration
bindAddress: 0.0.0.0
clientConnection:
  acceptContentTypes: ""
  burst: 10
  contentType: application/vnd.kubernetes.protobuf
  kubeconfig: /var/lib/kube-proxy/kubeconfig.conf
  qps: 5
clusterCIDR: 10.244.0.0/16
configSyncPeriod: 15m0s
conntrack:
  maxPerCore: 32768
  min: 131072
  tcpCloseWaitTimeout: 1h0m0s
  tcpEstablishedTimeout: 24h0m0s
enableProfiling: false
healthzBindAddress: 0.0.0.0:10256
hostnameOverride: node1
iptables:
  masqueradeAll: false
  masqueradeBit: 14
  minSyncPeriod: 0s
  syncPeriod: 30s
ipvs:
  excludeCIDRs: null
  minSyncPeriod: 0s
  scheduler: ""
  syncPeriod: 30s
mode: "iptables"
```

**IPVS vs iptables 모드 비교**:

| 특성 | iptables 모드 | IPVS 모드 |
|------|--------------|-----------|
| 성능 | 서비스 수가 많을 때 성능 저하 | 대규모 클러스터에서 더 나은 성능 |
| 로드 밸런싱 알고리즘 | 기본적으로 백엔드를 무작위 선택 | 다양한 알고리즘 지원 (rr, lc, dh, sh, sed, nq) |
| 구현 | 네트워크 패킷 필터링 체인 | 해시 테이블 기반 |
| 커널 요구사항 | 기본 커널 모듈 | IPVS 커널 모듈 필요 |

### 컨테이너 런타임

컨테이너 런타임은 컨테이너를 실행하는 소프트웨어입니다. Kubernetes는 Container Runtime Interface(CRI)를 통해 다양한 컨테이너 런타임을 지원합니다.

**주요 컨테이너 런타임**:
1. **containerd**: 경량 컨테이너 런타임 (현재 가장 널리 사용됨)
2. **CRI-O**: Kubernetes를 위해 특별히 설계된 경량 런타임
3. **Docker Engine**: cri-dockerd 같은 외부 CRI 어댑터가 필요하며 내장 dockershim은 v1.24에서 제거되었습니다. Docker로 빌드한 OCI 이미지는 containerd/CRI-O에서도 실행됩니다.

**컨테이너 런타임 계층 구조**:

![Kubernetes가 CRI(Container Runtime Interface)를 통해 containerd와 CRI-O 같은 컨테이너 런타임을 호출하고, 이들이 각각 runc와 crun을 사용해 컨테이너를 실행하는 계층 구조를 보여준다.](../.gitbook/assets/ko-core-01-cluster-architecture-1.png)

[🔍 인터랙티브 다이어그램 보기](https://www.atomai.click/kubernetes-docs/archmaps/ko-core-01-cluster-architecture-1.html)

**containerd 1.x 구성 예시** (2.x는 플러그인 ID가 다르므로 설치 버전에 맞는 기본 구성을 생성하세요):
```toml
# /etc/containerd/config.toml
version = 2

[plugins]
  [plugins."io.containerd.grpc.v1.cri"]
    sandbox_image = "registry.k8s.io/pause:3.10"
    [plugins."io.containerd.grpc.v1.cri".containerd]
      default_runtime_name = "runc"
      [plugins."io.containerd.grpc.v1.cri".containerd.runtimes]
        [plugins."io.containerd.grpc.v1.cri".containerd.runtimes.runc]
          runtime_type = "io.containerd.runc.v2"
          [plugins."io.containerd.grpc.v1.cri".containerd.runtimes.runc.options]
            SystemdCgroup = true
```

**CRI-O 구성 예시**:
```toml
# /etc/crio/crio.conf
[crio]
root = "/var/lib/containers/storage"
runroot = "/var/run/containers/storage"
storage_driver = "overlay"
storage_option = ["overlay.mountopt=nodev"]

[crio.runtime]
default_runtime = "runc"
conmon = "/usr/bin/conmon"
conmon_cgroup = "pod"
cgroup_manager = "systemd"

[crio.image]
pause_image = "registry.k8s.io/pause:3.10"
```

### 애드온 구성 요소

애드온은 Kubernetes 클러스터의 기능을 확장하는 추가 구성 요소입니다. 일부 중요한 애드온은 다음과 같습니다:

1. **CNI 네트워크 플러그인**: 파드 네트워킹 구현
   - Calico, Cilium, Flannel 등

2. **DNS**: 클러스터 내 DNS 서비스 제공
   - CoreDNS (기본)

3. **대시보드**: 웹 기반 UI 제공
   - Headlamp (Kubernetes Dashboard는 보관 상태로 유지 관리 종료)

4. **인그레스 컨트롤러**: HTTP/HTTPS 라우팅 관리
   - Traefik, HAProxy 등

5. **메트릭 서버**: 리소스 사용량 메트릭 수집
   - Metrics Server

6. **로깅 및 모니터링**: 로그 수집 및 모니터링
   - Prometheus, Grafana, Elasticsearch, Fluentd, Kibana 등

**CoreDNS 구성 예시**:
```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: coredns
  namespace: kube-system
data:
  Corefile: |
    .:53 {
        errors
        health {
            lameduck 5s
        }
        ready
        kubernetes cluster.local in-addr.arpa ip6.arpa {
            pods insecure
            fallthrough in-addr.arpa ip6.arpa
            ttl 30
        }
        prometheus :9153
        forward . /etc/resolv.conf {
            max_concurrent 1000
        }
        cache 30
        loop
        reload
        loadbalance
    }
```

**Calico CNI 구성 예시**:
```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: calico-config
  namespace: kube-system
data:
  calico_backend: "bird"
  cni_network_config: |-
    {
      "name": "k8s-pod-network",
      "cniVersion": "0.3.1",
      "plugins": [
        {
          "type": "calico",
          "log_level": "info",
          "datastore_type": "kubernetes",
          "nodename": "__KUBERNETES_NODE_NAME__",
          "mtu": __CNI_MTU__,
          "ipam": {
            "type": "calico-ipam"
          },
          "policy": {
            "type": "k8s"
          },
          "kubernetes": {
            "kubeconfig": "__KUBECONFIG_FILEPATH__"
          }
        },
        {
          "type": "portmap",
          "snat": true,
          "capabilities": {"portMappings": true}
        }
      ]
    }
```
## 클러스터 통신 경로

Kubernetes 클러스터 내에서는 여러 구성 요소 간의 통신이 이루어집니다. 이러한 통신 경로를 이해하는 것은 클러스터 설계, 보안 및 문제 해결에 중요합니다.

### 컨트롤 플레인 내부 통신

![kube-scheduler, kube-controller-manager, cloud-controller-manager가 모두 kube-apiserver를 통해 클러스터 상태를 읽고 쓰며, kube-apiserver만이 etcd와 직접 통신하는 구조를 보여준다.](../.gitbook/assets/ko-core-01-cluster-architecture-2.png)

[🔍 인터랙티브 다이어그램 보기](https://www.atomai.click/kubernetes-docs/archmaps/ko-core-01-cluster-architecture-2.html)

컨트롤 플레인 구성 요소 간의 통신은 다음과 같습니다:

1. **kube-apiserver와 etcd**: kube-apiserver는 클러스터 상태를 저장하고 검색하기 위해 etcd와 통신합니다.
   - 프로토콜: gRPC
   - 포트: 2379/TCP
   - 보안: TLS 인증서 기반 인증

2. **kube-scheduler와 kube-apiserver**: kube-scheduler는 파드 스케줄링을 위해 kube-apiserver와 통신합니다.
   - 프로토콜: HTTPS
   - 포트: 6443/TCP (kube-apiserver)
   - 보안: TLS 인증서 기반 인증

3. **kube-controller-manager와 kube-apiserver**: 컨트롤러는 클러스터 상태를 감시하고 변경하기 위해 kube-apiserver와 통신합니다.
   - 프로토콜: HTTPS
   - 포트: 6443/TCP (kube-apiserver)
   - 보안: TLS 인증서 기반 인증

4. **cloud-controller-manager와 kube-apiserver**: 클라우드 컨트롤러는 클러스터 상태를 감시하고 클라우드 리소스를 관리하기 위해 kube-apiserver와 통신합니다.
   - 프로토콜: HTTPS
   - 포트: 6443/TCP (kube-apiserver)
   - 보안: TLS 인증서 기반 인증

### 컨트롤 플레인과 노드 간 통신

![kubelet·kube-proxy가 API 서버를 감시하고, API 서버는 별도로 kubelet에 로그·exec·포트 포워딩을 요청하는 통신 구조를 보여준다.](../.gitbook/assets/ko-core-01-cluster-architecture-3.png)

[🔍 인터랙티브 다이어그램 보기](https://www.atomai.click/kubernetes-docs/archmaps/ko-core-01-cluster-architecture-3.html)

컨트롤 플레인과 노드 간의 통신은 다음과 같습니다:

1. **kube-apiserver → kubelet**: API 서버는 로그, exec/attach, 포트 포워딩을 위해 kubelet API를 호출합니다.
   - 프로토콜: HTTPS
   - 포트: 10250/TCP (kubelet)
   - 보안: TLS 인증서 기반 인증

2. **kubelet과 kube-apiserver**: kubelet은 할당된 PodSpec 감시, 노드 등록, 노드·파드 상태 및 이벤트 보고를 위해 kube-apiserver와 통신합니다.
   - 프로토콜: HTTPS
   - 포트: 6443/TCP (kube-apiserver)
   - 보안: TLS 인증서 기반 인증

3. **kube-proxy와 kube-apiserver**: kube-proxy는 서비스 정보를 가져오기 위해 kube-apiserver와 통신합니다.
   - 프로토콜: HTTPS
   - 포트: 6443/TCP (kube-apiserver)
   - 보안: TLS 인증서 기반 인증

### 노드 간 통신

![서로 다른 노드에 배치된 파드들이 CNI 네트워크 플러그인을 통해 NAT 없이 서로 통신하는 구조를 보여준다.](../.gitbook/assets/ko-core-01-cluster-architecture-4.png)

[🔍 인터랙티브 다이어그램 보기](https://www.atomai.click/kubernetes-docs/archmaps/ko-core-01-cluster-architecture-4.html)

노드 간의 통신은 다음과 같습니다:

1. **파드 간 통신**: 파드는 CNI 플러그인이 제공하는 네트워크를 통해 서로 통신합니다.
   - 프로토콜: 애플리케이션에 따라 다름 (TCP, UDP 등)
   - 포트: 애플리케이션에 따라 다름
   - 보안: 네트워크 정책으로 제어 가능

2. **노드 간 파드 통신**: 서로 다른 노드에 있는 파드 간의 통신은 CNI 플러그인에 의해 처리됩니다.
   - 프로토콜: 애플리케이션에 따라 다름 (TCP, UDP 등)
   - 포트: 애플리케이션에 따라 다름
   - 보안: 네트워크 정책으로 제어 가능

### 외부 통신

![클러스터 외부의 클라이언트가 kube-apiserver를 통해 클러스터를 제어하거나, Service/Ingress를 거쳐 파드에 도달하는 두 가지 외부 접근 경로를 보여준다.](../.gitbook/assets/ko-core-01-cluster-architecture-5.png)

[🔍 인터랙티브 다이어그램 보기](https://www.atomai.click/kubernetes-docs/archmaps/ko-core-01-cluster-architecture-5.html)

클러스터 외부와의 통신은 다음과 같습니다:

1. **클라이언트와 kube-apiserver**: 사용자 및 외부 시스템은 kube-apiserver를 통해 클러스터와 상호 작용합니다.
   - 프로토콜: HTTPS
   - 포트: 6443/TCP (kube-apiserver)
   - 보안: TLS 인증서, 토큰, 사용자 인증 등

2. **외부 트래픽과 서비스**: 외부 트래픽은 NodePort, LoadBalancer 서비스 또는 인그레스를 통해 클러스터 내 애플리케이션에 접근합니다.
   - 프로토콜: HTTP, HTTPS, TCP, UDP 등
   - 포트: 서비스 구성에 따라 다름
   - 보안: 인그레스 컨트롤러, 서비스 구성에 따라 다름

### 통신 보안

Kubernetes 클러스터 내 통신의 보안은 다음과 같은 방법으로 구현됩니다:

1. **TLS 인증서**: 모든 컨트롤 플레인 구성 요소 간의 통신은 TLS 인증서로 암호화됩니다.
2. **인증 및 권한 부여**: API 서버에 대한 모든 요청은 인증 및 권한 부여 과정을 거칩니다.
3. **네트워크 정책**: 파드 간 통신은 네트워크 정책을 통해 제한할 수 있습니다.
4. **암호화된 시크릿**: etcd에 저장되는 시크릿은 암호화할 수 있습니다.

**API 데이터 저장 시 암호화 예시** (API 서버에 `--encryption-provider-config`를 설정하고 기존 Secret도 다시 저장해야 암호화됨):
```yaml
apiVersion: apiserver.config.k8s.io/v1
kind: EncryptionConfiguration
resources:
  - resources:
    - secrets
    providers:
    - aescbc:
        keys:
        - name: key1
          secret: <base64-encoded-key>
    - identity: {}
```

### 고가용성 클러스터 구성

고가용성(HA) Kubernetes 클러스터는 단일 장애점을 제거하고 서비스 중단 없이 운영을 계속할 수 있도록 설계되었습니다.

### 컨트롤 플레인 고가용성

컨트롤 플레인의 고가용성은 다음과 같은 방법으로 구현됩니다:

1. **다중 컨트롤 플레인 노드**: 일반적으로 3개 또는 5개의 컨트롤 플레인 노드를 배포하여 중복성 제공
2. **etcd 클러스터**: 여러 etcd 인스턴스로 구성된 클러스터 배포 (일반적으로 3개 또는 5개)
3. **로드 밸런서**: API 서버 앞에 로드 밸런서를 배치하여 트래픽 분산

**고가용성 컨트롤 플레인 아키텍처**:

![로드 밸런서가 3개의 컨트롤 플레인 노드로 트래픽을 분산하고, 각 노드가 kube-apiserver, etcd, kube-scheduler, kube-controller-manager를 동일하게 갖춰 단일 장애점을 없애는 구조를 보여준다.](../.gitbook/assets/ko-core-01-cluster-architecture-6.png)

[🔍 인터랙티브 다이어그램 보기](https://www.atomai.click/kubernetes-docs/archmaps/ko-core-01-cluster-architecture-6.html)

**etcd 클러스터 구성**:

![3개의 etcd 노드가 서로 완전 연결(mesh)되어 Raft 합의로 데이터 일관성을 유지하는 etcd 클러스터 구성을 보여준다.](../.gitbook/assets/ko-core-01-cluster-architecture-7.png)

[🔍 인터랙티브 다이어그램 보기](https://www.atomai.click/kubernetes-docs/archmaps/ko-core-01-cluster-architecture-7.html)

### 워커 노드 고가용성

워커 노드의 고가용성은 다음과 같은 방법으로 구현됩니다:

1. **다중 워커 노드**: 여러 워커 노드에 워크로드 분산
2. **노드 자동 복구**: 클라우드 제공업체의 자동 복구 기능 활용
3. **자동 확장**: 클러스터 자동 확장기를 통한 노드 자동 확장
4. **다중 가용 영역**: 여러 가용 영역에 노드 배포

**워커 노드 분산 배포**:

![여러 워커 노드를 3개의 가용 영역에 나누어 배치함으로써 하나의 가용 영역 장애가 전체 클러스터에 영향을 주지 않도록 하는 구조를 보여준다.](../.gitbook/assets/ko-core-01-cluster-architecture-8.png)

[🔍 인터랙티브 다이어그램 보기](https://www.atomai.click/kubernetes-docs/archmaps/ko-core-01-cluster-architecture-8.html)

### 애플리케이션 고가용성

애플리케이션의 고가용성은 다음과 같은 방법으로 구현됩니다:

1. **레플리카셋/디플로이먼트**: 여러 파드 복제본 실행
2. **파드 분산 규칙**: 파드 안티-어피니티를 통해 여러 노드에 파드 분산
3. **PodDisruptionBudget**: 계획된 중단 시 최소 가용성 보장
4. **서비스 및 로드 밸런싱**: 트래픽을 여러 파드에 분산

**파드 안티-어피니티 예시**:
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-server
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web-server
  template:
    metadata:
      labels:
        app: web-server
    spec:
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
          - labelSelector:
              matchExpressions:
              - key: app
                operator: In
                values:
                - web-server
            topologyKey: "kubernetes.io/hostname"
      containers:
      - name: web-server
        image: nginx:1.30.6
```

**PodDisruptionBudget 예시**:
```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web-server-pdb
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: web-server
```

### 재해 복구 전략

Kubernetes 클러스터의 재해 복구 전략은 다음과 같은 방법으로 구현됩니다:

1. **etcd 백업 및 복구**: 정기적인 etcd 데이터 백업 및 복구 절차 수립
2. **다중 리전 배포**: 여러 리전에 클러스터 배포
3. **클러스터 페더레이션**: 여러 클러스터를 연합하여 관리
4. **지속적인 백업**: 애플리케이션 데이터의 지속적인 백업

**etcd 백업 스크립트 예시**:
```bash
#!/bin/bash
ETCDCTL_API=3 etcdctl snapshot save /backup/etcd-snapshot-$(date +%Y%m%d-%H%M%S).db \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/etc/kubernetes/pki/etcd/ca.crt \
  --cert=/etc/kubernetes/pki/etcd/server.crt \
  --key=/etc/kubernetes/pki/etcd/server.key
```

**etcd 복구 절차 (자체 관리형 클러스터)**:

1. `etcdutl snapshot status`로 스냅샷을 확인하고 위 예시처럼 호환되는 `etcdutl`로 새 데이터 디렉토리에 복원합니다.
2. 데이터 디렉토리 전환 전에 클러스터 운영 절차에 따라 모든 API 서버와 해당 etcd 프로세스를 중지합니다. kubelet만 중지해도 기존 정적 파드 컨테이너는 종료되지 않습니다.
3. 여러 멤버를 복구할 때는 같은 스냅샷을 각 멤버의 고유 이름·피어 URL과 동일한 전체 `--initial-cluster` 목록으로 복원합니다. 위 단일 멤버 예시는 HA 복구 절차가 아닙니다.
4. Kubernetes watch 캐시를 위해 `--bump-revision`과 `--mark-compacted`를 사용합니다. 증가량은 스냅샷 이후 리비전을 초과하도록 정하며 위 값은 예시입니다.
5. etcd 정적 파드의 hostPath를 복원 디렉토리로 변경하고 etcd를 재시작합니다. 쿼럼·상태 확인 후 API 서버와 컨트롤러를 재시작하고 검증 완료까지 원본 데이터와 백업을 보관합니다.

[etcd 복구 문서](https://etcd.io/docs/v3.6/op-guide/recovery/)를 따르세요. EKS 사용자는 관리형 컨트롤 플레인의 etcd를 직접 운영하거나 복구하지 않습니다.

## 클러스터 네트워킹

Kubernetes 네트워킹은 파드, 서비스, 외부 세계 간의 통신을 가능하게 하는 핵심 구성 요소입니다. Kubernetes 네트워킹 모델은 모든 파드가 고유한 IP 주소를 가지며, NAT 없이 서로 통신할 수 있다는 것을 기본 전제로 합니다.

### 네트워킹 모델

Kubernetes 네트워킹 모델은 다음과 같은 요구사항을 가집니다:

1. **파드 간 통신**: 모든 파드는 NAT 없이 다른 모든 파드와 통신할 수 있어야 함
2. **노드와 파드 간 통신**: 노드 에이전트는 해당 노드의 파드와 통신할 수 있어야 함
3. **파드와 외부 간 통신**: 외부 연결은 라우팅, 필요한 NAT, 보안·egress 정책에 따라 달라지며 모든 파드의 인터넷 접근이 필수인 것은 아님

### CNI (Container Network Interface)

CNI는 Kubernetes에서 네트워킹을 구현하기 위한 표준 인터페이스입니다. 다양한 CNI 플러그인이 있으며, 각각 다른 기능과 성능 특성을 가집니다.

**주요 CNI 플러그인**:

1. **Calico**: BGP 기반 네트워킹, 네트워크 정책 지원
   - 특징: 고성능, 네트워크 정책, 암호화, eBPF 지원
   - 사용 사례: 대규모 클러스터, 보안이 중요한 환경

2. **Cilium**: eBPF 기반 네트워킹 및 보안
   - 특징: L3-L7 보안 정책, 고성능, 관찰성
   - 사용 사례: 마이크로서비스, 보안이 중요한 환경

3. **Flannel**: 간단한 오버레이 네트워크
   - 특징: 설정 간단, 가벼움
   - 사용 사례: 소규모 클러스터, 개발 환경

4. **Weave Net (역사적 예시)**: 2024년 6월에 프로젝트가 보관 상태로 전환되었으므로 새 배포에는 유지 관리되는 대안을 검토하세요.

**CNI 구성 예시 (Calico)**:
```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: calico-config
  namespace: kube-system
data:
  calico_backend: "bird"
  cni_network_config: |-
    {
      "name": "k8s-pod-network",
      "cniVersion": "0.3.1",
      "plugins": [
        {
          "type": "calico",
          "log_level": "info",
          "datastore_type": "kubernetes",
          "nodename": "__KUBERNETES_NODE_NAME__",
          "mtu": __CNI_MTU__,
          "ipam": {
            "type": "calico-ipam"
          },
          "policy": {
            "type": "k8s"
          },
          "kubernetes": {
            "kubeconfig": "__KUBECONFIG_FILEPATH__"
          }
        },
        {
          "type": "portmap",
          "snat": true,
          "capabilities": {"portMappings": true}
        }
      ]
    }
```

### 서비스 네트워킹

Kubernetes 서비스는 파드 집합에 대한 안정적인 엔드포인트를 제공합니다. 서비스는 ClusterIP, NodePort, LoadBalancer, ExternalName 등 여러 유형이 있습니다.

**서비스 네트워킹 구성 요소**:

1. **ClusterIP**: 클러스터 내부에서만 접근 가능한 가상 IP
2. **kube-proxy**: 서비스 IP에 대한 트래픽을 파드로 라우팅
3. **CoreDNS**: 서비스 디스커버리를 위한 DNS 서비스

**서비스 네트워킹 흐름**:
```
클라이언트 -> kube-proxy가 설정한 커널 규칙 (ClusterIP DNAT) -> 파드
```

**서비스 예시**:
```yaml
apiVersion: v1
kind: Service
metadata:
  name: my-service
spec:
  selector:
    app: my-app
  ports:
  - port: 80
    targetPort: 8080
  type: ClusterIP
```

### 인그레스 네트워킹

인그레스는 클러스터 외부에서 클러스터 내부 서비스로의 HTTP 및 HTTPS 라우팅을 관리합니다. 인그레스 컨트롤러는 인그레스 리소스를 구현하는 역할을 합니다.

**주요 인그레스 컨트롤러**:
1. **유지 관리되는 Ingress/Gateway 컨트롤러**: 수명 주기와 Gateway API 지원 확인
2. **AWS Load Balancer Controller**: Ingress용 ALB 프로비저닝
3. **Traefik**: 클라우드 네이티브 엣지 라우터
4. **HAProxy Ingress**: HAProxy 기반 인그레스 컨트롤러

**인그레스 네트워킹 흐름**:
```
클라이언트 -> 인그레스 컨트롤러 -> 서비스 -> 파드
```

커뮤니티 ingress-nginx는 2026년 3월에 유지 관리가 종료되었습니다([공지](https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/)). 이 예시는 `traefik` IngressClass를 가진 Traefik 컨트롤러 설치가 필요하며 `/app` 경로를 그대로 전달합니다.

**인그레스 예시**:
```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: my-ingress
spec:
  ingressClassName: traefik
  rules:
  - host: example.com
    http:
      paths:
      - path: /app
        pathType: Prefix
        backend:
          service:
            name: my-service
            port:
              number: 80
```

### 네트워크 정책

네트워크 정책은 파드 간의 통신을 제어하는 방법을 제공합니다. 기본적으로 모든 파드는 서로 통신할 수 있지만, 네트워크 정책을 사용하면 이를 제한할 수 있습니다.

**네트워크 정책 예시**:
```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: db-network-policy
spec:
  podSelector:
    matchLabels:
      role: db
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - podSelector:
        matchLabels:
          role: frontend
    ports:
    - protocol: TCP
      port: 3306
  egress:
  - to:
    - podSelector:
        matchLabels:
          role: monitoring
    ports:
    - protocol: TCP
      port: 9090
```

### 네트워크 문제 해결

Kubernetes 네트워킹 문제를 해결하기 위한 일반적인 도구와 명령어:

1. **ping, traceroute**: 기본적인 네트워크 연결 테스트
2. **tcpdump**: 네트워크 패킷 캡처 및 분석
3. **netstat, ss**: 네트워크 연결 상태 확인
4. **nslookup, dig**: DNS 조회 테스트
5. **kubectl exec**: 파드 내에서 네트워크 명령 실행

**네트워크 디버깅 예시**:
```bash
# 파드 내에서 네트워크 연결 테스트
kubectl exec -it <pod-name> -- ping <target-ip>

# 파드 내에서 DNS 조회 테스트
kubectl exec -it <pod-name> -- nslookup <service-name>

# 파드 내에서 네트워크 패킷 캡처
kubectl exec -it <pod-name> -- tcpdump -i eth0 -n

# 서비스 엔드포인트 확인
kubectl get endpointslices -l kubernetes.io/service-name=<service-name>
```

## 클러스터 스토리지

Kubernetes 스토리지는 컨테이너화된 애플리케이션에 데이터 지속성을 제공합니다. Kubernetes는 다양한 스토리지 옵션과 추상화를 제공하여 애플리케이션이 스토리지를 효율적으로 사용할 수 있게 합니다.

### 스토리지 아키텍처

Kubernetes 스토리지 아키텍처는 다음과 같은 구성 요소로 이루어져 있습니다:

1. **볼륨**: 파드 내의 컨테이너에 마운트할 수 있는 디렉토리
2. **영구 볼륨 (PV)**: 클러스터의 스토리지 리소스
3. **영구 볼륨 클레임 (PVC)**: 사용자의 스토리지 요청
4. **스토리지 클래스**: 스토리지의 "클래스" 또는 유형을 정의
5. **CSI (Container Storage Interface)**: 스토리지 시스템과의 표준 인터페이스

**스토리지 아키텍처 흐름**:

![파드가 볼륨 마운트, PVC, PV를 거쳐 실제 CSI 스토리지 드라이버에 도달하는 쿠버네티스 스토리지 추상화 흐름을 보여준다.](../.gitbook/assets/ko-core-01-cluster-architecture-9.png)

[🔍 인터랙티브 다이어그램 보기](https://www.atomai.click/kubernetes-docs/archmaps/ko-core-01-cluster-architecture-9.html)

### 볼륨 유형

Kubernetes는 다양한 유형의 볼륨을 지원합니다:

1. **임시 볼륨**:
   - **emptyDir**: 빈 디렉토리로 시작하며, 파드가 삭제되면 함께 삭제됨
   - **configMap**: ConfigMap을 볼륨으로 마운트
   - **secret**: Secret을 볼륨으로 마운트
   - **downwardAPI**: 파드 및 컨테이너 정보를 파일로 노출

2. **영구 볼륨**:
   - **CSI 기반 클라우드 블록 스토리지**: AWS EBS, Azure Disk, GCE Persistent Disk (레거시 인트리 구현은 제거됨)
   - **nfs**: NFS 볼륨
   - **csi**: CSI 드라이버를 통한 볼륨

**볼륨 예시**:
```yaml
apiVersion: v1
kind: Pod
metadata:
  name: test-pd
spec:
  containers:
  - name: test-container
    image: nginx
    volumeMounts:
    - mountPath: /test-pd
      name: test-volume
  volumes:
  - name: test-volume
    persistentVolumeClaim:
      claimName: test-pvc
```

### 영구 볼륨 및 클레임

영구 볼륨(PV)은 관리자가 프로비저닝하거나 스토리지 클래스를 통해 동적으로 프로비저닝되는 클러스터의 스토리지 리소스입니다. 영구 볼륨 클레임(PVC)은 사용자의 스토리지 요청입니다.

먼저 IAM 권한을 갖춘 EBS CSI 드라이버를 설치하세요. 아래 정적 PV의 볼륨 ID와 가용 영역은 실제 기존 EBS 볼륨에 맞게 변경합니다. EBS는 Fargate에서 마운트할 수 없으며 EKS Auto Mode는 `ebs.csi.eks.amazonaws.com`을 사용합니다.

**영구 볼륨 예시**:
```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: pv-example
spec:
  capacity:
    storage: 10Gi
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: standard
  csi:
    driver: ebs.csi.aws.com
    volumeHandle: vol-0123456789abcdef0
    fsType: ext4
  nodeAffinity:
    required:
      nodeSelectorTerms:
      - matchExpressions:
        - key: topology.kubernetes.io/zone
          operator: In
          values: [ap-northeast-2a]
```

**영구 볼륨 클레임 예시**:
```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: pvc-example
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 5Gi
  storageClassName: standard
```

### 스토리지 클래스

스토리지 클래스는 관리자가 제공하는 스토리지의 "클래스"를 설명합니다. 스토리지 클래스를 사용하면 PVC가 요청될 때 동적으로 PV를 프로비저닝할 수 있습니다.

**스토리지 클래스 예시**:
```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: standard
provisioner: ebs.csi.aws.com
parameters:
  type: gp3
  csi.storage.k8s.io/fstype: ext4
  encrypted: "true"
reclaimPolicy: Delete
allowVolumeExpansion: true
volumeBindingMode: WaitForFirstConsumer
```

### CSI (Container Storage Interface)

CSI는 Kubernetes와 스토리지 시스템 간의 표준 인터페이스를 제공합니다. CSI를 통해 스토리지 제공업체는 Kubernetes 코드를 수정하지 않고도 자체 스토리지 드라이버를 개발할 수 있습니다.

**CSI 아키텍처**:

![Kubernetes가 표준 인터페이스인 CSI를 통해 CSI 드라이버를 호출하고, 드라이버가 실제 스토리지 시스템과 통신하는 구조를 보여준다.](../.gitbook/assets/ko-core-01-cluster-architecture-10.png)

[🔍 인터랙티브 다이어그램 보기](https://www.atomai.click/kubernetes-docs/archmaps/ko-core-01-cluster-architecture-10.html)

**CSI 드라이버 배포 예시**:
```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: ebs-sc
provisioner: ebs.csi.aws.com
parameters:
  type: gp3
  csi.storage.k8s.io/fstype: ext4
  encrypted: "true"
volumeBindingMode: WaitForFirstConsumer
```

### 스토리지 모범 사례

Kubernetes 스토리지 사용에 대한 모범 사례:

1. **적절한 스토리지 유형 선택**: 워크로드 특성에 맞는 스토리지 유형 선택
2. **동적 프로비저닝 사용**: 스토리지 클래스를 통한 동적 프로비저닝 활용
3. **적절한 접근 모드 선택**: 워크로드 요구사항에 맞는 접근 모드 선택
4. **리소스 요청 및 제한 설정**: 적절한 스토리지 용량 요청
5. **백업 및 복구 전략 수립**: 중요 데이터에 대한 백업 및 복구 전략 마련
6. **스토리지 모니터링**: 스토리지 사용량 및 성능 모니터링
## 클러스터 확장성

Kubernetes 클러스터의 확장성은 클러스터가 증가하는 부하와 요구사항을 처리할 수 있는 능력을 의미합니다. 확장성은 수평적 확장(스케일 아웃)과 수직적 확장(스케일 업) 두 가지 방식으로 구현될 수 있습니다.

### 클러스터 규모 제한

업스트림 [대규모 클러스터 지침](https://kubernetes.io/docs/setup/best-practices/cluster-large/)은 노드 5,000개, 전체 파드 150,000개, 전체 컨테이너 300,000개, 노드당 파드 110개를 검증된 지원 범위로 설명합니다. 이 기준은 동시에 적용되며 보편적인 API 하드 리밋이 아닙니다. 일반적인 파드당 컨테이너 20개 제한은 없습니다. Service 용량은 주소 범위와 데이터 플레인에 따라 달라지고 클라우드 네트워킹 한도·할당량은 더 낮을 수 있습니다.

### 수평적 확장

수평적 확장은 더 많은 노드를 추가하여 클러스터의 용량을 늘리는 방식입니다.

**노드 자동 확장**:
Kubernetes 클러스터 자동 확장기(Cluster Autoscaler)는 워크로드 요구사항에 따라 노드 수를 자동으로 조정합니다.

```yaml
# AWS Auto Scaling Group 태그 예시
tags:
  k8s.io/cluster-autoscaler/enabled: "true"
  k8s.io/cluster-autoscaler/my-cluster: "owned"
```

**Cluster Autoscaler Deployment 일부 (v1.36 클러스터 예시)**: 클러스터 마이너 버전과 일치하는 패치 릴리스를 선택하세요. ServiceAccount, Kubernetes RBAC, 전용 IAM 역할이 추가로 필요하며 이 예시는 완전한 설치 매니페스트가 아닙니다.
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cluster-autoscaler
  namespace: kube-system
spec:
  replicas: 1
  selector:
    matchLabels:
      app: cluster-autoscaler
  template:
    metadata:
      labels:
        app: cluster-autoscaler
    spec:
      containers:
      - name: cluster-autoscaler
        image: registry.k8s.io/autoscaling/cluster-autoscaler:v1.36.1
        command:
        - ./cluster-autoscaler
        - --cloud-provider=aws
        - --nodes=2:10:my-asg-group
        - --scale-down-unneeded-time=10m
```

**Karpenter**:
Karpenter는 AWS에서 개발한 새로운 노드 자동 확장 도구로, 더 빠르고 효율적인 노드 프로비저닝을 제공합니다.

```yaml
apiVersion: karpenter.sh/v1
kind: NodePool
metadata:
  name: default
spec:
  template:
    spec:
      requirements:
        - key: karpenter.sh/capacity-type
          operator: In
          values: ["spot", "on-demand"]
      nodeClassRef:
        group: karpenter.k8s.aws
        kind: EC2NodeClass
        name: default-class
  limits:
    cpu: 1000
    memory: 1000Gi
---
apiVersion: karpenter.k8s.aws/v1
kind: EC2NodeClass
metadata:
  name: default-class
spec:
  role: KarpenterNodeRole-my-cluster
  amiSelectorTerms:
    - alias: al2023@latest
  subnetSelectorTerms:
    - tags:
        karpenter.sh/discovery: my-cluster
  securityGroupSelectorTerms:
    - tags:
        karpenter.sh/discovery: my-cluster
```

### 수직적 확장

워크로드 수직 확장은 파드 CPU·메모리 요청량을 조정합니다. VPA는 기반 노드 크기를 변경하지 않으며 노드 용량은 별도로 확보해야 합니다.

**Vertical Pod Autoscaler (VPA)**:
VPA는 파드의 CPU 및 메모리 요청을 자동으로 조정합니다.

```yaml
apiVersion: autoscaling.k8s.io/v1
kind: VerticalPodAutoscaler
metadata:
  name: my-app-vpa
spec:
  targetRef:
    apiVersion: "apps/v1"
    kind: Deployment
    name: my-app
  updatePolicy:
    updateMode: "Recreate"
  resourcePolicy:
    containerPolicies:
    - containerName: '*'
      minAllowed:
        cpu: 100m
        memory: 50Mi
      maxAllowed:
        cpu: 1
        memory: 500Mi
```

### 애플리케이션 확장

애플리케이션 수준에서의 확장은 파드 복제본 수를 조정하여 구현됩니다.

**Horizontal Pod Autoscaler (HPA)**:
HPA는 CPU 사용률이나 사용자 정의 메트릭에 따라 파드 복제본 수를 자동으로 조정합니다.

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: my-app-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: my-app
  minReplicas: 2
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 80
```

**KEDA (Kubernetes Event-driven Autoscaling)**:
KEDA는 이벤트 기반 자동 확장을 제공하여 다양한 이벤트 소스에 기반한 확장을 가능하게 합니다.

```yaml
apiVersion: keda.sh/v1alpha1
kind: ScaledObject
metadata:
  name: my-app-scaledobject
spec:
  scaleTargetRef:
    name: my-app
  minReplicaCount: 0
  maxReplicaCount: 10
  triggers:
  - type: kafka
    metadata:
      bootstrapServers: kafka.svc:9092
      consumerGroup: my-group
      topic: my-topic
      lagThreshold: "10"
```

### 확장성 모범 사례

Kubernetes 클러스터 확장성을 위한 모범 사례:

1. **리소스 요청 및 제한 설정**: 모든 파드에 적절한 리소스 요청 및 제한 설정
2. **노드 풀 전략**: 워크로드 특성에 맞는 여러 노드 풀 구성
3. **자동 확장 구성**: 클러스터 자동 확장기, HPA, VPA 적절히 구성
4. **효율적인 파드 배치**: 노드 어피니티, 파드 어피니티/안티-어피니티 활용
5. **클러스터 모니터링**: 리소스 사용량 및 성능 지속적 모니터링
6. **부하 테스트**: 확장 전략 검증을 위한 정기적인 부하 테스트

## 클러스터 보안

Kubernetes 클러스터 보안은 여러 계층에서 구현되어야 합니다. 이는 인증, 권한 부여, 네트워크 정책, 파드 보안 등을 포함합니다.

### 인증 (Authentication)

Kubernetes API 서버에 대한 접근을 인증하는 방법:

1. **X.509 인증서**: TLS 클라이언트 인증서를 사용한 인증
2. **서비스 계정 토큰**: 파드 내에서 API 서버 접근을 위한 토큰
3. **OpenID Connect (OIDC)**: 외부 ID 제공자를 통한 인증
4. **웹훅 토큰 인증**: 외부 인증 서비스를 통한 인증
5. **인증 프록시**: 인증 프록시를 통한 인증

**kubeconfig 예시**:
```yaml
apiVersion: v1
kind: Config
clusters:
- name: my-cluster
  cluster:
    certificate-authority-data: <CA-DATA>
    server: https://api.my-cluster.example.com
users:
- name: admin
  user:
    client-certificate-data: <CERT-DATA>
    client-key-data: <KEY-DATA>
contexts:
- name: my-context
  context:
    cluster: my-cluster
    user: admin
current-context: my-context
```

### 권한 부여 (Authorization)

인증된 사용자의 작업을 제어하는 방법:

1. **RBAC (Role-Based Access Control)**: 역할 기반 접근 제어
2. **ABAC (Attribute-Based Access Control)**: 속성 기반 접근 제어
3. **Node Authorization**: 노드에 대한 특별한 권한 부여
4. **Webhook Authorization**: 외부 서비스를 통한 권한 부여

**RBAC 예시**:
```yaml
# 역할 정의
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  namespace: default
  name: pod-reader
rules:
- apiGroups: [""]
  resources: ["pods"]
  verbs: ["get", "watch", "list"]
---
# 역할 바인딩
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: read-pods
  namespace: default
subjects:
- kind: User
  name: jane
  apiGroup: rbac.authorization.k8s.io
roleRef:
  kind: Role
  name: pod-reader
  apiGroup: rbac.authorization.k8s.io
```

### 네트워크 보안

클러스터 내 네트워크 트래픽을 보호하는 방법:

1. **네트워크 정책**: 파드 간 통신 제어
2. **암호화된 통신**: TLS를 통한 통신 암호화
3. **서비스 메시**: Istio, Linkerd 등을 통한 고급 네트워크 보안

**네트워크 정책 예시**:
```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  - Egress
```

### 파드 보안

파드 수준에서의 보안 구현:

1. **파드 보안 컨텍스트**: 파드 및 컨테이너 수준의 보안 설정
2. **파드 보안 표준**: 파드 보안 요구사항 정의
3. **seccomp 프로필**: 시스템 호출 제한
4. **AppArmor/SELinux**: 강제적 접근 제어

**파드 보안 컨텍스트 예시**:
```yaml
apiVersion: v1
kind: Pod
metadata:
  name: security-context-pod
spec:
  securityContext:
    runAsUser: 1000
    runAsGroup: 3000
    fsGroup: 2000
  containers:
  - name: app
    image: myapp:1.0
    securityContext:
      allowPrivilegeEscalation: false
      capabilities:
        drop:
        - ALL
```

### 시크릿 관리

민감한 정보를 안전하게 관리하는 방법:

1. **Kubernetes 시크릿**: 기본 시크릿 리소스 사용
2. **암호화된 etcd**: etcd에 저장된 시크릿 암호화
3. **외부 시크릿 관리**: HashiCorp Vault, AWS Secrets Manager 등 활용

**암호화된 etcd 구성 예시**:
```yaml
apiVersion: apiserver.config.k8s.io/v1
kind: EncryptionConfiguration
resources:
  - resources:
    - secrets
    providers:
    - aescbc:
        keys:
        - name: key1
          secret: <base64-encoded-key>
    - identity: {}
```

### 보안 모범 사례

Kubernetes 클러스터 보안을 위한 모범 사례:

1. **최소 권한 원칙**: 필요한 최소한의 권한만 부여
2. **정기적인 업데이트**: 클러스터 및 구성 요소 정기적 업데이트
3. **네트워크 분리**: 네트워크 정책을 통한 파드 간 통신 제한
4. **이미지 보안**: 신뢰할 수 있는 이미지만 사용, 취약점 스캐닝 구현
5. **감사 로깅**: 클러스터 활동에 대한 감사 로그 활성화
6. **보안 벤치마크**: CIS 벤치마크 등 보안 표준 준수

## 클러스터 업그레이드

Kubernetes 클러스터 업그레이드는 새로운 기능, 보안 패치, 버그 수정을 적용하기 위해 필요합니다. 업그레이드는 신중하게 계획하고 실행해야 합니다.

### 2026년 8월 업데이트: Kubernetes v1.37 "Garhwal" 정식 릴리스

2026년 8월 26일 [Kubernetes v1.37 "Garhwal"](https://kubernetes.io/blog/2026/08/26/kubernetes-v1-37-release/)이 예정대로 정식 릴리스되었습니다. 이번 릴리스에는 총 67개의 개선 사항이 포함되었으며, 그중 16개가 Stable, 23개가 Beta로 승격되었고 27개가 Alpha로 도입되었으며 1개는 사용 중단·제거 항목입니다. 주요 내용:

- **파드 인증서와 ClusterTrustBundle의 Stable 승격**: 서비스 어카운트 토큰 대신 워크로드에 X.509 인증서를 자동 발급·로테이션하는 PodCertificate 기능과 신뢰 앵커(trust anchor) 배포용 ClusterTrustBundle이 표준 기능이 되었습니다 ([상세 글](https://kubernetes.io/blog/2026/08/28/kubernetes-v1-37-pod-certificates-and-cluster-trust-bundles/))
- **Metrics API(metrics.k8s.io) GA**: `kubectl top`과 HPA가 사용하는 리소스 메트릭 API가 정식(stable) 버전으로 승격되었습니다 ([상세 글](https://kubernetes.io/blog/2026/08/27/kubernetes-v1-37-metrics-api-ga/))
- 그 외 **Stable**: DRA(Dynamic Resource Allocation) 기능 다수, watchcache 초기화 복원력 개선 등 / **Beta**: HPA scale-to-zero, 매니페스트 기반 어드미션 컨트롤 구성 등 / **Alpha**: 파드 수준 체크포인트·복원 등
- **사용 중단(deprecation)**: kube-dns와 `kubectl run --filename/-f`가 사용 중단되었고, v1.35부터 사용 중단된 kube-proxy `ipvs` 모드는 v1.40 기본 비활성화·v1.43 제거 일정이 제시되었으며([KEP-5495](https://kep.k8s.io/5495)), 정적(static) 파드의 Secret/ConfigMap 참조가 금지되었습니다. cgroup v1 지원 제거도 계속 진행 중입니다.

업그레이드 전에는 [공식 릴리스 노트](https://github.com/kubernetes/kubernetes/blob/master/CHANGELOG/CHANGELOG-1.37.md)에서 사용 중단·제거 항목을 반드시 확인하세요.

### 2026년 9월 업데이트: v1.37.1 등 정기 패치 릴리스

2026년 9월 23일 지원 중인 전체 마이너 버전에 대한 패치 릴리스 [v1.37.1](https://github.com/kubernetes/kubernetes/releases/tag/v1.37.1), v1.36.5, v1.35.9, v1.34.12가 공개되었습니다. v1.37.1은 Go 1.26.8 빌드 전환과 함께 `spec.deviceSelector`가 없는 DeviceTaintRule이 모든 DRA 디바이스를 스케줄 불가로 만들던 버그, Windows kube-proxy(winkernel)가 포트 매핑 없는 HNS 로드 밸런서를 만나면 종료되던 패닉 등을 수정한 일반 버그 픽스 릴리스입니다.

같은 주 공개된 v1.37 기능 심층 글로는 [PVC의 마지막 사용 시점 추적(베타)](https://kubernetes.io/blog/2026/09/21/kubernetes-v1-37-pvc-last-used-time/)이 있습니다. `PersistentVolumeClaimUnusedSinceTime` 기능 게이트가 베타(기본 활성화)로 승격되어, PVC 보호 컨트롤러가 각 PVC에 `Unused` 조건을 추가해 실행 중인 파드가 참조하지 않는 고아 PVC를 별도 도구 없이 식별할 수 있습니다.
### 2026년 9월 업데이트: v1.37 주요 기능 심층 소개

2026년 9월 14~16일 Kubernetes 블로그에 v1.37 기능을 심층 소개하는 글이 연이어 게시되었습니다:

- **[Memory QoS Beta 승격](https://kubernetes.io/blog/2026/09/14/kubernetes-v1-37-memory-qos-graduates-to-beta/)**: `MemoryQoS` 기능 게이트가 Beta로 승격되어 v1.37 kubelet에서 기본 활성화됩니다. cgroup v2 Linux 노드에서 메모리 컨트롤러를 통해 커널에 컨테이너 메모리 처리 힌트를 제공합니다. 다만 기본 kubelet 설정은 `memory.high`/`memory.min`/`memory.low` 값을 쓰지 않으므로, `memoryThrottlingFactor` 등을 명시적으로 설정하기 전까지 동작 변화는 없습니다.
- **[파드 수준 리소스 매니저 Beta 승격](https://kubernetes.io/blog/2026/09/15/kubernetes-v1-37-pod-level-resource-managers-beta/)** (기본 비활성화): kubelet의 Topology Manager, CPU Manager, Memory Manager가 파드 수준 리소스 선언(`.spec.resources`)을 직접 사용해 NUMA 정렬 배치를 결정합니다. 주 컨테이너에는 전용 코어를 할당하면서 경량 사이드카는 파드 격리 풀에 배치하는 하이브리드 할당이 가능해집니다.
- **[컨테이너 스토리지 보안 강화](https://kubernetes.io/blog/2026/09/16/kubernetes-v1-37-hardening-container-storage/)**: `emptyDir` 권한 모드와 바인드 마운트 옵션(`noexec`, `nosuid`, `nodev`)이 도입되어, 쓰기 가능한 볼륨에서 임의 바이너리 실행을 금지하는 등의 보안 정책을 우회 수단 없이 Kubernetes에서 직접 구현할 수 있습니다.

### 2026년 10월 업데이트: v1.37.2 등 정기 패치 릴리스

2026년 10월 28일 지원 중인 전체 마이너 버전에 대한 패치 릴리스 [v1.37.2](https://github.com/kubernetes/kubernetes/releases/tag/v1.37.2), v1.36.6, v1.35.10, v1.34.13이 공개되었습니다. v1.37.2는 유출된 eMudhra 중간 CA 인증서를 더 이상 신뢰하지 않는 Go 1.26.10 빌드로 전환했으며, `NoExecute` 디바이스 테인트(DeviceTaintRule)가 DRA 확장 리소스를 사용하는 파드를 축출하지 못하던 버그, 최근 삭제된 Job과 같은 이름으로 재생성된 Job이 조정(reconcile)되지 않을 수 있던 문제, kube-proxy가 이미 충분히 큰 `nf_conntrack_max` sysctl 값을 낮추려 하던 1.36 회귀를 수정하고, kube-apiserver가 요청 헤더 값을 최대 16384개까지 수용하도록 해 그룹이 약 500개 이상인 가장(impersonation)·프록시 사용자가 HTTP 431로 거부되는 문제를 예방했습니다. v1.34.13은 2026년 10월 27일 지원 종료(EOL)된 1.34 라인의 마지막 패치입니다.

### 2026년 11월 업데이트: v1.38.0-beta.0 공개

[Kubernetes v1.38.0-beta.0](https://github.com/kubernetes/kubernetes/releases/tag/v1.38.0-beta.0)이 2026년 11월 6일 공개되었습니다(Go 1.27.3 빌드). v1.38 사이클의 첫 베타이며, [v1.38 릴리스 일정](https://www.kubernetes.dev/resources/release/)상 11월 중순 code freeze를 거쳐 v1.38.0 GA는 2026년 12월 16일로 예정되어 있습니다. 베타 태그는 테스트용 프리릴리스이며 프로덕션 버전이 아닙니다.

### 2026년 11월 업데이트: v1.38 Sneak Peek

2026년 11월 23일 Kubernetes 블로그에 [Kubernetes v1.38 Sneak Peek](https://kubernetes.io/blog/2026/11/23/kubernetes-v1-38-sneak-peek/)이 게시되었습니다. v1.38 릴리스 전의 계획 소개 글이므로 실제 릴리스에서 내용이 바뀔 수 있습니다. 주요 내용:

- **Breaking change — cgroup driver**: v1.38 kubelet은 기본적으로 CRI를 통해 컨테이너 런타임이 권장하는 cgroup driver를 가져오며, 재시도 후에도 런타임에서 cgroup driver를 얻지 못하면 오류로 종료됩니다
- **Breaking change — Pod 수준 리소스와 swap**: cgroup v2 Linux 노드에서 Pod 수준 리소스를 사용하는 파드는 swap 제한이 Pod 수준 설정 기준으로 적용되는 등 swap 동작이 바뀝니다
- **Stable 승격 예정**: Pod 수준 리소스(Pod 단위 CPU·메모리·hugepages 요청/제한), kubectl 사용자 설정 파일 kuberc, DRA partitionable devices
- **신규(Alpha)**: EvictionRequest API — PDB를 대체하지 않으면서 애플리케이션과 컨트롤러가 축출을 조율할 수 있는 API
- **진행 중**: cgroup v1 지원 제거 작업과 웹훅 virtual resources, kubectl WebSocket 옵트아웃 환경 변수 제거 등 사용 중단·제거 항목

### 2026년 11월 업데이트: v1.37.3 등 정기 패치 릴리스

2026년 11월 25일 지원 중인 전체 마이너 버전에 대한 패치 릴리스 [v1.37.3](https://github.com/kubernetes/kubernetes/releases/tag/v1.37.3), v1.36.7, v1.35.11이 공개되었습니다. 정기 버그 수정 패치 릴리스이며, 업그레이드 전 각 라인의 CHANGELOG에서 변경 사항을 확인하세요.

### 2026년 12월 업데이트: v1.38.0-rc.0 공개

v1.38 사이클의 첫 릴리스 후보(release candidate) [Kubernetes v1.38.0-rc.0](https://github.com/kubernetes/kubernetes/releases/tag/v1.38.0-rc.0)이 2026년 12월 4일 공개되었으며, v1.38.0 GA는 예정대로 2026년 12월 16일을 목표로 합니다. 같은 날 v1.39.0-alpha.0이 공개되어 v1.39 개발 사이클이 시작되었습니다. 릴리스 후보 역시 테스트용 프리릴리스이며 프로덕션 버전이 아닙니다.

### 2026년 12월 업데이트: v1.37.4 등 정기 패치 릴리스

2026년 12월 9일 지원 중인 전체 마이너 버전에 대한 패치 릴리스 [v1.37.4](https://github.com/kubernetes/kubernetes/releases/tag/v1.37.4), v1.36.8, v1.35.12가 공개되었습니다. v1.37.4는 CVE-2026-78663, CVE-2026-78661, CVE-2026-97045 등을 해결하는 golang.org/x/net·golang.org/x/text 의존성 업데이트(보안 패치)와 함께, 파싱된 client-go JSONPath 템플릿을 여러 goroutine에서 평가해도 안전하게 만드는 수정, 같은 파드에서 admin access가 있는 ResourceClaim이 뒤따르는 일반 ResourceClaim의 디바이스를 막던 1.34 이래의 DRA 버그 수정, 외부 컨트롤러가 등록한 노드를 kubelet이 Pod admission 전에 먼저 조정(reconcile)해 파드가 잘못 거부되지 않도록 하는 수정 등을 포함합니다.

### 2026년 12월 업데이트: v1.38.0-rc.1 공개

[Kubernetes v1.38.0-rc.1](https://github.com/kubernetes/kubernetes/releases/tag/v1.38.0-rc.1)이 2026년 12월 10일 공개되었습니다. v1.38 라인의 release candidate이며, [v1.38 릴리스 일정](https://www.kubernetes.dev/resources/release/)상 v1.38.0 GA는 2026년 12월 16일로 예정되어 있습니다. RC 태그는 테스트용 프리릴리스이며 프로덕션 버전이 아닙니다.

### 2026년 12월 업데이트: Kubernetes v1.38.0 "The Lotus of the Heart" 정식 릴리스

[Kubernetes v1.38 "The Lotus of the Heart"](https://kubernetes.io/blog/2026/12/16/kubernetes-v1-38-release/)가 2026년 12월 16일 정식(GA) 릴리스되었습니다. 총 69개 개선 사항 중 12개가 Stable, 28개가 Beta로 승격되고 29개가 Alpha로 추가되었습니다. 주요 내용:

- **Stable**: 파드 수준 리소스(`spec.resources`)와 인플레이스 파드 수준 리사이즈(`UpdatePodSandboxResources`를 구현한 containerd/CRI-O 필요), DRA partitionable devices(NVIDIA MIG 등 파티션 단위 할당), kubectl `exec`/`attach`/`cp`/`port-forward`의 SPDY→WebSocket 전환 완료, informer streaming list(5,000노드 테스트에서 P99 파드 목록 지연 약 60초→30초), kuberc(`kubectl.config.k8s.io/v1`)
- **Beta**: 워크로드 인지 스케줄링(WAS) 코어([스케줄링 문서](./08-scheduling-preemption-eviction.md) 참고), gRPC 프로브 TLS 모드, h2c(HTTP/2) 컨테이너 프로브, 컨테이너 stop signal 지정 등
- **Alpha**: 실행 중인 파드에 컨테이너를 추가/제거하는 Dynamic Pods(`pods/dynamic` 서브리소스), EvictionRequest API, 컨테이너별 ulimit, ML-DSA를 포함한 kubelet 인증서 키 알고리즘 설정 등
- **사용 중단·제거**: `metrics.k8s.io/v1alpha1`·`apidiscovery.k8s.io/v2beta1` API 제거, WebSocket 옵트아웃 환경 변수(`KUBECTL_REMOTE_COMMAND_WEBSOCKETS` 등) 제거, `NodeSwap`·`DynamicResourceAllocation` 등 오래 안정화된 feature gate 스위치 제거(업그레이드 전 `--feature-gates`에서 삭제 필요)
- **동작 변경**: cgroup v2 `LimitedSwap` 노드에서 파드 수준 리소스의 memory request=limit이면 swap 미사용, 엄격한 IP/CIDR 검증(leading zero IPv4 등 신규 값 거부)

같은 날 v1.39 개발 사이클이 시작되었으며, 이번 사이클에는 최대 328개 기업·2,762명의 개인이 기여했습니다.

### 업그레이드 전략

Kubernetes 클러스터 업그레이드를 위한 전략:

1. **블루/그린 업그레이드**: 새 버전의 클러스터를 별도로 생성하고 워크로드 마이그레이션
2. **인플레이스 업그레이드**: 기존 클러스터를 직접 업그레이드
3. **카나리 업그레이드**: 일부 노드만 먼저 업그레이드하여 검증

### 업그레이드 순서

Kubernetes 클러스터 업그레이드의 일반적인 순서:

1. **컨트롤 플레인 업그레이드**: kube-apiserver, kube-controller-manager, kube-scheduler, etcd
2. **DNS 및 CNI 업그레이드**: CoreDNS, CNI 플러그인 등 주요 애드온 업그레이드
3. **워커 노드 업그레이드**: 워커 노드 순차적 업그레이드

**kubeadm 업그레이드 순서**:

[해당 버전의 kubeadm 업그레이드 문서](https://kubernetes.io/docs/tasks/administer-cluster/kubeadm/kubeadm-upgrade/)에 따라 대상 마이너 버전의 `pkgs.k8s.io` 패키지 저장소를 설정합니다. 한 번에 한 마이너 버전만 업그레이드하세요.

1. etcd 백업과 애드온 호환성을 확인합니다. 첫 컨트롤 플레인 노드에서 `kubeadm`을 먼저 업그레이드하고 `kubeadm upgrade plan`, `kubeadm upgrade apply <target-version>`을 실행합니다.
2. 추가 컨트롤 플레인 노드는 `kubeadm` 업그레이드 후 `kubeadm upgrade node`를 실행합니다.
3. 각 노드는 kubelet 업그레이드 전에 drain하고 선택한 패치로 kubelet/kubectl 패키지를 업데이트합니다. systemd 구성을 다시 읽고 kubelet을 재시작한 뒤 Ready 확인 후 uncordon합니다.
4. 워커는 `kubeadm` 업그레이드와 `kubeadm upgrade node` 후 drain/kubelet/uncordon 순서를 수행합니다. kubelet 버전은 API 서버보다 높으면 안 됩니다.

### 업그레이드 고려사항

Kubernetes 클러스터 업그레이드 시 고려해야 할 사항:

1. **API 변경사항**: 새 버전에서의 API 변경사항 확인
2. **기능 게이트**: 새로운 기능 게이트 및 기본값 변경 확인
3. **종속성**: CNI, CSI 등 종속 구성 요소의 호환성 확인
4. **다운타임**: 업그레이드 중 예상되는 다운타임 계획
5. **롤백 계획**: 문제 발생 시 롤백 계획 수립

### 업그레이드 모범 사례

Kubernetes 클러스터 업그레이드를 위한 모범 사례:

1. **테스트 환경에서 먼저 테스트**: 프로덕션 환경 업그레이드 전 테스트 환경에서 검증
2. **점진적 업그레이드**: 한 번에 한 마이너 버전씩 업그레이드
3. **백업**: 업그레이드 전 etcd 데이터 백업
4. **문서화**: 업그레이드 절차 및 결과 문서화
5. **모니터링**: 업그레이드 중 및 후 클러스터 상태 모니터링
6. **업그레이드 윈도우**: 트래픽이 적은 시간대에 업그레이드 수행

## Amazon EKS 클러스터 아키텍처

Amazon EKS(Elastic Kubernetes Service)는 AWS에서 제공하는 관리형 Kubernetes 서비스입니다. EKS는 Kubernetes의 기본 기능을 모두 제공하면서도 AWS 서비스와의 통합과 관리 편의성을 추가로 제공합니다.

### EKS 아키텍처 개요

EKS 클러스터는 다음과 같은 구성 요소로 이루어져 있습니다:

1. **EKS 컨트롤 플레인**: AWS에서 관리하는 Kubernetes 컨트롤 플레인
2. **EKS 노드**: 사용자가 관리하는 워커 노드 (EC2 인스턴스)
3. **EKS 관리형 노드 그룹**: AWS에서 관리하는 노드 그룹
4. **EKS Fargate 프로필**: 서버리스 컨테이너 실행 환경
5. **VPC 및 서브넷**: 클러스터 네트워킹을 위한 VPC 및 서브넷

**EKS 아키텍처 다이어그램**:

![AWS가 관리하는 EKS 컨트롤 플레인(kube-apiserver, etcd, 스케줄러)과 사용자가 운영하는 워커 노드, 그리고 IAM/ECR/CloudWatch 등 AWS 서비스 및 VPC 네트워킹이 연동되는 구조를 보여준다.](../.gitbook/assets/ko-core-01-cluster-architecture-11.png)

[🔍 인터랙티브 다이어그램 보기](https://www.atomai.click/kubernetes-docs/archmaps/ko-core-01-cluster-architecture-11.html)

### EKS 컨트롤 플레인

EKS 컨트롤 플레인은 AWS에서 관리하며, 여러 가용 영역에 걸쳐 고가용성을 제공합니다.

**주요 특징**:
1. **관리형 서비스**: AWS에서 컨트롤 플레인 관리 및 업그레이드
2. **고가용성**: 여러 가용 영역에 걸쳐 배포
3. **자동 확장**: 부하에 따라 자동 확장
4. **보안**: AWS 보안 서비스와 통합

### EKS 노드 유형

EKS는 다양한 유형의 노드를 지원합니다:

1. **자체 관리형 노드**: 사용자가 직접 EC2 인스턴스 관리
2. **관리형 노드 그룹**: AWS에서 노드 수명 주기 관리
3. **Fargate**: 서버리스 컨테이너 실행 환경
4. **EKS Auto Mode**: AWS가 컴퓨팅과 통합 인프라 관리
5. **EKS Hybrid Nodes**: 고객이 관리하는 온프레미스 노드

Bottlerocket은 별도 컴퓨팅 관리 유형이 아니라 노드 운영체제입니다.

**관리형 노드 그룹 예시**:
```yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: my-cluster
  region: ap-northeast-2
managedNodeGroups:
  - name: ng-1
    instanceType: m5.large
    desiredCapacity: 3
    minSize: 2
    maxSize: 5
    volumeSize: 80
    privateNetworking: true
    labels:
      role: worker
    tags:
      nodegroup-role: worker
```

### EKS 네트워킹

EKS 네트워킹은 Amazon VPC를 기반으로 하며, 다음과 같은 구성 요소를 포함합니다:

1. **VPC CNI 플러그인**: AWS VPC 네트워킹과의 통합
2. **보안 그룹**: 노드 및 파드 수준의 네트워크 보안
3. **로드 밸런서 통합**: ELB, ALB, NLB와의 통합
4. **VPC 엔드포인트**: AWS 서비스와의 프라이빗 통신

**VPC CNI 애드온 구성 예시** (ConfigMap이 아닌 JSON 구성 값):

```json
{
  "enableNetworkPolicy": "true",
  "env": {
    "WARM_IP_TARGET": "5",
    "MINIMUM_IP_TARGET": "10"
  }
}
```

설치된 애드온의 기존 설정과 병합하고 해당 버전의 스키마를 확인한 후 업데이트하세요. Pod ENI는 `ENABLE_POD_ENI` 환경 변수와 호환 노드, IAM 권한, SecurityGroupPolicy가 추가로 필요하며 ConfigMap 키만으로 활성화되지 않습니다. [네트워크 정책 구성 문서](https://docs.aws.amazon.com/eks/latest/userguide/cni-network-policy-configure.html)를 참고하세요.

### EKS 스토리지

EKS는 다양한 AWS 스토리지 서비스와 통합됩니다:

1. **EBS CSI 드라이버**: Amazon EBS 볼륨 관리
2. **EFS CSI 드라이버**: Amazon EFS 파일 시스템 관리
3. **FSx for Lustre CSI 드라이버**: FSx for Lustre 파일 시스템 관리
4. **S3**: 객체 스토리지

**EBS CSI 드라이버 예시**:
```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: ebs-sc
provisioner: ebs.csi.aws.com
parameters:
  type: gp3
  encrypted: "true"
volumeBindingMode: WaitForFirstConsumer
```

### EKS 보안

EKS는 AWS의 보안 서비스와 통합되어 강력한 보안을 제공합니다:

1. **IAM 통합**: AWS IAM과 Kubernetes RBAC의 통합
2. **VPC 보안**: VPC 보안 그룹 및 네트워크 ACL
3. **AWS KMS**: 시크릿 암호화를 위한 KMS 통합
4. **AWS WAF**: 웹 애플리케이션 방화벽 통합
5. **AWS Shield**: DDoS 보호

**IAM 역할 서비스 계정 예시**:
```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: s3-reader
  namespace: default
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::123456789012:role/s3-reader-role
```

### EKS 모니터링 및 로깅

EKS는 AWS의 모니터링 및 로깅 서비스와 통합됩니다:

1. **CloudWatch Container Insights**: 컨테이너 모니터링
2. **CloudWatch Logs**: 로그 수집 및 분석
3. **X-Ray**: 분산 추적
4. **Prometheus 및 Grafana**: 오픈소스 모니터링 도구 통합

**CloudWatch Container Insights 예시**:
```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: amazon-cloudwatch
---
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: cloudwatch-agent
  namespace: amazon-cloudwatch
spec:
  selector:
    matchLabels:
      name: cloudwatch-agent
  template:
    metadata:
      labels:
        name: cloudwatch-agent
    spec:
      containers:
      - name: cloudwatch-agent
        image: amazon/cloudwatch-agent:1.300073.0b1828
        # ... 추가 구성
```

### EKS 비용 최적화

EKS 클러스터의 비용을 최적화하는 방법:

1. **Spot 인스턴스**: 비용 효율적인 Spot 인스턴스 활용
2. **Fargate**: 서버리스 컨테이너 실행으로 유휴 리소스 비용 절감
3. **자동 확장**: 클러스터 자동 확장기를 통한 리소스 최적화
4. **Graviton 프로세서**: ARM 기반 Graviton 인스턴스 활용
5. **리소스 요청 최적화**: 적절한 리소스 요청 및 제한 설정

**Spot 인스턴스 노드 그룹 예시**:
```yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: my-cluster
  region: ap-northeast-2
managedNodeGroups:
  - name: spot-ng
    instanceTypes: ["m5.large", "m5a.large", "m5d.large", "m5ad.large"]
    spot: true
    desiredCapacity: 3
    minSize: 2
    maxSize: 10
```

## 더 알아보기

이 문서에서 다룬 클러스터 아키텍처에 대한 이해를 더욱 깊게 하려면 다음 주제들을 참조하세요:

- [Kubernetes 소개](../basics/04-kubernetes-introduction.md) - Kubernetes의 기본 개념과 역사
- [파드와 워크로드](./02-pods-and-workloads.md) - 클러스터에서 실행되는 워크로드 관리
- [서비스와 네트워킹](./03-services-networking.md) - 클러스터 내 네트워킹 구성
- [스케줄링, 선점 및 축출](./08-scheduling-preemption-eviction.md) - 노드에 파드를 배치하는 방법
- [클러스터 관리](./09-cluster-administration.md) - 클러스터 운영 및 관리
- [EKS 소개](../eks/01-eks-introduction.md) - Amazon EKS 서비스 개요
- [EKS 클러스터 생성](../eks/02-eks-cluster-creation-part1.md) - EKS 클러스터 생성 방법

### 실습 및 심화 학습

- [Kubernetes 공식 튜토리얼](https://kubernetes.io/docs/tutorials/) - 실습을 통한 학습
- [Kubernetes The Hard Way](https://github.com/kelseyhightower/kubernetes-the-hard-way) - 수동으로 Kubernetes 클러스터 구축하기
- [Cilium 네트워킹](../networking/cilium/01-introduction.md) - 고급 네트워킹 및 보안 기능

## 결론

이 문서에서는 Kubernetes 클러스터의 아키텍처, 주요 구성 요소, 그리고 이들이 어떻게 함께 작동하는지에 대해 자세히 살펴보았습니다. 또한 클러스터의 네트워킹, 스토리지, 확장성, 보안, 업그레이드 등 중요한 측면들을 다루었으며, Amazon EKS 클러스터의 아키텍처에 대해서도 알아보았습니다.

Kubernetes 클러스터의 아키텍처를 이해하는 것은 효과적인 클러스터 설계, 배포, 운영을 위한 기반이 됩니다. 이 지식을 바탕으로 안정적이고 확장 가능하며 보안이 강화된 Kubernetes 환경을 구축할 수 있습니다.

## 퀴즈

이 장에서 배운 내용을 테스트하려면 [클러스터 아키텍처 퀴즈](../quizzes/core/01-cluster-architecture-quiz.md)를 풀어보세요.

## 참고 자료

- [Kubernetes 공식 문서](https://kubernetes.io/docs/)
- [Amazon EKS 문서](https://docs.aws.amazon.com/eks/)
- [Kubernetes The Hard Way](https://github.com/kelseyhightower/kubernetes-the-hard-way)
- [Kubernetes Patterns](https://www.oreilly.com/library/view/kubernetes-patterns/9781492050278/)
- [Kubernetes Up & Running](https://www.oreilly.com/library/view/kubernetes-up-and/9781492046523/)
- [Kubernetes Best Practices](https://www.oreilly.com/library/view/kubernetes-best-practices/9781492056461/)
