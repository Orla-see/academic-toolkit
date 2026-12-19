"""Read literature-translate's HTML locally, without running or fetching anything."""
import argparse
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit


def clean(parts):
    return " ".join("".join(parts).split())


class Translation(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip = []
        self.header = []
        self.links = []
        self.glossary = []
        self.sections = []
        self.appendix = False
        self.in_header = False
        self.in_glossary = False
        self.heading = None
        self.line = []
        self.row = []

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        classes = (attr.get("class") or "").split()
        if self.appendix:
            return
        if self.skip:
            if tag == self.skip[-1]:
                self.skip.append(tag)
            return
        if tag in {"head", "aside", "nav", "script", "style", "svg", "details", "footer", "template"} or (
            tag in {"div", "p"} and "note" in classes
        ):
            self.skip.append(tag)
            return
        if tag == "header":
            self.in_header = True
        if self.in_header and tag == "a":
            url = attr.get("href") or ""
            if urlsplit(url).scheme in ("http", "https") and url not in self.links:
                self.links.append(url)
        if tag == "table" and "glossary" in classes:
            self.in_glossary = True
        if tag == "tr" and self.in_glossary:
            self.row = []
        if tag in ("h2", "h3"):
            if "principle" in classes:
                self.appendix = True
                return
            self.heading = {"id": attr.get("id") or "", "title": "", "lines": []}
        if tag in ("td", "th", "h2", "h3"):
            self.line = []
        if tag in ("br", "sub", "sup"):
            self.handle_data({"br": " ", "sub": "_", "sup": "^"}[tag])

    def handle_data(self, data):
        if self.skip or self.appendix:
            return
        if self.in_header:
            self.header.append(data)
        elif self.in_glossary or self.heading is not None or self.sections:
            self.line.append(data)

    def handle_endtag(self, tag):
        if self.appendix:
            return
        if self.skip:
            if tag == self.skip[-1]:
                self.skip.pop()
            return
        if tag == "header":
            self.in_header = False
        elif self.in_header and tag in ("h1", "div"):
            self.header.append(" ")
        elif self.in_glossary:
            if tag in ("td", "th"):
                self.row.append(clean(self.line))
                self.line = []
            elif tag == "tr" and self.row:
                self.glossary.append(self.row)
                self.row = []
            elif tag == "table":
                self.in_glossary = False
                self.line = []
        elif tag in ("h2", "h3") and self.heading is not None:
            title = clean(self.line)
            if re.search(r"原理详解|译者增补|增补章节|非原文", title):
                self.appendix = True
                return
            self.heading["title"] = title
            self.sections.append(self.heading)
            self.heading = None
            self.line = []
        elif self.sections and self.heading is None:
            if tag in ("td", "th"):
                self.row.append(clean(self.line))
                self.line = []
            elif tag == "tr":
                self.sections[-1]["lines"].append(" | ".join(self.row))
                self.row = []
            elif tag in ("p", "li", "div", "figcaption", "caption", "blockquote"):
                if clean(self.line):
                    self.sections[-1]["lines"].append(clean(self.line))
                self.line = []

    def result(self, section=None):
        if not self.sections:
            raise ValueError("没有找到译文正文标题，请手动核对 HTML 和原文。")
        if section:
            matches = [s for s in self.sections if s["id"] == section.lstrip("#")]
            if len(matches) != 1:
                raise ValueError("正文锚点不存在或不唯一，请先查看章节清单。")
            return {"source": "译文，原文需另核", **matches[0]}
        return {
            "header": clean(self.header),
            "source_candidates": self.links,
            "glossary": self.glossary,
            "sections": [{k: s[k] for k in ("id", "title")} for s in self.sections],
            "translator_appendix_excluded": self.appendix,
        }


def read_translation(path):
    parser = Translation()
    parser.feed(path.read_text(encoding="utf-8-sig"))
    parser.close()
    return parser


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("html", type=Path)
    cli.add_argument("--section", help="只取指定标题下、下一个 h2/h3 之前的文本")
    args = cli.parse_args()
    try:
        result = read_translation(args.html).result(args.section)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, OSError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
