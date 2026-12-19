# academic-toolkit

用于论文精读、技术汇报、实验记录和研究任务管理的工具集。

| 工具 | 用途 | 入口 |
| --- | --- | --- |
| [文献翻译](skills/literature-translate/) | 把论文译成可离线阅读的中文 HTML，保留原图和公式 | Claude Code 中说「文献翻译」并附上论文链接 |
| [技术汇报](skills/huawei-tech-ppt/) | 论文分析、技术评审、源码和部署洞察，自动混排技术图与表格 | 在 Codex 中用 `$huawei-tech-ppt` 并附上材料 |
| [实验日志](https://github.com/Orla-see/lab-notes) | 按天归档 Codex 对话，搜索记录，查看关联图谱 | `tools/lab-notes/启动日志浏览器.bat` |
| [工作便签](https://github.com/Orla-see/work-notes) | 管理今日事项、持续任务和子任务进度 | `tools/work-notes/工作便签.bat` |

## 下载全部工具

两个 Windows 工具及技术汇报的原版核心以 Git 子模块固定版本。首次下载时运行以下命令。

```bash
git clone --recurse-submodules https://github.com/Orla-see/academic-toolkit.git
```

如果已有本仓库，在仓库根目录运行以下命令。

```bash
git pull --ff-only
git submodule update --init --recursive
```

## 技术汇报

仅安装 PPT 技能时，在本仓库根目录运行以下命令。需要 Git 和 Python 3.10+。仅下载 GitHub 源码 ZIP 不会包含子模块。

```bash
git submodule update --init tools/huawei-html-ppt
python tools/install_ppt.py
```

默认安装到 `~/.codex/skills/huawei-tech-ppt`。已有目录会保留，可用 `--dest` 指定新的安装目录。完整安装会把固定版本的原版核心和融合扩展装入同一目录，之后可离线生成 HTML。Claude Code 用户可指定 `--dest ~/.claude/skills/huawei-tech-ppt`。

例如「用 $huawei-tech-ppt 分析这篇论文，解释核心机制、推理路径和实验边界」。默认根据每页的证据选择版式和图型，无需先选风格。支持原版用途路由、项目与论文模板、模型分析、组件校验和反馈回退。混排页可同时放原版图表与新绘的层栈、窗口和缓存传输图。详见[融合工作流](skills/huawei-tech-ppt/references/workflow.md)和[合成示例](examples/ppt-mixed.json)。

### 实验日志与工作便签

- **实验日志**需要 Node.js 16 或更高版本。将 `tools/lab-notes/lab-log.skill.md` 复制为 `~/.codex/skills/lab-log/SKILL.md`，把其中的日志库路径替换为本机的 `tools/lab-notes` 绝对路径。在 Codex 中说「把这次实验存档」，再双击上表中的启动文件查看。原版服务默认使用端口 7788，个人使用时建议将 `app/server.js` 中的监听地址限定为 `127.0.0.1`。
- **工作便签**使用 Windows PowerShell 和 WPF，双击上表中的启动文件即可。
- **个人数据**保存在本地。换机前请单独备份日志目录 `tools/lab-notes/YYYY-MM-DD/` 和便签文件 `tools/work-notes/work-notes-data.json`。两者均已由各自的 Git 忽略规则排除。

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

本仓库原创内容采用 MIT 许可。实验日志与工作便签分别来自 [youngjayson261-hash/lab-notes](https://github.com/youngjayson261-hash/lab-notes) 和 [youngjayson261-hash/work-notes](https://github.com/youngjayson261-hash/work-notes)。技术汇报核心引用 [LookAround0301/huawei-html-ppt](https://github.com/LookAround0301/huawei-html-ppt)。三个子模块各自的授权以原项目说明为准，本仓库的 MIT 许可不覆盖子模块。
