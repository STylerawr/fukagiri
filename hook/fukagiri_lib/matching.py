"""「確認方法」のコマンドと検索条件を、実行履歴と照合する。"""

import hashlib
import os
import re

from . import markdown

SHELL_INFOS = ("bash", "sh", "shell", "zsh", "console")


def normalize(cmd):
    """行継続をつなぎ、空白をまとめる。行頭の $ も除く。"""
    if cmd is None:
        return ""
    text = re.sub(r"\\\r?\n", " ", cmd)
    text = re.sub(r"\s+", " ", text).strip()
    if text.startswith("$ "):
        text = text[2:].strip()
    return text


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def split_segments(cmd):
    """引用符と $( ) の外にある &&、||、;、改行でコマンドを分ける。パイプでは分けない。"""
    if not cmd:
        return []
    text = re.sub(r"\\\r?\n", " ", cmd)
    out = []
    buf = []
    quote = None
    depth = 0
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if quote:
            buf.append(ch)
            if ch == "\\" and quote == '"' and i + 1 < n:
                buf.append(text[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            buf.append(ch)
            i += 1
            continue
        if ch == "\\" and i + 1 < n:
            buf.append(text[i:i + 2])
            i += 2
            continue
        if ch == "$" and i + 1 < n and text[i + 1] == "(":
            depth += 1
            buf.append("$(")
            i += 2
            continue
        if ch == "(" and depth:
            depth += 1
        elif ch == ")" and depth:
            depth -= 1
        if depth == 0:
            if text.startswith("&&", i) or text.startswith("||", i):
                out.append("".join(buf))
                buf = []
                i += 2
                continue
            if ch in (";", "\n"):
                out.append("".join(buf))
                buf = []
                i += 1
                continue
        buf.append(ch)
        i += 1
    out.append("".join(buf))
    return [s for s in (normalize(p) for p in out) if s]


def command_digests(cmd):
    """実行したコマンドの全体と各部分の digest。"""
    full = normalize(cmd)
    items = []
    if full:
        items.append(digest(full))
    for seg in split_segments(cmd):
        d = digest(seg)
        if d not in items:
            items.append(d)
    return items


def _resolve(path, cwd):
    if path in (None, ""):
        return ""
    path = os.path.expanduser(path)
    if not os.path.isabs(path) and cwd:
        path = os.path.join(cwd, path)
    return os.path.normpath(path)


def search_digest(tool, pattern, path, filt, cwd):
    """Grep と Glob の検索条件の digest。パスは cwd を基準に絶対パスにする。"""
    p = _resolve(path, cwd)
    if p and cwd and os.path.normpath(cwd) == p:
        p = ""
    key = "\x00".join([tool, pattern or "", p, filt or ""])
    return digest(key)
