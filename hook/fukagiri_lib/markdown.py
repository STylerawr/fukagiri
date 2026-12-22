"""Markdown の行を、検査する本文と対象外(frontmatter、見出し、表、コード、HTMLコメント)に分ける。"""

import re
from collections import namedtuple

Section = namedtuple("Section", "level title start end")
CodeBlock = namedtuple("CodeBlock", "info start end body")

_HEADING = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t#]*$")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_SETEXT = re.compile(r"^ {0,3}(=+|-{3,}|\*{3,}|_{3,})\s*$")


def _frontmatter_end(lines):
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() in ("---", "..."):
                return i + 1
        return len(lines)
    return 0


def classify(lines):
    """各行の種類を返す: text、blank、front、heading、table、code、comment、rule。"""
    kinds = ["text"] * len(lines)
    i = _frontmatter_end(lines)
    for k in range(i):
        kinds[k] = "front"
    fence = None
    in_comment = False
    while i < len(lines):
        line = lines[i]
        if fence is not None:
            kinds[i] = "code"
            m = _FENCE.match(line)
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2).strip():
                fence = None
            i += 1
            continue
        if in_comment:
            kinds[i] = "comment"
            if "-->" in line:
                in_comment = False
            i += 1
            continue
        m = _FENCE.match(line)
        if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
            fence = m.group(1)
            kinds[i] = "code"
        elif "<!--" in line:
            kinds[i] = "comment"
            after = line[line.index("<!--") + 4:]
            if "-->" not in after:
                in_comment = True
        elif not line.strip():
            kinds[i] = "blank"
        elif _HEADING.match(line):
            kinds[i] = "heading"
        elif line.lstrip().startswith("|"):
            kinds[i] = "table"
        elif _SETEXT.match(line):
            kinds[i] = "rule"
        i += 1
    return kinds


def prose_line_indexes(lines):
    kinds = classify(lines)
    return [i for i, k in enumerate(kinds) if k == "text"]


def sections(lines):
    kinds = classify(lines)
    heads = []
    for i, k in enumerate(kinds):
        if k != "heading":
            continue
        m = _HEADING.match(lines[i])
        heads.append((len(m.group(1)), (m.group(2) or "").strip(), i))
    out = []
    for n, (level, title, start) in enumerate(heads):
        end = len(lines)
        for level2, _, start2 in heads[n + 1:]:
            if level2 <= level:
                end = start2
                break
        out.append(Section(level, title, start, end))
    return out


def code_blocks(lines, start, end):
    out = []
    i = start
    while i < end:
        m = _FENCE.match(lines[i])
        if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
            fence = m.group(1)
            info = m.group(2).strip().split()[0].lower() if m.group(2).strip() else ""
            j = i + 1
            body = []
            while j < len(lines):
                m2 = _FENCE.match(lines[j])
                if m2 and m2.group(1)[0] == fence[0] and len(m2.group(1)) >= len(fence) and not m2.group(2).strip():
                    break
                body.append(lines[j])
                j += 1
            out.append(CodeBlock(info, i, j, body))
            i = j + 1
            continue
        i += 1
    return out
