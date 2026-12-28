# 신뢰할 수 없는 코드의 실행 격리 경계 선택

> **re:Invent 2026 시리즈**\
> **측정 환경**: Docker 25.0.16, Lambda MicroVMs(`al2023-1` 4.3, ARM_64, 도쿄), Amazon EKS 1.37 Auto Mode의 Nitro Sandboxes(m7g.xlarge, 서울)\
> **측정일**: 2026년 12월 20일 UTC\
> **마지막 업데이트**: 2026년 12월 28일

AI agent가 생성한 코드처럼 검토하지 않은 코드를 실행할 때 첫 번째 설계 결정은 격리 경계입니다. 이 문서는 runc container, AWS Lambda MicroVMs, EKS Nitro Sandboxes의 구조, 설정, 동작 특성을 비교하고 같은 probe application으로 측정한 결과와 한계를 정리합니다.

## 1. 세 경계의 구조

```mermaid
flowchart TB
    subgraph C[Container: runc]
        C1[process] --> CK[host kernel<br/>namespace, cgroup, seccomp]
    end
    subgraph M[Lambda MicroVMs]
        M1[process] --> MK[guest kernel] --> MV[Firecracker VM<br/>AWS가 host 운영]
    end
    subgraph N[EKS Nitro Sandboxes]
        N1[Pod] --> NK[guest kernel] --> NV[Nitro hypervisor VM<br/>사용자 EC2 node]
    end
```

| 항목 | container | Lambda MicroVMs | Nitro Sandboxes (EKS) |
|---|---|---|---|
| 경계 | namespace·cgroup, host kernel 공유 | VM마다 guest kernel | Pod마다 VM과 guest kernel |
| Host 운영 | 사용자 | AWS(instance, network 관리 없음) | 사용자의 EC2 node, 경계는 AWS가 강제 |
| 최대 수명 | 제한 없음 | 8시간(`maximumDurationInSeconds` 28,800) | Pod lifecycle |
| 실행 환경 증명 | 없음 | 측정하지 않음 | Nitro Secure Module attestation |

container가 kernel을 공유하는 상세 내용은 [커널 공유 컨테이너](../kernel/04-containers-share-kernel.md)에서 다룹니다. 같은 probe를 Docker로 실행하면 kernel release와 boot ID가 host와 동일합니다. system call은 host kernel이 직접 처리하므로 kernel 취약점이 있으면 생성된 코드와 이웃 container, host가 같은 kernel로 이어집니다.

## 2. Lambda MicroVMs

### 2.1 이미지와 lifecycle hook

Dockerfile과 application을 zip으로 S3에 올리고 `CreateMicrovmImage`를 호출하면, Lambda가 이미지를 build해 application을 실행한 뒤 memory와 disk snapshot을 만듭니다. `RunMicrovm`은 이 snapshot에서 재개합니다.

```dockerfile
FROM public.ecr.aws/lambda/microvms:al2023-minimal
RUN dnf install -y python3 && dnf clean all
COPY app.py /app/app.py
EXPOSE 8080 9000
CMD ["python3", "/app/app.py"]
```

```json
"hooks": {
  "port": 9000,
  "microvmHooks": {
    "run": "ENABLED", "runTimeoutInSeconds": 2,
    "resume": "ENABLED", "resumeTimeoutInSeconds": 2,
    "suspend": "ENABLED", "suspendTimeoutInSeconds": 5,
    "terminate": "ENABLED", "terminateTimeoutInSeconds": 5
  },
  "microvmImageHooks": {
    "ready": "ENABLED", "readyTimeoutInSeconds": 60,
    "validate": "ENABLED", "validateTimeoutInSeconds": 30
  }
}
```

요청은 MicroVM마다 생기는 HTTPS endpoint에 `CreateMicrovmAuthToken`으로 발급한 token을 `X-aws-proxy-auth` header로 보냅니다.

### 2.2 시작, suspend, resume 측정

```mermaid
sequenceDiagram
    participant Cl as Client(서울)
    participant API as Lambda API(도쿄)
    participant VM as MicroVM
    Cl->>API: RunMicrovm
    Cl->>API: CreateMicrovmAuthToken
    Cl->>VM: GET / (token)
    VM-->>Cl: 200
    Cl->>API: SuspendMicrovm
    Note over VM: 메모리·disk 보존, compute 대신 snapshot 저장 과금
    Cl->>API: ResumeMicrovm (또는 요청으로 auto resume)
```

