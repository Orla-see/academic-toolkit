"""Validate the reading card, notes and illustrations. No network or third-party modules."""
import argparse
import os
import re
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree as ET

ASSETS = Path(__file__).resolve().parents[1] / "assets"
CARD, NOTES = "01-card.md", "02-notes.md"
PAGE = re.compile(r"\bPDF\s*pp?\.?\s*(\d+)(?:\s*[-–—~至]\s*(\d+))?", re.I)
IMAGE = re.compile(r"!\[([^\]\n]*)\]\(([^)\n]+)\)")
BLANK = re.compile(r"(?i:TODO|TBD|N/A|none|null|待填|待补|未知|无|略|[-—.…?？]+)")


def visible(text):
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    return re.sub(r"^(\x60{3,}|~{3,})[^\n]*\n.*?^\1[ \t]*$", "", text, flags=re.M | re.S)


def read_docs(folder, errors):
    docs = {}
    for name in (CARD, NOTES):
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


def check_references(name, body, pages, errors):
    other = NOTES if name == CARD else CARD
    if not re.search(rf"\]\({re.escape(other)}(?:#[^)]*)?\)", body):
        errors.append(f"{name} 缺少到 {other} 的链接")
    for label, target in re.findall(r"\[([^\]\n]+)\]\(([^)\n]+)\)", body):
        local = unquote(target.split("#")[0])
        if local.endswith(".md") and "://" not in local and local not in (CARD, NOTES):
            errors.append(f"{name} 未知笔记链接：{target}")
        page = re.search(r"\.pdf#page=(\d+)", target, re.I)
        if page:
            number = int(page[1])
            printed = PAGE.search(label)
            if printed and int(printed[1]) != number:
                errors.append(f"{name} 显示页码与链接不一致：{label}")
            if number < 1 or (pages and number > pages):
                errors.append(f"{name} PDF 链接页码越界：{target}")
    for match in PAGE.finditer(body):
        first = int(match[1])
        last = int(match[2] or first)
        if first < 1 or last < first or (pages and last > pages):
            errors.append(f"{name} PDF 页码越界或倒序：{match[0]}")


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


def check_artwork(folder, notes, errors):
    guides = set()
    for title in ("背景、问题与方法", "关键技术与具体实现"):
        examples = {unquote(path) for alt, path in IMAGE.findall(section(notes, title))
                    if "示意" in alt and path.startswith("figures/")}
        if not examples - guides:
            errors.append(f"「{title}」需要独立的中文示意图，图片说明中标明「示意」")
        guides.update(examples)
    for alt, path in IMAGE.findall(notes):
        rel = Path(unquote(path))
        if not alt.strip():
            errors.append(f"图片缺少说明：{path}")
        if not rel.parts or rel.parts[0] != "figures" or ".." in rel.parts:
            errors.append(f"请使用 figures/ 内的相对路径：{path}")
            continue
        try:
            file = (folder / rel).resolve(strict=True)
            if not file.is_relative_to(folder.resolve()) or not file.is_file() or not file.stat().st_size:
                raise ValueError("配图为空或不在交付目录内")
            if file.suffix.lower() == ".svg":
                root = ET.parse(file).getroot()
                if root.tag.split("}")[-1] != "svg":
                    raise ValueError("不是 SVG 根元素")
        except (OSError, ValueError, ET.ParseError) as exc:
            errors.append(f"配图无效：{path}（{exc}）")
    return len(guides)


def check_figures(notes, total, errors):
    note = section(notes, "逐图解读与结论")
    seen = set()
    chunks = re.split(r"^### ([^\n]+)$", note, flags=re.M)
    for title, block in zip(chunks[1::2], chunks[2::2]):
        match = re.match(r"图\s*([\w.-]+)(?:\s|·|$)", title)
        if not match:
            continue
        number = match[1]
        if number in seen:
            errors.append(f"原图 {number} 重复")
        seen.add(number)
        for label in ("读图", "支撑", "边界"):
            if not re.search(rf"^\*\*{label}\*\*[ \t　]*[^\s*]", block, re.M):
                errors.append(f"图 {number} 缺少「{label}」说明")
    if total is not None:
        for i in range(1, total + 1):
            if str(i) not in seen:
                errors.append(f"{NOTES} 缺少图 {i} 的独立解读")
    if not seen and not re.search(r"无图|未获取|未提供|没有图|未见|无法查看|仅有表格", note):
        errors.append("逐图解读缺少原图小节，论文无图或未获取时请说明")
    return len(seen)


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
    if len(docs) < 2:
        return errors, 0, 0
    notes = docs[NOTES]
    if ("仅译文" in notes) != ("仅译文" in docs[CARD]):
        errors.append("卡片与笔记的「仅译文」标记应一致")
    for name, body in docs.items():
        check_references(name, body, pages, errors)
    guides = check_artwork(folder, notes, errors)
    originals = check_figures(notes, figures, errors)
    check_transfer(notes, errors)
    if translation is not None:
        check_translation(folder, docs, translation, errors)
    return errors, guides, originals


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
    errors, guides, originals = validate(args.folder, args.pages, args.translation, args.figures)
    if errors:
        for error in errors:
            print(f"[错误] {error}")
        return 1
    print(f"结构检查通过。示意图 {guides} 张，原图解读 {originals} 节。请另核对版面与内容。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
