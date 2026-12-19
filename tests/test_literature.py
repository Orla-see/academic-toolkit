"""Offline checks for the reading templates, translator handoff and evidence links."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/literature-deep-read"
SCRIPTS = SKILL / "scripts"
TEMPLATE = ROOT / "skills/literature-translate/template.html"
EXAMPLE = ROOT / "examples/gqa"


class Reading(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "论文 精读"
        shutil.copytree(EXAMPLE, self.folder)

    def run_script(self, name, *args, code=0):
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", SCRIPTS / name, *args],
            cwd=self.folder, capture_output=True, encoding="utf-8",
        )
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def change(self, name, before, after):
        file = self.folder / name
        text = file.read_text(encoding="utf-8")
        self.assertIn(before, text)
        file.write_text(text.replace(before, after, 1), encoding="utf-8")

    def check(self, *args, code=0):
        return self.run_script("validate_output.py", self.folder, *args, code=code)

    def test_example_and_templates(self):
        self.check("--pages", "7", "--figures", "6")
        self.assertIn("占位符", self.run_script("validate_output.py", SKILL / "assets", code=1))

    def test_only_two_markdown_deliverables(self):
        for folder in (self.folder, SKILL / "assets"):
            self.assertEqual({file.name for file in folder.glob("*.md")},
                             {"01-card.md", "02-notes.md"})
        self.change("01-card.md", "(02-notes.md)", "(missing.md)")
        self.assertIn("missing.md", self.check(code=1))

    def test_missing_file_and_empty_section(self):
        self.change("01-card.md", "## 最值得验证的方向", "## 其他")
        self.assertIn("最值得验证的方向", self.check(code=1))
        (self.folder / "01-card.md").unlink()
        self.assertIn("01-card.md", self.check(code=1))

    def test_background_and_methods_need_separate_guides(self):
        notes = self.folder / "02-notes.md"
        original = notes.read_text(encoding="utf-8")
        for title, following in (("背景、问题与方法", "关键技术与具体实现"),
                                 ("关键技术与具体实现", "逐图解读与结论")):
            start = original.index("## " + title)
            end = original.index("## " + following, start)
            body = original[start:end].replace("![示意", "![插图")
            notes.write_text(original[:start] + body + original[end:], encoding="utf-8")
            self.assertIn(title, self.check(code=1))

    def test_missing_or_malformed_guide(self):
        self.change("02-notes.md", "figures/guide-b.svg", "figures/missing.svg")
        (self.folder / "figures/guide-d.svg").write_text("<svg>", encoding="utf-8")
        error = self.check(code=1)
        self.assertIn("missing.svg", error)
        self.assertIn("guide-d.svg", error)

    def test_page_bounds_and_misleading_link(self):
        self.assertIn("页码越界", self.check("--pages", "6", code=1))
        self.change("01-card.md", "[表 1]", "[PDF p.2]")
        self.assertIn("显示页码", self.check("--pages", "7", code=1))

    def test_link_to_translator_addition(self):
        path = self.folder.parent / "已有 译文.html"
        path.write_text('<h2 id="s7">7 结论</h2><h2 class="principle" id="s8">8 补充</h2>',
                        encoding="utf-8")
        file = self.folder / "02-notes.md"
        with file.open("a", encoding="utf-8") as handle:
            handle.write("\n[对照译文](../已有%20译文.html#s7)\n")
        self.check("--translation", path)
        self.change(file.name, ".html#s7", ".html#s8")
        self.assertIn("正文锚点无效", self.check("--translation", path, code=1))

    def test_guides_do_not_count_towards_original_figures(self):
        result = self.check("--figures", "6")
        self.assertIn("示意图 6 张", result)
        self.assertIn("原图解读 6 节", result)
        self.change("02-notes.md", "### 图 2 ·", "### 图 1 ·")
        error = self.check("--figures", "6", code=1)
        self.assertIn("缺少图 2", error)
        self.assertIn("原图 1 重复", error)

    def test_support_and_missing_image(self):
        self.change("02-notes.md", "**支撑**", "**图注**")
        (self.folder / "figures/fig-3.png").unlink()
        error = self.check(code=1)
        self.assertIn("图 1 缺少「支撑」", error)
        self.assertIn("fig-3.png", error)

    def test_missing_framework_and_speculation(self):
        self.change("02-notes.md", "### 投机解码", "### 泛泛总结")
        self.change("02-notes.md", "### SGLang", "### 其他")
        error = self.check(code=1)
        self.assertIn("投机解码", error)
        self.assertIn("SGLang", error)

    def test_unverified_repository(self):
        name = "02-notes.md"
        file = self.folder / name
        text = file.read_text(encoding="utf-8")
        start = text.index("### vLLM Ascend")
        end = text.index("### SGLang", start)
        self.change(name, text[start:end], "### vLLM Ascend\n\n可以直接使用。\n\n")
        self.assertIn("vLLM Ascend 请给出", self.check(code=1))
        self.change(name, "可以直接使用。", "未核查（用户要求离线）")
        self.check()

    def test_translation_only_without_original_figures(self):
        notes = self.folder / "02-notes.md"
        original = notes.read_text(encoding="utf-8")
        start = original.index("## 逐图解读与结论")
        end = original.index("## 推理优化与开源实现", start)
        notes.write_text("# 仅译文\n" + original[:start] +
                         "## 逐图解读与结论\n\n未获取原图，只有译文表格。\n\n" +
                         original[end:], encoding="utf-8")
        self.assertIn("仅译文", self.check(code=1))
        self.change("01-card.md", "# GQA", "# 仅译文 GQA")
        self.check("--figures", "0")

    def test_translator_template(self):
        html = TEMPLATE.read_text(encoding="utf-8")
        url = "https://example.org/v2"
        html = (html.replace("⟦原文 URL⟧", url)
                .replace("⟦英文术语⟧", "coalescing")
                .replace("⟦中文译名与一句定义⟧", "请求合并")
                .replace("⟦……⟧", "保留正文", 1)
                .replace('<h2 id="s6">', '<table><tr><td>均值</td><td>8 ms</td></tr></table>'
                         '<svg><text>忽略字形</text></svg><h2 id="s6">')
                .replace("⟦前置概念：类比开场⟧", "译者个人实测"))
        path = self.folder / "论文 中文翻译.html"
        path.write_text(html, encoding="utf-8")
        info = json.loads(self.run_script("read_translation.py", path))
        self.assertEqual(info["source_candidates"], [url])
        self.assertEqual(info["glossary"], [["coalescing", "请求合并"]])
        self.assertTrue(info["translator_appendix_excluded"])
        self.assertNotIn("s7", [s["id"] for s in info["sections"]])
        result = self.run_script("read_translation.py", path, "--section", "#s4")
        self.assertIn("保留正文", result)
        self.assertIn("均值 | 8 ms", result)
        self.assertNotIn("忽略字形", result)
        self.assertNotIn("译者个人实测", result)
        self.run_script("read_translation.py", path, "--section", "s7-1", code=2)

    def test_unnumbered_or_renumbered_addendum(self):
        path = self.folder / "article.html"
        path.write_text('<h2 id="s7">7 结果</h2><p>甲</p>'
                        '<h2 id="s9">9 原理详解（增补）</h2><p>乙</p>', encoding="utf-8")
        result = json.loads(self.run_script("read_translation.py", path, "--section", "s7"))
        self.assertEqual(result["lines"], ["甲"])
        self.run_script("read_translation.py", path, "--section", "s9", code=2)


if __name__ == "__main__":
    unittest.main()