| 구간(client 측정) | 반복 | 중앙값 | 범위 |
|---|---|---|---|
| `RunMicrovm` 호출 → 첫 HTTP 200 | 10 | 1.500초 | 1.436~1.699초 |
| 실행 중인 MicroVM에 요청 1건(서울↔도쿄 왕복) | 10 | 0.125초 | 0.119~0.131초 |
| `SuspendMicrovm` → `SUSPENDED` | 10 | 0.741초 | 0.723~0.814초 |
| `ResumeMicrovm` → 첫 200 (5초 suspend) | 10 | 0.352초 | 0.316~0.409초 |
| Suspend 상태에 요청 → 응답(auto resume) | 10 | 0.663초 | 0.651~0.672초 |
| `ResumeMicrovm` → 첫 200 (120초 suspend) | 3 | 0.743초 | 0.536~0.750초 |

첫 응답 시점의 guest uptime은 약 23초였습니다. 부팅과 초기화를 마친 snapshot에서 이어 실행하기 때문입니다. suspend와 resume을 거친 10회 모두 memory counter, `/tmp` 파일, PID, boot ID가 유지됐습니다. guest kernel은 `6.1.189-236.400.amzn2023.aarch64.microvm`이었습니다. 기준 크기를 2GB/1vCPU로 지정했으나 guest에는 CPU 4개와 약 7.8GiB가 보였습니다(기준의 최대 4배까지 사용, 초과분은 사용 시간만 과금).

### 2.3 Snapshot 공유가 만드는 설계 제약

10대의 boot ID는 두 값뿐이었습니다(build가 Graviton3용, Graviton4용 2개였던 것과 관련 있어 보이나, 어떤 VM이 어느 build인지는 확인하지 못했습니다). 반면 `/run` hook에서 `secrets.token_hex(8)`로 만든 값은 모두 달랐습니다.

