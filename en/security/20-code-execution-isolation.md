# Isolation Boundary Selection for Untrusted Code Execution

> **re:Invent 2026 Series**\
> **Test environment**: Docker 25.0.16, Lambda MicroVMs (`al2023-1` 4.3, ARM_64, Tokyo), Nitro Sandboxes on Amazon EKS 1.37 Auto Mode (m7g.xlarge, Seoul)\
> **Measured on**: December 20, 2026 (UTC)\
> **Last Updated**: December 28, 2026

When you run code that nobody reviewed, such as code an AI agent generated, the first design decision is the isolation boundary. This page compares the structure, configuration and behavior of runc containers, AWS Lambda MicroVMs and EKS Nitro Sandboxes, with results measured using the same probe application, and states their limits.

## 1. Structure of the three boundaries

```mermaid
flowchart TB
    subgraph C[Container: runc]
        C1[process] --> CK[host kernel<br/>namespace, cgroup, seccomp]
    end
    subgraph M[Lambda MicroVMs]
        M1[process] --> MK[guest kernel] --> MV[Firecracker VM<br/>host operated by AWS]
    end
    subgraph N[EKS Nitro Sandboxes]
        N1[Pod] --> NK[guest kernel] --> NV[Nitro hypervisor VM<br/>your EC2 node]
    end
```

| Item | Container | Lambda MicroVMs | Nitro Sandboxes (EKS) |
|---|---|---|---|
| Boundary | namespace and cgroup, shared host kernel | A guest kernel per VM | A VM and guest kernel per Pod |
| Host operated by | You | AWS (no instances or network to manage) | Your EC2 node; AWS enforces the boundary |
| Maximum lifetime | Unlimited | 8 hours (`maximumDurationInSeconds` 28,800) | Pod lifecycle |
| Proof of execution environment | None | Not measured | Nitro Secure Module attestation |

[Kernel-Sharing Containers](../kernel/04-containers-share-kernel.md) covers kernel sharing in detail. Running the same probe in Docker shows the same kernel release and boot ID as the host. The host kernel handles the system calls directly, so a kernel vulnerability connects the generated code, neighbor containers and the host through one kernel.

## 2. Lambda MicroVMs

### 2.1 Image and lifecycle hooks

Upload a zip of the Dockerfile and application to S3 and call `CreateMicrovmImage`. Lambda builds the image, runs the application and snapshots memory and disk. `RunMicrovm` resumes from that snapshot.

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

Each MicroVM gets its own HTTPS endpoint. Requests carry a token from `CreateMicrovmAuthToken` in the `X-aws-proxy-auth` header.

### 2.2 Start, suspend and resume

```mermaid
sequenceDiagram
    participant Cl as Client (Seoul)
    participant API as Lambda API (Tokyo)
    participant VM as MicroVM
    Cl->>API: RunMicrovm
    Cl->>API: CreateMicrovmAuthToken
    Cl->>VM: GET / (token)
    VM-->>Cl: 200
    Cl->>API: SuspendMicrovm
    Note over VM: memory and disk kept, snapshot storage billed instead of compute
    Cl->>API: ResumeMicrovm (or auto resume on request)
```

| Interval (client side) | Runs | Median | Range |
|---|---|---|---|
| `RunMicrovm` call to first HTTP 200 | 10 | 1.500s | 1.436–1.699s |
| One request to a running MicroVM (Seoul–Tokyo round trip) | 10 | 0.125s | 0.119–0.131s |
| `SuspendMicrovm` to `SUSPENDED` | 10 | 0.741s | 0.723–0.814s |
| `ResumeMicrovm` to first 200 (suspended 5s) | 10 | 0.352s | 0.316–0.409s |
| Request to a suspended VM to response (auto resume) | 10 | 0.663s | 0.651–0.672s |
| `ResumeMicrovm` to first 200 (suspended 120s) | 3 | 0.743s | 0.536–0.750s |

Guest uptime at the first response was about 23 seconds, because execution continues from a snapshot taken after boot and initialization. In all 10 suspend/resume runs the in-memory counter, `/tmp` file, PID and boot ID survived. The guest kernel was `6.1.189-236.400.amzn2023.aarch64.microvm`. With a 2 GB / 1 vCPU baseline the guest saw 4 CPUs and about 7.8 GiB (use up to 4× the baseline; usage above the baseline is billed only while used).

### 2.3 Design constraints from a shared snapshot

The 10 VMs had only two distinct boot IDs (apparently related to the two builds, one for Graviton3 and one for Graviton4; which VM came from which build could not be confirmed). Values generated in the `/run` hook with `secrets.token_hex(8)` all differed.

