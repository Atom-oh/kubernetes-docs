# 运行时安全

> **最后更新**：2026年10月16日
> **验证基线**：Falco 0.45.0 / chart 9.2.0、Falcosidekick 2.35.0 / chart 0.14.0、Tetragon 1.7.1。请验证是否支持实际使用的内核、操作系统和节点类型。

运行时安全会监视进程、文件和网络活动，并通过经过测试的策略限制特定操作。**告警不能证明系统已遭到入侵；检测和防护需要分别进行测试**。本指南已使用本地 CLI、数据模式、Helm 和合成事件进行检查。未使用真实集群、内核 BPF 程序或通知渠道。

<span id="container-runtime-threats"></span>
<span id="detection-technologies"></span>

## 运行时威胁态势

| 观测点 | 可显示的内容 | 局限性 |
|---|---|---|
| 系统调用/内核挂钩 | 进程执行、文件访问、连接尝试 | 检查丢弃的事件、权限、内核支持和筛选器 |
| Kubernetes 审计 | API 请求者、动词、对象、响应状态 | 无法显示 Pod 内发生的每一次进程/文件操作 |
| 网络流 | 连接、丢弃、策略判定 | 仅凭端口或加密连接无法确定恶意意图 |
| 镜像/准入策略 | 漏洞、签名、Pod 设置 | 无法检测部署后的所有行为 |

仅使用 eBPF 并不能保证开销低或安全。请在实际节点上测量挂钩、事件量、筛选、输出成本、CPU 和内存。不要仅因生产进程的命令名称与某个指标匹配，就自动将其终止。

运行时工具会在行为发生时监视它。节点上配置为自动启动的内容，以及是谁将这些文件放到节点上的，需要单独盘点。请参阅[systemd 自动启动和文件来源原则](../basics/07-systemd-autostart-file-origin.md)。

<span id="default-rule-examples"></span>

## Falco

### Falco 概述

Falco 会根据规则评估事件。典型的系统调用路径为 `Linux event → modern eBPF/kmod capture → Falco filter/rule → JSON output → Falcosidekick → notification/storage`。Slack 和 PagerDuty 是下游集成，并非 Falco 规则引擎内置的 Slack 客户端。

0.45.0 发行版捆绑了 container 插件 0.7.4。该插件提供 container.id 等字段，因此停用所有插件会导致使用这些字段的规则无法编译/运行。请验证运行时套接字、Kubernetes 元数据收集和访问权限。

### Falco 安装（EKS）

此示例适用于由你管理主机访问权限的 Linux EC2 节点。不要假设 DaemonSet 可以在 Fargate 或其他受限主机上运行。请验证现代 eBPF 内核/BTF/能力要求。Chart 9.2.0 支持显式指定驱动类型 `modern_ebpf` 和 `kmod`；不要沿用旧的 `ebpf` 设置。

