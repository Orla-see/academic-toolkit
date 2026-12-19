# GQA · 证据索引

[一页结论卡](01-card.md) · [完整笔记](02-notes.md)

- 底本：Ainslie 等，[GQA: Training Generalized Multi-Query Transformer Models from Multi-Head Checkpoints](https://aclanthology.org/2023.emnlp-main.298/)，EMNLP 2023 会议版，DOI 10.18653/v1/2023.emnlp-main.298。
- 范围：全文含图表
- 覆盖说明：核对 PDF 共 7 页，正文 §1–5、局限、图 1–6、表 1 和附录 A。以下按文件页序定位，印刷页为 4895–4901。没有复现实验。
- 图号清单：1, 2, 3, 4, 5, 6

## 逐条证据

### E01

- 来源：原文
- 定位：[PDF p.1](https://aclanthology.org/2023.emnlp-main.298.pdf#page=1) · §1 引言左右栏
- 证据：作者把自回归解码的困难归因于逐步读取权重和历史键值的带宽开销，指出单一键值头可能牺牲质量，单独从头训练又有成本。
- 边界：这是研究动机。目标服务的主要瓶颈仍需独立测量。

### E02

- 来源：原文
- 定位：[PDF p.1](https://aclanthology.org/2023.emnlp-main.298.pdf#page=1) · §2.1 图 1，[PDF p.2](https://aclanthology.org/2023.emnlp-main.298.pdf#page=2) · §2.2 图 2
- 证据：图 1 对键投影矩阵取均值，图注和正文也说明值投影同样处理。图 2 保留 8 个查询头，三种示意的键值头数依次为 8、4、1。分组转换只在组内平均，随后继续预训练。
- 边界：示意图定义了共享方式，无法直接读出速度或质量。图中间的 4 组和主实验所选组数不同。

### E03

- 来源：原文
- 定位：[PDF p.2](https://aclanthology.org/2023.emnlp-main.298.pdf#page=2) · §3.1 配置和继续预训练，[PDF p.3](https://aclanthology.org/2023.emnlp-main.298.pdf#page=3) · 左栏计时与 §3.2
- 证据：在 T5.1.1 解码器自注意力与交叉注意力中改造 K/V。主实验 α = 0.05，文中报告继续训练约耗 600 TPUv3 芯片天。计时用 8 个 TPU，按 TPUv4 单芯片每样本报告，每 TPU 批量取可容纳的最大值且上限为 32，分别优化并行策略。
- 边界：训练和推理使用的硬件口径不同，计时也不能等同于固定并发下单个用户的响应时间。

### E04

- 来源：原文
- 定位：[PDF p.3](https://aclanthology.org/2023.emnlp-main.298.pdf#page=3) · 表 1 的三个 XXL 行，推理时间、平均分及各任务列
- 证据：按 MHA、GQA-8、MQA 的顺序，平均分为 47.2、47.1、46.6，时间列标 s，读数为 1.51、0.28、0.24。GQA-8 与 MHA 的 PubMed 分别为 47.7、47.5，TriviaQA 分别为 81.6、81.9。
- 边界：平均分混合多个任务指标，表中没有等效性检验。时间单位与同页图 3 有冲突，见 E05。

### E05

- 来源：原文
- 定位：[PDF p.3](https://aclanthology.org/2023.emnlp-main.298.pdf#page=3) · 图 3 横轴及图注
- 证据：横轴标 ms。三个 XXL 点中，MQA 在最左，GQA 略靠右且更高，MHA 在最右且略高于 GQA。横轴数值尺度与表 1 相近。
- 边界：相对排序与表 1 相符，绝对单位无法从这两处唯一确定。不能把两者按相同数值直接换算。

### E06

- 来源：原文
- 定位：[PDF p.3](https://aclanthology.org/2023.emnlp-main.298.pdf#page=3) · §3.3 子集及转换策略，[PDF p.4](https://aclanthology.org/2023.emnlp-main.298.pdf#page=4) · 图 4
- 证据：消融选 CNN/Daily Mail、MultiNews 和 TriviaQA。图 4 的 T5-Large 转 MQA 实验中，α = 0.05，按表现从高到低为均值、首头、随机初始化。
- 边界：横轴截断使条长差异显眼。比较针对 Large 上的 MQA，未单独证明 XXL 上的 GQA 也按相同幅度受益。

### E07

- 来源：原文
- 定位：[PDF p.4](https://aclanthology.org/2023.emnlp-main.298.pdf#page=4) · 图 5，α 为 0、0.05 和 0.1 的点
- 证据：在 T5-XXL 的子集评测中，未继续预训练时 GQA-8 高于 MQA。两者从 0 到 0.05 的增益均大于从 0.05 到 0.1 的增益。
- 边界：这是所测预算下的趋势。只测到这些点，无法推出 5% 是全局最优预算。

### E08

- 来源：原文
- 定位：[PDF p.4](https://aclanthology.org/2023.emnlp-main.298.pdf#page=4) · 图 6 与 §3.3 组数讨论
- 证据：输入长度 2048、输出长度 512，GQA-XXL 的横轴组数为 1、4、8、16、32、64，纵轴为每样本耗时（s）。1 至 8 组的点接近，32 至 64 组明显上升。
- 边界：图 6 只画耗时，无法从中读出各组的质量。长度固定，不能用来消解表 1 与图 3 的跨任务计时单位冲突。

### E09

- 来源：原文
- 定位：[PDF p.5](https://aclanthology.org/2023.emnlp-main.298.pdf#page=5) · 左栏 Limitations
- 证据：作者指出摘要指标无法完整刻画生成质量，未对照从零训练的同类 XXL 模型，只在编码器与解码器并存的架构上评测。
- 边界：关于纯解码器模型可能获益更多的说法属于作者预期。

### E10

- 来源：附录
- 定位：[PDF p.7](https://aclanthology.org/2023.emnlp-main.298.pdf#page=7) · 附录 A
- 证据：作者报告从零训练的 T5-Large MQA 出现损失尖峰和长输入微调发散。继续预训练后的 MQA 仍有高方差，在不稳定任务上取三次微调均值。作者认为所试 GQA 较稳定。
- 边界：文中未进一步定位根因，不能把三次均值推广成所有实验的统一重复次数。
