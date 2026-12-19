# 原版分析与自动混排

在已安装的技能目录下，原版根目录是 `core/`，入口文档是 `core/UPSTREAM.md`。从学术仓库直接使用时，原版在仓库的 `tools/huawei-html-ppt/skills/huawei-html-ppt/`，入口文档为其中的 SKILL.md。原版文档中的相对路径都从原版目录解析。安装器只改变入口文件名，避免注册两个技能。缺少核心时在仓库根目录执行 `git submodule update --init tools/huawei-html-ppt`。

## 形成底稿

1. 阅读原版入口，按本次任务读取其 references 下的相关文件。把用户意图放在 text，材料摘要放在 material_summary。用途明确时填 purpose 或 style。命令中的路径以当前工作目录为准，使用绝对路径可避免歧义。
2. 用 plan 查看路由、实际生效的规则、组件目录与 unit_refs。在底稿中保留版本和证据。模型变化需要对应实现，估算、模拟和平台实测分别标明。对不影响内容的风格选择直接按材料决定。
3. 从同一底稿组织证据和结论。已有原版稿件保留 panels、topics、目录、备注和原图。新混排稿先写[内容提纲](story.md)，分类后由脚本生成 panes。指定交付格式时保留相应的原生对象。

| 场景 | 按需读取原版 references 下的文件 |
|---|---|
| 项目、立项、进度、专题布局 | technical-project-style.md、project-report-reference.md |
| 模型与特性洞察 | insight-analysis-style.md、insight-conclusions.md、feature-backbone-overview.md |
| 论文封面、分章目录和实验 | paper-analysis-report.md，使用原版 scripts/paper_report.py 的 assemble |
| 源码、推理路径、配置 | source-acquisition.md、runtime-static-analysis.md、model-insight-workflow.md、model-analysis-foundation.md |
| 部署与模型核验 | ascend-deployment-analysis.md、model-validation.md |
| 组件、架构、图源 | component-reuse-and-review.md、model-diagram-renderer.md、chart-selection.md、drawio-diagram.md |
| PowerPoint 转换 | pptx-conversion.md，需要另外的 PowerPoint 制作工具 |
| 规则和接口 | runtime-contract.md、evolution.md |

## 一个命令入口

在融合技能根目录使用以下命令。把 request.json 和 out 替换为任务目录的路径。每次渲染使用新的独立输出目录。项目状态用 state_dir 指向技能目录外的位置。

```text
python -B -X utf8 scripts/ppt.py route request.json
python -B -X utf8 scripts/ppt.py plan request.json
python -B -X utf8 scripts/ppt.py render request.json out
python -B -X utf8 scripts/ppt.py validate out/deck-model.json
python -B -X utf8 scripts/ppt.py catalog
```

- **原版请求**使用原版 API v1。保留整个请求的校验和输出。原版图形要求组件回放时按原版规则生成且声明真实路径。使用原版的模型架构和特性叠加辅助工具时需要 Node.js。
- **融合请求**也使用 text、purpose、state_dir、deck 等字段。新内容页写 question、claim、evidence。已有 [panes](render.md) 和原来的顶层 title、slides 简写继续支持。plan 复用原版规则并给出 mixed_layouts。原版偏好和反馈作为内容规划依据。不可在同一页混填多种协议。
- **同页融合**在 pane.blocks 中可直接使用原版的 `{"type":"chart","data":...}` 或 `{"type":"diagram","data":...}`，也可混用 [M/S 图](figures.md)。原版组件按其图形契约验证，设置 diagram_contract 为 1 时检查原版图的语义路径。新图使用各自的层数、窗口或块集合校验。两类检查的范围不同。原版 chart 输出 SVG，组件图和新绘 M/S 图同时输出 SVG 和可编辑 draw.io。原始图片保持原格式，不生成伪造的图源。
- **融合输出**包含 report.html、deck-model.json、plan.json、validation.json、diagram-audit.json 和所需图源。检查时用浏览器对照实物，特别是路径、放大图、表头、单位及分页。调试时的 render.py 快速预览只写 HTML。
- **反馈闭环**沿用原版 feedback、evaluate、review、promote、rollback 命令及版本检查。自动回放的 cases 使用原版请求。融合页使用独立样张复核，未查看渲染图不能记录视觉通过。保持用户反馈、实验状态和业务材料仅在本地。
