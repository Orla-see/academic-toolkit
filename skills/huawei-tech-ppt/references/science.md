# 科研论文风格

按用户给出的四张参考图提炼视觉语法。参考图只提供表现形式。统计曲线、样本与矩阵应来自当前任务，禁止将示例读数作为业务证据。

## 使用

- 科研模块使用 NumPy、Matplotlib 3.8+ 和中文字体，推荐宋体、思源宋体或微软雅黑。旧版 SVG 技术图不依赖这两个包。缺绘图库时仍可打开已导出的 HTML、SVG 或 PDF。
- 在技能目录运行 `python -B -X utf8 scripts/ppt.py gallery figures.html` 浏览技术图和统计图、放大、复制参数。运行 `python -B -X utf8 scripts/ppt.py atlas atlas.html` 输出三张竖版图谱。图谱的样例和排列由 [science.json](../assets/science.json) 的 items 和 sheets 决定。查单图时只读取对应 items 键。
- 在 evidence 的 blocks 中放入 `{"science":{"kind":"ecdf","alt":"两条路径时延","unit":"时延（ms）","groups":[{"name":"基线","values":[3,4,5]},{"name":"融合","values":[2,3,4]}]}}`。可用 height 指定高度。执行 plan、render 和 validate。输出的 diagrams 目录包含 SVG 与可改数重绘的 JSON。保留原始数值、单位、实验设置及来源。复杂统计图不转成 draw.io 方框。
- 同一比较中，slot=1 对应蓝灰圆点，slot=2 对应主红方块，slot=3 对应天蓝三角，slot=4 对应青绿菱形。先确认基线与分析重点，再给组设置色号，省略时按首次出现顺序分配。单一重点曲线可直接指定 slot=2。若无重点，可只用 1、3、4。红色表示关注对象，不暗示性能更好或发生故障。不同实验使用不同 family，图例只显示本图出现的组。stacked 默认独立于其他组。
- 折线和点形用清晰描边，误差带、大面积柱体和密度填充用浅色。连续值使用由浅到深的蓝色阶，正负量使用以白色为零点的对称蓝白红色阶。相对峰值密度可用 warm_peak 改为浅红到深红的单向渐变，须保留独立色标。
- 16∶9 汇报沿用技术红标题。不同问题可以用单张主图、左右对照、上主下辅等形式。上方参数响应为主要证据且另有三个互补统计问题时，选 research。四个分图标题用短语，完整结论和条件放页首，图例、单位、样本口径紧邻数据。不同横轴不可把数据连成同一条线。

## 按数据结构选图

| kind | 输入 | 读图与限制 |
|---|---|---|
| response | 递增 x、xlabel、ylabel，groups 中每组含 name 和 values。log、base、caps、wide 可选 | 同长 sd 非负，或 bounds 为上下界两行并标 interval。无误差数据只画点线。对数坐标须为正 |
| grouped | labels、unit，groups 各含 samples，按条件给原始值数组 | 每格至少两个值。黑线为样本标准差，保留散点 |
| raincloud / violin / boxplot | groups 各含 values，横轴或纵轴的 unit | 原始点仅在分类方向作固定随机抖动。箱体为四分位距，中线为中位数，须延至 1.5 倍四分位距内的最远观测 |
| ridge / density / ecdf | 与雨云图相同 | 前二者用一维高斯核，带宽为样本标准差乘 n 的 −1/5 次方。山脊图每组峰高归一。核密度须至少三个有变化的点，样本过少或只关心尾部可用原始点、经验累积分布 |
| interval | rows 每行给标签、点估计、下界、上界、色号。unit、interval 与可选 ref | 输入来源明确的区间。差值以 0 为参照，比值通常取 1。不能把标准差标为置信区间 |
| stacked | labels、unit、groups 各含 values | 各项非负，逐条归一至 100%。不能据此判断总量 |
| profiles | labels、unit、groups 各含 samples，行为样本，列为指标 | 先按同一业务口径归一到 0–1，细线是样本，粗线是均值 |
| joint | xy 每行一对实际观测，xlabel、ylabel | 至少八对，变化不足则改为散点。乘积高斯核按各轴标准差乘 n 的 −1/6 次方取带宽。等高线表示峰值归一的相对密度 |
| heatmap | values 二维数组、cols、可选 rows、unit 和 mode | correlation 输入观测 × 变量，按列算 Pearson。signed 正负对称，sequential 连续。cluster 对行、列各作欧氏距离平均连接聚类。numbers 可显示小矩阵读数 |
| surface / polar | 递增的 x、y 或 degrees、radii，网格 z 以 y 或半径为行，unit 标明 z 的含义 | surface 另填 xlabel、ylabel。极坐标角度为 [0,360) 并自动闭合，原点必须同值。仅用于有明确空间、角度或周期意义的观测 |

用于华为风格技术汇报的配色为主红 #C00000、浅红 #F6D7D9、蓝灰 #405F7C、天蓝 #5195C5、青绿 #168477、墨灰 #202934、线灰 #D6DFE6、雾白 #F3F5F7。保留原始论文图的颜色与图例，仅对用数据重新绘制的图应用此配色。
