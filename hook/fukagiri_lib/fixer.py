"""句点後の改行をスクリプトで直す。2回実行しても結果は変わらない。"""

import re

from . import markdown, platform_util, sentences

_MARKER = re.compile(r"[-*+]|\d+[.)]")


def continuation_prefix(prefix):
    """リストの記号を同じ幅の空白に置き換え、引用の記号は残す。"""
    return _MARKER.sub(lambda m: " " * len(m.group()), prefix)


def _has_marker(prefix):
    return bool(_MARKER.search(prefix))


def _quote_depth(prefix):
    return prefix.count(">")


def _split_text(text):
    body, has_bom = platform_util.strip_bom(text)
    nl = "\r\n" if "\r\n" in body else "\n"
    return platform_util.split_lines(body), nl, has_bom


def fix_newlines(text, trailing_spaces):
    return fix_newlines_counted(text, trailing_spaces)[0]


def fix_newlines_counted(text, trailing_spaces):
    """(直した本文, 句点で分けた行の数, 行末に半角スペースを足した行の数) を返す。"""
    lines, nl, has_bom = _split_text(text)
    split_lines = 0
    kinds = markdown.classify(lines)
    hard = "  " if trailing_spaces else ""
    out = []
    for i, line in enumerate(lines):
        if kinds[i] != "text":
            out.append(line)
            continue
        prefix, content = sentences.split_prefix(line)
        body = content.rstrip()
        tail = content[len(body):]
        pieces = sentences.split_sentences(body)
        if len(pieces) <= 1:
            out.append(line)
            continue
        cont = continuation_prefix(prefix)
        split_lines += 1
        for n, piece in enumerate(pieces):
            head = prefix if n == 0 else cont
            if n < len(pieces) - 1:
                out.append(head + piece + hard)
            else:
                out.append(head + piece + tail)
    added = 0
    if trailing_spaces:
        out, added = _add_soft_breaks(out)
    prefix_bom = "\ufeff" if has_bom else ""
    return prefix_bom + nl.join(out), split_lines, added


def soft_break_indexes(lines):
    """句点で終わり、次の行へ続くのに、行末の半角スペース2つがない行の番号(0から)を返す。

    fix モードの追加と detect モードの警告が、同じ行を指すように共有する。
    """
    kinds = markdown.classify(lines)
    out = []
    for i in range(len(lines) - 1):
        if kinds[i] != "text" or kinds[i + 1] != "text":
            continue
        line = lines[i]
        if not line.rstrip().endswith("。") or line.endswith("  "):
            continue
        p1, _ = sentences.split_prefix(line)
        p2, _ = sentences.split_prefix(lines[i + 1])
        if _has_marker(p2) or _quote_depth(p1) != _quote_depth(p2):
            continue
        out.append(i)
    return out


def _add_soft_breaks(lines):
    out = list(lines)
    indexes = soft_break_indexes(lines)
    for i in indexes:
        out[i] = lines[i].rstrip() + "  "
    return out, len(indexes)


def replace_line(lines, idx, pieces, trailing_spaces):
    """idx 行の本文を、分割した文に置き換えた行の一覧を返す。"""
    prefix, content = sentences.split_prefix(lines[idx])
    body = content.rstrip()
    tail = content[len(body):]
    cont = continuation_prefix(prefix)
    hard = "  " if trailing_spaces else ""
    new = []
    for n, piece in enumerate(pieces):
        head = prefix if n == 0 else cont
        new.append(head + piece + (hard if n < len(pieces) - 1 else tail))
    return new
