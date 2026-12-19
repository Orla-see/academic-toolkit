# GQA 精读 · 少存几份 KV，能否保住多头注意力的质量？

Joshua Ainslie 等，EMNLP 2023 · [会议版原文](https://aclanthology.org/2023.emnlp-main.298/) · [一页结论卡](01-card.md) · [证据索引](03-evidence.md)

已读全文、6 张图、表 1 和附录 A。第 4 节把论文思路带到 Qwen3、投机解码和昇腾，依据公开代码分析，未在 NPU 上跑分。

[背景与问题](#背景问题与方法) · [四项技术](#关键技术与具体实现) · [逐图读实验](#逐图解读与结论) · [推理与投机](#推理优化与开源实现) · [vLLM Ascend](#vllm-ascend) · [SGLang](#sglang) · [实验建议](#优先实验)

## 背景、问题与方法

**每次只生成一个 token，为什么还要反复读很长的历史？** 生成下一词时，每个查询头都要在已经生成的序列里寻找相关信息。历史的键和值可以缓存，省掉重算，但仍要从存储器读回来。多头注意力（MHA）让每个查询头有独立的键值头，序列越长，这笔读取成本越高。多查询注意力（MQA）让所有查询头共享一套 K/V，节省带宽，却可能损失质量，论文还观察到部分训练不稳定。[E01](03-evidence.md#e01) [E10](03-evidence.md#e10)

作者要解决两个实际问题。**已经有一份昂贵的 MHA 权重，能否不从零训练？共享到什么程度值得？** 他们提出分组查询注意力（GQA）。保留所有查询头，在每组内合并键和值的投影权重，再用原预训练配方短暂续训。推理时，组内多个查询头共用一份历史 K/V，各自计算注意力。[E02](03-evidence.md#e02)

在 T5-XXL 上，GQA-8 追加了原预训练步数的 5%。平均分从 MHA 的 47.2 变成 47.1，按表 1 同列计算，每样本用时约为 MHA 的 **18.5%**，比 MQA 多约 **16.7%**。计时使用 TPUv4，各模型分别优化并行方式与批量。图 3 和表 1 的时间单位冲突，绝对耗时留待核实。这个结果无法直接预测 Ascend 上的逐 token 延迟。[E03](03-evidence.md#e03) [E04](03-evidence.md#e04) [E05](03-evidence.md#e05)

## 关键技术与具体实现

| 环节 | 改在哪里 | 交给下一步的东西 |
| --- | --- | --- |
| 1. 分组 | 选择哪些查询头共享同一套 K/V | 查询头到键值头的映射 |
| 2. 权重转换 | 对每组的 K 和 V 投影分别求均值 | 维度更小的两组投影矩阵 |
| 3. 继续预训练 | 让模型适应头之间的共享 | 能用于下游任务的检查点 |
| 4. 推理 | 按组存储历史键值，各查询头独立打分 | 保持原输出宽度，减少 KV 缓存 |

### 技术 1 · 保留查询头，只改变它们读取的 K/V

设有 H 个查询头、G 个键值头。等分时每组有 H/G 个查询头。G = H 对应 MHA，G = 1 对应 MQA。作者用 GQA-G 表示 G 个组，**G 代表整层有多少组**。[E02](03-evidence.md#e02)

用图 2 的 8 个查询头、4 组贯穿下面的计算。若按连续顺序分组，查询头 0、1 读第 0 组，2、3 读第 1 组，依此类推。两个查询即便访问相同的键，也能因查询向量不同而关注不同位置。连续编号是这里采用的实现示意。

### 技术 2 · 离线把每组投影矩阵合成一份

对 K、V **分别**按组平均，Q 和输出投影保持原形状。例中的第 0、1 个 K 头在同一坐标上若为 2 和 6，新 K 头在此处为 4。投影前的均值只需在转换检查点时做一次。[E02](03-evidence.md#e02)

下面是据论文重建的伪代码。假设 PyTorch 线性层按 `[输出维, 输入维]` 存权重，每头宽度 d = 64，输入宽度 D = 512，未切分、未量化、无偏置。参数为示意。

```python
def pool_projection(W, H=8, G=4, d=64, D=512):
    assert H % G == 0 and W.shape == (H * d, D)
    blocks = W.reshape(G, H // G, d, D)       # [4, 2, 64, 512]
    pooled = blocks.float().mean(dim=1)       # [4, 64, 512]
    return pooled.reshape(G * d, D).to(W.dtype)

Wk_new = pool_projection(Wk)                  # [256, 512]
Wv_new = pool_projection(Wv)                  # [256, 512]
```

工程上必须核对权重布局。若 QKV 融合存放，先按真实布局拆开。若已经张量并行切分，先核对同组头是否跨 rank。转换后同时更新权重与模型配置。仅把配置中的 KV 头数从 8 改为 4，原投影仍输出 512 维，和新结构需要的 256 维对不上。

### 技术 3 · 用继续预训练恢复质量

同组原本可以学到不同的 K/V 投影。平均后失去部分自由度，原有查询和后续层需要重新适应。作者在 T5.1.1 解码器自注意力和交叉注意力做转换，编码器自注意力不变。随后按原预训练数据和配方继续训练，再做下游微调。主实验 α = 0.05，即追加原训练步数的 5%，文中估算仍需约 600 TPUv3 芯片天。[E03](03-evidence.md#e03)

如果省略这步，图 5 的 α = 0 给出了参考。GQA 的起点比 MQA 好，但两者继续训练后都有改善。作者没有拿同规模从零训练的 GQA-XXL 作对照，因此不能把这条路线视为与从头训练等效。[E07](03-evidence.md#e07) [E09](03-evidence.md#e09)

### 技术 4 · 缓存按组写入，注意力按查询头计算

沿用 8 个 Q 头、4 个 KV 头、每头 64 维的例子，忽略 batch 维。以下是常规稠密自注意力的逻辑执行示意，物理分页方式由后端决定。[E02](03-evidence.md#e02)

1. **Prefill** 处理 1,024 个 token 后，K 和 V 各保存 `[1024, 4, 64]`。若是 MHA，两者各保存 `[1024, 8, 64]`。
2. **Decode** 输入下一个位置，得到 Q 的形状 `[8, 64]`，K 和 V 各为 `[4, 64]`。向各自缓存追加一行。
3. 查询头 h 读取组 `g = h // 2` 的历史。头 0、1 分别算自己的 Q 与第 0 组所有可见 K 的相似度，分别归一化，再对同一组 V 做加权求和。每个头得到 64 维，拼回 512 维后进入输出投影。

**收益算在缓存上。** 若每元素 2 字节，单层每条序列的逻辑 K/V 容量为 `2 × L × G × d × 2` 字节。对 1,024 个位置，MHA 为 2 MiB，GQA 为 1 MiB。查询头数没变，仍要算 8 组注意力分数。若实现提前把 K/V 物化成 8 头，临时搬运可能吃掉部分收益。这些是结构推算，实际流量需用 profiler 核对。

## 逐图解读与结论

前两图解释方法，图 3 和表 1 检验整体收益，最后三图分别追问初始化、训练预算和组数的影响。图表均摘自 [Ainslie 等，EMNLP 2023](https://aclanthology.org/2023.emnlp-main.298/)，© 2023 Association for Computational Linguistics，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。从会议版 PDF 按图表区域截取并转为 PNG，中文说明另写。[ACL 授权说明](https://aclanthology.org/faq/copyright/)

### 图 1 · 如何把已经训练好的头合成一个？

![图 1，多个键投影矩阵逐元素取均值](figures/fig-1.png)

**读图**　左侧 K₁ 到 K_H 是各个头的投影矩阵，蓝色块沿头这一维取均值，右侧保留一张同宽同高的矩阵。图里画的是 K，V 也单独做一次。

**支撑**　它解释了已有 MHA 权重如何初始化 MQA。把均值操作限制在每个组内，就得到 GQA 转换的核心步骤。[E02](03-evidence.md#e02)

**边界**　图中没有任何质量分数。平均比随机初始化好不好，要看图 4。

### 图 2 · 共享之后，模型还保留什么能力？

![图 2，从左至右为多头、分组查询和多查询注意力](figures/fig-2.png)

**读图**　先数底部蓝色的查询头，三栏都是 8 个。再数中间红色的键头和顶部黄色的值头，两者分别从 8 变 4 再变 1。中栏每两个查询头用虚线连到同一个键头。

**支撑**　模型可在单组共享和完全独立之间调节 K/V 容量，同时保留每个查询头自己的检索方式。图中中栏是 GQA-4，主实验选的是 GQA-8。[E02](03-evidence.md#e02)

**边界**　缓存减少是结构上的结果。实际速度还取决于权重读取和算子能否在组内复用数据。

### 图 3 · GQA 是否同时接近 MHA 的分数和 MQA 的速度？

![图 3，平均任务表现与每样本时间的散点图](figures/fig-3.png)

**读图**　向左表示时间更短，向上表示分数更高。蓝色 GQA-XXL 靠近左上角。它和右上方 MHA-XXL 高度接近，横坐标却靠近橙色 MQA-XXL。左下的 MHA-Large 规模更小，单看它会混入模型规模因素。

**支撑**　同为 XXL 的三点说明，在本文设置中，GQA 允许比 MQA 略慢一点来换取更高平均分，且明显快于 MHA。[E05](03-evidence.md#e05)

**边界**　散点图没有给置信区间。横轴标 ms，下面表 1 却标 s，因此保留相对排序，用同表比值讨论幅度。

### 表 1 · 平均分很接近，每一项任务也都接近吗？

![表 1，同一表格中的计时、平均分和分任务结果](figures/table-1.png)

比较三条 XXL 行。GQA 的平均分为 47.1，距 MHA 低 0.1 分，比 MQA 高 0.5 分。与 MHA 相比，GQA 在 PubMed 高 0.2 分，在 TriviaQA 低 0.3 分。摘要、翻译与问答的指标不同，平均值遮住了方向相反的变化。[E04](03-evidence.md#e04)

表内耗时比为 `0.28 / 1.51 ≈ 18.5%` 和 `0.28 / 0.24 ≈ 116.7%`。这两个数由表内读数计算。作者按单芯片每样本报告，使用 8 个 TPU，各模型选可容纳的批量且每 TPU 不超过 32。应用到在线服务还缺固定并发下的对照。[E03](03-evidence.md#e03)

### 图 4 · 转换时为什么取均值？

![图 4，均值、保留首头、随机初始化三种方法](figures/fig-4.png)

**读图**　固定 T5-Large 转 MQA、α = 0.05。看条形右端，均值最高，保留第一个头其次，随机初始化最低。横轴从 54 附近起画，不能用条形长度的倍数比较效果。

**支撑**　对这组实验，保留所有头的信息做均值初始化优于只保留一个头。作者推测差别来自保留的预训练信息量。[E06](03-evidence.md#e06)

**边界**　没有直接测量信息保留量。这里是 Large 转 MQA，不能据此断言 XXL 转 GQA 必有同样收益。

### 图 5 · 为什么追加 5% 预训练步数？

![图 5，继续训练比例与 MQA、GQA 表现](figures/fig-5.png)

**读图**　横轴是追加步数占比，纵轴是子集表现。蓝色 GQA 在 0 处已经高于橙色 MQA。到 0.05 时两条线都向上，橙色追得更快。再到 0.1，增益都变小。粉色虚线是 MHA 参考。

**支撑**　图中对照支持继续训练有用，且首个 5% 的回报更大。预算有限时，0.05 是有依据的尝试点。[E07](03-evidence.md#e07)

**边界**　只测了三个预算点和三个任务，纵轴分数不能和表 1 全任务平均分直接相减。附录还报告 MQA 在部分任务上方差较大。[E06](03-evidence.md#e06) [E10](03-evidence.md#e10)

### 图 6 · 为什么选 8 组，不继续压到 1 组？

![图 6，组数与单样本耗时](figures/fig-6.png)

**读图**　固定输入 2048、输出 512。蓝线在 1、4、8 组附近很平，接近橙色 MQA 参考线。组数继续增加后代价逐渐明显，32 到 64 组上升最陡。横轴相邻刻度代表的组数增量不等。

**支撑**　从 1 组放宽到 8 组，所测额外耗时较小。结合图 3 中 8 组相对 MQA 的质量收益，可以解释作者为何选择 8 组。[E08](03-evidence.md#e08) [E05](03-evidence.md#e05)

**边界**　这里没有画 4、16、32 组各自的质量。8 组是经过验证的候选，仍缺少证明其对其他长度、并行度或硬件最优的证据。

## 推理优化与开源实现

**建议先测现有 GQA 模型的多 token 验证路径。** 如果手里是 Qwen3-8B，模型已经有 GQA。下一步要回答的是，目标模型在一次验证多个候选时，能否高效复用历史 K/V，收益能否抵消草稿和调度的成本。原文只测了编码器—解码器模型，以下是独立工程分析。[E09](03-evidence.md#e09)

### 推理优化

[Qwen3-8B 的公开配置](https://huggingface.co/Qwen/Qwen3-8B/blob/main/config.json) 给出 36 层、32 个查询头、8 个 KV 头、每头 128 维。按 BF16 缓存、单序列 8192 个位置算，忽略页内空洞、复制和元数据。

| 推算对象 | 每层每 token 的 K+V | 整个序列 36 层 |
| --- | ---: | ---: |
| 假设保持 32 个 KV 头的 MHA | 2 × 32 × 128 × 2 = 16 KiB | 4.5 GiB |
| 模型实际的 8 个 KV 头 | 2 × 8 × 128 × 2 = 4 KiB | 1.125 GiB |

容量下降 75% 是与假想同宽 MHA 的逻辑对比，无法用来宣称线上提速 4 倍。长上下文 decode 如果受历史 KV 读取限制，值得检查内存流量。短上下文、小批量若主要在读权重，或者长 prefill 已经受矩阵计算限制，压缩 KV 的延迟收益可能很小。[E01](03-evidence.md#e01) [E08](03-evidence.md#e08)

**张量并行会改变收益。** 按下方两套 Qwen3 的常规切分规则，TP = 8 时，8 个 KV 头恰好每卡一个。假设另训了一个 4 KV 头版本，仍用 TP = 8，头会跨卡复制，每卡仍有一个 KV 头。此时不能按全局头数减半来预算单卡缓存。先确认本地头数、布局和实际分配，再考虑改权重。

### 投机解码

GQA 改变每个位置需要存取的 KV，投机解码改变一次目标模型前向可以交付多少个 token。**这两个收益不能直接相乘。** 草稿和目标可以分别使用 GQA。即使两边头数一样，权重和隐藏状态也可能不同，不能据此共用缓存。

以贪心、线性草稿、无提前结束的一轮为例。草稿提出 A、B、C，目标模型接受 A、B，在第三处给出 D。此轮交付 A、B、D。验证时后面候选不能泄露给前面位置。C 对应状态不得成为下一轮有效前缀，纠正词 D 应按实现安排写入或在下一轮补算。缓存分配器可以重用拒绝位置，具体回收路径需另查。这个例子描述算法要求，论文没有测试投机解码。

| 可以动的环节 | 值得验证的假设 | 主要风险 |
| --- | --- | --- |
| 草稿模型 | 更少 KV 头可能降低长上下文生成候选的开销 | 草稿质量变化可能缩短被接受的前缀，需重测接受长度分布 |
| 目标模型验证 | 多个 query 读取重叠历史，算子可能在组内及不同 query 间复用 KV | 多 token 改变 mask、布局与算子选择，单 token 性能不能代替验证性能 |
| 提交与回退 | 缓存按实际有效前缀推进，可检查拒绝后是否存在多余搬运 | 错误的槽位、位置编码或可见长度会导致下一轮输出偏离基线 |

**算一笔盈亏账。** 假设普通解码 4 ms/token，草稿 3 ms、验证 6 ms、调度与缓存维护 1 ms，且没有重叠。每轮耗时 10 ms，平均每轮要交付超过 2.5 个 token 才有净收益。交付 3 个约为 3.33 ms/token，交付 2 个则为 5 ms/token。数值仅为示意。实际用总墙钟时间除以总交付量，避免把重叠的算子时间重复相加。

以下链接固定到本次查阅的源码快照（2026-12-19）。各仓库独立取样，未验证它们可以组合安装。所有“可用”判断限于对应代码路径。

### vLLM Ascend

**已有原生 GQA 的推理路径。** 直接使用匹配的 GQA 检查点。若要把任意 MHA 权重改成 GQA 并恢复质量，需要另做第 2 节的转换和训练。

1. **模型层。** vLLM 的 [Qwen3Attention 配置入口](https://github.com/vllm-project/vllm/blob/1d65a268ae975eaa583ec3c38eeb482ffff75247/vllm/model_executor/models/qwen3.py#L254-L260) 读取两类头数。[本地头数和投影宽度](https://github.com/vllm-project/vllm/blob/1d65a268ae975eaa583ec3c38eeb482ffff75247/vllm/model_executor/models/qwen3.py#L150-L173) 由 TP 决定，KV 头不足时复制。随后[分别切出 Q、K、V 并进入 attention](https://github.com/vllm-project/vllm/blob/1d65a268ae975eaa583ec3c38eeb482ffff75247/vllm/model_executor/models/qwen3.py#L213-L227)。
2. **缓存层。** vLLM Ascend 的 [get_kv_cache_shape](https://github.com/vllm-project/vllm-ascend/blob/9d4d4320038bade8e213d258904f5a1d3adeb1da/vllm_ascend/attention/attention_v1.py#L171-L181) 直接用本地 KV 头数定义缓存维度。[AscendAttentionBackendImpl](https://github.com/vllm-project/vllm-ascend/blob/9d4d4320038bade8e213d258904f5a1d3adeb1da/vllm_ascend/attention/attention_v1.py#L627-L639) 检查 Q 头数能否被 KV 头数整除。
3. **验证层。** 在 [forward_fused_infer_attention 的这条分支](https://github.com/vllm-project/vllm-ascend/blob/9d4d4320038bade8e213d258904f5a1d3adeb1da/vllm_ascend/attention/attention_v1.py#L1141-L1166)，算子接收两类头数和页表。只有单 query 的 DecodeOnly 才省略显式 mask，多 token 验证保留它。排查投机性能时，先记录 `max_query_len`、mask、实际 query 长度及命中的算子分支。
4. **可复用入口。** [官方 EAGLE-3 示例](https://github.com/vllm-project/vllm-ascend/blob/9d4d4320038bade8e213d258904f5a1d3adeb1da/docs/source/user_guide/feature_guide/speculative_decoding.md#L260-L286) 列出了 Qwen3-8B、匹配的草稿权重和 3 个候选。可将它作为投机对照起点。实际部署先核对目标版本、设备及草稿权重兼容性。

### SGLang

**能找到对应的 NPU 推理与验证分支。** 先确认后端及验证模式，再比较性能，尤其要区分候选长度和每层分支数。

- [Qwen3 模型层](https://github.com/sgl-project/sglang/blob/baffaeffdfe57a89eac307708a09294333dfc16d/python/sglang/srt/models/qwen3.py#L218-L231) 使用 attention TP 计算本地 KV 宽度，交给 [RadixAttention](https://github.com/sgl-project/sglang/blob/baffaeffdfe57a89eac307708a09294333dfc16d/python/sglang/srt/models/qwen3.py#L274-L281)。检查部署时应读取 attention TP 的实际值。
- [AscendAttnBackend.forward_extend](https://github.com/sgl-project/sglang/blob/baffaeffdfe57a89eac307708a09294333dfc16d/python/sglang/srt/hardware_backend/npu/attention/ascend_backend.py#L2725-L2740) 在所示路径将目标验证和 draft extend v2 转给 [forward_mtp](https://github.com/sgl-project/sglang/blob/baffaeffdfe57a89eac307708a09294333dfc16d/python/sglang/srt/hardware_backend/npu/attention/ascend_backend.py#L3669-L3703)。该函数也处理 n-gram 验证。继续看[布局、mask 与融合注意力调用](https://github.com/sgl-project/sglang/blob/baffaeffdfe57a89eac307708a09294333dfc16d/python/sglang/srt/hardware_backend/npu/attention/ascend_backend.py#L3848-L3904)，可以看到 Q 和 KV 头数分开传入，n-gram 在这条路径上切换布局与 mask。
- [后端矩阵的表头](https://github.com/sgl-project/sglang/blob/baffaeffdfe57a89eac307708a09294333dfc16d/docs/docs/advanced_features/attention_backend.mdx#L32-L40) 和 [Ascend 行](https://github.com/sgl-project/sglang/blob/baffaeffdfe57a89eac307708a09294333dfc16d/docs/docs/advanced_features/attention_backend.mdx#L145-L154) 将标准注意力的投机 top-k = 1 标为支持，top-k > 1 标为不支持。先试线性候选。**一条链提议 3 个 token 与每步分出 3 个候选是两种配置**，不能据前者推断树验证也能运行。

### 其他开源实现

[社区项目 grouped-query-attention-pytorch](https://github.com/fkodom/grouped-query-attention-pytorch/blob/5267b1a6f39742e19a0e08ae6ab5854762cc0382/grouped_query_attention_pytorch/t5.py#L288-L295) 有 `convert_t5_to_gqa`。它适合帮助理解模块替换，但要特别注意三处差异。

| 要核实的论文步骤 | 这个实现实际在做什么 | 复用建议 |
| --- | --- | --- |
| 转换投影权重 | [from_t5_attention](https://github.com/fkodom/grouped-query-attention-pytorch/blob/5267b1a6f39742e19a0e08ae6ab5854762cc0382/grouped_query_attention_pytorch/t5.py#L80-L92) 原样保留 Q/K/V/O 权重 | 不能直接拿来导出论文式的窄 K/V 投影 |
| 组内求平均 | [计算键](https://github.com/fkodom/grouped-query-attention-pytorch/blob/5267b1a6f39742e19a0e08ae6ab5854762cc0382/grouped_query_attention_pytorch/t5.py#L194-L200) 和 [计算值](https://github.com/fkodom/grouped-query-attention-pytorch/blob/5267b1a6f39742e19a0e08ae6ab5854762cc0382/grouped_query_attention_pytorch/t5.py#L252-L259) 时对前向中的状态做聚合 | 可以学习分组操作。需单测组映射和输出，不能预设与论文数值等价 |
| 缩小历史缓存 | [返回缓存的代码](https://github.com/fkodom/grouped-query-attention-pytorch/blob/5267b1a6f39742e19a0e08ae6ab5854762cc0382/grouped_query_attention_pytorch/t5.py#L261-L264) 返回聚合前的键值状态 | 不能凭函数名认定持久 KV 缓存已经按组压缩，应直接检查返回张量形状 |

### 优先实验

**先回答“固定 GQA 模型时，投机解码在哪些上下文长度下划算”。** 这比先转换整套权重更容易隔离问题。以下是实验设计，未执行。

1. **基线与变量。** 在同一套匹配版本的 vLLM Ascend 环境，固定 Qwen3-8B、BF16、TP、图模式和采样配置。比较关闭投机与匹配的 EAGLE-3，每轮最多 3 个候选。分别跑 1K、8K 输入，固定生成上限 256，先单请求再测固定并发。保持提示集合一致，预热并重复运行，按实际生成量归一化。
2. **正确性先行。** 贪心逐 token 比对，覆盖全部接受、首个拒绝、中途拒绝、跨 KV 块和 EOS。若出现分歧，检查第一个差异位置的 logits、mask、位置和有效缓存长度。未解释的偏差先处理，再谈提速。
3. **决定去留。** 比较每输出 token 耗时、吞吐和 P99，同步记录每轮交付量、接受长度分布、草稿与验证耗时、KV 读流量。若候选接受较多却没有净收益，先定位验证算子或调度开销。如果目标场景中耗时没有下降或尾延迟越过服务目标，暂不启用。
4. **再做归因。** 上面的对照只能测出已有 GQA 模型上投机的增量。要区分 GQA 与投机的交互，还需同族、训练预算匹配的 MHA/GQA 两个模型，分别开关投机，匹配草稿并控制接受长度。先检查模型质量，再比较两种结构各自开关投机后的差值。
