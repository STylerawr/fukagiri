"""文の区切りと文字数の数え方。"""

import re

_OPEN = {"（": "）", "(": ")", "「": "」", "『": "』", "【": "】", "[": "]", "〔": "〕", "《": "》", "〈": "〉"}
_PREFIX = re.compile(r"^(\s*(?:>\s?)*(?:[-*+]\s+|\d+[.)]\s+)?)")
_URL = re.compile(r"\s*https?://[^\s)<>\]]+")
_LINK = re.compile(r"\[([^\]]*)\]\(([^)]*)\)")
_REF = re.compile(r"\s*\[確認\d+\]")
_CODE = re.compile(r"(`+)(.+?)\1")


def split_prefix(line):
    """行頭の字下げ、引用、リストの記号と、本文に分ける。"""
    m = _PREFIX.match(line)
    prefix = m.group(1) if m else ""
    return prefix, line[len(prefix):]


def _code_spans(text):
    spans = []
    i = 0
    while i < len(text):
        if text[i] == "`":
            j = i
            while j < len(text) and text[j] == "`":
                j += 1
            ticks = text[i:j]
            k = text.find(ticks, j)
            while k != -1 and k + len(ticks) < len(text) and text[k + len(ticks)] == "`":
                k = text.find(ticks, k + len(ticks) + 1)
            if k == -1:
                i = j
                continue
            spans.append((i, k + len(ticks)))
            i = k + len(ticks)
        else:
            i += 1
    return spans


def _bracket_pairs(text, code):
    """対応する括弧の範囲を返す。閉じない括弧は無視する。"""

    def in_code(pos):
        return any(a <= pos < b for a, b in code)

    closers = set(_OPEN.values())
    stack = []
    pairs = []
    for i, ch in enumerate(text):
        if in_code(i):
            continue
        if ch in _OPEN:
            stack.append((ch, i))
        elif ch in closers:
            for n in range(len(stack) - 1, -1, -1):
                if _OPEN[stack[n][0]] == ch:
                    pairs.append((stack[n][1], i))
                    del stack[n:]
                    break
    return pairs


def protected_mask(text):
    code = _code_spans(text)
    mask = [False] * len(text)
    for a, b in code:
        for i in range(a, b):
            mask[i] = True
    for a, b in _bracket_pairs(text, code):
        for i in range(a, b + 1):
            mask[i] = True
    return mask


def split_sentences(text):
    """句点で文に分ける。句点は前の文に含める。最後の句点のない部分も返す。"""
    mask = protected_mask(text)
    out = []
    start = 0
    i = 0
    while i < len(text):
        if text[i] == "。" and not mask[i]:
            end = i + 1
            # 句点の直後の強調の閉じ記号は前の文に含める
            while end < len(text) and text[end] in "*_~":
                end += 1
            piece = text[start:end]
            if piece.strip():
                out.append(piece.strip())
            start = end
            i = end
            continue
        i += 1
    rest = text[start:]
    if rest.strip():
        out.append(rest.strip())
    return out


def count_chars(sentence):
    """URL と [確認N] を除き、インラインコードは最大10字として数える。"""
    _, text = split_prefix(sentence.rstrip())
    text = _LINK.sub(lambda m: m.group(1), text)
    text = _URL.sub("", text)
    text = _REF.sub("", text)
    total = 0
    pos = 0
    for a, b in _code_spans(text):
        total += _count_plain(text[pos:a])
        inner = text[a:b].strip("`").strip()
        total += min(len(inner), 10)
        pos = b
    total += _count_plain(text[pos:])
    return total


def _count_plain(text):
    text = text.replace("**", "").replace("__", "")
    return len(text.replace("\n", ""))
