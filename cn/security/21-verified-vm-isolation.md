# 形式化验证的 VM 隔离保证范围

> **re:Invent 2026 系列 · 第 5 篇**\
> **测试环境**：Verus 0.2026.12.20、Rust 1.100.1、运行于 arm64 Linux 上的 Ubuntu 24.04 容器\
> **最后更新**：2026 年 12 月 28 日

AWS 宣布 Nitro Isolation Engine 是一个其 VM 隔离已通过机器检查证明的组件。本页说明此类证明究竟保证了**哪项规范、基于哪个模型、依赖哪些假设**。一个用 Rust 编写并由 Verus 证明的小型模型，展示了形式化验证可能无法覆盖的三种情况。

本页不测试该引擎。下面的实验结果既不能证明 Nitro Isolation Engine 安全，也不能证明它不安全。

## 1. Nitro Isolation Engine 所处的位置

Nitro Isolation Engine 是一个 Rust 程序，负责管理虚拟机监控程序中与 VM 隔离有关的部分。虚拟机监控程序的其余部分不会直接访问来宾内存，而是通过定义好的 hypercall 向引擎发出请求。据 AWS 称，该引擎首次在 re:Invent 2025 上公布，并且自 2026 年 6 月 11 日起已在[所有 Graviton5 实例上推出](https://aws.amazon.com/blogs/compute/aws-nitro-isolation-engine-formally-verifying-the-hypervisor-in-the-aws-nitro-system/)。

```mermaid
flowchart TB
    VMA[Guest VM A] --> HV
    VMB[Guest VM B] --> HV
    HV[Hypervisor<br/>scheduling, devices] -->|hypercall| NIE[Nitro Isolation Engine<br/>Rust: VM creation, vCPU, memory]
    NIE --> HW[Graviton5 hardware]
    PROOF[Isabelle/HOL proof<br/>over a µRust model] -. verifies .-> NIE
```

证明的规模取决于资料的发布日期：约 260,000 行（[TYPES 公告](https://lists.seas.upenn.edu/pipermail/types-announce/2025/012222.html)，2025 年 12 月）和约 330,000 行（[白皮书](https://d1.awsstatic.com/onedam/marketing-channels/website/aws/en_US/whitepapers/compliance/nitro-isolation-engine-whitepaper.pdf)，2026 年 6 月）。这些数字统计的是**模型和证明**的行数，既不代表引擎代码的规模，也不代表保证范围。

## 2. 证明与测试的比较

| 方面 | 随机测试 | 形式化验证 |
|---|---|---|
| 覆盖范围 | 实际运行过的输入 | 模型范围内的每一种输入 |
| 前提条件 | 测试配置必须能触发缺陷条件 | 模型和假设必须符合现实 |
| 失败的含义 | 执行时出现了反例 | **无法证明**该属性成立 |

白皮书中的例子：一条带有三个 64 位参数的指令有 2^192 种输入。穷举测试不可能完成；证明则能一次性处理“任意值”。

## 3. 一个可复现的小型模型

大约 90 行 Rust 代码模拟虚拟机监控程序将页面分配给 VM、再收回页面的过程，另有大约 110 行规范和证明提示。`owner[p] == 0` 表示页面空闲；`vm + 1` 表示页面归属于该 VM。这两个属性对应白皮书中的**单一所有权**和**复用前清零**。

```mermaid
sequenceDiagram
    participant A as VM A
    participant E as page allocator
    participant B as VM B
    A->>E: alloc(slot)
    E-->>A: zero-filled page p, owner[p]=A+1
    A->>E: write(p, secret)
    A->>E: release(slot)
    E->>E: scrub(p): zero every word
    E->>E: owner[p]=0
    B->>E: alloc(slot)
    E-->>B: page p (contents are 0)
```

成功分配的后置条件指出，新页面为零，并且**所有其他 VM 看到的内容都保持不变**。

```rust
if ok {
    &&& valid(w, vm, slot)
    &&& !mapped(w, vm, slot)
    &&& w2 =~~= put(w, vm, slot, Some(zeros(words)))
}
```

单一所有权是一个对整个表进行全称量化的陈述。由于使用了 `forall`，一个证明既适用于 4 个 VM，也适用于 256 个 VM。

Verus [逐个函数进行验证](https://verus-lang.github.io/verus/guide/requires_ensures.html)。检查 `release` 时，它只使用 `scrub` 的 `ensures`，而不查看其函数体。

```rust
pub fn release(&mut self, vm: usize, slot: usize) -> (ok: bool)
    requires old(self).inv(),
    ensures final(self).inv(), final(self).words == old(self).words, final(self).slots == old(self).slots,
        release_ok(old(self).world(), final(self).world(), vm, slot, ok),
{
    match self.lookup(vm, slot) {
        None => false,
        Some(p) => {
            self.scrub(p);
            self.table[vm][slot] = None;
            self.owner[p] = 0;
            true
        }
    }
}
```

循环也要[单独验证](https://verus-lang.github.io/verus/guide/while.html)，因此需要 `invariant` 和 `decreases` 子句来证明循环会终止。

### 运行方法

只需 git 和 Docker（镜像约 1 GB，无需 AWS 账户；未在 x86 上运行）。

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/Atom-oh/tech-blog
cd tech-blog && git sparse-checkout set assets/data/verified-vm-isolation
cd assets/data/verified-vm-isolation/scripts
docker build -t page-proof .
docker run --rm -it page-proof
```

```text
$ verus --no-cheating src/main.rs
verification results:: 13 verified, 0 errors
$ patch -p1 < variants/01-bug.patch      # removes the scrub call in release()
$ verus src/main.rs
error: postcondition not satisfied
verification results:: 12 verified, 1 errors
```

`--no-cheating` 会拒绝 `external_body` 等标记；这些标记会让验证器直接信任代码，而不是进行检查。

## 4. 对 10 个缺陷进行比较

这些缺陷和测试次数在[运行测试之前就已确定](https://github.com/Atom-oh/tech-blog/blob/main/assets/data/verified-vm-isolation/plan.md)。测试使用了 `uniform`（均匀抽取值）和 `edge`（混入边界值，例如 0、最大值以及 255–257 个 VM）。每次操作后，都会将所有 VM 的状态与单独编写的参考模型进行比较。

- **7 个缺陷**也被 `uniform` 捕获，中位数出现在第 19 到第 2,102 次操作（最晚一次在第 5,967 次）。
- **缺陷 7**（只检查低 32 位后跳过清零）：`edge` 立即捕获，`uniform` 未能捕获。
- **缺陷 8**（所有者编号存储在 `u8` 中，因此第 256 个 VM 看起来像是没有所有者）：固定使用 4 个 VM 的 `uniform` 无法触发该缺陷（`edge` 会在部分轮次中混入 255–257 个 VM）。
- **缺陷 9**（写入计数存储在 `u8` 中，达到 256 后回绕为 0）：每轮 200 次操作无法触发该缺陷；即使将 `uniform` 延长到每轮 5,000 次操作，也未能捕获。
- **证明拒绝了全部 10 个缺陷**。每种测试各运行 10 亿次操作时，`uniform` 漏掉了 3 个缺陷，`edge` 漏掉了 1 个。

证明不会寻找触发缺陷的值，而是报告**无法证明成立的那一行**。

```text
error: invariant not satisfied before loop
  --> src/pages.rs:76:23
76 |             invariant me == vm + 1, *self == *old(self), self.inv(), p <= self.owner@.len(),
   |                       ^^^^^^^^^^^^
note: recommendation not met: value may be out of range of the target type …
73 |         let me = (vm + 1) as u8;
```

反过来，**证明失败也不一定意味着存在缺陷**。从末尾开始清零页面，结果相同，但会被拒绝，因为“前 i 个字为 0”这一不变量不再适用；修改 `invariant` 和 `decreases` 行后就能通过。保持证明与代码同步，是修改代码所需付出的成本。

## 5. 三种通过证明却仍会泄露的情况

这三种变体的结果都是 `13 verified, 0 errors`。

| 类型 | 变体 | `--no-cheating` | 随机测试，10 亿次操作 |
|---|---|---|---|
| A. 规范缺失 | 从分配后置条件和不变量中删去“填零”，随后移除清零操作 | 通过 | 两种模式都在全部 5 个种子上捕获了该问题（第 16–88 次操作） |
| B. 信任假设错误 | 用 `external_body` 声明 16 个字会被清除，实际只清除 8 个 | **拒绝** | 两种模式都通过（从未执行到该路径） |
| C. 模型之外的信道 | 跳过从未写入过的页面的清零操作 | 通过 | 通过 |

**A. 规范缺失**。工具只检查写下来的内容。若没有“填零”这一要求，即使新 VM 读取了前一个 VM 的数据，代码也能通过。

```text
$ /tmp/A-spec-gap peek
VM 1이 새 페이지를 받음: true
VM 1이 읽은 내용: VM0-secret-key-0123456789-abcdef
```

程序以韩语输出：“VM 1 收到了新页面”和“VM 1 读取的内容”。

**B. 信任假设。**[`external_body`](https://verus-lang.github.io/verus/guide/reference-attributes.html) 不查看函数体而直接假设契约成立，默认情况下也不会有任何机制报告两者不一致。测试页面最多只有 8 个字，因此从未调用该路径。在 `uniform` 测试中只将页面大小增加到 32 个字后，全部 5 个种子都在 141 次操作内捕获了该问题。测试可以补充证明所依赖的假设，**但前提是测试配置确实会调用相关代码**。

**C. 时间信道**。模型中没有时间，因此无法表达任何与时间有关的属性。下表展示了如何根据清理 256 个页面（1 MiB）的 `destroy` 调用耗时，猜测某个 VM 是否曾写入内存；每个变体使用 25 个种子，每个种子进行 25,000 次猜测。

| 代码 | 猜测正确次数 |
|---|---|
| 只清除写过的页面（C） | 24,999 / 25,000 |
| 始终清除（正确做法） | 12,824 / 25,000（51.3%） |

对于 C，没有写入内容时调用耗时约为 0.7µs，写入过内容时通常约为 52µs（偶尔超过 90µs）。机器也在运行其他任务，因此有意义的只是两种分布之间的差异，而非绝对数值。按种子重新计算后，正确代码的 51.3% 对应 t≈2.1；实际偏差可能存在，但这并非有力证据，而且尚未确定其原因。这是在同一个程序内部测得的结果，而非 VM 之间的测量结果。

即使这两个属性都成立，**仍必须单独写明除此之外的属性**。只有一个页面时，“没有剩余页面”这一回答就足以让 VM 0 向 VM 1 传递一个值；而在释放时不重置 `owner` 的代码虽然得到 `13 verified`，却从第三次分配开始就会失败。

## 6. 引擎文档所述的假设和范围

以下内容是对 AWS 文档的转述，未经独立验证（核查日期：2026 年 12 月 27 日）。

| 领域 | 文档所述内容 | 缓解措施（文档所述） |
|---|---|---|
| 规范 | 假定规范符合意图。如果允许的信息流写得过于宽泛，证明仍可能成立，但保证会更弱 | 开发团队和验证团队共同制定规范；明确列出解除保密限制的项目 |
| 信任假设 | Rust 编译器、Graviton5 硬件、引导加载程序和固件、Isabelle 内核和运行时、手动进行的 Rust→µRust 翻译、简化的页表位布局 | 对于编译器、翻译和页表：将真实二进制文件的执行轨迹与模型进行比对（硬件只覆盖部分内容）。假定引导加载程序和固件正确 |
| 模型之外 | 缓存、分支预测、推测执行 | 将机密信息保留在引擎的地址空间之外（该 VM 运行期间除外），不共享 L1 缓存 |
| 范围 | VM 创建和配置、vCPU 和内存管理；部分涵盖中止处理。不包括设备管理、虚拟中断、在线更新和迁移。模型中不包括多 CPU 并发执行 | 采用传统测试和锁定规则；锁使用 Iris 和 Verus 单独证明。模型之外代码中的错误仍可能使证明失效 |

所述属性包括机密性和完整性、功能正确性、无运行时错误和内存安全。**其中不包括可用性**。证明操作会终止、锁不会死锁，与“服务器永不停止”是不同的。来宾内部的漏洞和安全组设置与此证明无关。

白皮书称复用前总会进行清零，并且新所有者在清零完成前无法看到页面。按字面理解，这也意味着不会跳过已经为零的页面。仅凭这句话，无法判断得到证明的属性究竟是“执行了清零操作”，还是“新所有者看到的内容为零”。如果是后者，跳过清零的 C 类代码也可能通过（这是一种解读）。白皮书中没有发现对处理时间本身泄露信息的信道的说明。

## 7. “经过形式化验证”核查清单

1. 证明了哪项属性（机密性、内存安全、功能正确性，……）？
2. 保证范围有多大？其余部分如何检查？
3. 有哪些假设（编译器、硬件、证明工具、手写模型）？
4. 如何阻止模型之外的信道（时间、缓存、并发、资源耗尽）？
5. 正在运行的代码是否就是经过证明的代码？白皮书称，经过证明的版本会在启动时通过远程方式确认，在线更新会附加签名记录（更新功能本身不在证明范围内）。文档中未发现是否会对每次部署重新进行证明的说明。
6. 第三方能否检查？2026 年 6 月，AWS 表示**计划**开放源代码和证明供审查；尚未确认此事是否已经实现。证明所用的 [AutoCorrode](https://github.com/awslabs/AutoCorrode) 工具是公开的。

## 测量范围和限制

- 直接运行：24 个代码变体的证明、每个缺陷两种随机测试（5 个种子，每个种子最多 2 亿次操作），以及时间实验（每个变体 25,000 次猜测）。
- 后续增加：32 字页面测试、每轮 5,000 次操作的测试，以及使用 25 个种子重新进行的时间测量（首次 5 个种子中正确代码的 52.3% 结果未采用）。
- 模型仅涵盖单个 CPU 上的顺序执行：不包括多 CPU、设备或缓存。
- 未确认：引擎的实际行为和证明文件，以及在 x86 上的执行情况。

## 参考资料

- [原文（韩语）](https://blog.atomai.click/verified-vm-isolation/) · [脚本和原始数据](https://github.com/Atom-oh/tech-blog/tree/main/assets/data/verified-vm-isolation)
- [介绍 Nitro Isolation Engine](https://aws.amazon.com/blogs/compute/aws-nitro-isolation-engine-formally-verifying-the-hypervisor-in-the-aws-nitro-system/) · [白皮书](https://d1.awsstatic.com/onedam/marketing-channels/website/aws/en_US/whitepapers/compliance/nitro-isolation-engine-whitepaper.pdf)
- [Amazon Science：证明的结构](https://www.amazon.science/blog/ec2s-formally-verified-isolation-engine-provides-mathematical-assurance-of-virtual-machine-isolation) · [ITP 2026 摘要](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.ITP.2026.1)
- [Verus 指南](https://verus-lang.github.io/verus/guide/) · [Kani](https://model-checking.github.io/kani/)
- [共享内核的容器](../kernel/04-containers-share-kernel.md) · [测验](../quizzes/security/21-verified-vm-isolation-quiz.md)
