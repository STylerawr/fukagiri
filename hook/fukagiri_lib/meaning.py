"""分割の前後で、意味を担う要素が変わっていないかを確かめる。"""

import re
import unicodedata
from collections import Counter

_CODE = re.compile(r"(`+)(.+?)\1")
_LINK = re.compile(r"\[([^\]]*)\]\(([^)]*)\)")
_URL = re.compile(r"https?://[^\s)<>\]]+")
_REF = re.compile(r"\[確認\d+\]")
_BOLD = re.compile(r"\*\*(.+?)\*\*|__(.+?)__")
_NUM = re.compile(r"\d+(?:[.,]\d+)*")
_EN = re.compile(r"[A-Za-z][A-Za-z0-9_\-./]*")
_MARKERS = ("推測:", "未確認:")

NEGATION = ("ない", "ず", "ぬ", "ません", "無", "不", "非", "未", "否")
CONDITION = ("場合", "なら", "れば", "たら", "限り", "とき", "以外", "以上", "以下", "未満",
             "超", "のみ", "だけ", "ても", "でも")
SPECULATION = ("推測", "かもしれ", "だろう", "でしょう", "と思", "思われ", "可能性", "おそらく",
               "恐らく", "はず", "らしい", "ようだ", "ようです", "見込み", "推定")


def tokens(text):
    text = unicodedata.normalize("NFKC", text)
    c = Counter()
    for m in _CODE.finditer(text):
        c[("code", m.group(2).strip())] += 1
    text = _CODE.sub(" ", text)
    for m in _LINK.finditer(text):
        c[("link", m.group(2).strip())] += 1
    text = _LINK.sub(lambda m: " " + m.group(1) + " ", text)
    for m in _URL.finditer(text):
        c[("url", m.group(0))] += 1
    text = _URL.sub(" ", text)
    for m in _REF.finditer(text):
        c[("ref", m.group(0))] += 1
    text = _REF.sub(" ", text)
    for m in _BOLD.finditer(text):
        c[("bold", (m.group(1) or m.group(2)).strip())] += 1
    for marker in _MARKERS:
        n = text.count(marker)
        if n:
            c[("marker", marker)] += n
    for m in _NUM.finditer(text):
        c[("num", m.group(0))] += 1
    for m in _EN.finditer(text):
        c[("en", m.group(0).rstrip("./-"))] += 1
    for group, words in (("neg", NEGATION), ("cond", CONDITION), ("spec", SPECULATION)):
        for w in words:
            n = text.count(w)
            if n:
                c[(group, w)] += n
    return c


def same_meaning(original, pieces):
    return tokens(original) == tokens("".join(pieces))
