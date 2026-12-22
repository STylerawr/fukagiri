import unittest

from helpers import HOOK_DIR  # noqa: F401
from fukagiri_lib import markdown

DOC = """---
title: a。b。
---
# 見出し。です。
本文。続き。
| 表。 | セル。 |
|---|---|
```bash
echo 'a。b。'
```
<!-- コメント。です。 -->
<!--
複数行。コメント。
-->
- 箇条書き。です。
~~~
チルダ。のコード。
~~~
最後。
"""


class MarkdownTest(unittest.TestCase):
    def test_prose_lines(self):
        lines = DOC.split("\n")
        prose = markdown.prose_line_indexes(lines)
        texts = [lines[i] for i in prose if lines[i].strip()]
        self.assertEqual(texts, ["本文。続き。", "- 箇条書き。です。", "最後。"])

    def test_sections(self):
        lines = ["# 結論", "a", "## 確認方法", "b", "### 確認1", "c", "## 次", "d"]
        secs = markdown.sections(lines)
        titles = [(s.level, s.title, s.start, s.end) for s in secs]
        self.assertEqual(titles, [(1, "結論", 0, 8), (2, "確認方法", 2, 6),
                                  (3, "確認1", 4, 6), (2, "次", 6, 8)])

    def test_code_blocks(self):
        lines = ["x", "```bash", "ls", "```", "```text", "out", "```", "~~~sh", "pwd", "~~~"]
        blocks = markdown.code_blocks(lines, 0, len(lines))
        self.assertEqual([(b.info, b.body) for b in blocks],
                         [("bash", ["ls"]), ("text", ["out"]), ("sh", ["pwd"])])

    def test_unclosed_fence_runs_to_end(self):
        lines = ["```bash", "ls", "本文。続き。"]
        self.assertEqual(markdown.prose_line_indexes(lines), [])