下载[示例目录](https://github.com/Atom-oh/kubernetes-docs/tree/main/examples/security/runtime-security)，并在 `examples/security/runtime-security` 目录下运行以下命令。[示例 README](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/security/runtime-security/README.md)介绍了三个 values 文件和规则。

```bash
helm repo add falcosecurity https://falcosecurity.github.io/charts
helm repo update falcosecurity
helm upgrade --install falcosidekick falcosecurity/falcosidekick \
  --version 0.14.0 --namespace falco --create-namespace \
  --values falcosidekick-values.yaml
helm upgrade --install falco falcosecurity/falco \
  --version 9.2.0 --namespace falco \
  --values falco-values.yaml
```

Sidekick chart 的 appVersion 与其默认镜像标签不同，因此示例显式将 image.tag 固定为 2.35.0。请先准备其输出凭据 Secret 和 Prometheus Operator CRD。缺少 Secret 可能导致 Pod 无法启动。在最小化实验环境中，请停用未使用的通知/指标选项。

```yaml
driver:
  kind: modern_ebpf
metrics:
  enabled: true
serviceMonitor:
  create: true
falcosidekick:
  enabled: false
falco:
  json_output: true
  json_include_output_property: true
  http_output:
    enabled: true
    url: http://falcosidekick.falco.svc:2801
customRules:
  documentation-rules.yaml: |-
    - macro: doc_spawned
      condition: evt.type in (execve, execveat) and evt.res = SUCCESS
    - macro: doc_container
      condition: container.id != host
    - rule: Documentation shell execution
      desc: Observe successful shell process execution in a container; not proof of compromise.
      condition: doc_spawned and doc_container and proc.name in (bash, sh, dash, zsh)
      output: Shell process observed (proc=%proc.name command=%proc.cmdline container=%container.id)
      priority: NOTICE
      tags:
      - documentation
      - process
    - rule: Documentation service account token read
      desc: Observe read access to the default projected service account token path; legitimate
        clients also read it.
      condition: evt.type in (open, openat, openat2) and evt.is_open_read
        = true and fd.num >= 0 and doc_container and fd.name startswith /var/run/secrets/kubernetes.io/serviceaccount/
      output: Service account path read (proc=%proc.name file=%fd.name container=%container.id)
      priority: NOTICE
      tags:
      - documentation
      - credential_access
```


该配置通过 HTTP 将数据发送到单独安装的 falcosidekick ClusterIP Service。使用同一命名空间并不能实现流量认证或加密。请根据实际信任边界配置访问策略和 TLS/mTLS，并验证节点与 Falco 之间的连通性。Falco 使用 snake_case 字段，例如 json_output 和 http_output。旧版的 jsonOutput/httpOutput 以及已移除的 grpc 设置不符合 0.45.0 的数据模式。

### Falco 规则结构

这些规则定义了自身所需的宏，并且不会替换默认规则名称。如需有意修改现有规则，请使用固定版本规则集的覆盖语法。

```yaml
- macro: doc_spawned
  condition: evt.type in (execve, execveat) and evt.res = SUCCESS
- macro: doc_container
  condition: container.id != host
- rule: Documentation shell execution
  desc: Observe successful shell process execution in a container; not proof of compromise.
  condition: doc_spawned and doc_container and proc.name in (bash, sh, dash, zsh)
  output: Shell process observed (proc=%proc.name command=%proc.cmdline container=%container.id)
  priority: NOTICE
  tags:
  - documentation
  - process
- rule: Documentation service account token read
  desc: Observe read access to the default projected service account token path; legitimate
    clients also read it.
  condition: evt.type in (open, openat, openat2) and evt.is_open_read
    = true and fd.num >= 0 and doc_container and fd.name startswith /var/run/secrets/kubernetes.io/serviceaccount/
  output: Service account path read (proc=%proc.name file=%fd.name container=%container.id)
  priority: NOTICE
  tags:
  - documentation
  - credential_access
```


移除 enter 事件后，Falco 0.45.0 会发出 evt.dir 已弃用的警告。这些示例直接选择成功的 exec 和读取事件。合法的 Kubernetes 客户端也会读取服务账户令牌，因此单凭读取信号并不代表“未授权访问”。请结合工作负载基线、获准的二进制文件和 Pod 身份进行判断。

### 编写自定义规则

| 模式 | 可能的信号 | 必要的限定条件 |
|---|---|---|
| 疑似挖矿 | 进程名称、pool/stratum 字符串、异常资源使用 | 重命名和合法计算活动可能使启发式检测失效或触发误报 |
| 疑似反向 Shell | Shell argv 中的连接字符串和异常出站流量 | exec 事件的 fd.name 不能证明存在网络连接 |
| 权限提升 | 凭据变更、SUID 设置、能力 | 检查 user.uid/proc.uid/proc.suid 的含义以及操作是否成功 |
| 疑似逃逸 | 命名空间/主机路径访问和异常挂载 | nsenter 或 /.dockerenv 字符串不能证明逃逸成功 |

规则编译不能衡量检测效果。在分阶段推出规则之前，请测试合成/获准实验室事件、正常工作负载、缺失的元数据和事件丢弃计数器。参数、路径和日志可能包含机密；请限制事件字段、保留期限和访问权限。

### Falco 告警配置

```yaml
config:
  existingSecret: falcosidekick-output-credentials
  slack:
    minimumpriority: warning
  pagerduty:
    minimumpriority: critical
  aws:
    region: ap-northeast-2
    cloudwatchlogs:
      loggroup: /falco/alerts
      logstream: documentation
      minimumpriority: warning
  elasticsearch:
    minimumpriority: warning
    checkcert: true
webui:
  enabled: false
serviceMonitor:
  enabled: true
image:
  tag: 2.35.0
```


falcosidekick-output-credentials 是一个由 envFrom 读取的同命名空间现有 Secret。请通过你的密钥管理流程，仅提供获准输出所需的变量，例如 SLACK_WEBHOOKURL、PAGERDUTY_ROUTINGKEY 和 ELASTICSEARCH_HOSTPORT/USERNAME/PASSWORD。在 Helm values 中写入 `${ELASTIC_PASSWORD}` 不会执行 Shell 变量替换。不要在 Git、命令行或评审日志中暴露凭据。

AWS 设置应放在 config.aws 下。请验证工作负载身份，并将 IAM 操作/资源的范围限制在预期的日志组/日志流。minimumpriority 使用 emergency/alert/critical/error/warning/notice/informational/debug，而不是 `high`。检查每种输出的启用条件、重试和失败指标。该示例停用了 Web UI。

<span id="tetragon-installation"></span>
<span id="tracingpolicy-basic-structure"></span>
<span id="process-monitoring"></span>

## Tetragon

### Tetragon 概述

Tetragon 可以独立于 Cilium CNI 运行。请区分内置的 process_exec/exit 事件和额外的 TracingPolicy 挂钩。其流程为 `kernel hook → selector → Post/supported action → JSON/gRPC/metrics`；Kubernetes CRD 本身不会在内核内执行。

```bash
helm repo add cilium https://helm.cilium.io
helm repo update cilium
helm upgrade --install tetragon cilium/tetragon \
  --version 1.7.1 --namespace kube-system --values tetragon-values.yaml
```

```yaml
tetragon:
  enableProcessCred: true
  enableProcessNs: true
```


请检查 Operator/CRD 是否就绪，以及每个节点的内核、BTF 和能力。Helm 渲染不能证明挂钩已成功附加。这些命名空间级示例针对 demo-app 工作负载；请确认所选策略类型和挂钩的实际生效范围。

### 文件访问监控

```yaml
apiVersion: cilium.io/v1alpha1
kind: TracingPolicyNamespaced
metadata:
  name: documentation-file-observe
  namespace: demo-app
spec:
  kprobes:
  - call: security_file_permission
    syscall: false
    args:
    - index: 0
      type: file
    - index: 1
      type: int
    selectors:
    - matchArgs:
      - index: 0
        operator: Prefix
        values:
        - /etc/shadow
        - /root/.ssh/
      - index: 1
        operator: Mask
        values:
        - '4'
      matchActions:
      - action: Post
```


`security_file_permission(struct file *, int mask)` 的第二个参数是权限掩码：MAY_READ=4、MAY_WRITE=2。将单参数函数 security_file_open 的“index 1 = open flags”是不正确的。打开标志 O_WRONLY=1/O_RDWR=2 也不同于此权限掩码。此挂钩无法单独覆盖所有 mmap/truncate/文件修改操作。

### 网络监控

```yaml
apiVersion: cilium.io/v1alpha1
kind: TracingPolicyNamespaced
metadata:
  name: documentation-outbound-observe
  namespace: demo-app
spec:
  kprobes:
  - call: tcp_connect
    syscall: false
    args:
    - index: 0
      type: sock
    selectors:
    - matchArgs:
      - index: 0
        operator: DPort
        values:
        - '22'
        - '4444'
        - '5555'
      matchActions:
      - action: Post
```


tcp_connect 会观测 TCP 连接尝试。目标端口本身并不意味着流量具有恶意性或遭到了策略拒绝。UDP 53 端口的活动无法提供完整的 DNS 问题/答案分析；请使用适当的 DNS 遥测路径。

### 运行时强制执行

先从 Post/监控行为开始，并检查正常操作和误报。Sigkill 会发送信号；根据挂钩和内核行为，它无法撤销已经发生的影响。返回值覆盖需要受支持的系统调用/安全函数、内核设置和适当的错误结果，并非所有 kprobe 都支持此功能。

不要声称仅凭文件名或 argv 字符串就能普遍防止挖矿/反向 Shell。execve argv 是一个指针数组，而不是单个字符串参数。将其作为单个字符串读取，无法按预期检查完整命令行。请区分进程事件参数筛选和内核操作，并在获准且范围严格受限的实验环境中验证强制执行。

### Tetragon CLI 用法

```bash
kubectl exec -n kube-system ds/tetragon -c tetragon -- tetra getevents -o json
kubectl exec -n kube-system ds/tetragon -c tetragon -- \
  tetra getevents -o compact --namespace production --process curl
# Filter stored synthetic events locally:
tetra getevents -o json --namespace demo-app < events.jsonl
```

针对 DaemonSet 执行命令会选择一个 Pod/节点上的代理；这不是集群范围的聚合。此处只测试了 stdin 筛选路径。1.7.1 版本的 tetra tracingpolicy modify 实现也会创建 gRPC 客户端，因此未将其用作离线验证工具。

<span id="feature-comparison-table"></span>
<span id="use-case-recommendations"></span>

## Falco 与 Tetragon 对比

| 标准 | Falco | Tetragon |
|---|---|---|
| 策略 | 事件条件和规则集 | 内核挂钩、选择器、操作 |
| 常见用途 | 集成通知/存储的检测 | 进程可见性和显式挂钩强制执行 |
| 运行检查 | 驱动程序/插件/运行时元数据和事件丢弃 | BTF/挂钩支持、策略范围、副作用 |
| 性能 | 在实际负载下测量 CPU/内存/事件丢失 | 使用相同工作负载；仅使用 eBPF 不能证明其性能更优 |

同时部署两者并不一定是最佳选择。请考虑重复采集、节点权限、成本、运维复杂性和所需的强制执行能力。

## Kubernetes 审计日志

### 审计策略配置

此策略适用于**自行管理的 Kubernetes API 服务器**。将此 YAML 应用于 EKS 不会替换 EKS 的托管审计策略。请启用 EKS 控制平面审计日志，并配置 CloudWatch 访问权限、保留期限和加密。

```yaml
apiVersion: audit.k8s.io/v1
kind: Policy
omitStages:
- RequestReceived
rules:
- level: Metadata
  resources:
  - group: ''
    resources:
    - secrets
    - serviceaccounts/token
- level: Metadata
  resources:
  - group: ''
    resources:
    - pods/exec
    - pods/attach
    - pods/portforward
- level: Request
  resources:
  - group: rbac.authorization.k8s.io
    resources:
    - roles
    - rolebindings
    - clusterroles
    - clusterrolebindings
  verbs:
  - create
  - update
  - patch
  - delete
- level: Metadata
```


对 Secrets 和 serviceaccounts/token 使用 Request/RequestResponse 级别的日志记录可能会持久保存凭据正文，因此请使用 Metadata 级别。审计规则按首次匹配执行；请将敏感资源规则放在前面。仅使用 system:anonymous 无法捕获所有身份验证失败。请检查审计阶段、responseStatus 和身份验证日志。exec 审计记录并不等于录制终端会话中的每条命令。

### EKS 审计日志分析

```text
fields @timestamp, user.username, verb, objectRef.resource, objectRef.name, responseStatus.code
| filter objectRef.resource = "secrets"
| sort @timestamp desc
| limit 100
```

这是 CloudWatch Logs Insights 查询，不是 Bash。403 表示响应被拒绝；请单独归类成功的读取操作。启用日志记录后，请验证是否已开始收集并配置保留期限。

<span id="cryptocurrency-mining-detection"></span>
<span id="reverse-shell-detection"></span>
<span id="privilege-escalation-detection"></span>

## 运行时威胁检测模式

Seccomp 会限制系统调用，但遭拒绝的系统调用不一定会终止进程。操作可以返回 ERRNO、kill 或 notify。RuntimeDefault 表示运行时的配置文件；请显式设置该项，或验证 kubelet seccompDefault。仅使用 Kubernetes 1.27+ 并不会自动对每个 Pod 应用该配置文件。

AppArmor 需要节点支持并加载配置文件。Complain 模式会记录一般违规行为，但显式 deny 规则仍可阻止操作。readOnlyRootFilesystem 是容器 securityContext 字段；它不能阻止对可写卷、网络或内存的恶意使用。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: runtime-security-demo
  namespace: demo-app
  labels:
    app: runtime-security-demo
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
  - name: app
    image: registry.example.com/team/app:REPLACE_WITH_APPROVED_VERSION
    securityContext:
      allowPrivilegeEscalation: false
      readOnlyRootFilesystem: true
      capabilities:
        drop:
        - ALL
    resources:
      requests:
        cpu: 100m
        memory: 64Mi
      limits:
        cpu: 500m
        memory: 128Mi
    volumeMounts:
    - name: tmp
      mountPath: /tmp
  volumes:
  - name: tmp
    emptyDir:
      sizeLimit: 64Mi
```


当前的 GuardDuty Runtime Monitoring 支持 EKS EC2 节点和 EKS Auto Mode，但不支持 EKS Hybrid Nodes 或 EKS Fargate。请检查官方操作系统/内核/架构/代理版本矩阵和覆盖状态。启用该功能并不能证明每个节点都已获得健康覆盖。

Hubble 的 `--verdict DROPPED` 会显示被丢弃的流量；并非每次丢弃都是 NetworkPolicy 拒绝。请结合丢弃原因和策略判定进行检查。

<span id="forensics-container"></span>

## 事件响应

### Pod 隔离流程

标准 NetworkPolicy 允许规则采用并集。添加一个 ingress/egress 列表为空的策略，不会覆盖其他策略允许的连接。应用标签可能会选中属于该应用的多个 Pod。

1. 确认命名空间、Pod UID、节点、所属控制器和现有网络策略。
2. 选择获准的隔离机制。对于特定于 CNI 的显式拒绝或对现有允许规则的更改，请检查准确目标、影响和恢复方式。
3. 测试已建立和新建的连接；考虑 hostNetwork、节点流量和 CNI 的局限性。
4. 保护证据，并记录隔离、中断和恢复决策。

### 证据收集与取证

```bash
#!/usr/bin/env bash
# Authorized read-only Kubernetes API collection. Sensitive output stays in a private directory.
set -euo pipefail
if [[ $# -ne 3 ]]; then
  printf 'Usage: %s NAMESPACE POD OUTPUT_DIRECTORY\n' "$0" >&2
  exit 2
fi
namespace=$1
pod_name=$2
evidence_dir=$3
if [[ ! $namespace =~ ^[a-z0-9]([-a-z0-9]*[a-z0-9])?$ ]] || [[ ! $pod_name =~ ^[a-z0-9]([-a-z0-9.]*[a-z0-9])?$ ]]; then
  printf 'Invalid namespace or pod name\n' >&2
  exit 2
fi
umask 077
mkdir -- "$evidence_dir"
kubectl get pod "$pod_name" -n "$namespace" -o json > "$evidence_dir/pod.json"
kubectl describe pod "$pod_name" -n "$namespace" > "$evidence_dir/describe.txt"
kubectl logs "$pod_name" -n "$namespace" --all-containers=true --timestamps=true > "$evidence_dir/logs.txt"
# Previous logs may not exist. Record this separately instead of calling collection complete silently.
if ! kubectl logs "$pod_name" -n "$namespace" --all-containers=true --previous=true --timestamps=true > "$evidence_dir/previous-logs.txt" 2> "$evidence_dir/previous-logs-error.txt"; then
  printf 'Previous logs unavailable; inspect previous-logs-error.txt\n' >&2
fi
(
  cd -- "$evidence_dir"
  sha256sum -- pod.json describe.txt logs.txt previous-logs.txt previous-logs-error.txt > SHA256SUMS
)
printf 'API evidence written to %s. This is not a memory or filesystem snapshot.\n' "$evidence_dir"
```


此脚本通过 API 收集 Pod 元数据/日志，并记录校验和。它使用子进程模拟程序进行测试，涵盖失败情况和权限为 0700 的私有输出目录；没有针对真实集群进行测试。Pod 规格和日志可能包含机密/个人信息；请使用获准的存储和访问控制措施。

新建取证 Pod 不会自动在目标节点上运行，也不会与目标进程共享进程命名空间。hostPath /proc、SYS_PTRACE 和 NET_ADMIN 会授予大量访问权限；如有需要，请遵循获准的流程。emptyDir 不是持久化证据存储。归档临时容器的 `/` 并不自动等于目标容器文件系统的快照。

<span id="falco-to-elasticsearch"></span>
<span id="prometheus-grafana-dashboard"></span>

<span id="siemsoar-integration"></span>

## SIEM/SOAR 集成

请将 ServiceMonitor 命名空间、选择器和端口与实际的 Service 进行对照。Falco chart 提供指标 Service；Falcosidekick 在其 HTTP 端口上暴露指标。只有在 monitoring.coreos.com/v1 可用时，Sidekick chart 才会渲染 ServiceMonitor。

```promql
sum by (priority) (rate(falcosecurity_falcosidekick_falco_events_total[5m]))
```

这是 Falcosidekick 2.35.0 的已接收事件计数器。不要将原始的 falco_events_total 当作通用指标名称。请区分累计计数和区间速率；检查实际标签、重置、输出失败和缺失的抓取。即使是合成的 Slack/PagerDuty/SIEM 通知测试，也应与接收者和运维流程协调。

<span id="table-of-contents"></span>
<span id="recommendations"></span>

## 总结

本地检查涵盖了两条 Falco 规则、四种配置数据模式案例、三个 Tetragon JSON 筛选器和两个 CRD、三个 Helm chart，以及四种证据脚本成功/失败案例。未执行内核挂钩附加、检测效果验证、实际强制执行、GuardDuty 覆盖验证、审计/CloudWatch 收集或外部通知。

## 参考资料

- [Falco Kubernetes 安装](https://falco.org/docs/setup/kubernetes/)
- [Falco 0.45.0 配置](https://github.com/falcosecurity/falco/blob/0.45.0/falco.yaml)
- [Falcosidekick 2.35.0 配置](https://github.com/falcosecurity/falcosidekick/blob/2.35.0/config_example.yaml)
- [Tetragon 跟踪策略](https://tetragon.io/docs/concepts/tracing-policy/)
- [Tetragon 强制执行](https://tetragon.io/docs/concepts/enforcement/)
- [Tetragon 1.7.1 文件监控](https://github.com/cilium/tetragon/blob/v1.7.1/examples/quickstart/file_monitoring.yaml)
- [Kubernetes 审计](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/)
- [NetworkPolicy 语义](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Seccomp](https://kubernetes.io/docs/tutorials/security/seccomp/)
- [AppArmor](https://kubernetes.io/docs/tutorials/security/apparmor/)
- [EKS 控制平面日志](https://docs.aws.amazon.com/eks/latest/userguide/control-plane-logs.html)
- [GuardDuty EKS 运行时要求](https://docs.aws.amazon.com/guardduty/latest/ug/prereq-runtime-monitoring-eks-support.html)
- [MITRE ATT&CK 容器](https://attack.mitre.org/matrices/enterprise/containers/)
