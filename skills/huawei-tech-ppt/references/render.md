# 单文件 HTML 制作

脚本路径相对本技能根目录。工作用 JSON 和图片放在用户的任务目录中。Python 3.10 以上。完整流程见 [融合工作流](workflow.md)。只需快速预览融合页时也可直接使用 render.py。

```text
python -X utf8 scripts/render.py deck.json report.html
node scripts/check.cjs report.html previews
```

第二条为可选的本地浏览器检查，需要 Node.js、可解析的 playwright 包和 Chrome。使用 Edge 时设环境变量 PPT_BROWSER=msedge。检查器会离线打开本技能生成的文件，在两个视窗检查越界，输出逐页 PNG，核对打印页数和翻页。请给每次检查单独的输出目录。没有 Playwright 时直接在可用浏览器打开 HTML，查看每页及打印预览。检查器无法判断图中文字是否可读、数据是否正确。

## 文件结构

新报告按[内容提纲](story.md)生成。下例及其按栏数判断的规则用于已有 panes 底稿和低层排版。使用 evidence 时先按证据分类，不会依据图表块数倒推类别。

可直接运行下例。仅演示任务分工，不含真实测量值。

```json
{
  "title": "推理服务性能分析",
  "slides": [{
    "layout": "auto",
    "title": "首个输出与后续生成的耗时要分别统计",
    "conclusion": "先按输入和输出长度对请求分组，再分别看首个 token 的等待时间和后续 token 的生成间隔。",
    "split": 55,
    "panes": [
      {"title":"观测指标","blocks":[
        {"table":[["指标","计时区间"],["首个 token 时延","请求发出至收到首个 token"],["后续生成间隔","相邻两次收到输出 token 之间"]],"widths":[39,61]},
        {"note":"客户端计时包括网络传输。"}
      ]},
      {"title":"如何比较版本","blocks":[
        {"sub":"固定测试条件"},
        "保持硬件、并发和请求集合一致，单独记录前缀缓存命中情况。",
        {"sub":"比较相同分组"},
        "按相同分位数对比两个版本，给出各组的样本量。"
      ]}
    ],
    "source":"测试方案示例"
  }]
}
```

顶层可选 logo 字段为本地图像路径。做样张选择器时，顶层 labels 填与 slides 等长的字符串数组，如 ["A 机制拆解","D 简洁洞察"]。正式演示省略 labels。演示支持方向键、空格、Home、End、全屏、点击原图放大、Esc 退出放大、打印。文件末尾 #2 直接跳到第二页。

## 组织页面

画布 1600 × 900，16∶9。每页用 title，选填 source。默认省略 layout 或设为 auto。标题控制在一行，结论栏控制在两行。正文在 panes 中按顺序放区块，每个区块有可选 title 和必填 blocks 数组。文字多且间距不均时可在区块设置 "spread":true，让内容上下分布。split 为左栏百分比，范围 25 到 75。

页首与正文分别选择。任意正文页可用 "conclusion":"判断与条件" 启用红色分析结论栏。普通副标题用 lead，二者择一，没有就都省略。旧文件显式 layout 为 brief 或 wide 且只有 lead 时沿用旧版结论栏，要改成普通副标题就设 "conclusion":false。封面只用 lead。加栏后重新检查正文高度，优先删除重复判断、让图片自动分配高度或拆表。

自动选版按每页的材料组织。四块用 compare，一块用 wide。两块中有数字表且属于成本性能对比或多表评测时用 benchmark，有公式、多图或长说明时用 mechanism，其余用 brief。两块可用 purpose 指明 benchmark、mechanism 或 brief。指定 layout 优先级最高。封面显式用 cover。在同一页混用 blocks，例如 compare 下排左侧用 steps，右侧放 math 与 table。正文不要显示字母编号或样式名称。

| layout | panes 数和阅读顺序 | 调整建议 |
|---|---|---|
| mechanism | 2，左、右 | 左图可给主图 height 为 400 左右，第二张自动填余量。右侧用 sub 分段，末尾放 finding。 |
| compare | 4，左上、右上、左下、右下 | top 为上排占比，默认 57。上排必须给两个区块写标题以显示红底题签。右上单张表自动撑高。下排用 steps 与图。 |
| benchmark | 2，左、右 | 开放双栏，用红色小标题与灰线分组，勿加黑框。小节用 sub，分组数值用 numeric，表后用 point。用不同列底色区分实测、估计与目标，并在表头写明。 |
| brief | 2，左、右 | 推荐 split 取 55 至 60。左图右文，右侧小表建议 3 至 5 行。 |
| wide | 1 | 只给一幅宽图或一张宽表。 |
| cover | 0 | 正式多页汇报需要封面时用 title 与 lead，省略 panes。 |

