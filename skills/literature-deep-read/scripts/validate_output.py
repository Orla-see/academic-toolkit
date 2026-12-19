"""Validate the three Markdown deliverables. No network or third-party modules."""
import argparse
import os
import re
from pathlib import Path
from urllib.parse import unquote

ASSETS = Path(__file__).resolve().parents[1] / "assets"
CARD, NOTES, INDEX = "01-card.md", "02-notes.md", "03-evidence.md"
SCOPES = {"全文含图表", "全文仅文本", "部分原文", "仅译文"}
SOURCES = {"原文", "附录", "补充材料", "节选", "译文"}
EID = r"E(?:0[1-9]|[1-9]\d+)"
PAGE = re.compile(r"\bPDF\s*pp?\.?\s*(\d+)(?:\s*[-–—~至]\s*(\d+))?", re.I)
LOCATOR = re.compile(
    r"§\s*\d+|(?:图|表|公式|定理|引理|命题|算法|附录)\s*[A-Za-z0-9一二三四五六七八九十]+"
    r"|第\s*\d+\s*[页段句节章行]|#[\w.-]+"
    r"|\b(?:Fig(?:ure)?|Table|Eq|Theorem|Section|Appendix)\.?\s*[A-Z0-9]+", re.I
)
LINK = re.compile(r"\[([Ee]\d+)\](?:\(([^)\n]*)\))?")
BLANK = re.compile(r"(?i:TODO|TBD|N/A|none|null|待填|待补|未知|无|略|[-—.…?？]+)")


def visible(text):
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    return re.sub(r"^(\x60{3,}|~{3,})[^\n]*\n.*?^\1[ \t]*$", "", text, flags=re.M | re.S)


def fields(body, keys, label, errors):
    result = {}
    for key in keys:
        values = re.findall(rf"^- {key}[：:][ \t]*(.*)$", body, re.M)
        value = values[0].strip() if values else ""
        if len(values) != 1 or not value or BLANK.fullmatch(value):
            errors.append(f"{label} 缺少、重复或未填写「{key}」")
        result[key] = value
    return result


def read_docs(folder, errors):
    docs = {}
    for name in (CARD, NOTES, INDEX):
        try:
            text = (folder / name).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as exc:
            errors.append(f"{name} 无法读取：{exc}")
            continue
        if re.search(r"⟦|⟧|\b(?:TODO|TBD)\b", text):
            errors.append(f"{name} 有模板占位符")
        body = docs[name] = visible(text)
        if not re.search(r"^# [^\s]", body, re.M):
            errors.append(f"{name} 缺少标题")
        expected = (ASSETS / name).read_text(encoding="utf-8")
        sections = re.split(r"^## ([^\n]+)$", body, flags=re.M)
        for heading in re.findall(r"^## (.+)$", expected, re.M):
            parts = [v for k, v in zip(sections[1::2], sections[2::2]) if k.strip() == heading]
            if len(parts) != 1 or not parts[0].strip() or BLANK.fullmatch(parts[0].strip()):
                errors.append(f"{name} 章节「{heading}」缺失、重复或为空")
    return docs


def check_locator(location, source, pages, label, errors):
    for title, page in re.findall(r"\[([^\]]+)\]\([^\s)]+#page=(\d+)[^)]*\)", location):
        printed = PAGE.search(title)
        if printed and int(printed[1]) != int(page):
            errors.append(f"{label} 显示页码与链接 #page={page} 不一致")
    # Keep link labels. A URL fragment on its own is not a human-readable locator.
    plain = re.sub(r"\]\([^)]+\)", "]", location)
    plain = re.sub(r"https?://\S+", "", plain)
    found = list(PAGE.finditer(plain))
    if not found and not LOCATOR.search(plain):
        errors.append(f"{label} 定位需要页码、段落、章节、锚点或图表等编号")
    if source == "译文" and (found or "译文" not in plain):
        errors.append(f"{label} 译文请用「译文 #锚点」或译文段落定位，不标原文页码")
    for match in found:
        first = int(match[1])
        last = int(match[2] or first)
        if first < 1 or last < first or (pages and source in {"原文", "附录"} and last > pages):
            errors.append(f"{label} PDF 页码越界或倒序：{match[0]}")


