# academic-toolkit

学术分析工具集：围绕论文精读、翻译与洞察交付沉淀的可复用资产。持续扩充中。

## 目录结构

```
academic-toolkit/
├── skills/                 # Claude Code skill（也可作普通 SOP 参考）
│   └── literature-translate/
└── (规划中) reports/ notes/ templates/
```

## skills/literature-translate — 文献翻译

把论文（通常是 arXiv）译成**单文件自包含中文精读 HTML**：

- 固定侧边目录（两级 + scrollspy 高亮，窄屏折叠）
- 论文原图全部内嵌：SVG 标记内联（按图加 id 前缀做命名空间隔离）+ 位图 base64，不依赖外部 assets 目录，离线双击可开
- 术语对照表 + 全文意译 + 完整数据表逐格核对 + 折叠参考文献
- 末尾增补**【原理详解】章**（明确标注非原文），配自绘中文 SVG 图解（框线图 / 数据流图 / 双泳道时间线对照）

### 安装（Claude Code）

```bash
git clone https://github.com/Orla-see/academic-toolkit.git
mkdir -p ~/.claude/skills
ln -s "$(pwd)/academic-toolkit/skills/literature-translate" ~/.claude/skills/literature-translate
```

之后说「文献翻译」并给出 arXiv 链接即触发；交付默认落在 `~/ppt/论文译文/<主题>中文翻译_<日期>.html`。

### 流程要点（详见 [SKILL.md](skills/literature-translate/SKILL.md)）

1. webReader 抓 `arxiv.org/html/<id>` 取正文
2. **图片取证**：curl 原始 HTML 另行排查三种图形态（`<img>` 位图 / `<object>` 外链 SVG / `<figure>` 内联 SVG）
3. 意译翻译，数值/公式/结论严格保真
4. `template.html` 起步搭骨架
5. 图片内嵌（SVG id 前缀隔离 + base64）
6. 原理详解章 + 自绘图解
7. HTMLParser 校验（标签配平 / 无重复 id / 无悬空引用 / 无外部 src）

## License

MIT