## blocks 按需组合

自绘技术图用 {"diagram":{...}}，内部字段见 [图源接口和示例](figures.md#图源接口和示例)。与 image 一样，外层可加 height，缺省自动分配空间。左右对照的设备图、块图使用 split 50、相同画布与等高图区，图下说明写成相同的行数。查看放大图，检查 SVG 内部的箭头和标签，HTML 越界检测不能代替这一步。

- 字符串生成段落。**重点** 加粗，[[差异]] 红字，~~判断~~ 蓝字。支持换行符，内容按文本转义，不插入 HTML。
- {"image":"img/topology.png","alt":"双塔结构"} 保持比例。图片相对 JSON 文件，置于同目录或其子目录，支持 PNG、JPEG、WebP、SVG。仅使用来源明确、无外链的静态图。可选 height 指定像素高度，省略时图平分余量。
- {"table":[["配置","时延（ms）"],["基线","10"],["新方案","[[8]]"]],"widths":[60,40],"numeric":true,"colors":["","green"]} 是示例数据。首行表头，行列对齐，列宽合计 100。numeric 将第一列以外数字右对齐。colors 按列使用空字符串、blue、green、peach、rose、gray。
- {"steps":["**第一项。** 说明","**第二项。** 说明"]} 自动编号。
- 其他单字段对象为 sub 小节、math 单行公式、caption 居中图注、note 灰色口径说明、finding 红色结论、point 居中加粗。math 使用 Unicode 字符，不解析 LaTeX。

## 原图截取和审计

先读原文图注和实验设置，在 72 dpi 的整页预览上选矩形。使用 Poppler 的 pdftoppm 渲染原始区域，原件保持不变。以下坐标仅示范命令，按实际页面调整。

```sh
pdftoppm -f 5 -l 5 -singlefile -r 72 -png paper.pdf page5
python scripts/paper_figure.py paper.pdf 5 img/fig1.png --box 70 84 520 345 --dpi 288
```

页号从 1 起，矩形依次为左、上、右、下，单位为显示页左上角起算的 PDF 点。可用 `--renderer` 指定 pdftoppm 路径。预览每张成果，确保图例、轴名、色阶和单位完整，去除邻段正文。无 Poppler 时用可用的 PDF 渲染器等比导出同一区域。无法读取原文时说明来源缺口。

图片块示例 `{"image":"img/fig1.png","alt":"请求随并发变化的验证预算","origin":"paper","citation":"作者，论文标题，图号，页码，版本"}`。origin 可用 paper、report、user、data（数据绘制）、redraw（有据重绘）。在 citation 记录出处或数据范围，另在页脚 source 写明可见引用。简化重绘写出省略项。手写 SVG 也需登记。对于同组证据给页面填相同的 `evidence_group`，例如同一平台、批量、版本的同一次采集。

详版设置 `deck.density="dense"`，简版仍可用 brief 或 wide。plan 的 editorial_review 和 render 的 diagram-audit.json 会把插入图列在 images，把生成图留在 diagrams。validate 返回合页、来源、密度及结论栏提醒。审计不判断引文真实性、图意和读图效果。涉及多版本时，确认原图仅支持其对应的结论。

## 首页与重复图形

技术详版可给图片标注 `role` 为 example（辅助示例）或 evidence（主证据），用 `visual_kind="flow"` 标识流程图，尤其是无法解析的位图。仅在教学场景用 `deck.audience="intro"`。版式由内容选取时省略 layout。高度未指定的图会平分栏内剩余空间，辅助示例优先缩成一句，保留小图时显式限定高度。

详版审查会在首个正文页检查未限高或超过 180 像素的辅助示例，识别范围包括明确声明的图片与部分含示例字样的图注。possible_flow_figures 根据显式标注或常见矩形加箭头特征提示疑似重复图形，不能识别所有位图、路径和自定义图。检查页面实际尺寸、原图适配性、图与正文是否重复，再决定保留或改图。验证结果的 ok 只反映结构能否通过校验。

## 复核

先查标题、对比口径和数值，再看图表。若图过小，优先拆出次图或改用 wide。长表先改列宽、删重复单位或按语义拆页。检测到越界时按返回的页码与标签定位，禁止用裁切掩盖溢出。保持图片四边、图例和来源完整，避免标题尾字孤行。