- image build 시점에 만든 session ID, secret, random seed는 그 image의 모든 MicroVM이 공유합니다.
- 사용자별 값은 `/run` hook 또는 첫 요청에서 만들고, 난수는 `/dev/urandom` 기반 CSPRNG를 사용합니다. 개발자 가이드는 OpenSSL을 쓰는 application이라면 snapshot에 맞게 patch된 OpenSSL이 든 `al2023-minimal` base image를 쓰라고 안내합니다([snapshot과 고유성](https://docs.aws.amazon.com/lambda/latest/dg/microvms-images-snapshots.html)).
- suspend 전의 connection과 임시 자격 증명은 resume 후 만료되었을 수 있으므로 `/resume` hook에서 다시 만듭니다.

## 3. EKS Nitro Sandboxes

### 3.1 설정

Kubernetes 1.36 이상이 필요합니다. EKS Auto Mode는 별도 AMI 관리 없이 지원합니다. Pod spec에 `runtimeClassName` 한 줄이 추가됩니다.

```yaml
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata: {name: sandbox-demo, region: ap-northeast-2, version: "1.37"}
vpc:
  id: <VPC ID>
  subnets:
    private:
      ap-northeast-2a: { id: <Subnet ID> }
      ap-northeast-2b: { id: <Subnet ID> }
  clusterEndpoints: {privateAccess: true, publicAccess: false}
autoModeConfig: {enabled: true, nodePools: []}
```

`nodePools: []`는 built-in NodePool 없이 cluster를 만듭니다. 일반적인 Auto Mode 구성처럼 NodeClass와 NodePool을 직접 만들어야 node가 생깁니다. Sandbox 설정 자체는 [EKS 설정 문서](https://docs.aws.amazon.com/eks/latest/userguide/sandboxing-isolated-setup.html)를 참고합니다.

```text
$ kubectl get runtimeclass -o custom-columns=NAME:.metadata.name,OVERHEAD:.overhead.podFixed
NAME                   OVERHEAD
confidential-sandbox   map[eks.amazonaws.com/nitro-sandbox:1 memory:512Mi]
isolated-sandbox       map[eks.amazonaws.com/nitro-sandbox:1 memory:256Mi]
```

`isolated-sandbox`는 node operator로부터의 보호가 필요 없을 때, `confidential-sandbox`는 node operator도 신뢰하지 않을 때 사용합니다. 측정에 사용한 m7g.xlarge는 `eks.amazonaws.com/nitro-sandbox` 용량 20을 보고했습니다.

### 3.2 같은 node의 일반 Pod와 비교

```text
rec-plain    uname 6.18.65 #2 ...  boot_id 3b40…  uptime 3837s  nproc 4  disk nvme0n1
rec-sandbox  uname 6.18.65 #1 ...  boot_id 61d9…  uptime 17s    nproc 1  disk vda,vdb,vdc  /dev/nsm
```

kernel 버전 번호는 같지만 build와 boot ID, uptime이 다릅니다. 버전 문자열만으로 같은 kernel이라고 판단하지 않습니다.

| 생성 → Ready (이미지 pre-pull, 10회) | 중앙값 | 범위 |
|---|---|---|
| 일반 Pod(runc) | 1.37초 | 1.28~3.86초 |
| `isolated-sandbox` | 4.58초 | 4.47~10.02초 |

차이는 VM 생성과 guest kernel boot에 따른 것으로 보이며 구간을 나눠 재지 않았습니다. snapshot에서 시작하는 방식이 아니므로 요청마다 Pod를 만들기보다 warm pool에 작업을 배분하는 설계가 적합합니다.

### 3.3 성능 (1 vCPU, 2GiB, 5회 중앙값)

fio는 direct I/O, iodepth 16으로 실행했습니다.

| 항목 | 일반 Pod | Sandbox 기본값 | Sandbox throttle 해제 |
|---|---|---|---|
| CPU `stress-ng matrixprod` (bogo ops/s) | 66.18 | 62.98 (−4.8%) | 63.19 (−4.5%) |
| Memory `stress-ng --stream` (MB/s) | 27,851 | 26,474 (−4.9%) | 26,539 (−4.7%) |
| `stress-ng --get` (bogo ops/s) | 15,898 | 17,703 | 17,822 |
| 같은 node Pod로 TCP `iperf3` | 47.66 Gbps | 0.11 Gbps | 27.81 Gbps |
| ping 평균 RTT | 0.077ms | 0.221ms | 0.217ms |
| fio 4k random write (IOPS) | 3,193 | 1,659 | 35,750 |
| fio 4k random read (IOPS) | 3,197 | 1,582 | 111,263 |

- **Network 기본 throttle**은 ingress/egress 각 100Mbps, 1,500 packet/s입니다. MTU 9001에서 1,500pps는 약 108Mbps이므로 0.11Gbps는 이 한도에 걸린 값입니다. 대역폭과 pps는 별도 token bucket이라 하나만 올리면 효과가 없습니다.
- **Disk**는 열끼리 직접 비교할 수 없습니다. 일반 Pod의 `emptyDir`는 node EBS, sandbox는 guest의 10GiB virtual disk입니다. 기본 상한은 1,500 IOPS와 50MBps입니다. 해제 후 3만~14만 IOPS는 EBS 한도를 넘으므로 node 쪽 cache 영향으로 보이며 실제 disk 성능이 아닙니다.
- system call `get` 계열의 11% 우위는 원인을 확인하지 않았으며 system call 전반으로 확장하지 않습니다.

Throttle은 Pod 생성 시 한 번만 읽는 annotation으로 조정합니다.

```yaml
metadata:
  annotations:
    sandbox.amazonaws.com/ingress-bandwidth: "disabled"
    sandbox.amazonaws.com/egress-bandwidth: "disabled"
    sandbox.amazonaws.com/ingress-packets-per-second: "disabled"
    sandbox.amazonaws.com/egress-packets-per-second: "disabled"
    sandbox.amazonaws.com/overlay-disk-bandwidth: "disabled"
    sandbox.amazonaws.com/overlay-disk-iops: "disabled"
```

기본 상한은 이웃 workload 보호를 위한 설계입니다. `"disabled"`는 신뢰하는 workload에 한정합니다. DNS query(100/s)와 conntrack entry(4,096) 기본 한도도 있으며 conntrack 한도는 해제할 수 없습니다. 2GiB 제한 sandbox의 guest에는 CPU 1개와 2,156MiB가 보였고, scheduler는 Pod당 256MiB(confidential 512MiB)를 추가로 계산합니다.

### 3.4 Attestation으로 key 사용 제한

`confidential-sandbox` Pod에는 Cedar 정책을 `sandbox.amazonaws.com/policy` annotation으로 붙입니다. guest agent가 정책을 측정해 PCR17에 넣으며, 정책은 image digest, command, environment, mount를 고정합니다. KMS key policy에서 PCR17을 조건으로 겁니다. 아래 `Condition`은 `Allow` 문의 일부입니다. 측정에 쓴 [전체 정책](https://github.com/Atom-oh/tech-blog/blob/main/assets/data/ai-code-isolation-microvm-nitro/eks/attest/key-policy.json)은 PCR17 또는 `PCR8:ServiceName`이 일치하지 않는 `kms:Decrypt`·`kms:ReEncryptFrom`을 명시적으로 `Deny`합니다. `Deny`가 없으면 다른 정책이나 grant가 attestation 없는 복호화를 허용할 수 있습니다.

```json
"Condition": {
  "StringEqualsIgnoreCase": {
    "kms:RecipientAttestation:PCR17": "<PCR17 from eks-nitro-sandbox-genpolicy>",
    "kms:RecipientAttestation:PCR8:ServiceName": "eks.amazonaws.com"
  }
}
```

같은 image, command, Pod Identity role을 사용한 세 Pod의 결과입니다.

| Pod | attestation 없는 `Decrypt` | attestation 포함 `Decrypt` |
|---|---|---|
| 일반 Pod | AccessDenied | 해당 없음(`/dev/nsm` 없음) |
| `isolated-sandbox` | AccessDenied | AccessDenied |
| `confidential-sandbox` | AccessDenied | 성공 |

node에서도 접근 가능한 Pod Identity 자격 증명만으로는 key를 쓸 수 없었습니다. 정책 annotation이 없는 isolated Pod는 모두 같은 고정 PCR17로 측정됩니다. attestation 문서는 COSE_Sign1 ES384 서명과 AWS Nitro Enclaves root까지의 certificate chain으로 직접 검증할 수 있습니다.

### 3.5 구성 시 확인한 실패

| 증상 | 확인한 내용 | 조치 |
|---|---|---|
| `policy denied ... CreateContainer` | 정책의 환경 변수 이름에 `AWS_DEFAULT_REGION`이 있었고, manifest에 `AWS_REGION`만 넣은 container에는 없었음(인과는 미확인) | manifest에 `AWS_DEFAULT_REGION` 명시. 정책 생성기(`eks-nitro-sandbox-genpolicy` 0.1.4682.0)는 `enableServiceLinks: false`도 요구 |
| `CreateLaunchTemplateAuthCheckFailed` | NodeClass에 user tag 사용 | cluster IAM role에 문서의 tag 권한 추가 |
| NodePool 삭제 후 node 유지 | 단일 node cluster에서 `metrics-server` PDB가 drain 차단 | 삭제 직전 PDB 제거 |

정책 거부 event는 어떤 조건이 틀렸는지 알려 주지 않으므로, 같은 spec의 isolated Pod에서 `/proc/1/environ` 등 실제 값을 확인하면 빠릅니다.

## 4. 선택 기준

| 상황 | 적합한 선택 |
|---|---|
| 사용자·session마다 격리하고 idle이 길며 server를 운영하지 않음 | Lambda MicroVMs(8시간 이하 작업) |
| 이미 EKS로 운영하며 node에 격리 작업을 채우고 VPC 리소스에 접근 | Nitro Sandboxes(warm pool, throttle 설계) |
| 검토를 마친 신뢰 가능한 code, 시작 시간이 최우선 | container |
| network·storage 없이 작은 작업으로 민감 데이터 처리 | Nitro Enclaves |
| 자체 hypervisor 필요 | nested virtualization |

마지막 두 행은 [EC2 user guide](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/amazon-ec2-nitro-sandboxes.html)의 선택 기준입니다.

## 5. 측정 조건과 한계

- 시간은 모두 client 측정이며 세 환경의 region과 호출 경로가 다릅니다(MicroVM은 서울→도쿄 HTTPS, EKS는 SSM port forwarding 경유). 절대값 비교에는 왕복 시간을 고려합니다. Lambda MicroVMs는 2026년 11월부터 서울 region에서도 제공됩니다.
- r8g.4xlarge host에서 container `docker run` → HTTP 200은 0.44초(10회, 0.35~0.68초), `docker unpause`는 4/5회 0.03~0.04초였습니다. pause 중에도 memory는 host에 남습니다.
- MicroVM의 CPU·memory overhead와 network 성능은 측정하지 않았습니다. Nitro Sandboxes의 suspend도 측정하지 않았습니다.
- MicroVM snapshot 크기와 M9g의 Nitro Sandboxes 지원 여부는 확인하지 않았습니다.
- 가격은 region과 시점에 따라 달라지므로 [Lambda 요금](https://aws.amazon.com/lambda/pricing/)을 확인합니다. Nitro Sandboxes 자체의 추가 요금은 없습니다.

## 참고 자료

- [원문: AI가 만든 코드는 어디서 돌려야 할까](https://blog.atomai.click/ai-code-isolation-microvm-nitro/) · [script, manifest, 원본 결과](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-code-isolation-microvm-nitro)
- [Lambda MicroVMs 출시](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-lambda-microvms/) · [Nitro Sandboxes 출시](https://aws.amazon.com/about-aws/whats-new/2026/11/nitro-sandboxes-eks-ecs-ec2/)
- [EKS isolated Pod 실행](https://docs.aws.amazon.com/eks/latest/userguide/sandboxing-isolated-setup.html) · [resource 격리와 throttle](https://docs.aws.amazon.com/eks/latest/userguide/sandboxing-resource-isolation.html) · [sample-eks-nitro-sandbox](https://github.com/aws-samples/sample-eks-nitro-sandbox)
- [Agent Sandbox on EKS](../ai-ml/09-agent-sandbox.md) · [VM 격리 증명의 범위](./21-verified-vm-isolation.md) · [퀴즈](../quizzes/security/20-code-execution-isolation-quiz.md)