- A session ID, secret or random seed created at image build time is shared by every MicroVM of that image.
- Create per-user values in the `/run` hook or on the first request, and use a CSPRNG fed by `/dev/urandom`. For OpenSSL applications the guide points to `al2023-minimal`, which carries a snapshot-safe patched OpenSSL ([snapshots and uniqueness](https://docs.aws.amazon.com/lambda/latest/dg/microvms-images-snapshots.html)).
- Connections and temporary credentials opened before suspend may be expired after resume; recreate them in the `/resume` hook.

## 3. EKS Nitro Sandboxes

### 3.1 Configuration

Kubernetes 1.36 or later is required. EKS Auto Mode supports it without AMI management. The Pod spec gains one `runtimeClassName` line.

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

`nodePools: []` creates the cluster without built-in NodePools. As with any Auto Mode cluster configured this way, create your own NodeClass and NodePool before nodes appear. For the sandbox setup itself, see the [EKS setup guide](https://docs.aws.amazon.com/eks/latest/userguide/sandboxing-isolated-setup.html).

```text
$ kubectl get runtimeclass -o custom-columns=NAME:.metadata.name,OVERHEAD:.overhead.podFixed
NAME                   OVERHEAD
confidential-sandbox   map[eks.amazonaws.com/nitro-sandbox:1 memory:512Mi]
isolated-sandbox       map[eks.amazonaws.com/nitro-sandbox:1 memory:256Mi]
```

Use `isolated-sandbox` when protection from the node operator is not required and `confidential-sandbox` when the node operator is not trusted. The m7g.xlarge used here advertised a capacity of 20 `eks.amazonaws.com/nitro-sandbox`.

### 3.2 Compared with a regular Pod on the same node

```text
rec-plain    uname 6.18.65 #2 ...  boot_id 3b40…  uptime 3837s  nproc 4  disk nvme0n1
rec-sandbox  uname 6.18.65 #1 ...  boot_id 61d9…  uptime 17s    nproc 1  disk vda,vdb,vdc  /dev/nsm
```

The version number matches, but the build, boot ID and uptime differ. Do not conclude from the version string that the kernel is the same.

| Create to Ready (image pre-pulled, 10 runs) | Median | Range |
|---|---|---|
| Regular Pod (runc) | 1.37s | 1.28–3.86s |
| `isolated-sandbox` | 4.58s | 4.47–10.02s |

The difference is presumably VM creation and guest kernel boot; the intervals were not measured separately. Because it does not start from a snapshot, a warm pool that receives work suits it better than creating a Pod per request.

### 3.3 Performance (1 vCPU, 2 GiB, median of 5)

fio ran with direct I/O at iodepth 16.

| Measure | Regular Pod | Sandbox default | Sandbox, throttles off |
|---|---|---|---|
| CPU `stress-ng matrixprod` (bogo ops/s) | 66.18 | 62.98 (−4.8%) | 63.19 (−4.5%) |
| Memory `stress-ng --stream` (MB/s) | 27,851 | 26,474 (−4.9%) | 26,539 (−4.7%) |
| `stress-ng --get` (bogo ops/s) | 15,898 | 17,703 | 17,822 |
| TCP `iperf3` to a Pod on the same node | 47.66 Gbps | 0.11 Gbps | 27.81 Gbps |
| Mean ping RTT | 0.077ms | 0.221ms | 0.217ms |
| fio 4k random write (IOPS) | 3,193 | 1,659 | 35,750 |
| fio 4k random read (IOPS) | 3,197 | 1,582 | 111,263 |

- **Default network throttles** are 100 Mbps and 1,500 packets/s each for ingress and egress. At MTU 9001, 1,500 pps is about 108 Mbps, so 0.11 Gbps is that limit. Bandwidth and pps are separate token buckets; raising one alone has no effect.
- **Disk columns are not comparable.** The regular Pod's `emptyDir` is on the node's EBS volume, the sandbox's on a 10 GiB virtual disk in the guest. Default caps are 1,500 IOPS and 50 MBps. The 30,000–140,000 IOPS with caps off exceeds the EBS limit, so it probably reflects a node-side cache and is not real disk performance.
- The 11% advantage for `get`-type system calls has no identified cause; do not generalize it to system calls in general.

Throttles are set by annotations read once at Pod creation.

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

The defaults protect neighboring workloads; use `"disabled"` only for trusted ones. DNS queries (100/s) and conntrack entries (4,096) are also limited by default, and the conntrack limit cannot be turned off. A sandbox limited to 2 GiB sees 1 CPU and 2,156 MiB in the guest, and the scheduler adds 256 MiB per Pod (512 MiB for confidential).

### 3.4 Restricting a key by attestation

A `confidential-sandbox` Pod carries a Cedar policy in the `sandbox.amazonaws.com/policy` annotation. The guest agent measures the policy into PCR17; the policy pins image digest, command, environment and mounts. The KMS key policy conditions on PCR17. The `Condition` below is part of the `Allow` statement. The [full policy used](https://github.com/Atom-oh/tech-blog/blob/main/assets/data/ai-code-isolation-microvm-nitro/eks/attest/key-policy.json) also explicitly denies `kms:Decrypt` and `kms:ReEncryptFrom` when PCR17 or `PCR8:ServiceName` does not match; without that `Deny`, another policy or grant could allow decryption without attestation.

```json
"Condition": {
  "StringEqualsIgnoreCase": {
    "kms:RecipientAttestation:PCR17": "<PCR17 from eks-nitro-sandbox-genpolicy>",
    "kms:RecipientAttestation:PCR8:ServiceName": "eks.amazonaws.com"
  }
}
```

Three Pods with the same image, command and Pod Identity role:

| Pod | `Decrypt` without attestation | `Decrypt` with attestation |
|---|---|---|
| Regular Pod | AccessDenied | Not applicable (no `/dev/nsm`) |
| `isolated-sandbox` | AccessDenied | AccessDenied |
| `confidential-sandbox` | AccessDenied | Succeeds |

The Pod Identity credentials, which are also reachable from the node, were not enough to use the key. Isolated Pods without a policy annotation are all measured to the same fixed PCR17. You can verify the attestation document yourself through its COSE_Sign1 ES384 signature and the certificate chain up to the AWS Nitro Enclaves root.

### 3.5 Failures seen during setup

| Symptom | What was observed | Action |
|---|---|---|
| `policy denied ... CreateContainer` | The policy listed `AWS_DEFAULT_REGION`; the container, whose manifest set only `AWS_REGION`, did not have it (causality not confirmed) | Set `AWS_DEFAULT_REGION` in the manifest. The policy generator (`eks-nitro-sandbox-genpolicy` 0.1.4682.0) also required `enableServiceLinks: false` |
| `CreateLaunchTemplateAuthCheckFailed` | NodeClass used custom tags | Add the documented tag permissions to the cluster IAM role |
| Node remained after deleting the NodePool | `metrics-server` PDB blocked drain on a single-node cluster | Removed the PDB just before deletion |

The policy denial event does not say which condition failed, so reading actual values such as `/proc/1/environ` in an isolated Pod with the same spec is faster.

## 4. Selection criteria

| Situation | Fit |
|---|---|
| Per-user or per-session isolation, long idle time, no servers to run | Lambda MicroVMs (tasks up to 8 hours) |
| Already on EKS, packing isolated work onto nodes with VPC access | Nitro Sandboxes (design a warm pool and throttles) |
| Reviewed, trusted code where start time matters most | Containers |
| Small tasks on sensitive data with no network or storage | Nitro Enclaves |
| You need your own hypervisor | Nested virtualization |

The last two rows are the [EC2 user guide](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/amazon-ec2-nitro-sandboxes.html) criteria.

## 5. Measurement conditions and limits

- All times are client-side, and the three environments use different regions and call paths (MicroVMs over HTTPS from Seoul to Tokyo, EKS through SSM port forwarding). Account for round trips when comparing absolute values. Lambda MicroVMs has been available in the Seoul region since November 2026.
- On an r8g.4xlarge host, container `docker run` to HTTP 200 was 0.44s (10 runs, 0.35–0.68s), and `docker unpause` 0.03–0.04s in 4 of 5 runs. Memory stays on the host while paused.
- CPU/memory overhead and network performance of MicroVMs were not measured, nor was suspend for Nitro Sandboxes.
- MicroVM snapshot size and M9g support for Nitro Sandboxes were not checked.
- Prices depend on region and date; see [Lambda pricing](https://aws.amazon.com/lambda/pricing/). Nitro Sandboxes itself has no additional charge.

## References

- [Source article (Korean)](https://blog.atomai.click/ai-code-isolation-microvm-nitro/) · [Scripts, manifests and raw results](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-code-isolation-microvm-nitro)
- [Lambda MicroVMs announcement](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-lambda-microvms/) · [Nitro Sandboxes announcement](https://aws.amazon.com/about-aws/whats-new/2026/11/nitro-sandboxes-eks-ecs-ec2/)
- [Running isolated Pods on EKS](https://docs.aws.amazon.com/eks/latest/userguide/sandboxing-isolated-setup.html) · [Resource isolation and throttles](https://docs.aws.amazon.com/eks/latest/userguide/sandboxing-resource-isolation.html) · [sample-eks-nitro-sandbox](https://github.com/aws-samples/sample-eks-nitro-sandbox)
- [Agent Sandbox on EKS](../ai-ml/09-agent-sandbox.md) · [Scope of the VM isolation proof](./21-verified-vm-isolation.md) · [Quiz](../quizzes/security/20-code-execution-isolation-quiz.md)
