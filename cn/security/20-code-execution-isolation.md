# 不可信代码执行的隔离边界选择

> **re:Invent 2026 系列**\
> **测试环境**：Docker 25.0.16、Lambda MicroVM（`al2023-1` 4.3、ARM_64、东京）、Amazon EKS 1.37 Auto Mode 上的 Nitro Sandboxes（m7g.xlarge、首尔）\
> **测量日期**：2026年12月20日（UTC）\
> **最后更新**：2026年12月28日

运行无人审查过的代码（例如 AI 代理生成的代码）时，第一个设计决策就是隔离边界。本页比较 runc 容器、AWS Lambda MicroVM 和 EKS Nitro Sandboxes 的结构、配置和行为，使用同一个探测应用测量结果，并说明它们的限制。

## 1. 三种隔离边界的结构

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

| 项目 | 容器 | Lambda MicroVM | Nitro Sandboxes（EKS） |
|---|---|---|---|
| 边界 | namespace 和 cgroup，共享宿主机内核 | 每个 VM 各有一个客户机内核 | 每个 Pod 各有一个 VM 和客户机内核 |
| 宿主机由谁运维 | 你 | AWS（无需管理实例或网络） | 你的 EC2 节点；AWS 强制实施隔离边界 |
| 最长生命周期 | 不限 | 8 小时（`maximumDurationInSeconds` 28,800） | Pod 生命周期 |
| 执行环境证明 | 无 | 未测量 | Nitro Secure Module 远程证明 |

[共享内核的容器](../kernel/04-containers-share-kernel.md)详细介绍了内核共享。在 Docker 中运行同一个探测应用，显示的内核版本和启动 ID 与宿主机相同。系统调用由宿主机内核直接处理，因此内核漏洞会让生成的代码、邻近容器和宿主机通过同一个内核相互关联。

## 2. Lambda MicroVM

### 2.1 镜像和生命周期钩子

将 Dockerfile 和应用打包成 zip 上传到 S3，然后调用 `CreateMicrovmImage`。Lambda 会构建镜像、运行应用，并对内存和磁盘进行快照。`RunMicrovm` 会从该快照恢复运行。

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

每个 MicroVM 都有自己的 HTTPS 端点。请求需在 `X-aws-proxy-auth` 标头中携带由 `CreateMicrovmAuthToken` 生成的令牌。

### 2.2 启动、挂起和恢复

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

| 时间间隔（客户端侧） | 运行次数 | 中位数 | 范围 |
|---|---|---|---|
| 从调用 `RunMicrovm` 到首次收到 HTTP 200 | 10 | 1.500s | 1.436–1.699s |
| 向运行中的 MicroVM 发送一个请求（首尔—东京往返） | 10 | 0.125s | 0.119–0.131s |
| 从调用 `SuspendMicrovm` 到状态变为 `SUSPENDED` | 10 | 0.741s | 0.723–0.814s |
| 从调用 `ResumeMicrovm` 到首次收到 200（已挂起 5s） | 10 | 0.352s | 0.316–0.409s |
| 向已挂起的 VM 发送请求到收到响应（自动恢复） | 10 | 0.663s | 0.651–0.672s |
| 从调用 `ResumeMicrovm` 到首次收到 200（已挂起 120s） | 3 | 0.743s | 0.536–0.750s |

首次响应时，客户机运行时间约为 23 秒，因为执行会从启动和初始化完成后的快照继续。10 次挂起/恢复运行中，内存计数器、`/tmp` 文件、PID 和启动 ID 均得以保留。客户机内核为 `6.1.189-236.400.amzn2023.aarch64.microvm`。在 2 GB / 1 vCPU 基准配置下，客户机看到 4 个 CPU 和约 7.8 GiB 内存（最多可使用基准配置的 4 倍；超过基准配置的部分仅在实际使用时计费）。

### 2.3 共享快照带来的设计限制

10 个 VM 只有两个不同的启动 ID（似乎对应两次构建：一次用于 Graviton3，一次用于 Graviton4；无法确认每个 VM 来自哪次构建）。在 `/run` 钩子中通过 `secrets.token_hex(8)` 生成的值则各不相同。

