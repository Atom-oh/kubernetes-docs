# 工作坊：评估 PII 模型和数据遮蔽流水线

> **最后更新**：2026年9月15日

可执行示例使用合成记录和手动构造的预测，在 CPU 上运行。其数值不代表经过训练的模型性能。

训练损失下降并不能证明 PII 已被妥善移除。模型可能找到了姓名，却漏掉电子邮件；也可能遮蔽了标注策略认定为非敏感的信息编号。本章会评估**实体提取和最终替换结果**，然后将错误与下一次数据实验联系起来。

请先阅读 [QLoRA 工作坊](05-qlora-finetuning-workshop.md)和[数据增强工作坊](06-data-augmentation-workshop.md)。命令从仓库根目录开始运行，并使用 Python 3.12。

亲自测试过：请参阅[在合成韩文金融 OCR 文档上微调前后比较 PII 遮蔽模型和泄漏检查决策模型](https://blog.atomai.click/pii-masking-decision-models/)（韩文）。

## 1. 区分模型和处理环节的职责

示例模型会输出 `TYPE<TAB>ORIGINAL` 候选项，而不是重写整份文档。

| 阶段 | 输入 → 输出 | 检查内容 |
| --- | --- | --- |
| 提取 | 原文 → 类型/值候选项 | 漏提、类型错误、虚构值 |
| 验证 | 候选项 → 与原文匹配且允许的候选项 | 语法、长度、允许的类型、原文匹配情况 |
| 替换 | 原文/候选项 → 遮蔽文本、映射、跨度 | 重复、覆盖不完整、冲突、重叠 |
| 残留检查 | 遮蔽结果 → 批准或复核 | 独立规则/检测器、策略、不支持的输入 |
| 交付 | 已批准的文档 → 下游系统 | 排除映射、访问控制、日志记录范围 |

原文匹配只能证明候选项出现在原文中，不能证明其语义类型正确，也不能证明没有其他 PII。组合多个检测器也不会让它们的错误相互独立。

`pseudonymize_text()` 会创建可逆的令牌映射。保留 `[PERSON_1]` 的映射，与在没有还原功能的情况下移除某个值，目的是不同的。仅仅丢弃映射，并不能证明剩余上下文无法识别某人。

## 2. 划分训练集、验证集和最终测试集的职责

1. **训练集**：更新参数并应用训练数据增强。
2. **验证集**：选择秩、学习率、轮数/步数、数据混合比例和输出规则。
3. **锁定测试集**：评估选定的模型和处理策略。
4. **挑战集**：分别检查 OCR、长文档、不熟悉的模板、罕见类型、嵌入的指令及其他困难条件。

如果最终测试集上的失败影响了下一次模型选择，那么该测试集就已经参与了开发。记录这一变更，并准备另一个评估版本。说明数据划分是依据文档系列、客户、模板、时间还是其他维度进行的。

**历史版本的 `src/train.py` 会在每次运行时，使用 `test_records` 评估基线和微调后的预测。不要原样使用此行为来反复执行** HPO 循环。调优实现应基于验证集选择候选项，并单独记录最终测试步骤。下面的 CPU 练习不会运行该启动程序。

## 3. 在 CPU 上复现“F1 更高，但仍有问题”

使用两份文档：

- 一份正例文档，其中的合成姓名和 `example.com` 电子邮件已标注。
- 一份负例文档，其中的文档编号按此策略不属于 PII。

基线模型只找到了姓名。候选模型找到了姓名和电子邮件，但错误地将负例文档中的编号标记为账号。预测是手动构造的，没有调用模型，因此可以核对指标计算。两个语言版本都使用相同的合成韩文样例。

```bash
cd examples/ai-ml/qwen-pii-finetuning
mkdir -p "${XDG_CACHE_HOME:-$HOME/.cache}"
export PII_EVAL_DIR="$(mktemp -d "${XDG_CACHE_HOME:-$HOME/.cache}/pii-evaluation.XXXXXX")"
python3 - <<'PY'
import json
import os
from pathlib import Path

out = Path(os.environ["PII_EVAL_DIR"])
records = [
    {
        "id": "positive-1",
        "source_text": "담당자 김가상, 이메일 synthetic.ko.01@example.com",
        "entities": [
            {"type": "PERSON", "original": "김가상"},
            {"type": "EMAIL", "original": "synthetic.ko.01@example.com"},
        ],
        "target_tsv": "PERSON\t김가상\nEMAIL\tsynthetic.ko.01@example.com",
    },
    {
        "id": "negative-1",
        "source_text": "문서번호 DOC-2026-001의 처리 상태를 확인합니다.",
        "entities": [],
        "target_tsv": "",
    },
]
baseline = [
    {"id": "positive-1", "content": "PERSON\t김가상", "parse_success": True},
    {"id": "negative-1", "content": "", "parse_success": True},
]
candidate = [
    {
        "id": "positive-1",
        "content": records[0]["target_tsv"],
        "parse_success": True,
    },
    {
        "id": "negative-1",
        "content": "ACCOUNT\tDOC-2026-001",
        "parse_success": True,
    },
]
for name, rows in (
    ("gold", records), ("baseline", baseline), ("candidate", candidate)
):
    with (out / f"{name}.jsonl").open("x", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
PY

for phase in baseline candidate; do
  python3 -m src.evaluate \
    --test-jsonl "$PII_EVAL_DIR/gold.jsonl" \
    --predictions-jsonl "$PII_EVAL_DIR/$phase.jsonl" \
    --output-json "$PII_EVAL_DIR/$phase-metrics.json" \
    --environment cpu-demo --phase "$phase-demo" \
    --model-id synthetic-fixture-no-model \
    --duration-seconds 0 --hourly-usd 0
done

python3 - <<'PY'
import json
import os
from pathlib import Path

out = Path(os.environ["PII_EVAL_DIR"])
for phase in ("baseline", "candidate"):
    m = json.loads((out / f"{phase}-metrics.json").read_text())["metrics"]
    print(phase, json.dumps({
        "entity": m["entity"],
        "leaked_documents": m["documents"]["leaked"],
        "extra_pairs": m["entities"]["over_redacted"],
        "round_trip": m["tokenization"]["round_trip_rate"],
    }))
PY
```

`--test-jsonl` 是评估 CLI 的参数名。这里指向的是手写练习文件，而非生产环境中的最终留出集。

预期结果：

| 指标 | 基线 | 候选 |
| --- | ---: | ---: |
| TP / FP / FN | 1 / 0 / 1 | 2 / 1 / 0 |
| 精确率 | 1 | 2/3 |
| 召回率 | 1/2 | 1 |
| 实体 F1 | 2/3 | 0.8 |
| 存在未覆盖金标实体的文档数 | 2 份中有 1 份 | 2 份中有 0 份 |
| 多余提取对 | 0 | 1 |
| 往返率 | 1 | 1 |

候选模型提高了 F1，但也引入了对文档编号的遮蔽。两种预测都能正确完成往返还原：**成功还原不能替代 PII 检测质量**。零时长和零小时价格描述的是这个手动构造的样例，并不表示 GPU 训练免费。

## 4. 检查每个指标的统计单位

该软件包的 `entity` 和 `per_type` 指标会比较文档级别的 `(TYPE, ORIGINAL)` 集合。同一文档中重复出现的相同对只计一次。这不是基于独立跨度标注计算的 NER F1。

| 指标 | 用途 | 需要检查的局限 |
| --- | --- | --- |
| 按类型统计的召回率 | 找出漏掉的 PII 类别 | 报告评估中罕见实体的数量 |
| 按类型统计的精确率 | 识别被遮蔽的非敏感文本 | 需要一致的标注策略 |
| 文档泄漏率 | 存在任何未覆盖金标实体的文档 | 无法衡量金标中不存在的 PII |
| 实体泄漏率 | 对金标值所有匹配出现位置的覆盖情况 | 通过搜索值而非金标偏移量来推断跨度 |
| `over_redaction_rate` | FP / 预测对数 | 并非不必要移除的字符占比 |
| `hallucination_rate` | 不在原文中的允许 TSV 候选项 | 其分母不包括不允许的类型和普通文本 |
| 解析成功率 | 调用方提供的格式处理状态 | 当前辅助函数会接受只包含部分有效行的某些输出 |

应设计严格的服务端解析器，验证每一行，并针对格式错误的行、截断的补全内容和输入长度超限明确返回失败。静默丢弃错误行不得导致系统将其解释为“未发现 PII”。当前的 `parse.success_rate` 不能证明已经实现了这种严格行为。

对于没有金标标注的线上文档，无法计算同样基于金标的泄漏率。应观察经过复核的样本、残留检测器和弃答/复核率，同时明确每项指标实际衡量的内容。

## 5. 将错误转化为下一次数据实验

在有访问控制的评估工作区中调查文档级错误。常规日志应记录错误类别、长度区间、语言、模板 ID 和汇总数据，而不是原文。

| 观察到的错误 | 首先检查 | 下一次实验 |
| --- | --- | --- |
| 能找到姓名，却漏掉账号 | 按类型统计的数量和缺失的标注 | 添加账号上下文训练样例 |
| 处理带空格的姓名或 OCR 时失败 | 原文与标签的表面形式是否对齐 | 同步增强原文和标签 |
| 将文档编号标记为账号 | 负例覆盖情况和上下文对比 | 添加匹配的正例/负例数字上下文 |
| 漏掉长文档末尾的 PII | 提示截断和补全长度预算 | 评估分块边界、重叠和偏移量重建 |
| 对不熟悉的姓名效果差 | 训练集/测试集中的实体重叠 | 采用实体留出评估并新增训练样例系列 |
| 对新布局效果差 | 模板划分 | 采用模板留出评估并使用获批模板进行训练 |
| 遵循了原文中嵌入的指令 | 将文档作为数据处理的方式 | 添加合成的嵌入指令样例并检查输出 Schema |
| 损失下降但召回率降低 | 验证集污染、过拟合、输出限制 | 比较检查点和提前停止标准 |

不要把测试失败样例复制到训练集中，再宣称模型在同一测试集上有所改进。应记录错误分析集已影响开发，并确定一个新的最终评估集。

## 6. 联合设计训练和推理长度

`max_sequence_length=1024` 并不意味着可以处理 1,024 个文档字符。聊天模板、系统指令、原文和目标补全内容都会占用分词器预算。韩文、英文和数字的字符与 token 比例并不相同。

- 确认训练期间的截断不会移除所有监督目标 token。
- 推理时不要把被截断掉的输入区域中的 PII 当作不存在。
- 分块处理需要源文本偏移量、重复内容协调、跨边界实体处理以及重复出现项处理。
- 应专门测试跨越边界的 PII，不要假设只要有重叠区域就足够。
- 应明确报告输入溢出和输出不完整的情况，而不要将部分结果标记为完整。

## 7. 在测量前编写验收表

下表是供团队记录**证据和标准的模板**，不代表仓库已达到的性能，也不是通用数值门槛。

| 领域 | 证据 | 证据不足时的操作 |
| --- | --- | --- |
| 标签与数据划分 | 标注版本、系列/划分/哈希值、子群体计数 | 重新构建评估 |
| 候选项选择 | 验证集比较、变更变量、决策 | 再进行一次受控实验 |
| 最终质量 | 锁定测试集的按类型结果和错误数 | 暂缓部署 |
| 输出约定 | 空响应、格式错误和截断响应测试 | 修复解析/弃答机制 |
| 处理策略 | 替换跨度、映射生命周期、残留检查 | 修复策略或处理流程 |
| 运维行为 | 按长度统计的延迟、内存、超时、吞吐量 | 调整容量和长度限制 |
| 复现/恢复 | 基础模型/分词器修订版本、适配器哈希值、环境、先前版本 | 完成打包 |

**在评估前**，先为任务选择具体的 F1、召回率和延迟标准。在小样本中观察到零错误，并不能证明实际错误率为零。子群体结果应显示分子和分母。

## 8. 从 SageMaker 产物到服务包

Training Job 状态达到 `Completed` 说明训练任务已终止。创建端点、加载适配器、验证输出以及批准遮蔽结果，都是独立步骤。

1. 从 `/opt/ml/model` 和 MLflow 保留适配器、配置和汇总结果。
2. 将基础模型/分词器的确切修订版本、聊天模板、量化设置和解析器版本与适配器一同记录。
3. 在预期环境中测试重新加载和确定性解码。适配器本身并不是完整独立的基础模型。
4. 在影子或有限范围的金丝雀工作流中观察长度、输出格式和错误率。
5. 对**模型 + 分词器 + 解析器 + 策略**的组合进行版本管理，以便一起回滚。

本章不会实现或部署端点，也不会提供严格的发布封装程序。真实部署还必须测试 CloudWatch、MLflow 自动记录/跟踪、错误和请求跟踪中源文本/补全内容/映射的暴露情况。适配器会受到训练数据的影响，因此共享前也需要单独审查。

## 检查理解情况

1. 为什么不立即部署 F1 更高的候选模型？**它对一份负例文档增加了遮蔽，而且两份合成文档不足以构成有代表性的评估。**
2. 100% 往返率是否意味着所有 PII 都已移除？**不是。只有被替换值的还原可能成功了。**
3. 如果同一个测试集用于选择多个秩，结果如何？**它参与了选择，不再是独立的最终测试集。**
4. 与原文匹配的候选项一定是 PII 吗？**不是；文档编号就是反例。**
5. 在没有标签的流量中，仅凭模型输出能计算此评估器的泄漏率吗？**不能；这需要金标标注。**

## 参考资料

- [仓库评估 CLI](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/ai-ml/qwen-pii-finetuning/src/evaluate.py)
- [实际指标实现](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/ai-ml/qwen-pii-finetuning/src/metrics.py)
- [替换和重建](https://github.com/Atom-oh/kubernetes-docs/blob/main/examples/ai-ml/qwen-pii-finetuning/src/pii_tokens.py)
- [PEFT 检查点格式](https://huggingface.co/docs/peft/v0.17.0/en/developer_guides/checkpoint)
- [SageMaker 容器目录](https://docs.aws.amazon.com/sagemaker/latest/dg/amazon-sagemaker-toolkits.html)
- [Presidio Anonymizer 操作和还原](https://github.com/microsoft/presidio/blob/main/presidio-anonymizer/README.md)

上一篇：[数据增强工作坊](06-data-augmentation-workshop.md) · [学习路径](README.md)

[工作坊测验](../../quizzes/ai-ml/sagemaker-ai/07-pii-evaluation-release-quiz.md)