def evidence(body, pages, errors):
    blocks = re.split(r"^### ([^\n]+)$", body, flags=re.M)
    meta = fields(blocks[0], ["底本", "范围", "覆盖说明"], INDEX, errors)
    scope = meta["范围"]
    if scope not in SCOPES:
        errors.append(f"{INDEX} 范围无效，可选 {'、'.join(sorted(SCOPES))}")
    ids = set()
    sources = set()
    for raw_id, block in zip(blocks[1::2], blocks[2::2]):
        eid = raw_id.strip()
        if not re.fullmatch(EID, eid):
            errors.append(f"{INDEX} 三级标题请用 E01 等编号：{eid}")
            continue
        if eid in ids:
            errors.append(f"{INDEX} 重复编号 {eid}")
        ids.add(eid)
        item = fields(block, ["来源", "定位", "证据", "边界"], eid, errors)
        source = item["来源"]
        sources.add(source)
        if source not in SOURCES or (scope == "仅译文" and source != "译文"):
            errors.append(f"{eid} 来源「{source}」无效或与范围「{scope}」冲突")
        check_locator(item["定位"], source, pages, eid, errors)
    if not ids:
        errors.append(f"{INDEX} 没有证据条目")
    if scope != "仅译文" and not sources.intersection({"原文", "节选", "附录", "补充材料"}):
        errors.append(f"{INDEX} 缺少原始材料证据，请复核范围")
    if scope.startswith("全文") and "原文" not in sources:
        errors.append(f"{INDEX} 全文范围至少需要一条原文证据")
    return ids, scope


def check_translation(folder, docs, translation, errors):
    # Only open the file explicitly supplied by the caller, never a link from the notes.
    from read_translation import read_translation
    try:
        sections = read_translation(translation).result()["sections"]
    except (OSError, ValueError) as exc:
        errors.append(f"无法检查译文：{exc}")
        return
    ids = [s["id"] for s in sections if s["id"]]
    links = 0
    for name, text in docs.items():
        pattern = r"\[([^\]\n]*)\]\(([^()\n#]+\.html?)#([^)\n]+)\)"
        for label, path, anchor in re.findall(pattern, text, re.I):
            if "://" in path or ("译文" not in label and Path(unquote(path)).name != translation.name):
                continue
            links += 1
            local = Path(os.path.abspath(folder / unquote(path)))
            if local != Path(os.path.abspath(translation)) or ids.count(unquote(anchor)) != 1:
                errors.append(f"{name} 译文路径不匹配或正文锚点无效：{path}#{anchor}")
    if not links:
        errors.append("指定了 --translation，但未找到指向译文章节的本地 HTML 链接")


def section(text, title, level=2):
    marker = "#" * level
    after = re.split(rf"^{marker} {re.escape(title)}[ \t]*$", text, maxsplit=1, flags=re.M)
    if len(after) < 2:
        return ""
    return re.split(rf"^#{{1,{level}}} ", after[1], maxsplit=1, flags=re.M)[0].strip()


