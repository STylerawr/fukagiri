"""比較ページ index.html を作り直す。GitHub の変換結果を使うため、gh へのログインが要る。

リポジトリのルートで実行する: python3 docs/compare/build.py
"""

import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "docs/examples/evidence-maker")
BASE = ("https://github.com/STylerawr/evidence-maker/blob/"
        "aa65baf1d5d55103bda6ace71022d79d5e078920/")
sys.path.insert(0, os.path.join(ROOT, "hook"))

from fukagiri_lib.checks import check_format  # noqa: E402


def render(text):
    body = json.dumps({"text": text, "mode": "markdown"})
    html = subprocess.run(["gh", "api", "markdown", "--input", "-"], input=body,
                          capture_output=True, text=True, check=True).stdout
    html = re.sub(r'<a [^>]*class="anchor"[^>]*>.*?</a>', "", html, flags=re.S)
    # 相対リンクを、固定したコミットの元リポジトリへ向ける
    return re.sub(r'href="(?!https?://|#)([^"]*)"', lambda m: 'href="' + BASE + m.group(1) + '"', html)


def mark_split(html, before, after):
    """整形だけの版にない行(Haiku が分けた文)を <mark> で囲む。"""
    old = set(before.split("\n"))
    for line in after.split("\n"):
        if line in old:
            continue
        inner = re.search(r"<p[^>]*>(.*?)</p>", render(line.strip()), flags=re.S).group(1)
        if html.count(inner) != 1:
            raise SystemExit("変わった文を1か所に特定できません: " + line)
        html = html.replace(inner, "<mark>" + inner + "</mark>")
    return html


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "template.html"), encoding="utf-8") as f:
        page = f.read()
    for name in ("before", "formatted", "haiku", "after"):
        with open(os.path.join(SRC, name + ".md"), encoding="utf-8") as f:
            text = f.read()
        html = render(text)
        if name == "haiku":
            html = mark_split(html, formatted, text)
        elif name == "formatted":
            formatted = text
        page = page.replace("{{%s}}" % name, html)
        page = page.replace("{{%s_count}}" % name, str(len(check_format(text, 80))))
    with open(os.path.join(here, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)


if __name__ == "__main__":
    main()
