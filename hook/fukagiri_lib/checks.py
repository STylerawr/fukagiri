"""文書の検査。違反の一覧を返す。"""

from collections import namedtuple

from . import fixer, markdown, platform_util, sentences

Violation = namedtuple("Violation", "rule line detail")

RULE_LABELS = {
    "newline": "改行",
    "trailing_spaces": "行末スペース",
    "length": "文字数",
    "verification_missing": "確認方法の欠落",
    "unverified_command": "照合できないコマンド",
}


def _snippet(text, n=20):
    text = text.strip()
    return text if len(text) <= n else text[:n] + "…"


def paragraphs(lines):
    """本文の段落を返す。各要素は行番号の一覧。

    次の行は新しい段落を始める: 本文でない行の後、リストや引用の記号で始まる行、
    前の行が句点か行末の半角スペース2つで終わる場合。
    """
    clean = [line.rstrip("\r") for line in lines]
    kinds = markdown.classify(clean)
    paras = []
    cur = []
    for i, line in enumerate(clean):
        if kinds[i] != "text":
            if cur:
                paras.append(cur)
            cur = []
            continue
        prefix, _ = sentences.split_prefix(line)
        starts_new = (not cur or bool(prefix.strip())
                      or clean[cur[-1]].rstrip().endswith("。")
                      or clean[cur[-1]].endswith("  "))
        if starts_new:
            if cur:
                paras.append(cur)
            cur = [i]
        else:
            cur.append(i)
    if cur:
        paras.append(cur)
    return paras


def check_format(text, max_chars, trailing_spaces=True):
    body, _ = platform_util.strip_bom(text)
    lines = platform_util.split_lines(body)
    out = []
    kinds = markdown.classify(lines)
    # 句点後の改行
    for i, line in enumerate(lines):
        if kinds[i] != "text":
            continue
        _, content = sentences.split_prefix(line)
        pieces = sentences.split_sentences(content)
        if len(pieces) > 1:
            out.append(Violation("newline", i + 1, _snippet(pieces[1])))
    # 改行として表示するための、行末の半角スペース2つ
    if trailing_spaces:
        for i in fixer.soft_break_indexes(lines):
            out.append(Violation("trailing_spaces", i + 1, _snippet(lines[i])))
    # 1文の文字数
    for para in paragraphs(lines):
        joined = ""
        starts = []
        for idx in para:
            _, content = sentences.split_prefix(lines[idx])
            starts.append((len(joined), idx))
            joined += content.strip()
        pos = 0
        for piece in sentences.split_sentences(joined):
            at = joined.find(piece, pos)
            pos = at + len(piece) if at >= 0 else pos
            line_idx = para[0]
            for off, idx in starts:
                if off <= max(at, 0):
                    line_idx = idx
            n = sentences.count_chars(piece)
            if n > max_chars:
                out.append(Violation("length", line_idx + 1, "{}字: {}".format(n, _snippet(piece))))
    out.sort(key=lambda v: (v.line, v.rule))
    return out


def check_verification(text, records, research_turn):
    """「確認方法」の欠落と、照合できないコマンドを返す。"""
    from . import matching

    body, _ = platform_util.strip_bom(text)
    lines = platform_util.split_lines(body)
    out = []
    if not matching.has_verification_section(lines):
        if research_turn:
            out.append(Violation("verification_missing", 1, "調査したターンなのに「確認方法」の節がない"))
        return out
    for line_no, item in matching.unverified_items(lines, records):
        out.append(Violation("unverified_command", line_no, "実行履歴にない: " + item))
    return out


BLOCKING_RULES = ("verification_missing", "unverified_command")