def check_figures(folder, docs, total, errors):
    note = section(docs[NOTES], "逐图解读与结论")
    manifest = fields(docs[INDEX], ["图号清单"], INDEX, errors)["图号清单"]
    no_list = re.fullmatch(r"(无图|未获取)[（(].+?[）)]", manifest)
    expected = [] if no_list else re.split(r"[,，、\s]+", manifest.strip())
    if not no_list and (len(set(expected)) != len(expected) or any(
            not re.fullmatch(r"[\w.-]+", item) for item in expected)):
        errors.append("图号清单请逐个列出不重复的编号，或写无图（原因）/ 未获取（原因）")
    if total is not None:
        missing = {str(i) for i in range(1, total + 1)} - set(expected)
        if missing:
            errors.append("正文图号清单缺少 " + ", ".join(sorted(missing, key=int)))
    seen = set()
    chunks = re.split(r"^### ([^\n]+)$", note, flags=re.M)
    for title, block in zip(chunks[1::2], chunks[2::2]):
        match = re.match(r"图\s*([\w.-]+)(?:\s|·|$)", title)
        if not match:
            continue
        number = match[1]
        if number in seen or number not in expected:
            errors.append(f"图 {number} 重复或不在图号清单中")
        seen.add(number)
        for label in ("读图", "支撑", "边界"):
            if not re.search(rf"^\*\*{label}\*\*[ \t　]*[^\s*]", block, re.M):
                errors.append(f"图 {number} 缺少「{label}」说明")
        if not LINK.search(block) and "未获取" not in block:
            errors.append(f"图 {number} 缺少证据链接")
    for number in expected:
        if number not in seen:
            errors.append(f"{NOTES} 缺少图 {number} 的独立解读")
    for path in re.findall(r"!\[[^\]\n]*\]\((figures/[^)\n]+)\)", note):
        rel = Path(unquote(path))
        if ".." in rel.parts or not (folder / rel).is_file():
            errors.append(f"原图路径无效：{path}")


def check_transfer(notes, errors):
    body = section(notes, "推理优化与开源实现")
    if re.match(r"不适用[（(].+?[）)]", body):
        return
    for title in ("推理优化", "投机解码", "vLLM Ascend", "SGLang", "其他开源实现", "优先实验"):
        part = section(body, title, level=3)
        if not part or BLANK.fullmatch(part):
            errors.append(f"{NOTES} 缺少「{title}」分析")
        elif title in {"vLLM Ascend", "SGLang", "其他开源实现"}:
            if not re.search(r"https?://|未核查|未查到|不适用|本地源码", part):
                errors.append(f"{title} 请给出实现链接，或注明未核查、未查到或不适用的原因")


def validate(folder, pages=None, translation=None, figures=None):
    errors = []
    docs = read_docs(folder, errors)
    if len(docs) < 3:
        return errors, 0
    ids, scope = evidence(docs[INDEX], pages, errors)
    check_figures(folder, docs, figures, errors)
    check_transfer(docs[NOTES], errors)
    if translation is not None:
        check_translation(folder, docs, translation, errors)
    used = set()
    for name in (CARD, NOTES):
        body = docs[name]
        if scope == "仅译文" and "仅译文" not in body:
            errors.append(f"{name} 需明确标注「仅译文」")
        matches = list(LINK.finditer(body))
        if not matches:
            errors.append(f"{name} 缺少证据链接")
        for match in matches:
            eid, target = match.groups()
            line = body.count("\n", 0, match.start()) + 1
            if target != f"{INDEX}#{eid.lower()}" or eid not in ids:
                errors.append(f"{name}:{line} {eid} 编号不存在或链接目标不匹配")
            used.add(eid)
    for eid in sorted(ids - used):
        errors.append(f"{INDEX} {eid} 未在卡片或笔记中引用")
    return errors, len(ids)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path, help="精读目录")
    cli.add_argument("--pages", type=int, help="主 PDF 总页数，检查 PDF p.N 及 PDF pp.N–M")
    cli.add_argument("--translation", type=Path, help="核对单份配套译文的本地 HTML 路径与正文锚点")
    cli.add_argument("--figures", type=int, help="连续编号的正文图数，另列附录等非连续图号")
    args = cli.parse_args()
    if args.figures is not None and args.figures < 0:
        cli.error("--figures 不能为负数")
    if args.pages is not None and args.pages < 1:
        cli.error("--pages 必须为正整数")
    errors, count = validate(args.folder, args.pages, args.translation, args.figures)
    if errors:
        for error in errors:
            print(f"[错误] {error}")
        return 1
    print(f"通过结构与引用检查，共 {count} 条证据。原文内容、版面及判断仍需人工核对。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
