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

    def test_bad_targets_even_when_other_references_work(self):
        self.change("01-card.md", "03-evidence.md#e03", "03-evidence.md#e04")
        self.change("02-notes.md", "[E01](03-evidence.md#e01)", "[E99](03-evidence.md#e99)")
        error = self.check(code=1)
        self.assertIn("01-card.md:", error)
        self.assertIn("E99", error)

    def test_missing_file_and_empty_section(self):
        self.change("01-card.md", "## 最值得验证的方向", "## 其他")
        self.assertIn("最值得验证的方向", self.check(code=1))
        (self.folder / "01-card.md").unlink()
        self.assertIn("01-card.md", self.check(code=1))

    def test_duplicate_or_unused_evidence(self):
        file = self.folder / "03-evidence.md"
        last = file.read_text(encoding="utf-8").split("### E10")[-1]
        with file.open("a", encoding="utf-8") as handle:
            handle.write("\n### E10" + last + "\n### E11" + last)
        error = self.check(code=1)
        self.assertIn("重复编号 E10", error)
        self.assertIn("E11 未", error)

    def test_page_bounds_and_bare_url(self):
        self.assertIn("E10", self.check("--pages", "6", code=1))
        file = self.folder / "03-evidence.md"
        first = next(line for line in file.read_text(encoding="utf-8").splitlines()
                     if line.startswith("- 定位"))
        self.change(file.name, first, "- 定位：https://example.org/article.pdf#page=1")
        self.assertIn("E01 定位", self.check(code=1))

    def test_misleading_pdf_link(self):
        self.change("03-evidence.md", "#page=3)", "#page=2)")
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

    def test_missing_figure_and_manifest_coverage(self):
        self.change("02-notes.md", "### 图 2 ·", "### 另一张图 ·")
        self.assertIn("缺少图 2", self.check(code=1))
        self.change("03-evidence.md", "1, 2, 3", "1, 3")
        self.assertIn("图号清单缺少 2", self.check("--figures", "6", code=1))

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

    def test_scopes(self):
        for filename in ("01-card.md", "02-notes.md"):
            (self.folder / filename).write_text(
                "# 示例\n\n" + "\n\n".join(
                    (f"{line}\n\n不适用（课堂排队案例，不涉及推理）" if line == "## 推理优化与开源实现"
                     else f"{line}\n\n仅译文，原文未核。合并后的均值下降。[E01](03-evidence.md#e01)")
                    for line in (SKILL / "assets" / filename).read_text(encoding="utf-8").splitlines()
                    if line.startswith("## ")
                ), encoding="utf-8")
        (self.folder / "03-evidence.md").write_text("""# 短文

- 底本：课堂样例 v2
- 范围：仅译文
- 覆盖说明：只读到译文表格
- 图号清单：未获取（课堂节选只有表格）

## 逐条证据

### E01

- 来源：译文
- 定位：译文 #result · 表 1
- 证据：在一次回放中，平均耗时从 10 ms 变为 8 ms，P99 从 18 ms 变为 25 ms。
- 边界：不能据均值断言尾延迟也得到改善。
""", encoding="utf-8")
        self.check()
        self.change("03-evidence.md", "译文 #result", "PDF p.1")
        self.assertIn("译文请用", self.check(code=1))
        self.change("03-evidence.md", "来源：译文", "来源：原文")
        self.assertIn("冲突", self.check(code=1))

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
