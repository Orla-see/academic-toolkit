# 从技术提纲到页面

新建融合汇报用此接口。已有 panes / panels 的报告保留原接口。下面是一页尚未排版的提纲示例。规划时先写 question 和 claim，再列出各证据，最后标 kind。没有可靠结论时把 claim 写成已有证据能支持的范围。

```json
{"deck":{"title":"部署评审","density":"dense","slides":[
  {"question":"并发提高后，吞吐变化能归因到哪一段？",
   "claim":"应先拆分等待与有效计算，再决定优化顺序",
   "evidence":[
     {"kind":"trace","title":"同一窗口内的计算和传输","source":"本地时间线"},
     {"kind":"measurement","title":"同负载的分阶段占比","source":"配对运行记录"}
   ]}
]}}
```

- `python scripts/ppt.py outline request.json` 无需图片、栏或正文。输出每页分类、选版原因、证据分组和候选图。作者复查来源、因果和重复度。缺具体证据时不可把这个示例当成实测。
- `python scripts/ppt.py plan request.json` 结合原版路由和内容规划。输出的 story 与原版用途信息并存。
- 在 evidence 中补充 blocks，格式见 [渲染指南](render.md)。也可填简短 summary。默认把 claim 用作页面标题，可用 title 精简标题，判断及边界另放 conclusion 或 lead。若填 title，确保 claim 仍出现在页面正文或结论。source 仅写可见出处，避免私人路径。
- `python scripts/ppt.py render request.json build` 生成 HTML、plan.json、deck-model.json、SVG 与 draw.io。前两步可只用提纲，渲染必须补全内容。改动主张或证据后重跑规划。保留 request.json 来重新规划，deck-model.json 用于重放排版。
- [完整示例](../assets/planning-example.json) 用独立构造数据演示三类页面，不含论文实测值。运行 `python scripts/ppt.py render assets/planning-example.json ../example-out`。技术分类由模型基于语义赋给证据，脚本不从任意文章自动抽取结论。

## 根据主问题标记证据

| 证据 kind | 适合表达的内容 | 优先查看的图形 |
|---|---|---|
| architecture / mapping / matrix / routing / formula | 主干定位、地址映射、矩阵运算、稀疏路由、代数差异 | stack、blocks / memory、tile / windows、experts / route、公式 |
| baseline + change / contrast | 同范围的前后实现或版本差异 | 对齐同类型图或差异表 |
| trace / sweep / tradeoff / measurement | 时间重叠、阈值扫描、两个指标之间的取舍、单项度量 | lanes、sweep、tradeoff、实测记录 |
| decision / boundary / risk | 行动、适用范围、反例 | 短结论配主证据，允许不画图 |
| response / distribution / replicates / quantile | 参数响应、组内分布、多次测量、分位数 | [科研图表](science.md)的曲线、雨云、带点分组柱和经验累积分布 |
| association / uncertainty / composition / multivariate / field | 相关性、效应区间、构成、指标轨迹与场 | 联合密度、热图、区间图、堆叠图、轮廓图、曲面或极坐标 |

脚本优先识别同口径变更、决策主证据和专项数据，其余按类别数量判断，同票时优先第一项。混合页若有更明确的问题，可标 focus 为 mechanism、compare、benchmark 或 brief。它只确定语义类别。layout 供用户明确指定模板等情况使用。单组证据用 wide。对比页有四组证据时依次为上左、上右、下左、下右，其余通常左、右交替排列。补充证据可用 slot 从 1 起绑定对应位置。不要为填满模板增加无关内容。

四项证据全部属于上述科研类型，且首项为 response 时，自动选用 research。上方为宽幅响应图，下方按顺序排三项补充证据。若问题不需要四图，保留原有版式。切勿为了触发版式拆分数据或补造样本。

## 图形库取材与数据约束

[参数目录](../assets/figures.json) 保存可替换数据的示例、用途、论文图号和链接。取材于原图的表达方式，组件数据为演示输入。把 JSON 中的 diagram 复制进 blocks，替换输入、单位和 alt，检查来源和图例。需要准确呈现原始实验时优先复用原图。原图提取另见 [图源说明](render.md#原图截取和审计)。

| 组件 | 论文参考与提炼方法 | 输入约束 |
|---|---|---|
| tile | [FlashAttention 图 1](https://arxiv.org/pdf/2205.14135#page=2) 的分块访存思路，扩展示意因果掩码 | n 为 4–16 的方阵边长，block 整除 n，active 为从 0 起的块行、列。有效单元比例不代表计算节省 |
| blocks | [PagedAttention 图 6](https://arxiv.org/pdf/2309.06180#page=6) 的逻辑块与物理页映射 | mapping 按逻辑块顺序给物理页编号，used 按同序给已用槽数，暂限一对一映射 |
| lanes | [Megatron-LM 图 4](https://arxiv.org/pdf/2104.04473#page=3) 的多资源共轴时序 | rows 含资源与按时间排序的 [开始,结束,阶段] 列表，同一行不重叠。不同方案共用 duration 和 axis |
| experts | [DeepSeek-V2 图 2](https://arxiv.org/pdf/2405.04434#page=5) 的共享与稀疏路由关系，改用矩阵展示 | routes 每行含 topk 个不同的路由专家，顺序为优先级，编号从 0 起。共享专家不计入 |
| sweep | [DSpark 图 5](https://arxiv.org/pdf/2607.05147#page=15) 的接受量、拒绝量与概率，分层展示 | points 为 [阈值,接受量,拒绝量]，档位递增、等距陈列，概率由两量计算 |
| tradeoff | [DSpark 图 7](https://arxiv.org/pdf/2607.05147#page=18) 的服务目标切面 | series 每组为名称和按 x 递增的非负点对。at 画出对齐的 x 参考线，禁止把插值当实测 |

新增资源时把出处、原图支持的关系、重绘的数据要求和示例同时保存。实现增加到 scripts/paper_plots.py，关联 scripts/story.py，回归测试同时核对有效和异常输入。