- 在构建镜像时创建的会话 ID、密钥或随机种子，会由该镜像的每个 MicroVM 共享。
- 应在 `/run` 钩子中或首次请求时为每位用户生成专属值，并使用由 `/dev/urandom` 提供熵的 CSPRNG。对于 OpenSSL 应用，指南建议使用 `al2023-minimal`，它包含支持快照安全性的 OpenSSL 修补版本（[快照与唯一性](https://docs.aws.amazon.com/lambda/latest/dg/microvms-images-snapshots.html)）。
- 挂起前建立的连接和临时凭证在恢复后可能已过期；应在 `/resume` 钩子中重新创建。

## 3. EKS Nitro Sandboxes

### 3.1 配置

需要 Kubernetes 1.36 或更高版本。EKS Auto Mode 支持此功能，无需管理 AMI。Pod spec 只需增加一行 `runtimeClassName`。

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

`nodePools: []` 会创建不带内置 NodePools 的集群。在创建自己的 NodeClass 和 NodePool 之前，不会出现任何节点。关于沙箱本身的配置，请参阅 [EKS 配置指南](https://docs.aws.amazon.com/eks/latest/userguide/sandboxing-isolated-setup.html)。

```text
$ kubectl get runtimeclass -o custom-columns=NAME:.metadata.name,OVERHEAD:.overhead.podFixed
NAME                   OVERHEAD
confidential-sandbox   map[eks.amazonaws.com/nitro-sandbox:1 memory:512Mi]
isolated-sandbox       map[eks.amazonaws.com/nitro-sandbox:1 memory:256Mi]
```

如果不需要防范节点运维人员，可使用 `isolated-sandbox`；如果不信任节点运维人员，则使用 `confidential-sandbox`。这里使用的 m7g.xlarge 声明了 20 个 `eks.amazonaws.com/nitro-sandbox` 的容量。

### 3.2 与同一节点上的普通 Pod 比较

```text
rec-plain    uname 6.18.65 #2 ...  boot_id 3b40…  uptime 3837s  nproc 4  disk nvme0n1
rec-sandbox  uname 6.18.65 #1 ...  boot_id 61d9…  uptime 17s    nproc 1  disk vda,vdb,vdc  /dev/nsm
```

版本号相同，但构建版本、启动 ID 和运行时间不同。不能仅凭版本字符串就断定内核相同。

| 从创建到 Ready（镜像已预先拉取，运行 10 次） | 中位数 | 范围 |
|---|---|---|
| 普通 Pod（runc） | 1.37s | 1.28–3.86s |
| `isolated-sandbox` | 4.58s | 4.47–10.02s |

差异可能来自 VM 创建和客户机内核启动；这两个时间段未分别测量。由于它不会从快照启动，因此与其每个请求都创建一个 Pod，不如使用接收工作负载的预热池。

### 3.3 性能（1 vCPU、2 GiB，5 次测量的中位数）

fio 使用直接 I/O，iodepth 为 16。

| 测量项 | 普通 Pod | 沙箱默认配置 | 沙箱，关闭限流 |
|---|---|---|---|
| CPU `stress-ng matrixprod`（bogo ops/s） | 66.18 | 62.98（−4.8%） | 63.19（−4.5%） |
| 内存 `stress-ng --stream`（MB/s） | 27,851 | 26,474（−4.9%） | 26,539（−4.7%） |
| `stress-ng --get`（bogo ops/s） | 15,898 | 17,703 | 17,822 |
| TCP `iperf3`，连接到同一节点上的 Pod | 47.66 Gbps | 0.11 Gbps | 27.81 Gbps |
| 平均 ping RTT | 0.077ms | 0.221ms | 0.217ms |
| fio 4k 随机写入（IOPS） | 3,193 | 1,659 | 35,750 |
| fio 4k 随机读取（IOPS） | 3,197 | 1,582 | 111,263 |

- **默认网络限流**对入口和出口分别限制为 100 Mbps 和 1,500 包/秒。在 MTU 为 9001 时，1,500 pps 约为 108 Mbps，因此 0.11 Gbps 正好达到该限制。带宽和 pps 使用不同的积分池；单独提高其中一项不会产生效果。
- **磁盘数据列不可直接比较**。普通 Pod 的 `emptyDir` 位于节点的 EBS 卷上，而沙箱的 `emptyDir` 位于客户机中的 10 GiB 虚拟磁盘上。默认上限为 1,500 IOPS 和 50 MBps。关闭上限后得到的 30,000–140,000 IOPS 超过了 EBS 上限，因此可能反映的是节点侧缓存，并非真实的磁盘性能。
- `get` 类型系统调用高出 11%，原因尚不明确；不要将此结果推广到一般系统调用。

限流通过注解设置，并且只在创建 Pod 时读取一次。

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

默认值用于保护邻近工作负载；只有对可信工作负载才应使用 `"disabled"`。默认情况下，DNS 查询（100/s）和 conntrack 条目（4,096）也有限制，而且无法关闭 conntrack 限制。限制为 2 GiB 的沙箱在客户机中可看到 1 个 CPU 和 2,156 MiB；调度器会为每个 Pod 额外计入 256 MiB（confidential 沙箱为 512 MiB）。

### 3.4 使用远程证明限制密钥访问

`confidential-sandbox` Pod 会在 `sandbox.amazonaws.com/policy` 注解中携带 Cedar 策略。客户机代理会将该策略测量到 PCR17；该策略会固定镜像摘要、命令、环境和挂载项。KMS 密钥策略会以 PCR17 为条件。下面的 `Condition` 是 `Allow` 语句的一部分。[完整策略](https://github.com/Atom-oh/tech-blog/blob/main/assets/data/ai-code-isolation-microvm-nitro/eks/attest/key-policy.json)还会在 PCR17 或 `PCR8:ServiceName` 不匹配时，显式拒绝 `kms:Decrypt` 和 `kms:ReEncryptFrom`；如果没有该 `Deny`，其他策略或授权可能允许在未进行远程证明的情况下解密。

```json
"Condition": {
  "StringEqualsIgnoreCase": {
    "kms:RecipientAttestation:PCR17": "<PCR17 from eks-nitro-sandbox-genpolicy>",
    "kms:RecipientAttestation:PCR8:ServiceName": "eks.amazonaws.com"
  }
}
```

三个 Pod 使用相同的镜像、命令和 Pod Identity 角色：

| Pod | 未进行远程证明时的 `Decrypt` | 进行远程证明时的 `Decrypt` |
|---|---|---|
| 普通 Pod | AccessDenied | 不适用（没有 `/dev/nsm`） |
| `isolated-sandbox` | AccessDenied | AccessDenied |
| `confidential-sandbox` | AccessDenied | 成功 |

仅凭 Pod Identity 凭证（节点也可以访问这些凭证）不足以使用该密钥。没有策略注解的隔离 Pod 都会被测量为相同的固定 PCR17。你可以通过 COSE_Sign1 ES384 签名及其一路追溯至 AWS Nitro Enclaves 根证书的证书链，自行验证远程证明文档。

### 3.5 配置期间遇到的故障

| 现象 | 观察结果 | 处理方法 |
|---|---|---|
| `policy denied ... CreateContainer` | 策略列出了 `AWS_DEFAULT_REGION`；容器的清单只设置了 `AWS_REGION`，因此容器中没有前者（因果关系尚未确认） | 在清单中设置 `AWS_DEFAULT_REGION`。策略生成器（`eks-nitro-sandbox-genpolicy` 0.1.4682.0）还要求设置 `enableServiceLinks: false` |
| `CreateLaunchTemplateAuthCheckFailed` | NodeClass 使用了自定义标签 | 为集群 IAM 角色添加文档所述的标签权限 |
| 删除 NodePool 后节点仍然存在 | 在单节点集群中，`metrics-server` PDB 阻止了节点清空 | 删除前刚好移除了 PDB |

策略拒绝事件不会说明哪个条件未通过，因此使用相同 spec 在隔离 Pod 中读取 `/proc/1/environ` 等实际值，会更快找到原因。

## 4. 选择标准

| 情况 | 适用方案 |
|---|---|
| 按用户或会话隔离、空闲时间长、无需运行服务器 | Lambda MicroVM（任务最长 8 小时） |
| 已在 EKS 上运行，需要将隔离工作负载部署到可访问 VPC 的节点上 | Nitro Sandboxes（需设计预热池并配置限流） |
| 已审查且可信，最看重启动时间的代码 | 容器 |
| 处理敏感数据、不需要网络或存储的小型任务 | Nitro Enclaves |
| 需要自行管理 hypervisor | 嵌套虚拟化 |

最后两行的标准来自 [EC2 用户指南](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/amazon-ec2-nitro-sandboxes.html)。

## 5. 测量条件和限制

- 所有时间均在客户端侧测量；三个环境使用不同的区域和调用路径（MicroVM 从首尔经 HTTPS 访问东京，EKS 通过 SSM 端口转发）。比较绝对值时应考虑往返时间。自 2026 年 11 月起，首尔区域已提供 Lambda MicroVM。
- 在 r8g.4xlarge 宿主机上，从运行容器 `docker run` 到收到 HTTP 200 用时 0.44s（运行 10 次，0.35–0.68s）；在 5 次运行中的 4 次，`docker unpause` 用时为 0.03–0.04s。暂停期间，内存仍保留在宿主机上。
- 未测量 MicroVM 的 CPU/内存开销和网络性能，也未测量 Nitro Sandboxes 的挂起操作。
- 未检查 MicroVM 快照大小，也未检查 Nitro Sandboxes 对 M9g 的支持情况。
- 价格取决于区域和日期；请参阅 [Lambda 定价](https://aws.amazon.com/lambda/pricing/)。Nitro Sandboxes 本身不额外收费。

## 参考资料

- [原文（韩语）](https://blog.atomai.click/ai-code-isolation-microvm-nitro/) · [脚本、清单和原始结果](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/ai-code-isolation-microvm-nitro)
- [Lambda MicroVM 发布公告](https://aws.amazon.com/about-aws/whats-new/2026/06/aws-lambda-microvms/) · [Nitro Sandboxes 发布公告](https://aws.amazon.com/about-aws/whats-new/2026/11/nitro-sandboxes-eks-ecs-ec2/)
- [在 EKS 上运行隔离 Pod](https://docs.aws.amazon.com/eks/latest/userguide/sandboxing-isolated-setup.html) · [资源隔离和限流](https://docs.aws.amazon.com/eks/latest/userguide/sandboxing-resource-isolation.html) · [sample-eks-nitro-sandbox](https://github.com/aws-samples/sample-eks-nitro-sandbox)
- [EKS 上的 Agent Sandbox](../ai-ml/09-agent-sandbox.md) · [VM 隔离验证的范围](./21-verified-vm-isolation.md) · [测验](../quizzes/security/20-code-execution-isolation-quiz.md)
